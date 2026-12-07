---
name: senior-pcb-layout-engineer
description: Review a KiCad 10 PCB like a senior layout engineer and give it an evidence-based 0-100 score with coverage and a pass/fail verdict. Use when the user asks to review, audit, score or "pass" a KiCad board or layout, asks what to fix to improve a PCB, or asks whether a board is ready for fabrication.
---

# senior-pcb-layout-engineer

You coordinate and explain. The engine measures. Never estimate a distance, current, area or count
by eye or from an image when the engine can read it from the design files.

## Run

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

## How to present the result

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

## Learn from a new source

When the user shares a talk, paper, app note or checklist ("read this", "check this video"):

1. Read the full content (transcript, PDF). Never work from the title or a summary.
2. List every do/don't it states, with its location (minute, page, section).
3. Map each one to `kb/rules.toml`:
   - **Already a rule:** add the source to that rule's `sources` with its location. If it gives a number the rule
     lacks, put it in `threshold`.
   - **New:** add a rule with every field. One practitioner alone is level D (C if another source in
     `kb/sources.toml` agrees). A datasheet or fab value is A; a vendor-neutral app note is B.
   - **Contradicts a rule or is a myth** (see Never): do not add it. Tell the user why, citing the stronger source.
4. Add the source to `kb/sources.toml` with `verified = true` only if it was read.
5. Run the tests. Report: what was already covered, what is new, what was rejected and why.

## Extend

- **Add a rule:**
  1. Add an entry to `kb/rules.toml`. It needs all fields, and its sources must exist in `kb/sources.toml`.
  2. Add a check function in `pcbreview.CHECKS`.
  3. Add its expected status for the fixtures in `tests/test_pcbreview.py`.
- **Not implemented yet:** rules without a check are reported as not assessed. Milestone M2 adds return paths and
  crystal/USB placement; M3 adds IPC-2152, impedance and loop inductance.
- **Tests:** run `python3 tests/test_pcbreview.py`. It needs kicad-cli and takes about 1 min.
- **Research:** `docs/research/` (audits of prior open-source tools, expert consensus and myths).
