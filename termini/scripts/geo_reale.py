# -*- coding: utf-8 -*-
"""
Geografia REALE di Termini (piano 10, 28/11/2026), solo numpy. Origine: ruderi del castello (OpenStreetMap, 37,98866 N;
13,69782 E), x verso est e y verso nord in metri. Fonti: OpenStreetMap (Overpass, 28/11/2026) per chiese, porte, mura,
acquedotto Cornelio, costa e porto; DEM Copernicus GLO-30 (30 m, ESA/Airbus) per il terreno, con stima del suolo nudo nella
zona urbanizzata (apertura morfologica). La riva medievale a est è una stima (C): il porto moderno, i moli e i terrapieni
non esistevano nel Duecento, e la riva si pone sul bordo interno del bacino portuale attuale.
"""
import math, os
import numpy as np

LA0, LO0 = 37.98866, 13.69782
KX = 111320 * math.cos(math.radians(LA0)); KY = 110990.0


def xy(la, lo):
    return ((lo - LO0) * KX, (la - LA0) * KY)


SANCAL = (*xy(37.9442941, 13.7336888), 1328.6)          # OSM, picco «Monte San Calogero»
CASTELLO = (0.0, 0.0)
CHIESE = {  # OSM; nel Duecento: Matrice (sito del Duomo), S. Caterina, Annunziata e Misericordia (presenza nel 1290: C)
    'Matrice (S. Nicola)': xy(37.98737, 13.69724), "S. Caterina d'Alessandria": xy(37.98824, 13.69473),
    'Annunziata': xy(37.98682, 13.69869), 'Misericordia': xy(37.98652, 13.69553)}
ANFI = xy(37.98722, 13.69362)
PORTA_PALERMO = xy(37.98701, 13.69244)
PORTA_CARICATO = xy(37.98183, 13.70139)
AQ_A, AQ_B = (-572.0, -1100.0), (-491.0, -918.0)         # resti delle arcate urbane (OSM, relazione 19544431)
APPRODO = (765.0, -700.0)                                # riva del caricatore (C)
# riva medievale (C): costa OSM a nord del castello, bordo interno del porto attuale a est, costa OSM a sud-est
COSTA = [(-1670, 470), (-1530, 430), (-1321, 448), (-1145, 491), (-887, 499), (-799, 472), (-716, 447), (-630, 466), (-535, 399),
         (-453, 333), (-269, 252), (-47, 208), (104, 200), (228, 219), (359, 230), (445, 234), (573, 232), (650, 215), (715, 130),
         (748, -40), (758, -300), (760, -620), (790, -880), (870, -985), (980, -1095), (1110, -1170), (1300, -1225), (1500, -1235),
         (1800, -1370)]
# mura medievali: tratti OSM (ovest e sud) e chiusura stimata lungo il ciglio del pianoro e la riva (C)
MURA = [[(-268, 0), (-307, 90), (-336, 105), (-336, 62), (-439, 21), (-464, 11), (-471, -116), (-475, -205)],
        [(-414, -589), (-383, -662), (-361, -712)], [(-234, -741), (-165, -721)], [(-105, -762), (72, -846), (191, -843)],
        [(191, -843), (420, -800), (640, -720)], [(-475, -205), (-450, -400), (-414, -589)], [(-268, 0), (-120, 120), (40, 110)]]

_D = {}


def _carica():
    if not _D:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dem_cop30_locale.npz')
        d = np.load(p); _D.update({k: d[k] for k in ('x', 'y', 'z', 'xc', 'yc', 'zc', 'xm', 'ym', 'zm') if k in d})


def _bil(z, x, y, X, Y):
    fi = (Y - y[0]) / (y[1] - y[0]); fj = (X - x[0]) / (x[1] - x[0])
    ins = (fi >= 0) & (fi <= len(y) - 1) & (fj >= 0) & (fj <= len(x) - 1)
    i0 = np.clip(np.floor(fi).astype(int), 0, len(y) - 2); j0 = np.clip(np.floor(fj).astype(int), 0, len(x) - 2)
    ti = np.clip(fi - i0, 0, 1); tj = np.clip(fj - j0, 0, 1)
    return (z[i0, j0] * (1 - ti) * (1 - tj) + z[i0, j0 + 1] * (1 - ti) * tj + z[i0 + 1, j0] * ti * (1 - tj) + z[i0 + 1, j0 + 1] * ti * tj), ins


def in_poly(X, Y, poly):
    X = np.asarray(X, float); Y = np.asarray(Y, float); c = np.zeros(X.shape, bool); n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        m = (y1 > Y) != (y2 > Y)
        c ^= m & (X < (x2 - x1) * (Y - y1) / np.where(y2 == y1, 1e-9, y2 - y1) + x1)
    return c


_MARE_EST = [(650, 215), (715, 130), (748, -40), (758, -300), (760, -620), (790, -880), (870, -985), (980, -1095), (1110, -1170),
             (1300, -1225), (1500, -1235), (1800, -1370), (1800, 600), (650, 600)]


def quota(X, Y):
    """terreno reale: griglia a 10 m vicino alla città, a 120 m fino a 60 km; a est della riva medievale (porto moderno) mare"""
    _carica()
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    Zf, inf = _bil(_D['z'], _D['x'], _D['y'], X, Y)
    Zc, _ = _bil(_D['zc'], _D['xc'], _D['yc'], X, Y)
    Z = Zc
    if 'zm' in _D:                                                            # massiccio del San Calogero a 30 m, vetta IGM 1326 m
        Zm, inm = _bil(_D['zm'], _D['xm'], _D['ym'], X, Y); Z = np.where(inm, Zm, Z)
    Z = np.where(inf, Zf, Z)
    Z = np.where(in_poly(X, Y, _MARE_EST) & (Z < 12.0), -1.5, Z)        # moli e terrapieni del porto moderno: mare
    return np.where(Z > 0.6, Z, np.minimum(Z, -1.5))
