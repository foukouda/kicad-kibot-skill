# Style du PCB

Référence : la face inférieure d'OPEN_PHASE (`docs/images/anat-pcb-dessous.jpg` du dépôt du skill, légendé dans son README),
reprise sur OPEN_WEIGHT le 2026-10-24 (pastilles de TP, cellules de brochage J1, étiquettes
E+/E-/S+/S- sur les M12, titres CELL 1 / CELL 2, encadré de câblage). Toute écriture dans le
`.kicad_pcb` suit [modifications-sures.md](modifications-sures.md) : avant/après, « valide », preuve.

**Principe** : pas de texte nu. Chaque inscription a une forme dessinée (bandeau, pastille,
cartouche) avec le texte **en réserve** (knockout) dedans. Proposer en rendu 3D recadré avant
d'écrire ; la première version « texte simple » a été refusée (« fait moi des trucs plus propres »,
« j'aimerais un truc plus stylisé »).

## Couleurs

**Carte fabriquée** (choix par projet, à confirmer avec l'utilisateur). OPEN_PHASE : vernis blanc
personnalisé `#F4F4F0F5` dans le stackup + sérigraphie noire. Ne jamais prendre le préréglage
KiCad « White » : il est translucide et rend rose sur le cuivre. Comme la couleur est
personnalisée, `kibot_globals.yaml` nomme les couleurs (`white`, `black`) pour les notes de fabrication.

**Rendus et animations** : bleu `#0B3A8CE6` + sérigraphie blanche, appliqué sur une **copie**
seulement (le stackup du projet ne change pas). Choisir le fond d'après le vernis.

**Couleurs des nets** (`.kicad_pro` → `net_settings.net_colors`), les mêmes sur tous les projets :

| Net | RGB | | Net | RGB |
|---|---|---|---|---|
| `+3.3V` | 255 220 0 (jaune) | | `GND` | 60 120 230 (bleu) |
| `+6V` | 255 140 0 (orange) | | `GND1` / masse isolée | 150 80 230 (violet) |
| `+5VA` | 230 50 50 (rouge) | | `+2.5VA` | 40 200 90 (vert) |

Lignes de puissance par paires, même teinte, entrée claire / sortie foncée :
U `255 110 200` / `180 40 130`, V `0 220 230` / `0 135 150`, W `180 240 80` / `105 155 35`,
batterie `255 190 140` / `195 115 65`. Un nouveau rail prend une teinte libre et la garde.

## Polices et texte en réserve

| Usage | Police |
|---|---|
| Titres de cartouche, étiquettes de rail, tableau | **Airborne** 0.8 mm, en réserve |
| Noms de broches, noms de TP | **Arial Black** 1 mm, en réserve |
| Texte avec minuscules (Airborne n'en a pas : « mV » se lirait « MV ») | Arial Black |

- Tout texte en police de contour doit porter un `render_cache` : la CI n'a pas Airborne. Créer les
  éléments dans une carte scratch, l'enregistrer avec le Python de KiCad (`SaveBoard`), puis
  recoller seulement ces blocs (par uuid) dans le texte d'origine.
- Le vrai bloc d'un texte en réserve est `TransformTextToPolySet(...).BBox()`, plus petit que
  `GetBoundingBox()` : les fonds posés autour doivent utiliser le premier, sinon un liseré sombre apparaît.
- Bandeau évidé = rectangle − anneau − bloc de texte, fracturé, pour que les lettres restent ouvertes.
- Minimums (règles `.kicad_dru`) : hauteur 0.8 mm, trait 0.15 mm, 0.15 mm entre pastille et sérigraphie.
  Sérigraphie hors des pastilles, des bandes dorées (cuivre à nu) et du bord de carte.

## Éléments

**Cartouche de connecteur de puissance** (MR60, XT60, M12…) : cadre à coins arrondis, bandeau
plein le long du bord de carte avec le titre Airborne en réserve (`MOTOR IN`, `BATTERIE OUT`), et
une pastille ronde alignée sur chaque broche (`U` / `V` / `W`, `−` / `+`, `E+` / `S−`).

**Étiquettes de broches d'un connecteur** (style J4 d'OPEN_PHASE) : pour chaque broche, un anneau
autour de la pastille (anneau de 1.05 mm, **carré sur la broche 1**), un bandeau plein et le nom en
Arial Black 1 mm en réserve, en miroir sur la face inférieure. Si la rangée extérieure est trop
près du bord, deux noms par ligne côté intérieur, dans l'ordre des pastilles.

**Points de test** : une pilule pleine de 2.1 mm de haut qui enveloppe la pastille (trou de
rayon 0.92 mm), nom du net en Arial Black 1 mm en réserve. L'étiquette part vers la droite de la
vue quand la place est libre ; sinon un « médaillon » (anneau + col + pilule de légende) dessus ou
dessous, décalé le moins possible. Deux signaux liés côte à côte (BUSY / CONVST). Contrôles de
collision sur les **contours exacts** (pastilles et sérigraphie via `TransformShapeToPolygon`,
courtyard `fp.GetCourtyard(B_CrtYd)`, bandes de vernis, vias) : les boîtes englobantes bloquent la
moitié des places.

**Étiquettes de rail à côté des LED** : `+3.3V`, `+6V`, `+5VA`, `+2.5VA` en Airborne 0.8 en
réserve, `justify left bottom`, alignées à droite des LED, copiées sur une étiquette existante.

**Valeurs clés et noms de voie** : petits textes en réserve près des composants de mesure
(`40.2kΩ` / `10kΩ` sous les diviseurs, `Phase U` au-dessus de chaque voie, `INA241A4` sur la bande
de la colonne) pour lire la carte sans le schéma.

**Tableau de versions** (sérigraphie dessus) : seulement les colonnes qui changent d'une version à
l'autre (OPEN_PHASE : `INA241 | MOTEUR | mV/A | I PIC`, 17.9 × 7.55 mm). Airborne 0.8, bandeau
d'en-tête avec textes en réserve, une case par ligne, la version montée cochée (deux segments de
0.15 mm), tous les éléments dans un groupe KiCad « Tableau versions ». Une colonne redondante ou
une valeur identique partout se retire (« trop gros », « 2 fois le même Imax c'est normal ? »).
Place libre trouvée par rasterisation des obstacles (ne pas recouvrir de composant).

**Logos** : le logo maison (empreinte `LOGO`, INGÉNIERIE FRANCE) en sérigraphie dessous, et le
logo open hardware `OSHW-Logo_7.5x8mm_SilkScreen` copié dans la bibliothèque du projet avec
`board_only` (sinon la parité DRC signale `extra_footprint`), au niveau du logo maison, ~1 mm d'écart.

## Plans de cuivre

- Contours orthogonaux sur une grille de 0.05 mm, congés de 0.5 mm, chanfreins à 45° près des
  trous de fixation, plans voisins qui partagent leurs bords sans se chevaucher ; laisser le
  remplissage faire les dégagements plutôt que des encoches à la main.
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
- Empreinte modifiée sur la carte → ré-enregistrée dans `lib/` (pas de `lib_footprint_mismatch`).
