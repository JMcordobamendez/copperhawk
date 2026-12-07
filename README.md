<p align="center"><img src="assets/copperhawk.png" alt="CopperHawk" width="200"></p>

# CopperHawk

Evidence-based PCB layout review for KiCad 10. CopperHawk measures your board and gives it a 0-100 score, a coverage
figure and a verdict, with the action that raises the score and the source behind every finding. A board passes at
85 or more, with at least 80 % coverage and no open critical issue.

**Status:** early. 54 rules, 16 measured automatically. Next: datasheet layout profiles per part, then physical
simulation (thermal, IR drop, loop inductance; see `docs/design/`). Engineering review, not a certification.

## What it checks, part by part

The agent walks the board area by area and scores each one separately, so you see where the points are lost.

| Area | What it checks | Measured today |
|---|---|---|
| Verification | DRC, ERC, schematic/PCB sync, unconnected nets, Board Setup vs fab limits, stackup, land patterns | 6 of 9 |
| Manufacturability (DFM) | Silkscreen, copper to edge, mask webs, annular rings, courtyards, via-in-pad, test points | 7 of 10 |
| Placement | Decoupling at each supply pin, crystal next to the MCU, buck parts next to the regulator, ESD at connectors, sensors away from noise | 3 of 8 |
| Power integrity | Trace width for its current, IR drop on rails, vias per current, bulk capacitance, filtered analog supply | planned |
| Grounding and return paths | Continuous reference plane under every signal, return vias at layer changes, no split ground, stitching | planned |
| Signal integrity | Differential pairs (USB), clocks short and over a plane | planned |
| EMC | Switching hot loop, switch-node copper, feedback routing, fast signals away from edges, antenna keep-out | planned |
| Thermal | Junction temperature, vias under exposed pads, copper area | planned |
| Protection | Battery transients, ESD on external connectors, capacitor voltage ratings, reverse polarity | planned |
| Mechanical | Mounting holes, connector clearance | planned |

Then two more stages: each part checked against the layout its own **datasheet** recommends (part profiles), and
**physical simulation** of the finished board (temperature, voltage drop, loop inductance; see `docs/design/`).

## Use

```bash
python3 pcbreview.py audit path/to/project --fab jlcpcb-4layer --out review/
```

Needs Python 3.11+ and `kicad-cli` (KiCad 10). `--fab` is required because DFM limits depend on who builds the
board; profiles are in `kb/fab/`. Output: `review/report.md` and `review/audit.json`. `SKILL.md` turns it into a
Claude Code skill that asks for your fab, runs the review and explains it.

## How it scores

Rule weight = severity (critical 10, major 5, minor 2) x evidence (A datasheet/fab/standard, B app note, C expert
consensus, D own heuristic at half weight). Only assessed rules count; coverage below 80 % gives INCOMPLETE; any
failed critical rule caps the score at 59. Myths are not enforced: single-point ground, split analog/digital ground,
20H, 3W as a hard limit, 90-degree corners, "one 100 nF per pin".

## Contributing

Add a fab profile (`kb/fab/`, values from the fab's published page, dated), a rule (`kb/rules.toml` + a check in
`pcbreview.CHECKS` + its expected result in `tests/`), or a source you have read (`kb/sources.toml`). Run
`python3 tests/test_pcbreview.py`.

## License

MIT, see `LICENSE`.

## Bibliography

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

### Further reading (not yet used as evidence)

The classic texts of the field. They are not cited by any rule yet because we have not read them; contributions that
check a rule against them, with the page, are welcome.

- H. W. Ott, *Electromagnetic Compatibility Engineering*, Wiley, 2009. ISBN 978-0-470-18930-6
- M. I. Montrose, *Printed Circuit Board Design Techniques for EMC Compliance*, 2nd ed., Wiley-IEEE Press, 2000. ISBN 978-0-7803-5376-3
- B. Archambeault, *PCB Design for Real-World EMI Control*, Kluwer, 2002. ISBN 978-1-4020-7130-0
- H. W. Johnson, M. Graham, *High-Speed Digital Design: A Handbook of Black Magic*, Prentice Hall, 1993. ISBN 978-0-13-395724-2
- C. R. Paul, *Introduction to Electromagnetic Compatibility*, 2nd ed., Wiley, 2006. ISBN 978-0-471-75500-5
- E. Bogatin, *Signal and Power Integrity - Simplified*, 3rd ed., Pearson, 2018. ISBN 978-0-13-451341-6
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
