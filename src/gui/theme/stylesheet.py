"""Qt typography and native controls shared by both tactile palettes."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from .theme import (
    BODY_TEXT, FONT_SCALES, HERO_TEXT, MENU_PAGE_TITLE_TEXT,
    META_TEXT, MIN_TEXT, SECTION_TEXT, SPACING, THEME, TITLE_TEXT, Theme, font_family,
)


def build_palette(theme: Theme) -> QPalette:
    palette = QApplication.palette()
    roles = {
        QPalette.ColorRole.Window: theme.bg,
        QPalette.ColorRole.WindowText: theme.text,
        QPalette.ColorRole.Base: theme.surface,
        QPalette.ColorRole.AlternateBase: theme.surface_raised,
        QPalette.ColorRole.Text: theme.text,
        QPalette.ColorRole.Button: theme.surface,
        QPalette.ColorRole.ButtonText: theme.text,
        QPalette.ColorRole.Highlight: theme.accent,
        QPalette.ColorRole.HighlightedText: theme.on_accent,
        QPalette.ColorRole.PlaceholderText: theme.text_faint,
        QPalette.ColorRole.Link: theme.text,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    return palette


def build_stylesheet(theme: Theme = THEME, font_scale: str = "normal") -> str:
    p = theme
    scale = FONT_SCALES.get(font_scale, 1.0)
    body, meta, section, title, hero = (
        max(MIN_TEXT, round(size * scale))
        for size in (BODY_TEXT, META_TEXT, SECTION_TEXT, TITLE_TEXT, HERO_TEXT)
    )
    sans, serif, mono = (font_family(role) for role in ("sans", "serif", "mono"))
    xs, sm, md, lg, _, _ = SPACING
    icons = Path(__file__).resolve().parent.as_posix()
    return f"""
    QWidget {{ color: {p.text}; font-family: "{sans}"; font-size: {body}px; }}
    QMainWindow, QWidget#central, QStackedWidget {{ background: {p.bg}; }}
    QWidget#gamePage, QWidget#homePage {{ background: {p.bg}; }}
    QFrame#toolbar, QFrame#boardPanel {{
        background: {p.surface}; border: 1px solid {p.border}; border-radius: {p.geometry.panel_radius}px;
    }}
    QFrame#editorialRule {{ background: {p.border}; border: none; }}
    QFrame#panelDivider {{ background: {p.border_subtle}; border: none; }}
    QFrame#emptyStateCard {{
        background: {p.surface_raised}; border: 1px dashed {p.border_subtle}; border-radius: {p.geometry.input_radius}px;
    }}
    QFrame#segmentedControl {{
        background: {p.surface_raised}; border: 1px solid {p.border}; border-radius: {p.geometry.choice_radius}px;
    }}
    QLabel#panelHeaderTitle {{ color: {p.text_faint}; font-family: "{mono}"; font-size: {MIN_TEXT}px; font-weight: 700; }}
    QLabel#statChip {{
        background: {p.surface_raised}; color: {p.text_muted}; border: 1px solid {p.border};
        border-radius: {p.geometry.input_radius}px; padding: 2px {sm}px; font-family: "{mono}"; font-size: {MIN_TEXT}px;
    }}
    QFrame#popover {{
        background: {p.surface_raised}; border: 1px solid {p.border}; border-radius: {p.geometry.panel_radius}px;
    }}
    QLabel {{ background: transparent; border: none; }}
    QLabel#pageTitle, QLabel#menuPageTitle, QLabel#heroTitle, QLabel#gameTitle, QLabel#sectionTitle, QLabel#dialogTitle {{
        font-family: "{serif}"; font-weight: 600; color: {p.text};
    }}
    QLabel#pageTitle {{ font-size: {title}px; }}
    QLabel#menuPageTitle {{ font-size: {round(MENU_PAGE_TITLE_TEXT * scale)}px; }}
    QLabel#heroTitle {{ font-size: {hero}px; }}
    QLabel#gameTitle {{ font-size: {section + 3}px; }}
    QLabel#sectionTitle {{ font-size: {section}px; }}
    QLabel#traceTitle {{ font-family: "{serif}"; font-size: {max(MIN_TEXT, round((SECTION_TEXT - 3) * scale))}px; font-weight: 600; }}
    QLabel#dialogTitle {{ font-size: {section + 6}px; }}
    QLabel#muted {{ color: {p.text_muted}; font-size: {meta}px; }}
    QLabel#eyebrow, QLabel#metaLabel, QLabel#gameTimer {{
        color: {p.text_faint}; font-family: "{mono}"; font-size: {meta}px;
    }}
    QLabel#gameTimer {{ color: {p.text}; font-size: {body}px; font-weight: 700; }}
    QPushButton {{
        background: {p.accent}; color: {p.on_accent}; border: {p.geometry.border_width}px solid {p.accent_border};
        border-radius: {p.geometry.button_radius}px; padding: {xs}px {md}px; font-weight: 600;
    }}
    QPushButton:hover {{ background: {p.primary_hover}; }}
    QPushButton:pressed {{ background: {p.primary_pressed}; border-color: {p.on_accent}; }}
    QPushButton:focus {{ outline: none; border-color: {p.focus}; }}
    QPushButton[role="auto"]:checked {{ background: {p.accent}; color: {p.on_accent}; border-color: {p.accent_border}; }}
    QPushButton[role="secondary"], QPushButton[role="auto"]:!checked {{
        background: {p.secondary_button}; color: {p.text}; border: 1px solid {p.border};
    }}
    QPushButton[role="secondary"]:hover, QPushButton[role="auto"]:!checked:hover {{ background: {p.secondary_hover}; border-color: {p.text_faint}; }}
    QPushButton[role="secondary"]:pressed {{ background: {p.secondary_pressed}; border-color: {p.border}; }}
    QPushButton[role="secondary"]:focus {{ border: 1px solid {p.focus}; }}
    QPushButton[role="criminal"] {{
        background: {p.criminal}; border: 1px solid {p.criminal_border}; color: {p.criminal_badge_text};
    }}
    QPushButton[role="innocent"] {{
        background: {p.innocent}; border: 1px solid {p.innocent_border}; color: {p.innocent_badge_text};
    }}
    QPushButton[role="criminal"]:hover, QPushButton[role="innocent"]:hover {{
        border-color: {p.focus};
    }}
    QPushButton[role="criminal"]:focus, QPushButton[role="innocent"]:focus {{
        border-color: {p.focus};
    }}
    QPushButton[compact="true"] {{
        padding: {xs}px {sm}px; font-size: {meta}px; border-radius: {p.geometry.input_radius}px;
    }}
    QPushButton:disabled {{
        background: {p.disabled}; border-color: {p.border}; color: {p.text_faint};
    }}
    QPushButton[raisedButton="true"], QPushButton[raisedButton="true"]:hover,
    QPushButton[raisedButton="true"]:pressed, QPushButton[raisedButton="true"]:focus,
    QPushButton[raisedButton="true"]:disabled, QPushButton[raisedButton="true"][role="auto"]:checked,
    QPushButton[raisedButton="true"][role="auto"]:!checked:hover {{
        background: transparent; border-color: transparent;
    }}
    QPushButton[raisedButton="true"]:disabled, QPushButton[raisedButton="true"][role="auto"]:disabled {{
        color: {p.text_faint};
    }}
    QLineEdit, QSpinBox, QComboBox {{
        background: {p.surface_raised}; color: {p.text}; border: 1px solid {p.border};
        border-radius: {p.geometry.input_radius}px; padding: {xs}px {sm}px; min-height: 20px;
        selection-background-color: {p.accent}; selection-color: {p.on_accent};
    }}
    QSpinBox, QComboBox {{ padding-left: 26px; padding-right: 26px; }}
    QComboBox {{ border-radius: {p.geometry.choice_radius}px; }}
    QSpinBox::up-button, QSpinBox::down-button, QComboBox::drop-down {{
        subcontrol-origin: border; width: 24px; border: none; background: transparent;
    }}
    QSpinBox::up-button {{ subcontrol-position: top right; }}
    QSpinBox::down-button {{ subcontrol-position: bottom right; }}
    QComboBox::drop-down {{ subcontrol-position: center right; }}
    QSpinBox::up-arrow {{ image: url("{icons}/chevron-up.svg"); width: 12px; height: 8px; }}
    QSpinBox::down-arrow, QComboBox::down-arrow {{
        image: url("{icons}/chevron-down.svg"); width: 12px; height: 8px;
    }}
    QLineEdit, QSpinBox, QComboBox {{ outline: none; }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{
        border: 2px solid {p.focus}; padding: {xs - 1}px {sm - 1}px;
    }}
    QSpinBox:focus, QComboBox:focus {{ padding-left: 25px; padding-right: 25px; }}
    QComboBox QAbstractItemView, QMenu {{
        background: {p.surface_raised}; color: {p.text}; border: 1px solid {p.border};
        selection-background-color: {p.accent}; selection-color: {p.on_accent};
    }}
    QMenu::item {{ padding: {sm}px {lg}px; }}
    QMenu::item:selected, QMenuBar::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
    QMenuBar, QStatusBar {{ background: {p.surface}; color: {p.text}; }}
    QProgressBar {{
        background: {p.progress_track}; border: 1px solid {p.border}; border-radius: 1px;
        min-height: 6px; max-height: 6px;
    }}
    QProgressBar::chunk {{ background: {p.progress_fill}; border-radius: 1px; }}
    QSlider {{ outline: none; border: 1px solid transparent; border-radius: {p.geometry.choice_radius}px; }}
    QSlider:focus {{ border-color: {p.focus}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {p.border}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        width: 14px; margin: -5px 0; background: {p.accent}; border: 1px solid {p.accent_border}; border-radius: {p.geometry.progress_radius}px;
    }}
    QListWidget {{
        background: {p.surface}; color: {p.text}; border: none; outline: none;
    }}
    QListWidget::item {{ padding: 0; border-bottom: 1px solid {p.border_subtle}; }}
    QListWidget::item:hover {{ background: {p.surface_raised}; }}
    QListWidget::item:selected {{
        background: {p.surface_raised}; color: {p.text}; border-bottom: 2px solid {p.focus};
    }}
    QPlainTextEdit, QTextBrowser {{
        background: {p.surface}; color: {p.text}; border: 1px solid {p.border};
        border-radius: {p.geometry.input_radius}px; padding: {sm}px;
    }}
    QTextBrowser#readingPane {{ background: transparent; border: none; padding: 0; }}
    QPlainTextEdit#traceText {{
        font-family: "{mono}"; font-size: {meta}px; color: {p.text_muted};
        border: none; border-top: 1px solid {p.border_subtle}; border-radius: 0;
    }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: {p.bg}; width: 8px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 1px; min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QToolTip {{ background: {p.surface_raised}; color: {p.text}; border: 1px solid {p.border}; padding: {xs}px; }}
    QMessageBox, QDialog {{ background: {p.surface_raised}; color: {p.text}; }}
    QDialog#resultDialog, QDialog#confirmDialog, QDialog#pauseSettingsDialog {{ background: transparent; }}
    QFrame[raisedSurface="true"] {{
        background: transparent; border: none;
    }}
    QCheckBox {{ spacing: {sm}px; color: {p.text}; }}
    QCheckBox::indicator {{
        width: 14px; height: 14px; border: 1px solid {p.border}; border-radius: 1px;
        background: {p.surface_raised};
    }}
    QCheckBox::indicator:checked {{ background: {p.accent}; border: 3px double {p.on_accent}; }}
    QCheckBox::indicator:focus {{ border-color: {p.focus}; }}
    QSplitter::handle {{ background: {p.border_subtle}; }}
    """
