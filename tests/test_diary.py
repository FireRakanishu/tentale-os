import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tentale.commands import Command, parse_input
from tentale.models import Diary, Goal
from tentale.service import Completion, DiaryService
from tentale.storage import DiaryStore


class DiaryTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = DiaryStore(self.root / "diary.json")
        self.service = DiaryService(self.store, Diary())
        self.now = datetime(2026, 12, 31, 22, 30)
        self.today = self.now.date()

    def test_commands_and_dates(self):
        for command in Command:
            self.assertIs(parse_input(command.value.upper(), self.today), command)
        self.assertEqual(parse_input("готово", self.today).text, "готово")
        self.assertEqual(
            parse_input("+2 Отчёт", self.today).due_date, self.today + timedelta(days=2)
        )
        for bad in ("", "+2", "+99999999999 Отчёт"):
            with self.assertRaises(ValueError):
                parse_input(bad, self.today)

    def test_duplicate_text_undo_and_reload(self):
        a = parse_input("Код | X", self.today)
        b = parse_input("Код | X", self.today)
        later = parse_input("+1 Отчёт", self.today)
        for task in (a, b, later):
            self.service.add(task)
        self.assertEqual(self.service.complete(a.id, self.now), Completion.TASK)
        self.assertEqual(self.service.complete(b.id, self.now), Completion.DAY)
        self.assertIsNone(self.service.reminder(self.today))
        self.service.undo()
        saved = self.store.load(())
        self.assertEqual(saved.pending(), [b, later])
        self.assertEqual(saved.history()[0].id, a.id)
        self.assertEqual(saved.day_progress(self.today), (1, 2))
        self.assertFalse(self.service.can_undo)

    def test_overdue_and_early_completion(self):
        overdue = parse_input("Вчера", self.today - timedelta(days=1))
        future = parse_input("+1 Завтра", self.today)
        self.service.add(overdue)
        self.service.add(future)
        self.assertIsNone(self.service.reminder(self.today))
        self.assertEqual(self.service.diary.day_progress(self.today), (0, 0))
        self.assertEqual(self.service.complete(overdue.id, self.now), Completion.TASK)
        self.assertEqual(self.service.complete(future.id, self.now), Completion.TASK)

    def test_failed_write_preserves_state_and_undo(self):
        task = parse_input("Важная задача", self.today)
        self.service.add(task)
        self.service.complete(task.id, self.now)
        before = self.store.path.read_bytes()
        with (
            patch("tentale.storage.os.replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            self.service.undo()
        self.assertEqual(before, self.store.path.read_bytes())
        self.assertEqual(self.service.diary, self.store.load(()))
        self.assertTrue(self.service.can_undo)
        self.assertEqual(list(self.root.iterdir()), [self.store.path])

    def test_v1_file_and_preferences(self):
        payload = {
            "version": 1,
            "last_boot": "2026-12-30",
            "sound_enabled": False,
            "tasks": [
                {"id": "old", "text": "Отчёт", "due_date": "2026-12-31", "completed_at": None}
            ],
        }
        self.store.path.write_text(json.dumps(payload), encoding="utf-8")
        service = DiaryService(self.store, self.store.load(()))
        self.assertTrue(service.record_boot(self.today))
        self.assertFalse(service.record_boot(self.today))
        self.assertTrue(service.toggle_sound())
        self.assertEqual(self.store.load(()), service.diary)
        self.assertEqual(service.diary.tasks[0].id, "old")

    def test_legacy_import_once(self):
        old = self.root / "tasks_db.txt"
        old.write_text("2026-12-30|Проверить API | V2\n???", encoding="utf-8")
        diary = self.store.load((self.root,))
        self.assertEqual(diary.tasks[0].text, "Проверить API | V2")
        self.assertEqual(len(self.store.import_warnings), 1)
        self.assertEqual(self.store.load((self.root,)), diary)

    def test_review_and_replanning(self):
        old = parse_input("Старое дело", self.today - timedelta(days=1))
        task = parse_input("Сегодня", self.today)
        self.service.add(old)
        self.service.add(task)
        self.service.save_goal(Goal("g", "Цель", task_ids=(old.id,)))
        self.assertEqual(self.service.diary.day_progress(self.today), (0, 1))
        self.assertEqual(self.service.complete(task.id, self.now), Completion.DAY)
        self.service.replan(old.id, self.today)
        self.assertEqual(self.service.diary.day_progress(self.today), (1, 2))
        self.service.replan(old.id, None)
        self.assertEqual(self.service.diary.day_progress(self.today), (1, 1))
        self.assertIsNone(self.service.reminder(self.today))
        self.service.replan(old.id, None, archived=True)
        self.assertEqual(self.store.load(()), self.service.diary)
        self.assertEqual(self.service.diary.pending(), [])
        with self.assertRaises(ValueError):
            self.service.complete(old.id, self.now)
        self.assertEqual(self.service.diary.goals[0].task_ids, (old.id,))
        self.service.replan(old.id, self.today + timedelta(days=1))
        self.assertEqual(self.service.diary.pending()[0].id, old.id)
        self.assertFalse(self.service.diary.pending()[0].archived)
        self.assertEqual(self.store.load(()), self.service.diary)
