"""Cartelle e nomi dei file prodotti: unico punto da modificare per cambiare la struttura del progetto."""

import pathlib
import zipfile

RADICE = pathlib.Path(__file__).resolve().parent.parent
DATI = RADICE / "dati-calcolo"
MODELLO = RADICE / "modello-3d"
TAVOLE_PDF = RADICE / "tavole" / "pdf"
TAVOLE_DXF = RADICE / "tavole" / "dxf"
TAGLIO_VIROLE = RADICE / "taglio-dxf" / "virole"
TAGLIO_PIATTI = RADICE / "taglio-dxf" / "piatti"
TAGLIO_GONNA = RADICE / "taglio-dxf" / "gonna-e-cono"
DOCUMENTI = RADICE / "documenti"
VIEWER = RADICE / "viewer"
VIEWER_DATI = VIEWER / "dati"
VIEWER_TAVOLE = VIEWER / "tavole"
CACHE = RADICE / ".cache"

NOMI_TAVOLE = {
    1: "assieme-generale",
    2: "orientamento-bocchelli",
    3: "fasciame-e-saldature",
    4: "piatti-a-valvole",
    5: "gonna-e-tirafondi",
    6: "bocchelli-e-portelli",
    7: "piatti-a-camini-e-distributori",
}


def tavola(n):
    """Nome del file di una tavola, senza estensione."""
    return f"D-{n:03d}_{NOMI_TAVOLE[n]}"


def comprimi(f):
    """Crea lo ZIP accanto al file STEP (GitHub non accetta file oltre 100 MB)."""
    with zipfile.ZipFile(f.with_suffix(".zip"), "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(f, f.name)


for _c in (
    DATI,
    MODELLO,
    TAVOLE_PDF,
    TAVOLE_DXF,
    TAGLIO_VIROLE,
    TAGLIO_PIATTI,
    TAGLIO_GONNA,
    DOCUMENTI,
    VIEWER_DATI,
    VIEWER_TAVOLE,
    CACHE,
):
    _c.mkdir(parents=True, exist_ok=True)
