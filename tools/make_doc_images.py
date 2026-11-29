"""Build the annotated pictures of the README (docs/images/).

Every picture comes from the reference project OPEN_PHASE (schematic PDFs made by its CI, board
rendered here with kicad-cli) or from a project freshly made by new_project.py. Each element the
README explains gets a pink numbered badge; the README tables give the meaning of each number.

    python -I tools/make_doc_images.py --ref <OPEN_PHASE folder> --demo <fresh project folder>
        [--out docs/images] [--cache <folder for the 3D renders>]

Needs PyMuPDF and Pillow, plus KiCad 10 (kicad-cli) for the board renders and the demo PDF.
The coordinates below (PDF points, board millimetres) are those of OPEN_PHASE at commit 03d49bf:
if the reference sheets move, rerun and check the badges still sit on their element.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ACCENT = (230, 0, 126)
WHITE = (255, 255, 255)
FONT_DIRS = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts/truetype/dejavu"),
             Path("/Library/Fonts"), Path("/System/Library/Fonts/Supplemental")]


def font(size, bold=True):
    names = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
    for d in FONT_DIRS:
        for n in names:
            if (d / n).exists():
                return ImageFont.truetype(str(d / n), size)
    return ImageFont.load_default()


def kicad_cli():
    for c in [os.environ.get("KICAD_CLI"), shutil.which("kicad-cli"),
              r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli", "/usr/bin/kicad-cli"]:
        if c and Path(c).exists():
            return c
    sys.exit("kicad-cli not found: set KICAD_CLI")


# ---------------------------------------------------------------- annotation layer

class Marks:
    """Pink outlines + numbered badges on top of an image, from boxes already in pixels."""

    def __init__(self, img):
        self.img = img.convert("RGB")
        w = self.img.width
        self.r = max(19, round(w * 0.0115))
        self.lw = max(3, round(w * 0.0021))
        self.items = []

    def add(self, n, boxes, at="tl", outline=True, dx=0, dy=0):
        if isinstance(boxes[0], (int, float)):
            boxes = [boxes]
        self.items.append((n, [tuple(b) for b in boxes], at, outline, dx, dy))

    def _anchor(self, box, at):
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        g = self.r + self.lw + 3
        return {
            "tl": (x0, y0), "tr": (x1, y0), "bl": (x0, y1), "br": (x1, y1),
            "l": (x0 - g, cy), "r": (x1 + g, cy), "t": (cx, y0 - g), "b": (cx, y1 + g),
            "tl_in": (x0 + g, y0 + g), "tr_in": (x1 - g, y0 + g),
            "bl_in": (x0 + g, y1 - g), "br_in": (x1 - g, y1 - g), "c": (cx, cy),
        }[at]

    def render(self):
        over = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        lw = self.lw
        for n, boxes, at, outline, dx, dy in self.items:
            if not outline:
                continue
            for x0, y0, x1, y1 in boxes:
                h = lw / 2
                d.rounded_rectangle([x0 - lw, y0 - lw, x1 + lw, y1 + lw], radius=lw * 3, outline=WHITE + (170,), width=lw + 4)
                d.rounded_rectangle([x0 - h, y0 - h, x1 + h, y1 + h], radius=lw * 3, outline=ACCENT + (255,), width=lw)
        f = font(round(self.r * 1.15))
        for n, boxes, at, outline, dx, dy in self.items:
            x, y = self._anchor(boxes[0], at)
            x, y = x + dx, y + dy
            r = self.r
            d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill=WHITE + (255,))
            d.ellipse([x - r, y - r, x + r, y + r], fill=ACCENT + (255,))
            d.text((x, y + 1), str(n), fill=WHITE + (255,), font=f, anchor="mm")
        out = self.img.convert("RGBA")
        out.alpha_composite(over)
        return out.convert("RGB")


def save_png(img, path):
    img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    print(f"{path}  {img.width}x{img.height}  {Path(path).stat().st_size // 1024} kB")


def save_jpg(img, path):
    img.save(path, quality=88, optimize=True, progressive=True)
    print(f"{path}  {img.width}x{img.height}  {Path(path).stat().st_size // 1024} kB")


# ---------------------------------------------------------------- schematic pages

def pdf_page(pdf, dpi, clip=None):
    page = pymupdf.open(pdf)[0]
    clip = pymupdf.Rect(clip) if clip else page.rect
    pix = page.get_pixmap(dpi=dpi, clip=clip)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    s = dpi / 72

    def px(r):
        return ((r[0] - clip.x0) * s, (r[1] - clip.y0) * s, (r[2] - clip.x0) * s, (r[3] - clip.y0) * s)
    return img, px, page


def words_box(page, x0, y0, x1, y1):
    """Union of the words that sit inside a rectangle (PDF points)."""
    ws = [w for w in page.get_text("words") if w[0] >= x0 and w[2] <= x1 and w[1] >= y0 and w[3] <= y1]
    return (min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))


def find(page, text, region=None):
    hits = page.search_for(text)
    if region:
        hits = [h for h in hits if h.x0 >= region[0] and h.y0 >= region[1] and h.x1 <= region[2] and h.y1 <= region[3]]
    if not hits:
        sys.exit(f"text not found: {text!r}")
    return tuple(hits[0])


TITLE_BLOCK = (622, 686, 1163, 813)        # KDT_Template_GIT title block on an A3 page (points)


def sheet_function(sch, out):
    """[6] Power Supply - Analog Rails: anatomy of a functional sheet."""
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-6.pdf", 120)
    m = Marks(img)
    m.add(1, px(words_box(page, 400, 30, 800, 115)), "l")
    m.add(2, px((129.6, 111.6, 756.0, 129.6)), "l")
    m.add(3, px((129.6, 370.8, 756.0, 388.8)), "l")
    m.add(4, px((129.6, 111.6, 756.0, 680.4)), "br_in", outline=False)
    m.add(5, px((133.2, 637.8, 439.4, 676.1)), "r")
    m.add(6, px((766.8, 111.6, 1058.4, 203.3)), "r")
    m.add(7, [px((766.8, 206.9, 1058.4, 302.9)), px((766.8, 306.5, 1058.4, 405.2))], "r")
    m.add(8, px((766.8, 408.8, 1058.4, 494.9)), "r")
    m.add(9, px((766.8, 498.5, 1058.4, 661.0)), "r")
    m.add(10, px((129.6, 688.8, 619.2, 807.9)), "l")
    m.add(11, px(TITLE_BLOCK), "t", dx=330)
    save_png(m.render(), out / "anat-feuille-fonction.png")


def sheet_channels(sch, out):
    """[5] INA241 - Phase Sensing: repeated channels (cropped on the circuit area)."""
    clip = (96, 108.5, 762, 686)
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-5.pdf", 170, clip)
    m = Marks(img)
    m.add(1, px((129.6, 111.6, 540.0, 129.6)), "l")
    m.add(2, px((540.0, 111.6, 756.0, 129.6)), "b")
    m.add(3, [px((133.2, 133.2, 147.6, 252.0)), px((133.2, 262.8, 147.6, 381.6)),
              px((133.2, 392.4, 147.6, 511.2)), px((133.2, 522.0, 147.6, 640.8))], "l")
    m.add(4, px(words_box(page, 150, 225, 330, 242)), "b")
    m.add(5, px((273.0, 150.0, 303.5, 160.0)), "t")        # global label SHUNT_U-
    m.add(6, px((392.0, 171.5, 413.5, 181.5)), "b")        # global label INA_U
    m.add(7, px((341.5, 212.0, 349.5, 228.0)), "l")        # R18 value 10kΩ in the body
    save_png(m.render(), out / "anat-voies.png")


def panels(sch, out):
    """Close-ups of the note panels, readable at full width."""
    p6 = sch / "OPEN_PHASE-schematic-6.pdf"
    pad = 3
    for name, pdf, r in [("panneau-description", p6, (766.8, 111.6, 1058.4, 203.3)),
                         ("panneau-design-note", p6, (766.8, 206.9, 1058.4, 302.9)),
                         ("panneau-layout-note", p6, (766.8, 408.8, 1058.4, 494.9)),
                         ("panneau-calculs", p6, (766.8, 498.5, 1058.4, 661.0)),
                         ("panneau-test-points", p6, (129.6, 688.8, 619.2, 807.9)),
                         ("encadre-alerte", p6, (133.2, 637.8, 439.4, 676.1))]:
        img, _, _ = pdf_page(pdf, 220, (r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad))
        save_png(img, out / f"{name}.png")


def title_block(sch, out):
    """The KDT title block, one badge per field."""
    clip = (TITLE_BLOCK[0] - 22, TITLE_BLOCK[1] - 4, TITLE_BLOCK[2] + 4, TITLE_BLOCK[3] + 4)
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-6.pdf", 260, clip)
    m = Marks(img)
    tb = TITLE_BLOCK
    m.add(1, px((tb[0] + 2, tb[1] + 2, 745, tb[3] - 2)), "tl_in", outline=False)
    fields = ["Comments:", "Company:", "Board Name:", "Project Name:", "Variant:", "Git Hash:",
              "Sheet Title:", "File Name:", "Designer:", "Date:", "Revision:",
              "Sheet Path:", "Reviewer:", "Size:", "Sheet:"]
    for i, f in enumerate(fields, start=2):
        x0, y0, x1, y1 = px(find(page, f, tb))
        m.add(i, (x0, y0, x1, y1), "l", outline=False)
    save_png(m.render(), out / "anat-cartouche.png")


def cover(sch, out):
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-1.pdf", 120)
    m = Marks(img)
    m.add(1, px(find(page, "PHASETRACKER", (60, 50, 600, 120))), "r")
    m.add(2, px(find(page, "Variant:", (60, 120, 400, 170))), "r")
    m.add(3, px((745.6, 63.6, 1095.8, 162.1)), "l")
    m.add(4, px((52, 178, 1146, 432)), "tl")
    m.add(5, px((64.8, 451.8, 262.8, 670)), "l")
    m.add(6, px((349.2, 451.8, 547.2, 670)), "l")
    m.add(7, px((626.4, 453.6, 1137.6, 619)), "tr")
    m.add(8, px(words_box(page, 600, 620, 1000, 675)), "r")
    m.add(9, px((75.6, 709.2, 558.0, 727.2)), "l")
    m.add(10, px((75.6, 732.6, 162.0, 790.2)), "b")
    m.add(11, px((372.6, 732.6, 459.0, 790.2)), "b")
    m.add(12, px((471.6, 732.6, 558.0, 790.2)), "b")
    m.add(13, px(TITLE_BLOCK), "l")
    save_png(m.render(), out / "anat-garde.png")


def block_diagram(sch, out):
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-2.pdf", 120)
    m = Marks(img)
    m.add(1, px((79.2, 111.6, 1137.6, 129.6)), "l")
    m.add(2, [px((85.0, 147.4, 209.8, 204.1)), px((255.1, 147.4, 391.2, 204.1)), px((255.1, 238.1, 391.2, 294.8))], "l")
    m.add(3, [px((85.0, 334.5, 209.8, 391.2)), px((255.1, 334.5, 391.2, 391.2)), px((255.1, 425.2, 391.2, 481.9))], "l")
    blue = [(447.9, 147.4, 606.6, 204.1), (652.0, 147.4, 799.4, 204.1), (447.9, 238.1, 606.6, 294.8),
            (652.0, 238.1, 799.4, 294.8), (447.9, 334.5, 606.6, 391.2), (652.0, 334.5, 799.4, 391.2),
            (447.9, 425.2, 606.6, 481.9), (652.0, 425.2, 799.4, 481.9)]
    m.add(4, [px(b) for b in blue], "b", dx=70)
    m.add(5, px((873.1, 138.9, 997.8, 490.4)), "tl")
    m.add(6, [px((175.7, 551.3, 311.8, 622.2)), px((413.9, 535.7, 589.6, 586.8)), px((413.9, 609.4, 589.6, 660.5))], "b")
    m.add(7, [px((85.0, 238.1, 209.8, 294.8)), px((1043.2, 252.3, 1133.9, 377.0))], "l")
    m.add(8, px((901.4, 500.4, 1133.9, 668)), "l")
    m.add(9, px(find(page, "POWER SUPPLY", (60, 500, 400, 560))), "r")
    m.add(10, px(find(page, "Kelvin sense", (380, 130, 460, 180))), "b")
    save_png(m.render(), out / "anat-block-diagram.png")


def architecture(sch, out):
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-3.pdf", 120)
    m = Marks(img)
    m.add(1, px(words_box(page, 400, 125, 800, 145)), "l")
    m.add(2, px((75.6, 192.2, 262.8, 210.2)), "l")
    m.add(3, px((73.0, 214.0, 262.8, 338.4)), "l")
    m.add(4, px(find(page, "Page 7", (200, 300, 270, 340))), "b")
    m.add(5, px((264.0, 252.0, 358.0, 316.0)), "t")
    m.add(6, px((547.2, 430.0, 790.0, 512.0)), "b")
    m.add(7, px((549.0, 250.0, 639.0, 316.0)), "t")
    m.add(8, px((834.0, 270.0, 926.0, 300.0)), "t")
    m.add(9, px((928.8, 192.2, 1116.0, 338.4)), "r")
    m.add(10, px((75.6, 563.0, 316.8, 660.0)), "l")
    m.add(11, px((360.0, 563.0, 648.0, 660.0)), "r")
    save_png(m.render(), out / "anat-architecture.png")


def sequencing(sch, out):
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-9.pdf", 120)
    m = Marks(img)
    m.add(1, px((129.6, 118.8, 428.4, 298.0)), "l")
    m.add(2, px((129.6, 468.0, 872.3, 580.0)), "l")
    m.add(3, px((885.6, 468.0, 1058.4, 579.5)), "r")
    m.add(4, px((129.6, 590.4, 1058.4, 680.4)), "l")
    m.add(5, px((129.6, 688.8, 428.4, 808.0)), "l")
    m.add(6, px((442.8, 688.8, 619.2, 807.9)), "b")
    save_png(m.render(), out / "anat-sequencing.png")


def revision(sch, out):
    """[10] Revision History, top-left corner: the first column is the [Unreleased] section."""
    img, px, page = pdf_page(sch / "OPEN_PHASE-schematic-10.pdf", 150, (60, 28, 700, 430))
    m = Marks(img)
    m.add(1, px((133.2, 111.6, 356.4, 129.6)), "l")
    m.add(2, px((133.2, 131.0, 356.4, 428.0)), "l")
    m.add(3, px((588.0, 111.6, 594.0, 200.0)), "r", outline=False)   # free column for the next tagged version
    save_png(m.render(), out / "anat-revision.png")


# ---------------------------------------------------------------- board renders

def board_holes(pcb_text):
    """Mounting hole centres (mm) read from the .kicad_pcb text."""
    out = []
    for m in re.finditer(r'\(footprint "[^"]*MountingHole[^"]*"(.*?)\(at ([-\d.]+) ([-\d.]+)', pcb_text, re.S):
        out.append((float(m.group(2)), float(m.group(3))))
    return out


def edge_box(pcb_text):
    xs, ys = [], []
    for m in re.finditer(r'\(gr_(?:line|arc|rect)\s*\(start ([-\d.]+) ([-\d.]+)\)(?:\s*\(mid [-\d.]+ [-\d.]+\))?\s*\(end ([-\d.]+) ([-\d.]+)\)(.*?)\(layer "Edge\.Cuts"\)', pcb_text, re.S):
        if "(layer" in m.group(5):
            continue
        xs += [float(m.group(1)), float(m.group(3))]
        ys += [float(m.group(2)), float(m.group(4))]
    return min(xs), min(ys), max(xs), max(ys)


def render_board(ref, cache):
    """Top and bottom raytraced renders (transparent background), cached."""
    cache.mkdir(parents=True, exist_ok=True)
    pcbs = sorted(ref.glob("*.kicad_pcb"))
    pcbs = [p for p in pcbs if not p.name.startswith("kibot_")]
    pcb = pcbs[0]
    outs = {s: cache / f"{s}.png" for s in ("top", "bottom")}
    if all(o.exists() for o in outs.values()):
        return pcb, outs
    work = Path(tempfile.mkdtemp(prefix="docimg_"))
    for f in ref.glob(pcb.stem + ".kicad_*"):
        shutil.copy2(f, work / f.name)
    if (ref / "lib" / "3d_models").exists():
        shutil.copytree(ref / "lib" / "3d_models", work / "lib" / "3d_models")
    cfg = work / "cfg"
    user_cfg = Path(os.environ.get("APPDATA", Path.home() / ".config")) / "kicad" / "10.0"
    if user_cfg.exists():
        shutil.copytree(user_cfg, cfg / "10.0")
    env = dict(os.environ, KICAD_CONFIG_HOME=str(cfg))
    procs = [subprocess.Popen([kicad_cli(), "pcb", "render", "--side", s, "-w", "4800", "-h", "5400", "--zoom", "0.85",
                               "--quality", "user", "--background", "transparent", "-o", str(o), str(work / pcb.name)],
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
             for s, o in outs.items()]
    for p in procs:
        p.wait()
    shutil.rmtree(work, ignore_errors=True)
    return pcb, outs


def calibrate(img, holes, edge, mirror):
    """Pixel = a + s * mm (x mirrored on the bottom view), fitted on the transparent hole centres.

    kicad-cli centres the board outline in the image; the first guess uses that, then each
    mounting hole is found as the transparent disc in a small window around its guess (a larger
    window would catch the background beyond the board edge)."""
    import numpy as np
    a = np.array(img.getchannel("A"))
    h, w = a.shape
    s0 = 44.72 * 0.85 * w / 3168
    cx, cy = (edge[0] + edge[2]) / 2, (edge[1] + edge[3]) / 2
    k = round(2.2 * s0)
    pts = []
    for x, y in holes:
        gx = round(w / 2 + (-(x - cx) if mirror else (x - cx)) * s0)
        gy = round(h / 2 + (y - cy) * s0)
        ys, xs = np.nonzero(a[gy - k:gy + k, gx - k:gx + k] < 10)
        pts.append((x, y, gx - k + xs.mean(), gy - k + ys.mean()))
    X = np.array([p[0] for p in pts]) * (-1 if mirror else 1)
    Y = np.array([p[1] for p in pts])
    PX = np.array([p[2] for p in pts])
    PY = np.array([p[3] for p in pts])
    sx, ax = np.polyfit(X, PX, 1)
    sy, ay = np.polyfit(Y, PY, 1)
    s = (sx + sy) / 2

    def to_px(xm, ym):
        return ax + s * (-xm if mirror else xm), ay + s * ym
    return to_px


def board_view(render, to_px, crop_mm, width, bg=(232, 236, 241)):
    """Board render on a flat background with a soft shadow, cropped to crop_mm and scaled to width."""
    x0, y0 = to_px(crop_mm[0], crop_mm[1])
    x1, y1 = to_px(crop_mm[2], crop_mm[3])
    box = (round(min(x0, x1)), round(min(y0, y1)), round(max(x0, x1)), round(max(y0, y1)))
    src = render.crop(box)
    base = Image.new("RGBA", src.size, bg + (255,))
    sh = Image.new("RGBA", src.size, (20, 28, 44, 0))
    sh.putalpha(src.getchannel("A").point(lambda v: int(v * 0.33)))
    sh = sh.filter(ImageFilter.GaussianBlur(max(2, src.width // 120)))
    off = max(1, src.width // 200)
    base.alpha_composite(sh, (off, off * 2))
    base.alpha_composite(src)
    k = width / src.width
    img = base.convert("RGB").resize((width, round(src.height * k)), Image.LANCZOS)

    def px(r):
        a = to_px(r[0], r[1])
        b = to_px(r[2], r[3])
        return ((min(a[0], b[0]) - box[0]) * k, (min(a[1], b[1]) - box[1]) * k,
                (max(a[0], b[0]) - box[0]) * k, (max(a[1], b[1]) - box[1]) * k)
    return img, px


def pcb_pictures(ref, cache, out):
    pcb, renders = render_board(ref, cache)
    text = pcb.read_text(encoding="utf-8")
    holes = board_holes(text)
    top = Image.open(renders["top"]).convert("RGBA")
    bot = Image.open(renders["bottom"]).convert("RGBA")
    edge = edge_box(text)
    tpx = calibrate(top, holes, edge, mirror=False)
    bpx = calibrate(bot, holes, edge, mirror=True)
    whole = (107.5, 22.5, 184.5, 104.0)

    img, px = board_view(bot, bpx, whole, 1600)
    m = Marks(img)
    m.add(1, px((116.5, 82.4, 123.7, 98.2)), "l")           # connector frame MOTOR IN
    m.add(2, px((120.3, 83.5, 122.9, 86.2)), "b")           # pin dot U
    m.add(3, px((119.0, 50.4, 135.6, 73.8)), "t", dx=40)    # J4 pin labels
    m.add(4, px((128.2, 47.5, 135.8, 50.4)), "t")           # TP pill +3.3V
    m.add(5, px((161.6, 67.8, 175.6, 73.4)), "b")           # BUSY / CONVST medallions
    m.add(6, px((145.4, 76.6, 151.9, 78.8)), "r")           # channel name
    m.add(7, px((145.8, 82.3, 151.2, 83.6)), "r")           # key values
    m.add(8, px((142.85, 74.1, 154.15, 102.0)), "l")        # INA241A4 column band
    m.add(9, px((154.6, 47.8, 175.8, 60.4)), "b")           # logos
    m.add(10, px((154.7, 74.9, 181.1, 78.3)), "b")          # gold band (bare GND copper)
    save_jpg(m.render(), out / "anat-pcb-dessous.jpg")

    img, px = board_view(top, tpx, whole, 1600)
    m = Marks(img)
    m.add(1, px((139.2, 25.3, 157.8, 33.7)), "b")           # version table
    m.add(2, px((138.4, 56.4, 148.5, 62.6)), "b")           # rail labels at the LEDs
    m.add(3, px((151.8, 47.5, 158.3, 72.7)), "r")           # FILTRE block, channel letters
    m.add(4, px((124.2, 60.3, 138.2, 75.4)), "b")           # LTC6655 block
    m.add(5, px((121.4, 68.2, 124.0, 70.8)), "b")           # J4 pin 1, square ring
    m.add(6, px((115.9, 42.7, 142.3, 46.1)), "t", dx=120)   # gold band
    m.add(7, px((115.9, 42.5, 122.9, 49.5)), "r")           # M3 mounting hole
    save_jpg(m.render(), out / "anat-pcb-dessus.jpg")

    # close-ups at the native render resolution (about 57 px/mm)
    img, px = board_view(top, tpx, (138.4, 24.6, 158.5, 34.5), 1200)
    m = Marks(img)
    m.add(1, px((139.3, 25.45, 157.65, 27.35)), "l")
    m.add(2, px((139.45, 27.35, 140.95, 33.5)), "b")
    m.add(3, px((139.3, 28.85, 157.65, 30.35)), "r")
    m.add(4, px((140.95, 27.35, 144.2, 33.5)), "b", outline=False)
    m.add(5, px((144.2, 27.35, 149.8, 33.5)), "b", outline=False)
    m.add(6, px((149.8, 27.35, 153.6, 33.5)), "b", outline=False)
    m.add(7, px((153.6, 27.35, 157.65, 33.5)), "b", outline=False)
    save_jpg(m.render(), out / "zoom-tableau-versions.jpg")

    img, px = board_view(bot, bpx, (118.2, 46.8, 137.0, 74.8), 1000)
    m = Marks(img)
    m.add(1, px((121.4, 68.2, 124.0, 70.8)), "b")           # pin 1: square ring
    m.add(2, px((119.0, 68.2, 121.4, 70.8)), "b")           # other pins: round ring
    m.add(3, px((129.55, 50.55, 135.4, 52.95)), "l")        # one label band
    m.add(4, px((123.7, 58.1, 132.2, 60.6)), "l")           # two names per row
    m.add(5, px((128.2, 47.5, 135.8, 50.4)), "t")           # TP pill
    save_jpg(m.render(), out / "zoom-j4-tp.jpg")

    img, px = board_view(bot, bpx, (158.5, 60.5, 177.5, 75.5), 1000)
    m = Marks(img)
    m.add(1, px((169.6, 64.75, 176.2, 67.35)), "l")         # pill around TP2 GND
    m.add(2, px((161.6, 67.8, 175.6, 73.4)), "b")           # medallions BUSY / CONVST
    m.add(3, px((171.7, 68.35, 173.4, 70.05)), "r")         # the 1.5 mm pad itself
    save_jpg(m.render(), out / "zoom-medaillons.jpg")

    img, px = board_view(bot, bpx, (115.6, 81.0, 124.8, 99.6), 600)
    m = Marks(img)
    m.add(1, px((116.6, 82.5, 119.7, 98.1)), "r")           # title band along the edge
    m.add(2, px((120.3, 83.5, 122.9, 86.2)), "l")           # pin dot
    m.add(3, px((116.6, 82.5, 123.6, 98.1)), "tl", outline=False)  # rounded frame
    save_jpg(m.render(), out / "zoom-cartouche-connecteur.jpg")

    img, px = board_view(bot, bpx, (142.0, 73.5, 155.0, 87.2), 900)
    m = Marks(img)
    m.add(1, px((142.85, 74.1, 154.15, 77.4)), "t")
    m.add(2, px((145.4, 76.6, 151.9, 78.8)), "r")
    m.add(3, px((145.8, 82.3, 151.2, 83.6)), "b")
    save_jpg(m.render(), out / "zoom-voie.jpg")


# ---------------------------------------------------------------- palette and demo pages

SCH_PALETTE = [
    ("BLOC FONCTIONNEL · TITRE · ONGLET", (162, 22, 34), None, "162 22 34"),
    ("DESCRIPTION", (0, 105, 120), (230, 243, 245), "0 105 120 / 230 243 245"),
    ("DESIGN NOTE · SUJET", (205, 100, 0), (253, 241, 226), "205 100 0 / 253 241 226"),
    ("LAYOUT NOTE", (0, 82, 165), (228, 238, 250), "0 82 165 / 228 238 250"),
    ("CALCULS & BUDGET", (46, 125, 50), (232, 245, 233), "46 125 50 / 232 245 233"),
    ("TEST POINTS", (106, 27, 154), (243, 232, 246), "106 27 154 / 243 232 246"),
    ("SÉQUENCE CÔTÉ HÔTE", (55, 71, 79), (236, 239, 241), "55 71 79 / 236 239 241"),
    ("LEGEND · DOCUMENT INDEX", (70, 70, 70), None, "70 70 70"),
]
NET_PALETTE = [
    ("+3.3V", (255, 220, 0)), ("+6V", (255, 140, 0)), ("+5VA", (230, 50, 50)), ("+2.5VA", (40, 200, 90)),
    ("GND", (60, 120, 230)), ("GND1", (150, 80, 230)),
    ("IN-U", (255, 110, 200)), ("OUT-U", (180, 40, 130)), ("IN-V", (0, 220, 230)), ("OUT-V", (0, 135, 150)),
    ("IN-W", (180, 240, 80)), ("OUT-W", (105, 155, 35)), ("IN-B", (255, 190, 140)), ("OUT-B", (195, 115, 65)),
]


def palettes(out):
    w, row, gap = 1400, 64, 14
    img = Image.new("RGB", (w, 40 + len(SCH_PALETTE) * (row + gap)), WHITE)
    d = ImageDraw.Draw(img)
    fb, fr, fs = font(24), font(22, bold=False), font(19, bold=False)
    y = 20
    for name, band, body, code in SCH_PALETTE:
        d.rectangle([20, y, 560, y + row], fill=band)
        d.text((38, y + row / 2), name, fill=WHITE, font=fb, anchor="lm")
        if body:
            d.rectangle([560, y, 1080, y + row], fill=body)
            d.text((580, y + row / 2), "Corps du panneau, Arial 1.27 noir", fill=(110, 90, 120) if name == "TEST POINTS" else (0, 0, 0), font=fr, anchor="lm")
        d.text((1100, y + row / 2), code, fill=(70, 70, 70), font=fs, anchor="lm")
        y += row + gap
    save_png(img, out / "palette-schema.png")

    cols, cw, ch = 7, 190, 112
    rows = (len(NET_PALETTE) + cols - 1) // cols
    img = Image.new("RGB", (40 + cols * cw, 40 + rows * ch), WHITE)
    d = ImageDraw.Draw(img)
    for i, (name, c) in enumerate(NET_PALETTE):
        x, y = 20 + (i % cols) * cw, 20 + (i // cols) * ch
        d.rounded_rectangle([x, y, x + cw - 16, y + 56], radius=8, fill=c)
        d.text((x + 4, y + 64), name, fill=(0, 0, 0), font=font(22), anchor="lt")
        d.text((x + 4, y + 90), " ".join(map(str, c)), fill=(90, 90, 90), font=font(17, bold=False), anchor="lt")
    save_png(img, out / "palette-nets.png")


DEMO_CAPTIONS = ["1 · Page de garde", "2 · Block Diagram", "3 · Project Architecture", "4 · Circuit principal",
                 "5 · Front-end", "6 · Power Supply - Analog Rails", "7 · Connectors", "8 · Holes - Fiducials",
                 "9 · Power - Sequencing", "10 · Revision History"]


def demo_pages(demo, out):
    pro = sorted(demo.glob("*.kicad_pro"))[0]
    tmp = Path(tempfile.mkdtemp(prefix="docdemo_"))
    pdf = tmp / "demo.pdf"
    subprocess.run([kicad_cli(), "sch", "export", "pdf", "-o", str(pdf), str(pro.with_suffix(".kicad_sch"))],
                   check=True, stdout=subprocess.DEVNULL)
    doc = pymupdf.open(pdf)
    cols, tw, cap = 2, 1000, 46
    th = round(tw * 297 / 420)
    rows = (doc.page_count + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 24, rows * (th + cap) + (rows + 1) * 24), (232, 236, 241))
    d = ImageDraw.Draw(sheet)
    f = font(28)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=round(1.5 * tw / (page.rect.width / 72)))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).resize((tw, th), Image.LANCZOS)
        x = 24 + (i % cols) * (tw + 24)
        y = 24 + (i // cols) * (th + cap + 24)
        d.text((x, y + cap / 2 - 2), DEMO_CAPTIONS[i] if i < len(DEMO_CAPTIONS) else str(i + 1), fill=(30, 30, 30), font=f, anchor="lm")
        sheet.paste(im, (x, y + cap))
        d.rectangle([x - 1, y + cap - 1, x + tw, y + cap + th], outline=(190, 196, 204))
    save_png(sheet, out / "squelette-pages.png")
    # Page 4 alone, for the README header: the house layout of a functional sheet, nothing filled in.
    page = doc[3]
    pix = page.get_pixmap(dpi=round(1820 / (page.rect.width / 72)))
    save_png(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), out / "squelette-feuille.png")
    shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", type=Path, required=True, help="OPEN_PHASE folder (Schematic/*.pdf made by its CI, .kicad_pcb)")
    ap.add_argument("--demo", type=Path, help="project freshly made by new_project.py (for squelette-pages.png)")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "docs" / "images")
    ap.add_argument("--cache", type=Path, default=Path(tempfile.gettempdir()) / "kicad-kibot-docimg")
    ap.add_argument("--only", help="comma-separated subset: sheets,pcb,palette,demo")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(",")) if a.only else {"sheets", "pcb", "palette", "demo"}
    sch = a.ref / "Schematic"
    if "sheets" in only:
        for fn in (sheet_function, sheet_channels, panels, title_block, cover, block_diagram, architecture, sequencing, revision):
            fn(sch, a.out)
    if "palette" in only:
        palettes(a.out)
    if "pcb" in only:
        pcb_pictures(a.ref, a.cache, a.out)
    if "demo" in only and a.demo:
        demo_pages(a.demo, a.out)


if __name__ == "__main__":
    main()
