# Audit: shaunchokshi/kicad-happy

- Repo: https://github.com/shaunchokshi/kicad-happy (shallow clone, HEAD `a6732bf`, 2026-08-24)
- Audit date: 2026-12-06. Method: full tree listing, SKILL.md/agent manifests, configs, and source read statically. No repo scripts, installers or tests were executed. Every file:line below refers to this clone.
- Important context: this repo is a **detached fork** of `aklofas/kicad-happy` v2.0.0 (upstream commit `fc94a3d`), adapted for a "BLPL" Markdown-to-KiCad pipeline (`ATTRIBUTION.md`). The fork's own changes are small: distributor parametric data in the four resolver scripts, plus package-drawing fields in the datasheet schema/prompts. Almost all analysis code is upstream work by Andrew Klofas.

---

## 1. Structure overview

| Area | Path | Notes |
|---|---|---|
| Core KiCad analyzers | `skills/kicad/scripts/` | `analyze_schematic.py` (9,693 lines), `analyze_pcb.py` (6,767), `analyze_gerbers.py` (1,670), `analyze_thermal.py` (1,184), `cross_analysis.py` (1,083), `fab_release_gate.py` (604), `pcb_connectivity.py`, `sexp_parser.py`, `finding_schema.py`, detector modules (`signal_detectors.py` 4,511, `domain_detectors.py` 6,159, `validation_detectors.py`, `lookup_detectors.py`) |
| EMC | `skills/emc/scripts/` | `emc_rules.py` (4,301), `emc_formulas.py` (1,392), `analyze_emc.py` (orchestrator, scoring), `emc_spice.py` |
| SPICE | `skills/spice/scripts/` | Testbench templates, ngspice/LTspice/Xyce runners, parasitic extraction, Monte Carlo |
| Datasheets | `skills/datasheets/` | LLM extraction prompts (`prompts/*.md`), JSON schemas, cache, deterministic completeness scoring, consumer API |
| Deep review gate | `skills/kicad/review/` | Evidence gate for LLM-written findings (`deep_review_gate.py`) + schemas |
| Distributors / fab | `skills/{digikey,mouser,lcsc,element14,bom,jlcpcb,pcbway}` | Part search, datasheet download, BOM export. Out of scope for layout review. |
| Agent glue | `skills/*/SKILL.md`, `.claude-plugin/`, `.codex-plugin/`, `.agents/`, `.cursor/rules/kicad-happy.mdc`, `.opencode/opencode.json`, `GEMINI.md`, `llms.txt` | Instruction files and manifests only |
| CI / Action | `.github/workflows/ci.yml`, `action.yml`, `action/entrypoint.sh`, `action/format-report.py` | GitHub Action that runs analyzers and posts a PR comment |
| Docs | Root `*.md`, `skills/*/references/*.md`, `methodology_*.md` | Many long methodology and reference docs |

- Language: Python 3.10+ (CI tests 3.10 and 3.12), stdlib only. Optional external tools: `pdftotext` and ngspice/LTspice/Xyce.
- Size: 98 `.py` files, ~3.2 MB, ~80,000 lines. 78 `.md` files, ~1.3 MB, ~24,000 lines. 33 `.json` files, ~0.24 MB. Real code clearly dominates, but a large share of the "intelligence" lives in Markdown instructions for the agent (`skills/kicad/SKILL.md` alone is 78 KB).
- Tests: none in this repo apart from `skills/test_normalize_attributes.py` and `skills/datasheets/scripts/_smoke_v14_roundtrip.py`. CI (`.github/workflows/ci.yml`) runs `py_compile`, `--help` smoke calls, and a smoke/contract suite from an **external** harness (`aklofas/kicad-happy-testharness` @ `ec2ca8bf6e8`). `VALIDATION.md` claims a 5,857-project corpus and 2.36 M regression assertions, but all of that lives outside this repo (Not verified). The crash-free rates it reports say nothing about whether the findings are correct.

## 2. Analysis engines

### Deterministic (pure Python over design files)
- **Parser:** `sexp_parser.py` is a hand-written recursive-descent S-expression tokenizer/parser that handles KiCad brace escapes. Caveat: it treats `#` as a line comment (`sexp_parser.py:~52`), which is not KiCad syntax but is harmless for quoted atoms.
- **PCB extraction** (`analyze_pcb.py`): layers, stackup and setup (`extract_setup` :433), footprints with absolute pad coordinates (2D rotation, EQ-060 :597) and courtyard AABB (:775/:859), tracks/arcs (:869), vias (:943), zones with filled polygons (:1003, `ZoneFills` spatial index :111), board outline (:1225), silkscreen, net classes, and `.kicad_pro`/`.kicad_dru` rules (via `kicad_utils`).
- **Geometry primitives:** shoelace area (:57), ray-cast point-in-polygon (:77), point-to-segment distance (:195), 3-point arc length (:375), routing graph + Dijkstra for routed pad-to-pad distance (:1515/:1581/:1640), union-find copper connectivity with zone-fill probing (`pcb_connectivity.py:148`, `--full` only), and `CopperPresence` radius search (:207).
- **Rule checks:** PCB (`analyze_pcb.py`), EMC (`emc_rules.py`), cross-domain (`cross_analysis.py`), thermal (`analyze_thermal.py`), Gerber/drill (`analyze_gerbers.py`), fab gate (`fab_release_gate.py`). All are deterministic, but many are **heuristic proxies**: footprint centroids, reference-designator regexes, net-name regexes, and default stackup values.
- **Schematic analysis** (`analyze_schematic.py` + detectors): topology recognition of regulators, dividers, filters, I2C, ESD and similar. Layout checks depend on it for regulator/switch-node/current data.
- **SPICE** (optional): generated testbenches run on an external simulator. This is deterministic given the simulator.

### LLM / agent-dependent
- **Datasheet extraction:** the agent reads PDF pages using `skills/datasheets/prompts/*.md` and writes JSON. Only page selection (`datasheet_page_selector.py`, uses `pdftotext`), schema validation and *completeness* scoring (`datasheet_score.py`) are code. The score measures completeness, not correctness (`datasheet_score.py:1-12`).
- **Deep Review** (`skills/kicad/SKILL.md:670-720`): per-IC datasheet-vs-usage judgment written by the LLM into `analysis/deep_review.json`, then filtered by `deep_review_gate.py`.
- **Report writing, false-positive triage, and "verified" claims:** all are SKILL.md instructions to the agent (`SKILL.md:41-83`, `references/report-generation.md`).
- **PDF schematic reading:** "Read the PDF pages visually" (`SKILL.md:94`). This is the only vision use. **No PCB rendering or visual layout inspection exists.**
- **GitHub Action Tier 2:** optional `anthropics/claude-code-action` step (`action/examples/simple.yml:53-77`).

### Inputs
`.kicad_pcb` (KiCad 5 `module` to KiCad 10 net-by-name), `.kicad_sch`, legacy `.sch`, `.kicad_pro`, `.kicad_dru`, Gerber RS-274X + X2, Excellon, `.gbrjob`, datasheet PDFs, and PDF schematics (LLM).

### Outputs
JSON "envelopes" with a harmonized `findings[]` list. Each finding carries `rule_id`, `severity` (error/warning/info), `confidence` (deterministic/heuristic/datasheet-backed), `evidence_source`, `components/nets/pins` and `recommendation` (`finding_schema.py:223-275`), plus a `trust_summary` rollup (`finding_schema.py:330-420`). The tools also emit text reports, an EMC risk score, a thermal score, a fab gate pass/warn/fail, and Markdown PR comments (`action/format-report.py`).

## 3. Rules implemented (layout-relevant)

Thresholds are hard-coded unless a source is named. "Source" means a citation that appears in the code itself; most rules have none.

### PCB analyzer — `skills/kicad/scripts/analyze_pcb.py`
| Rule | Location | Check | Threshold / origin |
|---|---|---|---|
| RT-001 | :1387, :1434 | Net with ≥2 pads has **no** track/via/zone at all | Presence only. This is not a ratsnest/connectivity check. The real island analysis is in `pcb_connectivity.py` (`--full`). |
| PM-001 | :3450, :3485, :3498 | Courtyard overlap, same side | AABB of courtyard; >1.0 mm² = error, else warning; RF modules demoted. Hard-coded. Rotated parts inflate the AABB. |
| PM-002 | :3541, :3558, :3569 | Component near board edge | <1.0 mm flag, <0.5 mm error. Measured against the **outline bounding rectangle**, not the real outline. Hard-coded. |
| Decoupling placement (facts) | :1886, :1907 | Caps within 10 mm of each `U*/IC*` | Min pad-to-pad distance to IC power pads. The power pad is chosen by net-name regex (:1849-1860). |
| Return-path continuity (facts) | :1719 | Samples signal tracks every 2 mm, checks copper on "reference" layer within 0.5 mm | Reports if coverage <95% (:1810). Counts **any copper of any net** (zone/track/pad) as reference (`CopperPresence` :207-285). `--full` only. |
| Ground domains (facts) | :2256 | Net names containing GND/VSS/GROUND | Regex |
| CC-DET / CC-002 | :2390, ~:2500 | Power-net min width (info); signal net ≤0.15 mm with ≥5 segments (warning) | Labelled IPC-2221, but **no IPC-2221 calculation is done here** |
| TS-DET / TP-DET | :2630, :2706, :2785 | Zone stitching vias, thermal-pad facts | Facts only |
| Via facts | :2813, :2871-2875, :2989 | Annular ring <0.125/<0.100 mm counts; fanout; via current table | Comment says "IPC-2221 approximate". Hard-coded table. |
| DFM-001 / DFM-002 | :3898, :3923-3940, :3943-3960, :4031-4383 | Track width, spacing, drill, annular ring, board size vs JLCPCB tiers; IPC class annular ring, Class 3 breakout and via-in-pad fill | JLCPCB limits are cited as "JLCPCB capabilities page, verified 2025-01" (:3921). IPC values are cited as "IPC-6012 Rev E" (:3942). See §4 for concerns. |
| Design-rule compliance | :4435-4650 | Actual min widths/drills vs `.kicad_pro` minimums; per-net-class width/via size | Thresholds come from the user's own project. **`.kicad_dru` conditional rules are not evaluated** (:4593 comment). |
| TB-001 | :4652, :4774, :4790, :4811 | Tombstoning risk for 2-pad passives | Copper-connection ratio >3.0, or unequal via counts within 1 mm. Hard-coded. |
| TV-001 | :4832, :5053-5061, :5152 | Thermal-pad via adequacy (QFN/DFN/BGA) | Pad <10 mm² needs 5 min / 9 ideal vias; <25 mm² needs 9/16; else 0.5/0.8 vias per mm². Drill-weighted `(d/0.3)²` (EQ-054). "Rule of thumb", no source. Tier-1 counts vias of **any net** inside 1.5× the pad bbox. |
| CP-001/002/003 | :5195, :5312, :5367, :5431 | Foreign-net zones under pads, no opposite-layer copper, touch-pad GND clearance | Hard-coded |
| Switching loop area (facts) | :5457 | Triangle area of regulator, inductor and cap **centroids** | Geometric proxy |
| FD-001 | :5564, :5547-5559, :5611 | Fiducials present (≥3) | Severity scaled by finest pad ≤0.3/≤0.5 mm. `standard_ref: IPC-7351` (:5622). The repo's own doc lists IPC-7351B as UNVERIFIED. |
| TE-001 | :5628, :5654, :5667 | Test-point coverage | ≥95% ok, ≥50% warn. Hard-coded. |
| OR-001 | :5684, :5717, :5728 | Orientation consistency per footprint type | <10% deviation ignored |
| SK-001 | :5745, :5793 | Silkscreen text over pads | Bbox overlap |
| VP-001 | :5810, :5858 | Via-in-pad on non-thermal pads | Geometric |
| BV-001 | :5876, :5933 | Via too close to Edge.Cuts | Point-to-segment distance against real edges |
| KO-001 | :5950, :6004, :6039 | Footprint/via inside keepout zone | Bbox vs keepout bbox |

### EMC — `skills/emc/scripts/emc_rules.py` (consumes the PCB/schematic JSON)
| Rule | Location | Check | Threshold / origin |
|---|---|---|---|
| GP-001 | :332, :362-369 | Reference-plane coverage per signal net | <50% CRITICAL, <80% HIGH (CRITICAL if high-speed), <95% MEDIUM/HIGH. Hard-coded. |
| GP-002/003/004 | :397, :429, :446 | No GND zone; >3 islands; fill ratio <0.6 | Hard-coded |
| GP-005 | :463 | >1 ground domain | **Bug:** reads `d.get('net_name')` (:470), but the PCB analyzer emits `net` (`analyze_pcb.py:~2290`), so domain names print as "?" |
| DC-001 | :496, :511, :524 | Nearest cap to IC | >8 mm HIGH, >5 mm MEDIUM; prose says "0.3-0.8 nH/mm". Hard-coded. |
| DC-002 | :538, :559 | IC with no cap within 10 mm | Ref-des regex `^(U\|IC)\d` |
| DC-003 | :583, :634 | Cap centroid to nearest via >3 mm | Cites LearnEMC (:592). **Counts the nearest via of any net.** Uses 0.7 nH/mm. |
| IO-001 | :656, :707, :776 | Filter/ESD part within 25 mm of connector | Ref/value keyword match. Hard-coded. |
| IO-002 | :797, :834-836 | Connector GND pins | ≥max(2, ceil(sig/4)). Hard-coded. |
| SW-001 | :871, :925-929 | Switching harmonics in regulatory band | Count/order heuristics |
| CK-001/002 | :985, :1042, :1054 | Clock mostly on outer layer (>50%); clock >100 mm | Hard-coded |
| CK-003 / CK-004 | :1071, :1125 / :1147, :1200 | Clock near connector; crystal guard ring | Hard-coded |
| VS-001 | :1222, :1272 | Average via spacing √(bbox area / via count) vs 2×λ/20 | λ/20 is a rule of thumb. Highest frequency = 50 MHz default or crystal ×3. Board **bbox** area and uniform distribution are assumed. |
| SU-001/002/003 | :1303, :1345, :1385, :1418 | Adjacent signal layers; signal >0.3 mm from reference; P/G pair >0.2 mm | Hard-coded |
| EE-001 | :1438, :1472 | Cavity resonances | EQ-006 (Pozar) |
| EE-002 | :1487, :1547 | Switching emission envelope | Ott §7.3 cited (:1493) |
| SW-002 | :1570, :1632-1635, :1646 | Switch-node copper area | <25 mm² ok, >100 HIGH. Labelled "Engineering heuristic" (:1576). |
| SW-003 | :1667, :1694, :1702 | Hot loop (cap-IC-inductor centroid triangle) | 25/100 mm². Hard-coded. |
| DP-001 | :1900, :1944-1953 | Intra-pair skew vs protocol table | `DIFF_PAIR_PROTOCOLS` (`emc_formulas.py:~770`) cites USB/IEEE/HDMI/PCIe spec sections. The table values are Not verified. |
| DP-002 | :1976, :2059-2066 | Common-mode emission from skew | Margin <6 dB |
| DP-003 / DP-004 | :2086, :2127 / :2148, :2188 | Diff-pair layer changes without ref vias; >50% outer layer | Hard-coded |
| BE-001 | :2240, :2282 | Outer-layer signal segment **midpoint** within 1×h of edge | h from stackup, default 0.2 mm |
| BE-002 | :2321, :2383 | GND pour ring coverage along edge | <90% |
| BE-003 | :2403, :2440-2476 | Via stitching within 10 mm radius of connector vs λ/20 | Same λ/20 heuristic |
| XT-001 | :2499, :2574, :2606 | 3H rule on proximity pairs (`--proximity`, 0.5 mm grid) | Bogatin/Johnson cited (:2509-2510). h = first dielectric in stackup. Skipped when grid ≥3H. |
| EF-001/002 | :2640, :2702, :2704, :2723 | Input filter corner vs f_sw (ratio ≥5) | Paul Ch. 9 cited |
| ES-001/002 | :2744, :2821, :2854 | TVS >15 mm from nearest connector (centroid); GND vias within 3 mm | TI SLVA680 and IEC 61000-4-2 dI/dt 37.5 GA/s cited (:2753-2756) |
| TH-001/002 | :2906, :2969, :3028 | MLCC DC-bias derating remaining <0.5; caps within 10 mm of hot parts | ADI note cited (:2916). Derating is a lookup table. |
| SH-001 | :3056, :3137 | Shielding/aperture advisory | Ott Ch. 6 cited |
| PD-001..004 | :3163-3584 | PDN impedance vs Z_target (5% ripple, I_transient = min(2×I_out, 5 A), default 0.5 A); distributed PDN; cross-rail reflected current | Novak/Bogatin cited (:3360, :3371). ESL/ESR come from a package lookup table. |
| RP-001 | :3585, :3705-3711 | Layer transitions without GND via within max(2h, 1 mm) | Ott/Sierra cited (:3594) |
| ML-001 | :4052, :4157-4187 | Unshielded inductor <8 mm from sensitive parts | Ott Ch. 11 cited (:4161) |
| (test plan / regulatory) | :3751, :3948 | Band priorities, standards per market | Limits in `emc_formulas.py:35-60` |

### Cross-domain, thermal, Gerber, gate
- `cross_analysis.py`: CC-001 :169/220 (connector current), EG-001 :292 (ESD gaps), DA-001 :341 (decoupling adequacy), XV-001/002 :386/:423 (schematic-PCB mismatch), NR-001 :485 (critical net routing), RP-002 :529/:564 (return path), **TW-001 :583-635** (trace width vs current, using an unsourced lookup table `_IPC2152_1OZ_10C` at :96), PS-002 :638 (plane split crossing), VS-002 :745 (stitching density), DP-005 :893 (diff-pair quality).
- `analyze_thermal.py`: TS-001..005 :495-598 (Tj vs Tj_max margins), TP-001/002 :670/:698 (hot part proximity, >70 °C and 10 mm at :633/:662), TH-DET :441.
- `analyze_gerbers.py`: GR-001 :1419 (missing required layer), GR-002 :1472, GR-003 :1438/:1454 (no drill), GR-004 :1507 (paste vs copper pads <50%), GR-005 :1533 (Edge.Cuts <4 draws).
- `fab_release_gate.py`: aggregates routing, BOM, DFM, documentation, schematic/PCB consistency, Gerbers, thermal and EMC into pass/warn/fail (:50-325).

## 4. Physical / electrical calculations

| Calc | Formula | Location | Concern |
|---|---|---|---|
| Microstrip Z0 | Wheeler/Hammerstad, `w_eff` thickness correction, Z0 = 60/√εr·ln(8h/w+w/4h) or 120π/(√εr(w/h+1.393+0.667ln(w/h+1.444))) | `analyze_pcb.py:2027-2066` (EQ-023/024) | **Wrong dielectric term:** it uses εr instead of ε_eff. My independent check (εr = 4.5, h = 0.2 mm, 35 µm Cu) gives Z0 that is 12-15% low: 42.2 Ω vs 48.5 Ω at w = 0.36 mm, 58.8 Ω vs 69.2 Ω at w = 0.15 mm. The same microstrip formula is also applied to **inner (stripline) layers** (`_build_layer_heights` :2069-2108). The stackup fallbacks are h = 0.2 mm, εr = 4.5. |
| Trace inductance / mm | L = Z0/v with Z0 from Wheeler *without* εr and v = c/√3.3 | `emc_formulas.py:440-470` (EQ-033) | **~1.8× too high.** Z0_air/c is the correct L, but the code multiplies by √3.3. At w = 0.36 mm, h = 0.2 mm it gives 0.57 nH/mm vs 0.32 nH/mm. This feeds into PDN trace L (EQ-091 :963). Several rules also hard-code 0.7 nH/mm (DC-003 :~620, ES-001 :2823). |
| Via inductance | L = 0.2h(ln(4h/d)+1) nH | `emc_formulas.py:470-500` (EQ-010) | This is Johnson's approximation. It is attributed to Goldfarb & Pucel (1991), whose formula is different, and the docstring misspells the name as "Pucha". |
| Via barrel R / L, trace R, coupling C | ρL/(WT); ρH/(π(r_o²−r_i²)); (µ0H/2π)ln(2H/D); ε0εrLT/S | `spice/scripts/extract_parasitics.py:49-129` (EQ-016..019) | Parallel-plate coupling C is very crude. ρ = 1.724e-5 Ω·mm at 20 °C (`emc_formulas.py:937`), with no temperature coefficient. |
| DM loop radiation | E = K·f²·A·I/r, K = 1.316e-14 (×2 with ground plane) | `emc_formulas.py:100-160` (EQ-001/002/027) | Correct per Ott Eq. 6.4 / Paul Eq. 10.12. The loop **area input is a centroid triangle**, not the copper loop. |
| CM cable radiation | E = 1.257e-6·f·L·I_cm/r | `emc_formulas.py:165-215` (EQ-003/025/026) | Correct (Ott/Paul). I_cm and cable length are assumed inputs. |
| Trapezoidal spectrum | sinc·sinc envelope, corners 1/(πτ), 1/(πt_r) | `emc_formulas.py:220-330` (EQ-004/005/028) | Standard. Rise times are assumed. |
| Cavity resonance | f_mn = c/(2√εr)·√((m/L)²+(n/W)²) | `emc_formulas.py:330-370` (EQ-006) | Standard. It uses the whole board bbox as the cavity. |
| BW, knee | 0.35/t_r; 0.5/t_r | `emc_formulas.py:375-415` (EQ-007/008) | Standard rules of thumb |
| λ/20 stitching | λ = c/(f√εr) | `emc_formulas.py:418-438` (EQ-009) | Rule of thumb. The spacing estimate it is compared with is crude (see VS-001). |
| Interplane C | ε0εr/d | `emc_formulas.py:500-525` (EQ-011) | Correct |
| Cap SRF, RLC impedance, parallel PDN | 1/(2π√LC); √(ESR²+(ωL−1/ωC)²); Σ admittance | `emc_formulas.py:525-720` (EQ-012/013/029/030/089) | Correct math. ESL/ESR come from a package table (`MLCC_ESL`, `MLCC_ESR` :~610-635) with **no source** and no mounting/via inductance. `kicad_utils.py:1179/1207` (EQ-066/067) has separate "empirical" ESR/ESL tables. |
| Z_target | V·ripple%/I_transient | `emc_formulas.py:~640` | The EQ-041 comment at `emc_rules.py:3175` says /(0.5·I), which does not match the code. I_transient is a heuristic (2× I_out, capped at 5 A). |
| Propagation delay / skew | ε_eff ≈ (εr+1)/2; delay = √ε_eff/c | `emc_formulas.py:800-830` (EQ-032) | Crude microstrip approximation, also used for inner layers |
| CM from skew | V_cm = V_diff·Δt/(2t_r) | `emc_formulas.py:~835` | Ott Ch. 19 / Johnson cited (Not verified) |
| ESD overshoot | V = L·dI/dt, 37.5 GA/s | `emc_rules.py:2759, 2822-2824` | The dI/dt is consistent with IEC 61000-4-2 8 kV contact. L comes from centroid distance × 0.7 nH/mm. |
| Inductor near-field | H = m·sinθ/(4πr³), m = N·I·A | `emc_formulas.py:1383` (EQ-105) | Dipole approximation with I_peak = 1 A assumed |
| Junction temperature | Tj = Ta + P·Rθ_JA·k_pcb | `analyze_thermal.py:409-413` | Rθ_JA is a **regex-on-footprint-name table with no source** (:64-112). Correction factors 0.5/0.65/0.8/0.7 are arbitrary (:330-360). Switcher loss uses fixed efficiencies (:51-56). Point-source model with no copper-area spreading. The output labels table-derived Rθ as `evidence_source: "datasheet"` and `confidence: "deterministic"` (:444-445), which **misstates the provenance**. A datasheet θJA is used only when the LLM extraction cache has it (TJ-001, :1035). |
| Trace current capacity | Linear interpolation of {0.5 A: 0.25 mm, 1: 0.5, 2: 1.1, 3: 1.8, 5: 3.5, 7: 5.5, 10: 9.0} | `cross_analysis.py:96-113` | Labelled "IPC-2152 1 oz 10 °C" with **no source**. My IPC-2221 check (k = 0.048 ext / 0.024 int, ΔT = 10 °C) gives 0.30 mm external / 0.78 mm internal at 1 A. The table sits between the two. The current itself is a schematic estimate. `fix_params.type` is mislabeled `'resistor_value_change'` (:628). The IPC-2221/IPC-2152 formulas appear only in docs (`references/standards-compliance.md:116-151`, :501-545). |
| IPC class annular ring | Class 2 via 0.125 / PTH 0.175; Class 3 via 0.15 / PTH 0.25 mm | `analyze_pcb.py:3943-3960` | Cited as IPC-6012 Rev E, but these look like design-allowance numbers. The repo's own `references/standards-compliance.md:~175` quotes IPC-2221A Table 9-2 as 0.050 mm external supported. The code and the docs disagree. |
| Track spacing (DFM) | Endpoint-to-endpoint distance minus half widths, each segment against the next 50 in file order, first 2,000 segments per layer | `analyze_pcb.py:4069-4098` | **Not a real clearance check.** It misses parallel runs and pad/zone clearances. It does not replace KiCad DRC. |
| Via current | Table "I ≈ k·d·t", 25 µm plating | `analyze_pcb.py:2989-3010` | Unsourced approximation |
| I2C rise time | t_r = 0.8473·R·C | `analyze_schematic.py:4007, 6866` | Schematic-only, out of layout scope |

## 5. Bibliographic sources actually cited

In code (`Source:` / `Ref:` comments):
- H. Ott, *Electromagnetic Compatibility Engineering* (Wiley 2009): Eq. 6.4, Ch. 6, §7.3, Ch. 11, Ch. 19 (`emc_formulas.py`, `emc_rules.py:1493, 3067, 4059, 4161`)
- C. Paul, *Introduction to EMC* (Wiley 2006): Eq. 10.12, Ch. 7, 9, 10
- E. Bogatin, *Signal Integrity – Simplified* / *Signal and Power Integrity – Simplified*: Ch. 1, 10-13, Rule of Thumb #6
- L. Smith, "Decoupling Capacitor Calculations for ASICs" (`emc_formulas.py` Z_target docstring)
- I. Novak, *Power Distribution Network Design Methodologies* (IPC 2008): Ch. 4, 6 (`emc_rules.py:3360`)
- D. Pozar, *Microwave Engineering* (2011) Ch. 6; LearnEMC cavity calculator URL
- Goldfarb & Pucel, IEEE MGWL vol. 1 no. 6 (1991) (misattributed, see §4)
- H. Johnson, *High-Speed Digital Design* Ch. 5 / *High-Speed Signal Propagation*
- J. D. Jackson, *Classical Electrodynamics* §5.6 (H-field dipole)
- MSU EMC Lab Module 9 PDF (verifies K constants)
- f4inx microstrip formula comparison blog (`analyze_pcb.py:2058`)
- TI SLVA680 (ESD layout), IEC 61000-4-2, Analog Devices MT-101 + Murata/TDK DC-bias data, LearnEMC decoupling connection inductance, Sierra Circuits return-path guide, Ott "PCB Stack-Up Part 6"
- IPC-2141, IPC-2221 / IPC-2221A, IPC-2152, IPC-6012 Rev E, IPC-7351, IEC 60063, JLCPCB capabilities page "verified 2025-01"
- Protocol specs: USB 2.0 §7.1.2, USB 3.x §6.8, IEEE 802.3 §40.6.1, HDMI 2.1 §4.2.1.1, TIA/EIA-644 §4.2, PCIe Base §4.3.3, ISO 11898-2 (`emc_formulas.py:~755-768`)

In docs: `skills/kicad/references/standards-compliance.md` claims IPC-2221A tables 6-1/6-2/9-1..9-5, IPC-A-600G, IPC-4761 and ECMA-287 tables 3.3/3.4/3.5/3.9 were "VERIFIED from PDF". It marks IPC-2152 PARTIALLY VERIFIED and IEC 62368-1 and IPC-7351B UNVERIFIED (:7-36). EMC standards are in `skills/emc/references/emc-standards.md`.

Caveat: none of these sources ship with the repo, and roughly 70 of the ~105 EQ tags carry no `Source:` line or are marked "Self-evident". Most **thresholds** (mm distances, mm², %, severity cut-offs) have no citation at all.

## 6. Integrations and KiCad compatibility

- **MCP:** none. There is no MCP server or client code in the repo.
- **CLI:** each analyzer is a standalone `python3 script.py <file> [--full] [--proximity] [--output]` (for example `analyze_pcb.py:6519`, `analyze_emc.py`, `analyze_thermal.py`, `cross_analysis.py`, `fab_release_gate.py`), with no dependencies.
- **Agent integrations:** Claude Code plugin (`.claude-plugin/plugin.json`, marketplace.json), Codex (`.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`), Cursor rule (`.cursor/rules/kicad-happy.mdc`), opencode (`.opencode/opencode.json`), Gemini (`GEMINI.md`), `llms.txt`. These are instruction and manifest files only.
- **GitHub Action:** `action.yml` + `action/entrypoint.sh` runs the analyzers and formats a PR comment (`action/format-report.py`). Optionally chains `anthropics/claude-code-action` (`action/examples/simple.yml:57`).
- **KiCad API / kicad-cli:** **not used anywhere.** There is no `pcbnew`, no `kipy`/IPC API, and no `kicad-cli` call (grep across all `.py`). Everything is static file parsing. The upside is that no KiCad install is needed. The downside is that zone fills must already be saved in the file (`ZoneFills` docstring :119-120), and there is no real DRC, no rendering, and no access to KiCad's own rule engine.
- **KiCad 10:** the parser explicitly handles KiCad 10's net-by-name format, with no `(net N "name")` declarations (`analyze_pcb.py:516-590, 729, 888, 1135`; `references/file-formats.md:122, 178, 194, 226`). It also handles KiCad 9 `property private` and post-20241004 `(hide yes)` (`sexp_parser.py:157-215`), and KiCad 5 `module` (`analyze_pcb.py:595-636`). `VALIDATION.md` claims 41 KiCad 10 repos in the corpus (Not verified). **Likely works with KiCad 10 files for parsing.** Real-design behaviour on KiCad 10 is Not verified. There is no version gate or warning for unknown `(version …)` values; it is only recorded (:6109, :6266).

## 7. Incomplete, experimental, stubbed or simulated parts

- **Datasheet facts are LLM output.** All "datasheet-backed" findings depend on unverified LLM extraction. Scoring measures completeness only. `datasheet_features.py` is the v1.3 compatibility layer, with a sunset planned for v1.6 (`skills/datasheets/SKILL.md`).
- **Deep Review gate is only partly evidence-checking.** A missing `pdftotext` or PDF downgrades to `evidence_checked: partial` and the finding passes (`deep_review_gate.py:147-172`). The computation evidence check only confirms that the script file **exists**; it does not re-run it or check the result (:175-180).
- **Return path, connectivity graph, pad-to-pad routed distance and switch-node track area** run only with `--full`. Trace proximity / XT-001 runs only with `--proximity`.
- **Zone-dependent checks** (GP-001, TV-001 Tier 2, copper_connected) silently degrade when fills are stale or missing (`analyze_pcb.py:327-331`, :1745).
- **Hard-coded default assumptions:** 50 MHz highest frequency (`emc_rules.py:1231`), εr 4.4/4.5, h = 0.2 mm, I_transient = 0.5 A, efficiency 85-87%, Rθ_JA = 150 °C/W fallback (`analyze_thermal.py:42`), Ta = 25 °C.
- **`.kicad_dru` custom rules** are not evaluated (`analyze_pcb.py:4593`). **Creepage/clearance (IEC 60664 / IPC-2221 Table 6-1)** exists only in docs, and the code only emits an advisory string (`domain_detectors.py:376`).
- **Visible bugs:** GP-005 net-name key mismatch (`emc_rules.py:470`); DC-003 and TV-001 Tier 1 ignore the via net; TW-001 `fix_params.type` mislabel (`cross_analysis.py:628`); Z0 and L/mm formula errors (§4); the thermal evidence label misstates provenance (`analyze_thermal.py:444-445`).
- **Accuracy claims** (5,857-project corpus, "100% crash-free", 2.36 M assertions) come from an external harness and are Not verified here. Crash-free does not mean correct.

## 8. License and reuse restrictions

- MIT, Copyright (c) 2025 Andrew Klofas (`LICENSE`). Reuse, modification and relicensing inside our project are all allowed. **We must keep the copyright notice and the MIT text** in any substantial copy.
- `ATTRIBUTION.md` documents the fork. Fork changes are © the fork authors under the same MIT terms (implicit, since no separate license is given).
- No third-party code is vendored. The bundled datasheet example JSONs (`skills/datasheets/examples/*.json`) are derived from vendor datasheets. Treat them as facts, not copyrighted text.
- The IPC/IEC standards values in the docs are paraphrased tables. The repo does not ship standard PDFs.

## 9. Capability matrix

| Capability | Status | Justification |
|---|---|---|
| Placement analysis | Partially implemented | Courtyard AABB overlap and bbox edge clearance (`analyze_pcb.py:3450-3600`), decoupling distance (:1886), orientation/fiducials (:5564-5745). No functional or keep-together placement logic. Rotated AABB and rectangular outline cause errors. |
| Power integrity | Partially implemented | Analytical PDN sweep with package-table ESL/ESR plus trace R/L (`emc_rules.py:3163-3584`, `emc_formulas.py:596-720, 1191`). No via/mounting inductance or plane spreading. The trace L/mm formula is ~1.8× high (`emc_formulas.py:440-470`). |
| Ground return paths | Partially implemented | Sampled reference-copper coverage (`analyze_pcb.py:1719-1832`) counts any-net copper within 0.5 mm. Plane-split crossing (`cross_analysis.py:638`), layer-transition stitching (`emc_rules.py:3585`). |
| Signal integrity | Partially implemented | Net lengths, diff-pair skew vs protocol table (`emc_rules.py:1900`), proximity grid / 3H (`analyze_pcb.py:2317`, `emc_rules.py:2499`). Z0 has an εr-vs-ε_eff error (`analyze_pcb.py:2061-2066`). No stripline, reflections or crosstalk simulation. |
| Thermal analysis | Partially implemented | Tj = Ta + P·Rθ_JA (`analyze_thermal.py:409-413`) with an unsourced Rθ table (:64-112) and arbitrary via corrections (:330-360). Thermal-pad via counts (`analyze_pcb.py:4832`). No copper spreading or FEM. |
| EMC/EMI | Partially implemented | 44 rule IDs exist in `emc_rules.py`, and the core formulas are correctly sourced (`emc_formulas.py:100-215`). The geometric inputs are proxies: centroid loops, bbox stitching density, midpoint edge distance. |
| DFM/DFA | Partially implemented | JLCPCB tier checks (`analyze_pcb.py:3898-4430`), tombstoning, fiducials, test points, silkscreen, via-in-pad, Gerber completeness. Track spacing is an endpoint-only approximation (:4069-4098), not DRC. |
| Component datasheet checks | Partially implemented | Deterministic consumers (`datasheet_verify.py`, `lookup_detectors.py` AM/OV/TJ/FT/EX-001) rely on **LLM-extracted** JSON (`skills/datasheets/prompts/`). The quote gate (`deep_review_gate.py:147`) is real but bypassable when `pdftotext` is missing. |
| IPC compliance | Partially implemented | Only IPC-class annular ring, breakout and VIP fill exist in code (`analyze_pcb.py:3943-3960, 4263-4340`), with values inconsistent with the repo's own IPC-2221A doc. IPC-2152 is an unsourced lookup (`cross_analysis.py:96`). No creepage/clearance in code. |
| Automated scoring | Fully implemented | EMC risk score 100 − Σ(severity × confidence weight, capped at 3 per rule) (`analyze_emc.py:44-89`), thermal score (`analyze_thermal.py:729-743`), fab gate (`fab_release_gate.py:403`). Weights are arbitrary and not calibrated. |
| Evidence and citations | Partially implemented | Per-finding `confidence`/`evidence_source`/`trust_summary` (`finding_schema.py:223-420`). Deep-review anchor + quote gate (`deep_review_gate.py:183-213`). Most thresholds are uncited, and the thermal provenance label is wrong (`analyze_thermal.py:444-445`). |
| Visual AI inspection | Not implemented | No board rendering or image analysis anywhere. The only "visual" use is the instruction to read PDF schematics visually (`skills/kicad/SKILL.md:94`). |
| KiCad integration | Partially implemented | Robust file parsing for KiCad 5-10 (`sexp_parser.py`, `analyze_pcb.py:516-590`). No pcbnew/IPC API, no kicad-cli, no DRC invocation (grep: zero hits). |

## 10. Reuse recommendations

### Reuse almost as-is (MIT, keep notice)
- `skills/kicad/scripts/sexp_parser.py`: small, stdlib, KiCad 5-10 quirks handled. Drop the `#` comment handling.
- From `skills/kicad/scripts/analyze_pcb.py`, the **extractors**: `extract_layers`/`extract_setup` (:415-515), the net mapping including the KiCad 10 synthetic IDs (:516-590), `extract_footprints` with absolute pad transform (:592-868), `extract_tracks`/`extract_vias`/`extract_zones` + `ZoneFills` (:869-1182, :111-193), `extract_board_outline` (:1225), and the geometry helpers (:52-414). This is the single most valuable asset.
- `skills/kicad/scripts/pcb_connectivity.py`: union-find copper islands with zone-fill probing.
- `analyze_pcb.py` `_build_routing_graph`/`_route_distance` (:1515-1638): routed pad-to-pad distance, which gives better inputs than centroids for decoupling and ESD path rules.
- `skills/kicad/scripts/finding_schema.py`: finding shape with `confidence` + `evidence_source` + `trust_summary`. Good skeleton for an evidence-first report.
- `skills/kicad/review/scripts/deep_review_gate.py` + `review/schemas/deep_review.schema.json` + `_mini_jsonschema.py`: anchor + datasheet-quote verification pattern. Harden it: fail when `pdftotext` or the PDF is missing, and re-run computation scripts and compare results.
- `skills/emc/scripts/emc_formulas.py`, the **correct** parts: EQ-001..009, 011-013, 025-030, 089/090, emission limit tables. Each needs a unit test against a textbook value.

### Adapt (keep the idea, fix the inputs or math)
- `_microstrip_impedance` (`analyze_pcb.py:2027`): switch to ε_eff (Hammerstad-Jensen), and add a stripline formula for inner layers.
- `trace_inductance_nh_per_mm` (`emc_formulas.py:440`): use L = Z0_air/c. Replace the hard-coded 0.7 nH/mm in DC-003 and ES-001.
- `analyze_return_path_continuity` (:1719) + `CopperPresence` (:207): restrict credited copper to GND/reference-net zones, and use actual stackup adjacency.
- EMC rules GP-001/002/003, DC-001/003, ES-001/002, RP-001, DP-001..004, BE-001, SW-002/003 (`emc_rules.py`): rule ideas worth keeping. Replace centroids with routed/pad geometry and net-filter the vias. Attach a citation and a configurable threshold to each.
- `analyze_dfm` (:3898): keep the structure. Replace the spacing check with a real segment-segment/pad clearance check, or call `kicad-cli pcb drc` and parse its JSON. Put fab limits in a versioned config with source URL and date.
- `analyze_thermal_pad_vias` (:4832): net-filter Tier 1, and source the via-count guidance (for example, vendor QFN app notes).
- `fab_release_gate.py`: a gate pattern worth adapting to our own checks.

### Build from scratch
- **Thermal model:** replace the unsourced Rθ_JA regex table (`analyze_thermal.py:64-112`) with datasheet θJA/ΨJT plus a copper-area spreading model, and label provenance honestly.
- **Current capacity:** implement the IPC-2152 (or at least IPC-2221) formula with cited constants, instead of `cross_analysis.py:96`.
- **IPC/IEC compliance tables** (annular ring per IPC-2221A/6012, creepage/clearance per IEC 60664-1/62368-1): encode them as data with citations, and resolve the code/doc inconsistency.
- **KiCad 10 live integration:** `kicad-cli` (DRC JSON, renders for vision) and/or the KiCad 10 IPC API (`kipy`). None exists here.
- **Visual AI inspection pipeline:** none exists. We would need to render layers and drive a vision model with evidence anchors.
- **Test suite with ground truth:** the repo's correctness evidence is external and crash-oriented. We need small reference boards with hand-calculated expected values for every rule.
- **Datasheet extraction verification:** add cross-checks, such as a verbatim quote per extracted value, before any "datasheet-backed" label is used.
