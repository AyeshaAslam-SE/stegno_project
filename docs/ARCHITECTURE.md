# Architecture

```mermaid
flowchart TB
  GUI["PySide6 GUI (main.py, stegno/gui)"] --> SVC
  CLI["Command line (python -m stegno)"] --> SVC
  SVC["core/service.py: encode / decode / analyze / capacity"]
  SVC --> ENC["encryption/aead.py: PBKDF2, HKDF, AES-256-GCM"]
  SVC --> LSB["steganography/lsb_image.py: header + keyed LSB embedding"]
  LSB --> PRNG["steganography/prng.py: key-driven positions"]
  SVC --> SA["steganography/steganalysis.py: signature + RS analysis"]
  SVC --> LOG["utils/history.py: hash-chained SQLite log"]
```

The GUI and the CLI never touch crypto or pixels. They call `core/service.py` only, so what you
see in the terminal demo is the same code the GUI runs.

## Modules
| Module | Responsibility |
|---|---|
| `core/service.py` | The one backend API. Validates input, runs the pipeline, writes the log entry. |
| `encryption/aead.py` | Password to keys (PBKDF2-HMAC-SHA256, 600,000 rounds, random salt; HKDF splits into encryption key and position key). AES-256-GCM encrypt/decrypt. |
| `steganography/lsb_image.py` | Loads PNG/BMP/JPEG, builds and parses the 37-byte header, embeds and reads bits. |
| `steganography/prng.py` | Turns the position key into a deterministic random order of pixel positions (AES-CTR stream + sparse Fisher-Yates). |
| `steganography/steganalysis.py` | Exact signature check and RS statistical estimate of LSB use. |
| `utils/history.py` | Activity log. Each row's hash includes the previous row's hash. No messages or passwords stored. |
| `utils/errors.py` | Error classes shown to the user. |
| `gui/` | Theme, pages, background worker. Heavy work runs off the GUI thread. |
| `cli.py` | Commands: info, encode, decode, analyze, history. |

## Encode pipeline
1. Validate (message not empty, password >= 8 characters, output ends with .png, output is not the original).
2. Load the cover as RGB. Check the message fits.
3. Random 16-byte salt and 12-byte nonce. Derive encryption key and position key.
4. Build the header (tag, version, salt, nonce, ciphertext length). Encrypt the message with AES-GCM; the header is authenticated data.
5. Write the header into the first 296 LSBs in order. Write the ciphertext bits at key-chosen positions.
6. Save as PNG (temp file then rename), compute PSNR, write a log entry with the output file's SHA-256.

## Decode pipeline
Load (PNG/BMP only) -> read header (no tag = "no hidden data") -> derive keys from the salt -> read bits at the
key-chosen positions -> AES-GCM decrypt and verify (fails on wrong password or any change).

## Hidden-data layout
`[ header: 37 bytes, public, sequential ][ ciphertext + 16-byte GCM tag: key-chosen positions ]`
