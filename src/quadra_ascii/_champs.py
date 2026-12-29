"""Description des champs à positions fixes.

Chaque champ est déclaré une seule fois, dans la dataclass de son enregistrement. La même
déclaration sert à lire et à écrire : les deux ne peuvent pas se décaler.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

ENCODAGE = "cp1252"
ERREURS_ENCODAGE = "surrogateescape"  # conserve les 5 octets que CP1252 ne définit pas


@dataclasses.dataclass(frozen=True)
class Champ:
    position: int  # numérotée à partir de 1, comme dans la documentation Cegid
    longueur: int
    lire: Callable[[str], Any]
    formater: Callable[[Any, int], str]
    obligatoire: bool = False

    @property
    def zone(self) -> slice:
        return slice(self.position - 1, self.position - 1 + self.longueur)


def verifier_texte(texte: str) -> None:
    if "\n" in texte or "\r" in texte:
        raise ValueError("retour à la ligne interdit")
    for caractere in texte:
        try:
            caractere.encode(ENCODAGE, ERREURS_ENCODAGE)
        except UnicodeEncodeError:
            raise ValueError(f"caractère {caractere!r} absent de l'encodage Windows-1252") from None


def _lire_texte(brut: str) -> str:
    return brut.strip(" ")


def _formater_texte(valeur: Any, longueur: int) -> str:
    if not isinstance(valeur, str):
        raise ValueError(f"texte attendu, reçu {valeur!r}")
    verifier_texte(valeur)
    if len(valeur) > longueur:
        raise ValueError(f"{valeur!r} fait {len(valeur)} caractères, maximum {longueur}")
    return valeur.ljust(longueur)


def _lire_date(brut: str) -> date | None:
    if brut.strip(" ") in ("", "000000"):
        return None
    if not re.fullmatch(r"[0-9]{6}", brut):
        raise ValueError(f"date JJMMAA invalide : {brut!r}")
    annee = int(brut[4:])
    try:
        return date(annee + (1900 if annee >= 70 else 2000), int(brut[2:4]), int(brut[:2]))
    except ValueError:
        raise ValueError(f"date JJMMAA invalide : {brut!r}") from None


def _formater_date(valeur: Any, longueur: int) -> str:
    if not isinstance(valeur, date):
        raise ValueError(f"date attendue, reçu {valeur!r}")
    if not 1970 <= valeur.year <= 2069:
        raise ValueError(f"année {valeur.year} impossible à écrire sur 2 chiffres (1970 à 2069)")
    return valeur.strftime("%d%m%y")


def _centiemes(valeur: Any) -> int:
    # float refusé : 0.1 + 0.2 n'a pas sa place dans une écriture comptable
    if isinstance(valeur, bool) or not isinstance(valeur, (int, Decimal)):
        raise ValueError(f"Decimal ou int attendu, reçu {valeur!r}")
    valeur = Decimal(valeur)
    if not valeur.is_finite():
        raise ValueError(f"nombre fini attendu, reçu {valeur!r}")
    centiemes = valeur * 100
    if centiemes != int(centiemes):
        raise ValueError(f"{valeur} a plus de 2 décimales")
    return int(centiemes)


def _lire_montant(brut: str) -> Decimal | None:
    texte = brut.strip(" ")
    if not texte:
        return None
    if not re.fullmatch(r"[+-]?[0-9]+", texte):
        raise ValueError(f"montant en centimes invalide : {brut!r}")
    return Decimal(int(texte)).scaleb(-2)


def _formater_montant(valeur: Any, longueur: int) -> str:
    centimes = _centiemes(valeur)
    texte = ("-" if centimes < 0 else "+") + str(abs(centimes)).zfill(longueur - 1)
    if len(texte) > longueur:
        raise ValueError(f"montant {valeur} trop grand")
    return texte


def _lire_pourcent(brut: str) -> Decimal | None:
    texte = brut.strip(" ")
    if not texte:
        return None
    if not re.fullmatch(r"[0-9]+", texte):
        raise ValueError(f"pourcentage invalide : {brut!r}")
    return Decimal(int(texte)).scaleb(-2)


def _formater_pourcent(valeur: Any, longueur: int) -> str:
    centiemes = _centiemes(valeur)
    if not 0 <= centiemes <= 10000:
        raise ValueError(f"pourcentage {valeur} hors de 0 à 100")
    return str(centiemes).zfill(longueur)


def _declarer(champ: Champ, defaut: Any) -> Any:
    return dataclasses.field(default=defaut, metadata={"champ": champ})


def texte(position: int, longueur: int, *, defaut: str = "", obligatoire: bool = False) -> Any:
    return _declarer(Champ(position, longueur, _lire_texte, _formater_texte, obligatoire), defaut)


def choix(position: int, valeurs: str, *, obligatoire: bool = False) -> Any:
    """Champ d'un caractère parmi `valeurs`."""

    def controler(valeur: Any) -> None:
        if valeur not in ("", *valeurs):
            raise ValueError(f"{valeur!r} invalide, valeurs possibles : {', '.join(valeurs)}")

    def lire(brut: str) -> str:
        valeur = _lire_texte(brut)
        controler(valeur)
        return valeur

    def formater(valeur: Any, longueur: int) -> str:
        controler(valeur)
        return _formater_texte(valeur, longueur)

    return _declarer(Champ(position, 1, lire, formater, obligatoire), "")


def jour(position: int, *, obligatoire: bool = False) -> Any:
    return _declarer(Champ(position, 6, _lire_date, _formater_date, obligatoire), None)


def montant(position: int, *, obligatoire: bool = False) -> Any:
    return _declarer(Champ(position, 13, _lire_montant, _formater_montant, obligatoire), None)


def pourcent(position: int) -> Any:
    return _declarer(Champ(position, 5, _lire_pourcent, _formater_pourcent), None)
