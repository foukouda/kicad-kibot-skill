# Étape 10 : mettre la carte sur le marché

But : arriver au laboratoire avec une carte qui a toutes les chances de passer **du premier coup**, puis vendre en règle.
Recherche faite le 20 décembre 2026 pour un fabricant en France. Ce n'est pas un avis juridique : le laboratoire confirme
les normes, l'éco-organisme confirme la filière.

```
python -I scripts/marche.py <projet> --init                  # crée Certification/ : profil, tableau des pièces, documents
python -I scripts/marche.py <projet>                         # état des quatre verrous
python -I scripts/marche.py <projet> --aide mesure-cables    # ce qu'un contrôle demande
python -I scripts/marche.py <projet> --preuve rayonnement --nature simulation --fichier <sortie>/rayonnement.json
```

## Quatre verrous, du moins cher au plus cher

| Verrou | Quand | Ce qu'il évite |
|---|---|---|
| `conception` | **Avant de commander** la carte (étape 8) | Découvrir au laboratoire un défaut visible sur le PC |
| `carte` | Sur le prototype, à l'atelier | Payer une journée pour un câble qui rayonne |
| `labo` | Avant de réserver | Arriver sans critère, sans câble ou sans carte de rechange |
| `vente` | Avant la première vente | Vendre sans dossier |

Les règles, à ne jamais contourner :

- **Aucune option ne force un contrôle.** Un contrôle sans objet l'est d'après `profil.json`, pas d'après l'envie du jour. Relire avec
  l'utilisateur la ligne « sans objet d'après le profil ».
- **Incertain = refusé.** La marge doit couvrir l'incertitude : 10 dB pour le rayonnement calculé, 10 °C pour la chaleur calculée.
- **Les chiffres des simulations sont lus dans leurs fichiers**, jamais tapés.
- **Une preuve appartient à une carte.** Cuivre, pièce ou réglage de simulation changé : elle devient PÉRIMÉE. La sérigraphie ne compte pas.
- **Ne jamais remplir un document à la place de l'utilisateur** avec une valeur supposée : laisser « À COMPLÉTER » et demander.
- Ne jamais adapter un réglage de simulation, une limite ou le profil pour faire passer un contrôle. Si le profil change, dire pourquoi.
- Ne jamais écrire « certifiée » ni « conforme » : dire « prête pour le laboratoire », puis « rapport conforme du … ».

## Étude de risques et AMDEC, en PDF daté et signé

```
python -I scripts/amdec.py <projet> --init                # amdec.csv : une ligne par pièce et par mode de panne
python -I scripts/amdec.py <projet>                       # ce qui manque ou reste trop dangereux
python -I scripts/amdec.py <projet> --pdf [--brouillon]   # etude-risques.pdf, refusé tant qu'il reste un point ouvert
python -I scripts/marche.py <projet> --preuve etude-signee --nature document --fichier signe.pdf --document <ID> --signataire "Nom"
```

- Le script donne les modes de panne et une cause typique. **Les effets se trouvent dans le schéma**, net par net : suivre ce que devient le
  courant ou la mesure. Ne pas remplir en série la même phrase ; dire à l'utilisateur quelles notes sont des avis et lesquelles sont prouvées.
- Notes de 1 à 4 : G gravité, P probabilité, D détection. Action et preuve obligatoires si G = 4, si G × P ≥ 8, ou si G = 3 et D = 4.
  Risque restant de 8 ou plus : refusé. Une action baisse rarement la gravité : c'est la probabilité qui baisse.
- Commencer par la puissance, les entrées, les protections et les mesures fausses sans alerte, puis le reste.
- **Claude ne signe jamais**, n'écrit pas le nom dans la case et ne pose pas d'image de signature. Le fabricant relit, date et signe (stylo puis
  scan, ou signature numérique). `marche.py` compare l'identifiant imprimé, mais ne sait pas reconnaître une signature : regarder le PDF
  rendu par l'utilisateur avant de l'enregistrer.
- L'identifiant change avec la carte, le profil, les risques ou l'AMDEC : l'étude est alors à refaire signer. Après un changement de carte,
  `--init --completer` ajoute les lignes nouvelles sans toucher aux autres.

## Quels textes s'appliquent

| Texte | Quand | Ce qu'il demande |
|---|---|---|
| CEM, [2014/30/UE](https://eur-lex.europa.eu/eli/dir/2014/30/oj) | Presque toujours. Une carte nue vendue à l'utilisateur final compte comme un appareil (art. 3 §2). Une carte d'évaluation n'est exemptée que faite sur mesure, pour des professionnels, en recherche | Évaluation, dossier, déclaration, CE |
| RoHS, [2011/65/UE](https://eur-lex.europa.eu/eli/dir/2011/65/oj) | Toujours | Plomb, mercure, chrome VI, PBB, PBDE et quatre phtalates : 0,1 % ; cadmium : 0,01 %. Dossier selon EN IEC 63000, CE |
| Sécurité générale, [(UE) 2023/988](https://eur-lex.europa.eu/eli/reg/2023/988/oj) | Grand public, pour les risques que les autres textes ne couvrent pas (chaleur, feu en basse tension) | Analyse de risques, dossier gardé 10 ans, identification, adresses, notice (art. 9), annonce en ligne complète (art. 19) |
| Basse tension, [2014/35/UE](https://eur-lex.europa.eu/eli/dir/2014/35/oj) | De 50 à 1000 V alternatif, de 75 à 1500 V continu | Essais de sécurité électrique |
| Radio, [2014/53/UE](https://eur-lex.europa.eu/eli/dir/2014/53/oj) | Dès qu'il y a une fonction radio, même un module déjà certifié. Remplace alors CEM et basse tension | Hors du cadre de ce skill |
| Cyber, [(UE) 2024/2847](https://eur-lex.europa.eu/eli/reg/2024/2847/oj) | Produit numérique relié, même indirectement, à un appareil ou un réseau, **y compris par fil** (art. 2 et 3). Le cas d'une carte sans micrologiciel est à faire confirmer | Signaler les failles exploitées depuis le 11 septembre 2026 ; le reste au 11 décembre 2027 |
| Déchets, [filière EEE](https://filieres-rep.ademe.fr/filieres-REP/filiere-EEE) et emballages | Le fabricant français est « producteur ». Aucun seuil trouvé pour les petites séries. Carte vendue seule : poser la question à l'éco-organisme | Adhésion, un identifiant par filière, affiché sur le site et dans les CGV, consigne de tri |

Pas de laboratoire **imposé** pour la CEM : le fabricant évalue et signe seul (annexe II). Mais il lui faut des preuves, et pour le grand public ce
skill exige les rapports d'un laboratoire. Jouet, médical, véhicule, secteur, pesage pour faire payer : autres textes, s'arrêter et demander un avis.

## Quelle norme CEM

| Produit | Émission | Immunité |
|---|---|---|
| Multimédia, informatique | EN 55032 classe B | EN 55035 |
| Mesure, laboratoire | EN IEC 61326-1 | EN IEC 61326-1 |
| Rien de plus précis, en habitation | EN 61000-6-3 | EN 61000-6-1 |

Seule une édition **citée au Journal officiel** donne la présomption de conformité, et ce n'est pas toujours la plus récente : la
[liste de la Commission](https://single-market-economy.ec.europa.eu/single-market/goods/european-standards/harmonised-standards/electromagnetic-compatibility-emc_en)
fait foi. Dernier changement trouvé : décision (UE) 2022/910. La relire à chaque projet.

## Niveaux à viser

Valeurs publiées par des tiers, pas lues dans les normes (payantes) : **à confirmer avec le laboratoire**.

| Essai, habitation | Niveau | Sur quoi |
|---|---|---|
| Émission rayonnée, classe B | 30 dBµV/m de 30 à 230 MHz, 37 de 230 à 1000 MHz, à 10 m | Toute la carte, câbles compris |
| Émission rayonnée au-dessus de 1 GHz | Jusqu'à 1 GHz si la fréquence interne est sous 108 MHz, 2 GHz sous 500 MHz, 5 GHz sous 1 GHz, sinon 5 × F, 6 GHz au plus | Toute la carte |
| Décharge électrostatique | 4 kV au contact, 8 kV dans l'air, critère B | Tout point accessible |
| Champ radio | 3 V/m de 80 MHz à 1 GHz, puis au-dessus, critère A | Toute la carte |
| Salves | 1 kV sur l'alimentation, 0,5 kV sur les signaux, critère B | Câbles qui peuvent dépasser 3 m |
| Radio injectée | 3 V de 150 kHz à 80 MHz, critère A | Câbles longs |
| Surtension | 1 kV entre fils, 2 kV vers la terre, critère B | Secteur |

Critère A : marche normale pendant l'essai. B : gêne passagère, retour seul à la normale. C : il faut intervenir.

## Mesurer un câble avant le laboratoire

Courant de mode commun qui met un câble de longueur `L` (m) à la limite `E`, à la fréquence `f` (MHz) et à la distance `d` (m) :

```
I (µA) = E (µV/m) × d / (1,257 × f × L)          dBµA = 20 × log10(I)
```

Classe B à 10 m : E = 31,6 µV/m de 30 à 230 MHz, 70,8 au-dessus. Exemple : câble de 1 m à 50 MHz, I = 5 µA, soit 14 dBµA. Câble de 0,2 m à
200 MHz : 6,3 µA, soit 16 dBµA. La formule compte déjà la réflexion du sol. Câble plus long que `100 / f` mètres (un tiers d'onde) : prendre `L = 100 / f`.
Donner à `marche.py` la pire fréquence, avec une incertitude d'au moins 6 dB.

Matériel : analyseur de spectre, pince de courant RF, sondes de champ proche. Les sondes servent à trouver la source, pas à donner une marge.

## Ce que le PC ne sait pas dire

À annoncer à l'utilisateur dès le début, car ces points ne sont prouvés que sur la vraie carte :

- le rayonnement au-dessus de 300 MHz, et l'oscillation des nœuds qui commutent ;
- l'immunité : le calcul de décharge compare des protections, il ne prédit pas un blocage ;
- l'appareil branché au bout du câble ;
- les défauts de soudure et l'écart entre cartes.

Le prix d'un laboratoire se demande sur devis. Demander séparément le pré-essai, l'essai complet et un nouvel essai : un pré-essai d'une
demi-journée est souvent la dépense la plus utile.

## Déroulé

1. Remplir `profil.json` **avec l'utilisateur**, champ par champ. Une longueur de câble courte dans la notice retire des essais : la choisir ici.
2. `pieces.csv` : une ligne par référence, la limite et la preuve RoHS lues sur la fiche du fabricant (skills `datasheets` et `lcsc`).
3. `analyse-risques.md` et `amdec.csv`, puis le PDF à signer, une fois la carte figée.
4. Refaire les simulations aux valeurs du profil (un seul état de marche, le pire : les sources de rayonnement s'ajoutent, donc pas deux
   variantes de la même horloge), les enregistrer, corriger la carte tant que `conception` est fermé.
5. Commander, mesurer, fermer les écarts (`carte`), préparer l'essai (`labo`).
6. Après le rapport : déclaration signée, marquage, filières, annonce (`vente`).
7. Toute modification ensuite repasse par les verrous : les preuves périmées disent lesquels.
