"""Dettagli di officina 1:1: piatti con fori valvola reali (STEP + DXF taglio) e sviluppi lamiere (DXF)."""

import json, math, sys, subprocess
import ezdxf
from ezdxf import units
import parametri as p
from idraulica import geom
from percorsi import DATI as OUT
import percorsi

TIPI = {
    "S1": (1, "piatti 1-15 dispari"),
    "C1": (2, "piatti 2-14 pari"),
    "S2": (17, "piatti 17-43 dispari"),
    "C2": (16, "piatti 16-42 pari"),
    "S3": (45, "piatti 45-49 dispari"),
    "C3": (44, "piatti 44-48 pari"),
}


def pannelli(n):
    """lista pannelli: (y0,y1,x0,x1,attivo,fori). Rete fori: file // allo stramazzo, passo 75, sfalsate."""
    D, s, k = p.tray_D(n), p.tray_set(n), p.tray_kind(n)
    R = D / 2 - 12
    ys = D / 2 - s["ws"]
    yc = s["wc"] / 2
    ym = (ys + yc) / 2
    W = 420.0
    g = 2.0
    rows = []
    for sg in (1, -1):
        for a, b in ((yc, ym), (ym, ys)):
            rows.append((min(sg * a, sg * b), max(sg * a, sg * b), True))
        if k == "C":
            rows.append((min(sg * ys, sg * D / 2), max(sg * ys, sg * D / 2), False))
    if k == "S":
        rows.append((-yc, yc, False))
    nx = int(math.ceil(D / 2 / W - 0.5))
    xs = [-W / 2 + i * W for i in range(-nx, nx + 2)]
    nv = geom(n)["nv"]

    def lay(pr):
        P = []
        for y0, y1, att in rows:
            for x0, x1 in zip(xs[:-1], xs[1:]):
                ymin = 0 if y0 * y1 < 0 else min(abs(y0), abs(y1))
                if min(abs(x0), abs(x1)) >= math.sqrt(max(R * R - ymin**2, 0)) - 5:
                    continue
                f = []
                if att:
                    h = y1 - y0 - 130
                    m = max(1, int(h // pr))
                    off = (y1 - y0 - m * pr) / 2
                    for i in range(m + 1):
                        for j in range(5):
                            x = x0 + W / 2 + (j - 2) * 75 + (18.75 if i % 2 else -18.75)
                            y = y0 + off + i * pr
                            if math.hypot(x, y) < D / 2 - p.SR_W - 40:
                                f.append((x, y))
                P.append((y0 + g, y1 - g, x0 + g, x1 - g, att, f))
        return P

    best = min((lay(q / 2) for q in range(130, 700)), key=lambda P: abs(sum(len(a[5]) for a in P) - nv))
    return best, R, nv


def contorno(y0, y1, x0, x1, R):
    """poligono pannello (punti, bulge) intersecato col cerchio R"""
    from shapely.geometry import box, Point

    c = Point(0, 0).buffer(R, quad_segs=360)
    q = box(x0, y0, x1, y1).intersection(c)
    return list(q.exterior.coords)[:-1] if not q.is_empty else []


def dxf():
    d = ezdxf.new("R2010", setup=True)
    d.units = units.MM
    for n, c in (("TAGLIO", 7), ("FORI_VALVOLA", 1), ("MARCATURA", 3), ("QUOTE", 5), ("ASSI", 8)):
        d.layers.add(n, color=c)
    return d


def piatto_dxf(t):
    n, nota = TIPI[t]
    P, R, nv = pannelli(n)
    d = dxf()
    m = d.modelspace()
    i = 0
    tot = 0
    for y0, y1, x0, x1, att, f in P:
        c = contorno(y0, y1, x0, x1, R)
        if len(c) < 3:
            continue
        i += 1
        m.add_lwpolyline(c, close=True, dxfattribs=dict(layer="TAGLIO"))
        [m.add_circle(q, p.VALV_HOLE / 2, dxfattribs=dict(layer="FORI_VALVOLA")) for q in f]
        tot += len(f)
        cx = sum(q[0] for q in c) / len(c)
        m.add_text(f"{t}-{i:02d}", height=22, dxfattribs=dict(layer="MARCATURA")).set_placement(
            ((x0 + x1) / 2 - 45, y0 + 14)
        )
    m.add_text(
        f"C-101 PIATTO TIPO {t} - {nota} - {i} pannelli - {tot} fori D{p.VALV_HOLE:.0f} - 410S sp. {p.T_DECK} mm - scala 1:1",
        height=60,
        dxfattribs=dict(layer="MARCATURA"),
    ).set_placement((-p.tray_D(n) / 2, -p.tray_D(n) / 2 - 150))
    d.saveas(percorsi.TAGLIO_PIATTI / f"piatto_{t}.dxf")
    return dict(tipo=t, pannelli=i, fori=tot, richiesti=nv, passo=75)


def sviluppi():
    M = json.load(open(OUT / "meccanica.json"))
    out = []
    for v in M["virole"]:
        d = dxf()
        m = d.modelspace()
        Rm = v["D"] / 2 + p.CLAD + v["t"] / 2
        S = 2 * math.pi * Rm
        h = v["z1"] - v["z0"]
        a0 = min(v["long"])
        L = S / v["lamiere"]
        # origine s=0 alla prima saldatura; vista dall'esterno, azimut crescente verso sinistra -> qui verso destra = vista dall'INTERNO
        for k in range(v["lamiere"]):
            m.add_lwpolyline(
                [(k * L, 0), ((k + 1) * L, 0), ((k + 1) * L, h), (k * L, h)],
                close=True,
                dxfattribs=dict(layer="TAGLIO"),
            )
            m.add_text(
                f"{v['n']}-{chr(65 + k)}  saldatura long. az. {(a0 + k * 360 / v['lamiere']) % 360:.0f}",
                height=70,
                dxfattribs=dict(layer="MARCATURA"),
            ).set_placement((k * L + 60, 60))
        for n in p.NOZ:
            if n["kind"] not in ("radial", "manway", "instr") or not v["z0"] < n["z"] < v["z1"]:
                continue
            r = p.PIPE_OD[n["nps"]] / 2 + 2
            s0 = math.radians((n["az"] - a0) % 360) * Rm
            z = n["z"] - v["z0"]
            N_ = 180
            m.add_lwpolyline(
                [
                    (
                        s0 + Rm * math.asin(r * math.cos(2 * math.pi * i / N_) / Rm),
                        z + r * math.sin(2 * math.pi * i / N_),
                    )
                    for i in range(N_)
                ],
                close=True,
                dxfattribs=dict(layer="TAGLIO"),
            )
            m.add_line((s0 - r - 80, z), (s0 + r + 80, z), dxfattribs=dict(layer="ASSI", linetype="CENTER"))
            m.add_line((s0, z - r - 80), (s0, z + r + 80), dxfattribs=dict(layer="ASSI", linetype="CENTER"))
            m.add_text(
                f"{n['tag']} az{n['az']} EL{n['z']:.0f}", height=45, dxfattribs=dict(layer="MARCATURA")
            ).set_placement((s0 + r * 0.75, z + r * 0.8 + 15))
        m.add_text(
            f"C-101 {v['n']} - sviluppo fibra media, vista dall'interno, azimut crescente a destra - {S:.1f} x {h:.0f} - sp. {v['t']:.0f}+3 - SA-516 Gr.70N + {v['clad']} - lembi e ritiri a cura officina",
            height=70,
            dxfattribs=dict(layer="MARCATURA"),
        ).set_placement((0, -160))
        d.saveas(percorsi.TAGLIO_VIROLE / f"virola_V{int(v['n'][1:]):02d}.dxf")
        out.append((v["n"], S, h))

    def cono(nome, r0, r1, h, t, fori, npz, nota):  # r0 inferiore, r1 superiore (fibra media)
        d = dxf()
        m = d.modelspace()
        sl = math.hypot(r1 - r0, h)
        sa = abs(r1 - r0) / sl
        big, sm = max(r0, r1) / sa, min(r0, r1) / sa
        tot = 2 * math.pi * sa
        w = tot / npz
        P = lambda rho, th: (rho * math.cos(th), rho * math.sin(th))
        for k in range(npz):
            a, b = k * w, (k + 1) * w
            N_ = 60
            m.add_arc((0, 0), big, math.degrees(a), math.degrees(b), dxfattribs=dict(layer="TAGLIO"))
            m.add_arc((0, 0), sm, math.degrees(a), math.degrees(b), dxfattribs=dict(layer="TAGLIO"))
            for q in (a, b):
                m.add_line(P(sm, q), P(big, q), dxfattribs=dict(layer="TAGLIO"))
            m.add_text(f"{nome}-{chr(65 + k)}", height=90, dxfattribs=dict(layer="MARCATURA")).set_placement(
                P((big + sm) / 2, (a + b) / 2)
            )
        for tag, az, z, r in fori:
            pts = []
            for i in range(180):
                f = 2 * math.pi * i / 180
                zz = z + r * math.sin(f)
                Rz = r0 + (r1 - r0) * zz / h
                pts.append(P(Rz / sa, (math.radians(az) + math.asin(r * math.cos(f) / Rz)) % (2 * math.pi) * sa))
            m.add_lwpolyline(pts, close=True, dxfattribs=dict(layer="TAGLIO"))
            m.add_text(tag, height=45, dxfattribs=dict(layer="MARCATURA")).set_placement(pts[45])
        m.add_text(
            f"C-101 {nome} - {nota} - sviluppo fibra media sp. {t:.0f} - Re {big:.1f} Ri {sm:.1f} angolo tot. {math.degrees(tot):.3f} gradi",
            height=80,
            dxfattribs=dict(layer="MARCATURA"),
        ).set_placement((0, -250))
        d.saveas(percorsi.TAGLIO_GONNA / f"{nome}.dxf")

    k = 1 / math.cos(math.radians(p.CONE_A)) * (p.CLAD + p.T_CONE / 2)
    cono("cono_K1", p.D2 / 2 + k, p.D1 / 2 + k, p.CONE_H, p.T_CONE, [], 4, "cono di transizione SA-516 Gr.70N + 410S")
    zz = p.BTL - p.HEAD_B_H - 330 - 1.5 * 406.4
    B = p.BASE["t"]
    H = p.BTL - 60 - B
    r = p.T_SKIRT / 2
    cono(
        "gonna_S1",
        p.SKIRT_D_BASE / 2 + r,
        p.D2 / 2 + 3 + r,
        H,
        p.T_SKIRT,
        [
            ("Boccaporto W az270", 225, 1150 - B, 307),
            ("Boccaporto E az90", 45, 1150 - B, 307),
            ("Passaggio N14 az0", 315, zz - B, 332),
        ]
        + [(f"Sfiato {i + 1}", (22.5 + 45 * i - 45) % 360, H - 380, 51) for i in range(8)],
        4,
        "mantello gonna SA-516 Gr.70N (bordo sup. da rifilare sul fondo F2; saldature long. az. 45/135/225/315)",
    )


def piatto_step(t):
    from build123d import (
        Face,
        Wire,
        Polyline,
        Vector,
        Plane,
        extrude,
        Compound,
        Cylinder,
        Pos,
        Rot,
        Box,
        Color,
        export_step,
        Align,
        Edge,
        Solid,
    )
    import cad, copy

    n, _ = TIPI[t]
    P, R, nv = pannelli(n)
    pan = []
    pos = []
    from shapely.geometry import box as sb

    for y0, y1, x0, x1, att, f in P:
        c = contorno(y0, y1, x0, x1, R)
        if len(c) < 3:
            continue
        w = Wire.make_polygon([Vector(*q, -p.T_DECK) for q in c], close=True)
        h = [Wire.make_circle(p.VALV_HOLE / 2, Plane((x, y, -p.T_DECK))) for x, y in f]
        s = Solid.extrude(Face(w, h), Vector(0, 0, p.T_DECK))
        s.label = f"{t}-{len(pan) + 1:02d}"
        s.color = Color("#c8ccd0")
        pan.append(s)
        pos += f
    disco = Pos(0, 0, 8.0) * Cylinder(p.VALV_DISC / 2, 1.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    legs = [
        Rot(0, 0, 120 * i) * (Pos(17.5, 0, -1) * Box(1.5, 7, 19) + Pos(20, 0, -10.0) * Box(6.5, 7, 1.5))
        for i in range(3)
    ]
    v = disco + legs
    v = Compound(v.wrapped) if not isinstance(v, Compound) else v
    vv = []
    for x, y in pos:
        q = copy.copy(v).moved(Pos(x, y, 0))
        q.label = "Valvola 48"
        q.color = Color("#9fb4c4")
        vv.append(q)
    D, s, k = p.tray_D(n), p.tray_set(n), p.tray_kind(n)
    sr, w, b = cad.piatto_struttura(D, s, k)
    dc = cad.downcomer(D, s, k, p.SPAC - s["gap"])
    st = []
    for o, l, c in (
        (sr, "Anello di supporto", "#6f8798"),
        (w, "Stramazzi", "#9fb4c4"),
        (b, "Travi principali", "#6f8798"),
        (dc, "Downcomer", "#9fb4c4"),
    ):
        o = Compound(o.wrapped) if not isinstance(o, Compound) else o
        o.label = l
        o.color = Color(c)
        st.append(o)
    a = Compound(
        children=[Compound(children=pan, label="Pannelli forati"), Compound(children=vv, label=f"Valvole ({len(pos)})")]
        + st,
        label=f"C-101 piatto tipo {t}",
    )
    export_step(a, str(percorsi.MODELLO / f"C-101_piatto_tipo_{t}.step"))
    percorsi.comprimi(percorsi.MODELLO / f"C-101_piatto_tipo_{t}.step")
    print(t, len(pan), len(pos), flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        piatto_step(sys.argv[1])
    else:
        ps = [subprocess.Popen([sys.executable, __file__, t]) for t in ("S2", "C2")]
        r = [piatto_dxf(t) for t in TIPI]
        sviluppi()
        json.dump(r, open(OUT / "piatti_officina.json", "w"), indent=1)
        print(*r, sep="\n")
        assert not any([q.wait() for q in ps])
