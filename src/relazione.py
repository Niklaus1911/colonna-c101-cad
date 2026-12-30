"""Relazione tecnica di calcolo (PDF) dai risultati JSON."""

import json, io
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import *
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import parametri as p
import percorsi
from percorsi import DATI as OUT

F = lambda n: json.load(open(OUT / n))
PR, I, M, X, MS = F("processo.json"), F("idraulica.json"), F("meccanica.json"), F("interferenze.json"), F("masse.json")
d = matplotlib.get_data_path() + "/fonts/ttf/"
pdfmetrics.registerFont(TTFont("B", d + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("BB", d + "DejaVuSans-Bold.ttf"))
INK = colors.HexColor("#1d2429")
ST = lambda n, **k: ParagraphStyle(n, fontName=k.pop("f", "B"), textColor=INK, **k)
H1, H2, T, S = (
    ST("h1", f="BB", fontSize=14, leading=18, spaceBefore=12, spaceAfter=5),
    ST("h2", f="BB", fontSize=10, leading=13, spaceBefore=9, spaceAfter=3),
    ST("t", fontSize=8.6, leading=12.4, spaceAfter=5),
    ST("s", fontSize=7, leading=9),
)
E = []
h1 = lambda t: E.append(Paragraph(t, H1))
h2 = lambda t: E.append(Paragraph(t, H2))
tx = lambda t: E.append(Paragraph(t, T))


def tab(head, rows, w=None, fs=7):
    P = lambda c, b=False: Paragraph(
        str(c), ParagraphStyle("c", fontName="BB" if b else "B", fontSize=fs, leading=fs + 2, textColor=INK)
    )
    t = Table(
        [[P(c, True) for c in head]] + [[P(c) for c in r] for r in rows],
        colWidths=[q * mm for q in w] if w else None,
        repeatRows=1,
    )
    t.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#c9ced1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 1.6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    E.append(t)
    E.append(Spacer(1, 6))


plt.rcParams.update(
    {
        "font.size": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#8a9196",
        "axes.grid": True,
        "grid.color": "#e6e9eb",
        "axes.axisbelow": True,
        "xtick.color": "#4b555b",
        "ytick.color": "#4b555b",
    }
)
C1, C2 = "#257de0", "#f47230"


def fig(f, w=170):
    b = io.BytesIO()
    f.savefig(b, dpi=200, bbox_inches="tight")
    plt.close(f)
    b.seek(0)
    im = Image(b)
    r = im.imageHeight / im.imageWidth
    im.drawWidth, im.drawHeight = w * mm, w * mm * r
    E.append(im)
    E.append(Spacer(1, 5))


n0, n1 = (lambda x: f"{x:,.0f}".replace(",", "\u202f")), (lambda x: f"{x:.1f}")
n2 = lambda x: f"{x:.2f}"
ok = lambda u: f"{u:.2f} {'✓' if u <= 1 else '✗ NON VERIFICATO'}"
b = PR["base"]
v = PR["verifica"]
tr = I["piatti"]
dy = M["dinamica"]
es = dy["esercizio"]
E += [
    Paragraph(
        "C-101 — Colonna di distillazione atmosferica del grezzo",
        ST("tt", f="BB", fontSize=19, leading=24, spaceAfter=4),
    ),
    Paragraph(
        f"Relazione di calcolo di processo, idraulica e meccanica — Rev. {p.REV} — emessa per approvazione, non valida per costruzione",
        T,
    ),
]
tab(
    ["Grandezza", "Valore", "Grandezza", "Valore"],
    [
        [
            "Capacità",
            f"{n0(b['bpsd'])} BPSD ({b['kgh'] / 1000:.0f} t/h)",
            "Altezza totale (fondo sup.)",
            f"{n0(p.H_TOT)} mm",
        ],
        ["Grezzo", f"API {b['API']}, K<sub>UOP</sub> {b['KW']:.2f}", "TL–TL", f"{n0(p.TTL - p.BTL)} mm"],
        ["Diametri interni", f"{p.D1:.0f} / {p.D2:.0f} mm", "Piatti", "49 a valvole + 3 a camini"],
        [
            "Progetto",
            "3,5–3,9 barg e vuoto totale; 260/330/390 °C",
            "Massa acciaio",
            f"{sum(q for g, q in MS.items() if 'esclus' not in g and 'Coib' not in g):.0f} t",
        ],
        [
            "Flooding massimo",
            f"{max(max(q['flood_fair'], q['flood_glitsch']) for q in tr):.0f} %",
            "Utilizzo max vento e sisma",
            n2(max(q["uso"] for q in M["tensioni"])),
        ],
    ],
    [32, 58, 40, 40],
    7.6,
)
h1("1. Stato del progetto e cosa manca per costruire")
tx(
    "Il pacchetto è un progetto di base/dettaglio coerente: geometria, calcoli, tavole e modello derivano dagli stessi parametri. Non sostituisce le attività che la legge riserva a soggetti abilitati. Prima dell'ordine dei materiali servono:"
)
for q in [
    "Verifica e firma di un ingegnere abilitato; calcolo ufficiale con software validato (PV Elite, Compress o equivalente) sull'edizione contrattuale di ASME II/VIII oppure EN 13445. I valori di S, Sy ed E usati qui sono di letteratura tecnica e vanno riscontrati sulla II-D.",
    "Valutazione di conformità PED 2014/68/UE (categoria IV per volume, pressione e fluido gruppo 1) con Organismo Notificato, ATEX, HAZOP/SIL e dimensionamento PSV.",
    "Simulazione con assay reale del grezzo e simulatore commerciale (qui: assay tipo Arabian Light); rating dei piatti da parte del fornitore.",
    "Dati di sito: vento, sisma, geotecnica, MDMT. Qui sono assunti: vb 28 m/s, cat. II, ag 0,25 g, suolo C.",
    "Flessibilità delle tubazioni e carichi sui bocchelli (WRC 537/FEM); FEM locale di cono, gonna e zona calda (gradiente termico, fatica).",
    "Studio dedicato del distacco dei vortici (§5.4): gli spoiler sono interrotti da piattaforme e bocchelli e la loro efficacia reale va confermata.",
    "WPS/PQR, WPQ, piano di controllo qualità, piano di sollevamento e fondazione.",
]:
    E.append(Paragraph("• " + q, ParagraphStyle("li", parent=T, leftIndent=10, firstLineIndent=-7, spaceAfter=2.5)))
h1("2. Processo")
tx(
    f"Simulazione rigorosa MESH sviluppata ad hoc: {len(PR['componenti']['tb'])} pseudo-componenti da curva TBP, 24 stadi teorici in colonna e 2 per ciascuno dei tre stripper laterali, 3 pumparound, K ideali con tensioni di vapore Lee-Kesler, vapore d'acqua inerte. Residuo massimo {v['residuo_max']:.0e}; chiusura di massa {v['chiusura_massa_pct']:.1e} %, di energia {v['chiusura_energia_pct']:.1e} %. L'accuratezza resta quella dei modelli K ideali e dell'assay: scostamenti di ±5 °C sui profili sono normali."
)
tab(
    ["Prodotto", "t/h", "BPSD", "API", "T uscita °C", "TBP 5 %", "50 %", "95 %", "D86 95 %"],
    [
        [k, n1(q["kgh"] / 1000), n0(q["bpsd"]), n1(q["API"]), f"{q['T']:.0f}"]
        + [f"{q['TBP'][a]:.0f}" for a in ("5", "50", "95")]
        + [f"{q['D86']['95']:.0f}" if k != "residuo" else "–"]
        for k, q in PR["prodotti"].items()
    ],
    [24] + [18] * 8,
)
t = PR["testa"]
tab(
    ["Voce", "Valore", "Voce", "Valore"],
    [
        [
            "T testa / rugiada acqua",
            f"{t['T']:.0f} / {t['T_rugiada_acqua']:.0f} °C",
            "Condensatore di testa",
            f"{t['Qcond_MW']:.1f} MW",
        ],
        [
            "Riflusso",
            f"{t['riflusso_m3h']:.0f} m³/h (R/D {t['rapporto_riflusso']:.2f})",
            "P bolla accumulatore 42 °C",
            f"{t['P_bolla_drum']:.2f} bara < {b['P_drum']:.2f}",
        ],
        ["Temperatura uscita forno", f"{b['COT']:.0f} °C", "Overflash", f"{v['overflash_vol_pct']:.1f} % vol"],
    ]
    + [
        [
            f"PA {k}",
            f"{q['MW']:.0f} MW, {q['m3hT']:.0f} m³/h",
            "T prelievo → ritorno",
            f"{q['Tout']:.0f} → {q['Tin']:.0f} °C",
        ]
        for k, q in PR["pumparound"].items()
    ],
    [42, 45, 45, 38],
)
f, a = plt.subplots(1, 2, figsize=(8.2, 3.5))
st = [s for s in PR["stadi"] if "Stripper" not in s["sezione"]]
x = [s["stadio"] for s in st]
a[0].plot([s["T"] for s in st], x, color=C1, lw=2)
a[0].invert_yaxis()
a[0].set_xlabel("Temperatura, °C")
a[0].set_ylabel("Stadio teorico (1 = testa)")
a[0].set_title("Temperatura", loc="left", fontsize=9, weight="bold")
a[1].plot([s["V_kgh"] / 1000 for s in st], x, color=C1, lw=2, label="Vapore")
a[1].plot([s["L_kgh"] / 1000 for s in st], x, color=C2, lw=2, label="Liquido (con pumparound)")
a[1].invert_yaxis()
a[1].set_xlabel("Portata, t/h")
a[1].legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
a[1].set_title("Carichi interni", loc="left", fontsize=9, weight="bold")
fig(f)
h1("3. Idraulica dei piatti")
tx(
    "Flooding con correlazione di Fair (fattore di sistema 0,90; 0,85 nei pumparound) e controllo tipo Glitsch 4900. Criteri: flooding ≤ 82 %, downcomer ≤ 80 %, tempo di residenza circa 3 s, stramazzo ≤ 110 m³/h·m."
)
f, a = plt.subplots(figsize=(8.2, 2.5))
a.bar([q["piatto"] for q in tr], [max(q["flood_fair"], q["flood_glitsch"]) for q in tr], color=C1, width=0.72)
a.axhline(82, color="#4b555b", lw=1)
a.text(49.6, 83.5, "limite 82 %", ha="right", fontsize=7.5, color="#4b555b")
a.set_xlabel("Piatto")
a.set_ylabel("Flooding, %")
a.set_xlim(0.3, 49.8)
a.grid(axis="x", visible=False)
fig(f)
sel = [1, 5, 12, 14, 15, 16, 25, 27, 28, 29, 36, 37, 39, 40, 43, 44, 45, 49]
tab(
    ["Piatto", "Sezione", "T °C", "V m³/s", "L m³/h", "Flood %", "Δp mbar", "Stramazzo m³/h·m", "DC %", "τ s"],
    [
        [
            q["piatto"],
            q["sezione"],
            f"{q['T']:.0f}",
            n1(q["V_m3s"]),
            n0(q["L_m3h"]),
            f"{max(q['flood_fair'], q['flood_glitsch']):.0f}",
            n1(q["dp_mbar"]),
            f"{q['carico_stramazzo']:.0f}",
            f"{q['backup_pct']:.0f}",
            n1(q["tau_dc"]),
        ]
        for q in tr
        if q["piatto"] in sel
    ],
    [14, 26, 14, 16, 17, 16, 17, 26, 13, 12],
)
tx(
    f"Tempo di residenza minimo {min(q['tau_dc'] for q in tr):.1f} s: sotto 3 s nei piatti a scarico centrale dello stripping, accettabile per residuo poco schiumogeno, da confermare col fornitore. Perdita di carico totale testa–flash {I['dp_tot_mbar']:.0f} mbar (assunta in simulazione {43 * 6.3:.0f} mbar). Ritenzione residuo sul fondo {I['fondo']['t_ritenzione_min']:.1f} min fra LLL e HLL."
)
h2("Bocchelli di processo")
tab(
    ["Tag", "Servizio", "NPS", "kg/h", "v m/s", "ρv² Pa"],
    [[q["tag"], q["servizio"], q["nps"], n0(q["kgh"]), n2(q["u"]), n0(q["rhov2"])] for q in I["bocchelli"]],
    [14, 80, 14, 22, 18, 20],
)
h1("4. Pressione interna, vuoto, aperture")
tab(
    ["Parte", "P MPa", "T °C", "S MPa", "t rich. mm", "t adott. mm", "Utilizzo"],
    [
        [
            q["parte"],
            f"{q['P_MPa']:.3f}",
            f"{q['T']:.0f}",
            f"{q['S']:.0f}",
            n1(q["t_rich"]),
            f"{q['t_adottato']:.0f}",
            ok(q["uso"]),
        ]
        for q in M["pressione"]
    ],
    [56, 18, 16, 17, 20, 21, 22],
)
tx(
    "Formule UG-27, UG-32, App. 1-4 con E = 1,0. La placcatura da 3 mm è il sovrametallo di corrosione e non è resistente. Gli spessori sono governati da vuoto, vento e sisma, non dalla pressione interna."
)
h2("Vuoto totale a 200 °C (UG-28, UG-29, UG-33)")
tab(
    ["Elemento", "Campo mm", "Pa bar", "I rich. cm⁴", "I disp. cm⁴"],
    [
        [
            a["tag"] + f" (EL {a['z']:.0f})",
            n0(a["L_sup"]),
            n2(a["Pa_bar"]),
            n0(a["I_rich"] / 1e4),
            n0(a["I_disp"] / 1e4),
        ]
        for a in M["anelli"]
    ]
    + [[a["parte"], n0(a["L"]), n2(a["Pa_bar"]), "–", "–"] for a in M["vuoto"]],
    [50, 26, 24, 30, 30],
)
tx(
    "Richiesto Pa ≥ 1,013 bar. Il fattore B deriva da un'approssimazione analitica, pensata per stare sotto la carta CS-2, non dalla carta stessa: il fondo superiore ha margine minimo (Pa 1,03 bar) e va ricontrollato per primo sulla carta ufficiale."
)
h2("Giunzioni cono–cilindro (App. 1-5)")
tab(
    ["Giunto", "Δ °", "Q N/mm", "A rich. mm²", "A disp. mm²", "Utilizzo"],
    [
        [g["giunto"], n1(g["Delta"]), n0(g["Q"]), n0(g["A_rich"]), n0(g["A_disp"]), ok(g["A_rich"] / g["A_disp"])]
        for g in M["giunzioni_cono"]
    ],
    [46, 18, 24, 28, 28, 24],
)
h2("Rinforzo aperture (UG-37)")
tab(
    ["Tag", "NPS", "t rich.", "A rich. mm²", "A disp. mm²", "Piastra Ø×sp.", "Utilizzo"],
    [
        [
            q["tag"],
            q["nps"],
            n1(q["tr"]),
            n0(q["A_rich"]),
            n0(q["A_disp"]),
            f"{q['pad_od']:.0f}×{q['pad_t']:.0f}" if q["pad_od"] else "–",
            ok(q["uso"]),
        ]
        for q in M["bocchelli"]
        if q["nps"] > 3
    ],
    [16, 14, 18, 28, 28, 32, 24],
)
h1("5. Vento, sisma, stabilità")
h2("5.1 Azioni alla base")
tab(
    ["Condizione", "T1 s", "Massa t", "V vento kN", "M vento MNm", "V sisma kN", "M sisma MNm", "Freccia vento mm"],
    [
        [
            k,
            n2(dy[k]["T"][0]),
            n0(dy[k]["massa_t"]),
            n0(dy[k]["V_vento"][0] / 1e3),
            n1(dy[k]["M_vento"][0] / 1e6),
            n0(dy[k]["V_sisma"][0] / 1e3) if "V_sisma" in dy[k] else "–",
            n1(dy[k]["M_sisma"][0] / 1e6) if "M_sisma" in dy[k] else "–",
            n0(dy[k]["freccia"]),
        ]
        for k in ("montaggio", "vuoto", "esercizio", "collaudo")
    ],
    [23, 14, 18, 22, 25, 22, 25, 22],
)
tx(
    f"Mensola a masse concentrate (circa 230 elementi). Vento EN 1991-1-4 con c<sub>s</sub>c<sub>d</sub> calcolato; sisma con spettro NTC 2018, analisi modale su 6 modi (massa partecipante {es['massa_part'] * 100:.0f} %), q = 1,5. Vento e sisma non sono sommati. Collaudo con 33 % del vento."
)
h2("5.2 Tensioni longitudinali (condizione peggiore per sezione)")
w = {}
for q in M["tensioni"]:
    if q["sezione"] not in w or q["uso"] > w[q["sezione"]]["uso"]:
        w[q["sezione"]] = q
tab(
    ["Sezione", "Caso", "Governa", "M MNm", "Traz./amm. MPa", "Compr./amm. MPa", "Utilizzo"],
    [
        [
            q["sezione"],
            q["caso"],
            q["governa"],
            n1(q["M_MNm"]),
            f"{q['traz']:.0f} / {q['amm_traz']:.0f}",
            f"{q['compr']:.0f} / {q['amm_compr']:.0f}",
            ok(q["uso"]),
        ]
        for q in w.values()
    ],
    [52, 20, 18, 16, 27, 28, 18],
)
h2("5.3 Base e tirafondi")
B = M["base"]
tab(
    ["Verifica", "Calcolato", "Ammissibile / adottato"],
    [
        ["Tirafondi 36×M64 SA-193 B7", f"{B['F_max_kN']:.0f} kN, {B['sigma_max']:.0f} MPa", f"{B['amm']:.0f} MPa"],
        ["Pressione sul calcestruzzo", f"{B['pressione_cls']:.1f} MPa", "14,2 MPa"],
        ["Piastra di base", f"{B['t_base_rich']:.0f} mm", f"{B['t_base']:.0f} mm"],
        ["Anello sedie", f"{B['t_sedia_rich']:.0f} mm", f"{B['t_sedia']:.0f} mm"],
        ["Saldatura gonna–fondo", f"{B['saldatura']['gola_rich']:.0f} mm", f"{p.T_SKIRT:.0f} mm"],
    ],
    [60, 45, 50],
)
q = dy["vortex"]
h2("5.4 Distacco dei vortici (EN 1991-1-4, all. E)")
tx(
    f"Velocità critica {q['v_critica']:.1f} m/s contro soglia {q['soglia']:.1f} m/s: il fenomeno è <b>rilevante</b>. Senza dispositivi l'ampiezza teorica in testa è {q['y_senza_mm']:.0f} mm e la tensione alternata alla base {q['sigma_senza']:.0f} MPa, non accettabile. Con spoiler sul terzo superiore (fattore {q['alfa_spoiler']:.2f}) si scende a {q['y_con_mm']:.0f} mm e {q['sigma_con']:.0f} MPa, contro {q['ampiezza_amm_fatica']:.0f} MPa ammessi a fatica per {n0(q['cicli_25anni'])} cicli in 25 anni. Ipotesi: decremento logaritmico 0,05. Il fattore EN vale per spoiler elicoidali continui; qui sono montati 16 segmenti interrotti: è il punto tecnico aperto più importante del progetto."
)
h2("5.5 Prova idraulica verticale")
tab(
    ["EL mm", "P bar", "σ MPa", "Ammissibile MPa (0,9 Sy)", "Utilizzo"],
    [
        [n0(q["z"]), n1(q["P_bar"]), f"{q['sigma']:.0f}", f"{q['amm']:.0f}", ok(q["uso"])]
        for q in M["collaudo"]["sezioni"]
    ],
    [28, 24, 24, 48, 26],
)
h1("6. Controllo del modello 3D")
tx(
    f"Tutti i {len(json.load(open(percorsi.VIEWER_DATI / 'parti.json')))} componenti sono solidi chiusi validi. Controllo booleano su {n0(X['coppie'])} coppie di componenti a ingombro sovrapposto: <b>{len(X['interferenze'])} interferenze</b> sopra {X['soglia_cm3']} cm³. Saldature circonferenziali e longitudinali posizionate per non cadere su bocchelli, rinforzi, anelli e supporti piatti."
)
tab(["Gruppo", "Massa t"], [[g, n1(q)] for g, q in MS.items()], [80, 25], 6)


def pie(c, doc):
    c.setFont("B", 6.5)
    c.setFillColor(colors.HexColor("#6a747a"))
    c.drawString(20 * mm, 10 * mm, f"C-101 — Relazione di calcolo — Rev. {p.REV} — NON VALIDA PER COSTRUZIONE")
    c.drawRightString(190 * mm, 10 * mm, str(doc.page))


if isinstance(E[-1], Spacer):
    E.pop()
SimpleDocTemplate(
    str(percorsi.DOCUMENTI / "C-101_relazione_di_calcolo.pdf"),
    pagesize=A4,
    leftMargin=20 * mm,
    rightMargin=20 * mm,
    topMargin=17 * mm,
    bottomMargin=17 * mm,
    title="C-101 Relazione di calcolo",
).build(E, onFirstPage=pie, onLaterPages=pie)
print("relazione ok")
