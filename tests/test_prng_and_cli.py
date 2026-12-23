import subprocess
import sys
from pathlib import Path

import numpy as np

from stegno.steganography.prng import secret_positions

ROOT = Path(__file__).resolve().parent.parent
K1, K2 = b"\x01" * 32, b"\x02" * 32


def test_positions_distinct_in_range_deterministic():
    a = secret_positions(K1, 10_000, 5_000)
    assert len(set(a.tolist())) == 5_000
    assert a.min() >= 0 and a.max() < 10_000
    assert np.array_equal(a, secret_positions(K1, 10_000, 5_000))


def test_positions_depend_on_key():
    assert not np.array_equal(secret_positions(K1, 10_000, 100), secret_positions(K2, 10_000, 100))


def test_can_pick_every_position():
    a = secret_positions(K1, 500, 500)
    assert sorted(a.tolist()) == list(range(500))


def _run(*args):
    return subprocess.run([sys.executable, "-m", "stegno", *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_cli_roundtrip_and_wrong_password(cover, out):
    r = _run("encode", "--cover", cover, "--out", out,
             "--message", "cli secret", "--password", "correct horse battery")
    assert r.returncode == 0, r.stderr
    r = _run("decode", "--stego", out, "--password", "correct horse battery")
    assert r.returncode == 0 and "cli secret" in r.stdout
    r = _run("decode", "--stego", out, "--password", "totally wrong pw")
    assert r.returncode == 1 and "wrong password" in r.stderr.lower()
