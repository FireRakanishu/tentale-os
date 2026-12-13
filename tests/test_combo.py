import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tentale.combo import Combo
from tentale.melodies import reward_variants
from tentale.models import Diary, Task
from tentale.service import DiaryService
from tentale.storage import DiaryStore


class ComboTests(unittest.TestCase):
    def test_calendar_reload_and_undo(self):
        now = datetime(2026, 12, 31, 23, 59)
        today = now.date()
        tasks = tuple(Task(str(n), "Задача", today + timedelta(days=n)) for n in (-1, 0, 1))
        with TemporaryDirectory() as folder:
            store = DiaryStore(Path(folder) / "diary.json")
            service = DiaryService(store, Diary(tasks))
            for i, task in enumerate(tasks, 1):
                service.complete(task.id, now)
                self.assertEqual(Combo.on(store.load(()), today).count, i)
            tomorrow = (now + timedelta(minutes=1)).date()
            self.assertEqual(Combo.on(service.diary, tomorrow).count, 0)
            service.undo()
            self.assertEqual(Combo.on(service.diary, today).count, 2)
            with (
                patch.object(store, "save", side_effect=PermissionError),
                self.assertRaises(PermissionError),
            ):
                service.complete("1", now)
            self.assertEqual(Combo.on(service.diary, today).count, 2)
            service.complete("1", now + timedelta(minutes=1))
            self.assertEqual(Combo.on(store.load(()), tomorrow).count, 1)

    def test_power_and_limit(self):
        self.assertEqual([Combo(n).tier for n in range(11)], [0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 4])
        for n in range(10):
            a, b = Combo(n), Combo(n + 1)
            self.assertGreater(a.interval_ms[0], b.interval_ms[0])
            self.assertGreater(a.interval_ms[1], b.interval_ms[1])
            self.assertLess(a.dream_ms, b.dream_ms)
        self.assertEqual(Combo(91).interval_ms, Combo(10).interval_ms)
        self.assertEqual(Combo(91).dream_ms, 2400)
        self.assertEqual(Combo(91).count, 91)

    def test_variants_fit_the_scene(self):
        for count in range(1, 21):
            combo = Combo(count)
            for final in (True, False):
                variants = reward_variants(combo, final)
                self.assertEqual(len(set(variants)), 3)
                for notes in variants:
                    self.assertTrue(all(37 <= hz <= 2000 for hz, _ in notes))
                    self.assertLess(sum(ms for _, ms in notes) + 100, combo.reward_ms(final))
                self.assertNotEqual(variants, reward_variants(Combo(count + 1), final))
