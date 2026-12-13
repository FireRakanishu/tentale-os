"""Короткие смены оформления без цифровых помех и правок в самом дневнике."""

import random
from dataclasses import dataclass

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

from ..combo import DREAM_MS
from .gallery import Gallery, palette
from .widgets import TaskItem


@dataclass(frozen=True)
class Theme:
    title: str
    question: str
    lines: tuple[str, ...]
    paper: str
    ink: str
    accent: str
    light: str
    radius: int


THEMES = {
    "clocks": Theme(
        "Вчера, 25:61",
        "Который сейчас год?",
        ("Ты уже прожил этот день.", "У всех часов разное вчера.", "Ещё одна минута. Снова."),
        "#fff6db",
        "#211836",
        "#362a68",
        "#fff4cf",
        1,
    ),
    "meadow": Theme(
        "Домой",
        "Помнишь дорогу?",
        ("Дверь всегда была открыта.", "Ты точно здесь жил.", "До дома ещё один сон."),
        "#ffffe6",
        "#19321b",
        "#294733",
        "#fbffdf",
        13,
    ),
    "courtyard": Theme(
        "После школы",
        "Кто остался во дворе?",
        ("Они всё ещё смотрят.", "В этих окнах никто не живёт.", "Тебя уже зовут домой."),
        "#11060d",
        "#ffddd7",
        "#86001c",
        "#fff0db",
        0,
    ),
}


def photo_theme(image):
    dark, paper, ink, accent, light = palette(image)
    if dark:
        title, question, lines = (
            "После полуночи",
            "Кто оставил свет?",
            ("За окном всё ещё вчера.", "Кажется, здесь кто-то был.", "Это окно было тёмным."),
        )
    else:
        title, question, lines = (
            "Как во сне",
            "Ты помнишь это место?",
            (
                "Здесь всегда было лето.",
                "Ты видел это во сне.",
                "Ты был здесь до того, как проснулся.",
            ),
        )
    return Theme(title, question, lines, paper, ink, accent, light, random.choice((0, 3, 12)))


def serif(size: int, italic=False, bold=False) -> QFont:
    font = QFont("Times New Roman")
    font.setStyleHint(QFont.StyleHint.Serif)
    font.setPixelSize(size)
    font.setItalic(italic)
    font.setBold(bold)
    return font


class DreamOverlay(QWidget):
    """Рисует другую версию видимых элементов поверх тех же активных областей."""

    def __init__(self, dashboard):
        super().__init__(dashboard)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.stop)
        self.gallery = Gallery(THEMES)
        self.background = None
        self.name = None
        self.hide()

    def start(self, name=None, duration_ms=DREAM_MS):
        self.stop()
        if name is None:
            selection = self.gallery.draw()
            if selection is None:
                return
            name, image = selection
        else:
            from .gallery import load_background

            image = load_background(self.gallery.defaults[name])
            if image is None:
                return
        self.background = image
        self.name = name
        self.theme = THEMES[name] if name in THEMES else photo_theme(image)
        self.line = random.choice(self.theme.lines)
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.timer.start(duration_ms)

    def stop(self):
        self.timer.stop()
        self.hide()
        self.background = None
        self.name = None

    def bounds(self, widget):
        return QRect(widget.mapTo(self.parentWidget(), QPoint()), widget.size())

    def plate(self, p, rect, fill, alpha=226, outline=None):
        ink = QColor(fill)
        ink.setAlpha(alpha)
        p.setPen(QColor(outline) if outline else Qt.PenStyle.NoPen)
        p.setBrush(ink)
        p.drawRoundedRect(rect.adjusted(0, 0, -1, -1), self.theme.radius, self.theme.radius)

    def write(self, p, rect, text, font, color, centered=False):
        if rect.width() < 1:
            return
        p.setFont(font)
        p.setPen(QColor(color))
        flags = Qt.AlignmentFlag.AlignVCenter
        flags |= Qt.AlignmentFlag.AlignHCenter if centered else Qt.AlignmentFlag.AlignLeft
        shown = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
        p.drawText(rect, int(flags), shown)

    def paintEvent(self, event):
        if self.name is None:
            return
        d, t = self.parentWidget(), self.theme
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.fillRect(self.rect(), QColor(t.paper))
            art = self.background
            top = self.bounds(d.input).top() + 10 if self.name == "courtyard" else 0
            if top:
                p.fillRect(0, 0, self.width(), top, QColor("#070104"))
            scale = max(self.width() / art.width(), (self.height() - top) / art.height())
            w, h = round(art.width() * scale), round(art.height() * scale)
            y = top if top else (self.height() - h) // 2
            p.drawPixmap(QRect((self.width() - w) // 2, y, w, h), art)
            title = self.bounds(d.findChild(QLabel, "title"))
            header = QRect(0, 0, self.width(), title.bottom() + 8)
            self.plate(p, header, t.paper, 196)
            self.write(p, title, t.title, serif(22, True, True), t.ink)
            counter = self.bounds(d.day_counter)
            counter.setWidth(min(counter.width(), 158))
            self.plate(p, counter.adjusted(0, -2, 0, 2), t.accent)
            self.write(p, counter, d.day_counter.text(), serif(12, False, True), t.light, True)
            badge = self.bounds(d.combo_counter)
            self.plate(p, badge.adjusted(0, -2, 0, 2), t.accent)
            self.write(p, badge, d.combo_counter.text(), serif(12, False, True), t.light, True)
            field = self.bounds(d.input)
            self.plate(p, field, t.paper, 187, t.accent)
            self.write(
                p,
                field.adjusted(12, 0, -12, 0),
                d.input.text() or t.question,
                serif(17, True),
                t.ink,
            )
            p.save()
            p.setClipRect(self.bounds(d.scroll.viewport()))
            for label in d.list_widget.findChildren(QLabel):
                if not label.isVisible() or label.visibleRegion().isEmpty():
                    continue
                area = self.bounds(label)
                task = isinstance(label.parentWidget(), TaskItem)
                section = label.objectName() == "section"
                font = serif(13 if section else 15, section, True)
                p.setFont(font)
                area.setWidth(
                    min(area.width(), p.fontMetrics().horizontalAdvance(label.text()) + 20)
                )
                if task:
                    area.adjust(-6, -3, 0, 3)
                else:
                    area.adjust(0, -2, 0, 2)
                self.plate(p, area, t.accent if section else t.paper, 216)
                self.write(
                    p, area.adjusted(7, 0, -5, 0), label.text(), font, t.light if section else t.ink
                )
            p.restore()
            for button in d.findChildren(QPushButton):
                if not button.isVisible() or button.visibleRegion().isEmpty():
                    continue
                p.save()
                if d.list_widget.isAncestorOf(button):
                    p.setClipRect(self.bounds(d.scroll.viewport()))
                box = self.bounds(button)
                self.plate(p, box, t.accent, 235, t.light)
                self.write(
                    p,
                    box.adjusted(2, 0, -2, 0),
                    button.text(),
                    serif(12, False, True),
                    t.light,
                    True,
                )
                p.restore()
            right = (
                self.bounds(d.undo_button).left() - 6 if d.undo_button.isVisible() else self.width()
            )
            footer = QRect(0, self.height() - 36, right, 36)
            self.plate(p, footer, t.paper, 208)
            self.write(
                p, footer.adjusted(6, 0, -6, 0), self.line, serif(18, True, True), t.ink, True
            )
