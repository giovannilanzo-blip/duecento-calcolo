# -*- coding: utf-8 -*-
"""
Palermo 1282-1296, scena 4 (27/11/2026): volo dei monumenti (Zisa, Palazzo Reale, San Giovanni degli Eremiti, San Cataldo
e Martorana, discesa sulla Vucciria) con la traiettoria di camera4.py, cielo azzurro, figure del mercato ferme.
Base: scena 3: panorama in SCALA REALE e volo a scendere (30 s, 900 fotogrammi) dall'alto su tutta la città
fino al mercato della Bucceria (Vucciria) tra il Cassaro e la Cala, con sosta finale ampia.
Misure (fonti in ../fonti.md): città murata circa 2,1 x 1,4 km; Cala a ferro di cavallo larga circa 250 m; Cattedrale-Palazzo
circa 450 m; Zisa circa 1,6 km e Cuba circa 1,7 km a ovest; Ponte dell'Ammiraglio circa 2,3 km a sud-est; Pellegrino a nord.
Terreno: rumore frattale (crinali e valloni), Monte Pellegrino a falesie, costa irregolare con l'insenatura della Cala.
Città: mura a tracciato irregolare, quartieri con altezze e densità diverse, il Cassaro, chiesette con cupole, porto con
navi. Conca d'Oro: appezzamenti con agrumeti e palmizi a filari, orti a righe, canali; lontano, agrumeti come tessitura.
Uso (sempre dentro conlucchetto.sh e guardia.sh):
  blender -b -t 4 --factory-startup -P scena2.py -- --build
  blender -b -t 4 palermo3.blend -P scena2.py -- --pano <file.png ASSOLUTO>
  blender -b -t 4 palermo3.blend -P scena2.py -- --frames 0,150,300,450,599 --out <cartella ASSOLUTA>
  blender -b -t 4 palermo3.blend -P scena2.py -- --render 0 599 --out <cartella ASSOLUTA>   (riprendibile)
"""
import sys, os, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import edifici as E
import paesaggio as PA
import palermo_ed as P
import camera4 as C4

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
FPS = 30
FINE = os.environ.get('PA_FINE', 'cala8')
REALE = FINE in ('cala7', 'cala8')      # scena sulla geografia reale (piani 7 e 8)        # 28/11: 'cala' = dalla Cala lungo il Cassaro fino al Palazzo; 'palazzo' = provino 3
FINE_PALAZZO = FINE == 'palazzo'
DUR = float(os.environ.get('PA_BATTUTE', '9.2')) * 4 * 60.0 / 108.1 if FINE == 'cala8' else 11 * 4 * 60.0 / 108.1 if FINE == 'cala7' else C4.CALA4_DUR if FINE == 'cala4' else C4.CALA3_DUR if FINE == 'cala3' else C4.CALA2_DUR if FINE == 'cala2' else C4.CALA_DUR if FINE == 'cala' else (C4.PALAZZO_DUR if FINE_PALAZZO else float(os.environ.get('PA_DUR', '20')))
# 2/12/2026 (piano 10 approvato da Giovanni): arrivo dal mare lungo il Cassaro, giro di 270 gradi attorno alla Cattedrale
# a 40 m/s e finale sulla bifora del Palazzo dei Normanni; si attiva con PA_PIANO=10 e conserva la scena reale «cala8»
PIANO10 = os.environ.get('PA_PIANO', '') == '10'
if PIANO10:
    os.environ.setdefault('P10_VG', '40')
    os.environ.setdefault('P10_DUR', '46.1')
    DUR = float(os.environ['P10_DUR'])
NF = int(round(DUR * FPS)) if PIANO10 else int(DUR * FPS)

POS = {
    'cattedrale': ((-43.0, 15.0), -90),
    'palazzo': ((-414.0, -196.0), 90),
    'san_giovanni': ((-472.0, -432.0), 0),
    'martorana': ((692.0, -150.0), -90),
    'san_cataldo': ((652.0, -176.0), 0),
    'zisa': ((-1560.0, 640.0), 90),
    'cuba': ((-1650.0, -600.0), 180),
    'ponte': ((1478.0, -1722.0), 90),
}
CASSARO = [(-410.0, -110.0), (1235.0, 62.0)]
# Cala a ferro di cavallo: fondo largo e tondo che entra nella città, imboccatura a imbuto verso est
CALA_C, CALA_R = (1400.0, 150.0), 165.0
_rim = [(CALA_C[0] + (CALA_R + 6) * math.cos(math.radians(a)), CALA_C[1] + (CALA_R + 6) * math.sin(math.radians(a))) for a in range(-35, -326, -10)]
CALA_RIM = _rim
MURA = [(-520, -700), (-100, -770), (400, -790), (900, -710), (1290, -560), (1550, -310), (1600, -60), (1590, 40)] + CALA_RIM + \
       [(1590, 262), (1570, 430), (1210, 620), (700, 700), (200, 690), (-250, 570), (-480, 340), (-565, 0), (-565, -400)]
RIM_I0 = 7
RIM_I1 = 7 + len(CALA_RIM)          # dal punto (1590, 40) al bordo della Cala e fino a (1590, 262)
_bas = [(CALA_C[0] + CALA_R * math.cos(math.radians(a)), CALA_C[1] + CALA_R * math.sin(math.radians(a))) for a in range(-34, -327, -6)]
CALA = _bas + [(1600.0, 252.0), (1660.0, 290.0), (1950.0, 360.0), (1950.0, -60.0), (1660.0, 10.0), (1600.0, 48.0)]
STREET_Y = None
FONDACI = [(1250.0, -60.0, 36, 26), (1320.0, -75.0, 34, 26), (1260.0, 350.0, 34, 26), (1340.0, 356.0, 32, 24), (1170.0, 300.0, 34, 24)]
GIARDINI = [(-1250.0, 330.0, 110.0), (-1000.0, 820.0, 100.0), (-1250.0, -300.0, 110.0), (-950.0, -950.0, 100.0), (-2050.0, 150.0, 120.0), (-700.0, 900.0, 90.0)]
CITY_C = (500.0, -40.0)
BRIDGE_X = (1481.0, -1687.0)
MERCATO = (948.0, 92.0, 62.0, 40.0)        # Bucceria: x0, y0, larghezza, profondità (tra il Cassaro e la Cala)

# ------------------------------------------------------------------ 28/11: geografia reale del piano 7 (OpenStreetMap, EU-DEM)
# La scena resta nel suo riferimento (Cassaro da (-410, -110) con direzione 5,97 gradi); le posizioni reali, espresse rispetto al
# Cassaro (a = metri da Porta Nuova verso il mare, l = metri di lato, positivo a nord), si portano nella scena con S(a, l).
# Rispetto al nord reale la scena è ruotata di 21,1 gradi: il Cassaro reale è a 27,1 gradi da est.
import piano5 as PR
PN_S = np.array([-410.0, -110.0])
U_S = np.array([1645.0, 172.0]) / math.hypot(1645.0, 172.0)
N_S = np.array([-U_S[1], U_S[0]])
ANG_S = math.degrees(math.atan2(U_S[1], U_S[0]))
SCALA_CATT = (1.0, 1.0, 1.0)
COSTA_X = 1640.0


def S(a, l):
    return PN_S + np.outer(np.atleast_1d(a), U_S) + np.outer(np.atleast_1d(l), N_S)


def S_inv(x, y):
    d = np.stack([np.asarray(x, float), np.asarray(y, float)], -1) - PN_S
    return d @ U_S, d @ N_S


if REALE:
    _cala_al = np.array(PR.xy2al(*np.load(os.path.join(WORK, 'osm', 'cala.npy')).T)).T
    _cala_al = _cala_al[_cala_al[:, 0] < 1905]                       # bacino interno della Cala, fino all'imboccatura
    CALA = [tuple(p) for p in S(_cala_al[:, 0], _cala_al[:, 1])]
    CALA_C = tuple(S(1690.0, 190.0)[0]); CALA_R = 0.0
    CASSARO = [tuple(S(0.0, 0.0)[0]), tuple(S(1830.0, 0.0)[0])]
    COSTA_X = float(S(1845.0, 0.0)[0][0])                           # costa reale a Porta Felice, nel riferimento della scena
    MURA = [(-520, -700), (-100, -770), (400, -790), (900, -710), (1290, -560), (COSTA_X - 20, -320), (COSTA_X, -60), (COSTA_X, 60),
            (COSTA_X - 10, 300), (COSTA_X - 30, 470), (1210, 620), (700, 700), (200, 690), (-250, 570), (-480, 340), (-565, 0), (-565, -400)]
    RIM_I0, RIM_I1 = -1, -2
    FONDACI = [(1150.0, -60.0, 36, 26), (1220.0, -75.0, 34, 26), (1100.0, 420.0, 34, 26)]
    # Cattedrale: centro reale (372, 84), asse a +7,1 gradi dal Cassaro, impronta reale circa 108 x 47 m (modello 30 x 80 scalato)
    SCALA_CATT = (1.5, 1.35, 1.2)
    _rot_c = ANG_S + 7.1 - 90.0
    _cc = S(372.0, 84.0)[0]; _ar = math.radians(_rot_c)
    _loc = (15.0 * SCALA_CATT[0], 40.0 * SCALA_CATT[1])
    POS['cattedrale'] = ((_cc[0] - (_loc[0] * math.cos(_ar) - _loc[1] * math.sin(_ar)), _cc[1] - (_loc[0] * math.sin(_ar) + _loc[1] * math.cos(_ar))), _rot_c)
    # Palazzo dei Normanni: all'altezza di Porta Nuova, a sud del Cassaro, asse a 84 gradi dal Cassaro (facciata verso Piazza della Vittoria)
    _rot_p = ANG_S + 84.1
    _pc = S(-3.0, -70.0)[0]; _ar = math.radians(_rot_p)
    POS['palazzo'] = ((_pc[0] - (46.0 * math.cos(_ar) - 26.0 * math.sin(_ar)), _pc[1] - (46.0 * math.sin(_ar) + 26.0 * math.cos(_ar))), _rot_p)


def _dist_cala(x, y):
    return seg_dist(x, y, list(CALA) + [CALA[0]])


def ZC(x, y):
    """quota reale del suolo (EU-DEM): pendio dalla Cala verso ovest lungo il Cassaro e rialzo del Palazzo; 0 nell'acqua"""
    scal = np.ndim(x) == 0
    if not REALE:
        return 0.0 if scal else np.zeros(np.shape(x))
    X = np.atleast_1d(np.asarray(x, float)); Y = np.atleast_1d(np.asarray(y, float))
    sh = X.shape
    X = X.ravel(); Y = Y.ravel()
    a, l = S_inv(X, Y)
    if FINE == 'cala8':
        import piano8 as Q8
        z = np.asarray(Q8.quota(a, l), float)                         # griglia EU-DEM 25 m (rialzo del Palazzo, valli del Papireto e del Kemonia)
    else:
        z = np.interp(a, [-300.0, 0.0, 300.0, 700.0, 1000.0, 1300.0, 1600.0, 1800.0, 1840.0], [40.0, 39.8, 38.6, 31.6, 26.4, 17.9, 13.3, 6.0, 2.0])
        base_pal = 39.8
        r2 = ((a - (-3.0)) / 150.0) ** 2 + ((l - (-70.0)) / 130.0) ** 2
        z = z + (PR.PAL_Z - base_pal) * np.clip(1.25 - r2, 0, 1) ** 0.6
    z = np.minimum(z, 1.2 + 0.05 * _dist_cala(X, Y))                   # le rive della Cala scendono al livello delle banchine
    rc = np.hypot(X - CITY_C[0], Y - CITY_C[1])
    z = z * (1 - smooth(2600.0, 4200.0, rc))                            # lontano dalla città si torna al terreno originale
    z = np.where(in_poly(X, Y, CALA) | (X > COSTA_X), 0.0, z)
    return float(z[0]) if scal else z.reshape(sh)


def alza(ob, x=None, y=None):
    if REALE:
        if x is None:
            x, y = ob.location.x, ob.location.y
        ob.location.z += ZC(x, y)
    return ob



def L2W(key, p):
    (ox, oy), r = POS[key]
    a = math.radians(r)
    x, y = p[0], p[1]
    if key == 'cattedrale':
        x, y = x * SCALA_CATT[0], y * SCALA_CATT[1]
    return (ox + x * math.cos(a) - y * math.sin(a), oy + x * math.sin(a) + y * math.cos(a)) + tuple(p[2:])


def place(ob, key):
    (ox, oy), r = POS[key]
    ob.location = (ox, oy, 0.0); ob.rotation_euler = (0, 0, math.radians(r))
    if REALE:
        if key == 'cattedrale':
            ob.scale = SCALA_CATT
        bpy.context.view_layer.update()
        bb = [ob.matrix_world @ Vector(v) for v in ob.bound_box]
        cx = sum(v.x for v in bb) / 8; cy = sum(v.y for v in bb) / 8
        ob.location.z = ZC(cx, cy) - 1.0                     # appoggiato sul pendio, base un poco interrata
    return ob


def put(ob, x, y, z=0.0, rot=0.0):
    ob.location = (x, y, z + (ZC(x, y) if REALE else 0.0)); ob.rotation_euler = (0, 0, math.radians(rot))
    return ob


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def seg_dist(X, Y, pts):
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    d = np.full(X.shape, 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(X - ax - t * vx, Y - ay - t * vy))
    return d


def in_poly(x, y, poly):
    x = np.asarray(x, float); y = np.asarray(y, float)
    inside = np.zeros(x.shape, bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1)
        inside ^= c
    return inside


# ------------------------------------------------------------------ rumore frattale (numpy)
_T = {}


def vnoise(X, Y, scale, seed):
    """rumore a gradienti (tipo Perlin) in [0, 1], con rotazione del dominio per seme (niente artefatti a griglia)"""
    T = _T.get(seed)
    if T is None:
        ang = np.random.RandomState(seed).rand(512, 512) * 2 * np.pi
        T = _T[seed] = (np.cos(ang), np.sin(ang), (seed * 0.61803) % (2 * np.pi))
    GX, GY, rot = T
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    cr, sr = math.cos(rot), math.sin(rot)
    u = (X * cr - Y * sr) / scale + 1000.3; v = (X * sr + Y * cr) / scale + 1000.7
    i = np.floor(u).astype(np.int64); j = np.floor(v).astype(np.int64)
    fu = u - i; fv = v - j
    i0 = i % 512; j0 = j % 512; i1 = (i + 1) % 512; j1 = (j + 1) % 512
    d00 = GX[j0, i0] * fu + GY[j0, i0] * fv
    d10 = GX[j0, i1] * (fu - 1) + GY[j0, i1] * fv
    d01 = GX[j1, i0] * fu + GY[j1, i0] * (fv - 1)
    d11 = GX[j1, i1] * (fu - 1) + GY[j1, i1] * (fv - 1)
    wu = fu * fu * fu * (fu * (fu * 6 - 15) + 10); wv = fv * fv * fv * (fv * (fv * 6 - 15) + 10)
    n = d00 + (d10 - d00) * wu + (d01 - d00) * wv + (d00 - d10 - d01 + d11) * wu * wv
    return np.clip(0.5 + n * 0.75, 0.0, 1.0)


def fbm(X, Y, scale, octv, seed, gain=0.5):
    s = 0.0; amp = 1.0; tot = 0.0
    for o in range(octv):
        s = s + amp * vnoise(X, Y, scale / 2.03 ** o, seed + 17 * o); tot += amp; amp *= gain
    return s / tot


def ridged(X, Y, scale, octv, seed):
    s = 0.0; amp = 1.0; tot = 0.0; w = 1.0
    for o in range(octv):
        n = 1 - np.abs(2 * vnoise(X, Y, scale / 2.03 ** o, seed + 31 * o) - 1); n = n * n
        s = s + amp * n * w; w = np.clip(n * 1.6, 0, 1); tot += amp; amp *= 0.5
    return s / tot


# ------------------------------------------------------------------ fiume Oreto con anse
def river_pts():
    base = [(-7000, -4200), (-4500, -3300), (-2500, -2700), (-900, -2250), (500, -1900), (1481, -1687), (1700, -1660), (2100, -1690), (2700, -1760)]
    pts = PA.densify(base, 14.0)
    P2 = np.array(pts, float)
    tang = np.gradient(P2, axis=0); tang /= np.linalg.norm(tang, axis=1)[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P2, axis=0), axis=1))])
    sb = s[np.argmin(np.hypot(P2[:, 0] - BRIDGE_X[0], P2[:, 1] - BRIDGE_X[1]))]
    env = smooth(80, 300, np.abs(s - sb)) * (1 - smooth(8600, 9200, s))
    off = (110 * np.sin(s / 420.0 + 0.7) + 40 * np.sin(s / 150.0 + 2.0)) * env
    P2 = P2 + nrm * off[:, None]
    k = 5
    Ps = np.array([P2[max(0, i - k):i + k + 1].mean(0) for i in range(len(P2))])
    Ps[np.abs(s - sb) < 40] = P2[np.abs(s - sb) < 40]
    out = [tuple(p) for p in Ps]
    cut = [p for p in out if p[0] < float(coast_x(np.array([p[1]]))[0]) + 25]
    return cut


RIVER = None


def coast_x(Y):
    Y = np.asarray(Y, float)
    xc = (COSTA_X + 25 if REALE else 1640) + 70 * (vnoise(0 * Y + 50, Y, 900.0, 4) - 0.5) * 2 + 30 * (vnoise(0 * Y, Y, 260.0, 5) - 0.5) * 2 + 10 * (vnoise(0 * Y, Y, 60.0, 6) - 0.5) * 2
    xc = xc + np.where(Y > 900, (Y - 900) * 0.17, 0) + np.where(Y < -600, (-600 - Y) * 0.33, 0)
    return xc


def basins():
    out = []
    for key, rect in (('cuba', (-39.2, -23.2, 54.35, 40.0)), ('zisa', (2.1, -34.9, 34.3, -6.1))):
        c = [L2W(key, (x, y)) for x, y in ((rect[0], rect[1]), (rect[2], rect[3]))]
        out.append((min(c[0][0], c[1][0]), min(c[0][1], c[1][1]), max(c[0][0], c[1][0]), max(c[0][1], c[1][1])))
    return out


def quota(X, Y, sea_out=None):
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    CX, CY = -1700.0, -700.0
    r = np.hypot(X - CX, Y - CY)
    th = np.arctan2(Y - CY, X - CX)
    msea = np.clip((0.62 - np.cos(th)) / 0.5, 0, 1)
    rw = r + 2000 * (fbm(X, Y, 4200.0, 3, 131) - 0.5)
    ring = smooth(6200, 10500, rw) * msea
    big = fbm(X, Y, 8000.0, 3, 101)
    Xw = X + 1500 * (fbm(X, Y, 4000.0, 3, 111) - 0.5); Yw = Y + 1500 * (fbm(X, Y, 4000.0, 3, 122) - 0.5)
    H = (250 + 1000 * ridged(Xw, Yw, 3200.0, 8, 202) * (0.5 + 0.6 * big)) * ring
    valley = 1 - 0.55 * smooth(0.55, 0.85, vnoise(X, Y, 1500.0, 303))          # valloni che entrano nella piana
    H = H * valley
    rc = np.hypot(X - CITY_C[0], Y - CITY_C[1])
    hills = (45 * fbm(X, Y, 2200.0, 4, 404) + 15 * smooth(2000, 6000, r)) * smooth(2600, 4800, rc)
    small = 2.5 * (fbm(X, Y, 300.0, 3, 505) - 0.5) * smooth(2300, 3200, rc)
    # Monte Pellegrino: massiccio a falesie, con pianoro sommitale mosso
    ca, sa = math.cos(0.35), math.sin(0.35)
    dxp, dyp = X - 1420, Y - 4350
    d = np.hypot((dxp * ca - dyp * sa) / 1150.0, (dxp * sa + dyp * ca) / 1650.0)
    d = d + 0.45 * (fbm(X, Y, 900.0, 4, 606) - 0.5)
    body = smooth(1.0, 0.72, d)
    dome = np.clip(1 - d, 0, 1) ** 0.6
    peaks = 0.0
    for (px, py, ph, pr) in ((1250, 4650, 1.0, 650), (1650, 4000, 0.8, 520), (1050, 4050, 0.65, 480), (1800, 4700, 0.55, 420)):
        peaks = peaks + ph * np.exp(-((X - px) ** 2 + (Y - py) ** 2) / (2 * pr * pr))
    pel = body * (170 + 260 * dome + 230 * peaks + 140 * ridged(X, Y, 600.0, 5, 808) * (0.4 + dome)) + 40 * smooth(1.25, 0.95, d)
    Z = H + hills + small + pel
    xc = coast_x(Y)
    seaf = smooth(xc - 4, xc + 40, X)
    if REALE:
        cala = in_poly(X, Y, CALA)
        Z = Z + ZC(X, Y)
    else:
        cala = (np.hypot(X - CALA_C[0], Y - CALA_C[1]) < CALA_R + 18) | in_poly(X, Y, [(1500, 60), (1600, 46), (1700, 0), (1700, 300), (1600, 254), (1500, 240)])
    seaf = np.maximum(seaf, cala.astype(float))
    seaf = seaf * (1 - smooth(40, 160, pel))
    beach = (1 - smooth(xc - 70, xc - 5, X))
    Zland = np.minimum(Z, 0.15 + 2.2 * (xc - X) / 70.0 + Z * beach) if False else Z
    Zsea = -1.6 - 22 * smooth(0, 450, X - xc)
    Z = Zland * (1 - seaf) + np.minimum(Zsea, Zland) * seaf
    dr = seg_dist(X, Y, RIVER)
    low = 4.5 * (1 - smooth(70, 120, dr))
    for (x0, y0, x1, y1) in basins():
        ddx = np.maximum(np.maximum(x0 - X, X - x1), 0); ddy = np.maximum(np.maximum(y0 - Y, Y - y1), 0)
        low = np.maximum(low, 5.0 * (1 - smooth(25, 60, np.hypot(ddx, ddy))))
    Z = Z - low * (1 - seaf)
    if sea_out is not None:
        sea_out.append(seaf); sea_out.append(xc)
    return Z


def grid_mesh(name, x0, x1, y0, y1, step, zfun, mat, keep=None, zoff=0.0, attrs=None):
    xs = np.arange(x0, x1 + 1e-6, step); ys = np.arange(y0, y1 + 1e-6, step)
    X, Y = np.meshgrid(xs, ys)
    extra = []
    Zv = zfun(X, Y, extra) + zoff if attrs else zfun(X, Y) + zoff
    nx, ny = len(xs), len(ys)
    V = np.stack([X.ravel(), Y.ravel(), Zv.ravel()], 1)
    ii, jj = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1))
    a = (jj * nx + ii).ravel()
    F = np.stack([a, a + 1, a + nx + 1, a + nx], 1)
    if keep is not None:
        cx = (X[:-1, :-1] + step / 2).ravel(); cy = (Y[:-1, :-1] + step / 2).ravel(); cz = Zv[:-1, :-1].ravel()
        F = F[keep(cx, cy, cz)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    me.update()
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    if attrs:
        for k, fn in attrs.items():
            at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set('value', fn(X, Y, Zv, extra).ravel().astype(np.float32))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ materiali del paesaggio
def m_terreno():
    B = E.NB('terreno_pa2')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    geo = B.n('ShaderNodeNewGeometry')
    sn = B.n('ShaderNodeSeparateXYZ'); B.L.new(geo.outputs['Normal'], sn.inputs[0])
    sab = B.n('ShaderNodeAttribute'); sab.attribute_name = 'sabbia'
    n0 = B.noise(obj, 0.0006, 4, 0.55); n1 = B.noise(obj, 0.0025, 6, 0.6); n2 = B.noise(obj, 0.012, 6, 0.62); n3 = B.noise(obj, 0.07, 5, 0.6)
    # piana: verdi irrigui, oliva, ocra delle stoppie, sfumati e non a macchie ripetute
    plain = B.mix(n1.outputs['Fac'], E.srgb((64, 88, 36)), E.srgb((120, 120, 60)))
    plain = B.mix(B.math('MULTIPLY', smooth_node(B, n0.outputs['Fac'], 0.55, 0.75), 0.45), plain, E.srgb((140, 128, 80)))
    # agrumeti lontani: filari di puntini scuri dentro appezzamenti
    vo = B.n('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 0.15; vo.inputs['Randomness'].default_value = 0.15; B.L.new(obj, vo.inputs['Vector'])
    dots = B.math('LESS_THAN', vo.outputs['Distance'], 0.32)
    plot = B.n('ShaderNodeTexVoronoi'); plot.inputs['Scale'].default_value = 0.011; B.L.new(obj, plot.inputs['Vector'])
    isorch = B.math('GREATER_THAN', plot.outputs['Color'], 0.42)
    orch = B.math('MULTIPLY', B.math('MULTIPLY', dots, isorch), B.math('LESS_THAN', sp.outputs['Z'], 40.0))
    plain = B.mix(B.math('MULTIPLY', orch, 0.85), plain, E.srgb((24, 44, 18)))
    # montagna: calcare chiaro sulle pendenze, macchia scura sui versanti meno ripidi, prati secchi sui pianori
    rock = B.mix(n3.outputs['Fac'], E.srgb((164, 146, 114)), E.srgb((124, 108, 84)))
    rock = B.mix(B.math('MULTIPLY', n2.outputs['Fac'], 0.6), rock, E.srgb((92, 80, 62)))
    mac = B.mix(n2.outputs['Fac'], E.srgb((52, 64, 34)), E.srgb((92, 94, 54)))
    mac = B.mix(smooth_node(B, n3.outputs['Fac'], 0.6, 0.75), mac, E.srgb((138, 122, 82)))
    slope = smooth_node(B, sn.outputs['Z'], 0.8, 0.55)
    hz = smooth_node(B, sp.outputs['Z'], 25.0, 120.0)
    mtn = B.mix(B.math('MINIMUM', B.math('ADD', slope, B.math('MULTIPLY', smooth_node(B, n2.outputs['Fac'], 0.55, 0.62), 0.6)), 1.0), mac, rock)
    col = B.mix(hz, plain, mtn)
    col = B.mix(sab.outputs['Fac'], col, E.srgb((204, 186, 146)))
    B.bump(B.math('ADD', n3.outputs['Fac'], B.math('MULTIPLY', n2.outputs['Fac'], 0.6)), 0.5, 1.5)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, E.srgb((90, 100, 50)))


def smooth_node(B, f, a, b):
    m = B.n('ShaderNodeMapRange'); m.interpolation_type = 'SMOOTHSTEP'
    B.L.new(f, m.inputs[0]); m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b
    return m.outputs[0]


def m_mare2():
    B = E.NB('mare2')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.6, 1.4, 1.0); B.L.new(obj, mp.inputs['Vector'])
    w1 = B.noise(mp.outputs['Vector'], 0.35, 6, 0.6); w2 = B.noise(obj, 2.0, 4, 0.55)
    big = B.noise(obj, 0.004, 3, 0.5)
    col = B.mix(big.outputs['Fac'], E.srgb((14, 58, 80)), E.srgb((30, 92, 106)))
    B.bump(B.math('ADD', w1.outputs['Fac'], B.math('MULTIPLY', w2.outputs['Fac'], 0.3)), 0.35, 0.08)
    B.b.inputs['Roughness'].default_value = 0.05
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.7
    except Exception:
        pass
    return B.done(col, E.srgb((24, 70, 90)))


def m_orto():
    """orto a righe: file di ortaggi verdi su terra bruna (coordinate oggetto X)"""
    B = E.NB('orto_righe')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    nz = B.noise(obj, 0.3, 4, 0.6)
    rows = B.math('LESS_THAN', B.math('FRACT', B.math('MULTIPLY', B.math('ADD', sp.outputs['X'], B.math('MULTIPLY', sp.outputs['Y'], 0.25)), 1 / 1.2)), 0.55)
    col = B.mix(rows, E.srgb((110, 82, 54)), E.srgb((70, 116, 40)))
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.4), col, E.srgb((140, 130, 60)))
    B.bump(rows, 0.5, 0.05)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, E.srgb((90, 100, 50)))


def m_puntini(name, fondo, albero, scala, soglia, var):
    """coltura arborea vista da lontano: filari di chiome scure su fondo di terra o erba"""
    B = E.NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    vo = B.n('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = scala; vo.inputs['Randomness'].default_value = 0.2; B.L.new(obj, vo.inputs['Vector'])
    nz = B.noise(obj, 0.05, 4, 0.6)
    dots = B.math('LESS_THAN', vo.outputs['Distance'], soglia)
    col = B.mix(dots, E.srgb(fondo), E.srgb(albero))
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], var), col, (0.6, 0.6, 0.5), 'MULTIPLY')
    B.bump(dots, 0.6, 0.5)
    B.b.inputs['Roughness'].default_value = 0.9
    return B.done(col, E.srgb(albero))


MATS = {}


def M(k):
    if k not in MATS:
        MATS[k] = {'terreno': m_terreno, 'mare': m_mare2, 'orto': m_orto,
                   'agrumeto': lambda: m_puntini('agrumeto_lontano', (70, 74, 40), (22, 44, 18), 0.13, 0.42, 0.5),
                   'oliveto': lambda: m_puntini('oliveto_lontano', (150, 136, 94), (86, 98, 66), 0.09, 0.3, 0.4),
                   'prato_secco': lambda: m_puntini('prato_secco', (170, 152, 100), (120, 118, 70), 0.3, 0.15, 0.6)}[k]()
    return MATS[k]


# ------------------------------------------------------------------ suolo, mare, fiume
def terreno():
    def sabbia(X, Y, Zv, extra):
        seaf, xc = extra[0], extra[1]
        return smooth(xc - 75 + 30 * vnoise(X, Y, 120.0, 9), xc - 30, X) * (1 - smooth(2.0, 5.0, Zv))
    ob = grid_mesh('terreno', -16000, 6000, -14000, 14000, 45.0, quota, M('terreno'), attrs={'sabbia': sabbia})
    K = E.Kit('mare'); K.box(1200, -400, -0.8, 60000, 60000, -0.25, 'scafo'); K.box(1650, -1000, -0.8, 60000, -400, -0.25, 'scafo'); K.box(2100, -60000, -0.8, 60000, -1000, -0.25, 'scafo'); mo = K.to_object()
    mo.data.materials[0] = M('mare')
    if REALE:                      # acqua della Cala reale (il piano del mare non arriva fin dentro il bacino)
        xs_ = [p[0] for p in CALA]; ys_ = [p[1] for p in CALA]
        grid_mesh('acqua_cala', min(xs_) - 10, max(xs_) + 10, min(ys_) - 10, max(ys_) + 10, 6.0, lambda X, Y: np.full(np.shape(X), -0.3), M('mare'),
                  lambda cx, cy, cz: in_poly(cx, cy, CALA) | (_dist_cala(cx, cy) < 8.0))
    # suolo della città dentro le mura e il Cassaro
    if REALE:
        x0m = min(p[0] for p in MURA); x1m = max(p[0] for p in MURA); y0m = min(p[1] for p in MURA); y1m = max(p[1] for p in MURA)
        grid_mesh('suolo_citta', x0m, x1m, y0m, y1m, 15.0, lambda X, Y: ZC(X, Y) + 0.06, P.MAT('terra_batt'),
                  lambda cx, cy, cz: in_poly(cx, cy, MURA) & ~in_poly(cx, cy, CALA))
        vv = []; ff = []
        (ax, ay), (bx, by) = CASSARO; Lc = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / Lc, (by - ay) / Lc
        for k, t in enumerate(np.arange(0.0, Lc + 0.1, 15.0)):
            for q in (-7.0, 7.0):
                px, py = ax + ux * t - uy * q, ay + uy * t + ux * q
                vv.append((px, py, ZC(px, py) + 0.15))
            if k:
                ff.append((2 * k - 2, 2 * k, 2 * k + 1, 2 * k - 1))
        me = bpy.data.meshes.new('cassaro'); me.from_pydata(vv, [], ff); me.materials.append(P.MAT('selciato_chiaro'))
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('cassaro', me))
    else:
        me = bpy.data.meshes.new('suolo_citta')
        me.from_pydata([(x, y, 0.04) for x, y in MURA], [], [list(range(len(MURA)))])
        me.materials.append(P.MAT('terra_batt'))
        o = bpy.data.objects.new('suolo_citta', me); bpy.context.scene.collection.objects.link(o)
    K = E.Kit('cassaro_vecchio')
    (ax, ay), (bx, by) = CASSARO; L = math.hypot(bx - ax, by - ay); an = math.atan2(by - ay, bx - ax)
    K.prism([(0, -7), (L, -7), (L, 7), (0, 7)], lambda p, q, e: Vector((ax + p * math.cos(an) - q * math.sin(an), ay + p * math.sin(an) + q * math.cos(an), e)), 0.0, 0.1, 'selciato_chiaro')
    K.to_object()
    # cornici di terreno attorno a bacini e peschiere
    for i, (x0, y0, x1, y1) in enumerate(basins()):
        K = E.Kit('cornice_%d' % i)
        Mg = 80
        for (a0, b0, a1, b1) in ((x0 - Mg, y0 - Mg, x1 + Mg, y0), (x0 - Mg, y1, x1 + Mg, y1 + Mg), (x0 - Mg, y0, x0, y1), (x1, y0, x1 + Mg, y1)):
            K.box(a0, b0, -5.5, a1, b1, 0.0, 'giardino')
        K.to_object()
    # Oreto: sezioni con rive naturali, larghezza variabile, ghiaia sulle rive interne delle anse
    pts = RIVER
    Pv = [Vector((p[0], p[1], 0)) for p in pts]
    rr = random.Random(3)
    vs = []; fs = []; fm = []
    mats = ['giardino', 'giardino', 'giardino', 'ghiaia', 'fango', 'fango', 'fango', 'ghiaia', 'giardino', 'giardino', 'giardino']
    ncols = 12
    hws = []
    for i, p in enumerate(Pv):
        d = (Pv[min(i + 1, len(Pv) - 1)] - Pv[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        hw = 13.0 + 4.0 * math.sin(i * 0.21) + 2.5 * math.sin(i * 0.57 + 1)
        hws.append(hw)
        cur = 0.0
        if 0 < i < len(Pv) - 1:
            a, b = Pv[i - 1], Pv[i + 1]
            cur = ((p - a).normalized().cross((b - p).normalized())).z * 6
        kl = 1.0 + max(-0.5, min(0.8, cur)); kr = 1.0 + max(-0.5, min(0.8, -cur))
        prof = [(-160, 0.0), (-60, 0.0), (-(hw + 9 * kl), -0.25), (-(hw + 3.5 * kl), -0.75), (-(hw + 1.2), -1.15), (-(hw - 2), -2.0), (0, -2.4),
                ((hw - 2), -2.0), ((hw + 1.2), -1.15), ((hw + 3.5 * kr), -0.75), ((hw + 9 * kr), -0.25), (60, 0.0), (160, 0.0)]
        for s, z in prof:
            q = p + n * s
            vs.append((q.x, q.y, z + rr.uniform(-0.05, 0.05) * (abs(s) < 60)))
    m = 13
    for i in range(len(Pv) - 1):
        for k in range(m - 1):
            fs.append((i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k)); fm.append(k)
    me = bpy.data.meshes.new('oreto'); me.from_pydata(vs, [], fs)
    kinds = ['giardino', 'giardino', 'terra_batt', 'ghiaia', 'fango', 'fango', 'fango', 'fango', 'ghiaia', 'terra_batt', 'giardino', 'giardino']
    ml = []
    for k in kinds:
        mt = P.MAT(k) if k not in ('ghiaia', 'fango') else PA.PM(k)
        if mt not in ml:
            ml.append(mt)
    for mt in ml:
        me.materials.append(mt)
    for poly, k in zip(me.polygons, fm):
        kk = kinds[k]
        mt = P.MAT(kk) if kk not in ('ghiaia', 'fango') else PA.PM(kk)
        poly.material_index = ml.index(mt); poly.use_smooth = True
    o = bpy.data.objects.new('oreto', me); bpy.context.scene.collection.objects.link(o)
    # acqua: nastro largo quanto l'alveo (i bordi finiscono sotto le rive)
    wv = []; wf = []
    for i, p in enumerate(Pv):
        d = (Pv[min(i + 1, len(Pv) - 1)] - Pv[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        for s in (-(hws[i] + 2.6), hws[i] + 2.6):
            q = p + n * s; wv.append((q.x, q.y, -1.0))
    for i in range(len(Pv) - 1):
        wf.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    me = bpy.data.meshes.new('acqua_oreto'); me.from_pydata(wv, [], wf); me.materials.append(P.MAT('vasca'))
    o = bpy.data.objects.new('acqua_oreto', me); bpy.context.scene.collection.objects.link(o)
    return ob, hws


# ------------------------------------------------------------------ prototipi
def proto_groups():
    PA.protos()
    pc = PA.proto_coll()
    sz_b = ((8, 9, 6.8), (10, 8, 6.8), (7, 10, 6.8), (12, 11, 6.8), (9, 12, 6.8), (11, 9, 3.6))
    sz_m = ((9, 9, 10.2), (8, 12, 10.2), (11, 10, 10.2), (10, 8, 10.2))
    sz_a = ((10, 11, 13.6), (9, 10, 13.6), (12, 12, 17.0))
    groups = {
        'g_palma': [P.palma('palma_%d' % i, 100 + i, h, coll=pc) for i, h in enumerate((9.0, 11.5, 13.0, 7.5))],
        'g_palma_far': [P.palma('palma_far_%d' % i, 200 + i, h, 18, far=True, coll=pc) for i, h in enumerate((9.0, 12.0, 10.5))],
        'g_agrume': [P.agrume('agrume_%d' % i, 300 + i, fruit='arancia' if i < 2 else 'limone', coll=pc) for i in range(3)],
        'g_agrume_far': [P.agrume('agrume_far_%d' % i, 400 + i, far=True, coll=pc) for i in range(3)],
        'g_casa_b': [P.casa_pa(600 + i, *s, detail=False, coll=pc, name='casa_b_%d' % i) for i, s in enumerate(sz_b)],
        'g_casa_m': [P.casa_pa(620 + i, *s, detail=False, coll=pc, name='casa_m_%d' % i) for i, s in enumerate(sz_m)],
        'g_casa_a': [P.casa_pa(640 + i, *s, detail=False, coll=pc, name='casa_a_%d' % i) for i, s in enumerate(sz_a)],
        'g_casa_det': [P.casa_pa(660 + i, *s, detail=True, coll=pc, name='casa_d_%d' % i) for i, s in enumerate(sz_b[:5] + sz_m + sz_a + sz_b[:4] + sz_m[:3])],
        'g_torre': [P.casatorre_pa(700 + i, 7.5, h, coll=pc, name='torre_ist_%d' % i) for i, h in enumerate((17.0, 21.0, 24.0))],
        'g_chiesa': [P.chiesetta(720 + i, coll=pc) for i in range(7)],
    }
    for g, obs in groups.items():
        c = bpy.data.collections.new(g); pc.children.link(c)
        for o in obs:
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            c.objects.link(o)
            o.location = (0, 0, 0)


def ist(name, group, pts):
    if not pts:
        return None
    if REALE and pts:
        A = np.array([(p[0], p[1]) for p in pts])
        zz = ZC(A[:, 0], A[:, 1])
        pts = [(p[0], p[1], p[2] + z, p[3], p[4]) for p, z in zip(pts, zz)]
    return PA.instances_at(name, group, [(p[0], p[1], p[2], p[3], p[4], 1.0) for p in pts])


# ------------------------------------------------------------------ città
EXCL = []


def excl_rect(x0, y0, x1, y1):
    EXCL.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


def monument_exclusions():
    for key, (lx0, ly0, lx1, ly1) in (('cattedrale', (-12, -40, 42, 92)), ('palazzo', (-30, -160 if FINE in ('cala2', 'cala3', 'cala4', 'cala7', 'cala8') else -95, 100, 60)), ('san_giovanni', (-35, -50, 60, 40)),
                                      ('martorana', (-8, -14, 24, 30)), ('san_cataldo', (-22, -50, 24, 18))):
        c = [L2W(key, (x, y)) for x, y in ((lx0, ly0), (lx1, ly1))]
        excl_rect(c[0][0], c[0][1], c[1][0], c[1][1])
    x0, y0, w, d = MERCATO
    excl_rect(x0 - 3, y0 - 3, x0 + w + 3, y0 + d + 3)
    if FINE == 'cala8':
        for poly in ([(316, 10), (436, 10), (436, 62), (316, 62)], [(262, 52), (298, 52), (298, 88), (262, 88)]):
            q = [tuple(S(a_, l_)[0]) for a_, l_ in poly]
            excl_rect(min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q))
    for (x0, y0, w, d) in FONDACI:
        excl_rect(x0 - 4, y0 - 4, x0 + w + 4, y0 + d + 4)


def cassaro_y(x):
    (ax, ay), (bx, by) = CASSARO
    return ay + (x - ax) * (by - ay) / (bx - ax)


def quartiere(x, y):
    dy = y - cassaro_y(x)
    if abs(dy) < 90:
        return 'cassaro'
    if x > 700 and dy < 0:
        return 'kalsa'
    if dy < 0:
        return 'albergheria'
    if x < 550:
        return 'seralcadi'
    return 'patitelli'


QW = {   # pesi: bassa, media, alta, torre, chiesa, giardino
    'cassaro': (0.12, 0.38, 0.32, 0.11, 0.03, 0.04),
    'kalsa': (0.56, 0.29, 0.02, 0.03, 0.02, 0.08),
    'albergheria': (0.44, 0.31, 0.04, 0.04, 0.02, 0.15),
    'seralcadi': (0.47, 0.18, 0.0, 0.03, 0.02, 0.30),
    'patitelli': (0.25, 0.40, 0.20, 0.09, 0.03, 0.03),
}


# cunei di vista del volo dalla Cala: davanti al Palazzo (ultimi 300 m) e alla Cattedrale (ultimi 220 m)
CUNEO_PAL = [(-395.0, -215.0), (-110.0, -152.0), (-110.0, -68.0), (-395.0, -88.0)]
CUNEO_CATT = [(40.0, -40.0), (260.0, -60.0), (260.0, 20.0), (40.0, 30.0)]


def citta(track2):
    r = random.Random(5)
    monument_exclusions()
    out = {k: [] for k in ('g_casa_b', 'g_casa_m', 'g_casa_a', 'g_torre', 'g_chiesa', 'g_casa_det', 'g_palma', 'g_agrume')}
    corti_pos = []
    pc = PA.proto_coll()
    CORTI = {'det': [P.casa_corte(740 + i, True, coll=pc) for i in range(3)], 'semp': [P.casa_corte(750 + i, False, coll=pc) for i in range(3)]}
    step = 12.5
    poly2 = MURA + [MURA[0]]
    for x in np.arange(-570, 1610, step):
        for y in np.arange(-800, 710, step):
            px = x + r.uniform(-1.6, 1.6); py = y + r.uniform(-1.6, 1.6)
            if not in_poly(px, py, MURA) or in_poly(px, py, CALA):
                continue
            if seg_dist([px], [py], poly2)[0] < 13:
                continue
            if any(a0 <= px <= a1 and b0 <= py <= b1 for a0, b0, a1, b1 in EXCL):
                continue
            if abs(py - cassaro_y(px)) < 13 and -410 < px < 1240:
                continue
            if any(math.hypot(px - cx3, py - cy3) < 24 for cx3, cy3 in CAM_FREE):
                continue
            q = quartiere(px, py)
            if q == 'cassaro':
                gx, gy = 52, 44
            elif q == 'kalsa':
                gx, gy = 40, 58
            else:
                gx, gy = 66, 50
            if abs(((px + 23 * math.sin(py / 70)) % gx) - gx / 2) > gx / 2 - 2.6 or abs(((py + 17 * math.sin(px / 85)) % gy) - gy / 2) > gy / 2 - 2.4:
                continue
            w = QW[q]
            u = r.random(); acc = 0.0; kind = None
            for k, wk in zip(('g_casa_b', 'g_casa_m', 'g_casa_a', 'g_torre', 'g_chiesa', 'giardino'), w):
                acc += wk
                if u < acc:
                    kind = k; break
            kind = kind or 'g_casa_b'
            rot = math.radians(r.choice([0, 90, 180, 270]) + r.uniform(-5, 5))
            if kind == 'giardino':
                out['g_palma'].append((px, py, 0.0, r.uniform(0.8, 1.15), r.uniform(0, 6.28)))
                for k in range(r.choice([1, 2, 3])):
                    out['g_agrume'].append((px + r.uniform(-5, 5), py + r.uniform(-5, 5), 0.0, r.uniform(0.8, 1.1), r.uniform(0, 6.28)))
                continue
            near = seg_dist([px], [py], TRACK_LOW)[0] < 190
            if kind in ('g_casa_b', 'g_casa_m') and r.random() < {'seralcadi': 0.22, 'albergheria': 0.16, 'kalsa': 0.12}.get(q, 0.08):
                if not any(math.hypot(px - cx2, py - cy2) < 26 for cx2, cy2 in corti_pos):
                    corti_pos.append((px, py))
                    src = CORTI[('det' if near else 'semp')][r.randrange(3)]
                    o = src.copy(); bpy.context.scene.collection.objects.link(o)
                    put(o, px - 10, py - 10, 0.0, r.choice([0, 90, 180, 270]))
                    c = o.matrix_world @ Vector((src['corte'][0], src['corte'][1], 0)) if False else None
                    a = o.rotation_euler.z; hx, hy = src['corte']
                    wx = o.location.x + hx * math.cos(a) - hy * math.sin(a); wy = o.location.y + hx * math.sin(a) + hy * math.cos(a)
                    out['g_palma'].append((wx + r.uniform(-1.5, 1.5), wy + r.uniform(-1.5, 1.5), 0.0, r.uniform(0.75, 1.0), r.uniform(0, 6.28)))
                    for k in range(2):
                        out['g_agrume'].append((wx + r.uniform(-3, 3), wy + r.uniform(-3, 3), 0.0, r.uniform(0.75, 0.95), r.uniform(0, 6.28)))
                    continue
            cuneo = FINE in ('cala2', 'cala3', 'cala4') and (in_poly([px], [py], CUNEO_PAL)[0] or in_poly([px], [py], CUNEO_CATT)[0])
            if cuneo and kind in ('g_torre', 'g_casa_a', 'g_casa_m', 'g_chiesa'):
                kind = 'g_casa_b'          # 28/11: case basse davanti ai monumenti, che si stagliano sulla linea di vista
            if near and not cuneo and kind in ('g_casa_b', 'g_casa_m', 'g_casa_a'):
                kind = 'g_casa_det'
            out[kind].append((px, py, 0.0, r.uniform(1.0, 1.14) if kind != 'g_chiesa' else 1.0, rot))
    for k, pts in out.items():
        ist('citta_' + k, k if k not in ('g_palma', 'g_agrume') else k, pts)
    print('città: ' + ', '.join('%s %d' % (k, len(v)) for k, v in out.items()), flush=True)
    # mura con torri e porte
    gates = {1: 0.5, 4: 0.45, 14: 0.5, 16: 0.5}
    for i in range(len(MURA)):
        if RIM_I0 <= i <= RIM_I1:      # lungo la Cala: banchina, non mura
            continue
        (ax, ay), (bx, by) = poly2[i], poly2[i + 1]
        Lseg = math.hypot(bx - ax, by - ay); ang = math.atan2(by - ay, bx - ax)
        ux, uy = (bx - ax) / Lseg, (by - ay) / Lseg
        cuts = []
        if i in gates and Lseg > 40:
            g0 = Lseg * gates[i] - 14.0
            cuts.append((g0, g0 + 28.0))
            o = P.porta_pa(name='porta_%d' % i, seed=i)
            put(o, ax + ux * (g0 + 6.0), ay + uy * (g0 + 6.0), 0.0, math.degrees(ang))
        nT = max(1, int(Lseg / 45))
        cur = 0.0; pieces = []
        marks = sorted([(Lseg * k / nT, 'T') for k in range(nT)] + [(c0, 'G') for c0, c1 in cuts])
        for t, k in marks:
            if k == 'T':
                if any(c0 - 8 < t < c1 + 8 for c0, c1 in cuts):
                    continue
                if t - 4.0 - cur > 1.0:
                    pieces.append((cur, t - 4.0))
                if not (REALE and in_poly([ax + ux * t], [ay + uy * t], CALA)[0]):
                    o = P.torre_mura_pa(8.0, 18.0, name='torre_m_%d_%d' % (i, int(t)), seed=int(t) + i)
                    put(o, ax + ux * (t - 4.0) + uy * 1.0, ay + uy * (t - 4.0) - ux * 1.0, 0.0, math.degrees(ang))
                cur = t + 4.0
            else:
                c0, c1 = [c for c in cuts if c[0] == t][0]
                if c0 - cur > 1.0:
                    pieces.append((cur, c0))
                cur = c1
        if Lseg - cur > 1.0:
            pieces.append((cur, Lseg))
        for j, (s0, s1) in enumerate(pieces):
            if s1 - s0 < 1.0:
                continue
            if REALE and in_poly([ax + ux * (s0 + s1) / 2], [ay + uy * (s0 + s1) / 2], CALA)[0]:
                continue
            o = P.mura_pa(s1 - s0, 12.0, 3.0, name='mura_%d_%d' % (i, j), seed=i * 10 + j)
            put(o, ax + ux * s0, ay + uy * s0, 0.0, math.degrees(ang))
    # spalto: fascia di terra battuta fuori dalle mura, separa la città dai giardini
    sv = []; sf = []
    for i in range(len(MURA)):
        if RIM_I0 <= i <= RIM_I1:
            continue
        (ax, ay), (bx, by) = poly2[i], poly2[i + 1]
        L = math.hypot(bx - ax, by - ay); nx, ny = (by - ay) / L, -(bx - ax) / L
        k = len(sv)
        for (px, py) in ((ax + nx * 2, ay + ny * 2), (bx + nx * 2, by + ny * 2), (bx + nx * 34, by + ny * 34), (ax + nx * 34, ay + ny * 34)):
            sv.append((px, py, 0.07 + ZC(px, py)))
        sf.append((k, k + 1, k + 2, k + 3))
    me = bpy.data.meshes.new('spalto'); me.from_pydata(sv, [], sf); me.materials.append(P.MAT('terra_batt'))
    ob = bpy.data.objects.new('spalto', me); bpy.context.scene.collection.objects.link(ob)
    # banchina della Cala (calcarenite) e Castello a Mare all'imboccatura nord
    K = E.Kit('banchina')
    _bordo = list(zip(CALA, CALA[1:] + CALA[:1])) if REALE else list(zip(MURA[RIM_I0:RIM_I1 + 1], MURA[RIM_I0 + 1:RIM_I1 + 2]))
    for (ax, ay), (bx, by) in _bordo:
        if REALE and (max(ax, bx) > COSTA_X - 5 or math.hypot(bx - ax, by - ay) < 0.5):
            continue
        L = math.hypot(bx - ax, by - ay); ang = math.atan2(by - ay, bx - ax)
        nx, ny = math.sin(ang), -math.cos(ang)
        K.prism([(ax, ay), (bx, by), (bx + nx * 4, by + ny * 4), (ax + nx * 4, ay + ny * 4)], lambda p, q, e: Vector((p, q, e)), -1.2, 0.6, 'tufo_s')
    K.to_object()
    _cm = S(1790.0, 345.0)[0] if REALE else (1548, 258)
    put(P.castello_mare(), _cm[0], _cm[1], 0.0, 0)
    for i, (x0, y0, w, d) in enumerate(FONDACI):
        o = P.fondaco(90 + i, name='fondaco_%d' % i)
        pass
        put(o, x0, y0, 0.0, 0)


def mercato():
    """Bucceria: piazza lastricata, banchi della carne e del pesce, verdure e agrumi, loggia dei mercanti, figure semplici"""
    r = random.Random(81)
    x0, y0, w, d = MERCATO
    K = E.Kit('piazza_mercato'); K.box(x0, y0, 0.0, x0 + w, y0 + d, 0.08, 'selciato'); alza(K.to_object(), x0 + w / 2, y0 + d / 2)
    pc = PA.proto_coll()
    kinds = ['carne', 'carne', 'pesce', 'pesce', 'verdura']
    protos = [P.banco_mercato(900 + i, kinds[i % len(kinds)], coll=pc) for i in range(10)]
    k = 0
    for row, (yy, rot) in enumerate(((y0 + 6.0, 0), (y0 + 16.0, 180), (y0 + 22.5, 0), (y0 + 33.0, 180))):
        x = x0 + 5.0
        while x < x0 + w - 6:
            src = protos[(k * 7 + row) % len(protos)]
            o = src.copy(); bpy.context.scene.collection.objects.link(o)
            put(o, x if rot == 0 else x + 3.0, yy, 0.08, rot)
            x += r.uniform(3.8, 4.8); k += 1
    lg = P.loggia_mercanti(95, name='loggia_mercanti'); put(lg, x0 + w - 18.0, y0 + d + 1.5, 0.0, 180)
    # figure: prototipi; alcune si muovono lentamente (animate) per la sosta finale
    figs = [P.figura(1000 + i, coll=pc) for i in range(24)]
    n = 0
    bands = [(1.5, 4.5), (9.0, 13.5), (17.5, 21.0), (25.5, 30.5), (34.0, 38.5)]
    placed = []
    for i in range(400):
        if n >= 165:
            break
        b0, b1 = bands[i % len(bands)]
        fx = x0 + r.uniform(3, w - 3); fy = y0 + r.uniform(b0, b1)
        if any(math.hypot(fx - px, fy - py) < 1.1 for px, py in placed):
            continue
        placed.append((fx, fy))
        src = figs[i % len(figs)]
        o = src.copy(); bpy.context.scene.collection.objects.link(o)
        put(o, fx, fy, 0.08, r.uniform(0, 360))
        if False:                             # 27/11: figure ferme, niente piedi che scivolano; passeggia lentamente lungo la corsia negli ultimi secondi
            a = r.choice([0.0, math.pi]) + r.uniform(-0.25, 0.25); dist = r.uniform(2.0, 4.5)
            f0 = NF - 140 - r.randint(0, 20); f1 = NF - 1
            o.rotation_euler = (0, 0, a + math.pi / 2)
            o.keyframe_insert('location', frame=f0); o.keyframe_insert('rotation_euler', frame=f0)
            o.location = (fx + dist * math.cos(a), fy + dist * math.sin(a), 0.08)
            o.keyframe_insert('location', frame=f1)
        n += 1
    print('mercato: banchi %d, figure %d' % (k, n), flush=True)


def strada():
    return
    y = STREET_Y
    K = E.Kit('vicolo')
    K.box(30, y - 2.6, 0.0, 190, y + 2.6, 0.08, 'selciato')
    K.to_object()
    r = random.Random(77)
    for side in (1, -1):
        x = 32.0; k = 0
        while x < 186:
            w = r.uniform(6.5, 10.5)
            if side == 1 and k == 4:
                o = P.casatorre_pa(800 + k, 7.5, 19.0, name='casatorre_via'); w = 7.5
            else:
                o = P.casa_pa((800 if side > 0 else 900) + k, w, r.uniform(8, 11), r.choice([6.8, 10.2, 10.2, 13.6]), True, name='casa_via_%d_%d' % (side, k))
            if side == 1:
                put(o, x, y + 2.6, 0.0, 0)
            else:
                put(o, x + w, y - 2.6, 0.0, 180)
            x += w + 0.04; k += 1


def grid_pts(key, x0, y0, x1, y1, step, r, jit=1.0, sc=(0.85, 1.15)):
    out = []
    x = x0
    while x <= x1:
        yy = y0
        while yy <= y1:
            wx, wy = L2W(key, (x + r.uniform(-jit, jit), yy + r.uniform(-jit, jit)))
            out.append((wx, wy, 0.0, r.uniform(*sc), r.uniform(0, 6.28)))
            yy += step
        x += step
    return out



def bifora_palazzo(op, lx=57.4, z_davanzale=50.9):
    """bifora normanna aperta sulla fronte orientale del Palazzo (ghiere a conci alternati di tufo chiaro e lava, colonnina con
    capitello, imposte di legno aperte verso l'interno) e, dietro, una stanza in penombra del Duecento (parete con mosaico dorato in
    luce radente, cassone, panca, drappo rosso), scavata nel corpo del Palazzo con un taglio booleano.
    Riferimento locale: x verso l'esterno (0 = filo della facciata), y lungo la facciata, z dal davanzale."""
    (_px, _py), pr = POS['palazzo']
    wx, wy = L2W('palazzo', (lx, 0.0))[:2]
    rot = math.radians(pr - 90.0)
    # materiali scuri della stanza: con Eevee la luce del cielo entra negli interni, quindi pareti e pavimento hanno poca riflettanza
    P.MY['stanza_muro'] = lambda: E.m_flat('stanza_muro', E.srgb((120, 98, 74)), 0.92)
    P.MY['stanza_pav'] = lambda: E.m_flat('stanza_pav', E.srgb((96, 78, 60)), 0.85)
    loc = Vector((wx, wy, z_davanzale))
    def piazza(ob):
        ob.location = loc; ob.rotation_euler = (0, 0, rot)
        return ob
    # taglio: vano della bifora attraverso il muro (spessore 0,9 m) e stanza 4,6 x 5 x 4,4 m
    co = None                                                       # il vano e la stanza sono ricavati nel modello del Palazzo (foro)
    K = E.Kit('bifora')
    pz = lambda p, q, e: Vector((e, p, q))
    # timpano e stipiti: fasce verticali sottili che seguono gli archi (tutto sesto appena rialzato)
    r_in, yc, zi = 0.575, 0.675, 2.55
    for y0 in np.arange(-1.42, 1.42, 0.04):
        y1 = y0 + 0.04; ym = (y0 + y1) / 2
        if abs(ym) > 1.25:
            zb = 0.0                                                  # stipite
        elif abs(abs(ym) - yc) <= r_in:
            zb = zi + math.sqrt(max(r_in ** 2 - (abs(ym) - yc) ** 2, 0.0)) * 1.08
        else:
            zb = zi + 0.12                                            # sopra la colonnina
        K.box(-0.9, y0, zb, -0.05, y1, 4.35, 'tufo')
    # ghiere bicrome dei due archi e ghiera grande esterna (conci alternati di tufo chiaro e lava)
    def ghiera(ycen, zc, r0, r1, n, x0, x1, k=1.08):
        for i in range(n):
            t0 = math.pi * i / n; t1 = math.pi * (i + 1) / n
            pts = [(ycen + r0 * math.cos(t0), zc + r0 * math.sin(t0) * k), (ycen + r1 * math.cos(t0), zc + r1 * math.sin(t0) * k),
                   (ycen + r1 * math.cos(t1), zc + r1 * math.sin(t1) * k), (ycen + r0 * math.cos(t1), zc + r0 * math.sin(t1) * k)]
            K.prism(pts, pz, x0, x1, 'tufo_l' if i % 2 == 0 else 'lava')
    ghiera(-yc, zi, r_in, r_in + 0.2, 9, -0.12, 0.06)
    ghiera(yc, zi, r_in, r_in + 0.2, 9, -0.12, 0.06)
    ghiera(0.0, 2.75, 1.45, 1.78, 15, -0.05, 0.14, 1.0)
    K.box(-0.05, -1.78, 2.6, 0.14, -1.45, 2.75, 'tufo_l'); K.box(-0.05, 1.45, 2.6, 0.14, 1.78, 2.75, 'tufo_l')
    # davanzale, colonnina di marmo con base e capitello
    K.box(-0.95, -1.5, -0.18, 0.18, 1.5, 0.0, 'tufo_l')
    # muratura che chiude ai lati la vecchia arcata cieca della facciata, dentro la ghiera grande
    # 30/11 (Giovanni): niente riquadro che sporge dalla facciata: la muratura di chiusura sta a filo del muro e dentro il vano
    K.box(-0.16, -2.3, -0.4, 0.0, -1.42, 4.4, 'tufo'); K.box(-0.16, 1.42, -0.4, 0.0, 2.3, 4.4, 'tufo')
    K.box(-0.16, -2.3, 4.3, 0.0, 2.3, 4.4, 'tufo')
    K.box(-0.16, -1.5, -0.4, 0.0, 1.5, -0.18, 'tufo')
    K.cyl((-0.45, 0.0), 0.085, 0.075, 0.12, 2.3, 'marmo_b', 12)
    K.box(-0.6, -0.14, 0.0, -0.3, 0.14, 0.12, 'marmo_b')
    K.box(-0.66, -0.2, 2.3, -0.24, 0.2, 2.55, 'marmo_b')
    piazza(K.to_object())
    # stanza: pavimento, parete di fondo con fascia di mosaico dorato, cassone, panca, drappo
    R = E.Kit('stanza_bifora')
    R.box(-5.9, -2.3, -0.1, -0.85, 2.3, 0.0, 'stanza_pav')
    R.box(-5.88, -1.7, 1.1, -5.84, 1.7, 2.9, 'mosaico')
    R.box(-5.87, -2.3, 3.05, -5.84, 2.3, 3.4, 'mosaico')
    R.box(-5.6, 0.5, 0.0, -4.95, 2.0, 0.72, 'legno'); R.box(-5.65, 0.45, 0.72, -4.9, 2.05, 0.8, 'legno')
    R.box(-4.9, -2.25, 0.0, -2.0, -1.85, 0.45, 'legno')
    R.box(-4.6, 2.26, 1.0, -2.4, 2.29, 3.9, 'v_rosso')
    R.box(-4.7, 2.2, 3.85, -2.3, 2.3, 3.95, 'legno')
    piazza(R.to_object())
    # imposte di legno aperte verso l'interno, incernierate agli stipiti
    for sgn in (-1, 1):
        I = E.Kit('imposta_%d' % (sgn + 1))
        I.box(-1.22, -0.03, 0.05, 0.0, 0.03, 2.5, 'legno')
        io = I.to_object()
        io.parent = None
        hinge = Vector((-0.9, sgn * 1.25, 0.0))
        ang = rot + math.radians(180 + sgn * 65.0)
        hw = Matrix.Rotation(rot, 4, 'Z') @ hinge
        io.location = loc + hw; io.rotation_euler = (0, 0, ang)
    # luce calda e debole nella stanza, e un poco di luce radente sulla parete del mosaico
    for nome, pos, en, col in (('luce_stanza', (-3.4, -1.4, 3.7), 700.0, (1.0, 0.66, 0.36)), ('luce_mosaico', (-5.2, 2.1, 1.6), 450.0, (1.0, 0.74, 0.44)), ('luce_cassone', (-4.2, 1.2, 1.2), 150.0, (1.0, 0.70, 0.40))):
        ld = bpy.data.lights.new(nome, 'POINT'); ld.energy = en; ld.color = col; ld.shadow_soft_size = 0.4
        ld.use_shadow = False                                       # 30/11: le ombre di queste luci sfarfallavano da un fotogramma all'altro
        lo = bpy.data.objects.new(nome, ld); bpy.context.scene.collection.objects.link(lo)
        lo.location = loc + Matrix.Rotation(rot, 4, 'Z') @ Vector(pos)
    return co


def tinta(ob, rgb, suff):
    """copia i materiali dell'oggetto moltiplicando il colore di base (pietra dorata o più chiara)"""
    for slot in ob.material_slots:
        m = slot.material
        if m is None or not m.use_nodes:
            continue
        m2 = m.copy(); m2.name = m.name + '_' + suff
        nt = m2.node_tree
        for nd in [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']:
            inp = nd.inputs['Base Color']
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0
            mx.inputs['B'].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            if inp.is_linked:
                src = inp.links[0].from_socket
                nt.links.new(src, mx.inputs['A'])
            else:
                mx.inputs['A'].default_value = inp.default_value[:]
            nt.links.new(mx.outputs['Result'], inp)
        slot.link = 'OBJECT'
        slot.material = m2


def monumenti():
    r = random.Random(9)
    oc = place(P.cattedrale(), 'cattedrale')
    op = place(P.palazzo_reale(foro=(54.95, 59.55, 7.6, 12.0, 6.0) if FINE == 'cala8' else None), 'palazzo')
    if FINE == 'cala8':
        # torre campanaria oltre la via verso l'arcivescovado (gli archi di collegamento restano fuori finché non si decide)
        tc = S(372.0 - 92.0, 84.0 - 14.0)[0]
        put(P.casatorre_pa(611, 11.0, 38.0, name='torre_campanaria'), tc[0] - 5.5, tc[1] - 5.5, 0.0, ANG_S + 7.1)
        # spiazzo della Cattedrale verso il Cassaro, lastricato e aderente al pendio
        sp = [tuple(S(a_, l_)[0]) for a_, l_ in ((322, 16), (432, 28), (427, 60), (316, 48))]
        xs_ = [p[0] for p in sp]; ys_ = [p[1] for p in sp]
        grid_mesh('spiazzo_cattedrale', min(xs_), max(xs_), min(ys_), max(ys_), 4.0, lambda X, Y: ZC(X, Y) + 0.12, P.MAT('selciato'),
                  lambda cx, cy, cz: in_poly(cx, cy, sp))
        bifora_palazzo(op, 57.25, op.location.z + 7.6)                 # bifora normanna aperta con la stanza dietro
    if FINE in ('cala2', 'cala3', 'cala4', 'cala7', 'cala8'):
        tinta(op, (1.12, 1.0, 0.76), 'dorato')
        tinta(oc, (1.22, 1.18, 1.10), 'chiaro')
    place(P.san_giovanni(), 'san_giovanni')
    place(P.martorana(), 'martorana')
    place(P.san_cataldo(), 'san_cataldo')
    place(P.zisa(), 'zisa')
    place(P.cuba(), 'cuba')
    place(P.ponte_ammiraglio(), 'ponte')
    for key, (x0, y0, x1, y1) in (('cattedrale', (-10, -40, 40, 90)), ('martorana', (-6, -16, 22, 4)), ('san_cataldo', (-20, -48, 22, 16)),
                                  ('palazzo', (-4, -70, 96, 0)), ('san_giovanni', (-33, -48, 58, 38))):
        K = E.Kit('piazza_' + key)
        K.box(x0, y0, 0.0, x1, y1, 0.07, 'selciato' if key != 'san_giovanni' else 'terra_batt')
        place(K.to_object(), key)
    palme, agrumi = [], []
    w = lambda key, x, y, s=1.0: (*L2W(key, (x, y)), 0.0, s, r.uniform(0, 6.28))
    agrumi += [w('san_giovanni', x, y, 0.8) for x, y in ((3.0, -20.0), (12.0, -20.0), (3.0, -11.0), (12.0, -11.0))]
    palme += [w('san_giovanni', x, y, s) for x, y, s in ((13.5, -9.5, 0.9), (-7, -4, 1.1), (31, -14, 1.2), (30, 5, 1.0), (-6, 14, 0.9), (36, -26, 1.05))]
    agrumi += grid_pts('san_giovanni', 19, -27, 38, -10, 4.5, r, sc=(0.8, 1.0))
    # 27/11: orto e giardino attorno a San Giovanni (le case non lo soffocano), palme ai margini
    agrumi += grid_pts('san_giovanni', 32, -46, 56, 34, 5.0, r, sc=(0.8, 1.05)) + grid_pts('san_giovanni', -31, -46, -10, 34, 5.0, r, sc=(0.8, 1.05))
    agrumi += grid_pts('san_giovanni', -6, 22, 30, 34, 5.0, r, sc=(0.8, 1.0))
    palme += [w('san_giovanni', x, y, s) for x, y, s in ((-28, -42, 1.1), (52, 30, 1.0), (54, -40, 1.15), (-26, 30, 1.05), (34, 34, 0.95), (-30, -8, 1.1), (55, -5, 1.0))]
    palme += [w('san_cataldo', x, y, s) for x, y, s in ((-18, -44, 1.05), (20, -45, 1.1), (-19, -20, 0.95))]
    palme += [w('palazzo', x, -22, r.uniform(0.9, 1.2)) for x in range(4, 66, 9)]
    agrumi += grid_pts('palazzo', -28, -5, -8, 50, 5.0, r)
    palme += [w('zisa', x, y, r.uniform(0.9, 1.25)) for x in (-1.5, 37.9) for y in range(-34, -6, 7)]
    palme += [w('zisa', x, y, 1.1) for x, y in ((-12, 8), (48, 10), (-15, -45), (52, -42))]
    agrumi += grid_pts('zisa', -60, -70, -10, 30, 5.5, r) + grid_pts('zisa', 46, -70, 96, 30, 5.5, r) + grid_pts('zisa', -6, -80, 42, -45, 5.5, r)
    palme += [w('cuba', x, y, r.uniform(0.95, 1.25)) for x in range(-36, 54, 12) for y in (-25.5, 42.5)]
    palme += [w('cuba', x, y, 1.1) for x in (-41.5, 57.5) for y in range(-18, 40, 14)]
    agrumi += grid_pts('cuba', -95, -70, -50, 90, 6.0, r) + grid_pts('cuba', 62, -70, 110, 90, 6.0, r)
    palme += [w('san_cataldo', x, y, s) for x, y, s in ((-6, -9, 1.0), (23, -3, 1.15))]
    palme += [w('cattedrale', x, y, s) for x, y, s in ((-7, -22, 1.1), (37, -24, 1.0), (-8, 40, 1.2), (37, 60, 0.9))]
    bx, by = BRIDGE_X
    palme += [(bx + dx, by + dy, 0.0, r.uniform(0.9, 1.2), r.uniform(0, 6.28)) for dx, dy in ((-40, 34), (-25, 56), (55, 44), (-60, -50), (30, -66), (110, 34), (95, -44))]
    zuc = [(xx + r.uniform(-0.6, 0.6), yy + r.uniform(-0.6, 0.6), 0.0, r.uniform(0.85, 1.1), r.uniform(0, 6.28))
           for xx in np.arange(bx + 40, bx + 120, 5.5) for yy in np.arange(by + 70, by + 100, 5.5)]
    ist('palme_mon', 'g_palma', palme)
    ist('agrumi_mon', 'g_agrume', agrumi)
    ist('orto_ponte', 'g_agrume', zuc)
    can = []
    pts = RIVER
    for i in range(1, len(pts) - 1):
        a, b = Vector(pts[i - 1]), Vector(pts[i + 1])
        d = (b - a).normalized(); n = Vector((-d.y, d.x))
        for side in (-1, 1):
            for k in range(3):
                if r.random() < 0.6:
                    q = Vector(pts[i]) + n * side * r.uniform(15.0, 21.0) + d * r.uniform(-5, 5)
                    if abs(q.x - bx) < 14 and abs(q.y - by) < 40:
                        continue
                    can.append((q.x, q.y, -1.0, r.uniform(0.9, 1.3), r.uniform(0, 6.28)))
    ist('canneti', 'g_canna', can)


def giardini_mulini(hws):
    r = random.Random(33)
    palme, agrumi = [], []
    for i, (x0, y0, S) in enumerate(GIARDINI):
        o = P.giardino_recintato(140 + i, name='giardino_rec_%d' % i, size=S)
        put(o, x0, y0, 0.0, 0)
        for a in np.arange(5, S - 4, 6.0):
            for b in np.arange(5, S - 4, 6.0):
                if abs(a - S / 2) < 11 and abs(b - S / 2) < 11:
                    continue
                if abs(a - S / 2) < 2 or abs(b - S / 2) < 2:
                    continue
                (palme if (int(a / 6) + int(b / 6)) % 7 == 0 else agrumi).append((x0 + a + r.uniform(-0.8, 0.8), y0 + b + r.uniform(-0.8, 0.8), 0.0, r.uniform(0.8, 1.1), r.uniform(0, 6.28)))
    ist('giardini_palme', 'g_palma', palme)
    ist('giardini_agrumi', 'g_agrume', agrumi)
    # mulini ad acqua sulla riva dell'Oreto
    Pv = [Vector((p[0], p[1], 0)) for p in RIVER]
    ib = min(range(len(Pv)), key=lambda i: (Pv[i] - Vector((BRIDGE_X[0], BRIDGE_X[1], 0))).length)
    for k, (di, side) in enumerate(((-40, 1), (-110, -1), (-190, 1))):
        i = max(2, ib + di)
        d = (Pv[i + 1] - Pv[i - 1]).normalized(); n = Vector((-d.y, d.x, 0)) * side
        mu, wh = PA.mulino(name='mulino_%d' % k)
        ang = math.atan2(-n.y, -n.x)
        ly = Vector((n.y, -n.x, 0))
        O = Pv[i] + n * (hws[i] + 11.7) - ly * 4.0
        mu.location = (O.x, O.y, 0.0); mu.rotation_euler = (0, 0, ang)


def navi():
    r = random.Random(12)
    if REALE:
        kk = ['tarida', 'galea', 'tarida', 'galea', 'tarida', 'tarida', 'galea', 'tarida']
        spots = [(*S(a, l)[0], ang, k) for (a, l, ang), k in zip(((1560, 150, 200), (1620, 205, 170), (1700, 245, 160), (1655, 130, 185),
                                                                   (1750, 185, 175), (1525, 195, 210), (1800, 255, 150), (1605, 250, 230)), kk)]
        spots += [(*S(a, l)[0], ang, k) for (a, l, ang, k) in ((1990, 120, 150, 'tarida'), (2120, 260, 120, 'galea'), (2250, -150, 165, 'tarida'), (2050, 420, 135, 'tarida'))]
        for i, (x, y, ang, kind) in enumerate(spots):
            o = P.nave(30 + i, kind, name='nave_%d' % i)
            s_ = 0.8 if kind == 'tarida' and i < 5 else 1.0
            o.scale = (s_, s_, s_)
            put(o, x, y, -0.35, ang + 21.1)
        k = 0
        while k < 14:
            a, l = r.uniform(1500, 1820), r.uniform(80, 300)
            x, y = S(a, l)[0]
            if in_poly([x], [y], CALA)[0] and _dist_cala([x], [y])[0] > 12:
                o = P.nave(60 + k, 'galea', name='barca_%d' % k); o.scale = (0.28, 0.32, 0.3)
                put(o, x, y, -0.3, r.uniform(0, 360)); k += 1
        K = E.Kit('catena_cala')
        p0 = S(1880.0, 100.0)[0]; p1 = S(1815.0, 330.0)[0]
        Lk = math.hypot(*(p1 - p0)); ux, uy = (p1 - p0) / Lk
        for t in np.arange(0, Lk, 4.0):
            cx, cy = p0[0] + ux * t, p0[1] + uy * t
            K.box(cx - 1.8, cy - 1.1, -0.45, cx + 1.8, cy + 1.1, 0.15, 'legno')
        K.to_object()
        tc = S(1885.0, 80.0)[0]
        put(P.torre_mura_pa(9.0, 17.0, name='torre_catena', seed=77), tc[0], tc[1], 0.0, 90)
        return
    spots = [(1380, 60, 200, 'tarida'), (1470, 210, 160, 'tarida'), (1330, 190, 250, 'galea'), (1500, 140, 185, 'tarida'), (1410, 260, 175, 'galea'), (1300, 120, 210, 'tarida'), (1440, 110, 190, 'tarida'), (1350, 240, 230, 'galea'),
             (1760, 120, 150, 'tarida'), (1900, 260, 120, 'galea'), (2050, -150, 165, 'tarida'), (1820, 420, 135, 'tarida')]
    for i, (x, y, ang, kind) in enumerate(spots):
        o = P.nave(30 + i, kind, name='nave_%d' % i)
        s = 0.8 if kind == 'tarida' and i < 5 else 1.0
        o.scale = (s, s, s)
        put(o, x, y, -0.35, ang)
    # barche minori nella Cala
    for i in range(14):
        o = P.nave(60 + i, 'galea', name='barca_%d' % i); o.scale = (0.28, 0.32, 0.3)
        put(o, CALA_C[0] + r.uniform(-110, 110), CALA_C[1] + r.uniform(-110, 110), -0.3, r.uniform(0, 360))
    # 28/11: catena di chiusura all'imboccatura della Cala, tesa su galleggianti dal Castello a Mare alla torre della catena
    K = E.Kit('catena_cala')
    y = 62.0
    while y < 246.0:
        K.box(1597.0, y, -0.45, 1600.6, y + 2.2, 0.15, 'legno')          # galleggiante
        K.box(1598.6, y + 2.2, -0.05, 1599.0, y + 4.0, 0.12, 'lava')
        y += 4.0
    K.to_object()
    put(P.torre_mura_pa(9.0, 17.0, name='torre_catena', seed=77), 1594.0, 44.0, 0.0, 90)


def conca_doro(track2):
    """appezzamenti fitti e irregolari della Conca d'Oro: agrumeti scuri e densi, palmizi, orti a righe, grano, prati;
    oliveti e prati secchi sulle pendici; canali d'irrigazione; alberi veri solo vicino alla città e alla traiettoria"""
    r = random.Random(21)
    cell = 110.0
    x0g, y0g = -6600.0, -4600.0
    xs = np.arange(x0g, 1700, cell); ys = np.arange(y0g, 4200, cell)
    nx_, ny_ = len(xs) + 1, len(ys) + 1
    JX = np.array([[r.uniform(-24, 24) for j in range(ny_)] for i in range(nx_)]); JY = np.array([[r.uniform(-24, 24) for j in range(ny_)] for i in range(nx_)])
    GX = x0g + np.arange(nx_)[:, None] * cell + JX; GY = y0g + np.arange(ny_)[None, :] * cell + JY
    GZ = quota(GX, GY)
    CXc = (GX[:-1, :-1] + GX[1:, 1:]) / 2; CYc = (GY[:-1, :-1] + GY[1:, 1:]) / 2; CZc = quota(CXc, CYc)
    inside = in_poly(CXc, CYc, MURA) | (seg_dist(CXc, CYc, MURA + [MURA[0]]) < 45)
    nearriv = seg_dist(CXc, CYc, RIVER) < 90
    xcst = coast_x(CYc)
    gv = []; gf = []; gm = []
    kinds_m = ['giardino', 'orto', 'terra_grano', 'terra_orto', 'agrumeto', 'oliveto', 'prato_secco']
    citr, palm, palm_far, canals = [], [], [], []
    MON = [L2W(k, (15, 0)) for k in ('zisa', 'cuba')] + [BRIDGE_X] + [(x0 + S / 2, y0 + S / 2) for x0, y0, S in GIARDINI]
    for i in range(len(xs)):
        for j in range(len(ys)):
            cx, cy, z = CXc[i, j], CYc[i, j], CZc[i, j]
            if z < 0.0 or z > 150 or inside[i, j] or nearriv[i, j] or cx > xcst[i, j] - 60:
                continue
            if any(math.hypot(cx - mx, cy - my) < 170 for mx, my in MON):
                continue
            zz = (GZ[i, j], GZ[i + 1, j], GZ[i + 1, j + 1], GZ[i, j + 1])
            if max(zz) - min(zz) > 12.0:          # niente appezzamenti sulle pendenze forti
                continue
            q = [(GX[i, j], GY[i, j], GZ[i, j]), (GX[i + 1, j], GY[i + 1, j], GZ[i + 1, j]), (GX[i + 1, j + 1], GY[i + 1, j + 1], GZ[i + 1, j + 1]), (GX[i, j + 1], GY[i, j + 1], GZ[i, j + 1])]
            Q = [Vector(p) for p in q]
            # divisione irregolare in due o tre strisce
            subs = []
            if r.random() < 0.6:
                t1 = r.uniform(0.3, 0.7)
                if r.random() < 0.5:
                    m1 = Q[0].lerp(Q[1], t1); m2 = Q[3].lerp(Q[2], t1)
                    subs = [[Q[0], m1, m2, Q[3]], [m1, Q[1], Q[2], m2]]
                else:
                    m1 = Q[0].lerp(Q[3], t1); m2 = Q[1].lerp(Q[2], t1)
                    subs = [[Q[0], Q[1], m2, m1], [m1, m2, Q[2], Q[3]]]
            else:
                subs = [Q]
            dc = math.hypot(cx - CITY_C[0], cy - CITY_C[1])
            nearp = dc < 2200 or seg_dist([cx], [cy], track2)[0] < 500
            for sq in subs:
                u = r.random()
                if z > 35:
                    kind = 'oliveto' if u < 0.55 else ('prato_secco' if u < 0.8 else 'grano')
                else:
                    kind = 'agrumeto' if u < 0.5 else ('palmeto' if u < 0.58 else ('orto' if u < 0.8 else ('grano' if u < 0.93 else 'prato')))
                    if dc > 2800 and kind == 'orto':
                        kind = 'agrumeto'
                mat = {'agrumeto': 'giardino' if nearp else 'agrumeto', 'palmeto': 'giardino', 'orto': 'orto', 'grano': 'terra_grano',
                       'prato': 'terra_orto', 'oliveto': 'oliveto', 'prato_secco': 'prato_secco'}[kind]
                cc = (sq[0] + sq[1] + sq[2] + sq[3]) / 4
                b = len(gv)
                for pv in sq:
                    pp = cc + (pv - cc) * 0.975
                    gv.append((pp.x, pp.y, pv.z + 0.12))
                gf.append((b, b + 1, b + 2, b + 3)); gm.append(kinds_m.index(mat))
                if not nearp:
                    if kind == 'palmeto':
                        for k in range(4):
                            a_, b_ = r.random(), r.random()
                            pp = sq[0].lerp(sq[1], a_).lerp(sq[3].lerp(sq[2], a_), b_)
                            palm_far.append((pp.x, pp.y, pp.z, r.uniform(0.85, 1.2), r.uniform(0, 6.28)))
                    continue
                c0, c1, c2, c3 = [cc + (pv - cc) * 0.94 for pv in sq]
                def bil(a_, b_):
                    return c0 * (1 - a_) * (1 - b_) + c1 * a_ * (1 - b_) + c2 * a_ * b_ + c3 * (1 - a_) * b_
                La = (c1 - c0).length; Lb = (c3 - c0).length
                if kind == 'agrumeto':
                    na, nb = max(1, int(La / 8.0)), max(1, int(Lb / 8.0))
                    for a_ in range(na):
                        for b_ in range(nb):
                            pp = bil((a_ + 0.5) / na, (b_ + 0.5) / nb)
                            citr.append((pp.x + r.uniform(-0.6, 0.6), pp.y + r.uniform(-0.6, 0.6), pp.z, r.uniform(0.85, 1.1), r.uniform(0, 6.28)))
                elif kind == 'palmeto':
                    na, nb = max(1, int(La / 11.0)), max(1, int(Lb / 11.0))
                    for a_ in range(na):
                        for b_ in range(nb):
                            pp = bil((a_ + 0.5) / na, (b_ + 0.5) / nb)
                            palm.append((pp.x + r.uniform(-1.5, 1.5), pp.y + r.uniform(-1.5, 1.5), pp.z, r.uniform(0.8, 1.2), r.uniform(0, 6.28)))
                if r.random() < 0.35:
                    for t in (0.2, 0.6):
                        pp = sq[0].lerp(sq[1], t)
                        palm.append((pp.x, pp.y, pp.z, r.uniform(0.85, 1.2), r.uniform(0, 6.28)))
            if j % 2 == 0 and z < 35 and r.random() < 0.6:
                canals.append((q[0], q[1]))
    me = bpy.data.meshes.new('appezzamenti'); me.from_pydata(gv, [], gf)
    mlist = [P.MAT('giardino'), M('orto'), PA.PM('terra_grano'), P.MAT('terra_orto'), M('agrumeto'), M('oliveto'), M('prato_secco')]
    for mt in mlist:
        me.materials.append(mt)
    for poly, k in zip(me.polygons, gm):
        poly.material_index = k
    o = bpy.data.objects.new('appezzamenti', me); bpy.context.scene.collection.objects.link(o)
    cv = []; cf = []; av = []; af = []
    for (a, b) in canals:
        A = Vector(a); Bv = Vector(b); d = (Bv - A); d.z = 0; d.normalize(); n = Vector((-d.y, d.x, 0)) * 0.9
        k = len(cv)
        for p in (A - n, A + n, Bv + n, Bv - n):
            cv.append((p.x, p.y, p.z + 0.26))
        cf.append((k, k + 1, k + 2, k + 3))
        k = len(av)
        for p in (A - n * 2.4, A + n * 2.4, Bv + n * 2.4, Bv - n * 2.4):
            av.append((p.x, p.y, p.z + 0.2))
        af.append((k, k + 1, k + 2, k + 3))
    for nm, vv, ff, mt in (('saie', cv, cf, P.MAT('vasca')), ('argini', av, af, P.MAT('giardino'))):
        me = bpy.data.meshes.new(nm); me.from_pydata(vv, [], ff); me.materials.append(mt)
        ob = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(ob)
    ist('conca_agrumi', 'g_agrume_far', citr)
    ist('conca_palme', 'g_palma', palm)
    ist('conca_palme_far', 'g_palma_far', palm_far)
    print('conca: appezzamenti %d, agrumi %d, palme %d+%d, canali %d' % (len(gf), len(citr), len(palm), len(palm_far), len(canals)), flush=True)
    # olivi e carrubi sparsi sulle pendici basse
    def keep2(cx, cy, cz):
        return (cz > 40) & (cz < 320) & (cx < 1400)
    s3 = grid_mesh('pendici_olivi', -11000, 3500, -10000, 9000, 90.0, quota, P.MAT('giardino'), keep2, 0.1)
    PA.scatter(s3, 'g_olivo', 0.00005, 4.0, 6.5, 0.0, 0.05, 41, name='sp_olivi')
    ng = s3.modifiers[-1].node_group
    jg = [n for n in ng.nodes if n.bl_idname == 'GeometryNodeJoinGeometry'][0]
    for l in list(ng.links):
        if l.to_node == jg and l.from_node.bl_idname == 'NodeGroupInput':
            ng.links.remove(l)


# ------------------------------------------------------------------ cielo e sole
def cielo():
    # cielo azzurro limpido (26/11): orizzonte azzurro chiaro invece del beige-grigio, nuvole rade e bianche
    sc = bpy.context.scene
    w = bpy.data.worlds.new('cielo'); sc.world = w
    w.use_nodes = True
    nt = w.node_tree; N = nt.nodes; L = nt.links
    bg = N['Background']
    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sep.inputs[0])
    rz = N.new('ShaderNodeValToRGB'); L.new(sep.outputs['Z'], rz.inputs[0])
    el = rz.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.58, 0.66, 0.76, 1)
    el[1].position = 0.5; el[1].color = (0.08, 0.25, 0.78, 1)
    e = el.new(0.03); e.color = (0.68, 0.79, 0.94, 1)
    e = el.new(0.13); e.color = (0.32, 0.53, 0.92, 1)
    e = el.new(0.30); e.color = (0.15, 0.37, 0.86, 1)
    dp = N.new('ShaderNodeVectorMath'); dp.operation = 'DOT_PRODUCT'; dp.name = 'dir_sole'
    L.new(tc.outputs['Generated'], dp.inputs[0])
    mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; mx.inputs[1].default_value = 0.0; L.new(dp.outputs['Value'], mx.inputs[0])
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 8.0; L.new(mx.outputs[0], pw.inputs[0])
    pw2 = N.new('ShaderNodeMath'); pw2.operation = 'POWER'; pw2.inputs[1].default_value = 900.0; L.new(mx.outputs[0], pw2.inputs[0])
    gl = N.new('ShaderNodeMath'); gl.operation = 'MULTIPLY_ADD'; L.new(pw.outputs[0], gl.inputs[0]); gl.inputs[1].default_value = 0.55
    p2 = N.new('ShaderNodeMath'); p2.operation = 'MULTIPLY'; p2.inputs[1].default_value = 25.0; L.new(pw2.outputs[0], p2.inputs[0]); L.new(p2.outputs[0], gl.inputs[2])
    sunc = N.new('ShaderNodeMix'); sunc.data_type = 'RGBA'; sunc.blend_type = 'ADD'
    L.new(gl.outputs[0], sunc.inputs['Factor']); L.new(rz.outputs['Color'], sunc.inputs['A']); sunc.inputs['B'].default_value = (1.0, 0.8, 0.55, 1)
    zc = N.new('ShaderNodeMath'); zc.operation = 'ADD'; zc.inputs[1].default_value = 0.06; L.new(sep.outputs['Z'], zc.inputs[0])
    dx = N.new('ShaderNodeMath'); dx.operation = 'DIVIDE'; L.new(sep.outputs['X'], dx.inputs[0]); L.new(zc.outputs[0], dx.inputs[1])
    dy = N.new('ShaderNodeMath'); dy.operation = 'DIVIDE'; L.new(sep.outputs['Y'], dy.inputs[0]); L.new(zc.outputs[0], dy.inputs[1])
    cmb = N.new('ShaderNodeCombineXYZ'); L.new(dx.outputs[0], cmb.inputs[0]); L.new(dy.outputs[0], cmb.inputs[1])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.6; nz.inputs['Detail'].default_value = 10; nz.inputs['Roughness'].default_value = 0.62
    L.new(cmb.outputs[0], nz.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); L.new(nz.outputs['Fac'], cr.inputs[0])
    cr.color_ramp.elements[0].position = 0.62; cr.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr.color_ramp.elements[1].position = 0.78; cr.color_ramp.elements[1].color = (1, 1, 1, 1)
    hz = N.new('ShaderNodeMapRange'); L.new(sep.outputs['Z'], hz.inputs[0]); hz.inputs['From Min'].default_value = 0.01; hz.inputs['From Max'].default_value = 0.10
    cm = N.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'; L.new(cr.outputs['Color'], cm.inputs[0]); L.new(hz.outputs[0], cm.inputs[1])
    sh = N.new('ShaderNodeTexNoise'); sh.inputs['Scale'].default_value = 1.6; sh.inputs['Detail'].default_value = 6; L.new(cmb.outputs[0], sh.inputs['Vector'])
    cc = N.new('ShaderNodeMix'); cc.data_type = 'RGBA'; L.new(sh.outputs['Fac'], cc.inputs['Factor'])
    cc.inputs['A'].default_value = (0.80, 0.84, 0.92, 1); cc.inputs['B'].default_value = (1.45, 1.42, 1.36, 1)
    cs = N.new('ShaderNodeMix'); cs.data_type = 'RGBA'; cs.blend_type = 'ADD'; L.new(pw.outputs[0], cs.inputs['Factor'])
    L.new(cc.outputs['Result'], cs.inputs['A']); cs.inputs['B'].default_value = (0.5, 0.35, 0.18, 1)
    mixc = N.new('ShaderNodeMix'); mixc.data_type = 'RGBA'
    L.new(cm.outputs[0], mixc.inputs['Factor']); L.new(sunc.outputs['Result'], mixc.inputs['A']); L.new(cs.outputs['Result'], mixc.inputs['B'])
    L.new(mixc.outputs['Result'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = float(os.environ.get('PA_SKY', '1.0'))
    w.mist_settings.start = 600.0; w.mist_settings.depth = 36000.0; w.mist_settings.falloff = 'LINEAR'
    ld = bpy.data.lights.new('sole', 'SUN')
    ld.energy = float(os.environ.get('PA_SUN', '3.8')); ld.color = (1.0, 0.87, 0.68); ld.angle = math.radians(1.0)
    so = bpy.data.objects.new('sole', ld); sc.collection.objects.link(so)
    set_sun(-140, 34)


def set_sun(az, el):
    a, e = math.radians(az), math.radians(el)
    v = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    so = bpy.data.objects['sole']
    so.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.world.node_tree.nodes['dir_sole'].inputs[1].default_value = v


# ------------------------------------------------------------------ volo dei monumenti (camera4.py)
SUN_VOLO = (-55, 36)             # sole del mattino da sud-est: illumina le facciate orientali della Zisa e del Palazzo
TR = None


TRB = None


def traiettoria_piano(n):
    """traiettoria di un piano (riferimento reale) portata nel riferimento della scena"""
    import importlib
    Q = importlib.import_module('piano%d' % n)
    # 30/11 (Giovanni): volo più veloce del 35% (8 battute), poi rallentato del 15% circa: 9 battute (30/11)
    nb = float(os.environ.get('PA_BATTUTE', '9.2')) or None
    t7 = Q.traiettoria(FPS, battute=nb)
    a, l = PR.xy2al(t7['pos'][:, 0], t7['pos'][:, 1])
    xy = S(a, l)
    pos = np.stack([xy[:, 0], xy[:, 1], t7['pos'][:, 2]], 1)
    rot = math.radians(ANG_S - PR.ANG_CASSARO)
    c, s_ = math.cos(rot), math.sin(rot)
    fw = t7['fw'].copy()
    fw[:, 0], fw[:, 1] = c * t7['fw'][:, 0] - s_ * t7['fw'][:, 1], s_ * t7['fw'][:, 0] + c * t7['fw'][:, 1]
    return dict(nf=t7['nf'], pos=pos, fw=fw, lens=np.asarray(t7['lens'], float), roll=np.zeros(t7['nf']), speed=t7['speed'])


def traiettoria_piano10():
    """traiettoria del piano 10 (riferimento reale a, l del piano 5) portata nel riferimento della scena"""
    import piano10 as Q10
    t = Q10.traiettoria(FPS, DUR)
    xy = S(t['a'], t['l'])
    pos = np.stack([xy[:, 0], xy[:, 1], t['z']], 1)
    yaw = t['yaw_al'] + math.radians(ANG_S)
    p = t['pitch']
    fw = np.stack([np.cos(p) * np.cos(yaw), np.cos(p) * np.sin(yaw), np.sin(p)], 1)
    vel = np.gradient(pos, axis=0) * FPS
    return dict(nf=t['nf'], pos=pos, fw=fw, lens=np.asarray(t['lens'], float), roll=np.zeros(t['nf']),
                speed=np.linalg.norm(vel, axis=1), dc=t['dc'], tag=t['tag'])


def traiettoria_piano7():
    """traiettoria approvata del piano 7 (riferimento reale) portata nel riferimento della scena"""
    import piano7 as Q7
    t7 = Q7.traiettoria(FPS)
    a, l = PR.xy2al(t7['pos'][:, 0], t7['pos'][:, 1])
    xy = S(a, l)
    pos = np.stack([xy[:, 0], xy[:, 1], t7['pos'][:, 2]], 1)
    rot = math.radians(ANG_S - PR.ANG_CASSARO)
    c, s_ = math.cos(rot), math.sin(rot)
    fw = t7['fw'].copy()
    fw[:, 0], fw[:, 1] = c * t7['fw'][:, 0] - s_ * t7['fw'][:, 1], s_ * t7['fw'][:, 0] + c * t7['fw'][:, 1]
    return dict(nf=t7['nf'], pos=pos, fw=fw, lens=t7['lens'], roll=np.zeros(t7['nf']), speed=t7['speed'])


def traccia():
    global TR
    if TR is None:
        if FINE == 'cala8' and PIANO10:
            TR = traiettoria_piano10()
        elif FINE == 'cala8':
            TR = traiettoria_piano(8)
        elif FINE == 'cala7':
            TR = traiettoria_piano7()
        elif FINE == 'cala4':
            TR = C4.traiettoria_cala4(FPS)
        elif FINE == 'cala3':
            TR = C4.traiettoria_cala3(FPS)
        elif FINE == 'cala2':
            TR = C4.traiettoria_cala2(FPS)
        elif FINE == 'cala':
            TR = C4.traiettoria_cala(FPS)
        else:
            TR = C4.traiettoria(20.0, FPS, palazzo=True) if FINE_PALAZZO else C4.traiettoria(DUR, FPS)
    return TR


def traccia_base():
    """traiettoria completa a 20 s: serve solo a disporre città e campagna come nei fotogrammi già resi"""
    global TRB
    if TRB is None:
        TRB = traccia() if FINE in ('cala', 'cala2', 'cala3', 'cala4', 'cala7', 'cala8') else C4.traiettoria(20.0, FPS)
    return TRB


def track2d():
    p = traccia_base()['pos']
    return [tuple(q[:2]) for q in p[::6]]


def track_low():
    p = traccia_base()['pos']
    return [tuple(q[:2]) for q in p[::6] if q[2] < 260]


TRACK_LOW = None


def cam_free():
    """niente case istanziate lungo la linea di vista finale sulla Vucciria"""
    if FINE in ('cala', 'cala2', 'cala3', 'cala4', 'cala7', 'cala8'):
        return []
    p = traccia_base()['pos']
    out = [tuple(q[:2]) for q in p[-60::5]]
    a = np.array(p[-1][:2]); b = np.array([979.0, 108.0])
    for u in np.linspace(0.0, 0.8, 9):
        out.append(tuple(a + (b - a) * u))
    return out


CAM_FREE = []


def build_camera():
    tr = traccia()
    cd = bpy.data.cameras.new('camera'); cd.sensor_width = 36.0
    cd.clip_start = 0.5; cd.clip_end = 60000.0
    cd.dof.use_dof = False
    co = bpy.data.objects.new('camera', cd); bpy.context.scene.collection.objects.link(co)
    co.rotation_mode = 'QUATERNION'
    up = Vector((0, 0, 1))
    prev = None
    for f in range(tr['nf']):
        fw = Vector(tr['fw'][f]); p = Vector(tr['pos'][f])
        rt = fw.cross(up).normalized(); u = rt.cross(fw).normalized()
        r = tr['roll'][f]
        u2 = u * math.cos(r) - rt * math.sin(r); r2 = fw.cross(u2).normalized()
        Mx = Matrix((r2, u2, -fw)).transposed().to_4x4(); Mx.translation = p
        q = Mx.to_quaternion()
        if prev is not None and prev.dot(q) < 0:
            q = -q
        prev = q
        co.location = p; co.rotation_quaternion = q
        co.keyframe_insert('location', frame=f); co.keyframe_insert('rotation_quaternion', frame=f)
        cd.lens = float(tr['lens'][f]); cd.keyframe_insert('lens', frame=f)
    for ad in (co.animation_data, cd.animation_data):
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    bpy.context.scene.camera = co
    sp = tr['speed']
    for f in range(0, tr['nf'], 30):
        print('CAM t=%5.1f pos=(%6.0f %6.0f %4.0f) v=%4.0f lens=%4.1f' % (f / FPS, *tr['pos'][f], sp[f], tr['lens'][f]), flush=True)
    print('CAM fotogrammi %d, durata %.2f s' % (tr['nf'], tr['nf'] / FPS), flush=True)
    return co


def quota_camera():
    """distanza minima della camera dal suolo e dagli oggetti sottostanti"""
    tr = traccia()
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene
    worst = []
    for f in range(0, tr['nf'], 10):
        p = Vector(tr['pos'][f])
        hit, loc, nor, idx, ob, mx = sc.ray_cast(dg, p, Vector((0, 0, -1)))
        h = (p - loc).length if hit else 999
        worst.append((h, f, ob.name if hit else '-'))
    worst.sort()
    print('CAM quota minima sopra il suolo: ' + ', '.join('%.0f m (f%d %s)' % w for w in worst[:5]), flush=True)


def build_pano_cam():
    cd = bpy.data.cameras.new('cam_pano'); cd.lens = 22.0; cd.sensor_width = 36.0; cd.clip_start = 2.0; cd.clip_end = 60000.0
    co = bpy.data.objects.new('cam_pano', cd); bpy.context.scene.collection.objects.link(co)
    p = Vector((2500.0, -1500.0, 720.0)); t = Vector((400.0, 700.0, 0.0))
    co.location = p; co.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    return co


def build():
    global RIVER
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS; sc.frame_start = 0; sc.frame_end = NF - 1
    RIVER = river_pts()
    cielo()
    global HWS
    _, HWS = terreno(); print('terreno %.1fs' % (time.time() - t0), flush=True)
    proto_groups(); print('prototipi %.1fs' % (time.time() - t0), flush=True)
    global TRACK_LOW
    global CAM_FREE
    tr = track2d(); TRACK_LOW = track_low(); CAM_FREE = cam_free()
    monumenti(); print('monumenti %.1fs' % (time.time() - t0), flush=True)
    citta(tr); print('città %.1fs' % (time.time() - t0), flush=True)
    mercato(); navi(); giardini_mulini(HWS)
    conca_doro(tr); print("conca d'oro %.1fs" % (time.time() - t0), flush=True)
    build_camera(); build_pano_cam()
    quota_camera()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'palermo4.blend'), compress=False)
    nm = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH' and not any(c.name.startswith(('prototipi', 'g_')) for c in o.users_collection))
    print('SALVATO palermo4.blend: oggetti %d, poligoni (senza istanze) %d, %.1fs' % (len(bpy.data.objects), nm, time.time() - t0), flush=True)


def setup(w=1280, h=720, samples=12, rt=False):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'BLENDER_EEVEE_NEXT'
    r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = int(os.environ.get('PA_PCT', '100'))
    r.film_transparent = False; r.use_motion_blur = os.environ.get('PA_MBLUR', '1') == '1'     # 30/11: volo veloce, scia di movimento contro gli scatti
    r.motion_blur_shutter = float(os.environ.get('PA_SHUTTER', '0.5'))
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.compression = 30
    r.use_overwrite = False; r.use_placeholder = True
    ee = sc.eevee
    ee.taa_render_samples = int(os.environ.get('PA_SAMPLES', str(samples)))
    for k, v in (('use_shadows', True), ('use_raytracing', rt), ('shadow_ray_count', 1), ('shadow_step_count', 4),
                 ('use_gtao', True), ('gtao_distance', 0.8), ('shadow_resolution_scale', float(os.environ.get('PA_SHRES', '0.75'))),
                 ('fast_gi_method', 'GLOBAL_ILLUMINATION'), ('bokeh_max_size', 24.0), ('use_bokeh_jittered', False)):
        try:
            setattr(ee, k, v)
        except Exception as ex:
            print('eevee: niente', k, ex)
    if rt:
        try:
            ee.ray_tracing_method = 'SCREEN'
            ee.ray_tracing_options.resolution_scale = '2'
        except Exception as ex:
            print('eevee rt:', ex)
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    vs.exposure = float(os.environ.get('PA_EXPO', '0.0'))
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    sc.use_nodes = True
    nt = sc.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    rl = nt.nodes.new('CompositorNodeRLayers'); co = nt.nodes.new('CompositorNodeComposite')
    lt = nt.nodes.new('CompositorNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.9999
    nt.links.new(rl.outputs['Mist'], lt.inputs[0])
    mm = nt.nodes.new('CompositorNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = float(os.environ.get('PA_FOG', '0.16' if FINE == 'cala8' else '0.38'))
    nt.links.new(rl.outputs['Mist'], mm.inputs[0])
    m2 = nt.nodes.new('CompositorNodeMath'); m2.operation = 'MULTIPLY'
    nt.links.new(mm.outputs[0], m2.inputs[0]); nt.links.new(lt.outputs[0], m2.inputs[1])
    mx = nt.nodes.new('CompositorNodeMixRGB')
    nt.links.new(m2.outputs[0], mx.inputs[0]); nt.links.new(rl.outputs['Image'], mx.inputs[1])
    mx.inputs[2].default_value = (0.58, 0.72, 0.95, 1) if FINE == 'cala8' else (0.70, 0.79, 0.92, 1)      # foschia azzurra
    nt.links.new(mx.outputs[0], co.inputs['Image'])


def render_pano(path):
    setup(1600, 450, 32, rt=True)
    sc = bpy.context.scene
    sc.render.use_overwrite = True; sc.render.use_placeholder = False
    sc.camera = bpy.data.objects['cam_pano']
    set_sun(-115, 32)
    sc.render.filepath = path
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print('RESO panorama in %.1fs' % (time.time() - t1), flush=True)


def render(out, a=0, b=NF - 1, frames=None):
    sc = bpy.context.scene
    try:
        bpy.context.preferences.system.memory_cache_limit = 512
    except Exception:
        pass
    setup(1280, 720, 10, rt=os.environ.get('PA_RT', '0') == '1')
    sc.camera = bpy.data.objects['camera']
    set_sun(*SUN_VOLO)
    # 2/12 (piano 10): prove di costo della resa, volume d'aria spento a richiesta
    if os.environ.get('PA_NOARIA') == '1' and 'aria_cattedrale' in bpy.data.objects:
        bpy.data.objects['aria_cattedrale'].hide_render = True
    print('IMPOSTAZIONI', sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage, 'campioni',
          sc.eevee.taa_render_samples, 'fps', sc.render.fps, 'sfocatura', sc.render.use_motion_blur, sc.render.motion_blur_shutter, flush=True)
    os.makedirs(out, exist_ok=True)
    import sys as _sl; _sl.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # 10/12: luce e materiali (PR_LUCE o luce_attiva.txt)
    import luce_materiali; luce_materiali.migliora(bpy.context.scene, lambda *a: print('RESO IMPOSTAZIONI', *a, flush=True))
    t0 = time.time()
    if frames:
        for f in frames:
            p = os.path.join(out, 'f_%04d.png' % f)
            if os.path.exists(p) and os.path.getsize(p) > 0:
                continue
            sc.frame_set(f); sc.render.filepath = p
            t1 = time.time()
            bpy.ops.render.render(write_still=True)
            print('RESO f%d in %.1fs' % (f, time.time() - t1), flush=True)
    else:
        sc.render.filepath = os.path.join(out, 'f_####')
        sc.frame_start = a; sc.frame_end = b
        bpy.ops.render.render(animation=True)
    print('RESI in %.1fs' % (time.time() - t0), flush=True)


if __name__ == '__main__':
    if '--build' in argv:
        build()
    elif '--pano' in argv:
        render_pano(argv[argv.index('--pano') + 1])
    elif '--frames' in argv or '--render' in argv:
        out = argv[argv.index('--out') + 1]
        if '--frames' in argv:
            render(out, frames=[int(x) for x in argv[argv.index('--frames') + 1].split(',')])
        else:
            i = argv.index('--render')
            render(out, int(argv[i + 1]), int(argv[i + 2]))
