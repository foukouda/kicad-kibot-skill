#!/usr/bin/env python3
"""Cable, hot plug, converter ripple and ESD: the checks of a board at its connectors.

Usage
  python -I sim_circuit.py PROJECT_DIR OUT_DIR [--only branchement,esd,ondulation,bus] [--config FILE]

  branchement  supply plugged in live through a cable: peak voltage and current, with and without ferrite (LTspice)
  esd          IEC 61000-4-2 contact discharge into a connector pin: current into the circuit, with and without TVS (LTspice)
  ondulation   converter input current that comes back into the supply cable, with and without ferrite
  bus          fastest clock of a bus over a cable, and what slows or filters its harmonics from 30 to 300 MHz

Reads PROJECT_DIR/Simulation/simulation.json (example: assets/simulation.example.json, explained in
references/simulations.md); a part that is absent is reported as not done. OUT_DIR gets circuit.md, circuit.json and
the LTspice files. Exit code 1 when a limit is passed. Needs numpy; LTspice from $LTSPICE or its usual folders.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import numpy as np
except ImportError:
    sys.exit(f"numpy missing: {sys.executable} -m pip install numpy")
from ltraw import read_raw  # noqa: E402

L_M, R_M, T_M = 0.7e-6, 0.2, 5.0        # cable, go and return: H/m, ohm/m, ns/m
CAP = ".subckt cap a b\n.param c=1u\nC1 a x {c}\nR1 x y 20m\nL1 y b 0.8n Rser=0\n.ends\n"


def ltspice():
    for c in (os.environ.get("LTSPICE"), shutil.which("LTspice"), os.path.expandvars(r"%LOCALAPPDATA%\Programs\ADI\LTspice\LTspice.exe"),
              r"C:\Program Files\ADI\LTspice\LTspice.exe", "/Applications/LTspice.app/Contents/MacOS/LTspice"):
        if c and Path(c).exists():
            return c
    sys.exit("LTspice not found: set LTSPICE, or use --only ondulation,bus")


def simulate(jobs, out):
    """Run {name: netlist}; returns {name: {trace: values}}."""
    exe = ltspice()

    def one(name):
        (out / f"{name}.cir").write_text(jobs[name], encoding="ascii")
        raw = out / f"{name}.raw"
        raw.unlink(missing_ok=True)
        subprocess.run([exe, "-b", f"{name}.cir"], cwd=out, timeout=120, stdin=subprocess.DEVNULL, capture_output=True)
        if not raw.exists():
            sys.exit(f"LTspice failed on {name}: see {out / (name + '.log')}")
        return {k: np.real(v) for k, v in read_raw(str(raw)).items()}

    with ThreadPoolExecutor(4) as ex:
        return dict(zip(jobs, ex.map(one, jobs)))


def cases(c):
    return [(m, fb) for m in c["cable_m"] for fb in ([None, c["ferrite"]] if c.get("ferrite") else [None])]


def hot_plug(c, out):
    jobs, keys = {}, {}
    for m, fb in cases(c):
        n = f"branchement_{m:g}m_{'ferrite' if fb else 'sans'}".replace(".", "p", 1)
        keys[n] = (m, fb)
        bead = (f"Rfb h2 h3 {fb['rdc_ohm']}\nLfb h3 out {fb['l_uH']}u Rser=0\nRfp h3 out {fb['r_ohm']}\nCfp h3 out 1p\n" if fb else "Rz h2 out 1u\n")
        jobs[n] = (f"* hot plug\nV1 h0 0 {c['tension_V']} Rser={c['r_source_ohm']}\nS1 h0 h1 k 0 sw\nVk k 0 PWL(0 0 10u 0 10.01u 1)\n"
                   f".model sw SW(Ron=10m Roff=10Meg Vt=.5)\nLc h1 h2 {L_M * m:g} Rser={R_M * m:g}\n{bead}"
                   + "".join(f"C{i} out 0 {x['uF']}u Rser={x['esr_mohm']}m\n" for i, x in enumerate(c["condensateurs"]))
                   + f"Rl out 0 {c['charge_ohm']}\n.tran 0 200u 0 5n\n.options plotwinsize=0\n.end\n")
    rows = []
    for n, d in simulate(jobs, out).items():
        m, fb = keys[n]
        v = float(d["v(out)"].max())
        rows.append([f"{m:g} m", "oui" if fb else "non", f"{v:.2f} V", f"{np.abs(d['i(v1)']).max():.1f} A",
                     "OK" if v <= c["limite_V"] else "**trop haut**"])
    return ["Câble", "Ferrite", "Tension maximale", "Courant maximal", f"Limite {c['limite_V']:g} V"], rows, []


def esd(c, out):
    kv, z = c["niveau_kV"] / 4, c["tvs"]
    wave = lambda i, a, b: (f"{i / np.exp(-(a / b) * (1.8 * b / a) ** (1 / 1.8)):.6g}"
                            f"*((time+1p)/{a}n)**1.8/(1+((time+1p)/{a}n)**1.8)*exp(-time/{b}n)")
    jobs, keys = {}, {}
    for i, (pin, p) in enumerate(c["broches"].items()):
        for tvs in (False, True):
            n = f"esd_{i}_{re.sub(r'[^A-Za-z0-9]', '', pin)}{'_tvs' if tvs else ''}"
            keys[n] = (pin, tvs)
            clamp = (f"Lz p z {z['l_nH']}n Rser=0\nDz z 0 tv\nDy 0 z tn\n.model tv D(Ron={z['r_ohm']} Roff=100Meg Vfwd={z['vf_V']})\n"
                     f".model tn D(Ron={z['r_ohm']} Roff=100Meg Vfwd=0.7)\n") if tvs else ""
            jobs[n] = (f"* esd {i}\n{CAP}" + "\n".join(p["reseau"]) + f"\nBg 0 p I={wave(16.6 * kv, 1.1, 2)}+{wave(9.3 * kv, 12, 37)}\nRg p 0 10k\n"
                       f"Dh q vh cl\nVh vh 0 {p['rail_V']}\nDl 0 q cl\n.model cl D(Ron=1 Roff=100Meg Vfwd=0.6)\n{clamp}"
                       ".tran 0 150n 0 20p\n.options plotwinsize=0\n.end\n")
    got = {keys[n]: float((np.abs(d["i(dh)"]) + np.abs(d["i(dl)"])).max()) for n, d in simulate(jobs, out).items()}
    return (["Broche", "Sans protection", "Avec protection", f"Limite supposée {c['limite_A']:g} A"],
            [[p, f"{got[p, False]:.2f} A", f"{got[p, True]:.2f} A", "OK" if got[p, True] <= c["limite_A"] else "**trop fort**"] for p in c["broches"]], [])


def ripple(c, sup):
    """Divider between the board capacitors and the cable, at the harmonics of the converter (peak values in)."""
    w = 2j * np.pi * c["frequence_MHz"] * 1e6 * np.arange(1, len(c["harmoniques_mA"]) + 1)
    amps = np.array(c["harmoniques_mA"]) * 1e-3 / np.sqrt(2)
    par = lambda *z: 1 / sum(1 / x for x in z)
    caps = par(*[1 / (w * x["uF"] * 1e-6) + x["esr_mohm"] * 1e-3 + w * x.get("esl_nH", 0.8) * 1e-9 for x in sup["condensateurs"]])
    rows = []
    for m, fb in cases(sup):
        z = sup["r_source_ohm"] + w * L_M * m + R_M * m
        if fb:
            z = z + fb["rdc_ohm"] + par(w * fb["l_uH"] * 1e-6, fb["r_ohm"], 1 / (w * 1e-12))
        i = np.abs(amps * caps / (caps + z)) * 1e6
        rows.append([f"{m:g} m", "oui" if fb else "non", f"{i[0]:.3g} µA", f"{np.sqrt((i ** 2).sum()):.3g} µA"])
    return ["Câble", "Ferrite", f"À {c['frequence_MHz']:g} MHz (eff.)", "Toutes harmoniques (eff.)"], rows, []


def line(m, c_near, r_drv, edge, c_far=10e-12, z0=110.0):
    """Delay in ns, to 70 % at the far end of a cable driven from the board."""
    dt, end = 2.5e-11, 600e-9
    n = max(1, int(round(m * T_M * 1e-9 / dt)))
    fwd, back, v1, v2, last = np.zeros(n), np.zeros(n), 0.0, 0.0, 0.0     # circular delay lines
    for k, t in enumerate(np.arange(0, end, dt)):
        j = k % n
        to_near, to_far = back[j], fwd[j]
        v1 += dt / c_near * ((min(1, t / edge) - v1) / r_drv - (v1 - 2 * to_near) / z0)
        v2 += dt / c_far * (-(v2 - 2 * to_far) / z0)
        fwd[j], back[j] = v1 - to_near, v2 - to_far
        if v2 < .7:
            last = t
    if last > end - 10e-9:
        sys.exit("bus: the line never settles, check the resistances and capacitances")
    return last * 1e9


def bus(c):
    fs, src, flt, rows = c["frequence_MHz"] * 1e6, c["sortie_carte"], c.get("filtre_hote"), []
    n = np.arange(1, 2 * int(300e6 / fs) + 1, 2)
    n = n[(n * fs >= 30e6) & (n * fs <= 300e6)]
    if not len(n):
        sys.exit("bus: no odd harmonic between 30 and 300 MHz")

    def spectrum(edge_ns, rc):
        v = 2 * c["tension_V"] / (np.pi * n) / np.sqrt(1 + (np.pi * n * fs * edge_ns * 1e-9) ** 2)
        if rc:
            v = v / np.sqrt(1 + (2 * np.pi * n * fs * rc["r_ohm"] * rc["c_pF"] * 1e-12) ** 2)
        return 20 * np.log10(v)

    for m in c["cable_m"]:
        delay = line(m, src["c_pF"] * 1e-12, src["r_ohm"], 5e-9)
        extra = flt["r_ohm"] * flt["c_pF"] * 1e-3 * 1.2 if flt else 0     # the clock reaches the board later: RC to 70 %
        top = [500 / (c["retard_max_ns"] + m * T_M + delay + c["setup_ns"] + e) for e in (0, extra)]
        rows.append([f"{m:g} m", f"{top[0]:.1f} MHz", f"{top[1]:.1f} MHz" if flt else "—", f"{c['frequence_MHz']:g} MHz",
                     "OK" if min(top) >= c["frequence_MHz"] else "**trop rapide**"])
    ref = spectrum(c["front_ns"], None)
    cut = ([("filtre côté hôte", c["front_ns"], flt)] if flt else []) + [("fronts 2 fois plus lents", 2 * c["front_ns"], None)]
    more = ["", "Baisse des harmoniques de l'horloge au départ du câble, de 30 à 300 MHz :", "", "| Changement | Pire raie | Moyenne |", "|---|---|---|"]
    more += [f"| {t} | {ref.max() - spectrum(e, x).max():.0f} dB | {(ref - spectrum(e, x)).mean():.0f} dB |" for t, e, x in cut]
    return ["Câble", "Horloge maximale", "Avec le filtre côté hôte", "Prévue", "Verdict"], rows, more


PARTS = {   # name: (title, part of simulation.json, what to know)
    "branchement": ("Branchement à chaud", "alimentation", "La ferrite est supposée linéaire : elle sature au pic de courant, l'effet réel sur le courant est plus faible."),
    "esd": ("Décharge électrostatique", "esd", "Les protections internes du circuit sont supposées (1 Ω vers les rails). Utile pour comparer, pas pour garantir."),
    "ondulation": ("Ondulation du convertisseur dans le câble", "ondulation", "Ordre de grandeur : donner aux condensateurs leur valeur réelle sous tension."),
    "bus": ("Bus sur câble", "bus", "La baisse porte sur la source, pas sur le champ rayonné. Un câble plus court s'y ajoute."),
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--only")
    ap.add_argument("--config")
    a = ap.parse_args()
    out, conf = Path(a.out_dir).resolve(), Path(a.config or Path(a.project_dir) / "Simulation/simulation.json")
    if not conf.exists():
        sys.exit(f"{conf} not found: start from assets/simulation.example.json")
    cfg = json.loads(conf.read_text(encoding="utf-8"))
    want = a.only.split(",") if a.only else list(PARTS)
    if set(want) - set(PARTS):
        ap.error(f"--only: one or more of {', '.join(PARTS)}")
    out.mkdir(parents=True, exist_ok=True)
    md, res, bad = ["# Câbles, alimentation et décharges", ""], {}, False
    for p in want:
        title, part, note = PARTS[p]
        md += [f"## {title}", ""]
        c = cfg.get(part)
        if not c or (p == "ondulation" and not cfg.get("alimentation")):
            print(f"{p}: NOT DONE, absent from {conf.name}")
            md += ["**Non fait** : absent de la configuration.", ""]
            continue
        head, rows, more = {"branchement": lambda: hot_plug(c, out), "esd": lambda: esd(c, out),
                            "ondulation": lambda: ripple(c, cfg["alimentation"]), "bus": lambda: bus(c)}[p]()
        res[p] = [dict(zip(head, r)) for r in rows]
        bad |= any("**" in x for r in rows for x in r)
        md += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows] + more + ["", note, ""]
        print(f"{p}:\n" + "\n".join("    " + "  ".join(f"{x:<22}" for x in r) for r in [head] + rows) + "\n".join(more))
    (out / "circuit.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "circuit.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"report: {out / 'circuit.md'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
