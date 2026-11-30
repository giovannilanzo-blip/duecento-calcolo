# -*- coding: utf-8 -*-
"""
Volo su Termini 2 (27/11/2026): elementi nuovi della scena, chiamati da termini.py durante la costruzione.
- tratto urbano dell'acquedotto Cornelio (oggi via Falcone e Borsellino): 16 arcate a tutto sesto in blocchetti calcarei,
  luce 3,0 m, pilastri di 1,9 m, specus coperto a lastre, altezza circa 7 m (ricostruzione C del condotto romano integro
  nel 1290, prima della ricostruzione trecentesca);
- mulattiera che passa sotto l'arcata centrale e sale alla strada della porta sud-occidentale, mulo con il basto e figure
  in vesti del Duecento (colori dell'epoca aragonese: robbia, guado, zafferano, lana grezza), piedi fermi sul terreno,
  nessun barbuto; orti con muretti a secco;
- anfiteatro romano spezzato e più basso (un ordine, raramente uno e mezzo), case addossate in modo irregolare;
- scalo di legno su pali nella marina, barche ormeggiate e figure; acqua del mare per la vista ravvicinata a 10 m.
Tutte le forme non attestate sono ricostruzioni dichiarate (grado C, vedi ../fonti.md e la ricerca del 27/11).
"""
import math, random
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import geo as G
import termini_ed as T
import percorso2 as PC
E, P, PA = T.E, T.P, T.PA
from edifici import srgb, Kit, Fac

Zv = Vector((0, 0, 1))

# ------------------------------------------------------------------ materiali nuovi (registrati nel dizionario di Termini)
T.TMY.update({
    # paramento in blocchetti: la tessitura segue x+y, e sull'asse dell'arcata (0,59; 0,80) un metro vale 1,4: blocchi di 0,36 x 0,22 m
    'blocchetti': lambda: E.m_conci('blocchetti', srgb((198, 184, 152)), srgb((176, 161, 130)), srgb((210, 200, 178)), 0.50, 0.22, 0.016, 0.32, 0.45),
    'st_robbia': lambda: T.m_stoffa('st_robbia', (152, 48, 38)),
    'st_guado': lambda: T.m_stoffa('st_guado', (62, 86, 128)),
    'st_zafferano': lambda: T.m_stoffa('st_zafferano', (204, 152, 54)),
    'st_lana': lambda: T.m_stoffa('st_lana', (206, 194, 164)),
    'st_marrone': lambda: T.m_stoffa('st_marrone', (98, 72, 50)),
    'st_oliva': lambda: T.m_stoffa('st_oliva', (104, 108, 62)),
    'paglia': lambda: T.m_stoffa('paglia', (200, 172, 108), 0.95),
    'cesta': lambda: T.m_stoffa('cesta', (150, 112, 68), 0.95),
    'mulo2': lambda: T.m_stoffa('mulo2', (104, 86, 72), 0.85),
    'muso': lambda: T.m_stoffa('muso', (158, 140, 120), 0.85),
    'crini': lambda: E.m_flat('crini', srgb((40, 32, 26)), 0.8),
    'zoccolo': lambda: E.m_flat('zoccolo', srgb((36, 30, 26)), 0.6),
    'basto': lambda: T.m_stoffa('basto', (112, 84, 56), 0.8),
    'capelli_c': lambda: E.m_flat('capelli_c', srgb((70, 50, 34)), 0.7),
    'capelli_n': lambda: E.m_flat('capelli_n', srgb((30, 24, 20)), 0.7),
    'legno_vecchio': lambda: T.m_stoffa('legno_vecchio', (122, 104, 82), 0.85),
    'corda': lambda: E.m_flat('corda', srgb((150, 128, 90)), 0.9),
    'orto_te': lambda: m_orto(),
    'mare_v2': lambda: m_mare_v2(),
    'acqua_riva': lambda: m_acqua_riva(),
})


def m_orto():
    """orto a solchi: file di ortaggi (cavoli, fave, cipolle) su terra bruna, con tratti diradati e qualche fila di canne"""
    B = E.NB('orto_te')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    ang = math.radians(PC.ORTI_ANG)
    u = B.math('ADD', B.math('MULTIPLY', sp.outputs['X'], math.cos(ang)), B.math('MULTIPLY', sp.outputs['Y'], math.sin(ang)))
    rows = B.math('LESS_THAN', B.math('FRACT', B.math('MULTIPLY', u, 1 / 0.9)), 0.5)
    nz = B.noise(obj, 0.35, 4, 0.6); n2 = B.noise(obj, 3.0, 3, 0.6)
    leaf = B.mix(n2.outputs['Fac'], srgb((58, 96, 36)), srgb((96, 122, 52)))
    soil = B.mix(nz.outputs['Fac'], srgb((112, 84, 58)), srgb((132, 102, 70)))
    gap = B.math('GREATER_THAN', nz.outputs['Fac'], 0.62)
    col = B.mix(B.math('MULTIPLY', rows, B.math('SUBTRACT', 1.0, gap)), soil, leaf)
    B.bump(B.math('ADD', rows, B.math('MULTIPLY', n2.outputs['Fac'], 0.6)), 0.6, 0.08)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((96, 100, 56)))


def _onde(B, obj):
    """altezza delle onde a più scale (lunghe onde di mare calmo d'estate, increspature, riccioli di vento)"""
    mp = B.n('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(28)); mp.inputs['Scale'].default_value = (1.0, 2.6, 1.0)
    B.L.new(obj, mp.inputs['Vector'])
    wv = B.n('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.inputs['Scale'].default_value = 0.11
    wv.inputs['Distortion'].default_value = 6.0; wv.inputs['Detail'].default_value = 3.0; wv.inputs['Detail Scale'].default_value = 1.2
    B.L.new(mp.outputs['Vector'], wv.inputs['Vector'])
    m1 = B.noise(mp.outputs['Vector'], 0.45, 5, 0.62)
    r1 = B.noise(obj, 2.2, 4, 0.55)
    r2 = B.noise(obj, 7.0, 3, 0.5)
    h = B.math('ADD', B.math('MULTIPLY', wv.outputs['Fac'], 1.0), B.math('MULTIPLY', m1.outputs['Fac'], 0.8))
    h = B.math('ADD', h, B.math('MULTIPLY', r1.outputs['Fac'], 0.35))
    h = B.math('ADD', h, B.math('MULTIPLY', r2.outputs['Fac'], 0.12))
    return h, m1


def m_mare_v2():
    """mare d'estate per la vista ravvicinata: blu profondo con variazioni lente, onde a più scale (solo normali),
    riflessi del cielo e del sole bassi (rugosità bassa), un po' di trasmissione di colore nelle creste"""
    B = E.NB('mare_v2')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    h, m1 = _onde(B, obj)
    big = B.noise(obj, 0.003, 3, 0.5)
    col = B.mix(big.outputs['Fac'], srgb((14, 56, 82)), srgb((26, 84, 104)))
    col = B.mix(B.math('MULTIPLY', B.math('GREATER_THAN', m1.outputs['Fac'], 0.66), 0.35), col, srgb((44, 112, 120)))
    B.bump(h, 0.32, 0.25)
    B.b.inputs['Roughness'].default_value = 0.1
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.5
    except Exception:
        pass
    return B.done(col, srgb((24, 70, 90)))


def m_acqua_riva():
    """acqua presso la marina: dall'attributo 'dc' (distanza dalla costa, negativa in mare) il colore passa dal fondale
    sabbioso chiaro al turchese e al blu; schiuma irregolare sulla battigia"""
    B = E.NB('acqua_riva')
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    at = B.n('ShaderNodeAttribute'); at.attribute_name = 'dc'
    h, m1 = _onde(B, obj)
    nz = B.noise(obj, 0.25, 4, 0.6)
    d = B.math('ADD', at.outputs['Fac'], B.math('MULTIPLY', nz.outputs['Fac'], 3.0))
    sh = B.n('ShaderNodeMapRange'); B.L.new(d, sh.inputs[0]); sh.inputs['From Min'].default_value = -70.0; sh.inputs['From Max'].default_value = -1.0
    col = B.ramp(sh.outputs[0], [(0.0, srgb((16, 60, 86))), (0.55, srgb((28, 98, 112))), (0.85, srgb((70, 140, 138))), (1.0, srgb((150, 160, 132)))])
    fo = B.noise(obj, 1.4, 5, 0.65)
    foam = B.math('MULTIPLY', B.math('GREATER_THAN', d, -4.0), B.math('GREATER_THAN', fo.outputs['Fac'], 0.47))
    col = B.mix(B.math('MULTIPLY', foam, 0.85), col, srgb((226, 230, 226)))
    rough = B.math('ADD', 0.06, B.math('MULTIPLY', foam, 0.7))
    B.L.new(rough, B.b.inputs['Roughness'])
    B.bump(B.math('MULTIPLY', h, B.math('SUBTRACT', 1.0, B.math('MULTIPLY', foam, 0.6))), 0.3, 0.2)
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.75
    except Exception:
        pass
    return B.done(col, srgb((30, 90, 104)))


def MAT(k):
    return T.MAT(k)


# ------------------------------------------------------------------ geometria
def ellissoide(K, c, rad, m, rot=None, sub=2):
    mi = K.mi(m)
    res = bmesh.ops.create_icosphere(K.bm, subdivisions=sub, radius=1.0)
    R = rot or Matrix.Identity(3)
    for v in res['verts']:
        p = Vector((v.co.x * rad[0], v.co.y * rad[1], v.co.z * rad[2]))
        v.co = R @ p + Vector(c)
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = mi; f.smooth = True


def cono(K, p0, p1, r0, r1, m, seg=8):
    p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0
    mi = K.mi(m)
    res = bmesh.ops.create_cone(K.bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length,
                                matrix=Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = mi; f.smooth = True


def asse():
    ax, ay = G.AQ_A; bx, by = G.AQ_B
    L = math.hypot(bx - ax, by - ay)
    u = Vector(((bx - ax) / L, (by - ay) / L, 0)); n = u.cross(Zv)
    M = Vector(((ax + bx) / 2, (ay + by) / 2, 0))
    return M, u, n


# ------------------------------------------------------------------ acquedotto urbano
BAY, PIER, NB_ = 4.9, 1.9, 16


def arcata(qz):
    """16 arcate in blocchetti; il centro della luce dell'ottava arcata cade sulla mulattiera (asse della spianata)"""
    rr = random.Random(29)
    K = Kit('acquedotto_urbano')
    M, u, n = asse()
    Tk = 2.2
    g = G.AQ_SUOLO
    a_start = -(8 * BAY + PIER + (BAY - PIER) / 2)          # ascissa (dal centro) del primo pilastro
    O = M + u * a_start + n * (Tk / 2)
    r = (BAY - PIER) / 2
    bs = g + 3.0                                            # imposta degli archi
    deck = bs + r + 1.1                                     # piano dello specus
    Ltot = NB_ * BAY + PIER
    for k in range(NB_):
        F = Fac(K, O + u * (k * BAY), u, BAY, deck, 'blocchetti', rr)
        T.arch_bay(F, 0.0, BAY, g - 1.5, bs, deck, -Tk, 0.0, 'blocchetti', PIER, 12)
        F.rect(-0.06, bs - 0.24, PIER + 0.06, bs, -Tk - 0.08, 0.08, 'calcare_l')          # cornice d'imposta
        F.rect(-0.04, g - 1.5, PIER + 0.04, g + 0.45, -Tk - 0.12, 0.12, 'blocchetti')    # zoccolo del pilastro
    F = Fac(K, O + u * (NB_ * BAY), u, PIER, deck, 'blocchetti', rr)
    F.rect(0.0, g - 1.5, PIER, deck, -Tk, 0.0, 'blocchetti')
    F.rect(-0.04, bs - 0.24, PIER + 0.04, bs, -Tk - 0.08, 0.08, 'calcare_l')
    # muri pieni alle due estremità fino a dove il condotto rientra nel terreno (rampe della spianata in geo.py)
    a_end = a_start + Ltot
    for a0, a1 in ((-64.0, a_start), (a_end, 62.0)):
        F = Fac(K, M + u * a0 + n * (Tk / 2), u, a1 - a0, deck, 'blocchetti', rr)
        F.rect(0.0, g - 1.5, a1 - a0, deck, -Tk, 0.0, 'blocchetti')
    # coronamento, specus e copertura a lastre
    F = Fac(K, M + n * (Tk / 2), u, 1, 1, 'blocchetti', rr)
    F.rect(-64.0, deck, 62.0, deck + 0.28, -Tk - 0.14, 0.14, 'calcare_l')
    F.rect(-64.0, deck + 0.28, 62.0, deck + 1.45, -Tk, -Tk + 0.62, 'blocchetti')
    F.rect(-64.0, deck + 0.28, 62.0, deck + 1.45, -0.62, 0.0, 'blocchetti')
    F.rect(-64.0, deck + 0.28, 62.0, deck + 1.20, -Tk + 0.62, -0.62, 'acqua_te')
    nsl = int(126 / 0.9)
    for j in range(nsl):
        a0 = -64.0 + j * 0.9
        F.rect(a0 + 0.02, deck + 1.45, a0 + 0.88, deck + 1.68 + rr.uniform(-0.03, 0.03), -Tk - 0.06, 0.06, 'calcare_l')
    ob = K.to_object()
    print('acquedotto urbano: imposta %.1f m, specus %.1f m, coronamento %.1f m' % (bs, deck, deck + 1.68), flush=True)
    # cespugli sulle creste e alla base dei pilastri (capperi, sommacco giovane)
    pts = []
    for j in range(14):
        a = rr.uniform(-60, 58)
        p = M + u * a
        pts.append((p.x, p.y, deck + 1.66, rr.uniform(0.35, 0.7), rr.uniform(0, 6.28)))
    for k in range(0, NB_ + 1, 2):
        a = a_start + k * BAY + PIER / 2
        side = rr.choice([-1, 1])
        p = M + u * a + n * side * rr.uniform(1.6, 2.6)
        pts.append((p.x, p.y, qz(p.x, p.y) - 0.1, rr.uniform(0.5, 0.9), rr.uniform(0, 6.28)))
    return ob, pts, deck


# ------------------------------------------------------------------ orti
def orti(qz, ist):
    rr = random.Random(31)
    K = Kit('muretti_orti')
    ang = math.radians(PC.ORTI_ANG); ca, sa = math.cos(ang), math.sin(ang)
    alberi = []
    for io, (ox, oy, w, h) in enumerate(PC.ORTI):
        c = [(ox, oy), (ox + w * ca, oy + w * sa), (ox + w * ca - h * sa, oy + w * sa + h * ca), (ox - h * sa, oy + h * ca)]
        # suolo coltivato
        nu, nv = max(2, int(w / 1.5)), max(2, int(h / 1.5))
        vs = []; fs = []
        for j in range(nv + 1):
            for i in range(nu + 1):
                x = ox + (w * i / nu) * ca - (h * j / nv) * sa; y = oy + (w * i / nu) * sa + (h * j / nv) * ca
                vs.append((x, y, qz(x, y) + 0.07))
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                fs.append((a, a + 1, a + nu + 2, a + nu + 1))
        me = bpy.data.meshes.new('orto_%d' % io); me.from_pydata(vs, [], fs)
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(MAT('orto_te'))
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('orto_%d' % io, me))
        # muretti a secco con un varco
        for s in range(4):
            a, b = c[s], c[(s + 1) % 4]
            L = math.hypot(b[0] - a[0], b[1] - a[1]); uu = (b[0] - a[0], b[1] - a[1])
            segs = [(0.0, L)] if s != (io % 4) else [(0.0, L / 2 - 0.8), (L / 2 + 0.8, L)]
            for s0, s1 in segs:
                n = max(1, int((s1 - s0) / 3.0))
                for k in range(n):
                    t0 = s0 + (s1 - s0) * k / n; t1 = s0 + (s1 - s0) * (k + 1) / n
                    p0 = (a[0] + uu[0] * t0 / L, a[1] + uu[1] * t0 / L); p1 = (a[0] + uu[0] * t1 / L, a[1] + uu[1] * t1 / L)
                    z0, z1 = qz(*p0), qz(*p1)
                    hh = rr.uniform(0.8, 1.0)
                    T.obox(K, a, uu, t0, t1 + 0.03, -0.32, 0.32, z0 - 0.4, z0 + hh, z1 - 0.4, z1 + hh, 'pietrame_s')
        # un fico o un carrubo nell'angolo, un olivo
        x, y = c[2][0] - 3 * ca + 3 * sa, c[2][1] - 3 * sa - 3 * ca
        alberi.append((x, y, qz(x, y) - 0.2, rr.uniform(0.55, 0.8), rr.uniform(0, 6.28)))
    K.to_object()
    ist('alberi_orti', 'g_carrubo', alberi)


# ------------------------------------------------------------------ figure e mulo (vista da 10-40 m)
def figura2(seed, kind, name=None):
    """figura in cammino, fronte verso +X, piedi piatti a z = 0. kind: 'mulattiere', 'donna_cesta', 'contadino', 'pescatore'.
    Vesti del Duecento siciliano: tunica al ginocchio con cintura, calze, cappuccio o cappello di paglia; donna con
    gonnella lunga e velo bianco. Nessuna barba."""
    rr = random.Random(seed)
    K = Kit(name or 'fig2_%s_%d' % (kind, seed))
    s = rr.uniform(0.95, 1.03)
    vest = {'mulattiere': 'st_lana', 'donna_cesta': 'st_guado', 'contadino': 'st_zafferano', 'pescatore': 'st_marrone'}[kind]
    calze = {'mulattiere': 'st_marrone', 'donna_cesta': 'st_marrone', 'contadino': 'st_robbia', 'pescatore': 'st_lana'}[kind]
    hip = 0.88 * s; waist = 1.02 * s; sh = 1.40 * s; hh = 1.56 * s
    stride = 0.0 if kind == 'contadino' else 0.26
    feet = [(stride, 0.09), (-stride * 0.9, -0.09)]
    if kind != 'donna_cesta':
        for (fx, fy) in feet:
            K.box(fx - 0.10, fy - 0.05, 0.0, fx + 0.15, fy + 0.05, 0.075, 'scarpe')          # scarpa di cuoio, suola a terra
            knee = (fx * 0.55 + 0.03, fy * 0.95, 0.48 * s)
            cono(K, (fx, fy, 0.07), knee, 0.05, 0.06, calze, 6)
            cono(K, knee, (0.0, fy * 0.9, hip), 0.062, 0.085, calze, 6)
        cono(K, (0, 0, waist), (0, 0, 0.50 * s), 0.19, 0.27, vest, 12)                       # tunica al ginocchio, un po' svasata
    else:
        for (fx, fy) in feet:
            K.box(fx - 0.10, fy - 0.045, 0.0, fx + 0.14, fy + 0.045, 0.07, 'scarpe')
        cono(K, (0, 0, waist), (0.02, 0, 0.05), 0.18, 0.34, vest, 14)                        # gonnella fino ai piedi
    cono(K, (0, 0, waist - 0.02), (0, 0, sh), 0.19, 0.205, vest, 12)                           # busto
    K.cyl((0, 0), 0.195, 0.195, waist - 0.04, waist + 0.03, 'scarpe', 12)                      # cintura di cuoio
    K.cyl((0, 0), 0.05, 0.05, sh - 0.01, sh + 0.07, 'pelle', 6)                                # collo
    T.sphere(K, (0.01, 0, hh), 0.1 * s, 'pelle', 2, 1.15)                                      # testa
    T.sphere(K, (0.095 * s, 0, hh - 0.005), 0.022, 'pelle', 1)                                 # naso
    # braccia: spalla, gomito, mano
    if kind == 'mulattiere':
        arms = [((0.32, 0.22, sh - 0.42), (0.52, 0.24, sh - 0.55)), ((-0.12, -0.24, sh - 0.33), (-0.06, -0.25, sh - 0.62))]
    elif kind == 'donna_cesta':
        arms = [((0.04, 0.27, sh + 0.2), (0.0, 0.2, hh + 0.2)), ((0.08, -0.23, sh - 0.32), (0.16, -0.2, sh - 0.6))]
    elif kind == 'contadino':
        arms = [((0.24, 0.2, sh - 0.3), (0.38, 0.1, sh - 0.42)), ((0.2, -0.2, sh - 0.32), (0.36, -0.06, sh - 0.5))]
    else:
        arms = [((0.06, 0.25, sh - 0.33), (0.1, 0.24, sh - 0.62)), ((0.0, -0.25, sh - 0.33), (-0.02, -0.25, sh - 0.62))]
    hands = []
    for side, (el, hd) in zip((1, -1), arms):
        p0 = (0, side * 0.21, sh - 0.05)
        cono(K, p0, el, 0.058, 0.05, vest, 6); cono(K, el, hd, 0.05, 0.042, vest, 6)
        T.sphere(K, hd, 0.042, 'pelle', 1); hands.append(hd)
    # copricapo
    if kind == 'mulattiere':
        cono(K, (0, 0, sh - 0.06), (0, 0, sh + 0.1), 0.3, 0.16, 'st_robbia', 12)               # mantelletta del cappuccio
        T.sphere(K, (-0.01, 0, hh + 0.02), 0.122 * s, 'st_robbia', 2, 1.08)
        cono(K, (-0.08, 0, hh + 0.05), (-0.3, 0, hh - 0.2), 0.05, 0.015, 'st_robbia', 6)       # punta del cappuccio sulla schiena
    elif kind == 'donna_cesta':
        T.sphere(K, (-0.005, 0, hh + 0.015), 0.118 * s, 'st_bianco', 2, 1.1)                   # velo
        cono(K, (-0.02, 0, hh), (-0.05, 0, sh - 0.12), 0.12, 0.2, 'st_bianco', 10)
        K.cyl((0.0, 0.0), 0.2, 0.24, hh + 0.12, hh + 0.36, 'cesta', 12)                        # cesta sulla testa (cercine)
        K.cyl((0.0, 0.0), 0.08, 0.12, hh + 0.09, hh + 0.13, 'st_bianco', 10)
        T.sphere(K, (0.0, 0.0, hh + 0.36), 0.17, 'st_verde', 1, 0.45)                          # verdura nella cesta
    elif kind == 'contadino':
        T.sphere(K, (0.0, 0, hh + 0.02), 0.112 * s, 'capelli_c', 1, 0.8)
        K.cyl((0, 0), 0.30, 0.30, hh + 0.07, hh + 0.09, 'paglia', 16)                          # cappello di paglia a tesa larga
        K.cyl((0, 0), 0.12, 0.1, hh + 0.09, hh + 0.2, 'paglia', 12)
        # zappa tenuta con le due mani, lama a terra davanti
        a, b = Vector(hands[0]), Vector(hands[1])
        top = (a + b) / 2 + Vector((-0.25, 0, 0.25)); bot = Vector((0.75, 0.0, 0.08))
        T.rod(K, top, bot, 0.02, 'legno', 5)
        K.box(0.72, -0.1, 0.0, 0.8, 0.1, 0.22, 'ferro')
    else:
        T.sphere(K, (0.0, 0, hh + 0.03), 0.115 * s, 'st_robbia', 1, 0.7)                       # berretto
    return K.to_object(), hands


def mulo2(seed, name=None):
    """mulo al passo con il basto e due sacchi; fronte verso +X, zoccoli a z = 0"""
    rr = random.Random(seed)
    K = Kit(name or 'mulo2_%d' % seed)
    m = 'mulo2'
    ellissoide(K, (0.0, 0, 1.14), (0.72, 0.27, 0.32), m)                          # ventre e dorso
    ellissoide(K, (0.42, 0, 1.17), (0.34, 0.25, 0.34), m)                         # spalla e petto
    ellissoide(K, (-0.46, 0, 1.18), (0.33, 0.27, 0.32), m)                        # groppa
    cono(K, (0.62, 0, 1.28), (0.95, 0, 1.66), 0.19, 0.11, m, 10)                  # collo
    K.box(0.62, -0.025, 1.40, 0.95, 0.025, 1.78, 'crini') if False else cono(K, (0.6, 0, 1.44), (0.92, 0, 1.78), 0.03, 0.025, 'crini', 5)
    rot = Matrix.Rotation(math.radians(-52), 3, 'Y')
    ellissoide(K, (1.08, 0, 1.55), (0.29, 0.105, 0.12), m, rot)                    # testa allungata verso il basso
    ellissoide(K, (1.24, 0, 1.36), (0.1, 0.09, 0.09), 'muso', rot)                 # muso più chiaro
    for sy in (-1, 1):
        cono(K, (0.98, sy * 0.06, 1.68), (0.9, sy * 0.15, 1.99), 0.045, 0.012, m, 6)   # orecchie lunghe
    # zampe al passo (bipede diagonale avanti)
    legs = [(0.44, 0.13, 0.16), (0.44, -0.13, -0.12), (-0.5, 0.14, -0.1), (-0.5, -0.14, 0.14)]
    for (lx, ly, off) in legs:
        top = Vector((lx, ly, 1.0)); knee = Vector((lx + off * 0.5, ly, 0.56)); foot = Vector((lx + off, ly, 0.1))
        cono(K, top, knee, 0.1, 0.062, m, 7); cono(K, knee, foot, 0.05, 0.042, m, 6)
        K.cyl((foot.x, foot.y), 0.055, 0.065, 0.0, 0.11, 'zoccolo', 8)
    cono(K, (-0.76, 0, 1.28), (-0.86, 0, 0.82), 0.045, 0.03, m, 6)                # coda
    cono(K, (-0.86, 0, 0.84), (-0.9, 0, 0.55), 0.05, 0.02, 'crini', 6)
    # basto: coperta di robbia, sella di legno, due sacchi
    K.box(-0.42, -0.31, 1.40, 0.36, 0.31, 1.44, 'st_robbia')
    K.box(-0.32, -0.24, 1.44, 0.26, 0.24, 1.58, 'basto')
    for sy in (-1, 1):
        ellissoide(K, (-0.04, sy * 0.4, 1.2), (0.32, 0.15, 0.27), 'sacco')
    T.rod(K, (-0.2, -0.3, 1.33), (-0.2, 0.3, 1.33), 0.012, 'corda', 4)
    T.rod(K, (0.15, -0.3, 1.33), (0.15, 0.3, 1.33), 0.012, 'corda', 4)
    return K.to_object()


def mettere(ob, x, y, ang, qz, dz=0.0):
    ob.location = (x, y, qz(x, y) + dz); ob.rotation_euler = (0, 0, ang)


def vita_mulattiera(qz):
    """mulattiere che tira il mulo verso l'arcata, donna con la cesta dietro, contadino al lavoro nell'orto"""
    pts = PA.densify(PC.MULATT, 0.5)
    acc = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    def lungo(s):
        i = max(1, min(len(pts) - 1, int(np.searchsorted(acc, s))))
        a, b = pts[i - 1], pts[i]
        t = (s - acc[i - 1]) / max(acc[i] - acc[i - 1], 1e-6)
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), math.atan2(b[1] - a[1], b[0] - a[0])
    # il mulattiere scende dalla porta verso la campagna (verso la camera che arriva da sud-est), il mulo lo segue
    s0 = 70.0                                                       # circa 26 m prima dell'arcata centrale
    (mx, my), a = lungo(s0)
    mulo = mulo2(901); mettere(mulo, mx, my, a + math.pi, qz)
    (fx, fy), a2 = lungo(s0 - 2.4)
    nx, ny = -math.sin(a2), math.cos(a2)
    fig, hands = figura2(902, 'mulattiere'); mettere(fig, fx - nx * 0.35, fy - ny * 0.35, a2 + math.pi, qz)
    # corda dalla mano del mulattiere alla cavezza del mulo
    hx, hy, hz = hands[1]
    ca, sa = math.cos(a2 + math.pi), math.sin(a2 + math.pi)
    hw = Vector((fig.location.x + hx * ca - hy * sa, fig.location.y + hx * sa + hy * ca, fig.location.z + hz))
    mw = Vector((mx + 1.22 * math.cos(a + math.pi), my + 1.22 * math.sin(a + math.pi), qz(mx, my) + 1.35))
    K = Kit('cavezza'); T.rod(K, hw, mw, 0.012, 'corda', 4); K.to_object()
    (dx, dy), a3 = lungo(s0 + 4.5)
    donna, _ = figura2(903, 'donna_cesta'); mettere(donna, dx + nx * 0.4, dy + ny * 0.4, a3 + math.pi, qz)
    ox, oy, w, h = PC.ORTI[1]
    ang = math.radians(PC.ORTI_ANG)
    cx = ox + 0.4 * w * math.cos(ang) - 0.55 * h * math.sin(ang); cy = oy + 0.4 * w * math.sin(ang) + 0.55 * h * math.cos(ang)
    cont, _ = figura2(904, 'contadino'); mettere(cont, cx, cy, ang + math.pi * 0.85, qz, 0.07)


# ------------------------------------------------------------------ anfiteatro in rovina
def anfiteatro_rovina(cx, cy, z0, ang=math.radians(32), coll=None, seed=5):
    """ellisse 87 x 58 m, un ordine di arcate (uno e mezzo soltanto in due punti), lacune ampie, anello interno spezzato,
    arcate tamponate dalle case; restituisce (oggetto, case addossate, case nell'arena) come T.anfiteatro"""
    rr = random.Random(seed + 100)
    K = Kit('anfiteatro')
    A, B = 43.5, 29.0
    nb = 52
    ca, sa = math.cos(ang), math.sin(ang)
    def ell(t, s):
        x, y = A * s * math.cos(t), B * s * math.sin(t)
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)
    hts = []
    state = 0.8
    for k in range(nb):
        if rr.random() < 0.3:
            state = rr.choice([0.0, 0.0, 0.0, 0.0, 0.25, 0.45, 0.6, 0.9])
        hts.append(state)
    for k in rr.sample(range(nb), 2):
        if hts[k] > 0.6:
            hts[k] = 1.5
    case = []
    for ring, s, H1, pw in ((0, 1.0, 8.0, 1.4), (1, 0.82, 6.0, 1.2)):
        for k in range(nb):
            t0 = 2 * math.pi * k / nb; t1 = 2 * math.pi * (k + 1) / nb
            p0 = ell(t0, s); p1 = ell(t1, s)
            u = Vector((p1[0] - p0[0], p1[1] - p0[1], 0)); w = u.length; u.normalize()
            F = Fac(K, (p0[0], p0[1], z0), u, w, H1, 'calcare', rr)
            hk = hts[k] if ring == 0 else (hts[(k + 3) % nb] * 0.8 if rr.random() > 0.3 else 0.0)
            if hk <= 0.01:
                if rr.random() < 0.6:
                    F.rect(0, -1.0, pw, 0.4 + rr.random() * 1.2, -1.6, 0.0, 'calcare')          # moncone del pilastro
                if ring == 0:
                    case.append(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, math.atan2(u.y, u.x)))
                continue
            Hk = H1 * min(1.0, hk)
            bs = 4.2 if ring == 0 else 3.4
            if Hk < bs + 1.0:
                F.rect(0, -1.0, pw, Hk, -1.6, 0.0, 'calcare')
                F.rect(w - pw * 0.4, -1.0, w, Hk * rr.uniform(0.4, 0.8), -1.6, 0.0, 'calcare')
            else:
                T.arch_bay(F, 0.0, w, -1.0, bs, Hk, -1.6, 0.0, 'calcare', pw, 8)
                if rr.random() < 0.35:
                    F.rect(pw, -1.0, w, bs + 0.4, -1.2, -0.5, 'pietrame_s')                    # arcata tamponata
                if ring == 0 and hk > 1.2:
                    G2 = Fac(K, (p0[0], p0[1], z0 + H1), u, w, 4.0, 'calcare', rr)
                    G2.rect(0, 0.0, w, 0.4, -1.6, 0.12, 'calcare_l')
                    G2.rect(0, 0.4, pw, rr.uniform(1.5, 3.5), -1.4, 0.0, 'calcare')            # secondo ordine: solo un pilastro
            if ring == 0 and rr.random() < 0.35:
                case.append(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, math.atan2(u.y, u.x)))
    # cavea spianata e franata, arena in terra
    bm = K.bm; mi = K.mi('pietrame_s')
    n = nb * 2
    rings = []
    for j, (s, zz) in enumerate(((0.80, z0 + 4.0), (0.66, z0 + 2.2), (0.56, z0 + 0.5))):
        rings.append([bm.verts.new((*ell(2 * math.pi * k / n, s), zz + rr.uniform(-0.9, 0.5))) for k in range(n)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mi
    ar = [bm.verts.new((*ell(2 * math.pi * k / n, 0.56), z0 + 0.15)) for k in range(n)]
    f = bm.faces.new(ar); f.material_index = K.mi('terra_batt')
    # case nell'arena sparse, orientate a caso, con un vuoto (orto) da una parte
    inside = []
    tries = 0
    while len(inside) < 12 and tries < 400:
        tries += 1
        t = rr.uniform(0, 2 * math.pi); sr = math.sqrt(rr.random()) * 0.48
        if math.cos(t - 0.8) > 0.6 and sr > 0.2:
            continue
        x, y = ell(t, sr)
        if any(math.hypot(x - a, y - b) < 9.5 for a, b, _ in inside):
            continue
        inside.append((x, y, ang + rr.choice([0, math.pi / 2, math.pi, -math.pi / 2]) + rr.uniform(-0.25, 0.25)))
    return K.to_object(coll), case, inside


# ------------------------------------------------------------------ marina: scalo di legno, barche ormeggiate, acqua
def scalo(qz, at):
    rr = random.Random(37)
    K = Kit('scalo_legno')
    s0, d0, d1 = PC.SCALO
    a = Vector((*at(s0, d0), 0)); b = Vector((*at(s0, d1), 0))
    L = (b - a).length; u = (b - a).normalized(); n = u.cross(Zv)
    deck = 1.15; W = 2.4
    # pali a coppie ogni 3 m
    k = 0
    while k * 3.0 <= L:
        for sd in (-1, 1):
            p = a + u * (k * 3.0) + n * sd * (W / 2 - 0.1)
            K.cyl((p.x, p.y), 0.13, 0.12, min(qz(p.x, p.y), 0.0) - 1.5, deck + (0.6 if k % 3 == 0 else -0.05), 'legno_vecchio', 8)
        T.obox(K, a + u * (k * 3.0), n, -W / 2, W / 2, -0.1, 0.1, deck - 0.35, deck - 0.12, m='legno_vecchio')     # traversa
        k += 1
    for sd in (-1, 1):
        T.obox(K, a, u, 0.0, L, sd * (W / 2 - 0.25) - 0.09, sd * (W / 2 - 0.25) + 0.09, deck - 0.3, deck - 0.08, m='legno_vecchio')   # travi
    j = 0.0
    while j < L:
        t = rr.uniform(0.22, 0.3)
        T.obox(K, a, u, j, j + t - 0.03, -W / 2 - rr.uniform(0, 0.08), W / 2 + rr.uniform(0, 0.08), deck - 0.08, deck + rr.uniform(-0.01, 0.01), m='legno_vecchio')
        j += t
    # corde d'ormeggio verso le barche
    ob = K.to_object()
    rot = math.atan2(u.y, u.x)
    for i, (dd, side) in enumerate(((10.0, 1), (22.0, -1), (16.0, 1))):
        p = a + u * dd + n * side * 3.0
        o = T.barca(950 + i, rr.uniform(7.0, 8.5), sail=False, oars=i == 1, flag=False)
        o.location = (p.x, p.y, 0.12); o.rotation_euler = (0, 0, rot + math.pi / 2 + rr.uniform(-0.06, 0.06))
    for i, (dd, kind) in enumerate(((6.0, 'scaricatore'), (12.0, 'pescatore'), (19.0, 'popolano'))):
        p = a + u * dd + n * rr.uniform(-0.6, 0.6)
        f = T.figura(960 + i, kind); f.location = (p.x, p.y, deck); f.rotation_euler = (0, 0, rr.uniform(0, 6.28))
    print('scalo di legno: %.0f m dalla riva al mare' % L, flush=True)
    return ob


def acqua_riva(qz):
    """superficie dell'acqua nella zona della marina (sopra il mare uniforme), con attributo 'dc' per fondale e schiuma"""
    x0, x1, y0, y1, st = 180.0, 760.0, -800.0, -420.0, 2.0
    xs = np.arange(x0, x1 + 1e-6, st); ys = np.arange(y0, y1 + 1e-6, st)
    X, Y = np.meshgrid(xs, ys)
    dc = G.signed_coast(X, Y)
    nx = len(xs)
    V = np.stack([X.ravel(), Y.ravel(), np.full(X.size, 0.03)], 1).astype(np.float32)
    ii, jj = np.meshgrid(np.arange(nx - 1), np.arange(len(ys) - 1))
    a = (jj * nx + ii).ravel()
    F = np.stack([a, a + 1, a + nx + 1, a + nx], 1)
    keep = (dc[:-1, :-1].ravel() < 1.5)
    F = F[keep]
    used = np.unique(F); remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
    V = V[used]; F = remap[F]; D = dc.ravel()[used].astype(np.float32)
    me = bpy.data.meshes.new('acqua_marina')
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel().astype(np.int32))
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', (np.arange(len(F)) * 4).astype(np.int32))
    me.update(calc_edges=True)
    at = me.attributes.new('dc', 'FLOAT', 'POINT'); at.data.foreach_set('value', D)
    me.materials.append(MAT('acqua_riva'))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('acqua_marina', me))


def mare_nuovo():
    o = bpy.data.objects.get('mare')
    if o:
        o.data.materials.clear(); o.data.materials.append(MAT('mare_v2'))


# ------------------------------------------------------------------ ingresso
def aggiunte(qz, ist, drape, at):
    ob, cesp, deck = arcata(qz)
    ist('cespugli_acquedotto', 'g_sommacco', cesp)
    drape('mulattiera', PC.MULATT, 2.6, PA.m_strada(), 0.12, 2.0, 5, attr=True)
    # olivi e carrubi radi ai lati della mulattiera (non sotto le arcate)
    rr = random.Random(41); M, u, n = asse(); alberi = []
    for p in PA.densify(PC.MULATT, 13.0):
        for sd in (-1, 1):
            x, y = p[0] + sd * rr.uniform(5, 9), p[1] + sd * rr.uniform(-4, 4)
            if abs((Vector((x, y, 0)) - M).dot(n)) < 12 or rr.random() < 0.35:
                continue
            alberi.append((x, y, qz(x, y) - 0.2, rr.uniform(3.5, 5.5), rr.uniform(0, 6.28)))
    ist('olivi_mulattiera', 'g_olivo', alberi)
    orti(qz, ist)
    vita_mulattiera(qz)
    scalo(qz, at)
    acqua_riva(qz)
    mare_nuovo()
