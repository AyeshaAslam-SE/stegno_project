import sqlite3

import numpy as np
from PIL import Image

from stegno.core import service
from stegno.steganography import steganalysis as sa
from stegno.utils import history
from tests.conftest import make_image

PW = "correct horse battery"


def test_signature_found_even_for_tiny_message(cover, out):
    service.encode(cover, "hi", PW, out)
    r = service.analyze(out)
    assert r.signature_found and r.verdict == "hidden_data_found"


def test_clean_image_has_no_signature(cover):
    r = service.analyze(cover)
    assert not r.signature_found


def test_rs_separates_clean_from_heavy_embedding(tmp_path):
    from scripts.evaluate_detector import synthetic, stego
    rng = np.random.default_rng(2)
    clean = [synthetic(9000 + i) for i in range(6)]
    heavy = [stego(a, 0.6, rng) for a in clean]
    assert np.median([sa.rs_estimate(a) for a in heavy]) > 0.3
    assert np.median([sa.rs_estimate(a) for a in clean]) < 0.15


def test_history_records_without_secrets(cover, out):
    service.encode(cover, "TOP-SECRET-TEXT", PW, out)
    try:
        service.decode(out, "wrong password!!")
    except Exception:
        pass
    events = history.read_events()
    assert [e["op"] for e in events] == ["decode", "encode"]
    assert events[0]["status"] == "failed" and events[1]["status"] == "ok"
    dump = str(events)
    assert "TOP-SECRET-TEXT" not in dump and PW not in dump
    assert len(events[1]["out_sha256"]) == 64


def test_history_chain_ok_then_detects_tampering(cover, out):
    for i in range(3):
        service.encode(cover, f"m{i}", PW, out.replace(".png", f"{i}.png"))
    assert history.verify_chain()[:2] == (True, 3)
    db = sqlite3.connect(history.home() / "history.db")
    with db:
        db.execute("UPDATE events SET status='ok', detail='edited' WHERE id=2")
    db.close()
    ok, n, bad = history.verify_chain()
    assert not ok and bad == 2


def test_identical_repeated_events_are_logged_once(cover):
    for _ in range(6):                      # e.g. a held key repeating "Analyze"
        service.analyze(cover)
    events = history.read_events()
    assert len(events) == 1 and events[0]["op"] == "analyze"
    history.log_event("analyze", "ok", "other.png", "different file")
    assert len(history.read_events()) == 2  # a different event is still logged
    assert history.verify_chain()[:2] == (True, 2)
