from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from uuid import uuid4


@dataclass(frozen=True)
class Task:
    id: str
    text: str
    due_date: date | None
    completed_at: datetime | None = None
    archived: bool = False

    @property
    def date_label(self) -> str:
        if self.archived:
            return "Отпущено"
        return self.due_date.strftime("%d.%m.%y") if self.due_date else "Без срока"


GOAL_COLORS = ("#72f995", "#65dbff", "#c5a1ff", "#ff8db8", "#ffcf70", "#ff9374")


def check_text(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Укажи название.")


@dataclass(frozen=True)
class Step:
    id: str
    text: str
    done: bool = False

    def __post_init__(self):
        check_text(self.id)
        check_text(self.text)
        if not isinstance(self.done, bool):
            raise ValueError("Неверный статус подзадачи.")


@dataclass(frozen=True)
class Goal:
    id: str
    title: str
    icon: str = "[*]"
    color: str = GOAL_COLORS[0]
    steps: tuple[Step, ...] = ()
    task_ids: tuple[str, ...] = ()

    def __post_init__(self):
        check_text(self.id)
        check_text(self.title)
        check_text(self.icon)
        if len(self.icon) > 8 or not self.icon.isascii() or not self.icon.isprintable():
            raise ValueError("Иконка должна содержать от 1 до 8 печатных ASCII-символов.")
        if self.color not in GOAL_COLORS:
            raise ValueError("Неизвестный цвет цели.")
        if len({step.id for step in self.steps}) != len(self.steps):
            raise ValueError("Совпадают ID подзадач.")
        if len(set(self.task_ids)) != len(self.task_ids):
            raise ValueError("Повторная связь с задачей.")

    def add_step(self, text: str) -> Goal:
        step = Step(uuid4().hex, text.strip())
        return replace(self, steps=(*self.steps, step))

    def toggle_step(self, step_id: str) -> Goal:
        return replace(self, steps=tuple(
            replace(step, done=not step.done) if step.id == step_id else step
            for step in self.steps
        ))

    def link(self, task_id: str, enabled: bool) -> Goal:
        if enabled == (task_id in self.task_ids):
            return self
        ids = (*self.task_ids, task_id) if enabled else tuple(
            item for item in self.task_ids if item != task_id
        )
        return replace(self, task_ids=ids)


@dataclass(frozen=True)
class Diary:
    tasks: tuple[Task, ...] = ()
    last_boot: date | None = None
    sound_enabled: bool = True
    goals: tuple[Goal, ...] = ()

    def __post_init__(self):
        if len({goal.id for goal in self.goals}) != len(self.goals):
            raise ValueError("Совпадают ID целей.")
        task_ids = {task.id for task in self.tasks}
        if any(not task_ids.issuperset(goal.task_ids) for goal in self.goals):
            raise ValueError("В цели есть ссылка на отсутствующую задачу.")

    def change_completion(self, task_id: str, completed_at: datetime | None) -> Diary:
        return replace(
            self,
            tasks=tuple(
                replace(task, completed_at=completed_at) if task.id == task_id else task
                for task in self.tasks
            ),
        )

    def pending_by(self, day: date) -> list[Task]:
        return [task for task in self.pending() if task.due_date == day]

    def day_progress(self, day: date) -> tuple[int, int]:
        completed = sum(
            task.completed_at is not None
            and task.due_date == day and not task.archived
            for task in self.tasks
        )
        return completed, completed + len(self.pending_by(day))

    def pending(self) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is None and not task.archived),
            key=lambda task: task.due_date or date.max,
        )

    def history(self) -> list[Task]:
        return sorted(
            (task for task in self.tasks if task.completed_at is not None),
            key=lambda task: task.completed_at,
            reverse=True,
        )
