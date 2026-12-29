"""Modèle objet : une écriture porte ses ventilations, ses règlements et ses champs libres."""

from __future__ import annotations

import dataclasses
import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, ClassVar, Literal

from . import _champs as c
from .erreurs import Anomalie, ErreurEcriture

Axe = Literal["A", "B"]
_TYPE_PAR_AXE = {"A": "I", "B": "B"}
_AXE_PAR_TYPE = {type_: axe for axe, type_ in _TYPE_PAR_AXE.items()}


class _Ligne:
    """Ce qui est commun à toute ligne : son origine dans le fichier lu."""

    numero_ligne: int | None = None
    """Numéro de ligne dans le fichier lu, None si l'objet a été créé en mémoire."""
    _fin: str | None = None  # fin de ligne d'origine
    _brut: str | None = None  # contenu d'origine

    def _rendre(self) -> str:
        raise NotImplementedError

    def _lignes(self) -> list[tuple[_Ligne, str]]:
        return [(self, self._rendre())]


@dataclass
class LigneBrute(_Ligne):
    """Ligne que cette version ne modélise pas (compte, centre, ligne vide…), conservée telle quelle."""

    contenu: str

    def _rendre(self) -> str:
        try:
            c.verifier_texte(self.contenu)
        except ValueError as e:
            raise ErreurEcriture(f"LigneBrute : {e}") from None
        return self.contenu


@dataclass(kw_only=True)
class _Enregistrement(_Ligne):
    """Ligne à positions fixes.

    La ligne d'origine est conservée : à l'écriture, seules les zones des champs modifiés
    sont remplacées. Les zones réservées ou inconnues ne sont donc jamais perdues.
    """

    _LONGUEUR_MIN: ClassVar[int] = 1

    def __post_init__(self) -> None:
        self._origine: dict[str, Any] = {}

    @classmethod
    def _champs(cls) -> dict[str, c.Champ]:
        return {f.name: f.metadata["champ"] for f in dataclasses.fields(cls) if "champ" in f.metadata}

    def _type(self) -> str:
        raise NotImplementedError

    def _nom(self) -> str:
        origine = f" (ligne {self.numero_ligne})" if self.numero_ligne else ""
        return f"{type(self).__name__}{origine}"

    def _charger(self, brut: str, numero: int | None) -> list[Anomalie]:
        """Initialise l'objet depuis une ligne ; un champ illisible garde sa valeur par défaut."""
        self._brut, self.numero_ligne = brut, numero
        return self._relire(self._champs())

    def _relire(self, champs: dict[str, c.Champ]) -> list[Anomalie]:
        assert self._brut is not None
        anomalies = []
        for nom, champ in champs.items():
            zone = self._brut[champ.zone].ljust(champ.longueur)
            try:
                valeur = champ.lire(zone)
            except ValueError as e:
                valeur = None
                anomalies.append(Anomalie(f"{nom} (position {champ.position}) : {e}", self.numero_ligne))
            setattr(self, nom, valeur)
            self._origine[nom] = valeur
        return anomalies

    def _composer(self, verifier: bool) -> str:
        neuf = self._brut is None
        ligne = " " * self._LONGUEUR_MIN if self._brut is None else self._brut
        ligne = self._type() + ligne[1:]
        for nom, champ in self._champs().items():
            valeur = getattr(self, nom)
            if not neuf and valeur == self._origine[nom]:
                continue
            vide = valeur is None or valeur == ""
            if vide and champ.obligatoire and verifier:
                raise ErreurEcriture(f"{self._nom()} : {nom} est obligatoire")
            if vide and neuf:
                continue
            try:
                zone = " " * champ.longueur if vide else champ.formater(valeur, champ.longueur)
            except ValueError as e:
                raise ErreurEcriture(f"{self._nom()} : {nom} : {e}") from None
            ligne = _remplacer(ligne, champ.position, zone)
        return ligne

    def _rendre(self) -> str:
        return self._composer(verifier=True)

    def zone(self, position: int, longueur: int) -> str:
        """Texte brut d'une zone (position à partir de 1), y compris non modélisée."""
        _verifier_zone(position, longueur)
        return self._composer(verifier=False)[position - 1:position - 1 + longueur].ljust(longueur)

    def ecrire_zone(self, position: int, longueur: int, texte: str = "") -> None:
        """Remplace une zone brute, complétée par des espaces ; les champs concernés sont relus.

        Sans `texte`, la zone est effacée. Utile pour les logiciels qui rangent leurs propres
        données dans des zones réservées.
        """
        _verifier_zone(position, longueur)
        if position == 1:
            raise ErreurEcriture("la position 1 (type d'enregistrement) n'est pas modifiable")
        try:
            c.verifier_texte(texte)
        except ValueError as e:
            raise ErreurEcriture(f"{self._nom()} : zone {position} : {e}") from None
        if len(texte) > longueur:
            raise ErreurEcriture(f"{self._nom()} : zone {position} : {texte!r} dépasse {longueur} caractères")
        # Fige d'abord les modifications en cours, pour ne pas les perdre ni perdre les champs illisibles.
        ligne = self._composer(verifier=False)
        self._origine = {nom: getattr(self, nom) for nom in self._champs()}
        self._brut = _remplacer(ligne, position, texte.ljust(longueur))
        self._relire({nom: champ for nom, champ in self._champs().items()
                      if champ.position < position + longueur and position < champ.position + champ.longueur})


def _verifier_zone(position: int, longueur: int) -> None:
    if position < 1 or longueur < 1:
        raise ErreurEcriture("position et longueur doivent être supérieures ou égales à 1")


def _remplacer(ligne: str, position: int, zone: str) -> str:
    ligne = ligne.ljust(position - 1 + len(zone))
    return ligne[:position - 1] + zone + ligne[position - 1 + len(zone):]


@dataclass
class ChampsLibres(_Ligne):
    """Enregistrement Y (sous une écriture) ou Z (sous un règlement) : `Nom_du_champ=valeur`.

    Les noms sont ceux de la table Ecritures de la base Quadra ; ils ne sont pas vérifiés.
    Expérimental : conforme à la documentation, pas encore vérifié sur des fichiers réels.
    """

    valeurs: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._origine: dict[str, str] | None = None
        self._lettre = "Y"

    def _charger(self, brut: str, numero: int | None) -> list[Anomalie]:
        self._brut, self.numero_ligne, self._lettre = brut, numero, brut[:1]
        anomalies = []
        morceaux = brut.rstrip(" ").split(";")
        if morceaux[0] != self._lettre:
            anomalies.append(Anomalie(f"« {self._lettre}; » attendu en début de ligne", numero))
        for morceau in morceaux[1:]:
            nom, egal, valeur = morceau.partition("=")
            if not morceau:
                continue
            if not egal or not nom or nom in self.valeurs:
                anomalies.append(Anomalie(f"champ libre illisible ou en double : {morceau!r}", numero))
                continue
            self.valeurs[nom] = valeur
        self._origine = dict(self.valeurs)
        return anomalies

    def _rendre(self) -> str:
        if self._brut is not None and self.valeurs == self._origine:
            return self._lettre + self._brut[1:]
        if not self.valeurs:
            raise ErreurEcriture("ChampsLibres : aucune valeur ; retirez l'objet de la liste")
        for nom, valeur in self.valeurs.items():
            if not isinstance(nom, str) or not isinstance(valeur, str):
                raise ErreurEcriture(f"ChampsLibres : textes attendus, reçu {nom!r}={valeur!r}")
            try:
                c.verifier_texte(nom + valeur)
            except ValueError as e:
                raise ErreurEcriture(f"ChampsLibres : {nom} : {e}") from None
            if not nom or ";" in nom or "=" in nom or ";" in valeur:
                raise ErreurEcriture(f"ChampsLibres : « ; » ou « = » mal placé dans {nom!r}={valeur!r}")
        return ";".join([self._lettre, *(f"{nom}={valeur}" for nom, valeur in self.valeurs.items())])


@dataclass(kw_only=True)
class Ventilation(_Enregistrement):
    """Ligne analytique : type I pour l'axe A, type B pour l'axe B."""

    _LONGUEUR_MIN: ClassVar[int] = 39

    axe: Axe = "A"
    pourcent: Decimal | None = c.pourcent(2)
    montant: Decimal | None = c.montant(7)
    """Montant dans le sens de l'écriture ; négatif si la ventilation est de sens opposé."""
    centre: str = c.texte(20, 10)
    nature: str = c.texte(30, 10)

    def _type(self) -> str:
        if self.axe not in _TYPE_PAR_AXE:
            raise ErreurEcriture(f"{self._nom()} : axe {self.axe!r} invalide, valeurs possibles : A, B")
        return _TYPE_PAR_AXE[self.axe]

    def _charger(self, brut: str, numero: int | None) -> list[Anomalie]:
        self.axe = _AXE_PAR_TYPE[brut[0]]  # type: ignore[assignment]
        return super()._charger(brut, numero)


@dataclass(kw_only=True)
class Reglement(_Enregistrement):
    """Règlement tiers (type R) : échéance, mode de règlement, coordonnées bancaires.

    Expérimental : conforme à la documentation, pas encore vérifié sur des fichiers réels.
    """

    _LONGUEUR_MIN: ClassVar[int] = 93

    date_echeance: dt.date | None = c.jour(2)
    montant: Decimal | None = c.montant(8)
    mode_2: str = c.texte(21, 2)
    journal_banque_2: str = c.texte(23, 2)
    reference_tire: str = c.texte(25, 10)
    rib: str = c.texte(35, 23)
    domiciliation: str = c.texte(58, 20)
    journal_banque_3: str = c.texte(78, 3)
    compte_origine: str = c.texte(81, 8)
    mode_4: str = c.texte(89, 4)
    bon_a_payer: str = c.texte(93, 1)
    iban_4: str = c.texte(94, 4)
    """Zone IBAN, 4 caractères seulement dans la documentation Cegid."""
    bic: str = c.texte(98, 11)
    mandat_sepa: str = c.texte(109, 3)

    champs_libres: list[ChampsLibres] = field(default_factory=list)

    def _type(self) -> str:
        return "R"

    def _lignes(self) -> list[tuple[_Ligne, str]]:
        lignes: list[tuple[_Ligne, str]] = [(self, self._rendre())]
        for libre in self.champs_libres:
            libre._lettre = "Z"
            lignes += libre._lignes()
        return lignes


@dataclass(kw_only=True)
class Ecriture(_Enregistrement):
    """Écriture comptable (type M) avec tout ce qui la complète dans le fichier.

    Certaines informations ont plusieurs emplacements dans le format. Les propriétés `journal`,
    `libelle` et `numero_piece` s'en occupent ; les champs suffixés (`journal_2`, `journal_3`…)
    donnent accès à chaque emplacement.
    """

    _LONGUEUR_MIN: ClassVar[int] = 146

    compte: str = c.texte(2, 8, obligatoire=True)
    journal_2: str = c.texte(10, 2, obligatoire=True)
    folio: str = c.texte(12, 3, defaut="000", obligatoire=True)
    date: dt.date | None = c.jour(15, obligatoire=True)
    code_libelle: str = c.texte(21, 1)
    libelle_20: str = c.texte(22, 20)
    sens: str = c.choix(42, "DC", obligatoire=True)
    montant: Decimal | None = c.montant(43, obligatoire=True)
    contrepartie: str = c.texte(56, 8)
    date_echeance: dt.date | None = c.jour(64)
    lettrage: str = c.texte(70, 2)
    code_statistique: str = c.texte(72, 3)
    piece_5: str = c.texte(75, 5)
    code_affaire: str = c.texte(80, 10)
    quantite: str = c.texte(90, 10)
    """Texte brut : la documentation ne précise pas le nombre de décimales."""
    piece_8: str = c.texte(100, 8)
    devise: str = c.texte(108, 3)
    journal_3: str = c.texte(111, 3)
    tva_geree: str = c.texte(114, 1)
    code_tva_1: str = c.texte(115, 1)
    methode_tva: str = c.texte(116, 1)
    libelle_30: str = c.texte(117, 30)
    code_tva_2: str = c.texte(147, 2)
    piece_10: str = c.texte(149, 10)
    montant_devise: Decimal | None = c.montant(169)
    piece_jointe: str = c.texte(182, 12)
    quantite_2: str = c.texte(194, 10)
    num_uniq: str = c.texte(204, 10)
    code_operateur: str = c.texte(214, 4)
    date_systeme: str = c.texte(218, 14)
    piece_20: str = c.texte(232, 20)

    ventilations: list[Ventilation] = field(default_factory=list)
    reglements: list[Reglement] = field(default_factory=list)
    champs_libres: list[ChampsLibres] = field(default_factory=list)

    def __post_init__(self) -> None:
        super().__post_init__()
        self._ordre: list[str] = []  # ordre des compléments dans le fichier lu

    @classmethod
    def creer(cls, *, journal: str, libelle: str = "", numero_piece: str = "", **champs: Any) -> Ecriture:
        """Crée une écriture en répartissant journal, libellé et n° de pièce dans leurs emplacements."""
        ecriture = cls(**champs)
        ecriture.journal = journal
        if libelle:
            ecriture.libelle = libelle
        if numero_piece:
            ecriture.numero_piece = numero_piece
        return ecriture

    @property
    def journal(self) -> str:
        """Code journal, sur 3 caractères s'il est renseigné ainsi, sinon sur 2."""
        return self.journal_3 or self.journal_2

    @journal.setter
    def journal(self, valeur: str) -> None:
        self.journal_2 = valeur[:2]  # obligatoire même si le journal est renseigné sur 3
        self.journal_3 = valeur if len(valeur) > 2 else ""

    @property
    def libelle(self) -> str:
        """Libellé sur 30 caractères s'il est renseigné, sinon sur 20."""
        return self.libelle_30 or self.libelle_20

    @libelle.setter
    def libelle(self, valeur: str) -> None:
        self.libelle_20 = valeur[:20].rstrip(" ")
        self.libelle_30 = valeur

    @property
    def numero_piece(self) -> str:
        """Numéro de pièce, selon la priorité documentée : 20, 10, 8 puis 5 caractères."""
        return self.piece_20 or self.piece_10 or self.piece_8 or self.piece_5

    @numero_piece.setter
    def numero_piece(self, valeur: str) -> None:
        self.piece_5 = self.piece_8 = self.piece_10 = self.piece_20 = ""
        if len(valeur) <= 8:
            self.piece_8 = valeur
        elif len(valeur) <= 10:
            self.piece_10 = valeur
        else:
            self.piece_20 = valeur

    def ventiler(self, centre: str, nature: str = "", *, axe: Axe = "A",
                 montant: Decimal | int | None = None, pourcent: Decimal | int | None = None) -> Ventilation:
        """Ajoute une ventilation, par défaut pour le montant de l'écriture.

        Sans `pourcent`, reprend les valeurs observées dans un fichier Quadra : 0 sur l'axe A,
        100 sur l'axe B. La documentation ne dit pas comment Quadra les interprète.
        """
        if pourcent is None:
            pourcent = 100 if axe == "B" else 0
        ventilation = Ventilation(axe=axe, centre=centre, nature=nature, pourcent=Decimal(pourcent),
                                  montant=self.montant if montant is None else Decimal(montant))
        self.ventilations.append(ventilation)
        return ventilation

    def _type(self) -> str:
        return "M"

    def _complements(self) -> dict[str, list[Any]]:
        # Ordre d'écriture par défaut : Y et R doivent suivre immédiatement le M.
        return {"Y": self.champs_libres, "R": self.reglements, "I": self.ventilations}

    def _ajouter_lu(self, categorie: str, complement: _Ligne) -> None:
        self._complements()[categorie].append(complement)
        self._ordre.append(categorie)

    def _lignes(self) -> list[tuple[_Ligne, str]]:
        for libre in self.champs_libres:
            libre._lettre = "Y"
        restants = {categorie: list(liste) for categorie, liste in self._complements().items()}
        # Un complément sans emplacement d'origine se place après les autres de sa catégorie.
        emplacements = list(self._ordre)
        for rang, (categorie, liste) in enumerate(restants.items()):
            manquants = [categorie] * (len(liste) - emplacements.count(categorie))
            avant = list(restants)[:rang + 1]
            if categorie in emplacements:
                index = len(emplacements) - emplacements[::-1].index(categorie)
            else:
                index = next((i for i, autre in enumerate(emplacements) if autre not in avant), len(emplacements))
            emplacements[index:index] = manquants
        lignes: list[tuple[_Ligne, str]] = [(self, self._rendre())]
        for categorie in emplacements:
            if restants[categorie]:
                lignes += restants[categorie].pop(0)._lignes()
        return lignes


Element = Ecriture | LigneBrute
