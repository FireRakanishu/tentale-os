import os
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QLineEdit, QPushButton

from tentale.combo import Combo
from tentale.envelope import envelope, motion
from tentale.models import Diary, Goal, Task
from tentale.service import DiaryService
from tentale.storage import DiaryStore
from tentale.ui.dashboard import Dashboard
from tentale.ui.goals import GoalCard, GoalEditor, LinkPicker
from tentale.ui.rewards import RewardView


class GoalsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = DiaryStore(Path(folder.name) / "diary.json")
        self.today = date.today()
        self.task = Task("a", "Первый прототип", self.today)
        self.service = DiaryService(self.store, Diary((self.task,)))

    def test_links_save_undo_unlink_and_delete(self):
        service = self.service
        for key in ("g1", "g2"):
            service.save_goal(Goal(key, key).add_step("Эскиз"))
        service.assign_task("a", {"g1", "g2"})
        service.complete("a", datetime.now())
        self.assertEqual(self.store.load(()), service.diary)
        self.assertEqual(service.diary.day_progress(self.today), (1, 1))
        self.assertEqual(Combo.on(service.diary, self.today).count, 1)
        service.undo()
        service.assign_task("a", {"g2"})
        self.assertEqual(service.diary.goals[0].task_ids, ())
        self.assertEqual(service.diary.goals[1].task_ids, ("a",))
        with patch("tentale.storage.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                service.delete_goal("g2")
        self.assertEqual(self.store.load(()), service.diary)
        service.delete_goal("g2")
        self.assertEqual(self.store.load(()).tasks, (self.task,))

    def test_goal_editor_steps_and_picker(self):
        view = Dashboard(self.service)
        self.addCleanup(view.deleteLater)
        self.addCleanup(view.close)
        def refresh():
            view.render(self.service.diary, self.today, False)
        view.goals.changed.connect(refresh)
        refresh()
        view.show()
        view.goals_tab.click()
        def create():
            form = self.app.activeModalWidget()
            if isinstance(form, GoalEditor):
                form.title.setText("Рогалик")
                form.icon.setText("</>")
                form.colors.button(2).click()
                form.accept()
            else:
                form.reject()
        QTimer.singleShot(0, create)
        view.goals.create.click()
        self.assertEqual(self.service.diary.goals[0].icon, "</>")
        card = view.goals.cards.itemAt(0).widget()
        self.assertIsInstance(card, GoalCard)
        entry = card.findChild(QLineEdit)
        entry.setText("Нарисовать комнату")
        entry.returnPressed.emit()
        card = view.goals.cards.itemAt(0).widget()
        next(b for b in card.findChildren(QPushButton) if b.text() == "[ ]").click()
        self.assertTrue(self.store.load(()).goals[0].steps[0].done)
        self.assertEqual(self.service.diary.day_progress(self.today), (0, 1))
        self.service.add(Task("b", "Завтра", self.today + timedelta(days=1)))
        self.service.complete("a", datetime.now())
        def link():
            picker = self.app.activeModalWidget()
            if isinstance(picker, LinkPicker):
                for option in picker.options.values():
                    option.click()
                picker.accept()
            else:
                picker.reject()
        QTimer.singleShot(0, link)
        view.goals.choose_tasks(self.service.diary.goals[0])
        self.assertEqual(set(self.store.load(()).goals[0].task_ids), {"a", "b"})
        view.diary_tab.click()
        QTimer.singleShot(0, link)
        view.goals.assign_task(self.task)
        self.assertEqual(self.store.load(()).goals[0].task_ids, ("b",))

    def test_selected_wave_drives_motion(self):
        view = RewardView()
        self.addCleanup(view.deleteLater)
        bank = Path(__file__).parents[1] / "tentale" / "pendulum"
        paths = list(bank.glob("*.wav"))
        self.assertEqual(len(paths), 24)
        for path in paths:
            level = int(path.name[0])
            combo = Combo(level)
            view.begin(combo, False)
            view.follow_sample(path)
            frames = envelope(path)
            self.assertTrue(frames)
            self.assertEqual(len(set(view.times)), level)
            self.assertEqual(view.times, tuple(sorted(view.times)))
            for t in (0, 20, 85, 180, 400, 900):
                view.advance(combo.beats[0] + t)
                self.assertEqual((view.art.pulse, view.art.pan), motion(frames, t))
            view.advance(combo.reward_ms(False) - 1)
            self.assertEqual(view.art.pulse, 0)
