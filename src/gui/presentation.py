"""Textes affichés par l'interface, calculés sans Qt pour rester testables
sans rendu : l'interface QML ne fait que les afficher."""

import html
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Final
lazy import urllib.parse

from src.donnees.candidatures import (
    TYPES_EVENEMENT,
    date_depublication,
    depublication_a_signaler,
    dernier_evenement,
    dossier_clos,
    relance_suggeree,
)
from src.filtres import LIBELLES_CATEGORIES, categorie_normalisee, premier_et_reste
from src.types import Candidature, DetailOffre, Profil

LIBELLES_TAMPON: Final[Mapping[str, str]] = {
    "candidature_envoyee": "Envoyée",
    "accuse_reception": "Accusé de réception",
    "entretien_planifie": "Entretien",
    "entretien_passe": "Entretien passé",
    "relance": "Relance",
    "reponse_positive": "Réponse positive",
    "refus": "Refus",
    "autre": "Autre",
}
"""Type d'événement → texte du tampon de l'historique (maquette « dossier »)."""


def reformater_date_iso(date_iso: str, annee_courte: bool = False) -> str:
    """Reformate une date ISO (`YYYY-MM-DD`) en JJ/MM/AAAA, ou JJ/MM/AA si
    `annee_courte`. Retourne la chaîne d'origine si le format n'est pas
    reconnu (ne devrait pas arriver, écrit uniquement par `src.donnees.candidatures`).
    """
    try:
        jour = date.fromisoformat(date_iso)
    except ValueError:
        return date_iso
    return jour.strftime("%d/%m/%y" if annee_courte else "%d/%m/%Y")


MESSAGE_ECRITURE = (
    "Enregistrement impossible\u00a0: vérifier l'espace disque et les droits "
    "du dossier de Tamponné, puis réessayer."
)
"""Écriture des données refusée par le système (disque plein, droits)."""


@dataclass(frozen=True)
class TamponHistorique:
    """Un événement de l'historique, affiché comme un coup de tampon."""

    libelle: str
    date: str
    """Date courte JJ/MM/AA."""
    courant: bool
    """Dernier événement (celui qui donne le statut) : tampon plein et encadré."""
    refus: bool
    """Encre rouge plutôt que l'encre de tampon."""
    positif: bool
    """Réponse positive : encre verte."""
    indice: int
    """Position de l'événement dans l'historique enregistré (modification) ;
    -1 pour le tampon d'information de la dépublication, non modifiable."""
    information: bool = False
    """Constat du site (offre dépubliée), pas un événement de la candidature."""


@dataclass(frozen=True)
class ContenuDossier:
    """Textes d'un dossier de l'écran Suivi."""

    reference: str
    titre: str
    employeur_lieu: str
    statut: str
    """Phrase du statut, en texte droit : l'information ne doit jamais
    dépendre des seuls tampons inclinés."""
    tampons: tuple[TamponHistorique, ...]
    """Historique trié par date (tri stable, comme `dernier_evenement`)."""
    jours_sans_nouvelles: int | None
    """Renseigné seulement si une relance est suggérée (post-it)."""
    disponible: bool
    archive_presente: bool
    """Copie PDF de la fiche gardée : le lien « archive PDF » a quelque chose à ouvrir."""
    clos: bool
    """Issue connue (refus ou réponse positive)."""
    depublication_a_signaler: bool
    """Offre retirée d'un dossier encore ouvert : post-it « poste probablement
    pourvu » (un dossier clos n'a plus besoin de cet avertissement)."""
    depubliee_le: str
    """Date courte JJ/MM/AA de la dépublication, vide si l'offre est en ligne."""


def _phrase_statut(candidature: Candidature, archive_presente: bool) -> str:
    dernier = dernier_evenement(candidature)
    if dernier is None:
        phrase = "aucun événement"
    else:
        libelle = TYPES_EVENEMENT.get(dernier["type"], dernier["type"])
        quand = reformater_date_iso(dernier["date"])
        phrase = f"{libelle[:1].lower()}{libelle[1:]} le {quand}"
        if dernier.get("note"):
            phrase += f" ({dernier['note']})"
    if not candidature.get("disponible", True):
        depuis = date_depublication(candidature)
        phrase += " · offre dépubliée"
        if depuis:
            phrase += f" le {reformater_date_iso(depuis)}"
        if archive_presente:
            phrase += ", archive PDF conservée"
    return phrase


def contenu_dossier(
    reference: str,
    candidature: Candidature,
    aujourd_hui: date,
    archive_presente: bool,
) -> ContenuDossier:
    """Construit les textes d'un dossier de suivi.

    Args:
        reference: Référence de l'offre suivie (clé de `candidatures.json`).
        candidature: Candidature telle que stockée par `src.donnees.candidatures`.
        aujourd_hui: Date du jour, pour le nombre de jours sans nouvelles.
        archive_presente: Vrai si la copie PDF de la fiche existe
            (`src.donnees.candidatures.chemin_archive_pdf`).

    Returns:
        Référence, titre, employeur et lieu, phrase de statut, tampons de
        l'historique et jours sans nouvelles si une relance est suggérée.
    """
    # Tri stable par date, en gardant la position d'origine de chaque événement.
    historique = sorted(
        enumerate(candidature.get("historique") or []),
        key=lambda paire: paire[1]["date"],
    )
    tampons = tuple(
        TamponHistorique(
            libelle=LIBELLES_TAMPON.get(evenement["type"], evenement["type"]),
            date=reformater_date_iso(evenement["date"], annee_courte=True),
            courant=rang == len(historique) - 1,
            refus=evenement["type"] == "refus",
            positif=evenement["type"] == "reponse_positive",
            indice=indice,
        )
        for rang, (indice, evenement) in enumerate(historique)
    )

    depuis = date_depublication(candidature)
    if depuis:
        # Constat daté, rangé parmi les événements sans en être un : il ne
        # change ni le statut, ni la relance, ni le tampon courant.
        position = sum(1 for _, e in historique if e["date"] <= depuis)
        tampons = (
            *tampons[:position],
            TamponHistorique(
                libelle="Offre dépubliée",
                date=reformater_date_iso(depuis, annee_courte=True),
                courant=False,
                refus=False,
                positif=False,
                indice=-1,
                information=True,
            ),
            *tampons[position:],
        )

    jours: int | None = None
    if relance_suggeree(candidature, aujourd_hui) and historique:
        jours = (aujourd_hui - date.fromisoformat(historique[-1][1]["date"])).days

    lieu = candidature.get("offre_localisation") or ""
    employeur = candidature.get("offre_employeur") or ""
    return ContenuDossier(
        reference=reference,
        titre=candidature["offre_titre"],
        employeur_lieu=" · ".join(partie for partie in (employeur, lieu) if partie),
        statut=_phrase_statut(candidature, archive_presente),
        tampons=tampons,
        jours_sans_nouvelles=jours,
        disponible=candidature.get("disponible", True),
        archive_presente=archive_presente,
        clos=dossier_clos(candidature),
        depublication_a_signaler=depublication_a_signaler(candidature),
        depubliee_le=reformater_date_iso(depuis, annee_courte=True) if depuis else "",
    )


@dataclass(frozen=True)
class ContenuDetail:
    """Textes de la fenêtre « fiche de poste » d'une offre."""

    reference: str
    titre: str
    sous_titre: str
    """Employeur, lieu et source connus, séparés par « · »."""
    description: str
    """Rubrique « Description du poste », vide si absente."""
    informations: tuple[tuple[str, str], ...]
    """(libellé, valeur) de la rubrique « Informations », valeurs vides omises."""
    rubriques: tuple[tuple[str, str], ...]
    """(titre, texte) affichés après les informations : « Qui sommes-nous ? »
    puis les sections complémentaires de l'offre."""
    lien_postuler: str
    """Portail de candidature, vide s'il n'est pas en https ou s'il mène à la
    page de l'offre elle-même (le bouton « Postuler » serait un doublon)."""
    url: str
    """Offre en ligne, vide si elle n'est pas en https."""
    archive_presente: bool


def _meme_adresse(a: str, b: str) -> bool:
    """Vrai si deux liens désignent la même page (casse du domaine, `/` final
    et ancre ignorés)."""

    def normalisee(lien: str) -> tuple[str, str, str, str]:
        morceaux = urllib.parse.urlsplit(lien.strip())
        return (
            morceaux.scheme.lower(),
            morceaux.netloc.lower(),
            morceaux.path.rstrip("/"),
            morceaux.query,
        )

    return normalisee(a) == normalisee(b)


def contenu_detail(
    reference: str,
    titre: str,
    parties_sous_titre: list[str],
    detail: DetailOffre,
    url: str,
    archive_presente: bool,
) -> ContenuDetail:
    """Construit le contenu de la fenêtre de détail d'une offre.

    Args:
        reference: Référence de l'offre.
        titre: Intitulé du poste.
        parties_sous_titre: Employeur, lieu, source… (les vides sont ignorés).
        detail: Détail structuré de l'offre (`src.types.DetailOffre`).
        url: URL de l'offre en ligne.
        archive_presente: Vrai si la copie PDF archivée existe.

    Returns:
        Description, informations non vides, rubriques suivantes et liens
        utilisables (https uniquement) ; le lien de candidature est vide s'il
        mène à la page de l'offre.
    """
    rubriques: list[tuple[str, str]] = []
    informations = tuple(
        (libelle, str(detail.get(cle) or ""))
        for libelle, cle in (
            ("Salaire", "salaire"),
            ("Expérience requise", "experience_requise"),
            ("Formation requise", "formation_requise"),
            ("Secteur", "secteur"),
            ("Publiée le", "date_publication"),
            ("Date limite", "date_limite"),
        )
        if detail.get(cle)
    )
    if detail.get("a_propos_employeur"):
        rubriques.append(("Qui sommes-nous\u00a0?", detail["a_propos_employeur"]))
    rubriques.extend((detail.get("sections_complementaires") or {}).items())
    lien = detail.get("lien_postuler") or ""
    if _meme_adresse(lien, url):
        lien = ""
    return ContenuDetail(
        reference=reference,
        titre=titre,
        sous_titre=" · ".join(p for p in parties_sous_titre if p),
        description=detail.get("description") or "",
        informations=informations,
        rubriques=tuple(rubriques),
        lien_postuler=lien if lien.startswith("https://") else "",
        url=url if url.startswith("https://") else "",
        archive_presente=archive_presente,
    )


_VERSANTS_FICHE: Final[Mapping[str, str]] = {
    "etat": "État",
    "hospitalier": "Hospitalier",
    "territorial": "Territorial",
}


def _autres_criteres(profil: Profil, categories: list[str]) -> list[str]:
    """Domaines, organisations, grades, expérience, date de publication,
    mot-clé et grades supérieurs d'un profil, dans l'ordre de la fiche."""
    autres: list[str] = []
    if domaines := profil.get("domaines"):
        autres.append(premier_et_reste(domaines))
    if organisations := profil.get("organisations"):
        autres.append(premier_et_reste([o.split(" - ")[-1] for o in organisations]))
    if grades := profil.get("grades"):
        autres.append(premier_et_reste(grades))
    autres.extend(
        valeur.lower()
        for valeur in (profil.get("experience"), profil.get("date_publication"))
        if valeur
    )
    if mot_cle := profil.get("query"):
        autres.append(f"mot-clé «\u00a0{mot_cle}\u00a0»")
    # Les grades supérieurs (IDIV, IP, AFIPA) ne concernent que la catégorie A+.
    if not categories or any(c.startswith("A+") for c in categories):
        inclus = profil.get("grades_superieurs")
        autres.append(f"grades supérieurs {'inclus' if inclus else 'exclus'}")
    return autres


def lignes_fiche(profil: Profil) -> list[str]:
    """Résumé d'un profil sur la fiche bristol de l'écran Profils.

    Args:
        profil: Profil tel que stocké par `src.donnees.profils`.

    Returns:
        Une à trois lignes : catégories et versants ; lieu et options ;
        autres critères (domaines, organisations, grades, expérience,
        date de publication, mot-clé, grades supérieurs quand la catégorie
        A+ est concernée), omise s'il n'y en a aucun.
    """
    categories = [
        LIBELLES_CATEGORIES.get(c, c)
        for c in dict.fromkeys(
            map(categorie_normalisee, profil.get("categories") or [])
        )
    ]
    versants = [_VERSANTS_FICHE.get(v, v) for v in profil.get("versants") or []]
    ligne_statut = " · ".join(
        [
            ("Cat. " + ", ".join(categories)) if categories else "Toutes catégories",
            ", ".join(versants) if versants else "tous versants",
        ]
    )

    localisations = profil.get("localisations") or []
    lieu = [premier_et_reste(localisations) if localisations else "Toute la France"]
    if profil.get("teletravail"):
        lieu.append("télétravail")
    if profil.get("management"):
        lieu.append("management")

    lignes = [ligne_statut, " · ".join(lieu)]
    if autres := _autres_criteres(profil, categories):
        lignes.append(" · ".join(autres))
    return lignes


def texte_nombre_fiches(nombre: int) -> str:
    """Compteur sous le titre « Mes demandes de recherche »."""
    return f"{nombre} demande{'s' if nombre > 1 else ''} classée{'s' if nombre > 1 else ''}"


def libelle_selection(selection: list[str]) -> str:
    """Valeur affichée à droite d'une ligne de choix du formulaire
    (« tous », le nom de l'unique élément choisi, ou « N cochés »)."""
    if not selection:
        return "tous"
    if len(selection) == 1:
        return selection[0].split(" - ")[-1]
    return f"{len(selection)} cochés"


def resume_registre(
    nombre: int, nouvelles: int, ecartees: int, horodatage: datetime
) -> str:
    """Ligne sous le titre « Registre des offres » après une recherche.

    Args:
        nombre: Offres inscrites au registre.
        nouvelles: Offres jamais vues pour la fiche lancée.
        ecartees: Offres écartées par le filtre des grades supérieurs.
        horodatage: Fin de la recherche.
    """
    parties = [f"{nombre} inscrite{'s' if nombre > 1 else ''}"]
    if nouvelles:
        parties.append(f"{nouvelles} nouvelle{'s' if nouvelles > 1 else ''}")
    if ecartees:
        parties.append(
            f"{ecartees} écartée{'s' if ecartees > 1 else ''} (grades supérieurs)"
        )
    parties.append(horodatage.strftime("%d/%m/%Y %H:%M"))
    return " · ".join(parties)


def date_courte(date_affichee: str) -> str:
    """JJ/MM/AAAA → JJ/MM/AA pour la colonne « Publiée » du registre ;
    toute autre valeur est rendue telle quelle."""
    morceaux = date_affichee.split("/")
    if len(morceaux) == 3 and len(morceaux[2]) == 4 and morceaux[2].isdigit():
        return f"{morceaux[0]}/{morceaux[1]}/{morceaux[2][2:]}"
    return date_affichee


def evenement_propose(candidature: Candidature, aujourd_hui: date) -> tuple[str, str]:
    """Type et date (ISO) proposés à l'ouverture de « Ajouter un événement ».

    La suite d'un dossier vient toujours après son dernier événement : la
    date proposée est celle du plus récent, le type celui qui le suit dans
    `TYPES_EVENEMENT`. Sans historique : « Candidature envoyée » du jour.
    """
    dernier = dernier_evenement(candidature)
    types = list(TYPES_EVENEMENT)
    if dernier is None:
        return types[0], aujourd_hui.isoformat()
    rang = types.index(dernier["type"]) if dernier["type"] in types else len(types) - 1
    return types[min(rang + 1, len(types) - 1)], dernier["date"]


_CODE = re.compile(r"`([^`]+)`")
_GRAS = re.compile(r"\*\*(.+?)\*\*")
_LIEN = re.compile(r"\[([^\]]+)\]\(([^)\s\"<>]+)\)")
_PUCE = re.compile(r"^[-*+] +")


def _en_ligne(texte: str) -> str:
    """Code, gras et liens d'une ligne Markdown, après échappement HTML."""
    texte = html.escape(texte, quote=False)
    texte = _CODE.sub(r'<span style="font-weight:600">\1</span>', texte)
    texte = _GRAS.sub(r"<b>\1</b>", texte)

    def lien(trouve: re.Match[str]) -> str:
        libelle, url = trouve.group(1), trouve.group(2)
        if not url.startswith("https://"):
            return libelle
        return f'<a href="{url}">{libelle}</a>'

    return _LIEN.sub(lien, texte)


def _marges(blocs: list[str]) -> str:
    """12 px avant un bloc, sauf le premier ; 0 après (titre collé à sa liste)."""
    haut = 12 if blocs else 0
    return f' style="margin-top:{haut}px;margin-bottom:0"'


class _NotesHtml:
    """Construit le HTML des notes de version ligne à ligne : un paragraphe ou
    une liste à puces en cours est clos par la ligne suivante qui n'en est pas."""

    def __init__(self) -> None:
        self.blocs: list[str] = []
        self.paragraphe: list[str] = []
        self.puces: list[str] = []

    def fermer(self) -> None:
        if self.paragraphe:
            texte = _en_ligne(" ".join(self.paragraphe))
            self.blocs.append(f"<p{_marges(self.blocs)}>{texte}</p>")
            self.paragraphe.clear()
        if self.puces:
            elements = "".join(f"<li>{_en_ligne(p)}</li>" for p in self.puces)
            self.blocs.append(
                f'<ul style="margin-top:4px;margin-bottom:0">{elements}</ul>'
            )
            self.puces.clear()

    def titre(self, brute: str) -> None:
        self.fermer()
        texte = _en_ligne(brute.lstrip("#").strip())
        self.blocs.append(f"<p{_marges(self.blocs)}><b>{texte}</b></p>")

    def puce(self, brute: str) -> None:
        if self.paragraphe:
            self.fermer()
        self.puces.append(_PUCE.sub("", brute))

    def texte(self, ligne: str, brute: str) -> None:
        if self.puces and ligne[:1].isspace():
            self.puces[-1] += " " + brute  # suite d'une puce, indentée
            return
        if self.puces:
            self.fermer()
        self.paragraphe.append(brute)

    def ligne(self, ligne: str) -> None:
        brute = ligne.strip()
        if not brute:
            self.fermer()
        elif brute.startswith("#"):
            self.titre(brute)
        elif _PUCE.match(brute):
            self.puce(brute)
        else:
            self.texte(ligne, brute)


def notes_en_html(markdown: str) -> str:
    """Notes de version GitHub (Markdown) en HTML au style maîtrisé.

    Le rendu Markdown de Qt affiche le code dans une police de secours et
    agrandit les titres : seuls les éléments des publications du projet
    sont convertis (titres, listes à puces, paragraphes, `code`, gras,
    liens https), le reste est gardé en texte échappé.

    Args:
        markdown: Corps de la publication (`InfoMaj["notes"]`).

    Returns:
        Fragment HTML pour un `Text` QML en `RichText`.
    """
    notes = _NotesHtml()
    for ligne in markdown.replace("\r\n", "\n").split("\n"):
        notes.ligne(ligne)
    notes.fermer()
    return "".join(notes.blocs)


TEXTES_RACCOURCI: Final[Mapping[str, str]] = {
    "absent": "Tamponné n'est pas encore dans le menu des applications.",
    "a_jour": "Tamponné figure dans le menu des applications.",
    "deplace": "Le dossier a été déplacé\u00a0: le raccourci ne trouve plus Tamponné.",
}
"""État du raccourci (`src.systeme.raccourci.etat`) → phrase de la feuille Raccourci."""


def texte_avis_sans_publication(installee: str, en_cours: bool, en_echec: bool) -> str:
    """Objet de l'avis de mise à jour quand aucune publication n'est
    proposée : vérification en cours, impossible (`en_echec` ; la cause
    s'affiche à part) ou version déjà la plus récente."""
    if en_cours:
        return f"version {installee} installée, recherche d'une mise à jour…"
    if en_echec:
        return (
            f"version {installee} installée\u00a0; impossible de savoir s'il "
            "existe une version plus récente."
        )
    return f"version {installee} installée, rien de plus récent."


def texte_offres_non_verifiees(nombre: int, erreur: str) -> str:
    """Avertissement de l'écran Suivi après une vérification où `nombre`
    offres n'ont pas pu être consultées (vide si aucune), avec le détail
    technique de la première erreur."""
    if nombre == 0:
        return ""
    offres = "1 offre non vérifiée" if nombre == 1 else f"{nombre} offres non vérifiées"
    return (
        f"{offres}\u00a0: le site de l'offre ne répond pas (connexion internet "
        f"ou proxy). Réessayez plus tard.\nDétail\u00a0: {erreur}"
    )


def texte_confirmation_import(nom_fichier: str) -> str:
    """Question posée avant de remplacer les données par une sauvegarde ;
    le nom du fichier ne se coupe pas (espaces et traits d'union insécables)."""
    insecable = nom_fichier.replace(" ", "\u00a0").replace("-", "\u2011")
    return (
        "Remplacer toutes vos données par celles de "
        f"«\u00a0{insecable}\u00a0»\u00a0? Une copie des données actuelles "
        "est conservée. Tamponné redémarrera ensuite."
    )


_NOMS_MOIS: Final = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def texte_date_cache(moment: datetime | None) -> str:
    """Date de mise en cache des organisations, en heure locale
    (« En cache depuis le 12 octobre 2026 à 14 h 05 ») ; vide sans cache."""
    if moment is None:
        return ""
    local = moment.astimezone()
    jour = "1er" if local.day == 1 else str(local.day)
    return (
        f"En cache depuis le {jour}\u00a0{_NOMS_MOIS[local.month - 1]}\u00a0"
        f"{local.year} à\u00a0{local.hour}\u00a0h\u00a0{local.minute:02d}"
    )


def _taille_lisible(octets: int) -> str:
    """Taille en Ko ou Mo, virgule décimale française."""
    if octets < 1_000_000:
        return f"{max(1, round(octets / 1000))}\u00a0Ko"
    return f"{octets / 1_000_000:.1f}".replace(".", ",") + "\u00a0Mo"


def texte_exports(nombre: int, octets: int) -> str:
    """État du dossier des exports de recherche (feuille Sauvegarde)."""
    if nombre == 0:
        return "Aucun export de recherche."
    fichiers = "1\u00a0fichier" if nombre == 1 else f"{nombre}\u00a0fichiers"
    return f"{fichiers}, {_taille_lisible(octets)}"


def texte_confirmation_exports(nombre: int) -> str:
    """Question posée avant de supprimer les exports de recherche."""
    cible = (
        "l'export de recherche"
        if nombre == 1
        else f"les {nombre}\u00a0exports de recherche"
    )
    return (
        f"Supprimer définitivement {cible}\u00a0? "
        "Les demandes et le suivi ne sont pas touchés."
    )
