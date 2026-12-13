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

    def __init__(self):
        super().__init__()
        self.setObjectName("dashboard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.showing_log = False
        self.future_open = False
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

    def sync_sound_button(self, enabled: bool) -> None:
        self.effects.stop()
        self.sound_button.setText("ЗВУК" if enabled else "ТИХО")
        self.sound_button.setToolTip("Выключить звуки" if enabled else "Включить звуки")

    def render(self, diary: Diary, today: date, can_undo: bool) -> None:
        self.today = today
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
        self.log_button.setText("К ЗАДАЧАМ" if self.showing_log else "ЖУРНАЛ")
        self.undo_button.setVisible(can_undo)
        if self.showing_log:
            self.render_log(diary.history())
            return

        pending = diary.pending()
        overdue = [task for task in pending if task.due_date < self.today]
        due_today = [task for task in pending if task.due_date == self.today]
        future = [task for task in pending if task.due_date > self.today]

        if overdue:
            self.add_section("ПРОСРОЧЕНО")
            self.render_by_date(overdue)

        self.add_section("СЕГОДНЯ")
        if not due_today:
            self.tasks_layout.addWidget(plain_label("На сегодня задач нет."))
        for task in due_today:
            self.tasks_layout.addWidget(TaskItem(task, self.complete_requested.emit))

        if future:
            arrow = "▾" if self.future_open else "▸"
            future_button = QPushButton(f"{arrow} ВПЕРЕДИ · {len(future)}")
            future_button.clicked.connect(self.future_requested)
            self.tasks_layout.addWidget(future_button)
            if self.future_open:
                self.render_by_date(future)

    def add_section(self, text: str) -> None:
        self.tasks_layout.addWidget(plain_label(text, "section"))

    def render_by_date(self, tasks: list[Task]) -> None:
        previous = None
        for task in tasks:
            if task.due_date != previous:
                self.add_section(day_label(task.due_date, self.today))
                previous = task.due_date
            self.tasks_layout.addWidget(TaskItem(task, self.complete_requested.emit))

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
            self.tasks_layout.addWidget(plain_label(f"{timestamp:%H:%M}  ✓  {task.text.upper()}"))
