#!/usr/bin/env python3
"""House style for KiCad 10 schematic sheets (OPEN_PHASE / OPEN_WEIGHT / OPEN_TEMP look).

Commands
  palette                         print the colour palette and what each colour is for
  audit SHEET...                  check sheets against the style, print one line per finding
  scaffold SHEET -o OUT           add the notes column (DESCRIPTION, DESIGN NOTE, LAYOUT NOTE,
                                  CALCULS & BUDGET) and the TEST POINTS panel, set paper A3;
                                  --lang en writes the English panel names and placeholders
  band SHEET -o OUT --x --y --w --text "..." [--kind block]
                                  add one header band (block title, or a panel title)
  tab SHEET -o OUT --x --y1 --y2 --label "VOIE 1" [--caption "Voie 1 · ..."]
                                  add a vertical red side tab for a repeated channel

Writing commands never touch the input file unless OUT is the same path (use --in-place).
Line endings (CRLF or LF) are kept. Every new item gets a fresh UUID.
Check the result with sch_preview.py (PDF -> PNG) before showing it to the user.
"""
import argparse
import re
import sys
import uuid
from pathlib import Path

# ---------------------------------------------------------------------------------------
# Palette (RGB). Taken from the OPEN_PHASE, OPEN_WEIGHT and OPEN_TEMP sheets, 2026-12.
# ---------------------------------------------------------------------------------------
PALETTE = {
    # Panel headers (white Arial 1.8 bold) and their bodies (Arial 1.27)
    "block":       ((162, 22, 34), None, "Bandeau de bloc fonctionnel, titre de page, onglet de voie"),
    "description": ((0, 105, 120), (230, 243, 245), "DESCRIPTION : ce que fait la feuille"),
    "design":      ((205, 100, 0), (253, 241, 226), "DESIGN NOTE · SUJET : pourquoi chaque choix"),
    "layout":      ((0, 82, 165), (228, 238, 250), "LAYOUT NOTE : consignes de routage/placement"),
    "calc":        ((46, 125, 50), (232, 245, 233), "CALCULS & BUDGET : formules avec les vraies valeurs"),
    "tp":          ((106, 27, 154), (243, 232, 246), "TEST POINTS : panneau en bas à gauche"),
    "host_seq":    ((55, 71, 79), (236, 239, 241), "SÉQUENCE CÔTÉ HÔTE (page Power - Sequencing)"),
    "legend":      ((70, 70, 70), None, "LEGEND / DOCUMENT INDEX (Project Architecture)"),
    "external":    ((120, 120, 120), None, "Bloc externe / mécanique (Project Architecture)"),
    # Project Architecture categories
    "arch_conn":   ((74, 155, 203), None, "Architecture : connecteurs de puissance / interface"),
    "arch_afe":    ((21, 128, 61), None, "Architecture : front-end analogique"),
    "arch_daq":    ((111, 84, 181), None, "Architecture : acquisition (ADC, MCU)"),
    "arch_power":  ((176, 64, 102), None, "Architecture : alimentation"),
}
TP_BODY_TEXT = (110, 90, 120)
CAPTION_GREY = (105, 105, 105)
FRAME_GREY = (200, 200, 200)
WARNING_RED = (255, 0, 0)

# Other fills seen on the reference documentation pages (Block Diagram, cover notes,
# Power - Sequencing). Allowed by the audit.
EXTRA_FILLS = {
    (74, 153, 204), (175, 67, 103), (122, 82, 170), (255, 224, 128), (26, 150, 30),
    (26, 179, 18), (230, 126, 34), (250, 232, 232), (250, 220, 220), (225, 232, 240),
    (255, 255, 255),
    (235, 235, 235),  # header row and pin numbers of a table (Connectors, Power - Sequencing)
}

# Standard A3 layout (mm), as on OPEN_PHASE "Power Supply - Analog Rails".
A3 = {
    "area_x": 45.72, "area_y": 39.37, "area_x2": 266.7,   # functional blocks
    "col_x": 270.51, "col_y": 39.37, "col_w": 102.87,     # notes column
    "tp_x": 45.72, "tp_y": 243.0, "tp_w": 172.72, "tp_h": 35.65,  # test points panel
    "band_h": 6.35, "gap": 1.27,
}

# Panel names by language. One board = one language (audit reports a mix).
CALC_LABEL = {"fr": "CALCULS & BUDGET", "en": "CALCULATIONS & BUDGET"}
FUNCTION_PANELS = ("DESCRIPTION", "DESIGN NOTE", "LAYOUT NOTE", tuple(CALC_LABEL.values()), "TEST POINTS")
DOC_SHEET_HINTS = ("block diagram", "project architecture", "power - sequencing", "revision history")


# ---------------------------------------------------------------------------------------
# S-expression builders (KiCad 10 schematic format, tab indented)
# ---------------------------------------------------------------------------------------
def q(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def rgb(c, a=1):
    return f"{c[0]} {c[1]} {c[2]} {a}"


def num(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s != "-0" else "0"


def text_box(text, x, y, w, h, *, fill=None, size=1.27, bold=False, color=(0, 0, 0),
             justify="left top", margins=1.3525, stroke_w=-0.0001, stroke_color=None, face="Arial"):
    stroke = f"\t\t(stroke\n\t\t\t(width {num(stroke_w)})\n\t\t\t(type solid)\n"
    if stroke_color:
        stroke += f"\t\t\t(color {rgb(stroke_color)})\n"
    stroke += "\t\t)\n"
    if fill:
        fill_s = f"\t\t(fill\n\t\t\t(type color)\n\t\t\t(color {rgb(fill)})\n\t\t)\n"
    else:
        fill_s = "\t\t(fill\n\t\t\t(type none)\n\t\t)\n"
    font = f"\t\t\t(font\n\t\t\t\t(face {q(face)})\n\t\t\t\t(size {num(size)} {num(size)})\n"
    if bold:
        font += f"\t\t\t\t(thickness {num(size * 0.2)})\n\t\t\t\t(bold yes)\n"
    font += f"\t\t\t\t(color {rgb(color)})\n\t\t\t)\n"
    return (f"\t(text_box {q(text)}\n\t\t(exclude_from_sim no)\n\t\t(at {num(x)} {num(y)} 0)\n"
            f"\t\t(size {num(w)} {num(h)})\n\t\t(margins {num(margins)} {num(margins)} {num(margins)} {num(margins)})\n"
            f"{stroke}{fill_s}\t\t(effects\n{font}\t\t\t(justify {justify})\n\t\t)\n"
            f"\t\t(uuid {q(str(uuid.uuid4()))})\n\t)\n")


def rectangle(x1, y1, x2, y2, *, fill=None, stroke_w=-0.0001, stroke_color=None):
    stroke = f"\t\t(stroke\n\t\t\t(width {num(stroke_w)})\n\t\t\t(type solid)\n"
    if stroke_color:
        stroke += f"\t\t\t(color {rgb(stroke_color)})\n"
    stroke += "\t\t)\n"
    fill_s = (f"\t\t(fill\n\t\t\t(type color)\n\t\t\t(color {rgb(fill)})\n\t\t)\n" if fill
              else "\t\t(fill\n\t\t\t(type none)\n\t\t)\n")
    return (f"\t(rectangle\n\t\t(start {num(x1)} {num(y1)})\n\t\t(end {num(x2)} {num(y2)})\n"
            f"{stroke}{fill_s}\t\t(uuid {q(str(uuid.uuid4()))})\n\t)\n")


def text(t, x, y, *, angle=0, size=1.27, bold=False, color=(0, 0, 0), justify="left bottom"):
    font = f"\t\t\t(font\n\t\t\t\t(face \"Arial\")\n\t\t\t\t(size {num(size)} {num(size)})\n"
    if bold:
        font += f"\t\t\t\t(thickness {num(size * 0.2)})\n\t\t\t\t(bold yes)\n"
    font += f"\t\t\t\t(color {rgb(color)})\n\t\t\t)\n"
    just = f"\t\t\t(justify {justify})\n" if justify else ""
    return (f"\t(text {q(t)}\n\t\t(exclude_from_sim no)\n\t\t(at {num(x)} {num(y)} {num(angle)})\n"
            f"\t\t(effects\n{font}{just}\t\t)\n\t\t(uuid {q(str(uuid.uuid4()))})\n\t)\n")


def band(label, x, y, w, kind="block"):
    """Header band: 6.35 mm high, white Arial 1.8 bold on the kind's colour."""
    return text_box(label, x, y, w, A3["band_h"], fill=PALETTE[kind][0], size=1.8, bold=True,
                    color=(255, 255, 255), justify="left", margins=1.6)


def panel(kind, label, x, y, w, body_h, body):
    head, body_fill, _ = PALETTE[kind]
    color = TP_BODY_TEXT if kind == "tp" else (0, 0, 0)
    return (band(label, x, y, w, kind)
            + text_box(body, x, y + A3["band_h"], w, body_h, fill=body_fill, color=color))


def channel_tab(x, y1, y2, label, caption=None):
    """Vertical red tab (5.07 mm wide) with a rotated white label, as on INA241 - Phase Sensing."""
    out = rectangle(x, y1, x + 5.07, y2, fill=PALETTE["block"][0])
    out += text(label, x + 2.535, (y1 + y2) / 2, angle=90, size=2, bold=True,
                color=(255, 255, 255), justify=None)
    if caption:
        out += text(caption, x + 8.88, y2 - 6.35, color=CAPTION_GREY)
    return out


# ---------------------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------------------
def read_sheet(path):
    raw = Path(path).read_bytes()
    crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def write_sheet(path, src, crlf):
    if crlf:
        src = src.replace("\n", "\r\n")
    Path(path).write_bytes(src.encode("utf-8"))


def insert_items(src, items):
    """Insert top-level items before sheet_instances / embedded_fonts, else before the last ')'."""
    for anchor in ("\n\t(sheet_instances", "\n\t(embedded_fonts"):
        i = src.find(anchor)
        if i >= 0:
            return src[:i + 1] + items + src[i + 1:]
    j = src.rstrip().rfind(")")
    return src[:j] + items + src[j:]


def set_a3(src):
    return re.sub(r'\(paper "[^"]*"\)', '(paper "A3")', src, count=1)


def blocks(src, head):
    for m in re.finditer(r"^\t\(" + head + r"\b", src, re.M):
        i = m.start() + 1
        depth, j, in_str = 0, i, False
        while j < len(src):
            c = src[j]
            if in_str:
                if c == "\\":
                    j += 2
                    continue
                if c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    yield src[i:j + 1]
                    break
            j += 1


def first(rx, s, default=None):
    m = re.search(rx, s, re.S)
    return m.group(1) if m else default


# ---------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------
def cmd_palette(_):
    for k, (head, body, use) in PALETTE.items():
        b = f"  corps {body}" if body else ""
        print(f"{k:12} bandeau {head}{b}   {use}")
    print(f"{'tp texte':12} {TP_BODY_TEXT}   texte du panneau TEST POINTS")
    print(f"{'légende':12} {CAPTION_GREY}   légendes grises sous un canal (Arial 1.27)")
    print(f"{'cadre':12} {FRAME_GREY}   cadre des blocs (rectangle, trait 1)")
    print(f"{'alerte':12} {WARNING_RED}   encadré d'alerte (trait 0.8, fond blanc)")


def is_doc_sheet(path, src):
    name = Path(path).stem.lower()
    if any(h in name for h in DOC_SHEET_HINTS):
        return True
    return "(sheet_instances" in src and "${SHEET_NAME_1}" in src  # root / cover page


def cmd_audit(args):
    allowed = {c for v in PALETTE.values() for c in v[:2] if c} | EXTRA_FILLS | {TP_BODY_TEXT}
    total = 0
    langs = {}
    for path in args.sheets:
        src, _ = read_sheet(path)
        name = Path(path).name
        findings = []
        paper = first(r'\(paper "([^"]+)"', src, "?")
        if paper != "A3":
            findings.append(f"format {paper} : toutes les feuilles sont en A3")
        if "${TITLE}" not in src and "${SHEET_NAME_1}" not in src:
            findings.append('pas de titre "[${#}] ${TITLE}" (Times New Roman 8 gras, rouge 162 22 34)')
        headers = []
        for b in blocks(src, "text_box"):
            t = first(r'^\(text_box "((?:[^"\\]|\\.)*)"', b, "")
            fm = re.search(r"\(fill\s*\(type color\)\s*\(color (\d+) (\d+) (\d+)", b)
            if fm:
                c = tuple(int(v) for v in fm.groups())
                if c not in allowed:
                    findings.append(f"couleur hors palette {c} : {t[:40]!r}")
            face = first(r'\(face "([^"]+)"', b)
            if face and face not in ("Arial", "Times New Roman"):
                findings.append(f"police {face} : {t[:40]!r} (Arial pour le contenu)")
            if first(r"\(size [\d.]+ ([\d.]+)\)", b) == "6.35":
                headers.append(t)
                letters = [ch for ch in t if ch.isalpha()]
                if "${" not in t and letters and sum(ch.islower() for ch in letters) > len(letters) / 2:
                    findings.append(f"bandeau en minuscules : {t!r} (titres de bandeau en MAJUSCULES)")
        for lang, label in CALC_LABEL.items():
            if any(h.startswith(label) for h in headers):
                langs.setdefault(lang, []).append(name)
        if not is_doc_sheet(path, src):
            for p in FUNCTION_PANELS:
                if not any(h.startswith(p) for h in headers):
                    findings.append(f"panneau manquant : {p if isinstance(p, str) else ' / '.join(p)}")
        for f in findings:
            print(f"{name}: {f}")
        if not findings:
            print(f"{name}: OK")
        total += len(findings)
    if len(langs) > 1:
        print("langues mélangées : " + " ; ".join(f"{k} = {', '.join(v)}" for k, v in sorted(langs.items())))
        total += 1
    return 1 if total else 0


PLACEHOLDER = {
    "description": "À remplir : ce que fait la feuille, la chaîne du signal ou de l'alimentation "
                   "(ex. entrée → étage 1 → étage 2 → sorties), les références principales et où vont les sorties.",
    "design": "• À remplir : pourquoi chaque choix (référence, valeur, broche tirée haut/bas), "
              "avec la page et le tableau de la fiche technique.\n• Une puce par décision.",
    "layout": "• À remplir : boucles à garder courtes, plans, Kelvin, découplage au plus près, "
              "zones à garder libres.",
    "calc": "Bloc\n   Formule = valeurs du schéma = résultat avec unité\n\nBudget\n   Courant par rail, "
            "pertes, marges (sources : simulation, fiche technique)",
    "tp": "Pastilles de test CMS Ø1,5 mm (TestPoint_Pad_D1.5mm). Un TP par rail et par signal utile "
          "à la mise en route. Placer les symboles TP ici, avec leur net.",
}
PLACEHOLDER_EN = {
    "description": "To do: what the sheet does, the signal or supply chain "
                   "(e.g. input → stage 1 → stage 2 → outputs), the main references and where the outputs go.",
    "design": "• To do: the reason for each choice (part, value, pin pulled up or down), "
              "with the page and the table of the datasheet.\n• One bullet for each decision.",
    "layout": "• To do: loops to keep short, planes, Kelvin connections, decoupling near the pins, "
              "areas to keep clear.",
    "calc": "Block\n   Formula = values from the schematic = result with its unit\n\nBudget\n   Current for each "
            "rail, losses, margins (sources: simulation, datasheet)",
    "tp": "The test points are SMD pads Ø1.5 mm (TestPoint_Pad_D1.5mm). One TP for each rail and for each signal "
          "that the first power-up needs. Put the TP symbols here, with their net.",
}


def cmd_scaffold(args):
    src, crlf = read_sheet(args.sheet)
    if "DESCRIPTION" in src and not args.force:
        sys.exit(f"{args.sheet}: already has a DESCRIPTION panel (use --force to add another set)")
    x, y, w = args.x, args.y, args.w
    items, cur = "", y
    texts = PLACEHOLDER_EN if args.lang == "en" else PLACEHOLDER
    topic = args.topic or ("TOPIC" if args.lang == "en" else "SUJET")
    for kind, label, h in (("description", "DESCRIPTION", 26), ("design", f"DESIGN NOTE · {topic}", 27.5),
                           ("layout", "LAYOUT NOTE", 24), ("calc", CALC_LABEL[args.lang], 40)):
        items += panel(kind, label, x, cur, w, h, texts[kind])
        cur += A3["band_h"] + h + A3["gap"]
    if not args.no_tp:
        items += panel("tp", "TEST POINTS", A3["tp_x"], A3["tp_y"], A3["tp_w"], A3["tp_h"], texts["tp"])
    if args.frame:
        items += rectangle(A3["area_x"], A3["area_y"], A3["area_x2"], 240.03, stroke_w=1, stroke_color=FRAME_GREY)
    if args.block:
        items += band(args.block, A3["area_x"], A3["area_y"], A3["area_x2"] - A3["area_x"])
    out = set_a3(src) if not args.keep_paper else src
    write_sheet(args.out, insert_items(out, items), crlf)
    print(f"wrote {args.out}: notes column at x {x}, y {y}..{cur:.2f}"
          + ("" if args.no_tp else ", TEST POINTS panel") + (", paper A3" if not args.keep_paper else ""))


def cmd_band(args):
    src, crlf = read_sheet(args.sheet)
    write_sheet(args.out, insert_items(src, band(args.text, args.x, args.y, args.w, args.kind)), crlf)
    print(f"wrote {args.out}")


def cmd_tab(args):
    src, crlf = read_sheet(args.sheet)
    write_sheet(args.out, insert_items(src, channel_tab(args.x, args.y1, args.y2, args.label, args.caption)), crlf)
    print(f"wrote {args.out}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("palette")
    a = sub.add_parser("audit")
    a.add_argument("sheets", nargs="+")

    def out_args(p):
        p.add_argument("sheet")
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("-o", "--out")
        g.add_argument("--in-place", action="store_true")

    s = sub.add_parser("scaffold")
    out_args(s)
    s.add_argument("--x", type=float, default=A3["col_x"])
    s.add_argument("--y", type=float, default=A3["col_y"])
    s.add_argument("--w", type=float, default=A3["col_w"])
    s.add_argument("--topic", help="suffix of the DESIGN NOTE band (default SUJET, TOPIC with --lang en)")
    s.add_argument("--lang", default="fr", choices=sorted(CALC_LABEL), help="language of the panels (one per board)")
    s.add_argument("--block", help="also add a red block band across the function area")
    s.add_argument("--frame", action="store_true", help="also add the grey frame of the function area")
    s.add_argument("--no-tp", action="store_true")
    s.add_argument("--keep-paper", action="store_true")
    s.add_argument("--force", action="store_true")
    b = sub.add_parser("band")
    out_args(b)
    for k in ("x", "y", "w"):
        b.add_argument(f"--{k}", type=float, required=True)
    b.add_argument("--text", required=True)
    b.add_argument("--kind", default="block", choices=sorted(PALETTE))
    t = sub.add_parser("tab")
    out_args(t)
    for k in ("x", "y1", "y2"):
        t.add_argument(f"--{k}", type=float, required=True)
    t.add_argument("--label", required=True)
    t.add_argument("--caption")
    args = ap.parse_args()
    if getattr(args, "in_place", False):
        args.out = args.sheet
    rc = {"palette": cmd_palette, "audit": cmd_audit, "scaffold": cmd_scaffold,
          "band": cmd_band, "tab": cmd_tab}[args.cmd](args)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
