import random

from PyQt6.QtCore import QElapsedTimer, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QStackedWidget, QWidget

from .art import BOOT_ART, HEX_ART
from .dashboard import Dashboard
from .rewards import RewardView
from .widgets import SceneView

FRAME_MS = 50
REWARDS = ("checkmark", "victory")


class ScenePlayer(QObject):
    started = pyqtSignal(str, object)
    finished = pyqtSignal()
    sleep_finished = pyqtSignal()

    def __init__(self, window: QWidget, pages: QStackedWidget, dashboard: Dashboard):
        super().__init__(window)
        self.window = window
        self.pages = pages
        self.dashboard = dashboard
        self.scene: str | None = None
        self.sleep_overlay: SceneView | None = None
        self.scene_page = SceneView()
        self.pages.addWidget(self.scene_page)
        self.clock = QElapsedTimer()
        self.reward = RewardView()
        self.pages.addWidget(self.reward)
        self.scene_timer = QTimer(self)
        self.scene_timer.setInterval(FRAME_MS)
        self.scene_timer.timeout.connect(self.update_scene)

    def start_scene(self, scene: str, message: str) -> None:
        if self.scene is not None:
            return
        self.dashboard.effects.pause()
        self.scene = scene
        self.scene_message = message
        self.scene_step = 0
        combo = self.dashboard.combo
        if scene == "sleep":
            # Use a disposable display-only window to cover the monitor without
            # changing the fullscreen state or geometry of the diary window.
            self.sleep_overlay = SceneView(
                self.window,
                Qt.WindowType.Tool
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.WindowTransparentForInput
                | Qt.WindowType.WindowDoesNotAcceptFocus,
            )
            self.sleep_overlay.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.sleep_overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            screen = self.window.screen()
            self.sleep_overlay.setScreen(screen)
            self.sleep_overlay.setGeometry(screen.geometry())
        else:
            self.window_geometry = self.window.geometry()
            if scene in REWARDS:
                self.reward.begin(combo, scene == "victory")
                self.pages.setCurrentWidget(self.reward)
            else:
                self.pages.setCurrentWidget(self.scene_page)
            self.window.showFullScreen()
        self.clock.start()
        self.started.emit(scene, combo)
        self.update_scene()
        if self.sleep_overlay is not None:
            self.sleep_overlay.show()
        self.scene_timer.start()

    def update_scene(self) -> None:
        if self.scene in REWARDS:
            elapsed = self.clock.elapsed()
            if elapsed >= self.reward.combo.reward_ms(self.reward.final):
                self.finish_scene()
            else:
                self.reward.advance(elapsed)
            return
        if self.scene_step >= 28:
            self.finish_scene()
            return
        if self.scene == "boot":
            lines = BOOT_ART[: min(len(BOOT_ART), self.scene_step // 5 + 1)]
            message = self.scene_message if self.scene_step >= 15 else ""
            width = max(map(len, BOOT_ART))
            lines = tuple(line.center(width) for line in lines)
        else:
            art = HEX_ART
            width = max(map(len, art))
            lines = tuple(
                "".join(
                    random.choice(".:+#X%") if char == "#" and random.random() < 0.1 else char
                    for char in line
                )
                for line in (row.strip().center(width) for row in art)
            )
            message = self.scene_message

        view = self.sleep_overlay if self.sleep_overlay is not None else self.scene_page
        view.art.setText("\n".join(lines))
        view.message.setText(message)
        self.scene_step += 1

    def finish_scene(self, *, force_open: bool = False) -> None:
        if self.scene is None:
            return
        was_sleep = self.scene == "sleep"
        self.scene_timer.stop()
        self.finished.emit()
        self.scene = None
        if self.sleep_overlay is not None:
            self.sleep_overlay.close()
            self.sleep_overlay.deleteLater()
            self.sleep_overlay = None

        if not was_sleep:
            self.pages.setCurrentWidget(self.dashboard)
            self.window.showNormal()
            self.window.setGeometry(self.window_geometry)
        self.dashboard.effects.resume()
        if was_sleep and not force_open:
            self.sleep_finished.emit()
        else:
            self.dashboard.input.setFocus()
