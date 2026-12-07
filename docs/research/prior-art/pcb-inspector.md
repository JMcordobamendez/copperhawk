# Audit: takzen/pcb-inspector

- Source: https://github.com/takzen/pcb-inspector, commit `c687f70a38ce` (2026-11-22, "chore(release): v0.2.1"), shallow clone.
- Method: read every file under `src/`, all configs, the GitHub Action and workflow, README, MANUAL, and the test layout. Nothing from the repo was run (no tests, no CLI, no import of its package). Any runtime claim the repo makes (for example "422 tests passed", "pad positions match pcbnew on 10.0.6") is **Not verified**.
- All file:line references are relative to `src/pcb_inspector/` unless stated otherwise.

---

## 1. Structure overview

| Area | Files | Python lines | Role |
|---|---|---|---|
| `rules/` | base, registry, board_loader, decoupling, trace_width, differential_pairs, switching_loops, return_paths, kicad_drc_erc, vision_review | 1,688 | The 7 rules plus the registry |
| `kicad/` | sexpr_parser, pcb_model, net_classes, cli_wrapper, report_parser, live | 1,906 | Own `.kicad_pcb` parser, `kicad-cli` wrapper, DRC/ERC JSON parser, KiCad 10 IPC snapshot |
| `vision/` | client, prompts, renderer, base | 1,031 | Gemini/OpenAI/Claude/mock vision clients; renderer that calls `kicad-cli pcb render` |
| `core/` | models, config, aggregator, layers, exceptions | 946 | Finding model, YAML config, correlation, fix synthesis, score |
| `cli/` | main (Typer), watcher | 802 | CLI commands `version/rules/check/drc/analyze/vision/mcp`, `--watch`, `--live` |
| `mcp/` | server, tools | 537 | MCP server with 4 tools, 3 resources, 2 prompts |
| `reporters/` | terminal, markdown, json, html | 719 | Report output |
| **src total** | 44 `.py` | **7,653** | |
| `tests/` | 34 test files, 291 `def test_`, 5 golden `.kicad_pcb` | 5,758 | Not run |
| Docs | README.md (355), MANUAL.md (397), rules.yaml, `.pcb-inspector.yaml.example` | ~800 | |

- Language: Python ≥3.10. Dependencies: typer, pydantic 2, rich, pyyaml, shapely ≥2.1, mcp, python-dotenv. Optional: `anthropic>=1.7` (Claude vision), `kicad-python>=0.8` (live mode). `uv.lock` pins `mcp==2.1.1`.
- Packaging: one CLI entry point `pcb-inspector` (`pyproject.toml`). The repo has no SKILL.md, no `.claude/` directory and no agent files. The only "agent" content is the MCP prompt templates in `mcp/server.py:166-189`.
- Code-to-docs ratio: about 7.6k lines of real code against about 0.8k lines of docs. Most claims have code behind them. The code is heavily commented with "this used to be wrong" notes, which suggests real-board debugging.

## 2. Analysis engines

The repo has three "layers" (`core/layers.py`):

| Layer | Deterministic? | Input | How |
|---|---|---|---|
| L1: KiCad DRC/ERC | Yes (KiCad's own engine) | `.kicad_pcb`, `.kicad_sch` | `kicad-cli pcb drc --format json --severity-all [--schematic-parity] --units mm` and `kicad-cli sch erc --format json --severity-all` (`kicad/cli_wrapper.py:165-170, 214-221`). The JSON is parsed in `kicad/report_parser.py:101-259`. |
| L2: heuristics (5 rules) | Yes: pure geometry and name matching on the parsed board | `.kicad_pcb`, plus `.kicad_pro` for net classes | Own S-expression parser (`kicad/sexpr_parser.py`) builds a model (`kicad/pcb_model.py`). Geometry uses shapely (convex hull, polygon coverage). |
| L3: vision | No: LLM-dependent | PNG renders from `kicad-cli pcb render` (`vision/renderer.py:92-123`) | One request per side to Gemini (raw HTTP), OpenAI (raw HTTP) or Claude (Anthropic SDK). A free-form JSON answer is parsed into findings (`vision/prompts.py:79-165`). |

- **Input formats:** `.kicad_pcb` (KiCad 6–10 syntax, including the KiCad 10 inline-net format), `.kicad_pro` (JSON, net classes), `.kicad_sch` (only as a `kicad-cli` input; never parsed directly). A live board can also be fetched through the KiCad 10 IPC API (`kicad/live.py`). **No Gerber, ODB++, IPC-2581 or image inputs.** Gerber input is roadmap only (README.md:337). `export_gerbers`, `export_pdf`, `export_svg` and `export_netlist` exist in `cli_wrapper.py:238-314`, but nothing calls them.
- **Elements parsed** (`pcb_model.py:527-827`): layer table, board thickness (`general/thickness`), footprints (refdes, position, rotation, side), pads (number, type, position rotated into board coordinates, size, layers, net, `pinfunction`), straight and arc tracks, vias, zones with `filled_polygon` per layer, and net classes.
- **Not parsed:** Edge.Cuts outline, graphics, courtyards, silkscreen, stackup dielectric (εr, dielectric thickness), copper weight, pad drill, footprint values/MPNs, keepouts or rule areas, teardrops, and `.kicad_dru` custom rules.
- **Output formats:** Pydantic `AuditResult` with findings (id, severity, category, components, nets, coordinates, rationale, recommendation, raw_data with measured value and threshold, `correlated_with`, `actionable_fix`). Rendered as terminal (rich), Markdown, JSON, or self-contained HTML. The MCP tools return the same as dicts. The process exit code depends on `fail_on`.

## 3. Rules implemented

| Rule | Where | What it checks | Thresholds and their origin |
|---|---|---|---|
| `KICAD-DRC-ERC-001` | `rules/kicad_drc_erc.py:18-144`; parser `kicad/report_parser.py` | Runs KiCad DRC (with `--schematic-parity` when a sibling `.kicad_sch` exists, `cli_wrapper.py:324-325`) and ERC, then maps KiCad severity error→CRITICAL, warning→WARNING, exclusion/info→SUGGESTION (`report_parser.py:22-31`). Unconnected items are always CRITICAL (`:143-165`). Parity findings are grouped by type (`:167-209`). A missing or failed `kicad-cli` becomes its own finding (`kicad_drc_erc.py:72-99, 119-144`). | Thresholds come from the project's own KiCad rules. The tool adds none. |
| `HEUR-DEC-001` Decoupling proximity | `rules/decoupling.py:15-135` | For each footprint whose refdes matches `^(U\|IC)\d+[A-Z]?$` (`pcb_model.py:24`): each power pad (`pinfunction` regex `pcb_model.py:111-119`, else net-name heuristic `is_supply_net` `:80-106`) must have some `C\d+` footprint on the same net (else CRITICAL, `decoupling.py:55-74`). The nearest capacitor pad is found by straight-line pad-to-pad distance (`:90`). A capacitor on the opposite side gets `hypot(d, 2×board_thickness)` (`:94-95`). | `max_decoupling_distance_mm = 3.5` default (`core/config.py:42-45`; `rules.yaml`). CRITICAL at ≥ 3.5 × limit (`decoupling.py:35`). **Both hard-coded; no source cited.** The rationale claims "~1 nH per mm" (`:121`) without a source. The rule ignores `custom_rules` overrides: it reads `config.max_decoupling_distance_mm` directly (`:34`). |
| `HEUR-PWR-001` Power trace width | `rules/trace_width.py:14-186` | Tracks on supply nets (name-based, GND excluded, `:27-33`) narrower than max(floor, net-class `track_width`). One finding per (net, layer) (`:48-62`). WARNING when narrower than its own net class. SUGGESTION when it matches the net class but is below the floor. WARNING when there is no net class (`:105-160`). | Floor `min_power_trace_width_mm = 0.30` (`config.py:46-49`), overridable via `custom_rules.HEUR-PWR-001.min_width_mm` (`:42`). **Hard-coded; no current, copper weight, temperature rise or IPC reference.** The net-class comparison is the only design-intent-based part. |
| `HEUR-DIFF-001` Diff-pair skew | `rules/differential_pairs.py:88-218` | Pairs nets by suffix tables (`_DP/_DM`, `_P/_N`, `+/-`, `H/L`, …, `:18-29`). Length = sum of segment and arc lengths + (via count × board thickness) (`:101-109`). Skew = \|Lp − Ln\| (`:149`). "High-speed" pairs are detected by name tokens (USB, PCIE, HDMI, DDR, CLK, …) (`:35-55`). | `max_diff_pair_skew_mm = 0.15` (`config.py:50-53`). CRITICAL if skew > 1.0 mm on a high-speed-named pair (`:163`). Non-high-speed pairs are SUGGESTION only. **Hard-coded; no source.** The rationale says "1 mm ≈ 6-7 ps" (`:202`), which is plausible for FR-4 but uncited. |
| `HEUR-DCDC-001` Switching-loop area | `rules/switching_loops.py:20-155` | Nets whose name tokens include SW/LX/PH/PHASE/SWITCH/VSW/SWN (`:36`), confirmed by a pad `pinfunction` of SW/LX, or by an inductor (`L\d+`) plus an IC or diode on the net (`:54-67`). Area = **convex hull of all pad centres and track endpoints on that one net** (`:115-117`). | `MAX_RECOMMENDED_LOOP_AREA_MM2 = 30.0` (`:37`), overridable (`:76-78`). **Hard-coded; no source.** |
| `HEUR-GND-001` Ground reference | `rules/return_paths.py:21-261` | Collects GND-named zones (`:79-81`) and unions their filled copper per layer (`:87-98`). For every non-GND, non-supply segment ≥ 5 mm (`:113-118`), the covered length of the centreline over a GND pour on an adjacent copper layer in stack order (`:47-65`, `pcb_model.py:354-376`) must be ≥ 90 % (`:139`). A board with more than 5 tracks and no GND zone gets one WARNING (`:83-85`). All violations are merged into one finding (`:142-143`). | `MIN_TRACK_LENGTH_MM = 5.0` (`:34`), `MIN_REFERENCED_FRACTION = 0.9` (`:39`), both overridable. **Hard-coded; no source.** |
| `VISION-AI-001` Vision review | `rules/vision_review.py:31-209`; prompt `vision/prompts.py:16-56` | LLM checks silkscreen polarity, Pin 1 marks, refdes legibility, acid traps (<90°), detours, HV-near-LV, edge and mounting-hole clearance, connector orientation. | No numeric thresholds. Severity is whatever the model returns (`prompts.py:122-126`). |

Categories `THERMAL`, `PLACEMENT`, `SILKSCREEN` and `MECHANICAL` exist in the enum (`core/models.py:41-52`) and in `HEURISTIC_CATEGORIES` (`core/layers.py:24-34`). **No deterministic rule emits them.** Only the vision LLM can return them.

## 4. Physical and electrical calculations

**No electrical or physical model exists:** no IPC-2152/2221 current capacity, impedance, crosstalk, IR-drop, thermal, via current or inductance calculation. The roadmap lists IPC-2221 and via current as future work (README.md:333-339). The calculations that do exist are geometric:

| Calculation | Formula | Location | Correctness concerns |
|---|---|---|---|
| Arc track length | Circumcentre of start/mid/end, then radius × sweep (sweep direction picked by where mid falls) | `kicad/pcb_model.py:215-242` | Looks correct. Collinear input falls back to the chord. Reusable. |
| Pad absolute position | `x = X + (rx·cosθ + ry·sinθ)`, `y = Y + (−rx·sinθ + ry·cosθ)`; no mirroring for B.Cu | `pcb_model.py:632-636` | The comment says it matches pcbnew `PAD::GetPosition` on 633 pads of a KiCad 10.0.6 demo (Not verified). The sign convention fits KiCad's Y-down, CCW-on-screen rotation. Worth re-testing before reuse. |
| Decoupling distance | Euclidean pad-centre distance; opposite side: `hypot(d, 2·t_board)` | `rules/decoupling.py:90-95` | Not a loop-inductance proxy. It ignores the actual routed path, via count and placement, the capacitor's GND connection and the IC GND pin. The opposite-side penalty is ad hoc. Any capacitor on the rail qualifies, including bulk electrolytics. One capacitor can satisfy every pin; there is no one-capacitor-per-pin check. ICs and capacitors are found only by refdes prefix. |
| Diff-pair routed length | Σ segment/arc lengths + N_vias × board thickness | `rules/differential_pairs.py:101-109` | Each via is counted as full board thickness, so blind/buried vias and actual layer span are ignored. The whole net is summed, so stubs and branches are included. There is no coupled-region, gap or impedance check. Net-class `diff_pair_gap/width` are parsed (`net_classes.py`) but never used. |
| Switching-loop "area" | Convex hull of every pad centre and track endpoint on the SW net | `rules/switching_loops.py:115-117` | **Wrong physical quantity.** The hot loop that matters (Cin → high-side FET → low-side FET/diode → GND → Cin) is not on the SW net. This rule measures the spread of the SW node, which relates to dV/dt E-field coupling, while its rationale talks about di/dt H-field loop radiation (`:139-142`). A straight trace gives about 0 mm²; an L-shaped trace gives a large hull. The input capacitor and GND path are not considered. |
| GND reference coverage | Length of the segment centreline inside the union of adjacent-layer GND filled polygons, divided by segment length | `rules/return_paths.py:139, 148-166` | Uses the centreline only, ignoring trace width. Power planes never count as a reference, which gives false positives on boards that reference VCC planes. Falls back to the zone **outline** when the zone is unfilled (`pcb_model.py:301-310`), which overstates coverage. Reference-plane changes at vias and missing stitching vias are not checked. Splits narrower than 10 % of a segment pass. The geometry code (prepared geometry, `clip_by_rect`, `make_valid(method="structure")` for KiCad keyhole polygons) is solid and reusable. |
| Health score | `100·exp(−(C/3 + W/10 + S/40))` | `core/models.py:15-17, 139-153` | Arbitrary decay constants with no basis. All findings of a severity weigh the same. |
| Finding correlation | Findings sharing a component, plus (shared net or different category); or coordinates within 2.5 mm (STRtree) | `core/aggregator.py:24, 60-146` | Pure heuristic. The 2.5 mm radius is hard-coded. |

## 5. Bibliographic sources cited

**None.** A grep for IPC, IEEE, datasheet, app note, DOI and author names finds only a roadmap item "Automated IPC-2221 conductor spacing & current-carrying capacity calculator" (README.md:338, unchecked). No rule cites a standard, textbook, app note or datasheet for its thresholds or rationale. Rationale strings ("~1 nH per mm", "1 mm ≈ 6-7 ps", "acts as an efficient loop antenna") are unsourced rules of thumb.

## 6. MCP, CLI and agent integrations; KiCad version compatibility

- **CLI** (`cli/main.py:390-602`): `version`, `rules`, `check`, `drc`, `analyze`, `vision`, `mcp`. Options include `--watch` (polling watcher, `cli/watcher.py`), `--live`, `--fail-on`, `--require-kicad-cli`, and `--format terminal|markdown|json|html|all`.
- **MCP server** (`mcp/server.py`): tools `inspect_project`, `check_decoupling`, `run_drc`, `get_actionable_fixes` (all accept `live=true`); resources `rules://list`, `rules://categories`, `schema://actionable_fix`; prompts `pcb_design_review`, `pcb_repair_loop`. It imports `from mcp.server.mcpserver import MCPServer` (`mcp/server.py:12`). `uv.lock` pins `mcp 2.1.1`, but `pyproject.toml` allows `mcp>=1.0.0`, and 1.x would not provide that module path. **Not verified** that it starts.
- **Agent coupling:** the README is built around "Konnect" (a third-party KiCad MCP by mixelpixx) as the editing side. `ActionableFix` (`core/models.py:70-85`, `core/aggregator.py:164-344`) gives action types such as `RELOCATE_COMPONENT` and `WIDEN_TRACE`. For `RELOCATE_COMPONENT`, `target_coordinates` is the IC pin position, not a computed placement (`aggregator.py:185-194`).
- **GitHub Action** (`.github/actions/pcb-inspector/action.yml`): composite action that installs KiCad 10 from the `ppa:kicad/kicad-10.0-releases` PPA (with a SHA-256-checked fallback for Ubuntu 26.04) and runs `check --require-kicad-cli`. Action inputs are interpolated directly into `run:` shell lines, so script injection is possible if inputs are untrusted. A self-test workflow asserts the golden flawed boards produce CRITICAL DRC and DECOUPLING findings.
- **KiCad versions:**
  - Parser: handles KiCad 5 legacy net classes, KiCad 6/7 `fp_text reference`, KiCad 8+ `property "Reference"`, and the **KiCad 10 format** where nets are named inline and there is no top-level net table (`pcb_model.py:432-493`). Test fixtures include `tests/golden_samples/kicad10_format/*.kicad_pcb` with `(version 20260206)` and `generator_version "10.0"`.
  - `kicad-cli` discovery: paths for 8.0, 9.0 and 10.0 (`cli_wrapper.py:34-53`). `pcb render` needs KiCad 9+ (the code says so, `vision/client.py:136`).
  - Live mode: uses the KiCad 10 IPC API via `kipy` (`kicad/live.py:64-99`). It calls `board.get_as_string()`, snapshots the project into a temp dir and audits the copy.
  - **Would it work with KiCad 10?** By code inspection, yes: the KiCad 10 file format is explicitly handled and the Action pins KiCad 10. **Not verified** by running it. It does not use the pcbnew SWIG API at all, so the SWIG deprecation in KiCad 10 does not affect it.

## 7. Incomplete, experimental, stubbed or simulated parts

- **`MockVisionClient`** returns two **fabricated default findings** (U1 "Missing Pin 1", C1 "acid trap") whatever the image shows (`vision/client.py:521-551`). It is selected for any model name containing "mock" (`:561-562`). The offline SVG renderer (`vision/renderer.py:125-240`) draws no silkscreen. Its own docstring says it is only usable with the mock.
- **Vision model names** `gemini-3.8-flash`, `gpt-6-astra`, `fable-5`/`claude-fable-5(-1)` and the Anthropic beta flag `server-side-fallback-2026-07-01` with `fallbacks="default"` (`vision/client.py:389-401, 457-459`) are **Not verified** as existing or accepted by those APIs. No accuracy data, false-positive rate or benchmark exists for the vision layer.
- `Finding.visual_snapshot` is rendered by the Markdown and HTML reporters (`reporters/markdown_reporter.py:128`, `reporters/html_reporter.py:90`), but **no code ever sets it**. The README promise of "Visual snapshots / highlighted bounding boxes" (README.md:200) is not implemented.
- `Severity.PASS` findings are never emitted by any rule. The README's "All power rails decoupled" PASS example (README.md:194) is not implemented.
- README "CRITICAL: bypass capacitor on wrong side of via" (README.md:191) and "High-speed trace crossing ground slot" (:192): no rule checks either specifically. The second is only indirectly covered by HEUR-GND-001's ≥ 10 % coverage loss.
- Vision prompt items "Schematic intent vs. PCB visual cross-check" and "clustering balance" (README.md:175-180) exist only as LLM prompt text.
- `cli_wrapper.export_gerbers/export_pdf/export_svg/export_netlist` (`kicad/cli_wrapper.py:238-314`) are dead code.
- Config hierarchy: the first YAML found wins, so a project file **replaces** the global one instead of merging (`core/config.py:87-124`), although the example file describes "override global defaults".
- `footprints` is a dict keyed by refdes (`pcb_model.py:677`), so duplicate or unannotated refdes are silently overwritten.
- The tests were not run. There are 291 test functions; the README badge claims "422 passed | 91 %". KiCad demo-board tests are skipped when KiCad is not installed (`tests/test_kicad_demos.py:1-17`).

## 8. License and reuse restrictions

- MIT (`LICENSE`, `pyproject.toml`). Copy, modify and redistribute freely, keeping the copyright notice and license text.
- Runtime dependencies are permissive: shapely (BSD), pydantic (MIT), typer (MIT), rich (MIT), pyyaml (MIT), mcp (MIT). `kicad-python` (kipy) is MIT per its PyPI metadata (Not verified here). It is only needed for live mode.
- Not a license issue, but relevant: Layer 3 uploads full board renders to third-party APIs (Google, OpenAI, Anthropic). That is a design-IP exposure decision.

## 9. Capability matrix

| Capability | Status | Justification |
|---|---|---|
| Placement analysis | Partially implemented | Only decoupling-capacitor distance (`rules/decoupling.py:90-102`). No generic placement, keep-out, connector-edge or analog/digital partition rules. Other placement checks are LLM prompt text only (`vision/prompts.py:30-33`). |
| Power integrity | Partially implemented | Fixed-floor or net-class trace width (`rules/trace_width.py:42-55`) and decoupling distance. No IR-drop, current, plane impedance or via-count model. |
| Ground return paths | Partially implemented | Adjacent-layer GND-pour coverage of segment centrelines (`rules/return_paths.py:107-140`). No via-transition or stitching check, and power planes are not accepted as references. |
| Signal integrity | Partially implemented | Diff-pair length skew only (`rules/differential_pairs.py:147-163`). No impedance, gap, crosstalk, stub or termination checks. Net-class diff-pair width and gap are parsed but unused. |
| Thermal analysis | Not implemented | `THERMAL` is an enum value only (`core/models.py:48`); no rule emits it. The roadmap lists it (README.md:333). |
| EMC/EMI | Partially implemented | SW-node convex-hull area (`rules/switching_loops.py:115-120`), which measures the wrong quantity (not the hot loop), plus GND reference coverage. |
| DFM/DFA | Partially implemented | Delegated to KiCad DRC (`kicad/cli_wrapper.py:214-221`) and to the LLM prompt (acid traps, silkscreen; `vision/prompts.py:21-33`). No deterministic DFM rule of its own. |
| Component datasheet checks | Not implemented | No footprint value, MPN or datasheet lookup anywhere. Parts are classified only by refdes regex (`kicad/pcb_model.py:24-29`). |
| IPC compliance | Not implemented | No IPC calculation or citation. IPC-2221 is an unchecked roadmap item (README.md:338). |
| Automated scoring | Fully implemented | `health_score = 100·exp(−(C/3+W/10+S/40))` (`core/models.py:139-153`) plus `fail_on` gating. Works, but the constants are arbitrary. |
| Evidence and citations | Partially implemented | Every finding carries measured value and threshold in `raw_data`, coordinates, nets and components (for example `rules/trace_width.py:176-185`). There are **no** literature or standard citations, and the rationales are unsourced. |
| Visual AI inspection | Partially implemented | Real Gemini, OpenAI and Claude clients plus a `kicad-cli pcb render` pipeline (`vision/client.py:257-477`, `vision/renderer.py:92-123`). The model IDs are not verified, there is no accuracy validation, and the mock returns fabricated findings. |
| KiCad integration | Fully implemented | Own `.kicad_pcb` parser including the KiCad 10 inline-net format (`kicad/pcb_model.py:432-493`), `kicad-cli` DRC/ERC/parity/render, net classes from `.kicad_pro`, and a live KiCad 10 IPC snapshot (`kicad/live.py:102-129`). Runtime is Not verified. |

## 10. What to reuse, adapt or build from scratch

**Reuse (copy with MIT attribution, after re-testing on our KiCad 10 boards):**
- `kicad/sexpr_parser.py`: a small, dependency-free S-expression tokenizer. Minor issue: the unescape order at `:51`.
- `kicad/pcb_model.py`: `_NetTable` (KiCad ≤9 numbered nets and KiCad 10 inline nets), `arc_length`, pad rotation transform, multi-layer zone and `filled_polygon` grouping, layer-stack order and `adjacent_copper_layers`, `is_supply_net` and the `_PIN_POWER_RE`/`_PIN_GROUND_RE` regexes, and refdes classifiers. This is the most valuable code in the repo.
- `kicad/net_classes.py`: `.kicad_pro` net-class and pattern resolution with a KiCad 5 legacy fallback.
- `kicad/cli_wrapper.py` (`run_drc`/`run_erc` with timeout, exit-code 5 handling, `--schematic-parity`) and `kicad/report_parser.py` (DRC/ERC JSON parsing into findings, parity grouping).
- `rules/return_paths.py` geometry helpers: `_to_polygon` (`make_valid(method="structure")` for keyhole fills) and `_covered_length` (`clip_by_rect`), plus `shapely.prepare`.
- `kicad/live.py`: KiCad 10 IPC snapshot of the open board, if we want live audits.
- Design ideas worth keeping: a failed or skipped check becomes an explicit finding, never a silent pass (`rules/registry.py:92-125`, `core/layers.py`); every finding records measured value and threshold in `raw_data`.

**Adapt (keep the structure, replace the engineering):**
- `rules/decoupling.py`: keep the IC, pin and capacitor discovery. Replace the distance metric with a routed path and via-based loop estimate. Add capacitor value and package awareness (needs footprint `Value`, which is not parsed today), one-capacitor-per-pin assignment and GND-side checks. Cite the threshold source.
- `rules/trace_width.py`: keep the net-class-versus-actual comparison. Replace the 0.30 mm floor with an IPC-2152 current, copper-weight and ΔT calculation. That requires stackup and copper-thickness parsing, which does not exist yet.
- `rules/differential_pairs.py`: keep the pair-name matching. Use real via span from stackup, exclude stubs, and add gap and width checks against the net class and impedance.
- `rules/return_paths.py`: accept power planes as references, check width-aware coverage, and add checks for via layer transitions and stitching vias.
- `core/models.py` Finding schema: add a mandatory `evidence`/`source` field (standard clause, app note, datasheet page).

**Build from scratch:**
- Switching-loop analysis (`rules/switching_loops.py` measures the wrong loop). It needs hot-loop identification across Cin, FETs and GND.
- Thermal, IPC-2152/2221 calculators, impedance, datasheet/MPN checks, placement and partition rules, and a citations database.
- Scoring with a justified basis, replacing `models.py:139-153`.
- Any vision layer we keep should be evaluated against labelled boards. Do not reuse the mock or the hard-coded model aliases.
