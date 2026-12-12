import random

from PyQt6.QtCore import QEvent, QPoint, QRect, Qt, QTimer, QVariantAnimation
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPalette, QPixmap
from PyQt6.QtWidgets import QLabel, QWidget

from .theme import BACKGROUND, TASK_BACKGROUND
from .widgets import TaskItem

INTERVAL_MS = (5_000, 10_000)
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
GLITCH_DURATIONS = {"letters": 280, "scanline": 620, "noise": 440, "tint": 740, "tear": 320}
GLITCH_COLORS = ("#85f6b6", "#70dcec", "#d18fbf", "#e7b76b")


class GlitchOverlay(QWidget):
    def __init__(self, dashboard: QWidget):
        super().__init__(dashboard)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.enabled = True
        self.effect = ""
        self.snapshot = QPixmap()
        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.valueChanged.connect(lambda _: self.update())
        self.animation.finished.connect(self.stop)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.trigger_random)
        self.schedule()
        dashboard.installEventFilter(self)
        self.hide()

    def schedule(self) -> None:
        self.timer.start(random.randint(*INTERVAL_MS))

    def trigger_random(self) -> None:
        self.schedule()
        dashboard = self.parentWidget()
        if not dashboard.isVisible() or dashboard.window().isMinimized() or not self.enabled:
            return
        effects = [effect for effect in GLITCH_DURATIONS if effect != self.effect]
        self.start(random.choice(effects or list(GLITCH_DURATIONS)))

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
                    x + random.randrange(width),
                    y + random.randrange(height),
                    random.randint(2, 34),
                    random.randint(1, 5),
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
            painter.drawText(
                rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), changed
            )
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
                    region.left(),
                    region.top() + (index + 1) * region.height() // 4,
                    region.width(),
                    4 + index * 3,
                )
                painter.setClipRect(stripe, Qt.ClipOperation.ReplaceClip)
                painter.setOpacity(alpha * 0.8)
                painter.drawPixmap(region.topLeft() + QPoint(offset, 0), self.snapshot)
                color.setAlpha(92)
                painter.fillRect(stripe, color)
