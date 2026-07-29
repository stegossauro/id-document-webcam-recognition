"""Lettori del documento e selezione automatica.

Tre implementazioni con la STESSA interfaccia leggi(frame_jpg) -> dizionario:
    {tipo, nome, cognome, numero_documento, data_nascita, data_scadenza,
     leggibile, completo, messaggio, dati}
  - ocr    : Azure Vision READ + parsing (default, robusto col testo italiano)
  - di     : Azure Document Intelligence (prebuilt-idDocument)
  - openai : modello vision OpenAI col super-prompt (se c'e' un deployment vision)
"""

import re
import json
import base64

import cv2
from azure.ai.vision.imageanalysis.models import VisualFeatures

from util import val
from constants import PREFERISCI_OPENAI, SUPER_PROMPT


def risultato_vuoto(messaggio):
    return {"tipo": None, "nome": None, "cognome": None, "numero_documento": None,
            "data_nascita": None, "data_scadenza": None, "leggibile": False,
            "completo": False, "messaggio": messaggio, "dati": {}}


# --- Azure Document Intelligence -------------------------------------------
def _campo(campi, nome):
    campo = campi.get(nome)
    if campo is not None and campo.value:
        return str(campo.value).strip()
    return None


def leggi_con_di(doc_client, immagine_jpg):
    """Azure Document Intelligence (prebuilt-idDocument)."""
    poller = doc_client.begin_analyze_document("prebuilt-idDocument", document=immagine_jpg)
    risultato = poller.result()
    documenti = list(risultato.documents) if risultato.documents else []
    print(f"[debug] Document Intelligence: {len(documenti)} documento/i.")
    if not documenti:
        return risultato_vuoto("Documento non rilevato: avvicinalo e mettilo a fuoco.")

    doc = documenti[0]
    dati = {k: _campo(doc.fields, k) for k in doc.fields if _campo(doc.fields, k)}
    print(f"[debug] campi letti -> {dati}")
    nome = _campo(doc.fields, "FirstName")
    cognome = _campo(doc.fields, "LastName")
    completo = bool(nome and cognome)
    return {
        "tipo": getattr(doc, "doc_type", None),
        "nome": nome, "cognome": cognome,
        "numero_documento": _campo(doc.fields, "DocumentNumber"),
        "data_nascita": _campo(doc.fields, "DateOfBirth"),
        "data_scadenza": _campo(doc.fields, "DateOfExpiration"),
        "leggibile": True, "completo": completo, "dati": dati,
        "messaggio": "Documento letto" if completo else "Nome/Cognome non chiari: metti a fuoco.",
    }


# --- OpenAI vision ----------------------------------------------------------
def _estrai_json(testo):
    """Ripulisce eventuali ``` e prende il primo oggetto JSON."""
    testo = testo.strip().strip("`")
    if testo.lower().startswith("json"):
        testo = testo[4:]
    inizio, fine = testo.find("{"), testo.rfind("}")
    return json.loads(testo[inizio:fine + 1]) if inizio != -1 and fine != -1 else {}


def leggi_con_openai(client, model, immagine_jpg):
    """Modello vision OpenAI con il super-prompt: decide lui quando e' completo."""
    b64 = base64.b64encode(immagine_jpg).decode()
    risposta = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SUPER_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": "Leggi il documento nell'immagine."},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
            ]},
        ],
    )
    dati = _estrai_json(risposta.choices[0].message.content)
    print(f"[debug] OpenAI -> {dati}")
    return {
        "tipo": dati.get("tipo_documento"),
        "nome": dati.get("nome"), "cognome": dati.get("cognome"),
        "numero_documento": dati.get("numero_documento"),
        "data_nascita": dati.get("data_nascita"),
        "data_scadenza": dati.get("data_scadenza"),
        "leggibile": bool(dati.get("leggibile")),
        "completo": bool(dati.get("completo")),
        "messaggio": dati.get("messaggio") or "",
        "dati": dati,
    }


# --- OCR (Azure Vision READ) + parsing Nome/Cognome ------------------------
ETICHETTE_COGNOME = ("cognome", "surname")
ETICHETTE_NOME = ("given names", "given name", "first name", "nome", "name")


def _e_etichetta(testo):
    """True se la riga e' un'etichetta di campo nome/cognome (non un valore)."""
    bassa = testo.lower()
    return any(k in bassa for k in ETICHETTE_COGNOME + ETICHETTE_NOME)


def _ripulisci_valore(testo):
    """Toglie eventuali etichette rimaste sulla riga e i separatori."""
    testo = re.sub(r"(?i)(cognome|surname|given names?|first name|nome|name)", " ", testo)
    return testo.strip(" :/-\t").strip()


def _sembra_nome(testo):
    """Accetta solo stringhe prevalentemente alfabetiche (nomi/cognomi)."""
    senza_spazi = testo.replace(" ", "")
    if len(senza_spazi) < 2:
        return False
    lettere = re.findall(r"[A-Za-zÀ-ÿ']", senza_spazi)
    return len(lettere) >= 0.6 * len(senza_spazi)


def _valore_etichetta(righe, i, chiavi):
    """Valore di un campo: prima sulla stessa riga dopo l'etichetta, altrimenti
    sulle 1-2 righe successive (saltando altre etichette)."""
    bassa = righe[i].lower()
    for k in chiavi:
        pos = bassa.find(k)
        if pos != -1:
            resto = _ripulisci_valore(righe[i][pos + len(k):])
            if _sembra_nome(resto):
                return resto.upper()
    for j in range(i + 1, min(i + 3, len(righe))):
        cand = righe[j].strip()
        if cand and not _e_etichetta(cand) and _sembra_nome(_ripulisci_valore(cand)):
            return _ripulisci_valore(cand).upper()
    return None


def _parse_nome_cognome(righe):
    """Estrae (nome, cognome) dalle righe OCR cercando le etichette del documento."""
    nome = cognome = None
    for i, riga in enumerate(righe):
        bassa = riga.lower()
        if cognome is None and any(k in bassa for k in ETICHETTE_COGNOME):
            cognome = _valore_etichetta(righe, i, ETICHETTE_COGNOME)
        elif nome is None and any(k in bassa for k in ETICHETTE_NOME) \
                and not any(k in bassa for k in ETICHETTE_COGNOME):
            nome = _valore_etichetta(righe, i, ETICHETTE_NOME)
    return nome, cognome


def _righe_ocr(image_client, immagine_jpg):
    """Tutte le righe di testo lette dall'OCR di Azure Vision."""
    risultato = image_client.analyze(image_data=immagine_jpg, visual_features=[VisualFeatures.READ])
    righe = []
    read = getattr(risultato, "read", None)
    for blocco in (val(read, "blocks", default=[]) if read else []):
        for linea in (val(blocco, "lines", default=[]) or []):
            testo = val(linea, "text", default="")
            if testo:
                righe.append(testo)
    return righe


def leggi_con_ocr(image_client, immagine_jpg):
    """Lettore predefinito: OCR + parsing di Nome/Cognome."""
    righe = _righe_ocr(image_client, immagine_jpg)
    print(f"[debug] OCR ({len(righe)} righe): {righe}")
    nome, cognome = _parse_nome_cognome(righe)
    completo = bool(nome and cognome)
    if completo:
        messaggio = "Documento letto"
    elif not righe:
        messaggio = "Documento non leggibile: avvicinalo e mettilo a fuoco."
    else:
        messaggio = "Non trovo Nome/Cognome: mostra il lato con i dati."
    return {
        "tipo": "documento (OCR)", "nome": nome, "cognome": cognome,
        "numero_documento": None, "data_nascita": None, "data_scadenza": None,
        "leggibile": bool(righe), "completo": completo, "messaggio": messaggio,
        "dati": {"nome": nome, "cognome": cognome, "righe_ocr": righe},
    }


# --- selezione del lettore --------------------------------------------------
def scegli_metodo(cfg):
    """Sceglie il lettore: OpenAI vision se preferito e raggiungibile, altrimenti
    OCR di Azure Vision (default, robusto per il testo italiano)."""
    if PREFERISCI_OPENAI and cfg["openai"] and cfg["openai_model"]:
        try:
            import numpy as np
            prova = np.full((48, 80, 3), 255, np.uint8)
            cv2.putText(prova, "OK", (8, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
            _, buf = cv2.imencode(".jpg", prova)
            leggi_con_openai(cfg["openai"], cfg["openai_model"], buf.tobytes())
            print(f"Lettore documento: OpenAI vision ({cfg['openai_model']}).")
            return "openai"
        except Exception as errore:  # noqa: BLE001
            print(f"OpenAI vision non disponibile ({type(errore).__name__}): uso l'OCR di Azure Vision.")
    print("Lettore documento: Azure Vision OCR (READ).")
    return "ocr"


def crea_lettore(metodo, cfg):
    """Ritorna una funzione leggi(frame_jpg) -> dizionario uniforme."""
    if metodo == "openai":
        return lambda jpg: leggi_con_openai(cfg["openai"], cfg["openai_model"], jpg)
    if metodo == "di":
        return lambda jpg: leggi_con_di(cfg["doc"], jpg)
    return lambda jpg: leggi_con_ocr(cfg["image"], jpg)
