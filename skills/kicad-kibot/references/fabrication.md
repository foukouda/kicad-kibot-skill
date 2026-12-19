# Commander, recevoir, publier les chiffres

## Les fichiers de commande (JLCPCB)

```
python -I scripts/fabrication.py <projet> <scratch>/fab --sans Y2,C24,C25,H5 --compare <projet>/Manufacturing/JLCPCB/<PROJET>-gerbers-JLCPCB.zip
```

Le script trace les Gerbers **sur ce PC**, fait le BOM et le placement, et s'arrête sur `DO NOT ORDER` si une
police manque, si une pièce montée n'a pas de numéro LCSC ou si un fichier est tronqué. Il n'écrit rien dans le
projet : relire, puis copier le zip et les deux CSV dans `Manufacturing/JLCPCB/`.

- **`Manufacturing/JLCPCB/` n'est pas touché par la CI**, `Manufacturing/Fabrication/` si, et avec de mauvaises
  polices. Commander toujours depuis le premier.
- **Les numéros LCSC** viennent du BOM déjà livré, sinon d'un CSV `--pieces`, sinon d'un champ `LCSC`. Les chercher
  avec les skills `bom` et `lcsc` de kicad-happy, et vérifier valeur, boîtier, tension et stock un par un. Le stock
  change : le revérifier le jour de la commande.
- **`--sans` se justifie** : une pièce laissée de côté est dite à l'utilisateur, avec ce que ça change (Y2 absent :
  l'AD7190 tourne sur son horloge interne, 4,92 MHz ±4 %) et écrite dans le CHANGELOG. Le schéma et le README ne
  doivent pas la dire montée.
- Après **tout** enregistrement de la carte, même minuscule, relancer avec `--compare` : il dit quelles couches ont
  changé. L'utilisateur continue d'éditer ; un compte DRC différent de la veille est souvent le premier signe.
- `kicad-cli` ne connaît pas l'orientation des bandes de JLCPCB. Faire contrôler à l'utilisateur, dans l'aperçu de
  commande, la broche 1 des circuits, le sens des diodes, LED, condensateurs polarisés et connecteurs.
- Formulaire : vernis **Red**, sérigraphie blanche, empilage de la carte, 5 prototypes d'abord. L'utilisateur
  commande et paie lui-même.

## Nom de version

La version est **imprimée sur la carte**, dernière ligne du cartouche (`V2.0`) : `serigraphie.py cartouche`.

- Une carte déjà fabriquée garde son numéro. Dès que le cuivre ou les pièces changent, la suivante en prend un autre.
  Demander le numéro si le dépôt n'en a pas.
- « La carte marche, je l'ai essayée » vaut pour la version **essayée**. Écrire laquelle, et ne pas reporter cette
  preuve sur la suivante.
- README, CHANGELOG, fiche technique et sérigraphie disent le même numéro.
- Le tag git `2.0.0` lance une release : seulement sur demande, de préférence après essai de la carte.

## Carte reçue : quoi mesurer

1. Sans capteur : court-circuit des rails, puis tension de chaque rail et courant d'entrée.
2. Démarrage à l'oscilloscope, nœud de commutation avec un ressort de masse (pas la pince), avec et sans snubber.
3. Bruit de la mesure, entrée court-circuitée : convertisseur en marche puis alimentation externe. L'écart est la part
   du convertisseur : c'est la seule preuve qu'un calcul de couplage est juste.
4. Température au point chaud annoncé, après 30 minutes.
5. Reporter chaque valeur à côté du calcul, dans l'étape 9 de `PARCOURS.md` et en issue si l'écart est grand.

## Fiche technique

Sur demande (« résume les stats »), un document court : essentiel, caractéristiques, précision et bruit, température,
alimentation, CEM et décharges, fabrication, ce qui reste à mesurer.

- Chaque chiffre porte son niveau : **mesuré**, **simulé**, **fiche technique**, **estimé**.
- Parler en grandeurs utiles : nV **et** grammes sur la cellule visée.
- Deux calculs qui ne disent pas la même chose : donner le plus sévère, et dire qu'ils divergent. Ne jamais annoncer
  « pire cas » pour le résultat d'un seul modèle.
- Le README reçoit les mêmes tableaux, **dans le gabarit** `kibot_resources/templates/readme.txt` et dans `README.md`.

## Vendre la carte

Un prototype qui marche ne suffit pas. Avant de vendre en Europe : essais CEM et dossier CE, RoHS, déchets
électroniques (DEEE), notice et coordonnées. Peser pour faire payer relève de la métrologie légale, avec un instrument
approuvé. Le logo open hardware engage à publier les sources. Ce sont des points à vérifier avec un laboratoire ou un
organisme compétent : le skill ne donne pas d'avis juridique.
