"""Tests de src/gui/controleurs/recherche.py avec des sources factices
(aucun appel réseau) : formulaire, recherche en QThread, registre,
classement en profil, mode édition et actions sur une offre."""

import threading
import time
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import cast
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from src.donnees import cache, parametres_sources, profils
from src.donnees.profils import versants_compatibles
from src.filtres import CATEGORIES, resumer_filtres
from src.gui import travailleurs
from src.gui.controleurs import recherche as controleur_recherche
from src.gui.controleurs.recherche import ControleurRecherche
from src.gui.modeles.offres import ProxyOffres
from src.sources import reseau
from src.sources.choisirleservicepublic import ChoisirLeServicePublic
from src.sources.choisirleservicepublic.extraction import DETAIL_VIDE
from src.sources.emploiterritorial import EmploiTerritorial
from src.types import FiltresRecherche, Offre, Profil
from tests.doubles import Appel, Resultat, SourceFactice


def _offre(
    reference: str, titre: str, date: str = "02/10/2026", source: str = ""
) -> Offre:
    return {
        "titre": titre,
        "url": f"https://example.org/{reference}",
        "reference": reference,
        "domaine": "",
        "employeur": "Préfecture de région",
        "localisation": "Paris (75)",
        "versant": "",
        "date": date,
        "source": source,
    }


@pytest.fixture(autouse=True)
def _sources_factices(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(parametres_sources, "CHEMIN_SOURCES", tmp_path / "sources.json")
    parametres_sources.sauvegarder_sources_actives(
        {"passerellesmef": False, "fhf": False}
    )

    def _csp(appel: Appel) -> Resultat:
        assert appel.on_page is not None
        appel.on_page(1, 2)
        appel.on_page(2, 2)
        return (
            [
                _offre("MINT_2026-1", "Attaché(e) d'administration RH", "01/10/2026"),
                _offre("2026-2", "IDIV adjoint"),
            ],
            2,
            False,
        )

    _territorial = Mock(
        return_value=(
            [
                _offre(
                    "T3",
                    "Responsable du service finances",
                    "30/09/2026",
                    "Fonction publique territoriale",
                )
            ],
            1,
            False,
        )
    )

    monkeypatch.setattr(
        ChoisirLeServicePublic, "rechercher", SourceFactice(_csp).rechercher
    )
    monkeypatch.setattr(EmploiTerritorial, "rechercher", _territorial)


@pytest.fixture
def controleur(qapp: QApplication) -> Iterator[ControleurRecherche]:
    resultat = ControleurRecherche({"Ministère": {"Direction des achats": 1}}, qapp)
    yield resultat
    resultat.arreter()


def _attendre(controleur: ControleurRecherche, qtbot: QtBot) -> None:
    qtbot.waitUntil(lambda: controleur.property("phase") != "en_cours", timeout=5000)
    qtbot.waitUntil(
        lambda: controleur.property("texte_bouton") == "Lancer la recherche",
        timeout=5000,
    )


def _cellule(controleur: ControleurRecherche, ligne: int, colonne: int) -> object:
    modele = controleur.property("modele")
    assert isinstance(modele, ProxyOffres)
    return modele.data(
        modele.index(ligne, colonne, QModelIndex()), Qt.ItemDataRole.DisplayRole
    )


def test_formulaire_par_defaut_et_libelles_de_selection(
    controleur: ControleurRecherche,
) -> None:
    etat = controleur.property("etat")
    assert etat["versants"] == ["etat"]
    assert etat["libelle_domaines"] == "tous"
    controleur.definir("localisations", ["Île-de-France"])
    controleur.definir("domaines", ["Achats", "Finances"])
    etat = controleur.property("etat")
    assert etat["libelle_localisations"] == "Île-de-France"
    assert etat["libelle_domaines"] == "2 cochés"
    controleur.basculer("categories", "A", True)
    controleur.basculer("versants", "etat", False)
    filtres = controleur.construire_filtres()
    assert filtres.get("categories") == ["A"]
    assert filtres.get("versants") == []
    controleur.reinitialiser()
    assert controleur.property("etat")["categories"] == []


def test_groupes_selection_des_localisations_affiche_le_numero(
    controleur: ControleurRecherche,
) -> None:
    elements = controleur.groupes_selection("localisations")[0]["elements"]
    libelles = {e["valeur"]: e["libelle"] for e in elements}
    assert libelles["Paris"] == "Paris (75)"
    assert libelles["Haute Corse"] == "Haute Corse (2B)"
    assert libelles["Bretagne"] == "Bretagne"


def test_groupes_selection_des_organisations_et_des_grades(
    controleur: ControleurRecherche,
) -> None:
    organisations = controleur.groupes_selection("organisations")
    assert organisations == [
        {
            "groupe": "Ministère",
            "elements": [
                {
                    "valeur": "Ministère - Direction des achats",
                    "libelle": "Direction des achats",
                }
            ],
        }
    ]
    grades = controleur.groupes_selection("grades")
    assert grades[0]["groupe"] == "Attaché"
    assert controleur.groupes_selection("inconnue") == []


def test_recherche_remplit_le_registre_et_le_resume(
    controleur: ControleurRecherche, qtbot: QtBot
) -> None:
    # Le versant par défaut (État seul) exclut la source territoriale.
    controleur.definir("versants", ["etat", "territorial"])
    controleur.lancer()
    assert controleur.property("phase") == "en_cours"
    _attendre(controleur, qtbot)

    assert controleur.property("phase") == "resultats"
    resume = controleur.property("resume")
    assert resume.startswith("2 inscrites · 1 écartée (grades supérieurs) · ")
    avancement = {a["nom"]: a["etat"] for a in controleur.property("avancement")}
    assert set(avancement.values()) == {"terminé · 2 offres", "terminé · 1 offre"}
    assert _cellule(controleur, 0, 0) == "01"
    assert _cellule(controleur, 0, 1) == "Attaché(e) d'administration RH"
    assert _cellule(controleur, 0, 4) == "01/10/26"
    assert _cellule(controleur, 1, 5) == "Fonction publique territoriale"


def test_tri_puis_filtre_du_registre(
    controleur: ControleurRecherche, qtbot: QtBot
) -> None:
    # Le versant par défaut (État seul) exclut la source territoriale.
    controleur.definir("versants", ["etat", "territorial"])
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.trier(4)
    assert controleur.property("tri") == {"colonne": 4, "ordre": 0}
    assert _cellule(controleur, 0, 1) == "Responsable du service finances"
    controleur.trier(4)
    assert controleur.property("tri") == {"colonne": 4, "ordre": 1}
    controleur.filtrer("finances")
    modele = controleur.property("modele")
    assert isinstance(modele, ProxyOffres)
    assert modele.rowCount() == 1


def test_classer_en_profil_refuse_nom_vide_ou_existant(
    controleur: ControleurRecherche,
) -> None:
    profils.sauvegarder_profils({"existante": {}})
    assert controleur.classer("  ", "") == "Donner un nom à la demande."
    assert controleur.classer("existante", "") == "Une demande porte déjà ce nom."
    controleur.basculer("categories", "A", True)
    assert controleur.classer("nouvelle", "Mon intitulé") == ""
    fiche = profils.charger_profils()["nouvelle"]
    assert fiche.get("label") == "Mon intitulé"
    assert fiche.get("categories") == ["A"]


def test_edition_enregistre_la_fiche_et_retourne_aux_profils(
    controleur: ControleurRecherche,
) -> None:
    # Clé « versant » d'un ancien format, hors du type `Profil`.
    ancienne = cast(Profil, {"label": "Ma fiche", "versant": "__tous__"})
    profils.sauvegarder_profils({"fiche": ancienne})
    retours: list[bool] = []
    controleur.retour_profils.connect(lambda: retours.append(True))
    controleur.modifier_profil("fiche")
    assert controleur.property("edition") is True
    assert controleur.property("texte_bouton") == "Modifier la demande"
    assert controleur.property("intitule_edition") == "Ma fiche"
    assert controleur.property("etat")["versants"] == []
    controleur.basculer("categories", "B", True)
    controleur.valider()
    assert profils.charger_profils()["fiche"].get("categories") == ["B"]
    assert controleur.property("edition") is False
    assert retours == [True]


def test_consulter_et_tamponner_passent_par_un_thread(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    detail = dict.fromkeys(
        (
            "description",
            "salaire",
            "experience_requise",
            "formation_requise",
            "secteur",
            "date_publication",
            "a_propos_employeur",
            "page_html",
            "lien_postuler",
            "date_limite",
        ),
        "",
    )
    detail["description"] = "Missions."
    monkeypatch.setattr(
        controleur_recherche, "recuperer_detail_offre", Mock(return_value=detail)
    )
    suivis: list[str] = []
    monkeypatch.setattr(
        controleur_recherche,
        "suivre_offre",
        lambda offre: suivis.append(offre["reference"]),
    )

    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)
    with qtbot.waitSignal(controleur.detail_pret, timeout=5000) as signal:
        controleur.consulter()
    assert signal.args is not None and signal.args[0]["description"] == "Missions."
    with qtbot.waitSignal(controleur.suivi_termine, timeout=5000) as signal:
        controleur.tamponner_pour_suivi()
    assert signal.args == ["Attaché(e) d'administration RH"]
    assert suivis == ["MINT_2026-1"]


def test_consulter_ligne_ouvre_la_fiche_dans_l_application(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        controleur_recherche,
        "recuperer_detail_offre",
        Mock(return_value=DETAIL_VIDE),
    )
    ouverts: list[object] = []
    monkeypatch.setattr(
        controleur_recherche.QDesktopServices, "openUrl", ouverts.append
    )
    controleur.lancer()
    _attendre(controleur, qtbot)

    with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
        controleur.consulter_ligne(0)

    assert controleur.property("ligne_selectionnee") == 0
    assert ouverts == []


def test_versants_compatibles_lit_l_ancien_format_singulier() -> None:
    assert versants_compatibles({}) == ["etat"]
    assert versants_compatibles({"versants": ["territorial"]}) == ["territorial"]
    ancien: FiltresRecherche = {}
    ancien["versant"] = "hospitalier"  # type: ignore[typeddict-unknown-key]
    assert versants_compatibles(ancien) == ["hospitalier"]


def test_numero_de_selection_suit_le_registre_apres_tri(
    controleur: ControleurRecherche, qtbot: QtBot
) -> None:
    controleur.definir("versants", ["etat", "territorial"])
    controleur.lancer()
    _attendre(controleur, qtbot)
    assert controleur.property("numero_selection") == ""
    controleur.trier(4)
    controleur.selectionner(0)
    assert controleur.property("numero_selection") == "02"


def test_categorie_a_plus_autres_envoie_la_cle_connue_des_sources(
    qapp: QApplication,
) -> None:
    controleur = ControleurRecherche({}, qapp)
    choix = controleur.property("choix")["categories"]
    assert {
        "cle": "A+ (autres emplois fonctionnels)",
        "libelle": "A+ (autres)",
    } in choix
    assert all(c["cle"] in CATEGORIES for c in choix)
    controleur.basculer("categories", "A+ (autres emplois fonctionnels)", True)
    assert controleur.construire_filtres().get("categories") == [
        "A+ (autres emplois fonctionnels)"
    ]


def test_fiche_classee_avec_le_libelle_court_relue_avec_la_cle(
    qapp: QApplication,
) -> None:
    profils.sauvegarder_profils({"f": {"categories": ["A+ (autres)", "A"]}})
    controleur = ControleurRecherche({}, qapp)
    controleur.modifier_profil("f")
    assert controleur.construire_filtres().get("categories") == [
        "A+ (autres emplois fonctionnels)",
        "A",
    ]


def test_enregistrer_une_fiche_modifiee_garde_son_intitule(qapp: QApplication) -> None:
    profils.sauvegarder_profils(
        {"f": {"label": "Attaché, Paris", "cree_le": "2026-01-02", "categories": ["A"]}}
    )
    controleur = ControleurRecherche({}, qapp)
    controleur.modifier_profil("f")
    controleur.basculer("categories", "B", True)
    controleur.valider()
    fiche = profils.charger_profils()["f"]
    assert fiche.get("label") == "Attaché, Paris"
    assert fiche.get("categories") == ["A", "B"]


def test_grades_superieurs_enregistres_avec_la_fiche_et_relus(
    qapp: QApplication,
) -> None:
    controleur = ControleurRecherche({}, qapp)
    controleur.definir("grades_superieurs", True)
    assert controleur.classer("f", "Fiche") == ""
    assert profils.charger_profils()["f"].get("grades_superieurs") is True
    autre = ControleurRecherche({}, qapp)
    autre.modifier_profil("f")
    assert autre.property("etat")["grades_superieurs"] is True


def test_fiche_lancee_telle_quelle_note_son_lancement(
    controleur: ControleurRecherche, qtbot: QtBot
) -> None:
    profils.sauvegarder_profils({"f": {"label": "F", "versants": ["etat"]}})
    controleur.lancer_profil("f")
    _attendre(controleur, qtbot)
    assert (
        profils.charger_profils()["f"].get("dernier_lancement")
        == date.today().isoformat()
    )
    assert cache._charger_offres().get("f", {})


def test_fiche_aux_criteres_modifies_n_est_pas_touchee(
    controleur: ControleurRecherche, qtbot: QtBot
) -> None:
    profils.sauvegarder_profils(
        {"f": {"label": "F", "versants": ["etat"], "dernier_lancement": "2000-01-01"}}
    )
    controleur.lancer_profil("f")
    _attendre(controleur, qtbot)
    profils.sauvegarder_profils(
        {"f": {"label": "F", "versants": ["etat"], "dernier_lancement": "2000-01-01"}}
    )
    cache._sauvegarder_offres({})
    controleur.basculer("categories", "B", True)
    controleur.lancer()
    _attendre(controleur, qtbot)
    assert profils.charger_profils()["f"].get("dernier_lancement") == "2000-01-01"
    assert cache._charger_offres().get("f", {}) == {}
    assert "nouvelle" not in controleur.property("resume")


def test_export_resume_les_criteres_de_la_recherche_affichee(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = Mock(return_value=Path("export.html"))
    monkeypatch.setattr(controleur_recherche, "exporter_html", exporter)
    controleur.basculer("categories", "A", True)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.basculer("categories", "C", True)
    controleur.exporter()
    resume_exporte = exporter.call_args.args[1]
    assert resume_exporte == resumer_filtres(
        {**controleur.construire_filtres(), "categories": ["A"]}
    )


def test_nouvelles_seulement_et_export_des_offres_visibles(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = Mock(return_value=Path("export.html"))
    monkeypatch.setattr(controleur_recherche, "exporter_html", exporter)
    profils.sauvegarder_profils(
        {"f": {"label": "F", "versants": ["etat", "territorial"]}}
    )
    controleur.lancer_profil("f")
    _attendre(controleur, qtbot)
    controleur.filtrer("finances")
    assert controleur.property("modele").rowCount() == 1
    controleur.exporter()
    assert [o["reference"] for o in exporter.call_args.args[0]] == ["T3"]
    controleur.filtrer("")
    controleur.nouvelles_seulement(True)
    assert controleur.property("modele").rowCount() == 2
    # Relancée : les offres déjà affichées sont consultées, plus de nouvelles.
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.nouvelles_seulement(True)
    assert controleur.property("modele").rowCount() == 0


def test_organisations_absentes_affichees_et_recherche_refusee(
    qapp: QApplication,
) -> None:
    """Sans la liste (premier lancement), la ligne Organisations indique le
    chargement et une recherche filtrée par organisation est refusée plutôt
    que lancée sans ce filtre."""
    controleur = ControleurRecherche({}, qapp)
    assert controleur.property("etat_organisations") == "indisponible"
    controleur.definir_chargement_organisations(True)
    assert controleur.property("etat_organisations") == "chargement…"

    controleur.definir("organisations", ["Ministère - Direction des achats"])
    controleur.lancer()
    assert controleur.property("phase") == "erreur"
    assert (
        controleur.property("erreur")
        == controleur_recherche.MESSAGE_ORGANISATIONS_ABSENTES
    )

    controleur.remplacer_organisations({"Ministère": {"Direction des achats": 1}})
    controleur.definir_chargement_organisations(False)
    assert controleur.property("etat_organisations") == ""
    controleur.arreter()


def test_lecture_des_fiches_prolonge_la_progression_de_la_source(
    controleur: ControleurRecherche,
) -> None:
    controleur._on_progression("MEF", 50, 50)
    controleur._on_fiches("MEF", 30, 300)

    assert controleur.property("avancement") == [
        {"nom": "MEF", "etat": "fiches 30/300"}
    ]
    assert controleur._totaux_pages() == (80, 350)
    assert controleur._lire_statut() == "Recherche en cours… étape 80/350"


def test_selection_et_progression_n_emettent_que_leur_signal(
    controleur: ControleurRecherche,
) -> None:
    emis: list[str] = []
    controleur.etat_change.connect(lambda: emis.append("etat"))
    controleur.progression_change.connect(lambda: emis.append("progression"))
    controleur.selection_change.connect(lambda: emis.append("selection"))

    controleur.selectionner(-1)
    controleur._on_progression("MEF", 1, 3)
    controleur._on_fiches("MEF", 2, 9)
    assert emis == ["selection", "progression", "progression"]

    emis.clear()
    controleur.definir("mot_cle", "réseau")
    assert emis == ["etat"]


def _detail_lu(description: str = "Missions.") -> dict[str, object]:
    return {**DETAIL_VIDE, "description": description, "page_html": "<html>"}


def test_une_offre_depubliee_n_est_pas_gardee(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    telechargements: list[str] = []

    def lire(url: str) -> dict[str, object]:
        telechargements.append(url)
        # Page « Offre dépubliée » : lue, mais sans description.
        return {**DETAIL_VIDE, "page_html": "<html>Offre dépubliée"}

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", lire)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    for _ in range(2):
        with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
            controleur.consulter()

    assert len(telechargements) == 2


def test_consulter_ouvre_la_fenetre_avant_la_fin_du_telechargement(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        controleur_recherche, "recuperer_detail_offre", Mock(return_value=_detail_lu())
    )
    ordre: list[str] = []
    controleur.detail_attendu.connect(lambda apercu: ordre.append(apercu["titre"]))
    controleur.detail_pret.connect(lambda _: ordre.append("pret"))
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
        controleur.consulter()

    assert ordre == ["Attaché(e) d'administration RH", "pret"]


def test_consulter_deux_fois_ne_telecharge_qu_une_fois(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    telechargements: list[str] = []

    def lire(url: str) -> dict[str, object]:
        telechargements.append(url)
        return _detail_lu()

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", lire)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    for _ in range(2):
        with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
            controleur.consulter()

    assert len(telechargements) == 1


def test_une_fiche_illisible_n_est_pas_gardee(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    telechargements: list[str] = []

    def lire(url: str) -> dict[str, object]:
        telechargements.append(url)
        return dict(DETAIL_VIDE)

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", lire)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    for _ in range(2):
        with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
            controleur.consulter()

    assert len(telechargements) == 2


def test_precharger_selection_prepare_la_consultation(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    telechargements: list[str] = []

    def lire(url: str) -> dict[str, object]:
        telechargements.append(url)
        return _detail_lu()

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", lire)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)
    controleur.precharger_selection()
    qtbot.waitUntil(lambda: not controleur._taches, timeout=5000)

    with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
        controleur.consulter()

    assert len(telechargements) == 1


# --- robustesse (revue de code) ---


def test_exception_inattendue_pendant_la_recherche_ne_bloque_pas_l_ecran(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    casse = Mock(side_effect=KeyError("imprévu"))

    monkeypatch.setattr(travailleurs, "rechercher_toutes_sources", casse)
    controleur.lancer()
    qtbot.waitUntil(lambda: controleur.property("phase") == "erreur", timeout=5000)
    qtbot.waitUntil(lambda: controleur._thread is None, timeout=5000)

    assert controleur.property("erreur") == travailleurs.MESSAGE_INATTENDU
    assert controleur.property("texte_bouton") == "Lancer la recherche"


def test_exception_pendant_l_affichage_du_resultat_est_signalee(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    casse = Mock(side_effect=OSError("disque"))

    monkeypatch.setattr(controleur_recherche, "post_traiter_resultats", casse)
    controleur.lancer()
    qtbot.waitUntil(lambda: controleur.property("phase") == "erreur", timeout=5000)
    assert controleur.property("erreur") == travailleurs.MESSAGE_INATTENDU


def test_source_en_echec_est_marquee_indisponible_sans_lire_le_texte(
    controleur: ControleurRecherche,
) -> None:
    controleur._on_source_en_cours("Passerelles")
    controleur._on_avertissement("Un message sans le mot habituel")
    assert controleur.property("avancement") == [
        {"nom": "Passerelles", "etat": "en cours…"}
    ]

    controleur._on_echec_source("Passerelles")
    assert controleur.property("avancement") == [
        {"nom": "Passerelles", "etat": "indisponible"}
    ]
    assert "Un message sans le mot habituel" in controleur.property("avertissements")


def test_echec_du_prechargement_ne_montre_aucune_erreur(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    casse = Mock(side_effect=RuntimeError("site injoignable"))

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", casse)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)
    erreurs: list[str] = []
    controleur.action_echouee.connect(erreurs.append)

    controleur.precharger_selection()
    qtbot.waitUntil(lambda: not controleur._taches, timeout=5000)

    assert erreurs == []
    assert controleur._silencieuses == set()


def test_echec_de_la_consultation_est_montre(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    casse = Mock(side_effect=RuntimeError("site injoignable"))

    monkeypatch.setattr(controleur_recherche, "recuperer_detail_offre", casse)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    with qtbot.waitSignal(controleur.action_echouee, timeout=5000) as signal:
        controleur.consulter()
    assert signal.args == ["Opération impossible : site injoignable"]


def test_verrous_par_url_sont_retires_apres_usage(
    controleur: ControleurRecherche, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        controleur_recherche, "recuperer_detail_offre", Mock(return_value=_detail_lu())
    )
    for numero in range(5):
        controleur._lire_detail(f"https://exemple.test/{numero}")
    assert controleur._verrous_url == {}


def test_fiches_de_poste_ecrites_par_lots_et_a_l_arret(
    controleur: ControleurRecherche, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        controleur_recherche, "recuperer_detail_offre", Mock(return_value=_detail_lu())
    )
    lot = controleur_recherche.ENREGISTREMENT_DETAILS_PAR_LOT
    for numero in range(lot - 1):
        controleur._lire_detail(f"https://exemple.test/{numero}")
    assert not cache.CHEMIN_DETAILS.exists()

    controleur._lire_detail("https://exemple.test/dernier")
    assert cache.CHEMIN_DETAILS.exists()

    cache.CHEMIN_DETAILS.unlink()
    controleur._lire_detail("https://exemple.test/apres")
    assert not cache.CHEMIN_DETAILS.exists()
    controleur.arreter()
    assert cache.CHEMIN_DETAILS.exists()


def test_consulter_signale_une_offre_deja_suivie(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        controleur_recherche, "recuperer_detail_offre", Mock(return_value=_detail_lu())
    )
    fiches: list[dict[str, object]] = []
    controleur.detail_pret.connect(fiches.append)
    controleur.lancer()
    _attendre(controleur, qtbot)
    controleur.selectionner(0)

    with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
        controleur.consulter()
    assert fiches[-1]["suivable"] is True
    assert fiches[-1]["dejaSuivie"] is False

    monkeypatch.setattr(
        controleur_recherche,
        "charger_candidatures",
        lambda: {fiches[-1]["reference"]: {}},
    )
    with qtbot.waitSignal(controleur.detail_pret, timeout=5000):
        controleur.consulter()
    assert fiches[-1]["dejaSuivie"] is True


@pytest.mark.usefixtures("qapp")
def test_arreter_pendant_une_recherche_interrompt_les_attentes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def longue(*_: object, **__: object) -> None:
        reseau.patienter(30)
        raise travailleurs.RechercheImpossible("interrompue")

    monkeypatch.setattr(travailleurs, "rechercher_toutes_sources", longue)
    controleur = ControleurRecherche({})
    controleur.lancer()

    debut = time.monotonic()
    controleur.arreter()

    assert time.monotonic() - debut < 5
    assert not reseau._arret.is_set()


def test_annuler_abandonne_la_recherche_puis_permet_de_relancer(
    controleur: ControleurRecherche, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    debut, suite = threading.Event(), threading.Event()

    def _csp(appel: Appel) -> Resultat:
        debut.set()
        suite.wait(5)
        assert appel.on_page is not None
        appel.on_page(1, 2)
        return [_offre("O1", "Attaché")], 1, False

    monkeypatch.setattr(
        ChoisirLeServicePublic, "rechercher", SourceFactice(_csp).rechercher
    )
    controleur.annuler()
    assert controleur.property("phase") == "vide"
    controleur.lancer()
    qtbot.waitUntil(debut.is_set)
    controleur.annuler()
    assert controleur.property("annulation") is True
    assert controleur.property("statut") == "Annulation…"
    suite.set()
    _attendre(controleur, qtbot)
    qtbot.waitUntil(lambda: controleur.property("annulation") is False)
    assert controleur.property("phase") == "annulee"

    controleur.lancer()
    _attendre(controleur, qtbot)
    assert controleur.property("phase") == "resultats"
