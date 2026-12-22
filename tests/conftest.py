"""Configuration pytest partagée."""

import os
import socket
from pathlib import Path
from unittest.mock import Mock

# Rendu Qt hors écran, identique avec ou sans affichage réel ; doit être
# posé avant tout import de PySide6.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from src import lanceur, maj
from src.donnees import (
    cache,
    candidatures,
    parametres_affichage,
    parametres_sources,
    profils,
)
from src.gui import travailleurs
from src.recherche import export
from src.systeme import raccourci


@pytest.fixture(autouse=True)
def _pas_de_verification_maj_reseau(monkeypatch: pytest.MonkeyPatch) -> None:
    """La vérification de mise à jour (`ControleurReglages`) ne doit jamais
    faire de vrai appel réseau pendant les tests (même logique que la
    désactivation des sources réseau, voir CLAUDE.md)."""
    monkeypatch.setattr(travailleurs, "verifier_derniere_publication", lambda: None)


@pytest.fixture(autouse=True)
def _pas_de_verification_des_offres_reseau(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ouvrir l'écran Suivi lance la vérification automatique des offres :
    jamais de vrai appel réseau (une requête encore en vol au démarrage du test
    suivant, une fois l'interdiction levée, atteindrait le vrai site)."""
    injoignable = Mock(
        side_effect=RuntimeError("Vérification interdite pendant les tests.")
    )

    monkeypatch.setattr(travailleurs, "verifier_disponibilite", injoignable)


@pytest.fixture(autouse=True)
def _rediriger_affichage_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le choix de thème (écran Réglages) ne doit jamais toucher le vrai
    data/affichage.json pendant les tests."""
    monkeypatch.setattr(
        parametres_affichage, "CHEMIN_AFFICHAGE", tmp_path / "affichage.json"
    )


@pytest.fixture(autouse=True)
def _rediriger_sources_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cocher une source l'enregistre : jamais le vrai data/sources.json."""
    monkeypatch.setattr(parametres_sources, "CHEMIN_SOURCES", tmp_path / "sources.json")


@pytest.fixture(autouse=True)
def _rediriger_candidatures_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le `Pont` de l'interface QML charge les candidatures dès sa
    construction : jamais le vrai data/candidatures.json pendant les tests."""
    monkeypatch.setattr(
        candidatures, "CHEMIN_CANDIDATURES", tmp_path / "candidatures.json"
    )
    monkeypatch.setattr(candidatures, "DOSSIER_ARCHIVES", tmp_path / "archives")


@pytest.fixture(autouse=True)
def _rediriger_exports_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L'écran Réglages lit et supprime les exports HTML : jamais le vrai
    dossier exports/ pendant les tests."""
    monkeypatch.setattr(export, "DOSSIER_EXPORTS", tmp_path / "exports")


@pytest.fixture(autouse=True)
def _rediriger_profils_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le `Pont` de l'interface QML charge les profils dès sa construction."""
    monkeypatch.setattr(profils, "CHEMIN_PROFILS", tmp_path / "profils.json")


@pytest.fixture(autouse=True)
def _rediriger_caches_vers_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Lancer une fiche met à jour le cache des offres vues : jamais le vrai
    data/offres.json (ni data/cache.json, data/fiches.json) pendant les tests."""
    monkeypatch.setattr(cache, "CHEMIN_OFFRES", tmp_path / "offres.json")
    monkeypatch.setattr(cache, "CHEMIN_CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(cache, "CHEMIN_FICHES", tmp_path / "fiches.json")
    monkeypatch.setattr(cache, "CHEMIN_DETAILS", tmp_path / "details.json")


@pytest.fixture(autouse=True)
def _rediriger_raccourci_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Jamais de raccourci dans le vrai menu des applications pendant les
    tests : profil utilisateur et préférence redirigés."""
    profil = tmp_path / "profil"
    monkeypatch.setenv("HOME", str(profil))
    monkeypatch.setenv("APPDATA", str(profil / "AppData/Roaming"))
    monkeypatch.setenv("XDG_DATA_HOME", str(profil / ".local/share"))
    monkeypatch.setattr(raccourci, "CHEMIN_PREFERENCE", tmp_path / "raccourci.json")


@pytest.fixture(autouse=True)
def _rediriger_maj_vers_tmp(
    tmp_path: Path,
    tmp_path_factory: pytest.TempPathFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """« Installer et redémarrer » pose le marqueur de mise à jour et
    l'interface valide la dernière : jamais dans le vrai data/ ni à la
    racine de l'installation pendant les tests (racine hors de `tmp_path`,
    que certains tests inventorient)."""
    monkeypatch.setattr(maj, "CHEMIN_RACINE", tmp_path_factory.mktemp("installation"))
    monkeypatch.setattr(maj, "CHEMIN_MARQUEUR", tmp_path / "maj_disponible.json")
    monkeypatch.setattr(maj, "CHEMIN_ECHEC", tmp_path / "maj_echouee.json")


@pytest.fixture(autouse=True)
def _rediriger_journal_vers_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Le lanceur note ses messages dans le journal : jamais dans le vrai
    data/tamponne.log pendant les tests."""
    monkeypatch.setattr(lanceur, "CHEMIN_JOURNAL", tmp_path / "tamponne.log")

    monkeypatch.setattr(lanceur, "CHEMIN_JOURNAL_ARCHIVE", tmp_path / "tamponne.1.log")


@pytest.fixture(autouse=True)
def _neutraliser_boite_de_dialogue(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Sous Windows, `signaler` ouvre une vraie boîte modale : elle bloquerait
    la série de tests (et la CI) jusqu'à un clic."""
    boite = Mock()
    monkeypatch.setattr(lanceur, "_boite_de_dialogue", boite)
    return boite


@pytest.fixture(autouse=True)
def _reseau_interdit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Aucun test ne joint un vrai site : un appel réseau oublié échoue
    au lieu de passer (ou d'échouer) selon la connexion du moment."""
    connexion_refusee = Mock(
        side_effect=OSError("Connexion réseau interdite pendant les tests.")
    )

    monkeypatch.setattr(socket.socket, "connect", connexion_refusee)
    monkeypatch.setattr(socket.socket, "connect_ex", connexion_refusee)
    monkeypatch.setattr(socket, "create_connection", connexion_refusee)
