"""Semantic lux3k theme system: Light (soft grey/white) and Dark themes."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Theme:
    name: str
    is_dark: bool
    window: str
    background: str
    panel: str
    raised: str
    border: str
    divider: str
    scrim: str
    text: str
    secondary: str
    muted: str
    hidden: str
    hidden_border: str
    question: str
    criminal: str
    criminal_border: str
    criminal_badge: str
    criminal_badge_text: str
    innocent: str
    innocent_border: str
    innocent_badge: str
    innocent_badge_text: str
    highlight: str
    compare_colors: tuple[str, str]
    glow: str
    owner: str
    hint: str
    focus: str
    accepted: str
    not_provable: str
    contradicted: str
    solved: str
    inconsistent: str
    info: str
    primary: str
    primary_hover: str
    primary_text: str
    primary_hover_text: str
    secondary_button: str
    secondary_hover: str
    secondary_button_text: str
    auto: str
    auto_hover: str
    auto_text: str
    disabled: str
    progress_track: str
    progress_fill: str
    menu_title: str
    menu_gradient: str
    avatars: tuple[str, ...]

    def card(self, status: str) -> tuple[str, str, str, str]:
        if status == "criminal":
            return self.criminal, self.criminal_border, self.criminal_badge, self.criminal_badge_text
        if status == "innocent":
            return self.innocent, self.innocent_border, self.innocent_badge, self.innocent_badge_text
        return self.hidden, self.hidden_border, self.hidden_border, self.question

    def banner(self, outcome: str) -> tuple[str, str]:
        surface = {
            "ACCEPTED": self.accepted,
            "NOT_PROVABLE": self.not_provable,
            "CONTRADICTED": self.contradicted,
            "SOLVED": self.solved,
            "INCONSISTENT": self.inconsistent,
        }.get(outcome, self.info)

        if not self.is_dark:
            fg = "#ffffff" if outcome in ("CONTRADICTED", "INCONSISTENT") else self.text
        else:
            fg = "#060329" if outcome in ("ACCEPTED", "NOT_PROVABLE", "SOLVED") else self.text
        return surface, fg

    def secondary_for(self, status: str) -> str:
        return self.text if status == "innocent" else self.secondary

    def placeholder(self, name: str) -> str:
        return self.avatars[sum((i + 1) * ord(c) for i, c in enumerate(name)) % len(self.avatars)]


LIGHT_THEME = Theme(
    name="Light",
    is_dark=False,
    window="#e7e9ee",
    background="#e7e9ee",
    panel="#f3f4f7",
    raised="#f8f9fb",
    border="#c8ccd4",
    divider="#d9dce2",
    scrim="#060329",
    text="#060329",
    secondary="#6e5657",
    muted="#a7acba",
    hidden="#dde0e6",
    hidden_border="#a7acba",
    question="#6e5657",
    criminal="#fdceab",
    criminal_border="#ce3b26",
    criminal_badge="#ce3b26",
    criminal_badge_text="#ffffff",
    innocent="#accdec",
    innocent_border="#1c5c83",
    innocent_badge="#1c5c83",
    innocent_badge_text="#ffffff",
    highlight="#f7872a",
    compare_colors=("#165ea6", "#8b3196"),
    glow="#f9b857",
    owner="#7b3781",
    hint="#2ba8b5",
    focus="#7b3781",
    accepted="#8cce6c",
    not_provable="#f9b857",
    contradicted="#ce3b26",
    solved="#5cac48",
    inconsistent="#962c52",
    info="#accdec",
    primary="#1c5c83",
    primary_hover="#2ba8b5",
    primary_text="#ffffff",
    primary_hover_text="#060329",
    secondary_button="#e1e4ea",
    secondary_hover="#d2d6de",
    secondary_button_text="#060329",
    auto="#7b3781",
    auto_hover="#b64d75",
    auto_text="#ffffff",
    disabled="#c8ccd4",
    progress_track="#d9dce2",
    progress_fill="#5cac48",
    menu_title="#6d2a41",
    menu_gradient="#accdec",
    avatars=("#f4b27a", "#ffa686", "#accdec", "#8cce6c", "#ee8095", "#fcd56b", "#46dccd", "#c1ec48"),
)


DARK_THEME = Theme(
    name="Dark",
    is_dark=True,
    window="#060329",
    background="#060329",
    panel="#1c2833",
    raised="#24313d",
    border="#3a4856",
    divider="#2c3a47",
    scrim="#000000",
    text="#f9f5d2",
    secondary="#a7acba",
    muted="#6e5657",
    hidden="#13202b",
    hidden_border="#6e5657",
    question="#a7acba",
    criminal="#521e23",
    criminal_border="#e53366",
    criminal_badge="#832121",
    criminal_badge_text="#f9f5d2",
    innocent="#1c5c83",
    innocent_border="#46dccd",
    innocent_badge="#2ba8b5",
    innocent_badge_text="#060329",
    highlight="#fcd56b",
    compare_colors=("#83c5ff", "#ed91f8"),
    glow="#f0c209",
    owner="#ee8095",
    hint="#46dccd",
    focus="#ffa686",
    accepted="#5cac48",
    not_provable="#f7872a",
    contradicted="#962c52",
    solved="#8cce6c",
    inconsistent="#832121",
    info="#1c5c83",
    primary="#2ba8b5",
    primary_hover="#46dccd",
    primary_text="#060329",
    primary_hover_text="#060329",
    secondary_button="#24313d",
    secondary_hover="#3a4856",
    secondary_button_text="#f9f5d2",
    auto="#7b3781",
    auto_hover="#962c52",  # Adjusted from #b64d75 for WCAG AA >= 4.5:1
    auto_text="#f9f5d2",
    disabled="#3a4856",
    progress_track="#24313d",
    progress_fill="#8cce6c",
    menu_title="#f9f5d2",
    menu_gradient="#1c2833",
    avatars=("#f4b27a", "#ffa686", "#accdec", "#8cce6c", "#ee8095", "#fcd56b", "#46dccd", "#c1ec48"),
)


class _ThemeProxy:
    """Dynamic proxy so existing `THEME.attr` references automatically follow active theme."""

    def __init__(self, current: Theme) -> None:
        object.__setattr__(self, "_current", current)

    def set_theme(self, theme: Theme) -> None:
        object.__setattr__(self, "_current", theme)

    @property
    def current(self) -> Theme:
        return self._current

    def __getattr__(self, name: str) -> Any:
        return getattr(self._current, name)

    def __repr__(self) -> str:
        return f"ThemeProxy({self._current.name})"


THEME = _ThemeProxy(LIGHT_THEME)


def set_active_theme(theme_or_name: Theme | str) -> Theme:
    """Set the globally active theme and return it."""
    if isinstance(theme_or_name, Theme):
        theme = theme_or_name
    elif str(theme_or_name).lower() == "dark":
        theme = DARK_THEME
    else:
        theme = LIGHT_THEME
    THEME.set_theme(theme)
    return theme
