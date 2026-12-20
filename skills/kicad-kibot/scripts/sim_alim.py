#!/usr/bin/env python3
"""Power supplies of a board: start-up, ripple, regulators, input filters, and the limits of its own LTspice files.

Usage
  python -I sim_alim.py PROJECT_DIR OUT_DIR [--only convertisseurs,ldo,filtres,schemas] [--config FILE] [--garder]
  python -I sim_alim.py --autotest OUT_DIR        # a buck and a boost against the textbook formulas

  convertisseurs  boost or buck, switching model in LTspice: start-up, output ripple, inductor current, harmonics
  ldo             ripple after a linear regulator, from the rejection curve of its data sheet; margin and heat
  filtres         cut-off of a differential RC input filter
  schemas         runs .asc files of the project on a copy and checks their .meas results against limits

Reads the "alim" part of PROJECT_DIR/Simulation/simulation.json (assets/simulation.example.json, explained in
references/simulations.md). The project is not written to. OUT_DIR gets alim.md, alim.json and the LTspice files; the
large .raw files are deleted unless --garder. Exit code 1 when a limit is passed. Needs numpy and LTspice.
The converter is a generic current-mode model, not the manufacturer's: good for ripple and currents, not for stability.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_circuit import ltspice, np  # noqa: E402
from ltraw import read_raw  # noqa: E402

PARTS = ("convertisseurs", "ldo", "filtres", "schemas")


def batch(exe, folder, name, timeout=580):
    try:
        subprocess.run([exe, "-b", name], cwd=folder, timeout=timeout, stdin=subprocess.DEVNULL, capture_output=True)
    except subprocess.TimeoutExpired:
        sys.exit(f"{name}: LTspice still running after {timeout} s, see {folder}")


def capacitors(node, caps):
    """Capacitors with their series resistance and inductance. The inductance is damped far above the 20 MHz of the
    report: ringing at some GHz would only force tiny time steps."""
    text = ""
    for i, c in enumerate(caps):
        esl, mid = c.get("esl_nH", 0.5), f"{node}c{i}"
        text += f"C{node}{i} {node} {mid if esl else 0} {c['uF']}u Rser={c.get('esr_mohm', 5)}m Cpar=0\n"
        text += f"L{node}{i} {mid} 0 {esl}n Rser=0\nRd{node}{i} {mid} 0 0.5\n" if esl else ""
    return text


def netlist(c):
    """Peak-current-mode converter. The current is sensed in the switch, as most integrated ones do."""
    boost, f, L = c["type"] == "boost", c["frequence_MHz"] * 1e6, c["l_uH"] * 1e-6
    vin, vout, iout = c["entree_V"], c["sortie_V"], c["charge_mA"] * 1e-3
    d = 1 - vin / vout if boost else vout / vin
    q = {"gm_uS": 100, "ri_ohm": 0.12, "vref_V": min(1.2, vout / 2), "rds_ohm": 0.1, "rl_mohm": 50, "vf_V": 0.35, "rd_ohm": 0.1, "ipfm_A": 0, "c_sw_pF": 100, **c}
    down = ((vout - vin) if boost else vout) / L / f             # fall of the inductor current in one period
    cout = sum(x["uF"] for x in c["sortie"]) * 1e-6
    if "comp" in c:
        rc, cc = c["comp"]["r_kohm"] * 1e3, c["comp"]["c_nF"] * 1e-9
    else:                                                        # crossover well below the switching frequency
        fc = f / 40
        if boost:
            fc = min(fc, (vout / iout) * (1 - d) ** 2 / (2 * math.pi * L) / 5)
        rc = 2 * math.pi * fc * cout * q["ri_ohm"] * vout / (q["vref_V"] * q["gm_uS"] * 1e-6 * ((1 - d) if boost else 1))
        cc = 5 / (2 * math.pi * fc * rc)
    ss = c["demarrage_ms"] * 1e-3
    stop = c.get("duree_ms", 4 * c["demarrage_ms"] + 1) * 1e-3 + 100 / f
    power = (f"L1 in sw {L:g} Rser={q['rl_mohm']}m\nVsns sw si 0\nS1 si 0 q 0 swn\nD1 sw out dr\n" if boost else
             f"Vsns in si 0\nS1 si sw q 0 swn\nD1 0 sw dr\nL1 sw out {L:g} Rser={q['rl_mohm']}m\n")
    text = (f"* generic {c['type']} converter\nVin in0 0 PWL(0 0 {c.get('montee_us', 100)}u {vin})\nRin in0 in {c.get('r_source_ohm', 0.02)}\n"
            + capacitors("in", c.get("entree", [{"uF": 10}])) + capacitors("out", c["sortie"]) + power +
            f".model swn SW(Ron={q['rds_ohm']} Roff=20Meg Vt=.5 Vh=0)\n.model dr D(Ron={q['rd_ohm']} Roff=10Meg Vfwd={q['vf_V']})\n"
            f"Csw sw 0 {q['c_sw_pF']}p Rser=2\nRload out 0 {vout / iout:g}\nBfb fb 0 V=V(out)*{q['vref_V'] / vout:.9g}\n"
            f"Bss ss 0 V=limit(time/{ss:g},0,1)\n"
            f"Bea 0 comp I={q['gm_uS']}u*({q['vref_V']}-V(fb))\nRea comp 0 20Meg\nRc comp cz {rc:g}\nCc cz 0 {cc:g}\n"
            f"Dh comp hi dc\nVh hi 0 {q['ri_ohm'] * c['limite_A'] + .1:g}\nDl lo comp dc\nVl lo 0 -.1\n.model dc D(Ron=10 Roff=1G Vfwd=0)\n"
            f"Vr ramp 0 PULSE(0 1 0 {1 / f - 4e-9:g} 2n 2n {1 / f:g})\nVc clk 0 PULSE(0 1 0 1n 1n 15n {1 / f:g})\n"
            f"Bi ic 0 V=min(max(V(comp)/{q['ri_ohm']},0),{c['limite_A']}*V(ss))\nBp ipk 0 V=max(V(ic),{q['ipfm_A']})\n"
            f"Bs set 0 V=if(V(clk)>.5 & V(ic)>{q['ipfm_A']},1,0)\n"
            f"Br rst 0 V=if(I(Vsns)+{down / 2:g}*V(ramp)>V(ipk) | V(ramp)>.92,1,0)\n"
            "A1 set rst 0 0 0 qb q 0 SRFLOP Vhigh=1 Vlow=0 Trise=3n Tfall=3n\n"
            f".tran 0 {stop:g} 0 {1 / f / 150:g}\n.save V(out) V(sw) I(L1) I(Vsns) I(Rin) V(in)\n.options plotwinsize=0\n.end\n")
    return text, f


def low_pass(t, y, f3=20e6, dt=1e-9):
    """Bandwidth limit of an oscilloscope, two passes so that the filter starts settled."""
    u = np.arange(t[0], t[-1], dt)
    s = np.fft.rfft(np.interp(u, t, y))
    return np.fft.irfft(s / (1 + 1j * np.fft.rfftfreq(u.size, dt) / f3), u.size)


def analyse(raw, c, f):
    d = {k: np.asarray(np.real(v), float) for k, v in read_raw(str(raw)).items()}
    t, v, il = d["time"], d["v(out)"], d["i(l1)"]
    isw = il if c["type"] == "boost" else d["i(vsns)"]            # what the converter draws from its input
    t0, t1 = t[-1] - 60 / f, t[-1]
    half = [np.interp(np.linspace(a, b, 4000), t, v).mean() for a, b in ((t0, (t0 + t1) / 2), ((t0 + t1) / 2, t1))]
    u = t1 - 50 / f + np.arange(50 * 1024) / (1024 * f)
    amp = lambda y: np.abs(np.fft.rfft(np.interp(u, t, y)))[50 * np.arange(1, 6)] * 2 / u.size     # peak, harmonics 1 to 5
    w = t >= t0
    mean = lambda y: np.interp(u, t, y).mean()
    pin, pout = mean(d["v(in)"] * d["i(rin)"]), mean(v * v) / (c["sortie_V"] / c["charge_mA"] * 1e3)
    late = t > c["demarrage_ms"] * 1e-3 * .1
    return {"sortie_V": mean(v), "stable": abs(half[0] - half[1]) < .002 * abs(half[1]), "depassement_V": float(v.max()),
            "t90_ms": float(t[late][np.argmax(v[late] > .9 * c["sortie_V"])] * 1e3) if (v[late] > .9 * c["sortie_V"]).any() else None,
            "ondulation_mV": float(np.ptp(low_pass(t[w], v[w])[200:-200]) * 1e3), "ondulation_brute_mV": float(np.ptp(v[w]) * 1e3),
            "fondamental_uV": float(amp(v)[0] / np.sqrt(2) * 1e6), "harmoniques_uV": (amp(v) / np.sqrt(2) * 1e6).tolist(),
            "crete_A": float(il[w].max()), "crete_demarrage_A": float(il.max()), "creux_A": float(il[w].min()), "ronde_A": float(np.ptp(il[w])),
            "entree_mA": mean(d["i(rin)"]) * 1e3, "harmoniques_mA": (amp(isw)[:3] * 1e3).tolist(), "rendement_conduction": pout / pin}


def converters(cfg, out, keep):
    exe, got = ltspice(), {}

    def one(item):
        i, (name, c) = item
        if c.get("type") not in ("boost", "buck"):
            sys.exit(f"{name}: type must be boost or buck")
        if (c["type"] == "boost") != (c["sortie_V"] > c["entree_V"]):
            sys.exit(f"{name}: a {c['type']} cannot make {c['sortie_V']} V from {c['entree_V']} V")
        text, f = netlist(c)
        stem = f"conv_{i}"
        (out / f"{stem}.cir").write_text(text, encoding="ascii")
        raw = out / f"{stem}.raw"
        raw.unlink(missing_ok=True)
        batch(exe, out, f"{stem}.cir")
        if not raw.exists():
            sys.exit(f"{name}: LTspice failed, see {out / (stem + '.log')}")
        r = analyse(raw, c, f)
        if not keep:
            raw.unlink()
            raw.with_suffix(".op.raw").unlink(missing_ok=True)
        return name, r

    with ThreadPoolExecutor(4) as ex:
        got = dict(ex.map(one, enumerate(cfg.items())))
    rows, notes = [], []
    for name, r in got.items():
        c, lim = cfg[name], cfg[name].get("limites", {})
        faults = [t for t, b in (("ondulation", r["ondulation_mV"] > lim.get("ondulation_mV", 1e9)), ("courant", r["crete_demarrage_A"] > lim.get("crete_A", 1e9)),
                                 ("dépassement", r["depassement_V"] > lim.get("sortie_max_V", 1e9)), ("pas stabilisé", not r["stable"]),
                                 ("tension", abs(r["sortie_V"] / c["sortie_V"] - 1) > .03)) if b]
        rows.append([name, f"{r['sortie_V']:.3f} V", "—" if r["t90_ms"] is None else f"{r['t90_ms']:.2f} ms", f"{r['depassement_V']:.2f} V", f"{r['ondulation_mV']:.2f} mV",
                     f"{r['crete_A']:.2f} A", f"{r['crete_demarrage_A']:.2f} A", "**" + ", ".join(faults) + "**" if faults else "OK"])
        notes.append(f"- {name} : courant d'entrée moyen {r['entree_mA']:.0f} mA, {'discontinu' if r['creux_A'] < .01 else 'continu'} ; première harmonique en sortie "
                     f"{r['fondamental_uV']:.0f} µV eff. ; `harmoniques_mA` à recopier dans `ondulation` : [{', '.join(f'{h:.3g}' for h in r['harmoniques_mA'])}]."
                     + ("" if "comp" in c else " Compensation choisie par le script : démarrage et dépassement indicatifs."))
    return ["Convertisseur", "Sortie", "Montée à 90 %", "Maximum", "Ondulation (20 MHz, c.-à-c.)", "Crête bobine", "Crête au démarrage", "Verdict"], rows, ["", *notes], got


def regulators(cfg, conv, conv_cfg):
    rows, data = [], {}
    for name, c in cfg.items():
        src, curve = c.get("alimente_par"), np.array(sorted(c["rejection_dB"]), float)
        if src and src not in conv:
            sys.exit(f"{name}: converter {src!r} has no result, run it too")
        vin = conv[src]["sortie_V"] if src else c["entree_V"]
        if src:
            f, a = conv_cfg[src]["frequence_MHz"] * 1e6 * np.arange(1, 6), np.array(conv[src]["harmoniques_uV"])
        else:
            f, a = np.array([c["ondulation"]["frequence_MHz"] * 1e6]), np.array([c["ondulation"]["uV"]])
        rej = np.interp(np.log10(f), np.log10(curve[:, 0]), curve[:, 1])
        u = a * 10 ** (-rej / 20)
        margin, heat = vin - c["sortie_V"] - c["chute_V"], (vin - c["sortie_V"]) * c["charge_mA"] + vin * c.get("repos_mA", 0)
        bad = margin < 0 or np.sqrt((u ** 2).sum()) > c.get("limite_uV", 1e9)
        beyond = "" if curve[0, 0] <= f[0] and f[0] <= curve[-1, 0] else " (hors courbe)"
        rows.append([name, f"{vin:.2f} → {c['sortie_V']:g} V", f"{margin:.2f} V", f"{heat:.0f} mW", f"{rej[0]:.0f} dB{beyond}", f"{np.sqrt((u ** 2).sum()) * 1e3:.3g} nV",
                     ("**chute trop grande**" if margin < 0 else "**trop fort**") if bad else "OK"])
        data[name] = {"marge_V": margin, "pertes_mW": heat, "premiere_nV": float(u[0] * 1e3), "toutes_nV": float(np.sqrt((u ** 2).sum()) * 1e3)}
    return ["Régulateur", "Tensions", "Marge de chute", "Pertes", "Réjection", "Ondulation en sortie (eff.)", "Verdict"], rows, [], data


def filters(cfg):
    rows, data = [], {}
    for name, c in cfg.items():
        r, cd, cm = c["r_ohm"] + c.get("r_source_ohm", 0), c["c_diff_nF"] * 1e-9, c.get("c_masse_nF", 0) * 1e-9       # r, per leg
        fd = 1 / (2 * math.pi * 2 * r * (cd + cm / 2))
        fm = 1 / (2 * math.pi * r * cm) if cm else None
        f = c["perturbation_MHz"] * 1e6
        att, settle = 10 * math.log10(1 + (f / fd) ** 2), math.log(2 ** c.get("bits", 24)) / (2 * math.pi * fd) * 1e3
        bad = fd < c.get("coupure_min_Hz", 0) or att < c.get("attenuation_min_dB", 0)
        rows.append([name, f"{fd:.0f} Hz", f"{fm:.0f} Hz" if fm else "—", f"{att:.0f} dB à {c['perturbation_MHz']:g} MHz", f"{settle:.2f} ms", "**hors limite**" if bad else "OK"])
        data[name] = {"coupure_Hz": fd, "coupure_commun_Hz": fm, "attenuation_dB": att, "stabilisation_ms": settle}
    return ["Filtre", "Coupure différentielle", "Coupure mode commun", "Atténuation idéale", "Stabilisation", "Verdict"], rows, \
        ["", "Atténuation sans l'inductance des condensateurs : au-delà de 10 MHz elle est bien plus faible."], data


def measures(log):
    """{name: value, or list of values with .step} of the .meas lines. 'x=3 AT 0.005' gives the moment, 'x=4.6 at 0.02' gives the value."""
    raw = log.read_bytes()
    text = raw.decode("utf-16" if raw[:2] == b"\xff\xfe" else "utf-16-le" if b"\0" in raw[:200] else "utf-8", "replace")
    number, out = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", {}
    for m in re.finditer(r"^([A-Za-z_]\w*): (.*=.*)$", text, re.M):
        s = m[2]
        at, db = re.search(rf"\bAT ({number})", s), re.search(rf"=\(({number})dB", s)
        val = re.search(rf".*=\s*\(?({number})", re.split(r" FROM | at | AT ", s)[0])
        if at or db or val:
            out[m[1].lower()] = float((at or db or val)[1])
    # with .step, one table per measure; its second column holds the value, or the moment for a WHEN
    for m in re.finditer(r"^Measurement: (\w+)\n(.*)\n((?:\s*\d+\s.*\n?)+)", text.replace("\r", ""), re.M):
        col = 1
        values = [re.search(rf"^\(?({number})", x.split("\t")[col].strip()) for x in m[3].splitlines() if len(x.split("\t")) > col]
        if values and all(values):
            out[m[1].lower()] = [float(v[1]) for v in values]
    return out


def schematics(cfg, folder, out, keep):
    exe, rows, data = ltspice(), [], {}

    def one(item):
        i, (file, lim) = item
        src = (folder / file).resolve()
        if not src.exists():
            sys.exit(f"{src} not found")
        work = out / f"schema_{i}"
        work.mkdir(exist_ok=True)
        for p in src.parent.iterdir():
            if p == src or p.suffix.lower() in (".asy", ".sub", ".lib", ".mod", ".inc", ".cir"):
                shutil.copy(p, work / p.name)
        log = work / (src.stem + ".log")
        log.unlink(missing_ok=True)
        batch(exe, work, src.name)
        if not log.exists():
            sys.exit(f"{file}: LTspice gave no result")
        if not keep:
            for p in work.glob("*.raw"):
                p.unlink()
        return file, measures(log), lim

    with ThreadPoolExecutor(3) as ex:
        for file, got, lim in ex.map(one, enumerate(cfg.items())):
            data[file] = got
            for n, q in lim.items():
                v = got.get(n.lower())
                every = v if isinstance(v, list) else [] if v is None else [v]
                bad = not every or not all(q.get("min", -math.inf) <= x <= q.get("max", math.inf) for x in every)
                shown = "absente" if not every else f"{every[0]:.4g}" if len(every) == 1 else f"{min(every):.4g} à {max(every):.4g} ({len(every)} cas)"
                rows.append([Path(file).name, n, shown, f"{q.get('min', '—')} à {q.get('max', '—')}", "**hors limite**" if bad else "OK"])
    return ["Schéma", "Mesure", "Valeur", "Limites", "Verdict"], rows, [], data


def autotest(out):
    """Continuous current, light losses: output voltage, inductor ripple and output ripple are known."""
    ideal = {"rds_ohm": .01, "rl_mohm": 1, "vf_V": .01, "rd_ohm": .01, "demarrage_ms": .5, "limite_A": 6, "sortie": [{"uF": 22, "esr_mohm": .01, "esl_nH": 0}]}
    cfg = {"buck": {"type": "buck", "entree_V": 12, "sortie_V": 5, "charge_mA": 1000, "frequence_MHz": .5, "l_uH": 10, **ideal},
           "boost": {"type": "boost", "entree_V": 5, "sortie_V": 12, "charge_mA": 400, "frequence_MHz": .5, "l_uH": 22, **ideal}}
    got, ok = converters(cfg, out, False)[3], True
    for n, c in cfg.items():
        f, L, C, io, vi, vo, r = c["frequence_MHz"] * 1e6, c["l_uH"] * 1e-6, 22e-6, c["charge_mA"] * 1e-3, c["entree_V"], c["sortie_V"], got[n]
        d = vo / vi if n == "buck" else 1 - vi / vo
        dil = vo * (1 - d) / L / f if n == "buck" else vi * d / L / f
        dv = dil / 8 / f / C if n == "buck" else io * d / f / C
        peak = (io if n == "buck" else io / (1 - d)) + dil / 2
        for what, v, th, tol in (("output voltage (V)", r["sortie_V"], vo, .02), ("inductor ripple (A)", r["ronde_A"], dil, .05), ("inductor peak (A)", r["crete_A"], peak, .05),
                                 ("output ripple (mV)", r["ondulation_brute_mV"], dv * 1e3, .10)):
            good = abs(v / th - 1) < tol
            ok &= good
            print(f"{n:<6}{what:<22}{v:9.3f}  theory {th:9.3f}  {(v / th - 1) * 100:+5.1f} %  {'ok' if good else 'WRONG'}")
    print("OK" if ok else "NOT OK: do not trust this installation")
    return 0 if ok else 1


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir", nargs="?")
    ap.add_argument("out_dir")
    ap.add_argument("--only")
    ap.add_argument("--config")
    ap.add_argument("--garder", action="store_true", help="keep the .raw files")
    ap.add_argument("--autotest", action="store_true")
    a = ap.parse_args()
    out = Path(a.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.autotest:
        return autotest(out)
    if not a.project_dir:
        ap.error("PROJECT_DIR is missing")
    project = Path(a.project_dir).resolve()
    conf = Path(a.config) if a.config else project / "Simulation/simulation.json"
    if not conf.exists():
        sys.exit(f"{conf} not found: start from assets/simulation.example.json")
    cfg = json.loads(conf.read_text(encoding="utf-8")).get("alim")
    if not cfg:
        sys.exit(f'no "alim" part in {conf}')
    want = a.only.split(",") if a.only else list(PARTS)
    if set(want) - set(PARTS):
        ap.error(f"--only: one or more of {', '.join(PARTS)}")
    if "ldo" in want and cfg.get("ldo") and "convertisseurs" not in want and any("alimente_par" in c for c in cfg["ldo"].values()):
        want.insert(0, "convertisseurs")
    titles = {"convertisseurs": "Convertisseurs à découpage", "ldo": "Régulateurs linéaires", "filtres": "Filtres d'entrée", "schemas": "Schémas LTspice du projet"}
    md, res, bad = ["# Alimentation et filtres", ""], {}, False
    for p in PARTS:
        if p not in want:
            continue
        md += [f"## {titles[p]}", ""]
        c = cfg.get(p)
        if not c:
            print(f"{p}: NOT DONE, absent from {conf.name}")
            md += ["**Non fait** : absent de la configuration.", ""]
            continue
        head, rows, more, res[p] = {"convertisseurs": lambda: converters(c, out, a.garder), "filtres": lambda: filters(c),
                                    "ldo": lambda: regulators(c, res.get("convertisseurs", {}), cfg.get("convertisseurs", {})),
                                    "schemas": lambda: schematics(c, project / "Simulation", out, a.garder)}[p]()
        bad |= any("**" in x for r in rows for x in r)
        md += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in rows] + more + [""]
    md += ["Modèle de convertisseur générique, sans pertes de commutation ni parasites du circuit imprimé. La stabilité de la boucle se vérifie avec la "
           "fiche technique ou le modèle du fabricant.", ""]
    print("\n".join(md))
    (out / "alim.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "alim.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"report: {out / 'alim.md'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
