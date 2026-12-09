"""Known-answer tests. Run: python3 tests/test_pcbreview.py   (or pytest). The audits need kicad-cli (~1 min)."""
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pcbreview as pr  # noqa: E402

FIX = ROOT / 'tests/fixtures'
KB = tomllib.loads((ROOT / 'kb/rules.toml').read_text())


def test_farads():
    from math import isclose
    for text, f in (('2.2u', 2.2e-6), ('4u7', 4.7e-6), ('100nF 16V', 100e-9), ('10µF', 10e-6), ('22p', 22e-12)):
        assert isclose(pr.farads(text), f), text
    assert pr.farads('BAT54') is None


def test_pad_positions_match_pcbnew():
    """Our rotation/flip math vs KiCad 10 pcbnew (pads_pcbnew.txt dumped with KiCad's own Python)."""
    for board, dump in (('flyback/emc_flyback.kicad_pcb', 'flyback/pads_pcbnew.txt'),):
        ref = {}
        for line in (FIX / dump).read_text().splitlines():
            v = line.split()
            v = v if len(v) == 4 else [v[0], '', v[1], v[2]]
            ref.setdefault((v[0], v[1]), []).append((float(v[2]), float(v[3])))
        pads = [p for f in pr.load_board(FIX / board)['footprints'] for p in f['pads']]
        assert len(pads) == sum(map(len, ref.values())), board
        for p in pads:
            err = min(((x - p['x']) ** 2 + (y - p['y']) ** 2) ** .5 for x, y in ref[(p['ref'], p['num'])])
            assert err < 1e-3, (board, p['ref'], p['num'], err)


def _rules(*specs):
    return [{'id': i, 'category': c, 'severity': s, 'level': lv} for i, c, s, lv in specs]


def _res(score, status=None):
    return {'status': status or ('pass' if score == 1 else 'fail'), 'score': score}


def test_scoring():
    w = {'VER': 1, 'PLC': 1}
    rules = _rules(('A', 'VER', 'critical', 'A'), ('B', 'VER', 'major', 'A'), ('C', 'PLC', 'major', 'D'))
    # all pass, full coverage -> PASS 100
    s = pr.score({'A': _res(1), 'B': _res(1), 'C': _res(1)}, rules, w)
    assert (s['overall'], s['coverage'], s['verdict']) == (100, 1.0, 'PASS')
    # a failed critical caps the score even if the mean is high
    s = pr.score({'A': _res(0), 'B': _res(1), 'C': _res(1)}, rules, w)
    assert s['overall'] == pr.CRITICAL_CAP and s['verdict'] == 'FAIL' and s['uncapped'] > pr.CRITICAL_CAP
    # same 100 on what was checked, but half the categories unchecked -> INCOMPLETE, never PASS
    s = pr.score({'A': _res(1), 'B': _res(1), 'C': _res(None, 'not_assessed')}, rules, w)
    assert s['overall'] == 100 and s['coverage'] == 0.5 and s['verdict'] == 'INCOMPLETE'
    # not applicable does not lower coverage
    s = pr.score({'A': _res(1), 'B': _res(1), 'C': _res(None, 'not_applicable')}, rules, w)
    assert s['coverage'] == 1.0 and s['verdict'] == 'PASS'
    # major open in VER blocks PASS even at a high score
    s = pr.score({'A': _res(1), 'B': _res(0.9), 'C': _res(1)}, rules, w)
    assert s['overall'] >= pr.PASS and s['verdict'] == 'PASS WITH CHANGES'
    # gains: fixing the critical lifts the cap
    g = pr.gains({'A': _res(0), 'B': _res(1), 'C': _res(1)}, rules, w)
    assert g['A'] == 100 - pr.CRITICAL_CAP


def test_rule_base_is_complete():
    src = {s['id'] for s in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    fields = {'id', 'name', 'category', 'severity', 'level', 'method', 'applies', 'milestone', 'sources', 'physics',
              'check', 'threshold', 'fix', 'exceptions', 'false_positives', 'confidence'}
    ids = [r['id'] for r in KB['rule']]
    assert len(ids) == len(set(ids))
    for r in KB['rule']:
        assert fields <= r.keys(), (r['id'], fields - r.keys())
        assert r['category'] in KB['category_weights'] and r['severity'] in pr.SEVERITY and r['level'] in pr.EVIDENCE
        assert all(c['id'] in src for c in r['sources']), r['id']
    assert set(pr.CHECKS) <= set(ids)


# Expected statuses, checked by hand against the boards (2026-12-06).
EXPECTED = {
    'flyback': {  # routed KiCad 7 board from ChengminLi/AI-PCB-layout; parity mismatches, Y1 is a Y-capacitor
        'VER-001': 'pass', 'VER-002': 'fail', 'VER-003': 'pass', 'VER-005': 'fail', 'DFM-001': 'fail',
        'DFM-003': 'pass', 'PLC-003': 'not_applicable', 'PLC-006': 'not_applicable'},
}


def test_component_selection():
    """CMP-001 / CMP-002 / PLC-009 on a hand-made 36 x 36 mm board."""
    def fp(ref, box, nets=(), value=''):
        return {'ref': ref, 'value': value, 'lib': 'x:y', 'side': 'F', 'crtyd': box,
                'pads': [{'net': n} for n in nets]}
    board = {'edge': (0, 0, 36, 36), 'footprints': [
        fp('SW1', (10, 14, 15.6, 21.6)),                       # 42 mm2 tact switch in the middle
        fp('SW2', (0, 3, 3.9, 7.8)),                           # side switch on the edge
        fp('J5', (5, 0, 14.8, 6.6), ('GND', '+5V', 'TX', 'RX', 'SCL', 'SDA')),
        fp('J10', (29.4, 20, 36, 27.8), ('GND', '+5V', 'SCL', 'SDA')),   # same bus as J5
        fp('J1', (20, 10, 28, 20), ('SWDIO', 'SWCLK', 'GND'))]}       # debug header: inside is fine for PLC-009
    ctx = {'board': board}
    assert pr.occupancy(board) < pr.DENSE                       # sparse board: the suggestions do not run
    r = pr.cmp_001(ctx, {})
    assert [i[:3] for i in r['items']] == ['SW1', 'J1 '], r  # 42 mm2 switch inside, 80 mm2 debug header
    r = pr.cmp_002(ctx, {})
    assert len(r['items']) == 1 and r['items'][0].startswith('J10'), r
    assert pr.plc_009(ctx, {})['score'] == 1.0


def test_fixture_audits():
    for name, exp in EXPECTED.items():
        with tempfile.TemporaryDirectory() as out:
            a = pr.audit(FIX / name, 'jlcpcb-4layer', Path(out))
        got = {k: a['results'][k]['status'] for k in exp}
        assert got == exp, (name, {k: (exp[k], got[k]) for k in exp if exp[k] != got[k]})
        assert a['score']['verdict'] == 'FAIL'
    r = a['results']
    assert len(r) == len(KB['rule'])


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
