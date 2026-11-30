# -*- coding: utf-8 -*-
"""
Termini 1282-1295: scena per la TAVOLA DA APPROVARE del volo d'uccello (solo riquadri fissi, niente animazione).
Geografia vera (geo.py): promontorio con la rupe del castello sul mare, città alta sul pianoro e città bassa sulla costa,
marina e rada senza molo, acquedotto Cornelio sul Barratina a 1,8 km, San Calogero, Torto, Imera, tonnara di Colobra.
Uso (sempre dentro conlucchetto.sh e guardia.sh):
  blender -b -t 4 --factory-startup -P termini.py -- --build
  blender -b -t 4 termini.blend -P termini.py -- --render <cartella ASSOLUTA> [--solo T1,T3] [--pct 100]
"""
import sys, os, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import geo as G
import termini_ed as T
import termini_v2 as V2          # volo 2 (27/11): acquedotto urbano, mulattiera, orti, figure, anfiteatro in rovina, scalo, mare
E, P, PA = T.E, T.P, T.PA
from edifici import srgb

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
BLEND = os.path.join(WORK, 'termini.blend')

LOWER = [(60, -75), (72, -150), (90, -262), (125, -380), (200, -500), (290, -575), (250, -590), (60, -540), (-120, -470),
         (-255, -365), (-150, -300), (-60, -215), (6, -130), (44, -40)]
# mura (verso antiorario: esterno a destra)
MURA_ALTA = [(-34, 62), (-150, 130), (-290, 90), (-410, 0), (-480, -130), (-470, -270), (-375, -360), (-255, -365)]
MURA_BASSA = [(-255, -365), (-120, -470), (60, -540), (250, -590), (305, -578)]
MURA_MARE = [(290, -575), (200, -500), (125, -380), (90, -262), (72, -150), (60, -75), (40, -30)]
# porte: (mura, ascissa)
STAIRS = [[(78, -300), (40, -270), (10, -252), (-15, -245), (-35, -232), (-55, -215), (-78, -195)],
          [(52, -118), (30, -104), (6, -92), (-18, -80), (-44, -70)],
          [(-40, -430), (-80, -400), (-118, -372), (-150, -350), (-190, -330)]]
ROADS = [[(-415, -320), (-560, -440), (-760, -640), (-980, -900), (-1150, -1160), (-1250, -1420), (-1400, -1800), (-1600, -2400)],
         [(70, -560), (300, -700), (650, -900), (1200, -1110), (2200, -1420), (3500, -1720), (5000, -2030), (6300, -2250), (7200, -2300), (9000, -2150), (10400, -1900)],
         [(-455, -60), (-650, 60), (-950, 170), (-1500, 230), (-2200, 380), (-2900, 700), (-3700, 1100), (-4600, 1550)]]
# volo 2: il condotto basso si ferma dove comincia il tratto urbano ad arcate (termini_v2); verso la porta prosegue interrato
AQ_APPROACH = [[(-1185, -1300), (-1050, -1150), (-900, -950), (-760, -760), (-693, -671)],
               [(-1395, -1235), (-1550, -1500), (-1750, -1900), (-2000, -2500), (-2250, -3100)]]
MARINA_B0 = (430.0, -670.0); NAVI = ((640, -560, 0.6), (980, -660, 2.4)); CITTA_BOX = (-500, 320, -620, 150); CITTA_C = (-200.0, -200.0, 0.0)
PIAZZA = (-185.0, -118.0); CHIESETTE = ((-300, -40), (-45, -180))
RUPE_EDGE = [(-290, 90), (-150, 130), (-30, 62), (28, 34), (44, -40), (6, -130), (-60, -215)]
SUOLO_BOX = (-500, 320, -620, 150)
if G.GEO_REALE:
    # 28/11 (piano 13): geografia reale da OpenStreetMap e DEM (geo_reale.py); chiusure verso il mare e porte minori stimate (C)
    LOWER = [(-268, 0), (-336, 105), (-439, 21), (-471, -116), (-475, -205), (-450, -400), (-414, -589), (-361, -712), (-234, -741),
             (-105, -762), (72, -846), (191, -843), (420, -800), (640, -720), (700, -450), (690, -150), (560, 120), (330, 190), (150, 170),
             (40, 110), (-120, 110)]
    MURA_ALTA = [(-20, 55), (-150, 70), (-268, 0), (-336, 100), (-439, 21), (-471, -116), (-475, -250), (-450, -400), (-414, -589)]
    MURA_BASSA = [(-414, -589), (-383, -662), (-361, -712), (-234, -741), (-165, -721), (-105, -762), (72, -846), (191, -843), (420, -800), (640, -720)]
    MURA_MARE = [(640, -720), (700, -450), (690, -150), (560, 120), (330, 190), (150, 170), (40, 110), (-20, 55)]
    STAIRS = [[(150, -260), (110, -240), (70, -215), (35, -195), (5, -180)],
              [(260, -470), (200, -440), (140, -405), (90, -370), (40, -330)],
              [(-60, -560), (-90, -500), (-110, -440), (-120, -400)]]
    ROADS = [[(-473, -183), (-700, -250), (-1000, -300), (-1500, -250), (-2200, -150), (-3000, 100)],
             [(72, -846), (400, -1000), (800, -1150), (1500, -1350), (2500, -1550), (3500, -1700), (5000, -2050), (6300, -2250)],
             [(-414, -589), (-470, -760), (-530, -900), (-640, -1240), (-800, -1500), (-950, -1800), (-1112, -2031)]]
    AQ_APPROACH = [[(-1112, -2031), (-950, -1760), (-780, -1480), (-640, -1250), (-560, -1070)],
                   [(-1112, -2031), (-1250, -2400), (-1400, -2800), (-1550, -3300)]]
    MARINA_B0 = (765.0, -700.0); NAVI = ((1050, -600, 0.6), (1150, -800, 2.4)); CITTA_BOX = (-500, 720, -870, 260); CITTA_C = (100.0, -350.0, 150.0)
    PIAZZA = (-85.0, -150.0); CHIESETTE = (tuple(T.G.CHIESE_REALI['Misericordia']) if hasattr(T, 'G') and hasattr(T.G, 'CHIESE_REALI') else (-201, -237), (300, -650))
    RUPE_EDGE = [(-473, 40), (-375, 55), (-285, 61), (-238, -5), (-160, -40), (-100, 11), (-51, 80), (45, 79), (135, 50), (133, -35), (95, -114), (40, -175)]
    SUOLO_BOX = (-500, 720, -870, 260)


def qz(x, y):
    return float(G.quota(np.array([x], float), np.array([y], float))[0])


def put(ob, x, y, z=0.0, rot=0.0):
    ob.location = (x, y, z); ob.rotation_euler = (0, 0, rot)
    return ob


def put_center(ob, cx, cy, z, rot, lx, ly):
    """posa un oggetto costruito con l'angolo in (0,0) in modo che il punto locale (lx, ly) cada in (cx, cy)"""
    c, s = math.cos(rot), math.sin(rot)
    return put(ob, cx - (lx * c - ly * s), cy - (lx * s + ly * c), z, rot)


# ------------------------------------------------------------------ terreno
def grid_mesh(name, x0, x1, y0, y1, step, mat, keep=None, zoff=0.0, zfun=None):
    xs = np.arange(x0, x1 + 1e-6, step); ys = np.arange(y0, y1 + 1e-6, step)
    X, Y = np.meshgrid(xs, ys)
    Zv = (zfun or G.quota)(X, Y) + zoff
    nx = len(xs)
    V = np.stack([X.ravel(), Y.ravel(), Zv.ravel()], 1).astype(np.float32)
    ii, jj = np.meshgrid(np.arange(nx - 1), np.arange(len(ys) - 1))
    a = (jj * nx + ii).ravel()
    F = np.stack([a, a + 1, a + nx + 1, a + nx], 1)
    if keep is not None:
        cx = (X[:-1, :-1] + step / 2).ravel(); cy = (Y[:-1, :-1] + step / 2).ravel()
        cz = ((Zv[:-1, :-1] + Zv[1:, 1:]) / 2).ravel()
        F = F[keep(cx, cy, cz)]
    used = np.unique(F)
    remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
    V = V[used]; F = remap[F]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel().astype(np.int32))
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', (np.arange(len(F)) * 4).astype(np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    if mat:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def m_campi():
    """campagna d'estate: appezzamenti (Voronoi deformato) di grano maturo, stoppie, vigne a filari, oliveti, orti,
    sommacco, pascolo secco; roccia calcarea sui pendii ripidi e sul San Calogero, macchia in quota, sabbia sulla riva"""
    B = E.NB('campi_te')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    geo = B.n('ShaderNodeNewGeometry')
    sn = B.n('ShaderNodeSeparateXYZ'); B.L.new(geo.outputs['Normal'], sn.inputs[0])
    dn = B.noise(obj, 0.005, 5, 0.62)
    dv = B.n('ShaderNodeVectorMath'); dv.operation = 'SCALE'; B.L.new(dn.outputs['Color'], dv.inputs[0]); dv.inputs['Scale'].default_value = 140.0
    pv = B.n('ShaderNodeVectorMath'); pv.operation = 'ADD'; B.L.new(obj, pv.inputs[0]); B.L.new(dv.outputs[0], pv.inputs[1])
    vo = B.n('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 0.0085; B.L.new(pv.outputs[0], vo.inputs['Vector'])
    rgb = B.n('ShaderNodeSeparateColor'); B.L.new(vo.outputs['Color'], rgb.inputs[0])
    r = rgb.outputs[0]; r2 = rgb.outputs[1]
    edge = B.n('ShaderNodeTexVoronoi'); edge.feature = 'DISTANCE_TO_EDGE'; edge.inputs['Scale'].default_value = 0.0085
    B.L.new(pv.outputs[0], edge.inputs['Vector'])
    n1 = B.noise(obj, 0.04, 5, 0.6); n2 = B.noise(obj, 0.6, 4, 0.6); n3 = B.noise(obj, 3.0, 3, 0.6)
    grano = B.mix(n1.outputs['Fac'], srgb((176, 146, 88)), srgb((196, 166, 104)))
    grano = B.mix(B.math('MULTIPLY', n3.outputs['Fac'], 0.5), grano, srgb((156, 126, 74)))
    stop = B.mix(n2.outputs['Fac'], srgb((172, 156, 118)), srgb((156, 140, 104)))
    # filari (vigne e orti): bande con direzione diversa a seconda dell'appezzamento
    wv = B.n('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.inputs['Scale'].default_value = 0.012
    wv.inputs['Distortion'].default_value = 0.0; wv.inputs['Detail'].default_value = 0.0
    rot = B.n('ShaderNodeVectorRotate'); rot.rotation_type = 'Z_AXIS'; B.L.new(obj, rot.inputs['Vector'])
    B.L.new(B.math('MULTIPLY', r2, 6.283), rot.inputs['Angle'])
    B.L.new(rot.outputs[0], wv.inputs['Vector'])
    rows = B.math('GREATER_THAN', wv.outputs['Fac'], 0.55)
    vigna = B.mix(rows, srgb((124, 104, 76)), srgb((70, 82, 42)))
    dots = B.n('ShaderNodeTexVoronoi'); dots.inputs['Scale'].default_value = 0.12; B.L.new(obj, dots.inputs['Vector'])
    dm = B.math('LESS_THAN', dots.outputs['Distance'], 0.32)
    olive = B.mix(dm, srgb((140, 124, 96)), srgb((88, 98, 68)))
    orti = B.mix(B.math('ADD', B.math('MULTIPLY', rows, 0.6), B.math('MULTIPLY', n2.outputs['Fac'], 0.4)), srgb((64, 86, 40)), srgb((98, 110, 56)))
    somm = B.mix(dm, srgb((134, 118, 88)), srgb((78, 80, 44)))
    pasc = B.mix(n2.outputs['Fac'], srgb((150, 136, 98)), srgb((130, 120, 86)))
    col = grano
    for th, c in ((0.42, stop), (0.55, vigna), (0.66, olive), (0.75, orti), (0.82, somm), (0.90, pasc)):
        col = B.mix(B.math('GREATER_THAN', r, th), col, c)
    # prode fra gli appezzamenti
    # variazione di tono per appezzamento e su grande scala (niente colori da mappa)
    col = B.mix(0.55, col, B.ramp(rgb.outputs[2], [(0.0, (0.84, 0.84, 0.82)), (1.0, (1.08, 1.06, 1.02))]), 'MULTIPLY')
    nbig = B.noise(obj, 0.0016, 4, 0.6)
    col = B.mix(0.5, col, B.ramp(nbig.outputs['Fac'], [(0.3, (0.86, 0.88, 0.84)), (0.7, (1.06, 1.04, 1.0))]), 'MULTIPLY')
    # prode erbose e siepi fra gli appezzamenti (spessore irregolare)
    eg = B.math('LESS_THAN', B.math('ADD', edge.outputs['Distance'], B.math('MULTIPLY', n2.outputs['Fac'], 0.025)), 0.035)
    col = B.mix(B.math('MULTIPLY', eg, 0.85), col, B.mix(n3.outputs['Fac'], srgb((70, 80, 44)), srgb((108, 104, 66))))
    # quota e pendenza: macchia, roccia calcarea
    n4 = B.noise(obj, 0.045, 6, 0.6); n5 = B.noise(obj, 0.09, 4, 0.6)
    hm = B.n('ShaderNodeMapRange'); B.L.new(sp.outputs['Z'], hm.inputs[0]); hm.inputs['From Min'].default_value = 260; hm.inputs['From Max'].default_value = 420
    sl = B.n('ShaderNodeMapRange'); B.L.new(sn.outputs['Z'], sl.inputs[0]); sl.inputs['From Min'].default_value = 0.86; sl.inputs['From Max'].default_value = 0.66
    mpz = B.n('ShaderNodeMapping'); mpz.inputs['Scale'].default_value = (0.08, 0.08, 1.6); B.L.new(obj, mpz.inputs['Vector'])
    stz = B.n('ShaderNodeTexNoise'); stz.inputs['Scale'].default_value = 0.35; stz.inputs['Detail'].default_value = 6; B.L.new(mpz.outputs['Vector'], stz.inputs['Vector'])
    rock = B.mix(n5.outputs['Fac'], srgb((188, 178, 158)), srgb((150, 140, 122)))
    rock = B.mix(B.math('MULTIPLY', stz.outputs['Fac'], 0.9), rock, srgb((122, 108, 88)))
    rock = B.mix(B.math('MULTIPLY', B.math('GREATER_THAN', n4.outputs['Fac'], 0.53), 0.55), rock, srgb((96, 102, 62)))
    macchia = B.mix(n4.outputs['Fac'], srgb((92, 96, 58)), srgb((122, 116, 74)))
    alto = B.mix(B.math('GREATER_THAN', B.math('ADD', n4.outputs['Fac'], B.math('MULTIPLY', sl.outputs[0], 0.5)), 0.62), macchia, rock)
    col = B.mix(hm.outputs[0], col, alto)
    col = B.mix(B.math('MULTIPLY', sl.outputs[0], B.math('GREATER_THAN', sp.outputs['Z'], 3.0)), col, rock)
    sand = B.math('MULTIPLY', B.math('LESS_THAN', sp.outputs['Z'], 1.15), B.math('GREATER_THAN', sp.outputs['Z'], -2.0))
    wet = B.math('LESS_THAN', B.math('ADD', sp.outputs['Z'], B.math('MULTIPLY', n3.outputs['Fac'], 0.25)), 0.62)
    ghia = B.math('GREATER_THAN', B.noise(obj, 1.6, 3, 0.6).outputs['Fac'], 0.56)
    sab = B.mix(ghia, srgb((158, 142, 112)), srgb((126, 118, 102)))
    sab = B.mix(wet, sab, srgb((96, 88, 74)))
    col = B.mix(sand, col, sab)
    B.bump(B.math('ADD', n3.outputs['Fac'], B.math('MULTIPLY', n5.outputs['Fac'], 0.5)), 0.35, 0.4)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((190, 160, 100)))


NEAR = (-960.0, 960.0, -1000.0, 220.0) if not G.GEO_REALE else (-1000.0, 900.0, -1450.0, 700.0)   # reale: dall'acquedotto al mare a nord
MID = (-7000.0, 14000.0, -9000.0, 5000.0)


def terreno():
    mat = m_campi()
    x0, x1, y0, y1 = NEAR
    grid_mesh('terreno_vicino', x0, x1, y0, y1, 3.0 if not G.GEO_REALE else 4.0, mat)
    def keep_mid(cx, cy, cz):
        return ~((cx > x0 + 35) & (cx < x1 - 35) & (cy > y0 + 35) & (cy < y1 - 35)) & (cz > -12)
    grid_mesh('terreno_medio', MID[0], MID[1], MID[2], MID[3], 30.0, mat, keep_mid, -0.35)
    fuori_mid = lambda cx, cy: ~((cx > MID[0] + 450) & (cx < MID[1] - 450) & (cy > MID[2] + 450) & (cy < MID[3] - 450))
    in_mad = lambda cx, cy: (cx > MAD_BOX[0]) & (cx < MAD_BOX[1]) & (cy > MAD_BOX[2]) & (cy < MAD_BOX[3])
    def keep_far(cx, cy, cz):
        return fuori_mid(cx, cy) & (cz > -30) & (~in_mad(cx, cy) if MAD else True)
    grid_mesh('terreno_lontano', -40000, 40000, -40000, 30000, 300.0, mat, keep_far, -2.5, zfun=quota_lontano)
    if MAD:     # 29/11: Madonie ed entroterra a sud-est dal DEM Copernicus a 30 m (maglia 90 m), per lo skyline reale dietro il San Calogero
        def keep_mad(cx, cy, cz):
            return fuori_mid(cx, cy) & (cz > -30)
        grid_mesh('terreno_madonie', MAD_BOX[0], MAD_BOX[1], MAD_BOX[2], MAD_BOX[3], 90.0, mat, keep_mad, -2.5, zfun=quota_madonie)
        print('Madonie: maglia a 90 m dal DEM a 30 m', flush=True)
    # mare
    K = E.Kit('mare'); K.box(-60000, -60000, -3.0, 60000, 60000, 0.0, 'mare'); K.to_object()
    # suolo della città in terra battuta (città alta e bassa)
    def keep_city(cx, cy, cz):
        return G.in_poly(cx, cy, G.PLAT) | G.in_poly(cx, cy, LOWER)
    grid_mesh('suolo_citta', SUOLO_BOX[0], SUOLO_BOX[1], SUOLO_BOX[2], SUOLO_BOX[3], 2.5, P.MAT('terra_batt'), keep_city, 0.05)


_MAD_P = os.path.join(WORK, 'dem_madonie60.npz')
MAD = os.path.exists(_MAD_P) and os.environ.get('TE_MADONIE', '1') == '1'
MAD_BOX = (8040.0, 49920.0, -35940.0, 1920.0)          # dentro la griglia di dem_madonie60.npz (2-50 km a est, da 36 km a sud a 2 km a nord)
if MAD:
    _MD = np.load(_MAD_P); _MX, _MY, _MZ = _MD['x'], _MD['y'], _MD['z']


def quota_madonie(X, Y):
    """DEM Copernicus 30 m ricampionato a 60 m (fai_madonie.py), interpolazione bilineare; in mare resta la quota della scena"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    fi = np.clip((Y - _MY[0]) / (_MY[1] - _MY[0]), 0, len(_MY) - 1.001); fj = np.clip((X - _MX[0]) / (_MX[1] - _MX[0]), 0, len(_MX) - 1.001)
    i0 = np.floor(fi).astype(int); j0 = np.floor(fj).astype(int); ti = fi - i0; tj = fj - j0
    Z = (_MZ[i0, j0] * (1 - ti) * (1 - tj) + _MZ[i0, j0 + 1] * (1 - ti) * tj + _MZ[i0 + 1, j0] * ti * (1 - tj) + _MZ[i0 + 1, j0 + 1] * ti * tj)
    return np.where(Z > 0.8, Z, quota_lontano(X, Y))


def quota_lontano(X, Y):
    """oltre la zona media: aggiunge le Madonie (sfondo a sud-est, fino a circa 1900 m) e i monti verso Palermo a ovest"""
    Z = G.quota(X, Y, rivers=False)
    mad = 1750 * np.exp(-(((X - 24000) / 9000) ** 2 + ((Y + 22000) / 7000) ** 2)) * (0.8 + 0.2 * G.noise2(X, Y, 1500.0))
    ovest = 900 * np.exp(-(((X + 22000) / 7000) ** 2 + ((Y + 9000) / 8000) ** 2)) * (0.8 + 0.2 * G.noise2(X, Y, 1200.0, 2.0))
    land = G.signed_coast(X, Y) > 0
    if getattr(G, 'DEM_REALE', False):          # 28/11: dove c'è il DEM reale le Madonie e i monti a ovest sono già veri
        _, ins = G.dem_quota(X, Y)
        return np.where(ins > 0, Z, np.where(land, Z + mad + ovest, Z))
    return np.where(land, Z + mad + ovest, Z)


def drape(name, pts, w, mat, dz=0.12, step=4.0, kcross=5, attr=False, zfix=None):
    """nastro adagiato sul terreno (strade, alvei, acqua)"""
    Pp = [Vector((p[0], p[1], 0)) for p in PA.densify(pts, step)]
    vs = []; ss = []
    for i, p in enumerate(Pp):
        d = (Pp[min(i + 1, len(Pp) - 1)] - Pp[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        for k in range(kcross):
            s = -1 + 2 * k / (kcross - 1)
            q = p + n * s * w / 2
            vs.append((q.x, q.y, 0.0)); ss.append(s)
    V = np.array(vs)
    if zfix is not None:
        Zs = np.repeat(np.array([zfix(i) for i in range(len(Pp))]), kcross)
    else:
        Zs = G.quota(V[:, 0], V[:, 1])
    V[:, 2] = Zs + dz
    fs = [(i * kcross + k, i * kcross + k + 1, (i + 1) * kcross + k + 1, (i + 1) * kcross + k) for i in range(len(Pp) - 1) for k in range(kcross - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], fs)
    if attr:
        a = me.attributes.new('s', 'FLOAT', 'POINT'); a.data.foreach_set('value', ss)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def fiumi_strade():
    for k, (pts, wd, vw, sl) in G.RIVERS.items():
        dens = PA.densify(pts, 6.0)
        acc = [0.0]
        for a, b in zip(dens[:-1], dens[1:]):
            acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        bz = lambda i: G.bed_z(k, acc[i])
        drape('alveo_' + k, dens, wd * 0.45, PA.PM('ghiaia'), 0.08, 6.0, 5)
        wq = {'barratina': 2.0, 'san_leonardo': 9.0, 'torto': 12.0, 'imera': 22.0}[k]
        drape('acqua_' + k, dens, wq, T.MAT('acqua_fiume'), 0.3, 6.0, 3)
    ms = PA.m_strada()
    for i, pts in enumerate(ROADS):
        drape('strada_%d' % i, pts, 4.2, ms, 0.14, 3.0, 7, attr=True)


# ------------------------------------------------------------------ prototipi
def proto_groups():
    PA.protos()
    pc = PA.proto_coll()
    roofs = ['capanna', 'capanna', 'falda', 'capanna', 'terrazza', 'falda', 'capanna', 'terrazza', 'capanna', 'falda', 'capanna', 'capanna', 'falda', 'terrazza']
    sizes = [(8, 9, 6.6), (10, 8, 6.6), (7, 10, 3.6), (12, 10, 6.6), (9, 9, 6.6), (8, 11, 3.6), (11, 9, 6.8), (7, 8, 3.6), (13, 10, 6.6),
             (9, 12, 6.6), (8, 8, 3.8), (10, 12, 6.6), (12, 8, 3.6), (9, 10, 6.6)]
    sommacco = []
    for i in range(3):
        o = PA.blob_tree('sommacco_%d' % i, 'quercia', 140 + i)
        o.data.materials[1] = T.MAT('sommacco')
        sommacco.append(o)
    carrubi = []
    for i in range(2):
        o = PA.blob_tree('carrubo_%d' % i, 'quercia', 150 + i)
        o.data.materials[1] = T.MAT('carrubo')
        carrubi.append(o)
    groups = {
        'g_casa': [T.casa_te(600 + i, *s, roof=r, coll=pc, name='casa_ist_%d' % i) for i, (s, r) in enumerate(zip(sizes, roofs))],
        'g_casa_bassa': [T.casa_te(700 + i, *s, roof=r, coll=pc, name='casa_b_%d' % i) for i, (s, r) in enumerate((((7, 8, 3.6), 'falda'), ((9, 7, 3.4), 'capanna'), ((8, 10, 3.6), 'capanna'), ((6, 7, 3.2), 'falda')))],
        'g_torre': [T.casa_torre_te(800 + i, coll=pc, name='casatorre_ist_%d' % i) for i in range(2)],
        'g_sommacco': sommacco,
        'g_carrubo': carrubi,
    }
    for g, obs in groups.items():
        c = bpy.data.collections.new(g); pc.children.link(c)
        for o in obs:
            for cc in list(o.users_collection):
                cc.objects.unlink(o)
            c.objects.link(o)
            o.location = (0, 0, 0)


def ist(name, group, pts):
    return PA.instances_at(name, group, [(p[0], p[1], p[2], p[3], p[4], 1.0) for p in pts])


# ------------------------------------------------------------------ città
EXCL_C = []          # cerchi (x, y, r) senza case


def foot_z(x, y, rot, w=9.0, d=9.0):
    c, s = math.cos(rot), math.sin(rot)
    pts = [(x, y), (x + w * c, y + w * s), (x - d * s, y + d * c), (x + w * c - d * s, y + w * s + d * c)]
    zz = G.quota(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
    return float(zz.min()), float(zz.max() - zz.min())


def città():
    r = random.Random(7)
    r2 = random.Random(77)          # volo 2: diradamento presso le mura (regresso demografico del Duecento)
    EXCL_C.extend([(0, 0, 50), (G.SANGIACOMO[0], G.SANGIACOMO[1], 32), (G.ANFI[0], G.ANFI[1], 56), (G.CHIESE_DUOMO[0][0], G.CHIESE_DUOMO[0][1], 20),
                   (G.CHIESE_DUOMO[1][0], G.CHIESE_DUOMO[1][1], 20), (PIAZZA[0], PIAZZA[1], 22), (G.BAGNI[0][0], G.BAGNI[0][1], 14), (G.BAGNI[1][0] + 4, G.BAGNI[1][1] - 6, 18),
                   (G.SACCARI[0], G.SACCARI[1], 12), (CHIESETTE[0][0], CHIESETTE[0][1], 14), (CHIESETTE[1][0], CHIESETTE[1][1], 15)])          # volo 2: chiesa medievale sotto l'Annunziata (C)
    pts_h = []; pts_t = []; pts_g = []
    step = 10.5
    ang = math.radians(22)
    ca, sa = math.cos(ang), math.sin(ang)
    walls = [MURA_ALTA, MURA_BASSA, MURA_MARE]
    for gx in np.arange(-1300, 1300, step):
        for gy in np.arange(-1300, 1300, step):
            x = gx * ca - gy * sa + r.uniform(-1.5, 1.5); y = gx * sa + gy * ca + r.uniform(-1.5, 1.5)
            if not (CITTA_BOX[0] < x < CITTA_BOX[1] and CITTA_BOX[2] < y < CITTA_BOX[3]):
                continue
            up = bool(G.in_poly(x, y, G.PLAT)); lo = bool(G.in_poly(x, y, LOWER))
            if not (up or lo):
                continue
            if any(math.hypot(x - cx, y - cy) < rr_ for cx, cy, rr_ in EXCL_C):
                continue
            dmura = min(float(G.seg_dist(np.array([x]), np.array([y]), w)[0]) for w in walls)
            if dmura < 10:
                continue
            lontano = math.hypot(x - PIAZZA[0], y - PIAZZA[1]) > 150
            if lontano and dmura < 48 and r2.random() < 0.55:
                if r2.random() < 0.3:
                    pts_g.append((x, y, qz(x, y) - 0.3, r2.uniform(0.6, 0.9), r2.uniform(0, 6.28)))
                continue
            if lontano and r2.random() < 0.12:
                continue
            if min(float(G.seg_dist(np.array([x]), np.array([y]), s)[0]) for s in STAIRS) < 4.5:
                continue
            # vicoli e strade (reticolo storto)
            u = gx + 9 * math.sin(gy / 47.0); v = gy + 7 * math.sin(gx / 39.0)
            if abs((u % 36.0) - 18) > 15.2 or abs((v % 27.0) - 13.5) > 11.0:
                continue
            rot = ang + math.radians(r.choice([0, 90, 180, 270]) + r.uniform(-7, 7))
            z, dz = foot_z(x - 4.5, y - 4.5, rot)
            if dz > 14.0:
                if r.random() < 0.35:
                    pts_g.append((x, y, z + dz * 0.4, r.uniform(0.5, 0.8), r.uniform(0, 6.28)))
                continue
            uu = r.random()
            if uu < 0.05 and up:
                pts_g.append((x, y, z + dz * 0.3, r.uniform(0.6, 0.9), r.uniform(0, 6.28)))
                continue
            if uu < 0.075:
                pts_t.append((x - 3, y - 3, z + dz * 0.6, 1.0, rot))
            else:
                pts_h.append((x - 4.5, y - 4.5, z + dz * 0.65, r.uniform(0.9, 1.08), rot))
    # borgo fuori le mura presso la marina e lungo le strade
    for k in range(40):
        t = r.random()
        (bx, by), a = T.lungo(ROADS[1][:4], t * T.plen(ROADS[1][:4]))
        side = r.choice([-1, 1])
        x = bx - math.sin(a) * side * r.uniform(9, 22); y = by + math.cos(a) * side * r.uniform(9, 22)
        if G.signed_coast(np.array([x]), np.array([y]))[0] < 45 or any(math.hypot(x - cx, y - cy) < 40 for cx, cy in MARINA_FREE):
            continue
        z, dz = foot_z(x, y, a)
        pts_h.append((x, y, z, r.uniform(0.75, 0.95), a + r.choice([0, math.pi])))
    ist('case', 'g_casa', pts_h)
    ist('casetorri', 'g_torre', pts_t)
    ist('carrubi_citta', 'g_carrubo', pts_g)
    print('case %d, case-torri %d, alberi %d' % (len(pts_h), len(pts_t), len(pts_g)), flush=True)


def mura():
    K = E.Kit('mura')
    rr = random.Random(4)
    gates = {0: [(0.62, 'g_ovest')], 1: [(0.33, 'g_marina')], 2: [(0.42, 'g_mare')]}
    lines = [MURA_ALTA, MURA_BASSA, MURA_MARE]
    gate_obj = []
    for li, pts in enumerate(lines):
        L = T.plen(pts)
        skips = []
        for frac, nm in gates.get(li, []):
            s = frac * L
            skips.append((s - 5.5, s + 5.5))
            (gx, gy), a = T.lungo(pts, s)
            o = T.porta_città(30 + li, 12.0 if li < 2 else 9.5, True, name='porta_' + nm)
            put(o, gx, gy, qz(gx, gy), a)
            gate_obj.append(o)
        if li == 0:
            # porta principale verso l'interno (sud-ovest), dove esce la strada per l'acquedotto e le sorgenti
            s = T.plen(pts[:6]) + 0.5 * math.hypot(pts[6][0] - pts[5][0], pts[6][1] - pts[5][1])
            skips.append((s - 5.5, s + 5.5))
            (gx, gy), a = T.lungo(pts, s)
            o = T.porta_città(40, 13.0, True, name='porta_principale'); put(o, gx, gy, qz(gx, gy), a)
        T.mura_linea(K, pts, qz, H=7.5 if li < 2 else 6.0, t=2.2, step=6.0, rr=rr, skip=skips)
        # torri
        s = 26.0
        while s < L - 12:
            if not any(a0 - 8 < s < a1 + 8 for a0, a1 in skips):
                (tx, ty), a = T.lungo(pts, s)
                o = T.torre_mura(int(s) + 100 * li, 6.5, 10.5 if li < 2 else 9.0, name='torre_m_%d_%d' % (li, int(s)))
                put(o, tx, ty, qz(tx, ty) + 0.3, a)
            s += rr.uniform(44, 58)
    K.to_object()


def scale():
    """scalinate e rampe fra la città bassa e la città alta"""
    K = E.Kit('scale')
    for pts in STAIRS:
        dens = PA.densify(pts, 0.9)
        for i in range(len(dens) - 1):
            (x0, y0), (x1, y1) = dens[i], dens[i + 1]
            z = round(qz(x0, y0) / 0.3) * 0.3 + 0.15
            u = (x1 - x0, y1 - y0)
            T.obox(K, (x0, y0), u, 0, math.hypot(*u) + 0.12, -1.3, 1.3, z - 2.0, z, m='gradini')
            for sd in (-1.55, 1.3):
                T.obox(K, (x0, y0), u, 0, math.hypot(*u) + 0.12, sd, sd + 0.25, z - 2.0, z + 0.9, m='pietrame_s')
    K.to_object()


SG_ROT = math.radians(-34)          # asse lungo la curva di livello della scarpata (orientamento originario ignoto)


def sg_w(lx, ly):
    c, s = math.cos(SG_ROT), math.sin(SG_ROT)
    x, y = lx - 8.5, ly - 16.5
    return (G.SANGIACOMO[0] + x * c - y * s, G.SANGIACOMO[1] + x * s + y * c)


MARINA_FREE = [(430, -690), (520, -740), (620, -800)]
COAST_ANG = math.atan2(-270, 460)        # direzione della spiaggia della marina (verso est-sud-est)
if G.GEO_REALE:
    MARINA_FREE = [(740, -640), (750, -720), (760, -800)]
    COAST_ANG = math.atan2(-260, 30)    # riva della città bassa, da nord a sud (terra a destra, cioè a ovest)


def monumenti():
    walk = None
    cas, walk = T.castello(None)
    # terrazza di San Giacomo sulla scarpata: muro di sostegno in pietrame
    K = E.Kit('terrazza_sg')
    K.box(-11, -12, -30, 21, 43, -0.02, 'pietrame')
    put_center(K.to_object(), G.SANGIACOMO[0], G.SANGIACOMO[1], G.SAN_GIACOMO_Z, SG_ROT, 8.5, 16.5)
    sg = T.san_giacomo()
    put_center(sg, G.SANGIACOMO[0], G.SANGIACOMO[1], G.SAN_GIACOMO_Z, SG_ROT, 8.5, 16.5)
    ts = T.torre_saccari(); put_center(ts, G.SACCARI[0], G.SACCARI[1], qz(*G.SACCARI) - 0.3, math.radians(18), 4.5, 4.5)
    for i, (x, y) in enumerate(G.CHIESE_DUOMO):
        o = T.chiesetta_te(60 + i, name=('santa_maria_la_nuova', 'san_paolo')[i])
        put_center(o, x, y, qz(x, y), math.radians(-90 + 22 + i * 8), 4.5, 7.5)
    if G.GEO_REALE:
        mx_, my_ = G.CHIESE_DUOMO[0]; mz_ = qz(mx_ - 30, my_ - 5)
        K = E.Kit('piano_duomo'); K.box(mx_ - 52, my_ - 22, mz_ - 0.5, mx_ - 14, my_ + 12, mz_ + 0.15, 'lastrico_te'); K.to_object()
    else:
        K = E.Kit('piano_duomo'); K.box(-205, -135, 79.6, -165, -100, 80.15, 'lastrico_te'); K.to_object()
    for i, (x, y) in enumerate(CHIESETTE):          # reale: Misericordia e una chiesa della città bassa (C)
        o = T.chiesetta_te(70 + i, name='chiesetta_%d' % i); put_center(o, x, y, qz(x, y), math.radians(-70 + 50 * i), 4.5, 7.5)
    zan = 77.0 if not G.GEO_REALE else qz(*G.ANFI)
    an, case, inside = V2.anfiteatro_rovina(G.ANFI[0], G.ANFI[1], zan)
    r = random.Random(3)
    pts = []
    for (x, y, a) in case:
        n = (math.sin(a), -math.cos(a))
        px, py = x + n[0] * 5.0, y + n[1] * 5.0
        pts.append((px - 4 * math.cos(a), py - 4 * math.sin(a), qz(px, py) - 0.3, r.uniform(0.75, 0.95), a))
    for (x, y, a) in inside:
        pts.append((x, y, zan, r.uniform(0.7, 0.85), a))
    ist('case_anfiteatro', 'g_casa_bassa', pts)
    bg = T.bagni(); put(bg, G.BAGNI[0][0], G.BAGNI[0][1], 3.2 if not G.GEO_REALE else qz(*G.BAGNI[0]), math.radians(15))
    # acquedotto Cornelio
    T.acquedotto(qz, G.PONTE[0], G.PONTE[1], G.PONTE_ANG, 49.5 if not G.GEO_REALE else 86.0, approach=AQ_APPROACH)
    return walk


def at_marina(s, d):
    """punto della marina: ascissa s lungo la spiaggia, distanza d verso terra (negativa in mare)"""
    ca, sa = math.cos(COAST_ANG), math.sin(COAST_ANG)
    return MARINA_B0[0] + ca * s + sa * d, MARINA_B0[1] + sa * s - ca * d


def marina():
    """magazzini del grano, sacchi, muli, scaricatori, barche tirate in secco, navi tonde alla fonda"""
    r = random.Random(11)
    ca, sa = math.cos(COAST_ANG), math.sin(COAST_ANG)
    nin = (sa, -ca)                      # verso terra (la terra è a destra della costa percorsa da ovest a est)
    B0 = MARINA_B0                       # punto sulla battigia
    def at(s, d):
        return B0[0] + ca * s + nin[0] * d, B0[1] + sa * s + nin[1] * d
    fronte_mare = COAST_ANG + math.pi    # -Y locale verso il mare
    for i, s in enumerate((-8, 30, 66)):
        cx, cy = at(s, 52 + 5 * (i % 2))
        o = T.magazzino(20 + i)
        put_center(o, cx, cy, qz(cx, cy) - 0.2, fronte_mare, 14.0, 4.5)
    for k, (s, d) in enumerate(((-12, 36), (8, 34), (30, 38), (48, 30), (70, 36), (20, 24))):
        x, y = at(s, d)
        o = T.sacchi(50 + k, r.randint(10, 20)); put(o, x, y, qz(x, y), COAST_ANG + r.uniform(-0.3, 0.3))
    # barche tirate in secco con la prua verso terra
    for k, s in enumerate((-40, -24, -8, 6, 58, 76, 92, 110, 128)):
        d = r.uniform(9, 15)
        x, y = at(s, d)
        o = T.barca(200 + k, r.uniform(6.5, 9.0), sail=False, oars=False)
        put(o, x, y, max(qz(x, y), 0.0) + 0.3, COAST_ANG - math.pi / 2 + r.uniform(-0.15, 0.15))
    # barca da carico all'acqua (si carica il grano) e barche in rada
    x, y = at(32, -7)
    o = T.barca(260, 10.0, sail=False, oars=True, flag=True); put(o, x, y, 0.15, COAST_ANG - math.pi / 2)
    for k, (s, d, L, sail) in enumerate(((140, -170, 7.5, True), (-90, -200, 8.0, True), (330, -120, 7.0, True), (60, -300, 6.5, False))):
        x, y = at(s, d)
        o = T.barca(270 + k, L, sail=sail, oars=not sail); put(o, x, y, 0.1, r.uniform(0, 6.28))
    for k, (x, y, a) in enumerate(NAVI):
        o = P.nave(300 + k, 'tarida'); put(o, x, y, 0.0, a)
    # figure: catena di scaricatori fra i sacchi e la barca da carico; muli; qualche persona
    ff = []
    for k in range(9):
        t = k / 8.0
        ff.append(('scaricatore', 26 + t * 6 + r.uniform(-2, 2), 31 - t * 33 + r.uniform(-1.5, 1.5), fronte_mare + r.uniform(-0.4, 0.4)))
    for k in range(3):
        ff.append(('popolano', r.uniform(-20, 90), r.uniform(18, 40), r.uniform(0, 6.28)))
    ff += [('pescatore', -16, 8, 1.0), ('pescatore', 62, 7, 2.0), ('donna', -2, 30, 0.5), ('popolano', 74, 22, 2.5)]
    for k, (kind, s, d, a) in enumerate(ff):
        x, y = at(s, d)
        o = T.figura(400 + k, kind); put(o, x, y, max(qz(x, y), 0.25) if d > 0 else 0.25, a)
    for k, (s, d) in enumerate(((40, 34), (46, 36))):
        x, y = at(s, d)
        o = T.mulo(500 + k); put(o, x, y, qz(x, y), COAST_ANG + 0.2 * k)


def figure_città(walk):
    r = random.Random(21)
    # armati sul cammino di ronda del castello (lati sud ed est, verso la città bassa e il mare)
    sel = [w for w in walk if w[1] < -5 or w[0] > 25]
    r.shuffle(sel)
    for k, (x, y, z, a) in enumerate(sel[:6]):
        o = T.figura(600 + k, 'armato' if k != 2 else 'balestriere'); put(o, x, y, z, a + r.uniform(-0.3, 0.3))
    # due armati alla porta del castello e uno sul mastio
    for k, (x, y) in enumerate(((-4.0, -30.5), (3.0, -31.0))):
        o = T.figura(620 + k, 'armato'); put(o, x, y, G.RUPE_Z, math.radians(-4))
    o = T.figura(630, 'armato'); put(o, 14.0, 6.0, G.RUPE_Z + 18.0, math.radians(30))
    # persone nelle vie: sagrato di San Giacomo, piano della Matrice, città bassa, scale
    spots = [sg_w(5.0, -4.0), sg_w(11.0, -6.0), sg_w(8.0, -3.0),
             (-185, -112), (-178, -122), (-192, -126), (70, -290), (46, -266), (12, -246), (60, -230), (95, -400), (150, -470),
             (-60, -410), (-110, -376), (-15, -225)]
    if G.GEO_REALE:
        spots = spots[:3] + [(PIAZZA[0] + 6, PIAZZA[1]), (PIAZZA[0] - 5, PIAZZA[1] - 8), (PIAZZA[0] + 2, PIAZZA[1] + 9), (-200, -300), (-290, -150),
                             (150, -480), (230, -560), (320, -640), (480, -700), (60, -320), (-150, -520), (-350, -350)]
    for k, (x, y) in enumerate(spots):
        kind = r.choice(['popolano', 'popolano', 'donna', 'popolano', 'donna'])
        o = T.figura(700 + k, kind); put(o, x, y, qz(x, y) if k > 2 else G.SAN_GIACOMO_Z + 0.05, r.uniform(0, 6.28))


def tonnara():
    """tonnara di Colobra al lavoro: pedale di sugheri dalla costa, isola (camere) al largo, barche e vascelli attorno"""
    K = E.Kit('tonnara_sugheri')
    tx, ty = G.TONNARA
    shore = (tx + 110, ty - 470)
    T.galleggianti(K, [shore, (tx, ty)], 6.0)
    isle = [(tx - 40, ty - 25), (tx + 40, ty + 25), (tx + 10, ty + 85), (tx - 70, ty + 35), (tx - 40, ty - 25)]
    T.galleggianti(K, isle, 4.0)
    T.galleggianti(K, [(tx - 15, ty + 30), (tx - 55, ty + 5)], 4.0)
    K.to_object()
    r = random.Random(41)
    for k in range(9):
        a = 2 * math.pi * k / 9
        x, y = tx - 15 + 70 * math.cos(a), ty + 30 + 50 * math.sin(a)
        o = T.barca(800 + k, r.uniform(7, 10), sail=False, oars=True); put(o, x, y, 0.1, a + math.pi / 2)
    for k, (dx, dy) in enumerate(((-30, 30), (5, 50))):
        o = T.barca(820 + k, 13.0, sail=False, oars=True, flag=k == 0); put(o, tx + dx, ty + dy, 0.1, 0.8)
    # rete calata (camera della morte) appena visibile sotto il pelo dell'acqua
    K = E.Kit('rete'); K.box(tx - 35, ty + 15, -0.6, tx + 5, ty + 45, -0.5, 'rete'); K.to_object()


def rupe():
    """pareti della rupe verso il mare: massi e sporgenze di calcare (strapiombi), macchia sulle cenge"""
    from mathutils import noise
    r = random.Random(19)
    K = E.Kit('rupe_massi'); bm = K.bm; mi = K.mi('roccia')
    edge = RUPE_EDGE
    shrubs = []
    n_r = 0
    for (ax, ay), (bx, by) in zip(edge[:-1], edge[1:]):
        L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L
        nx, ny = -uy, ux                                  # verso l'esterno (il ciglio è percorso in senso orario)
        s = 0.0
        while s < L:
            W = float(G.scarp_w(np.array([ax + ux * s]), np.array([ay + uy * s]))[0])
            for k in range(2):
                d = r.uniform(2.0, W * 0.95)
                x = ax + ux * s + nx * d; y = ay + uy * s + ny * d
                z = qz(x, y)
                if z < 1.0 or math.hypot(x, y) < 30:
                    continue
                zu = qz(x - nx * 4, y - ny * 4); zd = qz(x + nx * 4, y + ny * 4)
                slope = (zu - zd) / 8.0
                if slope > 1.0:
                    rad = r.uniform(4.0, 9.0)
                    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
                    off = Vector((r.random() * 50, r.random() * 50, r.random() * 50))
                    sx, sy, sz = rad * r.uniform(0.35, 0.55), rad * r.uniform(1.1, 1.8), rad * r.uniform(0.9, 1.5)
                    a = math.atan2(ny, nx) + r.uniform(-0.4, 0.4)
                    ca, sa = math.cos(a), math.sin(a)
                    for v in res['verts']:
                        p = v.co.copy()
                        k_ = 1 + 0.35 * noise.noise(p * 1.4 + off) + 0.12 * noise.noise(p * 4.0 + off)
                        p = Vector((p.x * sx * k_ - rad * 0.25, p.y * sy * k_, p.z * sz * k_))
                        if p.z > 0:
                            p.x += 0.22 * p.z                # sporgenza verso il vuoto
                        v.co = Vector((x + p.x * ca - p.y * sa, y + p.x * sa + p.y * ca, z + p.z))
                    for f in {f for v in res['verts'] for f in v.link_faces}:
                        f.material_index = mi
                    n_r += 1
                if 0.15 < slope < 1.1 and r.random() < 0.55:
                    shrubs.append((x + r.uniform(-2, 2), y + r.uniform(-2, 2), z - 0.3, r.uniform(1.4, 3.2), r.uniform(0, 6.28)))
            s += 5.0
    K.to_object()
    ist('macchia_rupe', 'g_sommacco', shrubs[::2])
    ist('carrubi_rupe', 'g_carrubo', [(x, y, z, s_ * 0.6, a) for x, y, z, s_, a in shrubs[1::2]])
    print('rupe: massi %d, cespugli %d' % (n_r, len(shrubs)), flush=True)


def campagna():
    """oliveti sparsi (istanze), carrubi, sommacco, vigne a filari e grano con spighe in primo piano per i riquadri"""
    def keep_ol(cx, cy, cz):
        ok = (cz > 10) & (cz < 330)
        ok &= ~(G.in_poly(cx, cy, G.PLAT) | G.in_poly(cx, cy, LOWER))
        ok &= np.hypot(cx - CITTA_C[0], cy - CITTA_C[1]) > 520 + CITTA_C[2]
        ok &= np.sin(cx / 170.0 + 1.0) * np.sin(cy / 150.0) > 0.15
        ok &= G.seg_dist(cx, cy, [G.AQ_A, G.AQ_B]) > 70          # volo 2: niente olivi sparsi su arcate, mulattiera e orti
        return ok
    s = grid_mesh('sup_olivi', -5000, 9000, -5500, 1400, 40.0, PA.PM('prato_suolo'), keep_ol, 0.0)
    PA.scatter(s, 'g_olivo', 0.0003, 4.0, 6.5, 0.0, 0.05, 41, name='sp_olivi')
    def keep_ca(cx, cy, cz):
        return (cz > 5) & (cz < 400) & ~(G.in_poly(cx, cy, G.PLAT) | G.in_poly(cx, cy, LOWER)) & (np.hypot(cx - CITTA_C[0], cy - CITTA_C[1]) > 480 + CITTA_C[2]) & (G.seg_dist(cx, cy, [G.AQ_A, G.AQ_B]) > 70)
    s2 = grid_mesh('sup_carrubi', -5000, 9000, -5500, 1400, 40.0, PA.PM('prato_suolo'), keep_ca, 0.0)
    PA.scatter(s2, 'g_carrubo', 0.00012, 6.0, 9.0, 0.0, 0.04, 43, name='sp_carrubi')
    def keep_so(cx, cy, cz):
        return (cz > 30) & (cz < 500) & (np.sin(cx / 230.0) * np.sin(cy / 190.0 + 2.0) > 0.5) & (np.hypot(cx - CITTA_C[0], cy - CITTA_C[1]) > 600 + CITTA_C[2])
    s3 = grid_mesh('sup_sommacco', -5000, 9000, -5500, 1400, 40.0, PA.PM('prato_suolo'), keep_so, 0.0)
    PA.scatter(s3, 'g_sommacco', 0.0005, 1.4, 2.2, 0.0, 0.05, 47, name='sp_sommacco')
    for o in (s, s2, s3):
        ng = o.modifiers[-1].node_group
        jg = [n for n in ng.nodes if n.bl_idname == 'GeometryNodeJoinGeometry'][0]
        for l in list(ng.links):
            if l.to_node == jg and l.from_node.bl_idname == 'NodeGroupInput':
                ng.links.remove(l)
    # primo piano dei riquadri della campagna (T8) e dell'acquedotto (T6): grano con spighe, vigna a filari, sommacco, olivi
    r = random.Random(5)
    def frame(key):
        _, pos, tgt, _ = CAMS[key]
        d = Vector((tgt[0] - pos[0], tgt[1] - pos[1], 0)).normalized(); p = Vector((d.y, -d.x, 0))
        return Vector((pos[0], pos[1], 0)), d, p
    c, d, p = frame('T8')
    vit = []
    for i in range(16):
        for j in range(60):
            q = c + d * (38 + j * 1.6) + p * (4 + i * 2.6)
            vit.append((q.x + r.uniform(-0.2, 0.2), q.y + r.uniform(-0.2, 0.2), qz(q.x, q.y), r.uniform(1.3, 1.6), r.uniform(0, 6.28), 1.0))
    PA.instances_at('vigna_t8', 'g_vite', vit)
    g0 = c + d * 30 - p * 8
    gs = grid_mesh('grano_t8', g0.x - 26, g0.x + 26, g0.y - 26, g0.y + 26, 3.0, PA.PM('terra_grano'), None, 0.02)
    PA.scatter(gs, 'g_spiga', 6.0, 0.95, 1.25, 0.25, 0.08, 51, name='sp_grano')
    som = []
    for k in range(14):
        q = c + d * r.uniform(25, 90) + p * r.uniform(-45, -12)
        som.append((q.x, q.y, qz(q.x, q.y), r.uniform(1.6, 2.4), r.uniform(0, 6.28)))
    ist('sommacco_t8', 'g_sommacco', som)
    ol = []
    for k in range(120):
        q = c + d * r.uniform(110, 600) + p * r.uniform(-300, 300)
        ol.append((q.x, q.y, qz(q.x, q.y), r.uniform(4.5, 6.5), r.uniform(0, 6.28)))
    ist('olivi_t8', 'g_olivo', ol)
    c, d, p = frame('T6')
    g0 = c + d * 32
    gs2 = grid_mesh('grano_t6', g0.x - 28, g0.x + 28, g0.y - 28, g0.y + 28, 3.0, PA.PM('terra_grano'), None, 0.02)
    PA.scatter(gs2, 'g_spiga', 5.0, 0.95, 1.2, 0.25, 0.08, 53, name='sp_grano6')
    ol = []
    for k in range(70):
        q = c + d * r.uniform(70, 260) + p * r.uniform(-170, 170)
        if abs((q - Vector((G.PONTE[0], G.PONTE[1], 0))).dot(Vector((math.cos(math.radians(G.PONTE_ANG)), math.sin(math.radians(G.PONTE_ANG)), 0)).cross(Vector((0, 0, 1))))) < 12:
            continue
        ol.append((q.x, q.y, qz(q.x, q.y), r.uniform(4.5, 6.5), r.uniform(0, 6.28)))
    ist('olivi_t6', 'g_olivo', ol)


# ------------------------------------------------------------------ cielo e sole (dalla scena di Palermo)
def cielo_mondo():
    """solo il mondo: cielo azzurro limpido (26/11), orizzonte azzurro chiaro, nuvole rade e bianche"""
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
    el[1].position = 0.5; el[1].color = (0.08, 0.26, 0.80, 1)
    e = el.new(0.03); e.color = (0.70, 0.80, 0.95, 1)
    e = el.new(0.13); e.color = (0.32, 0.54, 0.93, 1)
    e = el.new(0.30); e.color = (0.15, 0.38, 0.88, 1)
    dp = N.new('ShaderNodeVectorMath'); dp.operation = 'DOT_PRODUCT'; dp.name = 'dir_sole'
    L.new(tc.outputs['Generated'], dp.inputs[0])
    mx = N.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; mx.inputs[1].default_value = 0.0; L.new(dp.outputs['Value'], mx.inputs[0])
    pw = N.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 6.0; L.new(mx.outputs[0], pw.inputs[0])
    pw2 = N.new('ShaderNodeMath'); pw2.operation = 'POWER'; pw2.inputs[1].default_value = 900.0; L.new(mx.outputs[0], pw2.inputs[0])
    gl = N.new('ShaderNodeMath'); gl.operation = 'MULTIPLY_ADD'; L.new(pw.outputs[0], gl.inputs[0]); gl.inputs[1].default_value = 0.6
    p2 = N.new('ShaderNodeMath'); p2.operation = 'MULTIPLY'; p2.inputs[1].default_value = 25.0; L.new(pw2.outputs[0], p2.inputs[0]); L.new(p2.outputs[0], gl.inputs[2])
    sunc = N.new('ShaderNodeMix'); sunc.data_type = 'RGBA'; sunc.blend_type = 'ADD'
    L.new(gl.outputs[0], sunc.inputs['Factor']); L.new(rz.outputs['Color'], sunc.inputs['A']); sunc.inputs['B'].default_value = (1.0, 0.72, 0.42, 1)
    zc = N.new('ShaderNodeMath'); zc.operation = 'ADD'; zc.inputs[1].default_value = 0.06; L.new(sep.outputs['Z'], zc.inputs[0])
    dx = N.new('ShaderNodeMath'); dx.operation = 'DIVIDE'; L.new(sep.outputs['X'], dx.inputs[0]); L.new(zc.outputs[0], dx.inputs[1])
    dy = N.new('ShaderNodeMath'); dy.operation = 'DIVIDE'; L.new(sep.outputs['Y'], dy.inputs[0]); L.new(zc.outputs[0], dy.inputs[1])
    cmb = N.new('ShaderNodeCombineXYZ'); L.new(dx.outputs[0], cmb.inputs[0]); L.new(dy.outputs[0], cmb.inputs[1])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.6; nz.inputs['Detail'].default_value = 10; nz.inputs['Roughness'].default_value = 0.62
    L.new(cmb.outputs[0], nz.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); L.new(nz.outputs['Fac'], cr.inputs[0])
    cr.color_ramp.elements[0].position = 0.64; cr.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr.color_ramp.elements[1].position = 0.80; cr.color_ramp.elements[1].color = (1, 1, 1, 1)
    hz = N.new('ShaderNodeMapRange'); L.new(sep.outputs['Z'], hz.inputs[0]); hz.inputs['From Min'].default_value = 0.01; hz.inputs['From Max'].default_value = 0.10
    cm = N.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'; L.new(cr.outputs['Color'], cm.inputs[0]); L.new(hz.outputs[0], cm.inputs[1])
    sh = N.new('ShaderNodeTexNoise'); sh.inputs['Scale'].default_value = 1.6; sh.inputs['Detail'].default_value = 6; L.new(cmb.outputs[0], sh.inputs['Vector'])
    cc = N.new('ShaderNodeMix'); cc.data_type = 'RGBA'; L.new(sh.outputs['Fac'], cc.inputs['Factor'])
    cc.inputs['A'].default_value = (0.80, 0.84, 0.92, 1); cc.inputs['B'].default_value = (1.45, 1.42, 1.36, 1)
    cs = N.new('ShaderNodeMix'); cs.data_type = 'RGBA'; cs.blend_type = 'ADD'; L.new(pw.outputs[0], cs.inputs['Factor'])
    L.new(cc.outputs['Result'], cs.inputs['A']); cs.inputs['B'].default_value = (0.55, 0.36, 0.15, 1)
    mixc = N.new('ShaderNodeMix'); mixc.data_type = 'RGBA'
    L.new(cm.outputs[0], mixc.inputs['Factor']); L.new(sunc.outputs['Result'], mixc.inputs['A']); L.new(cs.outputs['Result'], mixc.inputs['B'])
    L.new(mixc.outputs['Result'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = float(os.environ.get('TE_SKY', '1.0'))
    w.mist_settings.start = 300.0; w.mist_settings.depth = 70000.0;          # volo 2: la foschia copre tutto il mare fino all'orizzonte, senza la striscia chiara oltre i 30 km
    w.mist_settings.falloff = 'LINEAR'
    return w


def cielo():
    sc = bpy.context.scene
    cielo_mondo()
    ld = bpy.data.lights.new('sole', 'SUN')
    ld.energy = float(os.environ.get('TE_SUN', '4.0')); ld.color = (1.0, 0.80, 0.58); ld.angle = math.radians(1.0)
    so = bpy.data.objects.new('sole', ld); sc.collection.objects.link(so)
    set_sun(*SUN)


SUN = (18.0, 19.0)        # mattino d'estate: sole da est-nord-est, basso (azimut matematico, elevazione)


def set_sun(az, el):
    a, e = math.radians(az), math.radians(el)
    v = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    so = bpy.data.objects['sole']
    so.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.world.node_tree.nodes['dir_sole'].inputs[1].default_value = v


# ------------------------------------------------------------------ inquadrature (pos, bersaglio, focale)
CAMS = {
    'T1': ("Castello con armati", (52.0, -60.0, 127.0), (5.0, -2.0, 113.0), 32),
    'T2': ("San Giacomo", (34.0, -160.0, 64.0), (-9.0, -214.0, 50.0), 30),
    'T3': ("Città alta e anfiteatro", (-190.0, -110.0, 165.0), (-335.0, -215.0, 78.0), 30),
    'T4': ("Città bassa, scale e bagni", (250.0, -270.0, 62.0), (30.0, -255.0, 28.0), 30),
    'T5': ("Marina", (426.0, -647.0, 6.5), (446.0, -702.0, 2.5), 32),
    'T6': ("Acquedotto e San Calogero", (-1238.0, -1105.0, 50.0), (-1295.0, -1275.0, 63.0), 34),
    'T7': ("Acquedotto dalla quota del volo", (-420.0, -330.0, 255.0), (-1290.0, -1270.0, 44.0), 60),
    'T8': ("Campagna verso il Torto", (4400.0, -2400.0, 46.0), (6100.0, -3500.0, 28.0), 30),
    'T9': ("Tonnara di Colobra", (-3565.0, 1625.0, 15.0), (-3672.0, 1738.0, 0.0), 32),
    'T10': ("Vista dal mare", (950.0, 480.0, 150.0), (-280.0, -380.0, 122.0), 24),
}


def camera(key):
    title, pos, tgt, lens = CAMS[key]
    p = Vector(pos); t = Vector(tgt)
    cd = bpy.data.cameras.new('cam_' + key); cd.lens = lens; cd.sensor_width = 36; cd.clip_start = 1.0; cd.clip_end = 90000
    co = bpy.data.objects.new('cam_' + key, cd); bpy.context.scene.collection.objects.link(co)
    co.location = p
    co.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    return co


def build():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30; sc.frame_start = 0; sc.frame_end = 0
    cielo()
    terreno(); print('terreno %.1fs' % (time.time() - t0), flush=True)
    fiumi_strade(); print('fiumi e strade %.1fs' % (time.time() - t0), flush=True)
    proto_groups(); print('prototipi %.1fs' % (time.time() - t0), flush=True)
    walk = monumenti(); print('monumenti %.1fs' % (time.time() - t0), flush=True)
    mura(); scale(); print('mura e scale %.1fs' % (time.time() - t0), flush=True)
    città(); print('città %.1fs' % (time.time() - t0), flush=True)
    marina(); figure_città(walk); tonnara(); print('marina, figure, tonnara %.1fs' % (time.time() - t0), flush=True)
    campagna(); rupe(); print('campagna e rupe %.1fs' % (time.time() - t0), flush=True)
    V2.aggiunte(qz, ist, drape, at_marina); print('aggiunte del volo 2 %.1fs' % (time.time() - t0), flush=True)
    for k in CAMS:
        camera(k)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=False)
    nm = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH' and not any(c.name.startswith(('prototipi', 'g_')) for c in o.users_collection))
    print('SALVATO termini.blend: oggetti %d, poligoni (senza istanze) %d, %.1fs' % (len(bpy.data.objects), nm, time.time() - t0), flush=True)


def setup(pct):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'BLENDER_EEVEE_NEXT'
    r.resolution_x = 960; r.resolution_y = 540; r.resolution_percentage = pct
    r.film_transparent = False
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
    ee = sc.eevee
    ee.taa_render_samples = int(os.environ.get('TE_SAMPLES', '24'))
    rt = os.environ.get('TE_RT', '1') == '1'
    for k, v in (('use_shadows', True), ('use_raytracing', rt), ('shadow_ray_count', 2), ('shadow_step_count', 6),
                 ('use_gtao', True), ('gtao_distance', 0.8), ('shadow_resolution_scale', 1.0), ('fast_gi_method', 'GLOBAL_ILLUMINATION')):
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
    vs.exposure = float(os.environ.get('TE_EXPO', '0.0'))
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    sc.use_nodes = True
    nt = sc.node_tree
    for nd in list(nt.nodes):
        nt.nodes.remove(nd)
    rl = nt.nodes.new('CompositorNodeRLayers'); co = nt.nodes.new('CompositorNodeComposite')
    lt = nt.nodes.new('CompositorNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.9999
    nt.links.new(rl.outputs['Mist'], lt.inputs[0])
    mm = nt.nodes.new('CompositorNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = float(os.environ.get('TE_FOG', '0.75'))
    nt.links.new(rl.outputs['Mist'], mm.inputs[0])
    m2 = nt.nodes.new('CompositorNodeMath'); m2.operation = 'MULTIPLY'
    nt.links.new(mm.outputs[0], m2.inputs[0]); nt.links.new(lt.outputs[0], m2.inputs[1])
    mx = nt.nodes.new('CompositorNodeMixRGB')
    nt.links.new(m2.outputs[0], mx.inputs[0]); nt.links.new(rl.outputs['Image'], mx.inputs[1])
    mx.inputs[2].default_value = (0.60, 0.73, 0.90, 1)      # foschia azzurra, non grigia (volo 2)
    nt.links.new(mx.outputs[0], co.inputs['Image'])


def render(out, solo=None, pct=100):
    setup(pct)
    os.makedirs(out, exist_ok=True)
    sc = bpy.context.scene
    for k in CAMS:
        if solo and k not in solo:
            continue
        sc.camera = bpy.data.objects['cam_' + k]
        if k == 'T10':
            sc.render.resolution_x = 1600; sc.render.resolution_y = 450
        else:
            sc.render.resolution_x = 960; sc.render.resolution_y = 540
        sc.render.filepath = os.path.join(out, k + '.png')
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print('RESO %s in %.1fs' % (k, time.time() - t1), flush=True)


if '--build' in argv:
    build()
elif '--render' in argv:
    out = argv[argv.index('--render') + 1]
    solo = argv[argv.index('--solo') + 1].split(',') if '--solo' in argv else None
    pct = int(argv[argv.index('--pct') + 1]) if '--pct' in argv else 100
    render(out, solo, pct)
