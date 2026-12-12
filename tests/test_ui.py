import os
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6 import sip
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton, QSystemTrayIcon
from tentale.desktop import DesktopIntegration
from tentale.melodies import SCENE_MELODIES
from tentale.models import Diary
from tentale.service import DiaryService
from tentale.storage import DiaryStore
from tentale.ui.glitches import GLITCH_DURATIONS
from tentale.ui.widgets import TaskItem
from tentale.ui.window import MarathonApp


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = DiaryStore(Path(folder.name) / "diary.json")
        self.service = DiaryService(self.store, Diary(last_boot=date.today(), sound_enabled=False))
        with patch.object(DesktopIntegration, "register_hotkey"):
            self.window = MarathonApp(self.service)
        self.view = self.window.dashboard
        self.player = self.window.scenes
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.desktop.cleanup()
        self.window.sounds.close()
        self.window.close()
        self.window.deleteLater()
        QTest.qWait(20)

    def submit(self, text):
        self.view.input.setText(text)
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        self.app.processEvents()

    def test_buttons_commands_and_scenes(self):
        self.submit("Задача А")
        self.submit("Задача Б")
        self.submit("+1 Потом")
        future = next(b for b in self.view.findChildren(QPushButton) if "ВПЕРЕДИ" in b.text())
        future.click()
        self.app.processEvents()
        self.assertFalse(self.view.future_open)
        for name in ("checkmark", "victory"):
            item = next(row for row in self.view.findChildren(TaskItem) if row.isVisible())
            item.button.click()
            self.assertEqual(self.player.scene, name)
            self.assertTrue(self.window.isFullScreen())
            self.assertIsNone(self.player.sleep_overlay)
            self.assertEqual(len(self.player.scene_page.art.text().splitlines()), 9)
            self.window.on_escape()
            self.app.processEvents()
        self.assertEqual(self.view.day_counter.text(), "СЕГОДНЯ · 2/2")
        self.submit("/log")
        self.assertTrue(self.view.showing_log)
        self.submit("/undo")
        self.assertEqual(len(self.store.load(()).history()), 1)
        self.window.on_escape()
        self.assertFalse(self.view.showing_log)
        self.view.sound_button.click()
        self.assertTrue(self.store.load(()).sound_enabled)

    def test_sleep_releases_overlay_and_restores_window(self):
        before = self.window.geometry()
        with patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=True):
            self.submit("/sleep")
            overlay = self.player.sleep_overlay
            self.assertTrue(overlay.isWindow())
            self.assertEqual(overlay.geometry(), self.window.screen().geometry())
            self.assertIn("_", overlay.art.text())
            self.assertTrue(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertEqual(self.window.geometry(), before)
            QTest.qWait(1600)
            self.assertTrue(sip.isdeleted(overlay))
            self.assertTrue(self.window.isHidden())
            self.assertTrue(self.window.desktop.tray.isVisible())
            self.window.desktop.restore_requested.emit()
            QTest.qWait(30)
            self.assertTrue(self.window.isVisible())
            self.assertEqual(self.window.geometry(), before)
            self.view.sleep_button.click()
            self.window.restore_window()
            self.assertIsNone(self.player.sleep_overlay)
            self.assertFalse(self.window.isHidden())

    def test_scene_starts_and_stops_its_sound(self):
        with patch.object(self.window.sounds, "play") as play:
            self.view.sleep_button.click()
            self.assertIn(play.call_args.args[0], SCENE_MELODIES["sleep"])
            self.window.restore_window()
            self.assertTrue(self.window.sounds.stop_event.is_set())

    def test_glitches_do_not_change_input_or_tasks(self):
        self.submit("Отправить отчёт")
        self.view.input.setText("Черновик")
        before = self.store.path.read_bytes()
        overlay = self.view.glitch_overlay
        for effect in GLITCH_DURATIONS:
            overlay.start(effect)
            overlay.animation.setCurrentTime(overlay.animation.duration() // 2)
            self.view.grab()
            overlay.stop()
            self.assertTrue(overlay.isHidden())
            self.assertEqual(self.view.input.text(), "Черновик")
            self.assertEqual(self.store.path.read_bytes(), before)
