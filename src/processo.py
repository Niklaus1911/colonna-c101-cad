"""C-101 - Simulazione rigorosa (MESH) della colonna atmosferica + stripper laterali.

Metodo: pseudo-componenti da curva TBP; K ideali (Lee-Kesler), vapore d'acqua trattato
come inerte nella sola fase vapore; bilanci per componente risolti esattamente (sistema
lineare per ogni componente) dentro un Newton smorzato su T_j e V_j (somme + entalpie).
Esecuzione: python src/processo.py  ->  dati-calcolo/processo.json
"""

import json, pathlib
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from percorsi import DATI as OUT

R_ = 8.314462

# ------------------------------------------------------------------ BASI DI PROGETTO
FEED_BPSD = 100_000
FEED_M3H = FEED_BPSD * 0.158987 / 24
API = 33.4  # tipo Arabian Light
SG_FEED = 141.5 / (API + 131.5)
TBP = {
    0: -45,
    2: 15,
    5: 58,
    10: 98,
    20: 157,
    30: 210,
    40: 263,
    50: 318,
    60: 377,
    70: 445,
    80: 527,
    90: 635,
    95: 715,
    100: 820,
}
COT = 360.0  # C, temperatura uscita forno
DP_TRANSFER = 0.20  # bar, linea di trasferimento
T_DRUM, P_DRUM = 42.0, 1.70  # C, bara accumulatore riflusso
P_TOP = 2.10  # bara, testa colonna
DP_TRAY = 0.0063  # bar/piatto reale (verificato in idraulica.py)
PROD_VOL = dict(nafta=0.235, kero=0.135, lgo=0.150, hgo=0.060)  # frazioni volumiche su carica
# (nome, stadi teorici, piatti reali) dall'alto verso il basso
SEZ = [
    ("Nafta/Kero", 7, 12),
    ("PA Kero", 1, 3),
    ("Kero/LGO", 6, 10),
    ("PA LGO", 1, 3),
    ("LGO/HGO", 4, 8),
    ("PA HGO", 1, 3),
    ("Wash", 1, 4),
    ("Flash", 1, 0),
    ("Stripping", 2, 6),
]
PA = dict(kero=dict(m3h=370, MW=13.0), lgo=dict(m3h=350, MW=17.0), hgo=dict(m3h=200, MW=7.0))
STEAM = dict(fondo=8200.0, kero=1300.0, lgo=1500.0, hgo=600.0)  # kg/h
T_STEAM = 340.0
NSTRIP = 2  # stadi teorici per stripper laterale


# ------------------------------------------------------------------ PSEUDO-COMPONENTI
def componenti():
    f = PchipInterpolator(np.array(list(TBP.keys())) / 100, np.array(list(TBP.values())) + 273.15)
    g = np.linspace(0, 1, 20001)
    T = f(g)
    edges = np.r_[T[0], np.arange(10, 400, 18) + 273.15, np.arange(420, 720, 45) + 273.15, T[-1] + 1]
    v, tb = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (T >= a) & (T < b)
        if m.sum() > 3:
            v.append(m.sum())
            tb.append(T[m].mean())
    v = np.array(v, float)
    v /= v.sum()
    tb = np.array(tb)
    # fattore di caratterizzazione K costante, calibrato sulla densita' del grezzo
    sgf = lambda K: np.minimum((1.8 * tb) ** (1 / 3) / K, 1.05)
    K = brentq(lambda K: (v * sgf(K)).sum() - SG_FEED, 11, 13)
    sg = sgf(K)
    R = 1.8 * tb
    M = 4.5673e-5 * R**2.1962 * sg**-1.0164  # Riazi-Daubert
    Tc = (341.7 + 811 * sg + (0.4244 + 0.1174 * sg) * R + (0.4669 - 3.2623 * sg) * 1e5 / R) / 1.8
    Pc = (
        np.exp(
            8.3634
            - 0.0566 / sg
            - (0.24244 + 2.2898 / sg + 0.11857 / sg**2) * 1e-3 * R
            + (1.4685 + 3.648 / sg + 0.47227 / sg**2) * 1e-7 * R**2
            - (0.42019 + 1.6977 / sg**2) * 1e-10 * R**3
        )
        * 0.0689476
    )  # bar
    Tr = tb / Tc
    w = (np.log(1.01325 / Pc) - 5.92714 + 6.09648 / Tr + 1.28862 * np.log(Tr) - 0.169347 * Tr**6) / (
        15.2518 - 15.6875 / Tr - 13.4721 * np.log(Tr) + 0.43577 * Tr**6
    )
    lamb = 1.093 * R_ * Tc * Tr * (np.log(Pc) - 1.013) / (0.930 - Tr)  # Riedel, kJ/kmol
    return dict(v=v, tb=tb, sg=sg, M=M, Tc=Tc, Pc=Pc, w=w, lb=lamb, KW=K)


C = componenti()
NC = len(C["tb"])


def psat(T):  # (n,) K -> (NC,n) bar
    Tr = np.asarray(T)[None, :] / C["Tc"][:, None]
    f0 = 5.92714 - 6.09648 / Tr - 1.28862 * np.log(Tr) + 0.169347 * Tr**6
    f1 = 15.2518 - 15.6875 / Tr - 13.4721 * np.log(Tr) + 0.43577 * Tr**6
    return C["Pc"][:, None] * np.exp(f0 + C["w"][:, None] * f1)


_a = (0.055 * C["KW"] + 0.35) * (0.6811 - 0.308 * C["sg"]) * 4.1868
_b = (0.055 * C["KW"] + 0.35) * (0.000815 - 0.000306 * C["sg"]) * 4.1868


def hL(T):  # kJ/kmol, rif. liquido 0 C
    F = 1.8 * (np.asarray(T)[None, :] - 273.15) + 32
    return C["M"][:, None] * (_a[:, None] * (F - 32) + _b[:, None] * (F**2 - 32**2) / 2) / 1.8


_hLb = np.array([hL(np.array([t]))[i, 0] for i, t in enumerate(C["tb"])])


def hV(T):
    G = lambda F: (4.0 - C["sg"][:, None]) / 6450 * (F**2 / 2 + 670 * F) * 4.1868 / 1.8
    F = 1.8 * (np.asarray(T)[None, :] - 273.15) + 32
    Fb = 1.8 * (C["tb"][:, None] - 273.15) + 32
    return (_hLb + C["lb"])[:, None] + C["M"][:, None] * (G(F) - G(Fb))


def hW(T):  # vapore d'acqua, kJ/kmol (rif. arbitrario)
    t = np.asarray(T) - 273.15
    return 18.015 * (2501 + 1.84 * t + 3.2e-4 * t**2)


F_kmol = FEED_M3H * 999.0 * C["v"] * C["sg"] / C["M"]
F = F_kmol.sum()
z = F_kmol / F


def flash(T, P):
    K = psat(np.array([T]))[:, 0] / P
    g = lambda b: (z * (K - 1) / (1 + b * (K - 1))).sum()
    b = brentq(g, 0, 1) if g(0) > 0 > g(1) else (0.0 if g(0) <= 0 else 1.0)
    x = z / (1 + b * (K - 1))
    return b, x, K * x


# ------------------------------------------------------------------ TOPOLOGIA
idx, trays, n0, t0 = {}, [], 0, 1
for nome, nt, nr in SEZ:
    idx[nome] = (n0, n0 + nt - 1)
    trays.append((nome, t0, t0 + nr - 1))
    n0 += nt
    t0 += nr
NM = n0
N = NM + 3 * NSTRIP
f = idx["Flash"][0]
dstage = dict(kero=idx["PA Kero"][1], lgo=idx["PA LGO"][1], hgo=idx["PA HGO"][1])
rstage = dict(kero=idx["PA Kero"][0], lgo=idx["PA LGO"][0], hgo=idx["PA HGO"][0])
strip = {k: (NM + i * NSTRIP, NM + (i + 1) * NSTRIP - 1) for i, k in enumerate(dstage)}


def vol2mol(name):  # stima volume molare liquido prodotto (iterata)
    return VM[name]


P = np.zeros(N)
real = 0.0
for nome, nt, nr in SEZ:
    a, b = idx[nome]
    for k, s in enumerate(range(a, b + 1)):
        P[s] = P_TOP + DP_TRAY * (real + nr * (k + 0.5) / nt)
    real += nr
for k, (a, b) in strip.items():
    P[a : b + 1] = P[dstage[k]] + 0.05
W = np.zeros(N)
stm = {k: s / 18.015 for k, s in STEAM.items()}
for k, (a, b) in strip.items():
    W[a : b + 1] = stm[k]
W[:NM] = stm["fondo"]
W[f + 1 : NM] = stm["fondo"]
for k in dstage:
    W[: dstage[k]] += stm[k]  # ritorno vapore stripper allo stadio sopra il prelievo

bF, xF, yF = flash(COT + 273.15, P[f] + DP_TRANSFER)
HF = F * ((1 - bF) * (xF @ hL(np.array([COT + 273.15]))[:, 0]) + bF * (yF @ hV(np.array([COT + 273.15]))[:, 0]))


def solve_comp(T, V, B, PAm, D):
    """bilanci lineari per componente; B prodotti stripper kmol/h, PAm portate PA kmol/h"""
    K = psat(T) / P
    Vh = V - W
    U = {k: B[k] + Vh[strip[k][0]] for k in B}  # prelievo verso stripper
    L = np.zeros(N)
    Rf = Vh[0] - D
    for j in range(NM):
        up = L[j - 1] if j else Rf
        dn = Vh[j + 1] if j < NM - 1 else 0.0
        net = up + dn - Vh[j] + (F if j == f else 0)
        for k in B:
            if j == dstage[k] - 1:
                net += Vh[strip[k][0]]
            if j == dstage[k]:
                net -= U[k]
        L[j] = net
    for k, (a, b) in strip.items():
        for j in range(a, b + 1):
            up = L[j - 1] if j > a else U[k]
            L[j] = up + (Vh[j + 1] if j < b else 0) - Vh[j]
    A = np.zeros((NC, N, N))
    rhs = np.zeros((NC, N))
    i = np.arange(N)
    A[:, i, i] = -(L + V * K)
    for j in range(NM):
        if j:
            A[:, j, j - 1] += L[j - 1]
        else:
            A[:, 0, 0] += K[:, 0] * V[0] * Rf / Vh[0]
        if j < NM - 1:
            A[:, j, j + 1] += V[j + 1] * K[:, j + 1]
    for k, (a, b) in strip.items():
        d, r = dstage[k], rstage[k]
        A[:, d, d] -= U[k] + PAm[k]
        A[:, r, d] += PAm[k]
        A[:, a, d] += U[k]
        A[:, d - 1, a] += V[a] * K[:, a]
        for j in range(a, b + 1):
            if j > a:
                A[:, j, j - 1] += L[j - 1]
            if j < b:
                A[:, j, j + 1] += V[j + 1] * K[:, j + 1]
    rhs[:, f] = -F * z
    x = np.linalg.solve(A, rhs[..., None])[..., 0]
    return x, K, L, U, Rf


def residui(T, V, B, PAm, D, full=False):
    x, K, L, U, Rf = solve_comp(T, V, B, PAm, D)
    y = K * x
    HL, HV = hL(T), hV(T)
    hl = (x * HL).sum(0)
    hv = (y * HV).sum(0)  # hv: quota idrocarburi per kmol V
    Hv = V * hv + W * hW(T)
    Hl = L * hl
    yh = y[:, 0] / y[:, 0].sum()
    h_ref = yh @ hL(np.array([T_DRUM + 273.15]))[:, 0]
    E = np.zeros(N)
    for j in range(NM):
        E[j] = (Hl[j - 1] if j else Rf * h_ref) - Hv[j] - Hl[j]
        E[j] += Hv[j + 1] if j < NM - 1 else stm["fondo"] * hW(T_STEAM + 273.15)
    E[f] += HF
    for k, (a, b) in strip.items():
        d, r = dstage[k], rstage[k]
        E[d] -= (U[k] + PAm[k]) * hl[d]
        E[r] += PAm[k] * hl[d] - PA[k]["MW"] * 3.6e6
        E[a] += U[k] * hl[d]
        E[d - 1] += Hv[a]
        for j in range(a, b + 1):
            E[j] -= Hv[j] + Hl[j]
            if j > a:
                E[j] += Hl[j - 1]
            E[j] += Hv[j + 1] if j < b else stm[k] * hW(T_STEAM + 273.15)
    S = np.log(np.maximum(y.sum(0) + W / V, 1e-9))
    r = np.r_[S, E / 1e8]
    if full:
        return r, dict(x=x, y=y, L=L, U=U, Rf=Rf, hl=hl, h_ref=h_ref, yh=yh, Hv=Hv)
    return r


def newton(T, V, B, PAm, D, it=80, verbose=False):
    Vmin = W * 1.0005 + 1
    u = np.r_[T, V]
    r = residui(T, V, B, PAm, D)
    n = np.abs(r).max()
    for k in range(it):
        J = np.zeros((2 * N, 2 * N))
        for i in range(2 * N):
            h = 0.02 if i < N else 0.5
            up = u.copy()
            up[i] += h
            J[:, i] = (residui(up[:N], up[N:], B, PAm, D) - r) / h
        du = np.linalg.solve(J, -r)
        a = min(1.0, 25 / np.abs(du[:N]).max(), 0.35 / np.max(np.abs(du[N:]) / u[N:]))
        while a > 1e-4:
            un = u + a * du
            un[N:] = np.maximum(un[N:], Vmin)
            rn = residui(un[:N], un[N:], B, PAm, D)
            if np.isfinite(rn).all() and np.linalg.norm(rn) < np.linalg.norm(r) * (1 + 0.02):
                break
            a /= 2
        u, r = un, rn
        n = np.abs(r).max()
        if verbose:
            print(k, f"a={a:.3f} |r|={n:.3e}")
        if n < 1e-8:
            break
    return u[:N], u[N:], n


def risolvi(verbose=False):
    vm = C["M"] / (C["sg"] * 999.0)  # m3/kmol a 15 C
    cum = np.cumsum(C["v"])
    D_B = {}
    lo = 0
    molt = {}
    for k, fr in PROD_VOL.items():  # prima stima da taglio netto
        m = (cum > lo) & (cum <= lo + fr + 1e-9)
        lo += fr
        molt[k] = (C["v"][m] @ vm[m]) / C["v"][m].sum()
    PAv = dict(molt)
    T = np.zeros(N)
    T[:NM] = np.interp(
        np.arange(NM),
        [0, idx["PA Kero"][0], idx["PA LGO"][0], idx["PA HGO"][0], f, NM - 1],
        np.array([125, 185, 250, 310, 348, 340]) + 273.15,
    )
    V = np.zeros(N)
    for it in range(25):
        D = PROD_VOL["nafta"] * FEED_M3H / molt["nafta"]
        B = {k: PROD_VOL[k] * FEED_M3H / molt[k] for k in strip}
        PAm = {k: PA[k]["m3h"] / PAv[k] for k in strip}
        if it == 0:
            V[: f + 1] = np.linspace(D * 2.6, F * bF, f + 1) + W[: f + 1]
            V[f + 1 : NM] = W[f + 1 : NM] + F * 0.06
            for k, (a, b) in strip.items():
                T[a : b + 1] = T[dstage[k]] - 8
                V[a : b + 1] = W[a : b + 1] + 0.15 * B[k]
        T, V, n = newton(T, V, B, PAm, D, verbose=verbose)
        r, s = residui(T, V, B, PAm, D, True)
        new = {"nafta": s["yh"] @ vm}
        for k, (a, b) in strip.items():
            new[k] = s["x"][:, b] @ vm
            PAv[k] = s["x"][:, dstage[k]] @ vm
        e = max(abs(new[k] / molt[k] - 1) for k in molt)
        molt = new
        print(f"iter {it}: residuo {n:.1e}, err. volume molare {e:.1e}")
        if e < 1e-7 and n < 1e-7:
            break
    return T, V, B, PAm, D, s, n


def tbp_curve(x):
    v = x * C["M"] / C["sg"]
    v = v / v.sum()
    cum = np.cumsum(v) - v / 2
    g = lambda p: float(np.interp(p, cum, C["tb"]) - 273.15)
    t = {p: g(p / 100) for p in (5, 10, 30, 50, 70, 90, 95)}
    ab = {
        5: (0.6500, 1.0650),
        10: (0.5564, 1.0900),
        30: (0.7617, 1.0425),
        50: (0.9013, 1.0176),
        70: (0.8821, 1.0226),
        90: (0.9552, 1.0110),
        95: (0.8177, 1.0355),
    }
    d86 = {p: ((t[p] + 273.15) / ab[p][0]) ** (1 / ab[p][1]) - 273.15 for p in t}
    return t, d86


def rhoL(x, T):  # kg/m3 a temperatura (espansione API)
    m = x * C["M"]
    r15 = m.sum() / (m / (C["sg"] * 999)).sum()
    a = 613.97 / r15**2 + 0.0
    dt = T - 288.15
    return float(max(r15 * np.exp(-a * dt * (1 + 0.8 * a * dt)), 0.55 * r15)), float(r15)


def main():
    T, V, B, PAm, D, s, n = risolvi()
    x, y, L = s["x"], s["y"], s["L"]
    M = C["M"]
    st = []
    nomi = [None] * N
    for k, (a, b) in idx.items():
        for j in range(a, b + 1):
            nomi[j] = k
    for k, (a, b) in strip.items():
        for j in range(a, b + 1):
            nomi[j] = "Stripper " + k
    tr = {t[0]: t for t in trays}
    for j in range(N):
        mv = V[j] * (y[:, j] @ M) + W[j] * 18.015
        Mv = mv / V[j]
        Lj = L[j]
        # liquido sui piatti della sezione PA: include il circolante
        for k in strip:
            if rstage[k] <= j <= dstage[k]:
                Lj = (L[j] + (s["U"][k] if j == dstage[k] else 0)) + PAm[k]
        ml = Lj * (x[:, j] @ M)
        rl, r15 = rhoL(x[:, j], T[j])
        zf = 0.96
        rv = P[j] * 1e5 * Mv / (zf * 8314.46 * T[j])
        st.append(
            dict(
                stadio=j + 1,
                sezione=nomi[j],
                T=T[j] - 273.15,
                P=P[j],
                V_kgh=mv,
                L_kgh=ml,
                rhoV=rv,
                rhoL=rl,
                V_m3s=mv / rv / 3600,
                L_m3h=ml / rl,
                V_kmolh=V[j],
                L_kmolh=Lj,
                W_kmolh=W[j],
                Mv=Mv,
                Ml=float(x[:, j] @ M),
            )
        )
    H = lambda xx, m, t: m * (xx @ hL(np.array([t]))[:, 0]) / 3.6e6
    # condensatore: vapore testa -> liquido T_DRUM + acqua
    Qc = (s["Hv"][0] - (V[0] - W[0]) * s["h_ref"] - W[0] * 18.015 * 4.19 * T_DRUM) / 3.6e6
    prod = {}

    def P_(nome, xx, m, t):
        t_, d_ = tbp_curve(xx)
        r, r15 = rhoL(xx, t)
        kg = m * (xx @ M)
        prod[nome] = dict(
            kgh=kg,
            m3h15=kg / r15,
            bpsd=kg / r15 * 24 / 0.158987,
            rho15=r15,
            API=141.5 / (r15 / 999.0) - 131.5,
            T=t - 273.15,
            rhoT=r,
            m3hT=kg / r,
            M=float(xx @ M),
            TBP=t_,
            D86=d_,
            x=xx.tolist(),
        )

    P_("nafta", s["yh"], D, T_DRUM + 273.15)
    for k, (a, b) in strip.items():
        P_(k, x[:, b], B[k], T[b])
    P_("residuo", x[:, NM - 1], L[NM - 1], T[NM - 1])
    pas = {}
    for k in strip:
        d = dstage[k]
        xx = x[:, d]
        m = PAm[k]
        r, r15 = rhoL(xx, T[d])
        hr = H(xx, m, T[d]) - PA[k]["MW"]
        Tr = brentq(lambda t: H(xx, m, t) - hr, 300, T[d])
        pas[k] = dict(
            kgh=m * (xx @ M),
            Tout=T[d] - 273.15,
            Tin=Tr - 273.15,
            MW=PA[k]["MW"],
            rho=r,
            m3hT=m * (xx @ M) / r,
            rhoIn=rhoL(xx, Tr)[0],
            prelievo_stripper_kgh=s["U"][k] * (xx @ M),
        )
    ov = f - 1
    over = L[ov] * (x[:, ov] @ (M / (C["sg"] * 999))) / FEED_M3H
    fw = 0.0
    pw = V[0] and P[0] * W[0] / V[0]
    # Tsat acqua (Antoine) alla pressione parziale in testa
    tdew = 1730.63 / (8.07131 - np.log10(pw * 750.062)) - 233.426
    pbub = float((s["yh"] * psat(np.array([T_DRUM + 273.15]))[:, 0]).sum()) + 0.082
    Fkg = F * (z @ M)
    totp = sum(p["kgh"] for p in prod.values())
    fr = flash(COT + 273.15, P[f] + DP_TRANSFER)
    Mfv = yF @ M
    mfv = F * bF * Mfv
    pf = P[f] + DP_TRANSFER
    rfv = pf * 1e5 * Mfv / (0.95 * 8314.46 * (COT + 273.15))
    rfl = rhoL(xF, COT + 273.15)[0]
    ris = dict(
        base=dict(
            bpsd=FEED_BPSD,
            API=API,
            SG=SG_FEED,
            kgh=Fkg,
            m3h=FEED_M3H,
            KW=C["KW"],
            COT=COT,
            P_top=P_TOP,
            P_flash=P[f],
            T_drum=T_DRUM,
            P_drum=P_DRUM,
            TBP=TBP,
            vapor_steam=STEAM,
            T_steam=T_STEAM,
        ),
        componenti={k: np.asarray(v).tolist() for k, v in C.items()},
        z=z.tolist(),
        sezioni=[dict(nome=a, da=b, a=c, stadi=[idx[a][0] + 1, idx[a][1] + 1]) for a, b, c in trays],
        stadi=st,
        prodotti=prod,
        pumparound=pas,
        testa=dict(
            vapore_kgh=st[0]["V_kgh"],
            T=st[0]["T"],
            P=P_TOP,
            rho=P_TOP * 1e5 * st[0]["Mv"] / (0.96 * 8314.46 * T[0]),
            riflusso_kgh=s["Rf"] * (s["yh"] @ M),
            riflusso_m3h=s["Rf"] * (s["yh"] @ M) / rhoL(s["yh"], T_DRUM + 273.15)[0],
            rapporto_riflusso=s["Rf"] / D,
            Qcond_MW=Qc,
            T_rugiada_acqua=tdew,
            P_bolla_drum=pbub,
            acqua_kgh=W[0] * 18.015,
        ),
        carica=dict(frazione_vap_mol=bF, vap_kgh=mfv, liq_kgh=Fkg - mfv, rho_v=rfv, rho_l=rfl, HF_MW=HF / 3.6e6),
        verifica=dict(
            residuo_max=float(n),
            chiusura_massa_pct=100 * (totp / Fkg - 1),
            overflash_vol_pct=100 * over,
            sum_x=[float(np.min(x.sum(0))), float(np.max(x.sum(0)))],
        ),
    )
    # bilancio termico globale indipendente
    Hin = HF / 3.6e6 + sum(stm.values()) * hW(T_STEAM + 273.15) / 3.6e6
    Hout = (
        Qc
        + sum(p["MW"] for p in PA.values())
        + H(s["yh"], D, T_DRUM + 273.15)
        + W[0] * 18.015 * 4.19 * T_DRUM / 3.6e6
        + sum(H(x[:, b], B[k], T[b]) for k, (a, b) in strip.items())
        + H(x[:, NM - 1], L[NM - 1], T[NM - 1])
    )
    ris["verifica"].update(H_in_MW=float(Hin), H_out_MW=float(Hout), chiusura_energia_pct=float(100 * (Hout / Hin - 1)))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "processo.json").write_text(json.dumps(ris, indent=1, ensure_ascii=False, default=float))
    return ris


if __name__ == "__main__":
    r = main()
    print(json.dumps(r["verifica"], indent=1))
    print(json.dumps(r["testa"], indent=1, default=float))
    print(r["carica"])
    print("KW", r["base"]["KW"], "carica t/h", r["base"]["kgh"] / 1000)
    for k, p in r["prodotti"].items():
        print(
            k,
            f"{p['kgh'] / 1e3:.1f} t/h {p['bpsd']:.0f} bpd API {p['API']:.1f} T {p['T']:.0f}",
            "TBP",
            {a: round(b) for a, b in p["TBP"].items()},
            "D86",
            {a: round(b) for a, b in p["D86"].items()},
        )
    for k, p in r["pumparound"].items():
        print(k, {a: round(b, 1) for a, b in p.items()})
    for s in r["stadi"]:
        print(
            s["stadio"],
            s["sezione"],
            *(f"{k}={s[k]:.3g}" for k in ("T", "P", "V_kgh", "L_kgh", "rhoV", "rhoL", "V_m3s", "L_m3h")),
        )
