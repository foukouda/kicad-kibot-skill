#!/usr/bin/env python3
"""Field simulation of a board (openEMS): what a noisy circuit couples into sensitive nets, on the real copper.

Usage
  python -I sim_champ.py PROJECT_DIR OUT_DIR --check           mesh the board, verify the nets and the ports (1 min)
  python -I sim_champ.py PROJECT_DIR OUT_DIR [--only NAME]     run every source, then write the report (10 min or more)
  python -I sim_champ.py --autotest OUT_DIR                    two traces with a known answer: is this installation right?
  options: --config FILE, --maille MM, --sans-capot, --jobs N (sources run together), --threads N (per source)

Reads the "champ" part of PROJECT_DIR/Simulation/simulation.json (example: assets/simulation.example.json, explained
in references/simulations.md). One source is driven at a time: a node voltage gives a mutual capacitance to each
victim, a current loop or a coil gives a mutual inductance. With the spectrum of the source this becomes a voltage.
OUT_DIR gets champ.md, champ.json and one picture per source; a source already computed for the same board and the
same settings is not run again. The project is never written to. Exit code 1 when a limit is passed.
Needs KiCad 10 and a Python with the openEMS and CSXCAD modules, numpy, scipy, matplotlib and h5py.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import h5py
    import matplotlib
    import numpy as np
    from matplotlib.path import Path as Shape
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
except ImportError as e:
    sys.exit(f"{e.name} missing: {sys.executable} -m pip install numpy scipy matplotlib h5py")

VERSION = 1                             # part of the key of stored runs: raise it when the model changes
EPS0, MU0 = 8.8541878128e-12, 4e-7 * np.pi
F0 = FC = 250e6                         # pulse from 0 to 500 MHz
F_FIT = (30e6, 200e6)                   # where a coupling must look quasi-static
F_MAX, F_MAP = 250e6, 100e6             # last harmonic counted, frequency of the pictures
R_PORT, R2_MIN = 50.0, 0.9              # below this fit quality only an upper bound is given
T_END = 2 * 9 / (2 * np.pi * FC) + 3e-9 # no energy criterion: a driven loop passes through zero energy
AIR, PITCH, PART_Z = 15.0, 2.0, 0.4     # air around the board, pitch of the rail decoupling, current height in a part (mm)
ESL, ESR = 0.8e-9, 0.03                 # of a ceramic capacitor with its pads


class Fault(Exception):
    """The configuration and the board do not fit together."""


# ------------------------------------------------------------------ board -> mesh edges

def snap(lines, v):
    return int(np.argmin(np.abs(np.asarray(lines) - v)))


class Model:
    """Mesh of the board, and for every in-plane mesh edge the net it belongs to (-1: no metal).

    The clearances of a board are as small as the cells, so the script decides itself which edges are metal: those
    whose middle is in the copper, plus a staircase along every track. Where two nets meet, the less important one
    gives way. The nets that matter are then checked: in one piece, and touching nothing else.
    """

    def __init__(self, g, cfg, res, cover):
        self.g, self.cfg, self.res = g, cfg, res
        self.gnd, self.rails = cfg.get("masse", "GND"), cfg.get("rails", [])
        self.names = list(dict.fromkeys([*g["nets"], *(b["net"] for b in g["barrels"])]))
        for n in (self.gnd, *self.rails):
            if n not in self.names:
                raise Fault(f"net {n!r} is not on the board")
        self.nl = len(g["copper"])
        if not cfg.get("sources") or not cfg.get("victimes"):
            raise Fault('"sources" and "victimes" must not be empty')
        key, parts = [], []
        for s in cfg["sources"].values():
            if s["type"] not in ("tension", "courant", "bobine"):
                raise Fault(f"unknown source type {s['type']!r}")
            if s["type"] == "bobine":
                parts += self.pads(s["piece"])
            else:
                key.append(self.pads(s["pastille"])[0]["net"])
            parts += [p for c in s.get("boucle", []) for p in self.ends(c)]
        for v in cfg["victimes"].values():
            if ("pastille" in v) == ("entre" in v):
                raise Fault('a victim has either "pastille" or "entre": [plus, minus]')
            key += [self.pads(p)[0]["net"] for p in v.get("entre", [v.get("pastille")])]
            parts += [p for c in v.get("fermee_par", []) for p in self.ends(c)]
        self.key = [n for n in dict.fromkeys(key) if n not in (self.gnd, *self.rails)]
        self.cover = cfg.get("capot") if cover else None
        self.notes = {}                         # pads referred to a supply plane instead of ground
        self._mesh(parts)
        self._raster()

    def pads(self, name):
        ref, _, num = name.partition(".")
        p = [a for a in self.g["pads"] if a["ref"] == ref and (not num or a["pad"] == num)]
        if not p:
            raise Fault(f"{name!r} is not on the board")
        return p

    def ends(self, text):
        """'C19' -> its two pads; 'Q1.1-Q1.3' -> these two pads; 'J4.1' -> this pad, to be tied to the plane."""
        if "-" in text and "." in text:
            a, _, b = text.partition("-")
            p = [self.pads(a)[0], self.pads(b)[0]]
        elif "." in text:
            return [self.pads(text)[0]]
        else:
            p = list({a["net"]: a for a in reversed(self.pads(text))}.values())
            if len(p) != 2:
                raise Fault(f"{text} has {len(p)} nets: name the two pads, as in {text}.1-{text}.2")
        return sorted(p, key=lambda q: q["net"] != self.gnd)

    def _mesh(self, parts):
        g, res = self.g, self.res
        pts = [np.array(o) for n in self.key for layer in g["nets"].get(n, []) for o in layer] + [np.array([p["xy"]]) for p in parts]
        lo, hi = np.min([p.min(0) for p in pts], 0) - 2, np.max([p.max(0) for p in pts], 0) + 2
        if "fenetre_mm" in self.cfg:            # [x0, y0, x1, y1] as read in KiCad
            x0, y0, x1, y1 = self.cfg["fenetre_mm"]
            lo, hi = np.array([x0 - g["center"][0], g["center"][1] - y1]), np.array([x1 - g["center"][0], g["center"][1] - y0])
        half = np.array(g["size"]) / 2
        self.window = lo, hi = np.maximum(lo, -half - .6), np.minimum(hi, half + .6)

        def axis(a, b, edge):
            lines = list(np.arange(np.floor(a / res), np.ceil(b / res) + 1) * res)
            for s in (-1, 1):
                x, d = (lines[0] if s < 0 else lines[-1]), res
                while s * x < edge + AIR:
                    d = min(d * 1.3, max(.8, res) if s * x < edge else 3.0)
                    x += s * d
                    lines.insert(0, x) if s < 0 else lines.append(x)
            return np.array(lines)

        self.x, self.y = (axis(lo[k], hi[k], half[k]) for k in (0, 1))
        # a finer --maille is finer in height too: that is where most of the error on a capacitance comes from
        z, self.zl, inner, f = 0.0, [0.0], [], min(1.0, res / .2)
        for t in g["dielectric"]:
            n = 1 if t < .15 * f else int(np.clip(round(t / (.25 * f)), 2, round(5 / f)))
            inner += [z - t * k / n for k in range(1, n)]
            z -= t
            self.zl.append(z)
        out = np.array([.1, .24, .42, .66, .96, 1.34, 1.8, 2.36, 3.0, 3.8, 4.8, 6.1, 7.8, 10.0, 12.5, 15.5])
        if f < 1:
            k = int(np.ceil(1 / f - .01))
            low = np.r_[0, out[out < 1]]
            out = np.r_[(low[:-1, None] + np.diff(low)[:, None] * np.arange(1, k + 1) / k).ravel(), out[out >= 1]]
        above, below = out.copy(), out.copy()
        if self.cover:
            self.cover_layer = self.pads(self.cover["ref"])[0]["layers"][0]
            side = above if self.cover_layer == 0 else below
            side[1 + snap(side[1:], self.cover["hauteur_mm"])] = self.cover["hauteur_mm"]
        self.z = np.sort(np.concatenate([z - below, self.zl, inner, above]))

    def outward(self, layer):
        return 1 if layer == 0 else -1

    def _raster(self):
        g, x, y, nl = self.g, self.x, self.y, self.nl
        nx, ny = len(x), len(y)
        self.rank = np.array([3 if n in self.key else 2 if n in self.rails else 0 if n == self.gnd else 1 for n in self.names])
        ox = self.ox = -np.ones((nl, nx - 1, ny), int)
        oy = self.oy = -np.ones((nl, nx, ny - 1), int)
        xm, ym = (x[:-1] + x[1:]) / 2, (y[:-1] + y[1:]) / 2
        for name, layers in g["nets"].items():
            n = self.names.index(name)
            for l, polys in enumerate(layers):
                for p in map(np.asarray, polys):
                    shape = Shape(np.vstack([p, p[:1]]), closed=True)
                    for own, gx, gy in ((ox[l], xm, y), (oy[l], x, ym)):
                        (i0, i1), (j0, j1) = (np.searchsorted(a, [p[:, k].min(), p[:, k].max()]) for k, a in ((0, gx), (1, gy)))
                        if i1 > i0 and j1 > j0:
                            X, Y = np.meshgrid(gx[i0:i1], gy[j0:j1], indexing="ij")
                            own[i0:i1, j0:j1][shape.contains_points(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape)] = n
        for t in g["tracks"]:
            n, l = self.names.index(t["net"]), t["layer"]
            nodes = [(snap(x, p[0]), snap(y, p[1])) for p in t["pts"]]
            for (i, j), (i1, j1) in zip(nodes[:-1], nodes[1:]):
                di, dj, si, sj, cx, cy = abs(i1 - i), abs(j1 - j), np.sign(i1 - i), np.sign(j1 - j), 0, 0
                while cx < di or cy < dj:
                    if cy >= dj or (cx < di and (cx + .5) * dj <= (cy + .5) * di):
                        ox[l, min(i, i + si), j] = n
                        i, cx = i + si, cx + 1
                    else:
                        oy[l, i, min(j, j + sj)] = n
                        j, cy = j + sj, cy + 1
        # two barrels on one node of the coarse mesh would be a short: the more important net keeps the node
        at, self.lost = {}, 0
        for b in g["barrels"]:
            node, n = (snap(x, b["xy"][0]), snap(y, b["xy"][1])), self.names.index(b["net"])
            old = at.get(node)
            if old and old[0] != n:
                self.lost += 1
                if self.rank[old[0]] >= self.rank[n]:
                    continue
                old = None
            a, c = b["span"]
            at[node] = (n, min(a, old[1]) if old else a, max(c, old[2]) if old else c)
        self.barrels = at
        self.cut = 0
        for (i, j), (n, a, b) in at.items():
            for l in range(a, b + 1):
                for arr, k in self._around(l, i, j):
                    if arr[k] not in (-1, n):
                        arr[k] = -1
                        self.cut += 1
        size = np.bincount(np.concatenate([ox.ravel(), oy.ravel()]) + 1, minlength=len(self.names) + 1)[1:]
        for l in range(nl):
            st = -np.ones((4, nx, ny), int)
            st[0, 1:], st[1, :-1], st[2, :, 1:], st[3, :, :-1] = ox[l], ox[l], oy[l], oy[l]
            hi, lo = st.max(0), np.where(st >= 0, st, len(self.names)).min(0)
            for i, j in zip(*np.nonzero((hi >= 0) & (lo != hi))):
                edges = self._around(l, i, j)
                nets = {int(a[k]) for a, k in edges if a[k] >= 0}
                if len(nets) > 1:
                    keep = max(nets, key=lambda n: (self.rank[n], -size[n]))
                    for a, k in edges:
                        if a[k] not in (-1, keep):
                            a[k] = -1
                            self.cut += 1
        idx, A, B = np.arange(nl * nx * ny).reshape(nl, nx, ny), [], []
        for l in range(nl):
            A += [idx[l, :-1][ox[l] >= 0], idx[l, :, :-1][oy[l] >= 0]]
            B += [idx[l, 1:][ox[l] >= 0], idx[l, :, 1:][oy[l] >= 0]]
        for (i, j), (n, a, b) in at.items():
            A.append(idx[a:b, i, j])
            B.append(idx[a + 1:b + 1, i, j])
        A, B = np.concatenate(A), np.concatenate(B)
        self.label = connected_components(coo_matrix((np.ones(len(A), bool), (A, B)), shape=(idx.size,) * 2), directed=False)[1].reshape(idx.shape)

    def _around(self, l, i, j):
        return ([(self.ox, (l, i - 1, j))] if i else []) + ([(self.ox, (l, i, j))] if i < len(self.x) - 1 else []) + \
               ([(self.oy, (l, i, j - 1))] if j else []) + ([(self.oy, (l, i, j))] if j < len(self.y) - 1 else [])

    def pieces(self, net):
        n = self.names.index(net)
        lab = np.concatenate([np.concatenate([self.label[l, :-1][self.ox[l] == n], self.label[l, :, :-1][self.oy[l] == n]]) for l in range(self.nl)])
        u, c = np.unique(lab, return_counts=True)
        return sorted(zip(u.tolist(), c.tolist()), key=lambda t: -t[1])

    def nodes(self, layer, net, main=True):
        n = self.names.index(net)
        m = np.zeros(self.label.shape[1:], bool)
        a, b = self.ox[layer] == n, self.oy[layer] == n
        m[:-1] |= a
        m[1:] |= a
        m[:, :-1] |= b
        m[:, 1:] |= b
        return m & (self.label[layer] == self.pieces(net)[0][0]) if main and m.any() else m

    def metal(self, layer):
        m = np.zeros(self.label.shape[1:], bool)
        a, b = self.ox[layer] >= 0, self.oy[layer] >= 0
        m[:-1] |= a
        m[1:] |= a
        m[:, :-1] |= b
        m[:, 1:] |= b
        return m

    def off_vias(self):
        m = np.ones(self.label.shape[1:], bool)
        for i, j in self.barrels:
            m[i, j] = False
        return m

    def over(self, layer, plane):
        """For each node of an outer layer, the next layer below it with copper, if that copper is this plane; else -1."""
        ref, free = np.full(self.label.shape[1:], -1), self.off_vias()
        for r in range(1, self.nl) if layer == 0 else range(layer - 1, -1, -1):
            ref[free & self.nodes(r, plane)] = r
            free &= ~self.metal(r)
        return ref

    def nearest(self, pad, reach, planes=()):
        """Mesh node of the net of this pad, close to it. With planes: where a port down to the first of them that is
        close enough is possible, and the layer of that plane."""
        layer = 0 if pad["layers"][0] == 0 else pad["layers"][-1]
        if layer not in (0, self.nl - 1):
            raise Fault(f"{pad['ref']}.{pad['pad']} is on an inner layer")
        ok = self.nodes(layer, pad["net"])
        for plane in planes or (None,):
            ref = self.over(layer, plane) if plane else None
            i, j = np.nonzero(ok & (ref >= 0) if plane else ok)
            d = np.hypot(self.x[i] - pad["xy"][0], self.y[j] - pad["xy"][1])
            if len(d) and d.min() <= reach:
                k = int(np.argmin(d))
                if plane and plane != self.gnd:
                    self.notes[f"{pad['ref']}.{pad['pad']}"] = plane
                return int(i[k]), int(j[k]), layer, int(ref[i[k], j[k]]) if plane else -1
        raise Fault(f"no mesh node for {pad['ref']}.{pad['pad']} ({pad['net']})" + (" above ground or a quiet rail" if planes else "") + f" within {reach:g} mm: try a smaller mesh")

    def check(self):
        ok, n = True, (len(self.x), len(self.y), len(self.z))
        print(f"mesh {n[0]} x {n[1]} x {n[2]} = {np.prod(n) / 1e6:.2f} M cells, {self.res:g} mm in a window of {self.window[1][0] - self.window[0][0]:.0f} x "
              f"{self.window[1][1] - self.window[0][1]:.0f} mm, {self.cut} edges given up between nets, {self.lost} vias merged outside the window")
        owner = {}
        for net in (self.gnd, *self.rails, *self.key):
            p = self.pieces(net)
            if not p:
                raise Fault(f"net {net!r} has no copper in the mesh")
            stray = sum(c for _, c in p[1:]) / p[0][1]
            good = len(p) == 1 or net in self.rails or (net == self.gnd and stray < .02)
            ok &= good
            print(f"  {net:<18} {p[0][1]:6d} edges  " + ("one piece" if len(p) == 1 else f"{'ok' if good else 'CUT'}, {len(p)} pieces, {stray * 100:.1f} % outside the main one"))
        for net in self.names:
            for lab, _ in self.pieces(net):
                if lab in owner and owner[lab] != net:
                    ok = False
                    print(f"  SHORT between {owner[lab]} and {net}")
                owner[lab] = net
        return ok


# ------------------------------------------------------------------ ports, wires, ground posts

class Plan:
    """Where one source and the victims are connected. Ports are (plus node, minus node) with a layer or a height."""

    def __init__(self, m, name, quiet=False):
        self.m, self.name, self.src = m, name, m.cfg["sources"][name]
        self.kind, self.magnetic = self.src["type"], self.src["type"] != "tension"
        self.busy, self.wires, self.holds, self.ports, self.victims, self.coil = set(), [], [], [], [], None
        grounded = {p["net"] for c in self.src.get("boucle", []) for p in m.ends(c)}
        self.planes = [m.gnd, *(r for r in m.rails if r not in grounded)]
        if self.kind == "bobine":
            self._coil()
        else:
            pad = m.pads(self.src["pastille"])[0]
            self.ports.append(("z", *m.nearest(pad, 2.0, self.planes)))
            if self.kind == "courant":
                if not self.src.get("boucle"):
                    raise Fault(f'{name}: a "courant" source needs "boucle", the parts that close the loop')
                for c in self.src["boucle"]:
                    self._close(c)
        for label, v in m.cfg["victimes"].items():
            first = len(self.ports)
            if self.magnetic:
                for c in v.get("fermee_par", []):
                    self._close(c)
            if "pastille" in v:
                self.ports.append(("z", *m.nearest(m.pads(v["pastille"])[0], 2.0, self.planes)))
            elif self.magnetic:
                self.ports.append(self._between(*(m.pads(p)[0] for p in v["entre"])))
            else:
                self.ports += [("z", *m.nearest(m.pads(p)[0], 2.0, self.planes)) for p in v["entre"]]
            self.victims.append((label, first, len(self.ports)))
        used = [p[1:4] for p in self.ports if p[0] == "z"]
        if len(set(used)) < len(used):
            raise Fault(f"{name}: two ports on the same node, two victims share a pad or sit too close for this mesh")
        if set(used) & {h[:3] for h in self.holds}:
            raise Fault(f"{name}: a port is where a pad is tied to ground, probe the net at its other end")
        # The rails are taken as quiet: tied to the ground next to them every PITCH. Those of the driven loop are not,
        # their own capacitors are fitted instead.
        step, grid, self.posts = max(1, round(PITCH / m.res)), np.zeros(m.label.shape[1:], bool), []
        grid[::step, ::step] = True
        grid &= m.off_vias()
        for i, j, *_ in used:
            grid[i, j] = False
        for rail in m.rails:
            if rail not in grounded:
                for a in range(m.nl - 1):
                    for u, v in ((a, a + 1), (a + 1, a)):
                        self.posts += [(int(i), int(j), a) for i, j in zip(*np.nonzero(grid & m.nodes(u, rail, False) & m.nodes(v, m.gnd)))]
        if not quiet:
            print(f"{name} ({self.kind}): {len(self.ports)} ports, {len(self.wires)} parts as wires, {len(self.holds)} pads tied to the plane, {len(self.posts)} rail posts")

    def _close(self, text):
        p = self.m.ends(text)
        if len(p) == 1:
            h = self.m.nearest(p[0], 3.0, self.planes)
            if h not in self.holds:
                self.holds.append(h)
            return
        if any(w[0] == text for w in self.wires):
            return
        a, b = (self.m.nearest(q, 2.0) for q in p)
        if a[2] != b[2]:
            raise Fault(f"{text}: its two pads are not on the same side")
        (ia, ja, l, _), (ib, jb, *_) = a, b
        path = [(i, ja) for i in range(ia, ib, 1 if ib > ia else -1)] + [(ib, j) for j in range(ja, jb, 1 if jb > ja else -1)] + [(ib, jb)]
        z, s = self.m.z, self.m.outward(l)
        height = self.src.get("hauteurs_mm", {}).get(text, PART_Z)
        k = snap(z, self.m.zl[l] + s * height)
        base = snap(z, self.m.zl[l])
        while True:                             # the first height where it meets no other part
            mine = {(i, j, k) for i, j in path} | {(i, j, q) for i, j in (a[:2], b[:2]) for q in range(min(base, k) + 1, max(base, k))}
            if not mine & self.busy:
                break
            k += s
            if abs(z[k] - self.m.zl[l]) > 3:
                raise Fault(f"{text} cannot be fitted without touching another part: try a smaller mesh")
        self.busy |= mine
        self.wires.append((text, path, l, k))

    def _between(self, a, b):
        """Port from the minus pad to the plus pad, straight along a mesh line with no copper in between."""
        m, found = self.m, []
        la, lb = a["layers"][0], b["layers"][0]

        def near(p, l):
            i, j = np.nonzero(m.nodes(l, p["net"]))
            d = np.hypot(m.x[i] - p["xy"][0], m.y[j] - p["xy"][1])
            return [(int(q), int(r), float(t)) for q, r, t in zip(i, j, d) if t < max(p["size"]) / 2 + m.res]
        if la == lb:
            for i, j, d in near(a, la):
                for p, q, e in near(b, la):
                    if (i == p and j != q and (m.oy[la, i, min(j, q):max(j, q)] < 0).all()) or \
                       (j == q and i != p and (m.ox[la, min(i, p):max(i, p), j] < 0).all()):
                        found.append((abs(i - p) + abs(j - q), d + e, (i, j), (p, q)))
        if not found:
            raise Fault(f"{a['ref']}.{a['pad']} and {b['ref']}.{b['pad']} do not face each other: use two victims instead of \"entre\"")
        return ("xy", *min(found)[2:], la)

    def _coil(self):
        m, pads = self.m, self.m.pads(self.src["piece"])
        l = pads[0]["layers"][0]
        lo = np.min([np.array(p["xy"]) - np.array(p["size"]) / 2 for p in pads], 0)
        hi = np.max([np.array(p["xy"]) + np.array(p["size"]) / 2 for p in pads], 0)
        c, (sx, sy, h) = (lo + hi) / 2, self.src["taille_mm"]
        i0, i1, j0, j1 = snap(m.x, c[0] - sx / 2), snap(m.x, c[0] + sx / 2), snap(m.y, c[1] - sy / 2), snap(m.y, c[1] + sy / 2)
        k = snap(m.z, m.zl[l] + m.outward(l) * h / 2)
        self.coil = (i0, i1, j0, j1, k, (i0 + i1) // 2)
        self.area = float((m.x[i1] - m.x[i0]) * (m.y[j1] - m.y[j0])) * 1e-6
        self.busy |= {(i, j, k) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if i in (i0, i1) or j in (j0, j1)}
        self.ports.append(("coil",))


# ------------------------------------------------------------------ openEMS

def run(m, plan, sim, threads):
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    g, x, y, z, zl = m.g, m.x, m.y, m.z, m.zl
    # OverSampling: the probes are stored often, otherwise the rounding noise of the solver folds back into the band
    fdtd = openEMS(EndCriteria=1e-9, MaxTime=T_END, OverSampling=1000)
    fdtd.SetGaussExcite(F0, FC)
    fdtd.SetBoundaryCond(["MUR"] * 6)
    csx = ContinuousStructure()
    fdtd.SetCSX(csx)
    grid = csx.GetGrid()
    grid.SetDeltaUnit(1e-3)
    for a, lines in zip("xyz", (x, y, z)):
        grid.AddLine(a, lines)
    w, h = g["size"]
    for l, (er, tan) in enumerate(zip(g["epsilon_r"], g["loss_tangent"])):
        csx.AddMaterial(f"fr4_{l}", epsilon=er, kappa=2 * np.pi * F0 * EPS0 * er * tan).AddBox([-w / 2, -h / 2, zl[l + 1]], [w / 2, h / 2, zl[l]], priority=0)
    box = lambda prop, a, b: prop.AddBox(a, b, priority=10)
    for n in range(len(m.names)):
        metal = csx.AddMetal(f"net_{n}")
        for l in range(m.nl):
            for own, along_x in ((m.ox[l], True), (m.oy[l].T, False)):
                for q in np.flatnonzero((own == n).any(0)):
                    r = np.flatnonzero(np.diff(np.r_[0, own[:, q] == n, 0].astype(np.int8)))
                    for a, b in zip(r[::2], r[1::2]):
                        box(metal, *([[x[a], y[q], zl[l]], [x[b], y[q], zl[l]]] if along_x else [[x[q], y[a], zl[l]], [x[q], y[b], zl[l]]]))
    vias, posts, parts = (csx.AddMetal(t) for t in ("vias", "rail_posts", "parts"))
    for (i, j), (_, a, b) in m.barrels.items():
        if b > a:
            box(vias, [x[i], y[j], zl[b]], [x[i], y[j], zl[a]])
    for i, j, a in plan.posts:
        box(posts, [x[i], y[j], zl[a + 1]], [x[i], y[j], zl[a]])
    for i, j, l, r in plan.holds:
        box(posts, [x[i], y[j], zl[r]], [x[i], y[j], zl[l]])
    for _, path, l, k in plan.wires:
        for i, j in (path[0], path[-1]):
            box(parts, [x[i], y[j], zl[l]], [x[i], y[j], z[k]])
        for a, b in zip(path[:-1], path[1:]):
            box(parts, [x[a[0]], y[a[1]], z[k]], [x[b[0]], y[b[1]], z[k]])
    if m.cover:
        l = m.cover_layer
        q = np.array([p["xy"] for p in m.pads(m.cover["ref"])])
        (a, c), (b, d) = ((x[snap(x, e[0])], y[snap(y, e[1])]) for e in (q.min(0), q.max(0)))
        s, base = m.outward(l), snap(z, zl[l])
        z0, z1, cover = z[base + s], z[snap(z, zl[l] + s * m.cover["hauteur_mm"])], csx.AddMetal("cover")
        for e in (a, b):                        # the walls stop one cell above the board: tracks pass underneath
            box(cover, [e, c, z0], [e, d, z1])
        for e in (c, d):
            box(cover, [a, e, z0], [b, e, z1])
        if m.cover.get("ferme", True):
            box(cover, [a, c, z1], [b, d, z1])
        for px, py in q:
            px, py = x[snap(x, px)], y[snap(y, py)]
            if px in (a, b) or py in (c, d):
                box(cover, [px, py, zl[l]], [px, py, z0])
    ports = []
    for n, p in enumerate(plan.ports):
        drive = 1.0 if n == 0 else 0
        if p[0] == "coil":
            i0, i1, j0, j1, k, gap = plan.coil
            turn = csx.AddMetal("coil")
            for a, b in (((i0, j0), (gap, j0)), ((gap + 1, j0), (i1, j0)), ((i1, j0), (i1, j1)), ((i0, j1), (i1, j1)), ((i0, j0), (i0, j1))):
                box(turn, [x[a[0]], y[a[1]], z[k]], [x[b[0]], y[b[1]], z[k]])
            ports.append(fdtd.AddLumpedPort(1, R_PORT, [x[gap], y[j0], z[k]], [x[gap + 1], y[j0], z[k]], "x", excite=drive))
        elif p[0] == "xy":
            (i1, j1), (i0, j0), l = p[1:]
            ports.append(fdtd.AddLumpedPort(n + 1, R_PORT, [x[i0], y[j0], zl[l]], [x[i1], y[j1], zl[l]], "x" if j0 == j1 else "y"))
        else:
            i, j, l, r = p[1:]
            ports.append(fdtd.AddLumpedPort(n + 1, R_PORT, [x[i], y[j], zl[r]], [x[i], y[j], zl[l]], "z", excite=drive))
    zm = z[snap(z, zl[0]) + 1]
    csx.AddDump("map", dump_type=11 if plan.magnetic else 10, dump_mode=2, file_type=1, frequency=[F_MAP]).AddBox([-w / 2 - 1, -h / 2 - 1, zm], [w / 2 + 1, h / 2 + 1, zm])
    fdtd.Run(str(sim), cleanup=True, verbose=0, numThreads=threads)
    return ports


def fit(w, h):
    """h = jw k / (1 + jw tau): the coupling k, the share R2 of |h|2 this shape explains, and a bound on k."""
    s = max(float(np.median(np.abs(h) / w)), 1e-30)
    a = np.column_stack([1j * w * s, -1j * w * h * 1e-9])
    k, tau = np.linalg.lstsq(np.vstack([a.real, a.imag]), np.r_[h.real, h.imag], rcond=None)[0]
    if tau < 0:
        k, tau = np.sum(h.imag * w) / np.sum(w ** 2) / s, 0.0
    model = 1j * w * k * s / (1 + 1j * w * tau * 1e-9)
    return {"k": float(k * s), "r2": float(1 - np.sum(np.abs(h - model) ** 2) / max(np.sum(np.abs(h) ** 2), 1e-300)), "borne": s}


def post(plan, ports, sim):
    """Couplings in F or H: voltage on 50 ohm is jw.R.Cm.V, voltage around a loop is jw.M.I."""
    f = np.linspace(F_FIT[0], F_FIT[1], 171)
    for p in ports:
        p.CalcPort(str(sim), f)
    w, src = 2 * np.pi * f, ports[0]
    ref, scale = (src.if_tot, 1.0) if plan.magnetic else (src.uf_tot, 1 / R_PORT)
    res = {"victimes": {}}
    own = fit(w, src.uf_tot / src.if_tot) if plan.magnetic else fit(w, src.if_tot / src.uf_tot)
    res["propre"] = own["k"]
    if plan.coil:
        res["aire_m2"] = plan.area
    for label, a, b in plan.victims:
        h = [p.uf_tot / ref * scale for p in ports[a:b]]
        e = {"diff": fit(w, h[0] - h[1] if len(h) == 2 else h[0])}
        if len(h) == 2:
            e["commun"] = fit(w, (h[0] + h[1]) / 2)
        e["reste"] = max(float(np.abs(p.ut_tot[-50:]).max() / max(np.abs(p.ut_tot).max(), 1e-300)) for p in ports[a:b])
        res["victimes"][label] = e
    return res


# ------------------------------------------------------------------ noise and report

def spectrum(s, folder, fmax=F_MAX):
    """(frequencies, rms amplitudes) of a source, or None when the configuration gives no waveform."""
    if "raw" in s:
        from ltraw import read_raw
        q = s["raw"]
        path = folder / q["fichier"]
        if not path.exists():
            raise Fault(f"{path} not found: run its LTspice simulation first")
        d, gate = {k: np.real(x) for k, x in read_raw(str(path)).items()}, q.get("quand")
        for trace in (q["trace"], *([gate["trace"]] if gate else [])):
            if trace.lower() not in d:
                raise Fault(f"{trace} is not in {path.name}: {', '.join(d)}")
        f0 = s["frequence_MHz"] * 1e6
        cycles = int((q["fin_ms"] - q["debut_ms"]) * 1e-3 * f0)
        if cycles < 20:
            raise Fault(f"{path.name}: at least 20 periods are needed between debut_ms and fin_ms")
        t = q["debut_ms"] * 1e-3 + np.arange(cycles * 1024) / (1024 * f0)
        u = np.interp(t, d["time"], d[q["trace"].lower()])
        if gate:                                # the part of an inductor current that goes through the diode
            u = u * (np.interp(t, d["time"], d[gate["trace"].lower()]) > gate["plus_de"])
        a = np.abs(np.fft.rfft(u)) * 2 / t.size
        n = np.arange(1, min(int(fmax / f0), 500) + 1)
        return n * f0, np.sqrt(sum(a[n * cycles + k] ** 2 for k in (-2, -1, 0, 1, 2))) / np.sqrt(2)
    if "frequence_MHz" not in s:
        return None
    f0 = s["frequence_MHz"] * 1e6
    if "harmoniques" in s:                      # peak values
        a = np.array(s["harmoniques"], float)
        return f0 * np.arange(1, len(a) + 1), a / np.sqrt(2)
    n = np.arange(1, int(fmax / f0) + 1)
    if "trapeze" in s:
        q = s["trapeze"]
        return n * f0, np.sqrt(2) * q["amplitude"] * q["rapport"] * np.abs(np.sinc(n * q["rapport"]) * np.sinc(n * f0 * q["front_ns"] * 1e-9))
    if "triangle" in s:
        q = s["triangle"]
        return n * f0, q["crete_a_crete"] * np.abs(np.sin(np.pi * n * q["rapport"])) / (np.pi ** 2 * n ** 2 * q["rapport"] * (1 - q["rapport"])) / np.sqrt(2)
    return None


def noise(s, res, v, e, spec):
    """rms voltage at the circuit for each harmonic, or None if the victim lacks what is needed."""
    f, amp = spec
    w = 2 * np.pi * f
    cap = lambda q: ESR + 1j * w * ESL + 1 / (1j * w * q["c_nF"] * 1e-9)
    k = lambda q: abs(q["k"]) if q["r2"] >= R2_MIN else q["borne"]
    if s["type"] == "tension":
        if "r_ohm" not in v:
            return None
        u = w * k(e["diff"]) * amp * np.abs(1 / (1 / v["r_ohm"] + (1 / cap(v) if "c_nF" in v else 0)))
        if "commun" in e:
            # each leg carries half the difference in opposite ways, and the common part leaks through the mismatch
            u = u + w * k(e["commun"]) * amp * np.abs(1 / (1 / v["r_ohm"] + (1 / cap(v) if "c_nF" in v else 0))) * v.get("desequilibre_pct", 5) / 100
    else:
        if s["type"] == "bobine":               # largest dipole its stored energy allows, as a current in the modelled turn
            a = np.sqrt(sum(d * d for d in s["taille_mm"])) / 2 * 1e-3
            amp = amp * np.sqrt(6 * np.pi * a ** 3 * s["l_uH"] * 1e-6 / MU0) / res["aire_m2"]
        u = w * k(e["diff"]) * amp
    if "filtre" in v:
        u = u * np.abs(cap(v["filtre"]) / (v["filtre"]["r_ohm"] + cap(v["filtre"])))
    return u


def picture(m, plan, sim, out):
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with h5py.File(sim / "map.h5", "r") as f:
        fd = f["FieldData/FD"]
        x, y = (np.array(f[f"Mesh/{a}"]) for a in "xy")
        x, y = (a * 1e3 if abs(a).max() < 1 else a for a in (x, y))
        # openEMS 0.37 stores one complex set [component, x, y, z], before that two real ones [component, z, y, x]
        F = fd["f0"][...].transpose(0, 3, 2, 1) if "f0" in fd else fd["f0_real"][...] + 1j * fd["f0_imag"][...]
    mag = np.sqrt((np.abs(F) ** 2).sum(0))[0]
    dB = 20 * np.log10(np.maximum(mag, 1e-30) / np.percentile(mag, 99.9))
    (cx, cy), (w, h) = m.g["center"], m.g["size"]
    fig, ax = plt.subplots(figsize=(8.5, 8.5 * h / w * .88 + .8), constrained_layout=True)
    im = ax.pcolormesh(x + cx, cy - y, dB, cmap="inferno", vmin=-70, vmax=0, shading="nearest")
    for p in m.g["pads"]:
        if 0 in p["layers"]:
            ax.add_patch(plt.Rectangle((p["xy"][0] - p["size"][0] / 2 + cx, cy - p["xy"][1] - p["size"][1] / 2), *p["size"], fc="none", ec="w", lw=.3, alpha=.5))
    marks = {p.partition(".")[0] for v in m.cfg["victimes"].values() for p in v.get("entre", [v.get("pastille")])} | \
            {plan.src.get("piece") or plan.src["pastille"].partition(".")[0]}
    for ref in sorted(marks):
        a, b = np.mean([p["xy"] for p in m.pads(ref)], 0)
        ax.text(a + cx, cy - b, ref, color="w", ha="center", va="center", fontsize=9, fontweight="bold", bbox=dict(fc="#000a", ec="none", pad=1.5))
    ax.set(xlim=(cx - w / 2, cx + w / 2), ylim=(cy + h / 2, cy - h / 2), aspect="equal", xlabel="x KiCad (mm)", ylabel="y KiCad (mm)",
           title=f"{plan.name} : champ {'magnétique' if plan.magnetic else 'électrique'} juste au-dessus de la carte, {F_MAP / 1e6:g} MHz")
    fig.colorbar(im, ax=ax, label="dB sous le maximum")
    fig.savefig(out, dpi=110)
    plt.close(fig)


def report(m, results, specs, out, missing):
    cfg, si = m.cfg, lambda v, u: f"{v * 1e15:.3g} fF" if u == "tension" else f"{v * 1e12:.3g} pH"
    uV = lambda v: "—" if v is None else f"{v * 1e6:.3g}"
    md = ["# Couplage par les champs (openEMS)", "", f"Maille de {m.res:g} mm, {m.nl} couches, " + (f"capot {m.cover['ref']} posé." if m.cover else "sans capot.")
          + ("" if m.g["stackup_known"] else " **Empilage absent du PCB : épaisseurs supposées.**"), ""]
    if missing:
        md += [f"**Incomplet** : pas de résultat pour {', '.join(missing)}. Les totaux ne les comptent pas.", ""]
    if m.notes:
        md += ["Sans masse dessous, rapporté au plan d'alimentation : " + ", ".join(f"{a} ({b})" for a, b in m.notes.items()) + ".", ""]
    md += ["## Couplages", "", "| Source | Victime | Couplage | Qualité |", "|---|---|---|---|"]
    total, data, over = {}, {"couplages": {}, "tensions_uV": {}}, False
    for name, r in results.items():
        s = cfg["sources"][name]
        for label, e in r["victimes"].items():
            q, good = e["diff"], e["diff"]["r2"] >= R2_MIN
            tail = ", signal encore présent à la fin" if e["reste"] > .05 else ""
            md.append(f"| {name} | {label} | {'' if good else '< '}{si(abs(q['k']) if good else q['borne'], s['type'])} | {'bonne' if good else 'sous le bruit du calcul ou résonance : borne haute'}{tail} |")
            data["couplages"].setdefault(name, {})[label] = {"valeur": q["k"], "borne": q["borne"], "r2": round(q["r2"], 3), "commun": e.get("commun", {}).get("k")}
            u = noise(s, r, cfg["victimes"][label], e, specs[name]) if specs.get(name) else None
            if u is not None:
                total.setdefault(label, {})[name] = (float(u[0]), float(np.sqrt((u ** 2).sum())))
    if total:
        md += ["", "## Tension ajoutée à l'entrée du circuit (µV efficaces)", "", "Première harmonique, puis toutes les harmoniques jusqu'à 250 MHz.", "",
               "| Victime | Source | Première | Toutes | Limite | Verdict |", "|---|---|---|---|---|---|"]
    for label, by in total.items():
        lim = cfg["victimes"][label].get("limite_uV")
        for name, (a, b) in by.items():
            md.append(f"| {label} | {name}{' (borne haute)' if cfg['sources'][name]['type'] == 'bobine' else ''} | {uV(a)} | {uV(b)} | | |")
        add = [t for n, t in by.items() if cfg["sources"][n]["type"] != "bobine"]
        if add:
            a, b = (sum(t[k] for t in add) for k in (0, 1))
            bad = lim is not None and b * 1e6 > lim
            over |= bad
            md.append(f"| **{label}** | **total hors bobine** | **{uV(a)}** | **{uV(b)}** | {'—' if lim is None else lim} | {'—' if lim is None else '**trop fort**' if bad else 'OK'} |")
            data["tensions_uV"][label] = {"premiere": a * 1e6, "toutes": b * 1e6, "limite": lim}
            print(f"{label:<22} {uV(a):>9} uV first harmonic {uV(b):>9} uV all" + ("  OVER THE LIMIT" if bad else ""))
    silent = [n for n in results if not specs.get(n)]
    if silent:
        md += ["", f"Pas de forme d'onde pour {', '.join(silent)} : seul le couplage est donné."]
    for name in results:
        if (out / f"champ_{safe(name)}.png").exists():
            md += ["", f"![{name}](champ_{safe(name)}.png)"]
    md += ["", "## Limites du calcul", "", "- Les sources s'ajoutent comme si elles étaient en phase : c'est un maximum.",
           "- Une bobine blindée ne publie pas ses fuites : la valeur suppose que **toute** son énergie fuit. Elle reste hors du total.",
           "- Absents du modèle : câbles, corps des connecteurs et des circuits, résonances du découplage, épaisseur du cuivre.",
           "- Sert à comparer deux routages ou deux placements. Ne remplace pas une mesure.", ""]
    (out / "champ.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "champ.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return over


# ------------------------------------------------------------------ known answer

def autotest_board():
    """Two parallel traces, 2 layers, 1 mm apart from the plane; and what theory says about them."""
    # A trace centred on mesh lines. The mesh gives too much capacitance, about 5 to 15 % at 0.2 mm, the more so for
    # a trace that falls between two lines: same error in a static calculation on the same grid, 3 % at 0.05 mm.
    h, d, L, w = 1.0, 3.2, 20.0, .5
    trace = lambda y: [[-L / 2 - .2, y - w / 2], [L / 2 + .2, y - w / 2], [L / 2 + .2, y + w / 2], [-L / 2 - .2, y + w / 2]]
    plane = [[-20, -15], [20, -15], [20, 15], [-20, 15]]
    pads = [{"ref": r, "pad": p, "net": r, "xy": [x, y], "layers": [0], "size": [.4, .4]} for r, y in (("A", -d / 2), ("B", d / 2)) for p, x in (("1", -L / 2), ("2", L / 2))]
    g = {"center": [0, 0], "size": [40, 30], "copper": [.035, .035], "dielectric": [h], "epsilon_r": [4.4], "loss_tangent": [0], "stackup_known": True,
         "layers": ["F.Cu", "B.Cu"], "barrels": [], "pads": pads, "outline": [{"out": plane, "holes": []}],
         "nets": {"A": [[trace(-d / 2)], []], "B": [[trace(d / 2)], []], "GND": [[], [plane]]},
         "tracks": [{"net": r, "layer": 0, "pts": [[-L / 2, y], [L / 2, y]]} for r, y in (("A", -d / 2), ("B", d / 2))]}
    cfg = {"sources": {"tension": {"type": "tension", "pastille": "A.1"}, "courant": {"type": "courant", "pastille": "A.1", "boucle": ["A.2"]}},
           "victimes": {"B": {"pastille": "B.1", "fermee_par": ["B.2"]}}}
    # mutual inductance: Neumann's integral over the two loops, the plane being replaced by their images
    s = (np.arange(400) + .5) / 400
    para = lambda a, length, gap: 1e-7 * length * length * np.mean(1 / np.sqrt(gap ** 2 + (a + length * (s[:, None] - s[None])) ** 2)) * 1e-3
    M = 2 * (para(0, L, d) - para(0, L, np.hypot(d, 2 * h)))                         # along the traces, images of both
    M += 2 * (para(0, 2 * h, d) - para(0, 2 * h, np.hypot(d, L)))                    # the two pairs of feet
    M /= 2                                                                          # half of the space is above the plane
    u = w / h                                                                       # microstrip, Hammerstad
    er = (4.4 + 1) / 2 + (4.4 - 1) / 2 * ((1 + 12 / u) ** -.5 + .04 * (1 - u) ** 2)
    z0 = 60 / np.sqrt(er) * np.log(8 / u + u / 4)
    open_end = .412 * h * (er + .3) / (er - .258) * (u + .264) / (u + .8)
    return g, cfg, {"tension": (L + w + 2 * open_end) * 1e-3 * np.sqrt(er) / 299792458 / z0, "courant": M}


# ------------------------------------------------------------------ command line

def safe(name):
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "source"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", nargs="?")
    ap.add_argument("out_dir")
    ap.add_argument("--config")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--maille", type=float)
    ap.add_argument("--sans-capot", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    a = ap.parse_args()
    out, folder = Path(a.out_dir).resolve(), Path(".")
    out.mkdir(parents=True, exist_ok=True)
    if a.autotest:
        g, cfg, theory = autotest_board()
    else:
        if not a.project_dir:
            ap.error("PROJECT_DIR is missing")
        project = Path(a.project_dir).resolve()
        conf = Path(a.config).resolve() if a.config else project / "Simulation/simulation.json"
        if not conf.exists():
            sys.exit(f"{conf} not found: start from assets/simulation.example.json")
        cfg, folder = json.loads(conf.read_text(encoding="utf-8")).get("champ"), project / "Simulation"
        if not cfg:
            sys.exit('no "champ" part in the configuration')
        if a.worker:
            g = json.loads((out / "geometrie.json").read_text(encoding="utf-8"))
        else:
            import kicad_check as kc
            from sim_chaleur import geometry
            with tempfile.TemporaryDirectory() as tmp:
                g = geometry(kc.project_files(project)[1], tmp)
            (out / "geometrie.json").write_text(json.dumps(g), encoding="utf-8")
    res = a.maille or cfg.get("maille_mm", .2)
    try:
        m = Model(g, cfg, res, not a.sans_capot)
        names = [a.worker] if a.worker else a.only.split(",") if a.only else list(cfg["sources"])
        if set(names) - set(cfg["sources"]):
            ap.error(f"sources: {', '.join(cfg['sources'])}")
        if a.worker:
            plan, sim = Plan(m, a.worker, quiet=True), out / "run" / safe(a.worker)
            sim.parent.mkdir(exist_ok=True)
            (out / f"{safe(a.worker)}.json").write_text(json.dumps(post(plan, run(m, plan, sim, a.threads), sim)), encoding="utf-8")
            return 0
        good = m.check()
        plans = {n: Plan(m, n) for n in names}
        for pad, rail in m.notes.items():
            print(f"  {pad} has no ground under it: referred to the {rail} plane")
        specs = {n: spectrum(s, folder) for n, s in cfg["sources"].items()}
    except Fault as e:
        sys.exit(f"{e}")
    if not good:
        sys.exit("the mesh does not reproduce the nets: use a smaller --maille")
    dt = .95 / 299792458 / np.sqrt(sum((1e3 / np.diff(q).min()) ** 2 for q in (m.x, m.y, m.z)))
    print(f"about {T_END / dt:.0f} time steps per source")
    if a.check:
        return 0
    if len({safe(n) for n in cfg["sources"]}) < len(cfg["sources"]):
        sys.exit("two sources have names that differ only by punctuation")

    # what changes the field, and only that: changing a waveform or a limit must not run everything again
    topo = lambda n: {"v": VERSION, "g": g, "maille": res, "capot": m.cover, "masse": m.gnd, "rails": m.rails, "fenetre": m.window[0].tolist() + m.window[1].tolist(),
                      "source": {k: cfg["sources"][n].get(k) for k in ("type", "pastille", "boucle", "piece", "taille_mm", "hauteurs_mm")},
                      "victimes": {k: {q: v.get(q) for q in ("pastille", "entre", "fermee_par")} for k, v in cfg["victimes"].items()}}
    key = {n: hashlib.sha256(json.dumps(topo(n), sort_keys=True).encode()).hexdigest() for n in cfg["sources"]}
    stored = lambda n: json.loads(q.read_text(encoding="utf-8")) if (q := out / f"{safe(n)}.json").exists() else {}
    threads = a.threads or max(1, min(8, (os.cpu_count() or 4) // (2 * max(1, min(a.jobs, len(names))))))

    def one(n):
        if stored(n).get("cle") == key[n]:
            print(f"{n}: already computed", flush=True)
            return
        (out / f"{safe(n)}.json").unlink(missing_ok=True)
        cmd = [sys.executable, "-I", str(Path(__file__).resolve()), *([] if a.autotest else [str(a.project_dir)]), str(out), "--worker", n, "--threads", str(threads),
               "--maille", str(res), *(["--autotest"] if a.autotest else []), *(["--config", a.config] if a.config else []), *(["--sans-capot"] if a.sans_capot else [])]
        t0 = time.time()
        with open(out / f"{safe(n)}.log", "w", encoding="utf-8") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        r = stored(n)
        if not r:
            print(f"{n}: FAILED, see {out / (safe(n) + '.log')}", flush=True)
            return
        (out / f"{safe(n)}.json").write_text(json.dumps({**r, "cle": key[n]}), encoding="utf-8")
        print(f"{n}: simulated in {(time.time() - t0) / 60:.1f} min", flush=True)

    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        list(ex.map(one, names))
    results = {n: r for n in cfg["sources"] if (r := stored(n)).get("cle") == key[n]}
    missing = [n for n in cfg["sources"] if n not in results]
    if not results:
        sys.exit("no source could be simulated")
    if a.autotest:
        ok = True
        for n, r in results.items():
            what, got, unit = ("capacitance of a trace", r["propre"], "pF") if n == "tension" else ("mutual inductance of two traces", abs(r["victimes"]["B"]["diff"]["k"]), "nH")
            scale, gap = 1e12 if unit == "pF" else 1e9, got / theory[n] - 1
            ok &= abs(gap) < .15
            print(f"{what}: {got * scale:.3f} {unit}, theory {theory[n] * scale:.3f} {unit} ({gap * 100:+.1f} %)")
        print("OK" if ok else "NOT OK: do not trust this installation")
        return 0 if ok else 1
    for n in results:
        try:
            picture(m, plans.get(n) or Plan(m, n, quiet=True), out / "run" / safe(n), out / f"champ_{safe(n)}.png")
        except (OSError, KeyError) as e:
            print(f"{n}: no picture ({e})")
    over = report(m, results, specs, out, missing)
    print(f"report: {out / 'champ.md'}")
    return 2 if missing else 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
