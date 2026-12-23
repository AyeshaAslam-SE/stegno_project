"""Command-line interface. Uses exactly the same backend as the GUI (stegno.core.service)."""
import argparse
import getpass
import os
import sys

from stegno.core import service
from stegno.utils import history
from stegno.utils.errors import InvalidInputError, StegoError


def _password(args, confirm: bool) -> str:
    if args.password:
        return args.password
    if os.environ.get("STEGNO_PASSWORD"):
        return os.environ["STEGNO_PASSWORD"]
    pw = getpass.getpass("Password: ")
    if confirm and getpass.getpass("Confirm password: ") != pw:
        raise InvalidInputError("Passwords do not match.")
    return pw


def _progress(pct: int, text: str) -> None:
    print(f"  [{pct:3d}%] {text}")


def cmd_info(args) -> int:
    c = service.capacity(args.image)
    print(f"Format   : {c.format}")
    if c.width:
        print(f"Size     : {c.width} x {c.height} pixels")
    print(f"Capacity : {c.max_message_bytes} bytes of message")
    print(f"Method   : {c.note}")
    if c.alpha_discarded:
        print("Note     : transparency will be discarded")
    return 0


def cmd_encode(args) -> int:
    if (args.message is None) == (args.message_file is None):
        raise InvalidInputError("Give exactly one of --message or --message-file.")
    if args.message_file:
        with open(args.message_file, encoding="utf-8") as f:
            message = f.read()
    else:
        message = args.message
    r = service.encode(args.cover, message, _password(args, confirm=True), args.out, _progress)
    print(f"\nStego image saved : {r.output_path}")
    print(f"Message size      : {r.message_bytes} bytes (capacity {r.capacity_bytes})")
    print(f"Details           : {r.detail}")
    print(f"Time              : {r.seconds:.2f} s")
    return 0


def cmd_decode(args) -> int:
    r = service.decode(args.stego, _password(args, confirm=False), _progress)
    print(f"\nRecovered message ({r.message_bytes} bytes):\n{r.message}")
    return 0


def cmd_analyze(args) -> int:
    r = service.analyze(args.image, _progress)
    print(f"\nSignature check : {'FOUND' if r.signature_found else 'not found'}")
    if r.kind == "image":
        print(f"RS estimate     : {r.rs_estimate:.2f}  (fraction of LSB capacity in use)")
        print(f"Appended data   : {r.trailing_bytes} bytes after the image end")
    print(f"Verdict         : {r.verdict}")
    print(r.explanation)
    return 0


def cmd_history(args) -> int:
    ok, n, bad = history.verify_chain()
    print(f"Log integrity: {'OK' if ok else f'TAMPERED at entry {bad}'} ({n} entries)\n")
    for e in history.read_events(args.limit):
        print(f"#{e['id']:<4} {e['ts']}  {e['op']:<8} {e['status']:<7} {e['file']}  {e['detail']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="stegno", description="Hide encrypted messages in images.")
    sub = p.add_subparsers(dest="command", required=True)

    i = sub.add_parser("info", help="show image capacity")
    i.add_argument("image")
    i.set_defaults(func=cmd_info)

    e = sub.add_parser("encode", help="encrypt and hide a message")
    e.add_argument("--cover", required=True, help="original file (PNG/BMP/JPEG, WAV, MP3, MP4)")
    e.add_argument("--out", required=True, help="output file (.png for images, same type for audio/video)")
    e.add_argument("--message", help="message text")
    e.add_argument("--message-file", help="read message from a UTF-8 text file")
    e.add_argument("--password", help="INSECURE: visible in shell history. Prefer the prompt.")
    e.set_defaults(func=cmd_encode)

    d = sub.add_parser("decode", help="extract and decrypt a message")
    d.add_argument("--stego", required=True, help="stego file (PNG/BMP, WAV, MP3, MP4)")
    d.add_argument("--password", help="INSECURE: visible in shell history. Prefer the prompt.")
    d.set_defaults(func=cmd_decode)
    a = sub.add_parser("analyze", help="check an image for hidden data")
    a.add_argument("image")
    a.set_defaults(func=cmd_analyze)

    h = sub.add_parser("history", help="show the activity log and verify its integrity")
    h.add_argument("--limit", type=int, default=20)
    h.set_defaults(func=cmd_history)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except StegoError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except FileNotFoundError as err:
        print(f"Error: file not found: {err.filename}", file=sys.stderr)
        return 1
