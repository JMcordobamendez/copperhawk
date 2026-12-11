<p align="center">
  <img src="assets/copperhawk.png" width="200" alt="CopperHawk">
</p>

<h1 align="center">CopperHawk</h1>

<p align="center">
  <em>Sharp eyes on your PCB layout. Every finding backed by a source.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/KiCad-10-b87333?style=flat-square" alt="KiCad 10">
  <img src="https://img.shields.io/badge/python-3.11%2B-b87333?style=flat-square" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/rules-61-b87333?style=flat-square" alt="61 rules">
  <img src="https://img.shields.io/badge/sources-read%20and%20cited-b87333?style=flat-square" alt="Sources read and cited">
  <img src="https://img.shields.io/badge/license-MIT-b87333?style=flat-square" alt="MIT license">
</p>

<p align="center">
  <strong>A consultant's review of your KiCad 10 design that also gives a mark.</strong><br>
  <strong>What can cause trouble, why, what to change and how to confirm it on the bench.</strong><br>
  <strong>Every figure comes from the design files; every rule cites a source that was actually read.</strong>
</p>

---

You know the engineer. Has laid out more boards than you have opened. Looks at your layout for ten seconds, points at
a capacitor and says "that one is useless where it is". Then tells you which page of which app note says so.

CopperHawk puts that review inside your AI agent, and in your terminal. It works like an external consultant: it
reads the design, tells you what it understood, follows the rules of the trade one by one, and writes a short review
in order of importance, with the questions only you can answer. Code reads the facts from the files and computes
the mark; the model judges, and a linter rejects any review that states a figure, a part or a net the files do not
contain.

The review goes stage by stage, in the order a design is made: schematic, then partition and stack-up, then
routing. **Today only the schematic stage exists.** A laid-out board is checked by the coded `audit`: DRC, ERC,
DFM against your fab's limits and placement, with its own score.

## Consultant review of a schematic

```bash
python3 pcbreview.py facts path/to/your/project --out review/     # facts.json and understood.md
# the agent reads understood.md with you, then writes review/findings.json rule by rule
python3 pcbreview.py review-lint --out review/                     # rejects unbacked figures, refs, myths
python3 pcbreview.py review-render --out review/ --lang en         # review.md with the mark
```

Corrections to what was understood (a part's role, a ground or chassis net) go in `review_brief.toml` and `--brief`.
The review says at the top whether you confirmed what was understood, and lists what it had to assume. It gives up to
five things to fix first, the findings with their physics, source and bench check, the questions for you, what is
done well and what was not assessed, then the mark: one outcome per rule, weighted by severity and evidence,
computed by code. It compares revisions of one design; it is not a certification.

## Board audit

### What an audit looks like

```text
PCB review: emc_flyback
Verdict: FAIL | score 53.2/100 | coverage 25 %   (pass needs >= 85, no critical failure, coverage >= 80 %)

Actions, highest gain first
 1. +10.1 pts  DFM-006 (major)    Courtyards do not overlap: move the listed parts apart.
 2.  +5.8 pts  VER-002 (critical) Schematic and PCB in sync: Update PCB from Schematic (F8), re-check footprints.
 3.  +5.6 pts  VER-004 (major)    ERC clean: fix or exclude, with a reason, every ERC error.
 4.  +5.6 pts  VER-006 (major)    Stackup defined: enter the fab's stackup with its copper weights.
 ...
```

Each finding in `report.md` gives what was measured (parts, nets, coordinates, layer), the physics in one sentence,
and the source with its page. `audit.json` keeps every measurement.

### What the audit checks, part by part

The agent walks the board area by area and scores each one, so you see where the points are lost.

| Area | What it checks | Measured today |
|---|---|---|
| ![Verification](https://img.shields.io/badge/-Verification-b87333?style=flat-square) | DRC, ERC, schematic/PCB sync, unconnected nets, Board Setup vs fab limits, stackup, land patterns | ![6 of 9](https://img.shields.io/badge/6%20of%209-measured-dfb317?style=flat-square) |
| ![Manufacturability (DFM)](https://img.shields.io/badge/-Manufacturability%20%28DFM%29-b87333?style=flat-square) | Silkscreen, copper to edge, mask webs, annular rings, courtyards, via-in-pad, vias too close to pads, test points | ![8 of 11](https://img.shields.io/badge/8%20of%2011-measured-2ea44f?style=flat-square) |
| ![Placement](https://img.shields.io/badge/-Placement-b87333?style=flat-square) | Decoupling at each supply pin, crystal next to the MCU, buck parts next to the regulator, ESD at connectors, sensors away from noise, connectors on the edge | ![3 of 8](https://img.shields.io/badge/3%20of%208-measured-fe7d37?style=flat-square) |
| ![Power integrity](https://img.shields.io/badge/-Power%20integrity-b87333?style=flat-square) | Trace width for its current, IR drop on rails, vias per current, bulk capacitance, filtered analog supply | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Grounding and return paths](https://img.shields.io/badge/-Grounding%20and%20return%20paths-b87333?style=flat-square) | Continuous reference plane under every signal, return vias at layer changes, no split ground, stitching | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Signal integrity](https://img.shields.io/badge/-Signal%20integrity-b87333?style=flat-square) | Differential pairs (USB), clocks short and over a plane | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![EMC](https://img.shields.io/badge/-EMC-b87333?style=flat-square) | Switching hot loop, switch-node copper, feedback routing, fast signals away from edges, antenna keep-out | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Thermal](https://img.shields.io/badge/-Thermal-b87333?style=flat-square) | Junction temperature, vias under exposed pads, copper area | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Protection](https://img.shields.io/badge/-Protection-b87333?style=flat-square) | Battery transients, ESD on external connectors, capacitor voltage ratings, reverse polarity | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Mechanical](https://img.shields.io/badge/-Mechanical-b87333?style=flat-square) | Mounting holes, connector clearance | ![planned](https://img.shields.io/badge/planned-555555?style=flat-square) |
| ![Component selection](https://img.shields.io/badge/-Component%20selection-b87333?style=flat-square) | Only on tight boards, never scored: bulky buttons and debug headers with a smaller way to do the job, connectors that only duplicate another one | ![suggestions](https://img.shields.io/badge/suggestions-not%20scored-0969da?style=flat-square) |
| ![Routing craft](https://img.shields.io/badge/-Routing%20craft-b87333?style=flat-square) | Detours against the direct path, jogs, tracks leaving pads off-axis, acute and right-angle corners | ![4 of 4](https://img.shields.io/badge/4%20of%204-measured-2ea44f?style=flat-square) |

Then two more stages: each part checked against the layout its own **datasheet** recommends, and **physical
simulation** of the finished board.

## How the score works

- **Weight = severity x evidence.** Critical 10, major 5, minor 2; evidence A (datasheet, fab, standard),
  B (application note), C (expert consensus), D (own heuristic, half weight).
- **Only what was checked counts.** Coverage below 80 % gives INCOMPLETE, whatever the score.
- **Critical means critical.** Any failed critical rule caps the score at 59.
- **No myths.** Single-point ground, split analog/digital ground, 20H, 3W as a hard limit, 90-degree corners and
  "one 100 nF per pin" are not enforced.

## Quick start

```bash
git clone https://github.com/copperhawk-pcb/copperhawk
cd copperhawk
python3 pcbreview.py audit path/to/your/project --fab jlcpcb-4layer --out review/
```

Needs Python 3.11+ and `kicad-cli` from KiCad 10. `--fab` is required: the DFM limits depend on who builds the
board. Profiles live in `kb/fab/`.

**As a Claude Code skill:** clone it into `~/.claude/skills/copperhawk`. Ask your agent to review your design: it
runs the consultant review of the schematic and walks you through it. Ask it to audit the board: it asks for your
fab, runs the coded checks and walks you through the report.

## Roadmap

- [x] Verification, DFM and placement checks; scoring with coverage and verdict
- [x] Vendor-neutral rule base: 61 rules, every source read
- [x] Consultant review, stage 1 (schematic): facts, "what I understood", five expert rules, lint, mark (first version, tried on one board)
- [ ] Consultant review, stage 2 (partition and stack-up) and stage 3 (routing)
- [ ] Power integrity, grounding and return paths, signal integrity, EMC and thermal checks
- [ ] Datasheet layout profiles per part (`kb/parts/`)
- [ ] Physical simulation: temperature, IR drop, loop inductance ([design](docs/design/2026-12-07-simulation-design.md))
- [ ] More fab profiles

## Contributing

The easiest first PR is a **fab profile**: copy a file in `kb/fab/`, fill every limit from the fab's published
capabilities page and cite it with the date. Other ways to help:

- **A rule:** an entry in `kb/rules.toml`, a check in `pcbreview.CHECKS`, its expected result in `tests/`.
- **A source:** read a paper, book or app note and add the page that backs or corrects a rule.
- **A part profile:** the layout a datasheet recommends, with its page numbers.

Run `python3 -m pytest -q` before opening a PR (the board audit tests need `kicad-cli` 10).

## Bibliography

<details>
<summary>41 sources behind the rules, every one read before being cited, plus the classics still to read. Click to expand.</summary>

CopperHawk is vendor-neutral: the general rules cite only sources that apply to any board, and every one of them was
read before it was cited. `kb/sources.toml` is the canonical list; `kb/rules.toml` gives the exact page or section
each rule relies on. Requirements of one specific chip come from that chip's datasheet, through part profiles.

### Peer-reviewed papers

- T. H. Hubing, J. L. Drewniak, T. P. Van Doren, D. M. Hockanson, [Power bus decoupling on multilayer printed circuit boards](https://cecas.clemson.edu/cvel/pdf/EMCT95-155.pdf), *IEEE Trans. EMC* 37(2), 1995. doi:10.1109/15.385878
- J. Fan, J. L. Drewniak, J. L. Knighten, N. W. Smith, A. Orlandi, T. P. Van Doren, T. H. Hubing, R. E. DuBroff, [Quantifying SMT decoupling capacitor placement in dc power-bus design for multilayer PCBs](https://cecas.clemson.edu/cvel/pdf/EMCT01-588.pdf), *IEEE Trans. EMC* 43(4), 2001. doi:10.1109/15.974639
- H. W. Shim, T. M. Zeeff, T. H. Hubing, [Decoupling strategies for printed circuit boards without power planes](https://cecas.clemson.edu/cvel/pdf/EMCS02-258.pdf), IEEE ISEMC 2002. doi:10.1109/ISEMC.2002.1032485
- D. M. Hockanson, J. L. Drewniak, T. H. Hubing, T. P. Van Doren, F. Sha, M. J. Wilhelm, [Investigation of fundamental EMI source mechanisms driving common-mode radiation from printed circuit boards with attached cables](https://cecas.clemson.edu/cvel/pdf/EMCT96-557.pdf), *IEEE Trans. EMC* 38(4), 1996. doi:10.1109/15.544310
- D. S. Britt, D. M. Hockanson, F. Sha, J. L. Drewniak, T. H. Hubing, T. P. Van Doren, [Effects of gapped groundplanes and guard traces on radiated EMI](https://cecas.clemson.edu/cvel/pdf/EMCS97-159.pdf), IEEE ISEMC 1997. doi:10.1109/ISEMC.1997.667561
- D. M. Hockanson, J. L. Drewniak, J. Nuebel, J. C. Parker, [Investigation of split groundplanes at the connector for EMI control](https://cecas.clemson.edu/cvel/pdf/EMCS97-177.pdf), IEEE ISEMC 1997. doi:10.1109/ISEMC.1997.667564
- X. Fang, C. Hwang, M. Liu, R. Rodriguez Navarrete, [Analysis of electromagnetic interference problems caused by split reference plane on high-speed multilayer boards](https://par.nsf.gov/servlets/purl/10465871), IEEE EMC+SIPI 2023 (open access). doi:10.1109/EMCSIPI50001.2023.10241478

### Standards and specifications (free)

- ESA/ECSS, [ECSS-Q-ST-70-12C Rev.1, Design rules for printed circuit boards](https://ecss.nl/standard/ecss-q-st-70-12c-rev-1-design-rules-for-printed-circuit-boards-30-april-2025/), 2025: trace current and temperature rise (with a fit of the IPC-2152 curves), land patterns, planes.
- USB-IF, [USB Type-C Cable and Connector Specification, Release 2.5](https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-25), 2026.

### Vendor-neutral application notes

- Texas Instruments: [SZZA009 PCB Design Guidelines for Reduced EMI](https://www.ti.com/lit/pdf/szza009) (1999), [SCAA082A High-Speed Layout Guidelines](https://www.ti.com/lit/pdf/scaa082) (2017), [SLYT614 Five steps to a great PCB layout for a step-down converter](https://www.ti.com/lit/an/slyt614/slyt614.pdf) (2015), [SNVA021C AN-1149 Layout Guidelines for Switching Power Supplies](https://www.ti.com/lit/an/snva021c/snva021c.pdf) (2013), [SLVA680A ESD Protection Layout Guide](https://www.ti.com/lit/pdf/slva680) (2022), [SLMA002H PowerPAD Thermally Enhanced Package](https://www.ti.com/lit/pdf/slma002) (2018), [SPRA953D Semiconductor and IC Package Thermal Metrics](https://www.ti.com/lit/pdf/spra953) (2024)
- Würth Elektronik: [ANP044 Impact of the layout, components and filters on the EMC of DC/DC controllers](https://www.we-online.com/components/media/o109026v410%20ANP044d_Impact%20of%20the%20layout%2C%20components%2C%20and%20filters.pdf) (2026), [Design guidelines for crystals](https://www.we-online.com/files/pdf1/design-rules-crystals.pdf) (2024, German)
- Analog Devices: [MT-101 Decoupling Techniques](https://www.analog.com/media/en/training-seminars/tutorials/MT-101.pdf) (2009)

### Articles and reference pages

- Clemson University CVEL (Hubing group): [power bus decoupling](https://cecas.clemson.edu/cvel/emc/FAQ/question-pcb01.html), [the top 4 EMC guidelines](https://cecas.clemson.edu/cvel/emc/FAQ/question-pcbdes01.html), [routing over gaps](https://cecas.clemson.edu/cvel/emc/FAQ/question-pcbdes04.html)
- LearnEMC, [Introduction to Printed Circuit Board Layout for EMC](https://learnemc.com/pcb-layout)
- B. Archambeault, [Eliminating the myths about printed circuit board power/ground plane decoupling](https://interferencetechnology.com/eliminating-the-myths-about-printed-circuit-board-powerground-plane-decoupling/), *Interference Technology*, 2001
- D. Brooks, J. Adam, [Vias are cooler than we think](https://signalintegrityjournal.com/articles/1459-vias-are-cooler-than-we-think), *Signal Integrity Journal*, 2019

### Talks and courses

- Eric Bogatin: [plane gaps and return current](https://www.youtube.com/watch?v=LdEHJXs5xpw), [decoupling loop inductance](https://www.youtube.com/watch?v=ARwBwHZESOY), and with Robert Feranec, [return vias and 4-layer stackups](https://www.youtube.com/watch?v=2UKfWowTvOs)
- Rick Hartley, [How to Achieve Proper Grounding](https://www.youtube.com/live/ySuUZEjARPY) (Altium Academy, 2019)
- Robert Feranec: [return path and stitching vias](https://www.youtube.com/watch?v=nPx2iqmVAHY); with Hans Rosenberg, [Examples of BAD Ground in PCB Layout and How to Fix It](https://www.youtube.com/watch?v=2oA4X3OTz0M) (2024)
- Phil's Lab: [#56 PCB Stack-Up and Build-Up](https://www.youtube.com/watch?v=QAOEtfvCaMw), [#65 KiCad STM32 PCB Design](https://www.youtube.com/watch?v=aVUqaB0IMh4), [#81 Design Review](https://www.youtube.com/watch?v=eZnyBt2LVoc), [#131 PCB Design Final Touches](https://www.youtube.com/watch?v=g4m91gv-4oQ)

### Fabrication and tooling

- JLCPCB, [PCB Manufacturing Capabilities](https://jlcpcb.com/capabilities/pcb-capabilities) (retrieved 2026-12-06)
- KiCad 10, [command-line interface: DRC, ERC and schematic parity](https://docs.kicad.org/10.0/en/cli/cli.html)

### Books

The schematic rules of `kb/expert_rules.toml` are inspired by these books; a rule that only one of them backs is
level D (own heuristic, half weight) until a second source agrees. They are written in our own words and
do not quote the books or point to their pages.

- H. W. Ott, *Electromagnetic Compatibility Engineering*, Wiley, 2009. ISBN 978-0-470-18930-6
- E. Bogatin, *Signal and Power Integrity - Simplified*, 2nd ed., Prentice Hall, 2010. ISBN 978-0-13-234979-6

### Further reading (not yet used as evidence)

The classic texts of the field. They are not cited by any rule yet because we have not read them; contributions that
check a rule against them are welcome.

- M. I. Montrose, *Printed Circuit Board Design Techniques for EMC Compliance*, 2nd ed., Wiley-IEEE Press, 2000. ISBN 978-0-7803-5376-3
- B. Archambeault, *PCB Design for Real-World EMI Control*, Kluwer, 2002. ISBN 978-1-4020-7130-0
- H. W. Johnson, M. Graham, *High-Speed Digital Design: A Handbook of Black Magic*, Prentice Hall, 1993. ISBN 978-0-13-395724-2
- C. R. Paul, *Introduction to Electromagnetic Compatibility*, 2nd ed., Wiley, 2006. ISBN 978-0-471-75500-5
- T. Williams, *EMC for Product Designers*, 5th ed., Newnes, 2016. ISBN 978-0-08-101016-7
- D. Brooks, J. Adam, *PCB Trace and Via Currents and Temperatures: The Complete Analysis*, 2nd ed., 2017. ISBN 978-1-5412-1352-4
- L. D. Smith et al., Power distribution system design methodology and capacitor selection for modern CMOS technology, *IEEE Trans. Adv. Packag.* 22(3), 1999. doi:10.1109/6040.784476
- D. Reusch, J. Strydom, Understanding the effect of PCB layout on circuit performance in a high-frequency GaN-based point of load converter, *IEEE Trans. Power Electron.* 29(4), 2014. doi:10.1109/TPEL.2013.2266103

### Prior art

We audited these open projects before designing CopperHawk; ideas from them are credited in `docs/`:

- [ChengminLi/AI-PCB-layout](https://github.com/ChengminLi/AI-PCB-layout): hybrid AI placement and routing method;
  the `flyback` test board comes from it (CC BY, see `tests/fixtures/flyback/ATTRIBUTION.md`)
- [shaunchokshi/kicad-happy](https://github.com/shaunchokshi/kicad-happy)
- [studio-edul/pcb-layout-skill](https://github.com/studio-edul/pcb-layout-skill)
- [takzen/pcb-inspector](https://github.com/takzen/pcb-inspector)

</details>

## License

MIT. See [LICENSE](LICENSE).
