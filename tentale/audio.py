import random
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from .combo import Combo
from .melodies import SCENE_MELODIES, reward_variants

if sys.platform == "win32":
    import winsound


class SystemSounds:
    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.last_melodies: dict[str, int] = {}
        self.executor = (
            ThreadPoolExecutor(max_workers=1, thread_name_prefix="tentale-sfx")
            if sys.platform == "win32"
            else None
        )
        self.stop_event = Event()

    def play_scene(self, scene: str, combo: Combo | None = None) -> None:
        if scene in ("victory", "checkmark"):
            variants = reward_variants(combo or Combo(1), scene == "victory")
        else:
            variants = SCENE_MELODIES[scene]
        previous = self.last_melodies.get(scene)
        choices = [index for index in range(len(variants)) if index != previous]
        index = random.choice(choices) if choices else 0
        self.last_melodies[scene] = index
        self.play(variants[index])

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self.cancel()

    def cancel(self) -> None:
        self.stop_event.set()

    def play(self, tones: tuple[tuple[int, int], ...]) -> None:
        if not self.enabled or self.executor is None:
            return
        self.cancel()
        self.stop_event = Event()
        self.executor.submit(self.play_tones, tones, self.stop_event)

    @staticmethod
    def play_tones(tones: tuple[tuple[int, int], ...], stop_event: Event) -> None:
        for frequency, duration in tones:
            if stop_event.is_set():
                return
            try:
                winsound.Beep(frequency, duration)
            except RuntimeError:
                return

    def close(self) -> None:
        self.cancel()
        if self.executor is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)
