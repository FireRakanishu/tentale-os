from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..models import Task
from .theme import SCENE_FONT_SIZE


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


class SceneView(QWidget):
    def __init__(self, parent: QWidget | None = None, flags: Qt.WindowType = Qt.WindowType.Widget):
        super().__init__(parent, flags)
        self.setObjectName("scene")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(SCENE_FONT_SIZE)

        self.art = QLabel()
        self.art.setTextFormat(Qt.TextFormat.PlainText)
        self.art.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.art.setFont(font)
        self.message = plain_label("")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setFont(font)
        hint = plain_label("Esc · пропустить")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.art, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.message)
        layout.addWidget(hint)
