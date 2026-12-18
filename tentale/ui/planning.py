"""Пересмотр плана без изменения идентификаторов и связей задач."""

from datetime import date

from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QDateEdit, QHBoxLayout

from .goals import Form, action
from .widgets import plain_label


class PlanEditor(Form):
    def __init__(self, parent, service, task):
        super().__init__(parent, "Пересмотреть задачу")
        self.service = service
        self.task = task
        self.body.addWidget(plain_label(task.text))
        self.body.addWidget(plain_label(task.date_label, "status"))
        today = QDate.currentDate()
        self.day = QDateEdit(max(task.due_date or date.today(), date.today()))
        self.day.setMinimumDate(today)
        self.day.setDisplayFormat("dd.MM.yyyy")
        self.day.setCalendarPopup(True)
        self.day.setStyleSheet("color:#b0d7b6; background:#191c19; padding:6px;")
        dates = QHBoxLayout()
        dates.addWidget(self.day, 1)
        dates.addWidget(action("Назначить дату", self.accept))
        self.body.addLayout(dates)
        self.body.addWidget(action("Взять сегодня", lambda: self.change(date.today())))
        self.body.addWidget(action("Без срока", lambda: self.change(None)))
        if not task.archived:
            self.body.addWidget(action("Отпустить", lambda: self.change(task.due_date, archived=True)))
        self.body.addWidget(self.error)
        self.body.addWidget(action("Отмена", self.reject))

    def accept(self):
        self.change(self.day.date().toPyDate())

    def change(self, when, *, archived=False):
        self.commit(lambda: self.service.replan(self.task.id, when, archived=archived))
