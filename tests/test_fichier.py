from datetime import date
from decimal import Decimal

import pytest

from quadra_ascii import (
    ChampsLibres,
    Ecriture,
    ErreurEcriture,
    ErreurLecture,
    FichierQuadra,
    LigneBrute,
    Reglement,
    Ventilation,
    lire,
)


def ligne(longueur, *zones):
    """Ligne construite à la main, indépendamment de la bibliothèque : (position, texte)."""
    texte = [" "] * longueur
    for position, valeur in zones:
        texte[position - 1:position - 1 + len(valeur)] = valeur
    return "".join(texte)


M = ligne(
    260, (1, "M"), (2, "60110000"), (10, "AC"), (12, "001"), (15, "310126"), (22, "Achat été"), (42, "D"),
    (43, "+000000012345"), (56, "40100000"), (64, "280226"), (70, "AA"), (72, "STA"), (75, "PIEC5"),
    (80, "AFFAIRE"), (90, "0000000250"), (100, "PIECE008"), (108, "EUR"), (111, "ACH"), (114, "O5D"),
    (117, "Achat été, libellé long"), (147, "12"), (149, "PIECE00010"), (159, "RESERVE"),
    (169, "-000000001000"), (182, "FACT0001.PDF"), (194, "0000000003"), (204, "0000001234"), (214, "LB"),
    (218, "31012026120000"), (232, "PIECE-SUR-20-CARACT."), (255, "FUTUR"))
I1 = ligne(39, (1, "I00000+000000010000"), (20, "CENTRE1"), (30, "NATURE1"))
I2 = ligne(39, (1, "I00000+000000002345"), (20, "CENTRE2"))
B = ligne(39, (1, "B10000+000000012345"), (20, "PROJET"))
R = ligne(111, (1, "R280226+000000012345"), (21, "VI"), (23, "BQ"), (25, "REFTIRE"), (35, "RIB"),
          (58, "MA BANQUE"), (78, "BQ1"), (81, "40100000"), (89, "VIRT"), (93, "O"), (94, "FR76"),
          (98, "BICXXXXX"), (109, "RUM"))
Y = "Y;Champ1=valeur;Champ2="
Z = "Z;Champ=1"
COMPLET = [M, Y, R, Z, I1, I2, B]


def octets(*lignes, fin="\r\n"):
    return "".join(x + fin for x in lignes).encode("cp1252")


def une(*lignes):
    fichier = FichierQuadra.depuis_octets(octets(*lignes))
    return fichier, fichier.ecritures[0]


def sortie(fichier):
    return fichier.vers_octets().decode("cp1252").split("\r\n")[:-1]


def test_lecture_de_tous_les_champs():
    _, e = une(M)
    attendu = dict(
        compte="60110000", journal_2="AC", folio="001", date=date(2026, 1, 31), libelle_20="Achat été", sens="D",
        montant=Decimal("123.45"), contrepartie="40100000", date_echeance=date(2026, 2, 28), lettrage="AA",
        code_statistique="STA", piece_5="PIEC5", code_affaire="AFFAIRE", quantite="0000000250",
        piece_8="PIECE008", devise="EUR", journal_3="ACH", tva_geree="O", code_tva_1="5", methode_tva="D",
        libelle_30="Achat été, libellé long", code_tva_2="12", piece_10="PIECE00010",
        montant_devise=Decimal("-10"), piece_jointe="FACT0001.PDF", quantite_2="0000000003",
        num_uniq="0000001234", code_operateur="LB", date_systeme="31012026120000",
        piece_20="PIECE-SUR-20-CARACT.")
    assert e == Ecriture(**attendu)
    assert (e.journal, e.libelle, e.numero_piece) == ("ACH", "Achat été, libellé long", "PIECE-SUR-20-CARACT.")


def test_complements_rattaches_a_l_ecriture():
    fichier, e = une(*COMPLET)
    assert len(fichier.elements) == 1
    assert [(v.axe, v.centre, v.nature, v.montant, v.pourcent) for v in e.ventilations] == [
        ("A", "CENTRE1", "NATURE1", 100, 0), ("A", "CENTRE2", "", Decimal("23.45"), 0),
        ("B", "PROJET", "", Decimal("123.45"), 100)]
    assert e.champs_libres == [ChampsLibres({"Champ1": "valeur", "Champ2": ""})]
    (r,) = e.reglements
    assert r == Reglement(
        date_echeance=date(2026, 2, 28), montant=Decimal("123.45"), mode_2="VI", journal_banque_2="BQ",
        reference_tire="REFTIRE", rib="RIB", domiciliation="MA BANQUE", journal_banque_3="BQ1",
        compte_origine="40100000", mode_4="VIRT", bon_a_payer="O", iban_4="FR76", bic="BICXXXXX",
        mandat_sepa="RUM", champs_libres=[ChampsLibres({"Champ": "1"})])


@pytest.mark.parametrize("contenu", [
    b"",
    b"\r\n",
    octets(*COMPLET, *COMPLET),
    octets(M, I1, B, R, Z, Z, Y),  # ordre inhabituel
    octets(M, fin="\n"),
    octets(M, I1) + M.encode("cp1252"),  # pas de retour à la ligne final
    octets(M) + M.encode("cp1252") + b"\n" + octets(I1),  # fins de ligne mélangées
    octets("C60110000Compte", M, "", "?? inconnu", M) + b"\x1a",
    octets(M).replace(b"RESERVE", b"\x81\x85\x1c\x0c\x0b  "),  # octets hors CP1252, caractères de contrôle
    octets("M40100000AC000010126 X"),  # ligne courte
])
def test_aller_retour_identique(contenu):
    assert FichierQuadra.depuis_octets(contenu).vers_octets() == contenu


def test_modifier_un_champ_ne_touche_que_sa_zone():
    fichier, e = une(*COMPLET)
    e.montant = Decimal("-1.5")
    e.lettrage = ""
    attendu = M[:42] + "-000000000150" + M[55:69] + "  " + M[71:]
    assert sortie(fichier) == [attendu, *COMPLET[1:]]


def test_ajout_et_retrait_de_complements():
    fichier, e = une(M, Y, I1, B, R)
    e.ventilations.pop(0)
    e.ventiler("NOUV", montant=1)
    e.ventiler("NOUV2", axe="B")
    e.reglements.append(Reglement(montant=Decimal(2)))
    assert [x[0] for x in sortie(fichier)] == ["M", "Y", "B", "I", "B", "R", "R"]

    fichier, e = une(M, I1)
    e.reglements.append(Reglement(montant=Decimal(2), champs_libres=[ChampsLibres({"a": "b"})]))
    e.champs_libres.append(ChampsLibres({"c": "d"}))
    assert [x[0] for x in sortie(fichier)] == ["M", "Y", "R", "Z", "I"]


def test_creation():
    e = Ecriture.creer(compte="60110000", journal="ACH", date=date(2026, 1, 31), sens="D",
                       montant=Decimal("1234.50"), libelle="Un libellé de trente caractères")
    with pytest.raises(ErreurEcriture, match="libelle_30"):
        FichierQuadra([e]).vers_octets()  # 31 caractères : refusé, pas tronqué
    e.libelle = "Un libellé de 27 caractères"
    e.ventiler("CENTRE", "NATURE")
    e.ventiler("PROJET", axe="B")
    assert sortie(FichierQuadra([e])) == [
        ligne(146, (1, "M60110000AC000310126"), (22, "Un libellé de 27 car"), (42, "D+000000123450"),
              (111, "ACH"), (117, "Un libellé de 27 caractères")),
        ligne(39, (1, "I00000+000000123450CENTRE    NATURE")),
        ligne(39, (1, "B10000+000000123450PROJET"))]


@pytest.mark.parametrize("numero, champ", [("12345678", "piece_8"), ("123456789", "piece_10"),
                                           ("12345678901", "piece_20")])
def test_numero_de_piece(numero, champ):
    _, e = une(M)
    e.numero_piece = numero
    assert e.numero_piece == getattr(e, champ) == numero
    assert [e.piece_5, e.piece_8, e.piece_10, e.piece_20].count("") == 3


@pytest.mark.parametrize("champ, valeur", [
    ("compte", "123456789"), ("compte", ""), ("compte", 601), ("date", None), ("date", date(1950, 1, 1)),
    ("montant", 1.5), ("montant", Decimal("1.234")), ("montant", Decimal("1e12")), ("montant", Decimal("NaN")),
    ("montant", None), ("sens", "X"), ("libelle_20", "日本"), ("libelle_20", "a\nb"),
])
def test_valeur_impossible_a_ecrire(champ, valeur):
    fichier, e = une(M)
    setattr(e, champ, valeur)
    with pytest.raises(ErreurEcriture, match=champ):
        fichier.vers_octets()


def test_axe_et_champs_libres_invalides():
    fichier, e = une(M)
    e.ventilations = [Ventilation(axe="C")]
    with pytest.raises(ErreurEcriture, match="axe"):
        fichier.vers_octets()
    e.ventilations = []
    for valeurs in ({}, {"a;b": "c"}, {"a": "b;c"}, {"a": 1}):
        e.champs_libres = [ChampsLibres(valeurs)]
        with pytest.raises(ErreurEcriture):
            fichier.vers_octets()


@pytest.mark.parametrize("lignes, message", [
    ((M, M[:42] + "+00000001234X" + M[55:]), "Ligne 2 : montant"),
    ((M[:14] + "320126" + M[20:],), "Ligne 1 : date"),
    ((I1,), "sans écriture"),
    ((M, I1, Z), "sans règlement"),
    ((M, "C60110000", I1), "Ligne 3"),
    ((M, "Y;sans_egal"), "sans_egal"),
])
def test_lecture_stricte_ou_tolerante(lignes, message):
    contenu = octets(*lignes)
    with pytest.raises(ErreurLecture, match=message):
        FichierQuadra.depuis_octets(contenu)
    fichier = FichierQuadra.depuis_octets(contenu, strict=False)
    assert len(fichier.anomalies) == 1 and message in str(fichier.anomalies[0])
    assert fichier.vers_octets() == contenu


def test_zone_detournee_par_un_autre_logiciel():
    """Des codes analytiques rangés en 159-181, à cheval sur le montant en devise."""
    code = "CENTRE-LONG/PROJET-LONG"
    contenu = octets(M[:158] + code + M[181:])
    fichier = FichierQuadra.depuis_octets(contenu, strict=False)
    (e,) = fichier.ecritures
    assert e.montant_devise is None and e.zone(159, 23) == code
    e.compte = "62510000"
    e.ecrire_zone(159, 23)
    attendu = "M62510000" + M[9:158] + " " * 23 + M[181:]
    assert sortie(fichier) == [attendu]


def test_ecrire_zone_met_a_jour_les_champs():
    _, e = une(M)
    e.lettrage = "ZZ"
    e.ecrire_zone(70, 5, "BBXY")
    assert (e.lettrage, e.code_statistique) == ("BB", "XY")
    with pytest.raises(ErreurEcriture):
        e.ecrire_zone(1, 1, "X")
    with pytest.raises(ErreurEcriture):
        e.ecrire_zone(70, 2, "TROP")


def test_ajout_apres_une_derniere_ligne_sans_retour():
    fichier = FichierQuadra.depuis_octets(M.encode("cp1252"))
    fichier.ajouter(LigneBrute("X"))
    assert fichier.vers_octets() == octets(M, "X")


def test_erreur_d_ecriture_preserve_le_fichier(tmp_path):
    chemin = tmp_path / "quadra.txt"
    chemin.write_bytes(octets(*COMPLET))
    fichier = lire(chemin)
    fichier.ecritures[0].compte = "TROP LONG"
    with pytest.raises(ErreurEcriture):
        fichier.ecrire(chemin)
    assert chemin.read_bytes() == octets(*COMPLET)
