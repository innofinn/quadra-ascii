"""Contrôles comptables, indépendants de la lecture et de l'écriture."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from .erreurs import Anomalie
from .modele import Ecriture

_ZERO = Decimal(0)


def controler(ecritures: Iterable[Ecriture]) -> list[Anomalie]:
    """Signale les écritures incomplètes, mal ventilées ou déséquilibrées.

    - sens et montant présents ;
    - pour chaque axe ventilé, somme des ventilations égale au montant de l'écriture ;
    - débit égal au crédit par journal, folio et mois.
    """
    anomalies = []
    soldes: dict[tuple[str, str, str], Decimal] = defaultdict(Decimal)
    for ecriture in ecritures:
        ligne = ecriture.numero_ligne
        if ecriture.montant is None or ecriture.sens not in ("D", "C"):
            anomalies.append(Anomalie(f"compte {ecriture.compte} : sens ou montant manquant", ligne))
            continue
        mois = f"{ecriture.date:%m/%Y}" if ecriture.date else "sans date"
        soldes[ecriture.journal, ecriture.folio, mois] += (
            ecriture.montant if ecriture.sens == "D" else -ecriture.montant)

        totaux: dict[str, Decimal] = defaultdict(Decimal)
        for ventilation in ecriture.ventilations:
            totaux[ventilation.axe] += ventilation.montant or _ZERO
        for axe, total in sorted(totaux.items()):
            if total != ecriture.montant:
                anomalies.append(Anomalie(
                    f"compte {ecriture.compte} : {total} ventilé sur l'axe {axe} pour une écriture "
                    f"de {ecriture.montant}", ligne))

    for (journal, folio, mois), solde in soldes.items():
        if solde:
            anomalies.append(Anomalie(
                f"journal {journal}, folio {folio}, {mois} : déséquilibre de {abs(solde)} "
                f"au {'débit' if solde > 0 else 'crédit'}"))
    return anomalies
