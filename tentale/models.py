from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime


@dataclass(frozen=True)
class Task:
    id: str
    text: str
    due_date: date
    completed_at: datetime | None = None


@dataclass(frozen=True)
class Diary:
    tasks: tuple[Task, ...] = ()
    last_boot: date | None = None
    sound_enabled: bool = True

    def change_completion(self, task_id: str, completed_at: datetime | None) -> Diary:
        return replace(
            self,
            tasks=tuple(
                replace(task, completed_at=completed_at) if task.id == task_id else task
                for task in self.tasks
            ),
        )

    def pending_by(self, day: date) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is None and task.due_date <= day),
            key=lambda task: task.due_date,
        )

    def day_progress(self, day: date) -> tuple[int, int]:
        completed = sum(
            task.completed_at is not None
            and (task.due_date == day or (task.due_date < day and task.completed_at.date() == day))
            for task in self.tasks
        )
        return completed, completed + len(self.pending_by(day))

    def pending(self) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is None),
            key=lambda task: task.due_date,
        )

    def history(self) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is not None),
            key=lambda task: task.completed_at,
            reverse=True,
        )
