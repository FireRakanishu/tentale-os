from PyQt6.QtCore import QElapsedTimer, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QStackedWidget, QWidget

from .art import BOOT_ART, HEX_ART
from .dashboard import Dashboard
from .rewards import RewardView
from .widgets import SceneView

FRAME_MS = 30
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
        if scene not in REWARDS:
            view = self.sleep_overlay if self.sleep_overlay is not None else self.scene_page
            view.art.reset()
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
        ms = self.clock.elapsed()
        boot = self.scene == "boot"
        if ms >= (2050 if boot else 1400):
            self.finish_scene()
            return
        view = self.sleep_overlay if self.sleep_overlay is not None else self.scene_page
        view.art.frame(
            BOOT_ART if boot else HEX_ART,
            ms,
            1150 if boot else 740,
            dissolve=0 if boot else max(0, (ms - 1180) / 220),
        )
        view.message.setText(self.scene_message if ms >= (850 if boot else 510) else " ")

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
        if not self.dashboard.goals_tab.isChecked():
            self.dashboard.effects.resume()
        if was_sleep and not force_open:
            self.sleep_finished.emit()
        else:
            self.dashboard.focus_current()
