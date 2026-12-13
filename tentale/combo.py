"""Дневная серия вычисляется по журналу. Отдельный счётчик на диске не нужен."""

from dataclasses import dataclass
from datetime import date

from .models import Diary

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

    def reward_ms(self, final: bool) -> int:
        return 1100 + self.tier * 100 + (450 if final else 0)
