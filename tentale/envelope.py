"""Амплитуда и панорама стереозаписей Pendulum с шагом в 10 мс."""

from functools import lru_cache
from math import sqrt
from pathlib import Path
from struct import unpack_from


@lru_cache(maxsize=24)
def envelope(path: Path):
    # Все 24 встроенных WAV — стерео PCM16 с обычным 44-байтовым заголовком.
    data = path.read_bytes()
    if data[36:40] != b"data" or unpack_from("<HH", data, 20) != (1, 2):
        return ()
    rate = unpack_from("<I", data, 24)[0]
    width = 2 * (rate // 100)
    samples = memoryview(data)[44:].cast("h")
    frames = []
    level = balance = 0.0
    for start in range(0, len(samples), width):
        block = samples[start:start + width]
        left = sqrt(sum(x*x for x in block[::14]))
        right = sqrt(sum(x*x for x in block[1::14]))
        energy = left + right
        # Быстрая атака и более плавное затухание между соседними нотами.
        level += (energy - level) * (0.66 if energy > level else 0.18)
        balance += (right - left - balance) * 0.13
        frames.append((level, balance))
    peak = max((value for value, _ in frames), default=0) or 1
    return tuple((value / peak, pan / peak) for value, pan in frames)


def motion(frames, elapsed):
    index, fraction = divmod(elapsed, 10)
    if not 0 <= index < len(frames) - 1:
        return 0.0, 0.0
    current, following = frames[index:index + 2]
    return tuple(a + (b - a) * fraction / 10 for a, b in zip(current, following))


def counter_times(beats, frames):
    """Сдвигаем шаги счётчика к ближайшим акцентам, сохраняя их порядок."""
    if len(beats) < 2 or not frames:
        return beats
    # На ×2 вторая нота начинается задолго до конца отведённого интервала.
    if len(beats) == 2 and len(frames) > 12:
        second = max(range(12, len(frames)), key=lambda j: frames[j][0] - frames[j-5][0])
        return (beats[0], beats[0] + second * 10)
    times = [beats[0]]
    for i, time in enumerate(beats[1:], 1):
        gap = beats[i] - beats[i - 1]
        radius = min(360, gap * 2 // 5)
        center = (time - beats[0]) // 10
        window = range(max(0, center - radius // 10), min(len(frames), center + radius // 10 + 1))
        if not window or radius < 20:
            times.append(time)
            continue
        def accent(j):
            rise = frames[j][0] - frames[max(0, j - 5)][0]
            return frames[j][0] + max(0, rise) - abs(j - center) * 0.003
        times.append(beats[0] + 10 * max(window, key=accent))
    return tuple(times)
