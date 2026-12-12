"""Запуск, путь к данным, блокировка файла и возврат уже запущенного окна."""

import logging
import sys
from pathlib import Path

from PyQt6.QtCore import QLockFile, QStandardPaths, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME
from .service import DiaryService
from .storage import DiaryStore
from .ui.window import MarathonApp

logger = logging.getLogger(__name__)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        QMessageBox.critical(None, APP_NAME, f"Не удалось создать папку ежедневника.\n{error}")
        return 1

    restore_request = directory / "restore.request"
    lock = QLockFile(str(directory / "diary.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if lock.error() == QLockFile.LockError.LockFailedError:
            try:
                restore_request.touch()
                return 0
            except OSError:
                message = "Терминал уже запущен. Открой его через панель задач."
        else:
            message = "Не удалось открыть хранилище ежедневника."
        QMessageBox.information(None, APP_NAME, message)
        return 1

    try:
        store = DiaryStore(directory / "diary.json")
        try:
            root = (
                Path(sys.executable).resolve().parent
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parents[1]
            )
            diary = store.load((root, Path.cwd().resolve()))
        except (OSError, ValueError, TypeError, KeyError) as error:
            QMessageBox.critical(None, APP_NAME, f"Не удалось загрузить ежедневник.\n{error}")
            return 1
        window = MarathonApp(DiaryService(store, diary))
        if store.import_warnings:
            window.set_status(" ".join(store.import_warnings))
        window.show()

        def restore_from_launch() -> None:
            try:
                restore_request.unlink()
            except FileNotFoundError:
                return
            except OSError:
                logger.exception("Не удалось обработать запрос на открытие окна.")
                return
            window.restore_window()

        restore_timer = QTimer(window)
        restore_timer.timeout.connect(restore_from_launch)
        restore_timer.start(250)
        return app.exec()
    finally:
        lock.unlock()
