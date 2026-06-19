"""Rilevamento volti (Azure Face)."""

from util import val


def rileva_volti(face_client, immagine_jpg):
    """Ritorna la lista dei riquadri (x, y, w, h) dei volti trovati."""
    volti = face_client.detect(
        image_content=immagine_jpg,
        detection_model="detection_03",
        recognition_model="recognition_04",
        return_face_id=False,
        return_face_landmarks=False,
        return_face_attributes=None,
    )
    riquadri = []
    for volto in volti:
        box = val(volto, "face_rectangle", "faceRectangle", default={})
        riquadri.append((int(val(box, "left", "x", default=0)), int(val(box, "top", "y", default=0)),
                         int(val(box, "width", "w", default=0)), int(val(box, "height", "h", default=0))))
    return riquadri
