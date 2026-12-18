import json
import os
import tempfile
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from .models import Diary, Goal, Step, Task


def task_from_json(row: dict) -> Task:
    task_id = row["id"]
    task_text = row["text"]
    completed_at = row["completed_at"]
    if not isinstance(task_id, str) or not task_id:
        raise ValueError("У задачи отсутствует ID.")
    if not isinstance(task_text, str) or not task_text.strip():
        raise ValueError("У задачи отсутствует текст.")
    archived = row.get("archived", False)
    if not isinstance(archived, bool) or (archived and completed_at is not None):
        raise ValueError("Неверный статус задачи.")
    return Task(
        task_id,
        task_text,
        date.fromisoformat(row["due_date"]) if row["due_date"] is not None else None,
        datetime.fromisoformat(completed_at) if completed_at is not None else None,
        archived,
    )


def task_to_json(task: Task) -> dict:
    return {
        "id": task.id,
        "text": task.text,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "archived": task.archived,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


def goal_from_json(row: dict) -> Goal:
    return Goal(
        row["id"], row["title"], row["icon"], row["color"],
        tuple(Step(**step) for step in row["steps"]),
        tuple(row["task_ids"]),
    )


class DiaryStore:
    def __init__(self, path: Path):
        self.path = path
        self.import_warnings: list[str] = []

    def load(self, legacy_dirs: tuple[Path, ...]) -> Diary:
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("version") not in (1, 2, 3):
                raise ValueError("Неподдерживаемый формат ежедневника.")
            tasks = tuple(task_from_json(row) for row in data["tasks"])
            if len({task.id for task in tasks}) != len(tasks):
                raise ValueError("В ежедневнике совпадают ID задач.")
            last_boot = data["last_boot"]
            if not isinstance(data["sound_enabled"], bool):
                raise ValueError("Неверное значение настройки звука.")
            return Diary(
                tasks,
                date.fromisoformat(last_boot) if last_boot is not None else None,
                data["sound_enabled"],
                tuple(goal_from_json(row) for row in data["goals"]) if data["version"] >= 2 else (),
            )
        return self.import_legacy(legacy_dirs)

    def import_legacy(self, directories: tuple[Path, ...]) -> Diary:
        old_tasks = next(
            (root / "tasks_db.txt" for root in directories if (root / "tasks_db.txt").is_file()),
            None,
        )
        if old_tasks is not None:
            directories = (old_tasks.parent,)
        old_config = next(
            (root / "config.json" for root in directories if (root / "config.json").is_file()),
            None,
        )
        tasks: list[Task] = []
        last_boot = None
        if old_tasks is not None:
            skipped = 0
            for line in old_tasks.read_text(encoding="utf-8-sig").split("\n"):
                if not line.strip():
                    continue
                due, separator, task_text = line.partition("|")
                try:
                    if not separator or not task_text.strip():
                        raise ValueError
                    tasks.append(Task(uuid4().hex, task_text.strip(), date.fromisoformat(due)))
                except ValueError:
                    skipped += 1
            if skipped:
                self.import_warnings.append(f"Строк с ошибками в старом файле: {skipped}.")
        if old_config is not None:
            try:
                raw_last_boot = json.loads(old_config.read_text(encoding="utf-8-sig"))["last_boot"]
                last_boot = date.fromisoformat(raw_last_boot)
            except (OSError, ValueError, KeyError, TypeError):
                self.import_warnings.append("Дата старой загрузки не прочиталась.")

        diary = Diary(tuple(tasks), last_boot)
        if old_tasks is not None or old_config is not None:
            self.save(diary)
        return diary

    def save(self, diary: Diary) -> None:
        payload = {
            "version": 3,
            "goals": [asdict(goal) for goal in diary.goals],
            "tasks": [task_to_json(task) for task in diary.tasks],
            "last_boot": diary.last_boot.isoformat() if diary.last_boot else None,
            "sound_enabled": diary.sound_enabled,
        }
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as file:
                temp_path = Path(file.name)
                json.dump(payload, file, ensure_ascii=False, indent=2)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
