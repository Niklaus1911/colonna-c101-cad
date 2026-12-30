# Colonna di distillazione atmosferica C-101

Progetto CAD parametrico di una colonna per la raffinazione del greggio da 100.000 barili al giorno: simulazione di processo, calcolo meccanico, modello 3D, tavole quotate e sviluppi per il taglio, tutti generati dagli stessi dati.

> [!WARNING]
> **Emesso per approvazione, non valido per costruzione.** I calcoli non vengono da software certificato e i dati di sito e di greggio sono ipotesi. Leggi [cosa manca per costruirla](#cosa-manca-per-costruirla).

![Colonna vista dall'esterno e in sezione](assets/immagini/colonna.webp)

## Da dove iniziare

| Voglio… | Apri |
|---|---|
| vedere la colonna quotata | [Tavola D-001, assieme generale](tavole/pdf/D-001_assieme-generale.pdf) |
| aprire il modello in un CAD | [C-101_assieme.zip](modello-3d/C-101_assieme.zip) (contiene lo STEP, 114 MB) |
| capire i calcoli | [Relazione di calcolo](documenti/C-101_relazione_di_calcolo.pdf) |
| avere materiali e masse | [Distinta in Excel](documenti/C-101_distinta.xlsx) o [CSV](documenti/C-101_distinta.csv) |
| esplorare il modello nel browser | [Viewer 3D](#viewer-3d) |
| cambiare una dimensione | [`src/parametri.py`](src/parametri.py), poi [rigenera](#rigenerare-il-progetto) |

## Dati principali

| Grandezza | Valore |
|---|---|
| Capacità | 100.000 barili/giorno (568 t/h) |
| Altezza alla sommità del fondo | 59,8 m |
| Diametri interni | 6.400 mm sopra, 3.600 mm in basso |
| Piatti | 49 a valvole e 3 a camini |
| Temperature | 143 °C in testa, 357 °C in zona flash, 348 °C sul fondo |
| Pressione di progetto | da 3,5 a 3,9 barg, più vuoto totale |
| Materiali | SA-516 Gr. 70N placcato 410S, Monel 400 in testa |
| Massa di acciaio e interni | 371 t |
| Massa in esercizio | 582 t |

| Prodotto | t/h | Barili/giorno |
|---|---:|---:|
| Nafta | 114,3 | 23.500 |
| Cherosene | 71,7 | 13.500 |
| Gasolio leggero | 83,6 | 15.000 |
| Gasolio pesante | 34,8 | 6.000 |
| Residuo | 263,5 | 42.000 |

## Com'è fatta dentro

| Testa e riflusso | Piatti a valvole e a camini |
|---|---|
| ![Testa della colonna in sezione](assets/immagini/testa.webp) | ![Piatti a valvole e piatto a camini](assets/immagini/piatti-e-camini.webp) |
| **Ingresso del greggio** | **Fondo e gonna** |
| ![Dispositivo di ingresso a palette](assets/immagini/ingresso-carica.webp) | ![Fondo, uscita del residuo e gonna](assets/immagini/fondo-e-gonna.webp) |

## Tavole

| N. | Contenuto | PDF | DXF |
|---|---|---|---|
| D-001 | Assieme generale | [PDF](tavole/pdf/D-001_assieme-generale.pdf) | [DXF](tavole/dxf/D-001_assieme-generale.dxf) |
| D-002 | Orientamento di bocchelli e piattaforme | [PDF](tavole/pdf/D-002_orientamento-bocchelli.pdf) | [DXF](tavole/dxf/D-002_orientamento-bocchelli.dxf) |
| D-003 | Fasciame: sviluppo e saldature | [PDF](tavole/pdf/D-003_fasciame-e-saldature.pdf) | [DXF](tavole/dxf/D-003_fasciame-e-saldature.dxf) |
| D-004 | Piatti a valvole | [PDF](tavole/pdf/D-004_piatti-a-valvole.pdf) | [DXF](tavole/dxf/D-004_piatti-a-valvole.dxf) |
| D-005 | Gonna, piastra di base e tirafondi | [PDF](tavole/pdf/D-005_gonna-e-tirafondi.pdf) | [DXF](tavole/dxf/D-005_gonna-e-tirafondi.dxf) |
| D-006 | Bocchelli e portelli | [PDF](tavole/pdf/D-006_bocchelli-e-portelli.pdf) | [DXF](tavole/dxf/D-006_bocchelli-e-portelli.dxf) |
| D-007 | Piatti a camini, ingresso carica, distributori | [PDF](tavole/pdf/D-007_piatti-a-camini-e-distributori.pdf) | [DXF](tavole/dxf/D-007_piatti-a-camini-e-distributori.dxf) |

## Struttura delle cartelle

```text
├── documenti/       relazione di calcolo e distinta materiali
├── tavole/          7 tavole quotate
│   ├── pdf/
│   └── dxf/
├── modello-3d/      STEP compressi: assieme e piatti tipo S2 e C2
├── taglio-dxf/      sviluppi in scala 1:1 per l'officina
│   ├── virole/        V1 (in basso) … V17 (in alto)
│   ├── piatti/        S = scarico laterale, C = scarico centrale
│   └── gonna-e-cono/
├── viewer/          pagina 3D interattiva
├── dati-calcolo/    risultati numerici in JSON
├── src/             codice che genera tutto
└── assets/          immagini di questa pagina
```

I tipi di piatto seguono la zona: 1 per i piatti 1-15, 2 per i 16-43, 3 per i 44-49.

## Viewer 3D

Il browser blocca la pagina se la apri con un doppio clic: serve un piccolo server locale.

```sh
python3 -m http.server --directory viewer 8000
```

Poi apri <http://localhost:8000>. Puoi ruotare la colonna, sezionarla, accendere i singoli gruppi, colorare i piatti per temperatura o flooding e toccare un pezzo per vederne i dati. Serve una connessione a internet per caricare la libreria three.js.

## Rigenerare il progetto

Serve Python 3.12 e [uv](https://docs.astral.sh/uv/). La prima generazione dura circa 3 minuti, le successive la metà.

```sh
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python src/genera_tutto.py
```

Su Windows l'ultimo comando è `.venv\Scripts\python src\genera_tutto.py`.

| File in `src/` | Cosa fa |
|---|---|
| `parametri.py` | dimensioni e scelte di progetto: si modifica questo |
| `percorsi.py` | cartelle e nomi dei file prodotti |
| `genera_tutto.py` | lancia tutti i passaggi nell'ordine giusto |
| `processo.py` | simulazione della colonna, stadio per stadio |
| `idraulica.py` | flooding, perdite di carico e downcomer dei piatti |
| `meccanica.py` | spessori, aperture, vuoto, vento, sisma, tirafondi |
| `cad.py` | costruzione dei 556 componenti 3D |
| `esporta.py` | STEP, mesh del viewer, distinta |
| `dettagli.py` | piatti forati e sviluppi per il taglio |
| `interferenze.py` | ricerca di collisioni fra i componenti |
| `tavole.py` | tavole in DXF e PDF |
| `relazione.py` | relazione di calcolo |
| `viewer_dati.py` | posizione delle valvole e anteprime delle tavole nel viewer |
| `anteprima.py` | render di controllo, da lanciare a parte |

## Verifiche svolte

- **Processo:** i bilanci di massa ed energia chiudono con errore inferiore a 10⁻⁹ %.
- **Idraulica:** flooding massimo 81 %, contro un limite di 82 %.
- **Meccanica:** tutte le verifiche rientrano nei limiti. Metodi: ASME VIII Div. 1, EN 1991-1-4 per il vento, NTC 2018 per il sisma.
- **Modello:** nessuna interferenza sopra 20 cm³ su 2.449 coppie di componenti controllate.

## Cosa manca per costruirla

1. **Firma e certificazione:** ingegnere abilitato, ricalcolo con software validato, conformità PED 2014/68/UE con Organismo Notificato.
2. **Dati reali:** analisi del greggio, vento, sisma e suolo del sito. Le tensioni ammissibili dei materiali vengono da letteratura e vanno confrontate con ASME II-D.
3. **Vibrazioni da vento:** gli spoiler in alto sono interrotti da piattaforme e bocchelli. La loro efficacia va dimostrata con uno studio dedicato: è il punto tecnico più critico.
4. **Fondo superiore sotto vuoto:** regge 1,03 bar contro 1,013 richiesti, un margine minimo.
5. **Impianto e fornitori:** carichi delle tubazioni, HAZOP, fondazione, procedure di saldatura, conferma dei piatti dal fornitore.
