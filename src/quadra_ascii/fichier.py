"""Lecture et écriture d'un fichier complet."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path

from ._champs import ENCODAGE, ERREURS_ENCODAGE
from .erreurs import Anomalie, ErreurLecture
from .modele import ChampsLibres, Ecriture, Element, LigneBrute, Reglement, Ventilation, _Ligne

FIN_DE_LIGNE = "\r\n"


class FichierQuadra:
    """Contenu d'un fichier ASCII Quadra.

    `elements` contient, dans l'ordre du fichier, les écritures et les lignes non modélisées.
    """

    def __init__(self, elements: Iterable[Element] = ()) -> None:
        self.elements: list[Element] = list(elements)
        self.anomalies: list[Anomalie] = []
        """Problèmes rencontrés par une lecture avec `strict=False`."""
        self.fin_de_ligne = FIN_DE_LIGNE

    @property
    def ecritures(self) -> tuple[Ecriture, ...]:
        """Les écritures seules. Pour en ajouter ou en retirer, modifier `elements`."""
        return tuple(e for e in self.elements if isinstance(e, Ecriture))

    def ajouter(self, *elements: Element) -> None:
        self.elements.extend(elements)

    @classmethod
    def depuis_octets(cls, octets: bytes, *, strict: bool = True) -> FichierQuadra:
        """Lit le contenu d'un fichier déjà en mémoire. Voir `lire`."""
        fichier = cls()
        # Pas de str.splitlines : il couperait aussi sur d'autres caractères de contrôle.
        morceaux = re.split(r"(\r?\n)", octets.decode(ENCODAGE, ERREURS_ENCODAGE))
        if len(morceaux) > 1:
            fichier.fin_de_ligne = morceaux[1]
        if morceaux[-1] == "":
            morceaux.pop()
        else:
            morceaux.append("")

        ecriture: Ecriture | None = None
        dernier: _Ligne | None = None
        for numero, (brut, fin) in enumerate(zip(morceaux[::2], morceaux[1::2], strict=True), start=1):
            type_ = brut[:1]
            ligne: _Ligne
            anomalies: list[Anomalie] = []
            if type_ == "M":
                ligne = ecriture = Ecriture()
                fichier.elements.append(ecriture)
                anomalies = ecriture._charger(brut, numero)
            elif type_ in ("I", "B") and ecriture:
                ligne = ventilation = Ventilation()
                anomalies = ventilation._charger(brut, numero)
                ecriture._ajouter_lu("I", ventilation)
            elif type_ == "R" and ecriture:
                ligne = reglement = Reglement()
                anomalies = reglement._charger(brut, numero)
                ecriture._ajouter_lu("R", reglement)
            elif type_ == "Y" and ecriture:
                ligne = libre = ChampsLibres()
                anomalies = libre._charger(brut, numero)
                ecriture._ajouter_lu("Y", libre)
            elif type_ == "Z" and isinstance(dernier, Reglement):
                ligne = libre = ChampsLibres()
                anomalies = libre._charger(brut, numero)
                dernier.champs_libres.append(libre)
            else:
                if type_ and type_ in "IBRYZ":
                    parent = "règlement (R)" if type_ == "Z" else "écriture (M)"
                    anomalies = [Anomalie(f"ligne {type_} sans {parent} au-dessus", numero)]
                ligne = brute = LigneBrute(brut)
                ligne.numero_ligne = numero
                fichier.elements.append(brute)
                ecriture = None
            ligne._fin = fin
            # Plusieurs lignes Z peuvent se suivre sous le même règlement.
            if not (type_ == "Z" and isinstance(ligne, ChampsLibres)):
                dernier = ligne
            if anomalies and strict:
                raise ErreurLecture(anomalies[0])
            fichier.anomalies += anomalies
        return fichier

    def vers_octets(self) -> bytes:
        """Contenu du fichier. Lève `ErreurEcriture` plutôt que de tronquer une valeur."""
        lignes = [ligne for element in self.elements for ligne in element._lignes()]
        morceaux = []
        for index, (objet, texte) in enumerate(lignes):
            fin = self.fin_de_ligne if objet._fin is None else objet._fin
            if not fin and index < len(lignes) - 1:  # ex-dernière ligne, sans retour à la ligne
                fin = self.fin_de_ligne
            morceaux.append(texte + fin)
        return "".join(morceaux).encode(ENCODAGE, ERREURS_ENCODAGE)

    def ecrire(self, chemin: str | os.PathLike[str]) -> None:
        """Écrit le fichier. En cas d'erreur de format, un fichier existant n'est pas touché."""
        octets = self.vers_octets()
        Path(chemin).write_bytes(octets)


def lire(chemin: str | os.PathLike[str], *, strict: bool = True) -> FichierQuadra:
    """Lit un fichier ASCII Quadra.

    Avec `strict=True`, la première anomalie de format lève `ErreurLecture`. Avec `strict=False`,
    les anomalies sont listées dans `FichierQuadra.anomalies` : un champ illisible vaut None, mais
    son contenu d'origine reste accessible par `zone()` et est réécrit tel quel.
    """
    return FichierQuadra.depuis_octets(Path(chemin).read_bytes(), strict=strict)
