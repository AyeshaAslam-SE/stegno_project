"""Detection of hidden data (steganalysis).

Two independent checks:

1. SIGNATURE check (exact): does the image start with this tool's hidden-data
   header? It finds every file made by Stegno, at any message size, but it only
   finds OUR tool, and it does not need the password.

2. RS ANALYSIS (statistical, Fridrich et al. 2001): works on any LSB-replacement
   tool. It estimates what fraction of the image's LSB capacity is in use.
   Idea: in a natural image, flipping LSBs makes small-neighbourhood "noise"
   go up more often than down. Hidden random bits already did some flipping,
   so the image reacts differently. We measure that difference.
   Limits: needs enough pixels, and is unreliable for small messages (low fill).
"""
import math
from dataclasses import dataclass

import numpy as np

from stegno.steganography import lsb_image as lsb

GROUP_MASK = (0, 1, 1, 0)
THRESHOLD_LIKELY = 0.30   # estimate at/above this -> "likely hidden data"
THRESHOLD_POSSIBLE = 0.15  # between the two -> "possible"


@dataclass
class AnalysisResult:
    signature_found: bool
    rs_estimate: float      # estimated fraction of LSB capacity used (0..1+), may be noisy
    verdict: str            # "hidden_data_found" | "trailing_data" | "likely" | "possible" | "no_evidence"
    explanation: str
    trailing_bytes: int = 0  # bytes found after the real end of the image file
    kind: str = "image"


def _flip(x: np.ndarray, mode: int) -> np.ndarray:
    return x ^ 1 if mode == 1 else ((x + 1) ^ 1) - 1


def _rs_counts(flat: np.ndarray, mask: tuple) -> dict:
    n = len(mask)
    groups = flat[: (flat.size // n) * n].reshape(-1, n)
    base = np.abs(np.diff(groups, axis=1)).sum(axis=1)
    out = {}
    for name, sign in (("M", 1), ("-M", -1)):
        g = groups.copy()
        for j, m in enumerate(mask):
            if m == 1:
                g[:, j] = _flip(groups[:, j], sign)
        new = np.abs(np.diff(g, axis=1)).sum(axis=1)
        out[name] = (float(np.mean(new > base)), float(np.mean(new < base)))
    return out


def _rs_plane(flat: np.ndarray) -> float:
    a, b = _rs_counts(flat, GROUP_MASK), _rs_counts(flat ^ 1, GROUP_MASK)
    d0, d1 = a["M"][0] - a["M"][1], b["M"][0] - b["M"][1]
    n0, n1 = a["-M"][0] - a["-M"][1], b["-M"][0] - b["-M"][1]
    qa, qb, qc = 2 * (d1 + d0), n0 - n1 - d1 - 3 * d0, d0 - n0
    if abs(qa) < 1e-12:
        z = -qc / qb if qb else 0.0
    else:
        disc = qb * qb - 4 * qa * qc
        if disc < 0:
            return 0.0
        r1 = (-qb + math.sqrt(disc)) / (2 * qa)
        r2 = (-qb - math.sqrt(disc)) / (2 * qa)
        z = r1 if abs(r1) < abs(r2) else r2
    return z / (z - 0.5) if z != 0.5 else 0.0


def rs_estimate(arr: np.ndarray) -> float:
    """Estimated fraction of LSB capacity in use (about 0 for clean images).

    Each colour channel is analysed separately along rows (neighbouring pixels
    are similar, which RS needs); the three estimates are averaged.
    """
    planes = [arr[:, :, c].reshape(-1).astype(np.int64) for c in range(arr.shape[2])]
    return float(np.mean([_rs_plane(p) for p in planes]))


def has_signature(arr: np.ndarray) -> bool:
    try:
        _, _, ct_len = lsb.parse_header(lsb.read_header(arr))
    except Exception:
        return False
    return 16 <= ct_len <= lsb.max_ciphertext_bytes(arr)


def analyze_array(arr: np.ndarray) -> AnalysisResult:
    sig = has_signature(arr)
    est = rs_estimate(arr)
    if sig:
        return AnalysisResult(sig, est, "hidden_data_found",
                              "Stegno hidden-data header found. This is an exact match, not a guess.")
    if est >= THRESHOLD_LIKELY:
        return AnalysisResult(sig, est, "likely",
                              "Statistics match LSB embedding of a large message.")
    if est >= THRESHOLD_POSSIBLE:
        return AnalysisResult(sig, est, "possible",
                              "Weak statistical signs. Natural noise can cause this too.")
    return AnalysisResult(sig, est, "no_evidence",
                          "No evidence found. This does NOT prove the image is clean: "
                          "small messages are statistically invisible to this test.")
