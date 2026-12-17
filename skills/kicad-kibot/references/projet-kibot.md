# Projet, template KDT et KiBot

## Démarrer

```
python -I scripts/new_project.py C:\...\OPEN-TEMP --name OPEN_TEMP --board AD7124-8 ^
    --repo foukouda/OPEN_TEMP --tagline "Temperature sensing board" --fab jlcpcb-4l ^
    --main-sheet "AD7124-8 - ADC" --frontend-sheet "NTC - Thermistors"
```

Le projet part du **squelette maison** (`assets/skeleton/`) : dix feuilles A3 déjà au style
OPEN_PHASE (page de garde, Block Diagram, Project Architecture, feuille du circuit principal,
feuille du front-end, Power Supply - Analog Rails, Connectors, Holes - Fiducials avec H1-H4 M3,
Power - Sequencing, Revision History), textes « À remplir », carte vide avec les couches de
documentation KDT, stackup JLCPCB 4 couches, **vernis rouge `#A0141CF0` / sérigraphie blanche**,
couleurs des rails et affichage sur tout le cuivre. Ce squelette est
tiré du premier OPEN_TEMP par `tools/make_skeleton.py` (dans le dépôt du skill) ; pour le changer,
modifier un projet vide puis relancer cet outil.

- Noms : projet `OPEN_<FONCTION>` en majuscules (OPEN_WEIGHT, OPEN_PHASE), dépôt GitHub du même
  nom sous `foukouda`. `--board` est le nom imprimé dans les cartouches (OPEN_PHASE : PHASETRACKER,
  OPEN_WEIGHT : AD7190). `--main-sheet` et `--frontend-sheet` nomment les pages 4 et 5 par
  fonction ; le nom de feuille hiérarchique en découle (`AD7124-8 - ADC` → `AD7124-8_ADC`).
- Après la création : ERC 1 (GND sans `PWR_FLAG` tant que l'alimentation n'est pas dessinée),
  DRC `invalid_outline` et 4 `missing_footprint` (H1-H4 à passer sur le PCB avec F8) : normal pour
  un projet vide.
- Commande JLCPCB : choisir **Red** dans le formulaire (les Gerbers ne portent pas la couleur), avec
  des Gerbers tracés **en local** : la CI n'a pas les polices de la sérigraphie
  (voir [pcb-style.md](pcb-style.md)).
- `--fab` : `jlcpcb-4l` (JLCPCB 4 couches, JLC04161H-7628, minimums JLC) ou `pcbway-6l-2oz`
  (règles PCBWay utilisées par OPEN_PHASE). Pour un autre fabricant, écrire un `.kicad_dru` avec
  ses minimums en gardant le bloc « Silkscreen » (texte ≥ 0,8 mm, trait ≥ 0,15 mm, pastille ↔
  sérigraphie ≥ 0,15 mm) et l'exclusion de courtyard des TP et fiducials.
- Le script ne pousse rien. Créer le dépôt GitHub seulement si l'utilisateur le demande
  (`gh repo create … --private`), puis `python -I .github/github_setup.py` pour les labels et jalons.
- Projet existant : `--existing`. Les `.kicad_*` ne sont pas touchés ; renommer ensuite les
  feuilles et compléter les pages à la main (voir plus bas), en suivant [modifications-sures.md](modifications-sures.md).

Le template est **KDT_Hierarchical_KiBot** (nguyen-v, MIT), épinglé au commit `82d3b1f` : la base
d'OPEN_PHASE et d'OPEN_WEIGHT (`079a4ec`) plus `collect_images: 'no'` sur les sorties `report`,
sans quoi la CI `DRAFT` d'une carte sans contour plante (KiBot ≥ 1.9.1 lance d'abord toutes les
impressions PCB, et la note de fabrication ne trouve pas de table de perçage ; vu sur OPEN_TEMP).
Ne monter de version (`--kdt-ref`) qu'en vérifiant une CI complète sur un projet de test.

## Ce que le standard change par rapport au template KDT

| Fichier | Changement |
|---|---|
| `.github/workflows/ci.yaml` | Étapes KiCad 10 (`INTI-CMNB/KiBot@v2_dk10`), `kicad_version: 10`, groupe `all_group_k9` pour 9 et 10 ; variante `DRAFT` pour un nouveau projet, `PRELIMINARY` dans le fichier pour un projet existant |
| `kibot_yaml/kibot_main.yaml` | `definitions:` remplies : PROJECT_NAME, BOARD_NAME, COMPANY `OPEN THRUST LAB`, DESIGNER `SIEBERT DIMITRY`, LOGO `Logos/LOGO.png`, GIT_URL. `MPN_FIELD: 'Manufacturer_Part_Number'` et `MAN_FIELD: 'Manufacturer_Name'` : les noms de champs des symboles (style SamacSys), sinon les colonnes MPN de la BOM restent vides |
| `kibot_yaml/kibot_globals.yaml` | Couleurs nommées pour les notes de fabrication (`red` / `white`) car le stackup utilise une couleur personnalisée |
| `kibot_yaml/kibot_pre_set_text_variables.yaml` | Commentaire : comment ajouter une colonne de version à la page Revision History après un tag |
| `kibot_resources/scripts/get_changelog.py` | Lecture en UTF-8 et `## [Unreleased]` accepté sans date (sinon la page Revision History reste vide) |
| `kibot_resources/templates/readme.txt` | Gabarit du README maison (sections ci-dessous) |
| `Templates/KDT_Template_GIT.kicad_wks` | Logo INGÉNIERIE FRANCE dans le cartouche (pas de logo posé sur chaque feuille) |
| `.gitignore`, `.gitattributes`, `.gitconfig` | Sauvegardes, `.history/`, caches de plugins, sorties Fabrication Toolkit, restes SamacSys ; STEP en binaire ; filtres qui retirent les dates des sorties générées (inactifs tant qu'on n'a pas fait `git config --local include.path ../.gitconfig`) |
| `CONTRIBUTING.md`, `.github/ISSUE_TEMPLATE/`, PR template, `github_setup.py` | Process d'issues ([github-process.md](github-process.md)) |
| `LICENSE` | CERN-OHL-P v2 (le MIT du template ne s'applique qu'à la config KiBot, crédité dans le README) |
| `.mcp.json` | Serveur `kicad-mcp-pro` (uvx) avec `KICAD_CLI` |

## Bibliothèques autonomes

Tout ce que la carte utilise est dans le dépôt, pour qu'un clone neuf s'ouvre complet :

- `lib/lib_sym/<PROJET>.kicad_sym` (une seule bibliothèque de symboles),
  `lib/lib_fp/<PROJET>.pretty`, `lib/3d_models/`.
- `sym-lib-table` et `fp-lib-table` du projet pointent sur `${KIPRJMOD}/lib/...`.
- Aucun chemin 3D absolu (`C:/Users/...`) : `${KIPRJMOD}/lib/3d_models/<fichier>.step`.
- Composants SamacSys / Component Search Engine (`LIB_<pièce>.zip`) : extraire dans le
  scratchpad, `kicad-cli sym upgrade` / `kicad-cli fp upgrade <in.pretty> -o <out.pretty>` (le
  dossier de sortie ne doit pas exister), pointer le Footprint du symbole sur
  `<PROJET>:<empreinte>` et le modèle sur `${KIPRJMOD}/lib/3d_models/...`, ajouter le symbole à la
  bibliothèque unique.
- Une empreinte modifiée sur la carte est ré-enregistrée dans `lib/` (sinon DRC
  `lib_footprint_mismatch`).
- Champs BOM sur chaque composant monté : `Manufacturer_Name`, `Manufacturer_Part_Number`.
  KiBot lit la virgule comme séparateur de milliers : « 36,5k » et « 365k » se mélangent ; écrire
  les valeurs avec un point.

## Feuilles du schéma

- **Nommées par fonction** : `<Circuit principal> - <Fonction>`, par exemple
  `AD7606C-18 - ADC`, `INA241 - Phase Sensing`, `Power Supply - Analog Rails`, `Connectors`,
  `Holes - Fiducials`. Titres courts : ils doivent tenir dans l'index de la page de garde.
- **Ordre** : 1 page de garde, 2 Block Diagram, 3 Project Architecture, puis les feuilles
  fonctionnelles, puis Power - Sequencing et Revision History. Numéros de page contigus.
- Toutes les feuilles en **A3** ; style dans [schema-style.md](schema-style.md).
- Les pages du template (Block Diagram, Power - Sequencing, Revision History, page de garde)
  décrivent **le** design, avec des valeurs tirées du schéma et des simulations, jamais l'exemple KDT.
- Renommer un projet : renommer aussi `(project "<nom>"` dans chaque instance de chaque
  `.kicad_sch`, sinon les références (R1, C2…) sont perdues.

## Connectivité

- Entre feuilles : labels **globaux** (ou hiérarchiques). Un label local sur deux feuilles ne
  relie rien (OPEN_WEIGHT : les connecteurs de pesée n'étaient pas reliés à l'ADC dans le schéma).
- Noms de nets par fonction et préfixe : `SHUNT_*`, `INA_*`, `ADC_*`. Rails : `+3.3V`, `+6V`,
  `+5VA`, `+2.5VA`, `GND`, masse séparée `GND1`.
- `PWR_FLAG` sur chaque rail produit sur la carte, pour un ERC propre.
- Vérifier dans la netlist qu'un net inter-feuilles contient bien les broches des deux feuilles.

## CI et variantes

| Variante | Quand |
|---|---|
| `DRAFT` | Schéma, netlist, BOM, README : tant que le PCB n'a pas de contour (départ de `new_project.py`) |
| `PRELIMINARY` | Schéma + PCB sans blocage ERC/DRC : dès que le PCB a un contour |
| `CHECKED` | Dès que ERC et DRC sont à 0 : changer `kibot_variant` dans `ci.yaml` |
| `RELEASED` | Automatique sur un tag `X.Y.Z` (sans « v ») poussé sur `main` |

- La CI tourne à chaque push sur `dev` et `main` et ajoute un commit « Update Outputs » :
  `git pull` avant de retoucher le projet. Ne jamais modifier les sorties générées à la main.
- Le push qui crée le dépôt, et celui d'une branche identique à `main`, ne lancent pas la CI
  (filtre `paths-ignore`) : lancer le premier passage avec `gh workflow run CI --ref dev`.
- Si l'étape `notes` plante avec « Wrong number of attributes for polyline » : retirer les
  `(fill …)` des polylignes de niveau feuille (vu en septembre 2026 ; KiBot v2_dk10 de novembre
  2026 lit les `(fill (type none))` écrits par KiCad 10 sans problème).
- Erreur KiBot : lire `kibot_run.log` (artefact de la CI) et simplifier l'élément en cause.

## README (gabarit `readme.txt`)

Sections dans cet ordre : en-tête centré (logo, titre `${PROJECT_NAME} – ${BOARD_NAME}`, phrase,
lien OPEN THRUST LAB, badges CI / licence / KiCad 10 / statut, rendus 3D en biais et animation dans
les vraies couleurs de la carte),
OVERVIEW, STATUS (tableau zone / état, comptes ERC/DRC), SPECIFICATIONS (électriques, budget de
puissance, physiques), SCHEMATIC ARCHITECTURE (tableau feuille / description), DESIGN REVIEW
(points trouvés, marqués **Fixed** une fois corrigés), SIMULATION, STARTUP SEQUENCE, HOW TO USE,
REPOSITORY CONTENT, DIRECTORY STRUCTURE, DEVELOPMENT WORKFLOW, CHANGELOG, LICENSE.

- Écrit en anglais, phrases courtes ; chaque valeur vérifiée dans la netlist
  (`<PROJET>.xml` : composants avec valeur et feuille, nets avec leurs broches ; sous Windows
  lancer Python avec `PYTHONIOENCODING=utf-8` à cause de « Ω » et « µ »).
- Ce qui est supposé (point de fonctionnement non fourni par l'utilisateur, modèle approché)
  est écrit comme tel.
- `CHANGELOG.md` au format Keep a Changelog ; `[Unreleased]` s'imprime sur la page Revision History.

## Simulation (quand elle est demandée)

Dossier `Simulation/LTspice/` : un `.asc` par question (démarrage, ondulation, PSRR, filtres),
valeurs de la netlist avec les mêmes repères, modèles du fabricant sinon modèle comportemental
documenté d'après la fiche technique, schémas **câblés** (pas une étiquette sur chaque broche),
`run_simulations.py` qui relance tout et trace les figures dans `Images/Simulation/`, section
SIMULATION du README avec les limites. Scripts réutilisables : OPEN_WEIGHT
`Simulation/LTspice/{generate_asc.py, run_simulations.py, ltraw.py}`.
