import random
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

from .chimes import render_wave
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
        self.playing_wave = Event()

    def play_scene(self, scene: str, combo: Combo | None = None) -> Path | None:
        delay = 0
        sample = None
        if scene in ("victory", "checkmark"):
            if not combo or not combo.count:
                return
            variants = reward_variants(combo, scene == "victory")
            delay = combo.beats[0]
            previous = self.last_melodies.get("pendulum")
            take = random.choice([i for i in range(4) if i != previous])
            self.last_melodies["pendulum"] = take
            sample = Path(__file__).with_name("pendulum") / f"{combo.sound_level}-{take}.wav"
        else:
            variants = SCENE_MELODIES[scene]
        previous = self.last_melodies.get(scene)
        choices = [index for index in range(len(variants)) if index != previous]
        index = random.choice(choices) if choices else 0
        self.last_melodies[scene] = index
        if delay:
            self.play(variants[index], delay, sample)
        else:
            self.play(variants[index])
        return sample

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self.cancel()

    def cancel(self) -> None:
        self.stop_event.set()
        if self.playing_wave.is_set():
            try:
                winsound.PlaySound(None, 0)
            except RuntimeError:
                pass

    def play(self, tones: tuple[tuple[int, int], ...], delay_ms: int = 0, sample: Path | None = None) -> None:
        if not self.enabled or self.executor is None:
            return
        self.cancel()
        self.stop_event = Event()
        if delay_ms:
            self.executor.submit(
                self.play_wave, tones, self.stop_event, monotonic() + delay_ms / 1000, sample
            )
        else:
            self.executor.submit(self.play_tones, tones, self.stop_event)

    def play_wave(self, tones, stop_event, deadline, sample=None):
        if stop_event.is_set():
            return
        try:
            data = sample.read_bytes() if sample else render_wave(tones)
        except OSError:
            data = render_wave(tones)
        if stop_event.wait(max(0, deadline - monotonic())):
            return
        self.playing_wave.set()
        try:
            if not stop_event.is_set():
                winsound.PlaySound(data, winsound.SND_MEMORY)
        except RuntimeError:
            self.play_tones(tones, stop_event)
        finally:
            self.playing_wave.clear()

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
