"""Цифровые помехи. Снимок окна живёт только на время эффекта."""

import random
from math import pi, sin

from PyQt6.QtCore import QRect
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget


def tinted(source: QPixmap, color: str) -> QPixmap:
    mask = source.toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    layer = QImage(source.size(), QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(QColor(color))
    layer.setAlphaChannel(mask)
    layer.setDevicePixelRatio(source.devicePixelRatio())
    return QPixmap.fromImage(layer)


class Interference:
    def __init__(self, effect: str, dashboard: QWidget, accent: QColor, power: int = 0):
        self.effect = effect
        self.power = power
        self.gain = 1 + power * 0.075
        self.accent = accent
        self.w, self.h = dashboard.width(), dashboard.height()
        self.sign = random.choice((-1, 1))
        self.seed = random.randrange(1 << 30)
        if effect in ("rgb", "tear", "mosaic", "wave", "feedback", "roll", "shutters", "drip"):
            self.frame = dashboard.grab()
        if effect == "rgb":
            self.left = tinted(self.frame, "#ff2988")
            self.right = tinted(self.frame, "#15f5ff")
        if effect == "mosaic":
            self.coarse = self.frame.scaled(max(1, self.w // 7), max(1, self.h // 7))
        if effect == "data":
            self.columns = [
                (
                    x,
                    random.randint(-self.h, self.h),
                    random.randint(150, 440),
                    "".join(random.choices("0137ABCDEF#%/<>", k=random.randint(5, 14))),
                )
                for x in range(3, self.w, 18 - power)
            ]
        if effect == "drip":
            self.runs = [
                (
                    random.randrange(self.w),
                    random.randrange(self.h // 2),
                    random.randint(2, 14),
                    random.randint(30, self.h // 2),
                )
                for _ in range(54 + 5 * power)
            ]
        if effect == "tear":
            self.bands = [
                (
                    random.randrange(self.h),
                    random.randint(7, 42),
                    random.choice((-1, 1)) * random.randint(14, 58),
                )
                for _ in range(13 + power)
            ]

    def draw(self, p: QPainter, t: float) -> None:
        w, h = self.w, self.h
        rng = random.Random(self.seed + int(t * 7))
        ink = QColor(self.accent)
        if self.effect == "rgb":
            shift = round(self.gain * self.sign * (4 + 8 * sin(pi * t) + 3 * sin(7 * pi * t)))
            p.setOpacity(p.opacity() * (0.78 + 0.018 * self.power))
            p.drawPixmap(-shift, -2, self.left)
            p.drawPixmap(shift, 2, self.right)
            for y in range(0, h, 5):
                p.fillRect(0, y, w, 1, QColor(0, 0, 0, 88))
        elif self.effect == "wave":
            # Перекатывающаяся полоса сдвига, как у сбитой синхронизации ЭЛТ.
            center = (1.7 * t - 0.35) * h
            for y in range(0, h, 4):
                strength = max(0.0, 1 - abs(y - center) / (h * 0.48))
                if strength == 0:
                    continue
                dx = round(self.gain * self.sign * strength * (23 * sin(0.065 * y - 22 * t) + 17))
                p.setClipRect(0, y, w, 4)
                p.drawPixmap(dx, 0, self.frame)
                ink.setAlpha(round(strength * 76 * self.gain))
                p.fillRect(0, y, w, 1, ink)
        elif self.effect == "tear":
            for y, height, distance in self.bands:
                dx = round(self.gain * distance * (0.76 + 0.24 * sin(17 * t + y)))
                p.setClipRect(0, y, w, height)
                p.drawPixmap(dx, 0, self.frame)
                ink.setAlpha(25 if distance > 0 else 44)
                p.fillRect(0, y, w, height, ink)
                ink.setAlpha(160)
                p.fillRect(rng.randrange(w // 2), y, rng.randint(40, w), 1, ink)
        elif self.effect == "mosaic":
            for _ in range(20 + 2 * self.power):
                x = rng.randrange(12) * w // 12
                y = rng.randrange(16) * h // 16
                block = QRect(x, y, rng.randint(w // 6, w // 2), rng.randint(14, 80))
                p.setClipRect(block)
                p.drawPixmap(QRect(rng.randrange(-16, 16), 0, w, h), self.coarse)
                ink.setAlpha(rng.randrange(10, 52))
                p.fillRect(block, ink)
        elif self.effect == "noise":
            for _ in range(8 + self.power):
                x, y = rng.randrange(-w // 5, w), rng.randrange(h)
                for _ in range(32):
                    ink.setAlpha(rng.randrange(44, 178))
                    p.fillRect(
                        x + rng.randrange(w // 2),
                        y + rng.randrange(48),
                        rng.randint(2, 56),
                        rng.choice((1, 1, 2, 4)),
                        ink,
                    )
        elif self.effect == "tint":
            pos = (t if self.sign > 0 else 1 - t) * 0.6 + 0.2
            gradient = QLinearGradient(0, 0, w, h)
            for x, color, strength in (
                (0, ink, 0),
                (pos - 0.18, ink, 45),
                (pos - 0.02, ink, 106),
                (pos, QColor("#5f19ff"), 96),
                (pos + 0.17, QColor("#ff208a"), 56),
                (1, ink, 0),
            ):
                tone = QColor(color)
                tone.setAlpha(round(strength * self.gain))
                gradient.setColorAt(x, tone)
            p.fillRect(0, 0, w, h, gradient)
            for y in range(0, h, 12):
                p.fillRect(0, y, w, 2, QColor(12, 4, 33, 54))
        elif self.effect == "scanline":
            center = round((t if self.sign > 0 else 1 - t) * (h + 140)) - 70
            glow = QLinearGradient(0, center - 120, 0, center + 120)
            for pos, alpha in ((0, 0), (0.42, 44), (0.5, 120), (0.54, 53), (1, 0)):
                ink.setAlpha(round(alpha * self.gain))
                glow.setColorAt(pos, ink)
            p.fillRect(0, 0, w, h, glow)
            for y in range(0, h, 4):
                ink.setAlpha(20 + max(0, 70 - abs(center - y)))
                p.fillRect(0, y, w, 1, ink)
            p.fillRect(0, center, w, 2, self.accent)
        elif self.effect == "roll":
            # Имитация потери вертикальной синхронизации, с заворотом кадра.
            edge = round(h * (t if self.sign > 0 else 1 - t))
            p.drawPixmap(0, edge - h, self.frame)
            p.drawPixmap(0, edge, self.frame)
            p.fillRect(0, edge - 8, w, 16, QColor("#020506"))
            for _ in range(60 + 6 * self.power):
                ink.setAlpha(rng.randrange(45, 180))
                p.fillRect(
                    rng.randrange(w), edge + rng.randrange(-8, 8), rng.randint(8, 85), 1, ink
                )
        elif self.effect == "feedback":
            # Повторный захват одного и того же кадра с убывающим масштабом.
            p.setOpacity(p.opacity() * 0.88)
            for i in range(1, 8 + self.power // 2):
                scale = 0.79 ** (i - 0.7 * t)
                dx = round((w - w * scale) * (0.50 + self.sign * 0.19 * sin(pi * t)))
                rect = QRect(dx, round((h - h * scale) * 0.43), round(w * scale), round(h * scale))
                p.drawPixmap(rect, self.frame)
                ink.setAlpha(194 - 16 * i)
                p.setPen(ink)
                p.drawRect(rect)
        elif self.effect == "drip":
            ratio = self.frame.devicePixelRatio()
            for x, y, width, length in self.runs:
                height = round(self.gain * length * sin(t * pi))
                if height < 1:
                    continue
                sample = QRect(
                    round(x * ratio), round(y * ratio), round(width * ratio), round(3 * ratio)
                )
                dst = QRect(x, y, width, height)
                p.drawPixmap(dst, self.frame, sample)
                ink.setAlpha(39)
                p.fillRect(dst, ink)
                ink.setAlpha(165)
                p.fillRect(x, y + height, width, 2, ink)
        elif self.effect == "shutters":
            for i, x in enumerate(range(0, w, 18)):
                offset = round(self.gain * 68 * sin(pi * t) * sin(1.7 * i + 10 * t))
                p.setClipRect(x, 0, 18, h)
                p.drawPixmap(0, offset, self.frame)
                p.drawPixmap(0, offset + (h if offset < 0 else -h), self.frame)
                ink.setAlpha(30 + abs(offset))
                p.fillRect(x, 0, 1, h, ink)
        elif self.effect == "data":
            font = QFont("Consolas")
            font.setPixelSize(13)
            p.setFont(font)
            for x, start, speed, chars in self.columns:
                y = (start + round(t * speed)) % (h + 140)
                for i, char in enumerate(chars):
                    ink.setAlpha(round(220 * (1 - i / len(chars))))
                    p.setPen(QColor("#defff7") if i == 0 else ink)
                    p.drawText(x, y - 14 * i, char)
