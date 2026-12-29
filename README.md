# quadra-ascii

Lire, manipuler et générer en Python les fichiers ASCII d'import de **Quadra Comptabilité** (Cegid,
anciennement QuadraCOMPTA / Quadratus).

Dans ces fichiers, une écriture est éclatée sur plusieurs lignes : l'écriture (`M`), ses lignes analytiques
(`I`, `B`), ses règlements (`R`), ses champs libres (`Y`, `Z`). La bibliothèque les rassemble en **un seul
objet**, puis refait l'éclatement à l'écriture.

> Projet indépendant, sans lien avec Cegid. Quadra et Cegid sont des marques de leurs propriétaires.

## Niveau de confiance

Version bêta. Le format est utilisé en production depuis plus d'un an par les outils dont cette bibliothèque est
issue. La bibliothèque en est une réécriture, vérifiée sur des fichiers réels. L'import dans Quadra des fichiers
qu'elle génère est en cours de validation avec un service comptable ; la version 1.0 suivra cette validation.

| Enregistrements | Confiance | Vérifié sur |
|---|---|---|
| Écritures et analytique (`M`, `I`, `B`) | **Élevée** | Fichiers réels, et comparaison avec un outil existant |
| Autres lignes, conservées telles quelles | **Élevée** | Tests automatiques d'aller-retour |
| Règlements et champs libres (`R`, `Y`, `Z`) | **Expérimental** | Données inventées d'après la documentation |

Si vous utilisez `R`, `Y` ou `Z`, essayez d'abord l'import dans un dossier de test Quadra. Vos retours sont les
bienvenus, que cela fonctionne ou non : ouvrez un ticket, avec des données anonymisées.

## Installation

```
pip install quadra-ascii
```

Python 3.10 ou plus, aucune dépendance.

## Générer un fichier

```python
from datetime import date
from decimal import Decimal
from quadra_ascii import Ecriture, FichierQuadra, controler

charge = Ecriture.creer(compte="60110000", journal="ACH", date=date(2026, 1, 31),
                        libelle="Fournitures", sens="D", montant=Decimal("100.00"))
charge.ventiler("CENTRE1", montant=Decimal("60.00"))
charge.ventiler("CENTRE2", montant=Decimal("40.00"))
charge.ventiler("PROJET1", axe="B")          # par défaut, tout le montant

fournisseur = Ecriture.creer(compte="40100000", journal="ACH", date=date(2026, 1, 31),
                             libelle="Fournitures", sens="C", montant=Decimal("100.00"))

fichier = FichierQuadra([charge, fournisseur])
for anomalie in controler(fichier.ecritures):
    print(anomalie)
fichier.ecrire("achats.txt")
```

## Lire et modifier un fichier

```python
from quadra_ascii import lire

fichier = lire("achats.txt")
for ecriture in fichier.ecritures:
    print(ecriture.compte, ecriture.date, ecriture.sens, ecriture.montant, ecriture.libelle)
    for v in ecriture.ventilations:
        print("   ", v.axe, v.centre, v.nature, v.montant)
        if v.centre == "CENTRE2":
            v.centre = "CENTRE3"
fichier.ecrire("achats_corriges.txt")
```

## Ce qui est garanti

- **Rien n'est perdu.** Un fichier relu puis réécrit sans modification est identique à l'octet près. Quand vous
  modifiez un champ, seule sa zone change ; les zones réservées et les lignes inconnues sont conservées.
- **Rien n'est tronqué en silence.** Une valeur trop longue, un caractère hors Windows-1252 ou un montant à plus
  de deux décimales lève `ErreurEcriture`, et un fichier existant n'est pas écrasé.
- **Montants en `Decimal`**, jamais en `float`.

Pour dupliquer une écriture lue, utilisez `copy.deepcopy` : `dataclasses.replace` ne reprend pas les zones non
modélisées.

## Fichiers non conformes

Par défaut, `lire` lève `ErreurLecture` à la première anomalie. Avec `lire(chemin, strict=False)`, elles sont
listées dans `fichier.anomalies`. Les variantes propres à d'autres logiciels, plus ou moins
proches du format Quadra, sont hors du périmètre. Pour les traiter vous-même, `zone()` lit et `ecrire_zone()`
remplace le texte brut à une position donnée.

```python
fichier = lire("achats.txt", strict=False)
ecriture = fichier.ecritures[0]
print(ecriture.zone(159, 10))
ecriture.ecrire_zone(159, 10)                # efface la zone
```

## Enregistrements pris en charge

| Type | Contenu | Dans la bibliothèque |
|---|---|---|
| `M` | Écriture comptable | `Ecriture` |
| `I` | Ligne analytique, axe A | `Ecriture.ventilations` |
| `B` | Ligne analytique, axe B | `Ecriture.ventilations` |
| `R` | Règlement tiers (expérimental) | `Ecriture.reglements` |
| `Y`, `Z` | Champs libres d'une écriture, d'un règlement (expérimental) | `champs_libres` |
| `C`, `X`, `A`, `N`, `D` | Comptes, centres, natures, désignations | conservés tels quels (`LigneBrute`) |

Les positions suivent la documentation Cegid de 08/2023
([copie sur le wiki Dolibarr](https://wiki.dolibarr.org/images/f/fd/KB0014530_-_Fichier_d%27entr%C3%A9e_ASCII.pdf)).
Le type `B` n'y figure pas : il est déduit de fichiers réels, comme les pourcentages écrits par défaut (0 sur
l'axe A, 100 sur l'axe B). Les quantités restent du texte, leur nombre de décimales n'étant pas documenté.

## Développement

```
uv sync
uv run pytest
uv run ruff check
uv run mypy
```

N'ajoutez jamais de vrai fichier d'écritures au dépôt : les tests utilisent des données fictives.

## Publier une version

1. Une seule fois : sur PyPI, déclarer un « Trusted Publisher » (projet `quadra-ascii`, propriétaire `innofinn`, workflow `publier.yml`,
   environnement `pypi`), et créer l'environnement `pypi` dans les réglages du dépôt GitHub.
2. Mettre à jour `__version__` dans `src/quadra_ascii/__init__.py` et `CHANGELOG.md`.
3. Créer sur GitHub une release dont le tag est `v` suivi de la version, par exemple `v0.1.0`.

## Auteur et licence

Conçue par Laurent Bertaux. © 2026 Innofinn, sous licence [MIT](https://github.com/innofinn/quadra-ascii/blob/main/LICENSE).
