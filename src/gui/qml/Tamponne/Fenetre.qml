pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Tamponne

/*! Fenêtre principale : bande de menus bristol, bureau avec logotype et
    interrupteur jour/nuit, onglets d'intercalaire et chemise kraft qui
    reçoit l'écran de l'onglet actif. */
ApplicationWindow {
    id: fenetre

    /*! Objet Python `src.gui.pont.Pont` (actions et états métier). */
    required property var pont

    /*! Index de l'onglet actif : 0 Profils, 1 Recherche, 2 Suivi, 3 Aide, 4 Réglages. */
    property int ongletCourant: 0

    /*! Nombre d'écrans créés en avance après la première image (les autres
        le sont à la première visite). */
    property int ecransEnAvance: 0

    function ecranChargeJusqua(index: int): bool {
        return ongletCourant === index || ecransEnAvance > index
    }

    Timer {
        interval: 40
        running: fenetre.ecransEnAvance < 5
        repeat: true
        onTriggered: fenetre.ecransEnAvance++
    }

    width: 1280
    height: 900
    minimumWidth: 1180
    minimumHeight: 700
    visible: true
    title: "Tamponné"
    color: Theme.bureau

    Connections {
        target: fenetre.pont.profils
        function onLancement_demande(nom: string) {
            fenetre.ongletCourant = 1
            fenetre.pont.recherche.lancer_profil(nom)
        }
        function onModification_demandee(nom: string) {
            fenetre.ongletCourant = 1
            fenetre.pont.recherche.modifier_profil(nom)
        }
    }

    // La question du raccourci est posée au démarrage, avant que l'écran
    // Réglages (créé plus tard) puisse l'entendre : elle vit donc ici.
    Connections {
        target: fenetre.pont.reglages
        function onQuestion_raccourci(question: string) { dialogueRaccourci.demander(question) }
    }

    DialogueRaccourci {
        id: dialogueRaccourci
        objectName: "dialogueRaccourci"
        onAjoutDemande: fenetre.pont.reglages.ajouter_raccourci()
        onRetraitDemande: fenetre.pont.reglages.retirer_raccourci()
        onRefus: fenetre.pont.reglages.refuser_raccourci()
    }

    Connections {
        target: fenetre.pont.recherche
        function onRetour_profils() { fenetre.ongletCourant = 0 }
    }

    // Les écrans relisent leurs données à chaque retour : une recherche
    // met à jour les nouvelles d'une demande, « Tamponner pour suivi » ajoute un dossier,
    // un export de recherche s'ajoute au dossier des exports.
    onOngletCourantChanged: {
        if (ongletCourant === 0)
            pont.profils.rafraichir()
        else if (ongletCourant === 2) {
            pont.suivi.rafraichir()
            pont.suivi.verifier_si_necessaire()
        }
        else if (ongletCourant === 4)
            pont.reglages.actualiser_exports()
    }

    function nouvelleRecherche() {
        pont.recherche.nouvelle_recherche()
        ongletCourant = 1
    }

    menuBar: BandeMenus {
        onNouvelleRecherche: fenetre.nouvelleRecherche()
        onOuvrirSuivi: fenetre.ongletCourant = 2
        onOuvrirAide: fenetre.ongletCourant = 3
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        // 16 px sous la bande de menus, comme la maquette.
        anchors.topMargin: 16
        anchors.bottomMargin: 28
        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.rightMargin: 6
            Layout.bottomMargin: 18
            spacing: 20

            Logotype {}
            Text {
                objectName: "sousTitre"
                readonly property int nombreSources: Object.values(fenetre.pont.reglages.sources_actives)
                    .filter(active => active).length
                text: "Offres de la fonction publique · " + nombreSources
                    + (nombreSources > 1 ? " sources" : " source")
                color: Theme.sousLogo
                font.family: Theme.policeTexte
                font.pixelSize: 15
            }
            Item { Layout.fillWidth: true }
            BoutonLampe {
                allumee: Theme.nuit
                onClicked: {
                    Theme.mode = Theme.nuit ? "clair" : "sombre"
                    fenetre.pont.enregistrer_mode_theme(Theme.mode)
                }
            }
        }

        Row {
            Layout.leftMargin: 20
            Layout.preferredHeight: 52
            spacing: 4

            Repeater {
                model: [
                    "Profils",
                    "Recherche",
                    "Suivi",
                    "Aide",
                    "Réglages"
                ]
                Onglet {
                    required property string modelData
                    required property int index
                    anchors.bottom: parent.bottom
                    text: modelData
                    actif: fenetre.ongletCourant === index
                    pastille: index === 4 && fenetre.pont.mise_a_jour_disponible
                    onClicked: fenetre.ongletCourant = index
                }
            }
        }

        Rectangle {
            id: chemise
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Theme.kraft
            topLeftRadius: 4
            topRightRadius: 12
            bottomLeftRadius: 12
            bottomRightRadius: 12

            StackLayout {
                anchors.fill: parent
                currentIndex: fenetre.ongletCourant

                // L'écran de l'onglet actif est créé tout de suite, les autres
                // un par un après la première image : la fenêtre s'ouvre plus vite.
                Loader {
                    active: fenetre.ecranChargeJusqua(0)
                    sourceComponent: EcranProfils {
                        objectName: "ecranProfils"
                        profils: fenetre.pont.profils
                        onNouvelleFiche: fenetre.nouvelleRecherche()
                    }
                }
                Loader {
                    active: fenetre.ecranChargeJusqua(1)
                    sourceComponent: EcranRecherche {
                        objectName: "ecranRecherche"
                        recherche: fenetre.pont.recherche
                        suivi: fenetre.pont.suivi
                        onSuiviDemande: fenetre.ongletCourant = 2
                    }
                }
                Loader {
                    active: fenetre.ecranChargeJusqua(2)
                    sourceComponent: EcranSuivi {
                        objectName: "ecranSuivi"
                        suivi: fenetre.pont.suivi
                    }
                }
                Loader {
                    active: fenetre.ecranChargeJusqua(3)
                    sourceComponent: EcranAide { objectName: "ecranAide" }
                }
                Loader {
                    active: fenetre.ecranChargeJusqua(4)
                    sourceComponent: EcranReglages {
                        objectName: "ecranReglages"
                        reglages: fenetre.pont.reglages
                        onModeThemeChoisi: mode => fenetre.pont.enregistrer_mode_theme(mode)
                    }
                }
            }
        }
    }
}
