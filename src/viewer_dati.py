"""Dati accessori del viewer: posizioni valvole, dati di sintesi, tavole in WebP."""

import json, io, pymupdf
from PIL import Image
import parametri as p, dettagli
import percorsi

r = []
for t, (n, _) in dettagli.TIPI.items():
    P, R, nv = dettagli.pannelli(n)
    f = [q for a in P for q in a[5]]
    r.append(dict(t=t, xy=[round(c) for q in f for c in q]))
(percorsi.VIEWER_DATI / "valvole.json").write_text(
    "[\n" + ",\n".join(json.dumps(q, separators=(",", ":")) for q in r) + "\n]"
)
for i in range(1, 8):
    x = pymupdf.open(percorsi.TAVOLE_PDF / f"{percorsi.tavola(i)}.pdf")[0].get_pixmap(dpi=100)
    Image.frombytes("RGB", (x.width, x.height), x.samples).save(
        percorsi.VIEWER_TAVOLE / f"tavola{i}.webp", quality=72, method=6
    )
