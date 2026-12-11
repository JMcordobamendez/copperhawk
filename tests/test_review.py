"""Tests for the consultant review (expert rules). Run: python3 -m pytest tests/test_review.py"""
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pytest  # noqa: E402
import pcbreview as pr  # noqa: E402
import schfacts as sf  # noqa: E402
import review as rv  # noqa: E402

NET = ROOT / 'tests/fixtures/flyback/netlist.net'


def test_expert_rules_complete():
    rules, w = rv.load_rules()
    src = {s['id'] for s in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    fields = {'id', 'name', 'category', 'severity', 'level', 'method', 'applies', 'milestone', 'sources', 'physics',
              'check', 'threshold', 'fix', 'exceptions', 'false_positives', 'confidence', 'stage', 'needs', 'asks',
              'confirm'}
    assert [r['id'] for r in rules] == ['SCH-001', 'SCH-002', 'SCH-003', 'SCH-004', 'SCH-005']
    for r in rules:
        assert fields <= r.keys(), (r['id'], fields - r.keys())
        assert r['stage'] == 'schematic' and r['method'] == 'llm_assisted' and r['category'] in w
        assert r['severity'] in pr.SEVERITY and r['level'] in pr.EVIDENCE
        assert all(c['id'] in src for c in r['sources'])
        assert all(k.startswith('sch.') for k in r['needs'])
    base = {r['id'] for r in tomllib.loads((ROOT / 'kb/rules.toml').read_text())['rule']}
    assert not base & {r['id'] for r in rules}


def _load():
    facts = sf.facts(sf.load_design(NET), {}); rules, _ = rv.load_rules()
    good = json.loads((ROOT / 'tests/fixtures/findings/good.json').read_text())
    return good, facts, rules


def test_lint_accepts_good():
    good, facts, rules = _load()
    assert rv.lint(good, facts, rules) == []


@pytest.mark.parametrize('mutate, expect', [
    (lambda f: f['findings'][0]['evidence'].append('sch.switch:Q9'), 'Q9'),
    (lambda f: f['findings'][0]['where']['refs'].append('R999'), 'R999'),
    (lambda f: f['findings'][0].update(rule='SCH-099'), 'SCH-099'),
    (lambda f: f['findings'][0].update(why='It rings at 30 MHz.'), '30'),
    (lambda f: f['findings'][0].update(why='Loop is {n7} wide.'), 'n7'),
    (lambda f: f.update(score=80), 'score'),
    (lambda f: f['outcomes'].pop(), 'outcome'),
    (lambda f: f.update(summary=['F1'] * 6), 'five'),
    (lambda f: f['findings'][0].update(recommendation='Split the ground plane under U1.'), 'myth'),
    (lambda f: f['findings'][0].update(evidence=[]), 'evidence'),
    (lambda f: f['findings'][0].update(numbers={'n1': {'fact': 'sch.offboard:J3.1', 'field': 'net'}}), 'n1'),
    (lambda f: f['findings'][0].update(rule='judgement'), 'judgement'),
    (lambda f: f['outcomes'][3].update(reason=''), 'SCH-004'),
    (lambda f: f['findings'][0].update(why='C8 is 50V here.'), '50V'),
    (lambda f: f['findings'][0].update(why='Rated 1kV.'), '1kV'),
    (lambda f: f['findings'][0].update(why='C8 (1u 50V) is odd.'), '1u'),
    (lambda f: f['questions'].append('Is it 30 MHz?'), '30'),
    (lambda f: f['done_well'].append('Rated 5 A.'), '5'),
    (lambda f: f['not_assessed'].append('Loop of {n1}.'), 'n1'),
    (lambda f: f['outcomes'][0].update(reason='About 12 pF.'), '12'),
    (lambda f: f['findings'][0].update(recommendation='Cut the ground plane.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Use one-point grounding.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Split\nthe ground.'), 'myth'),
    (lambda f: f['findings'][0].update(rule=['x']), 'rule'),
    (lambda f: f['findings'][0]['where'].update(refs=[5]), '5'),
    (lambda f: f['findings'][0].update(where={'refs': [], 'nets': []}), 'at least one'),
    (lambda f: f.update(summary=['F1', 'F1']), 'duplicated'),
    (lambda f: f['findings'][0].update(depends_on=['F9']), 'F9'),
    (lambda f: f['findings'][0].update(extra='x'), 'extra'),
    (lambda f: f['outcomes'][0].update(reason=['x']), 'reason must be a string'),
    (lambda f: f['outcomes'][0].update(rule=['x']), 'rule must be a string'),
    (lambda f: f['findings'][0].update(why='C12 is 1nV.'), '1nV'),
    (lambda f: f['findings'][0].update(recommendation='Cut the cost, then split the ground.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Use a single point of gnd.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Avoid noise, then split the ground.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Do not cut the plane, but split the ground.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Separate the grounds and join at one point.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Join the grounds at a single point.'), 'myth'),
    (lambda f: f['findings'][0].update(recommendation='Tie both grounds to one point near J3.'), 'myth'),
    (lambda f: f.pop('understanding_confirmed'), 'understanding_confirmed'),
    (lambda f: f.update(understanding_confirmed='no'), 'understanding_confirmed'),
    (lambda f: f.pop('assumptions'), 'assumptions'),
    (lambda f: f.update(assumptions='none'), 'assumptions'),
    (lambda f: f['assumptions'].append(3), 'assumptions'),
    (lambda f: f['assumptions'].append('  '), 'assumptions'),
    (lambda f: f['assumptions'].append('The cable is 2 m long.'), '2'),
    (lambda f: f['assumptions'].append('The cable has {n1} cores.'), 'n1'),
    (lambda f: f['findings'][0].update(depends_on='links.CM2'), 'depends_on'),
    (lambda f: f['findings'][0].update(depends_on=['']), 'non-empty'),
    (lambda f: f['findings'][0].update(depends_on=[7]), 'non-empty'),
    (lambda f: f['findings'][0].update(depends_on=['The cable is short.']), 'neither'),
    (lambda f: f['findings'][0].update(depends_on=['links.JP99']), 'JP99'),
    (lambda f: f['findings'][0].update(depends_on=['links.{n1}']), 'n1'),
])
def test_lint_rejects(mutate, expect):
    good, facts, rules = _load(); mutate(good)
    msgs = rv.lint(good, facts, rules)
    assert msgs and any(expect in m for m in msgs)


def test_lint_allows_declared_number_and_refs():
    good, facts, rules = _load()
    good['findings'][0]['numbers'] = {'n1': {'fact': 'sch.supply_pin:U1.7', 'field': 'count'}}
    good['findings'][0]['why'] = 'R12 and {n1} caps on U1 near C8 (10u 25V), see SCH-002.'
    assert rv.lint(good, facts, rules) == []


@pytest.mark.parametrize('bad', [{}, {'stage': 'schematic'}, {'findings': 'x'}, [], None])
def test_lint_never_raises(bad):
    _, facts, rules = _load()
    assert rv.lint(bad, facts, rules)


def test_lint_cli(tmp_path, capsys):
    good, facts, _ = _load()
    (tmp_path / 'facts.json').write_text(json.dumps(facts))
    (tmp_path / 'findings.json').write_text(json.dumps(good))
    assert pr.lint_command(tmp_path) == 0
    good['score'] = 1
    (tmp_path / 'findings.json').write_text(json.dumps(good))
    assert pr.lint_command(tmp_path) == 1
    assert 'score' in capsys.readouterr().out


def test_lint_value_and_myth_allowances():
    good, facts, rules = _load()
    f = good['findings'][0]
    for rec in ('Add a {n1} Y capacitor.', 'Keep the return path continuous.'):
        f['numbers'] = {'n1': {'fact': 'sch.supply_pin:U1.7', 'field': 'count'}}
        f['recommendation'] = rec
        assert rv.lint(good, facts, rules) == []
    f['why'] = 'C8 (10u 25V) and C9 (100n) decouple U1.'
    assert rv.lint(good, facts, rules) == []


@pytest.mark.parametrize('rec', [
    'Isolate the primary ground from the secondary, bridged by C17.',
    'Separate the primary and secondary ground returns; do not merge them.',
    'Keep the isolated grounds isolated.',
    'Do not split the ground plane.',
    'Avoid a star ground; keep one continuous plane.',
    'Cut the cost; keep the plane solid.',
    'Never use single-point ground.',
    'Don\u2019t split the ground.',
    'Keep a continuous plane, do not split the ground, and avoid a star ground.',
    'Divide the load, keep the ground solid.',
    'Add a split resistor near the ground pin.',
    'Bridge the primary and secondary grounds at one point with a Y capacitor.',
    'Keep the primary and secondary grounds isolated and bridge them with a Y capacitor.',
])
def test_myth_guard_allows(rec):
    good, facts, rules = _load()
    good['findings'][0]['recommendation'] = rec
    assert rv.lint(good, facts, rules) == []


def test_stage_score():
    good, facts, rules = _load(); _, w = rv.load_rules()
    s = rv.stage_score(good, rules, w)
    assert s['verdict'] in ('FAIL', 'INCOMPLETE', 'PASS WITH CHANGES', 'PASS') and 0 <= s['overall'] <= 100
    assert s['coverage'] < 1.0                       # good.json has one cannot_tell
    allok = {**good, 'findings': [], 'summary': [],
             'outcomes': [{'rule': r['id'], 'outcome': 'ok', 'reason': ''} for r in rules]}
    assert rv.stage_score(allok, rules, w)['overall'] == 100
    low = json.loads(json.dumps(good)); low['findings'][0]['confidence'] = 'low'
    assert rv.stage_score(low, rules, w)['overall'] == 100   # low confidence does not lower the mark
    assert rv.stage_score(low, rules, w)['coverage'] < s['coverage']


def test_render():
    good, facts, rules = _load(); _, w = rv.load_rules()
    src = {x['id']: x for x in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    md = rv.render(good, facts, rules, src, rv.stage_score(good, rules, w))
    assert re.search(r'Schematic: (PASS|PASS WITH CHANGES|FAIL|INCOMPLETE) - \d+(\.\d)?/100 \(coverage \d+ %\)', md)
    assert good['findings'][0]['title'] in md and '{n' not in md
    assert md.index('Summary') < md.index('Findings') < md.index('Questions') < md.index('Not assessed')
    assert 'not a certification' in md
    es = rv.render(good, facts, rules, src, rv.stage_score(good, rules, w), lang='es')
    assert 'Esquemático: ' in es and 'Hallazgos' in es


def test_render_placeholders_order_and_sources():
    good, facts, rules = _load(); _, w = rv.load_rules()
    src = {x['id']: x for x in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    fid, field = next((f, k) for f in facts['facts'] for k, v in f.items()
                      if isinstance(v, (int, float)) and not isinstance(v, bool))
    g = json.loads(json.dumps(good))
    g['findings'][0]['why'] += ' It has {n1} of them.'
    g['findings'][0]['numbers'] = {'n1': {'fact': fid['id'], 'field': field}}
    g['findings'].append({**g['findings'][0], 'id': 'F2', 'rule': 'judgement', 'confidence': 'medium',
                          'severity': 'critical', 'title': 'Judged thing', 'numbers': {}, 'why': 'Odd.'})
    md = rv.render(g, facts, rules, src, rv.stage_score(g, rules, w))
    assert f"It has {fid[field]} of them." in md and '{n1}' not in md
    body = md[md.index('## Findings'):]
    assert body.index('Judged thing') < body.index(good['findings'][0]['title'])   # critical first
    assert "reviewer's judgement, not a rule" in md
    assert src['OTT2009']['title'] in md


def test_review_render_cli(tmp_path, capsys):
    import shutil
    (tmp_path / 'facts.json').write_text(json.dumps(sf.facts(sf.load_design(NET), {})))
    shutil.copy(ROOT / 'tests/fixtures/findings/good.json', tmp_path / 'findings.json')
    assert pr.render_command(tmp_path, 'en') == 0
    assert (tmp_path / 'review.md').read_text().startswith('# ')
    assert 'score' in json.loads((tmp_path / 'review.json').read_text())
    bad = json.loads((tmp_path / 'findings.json').read_text()); bad['stage'] = 'x'
    (tmp_path / 'findings.json').write_text(json.dumps(bad))
    (tmp_path / 'review.md').unlink()
    assert pr.render_command(tmp_path, 'en') == 1 and not (tmp_path / 'review.md').exists()


@pytest.mark.parametrize('deps', [['links.CM2'], ['grounds.chassis', 'roles.U2'],
                                  ['Link positions are unknown: each option header may be open or closed.']])
def test_lint_accepts_depends_on(deps):
    good, facts, rules = _load()
    good['findings'][0]['depends_on'] = deps
    assert rv.lint(good, facts, rules) == []


def test_lint_accepts_confirmed_without_assumptions():
    good, facts, rules = _load()
    good.update(understanding_confirmed=True, assumptions=[])
    good['findings'][0]['depends_on'] = []
    assert rv.lint(good, facts, rules) == []


def test_render_understanding_assumptions_and_rests_on():
    good, facts, rules = _load(); _, w = rv.load_rules()
    src = {x['id']: x for x in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    md = rv.render(good, facts, rules, src, rv.stage_score(good, rules, w))
    lines = md.splitlines()
    assert lines[0].startswith('# Schematic: ') and lines[2] == 'Understanding not confirmed by the designer.'
    a = md.index('## Assumptions')
    assert md.index('## Done well') < a < md.index('## Not assessed')
    assert '- Link positions are unknown: each option header may be open or closed.' in md[a:]
    assert '- Rests on: The cable on J3 leaves the enclosure.' in md
    ok = {**good, 'understanding_confirmed': True, 'assumptions': []}
    ok['findings'] = [{**good['findings'][0], 'depends_on': []}]
    md = rv.render(ok, facts, rules, src, rv.stage_score(ok, rules, w))
    assert md.splitlines()[2] == 'Understanding confirmed by the designer.' and 'Rests on' not in md
    assert md[md.index('## Assumptions'):].split('\n')[2] == 'none'
    es = rv.render(good, facts, rules, src, rv.stage_score(good, rules, w), lang='es')
    assert es.splitlines()[2] == 'Comprensión no confirmada por el diseñador.' and '## Supuestos' in es


def test_render_prints_none_for_empty_sections():
    good, facts, rules = _load(); _, w = rv.load_rules()
    src = {x['id']: x for x in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    empty = {**good, 'findings': [], 'summary': [], 'questions': [], 'done_well': [], 'not_assessed': [],
             'assumptions': [], 'outcomes': [{'rule': r['id'], 'outcome': 'ok', 'reason': 'Fine.'} for r in rules]}
    assert rv.lint(empty, facts, rules) == []
    for lang, none in (('en', 'none'), ('es', 'ninguno')):
        md = rv.render(empty, facts, rules, src, rv.stage_score(empty, rules, w), lang=lang)
        h = rv._HEADINGS[lang]
        for key in ('summary', 'findings', 'questions', 'done', 'assumptions', 'na'):
            sec = md[md.index(f"## {h[key]}"):].split('\n')
            assert sec[2] == none, (lang, key, sec[:4])
