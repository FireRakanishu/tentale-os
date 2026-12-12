"""Системный трей и глобальные сочетания клавиш."""

import logging
import sys

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from . import APP_NAME

logger = logging.getLogger(__name__)


class DesktopIntegration(QObject):
    restore_requested = pyqtSignal()
    status = pyqtSignal(str)

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.hotkey_handles = []
        self.keyboard = None
        self.tray = QSystemTrayIcon(window.windowIcon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(window)
        restore = QAction("ВОССТАНОВИТЬ ТЕРМИНАЛ", menu)
        restore.triggered.connect(self.restore_requested)
        quit_action = QAction("ПОЛНЫЙ ВЫХОД", menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(restore)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

    def register_hotkey(self) -> None:
        if sys.platform != "win32":
            return
        try:
            import keyboard
        except ImportError:
            self.status.emit("Хоткей недоступен. Верни окно через панель задач.")
            return

        self.keyboard = keyboard
        for shortcut in ("ctrl+=", "ctrl+alt+t"):
            try:
                handle = keyboard.add_hotkey(shortcut, self.restore_requested.emit)
            except (OSError, RuntimeError, ValueError):
                logger.warning("Не удалось зарегистрировать %s.", shortcut, exc_info=True)
            else:
                self.hotkey_handles.append(handle)
        if not self.hotkey_handles:
            self.status.emit("Хоткей недоступен. Верни окно через панель задач.")

    def cleanup(self) -> None:
        for handle in self.hotkey_handles:
            self.keyboard.remove_hotkey(handle)
        self.hotkey_handles.clear()
        self.tray.hide()

    def on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.restore_requested.emit()

    def can_hide(self) -> bool:
        return self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()

    def notify(self, message: str) -> bool:
        if not self.can_hide():
            return False
        self.tray.showMessage(APP_NAME, message)
        return True
