"""Audio and video carriers, plus trailing-data detection.

WAV (16-bit PCM)  -> real LSB hiding in the audio samples (same method as images).
MP4 / MP3         -> container-level hiding: the encrypted block is added in a place that
                     players skip (an extra MP4 'uuid' box, or an ID3 'PRIV' frame in an MP3). Playback is unchanged and the content is AES-256-GCM encrypted,
                     but this is NOT statistical hiding: it is lost if the file is re-encoded,
                     and the block is easy to find structurally (the signature check finds it).
"""
import os
import shutil
import struct
import tempfile
import wave
from pathlib import Path

import numpy as np

from stegno.utils.errors import NoHiddenDataError, UnsupportedFormatError

IMAGE_EXTS = {".png", ".bmp", ".jpg", ".jpeg"}
MP4_EXTS = {".mp4", ".m4v"}
STEGNO_UUID = bytes.fromhex("5c0e6b1f4d2a4e7f9a3b8d2c1e6f0a47")
MAX_CONTAINER_MESSAGE = 10 * 1024 * 1024


def _head(path: str, n: int = 16) -> bytes:
    with open(path, "rb") as f:
        return f.read(n)


def detect_kind(path: str) -> str:
    """Return 'image', 'wav', 'mp3' or 'mp4'. Looks at the extension AND the file's first bytes."""
    ext = Path(path).suffix.lower()
    try:
        head = _head(path)
    except OSError:
        raise UnsupportedFormatError("This file cannot be opened.") from None
    if ext in IMAGE_EXTS:
        return "image"
    if ext == ".wav":
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            raise UnsupportedFormatError("This file is not a valid WAV audio file.")
        return "wav"
    if ext == ".mp3":
        if not (head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)):
            raise UnsupportedFormatError("This file is not a valid MP3 audio file.")
        return "mp3"
    if ext in MP4_EXTS:
        if head[4:8] != b"ftyp":
            raise UnsupportedFormatError("This file is not a valid MP4 video file.")
        return "mp4"
    raise UnsupportedFormatError(
        "Unsupported file type. Supported: PNG, BMP, JPEG (cover only), WAV, MP3, MP4."
    )


# ---------------- WAV ----------------
def load_wav(path: str):
    """Return (samples as little-endian uint16 array, wave params). 16-bit PCM only."""
    try:
        with wave.open(path, "rb") as w:
            params = w.getparams()
            if params.sampwidth != 2:
                raise UnsupportedFormatError("Only 16-bit PCM WAV files are supported.")
            raw = w.readframes(params.nframes)
    except (wave.Error, EOFError):
        raise UnsupportedFormatError("Only uncompressed 16-bit PCM WAV files are supported.") from None
    return np.frombuffer(raw, dtype="<u2").copy(), params


def save_wav(path: str, samples: np.ndarray, params) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(params.nchannels)
        w.setsampwidth(params.sampwidth)
        w.setframerate(params.framerate)
        w.writeframes(samples.astype("<u2").tobytes())


# ---------------- generic copy helpers ----------------
def _atomic_write(out_path: str, writer) -> None:
    folder = os.path.dirname(os.path.abspath(out_path))
    fd, tmp = tempfile.mkstemp(suffix=Path(out_path).suffix, dir=folder)
    os.close(fd)
    try:
        writer(tmp)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, out_path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def _copy_range(fin, fout, start: int, length: int) -> None:
    fin.seek(start)
    left = length
    while left > 0:
        chunk = fin.read(min(1 << 20, left))
        if not chunk:
            break
        fout.write(chunk)
        left -= len(chunk)


# ---------------- MP4 ('uuid' box) ----------------
def _mp4_boxes(f, size: int):
    """Yield (offset, box_size, type, header_len) for top-level boxes."""
    off = 0
    while off + 8 <= size:
        f.seek(off)
        hdr = f.read(8)
        if len(hdr) < 8:
            return
        box_size, typ = struct.unpack(">I4s", hdr)
        hlen = 8
        if box_size == 1:
            big = f.read(8)
            if len(big) < 8:
                return
            box_size, hlen = struct.unpack(">Q", big)[0], 16
        elif box_size == 0:
            box_size = size - off
        if box_size < hlen:
            return
        yield off, box_size, typ, hlen
        off += box_size


def _find_mp4_block(path: str):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        for off, bsize, typ, hlen in _mp4_boxes(f, size):
            if typ == b"uuid":
                f.seek(off + hlen)
                if f.read(16) == STEGNO_UUID:
                    return off, bsize, hlen
    return None


def embed_mp4(src: str, dst: str, blob: bytes) -> None:
    old = _find_mp4_block(src)
    size = os.path.getsize(src)

    def write(tmp):
        with open(src, "rb") as fin, open(tmp, "wb") as fout:
            if old:                                   # replace an earlier Stegno block
                _copy_range(fin, fout, 0, old[0])
                _copy_range(fin, fout, old[0] + old[1], size - old[0] - old[1])
            else:
                _copy_range(fin, fout, 0, size)
            total = 8 + 16 + len(blob)
            fout.write(struct.pack(">I4s", total, b"uuid") + STEGNO_UUID + blob)
    _atomic_write(dst, write)


def read_mp4(path: str) -> bytes:
    found = _find_mp4_block(path)
    if not found:
        raise NoHiddenDataError("No hidden data found in this file.")
    off, bsize, hlen = found
    with open(path, "rb") as f:
        f.seek(off + hlen + 16)
        return f.read(bsize - hlen - 16)


# ---------------- MP3 (ID3v2 PRIV frame) ----------------
ID3_OWNER = b"stegno\x00"


def _ss_dec(b: bytes) -> int:
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def _ss_enc(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def _id3_read(path: str):
    """Return None (no ID3v2 tag) or (major, flags, tag_size, body)."""
    with open(path, "rb") as f:
        h = f.read(10)
        if len(h) < 10 or h[:3] != b"ID3":
            return None
        size = _ss_dec(h[6:10])
        return h[3], h[5], size, f.read(size)


def _id3_frames(body: bytes, major: int):
    """Yield (frame_bytes, frame_id, frame_data) for ID3v2.3 / v2.4 frames."""
    off = 0
    while off + 10 <= len(body):
        fid = body[off:off + 4]
        if fid[0] == 0:           # padding
            return
        raw = body[off + 4:off + 8]
        fsize = _ss_dec(raw) if major == 4 else int.from_bytes(raw, "big")
        if off + 10 + fsize > len(body):
            return
        yield body[off:off + 10 + fsize], fid, body[off + 10:off + 10 + fsize]
        off += 10 + fsize


def embed_mp3(src: str, dst: str, blob: bytes) -> None:
    tag = _id3_read(src)
    data = ID3_OWNER + blob
    if tag is None:
        major, flags, kept, audio_start = 3, 0, b"", 0
    else:
        major, flags, size, body = tag
        if major not in (3, 4) or flags & 0xDF:      # unsynchronisation, extended header, footer, v2.2
            raise UnsupportedFormatError("This MP3 uses an ID3 tag type that is not supported.")
        kept = b"".join(fb for fb, fid, fd in _id3_frames(body, major)
                        if not (fid == b"PRIV" and fd.startswith(ID3_OWNER)))
        audio_start = 10 + size
    fsize = _ss_enc(len(data)) if major == 4 else len(data).to_bytes(4, "big")
    frame = b"PRIV" + fsize + b"\x00\x00" + data
    body = frame + kept
    header = b"ID3" + bytes([major, 0, flags]) + _ss_enc(len(body))
    total = os.path.getsize(src)

    def write(tmp):
        with open(src, "rb") as fin, open(tmp, "wb") as fout:
            fout.write(header + body)
            _copy_range(fin, fout, audio_start, total - audio_start)
    _atomic_write(dst, write)


def read_mp3(path: str) -> bytes:
    tag = _id3_read(path)
    if tag is not None and tag[0] in (3, 4):
        for _, fid, fd in _id3_frames(tag[3], tag[0]):
            if fid == b"PRIV" and fd.startswith(ID3_OWNER):
                return fd[len(ID3_OWNER):]
    raise NoHiddenDataError("No hidden data found in this file.")


# ---------------- data appended after the end of an image ----------------
def trailing_bytes(path: str) -> int:
    """Bytes that sit after the real end of a PNG / JPEG / BMP (a classic hiding trick)."""
    ext = Path(path).suffix.lower()
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        data = f.read()
    if ext == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n":
        off = 8
        while off + 12 <= len(data):
            length, typ = struct.unpack(">I4s", data[off:off + 8])
            end = off + 12 + length
            if typ == b"IEND":
                return max(0, size - end)
            off = end
        return 0
    if ext in (".jpg", ".jpeg") and data[:2] == b"\xff\xd8":
        i = data.rfind(b"\xff\xd9")
        return max(0, size - (i + 2)) if i != -1 else 0
    if ext == ".bmp" and data[:2] == b"BM" and len(data) >= 6:
        declared = struct.unpack("<I", data[2:6])[0]
        return max(0, size - declared) if declared else 0
    return 0
