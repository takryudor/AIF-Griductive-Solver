import pytest

pytest.importorskip("PySide6")

from src.gui.theme.contrast import contrast_ratio
from src.gui.theme.theme import DARK_THEME, LIGHT_THEME


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda theme: theme.name)
def test_warning_banner_shares_hint_amber(theme):
    warning_fill, _ = theme.banner("NOT_PROVABLE")
    warning_border = theme.banner_border("NOT_PROVABLE")

    assert warning_border == theme.hint
    assert warning_border != theme.focus
    assert contrast_ratio(warning_border, warning_fill) >= 3.0


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda theme: theme.name)
def test_disabled_button_label_meets_text_contrast(theme):
    assert contrast_ratio(theme.text_faint, theme.disabled) >= 4.5
