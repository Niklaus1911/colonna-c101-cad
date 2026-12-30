"""Rigenera l'intero pacchetto (circa 3 minuti la prima volta, poi la metà): calcoli, modello, tavole, relazione e viewer."""

import pathlib
import subprocess
import sys

SRC = pathlib.Path(__file__).parent


def in_serie(*comandi):
    for c in comandi:
        in_parallelo(c)


def in_parallelo(*comandi):
    processi = [subprocess.Popen([sys.executable, str(SRC / c[0]), *c[1:]]) for c in comandi]
    esiti = [q.wait() for q in processi]
    if any(esiti):
        sys.exit(f"Errore in: {[c for c, e in zip(comandi, esiti) if e]}")


tavole = [["tavole.py", str(n)] for n in range(1, 8)]

in_serie(["processo.py"], ["idraulica.py"], ["meccanica.py"])  # calcoli
in_parallelo(["dettagli.py"], ["esporta.py"])  # modello 3D, sviluppi, distinta
in_serie(["interferenze.py"])  # controllo collisioni
in_parallelo(*tavole[:4])
in_parallelo(*tavole[4:], ["relazione.py"])
in_serie(["viewer_dati.py"])
