# Vérifier, montrer, rendre

## ERC / DRC

```
python -I scripts/kicad_check.py <projet> --save avant.json
python -I scripts/kicad_check.py <copie>  --compare avant.json [--all-track-errors]
```

Le script lance `kicad-cli sch erc --severity-all` et `kicad-cli pcb drc --schematic-parity
--severity-all`, compte par sévérité et par type, ajoute les non-connectés et les écarts de
parité, et sort en code 1 si un élément apparaît. Une PR donne les comptes avant → après.

- La règle : **aucun nouveau défaut**. Un compte qui baisse se note aussi dans la ligne de
  référence de `CONTRIBUTING.md`.
- Message `footprint_symbol_mismatch` de KiCad 10 : il affiche la référence puis la valeur **du
  PCB** en l'appelant valeur du symbole ; lire la vraie valeur du symbole dans la netlist.
- `kicad-cli` : `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe` (ou `$KICAD_CLI`).

Pour une revue complète (circuit, PCB, CEM, chaleur) : `revue.py`, voir [revue-cem.md](revue-cem.md).

## Netlist (vérifier la doc et les connexions)

```
kicad-cli sch export netlist --format kicadxml -o net.xml <PROJET>.kicad_sch
```

```python
import xml.etree.ElementTree as ET
t = ET.parse("net.xml").getroot()
for c in t.find("components"):
    print(c.get("ref"), c.findtext("value"), c.find("sheetpath").get("names"))
for n in t.find("nets"):
    print(n.get("name"), [f"{x.get('ref')}.{x.get('pin')}" for x in n])
```

Sous Windows : `PYTHONIOENCODING=utf-8`. Comparer deux netlists (avant/après) en triant les
nets par nom et leurs nœuds par `ref.pin`.

## Aperçu du schéma

```
python -I scripts/sch_preview.py <projet> <sortie> --pages 4,5 --dpi 110 [--words]
```

Copie du projet, export PDF, une image PNG par page. Regarder chaque page modifiée avant de la
montrer : texte qui déborde d'un panneau, panneau trop vide, chevauchements (`--words` donne la
boîte de chaque mot en mm).

## Rendus 3D (avant/après, README, animation)

```
set KICAD_CONFIG_HOME=<scratch>\kicad_cfg          (copie de %APPDATA%\kicad\10.0 dans <scratch>\kicad_cfg\10.0)
kicad-cli pcb render -o <png> --side bottom -w 3200 -h 3600 <copie>.kicad_pcb
```

- Passer des chemins **Windows** (`cygpath -w`) pour `-o` et la carte, et `KICAD_CONFIG_HOME` =
  le dossier qui *contient* `10.0`. Avec des chemins POSIX, kicad-cli sort sans image ou plante.
  La copie de config évite que kicad-cli réécrive la configuration de l'utilisateur.
- Vue de dessous en miroir en x. En orthographique, le centre de la carte est au centre de l'image et
  l'échelle dépend de la taille de la carte (OPEN_PHASE, `-w 3200 -h 3600`, zoom 1 : environ
  44.7 px/mm). Pour recadrer sur une zone en mm, caler l'échelle sur les quatre trous M3
  (`calibrate()` dans `tools/make_doc_images.py` du dépôt du skill).
- Les images du README se font **en local** : la CI redessine Airborne et Arial Black avec une police
  de remplacement. Vues d'OPEN_TEMP : `--quality user`, orthographique, 2800 px ; en biais
  `--rotate -20,10,-10` (dessus) et `-20,10,10 --side bottom` (dessous). Les refaire après un
  changement visible de la carte, ou dire qu'elles datent.
- Avant/après de sérigraphie : deux rendus au même cadrage, recadrés sur la zone, côte à côte.
  Avant/après de cuivre : une image par couche. Plusieurs couches → une page de comparaison avec
  un onglet par couche et les modes Avant / Après / Rideau / Clignoter.
- **Pièce sans modèle 3D** : comparer les empreintes sans ligne `(model` et les fichiers absents de `lib/3d_models/`.
  Prendre un corps de mêmes dimensions que la fiche technique, copié dans `lib/3d_models/`, et le dire.
- **Couleurs du stackup, sans les changer** : vernis rouge, sérigraphie blanche. Plus de rendu bleu.

## Animation 3D du README

Rendu image par image avec `kicad-cli pcb render` (pas SpinRender) sur une copie :
`--quality user --perspective --background transparent`, en **rouge** comme la vraie carte, fond en
dégradé clair, ombre portée, puis ffmpeg. Caméra : `--rotate` s'applique carte d'abord (kz autour de la
normale, puis ky, puis kx) ; `ky 180` retourne la carte autour de son grand axe et la sérigraphie
du dessous se lit à l'endroit ; `--pivot` (cm, y vers le haut) sert de point visé, `--pan` est
trop sensible. Sortie : `Images/<PROJET>.mp4` + `Images/<PROJET>-spin.webp` (WebP animé :
un GIF de la même boucle pesait 27 Mo). Comptez 2 à 4 s par image en 1080 px, deux rendus à la fois
(un troisième ne fait rien gagner). Boucle d'OPEN_TEMP : 12 s à 30 i/s, un tour complet (kz 0 → 360,
kx −48, zoom 0.72), puis un retournement (ky 0 → 180 → 360, kx −22, zoom 0.84).
