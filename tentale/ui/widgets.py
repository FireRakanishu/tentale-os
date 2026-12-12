from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from ..models import Task


def plain_label(text: str, name: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


class TaskItem(QFrame):
    def __init__(self, task: Task, on_complete):
        super().__init__()
        self.setObjectName("task")
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 5, 6, 5)
        self.label = plain_label(task.text.upper())
        self.label.setToolTip(task.text)
        self.button = QPushButton("OK")
        self.button.setObjectName("complete")
        self.button.setAccessibleName(f"Завершить задачу {task.text}")
        self.button.setFixedWidth(44)
        self.button.clicked.connect(lambda: on_complete(task.id))
        row.addWidget(self.label, 1)
        row.addWidget(self.button)
