# Style du schéma

Référence : les 10 feuilles d'OPEN_PHASE (`Schematic/OPEN_PHASE-schematic.pdf` dans le dépôt),
reprises sur OPEN_WEIGHT et OPEN_TEMP. Aperçus dans `docs/images/` du dépôt du skill.
`sch_style.py audit` vérifie l'essentiel ; `sch_style.py palette` imprime les couleurs.

## Grammaire commune

| Élément | Style exact |
|---|---|
| Format | **A3 pour toutes les feuilles** (420 × 297 mm) |
| Titre de page | text_box `[${#}] ${TITLE}`, Times New Roman 8 gras, rouge `162 22 34`, sans fond, centré en haut (à `y 20.32`, largeur 96.52 ou 130.81 selon la longueur) |
| Cartouche | `Templates/KDT_Template_GIT.kicad_wks` avec le logo INGÉNIERIE FRANCE ; jamais de logo posé sur la feuille. Les références (fiches techniques, notes d'application, section du README) vont dans *Comments* du cartouche ou en texte Arial 1.27 au-dessus |
| Bandeau | text_box haut de **6.35 mm**, fond plein, texte **Arial 1.8 gras blanc** (épaisseur 0.36), justifié à gauche, marges 1.6, sans contour. Texte en **MAJUSCULES** |
| Corps de panneau | text_box collé sous son bandeau, même largeur, **Arial 1.27 noir**, `justify left top`, marges 1.3525, fond clair de la même famille, sans contour |
| Écart entre panneaux | 1.27 mm |
| Police | Arial pour tout le contenu, Times New Roman réservé aux titres du template KDT |
| Séparateur dans un titre | `   ·   ` (trois espaces, point médian, trois espaces) |

### Palette (RGB)

| Rôle | Bandeau | Corps |
|---|---|---|
| Bloc fonctionnel, titre de section, onglet de voie | `162 22 34` | — |
| DESCRIPTION | `0 105 120` | `230 243 245` |
| DESIGN NOTE · SUJET | `205 100 0` | `253 241 226` |
| LAYOUT NOTE | `0 82 165` | `228 238 250` |
| CALCULS & BUDGET | `46 125 50` | `232 245 233` |
| TEST POINTS | `106 27 154` | `243 232 246`, texte `110 90 120` |
| SÉQUENCE CÔTÉ HÔTE (Power - Sequencing) | `55 71 79` | `236 239 241` |
| LEGEND, DOCUMENT INDEX | `70 70 70` | — |
| Ligne d'en-tête d'un tableau, numéros de broches | — | `235 235 235` |

Le rouge du schéma (`162 22 34`) et celui du vernis (`#A0141CF0`, soit 160 20 28) sont la même
couleur d'identité : c'est le seul rouge des titres. Le rouge vif `255 0 0` est réservé aux alertes.

Autres : cadre de la zone fonctionnelle `200 200 200` trait 1 ; légende grise sous un canal
`105 105 105` (Arial 1.27) ; encadré d'alerte = contour rouge `255 0 0` trait 0.8 sur fond blanc,
posé à côté du composant concerné (OPEN_PHASE : « C14 / C15 : Don't panic… »).

## Feuille fonctionnelle (gabarit)

```
 y 20   [n] Titre (Times 8 rouge)
 y 39.37 ┌─ BANDEAU DE BLOC (rouge) ─────────────┐  DESCRIPTION
         │                                       │  DESIGN NOTE · SUJET (une par sujet)
         │   zone des circuits                    │  LAYOUT NOTE
         │   x 45.72 → 266.7, y 39.37 → 240.03    │  CALCULS & BUDGET
         │   cadre gris 200, trait 1              │  colonne x 270.51, largeur 102.87
         └───────────────────────────────────────┘
 y 243   TEST POINTS (x 45.72, largeur 172.72,      cartouche
         corps 35.65 mm, symboles TP dedans)
```

- Un **bandeau rouge par bloc** au-dessus de son circuit : `FONCTION   ·   REF PIÈCE, caractéristique`
  (ex. `BOOST  3.3 V → 6 V   ·   IC5 LT8362, 2 MHz`, `+5VA PRÉCISION   ·   IC7 LTC6655-5 + IC8 LT3045-1`).
  Pleine largeur 220.98 mm, ou deux demi-blocs de 110.49 mm côte à côte.
- **Voies répétées** (U, V, W, batterie…) : un onglet vertical rouge de 5.07 mm de large sur toute la
  hauteur de la voie, nom en Arial 2 gras blanc tourné à 90° (`PHASE U`), et deux légendes grises
  `Voie 1 · shunt R1 · IC2` / `ADC V8 courant · V7 tension` en bas à gauche de la voie
  (`sch_style.py tab`). Toutes les voies alignées sur la même grille.
- **Colonne de notes**, dans cet ordre : DESCRIPTION, une ou plusieurs `DESIGN NOTE · SUJET`,
  LAYOUT NOTE, CALCULS & BUDGET. Hauteur du corps ajustée au texte (pas de grand vide, pas de
  débordement : vérifier sur le PDF).
- **TEST POINTS** en bas à gauche : une phrase sur le type de pastille (CMS Ø1,5 mm
  `TestPoint_Pad_D1.5mm`, face, hors BOM) puis les symboles TP posés dans le panneau, chacun sur
  son net. Un TP par rail et par signal utile à la mise en route.
- `sch_style.py scaffold FEUILLE -o SORTIE --topic "BOOST" --block "BOOST · IC5 LT8362"` pose tout
  ce gabarit avec des textes « À remplir ».

## Ce qu'on écrit dans les panneaux

Les notes doivent permettre de comprendre *pourquoi* le circuit est ainsi (demande de
l'utilisateur : « complet, qui me permet de comprendre pourquoi j'ai fait ce truc-là »).

**Une seule langue par carte.** Français par défaut (OPEN_WEIGHT, OPEN_TEMP). OPEN_PHASE est en
anglais simplifié ASD-STE100 depuis le 2026-12-11 : une note ajoutée sur une carte en anglais
s'écrit de la même façon (skill `simplified-technical-english`). `sch_style.py audit` signale un
mélange. Passer une carte d'une langue à l'autre est un changement à part, montré avant/après : la
longueur change, il faut réajuster la hauteur des panneaux. Noms des bandeaux :

| Français | Anglais |
|---|---|
| `DESCRIPTION`, `DESIGN NOTE · SUJET`, `LAYOUT NOTE`, `TEST POINTS` | les mêmes, sujet en anglais |
| `CALCULS & BUDGET` | `CALCULATIONS & BUDGET` |
| `SCHÉMA BLOC   ·   …` | `BLOCK DIAGRAM   ·   …` |
| `SPÉCIFICATIONS CIBLES` | `TARGET SPECIFICATIONS` |
| `SÉQUENCE DES RAILS` | `RAIL SEQUENCE` |
| `CHRONOLOGIE DU DÉMARRAGE (ÉCHELLE LOG)` | `START-UP TIMELINE (LOG SCALE)` |
| `SÉQUENCE CÔTÉ HÔTE (RECOMMANDÉE)` | `HOST SEQUENCE (RECOMMENDED)` |

La page Project Architecture et les cartes de la page de garde sont en anglais dans les deux cas.

- **DESCRIPTION** : ce que fait la feuille, la chaîne complète (`+3.3V (hôte) → IC5 LT8362 boost →
  +6V → LTC6655 + LT3045-1 → +5VA / +2.5VA`), les sorties et où elles vont, les simulations liées.
- **DESIGN NOTE · SUJET** : une puce `•` par décision, avec la raison et la source.
  `• RSET ≈ VREF / 100 µA (R14 49.9 kΩ, R12 24.9 kΩ) : … Sans RSET : +100 mV d'erreur.`
  Broches tirées haut/bas, choix de pièce, valeurs, ce qui a été écarté et pourquoi.
- **LAYOUT NOTE** : boucles à garder courtes (`SW → D2 → C30 → GND`), Kelvin, plans, découplage
  au plus près, zones à garder libres.
- **CALCULS & BUDGET** : un titre de bloc, puis des lignes indentées de trois espaces
  `VOUT = 1.6 V × (1 + R5/R6) = 1.6 × (1 + 1 MΩ / 365 kΩ) = 5.98 V` ; formule, valeurs du schéma
  avec repères, résultat avec unité ; budget courant par rail, pertes, marges ; citer la
  simulation (« sim 03 ») ou la fiche technique.
- Typographie : vrais symboles `×  →  ≈  ±  µ  Ω  °C  ≥`, espace entre nombre et unité, point décimal.
  Chiffres tirés de la netlist et des simulations, jamais inventés.

## Pages de documentation

**Page de garde** (feuille racine, template KDT) : index des pages, bandeaux rouges `TOP VIEW` /
`BOTTOM VIEW` (69.85 mm) au-dessus des rendus 3D KiBot, bandeau teal `NOTES` (180.34 mm) avec une
ligne de résumé, bandeau orange `DESIGN CONSIDERATIONS` (170.18 mm) au-dessus d'une rangée de
cartes 30.48 × 20.32 mm en Arial 2 :
`DESIGN NOTE:` sur `253 241 226` texte noir ; point critique sur `250 232 232` texte rouge gras
`255 0 0` ; `LAYOUT NOTE:` sur `228 238 250` texte bleu gras `0 0 255`. Ces cartes sont en anglais.

**Block Diagram** : bandeau rouge pleine largeur `SCHÉMA BLOC · …` (373.38 mm à x 27.94), blocs
text_box sans contour, texte Arial 2 centré sur trois lignes `Référence | rôle | valeur clé`
(`IC5  LT8362 | boost, 2 MHz | +3.3V -> +6V`). Familles de couleur : chemin de puissance moteur
`175 67 103`, ligne batterie `122 82 170`, voies analogiques `74 153 204` (texte blanc),
alimentations `255 224 128` (texte noir), ADC/MCU `26 150 30` (Arial 2.2 gras), éléments externes
sans fond, contour tireté gris `110 110 110` trait 0.3. Bandeau teal `SPÉCIFICATIONS CIBLES` avec
les valeurs visées (courant de phase continu et crête…).

**Project Architecture** : une colonne par catégorie, bandeau 66.04 mm au-dessus de chaque
feuille hiérarchique : connecteurs `74 155 203`, front-end analogique `21 128 61`, acquisition
`111 84 181`, alimentation `176 64 102`, mécanique / interface hôte externe `120 120 120`
(bloc tireté). Dans chaque bloc : résumé de 4 à 6 lignes et `Page N` en bas à droite
(Arial 2.54 gras, brun `100 70 50`, gris `120 120 120` pour l'hôte). Liaisons en trait 0.8 :
conducteurs de puissance orange épais, rails magenta avec le nom du rail, signaux analogiques
verts, interface numérique bleue tiretée, alimentation venant de l'hôte magenta tiretée. En bas,
`LEGEND` et `DOCUMENT INDEX` (`70 70 70`). Phrase d'aide en gris italique sous le titre
(« Sheet hierarchy and signal flow. Click a block or its page number to open the sheet. »).

**Power - Sequencing** : courbes tirées des simulations LTspice (cadres gris `120 120 120`
trait 0.25), un bandeau rouge par courbe `QUOI · SIMULATION NN`, `SÉQUENCE DES RAILS` (tableau
source / niveau / temps), `CHRONOLOGIE DU DÉMARRAGE (ÉCHELLE LOG)`, panneau
`SÉQUENCE CÔTÉ HÔTE (RECOMMANDÉE)` (étapes numérotées), DESCRIPTION, DESIGN NOTE, CALCULS & BUDGET.

**Revision History** : bandeau rouge `${RELEASE_TITLE_UNRELEASED}` (Arial 1.905 gras blanc,
78.74 mm) et corps `${RELEASE_BODY_UNRELEASED}` (Arial 1.905) ; une colonne de plus par version
taguée (voir `kibot_pre_set_text_variables.yaml`).

## Lisibilité des symboles

- Valeurs des résistances **dans le corps** quand c'est demandé, lisibles et alignées sur le corps.
  Mesurer la largeur du texte avec KiCad : `pcbnew.PCB_TEXT` +
  `TransformTextToPolySet(...).BBox()` (à 1.27 mm, « 40.2kΩ » fait 6.4 mm).
- Dans un `.kicad_sch`, l'angle d'un champ est relatif à la rotation du symbole (valeur à 90° sur
  un symbole à 90° = horizontale) ; sur un symbole à 180°, `(justify left)` s'affiche justifié à droite.
- Chercher les textes qui chevauchent un corps : mots du PDF (`sch_preview.py --words`) croisés
  avec les rectangles des corps.
- Déplacer des circuits pour aérer une page est permis (« ne touche pas aux schémas mais tu peux
  les bouger ») : la netlist doit rester identique (comparer avant/après).

## Écrire une feuille par script (KiCad 10)

- Label global `(at x y 270)` : pend vers le bas et demande `(justify right)` (0 → left,
  90 → left, 180 → right). Symbole d'alimentation à 180° = pointe vers le bas ; GND à 90° = vers la droite.
- Un T se dessine en segments coupés + `(junction)`.
- Le cache `lib_symbols` d'une feuille = le bloc du `.kicad_sym` indenté d'une tabulation de plus,
  renommé `LIB:nom` (les sous-symboles gardent le nom nu).
- Après écriture : netlist `kicadxml` et ERC JSON comparés avant/après, puis rendu PDF.
