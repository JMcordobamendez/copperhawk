"""Known-answer tests for schfacts. Run: python3 -m pytest tests/test_schfacts.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import schfacts as sf  # noqa: E402

NET = ROOT / 'tests/fixtures/flyback/netlist.net'


def test_load_design():
    d = sf.load_design(NET)
    assert len(d['nets']) == 40
    assert d['parts']['Q1']['lib'] == 'Transistor_FET:IRF540N' and d['parts']['Q1']['value'] == 'IRF520NPBF'
    assert d['parts']['Q1']['pins'] == {'1': {'net': '/GATE', 'fn': 'G'}, '2': {'net': '/SW', 'fn': 'D'},
                                        '3': {'net': '/CSRAW', 'fn': 'S'}}
    assert d['parts']['R4']['pins']['2'] == {'net': 'PGND', 'fn': None}      # passive: no pin function
    assert ('T1', '3') in d['nets']['/SW'] and ('T1', '4') in d['nets']['/SW']
    assert not any(r.startswith('#') for r in d['parts'])


def _ctx():
    d = sf.load_design(NET); r = sf.roles(d, {}); g = sf.ground_nets(d, {})
    return d, r, g


def test_roles():
    d, r, g = _ctx()
    assert r['Q1'] == 'switch' and r['T1'] == 'magnetic' and r['U4'] == 'optocoupler'
    assert r['J1'] == 'connector' and r['SNUB'] == 'link' and r['YPS'] == 'link' and r['DRAIN'] == 'testpoint'
    assert r['L1'] == 'inductor' and r['F1'] == 'fuse' and r['MH1'] == 'mechanical'
    assert sf.roles(d, {'roles': {'SNUB': 'connector'}})['SNUB'] == 'connector'
    # Connector_Generic pins have function 'Pin': that must not read as the 'P' family of a magnetic.
    assert r['CASE'] == 'link' and r['U1'] == 'ic' and r['D5'] == 'diode' and r['C4'] == 'capacitor'


def test_roles_multi_unit_part():
    d = {'parts': {'U9': {'value': 'x', 'footprint': '', 'lib': 'Amplifier_Operational:LM358',
                          'pins': {str(i): {'net': f'/N{i}', 'fn': 'A'} for i in range(1, 9)}}}, 'nets': {}}
    assert sf.roles(d, {})['U9'] == 'ic'


def test_load_brief(tmp_path):
    assert sf.load_brief(None) == {} and sf.load_brief(tmp_path / 'none.toml') == {}
    p = tmp_path / 'b.toml'
    p.write_text('[roles]\nR1 = "link"\n[grounds]\nchassis = ["FRAME"]\n')
    assert sf.load_brief(p) == {'roles': {'R1': 'link'}, 'grounds': {'chassis': ['FRAME']}}


def test_grounds_and_hierarchy():
    d, r, g = _ctx()
    assert g == {'PGND': 'ground', 'SGND': 'ground', 'CHASSIS': 'chassis'}
    fake = {'parts': {}, 'nets': {'/power/GND': [], '/io/SHIELD': [], '/power/SW': []}}
    assert sf.ground_nets(fake, {}) == {'/power/GND': 'ground', '/io/SHIELD': 'chassis'}
    assert sf.ground_nets(fake, {'grounds': {'chassis': ['/power/SW']}})['/power/SW'] == 'chassis'


def test_reach_through_links():
    d, r, g = _ctx()
    assert sf.reach(d, r, '/DRV') == {'/DRV': [], '/RG1': ['RG'], '/RG2': ['RG'], '/RG3': ['RG']}
    # Reached from a non-ground net too; a link is crossed once per path (CASE pairs are alternatives).
    assert sf.reach(d, r, '/RG2') == {'/RG2': [], '/DRV': ['RG']}
    assert sf.reach(d, r, 'PGND') == {'PGND': [], '/HS': ['CASE'], '/VIN_N': ['CM2']}   # CM2 joins PGND to /VIN_N


def test_ground_pairs():
    d, r, g = _ctx()
    pairs = {(p['a'], p['b']): p for p in sf.ground_pairs(d, r, g)}
    assert len(pairs) == 3 and all(a < b for a, b in pairs)
    ps = {(b['ref'], b['kind'], tuple(b['via'])) for b in pairs[('PGND', 'SGND')]['bridges']}
    assert ('C23', 'capacitor', ('YPS',)) in ps and ('C24', 'capacitor', ('YPS',)) in ps
    assert ('U4', 'optocoupler', ()) in ps       # U4 pin 3 is PGND; its LED side reaches SGND through U3 (TL431 anode)
    assert ('T1', 'magnetic', ()) in ps          # primary VBUS side and secondary /SEC side
    assert not any(k == 'resistor' for _, k, _ in ps)
    sc = {(b['ref'], b['kind']) for b in pairs[('CHASSIS', 'SGND')]['bridges']}
    assert ('SGCH', 'link') in sc


def _part(lib, nets, fn=None):
    return {'value': '', 'footprint': '', 'lib': lib,
            'pins': {str(i + 1): {'net': n, 'fn': fn} for i, n in enumerate(nets)}}


def test_roles_ref_prefix_edges():
    d = {'parts': {'TP5': _part('X:Y', ['A']), 'TH1': _part('X:Y', ['A', 'B']), 'T2': _part('X:Y', ['A', 'B']),
                   'JP1': _part('Connector_Generic:Conn_01x02', ['A', 'B'], 'Pin'),
                   'J9': _part('Connector_Generic:Conn_01x02', ['A', 'B'], 'Pin'),
                   'FB1': _part('Device:FerriteBead', ['A', 'B'])}, 'nets': {}}
    r = sf.roles(d, {})
    assert (r['TP5'], r['TH1'], r['T2']) == ('testpoint', 'other', 'magnetic')
    assert (r['JP1'], r['J9'], r['FB1']) == ('link', 'connector', 'inductor')


def test_ground_pairs_edges():
    d, r, g = _ctx()
    assert sf.ground_pairs(d, r, {}) == []
    assert sf.ground_pairs(d, r, {'PGND': 'ground'}) == []
    # Netlist check: CHASSIS reaches SGND through SGCH and /YN through YCAP; C3 sits on /YN-PGND,
    # C23/C24 on PGND-/PSY1,/PSY2 (YPS ties those to SGND). CASE pairs are alternatives, so no CASE bridge.
    pairs = {(p['a'], p['b']): p for p in sf.ground_pairs(d, r, g)}
    got = {(b['ref'], b['kind'], tuple(b['via'])) for b in pairs[('CHASSIS', 'PGND')]['bridges']}
    assert got == {('C3', 'capacitor', ('YCAP',)), ('C23', 'capacitor', ('SGCH', 'YPS')),
                   ('C24', 'capacitor', ('SGCH', 'YPS')), ('T1', 'magnetic', ('SGCH',)),
                   ('U4', 'optocoupler', ('SGCH',))}   # U4's LED side is SGND-domain; SGCH joins CHASSIS and SGND


def test_bridge_via_independent_of_pin_order():
    d, r, g = _ctx()
    for order in (('SGND', 'CHASSIS'), ('CHASSIS', 'SGND')):
        d2 = {'parts': dict(d['parts']), 'nets': {n: list(m) for n, m in d['nets'].items()}}
        d2['parts']['CX'] = _part('Device:C', list(order))
        for i, n in enumerate(order):
            d2['nets'][n].append(('CX', str(i + 1)))
        r2 = sf.roles(d2, {})
        pairs = {(p['a'], p['b']): p for p in sf.ground_pairs(d2, r2, g)}
        cx = [b for b in pairs[('CHASSIS', 'SGND')]['bridges'] if b['ref'] == 'CX']
        assert cx and cx[0]['via'] == []


def _facts():
    f = sf.facts(sf.load_design(NET), {})
    return {x['id']: x for x in f['facts']}, f


def test_switch_fact():
    by, _ = _facts()
    q = by['sch.switch:Q1']
    assert (q['gate_net'], q['drain_net'], q['source_net']) == ('/GATE', '/SW', '/CSRAW')
    assert {(g['ref'], tuple(g['via'])) for g in q['gate_series']} == {('R5', ('RG',)), ('R6', ('RG',)), ('R7', ('RG',))}
    assert [g['ref'] for g in q['gate_pulldown']] == ['R8']


def test_rectifier_fact():
    by, _ = _facts()
    assert {k for k in by if k.startswith('sch.rectifier:')} == {'sch.rectifier:D3', 'sch.rectifier:D7'}
    d3 = by['sch.rectifier:D3']
    assert (d3['anode_net'], d3['cathode_net']) == ('/SEC', 'VOUT')
    # R12 pin 1 is on /SEC, R12 pin 2 and C17 pin 1 share /SNS (no other member), C17 pin 2 is on VOUT:
    # confirmed in netlist.net and in emc_flyback.kicad_sch (R12 10R, C17 100p 2kV).
    assert [(s['r'], s['c']) for s in d3['snubber']] == [('R12', 'C17')]


def test_supply_and_offboard_facts():
    by, _ = _facts()
    assert {c['ref'] for c in by['sch.supply_pin:U1.7']['caps']} == {'C8', 'C9'}
    assert by['sch.offboard:J5.1']['ground'] is True and by['sch.offboard:J5.1']['net'] == 'CHASSIS'
    assert [s['ref'] for s in by['sch.offboard:J1.1']['series']] == ['F1']


def test_empty_design_does_not_crash():
    f = sf.facts({'parts': {'R1': {'value': '1k', 'footprint': '', 'lib': 'Device:R',
                                   'pins': {'1': {'net': 'A', 'fn': None}, '2': {'net': 'B', 'fn': None}}}},
                  'nets': {'A': [('R1', '1')], 'B': [('R1', '2')]}}, {})
    assert f['facts'] == []
    text = sf.understood(f, {'parts': {}, 'nets': {}}, {}, 'en')
    assert 'no ground' in text.lower() and 'no switch' in text.lower()


def test_fact_ids_unique_and_stable():
    a, _ = _facts(); b, _ = _facts()
    assert list(a) == list(b) and len(a) == len(set(a))


def test_dnp_and_ground_pin_through_links():
    by, f = _facts()
    # R12 and C17 are do-not-populate in emc_flyback.kicad_sch (dnp yes): the page must say so.
    assert f['parts']['R12']['dnp'] and f['parts']['C17']['dnp'] and not f['parts']['R5']['dnp']
    text = sf.understood(f, sf.load_design(NET), {}, 'en')
    assert 'R12 (not fitted) + C17 (not fitted)' in text
    # J2.1 (/VIN_N) is not a ground net; it reaches PGND only through the CM2 link. Its first parts are
    # the common-mode choke L1 (4 pins) and the bypass link CM2.
    j2 = by['sch.offboard:J2.1']
    assert j2['ground'] is False and j2['ground_via'] == ['CM2']
    assert {(s['ref'], s['kind']) for s in j2['series']} == {('L1', 'inductor'), ('CM2', 'link')}
    assert by['sch.offboard:J5.1']['ground_via'] == [] and by['sch.offboard:J1.1']['ground_via'] == []


def test_empty_netlist():
    f = sf.facts({'parts': {}, 'nets': {}}, {})
    assert f['facts'] == [] and f['parts'] == {}
    text = sf.understood(f, {'parts': {}, 'nets': {}}, {}, 'en').lower()
    for s in ('no ground', 'no switch', 'no rectifier', 'no connector'):
        assert s in text


def test_supply_caps_carry_links():
    by, _ = _facts()
    u2 = by['sch.supply_pin:U2.3']
    caps = {k['ref']: k for k in u2['caps']}
    # C1 sits on /FP, which reaches VBUS only through DM; C2 is a Y capacitor from /FP to /YN, which
    # reaches SGND (not U2's PGND) through DM, SGCH and YCAP.
    assert caps['C1']['via'] == ['DM'] and caps['C1']['to'] == 'PGND'
    assert 'DM' in caps['C2']['via'] and caps['C2']['to'] == 'SGND'
    assert u2['count'] == 4 and u2['count_via_links'] == 2 and caps['C4']['via'] == []
    assert {c['ref'] for c in by['sch.supply_pin:U1.7']['caps']} == {'C8', 'C9'}
    j4 = {k['ref']: k for k in by['sch.offboard:J4.1']['shunt_caps']}
    assert j4['C23']['via'] == ['YPS'] and j4['C23']['to'] == 'PGND'


def _mk(lib, value, pins):
    return {'value': value, 'footprint': '', 'lib': lib,
            'pins': {k: {'net': n, 'fn': fn} for k, (n, fn) in pins.items()}}


def _design(parts):
    nets = {}
    for ref, p in parts.items():
        for pin, q in p['pins'].items():
            nets.setdefault(q['net'], []).append((ref, pin))
    return {'parts': parts, 'nets': nets}


def _rect(mid_extra=None, diode_fn=True):
    """T1 secondary on /SEC -> D1 -> VOUT (Cout to GND); snubber R1 /SEC-/M1, C1 /M2-VOUT, /M1 and /M2 joined by `mid_extra`."""
    two = lambda a, b: {'1': (a, None), '2': (b, None)}
    parts = {'T1': _mk('Device:Transformer_1P_1S', 'x', {'1': ('/SEC', 'S'), '2': ('GND', 'S'), '3': ('/P', 'P'), '4': ('/P2', 'P')}),
             'D1': _mk('Device:D', '1N', {'1': ('VOUT', 'K' if diode_fn else None), '2': ('/SEC', 'A' if diode_fn else None)}),
             'C9': _mk('Device:C', '10u', two('VOUT', 'GND')),
             'R1': _mk('Device:R', '10', two('/SEC', '/M1')), 'C1': _mk('Device:C', '100p', two('/M2', 'VOUT'))}
    if mid_extra == 'jumper':
        parts['JP1'] = _mk('Connector_Generic:Conn_01x02', 'SJ', {'1': ('/M1', 'Pin_1'), '2': ('/M2', 'Pin_2')})
    elif mid_extra == 'testpoint':
        parts['R1']['pins']['2']['net'] = '/M2'
        parts['TP1'] = _mk('Connector:TestPoint', 'TP', {'1': ('/M2', None)})
    else:
        parts['R1']['pins']['2']['net'] = '/M2'
    return _design(parts)


def test_snubber_split_by_jumper_or_with_test_point():
    f = sf.facts(_rect(), {})
    assert [(s['r'], s['c'], s['via']) for s in f['facts'][0]['snubber']] == [('R1', 'C1', [])]
    for extra, via in (('jumper', ['JP1']), ('testpoint', [])):
        by = {x['id']: x for x in sf.facts(_rect(extra), {})['facts']}
        assert [(s['r'], s['c'], s['via']) for s in by['sch.rectifier:D1']['snubber']] == [('R1', 'C1', via)], extra


def test_diode_without_pin_functions_uses_device_d_pins():
    # KiCad Device:D: pin 1 is K, pin 2 is A. Pin '1' listed first here on purpose is the cathode.
    by = {x['id']: x for x in sf.facts(_rect(diode_fn=False), {})['facts']}
    d = by['sch.rectifier:D1']
    assert (d['anode_net'], d['cathode_net']) == ('/SEC', 'VOUT')


def test_single_ground_is_printed():
    d = _design({'R1': _mk('Device:R', '1k', {'1': ('/sub/GND', None), '2': ('/A', None)})})
    f = sf.facts(d, {})
    assert f['grounds'] == {'/sub/GND': 'ground'}
    text = sf.understood(f, d, {}, 'en')
    assert '/sub/GND (ground)' in text and 'No ground' not in text


def test_ground_names_with_letter_suffixes():
    names = ['GNDA', 'GNDD', 'GNDPWR', 'GNDREF', 'GNDS', 'GNDISO', 'VSSA', '/io/GNDA', 'PGND2', 'GND_ISO',
             '0V', '0V_ISO']
    fake = {'parts': {}, 'nets': {n: [] for n in names + ['0V9', '/core/0V95', 'VGND', '+0V9']}}
    assert sf.ground_nets(fake, {}) == {n: 'ground' for n in names}   # 0V9 is a 0.9 V rail, not a ground


def test_brief_declares_ground_nets():
    fake = {'parts': {}, 'nets': {'RTN': [], '/pwr/COM_ISO': [], 'FRAME': [], 'VOUT': []}}
    brief = {'grounds': {'ground': ['RTN', 'COM_ISO'], 'chassis': ['FRAME']}}
    assert sf.ground_nets(fake, brief) == {'RTN': 'ground', '/pwr/COM_ISO': 'ground', 'FRAME': 'chassis'}
    assert sf.ground_nets(fake, {'grounds': {'ground': ['FRAME'], 'chassis': ['FRAME']}}) == {'FRAME': 'chassis'}


def test_understood_says_link_positions_are_unknown():
    d = sf.load_design(NET)
    f = sf.facts(d, {})
    text = sf.understood(f, d, {}, 'en')
    assert 'Link positions (jumpers, option headers) are unknown' in text
    assert 'with the link named' in text and 'count as closed' not in text


def _facts_cli(*args):
    import subprocess
    return subprocess.run([sys.executable, str(ROOT / 'pcbreview.py'), 'facts', *map(str, args)],
                          capture_output=True, text=True)


def test_facts_cli_bad_inputs_give_one_line(tmp_path):
    (tmp_path / 'empty').mkdir()
    bad = tmp_path / 'bad.toml'
    bad.write_text('[roles\nU1 = ')
    cases = [(tmp_path / 'empty', '.kicad_pro'),
             (tmp_path / 'missing.net', 'does not exist'),
             (NET, 'not valid TOML', '--brief', bad),
             (NET, 'does not exist', '--brief', tmp_path / 'nobrief.toml')]
    for src, expect, *extra in cases:
        r = _facts_cli(src, *extra, '--out', tmp_path / 'o')
        assert r.returncode == 1, r
        assert 'Traceback' not in r.stderr and len(r.stderr.strip().splitlines()) == 1, r.stderr
        assert expect in r.stderr


def test_facts_cli_missing_kicad_cli(tmp_path, monkeypatch):
    import pcbreview as pr
    import pytest
    (tmp_path / 'p.kicad_pro').write_text('{}')
    (tmp_path / 'p.kicad_sch').write_text('(kicad_sch)')
    monkeypatch.setattr(pr, 'KICAD_CLI', str(tmp_path / 'no-kicad-cli'))
    with pytest.raises(pr.InputError, match='kicad-cli not found'):
        pr.facts_command(tmp_path, None, tmp_path / 'o')
    r = _facts_cli(tmp_path, '--out', tmp_path / 'o')   # the real kicad-cli, or none: never a traceback
    assert 'Traceback' not in r.stderr


def test_facts_cli_netlist(tmp_path):
    r = _facts_cli(NET, '--out', tmp_path)
    assert r.returncode == 0 and (tmp_path / 'facts.json').is_file() and (tmp_path / 'understood.md').is_file()
