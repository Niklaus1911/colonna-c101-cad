"""Render di controllo (VTK offscreen) dalle mesh del viewer: python src/anteprima.py cartella"""

import json, base64, sys, numpy as np, pyvista as pv
import percorsi

V = percorsi.VIEWER_DATI
geo = json.load(open(V / "geometrie.json"))
parti = json.load(open(V / "parti.json"))
dst = sys.argv[1]


def m(g, z):
    P = np.frombuffer(base64.b64decode(g["p"]), "<u2").reshape(-1, 3) / 65535 * g["sc"] + g["lo"]
    F = np.frombuffer(base64.b64decode(g["i"]), "<u2" if g["w"] == 2 else "<u4").reshape(-1, 3)
    return pv.PolyData(P + [0, 0, z], np.c_[np.full(len(F), 3), F].ravel().astype(np.int64))


M = [(x, m(geo[x["s"]], x["z"])) for x in parti]


def scena(nome, skip, clip, cam, size, ps=None):
    pl = pv.Plotter(off_screen=True, window_size=size)
    pl.set_background("#eef1f3")
    for x, q in M:
        if x["g"] in skip:
            continue
        q_ = q.clip("y", origin=(0, 0, 0), invert=False) if x["g"] in clip else q
        if q_.n_cells:
            pl.add_mesh(q_, color=x["c"], smooth_shading=False, specular=0.2)
    pl.camera_position = cam
    pl.enable_parallel_projection()
    if ps:
        pl.camera.parallel_scale = ps
    pl.screenshot(f"{dst}/{nome}.png")
    pl.close()


cl = {0, 1, 2, 3, 16}
scena("esterno", {18}, set(), [(-90000, -60000, 60000), (0, 0, 29000), (0, 0, 1)], (900, 1700), 33000)
scena("sezione", {13, 14, 16, 17, 18}, cl, [(20000, -100000, 45000), (0, 0, 29000), (0, 0, 1)], (900, 1700), 32000)
scena("flash", {13, 14, 16, 17, 18}, cl, [(20000, -60000, 40000), (0, 0, 20500), (0, 0, 1)], (1300, 1300), 7500)
scena("fondo", {13, 14, 16, 17, 18}, cl, [(20000, -60000, 30000), (0, 0, 7000), (0, 0, 1)], (1300, 1300), 7800)
scena("testa", {18}, {0, 1, 2}, [(-40000, -60000, 80000), (0, 0, 56000), (0, 0, 1)], (1300, 1300), 8000)
