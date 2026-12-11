# Consultant review: design

Date: 2026-12-07. Status: approved by the owner on 2026-12-07. Nothing here is built yet.

## Intent

Today CopperHawk is an inspector: it runs 16 coded checks out of 54 rules and prints a score. The owner
wants something else: **an external consultant**. You hand over the design, and you get back a written
review that finds what can cause trouble, explains why, and recommends what to change. The model is how
Henry Ott or Eric Bogatin would review a board: follow the current, put rough numbers on it, say the few
things that matter, and say what cannot be judged without a measurement.

The schematic may be analysed without restriction (owner's decision). The review covers schematic and
board together.

## What a consultant does, and what that means here

| A consultant... | In CopperHawk |
|---|---|
| asks about the product before reviewing | an intake brief (below) |
| looks at the real design, not a checklist | a facts layer that reads schematic and copper |
| follows the current and its return | loops and reference-plane continuity are first-class facts |
| puts numbers on the risk | every number comes from the facts layer, never from the model's eye |
| gives a short list in order of importance | findings ranked; an executive summary of at most five |
| explains the physics and cites where it comes from | each finding names a rule and its source location |
| says what is fine | a short "done well" section |
| says what was not looked at and what to measure | "not assessed", "questions for you", "how to confirm on the bench" |
| does not touch your files | read-only, as today |

## Goals

1. A review of a KiCad 10 project (schematic + board) that reads like a consultant's report.
2. Every figure in the report is traceable to a measured fact; every rule is traceable to a source.
3. Useful first on switching power converters (the owner's boards), without losing the MCU-board rules
   that exist.
4. The consultant also gives a score (owner's decision): one per stage and one overall, with coverage
   and verdict, computed by code from the review's outcomes together with the existing coded checks.

## Non-goals

- Modifying the design, auto-routing or auto-fixing.
- Field simulation. That is `2026-12-07-simulation-design.md`; this design only leaves a place for its
  results to enter as facts.
- Judging cables, enclosure and system grounding. The review asks about them; it does not assess them.
- Any statement of compliance with an EMC standard.

## Anti-goals (these make it a failure even if it runs)

- A number in the report that the facts layer did not produce.
- A citation of a source nobody read, or a rule that is one of the known myths (single-point ground in
  digital, analog/digital plane split, 20H, mixed decoupling values as a law...).
- Fifty findings of equal weight. A consultant who cannot rank is not worth the fee.
- Confident advice where the honest answer is "it depends on X; measure it this way".
- Copyrighted book text in the repository. Rules are paraphrased; only the location is cited.

## Approaches considered

**A. More coded rules.** Turn each expert rule into a pass/fail check. Reproducible and cannot invent,
but each rule costs code, only a few dozen of roughly nine hundred would ever land, and the result is
still a checklist with a score. It does not explain or rank.

**B. Direct reading by the model.** The model reads the files and the rule notes and writes the review.
Expert-like from day one, but a board file is thousands of coordinate lines; distances, areas and plane
continuity would be guessed. That breaks goal 2.

**C. Measure with code, judge with the model.** A facts layer (code, no opinions) plus a reviewer (the
model, bound by a contract) plus a linter that rejects a review whose numbers or citations are not
backed. **Chosen**, by the assistant on the owner's behalf: the owner described the outcome and left the
how open. It is the only option that gives judgement and reliable numbers together, and it matches what
the repository already has: an engine, a skill, and a `method = "llm_assisted"` value nobody uses yet.

## Review stages (owner's decision)

The review follows the order in which a design is made, and each stage can be run on its own, as soon
as its input exists. An error caught at an early stage is not carried into the next one.

| Stage | Needs | Looks at |
|---|---|---|
| **1. Schematic** | `.kicad_sch` only; no board yet | the circuit itself: what is missing, what is wrong, what will be hard to lay out |
| **2. Partition and stack-up** | board with parts placed; routing not needed | whether the functional areas are well zoned, and the layer stack |
| **3. Routing** | routed board | return paths, loops, decoupling mounting, I/O |

The review starts at stage 1 and stops at the last stage the files allow. The report says which stages
were run. Findings of stage 1 that are still open are repeated, briefly, at the top of later stages.

**Stage 1, schematic.** Reads parts, values, pins and nets; builds the roles and named loops (the "what
I understood" page belongs here). Typical findings: a rectifier with no snubber footprint; no
capacitor between isolated grounds; an input filter that may be under-damped or may destabilise the
converter (asks for the impedances); a supply pin with no decoupling; a signal that leaves the board
with no filter or protection; a gate drive with no series resistor; a sense signal routed as a single
net with no return of its own; unused inputs left floating; values that put a filter corner or a
resonance where it hurts. It also prepares stage 2: it lists the functional groups and which of them
are noisy, sensitive, isolated or I/O.

**Stage 2, partition and stack-up.** Uses footprint positions (already read today) and the board's
stack-up; no tracks needed. Partition facts: the region each functional group occupies, overlaps
between regions, parts that sit inside another group's region, distance from noisy groups (switches,
magnetics, rectifiers) to sensitive ones (sense, feedback, references), whether a path for the
noisy currents crosses a sensitive region, where the connectors are and whether filters and
protection sit next to them, the barrier between isolation domains, critical parts at the board edge,
what lies under and next to each magnetic. Stack-up facts: layers, copper and dielectric thickness,
which layers are planes (from the fills, or from the brief if not poured yet), distance from each
signal layer to its nearest plane, spacing of power-ground plane pairs, and how the stack scores
against the expert's stated objectives.

**Stage 3, routing.** Everything that needs tracks, zones and vias: reference continuity, layer
changes, loop geometry, decoupling mounting, isolation distances in copper.

## Design

Four parts. The first three are new; the fourth exists.

```
 project (.kicad_pro/.kicad_sch/.kicad_pcb)          review_brief.toml (intake)
              |                                                |
        pcbreview.py facts  ------------------------------->  facts.json
              |                                                |
        pcbreview.py audit (as today) -> audit.json            |
                                                               v
                     reviewer (model, SKILL.md contract) -> findings.json
                                                               |
        pcbreview.py review-lint  (rejects unbacked numbers, refs, citations)
                                                               |
        pcbreview.py review-render  ----------------------->  review.md
```

### 1. Intake brief

`review_brief.toml` next to the project. The skill asks the questions once and writes the file; later
reviews reuse it. Fields, all optional:

- what the product is, where it runs (bench, industrial, vehicle, space...), which standards matter;
- fab and stack-up source (already asked today);
- roles the heuristics cannot guess or got wrong: `[roles]` overrides for nets and parts;
- electrical data per net or loop: peak and RMS current, edge time, switching frequency, bus voltage;
- isolation: which grounds are separate domains and the working voltage across them;
- neighbours: boards stacked above or below, chassis, what cables leave the board;
- what worries the designer;
- report language (default: the language the designer writes in; the rule base stays in English).

Anything not answered becomes an **assumption** printed in the report, and any finding that depends on
it is marked as such. The review never blocks on a missing answer.

### 1b. "This is what I understood" (before any finding)

Everything downstream depends on the roles and loops being right, and they come from heuristics. So the
first thing the designer sees is not a finding but a one-page reading of the circuit: the topology in a
sentence, each rail and ground domain, the switch nodes, the named loops with their parts, and what the
heuristics could not place. The designer corrects it in a line; corrections are stored in the brief's
`[roles]`. A review may proceed without confirmation, but then says so at the top.

### 2. Facts layer (`pcbreview.py facts` -> `facts.json`)

Code only. It states what is there; it gives no verdicts. Every fact has a stable `id`, a `kind`, the
objects it is about (refs, nets, layer, coordinates) and its values with units.

From the schematic, for stage 1 (netlist export that is already run, plus the `.kicad_sch` where needed;
`facts` must work when there is no board file yet):

- parts: ref, value, footprint, library symbol, pin-to-net map;
- **roles**, by heuristics, overridable in the brief: power rails, ground nets, switch nodes, gate
  drives, input and output capacitors, switches, rectifiers, magnetics, current-sense elements,
  feedback nets, connectors and the nets that leave the board, isolation domains (ground nets with no
  galvanic path between them);
- **named loops**: ordered part lists for the loops a consultant looks at first, e.g. input capacitor -
  high switch - low switch; secondary - rectifier - output capacitor; gate driver - gate - source;
  decoupling capacitor - IC supply pin - ground pin.

From the board, for stage 3 (extending `load_board`, which today reads only pads, vias and texts; the
stage 2 facts are listed under "Review stages"):

- stack-up: copper layers, copper and dielectric thickness, which layers are planes;
- tracks per net: length, minimum and typical width, layers;
- zones: net, layer, filled outline, islands and unconnected fills;
- **reference continuity**: for each track of a critical net, the share of its length that has a filled
  zone on the adjacent layer directly under it, the net of that zone, and where the gaps are;
- **layer changes**: each via of a critical net, whether the reference plane changes, and the distance
  to the nearest stitching via or capacitor between the two references;
- **loop geometry**: for each named loop, the routed path, the enclosed area, the layers used and an
  order-of-magnitude inductance with the formula and its validity stated;
- decoupling: capacitor-to-pin distance and via count (exists in `plc_001`, moved into facts);
- neighbourhood of magnetics: parts, tracks and sensitive nets within a distance, copper under the core;
- isolation: minimum copper-to-copper distance between domains, per layer;
- board I/O: connector positions, distance from each to the nearest ground-to-chassis connection.

What the facts layer cannot know (currents, edges) comes from the brief, which `facts` takes as an
input. **Derived quantities are computed here, in code**, never by the model: for example the voltage
across a loop from its inductance fact and the brief's current and edge time. Each derived fact records
its formula and its inputs.

Details the builder should not have to guess:

- Zone fills are read as stored in the file (the tool is read-only and cannot refill). If KiCad's DRC
  reports fills out of date, that is itself a fact and the review says so first.
- On a two-layer board the "adjacent reference" is the other copper layer, and the fact carries the
  spacing (the board thickness), which is what makes it a poor reference.
- Copper drawn inside footprints (planar windings, shields) counts as copper of its net, but a winding
  is tagged as such: return-path rules do not apply to it, and it is never reported as "track without
  reference plane".
- The owner's target boards, which C1 must handle: four copper layers with planes, heavy copper, planar
  magnetics drawn as footprint copper with slots for the core, two isolated ground domains, through
  vias only. Arcs in tracks and hatched zones may be approximated; blind vias are out of scope for C1.

**Relation to the simulation design.** One board reader, this one, built first. `facts.json` is the
interface: the simulation stage takes the named loops and geometry from it and returns facts of its own
kinds (for example a solved loop inductance), which replace the order-of-magnitude estimate when
present. The simulation design currently describes its own reader through KiCad's Python API; aligning
that document is a decision for its author (see "Open").

### 3. Rule base

Expert rules use `method = "llm_assisted"`. On top of the existing 13 fields each has:

- `needs`: the fact kinds the rule cannot be applied without;
- `asks`: what to ask the designer when the facts or brief do not cover it;
- `confirm`: how to confirm the suspicion on the bench.

Source policy: an unread book is never a rule source. An expert rule enters the repository only after
the part of the book that inspires it has been read for that rule; the rule is written in our own words
and names the book, not its pages. The working index of Ott's book
(about 920 paraphrased rules, not yet proof-read) lives outside the repository, with the owner, and is handed to the builder
as a finding aid, not as evidence. Promoting a pack therefore includes re-reading those parts from the
owner's copy of the book, and updating `kb/sources.toml`, `docs/research/experts.md` and the README's
"not yet used as evidence" list for the sections actually read.

Expert rules live in their own file, `kb/expert_rules.toml`, carry the same scoring fields as the
existing rules (category, severity, evidence level) plus a `stage`, and **enter the score** (see
"Score"). The 54 rules of `kb/rules.toml` each get a `stage` too; an unimplemented deterministic rule
that overlaps a pack stays "not assessed" until someone codes it from the new facts, which is welcome
but not part of this design.

Packs, in the order of the stages:

1. **Schematic** (stage 1; Ott ch. 13 for converters, ch. 11 for decoupling presence, ch. 4 for filters,
   ch. 14 and 15 for protection at the connectors, ch. 7 for inductive loads; manufacturer notes already
   in `kb/sources.toml`).
2. **Partition** (stage 2; Ott 16.1 and ch. 17): functional areas, noisy apart from sensitive by
   placement and not by cutting planes, converters astride the boundary, I/O area and its ground,
   critical circuits away from the board edge and from the connectors, magnetics and what surrounds
   them (Ott 13.7).
3. **Stack-up** (stage 2; Ott 16.4): the six objectives, the stacks he recommends and warns against for
   each layer count.
4. **Return path and planes** (stage 3; Ott ch. 10, 16, 17): plane under every critical track, no track
   across a gap, reference change at vias, unconnected fills.
5. **Power-converter loops** (stage 3; Ott ch. 13 with the manufacturer notes, which are closer to
   modern fast-switching layouts than Ott's offline supplies): hot-loop area, rectifier loop, input
   capacitor mounting, primary-side copper facing chassis, snubbers tight, sensitive traces near the
   transformer.
6. **Decoupling mounting** (stage 3; Ott ch. 11): loop of each decoupling capacitor, count, placement.
7. **I/O and chassis** (stage 3; Ott ch. 3, 12, app. D): ground-to-chassis at the connectors, filters
   at the point of entry. Mostly questions, since cables and enclosure are not in the files.

Bogatin's rules join the same packs when his text is read; the structure does not change.

### 4. Reviewer contract (`SKILL.md`)

The model receives `facts.json`, `audit.json`, the brief and the applicable rules, and writes
`findings.json`. One finding:

- `title`; `severity` (critical, major, minor, note); `confidence` (high, medium, low);
- `where`: refs, nets, layer, coordinates, copied from facts;
- `evidence`: list of fact ids;
- `numbers`: every figure the finding quotes, each with its source: a fact id and field (measured or
  derived), a brief field, or a rule threshold. The model does no arithmetic of its own;
- `why`: the physical mechanism in two or three sentences;
- `rule`: rule id(s), from which the source location is taken;
- `recommendation`: what to change, concrete enough to act on;
- `depends_on`: assumptions from the brief it rests on;
- `confirm`: how to check it on the bench, when the rule gives one.

Besides findings: `done_well` (short), `questions` (things only the designer knows), `not_assessed`
(rule packs or rules skipped and what data would unlock them), `summary` (at most five finding ids, in
order).

**Repeatability.** A free-form review changes from run to run. To limit that:

- The reviewer works rule by rule: for every expert rule whose `needs` are met it records one outcome
  (`finding`, `ok`, `cannot_tell` with the reason). What was looked at is therefore explicit, and "ok"
  outcomes feed "done well".
- Ranking is not the model's taste: findings are ordered by severity, then confidence, then the size of
  the measured excess where the rule has a threshold. The model may move a finding up or down one place
  with a stated reason.
- The model never types a figure. Prose refers to declared numbers by placeholder (`{n1}`) and the
  renderer fills them in with units and rounding. This replaces scanning prose for stray numerals,
  which would trip on part values and reference designators.

The reviewer may reason beyond the rule base (a consultant does), but such a finding carries
`rule = "judgement"`, confidence no higher than medium, and still needs fact evidence.

### 5. Lint and render

`review-lint` fails the review if: a declared number does not match its source (to the rounding shown);
a placeholder has no declared number, or a digit appears in the prose outside a placeholder, a
reference designator, a net name or a part value copied from the facts; a ref, net or
layer does not exist in the design; a rule id is not in `kb/rules.toml`; a finding has no evidence; the
summary has more than five entries; a known myth is recommended. The skill fixes and re-lints; a review
that does not pass lint is not shown as a review.

`review-render` writes `review.md` from `findings.json`: the score line, executive summary, findings in
order, questions, done well, assumptions, not assessed, then the score table rule by rule.

### Score (owner's decision: the consultant gives a mark too)

The mark is computed by code, never written by the model, with the scoring that exists today (weight =
severity x evidence level, category weights, cap when a critical rule fails, PASS / PASS WITH CHANGES /
FAIL / INCOMPLETE by score and coverage). What changes is what feeds it and how it is cut:

- **Inputs**: the coded checks, as today, plus the reviewer's rule-by-rule outcomes. `ok` scores 1.
  `finding` scores 0, or a graded value when the rule has a threshold and the facts layer measured the
  excess (the grading is code, as in `graded()` today). `cannot_tell` is "not assessed": it lowers
  coverage, never the score.
- **Confidence**: a finding with low confidence is shown in the review but counts as "not assessed" in
  the mark. A finding outside the rule base (`rule = "judgement"`) never changes the mark.
- **Per stage**: one score, coverage and verdict for each stage that was run (schematic; partition and
  stack-up; routing) and an overall one over those stages. Coverage counts only the rules of the stages
  run, so a schematic-only review is not INCOMPLETE for lacking a board. The header reads, for example,
  "Schematic 78/100 (coverage 85 %) - Partition and stack-up 64/100 (coverage 70 %) - Overall FAIL
  59/100, capped by one critical finding".
- **Accepted risks** (second visit) keep scoring as findings; accepting a risk does not buy points. They
  are marked in the table.
- **Stability**: because the reviewer's outcomes can vary between runs, the evaluation records the
  spread of the mark over three runs per board, and the report states that the mark is an aid for
  comparing revisions of the same design, not a certification. Level-D rules (own heuristics) keep
  their 0.5 weight.

Order of presentation stays the consultant's: what to fix and why comes first; the mark tells how far
the design is and lets two revisions be compared.

### Second visit

A consultant who repeats last month's remarks is ignored. The designer can answer a finding in the
brief (`accepted` with a reason, `fixed`, `disagree` with a reason). The next review shows what was
fixed, re-checks what was claimed fixed against the new facts, lists accepted items once in a short
"accepted risks" section instead of as findings, and puts new findings first.

### Default behaviour of the skill

"Review my board" runs the consultant flow: intake (first time), facts, audit, review, lint, render. The
skill presents the consultant review with its score, coverage and verdict per stage. `audit` remains
available on its own as a command (coded checks only). The skill description and the README are
reworded to match: a consultant's review that also gives a mark.

## Testing

- **Facts**: known-answer tests like the existing pad-position test. Small synthetic boards with a known
  defect each (a slot under a track, a via that changes reference with no stitching, a loop of known
  area) and hand-computed expected values; plus the flyback fixture with values checked by hand.
- **Lint**: unit tests with good and deliberately bad `findings.json`.
- **Reviewer**: seeded-defect evaluation. Take a clean synthetic board and versions with one injected
  defect; a review must report the defect in its top findings and must not report it on the clean
  board. Run by hand per release; results recorded in `docs/`.
- Real boards of the owner are used for trials only with the owner's permission and are never copied
  into the repository. C2 is done when the seeded-defect evaluation on synthetic boards passes; a trial
  on a real board is a bonus, not a gate.

## Constraints

- KiCad 10 `kicad-cli`, as today. Read-only on the project.
- Python standard library as far as it goes; a geometry dependency is acceptable for polygon work if the
  builder finds stdlib impractical (assistant's call, not the owner's).
- The repository stays MIT and public: no book text, no third-party board without attribution.

## Left to the builder

- The role heuristics and the loop-tracing algorithm, and how far they go before asking the brief.
- Sampling pitch and tolerance for reference continuity; the inductance estimate and its stated limits.
- Exact field names of `facts.json` and `findings.json`.
- Whether `facts` stays in `pcbreview.py` or the file is split.

## Milestones

- **C0, thin slice**: stage 1 on one real schematic, end to end: roles and the "what I understood"
  page, five or six schematic rules, findings, lint, rendered report. Its purpose is to put a real
  report in front of the owner early and correct the format before the rest is built.
- **C1**: stage 1 complete (pack 1, brief, second-visit handling); stage 2: functional groups,
  partition facts, stack-up facts, packs 2 and 3. No track or zone reading is needed up to here, apart
  from recognising plane layers.
- **C2**: stage 3: board reader for tracks, zones and vias; reference continuity and loop geometry;
  packs 4 and 5; first seeded-defect evaluation, run three times per board to measure how stable the
  findings are.
- **C3**: packs 6 and 7; Bogatin's rules; hook for simulation facts.

## Open, for the owner

1. Whose repository this is and how changes should reach it (direct push, fork and pull request, or
   local only). Until answered, work stays in a local clone. The same answer decides who aligns the
   simulation design with the shared board reader.
2. Whether the owner's converter board may be used as a trial board (outside the repository).
