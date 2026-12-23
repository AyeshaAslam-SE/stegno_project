"""WAV (real LSB) and MP3/MP4 (container block) carriers, trailing-data detection, passwords."""
import struct
import wave

import numpy as np
import pytest
from PIL import Image

from stegno.core import service
from stegno.steganography import media
from stegno.utils import passwords
from stegno.utils.errors import (
    AuthenticationError,
    CapacityError,
    InvalidInputError,
    NoHiddenDataError,
    UnsupportedFormatError,
)
from tests.conftest import make_image

PW = "correct horse battery"


def make_wav(path, seconds=1.0, rate=8000, channels=1):
    t = np.arange(int(seconds * rate))
    tone = (12000 * np.sin(2 * np.pi * 440 * t / rate)).astype("<i2")
    data = np.repeat(tone[:, None], channels, axis=1).reshape(-1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(data.tobytes())
    return str(path)


def make_mp4(path):
    ftyp = struct.pack(">I4s", 24, b"ftyp") + b"isom" + struct.pack(">I", 512) + b"isomiso2"
    moov = struct.pack(">I4s", 16, b"moov") + b"\x00" * 8
    mdat = struct.pack(">I4s", 8 + 5000, b"mdat") + bytes(range(256)) * 19 + b"\x01" * 136
    open(path, "wb").write(ftyp + moov + mdat)
    return str(path)


def make_mp3(path):
    open(path, "wb").write(b"ID3\x03\x00\x00\x00\x00\x00\x00" + (b"\xff\xfb\x90\x00" + b"\x55" * 413) * 20)
    return str(path)


# ---------- WAV ----------
def test_wav_roundtrip_and_tiny_change(tmp_path):
    c, o = make_wav(tmp_path / "a.wav"), str(tmp_path / "s.wav")
    r = service.encode(c, "hello audio", PW, o)
    assert r.kind == "wav" and service.decode(o, PW).message == "hello audio"
    a, _ = media.load_wav(c); b, _ = media.load_wav(o)
    assert a.shape == b.shape and np.abs(a.astype(int) - b.astype(int)).max() <= 1


def test_wav_stereo_unicode_and_params_kept(tmp_path):
    c, o = make_wav(tmp_path / "a.wav", channels=2), str(tmp_path / "s.wav")
    service.encode(c, "راز - secret", PW, o)
    assert service.decode(o, PW).message == "راز - secret"
    with wave.open(c) as x, wave.open(o) as y:
        assert x.getparams() == y.getparams()


def test_wav_wrong_password_clean_file_and_capacity(tmp_path):
    c, o = make_wav(tmp_path / "a.wav", seconds=0.5), str(tmp_path / "s.wav")
    service.encode(c, "secret", PW, o)
    with pytest.raises(AuthenticationError):
        service.decode(o, "wrong password!!")
    with pytest.raises(NoHiddenDataError):
        service.decode(c, PW)
    cap = service.capacity(c).max_message_bytes
    with pytest.raises(CapacityError):
        service.encode(c, "x" * (cap + 1), PW, o)
    service.encode(c, "x" * cap, PW, o)
    assert service.decode(o, PW).message == "x" * cap


def test_wav_tampering_detected(tmp_path):
    c, o = make_wav(tmp_path / "a.wav"), str(tmp_path / "s.wav")
    service.encode(c, "secret", PW, o)
    s, p = media.load_wav(o)
    s[400:] ^= 1                                   # flip every body LSB
    media.save_wav(o, s, p)
    with pytest.raises(AuthenticationError):
        service.decode(o, PW)


def test_wav_not_pcm16_rejected(tmp_path):
    p = tmp_path / "b.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(1); w.setframerate(8000); w.writeframes(b"\x80" * 4000)
    with pytest.raises(UnsupportedFormatError):
        service.encode(str(p), "hi", PW, str(tmp_path / "o.wav"))


# ---------- MP4 / MP3 ----------
@pytest.mark.parametrize("maker,ext,kind", [(make_mp4, "mp4", "mp4"), (make_mp3, "mp3", "mp3")])
def test_container_roundtrip_original_bytes_untouched(tmp_path, maker, ext, kind):
    c, o = maker(tmp_path / f"a.{ext}"), str(tmp_path / f"s.{ext}")
    r = service.encode(c, "hidden in media", PW, o)
    assert r.kind == kind
    orig, new = open(c, "rb").read(), open(o, "rb").read()
    audio = orig if kind == "mp4" else orig[10:]                # mp3: skip the (empty) original ID3 header
    assert (new.startswith(orig) if kind == "mp4" else new.endswith(audio)) and len(new) > len(orig)
    assert service.decode(o, PW).message == "hidden in media"
    with pytest.raises(AuthenticationError):
        service.decode(o, "wrong password!!")
    with pytest.raises(NoHiddenDataError):
        service.decode(c, PW)


@pytest.mark.parametrize("maker,ext", [(make_mp4, "mp4"), (make_mp3, "mp3")])
def test_container_reembed_replaces_old_block(tmp_path, maker, ext):
    c = maker(tmp_path / f"a.{ext}")
    o1, o2 = str(tmp_path / f"s1.{ext}"), str(tmp_path / f"s2.{ext}")
    service.encode(c, "first", PW, o1)
    service.encode(o1, "second message", PW, o2)
    assert service.decode(o2, PW).message == "second message"
    assert len(open(o2, "rb").read()) < len(open(o1, "rb").read()) + 100   # no pile-up of blocks
    marker = b"stegno\x00" if ext == "mp3" else media.STEGNO_UUID
    assert open(o2, "rb").read().count(marker) == 1


@pytest.mark.parametrize("maker,ext", [(make_mp4, "mp4"), (make_mp3, "mp3")])
def test_container_tampering_detected(tmp_path, maker, ext):
    c, o = maker(tmp_path / f"a.{ext}"), str(tmp_path / f"s.{ext}")
    service.encode(c, "secret", PW, o)
    raw = bytearray(open(o, "rb").read())
    idx = raw.find(b"STGO") + 50                      # inside the encrypted body
    raw[idx] ^= 0xFF
    open(o, "wb").write(bytes(raw))
    with pytest.raises(AuthenticationError):
        service.decode(o, PW)


def test_mp3_without_tag_and_with_existing_tag_keeps_it(tmp_path):
    audio = (b"\xff\xfb\x90\x00" + b"\x55" * 413) * 10
    plain = tmp_path / "plain.mp3"; plain.write_bytes(audio)
    o = str(tmp_path / "s1.mp3")
    service.encode(str(plain), "no tag", PW, o)
    assert service.decode(o, PW).message == "no tag" and open(o, "rb").read().endswith(audio)
    title = b"TIT2" + (6).to_bytes(4, "big") + b"\x00\x00" + b"\x00Hello"
    tagged = tmp_path / "tagged.mp3"
    tagged.write_bytes(b"ID3\x03\x00\x00" + media._ss_enc(len(title)) + title + audio)
    o2 = str(tmp_path / "s2.mp3")
    service.encode(str(tagged), "with tag", PW, o2)
    raw = open(o2, "rb").read()
    assert service.decode(o2, PW).message == "with tag"
    assert title in raw and raw.endswith(audio)                # old title frame and audio kept


def test_media_validation_errors(tmp_path):
    fake = tmp_path / "x.mp4"; fake.write_text("not a video")
    with pytest.raises(UnsupportedFormatError):
        service.encode(str(fake), "hi", PW, str(tmp_path / "o.mp4"))
    avi = tmp_path / "x.avi"; avi.write_bytes(b"RIFF....AVI ")
    with pytest.raises(UnsupportedFormatError):
        service.capacity(str(avi))
    c = make_mp4(tmp_path / "a.mp4")
    with pytest.raises(InvalidInputError):
        service.encode(c, "hi", PW, str(tmp_path / "o.mkv"))
    with pytest.raises(InvalidInputError):
        service.encode(c, "hi", PW, c)


def test_analyze_finds_media_blocks(tmp_path):
    for maker, ext in ((make_mp4, "mp4"), (make_mp3, "mp3"), (make_wav, "wav")):
        c, o = maker(tmp_path / f"a.{ext}"), str(tmp_path / f"s.{ext}")
        assert not service.analyze(c).signature_found
        service.encode(c, "x", PW, o)
        assert service.analyze(o).verdict == "hidden_data_found"


# ---------- appended data after image end ----------
def test_trailing_data_detected_in_png_jpeg_bmp(tmp_path):
    for fmt, ext in (("PNG", "png"), ("JPEG", "jpg"), ("BMP", "bmp")):
        p = make_image(tmp_path / f"c.{ext}", fmt=fmt)
        assert service.analyze(p).trailing_bytes == 0
        open(p, "ab").write(b"SECRET-DATA-APPENDED" * 5)
        r = service.analyze(p)
        assert r.trailing_bytes == 100 and r.verdict == "trailing_data"


def test_stegno_png_has_no_trailing_data(tmp_path):
    c, o = make_image(tmp_path / "c.png"), str(tmp_path / "s.png")
    service.encode(c, "msg", PW, o)
    r = service.analyze(o)
    assert r.trailing_bytes == 0 and r.verdict == "hidden_data_found"


# ---------- password helpers ----------
def test_generated_passwords_are_strong_and_different():
    pws = {passwords.generate() for _ in range(50)}
    assert len(pws) == 50
    for p in pws:
        assert all(passwords.check_rules(p).values()) and passwords.strength(p) == "Strong"
    assert len(passwords.generate(8)) >= 12


def test_strength_and_rules():
    assert passwords.strength("") == ""
    assert passwords.strength("abc") == "Weak"
    assert passwords.strength("abcdefgh") == "Weak"
    assert passwords.strength("hello123") == "Weak"
    assert passwords.strength("Abcdefg1") == "Fair"
    assert passwords.strength("Abcdef1!") == "Good"
    assert passwords.strength("Abcdefghij1!") == "Strong"
    r = passwords.check_rules("abc")
    assert r == {"length": False, "lower": True, "upper": False, "digit": False, "symbol": False}
