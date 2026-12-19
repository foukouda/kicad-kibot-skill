# Simulations : chaleur, câbles, décharges, champ

Trois scripts, **un seul fichier de valeurs** par carte : `Simulation/simulation.json`.

```
cp assets/simulation.example.json <projet>/Simulation/simulation.json      # puis remplacer toutes les valeurs
python -I scripts/sim_chaleur.py <projet> <sortie>
python -I scripts/sim_circuit.py <projet> <sortie> [--only branchement,esd,ondulation,bus]
python -I scripts/sim_champ.py <projet> <sortie> --check
```

Ils ne font que lire le projet. Code 1 si une limite est dépassée. Il faut un Python avec
`numpy scipy pillow matplotlib`, KiCad 10 pour la chaleur, LTspice pour `branchement` et `esd`, openEMS
pour le champ.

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

## Champ électromagnétique (`champ`)

`sim_champ.py` met le vrai cuivre de la carte dans openEMS et cherche ce qu'un circuit bruyant envoie dans une
piste sensible. À lancer dans cet ordre :

```
python -I scripts/sim_champ.py --autotest <sortie>             # une fois par PC : deux pistes de valeur connue
python -I scripts/sim_champ.py <projet> <sortie> --check       # une minute : maillage, nets et branchements
python -I scripts/sim_champ.py <projet> <sortie>               # 10 à 30 min par source, en arrière-plan
```

Il faut le Python qui contient les modules `openEMS` et `CSXCAD`. Une source déjà calculée n'est pas relancée
tant que la carte, la maille et les branchements ne changent pas : on peut corriger une forme d'onde ou une limite
et relancer, la réponse est immédiate. `--only NOM` limite le calcul à une source.

**Sources** (`sources`), une simulation chacune :

| `type` | Ce que c'est | Champs |
|---|---|---|
| `tension` | Un nœud qui commute, une horloge | `pastille` |
| `courant` | Une boucle parcourue par un courant haché | `pastille` de départ, `boucle` : les pièces qui la ferment jusqu'à la masse |
| `bobine` | La fuite d'une inductance | `piece`, `taille_mm` [selon x, selon y, hauteur], `l_uH` |

La forme d'onde est en plus, avec `frequence_MHz` et **un** choix : `trapeze`, `triangle`, `harmoniques` (valeurs
crête), ou `raw` (`fichier` LTspice dans `Simulation/`, `trace`, `debut_ms`, `fin_ms`, et au besoin
`"quand": {"trace": "v(sw)", "plus_de": 3}` pour ne garder que le courant de la diode). Sans elle, seul le couplage
est donné, ce qui suffit pour comparer deux routages.

**Victimes** (`victimes`) :

| Champ | Sens |
|---|---|
| `pastille` ou `entre` | Où l'on mesure : une pastille contre la masse, ou deux pastilles voisines [plus, moins] |
| `fermee_par` | Ce qui referme la piste à l'autre bout, pour les sources magnétiques : `C9` (pièce posée) ou `J4.1` (pastille mise à la masse). **L'oublier donne un couplage magnétique presque nul et faux** |
| `r_ohm`, `c_nF` | Ce que la piste voit vers la masse : sans `r_ohm`, pas de tension calculée pour une source `tension` |
| `filtre` | Filtre RC placé **après** ce point |
| `limite_uV` | Facultatif : tension maximale admise, sort en code 1 si dépassée |

**Écrire une pièce** : `C19` si elle a deux nets, `Q1.1-Q1.3` pour choisir les deux pastilles.

**Boucle d'un convertisseur** : c'est le chemin où le courant s'arrête et repart d'un coup. Boost : nœud de
commutation, diode, condensateurs de **sortie**. Buck : pastille d'entrée du circuit, condensateurs d'**entrée**.

**Lire le résultat** :
- « Borne haute » : le couplage est plus petit que ce que le calcul sait voir. Ce n'est pas une valeur.
- À 0,2 mm, les capacités sortent 5 à 15 % trop hautes (vérifié sur une piste connue) et les couplages
  magnétiques environ 4 % : le résultat est un peu pessimiste. Refaire avec `--maille` plus petite avant d'annoncer une valeur absolue. Un écart de moins de 10 à 20 % entre
  deux versions d'une carte n'est pas significatif.
- Si `--check` annonce un net `CUT` ou un `SHORT`, réduire la maille. Ne pas passer outre.
- Deux pastilles d'une même victime derrière un filtre : la part qui tombe entre elles suppose des condensateurs
  réduits à leur inductance, ce qui est juste en haute fréquence et pessimiste à la fréquence de découpage.

**Ce qui est vérifié, et ce qui ne l'est pas** (décembre 2026) :
- Vérifié : deux pistes de valeur connue (`--autotest`), et le couplage vers les pistes des connecteurs d'OPEN_WEIGHT,
  à 12 % près d'un autre modèle openEMS de la même carte.
- **Non expliqué** : sur les broches de l'AD7190, au milieu de la carte, le script donne un couplage nettement plus
  faible que cet autre modèle. Tant que l'écart n'est pas compris ou mesuré, ne pas annoncer ses valeurs
  absolues comme un « pire cas » : s'en servir pour comparer deux routages, et donner la valeur la plus sévère.
- La fuite d'une `bobine` blindée n'est pas dans sa fiche technique : donner le résultat sans fuite, puis la borne
  haute où toute l'énergie fuit.
- Un convertisseur gêne une conversion sigma-delta surtout si sa fréquence tombe sur un multiple de la fréquence
  d'échantillonnage (AD7190 : 307 kHz) : le filtre numérique ne l'y enlève pas. Dire si c'est possible avec les tolérances.

Non couvert : le champ rayonné à 3 ou 10 m, les câbles, une antenne. Pour les câbles, voir `bus` et `ondulation`.
