# Simulations : chaleur, câbles, décharges

Deux scripts, **un seul fichier de valeurs** par carte : `Simulation/simulation.json`.

```
cp assets/simulation.example.json <projet>/Simulation/simulation.json      # puis remplacer toutes les valeurs
python -I scripts/sim_chaleur.py <projet> <sortie>
python -I scripts/sim_circuit.py <projet> <sortie> [--only branchement,esd,ondulation,bus]
```

Ils ne font que lire le projet. Code 1 si une limite est dépassée. Il faut un Python avec
`numpy scipy pillow matplotlib`, KiCad 10 pour la chaleur, LTspice pour `branchement` et `esd`.

**Règle** : chaque valeur du fichier vient d'une simulation, d'une fiche technique ou d'une mesure. Ce qui
est supposé est annoncé comme tel à l'utilisateur. Une valeur d'exemple oubliée donne un beau rapport faux.

## Chaleur (`chaleur`)

| Champ | Sens |
|---|---|
| `ambiante_C` | Air autour de la carte. En boîtier : l'air **dans** le boîtier |
| `cas[].h` | Échange par face, W/m²K : environ 10 à l'air libre, 5 en petit boîtier fermé (supposé) |
| `cas[].pertes_mW` | Pertes par pièce (`U1`) ou par pastille (`U2.9` pour une pastille thermique) |
| `cas[].capot` | Facultatif : blindage, `ref` de son empreinte et air dessous en mm |
| `limites_C` | Limite de la **carte** sous la pièce |
| `paires` | Pastilles dont l'écart compte (entrées d'un capteur : tension thermoélectrique) |

- Pertes : régulateur linéaire (Ve − Vs) × I + Ve × Iq ; convertisseur P × (1/η − 1), à répartir entre
  circuit, diode et bobine ; LED et sa résistance : V × I. Prendre le pire cas.
- Le rapport compare deux maillages. « Point local non convergé » : la moyenne est bonne, pas ce point.
- Contrôle : la puissance qui ressort doit valoir celle qui entre, sinon le script s'arrête.

## Alimentation par câble (`alimentation`, `ondulation`)

- `branchement` : un câble et des condensateurs céramiques font osciller la tension, au pire près de 2 fois
  l'alimentation. Comparer à la tension **maximale absolue** de la pièce la plus fragile du rail.
- `ondulation` : `harmoniques_mA` = amplitudes crête du courant d'entrée du convertisseur, lues dans une
  simulation. Comparé à LTspice sur OPEN_WEIGHT : valeurs 1,6 fois trop basses, mais même gain de la ferrite.
  S'en servir pour choisir une ferrite, pas pour annoncer un niveau.
- Les condensateurs X5R/X7R perdent de la capacité sous tension : mettre la valeur réelle.

## Décharge électrostatique (`esd`)

Pour chaque broche, `reseau` décrit le chemin entre la broche `p` et l'entrée du circuit `q`, en lignes
LTspice. Piste : environ 0,45 nH/mm. `X1 n 0 cap c=100n` est un condensateur avec sa résistance et son
inductance. Une ligne par piste, résistance et condensateur **dans l'ordre du schéma**.
`tvs` : tension de seuil, résistance dynamique, inductance vers la masse. Les protections du circuit et
`limite_A` sont des suppositions : le résultat compare deux solutions, il ne garantit pas l'essai.

## Bus sur câble (`bus`)

- `retard_max_ns` : de l'horloge à la donnée, dans la fiche technique du circuit esclave.
- `sortie_carte` : résistance de sortie + résistance série, capacité totale de la ligne avec sa protection.
- `filtre_hote` : résistance et condensateur **à la source** de l'horloge. Le rapport donne ce qu'il enlève
  aux harmoniques et ce qu'il coûte en vitesse. Garder une marge de 25 % sous l'horloge maximale.

## Hors de ces scripts

Couplage d'un convertisseur vers une mesure sensible, ou champ rayonné par la carte et ses câbles : simulateur
de champ (openEMS). Le modèle est propre à chaque carte ; exemple complet dans `Simulation/openEMS` et
`Simulation/EMC` d'OPEN_WEIGHT.
