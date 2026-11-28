#!/usr/bin/env python3
"""Start a KiCad 10 project in the OPEN THRUST LAB standard, or bring an existing one to it.

New project (DEST must not exist or be empty):
  python -I new_project.py DEST --name OPEN_TEMP --board THERMOTRACKER --repo foukouda/OPEN_TEMP \
      --tagline "Temperature sensing board" [--fab jlcpcb-4l]

Existing KiCad project (adds the KiBot / CI / docs files around it, never touches .kicad_* files):
  python -I new_project.py DEST --existing --name OPEN_TEMP --board THERMOTRACKER --repo foukouda/OPEN_TEMP

What it does
  1. Fetches KDT_Hierarchical_KiBot (MIT, nguyen-v) at a pinned commit (--kdt-ref) with git.
  2. New project: copies the KDT skeleton, renames KDT_Hierarchical_KiBot.* to NAME.*, sets every
     sheet to A3, adds the notes column + TEST POINTS panel to the two example function sheets,
     upgrades the files to KiCad 10 (kicad-cli sch/pcb upgrade) when kicad-cli is found.
     Existing project: copies only kibot_yaml/, kibot_resources/, Templates/, kibot_launch.sh.
  3. Overlays the house files (assets/overlay): KiCad 10 CI, KiBot definitions, README template,
     title block with the logo, issue forms, PR template, CONTRIBUTING.md, .gitignore, .mcp.json.
     Placeholders __PROJECT__, __BOARD__, __REPO__, ... are filled in.
  4. Adds the fab rules (assets/dru/<fab>.kicad_dru -> NAME.kicad_dru), the CERN-OHL-P v2 LICENSE,
     a Keep a Changelog CHANGELOG.md and a self-contained lib/ (lib tables on ${KIPRJMOD}).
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
KDT_URL = "https://github.com/nguyen-v/KDT_Hierarchical_KiBot.git"
KDT_REF = "079a4ec"  # base of OPEN_PHASE / OPEN_WEIGHT, proven with KiBot v2_dk10
KDT_NAME = "KDT_Hierarchical_KiBot"
TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".txt", ".py", ".json", ".sh", ".bat", ""}
KDT_SKIP = {".git", "README.md", "LICENSE", "meta", ".github", ".gitignore", "CHANGELOG.md"}
KDT_RESOURCE_DIRS = ("kibot_yaml", "kibot_resources", "Templates")
EXAMPLE_FUNCTION_SHEETS = ("Section A - Title A.kicad_sch", "Section B - TItle B.kicad_sch")

sys.path.insert(0, str(HERE))
import sch_style  # noqa: E402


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

    def copy(self, src, rel, values=None):
        dst = self.dest / rel
        if self.kept(dst, rel):
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        if values is not None and Path(src).suffix in TEXT_SUFFIXES:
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

    def tree(self, src_root, rel_root=".", values=None, skip=()):
        src_root = Path(src_root)
        for f in sorted(src_root.rglob("*")):
            rel = f.relative_to(src_root)
            if f.is_dir() or rel.parts[0] in skip:
                continue
            self.copy(f, Path(rel_root) / rel, values)

    def text(self, rel, content):
        dst = self.dest / rel
        if self.kept(dst, rel):
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8", newline="\n")
        self.written.append(str(rel))


def rename_kdt(dest, name):
    for f in sorted(dest.glob(f"{KDT_NAME}.*")):
        f.rename(dest / f"{name}{f.suffix}")
    for f in list(dest.glob("*.kicad_sch")) + list(dest.glob("*.kicad_pro")):
        raw = f.read_bytes()
        if KDT_NAME.encode() in raw:
            f.write_bytes(raw.replace(KDT_NAME.encode(), name.encode()))


def set_text_variables(pro, values):
    data = json.loads(pro.read_text(encoding="utf-8"))
    tv = data.setdefault("text_variables", {})
    tv.update({"PROJECT_NAME": values["PROJECT"], "BOARD_NAME": values["BOARD"],
               "COMPANY": values["COMPANY"], "DESIGNER": values["DESIGNER"],
               "GIT_URL": f"https://github.com/{values['REPO']}"})
    pro.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def style_sheets(dest):
    for f in sorted(dest.glob("*.kicad_sch")):
        src, crlf = sch_style.read_sheet(f)
        new = sch_style.set_a3(src)
        if f.name in EXAMPLE_FUNCTION_SHEETS and "DESCRIPTION" not in new:
            items = ""
            y = sch_style.A3["col_y"]
            for kind, label, h in (("description", "DESCRIPTION", 26), ("design", "DESIGN NOTE · SUJET", 27.5),
                                   ("layout", "LAYOUT NOTE", 24), ("calc", "CALCULS & BUDGET", 40)):
                items += sch_style.panel(kind, label, sch_style.A3["col_x"], y, sch_style.A3["col_w"], h,
                                         sch_style.PLACEHOLDER[kind])
                y += sch_style.A3["band_h"] + h + sch_style.A3["gap"]
            items += sch_style.panel("tp", "TEST POINTS", sch_style.A3["tp_x"], sch_style.A3["tp_y"],
                                     sch_style.A3["tp_w"], sch_style.A3["tp_h"], sch_style.PLACEHOLDER["tp"])
            new = sch_style.insert_items(new, items)
        if new != src:
            sch_style.write_sheet(f, new, crlf)


def upgrade(dest, name):
    try:
        from kicad_check import kicad_cli
        cli = kicad_cli()
    except SystemExit:
        print("kicad-cli not found: files stay in the KDT (KiCad 8) format until KiCad saves them")
        return
    for f in sorted(dest.glob("*.kicad_sch")):
        subprocess.run([cli, "sch", "upgrade", "--force", str(f)], capture_output=True)
    pcb = dest / f"{name}.kicad_pcb"
    if pcb.exists():
        subprocess.run([cli, "pcb", "upgrade", "--force", str(pcb)], capture_output=True)


CHANGELOG = """# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/) (tags without a "v").

## [Unreleased]

### Added

-   Project started from the kicad-kibot skill (KDT_Hierarchical_KiBot template, KiCad 10)

### Changed

### Fixed

### Removed
"""


def lib_skeleton(w, name):
    w.text(f"lib/lib_sym/{name}.kicad_sym",
           '(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "kicad_symbol_editor")\n'
           '\t(generator_version "10.0")\n)\n')
    w.text(f"lib/lib_fp/{name}.pretty/.gitkeep", "")
    w.text("lib/3d_models/.gitkeep", "")
    w.text("sym-lib-table", f'(sym_lib_table\n\t(version 7)\n\t(lib (name "{name}")(type "KiCad")'
                            f'(uri "${{KIPRJMOD}}/lib/lib_sym/{name}.kicad_sym")(options "")(descr ""))\n)\n')
    w.text("fp-lib-table", f'(fp_lib_table\n\t(version 7)\n\t(lib (name "{name}")(type "KiCad")'
                           f'(uri "${{KIPRJMOD}}/lib/lib_fp/{name}.pretty")(options "")(descr ""))\n)\n')


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest")
    ap.add_argument("--name", required=True, help="project name, e.g. OPEN_TEMP")
    ap.add_argument("--board", required=True, help="board name for the title blocks, e.g. THERMOTRACKER")
    ap.add_argument("--repo", required=True, help="GitHub owner/name, e.g. foukouda/OPEN_TEMP")
    ap.add_argument("--tagline", default="Open-hardware board")
    ap.add_argument("--company", default="OPEN THRUST LAB")
    ap.add_argument("--designer", default="SIEBERT DIMITRY", help="as printed in the title block")
    ap.add_argument("--author", default="Dimitry Siebert", help="copyright line of the README")
    ap.add_argument("--fab", default="jlcpcb-4l", choices=[p.stem for p in (SKILL / "assets" / "dru").glob("*.kicad_dru")])
    ap.add_argument("--kdt-ref", default=KDT_REF)
    ap.add_argument("--existing", action="store_true", help="DEST already holds a KiCad project")
    ap.add_argument("--force", action="store_true", help="overwrite files that already exist")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--no-upgrade", action="store_true")
    a = ap.parse_args()

    dest = Path(a.dest).resolve()
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", a.name):
        sys.exit("--name: letters, digits, _ and - only")
    if a.existing:
        if not list(dest.glob("*.kicad_pro")):
            sys.exit(f"{dest}: no .kicad_pro here (drop --existing to start a new project)")
    elif dest.exists() and any(dest.iterdir()):
        sys.exit(f"{dest} is not empty (use --existing to bring an existing project to the standard)")
    dest.mkdir(parents=True, exist_ok=True)

    today = datetime.date.today()
    values = {"PROJECT": a.name, "BOARD": a.board, "REPO": a.repo, "COMPANY": a.company,
              "DESIGNER": a.designer, "AUTHOR": a.author, "TAGLINE": a.tagline,
              "YEAR": str(today.year), "DATE": today.isoformat()}
    w = Writer(dest, a.force)
    with tempfile.TemporaryDirectory() as tmp:
        kdt = fetch_kdt(a.kdt_ref, tmp)
        if a.existing:
            for d in KDT_RESOURCE_DIRS:
                w.tree(kdt / d, d)
            w.copy(kdt / "kibot_launch.sh", "kibot_launch.sh")
        else:
            w.tree(kdt, ".", skip=KDT_SKIP)
            rename_kdt(dest, a.name)
            w.written = [s.replace(KDT_NAME, a.name) for s in w.written]
    # The overlay replaces the KDT copies made above; files the user already had are kept.
    w.tree(OVERLAY, ".", values=values)
    stem = a.name
    if a.existing:
        stem = next(dest.glob("*.kicad_pro")).stem
        if stem != a.name:
            print(f"note: the KiCad project is {stem}.kicad_pro, --name is {a.name}: "
                  f"KiBot PROJECT_NAME = {a.name}, rules and lib files use {stem}")
    dru_target = f"{stem}.kicad_dru"
    if not a.existing:
        (dest / dru_target).unlink(missing_ok=True)
    w.copy(SKILL / "assets" / "dru" / f"{a.fab}.kicad_dru", dru_target)
    w.copy(SKILL / "assets" / "LICENSE-CERN-OHL-P-2.0.txt", "LICENSE")
    w.text("CHANGELOG.md", CHANGELOG)
    lib_skeleton(w, stem)

    if not a.existing:
        pro = dest / f"{a.name}.kicad_pro"
        set_text_variables(pro, values)
        if not a.no_upgrade:
            upgrade(dest, a.name)  # KDT files are KiCad 8: upgrade before adding KiCad 10 items
        style_sheets(dest)
        if not a.no_git:
            git("init", "--quiet", "-b", "main", cwd=dest)
            git("add", "-A", cwd=dest)
            git("commit", "--quiet", "-m", f"Start {a.name} from the kicad-kibot skill\n\n"
                f"KDT_Hierarchical_KiBot {a.kdt_ref} (KiCad 10), house CI, KiBot definitions, "
                f"README template, issue process, {a.fab} design rules.", cwd=dest)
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
    print("  python -I .github/github_setup.py --dry-run     # labels and milestones, once the repo exists")
    print(f"  python -I {HERE / 'sch_style.py'} audit *.kicad_sch")


if __name__ == "__main__":
    main()
