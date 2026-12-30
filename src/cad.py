"""C-101 - Modello solido parametrico (build123d / OpenCASCADE). Assi: X=Est, Y=Nord, Z=EL (mm).
modello() restituisce la lista dei componenti; esporta.py produce STEP, mesh per il viewer e distinta."""

import copy, json, math
from build123d import *
import parametri as p
from idraulica import CAM
from percorsi import DATI as OUT

M = json.load(open(OUT / "meccanica.json"))
RHO = 7.85e-6
C_ = dict(
    shell="#9aa3a8",
    clad="#c9b98f",
    monel="#b7c4a8",
    skirt="#7d868b",
    noz="#b5554a",
    flg="#8f9aa0",
    pad="#7a8489",
    tray="#c8ccd0",
    dc="#9fb4c4",
    beam="#6f8798",
    ct="#d3a96a",
    inlet="#d9793f",
    dist="#5f9ea0",
    plat="#d8b13a",
    rail="#e0bf4a",
    ladder="#d8b13a",
    ring="#69757c",
    strake="#8d979c",
    bolt="#4c5257",
    pipe="#a9b2b7",
    conc="#b8b4aa",
    ins="#dfe3e6",
)

items = []
_cache = {}


def add(name, group, shape, color, mat="SA-516 Gr.70N", key=None, z=0.0, tag="", rho=RHO, meta=None, qty=1):
    """key: forma condivisa (istanze); la forma con key e' definita a z=0 e traslata a z"""
    items.append(
        dict(
            name=name,
            group=group,
            shape=shape,
            color=C_[color],
            mat=mat,
            key=key or name,
            z=z,
            tag=tag,
            rho=rho,
            meta=meta or {},
            qty=qty,
        )
    )


def az(a):
    return Rot(0, 0, 90 - a)  # asse X locale -> azimut


def cyl(r, h, z=0.0):
    return Pos(0, 0, z) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def tube(ro, ri, h, z=0.0):
    return cyl(ro, h, z) - cyl(ri, h + 2, z - 1)


def xcyl(r, x0, x1, z=0.0):
    return Pos(x0, 0, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def xtube(ro, ri, x0, x1, z=0.0):
    return xcyl(ro, x0, x1, z) - xcyl(ri, x0 - 1, x1 + 1, z)


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def comp(l):
    return (
        Compound(children=[])
        if not l
        else Compound([s for x in l for s in (x.solids() if hasattr(x, "solids") else [x])])
    )


def frustum(r0, r1, h, z):
    return Pos(0, 0, z) * Cone(r0, r1, h, align=(Align.CENTER, Align.CENTER, Align.MIN))


def head(Di, t, top=True, off=0.0, z=0.0):
    """fondo ellissoidale 2:1; off = distanza dalla superficie interna placcata"""
    a, b = Di / 2 + off, Di / 4 + off

    def half(a, b):
        with BuildPart() as q:
            with BuildSketch(Plane.XZ):
                with BuildLine():
                    EllipticalCenterArc((0, 0), a, b, start_angle=0, arc_size=90)
                    Line((0, b), (0, 0))
                    Line((0, 0), (a, 0))
                make_face()
            revolve(axis=Axis.Z)
        return q.part

    s = half(a + t, b + t) - half(a, b)
    if not top:
        s = Rot(180, 0, 0) * s
    return Pos(0, 0, z) * s


# ---------------------------------------------------------------- INVOLUCRO
BOC = {b["tag"]: b for b in M["bocchelli"]}


def t_vir(z):
    return next((v["t"] for v in M["virole"] if v["z0"] <= z < v["z1"]), p.T_CONE / math.cos(math.radians(p.CONE_A)))


def R_out(z):
    return p.R_shell(z) + 3 + t_vir(z) if z >= p.BTL else skirt_R(z) + p.T_SKIRT + 1


def radial(n):
    return n["kind"] in ("radial", "manway", "instr")


def fori(z0, z1, off=0.0):
    """solidi di foratura (Ø esterno bocchello) che interessano l'intervallo z0-z1"""
    r = []
    for n in p.NOZ:
        ro = p.PIPE_OD[n["nps"]] / 2
        if radial(n) and z0 - ro - 5 < n["z"] < z1 + ro + 5:
            r.append(az(n["az"]) * xcyl(ro + off, p.R_shell(n["z"]) - 500, p.R_shell(n["z"]) + 400, n["z"]))
    return r


def involucro():
    for v in M["virole"]:
        R, h = v["D"] / 2, v["z1"] - v["z0"]
        f = fori(v["z0"], v["z1"])
        s = tube(R + 3 + v["t"], R + 3, h, v["z0"])
        c = tube(R + 3, R, h, v["z0"])
        for q in f:
            s = s - q
            c = c - q
        monel = "Monel" in v["clad"]
        add(f"Virola {v['n']}", "Fasciame", s, "shell", tag=v["n"], meta=dict(D=v["D"], t=v["t"], h=h, z=v["z0"]))
        add(f"Placcatura {v['n']}", "Placcatura", c, "monel" if monel else "clad", mat=v["clad"], tag=v["n"])
    z0, z1 = p.CONE_Z0, p.CONE_Z1
    h = z1 - z0
    ca = math.cos(math.radians(p.CONE_A))
    t = p.T_CONE / ca
    k = 3 / ca
    r0, r1 = p.D2 / 2, p.D1 / 2
    add(
        "Cono di transizione",
        "Fasciame",
        frustum(r0 + k + t, r1 + k + t, h, z0) - frustum(r0 + k, r1 + k, h, z0),
        "shell",
        tag="K1",
        meta=dict(t=p.T_CONE, z=z0),
    )
    add(
        "Placcatura cono",
        "Placcatura",
        frustum(r0 + k, r1 + k, h, z0) - frustum(r0, r1, h, z0),
        "clad",
        mat="SA-240 410S",
        tag="K1",
    )
    ht, hc = head(p.D1, p.T_HEAD_T, True, 3, p.TTL), head(p.D1, 3, True, 0, p.TTL)
    for n in p.NOZ:
        if n["kind"] in ("top", "headtop"):
            r = n.get("r", 0)
            a = math.radians(n["az"])
            q = Pos(r * math.sin(a), r * math.cos(a), 0) * cyl(p.PIPE_OD[n["nps"]] / 2, 3000, p.TTL)
            ht -= q
            hc -= q
    add("Fondo superiore ellissoidale 2:1", "Fasciame", ht, "shell", tag="F1", meta=dict(t=p.T_HEAD_T, z=p.TTL))
    add("Placcatura fondo superiore", "Placcatura", hc, "monel", mat="SB-127 N04400 (Monel 400)", tag="F1")
    q = cyl(p.PIPE_OD[16] / 2, 2000, p.BTL - 2500)
    add(
        "Fondo inferiore ellissoidale 2:1",
        "Fasciame",
        head(p.D2, p.T_HEAD_B, False, 3, p.BTL) - q,
        "shell",
        tag="F2",
        meta=dict(t=p.T_HEAD_B, z=p.BTL),
    )
    add(
        "Placcatura fondo inferiore",
        "Placcatura",
        head(p.D2, 3, False, 0, p.BTL) - q,
        "clad",
        mat="SA-240 410S",
        tag="F2",
    )


def anelli():
    for a in M["anelli"]:
        R = p.R_shell(a["z"]) + 3 + a["t"]
        s = tube(R + a["h"], R, a["b"], a["z"] - a["b"] / 2)
        add(
            f"Anello di irrigidimento {a['tag']}",
            "Anelli e spoiler",
            s,
            "ring",
            key="AR%.0f" % a["t"],
            tag=a["tag"],
            meta=dict(z=a["z"]),
        )
        items[-1]["shape"] = Pos(0, 0, -a["z"]) * s
        items[-1]["z"] = a["z"]
    R = p.D2 / 2 + 3 + p.T_BOT
    add(
        "Anello di rinforzo AR0 (cono)",
        "Anelli e spoiler",
        tube(R + p.AR0_H, R, p.RING_B, p.CONE_Z0 - 50 - p.RING_B),
        "ring",
        tag="AR0",
    )


def spoiler():
    """spoiler elicoidali a segmenti, 3 principi, interrotti in corrispondenza di piattaforme, bocchelli e linea vapori"""
    segs = []
    z = p.STRAKE_Z0
    nz = int((p.TTL - 200 - z) // p.STRAKE_L)
    for k in range(3):
        for i in range(nz):
            a, b = z + i * p.STRAKE_L + 40, z + (i + 1) * p.STRAKE_L - 40
            zc = (a + b) / 2
            A = (k * 120 + 40 + (zc - z) / p.STRAKE_P * 360) % 360
            clash = any(
                abs(zc - q["z"]) < p.STRAKE_L / 2 + 2300
                and (q["a0"] - 12) <= (A if A >= q["a0"] - 12 else A + 360) <= q["a1"] + 12
                for q in M["piattaforme"]
            )
            clash |= any(
                radial(n) and abs(zc - n["z"]) < p.STRAKE_L / 2 + 500 and abs((A - n["az"] + 180) % 360 - 180) < 12
                for n in p.NOZ
            )
            clash |= abs((A - LINEA_AZ + 180) % 360 - 180) < 13 or (
                zc > p.TTL - 2000 and min(abs((A - q + 180) % 360 - 180) for q in (0, 180)) < 12
            )
            if clash:
                continue
            R = p.D1 / 2 + 3 + p.T_TOP
            s = box(R + 0, R + p.STRAKE_H, -6, 6, a, b)
            for q in M["anelli"]:
                if a - 60 < q["z"] < b + 60:
                    s = s - box(R - 5, R + 262, -20, 20, q["z"] - 30, q["z"] + 30)
            segs.append(az(A) * s)
    add(
        f"Spoiler antivortice ({len(segs)} segmenti)",
        "Anelli e spoiler",
        comp(segs),
        "strake",
        mat="S275JR zincato",
        tag="SP",
        qty=len(segs),
    )


# ---------------------------------------------------------------- BOCCHELLI
def flangia(nps, cl, bolt=True):
    """flangia WN con foro, asse Z, faccia a z=0, corpo verso z<0"""
    od, bc, nb, dh, tf, H, rf, hub, _ = p.FLG[(nps, cl)]
    o = p.PIPE_OD[nps]
    b = o - 2 * p.NOZ_T[nps]
    s = cyl(od / 2, tf - 2, -tf) + cyl(rf / 2, 2, -2) + frustum(o / 2, hub / 2, H - tf, -H) - cyl(b / 2, H + 2, -H - 1)
    h = [
        Pos(bc / 2 * math.cos(math.pi * (2 * i + 1) / nb), bc / 2 * math.sin(math.pi * (2 * i + 1) / nb), -tf - 1)
        * Cylinder(dh / 2, tf + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for i in range(nb)
    ]
    return s - h, H


def cieca(nps, cl):
    od, bc, nb, dh, tf, H, rf, hub, bl = p.FLG[(nps, cl)]
    tb = tf
    s = cyl(od / 2, tb, 3)
    pos = [
        (bc / 2 * math.cos(math.pi * (2 * i + 1) / nb), bc / 2 * math.sin(math.pi * (2 * i + 1) / nb))
        for i in range(nb)
    ]
    d = dh - 3.2
    s = s - [Pos(x, y, 0) * cyl(dh / 2, tb + 5, 2) for x, y in pos]
    b = [Pos(x, y, 0) * cyl(d / 2, 2 * tb + 2.2 * d + 3, -tb - 1.1 * d) for x, y in pos]
    b += [Pos(x, y, zz) * extrude(RegularPolygon(d * 0.87, 6), d) for x, y in pos for zz in (-tb - d, tb + 3)]
    return s, comp(b)


def bocchelli():
    for n in p.NOZ:
        nps, cl, tag = n["nps"], n["cl"], n["tag"]
        od, tn = p.PIPE_OD[nps], p.NOZ_T[nps]
        ri = od / 2 - tn
        b = BOC[tag]
        meta = dict(serv=n["serv"], nps=nps, cl=cl, az=n["az"], z=n["z"])
        grp = {"manway": "Portelli", "instr": "Bocchelli strumenti"}.get(n["kind"], "Bocchelli di processo")
        mat = "SA-516 Gr.70N (calandrato)" if nps >= 24 else "SA-106 Gr.B"
        if radial(n):
            R = p.R_shell(n["z"])
            L = p.noz_proj(n)
            T = az(n["az"])
            ts = t_vir(n["z"])
            te = b["pad_t"]
            ro = R + 3 + ts
            if cl:
                f, H = flangia(nps, cl)
                f = Pos(L, 0, n["z"]) * Rot(0, 90, 0) * f
            else:
                f, H = None, 0
            pipe = xtube(od / 2, ri, R - 120, L - H, n["z"]) - cyl(R, od + 400, n["z"] - od / 2 - 200)
            pipe = Compound([max(pipe.solids(), key=lambda s: s.volume)])
            add(f"{tag} tronchetto", grp, T * pipe, "noz", mat=mat, tag=tag, meta=meta)
            if f:
                add(f'{tag} flangia WN {nps}" cl.{cl}', grp, T * f, "flg", mat="SA-105N", tag=tag, meta=meta)
            if b["pad_od"]:
                rp = b["pad_od"] / 2
                pad = (tube(ro + te, ro, 2 * rp + 40, n["z"] - rp - 20) & xcyl(rp, R * 0.5, ro + 400, n["z"])) - xcyl(
                    od / 2, R * 0.4, ro + 500, n["z"]
                )
                pad = pad - [Pos(0, s * (rp + od / 2) / 2, 0) * xcyl(4, R * 0.5, ro + 500, n["z"]) for s in (1, -1)]
                add(f"{tag} piastra di rinforzo", grp, T * pad, "pad", tag=tag, meta=meta)
            if n["kind"] == "manway":
                c, bl = cieca(nps, cl)
                Q = T * Pos(L, 0, n["z"]) * Rot(0, 90, 0)
                add(f"{tag} flangia cieca", grp, Q * c, "flg", mat="SA-105N", tag=tag, meta=meta)
                add(f"{tag} tiranteria", grp, Q * bl, "bolt", mat="SA-193 B7 / SA-194 2H", tag=tag)
                fo = p.FLG[(nps, cl)]
                ro_ = fo[0] / 2
                d = (
                    Pos(L - 60, ro_ + 70, n["z"] - 150) * cyl(30, ro_ + 450)
                    + Pos(L - 60, ro_ + 70, n["z"] + ro_ + 300) * Sphere(30)
                    + Pos(L - 60, ro_ + 70, n["z"] + ro_ + 300)
                    * Rot(0, 0, 0)
                    * Rot(90, 0, 0)
                    * Rot(0, 0, 0)
                    * cyl(30, ro_ + 70)
                )
                d += (
                    Pos(L + 3 + fo[4] / 2, 0, n["z"] + ro_) * cyl(12, 300)
                    + box(L - 90, L + 60, -30, 30, n["z"] + ro_ + 285, n["z"] + ro_ + 315)
                    + box(L - 95, L - 25, ro_ + 2, ro_ + 100, n["z"] - 60, n["z"] - 40)
                )
                add(f"{tag} gruetta", grp, T * d, "bolt", mat="SA-36 / SA-106 B", tag=tag)
        elif n["kind"] in ("top", "headtop"):
            r = n.get("r", 0)
            a = math.radians(n["az"])
            zi = p.TTL + p.D1 / 4 * math.sqrt(1 - (r / (p.D1 / 2)) ** 2)
            f, H = flangia(nps, cl)
            ze = p.H_TOT + (650 if nps == 36 else 350)
            P0 = Pos(r * math.sin(a), r * math.cos(a), 0)
            pipe = P0 * tube(od / 2, ri, ze - H - zi + 260, zi - 260) - (
                head(p.D1, 6000, True, 0, p.TTL) if False else ellipsoid_in()
            )
            pipe = Compound([max(pipe.solids(), key=lambda s: s.volume)])
            add(f"{tag} tronchetto", grp, pipe, "noz", mat=mat, tag=tag, meta=meta)
            add(
                f'{tag} flangia WN {nps}" cl.{cl}',
                grp,
                P0 * Pos(0, 0, ze) * f,
                "flg",
                mat="SA-105N",
                tag=tag,
                meta=meta,
            )
            if b["pad_od"]:
                pad = head(p.D1, p.T_HEAD_T, True, 3 + p.T_HEAD_T, p.TTL) & (
                    P0 * (cyl(b["pad_od"] / 2, 3000, p.TTL) - cyl(od / 2, 3010, p.TTL - 5))
                )
                add(f"{tag} piastra di rinforzo", grp, pad, "pad", tag=tag)
        else:  # fondo: scarico con curva 90 R=1.5D attraverso la gonna
            zi = p.BTL - p.HEAD_B_H
            Rc = 1.5 * nps * 25.4
            zc = zi - 330
            f, H = flangia(nps, cl)
            pr = Plane((0, 0, zc), x_dir=(1, 0, 0), z_dir=(0, 0, -1))
            path = CenterArc((0, 0, 0), Rc, 180, 90)
            ring = Rot(90, 0, 0) * (Torus(Rc, od / 2) - Torus(Rc, ri))
            el = Pos(Rc, 0, zc) * ring & box(-od, Rc, -od, od, zc - Rc - od, zc)
            zz = zc - Rc
            Xf = skirt_R(zz) + 650
            s = tube(od / 2, ri, zi - zc + 30, zc) - ell_bot()
            s = Compound([min(s.solids(), key=lambda q: q.center().Z)])
            T = az(n["az"])
            add(
                f"{tag} tronchetto, curva e tubo",
                grp,
                T * comp([s, el, xtube(od / 2, ri, Rc, Xf - H, zz)]),
                "noz",
                mat="SA-106 Gr.B / SA-234 WPB",
                tag=tag,
                meta=dict(meta, zflg=zz),
            )
            add(
                f'{tag} flangia WN {nps}" cl.{cl}',
                grp,
                T * Pos(Xf, 0, zz) * Rot(0, 90, 0) * f,
                "flg",
                mat="SA-105N",
                tag=tag,
                meta=meta,
            )
            pad = head(p.D2, p.T_HEAD_B, False, 3 + p.T_HEAD_B, p.BTL) & (
                cyl(b["pad_od"] / 2, 2000, p.BTL - 2500) - cyl(od / 2, 2010, p.BTL - 2505)
            )
            add(f"{tag} piastra di rinforzo", grp, pad, "pad", tag=tag)


_e = {}


def ellipsoid_in():
    if "t" not in _e:
        _e["t"] = head(p.D1, 1, True, 0, p.TTL)
        _e["t"] = _solid_head(p.D1, True, p.TTL)
    return _e["t"]


def ell_bot():
    if "b" not in _e:
        _e["b"] = _solid_head(p.D2, False, p.BTL)
    return _e["b"]


def full_head(D, off):
    """semiellissoide pieno, superficie a distanza off (calotta superiore, z=0 alla TL)"""
    k = f"f{D}{off}"
    if k not in _e:
        with BuildPart() as q:
            with BuildSketch(Plane.XZ):
                with BuildLine():
                    EllipticalCenterArc((0, 0), D / 2 + off, D / 4 + off, start_angle=0, arc_size=90)
                    Line((0, D / 4 + off), (0, 0))
                    Line((0, 0), (D / 2 + off, 0))
                make_face()
            revolve(axis=Axis.Z)
        _e[k] = q.part
    return _e[k]


def _solid_head(D, top, z):
    with BuildPart() as q:
        with BuildSketch(Plane.XZ):
            with BuildLine():
                EllipticalCenterArc((0, 0), D / 2, D / 4, start_angle=0, arc_size=90)
                Line((0, D / 4), (0, 0))
                Line((0, 0), (D / 2, 0))
            make_face()
        revolve(axis=Axis.Z)
    s = q.part
    return Pos(0, 0, z) * (s if top else Rot(180, 0, 0) * s)


def skirt_R(z):
    return (p.SKIRT_D_BASE + (p.D2 + 6 - p.SKIRT_D_BASE) * z / (p.BTL - 60)) / 2


# ---------------------------------------------------------------- GONNA E FONDAZIONE
def gonna():
    B = p.BASE
    t = p.T_SKIRT
    zt = p.BTL - 60
    r0, r1 = p.SKIRT_D_BASE / 2, p.D2 / 2 + 3
    s = frustum(r0 + t, r1 + t, zt - B["t"], B["t"]) - frustum(r0, r1, zt - B["t"], B["t"])
    acc = []
    zz = p.BTL - p.HEAD_B_H - 330 - 1.5 * 406.4
    for a, z, r, rr in ((270, 1150, 305, 12), (90, 1150, 305, 12), (0, zz, 330, 12)):
        R = skirt_R(z)
        s = s - az(a) * xcyl(r, R - 400, R + 400, z)
        acc.append(az(a) * (xtube(r, r - rr, R - 110, R + 190, z)))
    s = s - Pos(0, 0, p.BTL) * Rot(180, 0, 0) * full_head(p.D2, 3 + p.T_HEAD_B)
    for i in range(8):
        s = s - az(22.5 + 45 * i) * xcyl(51, 1500, 2300, zt - 380)
    add("Mantello gonna (tronco-conico)", "Gonna e ancoraggi", s, "skirt", tag="S1", meta=dict(t=t))
    add("Boccaporti gonna e passaggio tubo N14", "Gonna e ancoraggi", comp(acc), "skirt", tag="S2")
    nb, bc = B["n"], B["bc"]
    dh = 64 + 8
    pos = [(i + 0.5) * 360 / nb for i in range(nb)]
    base = tube(B["od"] / 2, B["id"] / 2, B["t"]) - [az(a) * Pos(bc / 2, 0, -1) * cyl(dh / 2, B["t"] + 2) for a in pos]
    add("Piastra di base", "Gonna e ancoraggi", base, "skirt", tag="S3")
    H = B["chair_h"]
    ro = lambda z: skirt_R(z) + t
    fr = frustum(r0 + t, r1 + t, zt - B["t"], B["t"])
    tp = (
        cyl(B["od"] / 2 - 15, B["top_t"], H)
        - fr
        - [az(a) * Pos(bc / 2, 0, H - 1) * cyl(dh / 2, B["top_t"] + 2) for a in pos]
    )
    add("Anello superiore sedie tirafondi", "Gonna e ancoraggi", tp, "skirt", tag="S4")
    g = B["gus"]
    fr = frustum(r0 + t, r1 + t, zt - B["t"], B["t"])
    gus = []
    one = box(ro(H) - 60, B["od"] / 2 - 25, 85, 85 + g, B["t"], H) + box(
        ro(H) - 60, B["od"] / 2 - 25, -85 - g, -85, B["t"], H
    )
    one = one - fr
    for a in pos:
        gus.append(az(a) * one)
    add("Nervature sedie tirafondi", "Gonna e ancoraggi", comp(gus), "skirt", tag="S5", qty=2 * nb)
    tz = B["t"] + 0
    bolt = (
        cyl(32, 1500 + H + B["top_t"] + 190, -1500)
        + Pos(0, 0, H + B["top_t"]) * extrude(RegularPolygon(55, 6), 51)
        + Pos(0, 0, H + B["top_t"] + 51) * extrude(RegularPolygon(55, 6), 51)
        + Pos(-75, -75, -1500) * Box(150, 150, 30, align=(Align.MIN,) * 3)
    )
    add(
        f"Tirafondi {nb} x M64",
        "Gonna e ancoraggi",
        comp([az(a) * Pos(bc / 2, 0, 0) * bolt for a in pos]),
        "bolt",
        mat="SA-193 B7",
        tag="S6",
        qty=nb,
    )
    add(
        "Malta di livellamento",
        "Fondazione (esclusa)",
        tube(B["od"] / 2 + 40, B["id"] / 2 - 40, 50, -50),
        "conc",
        mat="grout",
        rho=2.2e-6,
    )
    with BuildPart() as f:
        with BuildSketch(Plane.XY.offset(-1900)):
            RegularPolygon(4300, 8)
        extrude(amount=1850)
    add(
        "Plinto (indicativo)",
        "Fondazione (esclusa)",
        f.part - comp([az(a) * Pos(bc / 2, 0, -1501) * cyl(33, 1500) for a in pos]) - comp([]) if False else f.part,
        "conc",
        mat="C30/37",
        rho=2.5e-6,
    )
    ig = frustum(r0 + t + 50, r1 + t + 50, zt - 700, 500 + 40) - frustum(r0 + t, r1 + t, zt - 700, 500 + 40)
    for a, z, r in ((270, 1150, 320), (90, 1150, 320), (0, zz, 345)):
        ig = ig - az(a) * xcyl(r, 1000, 4500, z)
    add("Protezione al fuoco gonna 50 mm", "Coibente e ignifugo", ig, "conc", mat="calcestruzzo ignifugo", rho=2.3e-6)


# ---------------------------------------------------------------- PIATTI
def seg_h(R, y):
    return math.sqrt(max(R * R - y * y, 0))


def piatto_deck(D, s, kind):
    """pannelli piatto (z=0 faccia superiore), larghezza passante da portello 24in"""
    R = D / 2 - 12
    ws, wc = s["ws"], s["wc"]
    ys = D / 2 - ws
    g = 2.0
    yc = wc / 2
    t = p.T_DECK
    pan = []
    disk = cyl(R, t, -t)
    rows = []
    ym = (ys + yc) / 2
    for sg in (1, -1):
        rows += [(sg, yc, ym), (sg, ym, ys)]
        if kind == "C":
            rows.append((sg, ys, D / 2))
    if kind == "S":
        rows.append((0, -yc, yc))
    W = 420.0
    for sg, a, b in rows:
        y0, y1 = (a, b) if sg >= 0 else (-b, -a)
        nx = int(math.ceil(D / 2 / W - 0.5))
        xs = [-W / 2 + i * W for i in range(-nx, nx + 2)]
        for x0, x1 in zip(xs[:-1], xs[1:]):
            if min(abs(x0), abs(x1)) >= seg_h(R, min(abs(y0), abs(y1)) if y0 * y1 > 0 else 0) - 5:
                continue
            q = box(x0 + g, x1 - g, y0 + g, y1 - g, -t, 0)
            if math.hypot(max(abs(x0), abs(x1)), max(abs(y0), abs(y1))) > R:
                q = q & disk
            pan += [k for k in q.solids() if k.volume > 3e4]
    return comp(pan)


def piatto_struttura(D, s, kind):
    R = D / 2
    ys = R - s["ws"]
    yc = s["wc"] / 2
    ym = (ys + yc) / 2
    w = p.WEIR
    t = p.T_DECK
    sr = tube(R - 1, R - p.SR_W, p.SR_T, -t - p.SR_T)
    if kind == "S":
        sr = sr - box(-R, R, ys - 1, R, -30, 0) - box(-R, R, -R, -ys + 1, -30, 0)
    weir = []
    for y in (ys, -ys) if kind == "S" else (yc, -yc):
        L = seg_h(R - 2, abs(y) + 6)
        o = 3 if (kind == "S") == (y > 0) else -3
        l = seg_h(R - 78, abs(y) + 6)
        weir.append(box(-L, L, y + o - 3, y + o + 3, -t, w) + box(-l, l, y + o - 3, y + o + 3, -90, -t))
    big = D > 5000
    h, tw, bf, tf = (250.0, 8.0, 120.0, 10.0) if big else (180.0, 8.0, 100.0, 10.0)
    beams = []
    for y in (ym, -ym):
        L = seg_h(R - 80, abs(y) + bf / 2)
        z0 = -t - 1
        beams += [
            box(-L, L, y - bf / 2, y + bf / 2, z0 - tf, z0)
            + box(-L, L, y - tw / 2, y + tw / 2, z0 - h - tf, z0 - tf)
            + box(-L, L, y - bf / 2, y + bf / 2, z0 - h - 2 * tf, z0 - h - tf)
        ]
        for sg in (1, -1):
            beams.append(
                box(
                    sg * L - 90 if sg > 0 else -L - 130,
                    sg * L + 130 if sg > 0 else -L + 90,
                    y - 80,
                    y + 80,
                    z0 - h - 2 * tf - 16,
                    z0 - h - 2 * tf,
                )
                & cyl(R - 1, 900, -900)
            )
    if kind == "C":
        pass
    return sr, comp(weir), comp(beams)


def downcomer(D, s, kind, L):
    R = D / 2
    ys = R - s["ws"]
    yc = s["wc"] / 2
    r = []
    for y in (ys, -ys) if kind == "S" else (yc, -yc):
        X = seg_h(R - 2, abs(y) + 4)
        r.append(box(-X, X, y - 2.5, y + 2.5, -L, -92))
    return comp(r)


def tacche_seal(D, s, kind):  # vaschetta di guardia sotto ultimo piatto di zona
    R = D / 2
    ys = R - s["ws"]
    r = []
    for sg in (1, -1):
        a, b = (ys - 90, R)
        X = seg_h(R - 2, a)
        q = (box(-X, X, a, b, 0, 6) + box(-X, X, a, a + 6, 0, 170)) & cyl(R - 1, 200)
        r.append(Rot(0, 0, 0 if sg > 0 else 180) * q)
    return comp(r)


def piatti():
    zall = sorted(list(p.TRAY.values()) + list(p.CT.values()))
    idr = {x["piatto"]: x for x in json.load(open(OUT / "idraulica.json"))["piatti"]}
    for n, z in sorted(p.TRAY.items()):
        D, s, k = p.tray_D(n), p.tray_set(n), p.tray_kind(n)
        kk = f"{D:.0f}{k}"
        if kk not in _cache:
            _cache[kk] = (piatto_deck(D, s, k),) + piatto_struttura(D, s, k)
        d, sr, w, b = _cache[kk]
        mat = "Monel 400" if n <= 5 else "SA-240 410S"
        i = idr[n]
        meta = dict(
            piatto=n,
            tipo="scarico laterale" if k == "S" else "scarico centrale",
            sezione=i["sezione"],
            T=round(i["T"]),
            P=round(i["P"], 2),
            flood=round(max(i["flood_fair"], i["flood_glitsch"])),
            valvole=i["valvole"],
            dp=round(i["dp_mbar"], 1),
        )
        add(f"Piatto {n} - pannelli", "Piatti", d, "tray", mat=mat, key="deck" + kk, z=z, tag=f"T{n}", meta=meta)
        add(f"Piatto {n} - anello supporto", "Supporti piatti", sr, "beam", mat=mat, key="sr" + kk, z=z, tag=f"T{n}")
        add(f"Piatto {n} - stramazzi", "Piatti", w, "dc", mat=mat, key="weir" + kk, z=z, tag=f"T{n}")
        add(f"Piatto {n} - travi", "Supporti piatti", b, "beam", mat=mat, key="beam" + kk, z=z, tag=f"T{n}")
        below = [q for q in zall if q < z - 1]
        sp = z - below[-1] if below else 700
        last = n in (43, 49)
        L = 700.0 if last else sp - s["gap"]
        kd = f"dc{kk}{L:.0f}"
        if kd not in _cache:
            _cache[kd] = downcomer(D, s, k, L)
        if n == 25:  # asola per il collettore del distributore N5
            q = next(q for q in p.NOZ if q["tag"] == "N5")
            kd += "N5"
            _cache[kd] = _cache[kd[:-2]] - Pos(0, 0, q["z"] - z) * Rot(90, 0, 0) * Cylinder(
                p.PIPE_OD[12] / 2 + 15, 7000
            )
        add(f"Piatto {n} - downcomer", "Downcomer", _cache[kd], "dc", mat=mat, key=kd, z=z, tag=f"T{n}")
        if last:
            if "seal" + kk not in _cache:
                _cache["seal" + kk] = tacche_seal(D, s, k)
            add(
                f"Piatto {n} - vaschette di guardia",
                "Downcomer",
                _cache["seal" + kk],
                "dc",
                mat=mat,
                key="seal" + kk,
                z=z - 760,
                tag=f"T{n}",
            )


def riser_pos():
    r = []
    for sg in (1, -1):
        r += (
            [(x, sg * 800.0) for x in (-2250, -1350, -450, 450, 1350, 2250)]
            + [(x, sg * 1475.0) for x in (-1800, -900, 0, 900, 1800)]
            + [(x, sg * 2150.0) for x in (-1350, -450, 450, 1350)]
        )
    return r


def camini():
    R = p.D1 / 2
    rp = riser_pos()
    d, h = CAM["d"], CAM["h"]
    Ws, Hs = 800.0, 600.0
    for tag, z in p.CT.items():
        low = {"CT1": 16, "CT2": 29, "CT3": 40}[tag]
        side = p.tray_kind(low) == "C"
        of = (
            [(sx * 700.0, sy * (R - 330)) for sx in (1, -1) for sy in (1, -1)]
            if side
            else [(x, 0.0) for x in (-1500, -600, 300, 1200)]
        )
        zl = p.TRAY[low]
        ro = 136.5
        # canale di raccolta: vasca E-O, livello di sfioro +450
        deck = (
            cyl(R - 12, 10, -10)
            - box(-R + 260, R - 260, -Ws / 2, Ws / 2, -20, 10)
            - [Pos(x, y, -20) * cyl(d / 2 + 4, 40) for x, y in rp]
        )
        if side:
            deck = deck - [Pos(x, y, -20) * cyl(ro, 40) for x, y in of]
        xs = R - 250
        sump = box(-xs, xs, -Ws / 2 - 8, Ws / 2 + 8, -Hs - 10, -10) - box(-xs + 8, xs - 8, -Ws / 2, Ws / 2, -Hs, 0)
        if not side:
            sump = sump - [Pos(x, y, -Hs - 30) * cyl(ro, 60) for x, y in of]
        n = next(q for q in p.NOZ if q["tag"] == {"CT1": "N4", "CT2": "N6", "CT3": "N8"}[tag])
        od = p.PIPE_OD[n["nps"]] / 2
        zn = n["z"] - z
        sump = sump - xcyl(od + 2, xs - 60, xs + 60, zn)
        col = xtube(od + 12, od + 2, xs - 8, R - 2, zn) & cyl(R - 1.5, 2000, zn - 1000)
        ri = [Pos(x, y, 0) * tube(d / 2 + 4, d / 2, h) for x, y in rp]
        hat = [
            Pos(x, y, h + 180) * (frustum(CAM["hat"] / 2, 20, 110, 0) - frustum(CAM["hat"] / 2 - 4, 16, 110, -4))
            for x, y in rp
        ]
        leg = [
            Pos(x, y, 0) * Rot(0, 0, 120 * i) * box(d / 2 + 4, d / 2 + 10, -20, 20, h - 120, h + 215)
            for x, y in rp
            for i in range(3)
        ]
        op = [Pos(x, y, 0) * tube(ro, ro - 8, 450 + (z - zl) - 75, -(z - zl) + 75) for x, y in of]
        sr = tube(R - 1, R - 90, 16, -26)
        b = []
        for y in (1137, -1137):
            X = seg_h(R - 95, abs(y) + 75)
            b.append(
                box(-X, X, y - 75, y + 75, -26, -12)
                + box(-X, X, y - 5, y + 5, -326, -26)
                + box(-X, X, y - 75, y + 75, -340, -326)
            )
        meta = dict(z=z, camini=CAM["n"], area_pct=14.8)
        k = "side" if side else "cen"
        mat = "SA-240 410S"
        add(
            f"{tag} piatto a camini",
            "Piatti a camini",
            Pos(0, 0, z) * comp([deck, sump, col]),
            "ct",
            mat=mat,
            tag=tag,
            meta=meta,
        )
        add(
            f"{tag} camini e cappelli",
            "Piatti a camini",
            comp(ri + hat + leg),
            "ct",
            mat=mat,
            key="risers",
            z=z,
            tag=tag,
            meta=meta,
        )
        add(f"{tag} tubi di troppo pieno", "Piatti a camini", Pos(0, 0, z) * comp(op), "dc", mat=mat, tag=tag)
        add(f"{tag} travi e anello", "Supporti piatti", comp([sr] + b), "beam", mat=mat, key="ctbeam", z=z, tag=tag)


# ---------------------------------------------------------------- INTERNI DI INGRESSO
def interni():
    for n in p.NOZ:
        k = n.get("internal")
        od = p.PIPE_OD[n["nps"]] / 2
        T = az(n["az"])
        z = n["z"]
        R = p.R_shell(z)
        if k in ("reflux", "pa"):
            t = {"N2": 1, "N3": 13, "N5": 26, "N7": 37}[n["tag"]]
            tn = 8.0
            z_ = z
            if p.tray_kind(t) == "S":  # ricezione centrale: tubo forato diametrale
                s = xtube(od, od - tn, -R + 160, R - 8, z_) - [
                    Pos(x, y, z_ - od - 5) * cyl(11, 60)
                    for x in range(int(-R + 260), int(R - 200), 100)
                    for y in (-od * 0.45, od * 0.45)
                ]
                s = [s, xcyl(od, -R + 152, -R + 160, z_)] + [
                    box(x - 5, x + 5, -od - 20, od + 20, z_ - od - 30, z_ - od + 25) - xcyl(od, x - 9, x + 9, z_)
                    for x in (-2200, 0, 2200)
                ]
            else:  # ricezione laterale: collettore ad H
                ya = p.D1 / 2 - 480
                X = 1350
                r2 = 109.5
                s = [
                    xtube(od, od - tn, 0, R - 8, z_),
                    Rot(0, 0, 90) * xtube(od, od - tn, -ya, ya, z_) - xcyl(od - tn, -10, od + 10, z_),
                ]
                for y in (ya, -ya):
                    s.append(
                        Pos(0, y, 0)
                        * (
                            xtube(r2, r2 - 6, -X, X, z_)
                            - [Pos(x, 0, z_ - r2 - 5) * cyl(9, 60) for x in range(-X + 100, X - 60, 110)]
                        )
                        + Pos(0, y, 0) * xcyl(r2, -X - 6, -X, z_)
                        + Pos(0, y, 0) * xcyl(r2, X, X + 6, z_)
                    )
            add(
                f"Distributore liquido {n['tag']}",
                "Distributori",
                T * comp(s),
                "dist",
                mat="Monel 400" if t == 1 else "SA-240 410S / A-268 TP410",
                tag=n["tag"],
                meta=dict(piatto=t),
            )
        elif k == "steam":
            y0 = 1300
            s = [xtube(od, od - 9, -1500, R - 8, z), xcyl(od, -1508, -1500, z)]
            for x in (-1150, -400, 350, 1100):
                L = seg_h(R - 150, abs(x) + 60)
                for sg in (1, -1):
                    s.append(
                        Pos(x, 0, 0)
                        * Rot(0, 0, 90 * sg)
                        * (
                            xtube(57, 51, od - 6, L, z)
                            + xcyl(57, L, L + 6, z)
                            - [Pos(q, w, z - 70) * cyl(6, 60) for q in range(220, int(L) - 40, 90) for w in (-28, 28)]
                        )
                    )
            add(
                "Distributore vapore di stripping N13",
                "Distributori",
                T * comp(s),
                "dist",
                mat="A-268 TP410",
                tag="N13",
            )
        elif k == "feed":
            L = 4700.0
            H = 2 * od + 160
            w0, w1 = 620.0, 210.0
            t = 10.0
            xi = R - 40
            nv = 11
            s = []
            for zz in (-H / 2 - t, H / 2):
                with BuildPart() as q:
                    with BuildSketch(Plane.XY.offset(z + zz)):
                        with BuildLine():
                            Polyline(
                                (xi, w0 + 260), (xi - L, w1 + 160), (xi - L, -w1 - 160), (xi, -w0 - 260), close=True
                            )
                        make_face()
                    extrude(amount=t)
                s.append(q.part & cyl(R - 5, 4000, z - 2000))
            for i in range(nv):  # alette curve (arco 80 gradi, bordo d'attacco parallelo al flusso)
                x = xi - 420 - (L - 520) * i / (nv - 1)
                y = w0 - (w0 - w1) * i / (nv - 1)
                r = 230.0
                arc = (Pos(x, y + r, z - H / 2) * tube(r + 3, r - 3, H)) & box(
                    x - r - 5, x, y - 5, y + r * 0.95, z - H, z + H
                )
                ext = box(x, x + 130, y - 3, y + 3, z - H / 2, z + H / 2)
                for q in (arc, ext):
                    s += [q, mirror(q, Plane.XZ)]
            s.append(box(xi - L, xi - L + t, -w1 - 160, w1 + 160, z - H / 2, z + H / 2))
            s += [xtube(od - 28, od - 40, R - 250, R + 150, z)]
            add(
                "Dispositivo di ingresso a palette N12",
                "Dispositivo d'ingresso carica",
                T * comp(s),
                "inlet",
                mat="SA-240 410S / 317L",
                tag="N12",
                meta=dict(alette=2 * nv),
            )
            b = [
                T
                * box(
                    xi - x_ - 60,
                    xi - x_ + 60,
                    -seg_h(R - 30, xi - x_ + 60),
                    seg_h(R - 30, xi - x_ + 60),
                    z - H / 2 - t - 260,
                    z - H / 2 - t,
                )
                for x_ in (1500, 3900)
            ]
            b = [q - T * box(-R, R, -2800, -65 + 0, z - H / 2 - t - 245, z - H / 2 - t - 15) if False else q for q in b]
            tr = []
            for x_ in (1500, 3900):
                xx = xi - x_
                Y = seg_h(R - 45, abs(xx) + 70)
                zt = z - H / 2 - t
                tr += [
                    T * box(xx - 70, xx + 70, -Y, Y, zt - 14, zt),
                    T * box(xx - 5, xx + 5, -Y, Y, zt - 286, zt - 14),
                    T * box(xx - 70, xx + 70, -Y, Y, zt - 300, zt - 286),
                ]
            add(
                "Travi dispositivo d'ingresso",
                "Dispositivo d'ingresso carica",
                comp(tr),
                "beam",
                mat="SA-240 410S",
                tag="N12",
            )
    zb = p.BTL - p.HEAD_B_H
    r = 406.0
    s = []
    for a in (0, 90):
        s.append(Rot(0, 0, a) * box(-r, r, -8, 8, zb + 40, zb + 560))
    s = s[0] + s[1]
    s = [s, tube(r, r - 12, 60, zb + 480), cyl(r, 12, zb + 560)]
    add("Rompivortice N14", "Distributori", comp([q - ell_out() for q in s]), "dist", mat="SA-240 410S", tag="N14")


def ell_out():
    if "o" not in _e:
        _e["o"] = cyl(3000, 2000, p.BTL - 2900) - _solid_head(p.D2, False, p.BTL)
    return _e["o"]


# ---------------------------------------------------------------- PIATTAFORME, SCALE, SOLLEVAMENTO
LINEA_AZ = 20.0
LINEA_R = 4350.0


def settore(Ri, Ro, a0, a1, h, z):
    with BuildPart() as q:
        with BuildSketch(Plane.XY.offset(z)):
            with BuildLine():
                A0, A1 = 90 - a1, 90 - a0
                CenterArc((0, 0), Ro, A0, A1 - A0)
                CenterArc((0, 0), Ri, A0, A1 - A0)
                for a in (A0, A1):
                    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                    Line((Ri * c, Ri * s), (Ro * c, Ro * s))
            make_face()
        extrude(amount=h)
    return q.part


def scala_az(i):
    return 215.0 if i % 2 else 330.0


def accessi():
    P = M["piattaforme"]
    nt = len(P)
    side = P[:-1]
    for i, q in enumerate(side):
        Ri, Ro, a0, a1, z = q["Ri"], q["Ro"], q["a0"], q["a1"], q["z"]
        av = scala_az(i)  # scala in arrivo dal basso
        T = az(av)
        f = settore(Ri, Ro - 8, a0, a1, 32, z - 32) - T * box(Ri + 130, Ro + 5, -390, 390, z - 40, z + 5)
        if i + 1 < len(side) and side[i + 1]["Ri"] < Ri - 10:
            pass
        add(
            f"Piattaforma {q['tag']} - grigliato",
            "Piattaforme",
            f,
            "plat",
            mat="S275JR grigliato 30x3",
            tag=q["tag"],
            rho=1.6e-6,
            meta=dict(z=z, portello=q["portello"]),
        )
        ring = [
            settore(Ro - 8, Ro, a0, a1, 150, z - 32),
            settore(Ro - 45, Ro - 5, a0, a1, 40, z + 1060),
            settore(Ro - 40, Ro - 10, a0, a1, 30, z + 530),
        ]
        ring = [r - T * box(Ro - 100, Ro + 50, -390, 390, z - 40, z + 1200) for r in ring]
        n = max(2, int((a1 - a0) / 360 * 2 * math.pi * Ro / 1250))
        for j in range(n + 1):
            a = a0 + (a1 - a0) * j / n
            if abs(a - av) * math.pi / 180 * Ro < 430:
                continue
            ring.append(az(a) * Pos(Ro - 25, 0, z) * cyl(21, 1070))
        for a in (a0 + 0.3, a1 - 0.3):
            ring += [az(a) * box(Ri + 60, Ro - 20, -15, 15, z + h, z + h + 30) for h in (530, 1060)] + [
                az(a) * Pos(Ri + 60, 0, z) * cyl(21, 1070)
            ]
        add(
            f"Piattaforma {q['tag']} - parapetto", "Piattaforme", comp(ring), "rail", mat="S275JR zincato", tag=q["tag"]
        )
        nb = max(3, int(math.ceil((a1 - a0) / 24)))
        br = []
        Rs = p.R_shell(z) + 3 + 38
        if p.CONE_Z0 - 900 < z - 900 < p.CONE_Z1:
            pass
        for j in range(nb):
            a = a0 + 4 + (a1 - a0 - 8) * j / (nb - 1)
            hs = 600 if any(z - 960 < q_["z"] < z - 640 for q_ in M["anelli"]) else 900
            rw = max(R_out(z), R_out(z - 200)) + 1
            rl = R_out(z - hs + 100) + 1
            b = (
                box(rw, Ro - 10, -50, 50, z - 132, z - 32)
                - box(rw - 5, Ro, 8, 60, z - 122, z - 42)
                - box(rw - 5, Ro, -60, -8, z - 122, z - 42)
            )
            with BuildPart() as st:
                with BuildSketch(Plane.XZ):
                    with BuildLine():
                        Polyline((rl, z - hs), (rl, z - hs + 100), (Ro - 330, z - 132), (Ro - 230, z - 132), close=True)
                    make_face()
                extrude(amount=6, both=True)
            br.append(az(a) * comp([b, st.part, box(rw, rw + 14, -90, 90, z - 200, z - 33)]))
        add(f"Piattaforma {q['tag']} - mensole", "Piattaforme", comp(br), "ring", mat="S275JR zincato", tag=q["tag"])
    t = P[-1]
    z = t["z"]
    g = (
        tube(t["Ro"] - 8, t["Ri"], 32, z - 32)
        - az(135) * Pos(1500, 0, z - 50) * cyl(130, 80)
        - az(135) * Pos(2350, 0, z - 50) * cyl(100, 80)
        - az(scala_az(nt - 1)) * box(t["Ro"] - 860, t["Ro"] + 5, -390, 390, z - 40, z + 5)
    )
    add(
        "Piattaforma di testa - grigliato",
        "Piattaforme",
        g,
        "plat",
        mat="S275JR grigliato 30x3",
        tag=t["tag"],
        rho=1.6e-6,
    )
    Ro = t["Ro"]
    T = az(scala_az(nt - 1))
    lx = az(LINEA_AZ) * box(0, 4000, -560, 560, z + 100, z + 1500)
    r = [tube(Ro, Ro - 8, 150, z - 32), tube(Ro - 5, Ro - 45, 40, z + 1060), tube(Ro - 10, Ro - 40, 30, z + 530)]
    r = [q - T * box(Ro - 100, Ro + 50, -390, 390, z - 40, z + 1200) for q in r]
    r += [az(a) * Pos(Ro - 25, 0, z) * cyl(21, 1070) for a in range(0, 360, 24) if abs(a - scala_az(nt - 1)) > 10]
    r += [
        az(a)
        * Pos(x, 0, p.TTL + p.D1 / 4 * math.sqrt(1 - (x / 3200) ** 2) + 15)
        * cyl(38, z - 32 - (p.TTL + p.D1 / 4 * math.sqrt(1 - (x / 3200) ** 2) + 15))
        for a in range(15, 360, 45)
        for x in (1150, 2450)
    ]
    hf = Pos(0, 0, p.TTL) * full_head(p.D1, 3 + p.T_HEAD_T + 1)
    r = r[:-16] + [q - hf for q in r[-16:]]
    add(
        "Piattaforma di testa - parapetto e colonnette",
        "Piattaforme",
        comp(r),
        "rail",
        mat="S275JR zincato",
        tag=t["tag"],
    )
    # scale alla marinara con gabbia
    prev = None
    for i, q in enumerate(P):
        z1 = q["z"]
        z0 = 0.0 if i == 0 else P[i - 1]["z"]
        a = scala_az(i)
        T = az(a)
        Rl = (q["Ri"] + 160) if i < nt - 1 else q["Ro"] - 830 + 20
        if i == 0:
            Rl = max(Rl, skirt_R(0) + 36 + 330 + 200)
        if i < nt - 1 and i > 0:
            Rl = max(Rl, P[i - 1]["Ri"] + 160)
        if i == nt - 1:
            Rl = p.D1 / 2 + 500
        Rl0 = Rl
        top = z1 + 1070
        s = [box(Rl - 32, Rl + 32, y - 5, y + 5, z0, top) for y in (-225, 225)]
        s += [
            Pos(Rl, 0, zz) * Rot(90, 0, 0) * Cylinder(10, 450)
            for zz in [z0 + 300 * k for k in range(1, int((z1 - z0) / 300) + 1)]
        ]
        g = []
        hz = [zz for zz in [z0 + 2300 + 900 * k for k in range(40)] if zz < top]
        hoop = tube(375, 369, 50) & box(-80, 400, -400, 400, 0, 50)
        for zz in hz:
            g.append(Pos(Rl + 375 - 60, 0, zz) * hoop)
        if len(hz) > 1:
            for b in (-65, -32, 0, 32, 65):
                c, sn = math.cos(math.radians(b)), math.sin(math.radians(b))
                g.append(Pos(Rl + 315 + 366 * c, 366 * sn, 0) * Rot(0, 0, b) * box(-6, 0, -20, 20, hz[0], hz[-1] + 50))
        for zz in range(int(z0 + 800), int(z1) - 150, 2500):
            g += [box(max(R_out(zz), R_out(zz + 65)) + 1, Rl - 30, y - 5, y + 5, zz, zz + 65) for y in (-235, 235)]
        if i == nt - 1:  # passerella di sbarco verso la piattaforma di testa
            g += [box(q["Ro"] - 20, Rl - 40, -390, 390, z1 - 32, z1)] + [
                box(q["Ro"] - 40, Rl + 30, y - 15, y + 15, z1 + h, z1 + h + 30)
                for y in (-390, 390)
                for h in (530, 1060)
            ]
        add(
            f"Scala {i + 1} (EL {z0:.0f} - {z1:.0f})",
            "Scale",
            T * comp(s + g),
            "ladder",
            mat="S275JR zincato",
            tag=f"SC{i + 1}",
            meta=dict(alzata=z1 - z0),
        )
    # perni di sollevamento, gruetta di testa, targa, messa a terra
    tr = []
    for a in (0, 180):
        R = p.D1 / 2 + 3 + p.T_TOP
        tr.append(
            az(a)
            * (
                xtube(255, 215, R + 5, R + 420, p.TTL - 900)
                + xtube(330, 214, R + 420, R + 450, p.TTL - 900)
                + (
                    (tube(R + 22, R, 1400, p.TTL - 1600) & xcyl(600, 1000, R + 400, p.TTL - 900))
                    - xcyl(255, 1000, R + 420, p.TTL - 900)
                )
            )
        )
    add("Perni di sollevamento (2)", "Sollevamento e accessori", comp(tr), "ring", tag="LT", qty=2)
    zr = p.H_TOT + 250
    d = (
        az(135)
        * Pos(2350, 0, 0)
        * (
            tube(84, 73, 3600, zr - 900)
            + Pos(0, 0, zr + 2700) * Rot(0, 0, 0) * xtube(84, 73, -84, 1900)
            + box(1700, 1760, -60, 60, zr + 2480, zr + 2620)
        )
    )
    d = d - hf
    add("Gruetta di testa 1.5 t", "Sollevamento e accessori", d, "ring", mat="SA-106 Gr.B", tag="DV")
    R = skirt_R(1700) + p.T_SKIRT
    add(
        "Orecchie di messa a terra (2)",
        "Sollevamento e accessori",
        comp(
            [
                az(a) * box(skirt_R(700) + 56, skirt_R(700) + 130, -40, 40, 660, 740)
                - az(a) * Pos(skirt_R(700) + 100, 0, 640) * cyl(7, 200)
                for a in (45, 225)
            ]
        ),
        "bolt",
        mat="AISI 304",
        tag="GR",
        qty=2,
    )
    add(
        "Targa dati",
        "Sollevamento e accessori",
        az(240) * box(R + 90, R + 96, -150, 150, 1600, 1810) + az(240) * box(R + 14, R + 90, -100, 100, 1650, 1660),
        "tray",
        mat="AISI 304",
        tag="TG",
    )
    # linea vapori di testa (limite di fornitura: flangia N1)
    od, ri = 457.0, 444.0
    ze = p.H_TOT + 650
    Rc = 1371.0
    T = az(LINEA_AZ)
    f, H = flangia(36, 150)
    el = lambda cx, cz, s: (
        Pos(cx, 0, cz) * (Rot(90, 0, 0) * (Torus(Rc, od) - Torus(Rc, ri)))
        & (box(cx - Rc - od, cx, -od, od, cz, cz + Rc + od) if s else box(cx, cx + Rc + od, -od, od, cz, cz + Rc + od))
    )
    zc = ze + H + 3
    L = LINEA_R
    ln = [
        Pos(0, 0, ze + 3) * Rot(180, 0, 0) * f,
        el(Rc, zc, True),
        xtube(od, ri, Rc, L - Rc, zc + Rc),
        el(L - Rc, zc, False),
        Pos(L, 0, 0) * tube(od, ri, zc - 6200, 6200),
    ]
    add(
        'Linea vapori di testa 36" (indicativa)',
        "Tubazioni esterne (escluse)",
        T * comp(ln),
        "pipe",
        mat="SA-672",
        tag="N1",
    )


def coibente():
    g = []

    def ins(z0, z1, R, s):
        q = tube(R + s, R, z1 - z0, z0)
        for f in fori(z0, z1, 40):
            q = q - f
        g.append(q)

    ins(p.BTL - 0, p.CONE_Z0 - 150, p.D2 / 2 + 3 + p.T_BOT + 80, 60)
    ins(p.CONE_Z1 + 120, p.CT["CT2"], p.D1 / 2 + 3 + 22 + 80, 60)
    ins(p.CT["CT2"], p.CT["CT1"], p.D1 / 2 + 3 + 18 + 70, 50)
    ins(p.CT["CT1"], p.TTL, p.D1 / 2 + 3 + 18 + 60, 40)
    k = 150 / 1
    c = frustum(p.D2 / 2 + 195, p.D1 / 2 + 175, p.CONE_Z1 - p.CONE_Z0 + 270, p.CONE_Z0 - 150) - frustum(
        p.D2 / 2 + 135, p.D1 / 2 + 115, p.CONE_Z1 - p.CONE_Z0 + 270, p.CONE_Z0 - 150
    )
    h = head(p.D1, 50, True, 75, p.TTL) - cyl(480, 3000, p.TTL)
    add(
        "Coibente lana di roccia + lamierino Al",
        "Coibente e ignifugo",
        comp(g + [c, h]),
        "ins",
        mat="lana di roccia 125 kg/m3 + Al 0.8",
        rho=0.35e-6,
    )


def modello(log=False):
    import time

    items.clear()
    for f in (involucro, anelli, spoiler, gonna, bocchelli, piatti, camini, interni, accessi, coibente):
        t = time.time()
        n = len(items)
        f()
        if log:
            print(f"{f.__name__:12s} {len(items) - n:4d} parti {time.time() - t:6.1f} s", flush=True)
    return items


if __name__ == "__main__":
    it = modello(True)
    bad = [i["name"] for i in it if not i["shape"].is_valid or i["shape"].volume <= 0]
    print("parti", len(it), "non valide:", bad)
    import collections

    w = collections.Counter()
    for i in it:
        i["kg"] = i["shape"].volume * i["rho"]
        w[i["group"]] += i["kg"]
    for k, v in w.items():
        print(f"{k:34s} {v / 1000:8.1f} t")
