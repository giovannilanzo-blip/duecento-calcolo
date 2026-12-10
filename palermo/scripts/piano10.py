# -*- coding: utf-8 -*-
"""Piano del volo su Palermo 10 (1/12/2026 notte, richiesta di Giovanni: «giro a 270 gradi, non più 120»).
Arrivo dal mare lungo il Cassaro su una retta tangente al giro; giro di 270 gradi in senso orario attorno alla Cattedrale
(raggio 165 m), che mostra nell'ordine il fianco sud, la facciata ovest con le torri, il fianco nord e le absidi; il giro
finisce a est, dalla parte delle absidi, dove il Palazzo dei Normanni sta quasi dietro la Cattedrale: lo sguardo ruota
appena all'uscita e la traiettoria prosegue la stessa curva a destra fino alla linea dell'avvicinamento attuale sulla bifora.
Riferimento reale del piano 5: a = metri da Porta Nuova lungo il Cassaro verso il mare, l = metri di lato (positivo a nord)."""
import os, math
import numpy as np
import piano5 as P
import piano8 as Q8

BAT = P.BAT
S0 = np.array([float(os.environ.get('P10_A0', '2000')), 45.0])     # partenza sul mare, come nel volo approvato
# 10/12/2026 (Giovanni): «deve partire dalla Cala». Con P10_L0 la partenza si porta sopra l'imboccatura della Cala (a = P10_A0,
# l = P10_L0); la retta verso il giro della Cattedrale si ricalcola con lo stesso criterio (tangente al giro, nessuna controcurva).
if os.environ.get('P10_L0'):
    S0 = np.array([float(os.environ.get('P10_A0', '1900')), float(os.environ['P10_L0'])])
C = np.array([372.0, 84.0])
ASSE = 7.1
R = 165.0
GIRO = 270.0
FIN = np.array([24.0, -61.3]); Z_FIN = 53.0
D_FINE = 48.0
Z_VOLO, Z_GIRO = 112.0, 100.0
MIRA_Z = 52.0
V_GIRO = float(os.environ.get('P10_VG', '34'))       # velocità nel giro (m/s)
V_USC = float(os.environ.get('P10_VU', '60'))        # punta di velocità nel tratto d'uscita
K_USCITA = float(os.environ.get('P10_KU', '0.9'))
DUR = float(os.environ.get('P10_DUR', str(23 * BAT)))      # 23 battute


def ss(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def ss5(x):
    x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)


def herm(p0, t0, p1, t1, n=600):
    u = np.linspace(0, 1, n)[:, None]
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u; h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
    return h00 * p0 + h10 * t0 + h01 * p1 + h11 * t1


def punto(b):
    g = math.radians(b + ASSE)
    return C + R * np.array([math.cos(g), math.sin(g)]), np.array([math.cos(g - math.pi / 2), math.sin(g - math.pi / 2)])


def azimut_ingresso():
    """azimut (dall'asse delle absidi) del punto in cui la retta da S0 tocca il giro con la Cattedrale a destra"""
    d = S0 - C; b0 = math.degrees(math.atan2(d[1], d[0])) - ASSE
    return b0 - math.degrees(math.acos(R / np.linalg.norm(d)))


B_IN = azimut_ingresso()
B_OUT = B_IN - GIRO


def percorso():
    P_in, T_in = punto(B_IN)
    A = np.linspace(0, 1, 1200)[:, None] * (P_in - S0) + S0                # retta tangente: si entra nel giro senza controcurva
    bb = np.linspace(B_IN, B_OUT, 1800)
    Cg = np.array([punto(b)[0] for b in bb])
    P_out, T_out = punto(B_OUT)
    # uscita: la curva a destra prosegue e si raccorda alla retta finale sulla bifora (la stessa direzione del volo approvato)
    d_fin = np.array([math.cos(math.radians(189.0)), math.sin(math.radians(189.0))])
    F = FIN - D_FINE * d_fin
    k = np.linalg.norm(F - P_out)
    Dt = herm(P_out, T_out * k * K_USCITA, F, d_fin * k * K_USCITA)
    pts = [A, Cg[1:], Dt[1:]]
    tags = [0] * len(A) + [1] * (len(Cg) - 1) + [2] * (len(Dt) - 1)
    xy = np.concatenate(pts)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    sr = np.arange(0, s[-1], 0.5)
    a = np.interp(sr, s, xy[:, 0]); l = np.interp(sr, s, xy[:, 1]); tg = np.interp(sr, s, tags).round().astype(int)
    return sr, a, l, tg


def traiettoria(fps=30, dur=None):
    s, a, l, tg = percorso()
    sC = s[np.argmax(tg == 1)]; sD = s[np.argmax(tg == 2)]; sE = s[-1]
    v = np.full(s.shape, 190.0)
    v = np.minimum(v, 110.0 + 80.0 * ss(s / 250.0))
    v = np.minimum(v, V_GIRO + (190.0 - V_GIRO) * ss((sC - 30.0 - s) / 400.0))     # frenata evidente prima della Cattedrale
    v = np.where(s > sC, V_GIRO, v)
    dist_f = sE - s
    usc = V_GIRO + (V_USC - V_GIRO) * ss((s - sD - 40.0) / 120.0)                     # dopo il giro una spinta in avanti
    usc = np.minimum(usc, 35.0 + (V_USC - 35.0) * ss((dist_f - 200.0) / 140.0))     # e di nuovo a 35 m/s nell'avvicinamento, come ora
    v = np.where(s > sD, np.maximum(usc, np.minimum(V_GIRO, 35.0)), v)
    v = np.minimum(v, np.where(dist_f < 60.0, np.maximum(4.0, 35.0 * np.sqrt(np.clip(dist_f / 60.0, 0, 1))), 1e9))
    t = np.concatenate([[0], np.cumsum(np.diff(s) / ((v[1:] + v[:-1]) / 2))])
    T = dur or DUR or (t[-1] + 0.5)
    sc = t[-1] / (T - 0.5)
    nf = int(round(T * fps)); TT = np.arange(nf) / fps
    st = np.interp(TT * sc, t, s)
    aa = np.interp(st, s, a); ll = np.interp(st, s, l); tt = np.interp(st, s, tg).round().astype(int)
    z = Z_VOLO + (Z_GIRO - Z_VOLO) * ss5((st - (sC - 300.0)) / 300.0)
    z = z + (Z_FIN + 4.0 - Z_GIRO) * ss5((st - sD - 150.0) / (sE - sD - 150.0))
    hs = np.unwrap(np.arctan2(np.gradient(l), np.gradient(a)))
    hh = np.interp(st, s, hs)
    ang_c = np.arctan2(C[1] - ll, C[0] - aa)
    dc = np.hypot(C[0] - aa, C[1] - ll)
    w_c = ss5((st - (sC - 480.0)) / 480.0)                                            # lo sguardo si volta verso la Cattedrale a destra
    yaw = hh + ((ang_c - hh + np.pi) % (2 * np.pi) - np.pi) * w_c
    yaw = np.unwrap(yaw)
    ang_f = np.arctan2(FIN[1] - ll, FIN[0] - aa)
    w_f = ss((st - sD) / 160.0)
    yaw = yaw + ((ang_f - yaw + np.pi) % (2 * np.pi) - np.pi) * w_f
    yaw = np.unwrap(yaw)
    pit_c = np.arctan2(MIRA_Z - z, dc)
    pit_f = np.arctan2(Z_FIN - z, np.hypot(FIN[0] - aa, FIN[1] - ll))
    pitch = math.radians(-6.0) + (np.clip(pit_c, math.radians(-24), math.radians(-6)) - math.radians(-6.0)) * w_c
    pitch = pitch + (np.clip(pit_f, math.radians(-25), math.radians(5)) - pitch) * w_f
    sig = 0.6 * fps
    kk = np.arange(-int(3 * sig), int(3 * sig) + 1); gk = np.exp(-0.5 * (kk / sig) ** 2); gk /= gk.sum()
    liscia = lambda x: np.convolve(np.pad(x, len(kk) // 2, mode='edge'), gk, mode='valid')
    yaw = liscia(yaw); pitch = liscia(pitch)
    lens = 35.0 + (220.0 - 35.0) * ss((st - (sE - 160.0)) / 160.0) ** 1.3
    xy = P.al2xy(aa, ll)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    speed = np.linalg.norm(np.gradient(pos, axis=0) * fps, axis=1)
    rel = np.degrees(np.abs((yaw - hh + np.pi) % (2 * np.pi) - np.pi))
    yaw_rate = np.degrees(np.abs(np.gradient(yaw))) * fps
    az = np.degrees(np.arctan2(ll - C[1], aa - C[0])) - ASSE
    return dict(nf=nf, T=TT, a=aa, l=ll, z=z, yaw_al=yaw, pitch=pitch, lens=lens, speed=speed, rel=rel, tag=tt, dur=T,
                yaw_rate=yaw_rate, dc=dc, az=az, ground=Q8.quota(aa, ll), sc=sc)



# 8/12/2026 (richieste di Giovanni): «il giro della cattedrale deve essere eseguito alla stessa velocità del tratto rettilineo»,
# 190 m/s dalla Cala, stessa velocità anche verso il Palazzo; «appena terminato il giro la videocamera rimane sul Palazzo dei
# Normanni ... quando il Palazzo è in direttrice la videocamera punta già il Palazzo». Stesso percorso, stesse quote, stessa
# focale e stesso punto finale del montaggio approvato (a = 242 m, prima dello zoom); si attiva con P10_UNIF=1.
A_FINE = float(os.environ.get('P10_AFINE', '242'))


def traiettoria_uniforme(fps=30, dur=None):
    s, a, l, tg = percorso()
    sC = s[np.argmax(tg == 1)]; sD = s[np.argmax(tg == 2)]; sE = s[-1]
    i2 = np.where(tg == 2)[0]
    iF = i2[np.argmax(a[i2] <= A_FINE)]
    sF = s[iF]
    T = dur or sF / float(os.environ.get('P10_V', '190'))
    nf = int(round(T * fps)); TT = np.arange(nf) / fps
    st = TT / max(TT[-1], 1e-9) * sF
    aa = np.interp(st, s, a); ll = np.interp(st, s, l); tt = np.interp(st, s, tg).round().astype(int)
    z = Z_VOLO + (Z_GIRO - Z_VOLO) * ss5((st - (sC - 300.0)) / 300.0)
    z = z + (Z_FIN + 4.0 - Z_GIRO) * ss5((st - sD - 150.0) / (sE - sD - 150.0))
    hs = np.unwrap(np.arctan2(np.gradient(l), np.gradient(a)))
    hh = np.interp(st, s, hs)
    ang_c = np.unwrap(np.arctan2(C[1] - ll, C[0] - aa))
    ang_f = np.unwrap(np.arctan2(FIN[1] - ll, FIN[0] - aa))
    dc = np.hypot(C[0] - aa, C[1] - ll)
    w_c = ss5((st - (sC - 480.0)) / 480.0)
    # direttrice: ultimo istante del giro in cui la Cattedrale e il Palazzo stanno sulla stessa linea di vista
    dd = (ang_c - ang_f + np.pi) % (2 * np.pi) - np.pi
    cand = np.where((tt == 1) & (np.abs(dd) < np.radians(25)))[0]
    k = cand[np.argmin(np.abs(dd[cand]))] if len(cand) else int(np.argmax(tt == 2))
    ang_f = ang_f + 2 * np.pi * np.round((ang_c[k] - ang_f[k]) / (2 * np.pi))
    ycat = hh + ((ang_c - hh + np.pi) % (2 * np.pi) - np.pi) * w_c
    ycat = np.unwrap(ycat)
    ycat = ycat + 2 * np.pi * np.round((ang_c[k] - ycat[k]) / (2 * np.pi))
    if os.environ.get('P10_DOLCE'):
        # 10/12/2026 (Giovanni): passaggio Cattedrale-Palazzo addolcito; la rotazione rallenta gradualmente in P10_DOLCE secondi
        # centrati sulla direttrice, poi la camera resta sul Palazzo
        hw = float(os.environ['P10_DOLCE']) * fps / 2; kc = k
        n_ = np.arange(nf); wy = ss5((n_ - (kc - hw)) / (2 * hw))
        r = np.gradient(ycat) * (1 - wy) + np.gradient(ang_f) * wy             # velocità di rotazione raccordata, senza strappi
        yaw = ycat[0] + np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 2)])
        j1 = int(min(nf - 1, round(kc + hw)))
        yaw = yaw + (ang_f[j1] - yaw[j1]) * ss5((n_ - (kc - hw)) / (2 * hw))      # piccolo errore residuo distribuito nella finestra
        yaw = np.where(n_ >= j1, ang_f, yaw)
    else:
        wy = None
        yaw = np.where(np.arange(nf) < k, ycat, ang_f)
        yaw = yaw - (yaw[k] - ycat[k]) * (np.arange(nf) >= k)        # nessun salto nel passaggio
    pit_c = np.arctan2(MIRA_Z - z, dc)
    pit_f = np.arctan2(Z_FIN - z, np.hypot(FIN[0] - aa, FIN[1] - ll))
    pitch = math.radians(-6.0) + (np.clip(pit_c, math.radians(-24), math.radians(-6)) - math.radians(-6.0)) * w_c
    if os.environ.get('P10_L0'):
        # sulla Cala la camera guarda in basso lo specchio d'acqua e le navi, poi si solleva gradualmente sul Cassaro
        p0 = math.radians(float(os.environ.get('P10_CALA_P', '-22'))); t1 = float(os.environ.get('P10_CALA_T1', '0.8'))
        t2 = float(os.environ.get('P10_CALA_T2', '2.4'))
        wk = 1.0 - ss5((TT - t1) / t2)
        pitch = pitch + (p0 - pitch) * wk
    pk = pitch[k]
    wp = ss((np.arange(nf) - k) / max(nf - 1 - k, 1))                 # inclinazione raccordata lentamente fino al Palazzo
    if wy is not None:
        wp = ss5((np.arange(nf) - (kc - hw)) / max(nf - 1 - (kc - hw), 1))
        pitch = pitch + (np.clip(pit_f, math.radians(-25), math.radians(5)) - pitch) * wp
    else:
        pitch = np.where(np.arange(nf) < k, pitch, pk + (np.clip(pit_f, math.radians(-25), math.radians(5)) - pk) * wp)
    sig = 0.15 * fps
    kk = np.arange(-int(3 * sig), int(3 * sig) + 1); gk = np.exp(-0.5 * (kk / sig) ** 2); gk /= gk.sum()
    liscia = lambda x: np.convolve(np.pad(x, len(kk) // 2, mode='edge'), gk, mode='valid')
    yaw = liscia(yaw); pitch = liscia(pitch)
    lens = np.full(nf, 35.0)
    xy = P.al2xy(aa, ll)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    speed = np.linalg.norm(np.gradient(pos, axis=0) * fps, axis=1)
    rel = np.degrees(np.abs((yaw - hh + np.pi) % (2 * np.pi) - np.pi))
    yaw_rate = np.degrees(np.abs(np.gradient(yaw))) * fps
    az = np.degrees(np.arctan2(ll - C[1], aa - C[0])) - ASSE
    return dict(nf=nf, T=TT, a=aa, l=ll, z=z, yaw_al=yaw, pitch=pitch, lens=lens, speed=speed, rel=rel, tag=tt, dur=T,
                yaw_rate=yaw_rate, dc=dc, az=az, ground=Q8.quota(aa, ll), sc=1.0, k_dir=k)


if os.environ.get('P10_UNIF') == '1':
    traiettoria = traiettoria_uniforme

if __name__ == '__main__':
    tr = traiettoria()
    print('ingresso %.1f, uscita %.1f gradi; durata %.2f s = %.2f battute; scala %.3f' % (B_IN, B_OUT, tr['dur'], tr['dur'] / BAT, tr['sc']))
    for k in range(3):
        idx = np.where(tr['tag'] == k)[0]
        t0, t1 = idx[0] / 30, (idx[-1] + 1) / 30
        print('tratto %d: %.2f-%.2f s (%.2f s, %.2f battute) v %.0f-%.0f, z %.0f-%.0f, lens %.0f-%.0f, dist %.0f-%.0f, rel max %.0f, rot max %.0f' % (
            k + 1, t0, t1, t1 - t0, (t1 - t0) / BAT, tr['speed'][idx].min(), tr['speed'][idx].max(), tr['z'][idx].min(), tr['z'][idx].max(),
            tr['lens'][idx].min(), tr['lens'][idx].max(), tr['dc'][idx].min(), tr['dc'][idx].max(), tr['rel'][idx][:-10].max(), tr['yaw_rate'][idx].max()))
    for f in range(0, tr['nf'], 30):
        print('t=%4.1f a=%5.0f l=%5.0f z=%4.0f suolo=%3.0f v=%5.1f lens=%5.1f pitch=%5.1f az=%7.1f dc=%4.0f rel=%3.0f tr=%d' % (
            f / 30, tr['a'][f], tr['l'][f], tr['z'][f], tr['ground'][f], tr['speed'][f], tr['lens'][f], math.degrees(tr['pitch'][f]), tr['az'][f], tr['dc'][f], tr['rel'][f], tr['tag'][f] + 1))
