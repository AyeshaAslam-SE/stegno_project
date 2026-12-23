"""Password-based authenticated encryption.

Flow:  password --PBKDF2-HMAC-SHA256 (600,000 rounds, random salt)--> master key
       master key --HKDF-Expand--> encryption key  +  position key
       plaintext  --AES-256-GCM (random nonce)-->  ciphertext + 16-byte tag

The GCM tag is the integrity check: if the password is wrong or ANY bit of the
ciphertext/header was changed, decryption fails.
"""
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDFExpand
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from stegno.utils.errors import AuthenticationError

KDF_ITERATIONS = 600_000
SALT_LEN = 16
NONCE_LEN = 12
TAG_LEN = 16


def derive_keys(password: str, salt: bytes) -> tuple[bytes, bytes]:
    """Return (encryption_key, position_key), both 32 bytes."""
    master = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=32, salt=salt, iterations=KDF_ITERATIONS
    ).derive(password.encode("utf-8"))
    enc_key = HKDFExpand(algorithm=hashes.SHA256(), length=32, info=b"stegno-v1-enc").derive(master)
    pos_key = HKDFExpand(algorithm=hashes.SHA256(), length=32, info=b"stegno-v1-pos").derive(master)
    return enc_key, pos_key


def encrypt(plaintext: bytes, enc_key: bytes, nonce: bytes, aad: bytes) -> bytes:
    return AESGCM(enc_key).encrypt(nonce, plaintext, aad)


def decrypt(ciphertext: bytes, enc_key: bytes, nonce: bytes, aad: bytes) -> bytes:
    try:
        return AESGCM(enc_key).decrypt(nonce, ciphertext, aad)
    except InvalidTag:
        raise AuthenticationError(
            "Decryption failed: wrong password, or the file was modified."
        ) from None
