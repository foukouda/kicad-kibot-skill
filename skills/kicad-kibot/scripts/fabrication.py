#!/usr/bin/env python3
"""Order files for JLCPCB, plotted on this PC: Gerbers and drills in a zip, BOM and placement CSV, all checked.

Usage
  python -I fabrication.py PROJECT_DIR OUT_DIR [--pieces TABLE.csv] [--sans Y2,C24,C25] [--compare OLD.zip]

Nothing is written in the project. Order numbers come from --pieces, or else from the BOM already in
Manufacturing/JLCPCB, or else from an "LCSC" field on the parts. The table has the columns of a JLCPCB BOM:
Designator, LCSC Part #, Manufacturer Part Number (Comment and Footprint are read from the board).
--sans: parts left out of the order on purpose. Test points, holes, fiducials and logos are left out by themselves.
--compare: says which layers changed since a zip already made, dates ignored.
Exit code 1: a font is missing, a fitted part has no order number, or a file is wrong. Do not order then.
"""
import argparse
import csv
import os
import re
import subprocess
import sys
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_check import kicad_cli, project_files  # noqa: E402

AUTO = re.compile(r"MountingHole|TestPoint|Fiducial|Logo", re.I)      # read in the footprint, not in the reference: H5 can be a shield
PLOTTED = re.compile(r"\.(SilkS|Cu|Mask|Paste)$")


def fonts():
    """Font names installed on this PC, lower case."""
    if os.name == "nt":
        import winreg
        names = []
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                key = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
            except OSError:
                continue
            for i in range(winreg.QueryInfoKey(key)[1]):
                names += [n.strip().lower() for n in winreg.EnumValue(key, i)[0].split("(")[0].split("&")]
        return names
    r = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True)
    return [n.strip().lower() for line in r.stdout.splitlines() for n in line.split(",")]


def used_fonts(text):
    """Outline fonts on the layers that are plotted, with the number of texts."""
    count, here = defaultdict(int), ""
    for m in re.finditer(r'\(layers? "([^"]+)"|\(face "([^"]+)"', text):
        if m[1]:
            here = m[1]
        elif PLOTTED.search(here):
            count[m[2]] += 1
    return count


def same(a, b):
    def keep(t):
        return [x for x in t.splitlines() if not re.search(rb"date|created", x, re.I)]
    return keep(a) == keep(b)


def numbers(project, table, board):
    """{reference: (order number, manufacturer number)} and where they come from."""
    if not table:
        old = sorted((project / "Manufacturing" / "JLCPCB").glob("*BOM*.csv"))
        table = old[0] if len(old) == 1 else None
    out = {}
    if table:
        with open(table, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                for ref in re.split(r"[,\s]+", r["Designator"].strip()):
                    if ref in out:
                        sys.exit(f"{table}: {ref} is there twice")
                    out[ref] = (r["LCSC Part #"].strip(), (r.get("Manufacturer Part Number") or "").strip())
        return out, str(table)
    for f in re.split(r"\n\t\(footprint ", board)[1:]:
        p = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', f))
        n = next((p[k] for k in p if k.upper().startswith("LCSC") and re.fullmatch(r"C\d+", p[k])), None)
        if n:
            out[p.get("Reference")] = (n, p.get("Manufacturer_Part_Number", ""))
    return out, "the LCSC fields of the board"


def plot(cli, pcb, layers, raw, pos):
    jobs = [["gerbers", "-o", f"{raw}{os.sep}", "-l", ",".join(layers), "--subtract-soldermask", "--no-netlist"],
            ["drill", "-o", f"{raw}{os.sep}", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
             "--excellon-separate-th"],
            ["pos", "-o", str(pos), "--format", "csv", "--units", "mm", "--side", "both", "--exclude-dnp"]]

    def run(job):
        r = subprocess.run([cli, "pcb", "export", *job, str(pcb)], capture_output=True, text=True, errors="replace")
        return f"export {job[0]} failed: {r.stderr.strip()[-300:]}" if r.returncode else None

    with ThreadPoolExecutor(3) as pool:
        return [e for e in pool.map(run, jobs) if e]


def archive(raw, target, name, layers):
    """Zip the plots under plain names. Returns {name in the zip: bytes} and what is wrong."""
    bad, content = [], {}
    files = sorted(f for f in raw.iterdir() if f.suffix != ".gbrjob")
    gerbers = [f for f in files if f.suffix != ".drl"]
    if len(gerbers) != len(layers):
        bad.append(f"{len(gerbers)} Gerbers for {len(layers)} layers")
    for f in files:
        data = f.read_bytes()
        if not data.rstrip().endswith(b"M30" if f.suffix == ".drl" else b"M02*"):
            bad.append(f"{f.name}: cut short")
        if f.suffix == ".drl":
            print(f"{f.name}: {len(re.findall(rb'^X', data, re.M))} holes")
        m = re.fullmatch(r"\.g(\d+)", f.suffix)     # copper layers can have any name in KiCad
        plain = {".gtl": f"{name}-F_Cu.gtl", ".gbl": f"{name}-B_Cu.gbl"}.get(f.suffix, f"{name}-In{m[1]}_Cu{f.suffix}" if m else f.name)
        content[plain] = data
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in content.items():
            z.writestr(n, c)
    return content, bad


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("out")
    ap.add_argument("--pieces")
    ap.add_argument("--sans", default="")
    ap.add_argument("--compare")
    a = ap.parse_args()
    project, out, bad = Path(a.project).resolve(), Path(a.out).resolve(), []
    pcb, cli = project_files(project)[1], kicad_cli()
    if out == project or project in out.parents:
        sys.exit("OUT_DIR is inside the project: give a scratch folder, check, then copy")
    raw, pos, name = out / "trace", out / "pos.csv", pcb.stem
    raw.mkdir(parents=True, exist_ok=True)
    if any(raw.iterdir()):
        sys.exit(f"{raw} is not empty: give a new folder")
    text, have = pcb.read_text(encoding="utf-8"), fonts()
    for f, n in sorted(used_fonts(text).items()):
        if not any(h == f.lower() or h.startswith(f.lower() + " ") for h in have):
            bad.append(f"font not installed: {f} ({n} texts would be drawn with another font)")
    inner = re.findall(r'\n\t\t\(\d+ "(In\d+\.Cu)"', text)
    layers = ["F.Cu", *inner, "B.Cu"] + [f"{s}.{x}" for x in ("Paste", "Silkscreen", "Mask") for s in "FB"] + ["Edge.Cuts"]
    bad += plot(cli, pcb, layers, raw, pos)
    if not pos.exists():
        sys.exit("\n".join(bad))
    target = out / f"{name}-gerbers-JLCPCB.zip"
    content, wrong = archive(raw, target, name, layers)
    bad += wrong

    num, source = numbers(project, a.pieces, text)
    with open(pos, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    left, board = set(filter(None, a.sans.split(","))), {r["Ref"] for r in rows}
    auto = {r["Ref"] for r in rows if AUTO.search(r["Package"]) and r["Ref"] not in num} - left
    refs = board - left - auto
    for label, s in (("no order number", refs - set(num)), ("in the parts table but not fitted on the board", set(num) - board),
                     ("--sans names a part that is not fitted", left - board)):
        if s:
            bad.append(f"{label}: {', '.join(sorted(s))}")
    fitted = [r for r in rows if r["Ref"] in refs and r["Ref"] in num]
    lines, packs = defaultdict(list), defaultdict(set)
    for r in fitted:
        lines[(num[r["Ref"]], r["Package"])].append(r)
        packs[num[r["Ref"]][0]].add(r["Package"])
    bad += [f"{n}: one order number for several footprints: {', '.join(sorted(p))}" for n, p in packs.items() if len(p) > 1]
    for (n, _), rr in lines.items():
        values = {r["Val"].lower().replace("μ", "u").replace("µ", "u") for r in rr}
        if len(values) > 1:
            print(f"to check: {n[0]} is used for several values: {', '.join(sorted(values))}")
    with open(out / f"{name}-BOM-JLCPCB.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer Part Number"])
        for ((c, mpn), pack), rr in lines.items():
            w.writerow([rr[0]["Val"], ",".join(r["Ref"] for r in rr), pack, c, mpn])
    with open(out / f"{name}-CPL-JLCPCB.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in fitted:
            w.writerow([r["Ref"], f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm",
                        "Top" if r["Side"] == "top" else "Bottom", f"{float(r['Rot']) % 360:g}"])
    print(f"{len(layers)} layers; {len(fitted)} parts on {len(lines)} lines, order numbers from {source}")
    print(f"left out on purpose: {', '.join(sorted(left)) or 'none'}; by themselves: {', '.join(sorted(auto)) or 'none'}")
    if a.compare:
        with zipfile.ZipFile(a.compare) as z:
            old = {n: z.read(n) for n in z.namelist()}
        diff = [n for n in sorted(old.keys() | content.keys()) if n not in old or n not in content or not same(old[n], content[n])]
        print("changed since the old zip:", ", ".join(diff) or "nothing")
    for b in bad:
        print("WRONG", b)
    print("DO NOT ORDER" if bad else f"ok: {target}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
