#!/usr/bin/env python3
"""pcbreview: deterministic engine of CopperHawk.

Reads a KiCad 10 project, runs kicad-cli (DRC with schematic parity, ERC, netlist),
evaluates the rules in kb/rules.toml, scores them (see SCORING below) and writes
audit.json + report.md. Every number in the report comes from the design files or
from kicad-cli; nothing is estimated by eye.

usage: pcbreview.py audit <project dir | .kicad_pro> --fab <profile> [--out DIR]
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD_CLI = os.environ.get('KICAD_CLI') or shutil.which('kicad-cli') or str(Path.home() / '.local/bin/kicad-cli')

# ---------------------------------------------------------------- s-expressions
TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def parse_sexpr(text):
    stack = [[]]
    for m in TOKEN.finditer(text):
        t = m.group()
        if t == '(':
            stack.append([])
        elif t == ')':
            node = stack.pop()
            stack[-1].append(node)
        elif t[0] == '"':
            stack[-1].append(t[1:-1].replace('\\"', '"').replace('\\\\', '\\'))
        else:
            stack[-1].append(t)
    return stack[0][0]


def kids(node, tag):
    return [k for k in node if isinstance(k, list) and k and k[0] == tag]


def first(node, tag):
    k = kids(node, tag)
    return k[0] if k else None


def hidden(node):
    """KiCad 10 writes (hide yes); older files a bare 'hide' atom (also inside effects)."""
    eff = first(node, 'effects') or []
    return any(k == 'hide' or k == ['hide', 'yes'] for k in list(node) + list(eff))


# ---------------------------------------------------------------- design model
def load_board(path):
    b = parse_sexpr(Path(path).read_text(encoding='utf-8'))
    fps, texts = [], []
    for f in kids(b, 'footprint'):
        at = first(f, 'at')
        fx, fy = float(at[1]), float(at[2])
        ang = math.radians(float(at[3])) if len(at) > 3 else 0.0
        side = 'B' if first(f, 'layer')[1].startswith('B.') else 'F'
        props = {p[1]: p[2] for p in kids(f, 'property')}
        for p in kids(f, 'fp_text'):          # KiCad <= 7 keeps reference/value as fp_text
            if p[1] in ('reference', 'value'):
                props.setdefault(p[1].capitalize(), p[2])
        ref = props.get('Reference', '?')
        pads = []
        for p in kids(f, 'pad'):
            pat, size, drill, net = first(p, 'at'), first(p, 'size'), first(p, 'drill'), first(p, 'net')
            px, py = float(pat[1]), float(pat[2])
            # KiCad RotatePoint (y down, angle counter-clockwise on screen); back-side pads are stored mirrored already
            x = fx + px * math.cos(ang) + py * math.sin(ang)
            y = fy - px * math.sin(ang) + py * math.cos(ang)
            dnum = [float(v) for v in (drill or [])[1:] if isinstance(v, str) and re.fullmatch(r'[\d.]+', v)]
            pang = float(pat[3]) if len(pat) > 3 else 0.0   # absolute pad angle (includes the footprint's)
            pads.append({'ref': ref, 'num': p[1], 'kind': p[2], 'x': x, 'y': y, 'side': side, 'angle': pang,
                         'w': float(size[1]), 'h': float(size[2]), 'drill': min(dnum) if dnum else 0.0,
                         'net': net[-1] if net else ''})
        # courtyard bbox: graphics are stored like pads (back side already mirrored), same transform
        cpts = [(float(q[1]), float(q[2])) for g in f if isinstance(g, list) and g[0] in ('fp_line', 'fp_rect', 'fp_poly', 'fp_arc')
                and (first(g, 'layer') or ['', ''])[1].endswith('CrtYd')
                for q in [first(g, k) for k in ('start', 'mid', 'end')] + kids(first(g, 'pts') or [], 'xy') if q]
        cpts = [(fx + x * math.cos(ang) + y * math.sin(ang), fy - x * math.sin(ang) + y * math.cos(ang)) for x, y in cpts]
        crtyd = (min(x for x, _ in cpts), min(y for _, y in cpts), max(x for x, _ in cpts), max(y for _, y in cpts)) if cpts else None
        fps.append({'ref': ref, 'value': props.get('Value', ''), 'lib': f[1], 'side': side, 'x': fx, 'y': fy, 'pads': pads,
                    'crtyd': crtyd})
        for p in kids(f, 'property') + kids(f, 'fp_text'):
            texts.append(_silk_text(p, ref))
    for t in kids(b, 'gr_text'):
        texts.append(_silk_text(t, 'board'))
    names = {n[1]: n[2] for n in kids(b, 'net') if len(n) > 2}   # KiCad <= 9 numbers the nets; 10 writes names

    def netname(node):
        n = first(node, 'net')
        return names.get(n[1], n[1]) if n else ''

    vias = []
    for v in kids(b, 'via'):
        size, drill, at = first(v, 'size'), first(v, 'drill'), first(v, 'at')
        vias.append({'size': float(size[1]), 'drill': float(drill[1]), 'at': at[1:3],
                     'x': float(at[1]), 'y': float(at[2]), 'net': netname(v)})
    tracks = []
    for s in kids(b, 'segment'):
        a, e = first(s, 'start'), first(s, 'end')
        tracks.append({'a': (float(a[1]), float(a[2])), 'b': (float(e[1]), float(e[2])), 'w': float(first(s, 'width')[1]),
                       'layer': first(s, 'layer')[1], 'net': netname(s)})
    # ponytail: outline as its bounding box; a non-rectangular board needs a point-in-polygon distance
    epts = [(float(q[1]), float(q[2])) for g in b if isinstance(g, list) and g[0].startswith('gr_')
            and (first(g, 'layer') or ['', ''])[1] == 'Edge.Cuts' for q in (first(g, 'start'), first(g, 'end')) if q]
    edge = (min(x for x, _ in epts), min(y for _, y in epts), max(x for x, _ in epts), max(y for _, y in epts)) if epts else None
    setup = first(b, 'setup') or []
    smw = first(setup, 'solder_mask_min_width')
    stack = first(setup, 'stackup')
    return {'footprints': fps, 'edge': edge, 'texts': [t for t in texts if t], 'vias': vias, 'tracks': tracks,
            'solder_mask_min_width': float(smw[1]) if smw else 0.0,
            'stackup': stack, 'copper_layers': [l[1] for l in (first(b, 'layers') or [])[1:]
                                               if isinstance(l, list) and l[1].endswith('.Cu')]}


def _silk_text(node, owner):
    layer = first(node, 'layer')
    if not layer or not layer[1].endswith('SilkS') or hidden(node):
        return None
    font = first(first(node, 'effects') or [], 'font') or []
    size, thick = first(font, 'size'), first(font, 'thickness')
    h = float(size[1]) if size else 1.0
    # no (thickness): KiCad's default pen is text size / 8 (GetPenSizeForNormal)
    return {'owner': owner, 'text': node[1] if node[0] == 'gr_text' else node[2], 'layer': layer[1],
            'height': h, 'thickness': float(thick[1]) if thick else h / 8}


def load_netlist(path):
    """(ref, pin) -> pin function without KiCad's '_<n>' de-duplication suffix."""
    n = parse_sexpr(Path(path).read_text(encoding='utf-8'))
    fn = {}
    for net in kids(first(n, 'nets'), 'net'):
        for node in kids(net, 'node'):
            pf = first(node, 'pinfunction')
            if pf:
                fn[(first(node, 'ref')[1], first(node, 'pin')[1])] = re.sub(r'_\d+$', '', pf[1])
    return fn


def kicad(*args):
    r = subprocess.run([KICAD_CLI, *args], capture_output=True, text=True)
    if r.returncode not in (0, 5):   # 5 = violations found
        raise RuntimeError(f'kicad-cli {" ".join(args[:3])} failed: {r.stderr.strip() or r.stdout.strip()}')


def export_netlist(sch, out):
    """Export the schematic's netlist (kicadsexpr) to out/netlist.net and return its path."""
    out.mkdir(parents=True, exist_ok=True)
    kicad('sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', str(out / 'netlist.net'), str(sch))
    return out / 'netlist.net'


def collect(project, out):
    pro = Path(project)
    if pro.is_dir():
        pro = next(pro.glob('*.kicad_pro'))
    pcb, sch = pro.with_suffix('.kicad_pcb'), pro.with_suffix('.kicad_sch')
    out.mkdir(parents=True, exist_ok=True)
    kicad('pcb', 'drc', '--schematic-parity', '--severity-all', '--format', 'json', '--units', 'mm',
          '-o', str(out / 'drc.json'), str(pcb))
    kicad('sch', 'erc', '--severity-all', '--format', 'json', '--units', 'mm', '-o', str(out / 'erc.json'), str(sch))
    export_netlist(sch, out)
    return {'project': pro, 'board': load_board(pcb), 'pinfn': load_netlist(out / 'netlist.net'),
            'drc': json.loads((out / 'drc.json').read_text()), 'erc': json.loads((out / 'erc.json').read_text()),
            'pro': json.loads(pro.read_text())}


# ---------------------------------------------------------------- helpers for checks
GND = re.compile(r'(^|/)(GND|VSS|PGND|AGND|DGND)\w*$', re.I)


def farads(value):
    """'2.2u', '4u7', '100nF', '10µF/25V' -> farads (None if not a capacitance)."""
    m = re.match(r'\s*(\d+(?:[.,]\d+)?)\s*([pnuµm])(\d*)', value)
    if not m:
        return None
    base = float(m.group(1).replace(',', '.') + ('.' + m.group(3) if m.group(3) else ''))
    return base * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6, 'm': 1e-3}[m.group(2)]


def dist(a, b):
    return math.hypot(a['x'] - b['x'], a['y'] - b['y'])


def half_extents(p):
    """Axis-aligned half width/height of a pad (rotated bounding box)."""
    r = math.radians(p.get('angle', 0.0))
    c, s = abs(math.cos(r)), abs(math.sin(r))
    return (p['w'] * c + p['h'] * s) / 2, (p['w'] * s + p['h'] * c) / 2


def gap(a, b):
    """Copper-to-copper gap between two pads (bounding boxes): the shortest track that can join them."""
    ax, ay = half_extents(a)
    bx, by = half_extents(b)
    dx = max(0.0, abs(a['x'] - b['x']) - ax - bx)
    dy = max(0.0, abs(a['y'] - b['y']) - ay - by)
    return math.hypot(dx, dy)


def where(p):
    return f"{p['ref']}.{p['num']} ({p['x']:.2f}, {p['y']:.2f}) {'top' if p['side'] == 'F' else 'bottom'}"


def graded(d, ok):
    """1 up to `ok` mm, linear down to 0 at 2*ok."""
    return max(0.0, min(1.0, (2 * ok - d) / ok))


XTAL = re.compile(r'crystal|xtal|resonator|\d\s*[mk]hz', re.I)


def crystals(ctx):
    """Crystals: Y/X references whose footprint or value says crystal (a 'Y1' can also be a Y safety capacitor)."""
    return [f for f in ctx['board']['footprints']
            if f['ref'][:1] in 'XY' and (XTAL.search(f['lib']) or XTAL.search(f['value']))]


def caps_between(ctx, net):
    """Capacitor pads on `net` whose other pad is on a ground net."""
    out = []
    for f in ctx['board']['footprints']:
        if not f['ref'].startswith('C') or len(f['pads']) != 2:
            continue
        a, b = f['pads']
        for p, q in ((a, b), (b, a)):
            if p['net'] == net and GND.search(q['net'] or ''):
                out.append((f, p))
    return out


def ic_pins(ctx, prefix):
    """{ref: [pad]} of pads whose schematic pin function starts with prefix."""
    out = {}
    for f in ctx['board']['footprints']:
        for p in f['pads']:
            if ctx['pinfn'].get((f['ref'], p['num']), '').upper().startswith(prefix):
                out.setdefault(f['ref'], []).append(p)
    return out


def drc_items(ctx, types):
    return [v for v in ctx['drc'].get('violations', []) if v['type'] in types]


def fmt_violation(v):
    its = v.get('items') or [{}]
    pos = its[0].get('pos', {})
    what = ' <-> '.join(i.get('description', '') for i in its) or v.get('description', '')
    return f"{v['type']}: {what} @ ({pos.get('x', 0):.2f}, {pos.get('y', 0):.2f})"


def result(score, items=(), measured='', note=''):
    return {'status': 'pass' if score >= 1 else 'fail', 'score': round(score, 3),
            'measured': measured, 'items': list(items), 'note': note}


# ---------------------------------------------------------------- circuit tags (rule applicability)
def tags(ctx):
    t = {'any'}
    nets = {p['net'] for f in ctx['board']['footprints'] for p in f['pads']}
    if any(len(v) >= 3 for v in ic_pins(ctx, 'VDD').values()):
        t.add('mcu')
    if ic_pins(ctx, 'VCAP'):
        t.add('vcap')
    if set(ic_pins(ctx, 'VIN')) & set(ic_pins(ctx, 'SW')) or set(ic_pins(ctx, 'VIN')) & set(ic_pins(ctx, 'PH')):
        t.add('buck')
    if crystals(ctx):
        t.add('crystal')
    if any(re.search(r'USB|(^|/)D[PM]$|D\+|D-', n, re.I) for n in nets):
        t.add('usb')
    if any(re.search(r'SDMMC|SDIO|(^|/)SD_', n, re.I) for n in nets):
        t.add('sdmmc')
    if any(f['ref'].startswith('H') for f in ctx['board']['footprints']):
        t.add('mounting_holes')
    if occupancy(ctx['board']) >= DENSE:
        t.add('dense')
    return t


DENSE = 0.5     # own: courtyards cover half of both sides -> space is the constraint, part choice is worth a look


def occupancy(b):
    """Courtyard area of all parts over the area of both board sides (bounding boxes, so a slight overestimate)."""
    if not b['edge']:
        return 0.0
    return sum(_area(f['crtyd']) for f in b['footprints'] if f['crtyd']) / (2 * _area(b['edge']))


# ---------------------------------------------------------------- checks (one per implemented rule)
DFM_DRC = {'DFM-002': {'silk_over_copper'}, 'DFM-003': {'copper_edge_clearance'},
           'DFM-004': {'solder_mask_bridge'}, 'DFM-006': {'courtyards_overlap'},
           'DFM-008': {'silk_overlap', 'silk_edge_clearance'}}


def ver_001(ctx, fab):
    mapped = set().union(*DFM_DRC.values())
    errs = [v for v in ctx['drc'].get('violations', []) if v['severity'] == 'error' and v['type'] not in mapped]
    return result(0 if errs else 1, [fmt_violation(v) for v in errs], f'{len(errs)} DRC errors')


def ver_002(ctx, fab):
    p = ctx['drc'].get('schematic_parity', [])
    return result(0 if p else 1, [fmt_violation(v) for v in p], f'{len(p)} parity issues')


def ver_003(ctx, fab):
    u = ctx['drc'].get('unconnected_items', [])
    return result(0 if u else 1, [fmt_violation(v) for v in u[:15]], f'{len(u)} unconnected items')


def ver_004(ctx, fab):
    v = [x for s in ctx['erc'].get('sheets', []) for x in s.get('violations', []) if x['severity'] == 'error']
    return result(0 if v else 1, [fmt_violation(x) for x in v], f'{len(v)} ERC errors')


def ver_005(ctx, fab):
    rules = ctx['pro']['board']['design_settings']['rules']
    need = [('min_track_width', rules.get('min_track_width', 0), fab['min_track_width']),
            ('min_clearance', rules.get('min_clearance', 0), fab['min_clearance']),
            ('min_via_diameter', rules.get('min_via_diameter', 0), fab['min_via_diameter']),
            ('min_through_hole_diameter', rules.get('min_through_hole_diameter', 0), fab['min_via_drill']),
            ('min_via_annular_width', rules.get('min_via_annular_width', 0), fab['min_via_annular']),
            ('min_hole_to_hole', rules.get('min_hole_to_hole', 0), fab['min_hole_to_hole']),
            ('min_hole_clearance', rules.get('min_hole_clearance', 0), fab['min_hole_clearance']),
            ('min_copper_edge_clearance', rules.get('min_copper_edge_clearance', 0), fab['min_copper_edge_clearance'])]
    for nc in ctx['pro'].get('net_settings', {}).get('classes', []):
        for key, lim in (('clearance', 'min_clearance'), ('track_width', 'min_track_width'),
                         ('via_diameter', 'min_via_diameter'), ('via_drill', 'min_via_drill')):
            if nc.get(key) is not None:
                need.append((f"netclass {nc['name']}.{key}", nc[key], fab[lim]))
    bad = [f'{k} = {v} mm < fab {lim} mm' for k, v, lim in need if v + 1e-9 < lim]
    return result(1 - len(bad) / len(need), bad, f'{len(need) - len(bad)}/{len(need)} constraints at or above fab limits')


def ver_006(ctx, fab):
    st = ctx['board']['stackup']
    if not st:
        return result(0, [], 'no stackup in Board Setup', 'Board Setup > Physical Stackup is empty')
    diel = [l for l in kids(st, 'layer') if (first(l, 'type') or ['', ''])[1] in ('core', 'prepreg')]
    thick = sum(float((first(l, 'thickness') or [0, 0])[1]) for l in kids(st, 'layer') if first(l, 'thickness'))
    ok = len(diel) == len(ctx['board']['copper_layers']) - 1 and any(abs(thick - t) <= 0.1 * t for t in fab['board_thickness'])
    return result(1 if ok else 0, [], f'{len(diel)} dielectrics, total {thick:.2f} mm')


def dfm_001(ctx, fab):
    t = ctx['board']['texts']
    bad = [f"{x['owner']} '{x['text']}' on {x['layer']}: {x['height']:.2f} mm high, {x['thickness']:.3f} mm stroke"
           for x in t if x['height'] + 1e-9 < fab['min_silk_text_height'] or x['thickness'] + 1e-9 < fab['min_silk_line']]
    return result(1 - len(bad) / len(t) if t else 1, bad, f'{len(t) - len(bad)}/{len(t)} visible silk texts OK')


def dfm_drc(rule, setup_key=None, fab_key=None):
    def check(ctx, fab):
        v = drc_items(ctx, DFM_DRC[rule])
        items = [fmt_violation(x) for x in v]
        score = 0 if v else 1
        note = ''
        if setup_key:
            rules = ctx['pro']['board']['design_settings']['rules']
            val = ctx['board']['solder_mask_min_width'] if setup_key == 'solder_mask_min_width' else rules.get(setup_key, 0)
            if val + 1e-9 < fab[fab_key]:
                score = 0
                note = (f'Board Setup {setup_key} = {val} mm < fab {fab[fab_key]} mm, '
                        f'so DRC cannot see violations between them')
        return result(score, items, f'{len(v)} DRC {"/".join(sorted(DFM_DRC[rule]))}', note)
    return check


def dfm_005(ctx, fab):
    rings = []
    for f in ctx['board']['footprints']:
        smd = {p['num'] for p in f['pads'] if p['kind'] == 'smd'}
        for p in f['pads']:
            if p['kind'] == 'thru_hole' and p['drill']:
                # a plated hole sharing its number with an SMD pad is a thermal via of that pad: via limits apply
                lim = fab['min_via_annular'] if p['num'] in smd else fab['min_pth_annular']
                rings.append((f"{p['ref']}.{p['num']}", (min(p['w'], p['h']) - p['drill']) / 2, lim))
    rings += [(f"via @ {v['at']}", (v['size'] - v['drill']) / 2, fab['min_via_annular']) for v in ctx['board']['vias']]
    bad = [f'{n}: ring {r:.3f} mm < {lim} mm' for n, r, lim in rings if r + 1e-9 < lim]
    return result(1 - len(bad) / len(rings) if rings else 1, bad, f'{len(rings) - len(bad)}/{len(rings)} plated rings OK')


def assign_caps(pins, caps):
    """Greedy one-capacitor-per-pin assignment by distance: [(pin, cap_pad or None, d)]."""
    pairs = sorted(((gap(p, c), i, j) for i, p in enumerate(pins) for j, (_, c) in enumerate(caps)
                    if c['net'] == p['net']), key=lambda x: x[0])
    used_p, used_c, out = set(), set(), {}
    for d, i, j in pairs:
        if i not in used_p and j not in used_c:
            used_p.add(i); used_c.add(j); out[i] = (caps[j][1], d)
    return [(p, *out.get(i, (None, math.inf))) for i, p in enumerate(pins)]


def plc_001(ctx, fab, ok=2.0):
    mcu = max(ic_pins(ctx, 'VDD').items(), key=lambda kv: len(kv[1]))
    pins = mcu[1] + ic_pins(ctx, 'VCAP').get(mcu[0], [])
    caps = [c for n in {p['net'] for p in pins} for c in caps_between(ctx, n)]
    rows = assign_caps(pins, caps)
    items = [f"{where(p)} {ctx['pinfn'][(p['ref'], p['num'])]} -> "
             + (f"{c['ref']} {d:.2f} mm{' (other side)' if c['side'] != p['side'] else ''}" if c else 'no capacitor left')
             for p, c, d in rows]
    score = sum(graded(d, ok) for _, _, d in rows) / len(rows)
    return result(score, [i for i, (_, _, d) in zip(items, rows) if d > ok],
                  f'{sum(d <= ok for _, _, d in rows)}/{len(rows)} supply pins of {mcu[0]} with own cap within {ok} mm (pad gap)')


def plc_003(ctx, fab, ok=5.0):
    fps = ctx['board']['footprints']

    def ic_pads(net):
        return [p for f in fps if f['ref'].startswith('U') for p in f['pads'] if p['net'] == net]

    rows = []
    for y in crystals(ctx):
        for yp in y['pads']:
            if not yp['net'] or GND.search(yp['net']):
                continue
            paths = [(gap(p, yp), f"{where(yp)} -> {where(p)}", p) for p in ic_pads(yp['net'])]
            # OSC_OUT often goes through a series resistor: crystal -> R -> IC pin
            for r in (f for f in fps if f['ref'].startswith('R') and len(f['pads']) == 2):
                a, b = r['pads']
                for near, far in ((a, b), (b, a)):
                    if near['net'] == yp['net']:
                        paths += [(gap(yp, near) + gap(far, p), f"{where(yp)} -> {r['ref']} -> {where(p)}", p)
                                  for p in ic_pads(far['net'])]
            if paths:
                d, txt, p = min(paths, key=lambda x: x[0])
                rows.append((d, f"{txt}: {d:.2f} mm" + (' (other side: through vias)' if p['side'] != yp['side'] else '')))
    if not rows:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'crystal not connected to an IC'}
    return result(sum(graded(d, ok) for d, _ in rows) / len(rows), [t for d, t in rows],
                  f'max crystal-to-pin path (pad gaps) {max(d for d, _ in rows):.2f} mm (target {ok} mm)')


def plc_006(ctx, fab, ok=2.0):
    rows = []
    for ref in set(ic_pins(ctx, 'VIN')) & (set(ic_pins(ctx, 'SW')) | set(ic_pins(ctx, 'PH'))):
        vin = ic_pins(ctx, 'VIN')[ref][0]
        sw = (ic_pins(ctx, 'SW').get(ref) or ic_pins(ctx, 'PH')[ref])[0]
        cin = caps_between(ctx, vin['net'])
        rows.append(('input cap', vin, min((c for _, c in cin), key=lambda c: gap(c, vin), default=None)))
        for prefix, what in (('D', 'catch diode'), ('L', 'inductor')):
            cand = [p for f in ctx['board']['footprints'] if f['ref'].startswith(prefix) for p in f['pads'] if p['net'] == sw['net']]
            rows.append((what, sw, min(cand, key=lambda c: gap(c, sw), default=None)))
    items = [f"{what}: {where(pin)} -> " + (f"{where(c)} gap {gap(c, pin):.2f} mm" if c else 'not found') for what, pin, c in rows]
    score = sum(graded(gap(c, pin), ok) if c else 0 for _, pin, c in rows) / len(rows)
    return result(score, items, f'buck parts within {ok} mm (pad gap) of their pins: '
                  f'{sum(1 for _, p, c in rows if c and gap(c, p) <= ok)}/{len(rows)}')


def dfm_011(ctx, fab, ok=0.2):
    """Via copper to SMD pad copper: room for a solder-mask dam (fab mask bridge + mask expansion)."""
    pads = [p for f in ctx['board']['footprints'] for p in f['pads'] if p['kind'] == 'smd']
    rows = []
    for v in ctx['board']['vias']:
        for p in pads:
            hx, hy = half_extents(p)
            g = math.hypot(max(0.0, abs(v['x'] - p['x']) - hx), max(0.0, abs(v['y'] - p['y']) - hy)) - v['size'] / 2
            if g < ok - 1e-3 and not (abs(v['x'] - p['x']) < hx and abs(v['y'] - p['y']) < hy):   # via-in-pad is DFM-009
                rows.append((g, f"via {v['net']} ({v['x']:.2f}, {v['y']:.2f}) to {where(p)} {p['net']}: {max(g, 0):.3f} mm"))
    if not ctx['board']['vias']:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'no vias'}
    rows.sort()
    near = len({t for _, t in rows})
    return result(max(0.0, 1 - near / max(1, len(ctx['board']['vias']))), [t for _, t in rows[:40]],
                  f'{near} via-pad pairs closer than {ok} mm (min {rows[0][0]:.3f} mm)' if rows else f'all vias >= {ok} mm from SMD pads')


# ---------------------------------------------------------------- RTC routing craft
def _chains(tracks):
    """Join segments of the same net and layer end to end: yields (net, [points]) polylines."""
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    by = {}
    for s in tracks:
        by.setdefault((s['net'], s['layer']), []).append(s)
    for (net, _), segs in by.items():
        ends = {}
        for i, s in enumerate(segs):
            for p in (s['a'], s['b']):
                ends.setdefault(key(p), []).append(i)
        for i, s in enumerate(segs):
            for p, q in ((s['a'], s['b']), (s['b'], s['a'])):
                nb = [j for j in ends[key(q)] if j != i]
                if len(nb) == 1 and len(ends[key(q)]) == 2:
                    o = segs[nb[0]]
                    r = o['b'] if key(o['a']) == key(q) else o['a']
                    yield net, p, q, r, s['w']


def _turn(p, q, r):
    """Direction change at q in degrees (0 = straight on, 90 = right angle, >90 = acute corner)."""
    a = math.atan2(q[1] - p[1], q[0] - p[0])
    b = math.atan2(r[1] - q[1], r[0] - q[0])
    return abs((math.degrees(b - a) + 180) % 360 - 180)


def rtc_001(ctx, fab, ok=1.3):
    """Routed copper per net against the shortest octilinear tree through its pads."""
    pads = {}
    for f in ctx['board']['footprints']:
        for p in f['pads']:
            if p['net'] and not GND.search(p['net']):
                pads.setdefault(p['net'], []).append((p['x'], p['y']))
    length = {}
    for s in ctx['board']['tracks']:
        length[s['net']] = length.get(s['net'], 0) + math.dist(s['a'], s['b'])

    def octi(a, b):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)

    rows = []
    for net, pts in pads.items():
        if len(pts) < 2 or net not in length:
            continue
        tree, seen, rest = 0.0, [pts[0]], pts[1:]      # Prim's MST: a lower bound for a single-layer route
        while rest:
            d, j = min((octi(a, b), j) for j, b in enumerate(rest) for a in seen)
            tree += d
            seen.append(rest.pop(j))
        if tree > 1.0:
            rows.append((length[net] / tree, net, length[net], tree))
    if not rows:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'no routed nets'}
    rows.sort(reverse=True)
    score = sum(1.0 if r <= ok else max(0.0, (2 - r) / (2 - ok)) for r, *_ in rows) / len(rows)
    return result(score, [f"{n}: {l:.1f} mm routed vs {t:.1f} mm direct (x{r:.2f})" for r, n, l, t in rows[:25] if r > ok],
                  f'{sum(1 for r, *_ in rows if r > ok)}/{len(rows)} nets longer than {ok}x their direct path')


def rtc_002(ctx, fab):
    """Jogs: a segment shorter than 3x the track width between two bends."""
    tr = ctx['board']['tracks']
    if not tr:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'no tracks'}
    bends = {}
    for net, p, q, r, w in _chains(tr):
        if _turn(p, q, r) > 1:
            bends.setdefault((round(q[0], 3), round(q[1], 3)), net)
    rows = []
    for s in tr:
        a, b = (round(s['a'][0], 3), round(s['a'][1], 3)), (round(s['b'][0], 3), round(s['b'][1], 3))
        if a in bends and b in bends and math.dist(s['a'], s['b']) < 3 * s['w']:
            rows.append(f"{s['net']} {s['layer']} ({s['a'][0]:.2f}, {s['a'][1]:.2f}): {math.dist(s['a'], s['b']):.2f} mm jog")
    return result(max(0.0, 1 - 5 * len(rows) / len(tr)), rows[:40], f'{len(rows)} jogs in {len(tr)} segments')


def rtc_003(ctx, fab, tol=20):
    """Track leaves an SMD pad along the pad's long axis, out of its short side."""
    rows, n = [], 0
    pads = [p for f in ctx['board']['footprints'] for p in f['pads'] if p['kind'] == 'smd' and p['w'] != p['h']]
    for s in ctx['board']['tracks']:
        for end, other in ((s['a'], s['b']), (s['b'], s['a'])):
            for p in pads:
                if p['net'] != s['net'] or math.dist(end, (p['x'], p['y'])) > 0.01 or math.dist(end, other) < 1e-6:
                    continue
                n += 1
                axis = p['angle'] + (0 if p['w'] > p['h'] else 90)
                d = math.degrees(math.atan2(-(other[1] - end[1]), other[0] - end[0])) - axis
                off = abs((d + 90) % 180 - 90)            # 0 = along the long axis
                if off > tol:
                    rows.append(f"{where(p)} {s['net']}: leaves {off:.0f} deg off the pad axis")
    if not n:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'no tracks start at pad centres'}
    return result(1 - len(rows) / n, rows[:40], f'{len(rows)}/{n} pad exits off-axis by more than {tol} deg')


def rtc_004(ctx, fab):
    """Corners: acute (< 90 deg inside angle) count fully, right angles at half weight."""
    tr = ctx['board']['tracks']
    if not tr:
        return {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [], 'note': 'no tracks'}
    seen, acute, right = set(), [], []
    for net, p, q, r, w in _chains(tr):
        k = (net, round(q[0], 3), round(q[1], 3))
        if k in seen:
            continue
        seen.add(k)
        a = _turn(p, q, r)
        if a > 91:
            acute.append(f"{net} ({q[0]:.2f}, {q[1]:.2f}): {180 - a:.0f} deg inside angle")
        elif a > 89:
            right.append(f"{net} ({q[0]:.2f}, {q[1]:.2f}): 90 deg")
    corners = max(1, len(seen))
    return result(max(0.0, 1 - (len(acute) + 0.5 * len(right)) / corners), acute[:25] + right[:15],
                  f'{len(acute)} acute and {len(right)} right-angle corners out of {len(seen)}')


def _edge_gap(c, e):
    """Courtyard bbox to the nearest board edge, 0 when it touches or overhangs."""
    return max(0.0, min(c[0] - e[0], c[1] - e[1], e[2] - c[2], e[3] - c[3]))


def _area(c):
    return (c[2] - c[0]) * (c[3] - c[1])


DEBUG = re.compile(r'SWD|SWCLK|JTAG|TC20[35]0|STDC|Tag.?Connect', re.I)


def plc_009(ctx, fab, ok=0.5):
    b = ctx['board']
    js = [f for f in b['footprints'] if f['ref'].startswith('J') and f['crtyd']
          and not DEBUG.search(f['lib'] + f['value'] + ' '.join(p['net'] for p in f['pads']))]
    if not js or not b['edge']:
        return {'status': 'not_applicable', 'score': None, 'measured': '', 'items': [], 'note': 'no cable connectors'}
    bad = [(f, _edge_gap(f['crtyd'], b['edge'])) for f in js if _edge_gap(f['crtyd'], b['edge']) > ok]
    return result(1 - len(bad) / len(js), [f"{f['ref']} {f['value']}: courtyard {d:.2f} mm from the edge" for f, d in bad],
                  f'{len(js) - len(bad)}/{len(js)} cable connectors on the edge (debug headers excluded)')


def cmp_001(ctx, fab, share=0.02, ok=0.5):
    """Bulky parts with a smaller way to do the same job: buttons (side-actuated on the edge) and debug headers (pads)."""
    b = ctx['board']
    board = _area(b['edge'])
    rows, n = [], 0
    for f in b['footprints']:
        if not f['crtyd']:
            continue
        a, d = _area(f['crtyd']), _edge_gap(f['crtyd'], b['edge'])
        big = a > share * board
        if f['ref'].startswith('SW'):
            n += 1
            if big or d > ok:
                rows.append(f"{f['ref']} {f['value']}: {a:.0f} mm2 ({100 * a / board:.1f} % of the board), {d:.1f} mm from the edge;"
                            ' a side-actuated switch on the edge takes ~12 mm2 and no inner area')
        elif f['ref'].startswith('J') and DEBUG.search(f['lib'] + f['value'] + ' '.join(p['net'] for p in f['pads'])):
            n += 1
            if big:
                rows.append(f"{f['ref']} {f['value']}: debug header {a:.0f} mm2 ({100 * a / board:.1f} % of the board);"
                            ' SWD pads (or a Tag-Connect footprint) on the edge do the same job if flashing is over USB')
    if not n:
        return {'status': 'not_applicable', 'score': None, 'measured': '', 'items': [], 'note': 'no switches or debug headers'}
    return result(1 - len(rows) / n, rows, f'{n - len(rows)}/{n} buttons and debug headers already compact'
                  f' (board courtyard occupancy {100 * occupancy(b):.0f} %)')


def cmp_002(ctx, fab):
    """A connector whose signals all leave the board through another connector too: area spent twice."""
    js = [f for f in ctx['board']['footprints'] if f['ref'].startswith('J')]
    sig = {f['ref']: {p['net'] for p in f['pads'] if p['net'] and not GND.search(p['net'])
                      and not re.match(r'(\+|/|.*unconnected)|.*(VBUS|VBAT|BATT|VCC|VDD|\dV\d?$)', p['net'], re.I)}
           for f in js}
    rows = [f"{a}: {', '.join(sorted(sig[a]))} also on {b_}" for a in sig for b_ in sig
            if a != b_ and sig[a] and sig[a] <= sig[b_] and (sig[a] < sig[b_] or a > b_)]
    if not js:
        return {'status': 'not_applicable', 'score': None, 'measured': '', 'items': [], 'note': 'no connectors'}
    return result(1 - len(rows) / len(js), rows, f'{len(rows)} connector(s) duplicate signals of another')


CHECKS = {'VER-001': ver_001, 'VER-002': ver_002, 'VER-003': ver_003, 'VER-004': ver_004, 'VER-005': ver_005,
          'VER-006': ver_006, 'DFM-001': dfm_001,
          'DFM-002': dfm_drc('DFM-002', 'min_silk_clearance', 'min_silk_to_pad'),
          'DFM-003': dfm_drc('DFM-003', 'min_copper_edge_clearance', 'min_copper_edge_clearance'),
          'DFM-004': dfm_drc('DFM-004', 'solder_mask_min_width', 'min_solder_mask_bridge'),
          'DFM-005': dfm_005, 'DFM-006': dfm_drc('DFM-006'), 'DFM-008': dfm_drc('DFM-008'),
          'DFM-011': dfm_011, 'PLC-001': plc_001, 'PLC-003': plc_003, 'PLC-006': plc_006,
          'PLC-009': plc_009, 'CMP-001': cmp_001, 'CMP-002': cmp_002,
          'RTC-001': rtc_001, 'RTC-002': rtc_002, 'RTC-003': rtc_003, 'RTC-004': rtc_004}

# ---------------------------------------------------------------- SCORING
# Rule weight w = SEVERITY x EVIDENCE. Category score = sum(w*score)/sum(w) over assessed rules (0-100).
# Overall = category-weighted mean of assessed categories. Coverage = category-weighted share of applicable
# rule weight that was assessed. Any failed critical rule caps the overall at 59 and the verdict at FAIL.
SEVERITY = {'critical': 10, 'major': 5, 'minor': 2, 'recommendation': 0}
EVIDENCE = {'A': 1.0, 'B': 0.9, 'C': 0.8, 'D': 0.5}
PASS, CHANGES, MIN_COVERAGE, CRITICAL_CAP = 85, 70, 0.80, 59


def score(results, rules, cat_weights):
    cats = {}
    for r in rules:
        res = results[r['id']]
        if res['status'] == 'not_applicable':
            continue
        w = SEVERITY[r['severity']] * EVIDENCE[r['level']]
        c = cats.setdefault(r['category'], {'applicable': 0.0, 'assessed': 0.0, 'points': 0.0})
        c['applicable'] += w
        if res['score'] is not None:
            c['assessed'] += w
            c['points'] += w * res['score']
    for c in cats.values():
        c['score'] = 100 * c['points'] / c['assessed'] if c['assessed'] else None
        c['coverage'] = c['assessed'] / c['applicable'] if c['applicable'] else 1.0
    live = {k: v for k, v in cats.items() if v['applicable']}
    wsum = sum(cat_weights[k] for k in live)
    coverage = sum(cat_weights[k] * v['coverage'] for k, v in live.items()) / wsum
    scored = {k: v for k, v in live.items() if v['score'] is not None}
    overall = (sum(cat_weights[k] * v['score'] for k, v in scored.items()) / sum(cat_weights[k] for k in scored)) if scored else 0
    critical = [r['id'] for r in rules if r['severity'] == 'critical' and results[r['id']]['status'] == 'fail']
    uncapped = overall
    if critical:
        overall = min(overall, CRITICAL_CAP)
    open_major = [r['id'] for r in rules if r['severity'] == 'major' and r['category'] in ('VER', 'DFM')
                  and results[r['id']]['status'] == 'fail']
    if critical:
        verdict = 'FAIL'
    elif coverage < MIN_COVERAGE:
        verdict = 'INCOMPLETE'
    elif overall >= PASS and not open_major:
        verdict = 'PASS'
    elif overall >= CHANGES:
        verdict = 'PASS WITH CHANGES'
    else:
        verdict = 'FAIL'
    return {'overall': round(overall, 1), 'uncapped': round(uncapped, 1), 'coverage': round(coverage, 3), 'verdict': verdict,
            'critical_failures': critical, 'categories': cats}


def gains(results, rules, cat_weights):
    """Points gained by fixing each failed rule alone. A critical fix is measured on the capped score;
    any other fix on the uncapped score, i.e. what it adds once the critical failures are gone."""
    base = score(results, rules, cat_weights)
    out = {}
    for r in rules:
        if results[r['id']]['status'] == 'fail' and r['severity'] != 'recommendation':
            fixed = score(dict(results, **{r['id']: dict(results[r['id']], status='pass', score=1.0)}), rules, cat_weights)
            key = 'overall' if r['severity'] == 'critical' else 'uncapped'
            out[r['id']] = round(fixed[key] - base[key], 1)
    return out


# ---------------------------------------------------------------- report
def report(audit, rules, sources):
    s, res, gain = audit['score'], audit['results'], audit['gains']
    by_id = {r['id']: r for r in rules}
    L = [f"# PCB review: {audit['project']}", '',
         f"**Verdict: {s['verdict']}** | score **{s['overall']}/100** | coverage **{s['coverage'] * 100:.0f} %** "
         f"(pass needs >= {PASS}, no critical failure, coverage >= {MIN_COVERAGE * 100:.0f} %)", '',
         f"Fab profile: {audit['fab']}. Engine: pcbreview (deterministic); kicad-cli {audit['kicad_cli']}.", '',
         *([f"Critical failures cap the score at {CRITICAL_CAP}; without the cap it would be {s['uncapped']}. "
            'Gains of non-critical actions count once the critical ones are fixed.', ''] if s['critical_failures'] else []),
         '## Actions, highest gain first', '']
    for i, rid in enumerate(sorted(gain, key=lambda k: (-gain[k], k)), 1):
        r = by_id[rid]
        L.append(f"{i}. **+{gain[rid]} pts** `{rid}` ({r['severity']}) {r['name']}: {r['fix']}")
    L += ['', '## Category scores', '', '| Category | Score | Coverage |', '|---|---|---|']
    for k, c in sorted(s['categories'].items()):
        sc = '-' if c['score'] is None else f"{c['score']:.0f}"
        L.append(f"| {k} | {sc} | {c['coverage'] * 100:.0f} % |")
    for sev in ('critical', 'major', 'minor'):
        fails = [r for r in rules if r['severity'] == sev and res[r['id']]['status'] == 'fail']
        L += ['', f'## {sev.capitalize()} findings ({len(fails)})']
        for r in fails:
            x = res[r['id']]
            L += ['', f"### {r['id']} {r['name']} (score {x['score']}, evidence {r['level']}, method {r['method']})",
                  f"- Measured: {x['measured']}"]
            if x['note']:
                L.append(f"- Note: {x['note']}")
            L += [f'  - {i}' for i in x['items'][:20]]
            if len(x['items']) > 20:
                L.append(f"  - ... {len(x['items']) - 20} more in audit.json")
            L += [f"- Physics: {r['physics']}", f"- Fix: {r['fix']}",
                  '- Sources: ' + '; '.join(f"{sources[c['id']]['title']} ({c['id']}), {c['where']}" for c in r['sources']),
                  f"- Possible false positives: {r['false_positives']}"]
    sugg = [r for r in rules if r['severity'] == 'recommendation' and res[r['id']]['status'] == 'fail']
    if sugg:
        L += ['', f'## Worth a look ({len(sugg)}): not scored, the designer decides']
        for r in sugg:
            x = res[r['id']]
            L += ['', f"### {r['id']} {r['name']}", f"- Measured: {x['measured']}"] + [f'  - {i}' for i in x['items'][:20]]
            L += [f"- Why: {r['physics']}", f"- Option: {r['fix']}", f"- Keep it when: {r['exceptions']}"]
    passed = [r['id'] for r in rules if res[r['id']]['status'] == 'pass']
    L += ['', f"## Verified passes ({len(passed)})", '', ', '.join(passed) or '-']
    na = [r for r in rules if res[r['id']]['status'] == 'not_assessed']
    L += ['', f'## Not assessed ({len(na)}): these lower the coverage, not the score', '']
    L += [f"- `{r['id']}` {r['name']}: {res[r['id']]['note']}" for r in na]
    L += ['', '## Limits of this review', '',
          '- EMC and thermal results are estimated risks, not compliance. Compliance needs measurement.',
          '- Thresholds with evidence level D are our own heuristics, weighted at 0.5.',
          '- This is an engineering assistant, not a certification.']
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------- main
def audit(project, fab_name, out):
    kb = tomllib.loads((HERE / 'kb/rules.toml').read_text())
    sources = {s['id']: s for s in tomllib.loads((HERE / 'kb/sources.toml').read_text())['source']}
    fab = tomllib.loads((HERE / f'kb/fab/{fab_name}.toml').read_text())['limits']
    rules = kb['rule']
    for r in rules:
        for c in r['sources']:
            assert c['id'] in sources, f"{r['id']} cites unknown source {c['id']}"
    ctx = collect(project, out)
    present = tags(ctx)
    results = {}
    for r in rules:
        if r['applies'] not in present:
            results[r['id']] = {'status': 'not_applicable', 'score': None, 'measured': '', 'items': [],
                                'note': f"no {r['applies']} circuit found"}
        elif r['id'] in CHECKS:
            results[r['id']] = CHECKS[r['id']](ctx, fab)
        else:
            results[r['id']] = {'status': 'not_assessed', 'score': None, 'measured': '', 'items': [],
                                'note': f"not implemented yet (milestone {r['milestone']})"}
    ver = subprocess.run([KICAD_CLI, 'version'], capture_output=True, text=True).stdout.strip()
    a = {'project': ctx['project'].stem, 'fab': fab_name, 'kicad_cli': ver, 'circuits': sorted(present),
         'results': results, 'score': score(results, rules, kb['category_weights']),
         'gains': gains(results, rules, kb['category_weights'])}
    (out / 'audit.json').write_text(json.dumps(a, indent=1))
    (out / 'report.md').write_text(report(a, rules, sources))
    return a


class InputError(Exception):
    """A problem with the user's inputs, printed as one line by the CLI instead of a traceback."""


def _kicad_cli_present():
    return Path(KICAD_CLI).is_file() or shutil.which(KICAD_CLI) is not None


def facts_command(source, brief, out):
    """Write out/facts.json and out/understood.md for a netlist or a KiCad project; 0 on success.

    Bad inputs (no project in a directory, a missing file, a malformed brief, no kicad-cli) raise
    InputError with a one-line message."""
    import schfacts   # imported here: schfacts imports this module
    src = Path(source)
    if not src.exists():
        raise InputError(f'{src} does not exist')
    if brief is not None and not Path(brief).is_file():
        raise InputError(f'brief {brief} does not exist')
    try:
        brief_ = schfacts.load_brief(brief)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        raise InputError(f'brief {brief} is not valid TOML: {e}') from None
    if src.suffix != '.net':
        if src.is_dir():
            pro = sorted(src.glob('*.kicad_pro'))
            if not pro:
                raise InputError(f'{src} has no .kicad_pro file; pass the project file, its .kicad_sch or a .net')
            src = pro[0]
        sch = src.with_suffix('.kicad_sch')
        if not sch.is_file():
            raise InputError(f'{sch} does not exist')
        if not _kicad_cli_present():
            raise InputError('kicad-cli not found (PATH, ~/.local/bin or KICAD_CLI=); '
                             'install KiCad 10 or pass a netlist exported as .net')
        out.mkdir(parents=True, exist_ok=True)
        try:
            net = export_netlist(sch, out)
        except (OSError, RuntimeError) as e:
            raise InputError(str(e)) from None
    else:
        net = src
    try:
        design = schfacts.load_design(net)
    except (OSError, UnicodeDecodeError, ValueError, TypeError, IndexError) as e:
        raise InputError(f'cannot read the netlist {net}: {type(e).__name__}: {e}') from None
    f = schfacts.facts(design, brief_)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'facts.json').write_text(json.dumps(f, indent=1))
    (out / 'understood.md').write_text(schfacts.understood(f, design, brief_, 'en'))
    print(f"{len(f['facts'])} facts -> {out / 'facts.json'}, {out / 'understood.md'}")
    return 0


def lint_command(out):
    """Print the problems of out/findings.json, one per line; exit status 1 if there are any."""
    import review
    try:
        facts = json.loads((out / 'facts.json').read_text(encoding='utf-8'))
        findings = json.loads((out / 'findings.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        print(f'cannot read the inputs: {e}')
        return 1
    rules, _ = review.load_rules()
    problems = review.lint(findings, facts, rules)
    for p in problems:
        print(p)
    if not problems:
        print('clean')
    return 1 if problems else 0


def render_command(out, lang='en'):
    """Lint out/findings.json; if clean write out/review.md and out/review.json, else print the problems, exit 1."""
    import review
    try:
        facts = json.loads((out / 'facts.json').read_text(encoding='utf-8'))
        findings = json.loads((out / 'findings.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        print(f'cannot read the inputs: {e}')
        return 1
    rules, weights = review.load_rules()
    problems = review.lint(findings, facts, rules)
    if problems:
        print('findings.json is not clean; not rendering:')
        for p in problems:
            print(p)
        return 1
    sources = {s['id']: s for s in tomllib.loads((HERE / 'kb/sources.toml').read_text(encoding='utf-8'))['source']}
    sc = review.stage_score(findings, rules, weights)
    (out / 'review.md').write_text(review.render(findings, facts, rules, sources, sc, lang), encoding='utf-8')
    (out / 'review.json').write_text(json.dumps({**findings, 'score': sc}, indent=1), encoding='utf-8')
    print(f"{sc['verdict']}  {sc['overall']}/100  coverage {sc['coverage'] * 100:.0f} %  -> {out / 'review.md'}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('audit')
    a.add_argument('project')
    profiles = sorted(f.stem for f in (HERE / 'kb/fab').glob('*.toml'))
    a.add_argument('--fab', required=True, choices=profiles,
                   help='fab capability profile: the DFM limits depend on who builds the board')
    a.add_argument('--out', type=Path, default=Path('pcbreview-out'))
    f = sub.add_parser('facts', help='schematic facts and the understanding page (no scoring)')
    f.add_argument('source', help='netlist.net, a project directory, a .kicad_pro or a .kicad_sch')
    f.add_argument('--brief', type=Path, default=None, help='design brief (TOML)')
    f.add_argument('--out', type=Path, default=Path('pcbreview-out'))
    li = sub.add_parser('review-lint', help='check out/findings.json against out/facts.json')
    li.add_argument('--out', type=Path, default=Path('pcbreview-out'))
    rr = sub.add_parser('review-render', help='lint out/findings.json, then write out/review.md and out/review.json')
    rr.add_argument('--out', type=Path, default=Path('pcbreview-out'))
    rr.add_argument('--lang', choices=('en', 'es'), default='en')
    args = ap.parse_args()
    if args.cmd == 'review-render':
        return render_command(args.out, args.lang)
    if args.cmd == 'review-lint':
        return lint_command(args.out)
    if args.cmd == 'facts':
        try:
            return facts_command(args.source, args.brief, args.out)
        except InputError as e:
            print(f'error: {e}', file=sys.stderr)
            return 1
    r = audit(args.project, args.fab, args.out)
    s = r['score']
    print(f"{s['verdict']}  score {s['overall']}/100  coverage {s['coverage'] * 100:.0f} %  -> {args.out / 'report.md'}")


if __name__ == '__main__':
    sys.exit(main())
