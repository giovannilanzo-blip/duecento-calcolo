# -*- coding: utf-8 -*-
"""
Persone realistiche dai DATI CC0 di MakeHuman (pacchetto MPFB 2.0.18, cartella data/): mesh base hm08 (CC0 dal 2020),
morph di sesso/età/muscolatura (targets/macrodetails), scheletro 'game_engine' (rig.game_engine.json) e i suoi pesi
(weights.game_engine.json, licenza CC0 dichiarata nel file).  Il codice dell'add-on NON viene eseguito: i file si
leggono con questo script.

- Unità: OBJ in decimetri, Y in alto -> Blender (X = -x, Y = z, Z = y) x scala, così la figura guarda +Y come le altre.
- Ossa: testa e coda = centro dei vertici dei gruppi 'joint-*' indicati nel rig (strategia CUBE di MPFB).
- Pose: le stesse pose a fotogrammi chiave di gg_units (man_pose).  Gli arti hanno un sistema "canonico" (braccia
  e gambe dritte verso il basso a posa zero); le altre ossa seguono il genitore.  pose_bone.matrix = J @ inv(Jrest) @ rest.
- Vesti fatte da me e adattate al corpo: tunica/gonnella a campana ricavata dalla superficie del corpo spinta verso
  l'esterno, sopravveste di squadra, cappucci, cappelli, elmi (rigidi sull'osso della testa), cintura con borsa e coltello.
"""
import os, gzip, json, math
import bpy, bmesh
from mathutils import Vector, Matrix, Euler, kdtree
import gg_common as C
from gg_common import get_mat
import gg_units as U

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cc0', 'mpfb2', 'estratto', 'data')
HEIGHT = 0.86          # altezza in BU di un uomo adulto (come le figure precedenti)
R_ = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
T_ = Matrix.Translation

_CACHE = {}
FACE = {}               # morph del viso aggiuntivi (gg_ritratti li imposta per ogni personaggio)


# ------------------------------------------------------------------ colori dei personaggi (g2/research/colori-fazioni.md)
import zlib, random as _random
TEX_MPFB = os.path.join(DATA, 'textures')
# tinte del tempo in lineare (sRGB del documento convertiti)
def _lin(h):
    c = [int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
LANA = {'robbia': _lin('#a8322a'), 'verde': _lin('#456b3c'), 'guado': _lin('#30508c'), 'bruno': _lin('#6b4a30'),
        'bigio': _lin('#8a8172'), 'lino': _lin('#cdbf9f'), 'reseda': _lin('#b8963a'), 'morello': _lin('#5a2038')}
CAPELLI = [(_lin('#3a2618'), 45), (_lin('#5a3a22'), 20), (_lin('#1e1814'), 20), (_lin('#8a6a3e'), 8), (_lin('#7a3a1e'), 3)]
IRIDI = [(_lin('#3a2414'), 50), (_lin('#6a4426'), 25), (_lin('#7a6a3a'), 12), (_lin('#6a7464'), 8), (_lin('#6a7f92'), 5)]
CUOIO = [_lin('#8a5e38'), _lin('#5a3a22'), _lin('#3a281a'), _lin('#7a3e26')]
PELLE = _lin('#e8bfa6')          # rosa pallido
PELLE_SOLE = _lin('#c99a7a')     # contadini, marinai
POVERI = ('contadino', 'masnadiere', 'ciurma_veneziana', 'almogavero', 'maestro', 'contadina')
RICCHI = ('cavaliere', 'feditore', 'cavaliere_francese', 'cavaliere_vescovile', 'sapiente', 'falconiere')


def _rng(sp):
    return _random.Random(zlib.crc32(('%s|%s' % (sp.get('_tipo', ''), sp.get('weapon', ''))).encode()))


def _pick(r, lst):
    tot = sum(w for _, w in lst); x = r.random() * tot
    for c, w in lst:
        x -= w
        if x <= 0:
            return c
    return lst[-1][0]


def _set(node, name, value):
    for inp in node.inputs:
        if inp.name == name:
            inp.default_value = value
            return True
    return False


def M_volto(tone, key):
    """pelle del corpo e del viso: rosa pallido con screziature, pori (bump), rossore di guance e orecchie, labbra, palpebre
    (maschere UV CC0 di MPFB2), dispersione sotto la superficie (ricetta Skin della skill blender-materials)"""
    nm = 'volto_%s' % key
    if nm in C._MATS:
        return C._MATS[nm]
    b = C.MB(nm)
    uv = b.coord('UV')
    def mask(fn):
        pth = os.path.join(TEX_MPFB, fn)
        if not os.path.exists(pth):
            return None
        t = b.n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(pth, check_existing=True)
        t.image.colorspace_settings.name = 'Non-Color'; b.link(uv, t.inputs['Vector'])
        return t.outputs['Color']
    nz = b.noise(b.coord('Object'), 260.0, 4, 0.55)
    col = b.ramp(nz.outputs['Fac'], [(0.35, tuple(x * 0.93 for x in tone)), (0.65, tuple(min(1, x * 1.04) for x in tone))])
    blush = (tone[0] * 0.95, tone[1] * 0.62, tone[2] * 0.62)
    for fn, k, c in (('mpfb_face.jpg', 0.16, blush), ('mpfb_ears.jpg', 0.45, blush),
                     ('mpfb_eyelids.jpg', 0.35, (tone[0] * 0.82, tone[1] * 0.66, tone[2] * 0.66)),
                     ('mpfb_lips.jpg', 0.8, (tone[0] * 0.68, tone[1] * 0.36, tone[2] * 0.36))):
        mk = mask(fn)
        if mk is not None:
            col = b.mixc(b.math('MULTIPLY', mk, k), col, c)
    pori = b.noise(b.coord('Object'), 1400.0, 2, 0.5)
    m = b.finish(col, 0.45, b.bump(pori.outputs['Fac'], 0.05, 0.001), 0.15, ground_dirt=False)
    bs = b.bsdf
    _set(bs, 'Metallic', 0.0)
    _set(bs, 'Subsurface Weight', 1.0)
    _set(bs, 'Subsurface Radius', (1.0, 0.2, 0.1))
    _set(bs, 'Subsurface Scale', 0.003)    # figura alta 0,86 BU: raggio in scala, niente alone ciano sulle parti sottili
    _set(bs, 'Subsurface IOR', 1.4)
    C._MATS[nm] = m
    return m


def M_occhio(iris, key):
    """occhio: sclera avorio, iride col suo colore e anello limbare, pupilla nera, cornea lucida (Coat).  Le coordinate
    vengono dall'attributo 'occhio' dei vertici (direzione dal centro del bulbo: R = x, G = z, B = avanti)"""
    nm = 'occhio_%s' % key
    if nm in C._MATS:
        return C._MATS[nm]
    b = C.MB(nm)
    at = b.n.new('ShaderNodeAttribute'); at.attribute_name = 'occhio'
    sp_ = b.n.new('ShaderNodeSeparateColor'); b.link(at.outputs['Color'], sp_.inputs[0])
    dx = b.math('MULTIPLY', b.math('SUBTRACT', sp_.outputs[0], 0.5), 2.0)
    dz = b.math('MULTIPLY', b.math('SUBTRACT', sp_.outputs[1], 0.5), 2.0)
    r = b.math('SQRT', b.math('ADD', b.math('MULTIPLY', dx, dx), b.math('MULTIPLY', dz, dz)))
    r = b.math('ADD', r, b.math('MULTIPLY', b.math('LESS_THAN', sp_.outputs[2], 0.0), 2.0))   # dietro: sclera
    sclera = _lin('#e9e2d6')
    col = b.ramp(r, [(0.0, (0.004, 0.003, 0.003)), (0.13, (0.004, 0.003, 0.003)), (0.15, tuple(x * 0.7 for x in iris)),
                     (0.30, tuple(min(1, x * 1.25) for x in iris)), (0.34, tuple(x * 0.35 for x in iris)), (0.38, sclera),
                     (0.9, sclera), (1.0, tuple(x * 0.85 for x in sclera))])
    m = b.finish(col, 0.12, None, 0.0, ao=False, ground_dirt=False)
    _set(b.bsdf, 'Coat Weight', 1.0); _set(b.bsdf, 'Coat Roughness', 0.03)
    C._MATS[nm] = m
    return m


def _load_uv():
    """coordinate UV del corpo MakeHuman (vt e indici per faccia, nello stesso ordine delle facce di load_base)"""
    if 'uv' in _CACHE:
        return _CACHE['uv']
    vt, fuv = [], []
    with open(os.path.join(DATA, '3dobjs', 'base.obj'), encoding='utf-8') as f:
        for line in f:
            if line.startswith('vt '):
                p_ = line.split(); vt.append((float(p_[1]), float(p_[2])))
            elif line.startswith('f '):
                t_ = line.split()[1:]
                fuv.append([int(x.split('/')[1]) - 1 if '/' in x and x.split('/')[1] else -1 for x in t_])
    _CACHE['uv'] = (vt, fuv)
    return _CACHE['uv']


def load_base():
    if 'base' in _CACHE:
        return _CACHE['base']
    vs, faces, groups = [], [], {}
    g = None
    with open(os.path.join(DATA, '3dobjs', 'base.obj'), encoding='utf-8') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                vs.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith('g '):
                g = line[2:].strip()
            elif line.startswith('f '):
                idx = [int(t.split('/')[0]) - 1 for t in line.split()[1:]]
                faces.append((g, idx))
                groups.setdefault(g, set()).update(idx)
    _CACHE['base'] = (vs, faces, groups)
    return _CACHE['base']


def load_target(rel):
    p = os.path.join(DATA, 'targets', rel)
    out = []
    with gzip.open(p, 'rt') as f:
        for line in f:
            if not line.strip() or line.startswith('#'):
                continue
            a = line.split()
            out.append((int(a[0]), float(a[1]), float(a[2]), float(a[3])))
    return out


def body_shape(gender='male', age='young', muscle=0.5, weight=0.5):
    """coordinate dei vertici (OBJ) con i morph applicati"""
    vs, faces, groups = load_base()
    v = [list(x) for x in vs]
    def add(rel, w):
        if w <= 0:
            return
        for i, dx, dy, dz in load_target(rel):
            v[i][0] += dx * w; v[i][1] += dy * w; v[i][2] += dz * w
    if isinstance(age, (int, float)):
        # eta' continua (ritratti): 0 = giovane (25 anni), 1 = vecchio; si mescolano i due morph
        t = max(0.0, min(1.0, float(age)))
        add('macrodetails/caucasian-%s-young.target.gz' % gender, 1.0 - t)
        add('macrodetails/caucasian-%s-old.target.gz' % gender, t)
        age = 'old' if t > 0.5 else 'young'
    else:
        add('macrodetails/caucasian-%s-%s.target.gz' % (gender, age), 1.0)
    for rel, w in FACE.items():           # tratti del viso (ritratti): {'nose/nose-hump-incr.target.gz': 0.6, ...}
        add(rel, w)
    if muscle > 0.5:
        add('macrodetails/universal-%s-%s-maxmuscle-averageweight.target.gz' % (gender, age), (muscle - 0.5) * 2)
    if weight > 0.5:
        add('macrodetails/universal-%s-%s-averagemuscle-maxweight.target.gz' % (gender, age), (weight - 0.5) * 2)
    elif weight < 0.5:
        add('macrodetails/universal-%s-%s-averagemuscle-minweight.target.gz' % (gender, age), (0.5 - weight) * 2)
    return v


def conv(p, s, z0):
    return Vector((-p[0] * s, p[2] * s, p[1] * s - z0))


# ------------------------------------------------------------------ figura
LIMBS = {'upperarm_r': 'sh_r', 'lowerarm_r': 'el_r', 'hand_r': 'hand_r', 'upperarm_l': 'sh_l', 'lowerarm_l': 'el_l', 'hand_l': 'hand_l',
         'thigh_r': 'hip_r', 'calf_r': 'kn_r', 'thigh_l': 'hip_l', 'calf_l': 'kn_l'}
JOINT_OF = {'pelvis': 'pelvis', 'spine_02': 'torso', 'head': 'head', 'foot_r': 'ft_r', 'foot_l': 'ft_l'}
JOINT_OF.update(LIMBS)


class HFigure(U.Figure):
    def __init__(self, spec, TM, rider=False, gender='male', age='young', muscle=0.55, weight=0.5):
        self.gender, self.age, self.muscle, self.weightv = gender, age, muscle, weight
        U.Figure.__init__(self, spec, TM, rider)

    # ---------------------------------------------------- costruzione
    def build(self, sp, TM):
        vs, faces, groups = load_base()
        v = body_shape(self.gender, self.age, self.muscle, self.weightv)
        body_idx = sorted(groups['body'] | groups.get('helper-l-eye', set()) | groups.get('helper-r-eye', set()))
        ys = [v[i][1] for i in sorted(groups['body'])]
        hgt = max(ys) - min(ys)
        s = HEIGHT / hgt * (0.97 if self.gender == 'female' else 1.0)
        self.s = s
        z0 = min(ys) * s
        # joint centers
        jc = {}
        for gname, idx in groups.items():
            if gname.startswith('joint-'):
                pts = [v[i] for i in idx]
                c = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
                jc[gname] = conv(c, s, z0)
        self.jc = jc
        # mesh del corpo
        remap = {o: n for n, o in enumerate(body_idx)}
        bverts = [conv(v[i], s, z0) for i in body_idx]
        bfaces = [[remap[i] for i in idx] for g, idx in faces if g in ('body', 'helper-l-eye', 'helper-r-eye')]
        self.eye_faces = set(k for k, (g, idx) in enumerate([f for f in faces if f[0] in ('body', 'helper-l-eye', 'helper-r-eye')]) if g != 'body')
        me = bpy.data.meshes.new('corpo')
        me.from_pydata([tuple(p) for p in bverts], [], bfaces)
        me.update()
        body = bpy.data.objects.new('corpo', me)
        bpy.context.scene.collection.objects.link(body)
        for p in me.polygons:
            p.use_smooth = True
        sm = body.modifiers.new('sub', 'SUBSURF'); sm.levels = sm.render_levels = 1
        # scheletro
        rig = json.load(open(os.path.join(DATA, 'rigs', 'standard', 'rig.game_engine.json'), encoding='utf-8'))
        order = []
        def visit(b):
            if b in order:
                return
            par = rig[b].get('parent')
            if par:
                visit(par)
            order.append(b)
        for b in rig:
            visit(b)
        self.order = order
        self.rigdef = rig
        heads = {b: jc[rig[b]['head']['cube_name']] for b in order}
        tails = {b: (jc[rig[b]['tail']['cube_name']] if 'cube_name' in rig[b]['tail'] else heads[b] + Vector((0, 0.05, 0))) for b in order}
        if (tails['Root'] - heads['Root']).length < 1e-4:
            tails['Root'] = heads['Root'] + Vector((0, 0.05, 0))
        ad = bpy.data.armatures.new('scheletro')
        arm = bpy.data.objects.new('scheletro', ad)
        bpy.context.scene.collection.objects.link(arm)
        arm.hide_render = True
        for o in bpy.context.scene.objects:
            o.select_set(False)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        for b in order:
            eb = ad.edit_bones.new(b)
            eb.head = heads[b]; eb.tail = tails[b]
            if (eb.tail - eb.head).length < 1e-4:
                eb.tail = eb.head + Vector((0, 0, 0.01))
            par = rig[b].get('parent')
            if par:
                eb.parent = ad.edit_bones[par]
        bpy.ops.object.mode_set(mode='OBJECT')
        self.arm = arm
        self.heads, self.tails = heads, tails
        # sistemi di riposo: assi del mondo; per gli arti la rotazione che porta il -Z canonico sull'osso
        self.Jrest = {}
        for b in order:
            M = T_(heads[b])
            if b in LIMBS:
                d = (tails[b] - heads[b]).normalized()
                q = Vector((0, 0, -1)).rotation_difference(d)
                M = M @ q.to_matrix().to_4x4()
            self.Jrest[b] = M
        self.Cb = {b: self.Jrest[b].inverted() @ ad.bones[b].matrix_local for b in order}
        self.len = {b: (tails[b] - heads[b]).length for b in order}
        # pesi ufficiali
        W = json.load(open(os.path.join(DATA, 'rigs', 'standard', 'weights.game_engine.json'), encoding='utf-8'))['weights']
        vg = {}
        for bname, lst in W.items():
            g = body.vertex_groups.new(name=bname)
            for vi, w in lst:
                if vi in remap:
                    g.add([remap[vi]], w, 'REPLACE')
        # vertici senza pesi (bulbi oculari, se mancano nel file): seguono la testa
        hg = body.vertex_groups.get('head')
        free = [v.index for v in me.vertices if len(v.groups) == 0]
        if hg is not None and free:
            hg.add(free, 1.0, 'REPLACE')
        md = body.modifiers.new('arm', 'ARMATURE'); md.object = arm
        body.modifiers.move(len(body.modifiers) - 1, 0)
        self.body = body
        self.soft = [body]
        self.dominant = self._dominant(body)
        # sommità del capo rispetto all'osso della testa (carriole e ceste: la cesta sulla testa poggia qui)
        _hv = [vv.co.z for vv in me.vertices if self.dominant[vv.index] == 'head']
        self.head_top = (max(_hv) - heads['head'].z) if _hv else 0.12
        self.dress(sp, TM)
        # accessori rigidi (dalla prima versione) sui giunti canonici
        self.helmet(sp, TM)
        self.weapon(sp, TM)
        self.shield(sp, TM)
        hz = (heads['head'] - heads['neck_01']).length
        for p in self.parts:
            if p.joint == 'head':
                p.local = T_((0, 0.004, -0.012)) @ p.local

    def _dominant(self, ob):
        names = {g.index: g.name for g in ob.vertex_groups}
        dom = []
        for vtx in ob.data.vertices:
            best, bw = None, 0
            for ge in vtx.groups:
                if ge.weight > bw:
                    bw, best = ge.weight, names[ge.group]
            dom.append(best)
        return dom

    # ---------------------------------------------------- vesti
    def region_mesh(self, name, bones, offset, mat, zmin=None, bell=None, sleeve_cut=None):
        """copia della superficie del corpo nelle zone delle ossa date, spinta in fuori lungo la normale;
        bell=(z_vita, allargamento): sotto la vita i vertici si allargano a campana (gonnella)"""
        src = self.body.data
        keep = set(i for i, b in enumerate(self.dominant) if b in bones)
        bm = bmesh.new()
        bm.from_mesh(src)
        bm.verts.ensure_lookup_table()
        dele = [f for f in bm.faces if not all(v.index in keep for v in f.verts)]
        bmesh.ops.delete(bm, geom=dele, context='FACES_ONLY')
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
        bm.normal_update()
        for vtx in bm.verts:
            vtx.co += vtx.normal * offset
        if zmin is not None:
            dele = [f for f in bm.faces if all(v.co.z < zmin for v in f.verts)]
            bmesh.ops.delete(bm, geom=dele, context='FACES_ONLY')
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        if bell:
            zw, k, zb = bell
            for vtx in bm.verts:
                if vtx.co.z < zw:
                    dz = zw - vtx.co.z
                    xy = Vector((vtx.co.x, vtx.co.y * 1.1, 0))
                    r = xy.length
                    tgt = 0.075 * self.s / 0.049 + dz * k
                    if r < tgt and r > 1e-5:
                        f = tgt / r
                        vtx.co.x *= f; vtx.co.y *= f
            # orlo: chiude in fondo
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = True
        sd = ob.modifiers.new('sp', 'SOLIDIFY'); sd.thickness = 0.004; sd.offset = 1
        self.copy_weights(ob)
        self.soft.append(ob)
        return ob

    def copy_weights(self, ob):
        """pesi presi dal vertice del corpo più vicino"""
        src = self.body
        kd = kdtree.KDTree(len(src.data.vertices))
        for vtx in src.data.vertices:
            kd.insert(vtx.co, vtx.index)
        kd.balance()
        groups = {}
        names = {g.index: g.name for g in src.vertex_groups}
        for g in src.vertex_groups:
            groups[g.name] = ob.vertex_groups.new(name=g.name)
        for vtx in ob.data.vertices:
            co, idx, d = kd.find(vtx.co)
            for ge in src.data.vertices[idx].groups:
                groups[names[ge.group]].add([vtx.index], ge.weight, 'REPLACE')
        md = ob.modifiers.new('arm', 'ARMATURE'); md.object = self.arm
        ob.modifiers.move(len(ob.modifiers) - 1, 0)

    def dress(self, sp, TM):
        rr = _rng(sp)
        tipo = sp.get('_tipo', '')
        tone = sp.get('skin') or (PELLE_SOLE if tipo in POVERI else PELLE)
        k = 1.0 + rr.uniform(-0.06, 0.06)
        tone = tuple(min(1.0, x * k) for x in tone)
        self._face_setup(sp, rr)
        skin = M_volto(tone, '%.3f_%.3f' % (tone[0], tone[1]))
        # stoffe con texture CC0 (lino, tela di sacco) se disponibili; la squadra resta neutra (solo luminanza)
        TMt = C.tex_mat('squadra_lino', 'rough_linen', None, 10.0, 0.9, team=1.0, lum_only=True) or TM
        if sp.get('tunic') == 'team':
            tun = C.team_mat('P')          # sopravveste nel colore primario della civiltà (P); metà destra S (partito)
        else:
            c = sp['tunic']
            tun = C.tex_mat('tela_%.2f_%.2f_%.2f' % tuple(c), 'hessian_230' if sp.get('team') == 'sash' else 'rough_linen',
                            tuple(min(1.0, x * 1.6) for x in c), 10.0, 0.9) or U.M_cloth(c)
        TM = TMt
        if 'hose' in sp:
            hc = sp['hose']
            hose = U.M_cloth((hc[0] * 0.55, hc[1] * 0.58, hc[2] * 0.62))
        else:   # calze di lana tinta (robbia, verde, guado, bruno)
            hose = U.M_cloth(LANA[rr.choice(['robbia', 'verde', 'guado', 'bruno', 'bruno'] if tipo not in POVERI else ['bruno', 'bigio', 'verde'])])
        cu = rr.choice(CUOIO)
        shoe = C.tex_mat('calzari_cuoio_%.2f' % cu[0], 'brown_leather', tuple(min(1, x * 3.2) for x in cu), 14.0, 0.6) or U.flat_mat('calzari', (0.16, 0.10, 0.06), 0.65)
        arm = sp.get('armor')
        # materiali sul corpo per regione (calze, calzari, pelle)
        me = self.body.data
        iris = _pick(rr, IRIDI)
        eye = M_occhio(iris, '%.3f' % iris[0])
        hcol = self._hcol
        brow = U.flat_mat('sopracciglio_%.3f' % hcol[0], tuple(0.55 * x * 0.8 + 0.45 * t for x, t in zip(hcol, tone)), 0.8)   # peli sulla pelle: tono misto
        mats = [skin, hose, shoe, eye, brow]
        for m in mats:
            me.materials.append(m)
        names = {g.index: g.name for g in self.body.vertex_groups}
        for p in me.polygons:
            cnt = {}
            for vi in p.vertices:
                b = self.dominant[vi]
                cnt[b] = cnt.get(b, 0) + 1
            b = max(cnt, key=cnt.get)
            if p.index in self.eye_faces:
                p.material_index = 3
            elif b == 'head' and self._is_brow(p.center):
                p.material_index = 4
            elif b in ('foot_l', 'foot_r', 'ball_l', 'ball_r'):
                p.material_index = 2
            elif b in ('thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'pelvis'):
                p.material_index = 1
            else:
                p.material_index = 0
        torso = {'pelvis', 'spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r'}
        arms_u = {'upperarm_l', 'upperarm_r'}
        arms_l = {'lowerarm_l', 'lowerarm_r'}
        thighs = {'thigh_l', 'thigh_r'}
        Pz = self.heads['pelvis'].z
        knee = (self.heads['calf_l'].z + self.heads['calf_r'].z) / 2
        if arm in ('maglia', 'piastre'):
            mm = U.M_mail() if arm == 'maglia' else U.M_steel()
            self.region_mesh('maglia', torso | arms_u | arms_l | thighs | {'neck_01'}, 0.002, mm, zmin=knee + 0.02)
            under_sleeve = None
        elif arm == 'imbottito':
            self.region_mesh('farsetto', torso | arms_u | arms_l | {'neck_01'}, 0.002, U.M_cloth((0.70, 0.62, 0.46)))
        else:
            # maniche della cotta: lana tinta (niente grigio neutro)
            sleeve = U.M_cloth(tuple(x * 0.82 for x in (sp['tunic'] if sp.get('tunic') != 'team' else LANA[rr.choice(['robbia', 'verde', 'guado', 'bruno', 'reseda'])])))
            self.region_mesh('maniche', torso | arms_u | arms_l, 0.002, sleeve if sp.get('tunic') == 'team' else tun)
        # tunica / sopravveste a campana con pieghe
        habit = sp.get('habit')
        zb = knee - (0.12 if habit else 0.0) if not self.rider else knee + 0.05
        top_bones = torso | thighs | ({'calf_l', 'calf_r'} if habit else set())
        surc = self.region_mesh('sopravveste', top_bones, 0.007 if arm else 0.005, tun,
                                zmin=zb, bell=(Pz + 0.01, 0.42 if not self.rider else 0.2, zb))
        self._folds(surc, Pz)
        if sp.get('tunic') == 'team' and surc is not None and not self.rider:
            # partito: la metà destra di chi la indossa (x < 0) nel colore secondario S
            surc.data.materials.append(C.team_mat('S'))
            for pl in surc.data.polygons:
                if pl.center.x < 0:
                    pl.material_index = len(surc.data.materials) - 1
        self.region_mesh('calzari', {'foot_l', 'foot_r', 'ball_l', 'ball_r'}, 0.004, shoe)
        self._hair(sp)
        if sp.get('helm') == 'velo':
            self._velo()
        if sp.get('team') == 'sash' or sp.get('team') in ('cordone', 'trim') or True:
            # cintura: fascia nel colore del giocatore (G) per i soldati e per chi porta la fascia
            band_mat = TM if sp.get('team') in ('sash', 'cordone', 'trim') or sp.get('tunic') == 'team' else U.M_leather()
            self._belt(band_mat, Pz + 0.035)
        if self.rider and arm:
            self._cloak(C.team_mat('S'))      # mantello del cavaliere nel colore secondario della civiltà
        if sp.get('quiver'):
            self.add('torso', U.frustum(0.022, 0.026, -0.05, 0.16, 8), U.M_leather(), T_((0.05, -0.08, 0.02)) @ R_(17, 0, 0))
        if sp.get('pavback'):
            self.add('torso', U.cube(-0.09, -0.11, -0.12, 0.09, -0.095, 0.2), TM)
        if sp.get('giavellotti'):
            # due giavellotti (dardi) di traverso sulla schiena, con la punta di ferro in alto
            for dx, rz in ((0.035, 9), (-0.005, -7)):
                self.add('torso', U.merge(U.frustum(0.0065, 0.0065, -0.26, 0.30, 6), U.frustum(0.012, 0.0, 0.30, 0.36, 6)), U.M_wood(),
                         T_((dx, -0.095, 0.03)) @ R_(10, 0, rz))
                self.add('torso', U.frustum(0.0075, 0.0, 0.33, 0.37, 6), U.M_iron(), T_((dx, -0.095, 0.03)) @ R_(10, 0, rz))
        if sp.get('stola'):
            # stola nel colore della squadra: due bande sul petto, dal collo alla cintura
            tors = {'spine_01', 'spine_02', 'spine_03', 'neck_01', 'clavicle_l', 'clavicle_r'}
            def stola_zone(co):
                return co.y > 0.01 and abs(abs(co.x) - 0.042) < 0.016 and co.z > Pz + 0.03
            self._shell_multi('stola', tors, stola_zone, 0.013, TM)
        if sp.get('grembiule'):
            import gg_organic as O
            ap = O.lathe('grembiule', [(Pz + 0.04, 0.088), (Pz - 0.18, 0.12)], 16, 3, 0.05, 1.0, 0.9, U.M_leather())
            for vv in ap.data.vertices:
                if vv.co.y < 0.03:
                    vv.co.y = 0.03 + (vv.co.y - 0.03) * 0.1
            self.copy_weights(ap); self.soft.append(ap)

    def _face_setup(self, sp, rr):
        """UV del corpo (per le maschere del viso), attributo 'occhio' per iride e pupilla, colore dei capelli"""
        self._hcol = sp.get('capelli') or (_lin('#7a7064') if self.age == 'old' else _pick(rr, CAPELLI))
        if sp.get('_tipo') in ('saraceno', 'almogavero') and not sp.get('capelli'):
            self._hcol = rr.choice([_lin('#1e1814'), _lin('#3a2618')])
        me = self.body.data
        try:
            vt, fuv = _load_uv()
            vs_, faces, groups = load_base()
            sel = [k for k, (g, idx) in enumerate(faces) if g in ('body', 'helper-l-eye', 'helper-r-eye')]
            if len(sel) == len(me.polygons) and len(fuv) == len(faces):
                ul = me.uv_layers.new(name='UVMap')
                for pl, fk in zip(me.polygons, sel):
                    ids = fuv[fk]
                    for li, ti in zip(pl.loop_indices, ids):
                        if 0 <= ti < len(vt):
                            ul.data[li].uv = vt[ti]
        except Exception as e:
            print('avviso UV del corpo:', e)
        # occhi: direzione di ogni vertice dal centro del suo bulbo
        ev = set()
        for pl in me.polygons:
            if pl.index in self.eye_faces:
                ev.update(pl.vertices)
        if ev:
            att = me.color_attributes.new('occhio', 'FLOAT_COLOR', 'POINT')
            for side in (1, -1):
                vv = [i for i in ev if me.vertices[i].co.x * side > 0]
                if not vv:
                    continue
                c = sum((me.vertices[i].co for i in vv), Vector()) / len(vv)
                for i in vv:
                    d = (me.vertices[i].co - c).normalized()
                    att.data[i].color = (d.x * 0.5 + 0.5, d.z * 0.5 + 0.5, d.y, 1.0)

    def _is_brow(self, c):
        e = getattr(self, '_eyes', None)
        if e is None:
            pts = [self.body.data.vertices[i].co for i in range(len(self.body.data.vertices))]
            el = [jc for k, jc in self.jc.items() if k in ('joint-l-eye', 'joint-r-eye')]
            self._eyes = e = el
        for ec in e:
            d = c - ec
            if 0.008 < d.z < 0.015 and abs(d.x) < 0.014 and d.y > 0.0 and abs(c.x) > 0.005:   # due sopracciglia, niente monociglio
                return True
        return False

    def _hair(self, sp):
        """capelli (calotta sulla nuca e sui lati) e barba, ricavati dalla superficie della testa"""
        hcol = self._hcol
        hm = C.tex_mat('capelli_%.2f' % hcol[0], 'hessian_230', tuple(min(1, x * 2.2) for x in hcol), 40.0, 0.7, normal=1.0) or U.flat_mat('capelli', hcol, 0.7)
        e = self.jc
        top = self.heads['head']
        eyez = (e['joint-l-eye'].z + e['joint-r-eye'].z) / 2
        def hair_zone(co):
            d = co - top
            if co.z < eyez + 0.004:
                return d.y < -0.005 and co.z > eyez - 0.035       # nuca fino alla nuca bassa
            return not (d.y > 0.02 and co.z < eyez + 0.03)           # tutto tranne la fronte e il viso
        self._shell('capelli', 'head', hair_zone, 0.006, hm)
        if sp.get('barba', self.age != 'young'):
            mouth = Vector(((e['joint-l-eye'].x + e['joint-r-eye'].x) / 2, e['joint-l-eye'].y, eyez - 0.035))
            def beard_zone(co):
                d = co - mouth
                return d.y > -0.03 and -0.035 < d.z < 0.012 and abs(d.x) < 0.045 and not (abs(d.x) < 0.012 and d.z > -0.004)
            self._shell('barba', 'head', beard_zone, 0.004, hm)

    def _velo(self):
        """benda di lino della contadina (carriole e ceste): copre capo, orecchie e nuca, lascia scoperto il viso"""
        lino = U.M_cloth((0.80, 0.75, 0.64))       # lino greggio (la texture CC0 dava un riflesso azzurro)
        e = self.jc
        top = self.heads['head']
        eyez = (e['joint-l-eye'].z + e['joint-r-eye'].z) / 2

        def velo_zone(co):
            if co.z < eyez - 0.06:
                return co.y < top.y - 0.01            # sotto il mento: solo la nuca e il collo dietro
            return not (co.y > top.y + 0.012 and co.z < eyez + 0.032)
        self._shell('velo', 'head', velo_zone, 0.011, lino)

    def _shell(self, name, bone, zone, off, mat):
        src = self.body.data
        keep = set(i for i, b in enumerate(self.dominant) if b in (bone, 'neck_01') and zone(src.vertices[i].co))
        if len(keep) < 10:
            return None
        bm = bmesh.new(); bm.from_mesh(src); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(v.index in keep for v in f.verts)], context='FACES_ONLY')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.normal_update()
        import random as _r
        rr = _r.Random(len(keep))
        for v in bm.verts:
            v.co += v.normal * (off * (0.7 + rr.random() * 0.6))
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = True
        sd = ob.modifiers.new('sp', 'SOLIDIFY'); sd.thickness = off * 0.8; sd.offset = 1
        self.copy_weights(ob); self.soft.append(ob)
        return ob

    def _shell_multi(self, name, bones, zone, off, mat):
        """come _shell, ma su piu' ossa (stola, bande)"""
        src = self.body.data
        keep = set(i for i, b in enumerate(self.dominant) if b in bones and zone(src.vertices[i].co))
        if len(keep) < 10:
            return None
        bm = bmesh.new(); bm.from_mesh(src); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(v.index in keep for v in f.verts)], context='FACES_ONLY')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * off
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = True
        sd = ob.modifiers.new('sp', 'SOLIDIFY'); sd.thickness = 0.004; sd.offset = 1
        self.copy_weights(ob); self.soft.append(ob)
        return ob

    def _folds(self, ob, zw):
        """pieghe verticali della gonnella: onde radiali che crescono verso l'orlo (e lievi sul busto)"""
        for vtx in ob.data.vertices:
            if vtx.co.z >= zw:
                a = math.atan2(vtx.co.y, vtx.co.x)
                r = Vector((vtx.co.x, vtx.co.y, 0))
                if r.length > 1e-5:
                    r.normalize(); k = 0.0015 * math.sin(a * 14 + vtx.co.z * 90)
                    vtx.co.x += r.x * k; vtx.co.y += r.y * k
            if vtx.co.z < zw:
                a = math.atan2(vtx.co.y, vtx.co.x)
                k = ((zw - vtx.co.z) * 0.09 + 0.002) * (math.sin(a * 9) + 0.4 * math.sin(a * 23 + 1.3))
                r = Vector((vtx.co.x, vtx.co.y, 0))
                if r.length > 1e-5:
                    r.normalize()
                    vtx.co.x += r.x * k; vtx.co.y += r.y * k

    def _belt(self, mat, z):
        # raggio della vita misurato sul corpo
        tors = {'pelvis', 'spine_01', 'spine_02', 'spine_03'}
        pts = [v.co for v in self.body.data.vertices if abs(v.co.z - z) < 0.012 and self.dominant[v.index] in tors]
        rx = max(abs(p.x) for p in pts) + 0.006 if pts else 0.06
        ry = max(abs(p.y) for p in pts) + 0.008 if pts else 0.045
        import gg_organic as O
        b = O.lathe('cintura', [(z + 0.008, 1.0), (z - 0.008, 1.0)], 24, 0, 0, rx, ry, mat)
        self.copy_weights(b); self.soft.append(b)
        # borsa e coltello alla cintura (rigidi sul bacino)
        self.add('pelvis', U.cube(-0.02, -0.012, -0.05, 0.02, 0.012, -0.005), U.M_leather(), T_((rx * 0.7, ry * 0.5, z - self.heads['pelvis'].z)))
        self.add('pelvis', U.merge(U.cube(-0.004, -0.004, -0.06, 0.004, 0.004, 0.0), U.cube(-0.006, -0.006, 0.0, 0.006, 0.006, 0.025)), U.M_iron(),
                 T_((-rx * 0.8, ry * 0.3, z - self.heads['pelvis'].z)))

    def _cloak(self, TM):
        import gg_organic as O
        sz = self.heads['spine_03'].z + 0.04
        cl = O.lathe('mantello', [(sz, 0.07), (sz - 0.12, 0.1), (sz - 0.3, 0.13)], 16, 5, 0.08, 1.0, 0.85, TM)
        for v in cl.data.vertices:
            if v.co.y > 0.0:
                v.co.y *= 0.15
            v.co.y -= 0.02
        self.copy_weights(cl); self.soft.append(cl)

    # ---------------------------------------------------- posa
    def pose(self, root, P):
        if self.rider:
            # il bacino siede sulla sella: si abbassa la radice di quanto è alto il bacino a riposo
            root = root @ T_((0, 0, -self.heads['pelvis'].z + 0.02))
        rig = self.rigdef
        J = {}
        Jc = {}
        for b in self.order:
            par = rig[b].get('parent')
            if b == 'Root':
                J[b] = root @ self.Jrest[b]
                continue
            Pj = J[par]
            jn = JOINT_OF.get(b)
            if b in ('upperarm_r', 'upperarm_l', 'thigh_r', 'thigh_l'):
                sx = 1 if b.endswith('_r') else -1
                off = self.Jrest[par].inverted() @ self.heads[b]
                if b.startswith('upper'):
                    M = Pj @ T_(off) @ R_(P.get(jn, 0), P.get('shy_' + b[-1], 0) * sx, P.get('shz_' + b[-1], 0))
                else:
                    M = Pj @ T_(off) @ R_(P.get(jn, 0), P.get('hipy_' + b[-1], 0) * sx)
            elif b in ('lowerarm_r', 'lowerarm_l', 'calf_r', 'calf_l'):
                pb_ = 'upperarm_' + b[-1] if b.startswith('lower') else 'thigh_' + b[-1]
                M = Pj @ T_((0, 0, -self.len[pb_])) @ R_(P.get(jn, 0))
            elif b in ('hand_r', 'hand_l'):
                M = Pj @ T_((0, 0, -self.len['lowerarm_' + b[-1]])) @ R_(P.get('wr_' + b[-1], 0))
                M = M @ (self.Jrest[b].to_3x3().to_4x4())   # mano: orientamento di riposo rispetto al braccio canonico
                M = Pj @ T_((0, 0, -self.len['lowerarm_' + b[-1]])) @ R_(P.get('wr_' + b[-1], 0)) @ self.Jrest[b].to_3x3().to_4x4()
            elif b in ('foot_r', 'foot_l'):
                s_ = b[-1]
                M = Pj @ T_((0, 0, -self.len['calf_' + s_])) @ R_(-(P.get('hip_' + s_, 0) + P.get('kn_' + s_, 0)) * 0.85)
            else:
                rel = self.Jrest[par].inverted() @ self.Jrest[b]
                M = Pj @ rel
                if b == 'pelvis':
                    M = Pj @ rel @ T_((0, 0, P.get('bob', 0))) @ R_(P.get('pel', 0), 0, P.get('pel_z', 0))
                elif b in ('spine_01', 'spine_02', 'spine_03'):
                    M = Pj @ rel @ R_(P.get('lean', 0) / 3.0, 0, P.get('twist', 0) / 3.0)
                elif b == 'head':
                    M = Pj @ rel @ R_(P.get('nod', 0))
            J[b] = M
        # le mani hanno il sistema "di riposo ruotato": per gli accessori serve il sistema canonico
        canon = {}
        for b, jn in JOINT_OF.items():
            if b in ('hand_r', 'hand_l'):
                canon[jn] = J[b] @ self.Jrest[b].to_3x3().to_4x4().inverted()
            else:
                canon[jn] = J[b]
        canon['torso'] = J['spine_02']
        canon['root'] = root
        pb = self.arm.pose.bones
        depth = {}
        for b in self.order:
            par = rig[b].get('parent')
            depth[b] = 0 if not par else depth[par] + 1
        levels = {}
        for b, d in depth.items():
            levels.setdefault(d, []).append(b)
        for d in sorted(levels):
            for b in levels[d]:
                pb[b].matrix = J[b] @ self.Cb[b]
            bpy.context.view_layer.update()
        self._curl_fingers()
        for p in self.parts:
            p.ob.matrix_world = canon.get(p.joint, J.get(p.joint, root)) @ p.local
        return canon

    def _curl_fingers(self):
        pb = self.arm.pose.bones
        for b in pb:
            n = b.name
            if n.startswith(('index_', 'middle_', 'ring_', 'pinky_')):
                ang = 62 if n[-4] != '1' else 48
            elif n.startswith('thumb_'):
                ang = 28
            else:
                continue
            b.matrix_basis = b.matrix_basis @ Matrix.Rotation(math.radians(ang), 4, 'X')
        bpy.context.view_layer.update()
