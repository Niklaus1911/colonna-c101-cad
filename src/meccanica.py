"""C-101 - Dimensionamento meccanico preliminare (ASME VIII Div.1, EN 1991-1-4, NTC2018/EN 1998).
Produce dati-calcolo/meccanica.json: spessori, virole, anelli, rinforzi bocchelli, carichi, gonna, tirafondi.
Valori tabellari di S, Sy, E da ricontrollare sull'edizione contrattuale di ASME II-D."""

import json, math
import numpy as np
import parametri as p
from percorsi import DATI as OUT

g = 9.81


def interp(tab):
    x, y = zip(*tab)
    return lambda T: float(np.interp(T, x, y))


S516 = interp([(40, 138), (250, 138), (300, 136), (325, 132), (350, 128), (375, 122), (400, 101), (425, 83.8)])
S106 = interp([(40, 118), (343, 117), (371, 105), (399, 89.6), (427, 74.5)])
SY516 = interp([(40, 260), (100, 239), (150, 232), (200, 225), (250, 216), (300, 204), (350, 193), (400, 181)])
EM = interp([(20, 202e3), (100, 198e3), (200, 192e3), (300, 185e3), (350, 179e3), (400, 171e3)])
E_J = 1.0  # RX totale (UW-11a) su giunti categoria A e B


def Bfac(A, T):
    """fattore B compressione: fit analitico conservativo della carta CS-2 (elastico + saturazione a 0.5 Sy)"""
    e = A * EM(T) / 2
    s = 0.5 * SY516(T)
    x = e / s
    return s * x / (1 + x**1.5) ** (1 / 1.5)


def t_shell(z):
    if z < p.CONE_Z0:
        return p.T_BOT
    if z < p.CONE_Z1:
        return p.T_CONE
    if z < p.CT["CT3"] + 700:
        return p.T_LOW
    return p.T_MID if z < p.CT["CT1"] else p.T_TOP


def zona(z):
    return next(q for q in p.ZONE if q[1] <= z)


HLL = p.BTL + 2900


def P_int(z):  # MPa, incluso battente liquido fondo
    return zona(z)[4] * 0.1 + max(0, HLL - z) * 720 * g * 1e-9


# ============================================================ PRESSIONE
def pressione():
    r = []

    def add(nome, z, tipo, D, t, **k):
        P, T = P_int(z), zona(z)[3]
        S = S516(T)
        R = D / 2 + p.CLAD
        if tipo == "cil":
            tr = P * R / (S * E_J - 0.6 * P)
        elif tipo == "fondo":
            tr = P * (2 * R) / (2 * S * E_J - 0.2 * P)
        else:
            tr = P * 2 * R / (2 * math.cos(math.radians(p.CONE_A)) * (S * E_J - 0.6 * P))
        r.append(dict(parte=nome, tipo=tipo, D=D, P_MPa=P, T=T, S=S, t_rich=tr, t_adottato=t, uso=tr / t))

    add("Fondo superiore 2:1", p.TTL, "fondo", p.D1, p.T_HEAD_T)
    add("Fasciame sez. I (T1)", p.CT["CT1"], "cil", p.D1, p.T_TOP)
    add("Fasciame sez. II (T2)", p.CT["CT2"], "cil", p.D1, p.T_MID)
    add("Fasciame sez. III sup.", p.CT["CT3"] + 700, "cil", p.D1, p.T_MID)
    add("Fasciame sez. III inf. / flash", p.CONE_Z1, "cil", p.D1, p.T_LOW)
    add("Cono 30 gradi (estremita' maggiore)", p.CONE_Z1 - 1, "cono", p.D1, p.T_CONE)
    add("Fasciame stripping / fondo", p.BTL, "cil", p.D2, p.T_BOT)
    add("Fondo inferiore 2:1", p.BTL - p.HEAD_B_H, "fondo", p.D2, p.T_HEAD_B)
    # fondi assottigliati: t minimo dopo formatura = 0.9 nominale
    for x in r:
        if x["tipo"] == "fondo":
            x["t_min_form"] = 0.9 * x["t_adottato"]
            x["uso"] = x["t_rich"] / x["t_min_form"]
    return r


# ============================================================ BOCCHELLI UG-37 (area replacement)
def bocchelli():
    out = []
    for n in p.NOZ:
        z = n["z"]
        P, T = P_int(min(z, p.TTL)), zona(z)[3]
        if n["kind"] in ("top", "headtop"):
            Rv, tv, S = 0.9 * p.D1, 0.9 * p.T_HEAD_T, S516(T)
            tr = P * 0.9 * (p.D1 + 6) / (2 * S - 0.2 * P)
        elif n["kind"] == "bottom":
            tv, S = 0.9 * p.T_HEAD_B, S516(T)
            tr = P * 0.9 * (p.D2 + 6) / (2 * S - 0.2 * P)
        else:
            tv, S = t_shell(z), S516(T)
            R = p.R_shell(z) + 3
            tr = P * R / (S - 0.6 * P)
        tn, od = p.NOZ_T[n["nps"]], p.PIPE_OD[n["nps"]]
        d = od - 2 * tn
        roll = n["nps"] >= 24
        Sn = S516(T) if roll else S106(T)
        fr = min(1, Sn / S)
        tn_eff = tn if roll else tn * 0.875
        trn = P * d / 2 / (Sn - 0.6 * P)
        A = d * tr + 2 * tn_eff * tr * (1 - fr)
        A1 = max(d * (tv - tr), 2 * (tv + tn_eff) * (tv - tr)) - 2 * tn_eff * (tv - tr) * (1 - fr)
        lim = max(d, d / 2 + tv + tn_eff)
        A2 = lambda te: min(
            5 * (tn_eff - trn) * fr * tv, 5 * (tn_eff - trn) * fr * tn_eff + 2 * te * (tn_eff - trn) * fr
        )
        pad = None
        te = 0.0
        A5 = 0.0
        esente = d <= (89 if tv <= 10 else 60)
        need = A > A1 + A2(0)
        if n["nps"] >= 8 or need:  # piastra di rinforzo: standard di progetto da 8" (carichi tubazione)
            te = {True: tv, False: tv}[True]
            Dp = min(2 * lim, od + 2 * max(100, 0.25 * od))
            Dp = math.ceil(Dp / 10) * 10
            A5 = min(Dp - d - 2 * tn_eff, 2 * lim - d - 2 * tn_eff) * te
            pad = Dp
        # caso vuoto: area richiesta 50% del tr esterno
        Aav = A1 + A2(te) + A5
        t45 = max(
            trn,
            min(
                max(tr, 1.6),
                0.875
                * {
                    2: 3.91,
                    3: 5.49,
                    4: 6.02,
                    8: 8.18,
                    10: 9.27,
                    12: 9.53,
                    16: 9.53,
                    20: 9.53,
                    24: 9.53,
                    36: 9.53,
                    42: 9.53,
                }[n["nps"]],
            ),
        )
        out.append(
            dict(
                tag=n["tag"],
                nps=n["nps"],
                tn=tn,
                od=od,
                t_parete=tv,
                tr=tr,
                A_rich=A,
                A1=A1,
                A2=A2(te),
                A5=A5,
                A_disp=Aav,
                uso=A / Aav,
                pad_od=pad,
                pad_t=te if pad else 0,
                t_UG45=t45,
                ok=bool((Aav >= A or esente) and tn_eff >= t45),
            )
        )
    return out


# ============================================================ VIROLE E ANELLI
def ostacoli(boc):
    pad = {b["tag"]: (b["pad_od"] or b["od"]) for b in boc}
    noz = [(n["z"], pad[n["tag"]] / 2) for n in p.NOZ if n["kind"] not in ("top", "headtop", "bottom")]
    rings = [(z, 0) for z in list(p.TRAY.values()) + list(p.CT.values())]
    return noz, rings


def virole(boc):
    noz, rings = ostacoli(boc)

    def costo(z):
        c = 0
        for e, r in noz:
            gapn = abs(z - e) - r
            if gapn < 60:
                c += 200 + (60 - gapn)  # saldatura circonferenziale sotto rinforzo: evitare
        for e, _ in rings:
            if -90 < z - e < 60:
                c += 120
        return c

    def dp(a, b, wmin=1900, wmax=3000, forced=()):
        zs = np.arange(a, b + 1, 10)
        zs[-1] = b
        n = len(zs)
        best = np.full(n, 1e12)
        prev = np.full(n, -1)
        best[0] = 0
        fz = [int(round((f - a) / 10)) for f in forced]
        for j in range(1, n):
            cj = costo(zs[j]) if j < n - 1 else 0
            for i in range(max(0, j - wmax // 10), max(0, j - wmin // 10) + 1):
                if best[i] > 1e11:
                    continue
                v = best[i] + cj + 25 + ((zs[j] - zs[i]) - 2700) ** 2 / 4e4
                if v < best[j]:
                    best[j], prev[j] = v, i
        s = [n - 1]
        while prev[s[-1]] >= 0:
            s.append(prev[s[-1]])
        return [float(zs[k]) for k in s[::-1]], [costo(zs[k]) for k in s[::-1][1:-1]]

    c1, k1 = dp(p.CONE_Z1, p.TTL)
    c2, k2 = dp(p.BTL, p.CONE_Z0)
    v = []
    for lst, D in ((c2, p.D2), (c1, p.D1)):
        for a, b in zip(lst[:-1], lst[1:]):
            v.append(dict(z0=a, z1=b, D=D))
    noz_ = p.NOZ
    pad = {b["tag"]: (b["pad_od"] or b["od"]) for b in boc}
    prev = None
    # spessore di viriola = massimo richiesto nel suo intervallo; saldature longitudinali lontane dai bocchelli
    for i, c in enumerate(v):
        c["n"] = f"V{i + 1}"
        c["t"] = max(t_shell(c["z0"] + 1), t_shell(c["z1"] - 1))
        R = c["D"] / 2
        nf = 2 if c["D"] < 4000 else 3
        c["lamiere"] = nf
        best = None
        for a0 in np.arange(0, 360 / nf, 1.0):
            an = [(a0 + k * 360 / nf) % 360 for k in range(nf)]
            m = 1e9
            for n in noz_:
                if n["kind"] in ("top", "headtop", "bottom") or not (c["z0"] - 200 < n["z"] < c["z1"] + 200):
                    continue
                for a in an:
                    m = min(m, abs((a - n["az"] + 180) % 360 - 180) * math.pi / 180 * R - pad[n["tag"]] / 2)
            if prev:
                for a in an:
                    for b in prev:
                        m = min(m, abs((a - b + 180) % 360 - 180) * math.pi / 180 * R)
            if best is None or m > best[0]:
                best = (m, an)
        c["long"] = [float(a) for a in best[1]]
        c["dist_min"] = float(best[0])
        prev = c["long"]
        c["sviluppo"] = math.pi * (c["D"] + 2 * p.CLAD + c["t"])
        c["mat"] = "SA-516 Gr.70N"
        c["clad"] = p.zona_mat((c["z0"] + c["z1"]) / 2)
    return v, k1 + k2


def pa_ext(D, t, L, T):
    Do = D + 2 * p.CLAD + 2 * t
    r = Do / t
    A = min(1.30 * r**-1.5 / (L / Do), 0.1)
    return 4 * Bfac(A, T) / (3 * r), A


def anelli(boc, vir):
    noz, rings = ostacoli(boc)
    seams = [v["z0"] for v in vir]
    T = p.VACUUM["T"]
    P = p.VACUUM["P"] / 10
    plat = [q["z"] for q in piattaforme()]
    ok = lambda z: (
        all(abs(z - q) > 200 for q in plat)
        and all(abs(z - e) > r + 60 for e, r in noz)
        and all(abs(z - s) > 70 for s in seams)
    )

    def Lmax(D, t):
        lo, hi = 200.0, 40000.0
        for _ in range(60):
            m = (lo + hi) / 2
            if pa_ext(D, t, m, T)[0] >= P * 1.03:
                lo = m
            else:
                hi = m
        return lo

    out = []
    chk = []
    z = p.CONE_Z1 + 130
    out.append(z)  # anello di giunzione cono/cilindro maggiore
    top = p.TTL + p.HEAD_T_H / 3
    while True:
        v = next(x for x in vir if x["z0"] <= z + 1 < x["z1"])
        tmin = min(x["t"] for x in vir if x["z1"] > z and x["z0"] < z + 3500 and x["D"] == p.D1)
        L = Lmax(p.D1, tmin)
        if z + L >= top:
            break
        c = z + math.floor(L / 10) * 10
        while not ok(c):
            c -= 10
        assert c > z + 1000
        out.append(c)
        z = c
    pts = out + [top]
    I = []
    b, h = p.RING_B, p.RING_H
    for i, z in enumerate(out):
        up = pts[i + 1] - z
        dn = z - (out[i - 1] if i else p.CONE_Z0)
        Ls = (up + dn) / 2
        v = next(x for x in vir if x["z0"] <= z < x["z1"])
        t = v["t"]
        Do = p.D1 + 6 + 2 * t
        As = b * h
        B = 0.75 * P * Do / (t + As / Ls)
        A = 2 * B / EM(T)
        Isr = Do**2 * Ls * (t + As / Ls) * A / 10.9  # UG-29, sezione combinata
        be = min(1.10 * math.sqrt(Do * t), Ls)
        Ae = be * t
        yb = (Ae * t / 2 + As * (t + h / 2)) / (Ae + As)
        Ic = be * t**3 / 12 + Ae * (yb - t / 2) ** 2 + b * h**3 / 12 + As * (t + h / 2 - yb) ** 2
        pe = pa_ext(p.D1, t, up, T)[0] * 10
        I.append(
            dict(
                tag=f"AR{i + 1}",
                z=z,
                h=h,
                b=b,
                L_sup=up,
                t=t,
                Pa_bar=pe,
                I_rich=Isr,
                I_disp=Ic,
                ok=bool(Ic >= Isr and pe >= p.VACUUM["P"]),
            )
        )
    alt = []
    for nome, D, t, L in (("Fasciame stripping", p.D2, p.T_BOT, p.CONE_Z0 - p.BTL + p.HEAD_B_H / 3),):
        alt.append(dict(parte=nome, L=L, Pa_bar=pa_ext(D, t, L, T)[0] * 10))
    # cono UG-33(f): De = Do*(1+Ds/DL)/2, te = t cos a
    te = p.T_CONE * math.cos(math.radians(p.CONE_A))
    Dl = p.D1 + 2 * p.T_CONE
    Ds = p.D2 + 2 * p.T_CONE
    Le = p.CONE_H / 2 * (1 + Ds / Dl)
    A = 1.3 * (Dl / te) ** -1.5 / (Le / Dl)
    alt.append(dict(parte="Cono", L=Le, Pa_bar=10 * 4 * Bfac(A, T) / (3 * Dl / te)))
    for nome, D, t in (("Fondo superiore", p.D1, 0.9 * p.T_HEAD_T), ("Fondo inferiore", p.D2, 0.9 * p.T_HEAD_B)):
        Ro = 0.9 * (D + 2 * t)
        A = 0.125 / (Ro / t)
        alt.append(dict(parte=nome, L=Ro, Pa_bar=10 * Bfac(A, T) / (Ro / t)))
    return I, alt


def giunzioni_cono(boc, anl, M_wind_top, M_wind_bot, W1, W2):
    """App. 1-5: rinforzo alle giunzioni cono-cilindro (pressione interna + vento/sisma)"""
    a = p.CONE_A
    T = zona(p.CONE_Z1)[3]
    S = S516(T)
    r = []
    P = P_int(p.CONE_Z1)
    RL = p.D1 / 2 + 3
    ts, tc = p.T_LOW, p.T_CONE
    f1 = M_wind_top / (math.pi * RL**2) - W1 / (2 * math.pi * RL)
    Q = P * RL / 2 + f1
    x = P / S
    D = np.interp(
        x, [0.001, 0.002, 0.003, 0.004, 0.005, 0.006, 0.007, 0.008, 0.009], [11, 15, 18, 21, 23, 25, 27, 28.5, 30]
    )
    Ar = Q * RL / S * (1 - D / a) * math.tan(math.radians(a))
    t = P * RL / (S - 0.6 * P)
    tr = t / math.cos(math.radians(a))
    Ae = (
        (ts - t) * math.sqrt(RL * ts) + (tc - tr) * math.sqrt(RL * tc / math.cos(math.radians(a))) + p.RING_H * p.RING_B
    )
    r.append(dict(giunto="Estremita' maggiore", Delta=float(D), Q=Q, A_rich=max(Ar, 0), A_disp=Ae, ok=bool(Ae >= Ar)))
    Rs = p.D2 / 2 + 3
    P = P_int(p.CONE_Z0)
    ts = p.T_BOT
    f2 = M_wind_bot / (math.pi * Rs**2) - W2 / (2 * math.pi * Rs)
    Q = P * Rs / 2 + f2
    x = P / S
    D = np.interp(x, [0.002, 0.005, 0.01, 0.02, 0.04, 0.08, 0.1, 0.125], [4, 6, 9, 12.5, 17.5, 24, 27, 30])
    Ar = Q * Rs / S * (1 - D / a) * math.tan(math.radians(a))
    t = P * Rs / (S - 0.6 * P)
    tr = t / math.cos(math.radians(a))
    Ae = (
        0.78 * math.sqrt(Rs * ts) * ((ts - t) + (tc - tr) / math.cos(math.radians(a))) + p.AR0_H * p.RING_B
    )  # + anello AR0
    r.append(dict(giunto="Estremita' minore", Delta=float(D), Q=Q, A_rich=max(Ar, 0), A_disp=Ae, ok=bool(Ae >= Ar)))
    return r


# ============================================================ CARICHI, MASSE, DINAMICA
def R_mid(z):
    if z < p.BTL:
        return (p.SKIRT_D_BASE + (p.D2 - p.SKIRT_D_BASE) * z / p.BTL + p.T_SKIRT) / 2
    return p.R_shell(z) + 3 + t_shell(z) / 2 if z <= p.TTL else p.D1 / 2


def carichi(vir, piatti):
    dz = 250.0
    n = int(round(p.TTL / dz))
    zb = np.linspace(0, p.TTL, n + 1)
    zm = (zb[1:] + zb[:-1]) / 2
    h = np.diff(zb)
    t = np.array(
        [p.T_SKIRT if z < p.BTL else max([v["t"] for v in vir if v["z0"] <= z < v["z1"]] or [p.T_CONE]) for z in zm]
    )
    R = np.array([R_mid(z) for z in zm])
    Tm = np.array([(150.0 if z < p.BTL - 1500 else 350.0) if z < p.BTL else zona(z)[3] for z in zm])
    I = math.pi * R**3 * t
    E = np.array([EM(x) for x in Tm])
    rs = 7.85e-6
    acc = 2 * math.pi * R * (t + (zm > p.BTL) * p.CLAD) * h * rs
    ins = np.where(
        zm > p.BTL,
        2 * math.pi * (R + 70) * h * 125 * 180e-9 + 2 * math.pi * R * h * 6e-6,
        2 * math.pi * R * h * 50 * 2300e-9 * 2,
    )
    est = np.where(zm > 3000, h * 0.36, h * 0.1)  # scale, tubazioni sostenute, staffe: 0.36 t/m
    m_vuoto = acc + ins + est
    m_liq = np.zeros(n)
    m_int = np.zeros(n)
    k = lambda z: min(n - 1, int(z / (p.TTL / n)))
    head = lambda D, tt: 1.084 * D * D * tt * rs * 1.05
    m_vuoto[-1] += head(p.D1, p.T_HEAD_T + 3) + 2500
    m_vuoto[k(p.BTL - 100)] += head(p.D2, p.T_HEAD_B + 3)
    for q in p.NOZ:
        w = {2: 12, 3: 25, 4: 35, 8: 120, 10: 170, 12: 230, 16: 420, 20: 600, 24: 1150, 36: 900, 42: 900}[q["nps"]]
        m_vuoto[k(min(q["z"], p.TTL - 1))] += w
    for q in piattaforme():
        m_vuoto[k(q["z"])] += q["massa"]
    for q in piatti:
        A = math.pi * q["D"] ** 2 / 4
        m_int[k(q["EL"])] += 78 * A
        m_liq[k(q["EL"])] += (q["clear_mm"] / 1000 * q["area_attiva"] + q["Ad"] * 0.25) * q["rhoL"]
    for z in p.CT.values():
        m_int[k(z)] += 130 * math.pi * 3.2**2
        m_liq[k(z)] += 0.35 * math.pi * 3.2**2 * 0.8 * 650
    m_int[k(p.FEED_Z)] += 2600
    vol = lambda a, b: sum(math.pi * (p.R_shell(z) / 1000) ** 2 * hh / 1000 for z, hh in zip(zm, h) if a <= z < b)
    for i, z in enumerate(zm):
        if p.BTL <= z < HLL:
            m_liq[i] += math.pi * 1.8**2 * h[i] / 1000 * 720
    m_liq[k(p.BTL)] += math.pi / 24 * 3.6**3 * 720
    m_h2o = np.array([math.pi * (p.R_shell(z) / 1000) ** 2 * hh if z > p.BTL else 0 for z, hh in zip(zm, h)])
    m_h2o[k(p.BTL)] += math.pi / 24 * 3.6**3 * 1000
    m_h2o[-1] += math.pi / 24 * 6.4**3 * 1000
    casi = dict(
        montaggio=acc + (m_vuoto - acc - ins - est),
        esercizio=m_vuoto + m_int + m_liq,
        vuoto=m_vuoto + m_int,
        collaudo=m_vuoto + m_int * 1 + m_h2o,
    )
    z_ = zm / 1000

    # --- rigidezza a flessione (matrice di flessibilita' di mensola)
    def modi(m):
        ei = E * I * 1e-6
        nn = len(zm)
        hs = h / 1000  # N m2
        Fm = np.zeros((nn, nn))
        for i in range(nn):
            for j in range(i, nn):
                s = z_[: i + 1]
                Fm[i, j] = Fm[j, i] = np.sum((z_[i] - s) * (z_[j] - s) / ei[: i + 1] * hs[: i + 1])
        sm = np.sqrt(m)
        lam, U = np.linalg.eigh(sm[:, None] * Fm * sm[None, :])
        o = np.argsort(-lam)[:6]
        return 2 * math.pi * np.sqrt(lam[o]), (U[:, o] / sm[:, None]).T, Fm

    # --- vento EN 1991-1-4
    vb, z0, kr = 28.0, 0.05, 0.19
    vm = vb * kr * np.log(np.maximum(z_, 2) / z0)
    Iv = 1 / np.log(np.maximum(z_, 2) / z0)
    qp = (1 + 7 * Iv) * 0.5 * 1.25 * vm**2
    Dw = np.where(zm < p.BTL, 2 * (R + 50), 2 * (R + 145)) / 1000
    bx = np.where(zm > 3000, 1.15 + 0.45, 0.2)  # linea vapori 36" coibentata + scale/parapetti
    cf = np.where(zm > p.STRAKE_Z0, 1.2, 0.7 * 1.10)  # 1.2 su Ø coibentato nel tratto con spoiler
    fw = qp * (cf * Dw + 1.0 * bx)  # N/m
    H = p.TTL / 1000 + 1.6

    def cscd(T1, m):
        zs = 0.6 * H
        Lz = 300 * (zs / 200) ** (0.67 + 0.05 * math.log(z0))
        Iz = 1 / math.log(zs / z0)
        vz = vb * kr * math.log(zs / z0)
        b = 6.8
        B2 = 1 / (1 + 0.9 * ((b + H) / Lz) ** 0.63)
        n1 = 1 / T1
        fL = n1 * Lz / vz
        SL = 6.8 * fL / (1 + 10.2 * fL) ** (5 / 3)
        me = m[z_ > 0.7 * H].sum() / (0.3 * H)
        dl = 0.02 + 0.7 * b * 1.25 * vz / (2 * n1 * me)
        Rf = lambda e: 1 / e - (1 - math.exp(-2 * e)) / (2 * e * e)
        R2 = math.pi**2 / (2 * dl) * SL * Rf(4.6 * H / Lz * fL) * Rf(4.6 * b / Lz * fL)
        nu = max(n1 * math.sqrt(R2 / (B2 + R2)), 0.08)
        kp = max(math.sqrt(2 * math.log(nu * 600)) + 0.6 / math.sqrt(2 * math.log(nu * 600)), 3)
        return (1 + 2 * kp * Iz * math.sqrt(B2 + R2)) / (1 + 7 * Iz)

    def Sd(T, q=1.5):
        ag, F0 = 0.25, 2.5
        Ss = 1.7 - 0.6 * F0 * ag
        TC = 1.05 * 0.35**-0.33 * 0.35
        TB = TC / 3
        TD = 4 * ag + 1.6
        e = F0 / q
        if T < TB:
            v = ag * Ss * F0 / q * (T / TB + q / F0 * (1 - T / TB))
        elif T < TC:
            v = ag * Ss * e
        elif T < TD:
            v = ag * Ss * e * TC / T
        else:
            v = ag * Ss * e * TC * TD / T**2
        return max(v, 0.2 * ag)

    def mom(F):  # V, M alle sezioni zb (N, Nm)
        V = np.array([F[zm > z].sum() for z in zb])
        M = np.array([(F[zm > z] * (z_[zm > z] - z / 1000)).sum() for z in zb])
        return V, M

    res = {}
    for nome, m in casi.items():
        T, ph, Fm = modi(m)
        kw = {"montaggio": 0.5, "esercizio": 1, "vuoto": 1, "collaudo": 0.33}[nome]
        c = cscd(T[0], m)
        Fw = fw * h / 1000 * c * kw
        if nome == "montaggio":
            Fw = Fw * 0.75
        Vw, Mw = mom(Fw)
        r = dict(
            T=T.tolist(),
            cscd=c,
            massa_t=float(m.sum() / 1000),
            V_vento=Vw,
            M_vento=Mw,
            freccia=float((Fm @ Fw)[-1] * 1000),
        )
        if nome in ("esercizio", "vuoto"):
            V2 = 0
            M2 = 0
            mp = 0
            d2 = 0
            for Ti, f in zip(T, ph):
                G = (f * m).sum() / (f * f * m).sum()
                mp += G**2 * (f * f * m).sum() / m.sum()
                a = Sd(Ti) * g
                Fi = m * f * G * a
                v, M_ = mom(Fi)
                V2 = V2 + v**2
                M2 = M2 + M_**2
                d2 = d2 + (f * G * a * (Ti / 2 / math.pi) ** 2) ** 2
            r.update(
                V_sisma=np.sqrt(V2),
                M_sisma=np.sqrt(M2),
                massa_part=float(mp),
                freccia_sisma=float(np.sqrt(d2)[-1] * 1000 * 1.5),
                Sd1=Sd(T[0]),
            )
        r["N"] = np.array([m[zm > z].sum() * g for z in zb])
        res[nome] = r
        if nome == "esercizio":
            # distacco dei vortici, EN 1991-1-4 all. E (approccio 1), con e senza spoiler sul terzo superiore
            f = ph[0]
            me = float((m * f * f).sum() / (f * f * h / 1000).sum())
            b = 6.8
            n1 = 1 / T[0]
            St = 0.18
            vcr = n1 * b / St
            dl = 0.05
            Sc = 2 * me * dl / (1.25 * b * b)
            lam = H / b
            q_ = 6 / lam
            Kw = min(0.6 if q_ > 1 else 3 * q_ * (1 - q_ + q_ * q_ / 3), 0.95)
            clat = 0.30
            y0 = 1 / St**2 / Sc * 0.13 * Kw * clat * b * 1000
            ls = (p.TTL - p.STRAKE_Z0) / 1000
            al = (1 - ls / H) ** 3
            w1 = 2 * math.pi * n1
            Mb = lambda y: float(mom(m * w1**2 * (y / 1000) * f / f[-1])[1][int(np.argmin(abs(zb - p.BTL)))])
            vmt = float(vm[-1])
            v0 = vmt / 5
            Nc = 2 * 25 * 3.156e7 * n1 * 0.3 * (vcr / v0) ** 2 * math.exp(-((vcr / v0) ** 2))
            j = int(np.searchsorted(zb, p.BTL, "right") - 1)
            sg = lambda y: Mb(y) * 1e3 / (math.pi * R[j] ** 2 * t[j])
            res["vortex"] = dict(
                v_critica=vcr,
                v_media_testa=vmt,
                soglia=1.25 * vmt,
                me=me,
                delta=dl,
                Scruton=Sc,
                Kw=Kw,
                clat=clat,
                y_senza_mm=y0,
                sigma_senza=sg(y0),
                alfa_spoiler=al,
                y_con_mm=al * y0,
                sigma_con=sg(al * y0),
                M_con_MNm=Mb(al * y0) / 1e6,
                cicli_25anni=Nc,
                ampiezza_amm_fatica=71 * (2e6 / max(Nc, 1e4)) ** (1 / 3) / 1.35,
            )
    return dict(
        zb=zb,
        res=res,
        t=t,
        R=R,
        Tm=Tm,
        zm=zm,
        qp_testa=float(qp[-1]),
        masse={
            k: float(v.sum() / 1000)
            for k, v in dict(acciaio=acc, coibente=ins, interni=m_int, liquido=m_liq, acqua=m_h2o).items()
        },
    )


def piattaforme():
    """piattaforme a settore, EL piano di calpestio ~900 mm sotto l'asse portelli"""
    out = []
    for i, n in enumerate(sorted([q for q in p.NOZ if q["kind"] == "manway"], key=lambda q: q["z"])):
        z = n["z"] - 850
        R = p.R_shell(n["z"]) + 340
        a0, a1 = (200, 345) if n["tag"] != "M1" else (170, 370)
        A = (a1 - a0) / 360 * math.pi * ((R + p.PLAT_W) ** 2 - R**2) / 1e6
        out.append(
            dict(tag=f"PL{i + 1}", z=z, a0=a0, a1=a1, Ri=R, Ro=R + p.PLAT_W, massa=A * 95 + 400, portello=n["tag"])
        )
    # fusione: M11 e M12 restano separate; piattaforma di testa
    out.append(
        dict(
            tag=f"PL{len(out) + 1}", z=p.H_TOT + 250, a0=0, a1=360, Ri=900.0, Ro=2700.0, massa=2300.0, portello="testa"
        )
    )
    return out


def tensioni(L):
    """verifica tensioni longitudinali: pressione + peso + max(vento, sisma). S x1.2 (UG-23(d)); compressione B x1.2"""
    out = []
    zb = L["zb"]
    sez = [
        ("Gonna - base", 0, 0),
        ("Gonna - attacco al fondo", p.BTL - 260, 0),
        ("Fasciame stripping - TL inf.", p.BTL, 1),
        ("Fasciame stripping - sotto cono", p.CONE_Z0 - 100, 1),
        ("Fasciame flash zone - sopra cono", p.CONE_Z1 + 100, 1),
        ("Fasciame t18 - inizio", p.CT["CT3"] + 900, 1),
        ("Sezione II", p.CT["CT2"], 1),
        ("Sezione I", p.CT["CT1"], 1),
    ]
    for nome, z, press in sez:
        i = int(np.argmin(abs(zb - z)))
        j = min(len(L["t"]) - 1, int(np.searchsorted(zb, z, "right") - 1))
        t, R = L["t"][j], L["R"][j]
        for caso, r in L["res"].items():
            if caso == "vortex":
                continue
            T = L["Tm"][j] if caso in ("esercizio", "vuoto") else 40.0
            Mw = float(np.interp(z, zb, r["M_vento"]))
            Ms = float(np.interp(z, zb, r.get("M_sisma", 0 * zb)))
            M = max(Mw, Ms)
            N = float(np.interp(z, zb, r["N"]))
            ca = 1.0 if (z < p.BTL) else 1.0
            sb = M * 1e3 / (math.pi * R * R * t)
            sw = N / (2 * math.pi * R * t)
            sp = P_int(z) * R / (2 * t) if press and caso == "esercizio" else 0.0
            if caso == "collaudo" and press:
                sp = p.ZONE[0][4] * 0.1 * 1.3 * R / (2 * t)
            St = 1.2 * S516(T) if caso != "collaudo" else 0.9 * SY516(40)
            Sc = 1.2 * min(S516(T), Bfac(0.125 * t / R, T))
            ten = sp + sb - sw
            com = sb + sw
            out.append(
                dict(
                    sezione=nome,
                    z=z,
                    caso=caso,
                    governa="sisma" if Ms > Mw else "vento",
                    M_MNm=M / 1e6,
                    N_kN=N / 1e3,
                    sig_press=sp,
                    sig_fless=sb,
                    sig_peso=sw,
                    traz=ten,
                    amm_traz=St,
                    compr=com,
                    amm_compr=Sc,
                    uso=max(ten / St, com / Sc),
                )
            )
    return out


def base(L):
    B = p.BASE
    r = L["res"]
    o = {}
    Tor = {}
    Aten = 2676.0  # M64 passo 6 mm2
    peggio = 0
    for caso in ("esercizio", "vuoto", "collaudo"):
        x = r[caso]
        M = max(x["M_vento"][0], x.get("M_sisma", [0])[0])
        N = x["N"][0] * (0.85 if caso != "collaudo" else 1)
        F = 4 * M * 1e3 / (B["n"] * B["bc"]) - N / B["n"]
        Tor[caso] = dict(
            M_MNm=float(M / 1e6), N_kN=float(N / 1e3), F_tiraf_kN=float(max(F, 0) / 1e3), sigma=float(max(F, 0) / Aten)
        )
        peggio = max(peggio, F)
    amm = 172 * 1.33  # SA-193 B7 S=172 (25 ksi), x1.33 occasionale
    Ab = math.pi / 4 * (B["od"] ** 2 - B["id"] ** 2)
    Zb = math.pi / 32 * (B["od"] ** 4 - B["id"] ** 4) / B["od"]
    q = max(c["N_kN"] * 1e3 / 0.85 / Ab + c["M_MNm"] * 1e9 / Zb for c in Tor.values())
    l = (B["od"] - (p.SKIRT_D_BASE + 2 * p.T_SKIRT)) / 2
    S = 165 * 1.33
    # campo di piastra fra due nervature: lastra appoggiata su 3 lati (approccio conservativo a mensola ridotta da nervature)
    b = math.pi * B["bc"] / B["n"] / 2
    beta = float(
        np.interp(b / l, [0, 0.33, 0.5, 0.67, 1, 1.5, 2, 3], [0.5, 0.428, 0.32, 0.227, 0.119, 0.124, 0.125, 0.125])
    )
    Mx = beta * q * l * l if b / l > 1 else 0.119 * q * l * l
    t_r = math.sqrt(6 * Mx / S)
    # piastra superiore sedia
    Fb = max(peggio, 0.0)
    a = B["chair_h"]
    gsp = 170.0
    e_ = (B["bc"] - p.SKIRT_D_BASE - 2 * p.T_SKIRT) / 2
    f = (B["od"] - B["bc"]) / 2 - 38
    t_c = math.sqrt(Fb / (S * max(f, 60)) * (0.375 * gsp - 0.22 * 64))
    cis = math.pi * (p.SKIRT_D_BASE + p.T_SKIRT)
    att = p.D2 + 2 * 3 + 2 * p.T_HEAD_B
    Mj = max(max(r["esercizio"]["M_sisma"]), 0)
    i = int(np.argmin(abs(L["zb"] - p.BTL)))
    Mj = max(r["esercizio"]["M_sisma"][i], r["esercizio"]["M_vento"][i])
    Nj = r["esercizio"]["N"][i]
    w = 4 * Mj * 1e3 / (math.pi * att**2) + Nj / (math.pi * att)
    return dict(
        tirafondi=Tor,
        n=B["n"],
        bullone=B["bolt"],
        F_max_kN=float(peggio / 1e3),
        sigma_max=float(peggio / Aten),
        amm=amm,
        uso=float(peggio / Aten / amm),
        pressione_cls=float(q),
        amm_cls=14.2 * 1.0,
        t_base_rich=float(t_r),
        t_base=B["t"],
        t_sedia_rich=float(t_c),
        t_sedia=B["top_t"],
        saldatura=dict(
            q_Nmm=float(w),
            gola_rich=float(w / (0.55 * S516(200) * 1.2)),
            nota="saldatura a T a piena penetrazione con raccordo, fattore 0.55",
        ),
    )


def travi():
    q = 2.4e-3
    L = p.D1 - 2 * 60
    w = (p.D1 - 2 * p.DC["main"]["ws"] - p.DC["main"]["wc"]) / 4
    h, tw, bf, tf = 250.0, 8.0, 120.0, 10.0
    I = 2 * bf * tf * ((h + tf) / 2) ** 2 + tw * h**3 / 12
    Q = q * w
    d = 5 * Q * L**4 / (384 * 178e3 * I)
    s = Q * L * L / 8 / (I / (h / 2 + tf))
    return dict(q_kPa=2.4, luce=L, h=h, tw=tw, bf=bf, tf=tf, freccia=d, amm=L / 900, sigma=s, amm_s=100.0)


def collaudo(vir):
    Pt = 0.35 * 1.3 * 138 / S516(390)
    top = p.H_TOT
    r = []
    Pt = min(Pt, 0.60)
    for z, D, t in (
        (p.CT["CT1"], p.D1, p.T_TOP),
        (p.CT["CT3"] + 700, p.D1, p.T_MID),
        (p.CONE_Z1, p.D1, p.T_LOW),
        (p.BTL, p.D2, p.T_BOT),
    ):
        P = Pt + (top - z) * 9.81e-6
        s = P * (D / 2 + 3 + t / 2) / t
        r.append(dict(z=z, P_bar=P * 10, sigma=s, amm=0.9 * 260, uso=s / 0.9 / 260))
    return dict(P_testa_bar=Pt * 10, sezioni=r)


def main():
    boc = bocchelli()
    vir, costi = virole(boc)
    anl, ext = anelli(boc, vir)
    idr = json.load(open(OUT / "idraulica.json"))
    L = carichi(vir, idr["piatti"])
    tn = tensioni(L)
    r = L["res"]["esercizio"]
    M = np.maximum(r["M_vento"], r["M_sisma"])
    f = lambda y, z: float(np.interp(z, L["zb"], y))
    con = giunzioni_cono(
        boc, anl, f(M, p.CONE_Z1) * 1e3, f(M, p.CONE_Z0) * 1e3, f(r["N"], p.CONE_Z1), f(r["N"], p.CONE_Z0)
    )
    out = dict(
        pressione=pressione(),
        bocchelli=boc,
        virole=vir,
        conflitti_saldature=costi,
        anelli=anl,
        vuoto=ext,
        giunzioni_cono=con,
        masse=L["masse"],
        dinamica={
            k: {a: (b.tolist() if isinstance(b, np.ndarray) else b) for a, b in v.items()} for k, v in L["res"].items()
        },
        zb=L["zb"].tolist(),
        qp_testa=L["qp_testa"],
        tensioni=tn,
        base=base(L),
        travi=travi(),
        collaudo=collaudo(vir),
        piattaforme=piattaforme(),
    )
    json.dump(out, open(OUT / "meccanica.json", "w"), indent=1, ensure_ascii=False, default=float)
    return out


if __name__ == "__main__":
    o = main()
    for x in o["pressione"]:
        print(
            f"{x['parte']:36s} P={x['P_MPa']:.3f} T={x['T']:.0f} S={x['S']:.0f} tr={x['t_rich']:.1f} t={x['t_adottato']} uso={x['uso']:.2f}"
        )
    for b in o["bocchelli"]:
        if b["nps"] > 2 or not b["ok"]:
            print(
                b["tag"],
                b["nps"],
                f"tr={b['tr']:.1f} A={b['A_rich']:.0f} disp={b['A_disp']:.0f} uso={b['uso']:.2f} pad={b['pad_od']}x{b['pad_t']} UG45={b['t_UG45']:.1f}",
                b["ok"],
            )
    for v in o["virole"]:
        print(
            v["n"],
            v["z0"],
            v["z1"],
            v["z1"] - v["z0"],
            v["t"],
            [round(a) for a in v["long"]],
            round(v["dist_min"]),
            v["clad"],
        )
    print("conflitti", o["conflitti_saldature"])
    for a in o["anelli"]:
        print(
            a["tag"], a["z"], f"L={a['L_sup']:.0f} Pa={a['Pa_bar']:.2f} I={a['I_rich']:.2e}/{a['I_disp']:.2e}", a["ok"]
        )
    print(o["vuoto"])
    print(*o["giunzioni_cono"], sep="\n")
    print(o["masse"])
    for k, v in o["dinamica"].items():
        if k != "vortex":
            print(k, {a: (b if not isinstance(b, list) else [round(q, 3) for q in b[:4]]) for a, b in v.items()})
        else:
            print(k, v)
    for t in o["tensioni"]:
        print(
            f"{t['sezione']:34s} {t['caso']:10s} {t['governa']:6s} M={t['M_MNm']:.1f} N={t['N_kN']:.0f} p{t['sig_press']:.0f} b{t['sig_fless']:.0f} w{t['sig_peso']:.0f} T {t['traz']:.0f}/{t['amm_traz']:.0f} C {t['compr']:.0f}/{t['amm_compr']:.0f} uso={t['uso']:.2f}"
        )
    print(o["base"])
    print(o["travi"])
    print(o["collaudo"])
