"""C-101 - Parametri geometrici e basi di progetto (unica fonte per calcoli, CAD e tavole).
Unita': mm, gradi. Quote EL riferite a EL 0 = piano inferiore piastra di base (grout +200 su p.f.).
Azimut: 0 = Nord impianto, senso orario visto dall'alto."""

import math

TAG = "C-101"
TITLE = "Colonna di distillazione atmosferica grezzo"
REV = "A"

# --- involucro
D1 = 6400.0  # diametro interno sezione principale (interno placcato)
D2 = 3600.0  # diametro interno sezione stripping/fondo
CLAD = 3.0  # placcatura (non considerata resistente)
CONE_A = 30.0  # semiangolo al vertice
CONE_H = 2425.0  # -> semiangolo effettivo 29.99 gradi
BTL = 7000.0  # EL linea di tangenza inferiore
SKIRT_D_BASE = 6600.0  # diametro interno mantello gonna alla base
# spessori (acciaio resistente, placcato escluso) - verificati in meccanica.py
T_TOP, T_MID, T_LOW, T_CONE, T_BOT, T_HEAD_T, T_HEAD_B, T_SKIRT = 18.0, 18.0, 22.0, 38.0, 38.0, 20.0, 38.0, 36.0

# --- piatti
VALV_HOLE = 39.0
VALV_DISC = 48.0
T_DECK = 2.67  # 12 ga 410S
SR_W, SR_T = 75.0, 12.0  # anello di supporto
WEIR = 50.0
SPAC = 610.0


def _layout():
    """ritorna dict quote (EL) piatti 1..49 e piatti a camini CT1..CT3"""
    z = {}
    e = BTL + 4200.0
    z[49] = e
    for n in range(48, 43, -1):
        e += SPAC
        z[n] = e
    q = dict(z44=e)
    cone0 = e + 1400.0
    cone1 = cone0 + CONE_H
    feed = cone1 + 1500.0
    e = feed + 1900.0
    z[43] = e
    for n in (42, 41, 40):
        e += 760.0
        z[n] = e
    e += 1500.0
    ct3 = e

    def run(e, hi, lo, wide):
        for n in range(hi, lo - 1, -1):
            e += wide.get(n, SPAC)
            z[n] = e
        return e

    # wide[n]: distanza fra il piatto n e l'elemento sottostante
    e = run(e, 39, 29, {39: 1500.0, 36: 900.0, 32: 900.0})
    e += 1500.0
    ct2 = e
    e = run(e, 28, 16, {28: 1500.0, 25: 900.0, 20: 900.0})
    e += 1500.0
    ct1 = e
    e = run(e, 15, 1, {15: 1500.0, 12: 900.0, 6: 900.0})
    return z, dict(CT1=ct1, CT2=ct2, CT3=ct3), cone0, cone1, feed, e + 1700.0


TRAY, CT, CONE_Z0, CONE_Z1, FEED_Z, TTL = _layout()
HEAD_T_H = D1 / 4
HEAD_B_H = D2 / 4
H_TOT = TTL + HEAD_T_H

# downcomer (2 passaggi): larghezza corda laterale, larghezza centrale
DC = {"main": dict(ws=650.0, wc=500.0, gap=65.0), "strip": dict(ws=430.0, wc=400.0, gap=75.0)}


def tray_D(n):
    return D1 if n <= 43 else D2


def tray_kind(n):
    return "S" if n % 2 else "C"  # S: scarico laterale, C: scarico centrale


def tray_set(n):
    return DC["main"] if n <= 43 else DC["strip"]


# valvole per piatto nelle tre zone (1-15, 16-43, 44-49): fori effettivi della disposizione in dettagli.py
N_VALVOLE = {1: 2514, 2: 3028, 3: 412}


# densita' fori valvola (n/m2 area attiva)
def valve_density(n):
    if n <= 15:
        return 100.0
    if n <= 39:
        return 122.0
    if n <= 43:
        return 122.0
    return 58.5


def zona_mat(z):  # placcatura
    return "SB-127 N04400 (Monel 400)" if z >= TRAY[5] - 200 else "SA-240 410S"


# --- zone di progetto: (nome, z0, z1, T progetto C, P progetto barg)
ZONE = [
    ("I", CT["CT1"], H_TOT, 260.0, 3.5),
    ("II", CT["CT2"], CT["CT1"], 330.0, 3.6),
    ("III", 0.0, CT["CT2"], 390.0, 3.9),
]
VACUUM = dict(P=1.013, T=200.0)


# --- bocchelli: tag, servizio, NPS, classe, azimut, EL, sporgenza da asse (raggio) o None->auto, tipo
def _nozzles():
    t = TRAY
    N = []

    def a(tag, serv, nps, cl, az, z, kind="radial", **k):
        N.append(dict(tag=tag, serv=serv, nps=nps, cl=cl, az=az, z=z, kind=kind, **k))

    a("N1", "Vapori di testa a condensatori E-101", 36, 150, 0, H_TOT, "top")
    a("N2", "Riflusso da P-101", 8, 150, 90, t[1] + 620, internal="reflux")
    a("N3", "Ritorno pumparound kerosene", 12, 150, 90, t[13] + 430, internal="pa")
    a("N4", "Prelievo kerosene + pumparound", 20, 150, 90, CT["CT1"] - 300, internal="draw")
    a("N5", "Ritorno pumparound gasolio leggero", 12, 300, 90, t[26] + 430, internal="pa")
    a("N6", "Prelievo gasolio leggero + pumparound", 20, 300, 90, CT["CT2"] - 300, internal="draw")
    a("N7", "Ritorno pumparound gasolio pesante", 10, 300, 90, t[37] + 430, internal="pa")
    a("N8", "Prelievo gasolio pesante + pumparound", 16, 300, 90, CT["CT3"] - 300, internal="draw")
    a("N9", "Ritorno vapori stripper kerosene", 10, 150, 45, t[15] - 440)
    a("N10", "Ritorno vapori stripper gasolio leggero", 10, 300, 45, t[28] - 440)
    a("N11", "Ritorno vapori stripper gasolio pesante", 8, 300, 45, t[39] - 440)
    a("N12", "Carica da forno H-101 (linea di trasferimento)", 42, 0, 135, FEED_Z, internal="feed")
    a("N13", "Vapore di stripping", 10, 300, 90, t[49] - 900, internal="steam")
    a("N14", "Residuo atmosferico a P-105", 16, 300, 0, BTL - HEAD_B_H, "bottom")
    a("N15", "Vent / sfiato operativo", 4, 150, 135, H_TOT, "headtop", r=1500.0)
    a("N16", "Steam-out / utenza", 3, 300, 60, BTL + 500)
    # portelli (24") lato piattaforme
    mh = [
        ("M1", t[1] + 1050, 150),
        ("M2", t[6] - 440, 150),
        ("M3", t[12] - 440, 150),
        ("M4", CT["CT1"] - 760, 150),
        ("M5", t[20] - 440, 300),
        ("M6", t[25] - 440, 300),
        ("M7", CT["CT2"] - 760, 300),
        ("M8", t[32] - 440, 300),
        ("M9", t[36] - 440, 300),
        ("M10", CT["CT3"] - 760, 300),
        ("M11", FEED_Z + 250, 300),
        ("M12", t[44] + 560, 300),
        ("M13", t[49] - 800, 300),
    ]
    for g, z, c in mh:
        a(g, "Portello d'ispezione 24\"", 24, c, 270, z, "manway")
    # strumenti
    ins = [
        ("T1", t[1] + 300, 240, "TI vapori testa"),
        ("T2", t[5] + 90, 240, "TI piatto 5"),
        ("T3", t[10] + 90, 240, "TI piatto 10"),
        ("T4", CT["CT1"] + 160, 240, "TI prelievo kerosene"),
        ("T5", t[21] + 90, 240, "TI piatto 21"),
        ("T6", CT["CT2"] + 160, 240, "TI prelievo LGO"),
        ("T7", t[33] + 90, 240, "TI piatto 33"),
        ("T8", CT["CT3"] + 160, 240, "TI prelievo HGO"),
        ("T9", t[41] + 90, 240, "TI wash"),
        ("T10", FEED_Z + 900, 240, "TI flash zone"),
        ("T11", t[46] + 90, 240, "TI stripping"),
        ("T12", BTL + 900, 240, "TI fondo"),
    ]
    ins += [
        ("P1", t[1] + 900, 300, "PT testa"),
        ("P2", CT["CT1"] + 900, 300, "PDT sez. I"),
        ("P3", CT["CT2"] + 900, 300, "PDT sez. II"),
        ("P4", CT["CT3"] + 900, 300, "PDT sez. III"),
        ("P5", FEED_Z + 900, 300, "PT flash zone"),
        ("P6", t[49] - 500, 300, "PDT stripping"),
    ]
    ins += [
        ("L1A", BTL + 400, 210, "LT/LG fondo inf."),
        ("L1B", BTL + 2900, 210, "LT/LG fondo sup."),
        ("L2A", BTL + 400, 330, "LSHH/LSLL inf."),
        ("L2B", BTL + 2900, 330, "LSHH/LSLL sup."),
    ]
    for g, z, az, s in ins:
        a(g, s, 2, 300, az, z, "instr")
    return N


NOZ = _nozzles()

# --- tubi: OD (mm); spessore bocchello adottato (mm)
PIPE_OD = {
    2: 60.3,
    3: 88.9,
    4: 114.3,
    6: 168.3,
    8: 219.1,
    10: 273.1,
    12: 323.9,
    14: 355.6,
    16: 406.4,
    18: 457.0,
    20: 508.0,
    24: 610.0,
    36: 914.0,
    42: 1067.0,
}
NOZ_T = {
    2: 8.74,
    3: 11.13,
    4: 13.49,
    6: 14.27,
    8: 15.09,
    10: 15.09,
    12: 17.48,
    16: 21.44,
    20: 20.62,
    24: 24.61,
    36: 25.4,
    42: 28.0,
}
# flange WN: OD, BC, n, foro, tf(incl. RF), H tot, RF, hub, (bullone)   B16.5 / B16.47 serie A
FLG = {
    (3, 150): (190.5, 152.4, 4, 19.1, 23.9, 69.9, 127.0, 108.0, '5/8"'),
    (4, 150): (228.6, 190.5, 8, 19.1, 23.9, 76.2, 157.2, 135.0, '5/8"'),
    (8, 150): (342.9, 298.5, 8, 22.2, 28.4, 101.6, 269.7, 246.0, '3/4"'),
    (10, 150): (406.4, 362.0, 12, 25.4, 30.2, 101.6, 323.9, 305.0, '7/8"'),
    (12, 150): (482.6, 431.8, 12, 25.4, 31.8, 114.3, 381.0, 365.0, '7/8"'),
    (20, 150): (698.5, 635.0, 20, 31.8, 42.9, 144.5, 584.2, 559.0, '1 1/8"'),
    (24, 150): (812.8, 749.3, 20, 34.9, 47.8, 152.4, 692.2, 663.0, '1 1/4"'),
    (36, 150): (1170.0, 1085.8, 32, 41.3, 90.5, 157.6, 1022.0, 933.0, '1 1/2"'),
    (2, 300): (165.1, 127.0, 8, 19.1, 22.4, 69.9, 91.9, 84.0, '5/8"'),
    (3, 300): (209.6, 168.1, 8, 22.2, 28.4, 79.2, 127.0, 117.0, '3/4"'),
    (8, 300): (381.0, 330.2, 12, 25.4, 41.1, 111.3, 269.7, 260.0, '7/8"'),
    (10, 300): (444.5, 387.4, 16, 28.6, 47.8, 117.3, 323.9, 321.0, '1"'),
    (12, 300): (520.7, 450.9, 16, 31.8, 50.8, 130.0, 381.0, 375.0, '1 1/8"'),
    (16, 300): (647.7, 571.5, 20, 34.9, 57.2, 146.1, 469.9, 483.0, '1 1/4"'),
    (20, 300): (774.7, 685.8, 24, 34.9, 63.5, 162.1, 584.2, 587.0, '1 1/4"'),
    (24, 300): (914.4, 812.8, 24, 41.3, 69.9, 168.1, 692.2, 702.0, '1 1/2"'),
}


def R_shell(z):
    """raggio interno (placcato) alla quota z"""
    if z >= CONE_Z1:
        return D1 / 2
    if z <= CONE_Z0:
        return D2 / 2
    return D2 / 2 + (z - CONE_Z0) / (CONE_Z1 - CONE_Z0) * (D1 - D2) / 2


def noz_proj(n):
    """distanza asse colonna - faccia flangia: coibente 100-120 + tiranteria"""
    e = {2: 260, 3: 260, 4: 280, 8: 320, 10: 330, 12: 350, 16: 380, 20: 400, 24: 380, 42: 450}
    return R_shell(n["z"]) + 25 + e[n["nps"]]


# --- gonna e fondazione
BASE = dict(n=36, bolt="M64", bc=6960.0, od=7220.0, id=6380.0, t=60.0, top_t=40.0, chair_h=450.0, gus=22.0)
PLAT_W = 1100.0
RING_H, RING_B = 250.0, 28.0  # anelli di irrigidimento a vuoto (piatto esterno)
AR0_H = 160.0  # anello di rinforzo AR0 all'estremita' minore del cono
STRAKE_Z0 = TTL - (H_TOT) / 3  # spoiler antivortice sul terzo superiore
STRAKE_H = 680.0
STRAKE_P = 33000.0
STRAKE_L = 1500.0
INSUL = {"I": 100.0, "II": 120.0, "III": 140.0}

if __name__ == "__main__":
    print(
        f"BTL {BTL} cono {CONE_Z0:.0f}-{CONE_Z1:.0f} feed {FEED_Z:.0f} TTL {TTL:.0f} TL-TL {TTL - BTL:.0f} H tot {H_TOT:.0f}"
    )
    print(CT)
    for n in sorted(NOZ, key=lambda n: -n["z"]):
        print(n["tag"], round(n["z"]), n["nps"], n["serv"])
