"""One-click demo for the presentation.

Run it from PyCharm (right-click this file > Run) or with:  python demo.py
It runs REAL steps through the same backend as the GUI and prints them in the terminal:
  hide a message -> show what changed -> detect it -> extract it -> try a wrong password
Then it opens the GUI on the Extract page with the new stego file already loaded.

Options:  --pause    wait for Enter between steps (nice for talking)
          --no-gui   print the steps only
          --file X   use your own PNG/BMP/JPEG/WAV/MP3/MP4 instead of the sample picture
"""
import argparse
import os
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stegno.core import service  # noqa: E402
from stegno.utils import history  # noqa: E402
from stegno.utils.errors import StegoError  # noqa: E402

PASSWORD = "Correct-Horse-7!"
MESSAGE = "Meeting moved to 9pm. Bring the documents."


def sample_photo(path):
    h, w = 480, 720
    y, x = np.mgrid[0:h, 0:w]
    rng = np.random.default_rng(4)
    img = np.stack([40 + x / w * 170, 70 + y / h * 120, 180 - (x + y) / (w + h) * 120], 2)
    img += rng.normal(0, 3, img.shape)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pause", action="store_true")
    ap.add_argument("--no-gui", action="store_true")
    ap.add_argument("--file")
    args = ap.parse_args()
    pause = (lambda: input("\n   [press Enter for the next step]\n")) if args.pause else (lambda: print())

    folder = tempfile.mkdtemp(prefix="stegno_demo_")
    cover = args.file or os.path.join(folder, "sample_photo.png")
    if not args.file:
        sample_photo(cover)
    kind = service.media.detect_kind(cover)
    out = os.path.join(folder, "secret_stego" + service.OUT_EXT[kind])

    print("=" * 64 + "\n STEGNO terminal demo (same backend as the GUI)\n" + "=" * 64)
    print(f"\n[1] Cover file: {cover}")
    cap = service.capacity(cover)
    print(f"    Type: {cap.format}   Capacity: {cap.max_message_bytes:,} bytes\n    Method: {cap.note}")
    pause()

    print(f"[2] Hiding the message: \"{MESSAGE}\"")
    r = service.encode(cover, MESSAGE, PASSWORD, out, progress=lambda p, t: print(f"    [{p:3d}%] {t}"))
    print(f"    Saved: {out}\n    {r.detail}   Time: {r.seconds:.2f} s")
    pause()

    print("[3] Analyze the new file with the built-in detector")
    a = service.analyze(out)
    print(f"    Signature: {'FOUND' if a.signature_found else 'not found'}   Verdict: {a.verdict}")
    pause()

    print("[4] Extract with the CORRECT password")
    d = service.decode(out, PASSWORD)
    print(f"    Recovered ({d.message_bytes} bytes): {d.message}")
    pause()

    print("[5] Try a WRONG password")
    try:
        service.decode(out, "Not-The-Password-1")
    except StegoError as err:
        print(f"    Rejected: {err}")
    pause()

    ok, n, _ = history.verify_chain()
    print(f"[6] Activity log: {n} entries, hash chain {'OK' if ok else 'BROKEN'}")

    if args.no_gui:
        return 0
    print("\nOpening the GUI... (the stego file is already loaded on the Extract page)")
    from PySide6.QtWidgets import QApplication
    from stegno.gui.main_window import MainWindow

    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    win.go(2)
    win.page(2).set_stego(out)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
