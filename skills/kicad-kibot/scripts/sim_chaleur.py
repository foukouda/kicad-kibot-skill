#!/usr/bin/env python3
"""Steady-state temperature map of a board, from its real copper, its vias and the losses of its parts.

Usage
  python -I sim_chaleur.py PROJECT_DIR OUT_DIR [--config FILE] [--cell MM]

Reads the "chaleur" part of PROJECT_DIR/Simulation/simulation.json (example: assets/simulation.example.json,
explained in references/simulations.md). OUT_DIR gets chaleur.md, chaleur.png and chaleur.json; the project is
never written to. Every run checks itself: heat out = heat in, a uniform case with a known answer, and a second,
coarser mesh. Exit code 1 when a part is over its limit. Needs numpy, scipy, pillow, matplotlib and KiCad 10.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kicad_check as kc  # noqa: E402
try:
    import matplotlib
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import LinearOperator, cg
except ImportError as e:
    sys.exit(f"{e.name} missing: {sys.executable} -m pip install numpy scipy pillow matplotlib")

K_CU, K_XY, K_Z, K_AIR, PLATING = 390.0, 0.8, 0.3, 0.026, 18e-6   # W/(m K), m


def geometry(pcb, tmp):
    cli = Path(kc.kicad_cli())
    py = next((p for p in (cli.with_name("python.exe"), cli.with_name("python3")) if p.exists()), sys.executable)
    out = Path(tmp) / "geo.json"
    r = subprocess.run([str(py), str(Path(__file__).with_name("pcb_geometrie.py")), str(pcb), str(out)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
    if r.returncode or not out.exists():
        sys.exit(f"geometry export failed:\n{r.stdout}\n{r.stderr}")
    return json.loads(out.read_text(encoding="utf-8"))


class Board:
    def __init__(self, g, cell):
        self.g, (self.w, self.h) = g, g["size"]
        self.nx, self.ny = max(8, round(self.w / cell)), max(8, round(self.h / cell))
        nx, ny, nl, sub = self.nx, self.ny, len(g["copper"]), 5
        hx, hy = self.w / nx, self.h / ny
        self.area = hx * hy * 1e-6
        self.X, self.Y = np.meshgrid((np.arange(nx) + .5) * hx - self.w / 2, (np.arange(ny) + .5) * hy - self.h / 2)
        px = lambda q: [((x + self.w / 2) / hx * sub - .5, (y + self.h / 2) / hy * sub - .5) for x, y in q]

        def raster(polys):
            """Share of each cell covered by [(polygon, 1 add / 0 remove)]."""
            im = Image.new("1", (nx * sub, ny * sub))
            d = ImageDraw.Draw(im)
            for q, v in polys:
                if len(q) > 2:
                    d.polygon(px(q), fill=v)
            return np.array(im, float).reshape(ny, sub, nx, sub).mean((1, 3))

        ring = [(o["out"], 1) for o in g["outline"]] + [(q, 0) for o in g["outline"] for q in o["holes"]]
        self.inside = raster(ring) >= .5 if ring else np.ones((ny, nx), bool)
        dz = [t * 1e-3 for t in g["dielectric"]]
        idx = np.arange(nl * ny * nx).reshape(nl, ny, nx)
        I, J, V = [], [], []

        def link(a, b, c):
            a, b, c = a.ravel(), b.ravel(), np.ravel(c)
            I.extend((a, b, a, b))
            J.extend((b, a, a, b))
            V.extend((-c, -c, c, c))

        for l in range(nl):
            copper = raster([(q, 1) for n in g["nets"].values() for q in n[l]])
            t = (dz[l - 1] / 2 if l else 0) + (dz[l] / 2 if l < nl - 1 else 0)
            k = np.where(self.inside, K_CU * g["copper"][l] * 1e-3 * copper + K_XY * t, 1e-12)
            link(idx[l][:, :-1], idx[l][:, 1:], 2 * k[:, :-1] * k[:, 1:] / (k[:, :-1] + k[:, 1:]) * hy / hx)
            link(idx[l][:-1], idx[l][1:], 2 * k[:-1] * k[1:] / (k[:-1] + k[1:]) * hx / hy)
        for l in range(nl - 1):
            link(idx[l], idx[l + 1], np.where(self.inside, K_Z * self.area / dz[l], 1e-12))
        for b in g["barrels"]:
            i, j = self.at(b["xy"])
            s = K_CU * np.pi * b["drill"] * 1e-3 * PLATING
            for l in range(*b["span"]):
                link(idx[l][j:j + 1, i:i + 1], idx[l + 1][j:j + 1, i:i + 1], [[s / dz[l]]])
        self.idx, self.nl, n = idx, nl, idx.size
        self.M = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(n, n)).tocsr()

    def at(self, xy):
        return (min(self.nx - 1, max(0, int((xy[0] + self.w / 2) / self.w * self.nx))),
                min(self.ny - 1, max(0, int((xy[1] + self.h / 2) / self.h * self.ny))))

    def pads(self, name):
        ref, _, num = name.partition(".")
        p = [a for a in self.g["pads"] if a["ref"] == ref and (not num or a["pad"] == num)]
        if not p:
            sys.exit(f"simulation.json: {name!r} is not on the board")
        return p

    def mask(self, p):
        m = (abs(self.X - p["xy"][0]) <= p["size"][0] / 2) & (abs(self.Y - p["xy"][1]) <= p["size"][1] / 2)
        if not m.any():
            i, j = self.at(p["xy"])
            m[j, i] = True
        return m

    def solve(self, h, losses, cover=None):
        """Rise above the air in K, per layer. h: W/(m2 K) on each face. losses: {part, part.pad or '*': W}."""
        top, bottom = np.where(self.inside, float(h), 0), np.where(self.inside, float(h), 0)
        if cover:
            q = [p["xy"] for p in self.pads(cover["ref"])]
            (x0, y0), (x1, y1) = np.min(q, 0), np.max(q, 0)
            top[(self.X > x0) & (self.X < x1) & (self.Y > y0) & (self.Y < y1) & self.inside] = 1 / (1 / h + cover["air_mm"] * 1e-3 / K_AIR)
        loss, q = np.zeros(self.idx.size), np.zeros(self.idx.size)
        loss[self.idx[0]] += top * self.area
        loss[self.idx[-1]] += bottom * self.area
        for name, p in losses.items():
            if name == "*":
                q[self.idx[0][self.inside]] += p / self.inside.sum()
                continue
            pads = self.pads(name)
            size = sum(a["size"][0] * a["size"][1] for a in pads)
            for a in pads:
                m = self.mask(a)
                q[self.idx[a["layers"][0]][m]] += p * a["size"][0] * a["size"][1] / size / m.sum()
        M = self.M + diags(loss)
        d = 1 / M.diagonal()
        x, bad = cg(M, q, x0=np.full(len(q), q.sum() / loss.sum()), rtol=1e-8, maxiter=30000, M=LinearOperator(M.shape, lambda z: d * z))
        if bad:
            sys.exit("the solver did not converge")
        return x.reshape(self.idx.shape), float((x * loss).sum())

    def hottest(self, T, name):
        return max(float(T[a["layers"][0]][self.mask(a)].max()) for a in self.pads(name))

    def mean(self, T, name):
        return float(np.mean([T[a["layers"][0]][self.mask(a)].mean() for a in self.pads(name)]))


def picture(b, res, amb, path):
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator
    n, e = len(res), (-b.w / 2, b.w / 2, -b.h / 2, b.h / 2)
    hi = max(float(r["T"][0].max()) for r in res) + amb
    fig, axs = plt.subplots(1, n, figsize=(6.6 * n + 1, 6.6 * b.h / b.w + 1), squeeze=False, constrained_layout=True)
    for ax, r in zip(axs[0], res):
        T = np.where(b.inside, r["T"][0] + amb, np.nan)
        im = ax.imshow(T, origin="lower", extent=e, cmap="inferno", vmin=amb, vmax=hi)
        cs = ax.contour(T, levels=MaxNLocator(8).tick_values(np.nanmin(T), np.nanmax(T)), origin="lower", extent=e, colors="w", linewidths=.5, alpha=.6)
        ax.clabel(cs, fmt="%g°", fontsize=8)
        for p in b.g["pads"]:
            if 0 in p["layers"]:
                ax.add_patch(plt.Rectangle((p["xy"][0] - p["size"][0] / 2, p["xy"][1] - p["size"][1] / 2), *p["size"], fc="none", ec="w", lw=.25, alpha=.5))
        for name in sorted({k.split(".")[0] for k in r["losses"]} - {"*"}):
            x, y = np.mean([p["xy"] for p in b.pads(name)], 0)
            ax.text(x, y, name, color="w", ha="center", va="center", fontsize=9, fontweight="bold", bbox=dict(fc="#000a", ec="none", pad=1.5))
        ax.set_title(f"{r['nom']}\nmax {np.nanmax(T):.1f} °C", fontweight="bold")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(im, ax=axs, shrink=.85, label=f"Dessus de la carte (°C), air à {amb:g} °C")
    fig.savefig(path, dpi=110)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--config")
    ap.add_argument("--cell", type=float, help="default: long side of the board / 170")
    a = ap.parse_args()
    project, out = Path(a.project_dir).resolve(), Path(a.out_dir).resolve()
    conf = Path(a.config or project / "Simulation/simulation.json")
    if not conf.exists():
        sys.exit(f"{conf} not found: start from assets/simulation.example.json")
    cfg = json.loads(conf.read_text(encoding="utf-8")).get("chaleur")
    if not cfg:
        sys.exit('no "chaleur" part in the configuration')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        g = geometry(kc.project_files(project)[1], tmp)
    cell = a.cell or max(g["size"]) / 170
    amb, limits, pairs = cfg.get("ambiante_C", 25), cfg.get("limites_C", {}), cfg.get("paires", [])
    fine, coarse = Board(g, cell), Board(g, cell * 1.6)
    U, _ = fine.solve(10, {"*": .2})
    uniform = float(U[0][fine.inside].mean()) / (.2 / (20 * fine.inside.sum() * fine.area)) - 1
    md = ["# Chaleur", "", f"Air à {amb:g} °C, {len(g['copper'])} couches, mailles de {cell:.2f} et {cell * 1.6:.2f} mm."
          + ("" if g["stackup_known"] else " **Empilage absent du PCB : épaisseurs supposées.**"), ""]
    res, over = [], False
    for c in cfg["cas"]:
        loss = {k: v / 1e3 for k, v in c["pertes_mW"].items()}
        P = sum(loss.values())
        T, heat = fine.solve(c["h"], loss, c.get("capot"))
        Tc, _ = coarse.solve(c["h"], loss, c.get("capot"))
        j, i = np.unravel_index(np.where(fine.inside, T[0], -1).argmax(), T[0].shape)
        mean, top = T[0][fine.inside].mean() + amb, T[0][fine.inside].max() + amb
        md += [f"## {c['nom']}", "", f"{P * 1e3:.0f} mW perdus, échange {c['h']:g} W/m²K par face. Moyenne {mean:.1f} °C, maximum "
               f"**{top:.1f} °C** en ({fine.X[j, i] + g['center'][0]:.1f}, {g['center'][1] - fine.Y[j, i]:.1f}) mm.", "",
               "| Pièce | Pertes (mW) | Carte sous la pièce (°C) | Maillage grossier (°C) | Limite (°C) | Verdict |", "|---|---|---|---|---|---|"]
        parts = {}
        for name in dict.fromkeys([k for k in (*loss, *limits) if k != "*"]):
            t, tc, lim = fine.hottest(T, name), coarse.hottest(Tc, name), limits.get(name)
            parts[name] = round(t + amb, 2)
            bad = lim is not None and t + amb > lim
            over |= bad
            note = "**trop chaud**" if bad else "OK" if lim is not None else "—"
            if abs(t - tc) > .15 * t:
                note += ", point local non convergé"
            md.append(f"| {name} | {loss.get(name, 0) * 1e3:.1f} | {t + amb:.1f} | {tc + amb:.1f} | {'—' if lim is None else f'{lim:g}'} | {note} |")
        if pairs:
            md += ["", "| Entre | Écart (°C) |", "|---|---|"] + [f"| {p} et {q} | {abs(fine.mean(T, p) - fine.mean(T, q)):.3f} |" for p, q in pairs]
        md += ["", f"Bilan : {heat / P * 100:.2f} % de la puissance ressort par les faces.", ""]
        print(f"{c['nom']}: {P * 1e3:.0f} mW, mean {mean:.1f} C, max {top:.1f} C, heat out {heat / P * 100:.2f} %")
        if abs(heat / P - 1) > .01:
            sys.exit("heat balance wrong by more than 1 %: result not usable")
        res.append({"nom": c["nom"], "T": T, "losses": loss, "parts": parts, "max": round(top, 2), "moyenne": round(mean, 2)})
    md += ["## Limites du calcul", "", f"- Cas uniforme de contrôle : {uniform * 100:+.2f} % de la valeur théorique.",
           "- Régime établi, échange uniforme avec l'air, sans câbles ni vis. L'échange `h` est supposé : c'est lui qui domine l'erreur.",
           "- C'est la température de la **carte** sous la pièce. La puce est plus chaude : ajouter pertes × RthJB de la fiche technique.", ""]
    print(f"uniform check: {uniform * 100:+.2f} % from theory")
    picture(fine, res, amb, out / "chaleur.png")
    (out / "chaleur.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "chaleur.json").write_text(json.dumps([{k: float(r[k]) if k in ("max", "moyenne") else r[k] for k in ("nom", "max", "moyenne", "parts")} for r in res],
                                                 indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"report: {out / 'chaleur.md'}")
    sys.exit(1 if over else 0)


if __name__ == "__main__":
    main()
