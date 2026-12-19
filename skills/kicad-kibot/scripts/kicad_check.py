#!/usr/bin/env python3
"""ERC + DRC (with schematic parity) counts for a KiCad 10 project, saved for before/after proof.

Usage
  python -I kicad_check.py PROJECT_DIR                      # print the counts
  python -I kicad_check.py PROJECT_DIR --save before.json   # keep them as a baseline
  python -I kicad_check.py CANDIDATE_DIR --compare before.json
  options: --all-track-errors (use it whenever zone fills changed), --no-erc, --no-drc

Compare a candidate with the SAME baseline taken on the original files: a change must not add
any violation type, unconnected item or parity item. Exit code 1 when --compare finds a new item.
kicad-cli is looked up in $KICAD_CLI, then PATH, then the default KiCad 10 install folders.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


def kicad_cli():
    for c in (os.environ.get("KICAD_CLI"), shutil.which("kicad-cli"),
              r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
              os.path.expandvars(r"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe"),
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli", "/usr/bin/kicad-cli"):
        if c and Path(c).exists():
            return c
    sys.exit("kicad-cli not found: set KICAD_CLI")


def project_files(d):
    d = Path(d)
    pros = sorted(d.glob("*.kicad_pro"))
    if len(pros) != 1:
        sys.exit(f"{d}: expected one .kicad_pro, found {len(pros)}")
    stem = pros[0].stem
    return d / f"{stem}.kicad_sch", d / f"{stem}.kicad_pcb"


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode not in (0, 5):  # 5 = violations found with --exit-code-violations
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def erc(cli, sch, tmp):
    out = Path(tmp) / "erc.json"
    run([cli, "sch", "erc", "--format", "json", "--severity-all", "-o", str(out), str(sch)])
    data = json.loads(out.read_text(encoding="utf-8"))
    c = Counter()
    for sheet in data.get("sheets", []):
        for v in sheet.get("violations", []):
            c[f"{v.get('severity', '?')}:{v.get('type', '?')}"] += 1
    return c


def drc(cli, pcb, tmp, all_track):
    out = Path(tmp) / "drc.json"
    cmd = [cli, "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", str(out)]
    if all_track:
        cmd.append("--all-track-errors")
    run(cmd + [str(pcb)])
    data = json.loads(out.read_text(encoding="utf-8"))
    c = Counter()
    for v in data.get("violations", []):
        c[f"{v.get('severity', '?')}:{v.get('type', '?')}"] += 1
    for v in data.get("unconnected_items", []):
        c["unconnected"] += 1
    for v in data.get("schematic_parity", []):
        c[f"parity:{v.get('type', '?')}"] += 1
    return c


def summary(res):
    lines = []
    for part in ("erc", "drc"):
        if part not in res:
            continue
        c = res[part]
        err = sum(n for k, n in c.items() if k.startswith("error:"))
        warn = sum(n for k, n in c.items() if k.startswith("warning:"))
        extra = ""
        if part == "drc":
            par = sum(n for k, n in c.items() if k.startswith("parity:"))
            extra = f", {c.get('unconnected', 0)} unconnected, {par} parity"
        lines.append(f"{part.upper()}: {err} errors, {warn} warnings{extra}")
        for k, n in sorted(c.items()):
            lines.append(f"    {n:4}  {k}")
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("--save")
    ap.add_argument("--compare")
    ap.add_argument("--all-track-errors", action="store_true")
    ap.add_argument("--no-erc", action="store_true")
    ap.add_argument("--no-drc", action="store_true")
    a = ap.parse_args()
    cli = kicad_cli()
    sch, pcb = project_files(a.project_dir)
    res = {}
    with tempfile.TemporaryDirectory() as tmp:
        if not a.no_erc and sch.exists():
            res["erc"] = erc(cli, sch, tmp)
        if not a.no_drc and pcb.exists():
            res["drc"] = drc(cli, pcb, tmp, a.all_track_errors)
    print(summary(res))
    if a.save:
        Path(a.save).write_text(json.dumps({k: dict(v) for k, v in res.items()}, indent=1), encoding="utf-8")
        print(f"saved {a.save}")
    if a.compare:
        base = json.loads(Path(a.compare).read_text(encoding="utf-8"))
        worse = False
        print(f"\ncompared with {a.compare} (before -> after):")
        for part, c in res.items():
            b = Counter(base.get(part, {}))
            for k in sorted(set(b) | set(c)):
                if b[k] != c[k]:
                    flag = "  NEW" if c[k] > b[k] else ""
                    worse |= c[k] > b[k]
                    print(f"    {part} {k}: {b[k]} -> {c[k]}{flag}")
        print("no new item" if not worse else "NEW ITEMS: the change adds violations")
        sys.exit(1 if worse else 0)


if __name__ == "__main__":
    main()
