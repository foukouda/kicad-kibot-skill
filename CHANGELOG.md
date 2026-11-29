# Changelog

## [Unreleased]

### Changed

-   New projects start from the house skeleton (ten A3 sheets in the OPEN_PHASE style, empty
    board, H1-H4) built from the first OPEN_TEMP by tools/make_skeleton.py, instead of the raw
    KDT example sheets; --main-sheet / --frontend-sheet name pages 4 and 5

### Fixed

-   New projects start on the DRAFT variant and KDT 82d3b1f (collect_images 'no'):
    the first CI run of a board without outline no longer fails
-   DRAFT projects keep the README 3D renders commented out (DRAFT makes none); no duplicate
    variant comment in ci.yaml; Computations/ and Images/ kept in git

### Added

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
