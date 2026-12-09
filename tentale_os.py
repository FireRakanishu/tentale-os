from __future__ import annotations

import json
import logging
import os
import random
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from threading import Event
from time import monotonic
from uuid import uuid4

from PyQt6.QtCore import QEvent, QLockFile, QPoint, QRect, QStandardPaths, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QFontDatabase, QIcon, QKeySequence, QLinearGradient, QPainter, QPalette, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

if sys.platform == "win32":
    import winsound


APP_NAME = "TENTALE OS"
REMINDER_SECONDS = 30 * 60
QUOTES = (
    "ПОНЕДЕЛЬНИК: НОВЫЙ ЦИКЛ. УСТАНОВКА ДОМИНИРОВАНИЯ.",
    "ВТОРНИК: СКОРОСТЬ ВОЗРАСТАЕТ. НЕ СБАВЛЯЙ ТЕМП.",
    "СРЕДА: ЭКВАТОР ПРОЙДЕН. ВИЖУ ЦЕЛЬ.",
    "ЧЕТВЕРГ: АЛГОРИТМЫ ОПТИМИЗИРОВАНЫ. ДЕЙСТВУЙ.",
    "ПЯТНИЦА: ФИНАЛЬНЫЙ РЫВОК. ЗАВЕРШИ ПРОТОКОЛЫ.",
    "СУББОТА: ВРЕМЯ ЛИЧНЫХ ПРОЕКТОВ. СОЗИДАЙ.",
    "ВОСКРЕСЕНЬЕ: АНАЛИЗ И ПОДГОТОВКА К СЛЕДУЮЩЕЙ ФАЗЕ.",
)
BOOT_ART = (
    "[ SYSTEM INITIALIZING ]",
    "> LOADING CORES... OK",
    "> SYNCING DATA... OK",
    "> UPLINK ESTABLISHED.",
)
HEX_ART = (
    "       ________       ",
    "      /        \\      ",
    "     /  ######  \\     ",
    "    /  ##    ##  \\    ",
    "   <   ##    ##   >   ",
    "    \\  ##    ##  /    ",
    "     \\  ######  /     ",
    "      \\________/      ",
)
CHECKMARK_ART = (
    "           ##",
    "          ##",
    "         ##",
    "        ##",
    "  ##   ##",
    " #### ##",
    "  #####",
    "   ###",
    "    #",
)
TITLE = "T E N T A L E   O S"
GLITCH_LETTERS = {
    letter: replacement
    for letters, replacement in (
        ("AaАа", "@"), ("EeЕе", "3"), ("Ll", "1"), ("OoОо", "0"),
        ("SsСс", "5"), ("TtТт", "7"), ("IiІі", "|"),
    )
    for letter in letters
}
GLITCH_DURATIONS = {"letters": 280, "scanline": 620, "noise": 440, "tint": 740, "tear": 320}
GLITCH_COLORS = ("#85f6b6", "#70dcec", "#d18fbf", "#e7b76b")
SCENE_MELODIES = {
    "boot": (
        ((392, 65), (523, 75), (784, 85), (1047, 135)),
    ),
    "checkmark": (
        ((659, 55), (784, 65), (1047, 75), (1319, 125)),
        ((784, 55), (988, 65), (1175, 75), (1568, 120)),
        ((523, 55), (659, 55), (1047, 70), (784, 60), (1047, 115)),
        ((587, 55), (740, 65), (880, 70), (1175, 125)),
    ),
    "victory": (
        ((523, 85), (659, 85), (784, 95), (1047, 115), (1319, 100), (1568, 220)),
        ((587, 85), (740, 85), (880, 95), (1175, 115), (1480, 100), (1760, 220)),
        ((659, 85), (784, 85), (988, 90), (1319, 105), (1047, 95), (1568, 220)),
    ),
    "sleep": (
        ((1047, 95), (784, 105), (659, 120), (523, 150), (262, 220)),
        ((988, 95), (784, 105), (587, 120), (392, 150), (196, 220)),
        ((880, 95), (659, 105), (523, 125), (440, 150), (220, 220)),
        ((1047, 95), (880, 105), (698, 120), (523, 150), (349, 220)),
    ),
}
STYLE = """
QWidget#terminal, QWidget#dashboard { background: #0f0f0f; }
QWidget#dashboard { border: 1px solid #333; }
QLabel { color: #d7ddd7; }
QLabel#title { color: #4dff72; font-weight: bold; }
QLabel#section { color: #5ab8ab; font-weight: bold; }
QLabel#status { color: #8eb995; }
QLineEdit {
    color: #6aff87; background: #080808; border: 1px solid #444;
    padding: 8px; selection-background-color: #235f34;
}
QLineEdit:focus { border-color: #468952; }
QScrollArea { border: none; background: #0f0f0f; }
QWidget#taskList, QWidget#taskList > QWidget { background: #0f0f0f; }
QFrame#task { background: #191c19; border: 1px solid #333933; border-radius: 4px; }
QPushButton {
    color: #b0d7b6; background: #181e19; border: 1px solid #343e36;
    border-radius: 3px; padding: 4px 8px;
}
QPushButton:hover, QPushButton:focus { border-color: #68a972; }
QPushButton#complete { background: #10321a; color: #75ff94; font-weight: bold; }
QWidget#scene { background: #030703; }
QWidget#scene QLabel { color: #4dff72; padding: 6px; }
"""


@dataclass(frozen=True)
class Task:
    id: str
    text: str
    due_date: date
    completed_at: datetime | None = None

    @classmethod
    def from_json(cls, row: dict) -> Task:
        task_id = row["id"]
        task_text = row["text"]
        completed_at = row["completed_at"]
        if not isinstance(task_id, str) or not task_id:
            raise ValueError("У задачи отсутствует ID.")
        if not isinstance(task_text, str) or not task_text.strip():
            raise ValueError("У задачи отсутствует текст.")
        return cls(
            task_id,
            task_text,
            date.fromisoformat(row["due_date"]),
            datetime.fromisoformat(completed_at) if completed_at is not None else None,
        )

    def to_json(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "due_date": self.due_date.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass(frozen=True)
class Diary:
    tasks: tuple[Task, ...] = ()
    last_boot: date | None = None
    sound_enabled: bool = True

    def change_completion(self, task_id: str, completed_at: datetime | None) -> Diary:
        return replace(
            self,
            tasks=tuple(
                replace(task, completed_at=completed_at) if task.id == task_id else task
                for task in self.tasks
            ),
        )

    def pending_by(self, day: date) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is None and task.due_date <= day),
            key=lambda task: task.due_date,
        )

    def day_progress(self, day: date) -> tuple[int, int]:
        completed = sum(
            task.completed_at is not None
            and (
                task.due_date == day
                or (task.due_date < day and task.completed_at.date() == day)
            )
            for task in self.tasks
        )
        return completed, completed + len(self.pending_by(day))


class DiaryStore:
    def __init__(self, path: Path):
        self.path = path
        self.import_warnings: list[str] = []

    def load(self, legacy_dirs: tuple[Path, ...]) -> Diary:
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") != 1:
                raise ValueError("Неподдерживаемый формат ежедневника.")
            tasks = tuple(Task.from_json(row) for row in data["tasks"])
            if len({task.id for task in tasks}) != len(tasks):
                raise ValueError("В ежедневнике совпадают ID задач.")
            last_boot = data["last_boot"]
            if not isinstance(data["sound_enabled"], bool):
                raise ValueError("Неверное значение настройки звука.")
            return Diary(
                tasks,
                date.fromisoformat(last_boot) if last_boot is not None else None,
                data["sound_enabled"],
            )
        return self.import_legacy(legacy_dirs)

    def import_legacy(self, directories: tuple[Path, ...]) -> Diary:
        old_tasks = next(
            (root / "tasks_db.txt" for root in directories if (root / "tasks_db.txt").is_file()),
            None,
        )
        if old_tasks is not None:
            directories = (old_tasks.parent,)
        old_config = next(
            (root / "config.json" for root in directories if (root / "config.json").is_file()),
            None,
        )
        tasks: list[Task] = []
        last_boot = None
        if old_tasks is not None:
            skipped = 0
            for line in old_tasks.read_text(encoding="utf-8-sig").split("\n"):
                if not line.strip():
                    continue
                due, separator, task_text = line.partition("|")
                try:
                    if not separator or not task_text.strip():
                        raise ValueError
                    tasks.append(Task(uuid4().hex, task_text.strip(), date.fromisoformat(due)))
                except ValueError:
                    skipped += 1
            if skipped:
                self.import_warnings.append(f"Строк с ошибками в старом файле: {skipped}.")
        if old_config is not None:
            try:
                raw_last_boot = json.loads(old_config.read_text(encoding="utf-8-sig"))["last_boot"]
                last_boot = date.fromisoformat(raw_last_boot)
            except (OSError, ValueError, KeyError, TypeError):
                self.import_warnings.append("Дата старой загрузки не прочиталась.")

        diary = Diary(tuple(tasks), last_boot)
        if old_tasks is not None or old_config is not None:
            self.save(diary)
        return diary

    def save(self, diary: Diary) -> None:
        payload = {
            "version": 1,
            "tasks": [task.to_json() for task in diary.tasks],
            "last_boot": diary.last_boot.isoformat() if diary.last_boot else None,
            "sound_enabled": diary.sound_enabled,
        }
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as file:
                temp_path = Path(file.name)
                json.dump(payload, file, ensure_ascii=False, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


def parse_task(raw: str, today: date) -> Task:
    match = re.fullmatch(r"\+([0-9]+)\s+(.+)", raw)
    if not match:
        if re.fullmatch(r"\+[0-9]+", raw):
            raise ValueError("После +N напиши текст задачи.")
        return Task(uuid4().hex, raw, today)

    offset, text = match.groups()
    try:
        due_date = today + timedelta(days=int(offset))
    except (ValueError, OverflowError) as error:
        raise ValueError("Эта дата выходит за допустимые пределы.") from error
    return Task(uuid4().hex, text, due_date)


def day_label(due_date: date, today: date) -> str:
    difference = (due_date - today).days
    if difference == 1:
        return "ЗАВТРА"
    if difference == -1:
        return "ВЧЕРА"
    return due_date.strftime("%d.%m.%Y")


class SystemSounds:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.executor = (
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="tentale-sfx")
            if sys.platform == "win32" else None
        )
        self.stop_event = Event()

    def cancel(self) -> None:
        self.stop_event.set()

    def play(self, tones: tuple[tuple[int, int], ...]) -> None:
        if not self.enabled or self.executor is None:
            return
        self.cancel()
        self.stop_event = Event()
        self.executor.submit(self.play_tones, tones, self.stop_event)

    @staticmethod
    def play_tones(tones: tuple[tuple[int, int], ...], stop_event: Event) -> None:
        for frequency, duration in tones:
            if stop_event.is_set():
                return
            try:
                winsound.Beep(frequency, duration)
            except RuntimeError:
                return

    def close(self) -> None:
        self.cancel()
        if self.executor is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)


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
        self.button.clicked.connect(lambda: on_complete(task))
        row.addWidget(self.label, 1)
        row.addWidget(self.button)


class GlitchOverlay(QWidget):
    def __init__(self, dashboard: QWidget):
        super().__init__(dashboard)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.effect = ""
        self.snapshot = QPixmap()
        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(lambda _: self.update())
        self.animation.finished.connect(self.stop)
        dashboard.installEventFilter(self)
        self.hide()

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Hide):
            self.stop()
        return super().eventFilter(watched, event)

    def start(self, effect: str) -> None:
        self.stop()
        dashboard = self.parentWidget()
        self.setGeometry(dashboard.rect())
        width = random.randint(self.width() // 3, 3 * self.width() // 4)
        height = random.randint(36, min(self.height(), 150))
        x = random.randint(0, self.width() - width)
        y = random.randint(0, self.height() - height)
        self.region = QRect(x, y, width, height)
        self.accent = QColor(random.choice(GLITCH_COLORS))
        self.glyphs = self.pick_glyphs() if effect == "letters" else None
        self.effect = "noise" if effect == "letters" and self.glyphs is None else effect

        if self.effect == "noise":
            self.blocks = [
                QRect(
                    x + random.randrange(width), y + random.randrange(height),
                    random.randint(2, 34), random.randint(1, 5),
                )
                for _ in range(32)
            ]
        elif self.effect == "tear":
            self.snapshot = dashboard.grab(self.region)
            self.shift = random.choice((-13, -8, 8, 13))

        self.animation.setDuration(GLITCH_DURATIONS[self.effect])
        self.raise_()
        self.show()
        self.animation.start()

    def stop(self) -> None:
        self.animation.stop()
        self.hide()
        self.snapshot = QPixmap()
        self.glyphs = None

    def pick_glyphs(self) -> tuple[QRect, QFont, str, QColor, QColor] | None:
        dashboard = self.parentWidget()
        options = []
        for label in dashboard.findChildren(QLabel):
            original = label.text()
            if not label.isVisible() or not original or "\n" in original:
                continue
            area = label.contentsRect()
            metrics = label.fontMetrics()
            if metrics.horizontalAdvance(original) > area.width():
                continue
            positions = [index for index, letter in enumerate(original) if letter in GLITCH_LETTERS]
            if positions and label.visibleRegion().boundingRect().contains(area):
                options.append((label, area, positions))

        if not options:
            return None

        label, area, positions = random.choice(options)
        letters = list(label.text())
        for index in random.sample(positions, k=min(len(positions), random.randint(1, 3))):
            letters[index] = GLITCH_LETTERS[letters[index]]
        changed = "".join(letters)
        metrics = label.fontMetrics()
        text_width = max(metrics.horizontalAdvance(label.text()), metrics.horizontalAdvance(changed))
        height = min(area.height(), metrics.height() + 2)
        top_left = area.topLeft() + QPoint(0, (area.height() - height) // 2)
        rect = QRect(label.mapTo(dashboard, top_left), area.size())
        rect.setWidth(min(area.width(), text_width + 2))
        rect.setHeight(height)
        background = QColor("#191c19" if isinstance(label.parentWidget(), TaskItem) else "#0f0f0f")
        foreground = label.palette().color(QPalette.ColorRole.WindowText)
        return rect, label.font(), changed, background, foreground

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        progress = float(self.animation.currentValue())
        alpha = min(1.0, progress * 7, (1.0 - progress) * 4)
        if self.effect == "letters":
            rect, font, changed, background, foreground = self.glyphs
            painter.setClipRect(rect)
            painter.fillRect(rect, background)
            painter.setFont(font)
            painter.setPen(foreground)
            painter.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), changed)
            return

        region = self.region
        painter.setClipRect(region)
        color = QColor(self.accent)
        if self.effect == "noise":
            for index, block in enumerate(self.blocks):
                color.setAlpha(int(alpha * (32 + (index % 5) * 26)))
                painter.fillRect(block, color)
        elif self.effect == "scanline":
            y = region.top() + round(progress * (region.height() - 1))
            for offset, strength in ((-6, 16), (-3, 40), (0, 145), (3, 75), (8, 26)):
                color.setAlpha(int(alpha * strength))
                painter.fillRect(region.left(), y + offset, region.width(), 2, color)
        elif self.effect == "tint":
            fade = QLinearGradient(region.left(), region.top(), region.right(), region.bottom())
            color.setAlpha(0)
            fade.setColorAt(0, color)
            color.setAlpha(int(alpha * 108))
            fade.setColorAt(0.28 + progress * 0.44, color)
            color.setAlpha(0)
            fade.setColorAt(1, color)
            painter.fillRect(region, fade)
        elif self.effect == "tear":
            for index, offset in enumerate((self.shift, -self.shift, self.shift)):
                stripe = QRect(
                    region.left(), region.top() + (index + 1) * region.height() // 4,
                    region.width(), 4 + index * 3,
                )
                painter.setClipRect(stripe, Qt.ClipOperation.ReplaceClip)
                painter.setOpacity(alpha * 0.8)
                painter.drawPixmap(region.topLeft() + QPoint(offset, 0), self.snapshot)
                color.setAlpha(92)
                painter.fillRect(stripe, color)


class MarathonApp(QWidget):
    trigger_restore = pyqtSignal()

    def __init__(self, store: DiaryStore, diary: Diary):
        super().__init__()
        self.store = store
        self.diary = diary
        self.sounds = SystemSounds(diary.sound_enabled)
        self.today = date.today()
        self.last_activity = monotonic()
        self.last_completed_id: str | None = None
        self.drag_point: QPoint | None = None
        self.future_open = False
        self.showing_log = False
        self.scene: str | None = None
        self.last_melodies: dict[str, int] = {}
        self.tray: QSystemTrayIcon | None = None
        self.hotkey_handles = []
        self.keyboard = None

        self.init_ui()
        self.init_tray()
        self.trigger_restore.connect(self.restore_window, Qt.ConnectionType.QueuedConnection)
        self.register_hotkey()

        self.scene_timer = QTimer(self)
        self.scene_timer.setInterval(50)
        self.scene_timer.timeout.connect(self.update_scene)

        self.glitch_timer = QTimer(self)
        self.glitch_timer.setSingleShot(True)
        self.glitch_timer.timeout.connect(self.start_idle_glitch)
        self.schedule_idle_glitch()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.check_day_and_reminders)
        self.refresh_timer.start(30_000)

        self.render_tasks()
        if self.store.import_warnings:
            self.set_status(" ".join(self.store.import_warnings))
        self.show()
        self.input.setFocus()
        QApplication.instance().aboutToQuit.connect(self.cleanup)
        QTimer.singleShot(350, self.start_boot_scene)

    def init_ui(self) -> None:
        self.setObjectName("terminal")
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        fonts = QFont("Consolas")
        fonts.setStyleHint(QFont.StyleHint.Monospace)
        fonts.setPointSize(10)
        self.setFont(fonts)
        self.setStyleSheet(STYLE)
        self.resize(430, 540)
        self.setMinimumSize(320, 340)

        self.pages = QStackedWidget(self)
        dashboard = QWidget()
        dashboard.setObjectName("dashboard")
        body = QVBoxLayout(dashboard)
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(8)

        header = QHBoxLayout()
        title = plain_label(TITLE, "title")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        header.addWidget(title, 1)
        self.sound_button = QPushButton()
        self.sync_sound_button()
        self.sound_button.clicked.connect(self.toggle_sound)
        header.addWidget(self.sound_button)
        self.log_button = QPushButton("ЖУРНАЛ")
        self.log_button.clicked.connect(self.toggle_log)
        header.addWidget(self.log_button)
        sleep_button = QPushButton("СОН")
        sleep_button.setToolTip("/sleep")
        sleep_button.clicked.connect(self.start_sleep)
        header.addWidget(sleep_button)
        body.addLayout(header)

        self.day_counter = plain_label("", "section")
        body.addWidget(self.day_counter)
        self.input = QLineEdit()
        self.input.setPlaceholderText(">> Задача или +2 Задача")
        self.input.setClearButtonEnabled(True)
        self.input.returnPressed.connect(self.submit_input)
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
        self.undo_button.clicked.connect(self.undo_completion)
        self.undo_button.hide()
        footer.addWidget(self.status, 1)
        footer.addWidget(self.undo_button)
        body.addLayout(footer)

        self.scene_page = QWidget()
        self.scene_page.setObjectName("scene")
        scene_layout = QVBoxLayout(self.scene_page)
        scene_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scene_font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        scene_font.setPointSize(16)
        self.scene_art = QLabel()
        self.scene_art.setTextFormat(Qt.TextFormat.PlainText)
        self.scene_art.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.scene_art.setFont(scene_font)
        self.scene_message_label = plain_label("")
        self.scene_message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scene_message_label.setFont(scene_font)
        hint = plain_label("Esc · пропустить")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scene_layout.addWidget(self.scene_art, alignment=Qt.AlignmentFlag.AlignHCenter)
        scene_layout.addWidget(self.scene_message_label)
        scene_layout.addWidget(hint)
        self.pages.addWidget(dashboard)
        self.pages.addWidget(self.scene_page)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.pages)
        self.glitch_overlay = GlitchOverlay(dashboard)
        self.scroll.verticalScrollBar().valueChanged.connect(self.glitch_overlay.stop)

        self.escape_shortcut = QShortcut(QKeySequence("Esc"), self)
        self.escape_shortcut.setAutoRepeat(False)
        self.escape_shortcut.activated.connect(self.on_escape)

    def init_tray(self) -> None:
        pixmap = QPixmap(32, 32)
        pixmap.fill(QColor("#102518"))
        painter = QPainter(pixmap)
        painter.fillRect(5, 6, 22, 4, QColor("#68ff92"))
        painter.fillRect(14, 10, 4, 16, QColor("#68ff92"))
        painter.end()
        icon = QIcon(pixmap)
        self.setWindowIcon(icon)

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu(self)
        restore = QAction("ВОССТАНОВИТЬ ТЕРМИНАЛ", menu)
        restore.triggered.connect(self.restore_window)
        quit_action = QAction("ПОЛНЫЙ ВЫХОД", menu)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(restore)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

    def register_hotkey(self) -> None:
        if sys.platform != "win32":
            return
        try:
            import keyboard
        except ImportError:
            self.set_status("Хоткей недоступен. Верни окно через панель задач.")
            return

        self.keyboard = keyboard
        for shortcut in ("ctrl+=", "ctrl+alt+t"):
            try:
                handle = keyboard.add_hotkey(shortcut, self.trigger_restore.emit)
            except (OSError, RuntimeError, ValueError):
                logging.warning("Не удалось зарегистрировать %s.", shortcut, exc_info=True)
            else:
                self.hotkey_handles.append(handle)
        if not self.hotkey_handles:
            self.set_status("Хоткей недоступен. Верни окно через панель задач.")

    def cleanup(self) -> None:
        for handle in self.hotkey_handles:
            self.keyboard.remove_hotkey(handle)
        self.sounds.close()
        if self.tray is not None:
            self.tray.hide()

    def on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore_window()

    def set_status(self, message: str) -> None:
        self.status.setText(message)

    def commit(self, updated: Diary) -> bool:
        try:
            self.store.save(updated)
        except OSError:
            logging.exception("Ошибка сохранения ежедневника.")
            self.set_status("Ошибка сохранения. Повтори действие после проверки файла.")
            return False
        self.diary = updated
        return True

    def sync_sound_button(self) -> None:
        self.sound_button.setText("ЗВУК" if self.sounds.enabled else "ТИХО")
        self.sound_button.setToolTip("Выключить звуки" if self.sounds.enabled else "Включить звуки")

    def toggle_sound(self) -> None:
        enabled = not self.diary.sound_enabled
        if self.commit(replace(self.diary, sound_enabled=enabled)):
            self.sounds.enabled = enabled
            if not enabled:
                self.sounds.cancel()
            self.sync_sound_button()
            self.set_status("Звук включён." if enabled else "Звук отключён.")

    def render_tasks(self) -> None:
        self.glitch_overlay.stop()
        while self.tasks_layout.count():
            widget = self.tasks_layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

        done, total = self.diary.day_progress(self.today)
        self.day_counter.setText(f"СЕГОДНЯ · {done}/{total}")
        self.log_button.setText("К ЗАДАЧАМ" if self.showing_log else "ЖУРНАЛ")
        self.undo_button.setVisible(self.last_completed_id is not None)
        if self.showing_log:
            self.render_log()
            return

        pending = sorted(
            (task for task in self.diary.tasks if task.completed_at is None),
            key=lambda task: task.due_date,
        )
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
            self.tasks_layout.addWidget(TaskItem(task, self.complete_task))

        if future:
            arrow = "▾" if self.future_open else "▸"
            future_button = QPushButton(f"{arrow} ВПЕРЕДИ · {len(future)}")
            future_button.clicked.connect(self.toggle_future)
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
            self.tasks_layout.addWidget(TaskItem(task, self.complete_task))

    def render_log(self) -> None:
        self.add_section("ВЫПОЛНЕНО")
        log = sorted(
            (task for task in self.diary.tasks if task.completed_at is not None),
            key=lambda task: task.completed_at,
            reverse=True,
        )
        if not log:
            self.tasks_layout.addWidget(plain_label("Журнал пока пуст."))
        previous = None
        for task in log:
            timestamp = task.completed_at
            completed_day = timestamp.date()
            if completed_day != previous:
                label = "СЕГОДНЯ" if completed_day == self.today else day_label(completed_day, self.today)
                self.add_section(label)
                previous = completed_day
            self.tasks_layout.addWidget(plain_label(f"{timestamp:%H:%M}  ✓  {task.text.upper()}"))

    def toggle_future(self) -> None:
        self.future_open = not self.future_open
        self.render_tasks()

    def toggle_log(self) -> None:
        self.showing_log = not self.showing_log
        self.render_tasks()
        self.scroll.verticalScrollBar().setValue(0)
        self.input.setFocus()

    def submit_input(self) -> None:
        raw = self.input.text().strip()
        if not raw:
            return
        command = raw.casefold()
        if command in {"/sleep", "/log", "/undo"}:
            self.input.clear()
            if command == "/sleep":
                self.start_sleep()
            elif command == "/log":
                self.toggle_log()
            else:
                self.undo_completion()
            return

        self.refresh_day()
        try:
            task = parse_task(raw, self.today)
        except ValueError as error:
            self.set_status(str(error))
            return
        if self.commit(replace(self.diary, tasks=(*self.diary.tasks, task))):
            self.input.clear()
            self.showing_log = False
            if task.due_date > self.today:
                self.future_open = True
            self.last_activity = monotonic()
            self.set_status(f"Добавлено · {task.due_date:%d.%m.%Y}")
            self.render_tasks()
            self.input.setFocus()

    def complete_task(self, task: Task) -> None:
        if self.scene is not None:
            return
        now = datetime.now()
        if not self.commit(self.diary.change_completion(task.id, now)):
            return
        self.today = now.date()
        self.last_completed_id = task.id
        self.last_activity = monotonic()
        self.set_status("Задача выполнена.")
        self.undo_button.show()

        day_complete = task.due_date <= self.today and not self.diary.pending_by(self.today)
        self.render_tasks()
        if day_complete:
            self.start_scene("victory", "[SYS] ПРОТОКОЛ ДНЯ ЗАВЕРШЁН.")
        else:
            self.start_scene("checkmark", "")

    def undo_completion(self) -> None:
        if self.last_completed_id is None:
            self.set_status("В этом сеансе пока нечего отменять.")
            return
        if self.commit(self.diary.change_completion(self.last_completed_id, None)):
            self.last_completed_id = None
            self.last_activity = monotonic()
            self.set_status("Задача возвращена в список.")
            self.render_tasks()
            self.input.setFocus()

    def refresh_day(self) -> None:
        now = date.today()
        if now != self.today:
            self.today = now
            self.render_tasks()

    def check_day_and_reminders(self) -> None:
        self.refresh_day()
        if self.scene is not None or monotonic() - self.last_activity < REMINDER_SECONDS:
            return
        pending = self.diary.pending_by(self.today)
        if pending:
            message = f"Задач до конца дня — {len(pending)}. Следующая — {pending[0].text}"
            if self.tray is not None and self.tray.isVisible():
                self.tray.showMessage(APP_NAME, message)
            elif self.isVisible() and not self.isMinimized():
                self.set_status(message)
            else:
                return
            self.last_activity = monotonic()

    def schedule_idle_glitch(self) -> None:
        self.glitch_timer.start(random.randint(5_000, 10_000))

    def start_idle_glitch(self) -> None:
        self.schedule_idle_glitch()
        if self.scene is not None or not self.isVisible() or self.isMinimized():
            return

        effects = [effect for effect in GLITCH_DURATIONS if effect != self.glitch_overlay.effect]
        self.glitch_overlay.start(random.choice(effects))

    def start_boot_scene(self) -> None:
        today = date.today()
        if self.scene is not None or not self.isVisible() or self.isMinimized():
            return
        if self.diary.last_boot != today and self.commit(replace(self.diary, last_boot=today)):
            self.start_scene("boot", QUOTES[today.weekday()])

    def start_sleep(self) -> None:
        self.start_scene("sleep", "[SYS] ПЕРЕХОД В РЕЖИМ ОЖИДАНИЯ.")

    def start_scene(self, scene: str, message: str) -> None:
        if self.scene is not None:
            return
        self.glitch_overlay.stop()
        self.scene = scene
        self.scene_message = message
        self.scene_step = 0
        self.window_geometry = self.geometry()
        self.pages.setCurrentWidget(self.scene_page)
        self.showFullScreen()
        variants = SCENE_MELODIES[scene]
        previous = self.last_melodies.get(scene)
        choices = [index for index in range(len(variants)) if index != previous]
        index = random.choice(choices) if choices else 0
        self.last_melodies[scene] = index
        self.sounds.play(variants[index])
        self.update_scene()
        self.scene_timer.start()

    def update_scene(self) -> None:
        if self.scene_step >= (12 if self.scene == "checkmark" else 28):
            self.finish_scene()
            return
        if self.scene == "boot":
            lines = BOOT_ART[: min(len(BOOT_ART), self.scene_step // 5 + 1)]
            message = self.scene_message if self.scene_step >= 15 else ""
            width = max(map(len, BOOT_ART))
            lines = tuple(line.center(width) for line in lines)
        else:
            art = HEX_ART if self.scene == "sleep" else CHECKMARK_ART
            width = max(map(len, art))
            lines = tuple(
                "".join(
                    random.choice(".:+#X%") if char == "#" and random.random() < 0.1 else char
                    for char in line
                )
                for line in (
                    row.strip().center(width) if self.scene == "sleep" else row.ljust(width)
                    for row in art
                )
            )
            message = self.scene_message

        self.scene_art.setText("\n".join(lines))
        self.scene_message_label.setText(message)
        self.scene_step += 1

    def finish_scene(self, *, force_open: bool = False) -> None:
        to_background = self.scene == "sleep" and not force_open
        self.scene_timer.stop()
        self.sounds.cancel()
        self.scene = None
        self.pages.setCurrentIndex(0)
        if (
            to_background
            and self.tray is not None
            and self.tray.isVisible()
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            self.hide()
            self.setWindowState(Qt.WindowState.WindowNoState)
            self.setGeometry(self.window_geometry)
            return

        self.showNormal()
        self.setGeometry(self.window_geometry)
        if to_background:
            self.showMinimized()
        else:
            self.input.setFocus()

    def on_escape(self) -> None:
        if self.scene is not None:
            self.finish_scene()
        elif self.showing_log:
            self.toggle_log()

    def restore_window(self) -> None:
        if self.scene is not None:
            self.finish_scene(force_open=True)
        self.refresh_day()
        if self.isHidden() or self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def mousePressEvent(self, event) -> None:
        if (
            self.scene is None
            and event.button() == Qt.MouseButton.LeftButton
            and event.position().y() < 46
        ):
            self.drag_point = event.globalPosition().toPoint() - self.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.drag_point is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_point)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self.drag_point = None
        super().mouseReleaseEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        QMessageBox.critical(None, APP_NAME, f"Не удалось создать папку ежедневника.\n{error}")
        return 1

    restore_request = directory / "restore.request"
    lock = QLockFile(str(directory / "diary.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if lock.error() == QLockFile.LockError.LockFailedError:
            try:
                restore_request.touch()
                return 0
            except OSError:
                message = "Терминал уже запущен. Открой его через панель задач."
        else:
            message = "Не удалось открыть хранилище ежедневника."
        QMessageBox.information(None, APP_NAME, message)
        return 1

    try:
        store = DiaryStore(directory / "diary.json")
        try:
            diary = store.load((Path(__file__).resolve().parent, Path.cwd().resolve()))
        except (OSError, ValueError, TypeError, KeyError) as error:
            QMessageBox.critical(None, APP_NAME, f"Не удалось загрузить ежедневник.\n{error}")
            return 1
        window = MarathonApp(store, diary)
        def restore_from_launch() -> None:
            try:
                restore_request.unlink()
            except FileNotFoundError:
                return
            except OSError:
                logging.exception("Не удалось обработать запрос на открытие окна.")
                return
            window.restore_window()

        restore_timer = QTimer(window)
        restore_timer.timeout.connect(restore_from_launch)
        restore_timer.start(250)
        return app.exec()
    finally:
        lock.unlock()


if __name__ == "__main__":
    sys.exit(main())
