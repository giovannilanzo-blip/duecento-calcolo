# -*- coding: utf-8 -*-
"""Piano del volo su Palermo 6 (drone): dal mare lungo il Cassaro, salita sulla Cattedrale tenuta a destra con il Palazzo dei
Normanni sullo sfondo, sorpasso con la Cattedrale sempre inquadrata a destra, poi una sola rotazione dolce verso il Palazzo.
Geografia e quote reali di piano5.py (OpenStreetMap, EU-DEM)."""
import math
import numpy as np
import piano5 as P

BAT = P.BAT
BATTUTE = 10
A0, L0 = 1980.0, 140.0           # sul mare, poco oltre Porta Felice, a nord dell'asse: la Cala è in campo
A1, L1 = 240.0, -45.0            # fine: oltre la Cattedrale, a sud del Cassaro, davanti al Palazzo
VC, VS = 150.0, 72.0             # crociera sul Cassaro e velocità durante il passaggio accanto alla Cattedrale
DEC = 10.0                       # decelerazione finale (m/s2)
LENS = 35.0
CATT = (P.CATT_C[0], P.CATT_C[1], P.CATT_Z + 14.0)
PAL = (P.PAL_C[0], P.PAL_C[1], P.PAL_Z + 10.0)


def ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _profilo(vc):
    a = np.linspace(A0, A1, 8000)
    v = np.full(a.shape, vc)
    v = np.minimum(v, 80.0 + (vc - 80.0) * ss((A0 - a) / 250.0))
    v = np.minimum(v, VS + (vc - VS) * ss((a - 620.0) / 260.0))
    v = np.minimum(v, np.maximum(1.0, np.sqrt(2 * DEC * (a - A1))))
    t = np.concatenate([[0], np.cumsum(np.abs(np.diff(a)) / ((v[1:] + v[:-1]) / 2))])
    return a, v, t


def traiettoria(fps=30):
    T = BATTUTE * BAT
    nf = int(round(T * fps)); TT = np.arange(nf) / fps
    lo, hi = 60.0, 400.0                    # crociera regolata perché il moto finisca 2 s prima della fine
    for _ in range(50):
        vc = (lo + hi) / 2
        a, v, t = _profilo(vc)
        lo, hi = (vc, hi) if t[-1] > T - 2.0 else (lo, vc)
    a_g, v_g, t_g = _profilo(vc)
    a = np.interp(TT, t_g, a_g)
    u = (A0 - a) / (A0 - A1)
    l = L0 + (L1 - L0) * u                  # retta unica dal mare alla fine
    xy = P.al2xy(a, l)
    z = 112.0 + 38.0 * ss((900.0 - a) / 350.0)        # sale da 112 a 150 m avvicinandosi alla Cattedrale
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    head = math.atan2(l[-1] - l[0], a[-1] - a[0])   # direzione del moto nel riferimento (a, l)
    def ang(q):
        d = np.stack([q[0] - a, q[1] - l], 1)
        return np.arctan2(d[:, 1], d[:, 0])
    def pit(q):
        da = np.hypot(q[0] - a, q[1] - l)
        return np.arctan2(q[2] - z, da)
    def wrap(x):
        return (x + np.pi) % (2 * np.pi) - np.pi
    halfh = math.atan(18.0 / LENS)
    # fase A: avanti; fase B: Cattedrale a destra (un poco a destra del centro); fase C: verso il Palazzo
    off_c = wrap(ang(CATT) - head) + 0.42 * halfh          # la Cattedrale resta nel terzo destro del quadro
    off_c = np.clip(off_c, -math.radians(90), math.radians(90))
    off_p = wrap(ang(PAL) - head)
    tB = TT[np.argmin(np.abs(a - 900.0))]                  # inizio dell'inquadratura sulla Cattedrale
    # inizio della rotazione verso il Palazzo: quando la Cattedrale è a circa 80 gradi dal moto
    iC = int(np.argmax(np.abs(wrap(ang(CATT) - head)) > math.radians(80)))
    tC = TT[iC]
    wB = ss((TT - tB) / 2.0)
    wC = ss((TT - tC) / 3.8)
    off = off_c * wB
    off = off + (off_p - off) * wC
    yaw_al = head + off
    pitch = np.full(nf, math.radians(-10.0))
    pitch = pitch + (np.clip(pit(CATT), math.radians(-40), math.radians(-6)) - pitch) * wB
    pitch = pitch + (np.clip(pit(PAL), math.radians(-28), math.radians(-6)) - pitch) * wC
    # smussatura leggera, nessuna oscillazione
    def gs(x, s):
        n = int(3 * s); k = np.arange(-n, n + 1); g = np.exp(-0.5 * (k / s) ** 2); g /= g.sum()
        xp = np.concatenate([np.full(n, x[0]), x, np.full(n, x[-1])]); return np.convolve(xp, g, 'valid')
    yaw_al = gs(np.unwrap(yaw_al), 6.0); pitch = gs(pitch, 6.0)
    yaw = yaw_al + math.radians(P.ANG_CASSARO)
    fw = np.stack([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), np.sin(pitch)], 1)
    vel = np.gradient(pos, axis=0) * fps
    speed = np.linalg.norm(vel, axis=1)
    rel = np.degrees(np.abs(wrap(yaw_al - head)))
    return dict(nf=nf, T=TT, a=a, l=l, pos=pos, fw=fw, speed=speed, vc=vc, dur=T, lens=np.full(nf, LENS),
                rel=rel, yaw_al=yaw_al, head=head, tB=tB, tC=tC, ground=P.quota(a, l))


if __name__ == '__main__':
    tr = traiettoria()
    rr = np.degrees(np.abs(np.diff(tr['yaw_al']))) * 30
    print('durata %.2f s (%d battute), crociera %.0f m/s, angolo sguardo-moto max %.0f gradi, rotazione max %.0f gradi/s; Cattedrale da %.1f s, verso il Palazzo da %.1f s' % (
        tr['dur'], BATTUTE, tr['vc'], tr['rel'].max(), rr.max(), tr['tB'], tr['tC']))
    pts = {'Cala': (*P.al2xy(1690, 166)[0], 2.0), 'Catt': (*P.al2xy(CATT[0], CATT[1])[0], CATT[2]), 'Pal': (*P.al2xy(PAL[0], PAL[1])[0], PAL[2])}
    tr2 = dict(tr); tr2['pos'] = tr['pos']
    for f in range(0, tr['nf'], 30):
        s = 't=%4.1f a=%5.0f l=%4.0f z=%4.0f v=%4.0f rel=%3.0f | ' % (f / 30, tr['a'][f], tr['l'][f], tr['pos'][f, 2], tr['speed'][f], tr['rel'][f])
        for k, p in pts.items():
            q = P.in_quadro(tr2, f, p)
            if q and abs(q[0]) < 1 and abs(q[1]) < 1:
                s += '%s(%.2f,%.2f,%.0fm) ' % (k, q[0], q[1], q[2])
        print(s)
