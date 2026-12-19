#!/usr/bin/env python3
"""Copper geometry of a board -> JSON, for sim_chaleur.py and sim_champ.py. Run it with KiCad's own Python (module pcbnew).

Usage
  <KiCad>/bin/python pcb_geometrie.py BOARD.kicad_pcb OUT.json

The two scripts call it by themselves. Coordinates are in mm, origin at the board centre, y up. Zones are taken as
they are filled in the file. The board is only read.
"""
import json
import re
import sys
from collections import defaultdict

import wx
wx.Log.SetActiveTarget(wx.LogStderr())
import pcbnew  # noqa: E402

mm = pcbnew.ToMM
ERR = pcbnew.FromMM(0.02)


def stackup(path, n):
    """Copper and dielectric thicknesses (mm), permittivity and loss tangent, top to bottom, and whether they come
    from the board: assumed values when it has no full stackup."""
    text = open(path, encoding="utf-8").read()
    i, cu, diel = text.find("(stackup"), [], []
    eps, tan = [], []
    if i >= 0:
        end = text.find("(copper_finish", i)
        for name, body in re.findall(r'\(layer "([^"]+)"(.*?)(?=\(layer "|\Z)', text[i:end if end > 0 else i + 8000], re.S):
            t = sum(float(x) for x in re.findall(r"\(thickness ([\d.]+)", body))
            if name.endswith(".Cu"):
                cu.append(t)
            elif name.startswith("dielectric"):
                diel.append(t)
                for key, default, to in (("epsilon_r", 4.4, eps), ("loss_tangent", 0.02, tan)):
                    m = re.search(r"\(%s ([\d.]+)" % key, body)
                    to.append(float(m[1]) if m else default)
    if len(cu) == n and len(diel) == n - 1 and min(cu + diel) > 0:
        return cu, diel, eps, tan, True
    return [0.035] + [0.0152] * (n - 2) + [0.035], [1.5 / (n - 1)] * (n - 1), [4.4] * (n - 1), [0.02] * (n - 1), False


def main(path, out):
    b = pcbnew.LoadBoard(path)
    layers = list(b.GetEnabledLayers().CuStack())
    if len(layers) < 2:
        sys.exit("a board with 2 copper layers or more is needed")
    box = b.GetBoardEdgesBoundingBox()
    cx, cy = mm(box.GetCenter().x), mm(box.GetCenter().y)
    xy = lambda p: [round(mm(p.x) - cx, 4), round(cy - mm(p.y), 4)]
    poly, barrels, pads, tracks = defaultdict(lambda: [pcbnew.SHAPE_POLY_SET() for _ in layers]), [], [], []
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.Type() == pcbnew.PCB_VIA_T:
            on = [i for i, l in enumerate(layers) if t.IsOnLayer(l)]
            for i in on:
                if t.FlashLayer(layers[i]):
                    t.TransformShapeToPolygon(poly[n][i], layers[i], 0, ERR, pcbnew.ERROR_INSIDE)
            barrels.append({"net": n, "xy": xy(t.GetPosition()), "drill": mm(t.GetDrillValue()), "span": [on[0], on[-1]]})
        elif t.GetLayer() in layers:
            t.TransformShapeToPolygon(poly[n][layers.index(t.GetLayer())], t.GetLayer(), 0, ERR, pcbnew.ERROR_INSIDE)
            pts = [t.GetStart(), t.GetMid(), t.GetEnd()] if t.Type() == pcbnew.PCB_ARC_T else [t.GetStart(), t.GetEnd()]
            tracks.append({"net": n, "layer": layers.index(t.GetLayer()), "pts": [xy(p) for p in pts]})
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                continue
            on = []
            for i, l in enumerate(layers):
                if p.IsOnLayer(l) and p.FlashLayer(l):
                    p.TransformShapeToPolygon(poly[p.GetNetname()][i], l, 0, ERR, pcbnew.ERROR_INSIDE)
                    on.append(i)
            if p.GetDrillSize().x:
                barrels.append({"net": p.GetNetname(), "ref": f.GetReference(), "xy": xy(p.GetPosition()), "drill": mm(p.GetDrillSize().x), "span": [0, len(layers) - 1]})
            if on:
                q = p.GetBoundingBox()
                pads.append({"ref": f.GetReference(), "pad": p.GetNumber(), "net": p.GetNetname(), "xy": xy(q.GetCenter()), "layers": on,
                             "size": [round(mm(q.GetWidth()), 3), round(mm(q.GetHeight()), 3)]})
    for z in b.Zones():
        if not z.GetIsRuleArea():
            for i, l in enumerate(layers):
                if z.IsOnLayer(l):
                    poly[z.GetNetname()][i].Append(z.GetFilledPolysList(l))
    ring = lambda c: [xy(c.CPoint(j)) for j in range(c.PointCount())]
    nets = {}
    for n, sets in poly.items():
        nets[n] = []
        for s in sets:
            s.Simplify()
            s.Fracture()
            nets[n].append([ring(s.Outline(k)) for k in range(s.OutlineCount())])
    edge = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(edge, False)
    outline = [{"out": ring(edge.Outline(k)), "holes": [ring(edge.Hole(k, h)) for h in range(edge.HoleCount(k))]}
               for k in range(edge.OutlineCount())]
    cu, diel, eps, tan, known = stackup(path, len(layers))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"center": [cx, cy], "size": [mm(box.GetWidth()), mm(box.GetHeight())], "copper": cu, "dielectric": diel,
                   "epsilon_r": eps, "loss_tangent": tan, "layers": [b.GetLayerName(l) for l in layers], "tracks": tracks,
                   "stackup_known": known, "nets": nets, "barrels": barrels, "pads": pads, "outline": outline}, fh)
    print(f"{len(layers)} layers, {len(nets)} nets, {len(barrels)} barrels, {len(pads)} pads, outline {len(outline)}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
