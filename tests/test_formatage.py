"""Tests de la mise en forme des offres (src/formatage.py)."""

from src.formatage import cle_tri_date, reformater_date


def test_reformater_date_format_reel_du_site() -> None:
    assert reformater_date("26 août 2026") == "26/08/2026"


def test_reformater_date_jour_sur_un_chiffre() -> None:
    assert reformater_date("5 mars 2026") == "05/03/2026"


def test_reformater_date_premier_du_mois_avec_suffixe_er() -> None:
    assert reformater_date("1er janvier 2026") == "01/01/2026"


def test_reformater_date_format_non_reconnu_retourne_tel_quel() -> None:
    assert reformater_date("il y a 6 jours") == "il y a 6 jours"


def test_reformater_date_chaine_vide_retourne_tel_quel() -> None:
    assert reformater_date("") == ""


def test_cle_tri_date_convertit_jj_mm_aaaa_en_iso() -> None:
    assert cle_tri_date("05/03/2026") == "2026-03-05"


def test_cle_tri_date_format_non_reconnu_retourne_chaine_vide() -> None:
    assert cle_tri_date("—") == ""
    assert cle_tri_date("il y a 6 jours") == ""
