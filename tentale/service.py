"""Действия с ежедневником. Сначала сохраняем изменения, затем публикуем новое состояние."""

from dataclasses import replace
from datetime import date, datetime
from enum import Enum, auto
from typing import Protocol

from .models import Diary, Task


class DiaryWriter(Protocol):
    def save(self, diary: Diary) -> None: ...


class Completion(Enum):
    TASK = auto()
    DAY = auto()


class DiaryService:
    def __init__(self, store: DiaryWriter, diary: Diary):
        self._store = store
        self._diary = diary
        self._last_completed_id: str | None = None

    @property
    def diary(self) -> Diary:
        return self._diary

    @property
    def can_undo(self) -> bool:
        return self._last_completed_id is not None

    def _commit(self, updated: Diary) -> None:
        self._store.save(updated)
        self._diary = updated

    def add(self, task: Task) -> None:
        self._commit(replace(self.diary, tasks=(*self.diary.tasks, task)))

    def complete(self, task_id: str, now: datetime) -> Completion:
        task = next((item for item in self.diary.tasks if item.id == task_id), None)
        if task is None or task.completed_at is not None:
            raise ValueError("Задача уже закрыта или отсутствует.")
        self._commit(self.diary.change_completion(task_id, now))
        self._last_completed_id = task_id
        if task.due_date <= now.date() and not self.diary.pending_by(now.date()):
            return Completion.DAY
        return Completion.TASK

    def undo(self) -> None:
        if self._last_completed_id is None:
            raise ValueError("В этом сеансе пока нечего отменять.")
        self._commit(self.diary.change_completion(self._last_completed_id, None))
        self._last_completed_id = None

    def toggle_sound(self) -> bool:
        enabled = not self.diary.sound_enabled
        self._commit(replace(self.diary, sound_enabled=enabled))
        return enabled

    def record_boot(self, today: date) -> bool:
        if self.diary.last_boot == today:
            return False
        self._commit(replace(self.diary, last_boot=today))
        return True

    def reminder(self, today: date) -> str | None:
        pending = self.diary.pending_by(today)
        if not pending:
            return None
        return f"Задач до конца дня — {len(pending)}. Следующая — {pending[0].text}"
