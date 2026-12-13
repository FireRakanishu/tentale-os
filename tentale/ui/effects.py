"""Два независимых визуальных режима. В каждый момент доступен лишь один слой."""

import random

from PyQt6.QtCore import QEvent, QObject, Qt, QTimer

from ..combo import Combo
from .glitches import GLITCH_DURATIONS, GlitchOverlay
from .weirdcore import DreamOverlay

GLITCHES_BETWEEN_DREAMS = (5, 8)


class ShuffleBag:
    def __init__(self, names):
        self.names = tuple(names)
        self.queue = []
        self.previous = None

    def draw(self) -> str:
        if not self.queue:
            self.queue = list(self.names)
            random.shuffle(self.queue)
            if self.queue[-1] == self.previous:
                self.queue[0], self.queue[-1] = self.queue[-1], self.queue[0]
        self.previous = self.queue.pop()
        return self.previous


class AmbientEffects(QObject):
    def __init__(self, dashboard):
        super().__init__(dashboard)
        self.dashboard = dashboard
        self.glitch = GlitchOverlay(dashboard)
        self.dream = DreamOverlay(dashboard)
        self.glitches = ShuffleBag(GLITCH_DURATIONS)
        self.remaining = random.randint(*GLITCHES_BETWEEN_DREAMS)
        self.combo = Combo()
        self.paused = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.trigger_random)
        dashboard.installEventFilter(self)

    def set_combo(self, combo):
        if self.combo != combo:
            self.combo = combo
            self.schedule()

    def schedule(self):
        if not self.paused and self.dashboard.isVisible():
            delay = random.randint(*self.combo.interval_ms)
            if self.dream.isVisible():
                delay = max(delay, self.combo.dream_ms + 650)
            self.timer.start(delay)

    def trigger_random(self):
        if self.paused or not self.dashboard.isVisible() or self.dashboard.window().isMinimized():
            self.schedule()
            return
        self.stop()
        if self.remaining == 0:
            self.remaining = random.randint(*GLITCHES_BETWEEN_DREAMS)
            self.dream.start(duration_ms=self.combo.dream_ms)
        else:
            self.remaining -= 1
            self.glitch.start(self.glitches.draw(), self.combo.power)
        self.schedule()

    def pause(self):
        self.paused = True
        self.timer.stop()
        self.stop()

    def resume(self):
        self.paused = False
        self.schedule()

    def stop(self):
        self.glitch.stop()
        self.dream.stop()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Hide:
            self.timer.stop()
            self.stop()
        elif event.type() == QEvent.Type.Show:
            self.schedule()
        elif event.type() == QEvent.Type.Resize:
            self.stop()
        return super().eventFilter(watched, event)
