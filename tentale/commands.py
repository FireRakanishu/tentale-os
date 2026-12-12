import re
from datetime import date, timedelta
from enum import Enum
from uuid import uuid4

from .models import Task


class Command(Enum):
    SLEEP = "/sleep"
    LOG = "/log"
    UNDO = "/undo"


def parse_input(raw: str, today: date) -> Command | Task:
    raw = raw.strip()
    if not raw:
        raise ValueError("Введи текст задачи.")
    for command in Command:
        if raw.casefold() == command.value:
            return command
    return parse_task(raw, today)


def parse_task(raw: str, today: date) -> Task:
    match = re.fullmatch(r"\+([0-9]+)\s+(.+)", raw)
    if not match:
        if re.fullmatch(r"\+[0-9]+", raw):
            raise ValueError("После +N напиши текст задачи.")
        return Task(uuid4().hex, raw, today)

    offset, text = match.groups()
    try:
        due_date = today + timedelta(days=int(offset))
    except (ValueError, OverflowError) as error:
        raise ValueError("Эта дата выходит за допустимые пределы.") from error
    return Task(uuid4().hex, text, due_date)
