"""Lire, manipuler et générer les fichiers ASCII d'import de Quadra Comptabilité."""

from .controles import controler
from .erreurs import Anomalie, ErreurEcriture, ErreurLecture, ErreurQuadra
from .fichier import FichierQuadra, lire
from .modele import ChampsLibres, Ecriture, LigneBrute, Reglement, Ventilation

__version__ = "0.1.0"

__all__ = [
    "Anomalie", "ChampsLibres", "Ecriture", "ErreurEcriture", "ErreurLecture", "ErreurQuadra",
    "FichierQuadra", "LigneBrute", "Reglement", "Ventilation", "controler", "lire",
]
