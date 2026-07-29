"""Disegno sul fotogramma + stima della messa a fuoco."""

import cv2

from constants import BLU, VERDE, ARANCIO, GRIGIO


def nitidezza(frame):
    """Varianza del Laplaciano: stima quanto il frame e' a fuoco."""
    grigio = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(grigio, cv2.CV_64F).var()


def _banner(frame, testo, x, y_alto, colore):
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), base = cv2.getTextSize(testo, font, 0.7, 2)
    x, y_alto = max(0, x), max(0, y_alto)
    cv2.rectangle(frame, (x, y_alto), (x + tw + 12, y_alto + th + base + 10), colore, -1)
    cv2.putText(frame, testo, (x + 6, y_alto + th + 4), font, 0.7, (0, 0, 0), 2, cv2.LINE_AA)


def _pannello(frame, righe, colore):
    font = cv2.FONT_HERSHEY_SIMPLEX
    larghezza = max(cv2.getTextSize(t, font, 0.6, 2)[0][0] for t in righe) + 20
    cv2.rectangle(frame, (10, 10), (10 + larghezza, 18 + 28 * len(righe)), (0, 0, 0), -1)
    for i, testo in enumerate(righe):
        cv2.putText(frame, testo, (20, 38 + i * 28), font, 0.6, colore, 2, cv2.LINE_AA)


def disegna(frame, volti, snapshot):
    """Disegna i volti (col nome sotto, a documento letto) e il pannello dati."""
    doc_letto = snapshot["doc_letto"]
    nome, cognome = snapshot["nome"], snapshot["cognome"]
    for (x, y, w, h) in volti:
        cv2.rectangle(frame, (x, y), (x + w, y + h), BLU, 2)
        if doc_letto:
            _banner(frame, f"{nome} {cognome}", x, y + h + 6, VERDE)

    colore = VERDE if doc_letto else (GRIGIO if snapshot["lettura_in_corso"] else ARANCIO)
    stato_riga = "Lettura documento in corso..." if snapshot["lettura_in_corso"] else snapshot["messaggio"]
    righe = [stato_riga, f"Nome:    {nome or '...'}", f"Cognome: {cognome or '...'}"]
    if doc_letto:
        righe.append("Dati salvati" if snapshot["salvato"] else "Salvataggio...")
    _pannello(frame, righe, colore)
