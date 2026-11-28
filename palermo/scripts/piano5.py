# -*- coding: utf-8 -*-
"""Piano del volo su Palermo 5 (drone lineare) nel sistema di riferimento REALE ricavato da OpenStreetMap.
Origine a Porta Nuova; asse a = lungo il Cassaro verso il mare, asse l = di lato (positivo verso nord).
Fonti: OpenStreetMap (Overpass API, dati del giugno 2026): Cattedrale (way 49750033), Palazzo dei Normanni
(relation 395010), Corso Vittorio Emanuele, Porta Nuova (way 815701117), Piazza della Vittoria (way 740441917),
La Cala (way 518509264); quote EU-DEM 25 m (Copernicus) tramite OpenTopoData, confrontate con SRTM 30 m."""
import math
import numpy as np

OSM = None          # cartella con i file .npy (impostata da chi importa)
ANG_CASSARO = 27.1  # gradi da est (verso nord) della direzione Porta Nuova -> mare
U = np.array([math.cos(math.radians(ANG_CASSARO)), math.sin(math.radians(ANG_CASSARO))])
N = np.array([-U[1], U[0]])
PN = np.array([-237.8, -228.3])        # Porta Nuova nel piano locale (metri da 38.1142 N, 13.3554 E)

# profilo delle quote lungo il Cassaro (EU-DEM 25 m), in metri sul mare
PROF_A = [-300, 0, 300, 700, 1000, 1300, 1600, 1800, 1850]
PROF_Z = [40.0, 39.8, 38.6, 31.6, 26.4, 17.9, 13.3, 6.0, 2.0]
PAL_C = (-3.0, -115.0)                 # Palazzo dei Normanni in coordinate (a, l)
PAL_Z = 46.4                           # quota del Palazzo (EU-DEM; SRTM 57 m)
CATT_C = (372.0, 84.0)                 # Cattedrale
CATT_Z = 37.4
PV_C = (215.0, -85.0)                  # Piazza della Vittoria
CALA_C = (1690.0, 166.0)


def al2xy(a, l):
    return PN + np.outer(np.atleast_1d(a), U) + np.outer(np.atleast_1d(l), N)


def xy2al(x, y):
    d = np.stack([np.atleast_1d(x), np.atleast_1d(y)], -1) - PN
    return d @ U, d @ N


def quota(a, l):
    """terreno: pendio dal mare verso ovest lungo il Cassaro e rialzo del Palazzo (paleopoli)"""
    a = np.asarray(a, float); l = np.asarray(l, float)
    z = np.interp(a, PROF_A, PROF_Z)
    base_pal = np.interp(PAL_C[0], PROF_A, PROF_Z)
    r2 = ((a - PAL_C[0]) / 150.0) ** 2 + ((l - PAL_C[1]) / 130.0) ** 2
    z = z + (PAL_Z - base_pal) * np.clip(1.25 - r2, 0, 1) ** 0.6     # rialzo con sommità piatta
    return np.where(a > 1850, -0.5, z)


# ------------------------------------------------------------------ traiettoria del drone
BAT = 4 * 60.0 / 108.1
BATTUTE = 7
A0, L0 = 2150.0, 140.0                 # sul mare, a est di Porta Felice, a nord dell'asse: la Cala è in campo
A1, L1 = 372.0, 0.0                    # all'altezza della Cattedrale
Z_VOLO = 112.0                         # quota costante sul mare (metri)
CURVA = 520.0                          # metri finali in cui il volo curva dolcemente verso il Palazzo
PITCH = math.radians(-10.0)            # inclinazione fissa dello sguardo verso il basso
LENS = 38.0
V0 = 80.0


def _v(TT, T, vc):
    from math import pi
    def ss(x):
        x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
    v = V0 + (vc - V0) * ss((TT - 1.0) / 2.5)
    return v * (1 - ss((TT - (T - 7.0)) / 5.0) * 0.995)


def ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def percorso(n=4000):
    """percorso in (a, l): retta dal mare fino all'inizio della curva, poi una sola curva dolce che punta al Palazzo"""
    # direzione della retta iniziale
    th0 = math.atan2(L1 - L0, A1 - A0)                  # circa 180 gradi (verso ovest lungo il Cassaro)
    Ltot_dritto = math.hypot(A1 - A0, L1 - L0)
    # angolo finale: dalla fine del percorso verso il Palazzo (si itera perché la fine dipende dalla curva)
    th1 = math.atan2(PAL_C[1] - L1, PAL_C[0] - A1)
    for _ in range(6):
        s = np.linspace(0, Ltot_dritto, n)
        th = th0 + ((th1 - th0 + math.pi) % (2 * math.pi) - math.pi) * ss((s - (Ltot_dritto - CURVA)) / CURVA)
        da = np.cos(th) * np.gradient(s); dl = np.sin(th) * np.gradient(s)
        a = A0 + np.cumsum(da) - da[0]; l = L0 + np.cumsum(dl) - dl[0]
        th1 = math.atan2(PAL_C[1] - l[-1], PAL_C[0] - a[-1])
    return s, a, l, th


def traiettoria(fps=30):
    T = BATTUTE * BAT
    nf = int(round(T * fps)); TT = np.arange(nf) / fps
    s_g, a_g, l_g, th_g = percorso()
    Ltot = s_g[-1]
    lo, hi = 20.0, 800.0
    for _ in range(60):
        vc = (lo + hi) / 2
        v = _v(TT, T, vc); L = np.sum((v[1:] + v[:-1]) / 2 / fps)
        lo, hi = (vc, hi) if L < Ltot else (lo, vc)
    v = _v(TT, T, vc)
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)]); s *= Ltot / s[-1]
    a = np.interp(s, s_g, a_g); l = np.interp(s, s_g, l_g); th = np.interp(s, s_g, th_g)
    xy = al2xy(a, l)
    z = np.full(nf, Z_VOLO)
    # direzione dello sguardo = direzione di volo (nel piano reale) + inclinazione fissa
    head = th + math.radians(ANG_CASSARO)              # da asse (a, l) a coordinate est/nord
    fw = np.stack([np.cos(PITCH) * np.cos(head), np.cos(PITCH) * np.sin(head), np.full(nf, np.sin(PITCH))], 1)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    vel = np.gradient(pos, axis=0) * fps
    speed = np.linalg.norm(vel, axis=1)
    return dict(nf=nf, T=TT, a=a, l=l, pos=pos, fw=fw, head=head, speed=speed, vc=vc, L=Ltot,
                lens=np.full(nf, LENS), roll=np.zeros(nf), dur=T,
                rot_tot=math.degrees(th[-1] - th[0]), ground=quota(a, l))


def in_quadro(tr, f, p, sensor=36.0, aspect=16 / 9):
    c = tr['pos'][f]; fw = tr['fw'][f]
    up = np.array([0, 0, 1.0]); rt = np.cross(fw, up); rt /= np.linalg.norm(rt); u = np.cross(rt, fw)
    d = np.array(p) - c; z = d @ fw
    if z <= 0:
        return None
    hx = (sensor / 2) / tr['lens'][f]; hy = hx / aspect
    return (d @ rt) / z / hx, (d @ u) / z / hy, float(np.linalg.norm(d))


if __name__ == '__main__':
    tr = traiettoria()
    print('durata %.2f s (%d battute), %d fotogrammi, percorso %.0f m, crociera %.0f m/s, curva finale %.1f gradi' % (
        tr['dur'], BATTUTE, tr['nf'], tr['L'], tr['vc'], tr['rot_tot']))
    print('quota del terreno sotto la camera: da %.0f a %.0f m; altezza sul terreno alla fine %.0f m' % (
        tr['ground'].min(), tr['ground'].max(), Z_VOLO - tr['ground'][-1]))
    pts = {'Cala': (*al2xy(*CALA_C)[0], 2.0), 'Cattedrale': (*al2xy(*CATT_C)[0], CATT_Z + 12),
           'Palazzo': (*al2xy(*PAL_C)[0], PAL_Z + 10)}
    for f in range(0, tr['nf'], 30):
        s = 't=%4.1f a=%5.0f l=%4.0f v=%4.0f | ' % (f / 30, tr['a'][f], tr['l'][f], tr['speed'][f])
        for k, p in pts.items():
            q = in_quadro(tr, f, p)
            if q and abs(q[0]) < 1 and abs(q[1]) < 1:
                s += '%s(%.2f,%.2f,%.0fm) ' % (k, q[0], q[1], q[2])
        print(s)
