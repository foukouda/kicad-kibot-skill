#!/usr/bin/env python3
"""Last step before selling a board: four locks, each one opens only on written proof.

Usage
  python -I marche.py PROJECT_DIR --init                  # create Certification/ (profile, parts table, documents to fill in)
  python -I marche.py PROJECT_DIR                         # state of the four locks
  python -I marche.py PROJECT_DIR --verrou conception     # one lock and those before it, exit code 1 while closed
  python -I marche.py PROJECT_DIR --aide ID               # what one check wants
  python -I marche.py PROJECT_DIR --preuve ID --nature simulation --fichier OUT/rayonnement.json
  python -I marche.py PROJECT_DIR --preuve ID --nature mesure --fichier report.pdf --valeur 5 --limite 14 --incertitude 6

Locks: conception (before ordering), carte (cheap tests on the real board), labo (before paying the laboratory),
vente (before the first sale). A lock never opens if an earlier one is closed. There is no option to force a check.
A proof is bound to the copper, the parts and the simulation values: change one and the proof is out of date.
Passing every check is not a certificate: only the laboratory report and the manufacturer's signature count.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import amdec  # noqa: E402
from kicad_check import drc, erc, kicad_cli, project_files  # noqa: E402
from pcb_blocs import blocks, kind, layer, read, reference  # noqa: E402

LOCKS = {"conception": "Avant de commander la carte", "carte": "Essais bon marché sur la vraie carte",
         "labo": "Avant de payer le laboratoire", "vente": "Avant la première vente"}
MODELS = Path(__file__).resolve().parent.parent / "assets" / "certification"
TODO = re.compile(r"À COMPLÉTER", re.I)
BOOL, NUM, TEXT = "oui/non", "nombre", "texte"
PROFILE = {
    "produit": TEXT, "version": TEXT, "fabricant": TEXT, "adresse_postale": TEXT, "adresse_electronique": TEXT,
    "grand_public": BOOL, "environnement": ("habitation", "industrie"), "usage_prevu": TEXT,
    "tension_max_dc_V": NUM, "tension_max_ac_V": NUM, "courant_max_A": NUM, "ambiante_max_C": NUM, "frequence_max_MHz": NUM,
    "branche_au_secteur": BOOL, "alimente_par_bloc_secteur": BOOL, "batterie_fournie": BOOL, "batterie_branchee_par_client": BOOL,
    "boitier_ferme": BOOL, "carte_de_mesure": BOOL, "echange_de_donnees": BOOL, "micrologiciel": BOOL, "vente_en_ligne": BOOL,
    "radio": BOOL, "jouet": BOOL, "medical": BOOL, "vehicule": BOOL, "pesage_ou_mesure_legale": BOOL,
}
SIM, MES, LAB, DOC = "simulation", "mesure", "labo", "document"
yes = lambda p: True  # noqa: E731
long_cable = lambda p: p["branche_au_secteur"] or any(c["cable_max_m"] > 3 for c in p["connecteurs"].values())  # noqa: E731
special = lambda p: any(p[k] for k in ("branche_au_secteur", "radio", "jouet", "medical", "vehicule", "pesage_ou_mesure_legale"))  # noqa: E731
over_lvd = lambda p: p["tension_max_dc_V"] >= 75 or p["tension_max_ac_V"] >= 50  # noqa: E731

# id: (lock, title, accepted proofs or "auto", applies to, (smallest margin, unit) or None, what to do)
CHECKS = {
    "domaine": ("conception", "Produit hors du cadre du skill : avis écrit d'un organisme", (LAB,), special, None,
                "Secteur, radio, jouet, médical, véhicule ou pesage légal : d'autres lois s'appliquent. Avis écrit d'un laboratoire ou d'un "
                "organisme notifié sur les textes et les normes, avant d'aller plus loin."),
    "regles": ("conception", "ERC, DRC et parité sans aucune erreur", "auto", yes, None, "Contrôle lancé ici même par kicad-cli."),
    "connecteurs": ("conception", "Chaque connecteur a son câble maximal", "auto", yes, None,
                    "Dans profil.json, une ligne par Jx de la carte : role, cable_max_m, accessible. La notice annoncera ces longueurs."),
    "pieces": ("conception", "Chaque référence : contrainte au pire cas, RoHS, disponibilité", "auto", yes, None,
               "Remplir Certification/pieces.csv, une ligne par référence fabricant, avec la source de chaque valeur. Au-dessus de 80 % de la "
               "limite, la colonne justification est obligatoire."),
    "revue": ("conception", "Revue complète, chaque erreur a une décision", (SIM,), yes, None,
              "revue.py, puis remplir la colonne Décision de revue.md pour chaque erreur, et donner revue.md."),
    "risques": ("conception", "Analyse de risques du produit", "auto", yes, None,
                "Remplir Certification/analyse-risques.md : échauffement, feu, court-circuit, inversion, surcharge, mauvais usage, CEM."),
    "amdec": ("conception", "AMDEC : modes de panne de chaque pièce", "auto", yes, None,
              "amdec.py --init, puis remplir Certification/amdec.csv : effets, notes de 1 à 4, action et preuve."),
    "etude-signee": ("conception", "Étude de risques et AMDEC datée et signée", (DOC,), yes, None,
                     "amdec.py --pdf, le fabricant relit, date et signe (à la main puis scan, ou signature numérique). Donner le PDF signé, avec "
                     "--document (identifiant imprimé) et --signataire. Claude ne signe jamais et ne pose pas d'image de signature."),
    "chaleur": ("conception", "Chaleur au pire cas, boîtier et air chaud compris", (SIM,), yes, (10, "°C"),
                "sim_chaleur.py avec ambiante_C au moins égale à celle du profil, h de 5 ou moins en boîtier fermé, et une limite pour chaque "
                "pièce qui chauffe. Donner chaleur.json. Il faut 10 °C de marge."),
    "rayonnement": ("conception", "Rayonnement estimé, câbles à leur longueur maximale", (SIM,), yes, (10, "dB"),
                    "sim_rayonnement.py avec tous les câbles et la classe du profil. Donner rayonnement.json. Les sources s'ajoutent : "
                    "la somme doit garder 10 dB, l'incertitude du calcul."),
    "decharge": ("conception", "Décharge électrostatique sur chaque connecteur accessible", (SIM,), yes, None,
                 "sim_circuit.py --only esd, niveau 4 kV ou plus, une broche par connecteur accessible (son nom contient J1, J2...). "
                 "Donner circuit.json."),
    "branchement": ("conception", "Branchement à chaud de l'alimentation", (SIM,), yes, None,
                    "sim_circuit.py --only branchement, avec la limite absolue de la pièce la plus fragile du rail. Donner circuit.json."),
    "couplage": ("conception", "Perturbations internes vers les mesures", (SIM,), lambda p: p["carte_de_mesure"], None,
                 "sim_champ.py sur le cuivre actuel, avec limite_uV pour chaque victime. Donner champ.json."),
    "immunite": ("conception", "Étude d'immunité : radio proche, salves, surtensions", (SIM, DOC), yes, None,
                 "Note écrite, port par port : champ radio, courant injecté dans les câbles, salves, surtension ; ce qui filtre, ce qui peut "
                 "se bloquer, et l'effet attendu sur la mesure ou la liaison."),
    "conduites": ("conception", "Perturbations renvoyées dans l'alimentation", (SIM, DOC),
                  lambda p: p["branche_au_secteur"] or p["alimente_par_bloc_secteur"], None,
                  "sim_circuit.py --only ondulation pour choisir le filtre, et la liste des blocs secteur marqués CE acceptés avec la carte."),
    "defauts": ("conception", "Pannes simples : court-circuit, inversion, surcharge", (SIM, DOC), yes, None,
                "Pour chaque entrée et sortie : ce qui coupe le courant (fusible, limitation), en combien de temps, et la température atteinte. "
                "Une batterie sans fusible peut mettre le feu."),
    "rattrapage": ("conception", "Emplacements de secours prévus sur la carte", (DOC,), yes, None,
                   "Liste des emplacements prêts si l'essai échoue : ferrite, condensateurs, RC du nœud qui commute, masse du blindage, capot. "
                   "Les ajouter après coup coûte une nouvelle carte et un nouvel essai."),
    "mesure-rails": ("carte", "Rails, démarrage et consommation mesurés", (MES,), yes, None, "Liste « Carte reçue » de fabrication.md."),
    "mesure-chaleur": ("carte", "Point le plus chaud mesuré, 30 minutes au pire cas", (MES,), yes, (5, "°C"),
                       "Valeur ramenée à l'ambiante maximale du profil : mesure + (ambiante_max - ambiante du jour)."),
    "mesure-cables": ("carte", "Courant de mode commun dans chaque câble", (MES,), yes, (6, "dBµA"),
                      "Pince de courant RF et analyseur de spectre, câble à sa longueur maximale, pire fréquence de 30 à 300 MHz. "
                      "La limite se calcule avec la formule de mise-sur-le-marche.md."),
    "mesure-spectre": ("carte", "Sonde de champ proche, 30 MHz à 1 GHz et plus", (MES,), yes, None,
                       "Relevé carte allumée et éteinte, pièce par pièce. La simulation s'arrête à 300 MHz : au-dessus, il n'y a que cette mesure. "
                       "Aller à 2, 5 ou 6 GHz selon la fréquence la plus haute de la carte."),
    "mesure-immunite": ("carte", "Décharges, salves et radio proche essayées", (MES, LAB), yes, None,
                        "Pistolet ESD loué ou demi-journée de pré-essai : 4 kV contact, 8 kV air, sur chaque point accessible. Téléphone et "
                        "talkie-walkie à côté des câbles. Noter blocages, redémarrages et erreurs de mesure."),
    "mesure-defauts": ("carte", "Pannes provoquées sur une carte sacrifiée", (MES,), yes, None,
                       "Inversion, court-circuit de chaque sortie, surcharge, ventilation bouchée : ni flamme, ni fumée, ni pièce brûlante."),
    "mesure-serie": ("carte", "Trois cartes au moins, mêmes résultats", (MES,), yes, None, "Même essai sur trois exemplaires, écarts notés."),
    "ecarts": ("carte", "Calculs comparés aux mesures", (DOC,), yes, None,
               "Chaque chiffre simulé à côté du chiffre mesuré. Un écart de plus de 6 dB ou de 10 °C : corriger le modèle et refaire le calcul."),
    "plan-essais": ("labo", "Plan d'essais complet", "auto", yes, None,
                    "Remplir Certification/plan-essais.md : normes et éditions, ports, modes, câbles, critères chiffrés. Sans critère chiffré, "
                    "le laboratoire ne peut pas dire si la carte passe."),
    "devis": ("labo", "Normes et devis confirmés par le laboratoire", (LAB,), yes, None,
              "Écrit du laboratoire : normes et éditions retenues, essais par port, durée, prix d'un pré-essai et d'un nouvel essai."),
    "materiel": ("labo", "Matériel prêt pour le jour d'essai", (DOC,), yes, None,
                 "Trois cartes de la version exacte, câbles de la notice, charge, programme qui tourne seul, ferrites, condensateurs, ruban "
                 "de cuivre, fer à souder."),
    "notice-prete": ("labo", "Notice rédigée", "auto", yes, None,
                     "Remplir Certification/notice.md. Les câbles et les limites de la notice sont ceux de l'essai."),
    "essai-emission": ("vente", "Rapport d'essai : émissions conformes", (LAB,), yes, None,
                       "Rapport du laboratoire, câbles et version de la notice."),
    "essai-immunite": ("vente", "Rapport d'essai : immunité conforme", (LAB,), yes, None, "Rapport du laboratoire avec les critères du plan d'essais."),
    "securite-electrique": ("vente", "Sécurité électrique (directive basse tension)", (LAB,), over_lvd, None,
                            "À partir de 75 V continu ou 50 V alternatif : norme de sécurité du produit, par un laboratoire."),
    "batterie": ("vente", "Batterie : transport, marquage, reprise", (DOC,), lambda p: p["batterie_fournie"], None,
                 "Rapport UN 38.3 du fournisseur, règlement (UE) 2023/1542, identifiant de la filière batteries."),
    "longs-cables": ("vente", "Salves, injection et surtension sur les câbles de plus de 3 m", (LAB,), long_cable, None,
                     "Ces essais s'ajoutent quand un câble peut dépasser 3 m. Limiter la longueur dans la notice les évite souvent : à confirmer "
                     "avec le laboratoire."),
    "cyber": ("vente", "Cybersécurité (règlement (UE) 2024/2847)", (DOC,), lambda p: p["echange_de_donnees"] or p["micrologiciel"], None,
              "Note écrite : le produit est-il concerné, qui reçoit les alertes, durée de suivi. Signalement obligatoire depuis le "
              "11 septembre 2026, le reste au 11 décembre 2027."),
    "marquage": ("vente", "Marquage de la carte ou de l'emballage", (DOC,), yes, None,
                 "Photo : CE, type et numéro de série, nom et adresse du fabricant, poubelle barrée. Le CE ne se pose qu'après la déclaration."),
    "declaration": ("vente", "Déclaration UE de conformité signée", (DOC,), yes, None,
                    "Remplir declaration-ue.md, la signer, donner le PDF signé. Elle cite les normes et éditions du rapport d'essai."),
    "dechets": ("vente", "Déchets électroniques et emballages", (DOC,), yes, None,
                "Adhésion à un éco-organisme et identifiant unique, pour les équipements et pour les emballages ; ou réponse écrite de "
                "l'éco-organisme si la carte seule n'est pas concernée."),
    "annonce": ("vente", "Annonce de vente en ligne", (DOC,), lambda p: p["vente_en_ligne"], None,
                "Copie de la page : fabricant, adresses, photo, type, avertissements, identifiants uniques, en français."),
    "serie": ("vente", "Contrôle de chaque carte vendue", (DOC,), yes, None,
              "Essai de fin de fabrication, numéro de série noté, et règle : toute pièce ou piste changée repasse par les verrous."),
    "dossier": ("vente", "Dossier technique archivé pour 10 ans", (DOC,), yes, None,
                "Schéma, Gerbers, liste des pièces, rapports, analyse de risques, déclaration, notice ; deux copies, une personne responsable."),
}
PART_COLUMNS = ["reference_fabricant", "pieces", "grandeur", "pire_cas", "limite", "unite", "source_limite", "justification",
                "rohs", "source_rohs", "disponible"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def board(pcb):
    """Electrical fingerprint, connectors and {manufacturer number: references} of a board. Silkscreen changes do not count."""
    text, _ = read(pcb)
    keep, plugs, parts, naked = [], [], {}, []
    for i, j in blocks(text):
        b = text[i:j]
        k = kind(b)
        if k in ("segment", "via", "arc", "zone", "footprint", "setup", "layers", "general") or \
                (k.startswith("gr_") and re.search(r"\.Cu|Edge\.Cuts", layer(b))):
            keep.append(b)
        if k != "footprint":
            continue
        ref, attr = reference(b), (re.search(r"\(attr ([^)]*)\)", b) or [0, ""])[1]
        if re.fullmatch(r"J\d+\w*", ref):
            plugs.append(ref)
        if re.search(r"exclude_from_bom|dnp|board_only", attr) or not re.fullmatch(r"[A-Za-z]+\d+\w*", ref) or re.match(r"(TP|LOGO|NT|FID|H)\d", ref):
            continue
        m = re.search(r'\(property "(?:Manufacturer_Part_Number|MPN|MP)" "([^"]+)"', b)
        if m:
            parts.setdefault(m[1].strip(), []).append(ref)
        else:
            naked.append(ref)
    return sha("\n".join(sorted(keep)).encode()), sorted(set(plugs)), parts, sorted(naked)


def placeholders(path):
    """Reasons why a document is not finished."""
    if not path.is_file():
        return f"{path.name} n'existe pas"
    if path.stat().st_size < 200:
        return f"{path.name} est vide ou presque"
    if path.suffix.lower() in (".md", ".txt", ".html", ".csv"):
        n = len(TODO.findall(path.read_text(encoding="utf-8")))
        if n:
            return f"{path.name} : {n} champ(s) « À COMPLÉTER »"
    return ""


def profile_faults(p):
    out = []
    for k, want in PROFILE.items():
        v = p.get(k)
        if want == BOOL:
            ok = isinstance(v, bool)
        elif want == NUM:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
        elif want == TEXT:
            ok = isinstance(v, str) and bool(v.strip())
        else:
            ok = v in want
        if not ok:
            out.append(f"{k} ({want if isinstance(want, str) else ' ou '.join(want)})")
    for ref, c in (p.get("connecteurs") or {}).items():
        if not (isinstance(c, dict) and str(c.get("role") or "").strip() and isinstance(c.get("cable_max_m"), (int, float))
                and not isinstance(c.get("cable_max_m"), bool) and c["cable_max_m"] >= 0 and isinstance(c.get("accessible"), bool)):
            out.append(f"connecteurs.{ref} (role, cable_max_m, accessible)")
    if not isinstance(p.get("connecteurs"), dict):
        out.append("connecteurs")
    if not out and p["grand_public"] and p["environnement"] != "habitation":
        out.append("environnement : un produit grand public va en habitation")
    return out


def number(s):
    try:
        v = float(str(s).replace(",", "."))
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def parts_faults(path, parts, naked):
    out = [f"sans référence fabricant : {', '.join(naked[:8])}{'...' if len(naked) > 8 else ''}"] if naked else []
    if not path.exists():
        return out + ["pieces.csv n'existe pas"]
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    if rows and set(PART_COLUMNS) - set(rows[0]):
        return out + [f"pieces.csv : colonnes manquantes {sorted(set(PART_COLUMNS) - set(rows[0]))}"]
    seen, bad = set(), []
    for r in rows:
        r = {k: (v or "").strip() for k, v in r.items() if k}
        n, v, lim = r["reference_fabricant"], number(r["pire_cas"]), number(r["limite"])
        seen.add(n)
        why = [c for c in ("grandeur", "unite", "source_limite", "source_rohs") if not r[c]]
        if v is None or lim is None or lim <= 0:
            why.append("pire_cas/limite")
        elif abs(v) > lim:
            why.append(f"{v:g} dépasse {lim:g} {r['unite']}")
        elif abs(v) > .8 * lim and not r["justification"]:
            why.append(f"{abs(v) / lim:.0%} de la limite sans justification")
        if r["rohs"].lower() not in ("oui", "exemption"):
            why.append("rohs")
        if r["disponible"].lower() != "oui":
            why.append("disponible")
        if why:
            bad.append(f"{n} ({', '.join(why)})")
    lost = sorted(set(parts) - seen)
    if lost:
        out.append(f"{len(lost)} référence(s) absente(s) de pieces.csv : {', '.join(lost[:4])}{'...' if len(lost) > 4 else ''}")
    if bad:
        out.append(f"{len(bad)} ligne(s) à finir : {'; '.join(bad[:3])}{'...' if len(bad) > 3 else ''}")
    return out


def read_sim(cid, file, p, conf):
    """Faults found in the result file of a simulation: the numbers are read here, never typed."""
    if cid == "revue":
        rows = [x for x in file.read_text(encoding="utf-8").splitlines() if x.startswith("| erreur |")]
        if "Décision" not in file.read_text(encoding="utf-8"):
            return ["ce n'est pas un revue.md"], ""
        if "non faite" in file.read_text(encoding="utf-8"):
            return ["une analyse est marquée « non faite »"], ""
        left = [x.split("|")[2].strip() for x in rows if not x.rstrip().rstrip("|").rpartition("|")[2].strip()]
        return ([f"erreurs sans décision : {', '.join(left)}"] if left else []), f"{len(rows)} erreur(s) triée(s)"
    try:
        d = json.loads(file.read_text(encoding="utf-8"))
    except ValueError:
        return ["il faut le fichier .json de la simulation"], ""
    out, note = [], ""
    c = conf.get({"decharge": "esd", "branchement": "alimentation", "couplage": "champ"}.get(cid, cid)) or {}
    if not c:
        return [f"Simulation/simulation.json n'a pas la partie de « {cid} »"], ""
    try:
        if cid == "chaleur":
            limits, floor = c.get("limites_C", {}), CHECKS[cid][4][0]
            if c["ambiante_C"] < p["ambiante_max_C"]:
                out.append(f"calcul à {c['ambiante_C']:g} °C, le profil demande {p['ambiante_max_C']:g} °C")
            if p["boitier_ferme"] and max(x["h"] for x in c["cas"]) > 5:
                out.append("boîtier fermé : h de 5 au plus pour chaque cas")
            if {x["nom"] for x in d} != {x["nom"] for x in c["cas"]}:
                out.append("les cas du résultat ne sont pas ceux de simulation.json")
            hot = {q.split(".")[0] for x in c["cas"] for q, mw in x["pertes_mW"].items() if mw > 0}
            free = sorted(hot - {q.split(".")[0] for q in limits})
            if free:
                out.append(f"pièces sans limite : {', '.join(free[:8])}")
            gaps = [(lim - x["parts"][q], q, x["nom"]) for x in d for q, lim in limits.items() if q in x["parts"]]
            lost = sorted({q for q in limits if any(q not in x["parts"] for x in d)})
            if lost or not gaps:
                out.append(f"pièces limitées absentes du résultat : {', '.join(lost)}")
            if gaps:
                g, q, where = min(gaps)
                note = f"marge {g:.0f} °C sur {q} ({where})"
                if g < floor:
                    out.append(f"{note}, il en faut {floor}")
        elif cid == "rayonnement":
            want = "B" if p["environnement"] == "habitation" else "A"
            if c["classe"] > want:
                out.append(f"classe {c['classe']} calculée, classe {want} demandée")
            for ref, x in p["connecteurs"].items():
                got = c["cables"].get(ref, {}).get("longueur_m", 0)
                if x["cable_max_m"] > got + 1e-9:
                    out.append(f"{ref} : câble de {x['cable_max_m']:g} m dans le profil, {got:g} m dans le calcul")
            if set(d) != set(c["sources"]):
                out.append("les sources du résultat ne sont pas celles de simulation.json")
            total = -20 * math.log10(sum(10 ** (-x["marge_dB"] / 20) for x in d.values()))
            worst = min(d, key=lambda n: d[n]["marge_dB"])
            note = f"marge {total:+.1f} dB toutes sources ajoutées, pire : {worst}"
            if total < CHECKS[cid][4][0]:
                out.append(f"{note}, il faut 10 dB")
        elif cid == "decharge":
            if c["niveau_kV"] < 4:
                out.append(f"niveau {c['niveau_kV']:g} kV, il faut 4 kV")
            pins = {x["Broche"] for x in d["esd"]}
            if pins != set(c["broches"]):
                out.append("les broches du résultat ne sont pas celles de simulation.json")
            miss = [r for r, x in p["connecteurs"].items() if x["accessible"] and not any(re.search(rf"\b{r}\b", q) for q in pins)]
            if miss:
                out.append(f"connecteurs accessibles sans calcul : {', '.join(miss)}")
            bad = [x["Broche"] for x in d["esd"] if any("**" in v for v in x.values())]
            if bad:
                out.append(f"courant trop fort : {', '.join(bad)}")
            note = f"{len(pins)} broche(s)"
        elif cid == "branchement":
            rows = d["branchement"]
            if not rows or any("**" in v for x in rows for v in x.values()):
                out.append("tension trop haute, ou aucun résultat")
            if max(c["cable_m"]) + 1e-9 < max([x["cable_max_m"] for x in p["connecteurs"].values() if "alim" in x["role"].lower()] or [0]):
                out.append("câble d'alimentation plus court que celui du profil")
            note = f"{len(rows)} cas"
        elif cid == "couplage":
            if set(d["couplages"]) != set(c["sources"]):
                out.append("toutes les sources n'ont pas été simulées")
            free = [n for n, v in c["victimes"].items() if "limite_uV" not in v]
            if free:
                out.append(f"victimes sans limite_uV : {', '.join(free)}")
            md = file.with_suffix(".md")
            if not md.exists():
                out.append("champ.md doit accompagner champ.json")
            elif "dépasse" in md.read_text(encoding="utf-8") or "**Incomplet**" in md.read_text(encoding="utf-8"):
                out.append("champ.md annonce un dépassement ou un calcul incomplet")
            note = f"{len(d['couplages'])} source(s), {len(c['victimes'])} mesure(s)"
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as e:
        return [f"résultat ou réglages illisibles ({type(e).__name__} : {e})"], ""
    return out, note


PARSED = {"revue", "chaleur", "rayonnement", "decharge", "branchement", "couplage"}


class Case:
    def __init__(self, project):
        self.project = project
        self.dir = project / "Certification"
        _, self.pcb = project_files(project)
        self.print, self.plugs, self.parts, self.naked = board(self.pcb)
        conf = project / "Simulation" / "simulation.json"
        self.conf = json.loads(conf.read_text(encoding="utf-8")) if conf.exists() else {}
        self.confsha = sha(json.dumps(self.conf, sort_keys=True).encode())
        self.log = self.dir / "preuves.json"
        if not (self.dir / "profil.json").exists():
            sys.exit(f"{self.dir / 'profil.json'} not found: run --init")
        self.p = json.loads((self.dir / "profil.json").read_text(encoding="utf-8"))
        self.proofs = json.loads(self.log.read_text(encoding="utf-8")) if self.log.exists() else {}
        self.faults = profile_faults(self.p)

    def simsha(self, cid):
        """Only the values this check reads: a new thermal case must not cancel the radiation run."""
        part = {"decharge": ["esd"], "branchement": ["alimentation"], "couplage": ["champ"], "chaleur": ["chaleur"], "rayonnement": ["rayonnement"]}.get(cid)
        return sha(json.dumps({k: self.conf.get(k) for k in part}, sort_keys=True).encode()) if part else None

    def auto(self, cid):
        if cid == "regles":
            cli = kicad_cli()
            with tempfile.TemporaryDirectory() as tmp:
                got = {**erc(cli, project_files(self.project)[0], tmp), **drc(cli, self.pcb, tmp, True)}
            bad = {k: n for k, n in got.items() if not k.startswith("warning:")}
            return [f"{n} {k}" for k, n in bad.items()], f"{sum(got.values())} alerte(s)"
        if cid == "connecteurs":
            mine = set(self.p["connecteurs"])
            out = [f"absents du profil : {', '.join(sorted(set(self.plugs) - mine))}"] if set(self.plugs) - mine else []
            return out + ([f"pas sur la carte : {', '.join(sorted(mine - set(self.plugs)))}"] if mine - set(self.plugs) else []), f"{len(mine)} connecteur(s)"
        if cid == "pieces":
            return parts_faults(self.dir / "pieces.csv", self.parts, self.naked), f"{len(self.parts)} référence(s)"
        if cid == "amdec":
            bad, n = amdec.faults(self.project)
            return bad, f"{n} modes de panne étudiés"
        path = self.dir / {"risques": "analyse-risques.md", "plan-essais": "plan-essais.md", "notice-prete": "notice.md"}[cid]
        why = placeholders(path)
        bad = [why] if why else []
        if path.is_file():
            rows = [[c.strip() for c in x.strip().strip("|").split("|")] for x in path.read_text(encoding="utf-8").splitlines() if x.startswith("|")]
            holes = [r for r in rows if not all(r)]
            if holes:
                bad.append(f"{len(holes)} ligne(s) de tableau avec une case vide, dont « {holes[0][0]} »")
            if cid == "risques" and not holes:
                left = [(r[0], number(r[6])) for r in rows if len(r) == 8 and r[0] != "Danger" and set(r[0]) != {"-"}]
                high = [n for n, v in left if v is None or v >= 8]
                if high or len(left) < 5:
                    bad.append(f"risque restant de 8 ou plus, ou pas en chiffres : {', '.join(high)}" if high else "moins de 5 dangers étudiés")
        return bad, "document rempli"

    def state(self, cid):
        """(status, text)"""
        lock, _, natures, applies, floor, _ = CHECKS[cid]
        if natures == "auto":
            bad, note = self.auto(cid)
            return ("MANQUE" if bad else "OK"), " ; ".join(bad) or note
        e = self.proofs.get(cid)
        if not e:
            return "MANQUE", f"preuve attendue : {' ou '.join(natures)}"
        f = self.dir / e["fichier"]
        if not f.is_file():
            return "MANQUE", f"{e['fichier']} a disparu"
        if sha(f.read_bytes()) != e["sha256"]:
            return "PÉRIMÉ", f"{e['fichier']} a changé depuis son enregistrement"
        if e["carte"] != self.print:
            return "PÉRIMÉ", f"la carte a changé depuis le {e['date']}"
        if e.get("simulation") != (self.simsha(cid) if e["nature"] == SIM else None):
            return "PÉRIMÉ", "Simulation/simulation.json a changé depuis"
        if e["version"] != self.p["version"]:
            return "PÉRIMÉ", f"preuve de la version {e['version']}"
        if cid == "etude-signee" and e.get("document") != amdec.study_id(self.project, self.print):
            return "PÉRIMÉ", f"l'étude a changé depuis la signature ({e.get('document')})"
        bad, note = self.judge(cid, e, f)
        return ("ÉCHEC" if bad else "OK"), " ; ".join(bad) or f"{note or e['nature']}, {e['date']}"

    def judge(self, cid, e, f):
        floor = CHECKS[cid][4]
        if cid in PARSED:
            return read_sim(cid, f, self.p, self.conf)
        why = placeholders(f)
        if why:
            return [why], ""
        if floor:
            gap, need = e["limite"] - e["valeur"], max(floor[0], e["incertitude"])
            note = f"{e['valeur']:g} pour {e['limite']:g} {floor[1]}, marge {gap:g}"
            return ([f"{note}, il en faut {need:g}"] if gap < need else []), note
        if cid == "etude-signee":
            if self.auto("risques")[0] or self.auto("amdec")[0]:
                return ["étude signée avant d'être finie"], ""
            return [], f"document {e['document']} signé par {e['signataire']}"
        return [], ""

    def add(self, a):
        cid, src = a.preuve, Path(a.fichier or "")
        if cid not in CHECKS:
            sys.exit(f"unknown check {cid!r}")
        natures, floor = CHECKS[cid][2], CHECKS[cid][4]
        if natures == "auto":
            sys.exit(f"{cid} is checked automatically, it takes no proof: {CHECKS[cid][5]}")
        if a.nature not in natures:
            sys.exit(f"{cid} wants --nature {' or '.join(natures)}, not {a.nature}")
        if not src.is_file():
            sys.exit("--fichier: give the result or the report")
        if not self.p.get("version"):
            sys.exit("fill in profil.json first: a proof belongs to a version")
        if cid in PARSED and src.stat().st_mtime < max(self.pcb.stat().st_mtime, 0):
            sys.exit(f"{src.name} is older than the board file: run the simulation again")
        e = {"nature": a.nature, "date": f"{date.today():%Y-%m-%d}", "version": self.p["version"], "carte": self.print,
             "simulation": self.simsha(cid) if a.nature == SIM else None}
        if floor and cid not in PARSED:
            if None in (a.valeur, a.limite, a.incertitude) or a.incertitude < 0 or not all(map(math.isfinite, (a.valeur, a.limite, a.incertitude))):
                sys.exit(f"{cid} wants --valeur, --limite and --incertitude, in {floor[1]}")
            e.update(valeur=a.valeur, limite=a.limite, incertitude=a.incertitude)
        if cid == "etude-signee":
            now, raw = amdec.study_id(self.project, self.print), src.read_bytes()
            if not (a.signataire or "").strip() or (a.document or "").strip().upper() != now:
                sys.exit(f"etude-signee wants --signataire and --document, the identifier printed on the signed pages (now {now})")
            blank = self.dir / "etude-risques.pdf"
            if raw[:4] != b"%PDF" or (blank.exists() and raw == blank.read_bytes()):
                sys.exit("this is not a PDF, or it is the unsigned one")
            e.update(document=now, signataire=a.signataire.strip())
        folder = self.dir / "preuves" / cid
        folder.mkdir(parents=True, exist_ok=True)
        for x in [src] + ([src.with_suffix(".md")] if cid == "couplage" and src.with_suffix(".md").exists() else []):
            if x.resolve() != (folder / x.name).resolve():
                shutil.copy2(x, folder / x.name)
        f = folder / src.name
        e.update(fichier=f.relative_to(self.dir).as_posix(), sha256=sha(f.read_bytes()))
        self.proofs[cid] = e
        self.log.write_text(json.dumps(self.proofs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print("{}: {} ({})".format(cid, *self.state(cid)))


def locks(case, upto="vente"):
    """Print the locks up to one, return True when they are all open."""
    if case.faults:
        print("profil.json incomplet, rien ne peut être jugé :\n  " + "\n  ".join(case.faults))
        return False
    names = list(LOCKS)
    open_ = True
    for lock in names[:names.index(upto) + 1]:
        rows = [(cid, *case.state(cid)) for cid, c in CHECKS.items() if c[0] == lock and c[3](case.p)]
        left = sum(r[1] != "OK" for r in rows)
        here = open_ and not left
        print(f"\n{'OUVERT' if here else 'FERMÉ '}  {lock} : {LOCKS[lock].lower()} ({len(rows) - left}/{len(rows)})"
              + ("" if open_ or left else ", un verrou précédent est fermé"))
        for cid, status, text in rows:
            print(f"  {status:<7} {cid:<19} {CHECKS[cid][1]}\n          {text}")
        open_ = here
    skipped = [f"{cid} ({c[1].split(' :')[0]})" for cid, c in CHECKS.items() if not c[3](case.p) and names.index(c[0]) <= names.index(upto)]
    if skipped:
        print("\nsans objet d'après le profil, à relire : " + " ; ".join(skipped))
    print("\nCes contrôles augmentent les chances de passer du premier coup. Ils ne remplacent ni le laboratoire ni la signature du fabricant.")
    return open_


def init(project):
    out = project / "Certification"
    if out.exists():
        sys.exit(f"{out} already exists")
    _, pcb = project_files(project)
    _, plugs, parts, _ = board(pcb)
    shutil.copytree(MODELS, out)
    prof = {k: None for k in PROFILE}
    prof["connecteurs"] = {r: {"role": None, "cable_max_m": None, "accessible": None} for r in plugs}
    (out / "profil.json").write_text(json.dumps(prof, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    with open(out / "pieces.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(PART_COLUMNS)
        w.writerows([n, " ".join(sorted(r))] + [""] * (len(PART_COLUMNS) - 2) for n, r in sorted(parts.items()))
    print(f"{out}: fill in profil.json first, then pieces.csv and the documents")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project_dir")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--init", action="store_true")
    g.add_argument("--verrou", choices=list(LOCKS))
    g.add_argument("--aide", metavar="ID")
    g.add_argument("--preuve", metavar="ID")
    ap.add_argument("--nature", choices=(SIM, MES, LAB, DOC))
    ap.add_argument("--fichier")
    ap.add_argument("--document", help="etude-signee: identifier printed on the signed pages")
    ap.add_argument("--signataire", help="etude-signee: who signed")
    for x in ("--valeur", "--limite", "--incertitude"):
        ap.add_argument(x, type=float)
    a = ap.parse_args()
    project = Path(a.project_dir).resolve()
    if a.init:
        return init(project)
    if a.aide:
        if a.aide not in CHECKS:
            ap.error(f"one of {', '.join(CHECKS)}")
        c = CHECKS[a.aide]
        print(f"{a.aide} : {c[1]}\nverrou : {c[0]}\npreuve : {c[2] if c[2] == 'auto' else ' ou '.join(c[2])}"
              + (f"\nmarge  : {c[4][0]} {c[4][1]} au moins, et jamais moins que l'incertitude" if c[4] else "") + f"\n{c[5]}")
        return
    case = Case(project)
    if a.preuve:
        return case.add(a)
    sys.exit(0 if locks(case, a.verrou or "vente") else 1)


if __name__ == "__main__":
    main()
