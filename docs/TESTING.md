# Testing evidence

Run: `python -m pytest -v` (64 tests). Last run: **64 passed** (Ubuntu Linux, Python 3.12).
The earlier 40-test version also passed on Windows (Python 3.14.7): 40 passed in 20 s (PowerShell) and 43 s (VS Code terminal). Re-run the 62 tests on Windows before submitting.

## What the automated tests cover
| Area | Tests |
|---|---|
| Correct password round trip | PNG, BMP, JPEG cover input, Unicode/Urdu message and password |
| Wrong password | rejected with AuthenticationError |
| File with no hidden data | NoHiddenDataError |
| Modified stego file | flipped body bits and one flipped nonce bit are detected; destroyed header reports no data |
| Empty message, short password, empty decode password | rejected |
| Unsupported / invalid files | text file named .png, GIF, JPEG as stego input, output not .png, output = original |
| Capacity | message one byte too large rejected; exact-capacity message works |
| Sizes | 24x24, 64x48, 256x256, 40 KB message in 512x512 |
| Repeated use | 5 encode/decode rounds in a row |
| Image integrity | no colour value changes by more than 1; PSNR > 50 dB; original file untouched |
| JPEG re-save | message does NOT survive (expected, tested) |
| Key-driven positions | distinct, in range, deterministic, depend on key |
| CLI | real subprocess round trip and wrong-password exit code |
| Detector | signature found for tiny message; clean image no signature; RS separates clean from 60% fill |
| Activity log | records events, never stores message or password, detects an edited row |
| GUI themes and change map | 3 colour themes switch live; the changed-pixels map count equals the real pixel difference |
| Audio / video | WAV round trip, tamper, capacity; MP3 and MP4 round trip, original bytes untouched, re-hide replaces the old block, existing ID3 tag kept |
| Appended data | extra bytes after PNG, JPEG and BMP are detected; Stegno PNGs have none |
| Passwords | generated passwords always meet every rule and differ each time; strength labels |
| GUI (new) | eye button, rules checklist, suggestion refresh, new file clears old message, New message button, audio and video workflow |
| Repeated clicks | the same Analyze request clicked 5 times quickly runs once; identical events repeated within 3 s are logged once |
| GUI | real window driven headless: password mismatch blocked, encode, wrong-password decode, correct decode, analyze, history, log verify |

## Real media check (ffmpeg)
Real files made with ffmpeg: an H.264/AAC MP4, an MP3 and a PCM WAV. After hiding a message:
- MP4 and MP3: `ffmpeg` decodes exactly the same audio/video as the original (identical MD5 of the decoded streams), no warnings; an MP3 that already had an ID3 title kept its title.
- WAV: decodes fine; 372 of 88,200 samples changed (0.42%), each by at most 1 (so the decoded audio differs only in the LSB).
- The message was recovered from all three. A wrong password and a clean file were rejected.

## Measured numbers (not estimates)
- 1600x1200 PNG, 42-byte message: PSNR 90.1 dB, 361 of 5,760,000 colour values changed (0.0063%), largest change 1/255, 0.44 s.
- Same image, 500 KB message: PSNR 52.7 dB, encode 3.4 s, decode 2.9 s.
- Capacity of 1600x1200: 719,947 bytes.

## RS detector evaluation (`python scripts/evaluate_detector.py`)
40 SYNTHETIC 512x512 images (smooth colour + texture + noise). Thresholds fixed before the test:
possible >= 0.15, likely >= 0.30.

| Fill (share of LSB capacity) | Flagged possible or higher | Flagged likely |
|---|---|---|
| clean (false positives) | 0% | 0% |
| 10% | 0% | 0% |
| 25% | 100% | 0% |
| 50% | 100% | 100% |
| 100% | 90% | 90% |

Read this honestly: the RS test misses small messages and sometimes misses full ones. The exact signature
check finds every Stegno file at any size, but only Stegno files.

## Not yet done (do not claim in the report)
- Detector numbers on REAL photographs: run `python scripts/evaluate_detector.py path/to/png_photos`.
- Hiding that survives re-encoding of MP3/MP4 (not possible with this method).
