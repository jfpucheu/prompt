"""Thème sombre commun à la fenêtre de contrôle et à l'éditeur.

Appliqué par fenêtre (setStyleSheet) et non à toute l'application : le
prompteur garde son fond noir pur et ses propres styles.

Variantes de boutons : btn.setProperty("variant", "primary" | "danger").
Rôles de libellés   : lbl.setProperty("role", "heading" | "muted" | "section" | "url").
"""
import os
import sys


def _asset(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name).replace("\\", "/")


_CHEVRON_DOWN = _asset("chevron-down.svg")
_CHEVRON_UP = _asset("chevron-up.svg")

BG        = "#161618"
SURFACE   = "#1f1f23"
SURFACE_2 = "#29292e"
LINE      = "#34343a"
TEXT      = "#ececf0"
TEXT_2    = "#a6a6b0"
TEXT_3    = "#7c7c86"
ACCENT    = "#34d399"
ACCENT_BG = "#1d3b30"
ON_ACCENT = "#06291c"

STYLESHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QLabel, QCheckBox {{ background: transparent; }}
QLabel[role="heading"] {{ font-size: 18px; font-weight: 600; }}
QLabel[role="muted"]   {{ color: {TEXT_2}; font-size: 12px; }}
QLabel[role="section"] {{ color: {TEXT_3}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
QLabel[role="url"]     {{ color: {ACCENT}; font-family: Menlo, Consolas, monospace; font-size: 13px; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px 6px; }}

QFrame[frameShape="4"], QFrame[frameShape="5"] {{ color: {LINE}; background: {LINE}; border: none; max-height: 1px; }}

QPushButton {{
    background: {SURFACE_2}; border: 1px solid {LINE}; border-radius: 8px;
    padding: 6px 12px; min-height: 18px;
}}
QPushButton:hover    {{ background: #303036; }}
QPushButton:pressed  {{ background: #38383f; }}
QPushButton:disabled {{ color: #5c5c64; background: #1c1c20; border-color: #26262b; }}
QPushButton:checked  {{ background: {ACCENT_BG}; border-color: {ACCENT}; color: #ffffff; }}
QPushButton[shape="icon"] {{ padding: 0; min-height: 0; border-radius: 6px; font-size: 12px; }}
QPushButton[variant="primary"] {{
    background: {ACCENT}; color: {ON_ACCENT}; border: none; font-size: 14px; font-weight: 600;
}}
QPushButton[variant="primary"]:hover    {{ background: #4ade80; }}
QPushButton[variant="primary"]:disabled {{ background: #22332c; color: #5f7a6e; }}
QPushButton[variant="danger"] {{
    background: #3a1a1a; color: #fca5a5; border: 1px solid #5b2222; font-size: 14px; font-weight: 600;
}}
QPushButton[variant="danger"]:hover    {{ background: #4a1f1f; }}
QPushButton[variant="danger"]:disabled {{ background: #1c1c20; color: #5c5c64; border-color: #26262b; }}

QListWidget {{
    background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px;
    font-size: 14px; outline: none;
}}
QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {ACCENT_BG}; color: #ffffff; }}
QListWidget::item:hover:!selected {{ background: {SURFACE_2}; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {LINE}; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{
    background: transparent; color: {TEXT_2}; padding: 8px 18px;
    border: none; border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover:!selected {{ color: {TEXT}; }}

QComboBox, QSpinBox, QLineEdit {{
    background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px;
    padding: 3px 8px; min-height: 20px; selection-background-color: {ACCENT_BG};
}}
QComboBox:focus, QSpinBox:focus, QLineEdit:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox::down-arrow {{ image: url("{_CHEVRON_DOWN}"); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {LINE}; selection-background-color: {ACCENT_BG};
}}
QSpinBox {{ padding-right: 18px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border; border: none; background: transparent; width: 16px;
}}
QSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url("{_CHEVRON_UP}"); width: 9px; height: 9px; }}
QSpinBox::down-arrow {{ image: url("{_CHEVRON_DOWN}"); width: 9px; height: 9px; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4a4a52; background: {SURFACE};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {TEXT}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px;
}}

QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #3a3a40; border-radius: 4px; min-height: 24px; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: #3a3a40; border-radius: 4px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QSplitter::handle {{ background: {LINE}; }}
"""
