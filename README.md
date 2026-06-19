# id-document-webcam-recognition

Voice-activated webcam app that recognizes a person's face and reads the **name
and surname** (and other fields) from an ID/credit document held to the camera,
using Azure AI services. When all the required information is read, the app shows
a JSON summary and closes the webcam automatically.

## How it works

1. **Voice activation** — say *"attiva la webcam"* (Azure Speech). Without a mic
   you can start with Enter.
2. **Face detection** — Azure Face draws a box around the face and shows the name
   under it once the document has been read.
3. **Document reading** — a reader is chosen automatically:
   - **Azure Vision OCR (`READ`)** + Italian `NOME`/`COGNOME` parsing — default,
     robust for the Italian ID card;
   - **OpenAI vision** with a strict prompt — used if a vision deployment is
     configured (`AI_MODEL`);
   - **Azure Document Intelligence** (`prebuilt-idDocument`) — alternative.
4. **Auto-close** — when all the key fields are read, the data is saved
   (`documenti_letti/`), the **Isabella** voice confirms, and the webcam closes.
   If nothing is recognized within **60 seconds**, it closes and says
   *"persona non riconosciuta"*.
5. A final **JSON** with the extracted information is printed to the console.

## Project layout

| File | Responsibility |
|------|----------------|
| `main.py` | Entry point (launches the app) |
| `app.py` | Orchestrator: shared state, background workers, main loop |
| `config.py` | Loads `.env` and builds the Azure / OpenAI clients |
| `voce.py` | Voice activation and Isabella text-to-speech |
| `volti.py` | Face detection (Azure Face) |
| `lettori.py` | Document readers (OCR / Document Intelligence / OpenAI) + selection |
| `disegno.py` | On-frame drawing and focus estimation |
| `costanti.py` | Tunable constants and the OpenAI prompt |
| `util.py` | Small shared helper |

## Setup

```bash
python3 -m pip install -r requirements.txt
cp .env.example .env   # then fill in your keys
python3 main.py
```

Then say *"attiva la webcam"* and hold your document, data side toward the camera,
well lit and in focus.

## Environment variables (`.env`)

| Variable | Purpose |
|----------|---------|
| `AZ_ENDPOINT` / `AZ_KEY` | Azure AI multi-service: Face + Vision (OCR) + Document Intelligence |
| `AZ_SPEECH_KEY` / `AZ_SPEECH_REGION` | Azure Speech (voice activation + Isabella). Optional |
| `AI_KEY` / `AI_ENDPOINT` / `AI_MODEL` | OpenAI vision reader. Optional (needs a vision deployment) |
| `CAM_INDEX` | Webcam index (usually `0` on macOS). Optional |

Real credentials live only in `.env`, which is git-ignored and never published.

## Keys during the video

`q` quit · `s` force a read now · `r` reset and read again
