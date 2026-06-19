"""Configurazione: carica il .env e crea i client Azure + l'eventuale OpenAI.

Chiavi .env:
    AZ_KEY / AZ_ENDPOINT             -> Face + Image Analysis (OCR) + Document Intelligence
    AZ_SPEECH_KEY / AZ_SPEECH_REGION -> voce Isabella (opzionale)
    AI_KEY / AI_ENDPOINT / AI_MODEL  -> OpenAI vision (opzionale; deployment vision)
"""

import os
from pathlib import Path

from dotenv import load_dotenv
import azure.cognitiveservices.speech as speechsdk
from azure.core.credentials import AzureKeyCredential
from azure.ai.vision.face import FaceClient
from azure.ai.vision.imageanalysis import ImageAnalysisClient
from azure.ai.formrecognizer import DocumentAnalysisClient
from openai import OpenAI


def _carica_env():
    """Cerca il .env in questa cartella, poi in quella della lezione."""
    cartella = Path(__file__).resolve().parent
    for candidato in (cartella / ".env", cartella.parent / ".env"):
        if candidato.is_file():
            load_dotenv(candidato)
            return
    load_dotenv()


def configura():
    """Crea i client Azure (Face, Image Analysis, Document Intelligence),
    l'eventuale voce e l'eventuale client OpenAI. Ritorna un dizionario."""
    _carica_env()

    endpoint = os.getenv("AZ_ENDPOINT")
    key = os.getenv("AZ_KEY")
    if not endpoint or not key:
        raise SystemExit("Mancano AZ_ENDPOINT / AZ_KEY nel .env: servono per Face, Vision e Document Intelligence.")
    credenziale = AzureKeyCredential(key)

    face_client = FaceClient(endpoint=endpoint, credential=credenziale)
    image_client = ImageAnalysisClient(endpoint=endpoint, credential=credenziale)

    doc_endpoint = os.getenv("AZ_DOCINT_ENDPOINT") or endpoint
    doc_key = os.getenv("AZ_DOCINT_KEY") or key
    doc_client = DocumentAnalysisClient(endpoint=doc_endpoint, credential=AzureKeyCredential(doc_key))

    speech_config = None
    if os.getenv("AZ_SPEECH_KEY") and os.getenv("AZ_SPEECH_REGION"):
        speech_config = speechsdk.SpeechConfig(subscription=os.getenv("AZ_SPEECH_KEY"),
                                               region=os.getenv("AZ_SPEECH_REGION"))
        speech_config.speech_recognition_language = os.getenv("AZ_SPEECH_LANGUAGE") or "it-IT"
        speech_config.speech_synthesis_voice_name = os.getenv("AZ_SPEECH_VOICE") or "it-IT-IsabellaNeural"

    openai_client = None
    openai_model = os.getenv("AI_MODEL")
    if os.getenv("AI_KEY") and os.getenv("AI_ENDPOINT") and openai_model:
        openai_client = OpenAI(api_key=os.getenv("AI_KEY"), base_url=os.getenv("AI_ENDPOINT"))

    return {
        "face": face_client,
        "image": image_client,
        "doc": doc_client,
        "speech": speech_config,
        "openai": openai_client,
        "openai_model": openai_model,
    }
