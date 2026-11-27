"""Shared warm editorial palette, typography, geometry and motion."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

from PySide6.QtCore import QEasingCurve, Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics
from ..core.strings import UI

SPACING = (4, 8, 12, 16, 24, 32)
MIN_TEXT, META_TEXT, BODY_TEXT, SECTION_TEXT, TITLE_TEXT, HERO_TEXT = 11, 12, 14, 18, 32, 56
MENU_TITLE_RANGE, MENU_PAGE_TITLE_TEXT, MENU_ITEM_TEXT = (48, 140), 44, 16
PRESS_MS, FAST_MS, NORMAL_MS, FLIP_MS = 80, 120, 220, 420
CRT_OFF_MS, CRT_HOLD_MS, CRT_FADE_MS = 200, 300, 350
CRT_FLASH_MS = 46
CRT_TRANSITION_MS = CRT_OFF_MS + CRT_HOLD_MS + CRT_FADE_MS
MOTION_REFERENCE_MS = 250
ENTER_EASING = QEasingCurve.Type.OutCubic
FLIP_EASING = QEasingCurve.Type.InOutCubic
FONT_SCALES = {"small": 0.9, "normal": 1.0, "large": 1.12}
FONT_STACKS = {
    "serif": ("Georgia", "Noto Serif", "DejaVu Serif"),
    "sans": ("Inter", "Segoe UI", "Noto Sans", "Helvetica Neue", "DejaVu Sans"),
    "mono": ("JetBrains Mono", "Consolas", "Menlo", "DejaVu Sans Mono"),
}
LETTER_SPACING = 1.3
# Stroke shared by the two palette-independent SVG input chevrons.
CONTROL_GLYPH = "#807468"
RETRO_FRINGE = ("#B94A66", "#56A6A8")
CRT_BLACK, CRT_LINE, CRT_FLARE = "#0A0808", "#FFF9F3", "#DDB28F"


def font_family(role: str) -> str:
    return _family(role, UI.locale)


@cache
def _family(role: str, locale: str) -> str:
    available = {name.casefold(): name for name in QFontDatabase.families()}
    if locale == "vi":
        candidates = {
            "sans": ("Liberation Sans", "Arial", "Noto Sans", "Segoe UI"),
            "serif": ("Liberation Serif", "Times New Roman", "Noto Serif"),
            "mono": ("Noto Sans Mono", "Consolas", "Liberation Mono"),
        }[role]
        for family in (*candidates, *QFontDatabase.families(QFontDatabase.WritingSystem.Vietnamese)):
            if family.casefold() in available and all(QFontMetrics(QFont(family)).inFont(c) for c in "ĂĐĨŨƠƯạằễệỡựỵ"):
                return available[family.casefold()]
    for family in FONT_STACKS[role]:
        if family.casefold() in available:
            return available[family.casefold()]
    fallback = QFontDatabase.SystemFont.FixedFont if role == "mono" else QFontDatabase.SystemFont.GeneralFont
    return QFontDatabase.systemFont(fallback).family()


def ui_font(role: str = "sans", size: int = BODY_TEXT, bold: bool = False) -> QFont:
    return QFont(_cached_font(font_family(role), role, max(MIN_TEXT, round(size)), bold))


@cache
def _cached_font(family: str, role: str, size: int, bold: bool) -> QFont:
    font = QFont(family)
    font.setPixelSize(size)
    font.setBold(bold)
    if role == "mono":
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, LETTER_SPACING)
    return font


def motion_duration(settings: Any, base_ms: int) -> int:
    if settings is None:
        return base_ms
    speed = int(settings.get("animation_ms", MOTION_REFERENCE_MS))
    if speed <= 0 or settings.get("reduced_motion", False):
        return 0
    return max(1, round(base_ms * speed / MOTION_REFERENCE_MS))


@dataclass(frozen=True)
class SurfaceGeometry:
    card_depth: int
    button_depth: int
    panel_depth: int
    dialog_depth: int
    card_radius: int
    panel_radius: int
    input_radius: int
    button_radius: int
    choice_radius: int
    pill_radius: int
    progress_radius: float
    border_width: int = 1
    border_style: Qt.PenStyle = Qt.PenStyle.SolidLine


NOIR = SurfaceGeometry(
    card_depth=0, button_depth=0, panel_depth=0, dialog_depth=0,
    card_radius=6, panel_radius=8, input_radius=4,
    button_radius=4, choice_radius=4, pill_radius=4, progress_radius=1,
)
CUTE = SurfaceGeometry(
    card_depth=4, button_depth=4, panel_depth=6, dialog_depth=8,
    card_radius=6, panel_radius=8, input_radius=5,
    button_radius=8, choice_radius=10, pill_radius=999, progress_radius=1.25,
)


@dataclass(frozen=True)
class Theme:
    name: str
    is_dark: bool
    surface_style: Literal["noir", "cute"]
    geometry: SurfaceGeometry
    window: str
    background: str
    panel: str
    raised: str
    panel_edge: str
    border: str
    divider: str
    scrim: str
    text: str
    secondary: str
    muted: str
    hidden: str
    card_hidden_edge: str
    hidden_border: str
    hidden_pressed: str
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
    accent_border: str
    accent_edge: str
    primary_hover: str
    primary_text: str
    primary_hover_text: str
    primary_pressed: str
    secondary_button: str
    button_edge: str
    secondary_hover: str
    secondary_pressed: str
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

    @property
    def bg(self) -> str:
        return self.background

    @property
    def surface(self) -> str:
        return self.panel

    @property
    def surface_raised(self) -> str:
        return self.raised

    @property
    def card_hidden(self) -> str:
        return self.hidden

    @property
    def border_subtle(self) -> str:
        return self.divider

    @property
    def text_muted(self) -> str:
        return self.secondary

    @property
    def text_faint(self) -> str:
        return self.muted

    @property
    def accent(self) -> str:
        return self.primary

    @property
    def on_accent(self) -> str:
        return self.primary_text

    @property
    def button(self) -> str:
        return self.secondary_button

    @property
    def warning_border(self) -> str:
        return self.hint

    def banner(self, outcome: str) -> tuple[str, str]:
        if outcome in ("ACCEPTED", "SOLVED"):
            return self.innocent, self.innocent_badge_text
        if outcome in ("CONTRADICTED", "INCONSISTENT"):
            return self.criminal, self.criminal_badge_text
        if outcome == "NOT_PROVABLE":
            return self.not_provable, self.text
        return self.info, self.text

    def banner_border(self, outcome: str) -> str:
        if outcome in ("ACCEPTED", "SOLVED"):
            return self.innocent_border
        if outcome in ("CONTRADICTED", "INCONSISTENT"):
            return self.criminal_border
        return self.warning_border if outcome == "NOT_PROVABLE" else self.border

    def secondary_for(self, status: str) -> str:
        if status == "criminal":
            return self.criminal_badge_text
        if status == "innocent":
            return self.innocent_badge_text
        return self.text_faint

    def placeholder(self, name: str) -> str:
        return self.avatars[sum((i + 1) * ord(c) for i, c in enumerate(name)) % len(self.avatars)]


def _editorial_theme(
    *, name: str, dark: bool, bg: str, panel: str, raised: str, hidden: str,
    border: str, divider: str, text: str, secondary: str, faint: str,
    accent: str, on_accent: str, accent_hover: str, focus: str,
    accent_border: str, accent_edge: str, button: str, button_hover: str,
    button_edge: str, card_hidden_edge: str, panel_edge: str, disabled: str,
    innocent: tuple[str, str, str], criminal: tuple[str, str, str],
    hidden_stroke: str, hidden_pressed: str, accent_pressed: str, button_pressed: str,
    warning: str, hint: str, comparison: tuple[str, str], avatars: tuple[str, ...],
) -> Theme:
    green_fill, green_stroke, green_text = innocent
    red_fill, red_stroke, red_text = criminal
    return Theme(
        name=name, is_dark=dark, surface_style="noir" if dark else "cute", geometry=NOIR if dark else CUTE,
        window=bg, background=bg, panel=panel, raised=raised,
        panel_edge=panel_edge, border=border, divider=divider, scrim="#1E1A18",
        text=text, secondary=secondary, muted=faint, hidden=hidden,
        card_hidden_edge=card_hidden_edge, hidden_border=hidden_stroke, hidden_pressed=hidden_pressed, question=faint,
        criminal=red_fill, criminal_border=red_stroke, criminal_badge=red_fill,
        criminal_badge_text=red_text, innocent=green_fill, innocent_border=green_stroke,
        innocent_badge=green_fill, innocent_badge_text=green_text, highlight=comparison[0],
        compare_colors=comparison, glow=hint, owner=comparison[0],
        hint=hint, focus=focus, accepted=green_fill, not_provable=warning,
        contradicted=red_fill, solved=green_fill, inconsistent=red_fill, info=raised,
        primary=accent, accent_border=accent_border, accent_edge=accent_edge,
        primary_hover=accent_hover, primary_text=on_accent, primary_hover_text=on_accent, primary_pressed=accent_pressed,
        secondary_button=button, button_edge=button_edge, secondary_hover=button_hover, secondary_pressed=button_pressed,
        secondary_button_text=text, auto=accent, auto_hover=accent_hover, auto_text=on_accent,
        disabled=disabled, progress_track=raised, progress_fill=focus,
        menu_title=text, menu_gradient=bg, avatars=avatars,
    )


DARK_THEME = _editorial_theme(
    name="Dark", dark=True, bg="#1E1A18", panel="#272220", raised="#2F2926",
    hidden="#302A27", border="#A19488", divider="#4B423D", text="#F1EAE2",
    secondary="#B3A99F", faint="#ACA39A", accent="#F4938B", on_accent="#2A1512",
    accent_hover="#FFAAA2", focus="#F4938B", accent_border="#9F645C", accent_edge="#B85A54",
    button="#3A3330", button_hover="#4A403B", button_edge="#100C0A",
    card_hidden_edge="#100C0A", panel_edge="#100C0A", disabled="#3F3733",
    innocent=("#1F3B2E", "#5CBF8E", "#D4EEE0"),
    criminal=("#3E1721", "#CB466E", "#F8D5DC"),
    hidden_stroke="#C6B6A4", hidden_pressed="#241E1B", accent_pressed="#DD796F", button_pressed="#292320",
    warning="#3D311A", hint="#E3B04B", comparison=("#6DB4E0", "#B79CF0"),
    avatars=("#614132", "#57473B", "#4D4B39", "#3C5144", "#59423C"),
)

LIGHT_THEME = _editorial_theme(
    name="Light", dark=False, bg="#F5F0E8", panel="#FBF8F3", raised="#FFFFFF",
    hidden="#FFFDF9", border="#8B7D70", divider="#D6CBBD", text="#2B2521",
    secondary="#5F564E", faint="#6A6057", accent="#EE857B", on_accent="#2B1512",
    accent_hover="#F59B91", focus="#B94B47", accent_border="#8D3229", accent_edge="#C25A52",
    button="#FFFDF9", button_hover="#F3E9DF", button_edge="#CDBFAD",
    card_hidden_edge="#D4C7B5", panel_edge="#CDBFAD", disabled="#EAE1D6",
    innocent=("#DDEFE4", "#3A8C63", "#1B4632"),
    criminal=("#F8DDE1", "#B83250", "#6B1427"),
    hidden_stroke="#8B7D70", hidden_pressed="#F3E9DF", accent_pressed="#EE857B", button_pressed="#FFFDF9",
    warning="#F7E8C8", hint="#AA7116", comparison=("#2C70A0", "#7550C4"),
    avatars=("#E7D0BD", "#EDE0CB", "#E4DDBF", "#DFE6D3", "#EAD4CB"),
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
