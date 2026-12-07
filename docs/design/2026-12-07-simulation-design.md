# Physical simulation stage - design

Status: approach agreed (hybrid, option C), design awaiting approval. 2026-12-07.

## Intent

The rule stages (references, then datasheet layout profiles) say whether a board follows good practice. The last stage
says what the board will physically do if it is built as it is: how hot each part gets, how much voltage the copper
drops, how large the critical current loops are. Numbers, with their uncertainty, that a reviewer can defend.

## Goals

- Works on any KiCad 10 board. The geometry is read from the board file itself, so what is simulated is what is built.
- Every review runs the cheap physics: steady and transient temperature, DC voltage drop and current density in the
  copper, inductance of the decoupling and switching loops.
- Results replace the proxies of existing rules: THM-001 (junction temperature against the datasheet maximum),
  PI-001/PI-002 (IR drop and current density), PLC-001/EMC-001 (loop inductance in nH instead of distance in mm).
- Expensive full-wave EM (radiation, signal integrity) only on demand, for nets the user names.

## Non-goals

- Saying a board passes or fails EMC certification.
- Circuit simulation of the design (SPICE is an input/output partner, not this stage).
- Airflow (CFD). Convection uses a declared heat transfer coefficient.

## Anti-goals

- A colour map without checks. A result enters the score only if its validation passes; otherwise the rule stays
  "not assessed".
- A geometry drawn for simulation that differs from the fabrication files.
- Hidden assumptions (ambient, h, part power): every assumption is printed in the report.

## Approaches considered

| | How | Trade-off |
|---|---|---|
| A. Own light solver | Grid solver (numpy/scipy) on the copper read from KiCad for heat and DC; FastHenry for loops | Fast, pip-installable, exact geometry; we own its correctness |
| B. Wrap large solvers | Elmer (heat, DC), openEMS (EM), gmsh meshes | Mature, but heavy install, meshing real boards is hard, slow |
| **C. Hybrid (chosen)** | A on every review; Elmer or GetDP as second opinion; openEMS on demand for chosen nets | Fast daily, cross-checked like a careful engineer; more parts to maintain |

Chosen: C. It follows sound FEM practice: geometry from the same files
that make the board, a known case first, mesh convergence, energy balance, a second program, and a list of what the
model leaves out.

## How it works

1. **Read the board** with KiCad's Python API: copper of every layer rasterised to a grid (0.25 mm default), vias and
   plated holes as vertical conductors, stackup thicknesses from Board Setup, part positions and pads.
2. **Thermal**: finite-volume grid, one cell row per layer. FR-4 anisotropic (0.8 W/m.K in plane, 0.3 through), copper
   layers as they are. Sources: power per part from the part profile or `power_budget.toml`. Boundary: convection h and
   radiation (mask emissivity 0.9) declared by the user, mounting points as optional fixed temperatures. Steady state
   and step response. Output: hottest point per part, junction temperature via the datasheet thermal metrics.
3. **DC power integrity**: the same solver with electrical conductivity on each net's copper. Output: voltage at each
   load pin, worst current density per trace and via. Copper resistivity follows temperature (+0.39 %/K), iterated
   with step 2 until it settles.
4. **Loop inductance**: FastHenry on the loops each rule names (decoupling capacitor to pin and its vias, buck input
   capacitor to switch to diode), built from pads, tracks and vias. Output: nH per loop.
5. **Second opinion** (release builds and disputed results): Elmer or GetDP on the same geometry.
6. **Full-wave EM on demand**: openEMS for named nets (for example USB or a clock), run locally or on a cloud machine.

## Validation gate (rules SIM-V*)

A simulation result counts in the score only if all of these pass and are shown in the report:

- Known case solved with the same set-up (three-layer column against its series resistance; a straight trace against
  its formula).
- Mesh refined until the reported number moves less than 1 %.
- Energy balance closes (power in equals power out within 0.1 %).
- List of what the model omits and which way each omission pushes the result.
- Comparisons between design variants are preferred to absolute values.

## Inputs the user may need to give

- Fab and stackup (already required).
- Power per part, when no part profile has it.
- Ambient temperature, h, and how the board is mounted.
- Currents per net, when no part profile or schematic value gives them.

## Phases

- S1: board reader + thermal + DC solver, validation gate, THM-001 and PI-001/PI-002 fed by simulation.
- S2: FastHenry loops, PLC-001 and EMC-001 in nH.
- S3: Elmer/GetDP second opinion.
- S4: openEMS on demand.

## Left to the builder

- Grid resolution defaults and solver choice for large boards (sparse direct vs iterative).
- Report layout of the maps.
- Whether existing in-house FEM code is reused (only if its author owns it and licenses it MIT) or reimplemented.
