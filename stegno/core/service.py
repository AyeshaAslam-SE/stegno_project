"""The ONE backend API. The GUI and the command line both call these functions.

Supported carriers
  image (PNG/BMP, JPEG as cover only) : keyed LSB hiding in pixel colour values
  wav   (16-bit PCM)                  : keyed LSB hiding in audio samples
  mp3, mp4                            : encrypted block stored where players skip it
                                        (see steganography/media.py for the honest limits)

encode(): validate -> encrypt (AES-GCM) -> hide -> save
decode(): load -> read header -> derive keys -> extract -> decrypt and verify
"""
import math
import os
import tempfile
import time
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
from PIL import Image

from stegno.encryption import aead
from stegno.steganography import lsb_image as lsb
from stegno.steganography import media, steganalysis
from stegno.utils import history
from stegno.utils.errors import (
    CapacityError,
    CorruptedDataError,
    InvalidInputError,
    NoHiddenDataError,
    StegoError,
)

MIN_PASSWORD_LEN = 8
Progress = Optional[Callable[[int, str], None]]
OUT_EXT = {"image": ".png", "wav": ".wav", "mp3": ".mp3", "mp4": ".mp4"}
KIND_NAME = {"image": "Image", "wav": "WAV audio", "mp3": "MP3 audio", "mp4": "MP4 video"}


@dataclass
class CapacityInfo:
    width: int
    height: int
    format: str
    max_message_bytes: int
    alpha_discarded: bool
    kind: str = "image"
    note: str = ""


@dataclass
class EncodeResult:
    output_path: str
    width: int
    height: int
    message_bytes: int
    payload_bytes: int
    capacity_bytes: int
    psnr_db: Optional[float]
    seconds: float
    kind: str = "image"
    detail: str = ""


@dataclass
class DecodeResult:
    message: str
    message_bytes: int
    seconds: float
    kind: str = "image"


def _tick(progress: Progress, pct: int, text: str) -> None:
    if progress:
        progress(pct, text)


def capacity(path: str) -> CapacityInfo:
    kind = media.detect_kind(path)
    if kind == "image":
        arr, info = lsb.load_image(path, lsb.COVER_FORMATS)
        return CapacityInfo(info["width"], info["height"], info["format"], lsb.max_message_bytes(arr),
                            info["alpha_discarded"], "image",
                            "Hidden in the lowest bit of pixel colour values.")
    if kind == "wav":
        samples, params = media.load_wav(path)
        secs = params.nframes / params.framerate if params.framerate else 0
        return CapacityInfo(0, 0, "WAV", lsb.max_message_bytes(samples), False, "wav",
                            f"{secs:.1f} s of audio, {params.nchannels} channel(s). Hidden in the lowest bit of audio samples.")
    label = "MP3" if kind == "mp3" else "MP4"
    return CapacityInfo(0, 0, label, media.MAX_CONTAINER_MESSAGE, False, kind,
                        "Playback stays exactly the same. The encrypted message is stored in a hidden block that "
                        "players skip. It is lost if the file is re-encoded or re-uploaded to a site that converts it.")


def _psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return math.inf if mse == 0 else 10 * math.log10(255.0**2 / mse)


def _save_png_atomic(arr: np.ndarray, out_path: str) -> None:
    """Write to a temp file in the same folder, then rename. No half-written output."""
    media._atomic_write(out_path, lambda tmp: Image.fromarray(arr, "RGB").save(tmp, format="PNG"))


def _check_inputs(message: str, password: str, cover_path: str, output_path: str, kind: str) -> None:
    if not message:
        raise InvalidInputError("The message is empty.")
    if len(password) < MIN_PASSWORD_LEN:
        raise InvalidInputError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    ext = OUT_EXT[kind]
    if not output_path.lower().endswith(ext):
        why = " (lossless format required)" if kind == "image" else ""
        raise InvalidInputError(f"Output file must end with {ext}{why}.")
    if os.path.abspath(output_path) == os.path.abspath(cover_path):
        raise InvalidInputError("Output file must be different from the original file.")


def _encode(cover_path: str, message: str, password: str, output_path: str,
            progress: Progress = None) -> EncodeResult:
    start = time.perf_counter()
    kind = media.detect_kind(cover_path)
    _check_inputs(message, password, cover_path, output_path, kind)
    plain = message.encode("utf-8")
    ct_len = len(plain) + aead.TAG_LEN

    _tick(progress, 5, "Loading " + KIND_NAME[kind].lower())
    width = height = 0
    cover = params = None
    if kind == "image":
        cover, info = lsb.load_image(cover_path, lsb.COVER_FORMATS)
        width, height = info["width"], info["height"]
        limit_bytes = lsb.max_message_bytes(cover)
    elif kind == "wav":
        cover, params = media.load_wav(cover_path)
        limit_bytes = lsb.max_message_bytes(cover)
    else:
        limit_bytes = media.MAX_CONTAINER_MESSAGE
    if len(plain) > limit_bytes:
        what = "this file holds at most" if kind != "image" else "this image holds at most"
        raise CapacityError(f"Message too large: {len(plain)} bytes, but {what} {limit_bytes} bytes. "
                            "Use a bigger file or a shorter message.")

    _tick(progress, 20, "Deriving key (PBKDF2)")
    salt, nonce = os.urandom(aead.SALT_LEN), os.urandom(aead.NONCE_LEN)
    enc_key, pos_key = aead.derive_keys(password, salt)

    _tick(progress, 50, "Encrypting (AES-256-GCM)")
    header = lsb.build_header(salt, nonce, ct_len)
    ciphertext = aead.encrypt(plain, enc_key, nonce, aad=header)

    psnr = None
    if kind == "image":
        _tick(progress, 70, "Hiding bits (LSB)")
        stego = lsb.embed(cover, header, ciphertext, pos_key)
        _tick(progress, 90, "Saving PNG")
        _save_png_atomic(stego, output_path)
        psnr = _psnr(cover, stego)
        detail = f"Image quality: PSNR {psnr:.1f} dB."
    elif kind == "wav":
        _tick(progress, 70, "Hiding bits in audio samples (LSB)")
        stego = lsb.embed(cover, header, ciphertext, pos_key)
        _tick(progress, 90, "Saving WAV")
        media._atomic_write(output_path, lambda tmp: media.save_wav(tmp, stego, params))
        changed = int(np.count_nonzero(stego != cover))
        detail = f"{changed:,} of {cover.size:,} audio samples changed ({changed / cover.size:.3%}), each by at most 1."
    else:
        _tick(progress, 70, "Adding the encrypted block")
        blob = header + ciphertext
        (media.embed_mp4 if kind == "mp4" else media.embed_mp3)(cover_path, output_path, blob)
        detail = (f"Audio/video content is unchanged; an encrypted block of {len(blob):,} bytes was added "
                  "where players skip it.")
    _tick(progress, 100, "Done")
    return EncodeResult(output_path, width, height, len(plain), lsb.HEADER_LEN + ct_len, limit_bytes, psnr,
                        time.perf_counter() - start, kind, detail)


def _extract_payload(path: str, kind: str, password: str, progress: Progress):
    """Return (header, nonce, salt, ciphertext, keys...) pieces after reading the hidden block."""
    if kind == "image":
        _tick(progress, 10, "Loading stego image")
        arr, _ = lsb.load_image(path, lsb.LOSSLESS_FORMATS)
        _tick(progress, 25, "Reading header")
        header = lsb.read_header(arr)
        salt, nonce, ct_len = lsb.parse_header(header)
        if ct_len < aead.TAG_LEN or ct_len > lsb.max_ciphertext_bytes(arr):
            raise CorruptedDataError("Hidden data header is damaged.")
        _tick(progress, 45, "Deriving key (PBKDF2)")
        enc_key, pos_key = aead.derive_keys(password, salt)
        _tick(progress, 70, "Extracting bits")
        return header, nonce, enc_key, lsb.read_body(arr, pos_key, ct_len)
    if kind == "wav":
        _tick(progress, 10, "Loading audio")
        samples, _ = media.load_wav(path)
        _tick(progress, 25, "Reading header")
        header = lsb.read_header(samples)
        salt, nonce, ct_len = lsb.parse_header(header)
        if ct_len < aead.TAG_LEN or ct_len > lsb.max_ciphertext_bytes(samples):
            raise CorruptedDataError("Hidden data header is damaged.")
        _tick(progress, 45, "Deriving key (PBKDF2)")
        enc_key, pos_key = aead.derive_keys(password, salt)
        _tick(progress, 70, "Extracting bits")
        return header, nonce, enc_key, lsb.read_body(samples, pos_key, ct_len)
    _tick(progress, 10, "Looking for the hidden block")
    blob = media.read_mp4(path) if kind == "mp4" else media.read_mp3(path)
    if len(blob) < lsb.HEADER_LEN:
        raise CorruptedDataError("Hidden data header is damaged.")
    header = blob[: lsb.HEADER_LEN]
    salt, nonce, ct_len = lsb.parse_header(header)
    if ct_len < aead.TAG_LEN or len(blob) != lsb.HEADER_LEN + ct_len:
        raise CorruptedDataError("Hidden data header is damaged.")
    _tick(progress, 45, "Deriving key (PBKDF2)")
    enc_key, _ = aead.derive_keys(password, salt)
    return header, nonce, enc_key, blob[lsb.HEADER_LEN:]


def _decode(stego_path: str, password: str, progress: Progress = None) -> DecodeResult:
    start = time.perf_counter()
    if not password:
        raise InvalidInputError("Please enter the password.")
    kind = media.detect_kind(stego_path)
    header, nonce, enc_key, ciphertext = _extract_payload(stego_path, kind, password, progress)
    _tick(progress, 85, "Decrypting and verifying")
    plain = aead.decrypt(ciphertext, enc_key, nonce, aad=header)
    _tick(progress, 100, "Done")
    try:
        text = plain.decode("utf-8")
    except UnicodeDecodeError:
        raise CorruptedDataError("Recovered data is not valid text.") from None
    return DecodeResult(text, len(plain), time.perf_counter() - start, kind)


def _analyze(path: str, progress: Progress):
    kind = media.detect_kind(path)
    _tick(progress, 10, "Loading file")
    if kind == "image":
        ext_is_jpeg = path.lower().endswith((".jpg", ".jpeg"))
        arr, _ = lsb.load_image(path, lsb.COVER_FORMATS if ext_is_jpeg else lsb.LOSSLESS_FORMATS)
        trailing = media.trailing_bytes(path)
        _tick(progress, 40, "Checking signature and running RS analysis")
        if ext_is_jpeg:   # LSB signature and RS are meaningless after JPEG compression
            res = steganalysis.AnalysisResult(False, 0.0, "no_evidence",
                                              "JPEG file: only the appended-data check applies.", 0, "image")
        else:
            res = steganalysis.analyze_array(arr)
        res.trailing_bytes, res.kind = trailing, "image"
        if not res.signature_found and trailing > 0:
            res.verdict = "trailing_data"
            res.explanation = (f"{trailing:,} extra bytes sit after the real end of the image file. "
                               "Hiding data there is a common trick.")
        return res
    _tick(progress, 40, "Looking for the hidden block")
    found, note = False, ""
    try:
        if kind == "wav":
            samples, _ = media.load_wav(path)
            _, _, ct_len = lsb.parse_header(lsb.read_header(samples))
            found = aead.TAG_LEN <= ct_len <= lsb.max_ciphertext_bytes(samples)
        else:
            blob = media.read_mp4(path) if kind == "mp4" else media.read_mp3(path)
            _, _, ct_len = lsb.parse_header(blob[: lsb.HEADER_LEN])
            found = len(blob) == lsb.HEADER_LEN + ct_len
    except (NoHiddenDataError, CorruptedDataError):
        found = False
    if found:
        return steganalysis.AnalysisResult(True, 0.0, "hidden_data_found",
                                           "Stegno hidden-data header found. This is an exact match, not a guess.",
                                           0, kind)
    return steganalysis.AnalysisResult(False, 0.0, "no_evidence",
                                       "No Stegno block found. Other hiding methods in audio/video are not checked.",
                                       0, kind)


# ---- public API: same functions, plus an activity-log entry for every operation ----

def encode(cover_path: str, message: str, password: str, output_path: str,
           progress: Progress = None) -> EncodeResult:
    try:
        r = _encode(cover_path, message, password, output_path, progress)
    except StegoError as err:
        history.log_event("encode", "failed", cover_path, type(err).__name__)
        raise
    size = f"{r.width}x{r.height}, " if r.width else ""
    q = f", PSNR {r.psnr_db:.1f} dB" if r.psnr_db is not None else f", {r.kind}"
    history.log_event("encode", "ok", output_path, f"{size}{r.message_bytes} B{q}",
                      history.sha256_file(output_path))
    return r


def decode(stego_path: str, password: str, progress: Progress = None) -> DecodeResult:
    try:
        r = _decode(stego_path, password, progress)
    except StegoError as err:
        history.log_event("decode", "failed", stego_path, type(err).__name__)
        raise
    history.log_event("decode", "ok", stego_path, f"{r.message_bytes} B recovered")
    return r


def analyze(path: str, progress: Progress = None):
    try:
        result = _analyze(path, progress)
    except StegoError as err:
        history.log_event("analyze", "failed", path, type(err).__name__)
        raise
    history.log_event("analyze", "ok", path, f"{result.verdict}, RS estimate {result.rs_estimate:.2f}")
    _tick(progress, 100, "Done")
    return result
