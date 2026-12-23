"""Key-driven choice of embedding positions.

Instead of writing message bits into pixels 0,1,2,... in order, we pick
positions from a secret, key-seeded random order. Without the key an observer
cannot tell WHICH pixels carry bits.

We use AES-CTR as a deterministic random stream and a sparse Fisher-Yates
shuffle, so the result is identical on every machine and library version.
"""
import numpy as np
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def secret_positions(pos_key: bytes, population: int, count: int) -> np.ndarray:
    """Return `count` DISTINCT integers in [0, population), determined by pos_key."""
    if count > population:
        raise ValueError("count cannot exceed population")
    if count == 0:
        return np.empty(0, dtype=np.int64)
    encryptor = Cipher(algorithms.AES(pos_key), modes.CTR(b"\x00" * 16)).encryptor()
    stream = encryptor.update(b"\x00" * (8 * count)) + encryptor.finalize()
    rand = np.frombuffer(stream, dtype="<u8")

    swapped: dict[int, int] = {}
    out = np.empty(count, dtype=np.int64)
    for i in range(count):
        j = i + int(rand[i]) % (population - i)
        value_i = swapped.get(i, i)
        out[i] = swapped.get(j, j)
        swapped[j] = value_i
    return out
