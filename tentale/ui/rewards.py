"""ASCII-галочка и подписи комбо для обычной задачи и финала дня."""

import random

from PyQt6.QtCore import Qt

from ..combo import Combo
from .art import CHECKMARK_ART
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
        self.layout().insertWidget(1, self.counter)

    def begin(self, combo: Combo, final: bool):
        self.combo = combo
        self.final = final
        phrases = FINISH if final else CHEERS[combo.tier]
        self.caption = random.choice([s for s in phrases if s != self.caption])
        self.counter.setText(f"КОМБО ×{combo.count}")
        self.counter.setStyleSheet(
            f"QLabel {{ color: {COMBO_COLORS[combo.tier]}; font-weight: bold; }}"
        )
        self.message.setText(self.caption)
        self.advance(0)

    def advance(self, ms: int):
        # На первом и последних кадрах оставляем чистый рисунок.
        shimmer = 0 < ms < self.combo.reward_ms(self.final) - 200
        width = max(map(len, CHECKMARK_ART))
        lines = []
        for row in CHECKMARK_ART:
            line = row.ljust(width)
            if shimmer:
                line = "".join(
                    random.choice(".:+#X%") if char == "#" and random.random() < 0.1 else char
                    for char in line
                )
            lines.append(line)
        self.art.setText("\n".join(lines))
