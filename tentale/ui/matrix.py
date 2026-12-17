"""Ячейки ASCII-экрана. Рисуем только символы, размер сетки не зависит от DPI."""

import random
from functools import lru_cache

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFontDatabase, QPainter
from PyQt6.QtWidgets import QSizePolicy, QWidget

from .art import COLS, ROWS, checkmark

SYMBOLS = "0123456789ABCDEF|/+#%<>?*:.@"
STAMPS = lru_cache(maxsize=25)(checkmark)


class MatrixView(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(60)
        self.cells = []
        self.lines = ()
        self.level = 0
        self.pulse = 0.0
        self.mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.mono.setPixelSize(21)
        self.mono.setBold(True)

    def text(self):
        return "\n".join(self.lines)

    def reset(self):
        self.seeds = [random.randrange(65536) for _ in range(COLS * ROWS)]
        self.phase = [random.random() * 0.32 for _ in range(COLS)]

    def frame(self, target, ms, reveal_ms, level=0, pulse=0.0, dissolve=0.0, pan=0.0):
        self.level = level
        self.pulse = pulse
        self.pan = pan
        tick = ms // 46
        cells, lines = [], []
        progress = ms / reveal_ms
        for y, row in enumerate(target):
            line = []
            for x, ch in enumerate(row):
                seed = self.seeds[y * COLS + x]
                delay = 0.54 * y / (ROWS - 1) + self.phase[x] + (seed % 100) / 750
                delta = progress - delay
                if delta < 0 or (dissolve > 0 and delay < dissolve):
                    code = (seed + tick * (7 + seed % 17)) % len(SYMBOLS)
                    ch = SYMBOLS[code] if seed % 8 or tick % 3 else " "
                    tone = 1 if delta < -0.07 else 3
                    if delta < -0.07 and (seed + tick) % 4:
                        tone = 0
                elif delta < 0.064 and progress < 1:
                    tone = 5
                    ch = ch if ch != " " else ":"
                else:
                    tone = 2 if ch in ".:=" else 3 if ch in "+/|_" else 4
                line.append(ch)
                if ch != " ":
                    cells.append((x, y, ch, tone))
            lines.append("".join(line))
        self.cells, self.lines = cells, lines
        self.update()

    def paintEvent(self, event):
        if not self.cells:
            return
        power = min(10, self.level) / 10
        extra = max(0, self.level - 10) / (self.level + 2)
        kick = self.pulse
        peak = int(178 + 62 * power + 15 * kick) if self.level else 227
        palette = [
            QColor("#10472b"),
            QColor("#228d50"),
            QColor("#286547"),
            QColor(40, round(peak * 0.74), 95),
            QColor(
                round(57 + 64 * power + 98 * kick + 34 * extra),
                peak,
                round(98 + 62 * power + 83 * kick + 10 * extra),
            ),
            QColor("#d3ffe1"),
        ]
        with QPainter(self) as p:
            side = min(self.width() - 6, self.height() - 6, 760)
            p.translate(self.width() / 2, self.height() / 2)
            p.translate(side * self.pan * 0.045, 0)
            scale = side / 730 * (1 + 0.083 * kick) if self.level else side / 710
            p.scale(scale, scale)
            p.setFont(self.mono)
            for x, y, ch, tone in self.cells:
                rect = QRectF((x - COLS / 2) * 12, (y - ROWS / 2) * 23, 12, 23)
                if tone >= 4 and (kick > 0.1 or power >= 0.5):
                    p.setPen(QColor(48, 255, 124, int(65 * power + 50 * kick)))
                    p.drawText(rect.translated(1.6, 1.4), Qt.AlignmentFlag.AlignCenter, ch)
                p.setPen(palette[tone])
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, ch)
