# Modifier un projet KiCad sans casser le travail de l'utilisateur

## Ce qui est permis

| Demande | Permis |
|---|---|
| Rien de précis sur le PCB | Noms seulement : nets, champs Reference, contenu des textes de sérigraphie |
| « corrige le DRC / l'ERC », « fait les corrections » | Placement et routage là où le défaut l'exige, avec avant/après et « valide » |
| Sérigraphie, logo, tableau, étiquettes | Couches de sérigraphie seulement (le reste identique à l'octet près) |
| Plans de cuivre | La zone demandée + les remplissages qui changent à cause d'elle |
| Remplacer une empreinte | Le bloc de cette empreinte seulement |

Hors de ce cadre : décrire le problème et proposer, ne pas écrire.

## Déroulé

1. **État** : `git status` et `git log -1` du projet ; le `.kicad_pcb` contient souvent du travail
   non commité. KiCad ouvert ? `~*.lck` dans le dossier, processus `kicad`, titres des fenêtres
   (un `*` en tête = non enregistré). Le travail non enregistré des feuilles est dans `.history/`
   (dépôt git d'autosauvegardes : `git -C .history log`, `git -C .history show "HEAD:<feuille>"`).
2. **Copie de travail** dans le scratchpad, dans un dossier où le fichier garde **son nom**
   (`<PROJET>.kicad_pcb` à côté de son `.kicad_pro` et `.kicad_dru`) : sinon le remplissage des
   zones prend les règles par défaut (0.5 mm au bord au lieu de 0.25) et `SaveBoard` écrit un
   `.kicad_pro` neuf. Sauvegarde de l'original à part.
3. **Référence** : `kicad_check.py <copie> --save avant.json` (ajouter `--all-track-errors` dès que
   des remplissages changent : sans lui, les paires signalées bougent avec les remplissages).
4. **Modifier** :
   - Fichiers en CRLF (`.kicad_sch`, `.kicad_pcb`, `.kicad_mod`, parfois `.kicad_sym` : détecter par
     fichier) : lire en octets, normaliser en `\n`, réécrire avec la fin de ligne d'origine. Jamais
     `sed -i` (Git Bash réécrit tout le fichier en LF). Jamais de heredoc Bash pour un script qui
     contient `\n` ou des regex : l'écrire avec l'outil Write.
   - Faire le travail avec le Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe`,
     module `pcbnew`) dans une **copie**, puis **recoller par uuid** seulement les blocs qui ont
     changé dans le texte d'origine. Un simple chargement + `SaveBoard` n'est pas neutre (cotes
     « 69,66 » réécrites « 69.66 », `render_cache`, ordre des pastilles de certains composants).
     `pcb_blocs.py coller` fait ce recollage et liste ce qu'il laisse de côté ; `pcb_blocs.py diff` sert de preuve.
   - En remplaçant une référence de pièce dans un bloc d'empreinte, sauter les lignes
     `(model …)` : sinon le chemin du modèle 3D change et le modèle disparaît.
5. **Prouver** (sur la copie) :
   - `kicad_check.py <copie> --compare avant.json` : aucun type nouveau, aucun non-connecté ou
     écart de parité en plus.
   - Diff texte : seules les lignes attendues changent (compter les lignes ajoutées / modifiées).
   - Tracés par couche identiques hors des couches visées :
     `kicad-cli pcb export svg --mode-single --layers <L> --black-and-white --exclude-drawing-sheet`
     (seule la ligne de date du `<title>` peut différer). Couches à comparer : cuivres, vernis,
     pâte, courtyard, Edge.Cuts, sérigraphie.
   - Schéma : netlist `kicadxml` et ERC JSON identiques avant/après pour un changement de mise en page.
6. **Montrer** l'avant/après au même cadrage (rendu 3D recadré pour la sérigraphie, couche par
   couche pour le cuivre) et **attendre la validation**. Les mots qui valident :
   « valide », « parfait », « c'est bon », « push ». « annule » ou un refus : ne rien écrire et ne
   pas reproposer la même chose.
7. **Écrire** : juste avant, revérifier que le fichier du projet n'a pas changé (date, hash) et que
   l'éditeur est fermé. Fermer / rouvrir l'éditeur pour l'utilisateur : `PostMessage WM_CLOSE` sur
   la fenêtre « … — Editeur de Schématique » / « Éditeur de PCB » (titre sans `*`), puis
   `WM_COMMAND` sur le gestionnaire de projet (ids vus : 20010 schéma, 20012 PCB). Si le mode auto
   refuse la copie par-dessus le fichier du projet, donner à l'utilisateur la ligne `! cp "<copie>" "<projet>"`.
8. **Commiter seulement si c'est demandé**, puis suivre [github-process.md](github-process.md).

## Pièges KiCad 10 (Python `pcbnew`)

- Les objets SWIG se dégradent dans un long script (`GetTracks()`, `m_Uuid.AsString()` rendent des
  `SwigPyObject`) : garder une référence Python à tout élément passé à `Remove()`, supprimer à la
  fin, un `PCB_IO_KICAD_SEXPR()` neuf par chargement d'empreinte, les écritures de bibliothèque
  dans un autre processus.
- `FOOTPRINT.Flip()` plante si l'empreinte n'a pas été `board.Add()`. Après
  `Flip(pos, FLIP_DIRECTION_LEFT_RIGHT)`, une rotation de la copie retournée crée un
  `lib_footprint_mismatch` : charger l'empreinte de la bibliothèque et seulement la retourner.
- `FOOTPRINT.Duplicate(False)` demande l'argument, `BOARD_ITEM.Duplicate()` n'en prend pas.
  `GetFieldByName` n'existe pas : `GetField(pcbnew.FIELD_T_DATASHEET)` (Datasheet vide sur la
  carte, sinon la parité avertit). Chemin d'une empreinte : `/<uuids des feuilles>/<uuid du symbole>`.
- Un via ajouté par `Duplicate()` qui tombe sur une piste prend le net de la piste : relire les
  `(net …)` des vias ajoutés. Le DRC ne signale pas un via dans une pastille CMS du même net.
- Remplissages enregistrés fracturés : `Unfracture()` une copie brute avant un test d'érosion,
  jamais deux fois. Contrôler nombre de contours, de trous et surface après chaque opération.
- Un texte créé par script prend une police de remplacement **sans prévenir** si elle n'est pas installée :
  vérifier avec `wx.FontEnumerator` (fait par `serigraphie.py`).
- Placement trouvé sur une grille raster de 0.05 mm : ajouter 0.05 mm à chaque dégagement.
- `copper_sliver` n'a pas de position dans le JSON du DRC : localiser par diff des remplissages.
- Boucles Python pixel par pixel sur de grandes grilles : trop lentes, utiliser numpy (images intégrales).

## Pièges Windows

- `glob` ne distingue pas la casse : `lib/LIB_*` attrape aussi `lib/lib_fp`. Filtrer avec
  `startswith` avant toute suppression.
- Lancer KiCad ou LTspice pour l'utilisateur : `Invoke-CimMethod Win32_Process Create`, puis
  vérifier dans un appel suivant que le processus tourne (`Start-Process` a vu ses fenêtres disparaître).
- Ne jamais nommer un script comme un module de la bibliothèque standard (`inspect.py`).
- Avant un gros rendu, vérifier la place libre sur C: (disque plein plusieurs fois en 2026) et
  demander avant de supprimer d'anciens dossiers scratch.
