"""Navigation shell. Only GameController communicates with a game backend."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import logging
from pathlib import Path
from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMainWindow, QMenuBar, QMessageBox, QStackedWidget, QVBoxLayout, QWidget, QPushButton
from .core.backend import GameBackend
from .core.game_controller import GameController
from .core.models import HintResult, PublicState, VerdictResult
from .core.settings_store import SettingsStore
from .core.strings import UI
from src.agent.gui_backend import AgentBackend
from .pages.about_page import AboutPage
from .pages.common import MenuPage
from .pages.game_page import GamePage
from .pages.how_to_play import HowToPlay
from .pages.main_menu import MainMenu
from .pages.puzzle_select import PuzzleSelect
from .pages.settings_page import SettingsPage, SettingsPanel
from .services.face_repository import FaceRepository
from .services.resources import resource_path
from .services.screenshots import save_screenshot
from .services.trace_export import export_trace
from .theme.theme import (
    CRT_TRANSITION_MS, DARK_THEME, LIGHT_THEME, NORMAL_MS, SPACING, THEME,
    Theme, motion_duration, set_active_theme, ui_font,
)
from .theme.stylesheet import build_palette, build_stylesheet
from .widgets.confirm_dialog import ConfirmDialog
from .widgets.result_dialog import ResultDialog
from .widgets.motion import CRTTransition, SurfaceFade
from .widgets.raised_dialog import RaisedDialog
from .widgets.raised_surface import RaisedButton, RaisedPanel

class RuntimePreferences:
    """Presentation overrides do not overwrite a user's persisted preferences."""
    def __init__(self, store: SettingsStore) -> None:
        self.store, self.presentation = store, False

    def get(self, key: str, default: object = None) -> object:
        if self.presentation and key == "font_scale":
            return "large"
        if self.presentation and key == "animation_ms":
            return min(1000, round(int(self.store.get(key, 250)) * 1.7))
        return self.store.get(key, default)

class MainWindow(QMainWindow):
    """Own all routes, modal surfaces, persistence and application-level actions."""
    def __init__(self, backend: GameBackend | None = None, settings: SettingsStore | None = None) -> None:
        super().__init__()
        self.settings = settings or SettingsStore(parent=self)
        UI.locale = self.settings.get("language")
        self.preferences = RuntimePreferences(self.settings)
        self.faces = FaceRepository(parent=self)
        self.controller = GameController(
            self.settings, backend if backend is not None else AgentBackend(), self
        )
        self.current_page = "home"
        self._back_pages: list[str] = []
        self.pause_open = self._pending_auto = self._closing = False
        self.result_dialog: ResultDialog | None = None
        self._error_dialog: QMessageBox | None = None
        self._shortcuts_dialog: QMessageBox | None = None
        self._settings_dialog: QDialog | None = None
        self._fade: SurfaceFade | None = None
        self._notice_key: tuple | None = None
        self._modal_dialogs: set[QDialog] = set()
        self._blocking_dialogs = 0
        self._pending_result: dict | None = None
        self._load_origin: tuple[str, bool, list[str]] | None = None
        self._banner_event: tuple[str, object] = ("ready", None)
        self._build_pages()
        self._build_menus()
        self._build_shortcuts()
        self._wire_actions()
        self._wire_controller()
        self._setup_window()
        self._busy_delay = QTimer(self)
        self._busy_delay.setSingleShot(True)
        self._busy_delay.setInterval(150)
        self._busy_delay.timeout.connect(self._show_busy)
        self.settings.changed.connect(self._apply_settings)
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda scheme: self._apply_settings("theme", "system"))
        self._apply_settings()
        self._sync_game_pause()
        self._sync_action_states()
        if backend is not None:
            QTimer.singleShot(0, self.controller.initialize)
        if self.settings.get("presentation_default", False):
            QTimer.singleShot(0, self.toggle_presentation)

    def _build_pages(self) -> None:
        self.stack = QStackedWidget()
        self.stack.setObjectName("central")
        self._crt_transition = CRTTransition(self.stack)
        self._crt_transition.completed.connect(self._start_pending_auto)
        self.home = MainMenu(self.faces, settings=self.preferences)
        self.select = PuzzleSelect(self.settings)
        self.game = GamePage(self.faces, self.preferences)
        self.howto = HowToPlay(settings=self.preferences)
        self.settings_page = SettingsPage(self.settings)
        self.about = AboutPage(settings=self.preferences)
        self.pages = {"home": self.home, "select": self.select, "game": self.game,
                      "howto": self.howto, "settings": self.settings_page, "about": self.about}
        for name, page in self.pages.items():
            page.setObjectName("homePage" if name == "home" else f"{name}Page")
            self.stack.addWidget(page)
        self.setCentralWidget(self.stack)

    def _setup_window(self) -> None:
        self.setWindowTitle(f"{UI.title} · {UI.course}")
        self.setWindowIcon(QIcon(str(resource_path("assets/icons/app.png"))))
        self.setMinimumSize(1000, 680)
        self.resize(1280, 800)
        geometry = self.settings.geometry()
        if not geometry.isEmpty():
            self.restoreGeometry(geometry)
        self.setAcceptDrops(True)
        self.statusBar().showMessage(UI.ready)
        self.statusBar().hide()
        qt = QApplication.instance()
        if qt is not None:
            qt.installEventFilter(self)

    def _action(self, menu, key: str, title: str, shortcut: str, callback) -> QAction:
        action = QAction(title, menu)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setStatusTip(title)
        action.triggered.connect(callback)
        menu.addAction(action)
        self.actions[key] = action
        return action

    def _build_menus(self) -> None:
        self.actions: dict[str, QAction] = {}
        file_menu = self.menuBar().addMenu(UI.file_menu)
        for key, title, keys, callback in (("open", UI.load_puzzle, "Ctrl+O", self.load_puzzle),
            ("screenshot", UI.screenshot, "Ctrl+Shift+S", self._screenshot),
            ("export", UI.export_trace, "", self._export),
            ("home", UI.main_menu, "", self._return_home), ("quit", UI.quit, "Ctrl+Q", self.close)):
            self._action(file_menu, key, title, keys, callback)
        game_menu = self.menuBar().addMenu(UI.game_menu)
        for key, title, keys, callback in (("restart", UI.restart, "Ctrl+R", self._restart),
            ("hint", UI.hint, "Ctrl+H", self._hint), ("auto", UI.auto_solve, "", self.controller.toggle_auto),
            ("step", UI.step, "", self.controller.manual_step), ("pause", UI.menu, "Ctrl+M", self._toggle_pause)):
            self._action(game_menu, key, title, keys, callback)
        view_menu = self.menuBar().addMenu(UI.view_menu)
        self._action(view_menu, "presentation", UI.presentation, "F11", self.toggle_presentation).setCheckable(True)
        self._font_menu(view_menu)
        self._appearance_menu(view_menu)
        self._action(view_menu, "faces", UI.reload_faces, "Ctrl+Shift+R", self.faces.reload)
        help_menu = self.menuBar().addMenu(UI.help_menu)
        self._action(help_menu, "howto", UI.how_to, "F1", lambda: self.show_page("howto"))
        self._action(help_menu, "shortcuts", UI.shortcuts, "", self._show_shortcuts)
        self._action(help_menu, "about", UI.about, "", lambda: self.show_page("about"))

    def _build_shortcuts(self) -> None:
        self._shortcuts = []
        for key, callback in (("Space", self._space), ("Esc", self._escape)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)
        self._shortcuts[0].setEnabled(False)

    def _appearance_menu(self, view_menu) -> None:
        menu = view_menu.addMenu(UI.appearance)
        group = QActionGroup(menu)
        group.setExclusive(True)
        self._theme_actions: dict[str, QAction] = {}
        for mode in ("system", "light", "dark"):
            action = QAction(getattr(UI, mode), menu)
            action.setCheckable(True)
            action.setChecked(str(self.settings.get("theme", "system")).lower() == mode)
            action.triggered.connect(lambda checked=False, m=mode: self.settings.set("theme", m))
            group.addAction(action)
            menu.addAction(action)
            self._theme_actions[mode] = action
        self._action(view_menu, "toggle_theme", UI.toggle_theme, "Ctrl+Shift+D", self.toggle_theme)

    def toggle_theme(self) -> None:
        target = "light" if THEME.current.is_dark else "dark"
        self.settings.set("theme", target)

    def _font_menu(self, view_menu) -> None:
        menu = view_menu.addMenu(UI.font_scale)
        group = QActionGroup(menu)
        group.setExclusive(True)
        self._font_actions: dict[str, QAction] = {}
        for value in ("small", "normal", "large"):
            action = QAction(getattr(UI, value), menu)
            action.setCheckable(True)
            action.setChecked(self.settings.get("font_scale") == value)
            action.triggered.connect(lambda checked=False, size=value: self.settings.set("font_scale", size))
            group.addAction(action)
            menu.addAction(action)
            self._font_actions[value] = action

    def _wire_actions(self) -> None:
        self.home.navigate.connect(self._home_action)
        self.select.start_requested.connect(self._start_new)
        self.select.load_requested.connect(self.load_puzzle)
        for page in (self.select, self.howto, self.settings_page, self.about):
            page.back_requested.connect(self._go_back)
        game = self.game
        game.verdict_requested.connect(self.controller.apply_verdict)
        game.popover_opened.connect(self._stop_auto_for_card)
        game.hint_requested.connect(self._hint)
        game.step_requested.connect(self.controller.manual_step)
        game.auto_requested.connect(self.controller.toggle_auto)
        game.restart_requested.connect(self._restart)
        game.load_requested.connect(self.load_puzzle)
        game.toolbar.theme_button.clicked.connect(self.toggle_theme)
        game.menu_requested.connect(self._toggle_pause)
        game.screenshot_requested.connect(self._screenshot)
        game.export_requested.connect(self._export)
        game.paused_overlay.action.connect(self._pause_action)
        game.paused_overlay.size_changed.connect(self._change_size)

    def _wire_controller(self) -> None:
        c = self.controller
        c.state_changed.connect(self._state_changed)
        c.verdict_finished.connect(self._verdict_finished)
        c.hint_received.connect(self._hint_received)
        c.clue_used.connect(self._clue_used)
        c.trace_line.connect(lambda line: self.game.trace.record(line))
        c.error_occurred.connect(self._show_error)
        c.busy_changed.connect(self._busy_changed)
        c.auto_changed.connect(self._auto_changed)
        c.stats.changed.connect(lambda stats: self.game.toolbar.update_stats(stats))
        c.terminal_reached.connect(self._terminal)
        c.session_started.connect(self._session_started)
        c.no_progress.connect(lambda: self._set_banner("no_progress"))
        self.faces.reloaded.connect(self._faces_reloaded)

    def _home_action(self, action: str) -> None:
        routes = {"play": "select", "continue": "game", "howto": "howto", "settings": "settings", "about": "about"}
        if action in routes:
            if action == "play":
                self._pending_auto = False
            self.show_page(routes[action])
        elif action == "watch":
            self._pending_auto = True
            self.show_page("select")
        elif action == "load":
            self.load_puzzle()
        elif action == "theme":
            self.toggle_theme()
        elif action == "quit":
            self.close()

    def show_page(self, name: str, *, starting_puzzle: bool = False, remember_back: bool = True) -> None:
        if name == "game" and self.controller.state is None and not self.controller.busy:
            return
        previous_page = self.current_page
        self.current_page = name
        if name != "select" and not starting_puzzle:
            self._pending_auto = False
        self._close_active_dialogs()
        self.game.close_popover()
        page_changed = name != previous_page
        previous = self.stack.currentWidget()
        snapshot = None
        duration = 0
        if page_changed:
            if remember_back:
                if name in ("home", "game"):
                    self._back_pages.clear()
                else:
                    self._back_pages.append(previous_page)
            self.game.board.cancel_animations()
            self._stop_fade()
            if (starting_puzzle and previous is self.select and name == "game"
                    and previous.isVisible() and not self.isMinimized()):
                duration = motion_duration(self.preferences, CRT_TRANSITION_MS)
                if duration:
                    snapshot = previous.grab()
        self._sync_game_pause()
        if name == "select":
            self.select.sync_settings()
        self.stack.setCurrentWidget(self.pages[name])
        if page_changed and isinstance(previous, MenuPage):
            previous.retro_overlay.reset()
        self.statusBar().setVisible(name != "home" and not self.preferences.presentation)
        if name == "settings":
            self.settings_page.panel.refresh_best()
        if snapshot is not None:
            self._crt_transition.start(snapshot, duration)
        elif page_changed:
            self._fade = SurfaceFade(self.pages[name], self.preferences, NORMAL_MS)
            self._fade.show(.7)
        if name == "game" and self.pause_open:
            self.game.show_pause()
        self._show_pending_result()

    def _go_back(self) -> None:
        target = self._back_pages.pop() if self._back_pages else "home"
        if target == "game" and self.controller.state is None and not self.controller.busy:
            target = "home"
        self.show_page(target, remember_back=False)

    def _stop_fade(self) -> None:
        self._crt_transition.finish()
        if self._fade is not None:
            self._fade.finish()
            self._fade.deleteLater()
            self._fade = None

    def resizeEvent(self, event) -> None:
        self._stop_fade()
        self._start_pending_auto()
        super().resizeEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "stack"):
            if self.isMinimized():
                self._stop_fade()
            page = self.stack.currentWidget()
            if isinstance(page, MenuPage):
                page.sync_retro()

    def hideEvent(self, event) -> None:
        self._stop_fade()
        super().hideEvent(event)

    @staticmethod
    def _seed_value(value: str) -> int:
        try:
            return int(value)
        except ValueError:
            return int.from_bytes(hashlib.sha256(value.encode("utf-8")).digest()[:8], "big")

    def _start_new(self, size: int, seed: str, difficulty: str) -> None:
        if self.controller.busy or not self._confirm_discard():
            return
        origin = (self.current_page, self.pause_open, list(self._back_pages))
        self.pause_open = False
        self.game.hide_pause()
        if self.controller.new_game(size, self._seed_value(seed), difficulty):
            self._load_origin = origin
            self.show_page("game", starting_puzzle=True)
        else:
            self.pause_open = origin[1]
            if self.current_page == "game" and self.pause_open:
                self.game.show_pause()

    def _start_pending_auto(self) -> None:
        if (self._pending_auto and self.current_page == "game"
                and not self.controller.busy and self.controller.state is not None
                and not self._crt_transition.isVisible()):
            self._pending_auto = False
            QTimer.singleShot(0, self.controller.toggle_auto)

    def _state_changed(self, state: PublicState) -> None:
        self.game.render_state(state)
        self.home.set_continue(state.terminal is None)
        self._sync_action_states()
        key = (state.puzzle_name, state.size)
        if self._notice_key != key:
            notice = UI.extra_size.format(size=state.size) if state.size not in (3, 4, 5) else UI.ready
            self.statusBar().showMessage(notice, 7000)
            self._notice_key = key
        self._start_pending_auto()

    def _set_banner(self, kind: str, payload: object = None) -> None:
        self._banner_event = (kind, payload)
        self._render_banner()

    def _render_banner(self) -> None:
        kind, payload = self._banner_event
        if kind == "verdict" and isinstance(payload, VerdictResult):
            self.game.banner.show_status(payload.outcome, UI.verdict_message(payload))
        elif kind == "hint" and isinstance(payload, HintResult):
            message = UI.hint_message(payload)
            clues = self.game.supporting_clues(tuple(payload.support))
            if len(clues) > 1:
                separator = " " if message.endswith((".", "!", "?")) else ". "
                message += separator + UI.combine_clues.format(owners=", ".join(clue.owner for clue in clues))
            self.game.banner.show_status("INFO", message)
        elif kind == "terminal" and isinstance(payload, str):
            self.game.banner.show_status(payload, UI.solved_message if payload == "SOLVED" else UI.inconsistent_message)
        elif kind == "no_progress":
            self.game.banner.show_status("INFO", UI.no_step)
        else:
            self.game.banner.show_status("INFO", UI.ready)

    def _session_started(self) -> None:
        self._load_origin = None
        self._pending_result = None
        self.game.trace.clear()
        self.game.clear_highlight()
        self._set_banner("ready")
        if self.controller.state is not None:
            self.game.board.render_board(self.controller.state, force=True)

    def _verdict_finished(self, result: VerdictResult) -> None:
        self._set_banner("verdict", result)
        if result.outcome != "ACCEPTED":
            self.game.board.shake_cell(result.coord)

    def _hint_received(self, hint: HintResult) -> None:
        support = tuple(hint.support) or ((hint.clue_id,) if hint.clue_id else ())
        self.game.show_hint_connector(support, hint.coord)
        self._set_banner("hint", hint)

    def _clue_used(self, clue_ids: tuple[str, ...], coord: str) -> None:
        self.game.select_support(clue_ids, coord)

    def _hint(self) -> None:
        if self.pause_open:
            self._resume()
        self.controller.hint()

    def _stop_auto_for_card(self) -> None:
        if self.controller.auto_timer.isActive():
            self.controller.stop_auto()

    def _restart(self) -> None:
        if self.controller.state is None or self.controller.busy or not self._confirm_discard():
            return
        self._resume()
        self.game.board.cancel_animations()
        self.controller.restart()
        self.show_page("game")

    def _toggle_pause(self) -> None:
        if self.current_page != "game" or self.controller.state is None:
            return
        if self.pause_open:
            self._resume()
        else:
            self.pause_open = True
            self._sync_game_pause()
            self.game.show_pause()

    def _resume(self) -> None:
        self.pause_open = False
        self.game.hide_pause()
        self._sync_game_pause()

    def _pause_action(self, action: str) -> None:
        callbacks = {"resume": self._resume, "restart": self._restart, "hint": self._hint,
            "new": lambda: self.show_page("select"), "settings": self._pause_settings,
            "howto": lambda: self.show_page("howto"), "screenshot": self._screenshot,
            "export": self._export, "home": self._return_home, "quit": self.close}
        callbacks[action]()

    def _change_size(self, size: int) -> None:
        self._start_new(size, str(self.settings.get("seed", "42")), str(self.settings.get("default_difficulty", "easy")))

    def _space(self) -> None:
        focused = QApplication.focusWidget()
        if isinstance(focused, QPushButton):
            focused.click()
            return
        if self.current_page != "game" or self.game.is_popover_open or self.pause_open:
            return
        if self.controller.auto_timer.isActive():
            self.controller.stop_auto()
            return
        focused = QApplication.focusWidget()
        card = next((c for c in self.game.board.cards.values() if c is focused), None)
        if card is not None:
            if card.cell.status != "hidden" or self.controller.state is None or self.controller.state.terminal is None:
                self.game.show_popover(card.cell.coord)
        else:
            self.controller.manual_step()

    def _escape(self) -> None:
        if self.game.close_popover():
            return
        if self.current_page != "game":
            self._go_back()
        elif self.pause_open:
            self._resume()
        elif self.game.board.has_highlight:
            self.game.clear_highlight()
        else:
            self._toggle_pause()

    def _terminal(self, outcome: str) -> None:
        if outcome == "SOLVED":
            self.game.clear_highlight()
        self._set_banner("terminal", outcome)
        self.game.trace.record(f"{outcome} | {self.game.banner.message_label.text()}")
        if outcome != "SOLVED":
            return
        state = self.controller.state
        if state is None:
            return
        stats = self.controller.stats.snapshot()
        self.settings.record_best(state.size, float(stats["elapsed"]))
        stats.update(size=state.size, best_time=f"{self.settings.best_time(state.size):.1f}s")
        self._pending_result = stats
        self._show_pending_result()

    def _show_pending_result(self) -> None:
        if (self._pending_result is None or self._closing or self.current_page != "game"
                or self.controller.busy or self._modal_dialogs or self._blocking_dialogs):
            return
        stats, self._pending_result = self._pending_result, None
        self.result_dialog = ResultDialog(stats, self, settings=self.preferences)
        self.result_dialog.action.connect(self._result_action)
        self._open_modal(self.result_dialog)

    def _result_action(self, action: str) -> None:
        if action == "export":
            self._export()
            return
        if action == "again":
            self._restart()
        elif action == "new":
            self.show_page("select")
        elif action == "home":
            self.show_page("home")

    def load_puzzle(self, path: str | Path | None = None) -> None:
        if self.controller.busy:
            return
        if not path:
            with self._pause_for_dialog():
                puzzles = Path(__file__).resolve().parents[2] / "data" / "puzzles"
                directory = puzzles if puzzles.is_dir() else Path.cwd()
                path, _ = QFileDialog.getOpenFileName(
                    self, UI.load_puzzle, str(directory), UI.puzzle_filter
                )
        if not path or not self._confirm_discard():
            return
        origin = (self.current_page, self.pause_open, list(self._back_pages))
        self.pause_open = False
        self.game.hide_pause()
        self.game.board.cancel_animations()
        if self.controller.load(path):
            self._load_origin = origin
            self.show_page("game", starting_puzzle=True)
        else:
            self.pause_open = origin[1]
            if self.current_page == "game" and self.pause_open:
                self.game.show_pause()

    def save_screenshot(self, path: Path | None = None) -> Path:
        if self.controller.state is None:
            raise ValueError(UI.no_step)
        destination = save_screenshot(self.game, path)
        self.statusBar().showMessage(UI.saved.format(path=destination), 6000)
        self.game.trace.record(UI.saved.format(path=destination))
        return destination

    def _screenshot(self) -> None:
        try:
            self.save_screenshot()
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))

    def _export(self) -> None:
        with self._pause_for_dialog():
            path, _ = QFileDialog.getSaveFileName(self, UI.export_trace, "griductive-trace.txt", UI.trace_filter)
        if path:
            try:
                destination = export_trace(self.game.trace.entries, path)
                self.statusBar().showMessage(UI.saved.format(path=destination), 6000)
            except OSError as exc:
                self._show_error(str(exc))

    def _confirm_discard(self) -> bool:
        state = self.controller.state
        if state is None or state.terminal is not None:
            return True
        dialog = ConfirmDialog(parent=self, settings=self.preferences)
        with self._pause_for_dialog():
            try:
                return dialog.exec() == QDialog.DialogCode.Accepted
            finally:
                dialog.deleteLater()

    def _return_home(self) -> None:
        if self._confirm_discard():
            self.pause_open = False
            self.game.hide_pause()
            self.show_page("home")

    def _close_active_dialogs(self) -> None:
        for attr in ("result_dialog", "_settings_dialog", "_shortcuts_dialog"):
            dialog = getattr(self, attr, None)
            if dialog is not None:
                dialog.close()
                setattr(self, attr, None)

    def _pause_settings(self) -> None:
        if self._settings_dialog is not None:
            self._settings_dialog.close()
        dialog = RaisedDialog(self, settings=self.preferences, panel_name="pauseSettingsPanel")
        dialog.setObjectName("pauseSettingsDialog")
        dialog.setWindowTitle(UI.settings)
        dialog.resize(620, 600)
        panel_layout = QVBoxLayout(dialog.panel)
        inset = SPACING[2]
        dialog.panel.set_face_margins(inset, inset, inset, inset)
        panel_layout.setSpacing(SPACING[1])
        panel_layout.addWidget(SettingsPanel(self.settings), 1)
        close_btn = RaisedButton(UI.resume, dialog.panel, settings=self.preferences)
        close_btn.setProperty("role", "secondary")
        close_btn.setDefault(True)
        close_btn.clicked.connect(dialog.accept)
        panel_layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)
        self._settings_dialog = dialog
        self._open_modal(dialog)

    def _show_shortcuts(self) -> None:
        if self._shortcuts_dialog is not None:
            self._shortcuts_dialog.close()
        box = QMessageBox(self)
        QDialog.setWindowTitle(box, UI.shortcuts)
        box.setText(UI.shortcuts_text)
        box.setModal(True)
        self._shortcuts_dialog = box
        self._open_modal(box)

    def _show_error(self, message: str) -> None:
        logging.getLogger(__name__).error("%s", message)
        origin = self._load_origin
        self._load_origin = None
        self._pending_auto = False
        self._crt_transition.finish()
        if origin is not None:
            origin_page, origin_pause, saved_back = origin
            if origin_page == "game" and self.controller.state is None:
                origin_page, origin_pause = "home", False
            self._back_pages = saved_back
            self.pause_open = origin_pause
            if origin_page != self.current_page:
                self.show_page(origin_page, remember_back=False)
            elif origin_page == "game" and origin_pause:
                self.game.show_pause()
        elif self.current_page == "game" and self.controller.state is None:
            self.show_page("home")
        box = QMessageBox(QMessageBox.Icon.Critical, UI.error, message, QMessageBox.StandardButton.Ok, self)
        box.setModal(True)
        self._error_dialog = box
        self._open_modal(box)

    def _sync_game_pause(self) -> None:
        if self._closing:
            return
        paused = (self.current_page != "game" or self.pause_open
                  or bool(self._modal_dialogs) or self._blocking_dialogs > 0)
        if paused != self.controller.paused:
            self.controller.set_paused(paused)
        self._shortcuts[0].setEnabled(not paused)

    @contextmanager
    def _pause_for_dialog(self):
        self._blocking_dialogs += 1
        self._sync_game_pause()
        try:
            yield
        finally:
            self._blocking_dialogs -= 1
            self._sync_game_pause()
            self._show_pending_result()

    def _open_modal(self, dialog: QDialog) -> None:
        self._modal_dialogs.add(dialog)
        self._sync_game_pause()
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(self._dialog_finished)
        dialog.show()

    def _dialog_finished(self, result: int) -> None:
        dialog = self.sender()
        if dialog not in self._modal_dialogs:
            return
        self._modal_dialogs.remove(dialog)
        if dialog is self.result_dialog:
            self.result_dialog = None
        if dialog is self._error_dialog:
            self._error_dialog = None
        if dialog is self._shortcuts_dialog:
            self._shortcuts_dialog = None
        if dialog is self._settings_dialog:
            self._settings_dialog = None
        self._sync_game_pause()
        self._show_pending_result()

    def _sync_action_states(self) -> None:
        busy = self.controller.busy
        state = self.controller.state
        playable = not busy and state is not None and state.terminal is None
        self.actions["open"].setEnabled(not busy)
        self.actions["restart"].setEnabled(not busy and state is not None)
        for key in ("hint", "auto", "step"):
            self.actions[key].setEnabled(playable)

    def _busy_changed(self, busy: bool) -> None:
        self.game.set_busy(busy)
        self._sync_action_states()
        if busy:
            self._busy_delay.start()
        else:
            self._start_pending_auto()
            self._busy_delay.stop()
            self.game.busy_overlay.hide()
            self._show_pending_result()

    def _show_busy(self) -> None:
        if self.controller.busy and self.current_page == "game":
            self.game.busy_overlay.setGeometry(self.game.rect())
            self.game.busy_overlay.show()
            self.game.busy_overlay.raise_()

    def _auto_changed(self, active: bool) -> None:
        self.game.toolbar.set_auto(active)
        self.actions["auto"].setText(UI.pause if active else UI.auto_solve)

    def _resolve_theme(self) -> Theme:
        pref = str(self.settings.get("theme", "system")).lower()
        if pref == "dark":
            return DARK_THEME
        if pref == "light":
            return LIGHT_THEME
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            if hints.colorScheme() == Qt.ColorScheme.Dark:
                return DARK_THEME
            if hints.colorScheme() == Qt.ColorScheme.Light:
                return LIGHT_THEME
        palette = QGuiApplication.palette()
        bg_col = palette.window().color()
        lum = (0.2126 * bg_col.red() + 0.7152 * bg_col.green() + 0.0722 * bg_col.blue()) / 255.0
        return DARK_THEME if lum < 0.4 else LIGHT_THEME

    def _change_language(self, locale: str) -> None:
        self._stop_fade()
        self.game.board.cancel_animations()
        trace = self.game.trace.entries
        selected = self.game.clues.selected_ids
        hint_target = self.game.board._hint_target
        draft_seed = self.select.seed.text()
        try:
            self.settings.changed.disconnect(self.settings_page.panel._load)
        except (RuntimeError, TypeError):
            pass
        UI.locale = locale
        self._build_pages()
        self.select.seed.setText(draft_seed)
        self.setMenuBar(QMenuBar(self))
        self._build_menus()
        self._wire_actions()
        self.game.trace.restore(trace)
        self.stack.setCurrentWidget(self.pages[self.current_page])
        state = self.controller.state
        if state is not None:
            self.game.render_state(state)
            self.home.set_continue(state.terminal is None)
            if selected or hint_target:
                self.game.select_support(selected, hint_target)
        self._render_banner()
        self.game.toolbar.update_stats(self.controller.stats.snapshot())
        self.game.set_busy(self.controller.busy)
        self._sync_action_states()
        self._auto_changed(self.controller.auto_timer.isActive())
        self.game.set_presentation(self.preferences.presentation)
        self.actions["presentation"].setChecked(self.preferences.presentation)
        self.menuBar().setVisible(not self.preferences.presentation)
        if self.pause_open:
            self.game.show_pause()
        dialog = self._settings_dialog
        if dialog is not None:
            dialog.setWindowTitle(UI.settings)
            layout = dialog.panel.layout()
            old = layout.itemAt(0).widget()
            if isinstance(old, SettingsPanel):
                try:
                    self.settings.changed.disconnect(old._load)
                except (RuntimeError, TypeError):
                    pass
            layout.replaceWidget(old, SettingsPanel(self.settings, dialog.panel))
            old.hide()
            old.deleteLater()
            layout.itemAt(1).widget().setText(UI.resume)
        if self._shortcuts_dialog is not None:
            QDialog.setWindowTitle(self._shortcuts_dialog, UI.shortcuts)
            self._shortcuts_dialog.setText(UI.shortcuts_text)
        self.statusBar().showMessage(UI.ready)

    def _apply_settings(self, key: str = "", _value: object = None) -> None:
        if key in ("language", "reset") and self.settings.get("language") != UI.locale:
            self._change_language(self.settings.get("language"))
        if key in ("auto_delay", "reset", ""):
            self.controller.set_delay(int(self.settings.get("auto_delay", 600)))
        if key in ("default_size", "default_difficulty", "seed", "reset"):
            self.select.sync_settings()

        restyle = key in ("", "reset", "theme", "font_scale", "language")
        motion_changed = key in ("animation_ms", "reduced_motion")
        if restyle or motion_changed:
            self._stop_fade()
            self.game.board.cancel_animations()

        theme_changed = restyle and self._resolve_theme() is not THEME.current
        if restyle:
            self._apply_appearance()
        elif motion_changed or key == "retro_effect":
            for page in self.pages.values():
                if isinstance(page, MenuPage):
                    page.sync_retro()

        if restyle or motion_changed:
            for dialog in tuple(self._modal_dialogs):
                if hasattr(dialog, "apply_settings"):
                    dialog.apply_settings()
            self._start_pending_auto()

        if restyle or motion_changed or key == "tooltips":
            self.game.apply_settings(preserve_popover=theme_changed or key == "theme")

    def _apply_appearance(self) -> None:
        theme = self._resolve_theme()
        if THEME.current is not theme:
            self.faces.clear_scaled()
        set_active_theme(theme)
        self.setFont(ui_font())
        self.setPalette(build_palette(theme))
        self.setStyleSheet(build_stylesheet(theme, font_scale=str(self.preferences.get("font_scale", "normal"))))
        for page in self.pages.values():
            if isinstance(page, MenuPage):
                page.apply_theme()
        for dialog in self.findChildren(RaisedDialog):
            dialog.apply_theme()
        scale = self.settings.get("font_scale", "normal")
        mode = str(self.settings.get("theme", "system")).lower()
        for value, action in self._font_actions.items():
            action.setChecked(scale == value)
        for value, action in self._theme_actions.items():
            action.setChecked(mode == value)

    def toggle_presentation(self) -> None:
        self.preferences.presentation = not self.preferences.presentation
        active = self.preferences.presentation
        self.actions["presentation"].setChecked(active)
        self.menuBar().setVisible(not active)
        self.statusBar().setVisible(not active and self.current_page != "home")
        self.game.set_presentation(active)
        self._apply_settings()
        self.showFullScreen() if active else self.showNormal()

    def _faces_reloaded(self) -> None:
        for card in self.game.board.cards.values():
            card.update()
        self.statusBar().showMessage(UI.reload_faces, 4000)

    def eventFilter(self, watched, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and isinstance(watched, QPushButton) and self.isAncestorOf(watched):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                watched.click()
                return True
        if event.type() == QEvent.Type.ToolTip and not self.preferences.get("tooltips", True):
            return True
        return super().eventFilter(watched, event)

    def dragEnterEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile() and urls[0].toLocalFile().lower().endswith(".json"):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            self.load_puzzle(urls[0].toLocalFile())
            event.acceptProposedAction()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._closing and not self._confirm_discard():
            event.ignore()
            return
        self._closing = True
        for dialog in tuple(self._modal_dialogs):
            dialog.close()
        self._stop_fade()
        self._busy_delay.stop()
        self.game.board.cancel_animations()
        self.controller.shutdown()
        self.game.close_popover()
        if self.preferences.presentation:
            self.showNormal()
        self.settings.save_geometry(self.saveGeometry())
        qt = QApplication.instance()
        if qt is not None:
            qt.removeEventFilter(self)
        event.accept()
