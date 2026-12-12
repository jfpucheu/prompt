"""
PromptingLive — Prompteur musical pour groupes live.
Affiche paroles et accords depuis des fichiers .prompt numérotés.
Écran externe si branché, sinon plein écran sur l'écran principal.
"""
import os
import sys
import subprocess
import traceback

_DEFAULT_FONT = "Menlo" if sys.platform == "darwin" else "Courier New"


def _prevent_sleep():
    """Empêche la mise en veille de l'écran. macOS → caffeinate, Windows → SetThreadExecutionState."""
    if sys.platform == "win32":
        import ctypes
        ES_CONTINUOUS       = 0x80000000
        ES_DISPLAY_REQUIRED = 0x00000002
        ES_SYSTEM_REQUIRED  = 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(
            ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED
        )
        return None
    if sys.platform != "darwin":
        return None
    try:
        # -w : caffeinate s'arrête avec l'application, même après un plantage
        # (sinon le Mac ne se mettait plus jamais en veille).
        return subprocess.Popen(["/usr/bin/caffeinate", "-d", "-i", "-w", str(os.getpid())])
    except OSError:
        return None


def _allow_sleep(handle):
    """Annule _prevent_sleep()."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)  # ES_CONTINUOUS seul = reset
    elif handle is not None:
        handle.terminate()


def _install_excepthook():
    """Journalise les exceptions au lieu de quitter.

    Sans excepthook personnalisé, PyQt6 termine l'application (qFatal) sur toute
    exception non rattrapée dans un slot : un bug mineur couperait le prompteur
    en plein concert.
    """
    def hook(exc_type, exc, tb):
        sys.stderr.write("[PromptingLive] Erreur inattendue :\n")
        traceback.print_exception(exc_type, exc, tb)
    sys.excepthook = hook


# ─── Internationalisation ─────────────────────────────────────────────────────

_LANG = "fr"

_TR = {
    "fr": {
        "ctrl_title":     "PromptingLive — Contrôle",
        "app_title":      "PromptingLive  —  Prompteur musical",
        "no_dir":         "Aucun répertoire sélectionné",
        "browse":         "Choisir…",
        "reload":         "↺  Recharger",
        "edit_songs":     "✏  Éditer les chansons",
        "songs_label":    "Chansons (double-clic pour lancer depuis cette chanson) :",
        "font_label":     "Police :",
        "scroll_label":   "Défilement :",
        "slow":           "Lent",
        "fast":           "Rapide",
        "screens_label":  "Diffusion sur :",
        "refresh_tip":    "Actualiser les écrans",
        "web_label":      "iPad / web :",
        "web_starting":   "démarrage…",
        "port_error":     "Erreur port : ",
        "launch":         "▶   Lancer le prompteur",
        "stop":           "■   Arrêter le prompteur",
        "pedal":          "Pédale BT",
        "speed_label":    "Vitesse :",
        "pedal_hint":     "↓ / Espace  défilement     ↓ en bas de page → chanson suivante",
        "key_received":   "Touche reçue : ",
        "pedal_down_tag": "  ← pédale ↓",
        "pedal_up_tag":   "  ← pédale ↑",
        "clock":          "Horloge",
        "size_label":     "Taille :",
        "screen_n":       "Écran {}",
        "screen_tip":     "Clic gauche : sélectionner\nClic droit : identifier l'écran",
        "choose_dir":     "Choisir le répertoire des chansons",
        "error":          "Erreur : ",
        "autoscroll":     "Défilement auto",
        "tab_main":       "Accueil",
        "tab_params":     "Paramètres",
        "prompter_hint":  "← préc   ↑↓ défilement   → suiv   S auto-scroll   A accords   Ctrl ± zoom   Échap quitter",
        "copy":           "Copier",
        "copied":         "Copié ✓",
        "web_hint":       "Ouvrez cette adresse sur l'iPad (même réseau Wi-Fi).",
        "settings_display": "AFFICHAGE",
        "settings_pedal":   "PÉDALE BLUETOOTH",
        "settings_clock":   "HORLOGE",
    },
    "en": {
        "ctrl_title":     "PromptingLive — Control",
        "app_title":      "PromptingLive  —  Live Prompter",
        "no_dir":         "No directory selected",
        "browse":         "Browse…",
        "reload":         "↺  Reload",
        "edit_songs":     "✏  Edit songs",
        "songs_label":    "Songs (double-click to start from this song):",
        "font_label":     "Font:",
        "scroll_label":   "Scroll:",
        "slow":           "Slow",
        "fast":           "Fast",
        "screens_label":  "Display on:",
        "refresh_tip":    "Refresh screens",
        "web_label":      "iPad / web:",
        "web_starting":   "starting…",
        "port_error":     "Port error: ",
        "launch":         "▶   Launch prompter",
        "stop":           "■   Stop prompter",
        "pedal":          "BT Pedal",
        "speed_label":    "Speed:",
        "pedal_hint":     "↓ / Space  scroll     ↓ at bottom → next song",
        "key_received":   "Key received: ",
        "pedal_down_tag": "  ← pedal ↓",
        "pedal_up_tag":   "  ← pedal ↑",
        "clock":          "Clock",
        "size_label":     "Size:",
        "screen_n":       "Screen {}",
        "screen_tip":     "Left click: select\nRight click: identify screen",
        "choose_dir":     "Choose songs directory",
        "error":          "Error: ",
        "autoscroll":     "Auto-scroll",
        "tab_main":       "Main",
        "tab_params":     "Settings",
        "prompter_hint":  "← prev   ↑↓ scroll   → next   S auto-scroll   A chords   Ctrl ± zoom   Esc quit",
        "copy":           "Copy",
        "copied":         "Copied ✓",
        "web_hint":       "Open this address on the iPad (same Wi-Fi network).",
        "settings_display": "DISPLAY",
        "settings_pedal":   "BLUETOOTH PEDAL",
        "settings_clock":   "CLOCK",
    },
}

def _t(key: str) -> str:
    return _TR.get(_LANG, _TR["fr"]).get(key, key)


from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QListWidget, QLabel, QFileDialog, QFrame, QTextBrowser,
    QComboBox, QSlider, QCheckBox, QSpinBox, QTabWidget,
    QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox,
)
from PyQt6.QtCore import Qt, QSettings, QFileSystemWatcher, QTimer, QPropertyAnimation, QEasingCurve, QPoint, QObject, QEvent
from PyQt6.QtGui import QKeySequence, QShortcut, QWheelEvent, QMouseEvent, QFont, QFontMetrics

import os as _os
import sys as _sys
from PyQt6.QtGui import QFontDatabase as _QFontDatabase

def _load_bundled_fonts():
    base = getattr(_sys, "_MEIPASS", _os.path.dirname(_os.path.abspath(__file__)))
    fonts_dir = _os.path.join(base, "fonts")
    if _os.path.isdir(fonts_dir):
        for f in _os.listdir(fonts_dir):
            if f.lower().endswith((".ttf", ".otf", ".ttc")):
                _QFontDatabase.addApplicationFont(_os.path.join(fonts_dir, f))

from parsers import load_songs, Song
import theme


def _settings() -> QSettings:
    return QSettings("PromptingLive", "PromptingLive")


def _migrate_legacy_settings():
    """Reprend les réglages enregistrés sous l'ancien nom « Prompt-Live ».

    Appelé une fois au démarrage : sans ça, les utilisateurs des versions
    précédentes perdraient leur dossier de chansons, police, pédale, etc.
    """
    new = _settings()
    if new.value("migrated_from_prompt_live", False, type=bool):
        return
    old = QSettings("Prompt-Live", "Prompt-Live")
    for key in old.allKeys():
        if not new.contains(key):
            new.setValue(key, old.value(key))
    new.setValue("migrated_from_prompt_live", True)
    new.sync()


def _setting_int(settings: QSettings, key: str, default: int, lo: int, hi: int) -> int:
    """Lit un entier borné : une préférence corrompue ne doit pas empêcher le démarrage."""
    try:
        return max(lo, min(hi, int(settings.value(key, default))))
    except (TypeError, ValueError):
        return default


def _is_text_input(widget) -> bool:
    """True si le widget attend une saisie clavier (éditeur, champ, spinbox…)."""
    if isinstance(widget, (QLineEdit, QAbstractSpinBox)):
        return True
    if isinstance(widget, (QTextEdit, QPlainTextEdit)):
        return not widget.isReadOnly()
    if isinstance(widget, QComboBox):
        return widget.isEditable()
    return False


_SPEED_PX = {1: 40, 2: 70, 3: 110, 4: 160, 5: 220, 6: 290, 7: 370, 8: 460, 9: 560, 10: 680}
_ANIM_MS  = 380

_AUTO_SCROLL_SPEEDS      = {1: 15, 2: 28, 3: 45, 4: 65, 5: 90, 6: 120, 7: 155, 8: 195, 9: 240, 10: 290}  # px/seconde
_AUTO_SCROLL_INTERVAL_MS = 16

# ─── Support pédale Bluetooth ─────────────────────────────────────────────────
# Touches interceptées globalement pour la pédale (configurables ici)
_PEDAL_DOWN_KEYS = {Qt.Key.Key_Down, Qt.Key.Key_Space, Qt.Key.Key_F5}
_PEDAL_UP_KEYS   = {Qt.Key.Key_Up, Qt.Key.Key_F6}


class _PedalFilter(QObject):
    """Filtre d'événements global pour la pédale Bluetooth.

    Appui bas  : défilement vers le bas.
    2 appuis consécutifs en bas de page : chanson suivante.
    Appui haut : défilement vers le haut.
    """

    BOTTOM_MARGIN = 8  # px de tolérance pour "en bas"

    def __init__(self, get_prompters):
        super().__init__()
        self._get_prompters = get_prompters
        self.enabled       = True
        self._scroll_px    = _SPEED_PX[3]
        self._bottom_count = 0  # appuis consécutifs en bas de page
        self._top_count    = 0  # appuis consécutifs en haut de page
        self.debug_cb      = None  # optionnel : callback(key_name: str)
        self.autoscroll_mode = False  # True quand la case « Défilement auto » est cochée

    def _at_bottom(self, view) -> bool:
        sb = view.verticalScrollBar()
        return sb.maximum() == 0 or sb.value() >= sb.maximum() - self.BOTTOM_MARGIN

    def _at_top(self, view) -> bool:
        return view.verticalScrollBar().value() <= self.BOTTOM_MARGIN

    def eventFilter(self, _obj, event):
        if event.type() != QEvent.Type.KeyPress:
            return False

        key = event.key()

        if self.debug_cb and not event.isAutoRepeat():
            key_name = QKeySequence(key).toString() or f"0x{key:04X}"
            self.debug_cb(key_name)

        if not self.enabled:
            return False

        is_down = key in _PEDAL_DOWN_KEYS
        is_up   = key in _PEDAL_UP_KEYS
        if not (is_down or is_up):
            return False

        # Ne pas voler Espace / flèches à l'éditeur ou à un champ de saisie
        # quand on corrige une chanson pendant que le prompteur tourne.
        if _is_text_input(QApplication.focusWidget()):
            return False

        prompters = self._get_prompters()
        if not prompters:
            return False

        view = prompters[0].view

        if event.isAutoRepeat():
            return True  # pédale HID : pas d'auto-repeat utile

        # ── Mode défilement auto : chaque appui démarre / met en pause ────────
        if self.autoscroll_mode:
            self._bottom_count = 0
            self._top_count    = 0
            if self._at_bottom(view):
                view.stop_auto_scroll()
                prompters[0].next_song()
            else:
                view.toggle_auto_scroll()
            return True

        # ── Mode manuel ───────────────────────────────────────────────────────
        if is_down:
            self._top_count = 0
            if self._at_bottom(view):
                self._bottom_count += 1
                if self._bottom_count >= 2:
                    self._bottom_count = 0
                    prompters[0].next_song()
            else:
                self._bottom_count = 0
                view._smooth_scroll(self._scroll_px)
            return True

        # is_up
        self._bottom_count = 0
        if self._at_top(view):
            self._top_count += 1
            if self._top_count >= 2:
                self._top_count = 0
                prompters[0].prev_song()
                # Chanson précédente affichée par la fin (on y revient en remontant)
                QTimer.singleShot(150, lambda: view.verticalScrollBar().setValue(
                    view.verticalScrollBar().maximum()))
        else:
            self._top_count = 0
            view._smooth_scroll(-self._scroll_px)
        return True
from renderer import render_html
from web_server import PromptWebServer
from editor import EditorWindow


# ─── Widget de défilement du prompteur ────────────────────────────────────────

class PrompterView(QTextBrowser):
    """QTextBrowser avec gestion du scroll molette et clics de navigation."""

    def __init__(self, on_prev, on_next, on_scroll=None, on_autoscroll_changed=None):
        super().__init__()
        self._on_prev   = on_prev
        self._on_next   = on_next
        self._on_scroll = on_scroll  # callable(ratio: float)
        self._on_autoscroll_changed = on_autoscroll_changed  # callable(active: bool)
        self._scroll_px    = _SPEED_PX[3]
        self._emit_enabled = True
        self._anim = QPropertyAnimation(self.verticalScrollBar(), b"value")
        self._anim.setDuration(_ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.OutQuint)
        self.verticalScrollBar().valueChanged.connect(self._on_value_changed)
        # Auto-scroll
        self._auto_active   = False
        self._auto_accum    = 0.0
        self._auto_px_tick  = _AUTO_SCROLL_SPEEDS[3] * _AUTO_SCROLL_INTERVAL_MS / 1000.0
        self._auto_timer    = QTimer()
        self._auto_timer.setInterval(_AUTO_SCROLL_INTERVAL_MS)
        self._auto_timer.timeout.connect(self._auto_tick)
        self.setReadOnly(True)
        self.setOpenLinks(False)
        self.setStyleSheet("""
            QTextBrowser {
                background-color: #000000;
                border: none;
            }
            QScrollBar:vertical {
                background: #111111;
                width: 6px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #444444;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_PageDown):
            self._on_next()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self._on_prev()
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Space, Qt.Key.Key_F5):
            self._smooth_scroll(self._scroll_px)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_F6):
            self._smooth_scroll(-self._scroll_px)
        else:
            super().keyPressEvent(event)

    def _smooth_scroll(self, delta: int):
        sb  = self.verticalScrollBar()
        if self._anim.state() == QPropertyAnimation.State.Running:
            # Accumule vers la destination courante sans repartir de zéro
            end = max(0, min(sb.maximum(), int(self._anim.endValue()) + delta))
            self._anim.stop()
            self._anim.setStartValue(int(self._anim.currentValue()))
        else:
            end = max(0, min(sb.maximum(), sb.value() + delta))
            self._anim.setStartValue(sb.value())
        self._anim.setEndValue(end)
        self._anim.start()

    def scroll_to(self, target: int):
        """Anime vers une position absolue sans accumulation."""
        sb = self.verticalScrollBar()
        target = max(0, min(sb.maximum(), target))
        if self._anim.state() == QPropertyAnimation.State.Running:
            cur = int(self._anim.currentValue())
        else:
            cur = sb.value()
        if abs(target - cur) < 3:
            return
        self._anim.stop()
        self._anim.setStartValue(cur)
        self._anim.setEndValue(target)
        self._anim.start()

    def scroll_to_block(self, block_number: int):
        """Anime vers la position absolue du bloc N (iPad scroll_block — zoom-indépendant)."""
        doc = self.document()
        block = doc.findBlockByNumber(block_number)
        if block.isValid():
            rect = doc.documentLayout().blockBoundingRect(block)
            self.scroll_to(int(rect.top()))

    def _on_value_changed(self, value: int):
        if self._emit_enabled and self._on_scroll:
            self._on_scroll(value)

    def wheelEvent(self, event: QWheelEvent):
        ticks = event.angleDelta().y() / 120
        self._smooth_scroll(int(-ticks * self._scroll_px))
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.RightButton:
            self._on_next()
        elif event.button() == Qt.MouseButton.LeftButton:
            self._on_prev()

    # ── Auto-scroll ───────────────────────────────────────────────────────────

    def _auto_tick(self):
        sb = self.verticalScrollBar()
        if sb.value() >= sb.maximum():
            self._auto_timer.stop()
            self._auto_active = False
            if self._on_autoscroll_changed:
                self._on_autoscroll_changed(False)
            return
        self._auto_accum += self._auto_px_tick
        if self._auto_accum >= 1.0:
            delta = int(self._auto_accum)
            self._auto_accum -= delta
            sb.setValue(sb.value() + delta)

    def toggle_auto_scroll(self) -> bool:
        self._auto_active = not self._auto_active
        if self._auto_active:
            self._auto_accum = 0.0
            self._auto_timer.start()
        else:
            self._auto_timer.stop()
        if self._on_autoscroll_changed:
            self._on_autoscroll_changed(self._auto_active)
        return self._auto_active

    def set_auto_scroll_active(self, active: bool):
        if active == self._auto_active:
            return
        self.toggle_auto_scroll()

    def set_auto_scroll_speed(self, speed: int):
        self._auto_px_tick = _AUTO_SCROLL_SPEEDS.get(speed, 60) * _AUTO_SCROLL_INTERVAL_MS / 1000.0

    def stop_auto_scroll(self):
        if self._auto_active:
            self._auto_timer.stop()
            self._auto_active = False
            if self._on_autoscroll_changed:
                self._on_autoscroll_changed(False)


# ─── Fenêtre du prompteur ─────────────────────────────────────────────────────

class PrompterWindow(QMainWindow):

    ZOOM_STEP = 0.1
    ZOOM_MIN = 0.3
    ZOOM_MAX = 3.0

    def __init__(self, songs: list[Song], start_index: int = 0, on_navigate=None, on_scroll=None, on_display=None,
                 font_family: str = "'Courier New',Courier,monospace", scroll_speed: int = 3,
                 on_autoscroll=None, on_closed=None):
        super().__init__()
        self._on_closed = on_closed  # callable(window) — Échap, Cmd+W ou arrêt
        self.songs = songs
        self.current_index = start_index
        self._zoom = 1.0
        self._show_chords: bool | None = None
        self._on_navigate   = on_navigate
        self._on_scroll     = on_scroll
        self._on_display    = on_display
        self._on_autoscroll = on_autoscroll  # callable(active: bool)
        self._scroll_speed  = scroll_speed
        self._font_family   = font_family
        self._default_autoscroll_speed: int = 3  # remplacée par « Vitesse: » d'une chanson

        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(self._on_file_changed)
        self._reload_timer = QTimer()
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(150)
        self._reload_timer.timeout.connect(self._reload_current)

        self._resize_timer = QTimer()
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(250)
        self._resize_timer.timeout.connect(self._redisplay)


        self.setWindowTitle("PromptingLive")
        self.setStyleSheet("background-color: black;")

        root = QWidget()
        root.setStyleSheet("background-color: black;")
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(50, 30, 50, 20)
        layout.setSpacing(6)

        # En-tête : horloge + titre + compteur
        settings_r = _settings()
        self._clock_enabled: bool = bool(settings_r.value("clock_enabled", False, type=bool))
        self._clock_size: int = _setting_int(settings_r, "clock_size", 20, 8, 120)

        header = QHBoxLayout()
        header.setSpacing(16)

        self.title_label = QLabel()
        # Texte brut : un titre de chanson ne doit jamais être interprété comme du HTML Qt.
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        self.title_label.setStyleSheet(
            "color: #8a8a8a; font-size: 16px; font-weight: bold; letter-spacing: 1px;"
        )
        header.addWidget(self.title_label, 1)

        self.auto_label = QLabel("▶▶ AUTO")
        self.auto_label.setStyleSheet("color: #34d399; font-size: 13px; font-weight: bold;")
        self.auto_label.setVisible(False)
        header.addWidget(self.auto_label)

        self.counter_label = QLabel()
        self.counter_label.setStyleSheet("color: #6e6e6e; font-size: 14px;")
        header.addWidget(self.counter_label)

        self.clock_label = QLabel()
        self._apply_clock_style()
        self.clock_label.setVisible(self._clock_enabled)
        header.addWidget(self.clock_label)
        layout.addLayout(header)

        self._clock_timer = QTimer()
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_clock)
        if self._clock_enabled:
            self._tick_clock()
            self._clock_timer.start()

        # Séparateur
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #262626;")
        layout.addWidget(sep)

        # Zone de texte principale
        self.view = PrompterView(
            on_prev=self.prev_song,
            on_next=self.next_song,
            on_scroll=self._emit_scroll,
            on_autoscroll_changed=self._on_autoscroll_state,
        )
        self.view._scroll_px = _SPEED_PX.get(scroll_speed, 160)
        layout.addWidget(self.view, 1)

        # Pied de page
        hint = QLabel(_t("prompter_hint"))
        hint.setStyleSheet("color: #4a4a4a; font-size: 11px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        # Raccourcis clavier
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self.close)
        QShortcut(QKeySequence("Ctrl+="),  self, self._zoom_in)
        QShortcut(QKeySequence("Ctrl+-"),  self, self._zoom_out)
        QShortcut(QKeySequence("A"),       self, self._toggle_chords)
        QShortcut(QKeySequence("S"),       self, self._toggle_auto_scroll)

        self._display(self.current_index)

    # ── Horloge ───────────────────────────────────────────────────────────────

    def _apply_clock_style(self):
        font = QFont("Courier New")
        font.setPixelSize(self._clock_size)
        font.setBold(True)
        w = QFontMetrics(font).horizontalAdvance("00:00:00") + 16
        self.clock_label.setStyleSheet(
            f"color: #ffff00; font-size: {self._clock_size}px;"
            f" font-family: 'Courier New',monospace; font-weight: bold;"
        )
        self.clock_label.setFixedWidth(w)

    def _tick_clock(self):
        from datetime import datetime
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))

    def set_clock_enabled(self, enabled: bool):
        self._clock_enabled = enabled
        self.clock_label.setVisible(enabled)
        if enabled:
            self._tick_clock()
            self._clock_timer.start()
        else:
            self._clock_timer.stop()

    def set_clock_size(self, size: int):
        self._clock_size = size
        self._apply_clock_style()

    # ── Navigation ────────────────────────────────────────────────────────────

    def next_song(self):
        if self.current_index < len(self.songs) - 1:
            self._navigate(self.current_index + 1)

    def prev_song(self):
        if self.current_index > 0:
            self._navigate(self.current_index - 1)

    def _navigate(self, index: int):
        """Change de chanson et notifie les autres fenêtres."""
        if self._on_navigate:
            self._on_navigate(index)  # le contrôleur synchro toutes les fenêtres
        else:
            self.go_to(index)

    def _emit_scroll(self, pos: int):
        if self._on_scroll:
            self._on_scroll(self, pos)

    def set_scroll_pos(self, pos: int):
        self.view._emit_enabled = False
        self.view.verticalScrollBar().setValue(pos)
        self.view._emit_enabled = True

    def go_to(self, index: int):
        """Positionne cette fenêtre sur la chanson index sans notifier les autres."""
        if 0 <= index < len(self.songs):
            self.current_index = index
            self._display(index)

    # ── Cycle de vie ──────────────────────────────────────────────────────────

    def closeEvent(self, event):
        self.view.stop_auto_scroll()
        self._clock_timer.stop()
        self._reload_timer.stop()
        self._resize_timer.stop()
        for p in self._watcher.files():
            self._watcher.removePath(p)
        super().closeEvent(event)
        if self._on_closed:
            callback, self._on_closed = self._on_closed, None
            callback(self)

    # ── Zoom ──────────────────────────────────────────────────────────────────

    def _zoom_in(self):
        self._zoom = min(self.ZOOM_MAX, round(self._zoom + self.ZOOM_STEP, 2))
        self._display(self.current_index)

    def _zoom_out(self):
        self._zoom = max(self.ZOOM_MIN, round(self._zoom - self.ZOOM_STEP, 2))
        self._display(self.current_index)

    def _toggle_chords(self):
        if not 0 <= self.current_index < len(self.songs):
            return
        song = self.songs[self.current_index]
        current = song.show_chords if self._show_chords is None else self._show_chords
        self._show_chords = not current
        self._display(self.current_index)

    # ── Auto-scroll ───────────────────────────────────────────────────────────

    def _toggle_auto_scroll(self):
        self.view.toggle_auto_scroll()

    def _on_autoscroll_state(self, active: bool):
        self.auto_label.setVisible(active)
        if self._on_autoscroll:
            self._on_autoscroll(active)

    def set_auto_scroll_active(self, active: bool):
        self.view.set_auto_scroll_active(active)

    def set_auto_scroll_speed(self, speed: int):
        self._default_autoscroll_speed = speed
        song = self.songs[self.current_index] if 0 <= self.current_index < len(self.songs) else None
        self.view.set_auto_scroll_speed(song.speed if song and song.speed is not None else speed)

    # ── Affichage ─────────────────────────────────────────────────────────────

    def _watch(self, path: str):
        """Surveille le fichier courant (gère le cas éditeur qui recrée le fichier)."""
        for p in self._watcher.files():
            self._watcher.removePath(p)
        if path and _os.path.exists(path):
            self._watcher.addPath(path)

    def _on_file_changed(self, path: str):
        # Certains éditeurs (VSCode…) sauvegardent en recréant le fichier :
        # on remet la surveillance après un court délai
        QTimer.singleShot(200, lambda: self._watcher.addPath(path))
        self._reload_timer.start()

    def _reload_current(self):
        from parsers import parse_prompt
        if not 0 <= self.current_index < len(self.songs):
            return
        song = self.songs[self.current_index]
        try:
            self.songs[self.current_index] = parse_prompt(song.file_path)
        except Exception as e:
            # Fichier en cours d'écriture ou invalide : on garde l'affichage actuel.
            print(f"[PromptingLive] Rechargement impossible : {e}", file=sys.stderr)
            return
        pos = self.view.verticalScrollBar().value()
        self._display(self.current_index)
        self.set_scroll_pos(pos)

    def _chars_per_line(self, song: Song) -> int:
        font_name = self._font_family.split(",")[0].strip("' ")
        px = max(8, int(song.font_lyrics * self._zoom))
        font = QFont(font_name)
        font.setPixelSize(px)
        char_w = QFontMetrics(font).horizontalAdvance('M')
        if char_w <= 0:
            return 0
        vp_w = self.view.viewport().width()
        return max(0, vp_w // char_w)

    def _redisplay(self):
        pos = self.view.verticalScrollBar().value()
        self._display(self.current_index)
        self.view.verticalScrollBar().setValue(pos)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_timer.start()

    def _display(self, index: int):
        if not self.songs or index >= len(self.songs):
            return
        song = self.songs[index]
        self._watch(song.file_path)
        self.title_label.setText(song.title.upper())
        self.counter_label.setText(f"{index + 1} / {len(self.songs)}")
        show_chords = song.show_chords if self._show_chords is None else self._show_chords
        cpl = self._chars_per_line(song)
        html = render_html(song, zoom=self._zoom, show_chords=show_chords,
                           font_family=self._font_family, chars_per_line=cpl)
        self.view.setHtml(html)
        self.view.set_auto_scroll_speed(
            song.speed if song.speed is not None else self._default_autoscroll_speed
        )
        self.view.stop_auto_scroll()
        self.view.verticalScrollBar().setValue(0)
        if self._on_display:
            self._on_display(html)


# ─── Flash d'identification d'écran ──────────────────────────────────────────

class ScreenFlash(QMainWindow):
    """Overlay plein écran affiché 2 secondes pour identifier un écran."""

    def __init__(self, screen, label: str):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setStyleSheet("background-color: #000000;")

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl = QLabel(label)
        lbl.setStyleSheet("color: #ffffff; font-size: 96px; font-weight: bold;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)

        self.setGeometry(screen.geometry())
        self.showFullScreen()

        QTimer.singleShot(2000, self.close)


# ─── Fenêtre de contrôle ──────────────────────────────────────────────────────

class ControlWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.songs: list[Song] = []
        self._prompters: list[PrompterWindow] = []
        self._screen_btns: list[QPushButton] = []
        self._flashes: list = []
        self._editor: "EditorWindow | None" = None
        self._caffeinate = _prevent_sleep()

        self._web_scroll_timer = QTimer()
        self._web_scroll_timer.setInterval(16)   # 60 fps, répétitif
        self._web_scroll_source: "PrompterWindow | None" = None
        self._web_last_block = -1
        self._web_scroll_timer.timeout.connect(self._flush_web_scroll)

        settings = _settings()
        self._last_dir: str = str(settings.value("last_dir", "") or "")
        self._font_family: str = str(settings.value("font_family", _DEFAULT_FONT) or _DEFAULT_FONT)
        self._scroll_speed: int = _setting_int(settings, "scroll_speed", 3, 1, 10)
        self._clock_enabled: bool = bool(settings.value("clock_enabled", False, type=bool))
        self._clock_size: int = _setting_int(settings, "clock_size", 20, 8, 120)
        self._autoscroll_speed: int = 3

        global _LANG
        _LANG = "en" if settings.value("lang", "fr") == "en" else "fr"

        pedal_enabled = bool(settings.value("pedal_enabled", True, type=bool))
        pedal_speed   = _setting_int(settings, "pedal_speed", 3, 1, 10)

        self.setWindowTitle(_t("ctrl_title"))
        self.setMinimumSize(500, 600)
        self.setStyleSheet(theme.STYLESHEET)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # Titre + sélecteur de langue (toujours visibles)
        title_row = QHBoxLayout()
        self._lbl_title = QLabel(_t("app_title"))
        self._lbl_title.setProperty("role", "heading")
        title_row.addWidget(self._lbl_title, 1)
        self._lang_btn = QPushButton()
        self._lang_btn.setFixedWidth(64)
        self._lang_btn.clicked.connect(self._toggle_lang)
        self._update_lang_btn()
        title_row.addWidget(self._lang_btn)
        layout.addLayout(title_row)

        self._tab_widget = QTabWidget()
        self._tab_widget.setDocumentMode(True)
        layout.addWidget(self._tab_widget, 1)

        # ── Onglet Accueil ────────────────────────────────────────────────────
        tab_main = QWidget()
        lay_m = QVBoxLayout(tab_main)
        lay_m.setContentsMargins(4, 14, 4, 4)
        lay_m.setSpacing(10)

        # Chemin sur sa propre ligne : partagé avec les boutons, un chemin long
        # s'étalait sur 4 lignes et « Éditer les chansons » était tronqué à 500 px.
        self.dir_label = QLabel(self._last_dir or _t("no_dir"))
        self.dir_label.setProperty("role", "muted")
        self.dir_label.setTextFormat(Qt.TextFormat.PlainText)
        self.dir_label.setWordWrap(True)
        lay_m.addWidget(self.dir_label)

        dir_row = QHBoxLayout()
        self._btn_dir = QPushButton(_t("browse"))
        self._btn_dir.clicked.connect(self._choose_dir)
        dir_row.addWidget(self._btn_dir, 1)
        self._btn_reload = QPushButton(_t("reload"))
        self._btn_reload.clicked.connect(self._reload)
        dir_row.addWidget(self._btn_reload, 1)
        self._btn_edit = QPushButton(_t("edit_songs"))
        self._btn_edit.clicked.connect(self._open_editor)
        dir_row.addWidget(self._btn_edit, 1)
        lay_m.addLayout(dir_row)

        self._lbl_songs = QLabel(_t("songs_label"))
        self._lbl_songs.setProperty("role", "muted")
        lay_m.addWidget(self._lbl_songs)

        self.song_list = QListWidget()
        self.song_list.itemDoubleClicked.connect(self._double_click)
        lay_m.addWidget(self.song_list, 1)

        screen_header = QHBoxLayout()
        self._lbl_screens = QLabel(_t("screens_label"))
        self._lbl_screens.setProperty("role", "section")
        screen_header.addWidget(self._lbl_screens)
        screen_header.addStretch()
        self._btn_refresh = QPushButton("↺")
        self._btn_refresh.setFixedWidth(36)
        self._btn_refresh.setToolTip(_t("refresh_tip"))
        self._btn_refresh.clicked.connect(self._build_screen_buttons)
        screen_header.addWidget(self._btn_refresh)
        lay_m.addLayout(screen_header)

        self.screens_row = QHBoxLayout()
        self.screens_row.setSpacing(8)
        lay_m.addLayout(self.screens_row)

        self._lbl_web = QLabel(_t("web_label"))
        self._lbl_web.setProperty("role", "section")
        lay_m.addWidget(self._lbl_web)
        web_row = QHBoxLayout()
        self._url_label = QLabel(_t("web_starting"))
        self._url_label.setProperty("role", "url")
        self._url_label.setTextFormat(Qt.TextFormat.PlainText)
        self._url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._url_label.setCursor(Qt.CursorShape.IBeamCursor)
        web_row.addWidget(self._url_label, 1)
        self._btn_copy = QPushButton(_t("copy"))
        self._btn_copy.setEnabled(False)
        self._btn_copy.clicked.connect(self._copy_url)
        web_row.addWidget(self._btn_copy)
        lay_m.addLayout(web_row)
        self._lbl_web_hint = QLabel(_t("web_hint"))
        self._lbl_web_hint.setProperty("role", "muted")
        lay_m.addWidget(self._lbl_web_hint)

        self.btn_launch = QPushButton(_t("launch"))
        self.btn_launch.setProperty("variant", "primary")
        self.btn_launch.setEnabled(False)
        self.btn_launch.setMinimumHeight(46)
        self.btn_launch.clicked.connect(lambda: self._launch(0))

        self.btn_stop = QPushButton(_t("stop"))
        self.btn_stop.setProperty("variant", "danger")
        self.btn_stop.setEnabled(False)
        self.btn_stop.setMinimumHeight(46)
        self.btn_stop.clicked.connect(self._stop)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addWidget(self.btn_launch, 2)
        btn_row.addWidget(self.btn_stop, 1)
        lay_m.addSpacing(4)
        lay_m.addLayout(btn_row)

        self._tab_widget.addTab(tab_main, _t("tab_main"))
        self._build_screen_buttons()

        # ── Onglet Paramètres ─────────────────────────────────────────────────
        tab_params = QWidget()
        lay_p = QVBoxLayout(tab_params)
        lay_p.setContentsMargins(4, 14, 4, 4)
        lay_p.setSpacing(12)

        def slider_row(label: QLabel, value: int, on_change) -> "tuple":
            row = QHBoxLayout()
            row.setSpacing(10)
            label.setMinimumWidth(110)
            row.addWidget(label)
            slow = QLabel(_t("slow")); slow.setProperty("role", "muted")
            fast = QLabel(_t("fast")); fast.setProperty("role", "muted")
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(1, 10)
            slider.setPageStep(1)
            slider.setValue(value)
            slider.valueChanged.connect(on_change)
            row.addWidget(slow)
            row.addWidget(slider, 1)
            row.addWidget(fast)
            lay_p.addLayout(row)
            return slider, slow, fast

        self._lbl_sec_display = QLabel(_t("settings_display"))
        self._lbl_sec_display.setProperty("role", "section")
        lay_p.addWidget(self._lbl_sec_display)

        font_row = QHBoxLayout()
        font_row.setSpacing(10)
        self._lbl_font = QLabel(_t("font_label"))
        self._lbl_font.setMinimumWidth(110)
        font_row.addWidget(self._lbl_font)
        self._font_combo = QComboBox()
        for name in ["Courier New", "Menlo", "Monaco", "Andale Mono", "PT Mono"]:
            self._font_combo.addItem(name)
        idx = self._font_combo.findText(self._font_family)
        if idx >= 0:
            self._font_combo.setCurrentIndex(idx)
        self._font_combo.currentTextChanged.connect(self._on_font_changed)
        font_row.addWidget(self._font_combo, 1)
        lay_p.addLayout(font_row)

        self._lbl_scroll = QLabel(_t("scroll_label"))
        self._speed_slider, self._lbl_slow, self._lbl_fast = slider_row(
            self._lbl_scroll, self._scroll_speed, self._on_speed_changed)

        self._autoscroll_cb = QCheckBox(_t("autoscroll"))
        self._autoscroll_cb.toggled.connect(self._on_autoscroll_toggled)
        self._as_speed_slider, self._lbl_as_slow, self._lbl_as_fast = slider_row(
            self._autoscroll_cb, self._autoscroll_speed, self._on_autoscroll_speed_changed)

        self._lbl_sec_pedal = QLabel(_t("settings_pedal"))
        self._lbl_sec_pedal.setProperty("role", "section")
        lay_p.addSpacing(6)
        lay_p.addWidget(self._lbl_sec_pedal)

        self._pedal_cb = QCheckBox(_t("pedal"))
        self._pedal_cb.setChecked(pedal_enabled)
        self._pedal_cb.toggled.connect(self._on_pedal_toggled)
        self._pedal_speed_slider, self._lbl_pedal_slow, self._lbl_pedal_fast = slider_row(
            self._pedal_cb, pedal_speed, self._on_pedal_speed_changed)

        self._pedal_hint_label = QLabel(_t("pedal_hint"))
        self._pedal_hint_label.setProperty("role", "muted")
        lay_p.addWidget(self._pedal_hint_label)

        self._pedal_debug_label = QLabel(_t("key_received") + "—")
        self._pedal_debug_label.setStyleSheet("font-size: 12px; color: #fbbf24;")
        lay_p.addWidget(self._pedal_debug_label)

        self._lbl_sec_clock = QLabel(_t("settings_clock"))
        self._lbl_sec_clock.setProperty("role", "section")
        lay_p.addSpacing(6)
        lay_p.addWidget(self._lbl_sec_clock)

        clock_row = QHBoxLayout()
        clock_row.setSpacing(10)
        self._clock_cb = QCheckBox(_t("clock"))
        self._clock_cb.setMinimumWidth(110)
        self._clock_cb.setChecked(self._clock_enabled)
        self._clock_cb.toggled.connect(self._on_clock_toggled)
        clock_row.addWidget(self._clock_cb)
        self._lbl_clock_size = QLabel(_t("size_label"))
        clock_row.addWidget(self._lbl_clock_size)
        self._clock_spin = QSpinBox()
        self._clock_spin.setRange(8, 120)
        self._clock_spin.setValue(self._clock_size)
        self._clock_spin.setSuffix(" px")
        self._clock_spin.setFixedWidth(90)
        self._clock_spin.valueChanged.connect(self._on_clock_size)
        clock_row.addWidget(self._clock_spin)
        clock_row.addStretch()
        lay_p.addLayout(clock_row)

        lay_p.addStretch()
        self._tab_widget.addTab(tab_params, _t("tab_params"))

        # ── Infrastructure ────────────────────────────────────────────────────
        self._pedal_filter = _PedalFilter(lambda: self._prompters)
        self._pedal_filter.enabled    = pedal_enabled
        self._pedal_filter._scroll_px = _SPEED_PX.get(pedal_speed, 160)
        self._pedal_filter.debug_cb   = self._on_pedal_debug
        QApplication.instance().installEventFilter(self._pedal_filter)

        self._web_server = PromptWebServer()
        self._web_url = ""
        try:
            url = self._web_server.start()
            mdns = self._web_server.mdns_url()
            self._web_url = mdns or url
            self._url_label.setText(f"{mdns}\n{url}" if mdns else url)
            self._btn_copy.setEnabled(True)
        except OSError as e:
            self._url_label.setText(_t("port_error") + (e.strerror or str(e)))

        self._cmd_timer = QTimer()
        self._cmd_timer.setInterval(80)
        self._cmd_timer.timeout.connect(self._process_web_commands)
        self._cmd_timer.start()

        QApplication.instance().screenAdded.connect(lambda _: self._build_screen_buttons())
        QApplication.instance().screenRemoved.connect(lambda _: self._build_screen_buttons())

        QTimer.singleShot(0, self._ask_directory)

    # ── Langue ────────────────────────────────────────────────────────────────

    def _toggle_lang(self):
        global _LANG
        _LANG = "en" if _LANG == "fr" else "fr"
        _settings().setValue("lang", _LANG)
        self._retranslate_ui()
        self._build_screen_buttons()

    def _update_lang_btn(self):
        self._lang_btn.setText("EN" if _LANG == "fr" else "FR")
        self._lang_btn.setToolTip("Switch to English" if _LANG == "fr" else "Passer en français")

    def _retranslate_ui(self):
        self.setWindowTitle(_t("ctrl_title"))
        self._lbl_title.setText(_t("app_title"))
        if not self._last_dir:
            self.dir_label.setText(_t("no_dir"))
        for widget, key in [
            (self._btn_dir, "browse"), (self._btn_reload, "reload"), (self._btn_edit, "edit_songs"),
            (self._lbl_songs, "songs_label"), (self._lbl_font, "font_label"),
            (self._lbl_scroll, "scroll_label"), (self._lbl_screens, "screens_label"),
            (self._lbl_web, "web_label"), (self._lbl_web_hint, "web_hint"), (self._btn_copy, "copy"),
            (self.btn_launch, "launch"), (self.btn_stop, "stop"),
            (self._pedal_cb, "pedal"), (self._pedal_hint_label, "pedal_hint"),
            (self._clock_cb, "clock"), (self._lbl_clock_size, "size_label"),
            (self._autoscroll_cb, "autoscroll"),
            (self._lbl_sec_display, "settings_display"), (self._lbl_sec_pedal, "settings_pedal"),
            (self._lbl_sec_clock, "settings_clock"),
            (self._lbl_slow, "slow"), (self._lbl_fast, "fast"),
            (self._lbl_as_slow, "slow"), (self._lbl_as_fast, "fast"),
            (self._lbl_pedal_slow, "slow"), (self._lbl_pedal_fast, "fast"),
        ]:
            widget.setText(_t(key))
        self._btn_refresh.setToolTip(_t("refresh_tip"))
        self._pedal_debug_label.setText(_t("key_received") + "—")
        self._tab_widget.setTabText(0, _t("tab_main"))
        self._tab_widget.setTabText(1, _t("tab_params"))
        self._update_lang_btn()

    # ── Adresse iPad ──────────────────────────────────────────────────────────

    def _copy_url(self):
        if not self._web_url:
            return
        QApplication.clipboard().setText(self._web_url)
        self._btn_copy.setText(_t("copied"))
        QTimer.singleShot(1500, lambda: self._btn_copy.setText(_t("copy")))

    # ── Pédale ────────────────────────────────────────────────────────────────

    def _on_pedal_toggled(self, checked: bool):
        self._pedal_filter.enabled = checked
        _settings().setValue("pedal_enabled", checked)

    def _on_pedal_speed_changed(self, value: int):
        self._pedal_filter._scroll_px = _SPEED_PX.get(value, 160)
        _settings().setValue("pedal_speed", value)

    def _on_pedal_debug(self, key_name: str):
        down = key_name in {QKeySequence(k).toString() for k in _PEDAL_DOWN_KEYS}
        up   = key_name in {QKeySequence(k).toString() for k in _PEDAL_UP_KEYS}
        tag  = _t("pedal_down_tag") if down else (_t("pedal_up_tag") if up else "")
        self._pedal_debug_label.setText(_t("key_received") + f"{key_name}{tag}")

    # ── Horloge ───────────────────────────────────────────────────────────────

    def _on_clock_toggled(self, enabled: bool):
        self._clock_enabled = enabled
        _settings().setValue("clock_enabled", enabled)
        for p in self._prompters:
            p.set_clock_enabled(enabled)

    def _on_clock_size(self, size: int):
        self._clock_size = size
        _settings().setValue("clock_size", size)
        for p in self._prompters:
            p.set_clock_size(size)

    # ── Auto-scroll ───────────────────────────────────────────────────────────

    def _on_autoscroll_toggled(self, checked: bool):
        # Case cochée = mode « défilement auto » : la pédale démarre / met en
        # pause le défilement au lieu de faire défiler par pas.
        # Seul le premier prompteur défile ; les autres le suivent via _on_scroll.
        self._pedal_filter.autoscroll_mode = checked
        if not checked and self._prompters:
            self._prompters[0].view.stop_auto_scroll()   # → _on_autoscroll_state
        self._web_server.push_autoscroll(checked and any(p.view._auto_active for p in self._prompters))

    def _on_autoscroll_speed_changed(self, value: int):
        self._autoscroll_speed = value
        for p in self._prompters:
            p.set_auto_scroll_speed(value)

    def _on_autoscroll_state(self, active: bool):
        """Callback quand le prompteur change l'état auto-scroll (touche S, fin de page)."""
        self._autoscroll_cb.blockSignals(True)
        self._autoscroll_cb.setChecked(active)
        self._autoscroll_cb.blockSignals(False)
        self._web_server.push_autoscroll(active)

    # ── Commandes iPad ────────────────────────────────────────────────────────

    def _process_web_commands(self):
        # Les commandes sont validées par le serveur ; on reste défensif car une
        # exception ici, appelée par un QTimer, toucherait le prompteur en direct.
        for cmd in self._web_server.poll_commands():
            try:
                self._run_web_command(cmd)
            except Exception:
                traceback.print_exc()

    def _run_web_command(self, cmd: dict):
        if not self._prompters:
            return
        p = self._prompters[0]
        c = cmd.get("cmd")
        if c == "next":
            if p.current_index < len(self.songs) - 1:
                self._on_navigate(p.current_index + 1)
        elif c == "prev":
            if p.current_index > 0:
                self._on_navigate(p.current_index - 1)
        elif c == "goto":
            if 0 <= cmd["index"] < len(self.songs) and cmd["index"] != p.current_index:
                self._on_navigate(cmd["index"])
        elif c == "scroll":
            px = _SPEED_PX.get(self._scroll_speed, 160)
            p.view._smooth_scroll(px if cmd.get("d") == "down" else -px)
        elif c == "scroll_block":
            p.view.scroll_to_block(cmd["index"])
        elif c == "autoscroll":
            p.view.toggle_auto_scroll()   # notifie via _on_autoscroll_state

    # ── Police et vitesse ─────────────────────────────────────────────────────

    def _on_speed_changed(self, value: int):
        self._scroll_speed = value
        _settings().setValue("scroll_speed", value)
        for p in self._prompters:
            p.view._scroll_px = _SPEED_PX.get(value, 160)

    def _on_font_changed(self, name: str):
        self._font_family = name
        _settings().setValue("font_family", name)
        for p in self._prompters:
            p._font_family = self._css_font()
            p._redisplay()

    def _css_font(self) -> str:
        return f"'{self._font_family}','Courier New',Courier,monospace"

    # ── Gestion des écrans ────────────────────────────────────────────────────

    def _build_screen_buttons(self):
        """Reconstruit les boutons d'écrans selon les écrans détectés."""
        while self.screens_row.count():
            w = self.screens_row.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._screen_btns.clear()

        screens = QApplication.screens()
        primary = QApplication.primaryScreen()

        for i, screen in enumerate(screens):
            geo = screen.geometry()
            is_primary = screen == primary
            label = f"{'★ ' if is_primary else ''}{_t('screen_n').format(i + 1)}\n{geo.width()} × {geo.height()}"
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(len(screens) == 1 or not is_primary)
            btn.setMinimumHeight(52)
            # Clic droit → flash d'identification sur cet écran
            flash_label = _t("screen_n").format(i + 1)
            btn.setToolTip(_t("screen_tip"))
            btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda _, s=screen, fl=flash_label: self._flash_screen(s, fl)
            )
            self.screens_row.addWidget(btn)
            self._screen_btns.append(btn)

    def _flash_screen(self, screen, label: str):
        # Garder une référence : sans elle, Python détruit la fenêtre aussitôt créée.
        flash = ScreenFlash(screen, label)
        self._flashes.append(flash)
        flash.destroyed.connect(lambda *_: self._flashes.remove(flash) if flash in self._flashes else None)

    def _selected_screens(self) -> list:
        screens = QApplication.screens()
        return [s for s, btn in zip(screens, self._screen_btns) if btn.isChecked()]

    # ── Répertoire ────────────────────────────────────────────────────────────

    def _ask_directory(self):
        d = QFileDialog.getExistingDirectory(
            self, _t("choose_dir"), self._last_dir,
            QFileDialog.Option.DontUseNativeDialog,
        )
        if d:
            self._set_dir(d)
        elif self._last_dir:
            self._reload()

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(
            self, _t("choose_dir"), self._last_dir,
            QFileDialog.Option.DontUseNativeDialog,
        )
        if d:
            self._set_dir(d)

    def _set_dir(self, d: str):
        self._last_dir = d
        self.dir_label.setText(d)
        _settings().setValue("last_dir", d)
        self._reload()
        if self._editor and self._editor.isVisible():
            self._editor.set_directory(d)

    def _open_editor(self):
        if self._editor is None or not self._editor.isVisible():
            self._editor = EditorWindow(
                directory=self._last_dir,
                on_save=self._reload,
                font_family=self._font_family,
            )
            self._editor.show()
        else:
            self._editor.raise_()
            self._editor.activateWindow()

    def _reload(self):
        if not self._last_dir:
            return
        self.song_list.clear()
        try:
            self.songs = load_songs(self._last_dir)
        except Exception as e:
            self.song_list.addItem(_t("error") + str(e))
            self.btn_launch.setEnabled(False)
            return

        for i, song in enumerate(self.songs):
            self.song_list.addItem(f"{i + 1:02d}   {song.title}")

        titles = [s.title for s in self.songs]
        self._web_server.set_titles(titles)

        if not self._prompters:
            self.btn_launch.setEnabled(bool(self.songs))
            if self.songs:
                self.song_list.setCurrentRow(0)
            self._web_server.push_setlist(titles)
            return

        # Prompteur en cours (ex. sauvegarde depuis l'éditeur pendant le concert) :
        # on reste sur la même chanson au lieu de revenir à la première.
        if not self.songs:
            self._stop()
            return
        index = min(self._prompters[0].current_index, len(self.songs) - 1)
        for p in self._prompters:
            p.songs = self.songs
        self._on_navigate(index)

    # ── Synchronisation navigation + scroll ──────────────────────────────────

    def _on_navigate(self, index: int):
        self._web_last_block = -1
        for p in self._prompters:
            p.go_to(index)
        self.song_list.setCurrentRow(index)
        self._web_server.push_navigate(index)

    def _flush_web_scroll(self):
        source = self._web_scroll_source
        self._web_scroll_source = None
        if source is None or source.isHidden():
            self._web_scroll_timer.stop()   # plus de défilement actif
            return
        block = source.view.cursorForPosition(QPoint(0, 1)).block().blockNumber()
        if block != self._web_last_block:   # rien à envoyer si le bloc du haut n'a pas changé
            self._web_last_block = block
            self._web_server.push_scroll_line(block)

    def _on_scroll(self, source: PrompterWindow, pos: int):
        for p in self._prompters:
            if p is not source:
                p.set_scroll_pos(pos)
        self._web_scroll_source = source
        if not self._web_scroll_timer.isActive():
            self._web_scroll_timer.start()

    # ── Lancement ─────────────────────────────────────────────────────────────

    def _double_click(self, item):
        self._launch(self.song_list.row(item))

    def _push_song(self, html: str):
        self._web_last_block = -1
        self._web_server.push_song(html)

    def _launch(self, start_index: int = 0):
        if not self.songs:
            return
        selected = self._selected_screens()
        if not selected:
            return

        self._close_prompters()

        for i, scr in enumerate(selected):
            p = PrompterWindow(self.songs, start_index,
                               on_navigate=self._on_navigate,
                               on_scroll=self._on_scroll,
                               on_display=self._push_song if i == 0 else None,
                               font_family=self._css_font(),
                               scroll_speed=self._scroll_speed,
                               on_autoscroll=self._on_autoscroll_state if i == 0 else None,
                               on_closed=self._on_prompter_closed)
            p.set_auto_scroll_speed(self._autoscroll_speed)
            p.set_clock_enabled(self._clock_enabled)
            p.set_clock_size(self._clock_size)
            p.setGeometry(scr.geometry())
            p.showFullScreen()
            self._prompters.append(p)

        self.song_list.setCurrentRow(start_index)
        self._web_server.push_navigate(start_index)
        self.btn_launch.setEnabled(False)
        self.btn_stop.setEnabled(True)

    def _close_prompters(self):
        prompters, self._prompters = self._prompters, []
        for p in prompters:
            p.close()

    def _on_prompter_closed(self, window: PrompterWindow):
        """Une fenêtre prompteur fermée seule (Échap) : si c'était la dernière, on arrête proprement."""
        if window in self._prompters:
            self._prompters.remove(window)
            if not self._prompters:
                self._stop()

    def _stop(self):
        self._close_prompters()
        self.btn_stop.setEnabled(False)
        self.btn_launch.setEnabled(bool(self.songs))
        self._web_server.push_setlist([s.title for s in self.songs])

    def closeEvent(self, event):
        self._close_prompters()
        self._cmd_timer.stop()
        self._web_scroll_timer.stop()
        self._web_server.stop()
        _allow_sleep(self._caffeinate)
        event.accept()


# ─── Point d'entrée ───────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PromptingLive")
    app.setOrganizationName("PromptingLive")
    _migrate_legacy_settings()
    _install_excepthook()

    _load_bundled_fonts()
    window = ControlWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
