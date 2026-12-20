# Changelog

## [Unreleased]

### Changed

-   `sim_alim.py` reads the `.meas` results of schematics with `.step` and checks the limits on every step
-   `kicad_check.py` also finds a per-user KiCad install (`%LOCALAPPDATA%\Programs\KiCad`)
-   House board colours are now red `#A0141CF0` with white silkscreen, as on the finished boards:
    skeleton stackup and fabrication notes, `kibot_globals.yaml`, make_skeleton.py, references and
    README. Renders and animations use the real board colours (no blue copy any more)
-   Net colours: one clearly different hue per rail, GND keeps the colour of its layer, colours
    shown on all the copper (`net_color_mode` 2); the skeleton carries +2.5VA, +3.0VA, +3.3V, +5VA, +6V
-   Skeleton page 3: 0.8 mm signal links and brown `Page N` links, as on the finished boards
-   PCB style sheet rewritten from the three finished boards, with dimensions: board name block,
    table of values, one-cell-per-connector band, information and wiring boxes, block pills, pin
    labels on both sides of a header, text sizes by manufacturer rules
-   Schematic notes: one language per board, French by default or ASD-STE100 English; sch_style.py
    audit accepts both and reports a mix, scaffold has `--lang fr|en`, table-header grey 235 allowed
-   README pictures remade from the red boards (power board, sensor board, wiring box), header
    picture with the three boards; make_doc_images.py takes `--phase`, `--temp`, `--weight`,
    reads the panel positions in the sheets and calibrates boards of any size
-   New projects start from the house skeleton (ten A3 sheets in the OPEN_PHASE style, empty
    board, H1-H4) built from the first OPEN_TEMP by tools/make_skeleton.py, instead of the raw
    KDT example sheets; --main-sheet / --frontend-sheet name pages 4 and 5
-   README neutral for any board: placeholders instead of one project's names, generic legends
    under the annotated pictures (the finished board is shown as an example only), sheet-name
    examples per board type, new section "Adapter le standard à un projet", header picture and
    ten-page overview made from a demo project with the default sheet names
-   Issue forms, CONTRIBUTING and the scaffold DESCRIPTION text use generic examples

### Fixed

-   The docs no longer say that a `render_cache` is enough for the CI: the CI draws Airborne and
    Arial Black texts with a fallback font in the 3D renders and in the Gerbers, so order from
    Gerbers plotted locally
-   New projects no longer carry another project's identity: the board's COMPANY / DESIGNER
    properties and the fabrication notes follow --company / --designer, the stale OPEN_TEMP
    commit hash is gone from the title block, and the Power - Sequencing note no longer names
    OPEN_PHASE / OPEN_WEIGHT (make_skeleton.py keeps it that way and now flags these words)
-   The README template links the company name to --website (new option) instead of a fixed URL
-   New projects start on the DRAFT variant and KDT 82d3b1f (collect_images 'no'):
    the first CI run of a board without outline no longer fails
-   DRAFT projects keep the README 3D renders commented out (DRAFT makes none); no duplicate
    variant comment in ci.yaml; Computations/ and Images/ kept in git

### Added

-   Step 10, selling the board: `marche.py` keeps four locks (design, real board, laboratory, file) that open only on proofs
    bound to the copper, parts and simulation values; `mise-sur-le-marche.md` with the EU texts read on 2026-12-20,
    failure modes of every part and risk study in a dated PDF for the manufacturer to sign (`amdec.py`), document models in `assets/certification/`, tests in `tools/test_marche.py`. Steps 8 and 9 ask it too for a board to be sold
-   `sim_mesure.py`: noise and errors of a measuring channel, in volts and in the measured unit
-   `sim_alim.py`: generic boost and buck in LTspice, linear regulators, input filters, limits on the project's own .asc files; self-test
-   `sim_rayonnement.py`: field radiated by the board and its cables against class A or B (openEMS); self-test on a dipole
-   `fabrication.py`: JLCPCB Gerbers, BOM and placement plotted locally and checked (fonts, order numbers, files)
-   `serigraphie.py`: board name block with the version, and collision check of any silkscreen drawing
-   `pcb_blocs.py`: compare two boards block by block, paste only the wanted blocks into the original text
-   `avant_push.py`: README lines the CI would erase, personal paths and keys, stale Gerbers, remote commits
-   references/fabrication.md (order, version, first measurements, data sheet); lessons from OPEN_WEIGHT V2.0 in
    the other sheets, with what `sim_champ.py` has not proved yet
-   Nine-step path for a board: `parcours.py` keeps `PARCOURS.md` in the project, references/parcours.md
    says what each step needs and when it is finished
-   `revue.py`: ERC/DRC and the kicad-happy analysers (circuit, PCB, cross, EMC, heat, SPICE) in one
    command, one report, before/after comparison; references/revue-cem.md tells how to sort the findings
-   `sim_champ.py`: openEMS on the real copper of any board, from 2 layers up. Coupling of a switching node, a
    current loop or an inductor into sensitive nets, then the voltage it adds; self-test with a known answer
-   `sim_chaleur.py` (temperature map from the real copper) and `sim_circuit.py` (hot plug, ESD, converter
    ripple in the cable, bus over a cable): the values of a board are in one `Simulation/simulation.json`,
    started from assets/simulation.example.json; references/simulations.md
-   `Logos/LOGO.svg`: vector README header logo, built from the original SVG by
    `tools/make_logo_svg.py`, same look and framing as LOGO.png (kept for KiBot's HTML page);
    the original logo SVGs are kept in `logo/`
-   Skill `kicad-kibot`: SKILL.md and six reference sheets (project and KiBot, schematic style,
    PCB style, safe edits, verification, GitHub process), from OPEN_WEIGHT and OPEN_PHASE
-   Scripts: `new_project.py`, `sch_style.py` (audit, scaffold, band, tab, palette),
    `sch_preview.py`, `kicad_check.py`
-   Project overlay: KiCad 10 CI, KiBot definitions, README template, title block with logo,
    issue forms, PR template, CONTRIBUTING, JLCPCB and PCBWay design rules, CERN-OHL-P v2
-   Install scripts for Windows and Linux/macOS
-   README: annotated pictures of every element of the house style, each with a numbered legend:
    functional sheet, repeated channels, note panels, title block, the five documentation pages,
    both board faces, close-ups (version table, J4 labels, TP pills and medallions, connector
    frame, channel names), schematic and net palettes, the ten pages of a fresh project
-   `tools/make_doc_images.py`: rebuilds those pictures from OPEN_PHASE and a fresh project
