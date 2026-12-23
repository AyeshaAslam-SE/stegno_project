"""LSB embedding in lossless images (PNG / BMP; JPEG accepted only as an input cover).

Layout inside the image (R,G,B bytes flattened, 1 bit per byte = its LSB):
  bits [0 .. HEADER_BITS)      -> fixed header, written in order
  bits [HEADER_BITS .. end)    -> ciphertext, written at key-chosen random positions

The header is public (it holds the salt and nonce, which are not secret).
"""
import struct

import numpy as np
from PIL import Image, UnidentifiedImageError

from stegno.encryption.aead import NONCE_LEN, SALT_LEN, TAG_LEN
from stegno.steganography.prng import secret_positions
from stegno.utils.errors import (
    CorruptedDataError,
    NoHiddenDataError,
    UnsupportedFormatError,
)

MAGIC = b"STGO"
VERSION = 1
HEADER_LEN = len(MAGIC) + 1 + SALT_LEN + NONCE_LEN + 4  # 37 bytes
HEADER_BITS = HEADER_LEN * 8

LOSSLESS_FORMATS = {"PNG", "BMP"}
COVER_FORMATS = {"PNG", "BMP", "JPEG"}


def load_image(path: str, allowed: set[str]) -> tuple[np.ndarray, dict]:
    """Open an image and return (H x W x 3 uint8 array, info dict)."""
    try:
        img = Image.open(path)
        img.load()
    except (UnidentifiedImageError, OSError, ValueError):
        raise UnsupportedFormatError("This file is not a valid image.") from None
    fmt = img.format or "UNKNOWN"
    if fmt not in allowed:
        if fmt == "JPEG":
            raise UnsupportedFormatError(
                "JPEG is lossy and destroys hidden data. Use the PNG/BMP stego file."
            )
        raise UnsupportedFormatError(
            f"Unsupported format: {fmt}. Allowed: {', '.join(sorted(allowed))}."
        )
    had_alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
    rgb = img.convert("RGB")
    arr = np.array(rgb, dtype=np.uint8)
    info = {
        "format": fmt,
        "width": rgb.width,
        "height": rgb.height,
        "alpha_discarded": had_alpha,
    }
    return arr, info


def total_bits(arr: np.ndarray) -> int:
    return int(arr.size)  # H * W * 3, one hidden bit per colour byte


def max_ciphertext_bytes(arr: np.ndarray) -> int:
    return max(0, (total_bits(arr) - HEADER_BITS) // 8)


def max_message_bytes(arr: np.ndarray) -> int:
    return max(0, max_ciphertext_bytes(arr) - TAG_LEN)


def build_header(salt: bytes, nonce: bytes, ct_len: int) -> bytes:
    return MAGIC + bytes([VERSION]) + salt + nonce + struct.pack(">I", ct_len)


def parse_header(header: bytes) -> tuple[bytes, bytes, int]:
    """Return (salt, nonce, ciphertext_length). Raises if this is not our data."""
    if header[: len(MAGIC)] != MAGIC:
        raise NoHiddenDataError("No hidden data found in this file.")
    if header[len(MAGIC)] != VERSION:
        raise CorruptedDataError("Unknown data version.")
    p = len(MAGIC) + 1
    salt = header[p : p + SALT_LEN]
    nonce = header[p + SALT_LEN : p + SALT_LEN + NONCE_LEN]
    (ct_len,) = struct.unpack(">I", header[-4:])
    return salt, nonce, ct_len


def embed(arr: np.ndarray, header: bytes, ciphertext: bytes, pos_key: bytes) -> np.ndarray:
    """Return a NEW array with header + ciphertext hidden. The input is untouched."""
    flat = arr.reshape(-1).copy()
    one = flat.dtype.type(1)  # works for uint8 (pixels) and uint16 (audio samples)
    head_bits = np.unpackbits(np.frombuffer(header, dtype=np.uint8)).astype(flat.dtype)
    flat[:HEADER_BITS] = (flat[:HEADER_BITS] & ~one) | head_bits

    body_bits = np.unpackbits(np.frombuffer(ciphertext, dtype=np.uint8)).astype(flat.dtype)
    pos = HEADER_BITS + secret_positions(pos_key, flat.size - HEADER_BITS, body_bits.size)
    flat[pos] = (flat[pos] & ~one) | body_bits
    return flat.reshape(arr.shape)


def read_header(arr: np.ndarray) -> bytes:
    flat = arr.reshape(-1)
    if flat.size < HEADER_BITS:
        raise NoHiddenDataError("Image is too small to contain hidden data.")
    return np.packbits(flat[:HEADER_BITS] & 1).tobytes()


def read_body(arr: np.ndarray, pos_key: bytes, ct_len: int) -> bytes:
    flat = arr.reshape(-1)
    pos = HEADER_BITS + secret_positions(pos_key, flat.size - HEADER_BITS, ct_len * 8)
    return np.packbits(flat[pos] & 1).tobytes()
