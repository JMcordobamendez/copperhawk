"""Consultant review: expert rules applied by a model to the schematic facts of schfacts.py. Standard library only."""
import re
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_rules(path=HERE / 'kb/expert_rules.toml'):
    """Expert rules and their category weights: (rules, {category: weight}).

    Every rule cites only sources registered in kb/sources.toml."""
    kb = tomllib.loads(Path(path).read_text(encoding='utf-8'))
    sources = {s['id'] for s in tomllib.loads((HERE / 'kb/sources.toml').read_text(encoding='utf-8'))['source']}
    for r in kb['rule']:
        for c in r['sources']:
            assert c['id'] in sources, f"{r['id']} cites unknown source {c['id']}"
    return kb['rule'], kb['category_weights']


_OUTCOMES = ('finding', 'ok', 'cannot_tell')
_SEVERITY = ('critical', 'major', 'minor', 'note')
_CONFIDENCE = ('high', 'medium', 'low')
_GND = r'(?:grounds?|grounding|gnd)'
_MYTH_SPLIT = re.compile(r'\b(?:split|cut|divid\w*)\b(?:\s+[\w-]+){0,2}\s+(?:grounds?|planes?|gnd)\b', re.I)
_MYTH_STAR = re.compile(r'\bstar[- ]?(?:ground|gnd)', re.I)
_MYTH_POINT = re.compile(r'\b(?:single|one)[- ]point\b(?:\s+of)?(?:\s+[\w-]+){0,2}?\s+' + _GND + r'\b', re.I)
_MYTH_JOIN = re.compile(r'\b(?:join\w*|tie\w*|tied|connect\w*)\b.*\b(?:at|to|in)\s+(?:one|a single|a common)\s+point\b',
                        re.I)
_NEGATED = re.compile(r"(?:do not|don't|never|avoid)\b", re.I)


def _is_myth(text):
    """True if text recommends splitting a ground plane, a star ground or a single-point ground.

    The text is cut into sentences at . ; : or a blank line and into pieces at , and at the words but, then
    and and. Each piece is checked alone; a piece starting with a negation (do not, don't, never, avoid) is
    exempt, and only that piece. The join/tie rule needs a ground word, which it looks for in the whole
    sentence, so that "Separate the grounds and join at one point" is caught."""
    text = text.replace('\u2019', "'")
    for sentence in re.split(r'[.;:]|\n\s*\n', text):
        has_gnd = re.search(r'\b' + _GND + r'\b', sentence, re.I)
        for piece in re.split(r',|\b(?:but|then|and)\b', sentence, flags=re.I):
            c = ' '.join(piece.split())
            if _NEGATED.match(c):
                continue
            if _MYTH_SPLIT.search(c) or _MYTH_STAR.search(c) or _MYTH_POINT.search(c) \
                    or (has_gnd and _MYTH_JOIN.search(c)):
                return True
    return False


_FINDING_KEYS = {'id', 'rule', 'title', 'severity', 'confidence', 'where', 'evidence', 'numbers', 'why',
                 'recommendation', 'depends_on', 'confirm'}
_PLACEHOLDER = re.compile(r'\{(n\d+)\}')
_PROSE = ('title', 'why', 'recommendation', 'confirm')
# A brief key that a finding may rest on: section.key, e.g. links.CM2 or grounds.chassis.
_BRIEF_KEY = re.compile(r'[A-Za-z_]\w*(?:\.[^\s.]+)+')


def _strs(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def _banned_keys(x, path=''):
    """Paths of keys named score, verdict or mark, at any depth."""
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            if isinstance(k, str) and k.lower() in ('score', 'verdict', 'mark'):
                out.append(f'{path}/{k}')
            out += _banned_keys(v, f'{path}/{k}')
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out += _banned_keys(v, f'{path}[{i}]')
    return out


def _allowed_words(facts, rules):
    """Words that may carry digits in prose: refs, net names, rule ids. Part values are handled apart."""
    parts = facts.get('parts') if isinstance(facts.get('parts'), dict) else {}
    ok = set(map(str, parts))
    nets = facts.get('nets') if isinstance(facts.get('nets'), list) else []
    ok.update(n for n in nets if isinstance(n, str))
    ok.update(r['id'] for r in rules if isinstance(r, dict) and 'id' in r)
    return ok


def _values(facts):
    parts = facts.get('parts') if isinstance(facts.get('parts'), dict) else {}
    return {str(r): p['value'] for r, p in parts.items()
            if isinstance(p, dict) and isinstance(p.get('value'), str) and p['value'].strip()}


_STRIP = '.,;:!?()[]"\''


def _digit_words(text, allowed, values):
    """Words of text that carry a digit and are not justified.

    A part value passes only as the whole value string, and only when a ref carrying that value is named
    in the same text. Spelled-out numbers ("thirty") are a known limit of this check."""
    named = {w.strip(_STRIP) for w in text.split()}
    named |= {x for w in list(named) for x in re.split(r'[-/,;:]', w) if x}
    for ref, val in values.items():
        if ref in named:
            text = re.sub(r'(?<![\w.])' + re.escape(val) + r'(?!\w)', ' ', text)
    bad = []
    for raw in text.split():
        w = raw.strip(_STRIP)
        if not any(c.isdigit() for c in w) or w in allowed:
            continue
        sub = [x for x in re.split(r'[-/,;:]', w) if x]
        if sub and all(x in allowed or not any(c.isdigit() for c in x) for x in sub):
            continue
        bad.append(w)
    return bad


def _check_text(text, label, allowed, values, declared=None):
    """Messages for one printed string. declared=None: no placeholders allowed (no numbers map here)."""
    m = []
    for ph in _PLACEHOLDER.findall(text):
        if declared is None:
            m.append(f'{label}: placeholder {{{ph}}} is only allowed in finding prose, which has a numbers map')
        elif ph not in declared:
            m.append(f'{label}: placeholder {{{ph}}} is not declared in numbers ({ph})')
    for w in _digit_words(_PLACEHOLDER.sub(' ', text), allowed, values):
        m.append(f'{label}: contains the figure {w!r}; write {{nK}} and declare it in numbers')
    return m


def lint(findings, facts, rules):
    """Problems found in a model's findings.json against the facts and the rules; [] when clean. Never raises.

    Known limit: numbers spelled out as words ("thirty") are not caught by the digit check."""
    try:
        return _lint(findings, facts, rules)
    except Exception as e:   # the gate must not crash on odd input; report it instead
        return [f'lint could not read the findings: {type(e).__name__}: {e}']


def _lint(f, facts, rules):
    m = []
    if not isinstance(facts, dict):
        facts = {}
    if not isinstance(f, dict):
        return ['findings must be a JSON object']
    stage = facts.get('stage')
    rules = [r for r in (rules or []) if isinstance(r, dict) and 'id' in r]
    stage_ids = [r['id'] for r in rules if r.get('stage') == stage]
    all_ids = {r['id'] for r in rules}
    facts_by_id = {x['id']: x for x in facts.get('facts', []) if isinstance(x, dict) and 'id' in x}
    parts = facts.get('parts') if isinstance(facts.get('parts'), dict) else {}
    nets = {n for n in facts.get('nets', []) if isinstance(n, str)} if isinstance(facts.get('nets'), list) else set()

    allowed, values = _allowed_words(facts, rules), _values(facts)
    # 1. top-level keys and types
    for k, t, name in (('stage', str, 'string'), ('understanding_confirmed', bool, 'boolean (true or false)'),
                       ('assumptions', list, 'list'), ('outcomes', list, 'list'), ('findings', list, 'list'),
                       ('summary', list, 'list'), ('questions', list, 'list'), ('done_well', list, 'list'),
                       ('not_assessed', list, 'list')):
        if k not in f:
            m.append(f'missing top-level key: {k}')
        elif not isinstance(f[k], t):
            m.append(f'top-level key {k} must be a {name}')
    if isinstance(f.get('stage'), str) and f['stage'] != stage:
        m.append(f"stage {f['stage']!r} does not match the facts' stage {stage!r}")
    for k in ('assumptions', 'questions', 'done_well', 'not_assessed'):
        if isinstance(f.get(k), list) and not _strs(f[k]):
            m.append(f'every entry of {k} must be a string')
    assumptions = {a.strip() for a in f.get('assumptions', []) if isinstance(a, str)} \
        if isinstance(f.get('assumptions'), list) else set()

    # 2. outcomes
    outcomes = {}
    if isinstance(f.get('outcomes'), list):
        seen = []
        for o in f['outcomes']:
            if not isinstance(o, dict):
                m.append('an outcome entry is not an object')
                continue
            rid = o.get('rule')
            if not isinstance(rid, str):
                m.append(f'outcome entry: rule must be a string, got {rid!r}')
                continue
            seen.append(rid)
            if o.get('outcome') not in _OUTCOMES:
                m.append(f"outcome of {rid}: {o.get('outcome')!r} is not one of {', '.join(_OUTCOMES)}")
            elif o['outcome'] == 'cannot_tell' and not (isinstance(o.get('reason'), str) and o['reason'].strip()):
                m.append(f'outcome of {rid}: cannot_tell needs a non-empty reason')
            outcomes[rid] = o.get('outcome')
            if isinstance(o.get('reason'), str):
                m += _check_text(o['reason'], f'outcome {rid} reason', allowed, values)
            elif o.get('reason') is not None:
                m.append(f'outcome {rid}: reason must be a string')
        for rid in stage_ids:
            n = seen.count(rid)
            if n != 1:
                m.append(f'outcome: rule {rid} must have exactly one outcome entry, found {n}')
        for rid in dict.fromkeys(seen):
            if rid not in stage_ids:
                m.append(f'outcome entry for {rid}, which is not a rule of the {stage} stage')

    for k in ('assumptions', 'questions', 'done_well', 'not_assessed'):
        if isinstance(f.get(k), list):
            for t in f[k]:
                if isinstance(t, str):
                    m += _check_text(t, k, allowed, values)
                    if k == 'assumptions' and not t.strip():
                        m.append('an entry of assumptions is empty')

    # per finding checks
    finds = f.get('findings') if isinstance(f.get('findings'), list) else []
    ids, per_rule = [], {}
    for i, x in enumerate(finds):
        if not isinstance(x, dict):
            m.append(f'finding #{i + 1} is not an object')
            continue
        fid = x.get('id')
        tag = f'finding {fid}' if isinstance(fid, str) else f'finding #{i + 1}'
        if not isinstance(fid, str) or not fid:
            m.append(f'{tag} has no id')
        else:
            if fid in ids:
                m.append(f'{tag}: duplicate id')
            ids.append(fid)
        for k in sorted(set(x) - _FINDING_KEYS, key=str):
            m.append(f'{tag}: unknown key {k!r}; the contract allows only {", ".join(sorted(_FINDING_KEYS))}')
        rule = x.get('rule')
        # 3
        if not isinstance(rule, str):
            m.append(f'{tag}: rule must be a string, got {rule!r}')
        elif rule != 'judgement' and rule not in all_ids:
            m.append(f'{tag}: unknown rule {rule!r}')
        else:
            per_rule[rule] = per_rule.get(rule, 0) + 1
        # 4
        if x.get('severity') not in _SEVERITY:
            m.append(f"{tag}: severity {x.get('severity')!r} is not one of {', '.join(_SEVERITY)}")
        if x.get('confidence') not in _CONFIDENCE:
            m.append(f"{tag}: confidence {x.get('confidence')!r} is not one of {', '.join(_CONFIDENCE)}")
        elif rule == 'judgement' and x['confidence'] == 'high':
            m.append(f'{tag}: a judgement finding has confidence at most medium')
        # 5
        ev = x.get('evidence')
        if not isinstance(ev, list) or not ev:
            m.append(f'{tag}: evidence must be a non-empty list of fact ids')
        else:
            for e in ev:
                if not isinstance(e, str) or e not in facts_by_id:
                    m.append(f'{tag}: evidence {e!r} is not a fact id')
        where = x.get('where')
        if not isinstance(where, dict):
            m.append(f'{tag}: where must be an object with refs and nets')
        else:
            for key, known, what in (('refs', parts, 'ref'), ('nets', nets, 'net')):
                lst = where.get(key, [])
                if not isinstance(lst, list):
                    m.append(f'{tag}: where.{key} must be a list')
                    continue
                for r in lst:
                    if not isinstance(r, str):
                        m.append(f'{tag}: {what} {r!r} must be a string')
                    elif r not in known:
                        m.append(f'{tag}: {what} {r!r} is not in the design')
            if not any(isinstance(where.get(k), list) and where[k] for k in ('refs', 'nets')):
                m.append(f'{tag}: where must name at least one ref or net')
        # 6
        nums = x.get('numbers', {})
        declared = set()
        if not isinstance(nums, dict):
            m.append(f'{tag}: numbers must be an object')
        else:
            for k, v in nums.items():
                declared.add(k)
                fact = facts_by_id.get(v.get('fact')) if isinstance(v, dict) and isinstance(v.get('fact'), str) else None
                if fact is None:
                    m.append(f'{tag}: number {k} points to a missing fact')
                    continue
                val = fact.get(v.get('field')) if isinstance(v.get('field'), str) else None
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    m.append(f"{tag}: number {k}: field {v.get('field')!r} of {v['fact']} is not a number")
        # 7, 10
        for key in _PROSE:
            t = x.get(key)
            if t is None:
                if key in ('title', 'why', 'recommendation'):
                    m.append(f'{tag}: missing {key}')
                continue
            if not isinstance(t, str):
                m.append(f'{tag}: {key} must be a string')
                continue
            m += _check_text(t, f'{tag}: {key}', allowed, values, declared)
        deps = x.get('depends_on', [])
        if not isinstance(deps, list):
            m.append(f'{tag}: depends_on must be a list of strings (assumptions or brief keys)')
        else:
            for d in deps:
                if not isinstance(d, str) or not d.strip():
                    m.append(f'{tag}: depends_on entry {d!r} must be a non-empty string')
                elif d.strip() in assumptions:
                    m += _check_text(d, f'{tag}: depends_on', allowed, values)
                elif _BRIEF_KEY.fullmatch(d.strip()):
                    m += _check_text(d.replace('.', ' '), f'{tag}: depends_on', allowed, values)
                else:
                    m.append(f'{tag}: depends_on {d!r} is neither an entry of assumptions nor a brief key '
                             '(section.key, e.g. links.CM2)')
                    m += _check_text(d, f'{tag}: depends_on', allowed, values)
        rec = x.get('recommendation')
        if isinstance(rec, str) and _is_myth(rec):
            m.append(f'{tag}: recommendation repeats a known myth (ground splitting / star ground)')

    # 3 (cont.)
    for rid in stage_ids:
        o, n = outcomes.get(rid), per_rule.get(rid, 0)
        if o == 'finding' and n == 0:
            m.append(f'rule {rid} has outcome finding but no finding')
        elif o in ('ok', 'cannot_tell') and n:
            m.append(f'rule {rid} has outcome {o} but has {n} finding(s)')

    # 8
    s = f.get('summary')
    if isinstance(s, list):
        if len(s) > 5:
            m.append('summary has more than five ids')
        for n, i in enumerate(s):
            if not isinstance(i, str) or i not in ids:
                m.append(f'summary id {i!r} is not a finding')
            elif i in s[:n]:
                m.append(f'summary id {i!r} is duplicated')

    # 9
    for p in _banned_keys(f):
        m.append(f'forbidden key (score, verdict or mark) at {p}; the model never writes a score or a verdict')
    return m


# ---------------------------------------------------------------- score and report
def stage_score(findings, rules, cat_weights):
    """The mark of one stage, computed by code from the outcomes and the confidence of the findings.

    ok -> pass; finding with a high or medium confidence finding -> fail; finding with only low-confidence
    findings, or cannot_tell -> not assessed. Judgement findings are not rules and do not count."""
    import pcbreview
    stage = findings.get('stage')
    by_rule = {}
    for x in findings.get('findings', []):
        by_rule.setdefault(x.get('rule'), []).append(x.get('confidence'))
    outcome = {o['rule']: o['outcome'] for o in findings.get('outcomes', [])}
    stage_rules = [r for r in rules if r.get('stage') == stage]
    results = {}
    for r in stage_rules:
        o = outcome.get(r['id'])
        if o == 'ok':
            results[r['id']] = {'status': 'pass', 'score': 1}
        elif o == 'finding' and any(c in ('high', 'medium') for c in by_rule.get(r['id'], [])):
            results[r['id']] = {'status': 'fail', 'score': 0}
        else:
            results[r['id']] = {'status': 'not_assessed', 'score': None}
    return pcbreview.score(results, stage_rules, cat_weights)


_HEADINGS = {
    'en': {'stage': 'Schematic', 'reviewed': 'Reviewed', 'summary': 'Summary', 'findings': 'Findings',
           'questions': 'Questions', 'done': 'Done well', 'assumptions': 'Assumptions', 'na': 'Not assessed',
           'table': 'Score by rule', 'none': 'none',
           'confirmed': 'Understanding confirmed by the designer.',
           'unconfirmed': 'Understanding not confirmed by the designer.'},
    'es': {'stage': 'Esquemático', 'reviewed': 'Revisado', 'summary': 'Resumen', 'findings': 'Hallazgos',
           'questions': 'Preguntas', 'done': 'Bien resuelto', 'assumptions': 'Supuestos', 'na': 'No evaluado',
           'table': 'Nota por regla', 'none': 'ninguno',
           'confirmed': 'Comprensión confirmada por el diseñador.',
           'unconfirmed': 'Comprensión no confirmada por el diseñador.'},
}


def _num(v):
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def _fill(text, finding, facts_by_id):
    """Replace each {nK} by the value of the fact field it declares."""
    def sub(m):
        d = finding.get('numbers', {}).get(m.group(1))
        if not d:
            return m.group(0)
        return _num(facts_by_id[d['fact']][d['field']])
    return _PLACEHOLDER.sub(sub, text)


def _source_line(finding, rules_by_id, sources):
    if finding['rule'] == 'judgement':
        return "reviewer's judgement, not a rule"
    parts = [f"{sources[c['id']]['title']}, {c['where']}" for c in rules_by_id[finding['rule']]['sources']]
    return '; '.join(parts)


def render(findings, facts, rules, sources, score, lang='en'):
    """Markdown report of a linted findings file. The model's prose is printed as written, only the
    {nK} placeholders are replaced by the numbers of the facts."""
    import pcbreview
    h = _HEADINGS[lang]
    stage = findings['stage']
    stage_name = h['stage'] if stage == 'schematic' else stage.capitalize()
    rules_by_id = {r['id']: r for r in rules}
    facts_by_id = {x['id']: x for x in facts.get('facts', [])}
    finds = {x['id']: x for x in findings.get('findings', [])}
    cap = ', capped by a critical finding' if score['uncapped'] > score['overall'] else ''
    L = [f"# {stage_name}: {score['verdict']} - {score['overall']:g}/100 (coverage {score['coverage'] * 100:.0f} %){cap}",
         '', h['confirmed'] if findings.get('understanding_confirmed') is True else h['unconfirmed'],
         '', f"## {h['reviewed']}", '',
         f"Stage: {stage_name}. Parts: {len(facts.get('parts', {}))}. Nets: {len(facts.get('nets', []))}.", '']

    def fnd(x):
        w = x.get('where', {})
        where = ', '.join(w.get('refs', []) + w.get('nets', []))
        out = [f"### {x['id']} {_fill(x['title'], x, facts_by_id)}", '',
               f"- Severity: {x['severity']}; confidence: {x['confidence']}",
               f"- Where: {where}",
               f"- Why: {_fill(x['why'], x, facts_by_id)}",
               f"- Recommendation: {_fill(x['recommendation'], x, facts_by_id)}"]
        if x.get('confirm'):
            out.append(f"- How to confirm: {_fill(x['confirm'], x, facts_by_id)}")
        if x.get('depends_on'):
            out.append(f"- Rests on: {'; '.join(x['depends_on'])}")
        out += [f"- Source: {_source_line(x, rules_by_id, sources)}", '']
        return out

    def items(lines):
        return lines or [h['none']]

    L += [f"## {h['summary']}", '']
    L += items([f"- {i}: {_fill(finds[i]['title'], finds[i], facts_by_id)}" for i in findings.get('summary', [])])
    L += ['', f"## {h['findings']}", '']
    order = sorted(findings.get('findings', []),
                   key=lambda x: (_SEVERITY.index(x['severity']), _CONFIDENCE.index(x['confidence'])))
    for x in order:
        L += fnd(x)
    if not order:
        L += [h['none'], '']
    L += [f"## {h['questions']}", ''] + items([f"- {q}" for q in findings.get('questions', [])])
    L += ['', f"## {h['done']}", ''] + items([f"- {d}" for d in findings.get('done_well', [])])
    L += ['', f"## {h['assumptions']}", ''] + items([f"- {a}" for a in findings.get('assumptions', [])])
    L += ['', f"## {h['na']}", '']
    for o in findings.get('outcomes', []):
        if o['outcome'] == 'cannot_tell':
            L.append(f"- {o['rule']} {rules_by_id[o['rule']]['name']}: {o['reason']}")
    for rid in sorted({x['rule'] for x in findings.get('findings', [])}):
        mine = [x for x in findings['findings'] if x['rule'] == rid]
        if rid != 'judgement' and not any(x['confidence'] != 'low' for x in mine):
            L.append(f"- {rid}: only low-confidence findings, not counted in the mark")
    L += [f"- {t}" for t in findings.get('not_assessed', [])]
    if L[-1] == '':
        L.append(h['none'])
    L += ['', f"## {h['table']}", '', '| Rule | Outcome | Weight |', '|---|---|---|']
    for o in findings.get('outcomes', []):
        r = rules_by_id[o['rule']]
        wt = pcbreview.SEVERITY[r['severity']] * pcbreview.EVIDENCE[r['level']]
        L.append(f"| {o['rule']} {r['name']} | {o['outcome']} | {wt:g} |")
    L += ['', 'The mark compares revisions of one design; it is not a certification.', '']
    return '\n'.join(L)
