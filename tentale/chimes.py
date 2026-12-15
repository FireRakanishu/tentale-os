"""Мягкий стеклянный щипок и короткое стереопослезвучие для winsound."""

from functools import lru_cache
from math import exp, sin, tau
from struct import pack, pack_into

RATE = 24000
CHANNELS = 2
PER_MS = RATE // 1000


@lru_cache(maxsize=48)
def voice(hz: int, final: bool) -> tuple[float, ...]:
    # Высокие обертоны затихают первыми. Основной тон остаётся под следующей нотой.
    n = (770 if final else 460) * PER_MS
    out = []
    for i in range(n):
        t = i / RATE
        a = min(1.0, t / 0.012, (n - 1 - i) / (RATE * 0.078))
        envelope = a * a * (3 - 2 * a)
        phase = tau * hz * t + 0.24 * (1 - exp(-85 * t))
        tone = sin(phase) + 0.23 * sin(phase * 1.003)
        tone += 0.23 * sin(phase * 0.5)
        if final:
            tone += 0.19 * sin(phase * 0.75) + 0.13 * sin(phase * 1.5)
        ring = 0.24 * sin(phase * 2.013) + 0.09 * sin(phase * 3.91)
        out.append(envelope * (tone * exp(-t * (5.2 if final else 8.5)) + ring * exp(-29 * t)))
    return tuple(out)


def render_wave(score) -> bytes:
    frames = sum(ms for _, ms in score) * PER_MS
    left = [0.0] * frames
    right = [0.0] * frames
    start = 0
    for i, (hz, ms) in enumerate(score):
        power = min(i, 10) / 10
        pan = 0.33 * sin(i * 2.4)
        gain = 3220 + power * 770
        l, r = gain * (1 - pan), gain * (1 + pan)
        for j, sample in enumerate(voice(hz, ms == 820), start):
            left[j] += l * sample
            right[j] += r * sample
        start += ms * PER_MS

    # Тихие отражения 3:2 уходят в противоположный канал без новых акцентов.
    data = bytearray(frames * 4)
    early, late = 92 * PER_MS, 138 * PER_MS
    for i in range(frames):
        l, r = left[i], right[i]
        if i >= early:
            l += right[i - early] * 0.095
            r += left[i - early] * 0.045
        if i >= late:
            r += left[i - late] * 0.105
            l += right[i - late] * 0.055
        fade = min(1.0, (frames - 1 - i) / (PER_MS * 65))
        pack_into("<hh", data, i * 4, round(l * fade), round(r * fade))
    return (
        pack(
            "<4sI4s4sIHHIIHH4sI",
            b"RIFF",
            36 + len(data),
            b"WAVE",
            b"fmt ",
            16,
            1,
            CHANNELS,
            RATE,
            RATE * 4,
            4,
            16,
            b"data",
            len(data),
        )
        + data
    )
