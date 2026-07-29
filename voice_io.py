"""Voce Isabella: attivazione vocale e sintesi."""

import azure.cognitiveservices.speech as speechsdk

from constants import PAROLE_ATTIVAZIONE


def parla(speech_config, testo):
    """Dice 'testo' ad alta voce con la voce configurata (Isabella)."""
    if speech_config is None:
        return
    audio = speechsdk.audio.AudioOutputConfig(use_default_speaker=True)
    speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=audio).speak_text_async(testo).get()


def ascolta_attivazione(speech_config):
    """Aspetta una parola d'attivazione. Senza voce -> si attiva con INVIO."""
    if speech_config is None:
        input("Voce non configurata. Premi INVIO per attivare la webcam... ")
        return

    parla(speech_config, "Sono pronta. Di' attiva la webcam quando vuoi.")
    audio = speechsdk.audio.AudioConfig(use_default_microphone=True)
    recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio)
    while True:
        print("In ascolto... (di' 'attiva la webcam')")
        risultato = recognizer.recognize_once_async().get()
        if risultato.reason == speechsdk.ResultReason.RecognizedSpeech:
            print(f"Ho sentito: {risultato.text}")
            if any(p in risultato.text.lower() for p in PAROLE_ATTIVAZIONE):
                return
            print("Non ho colto il comando, riprova.")
        elif risultato.reason == speechsdk.ResultReason.NoMatch:
            print("Non ho capito, riprova.")
        elif risultato.reason == speechsdk.ResultReason.Canceled:
            print(f"Voce non disponibile ({risultato.cancellation_details.reason}). Attivo da tastiera.")
            input("Premi INVIO per attivare la webcam... ")
            return
