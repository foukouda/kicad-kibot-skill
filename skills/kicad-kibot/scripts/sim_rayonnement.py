#!/usr/bin/env python3
"""Radiated emissions of a board with its cables, 30 to 300 MHz, against the class A or B limit (openEMS). An estimate.

Usage
  python -I sim_rayonnement.py PROJECT_DIR OUT_DIR [--check] [--jobs N] [--threads N] [--config FILE]
  python -I sim_rayonnement.py --autotest OUT_DIR      # a half-wave dipole, whose resonance and gain are known

Reads the "rayonnement" part of PROJECT_DIR/Simulation/simulation.json (example: assets/simulation.example.json,
explained in references/simulations.md). The board is a plain ground plane with one straight wire per cable: at these
frequencies the cables radiate, not the tracks. One field run per place where noise gets in (a few minutes each, stored
in OUT_DIR); the waveforms only change the report. OUT_DIR gets rayonnement.md, .json and .png. The project is not
written to. Exit code 1 when a source passes the limit, 2 when a run is missing. Expect +/-10 dB: not a compliance test.
Needs the Python that has the openEMS and CSXCAD modules, numpy, scipy, matplotlib and h5py.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_champ import Fault, np, safe, spectrum  # noqa: E402

VERSION, R = 1, 10.0                          # VERSION is part of the key of stored runs
FREQ = np.arange(30e6, 301e6, 3e6)
STEP, MARGIN, FAR = 3.0, 1200.0, 65.0         # cells on the board, air before the absorbing layer, largest cell (mm)
LIMITS = {"B": (30.0, 37.0), "A": (40.0, 47.0)}  # EN 55011 group 1 and EN 55032, quasi-peak at 10 m, below and above 230 MHz
IMBALANCE = 1 / 7                             # share of a wire's voltage that drives the cable as a whole


def axis(lo, hi, below, above):
    """Fine lines on the board, growing cells outside; below and above: lengths of the cables on these two sides."""
    n = max(2, int(round((hi - lo) / STEP)))
    out = list(np.linspace(lo, hi, n + 1))
    for sign, cable in ((1, above), (-1, below)):
        edge, d, side = (hi if sign > 0 else lo), STEP, []
        x = edge
        for dist, cell in ([(cable, 50.0)] if cable else []) + [(cable + MARGIN + 8 * FAR, FAR)]:
            while abs(x - edge) < dist:
                d = min(d * 1.45, cell)
                x += sign * d
                side.append(x)
        out = out + side if sign > 0 else side[::-1] + out
    return np.array(out)


class Model:
    def __init__(self, size, cables):
        self.w, self.h = size
        self.cables = cables                  # name: {"xy", "cote", "longueur_m"}
        reach = {s: max([c["longueur_m"] * 1e3 for c in cables.values() if c["cote"] == s], default=0) for s in ("gauche", "droite", "bas", "haut")}
        self.x = axis(-self.w / 2, self.w / 2, reach["gauche"], reach["droite"])
        self.y = axis(-self.h / 2, self.h / 2, reach["bas"], reach["haut"])
        self.z = axis(0, 2 * STEP, 0, 0)
        self.k0 = self.at(self.z, 0)
        seen = {}
        for n, c in cables.items():
            key = (c["cote"], self.foot(c))
            if key in seen:
                raise Fault(f"cables {seen[key]} and {n} leave the board at the same place: keep one")
            seen[key] = n

    @staticmethod
    def at(lines, v):
        return int(np.argmin(np.abs(lines - v)))

    def foot(self, c):
        return self.at(self.y, c["xy"][1]) if c["cote"] in ("gauche", "droite") else self.at(self.x, c["xy"][0])

    def wire(self, c, gap):
        """Start and end of a cable, and the cell left open next to the board when the source sits there."""
        along_x, up = c["cote"] in ("gauche", "droite"), c["cote"] in ("droite", "haut")
        lines, half = (self.x, self.w / 2) if along_x else (self.y, self.h / 2)
        e, s, q = self.at(lines, half if up else -half), 1 if up else -1, self.foot(c)
        end = self.at(lines, s * (half + c["longueur_m"] * 1e3))
        pt = lambda i: [self.x[i], self.y[q], 0.0] if along_x else [self.x[q], self.y[i], 0.0]
        return pt(e + s * gap), pt(end), pt(e), "x" if along_x else "y"


def simulate(m, drive, sim, threads):
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    longest = max(c["longueur_m"] for c in m.cables.values())
    # a loop or a node stores far more energy near itself than it sends into the cables: no early stop for them
    fdtd = openEMS(EndCriteria=1e-5 if drive["type"] == "cable" else 1e-9, MaxTime=100e-9 * max(1, longest))
    fdtd.SetGaussExcite(200e6, 150e6)
    fdtd.SetBoundaryCond(["PML_8"] * 6)
    csx = ContinuousStructure()
    fdtd.SetCSX(csx)
    g = csx.GetGrid()
    g.SetDeltaUnit(1e-3)
    for a, lines in zip("xyz", (m.x, m.y, m.z)):
        g.AddLine(a, lines)
    i0, i1, j0, j1 = m.at(m.x, -m.w / 2), m.at(m.x, m.w / 2), m.at(m.y, -m.h / 2), m.at(m.y, m.h / 2)
    csx.AddMetal("board").AddBox([m.x[i0], m.y[j0], 0], [m.x[i1], m.y[j1], 0], priority=10)
    wires, up, area = csx.AddMetal("cables"), float(m.z[m.k0 + 1]), None
    for n, c in m.cables.items():
        driven = drive["type"] == "cable" and drive["cable"] == n
        a, b, edge, way = m.wire(c, 1 if driven else 0)
        wires.AddBox(a, b, priority=10)
        if driven:
            lo, hi = sorted((a, edge))
            port = fdtd.AddLumpedPort(1, 50, lo, hi, way, excite=1.0, priority=20)
    if drive["type"] != "cable":
        src = csx.AddMetal("source")
        i = int(np.clip(m.at(m.x, drive["xy"][0]), i0 + 1, i1 - 1))
        j = int(np.clip(m.at(m.y, drive["xy"][1]), j0 + 1, j1 - 1))
        port = fdtd.AddLumpedPort(1, 50, [m.x[i], m.y[j], 0], [m.x[i], m.y[j], up], "z", excite=1.0, priority=20)
        if drive["type"] == "boucle":         # larger than the real loop, brought back to its area in the report
            k = j + (2 if j < (j0 + j1) / 2 else -2)
            src.AddBox([m.x[i], m.y[j], up], [m.x[i], m.y[k], up], priority=10)
            src.AddBox([m.x[i], m.y[k], 0], [m.x[i], m.y[k], up], priority=10)
            area = abs(m.y[k] - m.y[j]) * up
        else:
            ni, nj = (max(1, int(round(s / STEP))) for s in drive["taille_mm"])
            a, b = int(np.clip(i - ni // 2, i0, i1 - ni)), int(np.clip(j - nj // 2, j0, j1 - nj))
            src.AddBox([m.x[min(a, i)], m.y[min(b, j)], up], [m.x[max(a + ni, i)], m.y[max(b + nj, j)], up], priority=10)
    box = fdtd.CreateNF2FFBox()
    fdtd.Run(str(sim), cleanup=True, verbose=0, numThreads=threads)
    port.CalcPort(str(sim), FREQ)
    ff = box.CalcNF2FF(str(sim), FREQ, np.arange(0, 181, 15.), np.arange(0, 360, 15.), radius=R)
    e, z, prad = np.array([np.max(q) for q in ff.E_norm]), port.uf_tot / port.if_tot, np.ravel(ff.Prad)
    last = max(1, len(port.ut_tot) // 20)
    return {"f": FREQ.tolist(), "h": (e / np.abs(port.if_tot if drive["type"] == "boucle" else port.uf_tot)).tolist(), "aire_mm2": area,
            "zr": z.real.tolist(), "zi": z.imag.tolist(), "bilan": (prad / (0.5 * np.real(port.uf_tot * np.conj(port.if_tot)))).tolist(),
            "directivite": (e ** 2 * 4 * np.pi * R ** 2 / (2 * 376.73 * prad)).tolist(),
            "reste": float(np.abs(port.ut_tot[-last:]).max() / np.abs(port.ut_tot).max())}


def level(s, r, folder):
    """Frequencies and dBuV/m at 10 m, with the ground reflection at its worst (+6 dB)."""
    f, a = spectrum(s, folder, 300e6)
    keep = (f >= 30e6) & (f <= 300e6)
    if not keep.any():
        raise Fault("a source has no harmonic between 30 and 300 MHz: \"harmoniques\" is too short, use a waveform")
    f, a = f[keep], a[keep]
    w = 2 * np.pi * f
    if "raw" in s and "front_ns" in s:        # edges of the real circuit, slower than those of the model
        a = a / np.sqrt(1 + (np.pi * f * s["front_ns"] * 1e-9) ** 2)
    if "par_condensateur" in s:               # a node voltage that reaches the supply through a stray capacitance
        q = s["par_condensateur"]
        a = a * w * q["c_pF"] * 1e-12 * np.hypot(w * q.get("esl_nH", .5) * 1e-9, q.get("esr_mohm", 5) * 1e-3)
    if "filtre" in s:
        a = a / np.sqrt(1 + (w * s["filtre"]["r_ohm"] * s["filtre"]["c_pF"] * 1e-12) ** 2)
    a = a * (s.get("desequilibre", IMBALANCE) if s["type"] == "cable" else s["aire_mm2"] / r["aire_mm2"] if s["type"] == "boucle" else 1)
    return f, 20 * np.log10(np.maximum(a * np.exp(np.interp(f, r["f"], np.log(r["h"]))) * 2 * 1e6, 1e-6))


def limit(f, cls):
    return np.where(f < 230e6, *LIMITS[cls])


def picture(lines, cls, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.5, 5.2), constrained_layout=True)
    for (n, (f, l)), c in zip(lines.items(), ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#7a52c7", "#c2427f"] * 5):
        ax.plot(f / 1e6, l, ".-", lw=1.2, ms=3, color=c, label=n)
    g = np.array([30e6, 229.9e6, 230e6, 300e6])
    ax.plot(g / 1e6, limit(g, cls), "k--", lw=1.6, label=f"limite classe {cls}, 10 m")
    ax.fill_between(g / 1e6, limit(g, cls) - 10, limit(g, cls), color="k", alpha=.08, lw=0, label="incertitude du calcul")
    top = max(60, 5 + max(l.max() for _, l in lines.values()))
    ax.set(xscale="log", xlim=(30, 300), ylim=(-40, top), xlabel="Fréquence (MHz)", ylabel="Champ à 10 m (dBµV/m)", title="Rayonnement estimé de la carte et de ses câbles")
    ax.set_xticks([30, 50, 100, 200, 300], ["30", "50", "100", "200", "300"])
    ax.minorticks_off()
    ax.grid(color="#e4e3df")
    ax.legend(fontsize=8, loc="lower left")
    fig.savefig(out, dpi=120)
    plt.close(fig)


def drive_of(s, g):
    """What the field run depends on: the place and the kind of source, not its waveform."""
    if s["type"] == "cable":
        return {"type": "cable", "cable": s["cable"]}
    name = s.get("pastille") or s.get("piece")
    ref, _, num = name.partition(".")
    p = [a["xy"] for a in g["pads"] if a["ref"] == ref and (not num or a["pad"] == num)]
    if not p:
        raise Fault(f"{name!r} is not on the board")
    d = {"type": s["type"], "xy": np.mean(p, 0).round(2).tolist()}
    return d if s["type"] == "boucle" else {**d, "taille_mm": s["taille_mm"]}


def place(cables, g):
    out, (w, h) = {}, g["size"]
    for n, c in cables.items():
        p = [a["xy"] for a in g["pads"] if a["ref"] == n]
        if not p:
            raise Fault(f"cable {n!r}: no such connector on the board")
        x, y = np.mean(p, 0)
        near = {"gauche": x + w / 2, "droite": w / 2 - x, "bas": y + h / 2, "haut": h / 2 - y}
        out[n] = {"xy": [round(float(x), 2), round(float(y), 2)], "cote": c.get("cote") or min(near, key=near.get), "longueur_m": c["longueur_m"]}
    return out


def autotest_case():
    cables = {"A": {"xy": [0, -3], "cote": "bas", "longueur_m": 1.0}, "B": {"xy": [0, 3], "cote": "haut", "longueur_m": 1.0}}
    return Model([6, 6], cables), {"dipole": {"type": "cable", "cable": "A"}}


def autotest_result(r):
    f, zi, zr = (np.array(r[k]) for k in ("f", "zi", "zr"))
    i = np.flatnonzero((zi[:-1] < 0) & (zi[1:] >= 0))
    if not len(i):
        print("no resonance found\nNOT OK")
        return 1
    f0 = f[i[0]] - zi[i[0]] * (f[i[0] + 1] - f[i[0]]) / (zi[i[0] + 1] - zi[i[0]])
    ok = True
    for what, v, th, tol in (("resonance (MHz)", f0 / 1e6, .47 * 299.79 / 2.006, .08), ("resistance (ohm)", np.interp(f0, f, zr), 73, .2),
                             ("directivity", np.interp(f0, f, r["directivite"]), 1.64, .08), ("radiated / injected power", np.interp(f0, f, r["bilan"]), 1, .08)):
        good = abs(v / th - 1) < tol
        ok &= good
        print(f"{what:<28}{v:8.2f}  theory {th:7.2f}  {(v / th - 1) * 100:+5.1f} %  {'ok' if good else 'WRONG'}")
    print("OK" if ok else "NOT OK: do not trust this installation")
    return 0 if ok else 1


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", nargs="?")
    ap.add_argument("out_dir")
    ap.add_argument("--config")
    ap.add_argument("--check", action="store_true", help="cables, sources and size of the runs, without running")
    ap.add_argument("--autotest", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    a = ap.parse_args()
    out = Path(a.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.worker:
        job = json.loads((out / f"{a.worker}.job").read_text(encoding="utf-8"))
        r = simulate(Model(job["size"], job["cables"]), job["drive"], out / "run" / a.worker, a.threads)
        (out / f"{a.worker}.json").write_text(json.dumps({**r, "cle": job["cle"]}), encoding="utf-8")
        return 0
    cfg, folder = {}, Path(".")
    try:
        if a.autotest:
            m, drives = autotest_case()
        else:
            if not a.project_dir:
                ap.error("PROJECT_DIR is missing")
            project = Path(a.project_dir).resolve()
            conf, folder = Path(a.config).resolve() if a.config else project / "Simulation/simulation.json", project / "Simulation"
            if not conf.exists():
                sys.exit(f"{conf} not found: start from assets/simulation.example.json")
            cfg = json.loads(conf.read_text(encoding="utf-8")).get("rayonnement")
            if not cfg:
                sys.exit(f'no "rayonnement" part in {conf}')
            cls = cfg.get("classe", "B")
            if cls not in LIMITS or not cfg.get("cables") or not cfg.get("sources"):
                sys.exit('"rayonnement" needs "cables", "sources" and "classe" A or B')
            import kicad_check as kc
            from sim_chaleur import geometry
            with tempfile.TemporaryDirectory() as tmp:
                g = geometry(kc.project_files(project)[1], tmp)
            m, drives = Model(g["size"], place(cfg["cables"], g)), {}
            for n, s in cfg["sources"].items():
                if s["type"] not in ("cable", "boucle", "noeud") or (s["type"] == "cable" and s["cable"] not in m.cables):
                    raise Fault(f"{n}: type must be cable (with a cable of the list), boucle or noeud")
                if not spectrum(s, folder, 300e6):
                    raise Fault(f"{n}: no waveform")
                drives[n] = drive_of(s, g)
    except Fault as e:
        sys.exit(str(e))
    # several sources can share one field run
    keys = {n: hashlib.sha256(json.dumps([VERSION, m.w, m.h, m.cables, d], sort_keys=True).encode()).hexdigest() for n, d in drives.items()}
    runs = {keys[n]: ("cable_" + safe(d["cable"]) if d["type"] == "cable" else safe(n), d) for n, d in drives.items()}
    cells = len(m.x) * len(m.y) * len(m.z)
    for n, c in m.cables.items():
        print(f"cable {n}: {c['longueur_m']:g} m, {c['cote']}")
    print(f"board {m.w:g} x {m.h:g} mm, {cells / 1e6:.2f} M cells, {len(runs)} field run(s) for {len(drives)} source(s)", flush=True)
    if a.check:
        return 0
    threads = a.threads or max(1, min(8, (os.cpu_count() or 4) // (2 * max(1, min(a.jobs, len(runs))))))

    def stored(key):
        p = out / f"{runs[key][0]}.json"
        r = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        return r if r.get("cle") == key else None

    def one(key):
        name, d = runs[key]
        if stored(key):
            print(f"{name}: already computed", flush=True)
            return
        (out / "run").mkdir(exist_ok=True)
        (out / f"{name}.job").write_text(json.dumps({"size": [m.w, m.h], "cables": m.cables, "drive": d, "cle": key}), encoding="utf-8")
        t0 = time.time()
        with open(out / f"{name}.log", "w", encoding="utf-8") as log:
            subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), str(out), "--worker", name, "--threads", str(threads)],
                           stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        print(f"{name}: simulated in {(time.time() - t0) / 60:.1f} min" if stored(key) else f"{name}: FAILED, see {out / (name + '.log')}", flush=True)

    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        list(ex.map(one, runs))
    if a.autotest:
        r = stored(keys["dipole"])
        return autotest_result(r) if r else 2
    lines, rows, data, missing, over, doubts = {}, [], {}, [], False, []
    for n, s in cfg["sources"].items():
        r = stored(keys[n])
        if not r:
            missing.append(n)
            continue
        lines[n] = f, l = level(s, r, folder)
        gap = limit(f, cls) - l
        k = int(np.argmin(gap))
        over |= bool(gap[k] < 0)
        # the power balance is only meaningful where the source really radiates
        if r["reste"] > .05 or (s["type"] == "cable" and abs(np.median(r["bilan"]) - 1) > .15):
            doubts.append(n)
        rows.append(f"| {n} | {f[k] / 1e6:.0f} MHz | {l[k]:.0f} | {gap[k]:+.0f} dB | {'**dépasse**' if gap[k] < 0 else 'incertain' if gap[k] < 10 else 'OK'} |")
        data[n] = {"frequence_MHz": f[k] / 1e6, "niveau_dBuV_m": float(l[k]), "marge_dB": float(gap[k])}
    if not lines:
        sys.exit("no field run could be made")
    picture(lines, cls, out / "rayonnement.png")
    md = ["# Rayonnement estimé, 30 à 300 MHz", "", f"Limite : classe {cls}, quasi-crête à 10 m. Câbles : " +
          ", ".join(f"{n} {c['longueur_m']:g} m" for n, c in m.cables.items()) + ". **Ce n'est pas un essai de conformité** : compter ±10 dB.", "",
          "| Source | Pire fréquence | Niveau (dBµV/m) | Marge | Verdict |", "|---|---|---|---|---|", *rows, ""]
    if missing:
        md += [f"**Incomplet** : pas de résultat pour {', '.join(missing)}.", ""]
    if doubts:
        md += [f"**À reprendre** : le calcul du champ n'est pas propre pour {', '.join(doubts)} (signal restant ou bilan de puissance).", ""]
    md += ["![Rayonnement](rayonnement.png)", "", "« Incertain » : moins de 10 dB de marge, le calcul ne peut pas trancher.", "",
           "Supposé : câbles droits, sans blindage qui travaille ; une horloge qui tourne tout le temps ; réflexion du sol au pire. Chaque source est comparée seule.", "",
           "Absent : l'appareil au bout du câble, les résonances d'un nœud qui commute, les émissions conduites, l'immunité.", ""]
    (out / "rayonnement.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "rayonnement.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(md))
    print(f"report: {out / 'rayonnement.md'}")
    return 2 if missing else 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
