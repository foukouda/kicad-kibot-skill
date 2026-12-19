#!/usr/bin/env python3
"""Drawn silkscreen blocks (white shapes with the text cut out) and their collisions. Run it with KiCad's own Python.

Usage
  <KiCad>/bin/python serigraphie.py cartouche COPY.kicad_pcb --nom OPEN --nom WEIGHT --ligne AD7190 --ligne "24 BITS"
                     --ligne V2.0 --x 159.75 --y 82.2 --largeur 11.6 [--dessous] [--police "Arial Black"]
  <KiCad>/bin/python serigraphie.py controle BOARD.kicad_pcb [--groupe "Nom carte"] [--sauf H5]

"cartouche" replaces the group "Nom carte" of a COPY of the board; the last line is the version of the board.
x, y: top left corner in board coordinates (mm). On the back, the block is mirrored in place. Then bring the change
into the original with: pcb_blocs.py coller ORIGINAL COPY OUT --couches F.SilkS
"controle" checks the drawings of one group, or all of them, against bare copper, parts and their silkscreen.
Exit code 1 on a collision. The letters are polygons: nobody needs the font afterwards.
"""
import argparse
import sys
from pathlib import Path

import wx
wx.Log.SetActiveTarget(wx.LogStderr())
import pcbnew  # noqa: E402

MM, TO, IN = pcbnew.FromMM, pcbnew.ToMM, pcbnew.ERROR_INSIDE
ERR = MM(0.004)
V = pcbnew.VECTOR2I


def group_name(item):
    g = item.GetParentGroup()
    return g.GetName() if g else None


class Dessin:
    """Shapes on one silkscreen layer: build them with box() and text(), cut() one into another, then put() them."""

    def __init__(self, board, back=False, font="Arial Black"):
        self.b, self.font, self.new = board, font, []
        self.layer = pcbnew.B_SilkS if back else pcbnew.F_SilkS

    def box(self, x0, y0, x1, y1, r=0.0):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_RECT)
        s.SetStart(V(MM(x0 + r), MM(y0 + r)))
        s.SetEnd(V(MM(x1 - r), MM(y1 - r)))
        s.SetFilled(True)
        s.SetWidth(MM(2 * r))
        q = pcbnew.SHAPE_POLY_SET()
        s.TransformShapeToPolygon(q, self.layer, 0, ERR, IN)
        q.Simplify()
        return q

    def text(self, t, cx, cy, h=1.0, wmax=None):
        """Outline of a text centred on cx, cy (mm); a text wider than wmax is narrowed."""
        d = pcbnew.PCB_TEXT(self.b)
        d.SetText(t)
        d.SetFontProp(self.font)
        d.SetLayer(self.layer)
        w = h
        for _ in range(2):
            d.SetTextSize(V(MM(w), MM(h)))
            q = pcbnew.SHAPE_POLY_SET()
            d.TransformTextToPolySet(q, 0, ERR, IN)
            q.Simplify()
            real = TO(q.BBox().GetWidth())
            if not wmax or real <= wmax:
                break
            w = h * wmax / real
        c = q.BBox().GetCenter()
        q.Move(V(MM(cx) - c.x, MM(cy) - c.y))
        return q

    @staticmethod
    def cut(a, *holes):
        for q in holes:
            a.BooleanSubtract(q)
        return a

    def group(self, name):
        g = pcbnew.PCB_GROUP(self.b)
        g.SetName(name)
        self.b.Add(g)
        return g

    def put(self, q, group, axis=None):
        """Add the shape. axis: x (mm) of the mirror line, for the back of the board."""
        q.Simplify()
        for k in range(q.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET()
            one.AddOutline(q.Outline(k))
            for h in range(q.HoleCount(k)):
                one.AddHole(q.Hole(k, h), 0)
            one.Fracture()
            if axis is not None:
                one.Mirror(V(MM(axis), 0), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_POLY)
            s.SetPolyShape(one)
            s.SetLayer(self.layer)
            s.SetFilled(True)
            s.SetWidth(0)
            self.b.Add(s)
            group.AddItem(s)
            self.new.append(s)


def installed(font):
    """KiCad replaces a missing font without a word: ask the system first."""
    e = wx.FontEnumerator()
    e.EnumerateFacenames()
    return font.lower() in (f.lower() for f in e.GetFacenames())


def obstacles(board, back, skip):
    """What a drawing may not touch: (kind, name, polygon, clearance in mm)."""
    mask, silk, yard = ((pcbnew.B_Mask, pcbnew.B_SilkS, pcbnew.B_CrtYd) if back else
                        (pcbnew.F_Mask, pcbnew.F_SilkS, pcbnew.F_CrtYd))
    out, bare = [], pcbnew.SHAPE_POLY_SET()
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(mask):
                q = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(q, mask, p.GetSolderMaskExpansion(mask), ERR, IN)
                out.append(("pad", f"{f.GetReference()}.{p.GetNumber()}", q, 0.15))
        if f.GetReference() in skip:
            continue
        if f.IsFlipped() == back:
            out.append(("part", f.GetReference(), pcbnew.SHAPE_POLY_SET(f.GetCourtyard(yard)), 0))
        q = pcbnew.SHAPE_POLY_SET()
        for g in f.GraphicalItems():
            if g.GetLayer() == silk:
                g.TransformShapeToPolygon(q, silk, 0, ERR, IN)
        out.append(("silkscreen of", f.GetReference(), q, 0.1))
    for d in board.GetDrawings():
        if d.GetLayer() == mask:
            d.TransformShapeToPolygon(bare, mask, 0, ERR, IN)
    for z in board.Zones():
        if z.IsOnLayer(mask) and not z.GetIsRuleArea():
            bare.Append(z.GetFilledPolysList(mask))
    out.append(("bare copper", "", bare, 0.15))
    return out


def check(board, items, back, skip=()):
    """Print the collisions of these drawings and return how many there are."""
    layer = pcbnew.B_SilkS if back else pcbnew.F_SilkS
    mine = pcbnew.SHAPE_POLY_SET()
    for s in items:
        s.TransformShapeToPolygon(mine, layer, 0, ERR, IN)
    mine.Simplify()
    edge = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(edge, False)
    out = pcbnew.SHAPE_POLY_SET(mine)
    out.BooleanSubtract(edge)
    hits = [("outside the board", "", out)]
    for k, name, q, gap in obstacles(board, back, skip):
        if not q.OutlineCount():
            continue
        q.Simplify()
        if gap:
            q.Inflate(MM(gap), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
        q.BooleanIntersection(mine)
        hits.append((k, name, q))
    n = 0
    for k, name, q in hits:
        if q.Area() > MM(0.02) ** 2:
            c = q.BBox().GetCenter()
            print(f"COLLISION {k} {name} near ({TO(c.x):.2f}, {TO(c.y):.2f})")
            n += 1
    return n


def cartouche(a, board):
    d = Dessin(board, a.dessous, a.police)
    old = [g for g in board.Groups() if g.GetName() == "Nom carte"]
    dead = [s for s in board.GetDrawings() if group_name(s) == "Nom carte"]
    if {s.GetLayer() for s in dead} - {d.layer}:
        sys.exit('the group "Nom carte" also holds drawings on another layer')
    x0, y0, w, rim = a.x, a.y, a.largeur, 0.3
    c, win = x0 + w / 2, y0 + 0.55 + 2.15 * len(a.nom)
    bottom = win + 0.85 + 1.65 * len(a.ligne)
    body = d.cut(d.box(x0, y0, x0 + w, bottom, 0.8), d.box(x0 + rim, win, x0 + w - rim, bottom - rim, 0.55),
                 *(d.text(t, c, y0 + 1.35 + 2.15 * i, 1.6, w - 1.4) for i, t in enumerate(a.nom)))
    g, axis = d.group("Nom carte"), c if a.dessous else None
    d.put(body, g, axis)
    for i, t in enumerate(a.ligne):
        d.put(d.text(t, c, win + 1.1 + 1.65 * i, 1.0, w - 1.4), g, axis)
    n = check(board, d.new, a.dessous)
    for s in dead + old:                 # removed last: KiCad's Python loses track of items removed earlier
        board.Remove(s)
    pcbnew.SaveBoard(a.carte, board)
    print(f"block {w:g} x {bottom - y0:.2f} mm, {len(d.new)} shapes, {len(dead)} old ones removed, {n} collision(s)")
    return n


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("cartouche")
    p.add_argument("carte")
    p.add_argument("--nom", action="append", required=True, help="one line of the name, can be repeated")
    p.add_argument("--ligne", action="append", required=True, help="one line of the window, can be repeated")
    p.add_argument("--x", type=float, required=True)
    p.add_argument("--y", type=float, required=True)
    p.add_argument("--largeur", type=float, required=True)
    p.add_argument("--dessous", action="store_true")
    p.add_argument("--police", default="Arial Black")
    p = sub.add_parser("controle")
    p.add_argument("carte")
    p.add_argument("--groupe")
    p.add_argument("--sauf", default="", help="parts to ignore, such as a shield drawn around other parts")
    a = ap.parse_args()
    app = wx.App(False)  # noqa: F841  the font list needs it
    if a.cmd == "cartouche":
        if not installed(a.police):
            sys.exit(f"font not installed: {a.police}")
        if list(Path(a.carte).resolve().parent.glob("~*.lck")):
            sys.exit("this project is open in KiCad: work on a copy")
        sys.exit(1 if cartouche(a, pcbnew.LoadBoard(a.carte)) else 0)
    board, n, seen = pcbnew.LoadBoard(a.carte), 0, 0
    for back in (False, True):
        layer = pcbnew.B_SilkS if back else pcbnew.F_SilkS
        items = [s for s in board.GetDrawings() if s.GetLayer() == layer and (not a.groupe or group_name(s) == a.groupe)]
        seen += len(items)
        n += check(board, items, back, set(a.sauf.split(",")))
    print(f"{seen} drawings, {n} collision(s)")
    sys.exit(1 if n or not seen else 0)


if __name__ == "__main__":
    main()
