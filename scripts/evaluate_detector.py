"""Measure the RS detector honestly.

Usage:
  python scripts/evaluate_detector.py                 # synthetic images (default)
  python scripts/evaluate_detector.py path/to/photos  # your own PNG/BMP photos

For every image: test it clean, then after hiding random ciphertext at several
fill levels (fraction of the image's LSB capacity). Prints detection rates.
Synthetic images are only a stand-in: re-run on REAL photos for report numbers.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stegno.steganography import lsb_image as lsb  # noqa: E402
from stegno.steganography import steganalysis as sa  # noqa: E402

FILLS = (0.10, 0.25, 0.50, 1.00)


def _blur(a, k):
    for ax in (0, 1):
        pad = [(k, k) if i == ax else (0, 0) for i in range(a.ndim)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax)
        a = (np.take(c, range(2 * k, c.shape[ax]), axis=ax)
             - np.take(c, range(0, c.shape[ax] - 2 * k), axis=ax)) / (2 * k)
    return a


def synthetic(seed, n=512):
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n]
    base = np.stack([x / n * r.uniform(100, 220) + r.uniform(10, 60),
                     y / n * r.uniform(100, 200) + r.uniform(10, 60),
                     (x + y) / (2 * n) * r.uniform(100, 200) + r.uniform(10, 60)], 2)
    tex = _blur(r.normal(0, 1, (n, n, 3)), 4) * r.uniform(10, 40)
    noise = r.normal(0, r.uniform(0.7, 3.0), (n, n, 3))
    return np.clip(np.round(base + tex + noise), 0, 255).astype(np.uint8)


def load_images(folder, count):
    if folder:
        files = sorted(glob.glob(os.path.join(folder, "*.png")) + glob.glob(os.path.join(folder, "*.bmp")))
        return [np.array(Image.open(f).convert("RGB")) for f in files]
    return [synthetic(5000 + i) for i in range(count)]


def stego(arr, fill, rng):
    n = int(lsb.max_ciphertext_bytes(arr) * fill)
    ct = bytes(rng.integers(0, 256, n, dtype=np.uint8))
    return lsb.embed(arr, lsb.build_header(b"s" * 16, b"n" * 12, n), ct, bytes([7]) * 32)


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else None
    imgs = load_images(folder, 40)
    rng = np.random.default_rng(1)
    print(f"Images: {len(imgs)}  ({'your folder' if folder else 'synthetic 512x512'})")
    print(f"Thresholds: possible >= {sa.THRESHOLD_POSSIBLE}, likely >= {sa.THRESHOLD_LIKELY}\n")
    clean = np.array([sa.rs_estimate(a) for a in imgs])
    print(f"{'fill':>6} | {'median est':>10} | {'flagged possible+':>17} | {'flagged likely':>14}")
    print(f"{'clean':>6} | {np.median(clean):10.3f} | {np.mean(clean >= sa.THRESHOLD_POSSIBLE):17.0%} | "
          f"{np.mean(clean >= sa.THRESHOLD_LIKELY):14.0%}   <- false positive rate")
    for f in FILLS:
        e = np.array([sa.rs_estimate(stego(a, f, rng)) for a in imgs])
        print(f"{f:6.0%} | {np.median(e):10.3f} | {np.mean(e >= sa.THRESHOLD_POSSIBLE):17.0%} | "
              f"{np.mean(e >= sa.THRESHOLD_LIKELY):14.0%}")


if __name__ == "__main__":
    main()
