#!/usr/bin/env python3
"""One command for the design review: ERC/DRC plus the kicad-happy analysers (circuit, PCB, cross, EMC, heat, SPICE).

Usage
  python -I revue.py PROJECT_DIR OUT_DIR                       # everything but SPICE
  python -I revue.py PROJECT_DIR OUT_DIR --only emc            # ERC/DRC and one or more analysers (comma list)
  python -I revue.py PROJECT_DIR OUT_DIR --spice               # also simulate the sub-circuits that are recognised
  python -I revue.py COPY_DIR OUT2_DIR --compare OUT_DIR/revue.json    # before -> after, exit code 1 on a new item

OUT_DIR gets revue.md (to read), revue.json (to compare) and the raw report of each analyser. The project is
never written to. The findings are leads to check in the files, not verdicts: see references/revue-cem.md.
kicad-happy (MIT, Andrew Klofas) is looked up in $KICAD_HAPPY, then in the Claude Code plugin folder.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kicad_check as kc  # noqa: E402

TESTED = "3.0.2"
NAMES = {"schematic": "Schéma", "pcb": "PCB", "cross": "Schéma + PCB", "emc": "CEM", "thermal": "Chaleur", "spice": "SPICE"}
ORDER = {"error": 0, "warning": 1, "info": 2}


def happy():
    roots = [Path(os.environ["KICAD_HAPPY"])] if os.environ.get("KICAD_HAPPY") else []
    cache = Path.home() / ".claude/plugins/cache/kicad-happy/kicad-happy"
    if cache.is_dir():
        num = lambda p: [int(x) if x.isdigit() else -1 for x in p.name.split(".")]
        roots += sorted((p for p in cache.iterdir() if p.is_dir()), key=num, reverse=True)
    for r in roots:
        if (r / "skills/emc/scripts/analyze_emc.py").exists():
            return r
    sys.exit("kicad-happy not found. Install it:\n  claude plugin marketplace add aklofas/kicad-happy\n"
             "  claude plugin install kicad-happy@kicad-happy\nor set KICAD_HAPPY to a clone of the repository")


def version(root):
    try:
        return json.loads((root / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, KeyError, ValueError):
        return "?"


def analyse(root, script, args, out, timeout):
    """Run one analyser; returns (report or None, reason)."""
    out.unlink(missing_ok=True)
    cmd = [sys.executable, "-X", "utf8", str(root / "skills" / script), *map(str, args), "--output", str(out)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=out.parent, stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, f"stopped after {timeout} s"
    try:
        return json.loads(out.read_text(encoding="utf-8")), ""
    except (OSError, ValueError):
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
        return None, f"exit code {r.returncode}: {tail[0][:200]}"


def findings(rep):
    out = []
    for f in rep.get("findings") or []:
        if isinstance(f, dict) and not f.get("suppressed"):
            text = f.get("summary") or f.get("title") or f.get("description") or ""
            where = sorted({str(x) for k in ("nets", "components") for x in (f.get(k) or [])})
            out.append({"rule": str(f.get("rule_id") or f.get("detector") or "?"), "severity": f.get("severity") or "info",
                        "confidence": f.get("confidence") or "", "where": where, "text": " ".join(str(text).split())})
    return out


def key(f):
    return f"{f['severity']}|{f['rule']}|{','.join(f['where'])}"


def cell(s):
    return s.replace("|", "\\|").replace("<", "&lt;")


def markdown(res, name):
    md = [f"# Revue de {name}", "", f"Analyse : kicad-happy {res['kicad_happy']} (MIT, Andrew Klofas) et `kicad-cli`.",
          "Chaque ligne est une **piste à vérifier** dans le schéma ou le PCB, pas un verdict.", "", "## ERC / DRC", "",
          "```", kc.summary(res["checks"]), "```", "", "## Analyses", "", "| Analyse | Erreurs | Alertes | Infos |", "|---|---|---|---|"]
    for k, r in res["analyses"].items():
        if r["failed"]:
            md.append(f"| {NAMES[k]} | **non faite** : {cell(r['failed'])} | | |")
        else:
            c = Counter(f["severity"] for f in r["findings"])
            md.append(f"| {NAMES[k]} | {c['error']} | {c['warning']} | {c['info']} |")
    if res.get("emc_score") is not None:
        md += ["", f"Note CEM de l'outil : {res['emc_score']} / 100. Elle compte des alertes, elle ne mesure pas l'émission."]
    for k, r in res["analyses"].items():
        group = {}
        for f in r["findings"]:
            if f["severity"] != "info":
                group.setdefault((ORDER.get(f["severity"], 1), f["rule"]), []).append(f)
        if group:
            md += ["", f"## {NAMES[k]} : à examiner", "", "| Niveau | Règle | Nombre | Où | Premier constat | Décision |", "|---|---|---|---|---|---|"]
        for (o, rule), fs in sorted(group.items()):
            where = sorted({w for f in fs for w in f["where"]})
            place = ", ".join(where[:6]) + (f" +{len(where) - 6}" if len(where) > 6 else "")
            md.append(f"| {'erreur' if o == 0 else 'alerte'} | {rule} | {len(fs)} | {cell(place)} | {cell(fs[0]['text'][:220])} | |")
    return "\n".join(md) + "\n"


def compare(base, res):
    worse = False
    for part, now in res["checks"].items():
        old = Counter(base["checks"].get(part, {}))
        for k in sorted(set(old) | set(now)):
            if old[k] != now[k]:
                worse |= now[k] > old[k]
                print(f"    {part} {k}: {old[k]} -> {now[k]}{'  NEW' if now[k] > old[k] else ''}")
    for k, r in res["analyses"].items():
        b = base["analyses"].get(k)
        if b is None or b["failed"] or r["failed"]:
            print(f"    {k}: not compared (missing on one side)")
            worse |= bool(r["failed"])
            continue
        old, now = Counter(map(key, b["findings"])), Counter(map(key, r["findings"]))
        gone, new = old - now, now - old
        bad = [x for x in new if not x.startswith("info|")]
        text = {key(f): f["text"] for f in r["findings"]}
        worse |= bool(bad)
        print(f"    {k}: {sum(gone.values())} gone, {sum(new.values())} new ({len(bad)} error/warning)")
        for x in sorted(bad):
            print("        NEW  " + x.replace("|", "  ") + "  " + text[x][:110])
    return worse


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--only", help="comma list of: " + ", ".join(NAMES))
    ap.add_argument("--spice", action="store_true")
    ap.add_argument("--compare")
    ap.add_argument("--market", default="eu", choices=("eu", "us", "automotive", "medical", "military"))
    ap.add_argument("--timeout", type=int, default=180, help="seconds for each analyser")
    a = ap.parse_args()
    want = set(a.only.split(",")) if a.only else set(NAMES) - {"spice"}
    if want - set(NAMES):
        ap.error(f"--only: unknown {sorted(want - set(NAMES))}")
    if a.spice:
        want.add("spice")
    project, out = Path(a.project_dir).resolve(), Path(a.out_dir).resolve()
    sch, pcb = kc.project_files(project)
    if out == project:
        sys.exit("OUT_DIR must not be the project folder")
    base = json.loads(Path(a.compare).read_text(encoding="utf-8")) if a.compare else None
    out.mkdir(parents=True, exist_ok=True)
    root, cli = happy(), kc.kicad_cli()
    s, p, rep = out / "schematic.json", out / "pcb.json", {}
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2, ThreadPoolExecutor(4) as ex:
        checks = {"erc": ex.submit(kc.erc, cli, sch, t1)} if sch.exists() else {}
        rep["schematic"] = ex.submit(analyse, root, "kicad/scripts/analyze_schematic.py", [sch], s, a.timeout)
        if pcb.exists():
            checks["drc"] = ex.submit(kc.drc, cli, pcb, t2, False)
            rep["pcb"] = ex.submit(analyse, root, "kicad/scripts/analyze_pcb.py", [pcb, "--full"], p, a.timeout)
        rep = {k: f.result() for k, f in rep.items()}
        both = all(rep.get(k, (None,))[0] for k in ("schematic", "pcb"))
        later, pair = {}, ["--schematic", s, "--pcb", p]
        for k, script, extra in (("cross", "kicad/scripts/cross_analysis.py", []), ("thermal", "kicad/scripts/analyze_thermal.py", []),
                                 ("emc", "emc/scripts/analyze_emc.py", ["--market", a.market])):
            if k in want:
                if both:
                    later[k] = ex.submit(analyse, root, script, pair + extra, out / f"{k}.json", a.timeout)
                else:
                    rep[k] = (None, "needs the schematic and the PCB reports")
        if "spice" in want and rep["schematic"][0]:
            later["spice"] = ex.submit(analyse, root, "spice/scripts/simulate_subcircuits.py", [s], out / "spice.json", a.timeout)
        rep.update({k: f.result() for k, f in later.items()})
        checks = {k: f.result() for k, f in checks.items()}
    res = {"kicad_happy": version(root), "checks": checks, "analyses": {}}
    for k in NAMES:
        if k in rep and (k in want or rep[k][1]):
            r, why = rep[k]
            res["analyses"][k] = {"failed": why, "findings": findings(r) if r else []}
    if "emc" in res["analyses"] and rep["emc"][0]:
        res["emc_score"] = rep["emc"][0].get("summary", {}).get("emc_risk_score")
    (out / "revue.json").write_text(json.dumps({**res, "checks": {k: dict(v) for k, v in checks.items()}}, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "revue.md").write_text(markdown(res, project.name), encoding="utf-8", newline="\n")
    print(kc.summary(checks))
    for k, r in res["analyses"].items():
        c = Counter(f["severity"] for f in r["findings"])
        print(f"{k}: " + (f"NOT DONE, {r['failed']}" if r["failed"] else f"{c['error']} errors, {c['warning']} warnings, {c['info']} infos"))
    if res["kicad_happy"] != TESTED:
        print(f"note: kicad-happy {res['kicad_happy']}, this script was tested with {TESTED}")
    print(f"report: {out / 'revue.md'}")
    failed = any(r["failed"] for r in res["analyses"].values())
    if base is not None:
        if base.get("kicad_happy") != res["kicad_happy"]:
            print("warning: the two reviews come from different kicad-happy versions")
        print(f"\ncompared with {a.compare} (before -> after):")
        worse = compare(base, res)
        print("NEW ITEMS: look at each one" if worse else "no new item")
        sys.exit(1 if worse else 0)
    sys.exit(2 if failed else 0)


if __name__ == "__main__":
    main()
