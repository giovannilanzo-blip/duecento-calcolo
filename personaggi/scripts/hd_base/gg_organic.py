# -*- coding: utf-8 -*-
"""
Corpi organici per unità e animali (seconda versione della fase 2).

Metodo
- Lo scheletro a riposo è dato dai giunti della posa neutra (le stesse matrici J usate dalle pose di gg_units):
  da lì si ricavano sia i vertici del modificatore SKIN (con raggio per vertice) sia le ossa dell'ARMATURA.
- Corpo: Skin + Subdivision Surface, applicati e trasformati in mesh; materiali assegnati per regione
  (pelle, calze, maniche di maglia, calzari...).  Vesti (tunica a campana con pieghe, sopravveste, mantello,
  gualdrappa) come superfici di rivoluzione deformate, sopra il corpo.
- Pesi: calcolati dalla distanza di ogni vertice dai segmenti delle ossa (le due più vicine, sfumate), come i
  "pesi automatici" ma deterministici e senza dipendere dall'operatore di Blender.
- Pose: per ogni fotogramma si calcolano le matrici J dei giunti (gg_units.man_pose ecc.) e si assegna a ogni
  osso pose_bone.matrix = J[giunto] @ C[giunto] (C = correzione tra il sistema del giunto e quello dell'osso).
  Gli oggetti rigidi (elmi, armi, scudi) restano attaccati ai giunti come prima.
"""
import math, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import gg_common as C
from gg_common import get_mat
import gg_units as U

R_ = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
T_ = Matrix.Translation


# ------------------------------------------------------------------ strumenti generali
def skin_body(name, pts, edges, radii, labels, subsurf=2, root=0, smooth_branch=0.6, grow=1.3):
    """pts: lista di Vector; radii: lista (rx, ry); labels: etichetta di regione per ogni lato (edges).
    Restituisce (oggetto mesh applicato, etichetta per faccia)"""
    me = bpy.data.meshes.new(name + '_scheletro')
    me.from_pydata([tuple(p) for p in pts], edges, [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('skin', 'SKIN')
    md.branch_smoothing = smooth_branch
    md.use_smooth_shade = True
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = (r[0] * grow, r[1] * grow)   # la suddivisione ritira i volumi: si compensa
    sv[root].use_root = True
    sb = ob.modifiers.new('sub', 'SUBSURF')
    sb.levels = sb.render_levels = subsurf
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = me2
    bpy.data.meshes.remove(me)
    for p in me2.polygons:
        p.use_smooth = True
    # etichetta di regione per faccia: lato dello scheletro più vicino al centro della faccia
    segs = [(pts[a], pts[b], labels[k]) for k, (a, b) in enumerate(edges)]
    flab = []
    for p in me2.polygons:
        c = p.center
        best, bl = 1e9, None
        for a, b, l in segs:
            d = _dseg(c, a, b)
            if d < best:
                best, bl = d, l
        flab.append(bl)
    return ob, flab


def _dseg(p, a, b):
    ab = b - a
    L2 = ab.length_squared
    if L2 < 1e-12:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / L2))
    return (p - (a + ab * t)).length


def assign_materials(ob, flab, matmap, default):
    me = ob.data
    mats = []
    idx = {}
    for l in flab:
        m = matmap.get(l, default)
        if m.name not in idx:
            idx[m.name] = len(mats)
            mats.append(m)
    for m in mats:
        me.materials.append(m)
    for p, l in zip(me.polygons, flab):
        p.material_index = idx[matmap.get(l, default).name]


def lathe(name, rings, seg=20, folds=0, famp=0.0, sx=1.0, sy=1.0, mat=None, cap_top=False, cap_bottom=False, center=(0, 0), phase=0.0):
    """superficie di rivoluzione: rings = [(z, r)], con pieghe (folds) che crescono verso il basso"""
    bm = bmesh.new()
    rs = []
    zmax = max(z for z, r in rings); zmin = min(z for z, r in rings)
    for z, r in rings:
        ring = []
        k = (zmax - z) / max(1e-6, zmax - zmin)
        for i in range(seg):
            a = 2 * math.pi * i / seg
            rr = r * (1 + famp * k * math.sin(a * folds + phase)) if folds else r
            ring.append(bm.verts.new((center[0] + math.cos(a) * rr * sx, center[1] + math.sin(a) * rr * sy, z)))
        rs.append(ring)
    for j in range(len(rs) - 1):
        for i in range(seg):
            k2 = (i + 1) % seg
            bm.faces.new((rs[j][i], rs[j][k2], rs[j + 1][k2], rs[j + 1][i]))
    if cap_top:
        bm.faces.new(rs[0])
    if cap_bottom:
        bm.faces.new(rs[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return ob


class Rig:
    """armatura costruita dai giunti a riposo.  bones: [(nome_giunto, padre, direzione z locale (+1/-1), lunghezza)]"""
    def __init__(self, name, Jrest, bones):
        self.bones = bones
        ad = bpy.data.armatures.new(name)
        self.ob = bpy.data.objects.new(name, ad)
        bpy.context.scene.collection.objects.link(self.ob)
        self.ob.hide_render = True
        vl = bpy.context.view_layer
        for o in bpy.context.scene.objects:
            o.select_set(False)
        vl.objects.active = self.ob
        self.ob.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        eb = ad.edit_bones
        for j, par, dz, L in bones:
            M = Jrest[j]
            b = eb.new(j)
            b.head = M.translation
            b.tail = M @ Vector((0, 0, dz * L))
            b.align_roll(M.to_3x3() @ Vector((0, 1, 0)))
            if par:
                b.parent = eb[par]
            b.use_deform = True
        bpy.ops.object.mode_set(mode='OBJECT')
        self.C = {}
        for j, par, dz, L in bones:
            self.C[j] = Jrest[j].inverted() @ ad.bones[j].matrix_local
        # profondità per aggiornare in ordine
        depth = {}
        for j, par, dz, L in bones:
            depth[j] = 0 if not par else depth[par] + 1
        self.levels = {}
        for j, d in depth.items():
            self.levels.setdefault(d, []).append(j)
        self.segs = []
        for j, par, dz, L in bones:
            M = Jrest[j]
            self.segs.append((j, M.translation.copy(), (M @ Vector((0, 0, dz * L)))))

    def bind(self, ob, candidates=None, sharp=4.0):
        """pesi dalla distanza dai segmenti delle ossa (le due più vicine)"""
        segs = [s for s in self.segs if candidates is None or s[0] in candidates]
        groups = {}
        for j, a, b in segs:
            groups[j] = ob.vertex_groups.new(name=j)
        mw = ob.matrix_world
        for v in ob.data.vertices:
            p = mw @ v.co
            ds = sorted(((_dseg(p, a, b) + 1e-4, j) for j, a, b in segs))[:2]
            if len(ds) == 1:
                groups[ds[0][1]].add([v.index], 1.0, 'REPLACE')
                continue
            (d1, j1), (d2, j2) = ds
            w1, w2 = d1 ** -sharp, d2 ** -sharp
            s = w1 + w2
            groups[j1].add([v.index], w1 / s, 'REPLACE')
            groups[j2].add([v.index], w2 / s, 'REPLACE')
        md = ob.modifiers.new('armatura', 'ARMATURE')
        md.object = self.ob
        md.use_vertex_groups = True

    def set_pose(self, J):
        pb = self.ob.pose.bones
        for d in sorted(self.levels):
            for j in self.levels[d]:
                pb[j].matrix = J[j] @ self.C[j]
            bpy.context.view_layer.update()


# ------------------------------------------------------------------ figura umana organica
H_HIP = 0.455
L_TORSO, L_UARM, L_FARM, L_THIGH, L_SHIN = 0.26, 0.15, 0.13, 0.215, 0.205


def man_joints(root, P, rider=False):
    J = {}
    hip = H_HIP if not rider else 0.0
    J['root'] = root
    J['pelvis'] = root @ T_((0, 0, hip + P.get('bob', 0))) @ R_(P.get('pel', 0), 0, P.get('pel_z', 0))
    J['torso'] = J['pelvis'] @ T_((0, 0, 0.02)) @ R_(P.get('lean', 0), 0, P.get('twist', 0))
    J['head'] = J['torso'] @ T_((0, 0, L_TORSO + 0.02)) @ R_(P.get('nod', 0))
    for s, sx in (('r', 1), ('l', -1)):
        J['sh_' + s] = J['torso'] @ T_((sx * 0.105, 0, L_TORSO - 0.035)) @ R_(P.get('sh_' + s, 0), P.get('shy_' + s, 0) * sx, P.get('shz_' + s, 0))
        J['el_' + s] = J['sh_' + s] @ T_((0, 0, -L_UARM)) @ R_(P.get('el_' + s, 0))
        J['hand_' + s] = J['el_' + s] @ T_((0, 0, -L_FARM)) @ R_(P.get('wr_' + s, 0))
        J['hip_' + s] = J['pelvis'] @ T_((sx * 0.055, 0, 0)) @ R_(P.get('hip_' + s, 0), P.get('hipy_' + s, 0) * sx)
        J['kn_' + s] = J['hip_' + s] @ T_((0, 0, -L_THIGH)) @ R_(P.get('kn_' + s, 0))
        # il piede resta parallelo al terreno (contro-rotazione di anca + ginocchio, quasi del tutto)
        J['ft_' + s] = J['kn_' + s] @ T_((0, 0, -L_SHIN)) @ R_(-(P.get('hip_' + s, 0) + P.get('kn_' + s, 0)) * 0.85)
    return J


MAN_BONES = [('pelvis', None, 1, 0.02), ('torso', 'pelvis', 1, L_TORSO), ('head', 'torso', 1, 0.14),
             ('sh_r', 'torso', -1, L_UARM), ('el_r', 'sh_r', -1, L_FARM), ('hand_r', 'el_r', -1, 0.05),
             ('sh_l', 'torso', -1, L_UARM), ('el_l', 'sh_l', -1, L_FARM), ('hand_l', 'el_l', -1, 0.05),
             ('hip_r', 'pelvis', -1, L_THIGH), ('kn_r', 'hip_r', -1, L_SHIN), ('ft_r', 'kn_r', -1, 0.03),
             ('hip_l', 'pelvis', -1, L_THIGH), ('kn_l', 'hip_l', -1, L_SHIN), ('ft_l', 'kn_l', -1, 0.03)]


class OFigure(U.Figure):
    """uomo: corpo Skin continuo, vesti sopra, armatura con pesi; accessori rigidi come nella prima versione"""
    def build(self, sp, TM):
        J = man_joints(Matrix.Identity(4), {}, self.rider)
        g = lambda j, x=0, y=0, z=0: J[j] @ Vector((x, y, z))
        pts, rad, edges, lab = [], [], [], []
        def V(p, r):
            pts.append(p); rad.append(r); return len(pts) - 1
        def E(a, b, l):
            edges.append((a, b)); lab.append(l)
        # tronco
        pel = V(g('pelvis', 0, 0, -0.02), (0.07, 0.055))
        bel = V(g('torso', 0, 0, 0.08), (0.066, 0.05))
        che = V(g('torso', 0, 0.006, 0.17), (0.08, 0.058))
        sho = V(g('torso', 0, 0, L_TORSO - 0.035), (0.07, 0.05))
        nek = V(g('head', 0, 0, -0.005), (0.026, 0.026))
        hd0 = V(g('head', 0, 0.004, 0.05), (0.052, 0.056))
        hd1 = V(g('head', 0, 0.002, 0.1), (0.048, 0.05))
        hd2 = V(g('head', 0, 0, 0.125), (0.02, 0.02))
        E(pel, bel, 'busto'); E(bel, che, 'busto'); E(che, sho, 'busto'); E(sho, nek, 'collo'); E(nek, hd0, 'testa'); E(hd0, hd1, 'testa'); E(hd1, hd2, 'testa')
        # naso
        nos = V(g('head', 0, 0.06, 0.06), (0.012, 0.012)); E(hd0, nos, 'testa')
        for s in ('r', 'l'):
            sh = V(g('sh_' + s), (0.04, 0.04)); E(sho, sh, 'spalla')
            el = V(g('el_' + s), (0.029, 0.029)); E(sh, el, 'braccio')
            fa = V(g('el_' + s, 0, 0, -0.06), (0.029, 0.027)); E(el, fa, 'avambraccio')
            wr = V(g('hand_' + s), (0.018, 0.016)); E(fa, wr, 'avambraccio')
            hn = V(g('hand_' + s, 0, 0.005, -0.04), (0.022, 0.016)); E(wr, hn, 'mano')
            hp = V(g('hip_' + s, 0, 0, 0.0), (0.056, 0.056)); E(pel, hp, 'coscia')
            th = V(g('hip_' + s, 0, 0.006, -0.09), (0.053, 0.05)); E(hp, th, 'coscia')
            kn = V(g('kn_' + s), (0.036, 0.037)); E(th, kn, 'coscia')
            ca = V(g('kn_' + s, 0, -0.01, -0.07), (0.041, 0.04)); E(kn, ca, 'gamba')   # polpaccio
            an = V(g('ft_' + s), (0.024, 0.024)); E(ca, an, 'gamba')
            he = V(g('ft_' + s, 0, -0.012, -0.02), (0.022, 0.02)); E(an, he, 'piede')
            to = V(g('ft_' + s, 0, 0.07, -0.022), (0.02, 0.016)); E(he, to, 'piede')
        body, flab = skin_body('corpo', pts, edges, rad, lab, 2, root=pel, grow=1.18)
        skin = U.M_skin(sp.get('skin', (0.62, 0.42, 0.30)))
        tun = TM if sp.get('tunic') == 'team' else U.M_cloth(sp['tunic'])
        hc = sp.get('hose', (0.30, 0.24, 0.18)); hose = U.M_cloth(tuple(x * 0.72 for x in hc))
        arm = sp.get('armor')
        sleeve = U.M_cloth(tuple(x * 0.7 for x in (sp['tunic'] if sp.get('tunic') != 'team' else (0.55, 0.5, 0.45))))
        under = U.M_mail() if arm == 'maglia' else (U.M_steel() if arm == 'piastre' else (U.M_cloth((0.70, 0.62, 0.46)) if arm == 'imbottito' else sleeve))
        shoe = U.M_leather()
        matmap = {'testa': skin, 'collo': under if arm in ('maglia', 'piastre') else skin, 'busto': under, 'spalla': under, 'braccio': under,
                  'avambraccio': under if arm in ('maglia', 'piastre') else (tun if not arm else under),
                  'mano': shoe if arm in ('maglia', 'piastre') else skin, 'coscia': U.M_mail() if arm == 'piastre' else hose,
                  'gamba': U.M_mail() if arm == 'piastre' else hose, 'piede': shoe}
        assign_materials(body, flab, matmap, skin)
        self.rig = Rig('armatura', J, [b for b in MAN_BONES])
        self.rig.bind(body)
        self.soft = [body]
        # vesti: tunica a campana con pieghe (o saio lungo), sopravveste, cintura
        P0 = J['pelvis'].translation
        habit = sp.get('habit')
        zt = P0.z + 0.03
        zb = P0.z - (0.32 if habit else (0.2 if not self.rider else 0.12))
        skirt = lathe('gonnella', [(zt, 0.076), (zt - 0.05, 0.085), (zt - 0.12, 0.1), (zb, 0.118 if not habit else 0.11)], 20, 7, 0.07,
                      1.0, 0.85, tun, center=(0, 0.004))
        self.rig.bind(skirt, ['pelvis', 'hip_r', 'hip_l', 'kn_r', 'kn_l'] if not habit else ['pelvis', 'hip_r', 'hip_l'], 3.0)
        self.soft.append(skirt)
        top = lathe('sopravveste', [(zt + 0.005, 0.077), (P0.z + 0.13, 0.072), (P0.z + 0.2, 0.086), (P0.z + 0.255, 0.078)], 20, 0, 0, 1.0, 0.76, tun)
        self.rig.bind(top, ['pelvis', 'torso'])
        self.soft.append(top)
        if sp.get('team') == 'sash':
            band = lathe('fascia', [(P0.z + 0.06, 0.079), (P0.z + 0.025, 0.08)], 20, 0, 0, 1.0, 0.78, TM)
            self.rig.bind(band, ['pelvis', 'torso']); self.soft.append(band)
        elif sp.get('team') in ('cordone', 'trim'):
            band = lathe('fascia', [(P0.z + 0.045, 0.079), (P0.z + 0.025, 0.08)], 20, 0, 0, 1.0, 0.78, TM if sp.get('team') == 'cordone' else TM)
            self.rig.bind(band, ['pelvis', 'torso']); self.soft.append(band)
        else:
            belt = lathe('cintura', [(P0.z + 0.04, 0.079), (P0.z + 0.025, 0.08)], 20, 0, 0, 1.0, 0.78, U.M_leather())
            self.rig.bind(belt, ['pelvis', 'torso']); self.soft.append(belt)
        if self.rider and sp.get('armor'):
            # mantello dei cavalieri, dietro le spalle
            cl = lathe('mantello', [(P0.z + 0.255, 0.07), (P0.z + 0.15, 0.1), (P0.z - 0.02, 0.13)], 14, 4, 0.08, 1.0, 0.8, TM)
            for v in cl.data.vertices:
                if v.co.y > 0.01:
                    v.co.y = 0.01 + (v.co.y - 0.01) * 0.15
            self.rig.bind(cl, ['torso', 'pelvis'])
            self.soft.append(cl)
        if sp.get('grembiule'):
            ap = lathe('grembiule', [(P0.z + 0.04, 0.086), (P0.z - 0.18, 0.12)], 16, 3, 0.05, 1.0, 0.9, U.M_leather())
            for v in ap.data.vertices:
                if v.co.y < 0.03:
                    v.co.y = 0.03 + (v.co.y - 0.03) * 0.1
            self.rig.bind(ap, ['pelvis', 'hip_r', 'hip_l'])
            self.soft.append(ap)
        if sp.get('quiver'):
            self.add('torso', U.frustum(0.022, 0.026, -0.05, 0.16, 8), U.M_leather(), T_((0.05, -0.075, 0.08)) @ R_(17, 0, 0))
        if sp.get('pavback'):
            self.add('torso', U.cube(-0.09, -0.11, -0.12, 0.09, -0.095, 0.22), TM)
        self.helmet(sp, TM)
        self.weapon(sp, TM)
        self.shield(sp, TM)
        # gli accessori della prima versione erano tarati sui vecchi giunti: si spostano un poco
        for p in self.parts:
            if p.joint == 'head':
                p.local = T_((0, 0, 0.005)) @ p.local

    def helmet(self, sp, TM):
        h = sp.get('helm')
        if h == 'tonsura':
            self.add('head', U.merge(U.frustum(0.085, 0.065, -0.03, 0.03, 14)), U.M_cloth(self.spec['tunic']))   # cappuccio abbassato
            return
        if h == 'paglia':
            self.add('head', U.merge(U.frustum(0.135, 0.065, 0.1, 0.112, 20), U.sphere(0.058, 1, 1, 0.8, (0, 0, 0.12))), get_mat('paglia'))
            return
        if h == 'cappuccio':
            self.add('head', U.merge(U.sphere(0.066, 1, 1.08, 1.0, (0, -0.008, 0.07)), U.frustum(0.1, 0.07, -0.04, 0.02, 14)), TM)
            return
        U.Figure.helmet(self, sp, TM)

    def pose(self, root, P):
        J = man_joints(root, P, self.rider)
        for p in self.parts:
            p.ob.matrix_world = J[p.joint] @ p.local
        self.rig.set_pose(J)
        return J


# ------------------------------------------------------------------ quadrupedi organici
class OQuad:
    """cavallo, mucca, pecora, cervo: tronco, collo arcuato, testa, coda; zampe a tre segmenti con nodello e zoccolo.
    Andatura al passo a quattro tempi (posteriore sx, anteriore sx, posteriore dx, anteriore dx)."""
    DEF = {
        'cavallo': dict(s=1.0, body=0.6, len=0.3, r=(0.15, 0.17), neck=(-50, 0.3, 0.09), head=(0.25, 0.066), leg=(0.15, 0.16, 0.19), legr=(0.062, 0.042, 0.026),
                        hoof=0.028, tail=0.3, mane=True, ears=0.04),
        'mucca': dict(s=1.0, body=0.47, len=0.26, r=(0.13, 0.15), neck=(-75, 0.16, 0.08), head=(0.18, 0.055), leg=(0.11, 0.13, 0.15), legr=(0.05, 0.034, 0.024),
                      hoof=0.026, tail=0.28, horns=True, ears=0.03),
        'pecora': dict(s=0.62, body=0.47, len=0.24, r=(0.17, 0.17), neck=(-60, 0.2, 0.07), head=(0.2, 0.055), leg=(0.13, 0.15, 0.16), legr=(0.05, 0.03, 0.022),
                       hoof=0.026, tail=0.1, ears=0.04),
        'cervo': dict(s=0.82, body=0.62, len=0.24, r=(0.11, 0.125), neck=(-40, 0.3, 0.06), head=(0.2, 0.045), leg=(0.16, 0.19, 0.22), legr=(0.04, 0.028, 0.016),
                      hoof=0.02, tail=0.06, antlers=True, ears=0.05),
    }

    def __init__(self, kind, coat, dark, bard=None, TM=None):
        self.kind = kind
        d = self.d = self.DEF[kind]
        self.parts = []
        J = self.joints(Matrix.Identity(4), 'idle', 0)
        s = d['s']
        pts, rad, edges, lab = [], [], [], []
        def Vx(p, r):
            pts.append(p); rad.append((r[0], r[1]) if isinstance(r, tuple) else (r, r)); return len(pts) - 1
        def E(a, b, l):
            edges.append((a, b)); lab.append(l)
        g = lambda j, x=0, y=0, z=0: J[j] @ Vector((x, y, z))
        L = d['len'] * s
        rx, rz = d['r'][0] * s, d['r'][1] * s
        # tronco lungo y locale del corpo
        groppa = Vx(g('body', 0, -L, 0.02 * s), (rx * 0.92, rz * 0.9))
        lombi = Vx(g('body', 0, -L * 0.35, 0.0), (rx, rz))
        costato = Vx(g('body', 0, L * 0.35, -0.01 * s), (rx * 1.02, rz * 1.04))
        petto = Vx(g('body', 0, L * 0.95, -0.01 * s), (rx * 0.85, rz * 0.9))
        E(groppa, lombi, 'corpo'); E(lombi, costato, 'corpo'); E(costato, petto, 'corpo')
        # collo arcuato e testa
        nr = d['neck'][2] * s
        n0 = Vx(g('neck', 0, 0, 0.0), (nr * 1.3, nr * 1.2))
        n1 = Vx(g('neck', 0, 0.012 * s, d['neck'][1] * s * 0.5), (nr, nr))
        n2 = Vx(g('neck', 0, 0, d['neck'][1] * s), (nr * 0.75, nr * 0.75))
        E(petto, n0, 'collo'); E(n0, n1, 'collo'); E(n1, n2, 'collo')
        hl, hr = d['head'][0] * s, d['head'][1] * s
        h0 = Vx(g('head', 0, 0, hl * 0.18), (hr * 1.05, hr))
        h1 = Vx(g('head', 0, 0, hl * 0.6), (hr * 0.8, hr * 0.85))
        h2 = Vx(g('head', 0, 0, hl), (hr * 0.65, hr * 0.7))
        E(n2, h0, 'testa'); E(h0, h1, 'testa'); E(h1, h2, 'muso')
        # coda
        t0 = Vx(g('tail', 0, 0, 0.0), 0.03 * s)
        t1 = Vx(g('tail', 0, 0, -d['tail'] * s * 0.5), 0.022 * s)
        t2 = Vx(g('tail', 0, 0, -d['tail'] * s), 0.016 * s if kind == 'cavallo' else 0.01)
        E(groppa, t0, 'coda'); E(t0, t1, 'coda'); E(t1, t2, 'coda')
        # zampe
        r1, r2, r3 = [x * s / 0.8 if kind != 'cavallo' else x for x in d['legr']]
        if kind == 'cavallo':
            r1, r2, r3 = d['legr']
        for k in ('fr', 'fl', 'br', 'bl'):
            top = Vx(g('th_' + k, 0, 0, 0.05 * s), (r1 * 1.25, r1 * 1.25))
            a = Vx(g('th_' + k), (r1, r1)); E(costato if k[0] == 'f' else lombi, top, 'corpo'); E(top, a, 'coscia')
            m = Vx(g('th_' + k, 0, 0, -d['leg'][0] * s * 0.6), (r1 * 0.85, r1 * 0.8)); E(a, m, 'coscia')
            b = Vx(g('sh_' + k), (r2 * 1.05, r2)); E(m, b, 'coscia')          # ginocchio / garretto
            c = Vx(g('cn_' + k, 0, 0, 0.0), (r3 * 1.1, r3 * 1.1)); E(b, c, 'stinco')
            fet = Vx(g('cn_' + k, 0, 0, -d['leg'][2] * s * 0.82), (r3 * 1.15, r3 * 1.15)); E(c, fet, 'stinco')
            hoof = Vx(g('cn_' + k, 0, 0.01 * s, -d['leg'][2] * s), (d['hoof'] * s if kind != 'cavallo' else d['hoof'], d['hoof'] * s if kind != 'cavallo' else d['hoof'])); E(fet, hoof, 'zoccolo')
        self.body, flab = skin_body('corpo_' + kind, pts, edges, rad, lab, 2, root=lombi, smooth_branch=0.8)
        assign_materials(self.body, flab, {'zoccolo': dark, 'muso': dark if kind in ('mucca', 'pecora') else coat,
                                            'coda': dark if kind == 'cavallo' else coat, 'testa': dark if kind == 'pecora' else coat,
                                            'stinco': dark if kind == 'pecora' else coat}, coat)
        bones = [('body', None, 1, 0.05), ('neck', 'body', 1, d['neck'][1] * s), ('head', 'neck', 1, hl), ('tail', 'body', -1, d['tail'] * s)]
        for k in ('fr', 'fl', 'br', 'bl'):
            bones += [('th_' + k, 'body', -1, d['leg'][0] * s), ('sh_' + k, 'th_' + k, -1, d['leg'][1] * s), ('cn_' + k, 'sh_' + k, -1, d['leg'][2] * s)]
        self.rig = Rig('armatura_' + kind, J, bones)
        # i segmenti del corpo: un osso 'body' lungo tutto il tronco aiuta i pesi
        self.rig.segs = [(j, a, b) if j != 'body' else (j, g('body', 0, -L, 0), g('body', 0, L, 0)) for j, a, b in self.rig.segs]
        self.rig.bind(self.body)
        if d.get('mane'):
            mane = []
            for i in range(7):
                t = i / 6
                mane.append(g('neck', 0, -nr * 0.9, d['neck'][1] * s * t))
            mob, ml = skin_body('criniera', mane, [(i, i + 1) for i in range(6)], [(0.012, 0.03)] * 7, ['c'] * 6, 1)
            mob.data.materials.append(dark)
            self.rig.bind(mob, ['neck', 'head'])
        if d.get('ears'):
            for sx in (1, -1):
                self.parts.append(U.Part(U.mk('orecchio', U.frustum(0.014 * s, 0.0, 0, d['ears'] * s, 5, 1.0, 0.5), coat), 'head',
                                         T_((sx * hr * 0.6, -hr * 0.5, 0.02 * s)) @ R_(-30, sx * 25, 0)))
        if d.get('horns'):
            hm = U.flat_mat('corna', (0.85, 0.8, 0.65), 0.5)
            for sx in (1, -1):
                self.parts.append(U.Part(U.mk('corno', U._seg(Vector((0, 0, 0)), Vector((sx * 0.07, 0.03, 0.02)), 0.009), hm), 'head', T_((sx * 0.03, -0.02, 0.01))))
        if d.get('antlers'):
            am = U.flat_mat('palco', (0.55, 0.45, 0.32), 0.6)
            for sx in (1, -1):
                bm = U.merge(U._seg(Vector((0, 0, 0)), Vector((sx * 0.08, -0.04, 0.14)), 0.006), U._seg(Vector((sx * 0.04, -0.02, 0.07)), Vector((sx * 0.09, 0.03, 0.1)), 0.005),
                             U._seg(Vector((sx * 0.07, -0.035, 0.12)), Vector((sx * 0.12, -0.01, 0.17)), 0.004))
                self.parts.append(U.Part(U.mk('palco', bm, am), 'head', T_((sx * 0.02, -0.03, 0.02))))
        if bard and TM is not None:
            if bard == 'gualdrappa':
                gd = lathe('gualdrappa', [(rz * 1.08, 0.3), (rz * 0.8, 0.86), (rz * 0.25, 1.0), (-rz * 0.45, 1.02), (-rz * 1.05, 1.05)], 32, 11, 0.035,
                           rx * 1.34, L * 1.22, TM, cap_top=True)
                gd.data.transform(J['body'])
                self.rig.bind(gd, ['body', 'neck'], 3.0)
                neck_c = lathe('collare', [(0.0, nr * 1.5), (d['neck'][1] * s * 0.85, nr * 1.15)], 16, 0, 0, 1.0, 1.0, TM)
                neck_c.data.transform(J['neck']);
                self.rig.bind(neck_c, ['neck', 'body'])
            self.parts.append(U.Part(U.mk('sella', U.merge(U.cube(-0.11, -0.12, 0.0, 0.11, 0.1, 0.035), U.cube(-0.07, 0.07, 0.03, 0.07, 0.11, 0.08), U.cube(-0.08, -0.13, 0.03, 0.08, -0.1, 0.07)), U.M_leather(), False), 'body', T_((0, -0.02, rz * 0.9))))
            if bard == 'sella':
                self.parts.append(U.Part(U.mk('coperta', U.cube(-rx * 1.06, -0.15, -0.07, rx * 1.06, 0.13, 0.005), TM, False), 'body', T_((0, -0.02, rz * 0.9))))
            # briglie
            self.parts.append(U.Part(U.mk('redini', U._seg(Vector((0, 0, 0)), Vector((0, -0.2, -0.06)), 0.004), U.M_leather()), 'head', T_((0, hr * 0.3, hl * 0.6))))

    def joints(self, root, anim, f):
        d = self.d
        s = d['s']
        bob, pitch, A = 0.0, 0.0, {}
        nod = 0
        if anim == 'walk':
            # passo a 4 tempi: fasi sfalsate di un quarto
            ph0 = f / U.FRAMES['walk'] * 2 * math.pi
            for k, off in (('bl', 0.0), ('fl', 0.25), ('br', 0.5), ('fr', 0.75)):
                ph = ph0 + off * 2 * math.pi
                A[k] = (math.sin(ph) * 22, max(0.0, math.cos(ph)) * 35)
            bob = 0.008 * math.sin(ph0 * 2)
            nod = math.sin(ph0 * 2) * 4
        elif anim == 'attack':
            pitch = U.K([8, 16, 4], f, anim)
            A = {'fr': (U.K([30, 55, 10], f, anim), U.K([20, 50, 10], f, anim)), 'fl': (U.K([20, 40, 0], f, anim), U.K([20, 40, 5], f, anim)), 'br': (-8, 0), 'bl': (-8, 0)}
        elif anim == 'idle':
            nod = -45 if self.kind in ('mucca', 'pecora') else 0
        J = {'root': root}
        J['body'] = root @ T_((0, 0, d['body'] * s + bob)) @ R_(pitch)
        L = d['len'] * s
        J['neck'] = J['body'] @ T_((0, L * 0.95, 0.03 * s)) @ R_(d['neck'][0] + nod * 0.6)
        J['head'] = J['neck'] @ T_((0, 0, d['neck'][1] * s)) @ R_(-(90 + d['neck'][0]) - 35 + nod * 0.5)
        J['tail'] = J['body'] @ T_((0, -L * 1.05, 0.04 * s)) @ R_(-25 if self.kind == 'cavallo' else -10)
        l1, l2, l3 = [x * s for x in d['leg']]
        for k, (x, y) in (('fr', (0.4, 0.8)), ('fl', (-0.4, 0.8)), ('br', (0.45, -0.85)), ('bl', (-0.45, -0.85))):
            a, bend = A.get(k, (0, 0))
            hind = k[0] == 'b'
            rx = d['r'][0] * s
            # posa a riposo anatomica: posteriore con garretto all'indietro
            r1 = (12 if hind else -4) + a - pitch
            r2 = (-38 if hind else 6) + (bend * (0.6 if hind else -1.0))
            r3 = (26 if hind else -2) - r2 * 0.15 + (bend * 0.5 if not hind else -bend * 0.2)
            J['th_' + k] = J['body'] @ T_((x * rx, y * L, -0.02 * s)) @ R_(r1)
            J['sh_' + k] = J['th_' + k] @ T_((0, 0, -l1)) @ R_(r2)
            J['cn_' + k] = J['sh_' + k] @ T_((0, 0, -l2)) @ R_(r3 - (r1 + r2 + r3) * 0.0)
        return J

    def pose(self, root, anim, f):
        J = self.joints(root, anim, f)
        for p in self.parts:
            p.ob.matrix_world = J[p.joint] @ p.local
        self.rig.set_pose(J)
        return J


class OHorse(OQuad):
    def __init__(self, spec, TM):
        c = spec['horse']
        OQuad.__init__(self, 'cavallo', U.flat_mat('manto_%.2f' % c[0], c, 0.55), U.flat_mat('crine', (0.05, 0.04, 0.03), 0.7), spec.get('bard'), TM)

    def pose(self, root, anim, f):
        J = OQuad.pose(self, root, anim, f)
        return J['body'] @ T_((0, -0.03, self.d['r'][1] * 0.9 + 0.05))


class OHen:
    """gallina: corpo a uovo, collo, testa con cresta e becco, coda; zampe gialle sottili con dita"""
    def __init__(self):
        self.parts = []
        J = self.joints(Matrix.Identity(4), 'idle', 0)
        g = lambda j, x=0, y=0, z=0: J[j] @ Vector((x, y, z))
        pts, rad, edges, lab = [], [], [], []
        def Vx(p, r):
            pts.append(p); rad.append((r, r)); return len(pts) - 1
        def E(a, b, l):
            edges.append((a, b)); lab.append(l)
        b0 = Vx(g('body', 0, -0.05, 0.01), 0.04); b1 = Vx(g('body', 0, 0.0, 0.0), 0.058); b2 = Vx(g('body', 0, 0.045, 0.005), 0.045)
        E(b0, b1, 'corpo'); E(b1, b2, 'corpo')
        tl = Vx(g('body', 0, -0.09, 0.06), 0.022); E(b0, tl, 'coda')
        n0 = Vx(g('neck'), 0.028); n1 = Vx(g('neck', 0, 0, 0.05), 0.02); E(b2, n0, 'corpo'); E(n0, n1, 'corpo')
        h0 = Vx(g('head', 0, 0.0, 0.0), 0.025); h1 = Vx(g('head', 0, 0.025, 0.0), 0.016); E(n1, h0, 'corpo'); E(h0, h1, 'corpo')
        bk = Vx(g('head', 0, 0.045, -0.004), 0.004); E(h1, bk, 'becco')
        cr0 = Vx(g('head', 0, 0.0, 0.026), 0.006); cr1 = Vx(g('head', 0, 0.02, 0.03), 0.005); E(h0, cr0, 'cresta'); E(cr0, cr1, 'cresta')
        for k in ('fr', 'fl'):
            th = Vx(g('th_' + k), 0.02); kn = Vx(g('sh_' + k), 0.009); an = Vx(g('sh_' + k, 0, 0, -0.06), 0.005)
            E(b1, th, 'corpo'); E(th, kn, 'coscia'); E(kn, an, 'zampa')
            for dx in (-0.02, 0.0, 0.02):
                t = Vx(g('sh_' + k, dx, 0.03, -0.064), 0.003); E(an, t, 'zampa')
        self.body, flab = skin_body('gallina', pts, edges, rad, lab, 2, root=b1)
        feath = U.flat_mat('piume', (0.62, 0.36, 0.16), 0.9)
        yel = U.flat_mat('zampe', (0.85, 0.62, 0.15), 0.6)
        assign_materials(self.body, flab, {'coda': U.flat_mat('coda', (0.15, 0.1, 0.06), 0.8), 'becco': yel, 'cresta': U.flat_mat('cresta', (0.75, 0.08, 0.05), 0.6),
                                            'zampa': yel}, feath)
        self.rig = Rig('armatura_gallina', J, [('body', None, 1, 0.04), ('neck', 'body', 1, 0.05), ('head', 'neck', 1, 0.03),
                                                ('th_fr', 'body', -1, 0.05), ('sh_fr', 'th_fr', -1, 0.06), ('th_fl', 'body', -1, 0.05), ('sh_fl', 'th_fl', -1, 0.06)])
        self.rig.bind(self.body)

    def joints(self, root, anim, f):
        A = {}
        pitch, neck, head, lift = 0.0, (-15 if anim != 'idle' else -60), (15 if anim != 'idle' else 60), 0.0
        if anim == 'walk':
            ph = f / U.FRAMES['walk'] * 2 * math.pi
            A = {'fr': math.sin(ph) * 30, 'fl': -math.sin(ph) * 30}
            lift = 0.006 if f % 2 else 0.0
        elif anim == 'run':
            # corsa (fuga): passi lunghi, corpo inclinato in avanti, collo teso, piccoli balzi
            ph = f / U.FRAMES['run'] * 2 * math.pi
            A = {'fr': math.sin(ph) * 48, 'fl': -math.sin(ph) * 48}
            pitch, neck, head = -14.0, -45.0, 30.0
            lift = 0.012 * abs(math.sin(ph))
        elif anim == 'eat':
            # pascolo: becchetta a terra (collo giu', due colpi di becco), corpo un po' piegato
            k = [0.0, 1.0, 0.7, 1.0][f % 4] if U.FRAMES.get('eat', 4) == 4 else abs(math.sin(f / max(1, U.FRAMES['eat']) * math.pi))
            pitch = -18.0 * k
            neck = -60.0 - 62.0 * k
            head = 60.0 - 25.0 * k
            lift = -0.004 * k
            A = {'fr': 6.0 * k, 'fl': 6.0 * k}
        J = {'root': root}
        J['body'] = root @ T_((0, 0, 0.125 + lift)) @ R_(pitch)
        J['neck'] = J['body'] @ T_((0, 0.045, 0.03)) @ R_(neck)
        J['head'] = J['neck'] @ T_((0, 0, 0.055)) @ R_(head)
        for k, x in (('fr', 0.025), ('fl', -0.025)):
            J['th_' + k] = J['body'] @ T_((x, 0, -0.02)) @ R_(A.get(k, 0) - pitch)
            J['sh_' + k] = J['th_' + k] @ T_((0, 0, -0.045)) @ R_(-A.get(k, 0) * 0.5)
        return J

    def pose(self, root, anim, f):
        J = self.joints(root, anim, f)
        self.rig.set_pose(J)
        return J


def make_animal(kind):
    if kind == 'gallina':
        return OHen()
    cols = {'cervo': ((0.45, 0.28, 0.15), (0.12, 0.08, 0.05)), 'pecora': ((0.82, 0.78, 0.68), (0.12, 0.1, 0.08)),
            'mucca': ((0.88, 0.86, 0.80), (0.10, 0.09, 0.08))}
    c, d = cols[kind]
    return OQuad(kind, U.flat_mat('manto_' + kind, c, 0.95 if kind == 'pecora' else 0.7), U.flat_mat('scuro_' + kind, d, 0.7))
