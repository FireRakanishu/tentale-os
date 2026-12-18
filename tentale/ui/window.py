"""Связывает действия пользователя, сервис ежедневника и компоненты Qt."""

import logging
from datetime import date, datetime
from time import monotonic

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QStackedWidget, QVBoxLayout, QWidget

from .. import APP_NAME
from ..audio import SystemSounds
from ..commands import Command, parse_input
from ..desktop import DesktopIntegration
from ..service import Completion, DiaryService
from . import art, theme
from .dashboard import Dashboard
from .scenes import ScenePlayer

logger = logging.getLogger(__name__)


REMINDER_SECONDS = 30 * 60


class MarathonApp(QWidget):
    def __init__(self, service: DiaryService):
        super().__init__()
        self.service = service
        self.sounds = SystemSounds(service.diary.sound_enabled)
        self.today = date.today()
        self.last_activity = monotonic()
        self.drag_point: QPoint | None = None
        self.setObjectName("terminal")
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFont(theme.terminal_font())
        self.setStyleSheet(theme.STYLE)
        self.setWindowIcon(theme.terminal_icon())
        self.resize(*theme.WINDOW_SIZE)
        self.setMinimumSize(*theme.MINIMUM_SIZE)

        self.dashboard = Dashboard(service)
        self.dashboard.goals.changed.connect(self.render_tasks)
        self.dashboard.plan_changed.connect(self.plan_changed)
        self.dashboard.sync_sound_button(self.sounds.enabled)
        pages = QStackedWidget(self)
        pages.addWidget(self.dashboard)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(pages)
        self.scenes = ScenePlayer(self, pages, self.dashboard)
        self.scenes.started.connect(self.play_scene)
        self.scenes.finished.connect(self.sounds.cancel)
        self.scenes.sleep_finished.connect(self.enter_background)
        self.desktop = DesktopIntegration(self)
        self.desktop.restore_requested.connect(
            self.restore_window, Qt.ConnectionType.QueuedConnection
        )
        self.desktop.status.connect(self.set_status)
        self.desktop.register_hotkey()

        self.dashboard.sound_button.clicked.connect(self.toggle_sound)
        self.dashboard.log_button.clicked.connect(self.toggle_log)
        self.dashboard.sleep_button.clicked.connect(self.start_sleep)
        self.dashboard.undo_button.clicked.connect(self.undo_completion)
        self.dashboard.input.returnPressed.connect(self.submit_input)
        self.dashboard.complete_requested.connect(self.complete_task)
        self.dashboard.future_requested.connect(self.toggle_future)
        self.escape_shortcut = QShortcut(QKeySequence("Esc"), self)
        self.escape_shortcut.setAutoRepeat(False)
        self.escape_shortcut.activated.connect(self.on_escape)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.check_day_and_reminders)
        self.refresh_timer.start(30_000)
        self.render_tasks()
        self.dashboard.focus_current()
        QApplication.instance().aboutToQuit.connect(self.desktop.cleanup)
        QApplication.instance().aboutToQuit.connect(self.sounds.close)
        QTimer.singleShot(350, self.start_boot_scene)

    def play_scene(self, scene, combo):
        sample = self.sounds.play_scene(scene, combo)
        if sample is not None:
            self.scenes.reward.follow_sample(sample)

    def set_status(self, message: str) -> None:
        self.dashboard.status.setText(message)

    def show_error(self, error: Exception) -> None:
        if isinstance(error, OSError):
            logger.exception("Ошибка сохранения ежедневника.")
            self.set_status("Ошибка сохранения. Повтори действие после проверки файла.")
        else:
            self.set_status(str(error))

    def render_tasks(self) -> None:
        self.dashboard.render(self.service.diary, self.today, self.service.can_undo)

    def toggle_sound(self) -> None:
        try:
            enabled = self.service.toggle_sound()
        except OSError as error:
            self.show_error(error)
            return
        self.sounds.set_enabled(enabled)
        self.dashboard.sync_sound_button(enabled)
        self.set_status("Звук включён." if enabled else "Звук отключён.")

    def plan_changed(self):
        self.today = date.today()
        self.last_activity = monotonic()
        self.set_status("План обновлён.")
        self.render_tasks()

    def toggle_future(self) -> None:
        self.dashboard.future_open = not self.dashboard.future_open
        self.render_tasks()

    def toggle_log(self) -> None:
        if self.dashboard.goals_tab.isChecked():
            self.dashboard.switch_tab(False)
            self.dashboard.showing_log = False
        self.dashboard.showing_log = not self.dashboard.showing_log
        self.render_tasks()
        self.dashboard.scroll.verticalScrollBar().setValue(0)
        self.dashboard.focus_current()

    def submit_input(self) -> None:
        raw = self.dashboard.input.text().strip()
        if not raw or self.scenes.scene is not None:
            return
        self.refresh_day()
        try:
            result = parse_input(raw, self.today)
            if isinstance(result, Command):
                self.dashboard.input.clear()
                actions = {
                    Command.SLEEP: self.start_sleep,
                    Command.LOG: self.toggle_log,
                    Command.UNDO: self.undo_completion,
                }
                actions[result]()
                return
            self.service.add(result)
        except (ValueError, OSError) as error:
            self.show_error(error)
            return
        self.dashboard.input.clear()
        self.dashboard.showing_log = False
        if result.due_date > self.today:
            self.dashboard.future_open = True
        self.last_activity = monotonic()
        self.set_status(f"Добавлено · {result.due_date:%d.%m.%Y}")
        self.render_tasks()
        self.dashboard.focus_current()

    def complete_task(self, task_id: str) -> None:
        if self.scenes.scene is not None:
            return
        now = datetime.now()
        try:
            completion = self.service.complete(task_id, now)
        except (ValueError, OSError) as error:
            self.show_error(error)
            return
        self.today = now.date()
        self.last_activity = monotonic()
        self.set_status("Задача выполнена.")
        self.render_tasks()
        if completion is Completion.DAY:
            self.scenes.start_scene("victory", "")
        else:
            self.scenes.start_scene("checkmark", "")

    def undo_completion(self) -> None:
        self.refresh_day()
        try:
            self.service.undo()
        except (ValueError, OSError) as error:
            self.show_error(error)
            return
        self.last_activity = monotonic()
        self.set_status("Задача возвращена в список.")
        self.render_tasks()
        self.dashboard.focus_current()

    def refresh_day(self) -> None:
        today = date.today()
        if today != self.today:
            self.today = today
            self.render_tasks()

    def check_day_and_reminders(self) -> None:
        self.refresh_day()
        if self.scenes.scene is not None or monotonic() - self.last_activity < REMINDER_SECONDS:
            return
        message = self.service.reminder(self.today)
        if not message:
            return
        if not self.desktop.notify(message):
            if not self.isVisible() or self.isMinimized():
                return
            self.set_status(message)
        self.last_activity = monotonic()

    def start_boot_scene(self) -> None:
        if self.scenes.scene is not None or not self.isVisible() or self.isMinimized() or QApplication.activeModalWidget():
            return
        today = date.today()
        try:
            if self.service.record_boot(today):
                self.scenes.start_scene("boot", art.QUOTES[today.weekday()])
        except OSError as error:
            self.show_error(error)

    def start_sleep(self) -> None:
        self.scenes.start_scene("sleep", art.SLEEP_MESSAGE)

    def enter_background(self) -> None:
        if self.desktop.can_hide():
            self.hide()
        else:
            self.showMinimized()

    def on_escape(self) -> None:
        if self.scenes.scene is not None:
            self.scenes.finish_scene()
        elif self.dashboard.goals_tab.isChecked():
            self.dashboard.switch_tab(False)
        elif self.dashboard.showing_log:
            self.toggle_log()

    def restore_window(self) -> None:
        if self.scenes.scene is not None:
            self.scenes.finish_scene(force_open=True)
        self.refresh_day()
        if self.isHidden() or self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        self.dashboard.focus_current()

    def mousePressEvent(self, event) -> None:
        if (
            self.scenes.scene is None
            and event.button() == Qt.MouseButton.LeftButton
            and event.position().y() < 46
        ):
            self.drag_point = event.globalPosition().toPoint() - self.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.drag_point is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_point)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self.drag_point = None
        super().mouseReleaseEvent(event)
