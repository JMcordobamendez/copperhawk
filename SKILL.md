---
name: copperhawk
description: Review a KiCad 10 design like an external consultant - what can cause trouble, why, what to change and how to confirm it on the bench - in a review that also gives a mark computed by code. Today the consultant review covers the schematic stage only; the coded `audit` checks a laid-out board against a fab's limits. Use when the user asks to review, audit, score or "pass" a KiCad schematic, board or layout, asks what to fix in a design, or asks whether a board is ready for fabrication.
---

# CopperHawk

You coordinate and judge. Code measures and marks. Never estimate a distance, current, area or count by eye or
from an image when the code can read it from the design files.

Two tools:

- **Consultant review** (default for "review my design / schematic / board"): a written review of the design,
  stage by stage. **Only stage 1, the schematic, exists today.** Partition and stack-up (stage 2) and routing
  (stage 3) are not built: say so when the user has a board, and never review those stages by hand.
- **Audit**: the coded checks of a laid-out board (DRC, ERC, DFM against a fab, placement). Run it when the user
  asks about the board, the layout or fab readiness, and present it apart: its score is not the review's mark.

## Consultant review: schematic stage

Run the steps in order. Do not skip one, do not merge them.

### 1. Facts

```bash
python3 pcbreview.py facts <netlist.net | project dir | .kicad_pro | .kicad_sch> [--brief review_brief.toml] --out <dir>
```

- A project or schematic needs `kicad-cli` 10 to export the netlist; a `.net` file does not.
- Pass `--brief` when `review_brief.toml` exists next to the project.
- It writes `<dir>/facts.json` (everything the review may state) and `<dir>/understood.md`. It changes nothing.

### 2. What was understood

Show `understood.md` to the designer (in their language; keep refs, nets and values as written) and ask what is
wrong: roles, grounds, bridges, snubbers, supply pins, connectors. Corrections go in `review_brief.toml` next to the
project, then re-run step 1 with `--brief`:

```toml
[roles]              # ref = "role"; overrides the heuristics for that part
U7 = "ic"
JP2 = "link"
[grounds]
ground = ["RTN", "COM_ISO"]   # nets to treat as grounds
chassis = ["SHIELD_IO"]       # nets to treat as chassis
```

- Roles: `capacitor`, `resistor`, `inductor` (also ferrites and chokes), `diode`, `switch`, `optocoupler`, `fuse`,
  `testpoint`, `mechanical`, `magnetic`, `connector`, `link` (jumper or option header; its position, open or
  closed, is unknown), `ic`, `other`. `[roles]` takes part refs only, not nets.
- Grounds come from net names: `GND` and `VSS`, also with letters after them (`GNDA`, `GNDPWR`, `GNDISO`,
  `VSSA`), `PGND`, `AGND`, `DGND`, `SGND`, and `0V`, each with a suffix such as `GND_ISO` or `GND2` or none.
  `0V` followed by a digit (`0V9`, a 0.9 V rail) is not a ground. `CHASSIS`, `EARTH`, `PE`, `SHIELD` are
  chassis. `[grounds] ground` adds ground nets with other names (`RTN`, `COM`); `[grounds] chassis` adds
  chassis nets. A net in both lists is chassis.
- Link positions are not in the facts: `understood.md` shows bridges and paths through a link as possible,
  with the link named. Ask the designer which links are fitted.
- Set `understanding_confirmed` in `findings.json` to `true` only if the designer confirmed or corrected
  `understood.md`. If the designer does not answer, go on with `false`, and record what you had to assume in
  `assumptions`: at least "link positions are unknown" when a link sits on a path or bridge a rule looks at.

### 3. One outcome per rule

Take the rules of `kb/expert_rules.toml` with `stage = "schematic"`, in file order (SCH-001 to SCH-005). For each:

1. Read only the facts in `facts.json` whose `kind` is in the rule's `needs`. Each fact has `id`, `kind`, `refs`,
   `nets` and fields of its kind; `facts.json` also lists every part (`value`, `role`, `dnp`) and every net.
2. Apply the rule's `check`, with its `exceptions` and `false_positives` in mind.
3. Record exactly one outcome:
   - `ok`: the check passes for every fact. An ok rule carries no finding; a "pass with a note" goes in
     `done_well` or `questions`.
   - `finding`: at least one fact fails. Write one finding per problem, with `rule` set to the rule id.
   - `cannot_tell`: no fact of a needed kind, or the facts do not settle it. Give the reason, and put what the
     rule `asks` into `questions`.

Only the facts are facts. A capacitor inside a module, a datasheet guarantee, a cable length, a test level:
if the facts do not contain it, ask, and lower the confidence of any finding that rests on it. Two limits of
the facts matter most:

- **Links.** Whether a link (jumper, option header) is open or closed is not in the facts. An outcome that
  turns on it is `cannot_tell`, or a question, and the reason names the link (for example "depends on
  whether CM2 is fitted"). Never state a link position as fact unless the designer or the brief gave it.
- **Off-board paths.** `series` in `sch.offboard` lists only the first parts met from the pin, not the whole
  path. If the path there ends at a fuse, a series diode, a link or a connector, the rest of it is unknown and
  the filter may be beyond it: record `cannot_tell` or a question naming that part, not a finding.

- `confidence`: `high` when the facts alone settle it; `medium` when a part or document outside the schematic
  could change it; `low` when it is a suspicion. If the parts that decide it are in the schematic but not in
  the facts (past the end of `series`, behind a link, in the schematic's text), the confidence is `low` or
  the outcome is `cannot_tell`, never `medium`. Low findings are shown but do not count in the mark.
- `severity`: start from the rule's; it orders the report. The mark uses the rule's own weight.
- `depends_on`: when a finding rests on an assumption (an entry of `assumptions`) or on a brief value (a key
  such as `links.CM2`), list it; the report prints it as "Rests on".
- Beyond the rules, a finding may carry `rule = "judgement"`: confidence at most `medium`, fact evidence still
  required, and it never changes the mark. Use it sparingly.

### 4. Write `<dir>/findings.json`

The contract below is what `review-lint` enforces. Follow it exactly.

### 5. Lint until clean

```bash
python3 pcbreview.py review-lint --out <dir>
```

It prints one problem per line, or `clean`. Fix every problem and run it again. Never show a review, a finding
or a mark that has not passed lint.

### 6. Render

```bash
python3 pcbreview.py review-render --out <dir> --lang <en|es>
```

It lints again, computes the mark and writes `<dir>/review.md` and `<dir>/review.json`. `--lang` sets the
headings: use `es` for a Spanish-speaking user, else `en`. Write the prose of `findings.json` in that language.

### 7. Present

In the user's language, from `review.md`:

1. **Whether the understanding was confirmed** (the line under the mark) and the assumptions, when it was not.
2. **What to fix first**: the summary findings in order, each with where, why, recommendation, how to confirm,
   what it rests on, and the source.
3. **Questions** for the designer, and what was not assessed.
4. **The mark**: the first line of `review.md`, copied as it is. Say that it is computed by code from the
   outcomes, that `cannot_tell` and low-confidence findings lower the coverage and not the score, and that it
   compares revisions of one design; it is not a certification.

Give the path to `review.md`.

## Findings contract

`findings.json` is one object with exactly these top-level keys:

| Key | Content |
|---|---|
| `stage` | `"schematic"` (the `stage` of `facts.json`) |
| `understanding_confirmed` | `true` if the designer confirmed or corrected `understood.md`, else `false`. The report says it under the mark |
| `assumptions` | strings: what the review assumed for lack of an answer (for example that link positions are unknown); `[]` when none |
| `outcomes` | one `{"rule", "outcome", "reason"}` per schematic rule, none for other rules. `outcome` is `finding`, `ok` or `cannot_tell`; `reason` is a string, required and non-empty for `cannot_tell` (give one always) |
| `findings` | list of findings, below |
| `summary` | up to five finding ids, most important first, no duplicates: what to fix first |
| `questions` | strings: what only the designer knows |
| `done_well` | strings: short, from the ok outcomes |
| `not_assessed` | strings: what was not looked at and what data would allow it |

A finding has these keys and no others:

| Key | Content |
|---|---|
| `id` | non-empty, unique (`F1`, `F2`, ...) |
| `rule` | an expert rule id, or `"judgement"` |
| `title`, `why`, `recommendation` | required prose. `why`: the mechanism in two or three sentences. `recommendation`: what to change, concrete |
| `confirm` | optional prose: how to check it on the bench (from the rule's `confirm`) |
| `severity` | `critical`, `major`, `minor` or `note` |
| `confidence` | `high`, `medium` or `low` (at most `medium` for `judgement`) |
| `where` | `{"refs": [...], "nets": [...]}`: refs from `facts.json` `parts`, nets from `nets`, at least one in all |
| `evidence` | non-empty list of fact ids from `facts.json` |
| `numbers` | `{"n1": {"fact": "<fact id>", "field": "<field>"}}`; the field must hold a number. Today only `count` and `count_via_links` of `sch.supply_pin` do. Use `{}` when none |
| `depends_on` | strings: the assumptions or brief keys this finding rests on, each an entry of `assumptions` copied exactly or a brief key `section.key` (`links.CM2`, `grounds.chassis`); not finding ids. `[]` when none |

Consistency: a rule with outcome `finding` has at least one finding; a rule with `ok` or `cannot_tell` has none.

**Digits in prose.** Prose is every printed string: finding `title`, `why`, `recommendation`, `confirm` and each
`depends_on` entry; outcome `reason`; every entry of `assumptions`, `questions`, `done_well`, `not_assessed`. A
word there may carry a digit only if it is:

- a ref (`C3`), a net name (`+12V`, `/VIN_P`) or an expert rule id (`SCH-003`), or such words joined by `-` `/`
  `,` `;` `:` (`R12/C17`);
- a part's whole value exactly as in `facts.json` (`10n 1kV`, not `10n`), in a text that also names its ref;
- a placeholder `{nK}`, only in a finding's `title`, `why`, `recommendation` or `confirm`, with `nK` declared in
  that finding's `numbers`. The renderer fills in the value.

Anything else fails: pin numbers (`pin 7`: write "the VCC pin of U1"), finding ids that are not refs, units and
figures (`1 kV`, `3 MHz`, `20H`), pages, sections, years, standard numbers. Do not dodge the check by spelling
figures out in words.

**Never in the file:** a key named `score`, `verdict` or `mark`, at any depth. Code computes the mark.

**Myth guard:** `recommendation` must not recommend splitting or cutting a ground plane, a star ground, or a
single-point ground, nor joining grounds "at one point". A piece of a sentence that starts with "do not", "don't",
"never" or "avoid" is exempt. Bridging isolated grounds with a capacitor is not a myth.

One valid finding:

```json
{"id": "F1", "rule": "SCH-003", "title": "Supply pin of U5 on +3V3 has no decoupling capacitor",
 "severity": "major", "confidence": "medium",
 "where": {"refs": ["U5"], "nets": ["+3V3"]},
 "evidence": ["sch.supply_pin:U5.4"],
 "numbers": {"n1": {"fact": "sch.supply_pin:U5.4", "field": "count"}},
 "why": "U5 draws its switching current from +3V3. With {n1} capacitors on the pin, that current flows through the whole supply path and makes noise between the supply and ground pins.",
 "recommendation": "Add a ceramic capacitor from +3V3 to GND next to U5, sized from its datasheet.",
 "depends_on": [],
 "confirm": "Probe +3V3 at the pins of U5 with a short ground spring at operating load."}
```

## Audit: coded checks of the board

1. **Ask which fab will build the board** (and how many layers) unless the user already said. The DFM limits
   (track, clearance, via, annular ring, silkscreen, mask) depend on the fab, so never assume one.
   - Profiles live in `kb/fab/<name>.toml`; `pcbreview.py audit --help` lists them.
   - If the fab has no profile, offer to write one from the fab's published capabilities page: copy an
     existing profile, fill every value from that page, cite it in the header comment with the date.
     Do not guess a value; leave the profile unwritten if a limit cannot be found.
2. Run the engine:

```bash
python3 pcbreview.py audit <project dir or .kicad_pro> --fab <profile> --out <dir>
```

- Needs `kicad-cli` 10 (on PATH, `~/.local/bin`, or `KICAD_CLI=`). It takes about 30 s per board.
- It reads the files; it does not modify the project. KiCad may stay open, but unsaved edits are not seen.
- Output is `<dir>/report.md` (for the user) and `<dir>/audit.json` (every measurement).

### How to present the audit

1. **Verdict, score and coverage, always together.**
   - Write it as "FAIL - 59/100 - coverage 29 %".
   - Coverage is the share of applicable rules actually checked.
   - A high score with low coverage is not a pass. Say so.
   - If critical failures cap the score, say that the cap applies and give the uncapped score.
2. **Actions, in the report's order.** Most points gained come first. For each action give:
   - what to change, with references, nets, coordinates and layer from the findings;
   - why: the rule's `physics` in one or two sentences;
   - the source: the rule's `sources` with their location.
3. **Evidence level.**
   - Level D means our own heuristic, weighted 0.5. Never present it as a standard.
   - Level A or B cites a datasheet, fab or app note.
   - Level C is expert consensus.
4. **Not assessed.** List what was not checked and what data would allow it, e.g. routing,
   `power_budget.toml` with net currents, or the frame drawing.
5. **Limits.**
   - EMC and thermal findings are estimated risks. Never say a board "complies" with EMC.
   - This is an engineering review, not a certification.
6. **Language.** Answer in the user's language. The report and the rule base stay in English.

## Never

- Invent a standard, clause, page, value or citation. Every rule cites `kb/sources.toml`.
  Sources with `verified = false` are cited by location only. For example, IPC documents are paywalled
  and their values were not read.
- Enforce a myth: single-point ground, analog/digital ground split, 20H, 3W as a hard limit,
  90-degree corners for SI, or "100 nF per pin" as a law.
- Demand length matching or impedance control the physics does not need.
  For example, USB full speed on a short pair needs neither.
- Recommend splitting ground planes. Separate noisy and sensitive circuits by placement.
- Write a figure, a score or a verdict by hand. Figures come from the facts through `numbers`; the mark and the
  verdict come from `review-render` or `audit`.
- State as fact what the facts do not contain. Ask instead.

## Learn from a new source

When the user shares a talk, paper, app note or checklist ("read this", "check this video"):

1. Read the full content (transcript, PDF). Never work from the title or a summary.
2. List every do/don't it states, with its location (minute, page, section).
3. Map each one to `kb/rules.toml` (coded checks) or `kb/expert_rules.toml` (consultant review):
   - **Already a rule:** add the source to that rule's `sources` with its location. In `kb/expert_rules.toml` a
     book is cited as an inspiration: its `where` names the subject, without pages or sections. If it gives a number the rule
     lacks, put it in `threshold`.
   - **New:** add a rule with every field. One practitioner alone is level D (C if another source in
     `kb/sources.toml` agrees). A datasheet or fab value is A; a vendor-neutral app note is B.
   - **Contradicts a rule or is a myth** (see Never): do not add it. Tell the user why, citing the stronger source.
4. Add the source to `kb/sources.toml` with `verified = true` only if it was read.
5. Run the tests. Report: what was already covered, what is new, what was rejected and why.

## Extend

- **Add a coded rule:**
  1. Add an entry to `kb/rules.toml`. It needs all fields, and its sources must exist in `kb/sources.toml`.
  2. Add a check function in `pcbreview.CHECKS`.
  3. Add its expected status for the fixtures in `tests/test_pcbreview.py`.
- **Add an expert rule:** an entry in `kb/expert_rules.toml` with every field its header lists; `needs` names fact
  kinds that `schfacts.py` produces.
- **Not implemented yet:** coded rules without a check are reported as not assessed. Consultant stages 2 and 3
  come in milestones C1 and C2.
- **Tests:** `python3 -m pytest -q`. The audit tests need kicad-cli 10 and take about 1 min.
- **Research:** `docs/research/` (audits of prior open-source tools, expert consensus and myths).
