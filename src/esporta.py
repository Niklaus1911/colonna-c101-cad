"""Esporta: STEP assieme (nomi, colori, istanze condivise), mesh per viewer, distinta materiali CSV/XLSX."""

import json, base64, copy, csv, sys, subprocess, pickle, collections
import numpy as np
from percorsi import DATI as OUT
import percorsi
from percorsi import CACHE

GRUPPI = [
    "Fasciame",
    "Placcatura",
    "Anelli e spoiler",
    "Gonna e ancoraggi",
    "Bocchelli di processo",
    "Portelli",
    "Bocchelli strumenti",
    "Piatti",
    "Downcomer",
    "Supporti piatti",
    "Piatti a camini",
    "Distributori",
    "Dispositivo d'ingresso carica",
    "Piattaforme",
    "Scale",
    "Sollevamento e accessori",
    "Coibente e ignifugo",
    "Tubazioni esterne (escluse)",
    "Fondazione (esclusa)",
]


def step(it):
    from build123d import Compound, Color, Pos, export_step

    sh = {}
    kids = []
    for g in GRUPPI:
        ch = []
        for x in it:
            if x["group"] != g:
                continue
            if x["key"] not in sh:
                sh[x["key"]] = x["shape"]
            s = copy.copy(sh[x["key"]])
            s = Compound(s.wrapped) if not isinstance(s, Compound) else s
            s = s.moved(Pos(0, 0, x["z"]))
            s.label = x["name"]
            s.color = Color(x["color"])
            ch.append(s)
        c = Compound(children=ch, label=g)
        kids.append(c)
    a = Compound(children=kids, label="C-101 Colonna atmosferica")
    export_step(a, str(percorsi.MODELLO / "C-101_assieme.step"))
    percorsi.comprimi(percorsi.MODELLO / "C-101_assieme.step")
    print("STEP", round((percorsi.MODELLO / "C-101_assieme.step").stat().st_size / 1e6, 1), "MB", flush=True)


def mesh(it):
    fine = {
        "Anello",
    }
    uni = {}
    rec = []
    nt = 0
    for x in it:
        k = x["key"]
        if k not in uni:
            s = x["shape"]
            bb = s.bounding_box()
            d = max(bb.size.X, bb.size.Y, bb.size.Z)
            tol, ang = (
                (1.2, 0.11)
                if d > 3000
                and x["group"]
                in (
                    "Fasciame",
                    "Placcatura",
                    "Gonna e ancoraggi",
                    "Coibente e ignifugo",
                    "Anelli e spoiler",
                    "Tubazioni esterne (escluse)",
                )
                else (4.0, 0.45)
            )
            if x["group"] in ("Scale", "Piattaforme", "Distributori"):
                tol, ang = 6.0, 0.5
            v, f = s.tessellate(tol, ang)
            V = np.array([(q.X, q.Y, q.Z) for q in v])
            F = np.array(f, np.uint32)
            lo, hi = V.min(0), V.max(0)
            sc = np.maximum(hi - lo, 1e-3)
            Q = np.round((V - lo) / sc * 65535).astype("<u2")
            nt += len(F)
            idx = F.astype("<u2" if len(V) < 65536 else "<u4")
            uni[k] = dict(
                id=len(uni),
                lo=[round(float(q), 2) for q in lo],
                sc=[round(float(q), 3) for q in sc],
                w=2 if len(V) < 65536 else 4,
                p=base64.b64encode(Q.tobytes()).decode(),
                i=base64.b64encode(idx.tobytes()).decode(),
                kg=float(s.volume),
            )
        rec.append(
            dict(
                n=x["name"],
                g=GRUPPI.index(x["group"]),
                c=x["color"],
                m=x["mat"],
                s=uni[k]["id"],
                z=round(x["z"], 2),
                t=x["tag"],
                kg=round(uni[k]["kg"] * x["rho"], 1),
                d=x["meta"],
            )
        )
    geo = [{a: b for a, b in u.items() if a != "kg"} for u in uni.values()]
    (percorsi.VIEWER_DATI / "geometrie.json").write_text("[\n" + ",\n".join(json.dumps(g) for g in geo) + "\n]")
    (percorsi.VIEWER_DATI / "parti.json").write_text(
        "[\n" + ",\n".join(json.dumps(g, ensure_ascii=False, default=float) for g in rec) + "\n]"
    )
    print(
        "mesh",
        len(geo),
        "forme",
        nt,
        "triangoli",
        round((percorsi.VIEWER_DATI / "geometrie.json").stat().st_size / 1e6, 1),
        "MB",
        flush=True,
    )


def distinta(it):
    vol = {}
    rows = []
    for x in it:
        if x["key"] not in vol:
            vol[x["key"]] = x["shape"].volume
        rows.append([x["group"], x["tag"], x["name"], x["mat"], x["qty"], round(vol[x["key"]] * x["rho"], 1)])
    with open(percorsi.DOCUMENTI / "C-101_distinta.csv", "w", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Gruppo", "Pos.", "Descrizione", "Materiale", "Q.ta", "Massa kg"])
        w.writerows(rows)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter as L

    wb = Workbook()
    ws = wb.active
    ws.title = "Distinta"

    def fill(ws, head, rows, wid):
        ws.append(head)
        [ws.append(r) for r in rows]
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2F4858")
        for i, w in enumerate(wid):
            ws.column_dimensions[L(i + 1)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    fill(ws, ["Gruppo", "Pos.", "Descrizione", "Materiale", "Q.tà", "Massa kg"], rows, [30, 9, 52, 34, 7, 12])
    w2 = wb.create_sheet("Riepilogo")
    n = len(rows) + 1
    fill(
        w2,
        ["Gruppo", "Massa t"],
        [[g, f"=SUMIF(Distinta!$A$2:$A${n},A{i + 2},Distinta!$F$2:$F${n})/1000"] for i, g in enumerate(GRUPPI)],
        [34, 14],
    )
    for r in w2.iter_rows(min_row=2, min_col=2, max_col=2):
        r[0].number_format = "0.0"
    import parametri as p

    M = json.load(open(OUT / "meccanica.json"))
    I = {b["tag"]: b for b in json.load(open(OUT / "idraulica.json"))["bocchelli"]}
    B = {b["tag"]: b for b in M["bocchelli"]}
    w3 = wb.create_sheet("Bocchelli")
    fill(
        w3,
        [
            "Tag",
            "Servizio",
            "NPS in",
            "Classe",
            "Azimut °",
            "EL mm",
            "Sporgenza asse mm",
            "OD mm",
            "Sp. mm",
            "Rinforzo Ø mm",
            "Rinforzo sp. mm",
            "Portata kg/h",
            "Velocità m/s",
            "ρv² Pa",
            "Utilizzo UG-37",
        ],
        [
            [
                q["tag"],
                q["serv"],
                q["nps"],
                q["cl"] or "BW",
                q["az"],
                round(q["z"]),
                round(p.noz_proj(q)) if q["kind"] in ("radial", "manway", "instr") else "-",
                p.PIPE_OD[q["nps"]],
                p.NOZ_T[q["nps"]],
                B[q["tag"]]["pad_od"] or "-",
                round(B[q["tag"]]["pad_t"], 1) or "-",
                round(I[q["tag"]]["kgh"]) if q["tag"] in I else "-",
                round(I[q["tag"]]["u"], 2) if q["tag"] in I else "-",
                round(I[q["tag"]]["rhov2"]) if q["tag"] in I else "-",
                round(B[q["tag"]]["uso"], 2),
            ]
            for q in p.NOZ
        ],
        [8, 46] + [12] * 13,
    )
    w4 = wb.create_sheet("Virole")
    fill(
        w4,
        [
            "Virola",
            "EL inf.",
            "EL sup.",
            "Altezza",
            "Ø int.",
            "Sp. base",
            "Placcatura",
            "Sviluppo medio",
            "N. lamiere",
            "Azimut sald. long.",
            "Materiale",
            "Rivestimento",
        ],
        [
            [
                v["n"],
                round(v["z0"]),
                round(v["z1"]),
                round(v["z1"] - v["z0"]),
                v["D"],
                v["t"],
                3,
                round(v["sviluppo"]),
                v["lamiere"],
                " / ".join(f"{a:.0f}" for a in v["long"]),
                v["mat"],
                v["clad"],
            ]
            for v in M["virole"]
        ],
        [9, 10, 10, 10, 9, 9, 11, 14, 11, 20, 18, 28],
    )
    wb.save(percorsi.DOCUMENTI / "C-101_distinta.xlsx")
    c = collections.Counter()
    [c.update({r[0]: r[5] / 1000}) for r in rows]
    json.dump(c, open(OUT / "masse.json", "w"), indent=1, ensure_ascii=False)
    print({k: round(v, 1) for k, v in c.items()})


if __name__ == "__main__":
    if len(sys.argv) > 1:
        globals()[sys.argv[1]](pickle.load(open(CACHE / "modello.pkl", "rb")))
    else:
        import interferenze

        interferenze.costruisci()
        ps = [subprocess.Popen([sys.executable, __file__, k]) for k in ("step", "mesh", "distinta")]
        rc = [q.wait() for q in ps]
        assert not any(rc), rc
