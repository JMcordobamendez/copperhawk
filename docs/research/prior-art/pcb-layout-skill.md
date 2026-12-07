# Audit: studio-edul/pcb-layout-skill

- Repo: https://github.com/studio-edul/pcb-layout-skill (MIT)
- Commit audited: `62921624db3dffdb0afa097f6b270f68acde3c4d` (2026-10-17, skill version 1.2.0), shallow clone
- Method: read every file (code, SKILL.md, references, tests, evals, CI, manifests). None of the repo's code was run.
  The formulas were checked with my own independent scripts (python3 -I). Those scripts are outside the repo.
- Paths below are relative to the repo root. `S/` = `skills/pcb-layout-design/scripts/`, `R/` = `skills/pcb-layout-design/references/`.

## TL;DR

This is a well-written skill: a SKILL.md procedure plus 7 small deterministic tools. The tools are real and tested, but
only on synthetic data. Three code pieces matter to us:
1. a Gerber RS-274X + Excellon rasteriser that rebuilds connectivity and compares it with an IPC-D-356 netlist
   (shorts / opens / missing drills);
2. a 2D quasi-static field solver for microstrip and edge-coupled pairs, with solder mask;
3. a courtyard-box placement checker driven by JSON near/apart rules.

Most of the "review" content is prose, not code: post-route audit, return paths, EMC, thermal, block rules B1-B24 and
IPC-2221B clearance. Nothing reads tracks, vias, zones or nets from a `.kicad_pcb`. There is no pcbnew API, no
kicad-cli, no MCP server, no scoring and no vision code. The stripline calculator is wrong (see section 4).

## 1. Structure overview

| path | what | lines |
|---|---|---|
| `skills/pcb-layout-design/SKILL.md` | agent procedure: operating rules, gates, numeric placement rules, block rules B1-B24, routing/EMC summary, 9-step verification, output formats | 246 |
| `R/*.md` (8 files) | late_changes, review_release, routing_review, emc_protection, power_thermal, easyeda_pro_api, jlcpcb_ordering, kicad_notes | ~900 total |
| `S/pcbcalc.py` | calculators (trace width, via current, microstrip/diff field solver, stripline, LDO, buck L, RC, divider, battery, power budget) | 925 |
| `S/gerber_check.py` | Gerber/Excellon/IPC-D-356 parser + raster: `layers`, `render`, `netcheck`, `diff` | 785 |
| `S/audit_release.py` | release folder/zip: required layers, Gerber/Excellon header sanity, BOM/CPL consistency | 667 |
| `S/placement_check.py` | placement JSON -> ERROR/WARN + PNG | 241 |
| `S/baseline_diff.py` | locked-part / outline / keep-out diff between two placement JSONs | 230 |
| `S/placement_from_kicad.py` | `.kicad_pcb` -> placement JSON (footprints + courtyards + Edge.Cuts bbox) | 196 |
| `S/placement_from_easyeda.js` | same, run inside EasyEDA Pro | 94 |
| `tests/test_tools.py`, `tests/fixtures.py` | unittest; synthetic 20x20 mm 2-layer board generator | 569 |
| `evals/evals.json` | 12 prompt + assertion evals (no runner in repo) | - |
| `examples/` | sample placement JSON/PNG, synthetic Gerbers | - |
| `.claude-plugin/`, `.github/workflows/ci.yml` | plugin manifest; CI = unittest on 3 OS x Py 3.9/3.12, skills-ref validate, JSON parse | - |

- Language: Python 3.9+ (stdlib; numpy/scipy/Pillow/matplotlib optional), plus one JS file for EasyEDA.
- Real code: about 3.1 k lines of scripts and 0.57 k lines of tests. Docs: about 2.1 k lines (SKILL + references + READMEs + changelog).
- `examples/` and `evals/files/` hold duplicate copies of the same synthetic board.

## 2. Analysis engines

**Deterministic (code):**

| engine | input | output |
|---|---|---|
| placement_check | hand- or importer-written JSON: board rect, zones, keep-outs, parts as axis-aligned courtyard boxes, near/apart pairs | text lines `ERROR/WARN/INFO/SUMMARY`, exit 1 on error, optional matplotlib PNG |
| placement_from_kicad | `.kicad_pcb` S-expression (generic tokenizer, `S/placement_from_kicad.py:20-34`) | placement JSON skeleton (zones/keep-outs/near/apart left empty) |
| baseline_diff | two placement JSONs | ERROR/INFO lines, exit 0/1/2 |
| pcbcalc | CLI numeric args / power CSV | text or `--json` dict, including `warnings` |
| gerber_check | dir/zip of RS-274X + Excellon, IPC-D-356 file | text lines; PNG previews (`render`) |
| audit_release | dir/zip with Gerbers, drills, BOM/CPL CSV | text or JSON issue list, exit code |

**LLM-dependent (prose only):**
- Translating block rules B1-B24 into near/apart JSON entries (`SKILL.md:147-175`).
- Zones and keep-outs.
- The whole post-route audit (`R/routing_review.md:12-25`, a table of "how" for a human/agent).
- The return-path, EMC and thermal reasoning.
- The "visual pass": `SKILL.md:214` asks the agent to open the PNG and describe it.
- Severity grading and finding format (`SKILL.md:235-246`).

`R/routing_review.md:111-115` admits that the post-route checks need "a short script per check" that the user must
write. It also names `viapack.py`, `fillmap.py` and `necks.py` "in the project route tools" (`R/routing_review.md:54,62`).
Those files are not in the repo.

No vision model or API call exists anywhere in the code. `SECURITY.md` says there are no network requests, and the code agrees.

## 3. Rules implemented in code

### `S/placement_check.py`
All distances are edge-to-edge between axis-aligned courtyard bounding boxes. They are not pad-to-pin distances and
not net-aware.

| rule | file:line | check | threshold / source |
|---|---|---|---|
| OVERLAP | :93-98 | courtyard boxes of same-side parts intersect | > 1e-9 mm |
| SPACING | :99-104, table :28-33 | class-pair gap (passive/power/ic/module/connector) | hard-coded 0.3-1.0 mm. Comment says "Lower bounds (JLC) are in the skill text, these are targets". No external citation. Pairs listed in `near` skip this rule (:99) |
| OUTSIDE | :108-109 | box leaves the board rect | board rect only (non-rectangular outlines are not supported) |
| EDGE | :110-113 | non-exempt part closer than `edge_clearance` | user JSON (importer default 0.5 mm, `S/placement_from_kicad.py:178`). SKILL.md:142 gives 0.4/0.5/0.8/2.5 mm as heuristics |
| EDGE (connector/module band) | :114-118 | side neither at the edge (<= 0.25 mm) nor outside the band | `AT_EDGE = 0.25` hard-coded (:35) |
| ZONE | :119-123 | part outside its zone box | user JSON |
| GRID (warn) | :124-126 | centre not on grid | default 0.25 mm, user JSON |
| ROT (warn) | :127-128 | rotation not a multiple of 90 deg | hard-coded |
| TALL (warn) | :129-132 | part > 5 mm within 1 mm of parts <= 2 mm (reflow shadow) | hard-coded 5 / 2 / 1 mm. Note: the `height` field is never filled by either importer |
| KEEPOUT | :134-144 | box intersects rect/circle keep-out (with `allow` list and side) | user JSON |
| FAR / CLOSE | :146-155 | near `max` / apart `min` per pair | user/LLM JSON. B-rule numbers come from SKILL.md:152-175 |
| occupancy (info) | :157, :162-180, :223-231 | courtyard area / usable area per side, verdict | bands 40/60/75 % hard-coded (:229) = SKILL.md:92-97 table, heuristic, no source |

### `S/placement_from_kicad.py`
- Courtyard fallback = pad extent + 0.15 mm (extent <= 1.6 mm) or + 0.25 mm (:114-131). Cited as IPC-7351B level N in SKILL.md:83 and in `S/placement_from_easyeda.js:13`.
- Class is guessed from the refdes prefix plus area thresholds of 150 / 9 / 25 mm2 (:72-83), heuristic.

### `S/baseline_diff.py`
- MOVED / ROTATED / SIDE / SIZE / REMOVED for watched parts (:143-161).
- OUTLINE and KEEPOUT changes (:165-190).
- Tolerances: 0.01 mm and 0.5 deg defaults (:199-200).

### `S/gerber_check.py`
- `netcheck` (:635-702):
  - NO_COPPER: IPC pad has no copper pixel at or near it.
  - SHORT: one copper island holds 2 or more IPC nets.
  - OPEN: one net is spread over 2 or more islands.
  - NO_DRILL: a 317 through pad has no plated hit within `max(size/2, 0.15)+0.05` mm (:685).
  - Optional `--min-gap` clearance estimate by distance transform (:705-718).
  - Raster default is 50 px/mm (:39).
- `render` (:552-596):
  - Silk on mask openings area. This is info only, never an error.
  - Silk outside the outline (WARN).
  - Copper to edge (WARN below `--edge`, default 0.2 mm, :771). That conflicts with the 0.4 mm stated in SKILL.md:142 and in `R/review_release.md:46`.
- `diff` (:736-763): per-layer object multiset compare, rounded to 1e-4 mm, so aperture renumbering is ignored. Also compares drill hits.

### `S/audit_release.py`
- Required groups: top/bottom copper, top/bottom mask, outline, drill (:567-570).
- Inner copper count must reach `--layers`-2 (:572-581).
- Gerber has `%FS`, `M02` and apertures (:482-505). Drill has `M48`, METRIC/INCH (:508-518).
- BOM needs designator / part-number columns, quantity = designator count, duplicates (:318-419).
- CPL needs designator/X/Y/layer/rotation columns (:422-479).
- BOM vs CPL designator sets (:594-608).
- No thresholds. Everything is structural.

### `S/pcbcalc.py`
- Pass/fail fields only: `drop_limit_pass` (:343), `thermal_pass` (:580), `dropout_pass` (:562).

### Not in code (prose only)
- B1-B24 numeric rules.
- IPC-2221B Table 6-1 clearances (`R/emc_protection.md:45-68`).
- 3W rule, SPI/I2C spacing, the via-near-pad rule, the USB-C fan-out template.
- Every post-route audit row.
- Silkscreen >= 0.8 mm, annular ring >= 0.15 mm, and the other DFM items (`R/review_release.md:39-59`).

## 4. Physical / electrical calculations (all in `S/pcbcalc.py`)

| calc | formula | file:line | my check |
|---|---|---|---|
| Trace width | IPC-2221: I = k·dT^0.44·A^0.725, k = 0.048 ext / 0.024 int, A in mil², 1 oz = 34.798 µm | :61-78 | Correct. 5 A / 1 oz ext / 10 °C -> 2.782 mm (matches SKILL). It is the old IPC-2221 chart fit. The code warns that IPC-2152 is preferred (:348) but does not implement IPC-2152 |
| Trace R / drop | ρ_Cu(T) = 1.724e-8·(1+0.00393·(T-20)) | :57-58, :81-94 | Correct. Uses ambient + rise as the conductor temperature |
| Via current | barrel area = π·d·t (mil²), I = 0.024·dT^0.44·A^0.725·derating (0.7 default) | :354-395 | Reproduced: 0.3 mm/25 µm -> 0.628 A, 20 µm -> 0.534 A, 20 °C -> 0.725 A. π·d·t under-states the annulus π·t·(d+t) by about 8 % (conservative). Applying the internal-trace IPC-2221 curve to a via barrel is a common heuristic, not a standard. Derating 0.7 has no source. Docs are inconsistent: SKILL.md:156 says "0.3 mm via ~ 0.53 A at 10 C", but that value needs `--plating-um 20` and the CLI default is 25 µm (0.63 A). `R/power_thermal.md:40` gets this right |
| Microstrip closed form | Hammerstad-Jensen Z_air(u) with the simplified ε_eff (Schneider form) and the HJ thickness correction | :97-119 | Checked against full HJ: within 0.05 % at w/h 0.4/0.2104, 2.8/1.5, 0.15/0.1. Correct operator precedence in the thickness term. Ignores mask (it says so) |
| Diff microstrip closed form | Zdiff = 2·Z0·(1-0.48·e^(-0.96·s/h)) (IPC-2141) | :250-271 | Formula as published. Rough outside 0.1 <= s/h <= 1. The intended warning at :260-262 is an empty `pass`, but a warning is added later (:537-538) |
| Microstrip / pair field solver | 2D finite-volume Laplace on a graded grid, conductors as Dirichlet nodes, C with and without dielectric -> Z = η0/√(C·C_air)... per mode; odd/even modes for pairs; mask 0.6× thinner over copper | :122-224 | Method is sound (standard quasi-static C/C0). Limits it states itself: rectangular traces (no etch trapezoid), no dispersion or roughness (:128). Grid capped at 200 k nodes, otherwise falls back to closed form (:174-175, :447-463). Tests check 50.2 Ω vs HJ and that mask lowers Z. No comparison against a commercial solver is shipped: Not verified beyond that |
| **Stripline** | u<0.35: 60/√εr·ln(4h/(0.67πw)); else 120π/(√εr·(u+1.393+0.667·ln(u+1.444))) | :236-247 | **Incorrect.** The wide branch is the Hammerstad *microstrip* wide-strip formula, not a stripline formula. Result is discontinuous at w/h = 0.35: for εr 4.3, h 0.5 mm, w 0.17 -> 49.8 Ω, then w 0.175 -> 85.2 Ω (Z rises with width). Against the exact Cohn K(k)/K(k') solution it is 10-70 % off for any reading of `--height-mm` (h = plane spacing or h = half-spacing). The narrow branch also omits IPC-2141's 0.8·w + t. Because Z is non-monotonic, the width solve (`solve_positive`, :274-301) can return a wrong width. No test covers stripline |
| LDO | P = (Vin-Vout)·I, Tj = Ta + P·θJA | :551-586 | Correct but basic. Ignores Iq·Vin |
| Buck inductor | L = Vout(Vin-Vout)/(Vin·fsw·ΔI), Ipk = I+ΔI/2, Irms = √(I²+ΔI²/12) | :616-648 | Correct (ideal CCM) |
| RC, divider, battery life | textbook | :589-709 | Correct |
| Power budget | P = V·I·duty | :721-774 | Bug: a column named `current_a` is accepted (:732) but treated as mA. Duty value 1 is read as 100 % (:744-745) |

Thermal tables are documentation only, with no source beyond claude-pcb-designer:
- θJA per package: `R/power_thermal.md:16-27`.
- Copper area vs θ: `R/power_thermal.md:29-35`.

## 5. Bibliographic sources actually cited

- **In code:**
  - IPC-2221 (`S/pcbcalc.py:62,321,377`).
  - IPC-2152 (warning text only, :348,393).
  - Hammerstad-Jensen (:11,103,493).
  - IPC-2141 (:542).
  - IPC-D-356 (gerber_check).
  - IPC-7351B (`S/placement_from_easyeda.js:13`).
- **In docs:**
  - IPC-2221B Table 6-1 (`SKILL.md:185`, `R/emc_protection.md:45`), "as reproduced by Altair's Pollex documentation". I spot-checked the reproduced table against my knowledge of the standard and it matches, including the noted 0.25/0.13 ambiguity. Not verified against the standard text.
  - IPC-7351B (`SKILL.md:83`).
  - IPC-2141 (`R/power_thermal.md:45`).
  - JEDEC 4-layer (generic, `R/power_thermal.md:6`).
  - TI SLVA773, bq2408x / BQ24753A layout, LMC660, TPA3113D2, SNLA387 (`SKILL.md:167-174`, `R/emc_protection.md:28`).
  - ADI high-speed layout guide and SSM-series guide (no doc number).
  - TE coil-suppression note (no doc number).
  - Espressif ESP32 HW design guidelines; ESP32 Series Datasheet v5.3; ESP32-WROOM-32E datasheet v2.1 (`R/late_changes.md:61`).
  - NXP UM10204 (I2C pull-ups, `SKILL.md:175`).
  - Johnson & Graham crosstalk estimate (`R/emc_protection.md:34-37`; the 20x claim checks out numerically).
  - IEC 61000-4-2, ISO 10605, IEC 62368-1, IEC 60335-1, IEC 61010-1, IEC 60601 (scope mentions only).
- **How the citations are given:** no URLs, page or section numbers, except the IPC table number. Many numbers are
  labelled "heuristic" or "from the example board", which is honest. The remaining numbers have no source:
  SPACING table, occupancy bands, edge 0.4/0.8 mm, 15 mm crystal-to-SW, 2 mm return via, θJA tables, derating 0.7.
- **Provenance:** the calculator and audit scripts are adapted from SPREsxm/claude-pcb-designer (MIT) (`THIRD_PARTY_NOTICES.md`).

## 6. Integrations and KiCad compatibility

- **Agent:** Agent Skills `SKILL.md` format plus Claude Code plugin/marketplace manifests (`.claude-plugin/`). CI validates the skill with `skills-ref validate`.
- **MCP:** none. The README points to third-party KiCad MCP servers and the EasyEDA API skill.
- **CLI:** each script is a standalone argparse CLI with `--help`. Some have `--json`: `pcbcalc`, `audit_release`. `gerber_check` and `placement_check` have text only.
- **KiCad:**
  - Read-only text parse of `.kicad_pcb`: footprints/`module`, `property "Reference"` / `fp_text reference`, `*.CrtYd` graphics, top-level `gr_*` on Edge.Cuts. Docstring claims "KiCad 6-9 syntax" (`S/placement_from_kicad.py:2`); the test fixture uses `(version 20240108)` (KiCad 8).
  - It ignores tracks, vias, zones, nets, pads' nets, footprint-embedded Edge.Cuts and non-rectangular outlines (bbox only).
  - No pcbnew Python API. No kicad-cli invocation: the user exports Gerbers/drill/IPC-D-356 by hand (`R/kicad_notes.md:24-38`). No write-back (`R/kicad_notes.md:10-13`). Menu names are given for KiCad 7-9 (`R/kicad_notes.md:3`).
  - KiCad 10: **Not verified.** Nothing in the repo targets or tests it. The tokenizer is generic and only touches long-stable keys, so it will probably parse. gerber_check relies on X2 `%TF.FileFunction%` or `F_Cu`/`In1_Cu`-style names, which should also carry over. Neither was tested here.
- **EasyEDA Pro:** `S/placement_from_easyeda.js` uses `eda.pcb_Primitive*` APIs inside the client. Not verified.

## 7. Incomplete, experimental, stubbed or simulated

- **Post-route audit:** entirely prose. The helper tools it mentions (`viapack.py`, `fillmap.py`, `necks.py`) are absent.
- **No routed-board extraction from any EDA file.**
- **Write-back to KiCad/EasyEDA is manual.** The changelog calls it a known gap.
- **Tests and evals:**
  - All tests use synthetic data: a 20x20 mm 2-layer board generator (`tests/fixtures.py`) plus small JSONs.
  - The README claims the netcheck caught injected faults on a real 570-pad 4-layer board. That board is not in the repo, so the claim is Not verified.
  - `evals/evals.json` holds 12 prompt + assertion cases with no runner. CI only checks that the JSON parses.
- **Gerber parser limits:**
  - Stated by the author: no `%IPNEG%` or `%SR%`; blind/buried vias treated as through; aperture holes ignored; thermal primitive 7 drawn as a full ring (`S/gerber_check.py:316-319`); `LM/LR/LS` transforms ignored (:182-183); raster 0.02 mm, so "proves connectivity, not clearance".
  - Found by me: the deprecated trailing-zero-omission format (`%FST...`) pads on the wrong side (`S/gerber_check.py:141-142`, rjust instead of ljust), which gives wrong coordinates.
  - Found by me: aperture-macro arithmetic is passed to `eval` with a character whitelist that still allows `**` (:267-271; `x` is also mapped to `*`). A hostile Gerber like `9**9**9` can hang the tool. This matters if we ingest untrusted files.
  - Found by me: the IPC-D-356 parser takes the net name from fixed columns 3-17 (14 chars, :410) and ignores long-name alias records. Long net names that share a 14-char prefix would merge and hide shorts. Not verified against a real KiCad export.
- **Other bugs:**
  - `audit_release.classify` token matching (`"b_"`, `"f_"`) can misread names. Example: `mypcb_B_Mask.gbr` contains `b_` and `pcb_`, so it is classified top_mask first (:131-136). Inner layers above 4 by extension (`.g5`) are not mapped.
  - The stripline bug and the power-budget unit bug (section 4).
  - The `TALL` rule never fires from importer output, because no `height` field is produced.

## 8. License and reuse restrictions

- MIT, Copyright (c) 2026 studio-edul (`LICENSE`, `skills/pcb-layout-design/LICENSE.txt`).
- `pcbcalc.py`, `audit_release.py`, `review_release.md`, `emc_protection.md` and the θJA table are adapted from
  claude-pcb-designer, MIT, Copyright (c) 2026 RocketBlackBox. Reuse must keep **both** copyright notices
  (`THIRD_PARTY_NOTICES.md`).
- The IPC-2221B table is reproduced from a secondary source (Altair Pollex docs). Reproducing IPC tables verbatim in our
  docs may raise copyright questions with IPC. Better to cite the clause and store only the numbers we need, with attribution.
- No other restrictions found. No vendored third-party code beyond the above.

## 9. Capability matrix

| capability | status | justification |
|---|---|---|
| Placement analysis | Partially implemented | Deterministic courtyard-box checker exists and is tested (`S/placement_check.py:78-159`). It is net-unaware and axis-aligned only. Near/apart rules (B1-B24) must be written into JSON by the LLM (`SKILL.md:147-175`); nothing derives them from the netlist |
| Power integrity | Partially implemented | Trace width, IR drop and via current calculators (`S/pcbcalc.py:304-395`) work on numbers the user types in. No extraction of power paths from the board, no PDN/plane analysis (the plane neck tools in `R/routing_review.md:62` are absent) |
| Ground return paths | Not implemented | Prose only (`R/emc_protection.md:5-16`, `SKILL.md:198-200`). No code reads planes, vias or layer changes |
| Signal integrity | Partially implemented | Microstrip/diff field solver and closed forms (`S/pcbcalc.py:122-224`). Stripline is wrong (:236-247). No board-level checks (length matching, stubs, via count) in code |
| Thermal analysis | Partially implemented | Only the LDO Tj = Ta + P·θJA calculator (`S/pcbcalc.py:551-586`). Copper/θJA tables are unsourced prose (`R/power_thermal.md:16-35`) |
| EMC/EMI | Not implemented | Guidelines prose only (`R/emc_protection.md`). The only code hook is a generic `apart` distance the user must author (`S/placement_check.py:151-155`) |
| DFM/DFA | Partially implemented | Gerber netcheck/render/diff (`S/gerber_check.py:552-763`), release structure + BOM/CPL (`S/audit_release.py:521-615`), placement spacing/edge/grid. No annular ring, min track/space, mask sliver, silk height or paste checks in code (`R/review_release.md:39-59` is a checklist) |
| Component datasheet checks | Not implemented | `SKILL.md:46-47` tells the agent to use datasheets. No datasheet parsing, part database or pinout check in code |
| IPC compliance | Partially implemented | IPC-2221 current formulas (`S/pcbcalc.py:61-78`), IPC-7351B courtyard margins (`S/placement_from_kicad.py:114-131`), IPC-D-356 parsing (`S/gerber_check.py:399-422`). IPC-2221B Table 6-1 clearance is documented (`R/emc_protection.md:45-62`) but never checked |
| Automated scoring | Not implemented | No score anywhere. Only ERROR/WARN counts (`S/placement_check.py:232`) and LLM severity labels (`SKILL.md:239`) |
| Evidence and citations | Partially implemented | Finding format with an evidence ladder is specified for the LLM (`SKILL.md:238-245`). Rule IDs and sources are in the docs (`SKILL.md:150-175`). Tool output carries no citations; only the user-supplied `why` text (`S/placement_check.py:150`) and calculator `warnings` |
| Visual AI inspection | Not implemented | No vision code. Deterministic PNG renders exist (`S/gerber_check.py:552-596`, `S/placement_check.py:183-210`). The "look at it" step is a prompt instruction (`SKILL.md:214`, `R/routing_review.md:117-129`) |
| KiCad integration | Partially implemented | Read-only footprint/courtyard importer (`S/placement_from_kicad.py:92-170`) and consumption of KiCad Gerber/drill/IPC-D-356 exports. No pcbnew API, kicad-cli, MCP or write-back. KiCad 10 Not verified |

## 10. Reuse, adapt or build from scratch

**Reuse, with the bugs fixed (MIT, keep notices):**
- `S/gerber_check.py`: the most valuable piece. It is a fab-file-level independent connectivity check against IPC-D-356, plus a render and a release diff, tool-agnostic. Before we rely on it:
  - Replace `_eval` with a safe arithmetic parser (no `**`).
  - Fix the `%FST` zero padding.
  - Handle IPC-D-356 long-name records.
  - Raise the default edge threshold or make it come from our rule file.
  - Validate on real KiCad 9/10 exports, multi-layer.
- `S/pcbcalc.py` `field_microstrip` (:122-224) and `solve_width` (:398-424): a compact numpy/scipy 2D solver. Benchmark it against a reference solver (e.g. Saturn/Polar or openEMS) before citing its numbers.
- `S/pcbcalc.py` IPC-2221 trace/via/resistance, buck, LDO, divider: fine as planning calculators with proper source labels. Fix `power-budget` units.
- `S/baseline_diff.py`: small, well-validated, generic. Useful as a "nothing else changed" guard.

**Adapt:**
- `S/placement_check.py`: keep the JSON schema idea and the ERROR/WARN/SUMMARY output. Change the distances to pad-to-pad or pin-to-pad using real pad geometry and nets, and generate near/apart pairs from the netlist plus a cited rule table instead of LLM-authored JSON.
- `S/placement_from_kicad.py`: the S-expression tokenizer and courtyard extraction are a reasonable stdlib fallback. For our skill, prefer the pcbnew API or kicad-cli-exported data, which give KiCad 10 tracks, vias, zones and nets.
- `S/audit_release.py`: BOM/CPL consistency logic is reusable. Replace the filename-token layer classification with X2 attributes (as `gerber_check.role_of` does).
- `SKILL.md` §8 output format: the finding template (Evidence measured vs required / rule ID / source / Confidence), the evidence ladder and the rule precedence are a good base for an evidence-based review format.
- `R/emc_protection.md` IPC-2221B Table 6-1: use it as a cross-check list only. Re-derive it from the standard.

**Build from scratch:**
- Everything that analyses a routed board: return paths/plane splits, power-path extraction and rating, via-near-pad, copper under connector shells, track angles, length matching, noisy-net proximity, thermal via counts, plane necks.
- Stripline / asymmetric stripline impedance (the current one is wrong).
- Clearance-by-voltage enforcement in code.
- Scoring.
- A machine-readable rule table with per-rule citations.
- Datasheet-driven checks.
- Any vision step.
- A KiCad 10 integration layer (pcbnew API / kicad-cli / MCP).
