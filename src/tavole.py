"""Tavole quotate DXF + PDF. Ogni tavola e' in mm carta (model space); quote con DIMLFAC = scala."""

import json, math, sys
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from ezdxf.addons.drawing import Frontend, RenderContext, layout, config, pymupdf
import parametri as p, dettagli
from shapely.geometry import Polygon
from idraulica import CAM
from percorsi import DATI as OUT
import percorsi

M = json.load(open(OUT / "meccanica.json"))
I = json.load(open(OUT / "idraulica.json"))
PR = json.load(open(OUT / "processo.json"))
MS = json.load(open(OUT / "masse.json"))
S, C = lambda a: math.sin(math.radians(a)), lambda a: math.cos(math.radians(a))
NT = 7
BOC = {b["tag"]: b for b in M["bocchelli"]}
R1, R2 = p.D1 / 2, p.D2 / 2


class Tav:
    def __init__(s, num, tit, w, h, scala):
        s.d = ezdxf.new("R2010", setup=True)
        s.d.units = 4
        s.m = s.d.modelspace()
        s.num, s.w, s.h = num, w, h
        for n, c, lw, lt in (
            ("CONTORNO", 7, 50, "CONTINUOUS"),
            ("SOTTILE", 7, 18, "CONTINUOUS"),
            ("ASSI", 1, 13, "CENTER"),
            ("NASCOSTE", 8, 18, "DASHED"),
            ("QUOTE", 5, 13, "CONTINUOUS"),
            ("TESTI", 7, 18, "CONTINUOUS"),
            ("INTERNI", 4, 25, "CONTINUOUS"),
            ("BOCCHELLI", 1, 35, "CONTINUOUS"),
            ("CARPENTERIA", 30, 18, "CONTINUOUS"),
            ("CAMPITURE", 8, 9, "CONTINUOUS"),
            ("SQUADRATURA", 7, 70, "CONTINUOUS"),
        ):
            s.d.layers.add(n, color=c, lineweight=lw, linetype=lt)
        s.d.styles.add("T", font="LiberationSans-Regular.ttf")
        s.d.header["$LTSCALE"] = 6
        s.rect(5, 5, w - 5, h - 5, "SQUADRATURA")
        s.cart(tit, scala)

    def cart(s, tit, scala):
        x, y, W = s.w - 195, 10, 185
        s.rect(x, y, x + W, y + 62, "SQUADRATURA")
        for yy in (12, 24, 40):
            s.ln(x, y + yy, x + W, y + yy)
        for xx, a, b in ((62, 0, 24), (124, 0, 24), (150, 40, 62)):
            s.ln(x + xx, y + a, x + xx, y + b)
        s.tx(x + 4, y + 53, "C-101  COLONNA DI DISTILLAZIONE ATMOSFERICA GREZZO", 3.05)
        s.tx(x + 4, y + 45, f"Unità topping {PR['base']['bpsd']:,} BPSD - progetto parametrico".replace(",", "."), 2.8)
        s.tx(x + 153, y + 52, f"D-{s.num:03d}", 5.5)
        s.tx(x + 153, y + 44, f"Foglio {s.num}/{NT}   Rev. {p.REV}", 2.3)
        s.tx(x + 4, y + 30, tit, 4.2)
        s.tx(x + 4, y + 17, f"Scala {scala}", 2.8)
        s.tx(x + 66, y + 17, "Quote in mm - EL 0 = base gonna", 2.4)
        s.tx(x + 128, y + 17, "Primo diedro - ISO 128", 2.4)
        s.tx(x + 4, y + 7, "Emesso per: APPROVAZIONE", 2.4)
        s.tx(x + 4, y + 3, "NON VALIDO PER COSTRUZIONE", 2.4)
        s.tx(x + 66, y + 7, "Verificato: ____________", 2.4)
        s.tx(x + 128, y + 7, "Approvato: ____________", 2.4)

    def ln(s, x0, y0, x1, y1, l="SOTTILE"):
        s.m.add_line((x0, y0), (x1, y1), dxfattribs=dict(layer=l))

    def rect(s, x0, y0, x1, y1, l="SOTTILE"):
        s.m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs=dict(layer=l))

    def tx(s, x, y, t, h=2.5, a=TA.LEFT, rot=0, l="TESTI"):
        s.m.add_text(str(t), height=h, rotation=rot, dxfattribs=dict(layer=l, style="T")).set_placement((x, y), align=a)

    def tab(s, x, y, tit, head, rows, wid, h=4.6, th=2.2):
        """tabella con vertice in alto a sinistra; ritorna y inferiore"""
        W = sum(wid)
        if tit:
            s.tx(x, y + 2, tit, 3.4)
        rr = ([head] if head else []) + rows
        n = len(rr)
        s.rect(x, y - n * h, x + W, y, "CONTORNO")
        for i, r in enumerate(rr):
            if i:
                s.ln(x, y - i * h, x + W, y - i * h, "CONTORNO" if head and i == 1 else "SOTTILE")
            xx = x
            for c, w in zip(r, wid):
                s.tx(xx + 1.2, y - i * h - h + (h - th) / 2 + 0.1, c, th)
                xx += w
        xx = x
        for w in wid[:-1]:
            xx += w
            s.ln(xx, y, xx, y - n * h)
        return y - n * h

    def note(s, x, y, tit, righe, th=2.5, dy=4.4):
        s.tx(x, y, tit, 3.4)
        for i, r in enumerate(righe):
            s.tx(x, y - 6 - i * dy, r, th)
        return y - 6 - len(righe) * dy

    def pal(s, x, y, t, r=4.2, h=2.3):
        s.m.add_circle((x, y), r, dxfattribs=dict(layer="TESTI"))
        s.tx(x, y, t, h, TA.MIDDLE_CENTER)

    def save(s):
        f = percorsi.tavola(s.num)
        s.d.saveas(percorsi.TAVOLE_DXF / f"{f}.dxf")
        c = config.Configuration(
            background_policy=config.BackgroundPolicy.WHITE,
            color_policy=config.ColorPolicy.COLOR,
            lineweight_scaling=1.0,
        )
        b = pymupdf.PyMuPdfBackend()
        Frontend(RenderContext(s.d), b, config=c).draw_layout(s.m)
        pg = layout.Page(s.w, s.h, layout.Units.mm, margins=layout.Margins.all(0))
        open(percorsi.TAVOLE_PDF / f"{f}.pdf", "wb").write(
            b.get_pdf_bytes(pg, settings=layout.Settings(fit_page=False, scale=1))
        )
        print(f, flush=True)


class V:
    """vista: coordinate reali -> carta"""

    def __init__(s, t, ox, oy, sc, zx=0, zy=0):
        s.t, s.ox, s.oy, s.k, s.zx, s.zy = t, ox, oy, sc, zx, zy

    def P(s, x, y):
        return (s.ox + (x - s.zx) / s.k, s.oy + (y - s.zy) / s.k)

    def ln(s, x0, y0, x1, y1, l="CONTORNO"):
        s.t.ln(*s.P(x0, y0), *s.P(x1, y1), l)

    def pl(s, pts, l="CONTORNO", close=False):
        s.t.m.add_lwpolyline([s.P(*q) for q in pts], close=close, dxfattribs=dict(layer=l))

    def rect(s, x0, y0, x1, y1, l="CONTORNO"):
        s.pl([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], l, True)

    def ci(s, x, y, r, l="CONTORNO"):
        s.t.m.add_circle(s.P(x, y), r / s.k, dxfattribs=dict(layer=l))

    def arc(s, x, y, r, a, b, l="CONTORNO"):
        s.t.m.add_arc(s.P(x, y), r / s.k, a, b, dxfattribs=dict(layer=l))

    def ell(s, x, y, a, b, t0, t1, l="CONTORNO", n=60):
        s.pl(
            [
                (x + a * math.cos(t0 + (t1 - t0) * i / n), y + b * math.sin(t0 + (t1 - t0) * i / n))
                for i in range(n + 1)
            ],
            l,
        )

    def tx(s, x, y, t, h=2.5, a=TA.LEFT, dx=0, dy=0, rot=0):
        q = s.P(x, y)
        s.t.tx(q[0] + dx, q[1] + dy, t, h, a, rot)

    def dim(s, a, b, off, ang=0, txt="<>"):
        """quota lineare: off = distanza in mm carta della linea di quota dal punto a"""
        A, B = s.P(*a), s.P(*b)
        base = (A[0], A[1] + off) if ang == 0 else (A[0] + off, A[1])
        d = s.t.m.add_linear_dim(
            base=base,
            p1=A,
            p2=B,
            angle=ang,
            text=txt,
            dimstyle="EZDXF",
            override=dict(
                dimlfac=s.k,
                dimtxt=2.3,
                dimasz=1.8,
                dimexe=1,
                dimexo=1,
                dimgap=0.7,
                dimdec=0,
                dimtad=1,
                dimclrd=5,
                dimclre=5,
                dimclrt=5,
                dimtxsty="T",
                dimrnd=1,
            ),
            dxfattribs=dict(layer="QUOTE"),
        )
        d.render()

    def hatch(s, pts, pat="ANSI31", sc=0.6, holes=()):
        h = s.t.m.add_hatch(dxfattribs=dict(layer="CAMPITURE"))
        h.set_pattern_fill(pat, scale=sc)
        h.paths.add_polyline_path([s.P(*q) for q in pts], is_closed=True)
        for o in holes:
            h.paths.add_polyline_path([s.P(*q) for q in o], is_closed=True)

    def el(s, x, z, t="", dx=8, sx=1, zt=None):
        a = s.P(x, z)
        yy = a[1] if zt is None else zt
        s.t.m.add_lwpolyline(
            [a, (a[0] + sx * 3, a[1]), (a[0] + sx * dx, yy), (a[0] + sx * (dx + 34), yy)],
            dxfattribs=dict(layer="QUOTE"),
        )
        s.t.tx(a[0] + sx * (dx + (1 if sx > 0 else 33)), yy + 0.6, f"EL {z:+.0f}  {t}", 2.1)


def distr(zs, dmin):
    """distribuisce etichette con distanza minima (carta)"""
    y = list(zs)
    for _ in range(400):
        m = False
        for i in range(len(y) - 1):
            if y[i + 1] - y[i] < dmin - 1e-6:
                d = (dmin - (y[i + 1] - y[i])) / 2
                y[i] -= d
                y[i + 1] += d
                m = True
        if not m:
            break
    return y


def involucro(v, sez=False):
    def T(z):
        return next((q["t"] for q in M["virole"] if q["z0"] <= z < q["z1"]), p.T_BOT) + 3

    for sg in (1, -1):
        r1, r2 = R1 + 21, R2 + 41
        b = [(sg * (skR(0)), 0), (sg * r2, p.BTL - 60)]
        v.pl(b)
        v.ln(sg * r2, p.BTL, sg * r2, p.CONE_Z0)
        v.ln(sg * r2, p.CONE_Z0, sg * (R1 + 41), p.CONE_Z1)
        v.ln(sg * r1, p.CONE_Z1, sg * r1, p.TTL)
        if sez:
            v.ln(sg * R2, p.BTL, sg * R2, p.CONE_Z0)
            v.ln(sg * R2, p.CONE_Z0, sg * R1, p.CONE_Z1)
            v.ln(sg * R1, p.CONE_Z1, sg * R1, p.TTL)
            v.pl([(sg * (skR(0) - 36), 0), (sg * (R2 + 3), p.BTL - 60)])
        for a in M["anelli"]:
            v.rect(sg * r1, a["z"] - 14, sg * (r1 + 250), a["z"] + 14, "SOTTILE")
        v.rect(sg * r2, p.CONE_Z0 - 78, sg * (r2 + 160), p.CONE_Z0 - 50, "SOTTILE")
        v.rect(sg * p.BASE["id"] / 2, 0, sg * p.BASE["od"] / 2, 60)
        v.rect(sg * (skR(450)), 450, sg * p.BASE["od"] / 2, 490)
    v.ell(0, p.TTL, R1 + 23, R1 / 2 + 23, 0, math.pi)
    v.ell(0, p.BTL, R2 + 41, R2 / 2 + 41, math.pi, 2 * math.pi, "CONTORNO" if sez else "NASCOSTE")
    if sez:
        v.ell(0, p.TTL, R1, R1 / 2, 0, math.pi)
        v.ell(0, p.BTL, R2, R2 / 2, math.pi, 2 * math.pi)
    for z, r in ((p.TTL, R1), (p.CONE_Z1, R1), (p.CONE_Z0, R2), (p.BTL, R2)):
        v.ln(-r - 21, z, r + 21, z, "SOTTILE")
    v.ln(0, -900, 0, p.H_TOT + 1500, "ASSI")


def skR(z):
    return (p.SKIRT_D_BASE + (p.D2 + 6 - p.SKIRT_D_BASE) * z / (p.BTL - 60)) / 2 + p.T_SKIRT


def f0(x):
    return f"{x:.0f}"


def tab_boc(t, x, y, tutti=True, h=4.6):
    r = []
    for n in p.NOZ:
        if not tutti and n["kind"] == "instr":
            continue
        b = BOC[n["tag"]]
        pr = "-" if n["kind"] not in ("radial", "manway", "instr") else f0(p.noz_proj(n))
        r.append(
            [
                n["tag"],
                n["serv"].replace(" (linea di trasferimento)", " (transfer line)"),
                f'{n["nps"]}"',
                f"{n['cl']} RF" if n["cl"] else "BW",
                f"{n['az']}",
                f0(n["z"]),
                pr,
                f"{p.PIPE_OD[n['nps']]:.1f}x{p.NOZ_T[n['nps']]}",
                f"{b['pad_od']:.0f}x{b['pad_t']:.0f}" if b["pad_od"] else "-",
            ]
        )
    return t.tab(
        x,
        y,
        "TABELLA BOCCHELLI",
        ["Tag", "Servizio", "NPS", "Classe", "Az. °", "EL", "Sporg.", "OD x sp.", "Rinforzo"],
        r,
        [11, 72, 10, 14, 11, 15, 14, 25, 21],
        h,
    )


def d1():
    t = Tav(1, "ASSIEME GENERALE", 841, 1189, "1:60")
    k = 60
    y0 = 50
    XA, XB = 155, 420
    v = V(t, XA, y0, k)
    w = V(t, XB, y0, k)
    involucro(v)
    involucro(w, True)
    t.tx(XA, y0 + 1062, "VISTA DA SUD", 4, TA.CENTER)
    t.tx(XB, y0 + 1062, "SEZIONE NORD-SUD (vista da Est)", 4, TA.CENTER)
    # vista esterna: bocchelli, piattaforme
    for q in M["virole"]:
        r = q["D"] / 2 + 20
        v.ln(-r, q["z0"], r, q["z0"], "SOTTILE")
    for n in p.NOZ:
        r = p.PIPE_OD[n["nps"]] / 2
        z = n["z"]
        if n["kind"] in ("radial", "manway", "instr"):
            L, R = p.noz_proj(n), p.R_shell(z) + 21
            sx = S(n["az"])
            fr = -C(n["az"])
            ly = "BOCCHELLI" if fr > -0.2 else "NASCOSTE"
            ro = p.FLG[(n["nps"], n["cl"])][0] / 2 if n["cl"] else r
            if abs(sx) > 0.95:
                sg = 1 if sx > 0 else -1
                v.rect(sg * R, z - r, sg * L, z + r, ly)
                v.rect(sg * (L - 60), z - ro, sg * L, z + ro, ly)
            else:
                v.ell(L * sx, z, ro * abs(C(n["az"])), ro, 0, 2 * math.pi, ly, 30)
                v.ell(L * sx, z, r * abs(C(n["az"])), r, 0, 2 * math.pi, ly, 30)
        elif n["kind"] == "top":
            v.rect(-r, z - 40, r, z + 560, "BOCCHELLI")
            v.rect(-585, z + 560, 585, z + 650, "BOCCHELLI")
    for q in M["piattaforme"][:-1]:
        a = [S(x) for x in range(int(q["a0"]), int(q["a1"]) + 1)]
        v.rect(
            q["Ro"] * min(a), q["z"] - 32, q["Ro"] * max(a) if max(a) > 0 else q["Ri"] * max(a), q["z"], "CARPENTERIA"
        )
        v.ln(q["Ro"] * min(a), q["z"], q["Ro"] * min(a), q["z"] + 1100, "CARPENTERIA")
        v.ln(
            q["Ro"] * min(a),
            q["z"] + 1100,
            q["Ro"] * max(a) if max(a) > 0 else q["Ri"] * max(a),
            q["z"] + 1100,
            "CARPENTERIA",
        )
    q = M["piattaforme"][-1]
    v.rect(-q["Ro"], q["z"] - 32, q["Ro"], q["z"], "CARPENTERIA")
    v.rect(-q["Ro"], q["z"], q["Ro"], q["z"] + 1100, "CARPENTERIA")
    # etichette bocchelli dx (Est) e sx (Ovest)
    E = sorted(
        [n for n in p.NOZ if n["kind"] != "bottom" and S(n["az"]) > 0.3 or n["kind"] == "top"], key=lambda n: n["z"]
    )
    W = sorted([n for n in p.NOZ if S(n["az"]) < -0.3], key=lambda n: n["z"])
    for lst, sg, x_ in ((E, 1, 78), (W, -1, -95)):
        ys = distr([v.P(0, n["z"])[1] for n in lst], 9.2)
        for n, yy in zip(lst, ys):
            a = v.P(
                0
                if n["kind"] == "top"
                else (p.noz_proj(n) if n["kind"] not in ("top", "headtop") else 1500)
                * (S(n["az"]) if abs(S(n["az"])) < 0.95 else sg),
                n["z"],
            )
            X = XA + x_
            t.m.add_lwpolyline([a, (X - sg * 9, yy), (X - sg * 4.2, yy)], dxfattribs=dict(layer="QUOTE"))
            t.pal(X, yy, n["tag"])
            t.tx(X + sg * 6, yy - 1, f"EL {n['z']:.0f}", 2.1, TA.LEFT if sg > 0 else TA.RIGHT)
    # sezione
    for n, z in p.TRAY.items():
        D, s, kd = p.tray_D(n), p.tray_set(n), p.tray_kind(n)
        R = D / 2
        ys, yc = R - s["ws"], s["wc"] / 2
        bl = [q for q in list(p.TRAY.values()) + list(p.CT.values()) if q < z - 1]
        L = 700 if n in (43, 49) else z - max(bl) - s["gap"]
        for sg in (1, -1):
            if kd == "S":
                w.ln(0, z, sg * ys, z, "INTERNI")
                w.ln(sg * ys, z + 50, sg * ys, z - L, "INTERNI")
            else:
                w.ln(sg * yc, z, sg * R, z, "INTERNI")
                w.ln(sg * yc, z + 50, sg * yc, z - L, "INTERNI")
            if n in (43, 49):
                w.pl([(sg * (ys - 90), z - 590), (sg * (ys - 90), z - 760), (sg * R, z - 760)], "INTERNI")
    lab = sorted([(z, f"{n}") for n, z in p.TRAY.items()] + [(z, c) for c, z in p.CT.items()])
    ys = distr([w.P(0, z)[1] for z, _ in lab], 3.6)
    for (z, n), yy in zip(lab, ys):
        a = w.P(p.R_shell(z) + 290, z)
        t.m.add_lwpolyline([a, (XB + 72, yy)], dxfattribs=dict(layer="QUOTE"))
        t.tx(XB + 73, yy - 1, f"{'Piatto ' if len(n) < 3 else ''}{n}   EL {z:.0f}", 2.1)
    for c, z in p.CT.items():
        w.ln(-R1, z, -400, z, "INTERNI")
        w.ln(400, z, R1, z, "INTERNI")
        w.pl([(-400, z), (-400, z - 600), (400, z - 600), (400, z)], "INTERNI")
        for sg in (1, -1):
            for y in (800, 1475, 2150):
                w.rect(sg * y - 229, z, sg * y + 229, z + CAM["h"], "INTERNI")
                w.pl([(sg * y - 320, z + 830), (sg * y, z + 940), (sg * y + 320, z + 830)], "INTERNI", True)
    H = p.PIPE_OD[42] + 160
    w.rect(-1200, p.FEED_Z - H / 2, 2650, p.FEED_Z + H / 2, "INTERNI")
    w.tx(700, p.FEED_Z, "N12 disp. ingresso a palette", 2, TA.MIDDLE_CENTER)
    zs = next(n["z"] for n in p.NOZ if n["tag"] == "N13")
    w.ln(-1650, zs, 1650, zs, "INTERNI")
    w.rect(-406, p.BTL - 860, 406, p.BTL - 330, "INTERNI")
    w.ln(-R2, p.BTL + 2900, R2, p.BTL + 2900, "NASCOSTE")
    w.tx(-R2 + 60, p.BTL + 2960, "HLL", 2)
    w.ln(-R2, p.BTL + 400, R2, p.BTL + 400, "NASCOSTE")
    w.tx(-R2 + 60, p.BTL + 460, "LLL", 2)
    zc = p.BTL - 900 - 330
    zb = zc - 609.6
    for sg, rr in ((-1, 609.6 + 203), (1, 609.6 - 203)):
        w.ln(sg * 203, zc, sg * 203, p.BTL - 930, "BOCCHELLI")
        w.arc(609.6, zc, rr, 180, 270, "BOCCHELLI")
        w.ln(609.6, zc - rr, 3000, zc - rr, "BOCCHELLI")
    w.rect(2940, zb - 324, 3000, zb + 324, "BOCCHELLI")
    t.tx(XB + 54, y0 + zb / k, "N14 (az 0°)", 2.1)
    # quote verticali
    for a, b, o in (
        (0, p.BTL, -76),
        (p.BTL, p.CONE_Z0, -76),
        (p.CONE_Z0, p.CONE_Z1, -76),
        (p.CONE_Z1, p.TTL, -76),
        (p.BTL, p.TTL, -86),
        (0, p.H_TOT, -96),
    ):
        w.dim((0, a), (0, b), o, 90)
    for sp in ((1, 2, -62), (12, 13, -62), (39, 40, -62), (43, 44, -62)):
        w.dim((-1500, p.TRAY[sp[1]]), (-1500, p.TRAY[sp[0]]), sp[2] + 20, 90)
    w.dim((-R1, p.TTL - 6000), (R1, p.TTL - 6000), 0, 0, "Ø<> int.")
    w.dim((-R2, p.CONE_Z0 - 900), (R2, p.CONE_Z0 - 900), 0, 0, "Ø<> int.")
    w.dim((-3300, 0), (3300, 0), -14, 0, "Ø<> int. gonna")
    v.dim((-p.BASE["bc"] / 2, 0), (p.BASE["bc"] / 2, 0), -14, 0, "Ø<> int. tirafondi")
    # tabelle
    x = 565
    y = 1165
    Z = p.ZONE
    b = PR["base"]
    d = M["dinamica"]["esercizio"]
    ac = sum(v_ for g, v_ in MS.items() if "esclus" not in g and "Coib" not in g)
    y = t.tab(
        x,
        y,
        "DATI DI PROGETTO",
        None,
        [
            [
                "Codice di calcolo",
                "ASME BPVC Sez. VIII Div. 1 (valutazione conformità PED 2014/68/UE a cura del fabbricante)",
            ],
            ["Servizio", "Grezzo / idrocarburi + vapore; ambiente con H2S, HCl in testa"],
            ["Capacità", f"{b['bpsd']} BPSD  ({b['kgh'] / 1000:.0f} t/h)  API {b['API']}"],
            [
                "Pressione di progetto",
                f"{Z[0][4]} / {Z[1][4]} / {Z[2][4]} barg (zone I / II / III) e vuoto totale a {p.VACUUM['T']:.0f} °C",
            ],
            ["Temperatura di progetto", f"{Z[0][3]:.0f} / {Z[1][3]:.0f} / {Z[2][3]:.0f} °C"],
            [
                "Esercizio",
                f"testa {PR['testa']['T']:.0f} °C / {PR['testa']['P']} bara - flash {next(s for s in PR['stadi'] if s['sezione'] == 'Flash')['T']:.0f} °C / {b['P_flash']:.2f} bara - fondo {PR['prodotti']['residuo']['T']:.0f} °C",
            ],
            ["MDMT", "-10 °C (da confermare con dati di sito, UCS-66)"],
            ["Sovrasp. corrosione", "3 mm: placcatura integrale non resistente"],
            ["Efficienza giunti", "1.0 - RX/UT 100 %"],
            ["PWHT", "secondo UCS-56 per spessori > 32 mm e zone placcate"],
            ["Prova idraulica", f"{M['collaudo']['P_testa_bar']:.2f} barg in testa, colonna verticale, 21 °C"],
            ["Vento", "EN 1991-1-4: vb 28 m/s, categoria II (assunto)"],
            ["Sisma", "NTC 2018: ag 0.25 g, suolo C, q = 1.5 (assunto)"],
            ["Periodo proprio T1", f"{d['T'][0]:.2f} s   -   freccia testa vento {d['freccia']:.0f} mm"],
            ["Massa acciaio e interni", f"{ac:.0f} t"],
            ["Massa esercizio / idrotest", f"{d['massa_t']:.0f} t / {M['dinamica']['collaudo']['massa_t']:.0f} t"],
        ],
        [48, 205],
        5,
        2.4,
    )
    y = tab_boc(t, x, y - 13, True, 4.9) - 13
    y = t.tab(
        x,
        y,
        "MATERIALI",
        ["Parte", "Materiale", "Spessore"],
        [
            ["Fasciame Ø6400", "SA-516 Gr.70N + placcatura 3 mm", "18+3 / 22+3 (flash zone)"],
            ["Cono, fasciame Ø3600, fondo inf.", "SA-516 Gr.70N + SA-240 410S", "38+3"],
            ["Fondo superiore 2:1", "SA-516 Gr.70N + Monel 400", "20+3 (min. formato 18)"],
            ["Placcatura testa - piatto 5", "SB-127 UNS N04400 (Monel 400)", "3"],
            ["Placcatura restante", "SA-240 Tp 410S", "3"],
            ["Gonna", "SA-516 Gr.70N", "36"],
            ['Tronchetti < 24" / >= 24"', "SA-106 Gr.B / SA-516 Gr.70N calandrato", "tabella bocchelli"],
            ["Flange", "SA-105N, B16.5 / B16.47 serie A, RF", "-"],
            ["Tiranti / dadi", "SA-193 B7 / SA-194 2H", "-"],
            ["Guarnizioni", "spirometalliche 316/grafite, B16.20", "4.5"],
            ["Piatti 1-5 / 6-49", "Monel 400 / SA-240 410S", f"{p.T_DECK}"],
            ["Tirafondi", "36 x M64 SA-193 B7", "-"],
        ],
        [70, 100, 60],
        4.9,
    )
    t.note(
        x,
        y - 12,
        "NOTE GENERALI",
        [
            "1. Tolleranze di forma: UG-80, UG-81; verticalità max 1 mm/m, 25 mm totali; planarità anelli piatti ±3 mm.",
            "2. Nessuna saldatura circonferenziale interferisce con rinforzi, anelli o supporti piatti (verificato sul modello).",
            "3. Foro spia 1/4\" NPT su tutte le piastre di rinforzo, prova aria 1 bar prima dell'idrotest.",
            "4. Interno bocchelli in zona placcata: riporto saldato 3 mm min. (ERNiCu-7 in testa, 309L + 410S/ 316L altrove).",
            "5. PSV sulla linea vapori a valle di N1, a monte di qualsiasi intercettazione (non in fornitura).",
            "6. Spoiler antivortice sul terzo superiore, interrotti a piattaforme e bocchelli.",
            "7. Condizioni di sito, geotecnica e carichi tubazioni sui bocchelli sono assunti: da confermare prima della costruzione.",
        ],
    )
    t.save()


def d2():
    t = Tav(2, "ORIENTAMENTO BOCCHELLI E PIATTAFORME", 841, 594, "1:30")
    k = 30
    v = V(t, 215, 330, k)
    for r, l in ((R1, "CONTORNO"), (R1 + 21, "CONTORNO"), (R1 + 121, "SOTTILE"), (R2, "NASCOSTE")):
        v.ci(0, 0, r, l)
    for a in range(0, 360, 45):
        v.ln(0, 0, 5000 * S(a), 5000 * C(a), "ASSI")
        v.tx(5150 * S(a), 5150 * C(a), f"{a}°", 3, TA.MIDDLE_CENTER, dy=8 if a in (90, 270) else 0)
    v.tx(0, 5450, "N", 6, TA.MIDDLE_CENTER)
    R0, Ro, a0, a1 = R1 + 340, R1 + 340 + p.PLAT_W, 200, 345
    for r in (R0, Ro):
        v.arc(0, 0, r, 90 - a1, 90 - a0, "CARPENTERIA")
    for a in (a0, a1):
        v.ln(R0 * S(a), R0 * C(a), Ro * S(a), Ro * C(a), "CARPENTERIA")
    for a in (215, 330):
        v.ci((R0 + 480) * S(a), (R0 + 480) * C(a), 375, "CARPENTERIA")
        v.tx((R0 + 480) * S(a), (R0 + 480) * C(a), "Scala", 2, TA.MIDDLE_CENTER)
    v.tx(4150 * S(300), 4150 * C(300), "Piattaforme tipiche 200°-345°", 2.4, TA.MIDDLE_CENTER, rot=30)
    s = p.DC["main"]
    ys, yc = R1 - s["ws"], s["wc"] / 2
    for y in (ys, -ys, yc, -yc):
        X = math.sqrt(R1**2 - y**2)
        v.ln(-X, y, X, y, "INTERNI")
    v.tx(0, (R1 + ys) / 2, "downcomer laterale", 2.2, TA.MIDDLE_CENTER)
    v.tx(0, 0, "downcomer centrale / ricezione", 2.2, TA.MIDDLE_CENTER)
    grp = {}
    for n in p.NOZ:
        if n["kind"] in ("radial", "manway", "instr"):
            grp.setdefault(n["az"], []).append(n)
    for az, l in sorted(grp.items()):
        L = 0
        for n in l:
            r = p.PIPE_OD[n["nps"]] / 2
            e = p.noz_proj(n) - p.R_shell(n["z"])
            L = max(L, e)
            a, b = (R1 + 21, r), (R1 + e, r)
            Q = lambda x, y: (x * S(az) + y * C(az), x * C(az) - y * S(az))
            if n is max(l, key=lambda q: q["nps"]):
                v.pl([Q(R1, -r), Q(R1 + e, -r)], "BOCCHELLI")
                v.pl([Q(R1, r), Q(R1 + e, r)], "BOCCHELLI")
                ro = p.FLG[(n["nps"], n["cl"])][0] / 2 if n["cl"] else r
                v.pl([Q(R1 + e, -ro), Q(R1 + e, ro), Q(R1 + e - 60, ro), Q(R1 + e - 60, -ro)], "BOCCHELLI", True)
        X = 4750 if 200 <= az <= 345 or az in (90, 135) else 4300
        tg = [n["tag"] for n in l]
        rr = [", ".join(tg[i : i + 5]) for i in range(0, len(tg), 5)]
        for i, q in enumerate(rr):
            v.tx(
                X * S(az),
                X * C(az),
                q,
                2.5,
                TA.MIDDLE_LEFT if S(az) > 0 else TA.MIDDLE_RIGHT,
                dx=6 if S(az) > 0 else -6,
                dy=3 + -i * 3.6,
            )
    v.dim((-R1, -R1 - 900), (R1, -R1 - 900), -12, 0, "Ø<> int.")
    t.tx(215, 98, "PIANTA DI ORIENTAMENTO (dall'alto, piani a varie quote)", 4, TA.CENTER)
    y = tab_boc(t, 440, 575)
    t.tab(
        440,
        y - 12,
        "PIATTAFORME",
        ["Tag", "EL calpestio", "Settore °", "R int.", "R est.", "Portello"],
        [
            [q["tag"], f0(q["z"]), f"{q['a0']}-{q['a1']}", f0(q["Ri"]), f0(q["Ro"]), q["portello"]]
            for q in M["piattaforme"]
        ],
        [14, 24, 22, 18, 18, 20],
        4.6,
    )
    t.note(
        575,
        y - 12,
        "NOTE",
        [
            "1. Azimut 0° = Nord impianto, senso orario dall'alto.",
            "2. Sporgenza = asse colonna - faccia flangia.",
            "3. Bulloneria flange a cavallo degli assi.",
            "4. Stramazzi e downcomer paralleli all'asse Est-Ovest.",
            "5. Portelli a 270°, in asse ai pannelli attivi: nessuna",
            "    interferenza con downcomer.",
            "6. N12: estremità a saldare di testa (BW).",
        ],
    )
    t.save()


def d3():
    t = Tav(3, "FASCIAME: SVILUPPO E SALDATURE", 841, 594, "1:100 / dettagli 1:2")
    k = 100
    ox, oy = 40, 30
    X = lambda az: az / 360 * math.pi * p.D1
    v = V(t, ox, oy, k, 0, p.BTL - 500)
    for q in M["virole"]:
        c = math.pi * q["D"]
        f = lambda az: X(180) + (az - 180) / 360 * c
        a, b = f(0), f(360)
        v.rect(a, q["z0"], b, q["z1"])
        v.tx(b, (q["z0"] + q["z1"]) / 2, f"{q['n']}  t={q['t']:.0f}+3", 2.2, dx=2, dy=-1)
        v.tx(a, q["z0"], f0(q["z0"]), 1.9, TA.RIGHT, dx=-1.5, dy=-0.7)
        for l in q["long"]:
            v.ln(f(l), q["z0"], f(l), q["z1"])
        for n in p.NOZ:
            if n["kind"] in ("radial", "manway", "instr") and q["z0"] < n["z"] <= q["z1"]:
                v.ci(f(n["az"]), n["z"], p.PIPE_OD[n["nps"]] / 2, "BOCCHELLI")
                bo = BOC[n["tag"]]["pad_od"]
                bo and v.ci(f(n["az"]), n["z"], bo / 2, "SOTTILE")
                v.tx(f(n["az"]), n["z"], n["tag"], 1.7, dx=(bo or 0) / 2 / k + 1.2, dy=-0.6)
    for a in M["anelli"]:
        v.ln(0, a["z"], X(360), a["z"], "NASCOSTE")
        v.tx(X(360), a["z"], a["tag"], 1.8, TA.RIGHT, dx=-1, dy=0.6)
    for z in p.TRAY.values():
        c = math.pi * 2 * p.R_shell(z)
        v.ln(X(180) - c / 2, z, X(180) + c / 2, z, "ASSI")
    for a in range(0, 361, 45):
        v.tx(X(a), p.TTL, f"{a}°", 2.2, TA.CENTER, dy=3)
    v.tx(
        X(180),
        p.TTL,
        "SVILUPPO FASCIAME (vista dall'interno) - tratteggio: anelli AR; assi: supporti piatti",
        3,
        TA.CENTER,
        dy=11,
    )
    t.tab(
        285,
        575,
        "TABELLA VIROLE",
        [
            "Virola",
            "EL inf.",
            "EL sup.",
            "Alt.",
            "Ø int.",
            "Sp.",
            "Sviluppo f.m.",
            "Lamiere",
            "Sald. long. az.°",
            "Placcatura",
        ],
        [
            [
                q["n"],
                f0(q["z0"]),
                f0(q["z1"]),
                f0(q["z1"] - q["z0"]),
                f0(q["D"]),
                f"{q['t']:.0f}+3",
                f"{q['sviluppo']:.0f}",
                q["lamiere"],
                "/".join(f0(a) for a in q["long"]),
                "Monel 400" if "Monel" in q["clad"] else "410S",
            ]
            for q in M["virole"]
        ],
        [13, 15, 15, 13, 13, 13, 23, 15, 28, 22],
        4.6,
    )
    t.tab(
        285,
        470,
        "ANELLI DI IRRIGIDIMENTO (250x28, SA-516 Gr.70N)",
        ["Tag", "EL", "Campo sup.", "Pa amm. bar", "I rich. cm4", "I disp. cm4"],
        [
            [
                a["tag"],
                f0(a["z"]),
                f0(a["L_sup"]),
                f"{a['Pa_bar']:.2f}",
                f"{a['I_rich'] / 1e4:.0f}",
                f"{a['I_disp'] / 1e4:.0f}",
            ]
            for a in M["anelli"]
        ],
        [13, 18, 22, 24, 24, 24],
        4.6,
    )

    def giunto(x, y, t1, t2, tit, sub):
        g = V(t, x, y, 2 if t1 < 30 else 3)
        L = 70
        q = t1 / 3
        A = [
            (-L, 0),
            (-2, 0),
            (-2, 2),
            (-2 - (t1 - 2) * math.tan(math.radians(30)) * 0.0 - 0, 2),
            (-2 - (t1 - 2) * 0.577, t1),
            (-L, t1),
        ]
        B = [(L, 0), (2, 0), (2, 2), (2 + (t2 - 2) * 0.577, t2), (L, t2)]
        for s_ in (A, B):
            g.pl(s_, close=True)
            g.hatch(s_)
        g.rect(-L, -3, -12, 0, "INTERNI")
        g.rect(12, -3, L, 0, "INTERNI")
        g.pl([(-12, -3), (-9, -4.5), (9, -4.5), (12, -3)], "INTERNI")
        g.pl([(-2 - (t1 - 2) * 0.577, t1), (0, t1 + 3), (2 + (t2 - 2) * 0.577, t2)])
        g.dim((-L, 0), (-L, t1), -6, 90)
        g.dim((L, 0), (L, t2), 6, 90)
        t.tx(x, y + t1 / g.k + 9, tit, 2.8, TA.CENTER)
        t.tx(x, y - 8, sub, 2.2, TA.CENTER)
        t.tx(x, y + t1 / g.k + 5, "V 60°, luce 3±1, spalla 2±1", 2.1, TA.CENTER)

    giunto(560, 500, 18, 18, "W1 - giunti long./circ. t=18", "ripresa radice + riporto placcatura (peel-back 12 min.)")
    giunto(680, 500, 22, 18, "W2 - transizione 22/18 (1:3)", "allineamento a filo interno")
    giunto(785, 500, 38, 38, "W3 - giunti t=38 (PWHT)", "scala 1:3")
    # giunto gonna-fondo
    g = V(t, 600, 330, 5, R2, p.BTL)
    a = R2 + 3
    o = a + p.T_HEAD_B
    pt = lambda e, u: ((R2 + e) * math.cos(u), p.BTL - (R2 / 2 + e) * math.sin(u))
    us = [i * 0.55 / 24 for i in range(25)]
    H_ = [(o, p.BTL), (a, p.BTL)] + [pt(3, u) for u in us] + [pt(3 + p.T_HEAD_B, u) for u in us[::-1]]
    g.pl(H_, close=True)
    g.hatch(H_)
    g.pl([(a, p.BTL), (R2, p.BTL)] + [pt(0, u) for u in us], "INTERNI")
    g.rect(R2, p.BTL, a, p.BTL + 180, "INTERNI")
    g.rect(a, p.BTL, o, p.BTL + 180)
    g.hatch([(a, p.BTL), (o, p.BTL), (o, p.BTL + 180), (a, p.BTL + 180)])
    f = lambda z: skR(z) - 36
    zt = p.BTL - 70
    hx = lambda z: next(q for q in (pt(3 + p.T_HEAD_B, u / 400) for u in range(1, 400)) if q[1] <= z)[0]
    zi = next(z for z in range(int(zt), int(zt) - 600, -2) if hx(z) <= f(z) + 1)
    G = [
        (f(zi), zi),
        (f(p.BTL - 620), p.BTL - 620),
        (f(p.BTL - 620) + 36, p.BTL - 620),
        (f(zt) + 36, zt),
        (hx(zt), zt),
    ] + [(hx(z), z) for z in range(int(zt) - 10, zi, -10)]
    g.pl(G, close=True)
    g.hatch(G, "ANSI32")
    wd = [(o, p.BTL - 10), (f(zt) + 38, zt - 10), (hx(zt - 10), zt - 10), (hx(p.BTL - 30), p.BTL - 30)]
    g.pl(wd, close=True)
    g.hatch(wd, "ANSI37", 0.4)
    t.tx(590, 380, "W4 - giunto gonna / fondo inferiore (1:5)", 2.8, TA.CENTER)
    t.tx(
        590,
        375.5,
        f"piena penetrazione, raccordo R13 molato; gola rich. {M['base']['saldatura']['gola_rich']:.0f} mm; 100 % UT+MT",
        2.1,
        TA.CENTER,
    )
    t.note(
        480,
        180,
        "NOTE",
        [
            "1. Sviluppi alla fibra media; ritiri, sovrametalli e cianfrini a cura dell'officina. File DXF 1:1 in taglio-dxf.",
            "2. Saldature longitudinali: distanza minima da rinforzi e fra virole adiacenti "
            + f0(min(q["dist_min"] for q in M["virole"]))
            + " mm.",
            "3. WPS/PQR ASME IX; dissimili con ERNiCu-7 / 309L; RX 100 % cat. A e B, MT/PT 100 % bocchelli.",
            "4. Lamiere placcate SA-264 (410S) / SA-265 (Monel): UT 100 % livello B, resistenza a taglio >= 140 MPa.",
        ],
    )
    t.save()


def d4():
    t = Tav(4, "PIATTI A VALVOLE 2 PASSAGGI - TIPO S E C", 841, 594, "1:20 / 1:10 / 1:1")
    k = 20
    for ox, tp, tit in (
        (180, "S2", "TIPO S (dispari): scarico laterale"),
        (520, "C2", "TIPO C (pari): scarico centrale"),
    ):
        n = dettagli.TIPI[tp][0]
        v = V(t, ox, 405, k)
        P, R, nv = dettagli.pannelli(n)
        s, kd = p.tray_set(n), p.tray_kind(n)
        ys, yc = R1 - s["ws"], s["wc"] / 2
        v.ci(0, 0, R1)
        v.ci(0, 0, R1 - p.SR_W, "NASCOSTE")
        for y0, y1, x0, x1, att, f in P:
            c = dettagli.contorno(y0, y1, x0, x1, R)
            if len(c) > 2:
                v.pl(list(Polygon(c).simplify(1.0).exterior.coords)[:-1], "SOTTILE", True)
            for q in f:
                v.ci(*q, p.VALV_HOLE / 2, "INTERNI")
        for y in (ys, -ys) if kd == "S" else (yc, -yc):
            X = math.sqrt(R1**2 - y * y)
            v.ln(-X, y, X, y)
            v.dim((0, 0), (0, y), 172 if ox < 300 else 170, 90)
        ym = (ys + yc) / 2
        for y in (ym, -ym):
            X = math.sqrt(R1**2 - y * y)
            v.ln(-X, y - 60, X, y - 60, "NASCOSTE")
            v.ln(-X, y + 60, X, y + 60, "NASCOSTE")
        v.ln(-R1 - 200, 0, R1 + 200, 0, "ASSI")
        v.ln(0, -R1 - 200, 0, R1 + 200, "ASSI")
        v.dim((-R1, 0), (R1, 0), -R1 / k - 9, 0, "Ø<> int.")
        t.tx(ox, 585 - 3, tit, 3.6, TA.CENTER)
        t.tx(
            ox,
            228,
            f'{len([1 for q in P])} pannelli passanti da portello 24" - {sum(len(q[5]) for q in P)} valvole',
            2.6,
            TA.CENTER,
        )
    # sezione tipica N-S
    v = V(t, 150, 90, 25)
    s = p.DC["main"]
    ys, yc = R1 - s["ws"], s["wc"] / 2
    ym = (ys + yc) / 2
    for z, kd in ((0, "S"), (610, "C"), (1220, "S")):
        for sg in (1, -1):
            v.ln(sg * R1, -150, sg * R1, 1500)
            v.ln(sg * (R1 + 21), -150, sg * (R1 + 21), 1500)
            v.rect(sg * (R1 - 75), z - 15, sg * R1, z - 3, "SOTTILE")
            a, b = (0, ys) if kd == "S" else (yc, R1 - 12)
            v.ln(sg * a, z, sg * b, z, "INTERNI")
            y = ys if kd == "S" else yc
            v.ln(sg * y, z + 50, sg * y, max(z - 610 + s["gap"], -150), "INTERNI")
            v.rect(sg * ym - 60, z - 273, sg * ym + 60, z - 3, "SOTTILE")
            v.ln(sg * ym, z - 263, sg * ym, z - 13, "SOTTILE")
    v.dim((-R1, 0), (-R1, 610), -8, 90)
    v.dim((-ys, 0), (-R1, 0), -14)
    v.dim((-yc, 0), (yc, 0), -14)
    v.dim((yc, 0), (ys, 0), -14, 0, "<> percorso")
    v.dim((ys, 1220), (ys, 1270), 12, 90)
    v.dim((yc, 0), (yc, s["gap"]), 8, 90)
    t.tx(150, 158, "SEZIONE TIPICA (1:25)", 3.2, TA.CENTER)
    # valvola 1:1
    v = V(t, 360, 110, 1)
    td = p.T_DECK
    r = p.VALV_HOLE / 2
    v.rect(-60, -td, -r, 0)
    v.rect(r, -td, 60, 0)
    v.hatch([(-60, -td), (-r, -td), (-r, 0), (-60, 0)])
    v.hatch([(60, -td), (r, -td), (r, 0), (60, 0)])
    v.rect(-24, 8, 24, 9.5, "INTERNI")
    for sg in (1, -1):
        v.pl(
            [
                (sg * 18.3, 8),
                (sg * 18.3, -10.8),
                (sg * 23.3, -10.8),
                (sg * 23.3, -9.3),
                (sg * 16.8, -9.3),
                (sg * 16.8, 8),
            ],
            "INTERNI",
            True,
        )
    v.dim((-r, -td), (r, -td), -22, 0, "Ø<>")
    v.dim((-24, 9.5), (24, 9.5), 9, 0, "Ø<>")
    v.dim((60, 0), (60, 8), 8, 90, "alzata <>")
    t.tx(360, 140, "VALVOLA Ø48 (1:1) - 410S sp. 1.5, 3 zampe a 120°", 3, TA.CENTER)
    t.tab(
        445,
        215,
        "GEOMETRIA PER TIPO",
        ["Tipo", "Piatti", "Ø int.", "Pannelli", "Valvole", "Scarico", "Larg. DC", "Stramazzo", "Luce DC"],
        [
            [
                a["tipo"],
                dettagli.TIPI[a["tipo"]][1].replace("piatti ", ""),
                f0(p.tray_D(dettagli.TIPI[a["tipo"]][0])),
                a["pannelli"],
                a["fori"],
                "laterale" if a["tipo"][0] == "S" else "centrale",
                f0(p.tray_set(dettagli.TIPI[a["tipo"]][0])["ws" if a["tipo"][0] == "S" else "wc"]),
                f"{p.WEIR:.0f}",
                f0(p.tray_set(dettagli.TIPI[a["tipo"]][0])["gap"]),
            ]
            for a in json.load(open(OUT / "piatti_officina.json"))
        ],
        [12, 32, 16, 18, 18, 20, 20, 20, 18],
        4.8,
    )
    t.note(
        445,
        172,
        "NOTE",
        [
            f"1. Pannelli 410S {p.T_DECK} mm (12 ga), Monel 400 per piatti 1-5; giochi fra pannelli 4 mm.",
            "2. Livellamento: ±3 mm sul diametro; stramazzi regolabili ±10 mm, ±1.5 mm.",
            "3. Pannello centrale di ogni passaggio rimovibile dall'alto e dal basso (passo d'uomo).",
            "4. Piatti 40-43 (wash): stramazzi a palizzata, 50 % chiuso.",
            "5. Piatti 43 e 49: vaschette di guardia idraulica 170 mm.",
            f"6. Travi principali I {M['travi']['h']:.0f}+2x{M['travi']['tf']:.0f}: freccia {M['travi']['freccia']:.1f} mm (amm. {M['travi']['amm']:.1f}) con {M['travi']['q_kPa']} kPa.",
            "7. Morsetteria pannelli: M10 410 a passo 150. Il fornitore piatti conferma il rating idraulico.",
        ],
    )
    t.save()


def d5():
    t = Tav(5, "GONNA, PIASTRA DI BASE E TIRAFONDI", 841, 594, "1:40 / 1:5")
    B = p.BASE
    v = V(t, 130, 330, 40)
    for sg in (1, -1):
        v.pl([(sg * skR(60), 60), (sg * skR(p.BTL - 60), p.BTL - 60)])
        v.pl([(sg * (skR(60) - 36), 60), (sg * (skR(p.BTL - 60) - 36), p.BTL - 60)])
        v.rect(sg * B["id"] / 2, 0, sg * B["od"] / 2, 60)
        v.rect(sg * skR(450), 450, sg * (B["od"] / 2 - 15), 490)
        v.rect(sg * (R2 + 3), p.BTL, sg * (R2 + 41), p.BTL + 600)
        v.ln(sg * B["bc"] / 2, -200, sg * B["bc"] / 2, 700, "ASSI")
    v.ell(0, p.BTL, R2 + 41, R2 / 2 + 41, math.pi, 2 * math.pi)
    v.ell(0, p.BTL, R2, R2 / 2, math.pi, 2 * math.pi)
    v.ln(-R2 - 100, p.BTL, R2 + 100, p.BTL, "ASSI")
    v.ln(0, -300, 0, p.BTL + 800, "ASSI")
    zz = p.BTL - 900 - 330 - 609.6
    v.ci(0, zz, 330, "NASCOSTE")
    v.tx(0, zz, "Ø660 az 0°", 2.2, TA.MIDDLE_CENTER)
    for sg in (1, -1):
        v.ell(sg * skR(1150), 1150, 60, 305, 0, 2 * math.pi, "BOCCHELLI")
    v.tx(-skR(1150), 1150, "Boccaporti Ø610 az 90° e 270°", 2.2, dx=8, dy=-1)
    v.dim((-skR(0), 0), (-skR(0), p.BTL), -14, 90)
    v.dim((-skR(1150), 0), (-skR(1150), 1150), -6, 90)
    v.dim((0, 0), (0, zz), 12, 90)
    v.dim((-p.SKIRT_D_BASE / 2, 0), (p.SKIRT_D_BASE / 2, 0), -14, 0, "Ø<> int.")
    v.dim((-B["bc"] / 2, 0), (B["bc"] / 2, 0), -21, 0, "Ø<> int. bulloni")
    v.dim((-R2 - 3, p.BTL + 600), (R2 + 3, p.BTL + 600), 8, 0, "Ø<> int.")
    t.tx(130, 566, "SEZIONE GONNA (1:40)", 3.4, TA.CENTER)
    v.tx(R2 - 700, p.BTL - 1250, "8 sfiati Ø102", 2.2)
    w = V(t, 130, 185, 40)
    w.ci(0, 0, B["od"] / 2)
    w.ci(0, 0, B["id"] / 2)
    w.ci(0, 0, p.SKIRT_D_BASE / 2, "NASCOSTE")
    w.ci(0, 0, p.SKIRT_D_BASE / 2 + 36, "NASCOSTE")
    w.ci(0, 0, B["bc"] / 2, "ASSI")
    for i in range(B["n"]):
        a = (i + 0.5) * 360 / B["n"]
        w.ci(B["bc"] / 2 * S(a), B["bc"] / 2 * C(a), 36, "BOCCHELLI")
        for e in (96, -96):
            q = lambda r: (r * S(a) + e * C(a), r * C(a) - e * S(a))
            w.ln(*q(p.SKIRT_D_BASE / 2 + 36), *q(B["od"] / 2 - 25), "SOTTILE")
    for a in (0, 90, 180, 270):
        w.ln(0, 0, 3900 * S(a), 3900 * C(a), "ASSI")
        w.tx(4050 * S(a), 4050 * C(a), f"{a}°", 2.6, TA.MIDDLE_CENTER)
    w.tx(0, 200, f"{B['n']} fori Ø72 a {360 / B['n']:.0f}°, primo a {180 / B['n']:.0f}°", 2.6, TA.CENTER)
    w.tx(0, -300, f"Ø est. {B['od']:.0f}  Ø int. {B['id']:.0f}  sp. {B['t']:.0f}", 2.6, TA.CENTER)
    t.tx(130, 72, "PIANTA PIASTRA DI BASE (1:40)", 3.4, TA.CENTER)
    g = V(t, 390, 400, 5, B["bc"] / 2, 0)
    sk = lambda z: skR(z)
    H = B["chair_h"]
    q = [(sk(60) - 36, 60), (sk(60), 60), (sk(640), 640), (sk(640) - 36, 640)]
    g.pl(q, close=True)
    g.hatch(q)
    q = [(B["id"] / 2, 0), (B["od"] / 2, 0), (B["od"] / 2, 60), (B["id"] / 2, 60)]
    bc = B["bc"] / 2
    for a, b in ((B["id"] / 2, bc - 36), (bc + 36, B["od"] / 2)):
        g.rect(a, 0, b, 60)
        g.hatch([(a, 0), (b, 0), (b, 60), (a, 60)])
    for a, b in ((sk(H), bc - 36), (bc + 36, B["od"] / 2 - 15)):
        g.rect(a, H, b, H + 40)
        g.hatch([(a, H), (b, H), (b, H + 40), (a, H + 40)])
    g.pl([(sk(60), 60), (B["od"] / 2 - 25, 60), (B["od"] / 2 - 25, H), (sk(H), H)], "SOTTILE")
    g.rect(bc - 32, -140, bc + 32, H + 240, "BOCCHELLI")
    g.rect(bc - 55, H + 40, bc + 55, H + 91, "BOCCHELLI")
    g.rect(bc - 55, H + 91, bc + 55, H + 142, "BOCCHELLI")
    g.ln(bc, -170, bc, H + 280, "ASSI")
    g.rect(B["id"] / 2 - 40, -50, B["od"] / 2 + 40, 0, "NASCOSTE")
    g.tx(B["od"] / 2 + 45, -40, "malta 50", 2.2)
    g.dim((B["od"] / 2, 0), (B["od"] / 2, 60), 10, 90)
    g.dim((B["od"] / 2, 60), (B["od"] / 2, H), 10, 90)
    g.dim((B["od"] / 2, H), (B["od"] / 2, H + 40), 10, 90)
    g.dim((sk(H), H + 40), (bc, H + 40), 24)
    g.dim((B["id"] / 2, 0), (B["od"] / 2, 0), -16)
    g.dim((bc, 0), (B["od"] / 2, 0), -24)
    t.tx(390, 562, "SEDIA TIRAFONDO M64 (1:5)", 3.4, TA.CENTER)
    t.tx(
        390,
        556,
        f"2 nervature sp. {B['gus']:.0f} per tirafondo, luce 170; preserraggio a cura montaggio",
        2.2,
        TA.CENTER,
    )
    b = M["base"]
    r = [
        [c, f"{x['N_kN']:.0f}", f"{x['M_MNm']:.1f}", f"{x['F_tiraf_kN']:.0f}", f"{x['sigma']:.0f}"]
        for c, x in b["tirafondi"].items()
    ]
    y = t.tab(
        510,
        570,
        "CARICHI ALLA BASE (non fattorizzati / sisma di progetto q=1.5)",
        ["Condizione", "N kN (0.85 G)", "M MNm", "Traz. tirafondo kN", "σ MPa"],
        r,
        [35, 32, 25, 40, 22],
        5.2,
        2.4,
    )
    d = M["dinamica"]
    y = t.tab(
        510,
        y - 14,
        "AZIONI ALLA BASE PER FONDAZIONE",
        ["Condizione", "Peso kN", "V vento kN", "M vento MNm", "V sisma kN", "M sisma MNm"],
        [
            [
                c,
                f"{d[c]['N'][0] / 1e3:.0f}",
                f"{d[c]['V_vento'][0] / 1e3:.0f}",
                f"{d[c]['M_vento'][0] / 1e6:.1f}",
                f"{d[c]['V_sisma'][0] / 1e3:.0f}" if "V_sisma" in d[c] else "-",
                f"{d[c]['M_sisma'][0] / 1e6:.1f}" if "M_sisma" in d[c] else "-",
            ]
            for c in ("montaggio", "vuoto", "esercizio", "collaudo")
        ],
        [30, 25, 28, 30, 28, 30],
        5.2,
        2.4,
    )
    y = t.tab(
        510,
        y - 14,
        "VERIFICHE",
        ["Elemento", "Calcolato", "Ammissibile / adottato"],
        [
            ["Tirafondi M64 B7", f"{b['sigma_max']:.0f} MPa", f"{b['amm']:.0f} MPa"],
            ["Pressione su calcestruzzo", f"{b['pressione_cls']:.1f} MPa", "14.2 MPa (C30/37)"],
            ["Piastra di base", f"{b['t_base_rich']:.0f} mm", f"{b['t_base']:.0f} mm"],
            ["Anello superiore sedie", f"{b['t_sedia_rich']:.0f} mm", f"{b['t_sedia']:.0f} mm"],
            ["Saldatura gonna/fondo", f"{b['saldatura']['gola_rich']:.0f} mm", f"{p.T_SKIRT:.0f} mm"],
        ],
        [60, 40, 50],
        5.2,
        2.4,
    )
    t.note(
        510,
        y - 12,
        "NOTE",
        [
            "1. Dima tirafondi fornita dal costruttore; tolleranza interasse ±3 mm.",
            "2. Protezione al fuoco 50 mm esterna, REI 120, da EL 500.",
            "3. Fondazione esclusa: plinto da dimensionare con relazione geotecnica.",
            "4. Pozzetti tirafondi e chiave di taglio a cura opere civili.",
            "5. Messa a terra: 2 orecchie inox a 45° e 225°.",
        ],
    )
    t.save()


def d6():
    t = Tav(6, "BOCCHELLI E PORTELLI - DETTAGLI TIPICI", 841, 594, "1:10 / 1:5")

    def sez(ox, oy, k, tag, tit, cieca=False):
        n = next(q for q in p.NOZ if q["tag"] == tag)
        b = BOC[tag]
        r, tn = p.PIPE_OD[n["nps"]] / 2, p.NOZ_T[n["nps"]]
        ts = b["t_parete"]
        L = p.noz_proj(n) - p.R_shell(n["z"])
        od, bc, nb, dh, tf, H, rf, hub, bl = p.FLG[(n["nps"], n["cl"])]
        v = V(t, ox, oy, k)
        po, te = b["pad_od"] / 2, b["pad_t"]
        W = max(po, od / 2) + 160
        for sg in (1, -1):
            q = [(0 + 3, sg * r), (3 + ts, sg * r), (3 + ts, sg * W), (3, sg * W)]
            v.pl(q, close=True)
            v.hatch(q)
            v.rect(0, sg * r, 3, sg * W, "INTERNI")
            q = [(3 + ts, sg * (r + 4)), (3 + ts + te, sg * (r + 10)), (3 + ts + te, sg * po), (3 + ts, sg * po)]
            v.pl(q, close=True)
            v.hatch(q, "ANSI32")
            q = [
                (0, sg * (r - tn)),
                (L, sg * (r - tn)),
                (L, sg * rf / 2),
                (L - 2, sg * rf / 2),
                (L - 2, sg * od / 2),
                (L - tf, sg * od / 2),
                (L - tf, sg * hub / 2),
                (L - H, sg * r),
                (0, sg * r),
            ]
            v.pl(q, close=True)
            v.hatch(q)
            v.pl([(3 + ts, sg * (r + 4)), (3 + ts + te + 12, sg * r), (3 + ts + te, sg * (r + 12))])
            v.pl([(3 + ts, sg * (po + 12)), (3 + ts + te, sg * po)])
            v.rect(0, sg * (r - tn - 3), L - 2, sg * (r - tn), "INTERNI")
            v.ln(L - tf - 40, sg * bc / 2, L + 40, sg * bc / 2, "ASSI")
            if cieca:
                d = dh - 3
                v.rect(L - tf - d * 1.1, sg * bc / 2 - d / 2, L + tf + 3 + d * 1.1, sg * bc / 2 + d / 2, "BOCCHELLI")
        if cieca:
            v.rect(L + 3, -od / 2, L + 3 + tf, od / 2)
        v.ln(-80, 0, L + 150, 0, "ASSI")
        v.dim((0, -W), (L, -od / 2), -8)
        v.dim((L, -r), (L, r), 14 + (tf + 60) / k, 90, "Ø<>")
        v.dim((3 + ts + te, -po), (3 + ts + te, po), -20 - ts / k, 90, "Ø<> rinforzo")
        v.dim((L - H, od / 2), (L, od / 2), 8)
        v.dim((3, W), (3 + ts, W), 6)
        t.tx(ox + L / 2 / k, oy + W / k + 16, tit, 3.2, TA.CENTER)

    sez(70, 420, 10, "N6", 'BOCCHELLO CON RINFORZO - N6 20" cl.300 (1:10)')
    sez(245, 420, 10, "M8", 'PORTELLO 24" cl.300 (1:10)', True)
    sez(70, 170, 5, "N11", 'BOCCHELLO 8" cl.300 - N11 (1:5)')
    n = next(q for q in p.NOZ if q["tag"] == "T7")
    v = V(t, 260, 190, 4)
    L = p.noz_proj(n) - R1
    od, bc, nb, dh, tf, H, rf, hub, bl = p.FLG[(2, 300)]
    r, tn = 30.15, p.NOZ_T[2]
    for sg in (1, -1):
        q = [(3, sg * r), (21, sg * r), (21, sg * 190), (3, sg * 190)]
        v.pl(q, close=True)
        v.hatch(q)
        q = [
            (0, sg * (r - tn)),
            (L, sg * (r - tn)),
            (L, sg * rf / 2),
            (L - 2, sg * rf / 2),
            (L - 2, sg * od / 2),
            (L - tf, sg * od / 2),
            (L - tf, sg * hub / 2),
            (L - H, sg * r),
            (0, sg * r),
        ]
        v.pl(q, close=True)
        v.hatch(q)
        v.pl([(21, sg * (r + 12)), (33, sg * r)])
    v.ln(-30, 0, L + 40, 0, "ASSI")
    v.dim((0, -190), (L, -od / 2), -8)
    t.tx(290, 250, 'BOCCHELLI STRUMENTI 2" cl.300 (1:4)', 3.2, TA.CENTER)
    fl = sorted({(n["nps"], n["cl"]) for n in p.NOZ if n["cl"]})
    r = []
    for f in fl:
        a = p.FLG[f]
        r.append(
            [
                f'{f[0]}" cl.{f[1]}',
                "B16.47 A" if f[0] > 24 else "B16.5",
                f"{a[0]}",
                f"{a[1]}",
                a[2],
                f"{a[3]}",
                f"{a[4]}",
                f"{a[5]}",
                f"{a[6]}",
                a[8],
                ", ".join(q["tag"] for q in p.NOZ if (q["nps"], q["cl"]) == f)[:44],
            ]
        )
    y = t.tab(
        415,
        575,
        "FLANGE WN RF",
        ["Flangia", "Norma", "Ø est.", "Int. fori", "N.", "Ø foro", "Sp.", "Alt.", "Ø RF", "Tirante", "Bocchelli"],
        r,
        [24, 20, 18, 19, 10, 17, 15, 17, 17, 18, 72],
        5,
    )
    y = t.tab(
        415,
        y - 14,
        "RINFORZO APERTURE UG-37 (mm²)",
        ["Tag", "t parete", "t rich.", "A rich.", "A1 fasciame", "A2 bocch.", "A5 piastra", "A disp.", "Utilizzo"],
        [
            [
                b["tag"],
                f"{b['t_parete']:.1f}",
                f"{b['tr']:.1f}",
                f0(b["A_rich"]),
                f0(b["A1"]),
                f0(b["A2"]),
                f0(b["A5"]),
                f0(b["A_disp"]),
                f"{b['uso']:.2f}",
            ]
            for b in M["bocchelli"]
            if b["nps"] > 3
        ],
        [14, 20, 18, 22, 26, 24, 24, 22, 20],
        4.6,
    )
    t.note(
        415,
        y - 12,
        "NOTE",
        [
            "1. Saldatura bocchello/fasciame a piena penetrazione (UW-16.1), raccordi R3; piastre in 1 pezzo o 2 semianelli.",
            "2. Interno: riporto 3 mm; sede RF riportata in zona Monel (ERNiCu-7).",
            "3. Portelli con gruetta e guarnizione spirometallica; scaletta interna in corrispondenza.",
            "4. Carichi esterni ammissibili sui bocchelli: verifica WRC 537/FEM quando noti i carichi di tubazione.",
        ],
    )
    t.save()


def d7():
    import cad

    t = Tav(7, "PIATTI A CAMINI, INGRESSO CARICA, DISTRIBUTORI", 841, 594, "1:25")
    k = 25
    v = V(t, 160, 420, k)
    v.ci(0, 0, R1)
    v.ci(0, 0, R1 - 90, "NASCOSTE")
    for x, y in cad.riser_pos():
        v.ci(x, y, CAM["d"] / 2, "INTERNI")
        v.ci(x, y, CAM["hat"] / 2, "SOTTILE")
    v.rect(-R1 + 250, -400, R1 - 250, 400)
    v.rect(R1 - 250, -254, R1 + 420, 254, "BOCCHELLI")
    v.tx(0, 60, "CANALE DI RACCOLTA 800 x 600", 2.6, TA.CENTER)
    v.tx(R1 + 420, 0, "N4 / N6 / N8 az 90°", 2.4, dx=-14, dy=14)
    for sx in (1, -1):
        for sy in (1, -1):
            v.ci(sx * 700, sy * (R1 - 330), 136.5, "BOCCHELLI")
        for y in (1137,):
            X = math.sqrt(R1**2 - y * y)
            v.ln(-X, sx * y, X, sx * y, "NASCOSTE")
    v.dim((-R1, 0), (R1, 0), -R1 / k - 8, 0, "Ø<> int.")
    v.dim((-450, 2150), (450, 2150), 50)
    v.dim((-1350, 800), (-1350, 1475), -95, 90)
    v.dim((-1350, 1475), (-1350, 2150), -95, 90)
    t.tx(160, 575, "PIATTO A CAMINI CT1 / CT3 (1:25)", 3.4, TA.CENTER)
    t.tx(
        160,
        268,
        f"CT2: 4 troppo pieno Ø273 sul canale centrale (x = -1500, -600, 300, 1200). Area camini {I['camini'][0]['area_pct']:.1f} %",
        2.3,
        TA.CENTER,
    )
    w = V(t, 160, 150, k)
    for sg in (1, -1):
        w.rect(sg * R1, -1500, sg * (R1 + 21), 1500)
        w.ln(sg * 400, 0, sg * (R1 - 12), 0)
        w.rect(sg * (R1 - 90), -26, sg * R1, -10, "SOTTILE")
        w.rect(sg * 1137 - 75, -340, sg * 1137 + 75, -12, "SOTTILE")
        w.rect(sg * (R1 - 330) - 136, -1420, sg * (R1 - 330) + 136, 450, "BOCCHELLI")
        for y in (800, 1475, 2150):
            w.rect(sg * y - 225, 0, sg * y + 225, CAM["h"], "INTERNI")
            w.pl([(sg * y - 320, 830), (sg * y, 940), (sg * y + 320, 830)], "INTERNI", True)
    w.pl([(-400, 0), (-400, -600), (400, -600), (400, 0)])
    w.ln(-R1, 450, -2300, 450, "NASCOSTE")
    w.ln(0, -1500, 0, 1500, "ASSI")
    w.dim((-R1, 0), (-R1, 650), -8, 90)
    w.dim((400, -600), (400, 0), 10, 90)
    w.dim((R1, 0), (R1, 450), 8, 90, "sfioro <>")
    w.dim((1475, 650), (1475, 830), 28, 90)
    t.tx(160, 218, "SEZIONE N-S (1:25)", 3.2, TA.CENTER)
    # ingresso
    v = V(t, 450, 420, k)
    v.ci(0, 0, R1)
    od = p.PIPE_OD[42] / 2
    xi = R1 - 40
    L = 4700
    w0, w1 = 620, 210
    v.pl([(xi, w0 + 260), (xi - L, w1 + 160), (xi - L, -w1 - 160), (xi, -w0 - 260)], "INTERNI", True)
    v.rect(R1, -od, R1 + 475, od, "BOCCHELLI")
    v.ln(-R1 - 200, 0, R1 + 650, 0, "ASSI")
    v.tx(R1 + 475, 0, 'N12 42" BW az 135°', 2.4, dx=2)
    for i in range(11):
        x = xi - 420 - (L - 520) * i / 10
        y = w0 - (w0 - w1) * i / 10
        for sg in (1, -1):
            v.pl(
                [(x + 130, sg * y), (x, sg * y)]
                + [(x - 230 * S(a), sg * (y + 230 - 230 * C(a))) for a in range(0, 72, 8)],
                "INTERNI",
            )
    v.dim((xi - L, -w1 - 160), (xi, -w0 - 260), -14)
    b = next(q for q in I["bocchelli"] if q["tag"] == "N12")
    t.tx(450, 575, "DISPOSITIVO DI INGRESSO A PALETTE N12 (1:25)", 3.4, TA.CENTER)
    t.tx(
        450,
        268,
        f"22 alette sp. 6, altezza {2 * od + 160:.0f}; v = {b['u']:.1f} m/s, ρv² = {b['rhov2']:.0f} Pa. Geometria ruotata sull'asse N12",
        2.3,
        TA.CENTER,
    )
    v = V(t, 420, 170, k)
    zc = 0
    v.ci(0, 0, R2)
    v.rect(-1500, -136, R2 + 350, 136, "INTERNI")
    v.tx(R2 + 350, 0, 'N13 10"', 2.4, dx=2)
    for x in (-1150, -400, 350, 1100):
        Y = math.sqrt((R2 - 150) ** 2 - (abs(x) + 60) ** 2)
        v.rect(x - 57, 136, x + 57, Y, "INTERNI")
        v.rect(x - 57, -Y, x + 57, -136, "INTERNI")
    v.dim((-1150, -1000), (-400, -1000), -36)
    v.dim((-R2, 0), (R2, 0), -R2 / k - 8, 0, "Ø<> int.")
    t.tx(420, 248, "DISTRIBUTORE VAPORE N13 (1:25)", 3.2, TA.CENTER)
    y = t.tab(
        620,
        570,
        "PIATTI A CAMINI",
        ["Tag", "EL", "Prelievo m³/h", "u camini m/s", "Δp mbar"],
        [
            [c["tag"], f0(p.CT[c["tag"]]), f"{c['prelievo_m3h']:.0f}", f"{c['u']:.1f}", f"{c['dp_mbar']:.1f}"]
            for c in I["camini"]
        ],
        [16, 22, 34, 32, 26],
        5.2,
        2.4,
    )
    y = t.tab(
        620,
        y - 14,
        "DISTRIBUTORI LIQUIDO",
        ["Tag", "Piatto", "Tipo", "Fori"],
        [
            ["N2", "1", 'tubo 8" diametrale', "Ø22 passo 100, 2 file"],
            ["N3", "13", 'tubo 12" diametrale', "Ø22 passo 100, 2 file"],
            ["N5", "26", 'H 12" + 2 lat. 8"', "Ø18 passo 110"],
            ["N7", "37", 'tubo 10" diametrale', "Ø22 passo 100, 2 file"],
        ],
        [14, 18, 52, 56],
        5.2,
        2.4,
    )
    t.note(
        620,
        y - 14,
        "NOTE",
        [
            "1. Camini Ø450x4, cappelli Ø640, gambe 3x40x6.",
            "2. Lamiera 410S 10 mm, saldata a tenuta all'anello;",
            "    prova di tenuta con acqua (max 25 mm/20 min).",
            "3. Rompivortice N14: crociera 2 piatti 16 mm + disco Ø812.",
            "4. Numero e diametro fori distributori da finalizzare con",
            "    portate minime/massime contrattuali.",
            "5. Alette in 410S; valutare 317L se TAN > 0.5.",
        ],
    )
    t.save()


if __name__ == "__main__":
    for i in sys.argv[1:] or "1234567":
        globals()["d" + i]()
