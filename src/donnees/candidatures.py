"""Suivi de candidature : historique d'événements par offre.

Modèle de données : `src.types.Candidature`. Données strictement
locales à chaque installation (pas de synchronisation entre
utilisateurs).
"""

import functools
import json
import logging
import re
import threading
from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Final

lazy from bs4 import BeautifulSoup, Tag

from src.chemins import DATA
from src.formatage import SOURCE_PAR_DEFAUT
from src.sources.base import valider_url
from src.sources.choisirleservicepublic.api import telecharger_binaire
from src.sources.choisirleservicepublic.extraction import (
    DETAIL_VIDE,
    DOMAINE,
    URL_BASE,
    deriver_source,
)
from src.sources.detail import recuperer_detail_offre
from src.types import Candidature, DetailOffre, EvenementCandidature, Offre
from src.utils import (
    conserver_illisible,
    ecriture_atomique,
    ecriture_atomique_octets,
)

journal = logging.getLogger(__name__)

CHEMIN_CANDIDATURES = DATA / "candidatures.json"
DOSSIER_ARCHIVES = DATA / "archives"


_CARACTERES_INTERDITS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
"""Séparateurs de chemin et caractères refusés par Windows dans un nom."""


def chemin_archive_pdf(reference: str) -> Path:
    """Chemin du PDF archivé pour une candidature, qu'il existe ou non.

    La référence vient des sites : séparateurs et caractères interdits
    deviennent `_`, points de tête retirés, pour qu'elle ne désigne jamais
    un fichier hors de `DOSSIER_ARCHIVES` (`../`). Les références réelles
    (lettres, chiffres, `_`, `-`) gardent leur nom.
    """
    nom = _CARACTERES_INTERDITS.sub("_", reference).lstrip(". ") or "sans-reference"
    return DOSSIER_ARCHIVES / f"{nom}.pdf"


def _extraire_url_pdf(page_html: str) -> str:
    """URL du PDF officiel de l'offre (lien « Télécharger » du site)."""
    soup = BeautifulSoup(page_html, "html.parser")
    lien = soup.find("a", class_="fr-link--download")
    if not isinstance(lien, Tag):
        return ""
    return valider_url(str(lien.get("href", "")), URL_BASE, DOMAINE)


SIGNATURE_PDF = b"%PDF-"


def generer_archive_pdf(reference: str, page_html: str) -> bool:
    """Télécharge et archive le PDF officiel de la fiche de poste.

    Ne lève jamais d'exception : un échec laisse la candidature sans
    archive, le suivi reste utile sans elle.
    """
    url_pdf = _extraire_url_pdf(page_html)
    if not url_pdf:
        journal.warning("Lien PDF introuvable, archive non générée.")
        return False
    try:
        contenu = telecharger_binaire(url_pdf)
    except RuntimeError:
        journal.warning("Échec de téléchargement du PDF de la fiche.")
        return False
    if not contenu.startswith(SIGNATURE_PDF):
        journal.warning("Le lien PDF ne donne pas un PDF, archive non générée.")
        return False

    chemin = chemin_archive_pdf(reference)
    try:
        ecriture_atomique_octets(chemin, contenu)
    except OSError:
        journal.warning("Échec d'écriture de l'archive PDF.")
        return False
    return True


# Jours sans événement au-delà desquels une relance est suggérée (badge visuel seul).
SEUIL_RELANCE_JOURS = 21

TYPES_EVENEMENT: Final[Mapping[str, str]] = {
    "candidature_envoyee": "Candidature envoyée",
    "accuse_reception": "Accusé de réception",
    "entretien_planifie": "Entretien planifié",
    "entretien_passe": "Entretien passé",
    "relance": "Relance",
    "reponse_positive": "Réponse positive",
    "refus": "Refus",
    "autre": "Autre",
}

# Types d'événement au-delà desquels une relance n'a plus de sens
# (issue déjà connue : la candidature est close, positivement ou non).
_TYPES_CLOTURANTS = frozenset({"reponse_positive", "refus"})


_VERROU = threading.RLock()


def _exclusif[**P, R](fonction: Callable[P, R]) -> Callable[P, R]:
    """Une modification de candidatures.json à la fois : le suivi d'une offre
    s'enregistre depuis un autre fil que les actions de l'écran Suivi."""

    @functools.wraps(fonction)
    def enveloppe(*args: P.args, **kwargs: P.kwargs) -> R:
        with _VERROU:
            return fonction(*args, **kwargs)

    return enveloppe


def charger_candidatures() -> dict[str, Candidature]:
    """Charge les candidatures depuis candidatures.json."""
    if not CHEMIN_CANDIDATURES.exists():
        return {}
    try:
        donnees = json.loads(CHEMIN_CANDIDATURES.read_text(encoding="utf-8"))
    except ValueError, OSError:
        donnees = None
    if not isinstance(donnees, dict):
        conserver_illisible(CHEMIN_CANDIDATURES)
        journal.warning(
            "%s illisible ou corrompu, aucune candidature chargée.",
            CHEMIN_CANDIDATURES.name,
        )
        return {}
    return donnees


def sauvegarder_candidatures(candidatures: dict[str, Candidature]) -> None:
    """Écrit candidatures.json sur le disque."""
    ecriture_atomique(CHEMIN_CANDIDATURES, candidatures)


@_exclusif
def ajouter_candidature(
    reference: str,
    offre_titre: str,
    offre_employeur: str,
    offre_url: str,
    date_candidature: str | None = None,
    *,
    offre_domaine: str = "",
    offre_localisation: str = "",
    offre_versant: str = "",
    offre_date: str = "",
    offre_source: str = "",
    detail: DetailOffre | None = None,
) -> None:
    """Démarre le suivi d'une candidature pour une offre.

    Écrase une candidature existante pour la même référence (pas de
    fusion) : recandidater à une offre déjà suivie repart d'un
    historique propre, intentionnellement — un doute sur l'état
    précédent vaut mieux qu'un historique mélangé. L'interface demande
    confirmation avant d'appeler sur une offre déjà suivie.

    Args:
        offre_source: Source de l'offre (colonne Source du registre).
        detail: Détail structuré + archive HTML brute de la fiche de
            poste (voir `DetailOffre`), récupéré à l'appel via
            `recuperer_detail_offre` — absent (`None`) si l'appelant ne
            l'a pas récupéré, ou si le téléchargement a échoué.
    """
    candidatures = charger_candidatures()
    date_effective = date_candidature or date.today().isoformat()
    candidatures[reference] = {
        "offre_titre": offre_titre,
        "offre_employeur": offre_employeur,
        "offre_url": offre_url,
        "offre_reference": reference,
        "offre_domaine": offre_domaine,
        "offre_localisation": offre_localisation,
        "offre_versant": offre_versant,
        "offre_date": offre_date,
        "date_candidature": date_effective,
        # Pas d'événement préinséré : rien ne garantit que la candidature a été envoyée.
        "historique": [],
        "disponible": True,
        "derniere_verification": "",
        "detail": detail or DETAIL_VIDE,
        "offre_source": offre_source,
    }
    sauvegarder_candidatures(candidatures)


def suivre_offre(offre: Offre) -> None:
    """Démarre le suivi d'une offre issue d'une recherche : récupère sa
    fiche détaillée, archive le PDF officiel puis enregistre la candidature.

    Sur une offre déjà suivie, la fiche gardée est conservée si la nouvelle
    lecture ne donne rien.

    Appel réseau synchrone. Un échec de téléchargement n'empêche pas le
    suivi (détail vide, pas d'archive : voir `recuperer_detail_offre` et
    `generer_archive_pdf`).
    """
    detail = recuperer_detail_offre(offre["url"])
    if not detail["description"]:
        # Re-suivi hors ligne : la fiche déjà gardée vaut mieux qu'une fiche vide.
        ancien = charger_candidatures().get(offre["reference"])
        if ancien:
            detail = ancien.get("detail") or detail
    generer_archive_pdf(offre["reference"], detail["page_html"])
    ajouter_candidature(
        offre["reference"],
        offre["titre"],
        offre["employeur"],
        offre["url"],
        offre_domaine=offre["domaine"],
        offre_localisation=offre["localisation"],
        offre_versant=offre["versant"],
        offre_date=offre["date"],
        offre_source=offre.get("source") or SOURCE_PAR_DEFAUT,
        detail=detail,
    )


@_exclusif
def ajouter_evenement(
    reference: str,
    type_evenement: str,
    evenement_date: str | None = None,
    note: str = "",
) -> None:
    """Ajoute un événement à l'historique d'une candidature suivie."""
    candidatures = charger_candidatures()
    if reference not in candidatures:
        raise KeyError(f"Candidature introuvable\u00a0: {reference}")
    evenement: EvenementCandidature = {
        "date": evenement_date or date.today().isoformat(),
        "type": type_evenement,
        "note": note,
    }
    candidatures[reference]["historique"].append(evenement)
    sauvegarder_candidatures(candidatures)


def evenement_en_double(
    candidature: Candidature,
    type_evenement: str,
    evenement_date: str,
    sauf_indice: int | None = None,
) -> bool:
    """Vrai si l'historique contient déjà un événement de ce type à cette
    date (l'événement `sauf_indice`, en cours de modification, est ignoré)."""
    return any(
        evenement["type"] == type_evenement and evenement["date"] == evenement_date
        for indice, evenement in enumerate(candidature.get("historique") or [])
        if indice != sauf_indice
    )


@_exclusif
def modifier_evenement(
    reference: str,
    indice: int,
    type_evenement: str,
    evenement_date: str,
    note: str = "",
) -> None:
    """Remplace l'événement `indice` (position dans l'historique enregistré)."""
    candidatures = charger_candidatures()
    historique = candidatures[reference]["historique"]
    if not 0 <= indice < len(historique):
        raise IndexError(f"Événement introuvable\u00a0: {indice}")
    historique[indice] = {"date": evenement_date, "type": type_evenement, "note": note}
    sauvegarder_candidatures(candidatures)


@_exclusif
def supprimer_evenement(reference: str, indice: int) -> None:
    """Retire l'événement `indice` (position dans l'historique enregistré)."""
    candidatures = charger_candidatures()
    historique = candidatures[reference]["historique"]
    if not 0 <= indice < len(historique):
        raise IndexError(f"Événement introuvable\u00a0: {indice}")
    del historique[indice]
    sauvegarder_candidatures(candidatures)


@_exclusif
def supprimer_candidature(reference: str) -> None:
    """Arrête le suivi d'une candidature et supprime son archive PDF
    éventuelle (pas d'orphelin laissé dans data/archives/)."""
    candidatures = charger_candidatures()
    candidatures.pop(reference, None)
    sauvegarder_candidatures(candidatures)
    try:
        chemin_archive_pdf(reference).unlink(missing_ok=True)
    except OSError as erreur:
        # `erreur` entier donnerait le nom du fichier, donc la référence de l'offre.
        journal.warning(
            "Archive PDF non supprimée\u00a0: %s",
            erreur.strerror or type(erreur).__name__,
        )


def source_candidature(candidature: Candidature) -> str:
    """Source de l'offre suivie : celle mémorisée au suivi, sinon déduite
    du préfixe de la référence (candidatures enregistrées avant l'ajout du champ), sinon
    chaîne vide."""
    return candidature.get("offre_source") or deriver_source(
        candidature.get("offre_reference") or ""
    )


def dernier_evenement(candidature: Candidature) -> EvenementCandidature | None:
    """Retourne l'événement le plus récent de l'historique.

    Trié par date (tri stable : à date égale, l'ordre d'ajout est
    conservé) — le statut affiché ne doit jamais dépendre de l'ordre
    d'insertion seul, un événement peut être ajouté après coup avec une
    date antérieure (ex. saisie tardive d'un entretien déjà passé).
    """
    historique = candidature.get("historique") or []
    if not historique:
        return None
    # Pas `max` : à date égale il rendrait le premier saisi, pas le dernier.
    return sorted(historique, key=lambda e: e["date"])[-1]  # noqa: FURB192


@_exclusif
def marquer_disponibilite(reference: str, disponible: bool) -> None:
    """Persiste le résultat d'une vérification de disponibilité. La date de
    dépublication est celle de la première vérification qui la constate."""
    candidatures = charger_candidatures()
    if reference not in candidatures:
        return
    candidature = candidatures[reference]
    aujourd_hui = date.today().isoformat()
    candidature["disponible"] = disponible
    candidature["derniere_verification"] = aujourd_hui
    if disponible:
        candidature.pop("depubliee_le", None)
    else:
        candidature.setdefault("depubliee_le", aujourd_hui)
    sauvegarder_candidatures(candidatures)


def date_depublication(candidature: Candidature) -> str:
    """Date ISO de la dépublication de l'offre, chaîne vide si elle est en
    ligne. Les offres marquées avant l'enregistrement de cette date prennent
    celle de leur dernière vérification."""
    if candidature.get("disponible", True):
        return ""
    return candidature.get("depubliee_le") or candidature.get(
        "derniere_verification", ""
    )


JOURS_REVERIFICATION = 3
"""Jours pendant lesquels une offre fraîchement dépubliée est revérifiée par la
vérification automatique : un site en panne peut répondre « introuvable » à tort."""


def a_reverifier(candidature: Candidature, aujourd_hui: date) -> bool:
    """Vrai si l'offre d'un dossier ouvert, dépubliée depuis peu, doit être
    revue : une fausse dépublication ne doit pas rester définitive."""
    depuis = date_depublication(candidature)
    if not depuis or dossier_clos(candidature):
        return False
    try:
        return (aujourd_hui - date.fromisoformat(depuis)).days <= JOURS_REVERIFICATION
    except ValueError:
        return False


def dossier_clos(candidature: Candidature) -> bool:
    """Vrai si l'issue est connue (réponse positive ou refus) : l'offre
    n'intéresse plus le suivi."""
    dernier = dernier_evenement(candidature)
    return dernier is not None and dernier["type"] in _TYPES_CLOTURANTS


def depublication_a_signaler(candidature: Candidature) -> bool:
    """Vrai si l'offre d'une candidature encore ouverte a disparu du site :
    le poste est probablement pourvu, l'issue ne tardera pas."""
    return not candidature.get("disponible", True) and not dossier_clos(candidature)


def relance_suggeree(candidature: Candidature, aujourd_hui: date | None = None) -> bool:
    """True si aucun événement depuis plus de `SEUIL_RELANCE_JOURS` et
    que la candidature n'est pas déjà close (réponse positive/refus).
    `aujourd_hui` vaut la date du jour par défaut."""
    dernier = dernier_evenement(candidature)
    if dernier is None or dossier_clos(candidature):
        return False
    try:
        jours_ecoules = (
            (aujourd_hui or date.today()) - date.fromisoformat(dernier["date"])
        ).days
    except ValueError:
        return False
    return jours_ecoules >= SEUIL_RELANCE_JOURS
