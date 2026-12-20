<h1 align="center">kicad-kibot-skill</h1>

<p align="center">
  Skill Claude Code pour démarrer et tenir n'importe quel projet de carte <b>KiCad 10 + KiBot</b><br>
  au même standard : même structure, même style de schéma et de PCB, même CI, même process GitHub.<br>
  Un projet neuf en une commande ; les fichiers KiCad modifiés sans casser le travail en cours.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence : MIT" src="https://img.shields.io/badge/Licence-MIT-A0141C"></a>
  <img alt="KiCad 10" src="https://img.shields.io/badge/KiCad-10-A0141C">
  <img alt="KiBot v2_dk10" src="https://img.shields.io/badge/KiBot-v2__dk10-A0141C">
  <img alt="Skill Claude Code" src="https://img.shields.io/badge/Claude%20Code-skill-A0141C">
</p>

<p align="center">
  <img alt="Trois cartes au style maison : vernis rouge, sérigraphie blanche" src="docs/images/cartes-rouges.jpg" width="100%">
  <br><sub>Trois cartes faites avec ce standard (exemples) : vernis rouge, sérigraphie blanche, cuivre GND doré à nu autour de la carte.</sub>
</p>

<p align="center">
  <img alt="Feuille fonctionnelle remplie (exemple)" src="docs/images/ref-function-sheet.png" width="49%">
  <img alt="Feuille fonctionnelle d'un projet neuf" src="docs/images/squelette-feuille.png" width="49%">
  <br><sub>À gauche : une feuille fonctionnelle remplie, sur une carte terminée (exemple). À droite : la même page
  dans un projet neuf, juste après <code>new_project.py</code> : la mise en page est prête, le circuit et les notes restent à faire.</sub>
</p>

***

## Sommaire

- [À quoi sert ce skill](#à-quoi-sert-ce-skill)
- [Prérequis](#prérequis)
- [Installer](#installer)
- [Utiliser avec Claude](#utiliser-avec-claude)
- [Les 10 règles d'or](#les-10-règles-dor)
- [Démarrer un nouveau projet](#démarrer-un-nouveau-projet)
- [Adapter le standard à un projet](#adapter-le-standard-à-un-projet)
- [Mettre un projet existant au standard](#mettre-un-projet-existant-au-standard)
- [Ce que le skill ajoute à chaque projet](#ce-que-le-skill-ajoute-à-chaque-projet)
- [La CI KiBot](#la-ci-kibot)
- [Le process GitHub](#le-process-github)
- [Les scripts](#les-scripts)
- [Le style du schéma](#le-style-du-schéma)
- [Le style du PCB](#le-style-du-pcb)
- [Modifier un projet sans casser le travail](#modifier-un-projet-sans-casser-le-travail)
- [Vérifier et montrer](#vérifier-et-montrer)
- [Structure du dépôt](#structure-du-dépôt)
- [Faire évoluer le skill](#faire-évoluer-le-skill)
- [Dépannage](#dépannage)
- [Exemples](#exemples)
- [Licence](#licence)

***

## À quoi sert ce skill

Un **skill** Claude Code est un dossier qui contient un `SKILL.md`, des fiches de référence, des
scripts et des fichiers modèles. Dans chaque session, Claude lit la description du skill. Quand une
demande y correspond (un projet KiCad, KiBot, un schéma, un PCB, le dépôt GitHub d'une carte), il
charge le skill, puis ne lit que la fiche utile à la demande.

Le skill vaut pour **toute carte** : acquisition, alimentation, commande de moteur, carte MCU,
capteur… Rien n'y dépend d'une carte précise. Le nom du projet, la carte, les feuilles, le fabricant
et l'identité (société, concepteur, site) se passent en options à la création ; le reste se règle à
un seul endroit, listé dans [Adapter le standard à un projet](#adapter-le-standard-à-un-projet).

| Faire | Comment |
|---|---|
| **Démarrer un projet** | `new_project.py` crée un projet complet : dix feuilles A3 déjà au style maison, une carte vide, la configuration KiBot, la CI GitHub KiCad 10, le process d'issues, les règles du fabricant et la licence. Un projet existant peut aussi être mis au standard. |
| **Garder le même style** | Les fiches donnent les cotes, couleurs et polices exactes du schéma et du PCB. `sch_style.py` contrôle une feuille et pose les panneaux de notes. |
| **Modifier sans casser** | Une méthode pas à pas pour écrire dans un `.kicad_sch` ou un `.kicad_pcb` : copie de travail, avant/après en image, validation de l'utilisateur, recollage des seuls blocs modifiés. |
| **Prouver chaque changement** | `kicad_check.py` compare l'ERC et le DRC avant et après. La netlist, les tracés par couche et les aperçus PDF/PNG complètent la preuve. |
| **Avancer étape par étape** | `parcours.py` suit la carte en dix étapes, du cadrage à la mise en vente, dans un fichier `PARCOURS.md`. |
| **Préparer la vente** | `marche.py` tient quatre verrous (conception, vraie carte, laboratoire, dossier) pour arriver à l'essai CEM avec toutes les chances de passer. |
| **Relire la carte** | `revue.py` réunit ERC, DRC et les analyses de circuit, PCB, CEM, chaleur et SPICE en une commande et un rapport. |
| **Simuler** | `sim_mesure.py` donne la précision et le bruit dans l'unité mesurée ; `sim_alim.py` simule les alimentations avec LTspice ; `sim_rayonnement.py` estime le champ rayonné par la carte et ses câbles ; `sim_chaleur.py` donne la carte des températures ; `sim_circuit.py` calcule le branchement à chaud, les décharges ESD, l'ondulation et le bus sur câble ; `sim_champ.py` calcule avec openEMS ce qu'un circuit bruyant envoie dans une piste sensible. |
| **Commander la carte** | `fabrication.py` trace les Gerbers, fait le BOM et le placement pour JLCPCB, et refuse si une police ou un numéro de pièce manque. `serigraphie.py` écrit le nom et la version sur la carte. |
| **Tenir le dépôt GitHub** | Formulaires d'issues, labels, jalons, modèle de PR, branches `dev` / `main`, routine de push, README généré par la CI. |

Ce que le skill ne fait **pas** :

- Il ne dessine pas le circuit à votre place. Il donne la mise en page, les règles et les contrôles.
- Il ne touche pas au routage ni au placement du PCB sans demande explicite.
- Il ne crée pas de dépôt GitHub, ne pousse rien et ne pose aucun tag sans qu'on le lui demande.

***

## Prérequis

| Outil | Version | Sert à | Obligatoire |
|---|---|---|---|
| [Claude Code](https://claude.com/claude-code) | récente | charger le skill | pour l'usage avec Claude (les scripts marchent aussi seuls) |
| git | récente | cloner le template KDT, créer le dépôt local | oui |
| Python | **3.10 ou plus** | tous les scripts | oui |
| KiCad | **10.0** | `kicad-cli` (ERC, DRC, export PDF, netlist, rendus 3D) et le module Python `pcbnew` pour les écritures dans le PCB | oui |
| Accès à github.com | — | `new_project.py` clone le template KDT à chaque création | pour créer un projet |
| [PyMuPDF](https://pymupdf.readthedocs.io/) | — | `sch_preview.py` (PDF → PNG) : `pip install pymupdf` | pour les aperçus |
| [GitHub CLI](https://cli.github.com/) `gh` | — | créer le dépôt, `github_setup.py`, ouvrir les PR | pour le process GitHub |
| Plugin [kicad-happy](https://github.com/aklofas/kicad-happy) | testé avec 3.0.2 | les analyses de `revue.py` et les recherches de pièces : `claude plugin marketplace add aklofas/kicad-happy` puis `claude plugin install kicad-happy@kicad-happy` | pour la revue |
| numpy, scipy, pillow, matplotlib | — | les simulations (sauf `sim_mesure.py`) : `pip install numpy scipy pillow matplotlib` | pour simuler |
| [LTspice](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html) | 24 ou plus | `sim_alim.py`, et `sim_circuit.py` : branchement à chaud et décharges | pour ces calculs |
| [openEMS](https://www.openems.de) avec ses modules Python, et h5py | 0.37 | `sim_champ.py`, `sim_rayonnement.py` | pour ces calculs |
| Docker | — | lancer KiBot en local avec `kibot_launch.sh` | non |
| [uv](https://docs.astral.sh/uv/) (`uvx`) | — | le serveur MCP `kicad-mcp-pro` déclaré dans `.mcp.json` | non |
| PyYAML | — | valider les formulaires d'issues après une modification | non |
| ffmpeg | — | l'animation 3D du README | non |
| Polices Airborne et Arial Black | — | créer les textes en réserve du PCB, tracer les Gerbers de commande et faire les rendus 3D (la CI ne les a pas, voir [Les polices](#les-polices)) | pour la sérigraphie maison |

**Où les scripts trouvent `kicad-cli`**, dans cet ordre : la variable `KICAD_CLI`, le `PATH`,
`C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`, `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`,
`/usr/bin/kicad-cli`. Si aucun n'existe, le script s'arrête avec `kicad-cli not found: set KICAD_CLI`.

**Python de KiCad** (pour `pcbnew`) sous Windows : `C:\Program Files\KiCad\10.0\bin\python.exe`.

***

## Installer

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

Ce que fait le script d'installation :

1. Il supprime `~/.claude/skills/kicad-kibot` s'il existe déjà.
2. Il copie `skills/kicad-kibot` du dépôt à cette place.
3. Il affiche le dossier d'installation et la commande d'aide de `new_project.py`.

Le skill est alors disponible dans toutes les sessions Claude Code ouvertes ensuite.

> [!WARNING]
> L'installation **remplace** le dossier installé. Une modification faite directement dans
> `~/.claude/skills/kicad-kibot` est perdue à la prochaine installation : modifier le dépôt, puis
> relancer le script.

| Action | Windows | Linux / macOS |
|---|---|---|
| Installer pour toutes les sessions | `install.ps1` | `install.sh` |
| Installer pour un seul projet | `install.ps1 -Project <dossier>` | `install.sh --project <dossier>` |
| Mettre à jour | `git -C $HOME\kicad-kibot-skill pull` puis `install.ps1` | `git -C ~/kicad-kibot-skill pull` puis `install.sh` |
| Désinstaller | supprimer `%USERPROFILE%\.claude\skills\kicad-kibot` | `rm -rf ~/.claude/skills/kicad-kibot` |

L'option « un seul projet » copie le skill dans `<dossier>/.claude/skills/kicad-kibot` : il n'est
chargé que dans les sessions ouvertes dans ce dossier.

**Vérifier l'installation** : le fichier `~/.claude/skills/kicad-kibot/SKILL.md` existe. Dans une
nouvelle session Claude Code, le skill `kicad-kibot` est listé parmi les skills disponibles et peut
aussi être appelé directement avec `/kicad-kibot`.

***

## Utiliser avec Claude

Claude charge le skill tout seul dès qu'on parle d'un projet KiCad ou KiBot. Exemples de demandes :

- « Crée un nouveau projet `<PROJET>`, carte `<CARTE>`, règles JLCPCB. »
- « Mets ce projet KiCad au standard KiBot. »
- « Refais la feuille `<nom de la feuille>` au style maison, montre-moi avant de valider. »
- « Nomme les test points sur la face du dessous. »
- « Ajoute le tableau de versions sur la sérigraphie du dessus. »
- « Vérifie l'ERC/DRC et prépare la PR. »
- « Crée le dépôt GitHub, les labels et les jalons. »
- « Push sur github. »

Selon la demande, Claude lit une fiche précise :

| Demande | Fiche lue | Script utilisé |
|---|---|---|
| Nouveau projet, ou projet existant à mettre au standard | [`projet-kibot.md`](skills/kicad-kibot/references/projet-kibot.md) | `new_project.py` |
| Créer, remplir ou restyler une feuille de schéma | [`schema-style.md`](skills/kicad-kibot/references/schema-style.md) | `sch_style.py`, `sch_preview.py` |
| Sérigraphie, couleurs, plans, tableau, logos du PCB | [`pcb-style.md`](skills/kicad-kibot/references/pcb-style.md), puis [`modifications-sures.md`](skills/kicad-kibot/references/modifications-sures.md) | — |
| Toute écriture dans un `.kicad_sch` ou un `.kicad_pcb` | [`modifications-sures.md`](skills/kicad-kibot/references/modifications-sures.md) | `kicad_check.py` |
| Vérifier, montrer un avant/après, rendre en 3D | [`verification.md`](skills/kicad-kibot/references/verification.md) | `kicad_check.py`, `sch_preview.py` |
| Issues, PR, branches, push | [`github-process.md`](skills/kicad-kibot/references/github-process.md) | `.github/github_setup.py` du projet |

**Comment Claude travaille avec le skill :**

1. Il part de la branche `dev` à jour. Il lit `CONTRIBUTING.md` et l'issue #1 du projet s'ils existent.
2. Pour une demande visuelle (feuille, sérigraphie, plan de cuivre), il travaille sur une **copie**,
   rend l'avant et l'après au même cadrage et vous les montre.
3. Il **attend votre validation** avant d'écrire dans les fichiers du projet. Les mots qui
   valident : « valide », « parfait », « c'est bon », « push ». Avec « annule » ou un refus, il
   n'écrit rien et ne repropose pas la même chose.
4. Il écrit, puis prouve que rien d'autre n'a changé (ERC/DRC, diff, tracés par couche).
5. Il ne commite que si vous le demandez : un commit par changement cohérent, message à
   l'impératif en anglais, issue citée `(#N)`, une ligne dans `CHANGELOG.md`.
6. Il dit ce qui n'a pas été fait ou pas pu être prouvé. Sans carte reçue, il ne dit pas « ça marche ».

***

## Les 10 règles d'or

Ce sont les règles du [`SKILL.md`](skills/kicad-kibot/SKILL.md). Elles s'appliquent à chaque demande,
sur chaque projet.

1. **Ne jamais toucher au routage ni au placement** du PCB sans demande explicite. Par défaut,
   seuls les noms changent : nets, références, textes de sérigraphie. Un défaut vu en chemin
   devient une proposition ou une issue, pas une correction silencieuse.
2. **Avant / après en image, puis attendre le « valide »** avant d'écrire un fichier KiCad du
   projet. Travailler sur une copie, garder une sauvegarde de l'original : il contient souvent du
   travail non commité.
3. **Prouver chaque changement** : `kicad_check.py` avant/après sans aucun nouveau défaut, diff
   limité aux blocs visés, tracés des autres couches identiques.
4. **KiCad est souvent ouvert** : vérifier les fichiers `~*.lck`, le processus et les fenêtres, et
   relire les dates des fichiers juste avant d'écrire. L'utilisateur continue d'éditer pendant ce temps.
5. **Les fichiers KiCad sont en CRLF** : les modifier en Python, en octets, en gardant la fin de
   ligne d'origine, jamais avec `sed`. Recoller les blocs par uuid dans le texte d'origine plutôt
   que de faire confiance à un `SaveBoard` complet.
6. **Le README.md d'un projet est généré** par KiBot depuis `kibot_resources/templates/readme.txt` :
   modifier le gabarit. Chaque chiffre de la doc est vérifié dans la netlist, avec son niveau de preuve.
7. **Les notes du schéma disent *pourquoi*** : en relisant la feuille, on doit comprendre chaque
   choix. Une seule langue par carte : français par défaut, ou anglais simplifié (ASD-STE100).
8. **« push sur github » = `dev` puis `main`** en avance rapide. Jamais de force push, jamais de tag
   sans demande (un tag `X.Y.Z` déclenche une release). `git pull` après chaque passage de la CI.
9. **Pas de texte nu** : sur le PCB comme sur le schéma, chaque inscription a une forme dessinée
   (bandeau, pastille, texte en réserve), pas un texte posé à côté. Un nouvel élément copie une
   forme existante. Les rendus et animations sont dans les vraies couleurs de la carte.
10. **Ne pas reproposer ce qui a été refusé.** Une proposition refusée ne revient pas sans demande
    précise. En particulier, pas de via stitching GND sans demande (où, quelle densité).

***

## Démarrer un nouveau projet

### La commande

Remplacer chaque `<…>` par la valeur du projet.

**PowerShell**

```powershell
python -I "$HOME\.claude\skills\kicad-kibot\scripts\new_project.py" <dossier du projet> `
    --name <PROJET> --board <CARTE> --repo <compte>/<PROJET> `
    --tagline "<une phrase sur la carte>" --fab jlcpcb-4l `
    --main-sheet "<Circuit principal> - <Fonction>" --frontend-sheet "<Entrées> - <Fonction>"
```

**Bash**

```bash
python3 -I ~/.claude/skills/kicad-kibot/scripts/new_project.py <dossier du projet> \
    --name <PROJET> --board <CARTE> --repo <compte>/<PROJET> \
    --tagline "<une phrase sur la carte>" --fab jlcpcb-4l \
    --main-sheet "<Circuit principal> - <Fonction>" --frontend-sheet "<Entrées> - <Fonction>"
```

Le dossier de destination doit être **vide ou inexistant**. `-I` lance Python en mode isolé : un
fichier du dossier courant ne peut pas remplacer un module de la bibliothèque standard.

Les pages 4 et 5 portent le circuit principal et ses entrées. Exemples de noms selon le type de carte :

| Type de carte | `--main-sheet` (page 4) | `--frontend-sheet` (page 5) |
|---|---|---|
| Acquisition | `AD7124-8 - ADC` | `NTC - Thermistors` |
| Capteurs | `BME280 - Environment` | `I2C - Sensors` |
| Carte MCU | `STM32H743 - MCU` | `USB - Interface` |
| Commande de moteur | `DRV8353 - Gate Driver` | `MOSFET - Power Stage` |
| Alimentation | `LT8362 - Boost` | `Inputs - Protection` |
| Sans nom choisi | `Main - Function` (défaut) | `Front-End - Inputs` (défaut) |

### Les options

| Option | Défaut | Rôle |
|---|---|---|
| `DEST` | — | Dossier du projet. Vide ou inexistant, sauf avec `--existing`. |
| `--name` | **obligatoire** | Nom du projet, en majuscules ; convention maison `OPEN_<FONCTION>`. Lettres, chiffres, `_` et `-` seulement. Il nomme les fichiers `.kicad_*`, la bibliothèque du projet et la variable `PROJECT_NAME`. |
| `--board` | **obligatoire** | Nom court de la carte, imprimé dans les cartouches (`BOARD_NAME`). |
| `--repo` | **obligatoire** | Dépôt GitHub `propriétaire/nom`. Il sert pour `GIT_URL`, les badges et liens du README, `CONTRIBUTING.md` et les formulaires d'issues. Le dépôt n'est pas créé. |
| `--tagline` | `Open-hardware board` | Phrase sous le titre du README et sur la page de garde. |
| `--main-sheet` | `Main - Function` | Page 4, sous la forme `<circuit principal> - <fonction>`. |
| `--frontend-sheet` | `Front-End - Inputs` | Page 5 : voies d'entrée, conditionnement, filtres. |
| `--company` | `OPEN THRUST LAB` | Société imprimée dans les cartouches du schéma et du PCB, les notes de fabrication et le README. |
| `--designer` | `SIEBERT DIMITRY` | Concepteur imprimé dans les cartouches. |
| `--author` | `Dimitry Siebert` | Ligne de copyright de la section LICENSE du README. |
| `--website` | `https://opentruslab.vercel.app/` | Lien posé sur le nom de la société en tête du README. |
| `--fab` | `jlcpcb-4l` | Règles du fabricant. Choix possibles : les fichiers de `assets/dru/` (`jlcpcb-4l`, `pcbway-6l-2oz`). |
| `--kdt-ref` | `82d3b1f` | Commit du template KDT à utiliser. Ne le changer qu'après une CI complète sur un projet de test. |
| `--existing` | — | Mettre au standard un projet déjà commencé (voir [plus bas](#mettre-un-projet-existant-au-standard)). |
| `--force` | — | Remplacer les fichiers qui existaient avant le lancement. Sans lui, ils sont gardés et listés à la fin. |
| `--no-git` | — | Ne pas créer le dépôt git local. |

Les noms de feuilles n'acceptent que les lettres, chiffres, espaces et `. , + - _`. Le nom de la
feuille hiérarchique en découle : `<Circuit> - <Fonction>` donne `<Circuit>_<Fonction>`.

### Ce que fait le script, dans l'ordre

1. **Il récupère le template KDT** : il clone [KDT_Hierarchical_KiBot](https://github.com/nguyen-v/KDT_Hierarchical_KiBot)
   dans un dossier temporaire, se place sur le commit `--kdt-ref`, puis copie `kibot_yaml/`,
   `kibot_resources/` (scripts, polices, thèmes de couleur, gabarits), `Templates/` et `kibot_launch.sh`.
2. **Il copie le squelette maison** (`assets/skeleton/`) : dix feuilles A3 déjà au style maison,
   une carte vide, `lib/` avec le trou de fixation M3. Il renomme les fichiers `SKELETON.*` en
   `<PROJET>.*` et remplit les textes (tableau des remplacements plus bas).
3. **Il pose les fichiers maison** (`assets/overlay/`) par-dessus les copies KDT : CI KiCad 10,
   définitions KiBot, gabarit du README, cartouche avec le logo, formulaires d'issues, modèle de
   PR, `CONTRIBUTING.md`, `.gitignore`, filtres git, `.mcp.json`.
4. **Il ajoute** les règles du fabricant (`<PROJET>.kicad_dru`), la licence CERN-OHL-P v2 (`LICENSE`),
   un `CHANGELOG.md` au format Keep a Changelog, `sym-lib-table` et `fp-lib-table`.
5. **Il démarre la CI en `DRAFT`** : une carte sans contour ferait échouer les sorties PCB de
   `PRELIMINARY`. Les rendus 3D du gabarit du README sont mis en commentaire, puisque `DRAFT` n'en
   produit pas, et la mention « current CI setting » du tableau des variantes passe sur `DRAFT`.
6. **Il écrit les variables de texte** dans `<PROJET>.kicad_pro` : `PROJECT_NAME`, `BOARD_NAME`,
   `COMPANY`, `DESIGNER`, `GIT_URL`, `RELEASE_DATE` et `RELEASE_DATE_NUM` (date du jour, pour que
   la page de garde soit juste en local ; la CI les réécrit à chaque passage).
7. **Il vérifie** qu'il ne reste aucun `__MOT__` dans les fichiers `.kicad_*`. Sinon il s'arrête
   avec `placeholders left in [...]`.
8. **Il crée le dépôt git local** (sauf `--no-git`) : `git init` sur `main`, un premier commit
   « Start <PROJET> from the kicad-kibot skill », puis la branche `dev`, sur laquelle il se place.
   **Rien n'est poussé.**

Le `README.md` du projet n'existe pas encore à ce stade : la CI le génère à son premier passage.

### Les dix pages du schéma

| Page | Fichier | Contenu de départ |
|---|---|---|
| 1 | `<PROJET>.kicad_sch` (feuille racine) | Page de garde : index des pages, bandeaux `TOP VIEW` / `BOTTOM VIEW` au-dessus des rendus 3D KiBot, bandeau `NOTES`, bandeau `DESIGN CONSIDERATIONS` et ses cartes |
| 2 | `Block Diagram.kicad_sch` | Schéma bloc préliminaire : entrées, front-end (× N), circuit principal IC1, MCU hôte, alimentation, `SPÉCIFICATIONS CIBLES` |
| 3 | `Project Architecture.kicad_sch` | Une colonne par catégorie, les feuilles hiérarchiques des pages 4 à 8, `LEGEND` et `DOCUMENT INDEX` |
| 4 | `<--main-sheet>.kicad_sch` | Feuille fonctionnelle du circuit principal |
| 5 | `<--frontend-sheet>.kicad_sch` | Voies d'entrée, conditionnement du signal et filtres |
| 6 | `Power Supply - Analog Rails.kicad_sch` | Alimentation de la carte, rails analogiques et numériques |
| 7 | `Connectors.kicad_sch` | Connecteurs d'entrée et connecteur hôte |
| 8 | `Holes - Fiducials.kicad_sch` | Trous de fixation H1 à H4 (M3, `MountingHole_3.2mm_M3_Pad_Via`) |
| 9 | `Power - Sequencing.kicad_sch` | Ordre de montée des rails, chronologie du démarrage, séquence côté hôte |
| 10 | `Revision History.kicad_sch` | Section `[Unreleased]` du `CHANGELOG.md`, imprimée par la CI |

Les pages 2, 3, 9 et 10 sont des feuilles de la racine ; les pages 4 à 8 sont des sous-feuilles
de Project Architecture. Les feuilles fonctionnelles (pages 4 à 8) ont déjà leur colonne de notes
(DESCRIPTION, DESIGN NOTE, LAYOUT NOTE, CALCULS & BUDGET) et leur panneau TEST POINTS, avec des
textes « À remplir ». `sch_style.py audit` sort OK sur les dix feuilles.

<p align="center">
  <img alt="Les dix pages d'un projet neuf" src="docs/images/squelette-pages.png" width="100%">
  <br><sub>Les dix pages d'un projet créé par <code>new_project.py</code> avec les noms de feuilles par défaut
  (projet de démonstration OPEN_DEMO, carte DEMOBOARD), exportées juste après la création. Les zones « À DESSINER »
  attendent le circuit, les panneaux de notes attendent leur texte. Sur la page de garde, les cadres
  <code>kibot_image_…</code> reçoivent les rendus 3D quand la CI passe dans une variante qui les produit
  (<code>PRELIMINARY</code> et au-delà).</sub>
</p>

Chaque élément de ces pages est expliqué, image par image, dans [Le style du schéma](#le-style-du-schéma).

### La carte vide

- 4 couches de cuivre (`F.Cu`, `In1.Cu`, `In2.Cu`, `B.Cu`), stackup JLCPCB 4 couches (FR4 7628, 1,6 mm).
- **Vernis rouge personnalisé `#A0141CF0` et sérigraphie blanche** sur les deux faces, aussi dans les notes de fabrication.
- Couleurs des rails déjà posées et visibles sur tout le cuivre (voir [Les couleurs](#les-couleurs)).
- Les couches de documentation du template KDT : `TitlePage`, `F.DNP` / `B.DNP`, `DrillMap`,
  `F.TestPoint` / `B.TestPoint`, `F.AssemblyText` / `B.AssemblyText`, `F.Dimensions` /
  `B.Dimensions`, `F.TestPointList` / `B.TestPointList`.
- Pas de contour et aucune empreinte : les trous H1 à H4 sont dans le schéma, à passer sur le PCB
  avec **F8** (« Mettre à jour le PCB depuis le schéma »).

### Les remplacements

Les fichiers du squelette et de l'overlay contiennent des marqueurs que le script remplace :

| Marqueur | Valeur |
|---|---|
| `__PROJECT__` | `--name` |
| `__BOARD__` | `--board` |
| `__REPO__` | `--repo` |
| `__COMPANY__`, `__DESIGNER__`, `__AUTHOR__`, `__TAGLINE__`, `__WEBSITE__` | les options du même nom |
| `__YEAR__`, `__DATE__`, `__RELEASE_DATE__` | l'année, la date ISO (`2026-11-29`) et la date courte (`29-Nov-2026`) du jour |
| `__MAIN_FILE__` / `__MAIN_NAME__` | nom de fichier et nom de feuille de la page 4 |
| `__FE_FILE__` / `__FE_NAME__` | nom de fichier et nom de feuille de la page 5 |

### Ce qui est normal juste après la création

| Contrôle | Résultat attendu | Pourquoi |
|---|---|---|
| ERC | 1 erreur | `GND` n'a pas de `PWR_FLAG` tant que l'alimentation n'est pas dessinée |
| DRC | `invalid_outline` | La carte n'a pas encore de contour |
| DRC | 4 × `missing_footprint` | H1 à H4 ne sont pas encore passés sur le PCB (F8) |
| `sch_style.py audit` | OK sur toutes les feuilles | Le squelette est déjà au style maison |

### Les étapes suivantes

Le script les affiche à la fin :

```bash
gh repo create <compte>/<PROJET> --private --source "<dossier>" --push   # seulement si on le demande
git push -u origin dev
gh workflow run CI --ref dev          # les premiers push ne lancent pas la CI (filtre paths-ignore)
python -I .github/github_setup.py --dry-run     # labels et jalons, une fois le dépôt créé
python -I ~/.claude/skills/kicad-kibot/scripts/sch_style.py audit *.kicad_sch
```

Puis, au fil du projet :

| Quand | Faire |
|---|---|
| Le PCB a un contour et des composants placés | Passer `kibot_variant` à `PRELIMINARY` dans `.github/workflows/ci.yaml` et décommenter les rendus 3D en tête de `kibot_resources/templates/readme.txt` |
| ERC et DRC sont à 0 | Passer `kibot_variant` à `CHECKED` |
| Une révision est prête | Remplir `[Unreleased]` dans `CHANGELOG.md`, fusionner `dev` dans `main`, poser un tag `X.Y.Z` (sans « v ») : la CI passe en `RELEASED` et publie la release |

***

## Adapter le standard à un projet

Le standard est le même partout ; ce tableau dit où se règle ce qui change d'une carte à l'autre.

| Ce qui change | Où le régler |
|---|---|
| Nom du projet, de la carte, dépôt, phrase d'accroche | `--name`, `--board`, `--repo`, `--tagline` à la création |
| Société, concepteur, copyright, site | `--company`, `--designer`, `--author`, `--website` à la création ; ensuite `definitions:` de `kibot_yaml/kibot_main.yaml` et variables de texte du `.kicad_pro` |
| Noms des pages 4 et 5 | `--main-sheet`, `--frontend-sheet` à la création |
| Noms des autres pages | Renommer la feuille dans KiCad, puis corriger le `DOCUMENT INDEX` de la page 3 (texte fixe). L'index de la page de garde se remplit tout seul |
| Feuille fonctionnelle en plus | La créer sous Project Architecture, puis `sch_style.py scaffold` pour la colonne de notes et le panneau TEST POINTS |
| Fabricant et règles | `--fab` (les fichiers de `assets/dru/`), ou un nouveau `.kicad_dru` (voir [Ajouter un fabricant](#ajouter-un-fabricant)) |
| Nombre de couches, épaisseur, stackup | *Configuration de la carte → Couches physiques* dans KiCad. `--fab` ne change que les règles, pas le stackup du squelette (4 couches) |
| Couleur du vernis et de la sérigraphie | Rouge `#A0141CF0` et blanc par défaut. Pour une autre couleur, changer ensemble le stackup du `.kicad_pcb`, les noms de couleur de `kibot_globals.yaml` et `FABRICATION_NOTES` |
| Langue des notes du schéma | Français par défaut ; `sch_style.py scaffold --lang en` pour une carte en anglais. Une seule langue par carte |
| Voies répétées (canaux, phases, entrées) | `sch_style.py tab --label "<VOIE>"` pour l'onglet de chaque voie |
| Couleurs des nets | `.kicad_pro` → `net_settings.net_colors` ; un nouveau rail prend une teinte libre et la garde (voir [Les couleurs](#les-couleurs)) |
| Logos | Cartouche : `Templates/KDT_Template_GIT.kicad_wks`, dans l'éditeur de cadres de KiCad (image bitmap seulement). En-tête du README : `Logos/LOGO.svg`. Page HTML des résultats KiBot : `Logos/LOGO.png` |
| Sections du README du projet | `kibot_resources/templates/readme.txt` (SIMULATION, STARTUP SEQUENCE… s'enlèvent si la carte n'en a pas) |
| Labels et jalons GitHub | Listes `LABELS` et `MILESTONES` de `.github/github_setup.py` du projet |

***

## Mettre un projet existant au standard

```bash
python -I new_project.py <dossier du projet> --existing --name <PROJET> --board <CARTE> --repo <compte>/<PROJET>
```

Le dossier doit contenir un `.kicad_pro`, sinon le script s'arrête.

| Avec `--existing`, le script… | |
|---|---|
| ajoute les ressources KDT et les fichiers maison (CI, KiBot, gabarit du README, issues, `CONTRIBUTING.md`…) | oui |
| ajoute `<projet>.kicad_dru`, `LICENSE`, `CHANGELOG.md`, `sym-lib-table`, `fp-lib-table` et une bibliothèque de symboles vide, **s'ils n'existent pas** | oui |
| garde tous les fichiers déjà là et les liste à la fin | oui |
| copie le squelette, touche aux `.kicad_sch`, `.kicad_pcb`, `.kicad_pro` | non |
| écrit les variables de texte du `.kicad_pro` | non |
| passe la CI en `DRAFT` | non : elle reste en `PRELIMINARY` |
| crée un dépôt git | non |

Si le projet KiCad ne s'appelle pas comme `--name`, le script l'indique : `PROJECT_NAME` prend
`--name`, les règles et les bibliothèques prennent le nom du `.kicad_pro`.

> [!CAUTION]
> `--existing --force` remplace aussi les fichiers déjà présents : `sym-lib-table`,
> `fp-lib-table`, la bibliothèque `lib/lib_sym/<projet>.kicad_sym` (par une bibliothèque **vide**)
> et `<projet>.kicad_dru`. Commiter ou sauvegarder le projet avant, et relire la liste des
> fichiers écrits.

Le reste se fait à la main, en suivant [`modifications-sures.md`](skills/kicad-kibot/references/modifications-sures.md) :

- Renommer les feuilles par fonction et les remettre dans l'ordre (page de garde, Block Diagram,
  Project Architecture, feuilles fonctionnelles, Power - Sequencing, Revision History).
- Passer toutes les feuilles en A3 et poser les panneaux avec `sch_style.py scaffold`.
- Remplacer les labels locaux entre feuilles par des labels globaux, poser un `PWR_FLAG` par rail.
- Rendre les bibliothèques autonomes (voir [plus bas](#bibliothèques-autonomes)).
- Ajouter `Manufacturer_Name` et `Manufacturer_Part_Number` sur chaque composant monté.
- Pour renommer un projet : renommer aussi `(project "<nom>"` dans chaque instance de chaque
  `.kicad_sch`, sinon les références (R1, C2…) sont perdues.

***

## Ce que le skill ajoute à chaque projet

### Les fichiers

| Fichier | Origine | Rôle |
|---|---|---|
| `.github/workflows/ci.yaml` | overlay | CI KiBot KiCad 10 (détail dans [La CI KiBot](#la-ci-kibot)) |
| `kibot_yaml/kibot_main.yaml` | overlay | Sorties KiBot et `definitions:` remplies (tableau ci-dessous) |
| `kibot_yaml/kibot_globals.yaml` | overlay | Couleurs de vernis et de sérigraphie nommées (`red` / `white`) pour les notes de fabrication, filtres d'avertissements KiBot |
| `kibot_yaml/kibot_pre_set_text_variables.yaml` | overlay | Variables de texte écrites par la CI, avec la marche à suivre pour ajouter une colonne de version à la page Revision History après un tag |
| `kibot_yaml/` (autres fichiers) | KDT | Le reste de la configuration KiBot du template |
| `kibot_resources/scripts/get_changelog.py` | overlay | Lit le `CHANGELOG.md` en UTF-8 et accepte `## [Unreleased]` sans date (sinon la page Revision History reste vide) |
| `kibot_resources/templates/readme.txt` | overlay | Gabarit du README du projet |
| `kibot_resources/` (autres dossiers) | KDT | Polices, thèmes de couleur, scripts et gabarits du template |
| `Templates/KDT_Template_GIT.kicad_wks` | overlay | Cartouche avec le logo maison (pas de logo posé sur chaque feuille) |
| `Templates/` (autres fichiers) | KDT | Autres cartouches du template |
| `Logos/LOGO.svg` | overlay | Logo de l'en-tête du README, vectoriel (fait par `tools/make_logo_svg.py` à partir du SVG d'origine) |
| `Logos/LOGO.png` | overlay | Le même logo en bitmap, pour la page HTML des résultats KiBot (définition `LOGO`) |
| `Logos/LOGO_INGENIERIE_FRANCE_title_block.png` | overlay | Image du logo intégrée au cartouche |
| `kibot_launch.sh` | KDT | Lancer KiBot en local (Docker) |
| `CONTRIBUTING.md` | overlay | Règles de travail : issues, labels, jalons, preuves, branches, consignes pour un assistant IA |
| `.github/ISSUE_TEMPLATE/` | overlay | Six formulaires d'issues et la page de choix |
| `.github/pull_request_template.md` | overlay | Modèle de PR avec le tableau ERC/DRC avant → après |
| `.github/github_setup.py` | overlay | Crée les labels et les jalons |
| `.gitignore` | overlay | Fichiers à ne pas suivre (détail ci-dessous) |
| `.gitattributes`, `.gitconfig` | overlay | Fichiers STEP en binaire ; filtres qui retirent les dates des sorties générées |
| `.mcp.json` | overlay | Serveur MCP `kicad-mcp-pro` lancé par `uvx`, avec `KICAD_CLI` |
| `<PROJET>.kicad_dru` | `assets/dru/` | Règles du fabricant choisi avec `--fab` |
| `LICENSE` | `assets/` | CERN-OHL-P v2 pour la carte (le MIT du template ne couvre que la configuration KiBot, créditée dans le README) |
| `CHANGELOG.md` | script | Keep a Changelog, section `[Unreleased]` avec Added / Changed / Fixed / Removed |
| `sym-lib-table`, `fp-lib-table` | script | Pointent sur `${KIPRJMOD}/lib/...` |
| `lib/`, `Computations/`, `Images/` | squelette | Bibliothèques du projet, dossiers de calculs et d'images |

### Les définitions KiBot

Dans `kibot_yaml/kibot_main.yaml`, section `definitions:` :

| Définition | Valeur | Remarque |
|---|---|---|
| `PROJECT_NAME` | `--name` | |
| `BOARD_NAME` | `--board` | |
| `COMPANY` | `--company` | |
| `DESIGNER` | `--designer` | |
| `LOGO` | `Logos/LOGO.png` | Logo de la page HTML des résultats (le README, lui, prend `Logos/LOGO.svg`) |
| `GIT_URL` | `https://github.com/<--repo>` | |
| `MPN_FIELD` | `Manufacturer_Part_Number` | Noms des champs des symboles (style SamacSys). Sans eux, les colonnes MPN de la BOM restent vides. |
| `MAN_FIELD` | `Manufacturer_Name` | |

Les sorties vont dans `Reports/`, `Schematic/`, `Manufacturing/Assembly/`,
`Manufacturing/Fabrication/` (dont `Gerbers/` et `Drill Tables/`), `Testing/Testpoints/`,
`Images/`, `HTML/`, `KiRI/` et `3D/`.

### Les filtres git (`.gitconfig`)

Ils retirent les dates des sorties générées, pour que chaque passage de la CI ne crée pas un diff
sur tous les fichiers :

| Filtre | Ce qu'il neutralise |
|---|---|
| `bom_csv`, `bom_html` | la ligne « BoM Date » des BOM CSV et HTML |
| `gerber` | `%TF.CreationDate` et la ligne « Created by KiCad » des Gerbers |
| `gbrjob` | `CreationDate` du fichier `.gbrjob` |
| `xml` | les balises `<date>` de la netlist XML |
| `kicad_pcb_f` | la version exacte de pcbnew dans `(host pcbnew …)` |
| `net_filter` | `(date "…")` des netlists |

Ils sont **inactifs** tant qu'on n'a pas lancé, une fois par clone :

```bash
git config --local include.path ../.gitconfig
```

### Ce que le `.gitignore` écarte

<details>
<summary>Liste complète</summary>

| Groupe | Motifs |
|---|---|
| Sauvegardes KiCad | `*-backups`, `#auto_saved_files#`, `_autosave-*`, `*.lck`, `*.bak`, `*.kicad_*-bak`, `fp-info-cache`, `*.ini` |
| Fichiers temporaires de KiBot | `kibot_*.kicad_pcb`, `kibot_*.kicad_dru`, `kibot_*.kicad_prl`, `kibot_*.kicad_pro` |
| Historique local et caches | `.history/`, `.spinrender/`, `.*.spinrender-src*`, `_archive/`, `3DxService.log`, `3DxWare/`, `~$*`, `*Zone.Identifier` |
| Export STEP local sans nom | `/.step` (la CI produit `3D/*.step`) |
| Sorties du plugin Fabrication Toolkit | `bom/`, `plots/`, `production/`, `fabrication-toolkit-options.json` |
| Restes des téléchargements Component Search Engine | `lib/**/How_To_Use_Models.pdf`, `lib/**/*.epw`, `*.lib`, `*.mod`, `*.dcm`, `version.bin` |

</details>

### Le gabarit du README

`kibot_resources/templates/readme.txt` donne au README de chaque projet ces sections, dans cet ordre :

1. En-tête centré : logo (`Logos/LOGO.svg`), titre `${PROJECT_NAME} – ${BOARD_NAME}`, phrase (`--tagline`), nom de la
   société (`--company`) lié à son site (`--website`), badges CI / licence / KiCad 10 / statut,
   rendus 3D en biais (dessus et dessous), animation 3D (en commentaire tant qu'elle n'existe pas), dans les vraies couleurs de la carte.
2. **OVERVIEW** : ce que fait la carte, où elle se place dans le système.
3. **STATUS** : tableau zone / état, comptes ERC/DRC.
4. **SPECIFICATIONS** : électriques, budget de puissance, physiques (les dimensions viennent de KiBot).
5. **SCHEMATIC ARCHITECTURE** : tableau feuille / description.
6. **DESIGN REVIEW** : points trouvés, marqués **Fixed** une fois corrigés.
7. **SIMULATION** : à ajouter quand des simulations existent.
8. **STARTUP SEQUENCE** : étape, rail, source, temps à 90 %.
9. **HOW TO USE** : prérequis, génération locale, tableau des variantes.
10. **REPOSITORY CONTENT**, **DIRECTORY STRUCTURE**, **DEVELOPMENT WORKFLOW**, **CHANGELOG**, **LICENSE**.

Règles d'écriture : en anglais, phrases courtes, chaque valeur vérifiée dans la netlist, ce qui est
supposé écrit comme tel. Le README est **régénéré à chaque passage de la CI** : on modifie le
gabarit, jamais `README.md`.

### Bibliothèques autonomes

Tout ce que la carte utilise est dans le dépôt, pour qu'un clone neuf s'ouvre complet :

- `lib/lib_sym/<PROJET>.kicad_sym` (une seule bibliothèque de symboles), `lib/lib_fp/<PROJET>.pretty`,
  `lib/3d_models/`.
- `sym-lib-table` et `fp-lib-table` pointent sur `${KIPRJMOD}/lib/...`. Aucun chemin 3D absolu :
  `${KIPRJMOD}/lib/3d_models/<fichier>.step`.
- Composant SamacSys / Component Search Engine (`LIB_<pièce>.zip`) : extraire dans un dossier
  temporaire, `kicad-cli sym upgrade` et `kicad-cli fp upgrade <in.pretty> -o <out.pretty>` (le
  dossier de sortie ne doit pas exister), pointer le champ Footprint du symbole sur
  `<PROJET>:<empreinte>` et le modèle 3D sur `${KIPRJMOD}/lib/3d_models/...`, puis ajouter le
  symbole à la bibliothèque unique.
- Une empreinte modifiée sur la carte est ré-enregistrée dans `lib/`, sinon le DRC signale
  `lib_footprint_mismatch`.
- Champs BOM sur chaque composant monté : `Manufacturer_Name`, `Manufacturer_Part_Number`.
- KiBot lit la virgule comme séparateur de milliers : « 36,5k » et « 365k » se mélangent. Écrire
  les valeurs avec un point.

### Les règles des fabricants

| Règle | `jlcpcb-4l` | `pcbway-6l-2oz` |
|---|---|---|
| Carte visée | JLCPCB 4 couches, 1 oz dehors / 0,5 oz dedans, FR-4 1,6 mm (JLC04161H-7628) | PCBWay 6 couches, 2 oz dehors / 1 oz dedans |
| Piste et isolement, couches externes | 0,1 mm | 0,2 mm |
| Piste et isolement, couches internes | 0,09 mm | 0,2 mm |
| Perçage | 0,15 à 6,3 mm | 0,15 à 6,3 mm |
| Via (trou / diamètre) | 0,15 / 0,25 mm | 0,25 / 0,55 mm |
| Cuivre ↔ bord de carte | 0,2 mm (0 pour les pastilles de H1 à H4) | 0,3 mm (pistes) |
| Texte de sérigraphie | hauteur ≥ 1,0 mm, trait ≥ 0,15 mm | hauteur ≥ 0,8 mm, trait ≥ 0,15 mm |
| Pastille ↔ sérigraphie | 0,15 mm | 0,15 mm |
| Courtyards | TP et fiducials (`TP*`, `FID*`) peuvent chevaucher les autres courtyards | TP et fiducials (`TP*`, `FM*`) idem |

Pour un autre fabricant : voir [Ajouter un fabricant](#ajouter-un-fabricant).

***

## La CI KiBot

Le fichier `.github/workflows/ci.yaml` lance KiBot dans l'action `INTI-CMNB/KiBot@v2_dk10`
(KiCad 10). Les étapes pour KiCad 8 et 9 restent dans le fichier ; `kicad_version: 10` choisit
celles qui tournent, et KiCad 9 et 10 utilisent le groupe de sorties `all_group_k9`.

### Quand elle tourne

- À chaque push sur `dev` ou `main`, sauf si le push ne touche que des fichiers `*.md`
  (filtre `paths-ignore`).
- À chaque tag `X.Y.Z` (chiffres seulement, sans « v »).
- À la main : `gh workflow run CI --ref dev` (déclencheur `workflow_dispatch`).
- Elle ne génère rien quand le message du dernier commit contient « Merge pull request » (sauf sur un tag).

Le push qui crée le dépôt, et celui d'une branche identique à `main`, ne lancent pas la CI :
lancer le premier passage à la main.

### Les variantes

La variante se choisit avec `kibot_variant` dans `ci.yaml`.

| Variante | Quand | Ce que KiBot produit | ERC / DRC |
|---|---|---|---|
| `DRAFT` | Tant que le PCB n'a pas de contour (départ de `new_project.py`) | README, netlist, schéma PDF, BOM CSV et HTML | non lancés |
| `PRELIMINARY` | Dès que le PCB a un contour (départ d'un projet `--existing`) | Tout : netlist, BOM (CSV, HTML, iBOM interactive), STEP, Gerbers, ODB++, perçages, tables, notes de fabrication et d'assemblage, rendus 3D, positions, PDF, README, KiRI | non lancés |
| `CHECKED` | Dès que ERC et DRC sont à 0 | Tout | lancés et bloquants |
| `RELEASED` | Automatique sur un tag `X.Y.Z` poussé sur `main` | Tout, plus la release GitHub | lancés et bloquants |

### Ce qu'elle fait, dans l'ordre

1. Récupère le dépôt avec tout l'historique.
2. Sur un tag : récupère `main`, extrait les notes de version, transforme `[Unreleased]` du
   `CHANGELOG.md` en version datée et pousse ce commit « Update CHANGELOG » sur `main`.
3. Met en cache les modèles 3D.
4. Calcule la révision : le tag sur un tag, sinon `<dernier tag>+ (Unreleased)`. Choisit le groupe
   de sorties et les étapes à sauter selon la variante.
5. Génère les notes (toutes les variantes sauf `DRAFT`), ou seulement le README (`DRAFT`).
6. Génère les sorties.
7. Annule les modifications que KiBot a faites aux `.kicad_pcb` et supprime ses fichiers temporaires.
8. Commite les sorties : « Update Outputs » sur la branche (ou « Update Outputs (release) »
   fusionné dans `main` sur un tag).
9. Stocke les journaux en artefacts : `log_file` (`kibot_run.log`), `log_file_notes` ou `log_file_readme`.
10. Sur un tag : publie la release avec `Schematic/*.pdf`, `Manufacturing/Assembly/*`,
    `Manufacturing/Fabrication/*.pdf|*.zip|*.txt`, `3D/*.step` et `Testing/Testpoints/*.csv`.

### Les règles à suivre

- La CI ajoute un commit « Update Outputs » sur chaque branche : **`git pull` avant de retoucher
  le projet**.
- Ne jamais modifier les sorties générées à la main.
- **Ne pas commander avec les Gerbers de la CI** si la sérigraphie utilise Airborne ou Arial Black :
  la CI n'a pas ces polices et redessine les textes avec une autre (voir [Les polices](#les-polices)).
- En cas d'erreur KiBot : télécharger l'artefact `log_file`, lire `kibot_run.log` et simplifier
  l'élément en cause.

***

## Le process GitHub

Le détail est dans le `CONTRIBUTING.md` copié dans chaque projet et dans
[`github-process.md`](skills/kicad-kibot/references/github-process.md).

### Mise en place (une fois, quand on a demandé de créer le dépôt)

```bash
gh repo create <compte>/<PROJET> --private --source <dossier> --push     # ou --public si demandé
git push -u origin dev
python -I .github/github_setup.py --dry-run      # montre ce qui changerait
python -I .github/github_setup.py                # applique
```

`github_setup.py` crée ou met à jour les labels et les jalons. On peut le relancer : rien n'est
dupliqué. Il remplace les labels GitHub par défaut `enhancement` et `invalid`, et ne les supprime
que si aucune issue ni PR ne les porte. Options : `--dry-run`, `--repo propriétaire/nom`.

<details>
<summary>Les 22 labels</summary>

| Groupe | Label | Sens |
|---|---|---|
| Type | `bug` | Quelque chose est faux : schéma, PCB, BOM, fichiers ou CI |
| Type | `vérification` | À vérifier : peut se révéler correct |
| Type | `décision` | Demande une décision du responsable du projet |
| Type | `idée` | Amélioration proposée, pas indispensable |
| Type | `question` | Demande d'information, pas de travail prévu |
| Priorité | `P0` | Bloquant : empêche d'atteindre le jalon |
| Priorité | `P1` | Important : à faire dans le jalon |
| Priorité | `P2` | Non bloquant : quand il y a le temps |
| Partie | `schéma` | Schéma KiCad : symboles, valeurs, connexions |
| Partie | `pcb` | Placement, routage, plans de cuivre, sérigraphie |
| Partie | `fabrication` | BOM, Gerbers, fichier de placement, commande |
| Partie | `mise-en-route` | Première mise sous tension et essais d'une carte reçue |
| Partie | `mesures` | Justesse, bruit, bande passante, chauffe, mesurés sur la carte |
| Partie | `simulation` | LTspice, openEMS, modèle thermique |
| Partie | `ci` | KiBot, GitHub Actions, sorties générées |
| Partie | `documentation` | README, guides, notes de conception |
| Suivi | `à-trier` | Nouvelle : type, priorité et jalon pas encore posés |
| Suivi | `rev-b` | Pour la prochaine révision de la carte |
| Suivi | `duplicate` | Déjà signalé : fermer avec le lien vers l'issue d'origine |
| Suivi | `wontfix` | Ne sera pas fait : la raison est dans le dernier commentaire |
| Suivi | `good first issue` | Bon point d'entrée pour un nouveau venu |
| Suivi | `help wanted` | Un coup de main est le bienvenu |

</details>

**Les jalons**, du plus urgent au plus lointain :

| Jalon | Contenu |
|---|---|
| Rev A : prête à commander | Tout ce qu'il faut corriger, vérifier ou décider avant de commander (ERC, DRC, parité, BOM, fichiers de fabrication) |
| Rev A : mise en route | Inspection, première mise sous tension limitée en courant, rails, puis essai de chaque fonction |
| Rev A : validation | Chaque fonction mesurée contre la spécification |
| Rev B | Corrections et améliorations pour la révision suivante |

Ensuite : une issue **#1 Sommaire** épinglée, qui liste chaque issue sous son jalon avec une case
à cocher, et chaque issue rattachée comme sous-issue de #1. Les formulaires d'issues n'apparaissent
sur GitHub qu'une fois sur `main`.

### Les formulaires d'issues

| Formulaire | Pour | Labels posés |
|---|---|---|
| 🐞 Problème sur la carte | Quelque chose est faux dans le schéma, le PCB, la BOM, les fichiers de fabrication ou la CI | `bug`, `à-trier` |
| 🔍 Point à vérifier | Un doute qui peut se révéler correct | `vérification`, `à-trier` |
| 🔬 Carte reçue : défaut ou mesure | Un résultat de mise en route ou de mesure sur une vraie carte | `mise-en-route`, `à-trier` |
| ❓ Décision à prendre | Un choix qui revient au responsable du projet | `décision`, `à-trier` |
| 💡 Idée ou amélioration | Utile mais pas indispensable | `idée`, `à-trier` |
| 🧩 Tâche | Un travail qui n'est pas un défaut (générer, commander, écrire une procédure) | `à-trier` |

Les issues vides sont désactivées. La page de choix renvoie vers l'issue #1 et vers `CONTRIBUTING.md`.

### Écrire une issue

- Titre : `Zone : ce qui ne va pas`. Une issue = un problème qu'on ferme d'un coup.
- Corps : **Constat** / **À faire** (une case par action) / **Terminé quand**, avec la preuve et son niveau.
- Une issue est triée quand elle a un type, au moins une partie, une priorité, un jalon et une ligne dans #1.
- Commentaire de fin d'étape, toujours : `**Fait** : … / **Preuve** : … / **Reste** : … / **Suite** : …`

**Niveaux de preuve**, du plus fort au plus faible :

| Niveau | Veut dire |
|---|---|
| **MESURÉ** | Vu sur une vraie carte, avec l'appareil et les conditions |
| **DRC-ERC** | Trouvé ou vérifié par `kicad-cli` (ou KiCad) sur un commit donné |
| **FICHE TECHNIQUE** | Lu dans la fiche du fabricant, page et tableau cités |
| **SIMULATION** | LTspice, openEMS ou modèle thermique du dossier `Simulation/` |
| **À VÉRIFIER** | Un doute, rien de prouvé |

### Branches, PR et commits

- `main` : état stable. `dev` : intégration.
- Une branche par issue depuis `dev` à jour : `fix/N-sujet`, `feature/N-sujet`, `docs/N-sujet`.
- PR en brouillon vers `dev` dès le premier commit : `gh pr create --draft --base dev`. Le modèle
  demande `Issue : #N`, ce qui change, le niveau de preuve, le tableau ERC/DRC avant → après et
  quatre cases (aucun nouveau défaut, routage touché seulement où l'issue le demande, ligne de
  CHANGELOG, commentaire de fin d'étape).
- Commits à l'impératif en anglais, issue citée (`Route the status LED anodes (#2)`), corps qui dit
  pourquoi et ce qui a été vérifié.
- Un mot-clé de fermeture dans une PR vers `dev` ne ferme rien : fermer l'issue à la main
  (commentaire Fait / Preuve, lien vers la PR) et la cocher dans #1.
- Une seule personne à la fois sur un `.kicad_pcb` ou une feuille : ces fichiers ne se fusionnent pas.
- **PR empilées** (fix/6 basée sur fix/5…) : fusions locales `--no-ff` dans `dev`, dans l'ordre,
  une par PR (« Merge PR #13: … »). **Avant** de pousser, `gh pr edit N --base dev` sur chaque PR
  empilée, sinon elles restent ouvertes. GitHub marque alors toutes les PR fusionnées au push.

### Pousser (« push sur github »)

« push » veut dire que le travail finit sur **`main`**, pas seulement sur `dev`. La CI ajoute un
commit « Update Outputs » sur chaque branche, d'où cette routine :

```bash
git fetch
git pull --ff-only origin dev     # annuler d'abord une réécriture locale du .kicad_pro par KiCad (GIT_HASH_*)
git commit …
git merge -s ours origin/main -m "Merge origin/main into dev (keep dev's generated outputs)"
git push origin dev
git merge-base --is-ancestor origin/main dev && git push origin dev:main
```

- Jamais de force push. Jamais de tag sans demande.
- Gros fichiers non suivis (vidéos de plusieurs dizaines de Mo) : demander avant de les ajouter à l'historique.

***

## Les scripts

Ils sont dans `skills/kicad-kibot/scripts/` (dans `~/.claude/skills/kicad-kibot/scripts/` une fois
installés). Ils demandent Python 3.10 ou plus et se lancent avec `python -I`. Chacun affiche son
aide avec `--help`.

### `new_project.py`

Voir [Démarrer un nouveau projet](#démarrer-un-nouveau-projet) et
[Mettre un projet existant au standard](#mettre-un-projet-existant-au-standard).

Messages d'arrêt possibles :

| Message | Cause |
|---|---|
| `--name: letters, digits, _ and - only` | Caractère interdit dans `--name` |
| `sheet name '…': letters, digits, spaces and . , + - _ only` | Caractère interdit dans `--main-sheet` ou `--frontend-sheet` |
| `… is not empty (use --existing …)` | Le dossier de destination contient déjà des fichiers |
| `…: no .kicad_pro here (drop --existing …)` | `--existing` sur un dossier sans projet KiCad |
| `placeholders left in [...]` | Un marqueur `__MOT__` n'a pas été remplacé (squelette modifié à la main) |
| `ci.yaml: kibot_variant line not found` / `readme.txt: 3D render block not found` | L'overlay a été modifié et le script ne retrouve plus le texte à remplacer |
| `git … failed` | Clone du template impossible (réseau, `--kdt-ref` inconnu) ou erreur git locale |

### `sch_style.py`

Contrôle et pose le style maison sur une feuille `.kicad_sch`. Les commandes d'écriture ne
touchent jamais au fichier d'entrée, sauf avec `--in-place` ; elles gardent les fins de ligne
(CRLF ou LF) et donnent un nouvel uuid à chaque élément ajouté.

| Commande | Rôle |
|---|---|
| `palette` | Imprime la palette et l'usage de chaque couleur |
| `audit FEUILLE...` | Contrôle les feuilles, une ligne par écart ou `OK` ; code de sortie 1 s'il y a un écart |
| `scaffold FEUILLE -o SORTIE` | Pose la colonne de notes et le panneau TEST POINTS, passe la feuille en A3 |
| `band FEUILLE -o SORTIE --x --y --w --text "…" [--kind block]` | Ajoute un bandeau |
| `tab FEUILLE -o SORTIE --x --y1 --y2 --label "<VOIE>" [--caption "…"]` | Ajoute un onglet vertical de voie répétée |

**Ce que vérifie `audit`** :

- le format est A3 ;
- la feuille a un titre `${TITLE}` (ou `${SHEET_NAME_1}` sur la page de garde) ;
- chaque fond de text_box est une couleur de la palette ou des pages de documentation ;
- les polices sont Arial ou Times New Roman ;
- les bandeaux (text_box de 6,35 mm de haut) sont en majuscules ;
- sur une feuille fonctionnelle, les cinq panneaux existent : DESCRIPTION, DESIGN NOTE,
  LAYOUT NOTE, CALCULS & BUDGET (ou CALCULATIONS & BUDGET), TEST POINTS ;
- les feuilles contrôlées ensemble sont toutes dans la même langue.

Les pages de documentation (nom contenant `block diagram`, `project architecture`,
`power - sequencing`, `revision history`, et la page de garde) ne demandent pas les cinq panneaux.

**Options de `scaffold`** :

| Option | Défaut | Rôle |
|---|---|---|
| `-o SORTIE` / `--in-place` | l'un des deux obligatoire | Fichier écrit |
| `--x`, `--y`, `--w` | 270.51, 39.37, 102.87 | Position et largeur de la colonne de notes (mm) |
| `--topic` | `SUJET` (`TOPIC` en anglais) | Suffixe du bandeau `DESIGN NOTE · SUJET` |
| `--lang` | `fr` | Langue des bandeaux et des textes à remplir : `fr` ou `en` |
| `--block "…"` | — | Ajoute aussi un bandeau rouge de bloc sur toute la largeur de la zone des circuits |
| `--frame` | — | Ajoute aussi le cadre gris de la zone des circuits |
| `--no-tp` | — | Ne pose pas le panneau TEST POINTS |
| `--keep-paper` | — | Garde le format de la feuille au lieu de passer en A3 |
| `--force` | — | Ajoute un jeu de panneaux même si la feuille a déjà un panneau DESCRIPTION |

Les corps des panneaux font 26 mm (DESCRIPTION), 27,5 mm (DESIGN NOTE), 24 mm (LAYOUT NOTE) et
40 mm (CALCULS & BUDGET), séparés de 1,27 mm, avec des textes « À remplir ». Le panneau TEST POINTS
est posé à x 45.72, y 243, largeur 172.72, corps 35.65 mm.

**`band`** : `--kind` prend une clé de la palette : `block`, `description`, `design`, `layout`,
`calc`, `tp`, `host_seq`, `legend`, `external`, `arch_conn`, `arch_afe`, `arch_daq`, `arch_power`.

**`tab`** : rectangle rouge de 5,07 mm de large entre `--y1` et `--y2`, nom en Arial 2 gras blanc
tourné à 90°, légende grise facultative en bas à gauche de la voie.

Exemple :

```bash
python -I sch_style.py scaffold "<Feuille>.kicad_sch" -o /tmp/feuille.kicad_sch \
    --topic "<SUJET>" --block "<FONCTION>   ·   <REF> <PIÈCE>, <caractéristique>" --frame
python -I sch_style.py audit *.kicad_sch
```

### `sch_preview.py`

```bash
python -I sch_preview.py PROJET SORTIE [--dpi 70] [--pages 4,5] [--words]
```

1. Copie le projet dans un dossier temporaire : feuilles, `.kicad_pro`, `.kicad_prl`, tables de
   bibliothèques, `Templates/`, `Logos/`, `lib/`, `kibot_resources/fonts/`.
2. Exporte le schéma en PDF avec `kicad-cli sch export pdf`.
3. Rend chaque page demandée en PNG avec PyMuPDF.

Sorties dans `SORTIE` : `page_NN.png`, `sheets.pdf`, et avec `--words` un `words_pNN.txt` par
page (une ligne par mot : `x0  y0  x1  y1  mot` en mm, séparés par des tabulations) pour trouver
les textes qui débordent ou se chevauchent. Le projet d'origine n'est jamais touché. Le dossier
doit contenir un seul `.kicad_pro`.

### `kicad_check.py`

```bash
python -I kicad_check.py PROJET                          # affiche les comptes
python -I kicad_check.py PROJET --save avant.json        # garde une référence
python -I kicad_check.py COPIE --compare avant.json      # compare
```

| Option | Rôle |
|---|---|
| `--save FICHIER` | Enregistre les comptes en JSON |
| `--compare FICHIER` | Compare avec une référence ; code de sortie 1 si un élément apparaît |
| `--all-track-errors` | Signale toutes les erreurs de piste ; à utiliser dès que des remplissages de zones changent |
| `--no-erc`, `--no-drc` | Saute l'ERC ou le DRC |

Le script lance `kicad-cli sch erc --severity-all` et `kicad-cli pcb drc --schematic-parity
--severity-all`, puis compte par `sévérité:type`, plus les non-connectés et les écarts de parité.
Forme de la sortie (valeurs d'exemple) :

```
ERC: 0 errors, 0 warnings
DRC: 0 errors, 2 warnings, 0 unconnected, 0 parity
       2  warning:silk_overlap

compared with avant.json (before -> after):
    drc warning:silk_overlap: 3 -> 2
no new item
```

La règle : comparer la copie modifiée avec **la même référence** prise sur les fichiers
d'origine. Aucun type nouveau, aucun non-connecté ni écart de parité en plus.

### `pcb_blocs.py`

```bash
python -I pcb_blocs.py diff AVANT.kicad_pcb APRES.kicad_pcb
python -I pcb_blocs.py coller ORIGINAL.kicad_pcb COPIE.kicad_pcb SORTIE.kicad_pcb --couches F.SilkS [--pieces L1,C31]
```

`diff` compte les blocs retirés, ajoutés et modifiés. `coller` ne prend dans la copie que les dessins des couches
données et les pièces nommées ; le reste du texte d'origine ne bouge pas, fins de ligne comprises.

### `serigraphie.py` (avec le Python de KiCad)

```bash
python serigraphie.py cartouche COPIE.kicad_pcb --nom OPEN --nom WEIGHT --ligne AD7190 --ligne V2.0 --x 159.75 --y 82.2 --largeur 11.6
python serigraphie.py controle CARTE.kicad_pcb [--groupe "Nom carte"]
```

Remplace le groupe « Nom carte » d'une copie par un cartouche dessiné, et signale les collisions avec les pastilles,
les pièces, les autres textes et le bord. Code 1 s'il y en a une.

### `fabrication.py`

```bash
python -I fabrication.py PROJET SORTIE [--pieces TABLE.csv] [--sans Y2,C24] [--compare ANCIEN.zip]
```

Fichiers de commande JLCPCB, voir [`fabrication.md`](skills/kicad-kibot/references/fabrication.md). Rien n'est écrit
dans le projet. Code 1 et `DO NOT ORDER` si quelque chose manque.

### `avant_push.py`

```bash
git fetch && python -I avant_push.py PROJET
```

Lit les fichiers qui vont partir et s'arrête (code 1) si la CI effacerait des lignes du README, si un chemin personnel
ou une clé s'y trouve, ou si la branche distante a des commits faits à la main.

### `parcours.py`

```bash
python -I parcours.py PROJET --init [--start 5]          # crée PARCOURS.md
python -I parcours.py PROJET                             # où en est la carte
python -I parcours.py PROJET --done 5 --note "preuve"    # ferme une étape
python -I parcours.py PROJET --reopen 4 --note "raison"  # la rouvre, avec les suivantes déjà fermées
```

Les dix étapes sont décrites dans [`parcours.md`](skills/kicad-kibot/references/parcours.md).

### `marche.py`

```
python -I marche.py PROJET --init                  # crée Certification/ : profil, pièces, documents à remplir
python -I marche.py PROJET --verrou conception     # code 1 tant que le verrou est fermé
python -I marche.py PROJET --preuve chaleur --nature simulation --fichier SORTIE/chaleur.json
```

Aucune option ne force un contrôle. Une preuve est liée au cuivre, aux pièces et aux réglages de simulation : elle est périmée dès que
l'un d'eux change. Détail et textes européens : [`mise-sur-le-marche.md`](skills/kicad-kibot/references/mise-sur-le-marche.md).
`amdec.py PROJET --init`, puis `--pdf` : modes de panne de chaque pièce et étude de risques, dans un PDF daté que le fabricant signe.
Tests : `python tools/test_marche.py`.

### `revue.py`

```bash
python -I revue.py PROJET SORTIE [--only emc,thermal] [--spice] [--market eu]
python -I revue.py COPIE SORTIE2 --compare SORTIE/revue.json
```

Écrit `revue.md` (à lire), `revue.json` (à comparer) et le rapport brut de chaque analyseur dans
`SORTIE`, jamais dans le projet. Code 1 si la comparaison trouve un nouvel élément, 2 si une analyse
n'a pas pu se faire. Les constats sont des pistes à vérifier :
[`revue-cem.md`](skills/kicad-kibot/references/revue-cem.md) dit comment les trier.

### Les six simulations

```bash
cp assets/simulation.example.json PROJET/Simulation/simulation.json    # puis mettre les valeurs de la carte
python -I sim_mesure.py PROJET SORTIE
python -I sim_alim.py PROJET SORTIE [--only convertisseurs,ldo,filtres,schemas]
python -I sim_chaleur.py PROJET SORTIE
python -I sim_circuit.py PROJET SORTIE [--only branchement,esd,ondulation,bus]
python -I sim_champ.py --autotest SORTIE          # openEMS donne-t-il la bonne réponse sur ce PC ?
python -I sim_champ.py PROJET SORTIE --check      # maillage et branchements, sans simuler
python -I sim_champ.py PROJET SORTIE              # 10 à 30 min par source
python -I sim_rayonnement.py PROJET SORTIE        # 5 à 10 min par source
```

Elles ne font que lire le projet et sortent en code 1 si une limite est dépassée. Le fichier de
valeurs et les limites de chaque calcul sont décrits dans
[`simulations.md`](skills/kicad-kibot/references/simulations.md).

### `tools/make_skeleton.py` (dans le dépôt seulement)

Refait `assets/skeleton/` à partir d'un projet vide au style maison. Voir
[Changer le squelette](#changer-le-squelette).

***

## Le style du schéma

Résumé de [`schema-style.md`](skills/kicad-kibot/references/schema-style.md), qui donne toutes les
cotes. Les règles ne dépendent pas de la carte : elles valent pour toute feuille, quel que soit le
circuit dessiné.

> **Comment lire les images de cette partie.** Elles sont tirées d'une carte terminée, prise comme
> exemple, pour montrer chaque élément rempli. Ce qui compte est l'élément et son rôle, pas le
> circuit de l'exemple. Chaque élément expliqué porte une **pastille noire numérotée** (et un cadre
> noir quand il faut le délimiter) ; le tableau sous l'image dit ce qu'est l'élément et à quoi il
> sert. La carte d'exemple a ses notes en anglais ; les noms français des bandeaux sont dans
> [Les deux langues](#les-deux-langues). Les images sont refaites par
> [`tools/make_doc_images.py`](#refaire-les-images-du-readme).

### La grammaire commune

| Élément | Style |
|---|---|
| Format | **A3 pour toutes les feuilles** (420 × 297 mm) |
| Titre de page | text_box `[${#}] ${TITLE}`, Times New Roman 8 gras, rouge `162 22 34`, sans fond, centré en haut (y 20.32) |
| Cartouche | `Templates/KDT_Template_GIT.kicad_wks` avec le logo maison. Jamais de logo posé sur la feuille. Les références (fiches techniques, notes d'application) vont dans les *Comments* du cartouche ou en texte Arial 1.27 |
| Bandeau | text_box de **6,35 mm** de haut, fond plein, texte **Arial 1.8 gras blanc**, justifié à gauche, marges 1.6, sans contour, en **MAJUSCULES** |
| Corps de panneau | text_box collé sous son bandeau, même largeur, **Arial 1.27 noir**, `justify left top`, marges 1.3525, fond clair de la même famille |
| Écart entre panneaux | 1,27 mm |
| Police | Arial pour tout le contenu, Times New Roman réservé aux titres du template KDT |
| Séparateur dans un titre | `   ·   ` (trois espaces, point médian, trois espaces) |

### Les deux langues

Une carte est entièrement en français (par défaut) ou entièrement en anglais simplifié ASD-STE100.
`sch_style.py audit` accepte les deux et signale un mélange. Passer une carte d'une langue à l'autre
est un changement à part, montré avant/après : la longueur des textes change, donc la hauteur des
panneaux aussi.

| Français | Anglais |
|---|---|
| `DESCRIPTION`, `DESIGN NOTE · SUJET`, `LAYOUT NOTE`, `TEST POINTS` | les mêmes, sujet en anglais |
| `CALCULS & BUDGET` | `CALCULATIONS & BUDGET` |
| `SCHÉMA BLOC   ·   …` | `BLOCK DIAGRAM   ·   …` |
| `SPÉCIFICATIONS CIBLES` | `TARGET SPECIFICATIONS` |
| `SÉQUENCE DES RAILS` | `RAIL SEQUENCE` |
| `DESIGN NOTE · SEUILS DE DÉMARRAGE` | `DESIGN NOTE · START-UP THRESHOLDS` |
| `CHRONOLOGIE DU DÉMARRAGE (ÉCHELLE LOG)` | `START-UP TIMELINE (LOG SCALE)` |
| `SÉQUENCE CÔTÉ HÔTE (RECOMMANDÉE)` | `HOST SEQUENCE (RECOMMENDED)` |

La page Project Architecture et les cartes de la page de garde sont en anglais dans les deux cas.

### La palette

| Rôle | Bandeau (RGB) | Bandeau (hex) | Corps (RGB) |
|---|---|---|---|
| Bloc fonctionnel, titre de section, onglet de voie | `162 22 34` | `#A21622` | — |
| DESCRIPTION | `0 105 120` | `#006978` | `230 243 245` |
| DESIGN NOTE · SUJET | `205 100 0` | `#CD6400` | `253 241 226` |
| LAYOUT NOTE | `0 82 165` | `#0052A5` | `228 238 250` |
| CALCULS & BUDGET | `46 125 50` | `#2E7D32` | `232 245 233` |
| TEST POINTS | `106 27 154` | `#6A1B9A` | `243 232 246`, texte `110 90 120` |
| SÉQUENCE CÔTÉ HÔTE (Power - Sequencing) | `55 71 79` | `#37474F` | `236 239 241` |
| LEGEND, DOCUMENT INDEX | `70 70 70` | `#464646` | — |
| Ligne d'en-tête d'un tableau, numéros de broches | — | — | `235 235 235` |

Autres couleurs : cadre de la zone des circuits `200 200 200` trait 1 ; légende grise sous une voie
`105 105 105` ; encadré d'alerte à contour rouge `255 0 0` trait 0.8 sur fond blanc, posé à côté du
composant concerné. `sch_style.py palette` imprime la liste complète.

Le rouge des titres et des bandeaux (`162 22 34`) et celui du vernis (`#A0141CF0`, soit 160 20 28)
sont la même couleur d'identité. Le rouge vif `255 0 0` ne sert qu'aux alertes.

<p align="center">
  <img alt="Palette du schéma : bandeaux et corps de panneau" src="docs/images/palette-schema.png" width="80%">
  <br><sub>À gauche le bandeau (texte blanc), au milieu le corps du panneau qui va dessous, à droite les valeurs RGB.
  Le corps du panneau TEST POINTS a un texte gris violet (<code>110 90 120</code>) au lieu du noir.</sub>
</p>

### La feuille fonctionnelle

Les pages 4 à 8, et toute feuille de circuit ajoutée, suivent le même plan : les circuits à gauche,
les notes à droite, les points de test en bas, le cartouche en bas à droite. L'exemple est une
feuille d'alimentation.

<p align="center">
  <img alt="Feuille fonctionnelle annotée (exemple)" src="docs/images/anat-feuille-fonction.png" width="100%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Titre de page** `[N] Nom de la feuille` | Numéro et nom de la feuille (`[${#}] ${TITLE}`), Times New Roman gras rouge, centré en haut. C'est le même nom que dans l'index de la page de garde et dans le cartouche. |
| 2 | **Bandeau de bloc** pleine largeur | Nomme le bloc dessiné juste en dessous : `FONCTION   ·   REF PIÈCE, caractéristique`. On sait ce que fait un circuit avant d'avoir lu un seul symbole. |
| 3 | **Deux demi-bandeaux** côte à côte | Deux blocs de même rang, chacun sur 110,49 mm. |
| 4 | **Zone des circuits** | Cadre gris `200 200 200` de x 45.72 à 266.7 mm, y 39.37 à 240.03 mm. Tous les symboles restent dedans ; rien ne déborde sur la colonne de notes. |
| 5 | **Encadré d'alerte** | Contour rouge sur fond blanc, posé à côté du composant concerné, pour une remarque qui surprendrait à la relecture (une empreinte inhabituelle, un choix contre-intuitif). |
| 6 | **DESCRIPTION** (teal) | Ce que fait la feuille, la chaîne complète de l'entrée à la sortie, où vont les sorties, les simulations liées. Toujours en premier. |
| 7 | **DESIGN NOTE · SUJET** (orange) | Une note par sujet, le sujet dans le bandeau. Chaque puce donne un choix, sa raison et sa source. |
| 8 | **LAYOUT NOTE** (bleu) | Les consignes pour le routage du PCB : boucles courtes, Kelvin, plans, découplage au plus près. |
| 9 | **CALCULS & BUDGET** (vert) | Les formules avec les valeurs et les repères du schéma, le résultat avec son unité, le budget de courant, les marges. |
| 10 | **TEST POINTS** (violet) | Une phrase sur la pastille utilisée, puis les symboles TP posés dans le panneau, chacun sur son net. Un TP par rail et par signal utile à la mise en route. |
| 11 | **Cartouche** | Projet, carte, feuille, date, révision, commit… Détail champ par champ dans [Le cartouche](#le-cartouche-champ-par-champ). |

Les cotes du plan :

```
 y 20    [n] Titre (Times 8 rouge)
 y 39.37 ┌─ BANDEAU DE BLOC (rouge) ─────────────┐  DESCRIPTION
         │                                       │  DESIGN NOTE · SUJET (une par sujet)
         │   zone des circuits                   │  LAYOUT NOTE
         │   x 45.72 → 266.7, y 39.37 → 240.03   │  CALCULS & BUDGET
         │   cadre gris 200, trait 1             │  colonne x 270.51, largeur 102.87
         └───────────────────────────────────────┘
 y 243   TEST POINTS (x 45.72, largeur 172.72,      cartouche
         corps 35.65 mm, symboles TP dedans)
```

- **Un bandeau rouge par bloc** au-dessus de son circuit : `FONCTION   ·   REF PIÈCE, caractéristique`.
  Pleine largeur 220.98 mm, ou deux demi-blocs de 110.49 mm côte à côte.
- **Voies répétées** (canaux, phases, entrées…) : un onglet vertical rouge de 5,07 mm sur toute la
  hauteur de la voie, nom tourné à 90°, deux légendes grises en bas à gauche. Toutes les voies
  alignées sur la même grille.
- **Colonne de notes**, dans cet ordre : DESCRIPTION, une ou plusieurs `DESIGN NOTE · SUJET`,
  LAYOUT NOTE, CALCULS & BUDGET. Hauteur ajustée au texte : pas de grand vide, pas de débordement.
- **TEST POINTS** en bas à gauche : une phrase sur le type de pastille (CMS Ø1,5 mm
  `TestPoint_Pad_D1.5mm`, face, hors BOM), puis les symboles TP posés dans le panneau. Un TP par
  rail et par signal utile à la mise en route.

#### Les voies répétées

Quand une feuille dessine plusieurs fois le même circuit (canaux d'entrée, phases, capteurs…),
chaque voie reçoit les mêmes repères, au même endroit. Exemple recadré sur la zone des circuits.

<p align="center">
  <img alt="Voies répétées annotées (exemple)" src="docs/images/anat-voies.png" width="85%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Bandeau de bloc** des voies | Ce que contient chaque voie et combien il y en a : `<CIRCUIT>   ·   N VOIES : <noms>`. |
| 2 | **Demi-bandeau** du bloc voisin | Le second bloc de la page, sur la même ligne. |
| 3 | **Onglets de voie** | Bande rouge verticale de 5,07 mm sur toute la hauteur de la voie, nom tourné à 90°. On voit d'un coup d'œil quelle voie on lit ; les voies sont alignées sur la même grille. Posé par `sch_style.py tab`. |
| 4 | **Légendes grises** | Relient la voie à ses repères (composants de la voie) et à l'entrée qui la lit. |
| 5 | **Label global nommé par fonction** | Le préfixe dit ce que porte le net (`<FONCTION>_<voie>`). Un label global relie les feuilles, un label local ne relie rien d'une feuille à l'autre. |
| 6 | **Label de sortie** | La sortie de la voie, reprise par l'étage suivant et par le point de test du même nom. |
| 7 | **Valeur dans le corps** | La valeur écrite dans le corps de la résistance : elle se lit sans zoomer et ne chevauche pas la référence. |

### Ce qu'on écrit dans les panneaux

Les notes disent *pourquoi* le circuit est ainsi, dans la langue de la carte. Les panneaux ci-dessous
viennent de la feuille d'exemple (en anglais), à taille lisible.

**DESCRIPTION** : ce que fait la feuille, la chaîne complète (`entrée → étage 1 → étage 2 →
sorties`), les sorties et où elles vont, les simulations liées.

<p align="center"><img alt="Panneau DESCRIPTION" src="docs/images/panneau-description.png" width="75%"></p>

**DESIGN NOTE · SUJET** : une puce `•` par décision, avec la raison et la source : broches tirées
haut ou bas, choix de pièce, valeurs, ce qui a été écarté et pourquoi. Une note par sujet ; le
sujet est dans le bandeau.

<p align="center"><img alt="Panneau DESIGN NOTE" src="docs/images/panneau-design-note.png" width="75%"></p>

**LAYOUT NOTE** : boucles à garder courtes (nommées composant par composant), Kelvin, plans,
découplage au plus près, zones à garder libres. C'est ce que lit la personne qui route le PCB.

<p align="center"><img alt="Panneau LAYOUT NOTE" src="docs/images/panneau-layout-note.png" width="75%"></p>

**CALCULS & BUDGET** : un titre de bloc, puis des lignes indentées de trois espaces : formule,
valeurs du schéma avec repères, résultat avec unité (`GRANDEUR = formule = valeurs = résultat unité`) ;
budget courant par rail, pertes, marges ; source citée (simulation, fiche technique).

<p align="center"><img alt="Panneau CALCULS & BUDGET" src="docs/images/panneau-calculs.png" width="75%"></p>

**TEST POINTS** : la phrase du haut dit quelle pastille est utilisée et où (CMS Ø 1,5 mm, face,
hors BOM, une par rail) ; les symboles TP sont posés dans le panneau, chacun sur son net, avec les
`PWR_FLAG` des rails. Une remarque utile à la mise en route peut s'ajouter sous les symboles.

<p align="center"><img alt="Panneau TEST POINTS" src="docs/images/panneau-test-points.png" width="100%"></p>

**Encadré d'alerte** : contour rouge, fond blanc, posé à côté du composant. Il désamorce une
question qu'on se poserait en relisant (« pourquoi cette empreinte ? »).

<p align="center"><img alt="Encadré d'alerte" src="docs/images/encadre-alerte.png" width="60%"></p>

Typographie : vrais symboles `×  →  ≈  ±  µ  Ω  °C  ≥`, espace entre nombre et unité, point
décimal. Les chiffres viennent de la netlist et des simulations, jamais inventés.

### Le cartouche, champ par champ

Le cartouche est le gabarit `Templates/KDT_Template_GIT.kicad_wks`, le même sur toutes les pages.
Il ne se dessine pas : chaque champ est une variable, remplie par la feuille, par
`new_project.py` ou par la CI.

<p align="center">
  <img alt="Cartouche annoté" src="docs/images/anat-cartouche.png" width="100%">
</p>

| N° | Champ | Ce qu'il affiche | D'où vient la valeur |
|---|---|---|---|
| 1 | Logo | Le logo maison | Image du gabarit `.kicad_wks`, forcément en bitmap (un cadre KiCad n'accepte pas de SVG). Jamais de logo posé sur la feuille elle-même |
| 2 | Comments | Les références de la feuille : fiches techniques, notes d'application, section du README | `${COMMENT1}` à `${COMMENT4}`, à remplir dans *Fichier → Mise en page* de chaque feuille |
| 3 | Company | La société | `${COMPANY}` : option `--company`, définition `COMPANY` de `kibot_main.yaml` |
| 4 | Board Name | Le nom de la carte | `${BOARD_NAME}` : option `--board` |
| 5 | Project Name | Le nom du projet | `${PROJECT_NAME}` : option `--name` |
| 6 | Variant | La variante KiBot (`DRAFT`, `PRELIMINARY`, `CHECKED`, `RELEASED`) | `${VARIANT}`, écrite par la CI ; vide dans un export local |
| 7 | Git Hash | Le dernier commit qui a modifié le schéma | `${GIT_HASH_SCH}`, écrit par la CI (`git log -1 --format=%h`) ; vide dans un projet neuf |
| 8 | Sheet Title | Le titre de la feuille | `${TITLE}` : le même que le titre en haut de page |
| 9 | File Name | Le fichier `.kicad_sch` | `${FILENAME}` |
| 10 | Designer | Le concepteur | `${DESIGNER}` : option `--designer` |
| 11 | Date | La date de la feuille | `${ISSUE_DATE}` : *Mise en page* ; `new_project.py` met le jour de la création |
| 12 | Revision | La version | `${REVISION}`, écrite par la CI : le dernier tag, suivi de `+ (Unreleased)` hors d'un tag (`+ (Unreleased)` seul tant qu'aucun tag n'existe) |
| 13 | Sheet Path | La place de la feuille dans la hiérarchie | `${SHEETPATH}` (`/Project Architecture/<Feuille>/`) |
| 14 | Reviewer | Le relecteur | `${COMMENT9}`, à remplir lors d'une revue |
| 15 | Size | Le format | `${PAPER}` : A3 pour toutes les feuilles |
| 16 | Sheet | Le numéro de la page et le nombre de pages | `${#}` of `${##}` |

### Les pages de documentation

Les pages 1, 2, 3, 9 et 10 ne portent pas de circuit : elles expliquent la carte. Chacune a sa
mise en page.

#### Page de garde (page 1)

<p align="center">
  <img alt="Page de garde annotée (exemple)" src="docs/images/anat-garde.png" width="100%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Nom de la carte** | `${BOARD_NAME}` en grand, Times rouge : la première chose qu'on lit. |
| 2 | **Variant** | La variante KiBot du PDF (`${VARIANT}`), remplie par la CI. |
| 3 | **Date et révision** | Date du dernier commit (`${RELEASE_DATE_NUM}`) et révision (`${REVISION}`) : on sait tout de suite de quand date le PDF. |
| 4 | **Index des pages** | Rempli par la CI à partir des titres des feuilles. Les titres courts y tiennent sur une ligne. |
| 5 | **`TOP VIEW`** | Bandeau rouge de 69,85 mm au-dessus du rendu 3D du dessus, posé par KiBot. |
| 6 | **`BOTTOM VIEW`** | Même chose pour le dessous. |
| 7 | **`NOTES`** (teal, 180,34 mm) | Une phrase qui résume la carte, le repère des composants non montés (croix rouge), ce que veut dire chaque variante. |
| 8 | **Date en grand** | `${RELEASE_DATE}`, en gris clair. |
| 9 | **`DESIGN CONSIDERATIONS`** (orange, 170,18 mm) | Bandeau au-dessus d'une rangée de cartes de 30,48 × 20,32 mm, en anglais, Arial 2 : les points à connaître avant d'ouvrir les feuilles. |
| 10 | **Carte DESIGN NOTE** | Fond orange clair `253 241 226`, texte noir : un choix de conception. |
| 11 | **Carte de point critique** | Fond rouge clair `250 232 232`, texte rouge gras : ce qui peut faire rater la carte. |
| 12 | **Carte LAYOUT NOTE** | Fond bleu clair `228 238 250`, texte bleu gras : une consigne de routage. |
| 13 | **Cartouche** | Voir [Le cartouche](#le-cartouche-champ-par-champ). |

#### Block Diagram (page 2)

<p align="center">
  <img alt="Block Diagram annoté (exemple)" src="docs/images/anat-block-diagram.png" width="100%">
</p>

Chaque bloc est un text_box sans contour, texte Arial 2 centré sur trois lignes
`Référence | rôle | valeur clé`. Les blocs sont colorés par famille ; une carte n'utilise que les
familles dont elle a besoin.

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Bandeau `SCHÉMA BLOC · …`** | Rouge, pleine largeur (373,38 mm) : ce que montre le schéma bloc. |
| 2 | **Famille entrée** (violet `122 82 170`) | Connecteurs et chemin d'entrée de la carte (signal ou puissance). |
| 3 | **Chemin de puissance** (`175 67 103`) | Quand la carte fait passer de la puissance : connecteurs et composants de ce chemin. |
| 4 | **Voies analogiques** (bleu `74 153 204`, texte blanc) | Amplificateurs, diviseurs et filtres, avec la valeur clé (gain, coupure à −3 dB). |
| 5 | **Circuit principal / MCU** (vert `26 150 30`, Arial 2,2 gras) | Le circuit qui convertit ou commande : là où arrivent toutes les voies. |
| 6 | **Alimentations** (jaune `255 224 128`, texte noir) | Régulateurs, références, et les rails qu'ils produisent. |
| 7 | **Éléments externes** | Sans fond, contour tireté gris `110 110 110` (carte hôte, appareil branché) : ce qui n'est pas sur la carte. |
| 8 | **`SPÉCIFICATIONS CIBLES`** (teal) | Les valeurs visées : alimentation, plages, bande passante, résolution… |
| 9 | **Titre de section** | Dans la couleur de sa famille. |
| 10 | **Étiquette de liaison** | Ce qui passe sur la flèche : type de liaison, courant, nom du signal. |

#### Project Architecture (page 3)

<p align="center">
  <img alt="Project Architecture annotée (exemple)" src="docs/images/anat-architecture.png" width="100%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Phrase d'aide** | Gris italique sous le titre : « Sheet hierarchy and signal flow. Click a block or its page number to open the sheet. » |
| 2 | **Bandeau de catégorie** | Une colonne par catégorie, bandeau de 66,04 mm : connecteurs `74 155 203`, front-end analogique `21 128 61`, fonction principale `111 84 181`, alimentation `176 64 102`, mécanique et interface hôte `120 120 120`. |
| 3 | **Feuille hiérarchique** | Le nom de la feuille au-dessus, un résumé de 4 à 6 lignes dedans. Dans le PDF, un clic ouvre la page ; dans KiCad, un double-clic entre dans la feuille. |
| 4 | **`Page N`** | En bas à droite du bloc, en brun `100 70 50` : renvoie à la page du PDF. |
| 5 | **Conducteurs de puissance** | Orange épais, avec ce qui y passe. |
| 6 | **Rails** | Magenta, avec le nom du rail et la broche qui le reçoit. |
| 7 | **Signaux analogiques** | Verts, avec leur nombre et leur nature. |
| 8 | **Interface numérique** | Bleu tireté, avec le bus. |
| 9 | **Bloc externe** | Bandeau gris et cadre tireté : la carte hôte, hors de ce projet. |
| 10 | **`LEGEND`** | Une ligne par type de liaison. |
| 11 | **`DOCUMENT INDEX`** | Toutes les pages du projet (texte fixe, à tenir à jour si une page change de nom). |

#### Power - Sequencing (page 9)

<p align="center">
  <img alt="Power - Sequencing annotée (exemple)" src="docs/images/anat-sequencing.png" width="100%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Courbe de simulation** | Une courbe LTspice par cadre gris `120 120 120`, bandeau rouge `QUOI · SIMULATION NN` avec l'unité. Chaque chiffre de la page renvoie à une simulation. |
| 2 | **`SÉQUENCE DES RAILS`** | Tableau rail / source / niveau / temps après la mise sous tension. |
| 3 | **`DESIGN NOTE · SEUILS DE DÉMARRAGE`** | Les seuils des régulateurs qui fixent l'ordre de démarrage. |
| 4 | **DESCRIPTION, DESIGN NOTE, CALCULS & BUDGET** | Les mêmes panneaux que sur une feuille fonctionnelle, en rangée. |
| 5 | **`CHRONOLOGIE DU DÉMARRAGE (ÉCHELLE LOG)`** | Chaque rail sur une barre de temps : quand il est établi. |
| 6 | **`SÉQUENCE CÔTÉ HÔTE (RECOMMANDÉE)`** (`55 71 79`) | Les étapes numérotées que le firmware de l'hôte doit suivre (attendre, reset, configurer, mesurer le zéro). |

#### Revision History (page 10)

<p align="center">
  <img alt="Revision History annotée (exemple, haut de page)" src="docs/images/anat-revision.png" width="70%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Bandeau de version** | `${RELEASE_TITLE_UNRELEASED}`, Arial 1,905 gras blanc, 78,74 mm. |
| 2 | **Corps** | `${RELEASE_BODY_UNRELEASED}` : la section `[Unreleased]` du `CHANGELOG.md`, réécrite par la CI à chaque passage. |
| 3 | **Colonne suivante** | Libre pour la prochaine version taguée : décommenter le bloc `X.Y.Z` de `kibot_pre_set_text_variables.yaml` et y mettre `${RELEASE_TITLE_X.Y.Z}` / `${RELEASE_BODY_X.Y.Z}`. |

Le texte n'est pas coupé : une section `[Unreleased]` trop longue sort du bas de la page. À chaque
version taguée, ses entrées passent dans la section `[X.Y.Z]` du `CHANGELOG.md` et la colonne
`[Unreleased]` repart vide.

### Feuilles, connectivité et lisibilité

- **Feuilles nommées par fonction** : `<Circuit principal> - <Fonction>`. Titres courts, pour tenir
  dans l'index de la page de garde. Numéros de page contigus.
- Les pages de documentation décrivent **la** carte du projet, avec les valeurs de son schéma et de
  ses simulations, jamais l'exemple du template.
- **Labels globaux** entre feuilles : un label local sur deux feuilles ne relie rien.
- Noms de nets par fonction, avec un préfixe (`<FONCTION>_<voie>`). Rails nommés par tension, avec
  `A` pour un rail analogique (`+3.3V`, `+5VA`), `GND` et une masse séparée `GND1`. Un `PWR_FLAG`
  par rail produit sur la carte.
- Valeurs des résistances dans le corps quand c'est demandé, lisibles et alignées.
- Déplacer des circuits pour aérer une page est permis, à condition que la netlist reste identique.
- Écrire une feuille par script : les pièges de KiCad 10 (angles des labels et des champs, T avec
  `(junction)`, cache `lib_symbols`) sont dans la fiche.

***

## Le style du PCB

Résumé de [`pcb-style.md`](skills/kicad-kibot/references/pcb-style.md), qui donne toutes les cotes.

**Principe : pas de texte nu.** Chaque inscription a une forme dessinée (bandeau, pastille,
cartouche) avec le texte **en réserve** (évidé) dedans. Un nouvel élément copie une forme existante,
il n'en invente pas une. La proposition se fait en rendu 3D recadré avant d'écrire.

Les vues ci-dessous sont des rendus `kicad-cli` de trois cartes terminées, prises comme exemples,
dans leurs vraies couleurs : vernis rouge, sérigraphie blanche. Chaque élément s'applique à toute
carte qui en a l'usage. Même lecture que pour le schéma : une pastille noire par élément, expliqué
dans le tableau.

### Les couleurs

| Élément | Valeur | Où la régler |
|---|---|---|
| Vernis, deux faces | **rouge `#A0141CF0`** | Stackup du `.kicad_pcb` (`F.Mask`, `B.Mask`) |
| Sérigraphie, deux faces | **blanche (`White`)** | Stackup du `.kicad_pcb` (`F.SilkS`, `B.SilkS`) |
| Noms dans les notes de fabrication | `red` / `white` | `kibot_yaml/kibot_globals.yaml` et `FABRICATION_NOTES` du `.kicad_pro` |
| Cuivre à nu | doré (ENIG) | Finition du stackup |

- Un projet neuf a déjà ces couleurs. Une autre couleur reste possible : changer alors ces quatre
  endroits ensemble.
- Ne pas prendre le préréglage KiCad « Red » : il est translucide et rend **orange** sur le cuivre.
- Les Gerbers ne portent pas la couleur : **choisir « Red » dans le formulaire de commande** du fabricant.
- Rendus 3D et animations : les mêmes couleurs que la carte, sans copie recolorée.

**Couleurs des nets** (`.kicad_pro` → `net_settings.net_colors`) : elles servent à lire le routage à
l'écran. Pour les voir sur tout le cuivre, `.kicad_prl` → `net_color_mode: 2`. Le squelette a déjà ce
réglage et les couleurs de `+2.5VA`, `+3.0VA`, `+3.3V`, `+5VA` et `+6V` ; une couleur posée sur un net
absent de la carte n'a aucun effet.

| Net (rôle) | RGB | Net (rôle) | RGB |
|---|---|---|---|
| `+3.3V` (logique) | 255 220 0 (jaune) | Entrée hôte avant filtre | 190 150 255 (lilas) |
| `+6V` (rail intermédiaire) | 255 140 0 (orange) | Après ferrite ou filtre | 170 240 70 (anis) |
| `+5VA` (analogique) | 230 50 50 (rouge) | Excitation de capteur | 235 70 200 (magenta) |
| `+3.0VA` (analogique) | 0 190 160 (turquoise) | `GND1` (masse isolée) | 150 80 230 (violet) |
| `+2.5VA` (référence) | 40 200 90 (vert) | **`GND`** | **sans couleur** |

- **`GND` garde la couleur de sa couche** : coloré, il rend toutes les couches identiques à l'écran.
- **Une teinte franchement différente par rail**, même pour des rails en série. Les signaux restent
  sans couleur.
- Exception : les deux côtés d'une même ligne de puissance (avant / après un shunt) vont par paire,
  entrée claire / sortie foncée (troisième rangée de l'image).

<p align="center">
  <img alt="Couleurs des nets" src="docs/images/palette-nets.png" width="90%">
  <br><sub>Les couleurs des nets dans l'éditeur de PCB. Elles ne sont pas imprimées sur la carte.</sub>
</p>

### Les polices

| Usage | Police | Taille |
|---|---|---|
| Nom de la carte | **Airborne**, en réserve | 1,6 mm |
| Titres de cartouche, en-têtes et repères de tableau, étiquettes de rail | **Airborne** | 1,0 mm (0,8 mm avec les règles `pcbway-6l-2oz`) |
| Noms de broches, de TP, de bloc, de connecteur ; valeurs d'un tableau | **Arial Black** | 1,0 mm |
| Texte avec minuscules ou unités (`mV/A`, `kΩ`, `nF`) | **Arial Black** (Airborne n'a pas de minuscules : « mV » se lirait « MV ») | 1,0 mm |

La taille minimale vient du `.kicad_dru` de la carte : 1,0 mm avec les règles JLCPCB.

Tout texte en police de contour porte un `render_cache` : les éléments sont créés dans une carte de
travail, enregistrés avec le Python de KiCad, puis seuls ces blocs sont recollés par uuid dans le
fichier d'origine.

> **La CI redessine ces textes avec une police de remplacement**, même avec le `render_cache`, dans
> les rendus 3D **et dans les Gerbers** : un titre peut en sortir rogné. Pour commander, tracer les
> Gerbers **en local**, sur une machine qui a les deux polices, et regarder la sérigraphie avant
> l'envoi. Faire aussi en local les images 3D du README.

### Carte de puissance : la face du dessous

<p align="center">
  <img alt="Face du dessous annotée (exemple)" src="docs/images/anat-pcb-dessous.jpg" width="85%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Cartouche de connecteur de puissance** | Cadre arrondi et bandeau plein le long du bord avec le titre en réserve (`<FONCTION> IN` / `<FONCTION> OUT`). On sait quel câble va où sans ouvrir le schéma. |
| 2 | **Pastille de broche** | Un rond par broche, aligné sur la broche du connecteur : l'ordre des broches ou la polarité (`+` / `−`) se lit sur la carte. |
| 3 | **Étiquettes de broches d'un connecteur** | Un anneau autour de chaque pastille, le nom du signal en réserve dans un bandeau. Sur la face où l'on câble, pour être lisibles pendant le câblage. |
| 4 | **Pilule de point de test** | La pastille et le nom de son net dans la même forme : on pose la sonde sans chercher. |
| 5 | **Médaillons** | Quand la place manque à côté de la pastille, l'étiquette passe dessous, reliée par un col. Deux signaux liés restent côte à côte. |
| 6 | **Nom de voie** | Au-dessus de chaque voie répétée : quelle voie on mesure ou commande. |
| 7 | **Valeurs clés** | À côté des composants qui fixent la mesure (diviseur, gain) : on vérifie le montage sans le schéma. |
| 8 | **Bande de colonne** | Titre d'une rangée de circuits identiques, avec la version montée. |
| 9 | **Logos** | Logo maison et logo open source hardware en sérigraphie du dessous, côte à côte quand la place existe. |
| 10 | **Bande dorée** | Cuivre GND laissé à nu (vernis ouvert), bordé d'une rangée de vias, autour d'une zone sensible. La sérigraphie ne doit jamais la toucher. |

### Carte de puissance : la face du dessus

<p align="center">
  <img alt="Face du dessus annotée (exemple)" src="docs/images/anat-pcb-dessus.jpg" width="85%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Tableau de versions** | Quelle version de la carte est montée, et ce que change chaque version. Détail dans le [gros plan](#en-gros-plan). |
| 2 | **Étiquettes de rail à côté des LED** | Chaque LED témoin dit quel rail elle surveille. |
| 3 | **Bloc titré** | Titre en réserve au-dessus d'un groupe de composants, lettre de voie devant chaque rangée. |
| 4 | **Bloc encadré** | Cadre et titre autour d'une fonction, sous-titre sous chaque chaîne qu'elle contient. |
| 5 | **Broche 1 d'un connecteur sans détrompeur** | Pastille carrée (les autres sont rondes) : le seul repère du sens. |
| 6 | **Bande dorée** | La même que sur le dessous (n° 10). |
| 7 | **Trou de fixation M3** | `MountingHole_3.2mm_M3_Pad_Via` (H1 à H4, déjà dans le squelette) : pastille reliée au GND par une couronne de vias. |

### Carte de capteurs : la face du dessus

<p align="center">
  <img alt="Carte de capteurs, face du dessus annotée (exemple)" src="docs/images/anat-pcb2-dessus.jpg" width="85%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Cartouche du nom de la carte** | Le nom, le circuit principal et le nombre de voies : on identifie la carte sans la retourner. |
| 2 | **Tableau de valeurs** | Les repères et les valeurs des composants qui fixent la mesure. |
| 3 | **Pilules de bloc** | Le rôle d'un groupe de composants (`FILTRE`, `PONT`), au-dessus de chaque groupe. |
| 4 | **Étiquettes de rail tournées** | Les mêmes que sur la carte de puissance, à 90° quand les LED sont côte à côte. |
| 5 | **Cadre doré** | Le cuivre GND à nu fait tout le tour de la carte et relie les quatre trous M3. |

### Carte de capteurs : la face du dessous

<p align="center">
  <img alt="Carte de capteurs, face du dessous annotée (exemple)" src="docs/images/anat-pcb2-dessous.jpg" width="85%">
</p>

| N° | Élément | À quoi il sert |
|---|---|---|
| 1 | **Bande à une case par connecteur** | Pour une rangée de connecteurs identiques : une seule bande le long du cadre, une case par connecteur, sur sa largeur. |
| 2 | **Encadré d'information** | Ce qu'il faut savoir au moment de brancher : type de sonde, plage, tension admise. |
| 3 | **Points de test en colonne** | Les TP d'une même famille sont alignés, au pas de 2,54 mm. |
| 4 | **Étiquettes de broches des deux côtés** | Quand la place existe : une case par broche, texte à 90°, de part et d'autre du connecteur. Carré sur la broche 1. |
| 5 | **Médaillon** | Le même que sur la carte de puissance (n° 5). |
| 6 | **Logos séparés** | Quand la place manque pour les mettre côte à côte. |

### En gros plan

<table>
<tr>
<td width="50%" valign="top">

**Nom de la carte et tableau de valeurs** (dessus)

<img alt="Cartouche du nom et tableau de valeurs annotés" src="docs/images/zoom-nom-valeurs.jpg" width="100%">

1. Nom de la carte : Airborne 1,6 mm en réserve dans le bloc blanc (13,9 × 7,85 mm).
2. Fenêtre rouge : une ou deux lignes en Arial Black 1 mm.
3. En-tête du tableau : bandeau plein de 2,2 mm, Airborne 1 mm en réserve.
4. Repères : Airborne 1 mm, lignes de 1,8 mm.
5. Valeurs : Arial Black 1 mm, à cause des unités (`kΩ`, `nF`).

</td>
<td width="50%" valign="top">

**Encadré d'information et bande de connecteurs** (dessous)

<img alt="Encadré d'information et bande de connecteurs annotés" src="docs/images/zoom-encadre-bande.jpg" width="100%">

1. Titre : Arial Black 1 mm en réserve.
2. Fenêtre rouge : deux lignes utiles au branchement.
3. Une case par connecteur : 2,1 mm de haut, bouts extérieurs arrondis.
4. Fente de 0,4 mm, à la limite entre deux connecteurs.

</td>
</tr>
<tr>
<td valign="top">

**Encadré de câblage** (dessous)

<img alt="Encadré de câblage annoté" src="docs/images/zoom-cablage.jpg" width="85%">

</td>
<td valign="top">

1. Titre : ce qu'on branche.
2. Repère du fil : la même pilule que sur la broche.
3. Couleur du fil, en Arial Black plein, une ligne tous les 2,5 mm.
4. Étiquettes des broches d'un connecteur rond : une pilule par broche, carrée sur la broche 1, avec
   le vrai signe moins (`E−`, `S−`).
5. Nom du connecteur, dans une pilule dessous.

Les couleurs des fils sont dans un encadré à part : écrites à côté des broches, elles n'ont pas la
place et se lisent dans tous les sens.

</td>
</tr>
</table>

**Tableau de versions** (dessus). Une même carte peut être montée avec plusieurs versions d'un
composant ; le tableau dit laquelle est montée et ce que chacune change.

<p align="center"><img alt="Tableau de versions annoté" src="docs/images/zoom-tableau-versions.jpg" width="75%"></p>

| N° | Case | À quoi elle sert |
|---|---|---|
| 1 | En-tête | Seulement les colonnes qui changent d'une version à l'autre, en réserve dans un bandeau plein. Une colonne identique partout se retire. |
| 2 | Cases à cocher | Une par version possible. |
| 3 | Ligne cochée | La version montée sur cette carte : on coche sa case, deux segments de 0,15 mm. |
| 4 | Colonne « pièce » | La référence ou le suffixe qui change d'une version à l'autre. |
| 5 | Colonne « usage » | Ce que vise la version (plage d'entrée, type de charge…). |
| 6 | Colonne « grandeur » | La valeur qui en découle (échelle, gain, sensibilité). |
| 7 | Colonne « limite » | La limite de la version (courant crête, tension maximale…). |

<table>
<tr>
<td width="50%" valign="top">

**Étiquettes de connecteur et pilule de TP** (dessous)

<img alt="Étiquettes de connecteur et pilule de TP annotées" src="docs/images/zoom-j4-tp.jpg" width="100%">

1. Broche 1 : anneau **carré**.
2. Autres broches : anneau rond.
3. Une étiquette : bandeau plein, nom en Arial Black 1 mm en réserve.
4. Connecteur à deux rangées près du bord : deux noms par ligne, du côté qui a la place, dans l'ordre des pastilles.
5. Pilule de point de test.

</td>
<td width="50%" valign="top">

**Pilule et médaillons** (dessous)

<img alt="Pilule et médaillons annotés" src="docs/images/zoom-medaillons.jpg" width="100%">

1. Pilule : la pastille et son nom dans la même forme, 2,1 mm de haut.
2. Médaillons : anneau, col et pilule sous la pastille, quand la place à côté est prise ; deux signaux liés côte à côte.
3. La pastille elle-même : CMS Ø 1,5 mm (`TestPoint_Pad_D1.5mm`), hors BOM.

**Nom de voie et valeurs** (dessous)

<img alt="Nom de voie et valeurs annotés" src="docs/images/zoom-voie.jpg" width="100%">

1. Bande de colonne : le circuit de la rangée et sa version.
2. Nom de voie.
3. Valeurs clés, au-dessus des composants qu'elles désignent.

</td>
</tr>
<tr>
<td valign="top">

**Cartouche de connecteur** (dessous)

<img alt="Cartouche de connecteur annoté" src="docs/images/zoom-cartouche-connecteur.jpg" width="55%">

</td>
<td valign="top">

1. Bandeau plein le long du bord de carte, titre Airborne en réserve (`<FONCTION> IN`).
2. Pastille ronde alignée sur chaque broche.
3. Cadre à coins arrondis qui regroupe le tout.

Airborne n'a pas de minuscules : sur l'image du dessus, `40.2kΩ` s'imprime `40.2KΩ`. Pour un texte
où la casse compte (`mV`, `kΩ`), prendre Arial Black.

</td>
</tr>
</table>

Chaque élément va dans un **groupe KiCad nommé** (« Nom carte », « Tableau valeurs », « Etiquettes
TP »…) : il se déplace d'un bloc et se retrouve par son nom.

Avertissements DRC normaux avec ce style : `silk_overlap` (un bandeau contre son propre texte en
réserve) et `text_thickness` (pointes des lettres). Les compter avant/après.

### Plans de cuivre et règles

- Contours orthogonaux sur une grille de 0,05 mm, congés de 0,5 mm, chanfreins à 45° près des trous
  de fixation ; plans voisins qui partagent leurs bords sans se chevaucher.
- Pas un grand rectangle par rail : des couloirs qui suivent le circuit, et le GND remplit le reste.
- Une zone ne contient qu'un contour ; éviter les `copper_sliver`.
- Pas de vias de couture sur les plans de puissance quand les connecteurs sont traversants. Pas de
  via stitching GND sans demande précise. Aucun via dans une pastille CMS.
- Courtyards IPC-7351 niveau C (0,1 mm). Pastilles des trous de fixation et des connecteurs à au
  moins 0,3 mm du bord.

***

## Modifier un projet sans casser le travail

Résumé de [`modifications-sures.md`](skills/kicad-kibot/references/modifications-sures.md).

### Ce qui est permis

| Demande | Permis |
|---|---|
| Rien de précis sur le PCB | Noms seulement : nets, champs Reference, contenu des textes de sérigraphie |
| « corrige le DRC / l'ERC », « fais les corrections » | Placement et routage là où le défaut l'exige, avec avant/après et « valide » |
| Sérigraphie, logo, tableau, étiquettes | Couches de sérigraphie seulement, le reste identique à l'octet près |
| Plans de cuivre | La zone demandée et les remplissages qui changent à cause d'elle |
| Remplacer une empreinte | Le bloc de cette empreinte seulement |

Hors de ce cadre : décrire le problème et proposer, ne pas écrire.

### Le déroulé

1. **État** : `git status` et `git log -1` ; KiCad ouvert ? (fichiers `~*.lck`, processus, titre de
   fenêtre avec `*`) ; travail non enregistré dans `.history/`.
2. **Copie de travail** dans un dossier temporaire où le fichier garde son nom, à côté de son
   `.kicad_pro` et de son `.kicad_dru`. Sauvegarde de l'original à part.
3. **Référence** : `kicad_check.py <copie> --save avant.json`.
4. **Modifier** en Python, en octets, avec la fin de ligne d'origine ; recoller par uuid
   seulement les blocs changés.
5. **Prouver** : `kicad_check.py --compare`, diff limité aux lignes attendues, tracés SVG par couche
   identiques hors des couches visées, netlist et ERC identiques pour un changement de mise en page.
6. **Montrer** l'avant/après au même cadrage et **attendre la validation**.
7. **Écrire** : revérifier juste avant que le fichier n'a pas changé et que l'éditeur est fermé.
8. **Commiter seulement si c'est demandé.**

La fiche liste aussi les pièges du Python `pcbnew` de KiCad 10 (objets SWIG, `Flip`, `Duplicate`,
remplissages fracturés, `copper_sliver` sans position) et de Windows (glob insensible à la casse,
lancement de KiCad, place sur le disque).

***

## Vérifier et montrer

Résumé de [`verification.md`](skills/kicad-kibot/references/verification.md).

| Contrôle | Comment |
|---|---|
| ERC / DRC avant → après | `kicad_check.py --save` puis `--compare` ; une PR donne les comptes avant → après |
| Netlist | `kicad-cli sch export netlist --format kicadxml -o net.xml <PROJET>.kicad_sch`, puis lecture des composants et des nets en Python (`PYTHONIOENCODING=utf-8` sous Windows, à cause de « Ω » et « µ ») |
| Aperçu du schéma | `sch_preview.py` : regarder chaque page modifiée (débordement, vide, chevauchement) avant de la montrer |
| Rendus 3D | `kicad-cli pcb render` avec une copie de la configuration KiCad (`KICAD_CONFIG_HOME`) et des chemins Windows ; l'échelle (px/mm) dépend de la taille de la carte et du rendu |
| Avant/après de sérigraphie | Deux rendus au même cadrage, recadrés sur la zone, côte à côte |
| Avant/après de cuivre | Une image par couche ; plusieurs couches → une page de comparaison (Avant / Après / Rideau / Clignoter) |
| Animation 3D du README | Rendu image par image avec `kicad-cli pcb render`, puis ffmpeg : `Images/<PROJET>.mp4` et `Images/<PROJET>-spin.webp` (sur la carte d'exemple, un GIF de la même boucle pesait 27 Mo). En local, dans les vraies couleurs de la carte |

À savoir : le message `footprint_symbol_mismatch` de KiCad 10 affiche la valeur **du PCB** en
l'appelant valeur du symbole ; lire la vraie valeur du symbole dans la netlist.

***

## Structure du dépôt

```
kicad-kibot-skill/
├─ README.md                       ce fichier
├─ CHANGELOG.md                    historique du skill (Keep a Changelog)
├─ LICENSE                         MIT
├─ install.ps1                     installation Windows
├─ install.sh                      installation Linux / macOS / Git Bash
├─ docs/images/                    images de ce README (feuilles et PCB annotés, projet neuf)
├─ logo/                           SVG d'origine du logo (fond sombre, traits foncés, traits blancs)
├─ tools/
│  ├─ make_skeleton.py             refait assets/skeleton/ à partir d'un projet vide
│  ├─ make_doc_images.py           refait les images annotées de docs/images/
│  └─ make_logo_svg.py             refait Logos/LOGO.svg à partir du SVG d'origine du logo
└─ skills/kicad-kibot/             ce qui est installé dans ~/.claude/skills/kicad-kibot
   ├─ SKILL.md                     description, 11 règles d'or, quoi lire selon la demande
   ├─ references/
   │  ├─ projet-kibot.md           template KDT, ce que le standard change, lib/, feuilles, CI, README
   │  ├─ schema-style.md           style du schéma : cotes, palette, panneaux, pages de documentation
   │  ├─ pcb-style.md              style du PCB : couleurs, polices, éléments, plans, règles
   │  ├─ modifications-sures.md    ce qui est permis, déroulé, pièges KiCad 10 et Windows
   │  ├─ verification.md           ERC/DRC, netlist, aperçus, rendus 3D, animation
   │  ├─ parcours.md               les dix étapes d'une carte
   │  ├─ revue-cem.md              revue, CEM, chaleur : trier les constats
   │  ├─ mise-sur-le-marche.md     vendre : textes, normes, essais, verrous
   │  ├─ simulations.md            les six simulations : remplir simulation.json
   │  ├─ fabrication.md            commande, version, carte reçue, fiche technique
   │  └─ github-process.md         issues, labels, jalons, PR, push
   ├─ scripts/
   │  ├─ new_project.py            créer un projet ou mettre un projet au standard
   │  ├─ sch_style.py              palette, audit, scaffold, band, tab
   │  ├─ sch_preview.py            schéma → PDF → PNG
   │  ├─ kicad_check.py            ERC + DRC, comparaison avant → après
   │  ├─ pcb_blocs.py              comparer deux cartes, recoller des blocs
   │  ├─ serigraphie.py            cartouche du nom, collisions
   │  ├─ fabrication.py            fichiers de commande JLCPCB
   │  ├─ avant_push.py             contrôle avant un push
   │  ├─ parcours.py               suivi des étapes (PARCOURS.md)
   │  ├─ amdec.py                  modes de panne et étude de risques, PDF à signer
   │  ├─ marche.py                 les quatre verrous avant la vente
   │  ├─ revue.py                  revue complète avec kicad-happy
   │  ├─ sim_mesure.py             précision et bruit d'une voie de mesure
   │  ├─ sim_alim.py               convertisseurs, LDO, filtres (LTspice, avec ltraw.py)
   │  ├─ sim_rayonnement.py        champ rayonné par la carte et ses câbles (openEMS)
   │  ├─ sim_chaleur.py            carte des températures (avec pcb_geometrie.py)
   │  ├─ sim_champ.py              couplage par les champs avec openEMS (avec pcb_geometrie.py)
   │  └─ sim_circuit.py            branchement à chaud, ESD, ondulation, bus (avec ltraw.py)
   └─ assets/
      ├─ LICENSE-CERN-OHL-P-2.0.txt   licence des cartes
      ├─ simulation.example.json       valeurs à remplir pour les simulations
      ├─ dru/                          règles des fabricants (un fichier par choix de --fab)
      ├─ skeleton/                     les dix feuilles A3, la carte vide, lib/ (H1-H4 M3)
      └─ overlay/                      fichiers copiés dans chaque projet (CI, KiBot, README, issues…)
```

***

## Faire évoluer le skill

### La méthode

1. Travailler sur la branche `dev` de ce dépôt.
2. Modifier les fiches, les scripts ou les fichiers modèles.
3. Tester : créer un projet dans un dossier temporaire avec `new_project.py`, lancer
   `sch_style.py audit` et `kicad_check.py` dessus. Pour un changement de CI ou de KiBot, faire
   passer la CI complète sur un projet de test.
4. Vérifier que rien de propre à une carte ou à une personne n'est entré dans le squelette ou
   l'overlay : créer un projet de test avec d'autres `--company` / `--designer` / `--website` et
   chercher les anciens noms dans ses fichiers.
5. Ajouter une ligne dans `CHANGELOG.md`, section `[Unreleased]`.
6. Commiter, pousser `dev`, puis avancer `main` sur `dev` (avance rapide).
7. Relancer `install.ps1` ou `install.sh` : le skill installé est une copie.

### Ajouter un fabricant

Déposer `<fabricant>.kicad_dru` dans `skills/kicad-kibot/assets/dru/`. Le nom du fichier sans
extension devient un choix de `--fab`. Garder le bloc « Silkscreen » et les exceptions de courtyard
des TP et fiducials.

### Changer le squelette

Le squelette vient d'un projet vide au style maison : toutes les pages dessinées, aucun circuit.

1. Ouvrir un projet vide au style maison, modifier ses feuilles ou sa carte dans KiCad.
2. Adapter les constantes en tête de `tools/make_skeleton.py` au projet source : son nom
   (`SRC_NAME`), son dépôt (`SRC_REPO`) et ses pages 4 et 5 (`MAIN_FILE`, `MAIN_NAME`, `FE_FILE`,
   `FE_NAME`).
3. Lancer `python -I tools/make_skeleton.py <dossier du projet>`. Le script :
   - efface `assets/skeleton/` puis le refait à partir des `.kicad_sch`, `.kicad_pro`, `.kicad_pcb`,
     `.kicad_prl`, de la bibliothèque de symboles et des empreintes du projet ;
   - remplace les textes propres au projet par des textes neutres (tableau `TEXTS`) et les noms par
     des marqueurs (`NAMES`, dont la société et le concepteur) ;
   - vide les variables de version et le hash de commit du `.kicad_pro` ;
   - force le vernis rouge `#A0141CF0` et la sérigraphie blanche, aussi dans les notes de
     fabrication (`board_colours()`), les couleurs des rails (`NET_COLOURS`) et `net_color_mode: 2` ;
   - affiche les clés de `TEXTS` qui n'ont servi à rien et les mots restés d'un projet ou d'une
     personne (liste en fin de script).
4. Corriger jusqu'à `unused keys: none` et `left-overs: none`.
5. Recréer `assets/skeleton/Computations/.gitkeep` et `assets/skeleton/Images/.gitkeep` : le script
   ne les refait pas.
6. Créer un projet de test avec `new_project.py` et lancer `sch_style.py audit` dessus.

### Refaire les images du README

Les images de `docs/images/` sont faites par `tools/make_doc_images.py` à partir de trois cartes
terminées et d'un projet neuf :

| Option | Dossier | Images |
|---|---|---|
| `--phase` | OPEN_PHASE (feuilles `.kicad_sch`, PDF de `Schematic/`, carte) | Feuilles annotées, panneaux, carte de puissance |
| `--temp` | OPEN_TEMP (carte) | Carte de capteurs |
| `--weight` | OPEN_WEIGHT (carte) | Encadré de câblage |
| `--demo` | Projet neuf créé par `new_project.py` avec les noms par défaut | `squelette-pages.png`, `squelette-feuille.png` |

```bash
python -I ~/.claude/skills/kicad-kibot/scripts/new_project.py /tmp/OPEN_DEMO --name OPEN_DEMO \
    --board DEMOBOARD --repo exemple/OPEN_DEMO --tagline "Demo board made by the kicad-kibot skill" --no-git
python -I tools/make_doc_images.py --phase <OPEN_PHASE> --temp <OPEN_TEMP> --weight <OPEN_WEIGHT> \
    --demo /tmp/OPEN_DEMO --out /tmp/images
```

- Il faut PyMuPDF, Pillow, NumPy, KiCad 10 et les polices Airborne et Arial Black. Les cartes sont
  rendues sur une **copie** ; les rendus (quelques minutes en tout) sont gardés dans un dossier de
  cache (`--cache`). Effacer ce cache quand une carte change. `--only sheets,pcb,palette,demo` refait
  une partie seulement.
- **Regarder chaque image** dans `/tmp/images` avant de les copier dans `docs/images/` (défaut de `--out`).
- Les positions des bandeaux et des panneaux sont lues dans les `.kicad_sch`. Les autres repères sont
  écrits dans le script, en points PDF pour les feuilles et en millimètres de carte pour le PCB : si
  une carte change, vérifier que chaque pastille est encore sur son élément.
- Le rendu du PCB est calé sur les quatre trous de fixation, cherchés dans l'image : le placement
  reste juste si la taille de la carte ou du rendu change.

### Changer le logo

Les SVG d'origine sont dans `logo/` : `logo_ingenierie_france.svg` (fond sombre carré),
`_fond_clair` (traits foncés, fond transparent) et `_transparent` (traits blancs, fond transparent).

| Fichier des projets | Format | Comment le refaire |
|---|---|---|
| `Logos/LOGO.svg` (en-tête du README) | SVG | `python -I tools/make_logo_svg.py` : traits blancs de `_transparent` sur un disque noir découpé comme un autocollant |
| `Logos/LOGO.png` (page HTML des résultats KiBot) | PNG | Exporter `LOGO.svg` en PNG (877 px de côté). KiBot ne documente que le PNG pour ce logo |
| Logo du cartouche | bitmap intégré au `.kicad_wks` | Dans l'éditeur de cadres de KiCad. Un cadre n'accepte pas de SVG |

Un nouveau logo change de forme : reprendre alors les cotes en tête de `make_logo_svg.py` (centre
de l'anneau, marge du contour, cadrage).

### Monter de version le template KDT

Changer `KDT_REF` dans `new_project.py` seulement après une CI complète réussie sur un projet de
test. Le commit actuel, `82d3b1f`, est le commit `079a4ec` du template plus `collect_images: 'no'`
sur les sorties `report` : sans ce réglage, la CI `DRAFT` d'une carte sans contour plante.

### Changer les labels, les jalons ou le README des projets

- Labels et jalons : listes `LABELS`, `REMOVED` et `MILESTONES` de `assets/overlay/.github/github_setup.py`.
- README des projets : `assets/overlay/kibot_resources/templates/readme.txt`. Si le bloc des
  rendus 3D ou les lignes du tableau des variantes changent, adapter `start_in_draft()` dans
  `new_project.py`.
- Formulaires d'issues : valider le YAML avec PyYAML. Une valeur sans guillemets qui contient « : »
  casse le formulaire.

***

## Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| La CI ne démarre pas après le premier push | Le push qui crée le dépôt, ou celui d'une branche identique à `main`, ne la lance pas | `gh workflow run CI --ref dev` |
| La CI ne démarre pas après un push | Le push ne touchait que des fichiers `*.md` (`paths-ignore`) | Normal ; la lancer à la main si besoin |
| La CI `PRELIMINARY` échoue sur une carte neuve | La carte n'a pas de contour | Rester en `DRAFT` tant que le PCB n'a pas de contour |
| La CI `DRAFT` échoue sur la note de fabrication | Template KDT sans `collect_images: 'no'` | Garder `--kdt-ref 82d3b1f` |
| Étape `notes` : « Wrong number of attributes for polyline » | Polylignes de niveau feuille avec `(fill …)`, vu avec une version de KiBot de septembre 2026 | Retirer ces `(fill …)`. KiBot v2_dk10 de novembre 2026 lit bien `(fill (type none))` |
| Push refusé juste après la CI | La CI a ajouté un commit « Update Outputs » | `git pull` avant de retoucher le projet |
| Colonnes MPN de la BOM vides | Champs des symboles mal nommés | `Manufacturer_Name` et `Manufacturer_Part_Number`, ou adapter `MPN_FIELD` / `MAN_FIELD` |
| Valeurs mélangées dans la BOM (« 36,5k » et « 365k ») | KiBot lit la virgule comme séparateur de milliers | Écrire les valeurs avec un point |
| Page Revision History vide | `get_changelog.py` du template KDT d'origine | Garder celui de l'overlay (UTF-8, `[Unreleased]` sans date) |
| Références perdues (R?, C?) après un renommage | `(project "<ancien nom>"` resté dans les instances des feuilles | Le renommer dans chaque `.kicad_sch` |
| Les rendus 3D du README sont cassés | Variante `DRAFT`, qui ne produit pas de rendus | Les laisser en commentaire jusqu'à `PRELIMINARY` |
| Les vues 3D montrent un bloc gris | La carte n'a pas encore de contour | Dessiner le contour |
| Sérigraphie dans une autre police, ou titre rogné, dans les Gerbers ou les rendus de la CI | La CI n'a ni Airborne ni Arial Black et n'utilise pas le `render_cache` | Tracer les Gerbers de commande et faire les rendus en local |
| Le vernis rouge sort orange dans la vue 3D | Préréglage KiCad « Red », translucide | Couleur personnalisée `#A0141CF0` dans le stackup |
| Les couleurs des nets ne se voient que sur le chevelu | `net_color_mode: 1` dans le `.kicad_prl` | Le passer à 2, KiCad fermé |
| `audit` : « langues mélangées » | Des feuilles en français et d'autres en anglais | Choisir une seule langue pour la carte |
| `kicad-cli pcb render` sort sans image ou plante | Chemins POSIX sous Windows | Passer des chemins Windows (`cygpath -w`) et `KICAD_CONFIG_HOME` = le dossier qui contient `10.0` |
| Fichier KiCad entièrement réécrit dans le diff | Modifié avec `sed -i` sous Git Bash (CRLF → LF) | Modifier en Python, en octets, avec la fin de ligne d'origine |
| DRC `lib_footprint_mismatch` | Empreinte modifiée sur la carte, pas dans `lib/` | La ré-enregistrer dans la bibliothèque du projet |
| Les formulaires d'issues n'apparaissent pas | Ils ne sont lus que sur `main` | Avancer `main` |
| `new_project.py` : `… is not empty` | Dossier de destination non vide | Choisir un dossier vide, ou `--existing` pour un projet déjà commencé |

***

## Exemples

Cartes faites avec ce standard. Elles servent d'exemples, pas de modèles à recopier : quand une
règle ne suffit pas, regarder comment l'élément y est fait, puis l'adapter à la carte.

| Projet | Ce qu'on y trouve |
|---|---|
| [OPEN_PHASE](https://github.com/foukouda/OPEN_PHASE) | Carte de puissance, notes en anglais : les dix feuilles remplies, cartouches de connecteur, tableau de versions (source des feuilles annotées de ce README) |
| [OPEN_WEIGHT](https://github.com/foukouda/OPEN_WEIGHT) | Carte de mesure, notes en français : encadré de câblage, connecteurs ronds ; scripts de simulation LTspice réutilisables (`Simulation/LTspice/`) |
| [OPEN_TEMP](https://github.com/foukouda/OPEN_TEMP) | Carte de capteurs créée avec `new_project.py`, notes en français : nom de la carte, tableau de valeurs, bande de connecteurs |

***

## Historique

Voir [CHANGELOG.md](CHANGELOG.md).

***

## Licence

Skill, scripts et documentation : MIT (voir [LICENSE](LICENSE)). Les fichiers de configuration
KiBot et la CI dérivent de [KDT_Hierarchical_KiBot](https://github.com/nguyen-v/KDT_Hierarchical_KiBot)
de Nguyen Vincent (MIT). Le texte de la CERN-OHL-P v2 est fourni pour les cartes créées avec le
skill. `revue.py` appelle [kicad-happy](https://github.com/aklofas/kicad-happy) d'Andrew Klofas (MIT), installé à part : son
code n'est pas copié ici. Le logo INGÉNIERIE FRANCE appartient à OPEN THRUST LAB.
