import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from tentale.audio import SystemSounds
from tentale.combo import Combo


class PendulumTests(unittest.TestCase):
    def test_recordings_fit_scene(self):
        for count in (1, 2, 3, 4, 5, 6, 7, 10, 25, 100):
            combo = Combo(count)
            self.assertEqual(combo.sound_level, min(count, 6))
            for take in range(4):
                path = Path(__file__).parents[1] / "tentale" / "pendulum" / f"{combo.sound_level}-{take}.wav"
                with wave.open(str(path)) as clip:
                    self.assertEqual(clip.getnchannels(), 2)
                    end = combo.beats[0] + 1000 * clip.getnframes() / clip.getframerate()
                    self.assertLess(combo.beats[-1], end)
                    self.assertLess(end, combo.reward_ms(False))

    def test_checkmark_and_victory_share_rotation(self):
        sounds = SystemSounds(True)
        self.addCleanup(sounds.close)
        previous = None
        with patch.object(sounds, "play") as play:
            for scene in ("checkmark", "victory") * 12:
                sounds.play_scene(scene, Combo(8))
                _, delay, sample = play.call_args.args
                self.assertEqual(delay, Combo(8).beats[0])
                self.assertTrue(sample.is_file())
                self.assertNotEqual(previous, sample)
                previous = sample
