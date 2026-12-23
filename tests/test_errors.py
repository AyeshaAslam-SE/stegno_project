import numpy as np
import pytest
from PIL import Image

from stegno.core import service
from stegno.steganography import lsb_image as lsb
from stegno.utils.errors import (
    AuthenticationError,
    CapacityError,
    CorruptedDataError,
    InvalidInputError,
    NoHiddenDataError,
    UnsupportedFormatError,
)
from tests.conftest import make_image

PW = "correct horse battery"


def _flip(path, start, stop):
    img = np.array(Image.open(path).convert("RGB"))
    flat = img.reshape(-1)
    flat[start:stop] ^= 1
    Image.fromarray(img, "RGB").save(path, format="PNG")


def test_wrong_password(cover, out):
    service.encode(cover, "secret", PW, out)
    with pytest.raises(AuthenticationError):
        service.decode(out, "wrong password!!")


def test_clean_image_has_no_hidden_data(cover):
    with pytest.raises(NoHiddenDataError):
        service.decode(cover, PW)


def test_tampered_body_detected(cover, out):
    service.encode(cover, "secret", PW, out)
    _flip(out, lsb.HEADER_BITS, None)          # flip every body LSB
    with pytest.raises(AuthenticationError):
        service.decode(out, PW)


def test_tampered_nonce_detected(cover, out):
    service.encode(cover, "secret", PW, out)
    _flip(out, 8 * 22, 8 * 22 + 1)             # one bit inside the nonce
    with pytest.raises(AuthenticationError):
        service.decode(out, PW)


def test_destroyed_header_reports_no_data(cover, out):
    service.encode(cover, "secret", PW, out)
    _flip(out, 0, lsb.HEADER_BITS)
    with pytest.raises(NoHiddenDataError):
        service.decode(out, PW)


def test_empty_message(cover, out):
    with pytest.raises(InvalidInputError):
        service.encode(cover, "", PW, out)


def test_short_password(cover, out):
    with pytest.raises(InvalidInputError):
        service.encode(cover, "msg", "short", out)


def test_empty_decode_password(cover, out):
    service.encode(cover, "msg", PW, out)
    with pytest.raises(InvalidInputError):
        service.decode(out, "")


def test_message_too_large(cover, out):
    cap = service.capacity(cover).max_message_bytes
    with pytest.raises(CapacityError):
        service.encode(cover, "x" * (cap + 1), PW, out)


def test_output_must_be_png(cover, tmp_path):
    with pytest.raises(InvalidInputError):
        service.encode(cover, "msg", PW, str(tmp_path / "o.jpg"))


def test_output_cannot_overwrite_original(cover):
    with pytest.raises(InvalidInputError):
        service.encode(cover, "msg", PW, cover)


def test_text_file_is_not_an_image(tmp_path, out):
    f = tmp_path / "fake.png"
    f.write_text("this is not an image")
    with pytest.raises(UnsupportedFormatError):
        service.encode(str(f), "msg", PW, out)


def test_gif_unsupported(tmp_path, out):
    g = tmp_path / "a.gif"
    Image.new("RGB", (64, 64)).save(g, format="GIF")
    with pytest.raises(UnsupportedFormatError):
        service.encode(str(g), "msg", PW, out)


def test_jpeg_stego_rejected_on_decode(tmp_path):
    j = make_image(tmp_path / "s.jpg", fmt="JPEG")
    with pytest.raises(UnsupportedFormatError):
        service.decode(j, PW)


def test_jpeg_recompression_destroys_message(cover, out, tmp_path):
    service.encode(cover, "secret", PW, out)
    jpg = str(tmp_path / "re.jpg")
    Image.open(out).convert("RGB").save(jpg, format="JPEG", quality=95)
    back = str(tmp_path / "back.png")
    Image.open(jpg).save(back, format="PNG")
    with pytest.raises((AuthenticationError, NoHiddenDataError, CorruptedDataError)):
        service.decode(back, PW)
