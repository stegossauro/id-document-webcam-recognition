"""Helper condivisi."""


def val(oggetto, *nomi, default=None):
    """Lettura 'tollerante' dei modelli Azure: a seconda della versione del
    pacchetto espongono attributi snake_case (bounding_box) o chiavi camelCase
    (boundingBox). Ritorna il primo attributo/chiave disponibile tra 'nomi'."""
    for nome in nomi:
        valore = getattr(oggetto, nome, None)
        if valore is not None:
            return valore
        try:
            if oggetto[nome] is not None:
                return oggetto[nome]
        except (TypeError, KeyError, IndexError):
            pass
    return default
