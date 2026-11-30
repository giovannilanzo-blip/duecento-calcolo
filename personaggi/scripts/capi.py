# -*- coding: utf-8 -*-
"""
LIBRERIA DI CAPI DEL DUECENTO (Italia 1250-1300) per le figure HD (corpo MakeHuman CC0, scheletro game_engine).

Norme: g2/research/vestiario-fonti.md (fogge, pezzi V01-V61) e g2/research/colori-fazioni.md (tinte, ricchi/poveri, volti).

Principio di costruzione (riusabile per il video e per il gioco):
  1. si crea il corpo nudo (CorpoNudo = gg_human.HFigure senza vesti) con armatura e pesi CC0 di MPFB2;
  2. si mette la figura nella POSA DI VESTIZIONE (braccia lungo i fianchi, leggermente aperte);
  3. ogni capo si costruisce in quella posa, attorno al corpo in posa (superficie del corpo spinta in fuori, oppure
     "drappi" a campana adattati alla sezione del corpo quota per quota), riceve i PESI dalle ossa vicine e viene
     riportato nella posa di riposo con lo skinning inverso (v_riposo = (somma w_i M_i)^-1 v_posa).
  Così ogni capo è una mesh con modificatore Armatura sullo stesso scheletro della figura: segue qualunque
  animazione (Mixamo, BVH, pose del gioco) senza parti da riposizionare a mano; nella posa di vestizione è
  esattamente com'è stato modellato.  I pezzi rigidi (elmi, cappelli, armi, scudi) hanno peso 1 sul loro osso.

Scala: figura alta 0,86 BU = 1,75 m, quindi 1 cm = 0,0049 BU (costante CM).
I file della pipeline HD sono COPIE in hd_base/ (gli originali non si toccano); i dati CC0 si leggono dagli originali.
"""
import os, sys, math, random
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion, kdtree

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, 'hd_base')
HD_ORIG = os.environ.get('GG_HD_ORIG', os.path.join(os.path.dirname(HERE), 'hd'))
TEX = os.path.join(os.path.dirname(HERE), 'tex')
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import gg_common as C
import gg_units as U
import gg_human as GH
GH.DATA = os.path.join(HD_ORIG, 'cc0', 'mpfb2', 'estratto', 'data')
GH.TEX_MPFB = os.path.join(GH.DATA, 'textures')

CM = 0.86 / 175.0          # un centimetro in BU
TAU = 2 * math.pi
T_ = Matrix.Translation


def lin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ============================================================================ tinte (colori-fazioni.md § 1, § 4, § 5)
TINTE = {
    'bianco': '#e6dfcc', 'lino': '#cdbf9f', 'robbia': '#a8322a', 'scarlatto': '#b01c22', 'nero': '#2a2522',
    'reseda': '#cf9e32', 'guado': '#30508c', 'verde': '#456b3c', 'bruno': '#6b4a30', 'bigio': '#8a8172',
    'morello': '#5a2038', 'P': '#e6dfcc', 'S': '#b3262a',
    'saio': '#76695a',                       # lana non tinta grigio-bruna (tonache di san Francesco)
    'robbia_sbiadito': '#94503f', 'verde_sbiadito': '#5f7451',
    'cuoio': '#8a5e38', 'cuoio_bruno': '#5a3a22', 'cuoio_scuro': '#3a281a', 'cuoio_rosso': '#7a3e26',
}
CAPELLI = {'castano_scuro': '#3a2618', 'castano': '#5a3a22', 'nero': '#1e1814', 'biondo_scuro': '#8a6a3e',
           'rosso': '#7a3a1e', 'brizzolato': '#7a7064'}
IRIDI = {'castano_scuro': '#3a2414', 'castano': '#6a4426', 'nocciola': '#7a6a3a', 'grigio_verde': '#6a7464',
         'azzurro_grigio': '#6a7f92'}
PELLE = {'chiara': '#e8bfa6', 'abbronzata': '#c99a7a', 'olivastra': '#b88a68'}

_MATS = {}
G = {'colore': '#1e8fff'}       # colore del giocatore di prova (azzurro acceso); il gioco lo sostituisce


def giocatore():
    """stoffa nel colore del giocatore (G): fascia in vita, capo della testa, fascia dell'elmo, bordo dello scudo"""
    return stoffa(G['colore'], 'lana')


def fascia_G(fig, margine, alto=0.024, z=None):
    """fascia larga in vita nel colore del giocatore (contrassegno visibile anche nello sprite piccolo)"""
    return cintura(fig, 'fascia_G', giocatore(), margine, alto=alto, z=z)


def _mat(key, fn):
    if key not in _MATS:
        _MATS[key] = fn()
    return _MATS[key]


def stoffa(colore, trama='lana', scala=None):
    """stoffa con trama CC0 (Poly Haven) portata al colore medio voluto. trama: 'lana' (panno fine), 'lana_grossa'
    (bigello, saio), 'lino' (camicie, camici, bende), 'seta'"""
    hexc = TINTE.get(colore, colore)
    def mk():
        aid, sc, nrm, rough = {'lana': ('rough_linen', 12.0, 0.35, 0.9), 'lana_grossa': ('hessian_230', 16.0, 0.7, 0.95),
                               'lino': ('rough_linen', 18.0, 0.5, 0.85), 'seta': ('rough_linen', 30.0, 0.15, 0.55)}[trama]
        alb = lin(hexc)
        tint = C._albedo_tint(aid, alb)
        m = C.tex_mat('v_%s_%s' % (trama, hexc), aid, tint, scala or sc, rough, normal=nrm, grime=0.22)
        if m is None:
            m = U.M_cloth(alb)
        m['wb'] = alb
        return m
    return _mat(('stoffa', hexc, trama, scala), mk)


def cuoio(colore='cuoio'):
    hexc = TINTE.get(colore, colore)
    def mk():
        alb = lin(hexc)
        m = C.tex_mat('v_cuoio_%s' % hexc, 'brown_leather', C._albedo_tint('brown_leather', alb), 14.0, 0.6, normal=0.5, grime=0.25)
        if m is None:
            m = U.flat_mat('v_cuoio_%s' % hexc, alb, 0.6)
        m['wb'] = alb
        return m
    return _mat(('cuoio', hexc), mk)


def piatto(nome, colore, rough=0.6, metal=0.0):
    c = lin(colore) if isinstance(colore, str) else colore
    def mk():
        m = U.flat_mat('v_' + nome, c, rough, metal)
        m['wb'] = c
        return m
    return _mat(('piatto', nome), mk)


def maglia():
    """maglia di ferro: anelli (Voronoi) con rilievo, Metallic 1, ruvidità 0,5 (colori-fazioni § 4)"""
    def mk():
        b = C.MB('v_maglia')
        b.bsdf.inputs['Metallic'].default_value = 1.0
        co = b.coord('Object')
        vo = b.voronoi(co, 170.0, 'F1')     # anelli meno fitti: niente sfarfallio nel movimento
        ring = b.ramp(vo.outputs['Distance'], [(0.0, (0.0, 0.0, 0.0)), (0.25, (1, 1, 1)), (0.55, (1, 1, 1)), (0.75, (0.1, 0.1, 0.1))])
        bw = b.n.new('ShaderNodeRGBToBW'); b.link(ring, bw.inputs[0])
        nz = b.noise(co, 30.0, 3, 0.6)
        col = b.mixc(bw.outputs[0], b.ramp(nz.outputs['Fac'], [(0.3, (0.17, 0.165, 0.16)), (0.7, (0.24, 0.235, 0.23))]),
                     b.ramp(nz.outputs['Fac'], [(0.3, (0.42, 0.42, 0.42)), (0.7, (0.56, 0.555, 0.55))]))
        m = b.finish(col, 0.5, b.bump(bw.outputs[0], 0.30, 0.0015), 0.35, ground_dirt=False)
        m['wb'] = (0.40, 0.40, 0.40)
        return m
    return _mat('maglia', mk)


def ferro(tono='brunito'):
    """elmi e cappelli di ferro nelle tre tonalità di colori-fazioni § 4"""
    def mk():
        m = U.M_helm(tono)
        m['wb'] = {'brunito': (0.07, 0.065, 0.06), 'lucido': (0.32, 0.32, 0.31)}.get(tono, (0.18, 0.16, 0.14))
        return m
    return _mat(('ferro', tono), mk)


def oro():
    return piatto('oro', (0.80, 0.55, 0.20), 0.35, 1.0)


def trapunta(colore='lino'):
    """gambeson: lino o fustagno imbottito con cuciture verticali ogni 3 cm (rilievo a fasce attorno al busto)"""
    hexc = TINTE.get(colore, colore)
    def mk():
        alb = lin(hexc)
        b = C.MB('v_trapunta_%s' % hexc)
        co = b.coord('Object')
        sep = b.n.new('ShaderNodeSeparateXYZ'); b.link(co, sep.inputs[0])
        ang = b.math('ARCTAN2', sep.outputs[1], sep.outputs[0])
        st = b.math('SINE', b.math('MULTIPLY', ang, 64.0))
        st = b.math('POWER', b.math('ABSOLUTE', st), 0.35)
        nz = b.noise(co, 140.0, 3, 0.6)
        col = b.ramp(nz.outputs['Fac'], [(0.3, tuple(x * 0.9 for x in alb)), (0.7, tuple(min(1, x * 1.05) for x in alb))])
        col = b.mixc(b.math('MULTIPLY', b.math('SUBTRACT', 1.0, st), 0.35), col, tuple(x * 0.55 for x in alb))
        m = b.finish(col, 0.9, b.bump(st, 0.6, 0.004), 0.35, ground_dirt=False)
        for inp in b.bsdf.inputs:
            if inp.name == 'Sheen Weight':
                inp.default_value = 0.3
        m['wb'] = alb
        return m
    return _mat(('trapunta', hexc), mk)


def vaio():
    """pelliccia di vaio: scudetti alternati grigio-azzurri e bianchi (orli dei ricchi)"""
    def mk():
        b = C.MB('v_vaio')
        co = b.coord('Object')
        br = b.brick(co, 160.0, 0.5, 0.5, 0.0, (0.40, 0.42, 0.46), (0.82, 0.80, 0.76), (0.6, 0.6, 0.6), 0.5, 0.0, 0.0)
        nz = b.noise(co, 900.0, 2, 0.6)
        col = b.mixc(0.25, br.outputs['Color'], b.ramp(nz.outputs['Fac'], [(0.3, (0.5, 0.5, 0.5)), (0.7, (0.95, 0.95, 0.95))]), 'MULTIPLY')
        m = b.finish(col, 0.95, b.bump(nz.outputs['Fac'], 0.4, 0.003), 0.3, ground_dirt=False)
        m['wb'] = (0.6, 0.6, 0.62)
        return m
    return _mat('vaio', mk)


def immagine(nome, png, rough=0.7):
    """materiale con immagine sulle UV (giglio di Firenze su scudo e sopravveste)"""
    def mk():
        m = bpy.data.materials.new('v_' + nome)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes['Principled BSDF']
        img = nt.nodes.new('ShaderNodeTexImage')
        img.image = bpy.data.images.load(os.path.join(TEX, png), check_existing=True)
        img.extension = 'EXTEND'
        uv = nt.nodes.new('ShaderNodeUVMap')
        nt.links.new(uv.outputs[0], img.inputs[0])
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 300.0
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 0.12
        nt.links.new(img.outputs['Color'], mix.inputs['A'])
        nt.links.new(nz.outputs['Color'], mix.inputs['B'])
        nt.links.new(mix.outputs['Result'], bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value = rough
        m['wb'] = (0.8, 0.75, 0.68)
        return m
    return _mat(('img', nome), mk)


# ============================================================================ corpo nudo
class CorpoNudo(GH.HFigure):
    """HFigure senza vesti: pelle, occhi, sopracciglia, capelli (e barba), calze come materiale sul corpo.
    spec: pelle (lineare), capelli (lineare), iride (lineare), barba (bool), calze (lineare o None = gambe nude),
    tonsura (bool), senza_capelli (bool)"""

    def dress(self, sp, TM):
        rr = random.Random(sp.get('seme', 1))
        tone = sp['skin']
        self._face_setup(sp, rr)
        skin = GH.M_volto(tone, '%.3f_%.3f_%.3f' % tone)
        iris = sp['iride']
        eye = GH.M_occhio(iris, '%.3f_%.3f' % iris[:2])
        hcol = self._hcol
        brow = U.flat_mat('sopracciglio_%.3f' % hcol[0], tuple(0.55 * x * 0.8 + 0.45 * t for x, t in zip(hcol, tone)), 0.8)
        hose = sp.get('calze_mat') or skin
        legs = sp.get('gambe_mat') or hose
        me = self.body.data
        for m in (skin, hose, skin, eye, brow, legs):
            me.materials.append(m)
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
                p.material_index = 2 if not sp.get('piedi_calze') else 1
            elif b in ('thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'pelvis'):
                p.material_index = 1
            else:
                p.material_index = 0
        if not sp.get('senza_capelli'):
            self._hair(sp)
            if sp.get('tonsura'):
                hob = bpy.data.objects.get(self._last_hair) if getattr(self, '_last_hair', None) else None
        self.wkind = None

    def _shell(self, name, bone, zone, off, mat):
        ob = GH.HFigure._shell(self, name, bone, zone, off, mat)
        if ob is not None and name == 'capelli':
            self._last_hair = ob.name
        return ob

    def helmet(self, sp, TM):
        pass

    def weapon(self, sp, TM):
        self.wkind = None

    def shield(self, sp, TM):
        pass


# ============================================================================ posa di vestizione e skinning
def prepara(fig):
    """matrici del corpo in numpy: coordinate di riposo, pesi normalizzati, osso dominante, misure della testa"""
    me = fig.body.data
    nv = len(me.vertices)
    a = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', a)
    fig.V0 = a.reshape(-1, 3).astype(np.float64)
    fig.gn = [g.name for g in fig.body.vertex_groups]
    fig.gi = {n: i for i, n in enumerate(fig.gn)}
    W = np.zeros((nv, len(fig.gn)))
    for v in me.vertices:
        for ge in v.groups:
            W[v.index, ge.group] = ge.weight
    s = W.sum(1, keepdims=True); s[s == 0] = 1.0
    fig.W = W / s
    fig.dom = np.array([fig.gi.get(d, -1) if d else -1 for d in fig.dominant])
    fig.vesti = []
    fig.me_src = me.copy()          # superficie intera del corpo per i gusci (nascondi_corpo toglie facce al corpo visibile)


def maschera(fig, ossa):
    idx = [fig.gi[o] for o in ossa if o in fig.gi]
    return np.isin(fig.dom, idx)


def _ruota_osso(fig, b, R, center):
    pb = fig.arm.pose.bones[b]
    M = T_(center) @ R.to_4x4() @ T_(-center)
    pb.matrix = M @ pb.matrix
    bpy.context.view_layer.update()


def posa_vestizione(fig, apertura=18.0, avanti=3.0, gomito=12.0, presa=(), dita=18.0, gambe=1.5, gomito_presa=72.0):
    """braccia lungo i fianchi (apertura laterale in gradi dalla verticale), gomito appena piegato in avanti;
    'presa' = mani che stringono un oggetto ('r', 'l'): dita chiuse"""
    pb = fig.arm.pose.bones
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for side, sx in (('l', -1.0), ('r', 1.0)):
        # gambe: coscia e tibia quasi verticali (piedi meno divaricati), piede che resta piatto
        for bb in ('thigh_' + side, 'calf_' + side):
            hb = Vector(pb[bb].head); db = (Vector(pb[bb].tail) - hb).normalized()
            tg = Vector((sx * math.sin(math.radians(gambe)), 0.0, -1.0)).normalized()
            if bb.startswith('calf'):
                tg = Vector((sx * math.sin(math.radians(gambe)), -0.03, -1.0)).normalized()
            _ruota_osso(fig, bb, db.rotation_difference(tg).to_matrix(), hb)
        fb = 'foot_' + side
        M0 = fig.arm.data.bones[fb].matrix_local
        cur = pb[fb].matrix
        _ruota_osso(fig, fb, (M0.to_3x3() @ cur.to_3x3().inverted()), Vector(pb[fb].head))
        b = 'upperarm_' + side
        h = Vector(pb[b].head); d0 = (Vector(pb[b].tail) - h).normalized()
        tgt = Vector((sx * math.sin(math.radians(apertura)), math.sin(math.radians(avanti)), -1.0)).normalized()
        _ruota_osso(fig, b, d0.rotation_difference(tgt).to_matrix(), h)
        # avambraccio: direzione voluta = braccio piegato in avanti di 'gomito' gradi
        ax = tgt.cross(Vector((0, 1, 0))).normalized()
        tgt2 = (Matrix.Rotation(math.radians(gomito_presa if side in presa else gomito), 3, ax) @ tgt).normalized()
        b2 = 'lowerarm_' + side
        h2 = Vector(pb[b2].head); d2 = (Vector(pb[b2].tail) - h2).normalized()
        _ruota_osso(fig, b2, d2.rotation_difference(tgt2).to_matrix(), h2)
        # mano: allineata all'avambraccio (polso dritto)
        b3 = 'hand_' + side
        h3 = Vector(pb[b3].head); d3 = (Vector(pb[b3].tail) - h3).normalized()
        _ruota_osso(fig, b3, d3.rotation_difference(tgt2).to_matrix(), h3)
    for b in pb:
        n = b.name
        side = n[-1]
        if n.startswith(('index_', 'middle_', 'ring_', 'pinky_')):
            ang = (82 if not n.endswith('01_' + side) else 70) if side in presa else dita
        elif n.startswith('thumb_'):
            ang = 40 if side in presa else 8
        else:
            continue
        b.matrix_basis = b.matrix_basis @ Matrix.Rotation(math.radians(ang), 4, 'X')
        bpy.context.view_layer.update()
    aggiorna_posa(fig)


def aggiorna_posa(fig):
    """matrici di skinning delle ossa e corpo in posa (fig.VP)"""
    pb = fig.arm.pose.bones
    bones = fig.arm.data.bones
    Ms = np.zeros((len(fig.gn), 4, 4))
    for i, n in enumerate(fig.gn):
        Ms[i] = np.array(pb[n].matrix @ bones[n].matrix_local.inverted()) if n in pb else np.eye(4)
    fig.Ms = Ms
    P = np.zeros_like(fig.V0)
    for g in range(len(fig.gn)):
        w = fig.W[:, g]
        nz = w > 0
        if nz.any():
            P[nz] += w[nz, None] * (fig.V0[nz] @ Ms[g, :3, :3].T + Ms[g, :3, 3])
    fig.VP = P
    fig.kd_all = None
    misure(fig)


def misure(fig):
    """misure del corpo in posa: testa, collo, spalle, vita, ginocchio, caviglia, mani"""
    VP = fig.VP
    hm = maschera(fig, ['head'])
    H = VP[hm]
    e = fig.jc
    m = {}
    m['occhi_z'] = (e['joint-l-eye'].z + e['joint-r-eye'].z) / 2
    m['occhio_y'] = (e['joint-l-eye'].y + e['joint-r-eye'].y) / 2
    m['testa_top'] = H[:, 2].max()
    m['testa_dietro'] = H[:, 1].min()
    band = H[np.abs(H[:, 2] - (m['occhi_z'] + 0.012)) < 0.006]
    m['testa_rx'] = np.abs(band[:, 0]).max()
    m['testa_cy'] = (band[:, 1].max() + band[:, 1].min()) / 2
    m['testa_ry'] = (band[:, 1].max() - band[:, 1].min()) / 2
    m['fronte_y'] = band[:, 1].max()
    m['mento_z'] = H[H[:, 1] > m['testa_cy'] + 0.01][:, 2].min()
    m['collo_z'] = fig.heads['neck_01'].z
    m['spalla_z'] = (fig.heads['upperarm_l'].z + fig.heads['upperarm_r'].z) / 2
    m['spalla_x'] = abs(fig.heads['upperarm_l'].x)
    m['bacino_z'] = fig.heads['pelvis'].z
    m['vita_z'] = fig.heads['pelvis'].z + 0.035
    m['ginocchio_z'] = (fig.heads['calf_l'].z + fig.heads['calf_r'].z) / 2
    m['caviglia_z'] = (fig.heads['foot_l'].z + fig.heads['foot_r'].z) / 2
    m['spine3_z'] = fig.heads['spine_03'].z
    for s in ('l', 'r'):
        hh = VP[maschera(fig, ['hand_' + s])]
        m['mano_' + s] = hh.mean(0)
        m['mano_min_' + s] = hh[:, 2].min()
        pbn = fig.arm.pose.bones['hand_' + s]
        m['polso_' + s] = np.array(pbn.head)
        la = fig.arm.pose.bones['lowerarm_' + s]
        d = np.array(la.tail) - np.array(la.head)
        m['avambraccio_' + s] = d / np.linalg.norm(d)
        m['gomito_' + s] = np.array(la.head)
    fig.m = m


def pesi_vicini(fig, P, ossa=None, k=4):
    """pesi presi dai k vertici del corpo in posa più vicini (eventualmente solo dalle ossa indicate)"""
    msk = maschera(fig, ossa) if ossa else np.ones(len(fig.VP), bool)
    idx = np.nonzero(msk)[0]
    kd = kdtree.KDTree(len(idx))
    for j, i in enumerate(idx):
        kd.insert(fig.VP[i], j)
    kd.balance()
    Wg = np.zeros((len(P), len(fig.gn)))
    for n, p in enumerate(P):
        res = kd.find_n(Vector(p), k)
        tot = 0.0
        for co, j, d in res:
            w = 1.0 / (d + 1e-4)
            Wg[n] += w * fig.W[idx[j]]
            tot += w
        Wg[n] /= max(tot, 1e-9)
    return Wg


def pesi_osso(fig, P, osso):
    Wg = np.zeros((len(P), len(fig.gn)))
    Wg[:, fig.gi[osso]] = 1.0
    return Wg


def pesi_gonna(fig, P, gamba=0.8, ossa_sopra=None):
    """gonne e lembi: sopra la vita pesi del corpo; sotto la vita il bacino sfuma verso le cosce (sinistra/destra
    secondo x) fino a 'gamba' al ginocchio; niente pesi delle tibie, così l'orlo non si strappa fra le gambe"""
    m = fig.m
    zw, zk = m['vita_z'], m['ginocchio_z']
    up = P[:, 2] >= zw
    Wg = np.zeros((len(P), len(fig.gn)))
    if up.any():
        Wg[up] = pesi_vicini(fig, P[up], ossa_sopra or ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r', 'neck_01'])
    lo = ~up
    t = np.clip((zw - P[lo, 2]) / max(1e-6, zw - zk), 0.0, 1.0)
    netto = gamba >= 0.97          # gonne spaccate: ogni lembo segue la sua coscia fino all'orlo
    wl = gamba * t ** (0.55 if netto else 0.8)
    s = np.clip(0.5 - P[lo, 0] / (0.012 if netto else 0.05), 0.0, 1.0)        # x < 0: sinistra di chi indossa
    s = s * s * (3 - 2 * s)
    Wg[lo, fig.gi['pelvis']] = 1.0 - wl
    Wg[lo, fig.gi['thigh_l']] = wl * s
    Wg[lo, fig.gi['thigh_r']] = wl * (1 - s)
    return Wg


def a_riposo(fig, P, Wg):
    s = Wg.sum(1, keepdims=True); s[s == 0] = 1.0
    Wg = Wg / s
    Mb = np.einsum('kg,gij->kij', Wg, fig.Ms)
    return np.linalg.solve(Mb[:, :3, :3], (P - Mb[:, :3, 3])[..., None])[..., 0]


def oggetto(fig, nome, bm, mats, pesi='vicini', ossa=None, solido=0.0, solido_off=1.0, suddivisione=0, liscio=True,
            gamba=0.8, facce=None, fodera=False):
    """mesh in posa (bmesh) -> oggetto skinnato sullo scheletro della figura, riportato a riposo.
    facce: funzione(centro della faccia) -> indice del materiale; fodera: l'interno e l'orlo dello spessore prendono
    il materiale successivo (mantello foderato di vaio)"""
    if facce is not None:
        for f in bm.faces:
            f.material_index = facce(f.calc_center_median())
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(nome, me)
    fig.coll.objects.link(ob)
    for m_ in mats:
        me.materials.append(m_)
    n = len(me.vertices)
    if n == 0:
        return ob
    a = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', a)
    P = a.reshape(-1, 3).astype(np.float64)
    if pesi == 'vicini':
        if ossa is None:
            ossa = getattr(fig, '_ossa_last', None)
        Wg = pesi_vicini(fig, P, ossa)
    elif pesi == 'gonna':
        Wg = pesi_gonna(fig, P, gamba)
    elif isinstance(pesi, str):
        Wg = pesi_osso(fig, P, pesi)
    else:
        Wg = pesi(fig, P)
    R = a_riposo(fig, P, Wg)
    me.vertices.foreach_set('co', R.astype(np.float32).ravel())
    me.update()
    cols = np.nonzero(Wg.max(0) > 1e-4)[0]
    s = Wg.sum(1, keepdims=True); s[s == 0] = 1.0
    Wn = Wg / s
    for g in cols:
        vg = ob.vertex_groups.new(name=fig.gn[g])
        w = Wn[:, g]
        for i in np.nonzero(w > 1e-4)[0]:
            vg.add([int(i)], float(w[i]), 'REPLACE')
    md = ob.modifiers.new('arm', 'ARMATURE'); md.object = fig.arm
    if solido:
        sd = ob.modifiers.new('sp', 'SOLIDIFY'); sd.thickness = solido; sd.offset = solido_off
        sd.use_even_offset = False
        if fodera:
            sd.material_offset = 1; sd.material_offset_rim = 1
    if suddivisione:
        ss = ob.modifiers.new('sub', 'SUBSURF'); ss.levels = ss.render_levels = suddivisione
    for p in me.polygons:
        p.use_smooth = liscio
    fig.vesti.append(ob)
    fig._ossa_last = None
    return ob


# ============================================================================ generatori di forme
def bm_corpo_in_posa(fig):
    bm = bmesh.new()
    bm.from_mesh(getattr(fig, 'me_src', None) or fig.body.data)
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        v.co = Vector(fig.VP[v.index])
    lay = bm.verts.layers.int.new('src')
    for v in bm.verts:
        v[lay] = v.index
    return bm


def guscio(fig, ossa, offset, tagli=(), zona=None, tutte=False, liscia=0):
    """superficie del corpo in posa, solo sulle ossa date (e nella zona), tagliata da piani netti
    (tagli = [(punto, normale)]: si toglie la parte verso cui punta la normale), spinta in fuori di 'offset'"""
    keep = maschera(fig, ossa)
    bm = bm_corpo_in_posa(fig)
    dele = []
    for f in bm.faces:
        ins = [bool(keep[v.index]) and (zona is None or zona(v.co)) for v in f.verts]
        if (not all(ins)) if tutte else (sum(ins) * 2 < len(ins)):
            dele.append(f)
    bmesh.ops.delete(bm, geom=dele, context='FACES')
    for tg in tagli:
        p, nrm = Vector(tg[0]), Vector(tg[1])
        if len(tg) > 2:          # taglio locale: solo la geometria entro il raggio dato (polsi, gomiti)
            vs = set(v for v in bm.verts if (v.co - p).length < tg[2])
            geom = list(vs) + [e for e in bm.edges if all(v in vs for v in e.verts)] + [f for f in bm.faces if all(v in vs for v in f.verts)]
        else:
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p, plane_no=nrm, clear_outer=True)
        if len(tg) > 2:
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (v.co - p).length < tg[2] and (v.co - p).dot(nrm) > 1e-5], context='VERTS')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.normal_update()
    for _ in range(liscia):
        bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    fig._ossa_last = list(ossa)
    nr = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += nr[v] * offset
    return bm


class _Supporti:
    """sezioni del corpo in posa quota per quota: funzione di supporto h(theta) (inviluppo convesso)"""
    def __init__(self, fig, ossa, centro, dz=0.010):
        self.P = fig.VP[maschera(fig, ossa)]
        self.c = np.array(centro, float)
        self.dz = dz
        self.cache = {}

    def h(self, z, th):
        key = round(z / 0.004)
        if key not in self.cache:
            zz = key * 0.004
            sel = np.abs(self.P[:, 2] - zz) < self.dz
            if sel.sum() < 3:
                self.cache[key] = None
            else:
                self.cache[key] = self.P[sel, :2] - self.c
        d = self.cache[key]
        if d is None:
            return np.zeros_like(th)
        dirs = np.stack([np.cos(th), np.sin(th)], 1)
        return np.maximum((d @ dirs.T).max(0), 0.0)


def drappo(fig, ztop, zbot, ossa, margine=0.006, svasatura=0.0, pieghe=0, ampiezza=0.0, a0=0.0, a1=TAU, nseg=72,
           nring=18, centro=None, dz=0.010, fase=0.0, rmin=0.0, raggio_top=None, curva=1.0):
    """superficie a campana adattata al corpo: per ogni quota il raggio a ogni angolo è il supporto della sezione
    del corpo (ossa date) + margine, mai minore dell'anello sopra + svasatura (la stoffa cade, non rientra).
    ztop, zbot: numeri o funzioni dell'angolo (orli rialzati, rimbocchi, pianeta). Angolo 0 = +X (sinistra di chi
    indossa), 90° = davanti (+Y). Restituisce (bm, griglia di vertici [anello][colonna], angoli)."""
    closed = (a1 - a0) >= TAU - 1e-6
    if closed:
        th = np.linspace(a0, a0 + TAU, nseg, endpoint=False)
    else:
        th = np.linspace(a0, a1, nseg + 1)
    ncol = len(th)
    if centro is None:
        pv = fig.VP[maschera(fig, ['pelvis'])]
        centro = (0.0, float(pv[:, 1].mean()))
    S = _Supporti(fig, ossa, centro, dz)
    fig._ossa_last = list(ossa)
    zt = np.array([ztop(t) if callable(ztop) else ztop for t in th])
    zb = np.array([zbot(t) if callable(zbot) else zbot for t in th])
    rows = []
    rprev = None
    zprev = None
    for k in range(nring + 1):
        t = (k / nring) ** curva
        z = zt + (zb - zt) * t
        h = np.array([S.h(z[j], th[j:j + 1])[0] for j in range(ncol)])
        r = h + margine
        if k == 0 and raggio_top is not None:
            r = np.maximum(r, raggio_top)
        if rprev is not None:
            r = np.maximum(r, rprev + svasatura * np.maximum(zprev - z, 0))
        r = np.maximum(r, rmin)
        rows.append((z.copy(), r.copy(), h.copy()))
        rprev, zprev = r, z
    bm = bmesh.new()
    grid = []
    for k, (z, r, h) in enumerate(rows):
        t = k / nring
        rr = r.copy()
        if pieghe:
            f = 0.62 * np.sin(pieghe * th + fase) + 0.28 * np.sin(2.3 * pieghe * th + 1.7 + fase) + 0.18
            rr = np.maximum(rr + ampiezza * t ** 1.1 * f, h + margine * 0.55)
        ring = [bm.verts.new((centro[0] + rr[j] * math.cos(th[j]), centro[1] + rr[j] * math.sin(th[j]), z[j])) for j in range(ncol)]
        grid.append(ring)
    for k in range(nring):
        for j in range(ncol if closed else ncol - 1):
            j2 = (j + 1) % ncol
            bm.faces.new((grid[k][j], grid[k + 1][j], grid[k + 1][j2], grid[k][j2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # normali verso l'esterno
    f0 = bm.faces[0]
    f0c = f0.calc_center_median()
    if (Vector((f0c.x - centro[0], f0c.y - centro[1], 0))).dot(f0.normal) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return bm, grid, th


def spacchi(bm, grid, th, angoli, zmax, largh=1):
    """apre la campana negli angoli dati (spacco davanti/dietro) sotto la quota zmax"""
    ncol = len(th)
    dele = set()
    for a in angoli:
        j = int(np.argmin(np.abs(((th - a + math.pi) % TAU) - math.pi)))
        for k in range(len(grid) - 1):
            for jj in range(j - largh + 1, j + 1):
                jj %= ncol
                v1 = grid[k][jj]
                if v1.co.z < zmax:
                    for f in v1.link_faces:
                        vs = f.verts
                        if all(v.co.z < zmax + 0.02 for v in vs):
                            cen = f.calc_center_median()
                            aa = math.atan2(cen.y - 0, cen.x)
                            dele.add(f)
    # tieni solo le facce che toccano la colonna j e j+1 (una striscia larga 'largh')
    bmesh.ops.delete(bm, geom=list(dele), context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')


def tubo(bm, punti, raggi, seg=10):
    """tubo lungo una polilinea (corda, becchetto, pastorale, infule arrotondate)"""
    pts = [Vector(p) for p in punti]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if prev_n is None:
            a = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            n1 = d.cross(a).normalized()
        else:
            n1 = (prev_n - d * prev_n.dot(d)).normalized()
        prev_n = n1
        n2 = d.cross(n1)
        r = raggi[i] if hasattr(raggi, '__len__') else raggi
        rings.append([bm.verts.new(p + (n1 * math.cos(TAU * k / seg) + n2 * math.sin(TAU * k / seg)) * r) for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return bm


def _xf(bm, M):
    for v in bm.verts:
        v.co = M @ v.co
    return bm


def anello(fig, z, ossa, margine, alto=0.016, nseg=48, centro=None, mats=None):
    """fascia orizzontale aderente (cintura, colletto, orlo): anello del supporto del corpo + margine"""
    bm, grid, th = drappo(fig, z + alto / 2, z - alto / 2, ossa, margine, nseg=nseg, nring=2, centro=centro)
    return bm


# ============================================================================ capi
TORSO = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r']
BRACCIA = ['upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r']
GAMBE = ['thigh_l', 'thigh_r', 'calf_l', 'calf_r']
GAMBE_ALTE = ['thigh_l', 'thigh_r']


def _taglio_polsi(fig, rientro=0.004):
    out = []
    for s in ('l', 'r'):
        p = fig.m['polso_' + s] - fig.m['avambraccio_' + s] * rientro
        out.append((tuple(p), tuple(fig.m['avambraccio_' + s]), 0.07))
    return out


def _taglio_gomiti(fig, sotto=0.01):
    out = []
    for s in ('l', 'r'):
        p = fig.m['gomito_' + s] + fig.m['avambraccio_' + s] * sotto
        out.append((tuple(p), tuple(fig.m['avambraccio_' + s]), 0.07))
    return out


def _scollo(fig, profondita=0.0, inclinazione=0.5):
    """piano dello scollo tondo: più basso davanti"""
    z = fig.m['collo_z'] - 0.006 - profondita
    n = Vector((0, inclinazione, 1)).normalized()
    return ((0.0, float(fig.heads['neck_01'].y), z), tuple(n))


def busto(fig, nome, mat, offset=0.004, maniche='polso', scollo=0.0, sotto=None, solido=0.003, ossa_extra=(), facce=None,
          mats_extra=(), liscia=0):
    """V01/V06: parte alta di camicia, gonnella o cotta: busto e maniche strette (fino al polso o al gomito, o senza)"""
    ossa = list(TORSO) + list(ossa_extra)
    tagli = [((0, 0, sotto if sotto is not None else fig.m['vita_z'] - 0.012), (0, 0, -1))]
    (p0, nn) = _scollo(fig, scollo)
    p0 = Vector(p0); nn = Vector(nn)
    def zona(co):
        return not (abs(co.x) < 0.034 and (co - p0).dot(nn) > 0)
    if maniche == 'polso':
        ossa += BRACCIA
        tagli += _taglio_polsi(fig)
    elif maniche == 'gomito':
        ossa += BRACCIA
        tagli += _taglio_gomiti(fig)
    elif maniche == 'nessuna':
        xs = fig.m['spalla_x'] + 0.012
        tagli += [((xs, 0, 0), (1, 0, 0)), ((-xs, 0, 0), (-1, 0, 0))]
    bm = guscio(fig, ossa + ['neck_01'], offset, tagli, zona=zona, liscia=liscia)
    if maniche == 'polso':
        nascondi_corpo(fig, ['spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r'])
    return oggetto(fig, nome, bm, [mat] + list(mats_extra), 'vicini', solido=solido, facce=facce)


def nascondi_corpo(fig, ossa):
    """toglie le facce del corpo coperte dalla veste (la pelle non può più bucare la stoffa); i vertici restano"""
    keep = set(ossa)
    bm = bmesh.new(); bm.from_mesh(fig.body.data)
    dele = [f for f in bm.faces if all(fig.dominant[v.index] in keep for v in f.verts)]
    bmesh.ops.delete(bm, geom=dele, context='FACES_ONLY')
    bm.to_mesh(fig.body.data); bm.free()


def gonna(fig, nome, mat, orlo='ginocchio', margine=0.012, svasatura=0.07, pieghe=12, ampiezza=0.020,
          rimbocco=0.0, spacco=None, ztop=None, gamba=None, ossa=None, solido=0.004, nseg=72, mats_extra=(), facce=None):
    """V06-V09, V29: gonna a campana dalla vita all'orlo. orlo: 'meta_coscia', 'ginocchio', 'polpaccio', 'caviglia',
    'terra' o una quota; rimbocco: alza l'orlo davanti (gonnella rimboccata nella cintura); spacco: quota fino a cui
    è aperta davanti e dietro (sopravvesti)"""
    m = fig.m
    zk, za = m['ginocchio_z'], m['caviglia_z']
    zo = {'meta_coscia': (m['vita_z'] + zk) / 2 - 0.01, 'ginocchio': zk - 0.012, 'sotto_ginocchio': zk - 0.04,
          'polpaccio': (zk + za) / 2, 'caviglia': za + 0.012, 'terra': 0.012}.get(orlo, orlo)
    zt = ztop if ztop is not None else m['vita_z'] + 0.010
    if rimbocco:
        zb = lambda a: zo + rimbocco * max(0.0, math.sin(a)) ** 2
    else:
        zb = zo
    ossa = ossa or ['pelvis', 'spine_01'] + GAMBE
    bm, grid, th = drappo(fig, zt, zb, ossa, margine, svasatura, pieghe, ampiezza, nseg=nseg, nring=16)
    if spacco is not None:
        spacchi(bm, grid, th, [math.pi / 2, 3 * math.pi / 2], spacco)
    if gamba is None:
        gamba = {'meta_coscia': 0.9, 'ginocchio': 0.85, 'sotto_ginocchio': 0.8, 'polpaccio': 0.7}.get(orlo, 0.55)
        if spacco is not None:
            gamba = 1.0
    return oggetto(fig, nome, bm, [mat] + list(mats_extra), 'gonna', solido=solido, gamba=gamba, facce=facce)


def rimbocco_cintura(fig, nome, mat, sopra=0.010, gonfio=0.007, alto=0.030):
    """il «sacco» della veste che ricade sopra la cintura (segno del secolo, vestiario-fonti § 0.1)"""
    zw = fig.m['vita_z']
    pv = fig.VP[maschera(fig, ['pelvis'])]
    cen = (0.0, float(pv[:, 1].mean()))
    bm, grid, th = drappo(fig, zw + alto, zw + 0.002, ['pelvis', 'spine_01', 'spine_02'], sopra, nseg=56, nring=6, centro=cen)
    n = len(grid) - 1
    for k, ring in enumerate(grid):
        t = k / n
        f = gonfio * math.sin(t * math.pi * 0.75) + (0.003 if k == n else 0.0)
        for v in ring:
            d = Vector((v.co.x - cen[0], v.co.y - cen[1], 0))
            if d.length > 1e-6:
                v.co += d.normalized() * f
        if k == n:
            for v in ring:
                v.co.z -= 0.004
    return oggetto(fig, nome, bm, [mat], 'vicini', ossa=['pelvis', 'spine_01', 'spine_02'], solido=0.003)


def cintura(fig, nome, mat, margine, alto=0.012, fibbia=None, z=None):
    z = z if z is not None else fig.m['vita_z']
    bm, grid, th = drappo(fig, z + alto / 2, z - alto / 2, ['pelvis', 'spine_01', 'spine_02'], margine, nseg=48, nring=2)
    ob = oggetto(fig, nome, bm, [mat], 'vicini', ossa=['pelvis', 'spine_01', 'spine_02'], solido=0.002)
    if fibbia is not None:
        # fibbia anulare davanti
        y = max(v.co.y for v in [Vector(p) for p in []]) if False else None
    return ob


def collo_camicia(fig, mat, alto=0.010):
    """orlo della camicia di lino che si vede allo scollo"""
    z = fig.m['collo_z'] - 0.004
    xs = 0.032
    bm = guscio(fig, ['neck_01', 'spine_03'], 0.0035,
                [((0, 0, z + alto), (0, 0, 1)), ((0, 0, z - alto), (0, 0, -1)), ((xs, 0, 0), (1, 0, 0)), ((-xs, 0, 0), (-1, 0, 0))])
    return oggetto(fig, 'camicia_collo', bm, [mat], 'vicini', solido=0.002)


def mantellina(fig, nome, mat, z_basso=None, margine=0.012, svasatura=0.25, pieghe=7, ampiezza=0.004, solido=0.004):
    """mantellina del cappuccio (alle spalle) o collare/ventaglia della cuffia di maglia"""
    m = fig.m
    zt = m['collo_z'] + 0.012
    zb = z_basso if z_basso is not None else m['spalla_z'] - 0.07
    ossa = ['neck_01', 'spine_03', 'spine_02', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r']
    neck = fig.VP[maschera(fig, ['neck_01'])]
    cen = (0.0, float(neck[:, 1].mean()))
    bm, grid, th = drappo(fig, zt, zb, ossa, margine, svasatura, pieghe, ampiezza, nseg=64, nring=10, centro=cen, dz=0.008)
    return oggetto(fig, nome, bm, [mat], 'vicini', ossa=['head', 'neck_01', 'spine_03', 'spine_02', 'clavicle_l', 'clavicle_r'],
                   solido=solido)


def _zona_volto(fig, larg=1.0, alto=1.0):
    """vero se il punto è nell'ovale del volto (da lasciare scoperto)"""
    m = fig.m
    cz = m['occhi_z'] - 0.014
    def f(co):
        if co.y < m['testa_cy'] + 0.006:
            return False
        dx = co.x / (0.034 * larg)
        dz = (co.z - cz) / (0.050 * alto)
        return dx * dx + dz * dz < 1.0
    return f


def cappuccio(fig, mat, becchetto=0.18, alzato=True, solido=0.004, spalle=True, volto=1.0):
    """V16: cappuccio con mantellina alle spalle e becchetto (punta) pendente sul dorso"""
    m = fig.m
    vz = _zona_volto(fig, 1.05 * volto, 1.0 * volto)
    zmin = m['collo_z'] - 0.02
    bm = guscio(fig, ['head', 'neck_01'], 0.016, [((0, 0, zmin), (0, 0, -1))], zona=lambda co: not vz(co), liscia=2)
    ob = oggetto(fig, 'cappuccio', bm, [mat], 'vicini', ossa=['head', 'neck_01'], solido=solido)
    if spalle:
        mantellina(fig, 'cappuccio_mantellina', mat, z_basso=m['spalla_z'] - 0.085, margine=0.012)
    if becchetto:
        y0 = m['testa_dietro'] - 0.010
        z0 = m['testa_top'] - 0.03
        pts, rs = [], []
        for i in range(9):
            t = i / 8
            pts.append((0.0, y0 - 0.025 * math.sin(t * math.pi * 0.7) - 0.01 * t, z0 - becchetto * t))
            rs.append(0.016 * (1 - t) + 0.004)
        bmb = tubo(bmesh.new(), pts, rs, 10)
        oggetto(fig, 'becchetto', bmb, [mat], 'vicini', ossa=['head', 'neck_01', 'spine_03'])
    return ob


def cuffia_lino(fig, mat=None, laccio=True):
    """V18: cuffia di lino aderente che copre capo e orecchie, legata sotto il mento"""
    mat = mat or stoffa('bianco', 'lino')
    m = fig.m
    def zona(co):
        if co.z > m['occhi_z'] + 0.026:
            return True
        return co.y < m['occhio_y'] - 0.028 and co.z > m['mento_z'] + 0.012
    bm = guscio(fig, ['head'], 0.0145, zona=zona, liscia=1)
    ob = oggetto(fig, 'cuffia', bm, [mat], 'head', solido=0.0025)
    if laccio:
        # laccio: dall'orecchio sotto il mento all'altro orecchio
        ex = m['testa_rx']
        yb = m['occhio_y'] - 0.03
        pts = []
        for i in range(13):
            a = math.pi * i / 12
            pts.append((math.cos(a) * (ex * 0.9), yb + math.sin(a) * 0.03 + 0.008, m['occhi_z'] - 0.015 - math.sin(a) * (m['occhi_z'] - m['mento_z'] - 0.004)))
        bmc = tubo(bmesh.new(), pts, 0.0028, 6)
        oggetto(fig, 'cuffia_laccio', bmc, [mat], 'head')
    return ob


def benda_soggolo(fig, mat=None, velo=True):
    """V23/V24: benda di lino attorno al capo, soggolo sotto il mento, velo corto sulla nuca (contadina sposata)"""
    mat = mat or stoffa('lino', 'lino')
    m = fig.m
    vz = _zona_volto(fig, 0.95, 0.82)
    zmin = m['collo_z'] - 0.03
    bm = guscio(fig, ['head', 'neck_01'], 0.016, [((0, 0, zmin), (0, 0, -1))], zona=lambda co: not vz(co), liscia=2)
    ob = oggetto(fig, 'benda', bm, [mat], 'vicini', ossa=['head', 'neck_01'], solido=0.003)
    if velo:
        neck = fig.VP[maschera(fig, ['neck_01'])]
        cen = (0.0, float(neck[:, 1].mean()) - 0.004)
        zt = m['testa_top'] - 0.025
        zb = m['spalla_z'] - 0.06
        ossa = ['head', 'neck_01', 'spine_03', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r']
        bmv, grid, th = drappo(fig, zt, zb, ossa, 0.022, 0.15, 6, 0.004, a0=math.radians(195), a1=math.radians(345),
                               nseg=24, nring=10, centro=cen, dz=0.008)
        oggetto(fig, 'velo', bmv, [mat], 'vicini', ossa=['head', 'neck_01', 'spine_03', 'clavicle_l', 'clavicle_r'], solido=0.0025)
    return ob


def _calotta(rx, ry, h, z0, cy, seg=32, rows=10, tesa=0.0, cadente=0.0, spessa=0.0):
    """calotta ellittica (cupola) con eventuale tesa; in coordinate del mondo"""
    bm = bmesh.new()
    rings = []
    for k in range(rows + 1):
        phi = (math.pi / 2) * 0.93 * k / rows
        r = math.cos(phi); z = z0 + h * math.sin(phi)
        rings.append([bm.verts.new((rx * r * math.cos(TAU * i / seg), cy + ry * r * math.sin(TAU * i / seg), z)) for i in range(seg)])
    top = bm.verts.new((0, cy, z0 + h))
    if tesa:
        brim = [bm.verts.new(((rx + tesa) * math.cos(TAU * i / seg), cy + (ry + tesa) * math.sin(TAU * i / seg), z0 - cadente)) for i in range(seg)]
        rings.insert(0, brim)
    for k in range(len(rings) - 1):
        for i in range(seg):
            i2 = (i + 1) % seg
            bm.faces.new((rings[k][i], rings[k][i2], rings[k + 1][i2], rings[k + 1][i]))
    for i in range(seg):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def cappello_paglia(fig, mat=None, tesa=0.068, sopra=0.016):
    """V19: cappello di paglia a tesa larga (diametro 40-50 cm) e cupola bassa, rigido sulla testa"""
    mat = mat or C.get_mat('paglia')
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    z0 = m['testa_top'] - 0.040
    bm = _calotta(rx, ry, 0.052, z0, m['testa_cy'], 40, 8, tesa=tesa, cadente=0.012)
    ob = oggetto(fig, 'cappello_paglia', bm, [mat], 'head', solido=0.004)
    # nastro/cordone alla base della cupola
    bmn = _calotta(rx + 0.002, ry + 0.002, 0.012, z0 + 0.001, m['testa_cy'], 40, 1)
    bmesh.ops.delete(bmn, geom=[f for f in bmn.faces if len(f.verts) == 3], context='FACES')
    oggetto(fig, 'cappello_nastro', bmn, [stoffa('bruno', 'lana')], 'head', solido=0.002)
    return ob


def cervelliera(fig, mat, sopra=0.008, fascia=None):
    """V47: calotta emisferica di ferro (Ø 20-22 cm)"""
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    h = 0.060
    z0 = m['testa_top'] + sopra * 0.6 - h
    bm = _calotta(rx, ry, h, z0, m['testa_cy'], 40, 10)
    ob = oggetto(fig, 'cervelliera', bm, [mat], 'head', solido=0.0025, suddivisione=1)
    # orlo ribattuto
    bmo = _calotta(rx + 0.0015, ry + 0.0015, 0.008, z0, m['testa_cy'], 40, 1)
    bmesh.ops.delete(bmo, geom=[f for f in bmo.faces if len(f.verts) == 3], context='FACES')
    oggetto(fig, 'cervelliera_orlo', bmo, [mat], 'head', solido=0.002)
    return ob


def cappello_ferro(fig, mat, sopra=0.012, tesa=0.040, fascia_mat=None):
    """V46: cappello di ferro, cupola bassa appena a punta, tesa larga 6-10 cm inclinata in giù (Ø 38-44 cm)"""
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    h = 0.062
    z0 = m['testa_top'] + sopra * 0.5 - h + 0.004
    bm = _calotta(rx, ry, h, z0, m['testa_cy'], 40, 10, tesa=tesa, cadente=0.016)
    for v in bm.verts:     # punta appena accennata
        if v.co.z > z0 + h * 0.6:
            v.co.z += (v.co.z - z0 - h * 0.6) * 0.35
    ob = oggetto(fig, 'cappello_ferro', bm, [mat], 'head', solido=0.0025, suddivisione=1)
    # costola e fascia rivettata alla base della cupola
    bmo = _calotta(rx + 0.002, ry + 0.002, 0.009, z0, m['testa_cy'], 40, 1)
    bmesh.ops.delete(bmo, geom=[f for f in bmo.faces if len(f.verts) == 3], context='FACES')
    oggetto(fig, 'cappello_ferro_fascia', bmo, [fascia_mat or mat], 'head', solido=0.002)
    return ob


def elmo_secchio(fig, mat, sopra=0.016, buio=None, croce_mat=None):
    """V49: elmo a secchio a cima piatta (22-25 cm), due fessure per gli occhi separate da una costola,
    fori di respirazione a destra della bocca; fascia di rinforzo a croce sul davanti"""
    m = fig.m
    buio = buio or piatto('buio', (0.01, 0.009, 0.008), 0.9)
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra + 0.004
    cy = m['testa_cy'] + 0.002
    ztop = m['testa_top'] + sopra * 0.8
    zbot = m['mento_z'] - 0.022
    seg, rows = 64, 36
    bm = bmesh.new()
    rings = []
    for k in range(rows + 1):
        z = zbot + (ztop - zbot) * k / rows
        f = 1.0 + 0.05 * (1 - k / rows)        # appena svasato in basso
        rings.append([bm.verts.new((rx * f * math.cos(TAU * i / seg), cy + ry * f * math.sin(TAU * i / seg), z)) for i in range(seg)])
    for k in range(rows):
        for i in range(seg):
            i2 = (i + 1) % seg
            bm.faces.new((rings[k][i], rings[k][i2], rings[k + 1][i2], rings[k + 1][i]))
    # cima appena bombata
    top = bm.verts.new((0, cy, ztop + 0.006))
    for i in range(seg):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ez = m['occhi_z']
    for f in bm.faces:
        c = f.calc_center_median()
        a = math.degrees(math.atan2(c.y - cy, c.x))
        front = 30 < a < 150
        if front and abs(c.z - ez) < 0.0055 and abs(c.x) > 0.006:
            f.material_index = 1        # fessure
        if 35 < a < 75 and -0.045 < c.z - ez < -0.012:
            # fori a croce sul lato destro di chi indossa (x < 0 -> angolo > 90): qui a destra = angoli 105-145
            pass
        if 35 < a < 75 and -0.048 < c.z - ez < -0.014:
            ii = int((a - 35) / 5.6); jj = int((c.z - ez + 0.048) / 0.0068)
            if (ii + jj) % 2 == 0:
                f.material_index = 1
    ob = oggetto(fig, 'elmo_secchio', bm, [mat, buio], 'head', solido=0.0025)
    # fasce di rinforzo: verticale sul davanti e orizzontale sopra le fessure
    bmr = bmesh.new()
    for k in range(rows + 1):
        pass
    cm = croce_mat or mat
    yfront = cy + ry * 1.0 + 0.0015
    bmv = U.cube(-0.006, yfront - 0.002, zbot + 0.004, 0.006, yfront + 0.0025, ez - 0.006)
    oggetto(fig, 'elmo_costola', bmv, [cm], 'head')
    bmh = _calotta(rx + 0.0022, ry + 0.0022, 0.010, ez + 0.006, cy, 64, 1)
    bmesh.ops.delete(bmh, geom=[f for f in bmh.faces if len(f.verts) == 3], context='FACES')
    oggetto(fig, 'elmo_fascia', bmh, [cm], 'head', solido=0.002)
    return ob


def cuffia_maglia(fig, mat=None, volto=1.0):
    """V39: cuffia di maglia con ventaglia, alzata, con collare che ricade sulle spalle"""
    mat = mat or maglia()
    m = fig.m
    vz = _zona_volto(fig, 1.0 * volto, 0.92 * volto)
    bm = guscio(fig, ['head', 'neck_01'], 0.016, [((0, 0, m['collo_z'] - 0.02), (0, 0, -1))], zona=lambda co: not vz(co), liscia=2)
    oggetto(fig, 'cuffia_maglia', bm, [mat], 'vicini', ossa=['head', 'neck_01'], solido=0.003)
    mantellina(fig, 'cuffia_maglia_collare', mat, z_basso=m['spalla_z'] - 0.06, margine=0.011, svasatura=0.15, pieghe=0, ampiezza=0.0,
               solido=0.003)


def mitra(fig, seta=None, gallone=None, alta=0.080):
    """V35: mitra bassa duecentesca (20-25 cm), cuspidi DAVANTI e DIETRO, titulus e circulus d'oro, due infule"""
    seta = seta or stoffa('bianco', 'seta')
    gallone = gallone or oro()
    m = fig.m
    rx, ry = m['testa_rx'] + 0.012, m['testa_ry'] + 0.012
    cy = m['testa_cy']
    z0 = m['occhi_z'] + 0.030
    nu, nv = 24, 10
    bm = bmesh.new()
    for half in (1, -1):        # davanti (+Y) e dietro
        grid = []
        for j in range(nv + 1):
            v = j / nv
            row = []
            for i in range(nu + 1):
                u = math.pi * i / nu
                x = rx * math.cos(u)
                y = ry * math.sin(u) * half
                hgt = alta * (1 - abs(math.cos(u)) ** 1.15) ** 0.9 + 0.022
                sh = 1 - 0.55 * v ** 1.4          # le due facce si accostano verso la cima
                row.append(bm.verts.new((x * (1 - 0.12 * v), cy + (y) * sh, z0 + hgt * v)))
            grid.append(row)
        for j in range(nv):
            for i in range(nu):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                c = f.calc_center_median()
                if abs(c.x) < 0.012 or c.z < z0 + 0.016:
                    f.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ob = oggetto(fig, 'mitra', bm, [seta, gallone], 'head', solido=0.003)
    # infule: due nastri dietro fino alle scapole
    for sx in (1, -1):
        pts = []
        for i in range(8):
            t = i / 7
            pts.append((sx * 0.022, m['testa_dietro'] - 0.012 - 0.008 * math.sin(t * 2.0), z0 + 0.005 - t * 0.16))
        bmi = bmesh.new()
        prev = None
        for k, p in enumerate(pts):
            a = bmi.verts.new((p[0] - 0.009, p[1], p[2])); b = bmi.verts.new((p[0] + 0.009, p[1], p[2]))
            if prev:
                bmi.faces.new((prev[0], prev[1], b, a))
            prev = (a, b)
        bmesh.ops.recalc_face_normals(bmi, faces=bmi.faces[:])
        for f in bmi.faces:
            f.material_index = 0
        oggetto(fig, 'infula', bmi, [seta, gallone], 'vicini', ossa=['head', 'neck_01', 'spine_03'], solido=0.002)
    return ob


def tonsura(fig):
    """tonsura: si toglie la calotta dei capelli in cima al capo (corona larga 3-4 cm)"""
    hob = None
    for o in fig.coll.objects:
        if o.name.startswith('capelli'):
            hob = o
    if hob is None:
        return
    top = fig.m['testa_top']
    bm = bmesh.new(); bm.from_mesh(hob.data)
    dele = [f for f in bm.faces if all(v.co.z > top - 0.040 for v in f.verts)]
    bmesh.ops.delete(bm, geom=dele, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(hob.data); bm.free()


def togli_capelli(fig, solo_sopra=None):
    for o in list(fig.coll.objects):
        if o.name.startswith('capelli'):
            if solo_sopra is None:
                bpy.data.objects.remove(o)
            else:
                bm = bmesh.new(); bm.from_mesh(o.data)
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z > solo_sopra for v in f.verts)], context='FACES')
                bm.to_mesh(o.data); bm.free()


def calzari(fig, mat, alti=False, suola=True, sandalo=False):
    """scarpe di cuoio chiuse (inviluppo del piede, niente dita), bassa alla caviglia o alta; suola scura cucita"""
    m = fig.m
    for s in ('l', 'r'):
        ids = maschera(fig, ['foot_' + s, 'ball_' + s] + (['calf_' + s] if alti else []))
        P = fig.VP[ids]
        if alti:
            P = P[P[:, 2] < m['caviglia_z'] + 0.040]
        cen = P.mean(0)
        P = cen + (P - cen) * np.array([1.08, 1.05, 1.04])
        P[:, 2] = np.maximum(P[:, 2], P[:, 2].min())
        bm = bmesh.new()
        vs = [bm.verts.new(tuple(p)) for p in P]
        bmesh.ops.convex_hull(bm, input=vs)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        zb = min(v.co.z for v in bm.verts)
        if sandalo:
            # sandalo: tieni solo la suola e due strisce
            zcut = zb + 0.008
            dele = [f for f in bm.faces if f.calc_center_median().z > zcut and not (abs(f.calc_center_median().y - (cen[1] + 0.01)) < 0.008 or abs(f.calc_center_median().y - (cen[1] - 0.025)) < 0.007)]
            bmesh.ops.delete(bm, geom=dele, context='FACES')
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        # niente fondo: si alza la suola
        ob = oggetto(fig, 'calzare_' + s, bm, [mat], 'vicini', ossa=['foot_' + s, 'ball_' + s, 'calf_' + s], solido=0.0 if not sandalo else 0.002)
        for p in ob.data.polygons:
            p.use_smooth = True
        if suola:
            bms = bmesh.new()
            Q = P[P[:, 2] < zb + 0.02]
            vs = [bms.verts.new((q[0], q[1], zb - 0.0045)) for q in Q] + [bms.verts.new((q[0], q[1], zb + 0.001)) for q in Q]
            bmesh.ops.convex_hull(bms, input=vs)
            bmesh.ops.delete(bms, geom=[v for v in bms.verts if not v.link_faces], context='VERTS')
            oggetto(fig, 'suola_' + s, bms, [cuoio('cuoio_scuro')], 'vicini', ossa=['foot_' + s, 'ball_' + s], liscio=False)


def grembiule(fig, nome, mat, dal_petto=False, lungo='ginocchio', largo=0.75, margine=0.020, solido=0.003):
    """V26/V27: grembiule legato in vita (o dal petto, il maestro col cuoio): pannello davanti"""
    m = fig.m
    zo = {'ginocchio': m['ginocchio_z'] - 0.01, 'polpaccio': (m['ginocchio_z'] + m['caviglia_z']) / 2 + 0.02,
          'meta_coscia': (m['vita_z'] + m['ginocchio_z']) / 2}.get(lungo, lungo)
    zt = m['spine3_z'] + 0.01 if dal_petto else m['vita_z'] + 0.004
    half = largo * math.pi / 2 * 0.62
    ossa = ['pelvis', 'spine_01', 'spine_02', 'spine_03'] + GAMBE
    bm, grid, th = drappo(fig, zt, zo, ossa, margine, 0.06, 0, 0.0, a0=math.pi / 2 - half, a1=math.pi / 2 + half,
                          nseg=20, nring=14)
    # il pannello è piatto davanti: si appiattisce la curvatura
    for ring in grid:
        for v in ring:
            ymax = max(vv.co.y for vv in ring)
            v.co.y = v.co.y + (ymax - v.co.y) * 0.25
    ob = oggetto(fig, nome, bm, [mat], 'gonna', solido=solido, gamba=0.6)
    # lacci in vita
    cintura(fig, nome + '_laccio', mat if not dal_petto else cuoio('cuoio_bruno'), margine + 0.002, alto=0.006)
    if dal_petto:
        # pettorina con laccio al collo
        neck = fig.VP[maschera(fig, ['neck_01'])]
        pts = [(-0.03, 0.0, 0), (0.0, 0, 0)]
    return ob


def corda(fig, mat, margine, capo=0.22, z=None):
    """V31: cordone di canapa in vita con il capo pendente a destra fino al ginocchio, tre nodi"""
    m = fig.m
    z = z if z is not None else m['vita_z']
    S = _Supporti(fig, ['pelvis', 'spine_01', 'spine_02'], (0.0, float(fig.VP[maschera(fig, ['pelvis'])][:, 1].mean())))
    th = np.linspace(0, TAU, 49)
    h = S.h(z, th) + margine
    c = S.c
    pts = [(c[0] + h[i] * math.cos(th[i]), c[1] + h[i] * math.sin(th[i]), z) for i in range(49)]
    bm = tubo(bmesh.new(), pts, 0.0055, 8)
    oggetto(fig, 'corda', bm, [mat], 'vicini', ossa=['pelvis', 'spine_01', 'spine_02'])
    # capo pendente sul fianco destro davanti (x < 0)
    a = math.radians(65)
    hh = S.h(z, np.array([a]))[0] + margine
    x0, y0 = c[0] + hh * math.cos(a), c[1] + hh * math.sin(a)
    pend = []
    for i in range(10):
        t = i / 9
        pend.append((x0 - 0.006 * t, y0 + 0.012 + 0.004 * math.sin(t * 3), z - 0.004 - capo * t))
    rr = [0.0055 + (0.004 if i in (3, 5, 7) else 0.0) for i in range(10)]
    bmp = tubo(bmesh.new(), pend, rr, 8)
    oggetto(fig, 'corda_capo', bmp, [mat], 'gonna', gamba=0.7)


def manica_larga(fig, side, mat, r_spalla=0.034, r_bocca=0.060, fino='polso', cade=0.03, solido=0.003, nseg=28):
    """maniche larghe (tonaca francescana, guarnacca): tronco di cono lungo il braccio in posa, la bocca cade in basso"""
    pb = fig.arm.pose.bones
    sh = Vector(pb['upperarm_' + side].head)
    el = Vector(pb['lowerarm_' + side].head)
    wr = Vector(pb['hand_' + side].head)
    end = wr if fino == 'polso' else el + (wr - el) * 0.15
    ax_pts = [sh + (el - sh) * t for t in (0.0, 0.33, 0.66)] + [el + (end - el) * t for t in (0.0, 0.5, 1.0)]
    n = len(ax_pts)
    rs = [r_spalla + (r_bocca - r_spalla) * (i / (n - 1)) ** 1.6 for i in range(n)]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(ax_pts):
        d = (ax_pts[min(i + 1, n - 1)] - ax_pts[max(i - 1, 0)]).normalized()
        a1 = d.cross(Vector((0, 1, 0))).normalized()
        a2 = d.cross(a1).normalized()
        ring = []
        for k in range(nseg):
            t = TAU * k / nseg
            off = a1 * math.cos(t) + a2 * math.sin(t)
            q = p + off * rs[i]
            # la stoffa cade: la parte bassa della manica pende
            low = max(0.0, -off.dot(Vector((0, 0, 1)))) if False else 0.0
            ring.append(bm.verts.new(q))
        rings.append(ring)
    for i in range(n - 1):
        for k in range(nseg):
            k2 = (k + 1) % nseg
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # pendenza della bocca: i vertici dalla parte del corpo-avanti più bassi (taglio obliquo)
    for k, v in enumerate(rings[-1]):
        v.co.z -= cade * (0.5 + 0.5 * math.cos(TAU * k / nseg))
    return oggetto(fig, 'manica_' + side, bm, [mat], 'vicini', ossa=['upperarm_' + side, 'lowerarm_' + side, 'clavicle_' + side, 'spine_03'],
                   solido=solido)


def lama_dritta(bm, base, d, larg, lung, spess):
    return bm


# ----------------------------------------------------------------------------- armi e oggetti
def _presa(fig, side):
    """centro del pugno chiuso (in posa): media delle articolazioni delle dita lunghe, dove passa l'asta"""
    pb = fig.arm.pose.bones
    pts = []
    for f in ('index', 'middle', 'ring'):
        for k in ('01', '02', '03'):
            n = '%s_%s_%s' % (f, k, side)
            if n in pb:
                pts.append(Vector(pb[n].head))
        n = '%s_03_%s' % (f, side)
        if n in pb:
            pts.append(Vector(pb[n].tail))
    if not pts:
        P = fig.VP[maschera(fig, ['hand_' + side])]
        return Vector(P.mean(0))
    return sum(pts, Vector()) / len(pts)


def asta(fig, side, mat_legno, lung, sotto, punta=None, r=0.0065, punta_mat=None, inclin=(0.0, 0.0), nome='asta'):
    """asta verticale stretta nel pugno (lancia, zappa, pastorale): da 'sotto' (quota sotto la mano) a lung"""
    g = _presa(fig, side)
    d = Vector((math.sin(math.radians(inclin[0])), math.sin(math.radians(inclin[1])), 1.0)).normalized()
    p0 = g - d * sotto
    p1 = p0 + d * lung
    bm = tubo(bmesh.new(), [p0, p1], r, 10)
    ob = oggetto(fig, nome, bm, [mat_legno], 'hand_' + side, liscio=True)
    return ob, p0, p1, d


def lancia(fig, side='r', lung=1.25):
    """lancia del fante (2,5-3 m), ferro a foglia"""
    ob, p0, p1, d = asta(fig, side, U.M_wood(), lung, 0.42, nome='lancia_asta')
    # ferro a foglia
    bm = bmesh.new()
    L = 0.10
    pts, rs = [], []
    for i in range(9):
        t = i / 8
        pts.append(p1 + d * (L * t - 0.02))
        rs.append(0.0075 if t < 0.2 else 0.0001 + 0.016 * math.sin(min(1.0, (t - 0.2) / 0.8) * math.pi) ** 0.8 * (1 - (t - 0.2) / 0.8) ** 0.3)
    bm = tubo(bm, pts, rs, 4)
    for v in bm.verts:     # foglia piatta
        rel = v.co - p1
        v.co.y = p1.y + rel.y * 0.25
    oggetto(fig, 'lancia_ferro', bm, [ferro('lucido')], 'hand_' + side)


def zappa(fig, side='r'):
    ob, p0, p1, d = asta(fig, side, U.M_wood(), 0.58, 0.40, r=0.0075, nome='zappa_manico')
    # lama trapezoidale in basso, verso avanti
    bm = U.cube(-0.025, 0.0, -0.002, 0.025, 0.06, 0.004)
    for v in bm.verts:
        if v.co.y > 0.03:
            v.co.x *= 0.7
    _xf(bm, T_(p0 + Vector((0, 0.002, 0.012))) @ Euler((math.radians(-20), 0, 0)).to_matrix().to_4x4())
    oggetto(fig, 'zappa_lama', bm, [ferro('brunito')], 'hand_' + side, liscio=False)


def pastorale(fig, side='l'):
    """pastorale: asta 1,7-1,9 m, riccio (voluta) di rame dorato con nodo sotto"""
    ob, p0, p1, d = asta(fig, side, U.M_wood(), 0.80, 0.0, r=0.006, nome='pastorale_asta')
    g = _presa(fig, side)
    base = Vector((g.x, g.y, 0.0))
    top = base + Vector((0, 0, 0.82))
    # rifai l'asta da terra
    bpy.data.objects.remove(ob)
    fig.vesti.remove(ob)
    bm = tubo(bmesh.new(), [base, top], 0.0062, 10)
    oggetto(fig, 'pastorale_asta', bm, [U.M_wood()], 'hand_' + side)
    pts = [top + Vector((0, 0, -0.01))]
    R = 0.040
    c = top + Vector((0, 0.0, 0.0))
    for i in range(1, 40):
        t = i / 39
        ang = t * 1.55 * TAU
        r = R * (1 - 0.55 * t)
        pts.append(top + Vector((0, R - math.cos(ang) * r, math.sin(ang) * r + 0.03 * min(1, t * 3))))
    bmr = tubo(bmesh.new(), pts, [0.0058 * (1 - 0.4 * i / 39) for i in range(len(pts))], 8)
    oggetto(fig, 'pastorale_riccio', bmr, [oro()], 'hand_' + side)
    bmk = U.sphere(0.013, 1, 1, 0.8, tuple(top - Vector((0, 0, 0.03))), 2)
    oggetto(fig, 'pastorale_nodo', bmk, [oro()], 'hand_' + side)


def squadra(fig, side='r'):
    """squadra di ferro del maestro (bracci 50 e 35 cm), tenuta nel pugno con il braccio lungo verso il basso"""
    g = _presa(fig, side)
    a, b, w, s = 0.15, 0.10, 0.012, 0.003
    bm = U.merge(U.cube(-w / 2, -s / 2, -a, w / 2, s / 2, 0.0), U.cube(-w / 2, -s / 2, -a, w / 2 + b, s / 2, -a + w))
    sx = -1 if side == 'r' else 1
    M = T_(g + Vector((0, 0.004, 0.035))) @ Euler((0, 0, math.radians(90 if side == 'r' else -90))).to_matrix().to_4x4()
    _xf(bm, M)
    oggetto(fig, 'squadra', bm, [ferro('brunito')], 'hand_' + side, liscio=False)


def bastone_comando(fig, side='r', lung=0.42):
    g = _presa(fig, side)
    d = Vector((0, 0.18, 1.0)).normalized()
    p0 = g - d * 0.12
    p1 = p0 + d * lung
    bm = tubo(bmesh.new(), [p0, p1], 0.0065, 10)
    oggetto(fig, 'bastone', bm, [piatto('legno_scuro', (0.10, 0.05, 0.025), 0.4)], 'hand_' + side)
    for p in (p0, p1):
        bmk = U.sphere(0.0105, 1, 1, 1, tuple(p), 2)
        oggetto(fig, 'bastone_puntale', bmk, [oro()], 'hand_' + side)


def balestra(fig, side='r', d=None, asse=None):
    """balestra a staffa (teniere 75 cm, arco 75 cm), tenuta per il teniere con la staffa in basso;
    d = direzione del teniere dalla mano verso la staffa, asse = direzione dei flettenti dell'arco (gioco, 30/11)"""
    g = _presa(fig, side)
    L = 0.37
    d = (d or Vector((0, -0.42, 1.0))).normalized()    # predefinita: in spalla, teniere verso l'alto e indietro
    top = g - d * 0.09
    bot = top + d * L
    side_ax = (asse or Vector((1, 0, 0))).normalized()
    bm = bmesh.new()
    # teniere: trave squadrata
    n2 = d.cross(side_ax).normalized()
    def trave(a, b, w, h):
        bb = bmesh.new()
        ax = (b - a)
        q = [a + side_ax * sx * w + n2 * sy * h for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        q2 = [p + ax for p in q]
        v1 = [bb.verts.new(p) for p in q]; v2 = [bb.verts.new(p) for p in q2]
        for i in range(4):
            j = (i + 1) % 4
            bb.faces.new((v1[i], v1[j], v2[j], v2[i]))
        bb.faces.new(v1[::-1]); bb.faces.new(v2)
        bmesh.ops.recalc_face_normals(bb, faces=bb.faces[:])
        return bb
    oggetto(fig, 'balestra_teniere', trave(top, bot, 0.009, 0.013), [U.M_wood()], 'hand_' + side, liscio=False)
    # arco: curvo, perpendicolare al teniere vicino alla punta bassa
    pc = top + d * (L - 0.04)
    pts = []
    for i in range(13):
        t = -1 + 2 * i / 12
        pts.append(pc + side_ax * (t * 0.185) - d * (0.045 * (1 - t * t)) * -1 + n2 * 0.0)
    oggetto(fig, 'balestra_arco', tubo(bmesh.new(), pts, [0.0075 - 0.003 * abs(-1 + 2 * i / 12) for i in range(13)], 8),
            [piatto('corno_arco', (0.20, 0.13, 0.07), 0.45)], 'hand_' + side)
    # corda
    oggetto(fig, 'balestra_corda', tubo(bmesh.new(), [pts[0], top + d * (L * 0.45), pts[-1]], 0.0013, 5),
            [piatto('corda_canapa', (0.55, 0.48, 0.36), 0.9)], 'hand_' + side)
    # staffa di ferro in punta
    sp = []
    for i in range(11):
        a = math.pi * i / 10
        sp.append(bot + side_ax * (math.cos(a) * 0.028) + d * (math.sin(a) * 0.045))
    oggetto(fig, 'balestra_staffa', tubo(bmesh.new(), sp, 0.0035, 6), [ferro('brunito')], 'hand_' + side)


def turcasso(fig, lato='r', margine=0.03):
    """turcasso di cuoio alla cintura (destra) con 20-30 verrettoni"""
    m = fig.m
    sx = 1 if lato == 'r' else -1
    S = _Supporti(fig, ['pelvis', 'spine_01', 'thigh_l', 'thigh_r'], (0.0, float(fig.VP[maschera(fig, ['pelvis'])][:, 1].mean())))
    a = math.radians(0 if lato == 'r' else 180) + math.radians(15 * sx)
    h = S.h(m['vita_z'] - 0.06, np.array([a]))[0] + margine
    c = Vector((S.c[0] + h * math.cos(a), S.c[1] + h * math.sin(a), m['vita_z'] - 0.02))
    bm = U.cube(-0.022, -0.016, -0.17, 0.022, 0.016, 0.0)
    _xf(bm, T_(c) @ Euler((math.radians(12), 0, 0)).to_matrix().to_4x4())
    oggetto(fig, 'turcasso', bm, [cuoio('cuoio_bruno')], 'pelvis', liscio=False)
    # code dei verrettoni (penne)
    for i in range(6):
        ox = -0.012 + 0.008 * (i % 3); oy = -0.006 + 0.012 * (i // 3)
        p0 = c + Vector((ox, oy, -0.01)); p1 = c + Vector((ox, oy + 0.004, 0.035))
        oggetto(fig, 'verrettone', tubo(bmesh.new(), [p0, p1], 0.0028, 4), [piatto('penna', (0.55, 0.50, 0.42), 0.8)], 'pelvis')


def borsa(fig, margine, lato='l', mat=None):
    """scarsella di cuoio appesa alla cintura"""
    m = fig.m
    S = _Supporti(fig, ['pelvis', 'spine_01'], (0.0, float(fig.VP[maschera(fig, ['pelvis'])][:, 1].mean())))
    a = math.radians(120 if lato == 'l' else 60)
    h = S.h(m['vita_z'], np.array([a]))[0] + margine
    c = Vector((S.c[0] + h * math.cos(a), S.c[1] + h * math.sin(a), m['vita_z'] - 0.008))
    bm = U.cube(-0.022, -0.008, -0.055, 0.022, 0.008, 0.0)
    for v in bm.verts:
        if v.co.z < -0.04:
            v.co.x *= 0.8
    _xf(bm, T_(c) @ Euler((0, 0, a - math.pi / 2)).to_matrix().to_4x4())
    oggetto(fig, 'scarsella', bm, [mat or cuoio('cuoio_bruno')], 'pelvis', liscio=False)


def spada_fodero(fig, margine=0.03):
    """spada d'arme nel fodero al cinturone basso, sul fianco sinistro, obliqua all'indietro"""
    m = fig.m
    hip = Vector((0.0, 0.0, 0.0))
    S = _Supporti(fig, ['pelvis', 'thigh_l', 'thigh_r'], (0.0, float(fig.VP[maschera(fig, ['pelvis'])][:, 1].mean())))
    a = math.radians(190)       # fianco sinistro (-X), appena dietro
    z = m['vita_z'] - 0.045
    h = S.h(z, np.array([a]))[0] + margine
    c = Vector((S.c[0] + h * math.cos(a), S.c[1] + h * math.sin(a), z))
    d = Vector((-0.05, -0.55, -1.0)).normalized()    # punta verso il basso e indietro
    L = 0.40
    bm = tubo(bmesh.new(), [c, c + d * L], [0.010, 0.006], 6)
    for v in bm.verts:
        v.co.x = c.x + (v.co.x - c.x) * 0.45
    oggetto(fig, 'fodero', bm, [cuoio('cuoio_scuro')], 'pelvis')
    # elsa: impugnatura, guardia diritta, pomo a disco
    hd = -d
    g0 = c + hd * 0.004
    oggetto(fig, 'impugnatura', tubo(bmesh.new(), [g0, g0 + hd * 0.05], 0.0055, 8), [cuoio('cuoio_bruno')], 'pelvis')
    gd = Vector((0, 1, 0)).cross(hd).normalized()
    gd = Vector((1, 0, 0)) - hd * hd.x
    gd = hd.cross(Vector((1, 0, 0))).normalized()
    oggetto(fig, 'guardia', tubo(bmesh.new(), [g0 - gd * 0.045, g0 + gd * 0.045], 0.0042, 6), [ferro('lucido')], 'pelvis')
    oggetto(fig, 'pomo', U.sphere(0.0105, 1.0, 1.0, 1.0, tuple(g0 + hd * 0.058), 2), [ferro('lucido')], 'pelvis')


def scudo(fig, side='l', alto=0.40, largo=0.31, campo=None, orlo_mat=None):
    """V52: scudo triangolare (a mandorla corta) 80 x 62 cm, curvo, appeso all'avambraccio sinistro; giglio rosso
    in campo bianco (Firenze guelfa), orlo di cuoio"""
    campo = campo or immagine('giglio', 'giglio.png', 0.6)
    pb = fig.arm.pose.bones
    el = Vector(pb['lowerarm_' + side].head); wr = Vector(pb['hand_' + side].head)
    sx = -1 if side == 'l' else 1
    # contorno: lati appena curvi
    prof = []
    for i in range(13):
        t = i / 12
        prof.append((-largo / 2 + largo * t, alto * 0.42))
    for i in range(1, 17):
        t = i / 16
        x = largo / 2 * (1 - t) ** 0.85
        prof.append((x, alto * 0.42 - alto * t))
    for i in range(1, 16):
        t = i / 16
        x = -largo / 2 * t ** 1.18
        prof.append((x, -alto * 0.58 + alto * t))
    curv = 0.05
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    vs = [bm.verts.new((x, curv * (x / (largo / 2)) ** 2, z)) for x, z in prof]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=False)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for v in bm.verts:
        v.co.y = curv * (v.co.x / (largo / 2)) ** 2
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (0.5 + lp.vert.co.x / largo * 0.98, 0.5 + (lp.vert.co.z + alto * 0.08) / alto * 0.98)
    # orientamento: piatto parallelo all'avambraccio, faccia verso l'esterno (+X a sinistra) e appena avanti
    fd = (wr - el).normalized()
    out = Vector((sx, 0.35, 0)).normalized()
    up = -fd
    xax = (-out).cross(up).normalized()
    out = -(up.cross(xax)).normalized()
    # assi locali: x (larghezza) = xax, y (spessore, verso l'esterno = -y locale) , z = up
    Mr = Matrix(((xax.x, -out.x, up.x), (xax.y, -out.y, up.y), (xax.z, -out.z, up.z))).to_4x4()
    cen = el + (wr - el) * 0.45 + out * 0.06
    _xf(bm, T_(cen) @ Mr)
    ob = oggetto(fig, 'scudo', bm, [campo], 'lowerarm_' + side, solido=0.010)
    ob.modifiers['sp'].use_rim = True
    # orlo di cuoio
    ring = [T_(cen) @ Mr @ Vector((x, curv * (x / (largo / 2)) ** 2 - 0.004, z)) for x, z in prof]
    ring.append(ring[0])
    oggetto(fig, 'scudo_orlo', tubo(bmesh.new(), ring, 0.0055, 6), [orlo_mat or cuoio('cuoio_scuro')], 'lowerarm_' + side)
    # guiggia: cinghia dalla spalla destra... (semplificata: cinghia corta verso la spalla sinistra)
    return ob


# ============================================================================ addendum 1: corte, musici, pittore, ingegnere
def ermellino():
    """fodera di ermellino: bianco con codette nere (solo re e regina)"""
    def mk():
        b = C.MB('v_ermellino')
        co = b.coord('Object')
        vo = b.voronoi(co, 55.0, 'F1')
        spot = b.math('LESS_THAN', vo.outputs['Distance'], 0.10)
        nz = b.noise(co, 900.0, 2, 0.6)
        base = b.ramp(nz.outputs['Fac'], [(0.3, (0.78, 0.77, 0.74)), (0.7, (0.92, 0.91, 0.88))])
        col = b.mixc(spot, base, (0.015, 0.013, 0.012))
        m = b.finish(col, 0.95, b.bump(nz.outputs['Fac'], 0.4, 0.003), 0.25, ground_dirt=False)
        m['wb'] = (0.85, 0.85, 0.82)
        return m
    return _mat('ermellino', mk)


def manto(fig, nome, mat, fodera, z_basso=0.022, gap0=28.0, gap1=60.0, margine=0.016, pieghe=11, ampiezza=0.012,
          spessore=0.005, fermaglio=True):
    """V14 / V64: mantello o manto regio dalle spalle (a terra o più corto), aperto davanti con l'apertura che si
    allarga verso il basso; la fodera (vaio, ermellino, agnello) si vede all'apertura e all'orlo"""
    m = fig.m
    zt = m['collo_z'] + 0.006
    ossa = TORSO + BRACCIA + ['hand_l', 'hand_r', 'neck_01'] + GAMBE
    neck = fig.VP[maschera(fig, ['neck_01'])]
    cen = (0.0, float(neck[:, 1].mean()) - 0.012)
    g0, g1 = math.radians(gap0), math.radians(gap1)
    bm, grid, th = drappo(fig, zt, z_basso, ossa, margine, 0.05, pieghe, ampiezza, a0=math.pi / 2 + g0, a1=math.pi / 2 - g0 + TAU,
                          nseg=80, nring=24, centro=cen, dz=0.012, curva=1.25)
    n = len(grid) - 1
    mid = math.pi / 2 + math.pi
    for k, ring in enumerate(grid):
        t = k / n
        g = g0 + (g1 - g0) * t ** 0.8
        span0, span = math.pi - g0, math.pi - g
        for v in ring:
            a = math.atan2(v.co.y - cen[1], v.co.x - cen[0])
            rel = ((a - mid + math.pi) % TAU) - math.pi
            a2 = mid + rel * span / span0
            r = math.hypot(v.co.x - cen[0], v.co.y - cen[1])
            v.co.x = cen[0] + r * math.cos(a2); v.co.y = cen[1] + r * math.sin(a2)
    ob = oggetto(fig, nome, bm, [mat, fodera], 'vicini', ossa=TORSO + ['neck_01'],
                 solido=spessore, fodera=True)
    if fermaglio:
        oggetto(fig, nome + '_fermaglio', U.sphere(0.009, 1, 0.5, 1, (0.0, float(neck[:, 1].max()) + 0.022, zt - 0.03), 2), [oro()], 'spine_03')
    return ob


def _fascia(rx, ry, cy, z0, h, seg=48):
    bm = bmesh.new()
    r0 = [bm.verts.new((rx * math.cos(TAU * i / seg), cy + ry * math.sin(TAU * i / seg), z0)) for i in range(seg)]
    r1 = [bm.verts.new((rx * math.cos(TAU * i / seg), cy + ry * math.sin(TAU * i / seg), z0 + h)) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def corona(fig, sopra=0.012, alta=0.022, fioroni=8, mat=None):
    """V62: corona a cerchio d'oro con fioroni (gigli stilizzati); sopra = gioco sulla testa (più largo sulla benda)"""
    mat = mat or oro()
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    cy = m['testa_cy']
    z0 = m['occhi_z'] + 0.034
    bm = _fascia(rx, ry, cy, z0, alta)
    ob = oggetto(fig, 'corona', bm, [mat], 'head', solido=0.003)
    for i in range(fioroni):
        a = TAU * i / fioroni + math.pi / 2
        x, y = rx * math.cos(a) * 1.01, cy + ry * math.sin(a) * 1.01
        p0 = Vector((x, y, z0 + alta))
        oggetto(fig, 'fiorone', tubo(bmesh.new(), [p0, p0 + Vector((0, 0, 0.018)), p0 + Vector((0, 0, 0.030))], [0.007, 0.006, 0.0005], 6),
                [mat], 'head')
        oggetto(fig, 'fiorone_p', U.sphere(0.0045, 1, 1, 1, tuple(p0 + Vector((0, 0, 0.012))), 1), [mat], 'head')
    return ob


def cerchio(fig, sopra=0.012, mat=None):
    """V63: cerchio d'oro sottile senza fioroni (principi)"""
    mat = mat or oro()
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    bm = _fascia(rx, ry, m['testa_cy'], m['occhi_z'] + 0.036, 0.010)
    return oggetto(fig, 'cerchio', bm, [mat], 'head', solido=0.0025)


def scettro(fig, side='r', lung=0.24):
    """V65: scettro corto d'oro con il giglio in cima, stretto nel pugno"""
    g = _presa(fig, side)
    p0 = g - Vector((0, 0, 0.05)); p1 = p0 + Vector((0, 0.02, lung))
    oggetto(fig, 'scettro', tubo(bmesh.new(), [p0, p1], 0.0055, 8), [oro()], 'hand_' + side)
    oggetto(fig, 'scettro_pomo', U.sphere(0.012, 1, 1, 1, tuple(p1), 2), [oro()], 'hand_' + side)
    for dx in (-1, 0, 1):
        q = p1 + Vector((dx * 0.010, 0, 0.008))
        oggetto(fig, 'scettro_giglio', tubo(bmesh.new(), [q, q + Vector((dx * 0.008, 0, 0.022 if dx == 0 else 0.014))], [0.004, 0.0005], 6),
                [oro()], 'hand_' + side)


def cappello_feltro(fig, mat, sopra=0.016, tesa=0.024):
    """V20: cappello di feltro a tesa (8-12 cm), cupola tonda"""
    m = fig.m
    rx, ry = m['testa_rx'] + sopra, m['testa_ry'] + sopra
    z0 = m['testa_top'] - 0.036
    bm = _calotta(rx, ry, 0.058, z0, m['testa_cy'], 40, 9, tesa=tesa, cadente=0.006)
    return oggetto(fig, 'cappello_feltro', bm, [mat], 'head', solido=0.003)


def viella(fig, side='l', arco_side='r'):
    """V69: viella (fidula) di 60 cm tenuta per il manico nel pugno sinistro, archetto curvo nel destro"""
    g = _presa(fig, side)
    legno = piatto('legno_viella', (0.30, 0.15, 0.06), 0.45)
    cen = g + Vector((0, 0.015, -0.155))
    bm = U.sphere(1.0, 0.058, 0.020, 0.105, (0, 0, 0), 3)
    for v in bm.verts:           # vita a otto
        k = 1.0 - 0.18 * math.exp(-((v.co.z) / 0.03) ** 2)
        v.co.x *= k
        v.co += cen
    oggetto(fig, 'viella_cassa', bm, [legno], 'hand_' + side)
    oggetto(fig, 'viella_manico', tubo(bmesh.new(), [cen + Vector((0, 0, 0.09)), g + Vector((0, 0, 0.07))], [0.011, 0.009], 6),
            [piatto('legno_scuro_v', (0.12, 0.06, 0.03), 0.5)], 'hand_' + side)
    for dx in (-0.012, -0.004, 0.004, 0.012):
        oggetto(fig, 'viella_corda', tubo(bmesh.new(), [cen + Vector((dx * 0.6, 0.021, -0.07)), g + Vector((dx * 0.3, 0.012, 0.06))], 0.0007, 4),
                [piatto('corda_budello', (0.75, 0.68, 0.52), 0.6)], 'hand_' + side)
    h = _presa(fig, arco_side)
    pts = [h + Vector((0, 0.005 + 0.02 * math.sin(math.pi * t), -0.03 + 0.24 * t)) for t in [i / 8 for i in range(9)]]
    oggetto(fig, 'archetto', tubo(bmesh.new(), pts, 0.0028, 5), [legno], 'hand_' + arco_side)


def pennello(fig, side='r'):
    """V71: pennello del pittore stretto nel pugno"""
    g = _presa(fig, side)
    d = Vector((0, 0.35, 1.0)).normalized()
    p0 = g - d * 0.03; p1 = g + d * 0.07
    oggetto(fig, 'pennello', tubo(bmesh.new(), [p0, p1], 0.0028, 6), [U.M_wood()], 'hand_' + side)
    oggetto(fig, 'pennello_punta', tubo(bmesh.new(), [p1, p1 + d * 0.018], [0.0035, 0.0006], 6),
            [piatto('colore_azzurrite', (0.05, 0.12, 0.40), 0.6)], 'hand_' + side)


def tavola_dipinta(fig, side='l'):
    """V71/V68: tavola di legno preparata a gesso, fondo d'oro, tenuta per il bordo"""
    g = _presa(fig, side)
    sx = -1 if side == 'l' else 1
    w, h, t = 0.15, 0.21, 0.010
    bm = U.cube(-t / 2, -w / 2, -h, t / 2, w / 2, 0.0)
    _xf(bm, T_(g + Vector((sx * 0.012, 0.0, 0.03))))
    oggetto(fig, 'tavola', bm, [piatto('tavola_oro', (0.75, 0.52, 0.18), 0.35, 1.0)], 'hand_' + side, liscio=False)
    bm2 = U.cube(-t / 2 - 0.0012, -w / 2 + 0.02, -h + 0.03, -t / 2, w / 2 - 0.02, -0.035)
    _xf(bm2, T_(g + Vector((sx * 0.012, 0.0, 0.03))) @ Matrix.Scale(-1 if side == 'r' else 1, 4, Vector((1, 0, 0))))
    oggetto(fig, 'tavola_figura', bm2, [piatto('tavola_figura', (0.35, 0.10, 0.08), 0.7)], 'hand_' + side, liscio=False)


def compasso(fig, side='r', lung=0.30):
    """V66: compasso grande (aste di legno 60 cm, cerniera e punte di ferro), punte verso terra"""
    g = _presa(fig, side)
    top = g + Vector((0, 0, 0.03))
    for sx in (-1, 1):
        d = Vector((0.0, sx * 0.13, -1.0)).normalized()
        p1 = top + d * lung
        oggetto(fig, 'compasso_asta', tubo(bmesh.new(), [top, p1 - d * 0.03], [0.0065, 0.0045], 6), [U.M_wood()], 'hand_' + side)
        oggetto(fig, 'compasso_punta', tubo(bmesh.new(), [p1 - d * 0.03, p1], [0.004, 0.0005], 6), [ferro('brunito')], 'hand_' + side)
    oggetto(fig, 'compasso_cerniera', U.sphere(0.010, 1, 1, 1, tuple(top), 2), [ferro('brunito')], 'hand_' + side)


def corda_nodi(fig, margine=0.03, lato='l'):
    """V67: corda a nodi arrotolata, appesa alla cintura sul fianco"""
    m = fig.m
    S = _Supporti(fig, ['pelvis', 'spine_01', 'thigh_l', 'thigh_r'], (0.0, float(fig.VP[maschera(fig, ['pelvis'])][:, 1].mean())))
    a = math.radians(180 if lato == 'l' else 0)
    h = S.h(m['vita_z'] - 0.05, np.array([a]))[0] + margine
    c = Vector((S.c[0] + h * math.cos(a), S.c[1] + h * math.sin(a), m['vita_z'] - 0.05))
    for k in range(3):
        pts = []
        r = 0.035 - k * 0.004
        for i in range(25):
            t = TAU * i / 24
            pts.append(c + Vector((math.cos(a) * 0.004 * k, r * math.cos(t), r * math.sin(t) - 0.005 * k)))
        oggetto(fig, 'corda_nodi', tubo(bmesh.new(), pts, 0.0045, 6), [piatto('canapa', (0.52, 0.42, 0.28), 0.9)], 'pelvis')
    for i in range(5):
        t = TAU * i / 5
        q = c + Vector((0, 0.035 * math.cos(t), 0.035 * math.sin(t)))
        oggetto(fig, 'nodo', U.sphere(0.0075, 1, 1, 1, tuple(q), 1), [piatto('canapa', (0.52, 0.42, 0.28), 0.9)], 'pelvis')
