import os
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import itertools

from PyQt6 import sip
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton, QSystemTrayIcon

from tentale.combo import DREAM_MS, INTERVAL_MS
from tentale.desktop import DesktopIntegration
from tentale.melodies import SCENE_MELODIES, reward_variants
from tentale.models import Diary
from tentale.service import DiaryService
from tentale.storage import DiaryStore
from tentale.ui.glitches import GLITCH_DURATIONS
from tentale.ui.weirdcore import THEMES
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
        self.view.effects.dream.gallery.directory = Path(folder.name)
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
            self.assertIs(self.player.pages.currentWidget(), self.player.reward)
            self.assertEqual(self.player.reward.combo.count, 1 if name == "checkmark" else 2)
            self.assertEqual(self.player.reward.final, name == "victory")
            self.assertTrue(self.player.reward.caption)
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
            QTest.qWait(820)
            self.assertIn("_", overlay.art.text())
            self.assertTrue(overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput)
            self.assertEqual(self.window.geometry(), before)
            QTest.qWait(800)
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
        overlay = self.view.effects.glitch
        for effect in GLITCH_DURATIONS:
            overlay.start(effect)
            overlay.animation.setCurrentTime(overlay.animation.duration() // 2)
            self.view.grab()
            overlay.stop()
            self.assertTrue(overlay.isHidden())
            self.assertEqual(self.view.input.text(), "Черновик")
            self.assertEqual(self.store.path.read_bytes(), before)

    def test_every_effect_restores_original_pixels_automatically(self):
        self.submit("Задача на сегодня")
        self.view.input.clearFocus()
        self.app.processEvents()
        overlay = self.view.effects.glitch
        self.view.effects.timer.stop()
        before = self.view.grab().toImage()
        for effect, duration in GLITCH_DURATIONS.items():
            with self.subTest(effect=effect):
                overlay.start(effect)
                self.assertEqual(effect, overlay.effect)
                overlay.animation.setCurrentTime(duration // 2)
                self.assertNotEqual(before, self.view.grab().toImage())
                overlay.animation.setCurrentTime(duration)
                self.assertTrue(overlay.isHidden())
                self.assertIsNone(overlay.renderer)
                self.assertEqual(before, self.view.grab().toImage())

    def test_glitch_sequence_and_frequency(self):
        fx = self.view.effects
        self.assertLess(max(GLITCH_DURATIONS.values()), INTERVAL_MS[0])
        self.assertLess(DREAM_MS, INTERVAL_MS[0])
        self.assertTrue(set(THEMES).isdisjoint(GLITCH_DURATIONS))
        digital, dreams = [], []
        count = 0
        for _ in range(100):
            fx.trigger_random()
            self.assertTrue(2000 <= fx.timer.interval() <= 4000)
            self.assertNotEqual(fx.glitch.isVisible(), fx.dream.isVisible())
            if fx.dream.isVisible():
                self.assertTrue(5 <= count <= 8)
                dreams.append(fx.dream.name)
                count = 0
            else:
                digital.append(fx.glitch.effect)
                count += 1
        for items, pool in ((digital, GLITCH_DURATIONS), (dreams, THEMES)):
            self.assertEqual(set(items[: len(pool)]), set(pool))
            self.assertTrue(all(a != b for a, b in itertools.pairwise(items)))

    def test_dream_theme_and_timeout(self):
        self.submit("Задача на сегодня")
        self.view.input.setText("Черновик")
        self.view.input.clearFocus()
        self.app.processEvents()
        fx = self.view.effects
        fx.timer.stop()
        # Qt плавно показывает значок очистки строки после setText.
        QTest.qWait(350)
        before = self.view.grab().toImage()
        saved = self.store.path.read_bytes()
        for name in THEMES:
            with self.subTest(theme=name):
                fx.dream.start(name)
                self.assertTrue(fx.glitch.isHidden())
                self.assertTrue(fx.dream.isVisible())
                self.assertEqual(fx.dream.timer.interval(), 1000)
                self.assertNotEqual(self.view.grab().toImage(), before)
                QTest.qWait(1100)
                self.assertTrue(fx.dream.isHidden())
                self.assertEqual(self.view.grab().toImage(), before)
                self.assertEqual(self.view.input.text(), "Черновик")
                self.assertEqual(self.store.path.read_bytes(), saved)

    def test_dream_interruptions(self):
        fx = self.view.effects
        fx.dream.start("meadow")
        QTest.keyClicks(self.view.input, "abc")
        self.assertEqual(self.view.input.text(), "abc")
        self.assertTrue(fx.dream.isHidden())
        fx.dream.start("clocks")
        self.view.sleep_button.click()
        self.assertTrue(fx.dream.isHidden())
        self.assertFalse(fx.dream.timer.isActive())
        fx.trigger_random()
        self.assertFalse(fx.timer.isActive())
        self.assertTrue(fx.glitch.isHidden())
        self.window.restore_window()
        self.assertTrue(fx.timer.isActive())
        fx.dream.start("courtyard")
        self.window.hide()
        self.assertTrue(fx.dream.isHidden())
        self.assertFalse(fx.timer.isActive())
        self.assertFalse(fx.dream.timer.isActive())

    def test_input_click_and_hide_during_glitch(self):
        overlay = self.view.effects.glitch
        overlay.start("tear")
        QTest.keyClicks(self.view.input, "abc")
        self.assertEqual(self.view.input.text(), "abc")
        self.assertTrue(overlay.isHidden())
        self.view.effects.dream.start("courtyard")
        button = self.view.log_button
        point = button.mapTo(self.view, button.rect().center())
        target = self.view.childAt(point)
        self.assertIs(target, button)
        QTest.mouseClick(target, Qt.MouseButton.LeftButton)
        self.assertTrue(self.view.showing_log)
        self.assertTrue(overlay.isHidden())
        self.assertTrue(self.view.effects.dream.isHidden())
        overlay.start("rgb")
        self.window.hide()
        self.assertFalse(self.view.effects.timer.isActive())
        self.assertIsNone(overlay.renderer)
        self.window.show()
        self.assertTrue(self.view.effects.timer.isActive())
        self.assertTrue(overlay.isHidden())

    def test_combo_full_run_and_effects(self):
        for i in range(11):
            self.submit(f"Задача {i}")
        for n in range(1, 12):
            with patch.object(self.window.sounds, "play") as play:
                self.window.complete_task(self.service.diary.tasks[n - 1].id)
                self.assertTrue(self.view.effects.paused)
                self.assertEqual(self.view.combo_counter.text(), f"КОМБО ×{n}")
                self.assertEqual(self.player.reward.combo.count, n)
                self.assertEqual(self.player.reward.final, n == 11)
                self.player.reward.advance(550)
                self.assertFalse(self.player.reward.grab().isNull())
                self.assertIn(play.call_args.args[0], reward_variants(self.view.combo, n == 11))
                self.window.on_escape()
        fx = self.view.effects
        self.assertEqual(fx.combo.count, 11)
        fx.remaining = 0
        fx.trigger_random()
        self.assertTrue(fx.glitch.isHidden())
        self.assertEqual(fx.dream.timer.interval(), 2400)
        self.assertGreater(fx.timer.interval(), fx.dream.timer.interval())
        fx.trigger_random()
        self.assertTrue(fx.dream.isHidden())
        self.assertTrue(1100 <= fx.timer.interval() <= 2250)
        for effect in GLITCH_DURATIONS:
            fx.glitch.start(effect, fx.combo.power)
            fx.glitch.animation.setCurrentTime(220)
            self.view.grab()
        self.submit("/undo")
        self.assertEqual(fx.combo.count, 10)
        self.assertEqual(self.view.combo_counter.text(), "КОМБО ×10")
        self.assertTrue(fx.glitch.isHidden())
        self.assertFalse(fx.paused)

    def test_completed_reward_restores_window(self):
        self.submit("Задача")
        self.submit("Задача 2")
        before = self.window.geometry()
        self.window.complete_task(self.service.diary.tasks[0].id)
        QTest.qWait(1300)
        self.assertIsNone(self.player.scene)
        self.assertEqual(before, self.window.geometry())
        self.assertTrue(self.view.effects.timer.isActive())
        self.assertTrue(self.view.isVisible())
        self.submit("/undo")
        self.assertEqual(self.view.combo_counter.text(), "КОМБО ×0")
        self.assertEqual(self.view.effects.combo.interval_ms, INTERVAL_MS)

    def test_ascii_checkmark_for_all_tiers_and_final(self):
        from tentale.combo import Combo
        from tentale.ui.art import checkmark

        reward = self.player.reward
        for count in (1, 2, 3, 5, 8, 10, 11, 26):
            for final in (False, True):
                combo = Combo(count)
                reward.begin(combo, final)
                initial = reward.art.text()
                reward.advance(150)
                self.assertNotEqual(initial, reward.art.text())
                for hit, time in enumerate(combo.beats, 1):
                    reward.advance(time - 1)
                    self.assertEqual(reward.hit, hit - 1)
                    reward.advance(time)
                    self.assertEqual(reward.hit, hit)
                    self.assertEqual(reward.art.pulse, 1.0)
                    self.assertEqual(reward.counter.text(), f"КОМБО ×{hit}")
                reward.advance(combo.reward_ms(final) - 50)
                self.assertEqual(reward.art.text().splitlines(), list(checkmark(count)))
                self.assertTrue(reward.message.text())

    def test_boot_and_sleep_matrix(self):
        from tentale.ui.art import BOOT_ART, HEX_ART

        for name, art, time in (("boot", BOOT_ART, 1160), ("sleep", HEX_ART, 810)):
            self.player.start_scene(name, "Проверка")
            view = self.player.sleep_overlay or self.player.scene_page
            initial = view.art.text()
            QTest.qWait(time + 50)
            self.assertNotEqual(initial, view.art.text())
            self.assertEqual(view.art.text().splitlines(), list(art))
            self.window.restore_window()
            self.assertIsNone(self.player.scene)
            self.assertTrue(self.view.effects.timer.isActive())

    def test_external_gallery(self):
        from PyQt6.QtGui import QColor, QImage

        from tentale.ui.gallery import Gallery
        from tentale.ui.weirdcore import photo_theme

        folder = self.store.path.parent
        dream = self.view.effects.dream
        dream.gallery = Gallery({}, folder)

        def save(name, color):
            img = QImage(80, 60, QImage.Format.Format_RGB32)
            img.fill(QColor(color))
            self.assertTrue(img.save(str(folder / name)))

        save("двор.JPG", "#001133")
        save("свет.webp", "#eeffbb")
        save("день.png", "#ffeebb")
        (folder / "broken.jpeg").write_bytes(b"bad")
        names = []
        for _ in range(3):
            dream.start()
            self.assertTrue(dream.isVisible())
            names.append(dream.name)
            self.assertEqual(dream.theme.paper, photo_theme(dream.background).paper)
            dream.stop()
        self.assertEqual(set(names), {"двор.jpg", "свет.webp", "день.png"})
        save("новый.jpeg", "#aabb00")
        dream.start()
        self.assertEqual(dream.name, "новый.jpeg")
        old = dream.theme
        dream.stop()
        for filename in ("двор.JPG", "свет.webp", "день.png"):
            (folder / filename).unlink()
        save("новый.jpeg", "#220011")
        dream.start()
        self.assertNotEqual(dream.theme.paper, old.paper)
        dream.stop()
        (folder / "новый.jpeg").unlink()
        dream.start()
        self.assertTrue(dream.isHidden())
