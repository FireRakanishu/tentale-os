from unittest import TestCase
from unittest.mock import patch

from tentale.audio import SystemSounds
from tentale.melodies import SCENE_MELODIES


class SoundTests(TestCase):
    def test_variants_do_not_repeat_when_possible(self):
        sounds = SystemSounds(enabled=False)
        self.addCleanup(sounds.close)
        with patch.object(sounds, "play") as play:
            for scene, variants in SCENE_MELODIES.items():
                previous = None
                for _ in range(10):
                    sounds.play_scene(scene)
                    tones = play.call_args.args[0]
                    self.assertIn(tones, variants)
                    if len(variants) > 1:
                        self.assertNotEqual(tones, previous)
                    previous = tones

    def test_disabled_sound_never_queues_beeps(self):
        sounds = SystemSounds(enabled=True)
        self.addCleanup(sounds.close)
        with patch.object(sounds, "executor") as worker:
            sounds.set_enabled(False)
            sounds.play_scene("sleep")
            worker.submit.assert_not_called()
