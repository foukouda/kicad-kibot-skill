# Style du PCB

Trois cartes finies servent de référence, toutes en **rouge et blanc** :

| Carte | Ce qu'elle montre |
|---|---|
| OPEN_PHASE | Carte de puissance : cartouches de connecteur, étiquettes J4, pilules et médaillons de TP, tableau de versions, noms de voie |
| OPEN_WEIGHT | Encadré de câblage (repère → couleur du fil), étiquettes des broches d'un connecteur rond |
| OPEN_TEMP | Carte de capteurs : cartouche du nom, tableau de valeurs, bande à une case par connecteur, encadré d'information, pilules de bloc |

Images légendées : README du dépôt du skill (`docs/images/anat-pcb-*.jpg`, `anat-pcb2-*.jpg`, `zoom-*.jpg`).
Toute écriture dans le `.kicad_pcb` suit [modifications-sures.md](modifications-sures.md) :
avant/après, « valide », preuve.

**Principe** : pas de texte nu. Chaque inscription a une forme dessinée (bandeau, pastille,
cartouche) avec le texte **en réserve** (knockout) dedans. Un nouvel élément **copie une forme
existante** du tableau ci-dessus, il n'en invente pas une. Proposer en rendu 3D recadré avant
d'écrire ; les premières versions « texte simple », étiquettes flottantes ou tableau à angles vifs
ont été refusées (« fait moi des trucs plus propres », « j'aimerais un truc plus stylisé »).

## Couleurs de la carte : rouge et blanc

| Élément | Valeur | Où |
|---|---|---|
| Vernis, deux faces | **`#A0141CF0`** | stackup du `.kicad_pcb`, `F.Mask` et `B.Mask` |
| Sérigraphie, deux faces | **`White`** | stackup, `F.SilkS` et `B.SilkS` |
| Noms imprimés dans les notes de fabrication | `red` / `white` | `kibot_yaml/kibot_globals.yaml` (`solder_mask_color_*`, `silk_screen_color_*`) |
| Notes de fabrication | `COLOR RED`, `WHITE NON-CONDUCTIVE EPOXY INK` | `FABRICATION_NOTES` (`.kicad_pro`), réécrit par la CI dès `PRELIMINARY` |
| Cuivre à nu | ENIG (doré) | cadre GND, pastilles, trous de fixation |

- C'est la couleur par défaut : le squelette de `new_project.py` l'a déjà. Une autre couleur
  seulement si l'utilisateur la demande ; changer alors les quatre endroits ensemble.
- Ne pas prendre le préréglage KiCad « Red » : translucide, il rend **orange** sur le cuivre
  (environ 227 61 47). Même piège que le préréglage « White », qui rendait rose.
- Les Gerbers ne portent pas la couleur : choisir **Red** dans le formulaire de commande JLCPCB
  (sérigraphie blanche).
- Recolorer une carte existante : les quatre lignes `(color …)` du stackup et rien d'autre dans le
  `.kicad_pcb`, les quatre lignes de `kibot_globals.yaml`, `FABRICATION_NOTES`, une ligne de
  `CHANGELOG.md`. Preuve : diff du PCB = quatre lignes, ERC/DRC identiques.
- **Rendus et animation : le vrai rouge.** L'ancienne règle du rendu bleu est abandonnée (une
  animation bleue a été refusée sur OPEN_TEMP : « pcb rouge pour l'animation »).

## Couleurs des nets

`.kicad_pro` → `net_settings.net_colors` : elles servent à lire le routage à l'écran, pas à la
fabrication. Pour les voir sur tout le cuivre : `.kicad_prl` → `board.net_color_mode: 2`
(0 = non, 1 = chevelu seulement). Fermer KiCad avant d'écrire ces deux fichiers, il les réécrit.

| Net (rôle) | RGB | | Net (rôle) | RGB |
|---|---|---|---|---|
| `+3.3V` | 255 220 0 (jaune) | | entrée hôte avant filtre | 190 150 255 (lilas) |
| `+6V` (rail intermédiaire) | 255 140 0 (orange) | | après ferrite ou filtre | 170 240 70 (anis) |
| `+5VA` | 230 50 50 (rouge) | | excitation de capteur | 235 70 200 (magenta) |
| `+3.0VA` | 0 190 160 (turquoise) | | `GND1` / masse isolée | 150 80 230 (violet) |
| `+2.5VA` | 40 200 90 (vert) | | **`GND`** | **pas de couleur** |

- **`GND` garde la couleur de sa couche** (choix de l'utilisateur, OPEN_TEMP) : en bleu partout,
  toutes les couches se ressemblent et on ne sait plus laquelle on regarde. OPEN_PHASE et
  OPEN_WEIGHT ont encore l'ancien bleu `60 120 230` : ne pas le recopier.
- **Une teinte franchement différente par rail**, aussi pour des rails en série
  (entrée → ferrite → protection → LDO) : les nuances d'une même couleur ont été refusées.
- Choisir des teintes qui tranchent sur les couleurs de couche (F.Cu rouge, In1 vert, In2 orange,
  B.Cu bleu). Les signaux restent sans couleur, même avec un petit plan.
- Exception : les deux côtés d'une même ligne de puissance (avant / après le shunt) vont par paire,
  entrée claire / sortie foncée : `255 110 200` / `180 40 130`, `0 220 230` / `0 135 150`,
  `180 240 80` / `105 155 35`, `255 190 140` / `195 115 65`.
- Un net d'une sous-feuille prend son nom complet (`/Project Architecture/Connectors/<NET>`).

## Polices et texte en réserve

| Usage | Police | Taille JLCPCB | Taille PCBWay |
|---|---|---|---|
| Nom de la carte | **Airborne**, en réserve | 1.6 mm | 1.6 mm |
| Titres de cartouche, en-têtes et repères de tableau, étiquettes de rail | **Airborne** | 1.0 mm | 0.8 mm |
| Noms de broches, de TP, de bloc, de connecteur ; valeurs d'un tableau | **Arial Black** | 1.0 mm | 1.0 mm (0.8 en en-tête) |
| Texte avec minuscules ou unités (`mV/A`, `kΩ`, `nF`) | **Arial Black** : Airborne n'a pas de minuscules, « mV » se lirait « MV » | 1.0 mm | 0.8 mm |

- **La taille minimale vient du `.kicad_dru` de la carte** : `jlcpcb-4l` demande 1.0 mm,
  `pcbway-6l-2oz` accepte 0.8 mm. Le 0.8 mm d'OPEN_PHASE échoue sur une carte JLCPCB. Trait
  0.15 mm et 0.15 mm entre pastille et sérigraphie dans les deux cas.
- Sérigraphie hors des pastilles, du cadre doré (cuivre à nu) et du bord de carte.
- Tout texte en police de contour porte un `render_cache`. Créer les éléments dans une carte
  scratch, l'enregistrer avec le Python de KiCad (`SaveBoard`), puis recoller seulement ces blocs
  (par uuid) dans le texte d'origine.
- Le vrai bloc d'un texte en réserve est `TransformTextToPolySet(...).BBox()`, plus petit que
  `GetBoundingBox()` : les fonds posés autour doivent utiliser le premier, sinon un liseré sombre apparaît.
- Bandeau évidé = rectangle − anneau − bloc de texte, fracturé, pour que les lettres restent ouvertes.
  Un `gr_poly` ne garde qu'un contour : l'intérieur d'une lettre ajourée est un polygone à part.
- Avertissements DRC normaux avec ce style : `silk_overlap` (un bandeau contre son propre texte en
  réserve) et `text_thickness` (pointes des glyphes). Les compter avant/après, ne pas grossir le
  texte pour les faire partir.

> **La CI n'a ni Airborne ni Arial Black.** Même avec le `render_cache`, elle redessine ces textes
> avec une police de remplacement, dans les rendus 3D **et dans les Gerbers** (vu le 2026-12-17 sur
> une carte finie : un titre de cartouche rogné des deux côtés). **Pour commander, tracer les
> Gerbers en local**, sur une machine qui a les deux polices (`kicad-cli pcb export gerbers`), et
> regarder la sérigraphie avant l'envoi. Faire aussi en local les images 3D du README.

## Éléments

Cotes relevées sur les cartes. Blanc = sérigraphie pleine, rouge = vernis visible.

**Cartouche du nom de la carte** (dessus ; OPEN_TEMP, groupe « Nom carte », 13.9 × 7.85 mm) : bloc
blanc à coins arrondis, nom en Airborne 1.6 en réserve, puis une fenêtre rouge arrondie avec une ou
deux lignes en Arial Black 1 (circuit principal, nombre de voies), interligne 1.9 mm.
**La dernière ligne est la version de la carte** (`V2.0`, demandé sur OPEN_WEIGHT, interligne 1.65 mm).
`serigraphie.py cartouche` dessine ce bloc sur une copie, en polygones : plus besoin de la police ensuite.

**Encadré d'information** (dessous ; OPEN_TEMP « SONDES NTC », 11.9 × 7.1 mm) : la même forme, titre
en Arial Black 1 en réserve, deux lignes dans la fenêtre. Pour ce qu'il faut savoir au moment de
brancher : type de sonde, plage, tension admise.

**Encadré de câblage** (dessous ; OPEN_WEIGHT « LOAD CELL », 10.7 × 13.1 mm) : la même forme, une
ligne par fil au pas de 2.5 mm : pilule identique à celle de la broche, puis la couleur du fil en
Arial Black plein. Les couleurs écrites à côté des broches ont été refusées (pas la place,
orientations mélangées).

**Tableau de valeurs** (dessus ; OPEN_TEMP, 16.7 × 9.25 mm) : contour arrondi de 0.15 mm, bandeau
d'en-tête de 2.2 mm (`REPÈRE | VALEUR`, Airborne 1 en réserve), lignes de 1.8 mm séparées par un
trait de 0.15 mm, repères en Airborne 1, valeurs en Arial Black 1 (`R1-R8 | 1 kΩ 0,05 %`).
Seulement les composants qui fixent la mesure.

**Tableau de versions** (dessus ; OPEN_PHASE `INA241 | MOTEUR | mV/A | I PIC`, 17.8 × 7.4 mm) : la
même construction, une ligne de 1.5 mm par version, case à cocher de 0.75 × 0.9 mm, la version
montée cochée (deux segments de 0.15 mm). Seulement les colonnes qui changent d'une version à
l'autre (« trop gros », « 2 fois le même Imax c'est normal ? »).

**Bande à une case par connecteur** (dessous ; OPEN_TEMP `NTC 1` … `NTC 8`) : pour une rangée de
connecteurs identiques, une seule bande de 2.1 mm le long du cadre, une case par connecteur, fente
de 0.4 mm sur la limite des courtyards, bouts extérieurs arrondis, nom en Arial Black 1 en réserve.
Elle montre l'étendue de chaque connecteur ; les pilules séparées ont été refusées (« pas ouf »).

**Pilule de bloc** (dessus ; OPEN_TEMP `FILTRE`, `PONT`) : pilule pleine de 2.1 mm de haut, bouts
ronds, Arial Black 1 en réserve, au-dessus de chaque groupe de composants qui a ce rôle.

**Cartouche de connecteur de puissance** (dessous ; OPEN_PHASE, MR60 / XT60) : cadre à coins
arrondis, bandeau plein le long du bord de carte avec le titre Airborne en réserve (`MOTOR IN`,
`BATTERIE OUT`), et une pastille ronde alignée sur chaque broche (`U` / `V` / `W`, `−` / `+`).

**Étiquettes de broches d'un connecteur** (dessous) : un anneau autour de chaque pastille, **carré
sur la broche 1**, et le nom en Arial Black 1 en réserve dans une case pleine de 2.1 mm, en miroir.

- Deux rangées, place des deux côtés (OPEN_TEMP J9) : une case par broche, texte à 90°, de part et
  d'autre du connecteur ; anneaux de rayon 1.2 mm reliés par deux traits de 0.1 mm.
- Deux rangées, un côté au bord (OPEN_PHASE J4) : deux noms par ligne côté intérieur, dans l'ordre
  des pastilles.
- Une rangée (OPEN_WEIGHT J1) : une case au-dessus de chaque broche, contour en chaîne.
- Connecteur rond (OPEN_WEIGHT M12) : une pilule de TP par broche (`E+` / `E−` / `S+` / `S−`, avec
  le vrai signe moins U+2212) et une pilule `CELL 1` dessous.

**Points de test** (dessous) : une pilule pleine de 2.1 mm de haut qui enveloppe la pastille (trou
de rayon 0.92 mm), nom du net en Arial Black 1 en réserve. Aligner les TP d'une même famille en
colonne, au pas de 2.54 mm. Si la place manque à côté, un « médaillon » (anneau + col + pilule)
dessus ou dessous. Deux signaux liés côte à côte (BUSY / CONVST). Contrôles de collision sur les
**contours exacts** (pastilles et sérigraphie via `TransformShapeToPolygon`, courtyard
`fp.GetCourtyard(B_CrtYd)`, bandes de vernis, vias) : les boîtes englobantes bloquent la moitié des
places.

**Étiquettes de rail à côté des LED** (dessus) : `+3.3V`, `+5VA`, `CS`… en Airborne en réserve,
alignées sur les LED ; tournées à 90° quand les LED sont côte à côte (OPEN_TEMP).

**Valeurs clés et noms de voie** : petits textes en réserve près des composants de mesure
(`40.2kΩ` / `10kΩ` sous les diviseurs, `Phase U` au-dessus de chaque voie, `INA241A4` sur la bande
de la colonne) pour lire la carte sans le schéma.

**Cadre doré** : cuivre GND à nu tout autour de la carte (ou autour de la zone sensible sur
OPEN_PHASE), avec ses vias, relié aux quatre trous M3. Aucune sérigraphie dessus.

**Logos** (dessous) : le logo maison (empreinte `LOGO`, INGÉNIERIE FRANCE, 12 à 13 mm) et le logo
open hardware `OSHW-Logo_7.5x8mm_SilkScreen`, copié dans la bibliothèque du projet avec `board_only`
(sinon la parité DRC signale `extra_footprint`). Côte à côte, ~1 mm d'écart, quand la place existe ;
sinon séparés (OPEN_TEMP).

**Ce qu'une étiquette affirme se vérifie dans la netlist, pas d'après l'ancienne sérigraphie** : sur OPEN_WEIGHT,
`CELL 1` et `CELL 2` étaient inversés depuis le début. Pareil pour un repère de sens : point d'une bobine = début
de l'enroulement (à relier au nœud qui commute), cathode, broche 1. Lire la fiche technique du fabricant.

Ranger chaque élément dans un **groupe KiCad nommé** (« Nom carte », « Tableau valeurs »,
« Tableau versions », « Etiquettes TP »…) : il se déplace d'un bloc et se retrouve par son nom.
Place libre trouvée par rasterisation des obstacles (ne pas recouvrir de composant) ; contrôle final : `serigraphie.py controle`.

## Plans de cuivre

- Contours orthogonaux sur une grille de 0.05 mm, congés de 0.5 mm, chanfreins à 45° près des
  trous de fixation, plans voisins qui partagent leurs bords sans se chevaucher ; laisser le
  remplissage faire les dégagements plutôt que des encoches à la main.
- **Pas un grand rectangle par rail** : des couloirs qui suivent le circuit, le GND remplit le reste,
  et de petits plans F.Cu autour des régulateurs (congé 0.25 mm). Demandé sur OPEN_TEMP, d'après OPEN_PHASE.
- Bande GND entre deux potentiels différents (entrée / référence d'une mesure), comme sur OPEN_PHASE.
- Une zone ne contient qu'un contour (un second `(polygon)` est lu comme un trou) : découper en
  plusieurs zones. Garder les zones à un seul net clair, éviter les `copper_sliver`.
- Pas de vias de couture sur les plans de puissance quand les connecteurs sont traversants
  (chaque couche est déjà reliée aux deux bouts). Pas de via stitching GND sans demande précise.
- Aucun via dans une pastille CMS.

## Règles de conception reprises sur chaque carte

- Courtyards au niveau IPC-7351 C (0.1 mm) dans la bibliothèque et sur la carte.
- Pastilles des trous de fixation et des connecteurs à au moins 0.3 mm du bord.
- Vias thermiques sous les boîtiers à pastille exposée numérotés comme la pastille, bouchés côté
  opposé si l'assemblage le demande.
- Empreinte 0402 de KiCad : ses deux traits de sérigraphie sont à 0.10 mm des pastilles, la règle
  demande 0.15 mm. Les retirer dans l'empreinte du projet.
- Empreinte modifiée sur la carte → ré-enregistrée dans `lib/` (pas de `lib_footprint_mismatch`).
