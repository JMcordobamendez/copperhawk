# Audit: ChengminLi/AI-PCB-layout

- Repo: https://github.com/ChengminLi/AI-PCB-layout
- Commit audited: `e1b9a64ac9ac306647fa30094932fb792d17e373` (2026-10-19), shallow clone
- Method: read the whole tree (SKILL.md, all 10 reference files, all READMEs, CONTRIBUTING, LICENSE header). Parsed the example KiCad project files as data. Extracted the example's 39-page design report text with pypdf in an isolated uv environment. Ran **KiCad 10.0.6** `kicad-cli pcb drc` on a *copy* of the example board, our own tool on the repo's data files. No script from the repo was run. The repo contains no scripts.
- All paths below are relative to the repo root.

## Bottom line

**The repo has no executable code.** It is a *prompt-only* agent skill: `power-pcb-design/SKILL.md` plus 10 Markdown reference files, about 949 lines and 120 KB. The skill is a workflow protocol: 9 steps, a human approval gate after each step, and an evidence-type discipline. The "engine" is whatever LLM agent reads it.

The only machine-checkable artifacts are in the example project: a KiCad 7-format flyback board with a voltage-based `.kicad_dru` rule file, plus LTspice/ngspice schematics with `.meas` directives.

The example report says its numbers came from Python scripts: `check_spacing.py`, a Neumann loop-inductance script, a finite-difference board thermal model, `design_calc.py` and `make_case.py`. **None of these scripts is in the repo.** `power-pcb-design/references/implementation-and-delivery.md:7` says they are not bundled.

The repo is worth reading for its methodology. There is nothing to reuse as code.

---

## 1. Structure overview

| Path | What | Size |
|---|---|---|
| `power-pcb-design/SKILL.md` | Skill entry point. Covers scopes (`:12-23`), human review gates (`:25-49`), 7 working rules (`:51-59`) and the 9-step workflow (`:61-195`) | 209 lines |
| `power-pcb-design/references/*.md` | 10 guidance files: electrical-net-table, topologies, devices, regimes-and-standards, cad-and-tools, electrical-layout, insulation-and-copper, analysis-and-measurement, implementation-and-delivery, behavioral-evaluation | ~740 lines |
| `examples/emc-flyback-demo/design/` | KiCad project (`.kicad_pro/.kicad_pcb/.kicad_sch/.kicad_dru`), custom libraries, STEP models | ~4 MB (mostly STEP) |
| `examples/emc-flyback-demo/simulation/` | 2 LTspice `.asc` files, behavioural `.lib` (UC3845B, TL431, LTV817 subcircuits), `.asy` symbols, PNGs | ~0.5 MB |
| `examples/emc-flyback-demo/outputs/` | Gerber zip, JLC BOM and CPL, full BOM with datasheet and product links, case STEP and drawing | ~0.6 MB |
| `examples/emc-flyback-demo/report/` | 39-page design report PDF | 4.5 MB |
| `examples/_template/` | Example template README | — |
| `assets/overview.drawio` | Diagram | 10 KB |

- **Language:** English Markdown only. A search for `*.py, *.js, *.ts, *.sh, *.ipynb, *.json, *.yml, *.toml` found **0 files**. The only JSON-like file is the KiCad `.kicad_pro`.
- **Real code vs docs:** 0 lines of code. About 949 lines of skill Markdown. About 12 MB of example data, mostly STEP, PNG and PDF.

## 2. Analysis engines

- **Deterministic engines in the repo:** none. No parser, no geometry, no calculator, no DRC wrapper.
- **Deterministic artifacts (data, not code):**
  - `examples/emc-flyback-demo/design/emc_flyback.kicad_dru:1-24`: 7 custom clearance rules, which KiCad's own DRC executes.
  - `emc_flyback.kicad_pro`: net classes with per-class clearance, plus net-class patterns.
  - `simulation/EMC_flyback_power_stage.asc:186-194`: `.meas` directives for Vout_avg, Vds_max, Ipri_pk, Isec_pk, Pin, Pout, Eff, Pclamp and PQ1. The closed-loop file is similar. The simulator runs these.
- **LLM-dependent:** everything else. The agent is told to trace commutation loops, build the "electrical net table", derive rules, place, route and verify by itself, using whatever tools exist (`SKILL.md:59`, `cad-and-tools.md:3`).
- **Vision:** `SKILL.md:174` and `cad-and-tools.md:70` ask the agent to render focused images with DRC markers for the human gates. There is no vision pipeline or criteria.
- **Inputs (per the prose):** the user's CAD files (KiCad 9 in most detail), datasheets, simulation results, and DRC/ERC/netlist/BOM reports exported by the user (`SKILL.md:66-69`).
- **Outputs (per the prose):**
  - a step report template (`SKILL.md:37-47`);
  - the electrical net table, as 3 table schemas (`electrical-net-table.md:19-54`);
  - a check-record schema (`implementation-and-delivery.md:25-27`);
  - a gate log (`SKILL.md:33`);
  - CAD rule files and fabrication exports.

  None of these has a machine schema such as JSON Schema. They are Markdown table definitions.

## 3. Rules implemented

**No rule is implemented as code.** Below are (a) the only machine-enforced rules, which are example data, and (b) the prose "rules" that the LLM is told to follow.

### 3a. Machine-enforced (example project only, run by KiCad DRC)

| Location | Check | Threshold | Threshold source |
|---|---|---|---|
| `emc_flyback.kicad_dru:4-6` | P_HI/P_SIG to P_SIG clearance | 0.2 mm | Report Table 12: IPC-2221B Table 6-1 ("A6") ≤15 V = 0.13 mm, raised to the fab minimum. Hard-coded. |
| `emc_flyback.kicad_dru:7-9` | Every primary class to every secondary class | 2.5 mm | Report p.22: functional insulation (both sides SELV). Above IEC 60664-1 basic creepage of 1.4 mm at 100 V, PD2, material group IIIb. Hard-coded. |
| `emc_flyback.kicad_dru:10-12` | CHASSIS to secondary | 1.5 mm | Report: "as above". Hard-coded. |
| `emc_flyback.kicad_dru:13-21` | Pads inside the YPS / SGCH / CASE jumper courtyards (intended domain bridges) | 0.5 mm | IPC-2221B value at 100 V (report p.22). Scoped exception. |
| `emc_flyback.kicad_dru:22-24` | U2 (SOT-89) pad-to-pad | 0.3 mm | Package pitch exception. IPC value ≤30 V = 0.25 mm. |
| `emc_flyback.kicad_pro:461-587` (net classes) | Per-class clearance: Default/P_SIG/S_SIG 0.2 mm; CHASSIS/P_HI/P_PWR/S_HI 0.4 mm; P_HV 0.6 mm | as listed | IPC-2221B Table 6-1 by worst-case net voltage (report Table 12). P_HV uses 0.6 mm against the 0.5 mm IPC value for 51-100 V. |

Inconsistency: the README and report say there is a "3 mm copper-free band" (`examples/emc-flyback-demo/README.md` image caption). The enforced rule is 2.5 mm.

### 3b. Prose rules for the LLM (no thresholds by design)

- `SKILL.md:53-59` has 7 working rules:
  1. Separate requirement, calculated limit and heuristic.
  2. Derive di/dt paths from switching states.
  3. Preserve Kelvin and sense references.
  4. Derive insulation from the standard, and never reduce spacing to fit a package.
  5. Keep evidence types distinct.
  6. Never fabricate missing evidence.
  7. Match the tool version, and never write the user's files with an older tool.
- `electrical-net-table.md:86-93`: 6 rules for the net table. Worst case across runs. One row per branch. Every constraint traces to a CAD rule and a verification method.
- `topologies.md:87-242`: per-topology "traps" checklists, about 50 items. Examples: buck input capacitor behind vias, large switch-node copper, feedback under the inductor, boost output capacitor missing.
- `electrical-layout.md:5-48`: gate drive, sensing, planes, and the EMC source-path-receiver map.
- `insulation-and-copper.md:5-36`: what to record for insulation; IPC-2152 over IPC-2221; no fixed amps-per-via rule.
- `devices.md:7-14`: gate-drive ranges per technology, marked "orientation only, the datasheet governs".
- Placeholder threshold `cad-and-tools.md:41`: creepage `min 5mm`, explicitly marked as a placeholder.
- The skill deliberately ships **no normative values** (`insulation-and-copper.md:44`, `regimes-and-standards.md:3`). This is a deliberate design choice and a good one. It also means there is nothing to execute.

## 4. Physical and electrical calculations

**None is implemented as code.** These formulas appear in prose:

| Formula | Location | Assessment |
|---|---|---|
| i = C·dv/dt (common-mode displacement current) | `electrical-layout.md:44`, `electrical-net-table.md:78` | Correct as a first-order estimate. Presented as such. |
| C_eff ≥ Q_pulse/ΔV (driver decoupling) | `electrical-layout.md:28` | Correct starting point. Explicitly rejects the folk "×20" factor. |
| R_total ≳ 2·√(L/C) (gate loop damping) | `analysis-and-measurement.md:17` | Correct: the series-RLC critical damping condition, ζ = (R/2)·√(C/L) ≥ 1. Flagged as screening only because C_iss is nonlinear. |
| Cgd·dv/dt, Lcs·di/dt (spurious turn-on terms) | `analysis-and-measurement.md:17` | Screening terms, labelled as such. |
| Vcm = (V1+V2)/2; DM = V1−V2 or (V1−V2)/2 (6 dB) | `analysis-and-measurement.md:53` | Correct. The note about the two DM conventions is useful. |
| V = L·di/dt ("each 1 nH ≈ 1 V" for 4.7 A in 5 ns) | `electrical-net-table.md:103`; report p.22 (14 nH → ≈13 V) | Arithmetic checks out: 0.94 V/nH; 14 nH gives 13.2 V. |
| Loop L by Neumann double integral over track centre lines, 0.35 mm equivalent radius, no ground-plane image | Report p.23 (script absent) | **Not verified.** Code is missing. The skill itself warns that a fixed effective radius is invalid for pours and planes (`analysis-and-measurement.md:27`). Calling the result an "upper bound" is not rigorous: the thin-wire radius choice can bias it either way. Comparing rev D with rev E is reasonable. |
| Board thermal FD model: 0.2 mm grid, 2 layers, FR-4 k 0.8/0.3 W/mK, Nu = 0.54·Ra^¼, ε 0.9, compact component Rth, loss-temperature iteration | Report pp.18-19 (`thermal_model.py`, `extract2.py`, `run_revD.py` absent) | **Not verified.** Code is missing. The method is sound as described: the Nu correlation is the standard hot-upper-surface horizontal-plate correlation, and the report includes an energy balance and a sensitivity study. |
| IPC-2221B Table 6-1 clearance by voltage | Report Table 12 (`check_spacing.py` absent) | **Not verified.** Code is missing. Treating clearance = creepage on a flat board is geometrically right, but required values differ. The report notes this and uses IEC 60664-1 for the barrier. |
| IEC 60664-1 basic creepage 1.4 mm @100 V, PD2, MG IIIb | Report p.22 | Consistent with IEC 60664-1 Table F.5 as I recall it. **Not verified** against the standard text. |
| SPICE `.meas` RMS/MAX/AVG for the net table | `electrical-net-table.md:62-67`; `.asc:186-194` | Valid syntax. `PQ1 AVG V(drain,cs)*Id(M1)` is a standard loss measurement. The report says an earlier Q1 loss figure was wrong (`simulation/README.md`, section 1). |

## 5. Bibliographic sources actually cited

**Standards (named, no tables bundled):**
- `regimes-and-standards.md:45-65`:
  - IEC 62368-1, 60335-1, 61010-1, 62477-1, 61800-5-1/-3, 61558, 60601-1/-1-2, 61347, 62109-1/-2, 61851
  - ISO 6469-3, ISO 11452, ISO 7637-2, ISO 16750-2, ISO 26262
  - EN 50124-1, 50121-3-2, 50155; RTCA DO-160; MIL-STD-461/704
  - IEC 62619, 62133; UL 1973
  - CISPR 11/14/15/25/32/35; IEC 61000-3-2, -4-2/4/5/6, -6-2/-6-4
  - IEC 60664-1/-3/-4; UL 840
  - IPC-2221, IPC-2152, IPC-7352, IPC-6012, IPC-A-610, J-STD-001; AEC-Q100/101/200
- `insulation-and-copper.md:40-41`: IEC 60664-1, IPC-2152.

**URLs (10):**
- `electrical-layout.md:52-56`:
  - TI UC3845 datasheet
  - ADI MAXREFDES1176
  - ADI snubber article
  - TI ssztdb0 (CM EMI)
  - Würth EMI filter-debugging PDF
- `analysis-and-measurement.md:57-59`:
  - FastHenry2
  - Tektronix power-converter probing app note
  - ADI RAQ 188
- `insulation-and-copper.md:42`: TI creepage/clearance video.
- `implementation-and-delivery.md:9`: KiCad **8.0** CLI docs.

**Not cited:** no clause, table or page numbers, except report Table 12's "IPC-2221B A6". No textbooks or papers (Ott, Bogatin, Archambeault and others are absent). Citations are not machine-linked to rules.

## 6. MCP / CLI / agent integrations; KiCad compatibility

- **MCP servers:** none. **CLI tools:** none of its own. **Agent integration:** the `SKILL.md` frontmatter (`SKILL.md:1-4`, `name` and `description`), for Cursor, Claude Code and Codex skills folders (README, Quick start).
- **External tools documented, not wrapped:**
  - `cad-and-tools.md:31-35`: `kicad-cli pcb drc --format json --severity-all --schematic-parity --exit-code-violations` and `kicad-cli sch erc`.
  - `cad-and-tools.md:57-60`: Freerouting `-de/-do/-inc/-mp`.
  - `cad-and-tools.md:53`: `pcbnew.ZONE_FILLER(board).Fill(board.Zones())`.
  - `cad-and-tools.md:25`: the IPC API is mentioned.
  - The KiCad 9 `(constraint creepage …)` rule (`cad-and-tools.md:39-47`).
  - Analysis-tool menu (`cad-and-tools.md:76-84`): LTspice, ngspice, FastHenry, openEMS, Elmer and others.
- **Version targeted:**
  - Skill text: KiCad 9 (`cad-and-tools.md:14,27`).
  - Example files: KiCad 7 format. `.kicad_pcb` header `(version 20221018) (generator pcbnew)` and `.kicad_sch` `(version 20230121)`.
  - The examples table lists the example as "KiCad 7" (`examples/README.md`).
- **KiCad 10:** the skill text is mostly still valid. One item is outdated: "design blocks are schematic-only" (`cad-and-tools.md:22`), because KiCad 10 extends design blocks to the PCB. I tested the example board with KiCad **10.0.6** `kicad-cli pcb drc`:
  - It loads and runs. The `.kicad_dru` parses.
  - **0 clearance violations and 0 unconnected items.** This confirms the report's DRC claim.
  - 9 `courtyards_overlap` errors, which the report says are intended.
  - 159 cosmetic and library warnings.
  - **Schematic parity fails:**
    - 113 `net_conflict`: PCB nets are named `FP`, the schematic says `/FP`.
    - 9 `footprint_symbol_mismatch`: DNP attribute differs.
    - 88 `footprint_symbol_field_mismatch`.

  This contradicts "schematic and PCB netlists match exactly" (README results table) when checked strictly. Likely cause: the PCB was written by a generator script, not by "Update PCB from Schematic". Net topology is plausibly equal. Not verified.

## 7. Incomplete, experimental, stubbed or simulated parts

- **Missing scripts that the example depends on:** `check_spacing.py`, `loopL.py`, `design_calc.py`, `thermal/extract2.py`, `thermal_model.py`, `run_revD.py`, `make_case.py`. The report lists them in its file index (report p.~38). `implementation-and-delivery.md:7` says they are not bundled.
- **The example is not prototyped.** Every result is a prediction (`examples/emc-flyback-demo/README.md`, Status). Conducted emissions were not measured.
- **Simulation:** run in ngspice, "not run in LTspice itself". Behavioural controller models, generic diodes, a fitted MOSFET. Common-mode and Y-cap paths are not modelled (`simulation/README.md`, Limitations).
- **Behavioral evaluation:** 9 scenarios in prose (`behavioral-evaluation.md:5-13`), with no harness, fixtures or recorded results. The file says itself that "prompt walkthroughs alone establish only instruction coverage" (`:15`).
- **The example predates the current skill version.** It uses KiCad 7 and the older archive workflow. It is not verified that this skill revision produced it.
- **Missing assets:** 3 manufacturer 3D models (`design/EMC_Demo.3dshapes/README.md`). JLC BOM has gaps (README notes).

## 8. License and reuse restrictions

- **CC BY 4.0** for the whole repo, including contributions (`LICENSE`, `CONTRIBUTING.md`).
- Implications for code and prompt reuse:
  - Commercial use and adaptation are allowed.
  - **Attribution is required.** Credit the authors (README suggests "power-pcb-design skill by Chengmin Li, Xiao Yang, … CC BY 4.0"), link the license, and **state that changes were made**. This applies to verbatim or adapted prompt text in our skill.
  - **No patent grant** and no warranty.
  - Creative Commons itself does not recommend CC licenses for software.
  - Not OSI-approved. It can be mixed into an MIT or proprietary skill only if the attribution notice travels with the adapted parts.
  - No share-alike, so our derivative can use any license.
- **Ideas, methods and facts are not copyrightable.** Workflow concepts such as the net table, evidence types and gate protocol can be re-expressed in our own words without attribution. Attribution is still courteous.
- **Mixed licenses inside the examples:**
  - KiCad library 3D models are **CC BY-SA 4.0 with the KiCad library exception** (`design/EMC_Demo.3dshapes/README.md`).
  - Würth and Bourns models are excluded for licensing reasons.
  - The example board is CC BY 4.0, which is fine as a test fixture with attribution.

## 9. Capability matrix

| Capability | Status | Justification |
|---|---|---|
| Placement analysis | Not implemented | Prose procedure only: block floorplan, ordering, ratsnest metrics (`SKILL.md:104-128`). No code computes loops, ratsnest or groups. |
| Power integrity | Not implemented | Only mentioned: decoupling formula (`electrical-layout.md:28`), DC-drop tool list (`cad-and-tools.md:82`), regime notes (`regimes-and-standards.md:7-10`). No IR-drop or PDN code. |
| Ground return paths | Not implemented | Prose: trace currents per switching state, inspect returns after zone fill (`electrical-layout.md:5-14,36-40`; `SKILL.md:141,180`). No return-path analysis code. |
| Signal integrity | Not implemented | Scope is power electronics. Only sensitive-net and noise-margin prose (`electrical-net-table.md:45-54`). No impedance, crosstalk or timing. |
| Thermal analysis | Not verified | Skill gives method prose only (`analysis-and-measurement.md:35-43`). The example's FD thermal model is described in the report (pp.18-19), but its code (`thermal_model.py`) is absent (`implementation-and-delivery.md:7`). |
| EMC/EMI | Not implemented | Source-path-receiver prose and i = C·dv/dt (`electrical-layout.md:42-48`), plus the measurement protocol (`analysis-and-measurement.md:45-53`). No computation. Example EMC numbers are estimates, not measured. |
| DFM/DFA | Not implemented | Prose checklist (`implementation-and-delivery.md:29-35`). The example has fab outputs (`outputs/`), but there is no DFM check code. |
| Component datasheet checks | Not implemented | Prose: links in symbol fields, link checking, footprint audit against the datasheet (`SKILL.md:90-98`). The example `outputs/Full_BOM.csv` has datasheet and product URL columns (data only). No checker. |
| IPC compliance | Not implemented | Standards named (`regimes-and-standards.md:65`), no tables bundled (`insulation-and-copper.md:44`). The example's IPC-2221B check script (`check_spacing.py`) is absent. Only hard-coded rule values exist (`emc_flyback.kicad_dru:4-24`). |
| Automated scoring | Not implemented | No scoring anywhere. Results are pass/fail/unresolved/not_applicable labels (`implementation-and-delivery.md:27`). |
| Evidence and citations | Partially implemented | A well-specified evidence taxonomy and check-record schema in prose (`implementation-and-delivery.md:25-27`; `SKILL.md:53-58`). No code enforces it. Citations are document names and URLs, without clause or table numbers. |
| Visual AI inspection | Not implemented | Only "render focused images with DRC markers for the reviewer" (`SKILL.md:174`; `cad-and-tools.md:70`). No vision prompts, criteria or pipeline. |
| KiCad integration | Partially implemented | Correct, current `kicad-cli` DRC/ERC invocations and `.kicad_dru` syntax are documented (`cad-and-tools.md:29-53`). A working example `.kicad_dru` runs in KiCad 10.0.6 DRC (`emc_flyback.kicad_dru:1-24`). No wrapper code or MCP. |

"Evidence and citations" and "KiCad integration" are rated Partially because working artifacts exist: a schema to copy, and a rule file that ran. There is still no code.

## 10. Reuse, adapt, or build from scratch

**Reuse or adapt (with CC BY attribution if text is copied):**
- `power-pcb-design/references/implementation-and-delivery.md:25-27`: the check-record schema and the enums for result (`pass/fail/unresolved/not_applicable`) and evidence type (`measured/simulated/calculated_estimate/cad_checked/unavailable`). Adopt it directly as the JSON schema of our findings.
- `power-pcb-design/SKILL.md:51-59`: the working rules, especially rule 6 ("missing evidence stays missing; never claim a check ran") and the version-match rule. Good anti-hallucination guardrails.
- `power-pcb-design/references/electrical-net-table.md`: node, branch and sensitive-net tables, and the "value → constraint → CAD rule → verification" traceability (`:73-93`). A good data model for a power-board review.
- `power-pcb-design/references/topologies.md`: per-topology commutation cells and "traps". Good seed content for an LLM checklist, but each item needs a deterministic detector before it counts as a rule.
- `power-pcb-design/references/regimes-and-standards.md:41-65`: application-to-standards map, useful for scoping questions.
- `power-pcb-design/references/behavioral-evaluation.md`: the 9 scenarios as seeds for *our* eval harness. Build real fixtures with planted defects.
- `power-pcb-design/references/cad-and-tools.md:29-53`: kicad-cli DRC JSON flags, creepage-rule caveats, and the JSON-violation grouping idea.
- `examples/emc-flyback-demo/design/` (KiCad board, `.kicad_dru`, `.kicad_pro`) plus `report/EMC_flyback_design_report.pdf`. Use as a **test fixture**: a real 2-layer flyback with known loop areas and inductances (report Table 13), net classes and voltages. Our deterministic checks can be compared against these numbers. Note the KiCad 7 format and the parity naming issue.
- `examples/emc-flyback-demo/simulation/*.asc`: `.meas` pattern for regenerating stress tables. Fixture only.

**Build from scratch (nothing usable exists here):**
- KiCad file parser and geometry engine: kiutils or the KiCad 10 IPC API, plus shapely.
- Clearance and creepage checker by net voltage class, with IPC-2221B and IEC 60664-1 tables. Our own tables must cite clause and table numbers.
- Loop-area and loop-inductance estimator, with a stated method and validation against FastHenry.
- IPC-2152 current-capacity check per branch, and via-current checks.
- Return-path and plane-split detection, decoupling-distance checks, switch-node copper-area metric.
- Thermal estimator, if wanted.
- DRC/ERC JSON ingestion and severity mapping.
- Scoring.
- A vision-inspection rubric.
- MCP/CLI wrapper.
- Citation registry that links each rule to its source clause.

**Do not copy:**
- The example's hard-coded clearances (`emc_flyback.kicad_dru`): project-specific.
- The 5 mm creepage placeholder (`cad-and-tools.md:41`).
- Device gate-voltage ranges (`devices.md:9-14`) as defaults. The authors themselves say these are orientation only.
