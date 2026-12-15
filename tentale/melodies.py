"""Мелодии терминала и аккорды счётчика для winsound.PlaySound."""

from .combo import Combo

# Пары (частота в Гц, длительность в мс).
SCENE_MELODIES = {
    "boot": (((392, 65), (523, 75), (784, 85), (1047, 135)),),
    "sleep": (
        ((1047, 95), (784, 105), (659, 120), (523, 150), (262, 220)),
        ((988, 95), (784, 105), (587, 120), (392, 150), (196, 220)),
        ((880, 95), (659, 105), (523, 125), (440, 150), (220, 220)),
        ((1047, 95), (880, 105), (698, 120), (523, 150), (349, 220)),
    ),
}

# Восходящее арпеджио, затем возврат через соседние ступени.
MOTIFS = (
    (392, 494, 587, 740, 880, 587, 494, 740, 587, 784),
    (440, 523, 659, 784, 988, 659, 523, 784, 659, 880),
    (349, 440, 523, 659, 784, 523, 440, 659, 523, 698),
)


def reward_variants(combo: Combo, final: bool):
    variants = []
    for motif in MOTIFS:
        score = []
        for i, start in enumerate(combo.beats):
            last = i == combo.count - 1
            length = (820 if final else 510) if last else combo.beats[i + 1] - start
            score.append((motif[i % len(motif)], length))
        variants.append(tuple(score))
    return tuple(variants)
