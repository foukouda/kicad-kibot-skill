# Dépôt GitHub, issues et PR

Le détail est dans `CONTRIBUTING.md` (copié dans chaque projet par `new_project.py`).
Ce process vient du dépôt Fitbuddy (novembre 2026), adapté à OPEN_PHASE.

## Mise en place (une fois, quand l'utilisateur a demandé de créer le dépôt)

```
gh repo create foukouda/<PROJET> --private --source <dossier> --push     (ou --public si demandé)
git push -u origin dev
python -I .github/github_setup.py --dry-run      # puis sans --dry-run
```

`github_setup.py` crée les labels (type, partie, priorité P0/P1/P2, suivi) et les jalons
(Rev A : prête à commander / mise en route / validation, Rev B) ; il peut être relancé sans
doublon. Ensuite : issue **#1 Sommaire** épinglée, qui liste chaque issue sous son jalon avec une
case, et chaque issue rattachée comme sous-issue de #1. Les formulaires d'issue n'apparaissent
sur GitHub qu'une fois sur `main`.

## Issues

- Corps : **Constat / À faire** (une case par action) **/ Terminé quand**, avec la preuve et son
  niveau : MESURÉ, DRC-ERC, FICHE TECHNIQUE, SIMULATION, À VÉRIFIER.
- Titre `Zone : ce qui ne va pas`. Une issue = un problème qu'on ferme d'un coup.
- Triée = un type, au moins une partie, une priorité, un jalon, une ligne dans #1.
- Commentaire de fin d'étape, toujours :
  `**Fait** : … / **Preuve** : … / **Reste** : … / **Suite** : …`
- YAML des formulaires : une valeur non entre guillemets qui contient « : » casse le formulaire ;
  valider avec PyYAML (dans un venv scratch si le Python système ne l'a pas).

## Branches, PR, commits

- Une branche par issue depuis `dev` à jour : `fix/N-sujet`, `feature/N-sujet`, `docs/N-sujet`.
  PR en brouillon vers `dev` tout de suite (`gh pr create --draft --base dev`), `Issue : #N` en tête,
  tableau ERC/DRC avant → après.
- Commits à l'impératif en anglais, issue citée (`Route the rail LED anodes (#2)`), corps qui dit
  pourquoi et ce qui a été vérifié, ligne `Co-Authored-By` de l'assistant.
- Un mot-clé de fermeture dans une PR vers `dev` ne ferme rien : fermer l'issue à la main
  (commentaire Fait/Preuve, lien vers la PR) et la cocher dans #1.
- Un seul à la fois sur un `.kicad_pcb` ou une feuille : ces fichiers ne se fusionnent pas.

**PR empilées** (fix/6 basée sur fix/5…) : fusions locales `--no-ff` dans `dev` dans l'ordre, une
par PR (« Merge PR #13: … ») ; **avant** de pousser, `gh pr edit N --base dev` sur chaque PR
empilée, sinon elles restent ouvertes. GitHub marque alors toutes les PR fusionnées au push.

## Pousser (« push sur github »)

« push » = le travail finit sur **`main`**, pas seulement sur `dev`. La CI ajoute un commit
« Update Outputs » sur chaque branche, d'où cette routine :

```
git fetch
python -I scripts/avant_push.py <projet>        (aucun STOP ; dépôt public : rien de personnel ne sort)
git pull --ff-only origin dev          (annuler d'abord une réécriture locale du .kicad_pro par KiCad, GIT_HASH_*)
git commit …
git merge -s ours origin/main -m "Merge origin/main into dev (keep dev's generated outputs)"
git push origin dev
git push origin dev:main               (vérifier : git merge-base --is-ancestor origin/main dev)
```

- **Un push de carte dure plusieurs minutes** et peut ne rien afficher pendant une minute : le lancer en arrière-plan,
  sans limite de temps. S'il est coupé, comparer `git ls-remote origin` au commit local avant de le relancer.
- Ne pas commiter `.kicad_prl` (réglages de fenêtres).
- Ne pas pousser pendant que la CI tourne sur la même branche : elle commite à la fin. Une fois qu'elle a fini,
  relire le README **publié** : c'est lui que les gens voient.
- Jamais de force push. Jamais de tag sans demande (un tag `X.Y.Z` lance la release).
- Gros fichiers non suivis (vidéos de présentation de plusieurs dizaines de Mo) : demander avant
  de les ajouter à l'historique.
- Après le passage de la CI : `git pull` avant de retoucher le projet.
