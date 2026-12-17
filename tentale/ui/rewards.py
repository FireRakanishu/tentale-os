"""ASCII-галочка и подписи комбо для обычной задачи и финала дня."""

import random
from bisect import bisect_right

from PyQt6.QtCore import Qt

from ..combo import Combo
from ..envelope import counter_times, envelope, motion
from .matrix import STAMPS
from .widgets import SceneView, plain_label

COMBO_COLORS = ("#61ff8c", "#59f7ff", "#da97ff", "#ff74aa", "#ffdf67")
CHEERS = (
    ("ЕСТЬ ПЕРВАЯ!", "ПОЕХАЛИ!", "ПЛЮС ОДНА!"),
    ("ДАВАЙ, ДАВАЙ!", "ВОТ ЭТО ТЕМП!", "ЕЩЁ ОДНУ?"),
    ("ТЫ В ПОТОКЕ!", "ДАВАЙ ЕЩЁ!", "КАК ПО НОТАМ!"),
    ("ВОТ ЭТО СЕРИЯ!", "ТЫ РАЗОГНАЛСЯ!", "ЕЩЁ, ЕЩЁ!"),
    ("ТЫ СЕГОДНЯ В УДАРЕ!", "СЧЁТЧИК НЕ УСПЕВАЕТ!", "ВОТ ЭТО КОМБО!"),
)
FINISH = ("ВСЁ НА СЕГОДНЯ ГОТОВО!", "ДЕНЬ ЗАКРЫТ. КРАСИВО!", "НА СЕГОДНЯ ВСЁ. ВЫДЫХАЙ.")


class RewardView(SceneView):
    def __init__(self):
        super().__init__()
        self.combo = Combo()
        self.final = False
        self.caption = ""
        self.counter = plain_label("")
        self.counter.setFont(self.art.font())
        self.counter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout().insertWidget(2, self.counter)

    def begin(self, combo: Combo, final: bool):
        self.combo = combo
        self.final = final
        self.frames = ()
        self.times = combo.beats
        phrases = FINISH if final else CHEERS[combo.tier]
        self.caption = random.choice([s for s in phrases if s != self.caption])
        self.art.reset()
        self.hit = -1
        self.advance(0)

    def follow_sample(self, sample):
        try:
            self.frames = envelope(sample)
        except OSError:
            return
        self.times = counter_times(self.combo.beats, self.frames)

    def advance(self, ms: int):
        times = self.times
        hit = bisect_right(times, ms)
        if hit != self.hit:
            self.hit = hit
            color = COMBO_COLORS[Combo(hit).tier]
            self.counter.setText(f"КОМБО ×{hit}" if hit else "[ ... ]")
            self.counter.setStyleSheet(f"QLabel {{ color: {color}; font-weight: bold; }}")
            self.message.setText(self.caption if hit == self.combo.count else " ")
        if self.frames:
            pulse, pan = motion(self.frames, ms - times[0])
        else:
            age = ms - times[hit - 1] if hit else 1000
            pulse, pan = max(0, 1 - age / 120) ** 2, 0.0
        self.art.frame(STAMPS(min(25, max(1, hit))), ms, times[0], max(1, hit), pulse, pan=pan)
