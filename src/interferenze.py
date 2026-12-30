"""Controllo interferenze solido-solido (volume comune > 20 cm3) su tutto il modello.
python src/interferenze.py            -> costruisce il modello, lancia N processi indipendenti, unisce i risultati
Coppie equivalenti (stesse forme condivise, stesso dz) sono calcolate una sola volta."""

import json, sys, os, itertools, subprocess, pickle, time
from percorsi import DATI as OUT
from percorsi import CACHE

SKIP = {"Coibente e ignifugo", "Fondazione (esclusa)"}
SOGLIA = 2e4
MEMO = CACHE / "memo.json"
N = 6


def costruisci():
    import cad

    CACHE.mkdir(parents=True, exist_ok=True)
    it = cad.modello()
    pickle.dump(it, open(CACHE / "modello.pkl", "wb"))
    return it


def coppie(it):
    bb = {}
    for x in it:
        if x["key"] not in bb:
            b = x["shape"].bounding_box()
            bb[x["key"]] = (b.min.X, b.min.Y, b.min.Z, b.max.X, b.max.Y, b.max.Z)
    B = [(*bb[x["key"]][:2], bb[x["key"]][2] + x["z"], *bb[x["key"]][3:5], bb[x["key"]][5] + x["z"]) for x in it]
    out = {}
    tot = 0
    for i, j in itertools.combinations(range(len(it)), 2):
        if it[i]["group"] in SKIP or it[j]["group"] in SKIP or {it[i]["tag"], it[j]["tag"]} == {"N1"}:
            continue
        if all(B[i][k] < B[j][k + 3] - 1 and B[j][k] < B[i][k + 3] - 1 for k in range(3)):
            tot += 1
            out.setdefault((it[i]["key"], it[j]["key"], round(it[j]["z"] - it[i]["z"], 1)), (i, j))
    return tot, list(out.values())


def shard(k):
    from build123d import Pos

    it = pickle.load(open(CACHE / "modello.pkl", "rb"))
    tot, P = coppie(it)
    r = []
    noti = json.load(open(MEMO)) if MEMO.exists() else {}
    nuovi = {}
    imp = {}

    def h(x):  # impronta geometrica: volume, area, baricentro -> riuso risultati se le due forme non sono cambiate
        if x["key"] not in imp:
            c = x["shape"].center()
            imp[x["key"]] = f"{x['shape'].volume:.0f}/{x['shape'].area:.0f}/{c.X:.2f},{c.Y:.2f},{c.Z:.2f}"
        return imp[x["key"]]

    for i, j in P[k::N]:
        kk = f"{h(it[i])}|{h(it[j])}|{it[j]['z'] - it[i]['z']:.1f}"
        if kk in noti:
            v = nuovi[kk] = noti[kk]
            if v > SOGLIA or v < 0:
                r.append((it[i]["name"], it[j]["name"], v / 1000))
            continue
        try:
            c = it[i]["shape"] & (Pos(0, 0, it[j]["z"] - it[i]["z"]) * it[j]["shape"])
            v = 0.0 if c is None else sum(x.volume for x in c) if isinstance(c, (list, tuple)) else c.volume
        except Exception as e:
            v = -1.0
        nuovi[kk] = v
        if v > SOGLIA or v < 0:
            r.append((it[i]["name"], it[j]["name"], v / 1000))
    json.dump(dict(tot=tot, uniche=len(P), r=r, memo=nuovi), open(CACHE / f"clash{k}.json", "w"))


def main():
    costruisci()
    env = dict(os.environ, OMP_NUM_THREADS="1")
    ps = [subprocess.Popen([sys.executable, __file__, str(k)], env=env) for k in range(N)]
    rc = [q.wait() for q in ps]
    assert not any(rc), rc
    R = [json.load(open(CACHE / f"clash{k}.json")) for k in range(N)]
    bad = sorted(sum((x["r"] for x in R), []), key=lambda q: -abs(q[2]))
    m = {}
    [m.update(x["memo"]) for x in R]
    json.dump(m, open(MEMO, "w"))
    json.dump(
        dict(coppie=R[0]["tot"], coppie_uniche=R[0]["uniche"], soglia_cm3=SOGLIA / 1000, interferenze=bad),
        open(OUT / "interferenze.json", "w"),
        indent=1,
        ensure_ascii=False,
    )
    for b in bad[:60]:
        print(f"{b[2]:9.0f} cm3  {b[0]}  <->  {b[1]}")
    print("coppie", R[0]["tot"], "uniche", R[0]["uniche"], "interferenze:", len(bad))


if __name__ == "__main__":
    shard(int(sys.argv[1])) if len(sys.argv) > 1 else main()
