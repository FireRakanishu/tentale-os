"""Локальная галерея. Проверяем каталог только перед показом темы."""

import random
import sys
from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QImageReader, QPixmap

ASSET_DIR = Path(__file__).with_name("dreams")
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def gallery_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "tentale" / "ui" / "dreams"
    return ASSET_DIR


def load_background(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.isEmpty():
        return None
    if max(size.width(), size.height()) > 1600:
        reader.setScaledSize(size.scaled(QSize(1600, 1600), Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    return None if image.isNull() else QPixmap.fromImage(image)


class Gallery:
    def __init__(self, defaults, directory=None):
        self.defaults = {name: ASSET_DIR / f"{name}.png" for name in defaults}
        self.directory = directory or gallery_dir()
        self.seen = set()
        self.previous = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

    def files(self):
        files = {path.name: path for path in self.defaults.values()}
        try:
            for path in self.directory.iterdir():
                if path.suffix.lower() in EXTENSIONS and path.is_file():
                    files[path.name.casefold()] = path
        except OSError:
            pass
        return files

    def draw(self):
        files = self.files()
        self.seen.intersection_update(files)
        for _ in range(2):
            candidates = list(files.keys() - self.seen)
            random.shuffle(candidates)
            candidates.sort(key=lambda key: key == self.previous)
            for key in candidates:
                self.seen.add(key)
                path = files[key]
                name = path.stem.lower() if key in {p.name for p in self.defaults.values()} else key
                image = load_background(path)
                if image is None and name in self.defaults and path != self.defaults[name]:
                    image = load_background(self.defaults[name])
                if image is not None:
                    self.previous = key
                    return name, image
            self.seen.clear()
        return None


def palette(pixmap):
    sample = pixmap.toImage().scaled(
        24, 24, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    colors = [sample.pixelColor(x, y) for x in range(24) for y in range(24)]
    colors = [c for c in colors if c.alpha() > 64] or [QColor("#303048")]
    dark = sum(c.lightnessF() for c in colors) / len(colors) < 0.48
    bins = [0.0] * 24
    for c in colors:
        bins[max(0, c.hue()) // 15] += c.saturationF() * (1 - abs(c.lightnessF() - 0.5))
    hue = bins.index(max(bins)) * 15 + 7 if max(bins) > 1 else 224

    def shade(s, l):
        return QColor.fromHsl(hue, s, l).name()

    paper, ink = (shade(90, 22), shade(145, 239)) if dark else (shade(135, 242), shade(120, 25))
    return dark, paper, ink, shade(153, 64), shade(120, 248)
