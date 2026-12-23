"""Drive the real GUI (headless) through the real backend. No mocks."""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication  # noqa: E402

from stegno.gui.main_window import MainWindow  # noqa: E402
from stegno.utils import history  # noqa: E402

PW = "correct horse battery"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def wait_until(app, cond, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_full_gui_workflow(app, cover, tmp_path):
    win = MainWindow()
    win.show()
    enc, dec, ana = win.page(1), win.page(2), win.page(3)
    out = str(tmp_path / "gui_stego.png")

    enc.set_cover(cover)
    assert enc.capacity > 0
    enc.message_edit.setPlainText("GUI secret message")
    enc.output_edit.setText(out)
    enc.password_edit.setText(PW)
    enc.confirm_edit.setText("different password")
    enc.start_encode()
    assert "do not match" in enc.banner.text()          # mismatch is blocked

    enc.confirm_edit.setText(PW)
    enc.start_encode()
    assert wait_until(app, lambda: (not enc.banner.isHidden()) and enc.banner.objectName() == "ok")
    assert os.path.exists(out) and enc.password_edit.text() == ""   # password cleared

    dec.set_stego(out)
    dec.password_edit.setText("wrong password!!")
    dec.start_decode()
    assert wait_until(app, lambda: (not dec.banner.isHidden()) and dec.banner.objectName() == "err")
    assert "wrong password" in dec.banner.text().lower()

    dec.password_edit.setText(PW)
    dec.start_decode()
    assert wait_until(app, lambda: dec.result_edit.toPlainText() != "")
    assert dec.result_edit.toPlainText() == "GUI secret message"

    ana.set_image(out)
    ana.start_analyze()
    assert wait_until(app, lambda: ana.banner.isHidden() is False)
    assert "FOUND" in ana.banner.text()

    win.go(4)
    assert win.page(4).table.rowCount() == 4            # encode, failed decode, decode, analyze
    win.page(4).verify()
    assert win.page(4).banner.objectName() == "ok"


def test_gui_rejects_non_image(app, tmp_path):
    win = MainWindow()
    bad = tmp_path / "x.png"
    bad.write_text("not an image")
    win.page(1).set_cover(str(bad))
    assert win.page(1).cover_path == ""


def test_theme_switch_and_comparison_map(app, cover, tmp_path):
    import numpy as np
    from PIL import Image

    from stegno.core import service
    from stegno.gui import theme, visuals

    win = MainWindow()
    win.show()
    for name in theme.THEMES:
        win.apply_theme(name)
        assert theme.THEMES[name]["accent"].lower() in win.styleSheet().lower()
        assert not win.grab().isNull()
    win.apply_theme("Aurora")

    out = str(tmp_path / "s.png")
    service.encode(cover, "map test message", PW, out)
    pm, changed, total = visuals.diff_pixmap(cover, out)
    a = np.array(Image.open(cover).convert("RGB"))
    b = np.array(Image.open(out).convert("RGB"))
    assert changed == int((a != b).sum()) and total == a.size
    assert not pm.isNull()


def test_password_eye_button_and_rules_checklist(app):
    from PySide6.QtWidgets import QLineEdit

    win = MainWindow()
    enc, dec = win.page(1), win.page(2)
    for box in (enc.password_edit, enc.confirm_edit, dec.password_edit):
        assert box.echoMode() == QLineEdit.Password
        box.toggle_visibility()
        assert box.echoMode() == QLineEdit.Normal
        box.toggle_visibility()
        assert box.echoMode() == QLineEdit.Password
    enc.password_edit.setText("abc")
    assert "Weak" in enc.strength_label.text() and "stronger" in enc.strength_label.text()
    assert "A strong password has" in enc.rules_label.text()
    ticks_weak = enc.rules_label.text().count("&#10003;")
    enc.password_edit.setText("Abcdefghij1!")
    assert "Strong" in enc.strength_label.text()
    assert enc.rules_label.text().count("&#10003;") == 5 > ticks_weak


def test_suggest_password_refreshes_and_is_usable(app):
    win = MainWindow()
    enc = win.page(1)
    first = enc.suggest_edit.text()
    enc.new_suggestion()
    assert enc.suggest_edit.text() != first
    enc.use_suggestion()
    assert enc.password_edit.text() == enc.confirm_edit.text() == enc.suggest_edit.text()
    assert "Strong" in enc.strength_label.text()


def test_new_file_clears_old_message_and_reset_button(app, cover, tmp_path):
    from tests.conftest import make_image

    win = MainWindow()
    enc, dec = win.page(1), win.page(2)
    enc.set_cover(cover)
    enc.message_edit.setPlainText("old secret")
    enc.password_edit.setText(PW)
    enc.confirm_edit.setText(PW)
    enc.show_banner("ok", "Saved: x")
    enc.set_cover(make_image(tmp_path / "second.png", seed=5))      # choose another picture
    assert enc.message_edit.toPlainText() == "" and enc.password_edit.text() == ""
    assert enc.banner.isHidden() and enc.compare_card.isHidden()
    enc.message_edit.setPlainText("another")
    enc.reset_form()
    assert enc.message_edit.toPlainText() == "" and enc.cover_path == "" and enc.output_edit.text() == ""
    dec.set_stego(cover)
    dec.password_edit.setText("something")
    dec.result_edit.setPlainText("old text")
    dec.reset_form()
    assert dec.result_edit.toPlainText() == "" and dec.password_edit.text() == "" and dec.stego_path == ""


def test_gui_audio_and_video_workflow(app, tmp_path):
    from tests.test_media import make_mp4, make_wav

    win = MainWindow()
    enc, dec, ana = win.page(1), win.page(2), win.page(3)
    for maker, ext in ((make_wav, "wav"), (make_mp4, "mp4")):
        src = maker(tmp_path / f"in.{ext}")
        out = str(tmp_path / f"out.{ext}")
        enc.set_cover(src)
        assert enc.kind == ext and enc.output_edit.text().endswith(f"_stego.{ext}")
        enc.message_edit.setPlainText(f"{ext} secret")
        enc.output_edit.setText(out)
        enc.password_edit.setText(PW)
        enc.confirm_edit.setText(PW)
        enc.start_encode()
        assert wait_until(app, lambda: (not enc.banner.isHidden()) and enc.banner.objectName() == "ok")
        assert enc.compare_card.isHidden()                       # picture map is for images only
        dec.set_stego(out)
        dec.password_edit.setText(PW)
        dec.start_decode()
        assert wait_until(app, lambda: dec.result_edit.toPlainText() == f"{ext} secret")
        ana.set_image(out)
        ana.start_analyze()
        assert wait_until(app, lambda: "FOUND" in ana.banner.text())


def test_repeated_identical_click_runs_once_and_media_has_no_rs_bar(app, tmp_path):
    from tests.test_media import make_wav

    win = MainWindow()
    win.show()
    ana = win.page(3)
    wav = make_wav(tmp_path / "a.wav")
    ana.set_image(wav)
    for _ in range(5):                       # five fast clicks on the same request
        ana.start_analyze()
    assert wait_until(app, lambda: not ana.banner.isHidden())
    app.processEvents()
    assert len(history.read_events()) == 1
    assert "not used for audio/video" in ana.detail.text() and ana.rs_bar.isHidden()
