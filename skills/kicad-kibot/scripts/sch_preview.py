#!/usr/bin/env python3
"""Render the schematic of a KiCad project to PNG pages without touching the project.

Usage
  python -I sch_preview.py PROJECT_DIR OUT_DIR [--dpi 70] [--pages 1,5,6] [--words]

The project (sheets, .kicad_pro, lib tables, Templates/, Logos/, lib/) is copied to a temporary
folder, exported with `kicad-cli sch export pdf`, then each page is rendered with PyMuPDF.
--words also writes OUT_DIR/words_pNN.txt (every word with its box in mm) to find text that
overlaps a symbol or another text.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_check import kicad_cli, project_files  # noqa: E402

COPY_GLOBS = ("*.kicad_sch", "*.kicad_pro", "*.kicad_prl", "sym-lib-table", "fp-lib-table")
COPY_DIRS = ("Templates", "Logos", "lib", "kibot_resources/fonts")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--dpi", type=int, default=70)
    ap.add_argument("--pages", help="comma-separated page numbers (1-based)")
    ap.add_argument("--words", action="store_true")
    a = ap.parse_args()
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf  # older PyMuPDF
    src = Path(a.project_dir)
    sch, _ = project_files(src)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for g in COPY_GLOBS:
            for f in src.glob(g):
                shutil.copy2(f, t / f.name)
        for d in COPY_DIRS:
            if (src / d).is_dir():
                shutil.copytree(src / d, t / d)
        pdf = t / "sheets.pdf"
        r = subprocess.run([kicad_cli(), "sch", "export", "pdf", "-o", str(pdf), str(t / sch.name)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not pdf.exists():
            sys.exit(f"PDF export failed:\n{r.stdout}\n{r.stderr}")
        doc = pymupdf.open(pdf)
        wanted = {int(p) for p in a.pages.split(",")} if a.pages else None
        for i, page in enumerate(doc, 1):
            if wanted and i not in wanted:
                continue
            png = out / f"page_{i:02d}.png"
            page.get_pixmap(dpi=a.dpi).save(png)
            print(png)
            if a.words:
                k = 25.4 / 72  # PDF points -> mm
                with open(out / f"words_p{i:02d}.txt", "w", encoding="utf-8") as fh:
                    for x0, y0, x1, y1, w, *_ in page.get_text("words"):
                        fh.write(f"{x0 * k:.2f}\t{y0 * k:.2f}\t{x1 * k:.2f}\t{y1 * k:.2f}\t{w}\n")
        doc.close()  # Windows keeps the file locked otherwise
        shutil.copy2(pdf, out / "sheets.pdf")
        print(out / "sheets.pdf")


if __name__ == "__main__":
    main()
