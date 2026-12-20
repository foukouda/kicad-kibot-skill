#!/usr/bin/env python3
"""Follow a board step by step: PARCOURS.md at the root of the project says what is done and what comes next.

Usage
  python -I parcours.py PROJECT_DIR                          # where the board is, what the current step asks
  python -I parcours.py PROJECT_DIR --init [--start N]       # create PARCOURS.md (steps before N marked "hors parcours")
  python -I parcours.py PROJECT_DIR --done N --note "proof"  # close step N, once the user has validated it
  python -I parcours.py PROJECT_DIR --reopen N --note "why"  # open step N again, and every later one that was closed

Steps 8, 9 and 10 also ask marche.py when the project has a Certification/ folder (10: always).
The file is plain Markdown: it can also be edited by hand, only the box and the number of each line count.
"""
import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

STEPS = (
    ("Cadrage et projet", "Besoin, tensions, courants, fabricant ; projet créé au standard"),
    ("Schéma", "Feuilles dessinées et annotées, ERC sans nouvel élément"),
    ("Simulation du circuit", "Filtres, alimentations et cas limites calculés ou simulés"),
    ("PCB", "Placement, plans, routage, sérigraphie ; DRC et parité propres"),
    ("Revue", "Chaque erreur de la revue est corrigée ou expliquée"),
    ("CEM", "Câbles, ESD, boucles et retours traités ; marge et incertitude écrites"),
    ("Chaleur", "Pertes connues, point le plus chaud sous la limite de la pièce"),
    ("Fabrication", "Pièces en stock, Gerbers relus, commande validée par l'utilisateur"),
    ("Carte reçue", "Mesures comparées aux calculs, écarts notés en issues"),
    ("Mise sur le marché", "Les quatre verrous de marche.py sont ouverts, déclaration signée"),
)
LOCK = {8: "conception", 9: "carte", 10: "vente"}      # steps that a board meant to be sold cannot close without marche.py
LINE = re.compile(r"^- \[([ x-])\] (\d+)\. (.*)$")
MARK = {" ": "à faire", "x": "fait", "-": "hors parcours"}


def load(path):
    state = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = LINE.match(raw)
        if m and 1 <= int(m[2]) <= len(STEPS):
            state[int(m[2])] = (m[1], m[3].partition(" — ")[2])
    state.setdefault(10, (" ", ""))      # files made when there were nine steps
    missing = [n for n in range(1, len(STEPS) + 1) if n not in state]
    if missing:
        sys.exit(f"{path}: step lines missing or damaged: {missing}")
    return state


def save(path, state):
    lines = ["# Parcours de la carte", "",
             "Suivi par le skill `kicad-kibot` (`parcours.py`). `[x]` fait, `[ ]` à faire, `[-]` hors parcours.", ""]
    for n, (title, _) in enumerate(STEPS, 1):
        box, note = state[n]
        lines.append(f"- [{box}] {n}. {title}" + (f" — {note}" if note else ""))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def show(state):
    current = next((n for n in state if state[n][0] == " "), None)
    for n, (title, _) in enumerate(STEPS, 1):
        box, note = state[n]
        print(f"{'>' if n == current else ' '} {n}. {title:<22} {MARK[box]}" + (f"  ({note})" if note else ""))
    if current:
        print(f"\nétape en cours : {current}. {STEPS[current - 1][0]}\nfinie quand    : {STEPS[current - 1][1]}")
    else:
        print("\nparcours terminé")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--start", type=int, default=1)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--done", type=int)
    g.add_argument("--reopen", type=int)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    for n in (a.start, a.done, a.reopen):
        if n is not None and not 1 <= n <= len(STEPS):
            ap.error(f"step {n}: 1 to {len(STEPS)}")
    folder = Path(a.project_dir)
    if not list(folder.glob("*.kicad_pro")):
        sys.exit(f"{folder}: no .kicad_pro here")
    path = folder / "PARCOURS.md"
    if a.init:
        if path.exists():
            sys.exit(f"{path} already exists")
        save(path, {n: ("-" if n < a.start else " ", "") for n in range(1, len(STEPS) + 1)})
    if not path.exists():
        sys.exit(f"{path} not found: run with --init (--start N for a board already under way)")
    state, note = load(path), " ".join(a.note.split())
    if a.done:
        if not note:
            ap.error("--done needs --note: what proves that the step is finished")
        before = [n for n in range(1, a.done) if state[n][0] == " "]
        if before:
            sys.exit(f"step {a.done} cannot be closed: still open before it: {before}")
        if a.done in LOCK and (a.done == 10 or (folder / "Certification").exists()):
            if subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parent / "marche.py"), str(folder), "--verrou", LOCK[a.done]]).returncode:
                sys.exit(f"\nstep {a.done} cannot be closed: marche.py keeps the lock {LOCK[a.done]!r} shut")
        state[a.done] = ("x", f"{date.today():%Y-%m-%d}, {note}")
    if a.reopen:
        if not note:
            ap.error("--reopen needs --note: what changed")
        for n in range(a.reopen, len(STEPS) + 1):
            if n == a.reopen or state[n][0] == "x":
                state[n] = (" ", f"rouverte le {date.today():%Y-%m-%d}, {note}")
    if a.done or a.reopen:
        save(path, state)
    show(state)


if __name__ == "__main__":
    main()
