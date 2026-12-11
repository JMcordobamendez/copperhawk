"""Schematic facts from a KiCad netlist: parts, nets and (later) roles and facts. Standard library only."""
import heapq
import re
import tomllib
from itertools import combinations
from pathlib import Path

from pcbreview import first, kids, parse_sexpr


def load_design(netlist_path):
    """Parse a kicadsexpr netlist into {'parts': {ref: {...}}, 'nets': {name: [(ref, pin), ...]}}.

    Power symbols (references starting with '#') are not parts. A pin function loses KiCad's
    '_<n>' de-duplication suffix; passive pins have none (None).
    """
    root = parse_sexpr(Path(netlist_path).read_text(encoding='utf-8'))
    parts, nets = {}, {}
    for comp in kids(first(root, 'components') or [], 'comp'):
        ref = first(comp, 'ref')[1]
        if ref.startswith('#'):
            continue
        src = first(comp, 'libsource') or []
        lib, part = (first(src, 'lib') or [None, ''])[1], (first(src, 'part') or [None, ''])[1]
        parts[ref] = {'value': (first(comp, 'value') or [None, ''])[1],
                      'footprint': (first(comp, 'footprint') or [None, ''])[1],
                      'lib': f'{lib}:{part}' if lib else part, 'pins': {},
                      'dnp': any((first(pr, 'name') or [None, ''])[1] == 'dnp' for pr in kids(comp, 'property'))}
    for net in kids(first(root, 'nets') or [], 'net'):
        name = first(net, 'name')[1]
        members = nets.setdefault(name, [])
        for node in kids(net, 'node'):
            ref, pin = first(node, 'ref')[1], first(node, 'pin')[1]
            if ref not in parts:
                continue
            pf = first(node, 'pinfunction')
            parts[ref]['pins'][pin] = {'net': name, 'fn': re.sub(r'_\d+$', '', pf[1]) if pf else None}
            members.append((ref, pin))
    return {'parts': parts, 'nets': nets}


def load_brief(path):
    """Read a design brief (TOML). None or a missing file gives {}."""
    if path is None or not Path(path).is_file():
        return {}
    with open(path, 'rb') as f:
        return tomllib.load(f)


# (library id pattern, role): checked in order against 'Lib:Part'; the first match wins.
_LIB_ROLES = [
    (r'Device:C(_.*)?$', 'capacitor'), (r'Device:R(_.*)?$', 'resistor'),
    (r'(Device:L(_.*)?|Device:FerriteBead.*|[^:]*:Filter_EMI.*)$', 'inductor'),
    (r'(Device:D(_.*)?|[^:]*:LED(_.*)?)$', 'diode'), (r'Transistor_[^:]*:', 'switch'),
    (r'Isolator:', 'optocoupler'), (r'(Device:Polyfuse.*|[^:]*:Fuse.*)$', 'fuse'),
    (r'Connector:TestPoint', 'testpoint'), (r'Mechanical:', 'mechanical'),
]
_REF_ROLES = {'C': 'capacitor', 'R': 'resistor', 'L': 'inductor', 'D': 'diode', 'Q': 'switch', 'U': 'ic',
              'IC': 'ic', 'J': 'connector', 'P': 'connector', 'X': 'connector', 'TP': 'testpoint',
              'F': 'fuse', 'H': 'mechanical', 'MH': 'mechanical', 'JP': 'link'}


def _role(ref, part):
    lib = part['lib']
    for pat, role in _LIB_ROLES:
        if re.match(pat, lib):
            return role
    fns = {p['fn'] or '' for p in part['pins'].values()}
    fam = {m.group(1) for fn in fns if (m := re.fullmatch(r'([PS])(_dot)?\d*', fn))}
    if fam == {'P', 'S'} or re.fullmatch(r'T\d+', ref):
        return 'magnetic'
    if lib.startswith('Connector_Generic:Conn_'):
        return 'connector' if ref[:1] in 'JPX' and not ref.startswith('JP') else 'link'
    prefix = re.match(r'[A-Za-z]+', ref)
    prefix = prefix.group(0).upper() if prefix else ''
    return _REF_ROLES.get(prefix) or _REF_ROLES.get(prefix[:1], 'other')


def roles(design, brief):
    """{ref: role}. Roles come from the library id, then pin functions, then the ref prefix; the
    brief's [roles] table overrides all of them. Pin names never decide R, C or L."""
    over = (brief or {}).get('roles', {})
    return {ref: over.get(ref) or _role(ref, part) for ref, part in design['parts'].items()}


# GND and VSS take letter suffixes (GNDA, GNDPWR, VSSA); GND also the prefixes P, A, D and S (PGND, SGNDA).
# 0V takes no digit right after it, so 0V9 (a 0.9 V rail) is not a ground; 0V_ISO is.
_GROUND = re.compile(r'([PADS]?GND[A-Z]*|VSS[A-Z]*)(\d+|[_\-.][A-Z0-9_.\-]+)?|0V([_\-.][A-Z0-9_.\-]+)?', re.I)
_CHASSIS = re.compile(r'(CHASSIS|EARTH|PE|SHIELD)(\d+|[_\-.][A-Z0-9_.\-]+)?', re.I)


def ground_nets(design, brief):
    """{net: 'ground'|'chassis'}. Only the last element of a hierarchical path is matched, so
    '/power/GND' is ground. Nets named in the brief's [grounds] chassis list are chassis, and those in its
    ground list are grounds; a net in both lists is chassis."""
    gr = (brief or {}).get('grounds') or {}
    listed, as_ground = set(gr.get('chassis', [])), set(gr.get('ground', []))
    out = {}
    for net in design['nets']:
        last = net.rsplit('/', 1)[-1]
        if net in listed or last in listed or _CHASSIS.fullmatch(last):
            out[net] = 'chassis'
        elif net in as_ground or last in as_ground or _GROUND.fullmatch(last):
            out[net] = 'ground'
    return out


def _link_pairs(part):
    """[(net1, net2)] for a link: pins (1,2), (3,4), (5,6)... as in Conn_01x02 / Conn_02xNN_Odd_Even."""
    pins, out = part['pins'], []
    for odd in sorted(int(p) for p in pins if p.isdigit() and int(p) % 2):
        a, b = pins.get(str(odd)), pins.get(str(odd + 1))
        if a and b:
            out.append((a['net'], b['net']))
    return out


def _links_at(design, roles_, net):
    """[(link_ref, other_net)] for every link pair that has one end on `net`."""
    seen = set()
    for ref, _pin in design['nets'].get(net, []):
        if roles_.get(ref) == 'link' and ref not in seen:
            seen.add(ref)
            for n1, n2 in _link_pairs(design['parts'][ref]):
                if n1 == net and n2 != net:
                    yield ref, n2
                if n2 == net and n1 != net:
                    yield ref, n1


def _reach(design, roles_, net, skip=()):
    out, todo = {net: []}, [net]
    while todo:
        cur = todo.pop(0)
        for ref, other in _links_at(design, roles_, cur):
            if other not in out and ref not in skip and ref not in out[cur]:
                out[other] = out[cur] + [ref]
                todo.append(other)
    return out


def reach(design, roles_, net):
    """{net2: [link refs crossed]}: `net` itself and every net joined to it through links only.
    A path crosses a link once: the pairs of one header are alternatives, not a chain."""
    return _reach(design, roles_, net)


def _domain(design, roles_, grounds, net):
    """{net: [link refs crossed]} for the nets on the same galvanic side as `net`: its link reach,
    flooded through every part except optocouplers, magnetics, links and capacitors (they block DC),
    without entering another ground net. A flooded net carries the fewest links that lead into it."""
    start = _reach(design, roles_, net)
    dom, heap, n = {}, [], 0
    for k, v in start.items():
        heap.append((len(v), v, n, k)); n += 1
    heapq.heapify(heap)
    while heap:
        _, via, _, cur = heapq.heappop(heap)
        if cur in dom:
            continue
        dom[cur] = via
        for ref, _pin in design['nets'].get(cur, []):
            if roles_.get(ref) in ('optocoupler', 'magnetic', 'link', 'capacitor'):
                continue
            for p in design['parts'][ref]['pins'].values():
                m = p['net']
                if m not in dom and m not in grounds:
                    heapq.heappush(heap, (len(via), via, n, m)); n += 1
    return dom


def _fewest(cands):
    """The candidate `via` list with the fewest links (ties: sorted refs), or None. Independent of pin order."""
    return min(cands, key=lambda v: (len(v), sorted(v))) if cands else None


def ground_pairs(design, roles_, grounds):
    """For every pair of ground/chassis nets, the parts that bridge them:
    [{'a', 'b', 'bridges': [{'ref', 'value', 'kind', 'via': [link refs]}]}], with a < b.

    A bridge is a two-pin part with one pin in reach(a) and the other in reach(b), a link that
    joins the two directly (kind 'link'), or an optocoupler or magnetic with pins on both galvanic
    sides (found by _domain, since their windings do not touch the grounds themselves).
    """
    out = []
    for a, b in combinations(sorted(grounds), 2):
        ra, rb = _reach(design, roles_, a), _reach(design, roles_, b)
        da = db = None
        bridges = []
        for ref, part in design['parts'].items():
            kind, pins = roles_.get(ref), part['pins']
            via = None
            if kind == 'link':
                ra2, rb2 = _reach(design, roles_, a, (ref,)), _reach(design, roles_, b, (ref,))
                cands = [list(dict.fromkeys(ra2[x] + rb2[y]))
                         for n1, n2 in _link_pairs(part) for x, y in ((n1, n2), (n2, n1))
                         if x in ra2 and y in rb2]
                via = _fewest(cands)
            elif kind in ('optocoupler', 'magnetic'):
                if da is None:
                    da, db = _domain(design, roles_, grounds, a), _domain(design, roles_, grounds, b)
                nets = {p['net'] for p in pins.values()}
                sa = [da[x] for x in nets if x in da and x not in db]
                sb = [db[x] for x in nets if x in db and x not in da]
                if sa and sb:
                    via = list(dict.fromkeys(_fewest(sa) + _fewest(sb)))
            elif len(pins) == 2:
                (p1, p2) = list(pins.values())
                via = _fewest([list(dict.fromkeys(ra[x] + rb[y]))
                               for x, y in ((p1['net'], p2['net']), (p2['net'], p1['net']))
                               if x in ra and y in rb])
            if via is not None:
                bridges.append({'ref': ref, 'value': part['value'], 'kind': kind, 'via': via})
        out.append({'a': a, 'b': b, 'bridges': bridges})
    return out


# ---------------------------------------------------------------- facts
_SUPPLY_FN = re.compile(r'(VCC|VDD|VIN|IN|V\+|VS|AVDD|DVDD|VBAT)', re.I)
_GATE_FN, _DRAIN_FN, _SOURCE_FN = ('G', 'B'), ('D', 'C'), ('S', 'E')


def _nat(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]


def _two_pin(design, roles_, role):
    """[(ref, net1, net2)] for every two-pin part with this role, sorted by ref."""
    return [(r, *[p['net'] for p in design['parts'][r]['pins'].values()])
            for r in sorted(design['parts'], key=_nat)
            if roles_.get(r) == role and len(design['parts'][r]['pins']) == 2]


def _merge(*vias):
    return list(dict.fromkeys(l for v in vias for l in v))


class _Ctx:
    """Shared lookups for the fact builders: roles, ground nets, link reach (cached) and the set of
    nets that are, or are joined by links to, a ground (kind 'ground') or any ground/chassis."""

    def __init__(self, design, brief):
        self.d, self.brief = design, brief
        self.roles = roles(design, brief)
        self.grounds = ground_nets(design, brief)
        self._reach = {}
        self.gset = {n for g, k in self.grounds.items() if k == 'ground' for n in self.reach(g)}
        self.aset = {n for g in self.grounds for n in self.reach(g)}
        self.caps = _two_pin(design, self.roles, 'capacitor')

    def reach(self, net):
        if net not in self._reach:
            self._reach[net] = _reach(self.d, self.roles, net)
        return self._reach[net]

    def pins_on(self, net, role):
        return [(r, p) for r, p in self.d['nets'].get(net, []) if self.roles.get(r) == role]

    def land(self, via0, y, kinds):
        """Where net `y` lands on a ground of one of `kinds`: (ground net, links crossed from the
        part's start `via0` to it), the fewest links first, or None."""
        cands = [(_merge(via0, self.reach(g)[y]), g) for g, k in self.grounds.items()
                 if k in kinds and y in self.reach(g)]
        if not cands:
            return None
        via, g = min(cands, key=lambda t: (len(t[0]), sorted(t[0]), t[1]))
        return g, via

    def caps_to(self, net, kinds, local=None):
        """Capacitors from reach(net) (only the nets in `local`, if given) to a ground net of one of
        `kinds`: [{'ref', 'value', 'to', 'via'}] with `via` the links crossed on both sides, the
        fewest first. A capacitor whose other pin is also in reach(net) is not one."""
        rn = self.reach(net)
        out = {}
        for r, a, b in self.caps:
            for x, y in ((a, b), (b, a)):
                if x not in rn or y in rn or (local is not None and x not in local):
                    continue
                hit = self.land(rn[x], y, kinds)
                if hit and (r not in out or (len(hit[1]), sorted(hit[1])) < (len(out[r]['via']), sorted(out[r]['via']))):
                    out[r] = {'ref': r, 'value': self.d['parts'][r]['value'], 'to': hit[0], 'via': hit[1]}
        return sorted(out.values(), key=lambda e: _nat(e['ref']))


def _fact(kind, key, refs, nets, **fields):
    return {'id': f'{kind}:{key}', 'kind': kind, 'refs': sorted(set(refs), key=_nat),
            'nets': sorted({n for n in nets if n}), **fields}


def _pair_facts(c):
    out = []
    for gp in ground_pairs(c.d, c.roles, c.grounds):
        out.append(_fact('sch.ground_pair', f"{gp['a']}|{gp['b']}", [b['ref'] for b in gp['bridges']],
                         [gp['a'], gp['b']], a=gp['a'], b=gp['b'], bridges=gp['bridges']))
    return out


def _pin_net(part, fns):
    return next((p['net'] for p in part['pins'].values() if p['fn'] in fns), None)


def _switch_facts(c):
    out = []
    for ref in sorted(c.d['parts'], key=_nat):
        if c.roles[ref] != 'switch':
            continue
        part = c.d['parts'][ref]
        gate, drain, source = (_pin_net(part, f) for f in (_GATE_FN, _DRAIN_FN, _SOURCE_FN))
        series, pulldown = [], []
        if gate:
            rg = c.reach(gate)
            rs = c.reach(source) if source else {}
            for r, a, b in _two_pin(c.d, c.roles, 'resistor'):
                for x, y in ((a, b), (b, a)):
                    if x not in rg or y in rg:
                        continue
                    value = c.d['parts'][r]['value']
                    if y in rs or y in c.aset:
                        pulldown.append({'ref': r, 'value': value})
                        break
                    ry = c.reach(y)
                    via = _fewest([_merge(rg[x], ry[n]) for n in ry
                                   if n not in c.aset and c.pins_on(n, 'ic')])
                    if via is not None:
                        series.append({'ref': r, 'value': value, 'via': via})
                    break
        out.append(_fact('sch.switch', ref, [ref] + [g['ref'] for g in series + pulldown],
                         [gate, drain, source], gate_net=gate, drain_net=drain, source_net=source,
                         gate_series=series, gate_pulldown=pulldown))
    return out


def _snubbers(c, an, ka):
    """Series R-C pairs between the anode and cathode nets: [{'r', 'c', 'via'}]. The inner pins of R and C
    may be on one net or on nets joined by links, and the joined inner nets may carry test points and
    mechanical parts, nothing else; `via` merges the links on the anode side, the middle and the cathode side."""
    ra, rk = c.reach(an), c.reach(ka)
    inert = ('link', 'testpoint', 'mechanical')
    found = {}
    for r, ra_, rb_ in _two_pin(c.d, c.roles, 'resistor'):
        for mr, fr in ((ra_, rb_), (rb_, ra_)):
            mid = c.reach(mr)
            others = {q for n in mid for q, _ in c.d['nets'].get(n, []) if q != r and c.roles.get(q) not in inert}
            if fr in mid or len(others) != 1:
                continue
            cc = next(iter(others))
            pins = c.d['parts'][cc]['pins']
            if c.roles.get(cc) != 'capacitor' or len(pins) != 2:
                continue
            for mc, fc in ((p['net'], q['net']) for p, q in (tuple(pins.values()), tuple(pins.values())[::-1])):
                if mc not in mid or fc in mid:
                    continue
                for u, v, ru, rv in ((fr, fc, ra, rk), (fr, fc, rk, ra)):
                    if u in ru and v in rv:
                        via = _merge(ru[u], mid[mc], rv[v])
                        if (r, cc) not in found or len(via) < len(found[(r, cc)]):
                            found[(r, cc)] = via
                        break
    return [{'r': r, 'c': cc, 'via': v} for (r, cc), v in sorted(found.items(), key=lambda kv: (_nat(kv[0][0]), _nat(kv[0][1])))]


def _rectifier_facts(c):
    mag = {n for r, p in c.d['parts'].items() if c.roles[r] == 'magnetic' for n in (q['net'] for q in p['pins'].values())}
    mreach = {n for m in mag for n in c.reach(m)}
    out = []
    for ref, a, b in _two_pin(c.d, c.roles, 'diode'):
        part = c.d['parts'][ref]
        for x, y in ((a, b), (b, a)):
            if x in mreach and c.caps_to(y, ('ground',)):
                break
        else:
            continue
        an = next((p['net'] for p in part['pins'].values() if p['fn'] == 'A'), None)
        ka = next((p['net'] for p in part['pins'].values() if p['fn'] == 'K'), None)
        if an is None or ka is None:
            pins = part['pins']
            if part['lib'].startswith('Device:D') and '1' in pins and '2' in pins:
                an, ka = pins['2']['net'], pins['1']['net']      # KiCad Device:D: pin 1 is K, pin 2 is A
            else:
                an, ka = a, b
        snub = _snubbers(c, an, ka)
        out.append(_fact('sch.rectifier', ref, [ref] + [s[k] for s in snub for k in 'rc'] + [l for s in snub for l in s['via']], [an, ka],
                         anode_net=an, cathode_net=ka, snubber=snub))
    return out


def _supply_facts(c):
    out = []
    for ref in sorted(c.d['parts'], key=_nat):
        if c.roles[ref] != 'ic':
            continue
        for pin in sorted(c.d['parts'][ref]['pins'], key=_nat):
            p = c.d['parts'][ref]['pins'][pin]
            if not (p['fn'] and _SUPPLY_FN.fullmatch(p['fn'])):
                continue
            caps = c.caps_to(p['net'], ('ground',))
            direct = [k for k in caps if not k['via']]
            out.append(_fact('sch.supply_pin', f'{ref}.{pin}', [ref] + [k['ref'] for k in caps] + [l for k in caps for l in k['via']], [p['net']],
                             net=p['net'], fn=p['fn'], caps=caps, count=len(direct),
                             count_via_links=len(caps) - len(direct)))
    return out


def _offboard_facts(c):
    skip = ('capacitor', 'testpoint', 'mechanical', 'connector')
    out = []
    for ref in sorted(c.d['parts'], key=_nat):
        if c.roles[ref] != 'connector':
            continue
        for pin in sorted(c.d['parts'][ref]['pins'], key=_nat):
            net = c.d['parts'][ref]['pins'][pin]['net']
            rn = c.reach(net)
            is_gnd = net in c.grounds
            gvia = [] if is_gnd else (_fewest([rn[g] for g in c.grounds if g in rn]) or [])
            # Parts are looked for on the net and the nets joined to it by links, but not on the
            # grounds that a link reaches: a pin behind a bypass link is not 'on' the whole ground.
            local = set(rn) if is_gnd else {n for n in rn if n not in c.grounds}
            series, prot = [], []
            for r, part in sorted(c.d['parts'].items(), key=lambda kv: _nat(kv[0])):
                kind = c.roles[r]
                nets_ = [q['net'] for q in part['pins'].values()]
                if is_gnd or r == ref or kind in skip or not local.intersection(nets_):
                    continue
                item = {'ref': r, 'value': part['value'], 'kind': kind}
                if kind == 'link':
                    if net in nets_:             # links sitting on this very net, e.g. a bypass
                        series.append(item)
                elif kind == 'inductor':
                    series.append(item)          # chokes and ferrites of any pin count
                elif len(nets_) == 2:
                    a, b = nets_
                    for x, y in ((a, b), (b, a)):
                        if x in local and y not in local:
                            if y not in c.aset:
                                series.append(item)
                            elif kind == 'diode':
                                hit = c.land(rn.get(x, []), y, ('ground', 'chassis'))
                                prot.append({**item, 'to': hit[0], 'via': hit[1]})
                            break
            shunt = c.caps_to(net, ('ground', 'chassis'), None if is_gnd else local)
            out.append(_fact('sch.offboard', f'{ref}.{pin}',
                             [ref] + [i['ref'] for i in series + shunt + prot] + gvia + [l for i in shunt + prot for l in i['via']], [net],
                             net=net, ground=is_gnd, ground_via=gvia, series=series, shunt_caps=shunt,
                             protection=prot))
    return out


def facts(design, brief):
    """Everything the schematic states, with no opinion: {'stage', 'parts', 'nets', 'facts'}.
    Fact ids are kind + ':' + key and do not change between runs."""
    c = _Ctx(design, brief or {})
    allf = _pair_facts(c) + _switch_facts(c) + _rectifier_facts(c) + _supply_facts(c) + _offboard_facts(c)
    return {'stage': 'schematic',
            'parts': {r: {'value': design['parts'][r]['value'], 'role': c.roles[r],
                          'dnp': bool(design['parts'][r].get('dnp'))}
                      for r in sorted(design['parts'], key=_nat)},
            'nets': sorted(design['nets']), 'grounds': dict(sorted(c.grounds.items())), 'facts': allf}


# ---------------------------------------------------------------- understanding page
def _join(items, fmt):
    return ', '.join(fmt(i) for i in items) if items else 'none'


def understood(facts_, design, brief, lang='en'):
    """One page of Markdown that says what the netlist was understood to be, so the reader can
    correct it before any finding is written. Only 'en' is written; other languages get English."""
    by = {}
    for f in facts_['facts']:
        by.setdefault(f['kind'], []).append(f)
    parts = facts_['parts']
    via = lambda v: f" via {', '.join(v)}" if v else ''
    cap = lambda k: f"{nm(k['ref'])} {k['value']} to {k['to']}{via(k['via'])}"
    nm = lambda r: r + (' (not fitted)' if parts.get(r, {}).get('dnp') else '')
    L = ['# What was understood from the schematic', '',
         f"{len(parts)} parts and {len(facts_['nets'])} nets. Link positions (jumpers, option headers) are "
         'unknown: bridges and paths through a link are shown as possible, with the link named. '
         
         'Parts marked do-not-populate in the schematic are shown as "(not fitted)".', '']

    L += ['## Ground domains', '']
    pairs = by.get('sch.ground_pair', [])
    gr = facts_.get('grounds', {})
    if not gr:
        L.append('- No ground or chassis net found.')
    else:
        L.append(f"- Ground and chassis nets: {', '.join(f'{n} ({k})' for n, k in sorted(gr.items()))}.")
    if len(gr) == 1:
        L.append('- Only one ground or chassis net, so there is nothing to bridge.')
    for f in pairs:
        if f['bridges']:
            what = _join(f['bridges'], lambda b: f"{nm(b['ref'])} {b['value']} ({b['kind']}{via(b['via'])})")
            L.append(f"- {f['a']} and {f['b']} are bridged by: {what}.")
        else:
            L.append(f"- {f['a']} and {f['b']}: no part joins them.")

    L += ['', '## Switches', '']
    if not by.get('sch.switch'):
        L.append('- No switch found.')
    for f in by.get('sch.switch', []):
        L.append(f"- {f['id'].split(':', 1)[1]} {parts[f['id'].split(':', 1)[1]]['value']}: gate {f['gate_net']}, "
                 f"drain {f['drain_net']}, source {f['source_net']}. Gate series: "
                 f"{_join(f['gate_series'], lambda g: nm(g['ref']) + ' ' + g['value'] + via(g['via']))}. Gate pulldown: "
                 f"{_join(f['gate_pulldown'], lambda g: nm(g['ref']) + ' ' + g['value'])}.")

    L += ['', '## Rectifiers', '']
    if not by.get('sch.rectifier'):
        L.append('- No rectifier found.')
    for f in by.get('sch.rectifier', []):
        ref = f['id'].split(':', 1)[1]
        L.append(f"- {nm(ref)} {parts[ref]['value']}: anode {f['anode_net']}, cathode {f['cathode_net']}. Snubber: "
                 f"{_join(f['snubber'], lambda s: nm(s['r']) + ' + ' + nm(s['c']) + via(s['via']))}.")

    L += ['', '## ICs and supplies', '']
    ics = [r for r, p in parts.items() if p['role'] == 'ic']
    if not ics:
        L.append('- No IC found.')
    for r in ics:
        sup = [f for f in by.get('sch.supply_pin', []) if f['id'].split(':', 1)[1].split('.')[0] == r]
        if not sup:
            L.append(f"- {r} {parts[r]['value']}: no supply pin recognised.")
        for f in sup:
            L.append(f"- {r} {parts[r]['value']}: pin {f['id'].rsplit('.', 1)[1]} ({f['fn']}) on {f['net']}, "
                     f"{f['count']} capacitor(s) directly to ground: "
                     f"{_join([k for k in f['caps'] if not k['via']], cap)}; "
                     f"{f['count_via_links']} through links: {_join([k for k in f['caps'] if k['via']], cap)}.")

    L += ['', '## Connectors and what leaves the board', '',
          '"Parts on the net" are the first parts met from the pin: inductors and ferrites of any pin count, '
          'links on the net, and other two-pin parts that are not capacitors and whose other end is not a '
          'ground. It does not mean they form a series path.', '']
    if not by.get('sch.offboard'):
        L.append('- No connector found.')
    for f in by.get('sch.offboard', []):
        ref = f['id'].split(':', 1)[1]
        head = f"- {ref} {parts[ref.split('.')[0]]['value']}: net {f['net']}"
        if f['ground']:
            L.append(f"{head} is a ground or chassis net. Capacitors to other ground or chassis nets: "
                     f"{_join(f['shunt_caps'], cap)}.")
            continue
        if f['ground_via']:
            head += f", joined to a ground or chassis net through {', '.join(f['ground_via'])}"
        L.append(f"{head}. Parts on the net: "
                 f"{_join(f['series'], lambda s: nm(s['ref']) + ' ' + s['value'] + ' (' + s['kind'] + ')')}"
                 ". "
                 f"Capacitors to ground or chassis: "
                 f"{_join(f['shunt_caps'], cap)}. Diodes to ground or chassis: "
                 f"{_join(f['protection'], lambda s: nm(s['ref']) + ' ' + s['value'] + ' to ' + s['to'] + via(s['via']))}.")

    L += ['', '## Could not place', '']
    other = [r for r, p in parts.items() if p['role'] == 'other']
    L.append(f"- Parts with no role: {_join(other, lambda r: r + ' ' + parts[r]['value'])}.")
    return '\n'.join(L) + '\n'
