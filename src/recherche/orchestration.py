"""Recherche multi-source : orchestration et post-traitement des résultats.

Ne dépend d'aucune bibliothèque d'UI : la progression est remontée par
callbacks, que `src.gui.travailleurs.TravailleurRecherche` relaie en
signaux Qt.
"""

import logging
import threading
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Final

from src.donnees.cache import CacheFichesDisque, maj_cache_offres
from src.donnees.parametres_sources import (
    SOURCES_DISPONIBLES,
    VERSANT_SOURCE,
    charger_sources_actives,
)
from src.donnees.profils import noter_lancement
from src.filtres import date_dans_fenetre, filtrer_par_grades
from src.sources.base import (
    CacheFiches,
    SourceOffres,
    controler_site,
    deduplique_offres,
)
from src.sources.choisirleservicepublic import ChoisirLeServicePublic
from src.sources.choisirleservicepublic.api import URL_SITE as SITE_CSP
from src.sources.choisirleservicepublic.extraction import filtrer_grades_superieurs
from src.sources.emploiterritorial import EmploiTerritorial
from src.sources.emploiterritorial.api import URL_SITE as SITE_TERRITORIAL
from src.sources.fhf import Fhf
from src.sources.fhf.api import URL_SITE as SITE_FHF
from src.sources.fhf.dedoublonnage import filtrer_doublons_fhf
from src.sources.passerellesmef import PasserellesMef
from src.sources.passerellesmef.api import URL_SITE as SITE_PASSERELLES
from src.types import FiltresRecherche, Offre, Organisations, ResultatTraite

journal = logging.getLogger(__name__)


class RechercheImpossible(Exception):
    """Aucun résultat exploitable : aucune source active, ou toutes en échec.

    Le message est destiné à être affiché tel quel à l'utilisateur.
    """


class RechercheAnnulee(Exception):
    """Recherche abandonnée à la demande de l'utilisateur."""


# Critères renseignés qu'une source ne peut pas appliquer : le site ne les
# filtre pas et sa fiche ne les donne pas. La source reste interrogée, le
# résumé de la recherche prévient que ses offres ne sont pas triées dessus.
CRITERES_IGNORES: Final[Mapping[str, tuple[str, ...]]] = {
    "emploiterritorial": ("domaines", "organisations"),
    "fhf": (
        "categories",
        "domaines",
        "organisations",
        "experience",
        "management",
        "teletravail",
        "types_poste",
    ),
    "passerellesmef": ("types_poste",),
}

_LIBELLES_CRITERES: Final[Mapping[str, str]] = {
    "categories": "la catégorie",
    "domaines": "le domaine",
    "organisations": "l'organisation",
    "experience": "l'expérience",
    "management": "le management",
    "teletravail": "le télétravail",
    "types_poste": "le type de poste",
}

_SOURCES_AVEC_DATE: Final = frozenset({"choisirleservicepublic"})
"""Sources dont le site filtre la date de publication ; pour les autres,
l'orchestration écarte les offres hors de la fenêtre demandée."""


def criteres_ignores(cle: str, filtres: FiltresRecherche) -> list[str]:
    """Libellés des critères renseignés que la source `cle` ne peut pas
    appliquer."""
    return [
        _LIBELLES_CRITERES[critere]
        for critere in CRITERES_IGNORES.get(cle, ())
        # « Tous » ne restreint rien : rien n'est alors ignoré.
        if filtres.get(critere) not in (None, "", False, [], "__tous__")
    ]


def construire_source(
    cle: str, orgas_cache: Organisations, cache_fiches: CacheFiches | None = None
) -> SourceOffres | None:
    """Instancie la source correspondant à `cle`, `None` si inconnue."""
    if cle == "choisirleservicepublic":
        return ChoisirLeServicePublic(orgas_cache)
    if cle == "emploiterritorial":
        return EmploiTerritorial()
    if cle == "passerellesmef":
        return PasserellesMef(cache_fiches)
    if cle == "fhf":
        return Fhf()
    return None


def sources_a_interroger(
    filtres: FiltresRecherche,
    orgas_cache: Organisations,
    cache_fiches: CacheFiches | None = None,
) -> list[tuple[str, str, SourceOffres]]:
    """(clé, nom affiché, source) des sources actives et compatibles avec
    le filtre Versant, dans l'ordre de `SOURCES_DISPONIBLES`."""
    sources_actives = charger_sources_actives()
    versants_filtres = filtres.get("versants") or []
    resultat: list[tuple[str, str, SourceOffres]] = []
    for cle, nom_affiche in SOURCES_DISPONIBLES.items():
        if not sources_actives.get(cle, True):
            continue
        versant_source = VERSANT_SOURCE.get(cle)
        if (
            versant_source is not None
            and versants_filtres
            and versant_source not in versants_filtres
        ):
            continue  # source mono-versant exclue par le filtre Versant
        source = construire_source(cle, orgas_cache, cache_fiches)
        if source is not None:
            resultat.append((cle, nom_affiche, source))
    return resultat


SITES: Final[Mapping[str, str]] = {
    "choisirleservicepublic": SITE_CSP,
    "emploiterritorial": SITE_TERRITORIAL,
    "passerellesmef": SITE_PASSERELLES,
    "fhf": SITE_FHF,
}
"""Adresse de l'accueil de chaque source (contrôle du site, voir `controler_site`)."""


def _ignorer(*_: object) -> None:
    return None


type _Resultat = tuple[list[Offre], int, bool]


@dataclass(frozen=True)
class _Rappels:
    """Rappels appelés depuis les threads du pool, un par source."""

    progression: Callable[[str, int, int], None]
    fiches: Callable[[str, int, int], None]
    source_terminee: Callable[[str], None]
    offres_source: Callable[[str, int], None]


def _interroger_source(
    cle: str,
    nom_affiche: str,
    source: SourceOffres,
    filtres: FiltresRecherche,
    rappels: _Rappels,
    annulation: threading.Event,
) -> _Resultat:
    """Interroge une source ; une source sans offre est contrôlée (accueil du
    site) pour distinguer une recherche vide d'un site en panne.

    Raises:
        RechercheAnnulee: `annulation` levé, constaté entre deux lectures.
    """

    def _continuer() -> None:
        if annulation.is_set():
            raise RechercheAnnulee

    def _on_page(page: int, total: int) -> None:
        _continuer()
        rappels.progression(nom_affiche, page, total)

    def _on_fiche(lues: int, total: int) -> None:
        _continuer()
        rappels.fiches(nom_affiche, lues, total)

    try:
        resultat = source.rechercher(filtres, on_page=_on_page, on_fiche=_on_fiche)
        _continuer()
        if not resultat[0]:
            controler_site(SITES[cle])
        rappels.offres_source(nom_affiche, len(resultat[0]))
        return resultat
    finally:
        rappels.source_terminee(nom_affiche)


def _resultat_ou_echec(
    futur: Future[_Resultat],
    nom_affiche: str,
    on_avertissement: Callable[[str], None],
    on_echec_source: Callable[[str], None],
) -> _Resultat | None:
    """Résultat d'une source, ou `None` si elle a échoué (l'échec est alors
    signalé et journalisé, les autres sources restent affichées)."""
    try:
        return futur.result()
    except RechercheAnnulee:
        raise
    except RuntimeError as erreur:
        journal.warning("%s indisponible\u00a0: %s", nom_affiche, erreur)
        on_avertissement(f"{nom_affiche} indisponible\u00a0: {erreur}")
    # Page au format imprévu (site modifié) : cette source seule est perdue.
    except Exception as erreur:  # noqa: BLE001
        journal.exception("%s\u00a0: réponse inattendue du site", nom_affiche)
        on_avertissement(
            f"{nom_affiche} indisponible\u00a0: réponse inattendue du site "
            f"({type(erreur).__name__}\u00a0: {erreur})"
        )
    on_echec_source(nom_affiche)
    return None


def _regles_de_fusion(
    cle: str,
    offres: list[Offre],
    filtres: FiltresRecherche,
    deja_trouvees: list[Offre],
) -> list[Offre]:
    """Offres d'une source à ajouter aux résultats : fenêtre de publication
    pour les sources qui ne la filtrent pas, doublons FHF écartés."""
    fenetre = filtres.get("date_publication")
    if fenetre and cle not in _SOURCES_AVEC_DATE:
        offres = [o for o in offres if date_dans_fenetre(o["date"], fenetre)]
    if cle == "fhf":
        offres = filtrer_doublons_fhf(offres, deja_trouvees)
    return offres


def rechercher_toutes_sources(
    filtres: FiltresRecherche,
    orgas_cache: Organisations,
    *,
    on_source_en_cours: Callable[[str], None] = _ignorer,
    on_progression: Callable[[str, int, int], None] = _ignorer,
    on_fiches: Callable[[str, int, int], None] = _ignorer,
    on_source_terminee: Callable[[str], None] = _ignorer,
    on_avertissement: Callable[[str], None] = _ignorer,
    on_echec_source: Callable[[str], None] = _ignorer,
    on_offres_source: Callable[[str, int], None] = _ignorer,
    annulation: threading.Event | None = None,
) -> tuple[list[Offre], int, bool]:
    """Interroge les sources actives en parallèle, puis fusionne et
    dédoublonne leurs résultats.

    Les sources tournent simultanément (une par thread) mais sont
    fusionnées dans l'ordre de `SOURCES_DISPONIBLES` : le dédoublonnage
    garde la première occurrence (choisirleservicepublic) et FHF est
    comparée aux offres des sources qui la précèdent.

    Args:
        filtres: Filtres génériques de la recherche.
        orgas_cache: Organisations en cache (pour choisirleservicepublic).
        on_source_en_cours: Appelé avec le nom affiché d'une source dont
            l'interrogation démarre.
        on_progression: Appelé avec (nom affiché, page chargée, nb pages
            à charger) — depuis les threads du pool.
        on_fiches: Appelé avec (nom affiché, fiches lues, fiches à lire)
            par les sources qui lisent les fiches pour filtrer — depuis
            les threads du pool.
        on_source_terminee: Appelé quand une source a fini (succès ou
            échec) — depuis les threads du pool.
        on_avertissement: Appelé pour chaque source en échec, sans
            interrompre les autres.
        on_echec_source: Appelé avec le nom affiché de chaque source en
            échec (en plus de `on_avertissement`).
        on_offres_source: Appelé avec (nom affiché, nombre d'offres
            trouvées avant dédoublonnage) quand une source réussit —
            depuis les threads du pool.
        annulation: Levé pour abandonner la recherche : les requêtes déjà
            parties se terminent, aucune autre page n'est lue.

    Returns:
        ``(offres, nb_pages, arret_anticipe)`` ; ``nb_pages`` et
        ``arret_anticipe`` sont ceux de choisirleservicepublic (1 et
        ``False`` si elle n'a pas été interrogée).

    Raises:
        RechercheImpossible: aucune source active, ou toutes en échec.
        RechercheAnnulee: `annulation` a été levé.
    """
    annulation = annulation or threading.Event()
    cache_fiches = CacheFichesDisque()
    sources = sources_a_interroger(filtres, orgas_cache, cache_fiches)
    if not sources:
        raise RechercheImpossible(
            "Aucune source cochée\u00a0: voir Réglages › Sources consultées."
        )
    for cle, nom_affiche, _ in sources:
        if ignores := criteres_ignores(cle, filtres):
            on_avertissement(
                f"{nom_affiche} ne filtre pas sur {', '.join(ignores)}\u00a0: "
                "ses offres ne sont pas triées sur ce critère."
            )

    rappels = _Rappels(on_progression, on_fiches, on_source_terminee, on_offres_source)
    toutes_offres: list[Offre] = []
    nb_pages_reference = 1
    arret_anticipe_reference = False
    nb_echecs = 0
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        futurs: list[tuple[str, str, Future[_Resultat]]] = []
        for cle, nom_affiche, source in sources:
            on_source_en_cours(nom_affiche)
            futurs.append(
                (
                    cle,
                    nom_affiche,
                    pool.submit(
                        _interroger_source,
                        cle,
                        nom_affiche,
                        source,
                        filtres,
                        rappels,
                        annulation,
                    ),
                )
            )

        for cle, nom_affiche, futur in futurs:
            resultat = _resultat_ou_echec(
                futur, nom_affiche, on_avertissement, on_echec_source
            )
            if resultat is None:
                nb_echecs += 1
                continue
            offres, nb_pages, arret_anticipe = resultat
            toutes_offres.extend(_regles_de_fusion(cle, offres, filtres, toutes_offres))
            if cle == "choisirleservicepublic":
                nb_pages_reference = nb_pages
                arret_anticipe_reference = arret_anticipe
            elif arret_anticipe:
                on_avertissement(
                    f"{nom_affiche}\u00a0: liste incomplète, le site annonce plus "
                    "d'offres. Préciser la demande."
                )

    cache_fiches.enregistrer()

    if nb_echecs == len(sources):
        journal.error("Recherche impossible\u00a0: toutes les sources ont échoué")
        raise RechercheImpossible(
            "Toutes les sources actives sont indisponibles. Réessayer dans un moment."
        )

    return (
        deduplique_offres(toutes_offres),
        nb_pages_reference,
        arret_anticipe_reference,
    )


def _avec_reference(offre: Offre) -> Offre:
    """Donne à une offre sans référence la fin de son URL : la référence
    sert de clé aux dossiers de suivi et aux offres vues."""
    if offre["reference"]:
        return offre
    return {**offre, "reference": offre["url"].rstrip("/").rsplit("/", 1)[-1]}


def post_traiter_resultats(
    offres: list[Offre],
    grades: list[str],
    afficher_grades_superieurs: bool,
    nom_profil: str | None,
) -> ResultatTraite:
    """Filtre les offres brutes d'une recherche et repère les nouvelles.

    Args:
        offres: Offres fusionnées et dédoublonnées.
        grades: Grades sélectionnés (liste vide = pas de filtre).
        afficher_grades_superieurs: Conserve les offres IDiv/IP au lieu
            de les exclure par leur titre.
        nom_profil: Profil sauvegardé dont on met à jour le cache des
            offres vues et la date du dernier lancement ; `None` hors profil
            (ou critères modifiés) : aucune offre n'est alors marquée nouvelle.
    """
    if afficher_grades_superieurs:
        offres_filtrees, nb_exclus = offres, 0
    else:
        offres_filtrees, nb_exclus = filtrer_grades_superieurs(offres)
    offres_filtrees = filtrer_par_grades(offres_filtrees, grades)
    offres_filtrees = [_avec_reference(offre) for offre in offres_filtrees]

    nouvelles: set[str] = set()
    if nom_profil:
        nouvelles = maj_cache_offres(nom_profil, offres_filtrees)
        try:
            noter_lancement(nom_profil)
        except OSError as erreur:
            journal.warning(
                "Date de lancement de la fiche non enregistrée\u00a0: %s", erreur
            )

    return {"offres": offres_filtrees, "nb_exclus": nb_exclus, "nouvelles": nouvelles}
