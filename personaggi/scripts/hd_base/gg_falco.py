# -*- coding: utf-8 -*-
"""
Falco da caccia sul pugno del falconiere (lotto C, 24/11).
Costruito con il modificatore Skin (come i palchi e le corna di gg_fauna): corpo eretto da posatoio, ali chiuse lungo i fianchi,
coda, zampe gialle, becco adunco.  Il falco porta il cappuccio di cuoio: Federico II nel De arte venandi cum avibus ne descrive
l'uso e lo dice appreso dai falconieri arabi (desc.js, tecnologia «cappuccio»).  Manto da falco pellegrino: dorso e ali grigio
ardesia, petto chiaro.
Riferimento: sistema del falco con Z in alto, Y in avanti, origine fra gli artigli; si lega come parte rigida al giunto della mano.
"""
import math
from mathutils import Matrix, Euler, Vector
import gg_units as U

R_ = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
T_ = Matrix.Translation
S = 1.15     # scala complessiva: falco posato alto ~0,19 BU (circa 38 cm)


def _pts(lst):
    return [(Vector(p) * S, (r[0] * S, r[1] * S)) for p, r in lst]


def build():
    import gg_fauna as GF
    cream = U.flat_mat('falco_petto', (0.40, 0.33, 0.23), 0.85)
    slate = U.flat_mat('falco_dorso', (0.07, 0.075, 0.085), 0.75)
    yel = U.flat_mat('falco_zampe', (0.80, 0.62, 0.12), 0.55)
    hood = U.flat_mat('falco_cappuccio', (0.30, 0.15, 0.06), 0.55)
    dark = U.flat_mat('falco_becco', (0.05, 0.05, 0.06), 0.35)
    obs = []
    # corpo: coda -> sottocoda -> ventre -> petto -> collo -> testa
    body = _pts([((0, -0.035, 0.035), (0.020, 0.020)), ((0, -0.012, 0.062), (0.034, 0.030)), ((0, 0.004, 0.095), (0.036, 0.032)),
                 ((0, 0.010, 0.125), (0.026, 0.024)), ((0, 0.012, 0.150), (0.024, 0.024))])
    obs.append(GF.skin_obj('falco_corpo', body, [(0, 1), (1, 2), (2, 3), (3, 4)], cream))
    # coda (piatta, scura)
    tail = _pts([((0, -0.035, 0.035), (0.016, 0.006)), ((0, -0.062, -0.012), (0.020, 0.005)), ((0, -0.078, -0.040), (0.018, 0.004))])
    obs.append(GF.skin_obj('falco_coda', tail, [(0, 1), (1, 2)], slate))
    # ali chiuse e dorso
    for sx in (-1, 1):
        w = _pts([((sx * 0.028, 0.002, 0.118), (0.013, 0.026)), ((sx * 0.036, -0.020, 0.075), (0.012, 0.030)),
                  ((sx * 0.024, -0.050, 0.020), (0.006, 0.016)), ((sx * 0.012, -0.066, -0.012), (0.004, 0.008))])
        obs.append(GF.skin_obj('falco_ala', w, [(0, 1), (1, 2), (2, 3)], slate))
        leg = _pts([((sx * 0.012, 0.0, 0.040), (0.008, 0.008)), ((sx * 0.012, 0.004, 0.006), (0.005, 0.005)), ((sx * 0.012, 0.018, 0.0), (0.003, 0.003))])
        obs.append(GF.skin_obj('falco_zampa', leg, [(0, 1), (1, 2)], yel))
    back = _pts([((0, -0.008, 0.128), (0.024, 0.016)), ((0, -0.026, 0.080), (0.030, 0.018)), ((0, -0.034, 0.045), (0.020, 0.012))])
    obs.append(GF.skin_obj('falco_dorso', back, [(0, 1), (1, 2)], slate))
    # becco adunco (sporge dal cappuccio)
    beak = _pts([((0, 0.030, 0.150), (0.008, 0.008)), ((0, 0.042, 0.146), (0.005, 0.005)), ((0, 0.046, 0.136), (0.002, 0.002))])
    obs.append(GF.skin_obj('falco_becco', beak, [(0, 1), (1, 2)], dark))
    # cappuccio di cuoio con il pennacchietto
    hd = _pts([((0, 0.008, 0.150), (0.028, 0.028)), ((0, 0.016, 0.168), (0.020, 0.020)), ((0, 0.014, 0.184), (0.005, 0.005)),
               ((0, 0.010, 0.198), (0.006, 0.003))])
    obs.append(GF.skin_obj('falco_cappuccio', hd, [(0, 1), (1, 2), (2, 3)], hood))
    return obs


def add_falcon(fig, joint):
    """lega il falco al giunto (mano sinistra) della figura: posato sul pugno, rivolto in avanti"""
    # nel sistema canonico della mano il dito punta lungo -Z e il dorso della mano guarda +Y; il falco sta "sopra" il pugno
    local = T_((0.0, 0.032, -0.055)) @ R_(-90 + 35, 0, 0)
    for ob in build():
        fig.parts.append(U.Part(ob, joint, local))
