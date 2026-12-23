# Stegno

**Encrypt. Hide. Detect.** A desktop tool that encrypts a message and hides it inside an image, a WAV file,
an MP3 or an MP4, and checks files for hidden data. GUI and command line share one backend.

Information Security PBL (CS-290): *Design and Implementation of Practical Security Tools and Simulators*

| Name | Student ID |
|---|---|
| Ayesha Aslam | F25608009 |
| Sara Khan | F25608063 |
| Ferza Shahid | F25608068 |

![Dashboard](docs/screenshots/dashboard.png)

## Demo video
`docs/demo/stegno_demo.mp4` (about 40 seconds): hide a message, extract it, a wrong password, analyze, and the verified log.

## What it does
| File | How the message is hidden | Honest limit |
|---|---|---|
| PNG, BMP (JPEG as input only) | Real LSB hiding in pixel colour values at key-driven positions. Output is PNG. | Lossless only. A JPEG copy destroys the message. |
| WAV (16-bit PCM) | Real LSB hiding in audio samples, same method. | Lossless only. Converting to MP3 destroys it. |
| MP3 | Encrypted block in an ID3 `PRIV` frame. Audio unchanged. | Lost if re-encoded. Easy to find in the file structure. |
| MP4 | Encrypted block in an extra `uuid` box. Video and audio unchanged. | Lost if re-encoded or uploaded to a site that converts it. |

Every message is encrypted first (PBKDF2-SHA256 with 600,000 rounds, then AES-256-GCM), so the content stays protected
even if the hidden block is found. A wrong password or any changed byte makes decryption fail.

**Detection:** exact signature check, check for data appended after the end of an image, and RS statistical analysis.
**Activity log:** SQLite, SHA-256 hash chain, never stores messages or passwords. Identical events repeated within
3 seconds are logged once.
**GUI extras:** show/hide password, live password rules, strong-password suggestions, "New message" button,
three colour themes, map of the pixels that changed.

## Run it
Install the libraries once (Python 3.12 or newer; tested on 3.12 and 3.14):

    pip install -r requirements.txt

Then start the app. In PyCharm: right-click `main.py` and choose Run. Or in a terminal inside this folder:

    python main.py       # the GUI
    python demo.py       # one-click demo: real steps in the terminal, then the GUI opens

## Command line
    python -m stegno info file.mp4
    python -m stegno encode --cover photo.png --out secret.png --message "text"
    python -m stegno decode --stego secret.png
    python -m stegno analyze secret.png
    python -m stegno history
(You are asked for the password. `--password` works but is visible in shell history.)

## Project structure
    main.py                     start the GUI
    demo.py                     one-click presentation demo
    stegno/
      core/service.py           the single backend API used by GUI and CLI
      encryption/aead.py        PBKDF2, HKDF, AES-256-GCM
      steganography/
        lsb_image.py            header + keyed LSB hiding (images and WAV)
        prng.py                 key-driven pixel/sample positions
        media.py                WAV, MP3 (ID3 frame), MP4 (uuid box), appended-data check
        steganalysis.py         signature check and RS analysis
      utils/                    activity log, password helpers, errors
      gui/                      PySide6 interface (pages, theme, background worker)
      cli.py                    command-line interface
    tests/                      64 automated tests
    scripts/                    detector evaluation, Ubuntu terminal demo
    docs/                       architecture, testing evidence, screenshots, demo video

## Tests
    python -m pytest -v

## Screenshots
| | |
|---|---|
| ![Hide in audio](docs/screenshots/hide_audio_form.png) | ![Hide in video](docs/screenshots/hide_video_result.png) |
| ![Extract](docs/screenshots/extract_video.png) | ![History](docs/screenshots/history_verified.png) | ![Themes](docs/screenshots/settings_themes.png) |

## Known limitations
- Images and WAV must stay lossless; MP3/MP4 blocks are lost when a file is re-encoded.
- Every Stegno file carries a short tag, so the signature check finds it. Without the tag, "wrong password" and "no hidden data" could not be told apart.
- The RS test cannot see small messages (below roughly 25% of an image's capacity). Its accuracy was measured on synthetic images.
- A wrong password and a modified file give the same error (AES-GCM cannot tell them apart).
