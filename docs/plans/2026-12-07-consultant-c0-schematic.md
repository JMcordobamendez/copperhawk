# Consultant review, milestone C0 (schematic thin slice): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stage 1 of the consultant review, end to end, on one real schematic: facts from the netlist, a
"what I understood" page, five expert rules, a reviewer contract, a linter, a stage score and a rendered
report.

**Architecture:** Two new modules beside `pcbreview.py`. `schfacts.py` turns a KiCad netlist into
`facts.json` (code, no opinions). `review.py` loads the expert rules, lints the reviewer's
`findings.json` against the facts, scores the stage with the existing `pcbreview.score`, and renders
`review.md`. The model writes only `findings.json`, following `SKILL.md`.

**Tech Stack:** Python 3.11+ standard library (`tomllib`, `json`, `re`); pytest; `kicad-cli` only to
export the netlist (the tests use a committed netlist and do not need KiCad).

**Spec:** `docs/design/2026-12-07-consultant-review-design.md` (approved 2026-12-07). This plan covers
its milestone C0 only.

## Global Constraints

- Read-only on the user's project. Outputs go to `--out`.
- The model never writes a figure, a score or a verdict. Figures reach prose through placeholders
  (`{n1}`); the score is computed by code.
- An expert rule enters `kb/expert_rules.toml` only after the part of the book that inspires it has been read
  for that rule. No book text in the repository: our own words, and the rule says it is inspired by the book,
  without page references.
- Never recommend a known myth (list in the header of `kb/rules.toml`).
- Standard library only.
- The 54 rules of `kb/rules.toml`, their checks and `tests/test_pcbreview.py` keep passing unchanged.
- Repository language is English. The rendered report has English and Spanish headings (`language` in
  the brief; default `en`).
- Commit messages carry no model identifier.

## Review Focus

Inputs the spec implies and a user will meet; each is pinned by a test in the task named.

1. **Hierarchical sheets**: net names carry a sheet path (`/power/SW`, `/GND`). Ground and role
   detection must work on the last path element. (Task 2)
2. **Option links**: a snubber or a Y capacitor wired through a jumper header must be found and
   reported as "present through link X", not as missing. (Task 2, 3)
3. **No ground recognised / nothing to review**: a netlist with no ground-like net or no switch must give
   facts with empty lists and an `understood.md` that says so, not a crash. (Task 3)
4. **Malformed or partial `findings.json`**: missing keys, unknown rule id, unknown ref. The linter
   reports every problem as text; it never raises. (Task 5)
5. **Passives with no pin function and multi-unit parts**: nodes without `pinfunction`; the same ref
   on many nets. Role detection must not depend on pin names for R, C, L. (Task 1, 2)

## File structure

| File | Responsibility |
|---|---|
| `schfacts.py` (new) | netlist -> design -> roles -> facts; `understood.md` |
| `review.py` (new) | expert rules, lint, stage score, render |
| `pcbreview.py` (modify `main`) | subcommands `facts`, `review-lint`, `review-render` |
| `kb/expert_rules.toml` (new) | five schematic rules, `SCH` category weight |
| `kb/sources.toml` (modify) | add `OTT2009` |
| `tests/fixtures/flyback/netlist.net` (new) | exported once, committed |
| `tests/test_schfacts.py`, `tests/test_review.py` (new) | known-answer tests |
| `SKILL.md`, `README.md` (modify) | consultant flow, stage 1 |
| `docs/trials/2026-12-flyback-schematic/` (new) | first real review, kept as record |

---

### Task 1: Netlist fixture and design loader

**Files:** Create `schfacts.py`, `tests/test_schfacts.py`, `tests/fixtures/flyback/netlist.net`.

**Interfaces:**
- Consumes: `pcbreview.parse_sexpr`, `kids`, `first`.
- Produces: `schfacts.load_design(netlist_path) -> dict` with
  `{'parts': {ref: {'value': str, 'footprint': str, 'lib': 'Lib:Part', 'pins': {pin: {'net': str, 'fn': str|None}}}},
  'nets': {name: [(ref, pin), ...]}}`. Power symbols (`#...`) are not parts.

- [ ] **Step 1: Export the fixture netlist** (any `kicad-cli` 9 or 10; the annotation warning is expected)

```bash
kicad-cli sch export netlist --format kicadsexpr -o tests/fixtures/flyback/netlist.net tests/fixtures/flyback/emc_flyback.kicad_sch
```

Add one line to `tests/fixtures/flyback/ATTRIBUTION.md`: `netlist.net` is derived from the schematic
with that command.

- [ ] **Step 2: Write the failing test**

```python
import schfacts as sf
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
```

- [ ] **Step 3: Run it** — `pytest tests/test_schfacts.py::test_load_design -v` — expected: FAIL (no module).
- [ ] **Step 4: Implement `load_design`.** `lib` comes from the component's `libsource` (`lib` + `:` +
  `part`). Keep `load_netlist` in `pcbreview.py` as it is.
- [ ] **Step 5: Run it** — expected: PASS.
- [ ] **Step 6: Commit** — `git add schfacts.py tests/test_schfacts.py tests/fixtures/flyback && git commit -m "schfacts: load a netlist as parts and nets"`

### Task 2: Roles, links and ground pairs

**Files:** Modify `schfacts.py`, `tests/test_schfacts.py`.

**Interfaces:**
- Consumes: `load_design`.
- Produces:
  - `schfacts.load_brief(path|None) -> dict` (TOML; missing file -> `{}`). Keys used here:
    `[roles]` `ref = "role"`; `[grounds]` `chassis = [net names]`.
  - `schfacts.roles(design, brief) -> dict` `{ref: role}` with roles `switch`, `diode`, `magnetic`,
    `capacitor`, `resistor`, `inductor`, `ic`, `optocoupler`, `connector`, `link`, `testpoint`,
    `mechanical`, `fuse`, `other`.
  - `schfacts.ground_nets(design, brief) -> dict` `{net: 'ground'|'chassis'}`.
  - `schfacts.reach(design, roles, net) -> dict` `{net2: [link refs crossed]}`: the net itself and the
    nets reachable through links only.
  - `schfacts.ground_pairs(design, roles, grounds) -> list` of
    `{'a': net, 'b': net, 'bridges': [{'ref', 'value', 'kind', 'via': [link refs]}]}` for every pair.

Decisions the implementer cannot guess:
- Role from `lib` first, ref prefix second: `Device:C*` capacitor, `Device:R*` resistor,
  `Device:L*`/`Filter_EMI*` inductor, `Device:D*`/`*:LED` diode, `Transistor_*` switch, `Isolator:*`
  optocoupler, `Device:Polyfuse`/`Fuse*` fuse, `Connector:TestPoint` testpoint, `Mechanical:*`
  mechanical; a part whose pin functions include both `P` and `S` families or whose ref starts with `T`
  is magnetic; `Connector_Generic:Conn_*` is `connector` when the ref starts with `J`, `P` or `X`, else
  `link`. `[roles]` in the brief wins over everything.
- A link connects pins in pairs (1,2), (3,4), (5,6): the layout of KiCad's `Conn_01x02` and
  `Conn_02xNN_Odd_Even`.
- Ground: last path element matches `GND|VSS|PGND|AGND|DGND|SGND|0V` (case-insensitive, optional
  suffix) -> `ground`; matches `CHASSIS|EARTH|PE|SHIELD` or listed in the brief -> `chassis`.
- A bridge is a two-pin part with one pin in `reach(a)` and the other in `reach(b)`; `kind` is its role;
  `via` lists the links crossed on either side. A link that joins the two nets directly is a bridge of
  kind `link`. An optocoupler or a magnetic across the pair is listed with its kind too.

- [ ] **Step 1: Write the failing tests**

```python
def _ctx():
    d = sf.load_design(NET); r = sf.roles(d, {}); g = sf.ground_nets(d, {})
    return d, r, g

def test_roles():
    d, r, g = _ctx()
    assert r['Q1'] == 'switch' and r['T1'] == 'magnetic' and r['U4'] == 'optocoupler'
    assert r['J1'] == 'connector' and r['SNUB'] == 'link' and r['YPS'] == 'link' and r['DRAIN'] == 'testpoint'
    assert r['L1'] == 'inductor' and r['F1'] == 'fuse' and r['MH1'] == 'mechanical'
    assert sf.roles(d, {'roles': {'SNUB': 'connector'}})['SNUB'] == 'connector'

def test_grounds_and_hierarchy():
    d, r, g = _ctx()
    assert g == {'PGND': 'ground', 'SGND': 'ground', 'CHASSIS': 'chassis'}
    fake = {'parts': {}, 'nets': {'/power/GND': [], '/io/SHIELD': [], '/power/SW': []}}
    assert sf.ground_nets(fake, {}) == {'/power/GND': 'ground', '/io/SHIELD': 'chassis'}

def test_reach_through_links():
    d, r, g = _ctx()
    assert sf.reach(d, r, '/DRV') == {'/DRV': [], '/RG1': ['RG'], '/RG2': ['RG'], '/RG3': ['RG']}

def test_ground_pairs():
    d, r, g = _ctx()
    pairs = {(p['a'], p['b']): p for p in sf.ground_pairs(d, r, g)}
    ps = {(b['ref'], b['kind'], tuple(b['via'])) for b in pairs[('PGND', 'SGND')]['bridges']}
    assert ('C23', 'capacitor', ('YPS',)) in ps and ('C24', 'capacitor', ('YPS',)) in ps
    assert ('U4', 'optocoupler', ()) in ps
    assert not any(k == 'resistor' for _, k, _ in ps)
    sc = {(b['ref'], b['kind']) for b in pairs[('CHASSIS', 'SGND')]['bridges']}
    assert ('SGCH', 'link') in sc
```

(Pairs are keyed with the two net names sorted.)

- [ ] **Step 2: Run** — `pytest tests/test_schfacts.py -v` — expected: the four new tests FAIL.
- [ ] **Step 3: Implement** `load_brief`, `roles`, `ground_nets`, `reach`, `ground_pairs`.
- [ ] **Step 4: Run** — expected: PASS. If a fixture assertion fails, open the schematic and settle which
  is right before changing either; record the check in the test's comment.
- [ ] **Step 5: Commit** — `git commit -am "schfacts: roles, option links and bridges between grounds"`

### Task 3: Facts, the understanding page and the `facts` command

**Files:** Modify `schfacts.py`, `pcbreview.py` (`main`), `tests/test_schfacts.py`.

**Interfaces:**
- Consumes: Task 2.
- Produces:
  - `schfacts.facts(design, brief) -> dict` `{'stage': 'schematic', 'parts': {ref: {'value', 'role'}},
    'nets': [names], 'facts': [fact, ...]}`. Every fact has `id` (stable: kind + `:` + key), `kind`,
    `refs`, `nets` and its own fields:
    - `sch.ground_pair` (key `A|B`): `a`, `b`, `bridges` as in Task 2.
    - `sch.switch` (key ref): `gate_net`, `drain_net`, `source_net`, `gate_series` (resistors with one
      pin in `reach(gate_net)` and the other on a net that an `ic` pin drives or that reaches one through
      links: `[{'ref', 'value', 'via'}]`), `gate_pulldown` (resistors from the gate net to the source net
      or to a ground).
    - `sch.rectifier` (key ref): a diode with one pin on a net that has a `magnetic` pin and the other on
      a net with a capacitor to a ground net. Fields `anode_net`, `cathode_net`, `snubber`:
      `[{'r', 'c', 'via'}]` for each series R-C whose ends are in `reach` of the two nets.
    - `sch.supply_pin` (key `ref.pin`): each `ic` pin whose function matches
      `VCC|VDD|VIN|IN|V\+|VS|AVDD|DVDD|VBAT`: `net`, `caps` (capacitors from that net to a ground:
      `[{'ref', 'value'}]`), `count`.
    - `sch.offboard` (key `ref.pin`): each `connector` pin: `net`, `ground` (the net is a ground or
      chassis), `series` (the first non-capacitor two-pin parts met from the pin), `shunt_caps`
      (capacitors from that net to a ground or chassis, through links), `protection` (diodes from that
      net to a ground or chassis).
  - `schfacts.understood(facts, design, brief, lang) -> str`: Markdown, one page: ground domains and how
    each pair is joined; switches with gate, drain and source nets; rectifiers; ICs with their supply
    nets; connectors and what leaves the board; then "could not place": parts with role `other`, and
    each empty list stated in words ("no switch found").
  - CLI: `pcbreview.py facts <netlist.net | project dir | .kicad_pro | .kicad_sch> [--brief FILE] --out DIR`
    writes `DIR/facts.json` and `DIR/understood.md`. For anything but a `.net` file it first runs the
    netlist export of `collect()`.

- [ ] **Step 1: Write the failing tests**

```python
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
```

The `R12`/`C17` pair must be confirmed in the schematic when the test first runs (R12 pin 1 is on
`/SEC`, C17 pin 2 on `VOUT`); if they are not in series, correct the expected value and say so in a
comment.

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement** `facts`, `understood` and the `facts` subcommand.
- [ ] **Step 4: Run** `pytest tests/test_schfacts.py -v` — expected: PASS. Then run
  `python3 pcbreview.py facts tests/fixtures/flyback/netlist.net --out /tmp/c0` and read
  `/tmp/c0/understood.md` against the schematic: every statement in it must be true.
- [ ] **Step 5: Commit** — `git commit -am "schfacts: schematic facts, understanding page, facts command"`

### Task 4: Expert rules and their sources

**Files:** Create `kb/expert_rules.toml`, `tests/test_review.py`, `review.py`. Modify `kb/sources.toml`,
`docs/research/experts.md`, `README.md` (the "not yet used as evidence" list).

**Interfaces:**
- Produces: `review.load_rules() -> (rules: list[dict], cat_weights: dict)` reading
  `kb/expert_rules.toml`. Each rule has the fields of `kb/rules.toml` plus `stage`, `needs` (fact kinds),
  `asks`, `confirm`. `method = "llm_assisted"`, `category = "SCH"`, `[category_weights] SCH = 12`
  (own choice, level D).

The five rules. Before writing each, **read the part of the book that inspires it** and check the rule against it;
`sources.where` names the subject, without pages. If the book does not say it, do not cite it: cite a source already in
`kb/sources.toml` that does, or use `OWN` with level D.

| id | Rule | needs | severity | Source to read first |
|---|---|---|---|---|
| SCH-001 | Isolated grounds of a converter have a capacitor path between them, or a stated alternative (shielded transformer, common-mode choke on the output) | `sch.ground_pair` | major | Ott 2009 (switching supplies) |
| SCH-002 | Each secondary rectifier has an R-C snubber, or at least its footprint | `sch.rectifier` | minor | Ott 2009 (switching supplies) |
| SCH-003 | Every IC supply pin has a decoupling capacitor on its own net | `sch.supply_pin` | major | Ott 2009 (decoupling); `HUBING1995` |
| SCH-004 | A power switch gate has series resistance and a defined off state (pull-down) | `sch.switch` | minor | a manufacturer note already in `kb/sources.toml` if one says it; else `OWN`, level D |
| SCH-005 | Every conductor that leaves the board is filtered or protected at the connector, or the review asks why not | `sch.offboard` | major | Ott 2009 (cables and immunity) |

Add to `kb/sources.toml` a source `OTT2009` (type `book`, Wiley, ISBN 978-0-470-18930-6, `verified =
true`, with a `rev` line saying the rules are inspired by it, without page references). Update the Ott entry of
`docs/research/experts.md` and the README list without page references.

- [ ] **Step 1: Write the failing test**

```python
import review as rv, pcbreview as pr
def test_expert_rules_complete():
    rules, w = rv.load_rules()
    src = {s['id'] for s in tomllib.loads((ROOT / 'kb/sources.toml').read_text())['source']}
    fields = {'id', 'name', 'category', 'severity', 'level', 'method', 'applies', 'milestone', 'sources', 'physics',
              'check', 'threshold', 'fix', 'exceptions', 'false_positives', 'confidence', 'stage', 'needs', 'asks', 'confirm'}
    assert [r['id'] for r in rules] == ['SCH-001', 'SCH-002', 'SCH-003', 'SCH-004', 'SCH-005']
    for r in rules:
        assert fields <= r.keys(), (r['id'], fields - r.keys())
        assert r['stage'] == 'schematic' and r['method'] == 'llm_assisted' and r['category'] in w
        assert r['severity'] in pr.SEVERITY and r['level'] in pr.EVIDENCE
        assert all(c['id'] in src for c in r['sources'])
        assert all(k.startswith('sch.') for k in r['needs'])
    base = {r['id'] for r in tomllib.loads((ROOT / 'kb/rules.toml').read_text())['rule']}
    assert not base & {r['id'] for r in rules}
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Read the book, write the rules, the source entry and `load_rules`.**
- [ ] **Step 4: Run** `pytest tests -v` — expected: PASS, including the untouched `test_pcbreview.py`
  tests that do not need `kicad-cli` 10.
- [ ] **Step 5: Commit** — `git commit -am "Expert rules for the schematic stage, inspired by Ott's book"`

### Task 5: Findings contract and linter

**Files:** Modify `review.py`, `tests/test_review.py`. Create `tests/fixtures/findings/good.json`.

**Interfaces:**
- Consumes: `facts.json` (Task 3), `load_rules`.
- Produces: `review.lint(findings: dict, facts: dict, rules: list) -> list[str]` (empty = clean; never
  raises on bad input) and the CLI `pcbreview.py review-lint --out DIR` (reads `DIR/facts.json`,
  `DIR/findings.json`; prints the problems; exit 1 if any).

`findings.json`, as the model writes it:

```json
{"stage": "schematic",
 "outcomes": [{"rule": "SCH-001", "outcome": "finding|ok|cannot_tell", "reason": "..."}],
 "findings": [{"id": "F1", "rule": "SCH-002", "title": "...", "severity": "major", "confidence": "high",
               "where": {"refs": ["D3"], "nets": ["/SEC"]}, "evidence": ["sch.rectifier:D3"],
               "numbers": {"n1": {"fact": "sch.supply_pin:U1.7", "field": "count"}},
               "why": "...", "recommendation": "...", "depends_on": [], "confirm": "..."}],
 "summary": ["F1"], "questions": ["..."], "done_well": ["..."], "not_assessed": ["..."]}
```

Lint rules, one message each:
1. Top-level keys present and of the right type; `stage` equals the facts' stage.
2. `outcomes` has exactly one entry per rule of that stage; outcome is one of the three values;
   `cannot_tell` has a non-empty reason.
3. Every finding's `rule` is a known rule id or `"judgement"`; a rule with outcome `finding` has at
   least one finding; a rule with `ok` or `cannot_tell` has none.
4. `severity` in critical/major/minor/note, `confidence` in high/medium/low; a `judgement` finding has
   confidence at most medium.
5. `evidence` is non-empty and every id exists in the facts; every ref and net in `where` exists.
6. Each `numbers` entry points to an existing fact and field whose value is a number.
7. Every `{nK}` in `title`, `why`, `recommendation`, `confirm` is declared; and no word of that prose
   contains a digit unless it is a placeholder, a ref, a net name or a part value present in the facts,
   or a rule id.
8. `summary` has at most five ids, all existing.
9. No key named `score`, `verdict` or `mark` anywhere.
10. Myth guard: a `recommendation` matching `split .*(ground|plane)|single[- ]point ground|star ground`
    is rejected.

- [ ] **Step 1: Write `tests/fixtures/findings/good.json`** against the flyback facts: outcomes for the
  five rules (SCH-001 `ok`; SCH-002 `ok`, since D3 and D7 have R12-C17; SCH-003 `ok`; SCH-004
  `cannot_tell` with a reason; SCH-005 `finding`), one finding `F1` on SCH-005 with evidence
  `sch.offboard:J3.1`, confidence high, summary `["F1"]`. It is a test input, not a judgement of the
  board.
- [ ] **Step 2: Write the failing tests**

```python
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
])
def test_lint_rejects(mutate, expect):
    good, facts, rules = _load(); mutate(good)
    msgs = rv.lint(good, facts, rules)
    assert msgs and any(expect in m for m in msgs)

@pytest.mark.parametrize('bad', [{}, {'stage': 'schematic'}, {'findings': 'x'}, [], None])
def test_lint_never_raises(bad):
    _, facts, rules = _load()
    assert rv.lint(bad, facts, rules)
```

- [ ] **Step 3: Run** — expected: FAIL.
- [ ] **Step 4: Implement `lint` and the `review-lint` subcommand.**
- [ ] **Step 5: Run** `pytest tests/test_review.py -v` — expected: PASS.
- [ ] **Step 6: Commit** — `git commit -am "review: findings contract and linter"`

### Task 6: Stage score and rendered report

**Files:** Modify `review.py`, `pcbreview.py` (`main`), `tests/test_review.py`.

**Interfaces:**
- Consumes: `pcbreview.score(results, rules, cat_weights)`; a linted `findings.json`.
- Produces:
  - `review.stage_score(findings, rules, cat_weights) -> dict`: the dict `pcbreview.score` returns.
    Results fed to it per rule: outcome `ok` -> `{'status': 'pass', 'score': 1}`; `finding` with any
    finding of confidence high or medium -> `{'status': 'fail', 'score': 0}`; `finding` with only
    low-confidence findings, or `cannot_tell` -> `{'status': 'not_assessed', 'score': None}`.
    `judgement` findings do not appear.
  - `review.render(findings, facts, rules, sources, score, lang='en') -> str`, sections in this order:
    score line; what was reviewed (stage, counts of parts and nets); summary; findings in order
    (severity critical > major > minor > note, then confidence high > medium > low, then as written);
    questions; done well; not assessed (including every `cannot_tell` with its reason); score table
    (rule, outcome, weight); a closing line that the mark compares revisions of one design and is not a
    certification. Each finding shows title, severity and confidence, where, why, recommendation, how
    to confirm, and the source as "`<title of source>`, `<where>`" taken from the rule (for `judgement`:
    "reviewer's judgement, not a rule"). Placeholders are replaced by the number from the fact.
  - Score line format, exactly: `Schematic: FAIL - 59/100 (coverage 80 %)` with the stage name
    capitalised, the verdict from `score`, and ", capped by a critical finding" appended when
    `uncapped` > `overall`.
  - `lang='es'` translates section headings and the stage name only (`Esquemático`, `Resumen`,
    `Hallazgos`, `Preguntas`, `Bien resuelto`, `No evaluado`, `Nota por regla`).
  - CLI: `pcbreview.py review-render --out DIR [--lang en|es]` runs lint first and refuses to render
    (exit 1, problems printed) if it is not clean; writes `DIR/review.md` and `DIR/review.json` (findings
    plus score).

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run** — expected: FAIL.
- [ ] **Step 3: Implement `stage_score`, `render` and `review-render`.**
- [ ] **Step 4: Run** `pytest tests -v` — expected: PASS.
- [ ] **Step 5: Commit** — `git commit -am "review: stage score and rendered report"`

### Task 7: Skill contract and the first real review

**Files:** Modify `SKILL.md`, `README.md`. Create `docs/trials/2026-12-flyback-schematic/` with
`understood.md`, `findings.json`, `review.md` and `notes.md`.

**Interfaces:** Consumes everything above. Produces the user-facing flow.

- [ ] **Step 1: Rewrite `SKILL.md`** so that "review my design" means the consultant flow, stage 1:
  1. run `facts`; show `understood.md` and ask the designer to correct it (corrections go to
     `review_brief.toml` `[roles]` / `[grounds]`; re-run `facts`);
  2. for each expert rule of the stage, in order, read the facts of the kinds in `needs` and record one
     outcome; write findings under the contract of Task 5 (copy the field list and the ten lint rules
     into the skill as the contract);
  3. run `review-lint`; fix and repeat until clean; never show an unlinted review;
  4. run `review-render`; present the report in the user's language: what to fix first, then the mark.
  Keep the existing "Never" list and add: never write a figure, a score or a verdict by hand; never
  state as fact what the facts do not contain: ask instead. Keep the `audit` section as the coded
  checks of the board.
  Update the skill description and the README opening to "a consultant's review that also gives a
  mark"; state that today only the schematic stage exists.
- [ ] **Step 2: Do the review of the flyback fixture by following the new `SKILL.md` literally**, with no
  other knowledge of the board, and save the four files. In `notes.md` record: which statements of
  `understood.md` were wrong; lint rounds needed; each finding judged by hand as right, wrong or
  generic; what the contract failed to prevent.
- [ ] **Step 3: Repeat the review twice more from scratch** and add to `notes.md` the three marks and
  which findings changed between runs.
- [ ] **Step 4: Run** `pytest tests -v` — expected: PASS.
- [ ] **Step 5: Commit** — `git add SKILL.md README.md docs/trials && git commit -m "Consultant flow for the schematic stage; first trial review of the flyback fixture"`

## Done when

- `pytest tests -v` passes (the two audit tests that need `kicad-cli` 10 may be skipped where it is not
  installed; say so).
- `docs/trials/2026-12-flyback-schematic/review.md` exists, passed lint, and `notes.md` judges it.
- The owner has read that review and said what to change in its format before C1 is planned.
