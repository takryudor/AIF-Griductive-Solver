"""Verify text/background contrast pairs meet WCAG AA in both Light and Dark themes."""
import pytest
from src.gui.theme.contrast import contrast_ratio, text_pairs
from src.gui.theme.theme import DARK_THEME, LIGHT_THEME


@pytest.mark.parametrize("theme", [LIGHT_THEME, DARK_THEME], ids=["light", "dark"])
def test_all_body_text_pairs_meet_wcag_aa(theme):
    for ink, surface in text_pairs(theme):
        ratio = contrast_ratio(ink, surface)
        assert ratio >= 4.5, f"Contrast {ratio:.2f}:1 failed for {ink} on {surface} in {theme.name} theme"
