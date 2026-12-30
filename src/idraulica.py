"""C-101 - Verifica idraulica dei 49 piatti a valvole (2 passaggi) e dei piatti a camini.
Flooding: correlazione di Fair (forma analitica Lygeros-Magoulas) e capacita' tipo Glitsch 4900.
"""

import json, math
import numpy as np
import parametri as p
from percorsi import DATI as OUT


def seg(D, w):
    R = D / 2
    th = 2 * math.acos(1 - w / R)
    return R * R / 2 * (th - math.sin(th)), 2 * math.sqrt(w * (2 * R - w))  # area, corda


def geom(n):
    D = p.tray_D(n) / 1000
    s = p.tray_set(n)
    ws, wc = s["ws"] / 1000, s["wc"] / 1000
    AT = math.pi * D * D / 4
    As, Lw = seg(D, ws)
    Ac = wc * D * 0.995
    side = p.tray_kind(n) == "S"
    Ad = 2 * As if side else Ac
    lw = 2 * Lw if side else 2 * D * 0.99
    if 40 <= n <= 43:
        lw *= 0.5  # stramazzo a palizzata (50% chiuso) in wash
    fpl = (D - 2 * ws - wc) / 2
    Aa = AT - 2 * As - Ac - math.pi * D * 0.05 * 0.6  # al netto di downcomer, zone di ricezione, bordo anello
    nv = p.N_VALVOLE[1 if n <= 15 else 2 if n <= 43 else 3]  # conteggio reale dei fori (dettagli.py)
    return dict(
        D=D,
        AT=AT,
        Ad=Ad,
        As=2 * As,
        Ac=Ac,
        lw=lw,
        fpl=fpl,
        Aa=Aa,
        nv=nv,
        Ah=nv * math.pi * (p.VALV_HOLE / 1000) ** 2 / 4,
        gap=s["gap"] / 1000,
        tipo="laterale" if side else "centrale",
    )


def carichi(pr):
    """carichi per piatto reale, interpolati fra gli stadi teorici della sezione"""
    out = {}
    for s in pr["sezioni"]:
        if s["a"] < s["da"]:
            continue
        st = [x for x in pr["stadi"] if s["stadi"][0] <= x["stadio"] <= s["stadi"][1]]
        nr = s["a"] - s["da"] + 1
        for i in range(nr):
            u = (i + 0.5) / nr * len(st) - 0.5
            g = lambda k: float(np.interp(u, range(len(st)), [x[k] for x in st]))
            out[s["da"] + i] = dict(
                sezione=s["nome"], **{k: g(k) for k in ("T", "P", "V_kgh", "L_kgh", "rhoV", "rhoL", "V_m3s", "L_m3h")}
            )
    return out


def sigma(T):
    return max(20 - 0.055 * (T - 100), 5.0)  # mN/m, idrocarburi: stima


SF = 0.90  # fattore di sistema (schiuma moderata), piatti PA 0.85


def verifica(n, c):
    g = geom(n)
    z = sorted(p.TRAY.values())
    ts = None
    above = [v for v in list(p.TRAY.values()) + list(p.CT.values()) if v > p.TRAY[n]]
    ts = (min(above) - p.TRAY[n]) / 1000 if above else 0.61
    tsd = min(ts, 0.61)
    Q, L, rv, rl = c["V_m3s"], c["L_m3h"] / 3600, c["rhoV"], c["rhoL"]
    An = g["AT"] - g["Ad"]
    flv = (L * rl) / (Q * rv) * math.sqrt(rv / rl)
    sg = sigma(c["T"])
    csb = 0.0105 + 8.127e-4 * (tsd * 1000) ** 0.755 * math.exp(-1.463 * flv**0.842)  # m/s
    sf = 0.85 if "PA" in c["sezione"] else SF
    uf = csb * (sg / 20) ** 0.2 * math.sqrt((rl - rv) / rv) * sf
    fair = Q / An / uf
    # Glitsch: unita' imperiali
    vload = Q * 35.3147 * math.sqrt(rv / (rl - rv))
    gpm = L * 15850.3
    caf0 = min(0.43, 0.41 + 0.02 * min(rv / 16.02 / 0.5, 1))
    caf = caf0 * sf
    gl = (vload + gpm * (g["fpl"] * 39.37) / 13000) / (g["Aa"] * 10.7639 * caf)
    # perdita di carico (mm liq.)
    vh = Q / g["Ah"]
    Vh = vh * 3.28084
    dp1 = 1.35 * (0.060) * 7750 / rl + 0.20 * Vh**2 * rv / rl  # valvole parz. aperte (in)
    dp2 = 0.92 * Vh**2 * rv / rl  # tutte aperte (in)
    dry = max(dp1, dp2) * 25.4
    aperte = dp2 >= dp1
    how = 664 * (L / g["lw"]) ** (2 / 3)
    Fs = Q / g["Aa"] * math.sqrt(rv)
    beta = max(0.55, 1 - 0.30 * min(Fs / 1.5, 1.5) ** 0.5)
    hl = beta * (p.WEIR + how)
    ht = dry + hl
    # riempimento downcomer
    Aap = g["lw"] * g["gap"]
    hud = 165.2 * (L / Aap) ** 2
    hdc = ht + p.WEIR + how + hud
    foam = 0.55
    back = hdc / foam / (tsd * 1000 + p.WEIR) * 100
    ud = L / g["Ad"]
    tr = g["Ad"] * hdc / 1000 / L
    return dict(
        piatto=n,
        EL=p.TRAY[n],
        sezione=c["sezione"],
        T=c["T"],
        P=c["P"],
        tipo=g["tipo"],
        D=g["D"],
        spaziatura=ts * 1000,
        V_m3s=Q,
        L_m3h=c["L_m3h"],
        rhoV=rv,
        rhoL=rl,
        valvole=g["nv"],
        area_attiva=g["Aa"],
        foro_pct=100 * g["Ah"] / g["Aa"],
        FLV=flv,
        Fs=Fs,
        flood_fair=100 * fair,
        flood_glitsch=100 * gl,
        dp_mbar=ht / 1000 * rl * 9.81 / 100,
        dry_mm=dry,
        clear_mm=hl,
        valvole_aperte=bool(aperte),
        carico_stramazzo=c["L_m3h"] / g["lw"],
        backup_pct=back,
        u_dc=ud,
        tau_dc=tr,
        lw=g["lw"],
        fpl=g["fpl"],
        Ad=g["Ad"],
    )


def camini():
    pr = json.load(open(OUT / "processo.json"))
    out = []
    # sotto PA k: vapore dallo stadio sotto il prelievo; liquido totale = PA + prelievo + riflusso interno
    for ct, k, sez in (("CT1", "kero", "PA Kero"), ("CT2", "lgo", "PA LGO"), ("CT3", "hgo", "PA HGO")):
        s = [x for x in pr["sezioni"] if x["nome"] == sez][0]["stadi"][1]
        v, l = pr["stadi"][s], pr["stadi"][s - 1]
        D = p.D1 / 1000
        n, d = CAM["n"], CAM["d"] / 1000
        A = n * math.pi * d * d / 4
        u = v["V_m3s"] / A
        out.append(
            dict(
                tag=ct,
                V_m3s=v["V_m3s"],
                rhoV=v["rhoV"],
                area_camini=A,
                area_pct=100 * A / (math.pi * D * D / 4),
                u=u,
                dp_mbar=2.6 * v["rhoV"] * u * u / 2 / 100,
                prelievo_m3h=pr["pumparound"][k]["m3hT"] + pr["pumparound"][k]["prelievo_stripper_kgh"] / l["rhoL"],
            )
        )
    return out


CAM = dict(n=30, d=450.0, h=650.0, hat=640.0, hat_gap=250.0)


def main():
    pr = json.load(open(OUT / "processo.json"))
    c = carichi(pr)
    r = [verifica(n, c[n]) for n in sorted(c)]
    ris = dict(piatti=r, camini=camini(), dp_tot_mbar=sum(x["dp_mbar"] for x in r if x["piatto"] <= 43))
    tb = pr["prodotti"]["residuo"]
    ris["fondo"] = dict(t_ritenzione_min=math.pi * 3.6**2 / 4 * (2.9 - 0.4) / (tb["m3hT"] / 60), livello_mm=2500)
    # bocchelli
    b = []
    P = pr["prodotti"]
    q = pr["pumparound"]

    def nz(tag, w, rho):
        N = next(x for x in p.NOZ if x["tag"] == tag)
        id_ = (p.PIPE_OD[N["nps"]] - 2 * p.NOZ_T[N["nps"]]) / 1000
        A = math.pi * id_**2 / 4
        u = w / rho / 3600 / A
        b.append(dict(tag=tag, nps=N["nps"], servizio=N["serv"], kgh=w, rho=rho, u=u, rhov2=rho * u * u))

    t = pr["testa"]
    nz("N1", t["vapore_kgh"], t["rho"])
    nz("N2", t["riflusso_kgh"], 700.0)
    for tin, tout, k in (("N3", "N4", "kero"), ("N5", "N6", "lgo"), ("N7", "N8", "hgo")):
        nz(tin, q[k]["kgh"], q[k]["rhoIn"])
        nz(tout, q[k]["kgh"] + q[k]["prelievo_stripper_kgh"], q[k]["rho"])
    for tag, k in (("N9", "kero"), ("N10", "lgo"), ("N11", "hgo")):
        s = next(x for x in pr["stadi"] if x["sezione"] == "Stripper " + k)
        nz(tag, s["V_kgh"], s["rhoV"])
    f = pr["carica"]
    tot = f["vap_kgh"] + f["liq_kgh"]
    nz("N12", tot, tot / (f["vap_kgh"] / f["rho_v"] + f["liq_kgh"] / f["rho_l"]))
    nz("N13", pr["base"]["vapor_steam"]["fondo"], 4.5e5 * 18.015 / 8314.46 / 613.15)
    nz("N14", tb["kgh"], tb["rhoT"])
    ris["bocchelli"] = b
    json.dump(ris, open(OUT / "idraulica.json", "w"), indent=1, ensure_ascii=False)
    return ris


if __name__ == "__main__":
    r = main()
    print(" n  sez        T   V m3/s L m3/h  nv  FLV  Fair Glit dp  weir  back  udc  tau open Fs")
    for x in r["piatti"]:
        print(
            f"{x['piatto']:2d} {x['sezione']:10s} {x['T']:4.0f} {x['V_m3s']:5.1f} {x['L_m3h']:6.0f} {x['valvole']:5d} {x['FLV']:.3f} {x['flood_fair']:4.0f} {x['flood_glitsch']:4.0f} {x['dp_mbar']:4.1f} {x['carico_stramazzo']:5.0f} {x['backup_pct']:4.0f} {x['u_dc']:.3f} {x['tau_dc']:4.1f} {x['valvole_aperte']} {x['Fs']:.2f}"
        )
    print(r["dp_tot_mbar"], r["fondo"])
    print(*r["camini"], sep="\n")
    for b in r["bocchelli"]:
        print(b["tag"], b["nps"], f"u={b['u']:.2f} rv2={b['rhov2']:.0f} {b['servizio']}")
