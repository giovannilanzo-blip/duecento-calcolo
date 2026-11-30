# -*- coding: utf-8 -*-
"""
Volo su Termini 2 (27/11/2026, percorso deciso da Giovanni, schizzo 3): volo unico e continuo dall'acquedotto Cornelio
(tratto urbano) lungo il condotto fino alla porta sud-occidentale, ingresso in città sopra l'anfiteatro e il piano della
Matrice (Santa Maria la Nuova e San Paolo), giro lento dietro il castello sul lato del mare (castello sulla rupe e Monte
San Calogero insieme), discesa veloce lungo la costa, volo basso a 10 m sul mare fino all'approdo (barche in secco,
scalo di legno, nave alla fonda), salita finale con lo sguardo verso il cielo azzurro per la dissolvenza.
Solo numpy: serve allo schizzo e a Blender. Sguardi e focali sono legati all'ascissa curvilinea (metri), non al tempo.
"""
import math
import numpy as np
import geo as G

FPS = 30

# elementi nuovi della scena (condivisi fra lo schizzo e Blender)
ARC0, ARC1 = (-700.0, -680.0), (-615.0, -565.0)          # tratto urbano ad arcate dell'acquedotto
MULATT = [(-590.0, -690.0), (-625.0, -646.0), (-657.0, -622.0), (-681.0, -604.0), (-700.0, -580.0)]
ORTI_ANG = -36.0
ORTI = [(-640.0, -705.0, 40.0, 30.0), (-606.0, -640.0, 34.0, 26.0), (-728.0, -640.0, 30.0, 34.0), (-668.0, -584.0, 20.0, 18.0)]
SCALO = (14.0, 3.0, -30.0)                                 # scalo di legno: ascissa sulla marina, da d=3 (riva) a d=-30 (mare)
NAVE = (640.0, -560.0)                                     # nave alla fonda (tarida già presente nella scena)

import os
if os.environ.get('TE_GEO', 'reale') == 'reale':
    # 28/11 (piano 13): arcate dell'acquedotto nella posizione reale (OSM); mulattiera e orti seguono le arcate con la stessa posa
    _A0o, _A1o = np.array(ARC0), np.array(ARC1); _A0n, _A1n = np.array((-572.0, -1100.0)), np.array((-491.0, -918.0))
    _ro = math.atan2(*(_A1o - _A0o)[::-1]); _rn = math.atan2(*(_A1n - _A0n)[::-1]); _dr = _rn - _ro
    _Mo = (_A0o + _A1o) / 2; _Mn = (_A0n + _A1n) / 2
    def _sposta(x, y):
        dx, dy = x - _Mo[0], y - _Mo[1]
        return (float(_Mn[0] + dx * math.cos(_dr) - dy * math.sin(_dr)), float(_Mn[1] + dx * math.sin(_dr) + dy * math.cos(_dr)))
    MULATT = [_sposta(*q) for q in MULATT]
    ORTI = [(*_sposta(ox, oy), w, h) for ox, oy, w, h in ORTI]; ORTI_ANG = ORTI_ANG + math.degrees(_dr)
    ARC0, ARC1 = tuple(_A0n), tuple(_A1n); NAVE = (1050.0, -600.0)
# variante del finale: '4' approdo ed entroterra (schizzo 4), 'A' approdo e cielo, 'B' castello e cielo (schizzi 5A e 5B)
VARIANTE = os.environ.get('TE_VARIANTE', 'C')          # C = continuo senza molo (schizzo 7), scelto da Giovanni il 27/11
# punti di controllo: (x est, y nord, z quota sul mare), tratto, velocità desiderata (m/s); tratti 1-4 comuni
CTRL_14 = [((-694.0, -709.0, 33.0), 1, 22), ((-668.0, -668.0, 30.5), 1, 24), ((-636.0, -622.0, 31.0), 1, 25), ((-600.0, -572.0, 38.0), 1, 28),
           ((-560.0, -505.0, 52.0), 2, 30), ((-505.0, -420.0, 84.0), 2, 34), ((-440.0, -335.0, 108.0), 2, 38),
           ((-365.0, -255.0, 120.0), 3, 46), ((-285.0, -185.0, 126.0), 3, 48), ((-200.0, -122.0, 132.0), 3, 48), ((-130.0, -60.0, 136.0), 3, 38),
           ((-78.0, 12.0, 138.0), 4, 26), ((-15.0, 60.0, 134.0), 4, 22), ((60.0, 58.0, 126.0), 4, 22)]
CTRL_5 = {
    '4': [((135.0, 22.0, 112.0), 5, 30), ((195.0, -85.0, 92.0), 5, 45), ((240.0, -195.0, 62.0), 5, 48), ((290.0, -310.0, 32.0), 5, 46),
          ((345.0, -430.0, 15.0), 5, 40), ((400.0, -545.0, 11.0), 5, 32), ((442.0, -640.0, 13.0), 5, 27), ((436.0, -712.0, 22.0), 5, 28),
          ((405.0, -785.0, 44.0), 5, 30), ((385.0, -830.0, 62.0), 5, 30)],
    # A: discesa diretta all'approdo, sorvolo basso, salita subito con lo sguardo al cielo
    'A': [((125.0, 0.0, 114.0), 5, 32), ((200.0, -130.0, 84.0), 5, 46), ((285.0, -300.0, 42.0), 5, 47), ((360.0, -455.0, 16.0), 5, 40),
          ((415.0, -570.0, 12.0), 5, 30), ((446.0, -646.0, 13.0), 5, 26), ((462.0, -705.0, 26.0), 5, 26), ((470.0, -745.0, 46.0), 5, 25)],
    # B: dopo il giro dietro il castello la camera sale e guarda il cielo, senza scendere alla marina
    'B': [((130.0, 25.0, 124.0), 5, 24), ((180.0, -25.0, 136.0), 5, 24), ((215.0, -70.0, 155.0), 5, 22)],
}
CTRL = CTRL_14 + CTRL_5.get(VARIANTE, CTRL_5['A'])
NOMI = {1: "acquedotto", 2: "porta e ingresso", 3: "chiese", 4: "castello",
        5: {'4': "approdo, entroterra e cielo", 'A': "approdo e cielo", 'B': "salita verso il cielo"}.get(VARIANTE, 'approdo e cielo')}
SIG_V = 70.0           # raccordo delle velocità (metri): accelerazioni e frenate dolci

# sguardi: (ascissa in metri, punto guardato), fissati sulle ascisse dei punti di controllo (vedi ascisse())
LOOK_14 = [(0, (-600.0, -560.0, 25.0)), (105, (-540.0, -470.0, 40.0)), (246, (-422.0, -315.0, 85.0)),
           (390, (-405.0, -295.0, 82.0)), (480, (-330.0, -205.0, 78.0)), (620, (-250.0, -160.0, 80.0)),
           (740, (-182.0, -118.0, 80.0)), (850, (-10.0, -5.0, 112.0)), (1000, (0.0, 0.0, 112.0)),
           (1080, (-105.0, -190.0, 108.0))]
LOOK_5 = {
    '4': [(1180, (-100.0, -180.0, 98.0)), (1300, (-120.0, -330.0, 70.0)),
          (1440, (150.0, -420.0, 10.0)), (1569, (420.0, -640.0, 2.0)), (1702, (450.0, -680.0, 1.0)),
          (1840, (440.0, -700.0, 1.0)), (1960, (250.0, -1150.0, 20.0)), (2050, (-300.0, -2600.0, 400.0)), (2100, (-500.0, -3200.0, 1700.0)),
          (99999, (-600.0, -3400.0, 3600.0))],
    'A': [(1170, (-100.0, -180.0, 98.0)), (1300, (-110.0, -330.0, 70.0)), (1500, (380.0, -600.0, 3.0)),
          (1800, (440.0, -660.0, 2.0)), (1900, (455.0, -695.0, 1.0)), (1960, (480.0, -800.0, 10.0)), (1995, (520.0, -1000.0, 400.0)),
          (2020, (540.0, -1100.0, 1500.0)), (99999, (560.0, -1150.0, 3000.0))],
    'B': [(1180, (-100.0, -180.0, 98.0)), (1240, (-200.0, -420.0, 150.0)), (1290, (-500.0, -1300.0, 900.0)),
          (1330, (-600.0, -1600.0, 2200.0)), (99999, (-650.0, -1700.0, 4000.0))],
}
LOOK = LOOK_14 + LOOK_5.get(VARIANTE, LOOK_5['A'])
# focale (ascissa, mm): 22 mm quando il castello e Monte San Calogero stanno nella stessa inquadratura
LENS = [(0, 28.0), (950, 28.0), (1030, 22.0), (1200, 22.0), (1300, 28.0), (99999, 28.0)]

# variante S (schizzo 6, «5A stretta», scelta di Giovanni del 27/11): stessa idea della A con il percorso più corto possibile
if VARIANTE in ('S', 'C'):
    CTRL = [((-576.0, -697.0, 27.0), 1, 19), ((-603.0, -653.0, 27.0), 1, 22), ((-622.0, -618.0, 30.0), 1, 27), ((-603.0, -589.0, 36.0), 1, 31),
            ((-565.0, -520.0, 55.0), 2, 38), ((-505.0, -430.0, 88.0), 2, 45), ((-445.0, -345.0, 110.0), 2, 46),
            ((-370.0, -272.0, 122.0), 3, 46), ((-280.0, -188.0, 128.0), 3, 47), ((-190.0, -105.0, 134.0), 3, 47), ((-120.0, -40.0, 138.0), 3, 40),
            ((-70.0, 22.0, 138.0), 4, 30), ((-10.0, 55.0, 134.0), 4, 25), ((55.0, 45.0, 128.0), 4, 25),
            ((110.0, -52.0, 112.0), 5, 38), ((200.0, -212.0, 82.0), 5, 47), ((300.0, -386.0, 44.0), 5, 47), ((381.0, -532.0, 18.0), 5, 40),
            ((424.0, -608.0, 12.0), 5, 32), ((448.0, -650.0, 13.0), 5, 27), ((458.0, -695.0, 24.0), 5, 27), ((463.0, -725.0, 42.0), 5, 26)]
    NOMI = {1: "acquedotto", 2: "porta e ingresso", 3: "chiese", 4: "castello", 5: "approdo e cielo"}
    LOOK = LOOK_S = [(0, (-657.0, -622.0, 23.0)), (75, (-640.0, -632.0, 21.0)), (112, (-630.0, -590.0, 25.0)), (150, (-560.0, -480.0, 40.0)), (182, (-470.0, -360.0, 80.0)),
                     (322, (-430.0, -320.0, 82.0)), (402, (-330.0, -205.0, 78.0)), (542, (-230.0, -150.0, 80.0)),
                     (662, (-182.0, -118.0, 80.0)), (752, (-10.0, -5.0, 112.0)), (922, (0.0, 0.0, 112.0)),
                     (1022, (-105.0, -190.0, 108.0)), (1132, (-100.0, -180.0, 98.0)), (1232, (-110.0, -330.0, 70.0)),
                     (1402, (380.0, -600.0, 3.0)), (1782, (440.0, -660.0, 2.0)), (1867, (455.0, -695.0, 1.0)),
                     (1890, (480.0, -800.0, 10.0)), (1915, (520.0, -1000.0, 400.0)), (1934, (540.0, -1100.0, 1500.0)), (99999, (560.0, -1150.0, 3000.0))]
    LENS = [(0, 28.0), (902, 28.0), (962, 22.0), (1222, 22.0), (1312, 28.0), (99999, 28.0)]

# variante C (schizzo 7, «continuo senza molo»): acquedotto veloce, porta, le quattro chiese, castello con il San Calogero, cielo.
# Sguardi, focali e bisettrice sono indicati sull'indice dei punti di controllo (convertito in metri più sotto).
IDX = None
if VARIANTE == 'C':
    CTRL = [((-548.0, -735.0, 29.0), 1, 37), ((-622.0, -618.0, 30.0), 1, 38), ((-603.0, -589.0, 36.0), 1, 40),
            ((-565.0, -520.0, 55.0), 2, 42), ((-505.0, -430.0, 88.0), 2, 45), ((-445.0, -345.0, 110.0), 2, 46),
            ((-370.0, -272.0, 122.0), 3, 46), ((-280.0, -188.0, 128.0), 3, 46), ((-190.0, -105.0, 134.0), 3, 46), ((-120.0, -40.0, 138.0), 3, 46),
            ((-70.0, 22.0, 138.0), 4, 46), ((-10.0, 55.0, 134.0), 4, 40), ((55.0, 45.0, 130.0), 4, 35),
            ((112.0, 2.0, 140.0), 5, 33), ((146.0, -30.0, 154.0), 5, 32)]
    NOMI = {1: "acquedotto", 2: "porta e ingresso", 3: "le quattro chiese", 4: "castello", 5: "salita verso il cielo"}
    IDX = dict(
        look=[(0.00, (-657.0, -622.0, 23.0)), (0.75, (-640.0, -632.0, 21.0)), (1.30, (-630.0, -590.0, 25.0)), (2.00, (-560.0, -480.0, 40.0)),
              (3.00, (-470.0, -360.0, 80.0)), (4.60, (-422.0, -315.0, 80.0)), (5.60, (-110.0, -150.0, 55.0)), (8.30, (-100.0, -160.0, 50.0)),
              (9.30, (-10.0, -5.0, 112.0)), (10.60, (0.00, 0.0, 112.0)), (11.60, (-105.0, -190.0, 108.0)), (12.20, (-100.0, -180.0, 98.0)),
              (12.60, (-300.0, -900.0, 600.0)), (13.00, (-400.0, -1200.0, 2000.0)), (99.00, (-450.0, -1300.0, 4000.0))],
        lens=[(0.00, 28.0), (5.00, 28.0), (5.60, 24.0), (8.50, 24.0), (9.30, 28.0), (10.20, 28.0), (10.70, 22.0), (12.60, 22.0), (13.20, 28.0), (99.00, 28.0)],
        bis=(10.80, 12.30))

def bspline(pts, n=60):
    P2 = [pts[0]] * 2 + list(pts) + [pts[-1]] * 2
    out = []
    for i in range(len(P2) - 3):
        p0, p1, p2, p3 = P2[i], P2[i + 1], P2[i + 2], P2[i + 3]
        for k in range(n):
            t = k / n
            b0 = (1 - t) ** 3 / 6; b1 = (3 * t ** 3 - 6 * t ** 2 + 4) / 6; b2 = (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6; b3 = t ** 3 / 6
            out.append(b0 * p0 + b1 * p1 + b2 * p2 + b3 * p3)
    out.append(P2[-1])
    return np.array(out)


def gsmooth(a, sig):
    n = int(3 * sig)
    k = np.arange(-n, n + 1); g = np.exp(-0.5 * (k / sig) ** 2); g /= g.sum()
    return np.convolve(np.concatenate([np.full(n, a[0]), a, np.full(n, a[-1])]), g, mode='valid')


def curva():
    """percorso ricampionato ogni metro: (punti, ascisse, tratto, velocità, ascisse dei punti di controllo)"""
    dense = bspline([np.array(c[0]) for c in CTRL])
    seg = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    s1 = np.arange(0, S[-1], 1.0)
    Q = np.stack([np.interp(s1, S, dense[:, k]) for k in range(3)], 1)
    C = np.array([c[0] for c in CTRL])
    near = np.argmin(np.linalg.norm(Q[:, None, :] - C[None], axis=2), axis=1)
    sc = np.array([s1[np.argmin(np.linalg.norm(Q - c, axis=1))] for c in C])
    vd = np.interp(s1, sc, [c[2] for c in CTRL])
    v = gsmooth(vd, SIG_V)
    if VARIANTE != 'C':
        v[:60] *= np.linspace(0.8, 1.0, 60)                                          # avvio morbido (in C si parte già in volo)
    tratto = np.array([CTRL[i][1] for i in near])
    return Q, s1, tratto, v, sc


def ascisse():
    return curva()[4]


def percorso(dur=None):
    """ritorna (posizioni per fotogramma, tempi, tratto, durata, lunghezza, ascissa per fotogramma)"""
    Q, s1, tratto1, v, _ = curva()
    T = np.concatenate([[0], np.cumsum(1.0 / ((v[:-1] + v[1:]) / 2))])
    D = T[-1] if dur is None else dur
    T = T * (D / T[-1])
    n = int(round(D * FPS))
    tf = np.arange(n) / FPS
    Sf = np.interp(tf, T, s1)
    P = np.stack([np.interp(Sf, s1, Q[:, k]) for k in range(3)], 1)
    tratto = tratto1[np.clip(np.round(Sf).astype(int), 0, len(s1) - 1)]
    return P, tf, tratto, D, s1[-1], Sf


def guarda(s):
    fs = [l[0] for l in LOOK]
    i = max(0, min(len(LOOK) - 2, int(np.searchsorted(fs, s, side='right')) - 1))
    (f0, a), (f1, b) = LOOK[i], LOOK[i + 1]
    t = min(max((s - f0) / (f1 - f0), 0), 1); t = t * t * (3 - 2 * t)
    g = np.array(a) * (1 - t) + np.array(b) * t
    if BIS is not None and BIS[0] - 60 < s < BIS[1] + 60:
        # tratto del castello: sguardo sulla bisettrice fra il castello e Monte San Calogero, perché stiano insieme in campo
        w = min(max((s - BIS[0] + 60) / 60, 0), 1) * min(max((BIS[1] + 60 - s) / 60, 0), 1); w = w * w * (3 - 2 * w)
        Q, s1 = _CURVA
        p = np.array([np.interp(s, s1, Q[:, k]) for k in range(3)])
        uc = np.array((0.0, 0.0, 112.0)) - p; us = np.array((G.SANCAL[0], G.SANCAL[1], 900.0)) - p
        dv = uc / np.linalg.norm(uc) + us / np.linalg.norm(us); dv /= np.linalg.norm(dv)
        g = g * (1 - w) + (p + dv * 300.0) * w
    return g


def lente(s):
    return float(np.interp(s, [l[0] for l in LENS], [l[1] for l in LENS]))


def visibile(P, Sf, punto, marg=0.85):
    """True per i fotogrammi in cui il punto cade nel campo (con margine orizzontale); lato < 0 = a destra"""
    out = np.zeros(len(P), bool); lato = np.zeros(len(P))
    for f in range(len(P)):
        g = guarda(Sf[f]) - P[f]; d = np.array(punto) - P[f]
        a = math.atan2(d[1], d[0]) - math.atan2(g[1], g[0]); a = (a + math.pi) % (2 * math.pi) - math.pi
        pg = math.atan2(g[2], math.hypot(g[0], g[1])); pd = math.atan2(d[2], math.hypot(d[0], d[1]))
        hf = 2 * math.atan(18.0 / lente(Sf[f])); vf = 2 * math.atan(10.125 / lente(Sf[f]))
        out[f] = abs(a) < hf / 2 * marg and abs(pd - pg) < vf / 2; lato[f] = a
    return out, lato


def pitch(P, Sf):
    out = []
    for f in range(len(P)):
        g = guarda(Sf[f]) - P[f]
        out.append(math.degrees(math.atan2(g[2], math.hypot(g[0], g[1]))))
    return np.array(out)


def intervalli(mask, tf):
    res = []; on = None
    for i, m in enumerate(mask):
        if m and on is None: on = i
        if (not m or i == len(mask) - 1) and on is not None:
            res.append((tf[on], tf[i])); on = None
    return [(a, b) for a, b in res if b - a > 0.4]



# variante L (schizzo 8, 28/11/2026, regola di Giovanni): rettilineo con lo sguardo in avanti dall'acquedotto alle chiese,
# un'unica curva dolce a destra sul castello, sopra il mare, che porta la camera in linea con il castello e Monte San Calogero,
# poi salita veloce con lo sguardo verso il cielo. Lo sguardo coincide con la direzione di volo, salvo una deviazione
# laterale verso destra (al massimo 90 gradi) durante la curva, che tiene il castello in campo.
if VARIANTE == 'L':
    # 28/11 (seconda stesura, Monte San Calogero reale a sud-sud-est): due rettilinei e un solo raccordo circolare.
    # Rettilineo 1: dall'acquedotto (che resta in campo a sinistra) sopra la porta e le chiese, con il castello in fondo;
    # raccordo di 116 gradi a destra sopra il mare, a nord della rupe; rettilineo 2: dritto sul castello con il San Calogero
    # dietro, poi salita veloce sopra il castello con lo sguardo che sale al cielo. Lo sguardo coincide sempre con il moto.
    _SC = np.array(G.SANCAL[:2]); _U = _SC / np.linalg.norm(_SC)                  # dal castello verso la cima
    L_P0 = np.array((-749.0, -826.0)); L_C = -280.0 * _U                          # partenza e vertice del raccordo
    L_R = 110.0                                                                  # raggio del raccordo (m)
    L_FINE = 150.0 * _U                                                          # oltre il castello, verso la cima
    # quote (ascissa in metri dall'inizio, quota) e velocità per tratto (inizio del tratto in metri, tratto, m/s)
    NOMI = {1: "acquedotto", 2: "porta e ingresso", 3: "le quattro chiese", 4: "curva sul castello", 5: "salita verso il cielo"}
    YAW_OFF_MAX = 0.0

    def _spezzata():
        P0, C, E = L_P0, L_C, L_FINE
        d1 = (C - P0) / np.linalg.norm(C - P0); d2 = (E - C) / np.linalg.norm(E - C)
        th = math.acos(max(-1, min(1, float(d1 @ d2))))
        tl = L_R * math.tan(th / 2)
        A = C - d1 * tl; B = C + d2 * tl
        nrm = np.array((d1[1], -d1[0]))                                          # centro a destra del moto
        O = A + nrm * L_R
        a0 = math.atan2(A[1] - O[1], A[0] - O[0]); a1 = a0 - th
        l1 = np.linalg.norm(A - P0); la = L_R * th; l2 = np.linalg.norm(E - B)
        return P0, A, B, E, O, a0, a1, l1, la, l2, d1, d2

    def curva():
        P0, A, B, E, O, a0, a1, l1, la, l2, d1, d2 = _spezzata()
        L = l1 + la + l2
        s1 = np.arange(0, L, 1.0)
        xy = np.zeros((len(s1), 2))
        m1 = s1 < l1; xy[m1] = P0 + np.outer(s1[m1], d1)
        m2 = (s1 >= l1) & (s1 < l1 + la); ang = a0 - (s1[m2] - l1) / L_R
        xy[m2] = np.stack([O[0] + L_R * np.cos(ang), O[1] + L_R * np.sin(ang)], 1)
        m3 = s1 >= l1 + la; xy[m3] = B + np.outer(s1[m3] - l1 - la, d2)
        sa = l1 + la                                                             # inizio del rettilineo sul castello
        sk = l1 + la + np.linalg.norm(B)                                         # sopra il castello
        zk = [(0, 36), (150, 40), (330, 95), (470, 125), (l1, 132), (sa, 128), (sk - 60, 132), (sk + 20, 160), (L, 230)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 25.0)
        Q = np.column_stack([xy, z])
        tk = [(0, 1, 35), (130, 2, 80), (480, 3, 85), (l1 - 110, 4, 40), (sk - 40, 5, 85)]
        idx = np.clip(np.searchsorted([t[0] for t in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); vd = np.array([tk[i][2] for i in idx], float)
        v = gsmooth(vd, 45.0)
        sc = np.array([0, 130, 480, l1 - 110, l1, sa, sk - 40, sk, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        # lo sguardo anticipa la curva di 70 m e la distribuisce su un tratto più lungo: una sola rotazione lenta e continua,
        # che nel raccordo tiene in campo la costa e la città invece del mare aperto
        LEAD = 70
        yaw = gsmooth(np.concatenate([head[LEAD:], np.full(LEAD, head[-1])]), 60.0); off = yaw - head
        # inclinazione: in avanti e un po' in basso sulla città, orizzontale nel raccordo, poi sale verso il cielo
        kk = [(sc[0], -6.0), (sc[1], -8.0), (sc[2], -14.0), (sc[3], -10.0), (sc[4], -4.0), (sc[5], -2.0), (sc[6], -4.0), (sc[7] - 30, 12.0), (sc[7] + 40, 50.0), (sc[8], 58.0)]
        pit = gsmooth(np.radians(np.interp(s1, [k for k, _ in kk], [p for _, p in kk])), 15.0)
        return yaw, pit, head, off

    LENS_L = [(0.00, 28.0), (0.25, 28.0), (0.32, 24.0), (0.55, 24.0), (0.62, 22.0), (0.88, 22.0), (0.95, 26.0), (1.0, 26.0)]

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1))
        y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        return float(np.interp(s / _CURVA[1][-1], [l[0] for l in LENS_L], [l[1] for l in LENS_L]))

# variante L9 (piano 9, 28/11/2026, richiesta di Giovanni): rettilineo veloce dall'acquedotto verso il castello; curva a destra
# sopra il mare a nord della rupe, durante la quale lo sguardo si porta sul castello con Monte San Calogero dietro e non se ne
# stacca più; discesa lungo la rupe fino a 5 m sull'acqua; volo a pelo del mare verso il porto con il San Calogero sullo sfondo;
# finale dritto verso il San Calogero, che sfuma sulla scena successiva. Nessuna salita al cielo. Durata: 11 battute.
if VARIANTE == 'L9':
    NOMI = {1: "acquedotto", 2: "rettilineo veloce", 3: "le quattro chiese", 4: "curva e discesa sul castello", 5: "a pelo del mare verso il porto"}
    L9_P0 = np.array((-749.0, -826.0)); L9_DIR1 = math.radians(59.8)
    L9_DIR2 = math.radians(-62.0); L9_Q = np.array((84.0, 45.0))              # retta della discesa e del mare: passa 95 m a est del castello
    L9_R = 130.0; L9_FINE = 330.0                                               # raggio del raccordo; metri oltre L9_Q
    L9_V = dict(acq=35.0, veloce=110.0, curva=45.0, mare=90.0)
    YAW_OFF_MAX = 90.0

    def _geom9():
        d1 = np.array((math.cos(L9_DIR1), math.sin(L9_DIR1))); d2 = np.array((math.cos(L9_DIR2), math.sin(L9_DIR2)))
        A = np.array([d1, -d2]).T; t, s = np.linalg.solve(A, L9_Q - L9_P0)
        C = L9_P0 + t * d1
        th = math.acos(float(d1 @ d2)); tl = L9_R * math.tan(th / 2)
        a = C - d1 * tl; b = C + d2 * tl
        O = a + np.array((d1[1], -d1[0])) * L9_R
        a0 = math.atan2(a[1] - O[1], a[0] - O[0])
        E = L9_Q + d2 * L9_FINE
        return d1, d2, a, b, O, a0, th, E

    def curva():
        d1, d2, a, b, O, a0, th, E = _geom9()
        l1 = float(np.linalg.norm(a - L9_P0)); la = L9_R * th; l2 = float(np.linalg.norm(E - b))
        L = l1 + la + l2; s1 = np.arange(0, L, 1.0); xy = np.zeros((len(s1), 2))
        m = s1 < l1; xy[m] = L9_P0 + np.outer(s1[m], d1)
        m = (s1 >= l1) & (s1 < l1 + la); ang = a0 - (s1[m] - l1) / L9_R
        xy[m] = np.stack([O[0] + L9_R * np.cos(ang), O[1] + L9_R * np.sin(ang)], 1)
        m = s1 >= l1 + la; xy[m] = b + np.outer(s1[m] - l1 - la, d2)
        sb = l1 + la
        # fine della discesa: dove castello e San Calogero stanno ancora insieme nel campo (circa 60 gradi di separazione)
        sd = sb + 20.0                                                         # la discesa si chiude alla fine della curva
        zk = [(0, 36), (100, 40), (330, 100), (480, 125), (l1 - 40, 132), (l1 + 0.25 * la, 122), (sd, 7), (L, 5)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 18.0)
        z[s1 > sd + 40] = np.maximum(z[s1 > sd + 40], 5.0)
        Q = np.column_stack([xy, z])
        tk = [(0, 1, L9_V['acq']), (135, 2, L9_V['veloce']), (480, 3, L9_V['veloce']), (l1 - 120, 4, L9_V['curva']), (sd + 60, 5, L9_V['mare'])]
        idx = np.clip(np.searchsorted([k[0] for k in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); v = gsmooth(np.array([tk[i][2] for i in idx], float), 50.0)
        sc = np.array([0, 135, 480, l1 - 120, l1, l1 + la, sd, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        # lo sguardo resta in avanti; nella curva anticipa il moto di 80 m e si ferma sulla direzione della retta finale
        # (62 gradi a sud dell'est), dalla quale castello e San Calogero stanno insieme nel campo: una sola rotazione, a destra
        LEAD = 100
        yaw = gsmooth(np.concatenate([head[LEAD:], np.full(LEAD, head[-1])]), 55.0)
        yaw = np.minimum.accumulate(yaw)
        off = yaw - head
        # inclinazione: in basso sulla città, poi verso castello e monte; a pelo del mare orizzonte un po' sotto il centro
        kk = [(sc[0], -6.0), (sc[1], -9.0), (sc[2], -13.0), (sc[3], -9.0), (sc[4], -6.0), (sc[5], 2.0), (sc[6], 9.0), (sc[6] + 120, 5.0), (sc[7], 4.0)]
        pit = gsmooth(np.radians(np.interp(s1, [k for k, _ in kk], [p for _, p in kk])), 15.0)
        return yaw, pit, head, off

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        sc = _c[4]
        return float(np.interp(s, [0, sc[2], sc[3], sc[5], sc[6], sc[6] + 250, 1e9], [28, 24, 22, 22, 24, 32, 32]))

# variante L9R (piano 9, tratto 4 corretto da Giovanni il 28/11): come L9 fino alla curva; poi il drone arriva sulla linea
# castello-San Calogero, scende davanti alla parete nord della rupe con l'inquadratura ferma sul castello (la camera si alza
# per restarvi, il San Calogero sta dietro il castello) fino a metà altezza della rupe, poi gira attorno alla rupe a pelo del
# mare e va verso il porto. Dopo la curva la direzione dello sguardo non cambia più: resta puntata sul San Calogero.
if VARIANTE == 'L9R':
    NOMI = {1: "acquedotto", 2: "rettilineo veloce", 3: "le quattro chiese", 4: "curva e discesa sulla rupe", 5: "a pelo del mare verso il porto"}
    # vertici (x, y) e raggio del raccordo in ciascun vertice interno
    R9_V = [(-749.0, -826.0), None, (20.0, 125.0), (125.0, -5.0), None]
    R9_RAGGI = [0, 130.0, 60.0, 90.0, 0]
    R9_NORD = math.radians(-28.0)                                               # direzione lungo la parete nord della rupe
    R9_YFIX = math.atan2(G.SANCAL[1], G.SANCAL[0])                              # direzione castello -> San Calogero
    R9_CAST = np.array((8.0, 2.0, G.RUPE_Z + 22.0))                             # cima del mastio
    YAW_OFF_MAX = 90.0

    def _vertici9r():
        V = list(R9_V)
        d1 = np.array((math.cos(math.radians(59.8)), math.sin(math.radians(59.8))))
        w2 = np.array(V[2]); d2 = np.array((math.cos(R9_NORD), math.sin(R9_NORD)))
        t, s = np.linalg.solve(np.array([d1, -d2]).T, w2 - np.array(V[0]))     # vertice della curva: retta 1 x retta lungo la parete nord
        V[1] = tuple(np.array(V[0]) + t * d1)
        d5 = np.array((math.cos(math.radians(-62.0)), math.sin(math.radians(-62.0))))
        V[4] = tuple(np.array(V[3]) + 300.0 * d5)
        return [np.array(v) for v in V]

    def _spezzata_raccordata(V, R):
        """spezzata con raccordi circolari: ritorna punti ogni metro e le ascisse dei vertici (punto di mezzo del raccordo)"""
        pts = [V[0]]; sv = [0.0]
        segs = []
        for i in range(1, len(V) - 1):
            a, b, c = V[i - 1], V[i], V[i + 1]
            u = (b - a) / np.linalg.norm(b - a); w = (c - b) / np.linalg.norm(c - b)
            th = math.acos(max(-1.0, min(1.0, float(u @ w))))
            tl = R[i] * math.tan(th / 2)
            p0 = b - u * tl; p1 = b + w * tl
            cr = u[0] * w[1] - u[1] * w[0]
            nrm = np.array((-u[1], u[0])) if cr > 0 else np.array((u[1], -u[0]))
            O = p0 + nrm * R[i]
            segs.append(('L', pts[-1], p0)); segs.append(('A', p0, p1, O, R[i], th, 1 if cr > 0 else -1))
            pts.append(p1)
        segs.append(('L', pts[-1], V[-1]))
        out = []; acc = 0.0; marks = [0.0]
        for sg in segs:
            if sg[0] == 'L':
                L = float(np.linalg.norm(sg[2] - sg[1])); n = max(1, int(L))
                for k in range(n):
                    out.append(sg[1] + (sg[2] - sg[1]) * k / n)
                acc += L
            else:
                _, p0, p1, O, Rr, th, sgn = sg
                a0 = math.atan2(p0[1] - O[1], p0[0] - O[0]); L = Rr * th; n = max(1, int(L))
                for k in range(n):
                    a = a0 + sgn * th * k / n; out.append(O + Rr * np.array((math.cos(a), math.sin(a))))
                marks.append(acc + L / 2); acc += L
        out.append(V[-1]); marks.append(acc)
        xy = np.array(out); seg = np.linalg.norm(np.diff(xy, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(seg)])
        s1 = np.arange(0, S[-1], 1.0)
        return np.stack([np.interp(s1, S, xy[:, 0]), np.interp(s1, S, xy[:, 1])], 1), s1, np.array(marks)

    def curva():
        V = _vertici9r()
        xy, s1, mk = _spezzata_raccordata(V, R9_RAGGI)
        L = s1[-1]
        s_cur, s_w3, s_w4 = mk[1], mk[2], mk[3]
        dcast = np.hypot(xy[:, 0] - R9_CAST[0], xy[:, 1] - R9_CAST[1])
        # quota: 125 m all'arrivo sulla linea castello-San Calogero, metà rupe (42 m) a 60 m dal vertice nord, mare a W3
        s_m = s_w3 - 30.0                                                     # metà rupe (42 m) prima che il castello esca dal quadro
        zk = [(0, 36), (100, 40), (330, 100), (480, 125), (s_cur - 140, 132), (s_m, 42), (s_w3 + 70, 6), (L, 5)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 14.0)
        Q = np.column_stack([xy, z])
        tk = [(0, 1, 35.0), (135, 2, 110.0), (480, 3, 110.0), (s_cur - 260, 4, 42.0), (s_w3 + 40, 5, 90.0)]
        idx = np.clip(np.searchsorted([k[0] for k in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); v = gsmooth(np.array([tk[i][2] for i in idx], float), 50.0)
        sc = np.array([0, 135, 480, s_cur - 260, s_cur - 140, s_cur, s_m, s_w3 + 70, s_w4, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        LEAD = 110
        yaw = gsmooth(np.concatenate([head[LEAD:], np.full(LEAD, head[-1])]), 55.0)
        yaw = np.maximum(np.minimum.accumulate(yaw), R9_YFIX)                   # una sola rotazione, poi fermo sul San Calogero
        off = yaw - head
        # inclinazione: durante la discesa la camera si alza per restare sul castello (cima del mastio nella parte alta del quadro)
        dc = np.hypot(Q[:, 0] - R9_CAST[0], Q[:, 1] - R9_CAST[1])
        pc = np.degrees(np.arctan2(R9_CAST[2] - Q[:, 2], dc)) - 7.0
        kk = [(sc[0], -6.0), (sc[1], -9.0), (sc[2], -13.0), (sc[3], -9.0), (sc[4], -6.0), (sc[9], 4.0)]
        base = np.interp(s1, [k for k, _ in kk], [p for _, p in kk])
        w = np.clip((s1 - sc[4]) / 80.0, 0, 1) * np.clip((sc[7] + 60 - s1) / 150.0, 0, 1)
        w = w * w * (3 - 2 * w)
        pit = base * (1 - w) + np.clip(pc, -10, 24) * w
        pit = gsmooth(np.radians(pit), 12.0)
        return yaw, pit, head, off

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        sc = _c[4]
        return float(np.interp(s, [0, sc[2], sc[3], sc[4], sc[7], sc[7] + 220, 1e9], [28, 24, 22, 20, 20, 30, 30]))

# variante L9S (piano 9, tratto 4, seconda correzione di Giovanni, 28/11): dopo il rettilineo veloce il drone compie una curva
# larga a destra sopra il mare, a nord-nord-ovest del castello; lo sguardo si ferma presto sulla linea castello-San Calogero
# (sud-sud-est) e non si muove più, mentre la traiettoria continua a curvare (al massimo 90 gradi fra sguardo e moto).
# Il drone scende con castello e monte insieme nel quadro, poi esce sulla retta che punta al San Calogero e passa a est del
# castello: il castello esce dal quadro a destra, piano piano, proprio quando il drone arriva a pelo d'acqua.
if VARIANTE == 'L9S':
    def _spezzata_raccordata(V, R):
        """spezzata con raccordi circolari: ritorna punti ogni metro e le ascisse dei vertici (punto di mezzo del raccordo)"""
        pts = [V[0]]; sv = [0.0]
        segs = []
        for i in range(1, len(V) - 1):
            a, b, c = V[i - 1], V[i], V[i + 1]
            u = (b - a) / np.linalg.norm(b - a); w = (c - b) / np.linalg.norm(c - b)
            th = math.acos(max(-1.0, min(1.0, float(u @ w))))
            tl = R[i] * math.tan(th / 2)
            p0 = b - u * tl; p1 = b + w * tl
            cr = u[0] * w[1] - u[1] * w[0]
            nrm = np.array((-u[1], u[0])) if cr > 0 else np.array((u[1], -u[0]))
            O = p0 + nrm * R[i]
            segs.append(('L', pts[-1], p0)); segs.append(('A', p0, p1, O, R[i], th, 1 if cr > 0 else -1))
            pts.append(p1)
        segs.append(('L', pts[-1], V[-1]))
        out = []; acc = 0.0; marks = [0.0]
        for sg in segs:
            if sg[0] == 'L':
                L = float(np.linalg.norm(sg[2] - sg[1])); n = max(1, int(L))
                for k in range(n):
                    out.append(sg[1] + (sg[2] - sg[1]) * k / n)
                acc += L
            else:
                _, p0, p1, O, Rr, th, sgn = sg
                a0 = math.atan2(p0[1] - O[1], p0[0] - O[0]); L = Rr * th; n = max(1, int(L))
                for k in range(n):
                    a = a0 + sgn * th * k / n; out.append(O + Rr * np.array((math.cos(a), math.sin(a))))
                marks.append(acc + L / 2); acc += L
        out.append(V[-1]); marks.append(acc)
        xy = np.array(out); seg = np.linalg.norm(np.diff(xy, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(seg)])
        s1 = np.arange(0, S[-1], 1.0)
        return np.stack([np.interp(s1, S, xy[:, 0]), np.interp(s1, S, xy[:, 1])], 1), s1, np.array(marks)

    NOMI = {1: "acquedotto", 2: "rettilineo veloce", 3: "le quattro chiese", 4: "curva e discesa con castello e monte", 5: "a pelo del mare verso il porto"}
    S9_DIR = math.radians(float(os.environ.get('S9_DIR', '-60')))           # retta finale (verso il San Calogero)
    S9_D = float(os.environ.get('S9_D', '95'))                               # distanza della retta dal castello, a est
    S9_R = float(os.environ.get('S9_R', '130'))                               # raggio della curva
    S9_YFIX = S9_DIR                                                          # sguardo fermo, parallelo alla retta finale
    S9_CAST = np.array((8.0, 2.0, G.RUPE_Z + 22.0))
    S9_Z = [float(v) for v in os.environ.get('S9_Z', '0.05,0.98').split(',')]  # inizio e fine discesa (frazione dell'arco e oltre)
    YAW_OFF_MAX = 90.0

    def _vertici9s():
        P0 = np.array((-749.0, -826.0)); d1 = np.array((math.cos(math.radians(59.8)), math.sin(math.radians(59.8))))
        u = np.array((math.cos(S9_DIR), math.sin(S9_DIR))); A = np.array((-u[1], u[0])) * S9_D
        t, k = np.linalg.solve(np.array([d1, -u]).T, A - P0)
        return [P0, P0 + t * d1, A + u * float(os.environ.get('S9_FINE', '200'))]

    def curva():
        V = _vertici9s()
        xy, s1, mk = _spezzata_raccordata(V, [0, S9_R, 0])
        L = s1[-1]
        th = math.radians(59.8) - S9_DIR; la = S9_R * th
        s_a0 = mk[1] - la / 2; s_a1 = mk[1] + la / 2                           # inizio e fine dell'arco
        s_z0 = s_a0 + S9_Z[0] * la; s_z1 = s_a0 + S9_Z[1] * la + float(os.environ.get('S9_ZX', '-50'))
        if os.environ.get('S9_ACQUA', 'traverso') == 'traverso':
            # 28/11, terza correzione: a pelo d'acqua solo al traverso del castello (metà del fronte delle mura)
            u = np.array((math.cos(S9_DIR), math.sin(S9_DIR))); A = np.array((-u[1], u[0])) * S9_D
            ia = int(min(s_a1, L - 1)); s_z1 = s_a1 + float((A - xy[ia]) @ u) + float(os.environ.get('S9_ZX2', '0'))
        zk = [(0, 36), (100, 40), (330, 100), (480, 125), (s_a0 - 100, 130), (s_z0, 125), (s_z1, 5), (L, 5)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 14.0)
        Q = np.column_stack([xy, z])
        tk = [(0, 1, 35.0), (135, 2, 110.0), (480, 3, 110.0), (s_a0 - 220, 4, float(os.environ.get('S9_V4', '52'))), (s_z1 + float(os.environ.get('S9_T5', '80')), 5, 90.0)]
        idx = np.clip(np.searchsorted([k[0] for k in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); v = gsmooth(np.array([tk[i][2] for i in idx], float), 50.0)
        sc = np.array([0, 135, 480, s_a0 - 220, s_a0, s_z0, s_a1, s_z1, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        LEAD = int(os.environ.get('S9_LEAD', '150'))
        yaw = gsmooth(np.concatenate([head[LEAD:], np.full(LEAD, head[-1])]), 50.0)
        yaw = np.maximum(np.minimum.accumulate(yaw), S9_YFIX)
        yaw = np.maximum(yaw, head - math.radians(YAW_OFF_MAX))
        yaw = gsmooth(yaw, 10.0); yaw = np.minimum.accumulate(yaw)
        off = yaw - head
        # inclinazione: il quadro tiene la cima del mastio nella metà alta e il San Calogero (circa +11 gradi) dentro
        dc = np.hypot(Q[:, 0] - S9_CAST[0], Q[:, 1] - S9_CAST[1])
        pc = np.degrees(np.arctan2(S9_CAST[2] - Q[:, 2], dc))
        target = np.clip(0.5 * (pc + 11.0) - 4.0, -8, 14)
        kk = [(sc[0], -6.0), (sc[1], -9.0), (sc[2], -13.0), (sc[3], -9.0), (sc[4], -4.0), (sc[8], 4.0)]
        base = np.interp(s1, [k for k, _ in kk], [p for _, p in kk])
        w = np.clip((s1 - sc[4]) / 80.0, 0, 1) * np.clip((sc[7] + 80 - s1) / 120.0, 0, 1)
        w = w * w * (3 - 2 * w)
        pit = gsmooth(np.radians(base * (1 - w) + target * w), 12.0)
        return yaw, pit, head, off

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        sc = _c[4]
        f = float(os.environ.get('S9_LENTE', '22'))
        f2 = float(os.environ.get('S9_LENTE2', '18'))
        return float(np.interp(s, [0, sc[2], sc[3], sc[4], sc[6], sc[7], sc[7] + 200, 1e9], [28, 24, 22, f, f2, f2, 30, 30]))

# variante T10 (piano 10, 28/11/2026): progettata da capo sulla geografia REALE (geo_reale.py, origine sui ruderi del
# castello). Partenza accanto alle arcate dell'acquedotto Cornelio (1,1 km a sud-ovest del castello); rettilineo veloce verso
# nord-nord-est sopra le mura, la Misericordia e la Matrice, con il castello in fondo a destra; curva a destra sopra il mare a
# nord della rupe, durante la quale lo sguardo si ferma sulla direzione del San Calogero (sud-sud-est) e il drone scende con
# castello e monte nel quadro; a pelo d'acqua lungo la costa nord il castello esce a destra; ultima curva attorno al capo
# nord-est e volo verso il porto, con il San Calogero di fronte.
if VARIANTE == 'T10':
    def _spezzata_raccordata(V, R):
        """spezzata con raccordi circolari: ritorna punti ogni metro e le ascisse dei vertici (punto di mezzo del raccordo)"""
        pts = [V[0]]; sv = [0.0]
        segs = []
        for i in range(1, len(V) - 1):
            a, b, c = V[i - 1], V[i], V[i + 1]
            u = (b - a) / np.linalg.norm(b - a); w = (c - b) / np.linalg.norm(c - b)
            th = math.acos(max(-1.0, min(1.0, float(u @ w))))
            tl = R[i] * math.tan(th / 2)
            p0 = b - u * tl; p1 = b + w * tl
            cr = u[0] * w[1] - u[1] * w[0]
            nrm = np.array((-u[1], u[0])) if cr > 0 else np.array((u[1], -u[0]))
            O = p0 + nrm * R[i]
            segs.append(('L', pts[-1], p0)); segs.append(('A', p0, p1, O, R[i], th, 1 if cr > 0 else -1))
            pts.append(p1)
        segs.append(('L', pts[-1], V[-1]))
        out = []; acc = 0.0; marks = [0.0]
        for sg in segs:
            if sg[0] == 'L':
                L = float(np.linalg.norm(sg[2] - sg[1])); n = max(1, int(L))
                for k in range(n):
                    out.append(sg[1] + (sg[2] - sg[1]) * k / n)
                acc += L
            else:
                _, p0, p1, O, Rr, th, sgn = sg
                a0 = math.atan2(p0[1] - O[1], p0[0] - O[0]); L = Rr * th; n = max(1, int(L))
                for k in range(n):
                    a = a0 + sgn * th * k / n; out.append(O + Rr * np.array((math.cos(a), math.sin(a))))
                marks.append(acc + L / 2); acc += L
        out.append(V[-1]); marks.append(acc)
        xy = np.array(out); seg = np.linalg.norm(np.diff(xy, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(seg)])
        s1 = np.arange(0, S[-1], 1.0)
        return np.stack([np.interp(s1, S, xy[:, 0]), np.interp(s1, S, xy[:, 1])], 1), s1, np.array(marks)

    import geo_reale as GR
    NOMI = {1: "acquedotto", 2: "rettilineo veloce", 3: "le quattro chiese", 4: "curva sul castello e discesa", 5: "a pelo del mare verso il porto"}
    # piano 11: il rettilineo segue la linea reale dell'acquedotto Cornelio (arcate urbane, OSM), spostato di T10_OFF metri a ovest
    _aq = np.array(GR.AQ_B) - np.array(GR.AQ_A); _aq = _aq / np.linalg.norm(_aq)
    if os.environ.get('T10_LINEA', 'acquedotto') == 'acquedotto':
        _off = float(os.environ.get('T10_OFF', '100')); _back = float(os.environ.get('T10_BACK', '200'))
        _p = np.array(GR.AQ_A) - np.array((_aq[1], -_aq[0])) * _off - _aq * _back
        T10_V = [tuple(_p), None, None, None]; T10_DIR1 = math.atan2(_aq[1], _aq[0])
    else:
        T10_V = [(-535.0, -1150.0), None, None, None]
        T10_DIR1 = math.atan2(220.0 + 1150.0, -150.0 + 535.0)                # piano 10: verso (-150, 220)
    T10_C1Y = float(os.environ.get('T10_C1Y', '300'))
    T10_DIR2 = math.radians(float(os.environ.get('T10_DIR2', '-6')))
    T10_C2X = float(os.environ.get('T10_C2X', '480'))
    T10_DIR3 = math.radians(-65.0)
    T10_FINE = float(os.environ.get('T10_FINE', '420'))
    T10_R = [0, float(os.environ.get('T10_R1', '150')), 0]
    T10_YFIX = math.atan2(GR.SANCAL[1], GR.SANCAL[0])
    if os.environ.get('T10_YFIX'):                                            # piano 11: sguardo finale verso il molo e le pendici
        T10_YFIX = math.radians(float(os.environ['T10_YFIX']))
    T10_CAST = np.array((8.0, 2.0, 80.7 + 26.0))
    YAW_OFF_MAX = 90.0

    def _vertici10():
        P0 = np.array(T10_V[0]); d1 = np.array((math.cos(T10_DIR1), math.sin(T10_DIR1)))
        C1 = P0 + d1 * ((T10_C1Y - P0[1]) / d1[1])
        d2 = np.array((math.cos(T10_DIR2), math.sin(T10_DIR2)))
        return [P0, C1, C1 + d2 * ((T10_C2X - C1[0]) / d2[0])]

    def curva():
        V = _vertici10()
        xy, s1, mk = _spezzata_raccordata(V, T10_R)
        L = s1[-1]
        th1 = T10_DIR1 - T10_DIR2; la1 = T10_R[1] * th1
        s_a0 = mk[1] - la1 / 2; s_a1 = mk[1] + la1 / 2
        zk = [(0, 103), (150, 110), (420, 128), (s_a0 - 60, 130), (s_a0 + 0.15 * la1, 118), (s_a1 + float(os.environ.get('T10_ZX', '-10')), 5), (L, 5)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 14.0)
        Q = np.column_stack([xy, z])
        v4 = float(os.environ.get('T10_V4', '50'))
        tk = [(0, 1, 35.0), (110, 2, 120.0), (650, 3, 120.0), (s_a0 - 240, 4, v4), (s_a1 + 40, 5, 100.0)]
        idx = np.clip(np.searchsorted([k[0] for k in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); v = gsmooth(np.array([tk[i][2] for i in idx], float), 50.0)
        sc = np.array([0, 110, 650, s_a0 - 240, s_a0, s_a0 + 0.15 * la1, s_a1, L - 1, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        # una sola rotazione dello sguardo, a destra: comincia prima della curva e finisce sulla direzione del San Calogero,
        # poi resta ferma (sul tratto finale il moto va verso est e lo sguardo sta 51 gradi a destra del moto)
        i0 = int(sc[4]) - int(os.environ.get('T10_LEAD', '420')); i1 = int(sc[6]) - int(os.environ.get('T10_ANTI', '40'))
        u = np.clip((np.arange(len(s1)) - i0) / float(i1 - i0), 0, 1); u = u * u * (3 - 2 * u)
        yaw = np.where(np.arange(len(s1)) < i0, head, head[i0] + (T10_YFIX - head[i0]) * u)
        yaw = np.maximum(yaw, head - math.radians(YAW_OFF_MAX))
        off = yaw - head
        dc = np.hypot(Q[:, 0] - T10_CAST[0], Q[:, 1] - T10_CAST[1])
        pc = np.degrees(np.arctan2(T10_CAST[2] - Q[:, 2], dc))
        target = np.clip(0.5 * (pc + 12.0) - 4.0, -8, 14)
        kk = [(sc[0], -5.0), (sc[1], -8.0), (sc[2], -12.0), (sc[3], -9.0), (sc[4], -5.0), (sc[8], 4.0)]
        base = np.interp(s1, [k for k, _ in kk], [p for _, p in kk])
        w = np.clip((s1 - sc[4]) / 80.0, 0, 1) * np.clip((sc[6] + 120 - s1) / 120.0, 0, 1)
        w = w * w * (3 - 2 * w)
        pit = gsmooth(np.radians(base * (1 - w) + target * w), 12.0)
        return yaw, pit, head, off

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        sc = _c[4]
        fc = float(os.environ.get('T10_LENTE', '22')); ff = float(os.environ.get('T10_LENTE2', '30'))
        return float(np.interp(s, [0, sc[2], sc[3], sc[4], sc[6], sc[6] + 250, 1e9], [28, 24, 22, fc, fc, ff, ff]))

# variante T12 (piani 12 e 13, 28/11/2026; i valori predefiniti sono quelli del piano 13: punto finale a 600 m, 85 mm): nuovo finale chiesto da Giovanni. Rettilineo accanto alle arcate dell'acquedotto Cornelio
# (sei gradi più a nord della loro linea), veloce sopra la città alta; una curva larga a destra attorno al castello, sempre alla
# quota del castello (90-100 m); lo sguardo gira una sola volta fino alla linea castello-San Calogero e lì si ferma. Il drone
# rallenta fino quasi a fermarsi a nord-nord-ovest del castello: castello in primo piano, San Calogero dietro, focale lunga.
if VARIANTE == 'T12':
    def _spezzata_raccordata(V, R):
        """spezzata con raccordi circolari: ritorna punti ogni metro e le ascisse dei vertici (punto di mezzo del raccordo)"""
        pts = [V[0]]; sv = [0.0]
        segs = []
        for i in range(1, len(V) - 1):
            a, b, c = V[i - 1], V[i], V[i + 1]
            u = (b - a) / np.linalg.norm(b - a); w = (c - b) / np.linalg.norm(c - b)
            th = math.acos(max(-1.0, min(1.0, float(u @ w))))
            tl = R[i] * math.tan(th / 2)
            p0 = b - u * tl; p1 = b + w * tl
            cr = u[0] * w[1] - u[1] * w[0]
            nrm = np.array((-u[1], u[0])) if cr > 0 else np.array((u[1], -u[0]))
            O = p0 + nrm * R[i]
            segs.append(('L', pts[-1], p0)); segs.append(('A', p0, p1, O, R[i], th, 1 if cr > 0 else -1))
            pts.append(p1)
        segs.append(('L', pts[-1], V[-1]))
        out = []; acc = 0.0; marks = [0.0]
        for sg in segs:
            if sg[0] == 'L':
                L = float(np.linalg.norm(sg[2] - sg[1])); n = max(1, int(L))
                for k in range(n):
                    out.append(sg[1] + (sg[2] - sg[1]) * k / n)
                acc += L
            else:
                _, p0, p1, O, Rr, th, sgn = sg
                a0 = math.atan2(p0[1] - O[1], p0[0] - O[0]); L = Rr * th; n = max(1, int(L))
                for k in range(n):
                    a = a0 + sgn * th * k / n; out.append(O + Rr * np.array((math.cos(a), math.sin(a))))
                marks.append(acc + L / 2); acc += L
        out.append(V[-1]); marks.append(acc)
        xy = np.array(out); seg = np.linalg.norm(np.diff(xy, axis=0), axis=1); S = np.concatenate([[0], np.cumsum(seg)])
        s1 = np.arange(0, S[-1], 1.0)
        return np.stack([np.interp(s1, S, xy[:, 0]), np.interp(s1, S, xy[:, 1])], 1), s1, np.array(marks)

    import geo_reale as GR
    NOMI = {1: "acquedotto", 2: "rettilineo veloce", 3: "le quattro chiese", 4: "curva sul castello", 5: "castello e San Calogero"}
    T12_YFIX = math.atan2(GR.SANCAL[1], GR.SANCAL[0])
    _u = np.array((math.cos(T12_YFIX), math.sin(T12_YFIX)))
    T12_D = float(os.environ.get('T12_D', '600'))                           # distanza finale dal castello (m)
    T12_PSTAR = -_u * T12_D                                                 # punto finale sulla linea castello-San Calogero
    T12_Z = float(os.environ.get('T12_Z', '90'))
    T12_DIR1 = math.radians(float(os.environ.get('T12_DIR1', '80')))
    T12_DIR2 = math.radians(float(os.environ.get('T12_DIR2', '20')))
    T12_R = float(os.environ.get('T12_R', '150'))
    T12_LFIN = float(os.environ.get('T12_LENTE', '85'))
    T12_CAST = np.array((8.0, 2.0, 80.7 + 26.0))
    YAW_OFF_MAX = 90.0

    def _vertici12():
        aq = np.array(GR.AQ_B) - np.array(GR.AQ_A); aq /= np.linalg.norm(aq)
        P0 = np.array(GR.AQ_A) - np.array((aq[1], -aq[0])) * float(os.environ.get('T12_OFF', '60')) - aq * float(os.environ.get('T12_BACK', '250'))
        d1 = np.array((math.cos(T12_DIR1), math.sin(T12_DIR1))); d2 = np.array((math.cos(T12_DIR2), math.sin(T12_DIR2)))
        t, k = np.linalg.solve(np.array([d1, -d2]).T, T12_PSTAR - P0)
        return [P0, P0 + t * d1, T12_PSTAR + d2 * float(os.environ.get('T12_OLTRE', '20'))]

    def curva():
        V = _vertici12()
        xy, s1, mk = _spezzata_raccordata(V, [0, T12_R, 0])
        L = s1[-1]
        th = T12_DIR1 - T12_DIR2; la = T12_R * th
        s_a0 = mk[1] - la / 2; s_a1 = mk[1] + la / 2
        s_star = L - float(os.environ.get('T12_OLTRE', '20'))
        zk = [(0, 103), (150, 110), (420, 125), (s_a0 - 100, 125), (s_a1, T12_Z + 5), (s_star, T12_Z), (L, T12_Z)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 20.0)
        Q = np.column_stack([xy, z])
        tk = [(0, 1, 35.0), (110, 2, 120.0), (650, 3, 120.0), (s_a0 - 260, 4, float(os.environ.get('T12_V4', '55'))), (s_star - float(os.environ.get('T12_DEC', '80')), 5, float(os.environ.get('T12_VFIN', '20')))]
        idx = np.clip(np.searchsorted([k[0] for k in tk], s1, side='right') - 1, 0, len(tk) - 1)
        tratto = np.array([tk[i][1] for i in idx]); v = gsmooth(np.array([tk[i][2] for i in idx], float), 50.0)
        sc = np.array([0, 110, 650, s_a0 - 260, s_a0, s_a1, s_star - 120, s_star, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        d = np.gradient(Q[:, :2], axis=0)
        head = gsmooth(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), 4.0)
        i0 = int(sc[4]) - int(os.environ.get('T12_LEAD', '250')); i1 = int(sc[5]) + int(os.environ.get('T12_DOPO', '-20'))
        u = np.clip((np.arange(len(s1)) - i0) / float(i1 - i0), 0, 1); u = u * u * (3 - 2 * u)
        # 28/11 sera, richiesta di Giovanni: nel rettilineo (dagli 8 s) lo sguardo va sulla città, non sulle campagne lungo le mura;
        # dopo l'acquedotto lo sguardo si aggancia al centro della città (presso la Matrice), al massimo 80 gradi a destra del moto
        if os.environ.get('T12_CITTA', '1') == '1':
            cx, cy = float(os.environ.get('T12_CX', '-60')), float(os.environ.get('T12_CY', '-200'))
            bear = np.unwrap(np.arctan2(cy - Q[:, 1], cx - Q[:, 0]))
            bear = np.maximum(bear, head - math.radians(float(os.environ.get('T12_OFFC', '80'))))
            wc = np.clip((s1 - float(os.environ.get('T12_C0', '170'))) / float(os.environ.get('T12_CL', '260')), 0, 1); wc = wc * wc * (3 - 2 * wc)
            base_y = gsmooth(head + (bear - head) * wc, 15.0)
        else:
            base_y = head
        yaw = np.where(np.arange(len(s1)) < i0, base_y, base_y[i0] + (T12_YFIX - base_y[i0]) * u)
        yaw = np.maximum(yaw, head - math.radians(YAW_OFF_MAX))
        yaw = np.minimum.accumulate(gsmooth(yaw, 10.0)); yaw = np.maximum(yaw, T12_YFIX)
        yaw = np.maximum(yaw, head - math.radians(YAW_OFF_MAX - 0.5))            # mai oltre 90 gradi dal moto
        off = yaw - head
        # inclinazione finale: cima del mastio in basso, cima del San Calogero in alto nel quadro
        dc = np.hypot(Q[:, 0] - T12_CAST[0], Q[:, 1] - T12_CAST[1]); pc = np.degrees(np.arctan2(T12_CAST[2] - Q[:, 2], dc))
        ds = np.hypot(Q[:, 0] - GR.SANCAL[0], Q[:, 1] - GR.SANCAL[1]); ps = np.degrees(np.arctan2(GR.SANCAL[2] - Q[:, 2] - ds ** 2 / 2 / 6371000 * 0.87, ds))
        target = float(os.environ.get('T12_WC', '0.62')) * pc + (1 - float(os.environ.get('T12_WC', '0.62'))) * ps
        kk = [(sc[0], -5.0), (sc[1], -8.0), (sc[2], -12.0), (sc[3], -9.0), (sc[4], -5.0), (sc[8], 0.0)]
        base = np.interp(s1, [k for k, _ in kk], [p for _, p in kk])
        w = np.clip((s1 - sc[4]) / 200.0, 0, 1); w = w * w * (3 - 2 * w)
        pit = gsmooth(np.radians(base * (1 - w) + target * w), 12.0)
        return yaw, pit, head, off

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        sc = _c[4]
        # focale: 28-24 mm sulla città, 22 mm nella curva, poi uno zoom lento fino alla focale lunga dell'inquadratura finale
        return float(np.interp(s, [0, sc[2], sc[3], sc[5], sc[7], 1e9], [28, 24, 22, 24, T12_LFIN, T12_LFIN]))

# variante T12 con orbita (provino 7, 28/11 sera, critica di Giovanni al provino 6): «i viraggi devono essere più fluidi, il castello
# deve restare il centro, il perno della curva; niente zoom finale, sfuma dall'inquadratura pre-zoom; movimenti fluidi non a scatto».
# Il rettilineo parte accanto alle arcate e arriva in tangenza a un cerchio di raggio T12_RORB attorno al castello; l'orbita va in senso
# orario fino alla linea castello-San Calogero, sempre con il castello al centro del quadro; focale fissa, velocità e sguardo raccordati.
if VARIANTE == 'T12' and os.environ.get('T12_ORBITA', '1') == '1':
    T12_RORB = float(os.environ.get('T12_RORB', '600'))
    T12_LORB = float(os.environ.get('T12_LORB', '24'))
    T12_CC = np.array((float(os.environ.get('T12_CX', '-60')), float(os.environ.get('T12_CY', '-200')), 60.0))
    T12_MIRA = np.array((8.0, 2.0, float(os.environ.get('T12_MIRAZ', '140'))))     # punto mirato: sopra il mastio, perché il monte entri in alto

    def _smst(x, a, b):
        t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

    def curva():
        aq = np.array(GR.AQ_B) - np.array(GR.AQ_A); aq /= np.linalg.norm(aq)
        P0 = np.array(GR.AQ_A) - np.array((aq[1], -aq[0])) * float(os.environ.get('T12_OFF', '60')) - aq * float(os.environ.get('T12_BACK', '250'))
        C = T12_MIRA[:2]; R = T12_RORB
        dv = C - P0; b = math.atan2(dv[1], dv[0]); d1 = b + math.asin(R / np.linalg.norm(dv))
        phi0 = d1 + math.pi / 2; phiE = T12_YFIX + math.pi
        while phiE > phi0: phiE -= 2 * math.pi
        Tp = C + R * np.array((math.cos(phi0), math.sin(phi0)))
        Ls = float(np.linalg.norm(Tp - P0)); La = R * (phi0 - phiE)
        s1 = np.arange(0, Ls + La, 1.0)
        ph = phi0 - np.clip(s1 - Ls, 0, None) / R
        lin = P0[None] + np.array((math.cos(d1), math.sin(d1)))[None] * np.minimum(s1, Ls)[:, None]
        orb = C[None] + R * np.stack([np.cos(ph), np.sin(ph)], 1)
        xy = np.where((s1 < Ls)[:, None], lin, orb)
        L = s1[-1]
        z0 = float(os.environ.get('T12_Z0', '103')); zs = float(os.environ.get('T12_ZS', '150'))     # 29/11: partenza più bassa, accanto alle arcate
        zk = [(0, z0), (zs, z0 + 7), (420, 125), (Ls - 350, 125), (Ls + 150, T12_Z + 5), (L, T12_Z)]
        z = gsmooth(np.interp(s1, [k for k, _ in zk], [v for _, v in zk]), 60.0)
        Q = np.column_stack([xy, z])
        vk = [(0, 35.0), (260, 120.0), (Ls - 450, 120.0), (Ls + 50, float(os.environ.get('T12_V4', '65'))), (L - 120, float(os.environ.get('T12_VFIN', '35'))), (L, float(os.environ.get('T12_VFIN', '35')))]
        v = gsmooth(np.interp(s1, [k for k, _ in vk], [x for _, x in vk]), 120.0)
        tratto = np.select([s1 < 110, s1 < 650, s1 < Ls - 200, s1 < L - 150], [1, 2, 3, 4], 5)
        sc = np.array([0, 110, 650, Ls - 200, Ls, L - 150, L - 120, L - 20, L - 1])
        return Q, s1, tratto, v, sc

    def _angoli():
        Q, s1, tratto, v, sc = curva()
        Ls = sc[4]
        d = np.gradient(Q[:, :2], axis=0)
        head = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        hv = np.column_stack([np.cos(head), np.sin(head), np.full(len(s1), math.tan(math.radians(-6)))])
        wcast = _smst(s1, Ls - 650, Ls - 50)[:, None]
        aim = T12_CC[None] * (1 - wcast) + T12_MIRA[None] * wcast
        av = aim - Q; av /= np.linalg.norm(av[:, :2], axis=1)[:, None]
        wc = _smst(s1, float(os.environ.get('T12_C0', '110')), float(os.environ.get('T12_C0', '110')) + float(os.environ.get('T12_CL', '700')))[:, None]
        g = hv * (1 - wc) + av * wc
        raw = np.unwrap(np.arctan2(g[:, 1], g[:, 0]))
        bc = np.unwrap(np.arctan2(T12_MIRA[1] - Q[:, 1], T12_MIRA[0] - Q[:, 0]))
        bc += 2 * math.pi * np.round((raw[0] - bc[0]) / (2 * math.pi))
        yaw = bc + gsmooth(raw - bc, float(os.environ.get('T12_SY', '200')))     # nell'orbita lo scarto è zero: castello esattamente al centro
        # 29/11 (Giovanni): all'inizio lo sguardo gira un po' verso est, sulle arcate dell'acquedotto, e rientra dolcemente
        yaw = yaw - math.radians(float(os.environ.get('T12_EST', '22'))) * (1 - _smst(s1, float(os.environ.get('T12_EST0', '120')), float(os.environ.get('T12_EST1', '520'))))
        pit = gsmooth(np.arctan2(g[:, 2], np.hypot(g[:, 0], g[:, 1])), 30.0)
        return yaw, pit, head, yaw - head

    def guarda(s):
        Q, s1 = _CURVA
        i = int(min(max(round(s), 0), len(s1) - 1)); y, p = _YAW_L[i], _PIT_L[i]
        return Q[i] + 300.0 * np.array((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))

    def lente(s):
        return T12_LORB

_c = curva(); _CURVA = (_c[0], _c[1])
if VARIANTE in ('L', 'L9', 'L9R', 'L9S', 'T10', 'T12'):
    _YAW_L, _PIT_L, _HEAD_L, _OFF_L = _angoli()

if IDX is not None:
    _sc = _c[4]; _n = np.arange(len(_sc))
    _ix = lambda i: float(np.interp(i, _n, _sc)) if i < len(_sc) - 1 else (99999.0 if i > 50 else float(_sc[-1]))
    LOOK = [(_ix(i), p) for i, p in IDX['look']]
    LENS = [(_ix(i), m) for i, m in IDX['lens']]
BIS = None if VARIANTE in ('L', 'L9', 'L9R', 'L9S', 'T10', 'T12') else (962.0, 1242.0) if VARIANTE == 'S' else ((_ix(IDX['bis'][0]), _ix(IDX['bis'][1])) if VARIANTE == 'C' else None)
_P, _tf, _tr, D_NAT, L_TOT, _Sf = percorso()
BATTUTA = 60.0 / 108.1 * 4.0                       # sigla a 108,1 BPM: battuta di 2,2202 s
BATTUTE = int(math.ceil(D_NAT / BATTUTA - 0.1)) if VARIANTE not in ('S', 'C', 'L', 'L9', 'L9R', 'L9S', 'T10', 'T12') else int(round(D_NAT / BATTUTA))
DURATA = BATTUTE * BATTUTA                          # durata naturale arrotondata a battute intere

if __name__ == '__main__':
    print('ascisse dei punti di controllo:', [int(s) for s in ascisse()])
    print('naturale %.1f s, lunghezza %.0f m, durata scelta %.2f s = %d battute' % (D_NAT, L_TOT, DURATA, BATTUTE))
    P, tf, tratto, D, L, Sf = percorso(DURATA)
    sp = np.linalg.norm(np.diff(P, axis=0), axis=1) * FPS
    acc = np.diff(gsmooth(sp, 3)) * FPS
    print('velocità massima %.1f m/s, accelerazione massima %.1f m/s2' % (sp.max(), np.abs(acc).max()))
    for k in range(1, 6):
        m = tratto == k
        print(k, NOMI[k], 'da %.1f a %.1f s' % (tf[m][0], tf[m][-1]), 'quota %.0f-%.0f' % (P[m, 2].min(), P[m, 2].max()),
              'vel %.0f-%.0f media %.0f' % (sp[m[:-1]].min(), sp[m[:-1]].max(), sp[m[:-1]].mean()))
    for nm, pt in (('castello', (0, 0, 115)), ('San Calogero', (G.SANCAL[0], G.SANCAL[1], 1326)), ('San Giacomo', (G.SANGIACOMO[0], G.SANGIACOMO[1], 45)),
                   ('Saccari', (G.SACCARI[0], G.SACCARI[1], 50)), ('chiesette', (-182, -118, 82)), ('anfiteatro', (G.ANFI[0], G.ANFI[1], 80)),
                   ('bagni', (G.BAGNI[0][0], G.BAGNI[0][1], 5)), ('scalo', (450, -665, 1)), ('nave', (NAVE[0], NAVE[1], 6))):
        m, lato = visibile(P, Sf, pt, 1.0 if nm == 'San Calogero' else 0.85)
        print('%-13s' % nm, ['%.1f-%.1f' % iv for iv in intervalli(m, tf)])
    mc, lc = visibile(P, Sf, (0, 0, 115)); ms, _ = visibile(P, Sf, (G.SANCAL[0], G.SANCAL[1], 1326), 1.0)
    print('castello e San Calogero insieme:', ['%.1f-%.1f' % iv for iv in intervalli(mc & ms, tf)])
    pt = pitch(P, Sf)
    print('inclinazione dello sguardo negli ultimi 4 s:', [int(x) for x in pt[-120::15]])
