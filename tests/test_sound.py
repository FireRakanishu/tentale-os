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

    def test_wave_has_one_attack_per_hit(self):
        from struct import unpack_from

        from tentale.chimes import RATE, render_wave
        from tentale.combo import Combo
        from tentale.melodies import reward_variants

        for count in (1, 2, 3, 5, 10, 15, 32):
            for final in (False, True):
                combo = Combo(count)
                for score in reward_variants(combo, final):
                    self.assertEqual(len(score), count)
                    data = render_wave(score)
                    self.assertEqual(data[:4], b"RIFF")
                    self.assertEqual(unpack_from("<I", data, 40)[0], len(data) - 44)
                    for i, t in enumerate(combo.beats):
                        start = 44 + (t - combo.beats[0]) * (RATE // 1000) * 4
                        self.assertEqual(sum(ms for _, ms in score[:i]), t - combo.beats[0])
                        self.assertTrue(any(data[start : start + 960]))
                    self.assertEqual(unpack_from("<H", data, 22)[0], 2)
                    self.assertEqual(len(data) - 44, sum(ms for _, ms in score) * RATE // 1000 * 4)
                    self.assertLess(
                        combo.beats[0] + (len(data) - 44) * 250 / RATE, combo.reward_ms(final)
                    )

    def test_cancel_before_first_hit(self):
        from threading import Event
        from unittest.mock import Mock

        from tentale import audio

        sound = SystemSounds(True)
        self.addCleanup(sound.close)
        event = Event()
        event.set()
        driver = Mock(SND_MEMORY=4)
        with patch.object(audio, "winsound", driver, create=True):
            sound.play_wave(((330, 510),), event, 0)
            driver.PlaySound.assert_not_called()
            sound.play_wave(((330, 510),), Event(), 0)
            driver.PlaySound.assert_called_once()

    def test_soft_attack_and_stereo(self):
        from struct import iter_unpack

        from tentale.chimes import RATE, render_wave, voice
        from tentale.combo import Combo
        from tentale.melodies import reward_variants

        for score in reward_variants(Combo(25), True):
            for hz, ms in score:
                self.assertLessEqual(hz, 1050)
                data = voice(hz, ms == 820)
                self.assertLess(max(map(abs, data[: RATE // 250])), 0.55)
                self.assertEqual(data[-1], 0)
            frames = list(iter_unpack("<hh", render_wave(score)[44:]))
            self.assertEqual(frames[-1], (0, 0))
            self.assertTrue(any(l != r for l, r in frames))
            self.assertLess(max(max(abs(l), abs(r)) for l, r in frames), 16000)
