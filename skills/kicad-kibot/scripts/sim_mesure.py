#!/usr/bin/env python3
"""Precision of a measuring board: noise and errors, from volts at the converter to the unit being measured.

Usage
  python -I sim_mesure.py PROJECT_DIR OUT_DIR [--config FILE]

Reads the "mesure" part of PROJECT_DIR/Simulation/simulation.json: one entry per measuring channel (example:
assets/simulation.example.json, explained in references/simulations.md). Works for any sensor whose signal at full
load is known: bridge, shunt, divider, thermistor around a working point. OUT_DIR gets mesure.md and mesure.json.
Exit code 1 when a goal is missed. Plain Python, nothing to install. It is a calculation from data sheets, not a
measurement: it finds which term dominates.
"""
import argparse
import json
import math
import sys
from pathlib import Path

KB = 1.380649e-23
ERRORS = {   # type: (title of the value, volts at full load as a function of value, channel, entry)
    "offset_uV": lambda v, c, e: v * 1e-6,
    "offset_uV_C": lambda v, c, e: v * 1e-6 * c["ecart_C"],
    "gain_ppm": lambda v, c, e: v * 1e-6 * c["signal_V"],
    "gain_ppm_C": lambda v, c, e: v * 1e-6 * c["ecart_C"] * c["signal_V"],
    "linearite_ppm": lambda v, c, e: v * 1e-6 * c["plage_V"],
    "fuite_nA": lambda v, c, e: v * 1e-9 * e["r_ohm"],
}


def num(v):
    """Three significant figures, without exponent for usual sizes."""
    if v == 0:
        return "0"
    if not 1e-4 <= abs(v) < 1e7:
        return f"{v:.2e}"
    return f"{v:,.{max(0, 2 - math.floor(math.log10(abs(v))))}f}".replace(",", " ")


def channel(name, c):
    missing = [k for k in ("pleine_echelle", "unite", "signal_mV", "plage_mV", "cadences") if k not in c]
    if missing:
        sys.exit(f"{name}: missing {', '.join(missing)}")
    c = {"temperature_C": 25, "ecart_C": 10, "resistances_ohm": 0, "bande_par_cadence": 0.23, **c}
    c["signal_V"], c["plage_V"] = c["signal_mV"] * 1e-3, c["plage_mV"] * 1e-3
    if c["signal_V"] > c["plage_V"]:
        sys.exit(f"{name}: the signal at full load ({c['signal_mV']:g} mV) is larger than the input range ({c['plage_mV']:g} mV)")
    per_volt, unit, goal, bad = c["pleine_echelle"] / c["signal_V"], c["unite"], c.get("objectif", {}), False
    thermal = math.sqrt(4 * KB * (c["temperature_C"] + 273.15) * c["resistances_ohm"])          # V/sqrt(Hz)
    lsb = c["plage_V"] * (2 if c.get("bipolaire", True) else 1) / 2 ** c["bits"] / math.sqrt(12) if "bits" in c else 0.0
    md = [f"## {name}", "", f"Pleine échelle {num(c['pleine_echelle'])} {unit} = {c['signal_mV']:g} mV, sur une plage de {c['plage_mV']:g} mV "
          f"({c['signal_V'] / c['plage_V'] * 100:.0f} % utilisés). 1 {unit} = {num(1e6 / per_volt)} µV.", "",
          f"### Bruit", "", f"| Cadence | Convertisseur | Résistances | Total (eff.) | En {unit} (eff.) | Points sans bruit | Verdict |", "|---|---|---|---|---|---|---|"]
    data = {"bruit": [], "erreurs": []}
    for r in c["cadences"]:
        band = r.get("bande_Hz", r["Hz"] * c["bande_par_cadence"])
        adc, res = r["bruit_uV"] * 1e-6, thermal * math.sqrt(band)
        total = math.sqrt(adc ** 2 + res ** 2 + lsb ** 2)
        counts, u = c["signal_V"] / (6.6 * total), total * per_volt
        over = "bruit" in goal and r["Hz"] == goal.get("cadence_Hz", r["Hz"]) and u > goal["bruit"]
        bad |= over
        verdict = "**trop de bruit**" if over else "OK" if "bruit" in goal and r["Hz"] == goal.get("cadence_Hz", r["Hz"]) else "—"
        md.append(f"| {r['Hz']:g} Hz | {num(adc * 1e6)} µV | {num(res * 1e6)} µV | {num(total * 1e6)} µV | {num(u)} | {num(counts)} | {verdict} |")
        data["bruit"].append({"Hz": r["Hz"], "total_uV": total * 1e6, "unite": u, "points": counts})
    if c.get("perturbations_uV"):
        md += ["", "### Perturbations (simulées à part)", "", f"| Source | Tension (eff.) | En {unit} |", "|---|---|---|"]
        md += [f"| {n} | {num(v)} µV | {num(v * 1e-6 * per_volt)} |" for n, v in c["perturbations_uV"].items()]
        data["perturbations"] = {n: v * 1e-6 * per_volt for n, v in c["perturbations_uV"].items()}
    if c.get("erreurs"):
        md += ["", f"### Erreurs à pleine échelle, pour {c['ecart_C']:g} °C d'écart", "",
               f"| Erreur | Typique ({unit}) | Maximale ({unit}) | Corrigée par |", "|---|---|---|---|"]
        left = {"typique": [], "max": []}
        for e in c["erreurs"]:
            if e["type"] not in ERRORS:
                sys.exit(f"{name}: unknown error type {e['type']!r}, use one of {', '.join(ERRORS)}")
            val = {k: abs(ERRORS[e["type"]](e[k], c, e)) * per_volt if k in e else None for k in ("typique", "max")}
            md.append(f"| {e['nom']} | " + " | ".join("?" if v is None else num(v) for v in val.values()) + f" | {e.get('corrigee_par', '—')} |")
            data["erreurs"].append({"nom": e["nom"], **val, "corrigee_par": e.get("corrigee_par")})
            if not e.get("corrigee_par"):
                for k in left:
                    left[k].append(val[k])
        # independent errors add as squares when typical; the worst case adds them all
        typ = None if None in left["typique"] else math.sqrt(sum(v * v for v in left["typique"]))
        worst = None if None in left["max"] else sum(left["max"])
        over = "erreur" in goal and (worst is None or worst > goal["erreur"])
        bad |= over
        md += [f"| **Ce qui reste** | **{'?' if typ is None else num(typ)}** | **{'?' if worst is None else num(worst)}** | "
               + (("**dépasse l'objectif**" if worst is not None else "**maximum inconnu**") if over else "OK" if "erreur" in goal else "—") + " |"]
        data["reste"] = {"typique": typ, "max": worst}
    return md + [""], data, bad


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--config")
    a = ap.parse_args()
    out, conf = Path(a.out_dir).resolve(), Path(a.config or Path(a.project_dir) / "Simulation/simulation.json")
    if not conf.exists():
        sys.exit(f"{conf} not found: start from assets/simulation.example.json")
    cfg = json.loads(conf.read_text(encoding="utf-8")).get("mesure")
    if not cfg:
        sys.exit(f'no "mesure" part in {conf}')
    out.mkdir(parents=True, exist_ok=True)
    md, res, bad = ["# Précision et bruit de mesure", ""], {}, False
    for name, c in cfg.items():
        text, res[name], over = channel(name, c)
        md += text
        bad |= over
    md += ["Points sans bruit : signal utile / (6,6 × bruit efficace). « ? » : valeur absente de la configuration. "
           "Une erreur corrigée ne compte plus dans le reste, sauf ce qui change après la correction.", "",
           "Calcul à partir des fiches techniques, pas une mesure.", ""]
    print("\n".join(md))
    (out / "mesure.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out / "mesure.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"report: {out / 'mesure.md'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
