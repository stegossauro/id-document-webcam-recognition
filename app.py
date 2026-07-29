"""
Orchestratore: stato condiviso, worker in background e loop principale.

Flusso:
    voce ("attiva la webcam")  ->  OpenCV apre la webcam
    ->  Azure Face   : riquadro sul volto + nome scritto sotto (a documento letto)
    ->  lettore documento (OCR di default, oppure OpenAI vision / Document Int)
    ->  documento completo  -> salva, lo dice Isabella e CHIUDE la webcam
    ->  60s senza riconoscere -> chiude e Isabella dice "persona non riconosciuta"

Tasti: 'q' esci - 's' forza una lettura subito - 'r' azzera e rilegge.
"""

import os
import json
import time
import threading

import cv2

from config import configura
from voice_io import parla, ascolta_attivazione
from face import rileva_volti
from document_readers import scegli_metodo, crea_lettore, risultato_vuoto
from overlay import disegna, nitidezza
from constants import (INTERVALLO_DOCUMENTO, MAX_INTERVALLO_DOCUMENTO, INTERVALLO_VOLTI,
                      TENTATIVI_PER_AVVISO_VOCALE, SOGLIA_FUOCO, SECONDI_PRIMA_DI_CHIUDERE,
                      TIMEOUT_RICONOSCIMENTO, CARTELLA_SALVATAGGI)


# Stato del documento, condiviso tra il loop video e worker_documento.
stato = {
    "nome": None,
    "cognome": None,
    "dati": {},               # tutti i campi letti (grezzi)
    "risultato": {},          # campi chiave, stampati come JSON alla fine
    "doc_letto": False,       # True quando il documento e' COMPLETO
    "lettura_in_corso": False,
    "salvato": False,
    "messaggio": "Mostra il documento alla webcam",
    "tentativi_falliti": 0,
}
lock = threading.Lock()

# Stato dei volti, con lock separato (throttle indipendente).
volti_stato = {"volti": [], "in_corso": False}
volti_lock = threading.Lock()


def salva_documento(crop_jpg, risultato):
    """Salva su disco il fotogramma (.jpg) e i campi letti (.json)."""
    CARTELLA_SALVATAGGI.mkdir(exist_ok=True)
    base = f"{time.strftime('%Y%m%d_%H%M%S')}_{risultato['nome'] or 'x'}_{risultato['cognome'] or 'x'}".replace(" ", "_")
    (CARTELLA_SALVATAGGI / f"{base}.jpg").write_bytes(crop_jpg)
    with open(CARTELLA_SALVATAGGI / f"{base}.json", "w", encoding="utf-8") as f:
        json.dump(risultato["dati"] or risultato, f, ensure_ascii=False, indent=2)
    return CARTELLA_SALVATAGGI / base


def worker_volti(face_client, immagine_jpg):
    """Rileva i volti in un thread, senza bloccare il loop video."""
    try:
        volti = rileva_volti(face_client, immagine_jpg)
        with volti_lock:
            volti_stato["volti"] = volti
    except Exception as errore:  # noqa: BLE001
        print(f"Rilevamento volti non riuscito: {errore}")
    finally:
        with volti_lock:
            volti_stato["in_corso"] = False


def worker_documento(leggi, speech_config, frame_jpg):
    """Legge il documento (in un thread). Se completo: salva, lo dice Isabella e
    imposta doc_letto=True (il loop video chiudera' la webcam)."""
    try:
        ris = leggi(frame_jpg)
    except Exception as errore:  # noqa: BLE001
        print(f"Lettura documento non riuscita: {errore}")
        ris = risultato_vuoto("Errore di lettura, riprovo.")

    parlare_fallimento = False
    with lock:
        if ris["nome"]:
            stato["nome"] = ris["nome"]
        if ris["cognome"]:
            stato["cognome"] = ris["cognome"]
        stato["dati"] = ris["dati"]
        stato["risultato"] = {
            "tipo_documento": ris["tipo"],
            "nome": ris["nome"],
            "cognome": ris["cognome"],
            "numero_documento": ris["numero_documento"],
            "data_nascita": ris["data_nascita"],
            "data_scadenza": ris["data_scadenza"],
        }
        stato["lettura_in_corso"] = False
        if ris["completo"]:
            stato["doc_letto"] = True
            stato["tentativi_falliti"] = 0
            stato["messaggio"] = "Documento completo"
        else:
            stato["tentativi_falliti"] += 1
            stato["messaggio"] = ris["messaggio"] or "Metti a fuoco il documento."
            if stato["tentativi_falliti"] % TENTATIVI_PER_AVVISO_VOCALE == 1:
                parlare_fallimento = True

    if ris["completo"]:
        print(f"Documento COMPLETO: {ris['nome']} {ris['cognome']} | {ris['dati']}")
        try:
            percorso = salva_documento(frame_jpg, ris)
            with lock:
                stato["salvato"] = True
            print(f"Salvato: {percorso}.jpg / {percorso}.json")
        except Exception as errore:  # noqa: BLE001
            print(f"Salvataggio non riuscito: {errore}")
        parla(speech_config, f"Documento riconosciuto. Benvenuto {ris['nome']} {ris['cognome']}.")
    else:
        print(f"Documento non completo: {ris['messaggio']}")
        if parlare_fallimento:
            parla(speech_config, ris["messaggio"] or
                  "Non riesco a leggere il documento. Avvicinalo e tienilo a fuoco, per favore.")


def apri_webcam():
    for indice in (int(os.getenv("CAM_INDEX", "0")), 0, 1):
        cam = cv2.VideoCapture(indice)
        if cam.isOpened():
            # Risoluzione alta: piu' pixel sul documento = OCR piu' affidabile.
            cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            return cam
        cam.release()
    raise SystemExit("Impossibile aprire la webcam.")


def main():
    cfg = configura()
    metodo = scegli_metodo(cfg)
    leggi = crea_lettore(metodo, cfg)

    ascolta_attivazione(cfg["speech"])
    parla(cfg["speech"], "Webcam attivata. Mostrami il tuo documento.")
    print("Webcam attivata. Tasti: 'q' esci, 's' forza lettura, 'r' rilegge.")

    cam = apri_webcam()
    inizio = time.time()         # da qui parte il conto alla rovescia del timeout
    scaduto = False              # True se scade il minuto senza riconoscimento
    ultimo_volti = 0.0
    ultimo_doc = 0.0
    forza_doc = False

    while True:
        ok, frame = cam.read()
        if not ok:
            print("Errore nella lettura del fotogramma.")
            break
        adesso = time.time()

        # Volti in background (non blocca il video).
        with volti_lock:
            volti_in_corso = volti_stato["in_corso"]
        if not volti_in_corso and adesso - ultimo_volti >= INTERVALLO_VOLTI:
            ultimo_volti = adesso
            ok_jpg, dati = cv2.imencode(".jpg", frame)
            if ok_jpg:
                with volti_lock:
                    volti_stato["in_corso"] = True
                threading.Thread(target=worker_volti, args=(cfg["face"], dati.tobytes()), daemon=True).start()
        with volti_lock:
            volti = list(volti_stato["volti"])

        # Lettura del documento (in background), con backoff e gate di messa a fuoco.
        with lock:
            doc_letto = stato["doc_letto"]
            lettura_in_corso = stato["lettura_in_corso"]
            tentativi = stato["tentativi_falliti"]
        intervallo = min(INTERVALLO_DOCUMENTO + tentativi * 2.0, MAX_INTERVALLO_DOCUMENTO)

        if (not doc_letto and not lettura_in_corso
                and (forza_doc or adesso - ultimo_doc >= intervallo)):
            fuoco = nitidezza(frame)
            if forza_doc or fuoco >= SOGLIA_FUOCO:
                ultimo_doc = adesso
                forza_doc = False
                ok_jpg, dati = cv2.imencode(".jpg", frame)
                if ok_jpg:
                    with lock:
                        stato["lettura_in_corso"] = True
                        stato["messaggio"] = "Lettura documento in corso..."
                    threading.Thread(target=worker_documento,
                                     args=(leggi, cfg["speech"], dati.tobytes()), daemon=True).start()
            else:
                # Troppo sfocato: NON rinvio (non tocco ultimo_doc), cosi' al primo
                # frame nitido la lettura parte subito invece di aspettare l'intervallo.
                with lock:
                    stato["messaggio"] = f"Immagine sfocata: avvicina e tieni fermo (fuoco {fuoco:.0f})."

        with lock:
            snapshot = dict(stato)
        disegna(frame, volti, snapshot)
        rimasti = max(0, int(TIMEOUT_RICONOSCIMENTO - (adesso - inizio)))
        cv2.putText(frame, f"Tempo rimasto: {rimasti}s", (10, frame.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.imshow("Viso + documento", frame)

        # Auto-chiusura: documento completo -> mostro il risultato e chiudo.
        if snapshot["doc_letto"]:
            cv2.waitKey(SECONDI_PRIMA_DI_CHIUDERE * 1000)
            print("Documento completo: chiudo la webcam.")
            break

        # Timeout: scaduto il minuto senza riconoscimento completo -> chiudo.
        if adesso - inizio >= TIMEOUT_RICONOSCIMENTO:
            scaduto = True
            print("Tempo scaduto: persona non riconosciuta.")
            break

        tasto = cv2.waitKey(1) & 0xFF
        if tasto == ord("q"):
            break
        if tasto == ord("s"):
            forza_doc = True
        if tasto == ord("r"):
            with lock:
                stato.update(nome=None, cognome=None, dati={}, doc_letto=False, salvato=False,
                             messaggio="Mostra il documento alla webcam", tentativi_falliti=0)
            ultimo_doc = 0.0

    cam.release()
    cv2.destroyAllWindows()

    # Stampa finale: JSON con le informazioni ricavate dal documento.
    with lock:
        completo = stato["doc_letto"]
        risultato = dict(stato["risultato"])
    if completo:
        print("\n=== INFORMAZIONI DOCUMENTO (JSON) ===")
        print(json.dumps(risultato, ensure_ascii=False, indent=2))
    elif scaduto:
        print("\nPersona non riconosciuta (tempo scaduto).")
        parla(cfg["speech"], "Persona non riconosciuta.")
    else:
        print("\nNessun documento completo: niente da stampare.")
