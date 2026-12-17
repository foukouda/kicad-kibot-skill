---
name: kicad-kibot
description: Standard OPEN THRUST LAB pour les projets KiCad 10 + KiBot (template KDT_Hierarchical_KiBot) — démarrer un projet ou mettre un projet existant au standard, style graphique du schéma (A3, bandeaux rouges, panneaux DESCRIPTION / DESIGN NOTE / LAYOUT NOTE / CALCULS & BUDGET / TEST POINTS) et du PCB (sérigraphie en réserve, pastilles de test, couleurs des nets, tableau de versions), CI GitHub KiCad 10, README généré, process d'issues, et les règles pour modifier un .kicad_sch ou un .kicad_pcb sans casser le travail de l'utilisateur (avant/après, preuve ERC/DRC). À charger avant de créer, restyler, vérifier, documenter ou modifier un projet KiCad, sa configuration KiBot ou son dépôt GitHub.
---

# KiCad 10 + KiBot : le standard OPEN THRUST LAB

Ces règles viennent des projets OPEN_WEIGHT, OPEN_PHASE et OPEN_TEMP (`foukouda/…`), septembre à
décembre 2026. Les trois cartes ont la même identité : **vernis rouge `#A0141CF0`, sérigraphie
blanche**, rouge `162 22 34` dans le schéma. Quand une règle ne suffit pas, ouvrir l'équivalent et
copier : OPEN_PHASE pour le schéma et une carte de puissance, OPEN_TEMP pour une carte de capteurs,
OPEN_WEIGHT pour un encadré de câblage.

## Règles d'or

1. **Ne jamais toucher au routage ni au placement** du PCB sans demande explicite. Par défaut,
   seuls les noms changent (nets, références, textes de sérigraphie). Un défaut vu en chemin
   devient une proposition ou une issue, pas une correction silencieuse.
2. **Avant / après en image, puis attendre le « valide »** (ou « push », « c'est bon ») avant
   d'écrire un fichier KiCad du projet. Travailler sur une copie dans le scratchpad, garder une
   sauvegarde de l'original (il contient souvent du travail non commité).
3. **Prouver chaque changement** : `kicad_check.py` avant/après sans aucun nouvel élément,
   diff limité aux blocs visés, tracés des autres couches identiques. Voir
   [modifications-sures.md](references/modifications-sures.md).
4. **KiCad est souvent ouvert** : vérifier les `~*.lck`, le processus et les fenêtres, et relire
   les dates des fichiers juste avant d'écrire. L'utilisateur continue d'éditer pendant qu'on travaille.
5. **Les fichiers KiCad sont en CRLF** : les modifier en Python (octets, fin de ligne d'origine),
   jamais avec `sed`. Recoller les blocs par uuid dans le texte d'origine plutôt que de faire
   confiance à un `SaveBoard` complet.
6. **README.md est généré** par KiBot depuis `kibot_resources/templates/readme.txt` : modifier le
   gabarit (et le README pour qu'il soit juste avant la CI). Chaque chiffre de la doc est vérifié
   dans la netlist, avec son niveau de preuve.
7. **Les notes du schéma disent *pourquoi*** : l'utilisateur doit comprendre chaque choix en
   relisant la feuille. **Une seule langue par carte** : français par défaut (OPEN_WEIGHT,
   OPEN_TEMP), anglais simplifié ASD-STE100 si la carte est en anglais (OPEN_PHASE) ou sur demande.
8. **« push sur github » = `dev` puis `main`** (avance rapide), jamais de force push, jamais de
   tag sans demande (un tag X.Y.Z déclenche une release). `git pull` après chaque passage de la CI.
9. **Pas de texte nu** : sur le PCB comme sur le schéma, l'utilisateur attend le style dessiné
   (bandeaux, pastilles, texte en réserve), pas un texte posé à côté. Un nouvel élément copie une
   forme déjà présente sur une des trois cartes. Rendus et animations dans les vraies couleurs.
10. **Ne pas reproposer ce qui a été refusé** : le via stitching GND a été refusé deux fois sur
    OPEN_PHASE. Sans demande précise (où, quelle densité), ne pas le proposer.

## Quoi lire selon la demande

| Demande | Lire | Script |
|---|---|---|
| Nouveau projet, ou projet existant à mettre au standard | [projet-kibot.md](references/projet-kibot.md) | `new_project.py` |
| Créer, remplir ou restyler une feuille de schéma | [schema-style.md](references/schema-style.md) | `sch_style.py`, `sch_preview.py` |
| Sérigraphie, couleurs, plans, tableau, logos du PCB | [pcb-style.md](references/pcb-style.md) puis [modifications-sures.md](references/modifications-sures.md) | — |
| Toute écriture dans un `.kicad_sch` / `.kicad_pcb` | [modifications-sures.md](references/modifications-sures.md) | `kicad_check.py` |
| Vérifier, montrer un avant/après, rendre en 3D | [verification.md](references/verification.md) | `kicad_check.py`, `sch_preview.py` |
| Issues, PR, branches, push | [github-process.md](references/github-process.md) | `.github/github_setup.py` du projet |

## Scripts (dossier `scripts/`, Python 3.10+, lancer avec `python -I`)

| Script | Rôle |
|---|---|
| `new_project.py DEST --name OPEN_X --board NOM --repo foukouda/OPEN_X` | Nouveau projet : squelette maison (dix feuilles A3 au style OPEN_PHASE, carte vide rouge et blanche), ressources KDT épinglées, fichiers maison, CI en `DRAFT`, règles du fabricant, git `main` + `dev`. `--main-sheet` / `--frontend-sheet` nomment les pages 4 et 5. `--existing` : ajoute KiBot/CI/doc autour d'un projet existant sans toucher aux `.kicad_*`. |
| `sch_style.py audit *.kicad_sch` | Contrôle le style : A3, titre, palette, panneaux présents sur les feuilles fonctionnelles (noms français ou anglais), une seule langue par carte. OPEN_PHASE, OPEN_WEIGHT et OPEN_TEMP sortent OK. |
| `sch_style.py scaffold FEUILLE -o SORTIE` | Ajoute la colonne de notes et le panneau TEST POINTS (couleurs et cotes exactes) ; `--lang en` pour une carte en anglais. `band` et `tab` ajoutent un bandeau ou un onglet de voie. |
| `sch_preview.py PROJET SORTIE [--pages 4,5] [--words]` | PDF puis PNG des feuilles, sur une copie. `--words` donne la position de chaque mot (chevauchements). |
| `kicad_check.py PROJET --save avant.json` puis `--compare avant.json` | ERC + DRC avec parité schéma/PCB, comptés par type ; code 1 si un élément apparaît. |

## Façon de travailler

- Partir de `dev` à jour. Lire `CONTRIBUTING.md` et l'issue #1 du projet s'ils existent.
- Pour une demande visuelle (feuille, sérigraphie, plan) : proposer sur copie, rendre l'avant et
  l'après au même cadrage, les montrer (images ouvertes, ou page de comparaison si plusieurs
  couches), attendre la validation, écrire, prouver, puis commiter seulement si on le demande.
- Un commit = un changement cohérent, message à l'impératif en anglais avec le pourquoi et ce
  qui a été vérifié dans le corps, issue citée `(#N)`. Ligne dans `CHANGELOG.md` `[Unreleased]`.
- Dire ce qui n'a pas été fait ou pas pu être prouvé. Sans carte, on ne dit pas « ça marche ».
