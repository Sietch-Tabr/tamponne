"""Modèle Qt des résultats de recherche (modèle/vue) : tri par colonne et
filtrage en direct sans reconstruire le tableau."""

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QSortFilterProxyModel,
    Qt,
)

from src.types import Offre

ROLE_OFFRE = Qt.ItemDataRole.UserRole
"""Offre brute (`Offre`) portée par chaque cellule de la ligne."""
ROLE_TRI = Qt.ItemDataRole.UserRole + 1
"""Clé de tri : date ISO pour « Publiée », texte en minuscules sinon."""

type _Index = QModelIndex | QPersistentModelIndex


class ModeleOffres(QAbstractTableModel):
    """Offres d'une recherche, une ligne par offre : contenu et nouveautés.
    Les colonnes et leurs valeurs sont celles de `ModeleRegistre`."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._offres: list[Offre] = []
        self._nouvelles: set[str] = set()

    def definir_offres(self, offres: list[Offre], nouvelles: set[str]) -> None:
        """Remplace entièrement le contenu du modèle.

        Args:
            offres: Offres à afficher, dans l'ordre d'origine.
            nouvelles: Références des offres nouvelles.
        """
        self.beginResetModel()
        self._offres = list(offres)
        self._nouvelles = set(nouvelles)
        self.endResetModel()

    def offre(self, ligne: int) -> Offre:
        """Offre de la ligne `ligne` (index du modèle source, pas du proxy)."""
        return self._offres[ligne]

    def est_nouvelle(self, ligne: int) -> bool:
        """Vrai si l'offre de la ligne `ligne` est marquée nouvelle."""
        return self._offres[ligne].get("reference") in self._nouvelles

    def rowCount(self, parent: _Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._offres)


class ProxyOffres(QSortFilterProxyModel):
    """Tri (`ROLE_TRI`) et filtrage des offres : texte libre insensible à
    la casse sur toutes les colonnes, et option « nouvelles seulement »."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._nouvelles_seulement = False
        self.setSortRole(ROLE_TRI)
        self.setFilterKeyColumn(-1)
        self.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def nouvelles_seulement_actif(self) -> bool:
        """Vrai si seules les offres nouvelles sont affichées."""
        return self._nouvelles_seulement

    def definir_nouvelles_seulement(self, actif: bool) -> None:
        """Restreint (ou non) l'affichage aux seules offres nouvelles."""
        self.beginFilterChange()
        self._nouvelles_seulement = actif
        self.endFilterChange(QSortFilterProxyModel.Direction.Rows)

    def filterAcceptsRow(self, source_row: int, source_parent: _Index) -> bool:
        modele = self.sourceModel()
        if (
            self._nouvelles_seulement
            and isinstance(modele, ModeleOffres)
            and not modele.est_nouvelle(source_row)
        ):
            return False
        return super().filterAcceptsRow(source_row, source_parent)

    def offres_visibles(self) -> list[Offre]:
        """Offres affichées, dans l'ordre courant (tri et filtres compris)."""
        return [
            self.index(ligne, 0).data(ROLE_OFFRE) for ligne in range(self.rowCount())
        ]
