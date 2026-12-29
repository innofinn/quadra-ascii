"""Erreurs et anomalies remontées par la bibliothèque."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Anomalie:
    """Problème non bloquant, trouvé à la lecture tolérante ou par `controler`."""

    texte: str
    ligne: int | None = None
    """Numéro de ligne dans le fichier lu (à partir de 1), None pour un objet créé en mémoire."""

    def __str__(self) -> str:
        return self.texte if self.ligne is None else f"Ligne {self.ligne} : {self.texte}"


class ErreurQuadra(ValueError):
    """Classe de base des erreurs de la bibliothèque."""


class ErreurLecture(ErreurQuadra):
    """Le contenu lu ne respecte pas le format."""

    def __init__(self, anomalie: Anomalie) -> None:
        super().__init__(str(anomalie))
        self.anomalie = anomalie


class ErreurEcriture(ErreurQuadra):
    """Une valeur ne peut pas être écrite sans perte dans le format."""
