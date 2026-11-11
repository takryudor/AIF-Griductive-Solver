"""WCAG contrast for actual foreground/background combinations in both themes."""
from __future__ import annotations

from .theme import DARK_THEME, LIGHT_THEME, THEME, Theme


def luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(w * v for w, v in zip((0.2126, 0.7152, 0.0722), linear))


def contrast_ratio(first: str, second: str) -> float:
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def text_pairs(theme: Theme = THEME) -> tuple[tuple[str, str], ...]:
    p = theme
    pairs = [
        (p.text, p.window),
        (p.text, p.panel),
        (p.text, p.raised),
        (p.secondary, p.panel),
        (p.secondary, p.raised),
        (p.primary_text, p.primary),
        (p.primary_hover_text, p.primary_hover),
        (p.secondary_button_text, p.secondary_button),
        (p.auto_text, p.auto),
        (p.auto_text, p.auto_hover),
        (p.criminal_badge_text, p.criminal_badge),
        (p.innocent_badge_text, p.innocent_badge),
        (p.secondary_for("criminal"), p.criminal),
        (p.secondary_for("innocent"), p.innocent),
    ]

    for outcome in ("ACCEPTED", "NOT_PROVABLE", "CONTRADICTED", "SOLVED", "INCONSISTENT", "INFO"):
        surface, text_col = p.banner(outcome)
        pairs.append((text_col, surface))

    return tuple(pairs)
