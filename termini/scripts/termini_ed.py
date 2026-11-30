# -*- coding: utf-8 -*-
"""
Edifici, manufatti e figure di Termini (1282-1295) per la tavola del volo d'uccello del video «Duecento».
Riusa (senza modificarli) il kit di ../../palermo/scripts: edifici.py (Kit, Fac, NB, materiali), palermo_ed.py (materiali
siciliani, bandiera a pali d'Aragona, nave, terrazza, cupola, finestre), paesaggio.py (prototipi di vegetazione, istanze).
Pietra di Termini: calcare grigio-ocra (non la calcarenite dorata di Palermo); case intonacate color sabbia e ocra chiara
con tetti a coppi e qualche terrazza. Tutto ciò che non è attestato è ricostruzione (grado C, vedi ../fonti.md).
"""
import math, random, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
PAL = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'palermo', 'scripts')
if PAL not in sys.path:
    sys.path.append(PAL)
import edifici as E
import palermo_ed as P
import paesaggio as PA
import geo as G
from edifici import srgb, Kit, Fac, NB, faces_of

Z = Vector((0, 0, 1))


# ================================================================== materiali di Termini
def m_stoffa(name, c, rough=0.9):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    nz = B.noise(tc.outputs['Object'], 9.0, 4, 0.6)
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.35), srgb(c), tuple(v * 0.6 for v in srgb(c)))
    B.b.inputs['Roughness'].default_value = rough
    return B.done(col, srgb(c))


def m_pietrame(name, c1, c2, cm):
    """muratura di pietrame e conci irregolari (mura, case povere)"""
    return E.m_conci(name, srgb(c1), srgb(c2), srgb(cm), 0.38, 0.24, 0.02, 0.55, 0.55)


def m_sommacco(name):
    return P.m_fogliame(name, (52, 70, 28), (82, 96, 38), (128, 66, 40))


def m_acqua_fiume(name):
    """acqua bassa d'estate nei torrenti: verde-bruna, poco profonda, riflessi deboli"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    w1 = B.noise(tc.outputs['Object'], 0.8, 4, 0.5)
    col = B.mix(w1.outputs['Fac'], srgb((58, 64, 50)), srgb((84, 86, 66)))
    B.bump(w1.outputs['Fac'], 0.05, 0.02)
    B.b.inputs['Roughness'].default_value = 0.22
    return B.done(col, srgb((70, 74, 58)))


def m_roccia(name):
    """calcare grigio-ocra a strati, con macchie scure e licheni"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.3, 0.3, 2.4); B.L.new(obj, mp.inputs['Vector'])
    st = B.n('ShaderNodeTexNoise'); st.inputs['Scale'].default_value = 0.6; st.inputs['Detail'].default_value = 7; B.L.new(mp.outputs['Vector'], st.inputs['Vector'])
    n1 = B.noise(obj, 0.25, 6, 0.6); n2 = B.noise(obj, 2.5, 4, 0.6)
    col = B.mix(n1.outputs['Fac'], srgb((186, 176, 154)), srgb((148, 138, 118)))
    col = B.mix(B.math('MULTIPLY', st.outputs['Fac'], 0.8), col, srgb((116, 102, 82)))
    col = B.mix(B.math('MULTIPLY', B.math('GREATER_THAN', n2.outputs['Fac'], 0.62), 0.6), col, srgb((92, 96, 70)))
    B.bump(B.math('ADD', st.outputs['Fac'], n2.outputs['Fac']), 0.9, 0.3)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((170, 160, 140)))


TMY = {
    'calcare': lambda: E.m_conci('calcare', srgb((198, 184, 156)), srgb((172, 160, 134)), srgb((208, 198, 176)), 0.52, 0.30, 0.009, 0.40, 0.45),
    'calcare_l': lambda: E.m_conci('calcare_l', srgb((214, 202, 176)), srgb((196, 184, 158)), srgb((214, 206, 186)), 0.48, 0.28, 0.006, 0.25, 0.3),
    'pietrame': lambda: m_pietrame('pietrame', (184, 170, 144), (150, 138, 116), (196, 186, 164)),
    'pietrame_s': lambda: m_pietrame('pietrame_s', (164, 150, 126), (132, 120, 100), (180, 170, 150)),
    'int_te1': lambda: E.m_intonaco('int_te1', srgb((224, 208, 174)), srgb((176, 162, 136))),
    'int_te2': lambda: E.m_intonaco('int_te2', srgb((214, 190, 148)), srgb((176, 162, 136))),
    'int_te3': lambda: E.m_intonaco('int_te3', srgb((230, 220, 198)), srgb((176, 162, 136))),
    'int_te4': lambda: E.m_intonaco('int_te4', srgb((206, 178, 134)), srgb((170, 152, 124))),
    'int_te5': lambda: E.m_intonaco('int_te5', srgb((220, 200, 160)), srgb((176, 162, 136))),
    'int_te6': lambda: E.m_intonaco('int_te6', srgb((198, 184, 160)), srgb((160, 148, 126))),
    'st_giallo': lambda: m_stoffa('st_giallo', (207, 158, 50)),
    'st_rosso': lambda: m_stoffa('st_rosso', (168, 50, 42)),
    'st_rosso2': lambda: m_stoffa('st_rosso2', (140, 44, 38)),
    'st_ocra': lambda: m_stoffa('st_ocra', (186, 140, 70)),
    'st_bruno': lambda: m_stoffa('st_bruno', (110, 84, 60)),
    'st_grezzo': lambda: m_stoffa('st_grezzo', (196, 182, 150)),
    'st_bianco': lambda: m_stoffa('st_bianco', (226, 220, 204)),
    'st_verde': lambda: m_stoffa('st_verde', (84, 98, 58)),
    'st_azzurro': lambda: m_stoffa('st_azzurro', (78, 96, 120)),
    'gambeson': lambda: m_stoffa('gambeson', (196, 180, 140)),
    'pelle': lambda: E.m_flat('pelle', srgb((186, 138, 104)), 0.6),
    'capelli': lambda: E.m_flat('capelli', srgb((48, 36, 28)), 0.7),
    'scarpe': lambda: E.m_flat('scarpe', srgb((62, 44, 30)), 0.8),
    'sacco': lambda: m_stoffa('sacco', (176, 152, 110)),
    'mulo': lambda: m_stoffa('mulo', (92, 74, 60), 0.8),
    'sughero': lambda: E.m_flat('sughero', srgb((70, 56, 40)), 0.9),
    'rete': lambda: E.m_flat('rete', srgb((96, 84, 62)), 0.95),
    'sommacco': lambda: m_sommacco('sommacco'),
    'carrubo': lambda: P.m_fogliame('carrubo', (34, 56, 26), (54, 80, 34), (74, 96, 40)),
    'acqua_te': lambda: P.m_vasca('acqua_te'),
    'acqua_fiume': lambda: m_acqua_fiume('acqua_fiume'),
    'roccia': lambda: m_roccia('roccia'),
    'lastrico_te': lambda: P.m_pavimento('lastrico_te', srgb((190, 178, 152)), srgb((168, 156, 132)), srgb((140, 130, 110)), 0.5, 0.35, 0.03, 0.4, 0.5),
    'gradini': lambda: E.m_conci('gradini', srgb((200, 188, 162)), srgb((176, 164, 140)), srgb((150, 140, 120)), 0.9, 0.18, 0.012, 0.3, 0.3),
}
_prev_MAT = E.MAT


def MAT(k):
    if k in TMY:
        if k in E._M and E._M[k].name in bpy.data.materials:
            return E._M[k]
        E._M[k] = TMY[k]()
        return E._M[k]
    return _prev_MAT(k)


E.MAT = MAT
P.MAT = MAT
INT = ['int_te1', 'int_te2', 'int_te3', 'int_te4', 'int_te5', 'int_te6']


# ================================================================== geometria di base
def obox(K, O, u, a0, a1, d0, d1, zb0, zt0, zb1=None, zt1=None, m='calcare'):
    """parallelepipedo orientato: a lungo u, d lungo la normale n = u x Z (verso l'esterno), fondo e cima lineari in a"""
    zb1 = zb0 if zb1 is None else zb1; zt1 = zt0 if zt1 is None else zt1
    O = Vector((O[0], O[1], 0)); u = Vector((u[0], u[1], 0)).normalized(); n = u.cross(Z)
    mi = K.mi(m); bm = K.bm
    def v(a, d, z):
        p = O + u * a + n * d
        return bm.verts.new((p.x, p.y, z))
    b = [v(a0, d0, zb0), v(a1, d0, zb1), v(a1, d1, zb1), v(a0, d1, zb0)]
    t = [v(a0, d0, zt0), v(a1, d0, zt1), v(a1, d1, zt1), v(a0, d1, zt0)]
    fs = [b[::-1], t, (b[0], b[1], t[1], t[0]), (b[1], b[2], t[2], t[1]), (b[2], b[3], t[3], t[2]), (b[3], b[0], t[0], t[3])]
    for f in fs:
        bm.faces.new(f).material_index = mi


def sphere(K, c, r, m, sub=1, sz=1.0):
    mi = K.mi(m)
    res = bmesh.ops.create_icosphere(K.bm, subdivisions=sub, radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, sz, 1)))
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = mi; f.smooth = True


def rod(K, p0, p1, r, m, seg=6):
    p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0
    mi = K.mi(m)
    res = bmesh.ops.create_cone(K.bm, cap_ends=True, segments=seg, radius1=r, radius2=r * 0.9, depth=d.length,
                                matrix=Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = mi


def roof_gable(K, x0, y0, x1, y1, z, h, over=0.45, m='coppi', mw='int_te1'):
    """tetto a capanna: colmo lungo il lato più lungo, sporto di gronda, timpani nel materiale del muro"""
    bm = K.bm
    if (x1 - x0) >= (y1 - y0):
        ym = (y0 + y1) / 2; s = h / ((y1 - y0) / 2)
        mi = K.mi(m)
        for (ya, yb) in ((y0 - over, ym), (y1 + over, ym)):
            za = z - over * s
            f = bm.faces.new([bm.verts.new(p) for p in ((x0 - over, ya, za), (x1 + over, ya, za), (x1 + over, yb, z + h), (x0 - over, yb, z + h))])
            f.material_index = mi
        mj = K.mi(mw)
        for x in (x0, x1):
            bm.faces.new([bm.verts.new(p) for p in ((x, y0, z), (x, y1, z), (x, ym, z + h))]).material_index = mj
        K.box(x0 - over, ym - 0.14, z + h - 0.06, x1 + over, ym + 0.14, z + h + 0.1, m)
    else:
        xm = (x0 + x1) / 2; s = h / ((x1 - x0) / 2)
        mi = K.mi(m + '_y' if m == 'coppi' else m)
        for (xa, xb) in ((x0 - over, xm), (x1 + over, xm)):
            za = z - over * s
            f = bm.faces.new([bm.verts.new(p) for p in ((xa, y0 - over, za), (xa, y1 + over, za), (xb, y1 + over, z + h), (xb, y0 - over, z + h))])
            f.material_index = mi
        mj = K.mi(mw)
        for y in (y0, y1):
            bm.faces.new([bm.verts.new(p) for p in ((x0, y, z), (x1, y, z), (xm, y, z + h))]).material_index = mj
        K.box(xm - 0.14, y0 - over, z + h - 0.06, xm + 0.14, y1 + over, z + h + 0.1, m + '_y' if m == 'coppi' else m)


def roof_shed(K, x0, y0, x1, y1, z, h, over=0.4, m='coppi', mw='int_te1'):
    """tetto a una falda che scende verso -Y (fronte)"""
    bm = K.bm; s = h / (y1 - y0)
    mi = K.mi(m)
    f = bm.faces.new([bm.verts.new(p) for p in ((x0 - over, y0 - over, z - over * s), (x1 + over, y0 - over, z - over * s),
                                                (x1 + over, y1 + over * 0.3, z + h + over * 0.3 * s), (x0 - over, y1 + over * 0.3, z + h + over * 0.3 * s))])
    f.material_index = mi
    mj = K.mi(mw)
    for x in (x0, x1):
        bm.faces.new([bm.verts.new(p) for p in ((x, y0, z), (x, y1, z), (x, y1, z + h))]).material_index = mj
    K.box(x0, y1 - 0.3, z, x1, y1, z + h, mw)


def arch_bay(F, a0, a1, b0, bs, H, d0, d1, m, pier=1.0, seg=8):
    """campata ad arco a tutto sesto: due piedritti e il muro sopra l'arco (luce fra a0+pier e a1)"""
    F.rect(a0, b0, a0 + pier, H, d0, d1, m)
    al, ar = a0 + pier, a1
    r = (ar - al) / 2
    pts = E.arcpts(((al + ar) / 2, bs), r, math.pi, 0.0, seg) + [(ar, H), (al, H)]
    F.poly(pts, d0, d1, m)
    if b0 < bs:
        pass


def win_tonda(F, a, b, w, h, m='calcare_l', t=0.16):
    """finestrella a tutto sesto con ghiera"""
    r = w / 2
    F.dark([(a - r, b), (a + r, b)] + E.arcpts((a, b + h - r), r, 0.0, math.pi, 8)[0:] + [(a - r, b)][0:0])
    F.conci((a, b + h - r), r, t, 0.0, 0.07, m, 5)


def portale_tondo(F, a, w, h, m='calcare_l', ghiere=2):
    r = w / 2; bs = h - r
    F.dark([(a - r, 0.0), (a + r, 0.0)] + E.arcpts((a, bs), r, 0.0, math.pi, 12))
    for g in range(ghiere):
        F.conci((a, bs), r + g * 0.32, 0.3, 0.0, 0.1 + g * 0.08, m, 9)
        F.rect(a - r - (g + 1) * 0.32, 0.0, a - r - g * 0.32, bs, 0.0, 0.1 + g * 0.08, m)
        F.rect(a + r + g * 0.32, 0.0, a + r + (g + 1) * 0.32, bs, 0.0, 0.1 + g * 0.08, m)
    F.rect(a - r + 0.05, 0.0, a + r - 0.05, bs, -0.05, 0.02, 'legno')


def merlatura(F, a0, a1, b, m='calcare', d0=-0.55, d1=0.0):
    F.merli(a0, a1, b, m, d0, d1, 0.85, 0.65, 1.05, 1.0)


def faces_rot(K, O, ang, w, d, H, m, rr=None):
    """le quattro facce (in senso antiorario) di un blocco ruotato di ang (radianti) con angolo in O"""
    u = Vector((math.cos(ang), math.sin(ang), 0)); v = Vector((-math.sin(ang), math.cos(ang), 0))
    O = Vector((O[0], O[1], 0))
    return [Fac(K, O, u, w, H, m, rr), Fac(K, O + u * w, v, d, H, m, rr), Fac(K, O + u * w + v * d, -u, w, H, m, rr), Fac(K, O + v * d, -v, d, H, m, rr)]


def torre_ruotata(K, O, ang, w, d, z0, H, rr, m='calcare', merli=True, aperture=True, base=8.0):
    """torre quadra di pietra a z0 (piede sepolto di base metri), merlata"""
    u = Vector((math.cos(ang), math.sin(ang), 0)); v = Vector((-math.sin(ang), math.cos(ang), 0))
    O = Vector((O[0], O[1], 0))
    corners = [O, O + u * w, O + u * w + v * d, O + v * d]
    bm = K.bm; mi = K.mi(m)
    b = [bm.verts.new((c.x, c.y, z0 - base)) for c in corners]; t = [bm.verts.new((c.x, c.y, z0 + H)) for c in corners]
    for f in (b[::-1], t, (b[0], b[1], t[1], t[0]), (b[1], b[2], t[2], t[1]), (b[2], b[3], t[3], t[2]), (b[3], b[0], t[0], t[3])):
        bm.faces.new(f).material_index = mi
    for F in faces_rot(K, O, ang, w, d, H, m, rr):
        F.O = F.O + Z * z0
        if aperture:
            P.feritoia(F, F.w / 2, H * 0.35, 0.28, 1.4)
            if H > 12:
                P.feritoia(F, F.w / 2, H * 0.65, 0.28, 1.4)
        F.rect(-0.08, H - 0.3, F.w + 0.08, H, 0, 0.16, 'calcare_l')
        if merli:
            merlatura(F, -0.08, F.w + 0.08, H, m)
    c = O + (u * w + v * d) / 2
    K.box(c.x - w * 0.45, c.y - d * 0.45, z0 + H - 0.05, c.x + w * 0.45, c.y + d * 0.45, z0 + H + 0.05, 'terra_batt')


# ================================================================== mura su terreno
def mura_linea(K, pts, zf, H=7.5, t=2.2, step=6.0, closed=False, rr=None, m='pietrame', merli=True, base=6.0, skip=None):
    """mura che seguono il terreno: tratti brevi con cima inclinata, parapetto e merli sul lato esterno (destra del verso)"""
    rr = rr or random.Random(3)
    P_ = list(pts) + ([pts[0]] if closed else [])
    walk = []
    acc = 0.0
    for (ax, ay), (bx, by) in zip(P_[:-1], P_[1:]):
        L = math.hypot(bx - ax, by - ay); u = ((bx - ax) / L, (by - ay) / L)
        n = max(1, int(math.ceil(L / step)))
        for k in range(n):
            a0 = L * k / n; a1 = L * (k + 1) / n
            s_mid = acc + (a0 + a1) / 2
            if skip and any(s0 <= s_mid <= s1 for s0, s1 in skip):
                continue
            pa = (ax + u[0] * a0, ay + u[1] * a0); pb = (ax + u[0] * a1, ay + u[1] * a1)
            za = zf(*pa); zb = zf(*pb)
            obox(K, (ax, ay), u, a0, a1 + 0.02, -t, 0.0, min(za, zb) - base, za + H, None, zb + H, m)
            if merli:
                obox(K, (ax, ay), u, a0, a1 + 0.02, -0.5, 0.15, za + H, za + H + 1.0, zb + H, zb + H + 1.0, m)
                nm = max(1, int(round((a1 - a0) / 1.5)))
                for j in range(nm):
                    c0 = a0 + (a1 - a0) * j / nm + 0.3; c1 = c0 + 0.85
                    zc = za + (zb - za) * ((c0 + c1) / 2 - a0) / (a1 - a0)
                    obox(K, (ax, ay), u, c0, c1, -0.5, 0.15, zc + H + 0.95, zc + H + 2.0, m=m)
            walk.append(((pa[0] + pb[0]) / 2 - u[1] * t * 0.5, (pa[1] + pb[1]) / 2 + u[0] * t * 0.5, (za + zb) / 2 + H, math.atan2(u[1], u[0])))
        acc += L
    return walk


def lungo(pts, s):
    """punto e direzione all'ascissa s lungo la polilinea"""
    acc = 0.0
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        L = math.hypot(bx - ax, by - ay)
        if acc + L >= s:
            t = (s - acc) / L
            return (ax + (bx - ax) * t, ay + (by - ay) * t), math.atan2(by - ay, bx - ax)
        acc += L
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    return (bx, by), math.atan2(by - ay, bx - ax)


def plen(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:]))


def torre_mura(seed, w=6.5, H=11.0, coll=None, name=None):
    """torre quadra delle mura (oggetto con origine al piede, faccia esterna verso -Y)"""
    rr = random.Random(seed)
    K = Kit(name or 'torre_mura_%d' % seed)
    torre_ruotata(K, (-w / 2, -w + 1.5), 0.0, w, w, 0.0, H, rr, 'pietrame', base=10.0)
    return K.to_object(coll)


def porta_città(seed, H=12.0, flag=True, coll=None, name=None):
    """porta urbana: torre-porta quadra con fornice a tutto sesto, merli, bandiera a pali d'Aragona (C)"""
    rr = random.Random(seed)
    K = Kit(name or 'porta_%d' % seed)
    w, d = 9.0, 8.0
    K.box(-w / 2, -d + 2.0, -10.0, w / 2, 2.0, H, 'pietrame')
    for i, F in enumerate(faces_of(K, -w / 2, -d + 2.0, w / 2, 2.0, H, 'pietrame', rr)):
        if i in (0, 2):
            portale_tondo(F, w / 2, 3.6, 5.2, 'calcare_l', 1)
            P.feritoia(F, w / 2, 7.6, 0.3, 1.4)
        F.rect(-0.08, H - 0.3, F.w + 0.08, H, 0, 0.16, 'calcare_l')
        merlatura(F, -0.08, F.w + 0.08, H, 'pietrame')
    K.box(-w / 2 + 0.5, -d + 2.5, H - 0.05, w / 2 - 0.5, 1.5, H + 0.05, 'terra_batt')
    if flag:
        P.bandiera(K, (w / 2 - 1.0, 1.0, H + 1.0), 5.0, 2.4, 1.6, math.radians(200))
    return K.to_object(coll)


# ================================================================== castello (ricostruzione C)
CAST = [(-34, -8), (-16, -20), (14, -24), (34, -12), (32, 6), (12, 22), (-20, 24), (-38, 10)]


def castello(zf, coll=None):
    """recinto irregolare sul ciglio della rupe, tre torri quadre, mastio quadro sul punto più alto, porta a sud,
    sala con tetto a coppi, cisterna; niente bastioni né torrioni tondi. Ritorna (oggetto, punti del cammino di ronda)"""
    rr = random.Random(82)
    K = Kit('castello')
    z0 = G.RUPE_Z if hasattr(G, 'RUPE_Z') else 104.0     # 28/11: rupe a 83 m (DEM), prima 104 m
    walk = mura_linea(K, CAST, lambda x, y: z0, H=8.0, t=2.4, step=5.0, closed=True, rr=rr, m='calcare', base=14.0,
                      skip=[(33.0, 40.5)])
    # piano del cammino di ronda (terra battuta sulla cresta)
    # torri agli angoli
    for (x, y, a, w) in ((-16, -20, -0.6, 7.0), (34, -12, 0.5, 7.0), (-38, 10, 2.2, 6.5)):
        torre_ruotata(K, (x - w / 2, y - w / 2), a, w, w, z0, 11.0, rr, 'calcare', base=14.0)
    # porta a sud (torre-porta fra le prime due torri), con fornice e bandiera
    gx, gy = -1.0, -22.0
    ang = math.atan2(-24 + 20, 14 + 16)
    u = Vector((math.cos(ang), math.sin(ang), 0))
    O = Vector((gx, gy, 0)) - u * 4.0 + u.cross(Z) * 2.0
    torre_ruotata(K, O, ang, 8.0, 6.5, z0, 11.5, rr, 'calcare', aperture=False, base=14.0)
    F = Fac(K, O + Z * z0, u, 8.0, 11.5, 'calcare', rr)
    portale_tondo(F, 4.0, 3.2, 4.8, 'calcare_l', 2)
    P.feritoia(F, 4.0, 7.4, 0.3, 1.3)
    # mastio quadro sul punto più alto (nord-est, sopra il mare)
    mx0, my0, mw, mh = 6.0, -3.0, 11.0, 18.0      # 28/11: mastio 18 m (prima 22 m)
    K.box(mx0, my0, z0 - 14, mx0 + mw, my0 + mw, z0 + mh, 'calcare')
    for i, F in enumerate(faces_of(K, mx0, my0, mx0 + mw, my0 + mw, mh, 'calcare', rr)):
        F.O = F.O + Z * z0
        F.side([(0, 0), (0.8, 0), (0.0, 3.5)], 0, F.w, 'calcare')
        P.feritoia(F, F.w / 2, 6.0, 0.3, 1.5)
        win_tonda(F, F.w / 2, 12.5, 0.9, 1.8)
        if i == 3:
            F.dark([(F.w / 2 - 0.6, 9.0), (F.w / 2 + 0.6, 9.0), (F.w / 2 + 0.6, 11.0), (F.w / 2 - 0.6, 11.0)])
        F.rect(-0.1, mh - 0.35, F.w + 0.1, mh, 0, 0.2, 'calcare_l')
        merlatura(F, -0.1, F.w + 0.1, mh, 'calcare')
    K.box(mx0 + 0.6, my0 + 0.6, z0 + mh - 0.05, mx0 + mw - 0.6, my0 + mw - 0.6, z0 + mh + 0.05, 'terra_batt')
    P.bandiera(K, (mx0 + mw / 2, my0 + mw / 2, z0 + mh), 7.0, 3.2, 2.1, math.radians(195))
    # scala di legno al mastio (ingresso rialzato) e sala con tetto a coppi lungo il muro nord
    for s in range(14):
        K.box(mx0 - 1.6 - s * 0.0, my0 + 3.0 + s * 0.42, z0 + s * 0.68, mx0, my0 + 3.42 + s * 0.42, z0 + s * 0.68 + 0.12, 'legno')
    K.box(-24, 9, z0 - 2, -4, 17, z0 + 6.0, 'calcare')
    for F in faces_of(K, -24, 9, -4, 17, 6.0, 'calcare', rr)[:1]:
        F.O = F.O + Z * z0
        for k in range(4):
            win_tonda(F, 2.5 + k * 5.0, 2.6, 0.7, 1.4)
        F.dark([(9.4, 0.0), (10.6, 0.0), (10.6, 2.2), (9.4, 2.2)])
    roof_gable(K, -24, 9, -4, 17, z0 + 6.0, 2.4, 0.4, 'coppi', 'calcare')
    # cappella del castello
    K.box(-30, -6, z0 - 2, -22, 4, z0 + 5.5, 'calcare')
    roof_gable(K, -30, -6, -22, 4, z0 + 5.5, 2.2, 0.35, 'coppi', 'calcare')
    # cisterna (vera da pozzo) e cortile in terra battuta
    K.cyl((-8, -6), 0.9, 0.9, z0, z0 + 0.9, 'calcare_l', 12)
    K.cyl((-8, -6), 0.65, 0.65, z0 + 0.88, z0 + 0.92, 'vano', 12)
    me = None
    return K.to_object(coll), walk


# ================================================================== San Giacomo, chiesa madre (B; forma C)
def san_giacomo(coll=None):
    """tre navate su colonne con archi a tutto sesto, abside, torre medievale merlata come campanile.
    Locale: facciata su y = 0 verso -Y, abside a +Y."""
    rr = random.Random(90)
    K = Kit('san_giacomo')
    W, L = 17.0, 33.0
    ha, hn = 7.2, 12.5
    xa0, xa1 = 5.0, 12.0                         # navata centrale
    K.box(0, 0, -8, W, L, ha, 'calcare')
    K.box(xa0, 0, ha, xa1, L, hn, 'calcare')
    # facciata
    F = Fac(K, (0, 0, 0), (1, 0, 0), W, hn, 'calcare', rr)
    portale_tondo(F, W / 2, 2.6, 4.4, 'calcare_l', 3)
    for a in (2.5, W - 2.5):
        portale_tondo(F, a, 1.5, 3.0, 'calcare_l', 1)
    win_tonda(F, W / 2, 8.6, 1.2, 2.2)
    F.rect(xa0 - 0.05, ha - 0.25, xa1 + 0.05, ha, 0, 0.12, 'calcare_l')
    # timpano della navata centrale e falde delle navate laterali in facciata
    roof_gable(K, xa0, -0.01, xa1, L, hn, 2.6, 0.4, 'coppi_y' if False else 'coppi', 'calcare')
    roof_shed_x(K, 0, 0, xa0, L, ha, hn - ha - 0.6, side=-1)
    roof_shed_x(K, xa1, 0, W, L, ha, hn - ha - 0.6, side=1)
    # fianchi: finestre a tutto sesto nelle navate e nel cleristorio, cornice ad archetti
    for side, (Ox, u) in enumerate(((W, (0, 1, 0)), (0, (0, -1, 0)))):
        y0 = 0 if side == 0 else L
        G = Fac(K, (Ox, y0, 0), u, L, ha, 'calcare', rr)
        for k in range(6):
            win_tonda(G, 3.0 + k * 5.4, 3.2, 0.8, 1.7)
        for k in range(int(L / 1.1)):
            G.conci((0.55 + k * 1.1, ha - 0.75), 0.42, 0.1, 0.0, 0.08, 'calcare_l', 3)
        G2 = Fac(K, (xa1 if side == 0 else xa0, y0, 0), u, L, hn, 'calcare', rr)
        for k in range(6):
            win_tonda(G2, 3.0 + k * 5.4, ha + 1.6, 0.7, 1.5)
    # abside semicircolare
    seg = 14
    r = (xa1 - xa0) / 2 + 0.6
    cx = W / 2
    pts = [(cx + r * math.cos(math.pi * k / seg), L + r * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
    K.prism(pts, lambda p, q, e: Vector((p, q, e)), -8, ha + 1.5, 'calcare')
    bm = K.bm; mi = K.mi('coppi')
    top = bm.verts.new((cx, L, ha + 4.0))
    ring = [bm.verts.new((p[0] + (p[0] - cx) * 0.08, p[1] + (p[1] - L) * 0.08, ha + 1.4)) for p in pts]
    for a, b in zip(ring[:-1], ring[1:]):
        bm.faces.new((a, b, top)).material_index = mi
    for k in range(1, seg, 3):
        t = math.pi * (k + 0.5) / seg
        G = Fac(K, (cx + (r + 0.01) * math.cos(t), L + (r + 0.01) * math.sin(t), 0), (-math.sin(t), math.cos(t), 0), 1, 1, 'calcare')
        G.n = Vector((math.cos(t), math.sin(t), 0))
        G.dark([(-0.3, 3.2), (0.3, 3.2), (0.3, 5.0), (-0.3, 5.0)])
    # torre campanaria merlata (medievale) sull'angolo sinistro della facciata
    tw, th = 6.4, 25.0
    tx0, ty0 = -tw - 0.2, 0.0
    K.box(tx0, ty0, -8, tx0 + tw, ty0 + tw, th, 'calcare')
    for i, G in enumerate(faces_of(K, tx0, ty0, tx0 + tw, ty0 + tw, th, 'calcare', rr)):
        P.feritoia(G, tw / 2, 6.0, 0.28, 1.4)
        win_tonda(G, tw / 2, 11.0, 0.8, 1.6)
        # cella campanaria: bifora a tutto sesto
        for a in (tw / 2 - 0.85, tw / 2 + 0.85):
            win_tonda(G, a, th - 6.2, 1.2, 2.8)
        G.rect(tw / 2 - 0.12, th - 6.2, tw / 2 + 0.12, th - 4.0, 0.0, 0.12, 'calcare_l')
        G.rect(-0.08, th - 0.3, tw + 0.08, th, 0, 0.16, 'calcare_l')
        merlatura(G, -0.08, tw + 0.08, th, 'calcare')
        if i == 0:
            G.rect(-0.05, 3.6, tw + 0.05, 3.85, 0, 0.1, 'calcare_l')
    K.box(tx0 + 0.5, ty0 + 0.5, th - 0.05, tx0 + tw - 0.5, ty0 + tw - 0.5, th + 0.05, 'terra_batt')
    # sagrato lastricato
    K.box(-8, -9, -0.6, W + 2, 0.0, 0.05, 'lastrico_te')
    return K.to_object(coll)


def roof_shed_x(K, x0, y0, x1, y1, z, h, side=1):
    """falda delle navate laterali: alta verso la navata centrale; side=+1 navata a destra (scende verso +X)"""
    bm = K.bm; mi = K.mi('coppi_y'); o = 0.4
    if side > 0:
        pts = ((x0, y0 - o, z + h), (x1 + o, y0 - o, z - o * h / (x1 - x0)), (x1 + o, y1 + o, z - o * h / (x1 - x0)), (x0, y1 + o, z + h))
    else:
        pts = ((x0 - o, y0 - o, z - o * h / (x1 - x0)), (x1, y0 - o, z + h), (x1, y1 + o, z + h), (x0 - o, y1 + o, z - o * h / (x1 - x0)))
    bm.faces.new([bm.verts.new(p) for p in pts]).material_index = mi
    mj = K.mi('calcare')
    for y in (y0, y1):
        if side > 0:
            bm.faces.new([bm.verts.new(p) for p in ((x0, y, z), (x1, y, z), (x0, y, z + h))]).material_index = mj
        else:
            bm.faces.new([bm.verts.new(p) for p in ((x0, y, z), (x1, y, z), (x1, y, z + h))]).material_index = mj


def torre_saccari(coll=None):
    """torre quadra massiccia di origine arabo-normanna (B), a conci, merlata"""
    rr = random.Random(17)
    K = Kit('torre_saccari')
    w, h = 9.0, 21.0
    K.box(0, 0, -10, w, w, h, 'calcare')
    for i, F in enumerate(faces_of(K, 0, 0, w, w, h, 'calcare', rr)):
        F.side([(0, 0), (0.6, 0), (0.0, 2.5)], 0, F.w, 'calcare')
        P.feritoia(F, w / 2, 5.5, 0.3, 1.5)
        win_tonda(F, w / 2, 10.5, 0.9, 1.8)
        for a in (w / 2 - 1.0, w / 2 + 1.0):
            win_tonda(F, a, h - 5.5, 1.1, 2.4)
        F.rect(-0.1, h - 0.35, F.w + 0.1, h, 0, 0.2, 'calcare_l')
        merlatura(F, -0.1, F.w + 0.1, h, 'calcare')
        if i == 0:
            portale_tondo(F, w / 2, 1.6, 3.0, 'calcare_l', 1)
    K.box(0.5, 0.5, h - 0.05, w - 0.5, w - 0.5, h + 0.05, 'terra_batt')
    return K.to_object(coll)


def chiesetta_te(seed, coll=None, name=None):
    """chiesa piccola a navata unica: tetto a coppi, campanile a vela, abside, portale a tutto sesto (C)"""
    rr = random.Random(seed)
    K = Kit(name or 'chiesetta_te_%d' % seed)
    w, d, h = rr.uniform(7.5, 9.5), rr.uniform(13, 17), rr.uniform(6.5, 8.0)
    m = rr.choice(['calcare', 'int_te3', 'calcare'])
    K.box(0, 0, -6, w, d, h, m)
    F = Fac(K, (0, 0, 0), (1, 0, 0), w, h, m, rr)
    portale_tondo(F, w / 2, 1.8, 3.4, 'calcare_l', 2)
    win_tonda(F, w / 2, 5.0, 0.6, 1.0)
    for G in faces_of(K, 0, 0, w, d, h, m, rr)[1::2]:
        for k in range(3):
            win_tonda(G, G.w * (k + 1) / 4, 3.4, 0.5, 1.2)
    roof_gable(K, 0, -0.01, w, d, h, 2.4, 0.35, 'coppi', m)
    K.box(w / 2 - 1.4, -0.3, h + 1.6, w / 2 + 1.4, 0.5, h + 5.0, m)
    G = Fac(K, (w / 2 - 1.4, -0.3, 0), (1, 0, 0), 2.8, h + 5.0, m, rr)
    G.dark([(0.8, h + 2.3), (2.0, h + 2.3)] + E.arcpts((1.4, h + 3.6), 0.6, 0.0, math.pi, 6))
    r = w * 0.3
    pts = [(w / 2 + r * math.cos(math.pi * k / 10), d + r * math.sin(math.pi * k / 10)) for k in range(11)]
    K.prism(pts, lambda p, q, e: Vector((p, q, e)), -6, h - 1.2, m)
    return K.to_object(coll)


# ================================================================== case di Termini (prototipi per le istanze)
def casa_te(seed, w=8.0, d=9.0, h=6.6, roof='capanna', detail=False, coll=None, name=None):
    """casa in pietrame intonacato: 1-2 piani, porta e finestrelle, tetto a coppi a una o due falde o terrazza;
    piede sepolto di 7 m per i pendii. Origine nell'angolo (0, 0), fronte verso -Y."""
    rr = random.Random(seed)
    K = Kit(name or 'casa_te_%d' % seed)
    m = rr.choice(INT + ['pietrame', 'int_te1', 'int_te3'])
    K.box(0, 0, -16, w, d, h, m)
    K.box(-0.04, -0.04, -16, w + 0.04, d + 0.04, 0.5, 'pietrame_s')
    fl = 2 if h > 5.5 else 1
    for i, F in enumerate(faces_of(K, 0, 0, w, d, h, m, rr)):
        if i == 0:
            pa = rr.uniform(1.2, F.w - 1.2)
            if rr.random() < 0.5:
                F.dark([(pa - 0.6, 0.0), (pa + 0.6, 0.0)] + E.arcpts((pa, 1.7), 0.6, 0.0, math.pi, 5))
            else:
                F.dark([(pa - 0.55, 0.0), (pa + 0.55, 0.0), (pa + 0.55, 2.2), (pa - 0.55, 2.2)])
                F.rect(pa - 0.75, 2.2, pa + 0.75, 2.45, 0, 0.08, 'calcare_l')
            if rr.random() < 0.4 and F.w > 6:
                ba = pa + 2.6 if pa < F.w / 2 else pa - 2.6
                F.dark([(ba - 0.9, 0.0), (ba + 0.9, 0.0)] + E.arcpts((ba, 1.6), 0.9, 0.0, math.pi, 6))
            for f in range(1, fl):
                for k in range(rr.choice([1, 2, 2])):
                    a = F.w * (k + 1) / 3 + rr.uniform(-0.3, 0.3)
                    F.dark([(a - 0.35, f * 3.2 + 0.8), (a + 0.35, f * 3.2 + 0.8), (a + 0.35, f * 3.2 + 1.9), (a - 0.35, f * 3.2 + 1.9)])
                    if detail:
                        F.rect(a - 0.5, f * 3.2 + 0.7, a + 0.5, f * 3.2 + 0.8, 0, 0.1, 'calcare_l')
        elif rr.random() < 0.6:
            for f in range(fl):
                a = rr.uniform(1.0, F.w - 1.0)
                F.dark([(a - 0.25, f * 3.2 + 1.2), (a + 0.25, f * 3.2 + 1.2), (a + 0.25, f * 3.2 + 1.9), (a - 0.25, f * 3.2 + 1.9)])
    if roof == 'capanna':
        roof_gable(K, 0, 0, w, d, h, min(w, d) * 0.2, 0.4, 'coppi', m)
    elif roof == 'falda':
        roof_shed(K, 0, 0, w, d, h, d * 0.18, 0.4, 'coppi', m)
    else:
        P.terrazza(K, 0, 0, w, d, h, m, 0.7, 0.28, 'int_te3')
        if rr.random() < 0.5:
            for (px, py) in ((w * 0.3, d * 0.3), (w * 0.75, d * 0.3), (w * 0.3, d * 0.75), (w * 0.75, d * 0.75)):
                K.box(px - 0.06, py - 0.06, h, px + 0.06, py + 0.06, h + 2.2, 'legno')
            K.box(w * 0.28, d * 0.28, h + 2.2, w * 0.77, d * 0.77, h + 2.26, 'foglia_vite')
    # scala esterna in pietra verso il piano alto
    if fl == 2 and rr.random() < 0.4:
        G = Fac(K, (w, 0, 0), (0, 1, 0), d, h, m, rr)
        for s in range(12):
            G.rect(0.5 + s * 0.3, 0, 0.8 + s * 0.3, (s + 1) * 0.27, 0.0, 1.0, 'pietrame_s')
    if rr.random() < 0.5:
        E.comignolo(K, w * rr.uniform(0.2, 0.8), d * rr.uniform(0.3, 0.7), h + (min(w, d) * 0.1 if roof == 'capanna' else 0.4), m)
    return K.to_object(coll)


def casa_torre_te(seed, coll=None, name=None):
    rr = random.Random(seed)
    K = Kit(name or 'casatorre_te_%d' % seed)
    w, h = 6.5, rr.uniform(13, 16)
    K.box(0, 0, -7, w, w, h, 'calcare')
    for i, F in enumerate(faces_of(K, 0, 0, w, w, h, 'calcare', rr)):
        if i == 0:
            portale_tondo(F, w / 2, 1.3, 2.6, 'calcare_l', 1)
        P.feritoia(F, w / 2, 5.0, 0.28, 1.2)
        win_tonda(F, w / 2, h - 5.0, 1.0, 1.9)
        F.rect(-0.08, h - 0.3, F.w + 0.08, h, 0, 0.15, 'calcare_l')
        merlatura(F, -0.08, F.w + 0.08, h, 'calcare')
    K.box(0.4, 0.4, h - 0.05, w - 0.4, w - 0.4, h + 0.05, 'int_te3')
    return K.to_object(coll)


# ================================================================== anfiteatro romano in rovina (A; stato C)
def anfiteatro(cx, cy, z0, ang=math.radians(32), coll=None, seed=5):
    """ellisse 87 x 58 m, due anelli di arcate su pilastri, crolli e lacune; restituisce (oggetto, posti per le case)"""
    rr = random.Random(seed)
    K = Kit('anfiteatro')
    A, B = 43.5, 29.0
    nb = 52
    ca, sa = math.cos(ang), math.sin(ang)
    def ell(t, s):
        x, y = A * s * math.cos(t), B * s * math.sin(t)
        return (cx + x * ca - y * sa, cy + x * sa + y * ca)
    # profilo di rovina: altezza per campata (0 = sparita)
    hts = []
    state = 1.0
    for k in range(nb):
        if rr.random() < 0.18:
            state = rr.choice([0.0, 0.35, 0.6, 1.0, 1.0, 1.6])
        hts.append(state)
    case = []
    for ring, s, H1, pw in ((0, 1.0, 9.0, 1.4), (1, 0.82, 7.0, 1.2)):
        for k in range(nb):
            t0 = 2 * math.pi * k / nb; t1 = 2 * math.pi * (k + 1) / nb
            p0 = ell(t0, s); p1 = ell(t1, s)
            u = Vector((p1[0] - p0[0], p1[1] - p0[1], 0)); w = u.length; u.normalize()
            F = Fac(K, (p0[0], p0[1], z0), u, w, H1, 'calcare', rr)
            hk = hts[k] if ring == 0 else min(1.0, hts[(k + 2) % nb] + 0.3)
            if hk <= 0.01:
                F.rect(0, -1.0, pw, 1.0 + rr.random() * 1.5, -1.6, 0.0, 'calcare')
                if ring == 0:
                    case.append(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, math.atan2(u.y, u.x)))
                continue
            Hk = H1 * min(1.0, hk)
            bs = 4.6 if ring == 0 else 3.6
            if Hk < bs + 1.0:
                F.rect(0, -1.0, pw, Hk, -1.6, 0.0, 'calcare')
                F.rect(w - pw * 0.4, -1.0, w, Hk * 0.7, -1.6, 0.0, 'calcare')
            else:
                arch_bay(F, 0.0, w, -1.0, bs, Hk, -1.6, 0.0, 'calcare', pw, 8)
                if ring == 0 and hk > 1.2:
                    # secondo ordine conservato a tratti
                    G = Fac(K, (p0[0], p0[1], z0 + H1), u, w, 5.5, 'calcare', rr)
                    G.rect(0, 0.0, w, 0.45, -1.6, 0.12, 'calcare_l')
                    arch_bay(G, 0.0, w, 0.45, 2.6, 5.0, -1.4, 0.0, 'calcare', pw, 6)
            if ring == 0 and rr.random() < 0.45:
                case.append(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, math.atan2(u.y, u.x)))
    # cavea: terrapieno a gradoni in rovina fra i due anelli, arena in terra
    bm = K.bm; mi = K.mi('pietrame_s')
    n = nb * 2
    rings = []
    for j, (s, zz) in enumerate(((0.80, z0 + 6.0), (0.66, z0 + 3.5), (0.56, z0 + 0.6))):
        rings.append([bm.verts.new((*ell(2 * math.pi * k / n, s), zz + rr.uniform(-0.6, 0.4))) for k in range(n)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])).material_index = mi
    ar = [bm.verts.new((*ell(2 * math.pi * k / n, 0.56), z0 + 0.15)) for k in range(n)]
    f = bm.faces.new(ar); f.material_index = K.mi('terra_batt')
    # case dentro l'arena (quartiere medievale che ne ricalca la forma)
    inside = []
    for k in range(10):
        t = 2 * math.pi * k / 10 + rr.uniform(-0.1, 0.1)
        x, y = ell(t, 0.42)
        inside.append((x, y, t + ang + math.pi / 2))
    return K.to_object(coll), case, inside


# ================================================================== bagni termali (A per l'uso; aspetto C)
def bagni(coll=None):
    """due bagni: rotonda romana con cupola intonacata (sulle strutture circolari) e bagno rettangolare a volta
    con cupolette forate (età araba). Locale, origine al centro della rotonda."""
    rr = random.Random(31)
    K = Kit('bagni')
    # rotonda
    K.cyl((0, 0), 7.2, 7.2, -4, 4.5, 'pietrame', 28)
    K.cyl((0, 0), 7.5, 7.5, 4.3, 4.8, 'calcare_l', 28)
    P.cupola(K, 0, 0, 4.8, 6.6, 'int_te3', 0.0, 'calcare', 0, 0.05, 24, None, False)
    for k in range(6):
        t = 2 * math.pi * (k + 0.5) / 6
        F = Fac(K, (7.21 * math.cos(t), 7.21 * math.sin(t), 0), (-math.sin(t), math.cos(t), 0), 1, 1, 'pietrame')
        F.n = Vector((math.cos(t), math.sin(t), 0))
        if k == 4:
            F.dark([(-0.7, 0.0), (0.7, 0.0)] + E.arcpts((0, 1.8), 0.7, 0.0, math.pi, 6))
        else:
            F.dark([(-0.3, 2.4), (0.3, 2.4), (0.3, 3.4), (-0.3, 3.4)])
    # bagno rettangolare a volta (a sud-est)
    ox, oy = 9.0, -27.0
    w, d, h = 10.0, 19.0, 4.6
    K.box(ox, oy, -4, ox + w, oy + d, h, 'int_te1')
    bm = K.bm; mi = K.mi('int_te3')
    seg = 10
    for k in range(seg):
        a0 = math.pi * k / seg; a1 = math.pi * (k + 1) / seg
        pts = []
        for a in (a0, a1):
            pts.append((ox + w / 2 - (w / 2) * math.cos(a), h + (w / 2) * 0.55 * math.sin(a)))
        (x0, z0), (x1, z1) = pts
        bm.faces.new([bm.verts.new(p) for p in ((x0, oy, z0), (x1, oy, z1), (x1, oy + d, z1), (x0, oy + d, z0))]).material_index = mi
    for j in range(3):
        P.cupola(K, ox + w / 2, oy + 3.5 + j * 6.0, h + w * 0.27, 1.6, 'int_te3', 0.0, 'calcare', 0, 0.05, 12, None, False)
        for q in range(5):
            t = 2 * math.pi * q / 5
            K.cyl((ox + w / 2 + 1.0 * math.cos(t), oy + 3.5 + j * 6.0 + 1.0 * math.sin(t)), 0.13, 0.13, h + w * 0.27 + 1.1, h + w * 0.27 + 1.4, 'vano', 6)
    for G in faces_of(K, ox, oy, ox + w, oy + d, h, 'int_te1', rr):
        G.dark([(G.w / 2 - 0.6, 0.0), (G.w / 2 + 0.6, 0.0)] + E.arcpts((G.w / 2, 1.8), 0.6, 0.0, math.pi, 6))
    # vasca all'aperto fra i due edifici con vapore d'acqua calda (riflessi)
    K.box(-3.0, -15.0, -0.2, 6.0, -8.5, 0.35, "calcare_l")
    K.box(-2.5, -14.5, 0.0, 5.5, -9.0, 0.25, "acqua_te")
    return K.to_object(coll)


# ================================================================== marina: magazzini, sacchi, barche
def magazzino(seed, coll=None, name=None):
    rr = random.Random(seed)
    K = Kit(name or 'magazzino_%d' % seed)
    w, d, h = rr.uniform(24, 32), rr.uniform(8.5, 10.0), rr.uniform(4.8, 5.6)
    m = rr.choice(['pietrame', 'pietrame', 'int_te6'])
    K.box(0, 0, -5, w, d, h, m)
    F = Fac(K, (0, 0, 0), (1, 0, 0), w, h, m, rr)
    n = int(w / 6.5)
    for k in range(n):
        a = (k + 0.5) * w / n
        F.dark([(a - 1.2, 0.0), (a + 1.2, 0.0)] + E.arcpts((a, 2.2), 1.2, 0.0, math.pi, 8))
        F.conci((a, 2.2), 1.2, 0.28, 0.0, 0.1, 'calcare_l', 7)
        P.feritoia(F, a + 2.0, 3.4, 0.25, 0.8)
    roof_gable(K, 0, 0, w, d, h, 2.0, 0.5, 'coppi', m)
    return K.to_object(coll)


def sacchi(seed, n=20, coll=None, name=None, area=(4.0, 3.0)):
    rr = random.Random(seed)
    K = Kit(name or 'sacchi_%d' % seed)
    rows = max(1, int(n / 8))
    k = 0
    for layer in range(3):
        for i in range(max(1, 5 - layer)):
            for j in range(max(1, 3 - layer)):
                if k >= n:
                    break
                x = layer * 0.35 + i * 0.75 + rr.uniform(-0.05, 0.05); y = layer * 0.25 + j * 0.5 + rr.uniform(-0.05, 0.05); z = layer * 0.38
                sphere(K, (x + 0.35, y + 0.22, z + 0.2), 0.36, 'sacco', 1, 0.55)
                k += 1
    return K.to_object(coll)


def barca(seed, L=8.0, sail=True, oars=False, coll=None, name=None, flag=False):
    """barca da pesca o da carico a vela latina (6-10 m), locale: prua verso +X"""
    rr = random.Random(seed)
    K = Kit(name or 'barca_%d' % seed)
    bm = K.bm; mi = K.mi('scafo')
    B, Hh = L * 0.27, L * 0.11
    ns = 10
    secs = []
    for i in range(ns + 1):
        t = i / ns
        x = (t - 0.5) * L
        bw = B / 2 * (math.sin(math.pi * t) ** 0.5)
        sheer = Hh + 0.35 * (2 * t - 1) ** 2
        keel = -0.45 + 0.35 * (2 * t - 1) ** 6
        ring = [Vector((x, -bw, sheer)), Vector((x, -bw * 0.9, sheer * 0.4)), Vector((x, 0, keel)), Vector((x, bw * 0.9, sheer * 0.4)), Vector((x, bw, sheer))]
        secs.append([bm.verts.new(v) for v in ring])
    for a, b in zip(secs[:-1], secs[1:]):
        for j in range(4):
            f = bm.faces.new((a[j], a[j + 1], b[j + 1], b[j])); f.material_index = mi; f.smooth = True
    md = K.mi('legno')
    for a, b in zip(secs[:-1], secs[1:]):
        bm.faces.new((a[0], b[0], b[4], a[4])).material_index = md
    # fascia colorata sotto la falchetta
    for a, b in zip(secs[:-1], secs[1:]):
        for side in (0, 4):
            pa = a[side].co; pb = b[side].co
            off = Vector((0, -0.01 if side == 0 else 0.01, 0))
            vs = [bm.verts.new(pa + off), bm.verts.new(pb + off), bm.verts.new(pb + off + Vector((0, 0, -0.14))), bm.verts.new(pa + off + Vector((0, 0, -0.14)))]
            bm.faces.new(vs).material_index = K.mi(rr.choice(['st_rosso2', 'st_giallo', 'st_azzurro', 'st_bianco']))
    hm = L * 0.75
    xm = L * 0.12
    K.cyl((xm, 0), 0.07, 0.05, Hh, Hh + hm, 'legno', 6)
    a0 = Vector((xm + hm * 0.6, 0.12, Hh + hm * 0.2)); a1 = Vector((xm - hm * 0.55, 0.12, Hh + hm * 1.05))
    rod(K, a0, a1, 0.05, 'legno', 5)
    if sail:
        low = Vector((xm + hm * 0.15, 0.3, Hh + 0.6))
        mid = (a0 + a1) / 2 + Vector((0, 0.6, -hm * 0.1))
        vs = [bm.verts.new(a0 + Vector((0, 0.1, 0))), bm.verts.new(mid), bm.verts.new(a1 + Vector((0, 0.1, 0))), bm.verts.new(low)]
        mv = K.mi('vela')
        f = bm.faces.new((vs[0], vs[1], vs[3])); f.material_index = mv; f.smooth = True
        f = bm.faces.new((vs[1], vs[2], vs[3])); f.material_index = mv; f.smooth = True
    else:
        sphere(K, ((a0.x + a1.x) / 2, 0.2, (a0.z + a1.z) / 2), 0.25, 'vela', 1)
        rod(K, a0 + Vector((0, 0.18, -0.1)), a1 + Vector((0, 0.18, -0.1)), 0.12, 'vela', 6)
    if oars:
        for i in range(3):
            x = -L * 0.2 + i * L * 0.18
            for sg in (-1, 1):
                rod(K, (x, sg * B * 0.45, Hh + 0.1), (x - 0.6, sg * (B * 0.5 + 2.6), -0.1), 0.035, 'legno', 4)
    if flag:
        P.bandiera(K, (-L / 2 + 0.4, 0, Hh + 0.2), 2.2, 1.0, 0.7, math.radians(180), 0.12)
    return K.to_object(coll)


def galleggianti(K, pts, step=5.0, r=0.28):
    """sugheri della tonnara lungo la polilinea"""
    L = plen(pts)
    n = int(L / step)
    for k in range(n + 1):
        (x, y), a = lungo(pts, k * L / n if n else 0)
        K.cyl((x, y), r, r, -0.1, 0.18, 'sughero', 6)


# ================================================================== acquedotto Cornelio (A; ponte sul Barratina)
def acquedotto(zf, cx, cy, ang_deg, deck=49.5, coll=None, approach=None):
    """ponte a due ordini di arcate a tutto sesto: luce crescente verso il centro fino a 5,25 m, piloni di 2,2 m,
    secondo ordine inferiore dove il fondovalle è più basso; specus coperto in cima. approach: polilinea del condotto."""
    rr = random.Random(12)
    K = Kit('acquedotto')
    a = math.radians(ang_deg)
    u = Vector((math.cos(a), math.sin(a), 0)); n = u.cross(Z)
    O = Vector((cx, cy, 0))
    # campate dal centro verso i due capi: luce 5,25 m al centro, poi decrescente; piloni di 2,2 m
    pw = 2.2
    bw0 = 5.25 + pw
    bays = [(-bw0 / 2, bw0 / 2, pw)]
    right, left, k = bw0 / 2, -bw0 / 2, 1
    while right < 72:
        bw = max(3.2, 5.25 - 0.2 * k) + pw
        bays.append((right, right + bw, pw)); bays.append((left - bw, left, pw))
        right += bw; left -= bw; k += 1
    bays.sort()
    T = 2.6                                      # spessore del ponte
    Off = O + n * (T / 2)                         # faccia esterna (verso n); muratura da d = -T a d = 0
    smin, smax = 1e9, -1e9
    for (s0, s1, pw) in bays:
        g0 = zf(*(O + u * s0).xy); g1 = zf(*(O + u * s1).xy)
        g = min(g0, g1)
        if g > deck - 1.2:
            continue
        smin = min(smin, s0); smax = max(smax, s1)
        w = s1 - s0; lu = w - pw; r = lu / 2
        F = Fac(K, Off + u * s0, u, w, deck, 'calcare', rr)
        if deck - g > 10.5:
            # due ordini: primo ordine dal fondovalle, ricorso di pietra, secondo ordine fino allo specus
            zi = g + (deck - g) * 0.42
            ztop1 = zi + r + 0.7
            F.rect(0, g - 6, pw, ztop1, -T, 0.0, 'calcare')
            F.poly(E.arcpts((pw + r, zi), r, math.pi, 0.0, 8) + [(w, ztop1), (pw, ztop1)], -T, 0.0, 'calcare')
            F.rect(-0.02, ztop1, w + 0.02, ztop1 + 0.4, -T - 0.14, 0.14, 'calcare_l')
            base2 = ztop1 + 0.4
        else:
            F.rect(0, g - 6, pw, g + 0.3, -T, 0.0, 'calcare')
            base2 = g
        bs2 = max(base2 + 0.8, deck - 1.4 - r)
        arch_bay(F, 0.0, w, base2, bs2, deck, -T, 0.0, 'calcare', pw, 8)
    # ultimo pilone, coronamento e specus coperto
    F = Fac(K, Off + u * smax, u, 2.2, deck, 'calcare', rr)
    F.rect(0, zf(*(O + u * smax).xy) - 6, 2.2, deck, -T, 0.0, 'calcare')
    smax += 2.2
    F = Fac(K, Off, u, 1, 1, 'calcare', rr)
    F.rect(smin, deck, smax, deck + 0.35, -T - 0.15, 0.15, 'calcare_l')
    F.rect(smin, deck + 0.35, smax, deck + 1.9, -T + 0.2, -0.2, 'calcare')
    F.rect(smin, deck + 1.9, smax, deck + 2.15, -T + 0.05, -0.05, 'calcare_l')
    walk = []
    # condotto verso la città e verso le sorgenti: muro-canale basso che segue il terreno (tratti sotterranei lasciati scoperti a tratti)
    if approach:
        for pts in approach:
            Lp = plen(pts); nseg = int(Lp / 12)
            for k in range(nseg):
                (x0, y0), a0_ = lungo(pts, k * Lp / nseg); (x1, y1), a1_ = lungo(pts, (k + 1) * Lp / nseg)
                if rr.random() < 0.25:
                    continue                      # tratto sotterraneo
                z0 = zf(x0, y0); z1 = zf(x1, y1)
                uu = (x1 - x0, y1 - y0)
                obox(K, (x0, y0), uu, 0, math.hypot(*uu) + 0.05, -0.8, 0.8, min(z0, z1) - 2, z0 + 1.7, None, z1 + 1.7, 'pietrame')
    return K.to_object(coll)


# ================================================================== figure semplificate (distanze di 20-200 m)
def figura(seed, kind='popolano', coll=None, name=None):
    """figura umana semplificata (1,62-1,78 m), fronte verso -Y.
    kind: 'armato' (sopravveste gialla o rossa, gambeson, cervelliera, lancia, scudo a pali), 'balestriere',
    'scaricatore' (tunica grezza, sacco in spalla), 'popolano', 'donna' (veste lunga e velo), 'pescatore'."""
    rr = random.Random(seed)
    K = Kit(name or 'fig_%s_%d' % (kind, seed))
    s = rr.uniform(0.94, 1.04)
    tun = {'armato': rr.choice(['st_giallo', 'st_rosso', 'st_rosso', 'st_giallo']), 'balestriere': rr.choice(['st_rosso', 'st_giallo']),
           'scaricatore': rr.choice(['st_grezzo', 'st_bruno', 'st_grezzo', 'st_ocra']), 'pescatore': rr.choice(['st_grezzo', 'st_azzurro', 'st_bruno']),
           'popolano': rr.choice(['st_ocra', 'st_bruno', 'st_verde', 'st_rosso2', 'st_grezzo', 'st_giallo']),
           'donna': rr.choice(['st_rosso2', 'st_azzurro', 'st_verde', 'st_ocra', 'st_bianco'])}[kind]
    leg = rr.choice(['st_bruno', 'st_grezzo', 'st_rosso2', 'st_verde']) if kind != 'armato' else rr.choice(['st_rosso2', 'st_bruno', 'gambeson'])
    hk = 0.50 * s; hw = 1.02 * s; hs = 1.42 * s; hh = 1.58 * s
    long_ = kind == 'donna'
    if not long_:
        for sx in (-0.075, 0.075):
            K.box(sx - 0.055, -0.06, 0.0, sx + 0.055, 0.07, 0.07, 'scarpe')
            rod(K, (sx, 0, 0.06), (sx * 1.1, 0, hk + 0.15), 0.06, leg, 6)
        z_t0 = hk - 0.02 if kind in ('armato', 'balestriere') else hk + 0.08
    else:
        z_t0 = 0.02
    # veste o tunica (tronco di cono) e busto
    mi_t = 'gambeson' if kind in ('armato', 'balestriere') else tun
    K.cyl((0, 0), 0.25 if long_ else 0.22, 0.17, z_t0, hw, mi_t if not long_ else tun, 10)
    K.cyl((0, 0), 0.17, 0.2, hw, hs, tun if kind not in ('armato', 'balestriere') else tun, 10)
    if kind in ('armato', 'balestriere'):
        # sopravveste sopra il gambeson: gonnellino fino al ginocchio
        K.cyl((0, 0), 0.235, 0.185, hk + 0.08, hw + 0.02, tun, 10)
    K.cyl((0, 0), 0.19, 0.19, hw - 0.03, hw + 0.04, 'scarpe', 10)            # cintura
    K.cyl((0, 0), 0.05, 0.05, hs, hs + 0.08, 'pelle', 6)
    sphere(K, (0, 0, hh), 0.105 * s, 'pelle', 2, 1.12)
    # braccia
    arms = {'armato': ((-0.2, 0.0), (0.22, -0.18)), 'balestriere': ((-0.12, -0.25), (0.15, -0.25)), 'scaricatore': ((0.0, -0.05), (0.18, 0.0)),
            'popolano': ((rr.uniform(-0.05, 0.08), rr.uniform(-0.1, 0.1)), (rr.uniform(-0.05, 0.08), rr.uniform(-0.1, 0.1))),
            'donna': ((0.0, -0.08), (0.05, -0.12)), 'pescatore': ((0.05, -0.2), (0.05, -0.2))}[kind]
    hands = []
    for sx, (dx, dy) in ((-1, arms[0]), (1, arms[1])):
        p0 = (sx * 0.21, 0, hs - 0.04); p1 = (sx * (0.25 + dx * 0.3), dy, hs - 0.36); p2 = (sx * (0.24 + dx * 0.5), dy * 1.8, hs - 0.64)
        if kind == 'scaricatore' and sx < 0:
            p1 = (-0.3, 0.0, hs + 0.05); p2 = (-0.18, 0.0, hs + 0.2)
        rod(K, p0, p1, 0.055, tun, 6); rod(K, p1, p2, 0.048, tun, 6)
        sphere(K, p2, 0.045, 'pelle', 1)
        hands.append(p2)
    # testa: copricapo
    if kind in ('armato', 'balestriere'):
        sphere(K, (0, 0.0, hh + 0.03), 0.122 * s, 'ferro', 2, 0.85)
        K.cyl((0, 0), 0.13 * s, 0.13 * s, hh - 0.04, hh + 0.0, 'ferro', 10)
    elif kind == 'donna':
        sphere(K, (0, 0.01, hh + 0.02), 0.125 * s, 'st_bianco', 1, 1.0)
        K.cyl((0, 0.02), 0.14, 0.2, hs - 0.1, hh, 'st_bianco', 8)
    elif rr.random() < 0.55:
        sphere(K, (0, 0.0, hh + 0.04), 0.115 * s, rr.choice(['st_bruno', 'st_grezzo', 'st_rosso2', 'st_bianco']), 1, 0.7)
    else:
        sphere(K, (0, 0.02, hh + 0.03), 0.11 * s, 'capelli', 1, 0.8)
    # attrezzi
    if kind == 'armato':
        hx, hy, hz = hands[1]
        rod(K, (hx, hy, -0.02), (hx, hy, 2.75 * s), 0.018, 'legno', 5)
        K.cyl((hx, hy), 0.03, 0.0, 2.75 * s, 2.98 * s, 'ferro', 5)
        # scudo a pali d'Aragona sul braccio sinistro (forma a mandorla rovesciata)
        lx, ly, lz = hands[0]
        sh = [(-0.24, 0.32), (0.24, 0.32), (0.22, 0.0), (0.12, -0.25), (0.0, -0.38), (-0.12, -0.25), (-0.22, 0.0)]
        c = Vector((lx - 0.06, ly - 0.12, lz + 0.42))
        vs = [K.bm.verts.new(c + Vector((p[0], -0.01, p[1]))) for p in sh]
        f = K.bm.faces.new(vs); f.material_index = K.mi('pali')
        for lp in f.loops:
            co = lp.vert.co - c
            lp[K.uv].uv = ((co.x + 0.24) / 0.48, (co.z + 0.38) / 0.7)
        vs2 = [K.bm.verts.new(c + Vector((p[0], 0.03, p[1]))) for p in sh]
        K.bm.faces.new(vs2[::-1]).material_index = K.mi('legno')
    elif kind == 'balestriere':
        hx, hy, hz = hands[1]
        rod(K, (-0.1, -0.3, hz + 0.05), (0.15, -0.3, hz + 0.05), 0.03, 'legno', 4)
        rod(K, (0.0, -0.3, hz + 0.05), (0.0, -0.75, hz + 0.1), 0.03, 'legno', 4)
        rod(K, (-0.32, -0.62, hz + 0.08), (0.32, -0.62, hz + 0.08), 0.015, 'legno', 4)
    elif kind == 'scaricatore':
        sphere(K, (-0.12, 0.02, hs + 0.2), 0.32, 'sacco', 1, 0.55)
    elif kind == 'pescatore':
        rod(K, (-0.3, -0.25, hs - 0.6), (0.4, -0.3, hs - 0.6), 0.04, 'rete', 4)
    return K.to_object(coll)


def mulo(seed, carico=True, coll=None, name=None):
    rr = random.Random(seed)
    K = Kit(name or 'mulo_%d' % seed)
    m = rr.choice(['mulo', 'mulo', 'st_bruno'])
    sphere(K, (0, 0, 1.05), 0.55, m, 2, 0.6)
    K.cyl((0, 0), 0.0, 0.0, 0, 0, m, 3) if False else None
    rod(K, (-0.0, 0, 1.05), (0.0, 0, 1.05), 0.01, m) if False else None
    for sx in (-0.38, 0.38):
        for sy in (-0.14, 0.14):
            rod(K, (sx, sy, 0.0), (sx, sy, 0.9), 0.055, m, 5)
    rod(K, (0.5, 0, 1.2), (0.78, 0, 1.55), 0.12, m, 6)
    sphere(K, (0.88, 0, 1.5), 0.15, m, 1, 0.7)
    rod(K, (0.86, 0.06, 1.62), (0.8, 0.08, 1.85), 0.03, m, 4); rod(K, (0.86, -0.06, 1.62), (0.8, -0.08, 1.85), 0.03, m, 4)
    if carico:
        for sy in (-0.42, 0.42):
            sphere(K, (0.0, sy, 1.05), 0.32, 'sacco', 1, 0.75)
    # ruota attorno a Z perché la testa guardi -Y come le figure
    ob = K.to_object(coll)
    return ob
