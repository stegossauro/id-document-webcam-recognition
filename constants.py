"""Costanti condivise + super-prompt (nessuna dipendenza interna)."""

from pathlib import Path

# Attivazione vocale.
PAROLE_ATTIVAZIONE = ("attiva", "apri", "accendi", "webcam", "telecamera", "via", "start")

# Lettore documento. Su questo account l'unico modello OpenAI deployato e'
# o4-mini, poco affidabile con le immagini reali: quindi di default si usa l'OCR
# di Azure Vision. Per usare un LLM vision: deploy di gpt-4o, nome in AI_MODEL e
# PREFERISCI_OPENAI = True.
PREFERISCI_OPENAI = False

# Tempo massimo per riconoscere tutto: scaduto questo, la webcam si chiude e
# Isabella dice "persona non riconosciuta".
TIMEOUT_RICONOSCIMENTO = 60.0

# Throttle e backoff dei tentativi di lettura del documento.
INTERVALLO_DOCUMENTO = 3.0       # intervallo base tra due tentativi
MAX_INTERVALLO_DOCUMENTO = 15.0  # tetto del backoff dopo fallimenti consecutivi
INTERVALLO_VOLTI = 1.5           # ogni quanto rilevare i volti
TENTATIVI_PER_AVVISO_VOCALE = 3  # Isabella avvisa ogni N fallimenti, non sempre

# Sotto questa nitidezza il frame e' considerato sfocato e NON viene inviato.
# (varianza del Laplaciano: piu' alta = piu' a fuoco. Da tarare sulla tua webcam:
# se vedi sempre "Immagine sfocata" e non legge mai, abbassala.)
SOGLIA_FUOCO = 40.0

# Quanti secondi mostrare il risultato finale prima di chiudere la webcam.
SECONDI_PRIMA_DI_CHIUDERE = 3

# Dove salvare crop + dati dei documenti letti.
CARTELLA_SALVATAGGI = Path(__file__).resolve().parent / "documenti_letti"

# Colori OpenCV (BGR).
BLU = (255, 0, 0)
VERDE = (0, 200, 0)
ARANCIO = (0, 165, 255)
GRIGIO = (180, 180, 180)

# Prompt severo per il lettore OpenAI vision.
SUPER_PROMPT = (
    "Sei un sistema di lettura di documenti (carta d'identita', patente, passaporto, "
    "carta di credito) da un fotogramma di webcam. Ricevi UNA immagine.\n"
    "Estrai SOLO cio' che leggi con certezza dall'immagine: non inventare e non dedurre.\n"
    "Regole:\n"
    "- Se l'immagine e' sfocata, lontana, tagliata o con riflessi che impediscono di "
    "leggere i campi, metti \"leggibile\": false e in \"messaggio\" di' in italiano cosa "
    "correggere (es. 'avvicina il documento', 'riduci i riflessi', 'inquadra tutto il documento').\n"
    "- Metti \"completo\": true SOLO quando hai letto in modo chiaro e sicuro TUTTI i campi "
    "chiave: per una carta d'identita' nome, cognome, numero del documento, data di nascita e "
    "data di scadenza; per una carta di credito il titolare, il numero e la scadenza. "
    "Se anche un solo campo chiave non e' leggibile, \"completo\": false.\n"
    "- Lascia null i campi non leggibili.\n"
    "- Rispondi ESCLUSIVAMENTE con questo JSON, senza altro testo:\n"
    '{"tipo_documento": "...", "nome": "...|null", "cognome": "...|null", '
    '"numero_documento": "...|null", "data_nascita": "...|null", '
    '"data_scadenza": "...|null", "leggibile": true|false, "completo": true|false, '
    '"messaggio": "<breve frase in italiano>"}'
)
