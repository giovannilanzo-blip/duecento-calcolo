# -*- coding: utf-8 -*-
"""Piano del volo su Palermo 8 (drone): dal mare sopra il Cassaro, che si legge come strada dritta; la Cattedrale intera a destra,
vista dal lato del Cassaro con lo spiazzo e le torri; poi una sola curva dolce a sinistra verso il Palazzo dei Normanni sul suo rialzo,
avvicinamento lento con zoom che stringe su una finestra aperta (fine della scena, con dissolvenza).
Terreno: griglia EU-DEM 25 m (Copernicus, tramite OpenTopoData) attorno a Cassaro, Cattedrale, Piazza della Vittoria e Palazzo."""
import os, math
import numpy as np
import piano5 as P

HERE = os.path.dirname(os.path.abspath(__file__))
DEM = np.load(os.path.join(os.path.dirname(HERE), 'osm', 'dem_eudem.npz'))
BAT = P.BAT
A0, L0 = 2000.0, 45.0            # sul mare, sull'asse del Cassaro (un poco a nord: la Cala entra in campo)
A_CURVA, L_CURVA = 330.0, 230.0  # dopo la Cattedrale una sola curva dolce a sinistra verso la finestra
FIN = (24.0, -61.3, 53.0)        # finestra aperta sulla fronte orientale del Palazzo (a, l, quota)
D_FINE = 48.0                    # distanza finale dalla finestra
VC, VS, VP = 140.0, 70.0, 24.0   # crociera, accanto alla Cattedrale, avvicinamento al Palazzo
Z_VOLO = 112.0
CATT = (372.0, 84.0, 50.0)


def ss(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def quota(a, l):
    """quota del suolo dalla griglia EU-DEM (bilineare); fuori dalla griglia il profilo lungo il Cassaro"""
    A, L, Z = DEM['A'], DEM['L'], DEM['Z']
    a = np.atleast_1d(np.asarray(a, float)); l = np.atleast_1d(np.asarray(l, float))
    ia = np.clip((a - A[0]) / (A[1] - A[0]), 0, len(A) - 1.001); il = np.clip((l - L[0]) / (L[1] - L[0]), 0, len(L) - 1.001)
    i0 = ia.astype(int); j0 = il.astype(int); fa = ia - i0; fl = il - j0
    z = (Z[i0, j0] * (1 - fa) * (1 - fl) + Z[i0 + 1, j0] * fa * (1 - fl) + Z[i0, j0 + 1] * (1 - fa) * fl + Z[i0 + 1, j0 + 1] * fa * fl)
    fuori = (a < A[0]) | (a > A[-1]) | (l < L[0]) | (l > L[-1])
    return np.where(fuori, P.quota(a, l), z)


def percorso(ds=1.0):
    th0 = math.atan2(-20.0 - L0, 600.0 - A0)                       # retta sopra il Cassaro
    s_c = math.hypot(A_CURVA - A0, (L0 + (-20.0 - L0) * (A0 - A_CURVA) / (A0 - 600.0)) - L0)
    th1 = th0 - math.radians(20)
    for _ in range(8):
        s = np.arange(0, 3500, ds)
        th = th0 + (th1 - th0) * ss((s - s_c) / L_CURVA)
        a = A0 + np.concatenate([[0], np.cumsum(np.cos(th[:-1]) * ds)])
        l = L0 + np.concatenate([[0], np.cumsum(np.sin(th[:-1]) * ds)])
        ie = int(s_c + L_CURVA)
        th1 = math.atan2(FIN[1] - l[ie], FIN[0] - a[ie])
        th1 = th0 + (th1 - th0) % (2 * math.pi)                        # curva a sinistra (angolo crescente)
    dist = np.hypot(a - FIN[0], l - FIN[1])
    iend = int(np.argmax((np.arange(len(s)) > s_c + L_CURVA) & (dist < D_FINE)))
    return s[:iend + 1], a[:iend + 1], l[:iend + 1], th[:iend + 1], s_c


def traiettoria(fps=30, battute=None):
    s, a, l, th, s_c = percorso()
    v = np.full(s.shape, VC)
    v = np.minimum(v, 80.0 + (VC - 80.0) * ss(s / 250.0))
    v = np.minimum(v, VS + (VC - VS) * ss((a - 560.0) / 300.0))
    dist_f = s[-1] - s
    v = np.minimum(v, VP + (VC - VP) * ss((dist_f - 180.0) / 260.0))   # avvicinamento lento alla finestra
    v = np.minimum(v, np.where(dist_f < 60.0, np.maximum(4.0, VP * np.sqrt(np.clip(dist_f / 60.0, 0, 1))), 1e9))
    t = np.concatenate([[0], np.cumsum(np.diff(s) / ((v[1:] + v[:-1]) / 2))])
    nb = battute or int(math.ceil((t[-1] + 0.5) / BAT))
    T = nb * BAT; nf = int(round(T * fps)); TT = np.arange(nf) / fps
    sc = t[-1] / (T - 0.5)
    st = np.interp(TT * sc, t, s)
    aa = np.interp(st, s, a); ll = np.interp(st, s, l); hh = np.interp(st, s, th)
    u_pal = ss((st - (s_c + 0.4 * L_CURVA)) / (s[-1] - s_c - 0.4 * L_CURVA))
    z = Z_VOLO + (FIN[2] + 4.0 - Z_VOLO) * u_pal                       # scende verso la quota della finestra
    # sguardo: direzione di volo; accanto alla Cattedrale un anticipo verso destra per tenerla intera nel quadro
    ang_c = np.arctan2(CATT[1] - ll, CATT[0] - aa)
    off_c = ((ang_c - hh + np.pi) % (2 * np.pi) - np.pi) * 0.8
    wc = ss((900.0 - aa) / 180.0) * (1 - ss((560.0 - aa) / 160.0))
    yaw_al = hh + np.clip(off_c, -math.radians(40), math.radians(40)) * wc
    ang_f = np.arctan2(FIN[1] - ll, FIN[0] - aa)
    w_f = ss((330.0 - np.hypot(FIN[0] - aa, FIN[1] - ll)) / 110.0)
    yaw_al = yaw_al + ((ang_f - yaw_al + np.pi) % (2 * np.pi) - np.pi) * w_f
    dc = np.hypot(CATT[0] - aa, CATT[1] - ll)
    pit_c = np.arctan2(CATT[2] - 25 - z, dc)
    dfin = np.hypot(FIN[0] - aa, FIN[1] - ll)
    pit_f = np.arctan2(FIN[2] - z, dfin)
    pitch = math.radians(-6.0) + (np.clip(pit_c, math.radians(-22), math.radians(-6)) - math.radians(-6.0)) * wc
    pitch = pitch + (np.clip(pit_f, math.radians(-25), math.radians(5)) - pitch) * w_f
    lens = 35.0 + (220.0 - 35.0) * ss((st - (s[-1] - 200.0)) / 200.0) ** 1.3       # zoom che stringe sulla finestra
    # 30/11 (Giovanni): virate dolci, non a scatti. Sguardo (direzione e inclinazione) levigato nel tempo con una gaussiana
    # di PA_LISCIO secondi, con i bordi tenuti fermi; così l'anticipo verso la Cattedrale entra ed esce senza strappi.
    sig = float(os.environ.get('PA_LISCIO', '0.6')) * fps
    if sig > 0.5:
        kk = np.arange(-int(3 * sig), int(3 * sig) + 1); gk = np.exp(-0.5 * (kk / sig) ** 2); gk /= gk.sum()
        liscia = lambda x: np.convolve(np.pad(x, len(kk) // 2, mode='edge'), gk, mode='valid')
        yaw_al = liscia(np.unwrap(yaw_al)); pitch = liscia(pitch)
    # 30/11 (Giovanni): l'inquadratura comincia a girare prima della virata: lo sguardo anticipa il moto di PA_ANTICIPO secondi
    ant = float(os.environ.get('PA_ANTICIPO', '0.6')) * fps
    if ant > 0:
        ii = np.arange(len(yaw_al), dtype=float)
        # l'anticipo vale nella città e accanto alla Cattedrale e si spegne nell'avvicinamento finale, dove lo zoom stretto
        # sulla bifora mostrerebbe lo scarto (la mira resta quella esatta sulla finestra)
        wa = 1.0 - ss((np.hypot(FIN[0] - aa, FIN[1] - ll) * -1.0 + 520.0) / 160.0)
        yaw_al = np.interp(ii + ant, ii, yaw_al) * wa + yaw_al * (1 - wa)
        pitch = np.interp(ii + ant, ii, pitch) * wa + pitch * (1 - wa)
    xy = P.al2xy(aa, ll)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    yaw = yaw_al + math.radians(P.ANG_CASSARO)
    fw = np.stack([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), np.sin(pitch)], 1)
    vel = np.gradient(pos, axis=0) * fps
    speed = np.linalg.norm(vel, axis=1)
    rel = np.degrees(np.abs((yaw_al - hh + np.pi) % (2 * np.pi) - np.pi))
    return dict(nf=nf, T=TT, a=aa, l=ll, pos=pos, fw=fw, speed=speed, vc=VC / sc, vs=VS / sc, vp=VP / sc, dur=T, battute=nb,
                lens=lens, rel=rel, curva=math.degrees(th[-1] - th[0]), L=s[-1], ground=quota(aa, ll), pitch=pitch)


if __name__ == '__main__':
    tr = traiettoria()
    print('durata %.2f s (%d battute), percorso %.0f m, crociera %.0f m/s, accanto alla Cattedrale %.0f, avvicinamento %.0f m/s, curva %.0f gradi, anticipo max %.0f gradi' % (
        tr['dur'], tr['battute'], tr['L'], tr['vc'], tr['vs'], tr['vp'], tr['curva'], tr['rel'].max()))
    pts = {'Cala': (*P.al2xy(1690, 166)[0], 2.0), 'Catt': (*P.al2xy(CATT[0], CATT[1])[0], 45.0), 'Fin': (*P.al2xy(FIN[0], FIN[1])[0], FIN[2])}
    for f in range(0, tr['nf'], 30):
        s = 't=%4.1f a=%5.0f l=%4.0f z=%4.0f v=%4.0f lens=%3.0f pitch=%4.0f | ' % (f / 30, tr['a'][f], tr['l'][f], tr['pos'][f, 2], tr['speed'][f], tr['lens'][f], math.degrees(tr['pitch'][f]))
        for k, p in pts.items():
            q = P.in_quadro(tr, f, p)
            if q and abs(q[0]) < 1 and abs(q[1]) < 1:
                s += '%s(%.2f,%.2f,%.0fm) ' % (k, q[0], q[1], q[2])
        print(s)
