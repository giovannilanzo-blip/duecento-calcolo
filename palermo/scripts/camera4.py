# -*- coding: utf-8 -*-
"""
Volo su Palermo, versione 4 (27/11/2026): percorso dei monumenti in scala reale, senza dipendenze da Blender.
Ordine: la Zisa con la peschiera e il Genoardo (allontanamento dalla facciata) -> planata verso la città ->
fronte orientale del Palazzo Reale -> San Giovanni degli Eremiti con il chiostro -> a sud del Cassaro
fino a San Cataldo e alla Martorana -> discesa sulla Vucciria.
Coordinate: x verso est, y verso nord, metri. La traiettoria è una curva liscia per punti di controllo; la
velocità dipende dall'ascissa curvilinea: lenta davanti ai monumenti, rapida e alta nei trasferimenti, con
raccordi dolci; la velocità di crociera si ricava dalla durata scelta.
"""
import math
import numpy as np

# punti di passaggio della camera (x, y, z)
CTRL = [
    (-1500.0, 696.0, 12.0),     # davanti alla Zisa, oltre la peschiera
    (-1468.0, 683.0, 19.0),
    (-1432.0, 664.0, 31.0),
    (-1392.0, 636.0, 52.0),
    (-1320.0, 572.0, 95.0),
    (-1180.0, 440.0, 150.0),
    (-960.0, 260.0, 175.0),
    (-720.0, 90.0, 160.0),
    (-520.0, -20.0, 110.0),
    (-395.0, -62.0, 74.0),      # sopra la testa del Cassaro, a nord-est del Palazzo
    (-338.0, -110.0, 58.0),
    (-322.0, -175.0, 54.0),     # lungo la fronte orientale del Palazzo, a 90 m
    (-328.0, -250.0, 54.0),
    (-345.0, -322.0, 58.0),
    (-398.0, -392.0, 56.0),     # San Giovanni degli Eremiti da nord-est, il chiostro oltre la chiesa
    (-362.0, -452.0, 78.0),
    (-285.0, -470.0, 100.0),
    (-150.0, -455.0, 140.0),
    (60.0, -405.0, 160.0),
    (330.0, -330.0, 130.0),
    (520.0, -278.0, 75.0),
    (610.0, -246.0, 46.0),      # San Cataldo da sud, tre cupole in fila, la Martorana dietro
    (668.0, -233.0, 40.0),
    (725.0, -212.0, 44.0),
    (800.0, -150.0, 48.0),
    (862.0, -60.0, 42.0),
    (902.0, 2.0, 38.0),         # sopra il Cassaro, la Vucciria davanti
]

# zone lente: punto (x, y) vicino al quale la camera rallenta, semiampiezza (m) e velocità (m/s)
LENTE = [
    ((-1460.0, 678.0), 60.0, 38.0),
    ((-330.0, -190.0), 110.0, 46.0),
    ((-372.0, -440.0), 70.0, 48.0),
    ((650.0, -248.0), 55.0, 42.0),
]
RAMPA = 230.0          # lunghezza dei raccordi di velocità (m)
V_INIZIO = 28.0
V_FINE = 7.0
FINE_RAMPA = 260.0

# punti guardati: nome, punto, finestra in secondi del progetto rispetto alla durata (frazioni 0..1)
MONUMENTI = [
    ('la Zisa', (-1566.0, 657.0, 11.0)),
    ('Palazzo Reale', (-430.0, -150.0, 13.0)),
    ('San Giovanni degli Eremiti', (-462.0, -437.0, 6.0)),
    ('San Cataldo', (659.0, -171.0, 7.5)),
    ('la Vucciria', (979.0, 110.0, 2.0)),
]


def catmull(pts, n=40):
    P = [np.array(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        # centripeta
        t0 = 0.0
        t1 = t0 + np.linalg.norm(p1 - p0) ** 0.5
        t2 = t1 + np.linalg.norm(p2 - p1) ** 0.5
        t3 = t2 + np.linalg.norm(p3 - p2) ** 0.5
        for k in range(n):
            t = t1 + (t2 - t1) * k / n
            A1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            A2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            A3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
            B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
            out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    out.append(P[-2])
    return np.array(out)


def gsmooth(a, sig):
    if sig <= 0:
        return np.asarray(a, float)
    n = int(3 * sig)
    k = np.arange(-n, n + 1); g = np.exp(-0.5 * (k / sig) ** 2); g /= g.sum()
    a = np.asarray(a, float)
    ap = np.concatenate([a[0] + (a[0] - a[1]) * np.arange(n, 0, -1), a, a[-1] + (a[-1] - a[-2]) * np.arange(1, n + 1)])
    return np.convolve(ap, g, mode='valid')


def ss(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def curva():
    d = catmull(CTRL, 60)
    for k in range(3):
        d[:, k] = gsmooth(d[:, k], 25)
    seg = np.linalg.norm(np.diff(d, axis=0), axis=1)
    S = np.concatenate([[0], np.cumsum(seg)])
    return d, S


def profilo(S, d, vmax):
    L = S[-1]
    v = np.full(S.shape, vmax)
    for (x, y), w, vl in LENTE:
        sc = S[np.argmin(np.hypot(d[:, 0] - x, d[:, 1] - y))]
        b = 1 - ss((np.abs(S - sc) - w) / RAMPA)
        v = np.minimum(v, vl + (vmax - vl) * (1 - b))
    v = np.minimum(v, V_INIZIO + (vmax - V_INIZIO) * ss(S / RAMPA * 1.4))
    v = np.minimum(v, V_FINE + (vmax - V_FINE) * ss((L - S) / FINE_RAMPA))
    return v


def tempi(S, v):
    dt = np.diff(S) / ((v[:-1] + v[1:]) / 2)
    return np.concatenate([[0], np.cumsum(dt)])


def trova_vmax(S, d, dur):
    lo, hi = 50.0, 3000.0
    for _ in range(60):
        m = (lo + hi) / 2
        if tempi(S, profilo(S, d, m))[-1] > dur:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def slerp(a, b, w):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    c = np.clip(a @ b, -1, 1); om = math.acos(c)
    if om < 1e-4:
        return a
    return (math.sin((1 - w) * om) * a + math.sin(w * om) * b) / math.sin(om)


# regia dello sguardo: (secondo di inizio, secondo di fine del raccordo, soggetto) con soggetto = indice
# di MONUMENTI oppure 'avanti' (direzione di volo, leggermente verso il basso). I secondi sono riferiti
# alla durata di progetto e si ricavano dai tempi di passaggio vicino ai monumenti.
def regia(TT, pos, vel, dur, palazzo=False):
    nf = len(TT)
    def avanti(f):
        v = vel[f].copy(); v[2] = 0
        v /= np.linalg.norm(v) + 1e-9
        return v * math.cos(math.radians(24)) + np.array([0, 0, -math.sin(math.radians(24))])
    def verso(i, f):
        return np.array(MONUMENTI[i][1]) - pos[f]
    # istanti di massima vicinanza ai monumenti
    tmin = []
    for i, (n, p) in enumerate(MONUMENTI):
        dd = np.linalg.norm(pos - np.array(p), axis=1)
        tmin.append(TT[int(np.argmin(dd))])
    tz, tp, ts, tc, tv = tmin
    # sequenza: soggetto, inizio e fine del raccordo (secondi reali); lo sguardo si fonde in imbardata e beccheggio
    k = dur / DUR_PROGETTO
    seq = [(0, 0.0, 0.0),
           (1, 2.0 * k, 4.4 * k),              # dalla Zisa al Palazzo che compare davanti
           (2, 8.4 * k, 9.9 * k),            # dal Palazzo a San Giovanni
           ('avanti', 11.2 * k, 13.9 * k),
           (3, 13.5 * k, 14.6 * k),            # San Cataldo compare davanti
           (4, 16.3 * k, 18.3 * k),            # discesa sulla Vucciria
           ]
    if palazzo:
        seq = seq[:2]
    def yp(vec):
        return math.atan2(vec[1], vec[0]), math.atan2(vec[2], math.hypot(vec[0], vec[1]))
    fw = np.zeros((nf, 3))
    for f in range(nf):
        t = TT[f]
        y0, p0 = yp(verso(0, f))
        for subj, a, b in seq[1:]:
            w = float(ss((t - a) / (b - a)))
            if w <= 0:
                continue
            y1, p1 = yp(avanti(f) if subj == 'avanti' else verso(subj, f))
            dy = (y1 - y0 + math.pi) % (2 * math.pi) - math.pi
            if subj == 'avanti' and dy < -0.5:        # dopo San Giovanni la camera gira a sinistra, verso est
                dy += 2 * math.pi
            y0 = y0 + dy * w; p0 = p0 + (p1 - p0) * w
        fw[f] = (math.cos(p0) * math.cos(y0), math.cos(p0) * math.sin(y0), math.sin(p0))
    return fw, tmin



# ancore temporali: (indice del punto di controllo, secondo nella durata di progetto)
DUR_PROGETTO = 20.0
ANCORE = [(0, 0.0), (3, 2.4), (9, 6.6), (12, 9.0), (14, 10.8), (16, 12.2), (21, 15.5), (23, 16.9), (len(CTRL) - 1, 20.0)]


def pchip(x, y, xq):
    x = np.asarray(x, float); y = np.asarray(y, float)
    h = np.diff(x); dl = np.diff(y) / h
    m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if dl[i - 1] * dl[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    m[0] = dl[0] * 0.5 if len(x) > 2 else dl[0]
    m[-1] = dl[-1] * 0.12
    out = np.zeros(len(xq))
    for j, q in enumerate(xq):
        i = int(np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2))
        t = (q - x[i]) / h[i]
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
        out[j] = h00 * y[i] + h10 * h[i] * m[i] + h01 * y[i + 1] + h11 * h[i] * m[i + 1]
    return out


def s_ancore(d, S):
    out = []
    for i, t in ANCORE:
        p = np.array(CTRL[i])
        out.append((t, S[int(np.argmin(np.linalg.norm(d - p, axis=1)))]))
    out[0] = (0.0, 0.0); out[-1] = (ANCORE[-1][1], S[-1])
    return out

LENS_KEYS = None
PALAZZO_DUR = 5 * 4 * 60.0 / 108.1        # 5 battute da 2,22 s (108,1 BPM) = 11,1 s
PALAZZO_D = 108.0                         # metri di frenata dopo il fotogramma 210


def traiettoria(dur, fps=30, palazzo=False):
    d, S = curva()
    vmax = 0.0
    nf = int(round(dur * fps))
    TT = np.arange(nf) / fps
    an = s_ancore(d, S)
    s_of_t = pchip([a[0] for a in an], [a[1] for a in an], TT * DUR_PROGETTO / dur)
    s_of_t = gsmooth(s_of_t, 10.0 * dur / DUR_PROGETTO)
    s_of_t = np.clip(s_of_t, 0, S[-1])
    if palazzo:
        # 27/11, decisione di Giovanni: il volo finisce sul Palazzo dei Normanni. Fino al fotogramma F0 la
        # traiettoria resta quella a 20 s (fotogrammi già resi validi); poi la camera rallenta con una curva
        # cubica e si posa davanti al prospetto orientale, con una deriva lentissima per la dissolvenza.
        F0 = 210
        n2 = int(round(PALAZZO_DUR * fps))
        v0 = (s_of_t[F0 + 1] - s_of_t[F0 - 1]) * fps / 2
        vd = 2.0
        D = PALAZZO_D
        Tq = 3 * D / (v0 - vd)
        tt = (np.arange(n2) - F0) / fps
        u = np.clip(tt / Tq, 0, 1)
        s2 = np.where(tt <= 0, np.concatenate([s_of_t, np.zeros(max(0, n2 - nf))])[:n2],
                      s_of_t[F0] + D * (1 - (1 - u) ** 3) + vd * np.maximum(tt, 0))
        s_of_t = s2
        nf = n2
        TT = np.arange(nf) / fps
    pos = np.stack([np.interp(s_of_t, S, d[:, k]) for k in range(3)], 1)
    vel = np.gradient(pos, axis=0) * fps
    fw, tmin = regia(TT, pos, vel, dur, palazzo)
    for k in range(3):
        fw[:, k] = gsmooth(fw[:, k], 5.0)
    fw /= np.linalg.norm(fw, axis=1)[:, None]
    # focale: un poco più lunga quando un monumento è lontano e in quadro
    lens = np.full(nf, 30.0)
    for i, (n, p) in enumerate(MONUMENTI[:4]):
        dd = np.linalg.norm(pos - np.array(p), axis=1)
        dirn = (np.array(p) - pos) / dd[:, None]
        al = np.einsum('ij,ij->i', dirn, fw)
        lens = np.maximum(lens, 30.0 + 24.0 * ss((dd - 110) / 320) * ss((al - 0.97) / 0.025))
    k = dur / DUR_PROGETTO
    if palazzo:
        k = 1e6
    lens = np.maximum(lens, 30.0 + 7.0 * ss((TT - 9.7 * k) / (0.7 * k)) * (1 - ss((TT - 11.4 * k) / (0.7 * k))))   # San Giovanni più grande
    lens = np.maximum(lens, 30.0 + 10.0 * ss((TT - 17.8 * dur / DUR_PROGETTO) / (1.7 * dur / DUR_PROGETTO)))
    if palazzo:
        lens = np.where(TT > 8.0, lens, lens)
        lens = np.maximum(lens, 30.0 + 3.0 * ss((TT - 9.4) / 1.7))      # leggero avvicinamento finale
    lens = gsmooth(lens, 12.0)
    vh = np.linalg.norm(vel[:, :2], axis=1)
    hd = np.unwrap(np.arctan2(vel[:, 1], vel[:, 0]))
    om = gsmooth(np.gradient(hd) * fps, 12.0)
    roll = gsmooth(np.clip(0.5 * np.arctan(np.minimum(vh, 60.0) * om / 9.81), -math.radians(8), math.radians(8)), 12.0)
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=np.linalg.norm(vel, axis=1), vmax=vmax,
                L=S[-1], tmin=tmin, yaw=np.unwrap(np.arctan2(fw[:, 1], fw[:, 0])), pitch=np.arcsin(np.clip(fw[:, 2], -1, 1)))


def in_quadro(tr, f, p, sensor=36.0, aspect=16 / 9):
    c = tr['pos'][f]; fw = tr['fw'][f]
    up = np.array([0, 0, 1.0]); rt = np.cross(fw, up); rt /= np.linalg.norm(rt); u = np.cross(rt, fw)
    r = tr['roll'][f]
    u2 = u * math.cos(r) - rt * math.sin(r); r2 = np.cross(fw, u2)
    d = np.array(p) - c
    z = d @ fw
    if z <= 0:
        return None
    hx = (sensor / 2) / tr['lens'][f]; hy = hx / aspect
    return (d @ r2) / z / hx, (d @ u2) / z / hy, float(np.linalg.norm(d))


def rapporto(dur, passo=15):
    tr = traiettoria(dur)
    sp = tr['speed']
    out = ['durata %.1f s, %d fotogrammi, lunghezza %.0f m, v crociera %.0f m/s, v max %.0f, media %.0f' % (
        dur, tr['nf'], tr['L'], tr['vmax'], sp.max(), tr['L'] / dur)]
    acc = np.gradient(sp) * 30
    yr = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', tr['fw'][1:], tr['fw'][:-1]), -1, 1)) * 30); pr = np.degrees(np.gradient(tr['pitch']) * 30)
    out.append('accelerazione max %.0f / %.0f m/s2; rotazione max imbardata %.0f gradi/s, beccheggio %.0f gradi/s' % (
        acc.max(), acc.min(), np.abs(yr).max(), np.abs(pr).max()))
    out.append('vicinanza massima ai monumenti (s): ' + ', '.join('%s %.1f' % (n, t) for (n, p), t in zip(MONUMENTI, tr['tmin'])))
    # secondi in quadro (centro entro il 70% del fotogramma) per ogni monumento
    for n, p in MONUMENTI:
        fr = [f for f in range(tr['nf']) if (lambda q: q is not None and abs(q[0]) < 0.7 and abs(q[1]) < 0.7 and q[2] < 600)(in_quadro(tr, f, p))]
        if fr:
            out.append('  %s: in quadro (entro 600 m) %.1f s, da %.1f a %.1f s' % (n, len(fr) / 30, fr[0] / 30, fr[-1] / 30))
    for f in range(0, tr['nf'], passo):
        s = 't=%5.1f pos=(%6.0f %6.0f %4.0f) v=%4.0f lens=%2.0f yaw=%5.0f pitch=%4.0f roll=%4.1f | ' % (
            f / 30, *tr['pos'][f], sp[f], tr['lens'][f], math.degrees(tr['yaw'][f]), math.degrees(tr['pitch'][f]), math.degrees(tr['roll'][f]))
        for n, p in MONUMENTI:
            q = in_quadro(tr, f, p)
            if q and abs(q[0]) < 1 and abs(q[1]) < 1:
                s += '%s (%.2f,%.2f) %.0fm  ' % (n.split()[-1], q[0], q[1], q[2])
        out.append(s)
    return tr, '\n'.join(out)


if __name__ == '__main__':
    import sys
    for a in sys.argv[1:]:
        dur = float(a)
        tr, txt = rapporto(dur)
        print(txt if a == sys.argv[-1] else txt.split('\n')[0] + '\n' + '\n'.join(txt.split('\n')[1:8]))
        print()


# ================================================================== volo dalla Cala (28/11/2026)
# Decisione di Giovanni: dalla Cala si risale lungo il Cassaro fino alla Cattedrale e al Palazzo dei Normanni.
# Con velocità non oltre circa 35 m/s e 7 battute (15,5 s) la camera percorre circa 440 m in linea retta
# sopra la Cala, lungo l'asse del Cassaro; la Cattedrale e il Palazzo, a 1,2-1,6 km, entrano in campo con
# una focale che si allunga gradualmente fino a posarsi sul Palazzo (Torre Pisana in testa al Cassaro).
CALA_DUR = 7 * 4 * 60.0 / 108.1                 # 7 battute da 2,22 s = 15,54 s
CALA_P0 = (1680.0, 80.0, 58.0)                   # sopra l'imboccatura della Cala, sull'asse del Cassaro
CALA_P1 = (1268.0, 65.0, 132.0)                  # appena dentro le mura, all'inizio del Cassaro
CALA_T_LOOK = [(0.0, (1505.0, 190.0, 0.0)),      # la Cala: catena, Castello a Mare, galee e navi
               (3.0, (1380.0, 120.0, 0.0)),
               (8.5, (-60.0, -40.0, 10.0)),      # la Cattedrale e il Palazzo lungo l'asse
               (12.5, (-405.0, -128.0, 14.0)),   # il Palazzo: Torre Pisana e prospetto orientale
               (15.6, (-410.0, -134.0, 14.0))]
CALA_LENS = [(0.0, 28.0), (3.5, 28.0), (8.0, 70.0), (12.6, 175.0), (15.6, 190.0)]
CALA_VMAX = 35.0


def traiettoria_cala(fps=30):
    nf = int(round(CALA_DUR * fps))
    TT = np.arange(nf) / fps
    p0 = np.array(CALA_P0); p1 = np.array(CALA_P1)
    L = np.linalg.norm(p1 - p0)
    # profilo di velocità: avvio dolce, crociera, frenata lunga, ultimi 1,5 s quasi fermi
    T = CALA_DUR
    v = np.ones(nf)
    v *= 0.35 + 0.65 * ss(TT / 2.5)                 # avvio già in movimento (dissolvenza d'entrata)
    v *= 1 - ss((TT - (T - 4.8)) / 3.4) * 0.97       # frenata fino a circa 1 m/s
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)])
    s *= L / s[-1]
    u = s / L
    pos = p0[None, :] + (p1 - p0)[None, :] * u[:, None]
    # leggera salita più marcata all'inizio (si stacca dalla Cala), poi quota costante
    pos[:, 2] = p0[2] + (p1[2] - p0[2]) * np.sqrt(np.clip(u, 0, 1)) ** 1.0 * 0 + (p1[2] - p0[2]) * (1 - (1 - u) ** 1.6)
    vel = np.gradient(pos, axis=0) * fps
    # sguardo: interpolazione dei punti guardati in imbardata e beccheggio
    tk = [k[0] for k in CALA_T_LOOK]
    fw = np.zeros((nf, 3))
    for f in range(nf):
        t = TT[f]
        i = int(np.clip(np.searchsorted(tk, t) - 1, 0, len(tk) - 2))
        w = float(ss((t - tk[i]) / (tk[i + 1] - tk[i])))
        def yp(q):
            d = np.array(q) - pos[f]
            return math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1]))
        y0, q0 = yp(CALA_T_LOOK[i][1]); y1, q1 = yp(CALA_T_LOOK[i + 1][1])
        dy = (y1 - y0 + math.pi) % (2 * math.pi) - math.pi
        yy = y0 + dy * w; pp = q0 + (q1 - q0) * w
        fw[f] = (math.cos(pp) * math.cos(yy), math.cos(pp) * math.sin(yy), math.sin(pp))
    for k in range(3):
        fw[:, k] = gsmooth(fw[:, k], 6.0)
    fw /= np.linalg.norm(fw, axis=1)[:, None]
    lt = [k[0] for k in CALA_LENS]; lv = [k[1] for k in CALA_LENS]
    # focale: interpolazione geometrica (lo zoom appare uniforme) e smussata
    lens = np.exp(gsmooth(pchip(lt, np.log(lv), TT), 10.0))
    roll = np.zeros(nf)
    speed = np.linalg.norm(vel, axis=1)
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=speed, vmax=speed.max(), L=L, tmin=[],
                yaw=np.unwrap(np.arctan2(fw[:, 1], fw[:, 0])), pitch=np.arcsin(np.clip(fw[:, 2], -1, 1)))


# ================================================================== volo dalla Cala, versione 2 (28/11/2026)
# Scelta di Giovanni: «volo vero, tratto breve». La camera parte sul fondo interno della Cala guardando verso
# l'imboccatura (Castello a Mare, catena, galee) mentre già arretra verso ovest e sale; poi si gira e plana davvero
# lungo il Cassaro, alta, fino a vedere la Cattedrale da vicino, e chiude sul Palazzo con una focale moderata.
CALA2_BATTUTE = 9
CALA2_DUR = CALA2_BATTUTE * 4 * 60.0 / 108.1          # 19,98 s
CALA2_X0 = 1150.0                                     # fondo interno della Cala, testa del Cassaro
CALA2_VC = 51.0                                       # crociera nel tratto alto
CALA2_V0 = 22.0                                       # già in movimento sotto la dissolvenza
CALA2_DY = -22.0                                      # leggermente a sud dell'asse: la Cattedrale (a nord) si vede di lato
CALA2_LOOK_CALA = (1470.0, 175.0, 0.0)
CALA2_LOOK_CATT = (0.0, 0.0, 2.0) 
CALA2_LOOK_PAL = (-425.0, -150.0, 11.0)      # il Palazzo dei Normanni al centro
CALA2_LENS = [(0.0, 28.0), (5.8, 28.0), (8.6, 75.0), (11.0, 105.0), (13.5, 110.0), (17.0, 131.0), (20.0, 135.0)]


def cassaro_y(x):
    return 62.0 + (x - 1235.0) * 172.0 / 1645.0


def traiettoria_cala2(fps=30, vc=None):
    vc = vc or CALA2_VC
    T = CALA2_DUR
    nf = int(round(T * fps))
    TT = np.arange(nf) / fps
    v = CALA2_V0 + (vc - CALA2_V0) * ss((TT - 2.2) / 4.0)          # avvio lento sulla Cala, accelerazione dolce
    v = v * (1 - ss((TT - (T - 5.0)) / 3.5) * 0.985)                 # frenata, poi 1,5 s quasi fermi
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)])
    L = s[-1]
    x = CALA2_X0 - s * (1645.0 / math.hypot(1645.0, 172.0))
    y = np.array([cassaro_y(q) for q in x]) + CALA2_DY * ss(s / 250.0)
    u = s / L
    z = 70.0 + 92.0 * ss((TT - 1.5) / 7.5) - 95.0 * ss((TT - 9.5) / 8.0)     # sale a circa 160 m, poi plana fino a circa 67 m
    pos = np.stack([x, y, z], 1)
    vel = np.gradient(pos, axis=0) * fps
    def yp(f, q):
        d = np.array(q) - pos[f]
        return math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1]))
    fw = np.zeros((nf, 3))
    for f in range(nf):
        t = TT[f]
        ya, pa = yp(f, CALA2_LOOK_CALA)
        yc, pc = yp(f, CALA2_LOOK_CATT)
        yq, pq = yp(f, CALA2_LOOK_PAL)
        w1 = float(ss((t - 3.2) / 3.6))           # dalla Cala alla Cattedrale: giro di circa 180 gradi passando per nord
        dy = (yc - ya) % (2 * math.pi)            # verso antiorario (per nord)
        yy = ya + dy * w1; pp = pa + (pc - pa) * w1
        w2 = float(ss((t - 13.0) / 3.8))          # dalla Cattedrale al Palazzo
        d2 = (yq - yy + math.pi) % (2 * math.pi) - math.pi
        yy = yy + d2 * w2; pp = pp + (pq - pp) * w2
        fw[f] = (math.cos(pp) * math.cos(yy), math.cos(pp) * math.sin(yy), math.sin(pp))
    for k in range(3):
        fw[:, k] = gsmooth(fw[:, k], 5.0)
    fw /= np.linalg.norm(fw, axis=1)[:, None]
    lt = [k[0] for k in CALA2_LENS]; lv = [k[1] for k in CALA2_LENS]
    lens = np.exp(gsmooth(pchip(lt, np.log(lv), TT), 10.0))
    # rollio lieve durante il giro, proporzionale alla velocità di imbardata
    yawr = np.unwrap(np.arctan2(fw[:, 1], fw[:, 0]))
    om = gsmooth(np.gradient(yawr) * fps, 8.0)
    roll = gsmooth(np.clip(-0.06 * om, -math.radians(5), math.radians(5)), 8.0)
    speed = np.linalg.norm(vel, axis=1)
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=speed, vmax=speed.max(), L=L, tmin=[],
                yaw=yawr, pitch=np.arcsin(np.clip(fw[:, 2], -1, 1)))


# ================================================================== volo dalla Cala, versione 3 (28/11/2026)
# Decisione di Giovanni: la scena breve del porto esce dal video e le sue 2 battute passano al volo (11 battute).
# Stessa partenza dal fondo della Cala; poi volo vero lungo il Cassaro fino a circa 200 m dalla Cattedrale,
# con focale corta sulla Cattedrale, e posa finale sul Palazzo dei Normanni con focale moderata.
CALA3_BATTUTE = 11
CALA3_DUR = CALA3_BATTUTE * 4 * 60.0 / 108.1          # 24,42 s
CALA3_X0 = 1150.0
CALA3_LOOK_CALA = (1470.0, 175.0, 0.0)
CALA3_LOOK_CATT = (0.0, 0.0, 4.0)
CALA3_LOOK_PAL = (-425.0, -150.0, 11.0)
CALA3_LENS = [(0.0, 28.0), (6.0, 28.0), (10.0, 40.0), (16.0, 46.0), (19.0, 52.0), (21.5, 80.0), (23.0, 92.0), (24.5, 95.0)]


def traiettoria_cala3(fps=30, v_alto=55.0, v_basso=46.0):
    T = CALA3_DUR
    nf = int(round(T * fps))
    TT = np.arange(nf) / fps
    # velocità orizzontale: 22 m/s sulla Cala, 46 in salita, 55 nel tratto alto, di nuovo 46 scendendo verso la Cattedrale
    v = 22.0 + (v_basso - 22.0) * ss((TT - 2.4) / 3.2)
    v = v + (v_alto - v_basso) * ss((TT - 6.0) / 2.5) * (1 - ss((TT - 13.0) / 3.0))
    v = v * (1 - ss((TT - (T - 5.6)) / 4.0) * 0.985)                  # frenata, poi 1,5 s quasi fermi
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)])
    L = s[-1]
    x = CALA3_X0 - s * (1645.0 / math.hypot(1645.0, 172.0))
    y = np.array([cassaro_y(q) for q in x]) - 24.0 * ss(s / 250.0)
    z = 70.0 + 80.0 * ss((TT - 1.5) / 7.0) - 62.0 * ss((TT - 12.0) / 7.5)   # sale a 150 m, poi scende a circa 88 m
    pos = np.stack([x, y, z], 1)
    vel = np.gradient(pos, axis=0) * fps
    def yp(f, q):
        d = np.array(q) - pos[f]
        return math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1]))
    fw = np.zeros((nf, 3))
    for f in range(nf):
        t = TT[f]
        ya, pa = yp(f, CALA3_LOOK_CALA)
        yc, pc = yp(f, CALA3_LOOK_CATT)
        yq, pq = yp(f, CALA3_LOOK_PAL)
        w1 = float(ss((t - 3.2) / 3.6))
        dy = (yc - ya) % (2 * math.pi)
        yy = ya + dy * w1; pp = pa + (pc - pa) * w1
        w2 = float(ss((t - 18.6) / 3.4))
        d2 = (yq - yy + math.pi) % (2 * math.pi) - math.pi
        yy = yy + d2 * w2; pp = pp + (pq - pp) * w2
        fw[f] = (math.cos(pp) * math.cos(yy), math.cos(pp) * math.sin(yy), math.sin(pp))
    for k in range(3):
        fw[:, k] = gsmooth(fw[:, k], 5.0)
    fw /= np.linalg.norm(fw, axis=1)[:, None]
    lt = [k[0] for k in CALA3_LENS]; lv = [k[1] for k in CALA3_LENS]
    lens = np.exp(gsmooth(pchip(lt, np.log(lv), TT), 10.0))
    yawr = np.unwrap(np.arctan2(fw[:, 1], fw[:, 0]))
    om = gsmooth(np.gradient(yawr) * fps, 8.0)
    roll = gsmooth(np.clip(-0.06 * om, -math.radians(5), math.radians(5)), 8.0)
    speed = np.linalg.norm(vel, axis=1)
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=speed, vmax=speed.max(), L=L, tmin=[],
                yaw=yawr, pitch=np.arcsin(np.clip(fw[:, 2], -1, 1)))


# ================================================================== volo dalla Cala, versione 4 (28/11/2026)
# Indicazione di Giovanni: «percorri velocemente il Cassaro». Velocità fino a circa 80 m/s nel tratto centrale,
# passaggio di fianco alla Cattedrale (circa 100-120 m) con focale normale, posa sul Palazzo dei Normanni.
CALA4_BATTUTE = 9
CALA4_DUR = CALA4_BATTUTE * 4 * 60.0 / 108.1          # 19,98 s
CALA4_X0 = 1118.0
CALA4_XFINE = -25.0                                    # si ferma di fianco alla Cattedrale, a sud del Cassaro
CALA4_LOOK_CALA = (1470.0, 175.0, 0.0)
CALA4_LOOK_CATT = (0.0, 0.0, 6.0)
CALA4_LOOK_PAL = (-428.0, -150.0, 11.0)
CALA4_LENS = [(0.0, 28.0), (6.5, 28.0), (9.0, 35.0), (12.5, 35.0), (14.5, 40.0), (17.0, 66.0), (20.0, 70.0)]


def _cala4_v(TT, T, vc):
    v = 25.0 + (vc - 25.0) * ss((TT - 1.0) / 3.8)
    return v * (1 - ss((TT - (T - 6.0)) / 4.5) * 0.985)


def traiettoria_cala4(fps=30):
    T = CALA4_DUR
    nf = int(round(T * fps))
    TT = np.arange(nf) / fps
    k = 1645.0 / math.hypot(1645.0, 172.0)
    target = (CALA4_X0 - CALA4_XFINE) / k
    lo, hi = 20.0, 200.0
    for _ in range(50):
        vc = (lo + hi) / 2
        v = _cala4_v(TT, T, vc)
        L = np.sum((v[1:] + v[:-1]) / 2 / fps)
        lo, hi = (vc, hi) if L < target else (lo, vc)
    v = _cala4_v(TT, T, vc)
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)])
    L = s[-1]
    x = CALA4_X0 - s * k
    y = np.array([cassaro_y(q) for q in x]) - 28.0 * ss(s / 300.0)
    z = 70.0 + 60.0 * ss((TT - 1.5) / 6.0) - 52.0 * ss((TT - 10.0) / 6.5)    # sale a 130 m, poi scende a circa 78 m
    pos = np.stack([x, y, z], 1)
    vel = np.gradient(pos, axis=0) * fps
    def yp(f, q):
        d = np.array(q) - pos[f]
        return math.atan2(d[1], d[0]), math.atan2(d[2], math.hypot(d[0], d[1]))
    fw = np.zeros((nf, 3))
    for f in range(nf):
        t = TT[f]
        ya, pa = yp(f, CALA4_LOOK_CALA)
        yc, pc = yp(f, CALA4_LOOK_CATT)
        yq, pq = yp(f, CALA4_LOOK_PAL)
        w1 = float(ss((t - 3.0) / 3.4))
        dy = (yc - ya) % (2 * math.pi)
        yy = ya + dy * w1; pp = pa + (pc - pa) * w1
        w2 = float(ss((t - 14.2) / 2.9))
        d2 = (yq - yy + math.pi) % (2 * math.pi) - math.pi
        yy = yy + d2 * w2; pp = pp + (pq - pp) * w2
        fw[f] = (math.cos(pp) * math.cos(yy), math.cos(pp) * math.sin(yy), math.sin(pp))
    for kk in range(3):
        fw[:, kk] = gsmooth(fw[:, kk], 5.0)
    fw /= np.linalg.norm(fw, axis=1)[:, None]
    lt = [q[0] for q in CALA4_LENS]; lv = [q[1] for q in CALA4_LENS]
    lens = np.exp(gsmooth(pchip(lt, np.log(lv), TT), 10.0))
    yawr = np.unwrap(np.arctan2(fw[:, 1], fw[:, 0]))
    om = gsmooth(np.gradient(yawr) * fps, 8.0)
    roll = gsmooth(np.clip(-0.06 * om, -math.radians(5), math.radians(5)), 8.0)
    speed = np.linalg.norm(vel, axis=1)
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=speed, vmax=speed.max(), L=L, tmin=[], vc=vc,
                yaw=yawr, pitch=np.arcsin(np.clip(fw[:, 2], -1, 1)))


# ================================================================== volo dalla Cala, versione 5 lineare (28/11/2026)
# Indicazioni di Giovanni: partenza sul mare a est della Cala, volo rettilineo verso ovest lungo l'asse
# Cala-Cassaro-Cattedrale-Palazzo; lo sguardo coincide con la direzione di volo (solo un'inclinazione fissa verso il
# basso), nessuna panoramica né rotazione; una sola curva dolce verso il Palazzo nell'ultimo tratto; frenata decisa
# all'altezza della Cattedrale, posa con il Palazzo dei Normanni davanti e gli ultimi 2 s quasi fermi.
CALA5_BATTUTE = 7
CALA5_BAT = 4 * 60.0 / 108.1                            # 2,2202 s
CALA5_X0 = 1800.0                                       # sul mare, oltre l'imboccatura della Cala
CALA5_XFINE = -40.0                                     # all'altezza della Cattedrale
CALA5_Z0, CALA5_Z1 = 105.0, 72.0
CALA5_PITCH = math.radians(-11.0)                       # inclinazione fissa dello sguardo verso il basso
CALA5_LENS = 45.0
CALA5_V0 = 70.0
CALA5_CURVA = 700.0                                     # metri finali in cui la traiettoria curva dolcemente verso il Palazzo
CALA5_PAL = (-440.0, -150.0)


def _cala5_v(TT, T, vc):
    v = CALA5_V0 + (vc - CALA5_V0) * ss((TT - 1.2) / 2.5)
    return v * (1 - ss((TT - (T - 7.6)) / 5.6) * 0.995)    # frenata decisa, poi circa 2 s quasi fermi


def _cala5_percorso(s, L):
    """percorso in funzione dell'ascissa curvilinea: asse del Cassaro, poi una curva dolce che punta al Palazzo"""
    k = 1645.0 / math.hypot(1645.0, 172.0)
    x = CALA5_X0 - s * k
    y = np.array([cassaro_y(q) for q in np.atleast_1d(x)])
    # scostamento laterale: parabola raccordata (tangente all'asse all'inizio della curva)
    u = np.clip((s - (L - CALA5_CURVA)) / CALA5_CURVA, 0, 1)
    xe = CALA5_X0 - L * k
    ye = cassaro_y(xe)
    # angolo finale richiesto: dalla posizione finale verso il Palazzo, rispetto all'asse
    ang_asse = math.atan2(-172.0, -1645.0)
    ang_fin = math.atan2(CALA5_PAL[1] - ye, CALA5_PAL[0] - xe)
    dpsi = ((ang_fin - ang_asse + math.pi) % (2 * math.pi)) - math.pi
    off = dpsi * CALA5_CURVA * u ** 2 / 2.0           # spostamento perpendicolare all'asse: la direzione ruota di dpsi
    nx, ny = -math.sin(ang_asse), math.cos(ang_asse)  # normale a sinistra dell'asse
    return np.stack([x + nx * off, y + ny * off], 1)


def traiettoria_cala5(fps=30, battute=None):
    T = (battute or CALA5_BATTUTE) * CALA5_BAT
    nf = int(round(T * fps))
    TT = np.arange(nf) / fps
    k = 1645.0 / math.hypot(1645.0, 172.0)
    target = (CALA5_X0 - CALA5_XFINE) / k
    lo, hi = 20.0, 600.0
    for _ in range(60):
        vc = (lo + hi) / 2
        v = _cala5_v(TT, T, vc)
        L = np.sum((v[1:] + v[:-1]) / 2 / fps)
        lo, hi = (vc, hi) if L < target else (lo, vc)
    v = _cala5_v(TT, T, vc)
    s = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 / fps)])
    L = s[-1]
    xy = _cala5_percorso(s, L)
    z = CALA5_Z0 + (CALA5_Z1 - CALA5_Z0) * (s / L)
    pos = np.stack([xy[:, 0], xy[:, 1], z], 1)
    vel = np.gradient(pos, axis=0) * fps
    # direzione di volo calcolata sull'ascissa curvilinea (definita anche quando la camera è quasi ferma)
    ds = 0.5
    xy2 = _cala5_percorso(s + ds, L)
    xy1 = _cala5_percorso(s - ds, L)
    yaw = np.arctan2(xy2[:, 1] - xy1[:, 1], xy2[:, 0] - xy1[:, 0])
    fw = np.stack([np.cos(CALA5_PITCH) * np.cos(yaw), np.cos(CALA5_PITCH) * np.sin(yaw), np.full(nf, np.sin(CALA5_PITCH))], 1)
    lens = np.full(nf, CALA5_LENS)
    roll = np.zeros(nf)
    speed = np.linalg.norm(vel, axis=1)
    # angolo fra sguardo e direzione di volo (3D, e solo orizzontale)
    vd = np.diff(pos, axis=0); vd = np.vstack([vd, vd[-1:]])
    hdir = np.arctan2(vd[:, 1], vd[:, 0])
    ang_h = np.degrees(np.abs((yaw - hdir + np.pi) % (2 * np.pi) - np.pi))
    vn = vd / (np.linalg.norm(vd, axis=1)[:, None] + 1e-12)
    ang_3d = np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i', vn, fw), -1, 1)))
    return dict(nf=nf, T=TT, pos=pos, lens=lens, roll=roll, fw=fw, speed=speed, vmax=speed.max(), L=L, tmin=[], vc=vc,
                yaw=yaw, pitch=np.full(nf, CALA5_PITCH), ang_h=ang_h, ang_3d=ang_3d)
