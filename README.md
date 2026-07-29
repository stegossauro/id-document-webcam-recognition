# Real-Time Identity Verification (Webcam + Voice)

## Business Problem

Identity verification flows (KYC-style onboarding, reception desks, access control) need to confirm both *who* someone is and *what document* they're presenting, in real time, without a human operator. This project demonstrates that pipeline live on a webcam feed: face detection, document OCR/field extraction, and voice confirmation, with automatic timeout handling when nothing can be verified.

## Architecture

```
"activate webcam" (voice trigger)
                │
                ▼
Face detection (Azure Face) ──► draws bounding box
                │
                ▼
Document reader (auto-selected):
  * Azure Vision OCR + IT NOME/COGNOME parsing (default)
  * OpenAI vision (if a vision deployment is configured)
  * Azure Document Intelligence (prebuilt-idDocument)
                │
                ▼
All required fields read? ──► save JSON + Azure Speech confirmation ──► webcam closes
                │
                │ (60s timeout, no match)
                ▼
"person not recognized" (spoken) ──► webcam closes
```

## Tech Stack

- Python 3
- Azure Face API
- Azure AI Vision (OCR)
- Azure AI Document Intelligence (`prebuilt-idDocument`)
- Azure Speech (voice activation + TTS)
- OpenAI vision model (optional reader)

## Project Structure

| File | Responsibility |
|---|---|
| `main.py` | Entry point |
| `app.py` | Orchestrator: shared state, background workers, main loop |
| `config.py` | Loads `.env`, builds Azure/OpenAI clients |
| `voice_io.py` | Voice activation + TTS |
| `face.py` | Face detection |
| `document_readers.py` | OCR / Document Intelligence / OpenAI reader selection |
| `overlay.py` | On-frame drawing and focus estimation |
| `constants.py` | Tunable constants and the OpenAI prompt |

**Reader selection.** `scegli_metodo()` picks the reader once at startup and, as currently written, chooses between exactly two of the three implementations. It tries OpenAI vision only when the `PREFERISCI_OPENAI` constant is enabled *and* an OpenAI client and model name are both configured; it then sends a small synthetic test image and treats the reader as available only if that call returns without raising. Any exception falls through to Azure Vision OCR, which is also the unconditional default — and since `PREFERISCI_OPENAI` currently ships as `False` (o4-mini proved unreliable on real photos), OCR is the path taken out of the box. The Document Intelligence reader (`leggi_con_di`, `prebuilt-idDocument`) is fully implemented and can be instantiated via `crea_lettore("di", cfg)`, but no code path selects it automatically; it is opt-in only.

## Setup & Run

```bash
python3 -m pip install -r requirements.txt
cp .env.example .env   # fill in Azure/OpenAI keys
python3 main.py
```

Say "activate webcam," hold the document data-side toward the camera, well lit and in focus.

Controls during capture: `q` quit · `s` force a read now · `r` reset and retry.

## Security

Credentials live only in `.env` (git-ignored, never published).

## License

MIT
