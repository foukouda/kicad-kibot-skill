#!/usr/bin/env python3
"""Failure modes of every part (AMDEC / FMEA) and the risk study of a board, in one dated PDF ready to be signed.

Usage
  python -I amdec.py PROJECT_DIR --init                 # Certification/amdec.csv: one line per part and failure mode, effects left empty
  python -I amdec.py PROJECT_DIR --init --completer     # after a change of the board: add the new lines, keep the others, list the dead ones
  python -I amdec.py PROJECT_DIR                        # what is missing or too dangerous, exit code 1 if any
  python -I amdec.py PROJECT_DIR --pdf [--brouillon]    # Certification/etude-risques.pdf, refused while something is missing

Scores go from 1 to 4. The PDF has empty signature boxes: the manufacturer signs, never this script. Then:
  python -I marche.py PROJECT_DIR --preuve etude-signee --nature document --fichier signed.pdf --document ID --signataire "Name"
Needs Edge, Chrome or Chromium for the PDF ($BROWSER_PDF to choose one).
"""
import argparse
import csv
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_check import project_files  # noqa: E402
from pcb_blocs import blocks, kind, read, reference  # noqa: E402

COLUMNS = ["pieces", "valeur", "nets", "mode", "cause", "effet_carte", "effet_utilisateur", "gravite", "probabilite", "detection",
           "action", "gravite_apres", "probabilite_apres", "preuve"]
KEY = ("pieces", "mode")
STOP = 8                # severity x probability that blocks the sale, as in analyse-risques.md
SOLDER, STRESS = "soudure, choc", "surtension, surchauffe"
MODES = {
    "R": [("ouverte", SOLDER), ("valeur fausse ou dérive", "surchauffe, mauvaise pièce"), ("court-circuit", "pont de soudure")],
    "C": [("court-circuit", "fissure, surtension"), ("ouvert ou capacité perdue", "soudure, tension continue, froid")],
    "L": [("ouverte", SOLDER), ("court-circuit ou saturation", "surintensité")],
    "D": [("court-circuit", STRESS), ("ouverte", SOLDER), ("montée à l'envers", "assemblage")],
    "Q": [("court-circuit", STRESS), ("ouvert", SOLDER)],
    "U": [("alimentation en court-circuit", STRESS), ("sortie absente ou bloquée", "décharge, soudure"), ("sortie fausse sans alerte", "dérive, référence, perturbation")],
    "J": [("contact ouvert", "câble, vibration"), ("contacts voisins en court-circuit", "objet, pont de soudure"), ("branché à l'envers ou au mauvais endroit", "utilisateur")],
    "F": [("ne coupe pas", "mauvais calibre"), ("ouvert sans raison", "vieillissement")],
    "Y": [("arrêt ou fréquence fausse", "choc, soudure")],
    "S": [("bloqué ouvert", "usure"), ("bloqué fermé", "usure, soudure")],
    "B": [("court-circuit", "choc, surcharge"), ("décharge profonde", "oubli")],
    "?": [("hors service", "à préciser"), ("fonctionne mal sans alerte", "à préciser")],
}
FAMILY = {"RN": "R", "RV": "R", "RT": "R", "TH": "R", "FB": "L", "T": "L", "LED": "D", "IC": "U", "VR": "U", "P": "J", "X": "Y", "SW": "S", "K": "S", "BT": "B"}
BOARD_ROWS = [
    ("Circuit imprimé", "piste de puissance coupée ou trop chaude", "surintensité, gravure"), ("Circuit imprimé", "court-circuit entre deux pistes", "objet, humidité, gravure"),
    ("Circuit imprimé", "masse coupée", "soudure, vis, fissure"), ("Alimentation", "tension trop haute", "mauvais bloc, charge débranchée"),
    ("Alimentation", "tension inversée", "utilisateur"), ("Alimentation", "coupure ou creux de tension", "câble, batterie vide"),
    ("Charge", "court-circuit en sortie", "utilisateur, charge en panne"), ("Environnement", "air trop chaud ou ventilation bouchée", "boîtier, été"),
    ("Environnement", "perturbation radio ou décharge", "téléphone, main"), ("Commande", "blocage ou ordre faux", "programme, liaison coupée"),
]


def family(ref):
    """Key of MODES for a reference: RN2 and Re1 are resistors, FB1 an inductor. "" for a line that is not a part."""
    if not re.match(r"[A-Za-z]+\d", ref):
        return ""
    head = re.match(r"[A-Z]+", ref)
    head = head[0] if head else "?"
    return head if head in MODES else FAMILY.get(head, "?")


def groups(pcb):
    """[(references, value, nets)]: same part on the same nets, one entry."""
    text, _ = read(pcb)
    out = {}
    for i, j in blocks(text):
        b = text[i:j]
        ref = reference(b) if kind(b) == "footprint" else ""
        if not re.fullmatch(r"[A-Za-z]+\d+\w*", ref) or re.match(r"(TP|LOGO|NT|FID|H)\d", ref) or re.search(r"\(attr [^)]*(dnp|board_only)", b):
            continue
        value = (re.search(r'\(property "Value" "([^"]*)"', b) or [0, ""])[1]
        nets = tuple(sorted({n.split("/")[-1] for n in re.findall(r'\(net (?:\d+ )?"([^"]*)"\)', b) if n and not n.startswith("unconnected")}))
        out.setdefault((re.match(r"[A-Za-z]+", ref)[0], value, nets), []).append(ref)
    num = lambda r: (re.match(r"\D+", r)[0], int(re.search(r"\d+", r)[0]), r)
    return sorted(((sorted(r, key=num), v, n) for (_, v, n), r in out.items()), key=lambda g: num(g[0][0]))


def wanted(pcb):
    rows = [dict(pieces=p, valeur="", nets="", mode=m, cause=c) for p, m, c in BOARD_ROWS]
    for refs, value, nets in groups(pcb):
        head = family(refs[0])
        shown = ", ".join(nets[:6]) + (f" et {len(nets) - 6} autres" if len(nets) > 6 else "")
        for mode, cause in MODES[head]:
            rows.append(dict(pieces=" ".join(refs), valeur=value, nets=shown, mode=mode, cause=cause))
    return rows


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    if not rows or set(COLUMNS) - set(rows[0]):
        raise ValueError(f"{path.name} : vide ou colonnes manquantes")
    return [{k: (r.get(k) or "").strip() for k in COLUMNS} for r in rows]


def save(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS, delimiter=";", restval="")
        w.writeheader()
        w.writerows(rows)


def score(r, k):
    return int(r[k]) if re.fullmatch(r"[1-4]", r[k]) else None


def row_faults(r):
    out = [k for k in ("cause", "effet_carte", "effet_utilisateur") if not r[k]]
    g, p, d, g2, p2 = (score(r, k) for k in ("gravite", "probabilite", "detection", "gravite_apres", "probabilite_apres"))
    if None in (g, p, d, g2, p2):
        return out + ["notes de 1 à 4"]
    if (g * p >= STOP or g == 4 or (g == 3 and d == 4)) and not (r["action"] and r["preuve"]):
        out.append("action et preuve obligatoires")
    if (g2 < g or p2 < p) and not (r["action"] and r["preuve"]):
        out.append("note baissée sans action ni preuve")
    if g2 > g or p2 > p:
        out.append("note plus haute après l'action")
    if g2 * p2 >= STOP:
        out.append(f"risque restant {g2 * p2}, il faut moins de {STOP}")
    return out


def faults(project):
    """Reasons why the failure mode table is not finished, for marche.py too."""
    path = project / "Certification" / "amdec.csv"
    if not path.exists():
        return ["amdec.csv n'existe pas : amdec.py --init"], 0
    try:
        rows = load(path)
    except (ValueError, UnicodeDecodeError) as e:
        return [str(e)], 0
    key = lambda r: tuple(r[k] for k in KEY)  # noqa: E731
    want = {key(r): r for r in wanted(project_files(project)[1])}
    have = {}
    for r in rows:
        have.setdefault(key(r), r)
    out = []
    lost = [k for k in want if k not in have]
    moved = [k for k in want if k in have and (have[k]["valeur"], have[k]["nets"]) != (want[k]["valeur"], want[k]["nets"])]
    dead = [k for k in have if k not in want and re.match(r"[A-Za-z]+\d", k[0]) and not any(k[0] == w[0] for w in want)]
    for what, ks in (("mode(s) de panne absent(s)", lost), ("ligne(s) dont la valeur ou le net a changé", moved), ("ligne(s) de pièces qui ne sont plus groupées ainsi", dead)):
        if ks:
            out.append(f"{len(ks)} {what}, dont {ks[0][0]} {ks[0][1]}")
    bad = [(r, f) for r in rows if (f := row_faults(r))]
    if bad:
        out.append(f"{len(bad)} ligne(s) à finir, dont {bad[0][0]['pieces']} {bad[0][0]['mode']} ({', '.join(bad[0][1])})")
    return out, len(rows)


def study_id(project, fingerprint):
    """Changes with the board, the profile, the risk table or the failure modes: printed on every page."""
    h = hashlib.sha256(fingerprint.encode())
    for n in ("profil.json", "analyse-risques.md", "amdec.csv"):
        f = project / "Certification" / n
        h.update(f.read_bytes().replace(b"\r\n", b"\n") if f.exists() else b"-")
    return h.hexdigest()[:12].upper()


def browser():
    for c in (os.environ.get("BROWSER_PDF"), *(shutil.which(x) for x in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome")),
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if c and Path(c).exists():
            return c
    sys.exit("no Edge, Chrome or Chromium found: set BROWSER_PDF")


def tint(v):
    return "" if not v else "r" if v >= STOP else "o" if v >= 4 else "g"


def table(head, rows, cls="", shade=()):
    def cell(i, v):
        return f'<td class="{tint(int(v)) if i in shade and str(v).isdigit() else ""}">{html.escape(str(v))}</td>'
    return (f'<table class="{cls}"><thead><tr>' + "".join(f"<th>{html.escape(h)}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(cell(i, v) for i, v in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table>")


def markdown(text):
    """The few forms that analyse-risques.md uses: paragraphs and tables."""
    out, rows = [], []
    for x in text.splitlines()[1:] + [""]:
        if x.startswith("|"):
            rows.append([c.strip() for c in x.strip().strip("|").split("|")])
            continue
        if rows:
            out.append(table(rows[0], [r for r in rows[1:] if set("".join(r)) - set("-: ")], "risk", (6,)))
            rows = []
        if x.strip():
            out.append("<p>" + re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(x)) + "</p>")
    return "\n".join(out)


def merged(rows):
    """Lines that say the same thing about different parts, printed once: (line, parts, nets, values)."""
    out = {}
    for r in rows:
        k = tuple(r[c] for c in COLUMNS if c not in ("pieces", "nets", "valeur"))
        out.setdefault(k, []).append(r)
    return [(v[0], " ".join(x["pieces"] for x in v).replace(" ", ", ") if family(v[0]["pieces"]) else v[0]["pieces"],
             list(dict.fromkeys(n.strip() for x in v for n in x["nets"].split(",") if n.strip())),
             list(dict.fromkeys(x["valeur"] for x in v if x["valeur"]))) for v in out.values()]


def before(r):
    return (score(r, "gravite") or 0) * (score(r, "probabilite") or 0)


def after(r):
    return (score(r, "gravite_apres") or 0) * (score(r, "probabilite_apres") or 0)


def chip(g, p, d=None):
    if not (g and p):
        return '<span class="chip">à noter</span>'
    return (f'<span class="chip {tint(g * p)}">{g * p}</span><div class="s">gravité {g} × probabilité {p}' + (f"<br>détection {d}" if d else "") + "</div>")


def short(words, n):
    more = len(words) - n
    return ", ".join(words[:n]) + (f" et {more} autre{'s' if more > 1 else ''}" if more > 0 else "")


def brief(rows):
    """Failure modes that need no action: one compact line each, the action only when there is one."""
    e = html.escape
    body = "".join(f"<tr><td><b>{e(parts)}</b><div class='s'>{e(short(values, 3))}</div></td><td>{e(r['mode'])}</td><td>{e(r['effet_carte'])}</td>"
                   f"<td>{e(r['effet_utilisateur'])}{'<div class=s>Action : ' + e(r['action']) + '</div>' if r['action'] else ''}</td>"
                   f"<td class='c'><span class='chip {tint(after(r))}'>{after(r)}</span><div class='s'>G{r['gravite_apres']} P{r['probabilite_apres']} D{r['detection']}</div></td></tr>"
                   for r, parts, _, values in merged(rows))
    return ('<table class="fm low"><colgroup><col style="width:21%"><col style="width:14%"><col style="width:31%"><col style="width:26%"><col style="width:8%"></colgroup>'
            f"<thead><tr><th>Pièces</th><th>Panne</th><th>Sur la carte</th><th>Pour l'utilisateur</th><th>Risque</th></tr></thead><tbody>{body}</tbody></table>")


def modes(rows):
    """Six wide columns instead of sixteen narrow ones."""
    e, body = html.escape, []
    for r, parts, nets, values in merged(rows):
        act = (f"{e(r['action'])}" if r["action"] else '<span class="s">Aucune action demandée</span>' if not row_faults(r) else "<b>Aucune</b>")
        act += f"<div class='s'>Preuve : {e(r['preuve'])}</div>" if r["preuve"] else ""
        body.append(f"<tr><td><b>{e(parts)}</b><div class='s'>{e(short(values, 3))}</div><div class='s'>{e(short(nets, 4))}</div></td>"
                    f"<td><b>{e(r['mode'])}</b><div class='s'>Cause : {e(r['cause'])}</div></td>"
                    f"<td>{e(r['effet_carte'])}<div class='u'>Pour l'utilisateur : {e(r['effet_utilisateur'])}</div></td>"
                    f"<td class='c'>{chip(score(r, 'gravite'), score(r, 'probabilite'), score(r, 'detection'))}</td><td>{act}</td>"
                    f"<td class='c'>{chip(score(r, 'gravite_apres'), score(r, 'probabilite_apres'))}</td></tr>")
    return ('<table class="fm"><colgroup><col style="width:17%"><col style="width:16%"><col style="width:29%"><col style="width:10%"><col style="width:18%"><col style="width:10%"></colgroup>'
            "<thead><tr><th>Pièces</th><th>Panne</th><th>Ce qui se passe</th><th>Risque</th><th>Action</th><th>Risque restant</th></tr></thead><tbody>"
            + "".join(body) + "</tbody></table>")


def grid(rows):
    """Severity x probability, with the number of failure modes in each box."""
    n = lambda g, p: sum((score(r, "gravite"), score(r, "probabilite")) == (g, p) for r in rows)  # noqa: E731
    return ('<table class="grid"><tr><th></th>' + "".join(f"<th>P = {p}</th>" for p in range(1, 5)) + "</tr>"
            + "".join(f"<tr><th>G = {g}</th>" + "".join(f'<td class="{tint(g * p)}">{n(g, p) or ""}</td>' for p in range(1, 5)) + "</tr>" for g in range(4, 0, -1)) + "</table>")


NAMES = {"": "Carte, alimentation et usage", "J": "Connecteurs", "U": "Circuits intégrés", "Q": "Transistors", "D": "Diodes et LED", "F": "Fusibles", "R": "Résistances",
         "C": "Condensateurs", "L": "Bobines et ferrites", "Y": "Horloges", "S": "Interrupteurs", "B": "Batteries", "?": "Autres pièces"}
CSS = """@page{size:A4 landscape;margin:13mm 13mm 16mm;@bottom-left{content:"FOOT";font:8.5pt Arial;color:#555}
@bottom-right{content:"Page " counter(page) " / " counter(pages);font:8.5pt Arial;color:#555}}
*{-webkit-print-color-adjust:exact;box-sizing:border-box}body{font:10.5pt/1.4 Arial,sans-serif;color:#1a1a1a;margin:0}h1{font-size:25pt;margin:0 0 1mm;color:#a21622}
h2{font-size:16pt;color:#a21622;margin:7mm 0 2mm;break-after:avoid}h3{font-size:12pt;margin:6mm 0 2mm;break-after:avoid}.new{break-before:page;margin-top:0}p{margin:1.5mm 0 2.5mm}
table{border-collapse:collapse;width:100%;margin:2mm 0 4mm}th{background:#a21622;color:#fff;text-align:left;font-size:9.5pt}th,td{padding:2mm 2.4mm;vertical-align:top;overflow-wrap:break-word;border-bottom:.6pt solid #cfcfcf}
tr{break-inside:avoid}thead{display:table-header-group}.fm{table-layout:fixed;font-size:9.5pt}.risk{font-size:9.5pt}.s{font-size:8.5pt;color:#555;margin-top:.6mm}.u{margin-top:1.2mm;color:#333;font-style:italic}
.low td{padding:1.2mm 2mm}.low .s{margin-top:0}.low .chip{font-size:10pt;padding:.2mm 2mm}.low b{font-size:9pt}.c{text-align:center}.chip{display:inline-block;min-width:10mm;padding:.8mm 2mm;border-radius:2mm;font-weight:bold;font-size:12pt;background:#eee}td.r,.chip.r{background:#f2a9a9}td.o,.chip.o{background:#ffdf9e}td.g,.chip.g{background:#cfe9c8}
.id td:first-child{width:48mm;font-weight:bold;color:#555}.id td{padding:1.3mm 2mm}.row{display:flex;gap:8mm;align-items:flex-start}.row>*{flex:1}.tiles{display:flex;gap:4mm;margin:3mm 0}
.tile{flex:1;padding:3mm 4mm;border-radius:2mm;background:#f2f2f2}.tile b{display:block;font-size:22pt;line-height:1.1}.tile.r{background:#f2a9a9}.tile.g{background:#cfe9c8}.grid{width:auto}.grid td{width:19mm;height:10mm;text-align:center;font-weight:bold;font-size:13pt;border:1.5pt solid #fff}
.sign{break-inside:avoid}.sign td{height:26mm;width:25%;border:.6pt solid #999}.draft{position:fixed;top:40%;left:14%;font-size:95pt;color:rgba(162,22,34,.05);transform:rotate(-22deg);font-weight:bold}"""


def pdf(project, prof, ident, rows, open_points, out):
    e = lambda v: html.escape(str(v if v not in (None, "") else "à compléter"))  # noqa: E731
    today = f"{date.today():%d/%m/%Y}"
    foot = re.sub(r'[\\"<>\n]', " ", f"{prof.get('produit') or project.name} {prof.get('version') or ''} - Étude de risques {ident} - {today}")
    info = [("Produit", f"{e(prof.get('produit'))}, version {e(prof.get('version'))}"), ("Usage prévu", e(prof.get("usage_prevu"))),
            ("Fabricant", f"{e(prof.get('fabricant'))}<br>{e(prof.get('adresse_postale'))}<br>{e(prof.get('adresse_electronique'))}"),
            ("Établi le", today), ("Identifiant", f"<b>{ident}</b>")]
    bad = [r for r in rows if row_faults(r)]
    hot = sorted((r for r in rows if r in bad or before(r) >= STOP or score(r, "gravite") == 4), key=lambda r: (r not in bad, -after(r), -before(r)))
    cool = [r for r in rows if r not in hot]
    todo = {}
    for r in bad:
        todo.setdefault(r["action"] or "Action à trouver", []).append(r)
    todo = sorted(todo.items(), key=lambda x: (-max(map(after, x[1])), -len(x[1])))
    names = lambda rs: ", ".join(dict.fromkeys(p for r in rs for p in (r["pieces"].split() if family(r["pieces"]) else [f"{r['pieces']} ({r['mode']})"])))  # noqa: E731
    plan = table(["N°", "Action", "Pannes réglées", "Pièces ou situations", "Risque actuel"],
                 [[i, a, len(rs), names(rs), max(map(after, rs)) or ""] for i, (a, rs) in enumerate(todo, 1)], "risk", (4,)) if todo else ""
    families = "".join(f"<h3>{NAMES[f]}</h3>{brief(x)}" for f in NAMES if (x := [r for r in cool if family(r["pieces"]) == f]))
    risk = project / "Certification" / "analyse-risques.md"
    other = [x for x in open_points if not x.startswith("AMDEC")]
    form = [re.sub(r" \(.*", "", x[14:]).replace("_", " ") for x in other if x.startswith("profil.json : ")]
    page = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>{html.escape(foot)}</title><style>{CSS.replace("FOOT", foot)}</style>
{'<div class="draft">BROUILLON</div>' if open_points else ''}
<h1>Étude de risques et AMDEC</h1><p>Ce qui peut tomber en panne, ce que ça provoque, et ce qui est fait pour l'éviter.</p>
<div class="row"><div><table class="id">{''.join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in info)}</table></div>
<div><b>Nombre de pannes par niveau de risque, avant action</b>{grid(rows)}<div class="s">G : gravité. P : probabilité. Rouge : {STOP} ou plus, bloque la vente.</div></div></div>
<div class="tiles"><div class="tile"><b>{len(rows)}</b>pannes étudiées</div><div class="tile g"><b>{len(rows) - len(bad)}</b>sans action obligatoire, ou réglées</div>
<div class="tile {'r' if bad else 'g'}"><b>{len(bad)}</b>encore ouvertes</div><div class="tile {'r' if todo else 'g'}"><b>{len(todo)}</b>action(s) à mener</div></div>
{'<h2 class="new">Ce qui reste à régler</h2><p>Chaque action règle plusieurs pannes. Le risque baisse seulement quand elle est faite et prouvée.</p>' + plan if todo else ''}
{"<h3>Autres points à compléter</h3>" + (f"<p>Fiche du produit (profil.json) : {html.escape(', '.join(form))}.</p>" if form else "") + "".join(f"<p>{html.escape(x)}</p>" for x in other if not x.startswith("profil.json : ")) if other else ""}
<h2>Comment lire les notes</h2>
{table(["Note", "Gravité (G)", "Probabilité (P)", "Détection (D)"], [
    ["1", "Gêne, aucune perte", "Presque impossible", "Vu tout de suite"], ["2", "Fonction perdue, pas de dégât", "Rare", "Vu pendant l'usage normal"],
    ["3", "Matériel détruit, ou mesure fausse crue juste", "Possible pendant la vie du produit", "Vu seulement par un contrôle"],
    ["4", "Feu, brûlure, choc électrique, blessure", "Attendu", "Invisible"]], "risk")}
<p>Risque = G × P, une seule panne à la fois. Une action et sa preuve sont obligatoires si G = 4, si le risque atteint {STOP}, ou si G = 3 et D = 4.</p>
<h2 class="new">Risques du produit</h2>{markdown(risk.read_text(encoding="utf-8")) if risk.exists() else "<p>analyse-risques.md absent.</p>"}
{f'<h2 class="new">AMDEC : pannes importantes ({len(hot)})</h2>' + modes(hot) if hot else ''}
{f'<h2>AMDEC : autres pannes ({len(cool)})</h2><p>Les pièces qui tombent en panne de la même façon, avec le même effet, sont sur une seule ligne.</p>' + families if cool else ''}
<div class="sign"><h2>Signatures</h2><p>En signant, le fabricant confirme avoir relu l'étude {ident} du {today} et accepter les risques restants.</p>
<table class="sign"><tr><th></th><th>Nom et fonction</th><th>Date</th><th>Signature</th></tr><tr><td>Rédigé par</td><td></td><td></td><td></td></tr>
<tr><td>Approuvé par le fabricant</td><td></td><td></td><td></td></tr></table></div></html>"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src, dst = Path(tmp) / "etude.html", Path(tmp) / "etude.pdf"
        src.write_text(page, encoding="utf-8")
        subprocess.run([browser(), "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={Path(tmp) / 'profile'}", "--no-pdf-header-footer",
                        f"--print-to-pdf={dst}", src.as_uri()], capture_output=True, timeout=90)
        if not dst.exists() or dst.read_bytes()[:4] != b"%PDF":
            sys.exit("the browser made no PDF")
        shutil.copy2(dst, out)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--completer", action="store_true")
    ap.add_argument("--pdf", action="store_true")
    ap.add_argument("--brouillon", action="store_true")
    a = ap.parse_args()
    project = Path(a.project_dir).resolve()
    folder, path = project / "Certification", project / "Certification" / "amdec.csv"
    if not (folder / "profil.json").exists():
        sys.exit("no Certification/ folder: marche.py --init first")
    if a.init:
        rows = wanted(project_files(project)[1])
        if path.exists():
            if not a.completer:
                sys.exit(f"{path} already exists: --completer adds the missing lines")
            old = load(path)
            have = {(r["pieces"], r["mode"]) for r in old}
            new = [r for r in rows if (r["pieces"], r["mode"]) not in have]
            save(path, old + new)
            print(f"{len(new)} line(s) added")
        else:
            save(path, rows)
            print(f"{path}: {len(rows)} failure modes to study")
    import marche
    case = marche.Case(project)
    risk = case.auto("risques")[0]
    bad, n = faults(project)
    todo = [f"profil.json : {x}" for x in case.faults] + [f"Risques du produit : {x}" for x in risk] + [f"AMDEC : {x}" for x in bad]
    print("\n".join(todo) or f"{n} failure modes studied, nothing left open")
    if a.pdf:
        if todo and not a.brouillon:
            sys.exit("no PDF to sign while something is open (--brouillon for a draft)")
        ident = study_id(project, case.print)
        out = folder / ("etude-risques-BROUILLON.pdf" if todo else "etude-risques.pdf")
        pdf(project, case.p, ident, load(path) if path.exists() else [], todo, out)
        print(f"{out}\ndocument {ident}" + ("" if todo else ": to be read, dated and signed by the manufacturer"))
    sys.exit(1 if todo else 0)


if __name__ == "__main__":
    main()
