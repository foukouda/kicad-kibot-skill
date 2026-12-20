# Revue, CEM et chaleur

```
python -I scripts/revue.py <projet> <sortie>                                   # la revue complète
python -I scripts/revue.py <copie> <sortie2> --compare <sortie>/revue.json     # avant -> après
```

`revue.py` lance l'ERC, le DRC et les analyseurs de kicad-happy, sans rien écrire dans le projet.
Lire `<sortie>/revue.md` et remplir la colonne « Décision » : **corrigé**, **sans objet** (avec la
raison) ou **à mesurer**. Un analyseur marqué « non faite » n'a rien vérifié : le dire.
Zéro constat ne prouve rien non plus si l'analyseur ne connaît pas les pièces.

## Trier les constats

Chaque constat est une piste : ouvrir le fichier et vérifier avant d'en parler. Cas déjà vus :

| Constat | À vérifier avant d'y croire |
|---|---|
| `GP-001` trou dans le plan sous une piste | Souvent le simple dégagement autour de broches traversantes. Grave si la piste franchit une vraie fente |
| `DP-001`, `DP-003` paire différentielle inégale | Sans objet sur une tension continue (excitation, sense) : l'outil se fie au nom du net |
| `RP-001` pas de via de masse près d'un changement de couche | Utile sur une horloge ou un front rapide, négligeable en continu. Règle d'or 10 : proposer des vias précis, pas un « stitching » général |
| `TW-001` piste d'alimentation trop fine | Regarder quelle broche elle alimente : une entrée de commande ne prend pas le courant du rail |
| `FD-001` pas de mires | Les mires peuvent exister sous un autre nom |
| `TV-001` pas de vias sous un circuit | Calculer la puissance avant : sous 100 mW, le gain est de quelques dixièmes de degré |
| `VP-001` via dans une pastille | Réel à l'assemblage : la soudure est aspirée |
| `DFM-001`, `DFM-002` anneau de via trop mince | Réel : garder au moins 0.125 mm d'anneau |

## CEM

- **La note sur 100 compte des alertes.** Ne pas la viser, ne pas l'annoncer comme une chance de
  passer la classe B. Aucun calcul ne remplace la mesure en laboratoire.
- **Commencer par les câbles.** Sur une petite carte, c'est le câble qui rayonne : longueur, masse à
  côté de l'horloge, blindage, filtre du côté qui **émet** le front (série + condensateur à la source).
- **Puis les entrées** : protection ESD entre le connecteur et le circuit, masse courte, et vérifier
  ce qu'elle coûte (fuite sur une mesure, capacité sur un bus : recalculer la fréquence maximale).
- **Puis les convertisseurs** : boucle chaude courte, nœud qui commute petit, emplacement RC prévu dès le schéma.
  Pour un nœud de commutation bruyant, dans l'ordre : réduire son cuivre, tourner la bobine (début de l'enroulement
  côté nœud : la couche extérieure le blinde), monter le RC, puis seulement un capot. Départ du RC sur OPEN_WEIGHT :
  4,7 Ω + 470 pF, à ajuster à la mesure. Il coûte C × V² × f (6 V, 1,2 MHz : 20 mW), à ajouter au calcul de chaleur.
- Donner une marge **avec son incertitude** (±10 dB pour un calcul analytique) et les hypothèses :
  longueur de câble, temps de montée, impédance de la source.
- Comparer toujours deux versions avec **le même modèle** : l'écart est plus fiable que la valeur.
- Chiffrer une protection, une ferrite, un filtre ou une longueur de câble : `sim_circuit.py`, voir
  [simulations.md](simulations.md).
- Comparer à la limite classe A ou B : `sim_rayonnement.py`, à ±10 dB.
- Un simulateur de champ (openEMS) se justifie pour un couplage vers une mesure sensible. Il se
  lance en arrière-plan et prend des dizaines de minutes.

## Chaleur

1. Pertes par pièce à partir d'une simulation ou de la fiche technique, au pire cas. Une LED et sa
   résistance comptent : elles peuvent être le point le plus chaud d'une carte à faible puissance.
2. `thermal` de kicad-happy donne une estimation par pièce. Il rend **0 constat** s'il ne trouve pas
   les pertes : ce n'est pas un feu vert.
3. Pour une carte de mesure, regarder aussi l'**écart** de température entre les deux broches d'une
   entrée (tension thermoélectrique) et le temps de chauffe avant la tare.
4. Carte complète des températures : `sim_chaleur.py`, voir [simulations.md](simulations.md). Un point chaud
   qui monte encore quand on affine le maillage n'est pas convergé : le dire.

Carte à vendre : chaque résultat s'enregistre dans `marche.py`, voir [mise-sur-le-marche.md](mise-sur-le-marche.md).

## Ce qu'on rend à l'utilisateur

Un tableau court (test, résultat, verdict), ce qui est corrigé, ce qui reste ouvert, et les limites.
Séparer ce qui est **mesuré**, **simulé** et **supposé**.
