import random

from PyQt6.QtCore import QPoint, QRect, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QLabel, QWidget

from .interference import Interference
from .theme import BACKGROUND, TASK_BACKGROUND
from .widgets import TaskItem

GLITCH_LETTERS = {
    letter: replacement
    for letters, replacement in (
        ("AaАа", "@"),
        ("EeЕе", "3"),
        ("Ll", "1"),
        ("OoОо", "0"),
        ("SsСс", "5"),
        ("TtТт", "7"),
        ("IiІі", "|"),
    )
    for letter in letters
}
GLITCH_DURATIONS = {
    "letters": 460,
    "scanline": 760,
    "noise": 520,
    "tear": 480,
    "rgb": 600,
    "wave": 670,
    "mosaic": 540,
    "tint": 730,
    "roll": 620,
    "feedback": 700,
    "drip": 660,
    "shutters": 550,
    "data": 740,
}
GLITCH_COLORS = ("#76ffab", "#40eaff", "#ff67b9", "#c79aff", "#d9ff68")


class GlitchOverlay(QWidget):
    """Рисует один короткий эффект поверх живого интерфейса."""

    def __init__(self, dashboard: QWidget):
        super().__init__(dashboard)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.effect = ""
        self.renderer = None
        self.glyphs = []
        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(lambda _: self.update())
        self.animation.finished.connect(self.stop)
        self.hide()

    def start(self, effect: str, power: int = 0) -> None:
        self.stop()
        dashboard = self.parentWidget()
        self.setGeometry(dashboard.rect())
        if self.width() < 64 or self.height() < 64:
            return
        self.power = power
        accent = QColor(random.choice(GLITCH_COLORS))
        if effect == "letters":
            self.glyphs = self.pick_glyphs()
            if not self.glyphs:
                effect = "noise"
        if effect != "letters":
            self.renderer = Interference(effect, dashboard, accent, power)
        self.effect = effect
        self.animation.setDuration(GLITCH_DURATIONS[effect])
        self.raise_()
        self.show()
        self.animation.start()

    def stop(self) -> None:
        self.animation.stop()
        self.hide()
        self.renderer = None
        self.glyphs = []

    def paintEvent(self, event) -> None:
        t = float(self.animation.currentValue())
        alpha = min(1.0, t * 7, (1.0 - t) * 4)
        with QPainter(self) as painter:
            painter.setOpacity(alpha)
            if self.renderer is not None:
                self.renderer.draw(painter, t)
            for rect, font, changed, background, foreground in self.glyphs:
                painter.setClipRect(rect)
                painter.fillRect(rect, background)
                painter.setFont(font)
                painter.setPen(foreground)
                painter.drawText(
                    rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), changed
                )

    def pick_glyphs(self) -> list[tuple[QRect, QFont, str, QColor, QColor]]:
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

        chosen = random.sample(options, min(len(options), random.randint(3, 7) + self.power // 2))
        return [self.scramble(*item) for item in chosen]

    def scramble(self, label, area, positions):
        dashboard = self.parentWidget()
        letters = list(label.text())
        for index in random.sample(
            positions, k=min(len(positions), random.randint(3, 7) + self.power // 2)
        ):
            letters[index] = GLITCH_LETTERS[letters[index]]
        changed = "".join(letters)
        metrics = label.fontMetrics()
        text_width = max(
            metrics.horizontalAdvance(label.text()), metrics.horizontalAdvance(changed)
        )
        height = min(area.height(), metrics.height() + 2)
        top_left = area.topLeft() + QPoint(0, (area.height() - height) // 2)
        rect = QRect(label.mapTo(dashboard, top_left), area.size())
        rect.setWidth(min(area.width(), text_width + 2))
        rect.setHeight(height)
        background = QColor(
            TASK_BACKGROUND if isinstance(label.parentWidget(), TaskItem) else BACKGROUND
        )
        foreground = QColor(random.choice(GLITCH_COLORS))
        return rect, label.font(), changed, background, foreground
