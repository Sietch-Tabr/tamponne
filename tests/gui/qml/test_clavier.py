"""Parcours au clavier du registre et du calendrier (Registre.qml, ChampDate.qml)."""

from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtCore import Q_ARG, QDate, QMetaObject, QObject, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot
from shiboken6 import Shiboken

from outils import donnees_demo
from src.donnees import candidatures, parametres_sources
from src.gui import application
from src.gui.controleurs.recherche import ControleurRecherche
from src.gui.pont import Pont
from src.types import Offre


@pytest.fixture
def fenetre(
    qapp: QApplication, tmp_path: Path
) -> Iterator[tuple[QQuickWindow, ControleurRecherche]]:
    parametres_sources.sauvegarder_sources_actives(
        {cle: False for cle in parametres_sources.SOURCES_DISPONIBLES}
    )
    donnees_demo.installer(tmp_path / "donnees")
    pont = Pont(qapp, orgas_cache={})
    moteur: QQmlApplicationEngine = application.creer_moteur(pont)
    moteur.load(
        QUrl.fromLocalFile(str(application.DOSSIER_QML / "Tamponne" / "Fenetre.qml"))
    )
    fenetre = cast(
        QQuickWindow,
        Shiboken.wrapInstance(
            Shiboken.getCppPointer(moteur.rootObjects()[0])[0], QQuickWindow
        ),
    )
    fenetre.setProperty("ecransEnAvance", 5)
    fenetre.resize(1280, 700)
    fenetre.show()
    fenetre.requestActivate()
    qapp.processEvents()
    yield fenetre, cast(ControleurRecherche, pont.property("recherche"))
    pont.arreter()
    del fenetre, moteur


def _objet(fenetre: QQuickWindow, nom: str) -> QQuickItem:
    objet = fenetre.findChild(QObject, nom)
    assert isinstance(objet, QQuickItem)
    return objet


def test_les_fleches_font_suivre_le_registre(
    fenetre: tuple[QQuickWindow, ControleurRecherche], qtbot: QtBot
) -> None:
    ecran, recherche = fenetre
    ecran.setProperty("ongletCourant", 1)
    donnees_demo.remplir_registre(recherche)
    base = recherche._proxy.offres_visibles()[0]
    recherche._modele.definir_offres(
        [cast(Offre, {**base, "reference": f"X{i}"}) for i in range(60)], set()
    )
    table = _objet(ecran, "tableRegistre")
    qtbot.waitUntil(lambda: table.property("contentHeight") > table.height() > 0)
    recherche.selectionner(0)
    table.forceActiveFocus()
    for _ in range(40):
        QTest.keyClick(ecran, Qt.Key.Key_Down)
    assert recherche.property("ligne_selectionnee") == 40
    qtbot.waitUntil(lambda: table.property("contentY") > 0)

    message = _objet(ecran, "filtreSansResultat")
    assert not message.isVisible()
    recherche.filtrer("introuvable")
    qtbot.waitUntil(message.isVisible)


def test_le_calendrier_se_parcourt_au_clavier(
    fenetre: tuple[QQuickWindow, ControleurRecherche], qtbot: QtBot
) -> None:
    ecran, _ = fenetre
    ecran.setProperty("ongletCourant", 2)
    reference = next(iter(candidatures.charger_candidatures()))
    QMetaObject.invokeMethod(
        _objet(ecran, "ecranSuivi"), "ouvrirEvenement", Q_ARG(str, reference)
    )
    champ = _objet(ecran, "champDate")
    qtbot.waitUntil(champ.isVisible)
    champ.setProperty("dateChoisie", QDate(2026, 9, 26))
    champ.forceActiveFocus()
    QTest.keyClick(ecran, Qt.Key.Key_Space)
    qtbot.waitUntil(lambda: not champ.hasActiveFocus())
    for touche in (Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_PageDown):
        QTest.keyClick(ecran, touche)
    QTest.keyClick(ecran, Qt.Key.Key_Return)
    # 26/09 + 1 jour + 1 semaine = 04/10, puis un mois de plus.
    assert champ.property("dateIso") == "2026-11-04"
    qtbot.waitUntil(champ.hasActiveFocus)


def test_replier_un_groupe_garde_le_focus(
    fenetre: tuple[QQuickWindow, ControleurRecherche], qtbot: QtBot
) -> None:
    ecran, recherche = fenetre
    ecran.setProperty("ongletCourant", 1)
    recherche.remplacer_organisations(
        {f"M{g}": {f"o{g}-{i}": 100 * g + i for i in range(3)} for g in range(8)}
    )
    QMetaObject.invokeMethod(
        _objet(ecran, "ecranRecherche"),
        "ouvrirSelection",
        Q_ARG(str, "organisations"),
        Q_ARG(str, "organisations"),
    )
    dialogue = ecran.findChild(QObject, "dialogueSelection")
    assert dialogue is not None
    qtbot.waitUntil(lambda: bool(dialogue.property("opened")))

    def atteindre_chevron() -> None:
        for _ in range(60):
            QTest.keyClick(ecran, Qt.Key.Key_Tab)
            if ecran.activeFocusItem().objectName() == "chevronGroupe":
                return
        pytest.fail("Aucun chevron atteint au clavier.")

    atteindre_chevron()
    nombre = len(dialogue.property("lignes").toVariant())
    QTest.keyClick(ecran, Qt.Key.Key_Space)
    assert len(dialogue.property("lignes").toVariant()) != nombre
    assert ecran.activeFocusItem().objectName() == "chevronGroupe"
