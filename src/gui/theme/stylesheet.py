"""Build all widget styling from the active semantic theme and platform UI fonts."""
from __future__ import annotations

from .theme import THEME, Theme


def build_stylesheet(theme: Theme = THEME, font_scale: str = "normal") -> str:
    p = theme
    scale = {"small": 0.9, "normal": 1.0, "large": 1.12}.get(font_scale, 1.0)
    font = round(13 * scale)

    home_gradient = (
        f"qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p.window},stop:1 rgba(172, 205, 236, 0.35))"
        if not p.is_dark
        else f"qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {p.window},stop:1 {p.panel})"
    )

    return f"""
    QWidget {{ color: {p.text}; font-size: {font}px; }}
    QMainWindow, QWidget#central, QStackedWidget {{ background: {p.window}; }}
    QWidget#gamePage {{ background: {p.window}; }}
    QWidget#homePage {{ background: {home_gradient}; }}
    QFrame#panel, QFrame#toolbar, QFrame#boardPanel, QFrame#cluePanel, QFrame#tracePanel {{
        background: {p.panel}; border: 1px solid {p.border}; border-radius: 12px;
    }}
    QFrame#popover, QFrame#pausePanel {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: 12px;
    }}
    QLabel {{ background: transparent; border: none; }}
    QLabel#pageTitle {{ font-size: {round(32 * scale)}px; font-weight: 800; color: {p.menu_title}; }}
    QLabel#heroTitle {{ font-size: {round(54 * scale)}px; font-weight: 800; color: {p.menu_title}; }}
    QLabel#sectionTitle {{ font-size: {round(16 * scale)}px; font-weight: 700; color: {p.text}; }}
    QLabel#muted {{ color: {p.secondary}; font-size: {round(11 * scale)}px; }}
    QLabel#eyebrow {{ color: {p.menu_title}; font-size: {round(11 * scale)}px; font-weight: 800; }}
    QPushButton {{
        background: {p.primary}; color: {p.primary_text}; border: 2px solid {p.primary};
        border-radius: 7px; padding: 7px 12px; font-weight: 600;
    }}
    QPushButton:hover {{
        background: {p.primary_hover}; color: {p.primary_hover_text}; border-color: {p.primary_hover};
    }}
    QPushButton:focus {{ border: 2px solid {p.focus}; }}
    QPushButton[role="secondary"] {{
        background: {p.secondary_button}; color: {p.secondary_button_text}; border-color: {p.secondary_button};
    }}
    QPushButton[role="secondary"]:hover {{
        background: {p.secondary_hover}; border-color: {p.secondary_hover};
    }}
    QPushButton[role="auto"] {{
        background: {p.auto}; color: {p.auto_text}; border-color: {p.auto};
    }}
    QPushButton[role="auto"]:hover {{
        background: {p.auto_hover}; border-color: {p.auto_hover}; color: {p.auto_text};
    }}
    QPushButton[role="criminal"], QPushButton[role="criminal"]:hover {{
        background: {p.criminal_badge}; border-color: {p.criminal_badge}; color: {p.criminal_badge_text};
    }}
    QPushButton[role="innocent"], QPushButton[role="innocent"]:hover {{
        background: {p.innocent_badge}; border-color: {p.innocent_badge}; color: {p.innocent_badge_text};
    }}
    QPushButton:disabled {{
        background: {p.disabled}; border-color: {p.disabled}; color: {p.muted};
    }}
    QLineEdit, QSpinBox, QComboBox {{
        background: {p.raised}; color: {p.text}; border: 1px solid {p.border}; border-radius: 6px; padding: 6px; min-height: 20px;
    }}
    QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {p.focus}; }}
    QComboBox QAbstractItemView, QMenu {{
        background: {p.raised}; color: {p.text}; border: 1px solid {p.border};
    }}
    QMenu::item {{ padding: 8px 22px; }}
    QMenu::item:selected {{ background: {p.innocent}; color: {p.text}; }}
    QMenuBar, QStatusBar {{ background: {p.panel}; color: {p.text}; }}
    QMenuBar::item:selected {{ background: {p.border}; }}
    QProgressBar {{
        background: {p.progress_track}; border: none; border-radius: 3px; min-height: 6px; max-height: 6px;
    }}
    QProgressBar::chunk {{ background: {p.progress_fill}; border-radius: 3px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {p.border}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 14px; margin: -5px 0; background: {p.primary}; border-radius: 6px; }}
    QListWidget {{ background: {p.panel}; color: {p.text}; border: none; outline: none; }}
    QListWidget::item {{ padding: 9px 7px; border-bottom: 1px solid {p.divider}; }}
    QListWidget::item:selected {{ background: {p.innocent}; color: {p.text}; border-left: 4px solid {p.highlight}; }}
    QListWidget::item:hover {{ background: {p.window}; }}
    QPlainTextEdit, QTextBrowser {{
        background: {p.panel}; color: {p.text}; border: 1px solid {p.border}; border-radius: 6px; padding: 8px;
    }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: {p.window}; width: 8px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QToolTip {{ background: {p.raised}; color: {p.text}; border: 1px solid {p.border}; padding: 6px; }}
    QMessageBox, QDialog {{ background: {p.raised}; color: {p.text}; }}
    QCheckBox {{ spacing: 9px; color: {p.text}; }}
    QSplitter::handle {{ background: {p.divider}; }}
    """
