import numpy as np
import pytest
from PIL import Image

from stegno.core import service
from tests.conftest import make_image

PW = "correct horse battery"


def test_png_roundtrip(cover, out):
    service.encode(cover, "Hello, secret world!", PW, out)
    assert service.decode(out, PW).message == "Hello, secret world!"


def test_unicode_message_and_password(cover, out):
    msg = "راز ہے یہ — secret 🔐 CNIC 35202-1234567-1"
    service.encode(cover, msg, "pässwörd-پاس-ورڈ", out)
    assert service.decode(out, "pässwörd-پاس-ورڈ").message == msg


def test_bmp_cover(tmp_path, out):
    c = make_image(tmp_path / "c.bmp", fmt="BMP")
    service.encode(c, "from bmp", PW, out)
    assert service.decode(out, PW).message == "from bmp"


def test_jpeg_cover_input_output_png(tmp_path, out):
    c = make_image(tmp_path / "c.jpg", fmt="JPEG")
    service.encode(c, "from jpeg cover", PW, out)
    assert service.decode(out, PW).message == "from jpeg cover"


@pytest.mark.parametrize("size", [(24, 24), (64, 48), (256, 256)])
def test_different_sizes(tmp_path, size):
    c = make_image(tmp_path / "c.png", *size)
    o = str(tmp_path / "o.png")
    service.encode(c, "hi", PW, o)
    assert service.decode(o, PW).message == "hi"


def test_large_message(tmp_path):
    c = make_image(tmp_path / "c.png", 512, 512)
    o = str(tmp_path / "o.png")
    msg = ("A" * 40) * 1000  # 40 KB
    service.encode(c, msg, PW, o)
    assert service.decode(o, PW).message == msg


def test_exact_capacity_boundary(cover, out):
    cap = service.capacity(cover).max_message_bytes
    service.encode(cover, "x" * cap, PW, out)
    assert service.decode(out, PW).message == "x" * cap


def test_repeated_encode_decode(cover, tmp_path):
    current = cover
    for i in range(5):
        o = str(tmp_path / f"s{i}.png")
        msg = f"round {i} message"
        service.encode(current, msg, PW, o)
        assert service.decode(o, PW).message == msg
        current = o


def test_only_lsbs_change_and_quality(tmp_path):
    c = make_image(tmp_path / "c.png", 128, 128, smooth=True)
    o = str(tmp_path / "o.png")
    r = service.encode(c, "short message", PW, o)
    a = np.array(Image.open(c).convert("RGB")).astype(int)
    b = np.array(Image.open(o).convert("RGB")).astype(int)
    assert np.abs(a - b).max() <= 1          # no pixel value moves by more than 1
    assert r.psnr_db > 50                    # visually identical


def test_two_encodings_differ(cover, tmp_path):
    o1, o2 = str(tmp_path / "1.png"), str(tmp_path / "2.png")
    service.encode(cover, "same", PW, o1)
    service.encode(cover, "same", PW, o2)
    assert open(o1, "rb").read() != open(o2, "rb").read()  # random salt + nonce


def test_original_untouched(cover, out):
    before = open(cover, "rb").read()
    service.encode(cover, "msg", PW, out)
    assert open(cover, "rb").read() == before
