# -*- coding: utf-8 -*-
"""
Edifici toscani del Duecento, parametrici e in metri (per le riprese ravvicinate e il volo d'uccello).
Convenzione: ogni edificio si costruisce nel proprio spazio locale con la FACCIATA PRINCIPALE sul piano y = 0 rivolta
verso -Y, larghezza lungo +X (da 0 a w), profondità verso +Y, quota z da 0.
Riferimenti: case-torri di San Gimignano e di Firenze (pietraforte a conci, buche pontaie, file di mensole e porte alte
per i ballatoi lignei), Palazzo del Popolo di San Gimignano e Bargello (1255: bifore su marcapiani, merli su beccatelli
e archetti, stemmi dei podestà), Palazzo Pubblico di Siena, mura fiorentine del 1284 (merli guelfi squadrati, torri),
facciate romaniche toscane a fasce bianche e verdi (Prato, San Miniato, Empoli: arcatelle cieche, rosone, formelle).
Niente balconi in pietra con balaustre (rinascimentali): solo ballatoi, sporti e tettoie di legno.
"""
import math, os, random
import bpy, bmesh
from mathutils import Vector, Matrix

TEX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tex')
Z = Vector((0, 0, 1))


def srgb(c):
    return tuple(((v / 255.0 + 0.055) / 1.055) ** 2.4 if v / 255.0 > 0.04045 else v / 255.0 / 12.92 for v in c)


# ================================================================== materiali (coordinate oggetto, metri)
_M = {}


class NB:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree; self.N = self.nt.nodes; self.L = self.nt.links
        self.b = self.N['Principled BSDF']
        try:
            self.b.inputs['Specular IOR Level'].default_value = 0.25
        except Exception:
            pass
        self.b.inputs['Roughness'].default_value = 0.85

    def n(self, t, **kw):
        x = self.N.new(t)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def math(self, op, a, b=None):
        x = self.N.new('ShaderNodeMath'); x.operation = op
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                x.inputs[i].default_value = s
            else:
                self.L.new(s, x.inputs[i])
        return x.outputs[0]

    def mix(self, f, a, b, blend='MIX'):
        x = self.N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend
        for s, i in ((f, 'Factor'), (a, 6), (b, 7)):
            if isinstance(s, (int, float)):
                x.inputs[i].default_value = s
            elif isinstance(s, tuple):
                x.inputs[i].default_value = (*s[:3], 1)
            else:
                self.L.new(s, x.inputs[i])
        return x.outputs[2]

    def ramp(self, f, stops):
        x = self.N.new('ShaderNodeValToRGB'); cr = x.color_ramp
        cr.elements[0].position = stops[0][0]; cr.elements[0].color = (*stops[0][1], 1)
        cr.elements[1].position = stops[-1][0]; cr.elements[1].color = (*stops[-1][1], 1)
        for p, c in stops[1:-1]:
            e = cr.elements.new(p); e.color = (*c, 1)
        self.L.new(f, x.inputs[0])
        return x.outputs[0]

    def wallvec(self, mode='uz'):
        """vettore (x+y, z): disegni murari corretti su pareti allineate a X o Y"""
        tc = self.n('ShaderNodeTexCoord')
        sp = self.n('ShaderNodeSeparateXYZ'); self.L.new(tc.outputs['Object'], sp.inputs[0])
        cb = self.n('ShaderNodeCombineXYZ')
        if mode == 'uz':
            self.L.new(self.math('ADD', sp.outputs['X'], sp.outputs['Y']), cb.inputs[0]); self.L.new(sp.outputs['Z'], cb.inputs[1])
        elif mode == 'xy':
            self.L.new(sp.outputs['X'], cb.inputs[0]); self.L.new(sp.outputs['Y'], cb.inputs[1])
        return cb.outputs[0], tc.outputs['Object'], sp

    def noise(self, vec, scale, detail=4, rough=0.55):
        x = self.n('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale
        x.inputs['Detail'].default_value = detail; x.inputs['Roughness'].default_value = rough
        self.L.new(vec, x.inputs['Vector'])
        return x

    def bump(self, h, s=0.3, dist=0.02):
        x = self.n('ShaderNodeBump'); x.inputs['Strength'].default_value = s
        try:
            x.inputs['Distance'].default_value = dist
        except Exception:
            pass
        self.L.new(h, x.inputs['Height']); self.L.new(x.outputs['Normal'], self.b.inputs['Normal'])

    def done(self, col, wb=None):
        self.L.new(col, self.b.inputs['Base Color']) if not isinstance(col, tuple) else None
        if isinstance(col, tuple):
            self.b.inputs['Base Color'].default_value = (*col, 1)
        self.m.diffuse_color = (*(wb or (0.5, 0.45, 0.4)), 1)
        return self.m


def m_conci(name, c1, c2, cm, bw=0.62, rh=0.34, mortar=0.012, var=0.25, bumps=0.35, wb=None):
    """muratura a conci squadrati (pietraforte, alberese, serena): blocchi con colore variato per concio e giunti sottili"""
    B = NB(name)
    v, obj, sp = B.wallvec()
    br = B.n('ShaderNodeTexBrick'); br.offset = 0.5; br.offset_frequency = 2
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = mortar
    br.inputs['Brick Width'].default_value = bw; br.inputs['Row Height'].default_value = rh
    br.inputs['Bias'].default_value = 0.0
    br.inputs['Color1'].default_value = (*c1, 1); br.inputs['Color2'].default_value = (*c2, 1)
    br.inputs['Mortar'].default_value = (*cm, 1)
    dn = B.noise(obj, 0.25, 2, 0.5)
    vd = B.n('ShaderNodeVectorMath'); vd.operation = 'MULTIPLY_ADD'
    B.L.new(dn.outputs['Color'], vd.inputs[0]); vd.inputs[1].default_value = (0.12, 0.05, 0.0); B.L.new(v, vd.inputs[2])
    B.L.new(vd.outputs[0], br.inputs['Vector'])
    nz = B.noise(obj, 1.8, 6, 0.6)
    fine = B.noise(obj, 9.0, 4, 0.6)
    # tinta per concio: rumore bianco sulla cella del mattone (approssimata) per toni diversi blocco per blocco
    cel = B.n('ShaderNodeTexVoronoi'); cel.inputs['Scale'].default_value = 2.2; B.L.new(vd.outputs[0], cel.inputs['Vector'])
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], var), br.outputs['Color'], (0.18, 0.13, 0.08), 'MULTIPLY')
    col = B.mix(B.math('MULTIPLY', var, 0.6), col, B.ramp(cel.outputs['Color'], [(0.0, (0.72, 0.74, 0.78)), (0.5, (1.0, 1.0, 1.0)), (1.0, (1.15, 1.06, 0.95))]), 'MULTIPLY')
    col = B.mix(0.5, col, B.ramp(fine.outputs['Fac'], [(0.3, (0.85, 0.85, 0.85)), (0.7, (1.1, 1.1, 1.1))]), 'MULTIPLY')
    # sporco che cola dall'alto e verso terra
    dirt = B.noise(obj, 0.35, 3, 0.5)
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', dirt.outputs['Fac'], 0.42), 0.6), col, (0.12, 0.10, 0.08))
    h = B.math('ADD', B.math('MULTIPLY', B.math('SUBTRACT', 1.0, br.outputs['Fac']), 1.0), B.math('MULTIPLY', fine.outputs['Fac'], 0.25))
    B.bump(h, bumps, 0.03)
    return B.done(col, wb or c1)


def m_intonaco(name, c, stone, wb=None):
    """intonaco a calce con lacune dove affiora la pietra"""
    B = NB(name)
    v, obj, sp = B.wallvec()
    nz = B.noise(obj, 0.9, 5, 0.6)
    fine = B.noise(obj, 6.0, 4, 0.55)
    base = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.5), c, tuple(x * 0.78 for x in c))
    base = B.mix(0.35, base, B.ramp(fine.outputs['Fac'], [(0.3, (0.9, 0.9, 0.9)), (0.7, (1.06, 1.06, 1.06))]), 'MULTIPLY')
    br = B.n('ShaderNodeTexBrick'); br.offset = 0.5
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.02
    br.inputs['Brick Width'].default_value = 0.42; br.inputs['Row Height'].default_value = 0.22
    br.inputs['Color1'].default_value = (*stone, 1); br.inputs['Color2'].default_value = (*tuple(x * 0.8 for x in stone), 1)
    br.inputs['Mortar'].default_value = (*tuple(x * 0.6 for x in stone), 1)
    B.L.new(v, br.inputs['Vector'])
    lac = B.noise(obj, 0.55, 6, 0.7)
    mask = B.math('GREATER_THAN', lac.outputs['Fac'], 0.64)
    col = B.mix(mask, base, br.outputs['Color'])
    dirt = B.noise(obj, 0.3, 3, 0.5)
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', dirt.outputs['Fac'], 0.45), 0.5), col, (0.16, 0.13, 0.10))
    B.bump(B.math('ADD', B.math('MULTIPLY', mask, -0.6), B.math('MULTIPLY', fine.outputs['Fac'], 0.3)), 0.25, 0.02)
    return B.done(col, wb or c)


def m_coppi(name, axis='X', c=(0.50, 0.24, 0.13)):
    """manto di coppi: canali lungo la falda, file sovrapposte, colore variato tegola per tegola"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(tc.outputs['Object'], sp.inputs[0])
    a = sp.outputs['X'] if axis == 'X' else sp.outputs['Y']
    b = B.math('ADD', sp.outputs['Y'] if axis == 'X' else sp.outputs['X'], sp.outputs['Z'])
    P = 0.30
    ph = B.math('MULTIPLY', a, 2 * math.pi / P)
    prof = B.math('ABSOLUTE', B.math('SINE', ph))
    rows = B.math('FRACT', B.math('MULTIPLY', b, 1 / 0.42))
    cb = B.n('ShaderNodeCombineXYZ')
    B.L.new(B.math('FLOOR', B.math('MULTIPLY', a, 1 / P)), cb.inputs[0]); B.L.new(B.math('FLOOR', B.math('MULTIPLY', b, 1 / 0.42)), cb.inputs[1])
    wn = B.n('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '3D'; B.L.new(cb.outputs[0], wn.inputs['Vector'])
    tint = B.ramp(wn.outputs['Value'], [(0.0, tuple(x * 0.72 for x in c)), (0.5, c), (1.0, (c[0] * 1.15, c[1] * 1.1, c[2] * 0.95))])
    lich = B.noise(tc.outputs['Object'], 1.2, 5, 0.6)
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', lich.outputs['Fac'], 0.5), 1.2), tint, (0.20, 0.17, 0.12))
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', 1.0, prof), 0.55), col, (0.05, 0.03, 0.02))
    h = B.math('ADD', B.math('MULTIPLY', prof, 1.0), B.math('MULTIPLY', rows, 0.45))
    B.bump(h, 0.8, 0.05)
    B.b.inputs['Roughness'].default_value = 0.75
    return B.done(col, c)


def m_legno(name, c=(0.16, 0.10, 0.06)):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 14.0)
    B.L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = B.n('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 8
    B.L.new(mp.outputs['Vector'], nz.inputs['Vector'])
    col = B.ramp(nz.outputs['Fac'], [(0.3, tuple(x * 0.6 for x in c)), (0.7, tuple(min(1, x * 1.35) for x in c))])
    B.bump(nz.outputs['Fac'], 0.3, 0.01)
    return B.done(col, c)


def m_fasce(name, w=(0.70, 0.68, 0.62), g=(0.05, 0.10, 0.075), step=0.95, frac=0.30):
    """marmo bianco a fasce verdi orizzontali (fianchi del duomo e campanile)"""
    B = NB(name)
    v, obj, sp = B.wallvec()
    f = B.math('LESS_THAN', B.math('FRACT', B.math('MULTIPLY', sp.outputs['Z'], 1 / step)), frac)
    nz = B.noise(obj, 3.0, 5, 0.6)
    br = B.n('ShaderNodeTexBrick'); br.offset = 0.5
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.008
    br.inputs['Brick Width'].default_value = 0.9; br.inputs['Row Height'].default_value = step * frac
    br.inputs['Color1'].default_value = (1, 1, 1, 1); br.inputs['Color2'].default_value = (0.93, 0.93, 0.93, 1)
    br.inputs['Mortar'].default_value = (0.7, 0.7, 0.7, 1)
    B.L.new(v, br.inputs['Vector'])
    col = B.mix(f, w, g)
    col = B.mix(1.0, col, br.outputs['Color'], 'MULTIPLY')
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.25), col, (0.3, 0.28, 0.24), 'MULTIPLY')
    B.b.inputs['Roughness'].default_value = 0.45
    return B.done(col, w)


def m_tela(name, c1=(0.50, 0.10, 0.07), c2=(0.78, 0.72, 0.58), axis='X', P=0.55):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(tc.outputs['Object'], sp.inputs[0])
    a = B.math('ADD', sp.outputs['X'], sp.outputs['Y'])
    f = B.math('LESS_THAN', B.math('FRACT', B.math('MULTIPLY', a, 1 / P)), 0.5)
    nz = B.noise(tc.outputs['Object'], 4.0, 4, 0.6)
    col = B.mix(f, c1, c2)
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.3), col, (0.4, 0.38, 0.3), 'MULTIPLY')
    B.b.inputs['Roughness'].default_value = 0.95
    try:
        B.b.inputs['Sheen Weight'].default_value = 0.3
    except Exception:
        pass
    return B.done(col, c2)


def m_flat(name, c, rough=0.8, metal=0.0):
    B = NB(name)
    B.b.inputs['Roughness'].default_value = rough
    B.b.inputs['Metallic'].default_value = metal
    return B.done(c, c)


def m_marmo(name, c, veins=0.15):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    nz = B.noise(tc.outputs['Object'], 1.5, 8, 0.7)
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], veins), c, (0.4, 0.4, 0.38), 'MULTIPLY')
    B.b.inputs['Roughness'].default_value = 0.4
    return B.done(col, c)


def m_lastrico(name):
    return m_conci(name, srgb((128, 116, 98)), srgb((104, 96, 84)), srgb((60, 54, 46)), 0.9, 0.55, 0.03, 0.4, 0.6)


def m_immagine(name, fn):
    B = NB(name)
    im = B.n('ShaderNodeTexImage'); im.image = bpy.data.images.load(os.path.join(TEX, fn), check_existing=True)
    B.b.inputs['Roughness'].default_value = 0.7
    return B.done(im.outputs['Color'], (0.8, 0.75, 0.7))


def MAT(k):
    if k in _M and _M[k].name in bpy.data.materials:
        return _M[k]
    T = {
        'pietraforte': lambda: m_conci('pietraforte', srgb((140, 116, 86)), srgb((108, 90, 68)), srgb((122, 114, 100)), 0.66, 0.36, 0.008, 0.55),
        'pietraforte_s': lambda: m_conci('pietraforte_s', srgb((140, 116, 86)), srgb((108, 90, 68)), srgb((122, 114, 100)), 0.36, 0.21, 0.01, 0.55),
        'alberese': lambda: m_conci('alberese', srgb((172, 164, 146)), srgb((138, 132, 118)), srgb((112, 106, 96)), 0.46, 0.25, 0.012, 0.6),
        'filaretto': lambda: m_conci('filaretto', srgb((160, 140, 112)), srgb((132, 116, 94)), srgb((100, 92, 80)), 0.36, 0.17, 0.02, 0.35),
        'serena': lambda: m_conci('serena', srgb((120, 124, 122)), srgb((108, 112, 112)), srgb((80, 82, 82)), 0.9, 0.45, 0.006, 0.12, 0.15),
        'mattone': lambda: m_conci('mattone', srgb((150, 80, 52)), srgb((126, 66, 44)), srgb((150, 140, 120)), 0.29, 0.075, 0.012, 0.3, 0.5),
        'intonaco': lambda: m_intonaco('intonaco', srgb((214, 198, 166)), srgb((140, 116, 84))),
        'intonaco_r': lambda: m_intonaco('intonaco_r', srgb((200, 160, 120)), srgb((140, 116, 84))),
        'intonaco_g': lambda: m_intonaco('intonaco_g', srgb((206, 186, 130)), srgb((140, 116, 84))),
        'coppi': lambda: m_coppi('coppi', 'X'),
        'coppi_y': lambda: m_coppi('coppi_y', 'Y'),
        'legno': lambda: m_legno('legno'),
        'legno_v': lambda: m_legno('legno_v', (0.22, 0.15, 0.09)),
        'vano': lambda: m_flat('vano', (0.045, 0.036, 0.027), 1.0),      # 30/11: interno in penombra, non nero pieno
        'ferro': lambda: m_flat('ferro', (0.04, 0.04, 0.045), 0.5, 0.8),
        'marmo_b': lambda: m_marmo('marmo_b', srgb((226, 220, 204))),
        'marmo_v': lambda: m_marmo('marmo_v', srgb((40, 70, 56)), 0.3),
        'marmo_r': lambda: m_marmo('marmo_r', srgb((160, 80, 70)), 0.2),
        'oro': lambda: m_flat('oro', srgb((200, 160, 70)), 0.35, 0.8),
        'fasce': lambda: m_fasce('fasce'),
        'tela': lambda: m_tela('tela'),
        'tela_b': lambda: m_tela('tela_b', (0.10, 0.18, 0.35), (0.80, 0.74, 0.60)),
        'tela_n': lambda: m_flat('tela_n', srgb((190, 170, 130)), 0.95),
        'giglio': lambda: m_immagine('stemma_giglio', 'giglio.png'),
        'croce': lambda: m_immagine('stemma_croce', 'stemma_croce.png'),
        'partito': lambda: m_immagine('stemma_partito', 'stemma_partito.png'),
        'bande': lambda: m_immagine('stemma_bande', 'stemma_bande.png'),
        'lastrico': lambda: m_lastrico('lastrico'),
        'botte': lambda: m_legno('botte', (0.30, 0.20, 0.11)),
    }
    if k not in T:
        import paesaggio
        return paesaggio.PM(k)
    f = T[k]
    _M[k] = f()
    return _M[k]


# ================================================================== kit di geometria
class Kit:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.mats = []

    def mi(self, k):
        if k not in self.mats:
            self.mats.append(k)
        return self.mats.index(k)

    def prism(self, pts, f, e0, e1, m, uv=False):
        """poligono pts (p, q) estruso da e0 a e1; f(p, q, e) -> Vector"""
        mi = self.mi(m)
        A = [self.bm.verts.new(f(p, q, e0)) for p, q in pts]
        B = [self.bm.verts.new(f(p, q, e1)) for p, q in pts]
        n = len(pts)
        faces = []
        try:
            fa = self.bm.faces.new(A[::-1]); fb = self.bm.faces.new(B)
            faces += [fa, fb]
            if uv:
                ps = [p for p, q in pts]; qs = [q for p, q in pts]
                p0, p1, q0, q1 = min(ps), max(ps), min(qs), max(qs)
                for face in (fa, fb):
                    for lp in face.loops:
                        idx = (A if face is fa else B).index(lp.vert)
                        lp[self.uv].uv = ((pts[idx][0] - p0) / max(p1 - p0, 1e-6), (pts[idx][1] - q0) / max(q1 - q0, 1e-6))
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(self.bm.faces.new((A[i], A[j], B[j], B[i])))
            except ValueError:
                pass
        for fc in faces:
            fc.material_index = mi
        return faces

    def plane(self, pts3, m, uvs=None):
        mi = self.mi(m)
        vs = [self.bm.verts.new(p) for p in pts3]
        fc = self.bm.faces.new(vs); fc.material_index = mi
        if uvs:
            for lp, uv in zip(fc.loops, uvs):
                lp[self.uv].uv = uv
        return fc

    def box(self, x0, y0, z0, x1, y1, z1, m):
        return self.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], lambda p, q, e: Vector((p, q, e)), z0, z1, m)

    def cyl(self, c, r0, r1, z0, z1, m, seg=10, cap=True):
        mi = self.mi(m)
        res = bmesh.ops.create_cone(self.bm, cap_ends=cap, segments=seg, radius1=r0, radius2=r1, depth=z1 - z0,
                                    matrix=Matrix.Translation((c[0], c[1], (z0 + z1) / 2)))
        for v in res['verts']:
            for fc in v.link_faces:
                fc.material_index = mi

    def to_object(self, coll=None, name=None):
        bmesh.ops.recalc_face_normals(self.bm, faces=[f for f in self.bm.faces if len(f.edges) > 0])
        me = bpy.data.meshes.new(name or self.name)
        self.bm.to_mesh(me); self.bm.free()
        for k in self.mats:
            me.materials.append(MAT(k))
        ob = bpy.data.objects.new(name or self.name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        return ob


def arcpts(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


class Fac:
    """facciata: coordinate (a lungo il muro, b in quota, d verso l'esterno)"""
    def __init__(self, K, O, u, w, H, mwall, rr=None):
        self.K = K; self.O = Vector(O); self.u = Vector(u).normalized(); self.n = self.u.cross(Z)
        self.w = w; self.H = H; self.mw = mwall
        self.r = rr or random.Random(1)

    def P(self, a, b, d):
        return self.O + self.u * a + Z * b + self.n * d

    def poly(self, pts, d0, d1, m, uv=False):
        return self.K.prism(pts, lambda a, b, d: self.P(a, b, d), d0, d1, m, uv)

    def side(self, pts_db, a0, a1, m):
        """profilo nel piano (d, b) estruso lungo a"""
        return self.K.prism(pts_db, lambda d, b, a: self.P(a, b, d), a0, a1, m)

    def rect(self, a0, b0, a1, b1, d0, d1, m):
        return self.poly([(a0, b0), (a1, b0), (a1, b1), (a0, b1)], d0, d1, m)

    def dark(self, pts, d=0.012):
        self.K.plane([self.P(a, b, d) for a, b in pts], 'vano')

    # ---------------------------------------------------------- elementi
    def conci(self, c, r, t, d0, d1, m, n=None, a0=0.0, a1=math.pi, m2=None, key=False):
        """ghiera di conci a raggiera"""
        n = n or max(5, int((a1 - a0) * r / 0.33)) | 1
        for k in range(n):
            t0 = a0 + (a1 - a0) * k / n; t1 = a0 + (a1 - a0) * (k + 1) / n
            g = 0.012
            pts = [(c[0] + r * math.cos(t0 + g / r), c[1] + r * math.sin(t0 + g / r)), (c[0] + (r + t) * math.cos(t0 + g / r), c[1] + (r + t) * math.sin(t0 + g / r)),
                   (c[0] + (r + t) * math.cos(t1 - g / r), c[1] + (r + t) * math.sin(t1 - g / r)), (c[0] + r * math.cos(t1 - g / r), c[1] + r * math.sin(t1 - g / r))]
            mm = m2 if (m2 and k % 2) else m
            ext = 0.03 if (key and k == n // 2) else 0.0
            self.poly(pts, d0, d1 + ext, mm)

    def arched_dark(self, a0, a1, b0, bs, seg=12):
        r = (a1 - a0) / 2
        self.dark([(a0, b0), (a1, b0)] + arcpts(((a0 + a1) / 2, bs), r, 0, math.pi, seg)[0:] + [(a0, bs)][0:0])

    def sill(self, a0, a1, b, m, d=0.14, h=0.12):
        self.rect(a0 - 0.12, b - h, a1 + 0.12, b, 0, d, m)

    def window(self, a, b, w, h, kind='rect', m='serena', m2=None, shutter=None):
        a0, a1 = a - w / 2, a + w / 2
        if kind == 'rect':
            self.dark([(a0, b), (a1, b), (a1, b + h), (a0, b + h)])
            fw = 0.16
            self.rect(a0 - fw, b, a0, b + h, 0, 0.08, m); self.rect(a1, b, a1 + fw, b + h, 0, 0.08, m)
            self.rect(a0 - fw, b + h, a1 + fw, b + h + 0.22, 0, 0.1, m)          # architrave
            self.sill(a0, a1, b, m)
            if shutter == 'chiuso':
                self.rect(a0 + 0.02, b + 0.02, a1 - 0.02, b + h - 0.02, 0.012, 0.05, 'legno_v')
            elif shutter == 'aperto':
                self.rect(a0 - fw - w / 2, b, a0 - fw - 0.02, b + h, 0.02, 0.06, 'legno_v')
        elif kind == 'arco':
            bs = b + h - w / 2
            self.arched_dark(a0, a1, b, bs)
            self.conci(((a0 + a1) / 2, bs), w / 2, 0.24, 0, 0.09, m, m2=m2)
            self.rect(a0 - 0.16, b, a0, bs, 0, 0.07, m); self.rect(a1, b, a1 + 0.16, bs, 0, 0.07, m)
            self.sill(a0, a1, b, m)
        elif kind in ('bifora', 'trifora'):
            nl = 2 if kind == 'bifora' else 3
            col = 0.16
            R = w / 2
            bs = b + h - R                         # imposta dell'arco di scarico
            lw = (w - col * (nl - 1)) / nl
            bl = bs - 0.05                          # imposta degli archetti delle luci
            # timpano pieno tra archetti e arco grande (leggermente arretrato, di pietra liscia)
            self.poly([(a0, bl)] + arcpts((a, bs), R, math.pi, 0, 16) + [(a1, bl)], -0.03, 0.006, m if kind == 'trifora' else 'alberese')
            for i in range(nl):
                l0 = a0 + i * (lw + col); l1 = l0 + lw
                self.arched_dark(l0, l1, b, bl)
                self.conci(((l0 + l1) / 2, bl), lw / 2, 0.08, 0.0, 0.05, m, n=5)
                if i < nl - 1:
                    cx = l1 + col / 2
                    pc = self.P(cx, 0, 0.08)
                    self.K.cyl((pc.x, pc.y), 0.065, 0.06, b + pc.z + 0.12, b + pc.z + (bl - b) - 0.18, 'marmo_b', 8)
                    self.rect(cx - 0.13, bl - 0.18, cx + 0.13, bl, 0.0, 0.18, 'marmo_b')     # capitello
                    self.rect(cx - 0.11, b, cx + 0.11, b + 0.12, 0.0, 0.16, 'marmo_b')       # base
            self.conci((a, bs), R, 0.28, 0, 0.10, m, m2=m2)
            self.rect(a0 - 0.18, b, a0, bs, 0, 0.08, m); self.rect(a1, b, a1 + 0.18, bs, 0, 0.08, m)
            self.sill(a0, a1, b, m, 0.18, 0.16)

    def portal(self, a, w, h, m='pietraforte', m2=None, door=True, b=0.0, lunetta=None, t=0.42):
        a0, a1 = a - w / 2, a + w / 2
        bs = b + h - w / 2
        self.arched_dark(a0, a1, b, bs, 16)
        self.conci((a, bs), w / 2, t, 0, 0.14, m, m2=m2, key=True)
        self.rect(a0 - t * 0.7, b, a0, bs, 0, 0.12, m); self.rect(a1, b, a1 + t * 0.7, bs, 0, 0.12, m)
        if lunetta:
            self.poly(arcpts((a, bs), w / 2 - 0.02, math.pi, 0, 16), 0.014, 0.04, lunetta)
            self.rect(a0, bs - 0.28, a1, bs, 0.0, 0.14, m)
            top = bs - 0.28
        else:
            top = bs
        if door:
            # battente sinistro chiuso (legno chiodato), il destro aperto verso l'interno: si vede il buio
            self.rect(a0 + 0.03, b, a - 0.01, top, 0.014, 0.06, 'legno')
            for k in range(3):
                zz = b + 0.4 + k * (top - b - 0.8) / 2
                self.rect(a0 + 0.06, zz, a - 0.05, zz + 0.06, 0.06, 0.075, 'ferro')

    def segmental(self, a, w, h, m='pietraforte', b=0.0):
        """arco ribassato (bottega): ghiera di conci su un segmento di cerchio"""
        a0, a1 = a - w / 2, a + w / 2
        rise = w * 0.22
        R = (w * w / 4 + rise * rise) / (2 * rise)
        cy = b + h - R
        th = math.asin((w / 2) / R)
        self.dark([(a0, b), (a1, b)] + arcpts((a, cy), R, math.pi / 2 - th, math.pi / 2 + th, 10))
        self.conci((a, cy), R, 0.40, 0, 0.13, m, n=9, a0=math.pi / 2 - th, a1=math.pi / 2 + th, key=True)
        self.rect(a0 - 0.30, b, a0, b + h - rise, 0, 0.12, m); self.rect(a1, b, a1 + 0.30, b + h - rise, 0, 0.12, m)

    def bottega(self, a, w, h=3.6, tenda=True, m='pietraforte'):
        self.segmental(a, w, h, m)
        a0, a1 = a - w / 2, a + w / 2
        # banco di vendita (muricciolo con il piano di legno) e merce
        self.rect(a0 + 0.1, 0, a1 - 0.1, 0.85, 0.0, 0.55, m)
        self.rect(a0 + 0.05, 0.85, a1 - 0.05, 0.93, -0.05, 0.75, 'legno')
        r = self.r
        for i in range(int(w / 0.6)):
            if r.random() < 0.55:
                x = a0 + 0.35 + i * 0.6
                k = r.choice(['cesta', 'cassa', 'telo'])
                hh = r.uniform(0.15, 0.35)
                self.rect(x - 0.2, 0.93, x + 0.2, 0.93 + hh, 0.1, 0.6, {'cesta': 'botte', 'cassa': 'legno', 'telo': r.choice(['tela', 'tela_n'])}[k])
        # battente ribaltabile di legno (sportello superiore alzato a tettoia) oppure tenda
        if tenda:
            top = h + 0.25
            self.side([(0.0, top), (1.7, top - 0.75), (1.7, top - 0.80), (0.0, top - 0.05)], a0 - 0.2, a1 + 0.2, r.choice(['tela', 'tela_b', 'tela_n']))
            self.side([(1.70, top - 0.80), (1.72, top - 0.80), (1.72, top - 1.05), (1.70, top - 1.05)], a0 - 0.2, a1 + 0.2, 'tela_n')   # mantovana
            for x in (a0 - 0.1, a1 + 0.1):
                p0 = self.P(x, 0, 1.68)
                self.K.cyl((p0.x, p0.y), 0.04, 0.04, 0.0, top - 0.78, 'legno', 6)
        else:
            self.side([(0.0, h - 0.1), (0.9, h + 0.25), (0.95, h + 0.2), (0.05, h - 0.15)], a0, a1, 'legno')

    def marcapiano(self, b, m='serena', h=0.16, d=0.12, a0=None, a1=None):
        a0 = -0.05 if a0 is None else a0; a1 = self.w + 0.05 if a1 is None else a1
        self.side([(0, b), (d, b), (d, b + h * 0.6), (d * 0.5, b + h), (0, b + h)], a0, a1, m)

    def buche(self, a0, a1, b0, b1, sa=1.3, sb=1.2, prob=0.85):
        b = b0
        row = 0
        while b < b1:
            a = a0 + (sa / 2 if row % 2 else 0) + 0.3
            while a < a1 - 0.2:
                if self.r.random() < prob:
                    s = 0.17
                    self.dark([(a, b), (a + s, b), (a + s, b + s), (a, b + s)], 0.006)
                a += sa
            b += sb; row += 1

    def mensole_pietra(self, a0, a1, b, step=1.4, d=0.45):
        a = a0
        while a <= a1 + 1e-6:
            self.side([(0, b), (d, b), (d, b + 0.12), (d * 0.5, b + 0.32), (0, b + 0.4)], a - 0.14, a + 0.14, 'pietraforte')
            a += step

    def ballatoio(self, a0, a1, b, D=1.25, tetto=True, mpav='legno'):
        """ballatoio ligneo: travi a sbalzo nelle buche, saettoni, assito, parapetto a tavole, tettoia a una falda"""
        step = 1.15
        n = max(1, int((a1 - a0) / step))
        xs = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
        for x in xs:
            self.side([(-0.05, b - 0.26), (D + 0.12, b - 0.26), (D + 0.12, b - 0.04), (-0.05, b - 0.04)], x - 0.09, x + 0.09, 'legno')
            # saettone obliquo
            self.side([(0.0, b - 1.25), (0.08, b - 1.32), (D * 0.72, b - 0.24), (D * 0.6, b - 0.24)], x - 0.07, x + 0.07, 'legno')
        self.side([(0.0, b - 0.04), (D, b - 0.04), (D, b + 0.05), (0.0, b + 0.05)], a0 - 0.1, a1 + 0.1, mpav)
        # parapetto: montanti e tavole
        for x in xs:
            self.side([(D - 0.08, b + 0.05), (D, b + 0.05), (D, b + 1.0), (D - 0.08, b + 1.0)], x - 0.05, x + 0.05, 'legno')
        self.side([(D - 0.06, b + 0.25), (D - 0.03, b + 0.25), (D - 0.03, b + 0.85), (D - 0.06, b + 0.85)], a0, a1, 'legno_v')
        self.side([(D - 0.1, b + 0.95), (D + 0.02, b + 0.95), (D + 0.02, b + 1.05), (D - 0.1, b + 1.05)], a0 - 0.1, a1 + 0.1, 'legno')
        if tetto:
            tb = b + 2.7
            for x in (xs[0], xs[-1]) + tuple(xs[1:-1:2]):
                self.side([(D - 0.07, b + 1.0), (D, b + 1.0), (D, tb - 0.45), (D - 0.07, tb - 0.45)], x - 0.05, x + 0.05, 'legno')
            self.side([(0.0, tb), (D + 0.3, tb - 0.5), (D + 0.3, tb - 0.58), (0.0, tb - 0.08)], a0 - 0.35, a1 + 0.35, 'coppi' if abs(self.u.x) > 0.5 else 'coppi_y')
            self.side([(0.0, tb - 0.1), (D + 0.3, tb - 0.6), (D + 0.3, tb - 0.66), (0.0, tb - 0.16)], a0 - 0.35, a1 + 0.35, 'legno')

    def stemma(self, a, b, s=0.9, m='giglio', cornice='serena'):
        """scudo a punta (forma toscana) con l'arme dipinta e una cornice di pietra"""
        def shape(sc, n=8):
            pts = [(-0.5 * sc, 0.5 * sc), (0.5 * sc, 0.5 * sc), (0.5 * sc, -0.05 * sc)]
            pts += [(0.5 * sc * math.cos(t), -0.05 * sc - 0.55 * sc * math.sin(t)) for t in [math.pi / 2 * k / n for k in range(1, n)]]
            pts += [(0, -0.6 * sc)]
            pts += [(-0.5 * sc * math.cos(t), -0.05 * sc - 0.55 * sc * math.sin(t)) for t in [math.pi / 2 * k / n for k in range(n - 1, 0, -1)]]
            pts += [(-0.5 * sc, -0.05 * sc)]
            return [(a + x, b + y) for x, y in pts]
        self.poly(shape(s * 1.18), 0.0, 0.07, cornice)
        self.poly(shape(s), 0.07, 0.12, m, uv=True)

    def merli(self, a0, a1, b, m='pietraforte', d0=-0.55, d1=0.0, mw=0.85, gap=0.65, mh=1.25, ph=1.05, swallow=False):
        """parapetto con merli guelfi squadrati (o ghibellini a coda di rondine)"""
        self.rect(a0, b, a1, b + ph, d0, d1, m)
        n = max(1, int(round((a1 - a0 + gap) / (mw + gap))))
        mw2 = (a1 - a0 + gap) / n - gap
        for i in range(n):
            x0 = a0 + i * (mw2 + gap); x1 = x0 + mw2
            if swallow:
                nd = mh * 0.38
                pts = [(x0, b + ph), (x1, b + ph), (x1, b + ph + mh), (x1 - mw2 * 0.2, b + ph + mh), ((x0 + x1) / 2, b + ph + mh - nd), (x0 + mw2 * 0.2, b + ph + mh), (x0, b + ph + mh)]
            else:
                pts = [(x0, b + ph), (x1, b + ph), (x1, b + ph + mh), (x0, b + ph + mh)]
            self.poly(pts, d0, d1, m)
            if not swallow and mw2 > 0.6 and self.r.random() < 0.5:
                self.dark([((x0 + x1) / 2 - 0.06, b + ph + 0.35), ((x0 + x1) / 2 + 0.06, b + ph + 0.35), ((x0 + x1) / 2 + 0.06, b + ph + 0.85), ((x0 + x1) / 2 - 0.06, b + ph + 0.85)], d1 + 0.006)

    def apparato(self, a0, a1, b, D=0.75, m='pietraforte', step=1.35, swallow=False):
        """coronamento a sporgere: beccatelli a tre risalti, archetti, parapetto merlato in aggetto"""
        n = max(1, int(round((a1 - a0) / step)))
        xs = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
        cw = 0.36
        for x in xs:
            for k, (h0, h1, dd) in enumerate(((b - 1.5, b - 1.1, D * 0.35), (b - 1.1, b - 0.75, D * 0.68), (b - 0.75, b - 0.45, D))):
                self.side([(-0.05, h0), (dd, h0 + 0.08), (dd, h1), (-0.05, h1)], x - cw / 2, x + cw / 2, m)
        for i in range(n):
            L = xs[i] + cw / 2; R = xs[i + 1] - cw / 2
            r = (R - L) / 2
            low = b - 0.45 - 0.05
            if r > 0.05:
                self.poly([(L, b), (L, low)] + arcpts(((L + R) / 2, low), r, math.pi, 0, 10) + [(R, low), (R, b)], D - 0.25, D, m)
            self.dark([(L, b - 0.45), (R, b - 0.45), (R, b - 0.3), (L, b - 0.3)], D - 0.27)
        self.merli(a0 - 0.2, a1 + 0.2, b, m, D - 0.45, D + 0.02, swallow=swallow)
        self.side([(-0.05, b - 0.45), (D, b - 0.45), (D, b - 0.25), (-0.05, b - 0.25)], a0 - 0.2, a1 + 0.2, m)


def faces_of(K, x0, y0, x1, y1, H, m, rr=None):
    """le quattro facciate di un blocco: fronte (y0), destra (x1), retro (y1), sinistra (x0)"""
    return [Fac(K, (x0, y0, 0), (1, 0, 0), x1 - x0, H, m, rr), Fac(K, (x1, y0, 0), (0, 1, 0), y1 - y0, H, m, rr),
            Fac(K, (x1, y1, 0), (-1, 0, 0), x1 - x0, H, m, rr), Fac(K, (x0, y1, 0), (0, -1, 0), y1 - y0, H, m, rr)]


def tetto_capanna(K, x0, y0, x1, y1, z, h, over=0.55, t=0.16, m='coppi', travicelli=True, colmo=True, mwall=None, gable_walls=True):
    """tetto a due falde, colmo lungo X; gronda con travicelli, colmo di coppi, timpani"""
    ym = (y0 + y1) / 2
    hw = (y1 - y0) / 2
    sl = h / hw
    prof = [(y0 - over, z - over * sl), (ym, z + h), (y1 + over, z - over * sl), (y1 + over, z - over * sl - t), (ym, z + h - t * 1.2), (y0 - over, z - over * sl - t)]
    K.prism(prof, lambda p, q, e: Vector((e, p, q)), x0 - over * 0.6, x1 + over * 0.6, m)
    if colmo:
        K.prism([(ym - 0.14, z + h - 0.02), (ym + 0.14, z + h - 0.02), (ym + 0.1, z + h + 0.14), (ym - 0.1, z + h + 0.14)], lambda p, q, e: Vector((e, p, q)), x0 - over * 0.6, x1 + over * 0.6, m)
    if gable_walls and mwall:
        for xx, e0, e1 in ((x0, x0, x0 + 0.3), (x1, x1 - 0.3, x1)):
            K.prism([(y0, z), (y1, z), (ym, z + h - 0.05)], lambda p, q, e: Vector((e, p, q)), e0, e1, mwall)
    if travicelli:
        x = x0 + 0.2
        while x < x1 - 0.1:
            for (ya, yb) in ((y0 - over + 0.05, y0 + 0.1), (y1 - 0.1, y1 + over - 0.05)):
                za = z - over * sl - t - 0.02 if ya < y0 else z - 0.25
                zb = z - 0.25 if ya < y0 else z - over * sl - t - 0.02
                K.prism([(ya, za - 0.12), (yb, zb - 0.12), (yb, zb), (ya, za)], lambda p, q, e: Vector((e, p, q)), x - 0.05, x + 0.05, 'legno')
            x += 0.55


def tetto_padiglione(K, x0, y0, x1, y1, z, h, over=0.5, m='coppi'):
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    a = [(x0 - over, y0 - over), (x1 + over, y0 - over), (x1 + over, y1 + over), (x0 - over, y1 + over)]
    dz = -over * h / max((x1 - x0) / 2, (y1 - y0) / 2)
    if abs((x1 - x0) - (y1 - y0)) < 0.5:
        top = [(xm, ym)]
    elif (x1 - x0) > (y1 - y0):
        e = (x1 - x0 - (y1 - y0)) / 2; top = [(xm - e, ym), (xm + e, ym)]
    else:
        e = (y1 - y0 - (x1 - x0)) / 2; top = [(xm, ym - e), (xm, ym + e)]
    bm = K.bm; mi = K.mi(m)
    vb = [bm.verts.new((x, y, z + dz)) for x, y in a]
    vt = [bm.verts.new((x, y, z + h)) for x, y in top]
    if len(vt) == 1:
        for i in range(4):
            bm.faces.new((vb[i], vb[(i + 1) % 4], vt[0])).material_index = mi
    else:
        if (x1 - x0) > (y1 - y0):
            fs = [(vb[0], vb[1], vt[1], vt[0]), (vb[1], vb[2], vt[1]), (vb[2], vb[3], vt[0], vt[1]), (vb[3], vb[0], vt[0])]
        else:
            fs = [(vb[0], vb[1], vt[0]), (vb[1], vb[2], vt[1], vt[0]), (vb[2], vb[3], vt[1]), (vb[3], vb[0], vt[0], vt[1])]
        for f in fs:
            bm.faces.new(f).material_index = mi
    bm.faces.new(vb[::-1]).material_index = mi


def comignolo(K, x, y, z, m='intonaco'):
    K.box(x - 0.32, y - 0.32, z - 1.0, x + 0.32, y + 0.32, z + 1.0, m)
    K.box(x - 0.42, y - 0.42, z + 1.0, x + 0.42, y + 0.42, z + 1.08, 'pietraforte')
    for dx, dy in ((0, -0.33), (0, 0.33)):
        K.plane([(x - 0.12, y + dy * 1.01, z + 0.6), (x + 0.12, y + dy * 1.01, z + 0.6), (x + 0.12, y + dy * 1.01, z + 0.95), (x - 0.12, y + dy * 1.01, z + 0.95)], 'vano')
    # cappello a due coppi
    K.prism([(-0.5, 0), (0.5, 0), (0, 0.3)], lambda p, q, e: Vector((x + e, y + p, z + 1.08 + q)), -0.4, 0.4, 'coppi')


# ================================================================== edifici
def casa(seed, w=8.0, d=11.0, floors=3, coll=None, name='casa', sporto=None, ballatoio=None):
    r = random.Random(seed)
    K = Kit(name)
    hg = 4.3; hf = 3.3
    H = hg + hf * (floors - 1)
    mup = r.choices(['intonaco', 'intonaco_r', 'intonaco_g', 'pietraforte_s', 'filaretto', 'mattone'], [3, 1.5, 1.5, 2, 1.5, 0.6])[0]
    sporto = (r.random() < 0.45) if sporto is None else sporto
    ballatoio = (not sporto and r.random() < 0.4) if ballatoio is None else ballatoio
    sp = 0.85 if sporto else 0.0
    ztop0 = H - hf                     # quota del piano in aggetto
    # corpo: piano terreno di pietra a conci, piani alti
    K.box(0, 0, 0, w, d, hg, 'pietraforte')
    if sporto:
        K.box(0, 0, hg, w, d, ztop0, mup)
        K.box(0, -sp, ztop0, w, d, H, r.choice(['intonaco', 'intonaco_g', mup]))
    else:
        K.box(0, 0, hg, w, d, H, mup)
    F = Fac(K, (0, 0, 0), (1, 0, 0), w, H, mup, r)
    # piano terreno: una o due botteghe e la porta di casa
    nb = 2 if w >= 9.5 else 1
    door_w = 1.15
    if nb == 1:
        bw = min(3.4, w - door_w - 1.6)
        F.bottega(0.6 + bw / 2 + 0.3, bw, 3.5, tenda=r.random() < 0.75)
        F.portal(w - 0.9 - door_w / 2, door_w, 2.7, 'pietraforte')
    else:
        bw = (w - door_w - 2.6) / 2
        F.bottega(0.5 + bw / 2 + 0.3, bw, 3.4, tenda=r.random() < 0.6)
        F.portal(w / 2, door_w, 2.7, 'pietraforte')
        F.bottega(w - 0.5 - bw / 2 - 0.3, bw, 3.4, tenda=r.random() < 0.6)
    F.marcapiano(hg, 'serena' if mup != 'pietraforte_s' else 'pietraforte')
    if r.random() < 0.25:
        F.stemma(w - 0.9 - door_w / 2, 3.35, 0.55, r.choice(['bande', 'partito', 'giglio']))
    # piani alti
    nwin = max(2, int(w / 2.5))
    for fl in range(1, floors):
        b = hg + hf * (fl - 1) + 0.9
        top = (fl == floors - 1)
        if top and sporto:
            FF = Fac(K, (0, -sp, 0), (1, 0, 0), w, H, mup, r)
        else:
            FF = F
        kind = 'arco' if (fl == 1 and r.random() < 0.6) else ('rect' if r.random() < 0.65 else 'arco')
        if fl == 1 and w >= 8.5 and r.random() < 0.45:
            FF.window(w / 2, b, 1.7, 2.1, 'bifora', 'serena' if mup != 'mattone' else 'pietraforte')
            for a in (w * 0.17, w * 0.83):
                FF.window(a, b + 0.1, 0.8, 1.6, kind if kind != 'rect' else 'arco', 'pietraforte')
        else:
            for i in range(nwin):
                a = w * (i + 0.5) / nwin
                FF.window(a, b, 0.85 if kind == 'arco' else 0.8, 1.7 if kind == 'arco' else 1.35, kind,
                          'pietraforte' if mup.startswith('intonaco') else 'serena', shutter=r.choice([None, 'chiuso', 'aperto', None]))
        if not top:
            FF.marcapiano(hg + hf * fl - 0.02, 'pietraforte', 0.12, 0.08)
    if sporto:
        # travi a sbalzo e saettoni sotto il piano sporgente
        x = 0.3
        while x < w:
            F.side([(-0.05, ztop0 - 0.3), (sp + 0.05, ztop0 - 0.3), (sp + 0.05, ztop0), (-0.05, ztop0)], x - 0.1, x + 0.1, 'legno')
            F.side([(0.0, ztop0 - 1.3), (0.08, ztop0 - 1.36), (sp * 0.85, ztop0 - 0.28), (sp * 0.7, ztop0 - 0.28)], x - 0.07, x + 0.07, 'legno')
            x += 0.9
    if ballatoio:
        fl = r.choice(range(1, floors))
        F.ballatoio(w * 0.15, w * 0.85, hg + hf * (fl - 1) + 0.05 + (0 if fl > 1 else 0.0), 1.1, tetto=r.random() < 0.7)
    if mup in ('pietraforte_s', 'filaretto', 'mattone'):
        F.buche(0.3, w - 0.3, hg + 0.4, H - 0.5, 1.4, 1.25, 0.5)
    # tetto
    rh = d * 0.2
    tetto_capanna(K, 0, -sp, w, d, H, rh, 0.6, mwall=mup)
    for k in range(r.choice([1, 1, 2])):
        cx = r.uniform(1.0, w - 1.0); cy = r.choice([d * 0.3, d * 0.7])
        zr = H + rh * (1 - abs(cy - (d - sp) / 2 - (-sp)) / ((d + sp) / 2)) if False else H + rh * (1 - abs(cy - (d - sp) / 2) / ((d + sp) / 2))
        comignolo(K, cx, cy, zr + 0.3, mup if mup.startswith('intonaco') else 'pietraforte_s')
    return K.to_object(coll, name)


def casatorre(seed, w=7.4, H=40.0, coll=None, name='casatorre', coronamento=None):
    r = random.Random(seed)
    K = Kit(name)
    m = r.choice(['pietraforte', 'pietraforte', 'alberese'])
    K.box(0, 0, 0, w, w, H, m)
    FS = faces_of(K, 0, 0, w, w, H, m, r)
    cor = coronamento or r.choice(['apparato', 'merli', 'tetto'])
    for fi, F in enumerate(FS):
        main = fi == 0
        # buche pontaie su tutta l'altezza
        F.buche(0.2, w - 0.2, 1.0, H - 2.5, 1.25, 1.15, 0.8)
        if main:
            F.portal(w / 2, 1.6, 3.6, m, door=True)
        # file di mensole di pietra e porte alte per i ballatoi (case-torri fiorentine e sangimignanesi)
        for k, z in enumerate((9.0, 16.5, 24.0, 31.5)):
            if z > H - 5:
                break
            if fi in (0, 1) and k in (1, 2):
                F.mensole_pietra(0.6, w - 0.6, z - 0.55, 1.25)
            if fi in (0, 1, 3) and r.random() < 0.8:
                F.window(w / 2 + (0 if fi == 0 else r.uniform(-1.5, 1.5)), z + 0.05, 1.05 if k < 2 else 0.7, 2.4 if k < 2 else 1.5, 'arco', m)
            elif fi == 2 and r.random() < 0.5:
                F.window(w / 2, z + 0.3, 0.3, 1.2, 'rect', m)
        # feritoie
        for z in (5.0, 13.0, 20.5, 28.0):
            if z < H - 5 and r.random() < 0.7:
                a = r.choice([1.2, w - 1.2])
                F.dark([(a - 0.07, z), (a + 0.07, z), (a + 0.07, z + 1.0), (a - 0.07, z + 1.0)])
    # ballatoio ligneo sul fronte e sul fianco
    FS[0].ballatoio(0.4, w - 0.4, 16.5, 1.35, tetto=True)
    FS[1].ballatoio(0.4, w - 0.4, 24.0, 1.2, tetto=r.random() < 0.6)
    if cor == 'apparato':
        for F in FS:
            F.apparato(0.0, F.w, H, 0.75, m)
        K.box(0.6, 0.6, H, w - 0.6, w - 0.6, H + 0.1, 'legno')
        tetto_padiglione(K, 0.5, 0.5, w - 0.5, w - 0.5, H + 0.5, 1.2, 0.0)
    elif cor == 'merli':
        for F in FS:
            F.merli(-0.0, F.w, H, m)
    else:
        for F in FS:
            F.marcapiano(H - 0.4, m, 0.3, 0.2)
        tetto_padiglione(K, 0, 0, w, w, H, 1.8, 0.7)
    return K.to_object(coll, name)


def palazzo(seed=3, w=30.0, d=22.0, H=23.0, coll=None, name='palazzo_comune', torre=True):
    """palazzo del Comune (tipo Bargello / Palazzo del Popolo di San Gimignano)"""
    r = random.Random(seed)
    K = Kit(name)
    m = 'pietraforte'
    K.box(0, 0, 0, w, d, H, m)
    FS = faces_of(K, 0, 0, w, d, H, m, r)
    for fi, F in enumerate(FS):
        if fi == 2:
            continue
        nb = max(3, int(F.w / 6.0))
        if fi == 0:
            F.portal(F.w / 2, 3.4, 6.4, m, 'serena', door=True, lunetta='intonaco_g')
            # fila degli stemmi dei podestà sopra il portale e tra le finestre
            for i, s in enumerate(['bande', 'giglio', 'croce', 'giglio', 'partito']):
                F.stemma(F.w / 2 + (i - 2) * 1.5, 8.3, 0.85, s)
        for i in range(nb):
            a = F.w * (i + 0.5) / nb
            if not (fi == 0 and abs(a - F.w / 2) < 3):
                F.window(a, 3.2, 0.7, 1.1, 'rect', 'serena', shutter=None)
            F.window(a, 10.6, 1.9, 3.3, 'bifora', 'serena', m2=None)
            F.window(a, 16.8, 2.1, 3.4, 'trifora' if fi == 0 else 'bifora', 'serena')
        F.marcapiano(10.4, 'serena', 0.2, 0.14)
        F.marcapiano(16.6, 'serena', 0.2, 0.14)
        F.buche(0.4, F.w - 0.4, 1.0, H - 2.5, 1.6, 1.4, 0.35)
        F.apparato(0.0, F.w, H, 0.85, m)
    tetto_padiglione(K, 1.0, 1.0, w - 1.0, d - 1.0, H + 0.6, 2.6, 0.0)
    # campana d'arengo e torre sull'angolo
    if torre:
        tw = 7.5; th = 50.0
        x0, y0 = w - tw - 1.5, d - tw - 1.0
        K.box(x0, y0, H, x0 + tw, y0 + tw, th, m)
        TS = faces_of(K, x0, y0, x0 + tw, y0 + tw, th, m, r)
        for F in TS:
            F.buche(0.2, tw - 0.2, H + 1, th - 6, 1.3, 1.2, 0.7)
            F.window(tw / 2, H + 6.0, 0.35, 1.4, 'rect', 'serena')
            F.window(tw / 2, th - 7.5, 2.4, 4.2, 'arco', 'serena')         # cella campanaria
            F.apparato(0.0, tw, th, 0.8, m)
        K.cyl((x0 + tw / 2, y0 + tw / 2), 0.7, 0.55, th - 6.5, th - 5.4, 'ferro', 12)
        tetto_padiglione(K, x0 + 0.6, y0 + 0.6, x0 + tw - 0.6, y0 + tw - 0.6, th + 0.4, 2.2, 0.0)
        # asta del gonfalone
        K.cyl((x0 + tw / 2, y0 + tw / 2), 0.07, 0.05, th + 2.4, th + 9.0, 'legno', 6)
    ob = K.to_object(coll, name)
    if torre:
        gonfalone(ob, Vector((x0 + tw / 2 + 0.06, y0 + tw / 2, th + 8.7)), 0.0, 2.2, 3.4, coll)
    return ob


def gonfalone(parent, loc, rot, w=3.0, h=5.0, coll=None, m='giglio', name='gonfalone'):
    """drappo con il giglio, appeso per un lato all'asta (bandiera), con pieghe morbide"""
    K = Kit(name)
    nx, nz = 10, 8
    vs = []
    for j in range(nz + 1):
        row = []
        for i in range(nx + 1):
            u = i / nx; v = j / nz
            off = 0.22 * math.sin(u * math.pi * 2.4 + v * 1.3) * u
            row.append(K.bm.verts.new((u * w, off, -v * h)))
        vs.append(row)
    mi = K.mi(m)
    for j in range(nz):
        for i in range(nx):
            f = K.bm.faces.new((vs[j][i], vs[j + 1][i], vs[j + 1][i + 1], vs[j][i + 1])); f.material_index = mi
            for lp, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                lp[K.uv].uv = (a / nx, 1 - b / nz)
    ob = K.to_object(coll, name)
    if parent is not None:
        ob.parent = parent
    ob.location = loc; ob.rotation_euler = (0, 0, rot)
    return ob


def mura(L=60.0, H=11.0, t=2.6, coll=None, name='mura', torri_ogni=0, seed=8):
    """cortina con scarpa, cammino di ronda, merli guelfi squadrati sul fronte esterno (-Y)"""
    r = random.Random(seed)
    K = Kit(name)
    m = 'alberese'
    # profilo con scarpa alla base, estruso lungo X
    K.prism([(-0.9, 0), (t, 0), (t, H), (0, H), (0, 2.8)], lambda p, q, e: Vector((e, p, q)), 0, L, m)
    F = Fac(K, (0, 0, 0), (1, 0, 0), L, H, m, r)
    F.marcapiano(2.8, m, 0.25, 0.08)
    F.buche(0.5, L - 0.5, 3.6, H - 1.2, 1.5, 1.3, 0.6)
    F.merli(0, L, H, m, -0.6, 0.0)
    Fi = Fac(K, (L, t, 0), (-1, 0, 0), L, H, m, r)
    Fi.rect(0, H, L, H + 1.0, 0, 0.45, m)            # parapetto interno basso
    K.box(0, 0.0, H - 0.05, L, t, H + 0.02, 'pietraforte')   # piano del cammino
    for k in range(int(L / 7)):
        x = 3 + k * 7 + r.uniform(-0.5, 0.5)
        F.dark([(x, 6.5), (x + 0.14, 6.5), (x + 0.14, 7.6), (x, 7.6)])
    return K.to_object(coll, name)


def torre_mura(w=8.0, d=7.0, H=17.0, coll=None, name='torre_mura', seed=9):
    r = random.Random(seed)
    K = Kit(name)
    m = 'alberese'
    K.box(0, -d + 2.6, 0, w, 2.6, H, m)
    FS = faces_of(K, 0, -d + 2.6, w, 2.6, H, m, r)
    for fi, F in enumerate(FS):
        F.buche(0.3, F.w - 0.3, 3.0, H - 2, 1.4, 1.3, 0.6)
        F.marcapiano(3.0, m, 0.25, 0.1)
        for z in (6.0, 10.5):
            F.dark([(F.w / 2 - 0.08, z), (F.w / 2 + 0.08, z), (F.w / 2 + 0.08, z + 1.3), (F.w / 2 - 0.08, z + 1.3)])
        F.merli(0, F.w, H, m)
    return K.to_object(coll, name)


def porta(w=15.0, d=10.0, H=27.0, coll=None, name='porta', seed=10):
    """porta urbica a torre (tipo Porta San Niccolò / Porta Romana): fornice ad arco a conci, stemmi, apparato a sporgere"""
    r = random.Random(seed)
    K = Kit(name)
    m = 'pietraforte'
    y0 = -d + 2.6
    K.box(0, y0, 0, w, 2.6, H, m)
    FS = faces_of(K, 0, y0, w, 2.6, H, m, r)
    for fi, F in enumerate(FS):
        F.buche(0.4, F.w - 0.4, 1.0, H - 2.8, 1.4, 1.3, 0.75)
        F.apparato(0.0, F.w, H, 0.85, m)
        if fi in (0, 2):
            F.portal(F.w / 2, 5.6, 9.4, m, 'pietraforte', door=False, t=0.75)
            # battenti ferrati aperti sul fianco del fornice
            F.window(F.w / 2, 15.0, 1.4, 2.6, 'arco', m)
            F.dark([(F.w / 2 - 2.8, 0), (F.w / 2 + 2.8, 0), (F.w / 2 + 2.8, 0.05), (F.w / 2 - 2.8, 0.05)])
        else:
            for z in (7, 13, 19):
                F.dark([(F.w / 2 - 0.08, z), (F.w / 2 + 0.08, z), (F.w / 2 + 0.08, z + 1.3), (F.w / 2 - 0.08, z + 1.3)])
    F = FS[0]
    F.stemma(w / 2, 11.4, 1.5, 'giglio')
    F.stemma(w / 2 - 2.6, 11.0, 1.0, 'croce')
    F.stemma(w / 2 + 2.6, 11.0, 1.0, 'partito')
    # interno del fornice (androne scuro con volta)
    K.box(w / 2 - 2.8, y0 + 0.02, 0, w / 2 + 2.8, 2.58, 0.02, 'lastrico')
    tetto_padiglione(K, 0.7, y0 + 0.7, w - 0.7, 2.6 - 0.7, H + 0.4, 2.0, 0.0)
    ob = K.to_object(coll, name)
    K2 = Kit(name + '_asta')
    K2.cyl((w * 0.5, y0 + 1.5), 0.07, 0.06, H + 2.0, H + 9.0, 'legno', 6)
    a = K2.to_object(coll); a.parent = ob
    gonfalone(ob, Vector((w * 0.5 + 0.06, y0 + 1.5, H + 8.7)), math.radians(0), 2.4, 3.6, coll)
    return ob


def duomo(coll=None, name='duomo', seed=11):
    """chiesa maggiore romanico-toscana: facciata a capanna a fasce bianche e verdi, arcatelle cieche, rosone, tre portali,
    formelle; fianchi a fasce, abside, campanile a fasce con aperture crescenti"""
    r = random.Random(seed)
    K = Kit(name)
    W, Dn, Hn, Ha = 30.0, 56.0, 24.0, 13.5
    xa, xb = 8.5, 21.5
    # corpi
    K.box(xa, 0.6, 0, xb, Dn, Hn, 'fasce')
    K.box(0, 0.6, 0, xa, Dn, Ha, 'fasce'); K.box(xb, 0.6, 0, W, Dn, Ha, 'fasce')
    # tetti (colmo lungo Y)
    hn = 4.0
    K.prism([(xa - 0.5, Hn - 0.3), ((xa + xb) / 2, Hn + hn), (xb + 0.5, Hn - 0.3), (xb + 0.5, Hn - 0.5), ((xa + xb) / 2, Hn + hn - 0.25), (xa - 0.5, Hn - 0.5)],
            lambda p, q, e: Vector((p, e, q)), 0.6, Dn + 0.5, 'coppi_y')
    for x0, x1, hi, lo in ((-0.6, xa, Ha + 2.2, Ha - 0.3), (xb, W + 0.6, Ha + 2.2, Ha - 0.3)):
        if x0 < 0:
            pts = [(x0, lo), (x1, hi), (x1, hi - 0.2), (x0, lo - 0.2)]
        else:
            pts = [(x0, hi), (x1, lo), (x1, lo - 0.2), (x0, hi - 0.2)]
        K.prism(pts, lambda p, q, e: Vector((p, e, q)), 0.6, Dn + 0.5, 'coppi_y')
    # arcatelle e monofore sui fianchi
    for x, side in ((0, -1), (W, 1)):
        Fs = Fac(K, (x, Dn if side < 0 else 0.6, 0), (0, -1, 0) if side < 0 else (0, 1, 0), Dn - 0.6, Ha, 'fasce', r)
        for i in range(9):
            Fs.window(3 + i * 5.8, 5.5, 0.8, 3.0, 'arco', 'marmo_b', 'marmo_v')
        for i in range(int((Dn - 1) / 1.6)):
            a = 0.6 + i * 1.6
            Fs.poly([(a, Ha - 1.0)] + arcpts((a + 0.8, Ha - 1.0), 0.8, math.pi, 0, 6) + [(a + 1.6, Ha - 1.0), (a + 1.6, Ha - 0.6), (a, Ha - 0.6)], 0, 0.12, 'marmo_b')
    for x in (xa, xb):
        Fc = Fac(K, (x, Dn if x == xa else 0.6, Ha), (0, -1, 0) if x == xa else (0, 1, 0), Dn - 0.6, Hn, 'fasce', r)
        for i in range(9):
            Fc.window(3 + i * 5.8, 3.5, 0.9, 3.4, 'arco', 'marmo_b', 'marmo_v')
    # abside semicircolare
    K.cyl(((xa + xb) / 2, Dn), 6.0, 6.0, 0, Hn - 4, 'fasce', 24)
    K.cyl(((xa + xb) / 2, Dn), 6.6, 0.3, Hn - 4, Hn + 0.5, 'coppi_y', 24)
    # facciata
    prof = [(0, 0), (W, 0), (W, Ha + 0.8), (xb, Ha + 3.6), (xb, Hn + 0.4), (W / 2, Hn + hn + 1.2), (xa, Hn + 0.4), (xa, Ha + 3.6), (0, Ha + 0.8)]
    F = Fac(K, (0, 0.6, 0), (1, 0, 0), W, Hn, 'marmo_b', r)
    F.poly(prof, 0.0, 0.6, 'marmo_b')
    FF = Fac(K, (0, 0.0, 0), (1, 0, 0), W, Hn, 'marmo_b', r)
    # zoccolo verde, lesene, cornici lungo gli spioventi
    FF.rect(-0.1, 0, W + 0.1, 0.9, 0, 0.15, 'marmo_v')
    for x in (0.0, xa - 0.5, xb - 0.1, W - 0.6):
        FF.rect(x, 0.9, x + 0.6, (Ha + 0.6) if x in (0.0, W - 0.6) else Hn, 0, 0.12, 'marmo_v')
    for (p0, p1) in zip(prof[2:], prof[3:] + [prof[0]]):
        if p1 == prof[0]:
            break
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy)
        nx, ny = -dy / L * 0.45, dx / L * 0.45
        FF.poly([p0, p1, (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)], 0, 0.22, 'marmo_v')
    # registro inferiore: arcate cieche su semicolonne (tipo San Miniato / Empoli)
    for i in range(5):
        a0 = 0.6 + i * (W - 1.2) / 5; a1 = a0 + (W - 1.2) / 5
        c = (a0 + a1) / 2; rr_ = (a1 - a0) / 2 - 0.3
        FF.poly([(c - rr_ - 0.3, 7.2), (c - rr_, 7.2)] + arcpts((c, 7.2), rr_, math.pi, 0, 14) + [(c + rr_, 7.2), (c + rr_ + 0.3, 7.2), (c + rr_ + 0.3, 7.2 + rr_ + 0.45)] +
                arcpts((c, 7.2), rr_ + 0.3, 0, math.pi, 14)[1:-1] + [(c - rr_ - 0.3, 7.2 + rr_ + 0.45)], 0, 0.14, 'marmo_v')
        for x in (c - rr_ - 0.15, c + rr_ + 0.15):
            p = FF.P(x, 0, 0.2)
            K.cyl((p.x, p.y), 0.16, 0.16, 0.9, 7.2, 'marmo_v', 10)
    # tre portali con lunetta dorata (mosaico)
    FF.portal(W / 2, 4.2, 7.0, 'marmo_b', 'marmo_v', door=True, lunetta='oro', t=0.55)
    FF.portal(xa / 2 + 0.3, 2.6, 5.0, 'marmo_b', 'marmo_v', door=True, t=0.4)
    FF.portal(W - xa / 2 - 0.3, 2.6, 5.0, 'marmo_b', 'marmo_v', door=True, t=0.4)
    FF.rect(0.3, Ha - 0.6, W - 0.3, Ha - 0.3, 0, 0.3, 'marmo_b')
    # loggetta di arcatelle sopra il primo ordine (solo sulla navata)
    n = 9
    for i in range(n):
        a0 = xa + 0.4 + i * (xb - xa - 0.8) / n; a1 = a0 + (xb - xa - 0.8) / n
        FF.arched_dark(a0 + 0.12, a1 - 0.12, Ha + 0.4, Ha + 2.2)
        FF.conci(((a0 + a1) / 2, Ha + 2.2), (a1 - a0) / 2 - 0.12, 0.12, 0, 0.12, 'marmo_b', n=5, m2='marmo_v')
        p = FF.P(a1, 0, 0.18)
        if i < n - 1:
            K.cyl((p.x, p.y), 0.08, 0.08, Ha + 0.4, Ha + 2.2, 'marmo_b', 8)
    # rosone
    rc = (W / 2, Hn - 0.6); R = 2.7
    FF.dark(arcpts(rc, R, 0, 2 * math.pi, 32)[:-1], 0.02)
    FF.conci(rc, R, 0.35, 0, 0.2, 'marmo_b', n=24, a0=0, a1=2 * math.pi, m2='marmo_v')
    FF.poly(arcpts(rc, 0.42, 0, 2 * math.pi, 16)[:-1], 0, 0.22, 'marmo_b')
    for k in range(12):
        t = 2 * math.pi * k / 12
        ca, sa = math.cos(t), math.sin(t)
        q = [(-0.06, 0.42), (0.06, 0.42), (0.06, R), (-0.06, R)]
        FF.poly([(rc[0] + x * -sa + y * ca, rc[1] + x * ca + y * sa) for x, y in q], 0, 0.16, 'marmo_b')
    # formelle (quadrati e rombi verdi intarsiati) nelle parti alte delle navatelle e nel timpano
    for (x0, x1) in ((0.9, xa - 0.9), (xb + 0.9, W - 0.9)):
        nn = int((x1 - x0) / 1.6)
        for i in range(nn):
            c = x0 + (i + 0.5) * (x1 - x0) / nn
            for zz in (Ha - 2.0,):
                FF.poly([(c, zz - 0.55), (c + 0.55, zz), (c, zz + 0.55), (c - 0.55, zz)], 0, 0.05, 'marmo_v')
    for i in range(5):
        c = W / 2 + (i - 2) * 1.5
        zz = Hn + 2.4 - abs(i - 2) * 0.55
        FF.rect(c - 0.4, zz - 0.4, c + 0.4, zz + 0.4, 0, 0.05, 'marmo_v')
        FF.rect(c - 0.22, zz - 0.22, c + 0.22, zz + 0.22, 0.05, 0.08, 'marmo_r' if i == 2 else 'marmo_b')
    # croce sul vertice
    top = Hn + hn + 1.2
    FF.rect(W / 2 - 0.12, top, W / 2 + 0.12, top + 2.2, 0, 0.24, 'ferro')
    FF.rect(W / 2 - 0.7, top + 1.3, W / 2 + 0.7, top + 1.55, 0, 0.24, 'ferro')
    ob = K.to_object(coll, name)
    # campanile
    KC = Kit(name + '_campanile')
    cw = 8.5; ch = 50.0
    cx0, cy0 = W + 4.0, 6.0
    KC.box(cx0, cy0, 0, cx0 + cw, cy0 + cw, ch, 'fasce')
    for F in faces_of(KC, cx0, cy0, cx0 + cw, cy0 + cw, ch, 'fasce', r):
        F.rect(-0.05, 0, 0.6, ch, 0, 0.15, 'marmo_b'); F.rect(F.w - 0.6, 0, F.w + 0.05, ch, 0, 0.15, 'marmo_b')
        for z, kind, ww in ((14.0, 'arco', 0.9), (22.0, 'bifora', 2.2), (30.5, 'bifora', 2.6), (39.0, 'trifora', 3.6)):
            F.window(cw / 2, z, ww, 3.6 if kind != 'arco' else 2.6, kind, 'marmo_b', 'marmo_v')
            F.marcapiano(z - 0.8, 'marmo_b', 0.3, 0.2, 0.0, cw)
            # archetti pensili sotto ogni cornice
            for i in range(7):
                a = 0.7 + i * (cw - 1.4) / 7
                F.poly([(a, z - 1.3)] + arcpts((a + (cw - 1.4) / 14, z - 1.3), (cw - 1.4) / 14, math.pi, 0, 6) + [(a + (cw - 1.4) / 7, z - 1.3), (a + (cw - 1.4) / 7, z - 0.8), (a, z - 0.8)], 0, 0.12, 'marmo_b')
        F.marcapiano(ch - 0.6, 'marmo_b', 0.6, 0.4, -0.3, cw + 0.3)
    tetto_padiglione(KC, cx0, cy0, cx0 + cw, cy0 + cw, ch, 7.5, 0.3)
    KC.box(cx0 + cw / 2 - 0.1, cy0 + cw / 2 - 0.1, ch + 7.5, cx0 + cw / 2 + 0.1, cy0 + cw / 2 + 0.1, ch + 9.5, 'ferro')
    KC.box(cx0 + cw / 2 - 0.6, cy0 + cw / 2 - 0.1, ch + 8.6, cx0 + cw / 2 + 0.6, cy0 + cw / 2 + 0.1, ch + 8.8, 'ferro')
    c = KC.to_object(coll); c.parent = ob
    return ob
