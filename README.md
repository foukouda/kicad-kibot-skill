<h1 align="center">kicad-kibot-skill</h1>

<p align="center">
  Skill Claude Code pour les projets <b>KiCad 10 + KiBot</b> d'OPEN THRUST LAB :<br>
  démarrer un projet en une commande, garder le même style de schéma et de PCB d'un projet à l'autre,<br>
  et modifier les fichiers KiCad sans casser le travail en cours.
</p>

<p align="center">
  <img alt="Feuille de référence OPEN_PHASE" src="docs/images/ref-function-sheet.png" width="49%">
  <img alt="Feuille générée par le skill" src="docs/images/demo-scaffold.png" width="49%">
  <br><sub>À gauche : une feuille d'OPEN_PHASE. À droite : la même mise en page générée par <code>sch_style.py scaffold</code> sur un projet neuf.</sub>
</p>

***

## Ce que contient le skill

Toutes les règles mises en place sur [OPEN_WEIGHT](https://github.com/foukouda/OPEN_WEIGHT) et
[OPEN_PHASE](https://github.com/foukouda/OPEN_PHASE) entre septembre et novembre 2026 :

| Fiche | Contenu |
|---|---|
| [`SKILL.md`](skills/kicad-kibot/SKILL.md) | Les 10 règles d'or, quoi lire selon la demande, les scripts |
| [`projet-kibot.md`](skills/kicad-kibot/references/projet-kibot.md) | Template KDT épinglé, ce que le standard change, `lib/` autonome, nommage des feuilles, CI KiCad 10 et variantes, gabarit du README |
| [`schema-style.md`](skills/kicad-kibot/references/schema-style.md) | A3, bandeaux rouges, panneaux DESCRIPTION / DESIGN NOTE / LAYOUT NOTE / CALCULS & BUDGET / TEST POINTS, palette exacte, pages de garde, Block Diagram, Project Architecture, Power - Sequencing |
| [`pcb-style.md`](skills/kicad-kibot/references/pcb-style.md) | Couleurs de carte et de nets, polices Airborne / Arial Black en réserve, cartouches de connecteurs, étiquettes de broches et de TP, tableau de versions, logos, plans de cuivre |
| [`modifications-sures.md`](skills/kicad-kibot/references/modifications-sures.md) | Ce qui est permis, avant/après + « valide », copie scratch, recollage par uuid, preuves, pièges KiCad 10 et Windows |
| [`verification.md`](skills/kicad-kibot/references/verification.md) | ERC/DRC avant → après, netlist, aperçu PDF/PNG, rendus 3D, animation |
| [`github-process.md`](skills/kicad-kibot/references/github-process.md) | Issues, labels, jalons, PR empilées, « push sur github » = `dev` puis `main` |

Et les fichiers repris tels quels dans chaque nouveau projet (`assets/overlay/`) : CI GitHub
KiCad 10, définitions KiBot, gabarit du README, cartouche avec le logo, formulaires d'issues,
modèle de PR, `CONTRIBUTING.md`, `.gitignore`, règles JLCPCB 4 couches et PCBWay 6 couches,
licence CERN-OHL-P v2.

## Scripts

| Script | Rôle |
|---|---|
| `new_project.py` | Nouveau projet : squelette maison (dix feuilles A3 au style OPEN_PHASE, carte vide, H1-H4), ressources KDT épinglées (`82d3b1f`), CI en `DRAFT` tant que le PCB n'a pas de contour, fichiers maison, git `main` + `dev`. `--existing` pour un projet déjà commencé |
| `sch_style.py` | `audit` (OPEN_PHASE et OPEN_WEIGHT sortent OK), `scaffold`, `band`, `tab`, `palette` |
| `sch_preview.py` | Schéma → PDF → PNG sur une copie, positions des mots pour les chevauchements |
| `kicad_check.py` | ERC + DRC avec parité, comptés par type, comparaison avant → après |
| `tools/make_skeleton.py` (dépôt seulement) | Refait `assets/skeleton/` à partir d'un projet vide au style maison |

## Installer

Il faut **git**, **Python 3.10+** (avec PyMuPDF pour les aperçus : `pip install pymupdf`) et
**KiCad 10**.

**Windows (PowerShell)**
```powershell
git clone https://github.com/foukouda/kicad-kibot-skill.git $HOME\kicad-kibot-skill
& $HOME\kicad-kibot-skill\install.ps1
```

**Linux / macOS / Git Bash**
```bash
git clone https://github.com/foukouda/kicad-kibot-skill.git ~/kicad-kibot-skill
~/kicad-kibot-skill/install.sh
```

Le script copie `skills/kicad-kibot` dans `~/.claude/skills/kicad-kibot` : le skill est alors
disponible dans toutes les sessions Claude Code. Pour le mettre à jour : `git pull` puis relancer
le script. Pour l'installer dans un seul projet : `install.ps1 -Project <dossier>` /
`install.sh --project <dossier>` (copie dans `<dossier>/.claude/skills/`).

## Utiliser

Claude charge le skill tout seul dès qu'on parle d'un projet KiCad ou KiBot. Exemples :

- « Crée un nouveau projet OPEN_TEMP, carte THERMOTRACKER, règles JLCPCB. »
- « Mets ce projet KiCad au standard KiBot. »
- « Refais la feuille Power Supply au style OPEN_PHASE, montre-moi avant de valider. »
- « Nomme les test points sur la face du dessous. »
- « Vérifie l'ERC/DRC et prépare la PR. »

Ou directement :

```bash
python -I ~/.claude/skills/kicad-kibot/scripts/new_project.py ./OPEN_TEMP \
    --name OPEN_TEMP --board THERMOTRACKER --repo foukouda/OPEN_TEMP --tagline "Temperature sensing board"
python -I ~/.claude/skills/kicad-kibot/scripts/sch_style.py audit ./OPEN_TEMP/*.kicad_sch
```

## Références visuelles

<p align="center">
  <img alt="Page de garde" src="docs/images/ref-cover.png" width="49%">
  <img alt="Project Architecture" src="docs/images/ref-architecture.png" width="49%">
  <img alt="Voies répétées" src="docs/images/ref-channels.png" width="49%">
  <img alt="Sérigraphie du dessous" src="docs/images/ref-pcb-bottom.jpg" width="40%">
</p>

## Licence

Skill, scripts et documentation : MIT (voir [LICENSE](LICENSE)). Les fichiers de configuration
KiBot et la CI dérivent de [KDT_Hierarchical_KiBot](https://github.com/nguyen-v/KDT_Hierarchical_KiBot)
de Nguyen Vincent (MIT). Le texte de la CERN-OHL-P v2 est fourni pour les cartes créées avec le
skill. Le logo INGÉNIERIE FRANCE appartient à OPEN THRUST LAB.
