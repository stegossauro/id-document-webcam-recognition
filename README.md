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

[INSERT BRIEF LOGIC DESCRIPTION HERE — how the reader-selection fallback logic decides between OCR, Document Intelligence, and OpenAI vision]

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
