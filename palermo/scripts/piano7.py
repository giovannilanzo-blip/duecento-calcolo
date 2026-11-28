# -*- coding: utf-8 -*-
"""Piano del volo su Palermo 7 (drone): dal mare lungo il Cassaro, passaggio sul lato NORD della Cattedrale (Cattedrale a sinistra),
una sola curva dolce a sinistra dietro la testata occidentale e arrivo verso il Palazzo dei Normanni.
Geografia e quote reali di piano5.py (OpenStreetMap, EU-DEM). Lo sguardo segue la direzione di volo con un piccolo anticipo."""
import math
import numpy as np
import piano5 as P

BAT = P.BAT
A0, L0 = 1980.0, 140.0           # sul mare, poco oltre Porta Felice: la Cala è in campo
LPASS = 175.0                    # passaggio a nord della Cattedrale (centro l = 84, lato nord circa l = 107)
A_CURVA, L_CURVA = 330.0, 210.0  # la curva comincia oltre la testata occidentale e dura 210 m
D_FINE = 285.0                   # distanza finale dal Palazzo
VC, VS = 140.0, 68.0
DEC = 9.0
LENS = 35.0
PAL = (P.PAL_C[0], -80.0, P.PAL_Z + 10.0)      # nucleo normanno del Palazzo (Torre Pisana), a nord del complesso di 217 m
CATT = (P.CATT_C[0], P.CATT_C[1], P.CATT_Z + 14.0)


def ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def percorso(ds=1.0):
    """retta dal mare fino a nord della Cattedrale, poi curva dolce a sinistra che punta al Palazzo, poi retta finale"""
    th0 = math.atan2(LPASS - L0, P.CATT_C[0] - A0)
    s_curva = math.hypot(A_CURVA - A0, (L0 + (LPASS - L0) * (A0 - A_CURVA) / (A0 - P.CATT_C[0])) - L0)
    th1 = th0 + math.radians(45)
    for _ in range(8):
        s = np.arange(0, 4000, ds)
        th = th0 + (th1 - th0) * ss((s - s_curva) / L_CURVA)
        a = A0 + np.concatenate([[0], np.cumsum(np.cos(th[:-1]) * ds)])
        l = L0 + np.concatenate([[0], np.cumsum(np.sin(th[:-1]) * ds)])
        ie = int(s_curva + L_CURVA)
        th1 = math.atan2(PAL[1] - l[ie], PAL[0] - a[ie])       # dopo la curva si punta il Palazzo
        th1 = th0 + (th1 - th0) % (2 * math.pi)                 # curva a sinistra (angolo crescente)
    dist = np.hypot(a - PAL[0], l - PAL[1])
    iend = int(np.argmax((np.arange(len(s)) > s_curva + L_CURVA) & (dist < D_FINE)))
    return s[:iend + 1], a[:iend + 1], l[:iend + 1], th[:iend + 1], s_curva


def _tempo(vc, s, a, s_curva):
    v = np.full(s.shape, vc)
    v = np.minimum(v, 80.0 + (vc - 80.0) * ss(s / 250.0))
    v = np.minimum(v, VS + (vc - VS) * ss((a - 520.0) / 300.0))
    v = np.minimum(v, np.maximum(1.0, np.sqrt(2 * DEC * (s[-1] - s))))
    t = np.concatenate([[0], np.cumsum(np.diff(s) / ((v[1:] + v[:-1]) / 2))])
    return v, t


def traiettoria(fps=30, battute=None):
    s, a, l, th, s_curva = percorso()
    v, t = _tempo(VC, s, a, s_curva)
    tmov = t[-1]
    nb = battute or int(math.ceil((tmov + 2.0) / BAT))
    T = nb * BAT
    nf = int(round(T * fps)); TT = np.arange(nf) / fps
    sc = tmov / (T - 2.0)                    # il moto finisce 2 s prima della fine
    ss_t = np.interp(TT * sc, t, s)
    aa = np.interp(ss_t, s, a); ll = np.interp(ss_t, s, l); hh = np.interp(ss_t, s, th)
    # sguardo: direzione di volo 40 m più avanti (leggero anticipo nella curva)
    hh_look = np.interp(np.minimum(ss_t + 40.0, s[-1]), s, th)
    xy = P.al2xy(aa, ll)
    z = 112.0 + 14.0 * ss((900.0 - aa) / 400.0)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    dpal = np.hypot(PAL[0] - aa, PAL[1] - ll)
    pit_pal = np.arctan2(PAL[2] - z, dpal)
    w = ss((ss_t - (s_curva + 0.3 * L_CURVA)) / (0.9 * L_CURVA))
    pitch = math.radians(-10.0) + (np.clip(pit_pal, math.radians(-20), math.radians(-6)) - math.radians(-10.0)) * w
    # durante il passaggio sul lato nord lo sguardo anticipa un poco verso sinistra e verso il basso: la Cattedrale resta in campo
    bump = ss((700.0 - aa) / 160.0) * (1 - ss((330.0 - aa) / 120.0))
    hh_look = hh_look + math.radians(30.0) * bump
    pitch = pitch + math.radians(-12.0) * bump
    yaw = hh_look + math.radians(P.ANG_CASSARO)
    fw = np.stack([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), np.sin(pitch)], 1)
    vel = np.gradient(pos, axis=0) * fps
    speed = np.linalg.norm(vel, axis=1)
    rel = np.degrees(np.abs((hh_look - hh + np.pi) % (2 * np.pi) - np.pi))
    return dict(nf=nf, T=TT, a=aa, l=ll, pos=pos, fw=fw, speed=speed, vc=VC / sc, vs=VS / sc, dur=T, battute=nb,
                lens=np.full(nf, LENS), rel=rel, curva=math.degrees(th[-1] - th[0]), s_curva=s_curva, L=s[-1], tmov=tmov)


if __name__ == '__main__':
    tr = traiettoria()
    rr = np.degrees(np.abs(np.diff(np.unwrap(np.arctan2(tr['fw'][:, 1], tr['fw'][:, 0]))))) * 30
    print('durata %.2f s (%d battute; moto %.1f s a velocità nominale), percorso %.0f m, crociera %.0f m/s, accanto alla Cattedrale %.0f m/s, '
          'curva a sinistra %.0f gradi, anticipo dello sguardo max %.0f gradi, rotazione max %.0f gradi/s' % (
              tr['dur'], tr['battute'], tr['tmov'], tr['L'], tr['vc'], tr['vs'], tr['curva'], tr['rel'].max(), rr.max()))
    pts = {'Cala': (*P.al2xy(1690, 166)[0], 2.0), 'Catt': (*P.al2xy(CATT[0], CATT[1])[0], CATT[2]), 'Pal': (*P.al2xy(PAL[0], PAL[1])[0], PAL[2])}
    for f in range(0, tr['nf'], 30):
        s = 't=%4.1f a=%5.0f l=%4.0f z=%4.0f v=%4.0f | ' % (f / 30, tr['a'][f], tr['l'][f], tr['pos'][f, 2], tr['speed'][f])
        for k, p in pts.items():
            q = P.in_quadro(tr, f, p)
            if q and abs(q[0]) < 1 and abs(q[1]) < 1:
                s += '%s(%.2f,%.2f,%.0fm) ' % (k, q[0], q[1], q[2])
        print(s)
