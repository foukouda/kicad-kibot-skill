# Le parcours d'une carte, étape par étape

Une carte avance en dix étapes. Le fichier `PARCOURS.md`, à la racine du projet, dit où elle en est.
On travaille **une étape à la fois** : la faire, montrer la preuve, attendre le « valide », la fermer.

```
python -I scripts/parcours.py <projet> --init               # carte neuve
python -I scripts/parcours.py <projet> --init --start 5     # carte existante : on entre à la revue
python -I scripts/parcours.py <projet>                      # où on en est
python -I scripts/parcours.py <projet> --done 5 --note "0 erreur ouverte, revue du 2026-12-19"
python -I scripts/parcours.py <projet> --reopen 4 --note "routage J2 repris"
```

- L'utilisateur peut demander une étape seule (« fais la CEM ») : la faire sans exiger les autres,
  et dire ce qui manque pour qu'elle soit fiable.
- `--done` refuse de sauter une étape encore ouverte et demande une preuve dans `--note`.
- **Carte à vendre** : `marche.py --init` dès l'étape 1. `--done 8` demande alors le verrou `conception`, `--done 9` le verrou `carte`,
  `--done 10` le verrou `vente`. Carte pour soi : s'arrêter à l'étape 9.
- Un changement du schéma ou du PCB rouvre l'étape touchée **et les suivantes déjà fermées** :
  une CEM faite avant le routage ne prouve rien après.

| Étape | Faire | Avec | Finie quand |
|---|---|---|---|
| 1. Cadrage et projet | Noter tensions, courants, câbles (type et longueur), boîtier, température, fabricant. Créer le projet | `new_project.py`, [projet-kibot.md](projet-kibot.md) | Les chiffres sont écrits, le projet s'ouvre |
| 2. Schéma | Dessiner et annoter les feuilles | `sch_style.py`, [schema-style.md](schema-style.md) | Audit OK, aucun nouvel élément d'ERC |
| 3. Simulation du circuit | Filtres, rails, démarrage, branchement à chaud, tolérances | `sim_mesure.py`, `sim_alim.py`, `sim_circuit.py`, `revue.py --only schematic --spice`, [simulations.md](simulations.md) | Chaque chiffre des notes est calculé ou simulé |
| 4. PCB | Placement, plans, routage, sérigraphie | [pcb-style.md](pcb-style.md), [modifications-sures.md](modifications-sures.md) | DRC et parité propres, avant/après validé |
| 5. Revue | Lancer la revue, trier chaque ligne | `revue.py`, [revue-cem.md](revue-cem.md) | Chaque erreur est corrigée ou expliquée |
| 6. CEM | Câbles, ESD, boucles, retours de masse | `revue.py --only emc`, `sim_circuit.py`, `sim_champ.py`, `sim_rayonnement.py`, [revue-cem.md](revue-cem.md) | Marge et incertitude écrites, essais labo listés |
| 7. Chaleur | Pertes par pièce, point chaud, effet sur la mesure | `sim_chaleur.py`, [simulations.md](simulations.md) | Point chaud sous la limite au pire cas |
| 8. Fabrication | Version sur la carte, stock, références, Gerbers | `fabrication.py`, [fabrication.md](fabrication.md), skills `bom`, `lcsc`, `jlcpcb` ou `pcbway` de kicad-happy | L'utilisateur valide la commande |
| 9. Carte reçue | Mesurer, comparer aux calculs | Liste de [fabrication.md](fabrication.md), formulaire d'issue « carte reçue » | Écarts notés en issues |
| 10. Mise sur le marché | Essais de laboratoire, dossier, déclaration, filières | `marche.py`, [mise-sur-le-marche.md](mise-sur-le-marche.md) | Les quatre verrous sont ouverts |

## Répartition avec kicad-happy

Ce skill tient le standard, l'ordre des étapes et les écritures dans le projet. kicad-happy
([aklofas/kicad-happy](https://github.com/aklofas/kicad-happy), MIT) apporte les analyseurs et les
recherches de pièces. En cas de désaccord, **les règles de ce skill priment** : une recommandation de
kicad-happy devient une proposition, jamais une correction faite d'office.
