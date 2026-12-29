from datetime import date
from decimal import Decimal

from quadra_ascii import Ecriture, controler


def ecriture(sens, montant, **champs):
    return Ecriture.creer(**{"compte": "60110000", "journal": "AC", "date": date(2026, 1, 31), "sens": sens,
                             "montant": Decimal(montant), **champs})


def test_ecritures_correctes():
    debit = ecriture("D", "10")
    debit.ventiler("C1", montant=12)
    debit.ventiler("C2", montant=-2)  # ventilation de sens opposé
    debit.ventiler("P1", axe="B")
    assert controler([debit, ecriture("C", "10")]) == []


def test_ventilation_incomplete():
    debit = ecriture("D", "10")
    debit.ventiler("C1", montant=Decimal("9.99"))
    (anomalie,) = controler([debit, ecriture("C", "10")])
    assert "9.99 ventilé sur l'axe A" in str(anomalie)


def test_desequilibre_par_journal_folio_et_mois():
    anomalies = controler([ecriture("D", "10"), ecriture("C", "10", journal="OD")])
    assert [str(a) for a in anomalies] == ["journal AC, folio 000, 01/2026 : déséquilibre de 10 au débit",
                                           "journal OD, folio 000, 01/2026 : déséquilibre de 10 au crédit"]


def test_montant_manquant():
    (anomalie,) = controler([Ecriture(compte="1")])
    assert "manquant" in str(anomalie)
