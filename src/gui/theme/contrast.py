"""Relative luminance and measured contrast for the raised palettes."""
from __future__ import annotations

from .theme import CONTROL_GLYPH, THEME, Theme


def luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(w * v for w, v in zip((0.2126, 0.7152, 0.0722), linear))


def contrast_ratio(first: str, second: str) -> float:
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def text_pairs(theme: Theme = THEME) -> tuple[tuple[str, str], ...]:
    p = theme
    surfaces = (p.bg, p.surface, p.surface_raised, p.card_hidden)
    pairs = [(color, surface) for color in (p.text, p.text_muted, p.text_faint) for surface in surfaces]
    pairs.extend((
        (p.on_accent, p.accent),
        (p.on_accent, p.primary_hover),
        (p.on_accent, p.primary_pressed),
        (p.secondary_button_text, p.button),
        (p.secondary_button_text, p.secondary_hover),
        (p.secondary_button_text, p.secondary_pressed),
        (p.text_faint, p.hidden_pressed),
        (p.text_faint, p.disabled),
        (p.innocent_badge_text, p.innocent),
        (p.criminal_badge_text, p.criminal),
    ))
    pairs.extend((color, surface) for color in p.compare_colors for surface in (p.surface, p.surface_raised))
    pairs.extend((p.text, avatar) for avatar in p.avatars)
    for outcome in ("ACCEPTED", "NOT_PROVABLE", "CONTRADICTED", "SOLVED", "INCONSISTENT", "INFO"):
        surface, text = p.banner(outcome)
        pairs.append((text, surface))
    return tuple(pairs)


def indicator_pairs(theme: Theme = THEME) -> tuple[tuple[str, str], ...]:
    p = theme
    surfaces = (p.bg, p.surface, p.surface_raised)
    board_fills = (p.card_hidden, p.innocent, p.criminal)
    pairs = [(p.border, fill) for fill in (*surfaces, p.card_hidden, p.button, p.secondary_hover, p.disabled)]
    pairs.extend(
        (stroke, fill)
        for stroke in (p.focus, p.hint, *p.compare_colors)
        for fill in (*board_fills, *surfaces)
    )
    pairs.extend((
        (p.hidden_border, p.card_hidden),
        (p.hidden_border, p.hidden_pressed),
        (p.hidden_border, p.bg),
        (p.innocent_border, p.innocent),
        (p.innocent_border, p.bg),
        (p.criminal_border, p.criminal),
        (p.criminal_border, p.bg),
        (p.warning_border, p.not_provable),
        (p.progress_fill, p.progress_track),
        (CONTROL_GLYPH, p.surface_raised),
    ))
    pairs.extend((p.accent_border, surface) for surface in surfaces)
    if not p.is_dark:
        pairs.extend(((p.accent_border, p.accent), (p.accent_border, p.primary_hover)))
    return tuple(pairs)
