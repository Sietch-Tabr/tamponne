"""Écran Suivi côté Python : dossiers de candidature exposés au QML,
vérification des offres en arrière-plan et actions sur un dossier."""

import contextlib
import logging
from collections.abc import Mapping
from datetime import date
from typing import Any, Final

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    QThread,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices

from src.donnees.candidatures import (
    TYPES_EVENEMENT,
    a_reverifier,
    ajouter_evenement,
    charger_candidatures,
    chemin_archive_pdf,
    depublication_a_signaler,
    dossier_clos,
    evenement_en_double,
    marquer_disponibilite,
    modifier_evenement,
    source_candidature,
    supprimer_candidature,
    supprimer_evenement,
)
from src.gui.presentation import (
    MESSAGE_ECRITURE,
    ContenuDossier,
    contenu_detail,
    contenu_dossier,
    evenement_propose,
    reformater_date_iso,
    texte_offres_non_verifiees,
)
from src.gui.travailleurs import VerificateurDisponibilite
from src.sources import reseau
from src.sources.choisirleservicepublic.extraction import DETAIL_VIDE
from src.types import Candidature

journal = logging.getLogger(__name__)

type _Index = QModelIndex | QPersistentModelIndex

_ROLES: Final[Mapping[int, bytes]] = {
    Qt.ItemDataRole.UserRole + 1: b"reference",
    Qt.ItemDataRole.UserRole + 2: b"titre",
    Qt.ItemDataRole.UserRole + 3: b"employeurLieu",
    Qt.ItemDataRole.UserRole + 4: b"statut",
    Qt.ItemDataRole.UserRole + 5: b"tampons",
    Qt.ItemDataRole.UserRole + 6: b"joursSansNouvelles",
    Qt.ItemDataRole.UserRole + 7: b"disponible",
    Qt.ItemDataRole.UserRole + 8: b"depublicationASignaler",
    Qt.ItemDataRole.UserRole + 9: b"depublieeLe",
    Qt.ItemDataRole.UserRole + 10: b"archivePresente",
    Qt.ItemDataRole.UserRole + 11: b"clos",
}

LIBELLE_VERIFIER = "Vérifier les offres"


def date_du_jour() -> date:
    """Date de référence des jours sans nouvelles (remplaçable pour les
    captures de comparaison avec la maquette, datée du 04/10/2026)."""
    return date.today()


def titre_ecran(total: int) -> str:
    """Titre de l'écran Suivi, au pluriel seulement s'il y a plusieurs dossiers."""
    return "Dossiers en cours" if total > 1 else "Dossier en cours"


def nombre_dossiers(total: int) -> str:
    """Texte du compteur sous le titre « Dossiers en cours »."""
    pluriel = "s" if total > 1 else ""
    return f"{total} candidature{pluriel} suivie{pluriel}"


class ModeleDossiers(QAbstractListModel):
    """Dossiers de suivi, le plus récemment suivi en premier."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._dossiers: list[ContenuDossier] = []

    def definir(self, dossiers: list[ContenuDossier]) -> None:
        """Remplace tous les dossiers affichés."""
        self.beginResetModel()
        self._dossiers = dossiers
        self.endResetModel()

    def rowCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._dossiers)

    def roleNames(self) -> dict[int, QByteArray]:
        return {role: QByteArray(nom) for role, nom in _ROLES.items()}

    def data(self, index: _Index, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or role not in _ROLES:
            return None
        dossier = self._dossiers[index.row()]
        nom = _ROLES[role]
        if nom == b"tampons":
            return [
                {
                    "libelle": t.libelle,
                    "date": t.date,
                    "courant": t.courant,
                    "refus": t.refus,
                    "positif": t.positif,
                    "indice": t.indice,
                    "information": t.information,
                }
                for t in dossier.tampons
            ]
        if nom == b"joursSansNouvelles":
            return (
                -1
                if dossier.jours_sans_nouvelles is None
                else dossier.jours_sans_nouvelles
            )
        return {
            b"reference": dossier.reference,
            b"titre": dossier.titre,
            b"employeurLieu": dossier.employeur_lieu,
            b"statut": dossier.statut,
            b"disponible": dossier.disponible,
            b"depublicationASignaler": dossier.depublication_a_signaler,
            b"depublieeLe": dossier.depubliee_le,
            b"archivePresente": dossier.archive_presente,
            b"clos": dossier.clos,
        }[nom]


class ControleurSuivi(QObject):
    """Actions et états de l'écran Suivi (objet `pont.suivi` côté QML)."""

    etat_change = Signal()
    action_echouee = Signal(str)
    """Suppression impossible : message à afficher."""
    """Nombre de dossiers ou état de la vérification modifié."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._modele = ModeleDossiers(self)
        self._nombre = 0
        self._texte_verification = LIBELLE_VERIFIER
        self._avertissement = ""
        self._thread: QThread | None = None
        self._verificateur: VerificateurDisponibilite | None = None
        self._verifiee_le = ""
        self.rafraichir()

    def _lire_modele(self) -> QObject:
        return self._modele

    def _lire_nombre(self) -> int:
        return self._nombre

    def _lire_texte_nombre(self) -> str:
        return nombre_dossiers(self._nombre)

    def _lire_titre(self) -> str:
        return titre_ecran(self._nombre)

    def _lire_verification_en_cours(self) -> bool:
        return self._thread is not None

    def _lire_texte_verification(self) -> str:
        return self._texte_verification

    def _lire_avertissement(self) -> str:
        return self._avertissement

    def _lire_types_evenement(self) -> list[dict[str, str]]:
        return [
            {"cle": cle, "libelle": libelle} for cle, libelle in TYPES_EVENEMENT.items()
        ]

    modele = Property(QObject, _lire_modele, constant=True)
    nombre = Property(int, _lire_nombre, notify=etat_change)
    texte_nombre = Property(str, _lire_texte_nombre, notify=etat_change)
    titre = Property(str, _lire_titre, notify=etat_change)
    verification_en_cours = Property(
        bool, _lire_verification_en_cours, notify=etat_change
    )
    texte_verification = Property(str, _lire_texte_verification, notify=etat_change)
    avertissement = Property(str, _lire_avertissement, notify=etat_change)
    """Offres que la dernière vérification n'a pas pu consulter (vide sinon)."""
    types_evenement = Property(list, _lire_types_evenement, constant=True)
    """Types d'événement proposés dans « Ajouter un événement »."""

    @Slot()
    def rafraichir(self) -> None:
        """Recharge les dossiers depuis `data/candidatures.json`."""
        candidatures = charger_candidatures()
        aujourd_hui = date_du_jour()
        dossiers = [
            contenu_dossier(
                reference,
                candidature,
                aujourd_hui,
                chemin_archive_pdf(reference).exists(),
            )
            for reference, candidature in reversed(list(candidatures.items()))
        ]
        self._modele.definir(dossiers)
        self._nombre = len(dossiers)
        self.etat_change.emit()

    @Slot()
    def verifier_offres(self) -> None:
        """Vérifie en arrière-plan si les offres suivies sont toujours en
        ligne, y compris celles des dossiers ouverts déjà marquées dépubliées
        (un site en panne peut en avoir fait croire une retirée) ; sans effet
        si une vérification tourne déjà ou s'il n'y a rien à vérifier."""
        self._lancer_verification(
            {
                reference: candidature
                for reference, candidature in charger_candidatures().items()
                if candidature.get("disponible", True)
                or depublication_a_signaler(candidature)
            }
        )

    @Slot()
    def verifier_si_necessaire(self) -> None:
        """Vérification automatique, à l'ouverture de l'écran : une fois par
        jour et par lancement, et seulement pour les dossiers encore ouverts
        dont l'offre n'a pas déjà été vérifiée aujourd'hui, ou dépubliée
        depuis peu (une offre retirée n'intéresse plus un dossier clos)."""
        jour = date_du_jour()
        aujourd_hui = jour.isoformat()
        if self._verifiee_le == aujourd_hui:
            return
        self._verifiee_le = aujourd_hui
        a_verifier = {
            reference: candidature
            for reference, candidature in charger_candidatures().items()
            if candidature.get("derniere_verification") != aujourd_hui
            and (
                (candidature.get("disponible", True) and not dossier_clos(candidature))
                or a_reverifier(candidature, jour)
            )
        }
        self._lancer_verification(a_verifier)

    def _lancer_verification(self, candidatures: dict[str, Candidature]) -> None:
        if self._thread is not None or not candidatures:
            return
        self._thread = QThread()
        self._verificateur = VerificateurDisponibilite(candidatures)
        self._verificateur.moveToThread(self._thread)
        self._thread.started.connect(self._verificateur.executer)
        self._verificateur.progression.connect(self._on_progression)
        self._verificateur.resultat.connect(self._on_resultat)
        self._verificateur.resultat.connect(self._thread.quit)
        self._thread.finished.connect(self._on_termine)
        self._texte_verification = "Vérification…"
        self._avertissement = ""
        self.etat_change.emit()
        self._thread.start()

    def _on_progression(self, rang: int, total: int) -> None:
        self._texte_verification = f"Vérification… {rang}/{total}"
        self.etat_change.emit()

    def _on_resultat(self, resultats: dict[str, bool], echecs: dict[str, str]) -> None:
        premiere = next(iter(echecs.values()), "")
        self._avertissement = texte_offres_non_verifiees(len(echecs), premiere)
        try:
            for reference, disponible in resultats.items():
                marquer_disponibilite(reference, disponible)
        except OSError:
            journal.exception("Disponibilité des offres non enregistrée")
            self._avertissement = MESSAGE_ECRITURE
        self.rafraichir()

    def _on_termine(self) -> None:
        # `finished` part un instant avant la fin réelle du fil : le lâcher
        # trop tôt le détruirait encore actif.
        if self._thread is not None:
            self._thread.wait()
        self._thread = None
        self._verificateur = None
        self._texte_verification = LIBELLE_VERIFIER
        self.etat_change.emit()

    def arreter(self) -> None:
        """Abandonne une vérification en cours et attend son fil : détruire un
        `QThread` encore actif fait planter le processus."""
        if self._thread is not None and self._thread.isRunning():
            # Sans cette coupure, quitter attendrait toutes les offres restantes.
            self._thread.requestInterruption()
            reseau.interrompre()
            self._thread.quit()
            self._thread.wait()
            reseau.reprendre()

    @Slot(str)
    def voir_offre(self, reference: str) -> None:
        """Ouvre l'offre en ligne dans le navigateur (liens https uniquement)."""
        candidature = charger_candidatures().get(reference)
        if candidature and candidature["offre_url"].startswith("https://"):
            QDesktopServices.openUrl(QUrl(candidature["offre_url"]))

    @Slot(str, result="QVariantMap")
    def detail(self, reference: str) -> dict[str, Any]:
        """Contenu de la fiche de poste archivée au moment du suivi (aucun
        appel réseau) ; dictionnaire vide si le dossier n'existe plus."""
        candidature = charger_candidatures().get(reference)
        if candidature is None:
            return {}
        contenu = contenu_detail(
            reference,
            candidature["offre_titre"],
            [
                candidature["offre_employeur"],
                candidature.get("offre_localisation") or "",
                source_candidature(candidature),
            ],
            candidature.get("detail") or DETAIL_VIDE,
            candidature["offre_url"],
            chemin_archive_pdf(reference).exists(),
        )
        return {
            "reference": contenu.reference,
            "titre": contenu.titre,
            "sousTitre": contenu.sous_titre,
            "description": contenu.description,
            "informations": [
                {
                    "libelle": libelle,
                    "valeur": valeur,
                    "date": libelle in ("Publiée le", "Date limite"),
                }
                for libelle, valeur in contenu.informations
            ],
            "rubriques": [
                {"titre": titre, "texte": texte} for titre, texte in contenu.rubriques
            ],
            "peutPostuler": bool(contenu.lien_postuler),
            "enLigne": bool(contenu.url),
            "archivePresente": contenu.archive_presente,
        }

    @Slot(str)
    def postuler(self, reference: str) -> None:
        """Ouvre le portail de candidature de l'offre (liens https uniquement)."""
        candidature = charger_candidatures().get(reference)
        if candidature is None:
            return
        lien = (candidature.get("detail") or DETAIL_VIDE).get("lien_postuler") or ""
        if lien.startswith("https://"):
            QDesktopServices.openUrl(QUrl(lien))

    @Slot(str)
    def voir_archive(self, reference: str) -> None:
        """Ouvre la copie PDF archivée de la fiche, si elle existe."""
        chemin = chemin_archive_pdf(reference)
        if chemin.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(chemin)))

    @Slot(str, result=dict)
    def proposition(self, reference: str) -> dict[str, str]:
        """Type et date proposés pour le prochain événement du dossier."""
        candidature = charger_candidatures().get(reference)
        if candidature is None:
            return {}
        type_evenement, date_iso = evenement_propose(candidature, date_du_jour())
        return {"type": type_evenement, "date": date_iso}

    @Slot(str, int, result=dict)
    def evenement(self, reference: str, indice: int) -> dict[str, str]:
        """Événement `indice` de l'historique, pour la fenêtre de modification."""
        candidature = charger_candidatures().get(reference)
        historique = candidature["historique"] if candidature else []
        if not 0 <= indice < len(historique):
            return {}
        evenement = historique[indice]
        return {
            "type": evenement["type"],
            "date": evenement["date"],
            "note": evenement.get("note", ""),
            "libelle": TYPES_EVENEMENT.get(evenement["type"], evenement["type"]),
            "dateAffichee": reformater_date_iso(evenement["date"]),
        }

    def _verifier(
        self, reference: str, type_evenement: str, date_iso: str, sauf: int | None
    ) -> str:
        candidature = charger_candidatures().get(reference)
        if candidature is None:
            return "Ce dossier n'existe plus."
        if type_evenement not in TYPES_EVENEMENT:
            return "Type d'événement inconnu."
        if evenement_en_double(candidature, type_evenement, date_iso, sauf):
            libelle = TYPES_EVENEMENT[type_evenement]
            return (
                f"Déjà tamponné\u00a0: un événement «\u00a0{libelle}\u00a0»"
                " existe à cette date."
            )
        return ""

    @Slot(str, str, str, str, result=str)
    def ajouter_evenement(
        self, reference: str, type_evenement: str, date_iso: str, note: str
    ) -> str:
        """Tamponne un nouvel événement dans l'historique du dossier.

        Returns:
            Message d'erreur (doublon, dossier disparu), vide si ajouté.
        """
        erreur = self._verifier(reference, type_evenement, date_iso, None)
        if erreur:
            return erreur
        try:
            ajouter_evenement(reference, type_evenement, date_iso, note.strip())
        except OSError:
            journal.exception("Événement non enregistré")
            return MESSAGE_ECRITURE
        self.rafraichir()
        return ""

    @Slot(str, int, str, str, str, result=str)
    def modifier_evenement(
        self, reference: str, indice: int, type_evenement: str, date_iso: str, note: str
    ) -> str:
        """Remplace l'événement `indice` du dossier.

        Returns:
            Message d'erreur (doublon, dossier disparu), vide si enregistré.
        """
        erreur = self._verifier(reference, type_evenement, date_iso, indice)
        if erreur:
            return erreur
        try:
            modifier_evenement(
                reference, indice, type_evenement, date_iso, note.strip()
            )
        except IndexError:
            return "Cet événement n'existe plus."
        except OSError:
            journal.exception("Événement non enregistré")
            return MESSAGE_ECRITURE
        self.rafraichir()
        return ""

    @Slot(str, int)
    def supprimer_evenement(self, reference: str, indice: int) -> None:
        """Retire l'événement `indice` de l'historique du dossier."""
        if reference in charger_candidatures():
            try:
                with contextlib.suppress(IndexError):
                    supprimer_evenement(reference, indice)
            except OSError:
                self._signaler_ecriture()
        self.rafraichir()

    @Slot(str)
    def supprimer(self, reference: str) -> None:
        """Arrête le suivi (historique et archive PDF supprimés)."""
        try:
            supprimer_candidature(reference)
        except OSError:
            self._signaler_ecriture()
        self.rafraichir()

    def _signaler_ecriture(self) -> None:
        journal.exception("Suppression non enregistrée")
        self.action_echouee.emit(MESSAGE_ECRITURE)
