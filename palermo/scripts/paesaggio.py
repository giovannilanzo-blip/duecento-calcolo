# -*- coding: utf-8 -*-
"""
Paesaggio di dettaglio (campagna toscana del Duecento) per le riprese ravvicinate: campi irregolari con rilievo
(grano a spighe mosse dal vento, arati a solchi, stoppie, prati), prode, fossi, siepi, alberi isolati, vigne a filari
con pali e tralci, oliveti, cipressi e querce variati, strade di terra con carreggiate, casa colonica con aia, pagliai,
orto e recinto, fiume con rive di ghiaia, canneti e mulino con ruota.  Tutto in metri; fili d'erba e spighe sono
ISTANZE di geometry nodes (distribuite sulle superfici), con oscillazione al vento legata al tempo della scena.
"""
import math, random, os
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, noise
import edifici as E
from edifici import srgb, MAT, Kit, NB

_P = {}


def proto_coll():
    c = bpy.data.collections.get('prototipi')
    if c is None:
        c = bpy.data.collections.new('prototipi')
        bpy.context.scene.collection.children.link(c)
        c.hide_render = True; c.hide_viewport = True
    return c


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


# ------------------------------------------------------------------ materiali del paesaggio
def m_rand(name, c, var=0.25, rough=0.8, grad=None, sheen=0.0):
    """colore variato per istanza (Object Info > Random) e, se grad, sfumato in altezza (coordinate oggetto Z 0..1)"""
    B = NB(name)
    oi = B.n('ShaderNodeObjectInfo')
    col = B.ramp(oi.outputs['Random'], [(0.0, tuple(x * (1 - var) for x in c)), (0.5, c), (1.0, tuple(min(1, x * (1 + var)) for x in c))])
    if grad:
        tc = B.n('ShaderNodeTexCoord')
        sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(tc.outputs['Object'], sp.inputs[0])
        g = B.ramp(sp.outputs['Z'], [(0.0, grad[0]), (grad[2], (1, 1, 1))])
        col = B.mix(1.0, col, g, 'MULTIPLY')
    B.b.inputs['Roughness'].default_value = rough
    try:
        B.b.inputs['Subsurface Weight'].default_value = 0.0
        if sheen:
            B.b.inputs['Sheen Weight'].default_value = sheen
    except Exception:
        pass
    return B.done(col, c)


def m_terra(name, c=(0.30, 0.21, 0.14), c2=(0.20, 0.14, 0.09), scale=0.8, bumps=0.4, grass=None):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    nz = B.noise(tc.outputs['Object'], scale, 6, 0.6)
    fine = B.noise(tc.outputs['Object'], 12.0, 4, 0.6)
    col = B.mix(nz.outputs['Fac'], c2, c)
    col = B.mix(0.4, col, B.ramp(fine.outputs['Fac'], [(0.3, (0.8, 0.8, 0.8)), (0.7, (1.15, 1.15, 1.15))]), 'MULTIPLY')
    if grass:
        gz = B.noise(tc.outputs['Object'], 0.35, 4, 0.6)
        col = B.mix(B.math('GREATER_THAN', gz.outputs['Fac'], grass[1]), col, grass[0])
    B.bump(B.math('ADD', fine.outputs['Fac'], B.math('MULTIPLY', nz.outputs['Fac'], 0.5)), bumps, 0.05)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, c)


def m_ghiaia(name):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    vo = B.n('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 9.0
    B.L.new(tc.outputs['Object'], vo.inputs['Vector'])
    vf = B.n('ShaderNodeTexVoronoi'); vf.feature = 'DISTANCE_TO_EDGE'; vf.inputs['Scale'].default_value = 9.0
    B.L.new(tc.outputs['Object'], vf.inputs['Vector'])
    col = B.ramp(vo.outputs['Color'], [(0.0, srgb((120, 112, 98))), (0.5, srgb((168, 160, 142))), (1.0, srgb((140, 124, 104)))])
    col = B.mix(B.math('LESS_THAN', vf.outputs['Distance'], 0.06), col, srgb((70, 64, 54)))
    B.bump(B.math('MINIMUM', B.math('MULTIPLY', vf.outputs['Distance'], 6.0), 1.0), 0.6, 0.05)
    B.b.inputs['Roughness'].default_value = 0.8
    return B.done(col, srgb((150, 140, 120)))


def m_acqua(name):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 3.0, 1.0)
    B.L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = B.noise(mp.outputs['Vector'], 0.9, 6, 0.6)
    B.bump(nz.outputs['Fac'], 0.12, 0.05)
    B.b.inputs['Roughness'].default_value = 0.04
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.6
    except Exception:
        pass
    return B.done(srgb((44, 60, 54)), srgb((44, 60, 54)))


def m_paglia(name):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (8.0, 8.0, 1.0)
    B.L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = B.noise(mp.outputs['Vector'], 4.0, 6, 0.7)
    col = B.ramp(nz.outputs['Fac'], [(0.3, srgb((120, 96, 52))), (0.7, srgb((206, 178, 112)))])
    B.bump(nz.outputs['Fac'], 0.6, 0.03)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((190, 160, 100)))


def PM(k):
    if k in _P and _P[k].name in bpy.data.materials:
        return _P[k]
    f = {
        'spiga': lambda: m_rand('spiga', srgb((214, 170, 86)), 0.18, 0.7, ((0.75, 0.80, 0.55), 0.0, 0.9)),
        'stelo': lambda: m_rand('stelo', srgb((196, 160, 84)), 0.2, 0.7, ((0.6, 0.7, 0.45), 0.0, 0.8)),
        'erba': lambda: m_rand('erba', srgb((98, 122, 52)), 0.35, 0.7, ((0.45, 0.5, 0.4), 0.0, 1.0)),
        'erba_secca': lambda: m_rand('erba_secca', srgb((168, 150, 88)), 0.3, 0.8, ((0.6, 0.6, 0.5), 0.0, 1.0)),
        'stoppia': lambda: m_rand('stoppia', srgb((212, 190, 130)), 0.2, 0.8),
        'canna': lambda: m_rand('canna', srgb((112, 128, 66)), 0.3, 0.6, ((0.6, 0.55, 0.45), 0.0, 0.7)),
        'pennacchio': lambda: m_rand('pennacchio', srgb((150, 120, 96)), 0.2, 0.9),
        'foglia_vite': lambda: m_rand('foglia_vite', srgb((86, 116, 46)), 0.3, 0.7),
        'olivo': lambda: m_rand('olivo', srgb((104, 116, 82)), 0.22, 0.75),
        'quercia': lambda: m_rand('quercia', srgb((58, 78, 36)), 0.25, 0.8),
        'cipresso': lambda: m_rand('cipresso', srgb((36, 54, 30)), 0.2, 0.8),
        'pino': lambda: m_rand('pino', srgb((50, 68, 36)), 0.2, 0.8),
        'pioppo': lambda: m_rand('pioppo', srgb((74, 96, 44)), 0.25, 0.75),
        'siepe': lambda: m_rand('siepe', srgb((60, 82, 38)), 0.3, 0.8),
        'ortaggi': lambda: m_rand('ortaggi', srgb((80, 128, 50)), 0.3, 0.7),
        'corteccia': lambda: m_rand('corteccia', srgb((82, 72, 60)), 0.2, 0.9),
        'corteccia_o': lambda: m_rand('corteccia_o', srgb((96, 90, 80)), 0.2, 0.9),
        'palo': lambda: m_rand('palo', srgb((110, 88, 62)), 0.2, 0.9),
        'terra_campo': lambda: m_terra('terra_campo', srgb((122, 94, 64)), srgb((92, 70, 48)), 0.6, 0.5),
        'terra_arata': lambda: m_terra('terra_arata', srgb((112, 80, 52)), srgb((70, 50, 34)), 1.5, 1.0),
        'terra_stoppie': lambda: m_terra('terra_stoppie', srgb((176, 150, 104)), srgb((140, 116, 80)), 0.8, 0.3),
        'terra_strada': lambda: m_terra('terra_strada', srgb((176, 152, 116)), srgb((140, 118, 88)), 0.7, 0.35),
        'prato_suolo': lambda: m_terra('prato_suolo', srgb((92, 104, 50)), srgb((70, 80, 38)), 0.5, 0.3, (srgb((124, 116, 60)), 0.62)),
        'terra_vigna': lambda: m_terra('terra_vigna', srgb((128, 104, 70)), srgb((96, 80, 54)), 0.8, 0.4, (srgb((96, 108, 52)), 0.55)),
        'aia': lambda: m_terra('aia', srgb((150, 128, 100)), srgb((120, 100, 78)), 0.9, 0.25, (srgb((136, 92, 66)), 0.6)),
        'ghiaia': lambda: m_ghiaia('ghiaia'),
        'acqua': lambda: m_acqua('acqua_fiume'),
        'paglia': lambda: m_paglia('paglia'),
        'terra_grano': lambda: m_terra('terra_grano', srgb((178, 142, 74)), srgb((140, 110, 58)), 0.7, 0.3),
        'fango': lambda: m_terra('fango', srgb((70, 62, 46)), srgb((50, 44, 34)), 1.0, 0.3),
    }[k]
    _P[k] = f()
    return _P[k]


# ------------------------------------------------------------------ prototipi (fili, spighe, alberi)
def _mesh(name, verts, faces, mats, fmat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    if fmat:
        for p, i in zip(me.polygons, fmat):
            p.material_index = i
    for p in me.polygons:
        p.use_smooth = smooth
    me.update()
    return link(bpy.data.objects.new(name, me), proto_coll())


def blade(name, h, w, bend, mat, seg=3, ear=None):
    """filo piegato (nastro a punta); ear = (lunghezza, larghezza, materiale) per la spiga in cima"""
    vs = []; fs = []; fm = []
    for i in range(seg + 1):
        t = i / seg
        z = h * t
        x = bend * t * t
        ww = w * (1 - 0.85 * t) if not ear else w * (1 - 0.3 * t)
        vs += [(x - ww / 2, 0, z), (x + ww / 2, 0, z)]
        if i:
            a = 2 * (i - 1)
            fs.append((a, a + 1, a + 3, a + 2)); fm.append(0)
    mats = [mat]
    if ear:
        L, W, em = ear
        mats.append(em)
        x0 = bend; z0 = h
        for ang in (0, math.pi / 2):
            ca, sa = math.cos(ang), math.sin(ang)
            b = len(vs)
            pts = [(0, 0), (W / 2, L * 0.3), (W * 0.35, L * 0.85), (0, L * 1.05), (-W * 0.35, L * 0.85), (-W / 2, L * 0.3)]
            for px, pz in pts:
                vs.append((x0 + px * ca + bend * 0.15 * pz / L, px * sa, z0 + pz))
            fs.append(tuple(range(b, b + 6))); fm.append(1)
        # reste (barbe) in cima
        b = len(vs)
        vs += [(x0 - 0.003, 0, z0 + L), (x0 + 0.003, 0, z0 + L), (x0 + bend * 0.3, 0, z0 + L + 0.07)]
        fs.append((b, b + 1, b + 2)); fm.append(1)
    return _mesh(name, vs, fs, mats, fm)


def blob_tree(name, kind, seed, h=1.0):
    """albero a chiome di blob irregolari (alta = 1): olivo, quercia, pino, pioppo; tronco storto"""
    r = random.Random(seed)
    bm = bmesh.new()
    mi_tr, mi_cr = 0, 1
    def trunk(pts, r0, r1):
        for i in range(len(pts) - 1):
            a, b = Vector(pts[i]), Vector(pts[i + 1])
            d = b - a
            rr0 = r0 + (r1 - r0) * i / (len(pts) - 1); rr1 = r0 + (r1 - r0) * (i + 1) / (len(pts) - 1)
            res = bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=rr0, radius2=rr1, depth=d.length,
                                        matrix=Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
            for f in {f for v in res['verts'] for f in v.link_faces}:
                f.material_index = mi_tr
    def blob(c, s, sub=2, lump=0.3):
        res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        off = Vector((r.random() * 9, r.random() * 9, r.random() * 9))
        for v in res['verts']:
            n = noise.noise(v.co * 1.7 + off)
            k = 1 + lump * n + 0.12 * noise.noise(v.co * 4.5 + off)
            v.co = Vector((c[0] + v.co.x * s[0] * k, c[1] + v.co.y * s[1] * k, c[2] + v.co.z * s[2] * k))
        for f in {f for v in res['verts'] for f in v.link_faces}:
            f.material_index = mi_cr
    if kind == 'olivo':
        lean = Vector((r.uniform(-0.12, 0.12), r.uniform(-0.12, 0.12), 0))
        trunk([(0, 0, 0), (lean.x * 0.5 + 0.03, lean.y * 0.5, 0.2), (lean.x, lean.y, 0.38)], 0.09, 0.05)
        trunk([(lean.x, lean.y, 0.36), (lean.x - 0.18, lean.y + 0.05, 0.55)], 0.04, 0.025)
        trunk([(lean.x, lean.y, 0.36), (lean.x + 0.2, lean.y - 0.06, 0.58)], 0.04, 0.025)
        for k in range(r.randint(5, 8)):
            a = r.uniform(0, 2 * math.pi); d = r.uniform(0.05, 0.32)
            blob((lean.x + d * math.cos(a), lean.y + d * math.sin(a), r.uniform(0.55, 0.85)), (r.uniform(0.16, 0.26),) * 2 + (r.uniform(0.11, 0.17),), 2, 0.45)
    elif kind == 'quercia':
        trunk([(0, 0, 0), (0.02, 0.01, 0.25), (-0.02, 0.0, 0.45)], 0.06, 0.04)
        for k in range(r.randint(7, 10)):
            a = r.uniform(0, 2 * math.pi); d = r.uniform(0.0, 0.3)
            blob((d * math.cos(a), d * math.sin(a), r.uniform(0.5, 0.85)), (r.uniform(0.2, 0.3),) * 2 + (r.uniform(0.16, 0.22),), 2, 0.4)
    elif kind == 'pino':
        trunk([(0, 0, 0), (0.05, 0, 0.4), (0.08, 0.02, 0.75)], 0.035, 0.025)
        for k in range(6):
            a = r.uniform(0, 2 * math.pi); d = r.uniform(0.0, 0.3)
            blob((0.08 + d * math.cos(a), 0.02 + d * math.sin(a), r.uniform(0.8, 0.9)), (r.uniform(0.18, 0.26),) * 2 + (0.08,), 2, 0.35)
    elif kind == 'vite':
        trunk([(0, 0, 0), (0.03, 0.01, 0.35), (-0.02, 0.0, 0.75)], 0.035, 0.025)
        for k in range(4):
            blob((r.uniform(-0.35, 0.35), r.uniform(-0.06, 0.06), r.uniform(0.95, 1.35)), (r.uniform(0.28, 0.42), 0.2, r.uniform(0.16, 0.24)), 2, 0.5)
    elif kind == 'pioppo':
        trunk([(0, 0, 0), (0, 0, 0.3)], 0.03, 0.025)
        for k in range(5):
            blob((r.uniform(-0.04, 0.04), r.uniform(-0.04, 0.04), 0.3 + k * 0.13), (0.12, 0.12, 0.17), 2, 0.6)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(PM('corteccia_o' if kind == 'olivo' else 'corteccia'))
    me.materials.append(PM('foglia_vite' if kind == 'vite' else kind))
    for p in me.polygons:
        p.use_smooth = True
    return link(bpy.data.objects.new(name, me), proto_coll())


def cipresso(name, seed, slim=1.0):
    r = random.Random(seed)
    bm = bmesh.new()
    seg = 10
    rings = [(0.0, 0.03), (0.04, 0.03), (0.06, 0.07), (0.2, 0.095), (0.4, 0.1), (0.6, 0.085), (0.78, 0.06), (0.9, 0.032), (0.97, 0.012), (1.0, 0.0)]
    off = Vector((r.random() * 9, r.random() * 9, 0))
    prev = None
    for z, rad in rings:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            p = Vector((math.cos(a), math.sin(a), z * 6))
            rr = rad * slim * (1 + 0.28 * noise.noise(p * 1.3 + off))
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        if prev:
            for k in range(seg):
                bm.faces.new((prev[k], prev[(k + 1) % seg], ring[(k + 1) % seg], ring[k]))
        prev = ring
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(PM('cipresso'))
    for p in me.polygons:
        p.use_smooth = True
    return link(bpy.data.objects.new(name, me), proto_coll())


def protos():
    if 'spiga_0' in bpy.data.objects:
        return
    sp = []
    for i, (h, b) in enumerate(((1.0, 0.05), (0.9, -0.06), (1.05, 0.09), (0.95, 0.0))):
        sp.append(blade('spiga_%d' % i, h * 0.92, 0.008, b, PM('stelo'), 3, (0.10, 0.028, PM('spiga'))))
    for i, (h, b) in enumerate(((0.28, 0.06), (0.22, -0.05), (0.35, 0.1), (0.18, 0.03), (0.3, -0.09))):
        blade('erba_%d' % i, h, 0.018, b, PM('erba'), 3)
        blade('erbas_%d' % i, h * 0.8, 0.014, b, PM('erba_secca'), 3)
    for i, h in enumerate((0.10, 0.14, 0.08)):
        blade('stoppia_%d' % i, h, 0.012, 0.01, PM('stoppia'), 1)
    for i, (h, b) in enumerate(((2.2, 0.2), (1.9, -0.15), (2.5, 0.3))):
        blade('canna_%d' % i, h, 0.035, b, PM('canna'), 4, (0.25, 0.08, PM('pennacchio')))
    for i in range(3):
        blob_tree('olivo_%d' % i, 'olivo', 10 + i)
        blob_tree('quercia_%d' % i, 'quercia', 20 + i)
        cipresso('cipresso_%d' % i, 30 + i, (0.8, 1.0, 1.2)[i])
    blob_tree('pino_0', 'pino', 40)
    for i in range(3):
        blob_tree('vite_%d' % i, 'vite', 50 + i)
    blob_tree('pioppo_0', 'pioppo', 41)
    # cespi: molti fili in una sola mesh (10 volte meno istanze)
    def cespo(name, members, n, rad, seed):
        r = random.Random(seed)
        bm = bmesh.new()
        mats = []
        for k in range(n):
            src = bpy.data.objects[r.choice(members)].data
            tmp = src.copy()
            a = r.uniform(0, 2 * math.pi); d = rad * math.sqrt(r.random())
            M = Matrix.Translation((d * math.cos(a), d * math.sin(a), 0)) @ Matrix.Rotation(r.uniform(0, 6.283), 4, 'Z') @                 Matrix.Rotation(r.uniform(-0.12, 0.12), 4, 'X') @ Matrix.Diagonal((1, 1, r.uniform(0.85, 1.15), 1))
            tmp.transform(M)
            for i, ms in enumerate(src.materials):
                if ms not in mats:
                    mats.append(ms)
            remap = [mats.index(ms) for ms in src.materials]
            for p in tmp.polygons:
                p.material_index = remap[p.material_index]
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        for ms in mats:
            me.materials.append(ms)
        return link(bpy.data.objects.new(name, me), proto_coll())
    sp_ = ['spiga_%d' % i for i in range(4)]; er_ = ['erba_%d' % i for i in range(5)]; es_ = ['erbas_%d' % i for i in range(5)]
    for i in range(4):
        cespo('c_spiga_%d' % i, sp_, 12, 0.22, 60 + i)
        cespo('c_erba_%d' % i, er_, 10, 0.18, 70 + i)
        cespo('c_erbas_%d' % i, es_ + er_[:2], 10, 0.2, 80 + i)
        cespo('c_stoppia_%d' % i, ['stoppia_0', 'stoppia_1', 'stoppia_2', 'erbas_3'], 9, 0.2, 90 + i)
        cespo('c_canna_%d' % i, ['canna_0', 'canna_1', 'canna_2'], 6, 0.35, 95 + i)
    # gruppi di varianti
    for g, names in (('g_spiga', ['c_spiga_%d' % i for i in range(4)]), ('g_erba', ['c_erba_%d' % i for i in range(4)]),
                     ('g_erbas', ['c_erbas_%d' % i for i in range(4)]),
                     ('g_stoppia', ['c_stoppia_%d' % i for i in range(4)]), ('g_canna', ['c_canna_%d' % i for i in range(4)]),
                     ('g_olivo', ['olivo_%d' % i for i in range(3)]), ('g_quercia', ['quercia_%d' % i for i in range(3)]),
                     ('g_cipresso', ['cipresso_%d' % i for i in range(3)]), ('g_vite', ['vite_%d' % i for i in range(3)]),
                     ('g_pioppo', ['pioppo_0']), ('g_pino', ['pino_0'])):
        c = bpy.data.collections.new(g)
        proto_coll().children.link(c)
        for n in names:
            c.objects.link(bpy.data.objects[n])


# ------------------------------------------------------------------ dispersione con geometry nodes
def scatter(surface, group, density, smin, smax, wind=0.0, tilt=0.12, seed=0, zscale=None, name=None, align=False):
    """istanze di una collezione di varianti sulle facce di 'surface' (densità per m²), rotazione casuale, vento"""
    ng = bpy.data.node_groups.new(name or ('sp_' + surface.name), 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; L = ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    dp = N.new('GeometryNodeDistributePointsOnFaces'); dp.distribute_method = 'RANDOM'
    dp.inputs['Density'].default_value = density; dp.inputs['Seed'].default_value = seed
    L.new(gi.outputs[0], dp.inputs['Mesh'])
    ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = bpy.data.collections[group]
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    ci.transform_space = 'ORIGINAL'
    iop = N.new('GeometryNodeInstanceOnPoints'); iop.inputs['Pick Instance'].default_value = True
    L.new(dp.outputs['Points'], iop.inputs['Points']); L.new(ci.outputs['Instances'], iop.inputs['Instance'])
    rv = N.new('FunctionNodeRandomValue'); rv.data_type = 'FLOAT'; rv.inputs[2].default_value = 0.0; rv.inputs[3].default_value = 2 * math.pi
    rv.inputs['Seed'].default_value = seed + 1
    sv = N.new('FunctionNodeRandomValue'); sv.data_type = 'FLOAT'; sv.inputs[2].default_value = smin; sv.inputs[3].default_value = smax
    sv.inputs['Seed'].default_value = seed + 2
    tx = N.new('FunctionNodeRandomValue'); tx.data_type = 'FLOAT'; tx.inputs[2].default_value = -tilt; tx.inputs[3].default_value = tilt; tx.inputs['Seed'].default_value = seed + 3
    ty = N.new('FunctionNodeRandomValue'); ty.data_type = 'FLOAT'; ty.inputs[2].default_value = -tilt; ty.inputs[3].default_value = tilt; ty.inputs['Seed'].default_value = seed + 4
    ii = N.new('FunctionNodeRandomValue'); ii.data_type = 'INT'; ii.inputs[4].default_value = 0; ii.inputs[5].default_value = 50; ii.inputs['Seed'].default_value = seed + 5
    L.new(ii.outputs[2], iop.inputs['Instance Index'])
    cx = N.new('ShaderNodeMath'); cx.operation = 'ADD'; cy = N.new('ShaderNodeMath'); cy.operation = 'ADD'
    L.new(tx.outputs[1], cx.inputs[0]); L.new(ty.outputs[1], cy.inputs[0])
    if wind > 0:
        pos = N.new('GeometryNodeInputPosition')
        st = N.new('GeometryNodeInputSceneTime')
        nz = N.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'; nz.inputs['Scale'].default_value = 0.12; nz.inputs['Detail'].default_value = 2
        tm = N.new('ShaderNodeMath'); tm.operation = 'MULTIPLY'; tm.inputs[1].default_value = 0.5
        L.new(st.outputs['Seconds'], tm.inputs[0])
        vm = N.new('ShaderNodeVectorMath'); vm.operation = 'ADD'; vm.inputs[1].default_value = (0, 0, 0)
        # raffiche che scorrono nella direzione del vento (+X): posizione - velocità * tempo
        sh = N.new('ShaderNodeCombineXYZ'); mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = -3.0
        L.new(st.outputs['Seconds'], mm.inputs[0]); L.new(mm.outputs[0], sh.inputs['X'])
        L.new(pos.outputs[0], vm.inputs[0]); L.new(sh.outputs[0], vm.inputs[1])
        L.new(vm.outputs[0], nz.inputs['Vector']); L.new(tm.outputs[0], nz.inputs['W'])
        sub = N.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = 0.35
        L.new(nz.outputs['Fac'], sub.inputs[0])
        wv = N.new('ShaderNodeMath'); wv.operation = 'MULTIPLY'; wv.inputs[1].default_value = wind
        L.new(sub.outputs[0], wv.inputs[0])
        # piega attorno a Y (verso +X)
        L.new(wv.outputs[0], cy.inputs[1])
        cx.inputs[1].default_value = 0.0
    else:
        cx.inputs[1].default_value = 0.0; cy.inputs[1].default_value = 0.0
    eul = N.new('ShaderNodeCombineXYZ')
    L.new(cx.outputs[0], eul.inputs['X']); L.new(cy.outputs[0], eul.inputs['Y']); L.new(rv.outputs[1], eul.inputs['Z'])
    # la rotazione del vento va applicata nel mondo: l'ordine XYZ con Z per ultimo farebbe girare la piega con la rotazione
    # casuale; per questo si ruota prima in Z (istanza) e poi si inclina con Rotate Instances nello spazio globale
    e1 = N.new('ShaderNodeCombineXYZ'); L.new(rv.outputs[1], e1.inputs['Z'])
    r2 = N.new('GeometryNodeRotateInstances')
    try:
        r2.inputs['Local Space'].default_value = False
    except Exception:
        pass
    pp = N.new('GeometryNodeInputPosition')          # perno = piede dell'istanza (non l'origine dell'oggetto)
    L.new(pp.outputs[0], r2.inputs['Pivot Point'])
    e2 = N.new('ShaderNodeCombineXYZ'); L.new(cx.outputs[0], e2.inputs['X']); L.new(cy.outputs[0], e2.inputs['Y'])
    if hasattr(bpy.types, 'FunctionNodeEulerToRotation'):
        c1 = N.new('FunctionNodeEulerToRotation'); L.new(e1.outputs[0], c1.inputs[0]); L.new(c1.outputs[0], iop.inputs['Rotation'])
        c2 = N.new('FunctionNodeEulerToRotation'); L.new(e2.outputs[0], c2.inputs[0]); L.new(c2.outputs[0], r2.inputs['Rotation'])
    else:
        L.new(e1.outputs[0], iop.inputs['Rotation']); L.new(e2.outputs[0], r2.inputs['Rotation'])
    if zscale:
        sc = N.new('ShaderNodeCombineXYZ')
        mxy = N.new('ShaderNodeMath'); mxy.operation = 'MULTIPLY'; mxy.inputs[1].default_value = zscale
        L.new(sv.outputs[1], mxy.inputs[0])
        L.new(mxy.outputs[0], sc.inputs['X']); L.new(mxy.outputs[0], sc.inputs['Y']); L.new(sv.outputs[1], sc.inputs['Z'])
        L.new(sc.outputs[0], iop.inputs['Scale'])
    else:
        L.new(sv.outputs[1], iop.inputs['Scale'])
    L.new(iop.outputs['Instances'], r2.inputs['Instances'])
    if align:
        pass
    jg = N.new('GeometryNodeJoinGeometry')
    L.new(r2.outputs['Instances'], jg.inputs[0]); L.new(gi.outputs[0], jg.inputs[0])
    L.new(jg.outputs[0], go.inputs[0])
    md = surface.modifiers.new('dispersione', 'NODES'); md.node_group = ng
    return surface


def instances_at(name, group, pts, coll=None):
    """istanze di una collezione di varianti in punti dati: pts = lista di (x, y, z, scala, rotz, scala_xy)"""
    me = bpy.data.meshes.new('pt_' + name)
    arr = np.array(pts, dtype=np.float32)
    me.vertices.add(len(arr)); me.vertices.foreach_set('co', arr[:, :3].ravel())
    for i, k in ((3, 'sc'), (4, 'rz'), (5, 'sxy')):
        a = me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set('value', arr[:, i] if arr.shape[1] > i else np.ones(len(arr), np.float32))
    ob = link(bpy.data.objects.new('ist_' + name, me), coll)
    ng = bpy.data.node_groups.new('gi_' + name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; L = ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = bpy.data.collections[group]
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    iop = N.new('GeometryNodeInstanceOnPoints'); iop.inputs['Pick Instance'].default_value = True
    L.new(gi.outputs[0], iop.inputs['Points']); L.new(ci.outputs['Instances'], iop.inputs['Instance'])
    ii = N.new('FunctionNodeRandomValue'); ii.data_type = 'INT'; ii.inputs[4].default_value = 0; ii.inputs[5].default_value = 50
    L.new(ii.outputs[2], iop.inputs['Instance Index'])
    na = {}
    for k in ('sc', 'rz', 'sxy'):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = 'FLOAT'; a.inputs['Name'].default_value = k; na[k] = a.outputs['Attribute']
    cr = N.new('ShaderNodeCombineXYZ'); L.new(na['rz'], cr.inputs['Z'])
    if hasattr(bpy.types, 'FunctionNodeEulerToRotation'):
        c1 = N.new('FunctionNodeEulerToRotation'); L.new(cr.outputs[0], c1.inputs[0]); L.new(c1.outputs[0], iop.inputs['Rotation'])
    else:
        L.new(cr.outputs[0], iop.inputs['Rotation'])
    mx = N.new('ShaderNodeMath'); mx.operation = 'MULTIPLY'; L.new(na['sc'], mx.inputs[0]); L.new(na['sxy'], mx.inputs[1])
    cs = N.new('ShaderNodeCombineXYZ'); L.new(mx.outputs[0], cs.inputs['X']); L.new(mx.outputs[0], cs.inputs['Y']); L.new(na['sc'], cs.inputs['Z'])
    L.new(cs.outputs[0], iop.inputs['Scale'])
    L.new(iop.outputs['Instances'], go.inputs[0])
    md = ob.modifiers.new('istanze', 'NODES'); md.node_group = ng
    return ob


# ------------------------------------------------------------------ superfici
def quad_grid(name, corners, z, nu, nv, mat, zf=None, coll=None):
    """griglia bilineare su un quadrilatero irregolare; zf(u_m, v_m) -> spostamento in quota (u, v in metri lungo i lati)"""
    c0, c1, c2, c3 = [Vector((c[0], c[1], 0)) for c in corners]
    Lu = (c1 - c0).length; Lv = (c3 - c0).length
    vs = []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u = i / nu; v = j / nv
            p = c0 * (1 - u) * (1 - v) + c1 * u * (1 - v) + c2 * u * v + c3 * (1 - u) * v
            dz = zf(u * Lu, v * Lv) if zf else 0.0
            vs.append((p.x, p.y, z + dz))
    fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    uv = me.uv_layers.new(name='UVMap')
    return link(bpy.data.objects.new(name, me), coll)


def strip(name, pts, w, z, mat, coll=None, zfun=None, nseg=None):
    """nastro di larghezza w lungo la polilinea pts (strade, prode, fossi)"""
    P = [Vector((p[0], p[1], 0)) for p in pts]
    vs = []; fs = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        for k, s in enumerate((-w / 2, 0, w / 2) if zfun else (-w / 2, w / 2)):
            q = p + n * s
            vs.append((q.x, q.y, z + (zfun(s) if zfun else 0)))
    m = 3 if zfun else 2
    for i in range(len(P) - 1):
        for k in range(m - 1):
            fs.append((i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k))
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), coll)


def densify(pts, step):
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        n = max(1, int((b - a).length / step))
        for k in range(n):
            out.append(tuple(a + (b - a) * k / n))
    out.append(tuple(pts[-1]))
    return out


def m_strada():
    """strada di terra: carreggiate più scure e lisce, striscia d'erba al centro, bordi erbosi (coordinate UV: x = traverso)"""
    B = NB('strada_terra')
    tc = B.n('ShaderNodeTexCoord')
    nz = B.noise(tc.outputs['Object'], 0.8, 6, 0.6)
    fine = B.noise(tc.outputs['Object'], 14.0, 4, 0.6)
    # traverso: attributo 's' (-1..1) salvato sui vertici
    at = B.n('ShaderNodeAttribute'); at.attribute_name = 's'
    s = B.math('ABSOLUTE', at.outputs['Fac'])
    rut = B.math('MULTIPLY', B.math('LESS_THAN', B.math('ABSOLUTE', B.math('SUBTRACT', s, 0.42)), 0.12), 1.0)
    mid = B.math('LESS_THAN', s, 0.12)
    edge = B.math('GREATER_THAN', B.math('ADD', s, B.math('MULTIPLY', nz.outputs['Fac'], 0.25)), 0.92)
    col = B.mix(nz.outputs['Fac'], srgb((150, 126, 92)), srgb((186, 162, 124)))
    col = B.mix(B.math('MULTIPLY', rut, 0.6), col, srgb((112, 92, 66)))
    col = B.mix(B.math('MULTIPLY', B.math('GREATER_THAN', B.math('ADD', B.math('MULTIPLY', mid, 1.0), B.math('MULTIPLY', fine.outputs['Fac'], 0.5)), 0.9), 0.85), col, srgb((110, 116, 58)))
    col = B.mix(edge, col, srgb((100, 112, 50)))
    col = B.mix(0.35, col, B.ramp(fine.outputs['Fac'], [(0.3, (0.82, 0.82, 0.82)), (0.7, (1.12, 1.12, 1.12))]), 'MULTIPLY')
    B.bump(B.math('ADD', B.math('MULTIPLY', rut, -1.0), fine.outputs['Fac']), 0.5, 0.05)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((176, 152, 116)))


def strada(name, pts, w, z, coll=None):
    P = [Vector((p[0], p[1], 0)) for p in densify(pts, 2.0)]
    vs = []; ss = []; fs = []
    K = 9
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x, 0))
        for k in range(K):
            s = -1 + 2 * k / (K - 1)
            q = p + n * s * w / 2
            dz = -0.06 * math.exp(-((abs(s) - 0.42) / 0.1) ** 2) + 0.05 * (abs(s) > 0.85) * (abs(s) - 0.85) / 0.15
            vs.append((q.x, q.y, z + dz)); ss.append(s)
    for i in range(len(P) - 1):
        for k in range(K - 1):
            fs.append((i * K + k, i * K + k + 1, (i + 1) * K + k + 1, (i + 1) * K + k))
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs)
    a = me.attributes.new('s', 'FLOAT', 'POINT'); a.data.foreach_set('value', ss)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(bpy.data.materials.get('strada_terra') or m_strada())
    return link(bpy.data.objects.new(name, me), coll)


# ------------------------------------------------------------------ elementi rurali
def pagliaio(K, x, y, z, h=4.5, r=2.0):
    """pagliaio a cono attorno allo stollo (palo centrale), con cappello"""
    bm = K.bm; mi = K.mi('paglia')
    prof = [(0.0, 0.0), (r * 0.85, 0.0), (r, h * 0.25), (r * 0.92, h * 0.5), (r * 0.55, h * 0.8), (r * 0.18, h * 0.96), (0.0, h)]
    seg = 16; rings = []
    for rr, zz in prof:
        rings.append([bm.verts.new((x + rr * math.cos(2 * math.pi * k / seg), y + rr * math.sin(2 * math.pi * k / seg), z + zz)) for k in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k])).material_index = mi
    K.cyl((x, y), 0.06, 0.05, z + h - 0.2, z + h + 1.3, 'legno', 6)


def recinto(K, pts, h=1.1, step=2.2):
    P = densify(pts, step)
    for p in P:
        K.cyl(p[:2], 0.06, 0.05, 0.0, h, 'legno', 6)
    for a, b in zip(P[:-1], P[1:]):
        d = Vector(b) - Vector(a); L = d.length; ang = math.atan2(d.y, d.x)
        for zz in (0.45, 0.95):
            K.prism([(0, -0.03), (L, -0.03), (L, 0.03), (0, 0.03)], lambda p, q, e, a=a, ang=ang: Vector((a[0] + p * math.cos(ang) - q * math.sin(ang), a[1] + p * math.sin(ang) + q * math.cos(ang), e)), zz, zz + 0.07, 'legno')


def casa_colonica(seed=21, coll=None, name='casa_colonica'):
    """casa colonica toscana: corpo di pietra a filaretto, colombaia a torre, scala esterna con loggetta, forno, coppi"""
    r = random.Random(seed)
    K = Kit(name)
    m = 'filaretto'
    w, d, H = 14.0, 9.0, 7.6
    K.box(0, 0, 0, w, d, H, m)
    F = E.Fac(K, (0, 0, 0), (1, 0, 0), w, H, m, r)
    # piano terreno: stalla e cantina con archi, porta della casa al piano di sopra per la scala
    F.segmental(2.6, 3.0, 3.2, 'filaretto')
    F.dark([(1.1, 0), (4.1, 0), (4.1, 0.05), (1.1, 0.05)])
    F.portal(6.6, 1.3, 2.5, 'pietraforte', door=True)
    F.window(9.0, 1.2, 0.5, 0.7, 'rect', 'pietraforte')
    for a in (2.3, 5.2, 12.0):
        F.window(a, 4.7, 0.85, 1.25, 'rect', 'pietraforte', shutter=r.choice(['chiuso', 'aperto', None]))
    F.buche(0.3, w - 0.3, 1.0, H - 0.6, 1.5, 1.3, 0.35)
    # scala esterna di pietra con pianerottolo e loggetta coperta
    sx0, sx1 = 8.0, 13.6
    steps = 14
    for k in range(steps):
        x = sx0 + (sx1 - 1.6 - sx0) * k / steps
        K.box(x, -1.4, 0, sx1 - 1.6, -0.0, 3.6 * (k + 1) / steps, 'pietraforte')
    K.box(sx1 - 1.6, -1.6, 0, sx1 + 0.2, 0, 3.6, 'pietraforte')
    F.portal(12.7, 1.1, 2.3, 'pietraforte', door=True, b=3.6)
    for x in (sx1 - 1.5, sx1 + 0.1):
        K.box(x - 0.15, -1.55, 3.6, x + 0.15, -1.25, 6.3, 'pietraforte')
    K.prism([(-1.9, 6.6), (0.0, 7.2), (0.0, 7.0), (-1.9, 6.4)], lambda p, q, e: Vector((e, p, q)), sx1 - 1.9, sx1 + 0.4, 'coppi')
    K.box(sx0, -1.45, 0.9, sx1 - 1.6, -1.3, 1.0, 'pietraforte')
    # colombaia a torre sull'angolo, con i fori per i piccioni e il davanzale
    cx0, cy0, cw = 0.6, 0.6, 4.2
    K.box(cx0, cy0, H, cx0 + cw, cy0 + cw, H + 4.6, m)
    for Fc in E.faces_of(K, cx0, cy0, cx0 + cw, cy0 + cw, H + 4.6, m, r):
        Fc.O.z = 0
        for i in range(4):
            for j in range(2):
                a = 0.7 + i * (cw - 1.4) / 3
                bb = H + 2.6 + j * 0.55
                Fc.dark([(a - 0.08, bb), (a + 0.08, bb), (a + 0.08, bb + 0.22)] + [(a, bb + 0.3), (a - 0.08, bb + 0.22)])
        Fc.marcapiano(H + 2.35, 'pietraforte', 0.12, 0.18, 0.0, cw)
        Fc.marcapiano(H + 3.9, 'pietraforte', 0.1, 0.1, 0.0, cw)
    E.tetto_padiglione(K, cx0, cy0, cx0 + cw, cy0 + cw, H + 4.6, 1.3, 0.6)
    E.tetto_capanna(K, 0, 0, w, d, H, 2.0, 0.6, mwall=m)
    E.comignolo(K, w - 3.0, d * 0.7, H + 1.4, m)
    # annesso: stalla/fienile basso con tetto a una falda e pilastri
    K.box(w, 2.0, 0, w + 6.0, d, 4.2, m)
    K.prism([(1.4, 4.4), (d + 0.5, 4.0), (d + 0.5, 3.8), (1.4, 4.2)], lambda p, q, e: Vector((e, p, q)), w, w + 6.5, 'coppi')
    Fa = E.Fac(K, (w, 2.0, 0), (1, 0, 0), 6.0, 4.2, m, r)
    Fa.segmental(3.0, 3.6, 3.3, 'mattone')
    # forno a cupoletta
    K.box(-3.2, 3.0, 0, -0.0, 6.0, 1.8, m)
    K.prism([(3.0, 1.8), (6.0, 1.8), (4.5, 2.6)], lambda p, q, e: Vector((e, p, q)), -3.4, 0.0, 'coppi_y')
    # aia lastricata in mattoni con pozzo, pagliai, orto recintato, catasta
    K.box(-6, -14, -0.04, w + 8, -0.02, 0.03, 'aia')
    K.box(4.0, -6.0, 0.03, 13.0, -0.02, 0.05, 'mattone')       # mattonato davanti alla casa
    K.cyl((w + 4.0, -5.0), 0.9, 0.9, 0.0, 0.9, 'pietraforte', 14)
    K.cyl((w + 4.0, -5.0), 0.7, 0.7, 0.9, 0.92, 'vano', 14)
    for x in (w + 3.3, w + 4.7):
        K.box(x - 0.08, -5.08, 0.9, x + 0.08, -4.92, 2.6, 'legno')
    K.box(w + 3.2, -5.06, 2.5, w + 4.8, -4.94, 2.62, 'legno')
    pagliaio(K, -3.5, -9.0, 0.0, 5.0, 2.2)
    pagliaio(K, 1.5, -11.0, 0.0, 4.2, 1.8)
    recinto(K, [(w + 8.5, -2.0), (w + 20.0, -2.0), (w + 20.0, 10.0), (w + 8.5, 10.0), (w + 8.5, 3.0)])
    for k in range(5):
        K.box(-6.0 + k * 0.0, 7.0 + k * 0.25, 0, -2.5, 7.22 + k * 0.25, 0.25 + k * 0.1, 'legno')
    ob = K.to_object(coll, name)
    # orto: aiuole a righe con ortaggi (dentro il recinto)
    o = quad_grid(name + '_orto', [(w + 9.0, -1.5), (w + 19.5, -1.5), (w + 19.5, 9.5), (w + 9.0, 9.5)], 0.0, 24, 24, PM('terra_arata'),
                  lambda u, v: 0.08 * math.sin(2 * math.pi * u / 0.9), coll)
    o.parent = ob
    scatter(o, 'g_erba', 6.0, 1.5, 2.6, 0.0, 0.3, 31, name='orto_g')
    return ob


def mulino(coll=None, name='mulino'):
    """mulino ad acqua: edificio di pietra sulla riva, gora, ruota verticale a pale (si anima ruotando)"""
    r = random.Random(5)
    K = Kit(name)
    m = 'filaretto'
    w, d, H = 11.0, 8.0, 7.0
    K.box(0, 0, -2.0, w, d, H, m)
    F = E.Fac(K, (0, 0, 0), (1, 0, 0), w, H, m, r)
    F.portal(3.0, 1.3, 2.6, 'pietraforte', door=True)
    F.window(7.0, 1.0, 0.7, 1.0, 'rect', 'pietraforte', shutter='chiuso')
    F.window(3.0, 4.2, 0.8, 1.2, 'rect', 'pietraforte', shutter='aperto')
    F.window(7.5, 4.2, 0.8, 1.2, 'rect', 'pietraforte')
    F.buche(0.3, w - 0.3, 0.5, H - 0.5, 1.5, 1.3, 0.4)
    Fr = E.Fac(K, (w, 0, 0), (0, 1, 0), d, H, m, r)
    Fr.segmental(d / 2, 2.6, 1.6, 'pietraforte', b=-1.4)
    E.tetto_capanna(K, 0, 0, w, d, H, 1.8, 0.6, mwall=m)
    E.comignolo(K, 2.0, d * 0.7, H + 1.2, m)
    # doccia di legno che porta l'acqua sulla ruota
    K.box(w + 0.4, d / 2 - 0.7, 0.2, w + 2.0, d / 2 + 0.7, 0.4, 'legno')
    ob = K.to_object(coll, name)
    # ruota
    KW = Kit(name + '_ruota')
    R, W = 2.4, 1.1
    for yy in (-W / 2, W / 2):
        seg = 24
        for k in range(seg):
            a0 = 2 * math.pi * k / seg; a1 = 2 * math.pi * (k + 1) / seg
            KW.prism([(R * math.cos(a0), R * math.sin(a0)), (R * math.cos(a1), R * math.sin(a1)), ((R - 0.18) * math.cos(a1), (R - 0.18) * math.sin(a1)), ((R - 0.18) * math.cos(a0), (R - 0.18) * math.sin(a0))],
                     lambda p, q, e: Vector((p, e, q)), yy - 0.06, yy + 0.06, 'legno')
        for k in range(6):
            a = math.pi * k / 6
            KW.prism([(-R * math.cos(a) - 0.06 * math.sin(a), -R * math.sin(a) + 0.06 * math.cos(a)), (R * math.cos(a) - 0.06 * math.sin(a), R * math.sin(a) + 0.06 * math.cos(a)),
                      (R * math.cos(a) + 0.06 * math.sin(a), R * math.sin(a) - 0.06 * math.cos(a)), (-R * math.cos(a) + 0.06 * math.sin(a), -R * math.sin(a) - 0.06 * math.cos(a))],
                     lambda p, q, e: Vector((p, e, q)), yy - 0.05, yy + 0.05, 'legno')
    for k in range(16):
        a = 2 * math.pi * k / 16
        ca, sa = math.cos(a), math.sin(a)
        KW.prism([((R - 0.1) * ca, (R - 0.1) * sa), ((R + 0.35) * ca, (R + 0.35) * sa), ((R + 0.35) * ca - 0.05 * sa, (R + 0.35) * sa + 0.05 * ca), ((R - 0.1) * ca - 0.05 * sa, (R - 0.1) * sa + 0.05 * ca)],
                 lambda p, q, e: Vector((p, e, q)), -W / 2, W / 2, 'legno')
    KW.prism([(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)], lambda p, q, e: Vector((p, e, q)), -W / 2 - 1.2, W / 2 + 0.3, 'legno')
    wh = KW.to_object(coll, name + '_ruota')
    wh.parent = ob
    wh.location = (w + 1.7, d / 2, -0.6)
    wh.rotation_euler = (0, 0, math.pi / 2)
    return ob, wh
