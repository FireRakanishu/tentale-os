from datetime import date

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..combo import Combo
from ..models import Diary, Task
from .effects import AmbientEffects
from .goals import Goals
from .planning import PlanEditor
from .rewards import COMBO_COLORS
from .theme import TITLE
from .widgets import TaskItem, plain_label


def day_label(due_date: date, today: date) -> str:
    difference = (due_date - today).days
    if difference == 1:
        return "ЗАВТРА"
    if difference == -1:
        return "ВЧЕРА"
    return due_date.strftime("%d.%m.%Y")


class Dashboard(QWidget):
    complete_requested = pyqtSignal(str)
    future_requested = pyqtSignal()
    plan_changed = pyqtSignal()

    def __init__(self, service):
        super().__init__()
        self.setObjectName("dashboard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.showing_log = False
        self.future_open = False
        self.open_sections = set()
        self.service = service
        body = QVBoxLayout(self)
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(8)

        header = QHBoxLayout()
        title = plain_label(TITLE, "title")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        header.addWidget(title, 1)
        self.sound_button = QPushButton()
        header.addWidget(self.sound_button)
        self.log_button = QPushButton("ЖУРНАЛ")
        header.addWidget(self.log_button)
        self.sleep_button = QPushButton("СОН")
        self.sleep_button.setToolTip("/sleep")
        header.addWidget(self.sleep_button)
        body.addLayout(header)

        tabs = QHBoxLayout()
        self.diary_tab = QPushButton("ЕЖЕДНЕВНИК")
        self.goals_tab = QPushButton("ГЛОБАЛЬНЫЕ ЦЕЛИ")
        for button in (self.diary_tab, self.goals_tab):
            button.setCheckable(True)
            tabs.addWidget(button, 1)
        self.diary_tab.setChecked(True)
        body.addLayout(tabs)
        self.diary_tab.clicked.connect(lambda: self.switch_tab(False))
        self.goals_tab.clicked.connect(lambda: self.switch_tab(True))

        self.day_counter = plain_label("", "section")
        self.combo_counter = plain_label("", "combo")
        self.combo_counter.setToolTip("Сколько задач выполнено с полуночи")
        counters = QHBoxLayout()
        counters.addWidget(self.day_counter, 1)
        counters.addWidget(self.combo_counter)
        body.addLayout(counters)
        self.input = QLineEdit()
        self.input.setPlaceholderText(">> Задача или +2 Задача")
        self.input.setClearButtonEnabled(True)
        body.addWidget(self.input)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_widget = QWidget()
        self.list_widget.setObjectName("taskList")
        self.tasks_layout = QVBoxLayout(self.list_widget)
        self.tasks_layout.setContentsMargins(0, 0, 0, 0)
        self.tasks_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.list_widget)
        body.addWidget(self.scroll, 1)

        self.goals = Goals(service)
        self.goals.hide()
        body.addWidget(self.goals, 1)
        self.goals.error.connect(lambda message: self.status.setText(message))
        self.goals.completed.connect(self.complete_requested)

        footer = QHBoxLayout()
        self.status = plain_label("", "status")
        self.undo_button = QPushButton("ОТМЕНИТЬ")
        self.undo_button.setToolTip("/undo")
        self.undo_button.hide()
        footer.addWidget(self.status, 1)
        footer.addWidget(self.undo_button)
        body.addLayout(footer)
        self.effects = AmbientEffects(self)
        self.input.textEdited.connect(self.effects.stop)
        self.scroll.verticalScrollBar().valueChanged.connect(self.effects.stop)

    def switch_tab(self, goals):
        self.diary_tab.setChecked(not goals)
        self.goals_tab.setChecked(goals)
        self.status.clear()
        self.log_button.setText("К ЗАДАЧАМ" if self.showing_log and not goals else "ЖУРНАЛ")
        self.input.setVisible(not goals)
        self.scroll.setVisible(not goals)
        self.goals.setVisible(goals)
        if goals:
            self.effects.pause()
            self.goals.render()
            self.goals.create.setFocus()
        else:
            self.effects.resume()
            self.input.setFocus()

    def focus_current(self):
        if self.goals_tab.isChecked():
            self.goals.create.setFocus()
        else:
            self.input.setFocus()

    def sync_sound_button(self, enabled: bool) -> None:
        self.effects.stop()
        self.sound_button.setText("ЗВУК" if enabled else "ТИХО")
        self.sound_button.setToolTip("Выключить звуки" if enabled else "Включить звуки")

    def render(self, diary: Diary, today: date, can_undo: bool) -> None:
        if getattr(self, "today", None) != today:
            self.open_sections.clear()
        self.today = today
        self.links = {}
        for goal in diary.goals:
            for task_id in goal.task_ids:
                self.links.setdefault(task_id, []).append(goal)
        if self.goals_tab.isChecked():
            self.goals.render()
        self.effects.stop()
        while self.tasks_layout.count():
            widget = self.tasks_layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

        self.combo = Combo.on(diary, today)
        self.effects.set_combo(self.combo)
        self.combo_counter.setText(f"КОМБО ×{self.combo.count}")
        color = COMBO_COLORS[self.combo.tier] if self.combo.count else "#84948a"
        self.combo_counter.setStyleSheet(
            f"color: {color}; font-weight: bold; border-left: 3px solid {color}; padding: 0 6px;"
        )
        done, total = diary.day_progress(self.today)
        self.day_counter.setText(f"СЕГОДНЯ · {done}/{total}")
        self.log_button.setText("К ЗАДАЧАМ" if self.showing_log and not self.goals_tab.isChecked() else "ЖУРНАЛ")
        self.undo_button.setVisible(can_undo)
        if self.showing_log:
            self.render_log(diary.history())
            return

        pending = diary.pending()
        overdue = [task for task in pending if task.due_date is not None and task.due_date < self.today]
        due_today = [task for task in pending if task.due_date == self.today]
        future = [task for task in pending if task.due_date is not None and task.due_date > self.today]
        someday = [task for task in pending if task.due_date is None]
        released = [task for task in diary.tasks if task.archived]

        self.add_section("СЕГОДНЯ")
        if not due_today:
            self.tasks_layout.addWidget(plain_label("На сегодня задач нет."))
        for task in due_today:
            self.add_task_row(task)

        if future:
            arrow = "▾" if self.future_open else "▸"
            future_button = QPushButton(f"{arrow} ВПЕРЕДИ · {len(future)}")
            future_button.clicked.connect(self.future_requested)
            self.tasks_layout.addWidget(future_button)
            if self.future_open:
                self.render_by_date(future)

        self.add_folded_section("НА ПЕРЕСМОТР", overdue)
        self.add_folded_section("БЕЗ СРОКА", someday)
        self.add_folded_section("ОТПУЩЕНО", released)

    def add_folded_section(self, title, tasks):
        if not tasks:
            return
        opened = title in self.open_sections
        button = QPushButton(f"{'▾' if opened else '▸'} {title}")
        button.clicked.connect(lambda: self.toggle_section(title))
        self.tasks_layout.addWidget(button)
        if opened:
            for task in tasks:
                self.add_task_row(task)

    def toggle_section(self, title):
        self.open_sections.symmetric_difference_update({title})
        self.render(self.service.diary, self.today, self.service.can_undo)

    def edit_plan(self, task):
        self.effects.pause()
        try:
            if PlanEditor(self.window(), self.service, task).run():
                self.plan_changed.emit()
        finally:
            self.effects.resume()

    def add_task_row(self, task, prefix=""):
        item = TaskItem(task, self.complete_requested.emit)
        if prefix:
            item.label.setText(prefix + task.text.upper())
            item.button.hide()
        elif task.archived:
            item.button.hide()
        if not prefix:
            item.label.setToolTip(f"{task.text} · {task.date_label}")
            plan = QPushButton("План" if not task.archived else "Вернуть")
            plan.setAccessibleName(f"Изменить план задачи {task.text}")
            plan.clicked.connect(lambda: self.edit_plan(task))
            item.layout().insertWidget(1, plan)
        links = self.links.get(task.id, [])
        link = QPushButton(links[0].icon.replace("&", "&&") if links else "Цель")
        if links:
            link.setStyleSheet(f"color:{links[0].color}")
        link.setAccessibleName(f"Цели задачи {task.text}")
        link.setToolTip("Выбрать цели" + "".join(f"\n{g.icon} {g.title}" for g in links))
        link.clicked.connect(lambda: self.goals.assign_task(task))
        item.layout().insertWidget(1, link)
        self.tasks_layout.addWidget(item)

    def add_section(self, text: str) -> None:
        self.tasks_layout.addWidget(plain_label(text, "section"))

    def render_by_date(self, tasks: list[Task]) -> None:
        previous = None
        for task in tasks:
            if task.due_date != previous:
                self.add_section(day_label(task.due_date, self.today))
                previous = task.due_date
            self.add_task_row(task)

    def render_log(self, log: list[Task]) -> None:
        self.add_section("ВЫПОЛНЕНО")
        if not log:
            self.tasks_layout.addWidget(plain_label("Журнал пока пуст."))
        previous = None
        for task in log:
            timestamp = task.completed_at
            completed_day = timestamp.date()
            if completed_day != previous:
                label = (
                    "СЕГОДНЯ"
                    if completed_day == self.today
                    else day_label(completed_day, self.today)
                )
                self.add_section(label)
                previous = completed_day
            self.add_task_row(task, f"{timestamp:%H:%M}  ✓  ")
