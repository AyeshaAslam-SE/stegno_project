import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def make_image(path, w=128, h=128, fmt="PNG", seed=1, smooth=False):
    rng = np.random.default_rng(seed)
    if smooth:
        x = np.linspace(0, 255, w, dtype=np.uint8)
        arr = np.stack([np.tile(x, (h, 1))] * 3, axis=2)
    else:
        arr = rng.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    Image.fromarray(arr, "RGB").save(path, format=fmt)
    return str(path)


@pytest.fixture
def cover(tmp_path):
    return make_image(tmp_path / "cover.png")


@pytest.fixture
def out(tmp_path):
    return str(tmp_path / "stego.png")


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("STEGNO_HOME", str(tmp_path / "home"))
