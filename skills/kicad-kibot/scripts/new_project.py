#!/usr/bin/env python3
"""Start a KiCad 10 project in the OPEN THRUST LAB standard, or bring an existing one to it.

New project (DEST must not exist or be empty):
  python -I new_project.py DEST --name <PROJECT> --board <BOARD> --repo <owner>/<PROJECT> \
      --tagline "<one line>" --main-sheet "<Main IC> - <Function>" \
      --frontend-sheet "<Inputs> - <Function>" [--fab jlcpcb-4l]

Existing KiCad project (adds the KiBot / CI / docs files around it, never touches .kicad_* files):
  python -I new_project.py DEST --existing --name <PROJECT> --board <BOARD> --repo <owner>/<PROJECT>

What it does
  1. Fetches KDT_Hierarchical_KiBot (MIT, nguyen-v) at a pinned commit (--kdt-ref) and copies its
     kibot_yaml/, kibot_resources/ (scripts, fonts, colours), Templates/ and kibot_launch.sh.
  2. New project: copies the house skeleton (assets/skeleton, built by tools/make_skeleton.py from
     an empty house-style project): ten A3 sheets already in the house style (cover page, Block
     Diagram, Project Architecture, main IC sheet, front-end sheet, Power Supply - Analog Rails,
     Connectors, Holes - Fiducials with H1-H4, Power - Sequencing, Revision History), an empty
     board with the KDT documentation layers, a JLCPCB 4-layer stackup, white mask / black silk,
     and lib/ with the M3 mounting hole. Names and texts are filled in.
  3. Overlays the house files (assets/overlay): KiCad 10 CI (DRAFT variant for a new board),
     KiBot definitions, README template, title block with the logo, issue forms, PR template,
     CONTRIBUTING.md, .gitignore, git filters, .mcp.json.
  4. Adds the fab rules (assets/dru/<fab>.kicad_dru), the CERN-OHL-P v2 LICENSE and CHANGELOG.md.
  5. New project: git init, first commit on main, then branch dev (nothing is pushed).

Existing files are never overwritten unless --force; skipped files are listed at the end.
"""
import argparse
import datetime
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
OVERLAY = SKILL / "assets" / "overlay"
SKELETON = SKILL / "assets" / "skeleton"
KDT_URL = "https://github.com/nguyen-v/KDT_Hierarchical_KiBot.git"
# 079a4ec (base of OPEN_PHASE / OPEN_WEIGHT) + collect_images 'no' on the report outputs, which
# the DRAFT CI needs on a board without outline (same fix as OPEN_TEMP, 2026-10-24).
KDT_REF = "82d3b1f"
TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".txt", ".py", ".json", ".sh", ".bat", ""}
KDT_RESOURCE_DIRS = ("kibot_yaml", "kibot_resources", "Templates")


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stderr}")
    return r.stdout


def fetch_kdt(ref, tmp):
    dst = Path(tmp) / "kdt"
    git("clone", "--quiet", KDT_URL, str(dst))
    git("checkout", "--quiet", ref, cwd=dst)
    return dst


def substitute(text, values):
    for k, v in values.items():
        text = text.replace(f"__{k}__", v)
    return text


def sheet_name(stem):
    """'AD7124-8 - ADC' -> 'AD7124-8_ADC' (hierarchical sheet name, as on OPEN_PHASE)."""
    return re.sub(r"\s+", "_", stem.replace(" - ", "_")).strip("_")


class Writer:
    """Copies files into dest. A file that was there before the run is kept unless force;
    a file written earlier in this run (a KDT copy) may be replaced by the overlay."""

    def __init__(self, dest, force):
        self.dest, self.force, self.skipped, self.written = Path(dest), force, [], []
        self.before = {p.resolve() for p in self.dest.rglob("*") if p.is_file()}

    def kept(self, dst, rel):
        if dst.resolve() in self.before and not self.force:
            self.skipped.append(str(rel))
            return True
        return False

    def copy(self, src, rel, values=None, suffixes=TEXT_SUFFIXES):
        dst = self.dest / rel
        if self.kept(dst, rel):
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        if values is not None and (suffixes is None or Path(src).suffix in suffixes):
            raw = Path(src).read_bytes()
            try:
                txt = raw.decode("utf-8")
            except UnicodeDecodeError:
                shutil.copy2(src, dst)
            else:
                dst.write_bytes(substitute(txt, values).encode("utf-8"))
        else:
            shutil.copy2(src, dst)
        self.written.append(str(rel))

    def tree(self, src_root, rel_root=".", values=None, rename=None, suffixes=TEXT_SUFFIXES):
        src_root = Path(src_root)
        for f in sorted(src_root.rglob("*")):
            if f.is_dir():
                continue
            rel = f.relative_to(src_root).as_posix()
            if rename:
                rel = rename(rel)
            self.copy(f, Path(rel_root) / rel, values, suffixes)

    def text(self, rel, content):
        dst = self.dest / rel
        if dst.exists() and dst.resolve() not in self.before:
            return  # already provided by the skeleton in this run
        if self.kept(dst, rel):
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8", newline="\n")
        self.written.append(str(rel))


def set_text_variables(pro, values):
    data = json.loads(pro.read_text(encoding="utf-8"))
    tv = data.setdefault("text_variables", {})
    today = datetime.date.today()
    tv.update({"PROJECT_NAME": values["PROJECT"], "BOARD_NAME": values["BOARD"],
               "COMPANY": values["COMPANY"], "DESIGNER": values["DESIGNER"],
               "GIT_URL": f"https://github.com/{values['REPO']}",
               # The CI rewrites these at each run; set them so the cover page reads right locally.
               "RELEASE_DATE": today.strftime("%d-%b-%Y"), "RELEASE_DATE_NUM": today.isoformat()})
    pro.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


RENDERS = re.compile(r'(<p align="center">\s*<img alt="3D Top Angled".*?</p>)', re.S)


def start_in_draft(dest):
    """A new board has no outline yet: PRELIMINARY would fail on the PCB outputs, and DRAFT makes
    no 3D renders, so the README keeps them commented out until then."""
    ci = dest / ".github" / "workflows" / "ci.yaml"
    txt = ci.read_text(encoding="utf-8")
    old = ("  # Switch to CHECKED once ERC and DRC are clean (kicad-kibot skill, references/projet-kibot.md).\n"
           "  kibot_variant: PRELIMINARY")
    if old not in txt:
        sys.exit("ci.yaml: kibot_variant line not found")
    ci.write_text(txt.replace(old,
        "  # New board: DRAFT (schematic, netlist, BoM, README) until the PCB has an outline, then\n"
        "  # PRELIMINARY (and uncomment the 3D renders in kibot_resources/templates/readme.txt),\n"
        "  # then CHECKED once ERC and DRC are clean.\n"
        "  kibot_variant: DRAFT", 1), encoding="utf-8", newline="\n")
    readme = dest / "kibot_resources" / "templates" / "readme.txt"
    txt = readme.read_text(encoding="utf-8")
    txt, n = RENDERS.subn(r"<!-- 3D renders: generated by the CI from the PRELIMINARY variant onward. "
                          r"Uncomment when the PCB has an outline.\n\1\n-->", txt, count=1)
    if n != 1:
        sys.exit("readme.txt: 3D render block not found")
    txt = txt.replace("| Layout iterations (current CI setting) |", "| Layout iterations |", 1)
    txt = txt.replace("| Early design work |", "| Early design work (current CI setting) |", 1)
    readme.write_text(txt, encoding="utf-8", newline="\n")


CHANGELOG = """# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/) (tags without a "v").

## [Unreleased]

### Added

-   Project started from the kicad-kibot skill (KDT template, KiCad 10)

### Changed

### Fixed

### Removed
"""


def lib_tables(w, name):
    w.text(f"lib/lib_sym/{name}.kicad_sym",
           '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "kicad_symbol_editor")\n'
           '\t(generator_version "10.0")\n)\n')
    w.text("lib/3d_models/.gitkeep", "")
    w.text("sym-lib-table", f'(sym_lib_table\n\t(version 7)\n\t(lib (name "{name}")(type "KiCad")'
                            f'(uri "${{KIPRJMOD}}/lib/lib_sym/{name}.kicad_sym")(options "")'
                            f'(descr "{name} project symbols (all parts used on the board)"))\n)\n')
    w.text("fp-lib-table", f'(fp_lib_table\n\t(version 7)\n\t(lib (name "{name}")(type "KiCad")'
                           f'(uri "${{KIPRJMOD}}/lib/lib_fp/{name}.pretty")(options "")'
                           f'(descr "{name} project footprints (3D models in lib/3d_models)"))\n)\n')
    if not (w.dest / f"lib/lib_fp/{name}.pretty").exists():
        w.text(f"lib/lib_fp/{name}.pretty/.gitkeep", "")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest")
    ap.add_argument("--name", required=True, help="project name, e.g. OPEN_<FUNCTION>")
    ap.add_argument("--board", required=True, help="board name for the title blocks")
    ap.add_argument("--repo", required=True, help="GitHub owner/name")
    ap.add_argument("--tagline", default="Open-hardware board")
    ap.add_argument("--main-sheet", default="Main - Function",
                    help='page 4, "<main IC> - <function>", e.g. "AD7124-8 - ADC"')
    ap.add_argument("--frontend-sheet", default="Front-End - Inputs",
                    help='page 5, e.g. "NTC - Thermistors"')
    ap.add_argument("--company", default="OPEN THRUST LAB")
    ap.add_argument("--designer", default="SIEBERT DIMITRY", help="as printed in the title block")
    ap.add_argument("--author", default="Dimitry Siebert", help="copyright line of the README")
    ap.add_argument("--website", default="https://opentruslab.vercel.app/",
                    help="link on the company name in the README header")
    ap.add_argument("--fab", default="jlcpcb-4l", choices=[p.stem for p in (SKILL / "assets" / "dru").glob("*.kicad_dru")])
    ap.add_argument("--kdt-ref", default=KDT_REF)
    ap.add_argument("--existing", action="store_true", help="DEST already holds a KiCad project")
    ap.add_argument("--force", action="store_true", help="overwrite files that already exist")
    ap.add_argument("--no-git", action="store_true")
    a = ap.parse_args()

    dest = Path(a.dest).resolve()
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", a.name):
        sys.exit("--name: letters, digits, _ and - only")
    for s in (a.main_sheet, a.frontend_sheet):
        if not re.fullmatch(r"[\w .,+\-]+", s):
            sys.exit(f"sheet name {s!r}: letters, digits, spaces and . , + - _ only")
    if a.existing:
        if not list(dest.glob("*.kicad_pro")):
            sys.exit(f"{dest}: no .kicad_pro here (drop --existing to start a new project)")
    elif dest.exists() and any(dest.iterdir()):
        sys.exit(f"{dest} is not empty (use --existing to bring an existing project to the standard)")
    dest.mkdir(parents=True, exist_ok=True)

    today = datetime.date.today()
    values = {"PROJECT": a.name, "BOARD": a.board, "REPO": a.repo, "COMPANY": a.company,
              "DESIGNER": a.designer, "AUTHOR": a.author, "TAGLINE": a.tagline, "WEBSITE": a.website,
              "YEAR": str(today.year), "DATE": today.isoformat(), "RELEASE_DATE": today.strftime("%d-%b-%Y"),
              "MAIN_FILE": a.main_sheet, "MAIN_NAME": sheet_name(a.main_sheet),
              "FE_FILE": a.frontend_sheet, "FE_NAME": sheet_name(a.frontend_sheet)}
    w = Writer(dest, a.force)
    with tempfile.TemporaryDirectory() as tmp:
        kdt = fetch_kdt(a.kdt_ref, tmp)
        for d in KDT_RESOURCE_DIRS:
            w.tree(kdt / d, d)
        w.copy(kdt / "kibot_launch.sh", "kibot_launch.sh")
    stem = a.name
    if a.existing:
        stem = next(dest.glob("*.kicad_pro")).stem
        if stem != a.name:
            print(f"note: the KiCad project is {stem}.kicad_pro, --name is {a.name}: "
                  f"KiBot PROJECT_NAME = {a.name}, rules and lib files use {stem}")
    else:
        w.tree(SKELETON, ".", values=values, suffixes=None,
               rename=lambda rel: substitute(rel.replace("SKELETON", a.name), values))
    # The overlay replaces the KDT copies made above; files the user already had are kept.
    w.tree(OVERLAY, ".", values=values)
    w.copy(SKILL / "assets" / "dru" / f"{a.fab}.kicad_dru", f"{stem}.kicad_dru")
    w.copy(SKILL / "assets" / "LICENSE-CERN-OHL-P-2.0.txt", "LICENSE")
    w.text("CHANGELOG.md", CHANGELOG)
    lib_tables(w, stem)

    if not a.existing:
        start_in_draft(dest)
        set_text_variables(dest / f"{a.name}.kicad_pro", values)
        left = [p.name for p in dest.glob("*.kicad_*") if re.search(r"__[A-Z_]+__", p.read_text(encoding="utf-8"))]
        if left:
            sys.exit(f"placeholders left in {left}")
        if not a.no_git:
            git("init", "--quiet", "-b", "main", cwd=dest)
            git("add", "-A", cwd=dest)
            git("commit", "--quiet", "-m", f"Start {a.name} from the kicad-kibot skill\n\n"
                f"House skeleton (ten A3 sheets in the OPEN_PHASE style, empty board), "
                f"KDT_Hierarchical_KiBot {a.kdt_ref} resources, KiCad 10 CI on DRAFT, KiBot "
                f"definitions, README template, issue process, {a.fab} design rules.", cwd=dest)
            git("branch", "dev", cwd=dest)
            git("checkout", "--quiet", "dev", cwd=dest)

    print(f"{dest}: {len(w.written)} files written")
    if w.skipped:
        print("kept (already there, use --force to replace):")
        for s in w.skipped:
            print("   ", s)
    print("\nNext steps (see SKILL.md):")
    if not a.existing and not a.no_git:
        print(f"  gh repo create {a.repo} --private --source \"{dest}\" --push   # only when the user asks")
        print("  git push -u origin dev")
        print("  gh workflow run CI --ref dev   # the first pushes do not trigger the CI (paths-ignore)")
    print("  python -I .github/github_setup.py --dry-run     # labels and milestones, once the repo exists")
    print(f"  python -I {HERE / 'sch_style.py'} audit *.kicad_sch")


if __name__ == "__main__":
    main()
