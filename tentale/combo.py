"""Дневная серия вычисляется по журналу. Отдельный счётчик на диске не нужен."""

from dataclasses import dataclass
from datetime import date
from functools import cached_property

from .models import Diary

PENDULUM_MS = (1070, 1350, 1930, 2740, 4140, 6040)
MILESTONES = (1, 3, 5, 8, 10)
MAX_POWER = MILESTONES[-1]
INTERVAL_MS = (2000, 4000)
DREAM_MS = 1000


@dataclass(frozen=True)
class Combo:
    count: int = 0

    @classmethod
    def on(cls, diary: Diary, day: date):
        return cls(
            sum(1 for task in diary.tasks if task.completed_at and task.completed_at.date() == day)
        )

    @property
    def power(self) -> int:
        return min(MAX_POWER, self.count)

    @property
    def tier(self) -> int:
        return max(0, sum(self.count >= n for n in MILESTONES) - 1)

    @property
    def interval_ms(self) -> tuple[int, int]:
        low, high = INTERVAL_MS
        return low - 90 * self.power, high - 175 * self.power

    @property
    def dream_ms(self) -> int:
        return DREAM_MS + self.power * 140

    @property
    def sound_level(self) -> int:
        return min(self.count, len(PENDULUM_MS))

    @cached_property
    def beats(self) -> tuple[int, ...]:
        """Моменты ударов в миллисекундах для звука и ASCII-кадров."""
        if not self.count:
            return ()
        if self.count == 1:
            return (90,)
        # Сжатие интервалов к концу волны. Оставляем время на затухание.
        span = PENDULUM_MS[self.sound_level - 1] - 790
        steps = self.count - 1
        return tuple(390 + round(span * (1.25 - 0.25 * i / steps) * i / steps)
                     for i in range(self.count))

    def reward_ms(self, final: bool) -> int:
        if not self.count:
            return 1450 if final else 1130
        return self.beats[0] + PENDULUM_MS[self.sound_level - 1] + (400 if final else 80)
