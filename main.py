# main.py
import os
import re
import json
import html
import hashlib
import sys
import threading
import webbrowser
import time
import math
import random
import bisect
import wave
import shutil
import tempfile
import subprocess
import urllib.request
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import (
    Qt, QTimer, QRect, QRectF, QPoint, QPointF, QSize, QUrl, QThread, QEvent, Signal, QObject,
    QPropertyAnimation, QVariantAnimation, QEasingCurve,
    QEventLoop, QByteArray, QFile,
)
from PySide6.QtGui import (
    QColor, QPalette, QPainter, QPen, QPainterPath,
    QPixmap, QIcon, QImage, QTextFormat, QTextCharFormat, QTextBlockFormat,
    QFont, QFontMetrics, QFontMetricsF, QTextCursor, QAction, QFontDatabase, QKeySequence, QShortcut, QCursor,
    QDesktopServices
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPlainTextEdit, QTextEdit, QLabel, QPushButton, QAbstractButton, QToolButton, QLineEdit,
    QListWidget, QListWidgetItem, QAbstractItemView, QSplitter, QSplitterHandle, QFileDialog,
    QSlider, QFrame, QToolTip, QSpinBox, QMessageBox,
    QDialog, QGridLayout, QLayout, QInputDialog, QCheckBox, QComboBox,
    QProgressBar, QScrollArea, QListView, QSizePolicy, QMenu, QButtonGroup, QStackedWidget,
    QGraphicsOpacityEffect, QGraphicsDropShadowEffect, QProgressDialog,
    QStyledItemDelegate, QStyle, QStyleOptionButton,
)

import nocturne_security as nsec
import nocturne_drive as ndrive

from lyric_engine import (
    LEXICON, ONLINE_CURATED_CATALOG, RHYME_PALETTE, ensure_offline_corpora,
    analyze_lyrics, rate_lyrics_comprehensive, find_rhymes_for_word, clean_up_lyrics,
    fetch_url_text, parse_wordlist_content, search_github_wordlists,
    fetch_repo_wordlist_files, set_active_profile_key,
    derive_profile_crypto_key, write_encrypted_profile_json,
    read_encrypted_profile_json, check_rhyme_pair,
    rotate_profile_dir_key,
    warm_up_rhyme_index, is_rhyme_index_ready,
)

def get_user_data_dir() -> Path:
    """Folder selamat untuk save settings.json & lirik tanpa perlukan Admin."""
    data_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Nocturne"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def safe_qfont(family: str, size: int, bold: bool = False) -> QFont:
    """Constructs a QFont with a guaranteed positive point size (> 0)."""
    pt = max(1, int(size) if size is not None else 12)
    qf = QFont(family or "SF-Pro-Display-Regular", pt)
    qf.setPointSize(pt)
    qf.setBold(bool(bold))
    qf.setStyleStrategy(QFont.PreferAntialias)
    return qf

# =====================================================================
# NOCTURNE PALETTE (fixed dark-obsidian studio)
# =====================================================================

# The studio ships with one palette only. Every surface, dialog and page
# reads these tokens so no alternate palette can recolor the app.
HOME_SCRAPBOOK_QSS = """
    QPlainTextEdit {
        background-color: #16171A;
        border: 1px solid #232529;
        border-radius: 12px;
        color: #E4E5E7;
        selection-background-color: #34363D;
        selection-color: #FFFFFF;
        placeholder-text-color: #6E727A;
        font-size: 13px;
        padding: 14px;
    }
    QPlainTextEdit:focus {
        border-color: #34363D;
    }
"""

OBSIDIAN_PAGE_PALETTE = {
    "bg_base": "#0E0E13",
    "bg_surface": "#16171A",
    "bg_elevated": "#1B1C21",
    "border": "#232529",
    "border_hover": "#34363D",
    "accent": "#A8A2CE",
    "accent_hover": "#C9C4E8",
    "accent_pressed": "#8C86B4",
    "accent_soft": "rgba(168, 162, 206, 0.12)",
    "accent_border": "#4A4468",
    "accent_fg": "#0E0E13",
    "cadence_accent": "#A8A2CE",
    "focus": "#5B5478",
    "text": "#F4F4F7",
    "text_secondary": "#8E939E",
    "muted": "#8E939E",
    "placeholder": "#6E727A",
    "disabled_text": "#6E727A",
    "disabled_bg": "#141519",
    "danger": "#D87986",
    "danger_hover": "#F0A1AC",
    "danger_bg": "#2A1D22",
    "danger_border": "#4A2B31",
    "danger_border_hover": "#6A3A43",
}


def get_obsidian_palette() -> dict:
    """Return a copy of the single fixed Nocturne palette."""
    return dict(OBSIDIAN_PAGE_PALETTE)

# =====================================================================
# NOCTURNE NEON CRESCENT + SOUNDWAVE APP ICON GENERATOR
# =====================================================================
# The app logo (same artwork as nocturne_logo.svg), embedded so no extra file is needed.
NOCTURNE_LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 24 24">'
    '<rect x="0.6" y="0.6" width="22.8" height="22.8" rx="6.5" fill="#2A1B3D" stroke="#43315F" stroke-width="1"/>'
    '<path d="M11.3210 5.8373A6.2 6.2 0 1 0 15.5790 17.0627A6.2 6.2 0 0 1 11.3210 5.8373Z" fill="#B49CFF"/>'
    '<circle cx="15.2" cy="15" r="1" fill="#8B5CF6"/>'
    '</svg>'
)


def create_nocturne_icon_pixmap(size: int = 64) -> QPixmap:
    """The Nocturne logo, rendered crisply from SVG at the requested size."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(NOCTURNE_LOGO_SVG.encode("utf-8"))).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pm


def get_nocturne_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(create_nocturne_icon_pixmap(sz))
    return icon


def build_dropdown_arrow_svg() -> str:
    """Creates a crisp high-contrast SVG chevron icon so QComboBox arrows are always visible."""
    svg_path = os.path.join(tempfile.gettempdir(), "nocturne_chevron_down.svg")
    svg_code = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" '
        'fill="none" stroke="#F4F4F7" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="6 9 12 15 18 9"></polyline>'
        '</svg>'
    )
    try:
        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(svg_code)
    except Exception:
        pass
    return svg_path.replace("\\", "/")


def build_obsidian_qss(show_scrollbars: bool = True) -> str:
    t = OBSIDIAN_PAGE_PALETTE
    bg_base = t["bg_base"]
    bg_surface = t["bg_surface"]
    bg_elevated = t["bg_elevated"]
    border = t["border"]
    accent = t["accent"]
    accent_hover = t["accent_hover"]
    accent_soft = t["accent_soft"]
    accent_border = t["accent_border"]
    accent_fg = t.get("accent_fg", "#FFFFFF")
    accent_pressed = t["accent_pressed"]
    focus = t["focus"]
    danger = t["danger"]
    danger_hover = t["danger_hover"]
    danger_bg = t["danger_bg"]
    danger_border = t["danger_border"]
    danger_border_hover = t["danger_border_hover"]
    disabled_text = t["disabled_text"]
    disabled_bg = t["disabled_bg"]
    arrow_url = build_dropdown_arrow_svg()
    scrollbar_width = "10px" if show_scrollbars else "0px"

    return f"""
QMainWindow, QWidget, QDialog {{
    background-color: {bg_base};
    color: #F4F4F7;
}}
QScrollArea {{
    background-color: transparent;
    border: none;
}}
QSplitter::handle {{
    background-color: transparent;
    width: 3px;
}}
QFrame#PanelCard {{
    background-color: transparent;
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#SidePanel {{
    background-color: {bg_surface};
    border: none;
}}
QFrame#CenterPanel {{
    background-color: {bg_base};
    border: none;
}}
QScrollArea#SideScroll {{
    background-color: transparent;
    border: none;
}}
QScrollArea#HomeScroll {{
    background-color: transparent;
    border: none;
}}
QWidget#HomeScrollBody {{
    background-color: transparent;
}}
QWidget#RightScrollBody {{
    background-color: transparent;
}}
QFrame#TrackHeader {{
    background-color: transparent;
    border: none;
    border-bottom: 1px solid {border};
}}
QFrame#TransportBar {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#PenDock {{
    background-color: {bg_surface};
    border: none;
}}
QFrame#SideDivider {{
    background-color: {border};
    border: none;
}}
QFrame#CollapsibleSection, QWidget#SectionBody {{
    background-color: transparent;
    border: none;
}}
QPushButton#NavBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    color: #C9C6DA;
    padding: 7px 10px;
    text-align: left;
    font-size: 15px;
    font-weight: 600;
}}
QPushButton#NavBtn:hover {{
    background-color: {accent_soft};
    border-color: {accent_border};
    color: #FFFFFF;
}}
QPushButton#NavBtn:checked {{
    background-color: {accent_soft};
    border: 1px solid {accent_border};
    border-left: 3px solid {accent};
    color: #FFFFFF;
    padding-left: 12px;
}}
QPushButton#SectionToggle {{
    background-color: transparent;
    border: none;
    color: #E4E5E7;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.05em;
    padding: 5px 2px;
    text-align: left;
}}
QPushButton#SectionToggle:hover {{
    color: #F4F4F7;
}}
QLineEdit#TrackTitleInput {{
    background-color: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 500;
    letter-spacing: 0px;
    padding: 0px;
}}
QLabel#SectionMarker {{
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.05em;
}}
QLabel#Eyebrow {{
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.05em;
}}
QLabel#HomeTitle {{
    background-color: transparent;
    color: #FFFFFF;
    font-size: 34px;
    font-weight: 800;
    letter-spacing: 0px;
}}
QLabel#HomeHint {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 600;
}}
QFrame#TrackCard {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 12px;
}}
QFrame#TrackCard:hover {{
    background-color: {bg_elevated};
    border-color: {accent};
}}
QLabel#TrackCardTitle {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 800;
}}
QLabel#TrackCardMeta {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 10px;
    font-weight: 600;
}}
QLabel#StatPill {{
    background-color: {accent_soft};
    border: 1px solid {accent_border};
    color: {accent_fg};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 800;
}}
QPushButton#OutlineBtn {{
    background-color: transparent;
    border: 1px solid {border};
    border-radius: 9px;
    color: #8E939E;
    padding: 7px 12px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#OutlineBtn:hover {{
    background-color: {bg_elevated};
    border-color: {accent_border};
    color: #FFFFFF;
}}
QPushButton#OutlineBtn:pressed {{
    background-color: {accent_soft};
}}
QScrollArea#LyricListScroll {{
    background-color: transparent;
    border: none;
}}
QWidget#LyricListBody {{
    background-color: transparent;
}}
QWidget#LyricsInfoBlock {{
    background-color: transparent;
}}
QFrame#ContentCol {{
    background-color: transparent;
    border: none;
}}
QFrame#LyricRow {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}}
QFrame#LyricRow:hover {{
    background-color: {bg_surface};
    border-color: {border};
}}
QFrame#LyricRowSelected {{
    background-color: {bg_elevated};
    border: 1px solid {accent_border};
    border-radius: 12px;
}}
QLabel#LyricRowTitle {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 14px;
    font-weight: 800;
}}
QLabel#LyricRowMeta {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#LyricRowPreview {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 12px;
    font-weight: 600;
}}
QLabel#MetaPill {{
    background-color: transparent;
    border: 1px solid {border};
    color: #8E939E;
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#StatusWip {{
    background: transparent;
    border: none;
    color: #D9A441;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#StatusDraft {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#StatusDone {{
    background: transparent;
    border: none;
    color: #8FBF8A;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#RowMenuBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    color: #8E939E;
    font-size: 11px;
    font-weight: 800;
    padding: 0px;
}}
QPushButton#RowMenuBtn:hover {{
    background-color: {bg_surface};
    border-color: {border};
    color: #FFFFFF;
}}
QLabel#OverviewKey {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#OverviewVal {{
    background: transparent;
    border: none;
    color: #F4F4F7;
    font-size: 11px;
    font-weight: 800;
}}
QLabel#PenCaption {{
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.05em;
}}
QFrame#ProfileCard {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 16px;
}}
QFrame#ProfileCard:hover {{
    background-color: {bg_elevated};
    border: 1px solid {accent};
}}
QLabel {{
    color: #E4E5E7;
}}
QLabel#SectionHeader {{
    color: #A8A2CE;
    font-weight: 700;
    font-size: 10px;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}}
QLabel#TrackExplorerHeader {{
    color: #8E939E;
    background: transparent;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0px;
}}
QLabel#TitleLogo {{
    background-color: transparent;
    color: #FFFFFF;
    font-weight: 800;
    font-size: 16px;
    letter-spacing: 0px;
}}
QLabel#BadgeStat {{
    background-color: {bg_surface};
    border: 1px solid {border};
    color: #C9C4E8;
    padding: 4px 10px;
    border-radius: 6px;
    font-family: 'Consolas', 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton {{
    background-color: {bg_surface};
    color: #F4F4F7;
    border: 1px solid {border};
    border-radius: 10px;
    padding: 6px 12px;
    font-weight: 600;
}}
QPushButton:hover {{
    background-color: {bg_elevated};
    border-color: {accent_border};
    color: #FFFFFF;
}}
QPushButton:disabled {{
    background-color: {bg_base};
    color: #6E727A;
    border-color: {border};
}}
QPushButton:pressed {{
    background-color: {bg_elevated};
    border-color: {accent};
}}
QPushButton:focus {{
    background-color: {bg_elevated};
    border-color: {focus};
}}
QPushButton#NavBtn:focus {{
    border-color: {focus};
}}
QPushButton#OutlineBtn:focus {{
    border-color: {focus};
}}
QPushButton#RowMenuBtn:focus {{
    border-color: {focus};
}}
QPushButton#CleanLyricsBtn:focus {{
    border-color: {focus};
}}
QPushButton#GearBtn:focus {{
    border-color: {focus};
}}
QPushButton#ProfileBtn:focus {{
    border-color: {focus};
}}
QPushButton#SidebarToggleBtn:focus {{
    border-color: {focus};
}}
QPushButton#EdgeArrowBtn:focus {{
    border-color: {focus};
}}
QPushButton#DangerBtn:focus {{
    border-color: {danger};
}}
QPushButton#PrimaryBtn:focus {{
    border-color: #5B5478;
}}
QPushButton#RowMenuBtn:pressed {{
    background-color: {bg_elevated};
}}
QPushButton#SectionToggle:focus {{
    background-color: {accent_soft};
}}
QListWidget:focus {{
    border-color: {focus};
}}
QPushButton#CleanLyricsBtn {{
    background-color: {bg_elevated};
    border: 1px solid {accent_border};
    color: #F4F4F7;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
}}
QPushButton#CleanLyricsBtn:hover {{
    background-color: {accent_soft};
    border-color: {accent};
    color: #FFFFFF;
}}
QPushButton#PrimaryBtn {{
            background-color: {accent};
            border: 1px solid {accent_hover};
            color: {t["accent_fg"]};
            font-weight: 700;
        }}
        QPushButton#PrimaryBtn:hover {{
            background-color: {accent_hover};
            color: {t["accent_fg"]};
        }}
        QPushButton#PrimaryBtn:pressed {{
            background-color: {accent_pressed};
            border-color: {accent_pressed};
            color: {t["accent_fg"]};
        }}
        QPushButton#PrimaryBtn:disabled {{
            background-color: {disabled_bg};
            border-color: {border};
            color: {disabled_text};
        }}
QPushButton#DangerBtn {{
    background-color: transparent;
    border: 1px solid {danger_border};
    color: {danger};
}}
QPushButton#DangerBtn:hover {{
    background-color: {danger_bg};
    border-color: {danger_border_hover};
    color: {danger_hover};
}}
QPushButton#DangerBtn:pressed {{
    background-color: {bg_surface};
    border-color: {danger_border};
}}
QPushButton#DangerBtn:disabled {{
    background-color: {disabled_bg};
    border-color: {border};
    color: {disabled_text};
}}
QPushButton#ProfileBtn {{
    background-color: {accent_soft};
    border: 1px solid {accent_border};
    color: #FFFFFF;
    padding: 5px 12px;
    border-radius: 14px;
    font-weight: 700;
}}
QPushButton#ProfileBtn:hover {{
    background-color: {bg_elevated};
    border-color: {accent};
}}
QPushButton#SidebarToggleBtn {{
    background-color: {bg_surface};
    border: 1px solid {border};
    color: #E4E5E7;
    padding: 4px 9px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#SidebarToggleBtn:hover {{
    background-color: {bg_elevated};
    border-color: {accent};
    color: #FFFFFF;
}}
QPushButton#SidebarToggleBtn:checked {{
    background-color: {accent_soft};
    border-color: {accent};
    color: #FFFFFF;
}}
QPushButton#EdgeArrowBtn {{
    background-color: {bg_surface};
    border: 1px solid {border};
    color: #E4E5E7;
    border-radius: 5px;
    padding: 0px;
    font-size: 11px;
    font-weight: 800;
}}
QPushButton#EdgeArrowBtn:hover {{
    background-color: {accent_soft};
    border-color: {accent};
    color: #FFFFFF;
}}
QPushButton#GearBtn {{
    background-color: {bg_surface};
    border: 1px solid {border};
    color: #E4E5E7;
    font-size: 16px;
    font-weight: 700;
    padding: 4px;
    border-radius: 6px;
}}
QPushButton#GearBtn:hover {{
    background-color: {bg_elevated};
    border-color: {accent};
    color: #FFFFFF;
}}
QPushButton:checked {{
    background-color: {accent_soft};
    border-color: {accent};
    color: #FFFFFF;
}}
QLineEdit, QSpinBox {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 8px;
    padding: 6px 10px;
    color: #FFFFFF;
    selection-background-color: {accent};
}}
QLineEdit:focus, QSpinBox:focus {{
    border-color: {focus};
    background-color: {bg_elevated};
}}
QComboBox {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 8px;
    padding: 6px 30px 6px 10px;
    color: #FFFFFF;
    font-weight: 600;
    min-height: 20px;
}}
QComboBox:hover {{
    border-color: {accent};
    background-color: {bg_elevated};
}}
QComboBox:on, QComboBox:focus {{
    border-color: {focus};
    background-color: {bg_elevated};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: none;
    background-color: transparent;
    border-top-right-radius: 7px;
    border-bottom-right-radius: 7px;
}}
QComboBox::drop-down:hover {{
    background-color: {accent_soft};
}}
QComboBox::down-arrow {{
    image: url("{arrow_url}");
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 6px;
    color: #F4F4F7;
    padding: 4px;
    outline: none;
    selection-background-color: {accent};
    selection-color: #FFFFFF;
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px;
    padding: 4px 10px;
    border-radius: 4px;
    color: #F4F4F7;
    background-color: {bg_surface};
}}
QComboBox QAbstractItemView::item:hover {{
    background-color: {bg_elevated};
    color: #FFFFFF;
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {accent};
    color: #FFFFFF;
}}
QCheckBox {{
    spacing: 8px;
    color: #F4F4F7;
    font-weight: 500;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {border};
    background-color: {bg_surface};
}}
QCheckBox::indicator:checked {{
    background-color: {accent};
    border-color: {accent_hover};
}}
QListWidget {{
    background-color: transparent;
    border: 1px solid {border};
    border-radius: 8px;
    padding: 4px;
    outline: none;
    color: #F4F4F7;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 6px;
    color: #E4E5E7;
}}
QListWidget::item:hover {{
    background-color: {bg_elevated};
    color: #FFFFFF;
}}
QListWidget::item:selected {{
    background-color: {accent_soft};
    color: #FFFFFF;
    border-left: 3px solid {accent};
}}
QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: 6px;
    background-color: transparent;
}}
QTabBar::tab {{
    background-color: transparent;
    color: #8E939E;
    padding: 7px 12px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
    font-size: 11px;
}}
QTabBar::tab:hover {{
    color: #F4F4F7;
    background-color: {bg_elevated};
}}
QTabBar::tab:selected {{
    background-color: {accent_soft};
    color: #FFFFFF;
    border-bottom: 2px solid {accent};
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {border};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: #FFFFFF;
    border: 2px solid {accent};
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}}
QProgressBar {{
    background-color: {bg_surface};
    border: 1px solid {border};
    border-radius: 4px;
    height: 8px;
    text-align: center;
}}
QProgressBar::chunk {{
    background-color: {accent};
    border-radius: 3px;
}}
QToolTip {{
    background-color: {bg_elevated};
    color: #FFFFFF;
    border: 1px solid {accent_border};
    padding: 10px 12px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 500;
}}
QMenu {{
    background-color: {bg_surface};
    border: 1px solid {border};
    color: #F4F4F7;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 14px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: {accent_soft};
    color: #FFFFFF;
}}
QScrollBar:vertical {{
    background: {bg_base};
    width: {scrollbar_width};
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {border};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {accent};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
    background: none;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QSlider::sub-page:horizontal {{
    background: {accent};
    border-radius: 2px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 0px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: {border};
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {accent};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
    background: none;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}
/* ============================================================
   REFERENCE SURFACE — monochrome studio rails, centre page,
   player deck and inspector. Kept at the end so it wins cleanly
   over the base shell rules above.
   ============================================================ */
QMainWindow, QWidget#CentralWidget {{
    background-color: #0E0E13;
}}
QFrame#SidePanel {{
    background-color: #16171A;
    border: none;
}}
/* Side-rail viewport: clips the rail while it opens, collapses or resizes. */
QFrame#SidebarSlot {{
    background-color: #16171A;
    border: none;
}}
QFrame#SidebarRailHost {{
    background-color: #0E0E13;
    border: none;
}}
QFrame#SidebarEdgeStrip {{
    background-color: #16171A;
    border: none;
}}
QPushButton#SidebarStripButton {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 0px;
}}
QPushButton#SidebarStripButton:focus {{
    background-color: #1B1C21;
    border: none;
}}
QPushButton#SidebarStripButton:pressed,
QPushButton#SidebarStripButton:focus:pressed {{
    background-color: #1B1C21;
    border: none;
}}
QPushButton#SidebarCenterToggle {{
    background-color: #16171A;
    border: 1px solid #16171A;
    border-radius: 8px;
    padding: 0px;
}}
QPushButton#SidebarCenterToggle:hover {{
    background-color: #1B1C21;
    border-color: #34363D;
}}
QPushButton#SidebarCenterToggle:focus {{
    background-color: #24262D;
    border: none;
}}
QPushButton#SidebarCenterToggle:pressed,
QPushButton#SidebarCenterToggle:focus:pressed {{
    background-color: #24262D;
    border: none;
}}
/* Frameless window chrome — same charcoal as the studio rails. */
QFrame#WindowChrome {{
    background-color: #16171A;
    border: none;
    border-bottom: 1px solid #232529;
}}
QFrame#WindowChromeDivider {{
    background-color: #232529;
    border: none;
}}
QPushButton#WindowCtrl {{
    background-color: transparent;
    border: none;
    border-radius: 5px;
    padding: 0px;
}}
QPushButton#WindowCtrl:hover {{
    background-color: #1B1C21;
    border: none;
}}
QPushButton#WindowCtrl:pressed {{
    background-color: #232529;
    border: none;
}}
QPushButton#WindowCtrl:focus {{
    background-color: #1B1C21;
    border: 1px solid #34363D;
}}
QPushButton#WindowClose {{
    background-color: transparent;
    border: none;
    border-radius: 5px;
    padding: 0px;
}}
QPushButton#WindowClose:hover {{
    background-color: #3A1D22;
    border: none;
}}
QPushButton#WindowClose:pressed {{
    background-color: #4A1F26;
    border: none;
}}
QPushButton#WindowClose:focus {{
    background-color: #3A1D22;
    border: 1px solid #6B2A32;
}}
QFrame#InspectorPanel {{
    background-color: #16171A;
    border: none;
}}
/* The switcher holder sits on the rail surface, not on a window-colour band. */
QWidget#RightTabsHolder {{
    background: transparent;
}}
QFrame#ContentCol, QWidget#LyricPage, QStackedWidget {{
    background-color: #0E0E13;
    border: none;
}}
QScrollArea#SideScroll {{
    background-color: #16171A;
    border: none;
}}
QWidget#RightScrollBody {{
    background-color: #16171A;
}}
QWidget#RhymePage {{
    background-color: #16171A;
}}
QSplitter::handle {{
    background-color: #16171A;
}}
QFrame#TrackHeader {{
    background-color: #0E0E13;
    border: none;
    border-bottom: 1px solid #232529;
}}
QWidget#TrackTitleCol {{
    background: transparent;
    border: none;
}}
QFrame#TransportBar {{
    background-color: #16171A;
    border: none;
    border-top: 1px solid #232529;
}}
QFrame#PenDock {{
    background-color: #16171A;
    border: none;
}}
/* Left rail */
QLabel#TitleLogo {{
    color: #F4F4F7;
    font-size: 17px;
    font-weight: 500;
    letter-spacing: 0px;
    background: transparent;
}}
QPushButton#AvatarBtn {{
    background-color: transparent;
    border: none;
    border-radius: 7px;
    color: #8E939E;
    font-size: 9px;
    font-weight: 600;
    padding: 0px;
}}
QPushButton#AvatarBtn:hover {{
    background-color: #1B1C21;
    border: none;
}}
QPushButton#NavBtn {{
    background-color: transparent;
    border: none;
    border-radius: 7px;
    color: #8E939E;
    font-size: 15px;
    font-weight: 500;
    text-align: left;
    padding: 0px 11px;
}}
QPushButton#NavBtn:hover {{
    background-color: #1B1C21;
    color: #B9BBBF;
}}
QPushButton#NavBtn:checked {{
    background-color: #232529;
    border: none;
    color: #FFFFFF;
    font-weight: 500;
}}
QPushButton#NavBtn:focus {{
    border: none;
}}
QPushButton#EdgeArrowBtn {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    color: #6E727A;
    font-size: 12px;
    padding: 0px;
}}
QPushButton#EdgeArrowBtn:hover {{
    background-color: #16171A;
    color: #B9BBBF;
}}
QLabel#SectionHeader {{
    color: #6E727A;
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.05em;
    background: transparent;
}}
QLabel#TrackExplorerHeader {{
    color: #8E939E;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0px;
    background: transparent;
}}
QFrame#SideDivider {{
    background-color: #232529;
    border: none;
    max-height: 1px;
}}
QPushButton#VersionTile {{
    background: transparent;
    border: none;
    border-radius: 7px;
    color: #8E939E;
    font-size: 9px;
    font-weight: 400;
    text-align: left;
    padding: 0px;
}}
QPushButton#VersionTile:hover {{
    background-color: #1B1C21;
    border: none;
    color: #B9BBBF;
}}

/* Flat inspector sections (Minima rail) */
QFrame#CollapsibleSection {{
    background-color: transparent;
    border: none;
    border-radius: 0px;
}}
QWidget#SectionHead {{
    background: transparent;
    border: none;
}}
QWidget#SectionBody {{
    background: transparent;
    border: none;
}}
QPushButton#SectionToggle {{
    background: transparent;
    border: none;
    color: #E4E5E7;
    font-size: 13px;
    font-weight: 500;
    text-align: left;
    padding: 0px 0px 0px 12px;
}}
QPushButton#SectionToggle:hover {{
    color: #FFFFFF;
}}
QPushButton#SectionToggle:checked {{
    color: #FFFFFF;
}}
QPushButton#SectionToggleMicro {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
    text-align: left;
    padding: 0px 0px 0px 0px;
}}
QPushButton#SectionToggleMicro:hover {{
    color: #B9BBBF;
}}
QPushButton#SectionToggle:focus {{
    background-color: transparent;
    border: 1px solid #4A4468;
    border-radius: 6px;
    padding-left: 11px;
}}
QPushButton#SectionToggleMicro:focus {{
    background-color: transparent;
    border: 1px solid #4A4468;
    border-radius: 6px;
}}
QLabel#SectionChevron {{
    color: #77797E;
    font-size: 13px;
    background: transparent;
    border: none;
}}
QLabel#SectionSummary {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
    background: transparent;
}}
/* Inside the inspector every section title starts on the panel's content edge;
   the row glyph lane below it holds the dots and tool icons. */
QWidget#RightScrollBody QPushButton#SectionToggle {{
    padding-left: 0px;
}}
QWidget#RightScrollBody QPushButton#SectionToggle:focus {{
    padding-left: 1px;
}}
QFrame#InspectorDivider {{
    background-color: #232529;
    border: none;
    max-height: 1px;
}}
QLabel#InspectorMicroLabel {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#InspectorMicroValue {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 10px;
    font-weight: 500;
}}
QLabel#InspectorMono {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono';
    font-size: 10px;
    font-weight: 600;
}}

/* Inspector */
QLineEdit {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 7px;
    color: #D7D8DB;
    selection-background-color: #34363D;
    selection-color: #FFFFFF;
    padding: 4px 8px;
    font-size: 11px;
}}
QLineEdit:hover {{
    background-color: #16171A;
    border-color: #34363D;
}}
QLineEdit:focus {{
    background-color: #16171A;
    border-color: #34363D;
}}
QLineEdit#TrackTitleInput {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 500;
    letter-spacing: 0px;
    padding: 0px;
}}
QLineEdit#TrackTitleInput:focus {{
    border: none;
    background: transparent;
}}
QLabel#SectionMarker {{
    color: #6E727A;
    font-size: 8px;
    font-weight: 500;
    letter-spacing: 0px;
    background: transparent;
}}
QPushButton#IconBtn {{
    background-color: transparent;
    border: none;
    border-radius: 5px;
    color: #8E939E;
    padding: 0px;
}}
QPushButton#IconBtn:hover {{
    background-color: #1B1C21;
    color: #FFFFFF;
}}
QPushButton#IconBtn:focus {{
    background-color: #1B1C21;
    border: none;
}}
QPushButton#IconBtn:checked {{
    background-color: #232529;
}}
QWidget#AnalysisRow {{
    background: transparent;
    border: none;
}}
QLabel#AnalysisName {{
    color: #8E939E;
    font-size: 13px;
    font-weight: 500;
    background: transparent;
}}
QPushButton#ToolRow {{
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #8E939E;
    font-size: 13px;
    font-weight: 500;
    text-align: left;
    padding: 0px;
}}
QPushButton#ToolRow:hover {{
    background: #232529;
    color: #FFFFFF;
}}

QPushButton#ToolRow:focus {{
    background: #232529;
    color: #FFFFFF;
}}
QPushButton#OutlineBtn {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    color: #8E939E;
    font-size: 11px;
    font-weight: 400;
    text-align: left;
    padding: 0px 6px;
}}
QPushButton#OutlineBtn:hover {{
    background-color: #16171A;
    border: none;
    color: #B9BBBF;
}}
QPushButton#OutlineBtn:pressed {{
    background-color: #1B1C21;
}}
QWidget#StatusRow {{
    background: transparent;
    border: none;
}}
QLabel#OverviewKey {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 400;
    background: transparent;
}}
QLabel#OverviewVal {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
    background: transparent;
}}
QLabel#StatusDraft {{
    color: #8E939E;
    font-size: 9px;
}}
QLabel#LyricRowMeta {{
    color: #8E939E;
    font-size: 9px;
}}
QFrame#StatusDivider {{
    background-color: #282A2E;
    border: none;
    max-height: 1px;
}}
QStackedWidget#StatusStack {{
    background: transparent;
    border: none;
}}
QWidget#StatusEmptyPage,
QWidget#StatusControls {{
    background-color: transparent;
}}
QPushButton#StatusModeBtn {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 6px;
    color: #8E939E;
    font-size: 10px;
    font-weight: 600;
    text-align: center;
    padding: 0px;
}}
QPushButton#StatusModeBtn:hover {{
    color: #E4E5E7;
    border-color: #34363D;
}}
QPushButton#StatusModeBtn:checked {{
    background-color: #22252A;
    color: #F4F4F7;
    border-color: #34363D;
}}
QPushButton#StatusPill {{
    background-color: transparent;
    border: 1px solid #232529;
    border-radius: 9px;
    color: #8E939E;
    font-size: 9px;
    font-weight: 700;
    text-align: center;
    padding: 0px;
}}
QPushButton#StatusPill:hover {{
    color: #E4E5E7;
    border-color: #34363D;
}}
QLabel#StatusEmptyLabel {{
    color: #6E727A;
    font-size: 12px;
    font-weight: 400;
    background: transparent;
    border: none;
}}

/* Player */
QWidget#PlayerCenter,
QWidget#PlayerMeta,
QWidget#TransportLeft,
QWidget#TransportRight {{
    background: transparent;
    border: none;
}}
QLabel#PlayerTitle {{
    color: #FFFFFF;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
    border: none;
}}
QLabel#PlayerTime {{
    color: #6E727A;
    font-family: "Consolas", "Cascadia Mono", monospace;
    font-size: 10px;
    font-weight: 400;
    letter-spacing: 0px;
    background: transparent;
    border: none;
}}
QPushButton#PlayerCtrl {{
    background-color: transparent;
    border: none;
    border-radius: 4px;
    padding: 0px;
}}
QPushButton#PlayerCtrl:hover {{
    background-color: transparent;
    border: none;
}}
QPushButton#PlayerCtrl:pressed {{
    background-color: transparent;
    border: none;
}}
QPushButton#PlayerCtrl:checked {{
    background-color: transparent;
    border: none;
}}
QPushButton#PlayerCtrl:focus {{
    background-color: transparent;
    border: none;
}}
QPushButton#PlayBtn {{
    background-color: #E4E5E7;
    border: none;
    border-radius: 6px;
    padding: 0px;
}}
QPushButton#PlayBtn:hover {{
    background-color: #F5F6F8;
    border: none;
}}
QPushButton#PlayBtn:pressed {{
    background-color: #D7D9DE;
    border: none;
}}
QPushButton#PlayBtn:focus {{
    background-color: #E4E5E7;
    border: none;
}}
QPushButton#PlayBtn:disabled {{
    background-color: #34363D;
    border: none;
}}

/* Cadence */
QLabel#PenCaption {{
    color: #6E727A;
    font-size: 9px;
    font-weight: 500;
    letter-spacing: 0px;
    background: transparent;
}}
QFrame#CadenceBox {{
    background: transparent;
    border: none;
}}

/* Editor page */
QPlainTextEdit, QTextEdit {{
    background-color: #0E0E13;
    border: none;
    color: #E4E5E7;
    selection-background-color: #34363D;
    selection-color: #FFFFFF;
}}
/* Sliders */
QSlider::groove:horizontal {{
    background: #232529;
    height: 3px;
    border-radius: 1px;
}}
QSlider::sub-page:horizontal {{
    background: #A8A2CE;
    height: 3px;
    border-radius: 1px;
}}
QSlider::handle:horizontal {{
    background: #ADAFB3;
    border: none;
    width: 9px;
    height: 9px;
    margin: -3px 0;
    border-radius: 4px;
}}
QSlider::handle:horizontal:hover {{
    background: #E4E5E7;
}}

/* Lists and menus */
QListWidget {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 7px;
    color: #D8D9DB;
    outline: none;
}}
QListWidget::item {{
    border: none;
    padding: 4px 6px;
}}
QListWidget::item:hover {{
    background-color: #1B1C21;
}}
QListWidget::item:selected {{
    background-color: #232529;
    color: #FFFFFF;
}}
QMenu {{
    background-color: #1B1C21;
    border: 1px solid #232529;
    color: #E4E5E7;
    padding: 4px;
    border-radius: 7px;
}}
QMenu::item {{
    padding: 6px 12px;
    border-radius: 4px;
    font-size: 11px;
}}
QMenu::item:selected {{
    background-color: #232529;
    color: #FFFFFF;
}}
QMenu#LyricsFilterMenu::item:disabled,
QMenu#LyricsSortMenu::item:disabled {{
    color: #6E727A;
}}
QMenu::separator {{
    height: 1px;
    background: #232529;
    margin: 4px 8px;
}}
QToolTip {{
    background-color: #1B1C21;
    color: #F4F4F7;
    border: 1px solid #34363D;
    padding: 10px 12px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 500;
}}
QScrollBar:vertical {{
    background: transparent;
    width: {scrollbar_width};
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: #232529;
    border-radius: 2px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4A4C50;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 0px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: #232529;
    border-radius: 2px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #4A4C50;
}}
QComboBox, QSpinBox, QDoubleSpinBox {{
    background-color: #17191C;
    border: 1px solid #232529;
    border-radius: 6px;
    color: #D8D9DB;
    padding: 3px 7px;
    font-size: 10px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: #5B5478;
}}
QComboBox::drop-down {{
    border: none;
    width: 16px;
}}
QComboBox QAbstractItemView {{
    background-color: #1B1C21;
    border: 1px solid #232529;
    color: #E4E5E7;
    selection-background-color: #232529;
    selection-color: #FFFFFF;
}}
QCheckBox {{
    color: #8E939E;
    font-size: 10px;
    spacing: 6px;
}}

/* ============================================================
   HOME + LYRICS — fixed dark-obsidian editorial surfaces.
   Shared by every page in the app.
   ============================================================ */
QWidget#HomePage,
QWidget#HomePage QScrollArea#HomeScroll,
QWidget#HomePage QWidget#HomeScrollBody,
QWidget#HomePage QWidget#HomeRecentHost,
QWidget#LyricListPage,
QWidget#LyricListPage QScrollArea#LyricListScroll,
QWidget#LyricListPage QWidget#LyricListBody,
QWidget#LyricListPage QWidget#LyricListHost {{
    background-color: #0E0E13;
    border: none;
}}
QWidget#HomePage QWidget#HomeRecentHost,
QWidget#LyricListPage QWidget#LyricListHost {{
    background-color: transparent;
}}
QWidget#HomePage QScrollArea#HomeScroll QScrollBar:vertical {{
    background: #0E0E13;
    width: {scrollbar_width};
    margin: 2px 0;
}}
QWidget#LyricListPage QScrollArea#LyricListScroll QScrollBar:vertical {{
    background: #0E0E13;
    width: {scrollbar_width};
    margin: 10px 0;
}}
QWidget#HomePage QScrollArea#HomeScroll QScrollBar::handle:vertical,
QWidget#LyricListPage QScrollArea#LyricListScroll QScrollBar::handle:vertical {{
    background: #232529;
    border-radius: 4px;
    min-height: 24px;
}}
QWidget#HomePage QScrollArea#HomeScroll QScrollBar::handle:vertical:hover,
QWidget#LyricListPage QScrollArea#LyricListScroll QScrollBar::handle:vertical:hover {{
    background: #34363D;
}}
QWidget#LyricPage QScrollBar:vertical {{
    background: #0E0E13;
    width: {scrollbar_width};
    margin: 2px 0;
}}
QWidget#LyricPage QScrollBar::handle:vertical {{
    background: #232529;
    border-radius: 4px;
    min-height: 24px;
}}
QWidget#LyricPage QScrollBar::handle:vertical:hover {{
    background: #34363D;
}}

QWidget#HomePage QLabel#HomeTitle,
QWidget#LyricListPage QLabel#HomeTitle {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 24px;
    font-weight: 600;
    letter-spacing: -0.01em;
}}
QWidget#HomePage QLabel#HomeTitle:focus {{
    background-color: #232529;
    border-radius: 4px;
}}
QWidget#HomePage QLabel#HomeHint,
QWidget#LyricListPage QLabel#HomeHint {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#HomePage QLabel#SectionHeader,
QWidget#LyricListPage QLabel#SectionHeader {{
    color: #8E939E;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.05em;
}}

QWidget#HomePage QLineEdit,
QWidget#LyricListPage QLineEdit {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #F4F4F7;
    selection-background-color: #34363D;
    selection-color: #FFFFFF;
    placeholder-text-color: #6E727A;
    padding: 0px 10px;
    font-size: 12px;
    font-weight: 500;
}}
QWidget#HomePage QLineEdit:hover,
QWidget#LyricListPage QLineEdit:hover {{
    background-color: #16171A;
    border-color: #34363D;
}}
QWidget#HomePage QLineEdit:focus,
QWidget#LyricListPage QLineEdit:focus {{
    background-color: #16171A;
    border-color: #34363D;
}}
QWidget#HomePage QLineEdit QToolButton,
QWidget#LyricListPage QLineEdit QToolButton {{
    background: transparent;
    border: none;
}}

QWidget#HomePage QPushButton#HomePrimaryBtn,
QWidget#LyricListPage QPushButton#HomePrimaryBtn {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 10px;
    color: #E4E5E7;
    padding: 0px 20px;
    font-size: 13px;
    font-weight: 600;
}}
QWidget#HomePage QPushButton#HomePrimaryBtn:hover,
QWidget#LyricListPage QPushButton#HomePrimaryBtn:hover {{
    background-color: #232529;
    border-color: #34363D;
    color: #FFFFFF;
}}
QWidget#HomePage QPushButton#HomePrimaryBtn:pressed,
QWidget#LyricListPage QPushButton#HomePrimaryBtn:pressed {{
    background-color: #16171A;
}}
QWidget#HomePage QPushButton#HomePrimaryBtn:focus,
QWidget#LyricListPage QPushButton#HomePrimaryBtn:focus {{
    border-color: #34363D;
}}

/* Compact controls that sit on the "All Lyrics" section header. */
QWidget#LyricListPage QToolButton#LyricsFilterBtn,
QWidget#LyricListPage QToolButton#LyricsSortBtn {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #8E939E;
    padding: 0px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QWidget#LyricListPage QToolButton#LyricsFilterBtn:hover,
QWidget#LyricListPage QToolButton#LyricsSortBtn:hover {{
    background-color: #232529;
    border-color: #34363D;
    color: #F4F4F7;
}}
QWidget#LyricListPage QToolButton#LyricsFilterBtn:pressed,
QWidget#LyricListPage QToolButton#LyricsSortBtn:pressed {{
    background-color: #16171A;
    border-color: #34363D;
}}
QWidget#LyricListPage QToolButton#LyricsFilterBtn:focus,
QWidget#LyricListPage QToolButton#LyricsSortBtn:focus {{
    border-color: #5B5478;
}}
QWidget#LyricListPage QToolButton#LyricsFilterBtn[filterActive="true"],
QWidget#LyricListPage QToolButton#LyricsSortBtn[sortActive="true"] {{
    background-color: rgba(168, 162, 206, 0.12);
    border-color: #4A4468;
    color: #C9C4E8;
}}
QWidget#LyricListPage QToolButton#LyricsFilterBtn::menu-indicator,
QWidget#LyricListPage QToolButton#LyricsSortBtn::menu-indicator {{
    width: 8px;
    height: 8px;
    subcontrol-position: center right;
    right: 5px;
}}
QWidget#HomePage QWidget#HomeColumn {{
    background: transparent;
}}
QWidget#HomePage QLineEdit,
QWidget#LyricListPage QLineEdit {{
    border-radius: 10px;
    font-size: 13px;
    padding: 0px 14px;
}}
QWidget#HomePage QLabel#HomeSectionTitle,
QWidget#LyricListPage QLabel#HomeSectionTitle {{
    background: transparent;
    border: none;
    color: #E4E5E7;
    font-size: 18px;
    font-weight: 600;
}}
QWidget#LyricListPage QPushButton#OutlineBtn {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #D8D5E8;
    padding: 0px 14px;
    font-size: 12px;
    font-weight: 600;
    text-align: center;
}}
QWidget#LyricListPage QPushButton#OutlineBtn:hover {{
    background-color: #232529;
    border-color: #34363D;
    color: #FFFFFF;
}}
QWidget#LyricListPage QPushButton#OutlineBtn:pressed {{
    background-color: #16171A;
    border-color: #232529;
}}
QWidget#LyricListPage QPushButton#OutlineBtn:focus {{
    border-color: #34363D;
}}

QWidget#HomePage QFrame#TrackCard {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 12px;
}}
QWidget#HomePage QFrame#TrackCard:hover {{
    background-color: #232529;
    border-color: #34363D;
}}
QWidget#HomePage QFrame#TrackCard[cardState="active"] {{
    background-color: #232529;
    border: 1px solid #34363D;
}}
QWidget#HomePage QFrame#TrackCard:focus {{
    border: 1px solid #5B5478;
}}
QWidget#HomePage QFrame#TrackCardSlot {{
    background: transparent;
    border: 1px solid #232529;
    border-radius: 12px;
}}
QWidget#HomePage QLabel#TrackCardTitle {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
}}
QWidget#HomePage QLabel#TrackCardMeta {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#HomePage QLabel#StatPill {{
    background-color: #232529;
    border: none;
    color: #E4E5E7;
    border-radius: 9px;
    padding: 4px 10px;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 11px;
    font-weight: 600;
}}
QWidget#AnalysisPage, QWidget#AnalysisPage QWidget#AnalysisBody,
QWidget#AnalysisPage QScrollArea#AnalysisScroll {{
    background-color: #0E0E13;
    border: none;
}}
QWidget#AnalysisPage QScrollArea#AnalysisChartScroll,
QWidget#AnalysisPage QScrollArea#AnalysisChartScroll > QWidget > QWidget {{
    background: transparent;
    border: none;
}}
QWidget#AnalysisPage QLabel, QWidget#AnalysisInspector QFrame#AnalysisCard QLabel {{
    background: transparent;
    border: none;
}}
QWidget#AnalysisPage QFrame#AnalysisCard,
QWidget#AnalysisInspector QFrame#AnalysisCard {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
}}
QWidget#AnalysisPage QFrame#AnalysisMetricTile {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
}}
QWidget#AnalysisPage QLabel#AnalysisMetricValue {{
    color: #F4F4F7;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 20px;
    font-weight: 700;
}}
QWidget#AnalysisPage QLabel#AnalysisMetricLabel {{
    color: #6E727A;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0px;
    text-transform: uppercase;
}}
QWidget#AnalysisPage QLabel#AnalysisTitle {{
    color: #F4F4F7;
    font-size: 20px;
    font-weight: 600;
    letter-spacing: 0px;
}}
QWidget#AnalysisPage QLabel#AnalysisCardTitle,
QWidget#AnalysisInspector QLabel#AnalysisCardTitle {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}}
QWidget#AnalysisPage QLabel#AnalysisCardHint,
QWidget#AnalysisInspector QLabel#AnalysisCardHint {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 9px;
}}
QWidget#AnalysisPage QLabel#AnalysisCadenceLabel,
QWidget#AnalysisPage QLabel#AnalysisToggleLabel {{
    color: #6E727A;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}}
QWidget#AnalysisPage QLabel#AnalysisCadenceScore {{
    color: #F4F4F7;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 12px;
    font-weight: 700;
}}
QWidget#AnalysisPage QLabel#AnalysisCadenceScore[hasScore="false"] {{
    color: #6E727A;
}}
QWidget#AnalysisPage QLabel#AnalysisToggleState {{
    color: #8E939E;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.05em;
}}
QWidget#AnalysisPage QFrame#AnalysisCadenceDivider {{
    background-color: #232529;
    border: none;
}}
QWidget#AnalysisPage QFrame#RhymeFilterBar {{
    background-color: #15161A;
    border: 1px solid #232529;
    border-radius: 9px;
}}
QWidget#AnalysisPage QPushButton#RhymeFilterButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    color: #8E939E;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.04em;
    padding: 0px 9px;
}}
QWidget#AnalysisPage QPushButton#RhymeFilterButton:hover {{
    background-color: #1B1C21;
    color: #E4E5E7;
}}
QWidget#AnalysisPage QPushButton#RhymeFilterButton:checked {{
    background-color: #232529;
    border-color: #4A4468;
    color: #F4F4F7;
}}
QWidget#AnalysisPage QPushButton#RhymeFilterButton:focus {{
    border: 1px solid #5B5478;
    padding: 0px 9px;
    color: #F4F4F7;
}}
QWidget#AnalysisPage QPushButton#RhymeFilterButton:disabled {{
    background: transparent;
    border-color: transparent;
    color: #34363D;
}}
QWidget#AnalysisPage QWidget#RhymeToolbar,
QWidget#AnalysisPage QWidget#RhymeFlowHost,
QWidget#AnalysisPage QWidget#RhymeMetric,
QWidget#AnalysisPage QWidget#RhymeMeter,
QWidget#AnalysisPage QWidget#RhymeChip {{
    background: transparent;
    border: none;
}}
QWidget#AnalysisPage QLabel#RhymeSummary {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 10px;
    letter-spacing: 0.02em;
}}
QWidget#AnalysisPage QFrame#RhymeFamilyRow {{
    background-color: #1B1C21;
    border: 1px solid #232529;
    border-radius: 10px;
}}
QWidget#AnalysisPage QFrame#RhymeFamilyRow[active="true"] {{
    background-color: #232529;
    border-color: #34363D;
}}
QWidget#AnalysisPage QFrame#RhymeFamilyRow[kind="slant"] {{
    background-color: #191A1F;
    border-color: #24262C;
}}
QWidget#AnalysisPage QFrame#RhymeFamilyRow[kind="slant"][active="true"] {{
    border-color: #34363D;
}}
QWidget#AnalysisPage QLabel#RhymeFamilyKind {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
}}
QWidget#AnalysisPage QLabel#RhymeMetricValue {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.02em;
}}
QWidget#AnalysisPage QFrame#RhymeEmpty {{
    background-color: #141519;
    border: 1px dashed #232529;
    border-radius: 10px;
}}
QWidget#AnalysisPage QLabel#RhymeEmptyText {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 10px;
}}
QWidget#AnalysisInspector QLabel#AnalysisSideHeader {{
    background: transparent;
    border: none;
    color: #6E727A;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}}
QWidget#AnalysisInspector QLineEdit {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #F4F4F7;
    padding: 7px 10px;
    font-size: 12px;
}}
QWidget#AnalysisInspector QLineEdit:focus {{
    border-color: #34363D;
    background-color: #16171A;
}}
QWidget#AnalysisInspector QPushButton#AnalysisButton {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #F4F4F7;
    padding: 8px 12px;
    font-size: 11px;
    font-weight: 700;
    min-height: 28px;
}}
QWidget#AnalysisInspector QPushButton#AnalysisButton:hover {{
    background-color: #232529;
    border-color: #34363D;
    color: #FFFFFF;
}}
QWidget#AnalysisInspector QPushButton#AnalysisButton:focus {{
    border-color: #34363D;
    background-color: #232529;
}}
QWidget#AnalysisInspector QPushButton#AnalysisButton:disabled {{
    color: #6E727A;
    border-color: #232529;
    background-color: #16171A;
}}
QWidget#AnalysisInspector QWidget#AnalysisRow {{
    background-color: transparent;
    border: none;
}}
QWidget#AnalysisInspector QLabel#AnalysisName {{
    color: #8E939E;
    font-size: 13px;
    font-weight: 500;
}}

/* ============================================================
   TOOLS — Lexicon add-ons on the fixed Home obsidian palette.
   #16171A cards on #0E0E13, #232529 hairlines, periwinkle accent.
   ============================================================ */
QWidget#ToolsPage,
QWidget#ToolsPage QScrollArea#ToolsScroll,
QWidget#ToolsPage QWidget#ToolsScrollBody,
QWidget#ToolsPage QWidget#ToolsColumn,
QWidget#ToolsPage QWidget#ToolsListHost {{
    background-color: #0E0E13;
    border: none;
}}
QWidget#ToolsPage QScrollArea#ToolsScroll QScrollBar:vertical {{
    background: #0E0E13;
    width: {scrollbar_width};
    margin: 2px 0;
}}
QWidget#ToolsPage QScrollArea#ToolsScroll QScrollBar::handle:vertical {{
    background: #232529;
    border-radius: 4px;
    min-height: 24px;
}}
QWidget#ToolsPage QScrollArea#ToolsScroll QScrollBar::handle:vertical:hover {{
    background: #34363D;
}}
QWidget#ToolsPage QLabel {{
    background: transparent;
    border: none;
}}
QWidget#ToolsPage QLabel#ToolsEyebrow {{
    color: #A8A2CE;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.08em;
}}
QWidget#ToolsPage QLabel#ToolsTitle {{
    color: #F4F4F7;
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.01em;
}}
QWidget#ToolsPage QLabel#ToolsHint {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#ToolsPage QLabel#ToolsCardTitle {{
    color: #E4E5E7;
    font-size: 12px;
    font-weight: 600;
}}
QWidget#ToolsPage QLabel#ToolsCardHint {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#ToolsPage QLabel#ToolsFieldLabel {{
    color: #8E939E;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.03em;
}}
QWidget#ToolsPage QLabel#ToolsCount,
QWidget#ToolsPage QLabel#ToolsRowBadge {{
    color: #C9C4E8;
    background-color: rgba(168, 162, 206, 0.12);
    border: 1px solid rgba(168, 162, 206, 0.28);
    border-radius: 9px;
    padding: 2px 8px;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 10px;
    font-weight: 600;
}}
QWidget#ToolsPage QLabel#ToolsStatus {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#ToolsPage QLabel#ToolsEmpty {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
    padding: 12px;
}}
QWidget#ToolsPage QLabel#ToolsRowMeta {{
    color: #A8A2CE;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 10px;
    font-weight: 500;
}}
QWidget#ToolsPage QLabel#ToolsRowDesc {{
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#ToolsPage QFrame#ToolsCard {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 12px;
}}
QWidget#ToolsPage QFrame#ToolsTabBar {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 10px;
}}
QWidget#ToolsPage QFrame#ToolsDivider {{
    background-color: #232529;
    border: none;
}}
QWidget#ToolsPage QFrame#ToolsRow {{
    background-color: #0E0E13;
    border: 1px solid #232529;
    border-radius: 8px;
}}
QWidget#ToolsPage QFrame#ToolsRow:hover {{
    background-color: #1B1C21;
    border-color: #34363D;
}}
QWidget#ToolsPage QFrame#ToolsRow[selected="true"] {{
    background-color: #1B1C21;
    border-color: #4A4468;
}}
QWidget#ToolsPage QFrame#ToolsRow:focus {{
    border-color: #A8A2CE;
}}
QWidget#ToolsPage QFrame#ToolsRow QLabel#ToolsRowTitle {{
    color: #F4F4F7;
    font-size: 12px;
    font-weight: 600;
}}
QWidget#ToolsPage QLineEdit,
QWidget#ToolsPage QPlainTextEdit {{
    background-color: #0E0E13;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #F4F4F7;
    selection-background-color: #34363D;
    selection-color: #FFFFFF;
    padding: 0px 10px;
    font-size: 12px;
    font-weight: 500;
    min-height: 32px;
}}
QWidget#ToolsPage QPlainTextEdit {{
    min-height: 0px;
    padding: 8px 10px;
}}
QWidget#ToolsPage QLineEdit:hover,
QWidget#ToolsPage QPlainTextEdit:hover {{
    border-color: #34363D;
}}
QWidget#ToolsPage QLineEdit:focus,
QWidget#ToolsPage QPlainTextEdit:focus {{
    background-color: #1B1C21;
    border-color: #A8A2CE;
}}
QWidget#ToolsPage QLineEdit:disabled {{
    color: #6E727A;
    border-color: #1B1C21;
}}
QWidget#ToolsPage QLineEdit QToolButton {{
    background: transparent;
    border: none;
}}
QWidget#ToolsPage QPushButton#ToolsTabBtn {{
    background-color: #16171A;
    border: 1px solid transparent;
    border-radius: 8px;
    color: #8E939E;
    padding: 0px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 30px;
}}
QWidget#ToolsPage QPushButton#ToolsTabBtn:hover {{
    background-color: #1B1C21;
    border-color: #232529;
    color: #E4E5E7;
}}
QWidget#ToolsPage QPushButton#ToolsTabBtn:checked {{
    background-color: rgba(168, 162, 206, 0.12);
    border-color: #4A4468;
    color: #E6E2F5;
}}
QWidget#ToolsPage QPushButton#ToolsTabBtn:focus {{
    border-color: #A8A2CE;
}}
QWidget#ToolsPage QPushButton#ToolsPrimaryBtn {{
    background-color: rgba(168, 162, 206, 0.14);
    border: 1px solid #4A4468;
    border-radius: 8px;
    color: #E6E2F5;
    padding: 0px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 32px;
}}
QWidget#ToolsPage QPushButton#ToolsPrimaryBtn:hover {{
    background-color: rgba(168, 162, 206, 0.20);
    border-color: #4A4468;
    color: #FFFFFF;
}}
QWidget#ToolsPage QPushButton#ToolsPrimaryBtn:pressed {{
    background-color: rgba(168, 162, 206, 0.10);
}}
QWidget#ToolsPage QPushButton#ToolsPrimaryBtn:focus {{
    border-color: #A8A2CE;
}}
QWidget#ToolsPage QPushButton#ToolsPrimaryBtn:disabled {{
    color: #6E727A;
    border-color: #232529;
    background-color: #16171A;
}}
QWidget#ToolsPage QPushButton#ToolsSecondaryBtn {{
    background-color: #1B1C21;
    border: 1px solid #232529;
    border-radius: 8px;
    color: #E4E5E7;
    padding: 0px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 32px;
}}
QWidget#ToolsPage QPushButton#ToolsSecondaryBtn:hover {{
    background-color: #232529;
    border-color: #34363D;
    color: #FFFFFF;
}}
QWidget#ToolsPage QPushButton#ToolsSecondaryBtn:pressed {{
    background-color: #16171A;
}}
QWidget#ToolsPage QPushButton#ToolsSecondaryBtn:focus {{
    border-color: #A8A2CE;
}}
QWidget#ToolsPage QPushButton#ToolsSecondaryBtn:disabled {{
    color: #6E727A;
    border-color: #232529;
    background-color: #16171A;
}}
QWidget#ToolsPage QPushButton#ToolsDangerBtn {{
    background-color: transparent;
    border: 1px solid {danger_border};
    border-radius: 8px;
    color: {danger};
    padding: 0px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 32px;
}}
QWidget#ToolsPage QPushButton#ToolsDangerBtn:hover {{
    background-color: {danger_bg};
    border-color: {danger_border_hover};
    color: {danger_hover};
}}
QWidget#ToolsPage QPushButton#ToolsDangerBtn:pressed {{
    background-color: {bg_surface};
}}
QWidget#ToolsPage QPushButton#ToolsDangerBtn:focus {{
    border-color: {danger};
}}
QWidget#ToolsPage QPushButton#ToolsDangerBtn:disabled {{
    color: {disabled_text};
    border-color: {border};
    background-color: transparent;
}}
QWidget#ToolsPage QProgressBar {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 4px;
    min-height: 6px;
    max-height: 6px;
}}
QWidget#ToolsPage QProgressBar::chunk {{
    background-color: #A8A2CE;
    border-radius: 3px;
}}
/* Keep the Lyrics list cards on the same neutral obsidian grey as the
   Recent Tracks cards on Home. Status remains visible in its text label. */
QWidget#LyricListPage QFrame#LyricRow {{
    background-color: #16171A;
    border: 1px solid #232529;
    border-radius: 12px;
}}
QWidget#LyricListPage QFrame#LyricRow:hover {{
    background-color: #232529;
    border: 1px solid #34363D;
}}
QWidget#LyricListPage QFrame#LyricRowSelected {{
    background-color: #232529;
    border: 1px solid #34363D;
    border-radius: 12px;
}}
QWidget#LyricListPage QFrame#LyricRowSelected:hover {{
    background-color: #232529;
    border: 1px solid #34363D;
}}
QWidget#LyricListPage QLabel#LyricRowTitle {{
    background: transparent;
    border: none;
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
}}
QWidget#LyricListPage QLabel#LyricRowDate {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 11px;
    font-weight: 500;
}}
QWidget#LyricListPage QLabel#LyricMetaSeparator {{
    background: transparent;
    border: none;
    color: #6E727A;
    font-size: 10px;
    font-weight: 500;
}}
QWidget#LyricListPage QLabel#LyricRowPreview {{
    background: transparent;
    border: none;
    color: #8E939E;
    font-size: 12px;
    font-weight: 500;
}}
QWidget#LyricListPage QLabel#MetaPill {{
    background-color: #232529;
    border: none;
    color: #E4E5E7;
    border-radius: 9px;
    padding: 4px 10px;
    font-family: 'Consolas', 'JetBrains Mono', 'Cascadia Mono', monospace;
    font-size: 11px;
    font-weight: 600;
}}
QWidget#LyricListPage QFrame#LyricRow:hover QLabel#MetaPill,
QWidget#LyricListPage QFrame#LyricRowSelected QLabel#MetaPill {{
    background-color: #2D2F36;
}}
QWidget#LyricListPage QLabel#StatusDraft {{
    color: #8E939E;
}}
QWidget#LyricListPage QPushButton#RowMenuBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    color: #8E939E;
}}
QWidget#LyricListPage QPushButton#RowMenuBtn:hover {{
    background-color: #34363D;
    border-color: #34363D;
    color: #FFFFFF;
}}
QWidget#LyricListPage QPushButton#RowMenuBtn:focus {{
    border-color: #34363D;
}}
QScrollBar:vertical {{
    width: {scrollbar_width};
    min-width: {scrollbar_width};
    max-width: {scrollbar_width};
}}
QScrollBar:horizontal {{
    min-height: 0px;
    max-height: 0px;
}}
"""


DEFAULT_STUDIO_SETTINGS = {
    "font_family": "SF Pro",
    "font_size": 15,
    "font_bold": True,
    "word_wrap": True,
    "show_gutter": True,
    "flow_warn_threshold": 6,
    "rhyme_window": 4,
    "rhyme_granularity": "syllable",
    "debounce_ms": 200,
    "highlight_rhymes": True,
    "highlight_near_rhymes": True,
    "analysis_multisyllabic": True,
    "highlight_wordplay": True,
    "default_rhyme_tab": "ALL",
    "autosave_seconds": 0,
    "auto_lock_minutes": 0,
    "default_volume": 80,
    "show_scrollbars": True,
}

SF_PRO_FONT_SOURCES = [
    (
        "SF-Pro-Display-Regular.otf",
        "https://raw.githubusercontent.com/sahibjotsaggu/San-Francisco-Pro-Fonts/master/SF-Pro-Display-Regular.otf",
    ),
    (
        "SF-Pro-Display-Bold.otf",
        "https://raw.githubusercontent.com/sahibjotsaggu/San-Francisco-Pro-Fonts/master/SF-Pro-Display-Bold.otf",
    ),
    (
        "SF-Pro-Text-Regular.otf",
        "https://raw.githubusercontent.com/sahibjotsaggu/San-Francisco-Pro-Fonts/master/SF-Pro-Text-Regular.otf",
    ),
]

SYMBOL_FONT_BLACKLIST = {
    "wingdings", "wingdings 2", "wingdings 3", "webdings", "symbol",
    "marlett", "ms outlook", "mt extra", "bookshelf symbol 7",
    "segoe mdl2 assets", "segoe fluent icons", "hololens mdl2 assets",
}


# =====================================================================
# CUSTOM UI TOOLTIPS
# A native QToolTip is an OS tooltip window: it keeps the default Windows
# tooltip frame/shadow and picks up the global QWidget style rule, so it
# never matches the studio design. NocturneTooltip replaces it with a fully
# custom popup (rounded pill, accent border, soft shadow) shown from an
# application-level event filter instead of the native tooltip.
# =====================================================================
TOOLTIP_RADIUS = 8
TOOLTIP_PAD_H = 12
TOOLTIP_PAD_V = 9
TOOLTIP_SHADOW = 12
TOOLTIP_MAX_TEXT_WIDTH = 460


class NocturneTooltip(QWidget):
    """Frameless rounded tooltip panel that fits the Nocturne UI design."""

    def __init__(self, parent=None):
        super().__init__(parent, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        # Deflect the global `QWidget { background: ... }` rule from this window.
        self.setStyleSheet("background: transparent; border: none;")

        self._bg = QColor("#232529")
        self._border = QColor("#232529")
        self._fg = QColor("#F4F4F7")

        self._label = QLabel(self)
        self._label.setObjectName("NocturneTooltipText")
        self._label.setTextFormat(Qt.AutoText)
        self._label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._apply_label_style()

    def _apply_label_style(self):
        self._label.setStyleSheet(
            "QLabel#NocturneTooltipText {"
            " background: transparent; border: none;"
            " font-size: 13px; font-weight: 500;"
            f" color: {self._fg.name()};"
            "}"
        )

    def show_text(self, text: str):
        """Size the panel to its text (wrapping very long single lines)."""
        self._label.setWordWrap(False)
        self._label.setMinimumWidth(0)
        self._label.setMaximumWidth(16777215)
        self._label.setMinimumHeight(0)
        self._label.setMaximumHeight(16777215)
        self._label.setText(text)
        self._label.adjustSize()
        if self._label.width() > TOOLTIP_MAX_TEXT_WIDTH:
            self._label.setWordWrap(True)
            self._label.setFixedWidth(TOOLTIP_MAX_TEXT_WIDTH)
            self._label.setFixedHeight(
                max(1, self._label.heightForWidth(TOOLTIP_MAX_TEXT_WIDTH))
            )
        self._label.move(TOOLTIP_SHADOW + TOOLTIP_PAD_H, TOOLTIP_SHADOW + TOOLTIP_PAD_V)
        self.resize(
            self._label.width() + 2 * (TOOLTIP_SHADOW + TOOLTIP_PAD_H),
            self._label.height() + 2 * (TOOLTIP_SHADOW + TOOLTIP_PAD_V),
        )

    def place_near(self, global_pos: QPoint):
        """Park the panel below-right of the cursor, flipped to stay on screen."""
        screen = QApplication.screenAt(global_pos) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        x = global_pos.x() + 18
        y = global_pos.y() + 26
        if x + self.width() > avail.right() - 8:
            x = global_pos.x() - self.width() - 18
        if y + self.height() > avail.bottom() - 8:
            y = global_pos.y() - self.height() - 26
        x = max(avail.left() + 8, min(x, avail.right() - self.width() - 8))
        y = max(avail.top() + 8, min(y, avail.bottom() - self.height() - 8))
        self.move(x, y)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pill = QRectF(self.rect()).adjusted(
            TOOLTIP_SHADOW, TOOLTIP_SHADOW, -TOOLTIP_SHADOW, -TOOLTIP_SHADOW
        )
        # Soft drop shadow: stacked translucent rounded rects fading outwards.
        shadow = pill.translated(0, 3)
        painter.setPen(Qt.NoPen)
        for step in range(TOOLTIP_SHADOW, 0, -1):
            painter.setBrush(QColor(0, 0, 0, 9))
            painter.drawRoundedRect(
                shadow.adjusted(-step, -step, step, step),
                TOOLTIP_RADIUS + step,
                TOOLTIP_RADIUS + step,
            )
        painter.setBrush(self._bg)
        painter.setPen(QPen(self._border, 1.0))
        painter.drawRoundedRect(pill, TOOLTIP_RADIUS, TOOLTIP_RADIUS)
        painter.end()


class NocturneTooltipController(QObject):
    """Shows NocturneTooltip in place of the native tooltip for every widget."""

    _instance = None

    @classmethod
    def instance(cls, app=None):
        if cls._instance is None:
            cls._instance = cls(app or QApplication.instance())
        return cls._instance

    def __init__(self, app):
        super().__init__(app)
        self.tip = NocturneTooltip()
        self._text = ""
        self._watch = QTimer(self)
        self._watch.setInterval(90)
        self._watch.timeout.connect(self._on_watch)
        # A click dismisses the tip on press, but Qt can still deliver a
        # queued ToolTip event after the release, when mouseButtons() is
        # already NoButton. Without this short guard the controller would
        # mistake that event for a fresh hover and flash the tip back over
        # the lyric canvas.
        self._suppress_root = None
        self._suppress_until = 0.0

    def hide(self):
        self._text = ""
        self._watch.stop()
        self.tip.hide()

    def show_tip(self, text: str, global_pos: QPoint):
        self._text = text
        self.tip.show_text(text)
        self.tip.place_near(global_pos)
        self.tip.show()
        self.tip.raise_()
        self._watch.start()

    def suppress_for(self, root, milliseconds: int = 350):
        """Ignore tooltip events on ``root`` for a moment after a click."""
        self._suppress_root = root
        self._suppress_until = time.monotonic() + max(0, milliseconds) / 1000.0
        self.hide()

    def _is_suppressed(self, widget) -> bool:
        if time.monotonic() >= self._suppress_until:
            self._suppress_root = None
            return False
        if self._suppress_root is None or not isinstance(widget, QWidget):
            return False
        probe = widget
        while probe is not None:
            if probe is self._suppress_root:
                return True
            probe = probe.parentWidget()
        return False

    @staticmethod
    def effective_tooltip(widget):
        while widget is not None:
            tip = widget.toolTip()
            if tip:
                return tip
            widget = widget.parentWidget()
        return ""

    def _on_watch(self):
        """Dismiss like a native tooltip once the cursor leaves its owner."""
        if not self.tip.isVisible():
            self._watch.stop()
            return
        under = QApplication.widgetAt(QCursor.pos())
        if self.effective_tooltip(under) != self._text:
            self.hide()

    def eventFilter(self, obj, event):
        etype = event.type()
        if etype == QEvent.ToolTip:
            if self._is_suppressed(obj):
                self.hide()
                return True
            if isinstance(obj, QWidget) and QApplication.mouseButtons() == Qt.NoButton:
                if hasattr(event, "globalPosition"):
                    pos = event.globalPosition().toPoint()
                else:
                    pos = event.globalPos()
                text = self.effective_tooltip(obj)
                if text:
                    self.show_tip(text, pos)
                else:
                    self.hide()
            else:
                self.hide()
            return True  # never let the native Windows tooltip appear
        if self._text and etype in (
            QEvent.MouseButtonPress, QEvent.MouseButtonDblClick,
            QEvent.KeyPress, QEvent.Wheel, QEvent.WindowDeactivate,
            QEvent.ApplicationDeactivate, QEvent.Hide, QEvent.Close,
        ):
            self.hide()
        return False


def install_nocturne_tooltips(app: QApplication):
    """Route every tooltip through the custom Nocturne tooltip."""
    controller = NocturneTooltipController.instance(app)
    app.installEventFilter(controller)
    return controller


def hide_nocturne_tooltip():
    controller = NocturneTooltipController._instance
    if controller is not None:
        controller.hide()

def suppress_nocturne_tooltips(widget, milliseconds: int = 350):
    """Keep tooltips off ``widget`` while a click/selection settles."""
    controller = NocturneTooltipController._instance
    if controller is not None:
        controller.suppress_for(widget, milliseconds)


# =====================================================================
# STYLED MESSAGE BOXES
# A native QMessageBox keeps the default Windows frame and controls, so it
# never matches the studio design. NocturneMessageBox mirrors the
# QMessageBox API (static helpers plus setText/addButton/clickedButton)
# inside a frameless, studio-styled card.
# =====================================================================
def _msgbox_icon_svg(kind: str) -> str:
    """Monochrome vector chip for the message kind (design rule: SVG, no emoji)."""
    stroke, chip, hair = {
        "info": ("#A8A2CE", "#1B1C21", "#232529"),
        "question": ("#A8A2CE", "#1B1C21", "#232529"),
        "warning": ("#D9A441", "#211D14", "#2E2A20"),
        "critical": ("#D87986", "#241A1D", "#332428"),
    }.get(kind, ("#A8A2CE", "#1B1C21", "#232529"))
    glyphs = {
        "info": (
            '<circle cx="12" cy="7.9" r="1.05" fill="{c}" stroke="none"/>'
            '<path d="M12 11.2v5.4"/>'
        ),
        "question": (
            '<path d="M9.6 10.2a2.5 2.5 0 1 1 3.1 2.4c-.8.3-1.1.9-1.1 1.6v.5"/>'
            '<circle cx="12" cy="16.5" r="1.05" fill="{c}" stroke="none"/>'
        ),
        "warning": (
            '<path d="M12 7.9v5.3"/>'
            '<circle cx="12" cy="16.5" r="1.05" fill="{c}" stroke="none"/>'
        ),
        "critical": (
            '<path d="M9.3 9.3 14.7 14.7M14.7 9.3 9.3 14.7"/>'
        ),
    }
    glyph = glyphs.get(kind, glyphs["info"]).format(c=stroke)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="38" height="38" viewBox="0 0 38 38">'
        f'<rect x="0.5" y="0.5" width="37" height="37" rx="8.5" fill="{chip}" stroke="{hair}" stroke-width="1"/>'
        f'<g transform="translate(7 7)" fill="none" stroke="{stroke}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="8.2"/>'
        f'{glyph}</g></svg>'
    )


def _msgbox_icon_pixmap(kind: str) -> QPixmap:
    pm = QPixmap(76, 76)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    QSvgRenderer(QByteArray(_msgbox_icon_svg(kind).encode("utf-8"))).render(painter, QRectF(0, 0, 76, 76))
    painter.end()
    pm.setDevicePixelRatio(2.0)
    return pm


_MSGBOX_QSS = """
QFrame#MsgBoxCard {
    background: #16171A; border: 1px solid #232529; border-radius: 10px;
}
QFrame#MsgBoxHeader { background: transparent; border: none; }
QLabel#MsgBoxTitle {
    color: #F4F4F7; font-size: 13px; font-weight: 600;
    letter-spacing: 0px; background: transparent;
}
QLabel#MsgBoxText {
    color: #F4F4F7; font-size: 13px; line-height: 1.45;
    letter-spacing: 0px; background: transparent;
}
QLabel#MsgBoxInfo {
    color: #8E939E; font-size: 12px; line-height: 1.45;
    letter-spacing: 0px; background: transparent;
}
QLabel#MsgBoxIcon { background: transparent; border: none; }
QFrame#MsgBoxHairline { background: #232529; border: none; max-height: 1px; }
QPushButton#MsgBoxCloseBtn {
    background: transparent; border: none; border-radius: 8px;
    color: #8E939E; font-size: 16px; min-width: 30px; min-height: 30px; padding: 0px;
}
QPushButton#MsgBoxCloseBtn:hover { background: #232529; color: #FFFFFF; }
QPushButton#MsgBoxCloseBtn:focus { background: #232529; color: #FFFFFF; }
QPushButton#MsgBoxPrimaryBtn {
    background: #A8A2CE; color: #0E0E13; border: 1px solid transparent;
    border-radius: 8px; padding: 7px 16px; min-height: 20px;
    font-size: 13px; font-weight: 700; letter-spacing: 0px;
}
QPushButton#MsgBoxPrimaryBtn:hover { background: #C9C4E8; }
QPushButton#MsgBoxPrimaryBtn:pressed { background: #8C86B4; }
QPushButton#MsgBoxPrimaryBtn:focus { border-color: #5B5478; }
QPushButton#MsgBoxOutlineBtn {
    background: #1B1C21; color: #F4F4F7; border: 1px solid #232529;
    border-radius: 8px; padding: 7px 16px; min-height: 20px;
    font-size: 13px; font-weight: 600; letter-spacing: 0px;
}
QPushButton#MsgBoxOutlineBtn:hover { background: #232529; border-color: #34363D; color: #FFFFFF; }
QPushButton#MsgBoxOutlineBtn:pressed { background: #16171A; }
QPushButton#MsgBoxOutlineBtn:focus { border-color: #A8A2CE; }
QPushButton#MsgBoxDangerBtn {
    background: transparent; color: #D87986; border: 1px solid #232529;
    border-radius: 8px; padding: 7px 16px; min-height: 20px;
    font-size: 13px; font-weight: 600; letter-spacing: 0px;
}
QPushButton#MsgBoxDangerBtn:hover { background: #2A1D22; color: #F0A1AC; }
QPushButton#MsgBoxDangerBtn:pressed { background: #16171A; }
QPushButton#MsgBoxDangerBtn:focus { border-color: #D87986; }
QPushButton#MsgBoxPrimaryBtn:disabled, QPushButton#MsgBoxOutlineBtn:disabled,
QPushButton#MsgBoxDangerBtn:disabled {
    background: #141519; color: #6E727A; border: 1px solid #232529;
}
"""


class _DialogDragHeader(QFrame):
    """Draggable title row for frameless studio dialogs."""

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._drag = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self._dialog.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self._drag is not None:
            self._dialog.move(event.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)


class NocturneMessageBox(QDialog):
    """Frameless, studio-styled drop-in replacement for QMessageBox."""

    _STD_TEXT = {
        QMessageBox.Ok: "OK", QMessageBox.Save: "Save", QMessageBox.SaveAll: "Save All",
        QMessageBox.Open: "Open", QMessageBox.Yes: "Yes", QMessageBox.YesToAll: "Yes to All",
        QMessageBox.No: "No", QMessageBox.NoToAll: "No to All", QMessageBox.Abort: "Abort",
        QMessageBox.Retry: "Retry", QMessageBox.Ignore: "Ignore", QMessageBox.Close: "Close",
        QMessageBox.Cancel: "Cancel", QMessageBox.Discard: "Discard", QMessageBox.Help: "Help",
        QMessageBox.Apply: "Apply", QMessageBox.Reset: "Reset",
        QMessageBox.RestoreDefaults: "Restore Defaults",
    }
    _STD_ORDER = (
        QMessageBox.Ok, QMessageBox.Yes, QMessageBox.No, QMessageBox.YesToAll,
        QMessageBox.NoToAll, QMessageBox.Retry, QMessageBox.Ignore, QMessageBox.Abort,
        QMessageBox.Apply, QMessageBox.Save, QMessageBox.SaveAll, QMessageBox.Open,
        QMessageBox.Help, QMessageBox.Reset, QMessageBox.RestoreDefaults,
        QMessageBox.Discard, QMessageBox.Close, QMessageBox.Cancel,
    )
    _ACCEPT_STD = {
        QMessageBox.Ok, QMessageBox.Yes, QMessageBox.YesToAll, QMessageBox.Retry,
        QMessageBox.Abort, QMessageBox.Apply, QMessageBox.Save, QMessageBox.SaveAll,
        QMessageBox.Open,
    }
    _KIND_BY_ICON = {
        QMessageBox.Information: "info", QMessageBox.Question: "question",
        QMessageBox.Warning: "warning", QMessageBox.Critical: "critical",
        QMessageBox.NoIcon: "none",
    }

    def __init__(self, parent=None, icon="info", title="", text="", informative="",
                 buttons=QMessageBox.NoButton, default_button=None):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("NocturneMessageBox")
        self._clicked = None
        self._result = 0
        self._rows = []  # (button, standard_code, role)
        self._escape_btn = None
        self._default_btn = None
        self._explicit_default = default_button
        self._icon_kind = "info"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._card = QFrame()
        self._card.setObjectName("MsgBoxCard")
        outer.addWidget(self._card)
        root = QVBoxLayout(self._card)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._header = _DialogDragHeader(self)
        self._header.setObjectName("MsgBoxHeader")
        self._header.setFixedHeight(42)
        head = QHBoxLayout(self._header)
        head.setContentsMargins(20, 0, 8, 0)
        self._title_lbl = QLabel(title)
        self._title_lbl.setObjectName("MsgBoxTitle")
        head.addWidget(self._title_lbl)
        head.addStretch(1)
        self._close_btn = QPushButton("×")
        self._close_btn.setObjectName("MsgBoxCloseBtn")
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setAutoDefault(False)
        self._close_btn.setDefault(False)
        self._close_btn.setToolTip("Close")
        self._close_btn.setAccessibleName("Close message")
        self._close_btn.clicked.connect(self._escape_click)
        head.addWidget(self._close_btn)
        root.addWidget(self._header)

        body = QGridLayout()
        body.setContentsMargins(20, 8, 20, 18)
        body.setHorizontalSpacing(14)
        body.setVerticalSpacing(6)
        body.setColumnStretch(1, 1)
        self._icon_lbl = QLabel()
        self._icon_lbl.setObjectName("MsgBoxIcon")
        self._icon_lbl.setFixedSize(38, 38)
        # The chip anchors to the message row only and centres against its
        # text, so it stays aligned for single- and multi-line messages.
        body.addWidget(self._icon_lbl, 0, 0, Qt.AlignVCenter)
        self._text_lbl = QLabel(text)
        self._text_lbl.setObjectName("MsgBoxText")
        self._text_lbl.setWordWrap(True)
        body.addWidget(self._text_lbl, 0, 1)
        self._info_lbl = QLabel(informative)
        self._info_lbl.setObjectName("MsgBoxInfo")
        self._info_lbl.setWordWrap(True)
        body.addWidget(self._info_lbl, 1, 1)
        self._body_grid = body
        root.addLayout(body)

        hairline = QFrame()
        hairline.setObjectName("MsgBoxHairline")
        hairline.setFixedHeight(1)
        root.addWidget(hairline)

        self._footer = QHBoxLayout()
        self._footer.setContentsMargins(20, 12, 20, 14)
        self._footer.setSpacing(8)
        self._footer.addStretch(1)
        root.addLayout(self._footer)

        self.setStyleSheet(_MSGBOX_QSS)
        self.setIcon(icon)
        if buttons != QMessageBox.NoButton:
            for flag in self._STD_ORDER:
                if buttons & flag:
                    self.addButton(flag)
        self._resolve_defaults()

    # ---- QMessageBox-compatible instance API -------------------------
    def setWindowTitle(self, title):
        super().setWindowTitle(title)
        self._title_lbl.setText(title)

    def setText(self, text):
        self._text_lbl.setText(text)

    def setInformativeText(self, text):
        self._info_lbl.setText(text)

    def setIcon(self, icon):
        kind = self._KIND_BY_ICON.get(icon, icon if isinstance(icon, str) else "info")
        self._icon_kind = kind
        if kind == "none":
            self._icon_lbl.hide()
        else:
            self._icon_lbl.setPixmap(_msgbox_icon_pixmap(kind))
            self._icon_lbl.show()

    def addButton(self, arg, role=None):
        standard = None
        if isinstance(arg, str):
            # Labels come in as literal text; keep "&" visible instead of
            # letting Qt turn it into a hidden keyboard mnemonic.
            text = re.sub(r'&(?![&])', '&&', arg)
            if role is None:
                role = QMessageBox.ActionRole
        else:
            standard = arg
            text = self._STD_TEXT.get(arg, "OK")
            if role is None:
                if standard in self._ACCEPT_STD:
                    role = QMessageBox.AcceptRole
                elif standard in (QMessageBox.Cancel, QMessageBox.No, QMessageBox.NoToAll, QMessageBox.Close):
                    role = QMessageBox.RejectRole
                else:
                    role = QMessageBox.ActionRole
        btn = QPushButton(text)
        btn.setAutoDefault(False)
        btn.setDefault(False)
        btn.setCursor(Qt.PointingHandCursor)
        if role == QMessageBox.DestructiveRole:
            btn.setObjectName("MsgBoxDangerBtn")
        elif role in (QMessageBox.AcceptRole, QMessageBox.YesRole):
            btn.setObjectName("MsgBoxPrimaryBtn")
        else:
            btn.setObjectName("MsgBoxOutlineBtn")
        self._footer.addWidget(btn)
        self._rows.append((btn, standard, role))
        btn.clicked.connect(lambda _checked=False, b=btn: self._finish_button(b))
        return btn

    def clickedButton(self):
        return self._clicked

    # ---- behaviour ---------------------------------------------------
    def _resolve_defaults(self):
        for btn, standard, _role in self._rows:
            if standard is not None and standard == self._explicit_default:
                self._default_btn = btn
        if self._default_btn is None:
            for btn, _standard, role in self._rows:
                if role in (QMessageBox.AcceptRole, QMessageBox.YesRole):
                    self._default_btn = btn
                    break
        if self._default_btn is None and self._rows:
            self._default_btn = self._rows[0][0]
        for wanted in (QMessageBox.Cancel, QMessageBox.No, QMessageBox.NoToAll, QMessageBox.Close):
            for btn, standard, _role in self._rows:
                if standard == wanted:
                    self._escape_btn = btn
                    break
            if self._escape_btn is not None:
                break
        if self._escape_btn is None:
            for btn, _standard, role in self._rows:
                if role in (QMessageBox.RejectRole, QMessageBox.NoRole):
                    self._escape_btn = btn
                    break
        if self._escape_btn is None and self._rows:
            self._escape_btn = self._rows[-1][0]

    def _finish_button(self, btn):
        self._clicked = btn
        for row_btn, standard, role in self._rows:
            if row_btn is btn:
                if standard is not None:
                    self._result = int(standard)
                elif role in (QMessageBox.AcceptRole, QMessageBox.YesRole, QMessageBox.ActionRole):
                    self._result = QDialog.Accepted
                else:
                    self._result = QDialog.Rejected
                break
        self.done(self._result)

    def _escape_click(self):
        if self._escape_btn is not None:
            self._finish_button(self._escape_btn)
        else:
            self.reject()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self._default_btn is not None:
            self._finish_button(self._default_btn)
            return
        if event.key() == Qt.Key_Escape:
            self._escape_click()
            return
        super().keyPressEvent(event)

    def showEvent(self, event):
        self._finalize_size()
        super().showEvent(event)

    def _finalize_size(self):
        msg_on = bool(self._text_lbl.text())
        info_on = bool(self._info_lbl.text())
        self._text_lbl.setVisible(msg_on)
        self._info_lbl.setVisible(info_on)
        # Icon follows the message; fall back to the informative row when
        # there is no message text.
        icon_row = 0 if msg_on else 1
        self._body_grid.removeWidget(self._icon_lbl)
        self._body_grid.addWidget(self._icon_lbl, icon_row, 0, Qt.AlignVCenter)
        for lbl in (self._text_lbl, self._info_lbl):
            lbl.setWordWrap(False)
            lbl.setMaximumWidth(16777215)
            lbl.adjustSize()
        natural = max(self._text_lbl.width(), self._info_lbl.width(), 0)
        icon_w = 38 + 14 if self._icon_kind != "none" else 0
        width = max(400, min(520, 40 + icon_w + natural))
        max_lbl = width - 40 - icon_w - 2
        for lbl in (self._text_lbl, self._info_lbl):
            lbl.setWordWrap(True)
            lbl.setMaximumWidth(max_lbl)
        self.setFixedWidth(width)

    # ---- QMessageBox-compatible static API ---------------------------
    @staticmethod
    def _ask(kind, parent, title, text, buttons, default_button):
        box = NocturneMessageBox(
            parent, icon=kind, title=title, text=text,
            buttons=buttons, default_button=default_button,
        )
        box.exec()
        return box._result

    @staticmethod
    def information(parent, title, text, buttons=QMessageBox.Ok, default_button=None):
        return NocturneMessageBox._ask("info", parent, title, text, buttons, default_button)

    @staticmethod
    def question(parent, title, text, buttons=QMessageBox.Yes | QMessageBox.No, default_button=None):
        return NocturneMessageBox._ask("question", parent, title, text, buttons, default_button)

    @staticmethod
    def warning(parent, title, text, buttons=QMessageBox.Ok, default_button=None):
        return NocturneMessageBox._ask("warning", parent, title, text, buttons, default_button)

    @staticmethod
    def critical(parent, title, text, buttons=QMessageBox.Ok, default_button=None):
        return NocturneMessageBox._ask("critical", parent, title, text, buttons, default_button)


# =====================================================================
# BUNDLED "SF PRO" FONT LOADER & CLEAN FONT FILTER
# =====================================================================
def get_fonts_directory() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, "fonts")
        if os.path.exists(bundled):
            return bundled
    base = os.path.dirname(os.path.abspath(__file__))
    fdir = os.path.join(base, "fonts")
    os.makedirs(fdir, exist_ok=True)
    return fdir


def register_local_fonts() -> list[str]:
    """Loads all .ttf/.otf fonts from ./fonts/ into QFontDatabase and maps 'SF Pro'."""
    fdir = get_fonts_directory()
    loaded_families = []
    if os.path.exists(fdir):
        for fname in sorted(os.listdir(fdir)):
            if fname.lower().endswith((".ttf", ".otf")):
                fpath = os.path.join(fdir, fname)
                fid = QFontDatabase.addApplicationFont(fpath)
                if fid != -1:
                    loaded_families.extend(QFontDatabase.applicationFontFamilies(fid))

    primary_ui_family = "SF Pro Display" if "SF Pro Display" in loaded_families else (
        loaded_families[0] if loaded_families else "SF Pro Display"
    )
    for alias in ("SF-Pro-Display-Regular", "SF Pro", "SF Pro Display"):
        QFont.insertSubstitutions(
            alias,
            [primary_ui_family, "SF Pro Display", "SF Pro Text", "San Francisco", "Segoe UI", "Inter", "Arial"],
        )
    return sorted(list(set(loaded_families)))


class SFProProvisionWorker(QThread):
    fonts_installed = Signal()

    def run(self):
        fdir = get_fonts_directory()
        downloaded_any = False
        for filename, url in SF_PRO_FONT_SOURCES:
            dest = os.path.join(fdir, filename)
            if os.path.exists(dest) and os.path.getsize(dest) > 10000:
                continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "NOCTURNE-Lyricist-DAW/1.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    data = resp.read()
                if len(data) > 10000:
                    with open(dest, "wb") as wf:
                        wf.write(data)
                    downloaded_any = True
            except Exception:
                pass
        if downloaded_any:
            self.fonts_installed.emit()


def get_all_available_fonts() -> list[str]:
    """Returns 'SF Pro' + all valid Latin-capable fonts (filtering out broken symbol fonts & fonts missing '&')."""
    from PySide6.QtGui import QFontMetrics
    valid_fonts = {"SF Pro"}
    for fam in QFontDatabase.families():
        low = fam.strip().lower()
        if not low or low.startswith("@") or low in SYMBOL_FONT_BLACKLIST:
            continue
        systems = QFontDatabase.writingSystems(fam)
        if systems and systems == [QFontDatabase.Symbol]:
            continue
        if fam != "SF Pro":
            qfm = QFontMetrics(safe_qfont(fam, 12))
            if not (qfm.inFont("A") and qfm.inFont("a") and qfm.inFont("&")):
                continue
        valid_fonts.add(fam)

    sf_priority = [f for f in ["SF Pro", "SF Pro Display", "SF Pro Text"] if f in valid_fonts]
    others = sorted([f for f in valid_fonts if f not in sf_priority], key=lambda s: s.lower())
    return sf_priority + others


# =====================================================================
# INTERACTIVE CIRCULAR PERCENTAGE GAUGE & RATE MY LYRICS UI
# =====================================================================
class RatingRingWidget(QWidget):
    """Custom QPainter circular progress ring with animated percentage sweep."""

    clicked = Signal()

    def __init__(self, size: int = 82):
        super().__init__()
        self.setFixedSize(size, size)
        self.current_val = 0.0
        self.target_val = 0.0
        self.ring_color = QColor("#A8A2CE")
        self.idle = False
        self._idle_hover = False
        self._clickable = False
        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(16)
        self.anim_timer.timeout.connect(self._step_animation)

    def set_score(self, score: int, hex_color: str = "#A8A2CE", animate: bool = True):
        self.idle = False
        self._idle_hover = False
        self.target_val = max(0.0, min(100.0, float(score)))
        self.ring_color = QColor(hex_color)
        if not animate:
            self.current_val = self.target_val
            self.update()
            return
        self.current_val = 0.0
        self.anim_timer.start()

    def set_idle(self, idle: bool = True):
        """Neutral ring: a dash instead of 0% and no accent sweep."""
        idle = bool(idle)
        if idle:
            self.anim_timer.stop()
            self.current_val = 0.0
            self.target_val = 0.0
        if idle != self.idle:
            self._idle_hover = False
        self.idle = idle
        self.update()

    def set_clickable(self, clickable: bool):
        """Pointer cursor + soft hover highlight while the gauge is actionable."""
        self._clickable = bool(clickable)
        if not self._clickable:
            self._idle_hover = False
        self.setCursor(Qt.PointingHandCursor if self._clickable else Qt.ArrowCursor)
        self.update()

    def enterEvent(self, event):
        if self.idle and self._clickable:
            self._idle_hover = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._idle_hover:
            self._idle_hover = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self.idle and self._clickable and event.button() == Qt.LeftButton:
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self.idle and self._clickable and event.button() == Qt.LeftButton:
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _step_animation(self):
        diff = self.target_val - self.current_val
        if abs(diff) < 0.6:
            self.current_val = self.target_val
            self.anim_timer.stop()
        else:
            self.current_val += max(1.2, diff * 0.16)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        margin = max(5.0, w * 0.045)
        rect = QRectF(margin, margin, w - 2 * margin, h - 2 * margin)
        stroke = max(6.0, min(11.0, w * 0.078))

        if self.idle:
            if self._idle_hover:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#1B1C21"))
                p.drawEllipse(rect.adjusted(2, 2, -2, -2))
            p.setPen(QPen(QColor("#232529"), 1.4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 0, 360 * 16)
            p.setPen(QColor("#B9BBBF" if self._idle_hover else "#6E727A"))
            p.setFont(safe_qfont("SF Pro Display", max(14, int(w * 0.24)), bold=False))
            p.drawText(rect, Qt.AlignCenter, "\u2014")
            return

        p.setPen(QPen(QColor("#232529"), stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 0, 360 * 16)

        if self.current_val > 0:
            # Clockwise from 12 o'clock, flat fill, no glow or shadow.
            span_angle = int(-(self.current_val / 100.0) * 360 * 16)
            p.setPen(QPen(self.ring_color, stroke, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, span_angle)

        p.setPen(QColor("#F4F5F8"))
        num_font = safe_qfont("SF Pro Display", max(14, int(w * 0.272)), bold=False)
        num_font.setWeight(QFont.Weight.Light)
        try:
            num_font.setFeature(QFont.Tag("tnum"), 1)
        except Exception:
            pass
        p.setFont(num_font)
        p.drawText(rect, Qt.AlignCenter, f"{round(self.current_val)}%")


class LyricCleanupDialog(QDialog):
    """Preview-first formatter for messy lyric drafts."""

    def __init__(self, parent, text: str):
        super().__init__(parent)
        self.original_text = text
        self.cleaned_text = text
        self.setWindowTitle("Clean Up Lyrics // Nocturne")
        self.setWindowIcon(get_nocturne_app_icon())
        self.resize(900, 700)
        self.setMinimumSize(740, 580)
        self._build_ui()
        self._refresh_preview()

    @staticmethod
    def _plural(n: int, singular: str, plural: str | None = None) -> str:
        word = singular if n == 1 else (plural or f"{singular}s")
        return f"{n} {word}"

    @staticmethod
    def _line_count(text: str) -> int:
        return len(text.splitlines()) if text else 0

    def _build_ui(self):
        t = OBSIDIAN_PAGE_PALETTE
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {t["bg_base"]};
            }}
            QLabel#SectionHeader {{
                background: transparent;
            }}
            QLabel#CleanupTitle {{
                color: #F4F4F7;
                font-size: 20px;
                font-weight: 900;
                background: transparent;
            }}
            QLabel#CleanupSubtitle {{
                color: #8E939E;
                font-size: 11px;
                background: transparent;
            }}
            QFrame#CleanupHero {{
                background-color: {t["bg_surface"]};
                border: 1px solid {t["accent_border"]};
                border-radius: 12px;
            }}
            QFrame#CleanupOptions {{
                background-color: {t["bg_surface"]};
                border: 1px solid {t["border"]};
                border-radius: 10px;
            }}
            QLabel#CleanupSummary {{
                color: #F4F4F7;
                font-size: 12px;
                font-weight: 800;
                background: transparent;
            }}
            QLabel#CleanupDetail {{
                color: #8E939E;
                font-size: 11px;
                background: transparent;
            }}
            QLabel#CleanupPreviewHeader {{
                color: #8E939E;
                font-size: 10px;
                font-weight: 800;
                letter-spacing: 0.05em;
                background: transparent;
            }}
            QLabel#CleanupNewHeader {{
                color: #F4F4F7;
                font-size: 10px;
                font-weight: 800;
                letter-spacing: 0.05em;
                background: transparent;
            }}
            QLabel#CleanupLineCount {{
                color: #8E939E;
                font-size: 10px;
                background: transparent;
            }}
            QCheckBox {{
                color: #8E939E;
                font-size: 11px;
                spacing: 7px;
                background: transparent;
            }}
            QCheckBox::indicator {{
                width: 14px;
                height: 14px;
                border: 1px solid {t["border"]};
                border-radius: 3px;
                background-color: {t["bg_base"]};
            }}
            QCheckBox::indicator:checked {{
                background-color: {t["accent"]};
                border-color: {t["accent_hover"]};
            }}
            QPlainTextEdit#CleanupPreview {{
                background-color: {t["bg_base"]};
                border: 1px solid {t["border"]};
                border-radius: 8px;
                color: #E4E5E7;
                padding: 8px;
                selection-background-color: {t["accent"]};
                selection-color: #FFFFFF;
            }}
            QPushButton {{
                border-radius: 7px;
                padding: 6px 14px;
                font-size: 11px;
                font-weight: 700;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        hero = QFrame()
        hero.setObjectName("CleanupHero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(16, 12, 16, 12)
        hero_layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("Clean Up Lyrics")
        title.setObjectName("CleanupTitle")
        subtitle = QLabel("Fix capitals, punctuation & song structure — preview everything before it touches your draft.")
        subtitle.setObjectName("CleanupSubtitle")
        subtitle.setWordWrap(True)
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        hero_layout.addLayout(title_col, 1)

        self.summary_lbl = QLabel("READY")
        self.summary_lbl.setObjectName("CleanupSummary")
        self.summary_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hero_layout.addWidget(self.summary_lbl)

        layout.addWidget(hero)

        options = QFrame()
        options.setObjectName("CleanupOptions")
        options_layout = QVBoxLayout(options)
        options_layout.setContentsMargins(14, 10, 14, 12)
        options_layout.setSpacing(7)

        options_title = QLabel("CLEAN-UP RULES", objectName="SectionHeader")
        options_title.setFixedHeight(16)
        options_layout.addWidget(options_title)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(6)

        self.cb_capitalize = QCheckBox("Capitalize line starts")
        self.cb_capitalize.setChecked(True)
        self.cb_capitalize.setToolTip("Capitalizes the first letter of each lyric line; the rest of the word stays untouched.")
        self.cb_punctuation = QCheckBox("Remove commas and full stops")
        self.cb_punctuation.setChecked(True)
        self.cb_punctuation.setToolTip("Keeps apostrophes, question marks and exclamation marks.")
        self.cb_structure = QCheckBox("Add / tidy song structure")
        self.cb_structure.setChecked(True)
        self.cb_structure.setToolTip("Adds [Verse] / [Chorus] headings when none exist, and tidies simple bare headers.")
        self.cb_spacing = QCheckBox("Tidy spacing and blank lines")
        self.cb_spacing.setChecked(True)
        self.cb_spacing.setToolTip("Collapses extra blank lines and removes stray spaces.")

        grid.addWidget(self.cb_capitalize, 0, 0)
        grid.addWidget(self.cb_punctuation, 0, 1)
        grid.addWidget(self.cb_structure, 1, 0)
        grid.addWidget(self.cb_spacing, 1, 1)
        options_layout.addLayout(grid)
        layout.addWidget(options)

        for cb in (self.cb_capitalize, self.cb_punctuation, self.cb_structure, self.cb_spacing):
            cb.toggled.connect(self._refresh_preview)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(10)

        preview_row.addLayout(self._make_preview_column(
            "ORIGINAL", self.original_text, is_cleaned=False
        ), 1)
        preview_row.addLayout(self._make_preview_column(
            "CLEANED PREVIEW", self.original_text, is_cleaned=True
        ), 1)
        layout.addLayout(preview_row, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)

        self.detail_lbl = QLabel("")
        self.detail_lbl.setObjectName("CleanupDetail")
        self.detail_lbl.setWordWrap(True)
        footer.addWidget(self.detail_lbl, 1)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)
        footer.addWidget(btn_cancel)

        self.btn_apply = QPushButton("Apply Cleanup")
        self.btn_apply.setObjectName("PrimaryBtn")
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.setToolTip("Apply as one undoable edit. Press Ctrl+Z in the editor to revert.")
        self.btn_apply.setDefault(True)
        self.btn_apply.clicked.connect(self.accept)
        footer.addWidget(self.btn_apply)

        layout.addLayout(footer)

    def _make_preview_column(self, title: str, text: str, is_cleaned: bool) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 2, 0)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("CleanupNewHeader" if is_cleaned else "CleanupPreviewHeader")
        header.addWidget(title_lbl)
        header.addStretch()

        count_lbl = QLabel(f"{self._line_count(text)} LINES")
        count_lbl.setObjectName("CleanupLineCount")
        header.addWidget(count_lbl)
        col.addLayout(header)

        view = QPlainTextEdit()
        view.setObjectName("CleanupPreview")
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        view.setFont(safe_qfont("Consolas", 10))
        view.setPlaceholderText("Your lyrics will appear here…")
        view.setPlainText(text)
        col.addWidget(view, 1)

        if is_cleaned:
            self.preview_view = view
            self.preview_count_lbl = count_lbl
        else:
            self.original_view = view
        return col

    def _refresh_preview(self):
        any_rules = any((
            self.cb_capitalize.isChecked(),
            self.cb_punctuation.isChecked(),
            self.cb_structure.isChecked(),
            self.cb_spacing.isChecked(),
        ))
        if not any_rules:
            self.cleaned_text = self.original_text
            self.preview_view.setPlainText(self.cleaned_text)
            self.preview_count_lbl.setText(f"{self._line_count(self.cleaned_text)} LINES")
            self.summary_lbl.setText("No rules selected")
            self.detail_lbl.setText("Tick a cleanup rule above to preview the changes.")
            self.btn_apply.setEnabled(False)
            return

        result = clean_up_lyrics(
            self.original_text,
            capitalize_lines=self.cb_capitalize.isChecked(),
            remove_punctuation=self.cb_punctuation.isChecked(),
            add_song_structure=self.cb_structure.isChecked(),
            tidy_spacing=self.cb_spacing.isChecked(),
        )
        self.cleaned_text = result["text"]
        stats = result["stats"]
        self.preview_view.setPlainText(self.cleaned_text)
        self.preview_count_lbl.setText(f"{self._line_count(self.cleaned_text)} LINES")

        parts = []
        if stats["capitalized"]:
            parts.append(self._plural(stats["capitalized"], "line start"))
        if stats["punctuation_removed"]:
            parts.append(self._plural(stats["punctuation_removed"], "punctuation mark"))
        if stats["sections_added"]:
            parts.append(self._plural(stats["sections_added"], "section header"))
        if stats["headers_normalized"]:
            parts.append(self._plural(stats["headers_normalized"], "header tidied"))
        if stats["blank_lines_removed"]:
            parts.append(self._plural(stats["blank_lines_removed"], "blank line"))

        if result["changed"] and not self.cleaned_text.strip():
            self.summary_lbl.setText("Nothing left to apply")
            self.detail_lbl.setText("This draft was only punctuation or spacing.")
            self.btn_apply.setEnabled(False)
        elif result["changed"]:
            fixes = stats["total"]
            fix_word = "fix" if fixes == 1 else "fixes"
            self.summary_lbl.setText(f"{fixes} {fix_word} ready" if fixes else "Ready to apply")
            self.detail_lbl.setText(" · ".join(parts) if parts else "Formatting and spacing will be normalised.")
            self.btn_apply.setEnabled(True)
        else:
            self.summary_lbl.setText("Nothing to fix")
            self.detail_lbl.setText("No changes needed with these rules.")
            self.btn_apply.setEnabled(False)


# =====================================================================
# PROFILE PIN SECURITY & ENCRYPTION HELPERS
# =====================================================================
_SESSION_KEYS: dict[str, object] = {}


def _session_id(profile_dir: str) -> str:
    return os.path.normcase(os.path.abspath(profile_dir))


def _register_session_key(profile_dir: str, key):
    _SESSION_KEYS[_session_id(profile_dir)] = key
    set_active_profile_key(profile_dir, key)


def activate_profile_key(profile_dir: str):
    """Re-activate an already unlocked profile (after the picker unlocked another one)."""
    key = _SESSION_KEYS.get(_session_id(profile_dir))
    if key is not None:
        set_active_profile_key(profile_dir, key)


def get_profile_meta(profile_dir: str) -> dict:
    meta_file = os.path.join(profile_dir, "profile_meta.json")
    if os.path.exists(meta_file):
        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"pin_hash": None}


def save_profile_meta(profile_dir: str, meta: dict):
    os.makedirs(profile_dir, exist_ok=True)
    meta_file = os.path.join(profile_dir, "profile_meta.json")
    temp_file = meta_file + ".tmp"
    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_file, meta_file)  # never leaves a half-written salt behind


def is_profile_locked(profile_dir: str) -> bool:
    return bool(get_profile_meta(profile_dir).get("pin_hash"))


def upgrade_pin_verifier(profile_dir: str, pin: str):
    """Swap the old fixed-salt SHA-256 PIN hash for a salted PBKDF2 verifier."""
    meta = get_profile_meta(profile_dir)
    stored = meta.get("pin_hash")
    if stored and (nsec.is_legacy_verifier(stored) or meta.get("pin_style") != nsec.pin_style(pin)):
        if nsec.is_legacy_verifier(stored):
            meta["pin_hash"] = nsec.make_pin_verifier(pin)
        meta["pin_style"] = nsec.pin_style(pin)
        save_profile_meta(profile_dir, meta)


def unlock_profile_crypto_session(profile_dir: str, pin: str | None = None):
    """Derives and activates the profile's encryption key in memory."""
    import secrets
    meta = get_profile_meta(profile_dir)
    salt_hex = meta.get("crypto_salt")
    if not salt_hex:
        salt_hex = secrets.token_hex(16)
        meta["crypto_salt"] = salt_hex
        save_profile_meta(profile_dir, meta)

    if pin and pin.strip():
        secret = f"nocturne_pin_vault_{pin.strip()}"
    else:
        secret = f"nocturne_open_vault_{os.path.basename(os.path.abspath(profile_dir))}_{salt_hex}"

    key = derive_profile_crypto_key(secret, salt_hex)
    _register_session_key(profile_dir, key)
    return key


def reencrypt_entire_profile(profile_dir: str, new_pin: str | None):
    """Change or remove the PIN. All files are re-encrypted, or nothing changes."""
    import secrets
    old_key = _SESSION_KEYS.get(_session_id(profile_dir))
    if old_key is None:
        raise nsec.RekeyError("Unlock this profile before changing its PIN.")
    new_pin = new_pin.strip() if new_pin else ""
    salt_hex = secrets.token_hex(16)

    def _apply_new_meta():
        meta = get_profile_meta(profile_dir)
        meta["crypto_salt"] = salt_hex
        meta["pin_hash"] = nsec.make_pin_verifier(new_pin) if new_pin else None
        meta["pin_style"] = nsec.pin_style(new_pin) if new_pin else 0
        save_profile_meta(profile_dir, meta)

    nsec.safe_rekey(
        profile_dir,
        read=lambda path, default: read_encrypted_profile_json(path, profile_dir, default=default),
        apply_new_meta=_apply_new_meta,
        activate_new=lambda: unlock_profile_crypto_session(profile_dir, pin=new_pin or None),
        activate_old=lambda: _register_session_key(profile_dir, old_key),
        write=lambda path, data, key: write_encrypted_profile_json(
            path, data, profile_dir, override_key=key
        ),
    )


def rekey_moved_profile(old_dir: str, new_dir: str, *, copied: bool = False) -> int:
    """After a rename or clone, make the data readable at new_dir. Returns unreadable count.

    PIN keys don't depend on the folder name, so locked profiles need no rewriting.
    Unlocked profiles are keyed to the folder name and must be rotated.
    """
    if is_profile_locked(new_dir):
        key = _SESSION_KEYS.get(_session_id(old_dir))
        if key is not None:
            _register_session_key(new_dir, key)
        unreadable = 0
    else:
        with nsec.protected(new_dir):
            _rewritten, unreadable = rotate_profile_dir_key(old_dir, new_dir)
            if unreadable and not copied:
                raise nsec.RekeyError(
                    f"{unreadable} file(s) could not be re-keyed, so nothing was changed."
                )
        unlock_profile_crypto_session(new_dir, pin=None)
    if not copied:
        _SESSION_KEYS.pop(_session_id(old_dir), None)
    return unreadable


def safe_profile_name(raw: str) -> str:
    return "".join(c for c in raw.strip() if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")


def ask_backup_passphrase(parent) -> str | None:
    first, ok = QInputDialog.getText(
        parent, "Encrypt Backup",
        "Choose a backup passphrase (8+ characters).\nIt cannot be recovered if you forget it.",
        QLineEdit.Password,
    )
    if not ok:
        return None
    if len(first) < 8:
        NocturneMessageBox.warning(parent, "Encrypt Backup", "Use at least 8 characters.")
        return None
    second, ok = QInputDialog.getText(parent, "Encrypt Backup", "Type the passphrase again:", QLineEdit.Password)
    if not ok:
        return None
    if first != second:
        NocturneMessageBox.warning(parent, "Encrypt Backup", "The passphrases don't match.")
        return None
    return first


def restore_profile_backup(parent, profiles_root: str) -> str | None:
    """Restore a .ZIP or encrypted .ZIP.ENC backup into a new profile. Returns its name."""
    path, _ = QFileDialog.getOpenFileName(
        parent, "Select Profile Backup", "", "Nocturne backups (*.zip *.enc)"
    )
    if not path:
        return None
    if count_profiles(profiles_root) >= MAX_PROFILES:
        warn_profile_limit(parent)
        return None
    try:
        with open(path, "rb") as handle:
            blob = handle.read()
        if nsec.is_encrypted_archive(blob):
            phrase, ok = QInputDialog.getText(
                parent, "Encrypted Backup", "Backup passphrase:", QLineEdit.Password
            )
            if not ok:
                return None
            blob = nsec.decrypt_archive(blob, phrase)
        source = nsec.backup_source_name(blob, path)
        name, ok = QInputDialog.getText(
            parent, "Restore Profile", "Enter profile name for restored backup:", text=source[:24]
        )
        safe = safe_profile_name(name) if ok else ""
        if not safe:
            return None
        if profile_name_taken(profiles_root, safe):
            warn_duplicate_profile(parent, safe)
            return None
        target = os.path.join(profiles_root, safe)
        nsec.extract_profile_zip(blob, target)
    except Exception as error:
        NocturneMessageBox.critical(parent, "Restore Failed", str(error))
        return None
    warning = ""
    if not is_profile_locked(target) and safe != source:
        try:
            unreadable = rekey_moved_profile(os.path.join(profiles_root, source), target, copied=True)
            if unreadable:
                warning = f"\n\nWarning: {unreadable} file(s) could not be re-keyed from '{source}'."
        except Exception as error:
            warning = f"\n\nWarning: re-keying the restored data failed:\n{error}"
    NocturneMessageBox.information(parent, "Restored", f"Profile '{safe}' restored." + warning)
    return safe


class PasscodeBoxes(QWidget):
    """Masked, segmented digit entry that is focusable and accepts paste."""

    changed = Signal(str)
    completed = Signal(str)

    def __init__(self, length: int, parent=None):
        super().__init__(parent)
        self.length = length
        self._text = ""
        self._error = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedSize(length * 36 + (length - 1) * 8, 46)
        self.setAccessibleName(f"{length}-digit PIN")

    def text(self) -> str:
        return self._text

    def clear(self, error: bool = False):
        self._text, self._error = "", error
        self.update()

    def _set(self, value: str):
        self._text, self._error = value[: self.length], False
        self.update()
        self.changed.emit(self._text)
        if len(self._text) == self.length:
            self.completed.emit(self._text)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Paste):
            digits = "".join(c for c in QApplication.clipboard().text() if c in "0123456789")
            self._set(digits)
        elif event.key() in (Qt.Key_Backspace, Qt.Key_Delete):
            self._set(self._text[:-1])
        elif len(event.text()) == 1 and event.text() in "0123456789":
            if len(self._text) < self.length:
                self._set(self._text + event.text())
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, _event):
        self.setFocus()

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        for i in range(self.length):
            cell = QRectF(i * 44 + 0.5, 0.5, 35, 45)
            edge = "#232529"
            if self._error:
                edge = "#D87986"
            elif self.hasFocus() and i == min(len(self._text), self.length - 1):
                edge = "#34363D"
            painter.setPen(QPen(QColor(edge), 1.0))
            painter.setBrush(QColor("#16171A"))
            painter.drawRoundedRect(cell, 8, 8)
            if i < len(self._text):
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#F4F4F7"))
                painter.drawEllipse(cell.center(), 4.5, 4.5)
        painter.end()


class PinPromptDialog(QDialog):
    MAX_TRIES = 5
    COOLDOWN_SECONDS = 30
    _failures: dict[str, tuple[int, float]] = {}  # per verifier, for this app run

    def __init__(self, parent, profile_name: str, expected_hash: str, style: int = 0,
                 cancel_text: str = "Cancel"):
        super().__init__(parent)
        self.expected_hash = expected_hash
        self.verified_pin = ""
        self.setWindowTitle(f"Unlock Profile // {profile_name}")
        self.setWindowIcon(get_nocturne_app_icon())
        self.setMinimumWidth(430)
        self.setStyleSheet("""
            QDialog { background-color: #0E0E13; }
            QLabel { background: transparent; color: #F4F4F7; }
            QLineEdit { background: #16171A; border: 1px solid #232529; border-radius: 8px;
                        color: #F4F4F7; padding: 10px; font-size: 14px; }
            QLineEdit:focus { border-color: #34363D; }
            QPushButton { background: #16171A; border: 1px solid #232529; border-radius: 8px;
                          color: #F4F4F7; padding: 8px 16px; font-size: 12px; font-weight: 600; }
            QPushButton:hover, QPushButton:focus { background: #232529; border-color: #34363D; }
            QPushButton#PrimaryBtn { background: #232529; border-color: #232529; }
            QPushButton:disabled { color: #6E727A; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        name_lbl = QLabel(profile_name.replace("_", " "))
        name_lbl.setTextFormat(Qt.PlainText)
        name_lbl.setAlignment(Qt.AlignCenter)
        name_lbl.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(name_lbl)
        hint = QLabel("Enter your PIN" if style else "Enter your PIN or passphrase")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: #8E939E; font-size: 12px;")
        layout.addWidget(hint)

        self.shake_host = QWidget()
        self.shake_host.setFixedHeight(48)
        if style:
            self.entry = PasscodeBoxes(style, self.shake_host)
            self.entry.completed.connect(lambda _t: self.verify_pin())
            self.entry.changed.connect(lambda _t: self.err_lbl.setText(""))
        else:
            self.entry = QLineEdit(self.shake_host)
            self.entry.setEchoMode(QLineEdit.Password)
            self.entry.setMaxLength(64)
            self.entry.setFixedSize(300, 44)
            self.entry.textEdited.connect(lambda _t: self.err_lbl.setText(""))
        layout.addWidget(self.shake_host)

        self.err_lbl = QLabel("")
        self.err_lbl.setAlignment(Qt.AlignCenter)
        self.err_lbl.setStyleSheet("color: #D87986; font-size: 11px; font-weight: 600;")
        layout.addWidget(self.err_lbl)

        row = QHBoxLayout()
        btn_cancel = QPushButton(cancel_text)
        btn_cancel.setAutoDefault(False)
        btn_cancel.clicked.connect(self.reject)
        self.btn_unlock = QPushButton("Unlock")
        self.btn_unlock.setObjectName("PrimaryBtn")
        self.btn_unlock.setDefault(True)
        self.btn_unlock.clicked.connect(self.verify_pin)
        row.addWidget(btn_cancel)
        row.addStretch()
        row.addWidget(self.btn_unlock)
        layout.addLayout(row)
        self.entry.setFocus()

    def _entry_home(self) -> int:
        return max(0, (self.shake_host.width() - self.entry.width()) // 2)

    def showEvent(self, event):
        super().showEvent(event)
        self.entry.move(self._entry_home(), 0)
        self.entry.setFocus()
        self._check_cooldown()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.entry.move(self._entry_home(), 0)

    def _check_cooldown(self) -> bool:
        count, until = self._failures.get(self.expected_hash, (0, 0.0))
        remaining = int(math.ceil(until - time.monotonic()))
        if remaining <= 0:
            self.btn_unlock.setEnabled(True)
            self.entry.setEnabled(True)
            return False
        self.btn_unlock.setEnabled(False)
        self.entry.setEnabled(False)
        self.err_lbl.setText(f"Too many attempts. Wait {remaining}s.")
        QTimer.singleShot(1000, self._tick_cooldown)
        return True

    def _tick_cooldown(self):
        if not self._check_cooldown():
            self.err_lbl.setText("")
            self.entry.setFocus()

    def verify_pin(self):
        if not self.btn_unlock.isEnabled():
            return
        entered = self.entry.text().strip()
        if nsec.check_pin(entered, self.expected_hash):
            self._failures.pop(self.expected_hash, None)
            self.verified_pin = entered
            self.accept()
            return
        count = self._failures.get(self.expected_hash, (0, 0.0))[0] + 1
        until = 0.0
        if count >= self.MAX_TRIES:
            count, until = 0, time.monotonic() + self.COOLDOWN_SECONDS
        self._failures[self.expected_hash] = (count, until)
        if isinstance(self.entry, PasscodeBoxes):
            self.entry.clear(error=True)
        else:
            self.entry.clear()
        self.err_lbl.setText("Incorrect PIN. Try again.")
        self._shake()
        if until:
            self._check_cooldown()
        else:
            self.entry.setFocus()

    def _shake(self):
        """Shake the entry field (moving the whole window drifts on some desktops)."""
        home = QPoint(self._entry_home(), 0)
        self._shake_anim = QPropertyAnimation(self.entry, b"pos", self)
        self._shake_anim.setDuration(320)
        self._shake_anim.setKeyValueAt(0, home)
        for step, offset in ((0.15, -10), (0.3, 10), (0.45, -8), (0.6, 8), (0.75, -4), (0.9, 4)):
            self._shake_anim.setKeyValueAt(step, home + QPoint(offset, 0))
        self._shake_anim.setKeyValueAt(1, home)
        self._shake_anim.start()


# =====================================================================
# BACKGROUND WORKERS FOR ONLINE SLANG & LANGUAGE DOWNLOADS
# =====================================================================
class OnlineDownloadWorker(QThread):
    finished_ok = Signal(str, int)
    failed = Signal(str)

    def __init__(self, pack_name: str, url: str, is_json: bool = False):
        super().__init__()
        self.pack_name = pack_name
        self.url = url
        self.is_json = is_json

    def run(self):
        try:
            raw = fetch_url_text(self.url, timeout=20)
            words = parse_wordlist_content(raw, is_json=self.is_json)
            if not words:
                self.failed.emit("Downloaded file contained no valid vocabulary words.")
                return
            total = LEXICON.add_language_pack(self.pack_name, words)
            self.finished_ok.emit(self.pack_name, total)
        except Exception as e:
            self.failed.emit(str(e))


class GitHubSearchWorker(QThread):
    repos_ready = Signal(list)
    files_ready = Signal(list)
    failed = Signal(str)

    def __init__(self, mode: str, query_or_repo: str, branch: str = "main"):
        super().__init__()
        self.mode = mode
        self.target = query_or_repo
        self.branch = branch

    def run(self):
        try:
            if self.mode == "repos":
                res = search_github_wordlists(self.target)
                self.repos_ready.emit(res)
            else:
                res = fetch_repo_wordlist_files(self.target, self.branch)
                self.files_ready.emit(res)
        except Exception as e:
            self.failed.emit(str(e))


class BeatWaveformAnalyzerWorker(QThread):
    """Background analyzer that decodes the beat and emits its display peaks."""
    waveform_ready = Signal(str, list)

    def __init__(self, audio_path: str):
        super().__init__()
        self.audio_path = audio_path

    def _load_mono_audio_fallback(self, target_sr: int = 22050):
        """Fallback audio loader using wave or ffmpeg when librosa audio backend fails."""
        import numpy as np
        ext = os.path.splitext(self.audio_path)[1].lower()
        wav_to_read = self.audio_path
        temp_wav = None

        try:
            if ext != ".wav":
                temp_wav = os.path.join(
                    tempfile.gettempdir(),
                    f"nocturne_probe_{abs(hash(self.audio_path))}.wav"
                )
                cmd = [
                    "ffmpeg", "-y", "-i", self.audio_path,
                    "-ac", "1", "-ar", str(target_sr), "-f", "wav", temp_wav
                ]
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creationflags, check=True)
                wav_to_read = temp_wav

            with wave.open(wav_to_read, "rb") as wf:
                n_channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                sr = wf.getframerate()
                n_frames = wf.getnframes()
                raw = wf.readframes(n_frames)

            if sampwidth == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            elif sampwidth == 4:
                arr = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
            else:
                arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0

            if n_channels > 1:
                arr = arr.reshape(-1, n_channels).mean(axis=1)
            return arr, sr
        finally:
            if temp_wav and os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except Exception:
                    pass

    def _extract_waveform_peaks(self, y, sr: int, buckets: int = 1200) -> list[float]:
        """Downsample the decoded mono signal into normalized RMS peaks for the seekbar."""
        import numpy as np
        if y is None:
            return []
        arr = np.asarray(y, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            return []

        arr = np.abs(arr)
        count = max(1, min(int(buckets), int(arr.size)))
        edges = np.linspace(0, arr.size, count + 1, dtype=np.int64)
        peaks = np.zeros(count, dtype=np.float32)
        for idx in range(count):
            start, end = int(edges[idx]), int(edges[idx + 1])
            if end > start:
                block = arr[start:end]
                peaks[idx] = float(np.sqrt(np.mean(block * block)))

        # A 98th-percentile reference keeps a single transient from flattening
        # the rest of the song; the square root lifts quieter body sections.
        reference = float(np.percentile(peaks, 98.0))
        if reference <= 1e-7:
            return [0.0] * count
        peaks = np.sqrt(np.clip(peaks / reference, 0.0, 1.0))
        peaks[peaks < 0.035] = 0.0
        return [round(float(v), 4) for v in peaks]

    def _emit_waveform(self, y, sr: int):
        try:
            peaks = self._extract_waveform_peaks(y, sr)
        except Exception:
            peaks = []
        self.waveform_ready.emit(self.audio_path, peaks)

    def run(self):
        try:
            sr = 22050
            try:
                import librosa

                y, sr = librosa.load(self.audio_path, sr=22050, mono=True)
            except Exception:
                y, sr = self._load_mono_audio_fallback(22050)

            if y is not None and len(y) > 0:
                self._emit_waveform(y, sr)
        except Exception:
            pass

# =====================================================================
# PROFILE AVATAR HELPERS
# =====================================================================
def get_profile_avatar_path(profile_dir: str) -> str:
    return os.path.join(profile_dir, "avatar.png")


def build_circular_avatar_pixmap(
    profile_dir: str,
    prof_name: str,
    size: int = 56,
    border_color: str = "#34363D",
    border_width: int = 2,
) -> QPixmap:
    """Renders a crisp circular avatar from avatar.png or gradient initials fallback."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    inset = border_width / 2.0
    circle_rect = QRectF(inset, inset, size - border_width, size - border_width)

    clip_path = QPainterPath()
    clip_path.addEllipse(circle_rect)
    painter.save()
    painter.setClipPath(clip_path)

    avatar_file = get_profile_avatar_path(profile_dir)
    loaded_img = QPixmap(avatar_file) if os.path.exists(avatar_file) else QPixmap()

    if not loaded_img.isNull():
        scaled = loaded_img.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - size) // 2)
        sy = max(0, (scaled.height() - size) // 2)
        painter.drawPixmap(0, 0, scaled, sx, sy, size, size)
    else:
        painter.fillRect(QRectF(0, 0, size, size), QColor("#232529"))

        initials = "".join([part[0].upper() for part in prof_name.replace("_", " ").split()[:2]]) or "NX"
        painter.setPen(QColor("#F4F4F7"))
        font = safe_qfont("SF-Pro-Display-Regular", max(8, int(size * 0.34)), bold=True)
        painter.setFont(font)
        painter.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, initials)

    painter.restore()

    if border_width > 0 and border_color:
        pen = QPen(QColor(border_color))
        pen.setWidth(border_width)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(circle_rect)

    painter.end()
    return pm


def build_rounded_avatar_pixmap(profile_dir: str, prof_name: str, size: int = 22, radius: int = 7) -> QPixmap:
    """Rounded-square profile avatar used by the reference rail."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    painter.setClipPath(clip)
    avatar_file = get_profile_avatar_path(profile_dir)
    loaded_img = QPixmap(avatar_file) if os.path.exists(avatar_file) else QPixmap()
    if not loaded_img.isNull():
        scaled = loaded_img.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - size) // 2)
        sy = max(0, (scaled.height() - size) // 2)
        painter.drawPixmap(0, 0, scaled, sx, sy, size, size)
    else:
        painter.fillRect(QRectF(0, 0, size, size), QColor("#232529"))

        initials = "".join([part[0].upper() for part in prof_name.replace("_", " ").split()[:2]]) or "NX"
        painter.setPen(QColor("#F4F4F7"))
        painter.setFont(safe_qfont("SF Pro Display", max(7, int(size * 0.38)), bold=True))
        painter.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, initials)
    painter.end()
    return pm


def save_profile_avatar_image(profile_dir: str, src_image_path: str) -> bool:
    src = QPixmap(src_image_path)
    if src.isNull():
        return False
    target_size = 256
    scaled = src.scaled(target_size, target_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    sx = max(0, (scaled.width() - target_size) // 2)
    sy = max(0, (scaled.height() - target_size) // 2)
    cropped = scaled.copy(sx, sy, target_size, target_size)
    return cropped.save(get_profile_avatar_path(profile_dir), "PNG")


# =====================================================================
# PROFILE LIMITS
# =====================================================================
MAX_PROFILES = 9


def count_profiles(profiles_root: str) -> int:
    return sum(os.path.isdir(os.path.join(profiles_root, d)) for d in os.listdir(profiles_root))


def warn_profile_limit(parent):
    NocturneMessageBox.warning(
        parent, "Profile Limit Reached",
        "Max profile reached! You can't create a new profile",
    )


def profile_name_taken(profiles_root: str, name: str, ignore: str = None) -> bool:
    """Ignores case, spaces and underscores; 'ignore' is the profile being renamed."""
    def key(value: str) -> str:
        return "".join(value.split()).replace("_", "").casefold()

    wanted = key(name)
    return any(d != ignore and key(d) == wanted for d in os.listdir(profiles_root))


def warn_duplicate_profile(parent, name: str):
    NocturneMessageBox.critical(
        parent, "Duplicate Profile Name",
        f"A profile named '{name.replace('_', ' ')}' already exists. Please use a different name.",
    )


class DriveTask(QThread):
    """Runs one blocking Google Drive job behind a modal progress dialog."""

    progress = Signal(int)
    active = 0  # auto-lock waits while a Drive job is running

    def __init__(self, job):
        super().__init__()
        self._job = job
        self.cancel_event = threading.Event()
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self._job(self.progress.emit, self.cancel_event.is_set)
        except Exception as error:
            self.error = error

    @classmethod
    def run_modal(cls, parent, label: str, job, determinate: bool = False):
        task = cls(job)
        box = QProgressDialog(label, "Cancel", 0, 100 if determinate else 0, parent)
        box.setWindowTitle("Google Drive")
        box.setWindowModality(Qt.ApplicationModal)
        box.setAutoClose(False)
        box.setAutoReset(False)
        box.setMinimumDuration(0)
        loop = QEventLoop()
        task.progress.connect(box.setValue)
        box.canceled.connect(task.cancel_event.set)
        task.finished.connect(loop.quit)
        cls.active += 1
        try:
            box.show()
            task.start()
            loop.exec()  # returns only when the thread has finished
            task.wait()
        finally:
            cls.active -= 1
            box.close()
            box.deleteLater()
        if task.error is not None:
            raise task.error
        return task.result


# =====================================================================
# NOCTURNE STUDIO SETTINGS WORKSPACE
# =====================================================================
class SettingsDescriptionLabel(QLabel):
    """Wrapping settings copy with a true 1.45 line-height.

    Qt style sheets ignore line-height, so the copy is rendered as a tiny
    escaped rich-text fragment; the label keeps the plain string for callers.
    """

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("SettingsRowDescription")
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self._plain_text = ""
        self.setText(text)

    def setText(self, text: str):
        self._plain_text = text or ""
        escaped = html.escape(self._plain_text).replace("\n", "<br>")
        super().setText(f'<div style="line-height:1.45;">{escaped}</div>')

    def text(self) -> str:
        return self._plain_text


class NocturneSettingsDialog(QDialog):
    def __init__(self, parent, current_settings: dict, vault_dir: str, on_apply_callback,
                 profiles_root: str = "", profile_name: str = ""):
        super().__init__(parent, Qt.FramelessWindowHint | Qt.Dialog)
        self.main_window = parent
        self._drag_pos = None
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.settings = dict(current_settings)
        self._settings_scrollbar_width = (
            "8px" if bool(self.settings.get("show_scrollbars", True)) else "0px"
        )
        self.delete_requested = False
        self.vault_dir = vault_dir
        self.on_apply = on_apply_callback
        self.profiles_root = profiles_root or getattr(parent, "profiles_root", "")
        self.profile_name = profile_name or getattr(parent, "profile_name", "")
        self.profile_dir = os.path.join(self.profiles_root, self.profile_name) if self.profiles_root and self.profile_name else ""
        self._settings_rows = []
        self._settings_nav = {}
        self._settings_cards = {}
        self._settings_groups = {}
        self.setObjectName("SettingsDialog")
        self.setAttribute(Qt.WA_StyledBackground, True)
        settings_bg = OBSIDIAN_PAGE_PALETTE["bg_base"]
        settings_accent = OBSIDIAN_PAGE_PALETTE["accent"]
        self.setStyleSheet("""
            QDialog#SettingsDialog {
                background: #0E0E13; color: #F4F4F7; letter-spacing: 0px;
                border: 1px solid #232529; border-radius: 12px;
            }
            QWidget#SettingsWorkspace {
                background: #0E0E13; color: #F4F4F7; border: none;
            }
            QWidget#SettingsBody {
                background: #0E0E13; border-radius: 11px;
            }
            QFrame#SettingsNavRail {
                background: #0E0E13; border: none; border-right: 1px solid #232529;
                border-top-left-radius: 11px; border-bottom-left-radius: 11px;
            }
            QFrame#SettingsContentCanvas {
                background: #0E0E13; border: none;
                border-top-right-radius: 11px; border-bottom-right-radius: 11px;
            }
            QLabel#SettingsGroupTitle {
                color: #8E939E; font-size: 12px; font-weight: 400;
                letter-spacing: 0px; background: transparent;
                padding-left: 12px; padding-top: 6px;
            }
            QLineEdit#SettingsSearch {
                background: #16171A; border: 1px solid #232529; border-radius: 8px;
                color: #F4F4F7; padding: 7px 10px; min-height: 20px; font-size: 13px;
                letter-spacing: 0px; selection-background-color: #34363D;
                selection-color: #FFFFFF;
            }
            QLineEdit#SettingsSearch:focus {
                background: #1B1C21; border-color: #A8A2CE;
            }
            QPushButton#SettingsNavItem {
                background: transparent; border: 1px solid transparent;
                border-radius: 6px;
                color: #B0B2B8; text-align: left; padding: 0px 10px;
                min-height: 28px; font-size: 13px; font-weight: 400;
                letter-spacing: 0px;
            }
            QPushButton#SettingsNavItem:hover {
                background: #1B1C21; border-color: transparent; color: #B9BBBF;
            }
            QPushButton#SettingsNavItem:checked {
                background: #232529; border-color: transparent; color: #FFFFFF;
                font-weight: 400;
            }
            QPushButton#SettingsNavItem:focus {
                background: transparent; border-color: #A8A2CE;
            }
            QPushButton#SettingsNavItem:checked:focus {
                background: #232529; border-color: #A8A2CE;
            }
            QPushButton#SettingsNavItem:pressed {
                background: #232529; border-color: transparent; color: #FFFFFF;
            }
            QPushButton#SettingsNavItem:disabled {
                background: transparent; border-color: transparent; color: #5A5D64;
            }
            QLabel#SettingsTitle {
                color: #F4F4F7; font-size: 20px; font-weight: 700; letter-spacing: 0px;
                background: transparent;
            }
            QWidget#SettingsPageHeading {
                background: transparent; border: none;
            }
            QLabel#SettingsPageTitle {
                color: #F4F4F7; font-size: 15px; font-weight: 700;
                letter-spacing: 0px; background: transparent;
            }
            QLabel#SettingsPageDescription, QLabel#SettingsRowDescription {
                color: #8E939E; font-size: 12px; line-height: 1.45;
                letter-spacing: 0px; background: transparent;
            }
            QLabel#SettingsRowTitle {
                color: #F4F4F7; font-size: 13px; font-weight: 600;
                letter-spacing: 0px; background: transparent;
            }
            QFrame#SettingsSurface {
                background: #16171A; border: 1px solid #232529; border-radius: 10px;
            }
            QFrame#SettingsRowDivider, QFrame#SettingsHairline {
                background: #232529; border: none; max-height: 1px;
            }
            QComboBox, QSpinBox, QLineEdit {
                background: #1B1C21; border: 1px solid #232529; border-radius: 8px;
                color: #F4F4F7; padding: 4px 10px; min-height: 26px;
                letter-spacing: 0px; font-size: 13px;
                selection-background-color: #34363D; selection-color: #FFFFFF;
            }
            QComboBox:focus, QSpinBox:focus, QLineEdit:focus {
                background: #232529; border-color: #A8A2CE;
            }
            QSpinBox::up-button, QSpinBox::down-button {
                subcontrol-origin: border; width: 20px; border: none; background: transparent;
            }
            QSpinBox::up-button { subcontrol-position: top right; }
            QSpinBox::down-button { subcontrol-position: bottom right; }
            QSpinBox#SettingsSpinBox {
                background: #1B1C21; border: 1px solid #232529; border-radius: 8px;
                color: #F4F4F7; padding: 4px 10px; min-height: 28px;
                font-size: 13px; selection-background-color: #34363D;
            }
            QSpinBox#SettingsSpinBox:focus { background: #232529; border: 1px solid #A8A2CE; }
            QListView#SettingsComboPopup {
                background: #16171A; color: #F4F4F7; border: 1px solid #34363D;
                outline: none; padding: 4px;
            }
            QListView#SettingsComboPopup::item {
                background: transparent; color: #F4F4F7;
                min-height: 28px; padding: 6px 10px; border-radius: 4px;
            }
            QListView#SettingsComboPopup::item:hover { background: #232529; color: #FFFFFF; }
            QListView#SettingsComboPopup::item:selected { background: #A8A2CE; color: #0E0E13; }
            QComboBox::drop-down {
                subcontrol-origin: padding; subcontrol-position: top right;
                width: 28px; border-left: 1px solid #232529;
                background: #232529; border-top-right-radius: 7px;
                border-bottom-right-radius: 7px;
            }
            QComboBox::drop-down:hover { background: #34363D; }
            QPushButton#SettingsPillButton {
                background: #1B1C21; border: 1px solid #232529; border-radius: 8px;
                color: #F4F4F7; padding: 6px 14px; min-height: 20px;
                font-size: 13px; font-weight: 600; letter-spacing: 0px;
            }
            QPushButton#SettingsPillButton:hover {
                background: #232529; border-color: #34363D; color: #FFFFFF;
            }
            QPushButton#SettingsPillButton:pressed { background: #16171A; }
            QPushButton#SettingsPillButton:focus { border-color: #A8A2CE; }
            QPushButton#SettingsPrimaryButton, QPushButton#SettingsCancelButton {
                border-radius: 8px; padding: 7px 16px; min-height: 20px;
                font-size: 13px; font-weight: 600; letter-spacing: 0px;
            }
            QPushButton#SettingsPrimaryButton {
                background: #A8A2CE; color: #0E0E13;
                border: 1px solid transparent; font-weight: 700;
            }
            QPushButton#SettingsPrimaryButton:hover { background: #C9C4E8; }
            QPushButton#SettingsPrimaryButton:pressed { background: #8C86B4; }
            QPushButton#SettingsPrimaryButton:focus { border-color: #F4F4F7; }
            QPushButton#SettingsCancelButton {
                background: #1B1C21; color: #F4F4F7;
                border: 1px solid #232529;
            }
            QPushButton#SettingsCancelButton:hover {
                background: #232529; border-color: #34363D; color: #FFFFFF;
            }
            QPushButton#SettingsCancelButton:pressed { background: #16171A; }
            QPushButton#SettingsCancelButton:focus { border-color: #A8A2CE; }

            QPushButton#SettingsTextButton {
                background: transparent; border: 1px solid transparent; border-radius: 8px;
                color: #8E939E; padding: 7px 12px; min-height: 20px;
                font-size: 13px; font-weight: 500; letter-spacing: 0px;
            }
            QPushButton#SettingsTextButton:hover {
                color: #F4F4F7; background: #1B1C21; border-color: #232529;
            }
            QPushButton#SettingsTextButton:pressed { background: #16171A; }
            QPushButton#SettingsTextButton:focus { border-color: #A8A2CE; }
            QPushButton#SettingsBackButton {
                background: transparent; border: none; border-radius: 8px;
                color: #8E939E; padding: 7px 8px; min-height: 28px;
            }
            QPushButton#SettingsBackButton:hover { background: #232529; color: #F4F4F7; }
            QPushButton#SettingsDangerButton {
                background: transparent; border: none; border-radius: 8px;
                color: #D87986; padding: 7px 10px; min-height: 28px;
            }
            QPushButton#SettingsDangerButton:hover { background: #2A1D22; color: #F0A1AC; }
            QScrollArea#SettingsContentScroll {
                background: transparent; border: none;
            }
            QScrollArea#SettingsContentScroll QWidget#qt_scrollarea_viewport,
            QWidget#SettingsPage, QWidget#SettingsRow {
                background: transparent; border: none;
            }
            QScrollArea#SettingsContentScroll > QWidget {
                background: transparent; border: none;
            }
            QScrollArea#SettingsContentScroll > QWidget > QWidget {
                background: transparent; border: none;
            }
            QScrollBar:vertical { min-width: 0px; max-width: 0px; }
            QScrollBar:horizontal { min-height: 0px; max-height: 0px; }
            QLabel#SettingsMeta { color: #8E939E; font-size: 11px; letter-spacing: 0px; background: transparent; }
            QPushButton#SettingsCloseBtn {
                background: transparent; border: none; border-radius: 8px;
                color: #8E939E; font-size: 16px; min-width: 30px; min-height: 30px;
                padding: 0px;
            }
            QPushButton#SettingsCloseBtn:hover { background: #232529; color: #FFFFFF; }
            QLabel#SettingsVersionPill {
                background: #232529; color: #F4F4F7; border-radius: 8px;
                padding: 4px 8px; font-size: 11px; font-weight: 700; letter-spacing: 0px;
            }
            QPushButton:disabled {
                background: #141519; color: #6E727A;
                border: 1px solid #232529;
            }
            QPushButton#SettingsPrimaryButton:disabled,
            QPushButton#SettingsCancelButton:disabled,
            QPushButton#SettingsPillButton:disabled {
                background: #141519; color: #6E727A;
                border: 1px solid #232529;
            }
            QPushButton#SettingsTextButton:disabled {
                background: transparent; color: #6E727A;
                border: 1px solid transparent;
            }
            QPushButton#SettingsDangerButton:disabled {
                background: transparent; color: #6E727A;
                border: 1px solid transparent;
            }
            /* Explicit backgrounds for interactive controls */
            QStackedWidget { background: transparent; }
            QScrollArea { background: transparent; border: none; }
            QAbstractScrollArea { background: transparent; }
            QAbstractScrollArea > QWidget { background: transparent; }
        """)
        self.setStyleSheet(self.styleSheet() + f"""
            QDialog#SettingsDialog {{ background: {settings_bg}; }}
            QWidget#SettingsBody {{ background: {settings_bg}; border-radius: 11px; }}
            QFrame#SettingsContentCanvas {{ background: #141519; border-radius: 0px 11px 11px 0px; }}
            QFrame#SettingsNavRail {{ background: {settings_bg}; border-right: 1px solid #232529; border-radius: 11px 0px 0px 11px; }}
            QFrame#SettingsContentCanvas QFrame#SettingsSurface {{
                background: #16171A; border: 1px solid #232529; border-radius: 10px;
            }}
            QFrame#SettingsContentCanvas QFrame#SettingsSurface QLabel#SettingsCardTitle {{
                color: #A8A2CE; font-size: 10px; font-weight: 700;
                letter-spacing: 0.6px; text-transform: uppercase;
            }}
            QFrame#SettingsContentCanvas QFrame#SettingsRowDivider,
            QFrame#SettingsContentCanvas QFrame#SettingsHairline {{ background: #232529; }}
            QLabel#SettingsMeta {{ color: #8E939E; font-size: 11px; letter-spacing: 0px; }}
            QLabel#SettingsVersionPill {{
                background: #1B1C21; color: #E4E5E7; border: 1px solid #232529;
                border-radius: 6px; padding: 3px 9px; font-size: 11px; font-weight: 600;
            }}
            QLineEdit#SettingsValueInput {{
                background: #16171A; border: 1px solid #232529;
                border-radius: 8px; padding: 0px 12px; min-height: 34px;
                color: #F4F4F7; selection-background-color: #34363D;
            }}
            QLineEdit#SettingsValueInput:focus {{
                background: #1B1C21; border: 1px solid #A8A2CE;
            }}
            QPushButton#SettingsFloatingClose {{
                background: transparent; border: 1px solid transparent; border-radius: 8px;
                color: #8E939E; font-family: Arial; font-size: 18px; font-weight: 500;
                padding: 0px;
            }}
            QPushButton#SettingsFloatingClose:hover {{ background: #232529; color: #FFFFFF; }}
            QPushButton#SettingsFloatingClose:pressed {{ background: #16171A; }}
            QPushButton#SettingsFloatingClose:focus {{ border-color: #34363D; }}
            QFrame#SettingsFooter {{
                background: transparent; border: none; border-top: 1px solid #232529;
            }}
            QLabel#SettingsPreviewStrip {{
                background: #121318; border: 1px solid #232529; border-radius: 10px;
                color: #FFFFFF; padding: 24px 20px; letter-spacing: 0px;
            }}
            QPushButton#DangerBtn {{
                background: #21181B; color: #D87986; border: 1px solid #4A2B31;
                border-radius: 8px; padding: 5px 12px; min-height: 20px;
                font-size: 12px; font-weight: 600; letter-spacing: 0px;
            }}
            QPushButton#DangerBtn:hover {{
                background: #2A1D22; border-color: #6A3A43; color: #F0A1AC;
            }}
            QPushButton#DangerBtn:pressed {{ background: #1A1215; }}
            QPushButton#DangerBtn:focus {{ border-color: #D87986; }}
            QScrollArea#SettingsContentScroll QScrollBar:vertical {{
                width: {self._settings_scrollbar_width};
                min-width: {self._settings_scrollbar_width};
                max-width: {self._settings_scrollbar_width};
                background: transparent; margin: 2px 0;
            }}
            QScrollArea#SettingsContentScroll QScrollBar::handle:vertical {{
                background: #232529; border-radius: 4px; min-height: 28px;
            }}
            QScrollArea#SettingsContentScroll QScrollBar::handle:vertical:hover {{ background: {settings_accent}; }}
            QScrollArea#SettingsContentScroll QScrollBar::handle:vertical:disabled {{ background: transparent; }}
            QScrollArea#SettingsContentScroll QScrollBar::add-page:vertical,
            QScrollArea#SettingsContentScroll QScrollBar::sub-page:vertical {{ background: transparent; }}
            QScrollArea#SettingsContentScroll QScrollBar::add-line:vertical,
            QScrollArea#SettingsContentScroll QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        self.build_ui()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def eventFilter(self, watched, event):
        if watched in getattr(self, "_drag_surfaces", ()):
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.MouseMove and event.buttons() & Qt.LeftButton and self._drag_pos is not None:
                self.move(event.globalPosition().toPoint() - self._drag_pos)
                return True
            if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                self._drag_pos = None
                return True
        return super().eventFilter(watched, event)

    def build_ui(self):
        settings_accent = OBSIDIAN_PAGE_PALETTE["accent"]
        settings_primary = OBSIDIAN_PAGE_PALETTE["cadence_accent"]
        # Fixed dialog size
        self.setFixedSize(940, 680)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        body = QWidget()
        body.setObjectName("SettingsBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        outer.addWidget(body, 1)

        root = QHBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        body_layout.addLayout(root, 1)

        nav_rail = QFrame()
        nav_rail.setObjectName("SettingsNavRail")
        nav_rail.setFixedWidth(232)
        nav_layout = QVBoxLayout(nav_rail)
        nav_layout.setContentsMargins(10, 14, 10, 14)
        nav_layout.setSpacing(3)
        nav_rail.installEventFilter(self)
        self._drag_surfaces = [nav_rail]

        _group_title_qss = (
            "QLabel#SettingsGroupTitle { color: #8E939E; font-size: 12px; "
            "font-weight: 400; letter-spacing: 0px; background: transparent; "
            "padding-left: 12px; padding-top: 6px; }"
        )

        self.settings_search = QLineEdit()
        self.settings_search.setObjectName("SettingsSearch")
        self.settings_search.setPlaceholderText("Search settings…")
        self.settings_search.setClearButtonEnabled(True)
        self.settings_search.setAccessibleName("Search settings")
        nav_layout.addWidget(self.settings_search)
        nav_layout.addSpacing(6)

        self.settings_stack = QStackedWidget()
        self.settings_pages = {}
        self.settings_page_titles = {
            "profile": ("Profile & Security", "Manage your profile identity, access, and local vault."),
            "editor": ("Editor & Typography", "Tune the lyric canvas and writing experience."),
            "rhyme": ("Rhyme & Highlights", "Configure rhyme detection and lyric highlighting."),
            "audio": ("Audio & Workspace", "Set track defaults and local workspace behavior."),
            "backup": ("Backup & Sync", "Create local backups and manage cloud synchronization."),
            "about": ("About & Update", "Version details, release notes, and application updates."),
        }
        for key in self.settings_page_titles:
            scroll = QScrollArea()
            scroll.setObjectName("SettingsContentScroll")
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
            scroll.viewport().setAttribute(Qt.WA_StyledBackground, True)
            scroll.viewport().setStyleSheet("background: transparent; border: none;")
            page = QWidget()
            page.setObjectName("SettingsPage")
            page.setAttribute(Qt.WA_StyledBackground, True)
            page_layout = QVBoxLayout(page)
            # 16px right margin + the 8px scrollbar gutter keeps cards flush with the footer.
            page_layout.setContentsMargins(20, 8, 16, 44)
            page_layout.setSpacing(14)
            scroll.setWidget(page)
            # Keep the 8px gutter stable, but hide the handle when the page fits.
            bar = scroll.verticalScrollBar()
            bar.rangeChanged.connect(
                lambda _minimum, maximum, scrollbar=bar: scrollbar.setEnabled(maximum > 0)
            )
            bar.setEnabled(False)
            self.settings_pages[key] = (scroll, page_layout)
            self.settings_stack.addWidget(scroll)
        self.settings_page_empty = {}

        def _add_nav_group(title: str, items):
            heading = QLabel(title)
            heading.setObjectName("SettingsGroupTitle")
            heading.setStyleSheet(_group_title_qss)
            nav_layout.addWidget(heading)
            nav_layout.addSpacing(4)
            buttons = []
            for key, label in items:
                button = QPushButton(label)
                button.setObjectName("SettingsNavItem")
                button.setCheckable(True)
                button.setCursor(Qt.PointingHandCursor)
                button.setAutoDefault(False)
                button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                button.setToolTip(label.replace("&&", "&"))
                # Keep the vector glyph and label on the same compact baseline.
                # The previous transparent icon gutter stacked with Qt's native
                # icon/text spacing, leaving an unnecessarily wide gap.
                button.setIcon(build_aligned_nav_icon(key, color="#8E939E"))
                button.setIconSize(QSize(SIDEBAR_NAV_ICON_SIZE, SIDEBAR_NAV_ICON_SIZE))
                # QSS min-height 28px + the 1px borders keeps the row at the 30px main-rail height.
                button.setFixedHeight(30)
                button.clicked.connect(lambda _checked=False, section=key: self._show_settings_section(section))
                nav_layout.addWidget(button)
                self._settings_nav[key] = button
                buttons.append(button)
            self._settings_groups[title] = (heading, buttons)

        _add_nav_group("Studio", (
            ("profile", "Profile && Security"),
            ("editor", "Editor && Typography"),
            ("rhyme", "Rhyme && Highlights"),
            ("audio", "Audio && Workspace"),
        ))
        nav_layout.addSpacing(10)
        _add_nav_group("System", (
            ("backup", "Backup && Sync"),
            ("about", "About && Update"),
        ))
        nav_layout.addStretch(1)

        root.addWidget(nav_rail)

        content = QFrame()
        content.setObjectName("SettingsContentCanvas")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 0, 24, 12)
        content_layout.setSpacing(0)

        content_top = QWidget()
        content_top.setObjectName("SettingsContentTop")
        content_top.setStyleSheet("background: #141519; border: none;")
        content_top.setFixedHeight(44)
        content_top.setCursor(Qt.SizeAllCursor)
        content_top.installEventFilter(self)
        self._drag_surfaces.append(content_top)
        content_top_layout = QHBoxLayout(content_top)
        content_top_layout.setContentsMargins(0, 6, 0, 6)
        content_top_layout.setSpacing(0)
        content_top_layout.addStretch(1)

        self.btn_settings_close = QPushButton("×")
        self.btn_settings_close.setObjectName("SettingsFloatingClose")
        self.btn_settings_close.setFixedSize(32, 32)
        self.btn_settings_close.setCursor(Qt.PointingHandCursor)
        self.btn_settings_close.setAutoDefault(False)
        self.btn_settings_close.setToolTip("Close settings")
        self.btn_settings_close.setAccessibleName("Close settings")
        self.btn_settings_close.clicked.connect(self.reject)
        content_top_layout.addWidget(self.btn_settings_close, 0, Qt.AlignRight | Qt.AlignVCenter)
        content_layout.addWidget(content_top)

        # Centred page heading directly below the 44 px frameless top bar. It
        # stays pinned while the cards scroll, so the top centre is no longer
        # an empty band above the first card.
        self.settings_heading = QWidget()
        self.settings_heading.setObjectName("SettingsPageHeading")
        heading_layout = QVBoxLayout(self.settings_heading)
        heading_layout.setContentsMargins(0, 2, 0, 8)
        heading_layout.setSpacing(2)
        self.settings_heading_title = QLabel("")
        self.settings_heading_title.setObjectName("SettingsPageTitle")
        self.settings_heading_title.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        heading_layout.addWidget(self.settings_heading_title)
        self.settings_heading_desc = QLabel("")
        self.settings_heading_desc.setObjectName("SettingsPageDescription")
        self.settings_heading_desc.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.settings_heading_desc.setWordWrap(True)
        heading_layout.addWidget(self.settings_heading_desc)
        content_layout.addWidget(self.settings_heading)

        self.settings_stack.setMinimumWidth(0)
        content_layout.addWidget(self.settings_stack, 1)

        footer = QFrame()
        footer.setObjectName("SettingsFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 10, 24, 0)
        footer_layout.setSpacing(10)
        self.btn_reset_defaults = QPushButton("Reset Defaults")
        self.btn_reset_defaults.setObjectName("SettingsTextButton")
        self.btn_reset_defaults.setCursor(Qt.PointingHandCursor)
        self.btn_reset_defaults.setAutoDefault(False)
        self.btn_reset_defaults.clicked.connect(self.reset_defaults)
        footer_layout.addWidget(self.btn_reset_defaults)
        footer_layout.addStretch(1)

        self.btn_settings_cancel = QPushButton("Cancel")
        self.btn_settings_cancel.setObjectName("SettingsCancelButton")
        self.btn_settings_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_settings_cancel.setAutoDefault(False)
        self.btn_settings_cancel.clicked.connect(self.reject)
        footer_layout.addWidget(self.btn_settings_cancel)

        self.btn_settings_save = QPushButton("Save && Apply")
        self.btn_settings_save.setObjectName("SettingsPrimaryButton")
        self.btn_settings_save.setCursor(Qt.PointingHandCursor)
        self.btn_settings_save.setDefault(True)
        self.btn_settings_save.clicked.connect(self.save_and_apply)
        footer_layout.addWidget(self.btn_settings_save)
        content_layout.addWidget(footer)
        root.addWidget(content, 1)

        def _new_surface(page_key: str, title: str, description: str = ""):
            surface = QFrame()
            surface.setObjectName("SettingsSurface")
            surface.setFrameShape(QFrame.NoFrame)
            surface.setAttribute(Qt.WA_StyledBackground, True)
            surface.setStyleSheet(
                "QFrame#SettingsSurface { background: #16171A; "
                "border: 1px solid #232529; border-radius: 10px; }"
            )
            page_layout = self.settings_pages[page_key][1]
            surface_layout = QVBoxLayout(surface)
            surface_layout.setContentsMargins(18, 16, 18, 10)
            surface_layout.setSpacing(6)
            title_label = QLabel(title)
            title_label.setObjectName("SettingsCardTitle")
            title_label.setTextFormat(Qt.PlainText)
            surface_layout.addWidget(title_label)
            if description:
                surface_layout.addWidget(SettingsDescriptionLabel(description))
            page_layout.addWidget(surface)
            self._settings_cards[surface] = {"page": page_key, "rows": []}
            return surface

        def _register_row(row: QWidget, surface: QFrame, page_key: str, search_text: str):
            card_info = self._settings_cards[surface]
            if card_info["rows"]:
                divider = QFrame()
                divider.setObjectName("SettingsRowDivider")
                divider.setFixedHeight(1)
                surface.layout().addWidget(divider)
            surface.layout().addWidget(row)
            card_info["rows"].append(row)
            self._settings_rows.append((
                row, surface, page_key,
                f"{self.settings_page_titles[page_key][0]} {search_text}".casefold(),
            ))

        def _add_row(surface_layout, surface, page_key: str, title: str, description: str, control, search_extra: str = ""):
            row = QWidget()
            row.setObjectName("SettingsRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            row.setStyleSheet("background: transparent; border: none;")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 12, 0, 12)
            row_layout.setSpacing(8)
            text_col = QVBoxLayout()
            text_col.setContentsMargins(0, 0, 0, 0)
            text_col.setSpacing(4)
            title_label = QLabel(title)
            title_label.setObjectName("SettingsRowTitle")
            title_label.setTextFormat(Qt.PlainText)
            desc_label = SettingsDescriptionLabel(description)
            text_col.addWidget(title_label)
            text_col.addWidget(desc_label)
            row_layout.addLayout(text_col, 1)
            row_layout.addWidget(control, 0, Qt.AlignVCenter)
            _register_row(
                row, surface, page_key,
                f"{title} {description} {search_extra}",
            )
            return row

        def _toggle_control(label: str, checked: bool):
            toggle = ReferenceToggle(checked)
            toggle.set_checked_track("#4A4468", "#5B5478")
            toggle.setAccessibleName(label)
            return toggle

        def _pill_button(text: str, slot, object_name: str = "SettingsPillButton"):
            button = QPushButton(text)
            button.setObjectName(object_name)
            button.setCursor(Qt.PointingHandCursor)
            button.setAutoDefault(False)
            if object_name == "SettingsPillButton":
                button.setStyleSheet("""
                    QPushButton { background: #1B1C21; border: 1px solid #232529; border-radius: 6px;
                        color: #F4F4F7; padding: 5px 12px; font-size: 12px; }
                    QPushButton:hover { background: #232529; border-color: #34363D; color: #FFFFFF; }
                    QPushButton:pressed { background: #16171A; }
                    QPushButton:disabled { background: #141519; color: #6E727A; border-color: #232529; }
                """)
            elif object_name == "DangerBtn":
                button.setStyleSheet("""
                    QPushButton#DangerBtn { background: #21181B; color: #D87986;
                        border: 1px solid #4A2B31; border-radius: 8px;
                        padding: 5px 12px; min-height: 20px; font-size: 12px; font-weight: 600; }
                    QPushButton#DangerBtn:hover { background: #2A1D22; border-color: #6A3A43; color: #F0A1AC; }
                    QPushButton#DangerBtn:pressed { background: #1A1215; }
                    QPushButton#DangerBtn:focus { border: 1px solid #D87986; }
                    QPushButton#DangerBtn:disabled { background: #141519; color: #6E727A; border-color: #232529; }
                """)
            button.clicked.connect(slot)
            return button

        def _combo(items, current_data=None, editable=False):
            combo = QComboBox()
            combo.setObjectName("SettingsCombo")
            combo.setEditable(editable)
            combo.setMinimumWidth(150)
            combo.setMaximumWidth(230)
            combo.setMaxVisibleItems(10)
            combo.setStyleSheet(f"""
                QComboBox#SettingsCombo {{
                    background: #1B1C21; color: #F4F4F7;
                    border: 1px solid #34363D; border-radius: 8px;
                    padding: 4px 10px; min-height: 28px; font-size: 13px;
                }}
                QComboBox#SettingsCombo:hover {{ border-color: #555968; }}
                QComboBox#SettingsCombo:focus {{ border: 1px solid {settings_primary}; background: #232529; }}
                QComboBox#SettingsCombo::drop-down {{
                    subcontrol-origin: padding; subcontrol-position: top right;
                    width: 28px; border-left: 1px solid #232529;
                    background: #232529; border-top-right-radius: 7px;
                    border-bottom-right-radius: 7px;
                }}
                QComboBox#SettingsCombo::drop-down:hover {{ background: #34363D; }}
            """)
            popup = QListView(combo)
            popup.setObjectName("SettingsComboPopup")
            popup.setFrameShape(QFrame.NoFrame)
            popup.setUniformItemSizes(True)
            popup.setAutoFillBackground(True)
            popup.setAttribute(Qt.WA_StyledBackground, True)
            popup.setStyleSheet(f"""
                QListView#SettingsComboPopup {{
                    background-color: #16171A; color: #F4F4F7;
                    border: 1px solid #34363D; border-radius: 8px;
                    outline: none; padding: 4px;
                }}
                QListView#SettingsComboPopup::item {{
                    background: transparent; color: #F4F4F7;
                    min-height: 28px; padding: 6px 10px; border-radius: 4px;
                }}
                QListView#SettingsComboPopup::item:hover {{
                    background: #232529; color: #FFFFFF;
                }}
                QListView#SettingsComboPopup::item:selected {{
                    background: {settings_primary}; color: #0E0E13;
                }}
                QListView#SettingsComboPopup QScrollBar:vertical {{
                    width: {self._settings_scrollbar_width};
                    min-width: {self._settings_scrollbar_width};
                    max-width: {self._settings_scrollbar_width};
                    background: transparent; margin: 2px 0;
                }}
                QListView#SettingsComboPopup QScrollBar::handle:vertical {{
                    background: #34363D; border-radius: 4px; min-height: 24px;
                }}
                QListView#SettingsComboPopup QScrollBar::handle:vertical:hover {{
                    background: {settings_accent};
                }}
                QListView#SettingsComboPopup QScrollBar::add-line:vertical,
                QListView#SettingsComboPopup QScrollBar::sub-line:vertical {{
                    height: 0; border: none; background: transparent;
                }}
                QListView#SettingsComboPopup QScrollBar::add-page:vertical,
                QListView#SettingsComboPopup QScrollBar::sub-page:vertical {{
                    background: transparent;
                }}
            """)
            popup.viewport().setAutoFillBackground(True)
            popup.viewport().setStyleSheet("background-color: #16171A; border: none;")
            popup_palette = popup.palette()
            popup_palette.setColor(QPalette.Base, QColor("#16171A"))
            popup_palette.setColor(QPalette.Window, QColor("#16171A"))
            popup_palette.setColor(QPalette.Text, QColor("#F4F4F7"))
            popup_palette.setColor(QPalette.Highlight, QColor(settings_primary))
            popup_palette.setColor(QPalette.HighlightedText, QColor("#0E0E13"))
            popup.setPalette(popup_palette)
            popup.viewport().setPalette(popup_palette)
            popup_shadow = QGraphicsDropShadowEffect(popup)
            popup_shadow.setBlurRadius(18)
            popup_shadow.setOffset(0, 4)
            popup_shadow.setColor(QColor(0, 0, 0, 150))
            popup.setGraphicsEffect(popup_shadow)
            combo.setView(popup)
            for label, value in items:
                combo.addItem(label, value)
            if current_data is not None:
                index = combo.findData(current_data)
                if index >= 0:
                    combo.setCurrentIndex(index)
            return combo

        def _spin(value, minimum, maximum, suffix=""):
            spin = QSpinBox()
            spin.setObjectName("SettingsSpinBox")
            spin.setRange(minimum, maximum)
            spin.setValue(int(value))
            spin.setSuffix(suffix)
            spin.setMinimumWidth(110)
            spin.setMaximumWidth(180)
            spin.setStyleSheet("""
                QSpinBox#SettingsSpinBox { background: #1B1C21; border: 1px solid #232529;
                    border-radius: 8px; color: #F4F4F7; padding: 4px 10px;
                    min-height: 28px; font-size: 13px; }
                QSpinBox#SettingsSpinBox:focus { background: #232529; border: 1px solid #A8A2CE; }
                QSpinBox#SettingsSpinBox::up-button, QSpinBox#SettingsSpinBox::down-button {
                    subcontrol-origin: border; width: 20px; border: none; background: transparent; }
                QSpinBox#SettingsSpinBox::up-button { subcontrol-position: top right; }
                QSpinBox#SettingsSpinBox::down-button { subcontrol-position: bottom right; }
            """)
            return spin

        # Profile & Security
        profile_card = _new_surface("profile", "Active Profile")
        profile_header_row = QWidget()
        profile_header_layout = QHBoxLayout(profile_header_row)
        profile_header_layout.setContentsMargins(0, 12, 0, 12)
        profile_header_layout.setSpacing(14)
        self.prof_avatar_lbl = QLabel()
        self.prof_avatar_lbl.setFixedSize(56, 56)
        profile_header_layout.addWidget(self.prof_avatar_lbl)
        profile_info = QVBoxLayout()
        profile_info.setSpacing(5)
        self.prof_name_lbl = ElidedLabel("", Qt.ElideRight)
        self.prof_name_lbl.setObjectName("SettingsRowTitle")
        self.prof_stats_lbl = QLabel()
        self.prof_stats_lbl.setObjectName("SettingsMeta")
        self.prof_stats_lbl.setStyleSheet(
            "color: #8E939E; font-family: 'Consolas', 'SF Mono', monospace; "
            "font-size: 11px; letter-spacing: 0px; background: transparent;"
        )
        self.prof_vault_lbl = ElidedLabel(self.profile_dir, Qt.ElideMiddle)
        self.prof_vault_lbl.setObjectName("SettingsMeta")
        self.prof_vault_lbl.setMinimumWidth(120)
        self.prof_vault_lbl.setStyleSheet(
            "color: #8E939E; font-family: 'Consolas', 'SF Mono', monospace; "
            "font-size: 11px; letter-spacing: 0px; background: transparent;"
        )
        profile_info.addWidget(self.prof_name_lbl)
        profile_info.addWidget(self.prof_stats_lbl)
        profile_info.addWidget(self.prof_vault_lbl)
        profile_header_layout.addLayout(profile_info, 1)
        avatar_actions = QHBoxLayout()
        avatar_actions.setSpacing(8)
        avatar_actions.setAlignment(Qt.AlignTop | Qt.AlignRight)
        btn_change_avatar = _pill_button("Change Avatar", self._settings_choose_avatar)
        self.prof_btn_clear_avatar = _pill_button("Remove", self._settings_remove_avatar)
        avatar_actions.addWidget(btn_change_avatar)
        avatar_actions.addWidget(self.prof_btn_clear_avatar)
        profile_header_layout.addLayout(avatar_actions)
        _register_row(
            profile_header_row, profile_card, "profile",
            "active profile avatar name track count pin protected vault metadata",
        )

        identity_card = _new_surface("profile", "Identity & Security")
        # --- Rename row (full width inline) ---
        self.prof_rename_input = QLineEdit(self.profile_name)
        self.prof_rename_input.setObjectName("SettingsValueInput")
        self.prof_rename_input.setStyleSheet("""
            QLineEdit { background: #16171A; border: 1px solid #232529; border-radius: 8px;
                color: #F4F4F7; padding: 0 12px; }
            QLineEdit:focus { background: #1B1C21; border: 1px solid #A8A2CE; }
        """)
        self.prof_rename_input.setMinimumWidth(160)
        self.prof_rename_input.setFixedHeight(36)
        self.prof_rename_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        rename_actions = QWidget()
        rename_actions_layout = QHBoxLayout(rename_actions)
        rename_actions_layout.setContentsMargins(0, 0, 0, 0)
        rename_actions_layout.setSpacing(8)
        rename_actions_layout.addWidget(self.prof_rename_input, 1)
        rename_button = _pill_button("Rename", self._settings_rename_profile)
        rename_actions_layout.addWidget(rename_button, 0, Qt.AlignVCenter)

        rename_row = QWidget()
        rename_row_layout = QVBoxLayout(rename_row)
        rename_row_layout.setContentsMargins(0, 12, 0, 12)
        rename_row_layout.setSpacing(6)
        rename_title = QLabel("Profile name")
        rename_title.setObjectName("SettingsRowTitle")
        rename_title.setTextFormat(Qt.PlainText)
        rename_desc = SettingsDescriptionLabel(
            "Rename the active profile and re-key its vault."
        )
        rename_row_layout.addWidget(rename_title)
        rename_row_layout.addWidget(rename_desc)
        rename_row_layout.addWidget(rename_actions)
        _register_row(
            rename_row, identity_card, "profile",
            "Profile name Rename the active profile and re-key its vault. rename",
        )

        security_controls = QWidget()
        security_layout = QVBoxLayout(security_controls)
        security_layout.setContentsMargins(0, 0, 0, 0)
        security_layout.setSpacing(6)
        self.prof_pin_current = QLineEdit()
        self.prof_pin_current.setEchoMode(QLineEdit.Password)
        self.prof_pin_current.setPlaceholderText("Current PIN or passphrase")
        self.prof_pin_current.setFixedHeight(36)
        self.prof_pin_input = QLineEdit()
        self.prof_pin_input.setEchoMode(QLineEdit.Password)
        self.prof_pin_input.setPlaceholderText("New PIN or passphrase")
        self.prof_pin_input.setFixedHeight(36)
        self.prof_pin_confirm = QLineEdit()
        self.prof_pin_confirm.setEchoMode(QLineEdit.Password)
        self.prof_pin_confirm.setPlaceholderText("Confirm new PIN or passphrase")
        self.prof_pin_confirm.setFixedHeight(36)
        for field in (self.prof_pin_current, self.prof_pin_input, self.prof_pin_confirm):
            field.setMaxLength(64)
            field.setObjectName("SettingsValueInput")
            field.setStyleSheet("""
                QLineEdit { background: #16171A; border: 1px solid #232529; border-radius: 8px;
                    color: #F4F4F7; padding: 0 12px; }
                QLineEdit:focus { background: #1B1C21; border: 1px solid #A8A2CE; }
            """)
            field.textChanged.connect(lambda _text: self._validate_pin_fields())
            security_layout.addWidget(field)
        self.prof_pin_hint = SettingsDescriptionLabel()
        security_layout.addWidget(self.prof_pin_hint)
        pin_actions = QHBoxLayout()
        pin_actions.setSpacing(8)
        self.prof_btn_set_pin = _pill_button("Set PIN", self._settings_set_pin)
        self.prof_btn_remove_pin = _pill_button("Remove PIN", self._settings_remove_pin)
        pin_actions.addWidget(self.prof_btn_set_pin)
        pin_actions.addWidget(self.prof_btn_remove_pin)
        pin_actions.addStretch(1)
        security_layout.addLayout(pin_actions)
        # PIN row is full-width (inputs + buttons stack vertically), skip _add_row's right-align
        pin_row_wrapper = QWidget()
        pin_row_layout = QVBoxLayout(pin_row_wrapper)
        pin_row_layout.setContentsMargins(0, 12, 0, 12)
        pin_row_layout.setSpacing(6)
        pin_title = QLabel("PIN security")
        pin_title.setObjectName("SettingsRowTitle")
        pin_title.setTextFormat(Qt.PlainText)
        pin_desc = SettingsDescriptionLabel(
            "Protect the profile vault with a PIN or passphrase."
        )
        pin_row_layout.addWidget(pin_title)
        pin_row_layout.addWidget(pin_desc)
        pin_row_layout.addWidget(security_controls)
        _register_row(
            pin_row_wrapper, identity_card, "profile",
            "PIN security Protect the profile vault with a PIN or passphrase. current PIN new PIN confirm passphrase change remove",
        )

        auto_lock = _combo(
            (("Off", 0), ("After 1 minute", 1), ("After 5 minutes", 5),
             ("After 15 minutes", 15), ("After 30 minutes", 30)),
            self.settings.get("auto_lock_minutes", 0),
        )
        self.auto_lock_combo = auto_lock
        _add_row(
            identity_card, identity_card, "profile", "Auto-lock",
            "Lock the profile after a period of inactivity.", auto_lock,
        )

        delete_profile_button = _pill_button(
            "Delete Profile", self._settings_delete_profile, "DangerBtn"
        )
        _add_row(
            identity_card, identity_card, "profile", "Delete profile",
            "Permanently delete this profile and its local tracks.",
            delete_profile_button, "remove profile permanently",
        )

        # Editor & Typography
        editor_card = _new_surface("editor", "Editor")
        font_items = [(font, font) for font in get_all_available_fonts()]
        self.font_combo = _combo(
            font_items, self.settings.get("font_family", "SF Pro"), editable=False
        )
        self.font_combo.setMaxVisibleItems(18)
        self.font_combo.setMinimumWidth(170)
        self.font_combo.setMaximumWidth(250)
        self.font_combo.currentTextChanged.connect(self.update_font_preview)
        _add_row(editor_card, editor_card, "editor", "Lyric editor font",
                 "Choose the typeface used in the lyric canvas.", self.font_combo)

        self.font_size_slider = QSlider(Qt.Horizontal)
        self.font_size_slider.setRange(11, 36)
        self.font_size_slider.setValue(max(11, min(36, int(self.settings.get("font_size", 15) or 15))))
        self.font_size_slider.setSingleStep(1)
        self.font_size_slider.setPageStep(2)
        self.font_size_slider.setFixedWidth(210)
        self.font_size_slider.setCursor(Qt.PointingHandCursor)
        self.font_size_slider.setToolTip("Lyric canvas font size (11–36 pt)")
        self.font_size_slider.setAccessibleName("Font size")
        self.font_size_slider.setStyleSheet("""
            QSlider { background: transparent; border: none; }
            QSlider::groove:horizontal {
                height: 3px; background: #232529; border: none; border-radius: 1px;
            }
            QSlider::sub-page:horizontal {
                height: 3px; background: #A8A2CE; border: none; border-radius: 1px;
            }
            QSlider::add-page:horizontal {
                height: 3px; background: #232529; border: none; border-radius: 1px;
            }
            QSlider::handle:horizontal {
                width: 12px; height: 12px; margin: -5px 0;
                background: #F4F4F7; border: none; border-radius: 6px;
            }
            QSlider::handle:horizontal:hover { background: #FFFFFF; }
            QSlider::handle:horizontal:pressed { background: #A8A2CE; }
            QSlider:focus {
                background: transparent; border: 1px solid #A8A2CE; border-radius: 5px;
            }
        """)

        self.font_size_value_lbl = QLabel(f"{self.font_size_slider.value()} pt")
        self.font_size_value_lbl.setFixedWidth(42)
        self.font_size_value_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.font_size_value_lbl.setStyleSheet(
            "color: #F4F4F7; font-family: 'Consolas', monospace; font-size: 12px; "
            "font-weight: 600; letter-spacing: 0px; background: transparent;"
        )
        font_size_control = QWidget()
        font_size_control_layout = QHBoxLayout(font_size_control)
        font_size_control_layout.setContentsMargins(0, 0, 0, 0)
        font_size_control_layout.setSpacing(10)
        font_size_control_layout.addWidget(self.font_size_slider, 0, Qt.AlignVCenter)
        font_size_control_layout.addWidget(self.font_size_value_lbl, 0, Qt.AlignVCenter)
        self.font_size_slider.valueChanged.connect(self._on_font_size_changed)
        _add_row(editor_card, editor_card, "editor", "Font size",
                 "Set the lyric canvas type size.", font_size_control, "11 36 pt slider")

        writing_card = _new_surface("editor", "Writing Options")
        self.chk_bold = _toggle_control("Use bold font weight in lyric canvas", self.settings.get("font_bold", True))
        self.chk_bold.toggled.connect(self.update_font_preview)
        _add_row(writing_card, writing_card, "editor", "Bold lyric font",
                 "Use a stronger weight for lyrics.", self.chk_bold)
        self.chk_wrap = _toggle_control("Word wrap long bars", self.settings.get("word_wrap", True))
        _add_row(writing_card, writing_card, "editor", "Word wrap",
                 "Wrap long lyric lines inside the editor.", self.chk_wrap)
        self.chk_gutter = _toggle_control("Show live syllable counter gutter", self.settings.get("show_gutter", True))
        _add_row(writing_card, writing_card, "editor", "Syllable counter gutter",
                 "Show live syllable counts beside lyric lines.", self.chk_gutter)

        cadence_card = _new_surface("editor", "Cadence")
        self.flow_thresh_spin = _spin(self.settings.get("flow_warn_threshold", 6), 3, 12, " syllables")
        _add_row(cadence_card, cadence_card, "editor", "Flow cadence warning jump",
                 "Flag large syllable-count changes between lines.", self.flow_thresh_spin)

        preview_card = _new_surface("editor", "Live Font & Ampersand Preview")
        self.font_preview_lbl = QLabel()
        self.font_preview_lbl.setObjectName("SettingsPreviewStrip")
        self.font_preview_lbl.setTextFormat(Qt.PlainText)
        self.font_preview_lbl.setAlignment(Qt.AlignCenter)
        self.font_preview_lbl.setMinimumHeight(116)
        self.font_preview_lbl.setWordWrap(True)
        self.font_preview_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        preview_row = QWidget()
        preview_row_layout = QVBoxLayout(preview_row)
        preview_row_layout.setContentsMargins(0, 12, 0, 12)
        preview_row_layout.setSpacing(8)
        preview_row_layout.addWidget(SettingsDescriptionLabel(
            "Type sample at the current size and weight. Both ampersands render "
            "in the selected face."
        ))
        preview_row_layout.addWidget(self.font_preview_lbl)
        _register_row(
            preview_row, preview_card, "editor",
            "Live font ampersand preview sample size weight typeface",
        )

        # Rhyme & Highlights
        rhyme_detection = _new_surface("rhyme", "Detection")
        self.rhyme_win_spin = _spin(self.settings.get("rhyme_window", 4), 2, 10, " lines")
        _add_row(rhyme_detection, rhyme_detection, "rhyme", "Rhyme detection range",
                 "Set how far rhyme analysis looks across the lyric.", self.rhyme_win_spin)
        self.granularity_combo = _combo(
            (("Rhyming syllables", "syllable"), ("Whole words", "word")),
            self.settings.get("rhyme_granularity", "syllable"),
        )
        _add_row(rhyme_detection, rhyme_detection, "rhyme", "Highlight granularity",
                 "Highlight matching syllables or whole words.", self.granularity_combo)
        self.debounce_spin = _spin(self.settings.get("debounce_ms", 200), 100, 1000, " ms")
        self.debounce_spin.setSingleStep(50)
        _add_row(rhyme_detection, rhyme_detection, "rhyme", "Analysis refresh delay",
                 "Wait before refreshing rhyme analysis after edits.", self.debounce_spin)
        self.default_rhyme_combo = _combo(
            (("All", "ALL"), ("English", "EN"), ("Malay", "BM"), ("Packs", "PACKS"), ("Slant", "SLANT")),
            self.settings.get("default_rhyme_tab", "ALL"),
        )
        _add_row(rhyme_detection, rhyme_detection, "rhyme", "Default rhyme tab",
                 "Choose the starting filter for the rhyme list.", self.default_rhyme_combo)

        highlight_card = _new_surface("rhyme", "Highlights")
        self.chk_hl_rhymes = _toggle_control("Highlight end and internal rhymes", self.settings.get("highlight_rhymes", True))
        _add_row(highlight_card, highlight_card, "rhyme", "Rhyme highlighting",
                 "Highlight matching end and internal rhymes.", self.chk_hl_rhymes)
        self.chk_multi = _toggle_control("Show multisyllabic rhyme chains", self.settings.get("analysis_multisyllabic", True))
        _add_row(highlight_card, highlight_card, "rhyme", "Multisyllabic rhymes",
                 "Include multisyllabic chains in Analysis results.", self.chk_multi)
        self.chk_hl_near = _toggle_control("Highlight near-rhymes", self.settings.get("highlight_near_rhymes", True))
        _add_row(highlight_card, highlight_card, "rhyme", "Near-rhyme highlighting",
                 "Use a dotted amber underline for near-rhymes.", self.chk_hl_near)
        self.chk_wordplay = _toggle_control("Include wordplay annotations", self.settings.get("highlight_wordplay", True))
        _add_row(highlight_card, highlight_card, "rhyme", "Wordplay annotations",
                 "Show wordplay annotations in rhyme results when available.", self.chk_wordplay)

        # Audio & Workspace
        audio_card = _new_surface("audio", "Workspace Defaults")
        self.autosave_combo = _combo(
            (("Off (Manual Save Only)", 0), ("Every 30 Seconds", 30),
             ("Every 60 Seconds", 60), ("Every 2 Minutes", 120)),
            self.settings.get("autosave_seconds", 0),
        )
        _add_row(audio_card, audio_card, "audio", "Auto-save current track",
                 "Set how often the current lyric is saved automatically.", self.autosave_combo)
        self.def_vol_spin = _spin(self.settings.get("default_volume", 80), 0, 100, " %")
        _add_row(audio_card, audio_card, "audio", "Default beat volume",
                 "Starting playback level for new sessions.", self.def_vol_spin)
        self.chk_scrollbars = _toggle_control(
            "Show page scrollbars", self.settings.get("show_scrollbars", True)
        )
        _add_row(audio_card, audio_card, "audio", "Page scrollbars",
                 "Show vertical scrollbars on pages when content overflows.", self.chk_scrollbars)
        storage_card = _new_surface("audio", "Local Storage")
        btn_open_folder = _pill_button("Open Local Track Vault Folder", self.open_vault_folder)
        _add_row(storage_card, storage_card, "audio", "Track vault",
                 "Open the folder containing local track files.", btn_open_folder)

        # Backup & Sync
        local_backup = _new_surface("backup", "Profile Backup")
        _add_row(local_backup, local_backup, "backup", "Export profile backup",
                 "Save an encrypted .ZIP backup of this profile.",
                 _pill_button("Export .ZIP", self._settings_backup_profile))
        _add_row(local_backup, local_backup, "backup", "Restore backup",
                 "Restore a backup as a new profile.",
                 _pill_button("Restore Backup", self._settings_restore_profile))
        _add_row(local_backup, local_backup, "backup", "Clone profile",
                 "Create a separate copy of the active profile.",
                 _pill_button("Clone Profile", self._settings_clone_profile))

        drive_card = _new_surface("backup", "Google Drive")
        self.gd_status_lbl = SettingsDescriptionLabel()
        self.gd_status_lbl.setMinimumWidth(220)
        self.gd_status_lbl.setMaximumWidth(300)
        _add_row(drive_card, drive_card, "backup", "Sync status",
                 "Connection state and last successful sync.", self.gd_status_lbl)
        _add_row(drive_card, drive_card, "backup", "OAuth client",
                 "Choose the Desktop app OAuth client JSON file.",
                 _pill_button("Choose Client File", self._settings_google_drive_client))
        self.gd_btn_connect = _pill_button("Connect to Google Drive", self._settings_google_drive_connect)
        _add_row(drive_card, drive_card, "backup", "Google Drive account",
                 "Connect or disconnect this profile.", self.gd_btn_connect)
        self.gd_btn_export = _pill_button(
            "Sync Backup", self._settings_google_drive_export
        )
        _add_row(drive_card, drive_card, "backup", "Cloud backup",
                 "Encrypt and upload a profile backup to Google Drive.", self.gd_btn_export)

        # About & Update
        about_card = _new_surface("about", "Nocturne")
        self.version_pill = QLabel(f"Nocturne v{APP_VERSION}")
        self.version_pill.setObjectName("SettingsVersionPill")
        self.version_pill.setAlignment(Qt.AlignCenter)
        _add_row(about_card, about_card, "about", "Version",
                 "Current application build.", self.version_pill)
        notes_row = QWidget()
        notes_row_layout = QVBoxLayout(notes_row)
        notes_row_layout.setContentsMargins(0, 12, 0, 12)
        notes_row_layout.setSpacing(6)
        notes_title = QLabel("Release notes")
        notes_title.setObjectName("SettingsRowTitle")
        notes_title.setTextFormat(Qt.PlainText)
        self.release_notes_lbl = SettingsDescriptionLabel(
            "Nocturne is an offline-first songwriting studio with lyric editing, "
            "rhyme and cadence analysis, and encrypted profile vaults."
        )
        notes_row_layout.addWidget(notes_title)
        notes_row_layout.addWidget(self.release_notes_lbl)
        _register_row(
            notes_row, about_card, "about",
            "Release notes Highlights from the current release. offline-first "
            "songwriting studio lyric editing rhyme cadence encrypted vaults",
        )
        self.btn_check_update = _pill_button(
            "Check for Updates", lambda: self.main_window.check_github_updates(silent=False, dialog=self),
            "SettingsPillButton",
        )
        _add_row(about_card, about_card, "about", "Application updates",
                 "Check GitHub Releases for a newer Nocturne build.", self.btn_check_update)

        self.settings_page_empty = {}
        for key, (_scroll, page_layout) in self.settings_pages.items():
            empty = QLabel("No settings match your search.")
            empty.setObjectName("SettingsPageDescription")
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(100)
            empty.hide()
            page_layout.addStretch(1)
            page_layout.addWidget(empty)
            page_layout.addStretch(1)
            self.settings_page_empty[key] = empty

        self.settings_search.textChanged.connect(self._filter_settings)
        self._refresh_profile_header()
        self._validate_pin_fields()
        self._refresh_drive_status()
        self.update_font_preview()
        self._show_settings_section("profile")

    def _show_settings_section(self, section: str):
        if section not in self.settings_pages:
            return
        scroll = self.settings_pages[section][0]
        self.settings_stack.setCurrentWidget(scroll)
        title, description = self.settings_page_titles.get(section, ("", ""))
        self.settings_heading_title.setText(title)
        self.settings_heading_desc.setText(description)
        self.settings_heading_desc.setVisible(bool(description))
        for key, button in self._settings_nav.items():
            button.setChecked(key == section)
        self._active_settings_section = section

    def _filter_settings(self, text: str):
        query = text.strip().casefold()
        card_matches = {card: False for card in self._settings_cards}
        page_matches = {key: False for key in self.settings_pages}
        for row, card, page_key, search_text in self._settings_rows:
            matches = not query or query in search_text
            row.setVisible(matches)
            if matches:
                card_matches[card] = True
                page_matches[page_key] = True
        for card, has_match in card_matches.items():
            card.setVisible(has_match)
        for key, empty in self.settings_page_empty.items():
            empty.setVisible(bool(query) and not page_matches[key])
        for key, button in self._settings_nav.items():
            button.setVisible(not query or page_matches[key])
        for heading, buttons in self._settings_groups.values():
            heading.setVisible(any(button.isVisible() for button in buttons))
        current = getattr(self, "_active_settings_section", "profile")
        if query and not page_matches.get(current, False):
            next_section = next((key for key, found in page_matches.items() if found), None)
            if next_section is not None:
                self._show_settings_section(next_section)
        if query:
            for scroll, _layout in self.settings_pages.values():
                scroll.verticalScrollBar().setValue(0)

    def _on_font_size_changed(self, value: int):
        value = max(11, min(36, int(value)))
        if hasattr(self, "font_size_value_lbl"):
            self.font_size_value_lbl.setText(f"{value} pt")
        self.update_font_preview()

    def update_font_preview(self):
        fam = self.font_combo.currentText() or "SF Pro"
        sz = self.font_size_slider.value()
        bold = self.chk_bold.isChecked()
        qfont = safe_qfont(fam, sz, bold=bold)
        self.font_preview_lbl.setFont(qfont)
        self.font_preview_lbl.setText(
            "Heavy is the crown & soul\nSusun kata tajam & padu"
        )
        self.font_preview_lbl.updateGeometry()

    def open_vault_folder(self):
        if os.path.exists(self.vault_dir):
            os.startfile(self.vault_dir)

    def reset_defaults(self):
        preserved_ui = {
            k: self.settings[k]
            for k in (
                "left_sidebar_visible", "right_sidebar_visible", "left_sidebar_width",
                "right_sidebar_width", "live_rhyme_enabled", "auto_lock_minutes",
                "analysis_multisyllabic", "highlight_wordplay", "default_rhyme_tab",
            )
            if k in self.settings
        }
        self.settings = dict(DEFAULT_STUDIO_SETTINGS)
        self.settings.update(preserved_ui)
        self.font_size_slider.setValue(self.settings.get("font_size", 15))
        self.chk_scrollbars.setChecked(bool(self.settings.get("show_scrollbars", True)))
        self.on_apply(self.settings)
        self.accept()

    def save_and_apply(self):
        chosen_font = self.font_combo.currentText() or "SF Pro"
        self.settings.update({
            "font_family": chosen_font,
            "font_size": self.font_size_slider.value(),
            "font_bold": self.chk_bold.isChecked(),
            "word_wrap": self.chk_wrap.isChecked(),
            "show_gutter": self.chk_gutter.isChecked(),
            "flow_warn_threshold": self.flow_thresh_spin.value(),
            "rhyme_window": self.rhyme_win_spin.value(),
            "rhyme_granularity": self.granularity_combo.currentData() or "syllable",
            "debounce_ms": self.debounce_spin.value(),
            "highlight_rhymes": self.chk_hl_rhymes.isChecked(),
            "highlight_near_rhymes": self.chk_hl_near.isChecked(),
            "analysis_multisyllabic": self.chk_multi.isChecked(),
            "highlight_wordplay": self.chk_wordplay.isChecked(),
            "default_rhyme_tab": self.default_rhyme_combo.currentData() or "ALL",
            "autosave_seconds": self.autosave_combo.currentData(),
            "auto_lock_minutes": self.auto_lock_combo.currentData(),
            "default_volume": self.def_vol_spin.value(),
            "show_scrollbars": self.chk_scrollbars.isChecked(),
        })
        self.on_apply(self.settings)
        self.accept()

    def accept(self):
        super().accept()

    def reject(self):
        self._restore_unapplied_controls()
        super().reject()

    def _restore_unapplied_controls(self):
        cfg = self.main_window.studio_settings
        self.settings = dict(cfg)
        self.font_combo.setCurrentText(cfg.get("font_family", "SF Pro"))
        self.font_size_slider.setValue(cfg.get("font_size", 15))
        self.chk_bold.setChecked(bool(cfg.get("font_bold", True)))
        self.chk_wrap.setChecked(bool(cfg.get("word_wrap", True)))
        self.chk_gutter.setChecked(bool(cfg.get("show_gutter", True)))
        self.flow_thresh_spin.setValue(cfg.get("flow_warn_threshold", 6))
        self.rhyme_win_spin.setValue(cfg.get("rhyme_window", 4))
        granularity_index = self.granularity_combo.findData(cfg.get("rhyme_granularity", "syllable"))
        self.granularity_combo.setCurrentIndex(max(0, granularity_index))
        self.debounce_spin.setValue(cfg.get("debounce_ms", 200))
        self.chk_hl_rhymes.setChecked(bool(cfg.get("highlight_rhymes", True)))
        self.chk_hl_near.setChecked(bool(cfg.get("highlight_near_rhymes", True)))
        self.chk_multi.setChecked(bool(cfg.get("analysis_multisyllabic", True)))
        self.chk_wordplay.setChecked(bool(cfg.get("highlight_wordplay", True)))
        rhyme_index = self.default_rhyme_combo.findData(cfg.get("default_rhyme_tab", "ALL"))
        self.default_rhyme_combo.setCurrentIndex(max(0, rhyme_index))
        autosave_index = self.autosave_combo.findData(cfg.get("autosave_seconds", 0))
        self.autosave_combo.setCurrentIndex(max(0, autosave_index))
        self.auto_lock_combo.setCurrentIndex(
            max(0, self.auto_lock_combo.findData(cfg.get("auto_lock_minutes", 0)))
        )
        self.def_vol_spin.setValue(cfg.get("default_volume", 80))
        self.chk_scrollbars.setChecked(bool(cfg.get("show_scrollbars", True)))
        self.update_font_preview()

    def _refresh_profile_header(self):
        self.prof_name_lbl.setText(self.profile_name.replace("_", " "))
        self.prof_avatar_lbl.setPixmap(
            build_circular_avatar_pixmap(self.profile_dir, self.profile_name, size=56, border_width=1)
        )
        vault = os.path.join(self.profile_dir, "tracks_vault")
        tracks = len([f for f in os.listdir(vault) if f.endswith(".json")]) if os.path.isdir(vault) else 0
        security = "PIN protected" if is_profile_locked(self.profile_dir) else "No PIN"
        track_word = "track" if tracks == 1 else "tracks"
        self.prof_stats_lbl.setText(f"{tracks} {track_word}  ·  {security}")
        self.prof_vault_lbl.setText(self.profile_dir)
        self.prof_vault_lbl.setToolTip(f"Vault: {self.profile_dir}")
        self.prof_btn_clear_avatar.setEnabled(os.path.exists(get_profile_avatar_path(self.profile_dir)))

    def _settings_choose_avatar(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Profile Avatar", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not path:
            return
        if not save_profile_avatar_image(self.profile_dir, path):
            NocturneMessageBox.warning(self, "Invalid Image", "Could not load that image.")
        self._refresh_profile_header()
        self.main_window._refresh_profile_button()

    def _settings_remove_avatar(self):
        try:
            os.remove(get_profile_avatar_path(self.profile_dir))
        except OSError:
            pass
        self._refresh_profile_header()
        self.main_window._refresh_profile_button()

    def _settings_rename_profile(self):
        safe = safe_profile_name(self.prof_rename_input.text())
        if not safe:
            NocturneMessageBox.warning(self, "Invalid Name", "Please enter a valid profile name.")
            return
        if safe == self.profile_name:
            return
        if profile_name_taken(self.profiles_root, safe, ignore=self.profile_name):
            warn_duplicate_profile(self, safe)
            return
        try:
            unreadable = self.main_window.rename_active_profile(safe)
        except Exception as error:
            NocturneMessageBox.critical(self, "Rename Failed", str(error))
            return
        self.profile_name = safe
        self.profile_dir = self.main_window.profile_dir
        self.vault_dir = self.main_window.vault_dir
        self.profiles_root = self.main_window.profiles_root
        self.prof_rename_input.setText(safe)
        self._refresh_profile_header()
        note = f"\n\nWarning: {unreadable} file(s) could not be re-keyed." if unreadable else ""
        NocturneMessageBox.information(self, "Renamed", f"Profile renamed to '{safe}'." + note)

    def _validate_pin_fields(self):
        locked = is_profile_locked(self.profile_dir)
        self.prof_pin_current.setVisible(locked)
        self.prof_btn_set_pin.setText("Change PIN" if locked else "Set PIN")
        pin, confirm = self.prof_pin_input.text(), self.prof_pin_confirm.text()
        problem = nsec.new_pin_problem(pin, confirm)
        has_current = not locked or bool(self.prof_pin_current.text())
        self.prof_btn_set_pin.setEnabled(not problem and has_current)
        self.prof_btn_remove_pin.setVisible(locked)
        self.prof_btn_remove_pin.setEnabled(locked and has_current)
        if not (pin or confirm):
            self.prof_pin_hint.setText("4–8 digits unlock with PIN boxes; anything else is a passphrase.")
        else:
            self.prof_pin_hint.setText(problem or ("Looks good." if has_current else "Enter your current PIN."))

    def _current_pin_ok(self) -> bool:
        meta = get_profile_meta(self.profile_dir)
        if not meta.get("pin_hash") or nsec.check_pin(self.prof_pin_current.text(), meta["pin_hash"]):
            return True
        self.prof_pin_current.clear()
        self.prof_pin_hint.setText("The current PIN is incorrect.")
        return False

    def _apply_pin_change(self, new_pin: str | None, done: str):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.main_window.change_active_pin(new_pin)
        except Exception as error:
            QApplication.restoreOverrideCursor()
            NocturneMessageBox.critical(self, "PIN Not Changed", str(error))
            return
        QApplication.restoreOverrideCursor()
        for field in (self.prof_pin_current, self.prof_pin_input, self.prof_pin_confirm):
            field.clear()
        self._validate_pin_fields()
        self._refresh_profile_header()
        NocturneMessageBox.information(self, "Security Updated", done)

    def _settings_set_pin(self):
        pin = self.prof_pin_input.text()
        if nsec.new_pin_problem(pin, self.prof_pin_confirm.text()) or not self._current_pin_ok():
            return
        self._apply_pin_change(
            pin, "PIN saved and your vault files were re-encrypted. If you forget it, they can't be recovered."
        )

    def _settings_remove_pin(self):
        if not self._current_pin_ok():
            return
        answer = NocturneMessageBox.question(
            self, "Remove PIN",
            "Without a PIN, anyone with access to this computer can open the profile. Remove it?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self._apply_pin_change(None, "PIN removed.")

    def _settings_backup_profile(self):
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Profile Backup", f"NOCTURNE_Backup_{self.profile_name}_{stamp}.zip",
            "ZIP Archive (*.zip)",
        )
        if not path:
            return
        if os.path.abspath(path).startswith(os.path.abspath(self.profile_dir) + os.sep):
            NocturneMessageBox.warning(self, "Backup", "Save the backup outside the profile folder.")
            return
        if not self.main_window.flush_profile_to_disk():
            NocturneMessageBox.warning(self, "Backup", "The current track could not be saved first.")
            return
        try:
            blob = nsec.build_profile_zip(self.profile_dir, self.profile_name)
            with open(path, "wb") as handle:
                handle.write(blob)
            NocturneMessageBox.information(self, "Backup Complete", f"Profile backed up to:\n{path}")
        except Exception as error:
            NocturneMessageBox.critical(self, "Backup Failed", str(error))

    def _settings_restore_profile(self):
        try:
            restore_profile_backup(self, self.profiles_root)
        finally:
            activate_profile_key(self.profile_dir)

    def _settings_clone_profile(self):
        if count_profiles(self.profiles_root) >= MAX_PROFILES:
            warn_profile_limit(self)
            return
        name, ok = QInputDialog.getText(
            self, "Clone Profile", "Enter name for cloned profile:", text=f"{self.profile_name}_Copy"
        )
        safe = safe_profile_name(name) if ok else ""
        if not safe:
            return
        if profile_name_taken(self.profiles_root, safe):
            warn_duplicate_profile(self, safe)
            return
        if not self.main_window.flush_profile_to_disk():
            NocturneMessageBox.warning(self, "Clone", "The current track could not be saved first.")
            return
        target = os.path.join(self.profiles_root, safe)
        detail = ""
        try:
            shutil.copytree(
                self.profile_dir, target,
                ignore=shutil.ignore_patterns(nsec.DRIVE_STATE_FILE, nsec.REKEY_DIR + "*"),
            )
            unreadable = rekey_moved_profile(self.profile_dir, target, copied=True)
            if unreadable:
                detail = f"\n\nWarning: {unreadable} file(s) could not be re-keyed."
        except Exception as error:
            if os.path.isdir(target):
                shutil.rmtree(target, ignore_errors=True)  # a half-made clone is unusable
            NocturneMessageBox.critical(self, "Clone Failed", str(error))
            return
        finally:
            activate_profile_key(self.profile_dir)
        NocturneMessageBox.information(self, "Cloned", f"Created cloned profile '{safe}'." + detail)

    def _settings_delete_profile(self):
        if count_profiles(self.profiles_root) <= 1:
            NocturneMessageBox.warning(self, "Cannot Delete", "You must keep at least one profile.")
            return
        meta = get_profile_meta(self.profile_dir)
        if meta.get("pin_hash"):
            prompt = PinPromptDialog(self, self.profile_name, meta["pin_hash"], meta.get("pin_style", 0))
            if prompt.exec() != QDialog.Accepted:
                return
        reply = NocturneMessageBox.question(
            self, "Delete Profile",
            f"Permanently delete profile '{self.profile_name}' and all its tracks?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.delete_requested = True
            self.reject()

    # ----- Google Drive -----

    @staticmethod
    def _drive_client_path() -> str:
        return str(get_user_data_dir() / "google_oauth_client.json")

    def _drive_state(self) -> dict:
        data = read_encrypted_profile_json(
            os.path.join(self.profile_dir, nsec.DRIVE_STATE_FILE), self.profile_dir, default={}
        )
        return data if isinstance(data, dict) else {}

    def _save_drive_state(self, state: dict):
        write_encrypted_profile_json(
            os.path.join(self.profile_dir, nsec.DRIVE_STATE_FILE), state, self.profile_dir
        )

    def _refresh_drive_status(self):
        has_client = os.path.exists(self._drive_client_path())
        state = self._drive_state()
        connected = has_client and bool(state.get("refresh_token"))
        if not has_client:
            text = "● Not set up. Choose the 'Desktop app' OAuth client file from Google Cloud Console."
        elif connected:
            text = "● Connected"
        else:
            text = "○ Not connected"
        text += f"\nLast synced: {state.get('last_synced') or 'never'}"
        self.gd_status_lbl.setText(text)
        self.gd_btn_connect.setText("Disconnect" if connected else "Connect to Google Drive")
        self.gd_btn_connect.setEnabled(has_client)
        self.gd_btn_export.setEnabled(connected)

    def _settings_google_drive_client(self):
        path, _ = QFileDialog.getOpenFileName(self, "OAuth Client File", "", "JSON (*.json)")
        if not path:
            return
        try:
            ndrive.load_client_config(path)
            shutil.copyfile(path, self._drive_client_path())
        except (ndrive.DriveError, OSError) as error:
            NocturneMessageBox.warning(self, "Google Drive", str(error))
        self._refresh_drive_status()

    def _settings_google_drive_connect(self):
        state = self._drive_state()
        try:
            if state.get("refresh_token"):
                token = state.pop("refresh_token")
                self._save_drive_state(state)
                try:
                    DriveTask.run_modal(self, "Disconnecting…", lambda _p, _c: ndrive.revoke(token))
                except ndrive.DriveError:
                    NocturneMessageBox.information(
                        self, "Google Drive",
                        "Signed out on this computer, but Google couldn't be reached to revoke access.",
                    )
            else:
                client = ndrive.load_client_config(self._drive_client_path())
                state["refresh_token"] = DriveTask.run_modal(
                    self, "Finish signing in using your web browser…",
                    lambda _progress, cancelled: ndrive.sign_in(client, webbrowser.open, cancelled),
                )
                self._save_drive_state(state)
        except Exception as error:
            NocturneMessageBox.warning(self, "Google Drive", str(error))
        self._refresh_drive_status()

    def _settings_google_drive_export(self):
        phrase = ask_backup_passphrase(self)
        if phrase is None:
            return
        if not self.main_window.flush_profile_to_disk():
            NocturneMessageBox.warning(self, "Google Drive", "The current track could not be saved first.")
            return
        state = self._drive_state()
        try:
            client = ndrive.load_client_config(self._drive_client_path())
            blob = nsec.build_profile_zip(self.profile_dir, self.profile_name)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"NOCTURNE_Backup_{self.profile_name}_{stamp}.zip.enc"
            refresh_token = state.get("refresh_token", "")

            def _job(progress, cancelled):
                sealed = nsec.encrypt_archive(blob, phrase)
                token = ndrive.access_token(client, refresh_token)
                folder = ndrive.ensure_backup_folder(token)
                return ndrive.upload(token, folder, filename, sealed, progress, cancelled)

            DriveTask.run_modal(self, "Encrypting and uploading backup…", _job, determinate=True)
            state["last_synced"] = datetime.now().strftime("%d %b %Y • %I:%M %p")
            self._save_drive_state(state)
            NocturneMessageBox.information(
                self, "Google Drive", f"Uploaded to '{ndrive.FOLDER_NAME}':\n{filename}"
            )
        except ndrive.DriveAuthExpired as error:
            state.pop("refresh_token", None)
            self._save_drive_state(state)
            NocturneMessageBox.warning(self, "Google Drive", str(error))
        except Exception as error:
            NocturneMessageBox.warning(self, "Google Drive", str(error))
        self._refresh_drive_status()


# =====================================================================
# ABOUT & UPDATE DIALOG
# =====================================================================
def _about_icon_pixmap(kind: str, size: int = 28) -> QPixmap:
    """Monochrome line-art row icons for the About window (Obsidian-style)."""
    glyphs = {
        "updates": (
            '<path d="M22 4v6h-6"/>'
            '<path d="M19.7 14.6A8.6 8.6 0 1 1 17.5 7.2L22 10"/>'
        ),
        "info": (
            '<circle cx="12" cy="12" r="8.6"/>'
            '<path d="M12 11.2v5.4"/>'
            '<circle cx="12" cy="7.9" r="1.05" fill="#8E939E" stroke="none"/>'
        ),
        "notes": (
            '<path d="M14 2.5H6.5v19h11V8z"/>'
            '<path d="M14 2.5V8h5.5"/>'
            '<path d="M9.5 12.5h5M9.5 16h5"/>'
        ),
        "repo": (
            '<path d="M16 18l6-6-6-6"/>'
            '<path d="M8 6l-6 6 6 6"/>'
        ),
    }
    glyph = glyphs.get(kind, glyphs["info"])
    px = size * 2
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" viewBox="0 0 24 24">'
        f'<g fill="none" stroke="#8E939E" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round">{glyph}</g></svg>'
    )
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(painter, QRectF(0, 0, px, px))
    painter.end()
    pm.setDevicePixelRatio(2.0)
    return pm


class _AutoResizeLabel(QLabel):
    """Label that re-fits its frameless window when its text reflows the layout."""

    def setText(self, text):
        super().setText(text)
        win = self.window()
        if win is not None and win.isVisible():
            QTimer.singleShot(0, win.adjustSize)


_VERSION_PILL_QSS = """
    background-color: #232529; border: 1px solid #232529; color: #F4F4F7;
    border-radius: 8px; padding: 3px 10px;
    font-family: 'Consolas', monospace; font-size: 10px; font-weight: 700;
"""
_VERSION_PILL_UPDATE_QSS = """
    background-color: #232529; border: 1px solid #5B5478; color: #FFFFFF;
    border-radius: 8px; padding: 3px 10px;
    font-family: 'Consolas', monospace; font-size: 10px; font-weight: 800;
"""

_ABOUT_QSS = """
QFrame#AboutWindowCard {
    background: #0E0E13; border: 1px solid #232529; border-radius: 12px;
}
QFrame#AboutHeader { background: transparent; border: none; }
QLabel#AboutName {
    color: #FFFFFF; font-size: 30px; font-weight: 800;
    letter-spacing: -0.01em; background: transparent;
}
QLabel#AboutVersion {
    color: #8E939E; font-size: 13px; letter-spacing: 0px; background: transparent;
}
QFrame#AboutCard {
    background: #16171A; border: 1px solid #232529; border-radius: 10px;
}
QLabel#AboutIcon { background: transparent; border: none; }
QLabel#AboutRowTitle {
    color: #F4F4F7; font-size: 13px; font-weight: 600;
    letter-spacing: 0px; background: transparent;
}
QLabel#AboutRowDesc {
    color: #8E939E; font-size: 12px; line-height: 1.45;
    letter-spacing: 0px; background: transparent;
}
QFrame#AboutHairline { background: #232529; border: none; max-height: 1px; }
QLabel#AboutCredits {
    color: #6E727A; font-size: 11px; letter-spacing: 0px; background: transparent;
}
QPushButton#AboutCloseBtn {
    background: transparent; border: none; border-radius: 8px;
    color: #8E939E; font-size: 16px; min-width: 30px; min-height: 30px; padding: 0px;
}
QPushButton#AboutCloseBtn:hover { background: #232529; color: #FFFFFF; }
QPushButton#AboutCloseBtn:focus { background: #232529; color: #FFFFFF; }
QPushButton#AboutPrimaryBtn {
    background: #A8A2CE; color: #0E0E13; border: 1px solid transparent;
    border-radius: 8px; padding: 7px 16px; min-height: 20px;
    font-size: 13px; font-weight: 700; letter-spacing: 0px;
}
QPushButton#AboutPrimaryBtn:hover { background: #C9C4E8; }
QPushButton#AboutPrimaryBtn:pressed { background: #8C86B4; }
QPushButton#AboutPrimaryBtn:focus { border-color: #F4F4F7; }
QPushButton#AboutOutlineBtn {
    background: #1B1C21; color: #F4F4F7; border: 1px solid #232529;
    border-radius: 8px; padding: 7px 16px; min-height: 20px;
    font-size: 13px; font-weight: 600; letter-spacing: 0px;
}
QPushButton#AboutOutlineBtn:hover { background: #232529; border-color: #34363D; color: #FFFFFF; }
QPushButton#AboutOutlineBtn:pressed { background: #16171A; }
QPushButton#AboutOutlineBtn:focus { border-color: #A8A2CE; }
QPushButton#AboutPrimaryBtn:disabled, QPushButton#AboutOutlineBtn:disabled {
    background: #141519; color: #6E727A; border: 1px solid #232529;
}
"""


class AboutUpdateDialog(QDialog):
    """Obsidian-style About & Update window: centred hero plus info rows."""

    def __init__(self, parent):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.parent_window = parent
        self._latest_release_info = getattr(parent, "_latest_release_info", None)

        self.setWindowTitle("About Nocturne")
        self.setWindowIcon(get_nocturne_app_icon())
        self.setModal(True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("AboutUpdateDialog")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._card = QFrame()
        self._card.setObjectName("AboutWindowCard")
        outer.addWidget(self._card)

        self._root = QVBoxLayout(self._card)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        # Frameless title strip: drag surface plus a quiet close control.
        self._header = _DialogDragHeader(self)
        self._header.setObjectName("AboutHeader")
        self._header.setFixedHeight(44)
        head = QHBoxLayout(self._header)
        head.setContentsMargins(0, 0, 8, 0)
        head.addStretch(1)
        self._close_btn = QPushButton("×")
        self._close_btn.setObjectName("AboutCloseBtn")
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setAutoDefault(False)
        self._close_btn.setDefault(False)
        self._close_btn.setToolTip("Close")
        self._close_btn.setAccessibleName("Close about window")
        self._close_btn.clicked.connect(self.reject)
        head.addWidget(self._close_btn)
        self._root.addWidget(self._header)

        self._row_index = 0
        self.build_ui()

        self.setStyleSheet(_ABOUT_QSS)
        self.setFixedWidth(520)

    def build_ui(self):
        # --- Centred hero: logo, name, version (Obsidian info design) ---
        hero = QVBoxLayout()
        hero.setContentsMargins(24, 0, 24, 0)
        hero.setSpacing(0)

        logo = QLabel()
        logo.setPixmap(create_nocturne_icon_pixmap(112))
        logo.setFixedSize(112, 112)
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("background: transparent; border: none;")
        hero.addWidget(logo, 0, Qt.AlignHCenter)
        hero.addSpacing(16)

        name_lbl = QLabel("Nocturne")
        name_lbl.setObjectName("AboutName")
        name_lbl.setAlignment(Qt.AlignCenter)
        hero.addWidget(name_lbl)
        hero.addSpacing(6)

        version_lbl = QLabel(f"Version {APP_VERSION}")
        version_lbl.setObjectName("AboutVersion")
        version_lbl.setAlignment(Qt.AlignCenter)
        hero.addWidget(version_lbl)
        hero.addSpacing(22)
        self._root.addLayout(hero)

        # --- Information rows card -------------------------------------
        rows_card = QFrame()
        rows_card.setObjectName("AboutCard")
        self._rows_lay = QVBoxLayout(rows_card)
        self._rows_lay.setContentsMargins(18, 6, 18, 6)
        self._rows_lay.setSpacing(0)

        self.btn_check_update = QPushButton("↻ Check for Updates")
        self.btn_check_update.setObjectName("AboutPrimaryBtn")
        self.btn_check_update.setCursor(Qt.PointingHandCursor)
        self.btn_check_update.clicked.connect(
            lambda: self.parent_window.check_github_updates(silent=False, dialog=self))
        update_col = self._add_row(
            "updates", "Software updates",
            "Check GitHub Releases for a newer Nocturne build.",
            self.btn_check_update)

        self.version_pill = QLabel(f"v{APP_VERSION}")
        self.version_pill.setStyleSheet(_VERSION_PILL_QSS)
        update_col.addWidget(self.version_pill, 0, Qt.AlignLeft)

        self._add_row(
            "info", "About Nocturne",
            "Nocturne is a private, offline-first songwriting studio for lyricists and "
            "songwriters — rhyme scheme analysis, cadence mapping, syllable density "
            "visualization and PIN-encrypted profile vaults, all running locally with "
            "no cloud dependencies.")

        notes_col = self._add_row("notes", "Release notes", None)
        self.release_notes_lbl = _AutoResizeLabel(
            "Nocturne is an offline-first songwriting studio with lyric editing, "
            "rhyme and cadence analysis, and encrypted profile vaults.")
        self.release_notes_lbl.setObjectName("AboutRowDesc")
        self.release_notes_lbl.setWordWrap(True)
        notes_col.addWidget(self.release_notes_lbl)

        btn_visit = QPushButton("Visit")
        btn_visit.setObjectName("AboutOutlineBtn")
        btn_visit.setCursor(Qt.PointingHandCursor)
        btn_visit.clicked.connect(
            lambda: webbrowser.open(f"https://github.com/{GITHUB_REPO}"))
        self._add_row(
            "repo", "Official repository",
            "Source code, issue tracker and release archives on GitHub.", btn_visit)

        card_wrap = QHBoxLayout()
        card_wrap.setContentsMargins(24, 0, 24, 0)
        card_wrap.addWidget(rows_card)
        self._root.addLayout(card_wrap)

        # --- Credits ---------------------------------------------------
        self._root.addSpacing(16)
        credits = QLabel("© 2026 • Made by Adan, vibe-coded with AI")
        credits.setObjectName("AboutCredits")
        credits.setAlignment(Qt.AlignCenter)
        self._root.addWidget(credits)
        self._root.addSpacing(20)

        # If a silent check already found an update, reflect it at open.
        if self._latest_release_info and self._latest_release_info.get("has_update"):
            tag = self._latest_release_info.get("latest_tag", "New")
            self.version_pill.setText(f"▲ {tag} AVAILABLE")
            self.version_pill.setStyleSheet(_VERSION_PILL_UPDATE_QSS)

    def _add_row(self, icon_kind, title, desc, button=None):
        """One icon/title/description(+action) row inside the info card."""
        if self._row_index:
            hair = QFrame()
            hair.setObjectName("AboutHairline")
            hair.setFixedHeight(1)
            self._rows_lay.addWidget(hair)
        self._row_index += 1

        grid = QGridLayout()
        grid.setContentsMargins(0, 14, 0, 14)
        grid.setHorizontalSpacing(14)
        grid.setColumnStretch(1, 1)

        icon = QLabel()
        icon.setObjectName("AboutIcon")
        icon.setPixmap(_about_icon_pixmap(icon_kind))
        icon.setFixedSize(28, 28)
        grid.addWidget(icon, 0, 0, Qt.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(4)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("AboutRowTitle")
        col.addWidget(title_lbl)
        if isinstance(desc, str):
            desc_lbl = QLabel(desc)
            desc_lbl.setObjectName("AboutRowDesc")
            desc_lbl.setWordWrap(True)
            col.addWidget(desc_lbl)
        elif desc is not None:
            col.addWidget(desc)
        grid.addLayout(col, 0, 1)

        if button is not None:
            grid.addWidget(button, 0, 2, Qt.AlignVCenter)

        self._rows_lay.addLayout(grid)
        return col


# =====================================================================
# NEW STUDIO PROFILE — frameless creator card matching the picker chrome
# =====================================================================
_NEW_PROFILE_QSS = """
QFrame#NewProfileCard {
    background: #0E0E13; border: 1px solid #232529; border-radius: 14px;
}
QFrame#NewProfileHeader { background: transparent; border: none; }
QLabel#NewProfileTitle {
    color: #F4F4F7; font-size: 14px; font-weight: 700;
    letter-spacing: 0px; background: transparent;
}
QLabel#NewProfileError {
    color: #F0A1AC; font-size: 11px; font-weight: 600;
    letter-spacing: 0px; background: transparent;
}
QPushButton#NewProfileCloseBtn {
    background: transparent; border: 1px solid transparent; border-radius: 8px;
    color: #8E939E; font-size: 16px; font-weight: 400; padding: 0px;
}
QPushButton#NewProfileCloseBtn:hover {
    background: #232529; border-color: transparent; color: #FFFFFF;
}
QPushButton#NewProfileCloseBtn:focus { border-color: #34363D; color: #FFFFFF; }
QLineEdit#NewProfileName {
    background: #16171A; border: 1px solid #232529; border-radius: 10px;
    color: #F4F4F7; padding: 10px 14px; font-size: 14px;
    selection-background-color: #34363D; selection-color: #FFFFFF;
}
QLineEdit#NewProfileName:focus { border-color: #34363D; }
QPushButton#NewProfileAvatarBtn {
    background: transparent; border: 1px solid #232529; border-radius: 8px;
    color: #B9BBBF; font-size: 12px; font-weight: 600;
    padding: 7px 14px; min-height: 16px;
}
QPushButton#NewProfileAvatarBtn:hover {
    background: #16171A; border-color: #34363D; color: #F4F4F7;
}
QPushButton#NewProfileAvatarBtn:focus { border-color: #A8A2CE; }
QPushButton#NewProfileCancelBtn {
    background: transparent; border: 1px solid #232529; border-radius: 8px;
    color: #B9BBBF; font-size: 13px; font-weight: 600;
    padding: 8px 16px; min-height: 18px;
}
QPushButton#NewProfileCancelBtn:hover {
    background: #16171A; border-color: #34363D; color: #F4F4F7;
}
QPushButton#NewProfileCancelBtn:focus { border-color: #34363D; color: #FFFFFF; }
QPushButton#NewProfileCreateBtn {
    background: #A8A2CE; border: 1px solid #C9C4E8; border-radius: 8px;
    color: #0E0E13; font-size: 13px; font-weight: 700;
    padding: 8px 16px; min-height: 18px;
}
QPushButton#NewProfileCreateBtn:hover {
    background: #C9C4E8; border-color: #C9C4E8; color: #0E0E13;
}
QPushButton#NewProfileCreateBtn:pressed {
    background: #8C86B4; border-color: #8C86B4; color: #0E0E13;
}
QPushButton#NewProfileCreateBtn:focus { border-color: #F4F4F7; }
"""


class NewProfileDialog(QDialog):
    """Frameless creator card for a new studio profile.

    It mirrors the profile picker it opens from: same rounded #0E0E13 card,
    a drag-header with the app mark, and the app accent on the commit button.
    """

    AVATAR_SIZE = 72

    def __init__(self, parent, profiles_root: str):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.profiles_root = profiles_root
        self.chosen_avatar = ""

        self.setWindowTitle("New Studio Profile")
        self.setWindowIcon(get_nocturne_app_icon())
        self.setModal(True)
        # Frameless + translucent so the painted card's rounded corners show
        # the app behind them instead of a native window frame.
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("NewProfileDialog")
        self.setFixedWidth(392)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._card = QFrame()
        self._card.setObjectName("NewProfileCard")
        outer.addWidget(self._card)

        root = QVBoxLayout(self._card)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addLayout(self._build_body())

        self.setStyleSheet(_NEW_PROFILE_QSS)
        self.adjustSize()

    # ---- chrome -----------------------------------------------------
    def _build_header(self):
        header = _DialogDragHeader(self)
        header.setObjectName("NewProfileHeader")
        header.setFixedHeight(46)
        head = QHBoxLayout(header)
        # Left inset matches the body gutter so the mark sits on the same
        # vertical line as the avatar and the name field.
        head.setContentsMargins(24, 0, 10, 0)
        head.setSpacing(9)

        mark = QLabel()
        mark.setPixmap(create_nocturne_icon_pixmap(20))
        mark.setFixedSize(20, 20)
        mark.setStyleSheet("background: transparent; border: none;")
        head.addWidget(mark, 0, Qt.AlignVCenter)

        title = QLabel("New Studio Profile")
        title.setObjectName("NewProfileTitle")
        head.addWidget(title, 0, Qt.AlignVCenter)
        head.addStretch(1)

        self._close_btn = QPushButton("×")
        self._close_btn.setObjectName("NewProfileCloseBtn")
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setAutoDefault(False)
        self._close_btn.setDefault(False)
        self._close_btn.setToolTip("Close")
        self._close_btn.setAccessibleName("Close new profile window")
        self._close_btn.clicked.connect(self.reject)
        head.addWidget(self._close_btn, 0, Qt.AlignVCenter)
        return header

    def _build_body(self):
        body = QVBoxLayout()
        # 24px gutters match the picker this card opens from; the top inset is
        # small because the header already carries the breathing room. The
        # footer owns the bottom inset so its buttons clear the rounded corner.
        body.setContentsMargins(24, 0, 24, 0)
        body.setSpacing(0)

        self.preview_lbl = QLabel()
        self.preview_lbl.setFixedSize(self.AVATAR_SIZE, self.AVATAR_SIZE)
        self.preview_lbl.setCursor(Qt.PointingHandCursor)
        self.preview_lbl.setToolTip("Click to choose a profile avatar")
        self.preview_lbl.setAccessibleName("Profile avatar preview")
        self.preview_lbl.setPixmap(
            build_circular_avatar_pixmap(
                "", "NX", size=self.AVATAR_SIZE, border_width=2
            )
        )
        self.preview_lbl.mousePressEvent = lambda _event: self._pick_avatar()
        body.addWidget(self.preview_lbl, 0, Qt.AlignHCenter)
        body.addSpacing(12)

        self.btn_pick = QPushButton("Choose Avatar (Optional)")
        self.btn_pick.setObjectName("NewProfileAvatarBtn")
        self.btn_pick.setCursor(Qt.PointingHandCursor)
        self.btn_pick.setAutoDefault(False)
        self.btn_pick.setAccessibleName("Choose avatar image")
        self.btn_pick.clicked.connect(self._pick_avatar)
        body.addWidget(self.btn_pick, 0, Qt.AlignHCenter)
        body.addSpacing(20)

        self.name_inp = QLineEdit()
        self.name_inp.setObjectName("NewProfileName")
        self.name_inp.setPlaceholderText("Enter artist or profile name...")
        self.name_inp.setMaxLength(64)
        self.name_inp.setAccessibleName("Profile name")
        self.name_inp.textChanged.connect(self._on_name_changed)
        self.name_inp.returnPressed.connect(self._try_create)
        body.addWidget(self.name_inp)

        # Reserved slot: the message appears without the card resizing, and
        # wraps instead of clipping if a font or locale makes it long.
        self.err_lbl = QLabel("")
        self.err_lbl.setObjectName("NewProfileError")
        self.err_lbl.setFixedHeight(32)
        self.err_lbl.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.err_lbl.setWordWrap(True)
        self.err_lbl.setTextInteractionFlags(Qt.NoTextInteraction)
        body.addSpacing(6)
        body.addWidget(self.err_lbl)
        body.addSpacing(8)

        # The pair lives in its own row widget so the layout can right-align
        # it by its natural width instead of stretching it across the card.
        footer_host = QWidget()
        footer = QHBoxLayout(footer_host)
        footer.setSpacing(8)
        footer.setContentsMargins(0, 0, 0, 20)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("NewProfileCancelBtn")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setAutoDefault(False)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_create = QPushButton("Create Profile")
        self.btn_create.setObjectName("NewProfileCreateBtn")
        self.btn_create.setCursor(Qt.PointingHandCursor)
        self.btn_create.setAutoDefault(True)
        self.btn_create.setDefault(True)
        self.btn_create.clicked.connect(self._try_create)
        for btn in (self.btn_cancel, self.btn_create):
            # Natural width each, so the pair hugs the right edge of the card.
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        footer.addWidget(self.btn_cancel)
        footer.addWidget(self.btn_create)
        body.addWidget(footer_host, 0, Qt.AlignRight)
        return body

    # ---- behaviour ---------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        self._centre_on_parent()
        self.name_inp.setFocus()

    def _centre_on_parent(self):
        host = self.parentWidget()
        screen = (host.window().screen() if host is not None else None) or self.screen()
        if host is not None:
            anchor = host.window().frameGeometry()
        elif screen is not None:
            anchor = screen.availableGeometry()
        else:
            return
        frame = self.frameGeometry()
        frame.moveCenter(anchor.center())
        if screen is not None:
            # Never let the card cross the usable screen edge on small displays.
            bounds = screen.availableGeometry().adjusted(8, 8, -8, -8)
            frame.moveLeft(min(max(frame.left(), bounds.left()), bounds.right() - frame.width()))
            frame.moveTop(min(max(frame.top(), bounds.top()), bounds.bottom() - frame.height()))
        self.move(frame.topLeft())

    def profile_dir_name(self) -> str:
        """Folder-safe form of the typed name (same rule the picker uses)."""
        return "".join(
            c for c in self.name_inp.text().strip() if c.isalnum() or c in (" ", "_", "-")
        ).strip().replace(" ", "_")

    def _name_taken(self) -> bool:
        typed = self.profile_dir_name()
        return bool(typed) and profile_name_taken(self.profiles_root, typed)

    def _on_name_changed(self, _text):
        self.err_lbl.setText(
            "That name is already in use. Pick another one."
            if self._name_taken() else ""
        )
        self._refresh_preview()

    def _refresh_preview(self):
        size = self.AVATAR_SIZE
        if self.chosen_avatar:
            src = QPixmap(self.chosen_avatar)
            if not src.isNull():
                pm = QPixmap(size, size)
                pm.fill(Qt.transparent)
                pt = QPainter(pm)
                pt.setRenderHint(QPainter.Antialiasing, True)
                pt.setRenderHint(QPainter.SmoothPixmapTransform, True)
                inner = QRectF(1, 1, size - 2, size - 2)
                clip = QPainterPath()
                clip.addEllipse(inner)
                pt.setClipPath(clip)
                sc = src.scaled(
                    size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )
                pt.drawPixmap(
                    0, 0, sc,
                    max(0, (sc.width() - size) // 2),
                    max(0, (sc.height() - size) // 2),
                    size, size,
                )
                pt.setClipping(False)
                pen = QPen(QColor("#C9C4E8"))
                pen.setWidth(2)
                pt.setPen(pen)
                pt.drawEllipse(inner)
                pt.end()
                self.preview_lbl.setPixmap(pm)
                return
        name = self.name_inp.text().strip() or "NX"
        self.preview_lbl.setPixmap(
            build_circular_avatar_pixmap("", name, size=size, border_width=2)
        )

    def _pick_avatar(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Profile Avatar", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not path:
            return
        self.chosen_avatar = path
        leaf = os.path.basename(path)
        self.btn_pick.setText(leaf if len(leaf) <= 24 else f"{leaf[:21]}...")
        self.btn_pick.setToolTip(path)
        self._refresh_preview()

    def _try_create(self):
        typed = self.name_inp.text().strip()
        if not typed:
            self.err_lbl.setText("Enter a profile name to continue.")
            self.name_inp.setFocus()
            return
        if not self.profile_dir_name():
            self.err_lbl.setText("Use letters, numbers, spaces, - or _ in the name.")
            self.name_inp.setFocus()
            return
        if self._name_taken():
            # Stay in the card: the inline message is already visible, so a
            # second stacked warning dialog would only add a click.
            self._on_name_changed("")
            self.err_lbl.setText("That name is taken. Pick another one.")
            self.name_inp.setFocus()
            self.name_inp.selectAll()
            return
        self.accept()


# =====================================================================
# =====================================================================
# CHROME-STYLE PROFILE LAUNCHER DIALOG (WITH NOCTURNE ICON)
# =====================================================================
class ProfileLauncherDialog(QDialog):
    def __init__(self, profiles_root: str, parent=None, current: str | None = None):
        super().__init__(parent)
        self.current = current
        self.profiles_root = profiles_root
        os.makedirs(self.profiles_root, exist_ok=True)
        self.selected_profile = None

        self.setWindowTitle("nocturne | select your profile")
        self.setWindowIcon(get_nocturne_app_icon())
        # The window is sized from the number of cards it actually shows; see
        # _fit_window_to_cards(). A sensible floor keeps the heading unclipped.
        self.setMinimumSize(460, 420)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("""
            QScrollArea#LauncherGridScroll, QScrollArea#LauncherGridScroll > QWidget > QWidget {
                background-color: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
            }
            QFrame#ProfileCard {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 14px;
            }
            QFrame#ProfileCard[current="true"] {
                background-color: #232529;
                border: 1px solid #34363D;
            }
            QFrame#ProfileCard:hover {
                background-color: #232529;
                border-color: #34363D;
            }
            QFrame#ProfileCard:focus {
                border-color: #F4F4F7;
            }
            QLabel#ProfileCardName {
                color: #F4F4F7;
                font-size: 15px;
                font-weight: 700;
            }
            QLabel#ProfileCardMeta {
                color: #8E939E;
                font-size: 12px;
                font-weight: 500;
            }
            QLabel#ActiveDotBadge {
                color: #F4F4F7;
                font-size: 12px;
                font-weight: 600;
            }
            QLineEdit {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 8px;
                color: #F4F4F7;
                padding: 9px 12px;
                font-size: 14px;
            }
            QLineEdit:focus {
                border-color: #34363D;
                background-color: #16171A;
            }
            QPushButton {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 8px;
                color: #F4F4F7;
                padding: 8px 16px;
                font-size: 13px;
                font-weight: 600;
                min-height: 32px;
            }
            QPushButton:hover {
                background-color: #232529;
                border-color: #34363D;
                color: #FFFFFF;
            }
            QPushButton#PrimaryBtn {
                background-color: #232529;
                border: 1px solid #232529;
                color: #F4F4F7;
            }
            QPushButton#PrimaryBtn:hover {
                background-color: #34363D;
                border-color: #34363D;
                color: #FFFFFF;
            }
            QPushButton#OutlineBtn {
                background-color: transparent;
                border: 1px solid #232529;
                color: #8E939E;
            }
            QPushButton#OutlineBtn:hover {
                background-color: #16171A;
                border-color: #34363D;
                color: #F4F4F7;
            }
            QPushButton#LauncherCloseBtn {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
                color: #8E939E;
                font-size: 16px;
                font-weight: 400;
                padding: 0px;
                min-height: 0px;
            }
            QPushButton#LauncherCloseBtn:hover {
                background-color: #232529;
                border-color: transparent;
                color: #FFFFFF;
            }
            QPushButton#LauncherCloseBtn:focus {
                border-color: #34363D;
                color: #FFFFFF;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #232529;
                border-radius: 3px;
                min-height: 24px;
            }
            QScrollBar::handle:vertical:hover {
                background: #34363D;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)
        self.ensure_default_profile()
        self.build_ui()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        painter.fillPath(path, QColor("#0E0E13"))
        painter.setPen(QPen(QColor("#232529"), 1))
        painter.drawPath(path)

    def ensure_default_profile(self):
        existing = [
            d for d in os.listdir(self.profiles_root)
            if os.path.isdir(os.path.join(self.profiles_root, d))
        ]
        if not existing:
            os.makedirs(os.path.join(self.profiles_root, "Main_Studio", "tracks_vault"), exist_ok=True)

    def build_ui(self):
        layout = QVBoxLayout(self)
        # Tight top inset so the brand and heading sit just under the frameless
        # edge instead of below an empty close-button row.
        layout.setContentsMargins(24, 12, 24, 18)
        layout.setSpacing(12)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        # Mirrors the floating close control, keeping the brand optically centred.
        brand_row.addSpacing(30)
        brand_row.addStretch(1)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(create_nocturne_icon_pixmap(38))
        icon_lbl.setFixedSize(38, 38)
        icon_lbl.setStyleSheet("background: transparent;")
        brand_row.addWidget(icon_lbl)

        header = QLabel("nocturne")
        header.setStyleSheet("background: transparent; color: #B9BBBF; font-size: 17px; font-weight: 800; letter-spacing: 0px;")
        brand_row.addWidget(header)

        brand_row.addStretch(1)
        btn_close = QPushButton("×")
        btn_close.setObjectName("LauncherCloseBtn")
        btn_close.setFixedSize(30, 30)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setAutoDefault(False)
        btn_close.setToolTip("Close")
        btn_close.setAccessibleName("Close profile picker")
        btn_close.clicked.connect(self.reject)
        brand_row.addWidget(btn_close, 0, Qt.AlignVCenter)
        layout.addLayout(brand_row)

        title = QLabel("Who's writing today?")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("background: transparent; color: #F4F4F7; font-size: 28px; font-weight: 700; letter-spacing: 0px;")
        layout.addWidget(title)
        self._title_lbl = title

        sub = QLabel("Choose or create your profile.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("background: transparent; color: #8E939E; font-size: 14px;")
        layout.addWidget(sub)
        self._sub_lbl = sub

        self.grid_container = QWidget()
        self.grid = QGridLayout(self.grid_container)
        self.grid.setSpacing(16)
        # Qt's default 9px grid margins added a phantom gutter that forced the
        # scrollbar on even when every card fit.
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        grid_scroll = QScrollArea()
        grid_scroll.setObjectName("LauncherGridScroll")
        grid_scroll.setWidgetResizable(True)
        grid_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        grid_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        grid_scroll.setWidget(self.grid_container)
        grid_scroll.setFrameShape(QFrame.NoFrame)
        layout.addWidget(grid_scroll, 1)

        bottom_bar = QHBoxLayout()
        btn_restore = QPushButton("Restore Backup (.ZIP)")
        btn_restore.setObjectName("OutlineBtn")
        btn_restore.setCursor(Qt.PointingHandCursor)
        btn_restore.clicked.connect(self.restore_profile_from_zip)
        btn_restore.setAutoDefault(False)
        bottom_bar.addStretch()
        bottom_bar.addWidget(btn_restore)
        bottom_bar.addStretch()
        layout.addLayout(bottom_bar)
        self._restore_btn = btn_restore

        self.refresh_cards()

    def refresh_cards(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        profiles = sorted([
            d for d in os.listdir(self.profiles_root)
            if os.path.isdir(os.path.join(self.profiles_root, d))
        ])

        col_count = 3
        for idx, prof_name in enumerate(profiles):
            self.grid.addWidget(self.create_profile_card(prof_name), idx // col_count, idx % col_count)

        if len(profiles) >= MAX_PROFILES:
            self._fit_window_to_cards()
            return

        add_idx = len(profiles)
        add_card = self._blank_card()
        add_card.setAccessibleName("New Profile")
        add_layout = QVBoxLayout(add_card)
        add_layout.addStretch()
        for text, name in (("+", "ProfileCardName"), ("New Profile", "ProfileCardName"),
                           ("Create a workspace", "ProfileCardMeta")):
            label = QLabel(text, objectName=name)
            label.setAlignment(Qt.AlignCenter)
            if text == "+":
                label.setStyleSheet("color: #F4F4F7; font-size: 36px; font-weight: 300;")
            add_layout.addWidget(label)
        add_layout.addStretch()
        add_card.clicked.connect(self.create_new_profile)
        self.grid.addWidget(add_card, add_idx // col_count, add_idx % col_count)

        self._fit_window_to_cards()

    def _fit_window_to_cards(self):
        """Resize the picker to the exact grid of cards it shows.

        Cards are a fixed 196x168; the window shows one row for 1-2 profiles
        (plus the New Profile card), two for 3-5, three beyond that, then clamps
        to the screen so the grid scrolls instead of overflowing. Called from
        every refresh_cards().
        """
        profiles = [
            d for d in os.listdir(self.profiles_root)
            if os.path.isdir(os.path.join(self.profiles_root, d))
        ]
        slots = len(profiles) + (0 if len(profiles) >= MAX_PROFILES else 1)
        slots = max(1, slots)
        columns = min(3, slots)
        rows = max(1, math.ceil(slots / columns))
        card_w, card_h, gap = 196, 168, 16

        width = 24 * 2 + columns * card_w + (columns - 1) * gap + 10
        # 520 keeps the headline on one line at two columns.
        self.setFixedWidth(max(520, width))

        # Shrink the headline if the active font cannot fit it in one line, so
        # narrow windows (or a missing font) never clip the text edges.
        title_size = 28
        self._apply_title_font(title_size)
        available = self.width() - 48 - 8
        while (
            title_size > 18
            and self._title_lbl.fontMetrics().horizontalAdvance(self._title_lbl.text()) > available
        ):
            title_size -= 2
            self._apply_title_font(title_size)

        # Height is composed from the known pieces: the grid rows plus the
        # brand/title/subtitle/restore chrome. QScrollArea's sizeHint would
        # otherwise collapse to its viewport and lose the extra rows.
        grid_h = rows * card_h + (rows - 1) * gap
        chrome_h = (
            12 + 18                                    # top/bottom margins
            + 38                                       # brand row
            + self._title_lbl.sizeHint().height()
            + self._sub_lbl.sizeHint().height()
            + self._restore_btn.sizeHint().height()
            + 12 * 4                                   # five stacked items
        )
        height = chrome_h + grid_h

        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            height = min(height, int(screen.availableGeometry().height() * 0.86))
        self.setFixedSize(self.width(), max(420, height))

    def _apply_title_font(self, size: int):
        self._title_lbl.setStyleSheet(
            "background: transparent; color: #F4F4F7; "
            f"font-size: {size}px; font-weight: 700; letter-spacing: 0px;"
        )
        self._title_lbl.ensurePolished()

    def create_profile_card(self, prof_name: str) -> QFrame:
        p_dir = os.path.join(self.profiles_root, prof_name)
        vault_dir = os.path.join(p_dir, "tracks_vault")
        track_count = len([f for f in os.listdir(vault_dir) if f.endswith(".json")]) if os.path.exists(vault_dir) else 0
        locked = is_profile_locked(p_dir)
        if locked:
            slang_text = "slang locked"
        else:
            slang_data = read_encrypted_profile_json(os.path.join(p_dir, "custom_slang.json"), p_dir, default={})
            slang_text = f"{len(slang_data) if isinstance(slang_data, dict) else 0} slang"

        card = self._blank_card()
        card.setAccessibleName(f"{prof_name}{', PIN protected' if locked else ''}")
        if prof_name == self.current:
            card.setProperty("current", True)

        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(12, 10, 12, 14)
        c_layout.setSpacing(6)

        top_row = QHBoxLayout()
        if prof_name == self.current:
            top_row.addWidget(QLabel("Active", objectName="ProfileCardMeta"))
        top_row.addStretch()
        lock_lbl = QLabel()
        lock_lbl.setFixedSize(14, 14)
        if locked:
            lock_lbl.setPixmap(build_stroke_icon("lock", "#8E939E", None, 14).pixmap(14, 14))
            lock_lbl.setToolTip("PIN protected")
        top_row.addWidget(lock_lbl)
        c_layout.addLayout(top_row)

        avatar = QLabel()
        avatar.setFixedSize(56, 56)
        avatar.setPixmap(build_circular_avatar_pixmap(p_dir, prof_name, size=56, border_width=1))
        c_layout.addWidget(avatar, alignment=Qt.AlignCenter)

        name_lbl = ElidedLabel(prof_name.replace("_", " "))
        name_lbl.setObjectName("ProfileCardName")
        name_lbl.setAlignment(Qt.AlignCenter)
        c_layout.addWidget(name_lbl)

        meta_lbl = QLabel(f"{track_count} tracks  •  {slang_text}", objectName="ProfileCardMeta")
        meta_lbl.setAlignment(Qt.AlignCenter)
        c_layout.addWidget(meta_lbl)
        c_layout.addStretch()

        card.clicked.connect(lambda name=prof_name: self.choose_profile(name))
        return card

    @staticmethod
    def _blank_card():
        card = HomeTrackCard()  # reuse its mouse + keyboard activation
        card.setObjectName("ProfileCard")
        card.setFixedSize(196, 168)
        return card

    def verify_access_if_locked(self, prof_name: str) -> bool:
        p_dir = os.path.join(self.profiles_root, prof_name)
        try:
            nsec.recover_interrupted_rekey(p_dir)
            meta = get_profile_meta(p_dir)
            pin_h = meta.get("pin_hash")
            if not pin_h:
                unlock_profile_crypto_session(p_dir, pin=None)
                return True
            dlg = PinPromptDialog(self, prof_name, pin_h, meta.get("pin_style", 0))
            if dlg.exec() != QDialog.Accepted:
                return False
            unlock_profile_crypto_session(p_dir, pin=dlg.verified_pin)
            upgrade_pin_verifier(p_dir, dlg.verified_pin)
            return True
        except Exception as error:
            NocturneMessageBox.critical(self, "Open Profile", f"Could not unlock '{prof_name}':\n{error}")
            return False

    def choose_profile(self, prof_name: str):
        # Re-selecting the active profile in-session needs no PIN: it is already open.
        if prof_name != self.current and not self.verify_access_if_locked(prof_name):
            return
        self.selected_profile = prof_name
        self.accept()

    def create_new_profile(self):
        if count_profiles(self.profiles_root) >= MAX_PROFILES:
            warn_profile_limit(self)
            return
        dlg = NewProfileDialog(self, self.profiles_root)
        if dlg.exec() != QDialog.Accepted:
            return
        safe = dlg.profile_dir_name()
        if not safe:
            return
        # Re-checked after the modal closes: another window may have taken the
        # name while this card was open.
        if profile_name_taken(self.profiles_root, safe):
            warn_duplicate_profile(self, safe)
            return
        p_dir = os.path.join(self.profiles_root, safe)
        os.makedirs(os.path.join(p_dir, "tracks_vault"), exist_ok=True)
        if dlg.chosen_avatar:
            save_profile_avatar_image(p_dir, dlg.chosen_avatar)
        self.refresh_cards()

    def restore_profile_from_zip(self):
        if restore_profile_backup(self, self.profiles_root):
            self.refresh_cards()


# =====================================================================
# TOOLS — LEXICON ADD-ONS PAGE
# Word lists, slang and word packs hosted directly in the Tools tab.
# =====================================================================
_SOFT_BREAK_RE = re.compile(r"(\S{24})(?=\S)")


def _soft_wrap_text(text) -> str:
    """Give long unbroken tokens break points so labels never clip them."""
    plain = str(text).replace("\u200b", "")
    return _SOFT_BREAK_RE.sub("\\1\u200b", plain)


class SoftWrapLabel(QLabel):
    """Plain-text label that also breaks URLs and other long tokens."""

    def __init__(self, text="", parent=None):
        super().__init__("", parent)
        self.setWordWrap(True)
        self.setTextFormat(Qt.PlainText)
        self.setText(text)

    def setText(self, text):
        super().setText(_soft_wrap_text(text))


class LexiconRow(QFrame):
    """One word-wrapped, keyboard-reachable row in an add-on list."""

    picked = Signal(object)
    activated = Signal(object)
    navigate = Signal(int)

    def __init__(self, data, title, meta="", desc="", badge="", parent=None):
        super().__init__(parent)
        self.setObjectName("ToolsRow")
        self._payload = data
        self._selected = False
        self.setProperty("selected", False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        body = QVBoxLayout(self)
        body.setContentsMargins(12, 8, 12, 8)
        body.setSpacing(4)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        self.title_lbl = SoftWrapLabel(str(title))
        self.title_lbl.setObjectName("ToolsRowTitle")
        self.title_lbl.setTextFormat(Qt.PlainText)
        self.title_lbl.setWordWrap(True)
        head.addWidget(self.title_lbl, 1)
        if badge:
            badge_lbl = SoftWrapLabel(str(badge))
            badge_lbl.setObjectName("ToolsRowBadge")
            badge_lbl.setTextFormat(Qt.PlainText)
            badge_lbl.setWordWrap(True)
            badge_lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Minimum)
            head.addWidget(badge_lbl, 0, Qt.AlignTop)
        body.addLayout(head)

        meta = str(meta or "").strip()
        desc = str(desc or "").strip()
        if meta:
            meta_lbl = SoftWrapLabel(meta)
            meta_lbl.setObjectName("ToolsRowMeta")
            meta_lbl.setTextFormat(Qt.PlainText)
            meta_lbl.setWordWrap(True)
            body.addWidget(meta_lbl)
        if desc:
            desc_lbl = SoftWrapLabel(desc)
            desc_lbl.setObjectName("ToolsRowDesc")
            desc_lbl.setTextFormat(Qt.PlainText)
            desc_lbl.setWordWrap(True)
            body.addWidget(desc_lbl)

        spoken = str(title).strip()
        if meta:
            spoken = f"{spoken}. {meta}"
        self.setAccessibleName(spoken)
        if desc:
            self.setAccessibleDescription(desc)

    def payload(self):
        return self._payload

    def set_selected(self, selected: bool):
        selected = bool(selected)
        if self._selected == selected:
            return
        self._selected = selected
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            self.picked.emit(self._payload)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.picked.emit(self._payload)
            self.activated.emit(self._payload)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if not event.isAutoRepeat() and event.key() in (Qt.Key_Up, Qt.Key_Down):
            self.navigate.emit(-1 if event.key() == Qt.Key_Up else 1)
            event.accept()
            return
        if not event.isAutoRepeat() and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.picked.emit(self._payload)
            self.activated.emit(self._payload)
            event.accept()
            return
        if not event.isAutoRepeat() and event.key() == Qt.Key_Space:
            self.picked.emit(self._payload)
            event.accept()
            return
        super().keyPressEvent(event)


class LexiconList(QWidget):
    """Vertical stack of wrapped rows; the page provides the only scrollbar."""

    picked = Signal(object)
    activated = Signal(object)

    def __init__(self, empty_text="Nothing here yet.", parent=None):
        super().__init__(parent)
        self.setObjectName("ToolsListHost")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self._rows = []
        self._current = None
        self._body = QVBoxLayout(self)
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(4)
        self._empty = SoftWrapLabel(empty_text)
        self._empty.setObjectName("ToolsEmpty")
        self._empty.setTextFormat(Qt.PlainText)
        self._empty.setWordWrap(True)
        self._body.addWidget(self._empty)
        self._body.addStretch(1)

    def add_row(self, data, title, meta="", desc="", badge=""):
        row = LexiconRow(data, title, meta=meta, desc=desc, badge=badge)
        row.picked.connect(lambda _data, r=row: self._handle_pick(r))
        row.navigate.connect(lambda delta, r=row: self._move_focus(r, delta))
        row.activated.connect(lambda _data, r=row: self.activated.emit(r.payload()))
        self._body.insertWidget(self._body.count() - 1, row)
        self._rows.append(row)
        self._empty.setVisible(False)
        return row

    def _handle_pick(self, row):
        self._select(row)
        self.picked.emit(row.payload())

    def _move_focus(self, row, delta: int):
        if row not in self._rows:
            return
        index = self._rows.index(row)
        target = max(0, min(len(self._rows) - 1, index + int(delta)))
        if target == index:
            return
        nxt = self._rows[target]
        self._select(nxt)
        nxt.setFocus(Qt.TabFocusReason)

    def _select(self, row):
        self._current = row
        for other in self._rows:
            other.set_selected(other is row)

    def clear(self):
        for row in self._rows:
            self._body.removeWidget(row)
            row.hide()
            row.deleteLater()
        self._rows = []
        self._current = None
        self._empty.setVisible(True)

    def set_empty_text(self, text: str):
        self._empty.setText(text)

    def select_first(self):
        if self._rows:
            self._select(self._rows[0])

    def select_data(self, data):
        for row in self._rows:
            if row.payload() == data:
                self._select(row)
                return True
        return False


    def current_data(self):
        return self._current.payload() if self._current is not None else None

    def count(self):
        return len(self._rows)


class LexiconAddonsPage(QWidget):
    """Lexicon add-ons: curated downloads, GitHub word lists, slang and packs."""

    SECTIONS = (
        ("browse", "Browse online"),
        ("slang", "Custom slang"),
        ("packs", "Rhyme packs"),
    )

    # The scroll page's own transparent background otherwise wins over these
    # fills, so pin the segmented-control surfaces to the local stylesheet.
    _TAB_TINT_QSS = """
QFrame#ToolsTabBar { background-color: #16171A; }
QPushButton#ToolsTabBtn { background-color: transparent; }
QPushButton#ToolsTabBtn:hover { background-color: #1B1C21; }
QPushButton#ToolsTabBtn:checked { background-color: rgba(168, 162, 206, 0.12); }
"""

    def __init__(self, on_updated_callback, parent=None):
        super().__init__(parent)
        self.on_updated = on_updated_callback
        self.dl_worker = None
        self.search_worker = None
        self.gh_repos = []
        self.gh_files = []
        self._tab_buttons = {}
        self._stack = None
        self.build_ui()
        self.filter_curated_catalog("")
        self.refresh_lists()

    # --- structure -------------------------------------------------
    def _field_label(self, text: str) -> QLabel:
        label = SoftWrapLabel(text)
        label.setObjectName("ToolsFieldLabel")
        label.setTextFormat(Qt.PlainText)
        label.setWordWrap(True)
        return label

    def _card(self, title: str, hint: str = "", with_count: bool = False):
        card = QFrame()
        card.setObjectName("ToolsCard")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 16, 16, 16)
        card_lay.setSpacing(8)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(8)
        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        title_lbl = SoftWrapLabel(title)
        title_lbl.setObjectName("ToolsCardTitle")
        title_lbl.setTextFormat(Qt.PlainText)
        title_lbl.setWordWrap(True)
        text_col.addWidget(title_lbl)
        if hint:
            hint_lbl = SoftWrapLabel(hint)
            hint_lbl.setObjectName("ToolsCardHint")
            hint_lbl.setTextFormat(Qt.PlainText)
            hint_lbl.setWordWrap(True)
            text_col.addWidget(hint_lbl)
        head.addLayout(text_col, 1)
        count_lbl = None
        if with_count:
            count_lbl = QLabel("0")
            count_lbl.setObjectName("ToolsCount")
            count_lbl.setAlignment(Qt.AlignCenter)
            count_lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            head.addWidget(count_lbl, 0, Qt.AlignTop)
        card_lay.addLayout(head)
        return card, card_lay, count_lbl

    def build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(16)

        tab_bar = QFrame()
        tab_bar.setObjectName("ToolsTabBar")
        tab_lay = QHBoxLayout(tab_bar)
        tab_lay.setContentsMargins(4, 4, 4, 4)
        tab_lay.setSpacing(4)
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        for key, label in self.SECTIONS:
            btn = QPushButton(label)
            btn.setObjectName("ToolsTabBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setAccessibleName(f"{label} add-ons")
            btn.clicked.connect(lambda _checked=False, k=key: self.show_section(k))
            self._tab_group.addButton(btn)
            tab_lay.addWidget(btn, 1)
            self._tab_buttons[key] = btn
        tab_bar.setStyleSheet(self._TAB_TINT_QSS)
        outer.addWidget(tab_bar)

        self._stack = QStackedWidget()
        self._stack.setObjectName("ToolsPaneStack")
        self._stack.addWidget(self._build_browse_pane())
        self._stack.addWidget(self._build_slang_pane())
        self._stack.addWidget(self._build_packs_pane())
        outer.addWidget(self._stack)
        self.show_section("browse")

    def show_section(self, key: str):
        index = 0
        resolved = self.SECTIONS[0][0]
        for idx, (section_key, _label) in enumerate(self.SECTIONS):
            if section_key == key:
                index = idx
                resolved = section_key
                break
        self._stack.setCurrentIndex(index)
        btn = self._tab_buttons.get(resolved)
        if btn is not None:
            btn.setChecked(True)

    # --- browse online ----------------------------------------------
    def _build_browse_pane(self):
        pane = QWidget()
        pane.setObjectName("ToolsPane")
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        curated_card, curated_lay, _ = self._card(
            "Curated packs",
            "Curated word lists for common languages. Downloads are stored offline in this profile.",
        )
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.catalog_filter_input = QLineEdit()
        self.catalog_filter_input.setPlaceholderText("Filter by language, pack name or category")
        self.catalog_filter_input.setAccessibleName("Filter curated word packs")
        self.catalog_filter_input.setClearButtonEnabled(True)
        self.catalog_filter_input.textChanged.connect(self.filter_curated_catalog)
        filter_row.addWidget(self.catalog_filter_input, 1)
        self.btn_dl_curated = QPushButton("Download selected")
        self.btn_dl_curated.setObjectName("ToolsPrimaryBtn")
        self.btn_dl_curated.setCursor(Qt.PointingHandCursor)
        self.btn_dl_curated.setAccessibleName("Download selected curated pack")
        self.btn_dl_curated.clicked.connect(self.download_selected_curated)
        filter_row.addWidget(self.btn_dl_curated)
        curated_lay.addLayout(filter_row)
        self.curated_list = LexiconList("No curated packs match this filter.")
        self.curated_list.activated.connect(lambda _data: self.download_selected_curated())
        curated_lay.addWidget(self.curated_list)
        lay.addWidget(curated_card)

        search_card, search_lay, _ = self._card(
            "Search GitHub",
            "Any public repository with a .txt or .json word list can be installed as a rhyme pack.",
        )
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.gh_query_input = QLineEdit()
        self.gh_query_input.setPlaceholderText("Search language, slang or artist word lists")
        self.gh_query_input.setAccessibleName("Search GitHub for word list repositories")
        self.gh_query_input.setAccessibleDescription(
            "Examples: Malay, Javanese, Korean romaji, artist slang."
        )
        self.gh_query_input.setClearButtonEnabled(True)
        self.gh_query_input.returnPressed.connect(self.run_github_repo_search)
        search_row.addWidget(self.gh_query_input, 1)
        self.btn_gh_search = QPushButton("Search")
        self.btn_gh_search.setObjectName("ToolsPrimaryBtn")
        self.btn_gh_search.setCursor(Qt.PointingHandCursor)
        self.btn_gh_search.setAccessibleName("Search GitHub repositories")
        self.btn_gh_search.clicked.connect(self.run_github_repo_search)
        search_row.addWidget(self.btn_gh_search)
        search_lay.addLayout(search_row)

        columns = QHBoxLayout()
        columns.setSpacing(12)
        repo_col = QVBoxLayout()
        repo_col.setSpacing(8)
        repo_col.addWidget(self._field_label("REPOSITORIES"))
        self.gh_repo_list = LexiconList("Search above to find public word list repositories.")
        self.gh_repo_list.picked.connect(self._on_github_repo_picked)
        repo_col.addWidget(self.gh_repo_list)
        columns.addLayout(repo_col, 1)
        file_col = QVBoxLayout()
        file_col.setSpacing(8)
        file_col.addWidget(self._field_label("WORDLIST FILES"))
        self.gh_file_list = LexiconList("Choose a repository to list its .txt and .json files.")
        self.gh_file_list.activated.connect(lambda _data: self.download_selected_github_file())
        file_col.addWidget(self.gh_file_list)
        columns.addLayout(file_col, 1)
        search_lay.addLayout(columns)

        self.online_status_lbl = SoftWrapLabel(
            "Ready. Select a curated pack or search GitHub — every install is saved offline in this profile."
        )
        self.online_status_lbl.setObjectName("ToolsStatus")
        self.online_status_lbl.setTextFormat(Qt.PlainText)
        self.online_status_lbl.setWordWrap(True)
        self.online_status_lbl.setAccessibleName("Add-on status")
        search_lay.addWidget(self.online_status_lbl)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.online_progress = QProgressBar()
        self.online_progress.setRange(0, 0)
        self.online_progress.setTextVisible(False)
        self.online_progress.setVisible(False)
        self.online_progress.setFixedWidth(180)
        action_row.addWidget(self.online_progress, 0)
        action_row.addStretch(1)
        self.btn_dl_gh_file = QPushButton("Import selected file")
        self.btn_dl_gh_file.setObjectName("ToolsSecondaryBtn")
        self.btn_dl_gh_file.setCursor(Qt.PointingHandCursor)
        self.btn_dl_gh_file.setAccessibleName("Import selected GitHub word list file")
        self.btn_dl_gh_file.clicked.connect(self.download_selected_github_file)
        self.btn_dl_gh_file.setEnabled(False)
        action_row.addWidget(self.btn_dl_gh_file)
        search_lay.addLayout(action_row)
        lay.addWidget(search_card)
        lay.addStretch(1)
        return pane

    # --- custom slang -----------------------------------------------
    def _build_slang_pane(self):
        pane = QWidget()
        pane.setObjectName("ToolsPane")
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        add_card, add_lay, _ = self._card(
            "Add slang or wordplay",
            "Give a word its own meaning, double entendre or wordplay note. It becomes available to the rhyme checker immediately.",
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        grid.addWidget(self._field_label("WORD"), 0, 0)
        grid.addWidget(self._field_label("TAG"), 0, 1)
        self.slang_word_input = QLineEdit()
        self.slang_word_input.setPlaceholderText("e.g. kacip, on lock, tapau")
        self.slang_word_input.setAccessibleName("Slang word")
        self.slang_tag_input = QLineEdit("Custom Slang")
        self.slang_tag_input.setPlaceholderText("Custom Slang")
        self.slang_tag_input.setAccessibleName("Slang tag")
        grid.addWidget(self.slang_word_input, 1, 0)
        grid.addWidget(self.slang_tag_input, 1, 1)
        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.addWidget(self._field_label("MEANING / WORDPLAY NOTE"), 2, 0, 1, 2)
        self.slang_meaning_input = QLineEdit()
        self.slang_meaning_input.setPlaceholderText("Meaning, double entendre or wordplay note")
        self.slang_meaning_input.setAccessibleName("Slang meaning or wordplay note")
        self.slang_meaning_input.returnPressed.connect(self.add_slang)
        grid.addWidget(self.slang_meaning_input, 3, 0, 1, 2)
        add_lay.addLayout(grid)
        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        add_row.addStretch(1)
        self.btn_add_slang = QPushButton("+ Add slang")
        self.btn_add_slang.setObjectName("ToolsPrimaryBtn")
        self.btn_add_slang.setCursor(Qt.PointingHandCursor)
        self.btn_add_slang.setAccessibleName("Add custom slang")
        self.btn_add_slang.clicked.connect(self.add_slang)
        add_row.addWidget(self.btn_add_slang)
        add_lay.addLayout(add_row)
        lay.addWidget(add_card)

        saved_card, saved_lay, self.slang_count_lbl = self._card(
            "Saved slang",
            "Stored only in this profile. Deleting a word removes it from the rhyme checker.",
            with_count=True,
        )
        self.slang_list = LexiconList("No custom slang yet. Add a word above to start.")
        saved_lay.addWidget(self.slang_list)
        slang_actions = QHBoxLayout()
        slang_actions.setSpacing(8)
        slang_actions.addStretch(1)
        self.btn_del_slang = QPushButton("Delete selected")
        self.btn_del_slang.setObjectName("ToolsDangerBtn")
        self.btn_del_slang.setCursor(Qt.PointingHandCursor)
        self.btn_del_slang.setAccessibleName("Delete selected slang")
        self.btn_del_slang.clicked.connect(self.delete_selected_slang)
        slang_actions.addWidget(self.btn_del_slang)
        saved_lay.addLayout(slang_actions)
        lay.addWidget(saved_card)
        lay.addStretch(1)
        return pane

    # --- rhyme packs ------------------------------------------------
    def _build_packs_pane(self):
        pane = QWidget()
        pane.setObjectName("ToolsPane")
        lay = QVBoxLayout(pane)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        import_card, import_lay, _ = self._card(
            "Import a local pack",
            "Load a .txt or .json word list, or paste words. Pack names stay inside this profile.",
        )
        import_lay.addWidget(self._field_label("PACK NAME"))
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        self.pack_name_input = QLineEdit()
        self.pack_name_input.setPlaceholderText("e.g. Perak slang, Japanese romaji")
        self.pack_name_input.setAccessibleName("Language pack name")
        name_row.addWidget(self.pack_name_input, 1)
        self.btn_import_pack = QPushButton("Import .txt / .json")
        self.btn_import_pack.setObjectName("ToolsSecondaryBtn")
        self.btn_import_pack.setCursor(Qt.PointingHandCursor)
        self.btn_import_pack.setAccessibleName("Import local word list file")
        self.btn_import_pack.clicked.connect(self.import_pack_file)
        name_row.addWidget(self.btn_import_pack)
        import_lay.addLayout(name_row)
        import_lay.addWidget(self._field_label("PASTE WORDS"))
        self.bulk_words_input = QPlainTextEdit()
        self.bulk_words_input.setFixedHeight(96)
        self.bulk_words_input.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.bulk_words_input.setPlaceholderText(
            "Paste words separated by spaces, commas or new lines."
        )
        self.bulk_words_input.setAccessibleName("Pasted vocabulary for a language pack")
        import_lay.addWidget(self.bulk_words_input)
        bulk_row = QHBoxLayout()
        bulk_row.setSpacing(8)
        bulk_row.addStretch(1)
        self.btn_add_bulk = QPushButton("+ Add pasted words")
        self.btn_add_bulk.setObjectName("ToolsPrimaryBtn")
        self.btn_add_bulk.setCursor(Qt.PointingHandCursor)
        self.btn_add_bulk.setAccessibleName("Add pasted words to a language pack")
        self.btn_add_bulk.clicked.connect(self.add_bulk_words)
        bulk_row.addWidget(self.btn_add_bulk)
        import_lay.addLayout(bulk_row)
        lay.addWidget(import_card)

        packs_card, packs_lay, self.packs_count_lbl = self._card(
            "Installed packs",
            "Active packs feed the rhyme checker. Disable one to keep it stored without using it.",
            with_count=True,
        )
        self.packs_list = LexiconList("No rhyme packs installed yet. Import a file or paste words above.")
        packs_lay.addWidget(self.packs_list)
        pack_actions = QHBoxLayout()
        pack_actions.setSpacing(8)
        self.btn_toggle_pack = QPushButton("Enable / disable selected")
        self.btn_toggle_pack.setObjectName("ToolsSecondaryBtn")
        self.btn_toggle_pack.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_pack.setAccessibleName("Enable or disable selected pack")
        self.btn_toggle_pack.clicked.connect(self.toggle_selected_pack)
        pack_actions.addWidget(self.btn_toggle_pack)
        pack_actions.addStretch(1)
        self.btn_del_pack = QPushButton("Delete selected")
        self.btn_del_pack.setObjectName("ToolsDangerBtn")
        self.btn_del_pack.setCursor(Qt.PointingHandCursor)
        self.btn_del_pack.setAccessibleName("Delete selected pack")
        self.btn_del_pack.clicked.connect(self.delete_selected_pack)
        pack_actions.addWidget(self.btn_del_pack)
        packs_lay.addLayout(pack_actions)
        lay.addWidget(packs_card)
        lay.addStretch(1)
        return pane

    # --- online catalogue + GitHub ----------------------------------
    def filter_curated_catalog(self, query: str = ""):
        q = (query or "").strip().lower()
        self.curated_list.clear()
        self.curated_list.set_empty_text(
            "No curated packs match this filter." if q else "The curated catalog is empty."
        )
        for entry in ONLINE_CURATED_CATALOG:
            haystack = f"{entry.get('name', '')} {entry.get('desc', '')} {entry.get('category', '')}".lower()
            if q and q not in haystack:
                continue
            self.curated_list.add_row(
                entry,
                entry.get("name", "Untitled pack"),
                meta=entry.get("category", ""),
                desc=entry.get("desc", ""),
            )
        self.curated_list.select_first()
        self.btn_dl_curated.setEnabled(self.curated_list.count() > 0)

    def start_background_download(self, pack_name: str, url: str, is_json: bool = False):
        if self.dl_worker is not None and self.dl_worker.isRunning():
            return
        self.online_progress.setVisible(True)
        self.online_status_lbl.setText(f"Downloading '{pack_name}'...")
        self.dl_worker = OnlineDownloadWorker(pack_name, url, is_json=is_json)
        self.dl_worker.finished_ok.connect(self.on_download_finished)
        self.dl_worker.failed.connect(self.on_download_failed)
        self.dl_worker.start()

    def on_download_finished(self, pack_name: str, total_words: int):
        self.online_progress.setVisible(False)
        self.online_status_lbl.setText(
            f"Installed '{pack_name}' ({total_words:,} words). Ready offline in this profile."
        )
        self.refresh_lists()
        self.packs_list.select_data(pack_name)
        self.on_updated()
        NocturneMessageBox.information(
            self,
            "Download Complete",
            f"Installed '{pack_name}' ({total_words:,} words).\nIt is saved offline in your profile.",
        )

    def on_download_failed(self, err_msg: str):
        self.online_progress.setVisible(False)
        self.online_status_lbl.setText("Download failed. Check the connection or try another source.")
        NocturneMessageBox.warning(self, "Online Fetch Error", f"Could not download pack:\n{err_msg}")

    def on_search_failed(self, err_msg: str):
        self.online_progress.setVisible(False)
        self.gh_repo_list.set_empty_text("Search failed. Check the connection and try again.")
        self.online_status_lbl.setText("GitHub search failed. Check the connection and try again.")
        NocturneMessageBox.warning(
            self, "GitHub Search Error", f"Could not search GitHub repositories:\n{err_msg}"
        )

    def on_file_list_failed(self, repo_name: str, err_msg: str):
        self.online_progress.setVisible(False)
        self.gh_file_list.set_empty_text("Could not list files. Choose the repository again.")
        self.btn_dl_gh_file.setEnabled(False)
        self.online_status_lbl.setText(f"Could not list word lists in {repo_name}. Try again.")
        NocturneMessageBox.warning(
            self, "GitHub File Error", f"Could not list word lists in {repo_name}:\n{err_msg}"
        )

    def download_selected_curated(self):
        entry = self.curated_list.current_data()
        if not entry:
            NocturneMessageBox.information(
                self, "Select Pack", "Select a language or slang pack from the curated list first."
            )
            return
        url = str(entry.get("url", ""))
        self.start_background_download(
            entry.get("name", "Curated pack"), url, is_json=url.lower().endswith(".json")
        )

    def run_github_repo_search(self):
        q = self.gh_query_input.text().strip()
        if not q:
            return
        if self.search_worker is not None and self.search_worker.isRunning():
            return
        self.online_progress.setVisible(True)
        self.online_status_lbl.setText(f"Searching GitHub repositories for '{q}'...")
        self.gh_repo_list.clear()
        self.gh_repo_list.set_empty_text("Searching repositories...")
        self.gh_file_list.clear()
        self.gh_file_list.set_empty_text("Choose a repository to list its .txt and .json files.")
        self.search_worker = GitHubSearchWorker("repos", q)
        self.search_worker.repos_ready.connect(self.on_github_repos_loaded)
        self.search_worker.failed.connect(self.on_search_failed)
        self.search_worker.start()

    def on_github_repos_loaded(self, repos: list):
        self.online_progress.setVisible(False)
        self.gh_repos = repos
        self.gh_repo_list.clear()
        if not repos:
            self.gh_repo_list.set_empty_text("No repositories found. Try a broader keyword.")
            self.online_status_lbl.setText("No repositories found. Try a broader keyword (e.g. 'spanish words').")
            self.gh_file_list.clear()
            self.btn_dl_gh_file.setEnabled(False)
            return
        self.gh_repo_list.set_empty_text("No repositories found.")
        for repo in repos:
            self.gh_repo_list.add_row(
                repo,
                repo.get("full_name", "Unknown repository"),
                meta=f"{repo.get('stars', 0):,} stars",
                desc=repo.get("description", "") or "No description provided.",
            )
        self.gh_repo_list.select_first()
        self.gh_file_list.clear()
        self.btn_dl_gh_file.setEnabled(False)
        self.online_status_lbl.setText(
            f"Found {len(repos)} repositories. Choose one to list its word list files."
        )

    def _on_github_repo_picked(self, repo):
        if not isinstance(repo, dict):
            return
        full_name = str(repo.get("full_name", "") or "")
        if not full_name:
            return
        if self.search_worker is not None and self.search_worker.isRunning():
            return
        self.online_progress.setVisible(True)
        self.online_status_lbl.setText(f"Listing word list files in {full_name}...")
        self.gh_file_list.clear()
        self.btn_dl_gh_file.setEnabled(False)
        self.gh_file_list.set_empty_text("Loading word list files...")
        branch = str(repo.get("branch", "main") or "main")
        self.search_worker = GitHubSearchWorker("files", full_name, branch)
        self.search_worker.files_ready.connect(
            lambda files, name=full_name: self.on_github_files_loaded(name, files)
        )
        self.search_worker.failed.connect(
            lambda err_msg, name=full_name: self.on_file_list_failed(name, err_msg)
        )
        self.search_worker.start()

    def on_github_files_loaded(self, repo_name: str, files: list):
        self.online_progress.setVisible(False)
        self.gh_files = files
        self.gh_file_list.clear()
        if not files:
            self.gh_file_list.set_empty_text(f"No .txt or .json word lists found in {repo_name}.")
            self.online_status_lbl.setText(f"No .txt or .json word lists found in {repo_name}.")
            self.btn_dl_gh_file.setEnabled(False)
            return
        self.gh_file_list.set_empty_text("No word list files found.")
        for info in files:
            self.gh_file_list.add_row(
                (repo_name, info),
                info.get("path", "wordlist"),
                meta=f"{info.get('size_kb', 0)} KB",
            )
        self.gh_file_list.select_first()
        self.btn_dl_gh_file.setEnabled(True)
        self.online_status_lbl.setText(
            "Choose a file and import it, or double-click the file to install it as a pack."
        )

    def download_selected_github_file(self):
        entry = self.gh_file_list.current_data()
        if not entry:
            NocturneMessageBox.information(
                self, "Select File", "Select a .txt or .json word list from the file list first."
            )
            return
        repo_name, info = entry
        clean_pack_name = f"{repo_name.split('/')[-1]}_{os.path.splitext(os.path.basename(info['path']))[0]}"
        self.start_background_download(
            clean_pack_name, info["raw_url"], is_json=info["is_json"]
        )

    # --- saved slang -------------------------------------------------
    def refresh_lists(self):
        slang_selection = self.slang_list.current_data()
        pack_selection = self.packs_list.current_data()
        self.slang_list.clear()
        for word, info in sorted(LEXICON.custom_slang.items()):
            self.slang_list.add_row(
                word,
                word,
                meta=str(info.get("tag", "Custom Slang") or "Custom Slang"),
                desc=str(info.get("meaning", "") or ""),
            )
        if self.slang_count_lbl is not None:
            self.slang_count_lbl.setText(str(len(LEXICON.custom_slang)))
        if not self.slang_list.select_data(slang_selection):
            self.slang_list.select_first()
        self.btn_del_slang.setEnabled(self.slang_list.count() > 0)

        self.packs_list.clear()
        for pname, pdata in sorted(LEXICON.language_packs.items()):
            enabled = bool(pdata.get("enabled", True))
            count = len(pdata.get("words", []))
            self.packs_list.add_row(
                pname,
                pname,
                meta=f"{count:,} words",
                desc="Available offline in the rhyme checker." if enabled else "Disabled. It stays stored in this profile.",
                badge="ACTIVE" if enabled else "DISABLED",
            )
        if self.packs_count_lbl is not None:
            self.packs_count_lbl.setText(str(len(LEXICON.language_packs)))
        if not self.packs_list.select_data(pack_selection):
            self.packs_list.select_first()
        self.btn_toggle_pack.setEnabled(self.packs_list.count() > 0)
        self.btn_del_pack.setEnabled(self.packs_list.count() > 0)

    def add_slang(self):
        word = self.slang_word_input.text().strip()
        meaning = self.slang_meaning_input.text().strip()
        tag = self.slang_tag_input.text().strip()
        if not word or not meaning:
            NocturneMessageBox.warning(self, "Missing Info", "Enter both the slang word and its meaning.")
            return
        LEXICON.add_custom_slang(word, meaning, tag)
        self.slang_word_input.clear()
        self.slang_meaning_input.clear()
        self.refresh_lists()
        self.slang_list.select_data(word.strip().lower())
        self.on_updated()

    def delete_selected_slang(self):
        word = self.slang_list.current_data()
        if not word:
            NocturneMessageBox.information(
                self, "Select Slang", "Select a saved slang word to delete it."
            )
            return
        LEXICON.remove_custom_slang(word)
        self.refresh_lists()
        self.on_updated()

    # --- language packs ---------------------------------------------
    def import_pack_file(self):
        path, _selected = QFileDialog.getOpenFileName(
            self, "Import Word List", "", "Text or JSON Files (*.txt *.json)"
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                raw = handle.read()
            words = parse_wordlist_content(raw, is_json=path.lower().endswith(".json"))
        except OSError as exc:
            NocturneMessageBox.warning(self, "Import Error", f"Could not read the word list:\n{exc}")
            return
        pname = self.pack_name_input.text().strip() or os.path.splitext(os.path.basename(path))[0]
        total = LEXICON.add_language_pack(pname, words)
        self.refresh_lists()
        self.packs_list.select_data(pname)
        self.on_updated()
        NocturneMessageBox.information(
            self, "Pack Imported", f"Loaded '{pname}' ({total:,} words) into the offline engine."
        )

    def add_bulk_words(self):
        pname = self.pack_name_input.text().strip() or "Custom_Vocab"
        raw = self.bulk_words_input.toPlainText()
        words = re.findall(r"[a-zA-Z0-9'-]+", raw)
        if not words:
            NocturneMessageBox.information(
                self, "No Words", "Paste or type at least one word before adding the pack."
            )
            return
        total = LEXICON.add_language_pack(pname, words)
        self.bulk_words_input.clear()
        self.refresh_lists()
        self.packs_list.select_data(pname)
        self.on_updated()
        NocturneMessageBox.information(
            self, "Words Added", f"Updated '{pname}' ({total:,} total words)."
        )

    def toggle_selected_pack(self):
        pname = self.packs_list.current_data()
        if not pname:
            NocturneMessageBox.information(
                self, "Select Pack", "Select an installed pack to enable or disable it."
            )
            return
        current = LEXICON.language_packs.get(pname, {}).get("enabled", True)
        LEXICON.toggle_language_pack(pname, not current)
        self.refresh_lists()
        self.on_updated()

    def delete_selected_pack(self):
        pname = self.packs_list.current_data()
        if not pname:
            NocturneMessageBox.information(
                self, "Select Pack", "Select an installed pack to delete it."
            )
            return
        LEXICON.delete_language_pack(pname)
        self.refresh_lists()
        self.on_updated()

    # --- lifecycle ---------------------------------------------------
    def shutdown(self):
        for attr in ("dl_worker", "search_worker"):
            worker = getattr(self, attr, None)
            if worker is not None:
                try:
                    if worker.isRunning():
                        worker.requestInterruption()
                        worker.quit()
                        if not worker.wait(1200):
                            worker.terminate()
                            worker.wait(300)
                except Exception:
                    pass
                setattr(self, attr, None)


# =====================================================================
# ASYNC WORKERS FOR ZERO-LAG RHYME ENGINE
# =====================================================================
class LyricAnalysisWorker(QThread):
    analysis_done = Signal(int, str, dict)

    def __init__(self, job_id: int, text: str, rhyme_window: int, granularity: str):
        super().__init__()
        self.job_id = job_id
        self.text = text
        self.rhyme_window = rhyme_window
        self.granularity = granularity

    def run(self):
        res = analyze_lyrics(
            self.text,
            rhyme_window=self.rhyme_window,
            granularity=self.granularity,
        )
        self.analysis_done.emit(self.job_id, self.text, res)


class RhymeLookupWorker(QThread):
    lookup_done = Signal(int, str, bool, dict)

    def __init__(self, job_id: int, word: str, from_live: bool):
        super().__init__()
        self.job_id = job_id
        self.word = word
        self.from_live = from_live

    def run(self):
        data = find_rhymes_for_word(self.word)
        self.lookup_done.emit(self.job_id, self.word, self.from_live, data)


# =====================================================================
# LYRIC EDITOR (DEFAULT SF PRO + IN-EDITOR SEARCH HIGHLIGHTS)
# =====================================================================
class RhymeDot(QPushButton):
    """Interactive rhyme-scheme dot: Left-click to Solo/Isolate, Right-click to Jump."""
    solo_toggled = Signal(int)
    jump_requested = Signal(int)

    def __init__(self, group_idx: int, vivid_hex: str, parent=None):
        super().__init__(parent)
        self.group_idx = group_idx
        self.vivid_hex = vivid_hex
        self.is_solo = False
        self.active_count = 0

        self.setFixedSize(16, 16)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.clicked.connect(lambda: self.solo_toggled.emit(self.group_idx))
        self.setAccessibleName(f"Rhyme scheme group {group_idx + 1}")
        self._refresh_style()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.jump_requested.emit(self.group_idx)
            return
        super().mousePressEvent(event)

    def update_state(self, word_count: int, sample_words: list[str], is_solo: bool):
        self.active_count = word_count
        self.is_solo = is_solo

        if word_count == 0:
            self.setToolTip(f"Rhyme Group {self.group_idx + 1} · Inactive")
        else:
            samples = ", ".join(dict.fromkeys(sample_words))[:42]
            self.setToolTip(
                f"Group {self.group_idx + 1}: {word_count} words\n"
                f"Words: {samples}\n"
                f"• Left-click: Solo / Isolate scheme\n"
                f"• Right-click: Jump to next word"
            )
        self._refresh_style()

    def _refresh_style(self):
        if self.is_solo:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.vivid_hex};
                    border: 1px solid #5B5478;
                    border-radius: 7px;
                    padding: 0px;
                }}
                QPushButton:focus {{
                    background-color: {self.vivid_hex};
                    border: 1px solid #5B5478;
                }}
            """)
        elif self.active_count > 0:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.vivid_hex};
                    border: none;
                    border-radius: 7px;
                    padding: 0px;
                }}
                QPushButton:hover {{
                    border: 1px solid #C9C4E8;
                }}
                QPushButton:focus {{
                    border: 1px solid #5B5478;
                }}
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #232529;
                    border: 1px solid #34363D;
                    border-radius: 7px;
                    padding: 0px;
                }
                QPushButton:focus {
                    border: 1px solid #5B5478;
                }
            """)
            

        
class SyllableGutter(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setMouseTracking(True)

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)

    def _timestamp_at(self, pos):
        if not 0 <= pos.x() <= 46:
            return None
        block = self.editor.document().firstBlock()
        while block.isValid():
            if block.isVisible():
                line_rect = self.editor.cursorRect(QTextCursor(block))
                if line_rect.top() <= pos.y() < line_rect.bottom() + 1:
                    return self.editor.line_timestamps.get(block.blockNumber())
            block = block.next()
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            timestamp_ms = self._timestamp_at(event.position().toPoint())
            if timestamp_ms is not None and self.editor.on_timestamp_clicked:
                self.editor.on_timestamp_clicked(int(timestamp_ms))
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._timestamp_at(event.position().toPoint()) is not None:
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)


class LyricEditor(QTextEdit):
    solo_changed = Signal(object)

    def __init__(
        self,
        on_word_selected_callback,
        on_analysis_updated_callback,
        on_quick_add_slang_callback,
        on_cursor_word_changed_callback=None,
        on_timestamp_clicked_callback=None,
        on_set_pronunciation_callback=None,
    ):
        super().__init__()
        self.setAcceptRichText(False)
        self.document().setDocumentMargin(2.0)
        self.on_set_pronunciation = on_set_pronunciation_callback
        self.on_word_selected = on_word_selected_callback
        self.on_analysis_updated = on_analysis_updated_callback
        self.on_quick_add_slang = on_quick_add_slang_callback
        self.on_cursor_word_changed = on_cursor_word_changed_callback
        self.on_timestamp_clicked = on_timestamp_clicked_callback
        self.on_sync_line_clicked = None
        self.on_sync_line_step = None
        self.line_timestamps = {}
        self._timestamp_lines_snapshot = self.toPlainText().split("\n")
        self._sync_active = False
        self._active_line_index = -1
        self._main_window_ref = None
        self.line_syllables = {}
        self.token_map = []
        self.search_spans = []
        self.solo_rhyme_group = None
        self.last_detected_word = ""
        self.cfg = dict(DEFAULT_STUDIO_SETTINGS)
        self._analysis_job_id = 0
        self._last_analyzed_text = ""
        self._analysis_worker = None
        self._stale_workers = []
        self._cached_static_selections = []
        self._cached_search_selections = []
        self._pill_ranges = []
        self._absorb_scheduled = False
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._init_structure_popup()

        # Dormant-sheet hint sits over the empty canvas until a track is loaded.
        self._empty_hint = QLabel("", self.viewport())
        self._empty_hint.setObjectName("EditorEmptyHint")
        self._empty_hint.setAlignment(Qt.AlignCenter)
        self._empty_hint.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._empty_hint.setStyleSheet(
            "color: #6E727A; font-size: 12px; font-weight: 400;"
            " background: transparent; border: none;"
        )
        self._empty_hint.hide()

        # Hold right-click on a coloured rhyme = temporary solo of that colour
        self._hold_group = None
        self._hold_active = False
        self._hold_saved = None
        self._suppress_menu = False
        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.setInterval(200)
        self._hold_timer.timeout.connect(self._begin_hold_solo)

        self.gutter = SyllableGutter(self)
        self.document().blockCountChanged.connect(self.update_gutter_width)
        self.verticalScrollBar().valueChanged.connect(lambda _v: self.gutter.update())
        self.cursorPositionChanged.connect(self.on_cursor_moved)
        self.textChanged.connect(self._refresh_line_timestamps)
        self.textChanged.connect(self.schedule_analysis)
        # Pasted/imported timecoded lyrics keep their LRC prefixes in the text;
        # fold them into line_timestamps right away (see absorb_inline_timestamps).
        self.textChanged.connect(self._schedule_inline_timestamp_absorb)

        self.analysis_timer = QTimer(self)
        self.analysis_timer.setSingleShot(True)
        self.analysis_timer.setInterval(200)
        self.analysis_timer.timeout.connect(self.run_analysis)

        self.cursor_word_timer = QTimer(self)
        self.cursor_word_timer.setSingleShot(True)
        self.cursor_word_timer.setInterval(500)
        self.cursor_word_timer.timeout.connect(self._emit_cursor_word)

        self.apply_settings(self.cfg)
        self.highlight_current_line()

    def apply_settings(self, cfg: dict):
        old_cfg = dict(getattr(self, "cfg", DEFAULT_STUDIO_SETTINGS))
        saved_cursor = QTextCursor(self.textCursor())
        scrollbar = self.verticalScrollBar()
        old_scroll = scrollbar.value()
        old_max = scrollbar.maximum()
        scroll_ratio = (old_scroll / old_max) if old_max > 0 else 0.0

        self.cfg = dict(cfg)
        font_family = self.cfg.get("font_family", "SF Pro")
        # 15px/1.45 is the reference default; the studio slider still scales it.
        size = max(11, min(36, int(self.cfg.get("font_size", 15) or 15)))
        word_wrap = self.cfg.get("word_wrap", True)

        self.setStyleSheet("""
            QTextEdit {
                background-color: #0E0E13;
                color: #E4E5E7;
                letter-spacing: 0px;
                border: none;
                padding-left: 2px;
                padding-top: 22px;
                selection-background-color: #34363D;
                selection-color: #FFFFFF;
            }
        """)

        bold = bool(self.cfg.get("font_bold", True))
        font = safe_qfont(font_family, size, bold=bold)
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 0.0)
        self.setFont(font)
        self.document().setDefaultFont(font)
        document_cursor = QTextCursor(self.document())
        document_cursor.select(QTextCursor.Document)
        font_format = QTextCharFormat()
        font_format.setFont(font)
        document_cursor.mergeCharFormat(font_format)
        self._refresh_line_timestamps()
        self.setLineWrapMode(QTextEdit.WidgetWidth if word_wrap else QTextEdit.NoWrap)

        self.apply_line_rhythm()
        self._style_structure_popup()
        self.analysis_timer.setInterval(self.cfg.get("debounce_ms", 200))
        self.gutter.setVisible(self.cfg.get("show_gutter", True))
        self.update_gutter_width(0)
        self.gutter.update()

        # Applying preferences must never move or substitute the lyric body.
        # Restore the writer's selection and scroll position after relayout.
        self.setTextCursor(saved_cursor)

        analysis_changed = (
            old_cfg.get("rhyme_window") != self.cfg.get("rhyme_window")
            or old_cfg.get("rhyme_granularity") != self.cfg.get("rhyme_granularity")
        )
        already_analyzed = (
            getattr(self, "_last_analyzed_text", None) == self.toPlainText()
            and bool(getattr(self, "line_syllables", None))
        )
        if already_analyzed and not analysis_changed:
            # Palette/font-only change: repaint the existing highlights instead of
            # restarting analysis and making the lyric colours flicker.
            self._rebuild_static_selections()
            self.highlight_current_line()
        else:
            self.highlight_current_line()
            self.run_analysis()

        def _restore_reading_position():
            try:
                new_max = scrollbar.maximum()
                if new_max > 0:
                    scrollbar.setValue(min(new_max, int(round(new_max * scroll_ratio))))
            except RuntimeError:
                pass

        # Formatting/font changes can emit textChanged and arm the debounce
        # timer even though the words are untouched. Never let that restart
        # analysis (and visibly flash the lyric highlights) after preferences.
        self.analysis_timer.stop()
        QTimer.singleShot(0, _restore_reading_position)

    def setPlainText(self, text):
        if hasattr(self, "analysis_timer"):
            self.analysis_timer.stop()
        self.line_timestamps = {}
        self.search_spans = []
        self._cached_static_selections = []
        self._cached_search_selections = []
        self._pill_ranges = []
        self.line_syllables = {}
        self.token_map = []
        self.last_detected_word = ""
        self.setExtraSelections([])
        super().setPlainText(str(text or ""))
        reset_cursor = QTextCursor(self.document())
        reset_cursor.select(QTextCursor.Document)
        default_format = QTextCharFormat()
        default_format.setFont(self.font())
        default_format.setForeground(QColor("#E4E5E7"))
        reset_cursor.setCharFormat(default_format)
        self._refresh_line_timestamps()
        self.apply_line_rhythm()
        if hasattr(self, "analysis_timer"):
            self.analysis_timer.stop()
            self.run_analysis()
            self.analysis_timer.stop()

    def _refresh_line_timestamps(self):
        current_lines = self.toPlainText().split("\n")
        previous_lines = getattr(self, "_timestamp_lines_snapshot", current_lines)
        timestamps = {}
        if previous_lines != current_lines:
            prefix = 0
            while (
                prefix < len(previous_lines)
                and prefix < len(current_lines)
                and previous_lines[prefix] == current_lines[prefix]
            ):
                prefix += 1

            suffix = 0
            while (
                suffix < len(previous_lines) - prefix
                and suffix < len(current_lines) - prefix
                and previous_lines[len(previous_lines) - suffix - 1]
                == current_lines[len(current_lines) - suffix - 1]
            ):
                suffix += 1

            old_changed_end = len(previous_lines) - suffix
            new_changed_end = len(current_lines) - suffix
            line_delta = new_changed_end - old_changed_end
            for raw_index, raw_time in self.line_timestamps.items():
                try:
                    line_index = int(raw_index)
                    time_ms = int(raw_time)
                except (TypeError, ValueError):
                    continue
                if line_index < prefix:
                    timestamps[line_index] = time_ms
                elif line_index >= old_changed_end:
                    timestamps[line_index + line_delta] = time_ms
                elif line_index == prefix and prefix < new_changed_end:
                    timestamps[prefix] = time_ms

            self._timestamp_lines_snapshot = current_lines

        block_count = self.document().blockCount()
        if previous_lines == current_lines:
            for raw_index, raw_time in self.line_timestamps.items():
                try:
                    line_index = int(raw_index)
                    time_ms = int(raw_time)
                except (TypeError, ValueError):
                    continue
                timestamps[line_index] = time_ms
        self.line_timestamps = {
            line_index: time_ms
            for line_index, time_ms in timestamps.items()
            if 0 <= line_index < block_count
        }
        self.update_gutter_width(0)
        self.gutter.update()

    # LRC prefix on a lyric line: "[00:12.10] " or "[00:12.10][00:15.00] ".
    _INLINE_TIMESTAMP_RE = re.compile(
        r"^[ \t]*(?:\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\][ \t]*)+",
        re.MULTILINE,
    )
    _INLINE_TIMESTAMP_TOKEN_RE = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")

    @classmethod
    def _inline_prefix_time_ms(cls, prefix: str) -> int | None:
        """Time in ms of the last LRC stamp in a line prefix, or None."""
        tokens = cls._INLINE_TIMESTAMP_TOKEN_RE.findall(prefix)
        if not tokens:
            return None
        mins, secs, fraction = tokens[-1]
        if int(secs) >= 60:
            return None
        if len(fraction) == 1:
            fraction_ms = int(fraction) * 100
        elif len(fraction) == 2:
            fraction_ms = int(fraction) * 10
        else:
            fraction_ms = int(fraction[:3]) if fraction else 0
        return int(round(((int(mins) * 60 + int(secs)) * 1000 + fraction_ms) / 10.0)) * 10

    def absorb_inline_timestamps(self) -> bool:
        """Move "[mm:ss.xx]" prefixes into line_timestamps and out of the text.

        The editor hides those prefixes behind a 1pt extra selection, but Qt
        only applies an extra selection's font to painting, never to layout:
        the prefix keeps its full advance, so every lyric line stays indented
        by an invisible, digit-width-dependent amount. The same document also
        paints correctly until a relayout (page switch, resize) rebuilds the
        layout, which is why the misalignment appeared and vanished again.
        Dropping the prefixes leaves the line geometry exact and keeps the
        timecodes where the rest of the app reads them.
        """
        doc = self.document()
        edits = []
        found = {}
        block = doc.firstBlock()
        while block.isValid():
            match = self._INLINE_TIMESTAMP_RE.match(block.text())
            if match and match.end() > 0:
                time_ms = self._inline_prefix_time_ms(match.group(0))
                if time_ms is not None:
                    edits.append((block.position(), match.end()))
                    found[block.blockNumber()] = time_ms
            block = block.next()
        if not edits:
            return False

        # Take the map before editing: the textChanged handlers shift (and can
        # prune) timestamps while the prefix text is still being removed.
        timestamps = dict(self.line_timestamps)
        cursor = QTextCursor(doc)
        # Join the edit that brought the prefixes in (paste, import, typing) so
        # one undo removes the whole step instead of only re-stripping it.
        cursor.joinPreviousEditBlock()
        for position, length in reversed(edits):
            trim = QTextCursor(doc)
            trim.setPosition(position)
            trim.setPosition(position + length, QTextCursor.KeepAnchor)
            trim.removeSelectedText()
        cursor.endEditBlock()

        timestamps.update(found)
        self.line_timestamps = timestamps
        self._timestamp_lines_snapshot = self.toPlainText().split("\n")
        self._refresh_line_timestamps()
        # The text changes above already emitted textChanged, but the timestamp
        # map only becomes final now, so tell the window once more.
        self.textChanged.emit()
        return True

    def _schedule_inline_timestamp_absorb(self):
        # Cheap filter first: most keystrokes are plain lyric text.
        if self._absorb_scheduled or (self.textCursor().block().text().find("[") < 0
                                      and self.toPlainText().find("[") < 0):
            return
        text = self.toPlainText()
        if not self._INLINE_TIMESTAMP_RE.search(text):
            return
        self._absorb_scheduled = True
        QTimer.singleShot(0, self._run_inline_timestamp_absorb)

    def _run_inline_timestamp_absorb(self):
        self._absorb_scheduled = False
        self.absorb_inline_timestamps()

    def apply_line_rhythm(self):
        """Give every lyric line a compact 15px/1.45 editorial baseline."""
        keep_pos = self.textCursor().position()
        rhythm_cursor = QTextCursor(self.document())
        rhythm_cursor.select(QTextCursor.Document)
        pixel_size = max(11, min(36, int(self.cfg.get("font_size", 15) or 15)))
        line_h = max(21.0, round(pixel_size * 1.45, 1))
        block_fmt = QTextBlockFormat()
        block_fmt.setAlignment(Qt.AlignLeft)
        block_fmt.setLineHeight(line_h, 2)
        block_fmt.setTopMargin(0)
        block_fmt.setBottomMargin(0)
        rhythm_cursor.mergeBlockFormat(block_fmt)
        restore_cursor = QTextCursor(self.document())
        restore_cursor.setPosition(min(keep_pos, self.document().characterCount() - 1))
        self.setTextCursor(restore_cursor)

    def set_editor_font_size(self, size: int):
        self.cfg["font_size"] = max(11, min(36, int(size)))
        self.apply_settings(self.cfg)

    def replace_all_text(self, text: str):
        """Swap the whole lyric body as one undoable edit."""
        self.analysis_timer.stop()
        self.line_timestamps = {}
        self._cached_static_selections = []
        self._cached_search_selections = []
        self._pill_ranges = []
        self.line_syllables = {}
        self.token_map = []
        self.search_spans = []
        self.setExtraSelections([])

        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.select(QTextCursor.Document)
        cursor.insertText(text)
        cursor.endEditBlock()

        cursor.setPosition(0)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
        self.analysis_timer.stop()
        self.run_analysis()

    def set_search_spans(self, spans: list[tuple[int, int]]):
        self.search_spans = spans
        self._rebuild_search_selections()
        self.apply_visual_highlights()

    def jump_to_line(self, line_index: int):
        block = self.document().findBlockByNumber(line_index)
        if block.isValid():
            cur = QTextCursor(block)
            cur.select(QTextCursor.LineUnderCursor)
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            self.setFocus()

    def set_sync_state(self, active: bool, line_index: int = -1, auto_scroll: bool = True):
        was_active = self._sync_active
        previous_line = self._active_line_index
        active = bool(active)
        line_index = int(line_index) if active else -1
        state_changed = was_active != active or previous_line != line_index
        should_scroll = active and auto_scroll and (
            not was_active or previous_line != line_index
        )
        self._sync_active = active
        self._active_line_index = line_index
        if should_scroll and 0 <= line_index < self.document().blockCount():
            block = self.document().findBlockByNumber(line_index)
            if block.isValid():
                line_rect = self.cursorRect(QTextCursor(block))
                viewport_height = self.viewport().height()
                margin = 12
                scrollbar = self.verticalScrollBar()
                if line_rect.top() < margin:
                    scrollbar.setValue(scrollbar.value() + line_rect.top() - margin)
                elif line_rect.bottom() > viewport_height - margin:
                    scrollbar.setValue(
                        scrollbar.value() + line_rect.bottom() - viewport_height + margin
                    )
        if state_changed:
            self.apply_visual_highlights()

    REFERENCE_TEXT_WIDTH = 552
    REFERENCE_GUTTER = 82
    REFERENCE_MAX_SIDE_MARGIN = 56

    def _reference_side_margin(self) -> int:
        width = max(0, self.width())
        usable = max(0, width - self.gutter_width())
        if usable <= self.REFERENCE_TEXT_WIDTH + 36:
            return 18
        # Let the lyric column grow into the centre pane instead of keeping a
        # fixed 552px measure with ever-widening blank gutters. Small windows
        # still keep the reference measure, while wide windows use the space
        # between the sidebars.
        extra = usable - self.REFERENCE_TEXT_WIDTH
        return max(18, min(self.REFERENCE_MAX_SIDE_MARGIN, extra // 2))

    def gutter_width(self):
        has_timestamps = bool(getattr(self, "line_timestamps", {}))
        if not self.cfg.get("show_gutter", True) and not has_timestamps:
            return 0
        return self.REFERENCE_GUTTER

    def update_gutter_width(self, _):
        side = self._reference_side_margin()
        self._gutter_side = side
        self.setViewportMargins(side + self.gutter_width(), 0, side, 0)
        if hasattr(self, "gutter"):
            self.gutter.setVisible(bool(self.cfg.get("show_gutter", True) or self.line_timestamps))
            cr = self.contentsRect()
            self.gutter.setGeometry(QRect(cr.left() + side, cr.top(), self.gutter_width(), cr.height()))
        # The layout keeps the width it had before the margins moved, which
        # leaves a horizontal scroll range behind a scrollbar that is hidden.
        # A cursor-into-view scroll then shifts (and clips) every lyric line
        # until some later relayout resets it.
        if self.lineWrapMode() == QTextEdit.WidgetWidth:
            width = self.viewport().width()
            if width > 0 and abs(self.document().textWidth() - width) > 0.5:
                self.document().setTextWidth(width)
            if self.horizontalScrollBar().value() != 0:
                self.horizontalScrollBar().setValue(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_gutter_width(0)
        cr = self.contentsRect()
        side = getattr(self, "_gutter_side", 0)
        self.gutter.setGeometry(QRect(cr.left() + side, cr.top(), self.gutter_width(), cr.height()))
        self._layout_empty_hint()


    def set_empty_hint(self, text: str):
        """Centred dormant prompt; the caret stays usable behind it."""
        text = (text or "").strip()
        hint = getattr(self, "_empty_hint", None)
        if hint is None:
            return
        hint.setText(text)
        hint.setVisible(bool(text))
        if text:
            self._layout_empty_hint()
            hint.raise_()

    def _layout_empty_hint(self):
        hint = getattr(self, "_empty_hint", None)
        if hint is not None:
            hint.setGeometry(self.viewport().rect())

    def paint_gutter(self, event):
        show_syllables = bool(self.cfg.get("show_gutter", True))
        has_timestamps = bool(self.line_timestamps)
        if not show_syllables and not has_timestamps:
            return
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor("#0E0E13"))

        block = self.document().firstBlock()

        gutter_font = safe_qfont("Consolas", 10, bold=False)
        gutter_font.setPixelSize(10)
        gutter_font.setLetterSpacing(QFont.AbsoluteSpacing, 0.0)
        painter.setFont(gutter_font)

        warn_thresh = self.cfg.get("flow_warn_threshold", 6)
        prev_syl = None
        while block.isValid():
            block_num = block.blockNumber()
            cursor_rect = self.cursorRect(QTextCursor(block))
            top = cursor_rect.top()
            line_h = max(1, cursor_rect.height())
            if top > event.rect().bottom():
                break
            if block.isVisible() and top + line_h >= event.rect().top():
                info = self.line_syllables.get(block_num)
                is_header = bool(info and info.get("is_header"))
                text_value = block.text().strip()
                syl = int(info.get("syllables") or 0) if info else 0
                timestamp_ms = self.line_timestamps.get(block_num)
                if timestamp_ms is not None:
                    total_hundredths = max(0, int(round(timestamp_ms / 10.0)))
                    total_seconds, hundredths = divmod(total_hundredths, 100)
                    mins, secs = divmod(total_seconds, 60)
                    painter.setPen(QColor("#C9C4E8"))
                    painter.drawText(
                        0, top, 46,
                        line_h,
                        Qt.AlignRight | Qt.AlignVCenter,
                        f"{mins}:{secs:02d}.{hundredths:02d}",
                    )
                if show_syllables and text_value and not is_header and syl > 0:
                    warning = bool(prev_syl and abs(syl - prev_syl) >= warn_thresh)
                    painter.setPen(QColor("#B08050") if warning else QColor("#7C8088"))
                    painter.drawText(
                        50, top, self.gutter_width() - 59,
                        line_h,
                        Qt.AlignRight | Qt.AlignVCenter,
                        f"{syl:02d}"
                    )
                    prev_syl = syl
                elif show_syllables and text_value:
                    painter.setPen(QColor("#34363D"))
                    painter.drawText(
                        50, top, self.gutter_width() - 59,
                        line_h,
                        Qt.AlignRight | Qt.AlignVCenter,
                        "·"
                    )

            block = block.next()

    def on_cursor_moved(self):
        self.highlight_current_line()
        self.cursor_word_timer.start()

    def _extract_word_at_cursor(self) -> str:
        cur = self.textCursor()
        block = cur.block()
        line_txt = block.text()
        stripped = line_txt.strip()
        if not stripped or (stripped.startswith("[") and stripped.endswith("]")):
            return ""

        pos_in_block = cur.positionInBlock()
        if pos_in_block > 0 and (pos_in_block >= len(line_txt) or not re.match(r"[A-Za-z0-9'-]", line_txt[pos_in_block])):
            probe = pos_in_block - 1
            while probe > 0 and line_txt[probe].isspace():
                probe -= 1
            check_cur = QTextCursor(block)
            check_cur.setPosition(block.position() + probe)
            check_cur.select(QTextCursor.WordUnderCursor)
            word = check_cur.selectedText().strip()
        else:
            cur.select(QTextCursor.WordUnderCursor)
            word = cur.selectedText().strip()

        clean = re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", word)
        return clean if len(clean) >= 2 else ""

    def _emit_cursor_word(self):
        if not self.on_cursor_word_changed:
            return
        word = self._extract_word_at_cursor()
        if word:
            low = word.lower()
            if low != self.last_detected_word:
                self.last_detected_word = low
                self.on_cursor_word_changed(word)

    def highlight_current_line(self):
        self.apply_visual_highlights()

    def schedule_analysis(self):
        self.analysis_timer.start()

    @staticmethod
    def _analysis_text_without_timestamps(text: str) -> str:
        timestamp_re = re.compile(
            r"(?m)^([ \t]*)\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]"
        )
        return timestamp_re.sub(
            lambda match: match.group(1) + " " * (len(match.group(0)) - len(match.group(1))),
            text,
        )

    def run_analysis(self):
        text = self.toPlainText()
        analysis_text = self._analysis_text_without_timestamps(text)
        self._analysis_job_id += 1
        job_id = self._analysis_job_id

        if not analysis_text.strip():
            self._last_analyzed_text = text
            self.line_syllables = {}
            self.token_map = []
            self._rebuild_static_selections()
            self.apply_visual_highlights()
            self.gutter.update()
            self.on_analysis_updated({"lines": [], "tokens": [], "total_rhymes": 0})
            return

        worker = LyricAnalysisWorker(
            job_id=job_id,
            text=analysis_text,
            rhyme_window=self.cfg.get("rhyme_window", 4),
            granularity=self.cfg.get("rhyme_granularity", "syllable"),
        )
        worker.analysis_done.connect(
            lambda completed_id, _analyzed_text, result, source_text=text:
                self._on_async_analysis_done(completed_id, source_text, result)
        )
        self._stale_workers.append(worker)
        worker.finished.connect(lambda w=worker: self._cleanup_analysis_worker(w))
        self._analysis_worker = worker
        worker.start()

    def _cleanup_analysis_worker(self, worker):
        if self._analysis_worker is worker:
            self._analysis_worker = None
        if worker in self._stale_workers:
            self._stale_workers.remove(worker)
        try:
            worker.deleteLater()
        except RuntimeError:
            pass

    def _on_async_analysis_done(self, job_id: int, analyzed_text: str, result: dict):
        if job_id != self._analysis_job_id:
            return
        if analyzed_text != self.toPlainText():
            return

        self._last_analyzed_text = analyzed_text
        self.line_syllables = {item["line"]: item for item in result["lines"]}
        self.token_map = result["tokens"]
        self._rebuild_static_selections()
        self.apply_visual_highlights()
        self.gutter.update()
        self.on_analysis_updated(result)

        # Refresh the rhyme panel only when the writer has paused. While the cursor
        # timer is running they are still typing, and that timer will do the lookup.
        if not self.cursor_word_timer.isActive():
            word = self._extract_word_at_cursor()
            if (len(word) >= 3 and word.lower() == self.last_detected_word
                    and self.on_cursor_word_changed):
                self.on_cursor_word_changed(word, force_refresh=True)

    def _rebuild_search_selections(self):
        doc = self.document()
        doc_len = max(0, doc.characterCount() - 1)
        out = []
        fmt = QTextCharFormat()
        fmt.setBackground(QColor("#D97706"))
        fmt.setForeground(QColor("#FFFFFF"))
        fmt.setFontWeight(QFont.Bold)

        for s_start, s_end in self.search_spans:
            if s_end > doc_len:
                continue
            sel = QTextEdit.ExtraSelection()
            cur = QTextCursor(doc)
            cur.setPosition(s_start)
            cur.setPosition(s_end, QTextCursor.KeepAnchor)
            sel.cursor = cur
            sel.format = fmt
            out.append(sel)
        self._cached_search_selections = out

    @staticmethod
    def _soft_highlight(bg_hex: str) -> QColor:
        """Turn a rhyme hue into a low-saturation translucent editorial pill."""
        c = QColor(bg_hex)
        hue, sat, light, _alpha = c.getHslF()
        if hue < 0:
            hue = 0.75
        sat = min(0.44, max(0.16, sat * 0.55))
        light = min(0.34, max(0.24, light))
        return QColor.fromHslF(hue, sat, light, 0.82)

    def _rebuild_static_selections(self):
        selections = []
        self._pill_ranges = []
        doc = self.document()
        doc_len = max(0, doc.characterCount() - 1)
        is_solo_active = self.solo_rhyme_group is not None

        if is_solo_active and doc_len > 0:
            dim_all_sel = QTextEdit.ExtraSelection()
            dim_cur = QTextCursor(doc)
            dim_cur.select(QTextCursor.Document)
            dim_all_sel.cursor = dim_cur
            dim_all_sel.format.setForeground(QColor("#6E727A"))
            selections.append(dim_all_sel)

        hdr_fmt = QTextCharFormat()
        hdr_fmt.setForeground(QColor("#6E727A"))
        hdr_fmt.setFontWeight(QFont.Normal)
        hdr_fmt.setFontPointSize(6.0)

        ts_fmt = QTextCharFormat()
        ts_fmt.setBackground(Qt.transparent)
        ts_fmt.setForeground(QColor("#0E0E13"))
        ts_fmt.setFontWeight(QFont.Normal)
        ts_fmt.setFontPointSize(1.0)

        block = doc.firstBlock()
        while block.isValid():
            raw_line = block.text()
            txt = raw_line.strip()
            if (
                txt.startswith("[")
                and txt.endswith("]")
                and not re.match(r"^\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]$", txt)
            ):
                hdr_sel = QTextEdit.ExtraSelection()
                hdr_sel.format = hdr_fmt
                cur = QTextCursor(block)
                cur.select(QTextCursor.BlockUnderCursor)
                hdr_sel.cursor = cur
                selections.append(hdr_sel)

            if "[" in raw_line:
                for ts_m in re.finditer(
                    r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]",
                    raw_line,
                ):
                    ts_sel = QTextEdit.ExtraSelection()
                    ts_sel.format = ts_fmt
                    cur = QTextCursor(block)
                    cur.setPosition(block.position() + ts_m.start())
                    cur.setPosition(block.position() + ts_m.end(), QTextCursor.KeepAnchor)
                    ts_sel.cursor = cur
                    selections.append(ts_sel)
            block = block.next()

        hl_rhymes = self.cfg.get("highlight_rhymes", True)
        if self.cfg.get("highlight_near_rhymes", True) and not is_solo_active:
            near_fmt = QTextCharFormat()
            near_fmt.setUnderlineStyle(QTextCharFormat.DotLine)
            near_fmt.setUnderlineColor(QColor("#7C838C"))
            for tok in self.token_map:
                if tok.get("near_rhyme") and tok["rhyme_group"] is None and tok["end"] <= doc_len:
                    near_sel = QTextEdit.ExtraSelection()
                    near_cur = QTextCursor(doc)
                    near_cur.setPosition(tok["start"])
                    near_cur.setPosition(tok["end"], QTextCursor.KeepAnchor)
                    near_sel.cursor = near_cur
                    near_sel.format = near_fmt
                    selections.append(near_sel)

        syllable_mode = self.cfg.get("rhyme_granularity", "syllable") == "syllable"
        palette_formats = []
        for bg_hex, _fg_hex in RHYME_PALETTE:
            pfmt = QTextCharFormat()
            pfmt.setBackground(self._soft_highlight(bg_hex))
            pfmt.setForeground(QColor("#F7F8FA"))
            palette_formats.append(pfmt)

        dim_tok_fmt = QTextCharFormat()
        dim_tok_fmt.setForeground(QColor("#6E727A"))

        for tok in self.token_map:
            if tok["end"] > doc_len:
                continue
            has_rhyme = hl_rhymes and (tok["rhyme_group"] is not None)
            if not has_rhyme:
                continue

            span_s, span_e = tok["start"], tok["end"]
            if syllable_mode:
                span_s = max(tok["start"], min(tok.get("rhyme_start", tok["start"]), tok["end"]))
                span_e = min(tok["end"], max(tok.get("rhyme_end", tok["end"]), span_s))

            sel = QTextEdit.ExtraSelection()
            cur = QTextCursor(doc)
            cur.setPosition(span_s)
            cur.setPosition(span_e, QTextCursor.KeepAnchor)
            sel.cursor = cur

            if is_solo_active:
                active = tok["color_idx"] == self.solo_rhyme_group
                sel.format = palette_formats[self.solo_rhyme_group] if active else dim_tok_fmt
            else:
                active = True
                sel.format = palette_formats[tok["color_idx"]]
            if active:
                bg_hex = RHYME_PALETTE[tok["color_idx"] % len(RHYME_PALETTE)][0]
                self._pill_ranges.append((span_s, span_e, bg_hex))
            selections.append(sel)

        self._cached_static_selections = selections

    def _pill_rect(self, span_s: int, span_e: int, cursor=None, cull_top=None, cull_bottom=None):
        """Return the viewport pill for one coloured word, or None while it is hidden."""
        doc = self.document()
        block = doc.findBlock(span_s)
        if not block.isValid() or span_e <= span_s:
            return None
        if doc.findBlock(span_e - 1).blockNumber() != block.blockNumber():
            return None
        start = cursor if cursor is not None else QTextCursor(doc)
        start.setPosition(span_s)
        r1 = self.cursorRect(start)
        # Cull off-screen pills before the second (more expensive) lookup so a
        # repaint only pays for the words the paint event can actually show.
        if cull_top is not None and (
            r1.top() > cull_bottom or r1.top() + r1.height() < cull_top
        ):
            return None
        start.setPosition(span_e)
        r2 = self.cursorRect(start)
        if abs(r2.top() - r1.top()) <= 1:
            x2 = r2.left()
        else:
            local_s = max(0, span_s - block.position())
            local_e = max(local_s, span_e - block.position())
            x2 = r1.left() + QFontMetrics(self.font()).horizontalAdvance(block.text()[local_s:local_e])
        if x2 <= r1.left():
            return None
        pill_h = max(18.0, float(r1.height()) - 1.5)
        return QRectF(r1.left() - 3.0, float(r1.top()) + 0.5, (x2 - r1.left()) + 6.0, pill_h)

    def viewportEvent(self, event):
        result = super().viewportEvent(event)
        if event.type() == QEvent.Paint:
            self._paint_highlight_pills(event)
        return result

    _PILL_RADIUS = 4.0

    def _paint_highlight_pills(self, event):
        """Round off the rhyme pills painted by the selections.

        Qt paints an ExtraSelection as a hard rectangle, so the corners have to
        be repainted with the page colour. That used to cost one
        QPainterPath.subtracted() per pill (25 us each, ~25 ms per frame on a
        100-line song) and repainted off-screen pills as well. Building one
        even-odd path for every visible pill is the same geometry without any
        boolean path work, so a rail transition can repaint at full speed.
        """
        ranges = getattr(self, "_pill_ranges", None)
        if not ranges:
            return
        area = event.rect()
        cursor = QTextCursor(self.document())
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        found = False
        radius = self._PILL_RADIUS
        for span_s, span_e, _bg_hex in ranges:
            rect = self._pill_rect(
                span_s, span_e, cursor, area.top() - 6, area.bottom() + 6
            )
            if rect is None:
                continue
            # Outer square + inner rounded rect: with an even-odd fill the
            # result is exactly square.subtracted(pill), i.e. the four corners.
            path.addRect(rect)
            path.addRoundedRect(rect, radius, radius)
            found = True
        if not found:
            return
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setClipRect(area)
        painter.fillPath(path, QColor("#0E0E13"))
        painter.end()

    def apply_visual_highlights(self):
        line_sel = QTextEdit.ExtraSelection()
        line_sel.format.clearBackground()
        if self.solo_rhyme_group is not None:
            line_sel.format.setForeground(QColor("#6E727A"))
        line_sel.format.setProperty(QTextFormat.FullWidthSelection, True)
        line_sel.cursor = self.textCursor()
        line_sel.cursor.clearSelection()
        selections = [line_sel]
        if getattr(self, "_sync_active", False) and 0 <= getattr(self, "_active_line_index", -1) < self.document().blockCount():
            active_sel = QTextEdit.ExtraSelection()
            active_block = self.document().findBlockByNumber(self._active_line_index)
            active_sel.cursor = QTextCursor(active_block)
            active_sel.cursor.clearSelection()
            active_sel.format.setProperty(QTextFormat.FullWidthSelection, True)
            active_sel.format.setBackground(QColor("#34363D"))
            active_sel.format.setForeground(QColor("#F1F3F7"))
            selections.append(active_sel)
        self.setExtraSelections(selections + self._cached_static_selections + self._cached_search_selections)

    # --- Hold right-click on a rhyme colour: quick temporary solo --------------------
    def _rhyme_token_at(self, pt):
        if not self.cfg.get("highlight_rhymes", True):
            return None
        pos = self.cursorForPosition(pt).position()
        loose = None
        for tok in self.token_map:
            if tok["rhyme_group"] is None:
                continue
            if tok["start"] <= pos < tok["end"]:
                return tok
            if pos == tok["end"] and loose is None:
                loose = tok
        return loose

    def set_solo_group(self, group_idx: int | None):
        if self.solo_rhyme_group == group_idx:
            return
        self.solo_rhyme_group = group_idx
        self._rebuild_static_selections()
        self.apply_visual_highlights()
        self.solo_changed.emit(group_idx)

    def _begin_hold_solo(self):
        if self._hold_group is None or self._hold_active:
            return
        self._hold_saved = self.solo_rhyme_group
        self._hold_active = True
        self._suppress_menu = True  # the release must not pop the context menu
        self.set_solo_group(self._hold_group)

    def _end_hold_solo(self):
        self._hold_timer.stop()
        self._hold_group = None
        if self._hold_active:
            self._hold_active = False
            self.set_solo_group(self._hold_saved)
            QTimer.singleShot(250, self._clear_menu_suppress)

    def _clear_menu_suppress(self):
        self._suppress_menu = False

    def mousePressEvent(self, event):
        # A click must dismiss any assistive floating surface before it starts
        # a selection. Otherwise the hidden structure list can blink over the
        # text while the cursor moves and the viewport repaints.
        suppress_nocturne_tooltips(self, 350)
        QToolTip.hideText()
        hide_nocturne_tooltip()
        if hasattr(self, "_structure_popup"):
            self._close_structure_popup()
        if event.button() == Qt.RightButton:
            tok = self._rhyme_token_at(event.position().toPoint())
            if tok is not None:
                self._hold_group = tok["color_idx"]
                self._hold_timer.start()
        super().mousePressEvent(event)
        if getattr(self, "_sync_active", False) and event.button() == Qt.LeftButton:
            line_index = self.cursorForPosition(event.position().toPoint()).block().blockNumber()
            timestamp_ms = self.line_timestamps.get(line_index)
            if timestamp_ms is not None and self.on_sync_line_clicked:
                self.on_sync_line_clicked(int(timestamp_ms))
        # QTextEdit may dispatch its own help event while handling the press.
        QToolTip.hideText()
        hide_nocturne_tooltip()

    def mouseReleaseEvent(self, event):
        # The release is where a queued help event used to slip through:
        # mouseButtons() is already NoButton, so it looked like a hover.
        suppress_nocturne_tooltips(self, 300)
        QToolTip.hideText()
        hide_nocturne_tooltip()
        if event.button() == Qt.RightButton:
            was_holding = self._hold_active
            self._end_hold_solo()
            if was_holding:
                event.accept()
                return
        super().mouseReleaseEvent(event)
        QToolTip.hideText()
        hide_nocturne_tooltip()

    def focusOutEvent(self, event):
        suppress_nocturne_tooltips(self, 120)
        QToolTip.hideText()
        hide_nocturne_tooltip()
        if hasattr(self, "_structure_popup"):
            self._close_structure_popup()
        super().focusOutEvent(event)

    def hideEvent(self, event):
        suppress_nocturne_tooltips(self, 120)
        QToolTip.hideText()
        hide_nocturne_tooltip()
        if hasattr(self, "_structure_popup"):
            self._close_structure_popup()
        super().hideEvent(event)

    def contextMenuEvent(self, event):
        QToolTip.hideText()
        hide_nocturne_tooltip()
        if self._suppress_menu or self._hold_active:
            event.accept()
            return
        menu = self.createStandardContextMenu()
        cursor = self.textCursor()
        selected = cursor.selectedText().replace("\u2029", " ").strip()
        # If multiple words or a whole verse/song is selected, target the single word under the mouse instead
        if not selected or len(selected) > 32 or len(selected.split()) > 2:
            word_cursor = self.cursorForPosition(event.pos())
            word_cursor.select(QTextCursor.WordUnderCursor)
            selected = word_cursor.selectedText().strip()

        if selected and re.search(r"[A-Za-z0-9]", selected):
            preview = (selected[:24].rstrip() + "…") if len(selected) > 24 else selected
            menu.addSeparator()
            act_slang = QAction(f"➕ Add '{preview}' to Custom Slang...", self)
            act_slang.triggered.connect(lambda: self.on_quick_add_slang(selected))
            menu.addAction(act_slang)

            if self.on_set_pronunciation:
                act_pron = QAction(f"Set how I pronounce '{preview}'...", self)
                act_pron.triggered.connect(lambda: self.on_set_pronunciation(selected))
                menu.addAction(act_pron)

            act_rhyme = QAction(f"Inspect Rhymes for '{preview}'", self)
            act_rhyme.triggered.connect(lambda: self.on_word_selected(selected))
            menu.addAction(act_rhyme)

        menu.exec(event.globalPos())

    def mouseDoubleClickEvent(self, event):
        suppress_nocturne_tooltips(self, 350)
        QToolTip.hideText()
        hide_nocturne_tooltip()
        click_cur = self.cursorForPosition(event.position().toPoint())
        block = click_cur.block()
        pos_in_line = click_cur.positionInBlock()
        line_txt = block.text()
        for ts_m in re.finditer(
            r"\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]",
            line_txt,
        ):
            if ts_m.start() <= pos_in_line < ts_m.end():
                target_ms = self.line_timestamps.get(block.blockNumber())
                if self.on_timestamp_clicked:
                    if target_ms is not None:
                        self.on_timestamp_clicked(int(target_ms))
                return

        super().mouseDoubleClickEvent(event)
        cursor = self.textCursor()
        selected = cursor.selectedText().strip()
        if selected:
            self.on_word_selected(selected)

    def mouseMoveEvent(self, event):
        # Rhyme information lives in the inspector. Showing a QToolTip on every
        # pointer move created floating labels that blinked on click/selection.
        if event.buttons():
            # A drag is not a hover. Keep help events from flashing mid-selection.
            suppress_nocturne_tooltips(self, 150)
        super().mouseMoveEvent(event)

# --- SONG STRUCTURE AUTOCOMPLETE (@ TRIGGER) ---
    SONG_STRUCTURES = [
        "[Intro]",
        "[Verse 1]",
        "[Verse 2]",
        "[Verse 3]",
        "[Pre-Chorus]",
        "[Chorus]",
        "[Hook]",
        "[Post-Chorus]",
        "[Bridge]",
        "[Breakdown]",
        "[Beat Switch]",
        "[Interlude]",
        "[Outro]",
        "[Ad-libs]",
    ]

    def _style_structure_popup(self):
        if not hasattr(self, "_structure_popup"):
            return
        self._structure_popup.setStyleSheet("""
            QListWidget {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 8px;
                padding: 4px;
                outline: none;
            }
            QListWidget::item {
                color: #E4E5E7;
                background-color: transparent;
                font-size: 12px;
                font-weight: 600;
                padding: 5px 10px;
                border-radius: 5px;
            }
            QListWidget::item:hover {
                background-color: #232529;
                color: #FFFFFF;
            }
            QListWidget::item:selected {
                background-color: #232529;
                color: #FFFFFF;
            }
        """)

    def _init_structure_popup(self):
        self._structure_trigger_pos = None
        self._structure_popup = QListWidget(self)
        self._structure_popup.setFocusPolicy(Qt.NoFocus)
        self._structure_popup.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._structure_popup.setMaximumHeight(210)
        self._structure_popup.setFixedWidth(185)
        self._structure_popup.setVisible(False)
        self._style_structure_popup()
        self._structure_popup.itemClicked.connect(self._insert_selected_structure)

    def _open_structure_popup(self, trigger_pos: int):
        self._structure_trigger_pos = trigger_pos
        self._filter_structure_popup("")
        self._reposition_structure_popup()
        self._structure_popup.setVisible(True)
        self._structure_popup.raise_()

    def _close_structure_popup(self):
        self._structure_trigger_pos = None
        if hasattr(self, "_structure_popup"):
            self._structure_popup.setVisible(False)

    def _reposition_structure_popup(self):
        if not self._structure_popup.isVisible() and self._structure_trigger_pos is None:
            return
        crect = self.cursorRect()
        vp_pos = self.viewport().mapToParent(crect.bottomLeft())
        x = min(vp_pos.x(), max(6, self.width() - self._structure_popup.width() - 10))
        y = vp_pos.y() + 4
        if y + self._structure_popup.height() > self.height() - 6:
            top_pos = self.viewport().mapToParent(crect.topLeft())
            y = max(6, top_pos.y() - self._structure_popup.height() - 4)
        self._structure_popup.move(x, y)

    def _filter_structure_popup(self, query: str) -> bool:
        q = query.strip().lower()
        self._structure_popup.clear()
        for tag in self.SONG_STRUCTURES:
            clean_tag = tag.strip("[]").lower()
            if not q or q in clean_tag or q in tag.lower():
                self._structure_popup.addItem(QListWidgetItem(tag))

        if self._structure_popup.count() == 0:
            self._close_structure_popup()
            return False

        self._structure_popup.setCurrentRow(0)
        row_h = 28
        visible_rows = min(7, self._structure_popup.count())
        self._structure_popup.setFixedHeight(visible_rows * row_h + 10)
        return True

    def _insert_selected_structure(self, item: QListWidgetItem | None = None):
        if item is None:
            item = self._structure_popup.currentItem()
        if item is None or self._structure_trigger_pos is None:
            self._close_structure_popup()
            return

        tag = item.text()
        cur = self.textCursor()
        end_pos = cur.position()
        start_pos = max(0, min(self._structure_trigger_pos, end_pos))

        cur.setPosition(start_pos)
        cur.setPosition(end_pos, QTextCursor.KeepAnchor)
        cur.insertText(tag)
        self.setTextCursor(cur)

        self._close_structure_popup()
        self.setFocus()

    def keyPressEvent(self, event):
        mods = event.modifiers()
        if event.key() == Qt.Key_Space and (
            self._sync_active
            or bool(getattr(self._main_window_ref, "lyric_sync_active", False))
        ):
            if not event.isAutoRepeat() and self._main_window_ref is not None:
                self._main_window_ref.stamp_timestamp_on_current_line(silent=True)
            event.accept()
            return
        if event.key() in (Qt.Key_Up, Qt.Key_Down) and bool(mods & Qt.AltModifier):
            direction = -1 if event.key() == Qt.Key_Up else 1
            if getattr(self, "on_sync_line_step", None):
                self.on_sync_line_step(direction)
            event.accept()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and bool(mods & Qt.ControlModifier):
            if getattr(self, "_main_window_ref", None) is not None:
                self._main_window_ref.stamp_timestamp_on_current_line(silent=True)
            event.accept()
            return
        if hasattr(self, "_structure_popup") and self._structure_popup.isVisible():
            key = event.key()
            if key == Qt.Key_Down:
                nxt = (self._structure_popup.currentRow() + 1) % self._structure_popup.count()
                self._structure_popup.setCurrentRow(nxt)
                return
            if key == Qt.Key_Up:
                prv = (self._structure_popup.currentRow() - 1) % self._structure_popup.count()
                self._structure_popup.setCurrentRow(prv)
                return
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
                self._insert_selected_structure()
                return
            if key == Qt.Key_Escape:
                self._close_structure_popup()
                return

        super().keyPressEvent(event)

        if event.text() in ("@", "["):
            trigger_pos = max(0, self.textCursor().position() - 1)
            self._open_structure_popup(trigger_pos)
            return

        if hasattr(self, "_structure_popup") and self._structure_popup.isVisible() and self._structure_trigger_pos is not None:
            cur_pos = self.textCursor().position()
            if cur_pos <= self._structure_trigger_pos:
                self._close_structure_popup()
                return

            doc_text = self.toPlainText()
            typed_slice = doc_text[self._structure_trigger_pos:cur_pos]
            if (
                not typed_slice.startswith(("@", "["))
                or "\n" in typed_slice
                or " " in typed_slice
                or "]" in typed_slice
            ):
                self._close_structure_popup()
                return

            if self._filter_structure_popup(typed_slice[1:]):
                self._reposition_structure_popup()

# =====================================================================
# MODAL DIM OVERLAY (50% BACKDROP WHEN ANY DIALOG OPENS)
# =====================================================================
class ModalDimOverlay(QWidget):
    """Automatically dims the main window by 50% whenever any child QDialog is visible."""
    def __init__(self, parent_window: QMainWindow):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.hide()

        self._sync_scheduled = False
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
        parent_window.installEventFilter(self)
        parent_window.destroyed.connect(self._cleanup)

    def _cleanup(self):
        app = QApplication.instance()
        if app:
            app.removeEventFilter(self)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 128))

    def _schedule_sync(self):
        if self._sync_scheduled:
            return
        self._sync_scheduled = True
        QTimer.singleShot(10, self._sync_overlay_state)

    def _sync_overlay_state(self):
        self._sync_scheduled = False
        if not self.parent_window or not self.parent_window.isVisible():
            return

        has_dialog = any(
            isinstance(w, QDialog) and w.isVisible()
            for w in QApplication.topLevelWidgets()
        )
        if has_dialog:
            target_rect = self.parent_window.rect()
            if self.geometry() != target_rect:
                self.setGeometry(target_rect)
            if not self.isVisible():
                self.raise_()
                self.show()
        else:
            if self.isVisible():
                self.hide()

    def eventFilter(self, watched, event):
        etype = event.type()
        if watched is self.parent_window and etype == QEvent.Resize:
            if self.isVisible():
                self.setGeometry(self.parent_window.rect())
        elif isinstance(watched, QDialog) and etype in (QEvent.Show, QEvent.Hide, QEvent.Close):
            self._schedule_sync()
        return super().eventFilter(watched, event)


# =====================================================================
# REFERENCE CHROME HELPERS (Minima-style line icons, switches, brand mark)
# =====================================================================
_ICON_PATHS = {
    "home": '<path d="M3.5 10.5 12 3l8.5 7.5"/><path d="M5.5 9.5V21h13V9.5"/><path d="M9.5 21v-6h5v6"/>',
    "profile": '<circle cx="12" cy="8" r="3.2"/><path d="M5.5 20a6.5 6.5 0 0 1 13 0"/>',
    "editor": '<path d="m4 16.8-.8 4 4-.8L19.5 7.7l-3.2-3.2L4 16.8Z"/><path d="m14.8 6.2 3.2 3.2"/>',
    "rhyme": '<circle cx="5" cy="6" r="2"/><circle cx="19" cy="7" r="2"/><circle cx="11" cy="19" r="2"/><path d="m6.8 7 10.4-.1M6.3 7.8l3.5 9.4m7-8.8-4.8 9"/>',
    "audio": '<path d="M3 12h2.5l2-5 4 10 2.5-7 1.5 2H21"/>',
    "backup": '<path d="M4 8.5a3.5 3.5 0 0 1 6.7-1.4A4.8 4.8 0 0 1 12 16.5H5a4 4 0 0 1-1-8Z"/><path d="M12 21v-7m-2.5 2.5L12 14l2.5 2.5"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "lyrics": '<circle cx="12" cy="12" r="8.5"/><path d="M8.4 16.2 12 7.2l3.6 9M9.7 13.2h4.6"/>',
    "analysis": '<path d="M3 12h3.2l2.3-6 4.2 12 2.7-8 1.7 2h3.9"/>',
    "tools": '<rect x="3.2" y="3.2" width="7" height="7" rx="1.4"/><rect x="13.8" y="3.2" width="7" height="7" rx="1.4"/><rect x="3.2" y="13.8" width="7" height="7" rx="1.4"/><rect x="13.8" y="13.8" width="7" height="7" rx="1.4"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5l-2.1 2.1M7.6 16.4l-2.1 2.1"/><circle cx="12" cy="12" r="7.4"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.5 15.5 4.3 4.3"/>',
    "prev": '<path d="M6.5 5v14"/><path d="m19 5.5-9 6.5 9 6.5z"/>',
    "next": '<path d="M17.5 5v14"/><path d="m5 5.5 9 6.5-9 6.5z"/>',
    "play": '<path d="M8 4.8 20 12 8 19.2z" fill="__COLOR__" stroke="none"/>',
    "pause": '<rect x="7" y="5" width="3.4" height="14" rx="1" fill="__COLOR__" stroke="none"/><rect x="13.6" y="5" width="3.4" height="14" rx="1" fill="__COLOR__" stroke="none"/>',
    "repeat": '<path d="M4 9V7.5A3.5 3.5 0 0 1 7.5 4H18"/><path d="m15 1 3 3-3 3"/><path d="M20 15v1.5A3.5 3.5 0 0 1 16.5 20H6"/><path d="m9 23-3-3 3-3"/>',
    "volume": '<path d="M4 9.5v5h3.5L13 19V5L7.5 9.5z"/><path d="M16.2 8.7a4.7 4.7 0 0 1 0 6.6M18.8 6.2a8.2 8.2 0 0 1 0 11.6"/>',
    "mute": '<path d="M4 9.5v5h3.5L13 19V5L7.5 9.5z"/><path d="m16.5 9 5 6M21.5 9l-5 6"/>',
    "more": '<circle cx="5" cy="12" r="1.4" fill="__COLOR__" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="__COLOR__" stroke="none"/><circle cx="19" cy="12" r="1.4" fill="__COLOR__" stroke="none"/>',
    "speaker": '<path d="M4 9.5v5h3.4L13 19V5L7.4 9.5z"/><path d="M16.4 8.7a4.7 4.7 0 0 1 0 6.6M19 6.2a8.2 8.2 0 0 1 0 11.6"/>',
    "chevron_left": '<path d="m14.5 6-6 6 6 6"/>',
    "chevron_right": '<path d="m9.5 6 6 6-6 6"/>',
    "chevron_down": '<path d="m6 9.5 6 6 6-6"/>',
    "chevron_up": '<path d="m6 14.5 6-6 6 6"/>',
    "collapse_left": '<path d="m11.5 6.5-5.5 5.5 5.5 5.5"/><path d="m18 6.5-5.5 5.5 5.5 5.5"/>',
    "collapse_right": '<path d="m12.5 6.5 5.5 5.5-5.5 5.5"/><path d="m6 6.5 5.5 5.5L6 17.5"/>',
    "wave": '<path d="M3 12h2.2l1.7-4.4 3.1 9.2 3-12 3.1 9.2 1.8-4.4H21"/>',
    "bin": '<path d="M4.5 6.5h15M9.5 3.5h5M6.5 6.5l.8 14h9.4l.8-14M10 10v7M14 10v7"/>',
    "fullscreen": '<path d="M8.5 3.5H3.5v5M15.5 3.5h5v5M8.5 20.5h-5v-5M15.5 20.5h5v-5"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19.2 6.8"/>',
    "list": '<path d="M8 6.5h12M8 12h12M8 17.5h12"/><circle cx="4" cy="6.5" r="1" fill="__COLOR__" stroke="none"/><circle cx="4" cy="12" r="1" fill="__COLOR__" stroke="none"/><circle cx="4" cy="17.5" r="1" fill="__COLOR__" stroke="none"/>',
    "import": '<path d="M12 3.5v11M7.5 10.5 12 15l4.5-4.5"/><path d="M4 16.5v3.2h16v-3.2"/>',
    "export": '<path d="M12 15.5v-11M7.5 8.5 12 4l4.5 4.5"/><path d="M4 16.5v3.2h16v-3.2"/>',
    "clean": '<path d="M5 19.5 15.8 8.7M13.6 4.2l3.2-2.1M19.8 10.4l2.1-3.2M4 7h4M6 5v4M18.5 16.5h3M20 15v3"/>',
    "filter": '<path d="M4 5.5h16l-6.1 7v5l-3.8 2.1v-7.1Z"/>',
    "sort": '<path d="M7 4.5v15M4 16.5l3 3 3-3M17 19.5v-15M14 7.5l3-3 3 3"/>',
    "score": '<path d="M4 19V9M10 19V5M16 19v-7M22 19V3"/>',
    "vault": '<rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M7 9v6M17 9v6"/>',
    "pin": '<path d="M9 3.5h6M10 3.5v5.2l-2.2 3.1h8.4L14 8.7V3.5M12 11.8V20"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "minimize": '<path d="M5.5 12h13"/>',
    "maximize": '<rect x="5.5" y="5.5" width="13" height="13" rx="2"/>',
    "restore": '<path d="M8 4.5h9.5a2 2 0 0 1 2 2V16"/><rect x="4.5" y="7.5" width="12" height="12" rx="1.8"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    "bolt": '<path d="M13.4 2.6 5.6 13.4h5.3l-.5 8 7.9-11h-5.4l.5-7.8Z"/>',
    "plus": '<path d="M12 5.2v13.6M5.2 12h13.6"/>',
    "swap": '<path d="M4 8.6h13.2M14.1 5.4l3.2 3.2-3.2 3.2"/><path d="M20 15.4H6.8M9.9 12.2 6.7 15.4l3.2 3.2"/>',
}


def _icon_file(name: str, color: str, size: int) -> str:
    body = _ICON_PATHS.get(name, _ICON_PATHS["wave"]).replace("__COLOR__", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.65" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )
    folder = os.path.join(tempfile.gettempdir(), "nocturne_ref_icons")
    os.makedirs(folder, exist_ok=True)
    digest = hashlib.md5((name + color + str(size)).encode("utf-8")).hexdigest()[:10]
    path = os.path.join(folder, f"{name}_{digest}.svg")
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg)
    except OSError:
        pass
    return path.replace("\\", "/")


def build_stroke_icon(name: str, color: str = "#8E939E", active_color: str | None = None, size: int = 18) -> QIcon:
    """Crisp monochrome line icon; checked buttons use the supplied active tint."""
    icon = QIcon()
    icon.addFile(_icon_file(name, color, size), QSize(size, size), QIcon.Normal, QIcon.Off)
    if active_color:
        icon.addFile(_icon_file(name, active_color, size), QSize(size, size), QIcon.Normal, QIcon.On)
    return icon


SIDEBAR_NAV_ICON_SIZE = 14
SIDEBAR_ICON_SLOT_SIZE = 38
SIDEBAR_ICON_INSET = 10
SIDEBAR_LABEL_GAP = 10


def build_sidebar_rail_icon(
    name: str,
    color: str = "#8E939E",
    active_color: str = "#FFFFFF",
    size: int = 18,
    canvas_size: int = 38,
) -> QIcon:
    base = build_stroke_icon(name, color, active_color, size)
    icon = QIcon()
    offset = (canvas_size - size) // 2
    for state in (QIcon.Off, QIcon.On):
        glyph = base.pixmap(QSize(size, size), QIcon.Normal, state)
        dpr = max(1.0, glyph.devicePixelRatio())
        canvas = QPixmap(
            int(round(canvas_size * dpr)),
            int(round(canvas_size * dpr)),
        )
        canvas.fill(Qt.transparent)
        canvas.setDevicePixelRatio(dpr)
        painter = QPainter(canvas)
        painter.drawPixmap(offset, offset, glyph)
        painter.end()
        icon.addPixmap(canvas, QIcon.Normal, state)
    return icon


def build_aligned_nav_icon(
    name: str,
    color: str = "#8E939E",
    active_color: str = "#FFFFFF",
    size: int = SIDEBAR_NAV_ICON_SIZE,
    box_w: int = SIDEBAR_NAV_ICON_SIZE,
    left_pad: int = 1,
) -> QIcon:
    """Stroke icon whose glyph is shifted to a common left offset.

    Glyphs have different ink widths, so centering each in its box leaves the
    column of icons with ragged left edges. Shifting every glyph so its ink
    starts at the same ``left_pad`` keeps all icon positions identical.
    """
    base = build_stroke_icon(name, color, active_color, size)
    icon = QIcon()
    for state in (QIcon.Off, QIcon.On):
        glyph = base.pixmap(QSize(size, size), QIcon.Normal, state)
        dpr = max(1.0, float(glyph.devicePixelRatio()))
        gi = glyph.toImage()
        gw, gh = gi.width(), gi.height()
        left_dev = gw
        for x in range(gw):
            for y in range(gh):
                if gi.pixelColor(x, y).alpha() > 16:
                    if x < left_dev:
                        left_dev = x
                    break
        canvas = QImage(
            int(round(box_w * dpr)), int(round(size * dpr)),
            QImage.Format_ARGB32_Premultiplied,
        )
        canvas.fill(Qt.transparent)
        painter = QPainter(canvas)
        painter.drawImage(int(round(left_pad * dpr)) - left_dev, 0, gi)
        painter.end()
        pm = QPixmap.fromImage(canvas)
        pm.setDevicePixelRatio(dpr)
        icon.addPixmap(pm, QIcon.Normal, state)
    return icon


def create_track_thumb_pixmap(size: int = 22) -> QPixmap:
    """Dark rounded track badge with three lyric lines, used in Track Explorer rows."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    box = QRectF(0.5, 0.5, size - 1.0, size - 1.0)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0A0B0D"))
    p.drawRoundedRect(box, 4.0, 4.0)
    pen = QPen(QColor("#B9BBBF"), 1.1)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    cx = size / 2.0
    for dy, width in ((-4.0, 7.0), (0.0, 9.0), (4.0, 5.5)):
        p.drawLine(QPointF(cx - width / 2.0, size / 2.0 + dy), QPointF(cx + width / 2.0, size / 2.0 + dy))
    p.end()
    return pm


class ReferenceToggle(QPushButton):
    """Compact reference switch: muted tinted track with a white sliding knob."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setFixedSize(32, 18)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._hover = False
        self._checked_track = QColor("#4A4468")
        self._checked_track_hover = QColor("#5B5478")

    def set_checked_track(self, base: str, hover: str):
        self._checked_track = QColor(base)
        self._checked_track_hover = QColor(hover)
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if not self.isEnabled():
            track = QColor("#24262A")
        elif self.isChecked():
            track = self._checked_track if not self._hover else self._checked_track_hover
        else:
            track = QColor("#232529" if not self._hover else "#34363D")
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
        d = 12.0
        x = self.width() - d - 3.0 if self.isChecked() else 3.0
        p.setBrush(QColor("#F0F1F2") if self.isEnabled() else QColor("#6E727A"))
        p.drawEllipse(QRectF(x, 3.0, d, d))
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#5B5478"), 1))
            p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2, self.height() - 2),
                              (self.height() - 2) / 2.0, (self.height() - 2) / 2.0)
        p.end()


class TransportIconButton(QPushButton):
    """Borderless transport icon that tints to white on hover."""

    def __init__(
        self,
        icon_name: str,
        icon_size: int = 14,
        base_color: str = "#8E939E",
        hover_color: str = "#FFFFFF",
        checked_color: str = "#FFFFFF",
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("PlayerCtrl")
        self.setFixedSize(24, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._icon_name = icon_name
        self._icon_size = icon_size
        self._base_color = base_color
        self._hover_color = hover_color
        self._checked_color = checked_color
        self._hovered = False
        self.toggled.connect(lambda _checked: self._refresh_icon())
        self._refresh_icon()

    def set_icon_name(self, icon_name: str):
        self._icon_name = icon_name
        self._refresh_icon()

    def _refresh_icon(self):
        if self._hovered:
            color = self._hover_color
        elif self.isCheckable() and self.isChecked():
            color = self._checked_color
        else:
            color = self._base_color
        self.setIcon(
            build_stroke_icon(self._icon_name, color, None, self._icon_size)
        )
        self.setIconSize(QSize(self._icon_size, self._icon_size))

    def enterEvent(self, event):
        self._hovered = True
        self._refresh_icon()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self._refresh_icon()
        super().leaveEvent(event)


# =====================================================================
# MAIN STUDIO WINDOW
# =====================================================================
class IdleActivityFilter(QObject):
    """Restarts the auto-lock countdown on keyboard or mouse activity."""

    ACTIVITY = (QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.Wheel)

    def __init__(self, timer: QTimer, parent=None):
        super().__init__(parent)
        self._timer = timer
        self.interval_ms = 0

    def eventFilter(self, watched, event):
        if event.type() in self.ACTIVITY and self._timer.isActive():
            self._timer.start(self.interval_ms)  # always the full configured delay
        return False


class ElidedLabel(QLabel):
    """QLabel yang memendekkan teks panjang (...) secara automatik tanpa melebarkan sidebar."""
    def __init__(self, text: str = "", elide_mode=Qt.ElideRight, parent=None):
        super().__init__(text, parent)
        self._full_text = text
        self._elide_mode = elide_mode
        self.setToolTip(text if text else "")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._update_elided_text()

    def setText(self, text: str):
        self._full_text = text
        self.setToolTip(text if text else "")
        self._update_elided_text()

    def text(self) -> str:
        return self._full_text

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided_text()

    def _update_elided_text(self):
        avail_w = max(0, self.width() - 4) if self.width() > 0 else 230
        elided = self.fontMetrics().elidedText(self._full_text, self._elide_mode, avail_w)
        super().setText(elided)


class ClickableLabel(QLabel):
    """Quiet label that behaves like a link: pointer cursor, click signal and an
    exact pixel letter-spacing (Qt style sheets silently drop letter-spacing)."""

    clicked = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self._pressed = False
        self._hovering = False
        self._link_active = True
        self._tracking = 0.0
        self._text_color = None
        self._hover_color = None

    def set_link(self, active: bool):
        """Only an active link shows the pointer cursor and emits clicks."""
        self._link_active = bool(active)
        self.setCursor(Qt.PointingHandCursor if self._link_active else Qt.ArrowCursor)

    def set_tracking(self, px: float, text_color: str | None = None, hover_color: str | None = None):
        self._tracking = max(0.0, float(px or 0.0))
        self._text_color = text_color
        self._hover_color = hover_color
        # Tracking widens the run past the label's tight size hint, so reserve room.
        if self._tracking > 0.0 and self._text_color:
            needed = QFontMetricsF(self.font()).horizontalAdvance(self.text())
            needed += self._tracking * max(0, len(self.text()) - 1)
            self.setMinimumWidth(int(needed) + 4)
        else:
            self.setMinimumWidth(0)
        self.update()

    def enterEvent(self, event):
        if self._hover_color:
            self._hovering = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._hovering:
            self._hovering = False
            self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        if self._tracking <= 0.0 or not self._text_color:
            super().paintEvent(event)
            return
        painter = QPainter(self)
        font = QFont(self.font())
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, self._tracking)
        painter.setFont(font)
        color = self._hover_color if (self._hovering and self._hover_color) else self._text_color
        painter.setPen(QColor(color))
        painter.drawText(self.contentsRect(), int(self.alignment()), self.text())

    def mousePressEvent(self, event):
        if self._link_active and event.button() == Qt.LeftButton:
            self._pressed = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            if self._link_active and self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class PlayerAudioLabel(ElidedLabel):
    """Player filename label; acts as a load button only while empty."""

    clicked = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, Qt.ElideRight, parent)
        self._clickable = False
        self._normal_color = "#8E939E"
        self.setCursor(Qt.ArrowCursor)
        self._refresh_color()

    def set_text_color(self, color: str):
        self._normal_color = color
        self._refresh_color()

    def _refresh_color(self):
        color = "#FFFFFF" if self._clickable and self.hasFocus() else self._normal_color
        super().setStyleSheet(
            f"background: transparent; border: none; color: {color};"
        )

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._refresh_color()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._refresh_color()

    def set_clickable(self, clickable: bool):
        self._clickable = bool(clickable)
        self.setCursor(Qt.PointingHandCursor if self._clickable else Qt.ArrowCursor)
        self.setFocusPolicy(Qt.StrongFocus if self._clickable else Qt.NoFocus)
        self.setAccessibleName("Load audio file" if self._clickable else "Loaded audio file")
        self._refresh_color()

    def mouseReleaseEvent(self, event):
        if (
            self._clickable
            and event.button() == Qt.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if (
            self._clickable
            and not event.isAutoRepeat()
            and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space)
        ):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class HomeHeadlineLabel(QLabel):
    """Borderless, keyboard-activatable Home headline that cycles the daily phrase."""

    clicked = Signal()

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setObjectName("HomeTitle")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setAccessibleName("Studio headline")
        self.setAccessibleDescription("Click or press Enter to change the greeting phrase")

    def mouseReleaseEvent(self, event):
        if (
            event.button() == Qt.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if (
            not event.isAutoRepeat()
            and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space)
        ):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class PinCapsule(QWidget):
    """Dark floating capsule that shows a pin's label + timestamp.

    Kept hidden at rest; shown only while hovering a pin or when the playhead
    crosses a pinned timestamp. Rendered with a 1px border and 6px radius so it
    reads as a crisp, quiet overlay above the waveform.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.ToolTip
            | Qt.FramelessWindowHint
            | Qt.WindowDoesNotAcceptFocus
            | Qt.WindowTransparentForInput
            | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._text = ""
        self.setFont(safe_qfont("SF-Pro-Display-Regular", 9, True))

    def set_capsule_text(self, text: str):
        self._text = text or ""
        fm = QFontMetrics(self.font())
        width = fm.horizontalAdvance(self._text) + 22
        self.resize(max(44, width), 22)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1B1C21"))
        p.drawRoundedRect(box, 6.0, 6.0)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#34363D"), 1.0))
        p.drawRoundedRect(box, 6.0, 6.0)
        p.setPen(QColor("#E4E5E7"))
        p.drawText(self.rect(), Qt.AlignCenter, self._text)
        p.end()


class BeatSeekBar(QWidget):
    """Interactive audio seekbar with clickable/draggable scrubbing and visual timestamp marker pins."""
    seek_requested = Signal(int)
    scrub_started = Signal()
    scrub_finished = Signal(int)
    playback_toggle_requested = Signal()
    drop_pin_requested = Signal(int)
    marker_activated = Signal(int)
    marker_context_requested = Signal(int, QPoint)

    _PIN_COLOR = "#A8A2CE"
    _HOVER_TOLERANCE_PX = 7.0
    _PLAYHEAD_CAPSULE_MS = 1200

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("BeatWaveform")
        self.setFixedHeight(28)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Audio waveform; press Space to play or pause")
        self.setAccessibleDescription(
            "Double-click to pin a timestamp. Click a pin to seek to it. "
            "Right-click a pin for rename, lyric section, and remove."
        )
        self.setStyleSheet("background: transparent; border: none;")
        self.duration_ms = 0
        self.position_ms = 0
        self.markers = []  # list of {"time_ms": int, "label": str}
        self.micro_ticks = []
        self.waveform_peaks = []
        self._dragging = False
        self._pointer_focus = False
        self._capsule = None
        self._tooltips_suppressed = False
        self._capsule_idx = -1
        self._capsule_source = None
        self._hover_marker_idx = -1
        self._flash_marker_idx = -1
        self._tracked_window = None
        self._playhead_capsule_timer = QTimer(self)
        self._playhead_capsule_timer.setSingleShot(True)
        self._playhead_capsule_timer.timeout.connect(self._clear_playhead_capsule)

    def set_waveform(self, peaks: list[float]):
        """Use peaks extracted from the loaded audio; empty means a flat line."""
        cleaned = []
        for value in peaks or []:
            try:
                peak = float(value)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(peak):
                peak = 0.0
            cleaned.append(max(0.0, min(1.0, peak)))
        self.waveform_peaks = cleaned if cleaned and max(cleaned) > 0.0 else []
        self.update()

    def clear_waveform(self):
        if self.waveform_peaks:
            self.waveform_peaks = []
            self.update()

    def set_duration(self, duration_ms: int):
        self.duration_ms = max(0, int(duration_ms))
        if self.duration_ms <= 0:
            self._reset_capsule_state()
        self.update()

    def set_position(self, pos_ms: int, from_playback: bool = False):
        """Move the playhead; playback updates can flash a crossed pin's capsule."""
        if self._dragging:
            return
        previous_ms = self.position_ms
        new_ms = max(0, int(pos_ms))
        if self.duration_ms > 0:
            new_ms = min(new_ms, self.duration_ms)
        self.position_ms = new_ms
        if from_playback and 0 < new_ms - previous_ms <= 1500:
            self._flash_crossed_marker(previous_ms, new_ms)
        self.update()

    def set_markers(self, markers: list[dict]):
        self.markers = list(markers)
        # Pin indexes are positional, so any add/remove invalidates both the
        # hover target and a transient playhead capsule.
        self._reset_capsule_state()
        self.update()

    def set_micro_ticks(self, timestamps_ms: list[int]):
        self.micro_ticks = sorted({max(0, int(ms)) for ms in (timestamps_ms or [])})
        self.update()

    def _x_to_ms(self, x: float) -> int:
        if self.duration_ms <= 0:
            return 0
        pad = 6.0
        usable = max(1.0, self.width() - pad * 2.0)
        ratio = max(0.0, min(1.0, (x - pad) / usable))
        return int(ratio * self.duration_ms)

    def _display_duration_ms(self) -> int:
        if self.duration_ms > 0:
            return self.duration_ms
        times = [int(m.get("time_ms", 0)) for m in self.markers]
        times.extend(int(ms) for ms in getattr(self, "micro_ticks", []))
        return max(60_000, max(times, default=0) + 10_000) if times else 0

    def _ms_to_x(self, ms: int, duration_ms: int | None = None) -> float:
        pad = 6.0
        usable = max(1.0, self.width() - pad * 2.0)
        duration_ms = self.duration_ms if duration_ms is None else max(0, int(duration_ms))
        if duration_ms <= 0:
            return pad
        ratio = max(0.0, min(1.0, ms / float(duration_ms)))
        return pad + ratio * usable

    def _format_ms(self, ms: int) -> str:
        sec = max(0, int(ms // 1000))
        return f"{sec // 60}:{sec % 60:02d}"

    def _marker_index_at_x(self, x: float) -> int:
        for idx, m in enumerate(self.markers):
            mx = self._ms_to_x(int(m["time_ms"]))
            if abs(x - mx) <= self._HOVER_TOLERANCE_PX:
                return idx
        return -1

    def _flash_crossed_marker(self, previous_ms: int, new_ms: int):
        """Flash one capsule as playback passes a pin, then fade it automatically."""
        if (
            self._tooltips_suppressed
            or not self.isVisible()
            or new_ms <= previous_ms
            or not self.markers
        ):
            return
        for idx, m in enumerate(self.markers):
            marker_ms = int(m["time_ms"])
            if previous_ms < marker_ms <= new_ms:
                self._flash_marker_idx = idx
                self._playhead_capsule_timer.start(self._PLAYHEAD_CAPSULE_MS)
                self._sync_capsule()
                return

    def _ensure_capsule(self) -> "PinCapsule":
        if self._capsule is None:
            self._capsule = PinCapsule(self)
        return self._capsule

    def _position_capsule(self, marker_x: float):
        if self._capsule is None:
            return
        capsule = self._capsule
        global_x = self.mapToGlobal(QPoint(int(round(marker_x)), 0)).x()
        global_y = self.mapToGlobal(QPoint(0, 0)).y()
        x = global_x - capsule.width() / 2.0
        y = global_y - capsule.height() - 6.0
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            x = max(
                available.left() + 8.0,
                min(x, available.right() - capsule.width() - 8.0),
            )
            y = max(
                available.top() + 4.0,
                min(y, available.bottom() - capsule.height() - 4.0),
            )
        capsule.move(int(round(x)), int(round(y)))

    def _show_capsule(self, idx: int, source: str):
        if self._tooltips_suppressed or not self.isVisible():
            self._hide_capsule()
            return
        if not (0 <= idx < len(self.markers)):
            self._hide_capsule()
            return
        m = self.markers[idx]
        capsule = self._ensure_capsule()
        capsule.set_capsule_text(f"{m['label']} • {self._format_ms(int(m['time_ms']))}")
        self._position_capsule(self._ms_to_x(int(m["time_ms"])))
        if not capsule.isVisible():
            capsule.show()
        capsule.raise_()
        if idx != self._capsule_idx or source != self._capsule_source:
            self._capsule_idx = idx
            self._capsule_source = source
            self.update()

    def _hide_capsule(self):
        if self._capsule is not None and self._capsule.isVisible():
            self._capsule.hide()
        if self._capsule_idx != -1:
            self.update()
        self._capsule_idx = -1
        self._capsule_source = None

    def _sync_capsule(self):
        """Hover wins over a transient playhead flash; never show both."""
        if self._tooltips_suppressed or not self.isVisible():
            self._hide_capsule()
            return
        idx = self._hover_marker_idx
        source = "hover"
        if not (0 <= idx < len(self.markers)):
            idx = self._flash_marker_idx
            source = "playhead"
        if 0 <= idx < len(self.markers):
            self._show_capsule(idx, source)
        else:
            self._hide_capsule()

    def _set_hover_marker(self, idx: int):
        if idx == self._hover_marker_idx:
            return
        self._hover_marker_idx = idx
        self._sync_capsule()

    def _reset_capsule_state(self):
        self._playhead_capsule_timer.stop()
        self._hover_marker_idx = -1
        self._flash_marker_idx = -1
        self._hide_capsule()

    def set_tooltips_suppressed(self, suppressed: bool):
        self._tooltips_suppressed = bool(suppressed)
        if self._tooltips_suppressed:
            self._reset_capsule_state()

    def clear_transient_capsule(self):
        """Drop a playhead-crossing capsule after an explicit seek or pause."""
        self._playhead_capsule_timer.stop()
        self._clear_playhead_capsule()

    def _clear_playhead_capsule(self):
        self._flash_marker_idx = -1
        self._sync_capsule()

    def mousePressEvent(self, event):
        click_x = event.position().x()
        if self.duration_ms > 0:
            self.clear_transient_capsule()
        if event.button() == Qt.RightButton and self.duration_ms > 0:
            idx = self._marker_index_at_x(click_x)
            if idx >= 0:
                # Do not keep a capsule hanging over the context menu.
                self._set_hover_marker(-1)
                self.marker_context_requested.emit(idx, event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.LeftButton and self.duration_ms > 0:
            self._pointer_focus = True
            self.setFocus(Qt.MouseFocusReason)
            idx = self._marker_index_at_x(click_x)
            if idx >= 0:
                marker_ms = int(self.markers[idx]["time_ms"])
                self._dragging = False
                self.position_ms = marker_ms
                self._set_hover_marker(idx)
                self.update()
                self.marker_activated.emit(idx)
                event.accept()
                return
            target_ms = self._x_to_ms(click_x)
            self._set_hover_marker(-1)
            self._dragging = True
            self.position_ms = target_ms
            self.update()
            self.scrub_started.emit()
            self.seek_requested.emit(target_ms)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.duration_ms > 0:
            click_x = event.position().x()
            idx = self._marker_index_at_x(click_x)
            if idx >= 0:
                # Re-clicking an existing pin seeks to it instead of re-pinning.
                self.marker_activated.emit(idx)
            else:
                self.drop_pin_requested.emit(self._x_to_ms(click_x))
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        if self._tooltips_suppressed or not self.isVisible():
            self._set_hover_marker(-1)
            event.accept()
            return
        x = event.position().x()
        if self._dragging and self.duration_ms > 0:
            target_ms = self._x_to_ms(x)
            self.position_ms = target_ms
            self.update()
            self.seek_requested.emit(target_ms)
            return

        idx = self._marker_index_at_x(x) if self.duration_ms > 0 else -1
        self._set_hover_marker(idx)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            target_ms = self._x_to_ms(event.position().x())
            self.position_ms = target_ms
            self.update()
            self.scrub_finished.emit(target_ms)
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        self._set_hover_marker(-1)
        super().leaveEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        window = self.window()
        if window is not None and window is not self and window is not self._tracked_window:
            if self._tracked_window is not None:
                try:
                    self._tracked_window.removeEventFilter(self)
                except RuntimeError:
                    pass
            window.installEventFilter(self)
            self._tracked_window = window

    def hideEvent(self, event):
        self._reset_capsule_state()
        super().hideEvent(event)

    def resizeEvent(self, event):
        self._reset_capsule_state()
        super().resizeEvent(event)

    def eventFilter(self, watched, event):
        if watched is self._tracked_window and event.type() in (
            QEvent.Move,
            QEvent.Resize,
            QEvent.Hide,
            QEvent.Close,
            QEvent.WindowDeactivate,
            QEvent.WindowStateChange,
        ):
            self._reset_capsule_state()
        return super().eventFilter(watched, event)

    def focusOutEvent(self, event):
        self._pointer_focus = False
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and event.modifiers() == Qt.NoModifier:
            if not event.isAutoRepeat():
                self.playback_toggle_requested.emit()
            event.accept()
            return
        if event.key() == Qt.Key_M and event.modifiers() == Qt.NoModifier:
            if not event.isAutoRepeat():
                self.drop_pin_requested.emit(int(self.position_ms))
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pad = 6.0
        cy = self.height() / 2.0
        display_duration = self._display_duration_ms()
        head_x = self._ms_to_x(self.position_ms) if self.duration_ms > 0 else pad

        # The widget itself is transparent; only the waveform marks are painted.
        # No audio / no peaks collapses to a single quiet baseline.
        gap = 2.0
        bar_w = 1.5
        usable = max(1.0, self.width() - pad * 2.0)
        peaks = self.waveform_peaks

        if not peaks:
            pen = QPen(QColor("#34363D"), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(pad, cy), QPointF(max(pad, self.width() - pad), cy))
        else:
            bars = max(20, int(usable / (bar_w + gap)))
            total_w = bars * (bar_w + gap) - gap
            start_x = pad + max(0.0, (usable - total_w) / 2.0)
            peak_count = len(peaks)
            played_color = QColor("#9CA3AF")
            unplayed_color = QColor("#34363D")
            p.setPen(Qt.NoPen)
            for i in range(bars):
                src_start = (i * peak_count) // bars
                src_end = max(src_start + 1, ((i + 1) * peak_count) // bars)
                window = peaks[src_start:src_end]
                amp = (sum(window) / len(window)) if window else 0.0
                h = max(1.5, amp * (self.height() - 4.0))
                x = start_x + i * (bar_w + gap)
                played = self.duration_ms > 0 and (x + bar_w / 2.0) <= head_x
                p.setBrush(played_color if played else unplayed_color)
                p.drawRoundedRect(QRectF(x, cy - h / 2.0, bar_w, h), 0.75, 0.75)

        if display_duration > 0:
            for tick_ms in getattr(self, "micro_ticks", []):
                tx = self._ms_to_x(int(tick_ms), display_duration)
                p.setRenderHint(QPainter.Antialiasing, False)
                p.setPen(QPen(QColor("#6F7480"), 1.0))
                p.drawLine(QPointF(math.floor(tx) + 0.5, cy - 10.0),
                           QPointF(math.floor(tx) + 0.5, cy - 5.0))
            # Minimalist pins: a crisp 1px hairline stem topped with a small
            # periwinkle-lavender diamond cap. No extra rows, no extra height.
            for idx, m in enumerate(self.markers):
                mx = self._ms_to_x(int(m["time_ms"]), display_duration)
                active = idx == self._capsule_idx
                pin_color = QColor("#C9C4E8" if m.get("source") in ("lyric_line", "lyric_section") else self._PIN_COLOR)
                if active:
                    pin_color = pin_color.lighter(125)
                # Snap the stem to a half-pixel and disable AA so it stays a
                # single crisp hairline instead of a soft two-pixel smear.
                stem_x = math.floor(mx) + 0.5
                p.setRenderHint(QPainter.Antialiasing, False)
                p.setPen(QPen(pin_color, 1.0))
                p.drawLine(QPointF(stem_x, cy - 3.0), QPointF(stem_x, cy + 8.0))
                p.setRenderHint(QPainter.Antialiasing, True)
                cap_cy = cy - 6.0
                cap_r = 3.0
                diamond = QPainterPath(QPointF(stem_x, cap_cy - cap_r))
                diamond.lineTo(QPointF(stem_x + cap_r, cap_cy))
                diamond.lineTo(QPointF(stem_x, cap_cy + cap_r))
                diamond.lineTo(QPointF(stem_x - cap_r, cap_cy))
                diamond.closeSubpath()
                p.setPen(Qt.NoPen)
                p.setBrush(pin_color)
                p.drawPath(diamond)

            if self.duration_ms > 0:
                p.setPen(QPen(QColor("#C6C8CD"), 1.0))
                p.drawLine(QPointF(head_x, cy - 9.0), QPointF(head_x, cy + 9.0))

        # Pointer clicks and scrubbing should not leave an underline below the
        # waveform; keep the line as a keyboard-only focus cue.
        if self.hasFocus() and not self._pointer_focus:
            p.setPen(QPen(QColor("#555861"), 1.0))
            p.drawLine(
                QPointF(pad, self.height() - 1.0),
                QPointF(self.width() - pad, self.height() - 1.0),
            )


class TimecodeLineRow(QWidget):
    """One lyric row inside the timecode list.

    Rows used to paint their highlight through `setStyleSheet`, which re-runs
    Qt's whole stylesheet resolution for the row and its children (~0.7 ms per
    call, measured). With 60 rows a single restyle pass cost ~45 ms, so it now
    paints the rounded highlight itself and a change costs one repaint.
    """

    _BACKGROUNDS = {
        "active": QColor("#34363D"),
        "selected": QColor("#1A1B22"),
    }
    _RADIUS = 7.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"

    def state(self) -> str:
        return self._state

    def set_state(self, state: str) -> bool:
        """Switch the highlight; returns True only when a repaint is needed."""
        if state == self._state:
            return False
        self._state = state
        self.update()
        return True

    def paintEvent(self, event):
        color = self._BACKGROUNDS.get(self._state)
        if color is not None:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(
                QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                self._RADIUS,
                self._RADIUS,
            )
        super().paintEvent(event)


class TimecodeEditorDialog(QDialog):
    _TIMESTAMP_PREFIX_RE = re.compile(r"^\s*\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]\s*")
    _SECTION_HEADER_RE = re.compile(r"^\[[^\]]+\]$")
    HANDLED_KEYS = frozenset(
        (Qt.Key_Space, Qt.Key_Up, Qt.Key_Backspace, Qt.Key_Left, Qt.Key_Right)
    )
    _KEY_PRESS = QEvent.Type.KeyPress.value
    _KEY_RELEASE = QEvent.Type.KeyRelease.value

    def __init__(self, main_window: "NocturneMainWindow"):
        super().__init__(main_window)
        self.main_window = main_window
        self.setWindowTitle("Timecode Editor")
        self.setModal(True)
        self.resize(660, 700)
        self.setMinimumSize(540, 560)
        self._line_indices = []
        # Parallel lists indexed by row (row widget and its time label) keep the
        # per-keystroke and per-tick paths free of lookups.
        self._line_rows = []
        self._row_time_labels = []
        self._line_text = []
        self._timed_entries = []
        self._sync_cursor = 0
        self._active_playback_line = None
        self._playhead_text = None
        self._play_button_text = None

        self.setStyleSheet("""
            QDialog { background: #0E0E13; color: #E4E5E7; }
            QLabel#TimecodeEyebrow {
                color: #C9C4E8; font-size: 10px; font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#TimecodeTitle { color: #F4F4F7; font-size: 20px; font-weight: 700; }
            QLabel#TimecodeHint { color: #8E939E; font-size: 11px; }
            QLabel#TimecodePosition {
                color: #C9C4E8;
                font-family: "Consolas", "Cascadia Mono", monospace;
                font-size: 24px;
                font-weight: 600;
            }
            QLabel#TimecodeStatus { color: #8E939E; font-size: 11px; }
            QListWidget#TimecodeLines {
                background: #16171A; border: 1px solid #232529;
                border-radius: 10px; padding: 6px; outline: none;
            }
            QListWidget#TimecodeLines::item {
                background: transparent; border: none; padding: 2px;
            }
            QListWidget#TimecodeLines::item:selected,
            QListWidget#TimecodeLines::item:focus {
                background: transparent; border: none; outline: none;
            }
            QPushButton {
                background: #16171A; border: 1px solid #232529;
                color: #E4E5E7; border-radius: 8px; padding: 8px 14px;
                font-size: 11px; font-weight: 600;
            }
            QPushButton:hover { background: #1B1C21; border-color: #34363D; }
            QPushButton:focus { border-color: #5B5478; }
            QPushButton#TimecodeStampButton {
                background: #A8A2CE; border: 1px solid #A8A2CE;
                color: #0E0E13; border-radius: 12px; padding: 10px 24px;
                font-size: 14px; font-weight: 800;
            }
            QPushButton#TimecodeStampButton:hover { background: #C9C4E8; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title_stack = QVBoxLayout()
        eyebrow = QLabel("LYRIC WORKSPACE")
        eyebrow.setObjectName("TimecodeEyebrow")
        title = QLabel("Timecode Editor")
        title.setObjectName("TimecodeTitle")
        title_stack.addWidget(eyebrow)
        title_stack.addWidget(title)
        header.addLayout(title_stack)
        header.addStretch(1)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.reject)
        header.addWidget(close_button, 0, Qt.AlignTop)
        layout.addLayout(header)

        position_row = QHBoxLayout()
        position_info = QVBoxLayout()
        position_caption = QLabel("PLAYHEAD")
        position_caption.setObjectName("TimecodeEyebrow")
        self.position_label = QLabel("00:00.00")
        self.position_label.setObjectName("TimecodePosition")
        position_info.addWidget(position_caption)
        position_info.addWidget(self.position_label)
        position_row.addLayout(position_info)
        position_row.addStretch(1)
        self.play_button = QPushButton("Play")
        self.play_button.setMinimumWidth(92)
        self.play_button.clicked.connect(self._toggle_playback)
        position_row.addWidget(self.play_button, 0, Qt.AlignVCenter)
        layout.addLayout(position_row)

        hint = QLabel(
            "SPACE stamp & next · Up/Backspace undo and rewind · "
            "Left/Right nudge 50 ms · click a line to seek."
        )
        hint.setObjectName("TimecodeHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.lines = QListWidget()
        self.lines.setObjectName("TimecodeLines")
        self.lines.setSelectionMode(QAbstractItemView.SingleSelection)
        self.lines.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.lines.setFocusPolicy(Qt.StrongFocus)
        # Rows are uniform and painted by TimecodeLineRow, so the default
        # size-adjusting delegate has nothing to recompute.
        self.lines.setUniformItemSizes(True)
        self.lines.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lines.currentRowChanged.connect(self._selection_changed)
        self.lines.itemClicked.connect(self._seek_to_line)
        layout.addWidget(self.lines, 1)

        self.status_label = QLabel("")
        self.status_label.setObjectName("TimecodeStatus")
        layout.addWidget(self.status_label)

        stamp_row = QHBoxLayout()
        stamp_row.addStretch(1)
        self.stamp_button = QPushButton("SPACE  ·  STAMP & NEXT")
        self.stamp_button.setObjectName("TimecodeStampButton")
        self.stamp_button.setMinimumSize(230, 48)
        self.stamp_button.setFocusPolicy(Qt.NoFocus)
        self.stamp_button.clicked.connect(self._stamp_selected_line)
        stamp_row.addWidget(self.stamp_button)
        stamp_row.addStretch(1)
        layout.addLayout(stamp_row)

        self._space_held = False
        self._delete_shortcut = QShortcut(QKeySequence("Delete"), self)
        self._delete_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._delete_shortcut.activated.connect(self._delete_selected_timestamp)
        self._escape_shortcut = QShortcut(QKeySequence("Escape"), self)
        self._escape_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._escape_shortcut.activated.connect(self.reject)

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(50)
        self._clock_timer.setTimerType(Qt.CoarseTimer)
        self._clock_timer.timeout.connect(self._update_playhead)
        self._populate_lines()
        self._update_playhead()
        # Nothing moves while the transport is paused; ticking only to redraw
        # the same frame just keeps the event loop busy.
        if self.main_window.is_playing:
            self._clock_timer.start()
        self._application = QApplication.instance()
        if self._application is not None:
            self._application.installEventFilter(self)
        self.finished.connect(self._stop_space_stamping)
        QTimer.singleShot(0, self.lines.setFocus)

    def eventFilter(self, watched, event):
        # This filter is installed on the QApplication, so it sees every event
        # in the process (paint, mouse, timers...). Bail out on non-key events
        # before the widget-tree probes; they used to run tens of thousands of
        # times a second and cost ~15 us each.
        try:
            event_type = int(event.type().value)
        except AttributeError:
            event_type = int(event.type())
        if event_type != self._KEY_PRESS and event_type != self._KEY_RELEASE:
            if self._space_held and not self.isActiveWindow():
                self._space_key_released()
            return super().eventFilter(watched, event)
        if self._space_held and not self.isActiveWindow():
            self._space_key_released()
        if (
            self.isVisible()
            and self.isActiveWindow()
            and isinstance(watched, QWidget)
            and (watched is self or self.isAncestorOf(watched))
            and event.key() in self.HANDLED_KEYS
        ):
            if event_type == self._KEY_PRESS:
                if not event.isAutoRepeat():
                    if event.key() == Qt.Key_Space:
                        self._space_key_pressed()
                    elif event.key() in (Qt.Key_Up, Qt.Key_Backspace):
                        self._undo_last_timestamp()
                    elif event.key() == Qt.Key_Left:
                        self._nudge_selected_timestamp(-50)
                    elif event.key() == Qt.Key_Right:
                        self._nudge_selected_timestamp(50)
            elif event.key() == Qt.Key_Space and not event.isAutoRepeat():
                self._space_key_released()
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def _space_key_pressed(self):
        if self._space_held:
            return
        self._space_held = True
        self._stamp_selected_line()

    def _space_key_released(self):
        self._space_held = False

    def _stop_space_stamping(self, *_):
        self._space_key_released()
        self._clock_timer.stop()
        if getattr(self, "_application", None) is not None:
            self._application.removeEventFilter(self)

    def _time_text(self, time_ms: int | None) -> str:
        if time_ms is None:
            return "--:--.--"
        return self.main_window._format_lrc_timestamp(time_ms).strip("[]")

    def _populate_lines(self, preferred_line_index: int | None = None):
        if preferred_line_index is None and self._line_indices:
            current_row = self.lines.currentRow()
            if 0 <= current_row < len(self._line_indices):
                preferred_line_index = self._line_indices[current_row]

        entries = self._collect_lyric_lines()
        if entries != self._line_text:
            self._rebuild_rows(entries)
        else:
            # Same lyric lines (the usual case while syncing): only the
            # timecode column changed, so update those labels in place instead
            # of tearing down and rebuilding every row widget.
            self._refresh_time_labels()
        self._timed_entries = []

        if not self._line_indices:
            self.status_label.setText("Add lyric lines to use the timecode editor.")
            self.stamp_button.setEnabled(False)
            return

        self.stamp_button.setEnabled(True)
        if preferred_line_index is None:
            row = min(self._sync_cursor, len(self._line_indices) - 1)
        else:
            try:
                row = self._line_indices.index(preferred_line_index)
            except ValueError:
                row = min(max(0, self.lines.currentRow()), len(self._line_indices) - 1)
        self.lines.setCurrentRow(row)
        self._selection_changed(row)

    def _collect_lyric_lines(self) -> list[tuple[int, str]]:
        """(block number, lyric text) for each line the editor can stamp."""
        entries = []
        block = self.main_window.lyric_editor.document().firstBlock()
        while block.isValid():
            lyric = self._TIMESTAMP_PREFIX_RE.sub("", block.text()).strip()
            if lyric and not self._SECTION_HEADER_RE.match(lyric):
                entries.append((block.blockNumber(), lyric))
            block = block.next()
        return entries

    def _rebuild_rows(self, entries: list[tuple[int, str]]):
        """Build one row widget per lyric line (the expensive path)."""
        timestamps = self.main_window.line_timestamps
        # clear() and the first addItem() both emit currentRowChanged, which
        # used to restyle the whole outgoing list twice per rebuild.
        self.lines.blockSignals(True)
        try:
            self.lines.clear()
            self._line_indices = []
            self._line_rows = []
            self._row_time_labels = []
            for line_index, lyric in entries:
                time_ms = timestamps.get(line_index)
                item = QListWidgetItem()
                item.setData(Qt.UserRole, line_index)
                item.setSizeHint(QSize(0, 46))
                self.lines.addItem(item)

                row = TimecodeLineRow()
                row.setObjectName("TimecodeLineRow")
                row.setAccessibleName(f"Line {line_index + 1}: {lyric}")
                row.setAttribute(Qt.WA_TransparentForMouseEvents, True)
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(12, 0, 12, 0)
                row_layout.setSpacing(12)
                time_label = QLabel(self._time_text(time_ms))
                time_label.setAccessibleName(f"Timecode for line {line_index + 1}")
                time_label.setFixedWidth(86)
                time_label.setStyleSheet(
                    "background: transparent; border: none; color: #C9C4E8; "
                    "font-family: Consolas; font-size: 11px;"
                )
                lyric_label = QLabel(lyric)
                lyric_label.setAccessibleName(f"Lyric line {line_index + 1}")
                lyric_label.setStyleSheet(
                    "background: transparent; border: none; "
                    "color: #E4E5E7; font-size: 13px;"
                )
                row_layout.addWidget(time_label)
                row_layout.addWidget(lyric_label, 1)
                self.lines.setItemWidget(item, row)
                self._line_indices.append(line_index)
                self._line_rows.append(row)
                self._row_time_labels.append(time_label)
        finally:
            self.lines.blockSignals(False)
        self._line_text = list(entries)

    def _refresh_time_labels(self):
        timestamps = self.main_window.line_timestamps
        for index, line_index in enumerate(self._line_indices):
            text = self._time_text(timestamps.get(line_index))
            label = self._row_time_labels[index]
            if label.text() != text:
                label.setText(text)

    def _refresh_row_states(self):
        selected = self.lines.currentRow()
        active = self._active_playback_line
        for index, row in enumerate(self._line_rows):
            if index >= len(self._line_indices):
                break
            if self._line_indices[index] == active:
                state = "active"
            elif index == selected:
                state = "selected"
            else:
                state = "idle"
            row.set_state(state)

    def _timed_line_entries(self) -> list[tuple[int, int]]:
        if not self._timed_entries:
            entries = []
            timestamps = self.main_window.line_timestamps
            for line_index in self._line_indices:
                time_ms = timestamps.get(line_index)
                if time_ms is not None:
                    entries.append((int(time_ms), line_index))
            entries.sort()
            self._timed_entries = entries
        return self._timed_entries

    def _active_line_at(self, position_ms: int):
        entries = self._timed_line_entries()
        if not entries:
            return None
        index = bisect.bisect_right(entries, (int(position_ms), float("inf"))) - 1
        return entries[index][1] if index >= 0 else None

    def _scroll_to_line_index(self, line_index: int):
        try:
            row = self._line_indices.index(line_index)
        except ValueError:
            return
        item = self.lines.item(row)
        if item is not None:
            self.lines.scrollToItem(item, QAbstractItemView.PositionAtCenter)

    def _seek_to_line(self, item: QListWidgetItem):
        row = self.lines.row(item)
        if row >= 0:
            self._sync_cursor = row
        line_index = int(item.data(Qt.UserRole))
        time_ms = self.main_window.line_timestamps.get(line_index)
        if time_ms is None:
            self.status_label.setText("This line has no timecode yet. Press SPACE to stamp it.")
            return
        if not self.main_window.beat_path:
            NocturneMessageBox.information(
                self, "No Audio", "Load a beat before seeking to a timecode."
            )
            return
        self.main_window.jump_to_beat_timestamp_ms(int(time_ms), auto_play=False)
        self._set_playhead_text(self._time_text(int(time_ms)))
        self._active_playback_line = self._active_line_at(int(time_ms))
        self._refresh_row_states()
        self._scroll_to_line_index(line_index)
        self.status_label.setText(
            f"Playhead moved to {self._time_text(int(time_ms))}. Press SPACE to retime."
        )

    def _delete_selected_timestamp(self):
        row = self.lines.currentRow()
        if not 0 <= row < len(self._line_indices):
            return
        line_index = self._line_indices[row]
        if not self.main_window.remove_timestamp_on_line(line_index):
            self.status_label.setText("This line has no timecode to delete.")
            return
        self._sync_cursor = row
        self._populate_lines(line_index)
        self._update_playhead()
        self.status_label.setText(f"Timecode removed from line {row + 1}.")

    def _selection_changed(self, row: int):
        self._refresh_row_states()
        if 0 <= row < len(self._line_indices):
            line_number = row + 1
            self.status_label.setText(
                f"Line {line_number} of {len(self._line_indices)}  ·  "
                "SPACE stamps and advances once"
            )

    def _set_playhead_text(self, text: str):
        if text != self._playhead_text:
            self._playhead_text = text
            self.position_label.setText(text)

    def _sync_clock_rate(self):
        """Only tick the clock while the transport actually moves."""
        playing = bool(self.main_window.is_playing)
        interval = 50 if playing else 250
        if self._clock_timer.interval() != interval:
            self._clock_timer.setInterval(interval)
        if playing and not self._clock_timer.isActive():
            self._clock_timer.start()
        elif not playing and self._clock_timer.isActive():
            self._clock_timer.stop()

    def _update_playhead(self):
        self._sync_clock_rate()
        position = self.main_window._get_live_playback_ms()
        self._set_playhead_text(self._time_text(position))
        button_text = "Pause" if self.main_window.is_playing else "Play"
        # QAbstractButton.setText() has no "same text" guard: it invalidates the
        # button's size hint and posts a repaint on every call.
        if button_text != self._play_button_text:
            self._play_button_text = button_text
            self.play_button.setText(button_text)
        active_line = self._active_line_at(int(position))
        if active_line != self._active_playback_line:
            self._active_playback_line = active_line
            self._refresh_row_states()
            if active_line is not None:
                self._scroll_to_line_index(active_line)

    def _toggle_playback(self):
        if not self.main_window.beat_path:
            NocturneMessageBox.information(self, "No Audio", "Load a beat before syncing lyrics.")
            return
        self.main_window.toggle_beat_playback()
        self._update_playhead()

    def _stamp_selected_line(self):
        if not 0 <= self._sync_cursor < len(self._line_indices):
            self.status_label.setText("All lyric lines have been synced.")
            return
        if not self.main_window.beat_path:
            NocturneMessageBox.information(self, "No Audio", "Load a beat before syncing lyrics.")
            return

        row = self._sync_cursor
        line_index = self._line_indices[row]
        stamp_ms = self.main_window._get_live_playback_ms()
        if not self.main_window.stamp_timestamp_on_line(line_index, stamp_ms):
            return

        self._sync_cursor += 1
        # The new timestamp must take part in the active-line lookup.
        self._timed_entries = []
        self._active_playback_line = self._active_line_at(int(stamp_ms))
        next_row = min(self._sync_cursor, len(self._line_indices) - 1)
        next_line = self._line_indices[next_row]
        self._populate_lines(next_line)
        if self._sync_cursor < len(self._line_indices):
            self._scroll_to_line_index(next_line)
        else:
            self.status_label.setText("All lyric lines have been synced.")
        self._update_playhead()

    def _undo_last_timestamp(self):
        if self._sync_cursor <= 0:
            self.status_label.setText("There is no sequential timestamp to undo.")
            return

        row = self._sync_cursor - 1
        line_index = self._line_indices[row]
        if not self.main_window.remove_timestamp_on_line(line_index):
            self.status_label.setText("The previous line has no timecode to undo.")
            return

        self._sync_cursor = row
        self._populate_lines(line_index)
        self._scroll_to_line_index(line_index)
        if self.main_window.beat_path:
            rewind_ms = max(
                0,
                int(self.main_window._get_live_playback_ms()) - 2500,
            )
            self.main_window.jump_to_beat_timestamp_ms(rewind_ms, auto_play=False)
            self._active_playback_line = self._active_line_at(rewind_ms)
        self._update_playhead()
        self.status_label.setText(
            f"Undid line {row + 1}. Playhead rewound by 2.5 seconds."
        )

    def _nudge_selected_timestamp(self, delta_ms: int):
        row = self.lines.currentRow()
        if not 0 <= row < len(self._line_indices):
            return
        line_index = self._line_indices[row]
        current_ms = self.main_window.line_timestamps.get(line_index)
        if current_ms is None:
            self.status_label.setText("Select a line with a timecode to nudge it.")
            return

        updated_ms = max(0, int(current_ms) + delta_ms)
        if not self.main_window.stamp_timestamp_on_line(line_index, updated_ms):
            self.status_label.setText("Could not update this line's timecode.")
            return
        self._populate_lines(line_index)
        self._update_playhead()
        direction = "+" if delta_ms > 0 else ""
        self.status_label.setText(
            f"Line {row + 1} nudged by {direction}{delta_ms} ms."
        )


class FullScreenLyricPreviewDialog(QDialog):
    """Fullscreen lyric preview with optional playback-synchronized highlighting."""

    def __init__(self, main_win: "NocturneMainWindow"):
        super().__init__(main_win)
        self.main_win = main_win
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        self._sync_entries = self._collect_timed_lines()
        self._sync_times = [entry[0] for entry in self._sync_entries]
        self._sync_line_indices = [entry[1] for entry in self._sync_entries]
        self._sync_available = bool(self._sync_entries)
        self._sync_enabled = self._sync_available
        self._active_line_index = (
            self._active_line_at(self.main_win._get_live_playback_ms())
            if self._sync_available else None
        )
        self._line_cursors = {}
        self._rhyme_analysis_cache = None
        self._manual_scroll_paused = False
        self._auto_scroll_active = False
        self._scroll_accum = 0.0

        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(16)  # ~60 FPS smooth scroll
        self._scroll_timer.timeout.connect(self._step_auto_scroll)

        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(50)
        self._sync_timer.timeout.connect(self._update_live_sync)

        self._resume_sync_timer = QTimer(self)
        self._resume_sync_timer.setSingleShot(True)
        self._resume_sync_timer.setInterval(2500)
        self._resume_sync_timer.timeout.connect(self._resume_sync)

        self._build_ui()
        self._populate_lyrics()

        QShortcut(QKeySequence("Escape"), self).activated.connect(self.close)
        self._space_shortcut = QShortcut(QKeySequence("Space"), self)
        self._space_shortcut.activated.connect(self._on_space_shortcut)
        if self._sync_enabled:
            self._sync_timer.start()
            self._update_live_sync(force=True)

    def _collect_timed_lines(self):
        line_count = len(self.main_win.lyric_editor.toPlainText().split("\n"))
        entries = []
        for raw_index, raw_time in (self.main_win.line_timestamps or {}).items():
            try:
                line_index = int(raw_index)
                time_ms = max(0, int(raw_time))
            except (TypeError, ValueError):
                continue
            if 0 <= line_index < line_count:
                entries.append((time_ms, line_index))
        return sorted(entries)

    def _active_line_at(self, position_ms: int):
        index = bisect.bisect_right(self._sync_times, max(0, int(position_ms))) - 1
        return self._sync_line_indices[index] if index >= 0 else None

    def _build_ui(self):
        t = get_obsidian_palette()
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {t["bg_base"]};
            }}
            QPushButton {{
                background-color: {t["bg_surface"]};
                border: 1px solid {t["border"]};
                color: #E4E5E7;
                border-radius: 16px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {t["bg_elevated"]};
                border-color: {t["accent"]};
                color: #FFFFFF;
            }}
            QPushButton:checked {{
                background-color: {t["accent_soft"]};
                border-color: {t["accent"]};
                color: #FFFFFF;
            }}
            QPushButton#FullscreenSyncMode {{
                min-width: 82px;
                padding-left: 12px;
                padding-right: 12px;
            }}
            QPushButton#FullscreenSyncMode:disabled {{
                color: {t["disabled_text"]};
                border-color: {t["border"]};
            }}
            QPushButton#FullscreenAutoScroll:disabled {{
                color: {t["disabled_text"]};
                background-color: {t["bg_surface"]};
                border-color: {t["border"]};
            }}
            QLabel#FullscreenSpeedCaption,
            QLabel#FullscreenSpeedValue {{
                font-size: 11px;
                font-weight: 700;
                border: none;
                background: transparent;
            }}
            QLabel#FullscreenSpeedCaption {{
                color: #8E939E;
            }}
            QLabel#FullscreenSpeedValue {{
                color: #C9C4E8;
                font-family: "Consolas", "Cascadia Mono", monospace;
            }}
            QLabel#FullscreenSpeedCaption:disabled,
            QLabel#FullscreenSpeedValue:disabled {{
                color: {t["disabled_text"]};
            }}
            QSlider::groove:horizontal {{
                height: 4px;
                background: {t["border"]};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                background: {t["accent_hover"]};
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }}
            QSlider::sub-page:horizontal {{
                background: {t["accent"]};
                border-radius: 2px;
            }}
            QSlider::groove:horizontal:disabled {{
                background: {t["border"]};
            }}
            QSlider::sub-page:horizontal:disabled {{
                background: {t["accent_border"]};
            }}
            QSlider::handle:horizontal:disabled {{
                background: {t["disabled_text"]};
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(36, 24, 36, 0)
        root.setSpacing(12)

        # --- MINIMAL TOP BAR ---
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)

        title_txt = self.main_win.track_title_input.text().strip() or "Untitled Track"

        title_col = QVBoxLayout()
        title_col.setSpacing(2)

        self.lbl_track_title = ElidedLabel(title_txt)
        self.lbl_track_title.setMaximumWidth(480)
        self.lbl_track_title.setTextFormat(Qt.PlainText)
        self.lbl_track_title.setStyleSheet("color: #FFFFFF; font-size: 18px; font-weight: 800;")
        title_col.addWidget(self.lbl_track_title)

        self.lbl_sub_meta = ElidedLabel(self.main_win.profile_name)
        self.lbl_sub_meta.setMaximumWidth(480)
        self.lbl_sub_meta.setTextFormat(Qt.PlainText)
        self.lbl_sub_meta.setStyleSheet(f"color: {t['accent_hover']}; font-size: 12px; font-weight: 600;")
        title_col.addWidget(self.lbl_sub_meta)

        top_bar.addLayout(title_col)
        top_bar.addStretch()

        if self.main_win.beat_path:
            self.btn_beat_toggle = QPushButton("⏹ Stop Beat" if self.main_win.is_playing else "▶ Play Beat")
            self.btn_beat_toggle.clicked.connect(self._toggle_beat_from_preview)
            top_bar.addWidget(self.btn_beat_toggle)

        self.btn_sync_mode = QPushButton(
            "SYNC ON" if self._sync_enabled else "SYNC OFF"
        )
        self.btn_sync_mode.setObjectName("FullscreenSyncMode")
        self.btn_sync_mode.setCheckable(True)
        self.btn_sync_mode.setChecked(self._sync_enabled)
        self.btn_sync_mode.setEnabled(self._sync_available)
        self.btn_sync_mode.setToolTip(
            "Toggle playback-synchronized lyrics"
            if self._sync_available
            else "Add or import lyric timestamps to enable live sync"
        )
        self.btn_sync_mode.toggled.connect(self._set_sync_mode)
        top_bar.addWidget(self.btn_sync_mode)

        btn_exit = QPushButton("✕  Exit (Esc)")
        btn_exit.clicked.connect(self.close)
        top_bar.addWidget(btn_exit)

        root.addLayout(top_bar)

        # --- CENTERED SPOTIFY-STYLE LYRIC STAGE ---
        from PySide6.QtWidgets import QTextBrowser
        from PySide6.QtGui import QPalette

        stage_row = QHBoxLayout()
        stage_row.addStretch(1)

        self.viewer = QTextBrowser()
        self.viewer.setReadOnly(True)
        self.viewer.setFrameShape(QFrame.NoFrame)
        self.viewer.setOpenLinks(False)
        self.viewer.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # Full-screen stage: the scrollbar would cut a lit strip through the
        # lyric field, so it stays hidden here. Wheel, drag-select, sync jump
        # and auto-scroll all still move the (invisible) scroll range.
        self.viewer.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.viewer.setMaximumWidth(920)
        self.viewer.anchorClicked.connect(self._on_line_anchor_clicked)
        self._viewer_viewport = self.viewer.viewport()
        self.viewer.installEventFilter(self)
        self._viewer_viewport.installEventFilter(self)
        self.viewer.setStyleSheet(f"""
            QTextBrowser {{
                background-color: transparent;
                border: none;
                color: #FFFFFF;
                selection-background-color: {t["accent"]};
                selection-color: #FFFFFF;
            }}
            QTextBrowser a {{ color: inherit; text-decoration: none; }}
        """)
        pal = self.viewer.palette()
        pal.setColor(QPalette.Text, QColor("#FFFFFF"))
        pal.setColor(QPalette.WindowText, QColor("#FFFFFF"))
        pal.setColor(QPalette.Highlight, QColor(t["accent"]))
        pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
        self.viewer.setPalette(pal)
        self._scroll_animation = QPropertyAnimation(
            self.viewer.verticalScrollBar(), b"value", self
        )
        self._scroll_animation.setDuration(320)
        self._scroll_animation.setEasingCurve(QEasingCurve.OutCubic)
        stage_row.addWidget(self.viewer, 6)
        stage_row.addStretch(1)

        root.addLayout(stage_row, 1)

        self.btn_resume_sync = QPushButton("Resume Sync", self.viewer)
        self.btn_resume_sync.setCursor(Qt.PointingHandCursor)
        self.btn_resume_sync.setStyleSheet("""
            QPushButton {
                background: #1B1C21;
                border: 1px solid #4A4468;
                color: #E4E5E7;
                border-radius: 15px;
                padding: 6px 14px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #232529;
                border-color: #5B5478;
                color: #FFFFFF;
            }
        """)
        self.btn_resume_sync.clicked.connect(self._resume_sync)
        self.btn_resume_sync.hide()

        # --- FLOATING AUTO-SCROLL DOCK ---
        self._floating_dock = QFrame(self)
        self._floating_dock.setStyleSheet("""
            QFrame {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 23px;
            }
        """)
        dock_lay = QHBoxLayout(self._floating_dock)
        dock_lay.setContentsMargins(16, 9, 18, 9)
        dock_lay.setSpacing(12)

        self.btn_auto_scroll = QPushButton("▶  Auto Scroll")
        self.btn_auto_scroll.setObjectName("FullscreenAutoScroll")
        self.btn_auto_scroll.setMinimumWidth(140)
        self.btn_auto_scroll.setCheckable(True)
        self.btn_auto_scroll.setCursor(Qt.PointingHandCursor)
        self.btn_auto_scroll.clicked.connect(self._toggle_auto_scroll)
        dock_lay.addWidget(self.btn_auto_scroll)

        lbl_spd = QLabel("Speed")
        lbl_spd.setObjectName("FullscreenSpeedCaption")
        self.lbl_speed_caption = lbl_spd
        dock_lay.addWidget(lbl_spd)

        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(10, 120)
        self.speed_slider.setValue(38)
        self.speed_slider.setFixedWidth(120)
        self.speed_slider.valueChanged.connect(
            lambda v: self.lbl_speed_val.setText(f"{v / 38.0:.1f}x")
        )
        dock_lay.addWidget(self.speed_slider)

        self.lbl_speed_val = QLabel("1.0x")
        self.lbl_speed_val.setObjectName("FullscreenSpeedValue")
        self.lbl_speed_val.setFixedWidth(34)
        dock_lay.addWidget(self.lbl_speed_val)

        btn_top = QPushButton("↑ Top")
        btn_top.setCursor(Qt.PointingHandCursor)
        btn_top.clicked.connect(self._scroll_to_top)
        dock_lay.addWidget(btn_top)
        self.btn_scroll_top = btn_top

        self._floating_dock.adjustSize()
        self._reposition_floating_overlays()
        self._update_sync_controls()

    def _detect_custom_bottom_dock_height(self) -> int:
        """Detect extra height occupied by floating 3rd-party bottom docks (e.g., MyDockFinder, Nexus, RocketDock)."""
        if sys.platform != "win32":
            return 0
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_TOPMOST = 0x00000008

            scr = self.screen() or self.main_win.screen()
            if scr is None:
                return 0
            avail = scr.availableGeometry()
            dpr = scr.devicePixelRatio() or 1.0
            avail_bottom_px = int((avail.y() + avail.height()) * dpr)
            avail_width_px = int(avail.width() * dpr)
            own_hwnd = int(self.winId())

            max_overlap_px = 0
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def _enum_cb(hwnd, lparam):
                nonlocal max_overlap_px
                if hwnd == own_hwnd or not user32.IsWindowVisible(hwnd):
                    return True
                ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                if not (ex_style & WS_EX_TOPMOST):
                    return True
                rect = wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    win_w = rect.right - rect.left
                    win_h = rect.bottom - rect.top
                    # Bottom-anchored bar/dock: wide enough, reasonable dock height, touching bottom edge
                    if (
                        win_w >= avail_width_px * 0.25
                        and 28 <= win_h <= 180
                        and abs(rect.bottom - avail_bottom_px) <= 24
                    ):
                        overlap = avail_bottom_px - rect.top
                        if overlap > max_overlap_px:
                            max_overlap_px = overlap
                return True

            user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
            return int(max_overlap_px / dpr)
        except Exception:
            return 0

    def _reposition_floating_overlays(self):
        w, h = self.width(), self.height()
        base_margin = 12
        custom_dock_h = self._detect_custom_bottom_dock_height()
        bottom_offset = base_margin + custom_dock_h

        if hasattr(self, "_floating_dock"):
            self._floating_dock.adjustSize()
            dw = self._floating_dock.width()
            dh = self._floating_dock.height()
            self._floating_dock.move((w - dw) // 2, max(0, h - dh - bottom_offset))
            self._floating_dock.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        scr = self.screen() or self.main_win.screen()
        if scr is not None:
            # Respect taskbar area so bottom controls are never clipped
            self.setGeometry(scr.availableGeometry())
        self._reposition_floating_overlays()
        if hasattr(self, "viewer"):
            self._populate_lyrics()
            self._position_resume_sync_button()
            if self._sync_enabled and self._active_line_index is not None:
                self._center_active_line(self._active_line_index)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_floating_overlays()
        if hasattr(self, "viewer") and self.isVisible():
            self._populate_lyrics()
            self._position_resume_sync_button()
            if (
                self._sync_enabled
                and not self._manual_scroll_paused
                and self._active_line_index is not None
            ):
                self._center_active_line(self._active_line_index)

    def _populate_lyrics(self):
        import html as html_mod

        lyrics = self.main_win.lyric_editor.toPlainText()
        cfg = self.main_win.studio_settings
        t = get_obsidian_palette()
        ui_font = html_mod.escape(cfg.get("font_family", "SF Pro"))
        base_size = max(20, int(cfg.get("font_size", 15) or 15) + 8)
        rhyme_win = cfg.get("rhyme_window", 4)
        granularity = cfg.get("rhyme_granularity", "syllable")
        hl_rhymes = cfg.get("highlight_rhymes", True)
        hl_near = cfg.get("highlight_near_rhymes", True)
        syllable_mode = granularity == "syllable"
        sync_mode = self._sync_enabled
        spacer_height = max(1, int(self.viewer.viewport().height() * 0.4))
        if spacer_height <= 1:
            spacer_height = 240

        analysis_key = (lyrics, rhyme_win, granularity)
        if (
            self._rhyme_analysis_cache is None
            or self._rhyme_analysis_cache[0] != analysis_key
        ):
            self._rhyme_analysis_cache = (
                analysis_key,
                analyze_lyrics(lyrics, rhyme_window=rhyme_win, granularity=granularity),
            )
        analysis = self._rhyme_analysis_cache[1]
        tokens = analysis.get("tokens", [])

        lines = lyrics.split("\n")
        line_offsets = []
        cursor_pos = 0
        for ln in lines:
            line_offsets.append((cursor_pos, cursor_pos + len(ln)))
            cursor_pos += len(ln) + 1

        tokens_by_line = [[] for _ in lines]
        line_idx = 0
        for tok in tokens:
            while line_idx < len(line_offsets) and tok["start"] >= line_offsets[line_idx][1] + 1:
                line_idx += 1
            if line_idx < len(line_offsets):
                tokens_by_line[line_idx].append(tok)

        blocks = [
            f'<div style="height:{spacer_height}px; line-height:{spacer_height}px; margin:0;">&nbsp;</div>'
        ]
        rendered_line_texts = {}

        def sync_line_style(line_index):
            if line_index == self._active_line_index:
                return "#FFFFFF", base_size + 3, 800
            if self._active_line_index is not None and line_index < self._active_line_index:
                return "#6E727A", base_size, 600
            return "#8E939E", base_size, 600

        for idx, raw_line in enumerate(lines):
            stripped = raw_line.strip()
            is_header = (
                stripped.startswith("[")
                and stripped.endswith("]")
                and not re.match(r"^\[\d{1,2}:\d{2}\]$", stripped)
            )
            time_ms = self.main_win.line_timestamps.get(idx) if sync_mode else None

            line_text = raw_line
            if sync_mode and not stripped:
                if time_ms is None:
                    blocks.append('<div style="height:22px; line-height:22px;">&nbsp;</div>')
                    continue
                line_text = "♪"
            elif not stripped:
                blocks.append('<div style="height:22px;">&nbsp;</div>')
                continue

            if is_header:
                if sync_mode:
                    line_color, _, font_weight = sync_line_style(idx)
                    line_html = html_mod.escape(stripped)
                    if time_ms is not None:
                        line_html = (
                            f'<a href="nocturne://seek/{idx}" '
                            f'style="color:{line_color}; text-decoration:none;">{line_html}</a>'
                        )
                    blocks.append(
                        f'<a name="line-{idx}"></a>'
                        f'<div style="color:{line_color}; font-size:{max(14, base_size - 7)}pt; '
                        f'font-weight:{font_weight}; letter-spacing:0px; line-height:1.55; '
                        f'margin-top:20px; margin-bottom:8px;">{line_html}</div>'
                    )
                    rendered_line_texts[idx] = stripped
                else:
                    blocks.append(
                        f'<div style="color:{t["accent_hover"]}; font-size:{max(14, base_size - 7)}pt; font-weight:800; '
                        f'letter-spacing:0px; margin-top:20px; margin-bottom:8px;">'
                        f'{html_mod.escape(stripped)}'
                        f'</div>'
                    )
                continue

            if sync_mode:
                line_color, font_size, font_weight = sync_line_style(idx)
            else:
                line_color, font_size, font_weight = "#F4F4F7", base_size, 700

            line_start, _ = line_offsets[idx]
            spans = []

            for ts_m in re.finditer(r"\[\d{1,2}:\d{2}\]", line_text):
                spans.append((
                    ts_m.start(),
                    ts_m.end(),
                    (
                        f'background-color:#232529; color:{line_color}; font-size:75%; '
                        'font-weight:700; border-radius:6px; padding:1px 6px;'
                        if sync_mode else
                        'background-color:#232529; color:#C9C4E8; font-size:75%; font-weight:700; border-radius:6px; padding:1px 6px;'
                    ),
                ))

            for tok in tokens_by_line[idx]:
                rel_s = max(0, tok["start"] - line_start)
                rel_e = min(len(raw_line), tok["end"] - line_start)
                if rel_e <= rel_s:
                    continue

                if hl_rhymes and tok.get("rhyme_group") is not None:
                    if syllable_mode:
                        s_rel = max(rel_s, min(tok.get("rhyme_start", tok["start"]) - line_start, rel_e))
                        e_rel = min(rel_e, max(tok.get("rhyme_end", tok["end"]) - line_start, s_rel))
                    else:
                        s_rel, e_rel = rel_s, rel_e

                    bg_hex, fg_hex = RHYME_PALETTE[tok["color_idx"] % len(RHYME_PALETTE)]
                    rhyme_style = (
                        f'background-color:{bg_hex}; color:{line_color}; border-radius:6px;'
                        if sync_mode else
                        f'background-color:{bg_hex}; color:{fg_hex}; font-weight:800; border-radius:6px;'
                    )
                    spans.append((
                        s_rel,
                        e_rel,
                        rhyme_style,
                    ))
                elif hl_near and tok.get("near_rhyme") and tok.get("rhyme_group") is None:
                    spans.append((
                        rel_s,
                        rel_e,
                        (
                            f'border-bottom:2px dotted #A8A2CE; color:{line_color};'
                            if sync_mode else
                            'border-bottom:2px dotted #A8A2CE; color:#C9C4E8;'
                        ),
                    ))

            spans.sort(key=lambda x: (x[0], -(x[1] - x[0])))

            parts = []
            pos = 0
            for s_i, e_i, css in spans:
                if s_i < pos:
                    continue
                if s_i > pos:
                    parts.append(html_mod.escape(line_text[pos:s_i]))
                parts.append(f'<span style="{css}">{html_mod.escape(line_text[s_i:e_i])}</span>')
                pos = e_i
            if pos < len(line_text):
                parts.append(html_mod.escape(line_text[pos:]))

            line_html = "".join(parts).replace("  ", " &nbsp;")
            if sync_mode and time_ms is not None:
                line_html = (
                    f'<a href="nocturne://seek/{idx}" '
                    f'style="color:{line_color}; text-decoration:none;">{line_html}</a>'
                )
            line_anchor = f'<a name="line-{idx}"></a>' if sync_mode else ""
            blocks.append(
                f'{line_anchor}'
                f'<div style="color:{line_color}; font-size:{font_size}pt; font-weight:{font_weight}; '
                f'line-height:{1.55 if sync_mode else 1.65}; margin-bottom:10px;">'
                f'{line_html}'
                f'</div>'
            )
            if sync_mode:
                rendered_line_texts[idx] = line_text.strip()

        blocks.append(
            f'<div style="height:{spacer_height}px; line-height:{spacer_height}px; margin:0;">&nbsp;</div>'
        )

        html_doc = f"""
        <html>
        <body style="background-color:{t['bg_base']}; color:#F4F4F7; font-family:'{ui_font}', 'Segoe UI', sans-serif; margin:0; padding:0;">
            {"".join(blocks)}
        </body>
        </html>
        """
        scroll_bar = self.viewer.verticalScrollBar()
        previous_scroll = scroll_bar.value()
        self.viewer.setHtml(html_doc)
        scroll_bar.setValue(min(previous_scroll, scroll_bar.maximum()))
        self._rendered_line_texts = rendered_line_texts
        self._build_line_cursors(lines)

    def _build_line_cursors(self, lines):
        self._line_cursors = {}
        if not self._sync_enabled:
            return

        document = self.viewer.document()
        search_cursor = QTextCursor(document)
        for line_index in range(len(lines)):
            text = self._rendered_line_texts.get(line_index, "").strip()
            if not text:
                continue
            found = document.find(text, search_cursor)
            if found.isNull():
                continue
            self._line_cursors[line_index] = QTextCursor(found)
            search_cursor = QTextCursor(found)
            search_cursor.movePosition(QTextCursor.EndOfBlock)
            if search_cursor.position() < document.characterCount() - 1:
                search_cursor.movePosition(QTextCursor.NextCharacter)

    def _center_active_line(self, line_index: int):
        if (
            not self._sync_enabled
            or self._manual_scroll_paused
            or line_index not in self._line_cursors
        ):
            return

        def animate_center():
            if not self.isVisible() or line_index not in self._line_cursors:
                return
            cursor = self._line_cursors[line_index]
            rect = self.viewer.cursorRect(cursor)
            scroll_bar = self.viewer.verticalScrollBar()
            target = scroll_bar.value() + rect.center().y() - self.viewer.viewport().height() // 2
            target = max(scroll_bar.minimum(), min(scroll_bar.maximum(), target))
            self._scroll_animation.stop()
            self._scroll_animation.setStartValue(scroll_bar.value())
            self._scroll_animation.setEndValue(target)
            self._scroll_animation.start()

        QTimer.singleShot(0, animate_center)

    def _update_live_sync(self, force=False):
        if not self._sync_enabled:
            return
        active_line = self._active_line_at(self.main_win._get_live_playback_ms())
        if not force and active_line == self._active_line_index:
            return
        self._active_line_index = active_line
        self._populate_lyrics()
        if active_line is not None and not self._manual_scroll_paused:
            self._center_active_line(active_line)

    def _set_sync_mode(self, enabled: bool):
        if not self._sync_available:
            return
        self._sync_enabled = bool(enabled)
        self._resume_sync_timer.stop()
        self._manual_scroll_paused = False
        self.btn_resume_sync.hide()

        if self._sync_enabled:
            if self._auto_scroll_active:
                self._auto_scroll_active = False
                self._scroll_timer.stop()
                self.btn_auto_scroll.setChecked(False)
                self.btn_auto_scroll.setText("▶  Auto Scroll")
            self._active_line_index = self._active_line_at(
                self.main_win._get_live_playback_ms()
            )
            self._sync_timer.start()
        else:
            self._sync_timer.stop()

        self._update_sync_controls()
        self._populate_lyrics()
        if self._sync_enabled and self._active_line_index is not None:
            self._center_active_line(self._active_line_index)

    def _update_sync_controls(self):
        if not hasattr(self, "btn_sync_mode"):
            return
        self.btn_sync_mode.setText("SYNC ON" if self._sync_enabled else "SYNC OFF")
        self.btn_sync_mode.setChecked(self._sync_enabled)
        auto_scroll_enabled = not self._sync_enabled
        self.btn_auto_scroll.setEnabled(auto_scroll_enabled)
        self.speed_slider.setEnabled(auto_scroll_enabled)
        if hasattr(self, "lbl_speed_caption"):
            self.lbl_speed_caption.setEnabled(auto_scroll_enabled)
        if hasattr(self, "lbl_speed_val"):
            self.lbl_speed_val.setEnabled(auto_scroll_enabled)
        self.btn_auto_scroll.setToolTip(
            "Auto scroll is unavailable while SYNC is ON"
            if not auto_scroll_enabled
            else "Scroll the lyrics automatically"
        )

    def _on_line_anchor_clicked(self, url: QUrl):
        try:
            line_index = int(url.path().strip("/").split("/")[-1])
        except (TypeError, ValueError):
            return
        time_ms = self.main_win.line_timestamps.get(line_index)
        if time_ms is None:
            return
        if self.main_win.beat_path:
            self.main_win.jump_to_beat_timestamp_ms(
                int(time_ms),
                auto_play=False,
            )
        self._active_line_index = line_index
        if self._sync_enabled:
            self._populate_lyrics()
            if not self._manual_scroll_paused:
                self._center_active_line(line_index)

    def _position_resume_sync_button(self):
        if not hasattr(self, "btn_resume_sync"):
            return
        self.btn_resume_sync.adjustSize()
        self.btn_resume_sync.move(
            max(12, self.viewer.width() - self.btn_resume_sync.width() - 20),
            16,
        )
        self.btn_resume_sync.raise_()

    def eventFilter(self, watched, event):
        if (
            event.type() == QEvent.Wheel
            and self._sync_enabled
            and (watched is self.viewer or watched is self._viewer_viewport)
        ):
            self._manual_scroll_paused = True
            self._resume_sync_timer.start()
            self._scroll_animation.stop()
            self.btn_resume_sync.show()
            self._position_resume_sync_button()
        return super().eventFilter(watched, event)

    def _resume_sync(self):
        if not self._sync_enabled:
            return
        self._resume_sync_timer.stop()
        self._manual_scroll_paused = False
        self.btn_resume_sync.hide()
        self._update_live_sync(force=True)

    def _on_space_shortcut(self):
        if self._sync_enabled:
            return
        self._toggle_auto_scroll()

    def _toggle_auto_scroll(self):
        if self._sync_enabled:
            return
        self._auto_scroll_active = not self._auto_scroll_active
        self.btn_auto_scroll.setChecked(self._auto_scroll_active)
        if self._auto_scroll_active:
            self.btn_auto_scroll.setText("⏸  Pause Scroll")
            self._scroll_timer.start()
        else:
            self.btn_auto_scroll.setText("▶  Auto Scroll")
            self._scroll_timer.stop()

    def _extend_blank_tail(self):
        """Append a plain blank block so auto-scroll can keep moving past the last lyric."""
        height = max(720, self.viewer.viewport().height() * 4)
        cursor = QTextCursor(self.viewer.document())
        cursor.movePosition(QTextCursor.End)
        cursor.insertBlock()
        cursor.insertText("\u00a0")
        block_fmt = QTextBlockFormat()
        block_fmt.setLineHeight(height, 2)  # 2 = fixed pixel height
        block_fmt.setTopMargin(0)
        block_fmt.setBottomMargin(0)
        cursor.setBlockFormat(block_fmt)

    def _step_auto_scroll(self):
        sb = self.viewer.verticalScrollBar()

        # Px per 16ms tick scaled smoothly by speed slider
        px_per_tick = self.speed_slider.value() / 42.0
        self._scroll_accum += px_per_tick
        step = int(self._scroll_accum)
        if step < 1:
            return
        self._scroll_accum -= step

        if sb.value() >= sb.maximum():
            # Endless tail: once the lyrics are done, keep scrolling through a
            # plain page instead of jumping back to the top.
            self._extend_blank_tail()
        sb.setValue(min(sb.value() + step, sb.maximum()))

    def _scroll_to_top(self):
        self._scroll_accum = 0.0
        self.viewer.verticalScrollBar().setValue(0)

    def _toggle_beat_from_preview(self):
        self.main_win.toggle_beat_playback()
        if hasattr(self, "btn_beat_toggle"):
            self.btn_beat_toggle.setText("⏹ Stop Beat" if self.main_win.is_playing else "▶ Play Beat")

    def closeEvent(self, event):
        self._scroll_timer.stop()
        self._sync_timer.stop()
        self._resume_sync_timer.stop()
        self._scroll_animation.stop()
        super().closeEvent(event)


APP_VERSION = "1.2.1"
GITHUB_REPO = "muhdrasydan99/nocturne"
GITHUB_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"


def _parse_version_tuple(ver_str: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(ver_str or ""))
    return tuple(int(n) for n in nums) if nums else (0,)


class GitHubUpdateCheckWorker(QThread):
    check_done = Signal(dict)

    def run(self):
        try:
            req = urllib.request.Request(
                GITHUB_LATEST_API,
                headers={"User-Agent": "Nocturne-DAW-Updater", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            tag = str(data.get("tag_name") or "").strip()
            clean_tag = tag.lstrip("vV")
            notes = str(data.get("body") or "No release notes provided.").strip()
            html_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases").strip()

            asset_url = ""
            asset_name = ""
            for asset in data.get("assets") or []:
                name = str(asset.get("name") or "")
                if name.lower().endswith((".exe", ".zip")):
                    asset_url = str(asset.get("browser_download_url") or "")
                    asset_name = name
                    if name.lower().endswith(".exe"):
                        break

            has_update = _parse_version_tuple(clean_tag) > _parse_version_tuple(APP_VERSION)
            self.check_done.emit({
                "ok": True,
                "has_update": has_update,
                "latest_tag": tag or f"v{clean_tag}",
                "clean_ver": clean_tag,
                "notes": notes,
                "html_url": html_url,
                "asset_url": asset_url,
                "asset_name": asset_name,
            })
        except Exception as exc:
            self.check_done.emit({"ok": False, "error": str(exc)})


class GitHubUpdateDownloadWorker(QThread):
    progress = Signal(int)
    download_done = Signal(bool, str)

    def __init__(self, url: str, dest_path: str):
        super().__init__()
        self.url = url
        self.dest_path = dest_path

    def run(self):
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "Nocturne-DAW-Updater"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                with open(self.dest_path, "wb") as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            self.progress.emit(int(downloaded * 100 / total))
            self.download_done.emit(True, self.dest_path)
        except Exception as exc:
            self.download_done.emit(False, str(exc))

class AnalysisCadenceControls(QWidget):
    """Header cluster for the Cadence Flow card: cadence readout and lyric toggle."""

    lyrics_toggled = Signal(bool)

    def __init__(self, show_lines: bool = True, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        cadence_lbl = QLabel("CADENCE", objectName="AnalysisCadenceLabel")
        self.score_lbl = QLabel("\u2014", objectName="AnalysisCadenceScore")
        self.score_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.score_lbl.setMinimumWidth(26)
        self.score_lbl.setAccessibleName("Cadence rating")
        self.score_lbl.setToolTip("Cadence consistency between neighbouring bars")
        layout.addWidget(cadence_lbl)
        layout.addWidget(self.score_lbl)

        divider = QFrame(objectName="AnalysisCadenceDivider")
        divider.setFixedSize(1, 12)
        layout.addWidget(divider)

        lyrics_lbl = QLabel("LYRICS", objectName="AnalysisToggleLabel")
        layout.addWidget(lyrics_lbl)
        self.switch = ReferenceToggle(bool(show_lines))
        self.switch.set_checked_track("#4A4468", "#5B5478")
        self.switch.setAccessibleName("Show lyric lines in the cadence chart")
        self.switch.setToolTip("Show or hide lyric lines beside the syllable bars")
        self.state_lbl = QLabel("ON" if show_lines else "OFF", objectName="AnalysisToggleState")
        self.state_lbl.setFixedWidth(22)
        layout.addWidget(self.switch)
        layout.addWidget(self.state_lbl)
        self.set_score(None)
        self.switch.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool):
        self.state_lbl.setText("ON" if checked else "OFF")
        self.lyrics_toggled.emit(bool(checked))

    def set_score(self, score: int | None):
        has_score = score is not None
        self.score_lbl.setText(
            f"{max(0, min(100, int(score)))}%" if has_score else "\u2014"
        )
        self.score_lbl.setProperty("hasScore", "true" if has_score else "false")
        self.score_lbl.style().unpolish(self.score_lbl)
        self.score_lbl.style().polish(self.score_lbl)


class AnalysisCadenceChart(QWidget):
    """Line-level syllable bars with section bands, stress ticks and end anchors."""

    HEADER_ROW = 22
    BARE_ROW = 30
    LINE_ROW = 44

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._entries = []
        self._max_syllables = 1
        self._show_lines = True
        self._content_height = 0
        self._empty_note = "No lyric lines to map yet."
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    @staticmethod
    def _stress_positions(line: dict, tokens: list[dict]) -> list[int]:
        positions = []
        cursor = 0
        for token_idx in line.get("token_indices") or []:
            if not (0 <= token_idx < len(tokens)):
                continue
            token = tokens[token_idx]
            units = token.get("units") or []
            for unit in units:
                if int(unit.get("stress") or 0) in (1, 2):
                    positions.append(cursor)
                cursor += 1
        return positions

    def set_data(self, lines: list[dict], tokens: list[dict], query: str = ""):
        needle = (query or "").strip().lower()
        entries = []
        section = None
        section_pending = True
        max_syllables = 1
        rows_height = 0
        for line in lines or []:
            if line.get("is_header"):
                section = str(line.get("text") or "").strip()
                section_pending = True
                continue
            syllables = int(line.get("syllables") or 0)
            if syllables <= 0:
                continue
            if needle and needle not in str(line.get("text") or "").lower():
                continue
            if section_pending:
                entries.append(("header", section or "[SECTION]"))
                rows_height += self.HEADER_ROW
                section_pending = False
            entries.append(("line", line, self._stress_positions(line, tokens)))
            rows_height += self._row_height()
            max_syllables = max(max_syllables, syllables)
        self._entries = entries
        self._max_syllables = max_syllables
        self._content_height = rows_height
        self._empty_note = (
            "No lines match this search." if needle else "Add lyric lines to map their cadence."
        )
        self.setMinimumHeight(max(140, rows_height + 14))
        self.updateGeometry()
        self.update()

    def _row_height(self) -> int:
        return self.LINE_ROW if self._show_lines else self.BARE_ROW

    def _measure_entries(self) -> int:
        return sum(
            self.HEADER_ROW if entry[0] == "header" else self._row_height()
            for entry in self._entries
        )

    def set_show_lines(self, show_lines: bool):
        """Show lyric text on each row, or keep the chart bars-only."""
        show_lines = bool(show_lines)
        if show_lines == self._show_lines:
            return
        self._show_lines = show_lines
        self._content_height = self._measure_entries()
        self.setMinimumHeight(max(140, self._content_height + 14))
        self.updateGeometry()
        self.update()


    @staticmethod
    def _lyric_text(line: dict) -> str:
        text = re.sub(r"^\s*(?:\[\d{1,2}:\d{2}\]\s*)+", "", str(line.get("text") or ""))
        return re.sub(r"\s+", " ", text).strip()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        if not self._entries:
            p.setPen(QColor("#6F7280"))
            p.setFont(safe_qfont("SF Pro Display", 10))
            p.drawText(self.rect(), Qt.AlignCenter, self._empty_note)
            p.end()
            return

        left_number = 10.0
        bar_left = 46.0
        count_width = 28.0
        bar_max = max(30.0, width - bar_left - count_width - 12.0)
        lyric_width = max(40.0, width - bar_left - 8.0)
        y = 7.0
        for entry in self._entries:
            if entry[0] == "header":
                label = str(entry[1] or "").strip() or "[SECTION]"
                p.setPen(QColor("#A8A2CE"))
                f = safe_qfont("SF Pro Display", 8, bold=True)
                f.setLetterSpacing(QFont.AbsoluteSpacing, 0.6)
                p.setFont(f)
                p.drawText(QRectF(bar_left, y, width - bar_left - 8, 18), Qt.AlignLeft | Qt.AlignVCenter, label)
                y += self.HEADER_ROW
                continue

            line = entry[1]
            stresses = entry[2]
            syllables = max(1, int(line.get("syllables") or 0))
            ratio = min(1.0, syllables / float(max(1, self._max_syllables)))
            bar_w = max(18.0, bar_max * ratio)
            row_h = self._row_height()
            show_line = self._show_lines
            center_y = y + (32.0 if show_line else row_h / 2.0)

            p.setPen(QColor("#6E727A"))
            p.setFont(safe_qfont("Consolas", 8))
            p.drawText(
                QRectF(left_number, y + 2.0 if show_line else center_y - 10.0, 30, 16 if show_line else 20),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"{int(line.get('line', 0)) + 1:02d}.",
            )

            if show_line:
                lyric = self._lyric_text(line)
                p.setPen(QColor("#8E939E"))
                p.setFont(safe_qfont("SF Pro Display", 10))
                if lyric:
                    lyric = p.fontMetrics().elidedText(lyric, Qt.ElideRight, int(lyric_width))
                p.drawText(
                    QRectF(bar_left, y + 2.0, lyric_width, 15.0),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    lyric,
                )

            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#1D1F27"))
            track = QRectF(bar_left, center_y - 3.0, bar_max, 6.0)
            p.drawRoundedRect(track, 3.0, 3.0)

            bar_rect = QRectF(bar_left, center_y - 3.0, bar_w, 6.0)
            p.setBrush(QColor("#A8A2CE"))
            p.drawRoundedRect(bar_rect, 3.0, 3.0)

            p.setPen(QPen(QColor(200, 196, 220, 170), 1.0))
            for stress_pos in stresses:
                x = bar_left + (stress_pos / float(syllables)) * bar_w
                if x < bar_left + 1.0 or x > bar_left + bar_w - 1.0:
                    continue
                p.drawLine(QPointF(x, center_y - 5.5), QPointF(x, center_y + 5.5))

            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#E4E5E7"))
            p.drawEllipse(QPointF(bar_left + bar_w - 1.0, center_y), 2.2, 2.2)

            p.setPen(QColor("#8E939E"))
            p.setFont(safe_qfont("Consolas", 8))
            p.drawText(
                QRectF(width - count_width - 6, center_y - 10.0, count_width, 20.0),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{syllables:02d}",
            )
            y += row_h
        p.end()


class AnalysisDensityChart(QWidget):
    """Segmented syllable histogram with a quiet vertical scale."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._lines = []
        self._empty_note = "No lyric lines to chart yet."
        self._max_syllables = 1
        self.setFixedHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_data(self, lines: list[dict], query: str = ""):
        needle = (query or "").strip().lower()
        visible = []
        for line in lines or []:
            if line.get("is_header"):
                continue
            if int(line.get("syllables") or 0) <= 0:
                continue
            if needle and needle not in str(line.get("text") or "").lower():
                continue
            visible.append(line)
        self._lines = visible
        self._max_syllables = max([int(l.get("syllables") or 0) for l in visible] or [1])
        self._empty_note = (
            "No lines match this search." if needle else "Add lyric lines to chart their density."
        )
        self.setMinimumWidth(max(320, 42 + len(visible) * 21))
        self.updateGeometry()
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        height = self.height()
        left = 34.0
        right = 8.0
        top = 14.0
        bottom = 28.0
        plot_w = max(20.0, width - left - right)
        plot_h = max(20.0, height - top - bottom)

        if not self._lines:
            p.setPen(QColor("#6F7280"))
            p.setFont(safe_qfont("SF Pro Display", 10))
            p.drawText(self.rect(), Qt.AlignCenter, self._empty_note)
            p.end()
            return

        y_max = max(4, int(math.ceil(self._max_syllables / 4.0)) * 4)
        for step in range(5):
            value = int(round(y_max * step / 4.0))
            y = top + plot_h - (plot_h * step / 4.0)
            p.setPen(QPen(QColor("#252731"), 1.0, Qt.DashLine))
            p.drawLine(QPointF(left, y), QPointF(left + plot_w, y))
            p.setPen(QColor("#646875"))
            p.setFont(safe_qfont("Consolas", 7))
            p.drawText(QRectF(0, y - 7, left - 5, 14), Qt.AlignRight | Qt.AlignVCenter, str(value))

        p.setPen(QPen(QColor("#34363D"), 1.0))
        p.drawLine(QPointF(left, top + plot_h), QPointF(left + plot_w, top + plot_h))

        n = max(1, len(self._lines))
        slot = plot_w / float(n)
        col_w = min(20.0, max(7.0, slot * 0.58))
        segment_h = plot_h / float(y_max)
        for idx, line in enumerate(self._lines):
            syllables = max(1, int(line.get("syllables") or 0))
            x = left + idx * slot + (slot - col_w) / 2.0
            for seg in range(syllables):
                if seg >= y_max:
                    break
                ratio = (seg + 1) / float(max(1, y_max))
                if ratio < 0.34:
                    color = QColor("#34363D")
                elif ratio < 0.67:
                    color = QColor("#8E939E")
                else:
                    color = QColor("#A8A2CE")
                if syllables == self._max_syllables:
                    color = color.lighter(112)
                seg_h = max(2.0, segment_h - 2.0)
                y = top + plot_h - (seg + 1) * segment_h + 1.0
                p.setPen(Qt.NoPen)
                p.setBrush(color)
                p.drawRoundedRect(QRectF(x, y, col_w, seg_h), 2.0, 2.0)

            if n <= 18 or idx % 2 == 0 or idx == n - 1:
                p.setPen(QColor("#6E727A"))
                p.setFont(safe_qfont("Consolas", 7))
                label = f"{int(line.get('line', 0)) + 1:02d}"
                p.drawText(
                    QRectF(x - 5, top + plot_h + 6, col_w + 10, 14),
                    Qt.AlignHCenter | Qt.AlignTop,
                    label,
                )
        p.end()


class AnalysisMetricTile(QFrame):
    """Compact Swiss-style metric tile: mono value above uppercase label."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.setObjectName("AnalysisMetricTile")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(76, 64)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 9, 10, 8)
        layout.setSpacing(2)
        self.value_lbl = QLabel("0%", objectName="AnalysisMetricValue")
        self.value_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.name_lbl = QLabel(label.upper(), objectName="AnalysisMetricLabel")
        layout.addWidget(self.value_lbl)
        layout.addStretch(1)
        layout.addWidget(self.name_lbl)

    def set_value(self, value: int | None):
        if value is None:
            self.value_lbl.setText("\u2014")
            return
        self.value_lbl.setText(f"{max(0, min(100, int(value)))}%")
class SectionSummaryLabel(QLabel):
    """Collapsed-section value painted on the title's own text baseline.

    A plain QLabel centres its smaller font inside its own box, which can leave
    the summary a pixel off the title's baseline once pixel sizes are rounded at
    the current display scaling. Drawing the text at the title's computed
    baseline keeps the pair level at any DPI, and the full header height avoids
    clipping the summary's descenders.
    """

    def __init__(self, title_btn: QPushButton, header_height: int, parent=None):
        super().__init__("", parent)
        self.setObjectName("SectionSummary")
        self._title_btn = title_btn
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setFixedHeight(max(0, int(header_height)))

    def paintEvent(self, event):
        text = self.text()
        if not text:
            return
        title_metrics = QFontMetrics(self._title_btn.font())
        baseline = (self.height() - title_metrics.height()) // 2 + title_metrics.ascent()
        rect = self.contentsRect()
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(QPoint(rect.left(), baseline), text)


class CollapsibleSection(QFrame):
    """Compact reference-inspector section: title left, quiet chevron right."""

    def __init__(self, title: str, expanded: bool = True, parent=None, compact: bool = False):
        super().__init__(parent)
        self.setObjectName("CollapsibleSection")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header = QWidget()
        self.header.setObjectName("SectionHead")
        self.header.setCursor(Qt.PointingHandCursor)
        head_lay = QHBoxLayout(self.header)
        # 10 px right inset puts the chevron on the same right edge as the
        # inspector's toggle switches, status pills and count values.
        head_lay.setContentsMargins(0, 0, 10, 0)
        head_lay.setSpacing(7)
        # The blank header space toggles too, so the row behaves as one control
        # even with the collapsed summary label sitting beside the title.
        self.header.mousePressEvent = self._on_header_click

        self.toggle_btn = QPushButton(title)
        self.toggle_btn.setObjectName("SectionToggle")
        self.toggle_btn.setFlat(True)
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(bool(expanded))
        self.toggle_btn.setFocusPolicy(Qt.StrongFocus)
        self.toggle_btn.setFixedHeight(32 if compact else 38)
        self.toggle_btn.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.toggled.connect(self._set_expanded)
        head_lay.addWidget(self.toggle_btn, 0, Qt.AlignVCenter)

        self._summary_text = ""
        self.summary_lbl = SectionSummaryLabel(self.toggle_btn, 32 if compact else 38)
        self.summary_lbl.setMinimumWidth(0)
        self.summary_lbl.setVisible(False)
        head_lay.addWidget(self.summary_lbl, 0, Qt.AlignVCenter)
        head_lay.addStretch(1)

        self.chevron = QLabel(objectName="SectionChevron")
        self.chevron.setFixedSize(22, 32 if compact else 38)
        self.chevron.setPixmap(build_stroke_icon("chevron_up" if expanded else "chevron_down", "#8E939E", "#E4E5E7", 12).pixmap(12, 12))
        self.chevron.setAlignment(Qt.AlignCenter)
        self.chevron.setCursor(Qt.PointingHandCursor)
        self.chevron.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.chevron.mousePressEvent = self._on_header_click
        head_lay.addWidget(self.chevron, 0, Qt.AlignVCenter)
        outer.addWidget(self.header)

        self.body = QWidget()
        self.body.setObjectName("SectionBody")
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 6)
        self.body_layout.setSpacing(0)
        outer.addWidget(self.body)
        self._expanded = bool(expanded)
        self.body.setVisible(self._expanded)

    def _on_header_click(self, event):
        # Accept so the press never bubbles into the header a second time.
        event.accept()
        self.toggle_btn.click()

    def _set_expanded(self, expanded: bool):
        self._expanded = bool(expanded)
        self.body.setVisible(self._expanded)
        self.chevron.setPixmap(
            build_stroke_icon(
                "chevron_up" if expanded else "chevron_down",
                "#8E939E", "#E4E5E7", 12
            ).pixmap(12, 12)
        )
        self._sync_summary()
        self.body.updateGeometry()

    def set_expanded(self, expanded: bool):
        self.toggle_btn.setChecked(bool(expanded))
        self._set_expanded(bool(expanded))

    def set_summary(self, text: str):
        """Quiet value shown beside the title while the section is collapsed."""
        self._summary_text = (text or "").strip()
        self._sync_summary()

    def _sync_summary(self):
        text = getattr(self, "_summary_text", "")
        self.summary_lbl.setText(f"• {text}" if text else "")
        self.summary_lbl.setVisible(bool(text) and not self._expanded)

    def addWidget(self, widget):
        self.body_layout.addWidget(widget)
        return widget

    def addLayout(self, layout):
        self.body_layout.addLayout(layout)
        return layout


def build_rhyme_chains(text: str, tokens: list[dict], slant_pairs: list[dict], *,
                       slant: bool = True, multi: bool = True, internal: bool = True,
                       query: str = "", limit: int = 8, slant_limit: int = 4) -> list[dict]:
    """Group the engine's rhyme tokens into display chains and apply the inspector filters.

    A family counts as multisyllabic when at least two different words in it rhyme on a
    tail of 2+ syllables (from the last primary stress to the end of the word).
    Multi-word rhymes are not detected here. Families split across sections or distance
    windows are merged by their word set, so a repeated chorus does not duplicate chips.
    """
    lines = (text or "").split("\n")
    starts, pos = [], 0
    for raw in lines:
        starts.append(pos)
        pos += len(raw) + 1

    def ends_bar(line_idx: int, column: int) -> bool:
        rest = re.sub(r"\[\d{1,2}:\d{2}\]", " ", lines[line_idx][column:])
        return not re.search(r"[A-Za-z0-9]", rest)

    def tail_syllables(token: dict) -> int:
        stresses = [int(u.get("stress") or 0) for u in (token.get("units") or [])]
        for wanted in ((1,), (2,)):
            hits = [i for i, value in enumerate(stresses) if value in wanted]
            if hits:
                return len(stresses) - hits[-1]
        return 1

    groups: dict = {}
    for token in tokens or []:
        group = token.get("rhyme_group")
        start, end = token.get("start", -1), token.get("end", -1)
        if group is None or not (0 <= start < end <= len(text)):
            continue
        line_idx = bisect.bisect_right(starts, start) - 1
        word = text[start:end].strip()
        if not word:
            continue
        groups.setdefault(group, []).append({
            "word": word, "line": line_idx,
            "is_end": ends_bar(line_idx, end - starts[line_idx]),
            "tail": tail_syllables(token),
            "color_idx": int(token.get("color_idx") or 0),
        })

    needle = (query or "").strip().lower()

    def matches(words: list[dict]) -> bool:
        return not needle or any(needle in w["word"].lower() for w in words)

    chains = []
    for members in groups.values():
        is_multi = len({m["word"].lower() for m in members if m["tail"] >= 2}) >= 2
        if is_multi and not multi:
            continue
        if not internal:
            members = [m for m in members if m["is_end"]]  # noqa: PLW2901 - filtered view of the same group
        unique: dict = {}
        for member in members:
            unique.setdefault(member["word"].lower(), member)
        words = list(unique.values())
        if len(words) < 2 or not matches(words):
            continue
        chains.append({
            "kind": "multi" if is_multi else "rhyme",
            "color_idx": words[0]["color_idx"],
            "words": words,
            "hits": len(members),
        })

    # The engine buckets rhymes per section and distance window, so the same
    # word family can arrive as several groups (e.g. walk/talk in a verse and
    # again in a repeated chorus). Show one chain per family and keep the
    # combined hit count for ordering.
    merged: dict[tuple[str, ...], dict] = {}
    unique_chains = []
    for chain in chains:
        family_key = tuple(sorted(w["word"].lower() for w in chain["words"]))
        existing = merged.get(family_key)
        if existing is not None:
            existing["hits"] += chain["hits"]
            if chain["kind"] == "multi":
                existing["kind"] = "multi"
            continue
        merged[family_key] = chain
        unique_chains.append(chain)
    chains = unique_chains
    chains.sort(key=lambda c: (-c["hits"], c["words"][0]["line"]))
    chains = chains[:limit]

    if slant:
        def pair_word(word: str, line_idx: int) -> dict | None:
            if not (0 <= line_idx < len(lines)):
                return None
            found = list(re.finditer(rf"(?<![\w']){re.escape(word)}(?![\w'])", lines[line_idx], re.I))
            if not internal:
                found = [m for m in found if ends_bar(line_idx, m.end())]
            return {"word": word, "line": line_idx} if found else None

        added = 0
        seen_slants = set()
        for pair in slant_pairs or []:
            first_line = int(pair.get("line", -1))
            a = pair_word(str(pair.get("word") or ""), first_line)
            b = pair_word(str(pair.get("partner") or ""), int(pair.get("partner_line", first_line)))
            if not a or not b or not matches([a, b]):
                continue
            slant_key = tuple(sorted((
                (a["word"].lower(), a["line"]),
                (b["word"].lower(), b["line"]),
            )))
            if slant_key in seen_slants:
                continue
            seen_slants.add(slant_key)
            chains.append({
                "kind": "slant", "color_idx": None, "words": [a, b],
                "confidence": int(pair.get("confidence") or 0),
            })
            added += 1
            if added >= slant_limit:
                break
    return chains


class FlowLayout(QLayout):
    """Left-to-right layout that wraps onto new rows (for rhyme word chips)."""

    def __init__(self, parent=None, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, rect, apply: bool) -> int:
        x, y, row_h = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x > rect.x() and x + hint.width() > rect.x() + rect.width():
                x, y, row_h = rect.x(), y + row_h + self.spacing(), 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.spacing()
            row_h = max(row_h, hint.height())
        return y + row_h - rect.y()


class FlowHost(QWidget):
    """Keeps its height in step with the wrapped rows at the current width."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        flow = self.layout()
        if flow is not None:
            self.setMinimumHeight(flow.heightForWidth(self.width()))


def _rhyme_accent(bg_hex: str) -> QColor:
    """Lift a rhyme fill hue to an accent that reads on the near-black card."""
    color = QColor(bg_hex)
    if not color.isValid():
        return QColor("#A8A2CE")
    hue, sat, light, _alpha = color.getHslF()
    if hue < 0:
        hue = 0.75
    sat = min(0.52, max(0.28, sat * 0.72))
    light = min(0.66, max(0.54, light + 0.30))
    return QColor.fromHslF(hue, sat, light, 1.0)


def _blend_color(base_hex: str, overlay: QColor, alpha: float) -> QColor:
    """Opaque blend so a tint stays stable over the family tile."""
    base = QColor(base_hex)
    a = min(1.0, max(0.0, alpha))
    return QColor(
        round(base.red() * (1 - a) + overlay.red() * a),
        round(base.green() * (1 - a) + overlay.green() * a),
        round(base.blue() * (1 - a) + overlay.blue() * a),
    )


class RhymeStrengthMeter(QWidget):
    """Five quiet segments that visualise a family's weight or slant match."""

    SEGMENTS = 5

    def __init__(self, color: QColor, parent=None):
        super().__init__(parent)
        self.setObjectName("RhymeMeter")
        self._color = QColor(color)
        self._ratio = 0.0
        self.setFixedSize(58, 5)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAccessibleName("")

    def set_ratio(self, ratio: float):
        self._ratio = min(1.0, max(0.0, float(ratio or 0.0)))
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        gap = 2.0
        seg_w = (self.width() - gap * (self.SEGMENTS - 1)) / self.SEGMENTS
        filled = int(self._ratio * self.SEGMENTS + 0.5)
        if self._ratio > 0 and filled == 0:
            filled = 1
        filled = min(self.SEGMENTS, filled)
        for i in range(self.SEGMENTS):
            painter.setBrush(self._color if i < filled else QColor("#232529"))
            painter.drawRoundedRect(
                QRectF(i * (seg_w + gap), 0.5, seg_w, self.height() - 1.0), 1.5, 1.5
            )
        painter.end()


class RhymeChip(QAbstractButton):
    """A keyboard-focusable word pill with its first line number built in."""

    activity_changed = Signal(bool)
    focused = Signal()

    HEIGHT = 30

    def __init__(self, word: str, line: int, accent: QColor, parent=None):
        super().__init__(parent)
        self.setObjectName("RhymeChip")
        self._word = word
        self._line = max(0, int(line))
        self._accent = QColor(accent)
        self._word_font = safe_qfont("SF Pro Display", 11)
        self._word_font.setPixelSize(11)
        self._word_font.setWeight(QFont.Weight.DemiBold)
        self._meta_font = safe_qfont("Consolas", 9)
        self._meta_font.setPixelSize(9)
        self._meta = f"L{self._line + 1:02d}"
        self._word_w = QFontMetrics(self._word_font).horizontalAdvance(self._word)
        self._meta_w = QFontMetrics(self._meta_font).horizontalAdvance(self._meta)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setToolTip(f"Jump to line {self._line + 1:02d}")
        self.setAccessibleName(
            f"{self._word}, line {self._line + 1}. Activate to jump to this line."
        )

    def sizeHint(self):
        return QSize(self._width(), self.HEIGHT)

    def minimumSizeHint(self):
        return self.sizeHint()

    def _width(self) -> int:
        return max(52, 11 + self._word_w + 7 + 1 + 6 + self._meta_w + 10)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()
        self.activity_changed.emit(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()
        self.activity_changed.emit(False)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.update()
        self.activity_changed.emit(True)
        self.focused.emit()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.update()
        self.activity_changed.emit(False)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        self.update()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.update()

    def keyPressEvent(self, event):
        if (
            not event.isAutoRepeat()
            and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space)
        ):
            event.accept()
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        focused = self.hasFocus()
        hovered = self.underMouse()
        down = self.isDown()
        fill_alpha = 0.24 if down else 0.18 if hovered else 0.14
        fill = _blend_color("#1B1C21", self._accent, fill_alpha)
        border = _blend_color("#1B1C21", self._accent, 0.86 if hovered or down else 0.48)
        if focused:
            border = QColor("#F4F4F7")
        painter.setBrush(fill)
        painter.setPen(QPen(border, 2.0 if focused else 1.0))
        painter.drawRoundedRect(rect, 8, 8)

        height = self.height()
        left = 11.0
        painter.setFont(self._word_font)
        painter.setPen(QColor("#F4F4F7"))
        painter.drawText(
            QRectF(left, 0, self._word_w + 2, height),
            Qt.AlignVCenter | Qt.AlignLeft,
            self._word,
        )
        divider_x = left + self._word_w + 7
        painter.setPen(QPen(QColor(255, 255, 255, 32), 1))
        painter.drawLine(QPointF(divider_x, 9), QPointF(divider_x, height - 9))
        painter.setFont(self._meta_font)
        painter.setPen(QColor("#E4E5E7") if focused or hovered else QColor("#B9BBBF"))
        painter.drawText(
            QRectF(divider_x + 6, 0, self._meta_w + 2, height),
            Qt.AlignVCenter | Qt.AlignLeft,
            self._meta,
        )
        painter.end()


class RhymeFamilyRow(QFrame):
    """One rhyme family: letter badge, words, and a quiet strength readout."""

    line_requested = Signal(int)
    chip_focused = Signal(object)

    def __init__(self, chain: dict, letter: str | None, max_hits: int, parent=None):
        super().__init__(parent)
        self.setObjectName("RhymeFamilyRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        kind = str(chain.get("kind") or "rhyme")
        self.setProperty("kind", kind)
        self.setProperty("active", False)
        words = chain.get("words") or []
        word_label = "WORD" if len(words) == 1 else "WORDS"
        if kind == "slant":
            accent = QColor("#8D92A0")
            badge_text = letter or "S"
            kind_text = f"SLANT RHYME · {len(words)} {word_label}"
            accessible_kind = "Slant rhyme"
        else:
            raw = RHYME_PALETTE[int(chain.get("color_idx") or 0) % len(RHYME_PALETTE)][0]
            accent = _rhyme_accent(raw)
            badge_text = letter or "A"
            label = "MULTISYLLABIC" if kind == "multi" else "RHYME FAMILY"
            kind_text = f"{label} · {len(words)} {word_label}"
            accessible_kind = "Multisyllabic rhyme" if kind == "multi" else "Rhyme family"
        self._chips: list[RhymeChip] = []

        lay = QHBoxLayout(self)
        lay.setContentsMargins(11, 9, 12, 9)
        lay.setSpacing(10)

        bar = QFrame()
        bar.setFixedSize(3, 30)
        bar.setStyleSheet(f"background-color: {accent.name()}; border-radius: 1px;")
        lay.addWidget(bar, 0, Qt.AlignTop)

        badge = QLabel(badge_text)
        badge.setFixedSize(26, 26)
        badge.setAlignment(Qt.AlignCenter)
        badge_bg = _blend_color("#1B1C21", accent, 0.18).name()
        badge_border = _blend_color("#1B1C21", accent, 0.62).name()
        badge.setStyleSheet(
            "QLabel {"
            f" background-color: {badge_bg}; border: 1px solid {badge_border};"
            " border-radius: 8px; color: #F4F4F7; font-size: 11px; font-weight: 700;"
            "}"
        )
        lay.addWidget(badge, 0, Qt.AlignTop)

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(4)
        kind_lbl = QLabel(kind_text, objectName="RhymeFamilyKind")
        body.addWidget(kind_lbl)
        host = FlowHost()
        host.setObjectName("RhymeFlowHost")
        host.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        flow = FlowLayout(host, spacing=4)
        for word in words:
            chip = RhymeChip(
                str(word.get("word") or ""), int(word.get("line") or 0), accent
            )
            chip.activity_changed.connect(self._sync_active)
            chip.focused.connect(self._on_chip_focused)
            chip_line = int(word.get("line") or 0)
            chip.clicked.connect(
                lambda _=False, n=chip_line: self.line_requested.emit(n)
            )
            self._chips.append(chip)
            flow.addWidget(chip)
        body.addWidget(host)
        lay.addLayout(body, 1)

        hits = max(1, int(chain.get("hits") or len(words) or 1))
        if kind == "slant":
            confidence = max(0, min(100, int(chain.get("confidence") or 0)))
            metric_text = f"{confidence}% MATCH"
            ratio = confidence / 100.0
            metric_tip = "Slant-rhyme confidence"
        else:
            metric_text = f"{hits} {'HIT' if hits == 1 else 'HITS'}"
            ratio = hits / max(1, max_hits)
            metric_tip = "Occurrences across the track"
        metric = QWidget()
        metric.setObjectName("RhymeMetric")
        metric.setFixedWidth(82)
        metric_lay = QVBoxLayout(metric)
        metric_lay.setContentsMargins(0, 2, 0, 0)
        metric_lay.setSpacing(5)
        value = QLabel(metric_text, objectName="RhymeMetricValue")
        value.setAlignment(Qt.AlignRight)
        value.setToolTip(metric_tip)
        meter = RhymeStrengthMeter(accent)
        meter.set_ratio(ratio)
        metric_lay.addWidget(value)
        metric_lay.addWidget(meter, 0, Qt.AlignRight)
        lay.addWidget(metric, 0, Qt.AlignVCenter)

        self.setAccessibleName(
            f"{accessible_kind} with {len(words)} {word_label.lower()}: "
            + ", ".join(str(w.get("word") or "") for w in words)
            + f". {metric_text}."
        )

    def enterEvent(self, event):
        super().enterEvent(event)
        self._sync_active()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._sync_active()

    def _on_chip_focused(self):
        chip = self.sender()
        if isinstance(chip, RhymeChip):
            self.chip_focused.emit(chip)

    def _sync_active(self, _state=None):
        focused = any(chip.hasFocus() for chip in self._chips)
        inside = self.rect().contains(self.mapFromGlobal(QCursor.pos()))
        active = focused or inside
        if bool(self.property("active")) == active:
            return
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()


class AnalysisWorkspace(QWidget):
    """Inline Analysis page: bento grid of score, cadence, density and rhyme chains."""

    line_requested = Signal(int)
    STACK_BELOW = 760  # px; narrower than this, the grid becomes one column

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AnalysisPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._stacked = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # The page title stays put while the body swaps to the dormant state.
        head = QVBoxLayout()
        head.setContentsMargins(20, 16, 20, 0)
        head.setSpacing(0)
        self.title_lbl = ElidedLabel("Analysis")
        self.title_lbl.setObjectName("AnalysisTitle")
        head.addWidget(self.title_lbl)
        outer.addLayout(head)

        self.stack = QStackedWidget()
        self.stack.setObjectName("AnalysisStack")
        outer.addWidget(self.stack, 1)

        scroll = QScrollArea()
        scroll.setObjectName("AnalysisScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("AnalysisBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.setSpacing(16)

        self.grid = QGridLayout()
        self.grid.setSpacing(16)
        layout.addLayout(self.grid)
        layout.addStretch(1)
        scroll.setWidget(body)
        self.analysis_scroll = scroll

        self.grid_page = QWidget()
        grid_page_lay = QVBoxLayout(self.grid_page)
        grid_page_lay.setContentsMargins(0, 0, 0, 0)
        grid_page_lay.setSpacing(0)
        grid_page_lay.addWidget(scroll)
        self.stack.addWidget(self.grid_page)

        # Pen Meter: a frameless gauge plate — tier micro-label, ring, metrics.
        self.pen_card = QFrame()
        self.pen_card.setObjectName("AnalysisPenPanel")
        pen_lay = QVBoxLayout(self.pen_card)
        pen_lay.setContentsMargins(16, 14, 16, 14)
        pen_lay.setSpacing(0)
        row = QHBoxLayout()
        row.setSpacing(18)
        ring_col = QVBoxLayout()
        ring_col.setSpacing(0)
        self.tier_lbl = ClickableLabel("NO LYRICS YET")
        self.tier_lbl.setObjectName("AnalysisGaugeLabel")
        self.tier_lbl.setTextFormat(Qt.PlainText)
        self.tier_lbl.setAlignment(Qt.AlignCenter)
        self.tier_lbl.set_link(False)
        tier_font = safe_qfont("SF Pro Display", 11, bold=False)
        tier_font.setPixelSize(11)
        tier_font.setWeight(QFont.Weight.DemiBold)
        self.tier_lbl.setFont(tier_font)
        self.tier_lbl.set_tracking(1.5, "#8E939E")
        ring_col.addStretch(1)
        ring_col.addWidget(self.tier_lbl, 0, Qt.AlignHCenter)
        ring_col.addSpacing(7)  # 14px visual gap once the ring's own margin is added
        self.ring = RatingRingWidget(size=148)
        ring_col.addWidget(self.ring, 0, Qt.AlignHCenter)
        ring_col.addStretch(1)
        row.addLayout(ring_col)
        tiles = QGridLayout()
        tiles.setSpacing(10)
        self.tiles = {}
        for i, (key, name) in enumerate(
            (("multies", "Rhyme"), ("flow", "Flow"), ("structure", "Structure"), ("vocab", "Vocab"))
        ):
            tile = AnalysisMetricTile(name)
            self.tiles[key] = tile
            tiles.addWidget(tile, i // 2, i % 2)
        row.addLayout(tiles, 1)
        pen_lay.addLayout(row, 1)

        # Cadence Flow
        self.cadence_controls = AnalysisCadenceControls(show_lines=True)
        self.cadence_card, cadence_lay = self._card(
            "Cadence Flow",
            "Bar length = syllables · ticks = stress · dot = end of bar",
            header_tools=self.cadence_controls,
        )
        self.cadence_chart = AnalysisCadenceChart()
        self.cadence_controls.lyrics_toggled.connect(self.cadence_chart.set_show_lines)
        self.cadence_chart.set_show_lines(self.cadence_controls.switch.isChecked())
        cadence_scroll = self._chart_scroll(self.cadence_chart, horizontal=False)
        cadence_scroll.setMinimumHeight(280)
        cadence_lay.addWidget(cadence_scroll, 1)

        # Syllable Density
        self.density_card, density_lay = self._card("Syllable Density", "Line-by-line syllable density")
        self.density_chart = AnalysisDensityChart()
        density_scroll = self._chart_scroll(self.density_chart, horizontal=True)
        density_scroll.setFixedHeight(220)
        density_lay.addWidget(density_scroll)

        # Rhyme scheme
        self.chain_card, chain_lay = self._card(
            "Rhyme Scheme & Multisyllabic Breakdown",
            "Select a word to jump to its line · filter the board by rhyme type",
        )
        self.chain_hint = self.chain_card.findChild(QLabel, "AnalysisCardHint")
        chain_lay.setSpacing(8)
        self._chain_filter = "all"
        self._chain_data: list[dict] = []
        self._chain_letters: dict[int, str] = {}
        self._chain_max_hits = 1

        self.chain_toolbar = QWidget()
        self.chain_toolbar.setObjectName("RhymeToolbar")
        toolbar = QHBoxLayout(self.chain_toolbar)
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(10)
        self.chain_filter_bar = QFrame()
        self.chain_filter_bar.setObjectName("RhymeFilterBar")
        self.chain_filter_bar.setAccessibleName("Rhyme family filters")
        filter_lay = QHBoxLayout(self.chain_filter_bar)
        filter_lay.setContentsMargins(2, 2, 2, 2)
        filter_lay.setSpacing(2)
        self.chain_filter_group = QButtonGroup(self)
        self.chain_filter_group.setExclusive(True)
        self.chain_filter_buttons = {}
        for key, label in (
            ("all", "ALL"),
            ("rhyme", "RHYME"),
            ("multi", "MULTI"),
            ("slant", "SLANT"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("RhymeFilterButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(24)
            btn.setFocusPolicy(Qt.StrongFocus)
            btn.setToolTip(f"Show {label.lower()} rhyme families")
            btn.setAccessibleName(f"Show {label.lower()} rhyme families")
            btn.clicked.connect(lambda _=False, k=key: self._set_chain_filter(k))
            self.chain_filter_group.addButton(btn)
            self.chain_filter_buttons[key] = btn
            filter_lay.addWidget(btn)
        self.chain_filter_buttons["all"].setChecked(True)
        toolbar.addWidget(self.chain_filter_bar, 0)
        toolbar.addStretch(1)
        self.chain_summary = QLabel("", objectName="RhymeSummary")
        toolbar.addWidget(self.chain_summary)
        chain_lay.addWidget(self.chain_toolbar)
        self.chain_host = QGridLayout()
        self.chain_host.setContentsMargins(0, 0, 0, 0)
        self.chain_host.setSpacing(8)
        chain_lay.addLayout(self.chain_host)
        self._chain_cols = 1
        self._chain_row_widgets: list[QWidget] = []

        self._relayout(False)
        self._build_idle_page()
        self._idle_state = "active"

    def _build_idle_page(self):
        """Dormant page: neutral dash ring above a centred prompt."""
        self.idle_page = QWidget()
        self.idle_page.setObjectName("AnalysisIdle")
        lay = QVBoxLayout(self.idle_page)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(0)
        lay.addStretch(1)
        self.idle_ring = RatingRingWidget(size=104)
        self.idle_ring.set_idle(True)
        lay.addWidget(self.idle_ring, 0, Qt.AlignHCenter)
        self.idle_caption = QLabel("NO TRACK LOADED")
        self.idle_caption.setAlignment(Qt.AlignCenter)
        self.idle_caption.setStyleSheet(
            "color: #6E727A; font-size: 10px; font-weight: 700;"
            " letter-spacing: 0.5px; background: transparent; border: none;"
        )
        lay.addSpacing(14)
        lay.addWidget(self.idle_caption)
        self.idle_prompt = QLabel("Select or create a track to begin")
        self.idle_prompt.setAlignment(Qt.AlignCenter)
        self.idle_prompt.setWordWrap(True)
        self.idle_prompt.setStyleSheet(
            "color: #8E939E; font-size: 12px; font-weight: 400;"
            " background: transparent; border: none;"
        )
        lay.addSpacing(6)
        lay.addWidget(self.idle_prompt)
        lay.addStretch(1)
        self.stack.addWidget(self.idle_page)

    def set_idle(self, state: str):
        """Swap between the bento grid and the dormant prompt. state: no_track | no_lyrics | active."""
        state = state if state in ("no_track", "no_lyrics") else "active"
        if state == getattr(self, "_idle_state", None):
            return
        self._idle_state = state
        idle = state != "active"
        self.stack.setCurrentWidget(self.idle_page if idle else self.grid_page)
        self.idle_ring.set_idle(idle)
        if state == "no_track":
            self.idle_caption.setText("NO TRACK LOADED")
            self.idle_prompt.setText("Select or create a track to begin")
        elif state == "no_lyrics":
            self.idle_caption.setText("NO LYRICS YET")
            self.idle_prompt.setText("Write a line to see cadence, density and rhyme chains")

    @staticmethod
    def _card(title: str, hint: str = "", header_tools: QWidget | None = None):
        card = QFrame()
        card.setObjectName("AnalysisCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(10)
        head.addWidget(QLabel(title, objectName="AnalysisCardTitle"))
        head.addStretch(1)
        if header_tools is not None:
            head.addWidget(header_tools, 0, Qt.AlignVCenter)
        lay.addLayout(head)
        if hint:
            hint_lbl = QLabel(hint, objectName="AnalysisCardHint")
            hint_lbl.setWordWrap(True)
            lay.addWidget(hint_lbl)
        return card, lay

    @staticmethod
    def _chart_scroll(chart, horizontal: bool):
        area = QScrollArea()
        area.setObjectName("AnalysisChartScroll")
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        if horizontal:
            area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        else:
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(chart)
        return area

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout(self.width() < self.STACK_BELOW)
        self._reflow_chain_rows()

    def _relayout(self, stacked: bool):
        if stacked == self._stacked:
            return
        self._stacked = stacked
        cards = (self.pen_card, self.cadence_card, self.density_card, self.chain_card)
        for card in cards:
            self.grid.removeWidget(card)
        if stacked:
            for row, card in enumerate(cards):
                self.grid.addWidget(card, row, 0)
        else:
            self.grid.addWidget(self.pen_card, 0, 0)
            self.grid.addWidget(self.cadence_card, 0, 1, 2, 1)
            self.grid.addWidget(self.density_card, 1, 0)
            self.grid.addWidget(self.chain_card, 2, 0, 1, 2)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 0 if stacked else 1)

    def set_scores(self, rating: dict | None, animate: bool = False):
        breakdown = (rating or {}).get("breakdown") or {}
        self.ring.set_score((rating or {}).get("overall", 0), "#A8A2CE", animate=animate)
        self.tier_lbl.setText(str(rating.get("tier", "")) if rating else "NO LYRICS YET")
        self.tier_lbl.set_tracking(1.5, "#8E939E")
        for key, tile in self.tiles.items():
            tile.set_value(breakdown.get(key, 0))
        flow_score = breakdown.get("flow")
        self.cadence_controls.set_score(flow_score if rating else None)

    def set_chains(self, chains: list[dict], empty_note: str):
        focused = QApplication.focusWidget()
        focus_target = None
        if isinstance(focused, RhymeChip) and self.isAncestorOf(focused):
            focus_target = (focused._word, focused._line)
        self._chain_data = list(chains or [])
        self._chain_empty_note = empty_note
        letters: dict[int, str] = {}
        family = 0
        slant_index = 0
        for chain in self._chain_data:
            if chain.get("kind") == "slant":
                slant_index += 1
                letters[id(chain)] = f"S{slant_index}"
            else:
                letters[id(chain)] = chr(ord("A") + family % 26)
                family += 1
        self._chain_letters = letters
        hit_counts = [
            int(chain.get("hits") or 1)
            for chain in self._chain_data
            if chain.get("kind") != "slant"
        ]
        self._chain_max_hits = max(hit_counts or [1])
        if self.chain_hint is not None:
            self.chain_hint.setVisible(bool(self._chain_data))
        self._update_chain_filters()
        self._render_chain_rows()
        if focus_target is not None:
            self._restore_chip_focus(focus_target)

    def _restore_chip_focus(self, target: tuple[str, int]):
        for row in self._chain_row_widgets:
            if not isinstance(row, RhymeFamilyRow):
                continue
            for chip in row._chips:
                if (chip._word, chip._line) == target:
                    chip.setFocus(Qt.OtherFocusReason)
                    return

    def _focus_chain_chip(self, chip: RhymeChip):
        # Let the row settle at its final geometry before scrolling it into view.
        QTimer.singleShot(0, chip, lambda: self._ensure_chain_chip_visible(chip))

    def _ensure_chain_chip_visible(self, chip: RhymeChip):
        scroll = getattr(self, "analysis_scroll", None)
        if scroll is not None:
            scroll.ensureWidgetVisible(chip, 0, 16)

    def _update_chain_filters(self):
        counts = {
            "all": len(self._chain_data),
            "rhyme": sum(1 for c in self._chain_data if c.get("kind") == "rhyme"),
            "multi": sum(1 for c in self._chain_data if c.get("kind") == "multi"),
            "slant": sum(1 for c in self._chain_data if c.get("kind") == "slant"),
        }
        for key, label in (
            ("all", "ALL"),
            ("rhyme", "RHYME"),
            ("multi", "MULTI"),
            ("slant", "SLANT"),
        ):
            btn = self.chain_filter_buttons[key]
            btn.setText(f"{label} {counts[key]}")
            btn.setToolTip(f"Show {label.lower()} rhyme families ({counts[key]})")
            btn.setAccessibleName(
                f"Show {label.lower()} rhyme families, {counts[key]} available"
            )
            btn.setEnabled(key == "all" or counts[key] > 0)
        if self._chain_filter != "all" and counts[self._chain_filter] == 0:
            self._chain_filter = "all"
        for key, btn in self.chain_filter_buttons.items():
            btn.setChecked(key == self._chain_filter)
        self.chain_toolbar.setVisible(bool(self._chain_data))

    def _set_chain_filter(self, key: str):
        if key not in self.chain_filter_buttons or key == self._chain_filter:
            return
        self._chain_filter = key
        for name, btn in self.chain_filter_buttons.items():
            btn.setChecked(name == key)
        self._render_chain_rows()

    def _chain_columns(self) -> int:
        return 2 if self.width() >= 980 else 1

    def _clear_chain_rows(self):
        while self.chain_host.count():
            item = self.chain_host.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._chain_row_widgets = []

    def _make_chain_empty(self, text: str) -> QFrame:
        box = QFrame()
        box.setObjectName("RhymeEmpty")
        box.setMinimumHeight(64)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(16, 14, 16, 14)
        note = QLabel(text, objectName="RhymeEmptyText")
        note.setTextFormat(Qt.PlainText)
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignCenter)
        lay.addWidget(note)
        return box

    def _place_chain_rows(self):
        cols = max(1, self._chain_cols)
        for index, widget in enumerate(self._chain_row_widgets):
            self.chain_host.removeWidget(widget)
            if widget.objectName() == "RhymeEmpty":
                self.chain_host.addWidget(widget, 0, 0, 1, cols)
            else:
                self.chain_host.addWidget(widget, index // cols, index % cols)
        for col in range(3):
            self.chain_host.setColumnStretch(col, 1 if col < cols else 0)

    def _reflow_chain_rows(self):
        if not getattr(self, "_chain_row_widgets", None):
            return
        cols = self._chain_columns()
        if cols == self._chain_cols:
            return
        self._chain_cols = cols
        self._place_chain_rows()

    def _render_chain_rows(self):
        self._clear_chain_rows()
        self._chain_cols = self._chain_columns()
        if not self._chain_data:
            self.chain_summary.setText("")
            self._chain_row_widgets = [self._make_chain_empty(self._chain_empty_note)]
            self._place_chain_rows()
            return
        visible = [
            chain
            for chain in self._chain_data
            if self._chain_filter == "all" or chain.get("kind") == self._chain_filter
        ]
        word_count = len(
            {
                str(word.get("word") or "").lower()
                for chain in visible
                for word in (chain.get("words") or [])
            }
        )
        family_word = "family" if len(visible) == 1 else "families"
        self.chain_summary.setText(
            f"{word_count} words · {len(visible)} {family_word}"
        )
        if not visible:
            self._chain_row_widgets = [
                self._make_chain_empty("No rhyme families in this filter.")
            ]
            self._place_chain_rows()
            return
        rows = []
        for chain in visible:
            row = RhymeFamilyRow(
                chain, self._chain_letters.get(id(chain)), self._chain_max_hits
            )
            row.line_requested.connect(self.line_requested)
            row.chip_focused.connect(self._focus_chain_chip)
            rows.append(row)
        self._chain_row_widgets = rows
        self._place_chain_rows()


class HomeTrackThumb(QWidget):
    """Square cover block for Home cards with a compact mono waveform."""

    SIZE = 64

    def __init__(self, seed_text: str, parent=None):
        super().__init__(parent)
        self._digest = hashlib.sha256((seed_text or "track").encode("utf-8")).digest()
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#0E0E13"))
        painter.drawRoundedRect(QRectF(self.rect()), 8, 8)
        painter.setBrush(QColor("#A8A2CE"))
        mid = self.height() / 2
        for i, byte in enumerate(self._digest[:16]):
            h = 3 + byte % 20
            painter.drawRoundedRect(QRectF(9 + i * 3, mid - h / 2, 1.6, h), 0.8, 0.8)
        painter.end()


class HomeTrackCard(QFrame):
    """Clickable, keyboard-activatable Recent Tracks card."""

    clicked = Signal()

    def __init__(self, state: str = "normal", parent=None):
        super().__init__(parent)
        self.setObjectName("TrackCard")
        # Set before the child labels exist so the QSS state selectors apply to them.
        self.setProperty("cardState", state)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(134)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
            self.clicked.emit()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if (
            not event.isAutoRepeat()
            and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space)
        ):
            event.accept()
            self.clicked.emit()
            return
        super().keyPressEvent(event)


class TabCloseButton(QAbstractButton):
    """A fixed 18x16 close target that stays invisible until its row is hovered."""

    def __init__(self, tooltip: str, parent=None):
        super().__init__(parent)
        self._revealed = False
        self.setFixedSize(18, 16)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        font = self.font()
        font.setPixelSize(14)
        font.setWeight(QFont.Medium)
        self.setFont(font)

    def set_revealed(self, revealed: bool):
        revealed = bool(revealed)
        if self._revealed == revealed:
            return
        self._revealed = revealed
        self.update()

    def hitButton(self, pos: QPoint) -> bool:
        # Never let a pointer/touch tap hit an invisible close target.
        return self._revealed or self.underMouse() or self.hasFocus()

    def paintEvent(self, event):
        if not (self._revealed or self.underMouse() or self.hasFocus() or self.isDown()):
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self.isDown():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#34363D"))
            painter.drawRoundedRect(rect, 4.0, 4.0)
        elif self.underMouse():
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#232529"))
            painter.drawRoundedRect(rect, 4.0, 4.0)
        if self.hasFocus():
            painter.setPen(QPen(QColor("#34363D"), 1.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(rect, 4.0, 4.0)
        color = "#FFFFFF" if (self.underMouse() or self.hasFocus() or self.isDown()) else "#6E727A"
        painter.setPen(QColor(color))
        painter.drawText(self.rect(), Qt.AlignCenter, "×")
        painter.end()

    def enterEvent(self, event):
        self.set_revealed(True)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)


class NewTabStripButton(QAbstractButton):
    """Browser-style '+ New Track' button that closes the tab strip.

    One click (or middle-click) opens a fresh lyric sheet as a new tab and
    drops the caret straight into the editor, mirroring '+ New tab' in a
    browser tab bar.
    """

    ROW_HEIGHT = 36
    BADGE = 26

    def __init__(self, label: str = "New Track", parent=None):
        super().__init__(parent)
        self._label = label
        self._compact = False
        self._morph_progress = 1.0
        # Blend into the rail like the tab rows; paintEvent draws the hover fill.
        self.setStyleSheet("background: transparent;")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(self.ROW_HEIGHT)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip("New Track — start a fresh lyric sheet (Ctrl+N)")
        self.setAccessibleName("New Track")

    def set_compact(self, compact: bool, update_tooltip: bool = True):
        self._compact = bool(compact)
        if self._compact:
            self.setFixedSize(SIDEBAR_ICON_SLOT_SIZE, SIDEBAR_ICON_SLOT_SIZE)
            if update_tooltip:
                self.setToolTip("New Track")
        else:
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
            self.setFixedHeight(self.ROW_HEIGHT)
            if update_tooltip:
                self.setToolTip("New Track — start a fresh lyric sheet (Ctrl+N)")
        self.updateGeometry()
        self.update()

    def set_morph_progress(self, progress: float):
        """Follow the rail transition so the label fades with the other rows."""
        progress = max(0.0, min(1.0, float(progress)))
        if abs(progress - self._morph_progress) < 0.001:
            return
        self._morph_progress = progress
        self.update()

    def sizeHint(self) -> QSize:
        return (
            QSize(SIDEBAR_ICON_SLOT_SIZE, SIDEBAR_ICON_SLOT_SIZE)
            if self._compact else QSize(160, self.ROW_HEIGHT)
        )

    def mouseReleaseEvent(self, event):
        # Browsers treat a middle-click on '+' exactly like a left click.
        if event.button() == Qt.MiddleButton:
            self.click()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        active = self.underMouse() or self.isDown() or self.hasFocus()

        progress = max(0.0, min(1.0, float(self._morph_progress)))

        rect = QRectF(self.rect()).adjusted(2.0, 2.0, -2.0, -2.0)

        # Row highlight, matching the tab rows above it. It fades out as the
        # row contracts into the compact tile so the two treatments blend.
        if progress > 0.001:
            if self.isDown():
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#1B1C21"))
                painter.drawRoundedRect(rect, 8.0, 8.0)
            elif self.underMouse():
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#1B1C21"))
                painter.drawRoundedRect(rect, 8.0, 8.0)
            if self.hasFocus():
                painter.setPen(QPen(QColor("#34363D"), 1.0))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(rect, 8.0, 8.0)

        # '+' badge in the track-thumb column, like the new-tab button that
        # closes a browser's tab strip. It grows into the compact tile instead
        # of switching shape at the very end of the collapse.
        badge_size = 36.0 - 10.0 * progress
        badge = QRectF(
            1.0 + 5.0 * progress,
            (self.height() - badge_size) / 2.0,
            badge_size,
            badge_size,
        )
        radius = 8.0 - progress
        if active:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#232529"))
            painter.drawRoundedRect(badge, radius, radius)
        if active:
            start = QColor("#4A4658")
            end = QColor("#34363D")
            border = QColor(
                int(start.red() + (end.red() - start.red()) * progress),
                int(start.green() + (end.green() - start.green()) * progress),
                int(start.blue() + (end.blue() - start.blue()) * progress),
            )
        else:
            border = QColor("#34363D")
        painter.setPen(QPen(border, 1.0))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(
            badge.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius
        )

        color = "#FFFFFF" if active else "#8E939E"
        font = self.font()
        font.setPixelSize(int(round(18.0 - progress)))
        font.setWeight(QFont.Medium)
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(badge, Qt.AlignCenter, "+")

        # Label matches the tab-row title treatment. Hold it back and fade it
        # in with the rail so glyphs never get chopped at the clip edge.
        font.setPixelSize(14)
        font.setWeight(QFont.Medium if active else QFont.Normal)
        painter.setFont(font)
        text_left = float(SIDEBAR_ICON_SLOT_SIZE + SIDEBAR_LABEL_GAP)
        text_rect = QRectF(
            text_left,
            0.0,
            max(0.0, self.width() - text_left - SIDEBAR_ICON_INSET),
            float(self.height()),
        )
        label_fade = max(0.0, min(1.0, (progress - 0.28) / 0.46))
        label_fade = label_fade * label_fade * (3.0 - 2.0 * label_fade)
        painter.setOpacity(label_fade)
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self._label)


class _TabRowHoverFilter(QObject):
    """Reveal a tab's close control only while the pointer is inside that row."""

    def __init__(self, row: QWidget, button: TabCloseButton):
        super().__init__(row)
        self._row = row
        self._button = button

    def eventFilter(self, watched, event):
        if event.type() not in (QEvent.Enter, QEvent.Leave):
            return False
        local = self._row.mapFromGlobal(QCursor.pos())
        hovered = (
            event.type() == QEvent.Enter
            or self._row.rect().contains(local)
        )
        surface = getattr(self._row, "_vault_surface", None)
        if surface is not None:
            surface.set_hovered(hovered)
        if self._row.property("compactRail"):
            self._button.set_revealed(False)
            return False
        if event.type() == QEvent.Enter:
            self._button.set_revealed(True)
        else:
            self._button.set_revealed(hovered)
        return False


class TrackExplorerList(QListWidget):
    """Track list with per-pixel scrolling."""

    new_track_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)

    def mouseDoubleClickEvent(self, event):
        # Browser behaviour: double-clicking empty tab-strip space opens a tab.
        if self.itemAt(event.pos()) is None:
            self.new_track_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

class TrackTabs:
    """Single source of truth for open Track Explorer tabs and the active tab."""

    def __init__(self):
        self._open = []
        self._active = None

    @property
    def open_tabs(self) -> list[str]:
        return list(self._open)

    @property
    def active(self) -> str | None:
        return self._active

    def is_open(self, safe_name: str | None) -> bool:
        return bool(safe_name) and safe_name in self._open

    def open(self, safe_name: str | None):
        """Open a tab if needed and make it active. Membership keeps this idempotent."""
        if not safe_name:
            return
        if safe_name not in self._open:
            self._open.append(safe_name)
        self._active = safe_name

    def activate(self, safe_name: str | None) -> bool:
        if safe_name in self._open:
            self._active = safe_name
            return True
        return False

    def deactivate(self):
        self._active = None

    def neighbor_for_close(self, safe_name: str | None) -> str | None:
        """Return the next tab to the right, else the nearest tab to the left."""
        if safe_name not in self._open:
            return self._active
        idx = self._open.index(safe_name)
        remaining = self._open[:idx] + self._open[idx + 1:]
        if not remaining:
            return None
        return remaining[min(idx, len(remaining) - 1)]

    def close(self, safe_name: str | None) -> str | None:
        if safe_name not in self._open:
            return self._active
        idx = self._open.index(safe_name)
        was_active = self._active == safe_name
        self._open.pop(idx)
        if was_active:
            if self._open:
                self._active = self._open[min(idx, len(self._open) - 1)]
            else:
                self._active = None
        return self._active

    def rename(self, old_safe: str | None, new_safe: str | None):
        """Rename a tab in place, preserving tab order and active state."""
        if not new_safe:
            return
        if old_safe not in self._open:
            self.open(new_safe)
            return
        idx = self._open.index(old_safe)
        was_active = self._active == old_safe
        if new_safe in self._open and new_safe != old_safe:
            self._open.pop(idx)
            if was_active:
                self._active = new_safe
            return
        self._open[idx] = new_safe
        if was_active:
            self._active = new_safe


class NocturneWindowChrome(QFrame):
    """Custom title bar for the frameless studio shell.

    Owns the brand, the drag surface and the window controls. On Windows the
    main window answers WM_NCHITTEST so dragging, Aero Snap and double-click
    maximize are handled natively; the Qt handlers below cover other platforms
    and act as a fallback when no native window handle is available.
    """

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self._window = window
        self._drag_offset = None
        self.setObjectName("WindowChrome")
        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 6, 0)
        row.setSpacing(0)

        mark = QLabel(self)
        mark.setPixmap(create_nocturne_icon_pixmap(20))
        mark.setFixedSize(20, 20)
        mark.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        row.addWidget(mark)
        row.addSpacing(9)

        brand = QLabel("nocturne", self)
        brand.setObjectName("TitleLogo")
        brand.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        row.addWidget(brand)
        row.addStretch(1)

        self._leading_actions = QHBoxLayout()
        self._leading_actions.setContentsMargins(0, 0, 0, 0)
        self._leading_actions.setSpacing(0)
        row.addLayout(self._leading_actions)

        divider = QFrame(self)
        divider.setObjectName("WindowChromeDivider")
        divider.setFixedSize(1, 16)
        divider.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        row.addSpacing(10)
        row.addWidget(divider)
        row.addSpacing(10)

        self.btn_minimize = self._make_control(
            "minimize", "Minimize", self._window.showMinimized
        )
        self.btn_maximize = self._make_control("maximize", "Maximize", self._toggle_maximized)
        self.btn_close = self._make_control(
            "close", "Close", self._window.close, object_name="WindowClose"
        )
        for index, button in enumerate((self.btn_minimize, self.btn_maximize, self.btn_close)):
            if index:
                row.addSpacing(2)
            row.addWidget(button)

    def _make_control(self, icon_name, tooltip, slot, object_name="WindowCtrl"):
        button = TransportIconButton(
            icon_name, 12, base_color="#8E939E", hover_color="#E4E5E7", parent=self
        )
        button.setObjectName(object_name)
        button.setFixedSize(30, 24)
        # Tab reaches the controls for keyboard users, but clicking them does
        # not leave a focus ring behind the way a native caption button would.
        button.setFocusPolicy(Qt.TabFocus)
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.clicked.connect(slot)
        return button

    def add_action_widget(self, widget):
        """Places a caller-owned action (the profile switcher) before the controls."""
        self._leading_actions.addWidget(widget)

    def _toggle_maximized(self):
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

    def sync_window_state(self):
        """Keeps the maximize glyph, tooltip and accessible name in step."""
        maximized = self._window.isMaximized()
        self.btn_maximize.set_icon_name("restore" if maximized else "maximize")
        label = "Restore Down" if maximized else "Maximize"
        self.btn_maximize.setToolTip(label)
        self.btn_maximize.setAccessibleName(label)

    # --- non-Windows / fallback window dragging -----------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_offset = (
                event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            )
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_maximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class SidebarNavText(QLabel):
    """Text layer for a rail button so labels can fade without the icon.

    QPushButton paints its own label straight into the rail, which means the
    text cannot be faded or held back while the rail is narrow. Moving it into
    a child label keeps the glyph opaque and lets the rail cross-fade the text.
    """

    NORMAL_COLOR = "#8E939E"
    ACTIVE_COLOR = "#FFFFFF"

    def __init__(self, button, text: str = ""):
        super().__init__(text, button)
        self._button = button
        self._fade = 1.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._apply_color()
        button.installEventFilter(self)

    def _apply_color(self):
        # Fade via the text colour's alpha instead of an opacity effect so the
        # glyphs stay crisp (and cheap) once the label is fully visible.
        active = self._button.isChecked() or self._button.underMouse()
        color = QColor(self.ACTIVE_COLOR if active else self.NORMAL_COLOR)
        alpha = int(round(max(0.0, min(1.0, self._fade)) * 255))
        self.setStyleSheet(
            "background: transparent; border: none; "
            f"color: rgba({color.red()}, {color.green()}, {color.blue()}, {alpha});"
        )

    def sync_color(self):
        self._apply_color()

    def sync_font(self):
        # The button inherits its font from the shell's QPushButton#NavBtn rule,
        # and QSS fonts do not cascade into child widgets, so copy it across.
        font = self._button.font()
        if self.font() != font:
            self.setFont(font)

    def set_fade(self, opacity: float):
        opacity = max(0.0, min(1.0, float(opacity)))
        if abs(opacity - self._fade) < 0.004:
            return
        self._fade = opacity
        self._apply_color()

    def eventFilter(self, watched, event):
        if watched is self._button and event.type() in (
            QEvent.Enter,
            QEvent.Leave,
            QEvent.EnabledChange,
        ):
            self.sync_color()
        return False


class SidebarSlot(QFrame):
    """Clipping viewport for a resizable side rail.

    The rail host owns the width and the splitter handle draws the seam; this
    viewport only clips the rail while it collapses, opens or is resized.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SidebarSlot")


class VaultRowSurface(QWidget):
    """Paint the selected track row as it contracts into the compact rail."""

    TILE_SIZE = 38
    TILE_RADIUS = 8

    def __init__(
        self, parent: QWidget, rail_host: QWidget, compact_rail_width: int
    ):
        super().__init__(parent)
        self._rail_host = rail_host
        self._compact_rail_width = int(compact_rail_width)
        self._compact_progress = 1.0
        self._compact_center_x = 0.0
        self._active = False
        self._hovered = False
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        parent.installEventFilter(self)
        self.refresh_geometry()
        self.lower()

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() in (
            QEvent.Resize,
            QEvent.Move,
        ):
            self.refresh_geometry()
        return False

    def refresh_geometry(self):
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        if self._rail_host is not None:
            compact_center = self._rail_host.mapToGlobal(
                QPoint(self._compact_rail_width // 2, 0)
            )
            center_x = self.mapFromGlobal(compact_center).x()
            half_tile = self.TILE_SIZE * 0.5
            if self.width() >= self.TILE_SIZE:
                center_x = max(
                    half_tile,
                    min(float(self.width()) - half_tile, float(center_x)),
                )
            self._compact_center_x = center_x

    def set_active(self, active: bool):
        active = bool(active)
        if active == self._active:
            return
        self._active = active
        self.update()

    def set_hovered(self, hovered: bool):
        hovered = bool(hovered)
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self.update()

    def set_compact_progress(self, progress: float):
        progress = max(0.0, min(1.0, float(progress)))
        if abs(progress - self._compact_progress) < 0.001:
            return
        self._compact_progress = progress
        if self._active or self._hovered:
            self.update()

    def paintEvent(self, event):
        if not self._active and not self._hovered:
            return
        progress = self._compact_progress

        width = self.TILE_SIZE + (self.width() - self.TILE_SIZE) * progress
        height = self.TILE_SIZE + (self.height() - self.TILE_SIZE) * progress
        center_x = (
            self._compact_center_x * (1.0 - progress)
            + self.width() * 0.5 * progress
        )
        rect = QRectF(
            center_x - width * 0.5,
            (self.height() - height) * 0.5,
            width,
            height,
        )
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#16171A"))
        if self._active:
            expanded_color = QColor(32, 34, 38)
            compact_color = QColor(35, 37, 44)
            red = round(
                compact_color.red() * (1.0 - progress)
                + expanded_color.red() * progress
            )
            green = round(
                compact_color.green() * (1.0 - progress)
                + expanded_color.green() * progress
            )
            blue = round(
                compact_color.blue() * (1.0 - progress)
                + expanded_color.blue() * progress
            )
            color = QColor(red, green, blue)
        else:
            color = QColor(27, 29, 32)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(rect, self.TILE_RADIUS, self.TILE_RADIUS)


class SidebarEdgeStrip(QFrame):
    """Compact rail shown in place of a collapsed sidebar.

    The strip is the same width as the collapsed host, so swapping it for the
    rail does not move the centre workspace. Its full-height centre button is
    the pointer affordance for restoring the rail.
    """

    WIDTH = 24

    def __init__(self, side: str, parent=None):
        super().__init__(parent)
        self._side = side
        self.setObjectName("SidebarEdgeStrip")
        self.setFixedWidth(self.WIDTH)
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity)
        label = "left" if side == "left" else "right"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.button = TransportIconButton(
            "collapse_right" if side == "left" else "collapse_left",
            14,
            base_color="#8E939E",
            hover_color="#8E939E",
            parent=self,
        )
        self.button.setObjectName("SidebarStripButton")
        self.button.setFixedSize(self.WIDTH, 48)
        self.button.setToolTip(f"Expand {label} sidebar")
        self.button.setAccessibleName(f"Expand {label} sidebar")
        self.button.setAccessibleDescription(
            f"Restores the {label} sidebar at its last width"
        )
        layout.addStretch(1)
        layout.addWidget(self.button, 0, Qt.AlignHCenter)
        layout.addStretch(1)

    def set_transition_progress(self, progress: float):
        """Cross-fade the strip with the rail instead of popping it in.

        ``progress`` is 1 for a fully open rail and 0 for the strip-only state.
        The strip keeps its edge column while the panel is uncovered, then
        fades and narrows to nothing so the panel never jumps by its width.
        """
        progress = max(0.0, min(1.0, float(progress)))
        width = int(round(self.WIDTH * (1.0 - progress)))
        if self.minimumWidth() != width or self.maximumWidth() != width:
            self.setFixedWidth(width)
        opacity = 1.0 - progress
        if progress in (0.0, 1.0) or abs(self._opacity.opacity() - opacity) > 0.005:
            self._opacity.setOpacity(opacity)


class SidebarCenterToggle(TransportIconButton):
    """Collapse/expand control at the edge of a sidebar rail.

    The expanded rail reveals it on hover or keyboard focus; the compact left
    rail keeps its expand affordance visible at the top.
    """

    SIZE = 28
    COMPACT_LEFT_SIZE = 38
    CENTER_ZONE_HALF_HEIGHT = 84

    def __init__(
        self, side: str, parent=None, splitter=None, collapsed_host=None
    ):
        icon_name = "collapse_left" if side == "left" else "collapse_right"
        super().__init__(
            icon_name,
            14,
            base_color="#8E939E",
            hover_color="#8E939E",
            parent=parent,
        )
        self._side = side
        self._splitter = (
            splitter if isinstance(splitter, QSplitter)
            else parent if isinstance(parent, QSplitter)
            else None
        )
        self._collapsed_host = collapsed_host
        self._compact_left = False
        self._revealed = False
        self.setObjectName("SidebarCenterToggle")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip(f"Collapse {'left' if side == 'left' else 'right'} sidebar")
        self.setAccessibleName(
            f"Collapse {'left' if side == 'left' else 'right'} sidebar"
        )
        self.setAccessibleDescription(
            "Centered on the splitter while expanded; inside the compact left rail when collapsed."
        )
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(150)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        # Slide the button a few pixels toward the seam while it fades, so the
        # control feels attached to the rail edge instead of teleporting in.
        self._fade.valueChanged.connect(lambda _value: self.reposition())
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._splitter_handle = (
            self._splitter.handle(1)
            if self._splitter is not None and self._splitter.count() > 1
            else None
        )
        if self._splitter is not None:
            self._splitter.installEventFilter(self)
            if self._splitter_handle is not None:
                self._splitter_handle.installEventFilter(self)
        if self._collapsed_host is not None:
            self._collapsed_host.installEventFilter(self)

    def set_collapse_state(self, visible: bool):
        """Keep the glyph and accessible label in step with the rail."""
        label = "left" if self._side == "left" else "right"
        self._compact_left = self._side == "left" and not visible
        compact_size = self._compact_left
        size = self.COMPACT_LEFT_SIZE if compact_size else self.SIZE
        self.setFixedSize(size, size)
        if visible:
            icon_name = "collapse_left" if self._side == "left" else "collapse_right"
            action = "Collapse"
            description = "Appears over the splitter when the pointer is near the sidebar."
        else:
            icon_name = "collapse_right" if self._side == "left" else "collapse_left"
            action = "Expand"
            description = (
                "Expand the compact icon rail from its top control."
                if self._side == "left"
                else f"Restores the {label} sidebar at its last width."
            )
        self.set_icon_name(icon_name)
        self.setToolTip(f"{action} {label} sidebar")
        self.setAccessibleName(f"{action} {label} sidebar")
        self.setAccessibleDescription(description)
        self.reposition()
        if self._side == "left":
            self.set_revealed(not visible)
        elif not visible:
            self.set_revealed(False, immediate=True)

    def set_revealed(self, revealed: bool, immediate: bool = False):
        revealed = bool(revealed)
        if revealed == self._revealed and not immediate:
            return
        self._revealed = revealed
        self._fade.stop()
        if revealed:
            self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
            self.raise_()
        else:
            self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        target = 1.0 if revealed else 0.0
        if immediate:
            self._opacity.setOpacity(target)
            return
        self._fade.setStartValue(float(self._opacity.opacity()))
        self._fade.setEndValue(target)
        self._fade.start()

    def eventFilter(self, watched, event):
        watched_geometry = (
            watched is self._splitter
            or watched is self._splitter_handle
            or watched is self._collapsed_host
        )
        if watched_geometry and event.type() in (
            QEvent.Move, QEvent.Resize, QEvent.Show
        ):
            self.reposition()
        return super().eventFilter(watched, event)

    def reposition(self):
        """Center the toggle over its splitter handle."""
        parent = self.parentWidget()
        if parent is None:
            return
        if self._compact_left and self._collapsed_host is not None:
            host_center = parent.mapFromGlobal(
                self._collapsed_host.mapToGlobal(
                    QPoint(self._collapsed_host.width() // 2, 0)
                )
            )
            target = QPoint(
                host_center.x() - self.width() // 2,
                host_center.y(),
            )
            if self.pos() != target:
                self.move(target)
            return
        splitter = self._splitter
        handle = splitter.handle(1) if splitter is not None else None
        if handle is not None:
            handle_center = parent.mapFromGlobal(
                handle.mapToGlobal(handle.rect().center())
            )
            target = QPoint(
                handle_center.x() - self.width() // 2,
                handle_center.y() - self.height() // 2,
            )
            if self.pos() != target:
                self.move(target)
            return

        opacity = float(self._opacity.opacity())
        compact_left = self._side == "left" and parent.width() <= 64
        if compact_left:
            x = (parent.width() - self.width()) // 2
            y = 2
        else:
            inset = 10
            # Fade-in cue: start a few pixels inside the rail and settle onto
            # the seam as the opacity rises.
            slide = int(round((1.0 - opacity) * 4.0))
            if self._side == "left":
                x = parent.width() - self.width() - inset + slide
            else:
                x = inset - slide
            y = (parent.height() - self.height()) // 2
        target = QPoint(max(0, x), max(0, y))
        if self.pos() != target:
            self.move(target)

    def focusInEvent(self, event):
        self.set_revealed(True)
        super().focusInEvent(event)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.set_revealed(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)


class SidebarSplitterHandle(QSplitterHandle):
    """Invisible drag target with keyboard resizing at the rail boundary."""

    drag_started = Signal()
    drag_finished = Signal()
    keyboard_resize = Signal(int)

    def __init__(self, orientation, parent, side: str):
        super().__init__(orientation, parent)
        self._side = side
        self._dragging = False
        label = "left" if side == "left" else "right"
        self.setCursor(Qt.SplitHCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip(f"Drag to resize {label} sidebar (arrow keys when focused)")
        self.setAccessibleName(f"Resize {label} sidebar")
        self.setAccessibleDescription(
            "Drag to resize. Use Left and Right arrow keys when focused."
        )

    def paintEvent(self, event):
        # The splitter is an invisible drag target; painting a seam here leaves
        # a permanent outline between the workspace and the rail.
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#0E0E13"))
        painter.end()

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.update()
        super().focusOutEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.update()
            self.drag_started.emit()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if self._dragging:
            self._dragging = False
            self.update()
            self.drag_finished.emit()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            delta = 16 if event.key() == Qt.Key_Right else -16
            if self._side == "right":
                delta = -delta
            self.keyboard_resize.emit(delta)
            event.accept()
            return
        super().keyPressEvent(event)


class SidebarSplitter(QSplitter):
    """Splitter with a visible, focusable seam at the side-rail boundary."""

    drag_started = Signal(str)
    drag_finished = Signal(str)
    keyboard_resize = Signal(str, int)

    def __init__(self, orientation, side: str, parent=None):
        self._side = side
        super().__init__(orientation, parent)
        self.setHandleWidth(7)
        self.setChildrenCollapsible(False)
        self.setOpaqueResize(True)
        self.setStyleSheet(
            "QSplitter::handle { width: 7px; background: transparent; border: none; }"
        )

    def createHandle(self):
        handle = SidebarSplitterHandle(self.orientation(), self, self._side)
        handle.drag_started.connect(lambda: self.drag_started.emit(self._side))
        handle.drag_finished.connect(lambda: self.drag_finished.emit(self._side))
        handle.keyboard_resize.connect(
            lambda delta: self.keyboard_resize.emit(self._side, delta)
        )
        return handle


class ToolRowButton(QPushButton):
    """Inspector tool row: 16 px glyph lane, 10 px gap, shared 42 px text column."""

    # Local coordinates: the row starts at the sidebar's 16 px content edge,
    # so the glyph lands at x=16 and the label at x=42 on the rail.
    GLYPH_X = 0
    TEXT_X = 26
    GLYPH = 16

    def __init__(self, text: str, icon_name: str, parent=None):
        super().__init__("", parent)
        self.setObjectName("ToolRow")
        self._label_text = text
        self._icon_normal = build_stroke_icon(icon_name, "#8E939E", None, self.GLYPH)
        self._icon_active = build_stroke_icon(icon_name, "#FFFFFF", None, self.GLYPH)
        self.setAccessibleName(text)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def text(self) -> str:
        return self._label_text

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        return QSize(self.TEXT_X + fm.horizontalAdvance(self._label_text) + 16, 30)

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, _event):
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        opt.text = ""
        opt.icon = QIcon()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        self.style().drawControl(QStyle.CE_PushButton, opt, painter, self)
        active = self.underMouse() or self.hasFocus()
        icon = self._icon_active if active else self._icon_normal
        icon.paint(painter, QRect(self.GLYPH_X, (self.height() - self.GLYPH) // 2, self.GLYPH, self.GLYPH),
                   Qt.AlignCenter)
        painter.setPen(QColor("#FFFFFF" if active else "#B9BBBF"))
        painter.setFont(self.font())
        avail = max(0, self.width() - self.TEXT_X - 8)
        elided = QFontMetrics(self.font()).elidedText(self._label_text, Qt.ElideRight, avail)
        painter.drawText(QRect(self.TEXT_X, 0, avail, self.height()),
                         int(Qt.AlignLeft | Qt.AlignVCenter), elided)
        painter.end()

class RightSidebarTabs(QWidget):
    """Flat two-tab segmented control: Inspector | Rhyme."""

    tab_changed = Signal(str)

    _QSS = """
        QWidget#RightTabsBar {
            background-color: #1B1C21;
            border: none;
            border-radius: 7px;
        }
        QPushButton#RightTab {
            background: transparent;
            border: none;
            border-radius: 5px;
            color: #8E939E;
            font-size: 11px;
            font-weight: 600;
            padding: 0px;
        }
        QPushButton#RightTab:hover {
            color: #FFFFFF;
        }
        QPushButton#RightTab:checked {
            background-color: #232529;
            color: #FFFFFF;
        }
        QPushButton#RightTab:focus {
            border: 1px solid #4A4468;
        }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("RightTabsBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(28)
        self.setStyleSheet(self._QSS)

        row = QHBoxLayout(self)
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(2)

        self._buttons = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for key, label, accessible in (
            ("inspector", "Inspector", "Right sidebar: Inspector"),
            ("rhyme", "Rhyme", "Right sidebar: Rhyme"),
        ):
            btn = QPushButton(label)
            btn.setObjectName("RightTab")
            btn.setCheckable(True)
            btn.setFixedHeight(24)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.StrongFocus)
            btn.setAccessibleName(accessible)
            btn.clicked.connect(lambda _checked=False, k=key: self._select(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            row.addWidget(btn, 1)

        self._current = "inspector"
        self._buttons["inspector"].setChecked(True)

    def _select(self, key: str):
        if key == self._current:
            return
        self._current = key
        self.tab_changed.emit(key)

    def current_tab(self) -> str:
        return self._current

    def set_current(self, key: str, emit: bool = False):
        if key not in self._buttons:
            return
        changed = key != self._current
        self._current = key
        self._buttons[key].setChecked(True)
        if emit and changed:
            self.tab_changed.emit(key)


class RhymeRowDelegate(QStyledItemDelegate):
    """Dense 26 px two-column rhyme row: word left, match strength right."""

    ROW_HEIGHT = 26

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cell = QSize(96, self.ROW_HEIGHT)

    def set_cell_width(self, width: int):
        self._cell = QSize(max(48, int(width)), self.ROW_HEIGHT)

    def sizeHint(self, option, index):
        return self._cell

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = option.rect.adjusted(1, 1, -1, -1)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        if selected or hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#232529" if selected else "#232529"))
            painter.drawRoundedRect(QRectF(rect), 6, 6)

        if selected and (option.state & QStyle.StateFlag.State_HasFocus):
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor("#4A4468"), 1))
            painter.drawRoundedRect(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)

        word = str(index.data(Qt.DisplayRole) or "")
        meta = str(index.data(Qt.UserRole + 1) or "")

        meta_font = QFont("Consolas")
        meta_font.setPixelSize(10)
        meta_width = 0
        if meta:
            meta_width = QFontMetrics(meta_font).horizontalAdvance(meta) + 4

        word_font = QFont(option.font)
        word_font.setPixelSize(11)
        word_font.setWeight(QFont.Weight.Normal)
        painter.setFont(word_font)
        painter.setPen(QColor("#FFFFFF" if (selected or hovered) else "#B9BBBF"))
        word_rect = rect.adjusted(7, 0, -(meta_width + 3), 0)
        if word_rect.width() > 0:
            elided = painter.fontMetrics().elidedText(
                word, Qt.TextElideMode.ElideRight, word_rect.width()
            )
            painter.drawText(
                word_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided
            )

        if meta:
            painter.setFont(meta_font)
            painter.setPen(QColor("#8E939E"))
            painter.drawText(
                rect.adjusted(0, 0, -7, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                meta,
            )
        painter.restore()


class RhymeGrid(QListWidget):
    """Two-column, 26 px-row rhyme grid with the sidebar's quiet hover."""

    # Reported after a settle so the page capacity can follow the viewport.
    grid_resized = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._delegate = RhymeRowDelegate(self)
        self.setItemDelegate(self._delegate)
        self.setViewMode(QListWidget.IconMode)
        # Top-to-bottom flow fills one column, then wraps into the second; this
        # is the only flow Qt reliably wraps at two columns in a narrow rail.
        self.setFlow(QListWidget.TopToBottom)
        self.setWrapping(True)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setSpacing(0)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setMouseTracking(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSelectionMode(QListWidget.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet(
            "QListWidget { background: transparent; border: none; outline: none; padding: 0px; }"
        )
        # Mouse tracking alone does not deliver HoverMove to the item delegate.
        self.viewport().setAttribute(Qt.WA_Hover, True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout()
        self.grid_resized.emit()

    def showEvent(self, event):
        super().showEvent(event)
        self._relayout()
        self.grid_resized.emit()

    def _relayout(self):
        width = max(96, self.viewport().width())
        # Two columns with a little slack; the vertical flow wraps by height,
        # so the cell only has to keep both columns inside the viewport.
        cell = max(48, (width - 6) // 2)
        self._delegate.set_cell_width(cell)
        self.setGridSize(QSize(cell, RhymeRowDelegate.ROW_HEIGHT))
        self.update()


class NocturneMainWindow(QMainWindow):
    def __init__(self, profiles_root: str, profile_name: str, on_switch_profile_callback):
        super().__init__()
        self.profiles_root = profiles_root
        self.profile_name = profile_name
        self.profile_dir = os.path.join(self.profiles_root, self.profile_name)
        self.on_switch_profile = on_switch_profile_callback
        self.switch_requested = False
        self.on_window_replaced = None
        self._switching_profile = False
        self._retired = False
        self._pin_hotkey_filter_installed = False

        LEXICON.load_profile(self.profile_dir)

        self.setWindowTitle("nocturne")
        self.setWindowIcon(get_nocturne_app_icon())
        # Frameless studio shell: the in-app chrome replaces the OS title bar.
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self._win_msg_type = None
        if sys.platform == "win32":
            try:
                from ctypes import wintypes as _wintypes

                self._win_msg_type = _wintypes.MSG
            except Exception:
                self._win_msg_type = None
        default_width, default_height = 1600, 960
        screen = QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            default_width = min(default_width, max(1, available.width() - 40))
            default_height = min(default_height, max(1, available.height() - 48))
        self.resize(default_width, default_height)

        self.audio_output = QAudioOutput()
        self.audio_output.setVolume(0.8)
        self.audio_muted = False
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio_output)
        self.player.setLoops(QMediaPlayer.Infinite)
        self.player.positionChanged.connect(self._on_player_position_changed)
        self.player.durationChanged.connect(self._on_player_duration_changed)
        self.player.playbackStateChanged.connect(self._on_player_state_changed)

        self.beat_path = None
        self.beat_duration_ms = 0
        self.beat_markers = []
        self.line_timestamps = {}
        self.lrc_section_pins = {}
        self.lyric_sync_active = False
        self._active_timed_line = -1
        self._is_scrubbing_seekbar = False
        self.is_playing = False
        self.is_looping = True

        self.seek_ui_timer = QTimer(self)
        self.seek_ui_timer.setInterval(50)
        self.seek_ui_timer.timeout.connect(self._update_seekbar_ui)
        self.seek_ui_timer.start()
        self._beat_analyzer_worker = None
        self._active_workers = []
        self._auto_clock_start_perf = None
        self._auto_clock_base_ms = 0.0
        self._last_raw_player_pos_ms = 0
        self._last_left_width = 230
        self._last_right_width = 240
        # Side rail state; the chrome toggles animate these against the splitters.
        self._left_sidebar_visible = True
        self._left_sidebar_compact = False
        self._left_sidebar_morph_progress = 1.0
        self._left_sidebar_anim = None
        self._left_sidebar_anim_gen = 0
        self._left_sidebar_settle = None
        self._right_sidebar_visible = True
        self._right_sidebar_anim = None
        self._right_sidebar_anim_gen = 0
        self._right_sidebar_settle = None
        self._sidebar_dragging = None
        self._sidebar_save_timer = None

        self.search_matches = []
        self.current_search_idx = -1
        self.last_rating_result = None
        self._rhyme_lookup_job_id = 0
        self._rhyme_lookup_cache = {}
        self._last_inspected_word = ""

        self.vault_dir = os.path.join(self.profile_dir, "tracks_vault")
        os.makedirs(self.vault_dir, exist_ok=True)
        self.track_tabs = TrackTabs()
        self.current_track_safe_name = None
        self.current_track_created_at = None
        self.settings_file = os.path.join(self.profile_dir, "settings.json")
        self.studio_settings = dict(DEFAULT_STUDIO_SETTINGS)

        self._is_loading_track = False
        self.realtime_vault_timer = QTimer(self)
        self.realtime_vault_timer.setSingleShot(True)
        self.realtime_vault_timer.setInterval(600)
        self.realtime_vault_timer.timeout.connect(self._on_realtime_track_modified)

        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self.autosave_silent)

        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.timeout.connect(self._auto_lock)
        self._idle_filter = IdleActivityFilter(self._idle_timer, self)

        self.rate_scan_timer = QTimer(self)
        self.rate_scan_timer.setInterval(120)
        self.rate_scan_timer.timeout.connect(self._step_rate_scan)
        self.rate_scan_step = 0

        self.build_ui()
        self.load_profile_settings()
        self.settings_workspace = NocturneSettingsDialog(
            self,
            current_settings=self.studio_settings,
            vault_dir=self.vault_dir,
            on_apply_callback=self.apply_studio_settings,
            profiles_root=self.profiles_root,
            profile_name=self.profile_name,
        )
        # settings_workspace kept for legacy compat but NOT added to center_stack
        # (open_studio_settings now opens it as a modal dialog)
        self._settings_return_page = self.home_page
        self.load_vault_list()
        # Start on a neutral workspace: Home is visible, no lyric sheet is
        # opened, and the Track Explorer has no selected row. Never create a
        # placeholder track just because a profile was launched.
        self.vault_list.clearSelection()
        self.vault_list.setCurrentRow(-1)
        self.show_workspace_page("home")
        self._update_close_track_action_state()
        self._warm_rhyme_index()

        find_sc = QShortcut(QKeySequence("Ctrl+F"), self)
        find_sc.activated.connect(self.focus_lyric_search)

        esc_sc = QShortcut(QKeySequence("Escape"), self)
        esc_sc.activated.connect(self._on_escape_pressed)

        close_sc = QShortcut(QKeySequence("Ctrl+W"), self)
        close_sc.activated.connect(self._on_close_track_shortcut)

        pin_sc = QShortcut(QKeySequence("Ctrl+M"), self)
        pin_sc.activated.connect(self.add_marker_at_current_time)

        stamp_sc = QShortcut(QKeySequence("Ctrl+T"), self)
        stamp_sc.activated.connect(lambda: self.stamp_timestamp_on_current_line(silent=True))

        silent_stamp_sc = QShortcut(QKeySequence("Ctrl+Enter"), self)
        silent_stamp_sc.activated.connect(lambda: self.stamp_timestamp_on_current_line(silent=True))

        # Previous / next pin navigation. Ctrl+[ and Ctrl+] are used so the bare
        # [ and @ keys stay reserved for the lyric editor's section autocomplete.
        for seq, handler in (
            ("Alt+Left", self.prev_marker),
            ("Ctrl+[", self.prev_marker),
            ("Alt+Right", self.next_marker),
            ("Ctrl+]", self.next_marker),
        ):
            nav_sc = QShortcut(QKeySequence(seq), self)
            nav_sc.activated.connect(handler)

        # Bare M only drops a pin when no text field owns the keyboard. A
        # QShortcut would swallow the keystroke while typing lyrics.
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
            self._pin_hotkey_filter_installed = True

        self.dim_overlay = ModalDimOverlay(self)

    # ------------------------------------------------------------------
    # FRAMELESS WINDOW CHROME
    # ------------------------------------------------------------------
    _HT_CAPTION = 2
    _HT_LEFT = 10
    _HT_RIGHT = 11
    _HT_TOP = 12
    _HT_TOPLEFT = 13
    _HT_TOPRIGHT = 14
    _HT_BOTTOM = 15
    _HT_BOTTOMLEFT = 16
    _HT_BOTTOMRIGHT = 17

    def nativeEvent(self, event_type, message):
        """Gives the frameless shell native resize borders and a caption.

        Windows only reports a frame for windows that still own one, so a
        frameless window needs its hit-test answers supplied here. Returning
        HTCAPTION for the chrome also restores Aero Snap, the system menu and
        double-click maximize without re-implementing them.
        """
        if self._win_msg_type is not None and event_type == b"windows_generic_MSG":
            try:
                msg = self._win_msg_type.from_address(int(message))
                if msg.message == 0x0084:  # WM_NCHITTEST
                    hit = self._frameless_hit_test()
                    if hit is not None:
                        return True, hit
            except Exception:
                pass
        return super().nativeEvent(event_type, message)

    def _frameless_hit_test(self, global_pos=None):
        if self.isMinimized() or self.isFullScreen():
            return None
        if global_pos is None:
            global_pos = QCursor.pos()
        pos = self.mapFromGlobal(global_pos)
        width, height = self.width(), self.height()
        if width <= 0 or height <= 0:
            return None

        x, y = pos.x(), pos.y()
        edge, corner = 6, 14
        if not self.isMaximized():
            if x < corner and y < corner:
                return self._HT_TOPLEFT
            if x >= width - corner and y < corner:
                return self._HT_TOPRIGHT
            if x < corner and y >= height - corner:
                return self._HT_BOTTOMLEFT
            if x >= width - corner and y >= height - corner:
                return self._HT_BOTTOMRIGHT
            if x < edge:
                return self._HT_LEFT
            if x >= width - edge:
                return self._HT_RIGHT
            if y < edge:
                return self._HT_TOP
            if y >= height - edge:
                return self._HT_BOTTOM

        chrome = getattr(self, "window_chrome", None)
        if chrome is not None and chrome.isVisible():
            local = chrome.mapFrom(self, pos)
            if chrome.rect().contains(local):
                child = chrome.childAt(local)
                if not isinstance(child, QAbstractButton):
                    return self._HT_CAPTION
        return None

    def changeEvent(self, event):
        if event.type() == QEvent.WindowStateChange and hasattr(self, "window_chrome"):
            self.window_chrome.sync_window_state()
        super().changeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_native_frame_styled", False):
            return
        self._native_frame_styled = True
        if sys.platform != "win32":
            return
        # Windows 11 gives a frameless window native rounded corners and a
        # hairline edge; older builds reject both calls harmlessly.
        try:
            import ctypes

            hwnd = int(self.winId())
            dwmapi = ctypes.windll.dwmapi
            dwmapi.DwmSetWindowAttribute.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint,
                ctypes.c_void_p,
                ctypes.c_uint,
            ]
            corner = ctypes.c_int(2)  # DWMWCP_ROUND
            dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
            border = ctypes.c_uint(0x00292523)  # COLORREF #232529
            dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))
        except Exception:
            pass

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and event.modifiers() == Qt.NoModifier:
            if not event.isAutoRepeat():
                self.toggle_beat_playback()
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        """Bare M drops a pin unless a text surface is actively editing."""
        if (
            event.type() == QEvent.KeyPress
            and not self._retired
            and event.key() == Qt.Key_M
            and event.modifiers() == Qt.NoModifier
            and not event.isAutoRepeat()
            and self.beat_path
            and self.isActiveWindow()
            and QApplication.activeModalWidget() is None
            and QApplication.activePopupWidget() is None
        ):
            if not self._focus_is_text_input():
                self.add_marker_at_current_time()
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def _remove_pin_hotkey_filter(self):
        app = QApplication.instance()
        if app is not None and self._pin_hotkey_filter_installed:
            try:
                app.removeEventFilter(self)
            except RuntimeError:
                pass
        self._pin_hotkey_filter_installed = False

    def closeEvent(self, event):
        # 1. Hentikan timer & simpan trek terakhir
        if not self._retired:
            try:
                self._flush_pending_track_save()
            except Exception:
                pass
        try:
            if getattr(self, "_sidebar_save_timer", None) is not None:
                self._flush_sidebar_state_save()
        except Exception:
            pass
        self._remove_idle_filter()
        self._remove_pin_hotkey_filter()

        for t_name in ("_rhyme_spin_timer", "realtime_rhyme_timer"):
            tmr = getattr(self, t_name, None)
            if tmr and tmr.isActive():
                tmr.stop()

        # 2. Hentikan audio player & lepaskan fail beat
        if hasattr(self, "player"):
            try:
                self.player.stop()
                self.player.setSource(QUrl())
            except Exception:
                pass

        # 3. Tamatkan semua background worker threads
        addons = getattr(self, "lexicon_addons", None)
        if addons is not None:
            try:
                addons.shutdown()
            except Exception:
                pass
        editor_workers = list(getattr(self.lyric_editor, "_stale_workers", [])) if hasattr(self, "lyric_editor") else []
        for w in list(getattr(self, "_active_workers", [])) + editor_workers:
            try:
                if w is not None and w.isRunning():
                    w.requestInterruption()
                    w.quit()
                    if not w.wait(1000):
                        w.terminate()
                        w.wait(300)
            except Exception:
                pass

        super().closeEvent(event)

        # 4. Jika bukan sedang tukar profil, tamatkan keseluruhan proses PyInstaller
        if not getattr(self, "_switching_profile", False) and not getattr(self, "switch_requested", False):
            QApplication.processEvents()
            QApplication.quit()
            os._exit(0)

    # ------------------------------------------------------------------
    # ANALYSIS TAB: inline workspace, inspector, live refresh, export
    # ------------------------------------------------------------------
    def _build_analysis_page(self):
        self.analysis_page = AnalysisWorkspace()
        self.analysis_page.line_requested.connect(self._jump_from_analysis)
        self._analysis_refresh_timer = QTimer(self)
        self._analysis_refresh_timer.setSingleShot(True)
        self._analysis_refresh_timer.setInterval(300)
        self._analysis_refresh_timer.timeout.connect(self.refresh_analysis_page)
        self._analysis_track_key = None
        self._analysis_rc_user_edited = False

    def _build_analysis_inspector(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("AnalysisInspector")
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setObjectName("SideScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("RightScrollBody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        self.an_search = QLineEdit()
        self.an_search.setPlaceholderText("Search")
        self.an_search.setAccessibleName("Search analysis lines and rhyme words")
        self.an_search.setClearButtonEnabled(True)
        self.an_search.textChanged.connect(lambda _t: self._render_analysis_visuals())
        lay.addWidget(self.an_search)

        filters = CollapsibleSection("ANALYSIS FILTERS", expanded=True, compact=True)
        filters.toggle_btn.setObjectName("SectionToggleMicro")

        def _filter_row(text: str, checked: bool = True) -> ReferenceToggle:
            row = QWidget()
            row.setObjectName("AnalysisRow")
            row.setFixedHeight(30)
            row_lay = QHBoxLayout(row)
            row_lay.setContentsMargins(12, 0, 10, 0)
            name = QLabel(text)
            name.setObjectName("AnalysisName")
            row_lay.addWidget(name, 1)
            switch = ReferenceToggle(checked)
            switch.setAccessibleName(f"Toggle {text}")
            row_lay.addWidget(switch)
            filters.addWidget(row)
            return switch

        self.an_sw_slant = _filter_row("Slant Rhymes")
        self.an_sw_multi = _filter_row("Multisyllabic")
        self.an_sw_internal = _filter_row("Internal Rhymes")
        for switch in (self.an_sw_slant, self.an_sw_multi, self.an_sw_internal):
            switch.toggled.connect(lambda _on: self._render_analysis_visuals())
        # Same meaning as the Status switch in the main inspector: live rhyme status.
        self.an_sw_status = _filter_row("Status", self.btn_live_rhyme.isChecked())
        self.an_sw_status.toggled.connect(self.btn_live_rhyme.setChecked)
        self.btn_live_rhyme.toggled.connect(self.an_sw_status.setChecked)
        lay.addWidget(filters)

        lay.addWidget(QLabel("RHYME CHECKER", objectName="AnalysisSideHeader"))
        self.an_rc_a = QLineEdit()
        self.an_rc_a.setPlaceholderText("Word 1")
        self.an_rc_b = QLineEdit()
        self.an_rc_b.setPlaceholderText("Word 2")
        words = QHBoxLayout()
        words.setSpacing(6)
        for field in (self.an_rc_a, self.an_rc_b):
            field.setMinimumWidth(0)
            field.textEdited.connect(self._on_analysis_rc_edited)
            field.returnPressed.connect(self._compare_analysis_words)
            words.addWidget(field, 1)
        lay.addLayout(words)
        btn_compare = QPushButton("Compare", objectName="AnalysisButton")
        btn_compare.setCursor(Qt.PointingHandCursor)
        btn_compare.clicked.connect(self._compare_analysis_words)
        lay.addWidget(btn_compare)
        self.an_rc_result = QLabel("Compare two words", objectName="AnalysisCardHint")
        self.an_rc_result.setTextFormat(Qt.PlainText)
        self.an_rc_result.setWordWrap(True)
        lay.addWidget(self.an_rc_result)

        self.an_btn_export = QPushButton("EXPORT REPORT", objectName="AnalysisButton")
        self.an_btn_export.setCursor(Qt.PointingHandCursor)
        self.an_btn_export.setEnabled(False)
        self.an_btn_export.clicked.connect(self._export_analysis_report)
        lay.addWidget(self.an_btn_export)
        lay.addStretch(1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        return panel

    def _on_workspace_changed(self, _index: int):
        """Swap in the Analysis inspector only while the Analysis page is showing."""
        on_analysis = self.center_stack.currentWidget() is self.analysis_page
        self.inspector_stack.setCurrentWidget(
            self.analysis_inspector if on_analysis else self.default_inspector
        )
        if on_analysis:
            self.refresh_analysis_page(animate=True)

    def _is_analysis_visible(self) -> bool:
        page = getattr(self, "analysis_page", None)
        return page is not None and self.center_stack.currentWidget() is page

    def _schedule_analysis_refresh(self):
        # Hidden pages are not recalculated; opening the tab always refreshes.
        if self._is_analysis_visible():
            self._analysis_refresh_timer.start()

    def refresh_analysis_page(self, animate: bool = False):
        if not self._is_analysis_visible():
            return
        text = self.lyric_editor.toPlainText()
        result = self._last_analysis_result
        rating = None
        if text.strip():
            if self.lyric_editor._last_analyzed_text != text:
                return  # the editor worker will call back when it catches up
            if result is None:
                self.lyric_editor.run_analysis()
                return
            self._finalize_lyric_rating(animate=False)
            rating = self.last_rating_result
        else:
            result = {"lines": [], "tokens": []}
            self._sync_idle_state()
            if getattr(self, "_idle_state", None) != "active":
                # The dormant page replaces the bento body; no zeroed metrics.
                self._analysis_view = (text, result, None)
                return
            self.sidebar_gauge.set_score(0, "#A8A2CE", animate=False)
        self._analysis_view = (text, result, rating)

        has_track = bool(text.strip() or self.current_track_safe_name)
        title = self.track_title_input.text().strip() if has_track else ""
        self.analysis_page.title_lbl.setText(f"Analysis · {title}" if title else "Analysis")
        self.analysis_page.set_scores(rating, animate=animate)
        self.an_btn_export.setEnabled(rating is not None)
        self._sync_analysis_rhyme_checker(text)
        self._render_analysis_visuals()

    def _render_analysis_visuals(self):
        view = getattr(self, "_analysis_view", None)
        if view is None:
            return
        text, result, rating = view
        query = self.an_search.text()
        lines = result.get("lines") or []
        tokens = result.get("tokens") or []
        self.analysis_page.cadence_chart.set_data(lines, tokens, query)
        self.analysis_page.density_chart.set_data(lines, query)
        chains = build_rhyme_chains(
            text, tokens, ((rating or {}).get("near") or {}).get("pairs") or [],
            slant=self.an_sw_slant.isChecked(),
            multi=self.an_sw_multi.isChecked(),
            internal=self.an_sw_internal.isChecked(),
            query=query,
        )
        self.analysis_page.set_chains(
            chains,
            "No rhyme chains match the current search or filters."
            if text.strip() else "Open a track or write some lyrics to see rhyme chains.",
        )

    def _jump_from_analysis(self, line_index: int):
        self.show_workspace_page("editor")
        self.lyric_editor.jump_to_line(line_index)

    def _on_analysis_rc_edited(self, _text: str):
        self._analysis_rc_user_edited = True
        self.an_rc_result.setText("Compare two words")

    def _sync_analysis_rhyme_checker(self, text: str):
        """Prefill the last two bar-end words until the writer types their own."""
        key = self.current_track_created_at or self.current_track_safe_name
        if key != self._analysis_track_key:
            self._analysis_track_key = key
            self._analysis_rc_user_edited = False
        if self._analysis_rc_user_edited:
            return
        ends = [w for w in (self._extract_bar_end_word(ln) for ln in text.splitlines()) if w]
        a, b = ends[-2:] if len(ends) >= 2 else ("", "")
        if (a, b) != (self.an_rc_a.text(), self.an_rc_b.text()):
            self.an_rc_a.setText(a)
            self.an_rc_b.setText(b)
            self.an_rc_result.setText("Compare two words")

    def _compare_analysis_words(self):
        a, b = self.an_rc_a.text().strip(), self.an_rc_b.text().strip()
        if not a or not b:
            self.an_rc_result.setText("Enter both words first.")
            return
        res = check_rhyme_pair(a, b)
        score = int(res.get("score", 0))
        if score <= 0:
            self.an_rc_result.setText(f"No rhyme match for {a} / {b}.")
            return
        self.an_rc_result.setText(
            f"{score}% · {res.get('label', '')}\n"
            f"{res.get('phon_a', '-')} ↔ {res.get('phon_b', '-')}\n"
            f"Tail: {res.get('match_part', '-')}"
        )

    def _build_analysis_report_html(self, title: str, text: str, result: dict, rating: dict) -> str:
        esc = html.escape
        bd = rating.get("breakdown") or {}
        parts = [
            f"<h1>{esc(title)}</h1>",
            f"<h2>{int(rating.get('overall', 0))}% · {esc(str(rating.get('tier', '')))}</h2>",
            "<p>" + " &nbsp;|&nbsp; ".join(
                f"{name}: <b>{int(bd.get(key, 0))}%</b>"
                for key, name in (("multies", "Rhyme"), ("flow", "Flow"),
                                  ("structure", "Structure"), ("vocab", "Vocab"))
            ) + "</p>",
            "<h3>Rhyme chains</h3>",
        ]
        # The report is the full picture, so the on-screen filters do not apply.
        chains = build_rhyme_chains(
            text, result.get("tokens") or [], (rating.get("near") or {}).get("pairs") or []
        )
        for chain in chains:
            tag = {"multi": "Multi", "slant": "Slant"}.get(chain["kind"], "Rhyme")
            words = " / ".join(esc(w["word"]) for w in chain["words"])
            parts.append(f"<p><b>{tag}:</b> {words}</p>")
        if not chains:
            parts.append("<p>No rhyme chains detected.</p>")
        parts.append("<h3>Cadence (syllables per line)</h3>")
        for line in result.get("lines") or []:
            if line.get("is_header"):
                parts.append(f"<h4>{esc(str(line.get('text') or '').strip())}</h4>")
            elif int(line.get("syllables") or 0) > 0:
                parts.append(
                    f"<div>{int(line.get('line', 0)) + 1:02d}. [{int(line['syllables']):02d}] "
                    f"{esc(str(line.get('text') or '').strip())}</div>"
                )
        if rating.get("tips"):
            parts.append("<h3>Pen coach feedback</h3><ul>")
            parts.extend(f"<li>{esc(str(tip))}</li>" for tip in rating["tips"])
            parts.append("</ul>")
        return "".join(parts)

    def _export_analysis_report(self):
        from PySide6.QtGui import QPdfWriter, QPageSize, QTextDocument

        text = self.lyric_editor.toPlainText()
        if not text.strip():
            NocturneMessageBox.information(self, "Export Report", "There are no lyrics to analyze yet.")
            return
        title = self.track_title_input.text().strip() or "Untitled_Track"
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Export Analysis Report (.PDF)",
            f"{self._sanitize_track_filename(title)}_analysis.pdf", "PDF Document (*.pdf)",
        )
        if not save_path:
            return
        try:
            window = self.studio_settings.get("rhyme_window", 4)
            granularity = self.studio_settings.get("rhyme_granularity", "syllable")
            result = analyze_lyrics(text, rhyme_window=window, granularity=granularity)
            rating = rate_lyrics_comprehensive(text, rhyme_window=window)
            writer = QPdfWriter(save_path)
            writer.setPageSize(QPageSize(QPageSize.A4))
            doc = QTextDocument()
            doc.setHtml(self._build_analysis_report_html(title, text, result, rating))
            doc.print_(writer)
            if not os.path.exists(save_path) or os.path.getsize(save_path) == 0:
                raise OSError("The PDF file was not written.")
            NocturneMessageBox.information(self, "Report Exported", f"Analysis report saved to:\n{save_path}")
        except Exception as e:
            NocturneMessageBox.critical(self, "Export Failed", f"Could not generate the report:\n{e}")

    # Fallback capacity until the grid reports its settled viewport size.
    _RHYME_PAGE_SIZE = 20

    def _build_rhyme_workspace(self) -> QWidget:
        """Rhyme tab: a full-height word viewer and nothing else."""
        page = QWidget()
        page.setObjectName("RhymePage")
        # No outer scroll area and no dock: the grid absorbs every spare pixel,
        # so the pager sits directly beneath the last visible row.
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 10, 16, 12)
        lay.setSpacing(0)

        # Live mode keeps its hidden state toggle: the analysis page and this
        # tab share one switch so both surfaces can never disagree.
        self.btn_live_rhyme = QPushButton("Live Mode", page)
        self.btn_live_rhyme.setCheckable(True)
        self.btn_live_rhyme.setChecked(False)
        self.btn_live_rhyme.setVisible(False)
        self.btn_live_rhyme.toggled.connect(self._on_live_rhyme_toggled)

        # --- single-line search with inline triggers ---
        search_bar = QFrame()
        search_bar.setObjectName("RhymeSearchBar")
        search_bar.setFixedHeight(30)
        search_bar.setStyleSheet("""
            QFrame#RhymeSearchBar {
                background-color: #1B1C21;
                border: none;
                border-radius: 7px;
            }
            QFrame#RhymeSearchBar QLineEdit {
                background: transparent;
                border: none;
                border-radius: 0px;
                color: #E4E5E7;
                font-size: 11px;
                padding: 0px;
                selection-background-color: #34363D;
            }
            QFrame#RhymeSearchBar QLineEdit:focus {
                border: none;
            }
            QFrame#RhymeSearchBar QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0px;
            }
            QFrame#RhymeSearchBar QPushButton:hover {
                background-color: #232529;
            }
            QFrame#RhymeSearchBar QPushButton:checked {
                background-color: #232529;
            }
            QFrame#RhymeSearchBar QPushButton:focus {
                border: 1px solid #4A4468;
            }
        """)
        bar = QHBoxLayout(search_bar)
        bar.setContentsMargins(9, 0, 4, 0)
        bar.setSpacing(1)

        search_glyph = QLabel()
        search_glyph.setFixedSize(12, 12)
        search_glyph.setPixmap(build_stroke_icon("search", "#6E727A", None, 12).pixmap(12, 12))
        bar.addWidget(search_glyph)
        bar.addSpacing(6)

        self.rhyme_search = QLineEdit()
        self.rhyme_search.setPlaceholderText("Search rhymes")
        self.rhyme_search.setAccessibleName("Search rhymes for a word")
        self.rhyme_search.setFixedHeight(26)
        self.rhyme_search.setMinimumWidth(0)
        self.rhyme_search.textChanged.connect(self._on_rhyme_search_changed)
        self.rhyme_search.returnPressed.connect(self._run_rhyme_search)
        bar.addWidget(self.rhyme_search, 1)

        self.btn_rhyme_live = QPushButton()
        self.btn_rhyme_live.setFixedSize(22, 22)
        self.btn_rhyme_live.setCheckable(True)
        self.btn_rhyme_live.setCursor(Qt.PointingHandCursor)
        self.btn_rhyme_live.setIcon(build_stroke_icon("bolt", "#8E939E", "#FFFFFF", 12))
        self.btn_rhyme_live.setIconSize(QSize(12, 12))
        self.btn_rhyme_live.setToolTip("Live sync: follow the word under the cursor")
        self.btn_rhyme_live.setAccessibleName("Live sync")
        self.btn_rhyme_live.setChecked(self.btn_live_rhyme.isChecked())
        self.btn_rhyme_live.toggled.connect(self.btn_live_rhyme.setChecked)
        self.btn_live_rhyme.toggled.connect(self.btn_rhyme_live.setChecked)
        self.btn_live_rhyme.toggled.connect(self._paint_live_rhyme_icon)
        self._paint_live_rhyme_icon(self.btn_live_rhyme.isChecked())
        bar.addWidget(self.btn_rhyme_live)

        self.btn_rhyme_add = QPushButton()
        self.btn_rhyme_add.setFixedSize(22, 22)
        self.btn_rhyme_add.setCursor(Qt.PointingHandCursor)
        self.btn_rhyme_add.setIcon(build_stroke_icon("plus", "#8E939E", None, 12))
        self.btn_rhyme_add.setIconSize(QSize(12, 12))
        self.btn_rhyme_add.setToolTip("Add slang or a word pack")
        self.btn_rhyme_add.setAccessibleName("Add slang or word pack")
        self.btn_rhyme_add.clicked.connect(lambda _checked=False: self.open_lexicon_manager("slang"))
        bar.addWidget(self.btn_rhyme_add)

        # --- header: micro section label + the inspected word's readout ---
        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(0, 0, 0, 0)
        hdr_row.setSpacing(8)
        lookup_lbl = QLabel("RHYME LOOKUP", objectName="InspectorMicroLabel")
        lookup_font = lookup_lbl.font()
        lookup_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
        lookup_lbl.setFont(lookup_font)
        hdr_row.addWidget(lookup_lbl, 0)

        self.inspected_meta = ElidedLabel("No word selected", Qt.ElideLeft)
        self.inspected_meta.setObjectName("InspectorMicroValue")
        self.inspected_meta.setTextFormat(Qt.PlainText)
        self.inspected_meta.setWordWrap(False)
        self.inspected_meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hdr_row.addWidget(self.inspected_meta, 1)

        self.lbl_rhyme_loading = QLabel("⠋")
        self.lbl_rhyme_loading.setFixedWidth(14)
        self.lbl_rhyme_loading.setAlignment(Qt.AlignCenter)
        self.lbl_rhyme_loading.setStyleSheet(
            "color: #A8A2CE; font-size: 12px; font-weight: 800;"
            " background: transparent; border: none;"
        )
        self.lbl_rhyme_loading.setToolTip("Searching rhymes...")
        self.lbl_rhyme_loading.setVisible(False)
        hdr_row.addWidget(self.lbl_rhyme_loading)
        lay.addLayout(hdr_row)
        lay.addSpacing(8)
        lay.addWidget(search_bar)

        self._rhyme_spin_frames = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
        self._rhyme_spin_idx = 0
        self._rhyme_spin_timer = QTimer(self)
        self._rhyme_spin_timer.setInterval(75)
        self._rhyme_spin_timer.timeout.connect(self._tick_rhyme_spinner)

        # --- flat filter pills with live counts ---
        lay.addSpacing(8)
        # A wrapping row: five pills fit one line on the 240 px rail and fold
        # onto a second line when the rail narrows instead of clipping.
        chip_host = FlowHost()
        chip_row = FlowLayout(chip_host, spacing=2)
        self._rhyme_chip_host = chip_host
        self._rhyme_chip_layout = chip_row
        chip_qss = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 5px;
                color: #8E939E;
                font-size: 10px;
                font-weight: 500;
                padding: 0px 3px;
            }
            QPushButton:hover {
                color: #FFFFFF;
                background-color: #232529;
            }
            QPushButton:checked {
                background-color: #232529;
                color: #FFFFFF;
            }
            QPushButton:focus {
                border: 1px solid #4A4468;
            }
        """
        self._rhyme_chips = {}
        self._rhyme_chip_group = QButtonGroup(self)
        self._rhyme_chip_group.setExclusive(True)
        self._rhyme_chip_labels = {
            "ALL": "All",
            "EN": "EN",
            "BM": "BM",
            "PACKS": "Packs",
            "SLANT": "Slant",
        }
        for key, label in self._rhyme_chip_labels.items():
            chip = QPushButton(f"{label} 0")
            chip.setCheckable(True)
            chip.setChecked(key == "ALL")
            chip.setMinimumWidth(0)
            chip.setFixedHeight(22)
            chip.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
            chip.setCursor(Qt.PointingHandCursor)
            chip.setFocusPolicy(Qt.StrongFocus)
            chip.setStyleSheet(chip_qss)
            chip.setAccessibleName(f"Filter rhymes: {label}")
            chip.clicked.connect(lambda _checked, k=key: self._set_rhyme_filter(k))
            self._rhyme_chip_group.addButton(chip)
            self._rhyme_chips[key] = chip
            chip_row.addWidget(chip)
        lay.addWidget(chip_host)

        # --- dense two-column word grid: the viewer owns every spare pixel ---
        lay.addSpacing(6)
        self.list_rhymes = RhymeGrid()
        self.list_rhymes.setMinimumHeight(RhymeRowDelegate.ROW_HEIGHT * 3)
        self.list_rhymes.setToolTip(
            "Click a rhyme to compare it · Double-click to insert at the cursor"
        )
        self.list_rhymes.setAccessibleName("Rhyme suggestions")
        self.list_rhymes.itemActivated.connect(self.insert_rhyme_into_editor)
        self.list_rhymes.grid_resized.connect(self._on_rhyme_grid_resized)
        lay.addWidget(self.list_rhymes, 1)

        self.rhyme_empty = QLabel("No rhymes yet\nDouble-click a word in the lyrics")
        self.rhyme_empty.setAlignment(Qt.AlignCenter)
        self.rhyme_empty.setWordWrap(True)
        self.rhyme_empty.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.rhyme_empty.setStyleSheet(
            "color: #8E939E; font-size: 11px; font-weight: 500;"
            " background: transparent; border: none;"
        )
        lay.addWidget(self.rhyme_empty, 1)

        # --- pager ---
        lay.addSpacing(8)
        pager = QHBoxLayout()
        pager.setContentsMargins(0, 0, 0, 0)
        pager.setSpacing(4)
        pager_qss = (
            "QPushButton { background: transparent; border: none;"
            " border-radius: 4px; padding: 0px; }"
            "QPushButton:hover { background-color: #1B1C21; }"
            "QPushButton:focus { border: 1px solid #4A4468; }"
        )
        self.btn_rhyme_prev = QPushButton()
        self.btn_rhyme_prev.setFixedSize(22, 20)
        self.btn_rhyme_prev.setCursor(Qt.PointingHandCursor)
        self.btn_rhyme_prev.setStyleSheet(pager_qss)
        self.btn_rhyme_prev.setIcon(build_stroke_icon("chevron_left", "#6E727A", None, 11))
        self.btn_rhyme_prev.setIconSize(QSize(11, 11))
        self.btn_rhyme_prev.setToolTip("Previous page of rhymes")
        self.btn_rhyme_prev.setAccessibleName("Previous page of rhymes")
        self.btn_rhyme_prev.clicked.connect(self._prev_rhyme_page)

        self.lbl_rhyme_page = QLabel("1 / 1", objectName="InspectorMono")
        self.lbl_rhyme_page.setAlignment(Qt.AlignCenter)

        self.btn_rhyme_next = QPushButton()
        self.btn_rhyme_next.setFixedSize(22, 20)
        self.btn_rhyme_next.setCursor(Qt.PointingHandCursor)
        self.btn_rhyme_next.setStyleSheet(pager_qss)
        self.btn_rhyme_next.setIcon(build_stroke_icon("chevron_right", "#6E727A", None, 11))
        self.btn_rhyme_next.setIconSize(QSize(11, 11))
        self.btn_rhyme_next.setToolTip("Next page of rhymes")
        self.btn_rhyme_next.setAccessibleName("Next page of rhymes")
        self.btn_rhyme_next.clicked.connect(self._next_rhyme_page)

        pager.addWidget(self.btn_rhyme_prev)
        pager.addWidget(self.lbl_rhyme_page, 1)
        pager.addWidget(self.btn_rhyme_next)
        lay.addLayout(pager)


        self._rhyme_filter = "ALL"
        self._rhyme_page = 0
        self._rhyme_page_size = self._RHYME_PAGE_SIZE
        self._rhyme_buckets = {"ALL": [], "EN": [], "BM": [], "PACKS": [], "SLANT": []}
        self._last_lookup_word = ""

        self._rhyme_search_timer = QTimer(page)
        self._rhyme_search_timer.setSingleShot(True)
        self._rhyme_search_timer.setInterval(220)
        self._rhyme_search_timer.timeout.connect(self._run_rhyme_search)

        self._refresh_rhyme_list()
        return page

    def build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        analysis_sec = CollapsibleSection("Analysis", expanded=True, compact=True)

        pen_dock = QFrame()
        pen_dock.setObjectName("PenDock")
        pen_layout = QVBoxLayout(pen_dock)
        pen_layout.setContentsMargins(0, 0, 0, 0)
        pen_layout.setSpacing(3)

        # --- MAIN 3-PANE SPLITTER ---
        # The visible seam doubles as the left-rail drag target. The rail host
        # owns the width, so resizing and collapsing share one geometry path.
        self.main_splitter = SidebarSplitter(Qt.Horizontal, "left", self)
        self.main_splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.main_splitter.drag_started.connect(self._on_sidebar_drag_started)
        self.main_splitter.drag_finished.connect(self._on_sidebar_drag_finished)
        self.main_splitter.keyboard_resize.connect(self._on_sidebar_keyboard_resize)

        # ==========================================
        # LEFT PANE — navigation, track explorer
        # ==========================================
        self.left_panel = QFrame()
        self.left_panel.setObjectName("SidePanel")
        self.left_panel.setFixedWidth(self._LEFT_SIDEBAR_WIDTH)
        self.left_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        left_layout = QVBoxLayout(self.left_panel)
        self.left_layout = left_layout
        left_layout.setContentsMargins(
            SIDEBAR_ICON_INSET, 16, SIDEBAR_ICON_INSET, 9
        )
        left_layout.setSpacing(0)

        # The rail host is the splitter child. Its compact state keeps a
        # 58px icon rail visible without changing the centre allocation.
        self.left_slot = SidebarSlot()
        self.left_slot.setMinimumWidth(0)
        self.left_slot.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        left_slot_layout = QHBoxLayout(self.left_slot)
        left_slot_layout.setContentsMargins(0, 0, 0, 0)
        left_slot_layout.setSpacing(0)
        left_slot_layout.addWidget(self.left_panel, 1)

        self.left_strip = SidebarEdgeStrip("left")
        self.left_strip.button.clicked.connect(self._expand_left_sidebar_from_strip)
        self.left_strip.hide()

        self.left_host = QFrame()
        self.left_host.setObjectName("SidebarRailHost")
        self.left_host.setMinimumWidth(SidebarEdgeStrip.WIDTH)
        self.left_host.setMaximumWidth(self._LEFT_SIDEBAR_MAX)
        self.left_host.setFixedWidth(self._LEFT_SIDEBAR_WIDTH)
        left_host_layout = QHBoxLayout(self.left_host)
        left_host_layout.setContentsMargins(0, 0, 0, 0)
        left_host_layout.setSpacing(0)
        left_host_layout.addWidget(self.left_strip)
        left_host_layout.addWidget(self.left_slot, 1)

        nav_group = QButtonGroup(self)
        # Home and Lyrics are independent workspace states. On the editor page
        # neither tab is active, so the group must allow zero checked buttons.
        nav_group.setExclusive(False)

        def _add_nav(text, icon_name, tooltip, slot, checked=False, checkable=None):
            if checkable is None:
                checkable = checked
            btn = QPushButton(text)
            btn.setObjectName("NavBtn")
            btn.setProperty("navIconName", icon_name)
            btn.setProperty("expandedText", text)
            btn.setProperty("expandedToolTip", tooltip)
            btn.setFixedHeight(30)
            btn.setStyleSheet("")
            # Only persistent workspace tabs keep a state; one-shot dialog actions
            # must not clear the active highlight when they return.
            btn.setCheckable(checkable)
            btn.setChecked(checked)
            btn.setAccessibleName(text)
            self._configure_left_sidebar_icon(btn, icon_name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip(tooltip)
            btn.clicked.connect(slot)
            nav_group.addButton(btn)
            if not checked:
                btn.clicked.connect(self._sync_nav_highlight)
            left_layout.addWidget(btn, 0, Qt.AlignLeft)
            left_layout.addSpacing(4)
            return btn

        self.nav_home = _add_nav(
            "Home",
            "home",
            "Home dashboard — greeting, search, recent tracks & scrapbook",
            lambda: self.show_workspace_page("home"),
            True,
        )
        self.nav_lyrics = _add_nav(
            "Lyrics",
            "lyrics",
            "Open the lyric workspace",
            lambda: self.show_workspace_page("lyrics"),
            checkable=True,
        )
        self.nav_analysis = _add_nav(
            "Analysis",
            "analysis",
            "Scores, cadence, syllable density & rhyme chains for the open lyric sheet",
            lambda: self.show_workspace_page("analysis"),
            checkable=True,
        )
        self.nav_tools = _add_nav(
            "Tools",
            "tools",
            "Lexicon add-ons — word lists, slang and rhyme packs",
            lambda: self.show_workspace_page("tools"),
            checkable=True,
        )
        self._left_nav_buttons = (
            self.nav_home,
            self.nav_lyrics,
            self.nav_analysis,
            self.nav_tools,
        )
        left_layout.addSpacing(14)

        self.explorer_divider = QFrame()
        self.explorer_divider.setObjectName("SideDivider")
        self.explorer_divider.setFixedHeight(1)
        left_layout.addWidget(self.explorer_divider)
        left_layout.addSpacing(18)

        explorer_hdr = QHBoxLayout()
        explorer_hdr.setContentsMargins(4, 0, 4, 0)
        explorer_hdr.setSpacing(4)
        self.vault_header_lbl = QLabel("TRACK EXPLORER", objectName="TrackExplorerHeader")
        self.vault_header_lbl.setTextFormat(Qt.PlainText)
        self.vault_header_lbl.setFixedHeight(18)
        explorer_hdr.addWidget(self.vault_header_lbl)
        explorer_hdr.addStretch()
        left_layout.addLayout(explorer_hdr)
        left_layout.addSpacing(8)

        # Pinned to the top of the explorer, like a browser's '+ New tab'
        # button: always reachable while the open tabs scroll beneath it.
        self.btn_new_tab_strip = NewTabStripButton("New Track")
        self.btn_new_tab_strip.clicked.connect(self._new_track_from_tab_strip)
        left_layout.addWidget(
            self.btn_new_tab_strip, 0, Qt.AlignLeft
        )
        left_layout.addSpacing(4)

        self.vault_list = TrackExplorerList()
        self.vault_list.setFrameShape(QFrame.NoFrame)
        self.vault_list.setMinimumHeight(120)
        self.vault_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.vault_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.vault_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.vault_list.setSpacing(0)
        self.vault_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                outline: none;
                padding: 0px;
            }
            QListWidget::item {
                background: transparent;
                border: none;
                border-radius: 8px;
                padding: 0px;
                margin: 1px 0px;
            }
            QListWidget::item:selected {
                background: transparent;
                color: #FFFFFF;
            }
            QListWidget::item:hover {
                background: transparent;
            }
        """)
        self.vault_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.vault_list.customContextMenuRequested.connect(self.show_vault_context_menu)
        self.vault_list.itemClicked.connect(self.open_track_from_vault)
        self.vault_list.itemSelectionChanged.connect(self._refresh_vault_selection)
        self.vault_list.new_track_requested.connect(self._new_track_from_tab_strip)
        left_layout.addWidget(self.vault_list, 1)

        left_layout.addSpacing(14)
        self.sidebar_divider = QFrame()
        self.sidebar_divider.setObjectName("SideDivider")
        self.sidebar_divider.setFixedHeight(1)
        left_layout.addWidget(self.sidebar_divider)
        left_layout.addSpacing(8)

        self.btn_settings = QPushButton("Settings")
        self.btn_settings.setObjectName("NavBtn")
        self.btn_settings.setFixedHeight(30)
        self.btn_settings.setStyleSheet("")
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.setAccessibleName("Settings")
        self._configure_left_sidebar_icon(self.btn_settings, "settings")
        self.btn_settings.setToolTip("Nocturne Studio Settings")
        self.btn_settings.setCheckable(True)
        self.btn_settings.clicked.connect(self.open_studio_settings)
        left_layout.addWidget(self.btn_settings, 0, Qt.AlignLeft)

        left_layout.addSpacing(9)
        self.sidebar_version_badge = QWidget()
        self.sidebar_version_badge.setObjectName("SidebarVersionBadge")
        self.sidebar_version_badge.setFixedHeight(18)
        self.sidebar_version_badge.setStyleSheet("background: transparent;")
        version_row = QHBoxLayout(self.sidebar_version_badge)
        self._sidebar_version_row = version_row
        version_row.setContentsMargins(11, 0, 11, 0)
        version_row.setSpacing(12)

        self.sidebar_version_icon_holder = QWidget()
        self.sidebar_version_icon_holder.setFixedSize(14, 14)
        version_icon_layout = QHBoxLayout(self.sidebar_version_icon_holder)
        version_icon_layout.setContentsMargins(0, 0, 0, 0)
        version_icon_layout.setAlignment(Qt.AlignCenter)

        version_icon = QLabel()
        self.sidebar_version_icon = version_icon
        version_icon.setObjectName("SidebarVersionIcon")
        version_icon.setFixedSize(14, 14)
        version_icon.setAlignment(Qt.AlignCenter)
        version_icon.setPixmap(create_nocturne_icon_pixmap(14))
        version_icon.setStyleSheet("background: transparent; border: none;")
        version_icon.setCursor(Qt.PointingHandCursor)
        version_icon.mousePressEvent = lambda _e: self._open_about_update_dialog()
        version_icon_layout.addWidget(version_icon)
        version_row.addWidget(self.sidebar_version_icon_holder, 0, Qt.AlignVCenter)

        self.sidebar_version_lbl = QLabel(f"v{APP_VERSION}")
        self.sidebar_version_lbl.setObjectName("SidebarVersion")
        self.sidebar_version_lbl.setTextFormat(Qt.PlainText)
        self.sidebar_version_lbl.setStyleSheet(
            "color: #6E727A; font-size: 11px; font-weight: 500; "
            "letter-spacing: 0px; background: transparent; border: none;"
        )
        self.sidebar_version_lbl.setToolTip(f"Nocturne v{APP_VERSION} — click for About & Update")
        self.sidebar_version_lbl.setAccessibleName(f"Nocturne version {APP_VERSION}")
        self.sidebar_version_lbl.setCursor(Qt.PointingHandCursor)
        self.sidebar_version_lbl.mousePressEvent = lambda _e: self._open_about_update_dialog()
        version_row.addWidget(self.sidebar_version_lbl, 0, Qt.AlignVCenter)
        version_row.addStretch(1)
        left_layout.addWidget(self.sidebar_version_badge)


        # Quick Scrapbook — lives on the Home dashboard (see build_home_page below)
        self.stash_editor = QPlainTextEdit()
        self.stash_editor.setMinimumHeight(170)
        self.stash_editor.setPlaceholderText("Drop loose bars, hooks, or slang ideas here...")
        self.stash_editor.textChanged.connect(self.schedule_realtime_vault_update)
        self.stash_editor.setStyleSheet(HOME_SCRAPBOOK_QSS)

        # ==========================================
        # LYRICS ANALYZER (DIALOG LAUNCHER)
        # ==========================================

        # Solid Cadence ring (reference). Detailed scorecard actions live in Tools.
        pen_dock.setFixedHeight(180)
        pen_layout.setContentsMargins(16, 12, 16, 12)
        pen_layout.setSpacing(6)
        pen_layout.addStretch(1)
        self.cadence_label = ClickableLabel("SOLID CADENCE")
        self.cadence_label.setObjectName("PenCaption")
        self.cadence_label.setAlignment(Qt.AlignCenter)
        self.cadence_label.setFixedHeight(18)
        self._cadence_base_font = QFont(self.cadence_label.font())
        self.cadence_label.clicked.connect(self._on_idle_gauge_clicked)
        pen_layout.addWidget(self.cadence_label)

        self.rate_box = QFrame()
        self.rate_box.setObjectName("CadenceBox")
        rate_layout = QVBoxLayout(self.rate_box)
        rate_layout.setContentsMargins(0, 0, 0, 0)
        rate_layout.setSpacing(0)
        rate_layout.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)

        self.sidebar_gauge = RatingRingWidget(size=90)
        self.sidebar_gauge.setFixedSize(90, 90)
        self.sidebar_gauge.clicked.connect(self._on_idle_gauge_clicked)
        rate_layout.addWidget(self.sidebar_gauge, 0, Qt.AlignHCenter)

        self.rate_tier_lbl = QLabel("READY TO SCAN")
        self.rate_tier_lbl.setTextFormat(Qt.PlainText)
        self.rate_tier_lbl.setVisible(False)
        self.mini_multie_lbl = QLabel("Rhyme: —  •  Flow: —")
        self.mini_multie_lbl.setVisible(False)
        self.mini_struct_lbl = QLabel("Structure: —  •  Vocab: —")
        self.mini_struct_lbl.setVisible(False)
        self.mini_near_lbl = QLabel("Near: —")
        self.mini_near_lbl.setVisible(False)
        self.rate_scan_bar = QProgressBar()
        self.rate_scan_bar.setRange(0, 100)
        self.rate_scan_bar.setVisible(False)
        self.btn_rate_now = QPushButton("Rate Lyrics")
        self.btn_rate_now.setVisible(False)
        self.btn_rate_now.clicked.connect(self.trigger_rate_my_lyrics)

        for hidden_widget in (
            self.rate_tier_lbl,
            self.mini_multie_lbl,
            self.mini_struct_lbl,
            self.mini_near_lbl,
            self.rate_scan_bar,
            self.btn_rate_now,
        ):
            hidden_widget.setParent(self.rate_box)
            hidden_widget.setVisible(False)
        pen_layout.addWidget(self.rate_box)
        pen_layout.addStretch(1)

        # ==========================================
        # CENTER PANE
        # ==========================================
        self.center_panel = QFrame()
        self.center_panel.setObjectName("CenterPanel")
        self.center_panel.setMinimumWidth(480)
        center_outer = QVBoxLayout(self.center_panel)
        center_outer.setContentsMargins(0, 0, 0, 0)
        center_outer.setSpacing(0)

        # Two workspace pages stacked in the centre column: the Home dashboard
        # and the lyric workspace. The transport bar sits below both.
        self.center_stack = QStackedWidget()
        self.lyric_page = QWidget()
        self.lyric_page.setObjectName("LyricPage")
        center_layout = QVBoxLayout(self.lyric_page)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)

        # --- COMPACT SINGLE-ROW TRACK HEADER ---
        track_header = QFrame()
        track_header.setObjectName("TrackHeader")
        track_header.setFixedHeight(46)
        header_row = QHBoxLayout(track_header)
        header_row.setContentsMargins(12, 1, 12, 0)
        header_row.setSpacing(0)
        header_row.setAlignment(Qt.AlignVCenter)
        left_slot = QWidget()
        left_slot.setObjectName("HeaderLeftSlot")
        left_slot.setStyleSheet("background: transparent; border: none;")
        left_slot.setFixedSize(312, 28)
        left_slot_lay = QHBoxLayout(left_slot)
        left_slot_lay.setContentsMargins(0, 0, 0, 0)
        left_slot_lay.setSpacing(7)
        left_slot_lay.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        # Minimal typographic control: the slider scales the live lyric body.
        self.font_tag_lbl = QLabel("Aa")
        self.font_tag_lbl.setTextFormat(Qt.PlainText)
        self.font_tag_lbl.setFixedSize(18, 18)
        self.font_tag_lbl.setAlignment(Qt.AlignCenter)
        self.font_tag_lbl.setToolTip("Lyrics font size")
        self.font_tag_lbl.setAccessibleName("Lyrics font size label")
        self.font_tag_lbl.setStyleSheet(
            "background: transparent; color: #8E939E; font-size: 11px; font-weight: 600;"
        )
        left_slot_lay.addWidget(self.font_tag_lbl, 0, Qt.AlignVCenter)

        self.font_slider = QSlider(Qt.Horizontal)
        self.font_slider.setRange(11, 36)
        self.font_slider.setValue(15)
        self.font_slider.setSingleStep(1)
        self.font_slider.setPageStep(2)
        self.font_slider.setFixedSize(88, 18)
        self.font_slider.setCursor(Qt.PointingHandCursor)
        self.font_slider.setToolTip("Lyrics font size (11–36pt)")
        self.font_slider.setAccessibleName("Lyrics font size")
        self.font_slider.setStyleSheet("""
            QSlider { background: transparent; border: none; }
            QSlider::groove:horizontal {
                height: 2px; background: #232529; border: none; border-radius: 1px;
            }
            QSlider::sub-page:horizontal {
                height: 2px; background: #8E939E; border: none; border-radius: 1px;
            }
            QSlider::add-page:horizontal {
                height: 2px; background: #232529; border: none; border-radius: 1px;
            }
            QSlider::handle:horizontal {
                width: 8px; height: 8px; margin: -3px 0;
                background: #B9BBBF; border: none; border-radius: 4px;
            }
            QSlider::handle:horizontal:hover { background: #FFFFFF; }
        """)
        self.font_slider.valueChanged.connect(self.on_font_slider_changed)
        left_slot_lay.addWidget(self.font_slider, 0, Qt.AlignVCenter)

        self.font_size_label = QLabel("15pt")
        self.font_size_label.setFixedSize(32, 18)
        self.font_size_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.font_size_label.setAccessibleName("Lyrics font size value")
        self.font_size_label.setStyleSheet(
            "background: transparent; color: #8E939E; font-family: 'Consolas'; "
            "font-size: 11px; font-weight: 500;"
        )
        left_slot_lay.addWidget(self.font_size_label, 0, Qt.AlignVCenter)
        self.btn_lyric_sync = QPushButton("Sync")
        self.btn_lyric_sync.setCheckable(True)
        self.btn_lyric_sync.setChecked(False)
        self.btn_lyric_sync.setFixedSize(44, 18)
        self.btn_lyric_sync.setCursor(Qt.PointingHandCursor)
        self.btn_lyric_sync.setToolTip("Sync lyrics to playback (Ctrl+Enter stamps silently)")
        self.btn_lyric_sync.setAccessibleName("Lyric playback sync")
        self.btn_lyric_sync.setStyleSheet("""
            QPushButton {
                background: transparent; border: 1px solid #232529;
                color: #7C8088; border-radius: 9px;
                font-size: 9px; font-weight: 700; padding: 0;
            }
            QPushButton:hover { border-color: #5B5478; color: #C9C4E8; }
            QPushButton:checked { background: #232529; border-color: #A8A2CE; color: #C9C4E8; }
        """)
        self.btn_lyric_sync.toggled.connect(self.set_lyric_sync_active)
        left_slot_lay.addWidget(self.btn_lyric_sync, 0, Qt.AlignVCenter)
        self.btn_timecode_editor = QPushButton("Timecode Editor")
        self.btn_timecode_editor.setFixedSize(94, 18)
        self.btn_timecode_editor.setCursor(Qt.PointingHandCursor)
        self.btn_timecode_editor.setToolTip("Open the line-by-line timecode editor")
        self.btn_timecode_editor.setAccessibleName("Open timecode editor")
        self.btn_timecode_editor.setStyleSheet("""
            QPushButton {
                background: transparent; border: 1px solid #232529;
                color: #A8A2CE; border-radius: 9px;
                font-size: 8px; font-weight: 700; padding: 0 3px;
            }
            QPushButton:hover { border-color: #5B5478; color: #C9C4E8; }
        """)
        self.btn_timecode_editor.clicked.connect(self._open_timecode_editor)
        left_slot_lay.addWidget(self.btn_timecode_editor, 0, Qt.AlignVCenter)

        hidden_header = QWidget()
        hidden_header.setVisible(False)
        hidden_header_lay = QHBoxLayout(hidden_header)
        hidden_header_lay.setContentsMargins(0, 0, 0, 0)
        hidden_header_lay.setSpacing(4)
        btn_back_list = QPushButton("My Lyrics")
        btn_back_list.setFixedHeight(26)
        btn_back_list.setToolTip("Back to the lyric project list")
        btn_back_list.clicked.connect(lambda: self.show_workspace_page("lyrics"))
        hidden_header_lay.addWidget(btn_back_list)
        self.eyebrow_lbl = ElidedLabel(f"LYRIC WORKSPACE  •  v{APP_VERSION}")
        self.eyebrow_lbl.setObjectName("Eyebrow")
        hidden_header_lay.addWidget(self.eyebrow_lbl)
        self.stat_rhymes = QLabel("RHYMES: 0")
        self.stat_rhymes.setObjectName("BadgeStat")
        self.stat_rhymes.setFixedHeight(26)
        hidden_header_lay.addWidget(self.stat_rhymes)
        btn_new = QPushButton("New")
        btn_new.setFixedHeight(26)
        btn_new.setToolTip("Create a new track and immediately add it to the Vault")
        btn_new.clicked.connect(self.new_track)
        hidden_header_lay.addWidget(btn_new)
        btn_save = QPushButton("Save Track")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setFixedHeight(26)
        btn_save.clicked.connect(self.save_track)
        hidden_header_lay.addWidget(btn_save)
        left_slot_lay.addWidget(hidden_header)
        header_row.addWidget(left_slot, 0, Qt.AlignVCenter)

        header_row.addStretch(1)

        center_slot = QWidget()
        center_slot.setObjectName("TrackTitleCol")
        center_slot.setStyleSheet("background: transparent; border: none;")
        center_slot.setFixedSize(216, 28)
        center_slot_lay = QHBoxLayout(center_slot)
        center_slot_lay.setContentsMargins(0, 0, 0, 0)
        center_slot_lay.setSpacing(0)
        center_slot_lay.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        center_slot_lay.addStretch(1)

        title_group = QWidget(center_slot)
        title_group.setStyleSheet("background: transparent; border: none;")
        title_group.setFixedSize(208, 28)
        title_group_lay = QHBoxLayout(title_group)
        title_group_lay.setContentsMargins(0, 0, 0, 0)
        title_group_lay.setSpacing(9)
        title_group_lay.setAlignment(Qt.AlignVCenter)

        self.speaker_icon_lbl = QLabel()
        self.speaker_icon_lbl.setPixmap(build_stroke_icon("wave", "#8E939E", size=16).pixmap(16, 16))
        self.speaker_icon_lbl.setFixedSize(16, 22)
        self.speaker_icon_lbl.setAlignment(Qt.AlignCenter)
        self.speaker_icon_lbl.setStyleSheet(
            "background: transparent; border: none; padding: 0px; margin: 0px;"
        )
        self.speaker_icon_lbl.setToolTip("Beat is audible")
        title_group_lay.addWidget(self.speaker_icon_lbl, 0, Qt.AlignVCenter)

        self.track_title_input = QLineEdit()
        self.track_title_input.setObjectName("TrackTitleInput")
        self.track_title_input.setPlaceholderText("Track Title...")
        self.track_title_input.setFixedWidth(183)
        self.track_title_input.setFixedHeight(22)
        self.track_title_input.setAlignment(Qt.AlignHCenter)
        self.track_title_input.textChanged.connect(self.schedule_realtime_vault_update)
        self.track_title_input.textChanged.connect(lambda _txt: self.setWindowTitle("nocturne"))
        title_group_lay.addWidget(self.track_title_input, 0, Qt.AlignVCenter)

        center_slot_lay.addWidget(title_group, 0, Qt.AlignVCenter)
        center_slot_lay.addStretch(1)
        header_row.addWidget(center_slot, 0, Qt.AlignVCenter)

        header_row.addStretch(1)
        right_slot = QWidget()
        right_slot.setObjectName("HeaderRightSlot")
        right_slot.setStyleSheet("background: transparent; border: none;")
        # Match the left slot so the title stays centered while controls remain
        # flush to the far right.
        right_slot.setFixedSize(312, 28)
        right_slot_lay = QHBoxLayout(right_slot)
        right_slot_lay.setContentsMargins(0, 0, 0, 0)
        right_slot_lay.setSpacing(7)
        right_slot_lay.addStretch(1)
        self.btn_header_preview = TransportIconButton(
            "fullscreen", 16, base_color="#8E939E", hover_color="#FFFFFF", parent=right_slot
        )
        self.btn_header_preview.setObjectName("IconBtn")
        self.btn_header_preview.setFixedSize(28, 28)
        self.btn_header_preview.setToolTip("Full Screen Lyric Preview")
        self.btn_header_preview.setAccessibleName("Full screen lyric preview")
        self.btn_header_preview.clicked.connect(self.open_fullscreen_lyric_preview)
        right_slot_lay.addWidget(self.btn_header_preview, 0, Qt.AlignVCenter)
        self.btn_close_track = TransportIconButton(
            "close", 16, base_color="#8E939E", hover_color="#FFFFFF", parent=right_slot
        )
        self.btn_close_track.setObjectName("IconBtn")
        self.btn_close_track.setFixedSize(28, 28)
        self.btn_close_track.setToolTip(
            "Close the active track and return to Home (Esc / Ctrl+W)"
        )
        self.btn_close_track.setAccessibleName("Close Track")
        self.btn_close_track.setEnabled(False)
        self.btn_close_track.clicked.connect(self.close_track)
        right_slot_lay.addWidget(self.btn_close_track, 0, Qt.AlignVCenter)
        header_row.addWidget(right_slot, 0, Qt.AlignVCenter)

        # Hidden compatibility label: section context now lives in the lyric
        # canvas, while this label keeps existing state/reset logic intact.
        self.lbl_section_marker = QLabel("", track_header)
        self.lbl_section_marker.setObjectName("SectionMarker")
        self.lbl_section_marker.setAlignment(Qt.AlignHCenter)
        self.lbl_section_marker.setTextFormat(Qt.PlainText)
        self.lbl_section_marker.setVisible(False)
        center_layout.addWidget(track_header)

        # Hidden legacy strip keeps every existing control alive; the lyrics font
        # control now lives in the visible header above this strip.
        self.editor_tool_holder = QWidget(self.lyric_page)
        self.editor_tool_holder.setVisible(False)
        editor_toolbar = QHBoxLayout(self.editor_tool_holder)
        editor_toolbar.setContentsMargins(10, 0, 10, 0)
        editor_toolbar.setSpacing(8)

        self.rhyme_badge = QLabel("Rhymes:")
        self.rhyme_badge.setCursor(Qt.PointingHandCursor)
        self.rhyme_badge.setToolTip("Click to clear Solo rhyme filter")
        self.rhyme_badge.setStyleSheet("color: #8E939E; font-size: 11px; font-weight: 600;")
        self.rhyme_badge.mousePressEvent = lambda _e: self.toggle_rhyme_solo(None)
        editor_toolbar.addWidget(self.rhyme_badge)

        self.rhyme_badge.setVisible(False)
        self.solo_rhyme_group = None
        self.rhyme_dots = []

        self.btn_clean_lyrics = QPushButton("Clean Up")
        self.btn_clean_lyrics.setObjectName("CleanLyricsBtn")
        self.btn_clean_lyrics.setFixedHeight(24)
        self.btn_clean_lyrics.setCursor(Qt.PointingHandCursor)
        self.btn_clean_lyrics.setToolTip("Clean Up Lyrics — fix capitals, punctuation & song structure (Ctrl+Shift+L)")
        self.btn_clean_lyrics.clicked.connect(self.open_lyric_cleanup_dialog)
        editor_toolbar.addWidget(self.btn_clean_lyrics)

        self.cleanup_shortcut = QShortcut(QKeySequence("Ctrl+Shift+L"), self)
        self.cleanup_shortcut.activated.connect(self.open_lyric_cleanup_dialog)

        for idx, (bg_hex, _fg_hex) in enumerate(RHYME_PALETTE):
            _c = QColor(bg_hex)
            vivid_color = QColor.fromHsl(
                max(0, _c.hslHue()), min(255, _c.hslSaturation() + 30), min(185, _c.lightness() + 60)
            ).name()

            dot = RhymeDot(idx, vivid_color)
            dot.setVisible(False)
            dot.solo_toggled.connect(self.toggle_rhyme_solo)
            dot.jump_requested.connect(self.jump_to_rhyme_group)
            editor_toolbar.addWidget(dot)
            self.rhyme_dots.append(dot)

        editor_toolbar.addStretch()

        self.save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        self.save_shortcut.activated.connect(self.save_track)
        self.new_shortcut = QShortcut(QKeySequence("Ctrl+N"), self)
        self.new_shortcut.activated.connect(self.new_track)

        self.find_bar_widget = QWidget()
        self.find_bar_widget.setStyleSheet("background: transparent;")
        self.find_bar_widget.setVisible(False)
        find_bar = QHBoxLayout(self.find_bar_widget)
        find_bar.setContentsMargins(10, 2, 10, 2)
        self.lyric_search_input = QLineEdit()
        self.lyric_search_input.setPlaceholderText("Search in current lyrics (Ctrl+F)...")
        self.lyric_search_input.setFixedHeight(30)
        self.lyric_search_input.textChanged.connect(self.perform_lyric_search)
        self.lyric_search_input.returnPressed.connect(self.next_search_match)
        find_bar.addWidget(self.lyric_search_input)

        self.search_count_lbl = QLabel("0 / 0")
        self.search_count_lbl.setStyleSheet("color: #8E939E; font-family: 'Consolas', 'Cascadia Mono', monospace; font-size: 11px; font-weight: 600; padding: 0 4px;")
        find_bar.addWidget(self.search_count_lbl)

        btn_prev_match = QPushButton("▲")
        btn_prev_match.setFixedSize(30, 30)
        btn_prev_match.setToolTip("Previous Match")
        btn_prev_match.clicked.connect(self.prev_search_match)
        find_bar.addWidget(btn_prev_match)

        btn_next_match = QPushButton("▼")
        btn_next_match.setFixedSize(30, 30)
        btn_next_match.setToolTip("Next Match")
        btn_next_match.clicked.connect(self.next_search_match)
        find_bar.addWidget(btn_next_match)

        btn_clear_search = QPushButton("✕")
        btn_clear_search.setFixedSize(30, 30)
        btn_clear_search.setToolTip("Close Search (Esc)")
        btn_clear_search.clicked.connect(self.clear_lyric_search)
        find_bar.addWidget(btn_clear_search)

        center_layout.addWidget(self.find_bar_widget)

        self.lyric_editor = LyricEditor(
            on_word_selected_callback=self.lookup_rhyme_word,
            on_analysis_updated_callback=self.update_stats_badges,
            on_quick_add_slang_callback=self.quick_add_slang_word,
            on_cursor_word_changed_callback=self.on_editor_cursor_word_changed,
            on_timestamp_clicked_callback=self.jump_to_beat_timestamp_ms,
            on_set_pronunciation_callback=self.set_word_pronunciation,
        )
        self.lyric_editor._main_window_ref = self
        self.lyric_editor.on_sync_line_step = self.step_synced_lyric_line
        self.lyric_editor.on_sync_line_clicked = self.jump_to_beat_timestamp_ms
        self.lyric_editor.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.lyric_editor.textChanged.connect(self._on_lyric_text_changed)
        self.lyric_editor.textChanged.connect(lambda: self.perform_lyric_search(self.lyric_search_input.text(), auto_jump=False))
        self.lyric_editor.textChanged.connect(self.schedule_realtime_vault_update)
        self.lyric_editor.textChanged.connect(self._update_close_track_action_state)
        self.lyric_editor.textChanged.connect(self._sync_idle_state)
        self.lyric_editor.textChanged.connect(self._update_overview_counts)
        self.lyric_editor.solo_changed.connect(self._on_editor_solo_changed)
        center_layout.addWidget(self.lyric_editor)
        self.lyric_editor.cursorPositionChanged.connect(self._update_section_marker)
        self.lyric_editor.textChanged.connect(self._update_section_marker)
        self._update_section_marker()

        # ==========================================
        # WORKSPACE STACK: Home / project list / editor
        # ==========================================
        self._build_lyrics_list_page()
        self._build_home_page()
        self.center_stack.addWidget(self.home_page)
        self.center_stack.addWidget(self.lyric_list_page)
        self.center_stack.addWidget(self.lyric_page)
        self._build_analysis_page()
        self.center_stack.addWidget(self.analysis_page)
        self._build_tools_page()
        self.center_stack.addWidget(self.tools_page)

        page_host = QWidget()
        page_host.setObjectName("WorkspacePageHost")
        # Scope the transparency to the host itself. An unqualified rule here
        # cascades into every page child and suppresses their card surfaces.
        page_host.setStyleSheet("QWidget#WorkspacePageHost { background: transparent; }")
        page_layout = QGridLayout(page_host)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)
        page_layout.addWidget(self.center_stack, 0, 0)
        center_outer.addWidget(page_host, 1)
        self.center_stack.setCurrentWidget(self.home_page)
        self.refresh_home_recent()
        self.refresh_lyric_list()

        # ==========================================
        # BOTTOM AUDIO PLAYER (spans centre + right panes)
        # ==========================================
        transport_bar = QFrame()
        transport_bar.setObjectName("TransportBar")
        transport_bar.setFixedHeight(58)
        self.transport_bar = transport_bar
        transport_layout = QHBoxLayout(transport_bar)
        transport_layout.setContentsMargins(20, 0, 20, 0)
        transport_layout.setSpacing(18)

        # Left transport: skip back, play/pause, skip forward.
        left_group = QWidget()
        left_group.setObjectName("TransportLeft")
        left_group.setStyleSheet("background: transparent; border: none;")
        left_group.setFixedWidth(96)
        left_lay = QHBoxLayout(left_group)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(8)

        self.btn_player_prev = TransportIconButton("prev", 14)
        self.btn_player_prev.setFixedSize(24, 32)
        self.btn_player_prev.setToolTip("Restart beat (jump to 00:00)")
        self.btn_player_prev.setAccessibleName("Restart beat")
        self.btn_player_prev.clicked.connect(self.player_seek_prev)
        left_lay.addWidget(self.btn_player_prev, 0, Qt.AlignVCenter)

        self.btn_play_beat = QPushButton()
        self.btn_play_beat.setObjectName("PlayBtn")
        self.btn_play_beat.setFixedSize(32, 32)
        self.btn_play_beat.setCursor(Qt.PointingHandCursor)
        self.btn_play_beat.setToolTip("Play / Pause the beat")
        self.btn_play_beat.setAccessibleName("Play or pause the beat")
        self.btn_play_beat.clicked.connect(self.toggle_beat_playback)
        left_lay.addWidget(self.btn_play_beat, 0, Qt.AlignVCenter)

        self.btn_player_next = TransportIconButton("next", 14)
        self.btn_player_next.setFixedSize(24, 32)
        self.btn_player_next.setToolTip("Next marker (or end of beat)")
        self.btn_player_next.setAccessibleName("Next marker")
        self.btn_player_next.clicked.connect(self.player_seek_next)
        left_lay.addWidget(self.btn_player_next, 0, Qt.AlignVCenter)
        transport_layout.addWidget(left_group, 0, Qt.AlignVCenter)

        # Centre: borderless metadata stack + full-width waveform.
        self.player_card = QWidget()
        self.player_card.setObjectName("PlayerCenter")
        self.player_card.setStyleSheet("background: transparent; border: none;")
        self.player_card.setMinimumWidth(280)
        card_lay = QHBoxLayout(self.player_card)
        card_lay.setContentsMargins(0, 0, 0, 0)
        card_lay.setSpacing(14)

        player_meta = QWidget()
        player_meta.setObjectName("PlayerMeta")
        player_meta.setStyleSheet("background: transparent; border: none;")
        player_meta.setFixedWidth(160)
        player_meta.setFixedHeight(40)
        meta_lay = QVBoxLayout(player_meta)
        meta_lay.setContentsMargins(0, 0, 0, 0)
        meta_lay.setSpacing(0)
        self.player_track_lbl = PlayerAudioLabel("No audio file. Load here.")
        self.player_track_lbl.setObjectName("PlayerTitle")
        self.player_track_lbl.setStyleSheet("background: transparent; border: none;")
        self.player_track_lbl.setFixedHeight(24)
        self.player_track_lbl.setToolTip("Load a WAV, MP3 or FLAC beat")
        self.player_track_lbl.set_clickable(True)
        self.player_track_lbl.clicked.connect(self._on_player_audio_label_clicked)

        self.btn_unload_beat = TransportIconButton(
            "close", 10, base_color="#6E727A", hover_color="#FFFFFF"
        )
        self.btn_unload_beat.setFixedSize(24, 24)
        self.btn_unload_beat.setToolTip("Unload beat")
        self.btn_unload_beat.setAccessibleName("Unload beat")
        self.btn_unload_beat.clicked.connect(self.unload_beat)
        self.btn_unload_beat.hide()

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(4)
        title_row.addWidget(self.player_track_lbl, 1)

        self.btn_pin_from_title = TransportIconButton(
            "pin", 12, base_color="#6E727A", hover_color="#A8A2CE"
        )
        self.btn_pin_from_title.setFixedSize(24, 24)
        self.btn_pin_from_title.setToolTip("Pin a marker at the playhead (M or Ctrl+M)")
        self.btn_pin_from_title.setAccessibleName("Pin a marker at the playhead")
        self.btn_pin_from_title.setVisible(False)
        self.btn_pin_from_title.clicked.connect(self.add_marker_at_current_time)
        title_row.addWidget(self.btn_pin_from_title, 0, Qt.AlignVCenter)

        title_row.addWidget(self.btn_unload_beat, 0, Qt.AlignVCenter)
        meta_lay.addLayout(title_row)

        self.lbl_beat_time = QLabel("00:00 / 00:00")
        self.lbl_beat_time.setObjectName("PlayerTime")
        self.lbl_beat_time.setStyleSheet("background: transparent; border: none;")
        self.lbl_beat_time.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lbl_beat_time.setFixedHeight(16)
        meta_lay.addWidget(self.lbl_beat_time)
        card_lay.addWidget(player_meta, 0, Qt.AlignVCenter)

        self.beat_seekbar = BeatSeekBar()
        self.beat_seekbar.scrub_started.connect(self._on_seek_scrub_started)
        self.beat_seekbar.seek_requested.connect(self._on_seek_requested)
        self.beat_seekbar.scrub_finished.connect(self._on_seek_scrub_finished)
        self.beat_seekbar.playback_toggle_requested.connect(self.toggle_beat_playback)
        self.beat_seekbar.drop_pin_requested.connect(self.add_marker_at_ms)
        self.beat_seekbar.marker_activated.connect(self._on_waveform_marker_activated)
        self.beat_seekbar.marker_context_requested.connect(self._show_waveform_marker_context_menu)
        self.beat_seekbar.setMinimumWidth(120)
        self.beat_seekbar.setFixedHeight(28)
        self.beat_seekbar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card_lay.addWidget(self.beat_seekbar, 1, Qt.AlignVCenter)
        transport_layout.addWidget(self.player_card, 1)

        # Right: mute, thin volume track, repeat.
        right_group = QWidget()
        right_group.setObjectName("TransportRight")
        right_group.setStyleSheet("background: transparent; border: none;")
        right_group.setFixedWidth(142)
        right_lay = QHBoxLayout(right_group)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(0)

        self.btn_volume_icon = TransportIconButton("volume", 14)
        self.btn_volume_icon.setToolTip("Mute or unmute output")
        self.btn_volume_icon.setAccessibleName("Mute output")
        self.btn_volume_icon.clicked.connect(self._toggle_audio_mute)
        right_lay.addWidget(self.btn_volume_icon, 0, Qt.AlignVCenter)
        right_lay.addSpacing(8)

        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(80)
        self.vol_slider.setFixedSize(72, 18)
        self.vol_slider.setToolTip("Output volume")
        self.vol_slider.setAccessibleName("Output volume")
        self.vol_slider.setStyleSheet("""
            QSlider {
                background: transparent;
                border: none;
            }
            QSlider::groove:horizontal {
                height: 2px;
                background: #34363D;
                border: none;
                border-radius: 1px;
            }
            QSlider::sub-page:horizontal {
                height: 2px;
                background: #34363D;
                border: none;
                border-radius: 1px;
            }
            QSlider::add-page:horizontal {
                height: 2px;
                background: #34363D;
                border: none;
                border-radius: 1px;
            }
            QSlider::handle:horizontal {
                width: 6px;
                height: 6px;
                margin: -2px 0;
                background: #E4E5E7;
                border: none;
                border-radius: 3px;
            }
            QSlider::handle:horizontal:hover {
                background: #FFFFFF;
            }
        """)
        self.vol_slider.valueChanged.connect(lambda v: self.audio_output.setVolume(v / 100.0))
        right_lay.addWidget(self.vol_slider, 0, Qt.AlignVCenter)
        right_lay.addSpacing(14)

        self.btn_loop = TransportIconButton("repeat", 14, base_color="#50545C")
        self.btn_loop.setCheckable(True)
        self.btn_loop.setChecked(True)
        self.btn_loop.setToolTip("Repeat: ON")
        self.btn_loop.setAccessibleName("Repeat beat")
        self.btn_loop.clicked.connect(self.toggle_loop)
        right_lay.addWidget(self.btn_loop, 0, Qt.AlignVCenter)
        transport_layout.addWidget(right_group, 0, Qt.AlignVCenter)

        self._update_play_button_state()
        self._update_loop_button_state()
        self._sync_audio_mute_ui()

        # ==========================================
        # RIGHT PANE
        # ==========================================
        self.right_panel = QFrame()
        self.right_panel.setObjectName("InspectorPanel")
        self.right_panel.setMinimumWidth(0)
        self.right_panel.setMaximumWidth(16777215)
        self.right_panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # The host keeps the inspector's geometry stable while swapping to the
        # collapsed edge strip; the splitter seam is the only divider.
        self.right_slot = SidebarSlot()
        self.right_slot.setMinimumWidth(0)
        self.right_slot.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        right_slot_layout = QHBoxLayout(self.right_slot)
        right_slot_layout.setContentsMargins(0, 0, 0, 0)
        right_slot_layout.setSpacing(0)
        right_slot_layout.addWidget(self.right_panel, 1)

        self.right_strip = SidebarEdgeStrip("right")
        self.right_strip.button.clicked.connect(self._expand_right_sidebar_from_strip)
        self.right_strip.hide()

        self.right_host = QFrame()
        self.right_host.setObjectName("SidebarRailHost")
        self.right_host.setMinimumWidth(SidebarEdgeStrip.WIDTH)
        self.right_host.setMaximumWidth(360)
        self.right_host.setFixedWidth(240)
        right_host_layout = QHBoxLayout(self.right_host)
        right_host_layout.setContentsMargins(0, 0, 0, 0)
        right_host_layout.setSpacing(0)
        right_host_layout.addWidget(self.right_slot, 1)
        right_host_layout.addWidget(self.right_strip)
        right_outer = QVBoxLayout(self.right_panel)
        right_outer.setContentsMargins(0, 0, 0, 0)
        right_outer.setSpacing(0)
        right_scroll = QScrollArea()
        right_scroll.setObjectName("SideScroll")
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        right_body = QWidget()
        right_body.setObjectName("RightScrollBody")
        right_layout = QVBoxLayout(right_body)
        right_layout.setContentsMargins(16, 10, 16, 10)
        right_layout.setSpacing(0)
        right_scroll.setWidget(right_body)
        self.right_scroll = right_scroll

        # Segmented Inspector | Rhyme switcher pinned to the top of the rail.
        self.right_tabs = RightSidebarTabs()
        tabs_holder = QWidget()
        tabs_holder.setObjectName("RightTabsHolder")
        tabs_lay = QVBoxLayout(tabs_holder)
        tabs_lay.setContentsMargins(16, 12, 16, 6)
        tabs_lay.setSpacing(0)
        tabs_lay.addWidget(self.right_tabs)
        right_outer.addWidget(tabs_holder, 0)

        self.inspector_stack = QStackedWidget()
        self.default_inspector = QWidget()
        default_lay = QVBoxLayout(self.default_inspector)
        default_lay.setContentsMargins(0, 0, 0, 0)
        default_lay.setSpacing(0)
        default_lay.addWidget(right_scroll, 1)
        self.inspector_stack.addWidget(self.default_inspector)
        right_outer.addWidget(self.inspector_stack, 1)

        self._build_lyrics_inspector_block()

        # Rhyme tab: compact lookup on top, integrated checker at the bottom.
        self.rhyme_workspace = self._build_rhyme_workspace()
        right_outer.addWidget(self.rhyme_workspace, 1)
        self.rhyme_workspace.setVisible(False)
        self.right_tabs.tab_changed.connect(self._on_right_tab_changed)

        # --- EDITOR QUICK TOOLS ---
        t = get_obsidian_palette()
        self.tools_box = QFrame()
        self.tools_box.setStyleSheet(f"""
            QFrame {{
                background-color: {t["bg_surface"]};
                border: 1px solid {t["border"]};
                border-radius: 8px;
            }}
        """)
        tools_layout = QVBoxLayout(self.tools_box)
        tools_layout.setContentsMargins(10, 10, 10, 10)
        tools_layout.setSpacing(7)

        tool_toggle_qss = f"""
            QPushButton {{
                background-color: {t["bg_base"]};
                border: 1px solid {t["border"]};
                color: #8E939E;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 700;
                text-align: left;
            }}
            QPushButton:hover {{
                border-color: {t["accent"]};
                color: #FFFFFF;
            }}
            QPushButton:checked {{
                background-color: {t["accent_soft"]};
                border-color: {t["accent"]};
                color: #FFFFFF;
            }}
        """

        self.btn_toggle_bar_counts = QPushButton("Syllables: ON")
        self.btn_toggle_bar_counts.setCheckable(True)
        self.btn_toggle_bar_counts.setChecked(True)
        self.btn_toggle_bar_counts.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_bar_counts.setStyleSheet(tool_toggle_qss)
        self.btn_toggle_bar_counts.toggled.connect(self._on_toggle_bar_counts)
        tools_layout.addWidget(self.btn_toggle_bar_counts)

        self.btn_toggle_rhyme_hl = QPushButton("Rhyme Highlight: ON")
        self.btn_toggle_rhyme_hl.setCheckable(True)
        self.btn_toggle_rhyme_hl.setChecked(True)
        self.btn_toggle_rhyme_hl.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_rhyme_hl.setStyleSheet(tool_toggle_qss)
        self.btn_toggle_rhyme_hl.toggled.connect(self._on_toggle_rhyme_highlighting)
        tools_layout.addWidget(self.btn_toggle_rhyme_hl)

        self.btn_fullscreen_preview = QPushButton("Full Screen Lyric Preview")
        self.btn_fullscreen_preview.setCursor(Qt.PointingHandCursor)
        self.btn_fullscreen_preview.setStyleSheet(f"""
            QPushButton {{
                background-color: {t["accent_soft"]};
                border: 1px solid {t["accent_border"]};
                color: #FFFFFF;
                border-radius: 6px;
                padding: 7px 10px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {t["accent"]};
                border-color: {t["accent_hover"]};
                color: #FFFFFF;
            }}
        """)
        self.btn_fullscreen_preview.clicked.connect(self.open_fullscreen_lyric_preview)
        tools_layout.addWidget(self.btn_fullscreen_preview)

        self.tools_box.setVisible(False)

        # --- ANALYSIS: four quiet reference rows ---
        def _analysis_row(text: str, dot_hex: str, switch: ReferenceToggle, icon_name: str = "wave"):
            row = QWidget()
            row.setObjectName("AnalysisRow")
            row.setFixedHeight(30)
            row_lay = QHBoxLayout(row)
            row_lay.setContentsMargins(0, 0, 10, 0)
            row_lay.setSpacing(0)
            # 10 + 6 + 10 px puts the dot on the fixed 16 px glyph lane and every
            # label on the shared 42 px column. Spacers (not a container widget)
            # keep the lane transparent: a bare child QWidget would be styled
            # with the window colour and paint a visible box behind the dots.
            row_lay.addSpacing(10)
            dot = QLabel()
            dot.setFixedSize(6, 6)
            dot.setStyleSheet(f"background: {dot_hex}; border: none; border-radius: 3px;")
            row_lay.addWidget(dot, 0, Qt.AlignVCenter)
            row_lay.addSpacing(10)
            name = QLabel(text)
            name.setObjectName("AnalysisName")
            row_lay.addWidget(name, 1)
            row_lay.addWidget(switch)
            analysis_sec.addWidget(row)
            return switch

        def _bind_switch(switch: ReferenceToggle, legacy: QPushButton):
            switch.toggled.connect(legacy.setChecked)
            legacy.toggled.connect(switch.setChecked)

        self.sw_syllables = ReferenceToggle(self.btn_toggle_bar_counts.isChecked())
        self.sw_syllables.setAccessibleName("Toggle syllable gutter")
        _bind_switch(self.sw_syllables, self.btn_toggle_bar_counts)
        _analysis_row("Syllables", "#8E939E", self.sw_syllables, "speaker")

        self.sw_stemp = ReferenceToggle(
            str(self.studio_settings.get("rhyme_granularity", "syllable")).lower() == "word"
        )
        self.sw_stemp.setAccessibleName("Toggle stem or word rhyme matching")
        self.sw_stemp.toggled.connect(self._on_stemp_toggled)
        _analysis_row("Stemp", "#A8A2CE", self.sw_stemp, "repeat")

        self.sw_rhyme_hl = ReferenceToggle(self.btn_toggle_rhyme_hl.isChecked())
        self.sw_rhyme_hl.setAccessibleName("Toggle rhyme highlighting")
        _bind_switch(self.sw_rhyme_hl, self.btn_toggle_rhyme_hl)
        _analysis_row("Rhyme Highlight", "#A8A2CE", self.sw_rhyme_hl, "wave")

        self.sw_status = ReferenceToggle(self.btn_live_rhyme.isChecked())
        self.sw_status.setAccessibleName("Toggle live rhyme status")
        _bind_switch(self.sw_status, self.btn_live_rhyme)
        _analysis_row("Status", "#A8A2CE", self.sw_status, "analysis")
        if hasattr(self, "rhyme_badge"):
            self.rhyme_badge.setVisible(False)

        # --- TOOLS: independent action rows only ---
        self.tools_sec = CollapsibleSection("Tools", expanded=True, compact=True)

        def _tool_action(text: str, icon_name: str, slot):
            btn = ToolRowButton(text, icon_name)
            btn.clicked.connect(slot)
            self.tools_sec.addWidget(btn)
            return btn

        self.btn_tool_import = _tool_action("Import Text", "import", self._import_text_file)
        self.btn_tool_export = _tool_action("Export Lyrics", "export", self._export_current_lyrics)
        self.btn_tool_clean = _tool_action("Clean Up", "clean", self.open_lyric_cleanup_dialog)

        # --- STATUS: independent section, never Tools actions ---
        self.status_sec = CollapsibleSection("Status", expanded=False, compact=True)
        self.status_sec.addWidget(self.status_controls)
        self.status_sec.addWidget(self.status_stack)

        # Expanding or collapsing a bottom section keeps its header in view.
        self.status_sec.toggle_btn.toggled.connect(
            lambda _expanded: self._reveal_inspector_section(self.status_sec)
        )
        self.status_sec.toggle_btn.toggled.connect(
            lambda expanded: expanded and self._sync_status_empty_state()
        )

        def _hairline():
            line = QFrame()
            line.setObjectName("InspectorDivider")
            line.setFixedHeight(1)
            return line

        right_layout.addWidget(analysis_sec)
        right_layout.addSpacing(12)
        right_layout.addWidget(_hairline())
        right_layout.addSpacing(12)
        right_layout.addWidget(self.tools_sec)
        right_layout.addSpacing(12)
        right_layout.addWidget(_hairline())
        right_layout.addSpacing(12)
        right_layout.addWidget(self.status_sec)
        right_layout.addStretch(1)

        # The Solid Cadence cell keeps the rail's single inset hairline above it.
        pen_divider_holder = QWidget()
        pen_divider_lay = QVBoxLayout(pen_divider_holder)
        pen_divider_lay.setContentsMargins(16, 0, 16, 0)
        pen_divider_lay.setSpacing(0)
        pen_divider_lay.addWidget(_hairline())
        default_lay.addWidget(pen_divider_holder)
        default_lay.addWidget(pen_dock)
        # Needs btn_live_rhyme, so it is built after the default inspector.
        self.analysis_inspector = self._build_analysis_inspector()
        self.inspector_stack.addWidget(self.analysis_inspector)
        self.center_stack.currentChanged.connect(self._on_workspace_changed)

        # Centre + right panes share a column that also hosts the bottom player
        # (the player spans both columns, like the reference transport bar).
        self.inner_splitter = SidebarSplitter(Qt.Horizontal, "right", self)
        self.inner_splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.inner_splitter.drag_started.connect(self._on_sidebar_drag_started)
        self.inner_splitter.drag_finished.connect(self._on_sidebar_drag_finished)
        self.inner_splitter.keyboard_resize.connect(self._on_sidebar_keyboard_resize)
        self.inner_splitter.addWidget(self.center_panel)
        self.inner_splitter.addWidget(self.right_host)
        self.inner_splitter.setStretchFactor(0, 1)
        self.inner_splitter.setStretchFactor(1, 0)
        self.inner_splitter.setSizes([900, 240])

        content_col = QFrame()
        content_col.setObjectName("ContentCol")
        content_lay = QVBoxLayout(content_col)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(0)
        content_lay.addWidget(self.inner_splitter, 1)

        self.main_splitter.addWidget(self.left_host)
        self.main_splitter.addWidget(content_col)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([220, 1140])

        workspace_row = QHBoxLayout()
        workspace_row.setContentsMargins(0, 0, 0, 0)
        workspace_row.setSpacing(0)
        workspace_row.addWidget(self.main_splitter, 1)

        root_layout.addLayout(workspace_row, 1)
        root_layout.addWidget(transport_bar)
        self._build_sidebar_center_toggles()

        # Build the chrome last so keyboard focus starts in the workspace and
        # Tab reaches the window controls after the content. Inserting it at
        # index 0 still paints it as the top bar.
        self.btn_profile_cfg = QPushButton()
        self.btn_profile_cfg.setObjectName("AvatarBtn")
        self.btn_profile_cfg.setFixedSize(22, 22)
        self.btn_profile_cfg.setIcon(
            QIcon(build_rounded_avatar_pixmap(self.profile_dir, self.profile_name, 22, 7))
        )
        self.btn_profile_cfg.setIconSize(QSize(22, 22))
        self.btn_profile_cfg.setToolTip(
            f"Nocturne v{APP_VERSION} • Profile: {self.profile_name} — click to edit, right-click to switch"
        )
        self.btn_profile_cfg.setAccessibleName("Active profile switcher")
        self.btn_profile_cfg.setCursor(Qt.PointingHandCursor)
        self.btn_profile_cfg.setContextMenuPolicy(Qt.CustomContextMenu)
        self.btn_profile_cfg.customContextMenuRequested.connect(self._show_profile_menu)
        self.btn_profile_cfg.clicked.connect(self.open_profile_picker)

        self.window_chrome = NocturneWindowChrome(self)
        self.window_chrome.add_action_widget(self.btn_profile_cfg)
        # Keep the tab chain on the visual order: the profile identity, then
        # the window controls.
        QWidget.setTabOrder(
            self.btn_profile_cfg, self.window_chrome.btn_minimize
        )
        QWidget.setTabOrder(
            self.window_chrome.btn_minimize, self.window_chrome.btn_maximize
        )
        QWidget.setTabOrder(
            self.window_chrome.btn_maximize, self.window_chrome.btn_close
        )
        root_layout.insertWidget(0, self.window_chrome)
        # Normalise the initial rail layout (labels, version badge, new-track
        # row) before the first paint; restoring a collapsed rail re-applies it.
        self._apply_left_sidebar_morph(
            0.0 if self._left_sidebar_compact else 1.0
        )

    def _update_section_marker(self):
        """Show the nearest [SECTION] tag above the cursor in the track header."""
        if not hasattr(self, "lbl_section_marker"):
            return
        marker = ""
        block = self.lyric_editor.textCursor().block()
        while block.isValid():
            text = block.text().strip()
            if (
                text.startswith("[")
                and text.endswith("]")
                and len(text) > 2
                and not re.fullmatch(r"\[[\d:.]+\]", text)
            ):
                marker = text
                break
            block = block.previous()
        self.lbl_section_marker.setText(marker if marker else "")

    # --- SIDEBAR HIDE / OPEN CONTROLS ---
    def _save_workspace_ui_state(self):
        if getattr(self, "_is_restoring_ui_state", False):
            return
        self.studio_settings["left_sidebar_visible"] = bool(
            getattr(self, "_left_sidebar_visible", self.left_panel.isVisible())
        )
        self.studio_settings["right_sidebar_visible"] = bool(
            getattr(self, "_right_sidebar_visible", self.right_panel.isVisible())
        )
        self.studio_settings["left_sidebar_width"] = self._clamp_left_width(
            getattr(self, "_last_left_width", self._LEFT_SIDEBAR_WIDTH)
        )
        self.studio_settings["right_sidebar_width"] = self._clamp_right_width(
            getattr(self, "_last_right_width", self._RIGHT_SIDEBAR_WIDTH)
        )
        self.save_profile_settings()

    def _queue_sidebar_state_save(self):
        timer = getattr(self, "_sidebar_save_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._save_workspace_ui_state)
            self._sidebar_save_timer = timer
        timer.start(250)

    def _flush_sidebar_state_save(self):
        timer = getattr(self, "_sidebar_save_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()
        self._save_workspace_ui_state()

    def _clamp_left_width(self, width) -> int:
        return max(
            self._LEFT_SIDEBAR_MIN,
            min(self._LEFT_SIDEBAR_MAX, int(width)),
        )

    def _clamp_right_width(self, width) -> int:
        return max(
            self._RIGHT_SIDEBAR_MIN,
            min(self._RIGHT_SIDEBAR_MAX, int(width)),
        )

    _LEFT_SIDEBAR_WIDTH = 230
    _LEFT_SIDEBAR_MIN = 230
    _LEFT_SIDEBAR_MAX = 230
    _LEFT_SIDEBAR_COLLAPSE = 176
    _LEFT_SIDEBAR_COMPACT_WIDTH = (
        SIDEBAR_ICON_SLOT_SIZE + 2 * SIDEBAR_ICON_INSET
    )
    _LEFT_SIDEBAR_ANIMATION_MS = 280
    _RIGHT_SIDEBAR_WIDTH = 240
    _RIGHT_SIDEBAR_MIN = 220
    _RIGHT_SIDEBAR_MAX = 360
    _RIGHT_SIDEBAR_COLLAPSE = 200
    _RIGHT_SIDEBAR_OPEN_MS = 300
    _RIGHT_SIDEBAR_CLOSE_MS = 220
    _SIDEBAR_SETTLE_MS = 220
    _SIDEBAR_MIN_MS = 130
    _SIDEBAR_STRIP_WIDTH = SidebarEdgeStrip.WIDTH

    @staticmethod
    def _sidebar_easing() -> QEasingCurve:
        """One strong ease-out for every rail move.

        Mirrors cubic-bezier(0.23, 1, 0.32, 1): the rail answers the click
        immediately, then takes a long soft landing so it never stops with a
        visible jolt.
        """
        curve = QEasingCurve(QEasingCurve.BezierSpline)
        curve.addCubicBezierSegment(
            QPointF(0.23, 1.0), QPointF(0.32, 1.0), QPointF(1.0, 1.0)
        )
        return curve

    @classmethod
    def _sidebar_duration(
        cls, base_ms: int, start: float, end: float, span: float
    ) -> int:
        """Shorten interrupted moves so a reversal never feels sluggish."""
        if span <= 0.0:
            return int(base_ms)
        remaining = max(0.0, min(1.0, abs(end - start) / float(span)))
        return max(
            cls._SIDEBAR_MIN_MS,
            int(round(base_ms * (0.55 + 0.45 * remaining))),
        )

    @staticmethod
    def _sidebar_text_fade(progress: float) -> float:
        """Hold labels back until the rail has room, then fade them in."""
        fade = max(0.0, min(1.0, (float(progress) - 0.28) / 0.46))
        return fade * fade * (3.0 - 2.0 * fade)

    @staticmethod
    def _apply_widget_fade(widget, opacity: float):
        """Set a reusable opacity effect on a single sidebar widget."""
        opacity = max(0.0, min(1.0, float(opacity)))
        effect = getattr(widget, "_sidebar_fade_effect", None)
        if opacity >= 0.999:
            # Drop the effect at full opacity so permanently visible labels
            # are not forced through an offscreen render pass.
            if effect is not None:
                widget.setGraphicsEffect(None)
                widget._sidebar_fade_effect = None
            return
        if effect is None:
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
            widget._sidebar_fade_effect = effect
        effect.setOpacity(opacity)

    @staticmethod
    def _sidebar_animation_allowed() -> bool:
        """Respect the Windows "Show animations" accessibility setting."""
        if sys.platform != "win32":
            return True
        try:
            import ctypes

            enabled = ctypes.c_int(1)
            # SPI_GETCLIENTAREAANIMATION
            ctypes.windll.user32.SystemParametersInfoW(
                0x1042, 0, ctypes.byref(enabled), 0
            )
            return bool(enabled.value)
        except Exception:
            return True


    def _stop_sidebar_motion(self, side: str):
        """Cancel a running open/close or settle animation for one rail."""
        anim = getattr(self, f"_{side}_sidebar_anim", None)
        if anim is not None:
            gen_attr = f"_{side}_sidebar_anim_gen"
            setattr(self, gen_attr, getattr(self, gen_attr, 0) + 1)
            anim.stop()
            anim.deleteLater()
            setattr(self, f"_{side}_sidebar_anim", None)
        settle = getattr(self, f"_{side}_sidebar_settle", None)
        if settle is not None:
            settle.stop()
            settle.deleteLater()
            setattr(self, f"_{side}_sidebar_settle", None)


    def _expand_left_sidebar_from_strip(self):
        """Restore the rail and keep keyboard focus inside it, not on a hidden strip."""
        self.set_left_sidebar_visible(True)
        target = getattr(self, "nav_home", None)
        if target is not None and target.isVisible() and target.isEnabled():
            target.setFocus(Qt.TabFocusReason)

    def _sync_left_sidebar_toggle(self):
        button = getattr(self, "left_center_toggle", None)
        if button is not None:
            button.set_collapse_state(self._left_sidebar_visible)

    def _layout_left_sidebar(self, width: int):
        splitter = getattr(self, "main_splitter", None)
        if splitter is None:
            return
        width = max(self._LEFT_SIDEBAR_COMPACT_WIDTH, int(width))
        available = max(1, splitter.width() - splitter.handleWidth())
        splitter.setSizes([width, max(1, available - width)])
        toggle = getattr(self, "left_center_toggle", None)
        if toggle is not None:
            toggle.reposition()

    def _configure_left_sidebar_icon(self, button, icon_name: str):
        button._sidebar_rail_icon = build_sidebar_rail_icon(
            icon_name, canvas_size=SIDEBAR_ICON_SLOT_SIZE
        )
        button.setIcon(QIcon())
        icon_slot = QLabel(button)
        icon_slot.setObjectName("SidebarButtonIconSlot")
        icon_slot.setFixedSize(SIDEBAR_ICON_SLOT_SIZE, SIDEBAR_ICON_SLOT_SIZE)
        icon_slot.setAlignment(Qt.AlignCenter)
        icon_slot.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        icon_slot.setStyleSheet("background: transparent; border: none;")
        button._sidebar_icon_slot = icon_slot
        text_label = SidebarNavText(
            button, button.property("expandedText") or button.text() or ""
        )
        text_label.setObjectName("SidebarButtonText")
        button._sidebar_text_label = text_label
        # The child label paints the text so it can fade with the rail.
        button.setText("")

        def _sync_button_state(_checked=None, target=button, label=text_label):
            self._update_left_sidebar_icon(target)
            label.sync_color()

        button.toggled.connect(_sync_button_state)
        self._update_left_sidebar_icon(button)

    @staticmethod
    def _update_left_sidebar_icon(button):
        icon_slot = getattr(button, "_sidebar_icon_slot", None)
        icon = getattr(button, "_sidebar_rail_icon", None)
        if icon_slot is None or icon is None:
            return
        state = QIcon.On if button.isChecked() else QIcon.Off
        icon_slot.setPixmap(
            icon.pixmap(
                QSize(SIDEBAR_ICON_SLOT_SIZE, SIDEBAR_ICON_SLOT_SIZE),
                QIcon.Normal,
                state,
            )
        )

    def _update_vault_row_surface(self, row, progress: float):
        surface = getattr(row, "_vault_surface", None)
        if surface is not None:
            surface.refresh_geometry()
            surface.set_compact_progress(progress)
        self._update_vault_row_text(row, progress)

    def _update_vault_row_text(self, row, progress: float):
        """Fade the row title with the rail so it is not chopped at the clip."""
        title = getattr(row, "_vault_title_label", None)
        if title is None:
            return
        if progress >= 0.999:
            effect = getattr(row, "_vault_title_effect", None)
            if effect is not None:
                title.setGraphicsEffect(None)
                row._vault_title_effect = None
            return
        effect = getattr(row, "_vault_title_effect", None)
        if effect is None:
            effect = QGraphicsOpacityEffect(title)
            title.setGraphicsEffect(effect)
            row._vault_title_effect = effect
        effect.setOpacity(self._sidebar_text_fade(progress))

    def _apply_left_rail_button(self, button, progress: float, expanded_width: int):
        label = getattr(button, "_sidebar_text_label", None)
        if label is None:
            return
        if progress >= 0.999:
            label.sync_font()
        width = max(
            SIDEBAR_ICON_SLOT_SIZE,
            int(
                round(
                    SIDEBAR_ICON_SLOT_SIZE
                    + (expanded_width - SIDEBAR_ICON_SLOT_SIZE) * progress
                )
            ),
        )
        button.setFixedSize(width, SIDEBAR_ICON_SLOT_SIZE)
        text_left = SIDEBAR_ICON_SLOT_SIZE + SIDEBAR_LABEL_GAP - 1
        label.setGeometry(
            text_left,
            0,
            max(0, width - text_left - 2),
            SIDEBAR_ICON_SLOT_SIZE,
        )
        label.set_fade(self._sidebar_text_fade(progress))
        label.setVisible(progress > 0.001)

    def _refresh_sidebar_labels(self):
        """Re-sync rail label fonts after a font-stack or scale change.

        QSS fonts do not cascade into the child labels, and the rail buttons
        only copy their font at rest, so a live font change would otherwise
        leave expanded labels on the previous font until the next collapse.
        """
        buttons = list(getattr(self, "_left_nav_buttons", ()) or ())
        settings_btn = getattr(self, "btn_settings", None)
        if settings_btn is not None:
            buttons.append(settings_btn)
        for button in buttons:
            label = getattr(button, "_sidebar_text_label", None)
            if label is None:
                continue
            button.ensurePolished()
            label.sync_font()
            label.sync_color()

    def _apply_left_sidebar_version_progress(self, progress: float):
        badge = getattr(self, "sidebar_version_badge", None)
        row = getattr(self, "_sidebar_version_row", None)
        if badge is None or row is None:
            return
        expanded_width = self._LEFT_SIDEBAR_WIDTH - 2 * SIDEBAR_ICON_INSET
        inset = int(round(11 * progress))
        row.setContentsMargins(inset, 0, inset, 0)
        row.setSpacing(int(round(12 * progress)))
        holder = int(
            round(SIDEBAR_ICON_SLOT_SIZE
                  + (14 - SIDEBAR_ICON_SLOT_SIZE) * progress)
        )
        self.sidebar_version_icon_holder.setFixedSize(holder, holder)
        badge.setFixedSize(
            int(
                round(
                    SIDEBAR_ICON_SLOT_SIZE
                    + (expanded_width - SIDEBAR_ICON_SLOT_SIZE) * progress
                )
            ),
            int(round(18 + 20 * (1.0 - progress))),
        )
        icon = getattr(self, "sidebar_version_icon", None)
        if icon is not None:
            size = int(round(14 + 6 * (1.0 - progress)))
            cache = getattr(self, "_sidebar_version_pixmaps", None)
            if cache is None:
                cache = {}
                self._sidebar_version_pixmaps = cache
            pixmap = cache.get(size)
            if pixmap is None:
                pixmap = create_nocturne_icon_pixmap(size)
                cache[size] = pixmap
            icon.setFixedSize(size, size)
            icon.setPixmap(pixmap)
        label = getattr(self, "sidebar_version_lbl", None)
        if label is not None:
            self._apply_widget_fade(label, self._sidebar_text_fade(progress))
            label.setVisible(progress > 0.001)

    def _apply_left_sidebar_morph(self, progress: float):
        """Drive every animated rail detail from one normalised progress."""
        progress = max(0.0, min(1.0, float(progress)))
        self._left_sidebar_morph_progress = progress
        if not hasattr(self, "left_layout"):
            return
        # Reserve a 38px toggle row and a 4px gap before the compact nav icons.
        top_inset = int(round(16 + 26 * (1.0 - progress)))
        self.left_layout.setContentsMargins(
            SIDEBAR_ICON_INSET, top_inset, SIDEBAR_ICON_INSET, 9
        )
        expanded_width = self._LEFT_SIDEBAR_WIDTH - 2 * SIDEBAR_ICON_INSET
        for button in getattr(self, "_left_nav_buttons", ()):
            self._apply_left_rail_button(button, progress, expanded_width)
        settings = getattr(self, "btn_settings", None)
        if settings is not None:
            self._apply_left_rail_button(settings, progress, expanded_width)

        new_tab = getattr(self, "btn_new_tab_strip", None)
        if new_tab is not None:
            new_tab.set_morph_progress(progress)
            new_tab.setFixedSize(
                max(
                    1,
                    int(
                        round(
                            SIDEBAR_ICON_SLOT_SIZE
                            + (expanded_width - SIDEBAR_ICON_SLOT_SIZE)
                            * progress
                        )
                    ),
                ),
                int(round(36 + 2 * (1.0 - progress))),
            )

        fade = self._sidebar_text_fade(progress)
        # Collapse the explorer heading's height with the rail instead of
        # hiding it at the end; a hidden row would make the list jump upward.
        header = getattr(self, "vault_header_lbl", None)
        if header is not None:
            self._apply_widget_fade(header, fade)
            header.setFixedHeight(int(round(18 * progress)))
        divider = getattr(self, "explorer_divider", None)
        if divider is not None:
            self._apply_widget_fade(divider, fade)
            divider.setFixedHeight(int(round(1 * progress)))

        self._apply_left_sidebar_version_progress(progress)
        self._update_vault_row_morph(progress)

    def _update_vault_row_morph(self, progress: float, visible_only: bool = True):
        self._left_sidebar_morph_progress = max(0.0, min(1.0, float(progress)))
        vault_list = getattr(self, "vault_list", None)
        if vault_list is None or vault_list.count() == 0:
            return

        start_index = 0
        viewport = vault_list.viewport()
        if visible_only:
            probe_x = max(0, viewport.width() // 2)
            first_visible = vault_list.indexAt(QPoint(probe_x, 0))
            if not first_visible.isValid():
                for y in range(1, viewport.height()):
                    first_visible = vault_list.indexAt(QPoint(probe_x, y))
                    if first_visible.isValid():
                        break
            if not first_visible.isValid():
                return
            start_index = first_visible.row()

        for index in range(start_index, vault_list.count()):
            item = vault_list.item(index)
            if visible_only:
                item_rect = vault_list.visualItemRect(item)
                if item_rect.top() >= viewport.height():
                    break
                if item_rect.bottom() < 0:
                    continue
            row = vault_list.itemWidget(item)
            if row is not None:
                self._update_vault_row_surface(
                    row, self._left_sidebar_morph_progress
                )

    def _apply_left_sidebar_compact_mode(
        self,
        compact: bool,
        update_state: bool = True,
        update_tooltips: bool = True,
        morph_progress: float = None,
    ):
        compact = bool(compact)
        if update_state:
            self._left_sidebar_compact = compact
        if not hasattr(self, "left_layout"):
            return

        self.left_panel.setFixedWidth(self._LEFT_SIDEBAR_WIDTH)

        rail_button_style = f"""
            QPushButton#NavBtn {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
                color: #8E939E;
                padding: 0px;
                padding-left: {SIDEBAR_ICON_SLOT_SIZE + SIDEBAR_LABEL_GAP - 1}px;
                text-align: left;
            }}
            QPushButton#NavBtn:hover {{
                background: #1B1C21;
                border-color: #34363D;
                color: #FFFFFF;
            }}
            QPushButton#NavBtn:checked {{
                background: #232529;
                border: 1px solid #A8A2CE;
                color: #FFFFFF;
            }}
            QPushButton#NavBtn:focus {{
                border: 1px solid #A8A2CE;
            }}
        """

        for button in getattr(self, "_left_nav_buttons", ()):
            text = button.property("expandedText") or ""
            self._update_left_sidebar_icon(button)
            if update_tooltips:
                button.setToolTip(
                    text if compact else (button.property("expandedToolTip") or "")
                )
            button.setStyleSheet(rail_button_style)

        if hasattr(self, "btn_new_tab_strip"):
            self.btn_new_tab_strip.set_compact(
                compact, update_tooltip=update_tooltips
            )

        if hasattr(self, "btn_settings"):
            self._update_left_sidebar_icon(self.btn_settings)
            if update_tooltips:
                self.btn_settings.setToolTip(
                    "Settings" if compact else "Nocturne Studio Settings"
                )
            self.btn_settings.setStyleSheet(rail_button_style)

        if hasattr(self, "vault_list"):
            for index in range(self.vault_list.count()):
                item = self.vault_list.item(index)
                row = self.vault_list.itemWidget(item)
                if row is not None:
                    self._set_vault_row_compact(
                        row,
                        compact,
                        item.isSelected(),
                        update_state=update_state,
                        update_tooltip=update_tooltips,
                    )

        if hasattr(self, "sidebar_version_badge"):
            version_row = self._sidebar_version_row
            version_row.setAlignment(
                self.sidebar_version_icon_holder,
                Qt.AlignLeft | Qt.AlignVCenter,
            )
            self.sidebar_version_icon_holder.setFixedSize(
                SIDEBAR_ICON_SLOT_SIZE if compact else 14,
                SIDEBAR_ICON_SLOT_SIZE if compact else 14,
            )
            if update_tooltips:
                version_tip = f"Nocturne v{APP_VERSION} — About & Update"
                self.sidebar_version_icon.setToolTip(version_tip if compact else "")
                self.sidebar_version_badge.setToolTip(version_tip if compact else "")

        if morph_progress is None:
            morph_progress = 0.0 if compact else 1.0
        self._apply_left_sidebar_morph(morph_progress)
        self.left_panel.updateGeometry()
        self.left_layout.invalidate()

    def _apply_left_sidebar_state(self, visible: bool):
        host = getattr(self, "left_host", None)
        if host is None:
            return
        if visible:
            self.left_strip.hide()
            self.left_slot.show()
            self.left_panel.show()
            self._apply_left_sidebar_compact_mode(False)
            host.setFixedWidth(self._LEFT_SIDEBAR_WIDTH)
            self._layout_left_sidebar(self._LEFT_SIDEBAR_WIDTH)
        else:
            self.left_strip.hide()
            self.left_slot.show()
            self.left_panel.show()
            self._apply_left_sidebar_compact_mode(True)
            host.setFixedWidth(self._LEFT_SIDEBAR_COMPACT_WIDTH)
            self._layout_left_sidebar(self._LEFT_SIDEBAR_COMPACT_WIDTH)
        toggle = getattr(self, "left_center_toggle", None)
        if toggle is not None:
            toggle.reposition()
        self._sync_left_sidebar_toggle()
        self._update_vault_row_morph(1.0 if visible else 0.0, visible_only=False)
        if not visible:
            self._focus_strip_after_collapse("left")

    def set_left_sidebar_visible(
        self, visible: bool, persist: bool = True, animate: bool = True
    ):
        """Expand or compact the left rail against the workspace splitter.

        The fixed-width inner panel is clipped by the animated rail host.
        """
        visible = bool(visible)
        host = getattr(self, "left_host", None)
        if host is None:
            return

        was_visible = self._left_sidebar_visible
        is_moving = (
            self._left_sidebar_anim is not None
            or self._left_sidebar_settle is not None
        )
        if visible == was_visible and not is_moving:
            return

        self._stop_sidebar_motion("left")
        start = max(self._LEFT_SIDEBAR_COMPACT_WIDTH, int(host.width()))
        generation = self._left_sidebar_anim_gen + 1
        self._left_sidebar_anim_gen = generation
        if visible:
            self._focus_strip_on_collapse = None
            self._focus_handle_on_collapse = None
        self._left_sidebar_visible = visible
        # Persist intent now; the animation is decorative and may be cut short.
        if persist:
            self._save_workspace_ui_state()

        should_animate = (
            animate and self.isVisible() and self._sidebar_animation_allowed()
        )
        if not should_animate:
            self._apply_left_sidebar_state(visible)
            return

        toggle = getattr(self, "left_center_toggle", None)
        if toggle is not None:
            toggle.set_revealed(False, immediate=True)
        self.left_strip.hide()
        self.left_slot.show()
        self.left_panel.show()
        if visible:
            self._apply_left_sidebar_compact_mode(
                False,
                update_state=False,
                update_tooltips=False,
                morph_progress=self._left_sidebar_morph_progress,
            )
        target = (
            self._LEFT_SIDEBAR_WIDTH
            if visible else self._LEFT_SIDEBAR_COMPACT_WIDTH
        )
        if start == target:
            self._apply_left_sidebar_state(visible)
            return

        host.setFixedWidth(start)
        self._layout_left_sidebar(start)
        start_progress = self._left_sidebar_morph_progress
        target_progress = 1.0 if visible else 0.0
        self._apply_left_sidebar_morph(start_progress)
        span = float(self._LEFT_SIDEBAR_WIDTH - self._LEFT_SIDEBAR_COMPACT_WIDTH)
        applied = [start]
        anim = QVariantAnimation(self)
        anim.setStartValue(float(start))
        anim.setEndValue(float(target))
        anim.setDuration(
            self._sidebar_duration(
                self._LEFT_SIDEBAR_ANIMATION_MS, start, target, span
            )
        )
        anim.setEasingCurve(self._sidebar_easing())

        def on_value(value):
            if generation != self._left_sidebar_anim_gen:
                return
            animated_width = float(value)
            width = max(
                self._LEFT_SIDEBAR_COMPACT_WIDTH,
                int(round(animated_width)),
            )
            # Two timer ticks can land on the same pixel width at the slow end
            # of the ease-out; re-laying the window out for those frames would
            # only cost time.
            if applied[0] == width:
                return
            applied[0] = width
            host.setFixedWidth(width)
            # The host lives in the splitter, so the splitter has to rebalance
            # each frame; otherwise the centre panel keeps its old width and a
            # gap opens beside the moving rail.
            self._layout_left_sidebar(width)
            distance = float(target - start)
            fraction = (
                1.0
                if abs(distance) < 0.001
                else max(0.0, min(1.0, (animated_width - start) / distance))
            )
            progress = start_progress + (
                target_progress - start_progress
            ) * fraction
            self._apply_left_sidebar_morph(progress)

        def on_finished():
            if generation != self._left_sidebar_anim_gen:
                return
            self._left_sidebar_anim = None
            self._apply_left_sidebar_state(visible)
            anim.deleteLater()

        anim.valueChanged.connect(on_value)
        anim.finished.connect(on_finished)
        self._left_sidebar_anim = anim
        anim.start()


    def _expand_right_sidebar_from_strip(self):
        """Restore the inspector and keep keyboard focus on its active tab."""
        self.set_right_sidebar_visible(True)
        tabs = getattr(self, "right_tabs", None)
        if tabs is None:
            return
        button = tabs._buttons.get(tabs.current_tab())
        if button is not None and button.isVisible() and button.isEnabled():
            button.setFocus(Qt.TabFocusReason)

    def _sync_right_sidebar_toggle(self):
        button = getattr(self, "right_center_toggle", None)
        if button is not None:
            button.set_collapse_state(self._right_sidebar_visible)

    def _build_sidebar_center_toggles(self):
        """Create the splitter-mounted collapse controls and their hover watcher."""
        self._focus_strip_on_collapse = None
        self._focus_handle_on_collapse = None
        self.left_center_toggle = SidebarCenterToggle(
            "left",
            self,
            splitter=self.main_splitter,
            collapsed_host=self.left_host,
        )
        self.right_center_toggle = SidebarCenterToggle(
            "right", self, splitter=self.inner_splitter
        )
        self.left_center_toggle.clicked.connect(self._collapse_left_from_center)
        self.right_center_toggle.clicked.connect(self._collapse_right_from_center)
        self.left_center_toggle.set_collapse_state(self._left_sidebar_visible)
        self.right_center_toggle.set_collapse_state(self._right_sidebar_visible)
        self.left_center_toggle.raise_()
        self.right_center_toggle.raise_()

        self._sidebar_hover_timer = QTimer(self)
        self._sidebar_hover_timer.setInterval(80)
        self._sidebar_hover_timer.timeout.connect(self._update_sidebar_center_toggles)
        self._sidebar_hover_timer.start()
        self._update_sidebar_center_toggles()

    def _center_toggle_wanted(self, side, host, panel, button) -> bool:
        compact_left = (
            side == "left"
            and self._left_sidebar_compact
            and not self._left_sidebar_visible
        )
        if not getattr(self, f"_{side}_sidebar_visible", False) and not compact_left:
            return False
        if not panel.isVisible() or not host.isVisible() or host.width() <= 0:
            return False
        if button.hasFocus():
            return True
        if compact_left:
            return True
        cursor = QCursor.pos()
        local = host.mapFromGlobal(cursor)
        over_sidebar_center = (
            host.rect().contains(local)
            and abs(local.y() - host.height() // 2) <= button.CENTER_ZONE_HALF_HEIGHT
        )
        toggle_parent = button.parentWidget()
        over_toggle = (
            toggle_parent is not None
            and button.geometry().contains(toggle_parent.mapFromGlobal(cursor))
        )
        return over_sidebar_center or over_toggle

    def _update_sidebar_center_toggles(self):
        left = getattr(self, "left_center_toggle", None)
        right = getattr(self, "right_center_toggle", None)
        if left is None or right is None:
            return
        left_motion = (
            self._left_sidebar_anim is not None
            or self._left_sidebar_settle is not None
        )
        left.reposition()
        right.reposition()

        active = self.isVisible() and self.isActiveWindow()
        modal_open = QApplication.activeModalWidget() is not None
        compact_left = (
            self._left_sidebar_compact and not self._left_sidebar_visible
        )
        if not active or modal_open or getattr(self, "_sidebar_dragging", None):
            keep_compact_toggle = (
                compact_left and not modal_open
                and not getattr(self, "_sidebar_dragging", None)
            )
            left.set_revealed(
                keep_compact_toggle,
                immediate=left_motion,
            )
            right.set_revealed(False)
            return

        if left_motion:
            left.set_revealed(False, immediate=True)
        else:
            left.set_revealed(
                self._center_toggle_wanted(
                    "left", self.left_host, self.left_panel, left
                )
            )
        right.set_revealed(
            self._center_toggle_wanted("right", self.right_host, self.right_panel, right)
        )

    def _focus_handle_for_collapse(self, side: str):
        """Park focus on the seam during the rail's compacting transition."""
        splitter = getattr(
            self, "main_splitter" if side == "left" else "inner_splitter", None
        )
        handle = splitter.handle(1) if splitter is not None else None
        self._focus_handle_on_collapse = handle
        if handle is not None:
            handle.setFocus(Qt.OtherFocusReason)

    def _collapse_left_from_center(self):
        if not self._left_sidebar_visible:
            self.set_left_sidebar_visible(True)
            target = getattr(self, "nav_home", None)
            if target is not None and target.isVisible() and target.isEnabled():
                target.setFocus(Qt.TabFocusReason)
            return
        self._focus_strip_on_collapse = "left"
        self._focus_handle_for_collapse("left")
        self.set_left_sidebar_visible(False)

    def _collapse_right_from_center(self):
        if not self._right_sidebar_visible:
            return
        self._focus_strip_on_collapse = "right"
        self._focus_handle_for_collapse("right")
        self.set_right_sidebar_visible(False)

    def _focus_strip_after_collapse(self, side: str):
        """Move focus to the compact rail control after a user-triggered collapse."""
        if getattr(self, "_focus_strip_on_collapse", None) != side:
            return
        if side == "left" and self._left_sidebar_compact:
            target = getattr(self, "left_center_toggle", None)
            if target is None or not target.isVisible():
                return
        else:
            strip = getattr(self, f"{side}_strip", None)
            if strip is None or not strip.isVisible() or not strip.button.isVisible():
                return
            target = strip.button
        if target is None:
            return
        handle = getattr(self, "_focus_handle_on_collapse", None)
        focused = QApplication.focusWidget()
        self._focus_handle_on_collapse = None
        self._focus_strip_on_collapse = None
        if QApplication.activeModalWidget() is not None:
            return
        # If focus is no longer on the seam, the user moved it while the rail
        # closed; don't pull it back. The strip is the visible destination for
        # a collapse the user just triggered.
        if handle is not None and focused is not None and focused is not handle:
            return
        target.setFocus(Qt.TabFocusReason)

    def _layout_right_sidebar(self, width: int):
        splitter = getattr(self, "inner_splitter", None)
        if splitter is None:
            return
        width = max(self._SIDEBAR_STRIP_WIDTH, int(width))
        available = max(1, splitter.width() - splitter.handleWidth())
        splitter.setSizes([max(1, available - width), width])
        toggle = getattr(self, "right_center_toggle", None)
        if toggle is not None:
            toggle.reposition()

    def _apply_right_sidebar_state(self, visible: bool):
        host = getattr(self, "right_host", None)
        if host is None:
            return
        if visible:
            self.right_strip.hide()
            self.right_strip.set_transition_progress(1.0)
            self.right_slot.show()
            self.right_panel.show()
            self.right_panel.setMinimumWidth(0)
            self.right_panel.setMaximumWidth(16777215)
            host.setMinimumWidth(self._RIGHT_SIDEBAR_MIN)
            host.setMaximumWidth(self._RIGHT_SIDEBAR_MAX)
            target = self._clamp_right_width(
                getattr(self, "_last_right_width", self._RIGHT_SIDEBAR_WIDTH)
            )
            self._layout_right_sidebar(target)
        else:
            self.right_slot.hide()
            self.right_strip.show()
            self.right_strip.set_transition_progress(0.0)
            self.right_panel.setMinimumWidth(0)
            self.right_panel.setMaximumWidth(16777215)
            host.setMinimumWidth(self._SIDEBAR_STRIP_WIDTH)
            host.setMaximumWidth(self._RIGHT_SIDEBAR_MAX)
            host.setFixedWidth(self._SIDEBAR_STRIP_WIDTH)
            self._layout_right_sidebar(self._SIDEBAR_STRIP_WIDTH)
            self._focus_strip_after_collapse("right")

    def set_right_sidebar_visible(
        self, visible: bool, persist: bool = True, animate: bool = True
    ):
        """Slide the inspector in or out from the window's right edge.

        The rail host owns the width. The panel keeps its target width inside
        the clipping slot, so controls are uncovered rather than squeezed. The
        edge strip cross-fades and narrows with the rail instead of popping in
        after the transition. State follows the target immediately.
        """
        visible = bool(visible)
        host = getattr(self, "right_host", None)
        if host is None:
            return

        self._stop_sidebar_motion("right")
        if visible:
            self._focus_strip_on_collapse = None
            self._focus_handle_on_collapse = None
        self._right_sidebar_visible = visible
        self._sync_right_sidebar_toggle()
        # Persist intent now; the animation is decorative and may be cut short.
        if persist:
            self._save_workspace_ui_state()

        should_animate = (
            animate and self.isVisible() and self._sidebar_animation_allowed()
        )
        if not should_animate:
            self._apply_right_sidebar_state(visible)
            return

        strip = self._SIDEBAR_STRIP_WIDTH
        panel_visible = self.right_slot.isVisible()
        if visible:
            if not panel_visible:
                self.right_slot.show()
                self.right_panel.show()
                self.right_strip.show()
                self.right_strip.set_transition_progress(0.0)
                host.setFixedWidth(strip)
                self._layout_right_sidebar(strip)
            target = self._clamp_right_width(self._last_right_width)
            self.right_panel.setMinimumWidth(target)
            self.right_panel.setMaximumWidth(target)
            full = max(strip + 1, target)
        else:
            if panel_visible:
                panel_width = max(1, self.right_panel.width())
                self.right_panel.setMinimumWidth(panel_width)
                self.right_panel.setMaximumWidth(panel_width)
                full = max(strip + 1, panel_width)
            else:
                full = max(
                    strip + 1, self._clamp_right_width(self._last_right_width)
                )
            self.right_slot.show()
            self.right_panel.show()
            self.right_strip.show()

        start = max(strip, min(full, int(host.width())))
        start_progress = max(
            0.0, min(1.0, (start - strip) / float(full - strip))
        )
        end_progress = 1.0 if visible else 0.0
        if abs(end_progress - start_progress) < 0.001:
            self._apply_right_sidebar_state(visible)
            return

        host.setFixedWidth(start)
        self.right_strip.set_transition_progress(start_progress)
        applied = [start]
        generation = self._right_sidebar_anim_gen + 1
        self._right_sidebar_anim_gen = generation
        anim = QVariantAnimation(self)
        anim.setStartValue(float(start_progress))
        anim.setEndValue(float(end_progress))
        anim.setDuration(
            self._sidebar_duration(
                self._RIGHT_SIDEBAR_OPEN_MS
                if visible
                else self._RIGHT_SIDEBAR_CLOSE_MS,
                start_progress,
                end_progress,
                1.0,
            )
        )
        anim.setEasingCurve(self._sidebar_easing())

        def on_value(value):
            if generation != self._right_sidebar_anim_gen:
                return
            progress = max(0.0, min(1.0, float(value)))
            width = max(strip, int(round(strip + (full - strip) * progress)))
            if applied[0] != width:
                applied[0] = width
                host.setFixedWidth(width)
                # Keep the splitter's right cell anchored to the window edge;
                # the fixed width alone would leave the rail floating with a
                # gap. Skipped when the eased value lands on the same pixel:
                # re-laying the window out then would only cost time.
                self._layout_right_sidebar(width)
            self.right_strip.set_transition_progress(progress)

        def on_finished():
            if generation != self._right_sidebar_anim_gen:
                return
            self._right_sidebar_anim = None
            self._apply_right_sidebar_state(visible)
            anim.deleteLater()

        anim.valueChanged.connect(on_value)
        anim.finished.connect(on_finished)
        self._right_sidebar_anim = anim
        anim.start()

    # --- RESIZE, DRAG-TO-COLLAPSE & KEYBOARD ADJUSTMENT ---
    def _on_sidebar_drag_started(self, side: str):
        """Prepare a rail for free dragging, including from its compact state."""
        if side not in ("left", "right"):
            return
        left_was_animating = (
            side == "left" and self._left_sidebar_anim is not None
        )
        self._sidebar_dragging = side
        self._focus_strip_on_collapse = None
        self._focus_handle_on_collapse = None
        self._stop_sidebar_motion(side)
        if side == "left":
            was_compact = self._left_sidebar_compact and not left_was_animating
            host = self.left_host
            panel = self.left_panel
            slot = self.left_slot
            strip = self.left_strip
            maximum = self._LEFT_SIDEBAR_MAX
            if not self._left_sidebar_visible:
                self._left_sidebar_visible = True
                self._sync_left_sidebar_toggle()
            self._apply_left_sidebar_compact_mode(was_compact)
        else:
            host = self.right_host
            panel = self.right_panel
            slot = self.right_slot
            strip = self.right_strip
            maximum = self._RIGHT_SIDEBAR_MAX
            if not self._right_sidebar_visible:
                self._right_sidebar_visible = True
                self._sync_right_sidebar_toggle()

        # A compact left rail stays a valid 58px starting point. Lowering the
        # host minimum only now avoids a snap-jump under the cursor.
        strip.hide()
        slot.show()
        panel.show()
        if side == "left":
            panel.setFixedWidth(self._LEFT_SIDEBAR_WIDTH)
        else:
            panel.setMinimumWidth(0)
            panel.setMaximumWidth(16777215)
        host.setMinimumWidth(
            self._LEFT_SIDEBAR_COMPACT_WIDTH
            if side == "left" else self._SIDEBAR_STRIP_WIDTH
        )
        host.setMaximumWidth(maximum)

    def _on_sidebar_drag_finished(self, side: str):
        if self._sidebar_dragging != side:
            return
        self._sidebar_dragging = None
        timer = getattr(self, "_sidebar_save_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()

        if side == "left":
            sizes = self.main_splitter.sizes()
            width = sizes[0] if sizes else self.left_host.width()
            if width <= self._LEFT_SIDEBAR_COLLAPSE:
                self.set_left_sidebar_visible(False, persist=True, animate=True)
                return
            if width < self._LEFT_SIDEBAR_MIN:
                self._settle_left_sidebar(self._LEFT_SIDEBAR_MIN)
                return
            self._last_left_width = self._clamp_left_width(width)
            self._left_sidebar_visible = True
            self._sync_left_sidebar_toggle()
            self._apply_left_sidebar_state(True)
            self._flush_sidebar_state_save()
            return

        sizes = self.inner_splitter.sizes()
        width = sizes[1] if len(sizes) > 1 else self.right_host.width()
        if width <= self._RIGHT_SIDEBAR_COLLAPSE:
            self.set_right_sidebar_visible(False, persist=True, animate=True)
            return
        if width < self._RIGHT_SIDEBAR_MIN:
            self._settle_right_sidebar(self._RIGHT_SIDEBAR_MIN)
            return
        self._last_right_width = self._clamp_right_width(width)
        self._right_sidebar_visible = True
        self._sync_right_sidebar_toggle()
        self._apply_right_sidebar_state(True)
        self._flush_sidebar_state_save()

    def _settle_left_sidebar(self, target: int):
        target = self._clamp_left_width(target)
        host = self.left_host
        self._stop_sidebar_motion("left")
        self.left_strip.hide()
        self.left_slot.show()
        self.left_panel.show()
        self._apply_left_sidebar_compact_mode(
            False,
            update_state=False,
            update_tooltips=False,
            morph_progress=self._left_sidebar_morph_progress,
        )
        self._left_sidebar_visible = True
        self._sync_left_sidebar_toggle()
        start = max(self._LEFT_SIDEBAR_COMPACT_WIDTH, int(host.width()))
        should_animate = self.isVisible() and self._sidebar_animation_allowed()
        if start == target or not should_animate:
            self._last_left_width = target
            self._apply_left_sidebar_state(True)
            self._flush_sidebar_state_save()
            return

        host.setFixedWidth(start)
        self._layout_left_sidebar(start)
        start_progress = self._left_sidebar_morph_progress
        target_progress = 1.0
        self._apply_left_sidebar_morph(start_progress)
        span = float(self._LEFT_SIDEBAR_WIDTH - self._LEFT_SIDEBAR_COMPACT_WIDTH)
        applied = [start]
        anim = QVariantAnimation(self)
        anim.setStartValue(float(start))
        anim.setEndValue(float(target))
        anim.setDuration(
            self._sidebar_duration(
                self._LEFT_SIDEBAR_ANIMATION_MS, start, target, span
            )
        )
        anim.setEasingCurve(self._sidebar_easing())

        def on_value(value):
            if self._left_sidebar_settle is not anim:
                return
            animated_width = float(value)
            width = max(
                self._LEFT_SIDEBAR_COMPACT_WIDTH,
                int(round(animated_width)),
            )
            if applied[0] != width:
                applied[0] = width
                host.setFixedWidth(width)
                self._layout_left_sidebar(width)
            distance = float(target - start)
            fraction = (
                1.0
                if abs(distance) < 0.001
                else max(0.0, min(1.0, (animated_width - start) / distance))
            )
            progress = start_progress + (
                target_progress - start_progress
            ) * fraction
            self._apply_left_sidebar_morph(progress)

        def on_finished():
            if self._left_sidebar_settle is not anim:
                return
            self._left_sidebar_settle = None
            self._last_left_width = target
            self._apply_left_sidebar_state(True)
            self._flush_sidebar_state_save()
            anim.deleteLater()

        anim.valueChanged.connect(on_value)
        anim.finished.connect(on_finished)
        self._left_sidebar_settle = anim
        anim.start()

    def _settle_right_sidebar(self, target: int):
        target = self._clamp_right_width(target)
        host = self.right_host
        self._stop_sidebar_motion("right")
        self.right_strip.hide()
        self.right_slot.show()
        self.right_panel.show()
        self.right_panel.setMinimumWidth(0)
        self.right_panel.setMaximumWidth(16777215)
        self._right_sidebar_visible = True
        self._sync_right_sidebar_toggle()
        start = max(self._SIDEBAR_STRIP_WIDTH, int(host.width()))
        should_animate = self.isVisible() and self._sidebar_animation_allowed()
        if start == target or not should_animate:
            self._last_right_width = target
            self._apply_right_sidebar_state(True)
            self._flush_sidebar_state_save()
            return

        host.setFixedWidth(start)
        applied = [start]
        anim = QVariantAnimation(self)
        anim.setStartValue(float(start))
        anim.setEndValue(float(target))
        anim.setDuration(
            self._sidebar_duration(
                self._SIDEBAR_SETTLE_MS,
                start,
                target,
                float(self._RIGHT_SIDEBAR_MAX - self._SIDEBAR_STRIP_WIDTH),
            )
        )
        anim.setEasingCurve(self._sidebar_easing())

        def on_value(value):
            if self._right_sidebar_settle is not anim:
                return
            width = max(self._SIDEBAR_STRIP_WIDTH, int(round(float(value))))
            if applied[0] == width:
                return
            applied[0] = width
            host.setFixedWidth(width)
            self._layout_right_sidebar(width)

        def on_finished():
            if self._right_sidebar_settle is not anim:
                return
            self._right_sidebar_settle = None
            self._last_right_width = target
            self._apply_right_sidebar_state(True)
            self._flush_sidebar_state_save()
            anim.deleteLater()

        anim.valueChanged.connect(on_value)
        anim.finished.connect(on_finished)
        self._right_sidebar_settle = anim
        anim.start()

    def _on_sidebar_keyboard_resize(self, side: str, delta: int):
        """Arrow keys on the seam move the rail in 16px steps."""
        if side == "left":
            if not self._left_sidebar_visible:
                if delta > 0:
                    self.set_left_sidebar_visible(True, persist=True, animate=True)
                return
            self._stop_sidebar_motion("left")
            current = int(self.left_host.width())
            target = self._clamp_left_width(current + int(delta))
            if target == current:
                return
            self._last_left_width = target
            self._left_sidebar_visible = True
            self._sync_left_sidebar_toggle()
            self._apply_left_sidebar_state(True)
            self._queue_sidebar_state_save()
            return

        if not self._right_sidebar_visible:
            if delta > 0:
                self.set_right_sidebar_visible(True, persist=True, animate=True)
            return
        self._stop_sidebar_motion("right")
        current = int(self.right_host.width())
        target = self._clamp_right_width(current + int(delta))
        if target == current:
            return
        self._last_right_width = target
        self._right_sidebar_visible = True
        self._sync_right_sidebar_toggle()
        self._apply_right_sidebar_state(True)
        self._queue_sidebar_state_save()

    # --- RATE MY LYRICS INTERACTIVE FLOW ---
    def trigger_rate_my_lyrics(self):
        self.rate_scan_step = 0
        self.rate_scan_bar.setVisible(True)
        self.rate_scan_bar.setValue(15)
        self.btn_rate_now.setEnabled(False)
        self.rate_tier_lbl.setText("SCANNING RHYMES & SLANTS...")
        self.rate_scan_timer.start()

    def _step_rate_scan(self):
        self.rate_scan_step += 1
        if self.rate_scan_step == 1:
            self.rate_scan_bar.setValue(45)
            self.rate_tier_lbl.setText("SCANNING NEAR RHYMES...")
        elif self.rate_scan_step == 2:
            self.rate_scan_bar.setValue(78)
            self.rate_tier_lbl.setText("ANALYZING FLOW & CADENCE...")
        else:
            self.rate_scan_timer.stop()
            self.rate_scan_bar.setValue(100)
            self.rate_scan_bar.setVisible(False)
            self.btn_rate_now.setEnabled(True)
            self._finalize_lyric_rating(animate=True)

    def _finalize_lyric_rating(self, animate: bool = True):
        res = rate_lyrics_comprehensive(
            self.lyric_editor.toPlainText(),
            rhyme_window=self.studio_settings.get("rhyme_window", 4),
        )
        self.last_rating_result = res
        self.sidebar_gauge.set_score(res["overall"], "#A8A2CE", animate=animate)
        self.rate_tier_lbl.setText(res["tier"])
        self.rate_tier_lbl.setStyleSheet(f"color: {res['color']}; font-size: 11px; font-weight: 800; border: none;")

        bd = res["breakdown"]
        self.mini_multie_lbl.setText(f"Rhyme: {bd['multies']}%  •  Flow: {bd['flow']}%")
        self.mini_struct_lbl.setText(f"Structure: {bd['structure']}%  •  Vocab: {bd['vocab']}%")

        near = res.get("near") or {}
        near_count = near.get("count", 0)
        near_avg = near.get("avg_confidence", 0)
        if near_count:
            self.mini_near_lbl.setText(f"Near: {near_count}  •  {near_avg}% avg")
        else:
            self.mini_near_lbl.setText("Near: none yet — try a slant")

    def open_lyric_cleanup_dialog(self):
        text = self.lyric_editor.toPlainText()
        if not text.strip():
            NocturneMessageBox.information(
                self,
                "Clean Up Lyrics",
                "Add some lyrics first, then I can tidy the capitals, punctuation and structure.",
            )
            return

        dlg = LyricCleanupDialog(self, text)
        if dlg.exec() == QDialog.Accepted:
            cleaned = dlg.cleaned_text
            if cleaned and cleaned != text:
                self.lyric_editor.replace_all_text(cleaned)
                self.lyric_editor.setFocus()

    # --- IN-EDITOR LYRIC SEARCH BAR ---
    def focus_lyric_search(self):
        # The shortcut is window-wide, so bring the sheet forward before the bar
        # appears; otherwise the caret lands in a field on a hidden page.
        stack = getattr(self, "center_stack", None)
        if stack is not None and stack.currentWidget() is not getattr(self, "lyric_page", None):
            self.show_workspace_page("editor")
        self.find_bar_widget.setVisible(True)
        self.lyric_search_input.setFocus()
        self.lyric_search_input.selectAll()

    def perform_lyric_search(self, query: str, auto_jump: bool = True):
        q = query.strip()
        self.search_matches = []
        self.current_search_idx = -1

        if not q:
            self.lyric_editor.set_search_spans([])
            self.search_count_lbl.setText("0 / 0")
            return

        text = self.lyric_editor.toPlainText()
        for m in re.finditer(re.escape(q), text, flags=re.IGNORECASE):
            self.search_matches.append((m.start(), m.end()))

        self.lyric_editor.set_search_spans(self.search_matches)
        if self.search_matches:
            self.current_search_idx = 0
            self.search_count_lbl.setText(f"1 / {len(self.search_matches)}")
            if auto_jump:
                self._jump_to_match(0)
        else:
            self.search_count_lbl.setText("0 / 0")

    def _jump_to_match(self, idx: int):
        if not self.search_matches:
            return
        start, end = self.search_matches[idx]
        cur = self.lyric_editor.textCursor()
        cur.setPosition(start)
        cur.setPosition(end, QTextCursor.KeepAnchor)
        self.lyric_editor.setTextCursor(cur)
        self.lyric_editor.ensureCursorVisible()
        self.search_count_lbl.setText(f"{idx + 1} / {len(self.search_matches)}")

    def next_search_match(self):
        if not self.search_matches:
            return
        self.current_search_idx = (self.current_search_idx + 1) % len(self.search_matches)
        self._jump_to_match(self.current_search_idx)

    def prev_search_match(self):
        if not self.search_matches:
            return
        self.current_search_idx = (self.current_search_idx - 1) % len(self.search_matches)
        self._jump_to_match(self.current_search_idx)

    def clear_lyric_search(self):
        self.lyric_search_input.clear()
        self.search_matches = []
        self.current_search_idx = -1
        self.lyric_editor.set_search_spans([])
        self.search_count_lbl.setText("0 / 0")
        self.find_bar_widget.setVisible(False)
        self.lyric_editor.setFocus()

    def _reset_auto_clock(self, start_perf: float | None = None, base_ms: float = 0.0):
        """Locks the master beat clock onto perf_counter immediately from base_ms (default 0 ms)."""
        self._auto_clock_start_perf = time.perf_counter() if start_perf is None else start_perf
        self._auto_clock_base_ms = float(base_ms)
        self._last_raw_player_pos_ms = int(base_ms)

    def _clear_auto_clock(self):
        self._auto_clock_start_perf = None
        self._auto_clock_base_ms = 0.0
        self._last_raw_player_pos_ms = 0

    def _get_current_track_pos_ms(self, now_perf: float | None = None) -> float:
        """Returns smooth, drift-free playback position in ms without jumping on telemetry jitter."""
        if now_perf is None:
            now_perf = time.perf_counter()
        if self._auto_clock_start_perf is None:
            raw_pos = float(max(0, self.player.position()))
            self._reset_auto_clock(start_perf=now_perf, base_ms=raw_pos)
            return raw_pos
        return self._auto_clock_base_ms + (now_perf - self._auto_clock_start_perf) * 1000.0

    def _on_player_position_changed(self, pos_ms: int):
        """Re-anchors master clock when hardware audio starts, loops, or seeks."""
        if not self.is_playing or not self.beat_path:
            return
        if self._auto_clock_start_perf is None or pos_ms < 0:
            return

        now_perf = time.perf_counter()
        expected_pos_ms = self._auto_clock_base_ms + (now_perf - self._auto_clock_start_perf) * 1000.0
        prev_raw = self._last_raw_player_pos_ms

        started_output = (prev_raw == 0 and pos_ms > 0)
        wrapped_loop = (pos_ms + 250) < prev_raw
        jumped_seek = abs(float(pos_ms) - expected_pos_ms) > 350.0 and pos_ms > 50

        if started_output or wrapped_loop or jumped_seek:
            self._reset_auto_clock(start_perf=now_perf, base_ms=float(pos_ms))

        self._last_raw_player_pos_ms = pos_ms

    def _on_player_state_changed(self, state):
        if state == QMediaPlayer.StoppedState and not self.is_playing:
            self._clear_auto_clock()

    def _start_waveform_beat_analysis(self, path: str):
        if not path or not os.path.exists(path):
            return
        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.clear_waveform()

        old_worker = self._beat_analyzer_worker
        if old_worker is not None:
            try:
                if old_worker.isRunning():
                    old_worker.waveform_ready.disconnect()
            except RuntimeError:
                pass
            except Exception:
                pass
            self._beat_analyzer_worker = None

        worker = BeatWaveformAnalyzerWorker(path)
        worker.waveform_ready.connect(self._on_waveform_peaks_ready)

        self._active_workers.append(worker)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))

        self._beat_analyzer_worker = worker
        worker.start()

    def _cleanup_worker(self, worker):
        if self._beat_analyzer_worker is worker:
            self._beat_analyzer_worker = None
        if worker in self._active_workers:
            self._active_workers.remove(worker)
        try:
            worker.deleteLater()
        except RuntimeError:
            pass

    def _on_waveform_peaks_ready(self, path: str, peaks: list):
        if path != self.beat_path or not hasattr(self, "beat_seekbar"):
            return
        self.beat_seekbar.set_waveform(peaks)

    def _on_player_audio_label_clicked(self):
        if not self.beat_path:
            self.load_beat_file()

    def _refresh_player_audio_label(self):
        if not hasattr(self, "player_track_lbl"):
            return
        loaded = bool(self.beat_path)
        if loaded:
            stem = os.path.splitext(os.path.basename(self.beat_path))[0]
            title = stem or os.path.basename(self.beat_path)
            tooltip = self.beat_path
            self.player_track_lbl.setAccessibleName(f"Loaded audio: {title}")
            color = "#FFFFFF"
        else:
            title = "No audio file. Load here."
            tooltip = "Load a WAV, MP3 or FLAC beat"
            self.player_track_lbl.setAccessibleName("Load audio file")
            color = "#8E939E"
        self.player_track_lbl.setText(title)
        self.player_track_lbl.set_clickable(not loaded)
        self.player_track_lbl.set_text_color(color)
        self.player_track_lbl.setToolTip(tooltip)
        if hasattr(self, "btn_unload_beat"):
            self.btn_unload_beat.setVisible(loaded)
        if hasattr(self, "btn_pin_from_title"):
            self.btn_pin_from_title.setVisible(loaded)

    def _update_beat_button_state(self):
        if not hasattr(self, "btn_player_prev"):
            return
        has_beat = bool(self.beat_path)
        self._refresh_player_audio_label()
        if hasattr(self, "btn_pin_from_title"):
            self.btn_pin_from_title.setEnabled(has_beat)
        for name in ("btn_player_prev", "btn_player_next"):
            btn = getattr(self, name, None)
            if btn is not None:
                btn.setEnabled(has_beat)
                btn.setToolTip(
                    "Restart beat (jump to 00:00)" if name == "btn_player_prev"
                    else "Jump to the next timestamp marker (or the end of the beat)"
                    if has_beat else "Load a beat to use player navigation"
                )

    def _update_play_button_state(self):
        if not hasattr(self, "btn_play_beat"):
            return
        if self.is_playing:
            self.btn_play_beat.setIcon(build_stroke_icon("pause", "#16171A", size=15))
            tip = "Pause the beat (Space)"
        else:
            self.btn_play_beat.setIcon(build_stroke_icon("play", "#16171A", size=15))
            tip = "Play the beat (Space)"
        self.btn_play_beat.setText("")
        self.btn_play_beat.setIconSize(QSize(15, 15))
        self.btn_play_beat.setToolTip(tip)
        self.btn_play_beat.setStyleSheet("""
            QPushButton {
                background-color: #E4E5E7;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover { background-color: #F5F6F8; }
            QPushButton:pressed { background-color: #D7D9DE; }
            QPushButton:disabled { background-color: #34363D; }
            QPushButton:focus { border: none; }
        """)

    def _update_loop_button_state(self):
        if not hasattr(self, "btn_loop"):
            return
        self.btn_loop.setChecked(bool(self.is_looping))
        self.btn_loop.setText("")
        self.btn_loop.setToolTip("Repeat: ON" if self.is_looping else "Repeat: OFF")
        self.btn_loop.setAccessibleDescription("Repeat is on" if self.is_looping else "Repeat is off")
        if hasattr(self.btn_loop, "set_icon_name"):
            self.btn_loop.set_icon_name("repeat")
        self.btn_loop.setStyleSheet("")

    def _sync_audio_mute_ui(self):
        if not hasattr(self, "btn_volume_icon"):
            return
        muted = bool(getattr(self, "audio_muted", False))
        self.btn_volume_icon.setToolTip(
            "Output muted — click to unmute" if muted else "Mute output"
        )
        self.btn_volume_icon.setAccessibleName("Unmute output" if muted else "Mute output")
        if hasattr(self.btn_volume_icon, "set_icon_name"):
            self.btn_volume_icon.set_icon_name("mute" if muted else "volume")
        else:
            self.btn_volume_icon.setIcon(
                build_stroke_icon("mute" if muted else "volume", "#8E939E", "#FFFFFF", 14)
            )

    def _toggle_audio_mute(self):
        next_muted = not bool(getattr(self, "audio_muted", False))
        try:
            self.audio_output.setMuted(next_muted)
        except Exception:
            return
        self.audio_muted = next_muted
        self._sync_audio_mute_ui()

    def _on_stemp_toggled(self, checked: bool):
        self.studio_settings["rhyme_granularity"] = "word" if checked else "syllable"
        if hasattr(self, "lyric_editor"):
            self.lyric_editor.apply_settings(self.studio_settings)
        self.save_profile_settings()

    def _reveal_inspector_section(self, section):
        """Bring a newly opened inspector card into view inside the side rail."""
        if not hasattr(self, "right_scroll"):
            return
        def _reveal():
            try:
                self.right_scroll.ensureWidgetVisible(section, 0, 10)
                vp = self.right_scroll.viewport()
                top = section.mapTo(vp, QPoint(0, 0)).y()
                overflow = top + section.height() - vp.height() + 10
                if overflow > 0:
                    bar = self.right_scroll.verticalScrollBar()
                    bar.setValue(min(bar.maximum(), bar.value() + overflow))
            except RuntimeError:
                pass
        QTimer.singleShot(0, _reveal)

# --- SEEKBAR & TIMESTAMP MARKERS ---
    def _format_time_ms(self, ms: int) -> str:
        sec = max(0, int(ms // 1000))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def _on_player_duration_changed(self, duration_ms: int):
        self.beat_duration_ms = max(0, int(duration_ms))
        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.set_duration(self.beat_duration_ms)
        if hasattr(self, "lbl_beat_time"):
            self.lbl_beat_time.setText(
                f"{self._format_time_ms(max(0, int(self.player.position())))} / "
                f"{self._format_time_ms(self.beat_duration_ms)}"
            )
        self._update_seekbar_ui()

    def _get_live_playback_ms(self) -> int:
        if not self.beat_path:
            return 0
        if self.is_playing:
            pos = int(max(0.0, self._get_current_track_pos_ms()))
            if self.beat_duration_ms > 0:
                pos = min(pos, self.beat_duration_ms)
            return pos
        return max(0, int(self.player.position()))

    def _update_seekbar_ui(self):
        if not self.is_playing or not hasattr(self, "beat_seekbar") or self._is_scrubbing_seekbar:
            return
        cur_ms = self._get_live_playback_ms()
        dur_ms = self.beat_duration_ms
        self.beat_seekbar.set_position(cur_ms, from_playback=True)
        self.lbl_beat_time.setText(f"{self._format_time_ms(cur_ms)} / {self._format_time_ms(dur_ms)}")
        self._sync_current_lyric_line(cur_ms)

    def _on_seek_scrub_started(self):
        self._is_scrubbing_seekbar = True

    def _on_seek_requested(self, target_ms: int):
        if not self.beat_path:
            return
        clamped = max(0, min(target_ms, self.beat_duration_ms or target_ms))
        self.lbl_beat_time.setText(f"{self._format_time_ms(clamped)} / {self._format_time_ms(self.beat_duration_ms)}")
        self.player.setPosition(clamped)
        if self.is_playing:
            self._reset_auto_clock(start_perf=time.perf_counter(), base_ms=float(clamped))

    def _on_seek_scrub_finished(self, target_ms: int):
        self._is_scrubbing_seekbar = False
        self._on_seek_requested(target_ms)

    def jump_to_beat_timestamp_ms(self, target_ms: int, auto_play: bool = True):
        """Jumps directly to target_ms on the loaded beat."""
        if not self.beat_path:
            NocturneMessageBox.information(self, "No Beat", "Load a beat first to jump to timestamps.")
            return
        clamped = max(0, min(int(target_ms), self.beat_duration_ms or int(target_ms)))
        if not self.is_playing and auto_play:
            self._reset_auto_clock(start_perf=time.perf_counter(), base_ms=float(clamped))
            self.player.setLoops(QMediaPlayer.Infinite if self.is_looping else 1)
            self.player.setPosition(clamped)
            self.player.play()
            self.is_playing = True
            self._update_play_button_state()
        else:
            self.player.setPosition(clamped)
            if self.is_playing:
                self._reset_auto_clock(start_perf=time.perf_counter(), base_ms=float(clamped))
        self.beat_seekbar.clear_transient_capsule()
        self.beat_seekbar.set_position(clamped)
        self.lbl_beat_time.setText(f"{self._format_time_ms(clamped)} / {self._format_time_ms(self.beat_duration_ms)}")

    def _format_label_time(self, ms: int) -> str:
        """Compact M:SS label used when a pin has no section header (e.g. 0:48)."""
        sec = max(0, int(ms // 1000))
        return f"{sec // 60}:{sec % 60:02d}"

    def _guess_current_section_label(self, cur_ms: int = 0) -> str:
        """Reads nearest [Header] above cursor in lyric editor for smart marker naming.

        Falls back to the formatted timestamp (e.g. 0:48) when no section header
        sits above the cursor.
        """
        cur_block = self.lyric_editor.textCursor().block()
        probe = cur_block
        while probe.isValid():
            txt = probe.text().strip()
            if txt.startswith("[") and txt.endswith("]") and not re.match(r"^\[\d{1,2}:\d{2}\]$", txt):
                clean = txt.strip("[]").strip()
                if clean:
                    return clean[:24]
            probe = probe.previous()
        return self._format_label_time(cur_ms)

    def add_marker_at_current_time(self):
        """Pin a marker at the live playhead using an auto-derived label."""
        if not self.beat_path:
            NocturneMessageBox.information(self, "No Beat", "Load a beat first before pinning markers.")
            return
        self._drop_marker_at_ms(self._get_live_playback_ms())

    def add_marker_at_ms(self, target_ms: int):
        """Pin a marker at an explicit timestamp (e.g. a waveform double-click)."""
        if not self.beat_path:
            NocturneMessageBox.information(self, "No Beat", "Load a beat first before pinning markers.")
            return
        self._drop_marker_at_ms(int(target_ms))

    def _drop_marker_at_ms(self, target_ms: int):
        cur_ms = max(0, int(target_ms))
        if self.beat_duration_ms > 0:
            cur_ms = min(cur_ms, self.beat_duration_ms)
        default_lbl = self._guess_current_section_label(cur_ms)
        # Replace any existing marker within 500ms so re-pinning the same spot is idempotent.
        self.beat_markers = [m for m in self.beat_markers if abs(int(m["time_ms"]) - cur_ms) > 500]
        self.beat_markers.append({"time_ms": int(cur_ms), "label": default_lbl})
        self.beat_markers.sort(key=lambda m: int(m["time_ms"]))
        self._refresh_markers_ui()
        self.save_track()

    def prev_marker(self):
        """Jump to the previous pinned marker relative to the playhead."""
        if not self.beat_path:
            return
        markers = sorted(self.beat_markers or [], key=lambda m: int(m.get("time_ms", 0)))
        if not markers:
            return
        try:
            pos_ms = int(self._get_live_playback_ms())
        except Exception:
            pos_ms = 0
        target = 0
        for marker in reversed(markers):
            if int(marker.get("time_ms", 0)) < pos_ms - 400:
                target = int(marker["time_ms"])
                break
        self.jump_to_beat_timestamp_ms(target, auto_play=False)

    def next_marker(self):
        """Jump to the next pinned marker relative to the playhead."""
        if not self.beat_path:
            return
        markers = sorted(self.beat_markers or [], key=lambda m: int(m.get("time_ms", 0)))
        if not markers:
            return
        try:
            pos_ms = int(self._get_live_playback_ms())
        except Exception:
            pos_ms = 0
        target = int(self.beat_duration_ms or markers[-1]["time_ms"])
        for marker in markers:
            if int(marker.get("time_ms", 0)) > pos_ms + 400:
                target = int(marker["time_ms"])
                break
        self.jump_to_beat_timestamp_ms(target, auto_play=False)

    def stamp_timestamp_on_current_line(self, silent: bool = False):
        """Store the current playback time for the active lyric line."""
        if not self.beat_path:
            if not silent:
                NocturneMessageBox.information(self, "No Beat", "Load a beat first to stamp timestamps.")
            return
        cur_ms = self._get_live_playback_ms()
        line_index = self.lyric_editor.textCursor().block().blockNumber()
        if self.stamp_timestamp_on_line(line_index, cur_ms):
            self.lyric_editor.setFocus()

    def stamp_timestamp_on_line(self, line_index: int, time_ms: int) -> bool:
        line_index = int(line_index)
        block = self.lyric_editor.document().findBlockByNumber(line_index)
        if not block.isValid():
            return False

        self.lyric_editor.line_timestamps[line_index] = max(0, int(time_ms))
        # The lyric text has not changed, so the existing timestamps are still
        # valid: skip the full-text resync (two splits/decorations of the whole
        # document) that textChanged triggers, and only drop stale indexes.
        timestamps = self.lyric_editor.line_timestamps
        block_count = self.lyric_editor.document().blockCount()
        if any(not 0 <= int(index) < block_count for index in timestamps):
            self.lyric_editor._refresh_line_timestamps()
        self.line_timestamps = dict(timestamps)
        self._refresh_timed_ui()
        return True

    def remove_timestamp_on_line(self, line_index: int) -> bool:
        line_index = int(line_index)
        timestamps = dict(self.line_timestamps or self.lyric_editor.line_timestamps or {})
        if line_index not in timestamps:
            return False

        timestamps.pop(line_index, None)
        self.lyric_editor.line_timestamps = timestamps
        self.lyric_editor._refresh_line_timestamps()
        self.line_timestamps = dict(self.lyric_editor.line_timestamps)
        self._refresh_timed_ui()
        return True

    def _open_timecode_editor(self):
        TimecodeEditorDialog(self).exec()

    def set_lyric_sync_active(self, active: bool):
        self.lyric_sync_active = bool(active)
        self.lyric_editor.set_sync_state(active, self._active_timed_line)
        if active:
            self._sync_current_lyric_line(self._get_live_playback_ms())
        self._update_lyric_sync_button()

    def _update_lyric_sync_button(self):
        if hasattr(self, "btn_lyric_sync"):
            self.btn_lyric_sync.blockSignals(True)
            self.btn_lyric_sync.setChecked(bool(self.lyric_sync_active))
            self.btn_lyric_sync.setText("Sync" if not self.lyric_sync_active else "Sync")
            self.btn_lyric_sync.blockSignals(False)

    def _refresh_timed_ui(self):
        self.lyric_editor.line_timestamps = dict(self.line_timestamps or {})
        self.lyric_editor.update_gutter_width(0)
        self.lyric_editor.gutter.update()
        if hasattr(self, "beat_seekbar"):
            ticks = [int(ms) for ms in (self.line_timestamps or {}).values()]
            self.beat_seekbar.set_micro_ticks(ticks)

        section_markers = [
            marker for marker in (self.beat_markers or [])
            if marker.get("source") not in ("lyric_line", "lyric_section")
        ]
        for raw_line_index, raw_ms in sorted((self.line_timestamps or {}).items()):
            line_index = int(raw_line_index)
            ms = int(raw_ms)
            if not 0 <= line_index < self.lyric_editor.document().blockCount():
                continue
            text = self.lyric_editor.document().findBlockByNumber(line_index).text().strip()
            text = re.sub(r"^\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]\s*", "", text)
            label = (text[:28] if text else f"Line {line_index + 1}")
            section_markers.append({
                "time_ms": ms,
                "label": label,
                "source": "lyric_line",
                "line_index": line_index,
            })
        for raw_line_index, label in sorted((self.lrc_section_pins or {}).items()):
            line_index = int(raw_line_index)
            ms = int(self.line_timestamps.get(line_index, 0))
            following = [
                (int(index), int(timestamp))
                for index, timestamp in (self.line_timestamps or {}).items()
                if int(index) >= line_index
            ]
            if following:
                ms = min(following, key=lambda item: item[0])[1]
            else:
                preceding = [
                    (int(index), int(timestamp))
                    for index, timestamp in (self.line_timestamps or {}).items()
                    if int(index) < line_index
                ]
                if preceding:
                    ms = max(preceding, key=lambda item: item[0])[1]
            section_markers.append({
                "time_ms": ms,
                "label": str(label),
                "source": "lyric_section",
                "line_index": line_index,
            })
        self.beat_markers = self._normalize_markers(section_markers)
        self._refresh_markers_ui()
        self._update_lyric_sync_button()

    def _on_lyric_text_changed(self):
        timestamps = dict(self.lyric_editor.line_timestamps)
        if timestamps == self.line_timestamps:
            return
        self.line_timestamps = timestamps
        if hasattr(self, "beat_seekbar"):
            self._refresh_timed_ui()

    def step_synced_lyric_line(self, direction: int):
        timestamps = sorted((int(ms), int(index))
                            for index, ms in (self.line_timestamps or {}).items())
        if not timestamps:
            return
        pos = int(self._get_live_playback_ms())
        if direction > 0:
            matches = [(ms, index) for ms, index in timestamps if ms > pos + 100]
            target_ms, target_index = matches[0] if matches else timestamps[-1]
        else:
            matches = [(ms, index) for ms, index in timestamps if ms < pos - 100]
            target_ms, target_index = matches[-1] if matches else timestamps[0]
        self.jump_to_beat_timestamp_ms(target_ms, auto_play=False)
        self.lyric_editor.set_sync_state(True, target_index)

    def _sync_current_lyric_line(self, pos_ms: int):
        if not self.lyric_sync_active:
            return
        timed = sorted((int(ms), int(index))
                       for index, ms in (self.line_timestamps or {}).items()
                       if 0 <= int(index) < self.lyric_editor.document().blockCount())
        active = next((entry for entry in reversed(timed) if entry[0] <= pos_ms), None)
        line_index = active[1] if active is not None else -1
        line_changed = line_index != self._active_timed_line
        self._active_timed_line = line_index
        self.lyric_editor.set_sync_state(
            True,
            line_index,
            auto_scroll=line_changed and line_index >= 0,
        )

    @staticmethod
    def _normalize_markers(raw) -> list[dict]:
        """Coerce persisted markers into [{"time_ms": int, "label": str}] and sort."""
        cleaned: list[dict] = []
        for entry in raw or []:
            if not isinstance(entry, dict):
                continue
            try:
                time_ms = max(0, int(entry.get("time_ms")))
            except (TypeError, ValueError):
                continue
            raw_label = entry.get("label")
            label = str(raw_label).strip() if raw_label is not None else ""
            if not label:
                label = NocturneMainWindow._format_label_time_static(time_ms)
            marker = {"time_ms": time_ms, "label": label[:48]}
            source = entry.get("source")
            if source in ("lyric_line", "lyric_section"):
                marker["source"] = source
                try:
                    marker["line_index"] = max(0, int(entry.get("line_index", 0)))
                except (TypeError, ValueError):
                    continue
            cleaned.append(marker)
        source_priority = {"lyric_section": 0, "lyric_line": 1}
        cleaned.sort(key=lambda m: (m["time_ms"], source_priority.get(m.get("source"), 2)))
        return cleaned

    @staticmethod
    def _format_label_time_static(ms: int) -> str:
        sec = max(0, int(ms // 1000))
        return f"{sec // 60}:{sec % 60:02d}"

    def _refresh_markers_ui(self):
        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.set_markers(self.beat_markers)

    def _on_waveform_marker_activated(self, idx: int):
        """Snap-seek to a pin exactly so the transport clock follows."""
        if not (0 <= idx < len(self.beat_markers)):
            return
        marker = self.beat_markers[idx]
        target_ms = int(marker["time_ms"])
        self.jump_to_beat_timestamp_ms(target_ms, auto_play=False)
        if marker.get("source") in ("lyric_line", "lyric_section"):
            self.show_workspace_page("editor")
            self.lyric_editor.jump_to_line(int(marker.get("line_index", 0)))

    @staticmethod
    def _style_pin_menu(menu: QMenu):
        """Match pin menus to the dark floating capsule above the waveform."""
        menu.setStyleSheet("""
            QMenu {
                background-color: #1B1C21;
                border: 1px solid #34363D;
                border-radius: 6px;
                padding: 4px;
            }
            QMenu::item {
                color: #E4E5E7;
                font-size: 11px;
                font-weight: 600;
                padding: 6px 18px 6px 10px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #232529;
                color: #FFFFFF;
            }
            QMenu::item:disabled {
                color: #6E727A;
            }
            QMenu::separator {
                height: 1px;
                background-color: #34363D;
                margin: 4px 6px;
            }
        """)

    def _show_waveform_marker_context_menu(self, idx: int, global_pos):
        """Compact dark context menu for a pin right-clicked on the waveform."""
        if not (0 <= idx < len(self.beat_markers)):
            return
        m = self.beat_markers[idx]
        menu = QMenu(self)
        self._style_pin_menu(menu)
        act_rename = QAction("Rename", self)
        act_rename.triggered.connect(lambda: self._rename_marker(idx))
        act_rename.setEnabled(m.get("source") not in ("lyric_line", "lyric_section"))
        menu.addAction(act_rename)

        if m.get("source") in ("lyric_line", "lyric_section"):
            act_jump = QAction("Jump to Lyric Line", self)
            act_jump.triggered.connect(
                lambda: self._jump_to_timed_line(int(m.get("line_index", 0)))
            )
        else:
            act_jump = QAction("Jump to Lyric Section", self)
            act_jump.triggered.connect(lambda: self._jump_to_lyric_section(m["label"]))
            act_jump.setEnabled(not bool(re.fullmatch(r"\d{1,2}:\d{2}", str(m["label"]).strip())))
        menu.addAction(act_jump)

        act_remove = QAction("Remove Pin", self)
        act_remove.triggered.connect(lambda: self._delete_marker(idx))
        menu.addAction(act_remove)

        menu.exec(global_pos)

    def _jump_to_timed_line(self, line_index: int):
        self.show_workspace_page("editor")
        self.lyric_editor.jump_to_line(line_index)

    def _jump_to_lyric_section(self, label: str):
        """Move the lyric cursor to the section header matching a pin's label."""
        target = (label or "").strip().strip("[]").strip()
        if not target:
            return
        self.show_workspace_page("editor")
        doc = self.lyric_editor.document()
        found = None
        block = doc.firstBlock()
        while block.isValid():
            text = block.text().strip()
            if text.lower() == f"[{target}]".lower() or text.lower() == target.lower():
                found = block
                break
            block = block.next()
        if found is None:
            block = doc.firstBlock()
            while block.isValid():
                if target.lower() in block.text().strip().lower():
                    found = block
                    break
                block = block.next()
        if found is not None:
            self.lyric_editor.setTextCursor(QTextCursor(found))
            self.lyric_editor.centerCursor()
        self.lyric_editor.setFocus()

    def _rename_marker(self, idx: int):
        if not (0 <= idx < len(self.beat_markers)):
            return
        cur_lbl = self.beat_markers[idx]["label"]
        new_lbl, ok = QInputDialog.getText(self, "Rename Marker", "Marker name:", text=cur_lbl)
        if ok and new_lbl.strip():
            self.beat_markers[idx]["label"] = new_lbl.strip()[:48]
            self._refresh_markers_ui()
            self.save_track()

    def _delete_marker(self, idx: int):
        if 0 <= idx < len(self.beat_markers):
            marker = self.beat_markers.pop(idx)
            if marker.get("source") == "lyric_line":
                self.line_timestamps.pop(int(marker.get("line_index", -1)), None)
            elif marker.get("source") == "lyric_section":
                self.lrc_section_pins.pop(int(marker.get("line_index", -1)), None)
            if marker.get("source") in ("lyric_line", "lyric_section"):
                self._refresh_timed_ui()
            else:
                self._refresh_markers_ui()
            self.save_track()


    def load_beat_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Audio File", "", "Audio Files (*.wav *.mp3 *.flac)"
        )
        if path:
            if self.is_playing:
                self.player.stop()
                self.is_playing = False
                self._clear_auto_clock()
                self._update_play_button_state()
            self.beat_path = path
            self.beat_duration_ms = 0
            self.beat_markers = []
            if hasattr(self, "beat_seekbar"):
                self.beat_seekbar.set_duration(0)
                self.beat_seekbar.set_position(0)
                self.beat_seekbar.clear_waveform()
                self.lbl_beat_time.setText("00:00 / 00:00")
            self._refresh_markers_ui()
            self.player.setSource(QUrl.fromLocalFile(path))
            self._update_beat_button_state()
            self._start_waveform_beat_analysis(path)
            self.save_track()

    def unload_beat(self, persist: bool = True):
        self.player.stop()
        self.player.setSource(QUrl())
        self.is_playing = False
        self.beat_path = None
        self.beat_duration_ms = 0
        self.beat_markers = []
        self._clear_auto_clock()
        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.set_duration(0)
            self.beat_seekbar.set_position(0)
            self.beat_seekbar.clear_waveform()
            self.lbl_beat_time.setText("00:00 / 00:00")
        self._refresh_markers_ui()
        self._update_play_button_state()
        self._update_beat_button_state()
        if persist:
            self.save_track()

    def player_seek_prev(self):
        """Transport previous — restart the beat from 00:00."""
        if not self.beat_path:
            return
        self.jump_to_beat_timestamp_ms(0, auto_play=False)

    def player_seek_next(self):
        """Transport next — jump to the next pinned timestamp marker, else the end."""
        if not self.beat_path:
            return
        try:
            pos_ms = int(self._get_live_playback_ms())
        except Exception:
            pos_ms = 0
        target = None
        for marker in sorted(self.beat_markers or [], key=lambda m: m.get("time_ms", 0)):
            if marker.get("time_ms", 0) > pos_ms + 400:
                target = int(marker["time_ms"])
                break
        if target is None:
            target = int(self.beat_duration_ms or 0)
        self.jump_to_beat_timestamp_ms(target, auto_play=False)

    def toggle_beat_playback(self):
        if not self.beat_path:
            NocturneMessageBox.information(
                self, "No Audio", "Load a WAV, MP3 or FLAC file first."
            )
            return
        playing_now = (
            self.is_playing
            and self.player.playbackState() == QMediaPlayer.PlayingState
        )
        if not playing_now:
            # Resume from the exact stop/seek point instead of restarting at 00:00.
            try:
                resume_ms = max(0, int(self.player.position()))
            except Exception:
                resume_ms = max(0, int(getattr(self.beat_seekbar, "position_ms", 0)))
            duration_ms = int(self.beat_duration_ms or self.player.duration() or 0)
            if duration_ms > 0 and resume_ms >= duration_ms - 100:
                resume_ms = 0
            self._reset_auto_clock(
                start_perf=time.perf_counter(), base_ms=float(resume_ms)
            )
            self.player.setLoops(QMediaPlayer.Infinite if self.is_looping else 1)
            self.player.setPosition(resume_ms)
            self.player.play()
            self.is_playing = True
            if hasattr(self, "beat_seekbar"):
                self.beat_seekbar.set_position(resume_ms)
                self.lbl_beat_time.setText(
                    f"{self._format_time_ms(resume_ms)} / {self._format_time_ms(self.beat_duration_ms)}"
                )
            self._update_play_button_state()
        else:
            # Pause in place. QMediaPlayer keeps the current position for resume.
            self.player.pause()
            pause_ms = max(0, int(self.player.position()))
            self.is_playing = False
            self._clear_auto_clock()
            if hasattr(self, "beat_seekbar"):
                self.beat_seekbar.clear_transient_capsule()
                self.beat_seekbar.set_position(pause_ms)
                self.lbl_beat_time.setText(
                    f"{self._format_time_ms(pause_ms)} / {self._format_time_ms(self.beat_duration_ms)}"
                )
            self._update_play_button_state()

    # --- SETTINGS & FONT SLIDER ---
    def on_font_slider_changed(self, size: int):
        clamped = max(11, min(36, int(size)))
        if self.font_slider.value() != clamped:
            self.font_slider.blockSignals(True)
            self.font_slider.setValue(clamped)
            self.font_slider.blockSignals(False)
        self.font_size_label.setText(f"{clamped}pt")
        self.studio_settings["font_size"] = clamped
        self.lyric_editor.set_editor_font_size(clamped)
        self.save_profile_settings()

    def apply_studio_settings(self, new_cfg: dict, is_initial_load: bool = False):
        old_cfg = dict(self.studio_settings)
        merged_cfg = dict(old_cfg)
        merged_cfg.update(new_cfg)
        self.studio_settings = merged_cfg
        self.save_profile_settings()

        app = QApplication.instance()
        if app:
            app.setStyleSheet(build_obsidian_qss(
                bool(self.studio_settings.get("show_scrollbars", True))
            ))

        self._apply_widget_palette()
        self._refresh_sidebar_labels()

        if is_initial_load and hasattr(self, "left_panel") and hasattr(self, "right_panel"):
            self._is_restoring_ui_state = True
            try:
                saved_left = int(self.studio_settings.get("left_sidebar_width", 220) or 220)
                saved_right = int(self.studio_settings.get("right_sidebar_width", 240) or 240)
                self._last_left_width = self._clamp_left_width(saved_left)
                self._last_right_width = self._clamp_right_width(saved_right)
                left_vis = bool(self.studio_settings.get("left_sidebar_visible", True))
                right_vis = bool(self.studio_settings.get("right_sidebar_visible", True))
                self.set_left_sidebar_visible(left_vis, persist=False, animate=False)
                self.set_right_sidebar_visible(right_vis, persist=False, animate=False)

                if hasattr(self, "btn_live_rhyme"):
                    self.btn_live_rhyme.setChecked(bool(self.studio_settings.get("live_rhyme_enabled", False)))
            finally:
                self._is_restoring_ui_state = False

        f_family = self.studio_settings.get("font_family", "SF Pro")
        f_bold = " Bold" if self.studio_settings.get("font_bold", True) else ""
        self.font_tag_lbl.setToolTip(f"Active Font: {f_family}{f_bold}")

        f_size = max(11, min(36, int(self.studio_settings.get("font_size", 15) or 15)))
        self.font_slider.blockSignals(True)
        self.font_slider.setValue(f_size)
        self.font_slider.blockSignals(False)
        self.font_size_label.setText(f"{f_size}pt")

        self.lyric_editor.apply_settings(self.studio_settings)
        self._sync_editor_tool_buttons()

        if hasattr(self, "an_sw_multi"):
            self.an_sw_multi.setChecked(
                bool(self.studio_settings.get("analysis_multisyllabic", True))
            )
        rhyme_filter = self.studio_settings.get("default_rhyme_tab", "ALL")
        if rhyme_filter in ("ALL", "EN", "BM", "PACKS", "SLANT") and (
            is_initial_load or rhyme_filter != old_cfg.get("default_rhyme_tab", "ALL")
        ):
            self._rhyme_filter = rhyme_filter
            if hasattr(self, "_rhyme_buckets"):
                self._set_rhyme_filter(rhyme_filter)

        try:
            if hasattr(self, "vol_slider") and (is_initial_load or self.studio_settings.get("default_volume", 80) != old_cfg.get("default_volume", 80)):
                self.vol_slider.setValue(self.studio_settings.get("default_volume", 80))
        except RuntimeError:
            pass

        as_sec = self.studio_settings.get("autosave_seconds", 0)
        if as_sec > 0:
            self.autosave_timer.start(as_sec * 1000)
        else:
            self.autosave_timer.stop()
        self._configure_auto_lock()

        # Rhyme totals are computed with the saved rhyme window/granularity.
        # Refresh the cached cards immediately so the overview, status panel and
        # project cards keep showing the same exact numbers.
        if not is_initial_load and (
            old_cfg.get("rhyme_window") != self.studio_settings.get("rhyme_window")
            or old_cfg.get("rhyme_granularity") != self.studio_settings.get("rhyme_granularity")
        ):
            try:
                self.refresh_home_recent()
                self.refresh_lyric_list()
            except Exception:
                pass

    def _apply_widget_palette(self):
        t = OBSIDIAN_PAGE_PALETTE
        accent_fg = t["accent_fg"]
        bg_surface = t["bg_surface"]
        border = t["border"]
        accent = t["accent"]
        accent_hover = t["accent_hover"]
        accent_soft = t["accent_soft"]
        accent_border = t["accent_border"]

        # Center Pane & Lyric Editor Background
        if hasattr(self, "center_panel"):
            self.center_panel.setStyleSheet("")

        if hasattr(self, "lyric_editor"):
            self.lyric_editor.setStyleSheet("""
                QTextEdit {
                    background-color: #0E0E13;
                    color: #E4E5E7;
                    letter-spacing: 0px;
                    border: none;
                    padding-left: 4px;
                    padding-top: 22px;
                    border-radius: 0px;
                    selection-background-color: #34363D;
                    selection-color: #FFFFFF;
                }
            """)
            self.lyric_editor.viewport().update()
            self.lyric_editor.update()

        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.update()
        if hasattr(self, "_update_play_button_state"):
            self._update_play_button_state()
        if hasattr(self, "_update_loop_button_state"):
            self._update_loop_button_state()
        # Pen Meter Card
        if hasattr(self, "rate_box"):
            self.rate_box.setStyleSheet("QFrame { background: transparent; border: none; }")
        if hasattr(self, "btn_rate_now"):
            accent_fg = t.get("accent_fg", "#FFFFFF")
            self.btn_rate_now.setStyleSheet(f"""
                QPushButton {{
                    background-color: {t["accent"]};
                    border: 1px solid {t["accent_hover"]};
                    color: {accent_fg};
                    padding: 5px 6px;
                    font-size: 11px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: {t["accent_hover"]};
                    color: {accent_fg};
                }}
            """)
        if hasattr(self, "rate_tier_lbl") and self.rate_tier_lbl.text() == "READY TO SCAN":
            self.rate_tier_lbl.setStyleSheet(
                f"color: {accent_hover}; font-size: 11px; font-weight: 800; letter-spacing: 0px; border: none;"
            )
        if hasattr(self, "sidebar_gauge") and self.sidebar_gauge.target_val == 0:
            self.sidebar_gauge.ring_color = QColor("#A8A2CE")
            self.sidebar_gauge.update()

        # Editor Tools
        if hasattr(self, "tools_box"):
            self.tools_box.setStyleSheet(f"""
                QFrame {{
                    background-color: {bg_surface};
                    border: 1px solid {border};
                    border-radius: 8px;
                }}
            """)

        tool_toggle_qss = f"""
            QPushButton {{
                background-color: {bg_surface};
                border: 1px solid {border};
                color: #8E939E;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 700;
                text-align: left;
            }}
            QPushButton:hover {{
                border-color: {accent};
                color: #FFFFFF;
            }}
            QPushButton:checked {{
                background-color: {accent_soft};
                border-color: {accent};
                color: #FFFFFF;
            }}
        """
        for btn_name in ("btn_toggle_bar_counts", "btn_toggle_rhyme_hl"):
            btn = getattr(self, btn_name, None)
            if btn:
                btn.setStyleSheet(tool_toggle_qss)

        if hasattr(self, "btn_fullscreen_preview"):
            self.btn_fullscreen_preview.setStyleSheet(f"""
                QPushButton {{
                    background-color: {accent_soft};
                    border: 1px solid {accent_border};
                    color: #FFFFFF;
                    border-radius: 6px;
                    padding: 7px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: {accent};
                    border-color: {accent_hover};
                    color: #FFFFFF;
                }}
            """)

        # About Card
        if hasattr(self, "stash_editor"):
            self.stash_editor.setStyleSheet(HOME_SCRAPBOOK_QSS)

    def _sync_editor_tool_buttons(self):
        show_counts = bool(self.studio_settings.get("show_gutter", True))
        hl_rhymes = bool(self.studio_settings.get("highlight_rhymes", True))

        if hasattr(self, "btn_toggle_bar_counts"):
            self.btn_toggle_bar_counts.blockSignals(True)
            self.btn_toggle_bar_counts.setChecked(show_counts)
            self.btn_toggle_bar_counts.setText(f"Syllables: {'ON' if show_counts else 'OFF'}")
            self.btn_toggle_bar_counts.blockSignals(False)

        if hasattr(self, "btn_toggle_rhyme_hl"):
            self.btn_toggle_rhyme_hl.blockSignals(True)
            self.btn_toggle_rhyme_hl.setChecked(hl_rhymes)
            self.btn_toggle_rhyme_hl.setText(f"Rhyme Highlight: {'ON' if hl_rhymes else 'OFF'}")
            self.btn_toggle_rhyme_hl.blockSignals(False)

    def _on_toggle_bar_counts(self, checked: bool):
        self.studio_settings["show_gutter"] = bool(checked)
        self.btn_toggle_bar_counts.setText(f"Syllables: {'ON' if checked else 'OFF'}")
        self.lyric_editor.apply_settings(self.studio_settings)
        self.save_profile_settings()

    def _on_toggle_rhyme_highlighting(self, checked: bool):
        self.studio_settings["highlight_rhymes"] = bool(checked)
        self.btn_toggle_rhyme_hl.setText(f"Rhyme Highlight: {'ON' if checked else 'OFF'}")
        self.lyric_editor.apply_settings(self.studio_settings)
        self.save_profile_settings()

    def open_fullscreen_lyric_preview(self):
        if not self.lyric_editor.toPlainText().strip():
            NocturneMessageBox.information(self, "Empty Lyrics", "Write some lyrics first before opening Full Screen Preview.")
            return
        seekbar = getattr(self, "beat_seekbar", None)
        if seekbar is not None:
            seekbar.set_tooltips_suppressed(True)
        try:
            dlg = FullScreenLyricPreviewDialog(self)
            dlg.showFullScreen()
            dlg.exec()
        finally:
            if seekbar is not None:
                seekbar.set_tooltips_suppressed(False)

    def open_studio_settings(self, *_args, tab: str = ""):
        # Always open as a centered frameless modal dialog
        dlg = NocturneSettingsDialog(
            self,
            current_settings=self.studio_settings,
            vault_dir=self.vault_dir,
            on_apply_callback=self._on_settings_apply,
            profiles_root=self.profiles_root,
            profile_name=self.profile_name,
        )
        if tab and tab in dlg.settings_pages:
            dlg._show_settings_section(tab)
        # Center over main window
        mw_geo = self.geometry()
        dlg.move(
            mw_geo.x() + (mw_geo.width() - dlg.width()) // 2,
            mw_geo.y() + (mw_geo.height() - dlg.height()) // 2,
        )
        dlg.exec()
        if dlg.delete_requested:
            dlg.delete_requested = False
            self.delete_active_profile()

    def _on_settings_apply(self, new_settings: dict):
        self.apply_studio_settings(new_settings)
        self.save_profile_settings()


    def _open_about_update_dialog(self):
        dlg = AboutUpdateDialog(self)
        dlg.exec()

    def load_profile_settings(self):
        loaded = dict(DEFAULT_STUDIO_SETTINGS)
        saved = read_encrypted_profile_json(self.settings_file, self.profile_dir, default={})
        if isinstance(saved, dict):
            saved = {key: value for key, value in saved.items() if key != "theme"}
            loaded.update(saved)
        self.apply_studio_settings(loaded, is_initial_load=True)

    def save_profile_settings(self):
        try:
            write_encrypted_profile_json(self.settings_file, self.studio_settings, self.profile_dir)
        except Exception:
            pass

    # --- PROFILE SETTINGS & SWITCHING ---
    def open_active_profile_settings(self):
        self.open_studio_settings(tab="profile")

    def _refresh_profile_button(self):
        self.btn_profile_cfg.setText("")
        self.btn_profile_cfg.setIcon(
            QIcon(build_rounded_avatar_pixmap(self.profile_dir, self.profile_name, 22, 7))
        )
        self.btn_profile_cfg.setIconSize(QSize(22, 22))
        self.btn_profile_cfg.setToolTip(
            f"Nocturne v{APP_VERSION} • Profile: {self.profile_name} — click to switch, right-click to edit"
        )

    def flush_profile_to_disk(self) -> bool:
        """Write pending lyric edits and settings before the key or profile changes."""
        if not self._flush_pending_track_save():
            return False
        try:
            if self.current_track_safe_name or self.lyric_editor.toPlainText().strip():
                self.save_track()
        except Exception as error:
            print(f"Could not save the active track: {error}", file=sys.stderr)
            return False
        self.save_profile_settings()
        return True

    def pause_profile_writes(self):
        self.autosave_timer.stop()
        self.realtime_vault_timer.stop()
        self._idle_timer.stop()

    def resume_profile_writes(self):
        seconds = int(self.studio_settings.get("autosave_seconds", 0) or 0)
        if seconds > 0:  # a 0 ms timer would save in a tight loop
            self.autosave_timer.start(seconds * 1000)
        self._configure_auto_lock()

    def open_profile_picker(self):
        """Profile Picker as a centred modal overlay; the app session stays open."""
        if self._switching_profile or self._retired:
            return
        if not self.flush_profile_to_disk():
            NocturneMessageBox.warning(
                self, "Switch Profile",
                "The current track could not be saved, so the profile was not switched.",
            )
            return
        self.pause_profile_writes()
        dlg = ProfileLauncherDialog(self.profiles_root, parent=self, current=self.profile_name)
        accepted = dlg.exec() == QDialog.Accepted
        # The picker may have unlocked a different profile: put our key back.
        activate_profile_key(self.profile_dir)
        if accepted and dlg.selected_profile and dlg.selected_profile != self.profile_name:
            self.switch_profile_with_transition(dlg.selected_profile)
        else:
            self.resume_profile_writes()

    def switch_profile_with_transition(self, target_profile: str):
        """Build a fresh, neutral window for the target and cross-dissolve into it.

        A new window guarantees that no lyrics, tabs, caches or settings carry over.
        """
        if self._switching_profile or target_profile == self.profile_name:
            return
        self._switching_profile = True
        snapshot = self.grab()
        self.player.stop()
        self.pause_profile_writes()
        target_dir = os.path.join(self.profiles_root, target_profile)
        try:
            activate_profile_key(target_dir)
            window = NocturneMainWindow(self.profiles_root, target_profile, self.on_switch_profile)
        except Exception as error:
            activate_profile_key(self.profile_dir)
            LEXICON.load_profile(self.profile_dir)
            self.apply_studio_settings(self.studio_settings, is_initial_load=True)
            self._switching_profile = False
            self.resume_profile_writes()
            NocturneMessageBox.critical(self, "Switch Profile", f"Could not open that profile:\n{error}")
            return
        window.setGeometry(self.geometry())
        if self.isMaximized():
            window.showMaximized()
        else:
            window.show()
        window.cross_dissolve_from(snapshot)
        window.on_window_replaced = self.on_window_replaced
        if self.on_window_replaced:
            self.on_window_replaced(window)
        self._retire()

    def cross_dissolve_from(self, snapshot: QPixmap):
        cover = QLabel(self)
        cover.setAttribute(Qt.WA_TransparentForMouseEvents)
        cover.setScaledContents(True)
        cover.setPixmap(snapshot)
        cover.setGeometry(self.rect())
        effect = QGraphicsOpacityEffect(cover)
        cover.setGraphicsEffect(effect)
        cover.show()
        cover.raise_()
        self._dissolve = QPropertyAnimation(effect, b"opacity", cover)
        self._dissolve.setDuration(320)
        self._dissolve.setStartValue(1.0)
        self._dissolve.setEndValue(0.0)
        self._dissolve.setEasingCurve(QEasingCurve.InOutQuad)
        self._dissolve.finished.connect(cover.deleteLater)
        self._dissolve.start()

    def _retire(self):
        """Close a replaced window without letting it write anything again."""
        self._retired = True
        self._switching_profile = True
        for timer in self.findChildren(QTimer):
            timer.stop()
        self._remove_idle_filter()
        self.close()
        self._dispose_when_idle()

    def _dispose_when_idle(self):
        # Deleting a QThread that is still running crashes Qt, so wait for it.
        if any(thread.isRunning() for thread in self.findChildren(QThread)):
            QTimer.singleShot(2000, self._dispose_when_idle)
        else:
            self.deleteLater()

    def _show_profile_menu(self, pos):
        """Keep profile switching available now that the player bar is transport-only."""
        menu = QMenu(self)
        switch_action = menu.addAction("Switch Profile…")
        switch_action.triggered.connect(self.open_profile_picker)
        menu.addSeparator()
        edit_action = menu.addAction("Edit Profile…")
        edit_action.triggered.connect(self.open_active_profile_settings)
        menu.exec(self.btn_profile_cfg.mapToGlobal(pos))

    def _leave_to_launcher(self):
        """Close without saving (already flushed or deleted) and show the picker."""
        self._retired = True
        for timer in self.findChildren(QTimer):
            timer.stop()
        self._remove_idle_filter()
        self.switch_requested = True
        self.close()
        self.on_switch_profile()

    def change_active_pin(self, new_pin: str | None):
        if not self.flush_profile_to_disk():
            raise nsec.RekeyError("The current track could not be saved, so the PIN was not changed.")
        self.pause_profile_writes()
        try:
            reencrypt_entire_profile(self.profile_dir, new_pin)
        finally:
            LEXICON.load_profile(self.profile_dir)
            self._home_stats_cache = {}
            self.resume_profile_writes()

    def rename_active_profile(self, new_name: str) -> int:
        if not self.flush_profile_to_disk():
            raise OSError("The current track could not be saved, so the profile was not renamed.")
        self.pause_profile_writes()
        old_dir = self.profile_dir
        new_dir = os.path.join(self.profiles_root, new_name)
        try:
            os.rename(old_dir, new_dir)
            try:
                unreadable = rekey_moved_profile(old_dir, new_dir)
            except Exception:
                os.rename(new_dir, old_dir)
                activate_profile_key(old_dir)
                raise
            self.profile_name = new_name
            self.profile_dir = new_dir
            self.vault_dir = os.path.join(new_dir, "tracks_vault")
            self.settings_file = os.path.join(new_dir, "settings.json")
            LEXICON.load_profile(new_dir)
            self._home_stats_cache = {}
            self.load_vault_list(select_filename=self.current_track_safe_name)
            self._refresh_home_identity(randomize=False)
            self._refresh_profile_button()
            return unreadable
        finally:
            self.resume_profile_writes()

    def delete_active_profile(self):
        self.pause_profile_writes()
        self._retired = True  # nothing may recreate files in the deleted folder
        self.player.stop()
        self.player.setSource(QUrl())
        try:
            shutil.rmtree(self.profile_dir)
        except OSError as error:
            NocturneMessageBox.critical(self, "Delete Profile", f"Some files could not be deleted:\n{error}")
        _SESSION_KEYS.pop(_session_id(self.profile_dir), None)
        self._leave_to_launcher()

    # --- IDLE AUTO-LOCK (screen lock for PIN-protected profiles) ---
    def _configure_auto_lock(self):
        minutes = int(self.studio_settings.get("auto_lock_minutes", 0) or 0)
        app = QApplication.instance()
        self._idle_timer.stop()
        self._remove_idle_filter()
        if minutes > 0 and not self._retired and is_profile_locked(self.profile_dir):
            self._idle_filter.interval_ms = minutes * 60_000
            app.installEventFilter(self._idle_filter)
            self._idle_timer.start(minutes * 60_000)

    def _remove_idle_filter(self):
        app = QApplication.instance()
        if app:
            app.removeEventFilter(self._idle_filter)

    def _auto_lock(self):
        if self._retired or self._switching_profile:
            return
        if DriveTask.active:
            self._idle_timer.start(60_000)
            return
        # Close open dialogs first, then lock once their event loops have unwound.
        if QApplication.activeModalWidget() is not None:
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget, QDialog) and widget.isVisible():
                    widget.reject()
            self._idle_timer.start(500)
            return
        if not self.flush_profile_to_disk():
            self._idle_timer.start(60_000)  # never hide work that isn't saved
            return
        self.pause_profile_writes()
        self._remove_idle_filter()
        self.player.stop()
        meta = get_profile_meta(self.profile_dir)
        app = QApplication.instance()
        quit_on_close = app.quitOnLastWindowClosed()
        app.setQuitOnLastWindowClosed(False)
        self.hide()
        dlg = PinPromptDialog(
            None, self.profile_name, meta.get("pin_hash"), meta.get("pin_style", 0),
            cancel_text="Switch Profile",
        )
        unlocked = dlg.exec() == QDialog.Accepted
        app.setQuitOnLastWindowClosed(quit_on_close)
        if unlocked:
            self.show()
            self.resume_profile_writes()
        else:
            self._leave_to_launcher()

    # --- LEXICON & SLANG ACTIONS ---
    def _warm_rhyme_index(self):
        # builds in the background; does nothing slow if the index is already current
        threading.Thread(target=warm_up_rhyme_index, daemon=True).start()

    def _on_lexicon_updated(self):
        self._rhyme_lookup_cache.clear()
        self._last_inspected_word = ""
        self._warm_rhyme_index()
        self.lyric_editor.run_analysis()
        # A freshly added slang word or pack should show up in the open list.
        word = str(getattr(self, "_last_lookup_word", "") or "").strip()
        if word and getattr(self, "rhyme_workspace", None) is not None and self.rhyme_workspace.isVisible():
            self.lookup_rhyme_word(word, from_live=True, force_refresh=True)

    def open_lexicon_manager(self, section: str | None = None):
        """Open the Tools tab on the Lexicon add-ons page."""
        self.show_workspace_page("tools")
        addons = getattr(self, "lexicon_addons", None)
        if addons is None:
            return
        addons.refresh_lists()
        addons.show_section(section or "browse")

    def quick_add_slang_word(self, word: str):
        meaning, ok = QInputDialog.getText(
            self,
            "Add Custom Slang",
            f"Enter slang meaning or wordplay note for '{word}':"
        )
        if ok and meaning.strip():
            LEXICON.add_custom_slang(word, meaning.strip(), "CUSTOM SLANG")
            if getattr(self, "lexicon_addons", None) is not None:
                self.lexicon_addons.refresh_lists()
            self.lyric_editor.run_analysis()
            self.lookup_rhyme_word(word)

    def set_word_pronunciation(self, word: str):
        clean = re.sub(r"^[^A-Za-z0-9']+|[^A-Za-z0-9']+$", "", word or "")
        if not clean:
            return
        current = LEXICON.pron_overrides.get(clean.lower(), {}).get("spec", "")
        spec, ok = QInputDialog.getText(
            self,
            "How do you say it?",
            f"How do you pronounce '{clean}'?\n\n"
            "Type a respelling or a word it sounds like (e.g.  nite  or  sounds like fight),\n"
            "or ARPAbet (e.g.  N AY1 T).  Leave empty to reset to the default.",
            text=current,
        )
        if not ok:
            return
        if not spec.strip():
            LEXICON.remove_pronunciation(clean)
        elif not LEXICON.set_pronunciation(clean, spec):
            NocturneMessageBox.warning(self, "Pronunciation", f"Couldn't understand '{spec}'. Try a respelling like 'nite'.")
            return
        self.lyric_editor.run_analysis()
        self.lookup_rhyme_word(clean)

    # --- RHYME & ANALYSIS ---
    def update_stats_badges(self, result: dict):
        self._last_analysis_result = result
        self.stat_rhymes.setText(f"RHYMES: {result['total_rhymes']}")
        self.sync_rhyme_dots(result.get("tokens", []))
        self._update_overview_counts()
        self._schedule_analysis_refresh()

    def _on_editor_solo_changed(self, group_idx: int | None):
        self.solo_rhyme_group = group_idx
        if group_idx is None:
            self.rhyme_badge.setText("Rhymes:")
            self.rhyme_badge.setStyleSheet("color: #8E939E; font-size: 11px; font-weight: 600;")
        else:
            self.rhyme_badge.setText(f"Solo G{group_idx + 1}:")
            self.rhyme_badge.setStyleSheet("color: #EFEDFC; font-size: 11px; font-weight: 800;")
        self.sync_rhyme_dots(self.lyric_editor.token_map)

    def toggle_rhyme_solo(self, group_idx: int | None):
        ed = getattr(self, "lyric_editor", None)
        if ed is None:
            return
        target = None if (group_idx is None or ed.solo_rhyme_group == group_idx) else group_idx
        ed.set_solo_group(target)

    

    def jump_to_rhyme_group(self, group_idx: int):
        tokens = self.lyric_editor.token_map
        matches = [
            t for t in tokens
            if t["rhyme_group"] is not None and t["color_idx"] == group_idx
        ]
        if not matches:
            return

        cur_pos = self.lyric_editor.textCursor().position()
        next_tok = next((t for t in matches if t["start"] > cur_pos), matches[0])

        cursor = self.lyric_editor.textCursor()
        cursor.setPosition(next_tok["start"])
        cursor.setPosition(next_tok["end"], QTextCursor.KeepAnchor)
        self.lyric_editor.setTextCursor(cursor)
        self.lyric_editor.ensureCursorVisible()
        self.lyric_editor.setFocus()

    def sync_rhyme_dots(self, tokens: list[dict]):
        if not hasattr(self, "rhyme_dots"):
            return
        any_rhyme_active = False

        for idx, dot in enumerate(self.rhyme_dots):
            grp_tokens = [
                t for t in tokens
                if t["rhyme_group"] is not None and t["color_idx"] == idx
            ]
            has_words = len(grp_tokens) > 0
            if has_words:
                any_rhyme_active = True

            # Jika warna yang sedang di-Solo sudah tiada dalam teks, matikan Solo secara automatik
            ed = getattr(self, "lyric_editor", None)
            if not has_words and ed is not None and ed.solo_rhyme_group == idx:
                ed.set_solo_group(None)
                return

            dot.setVisible(has_words)
            samples = [t["word"] for t in grp_tokens]
            dot.update_state(
                word_count=len(grp_tokens),
                sample_words=samples,
                is_solo=(self.solo_rhyme_group == idx),
            )

        self.rhyme_badge.setVisible(any_rhyme_active)

    @staticmethod
    def _extract_bar_end_word(block_text: str) -> str:
        stripped = block_text.strip()
        if not stripped:
            return ""
        # Abaikan header struktur lagu seperti [Verse 1], [Chorus], dll.
        if stripped.startswith("[") and stripped.endswith("]") and not re.match(r"^\[\d{1,2}:\d{2}\]$", stripped):
            return ""
        # Buang timestamp [MM:SS] sebelum ambil perkataan hujung bar
        cleaned = re.sub(r"\[\d{1,2}:\d{2}\]", " ", stripped)
        words = re.findall(r"[A-Za-z0-9'-]+", cleaned)
        if not words:
            return ""
        return re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", words[-1])

    def _paint_live_rhyme_icon(self, active: bool):
        """Keep the bolt white while live sync is on; checkable icons never tint."""
        if not hasattr(self, "btn_rhyme_live"):
            return
        self.btn_rhyme_live.setIcon(
            build_stroke_icon("bolt", "#FFFFFF" if active else "#8E939E", "#FFFFFF", 12)
        )

    def _on_live_rhyme_toggled(self, checked: bool):
        if getattr(self, "_is_restoring_ui_state", False):
            return
        self.studio_settings["live_rhyme_enabled"] = bool(checked)
        self.save_profile_settings()

    def on_editor_cursor_word_changed(self, word: str, force_refresh: bool = False):
        if hasattr(self, "btn_live_rhyme") and self.btn_live_rhyme.isChecked():
            if len(word) < 3 and not force_refresh:
                return  # probably still typing
            self.lookup_rhyme_word(word, from_live=True, force_refresh=force_refresh)

    def _tick_rhyme_spinner(self):
        self._rhyme_spin_idx = (self._rhyme_spin_idx + 1) % len(self._rhyme_spin_frames)
        self.lbl_rhyme_loading.setText(self._rhyme_spin_frames[self._rhyme_spin_idx])

    def set_rhyme_loading(self, active: bool):
        if active:
            if not self._rhyme_spin_timer.isActive():
                self._rhyme_spin_idx = 0
                self.lbl_rhyme_loading.setText(self._rhyme_spin_frames[0])
                self.lbl_rhyme_loading.setVisible(True)
                self._rhyme_spin_timer.start()
        else:
            self._rhyme_spin_timer.stop()
            self.lbl_rhyme_loading.setVisible(False)

    def _on_rhyme_worker_finished(self, worker, job_id: int):
        self._cleanup_worker(worker)
        if job_id == self._rhyme_lookup_job_id:
            self.set_rhyme_loading(False)

    def check_github_updates(self, silent: bool = False, dialog=None):
        if getattr(self, "_update_check_running", False):
            return
        self._update_check_running = True
        self._update_check_silent = silent
        if dialog is not None:
            dialog.btn_check_update.setEnabled(False)
            dialog.btn_check_update.setText("Checking GitHub...")
        elif hasattr(self, "btn_check_update"):
            self.btn_check_update.setEnabled(False)
            self.btn_check_update.setText("Checking GitHub...")

        worker = GitHubUpdateCheckWorker()
        worker.check_done.connect(lambda info: self._on_github_update_checked(info, dialog))
        self._active_workers.append(worker)
        worker.finished.connect(lambda wk=worker: self._cleanup_worker(wk))
        worker.start()

    def _on_github_update_checked(self, info: dict, dialog=None):
        self._update_check_running = False
        if dialog is not None:
            dialog.btn_check_update.setEnabled(True)
        elif hasattr(self, "btn_check_update"):
            self.btn_check_update.setEnabled(True)
        silent = getattr(self, "_update_check_silent", False)

        if not info.get("ok"):
            if dialog is not None:
                dialog.btn_check_update.setText("↻ Check for Updates")
            elif hasattr(self, "btn_check_update"):
                self.btn_check_update.setText("↻ Check for Updates")
            if not silent:
                target = dialog if dialog is not None else self
                NocturneMessageBox.warning(
                    target,
                    "Update Check Failed",
                    f"Could not connect to GitHub Releases.\n\nDetails: {info.get('error', 'Unknown error')}",
                )
            return

        if info.get("has_update"):
            self._latest_release_info = info
            tag = info.get("latest_tag", "New")
            if dialog is not None:
                dialog.version_pill.setText(f"▲ {tag} AVAILABLE")
                if hasattr(dialog, "release_notes_lbl"):
                    dialog.version_pill.setStyleSheet(
                        "background: #232529; color: #C9C4E8; border-radius: 8px; "
                        "padding: 4px 8px; font-size: 11px; font-weight: 700;"
                    )
                    notes = (info.get("notes") or "").strip()
                    if notes:
                        dialog.release_notes_lbl.setText(notes[:600])
                else:
                    dialog.version_pill.setStyleSheet("""
                        background-color: #232529;
                        border: 1px solid #5B5478;
                        color: #FFFFFF;
                        border-radius: 4px;
                        padding: 2px 6px;
                        font-family: 'Consolas', monospace;
                        font-size: 10px;
                        font-weight: 800;
                    """)
                dialog.btn_check_update.setText(f"▼ Install {tag}")
            elif hasattr(self, "lbl_ver_pill"):
                self.lbl_ver_pill.setText(f"▲ {tag} AVAILABLE")
                self.lbl_ver_pill.setStyleSheet("""
                    background-color: #232529;
                    border: 1px solid #5B5478;
                    color: #FFFFFF;
                    border-radius: 4px;
                    padding: 2px 6px;
                    font-family: 'Consolas', monospace;
                    font-size: 10px;
                    font-weight: 800;
                """)
                self.btn_check_update.setText(f"▼ Install {tag}")
            if not silent:
                self._prompt_install_github_update(info, dialog)
        else:
            if dialog is not None:
                dialog.btn_check_update.setText("✓ Up to Date")
                QTimer.singleShot(4000, lambda: dialog.btn_check_update.setText("↻ Check for Updates"))
            elif hasattr(self, "btn_check_update"):
                self.btn_check_update.setText("✓ Up to Date")
                QTimer.singleShot(4000, lambda: self.btn_check_update.setText("↻ Check for Updates"))
            if not silent:
                target = dialog if dialog is not None else self
                NocturneMessageBox.information(
                    target,
                    "Nocturne Up to Date",
                    f"You are running the latest version of Nocturne (v{APP_VERSION}).",
                )

    def _prompt_install_github_update(self, info: dict, dialog=None):
        tag = info.get("latest_tag", "")
        notes = info.get("notes", "")
        asset_url = info.get("asset_url", "")
        html_url = info.get("html_url", f"https://github.com/{GITHUB_REPO}/releases")

        target = dialog if dialog is not None else self
        msg = NocturneMessageBox(target)
        msg.setWindowTitle(f"Update Available — {tag}")
        msg.setIcon(QMessageBox.Information)
        msg.setText(f"A new version of Nocturne ({tag}) is available!\nCurrent version: v{APP_VERSION}")
        msg.setInformativeText(f"Release Notes:\n{notes[:600]}")

        btn_install = msg.addButton(
            "Download & Install" if asset_url else "Open GitHub Release",
            QMessageBox.AcceptRole,
        )
        msg.addButton("Later", QMessageBox.RejectRole)
        msg.exec()

        if msg.clickedButton() != btn_install:
            return

        if not asset_url:
            QDesktopServices.openUrl(QUrl(html_url))
            return

        self._start_github_asset_download(info, dialog)

    def _start_github_asset_download(self, info: dict, dialog=None):
        asset_url = info["asset_url"]
        asset_name = info.get("asset_name") or "Nocturne_update.exe"
        dest_path = os.path.join(tempfile.gettempdir(), asset_name)

        if dialog is not None:
            dialog.btn_check_update.setEnabled(False)
            dialog.btn_check_update.setText("Downloading 0%...")
        elif hasattr(self, "btn_check_update"):
            self.btn_check_update.setEnabled(False)
            self.btn_check_update.setText("Downloading 0%...")

        dl_worker = GitHubUpdateDownloadWorker(asset_url, dest_path)
        if dialog is not None:
            dl_worker.progress.connect(lambda pct: dialog.btn_check_update.setText(f"Downloading {pct}%..."))
        elif hasattr(self, "btn_check_update"):
            dl_worker.progress.connect(lambda pct: self.btn_check_update.setText(f"Downloading {pct}%..."))
        dl_worker.download_done.connect(lambda ok, res: self._on_github_download_done(ok, res, info, dialog))
        self._active_workers.append(dl_worker)
        dl_worker.finished.connect(lambda wk=dl_worker: self._cleanup_worker(wk))
        dl_worker.start()

    def _on_github_download_done(self, ok: bool, result: str, info: dict, dialog=None):
        if dialog is not None:
            dialog.btn_check_update.setEnabled(True)
            dialog.btn_check_update.setText("↻ Check for Updates")
        elif hasattr(self, "btn_check_update"):
            self.btn_check_update.setEnabled(True)
            self.btn_check_update.setText("↻ Check for Updates")

        if not ok:
            target = dialog if dialog is not None else self
            NocturneMessageBox.warning(target, "Download Failed", f"Failed to download update:\n{result}")
            return

        if getattr(sys, "frozen", False) and result.lower().endswith(".exe"):
            target = dialog if dialog is not None else self
            NocturneMessageBox.information(
                target,
                "Ready to Install",
                "Update downloaded! Nocturne will now close and open the installer.",
            )
            # Run the installer itself. Never copy it over Nocturne.exe.
            app_dir = os.path.dirname(sys.executable)
            env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            try:
                subprocess.Popen([result, f"/DIR={app_dir}"], env=env)
            except OSError as exc:
                NocturneMessageBox.warning(target, "Update Failed", f"Could not start the installer:\n{exc}")
                return
            self.close()  # saves the track and exits
        else:
            NocturneMessageBox.information(
                target,
                "Update Downloaded",
                f"Update saved to:\n{result}\n\nOpening folder now.",
            )
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(result)))

        downloaded_file = result
        # Jika dijalankan sebagai .exe (PyInstaller frozen) dan asset ialah .exe
        if getattr(sys, "frozen", False) and downloaded_file.lower().endswith(".exe"):
            current_exe = sys.executable
            bat_path = os.path.join(tempfile.gettempdir(), "nocturne_self_update.bat")
            bat_code = (
                "@echo off\r\n"
                "timeout /t 2 /nobreak >nul\r\n"
                f'move /y "{downloaded_file}" "{current_exe}"\r\n'
                f'start "" "{current_exe}"\r\n'
                'del "%~f0"\r\n'
            )
            with open(bat_path, "w", encoding="utf-8") as bf:
                bf.write(bat_code)

            NocturneMessageBox.information(
                target,
                "Ready to Restart",
                "Update downloaded! Nocturne will now close, apply the update, and restart automatically.",
            )
            subprocess.Popen(["cmd", "/c", bat_path], creationflags=0x08000000)
            QApplication.quit()
        else:
            # Jika dijalankan dari Python source (.py) atau asset ialah .zip
            NocturneMessageBox.information(
                target,
                "Update Downloaded",
                f"Update saved to:\n{downloaded_file}\n\nOpening folder now.",
            )
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(downloaded_file)))

    def lookup_rhyme_word(self, word: str, from_live: bool = False, force_refresh: bool = False):
        w = word.strip()
        if not w:
            return
        w_key = w.lower()
        if from_live and not force_refresh and w_key == self._last_inspected_word:
            return
        if not from_live:
            # A deliberate lookup should land where it can actually be seen.
            self._focus_rhyme_tab()

        cached_res = self._rhyme_lookup_cache.get(w_key)
        if cached_res is not None and (cached_res.get("slant") or not is_rhyme_index_ready()):
            self.set_rhyme_loading(False)
            self._apply_rhyme_lookup_result(w, from_live, cached_res)
            return

        self._rhyme_lookup_job_id += 1
        job_id = self._rhyme_lookup_job_id
        self.set_rhyme_loading(True)
        worker = RhymeLookupWorker(job_id, w, from_live)
        worker.lookup_done.connect(self._on_async_rhyme_lookup_done)
        self._active_workers.append(worker)
        worker.finished.connect(lambda wk=worker, jid=job_id: self._on_rhyme_worker_finished(wk, jid))
        worker.start()

    def _on_async_rhyme_lookup_done(self, job_id: int, word: str, from_live: bool, data: dict):
        if len(self._rhyme_lookup_cache) > 120:
            self._rhyme_lookup_cache.clear()
        self._rhyme_lookup_cache[word.lower()] = data
        if job_id != self._rhyme_lookup_job_id:
            return
        self._apply_rhyme_lookup_result(word, from_live, data)

    def _apply_rhyme_lookup_result(self, word: str, from_live: bool, data: dict):
        self._last_inspected_word = word.lower()
        self._last_lookup_word = str(data.get("word") or word).strip()
        syllables = int(data.get("syllables") or 0)
        lang = str(data.get("lang") or "EN").upper()
        self.inspected_meta.setText(
            f"{self._last_lookup_word}  •  {syllables} syl  •  {lang}"
        )

        # Keep the search field showing the word whose results are on screen.
        if hasattr(self, "rhyme_search") and not self.rhyme_search.hasFocus():
            if self.rhyme_search.text().strip().lower() != self._last_lookup_word.lower():
                self.rhyme_search.blockSignals(True)
                self.rhyme_search.setText(self._last_lookup_word)
                self.rhyme_search.blockSignals(False)

        en_items = list(data.get("perfect_en") or [])
        bm_items = list(data.get("perfect_bm") or [])
        pack_items = list(data.get("perfect_custom") or [])
        slant_items = list(data.get("slant") or [])

        # Masukkan slant [near] ke dalam EN & halaman awal ALL supaya terus kelihatan dalam pil
        en_with_slant = list(dict.fromkeys(en_items[:40] + slant_items + en_items[40:]))

        # Exact matches lead so the grid reads strongest-first; [near] entries
        # follow once the exact stack runs out.
        primary_exact = en_items[:6] + bm_items[:6] + pack_items[:6]
        rest_items = en_items[6:] + bm_items[6:] + pack_items[6:]
        all_items = list(dict.fromkeys(primary_exact + rest_items + slant_items))

        self._rhyme_buckets = {
            "ALL": all_items[:150],
            "EN": en_with_slant[:120],
            "BM": bm_items[:120],
            "PACKS": pack_items[:120],
            "SLANT": slant_items[:120],
        }
        self._rhyme_page = 0
        self._refresh_rhyme_list()

    def _set_rhyme_filter(self, key: str):
        self._rhyme_filter = key
        chip = getattr(self, "_rhyme_chips", {}).get(key)
        if chip is not None and not chip.isChecked():
            chip.setChecked(True)
        self._rhyme_page = 0
        self._refresh_rhyme_list()

    def _prev_rhyme_page(self):
        if self._rhyme_page > 0:
            self._rhyme_page -= 1
            self._refresh_rhyme_list()

    def _next_rhyme_page(self):
        items = self._rhyme_buckets.get(self._rhyme_filter, [])
        total_pages = max(1, math.ceil(len(items) / self._rhyme_page_size))
        if self._rhyme_page + 1 < total_pages:
            self._rhyme_page += 1
            self._refresh_rhyme_list()

    def _on_rhyme_grid_resized(self):
        """Debounce viewport changes so one page always fills the viewer."""
        if not hasattr(self, "list_rhymes"):
            return
        timer = getattr(self, "_rhyme_capacity_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(60)
            timer.timeout.connect(self._sync_rhyme_page_capacity)
            self._rhyme_capacity_timer = timer
        timer.start()

    def _sync_rhyme_page_capacity(self):
        grid = getattr(self, "list_rhymes", None)
        if grid is None or not grid.isVisible():
            return
        viewport = grid.viewport()
        # Mirror the grid's own cell width so the column count is exact.
        cell = max(48, grid._delegate._cell.width())
        columns = max(1, viewport.width() // cell)
        # A page must never end in a hidden column: Qt wraps to the next column
        # only while the row fits strictly inside the viewport, so a height that
        # is an exact multiple of the row height holds one row fewer.
        row_h = RhymeRowDelegate.ROW_HEIGHT
        rows = max(2, (viewport.height() - 1) // row_h)
        capacity = max(4, rows * columns)
        previous = getattr(self, "_rhyme_page_size", capacity)
        if capacity == previous:
            return
        first = getattr(self, "_rhyme_page", 0) * previous
        self._rhyme_page_size = capacity
        self._rhyme_page = first // capacity
        self._refresh_rhyme_list()

    def _refresh_rhyme_list(self):
        items = self._rhyme_buckets.get(self._rhyme_filter, [])
        total_items = len(items)
        total_pages = max(1, math.ceil(total_items / self._rhyme_page_size))
        self._rhyme_page = max(0, min(self._rhyme_page, total_pages - 1))

        start_idx = self._rhyme_page * self._rhyme_page_size
        page_slice = items[start_idx : start_idx + self._rhyme_page_size]

        self._update_rhyme_chip_counts()

        self.list_rhymes.setUpdatesEnabled(False)
        try:
            self.list_rhymes.clear()
            for entry in page_slice:
                word, meta = self._split_rhyme_label(entry)
                if not word:
                    continue
                item = QListWidgetItem(word)
                item.setData(Qt.UserRole, word)
                item.setData(Qt.UserRole + 1, meta)
                # The grid is too dense for wordplay notes; keep them in the tip.
                tip = re.sub(r"\s*\[\s*\d+\s*%\s*\]\s*$", "", str(entry)).strip()
                if not tip:
                    tip = word
                if meta and meta not in tip:
                    tip = f"{tip}  ·  {meta}"
                item.setToolTip(tip)
                self.list_rhymes.addItem(item)
        finally:
            self.list_rhymes.setUpdatesEnabled(True)

        has_items = self.list_rhymes.count() > 0
        self.list_rhymes.setVisible(has_items)
        self.rhyme_empty.setVisible(not has_items)

        if hasattr(self, "lbl_rhyme_page"):
            self.lbl_rhyme_page.setText(f"{self._rhyme_page + 1} / {total_pages}")
            self.lbl_rhyme_page.setToolTip(f"{total_items} matches")
            self.btn_rhyme_prev.setEnabled(self._rhyme_page > 0)
            self.btn_rhyme_next.setEnabled((self._rhyme_page + 1) < total_pages)

    def insert_rhyme_into_editor(self, item: QListWidgetItem):
        word = str(item.data(Qt.UserRole) or "").strip()
        if not word:
            word = self._split_rhyme_label(item.text())[0]
        if not word:
            return
        # A picked rhyme is a lyric edit: bring the editor forward first, so the
        # word lands where the writer can see it even from Analysis or Tools.
        stack = getattr(self, "center_stack", None)
        if stack is not None and stack.currentWidget() is not getattr(self, "lyric_page", None):
            self.show_workspace_page("editor")
        cursor = self.lyric_editor.textCursor()
        # A pick is a word, not a suffix: pad a caret parked mid-word.
        lead = ""
        if not cursor.atBlockStart():
            probe = QTextCursor(cursor)
            probe.movePosition(QTextCursor.PreviousCharacter, QTextCursor.KeepAnchor)
            lead = "" if probe.selectedText().isspace() else " "
        cursor.insertText(lead + word + " ")
        self.lyric_editor.setTextCursor(cursor)
        self.lyric_editor.ensureCursorVisible()
        self.lyric_editor.setFocus(Qt.OtherFocusReason)

    # --- RHYME TAB: tab switching, search, selection ---

    def set_right_sidebar_tab(self, key: str):
        if not hasattr(self, "right_tabs") or not hasattr(self, "inspector_stack"):
            return
        key = "rhyme" if key == "rhyme" else "inspector"
        self.right_tabs.set_current(key)
        on_rhyme = key == "rhyme"
        if hasattr(self, "rhyme_workspace"):
            self.rhyme_workspace.setVisible(on_rhyme)
        self.inspector_stack.setVisible(not on_rhyme)

    def _on_right_tab_changed(self, key: str):
        self.set_right_sidebar_tab(key)

    def _focus_rhyme_tab(self):
        """Reveal the right rail on its Rhyme tab without moving keyboard focus."""
        if not getattr(self, "_right_sidebar_visible", True):
            self.set_right_sidebar_visible(True, persist=False)
        self.set_right_sidebar_tab("rhyme")

    def _on_rhyme_search_changed(self, text: str):
        if not hasattr(self, "_rhyme_search_timer"):
            return
        self._rhyme_search_timer.stop()
        if not text.strip():
            self._rhyme_buckets = {key: [] for key in self._rhyme_buckets}
            self._rhyme_page = 0
            self._last_inspected_word = ""
            self._last_lookup_word = ""
            if hasattr(self, "inspected_meta"):
                self.inspected_meta.setText("No word selected")
            self._refresh_rhyme_list()
            return
        self._rhyme_search_timer.start()

    def _run_rhyme_search(self):
        if not hasattr(self, "rhyme_search"):
            return
        word = self.rhyme_search.text().strip()
        if word:
            self.lookup_rhyme_word(word, from_live=True, force_refresh=True)

    def _split_rhyme_label(self, raw: str) -> tuple[str, str]:
        """Split an engine entry ("blight [99%]", "cyb [near] [95%]") for the grid."""
        text = str(raw or "").strip()
        base = text
        while True:
            cleaned = re.sub(
                r"\s*(?:[·•]\s*\d+\s*s?|\[[^\]]*\]|\(slang\)|🔥)\s*$", "", base
            )
            if cleaned == base:
                break
            base = cleaned
        word = base.strip() or text
        tags = [tag.strip() for tag in re.findall(r"\[([^\]]*)\]", text)]
        percent = next((tag for tag in reversed(tags) if tag.endswith("%")), "")
        if not percent:
            return word, ""
        near = any(tag.lower() == "near" for tag in tags)
        return word, ("~" + percent if near else percent)

    def _update_rhyme_chip_counts(self):
        labels = getattr(self, "_rhyme_chip_labels", {})
        for key, chip in getattr(self, "_rhyme_chips", {}).items():
            label = labels.get(key, key)
            count = len(self._rhyme_buckets.get(key, []))
            chip.setText(f"{label} {count}")
            chip.setToolTip(f"{label}: {count} matches")
        self._sync_rhyme_chip_height()

    def _sync_rhyme_chip_height(self):
        """Grow the pill row to two lines when wider counts force a wrap."""
        host = getattr(self, "_rhyme_chip_host", None)
        flow = getattr(self, "_rhyme_chip_layout", None)
        if host is None or flow is None:
            return
        width = host.width() or 208
        host.setMinimumHeight(flow.heightForWidth(width))

    def toggle_loop(self):
        self.is_looping = self.btn_loop.isChecked()
        self.player.setLoops(QMediaPlayer.Infinite if self.is_looping else 1)
        self._update_loop_button_state()

    # --- VAULT STORAGE, TIMESTAMPS & VAULT SEARCH ---
    def _sanitize_track_filename(self, title: str) -> str:
        safe = "".join(c for c in title if c.isalnum() or c in (" ", "_", "-")).strip()
        return safe or "Untitled_Track"

    def save_track(self):
        prev_safe = getattr(self, "current_track_safe_name", None)
        title = self.track_title_input.text().strip()
        if not title:
            # An empty title is not a name: saving one would rename the track to
            # "Untitled_Track" while it is being retyped. Keep the stored name,
            # and leave a brand-new sheet unwritten until it holds something.
            if prev_safe:
                title = prev_safe
            elif self._sheet_has_content():
                title = "Untitled_Track"
            else:
                return
        base_safe = self._sanitize_track_filename(title)
        old_filepath = os.path.join(self.vault_dir, f"{prev_safe}.json") if prev_safe else None

        safe_name = base_safe
        filepath = os.path.join(self.vault_dir, f"{safe_name}.json")

        # Jika sedang rename trek sedia ada dan nama baharu bertembung dengan fail lain, elak tindih fail lain
        if prev_safe and prev_safe != safe_name and os.path.exists(filepath):
            idx = 2
            while os.path.exists(os.path.join(self.vault_dir, f"{base_safe}_{idx}.json")):
                idx += 1
            safe_name = f"{base_safe}_{idx}"
            filepath = os.path.join(self.vault_dir, f"{safe_name}.json")

        now_dt = datetime.now()
        now_str = now_dt.strftime("%d %b %Y • %I:%M %p")

        created_at = self.current_track_created_at
        source_for_meta = old_filepath if (old_filepath and os.path.exists(old_filepath)) else filepath
        if not created_at and source_for_meta and os.path.exists(source_for_meta):
            old_data = read_encrypted_profile_json(source_for_meta, self.profile_dir, default={}) or {}
            created_at = old_data.get("created_at")
        if not created_at:
            created_at = now_str
        self.current_track_created_at = created_at

        # Preserve an explicit (Manual) status through normal autosaves and renames.
        status_key = ""
        status_source = old_filepath if (old_filepath and os.path.exists(old_filepath)) else filepath
        if status_source and os.path.exists(status_source):
            try:
                status_data = read_encrypted_profile_json(status_source, self.profile_dir, default={}) or {}
                raw_status = (status_data.get("status") or "").strip().lower()
                if raw_status in ("wip", "draft", "done"):
                    status_key = raw_status
            except Exception:
                status_key = ""

        payload = {
            "title": title,
            "beat_path": self.beat_path,
            "markers": self._normalize_markers(self.beat_markers),
            "beat_dur_ms": int(self.beat_duration_ms or 0),
            "lyrics": self.lyric_editor.toPlainText(),
            "line_timestamps": {
                str(index): int(time_ms)
                for index, time_ms in (self.line_timestamps or {}).items()
            },
            "lrc_section_pins": {str(k): str(v) for k, v in (self.lrc_section_pins or {}).items()},
            "stash": self.stash_editor.toPlainText(),
            "status": status_key,
            "created_at": created_at,
            "updated_at": now_str,
            "updated_iso": now_dt.isoformat(),
        }
        write_encrypted_profile_json(filepath, payload, self.profile_dir)

        # Padam fail lama jika pengguna tukar tajuk lagu sedia ada
        if old_filepath and prev_safe != safe_name and os.path.exists(old_filepath):
            try:
                os.remove(old_filepath)
            except Exception:
                pass

        # Keep the tab in place while its backing file/title changes.
        if prev_safe:
            self.track_tabs.rename(prev_safe, safe_name)
        else:
            self.track_tabs.open(safe_name)
        self.load_vault_list(select_filename=safe_name)
        self._update_close_track_action_state()
        self._sync_idle_state()

    def autosave_silent(self):
        if getattr(self, "current_track_safe_name", None) or self.lyric_editor.toPlainText().strip():
            self.save_track()

    def schedule_realtime_vault_update(self):
        if getattr(self, "_is_loading_track", False):
            return
        if hasattr(self, "realtime_vault_timer"):
            self.realtime_vault_timer.start()

    def _on_realtime_track_modified(self):
        if getattr(self, "_is_loading_track", False):
            return
        # A Home scrapbook or a title edit with no open sheet must never
        # overwrite a same-named vault file or invent a placeholder track, and
        # neither may typing and then deleting a title: a blank title is not a
        # track name, it would be stored as "Untitled_Track".
        self.save_track()

    @staticmethod
    def _vault_row_tooltip(display_title: str, timestamp_str: str) -> str:
        """Render the full title literally even when it contains <, > or &."""
        def esc(value: str) -> str:
            return (
                str(value)
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\n", "<br>")
            )
        return f"<span>{esc(display_title)}<br>Updated {esc(timestamp_str)}</span>"

    def _set_vault_row_compact(
        self,
        row,
        compact: bool,
        active: bool = False,
        update_state: bool = True,
        update_tooltip: bool = True,
    ):
        layout = getattr(row, "_vault_row_layout", None)
        if layout is None:
            return
        compact = bool(compact)
        if update_state:
            row.setProperty("compactRail", compact)
        layout.setContentsMargins(0, 0, 10, 0)
        for spacer, expanded_width in getattr(row, "_vault_row_spacers", ()):
            spacer.changeSize(
                0 if compact else expanded_width,
                0,
                QSizePolicy.Fixed,
                QSizePolicy.Minimum,
            )

        title = row._vault_title_label
        thumb = row._vault_thumb
        close_button = row._vault_close_button
        icon_slot = row._vault_icon_slot
        title.setVisible(not compact)
        close_button.setVisible(not compact)
        if compact:
            close_button.set_revealed(False)
        if update_tooltip:
            thumb.setToolTip(row._vault_title_tooltip if compact else "")

        layout.setAlignment(icon_slot, Qt.AlignLeft | Qt.AlignVCenter)
        surface = getattr(row, "_vault_surface", None)
        if surface is not None:
            surface.set_active(active)
            self._update_vault_row_surface(
                row, getattr(self, "_left_sidebar_morph_progress", 1.0)
            )
        layout.invalidate()
        row.updateGeometry()

    def _add_vault_row_widget(self, safe_name: str, display_title: str, timestamp_str: str) -> QListWidgetItem:
        item = QListWidgetItem()
        item.setData(Qt.UserRole, safe_name)
        title_tip = self._vault_row_tooltip(display_title, timestamp_str)
        item.setToolTip(title_tip)
        item.setSizeHint(QSize(0, 40))
        self.vault_list.addItem(item)

        row_w = QWidget()
        row_w.setObjectName("VaultRow")
        row_w.setStyleSheet("background: transparent;")
        row_w.setToolTip(title_tip)
        row_w._vault_surface = VaultRowSurface(
            row_w, self.left_host, self._LEFT_SIDEBAR_COMPACT_WIDTH
        )
        row_lay = QHBoxLayout(row_w)
        row_lay.setContentsMargins(0, 0, 10, 0)
        row_lay.setSpacing(0)

        icon_slot = QWidget()
        icon_slot.setFixedSize(SIDEBAR_ICON_SLOT_SIZE, SIDEBAR_ICON_SLOT_SIZE)
        icon_slot_layout = QHBoxLayout(icon_slot)
        icon_slot_layout.setContentsMargins(0, 0, 0, 0)
        icon_slot_layout.setAlignment(Qt.AlignCenter)
        thumb = QLabel()
        thumb.setObjectName("VaultRowThumb")
        thumb.setFixedSize(26, 26)
        thumb.setPixmap(create_track_thumb_pixmap(26))
        thumb.setStyleSheet("background: transparent; border: none;")
        thumb.setToolTip(title_tip)
        icon_slot_layout.addWidget(thumb, 0, Qt.AlignCenter)
        row_lay.addWidget(
            icon_slot, 0, Qt.AlignLeft | Qt.AlignVCenter
        )

        # Keep the icon/title breathing room independent of the right-aligned
        # waveform gap so the title never crowds the track badge.
        row_lay.addSpacing(SIDEBAR_LABEL_GAP)
        title_gap = row_lay.itemAt(row_lay.count() - 1).spacerItem()

        title_lbl = ElidedLabel(display_title)
        title_lbl.setObjectName("VaultRowTitle")
        title_lbl.setTextFormat(Qt.PlainText)
        title_lbl.setMinimumWidth(0)
        title_lbl.setStyleSheet("color: #8E939E; font-size: 14px; font-weight: 400; background: transparent;")
        # ElidedLabel is built with its full text without setText(), so give the
        # truncated row the same full-title tooltip as the list item.
        title_lbl.setToolTip(title_tip)
        row_lay.addWidget(title_lbl, 1, Qt.AlignVCenter)

        row_lay.addSpacing(9)
        close_gap = row_lay.itemAt(row_lay.count() - 1).spacerItem()

        # Every explorer row is an open tab. Reserve the old waveform slot for
        # the close target so revealing it on hover never shifts the title.
        close_btn = TabCloseButton(f"Close tab: {display_title}", row_w)
        close_btn.setObjectName("VaultTabClose")
        close_btn.clicked.connect(lambda _checked=False, s=safe_name: self.close_track(s))
        row_lay.addWidget(close_btn, 0, Qt.AlignVCenter)

        # Enter/leave fires on the child widgets too; keep the control shown
        # while the pointer travels anywhere inside this row.
        hover_filter = _TabRowHoverFilter(row_w, close_btn)
        row_w._tab_hover_filter = hover_filter
        row_w._vault_row_layout = row_lay
        row_w._vault_title_label = title_lbl
        row_w._vault_thumb = thumb
        row_w._vault_icon_slot = icon_slot
        row_w._vault_close_button = close_btn
        row_w._vault_row_spacers = (
            (title_gap, SIDEBAR_LABEL_GAP),
            (close_gap, 9),
        )
        row_w._vault_title_tooltip = title_tip
        row_w._vault_item = item
        for hover_target in (row_w, thumb, title_lbl, close_btn):
            hover_target.installEventFilter(hover_filter)

        date_lbl = QLabel(timestamp_str)
        date_lbl.setTextFormat(Qt.PlainText)
        date_lbl.setVisible(False)
        row_lay.addWidget(date_lbl, 0, Qt.AlignVCenter)

        self.vault_list.setItemWidget(item, row_w)
        self._set_vault_row_compact(
            row_w,
            getattr(self, "_left_sidebar_compact", False),
            item.isSelected(),
        )
        return item

    def _refresh_vault_selection(self):
        for idx in range(self.vault_list.count()):
            item = self.vault_list.item(idx)
            row = self.vault_list.itemWidget(item)
            if row is None:
                continue
            lbl = row.findChild(QLabel, "VaultRowTitle")
            if lbl is not None:
                active = item.isSelected()
                self._set_vault_row_compact(
                    row,
                    getattr(self, "_left_sidebar_compact", False),
                    active,
                )
                lbl.setStyleSheet(
                    f"color: {'#FFFFFF' if active else '#8E939E'}; "
                    f"font-size: 14px; font-weight: {500 if active else 400}; background: transparent;"
                )

    def _build_tools_page(self):
        """Tools workspace: Lexicon add-ons on the fixed obsidian palette."""
        self.tools_page = QWidget()
        self.tools_page.setObjectName("ToolsPage")
        page_outer = QVBoxLayout(self.tools_page)
        page_outer.setContentsMargins(0, 0, 0, 0)
        page_outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("ToolsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("ToolsScrollBody")
        body_row = QHBoxLayout(body)
        body_row.setContentsMargins(28, 24, 28, 40)
        body_row.setSpacing(0)

        column = QWidget()
        column.setObjectName("ToolsColumn")
        column.setMaximumWidth(880)
        column.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(8)
        eyebrow = SoftWrapLabel("TOOLS")
        eyebrow.setObjectName("ToolsEyebrow")
        eyebrow.setTextFormat(Qt.PlainText)
        header.addWidget(eyebrow)
        title = SoftWrapLabel("Lexicon add-ons")
        title.setObjectName("ToolsTitle")
        title.setTextFormat(Qt.PlainText)
        title.setWordWrap(True)
        header.addWidget(title)
        hint = SoftWrapLabel(
            "Word lists, slang and wordplay notes that sharpen rhyme lookup. "
            "Everything installs inside this profile and stays available offline."
        )
        hint.setObjectName("ToolsHint")
        hint.setTextFormat(Qt.PlainText)
        hint.setWordWrap(True)
        header.addWidget(hint)
        col.addLayout(header)
        col.addSpacing(8)

        self.lexicon_addons = LexiconAddonsPage(self._on_lexicon_updated)
        col.addWidget(self.lexicon_addons)
        col.addStretch(1)

        body_row.addStretch(1)
        body_row.addWidget(column, 98)
        body_row.addStretch(1)
        scroll.setWidget(body)
        page_outer.addWidget(scroll)
    def _build_home_page(self):
        """Home dashboard: greeting, search + New Track, recent tracks, scrapbook."""
        self.home_page = QWidget()
        self.home_page.setObjectName("HomePage")
        home_outer = QVBoxLayout(self.home_page)
        home_outer.setContentsMargins(0, 0, 0, 0)
        home_outer.setSpacing(0)

        home_scroll = QScrollArea()
        home_scroll.setObjectName("HomeScroll")
        home_scroll.setWidgetResizable(True)
        home_scroll.setFrameShape(QFrame.NoFrame)
        home_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        home_body = QWidget()
        home_body.setObjectName("HomeScrollBody")
        # Centred, width-capped column, as in the reference.
        body_row = QHBoxLayout(home_body)
        body_row.setContentsMargins(28, 28, 28, 28)
        body_row.setSpacing(0)
        home_column = QWidget()
        home_column.setObjectName("HomeColumn")
        home_column.setMaximumWidth(760)
        home_layout = QVBoxLayout(home_column)
        home_layout.setContentsMargins(0, 0, 0, 0)
        home_layout.setSpacing(12)
        body_row.addStretch(1)
        body_row.addWidget(home_column, 100)
        body_row.addStretch(1)

        identity = QHBoxLayout()
        identity.setContentsMargins(0, 0, 0, 0)
        identity.setSpacing(0)
        self._home_headline_phrase = ""
        self.home_headline_lbl = HomeHeadlineLabel()
        self.home_headline_lbl.clicked.connect(self._cycle_home_headline)
        identity.addWidget(self.home_headline_lbl)
        identity.addStretch(1)
        home_layout.addLayout(identity)

        search_row = QHBoxLayout()
        search_row.setSpacing(12)
        self.home_search_input = QLineEdit()
        self.home_search_input.setPlaceholderText("Search & filter tracks...")
        self.home_search_input.setAccessibleName("Search and filter tracks")
        self.home_search_input.setFixedHeight(42)
        self.home_search_input.setClearButtonEnabled(True)
        self.home_search_input.textChanged.connect(self._on_home_search_changed)
        search_row.addWidget(self.home_search_input, 1)

        btn_home_new = QPushButton("+ New Track")
        btn_home_new.setObjectName("HomePrimaryBtn")
        btn_home_new.setFixedHeight(42)
        btn_home_new.setToolTip("Create a new track and immediately add it to the Vault")
        btn_home_new.clicked.connect(self.new_track)
        search_row.addWidget(btn_home_new)
        home_layout.addLayout(search_row)

        home_layout.addSpacing(12)
        home_layout.addWidget(QLabel("Recent Tracks", objectName="HomeSectionTitle"))
        self.home_recent_host = QWidget()
        self.home_recent_host.setObjectName("HomeRecentHost")
        self.home_recent_grid = QGridLayout(self.home_recent_host)
        self.home_recent_grid.setContentsMargins(0, 4, 0, 4)
        self.home_recent_grid.setHorizontalSpacing(16)
        self.home_recent_grid.setVerticalSpacing(16)
        self.home_recent_grid.setColumnStretch(0, 1)
        self.home_recent_grid.setColumnStretch(1, 1)
        home_layout.addWidget(self.home_recent_host)

        home_layout.addSpacing(14)
        home_layout.addWidget(QLabel("Quick Scrapbook", objectName="HomeSectionTitle"))
        scrap_hint = QLabel("Loose bars, hooks and slang ideas — autosaved with the current track.")
        scrap_hint.setObjectName("HomeHint")
        home_layout.addWidget(scrap_hint)
        home_layout.addWidget(self.stash_editor)

        home_layout.addStretch(1)
        home_scroll.setWidget(home_body)
        home_outer.addWidget(home_scroll)
        self._refresh_home_identity(randomize=True)

    @staticmethod
    def _home_headline_phrases(hour: int) -> list[str]:
        """Return the two sentence-case greeting phrases for one time-of-day slot."""
        if 0 <= hour < 5:
            return ["Nocturne hours", "Pen's sharp"]
        if 5 <= hour < 12:
            return ["Early cookups", "Wake and bake"]
        if 12 <= hour < 19:
            return ["In the lab", "Locked in"]
        return ["Hustle time", "Mic check"]

    @staticmethod
    def _format_home_headline(phrase: str, name: str) -> str:
        """Join the phrase and profile name as one sentence: Phrase, Name."""
        phrase = (phrase or "").strip()
        if phrase:
            phrase = phrase[0].upper() + phrase[1:]
        who = (name or "Writer").strip() or "Writer"
        return f"{phrase}, {who}."

    def _set_home_headline(self, phrase: str):
        if not hasattr(self, "home_headline_lbl"):
            return
        self._home_headline_phrase = phrase
        text = self._format_home_headline(phrase, self.profile_name)
        self.home_headline_lbl.setText(text)
        self.home_headline_lbl.setAccessibleName(f"Studio headline: {text}")

    def _randomize_home_headline(self):
        if not hasattr(self, "home_headline_lbl"):
            return
        options = self._home_headline_phrases(datetime.now().hour)
        if options:
            self._set_home_headline(random.choice(options))

    def _cycle_home_headline(self):
        """Swap to the other phrase in the current slot, never to a stale slot."""
        if not hasattr(self, "home_headline_lbl"):
            return
        options = self._home_headline_phrases(datetime.now().hour)
        if not options:
            return
        current = getattr(self, "_home_headline_phrase", "")
        if current in options:
            self._set_home_headline(options[(options.index(current) + 1) % len(options)])
        else:
            self._set_home_headline(random.choice(options))

    def _refresh_home_identity(self, randomize: bool = True):
        """Rebuild the combined headline for launch, Home entry and profile rename."""
        if not hasattr(self, "home_headline_lbl"):
            return
        current = getattr(self, "_home_headline_phrase", "")
        if randomize or not current:
            self._randomize_home_headline()
        else:
            self._set_home_headline(current)

    def show_workspace_page(self, page: str):
        """Switch the centre column: Home dashboard, lyric project list or editor."""
        if not hasattr(self, "center_stack"):
            return
        if page == "settings":
            self.open_studio_settings()
            return
        if page == "home":
            self._refresh_home_identity(randomize=True)
            self.refresh_home_recent()
            self.center_stack.setCurrentWidget(self.home_page)
        elif page == "analysis":
            self.center_stack.setCurrentWidget(self.analysis_page)
        elif page == "tools":
            if hasattr(self, "lexicon_addons"):
                self.lexicon_addons.refresh_lists()
            self.center_stack.setCurrentWidget(self.tools_page)
        elif page == "editor":
            self.center_stack.setCurrentWidget(self.lyric_page)
            ed = getattr(self, "lyric_editor", None)
            if ed is not None:
                ed.update_gutter_width(0)
                ed.viewport().update()
                ed.setFocus()
        else:  # "lyrics" — the project list
            if hasattr(self, "lyric_list_page"):
                self.refresh_lyric_list()
                self.center_stack.setCurrentWidget(self.lyric_list_page)
        if getattr(self, "nav_home", None) is not None and getattr(self, "nav_lyrics", None) is not None:
            self._sync_nav_highlight()
        self._update_lyrics_inspector_visibility()
        self._sync_idle_state()

    def _update_lyrics_inspector_visibility(self, *_args):
        """Keep the independent Status card in step with the active workspace."""
        if not hasattr(self, "status_stack") or not hasattr(self, "center_stack"):
            return
        active = self._has_active_workspace()
        cur = self.center_stack.currentWidget()
        on_lyrics = cur is getattr(self, "lyric_list_page", None) or cur is getattr(self, "lyric_page", None)
        if active or on_lyrics:
            self._refresh_lyrics_overview()
            if active and self.status_sec.toggle_btn.isChecked():
                self._reveal_inspector_section(self.status_sec)
        else:
            self._sync_status_empty_state()

    def _sync_nav_highlight(self, *_args):
        """Keep workspace navigation in step with the visible page."""
        if (
            getattr(self, "nav_home", None) is None
            or getattr(self, "nav_lyrics", None) is None
            or getattr(self, "center_stack", None) is None
        ):
            return
        current = self.center_stack.currentWidget()
        on_home = current is getattr(self, "home_page", None)
        on_lyrics_list = current is getattr(self, "lyric_list_page", None)
        # An opened lyric belongs to Track Explorer, not to the Lyrics tab.
        # Only the project list lights up the Lyrics nav button.
        self.nav_home.setChecked(on_home)
        self.nav_lyrics.setChecked(on_lyrics_list)
        if getattr(self, "nav_analysis", None) is not None:
            self.nav_analysis.setChecked(current is getattr(self, "analysis_page", None))
        if getattr(self, "nav_tools", None) is not None:
            self.nav_tools.setChecked(current is getattr(self, "tools_page", None))
        if getattr(self, "btn_settings", None) is not None:
            self.btn_settings.setChecked(False)  # settings is now a modal dialog

    # ------------------------------------------------------------------
    # LYRICS TAB: project list, status, tools menu, inspector statistics
    # ------------------------------------------------------------------
    @staticmethod
    def _status_defs():
        return (("wip", "Work in Progress"), ("draft", "Draft"), ("done", "Completed"))

    def _build_lyrics_list_page(self):
        """Build the searchable lyric list using Home's page styling."""
        self.lyric_list_page = QWidget()
        self.lyric_list_page.setObjectName("LyricListPage")
        vbox = QVBoxLayout(self.lyric_list_page)
        vbox.setContentsMargins(28, 28, 28, 28)
        vbox.setSpacing(12)

        # Match Home's centered, width-capped content column.
        host_row = QHBoxLayout()
        host_row.addStretch(1)

        class _ListHost(QWidget):
            """Keep the lyric list aligned with Home's content measure."""

            def sizeHint(self):
                return QSize(760, 560)

        list_host = _ListHost()
        list_host.setObjectName("LyricListHost")
        list_host.setMaximumWidth(760)
        vbox_inner = QVBoxLayout(list_host)
        vbox_inner.setContentsMargins(0, 0, 0, 0)
        vbox_inner.setSpacing(12)
        host_row.addWidget(list_host)
        host_row.addStretch(1)
        vbox.addLayout(host_row)

        page_title = QLabel("Your Lyrics")
        page_title.setObjectName("HomeTitle")
        vbox_inner.addWidget(page_title)
        page_hint = QLabel("Pick up where you left off, or start a new sheet.")
        page_hint.setObjectName("HomeHint")
        vbox_inner.addWidget(page_hint)

        head = QHBoxLayout()
        head.setSpacing(12)
        self.lyric_list_search = QLineEdit()
        self.lyric_list_search.setPlaceholderText("Search lyrics or phrases...")
        self.lyric_list_search.setAccessibleName("Search lyrics or phrases")
        self.lyric_list_search.setFixedHeight(42)
        self.lyric_list_search.setClearButtonEnabled(True)
        self.lyric_list_search.textChanged.connect(self._on_lyric_list_search_changed)
        head.addWidget(self.lyric_list_search, 1)

        btn_new_sheet = QPushButton("+ New Lyric Sheet")
        btn_new_sheet.setObjectName("HomePrimaryBtn")
        btn_new_sheet.setFixedHeight(42)
        btn_new_sheet.setCursor(Qt.PointingHandCursor)
        btn_new_sheet.setToolTip("Create a new lyric project and open it in the editor")
        btn_new_sheet.clicked.connect(self.new_track)
        head.addWidget(btn_new_sheet)
        vbox_inner.addLayout(head)

        vbox_inner.addSpacing(4)
        self._lyric_status_filter = "all"
        self._lyric_audio_only = False
        self._lyric_sort_key = "recent"

        section_head = QHBoxLayout()
        section_head.setSpacing(8)
        section_title = QLabel("All Lyrics")
        section_title.setObjectName("HomeSectionTitle")
        section_head.addWidget(section_title, 0, Qt.AlignVCenter)
        section_head.addStretch(1)

        self.lyric_filter_menu = QMenu(self)
        self.lyric_filter_menu.setObjectName("LyricsFilterMenu")
        self.lyric_filter_menu.aboutToShow.connect(self._populate_lyrics_filter_menu)
        self.lyric_filter_btn = QToolButton()
        self.lyric_filter_btn.setObjectName("LyricsFilterBtn")
        self.lyric_filter_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.lyric_filter_btn.setIcon(build_stroke_icon("filter", "#8E939E", size=13))
        self.lyric_filter_btn.setIconSize(QSize(13, 13))
        self.lyric_filter_btn.setFixedHeight(30)
        self.lyric_filter_btn.setCursor(Qt.PointingHandCursor)
        self.lyric_filter_btn.setPopupMode(QToolButton.InstantPopup)
        self.lyric_filter_btn.setMenu(self.lyric_filter_menu)
        self.lyric_filter_btn.setAccessibleName("Filter lyric sheets")
        section_head.addWidget(self.lyric_filter_btn, 0, Qt.AlignVCenter)

        self.lyric_sort_menu = QMenu(self)
        self.lyric_sort_menu.setObjectName("LyricsSortMenu")
        self.lyric_sort_menu.aboutToShow.connect(self._populate_lyrics_sort_menu)
        self.lyric_sort_btn = QToolButton()
        self.lyric_sort_btn.setObjectName("LyricsSortBtn")
        self.lyric_sort_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.lyric_sort_btn.setIcon(build_stroke_icon("sort", "#8E939E", size=13))
        self.lyric_sort_btn.setIconSize(QSize(13, 13))
        self.lyric_sort_btn.setFixedHeight(30)
        self.lyric_sort_btn.setCursor(Qt.PointingHandCursor)
        self.lyric_sort_btn.setPopupMode(QToolButton.InstantPopup)
        self.lyric_sort_btn.setMenu(self.lyric_sort_menu)
        self.lyric_sort_btn.setAccessibleName("Sort lyric sheets")
        section_head.addWidget(self.lyric_sort_btn, 0, Qt.AlignVCenter)

        self._update_lyric_filter_button()
        self._update_lyric_sort_button()
        vbox_inner.addLayout(section_head)

        self.lyric_list_scroll = QScrollArea()
        self.lyric_list_scroll.setObjectName("LyricListScroll")
        self.lyric_list_scroll.setWidgetResizable(True)
        self.lyric_list_scroll.setFrameShape(QFrame.NoFrame)
        self.lyric_list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lyric_list_body = QWidget()
        self.lyric_list_body.setObjectName("LyricListBody")
        self.lyric_list_layout = QVBoxLayout(self.lyric_list_body)
        # Keep lyric cards visually separated from the scrollbar gutter.
        self.lyric_list_layout.setContentsMargins(0, 4, 12, 4)
        self.lyric_list_layout.setSpacing(12)
        self.lyric_list_scroll.setWidget(self.lyric_list_body)
        vbox_inner.addWidget(self.lyric_list_scroll, 1)

    @staticmethod
    def _lyric_sort_defs():
        return (
            ("recent", "Recently updated"),
            ("title", "Title A\u2013Z"),
            ("rhymes", "Most rhymes"),
            ("bars", "Most bars"),
        )

    def _lyric_filters_active(self) -> bool:
        return bool(
            getattr(self, "_lyric_status_filter", "all") != "all"
            or getattr(self, "_lyric_audio_only", False)
        )

    def _lyric_filter_summary(self) -> str:
        parts = []
        status_filter = getattr(self, "_lyric_status_filter", "all")
        if status_filter != "all":
            parts.append(dict(self._status_defs()).get(status_filter, status_filter))
        if getattr(self, "_lyric_audio_only", False):
            parts.append("With audio")
        return " + ".join(parts)

    def _update_lyric_filter_button(self):
        btn = getattr(self, "lyric_filter_btn", None)
        if btn is None:
            return
        count = int(getattr(self, "_lyric_status_filter", "all") != "all")
        count += int(bool(getattr(self, "_lyric_audio_only", False)))
        summary = self._lyric_filter_summary()
        btn.setText("Filters" if not count else f"Filters ({count})")
        btn.setProperty("filterActive", bool(count))
        btn.setToolTip("Filter lyric sheets" if not summary else f"Filters: {summary}")
        btn.setAccessibleDescription(summary or "No filters active")
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def _update_lyric_sort_button(self):
        btn = getattr(self, "lyric_sort_btn", None)
        if btn is None:
            return
        label = dict(self._lyric_sort_defs()).get(
            getattr(self, "_lyric_sort_key", "recent"), "Recently updated"
        )
        btn.setText(label)
        btn.setProperty("sortActive", getattr(self, "_lyric_sort_key", "recent") != "recent")
        btn.setToolTip(f"Sort lyric sheets \u00b7 {label}")
        btn.setAccessibleDescription(f"Current sort: {label}")
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def _populate_lyrics_filter_menu(self):
        menu = getattr(self, "lyric_filter_menu", None)
        if menu is None:
            return
        menu.clear()
        for key, label in (("all", "All statuses"), *self._status_defs()):
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(getattr(self, "_lyric_status_filter", "all") == key)
            act.triggered.connect(
                lambda _checked=False, k=key: self._set_lyric_status_filter(k)
            )
        menu.addSeparator()
        act_audio = menu.addAction("With audio only")
        act_audio.setCheckable(True)
        act_audio.setChecked(bool(getattr(self, "_lyric_audio_only", False)))
        act_audio.triggered.connect(self._set_lyric_audio_only)
        menu.addSeparator()
        act_reset = menu.addAction("Reset filters")
        act_reset.setEnabled(self._lyric_filters_active())
        act_reset.triggered.connect(self._reset_lyric_filters)

    def _populate_lyrics_sort_menu(self):
        menu = getattr(self, "lyric_sort_menu", None)
        if menu is None:
            return
        menu.clear()
        for key, label in self._lyric_sort_defs():
            act = menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(getattr(self, "_lyric_sort_key", "recent") == key)
            act.triggered.connect(
                lambda _checked=False, k=key: self._set_lyric_sort(k)
            )

    def _set_lyric_status_filter(self, key: str):
        if key not in ("all", "wip", "draft", "done"):
            return
        if getattr(self, "_lyric_status_filter", "all") == key:
            return
        self._lyric_status_filter = key
        self._update_lyric_filter_button()
        self.refresh_lyric_list()

    def _set_lyric_audio_only(self, checked: bool):
        checked = bool(checked)
        if bool(getattr(self, "_lyric_audio_only", False)) == checked:
            return
        self._lyric_audio_only = checked
        self._update_lyric_filter_button()
        self.refresh_lyric_list()

    def _reset_lyric_filters(self):
        if not self._lyric_filters_active():
            return
        self._lyric_status_filter = "all"
        self._lyric_audio_only = False
        self._update_lyric_filter_button()
        self.refresh_lyric_list()

    def _set_lyric_sort(self, key: str):
        if key not in dict(self._lyric_sort_defs()):
            return
        if getattr(self, "_lyric_sort_key", "recent") == key:
            return
        self._lyric_sort_key = key
        self._update_lyric_sort_button()
        self.refresh_lyric_list()

    def _lyric_entry_matches_filters(self, entry: dict) -> bool:
        status_filter = getattr(self, "_lyric_status_filter", "all")
        if status_filter != "all" and self._track_status_key(entry) != status_filter:
            return False
        if getattr(self, "_lyric_audio_only", False):
            has_audio = bool(entry.get("has_audio"))
            if not has_audio:
                try:
                    has_audio = int(entry.get("beat_dur_ms") or 0) > 0
                except (TypeError, ValueError):
                    has_audio = False
            if not has_audio:
                return False
        return True

    @staticmethod
    def _lyric_bar_count(entry: dict) -> int:
        return sum(
            1
            for line in (entry.get("lyrics") or "").splitlines()
            if line.strip() and not line.strip().startswith("[")
        )

    def _sort_lyric_entries(self, entries: list) -> list:
        key = getattr(self, "_lyric_sort_key", "recent")
        if key == "title":
            entries.sort(
                key=lambda e: (
                    (e.get("title") or e.get("safe") or "").casefold(),
                    (e.get("safe") or "").casefold(),
                )
            )
        elif key == "rhymes":
            entries.sort(
                key=lambda e: (
                    int(self._track_full_stats(e).get("rhymes") or 0),
                    e.get("mtime", 0),
                ),
                reverse=True,
            )
        elif key == "bars":
            entries.sort(
                key=lambda e: (self._lyric_bar_count(e), e.get("mtime", 0)),
                reverse=True,
            )
        else:
            entries.sort(key=lambda e: e.get("mtime", 0), reverse=True)
        return entries

    def _on_lyric_list_search_changed(self, text: str):
        # This filter belongs to the Lyrics list only. The Track Explorer must
        # always stay complete, regardless of what is typed on this page.
        self.refresh_lyric_list(text)

    def refresh_lyric_list(self, query: str | None = None):
        if not hasattr(self, "lyric_list_layout"):
            return
        if query is None:
            query = self.lyric_list_search.text() if hasattr(self, "lyric_list_search") else ""
        while self.lyric_list_layout.count():
            item = self.lyric_list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()

        entries = self._home_recent_entries(query)
        entries = [e for e in entries if self._lyric_entry_matches_filters(e)]
        entries = self._sort_lyric_entries(entries)
        current = getattr(self, "current_track_safe_name", None)
        if not entries:
            if self._lyric_filters_active():
                has_query = bool((query or "").strip())
                hint = QLabel(
                    "No lyric sheets match your search and filters."
                    if has_query
                    else "No lyric sheets match these filters."
                )
                hint.setObjectName("HomeHint")
                hint.setWordWrap(True)
                self.lyric_list_layout.addWidget(hint)
                clear_btn = QPushButton("Clear filters")
                clear_btn.setObjectName("OutlineBtn")
                clear_btn.setFixedHeight(30)
                clear_btn.setCursor(Qt.PointingHandCursor)
                clear_btn.setToolTip("Show all lyric sheets again")
                clear_btn.clicked.connect(self._reset_lyric_filters)
                self.lyric_list_layout.addWidget(clear_btn, 0, Qt.AlignLeft)
            else:
                hint = QLabel("No lyric sheets match your search. Create a new sheet to get started.")
                hint.setObjectName("HomeHint")
                self.lyric_list_layout.addWidget(hint)
            self.lyric_list_layout.addStretch(1)
            return
        for entry in entries:
            self.lyric_list_layout.addWidget(
                self._build_lyric_row(entry, selected=(entry["safe"] == current))
            )
        self.lyric_list_layout.addStretch(1)

    def _track_status_key(self, entry: dict) -> str:
        """User-set status if present, otherwise derived from the real lyric content."""
        override = (entry.get("status") or "").strip().lower()
        if override in ("wip", "draft", "done"):
            return override
        lyrics = entry.get("lyrics") or ""
        lines = [ln for ln in lyrics.splitlines() if ln.strip()]
        headers = [ln for ln in lines if ln.strip().startswith("[")]
        if len(lines) <= 3:
            return "draft"
        if len(headers) >= 2 and len(lines) >= 12:
            return "done"
        return "wip"

    @staticmethod
    def _fmt_ms(ms: int) -> str:
        ms = max(0, int(ms or 0))
        return "%02d:%02d" % (ms // 60000, (ms % 60000) // 1000)

    def _build_lyric_row(self, entry: dict, selected: bool = False) -> QFrame:
        stats = self._track_full_stats(entry)
        status_key = self._track_status_key(entry)
        status_label = next(lbl for key, lbl in self._status_defs() if key == status_key)

        card = QFrame()
        card.setObjectName("LyricRowSelected" if selected else "LyricRow")
        card.setCursor(Qt.PointingHandCursor)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        card.setContextMenuPolicy(Qt.CustomContextMenu)
        card.setProperty("safe_name", entry["safe"])
        lay = QHBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        thumb = HomeTrackThumb(entry["title"])
        lay.addWidget(thumb)

        preview_lines = []
        if selected:
            preview_lines = [
                ln.strip()
                for ln in (entry.get("lyrics") or "").splitlines()
                if ln.strip() and not ln.strip().startswith("[")
            ][:3]

        mid = QVBoxLayout()
        mid.setSpacing(4)
        title_lbl = ElidedLabel(entry["title"])
        title_lbl.setObjectName("LyricRowTitle")
        title_lbl.setToolTip(entry["title"])
        mid.addWidget(title_lbl)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        status_lbl = QLabel(status_label)
        status_lbl.setObjectName(
            {"wip": "StatusWip", "draft": "StatusDraft", "done": "StatusDone"}[status_key]
        )
        status_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        status_lbl.setToolTip(
            "Set via the ... menu" if entry.get("status") in ("wip", "draft", "done")
            else "Auto-derived from the lyric content (change it in the ... menu)"
        )
        meta_row.addWidget(status_lbl)
        sep_lbl = QLabel("\u2022")
        sep_lbl.setObjectName("LyricMetaSeparator")
        meta_row.addWidget(sep_lbl)
        when_lbl = QLabel(entry.get("when") or "-")
        when_lbl.setObjectName("LyricRowDate")
        when_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        meta_row.addWidget(when_lbl)
        meta_row.addStretch(1)
        mid.addLayout(meta_row)

        if selected and preview_lines:
            pill_row = QHBoxLayout()
            pill_row.setSpacing(6)
            for text in (
                "%d Rhymes" % stats["rhymes"],
                "%d Syllables" % stats["syllables"],
            ):
                pill = QLabel(text)
                pill.setObjectName("MetaPill")
                pill_row.addWidget(pill, 0, Qt.AlignVCenter)
            pill_row.addStretch(1)
            mid.addLayout(pill_row)
        lay.addLayout(mid, 1)

        right_col = QVBoxLayout()
        right_col.setSpacing(4)
        if selected and preview_lines:
            for ln in preview_lines:
                pl = ElidedLabel(ln)
                pl.setObjectName("LyricRowPreview")
                pl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                right_col.addWidget(pl)
        else:
            pill_row = QHBoxLayout()
            pill_row.setSpacing(6)
            pills = []
            if selected:
                # Keep an opened sheet without a text preview on the same
                # single metadata line as the rest of the list.
                pills.extend((
                    "%d Rhymes" % stats["rhymes"],
                    "%d Syllables" % stats["syllables"],
                ))
                pill_row.addStretch(1)
            else:
                if stats["rhymes"]:
                    pills.append("%d Rhymes" % stats["rhymes"])
                if entry.get("beat_dur_ms"):
                    pills.append(self._fmt_ms(entry["beat_dur_ms"]))
            for text in pills:
                pill = QLabel(text)
                pill.setObjectName("MetaPill")
                pill_row.addWidget(pill, 0, Qt.AlignVCenter)
            if not selected:
                pill_row.addStretch(1)
            right_col.addLayout(pill_row)
        lay.addLayout(right_col, 1 if selected else 0)

        menu_btn = QPushButton("\u2022\u2022\u2022")
        menu_btn.setObjectName("RowMenuBtn")
        menu_btn.setFixedSize(32, 26)
        menu_btn.setCursor(Qt.PointingHandCursor)
        menu_btn.setToolTip("Project actions")
        menu_btn.setAccessibleName("Project actions")
        menu_btn.clicked.connect(lambda _checked=False, e=entry, b=menu_btn: self._open_lyric_row_menu(e, b))
        lay.addWidget(menu_btn, 0, Qt.AlignTop)

        card.mousePressEvent = lambda ev, e=entry: (
            self.open_track_by_safe_name(e["safe"], goto="lyrics")
            if ev.button() == Qt.LeftButton else None
        )
        card.mouseDoubleClickEvent = lambda ev, e=entry: (
            self.open_track_by_safe_name(e["safe"], goto="editor")
            if ev.button() == Qt.LeftButton else None
        )
        card.customContextMenuRequested.connect(
            lambda pos, e=entry, c=card: self._open_lyric_row_menu(e, c, pos)
        )
        return card

    def _open_lyric_row_menu(self, entry: dict, anchor, pos=None):
        menu = QMenu(self)
        act_open = menu.addAction("Open in Editor")
        act_open.triggered.connect(
            lambda: self.open_track_by_safe_name(entry["safe"], goto="editor")
        )
        status_menu = menu.addMenu("Status")
        cur_key = self._track_status_key(entry)
        for key, label in self._status_defs():
            act = status_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(cur_key == key)
            act.triggered.connect(
                lambda _checked=False, k=key, s=entry["safe"]: self._set_track_status(s, k)
            )
        menu.addSeparator()
        act_reveal = menu.addAction("Show in File Explorer")
        act_reveal.triggered.connect(lambda: self.reveal_vault_track_in_explorer(entry["safe"]))
        menu.addSeparator()
        act_delete = menu.addAction("Delete Track")
        act_delete.triggered.connect(lambda: self.delete_track(entry["safe"]))
        if pos is not None:
            menu.exec(anchor.mapToGlobal(pos))
        else:
            menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
        return menu

    def _set_track_status(self, safe_name: str, status_key: str):
        path = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(path):
            return
        try:
            data = read_encrypted_profile_json(path, self.profile_dir, default={}) or {}
            data["status"] = status_key
            write_encrypted_profile_json(path, data, self.profile_dir)
        except Exception:
            return
        self.refresh_lyric_list()
        self.refresh_home_recent()
        self._refresh_lyrics_overview()


    @staticmethod
    def _parse_lrc_content(content: str) -> tuple[str, dict[int, int], dict[int, str]]:
        cleaned_lines = []
        timestamps = {}
        section_pins = {}
        timestamp_re = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")
        section_re = re.compile(r"^\s*\[([^\]]+)\]\s*$")
        metadata_prefixes = ("ar:", "ti:", "al:", "by:", "re:", "length:", "offset:")

        for raw_line in (content or "").splitlines():
            matches = list(timestamp_re.finditer(raw_line))
            if matches and not raw_line[:matches[0].start()].strip():
                valid_times = []
                for match in matches:
                    mins, secs = int(match.group(1)), int(match.group(2))
                    if secs >= 60:
                        continue
                    fraction = match.group(3) or ""
                    if len(fraction) == 1:
                        fraction_ms = int(fraction) * 100
                    elif len(fraction) == 2:
                        fraction_ms = int(fraction) * 10
                    else:
                        fraction_ms = int(fraction[:3]) if fraction else 0
                    valid_times.append((mins * 60 + secs) * 1000 + fraction_ms)
                text = raw_line[matches[-1].end():].strip()
                if valid_times and text:
                    for ms in valid_times:
                        total_hundredths = max(0, int(round(ms / 10.0)))
                        total_seconds, hundredths = divmod(total_hundredths, 100)
                        mins, secs = divmod(total_seconds, 60)
                        visible_ms = total_hundredths * 10
                        line_index = len(cleaned_lines)
                        cleaned_lines.append(text)
                        timestamps[line_index] = visible_ms
                    continue

            section_match = section_re.match(raw_line)
            if section_match:
                label = section_match.group(1).strip()
                if label.lower().startswith(metadata_prefixes):
                    continue
                if re.search(r"[A-Za-z]", label):
                    line_index = len(cleaned_lines)
                    cleaned_lines.append(f"[{label}]")
                    section_pins[line_index] = label
                continue
            cleaned_lines.append(raw_line)

        return "\n".join(cleaned_lines).strip(), timestamps, section_pins

    def _import_text_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import text into lyrics",
            "",
            "Text files (*.txt *.md *.lrc *.text);;All files (*.*)",
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                content = fh.read(2_000_000).strip()
        except OSError as exc:
            NocturneMessageBox.critical(self, "Import Failed", f"Could not read the file:\n{exc}")
            return
        if not content:
            NocturneMessageBox.information(self, "Import Text", "That file is empty.")
            return

        is_lrc = os.path.splitext(path)[1].lower() == ".lrc"
        imported_timestamps = {}
        imported_section_pins = {}
        if is_lrc:
            content, imported_timestamps, imported_section_pins = self._parse_lrc_content(content)

        current = self.lyric_editor.toPlainText().strip()
        if current:
            choice = NocturneMessageBox.question(
                self,
                "Import Text",
                "Append the imported text to the current lyrics?\n\n"
                "Yes = append at the end\nNo = replace all current lyrics",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if choice == QMessageBox.Cancel:
                return
            if choice == QMessageBox.Yes:
                self.lyric_editor.moveCursor(QTextCursor.End)
                offset = self.lyric_editor.document().blockCount()
                self.lyric_editor.insertPlainText("\n\n" + content)
                if is_lrc:
                    self.line_timestamps.update({
                        int(index) + offset + 1: int(ms)
                        for index, ms in imported_timestamps.items()
                    })
                    self.lrc_section_pins.update({
                        int(index) + offset + 1: str(label)
                        for index, label in imported_section_pins.items()
                    })
            else:
                self.lyric_editor.setPlainText(content)
                self.line_timestamps = imported_timestamps if is_lrc else {}
                self.lrc_section_pins = imported_section_pins if is_lrc else {}
        else:
            self.lyric_editor.setPlainText(content)
            self.line_timestamps = imported_timestamps if is_lrc else {}
            self.lrc_section_pins = imported_section_pins if is_lrc else {}
        self.lyric_editor.line_timestamps = dict(self.line_timestamps)
        self.lyric_editor.moveCursor(QTextCursor.End)
        self.show_workspace_page("editor")
        self._refresh_timed_ui()

    def _format_lrc_timestamp(self, ms: int) -> str:
        total_hundredths = max(0, int(round(ms / 10.0)))
        total_seconds, hundredths = divmod(total_hundredths, 100)
        mins, secs = divmod(total_seconds, 60)
        return f"[{mins:02d}:{secs:02d}.{hundredths:02d}]"

    def _available_lrc_timestamps(self) -> dict[int, int]:
        lines = self.lyric_editor.toPlainText().split("\n")
        source = self.line_timestamps or getattr(self.lyric_editor, "line_timestamps", {})
        timestamps = {}
        for raw_index, raw_ms in source.items():
            try:
                index = int(raw_index)
                time_ms = int(raw_ms)
            except (TypeError, ValueError):
                continue
            if 0 <= index < len(lines) and time_ms >= 0:
                timestamps[index] = time_ms
        return timestamps

    def _has_exportable_lrc_timecodes(self) -> bool:
        lines = self.lyric_editor.toPlainText().split("\n")
        for index in self._available_lrc_timestamps():
            line = lines[index].strip()
            if line and not (line.startswith("[") and line.endswith("]")):
                return True
        return False

    def _export_lrc_file(self):
        if not self._has_exportable_lrc_timecodes():
            NocturneMessageBox.information(
                self, "Export LRC",
                "Add a timecode to at least one lyric line before exporting .LRC.",
            )
            return
        title = self.track_title_input.text().strip() or "lyrics"
        default_file = f"{self._sanitize_track_filename(title)}.lrc"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export LRC Lyrics", default_file,
            "LRC Lyrics (*.lrc);;All files (*.*)",
        )
        if not path:
            return
        if not path.lower().endswith(".lrc"):
            path += ".lrc"

        lines = self.lyric_editor.toPlainText().splitlines()
        known = self._available_lrc_timestamps()
        known_lines = sorted(index for index, ms in known.items()
                             if 0 <= index < len(lines))
        output = []

        if known_lines:
            anchors = []
            for index in known_lines:
                anchors.append((index, int(known[index])))
            for index, line in enumerate(lines):
                stripped = line.strip()
                if stripped.startswith("[") and stripped.endswith("]"):
                    output.append(stripped)
                    continue
                visible_timestamp = re.match(
                    r"^\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]\s*(.*)$",
                    stripped,
                )
                lyric_text = visible_timestamp.group(1) if visible_timestamp else stripped
                if index in known:
                    ms = int(known[index])
                else:
                    left = [(i, ms) for i, ms in anchors if i < index]
                    right = [(i, ms) for i, ms in anchors if i > index]
                    if left and right:
                        li, lms = left[-1]
                        ri, rms = right[0]
                        span = max(1, ri - li)
                        ms = int(lms + (rms - lms) * ((index - li) / span))
                    elif left:
                        li, lms = left[-1]
                        ms = lms + max(0, index - li) * 2000
                    elif right:
                        ri, rms = right[0]
                        ms = max(0, rms - max(0, ri - index) * 2000)
                    else:
                        ms = 0
                if lyric_text:
                        output.append(f"{self._format_lrc_timestamp(ms)} {lyric_text}")
                else:
                    output.append("")
        else:
            output = lines

        try:
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("\n".join(output).rstrip() + "\n")
        except OSError as exc:
            NocturneMessageBox.critical(self, "Export Failed", f"Could not write the LRC file:\n{exc}")
            return
        NocturneMessageBox.information(self, "Export LRC", f"Exported timed lyrics to:\n{path}")

    def _export_current_lyrics(self):
        if not self.lyric_editor.toPlainText().strip():
            NocturneMessageBox.information(self, "Export Lyrics", "There are no lyrics to export yet.")
            return
        has_timecodes = self._has_exportable_lrc_timecodes()
        choice = NocturneMessageBox(
            self,
            icon="question",
            title="Export Lyrics",
            text="Choose an export format.",
            informative=(
                "LRC export includes line timecodes."
                if has_timecodes
                else "Add a timecode to at least one lyric line to enable .LRC export."
            ),
        )
        pdf_button = choice.addButton("Save as PDF", QMessageBox.AcceptRole)
        lrc_button = choice.addButton("Save as .LRC", QMessageBox.ActionRole)
        lrc_button.setEnabled(has_timecodes)
        if not has_timecodes:
            lrc_button.setToolTip("Add a timecode to a lyric line to enable .LRC export.")
        choice.addButton(QMessageBox.Cancel)
        choice._resolve_defaults()
        choice.exec()
        selected_button = choice.clickedButton()
        if selected_button is lrc_button:
            self._export_lrc_file()
            return
        if selected_button is not pdf_button:
            return
        self.save_track()
        if getattr(self, "current_track_safe_name", None):
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.export_vault_track_pdf(self.current_track_safe_name)
            finally:
                QApplication.restoreOverrideCursor()

    # --- LYRICS INSPECTOR (overview / status / tools) ---
    def _build_lyrics_inspector_block(self):
        self.lyrics_info_block = QWidget()
        self.lyrics_info_block.setObjectName("LyricsInfoBlock")
        vbox = QVBoxLayout(self.lyrics_info_block)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        def _flat_row(label_text: str, visible: bool = True):
            row = QWidget()
            row.setObjectName("StatusRow")
            row.setFixedHeight(25)
            row_lay = QHBoxLayout(row)
            # Same text column as the Analysis and Tools rows; the value locks
            # to the rail's right control edge (10 px in from the panel edge).
            row_lay.setContentsMargins(26, 0, 10, 0)
            row_lay.setSpacing(6)
            key = QLabel(label_text, objectName="OverviewKey")
            row_lay.addWidget(key, 1)
            value = ElidedLabel("—")
            value.setObjectName("OverviewVal")
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value.setMinimumWidth(64)
            value.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
            # Tabular figures keep 1,102 / 148 / 3 on one vertical rhythm.
            try:
                value_font = QFont(value.font())
                value_font.setFeature(QFont.Tag("tnum"), 1)
                value.setFont(value_font)
            except Exception:
                pass
            row_lay.addWidget(value)
            # Compatibility readouts stay live for state updates, while the
            # compact Status card surfaces only the four progress totals.
            if visible:
                vbox.addWidget(row)
            else:
                row.setParent(self.lyrics_info_block)
                row.setVisible(False)
            return value

        self.ov_active_projects = _flat_row("Active Projects", visible=False)
        self.ov_word_count = _flat_row("Word Count")
        self.ov_line_count = _flat_row("Lyric Lines")
        self.ov_syllable_count = _flat_row("Syllable Count")
        self.ov_rhyme_count = _flat_row("Rhyme Count")
        self.ov_analysis = _flat_row("Analysis Active", visible=False)

        self.ov_status_lbl = _flat_row("Status", visible=False)
        self.ov_status_lbl.setObjectName("StatusDraft")
        self.ov_modified_lbl = _flat_row("Last Modified", visible=False)
        self.ov_modified_lbl.setObjectName("LyricRowMeta")
        self.lyrics_info_block.setVisible(True)

        # Empty / active pages share one fixed-height body so the neutral message
        # can sit dead-centre and the active overview can return without a jump.
        self.status_empty_page = QWidget()
        self.status_empty_page.setObjectName("StatusEmptyPage")
        empty_lay = QVBoxLayout(self.status_empty_page)
        empty_lay.setContentsMargins(18, 12, 18, 12)
        empty_lay.setSpacing(0)
        empty_lay.addStretch(1)
        self.status_empty_lbl = QLabel("No lyrics opened yet, there's nothing to show.")
        self.status_empty_lbl.setObjectName("StatusEmptyLabel")
        self.status_empty_lbl.setAlignment(Qt.AlignCenter)
        self.status_empty_lbl.setWordWrap(True)
        self.status_empty_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.status_empty_lbl.setStyleSheet(
            "color: #6E727A; font-size: 12px; font-weight: 400;"
            " background: transparent; border: none;"
        )
        empty_lay.addWidget(self.status_empty_lbl, 1)
        empty_lay.addStretch(1)

        self.status_stack = QStackedWidget()
        self.status_stack.setObjectName("StatusStack")
        self.status_stack.setMinimumHeight(100)
        self.status_stack.addWidget(self.lyrics_info_block)
        self.status_stack.addWidget(self.status_empty_page)

        # Status controls: auto/manual source plus the three status choices.
        # These live above the stacked breakdown and hide with the neutral page.
        self.status_controls = QWidget()
        self.status_controls.setObjectName("StatusControls")
        ctl_lay = QVBoxLayout(self.status_controls)
        # Controls span the row box (16 px content edge to the 10 px right inset)
        # so their right edge lines up with the switches and the count values.
        ctl_lay.setContentsMargins(0, 2, 10, 6)
        ctl_lay.setSpacing(6)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.status_mode_group = QButtonGroup(self)
        self.status_mode_group.setExclusive(True)
        _mode_qss = (
            "QPushButton { background: #16171A; border: 1px solid #232529;"
            " border-radius: 6px; color: #8E939E; font-size: 10px; font-weight: 600; padding: 0; }"
            "QPushButton:hover { color: #E4E5E7; border-color: #34363D; }"
            "QPushButton:checked { background: #22252A; color: #F4F4F7; border-color: #34363D; }"
        )
        self.status_auto_btn = QPushButton("Auto")
        self.status_auto_btn.setObjectName("StatusModeBtn")
        self.status_auto_btn.setToolTip("Derive the status from the lyric content")
        self.status_manual_btn = QPushButton("Manual")
        self.status_manual_btn.setObjectName("StatusModeBtn")
        self.status_manual_btn.setToolTip("Keep a fixed status for this track")
        for btn in (self.status_auto_btn, self.status_manual_btn):
            btn.setCheckable(True)
            btn.setFixedHeight(22)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(_mode_qss)
            self.status_mode_group.addButton(btn)
            mode_row.addWidget(btn, 1)
        self.status_auto_btn.setChecked(True)
        ctl_lay.addLayout(mode_row)

        pill_row = QHBoxLayout()
        pill_row.setSpacing(4)
        self.status_pill_group = QButtonGroup(self)
        self.status_pill_group.setExclusive(True)
        self.status_pills = []
        _pill_colors = {"wip": "#D9A441", "draft": "#8E939E", "done": "#8FBF8A"}
        _pill_labels = {"wip": "WIP", "draft": "Draft", "done": "Done"}
        for status_key, status_label in self._status_defs():
            pill = QPushButton(_pill_labels[status_key])
            pill.setObjectName("StatusPill")
            pill.setProperty("statusKey", status_key)
            pill.setToolTip(status_label)
            pill.setCheckable(True)
            pill.setFixedHeight(22)
            pill.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            pill.setCursor(Qt.PointingHandCursor)
            color = _pill_colors[status_key]
            pill.setStyleSheet(
                "QPushButton { background: transparent; border: 1px solid #232529;"
                " border-radius: 9px; color: #8E939E; font-size: 9px; font-weight: 700; padding: 0; }"
                "QPushButton:hover { color: #E4E5E7; border-color: #34363D; }"
                f"QPushButton:checked {{ color: {color}; border-color: {color};"
                f" background-color: rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.14); }}"
            )
            pill.clicked.connect(
                lambda _checked=False, k=status_key: self._set_status_pill(k)
            )
            self.status_pill_group.addButton(pill)
            pill_row.addWidget(pill, 1)
            self.status_pills.append(pill)
        ctl_lay.addLayout(pill_row)
        self.status_auto_btn.clicked.connect(lambda: self._set_status_mode("auto"))
        self.status_manual_btn.clicked.connect(lambda: self._set_status_mode("manual"))
        self.status_controls.setVisible(False)
        self.status_breakdown = self.lyrics_info_block

        self._sync_status_empty_state()

    def _sync_status_empty_state(self):
        """Show track metrics only while a workspace is active; otherwise the neutral hint."""
        stack = getattr(self, "status_stack", None)
        if stack is None:
            return
        active = self._has_active_workspace()
        target = self.lyrics_info_block if active else self.status_empty_page
        if stack.currentWidget() is not target:
            stack.setCurrentWidget(target)
        controls = getattr(self, "status_controls", None)
        if controls is not None:
            controls.setVisible(active)

    def _read_current_track_data(self) -> dict:
        safe = getattr(self, "current_track_safe_name", None)
        if not safe:
            return {}
        path = os.path.join(self.vault_dir, f"{safe}.json")
        try:
            return read_encrypted_profile_json(path, self.profile_dir, default={}) or {}
        except Exception:
            return {}

    def _sync_status_summary(self, label):
        """Keep the collapsed Status header scannable at a glance."""
        section = getattr(self, "status_sec", None)
        if section is None:
            return
        # Compact copy for the collapsed header; the full badge stays in the body.
        compact = {"Work in Progress": "In Progress"}.get(label, label)
        section.set_summary("" if compact in (None, "", "-") else compact)

    def _refresh_status_controls(self, data: dict | None = None):
        """Mirror the persisted status source and active status badge in the Status card."""
        if not hasattr(self, "status_auto_btn"):
            return
        if data is None:
            data = self._read_current_track_data()
        raw = (data.get("status") or "").strip().lower()
        manual = raw in ("wip", "draft", "done")
        lyrics = data.get("lyrics")
        if lyrics is None and hasattr(self, "lyric_editor"):
            lyrics = self.lyric_editor.toPlainText()
        effective = self._track_status_key(
            {"safe": getattr(self, "current_track_safe_name", None), "lyrics": lyrics or "", "status": raw}
        )
        if manual:
            self.status_manual_btn.setChecked(True)
        else:
            self.status_auto_btn.setChecked(True)
        for pill in self.status_pills:
            pill.setChecked(pill.property("statusKey") == effective)

    def _set_status_mode(self, mode: str):
        """Auto derives the badge from the lyrics; Manual pins the current badge."""
        safe = getattr(self, "current_track_safe_name", None)
        if not safe:
            self._refresh_status_controls()
            return
        data = self._read_current_track_data()
        if mode == "auto":
            data["status"] = ""
        else:
            data["status"] = self._track_status_key(data)
        try:
            path = os.path.join(self.vault_dir, f"{safe}.json")
            write_encrypted_profile_json(path, data, self.profile_dir)
        except Exception:
            self._refresh_status_controls()
            return
        self.refresh_lyric_list()
        self.refresh_home_recent()
        self._refresh_lyrics_overview()

    def _set_status_pill(self, status_key: str):
        safe = getattr(self, "current_track_safe_name", None)
        if not safe:
            self._refresh_status_controls()
            return
        self._set_track_status(safe, status_key)

    def _refresh_lyrics_overview(self, *_args):
        if not hasattr(self, "ov_active_projects"):
            return
        try:
            count = sum(1 for f in os.listdir(self.vault_dir) if f.endswith(".json"))
        except OSError:
            count = 0
        self.ov_active_projects.setText(str(count))

        safe = getattr(self, "current_track_safe_name", None)
        data = {}
        if safe:
            path = os.path.join(self.vault_dir, f"{safe}.json")
            try:
                data = read_encrypted_profile_json(path, self.profile_dir, default={}) or {}
            except Exception:
                data = {}
            key = (data.get("status") or "").strip().lower()
            label = dict(self._status_defs()).get(key)
            if label is None:
                tmp = {"safe": safe, "lyrics": data.get("lyrics", ""), "status": ""}
                label = dict(self._status_defs()).get(self._track_status_key(tmp))
            self.ov_status_lbl.setText(label or "-")
            self.ov_status_lbl.setObjectName(
                {"Work in Progress": "StatusWip", "Draft": "StatusDraft", "Completed": "StatusDone"}.get(label, "StatusDraft")
            )
            self.ov_status_lbl.style().unpolish(self.ov_status_lbl)
            self.ov_status_lbl.style().polish(self.ov_status_lbl)
            self.ov_modified_lbl.setText(
                data.get("updated_at") or data.get("created_at") or "-"
            )
            self._sync_status_summary(label)
        else:
            self.ov_status_lbl.setText("-")
            self.ov_modified_lbl.setText("-")
            self._sync_status_summary(None)
        self._refresh_status_controls(data)
        self._update_overview_counts()

    def _update_overview_counts(self, *_args):
        if not hasattr(self, "ov_word_count"):
            return
        text = self.lyric_editor.toPlainText() if hasattr(self, "lyric_editor") else ""
        # Section headers ([Verse], [Chorus]…) are structure, not lyric bars.
        # Count the same lines as the project cards and the syllable engine so the
        # totals never disagree (e.g. 85 sheet lines vs 82 lyric bars).
        lyric_lines = [
            ln for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("[")
        ]
        self.ov_word_count.setText(f"{sum(len(ln.split()) for ln in lyric_lines):,}")
        self.ov_line_count.setText(f"{len(lyric_lines):,}")
        result = getattr(self, "_last_analysis_result", None) or {}
        self.ov_rhyme_count.setText(f"{int(result.get('total_rhymes', 0)):,}")
        self.ov_syllable_count.setText(
            f"{sum(int(ln.get('syllables') or 0) for ln in (result.get('lines') or [])):,}"
        )
        workers = [w for w in (getattr(self, "_active_workers", []) or []) if w is not None and w.isRunning()]
        live = bool(self.btn_live_rhyme.isChecked()) if hasattr(self, "btn_live_rhyme") else False
        # Live Mode is a standing preference; an empty Home workspace still has
        # no analysis of its own, so never label it "Yes" after a track closes.
        has_sheet = bool(lyric_lines)
        self.ov_analysis.setText("Yes" if has_sheet and (workers or live) else "No")
        self._sync_status_empty_state()

    def _on_home_search_changed(self, text: str):
        # Keep this local to Home. Search must never rewrite or filter the
        # Track Explorer list.
        self.refresh_home_recent(text)

    def _home_recent_entries(self, query: str = ""):
        entries = []
        if not os.path.exists(self.vault_dir):
            return entries
        q = (query or "").strip().lower()
        for fname in os.listdir(self.vault_dir):
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(self.vault_dir, fname)
            safe_name = fname[:-5]
            try:
                mtime = os.stat(fpath).st_mtime
            except OSError:
                mtime = 0.0

            title = safe_name
            when_str = ""
            lyrics_txt = ""
            stash_txt = ""
            status_key = ""
            beat_dur_ms = 0
            has_audio = False
            try:
                data = read_encrypted_profile_json(fpath, self.profile_dir, default={}) or {}
                title = data.get("title") or safe_name
                if data.get("updated_iso"):
                    try:
                        when_str = datetime.fromisoformat(data["updated_iso"]).strftime("%d %b • %I:%M %p")
                    except ValueError:
                        when_str = ""
                if not when_str:
                    when_str = data.get("updated_at") or data.get("created_at") or ""
                if not when_str and mtime:
                    when_str = datetime.fromtimestamp(mtime).strftime("%d %b • %I:%M %p")
                lyrics_txt = data.get("lyrics", "")
                stash_txt = data.get("stash", "")
                status_key = (data.get("status") or "").strip().lower()
                try:
                    beat_dur_ms = int(data.get("beat_dur_ms") or 0)
                except (TypeError, ValueError):
                    beat_dur_ms = 0
                has_audio = bool(data.get("beat_path"))
            except Exception:
                pass

            if q and not any(
                q in hay.lower()
                for hay in (safe_name, title, when_str, lyrics_txt, stash_txt)
            ):
                continue

            entries.append(
                {
                    "safe": safe_name,
                    "title": title,
                    "when": when_str,
                    "lyrics": lyrics_txt,
                    "mtime": mtime,
                    "status": status_key,
                    "beat_dur_ms": beat_dur_ms,
                    "has_audio": has_audio,
                }
            )

        # Newest first; title breaks ties when files share an mtime (stable, secondary key).
        entries.sort(key=lambda e: (e.get("title") or "").lower())
        entries.sort(key=lambda e: e["mtime"], reverse=True)
        return entries

    def _track_full_stats(self, entry: dict) -> dict:
        """Real per-project stats (words/lines/bars/rhymes/syllables), cached per file revision."""
        cache = getattr(self, "_home_stats_cache", None)
        if cache is None:
            cache = {}
            self._home_stats_cache = cache
        rhyme_window = max(1, int(self.studio_settings.get("rhyme_window", 4) or 4))
        granularity = str(self.studio_settings.get("rhyme_granularity", "syllable") or "syllable")
        key = (entry["safe"], entry.get("mtime", 0), rhyme_window, granularity)
        hit = cache.get(key)
        if hit is not None:
            return hit
        lyrics = entry.get("lyrics") or ""
        non_empty = [ln for ln in lyrics.splitlines() if ln.strip()]
        bars = sum(1 for ln in non_empty if not ln.strip().startswith("["))
        words = 0
        for ln in non_empty:
            if not ln.strip().startswith("["):
                words += len(ln.split())
        stats = {"words": words, "lines": len(non_empty), "bars": bars, "rhymes": 0, "syllables": 0}
        if lyrics.strip() and len(lyrics) < 20000:
            try:
                res = analyze_lyrics(lyrics, rhyme_window=rhyme_window, granularity=granularity)
                stats["rhymes"] = int(res.get("total_rhymes", 0))
                stats["syllables"] = sum(
                    int(ln.get("syllables") or 0) for ln in (res.get("lines") or [])
                )
            except Exception:
                pass
        cache[key] = stats
        return stats

    def _home_track_stats(self, entry: dict):
        """Backwards-compatible (bars, rhymes) tuple for the Home cards."""
        s = self._track_full_stats(entry)
        return s["bars"], s["rhymes"]

    def _build_home_track_card(self, entry: dict, state: str = "normal") -> QFrame:
        bars, rhymes = self._home_track_stats(entry)
        card = HomeTrackCard(state)
        card.setAccessibleName(
            f"{entry['title']}{', current track' if state == 'active' else ''}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        head.addWidget(HomeTrackThumb(entry["title"]))
        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        title_col.addStretch(1)
        title_lbl = ElidedLabel(entry["title"])
        title_lbl.setObjectName("TrackCardTitle")
        title_col.addWidget(title_lbl)
        when_lbl = QLabel(entry.get("when") or "—")
        when_lbl.setObjectName("TrackCardMeta")
        title_col.addWidget(when_lbl)
        title_col.addStretch(1)
        head.addLayout(title_col, 1)
        lay.addLayout(head)

        foot = QHBoxLayout()
        foot.setSpacing(8)
        pill = QLabel(f"{rhymes} RHYMES")
        pill.setObjectName("StatPill")
        foot.addWidget(pill)
        foot.addStretch(1)
        bars_lbl = QLabel(f"{bars} BARS")
        bars_lbl.setObjectName("TrackCardMeta")
        foot.addWidget(bars_lbl)
        lay.addLayout(foot)

        card.clicked.connect(lambda s=entry["safe"]: self.open_track_by_safe_name(s))
        return card

    def refresh_home_recent(self, query: str | None = None):
        if not hasattr(self, "home_recent_grid"):
            return
        if query is None:
            query = self.home_search_input.text() if hasattr(self, "home_search_input") else ""
        while self.home_recent_grid.count():
            item = self.home_recent_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        entries = self._home_recent_entries(query)[:6]
        if not entries:
            empty = QLabel("No tracks found — hit '+ New Track' to start writing.")
            empty.setObjectName("HomeHint")
            self.home_recent_grid.addWidget(empty, 0, 0, 1, 2)
            return
        current = getattr(self, "current_track_safe_name", None)
        for i, entry in enumerate(entries):
            state = "active" if entry["safe"] == current else "normal"
            self.home_recent_grid.addWidget(
                self._build_home_track_card(entry, state), i // 2, i % 2
            )
        if len(entries) % 2:
            slot = QFrame()
            slot.setObjectName("TrackCardSlot")
            self.home_recent_grid.addWidget(slot, len(entries) // 2, 1)

    def _new_track_from_tab_strip(self):
        """'+' click: open a fresh sheet and bring its new tab into view."""
        self.new_track()
        # The strip restores its old scroll offset on a zero-timer; scroll after
        # that so the freshly opened tab is revealed, like a browser's new tab.
        QTimer.singleShot(0, self.vault_list.scrollToBottom)

    def load_vault_list(self, select_filename: str | None = None):
        """Render only the open tabs, in the order they were opened.

        Unopened tracks stay available from Home and the Lyrics project list;
        the explorer is the tab strip, not a second vault index.
        """
        scroll_pos = self.vault_list.verticalScrollBar().value()
        self.vault_list.clear()
        if hasattr(self, "home_recent_grid"):
            self.refresh_home_recent()
        if hasattr(self, "lyric_list_layout"):
            self.refresh_lyric_list()
        if not os.path.exists(self.vault_dir):
            return

        # The selected explorer row always mirrors the active tab. A caller
        # cannot select an unopened file and leave the lyrics out of sync.
        active_safe = self.current_track_safe_name
        selected_safe = select_filename if select_filename == active_safe else active_safe
        target_item = None
        for safe_name in self.track_tabs.open_tabs:
            fpath = os.path.join(self.vault_dir, f"{safe_name}.json")
            if not os.path.exists(fpath):
                continue
            try:
                mtime = os.stat(fpath).st_mtime
            except Exception:
                mtime = 0.0

            display_title = safe_name
            timestamp_str = datetime.fromtimestamp(mtime).strftime("%d %b • %I:%M %p") if mtime else ""
            try:
                data = read_encrypted_profile_json(fpath, self.profile_dir, default={}) or {}
                display_title = data.get("title") or safe_name
                if data.get("updated_iso"):
                    dt_obj = datetime.fromisoformat(data["updated_iso"])
                    timestamp_str = dt_obj.strftime("%d %b • %I:%M %p")
                elif data.get("updated_at"):
                    timestamp_str = data["updated_at"]
                elif data.get("created_at"):
                    timestamp_str = data["created_at"]
            except Exception:
                pass

            item = self._add_vault_row_widget(safe_name, display_title, timestamp_str)
            if selected_safe and safe_name == selected_safe:
                target_item = item

        if target_item:
            self.vault_list.setCurrentItem(target_item)

        bar = self.vault_list.verticalScrollBar()
        bar.setValue(min(scroll_pos, bar.maximum()))
        QTimer.singleShot(0, lambda: bar.setValue(min(scroll_pos, bar.maximum())))

    def open_track_by_safe_name(self, safe_name: str, goto: str | None = "editor"):
        if not safe_name:
            return
        filepath = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(filepath):
            return

        was_active = getattr(self, "current_track_safe_name", None) == safe_name
        # Flush pending edits before every open, including a direct reload of
        # the current sheet, so an unload/title change is not lost on re-read.
        if not self._flush_pending_track_save():
            NocturneMessageBox.warning(
                self,
                "Open Track",
                "The current track could not be saved, so it was not switched.",
            )
            return

        # A flushed title edit can rename the active file out from under the
        # row that launched this reload; follow it instead of reading stale.
        if was_active and not os.path.exists(filepath):
            current_safe = getattr(self, "current_track_safe_name", None)
            if current_safe:
                safe_name = current_safe
                filepath = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(filepath):
            return

        self._is_loading_track = True
        try:
            self.current_track_safe_name = safe_name
            data = read_encrypted_profile_json(filepath, self.profile_dir, default={}) or {}
            self.track_title_input.setText(data.get("title", safe_name))
            self.track_title_input.setCursorPosition(0)
            self.track_title_input.deselect()
            saved_timestamps = {
                int(k): int(v)
                for k, v in (data.get("line_timestamps") or {}).items()
                if str(k).isdigit()
            }
            lyrics = str(data.get("lyrics", "") or "")
            legacy_timestamp_re = re.compile(
                r"^\s*\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]"
            )
            if any(legacy_timestamp_re.match(line) for line in lyrics.splitlines()):
                lyrics, parsed_timestamps, _ = self._parse_lrc_content(lyrics)
                if not saved_timestamps:
                    saved_timestamps = parsed_timestamps

            self.line_timestamps = {}
            self.lyric_editor.line_timestamps = {}
            self.lyric_editor.setPlainText(lyrics)
            line_count = self.lyric_editor.document().blockCount()
            self.line_timestamps = {
                index: max(0, int(time_ms))
                for index, time_ms in saved_timestamps.items()
                if 0 <= int(index) < line_count
            }
            self.lrc_section_pins = {
                int(k): str(v)
                for k, v in (data.get("lrc_section_pins") or {}).items()
                if str(k).isdigit()
            }
            self.lyric_editor.line_timestamps = dict(self.line_timestamps)
            self.stash_editor.setPlainText(data.get("stash", ""))
            self.current_track_created_at = data.get("created_at")
            bp = data.get("beat_path")
            saved_markers = data.get("markers") or []
            if bp and os.path.exists(bp):
                if os.path.abspath(bp) != os.path.abspath(self.beat_path or ""):
                    if self.is_playing:
                        self.player.stop()
                        self.is_playing = False
                        self._clear_auto_clock()
                        self._update_play_button_state()
                    self.beat_path = bp
                    self.beat_duration_ms = 0
                    self.player.setSource(QUrl.fromLocalFile(bp))
                    self._start_waveform_beat_analysis(bp)
                self.beat_markers = self._normalize_markers(saved_markers)
                self._refresh_markers_ui()
            else:
                if self.is_playing:
                    self.player.stop()
                    self.is_playing = False
                    self._clear_auto_clock()
                    self._update_play_button_state()
                self.player.setSource(QUrl())
                self.beat_path = None
                self.beat_duration_ms = 0
                # Keep pins whose beat is temporarily unavailable (unplugged
                # drive, moved file) so reconnecting the beat restores them.
                self.beat_markers = self._normalize_markers(saved_markers)
                if hasattr(self, "beat_seekbar"):
                    self.beat_seekbar.set_duration(0)
                    self.beat_seekbar.set_position(0)
                    self.beat_seekbar.clear_waveform()
                    self.lbl_beat_time.setText("00:00 / 00:00")
                self._refresh_markers_ui()
            self.toggle_rhyme_solo(None)
            self._refresh_timed_ui()
            self._update_beat_button_state()
            self._finalize_lyric_rating(animate=False)
        finally:
            self._is_loading_track = False
        # Loading a sheet is not an edit. Kill any deferred textChanged autosave
        # so the just-opened file is not rewritten (and its explorer row bumped)
        # a few hundred milliseconds later.
        if getattr(self, "realtime_vault_timer", None) is not None:
            self.realtime_vault_timer.stop()
        self.load_vault_list(select_filename=safe_name)
        # Switching or closing tabs from the Analysis page keeps the writer there.
        if goto == "editor" and self._is_analysis_visible():
            goto = "analysis"
            self._schedule_analysis_refresh()
        if goto in ("editor", "lyrics", "home", "analysis"):
            self.show_workspace_page(goto)
        self._update_close_track_action_state()
        self._sync_idle_state(force=True)

    def open_track_from_vault(self, item: QListWidgetItem):
        safe_name = item.data(Qt.UserRole)
        if not safe_name:
            lines = item.text().splitlines()
            safe_name = lines[0].strip() if lines else ""
        if not safe_name:
            return
        # Clicking an open tab activates it; it never closes on a second click.
        if safe_name == getattr(self, "current_track_safe_name", None):
            self.track_tabs.activate(safe_name)
            self.show_workspace_page("editor")
            self._update_close_track_action_state()
            return
        self.open_track_by_safe_name(safe_name)

    def delete_track(self, safe_name: str) -> bool:
        """Move a track file to the operating system's Recycle Bin / Trash."""
        src_path = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(src_path):
            return False
        data = read_encrypted_profile_json(
            src_path, self.profile_dir, default={"title": safe_name}
        ) or {"title": safe_name}
        title_display = data.get("title", safe_name)
        trash_label = "Recycle Bin" if sys.platform == "win32" else "Trash"
        reply = NocturneMessageBox.question(
            self,
            f"Move to {trash_label}",
            f"Move '{title_display}' to the {trash_label}?\nYou can restore it from there later.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return False

        # If the active tab is being deleted, close it first so the nearest
        # remaining tab (or Home) is already active when the file disappears.
        if getattr(self, "current_track_safe_name", None) == safe_name:
            self.close_track(safe_name)
            if getattr(self, "current_track_safe_name", None) == safe_name:
                return False
        if not os.path.exists(src_path):
            return False
        error = None
        try:
            moved = QFile.moveToTrash(src_path)
        except Exception as exc:
            moved = False
            error = exc
        if not moved or os.path.exists(src_path):
            detail = f"\n\n{error}" if error else ""
            NocturneMessageBox.warning(
                self,
                "Delete Failed",
                f"Could not move the track to the {trash_label}. "
                f"It is still in your vault.{detail}",
            )
            return False
        self.track_tabs.close(safe_name)
        self.load_vault_list()
        return True

    def show_vault_context_menu(self, pos):
        item = self.vault_list.itemAt(pos)
        # Do not move the explorer selection to a row that is not the active
        # tab; the context actions already carry this row's safe name.

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #16171A;
                border: 1px solid #232529;
                border-radius: 8px;
                padding: 5px;
            }
            QMenu::item {
                color: #F4F4F7;
                font-size: 12px;
                font-weight: 600;
                padding: 6px 22px 6px 12px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background-color: rgba(168, 162, 206, 0.12);
                color: #FFFFFF;
            }
            QMenu::separator {
                height: 1px;
                background-color: #232529;
                margin: 4px 8px;
            }
        """)

        if item and item.data(Qt.UserRole):
            safe_name = item.data(Qt.UserRole)

            act_open = QAction("Open", self)
            act_open.triggered.connect(lambda: self.open_track_by_safe_name(safe_name))
            menu.addAction(act_open)

            if safe_name and self.track_tabs.is_open(safe_name):
                act_close = QAction("Close Tab", self)
                act_close.triggered.connect(lambda _checked=False, s=safe_name: self.close_track(s))
                menu.addAction(act_close)

            act_export = QAction("Export as PDF...", self)
            act_export.triggered.connect(lambda: self.export_vault_track_pdf(safe_name))
            menu.addAction(act_export)

            menu.addSeparator()

            act_rename = QAction("Rename...", self)
            act_rename.triggered.connect(lambda: self.rename_vault_track(safe_name))
            menu.addAction(act_rename)

            act_dup = QAction("Duplicate", self)
            act_dup.triggered.connect(lambda: self.duplicate_vault_track(safe_name))
            menu.addAction(act_dup)

            act_del = QAction("Delete Track", self)
            act_del.triggered.connect(lambda: self.delete_track(safe_name))
            menu.addAction(act_del)

            menu.addSeparator()

            act_reveal = QAction("Show in File Explorer", self)
            act_reveal.triggered.connect(lambda: self.reveal_vault_track_in_explorer(safe_name))
            menu.addAction(act_reveal)

            act_props = QAction("Properties", self)
            act_props.triggered.connect(lambda: self.show_vault_track_properties(safe_name))
            menu.addAction(act_props)
        else:
            act_new = QAction("New Track", self)
            act_new.triggered.connect(self.new_track)
            menu.addAction(act_new)

        menu.exec(self.vault_list.mapToGlobal(pos))

    def rename_vault_track(self, safe_name: str):
        src_path = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(src_path):
            return

        data = read_encrypted_profile_json(src_path, self.profile_dir, default={"title": safe_name}) or {"title": safe_name}
        old_title = data.get("title") or safe_name

        new_title, ok = QInputDialog.getText(
            self,
            "Rename Track",
            "Enter new track title:",
            text=old_title,
        )
        if not ok or not new_title.strip():
            return

        clean_title = new_title.strip()
        new_safe = self._sanitize_track_filename(clean_title)
        dst_path = os.path.join(self.vault_dir, f"{new_safe}.json")

        if new_safe != safe_name and os.path.exists(dst_path):
            NocturneMessageBox.warning(self, "Already Exists", f"A track named '{new_safe}' already exists in Vault.")
            return

        now_dt = datetime.now()
        data["title"] = clean_title
        data["updated_at"] = now_dt.strftime("%d %b %Y • %I:%M %p")
        data["updated_iso"] = now_dt.isoformat()

        write_encrypted_profile_json(dst_path, data, self.profile_dir)
        if new_safe != safe_name and os.path.exists(src_path):
            os.remove(src_path)

        # Jika lagu yang di-rename sedang dibuka dalam editor, kemas kini tajuk aktif supaya tidak tercipta fail lama
        cur_editor_safe = getattr(self, "current_track_safe_name", None) or self._sanitize_track_filename(self.track_title_input.text().strip() or "Untitled_Track")
        # Rename the tab whether it is active or in the background.
        if self.track_tabs.is_open(safe_name):
            self.track_tabs.rename(safe_name, new_safe)
        elif cur_editor_safe == safe_name:
            self.track_tabs.open(new_safe)
        if cur_editor_safe == safe_name:
            self._is_loading_track = True
            try:
                self.track_title_input.setText(clean_title)
                self.track_title_input.setCursorPosition(0)
                self.track_title_input.deselect()
                self.setWindowTitle("nocturne")
            finally:
                self._is_loading_track = False

        self.load_vault_list(select_filename=new_safe)

    def duplicate_vault_track(self, safe_name: str):
        src_path = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(src_path):
            return

        data = read_encrypted_profile_json(src_path, self.profile_dir, default=None)
        if not isinstance(data, dict):
            return

        base_title = (data.get("title") or safe_name).strip()
        idx = 1
        while True:
            suffix = " (Copy)" if idx == 1 else f" (Copy {idx})"
            cand_title = f"{base_title}{suffix}"
            cand_safe = self._sanitize_track_filename(cand_title)
            dst_path = os.path.join(self.vault_dir, f"{cand_safe}.json")
            if not os.path.exists(dst_path):
                break
            idx += 1

        now_dt = datetime.now()
        now_str = now_dt.strftime("%d %b %Y • %I:%M %p")
        dup_payload = dict(data)
        dup_payload["title"] = cand_title
        dup_payload["created_at"] = now_str
        dup_payload["updated_at"] = now_str
        dup_payload["updated_iso"] = now_dt.isoformat()

        write_encrypted_profile_json(dst_path, dup_payload, self.profile_dir)
        # A copy is newly available, not an opened tab; keep the active row selected.
        self.load_vault_list()

    def _build_formatted_lyric_pdf_html(self, data: dict, safe_name: str) -> str:
        import html as html_mod

        title = data.get("title") or safe_name
        lyrics = data.get("lyrics", "")
        stash = (data.get("stash") or "").strip()
        created_at = data.get("created_at") or ""
        updated_at = data.get("updated_at") or ""

        ui_font_family = html_mod.escape(self.studio_settings.get("font_family", "SF Pro"))
        ui_font_size = max(11, int(self.studio_settings.get("font_size", 15) or 15))
        ui_font_weight = "700" if self.studio_settings.get("font_bold", True) else "500"

        rhyme_win = self.studio_settings.get("rhyme_window", 4)
        granularity = self.studio_settings.get("rhyme_granularity", "syllable")
        hl_rhymes = self.studio_settings.get("highlight_rhymes", True)
        hl_near = self.studio_settings.get("highlight_near_rhymes", True)
        syllable_mode = granularity == "syllable"

        analysis = analyze_lyrics(lyrics, rhyme_window=rhyme_win, granularity=granularity)
        tokens = analysis.get("tokens", [])

        lines = lyrics.splitlines()
        line_offsets = []
        cursor_pos = 0
        for ln in lines:
            line_offsets.append((cursor_pos, cursor_pos + len(ln)))
            cursor_pos += len(ln) + 1

        tokens_by_line = [[] for _ in lines]
        line_idx = 0
        for tok in tokens:
            while line_idx < len(line_offsets) and tok["start"] >= line_offsets[line_idx][1] + 1:
                line_idx += 1
            if line_idx < len(line_offsets):
                tokens_by_line[line_idx].append(tok)

        rendered_blocks = []
        for idx, raw_line in enumerate(lines):
            stripped = raw_line.strip()
            is_header = (
                stripped.startswith("[")
                and stripped.endswith("]")
                and not re.match(r"^\[\d{1,2}:\d{2}\]$", stripped)
            )

            if not stripped:
                rendered_blocks.append('<div style="height:14px;">&nbsp;</div>')
                continue

            if is_header:
                rendered_blocks.append(
                    f'<div style="color:#C9C4E8; font-weight:800; font-size:{ui_font_size}pt; '
                    f'margin-top:14px; margin-bottom:4px; letter-spacing:0px;">'
                    f'{html_mod.escape(stripped)}'
                    f'</div>'
                )
                continue

            line_start, _ = line_offsets[idx]
            spans = []

            # Timestamp [MM:SS]
            for ts_m in re.finditer(r"\[\d{1,2}:\d{2}\]", raw_line):
                spans.append((
                    ts_m.start(),
                    ts_m.end(),
                    'background-color:#232529; color:#C9C4E8; font-weight:700; border-radius:4px; padding:1px 4px;',
                ))

            # Rhyme & Near-Rhyme Highlights
            for tok in tokens_by_line[idx]:
                rel_s = max(0, tok["start"] - line_start)
                rel_e = min(len(raw_line), tok["end"] - line_start)
                if rel_e <= rel_s:
                    continue

                if hl_rhymes and tok.get("rhyme_group") is not None:
                    if syllable_mode:
                        s_rel = max(rel_s, min(tok.get("rhyme_start", tok["start"]) - line_start, rel_e))
                        e_rel = min(rel_e, max(tok.get("rhyme_end", tok["end"]) - line_start, s_rel))
                    else:
                        s_rel, e_rel = rel_s, rel_e

                    bg_hex, fg_hex = RHYME_PALETTE[tok["color_idx"] % len(RHYME_PALETTE)]
                    spans.append((
                        s_rel,
                        e_rel,
                        f'background-color:{bg_hex}; color:{fg_hex}; font-weight:{ui_font_weight}; border-radius:4px;',
                    ))
                elif hl_near and tok.get("near_rhyme") and tok.get("rhyme_group") is None:
                    spans.append((
                        rel_s,
                        rel_e,
                        'border-bottom:1.5px dotted #A8A2CE; color:#C9C4E8;',
                    ))

            spans.sort(key=lambda x: (x[0], -(x[1] - x[0])))

            parts = []
            pos = 0
            for s_i, e_i, css in spans:
                if s_i < pos:
                    continue
                if s_i > pos:
                    parts.append(html_mod.escape(raw_line[pos:s_i]))
                parts.append(f'<span style="{css}">{html_mod.escape(raw_line[s_i:e_i])}</span>')
                pos = e_i
            if pos < len(raw_line):
                parts.append(html_mod.escape(raw_line[pos:]))

            line_html = "".join(parts).replace("  ", " &nbsp;")
            rendered_blocks.append(
                f'<div style="color:#F4F4F7; font-size:{ui_font_size}pt; font-weight:{ui_font_weight}; '
                f'line-height:1.55; margin-bottom:2px;">'
                f'{line_html}'
                f'</div>'
            )

        meta_bits = [f"{analysis.get('total_rhymes', 0)} Rhymes", f"Profile: {self.profile_name}"]
        if created_at:
            meta_bits.append(f"Created: {created_at}")
        elif updated_at:
            meta_bits.append(f"Updated: {updated_at}")

        stash_block = ""
        if stash:
            stash_lines_html = "<br>".join(html_mod.escape(l) for l in stash.splitlines())
            stash_block = f"""
            <div style="margin-top:26px; padding:14px 16px; background-color:#16171A; border:1px solid #232529; border-radius:8px;">
                <div style="color:#A8A2CE; font-size:9pt; font-weight:800; letter-spacing:0.05em; margin-bottom:6px;">
                    SCRAPBOOK
                </div>
                <div style="color:#E4E5E7; font-size:{max(11, ui_font_size - 2)}pt; line-height:1.5;">
                    {stash_lines_html}
                </div>
            </div>
            """

        return f"""
        <html>
        <body style="background-color:#0E0E13; color:#F4F4F7; font-family:'{ui_font_family}', 'Segoe UI', sans-serif; margin:0; padding:0;">
            <div style="background-color:#16171A; border:1px solid #232529; border-left:4px solid #A8A2CE; border-radius:8px; padding:14px 18px; margin-bottom:18px;">
                <div style="color:#A8A2CE; font-size:8.5pt; font-weight:800; letter-spacing:0.05em;">
                    NOCTURNE // LYRIC SHEET
                </div>
                <div style="color:#FFFFFF; font-size:19pt; font-weight:800; margin-top:3px;">
                    {html_mod.escape(title)}
                </div>
                <div style="color:#8E939E; font-size:9.5pt; font-weight:600; margin-top:5px;">
                    {html_mod.escape("  •  ".join(meta_bits))}
                </div>
            </div>

            <div>
                {"".join(rendered_blocks)}
            </div>

            {stash_block}
        </body>
        </html>
        """

    def export_vault_track_pdf(self, safe_name: str):
        from PySide6.QtGui import QPdfWriter, QPageSize, QPageLayout, QTextDocument, QAbstractTextDocumentLayout
        from PySide6.QtCore import QMarginsF, QRectF, QSizeF

        src_path = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(src_path):
            return

        data = read_encrypted_profile_json(src_path, self.profile_dir, default={}) or {}
        title = data.get("title") or safe_name
        default_file = f"{self._sanitize_track_filename(title)}.pdf"

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Lyric Sheet (.PDF)",
            default_file,
            "PDF Document (*.pdf)",
        )
        if not save_path:
            return

        try:
            html_content = self._build_formatted_lyric_pdf_html(data, safe_name)

            writer = QPdfWriter(save_path)
            writer.setPageSize(QPageSize(QPageSize.A4))
            writer.setResolution(150)
            # Zero page margin supaya warna background #0E0E13 penuh tanpa border putih
            writer.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)

            full_rect = writer.pageLayout().paintRectPixels(writer.resolution())
            page_w = float(full_rect.width())
            page_h = float(full_rect.height())
            inner_pad = 72.0  # padding dalaman ~12mm di atas latar gelap

            doc = QTextDocument()
            ui_font = safe_qfont(
                self.studio_settings.get("font_family", "SF Pro"),
                max(11, int(self.studio_settings.get("font_size", 15) or 15)),
                bold=self.studio_settings.get("font_bold", True),
            )
            doc.setDefaultFont(ui_font)
            doc.setDocumentMargin(0)
            doc.setHtml(html_content)
            doc.setPageSize(QSizeF(page_w - (inner_pad * 2.0), page_h - (inner_pad * 2.0)))

            painter = QPainter(writer)
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setRenderHint(QPainter.TextAntialiasing, True)

            bg_color = QColor("#0E0E13")
            total_pages = max(1, doc.pageCount())
            content_h = page_h - (inner_pad * 2.0)

            for page_idx in range(total_pages):
                if page_idx > 0:
                    writer.newPage()

                # Cat latar gelap penuh hingga ke hujung kertas (tiada border putih)
                painter.save()
                painter.fillRect(QRectF(0, 0, page_w, page_h), bg_color)
                painter.restore()

                painter.save()
                painter.translate(inner_pad, inner_pad - (page_idx * content_h))
                clip_rect = QRectF(0, page_idx * content_h, page_w - (inner_pad * 2.0), content_h)
                painter.setClipRect(clip_rect)

                ctx = QAbstractTextDocumentLayout.PaintContext()
                ctx.clip = clip_rect
                doc.documentLayout().draw(painter, ctx)
                painter.restore()

            painter.end()
            NocturneMessageBox.information(self, "PDF Exported", f"Formatted lyric PDF saved to:\n{save_path}")
        except Exception as e:
            NocturneMessageBox.critical(self, "Export Failed", f"Could not generate PDF:\n{e}")

    def reveal_vault_track_in_explorer(self, safe_name: str):
        fpath = os.path.normpath(os.path.join(self.vault_dir, f"{safe_name}.json"))
        if os.name == "nt" and os.path.exists(fpath):
            subprocess.Popen(["explorer", "/select,", fpath])
        elif os.path.exists(self.vault_dir):
            os.startfile(self.vault_dir)

    def show_vault_track_properties(self, safe_name: str):
        fpath = os.path.join(self.vault_dir, f"{safe_name}.json")
        if not os.path.exists(fpath):
            return

        data = read_encrypted_profile_json(fpath, self.profile_dir, default={}) or {}
        lyrics = data.get("lyrics", "")
        line_cnt = len([l for l in lyrics.splitlines() if l.strip()])
        word_cnt = len(re.findall(r"[A-Za-z0-9'-]+", lyrics))
        beat_name = os.path.basename(data["beat_path"]) if data.get("beat_path") else "None"
        size_kb = os.path.getsize(fpath) / 1024.0

        info = (
            f"Title: {data.get('title', safe_name)}\n"
            f"File: {safe_name}.json ({size_kb:.1f} KB • Encrypted)\n"
            f"Length: {line_cnt} lines  •  {word_cnt} words\n"
            f"Linked Beat: {beat_name}\n"
            f"Created: {data.get('created_at', 'Unknown')}\n"
            f"Last Modified: {data.get('updated_at', 'Unknown')}"
        )
        NocturneMessageBox.information(self, f"Properties — {data.get('title', safe_name)}", info)

    def _generate_unique_new_track_title(self) -> str:
        idx = 1
        while True:
            candidate = f"New_Track_{idx:02d}"
            if not os.path.exists(os.path.join(self.vault_dir, f"{candidate}.json")):
                return candidate
            idx += 1

    # --- NEUTRAL STATE / CLOSE TRACK ---
    @staticmethod
    def _focus_is_text_input() -> bool:
        """Esc / Ctrl+W must never hijack focus while the user is typing."""
        focus = QApplication.focusWidget()
        return isinstance(focus, (QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox))

    @property
    def current_track_safe_name(self):
        """The active tab is the one source of truth for the open lyric sheet."""
        tabs = getattr(self, "track_tabs", None)
        return tabs.active if tabs is not None else None

    @current_track_safe_name.setter
    def current_track_safe_name(self, safe_name):
        safe_name = (safe_name or "").strip() or None
        if safe_name:
            self.track_tabs.open(safe_name)
        else:
            self.track_tabs.deactivate()

    def _sheet_has_content(self) -> bool:
        """True once the active sheet holds anything worth storing as a track."""
        if self.track_title_input.text().strip():
            return True
        if self.lyric_editor.toPlainText().strip() or self.stash_editor.toPlainText().strip():
            return True
        if self.line_timestamps or self.lrc_section_pins:
            return True
        return bool(self.beat_markers or self.beat_path)

    def _has_active_workspace(self) -> bool:
        if getattr(self, "current_track_safe_name", None):
            return True
        editor = getattr(self, "lyric_editor", None)
        return bool(editor is not None and editor.toPlainText().strip())

    def _update_close_track_action_state(self):
        btn = getattr(self, "btn_close_track", None)
        if btn is not None:
            btn.setEnabled(self._has_active_workspace())

    def _flush_pending_track_save(self) -> bool:
        """Flush the debounced autosave without inventing a track from an empty sheet."""
        timer = getattr(self, "realtime_vault_timer", None)
        if timer is None or not timer.isActive():
            return True
        timer.stop()
        has_current = bool(getattr(self, "current_track_safe_name", None))
        has_lyrics = bool(self.lyric_editor.toPlainText().strip())
        # A stash-only Home scrapbook belongs to no track yet; never turn it
        # into an accidental "Untitled_Track" just because the app is closing.
        if not (has_current or has_lyrics):
            return True
        try:
            self.save_track()
            return True
        except Exception as exc:
            print(f"Close Track: could not save pending edits: {exc}", file=sys.stderr)
            return False

    def _on_escape_pressed(self):
        if self.find_bar_widget.isVisible():
            self.clear_lyric_search()
            return
        if self._focus_is_text_input():
            return
        self.close_track()

    def _on_close_track_shortcut(self):
        if self._focus_is_text_input():
            return
        self.close_track()

    # --- DORMANT / NEUTRAL WORKSPACE STATE ---
    _IDLE_PROMPT = "Select or create a track to begin"

    def _idle_state_key(self) -> str:
        editor = getattr(self, "lyric_editor", None)
        if editor is not None and editor.toPlainText().strip():
            return "active"
        return "no_lyrics" if getattr(self, "current_track_safe_name", None) else "no_track"

    _IDLE_CAPTION_QSS = (
        "QLabel#PenCaption { font-size: 10px; font-weight: 700;"
        " background: transparent; border: none; }"
    )

    def _sync_idle_state(self, force: bool = False):
        """Mirror one dormant state across the gauge, Analysis page and lyric canvas."""
        if not hasattr(self, "sidebar_gauge") or not hasattr(self, "cadence_label"):
            return
        state = self._idle_state_key()
        if not force and state == getattr(self, "_idle_state", None):
            return
        was_idle = getattr(self, "_idle_state", None) in ("no_track", "no_lyrics")
        self._idle_state = state
        idle = state != "active"
        clickable = state == "no_track"

        self.sidebar_gauge.set_idle(idle)
        self.sidebar_gauge.set_clickable(clickable)
        base_font = QFont(getattr(self, "_cadence_base_font", self.cadence_label.font()))
        if idle:
            self.cadence_label.setText("NO TRACK LOADED" if clickable else "NO LYRICS YET")
            self.cadence_label.setStyleSheet(self._IDLE_CAPTION_QSS)
            self.cadence_label.set_link(clickable)
            base_font.setPixelSize(10)
            base_font.setWeight(QFont.Weight.DemiBold)
            self.cadence_label.setFont(base_font)
            self.cadence_label.set_tracking(0.5, "#6E727A", "#B9BBBF" if clickable else None)
            self.cadence_label.setToolTip(
                "Create a track or open one from the Vault" if clickable else ""
            )
        else:
            self.cadence_label.setText("SOLID CADENCE")
            self.cadence_label.setStyleSheet("")
            self.cadence_label.set_link(False)
            self.cadence_label.setFont(base_font)
            self.cadence_label.set_tracking(0.0)
            self.cadence_label.setToolTip("")

        page = getattr(self, "analysis_page", None)
        if page is not None:
            page.set_idle(state)
        editor = getattr(self, "lyric_editor", None)
        if editor is not None and hasattr(editor, "set_empty_hint"):
            editor.set_empty_hint(self._IDLE_PROMPT if state == "no_track" else "")
        if was_idle and not idle:
            rating = getattr(self, "last_rating_result", None)
            if rating:
                self.sidebar_gauge.set_score(rating.get("overall", 0), "#A8A2CE", animate=False)

    def _build_idle_menu(self) -> QMenu:
        """Short menu behind the dormant gauge: start a track or browse the Vault."""
        menu = QMenu(self)
        act_new = QAction("+ New Track", self)
        act_new.triggered.connect(self.new_track)
        menu.addAction(act_new)
        act_open = QAction("Open Track from Vault", self)
        act_open.triggered.connect(lambda: self.show_workspace_page("lyrics"))
        menu.addAction(act_open)
        return menu

    def _on_idle_gauge_clicked(self):
        """The dormant gauge is a quiet entry point into a new or existing track."""
        if getattr(self, "_idle_state", None) != "no_track":
            return
        menu = self._build_idle_menu()
        anchor = self.sidebar_gauge.mapToGlobal(
            QPoint(self.sidebar_gauge.width() // 2, self.sidebar_gauge.height())
        )
        menu.exec(anchor)

    def _reset_neutral_inspector(self):
        """Return the right-hand analysis/status surfaces to their unloaded defaults."""
        t = get_obsidian_palette()

        if hasattr(self, "rate_scan_timer"):
            self.rate_scan_timer.stop()
        if hasattr(self, "rate_scan_bar"):
            self.rate_scan_bar.setVisible(False)
            self.rate_scan_bar.setValue(0)
        if hasattr(self, "btn_rate_now"):
            self.btn_rate_now.setEnabled(True)
        self.last_rating_result = None
        self._last_analysis_result = None

        if hasattr(self, "sidebar_gauge"):
            self.sidebar_gauge.set_score(0, "#A8A2CE", animate=False)
        if hasattr(self, "rate_tier_lbl"):
            self.rate_tier_lbl.setText("READY TO SCAN")
            self.rate_tier_lbl.setStyleSheet(
                f"color: {t.get('accent_hover', '#C9C4E8')}; font-size: 11px; "
                "font-weight: 800; border: none;"
            )
        if hasattr(self, "mini_multie_lbl"):
            self.mini_multie_lbl.setText("Rhyme: —  •  Flow: —")
        if hasattr(self, "mini_struct_lbl"):
            self.mini_struct_lbl.setText("Structure: —  •  Vocab: —")
        if hasattr(self, "mini_near_lbl"):
            self.mini_near_lbl.setText("Near: —")
        if hasattr(self, "stat_rhymes"):
            self.stat_rhymes.setText("RHYMES: 0")

        # Rhyme scheme dots / badge belong to the closed sheet.
        if hasattr(self, "rhyme_badge"):
            self.rhyme_badge.setText("Rhymes:")
            self.rhyme_badge.setVisible(False)
        if hasattr(self, "rhyme_dots"):
            for dot in self.rhyme_dots:
                dot.setVisible(False)
        # Rhyme Engine readouts echo a word from the closed sheet. Invalidate any
        # in-flight lookup so a late worker cannot repaint them after the reset.
        self._rhyme_lookup_job_id = getattr(self, "_rhyme_lookup_job_id", 0) + 1
        self._last_inspected_word = ""
        if hasattr(self, "_rhyme_spin_timer"):
            self._rhyme_spin_timer.stop()
        if hasattr(self, "lbl_rhyme_loading"):
            self.lbl_rhyme_loading.setVisible(False)
        self._last_lookup_word = ""
        if hasattr(self, "inspected_meta"):
            self.inspected_meta.setText("No word selected")
        if hasattr(self, "rhyme_search"):
            self.rhyme_search.blockSignals(True)
            self.rhyme_search.clear()
            self.rhyme_search.blockSignals(False)
        if hasattr(self, "_rhyme_search_timer"):
            self._rhyme_search_timer.stop()
        self._rhyme_filter = "ALL"
        self._rhyme_buckets = {"ALL": [], "EN": [], "BM": [], "PACKS": [], "SLANT": []}
        self._rhyme_page = 0
        for key, chip in getattr(self, "_rhyme_chips", {}).items():
            chip.blockSignals(True)
            chip.setChecked(key == "ALL")
            chip.blockSignals(False)
        if hasattr(self, "list_rhymes"):
            self._refresh_rhyme_list()

        # Overview values are rebuilt from the now-empty editor.
        self._refresh_lyrics_overview()
        if hasattr(self, "ov_analysis"):
            self.ov_analysis.setText("No")
        if hasattr(self, "ov_status_lbl"):
            self.ov_status_lbl.setObjectName("StatusDraft")
            self.ov_status_lbl.style().unpolish(self.ov_status_lbl)
            self.ov_status_lbl.style().polish(self.ov_status_lbl)

        # Collapse the independent inspector section; its header stays available.
        status_sec = getattr(self, "status_sec", None)
        if status_sec is not None:
            status_sec.set_expanded(False)
            status_sec.set_summary("")
        if hasattr(self, "right_scroll"):
            self.right_scroll.verticalScrollBar().setValue(0)

        # Every dormant surface reports the same neutral state.
        self._sync_idle_state(force=True)

    def close_track(self, safe_name: str | None = None):
        """Close one tab, activating its nearest neighbour; the last tab goes neutral."""
        target = safe_name or getattr(self, "current_track_safe_name", None)

        # Closing an inactive tab must leave the active lyric sheet untouched.
        if target and target != getattr(self, "current_track_safe_name", None):
            if self.track_tabs.is_open(target):
                self.track_tabs.close(target)
                self.load_vault_list()
                self._update_close_track_action_state()
            return

        neighbour = self.track_tabs.neighbor_for_close(target) if target else None

        if not self._has_active_workspace():
            if hasattr(self, "center_stack") and self.center_stack.currentWidget() is not self.home_page:
                self.show_workspace_page("home")
            self._update_close_track_action_state()
            return

        if not self._flush_pending_track_save():
            timer = getattr(self, "realtime_vault_timer", None)
            if timer is not None:
                timer.start()
            NocturneMessageBox.warning(
                self,
                "Close Track",
                "The active track could not be saved. Nothing was closed so your edits stay in place.",
            )
            return

        # A draft saved by the flush may have just become the active tab, and
        # an in-place rename can change the closing tab's safe name.
        if not target:
            target = getattr(self, "current_track_safe_name", None)
            neighbour = None
        elif not self.track_tabs.is_open(target):
            current_safe = getattr(self, "current_track_safe_name", None)
            if current_safe and self.track_tabs.is_open(current_safe):
                target = current_safe

        self.realtime_vault_timer.stop()
        self.rate_scan_timer.stop()
        if target:
            self.track_tabs.close(target)

        # Browser-style close: nearest remaining tab, otherwise neutral Home.
        if neighbour and os.path.exists(os.path.join(self.vault_dir, f"{neighbour}.json")):
            self.open_track_by_safe_name(neighbour)
            self._update_close_track_action_state()
            return
        # If the neighbour's file vanished, keep the row/active-tab invariant by
        # activating another surviving open tab before falling back to Home.
        for fallback in self.track_tabs.open_tabs:
            if os.path.exists(os.path.join(self.vault_dir, f"{fallback}.json")):
                self.open_track_by_safe_name(fallback)
                self._update_close_track_action_state()
                return
        self._is_loading_track = True
        try:
            self.current_track_safe_name = None
            self.current_track_created_at = None

            self.unload_beat(persist=False)

            self.track_title_input.clear()
            self.lyric_editor.clear()
            self.line_timestamps = {}
            self.lrc_section_pins = {}
            self.lyric_editor.line_timestamps = {}
            self.lyric_sync_active = False
            self._active_timed_line = -1
            self.lyric_editor.set_sync_state(False)
            self.stash_editor.clear()

            # Emptying the editor cancels any stale analysis job and clears tokens/spans.
            self.lyric_editor.analysis_timer.stop()
            self.lyric_editor.run_analysis()
            self.lyric_editor.analysis_timer.stop()
            self.lyric_editor.document().clearUndoRedoStacks()
            self.stash_editor.document().clearUndoRedoStacks()

            self.toggle_rhyme_solo(None)
            self.stat_rhymes.setText("RHYMES: 0")
            self.lbl_section_marker.setText("")
            if hasattr(self, "lyric_search_input"):
                self.lyric_search_input.blockSignals(True)
                self.lyric_search_input.clear()
                self.lyric_search_input.blockSignals(False)
            self.perform_lyric_search("")
            if hasattr(self, "find_bar_widget"):
                self.find_bar_widget.setVisible(False)

            self._reset_neutral_inspector()
            self.setWindowTitle("nocturne")
        finally:
            self._is_loading_track = False

        # Rebuild the now-empty tab strip so no stale row survives the last close.
        self.load_vault_list()
        self.vault_list.clearSelection()
        self.vault_list.setCurrentRow(-1)
        self._refresh_vault_selection()
        self.show_workspace_page("home")
        self._update_close_track_action_state()
        self.nav_home.setFocus(Qt.OtherFocusReason)
        self.vault_list.scrollToTop()
        # A pending save rebuilds the explorer and restores its old scroll offset
        # on a zero-timer; run after that restore so the neutral list starts at the top.
        QTimer.singleShot(0, self.vault_list.scrollToTop)
        # Reach the tab strip's final state before deciding what the workspace shows.
        self._sync_idle_state(force=True)

    def new_track(self):
        if getattr(self, "realtime_vault_timer", None) and self.realtime_vault_timer.isActive():
            self.realtime_vault_timer.stop()
            self.save_track()

        if self.is_playing:
            self.player.stop()
            self.is_playing = False
        self.player.setSource(QUrl())
        self.beat_path = None
        self.beat_duration_ms = 0
        self.beat_markers = []
        self._clear_auto_clock()
        if hasattr(self, "beat_seekbar"):
            self.beat_seekbar.set_duration(0)
            self.beat_seekbar.set_position(0)
            self.beat_seekbar.clear_waveform()
            self.lbl_beat_time.setText("00:00 / 00:00")
        self._refresh_markers_ui()
        self._update_play_button_state()
        self._update_beat_button_state()

        new_title = self._generate_unique_new_track_title()
        self.current_track_safe_name = None
        self.current_track_created_at = None
        self.track_title_input.setText(new_title)
        self.track_title_input.setCursorPosition(0)
        self.track_title_input.deselect()
        self.lyric_editor.clear()
        self.stash_editor.clear()
        self.toggle_rhyme_solo(None)
        self.stat_rhymes.setText("RHYMES: 0")
        self.lbl_section_marker.setText("NO SECTION")
        if hasattr(self, "lyric_search_input"):
            self.lyric_search_input.blockSignals(True)
            self.lyric_search_input.clear()
            self.lyric_search_input.blockSignals(False)
        self.perform_lyric_search("")
        if hasattr(self, "find_bar_widget"):
            self.find_bar_widget.setVisible(False)
        t_new = get_obsidian_palette()
        self.sidebar_gauge.set_score(0, "#A8A2CE", animate=False)
        self.rate_tier_lbl.setText("READY TO SCAN")
        self.rate_tier_lbl.setStyleSheet(
            f"color: {t_new.get('accent_hover', '#C9C4E8')}; font-size: 11px; font-weight: 800; border: none;"
        )
        self.mini_multie_lbl.setText("Rhyme: —  •  Flow: —")
        self.mini_struct_lbl.setText("Structure: —  •  Vocab: —")
        self.mini_near_lbl.setText("Near: —")
        self.last_rating_result = None
        self.save_track()
        self._sync_idle_state(force=True)
        self.show_workspace_page("editor")
        self._update_close_track_action_state()
        self.lyric_editor.setFocus()

# =====================================================================
# APPLICATION CONTROLLER
# =====================================================================
class NocturneAppController:
    def __init__(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.profiles_root = os.path.join(self.base_dir, "profiles")
        self.main_window = None

    def _adopt_window(self, window):
        self.main_window = window

    def launch_profile_picker(self):
        picker = ProfileLauncherDialog(self.profiles_root)
        if picker.exec() == QDialog.Accepted and picker.selected_profile:
            self.main_window = NocturneMainWindow(
                profiles_root=self.profiles_root,
                profile_name=picker.selected_profile,
                on_switch_profile_callback=self.launch_profile_picker
            )
            self.main_window.on_window_replaced = self._adopt_window
            self.main_window.show()
        else:
            if not self.main_window or self.main_window.switch_requested:
                QApplication.quit()


if __name__ == "__main__":
    ensure_offline_corpora()
    if sys.platform == "win32":
        # Without its own ID, Windows shows the Python icon on the taskbar.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Nocturne.Studio")
    app = QApplication(sys.argv)
    app.setWindowIcon(get_nocturne_app_icon())

    register_local_fonts()
    base_font = safe_qfont("SF-Pro-Display-Regular", 10, bold=False)
    app.setFont(base_font)

    def _on_sf_fonts_ready():
        register_local_fonts()
        app.setFont(safe_qfont("SF-Pro-Display-Regular", 10, bold=False))
        app.setStyleSheet(build_obsidian_qss())

    sf_worker = SFProProvisionWorker()
    sf_worker.fonts_installed.connect(_on_sf_fonts_ready)
    sf_worker.start()

    app.setStyleSheet(build_obsidian_qss())
    install_nocturne_tooltips(app)
    controller = NocturneAppController()
    controller.launch_profile_picker()
    sys.exit(app.exec())
