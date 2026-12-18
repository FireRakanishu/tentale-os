"""Карточки глобальных целей и выбор связей с ежедневником."""

from dataclasses import replace
from uuid import uuid4

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QDialog, QFrame, QHBoxLayout, QLineEdit, QMessageBox,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..models import GOAL_COLORS, Goal
from .widgets import plain_label


def action(text, callback):
    button = QPushButton(text)
    button.clicked.connect(lambda: callback())
    button.setAutoDefault(False)
    return button


def confirm(parent, prompt):
    dialog = QMessageBox(parent)
    dialog.setWindowTitle("Подтверждение")
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    dialog.setText(prompt)
    delete = dialog.addButton("Удалить", QMessageBox.ButtonRole.DestructiveRole)
    cancel = dialog.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(cancel)
    dialog.exec()
    confirmed = dialog.clickedButton() is delete
    dialog.deleteLater()
    return confirmed


class Form(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        self.body = QVBoxLayout(self)
        self.body.setSpacing(10)
        self.body.addWidget(plain_label(title.upper(), "section"))
        self.error = plain_label("")
        self.error.setStyleSheet("color:#ff9374")
        self.error.hide()

    def run(self):
        try:
            return self.exec()
        finally:
            self.deleteLater()

    def finish_form(self):
        self.body.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(action("Отмена", self.reject))
        save = action("Сохранить", self.accept)
        save.setObjectName("complete")
        save.setDefault(True)
        buttons.addWidget(save)
        self.body.addLayout(buttons)

    def commit(self, operation):
        try:
            operation()
        except (ValueError, OSError) as exc:
            self.error.setText("Ошибка записи. Повтори попытку." if isinstance(exc, OSError) else str(exc))
            self.error.show()
            return
        super().accept()


class GoalEditor(Form):
    def __init__(self, parent, service, goal=None):
        super().__init__(parent, "Изменить цель" if goal else "Новая цель")
        self.service = service
        self.goal = goal
        self.title = QLineEdit(goal.title if goal else "")
        self.title.setPlaceholderText("Название цели")
        self.body.addWidget(self.title)
        self.body.addWidget(plain_label("ASCII-иконка · до 8 символов"))
        icons = QHBoxLayout()
        self.icon = QLineEdit(goal.icon if goal else "[*]")
        self.icon.setMaxLength(8)
        icons.addWidget(self.icon, 1)
        for symbol in ("[*]", "<3", "</>", "(^_^)", "/\\"):
            icons.addWidget(action(symbol, lambda s=symbol: self.icon.setText(s)))
        self.body.addLayout(icons)
        self.colors = QButtonGroup(self)
        palette = QHBoxLayout()
        for i, color in enumerate(GOAL_COLORS):
            button = QPushButton()
            button.setAccessibleName(("Зелёный", "Голубой", "Сиреневый", "Розовый", "Жёлтый", "Коралловый")[i])
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setFixedHeight(24)
            button.setStyleSheet(
                f"QPushButton {{background:{color}; border:3px solid #111;}}"
                "QPushButton:checked {border:3px solid white; color:#111;}"
            )
            button.toggled.connect(lambda checked, b=button: b.setText("✓" if checked else ""))
            self.colors.addButton(button, i)
            button.setChecked(color == (goal.color if goal else GOAL_COLORS[0]))
            palette.addWidget(button)
        self.body.addLayout(palette)
        self.finish_form()
        self.title.setFocus()

    def accept(self):
        def save():
            title = self.title.text().strip()
            goal = self.goal or Goal(uuid4().hex, title)
            self.service.save_goal(replace(
                goal, title=title, icon=self.icon.text().strip(),
                color=GOAL_COLORS[self.colors.checkedId()],
            ))
        self.commit(save)


class LinkPicker(Form):
    def __init__(self, parent, title, choices, selected, save):
        super().__init__(parent, title)
        self.resize(420, 420)
        self.save = save
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск")
        self.body.addWidget(self.search)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("taskList")
        rows = QVBoxLayout(content)
        rows.setContentsMargins(0, 0, 0, 0)
        self.options = {}
        for key, text in choices:
            option = QPushButton()
            option.toggled.connect(lambda checked, b=option, t=text: self.mark(b, t, checked))
            self.mark(option, text, False)
            option.setToolTip(text)
            option.setCheckable(True)
            option.setChecked(key in selected)
            option.setAutoDefault(False)
            option.setStyleSheet("QPushButton {text-align:left; padding:8px;}")
            rows.addWidget(option)
            self.options[key] = option
        rows.addStretch()
        scroll.setWidget(content)
        self.body.addWidget(scroll)
        self.search.textChanged.connect(self.filter)
        self.finish_form()

    @staticmethod
    def mark(button, text, checked):
        marker = "[x] " if checked else "[ ] "
        button.setText(marker + text.replace("&", "&&"))

    def filter(self, text):
        for option in self.options.values():
            option.setVisible(text.casefold() in option.toolTip().casefold())

    def accept(self):
        ids = tuple(key for key, button in self.options.items() if button.isChecked())
        self.commit(lambda: self.save(ids))


class GoalCard(QFrame):
    def __init__(self, goal, tasks, expanded):
        super().__init__()
        self.setObjectName("goalCard")
        self.setStyleSheet(
            "QFrame#goalCard {background:#151917; border:1px solid #343e36;"
            f"border-left:3px solid {goal.color}; border-radius:4px;}}"
        )
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(9, 8, 9, 8)
        head = QHBoxLayout()
        self.fold = QPushButton("−" if expanded else "+")
        self.fold.setToolTip("Свернуть или раскрыть цель")
        self.fold.setFixedWidth(27)
        head.addWidget(self.fold)
        title = plain_label(f"{goal.icon}  {goal.title}")
        title.setStyleSheet(f"color:{goal.color};font-weight:bold;")
        head.addWidget(title, 1)
        self.edit = QPushButton("Правка")
        head.addWidget(self.edit)
        self.remove = QPushButton("×")
        self.remove.setToolTip("Удалить цель")
        head.addWidget(self.remove)
        self.body.addLayout(head)
        done = sum(step.done for step in goal.steps)
        active = [tasks[key] for key in goal.task_ids if not tasks[key].archived]
        done += sum(task.completed_at is not None for task in active)
        total = len(goal.steps) + len(active)
        filled = round(14 * done / total) if total else 0
        progress = plain_label(f"[{'#' * filled}{'.' * (14-filled)}]  {done}/{total}")
        progress.setStyleSheet(f"color:{goal.color}")
        self.body.addWidget(progress)

    def add_item(self, text, done, toggle, remove, tooltip):
        row = QHBoxLayout()
        button = action("[x]" if done else "[ ]", toggle)
        button.setFixedWidth(46)
        button.setEnabled(toggle is not None)
        if toggle is not None:
            button.setToolTip("Вернуть в работу" if done else "Выполнить")
        row.addWidget(button)
        label = plain_label(text)
        if done:
            label.setStyleSheet("color:#86aa90; text-decoration:line-through;")
        row.addWidget(label, 1)
        unlink = action("−", remove)
        unlink.setToolTip(tooltip)
        row.addWidget(unlink)
        self.body.addLayout(row)


class Goals(QWidget):
    changed = pyqtSignal()
    completed = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, service):
        super().__init__()
        self.service = service
        self.focus_goal = None
        self.folded = set()
        self.drafts = {}
        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        self.create = action("+ НОВАЯ ЦЕЛЬ", self.edit_goal)
        self.create.setObjectName("complete")
        body.addWidget(self.create)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("taskList")
        self.cards = QVBoxLayout(content)
        self.cards.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.cards.setContentsMargins(0, 0, 0, 0)
        self.cards.setSpacing(9)
        self.scroll.setWidget(content)
        body.addWidget(self.scroll)

    def apply(self, operation):
        try:
            operation()
        except (ValueError, OSError) as exc:
            self.error.emit("Ошибка записи." if isinstance(exc, OSError) else str(exc))
            return
        self.error.emit("")
        self.changed.emit()

    def edit_goal(self, goal=None):
        if GoalEditor(self.window(), self.service, goal).run():
            self.changed.emit()
            if goal is None and self.isVisible() and self.cards.count():
                self.scroll.ensureWidgetVisible(self.cards.itemAt(self.cards.count()-1).widget())

    def delete_goal(self, goal):
        if confirm(self, f"Удалить «{goal.title}» и её бессрочные подзадачи? Задачи ежедневника сохранятся."):
            def remove():
                self.service.delete_goal(goal.id)
                self.drafts.pop(goal.id, None)
                self.folded.discard(goal.id)
            self.apply(remove)

    def assign_task(self, task):
        goals = self.service.diary.goals
        if not goals:
            self.edit_goal()
            goals = self.service.diary.goals
            if not goals:
                return
        picker = LinkPicker(
            self.window(), "Цели задачи", [(g.id, f"{g.icon}  {g.title}") for g in goals],
            {g.id for g in goals if task.id in g.task_ids},
            lambda ids: self.service.assign_task(task.id, set(ids)),
        )
        if picker.run():
            self.changed.emit()

    def choose_tasks(self, goal):
        diary = self.service.diary
        if not diary.tasks:
            self.error.emit("Сначала добавь задачу в ежедневнике.")
            return
        choices = [(t.id, f"{'✓' if t.completed_at else '·'} {t.date_label}  {t.text}")
                   for t in diary.pending() + diary.history() + [t for t in diary.tasks if t.archived and t.id in goal.task_ids]]
        picker = LinkPicker(
            self, "Задачи из ежедневника", choices, goal.task_ids,
            lambda ids: self.service.save_goal(replace(goal, task_ids=ids)),
        )
        if picker.run():
            self.changed.emit()

    def toggle(self, goal):
        self.folded.symmetric_difference_update({goal.id})
        self.render()

    def remove_step(self, goal, step):
        if confirm(self, f"Удалить подзадачу «{step.text}»?"):
            steps = tuple(s for s in goal.steps if s.id != step.id)
            self.apply(lambda: self.service.save_goal(replace(goal, steps=steps)))

    def render(self):
        while self.cards.count():
            widget = self.cards.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        diary = self.service.diary
        tasks = {t.id: t for t in diary.tasks}
        if not diary.goals:
            self.cards.addWidget(plain_label(
                "Создай цель, чтобы собрать в ней задачи из ежедневника и шаги без срока.", "status"
            ))
        for goal in diary.goals:
            card = self.make_card(goal, tasks)
            self.cards.addWidget(card)
            if self.focus_goal == goal.id:
                entry = card.findChild(QLineEdit)
                if entry is not None:
                    entry.setFocus()
                self.focus_goal = None

    def make_card(self, goal, tasks):
        expanded = goal.id not in self.folded
        card = GoalCard(goal, tasks, expanded)
        card.fold.clicked.connect(lambda: self.toggle(goal))
        card.edit.clicked.connect(lambda: self.edit_goal(goal))
        card.remove.clicked.connect(lambda: self.delete_goal(goal))
        if not expanded:
            return card

        def save(updated):
            self.apply(lambda: self.service.save_goal(updated))

        for step in goal.steps:
            card.add_item(step.text, step.done, lambda s=step: save(goal.toggle_step(s.id)),
                          lambda s=step: self.remove_step(goal, s), "Удалить подзадачу")

        entry = QLineEdit(self.drafts.get(goal.id, ""))
        entry.setPlaceholderText("Подзадача без срока")
        entry.textEdited.connect(lambda text: self.drafts.update({goal.id: text}))

        def add_step():
            def commit():
                self.service.save_goal(goal.add_step(entry.text()))
                self.focus_goal = goal.id
                self.drafts.pop(goal.id, None)
            self.apply(commit)

        entry.returnPressed.connect(add_step)
        row = QHBoxLayout()
        row.addWidget(entry, 1)
        row.addWidget(action("+", add_step))
        card.body.addLayout(row)
        card.body.addWidget(action("Связать с ежедневником", lambda: self.choose_tasks(goal)))
        for key in goal.task_ids:
            task = tasks[key]
            complete = None if task.completed_at or task.archived else lambda k=key: self.completed.emit(k)
            card.add_item(f"{task.date_label}  {task.text}", bool(task.completed_at),
                          complete, lambda k=key: save(goal.link(k, False)), "Отвязать от цели")
        return card
