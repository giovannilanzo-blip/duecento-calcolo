# -*- coding: utf-8 -*-
"""
Geografia di Termini (1282-1295) per la tavola del volo d'uccello: SOLO numpy (usabile anche fuori da Blender).
Assi: x = est, y = nord, metri; origine sulla cima della rupe del castello (oggi Belvedere).
Distanze e quote VERE per quanto stimabile da carta (nessun elemento avvicinato). Stime dichiarate:
  rupe del castello 105 m (C, fonti: 100-110 m); pianoro della città alta 72-80 m (C);
  Monte San Calogero 1326 m, cima a circa 5,5 km a sud e 1,6 km a ovest del castello (A per la quota, B per la posizione);
  ponte dell'acquedotto Cornelio sul Barratina (contrada Figurella) a circa 1,8 km a sud-ovest del castello (C, da verificare su carta);
  foce del San Leonardo circa 2,7 km a ovest; Trabia circa 4,7 km a ovest-nord-ovest; tonnara di Colobra al largo fra le due;
  foce del Torto circa 6,7 km a est-sud-est; foce dell'Imera settentrionale (Buonfornello, Himera) circa 10,5 km a est.
"""
import math
import numpy as np

# ------------------------------------------------------------------ linea di costa (terra a sud/ovest della polilinea)
COAST = [(-30000, 30000), (-16000, 15000), (-12000, 9000), (-7500, 3600), (-5600, 2300), (-4500, 1750), (-3600, 1250),
         (-2700, 640), (-1900, 430), (-1200, 360), (-700, 310), (-380, 270), (-180, 215), (-60, 150), (20, 95), (62, 40),
         (80, -40), (92, -140), (112, -260), (150, -380), (225, -500), (340, -610), (520, -730), (800, -880), (1250, -1060),
         (2200, -1350), (3500, -1650), (5000, -1960), (6700, -2150), (8200, -2060), (10500, -1720), (13500, -1000),
         (18000, 1500), (24000, 6000), (40000, 12000)]
LAND = COAST + [(40000, -40000), (-30000, -40000)]

# città alta: ciglio del pianoro (tracciato ricostruito delle mura medievali sul pianoro, C)
PLAT = [(-30, 70), (28, 34), (44, -40), (6, -130), (-60, -215), (-150, -300), (-255, -365), (-375, -360), (-470, -270),
        (-480, -130), (-410, 0), (-290, 90), (-150, 130)]
PLAT_C = (-215.0, -125.0)
# larghezza della scarpata per direzione (gradi matematici dal centro del pianoro): falesia sul mare, pendio verso l'interno
SCARP = [(0, 55), (45, 22), (90, 34), (135, 70), (180, 120), (225, 230), (270, 150), (315, 85), (360, 55)]

CASTLE = (0.0, 0.0)
SANGIACOMO = (-8.0, -215.0)          # a mezza costa fra il piano della Matrice e il piano dei Bagni (C)
SAN_GIACOMO_Z = 40.0
SACCARI = (-95.0, -330.0)
ANFI = (-330.0, -205.0)              # piano di San Giovanni (C per la posizione esatta)
CHIESE_DUOMO = [(-205.0, -95.0), (-160.0, -140.0)]   # Santa Maria la Nuova e San Paolo (C)
BAGNI = [(58.0, -255.0), (75.0, -273.0)]
PONTE = (-1290.0, -1270.0)           # centro del ponte dell'acquedotto sul Barratina
PONTE_ANG = -18.0                    # direzione dell'asse del ponte (gradi matematici): da ONO a ESE, attraverso la valle
SANCAL = (3210.0, -4890.0, 1326.0)      # 28/11: cima reale dal DEM Copernicus GLO-30 (37,9443 N; 13,7340 E), a sud-sud-est del castello
SANCAL_VECCHIO = (-1600.0, -5500.0, 1326.0)
TONNARA = (-3650.0, 1700.0)

# corsi d'acqua: (polilinea dalla foce verso monte, larghezza dell'alveo, profondità)
RIVERS = {
    'barratina': ([(-760, 330), (-900, -150), (-1080, -700), (-1290, -1270), (-1480, -1900), (-1650, -2700), (-1750, -3400)], 22.0, 75.0, 0.019),
    'san_leonardo': ([(-2700, 640), (-2850, -400), (-3200, -1600), (-3900, -3600), (-4500, -6000), (-5200, -9000)], 110.0, 115.0, 0.006),
    'torto': ([(6700, -2150), (6550, -3000), (6200, -4300), (5800, -6000), (5400, -8000), (5200, -11000)], 120.0, 120.0, 0.0045),
    'imera': ([(10500, -1720), (10550, -2800), (10900, -4500), (11400, -6500), (11900, -9000), (12200, -12000)], 260.0, 110.0, 0.004),
}


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def seg_dist(X, Y, pts):
    d = np.full(np.shape(X), 1e12)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        d = np.minimum(d, np.hypot(X - ax - t * vx, Y - ay - t * vy))
    return d


def seg_param(X, Y, pts):
    """distanza dalla polilinea e ascissa curvilinea del punto più vicino (dalla foce)"""
    d = np.full(np.shape(X), 1e12); s = np.zeros(np.shape(X)); acc = 0.0
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay; L = math.hypot(vx, vy)
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        dd = np.hypot(X - ax - t * vx, Y - ay - t * vy)
        m = dd < d
        d = np.where(m, dd, d); s = np.where(m, acc + t * L, s)
        acc += L
    return d, s


def in_poly(x, y, poly):
    x = np.asarray(x, float); y = np.asarray(y, float)
    inside = np.zeros(x.shape, bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1)
        inside ^= c
    return inside


def signed_coast(X, Y):
    """distanza dalla costa: positiva in terra, negativa in mare"""
    d = seg_dist(X, Y, COAST)
    return np.where(in_poly(X, Y, LAND), d, -d)


def signed_plat(X, Y):
    d = seg_dist(X, Y, PLAT + [PLAT[0]])
    return np.where(in_poly(X, Y, PLAT), d, -d)


def scarp_w(X, Y):
    a = (np.degrees(np.arctan2(Y - PLAT_C[1], X - PLAT_C[0])) + 360.0) % 360.0
    angs = np.array([s[0] for s in SCARP], float); ws = np.array([s[1] for s in SCARP], float)
    return np.interp(a, angs, ws)


# 28/11: rupe del castello a 83 m (DEM Copernicus: punta del pianoro 80-86 m, pianoro 72-80 m); prima era a 104 m
RUPE_Z = 83.0
# piazzole spianate: (x, y, raggio, quota)
PADS = [(CASTLE[0], CASTLE[1], 42.0, RUPE_Z), (SANGIACOMO[0], SANGIACOMO[1], 26.0, SAN_GIACOMO_Z),
        (ANFI[0], ANFI[1], 58.0, 77.0), (BAGNI[0][0], BAGNI[0][1], 16.0, 3.2), (BAGNI[1][0], BAGNI[1][1], 18.0, 3.0),
        (-185.0, -118.0, 45.0, 80.0)]


def noise2(X, Y, s, seed=0.0):
    return (np.sin(X / s + 1.3 + seed) * np.sin(Y / (s * 1.31) - 0.7 + seed) + 0.5 * np.sin(X / (s * 0.47) - Y / (s * 0.61) + 2.1 + seed)
            + 0.25 * np.sin(X / (s * 0.21) + Y / (s * 0.17) + seed)) / 1.75


def quota(X, Y, rivers=True):
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    dc = signed_coast(X, Y)
    land = dc > 0
    # pianura costiera e colline argillose dell'interno
    base = 2.6 + 55.0 * (1 - np.exp(-np.maximum(dc, 0) / 1400.0)) + 0.028 * np.maximum(dc - 1200, 0)
    hills = (22 * noise2(X, Y, 420.0) + 14 * noise2(X, Y, 170.0, 3.0)) * smooth(150, 1400, dc)
    hills += 70 * smooth(2000, 5000, dc) * (0.5 + 0.5 * noise2(X, Y, 900.0, 1.7))
    # Monte San Calogero: massiccio calcareo allungato est-ovest, versanti ripidi e rocciosi
    mx, my, mh = SANCAL
    r = np.hypot((X - mx) / 1.55, (Y - my) / 1.0)
    mont = (mh - 150 + MONTE_AGG) * np.clip(1 - r / 3600.0, 0, 1) ** 1.35
    mont *= 0.92 + 0.08 * noise2(X, Y, 700.0, 5.0)          # volo 2: modulazione larga (con 160 m il crinale mostrava onde regolari)
    mont += 90 * np.clip(1 - r / 5200.0, 0, 1) * (0.5 + 0.5 * noise2(X, Y, 300.0, 2.2))
    Z = base + hills + mont
    # sella fra la città e il Barratina un po' più bassa (le colline basse non coprono l'acquedotto)
    Z -= 18 * np.exp(-(((X + 700) / 500) ** 2 + ((Y + 700) / 420) ** 2))
    # promontorio: pianoro della città alta e rupe del castello
    sp = signed_plat(X, Y)
    sp = sp + (9.0 * noise2(X, Y, 23.0, 1.1) + 4.0 * noise2(X, Y, 7.0, 2.3)) * smooth(-90, -5, -np.abs(sp + 20))   # ciglio irregolare
    W = scarp_w(X, Y)
    plat = 74.0 + 0.012 * np.maximum(sp, 0) + 3.0 * smooth(-250, 0, -np.hypot(X + 300, Y + 260)) * 0
    plat = plat + 6.0 * noise2(X, Y, 90.0, 4.0) * smooth(0, 60, sp) * 0.5
    S = smooth(-W, 0.0, sp)
    S = S ** 0.8
    # pareti calcaree a gradoni: cenge quasi piane e salti ripidi dove la scarpata è stretta (falesia sul mare)
    q = S * 5.0 + 0.6 * noise2(X, Y, 31.0, 0.4)
    Sq = np.clip((np.floor(q) + smooth(0.45, 0.95, q - np.floor(q))) / 5.0, 0, 1)
    cliff = 1 - smooth(60.0, 110.0, W)
    S2 = S * (1 - cliff * 0.85) + Sq * cliff * 0.85
    S2 = np.where(S <= 0.0, 0.0, np.where(S >= 1.0, 1.0, S2))
    Z = Z * (1 - S2) + plat * S2
    Z = Z + 2.2 * noise2(X, Y, 3.7, 0.9) * (4 * S * (1 - S)) * cliff
    rupe = (RUPE_Z - 76.0) * np.exp(-((X - CASTLE[0]) ** 2 + (Y - CASTLE[1]) ** 2) / (2 * 38.0 ** 2))
    Z = Z + rupe * smooth(-25, 10, sp)
    # piazzole
    for i, (px, py, pr, pz) in enumerate(PADS):
        w = 1 - smooth(pr, pr + (12 if i == 0 else 9), np.hypot(X - px, Y - py))
        Z = Z * (1 - w) + (np.minimum(Z, pz) if i == 1 else pz) * w      # San Giacomo: solo sbancamento, il resto è terrazza murata
    # fiumi: alveo inciso con fondo che scende verso la foce
    if rivers:
        for k, (pts, wd, vw, sl) in RIVERS.items():
            d, s = seg_param(X, Y, pts)
            bed = 0.4 + sl * s
            valley = 1 - smooth(wd * 0.5, wd * 0.5 + vw, d)
            ch = 1 - smooth(wd * 0.35, wd * 0.55, d)
            bed = np.maximum(bed, Z - (40.0 if k == 'barratina' else 14.0))      # incisione limitata a monte
            Zv = np.minimum(Z, bed + (Z - bed) * (1 - valley) + 1.5 * valley)
            Z = np.where(land, Zv * (1 - ch) + bed * ch, Z)
    # tratto urbano dell'acquedotto (volo 2): spianata sotto le arcate e rampe dove il condotto rientra nel terreno
    Z = aq_spianata(X, Y, Z)
    # spiaggia e mare
    beach = smooth(0, 16, dc)
    Z = np.where(land, 0.6 + (Z - 0.6) * beach, np.maximum(0.3 + dc * 0.12, -1.5 + np.maximum(dc, -2500) * 0.012))
    # falesie del promontorio direttamente sul mare
    cliff = (1 - smooth(18, 70, np.hypot(X - 10, Y - 30))) * land
    Z = np.where(cliff > 0, np.maximum(Z, 0.6 + (Z - 0.6) * 1.0), Z)
    # 28/11: oltre 1,2-2 km dal castello il rilievo è quello reale (DEM Copernicus GLO-30, 30 m), con il raccordo graduale
    if DEM_REALE:
        Zd, inside = dem_quota(X, Y)
        w = smooth(DEM_R0, DEM_R1, np.hypot(X, Y)) * inside
        Zd = np.where(Zd > 0.8, Zd, np.minimum(Zd, -1.5))
        Z = Z * (1 - w) + Zd * w
    return Z


DEM_REALE = True
DEM_R0, DEM_R1 = 1200.0, 2000.0
_DEM = {}


def _bilineare(z, x, y, X, Y):
    fi = (Y - y[0]) / (y[1] - y[0]); fj = (X - x[0]) / (x[1] - x[0])
    inside = (fi >= 0) & (fi <= len(y) - 1) & (fj >= 0) & (fj <= len(x) - 1)
    i0 = np.clip(np.floor(fi).astype(int), 0, len(y) - 2); j0 = np.clip(np.floor(fj).astype(int), 0, len(x) - 2)
    ti = np.clip(fi - i0, 0, 1); tj = np.clip(fj - j0, 0, 1)
    Z = (z[i0, j0] * (1 - ti) * (1 - tj) + z[i0, j0 + 1] * (1 - ti) * tj + z[i0 + 1, j0] * ti * (1 - tj) + z[i0 + 1, j0 + 1] * ti * tj)
    return Z, inside


def dem_quota(X, Y):
    """quota del DEM Copernicus GLO-30 in coordinate della scena (origine sulla punta del castello, 37,9884 N; 13,6976 E):
    griglia fine a 30 m entro 9 km, griglia larga a 120 m (quattro tasselli N37-N38, E013-E014) fino a 60 km.
    Solo numpy (serve anche dentro Blender). Ritorna (quote, 1 dove il DEM c'è / 0 fuori)."""
    import os
    if not _DEM:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dem_cop30_locale.npz')
        d = np.load(p)
        _DEM.update({k: d[k] for k in ('x', 'y', 'z', 'xc', 'yc', 'zc') if k in d})
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    Zf, inf = _bilineare(_DEM['z'], _DEM['x'], _DEM['y'], X, Y)
    if 'zc' in _DEM:
        Zc, inc = _bilineare(_DEM['zc'], _DEM['xc'], _DEM['yc'], X, Y)
        # raccordo fra la griglia fine e la larga negli ultimi 600 m della fine
        bx = np.minimum(np.abs(X - _DEM['x'][0]), np.abs(_DEM['x'][-1] - X)); by = np.minimum(np.abs(Y - _DEM['y'][0]), np.abs(_DEM['y'][-1] - Y))
        wf = np.where(inf, np.clip(np.minimum(bx, by) / 600.0, 0, 1), 0.0)
        Z = Zf * wf + Zc * (1 - wf)
        return Z, (inf | inc).astype(float)
    return Zf, inf.astype(float)


MONTE_AGG = -42.0      # volo 2: con la modulazione larga la cima arriverebbe a 1368 m; con questa correzione raggiunge i 1326 m reali
AQ_A, AQ_B = (-700.0, -680.0), (-615.0, -565.0)     # asse del tratto urbano ad arcate (via Falcone e Borsellino)
AQ_SUOLO, AQ_MEZZA = 20.0, 40.0                     # quota della spianata e mezza lunghezza delle arcate


def aq_spianata(X, Y, Z):
    ux, uy = AQ_B[0] - AQ_A[0], AQ_B[1] - AQ_A[1]; L = math.hypot(ux, uy); ux /= L; uy /= L
    mx, my = (AQ_A[0] + AQ_B[0]) / 2, (AQ_A[1] + AQ_B[1]) / 2
    a = np.abs((X - mx) * ux + (Y - my) * uy); d = np.abs(-(X - mx) * uy + (Y - my) * ux)
    tgt = AQ_SUOLO + 7.0 * smooth(AQ_MEZZA, AQ_MEZZA + 18.0, a)
    w = (1 - smooth(14.0, 55.0, d)) * (1 - smooth(AQ_MEZZA + 30.0, AQ_MEZZA + 70.0, a))
    return Z * (1 - w) + tgt * w


def bed_z(name, s):
    return 0.4 + RIVERS[name][3] * s


def sightline(p0, p1, n=400):
    """profilo del terreno lungo la linea di vista p0 -> p1 (x, y, z): ritorna (distanze, quote terreno, quote raggio, margine minimo)"""
    t = np.linspace(0, 1, n)
    X = p0[0] + (p1[0] - p0[0]) * t; Y = p0[1] + (p1[1] - p0[1]) * t
    Zr = p0[2] + (p1[2] - p0[2]) * t
    Zt = quota(X, Y)
    D = np.hypot(X - p0[0], Y - p0[1])
    m = Zr[5:-5] - Zt[5:-5]
    return D, Zt, Zr, float(m.min())



# ------------------------------------------------------------------ GEOGRAFIA REALE (piano 13, 28/11/2026)
# Con TE_GEO=reale (predefinito) la scena usa geo_reale.py: terreno solo dal DEM (massiccio a 30 m, vetta IGM 1326 m),
# costa medievale, città, chiese, castello e acquedotto nelle posizioni di OpenStreetMap. TE_GEO=vecchio ripristina la
# geografia procedurale dei provini 1-5.
import os as _os
GEO_REALE = _os.environ.get('TE_GEO', 'reale') == 'reale'
if GEO_REALE:
    import geo_reale as _R
    _quota_procedurale = quota
    CASTLE = (0.0, 0.0)
    RUPE_Z = 80.7
    SANCAL = (_R.SANCAL[0], _R.SANCAL[1], 1326.0)
    TONNARA = (-3650.0, 1700.0)
    COAST = [p for p in COAST if p[0] < -1700] + [tuple(map(float, p)) for p in _R.COSTA] + [p for p in COAST if p[0] > 1900]
    LAND = COAST + [(40000, -40000), (-30000, -40000)]
    # città alta: ciglio del pianoro (isoipsa dei 58 m del DEM) chiuso a ovest dalle mura OSM e a sud dalla scarpata
    PLAT = [(-15, -233), (40, -175), (95, -114), (133, -35), (135, 50), (45, 79), (-51, 80), (-100, 11), (-160, -40), (-238, -5),
            (-285, 61), (-375, 55), (-473, 40), (-480, -200), (-475, -385), (-300, -420), (-98, -370), (-61, -300)]
    PLAT_C = (-230.0, -150.0)
    SANGIACOMO = tuple(_R.CHIESE['Annunziata'])              # il modello di chiesa con torre va sul sito dell'Annunziata
    SAN_GIACOMO_Z = 41.0
    SACCARI = (300.0, -560.0)                                # torre nella città bassa (C)
    ANFI = tuple(_R.ANFI)
    CHIESE_DUOMO = [tuple(_R.CHIESE['Matrice (S. Nicola)']), tuple(_R.CHIESE["S. Caterina d'Alessandria"])]
    BAGNI = [(420.0, -560.0), (437.0, -578.0)]               # terme presso la riva della città bassa (C)
    PADS = []
    PONTE = (-1112.0, -2031.0); PONTE_ANG = 19.1             # ponte della Figurella sul Barratina (OSM)
    AQ_A, AQ_B = tuple(_R.AQ_A), tuple(_R.AQ_B)              # arcate urbane (OSM), linea verso la città alta
    AQ_MEZZA = 40.0
    AQ_SUOLO = float(_R.quota(np.array([(AQ_A[0] + AQ_B[0]) / 2]), np.array([(AQ_A[1] + AQ_B[1]) / 2]))[0])
    RIVERS = {}

    def quota(X, Y, rivers=True):
        X = np.asarray(X, float); Y = np.asarray(Y, float)
        return aq_spianata(X, Y, _R.quota(X, Y))

if __name__ == '__main__':
    for nm, (x, y) in (('castello', CASTLE), ('S.Giacomo', SANGIACOMO), ('anfiteatro', ANFI), ('ponte', PONTE), ('bagni', BAGNI[0]),
                       ('San Calogero', SANCAL[:2]), ('pianoro', (-250, -150)), ('marina', (420, -640)), ('tonnara costa', (-3650, 1200))):
        print('%-14s quota %.1f  dist %.0f m' % (nm, float(quota(np.array([x]), np.array([y]))[0]), math.hypot(x, y)))
    for z in (150, 180, 220):
        D, Zt, Zr, m = sightline((0, 0, z), (PONTE[0], PONTE[1], float(quota(np.array([PONTE[0]]), np.array([PONTE[1]]))[0]) + 10))
        i = 5 + int(np.argmin(Zr[5:-5] - Zt[5:-5]))
        print('linea di vista da quota %d sopra il castello al ponte: margine minimo %.1f m a %.0f m (terreno %.0f), distanza %.0f m' % (z, m, D[i], Zt[i], D[-1]))
