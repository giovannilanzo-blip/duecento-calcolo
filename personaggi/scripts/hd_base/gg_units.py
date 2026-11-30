# -*- coding: utf-8 -*-
"""
Unità e animali (fase 2): figure articolate con "rig" semplice fatto da script.
Ogni parte del corpo è un oggetto la cui geometria sta nel sistema del proprio giunto; a ogni fotogramma
si calcola la cinematica diretta (matrici mathutils) e si assegna matrix_world.  Le pose sono fotogrammi
chiave scritti a mano (idle 1, walk 4, attack 3, work 3, die 3 come GG.ART.frames).

Direzioni: come il motore (dirOf in engine.js), in spazio SCHERMO: 0 = verso il basso (verso la camera),
1 = basso-sinistra, 2 = sinistra, 3 = alto-sinistra, 4 = alto, 5 = alto-destra, 6 = destra, 7 = basso-destra.
Si rendono tutte e 8 le direzioni (luce e ombre restano coerenti, niente specchiatura): flip = false.

Abbigliamento e armi del XIII secolo (vedi research/costumi-fonti.md del gioco): cotta di maglia sotto
la sopravveste nel colore di squadra, cappello di ferro o cervelliera, elmo a secchio per i cavalieri,
farsetto imbottito per balestrieri e picchieri, pavese dipinto, scudo a mandorla corta (heater), balestra a staffa.
"""
import math, random
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import gg_common as C
from gg_common import get_mat

FRAMES = {'idle': 4, 'walk': 8, 'attack': 6, 'work': 6, 'die': 6, 'run': 6, 'eat': 4, 'build': 6}   # build: costruire/riparare in ginocchio col martello
# carriole e ceste (trasporto a pieno carico verso il deposito): 6 fotogrammi di passo, 5 direzioni rese e 3 specchiate
TRASPORTO = ('carriola_legna', 'carriola_pietra', 'carriola_oro', 'cesta', 'cesta_testa')
FRAMES.update({a: 6 for a in TRASPORTO})
GEN = 'mh3'
# direzioni rese: 0..4; le 5, 6, 7 il gioco le ottiene specchiando 3, 2, 1 (GG_DIRS=8 per renderle tutte)
import os as _os_
NDIRS = int(_os_.environ.get('GG_DIRS', '5'))   # generazione dei modelli: i lotti rifanno gli sprite di generazioni precedenti


def _pos3(f, anim):
    """fotogramma f dell'animazione -> posizione continua tra le tre pose chiave (0..2).  attack e work sono cicli
    (posa 0 -> 1 -> 2 -> di nuovo 0), die è una corsa unica da 0 a 2."""
    n = max(1, FRAMES.get(anim, 3))
    if anim == 'die':
        return 2.0 * f / max(1, n - 1), False
    return 3.0 * f / n, True


def _ease(t):
    return t * t * (3 - 2 * t)


def K(vals, f, anim):
    """valore interpolato tra tre chiavi [a, b, c] per il fotogramma f (sostituisce l'indicizzazione [a, b, c][f])"""
    p, cyc = _pos3(f, anim)
    i = int(math.floor(p)); t = _ease(p - i)
    a = vals[i % 3] if cyc else vals[min(i, 2)]
    b = vals[(i + 1) % 3] if cyc else vals[min(i + 1, 2)]
    return a + (b - a) * t


def KD(dicts, f, anim, base):
    """come K, per pose espresse come dizionari di angoli (le chiavi assenti valgono come nella posa di base)"""
    p, cyc = _pos3(f, anim)
    i = int(math.floor(p)); t = _ease(p - i)
    a = dicts[i % 3] if cyc else dicts[min(i, 2)]
    b = dicts[(i + 1) % 3] if cyc else dicts[min(i + 1, 2)]
    out = {}
    for k in set(a) | set(b):
        va = a.get(k, base.get(k, 0.0)); vb = b.get(k, base.get(k, 0.0))
        out[k] = va + (vb - va) * t
    return out

# definizione delle unità (parallela a UNITDEF di art.js)
UNITS = {
    'contadino': {'tunic': (0.42, 0.32, 0.20), 'team': 'sash', 'helm': 'paglia', 'weapon': 'zappa', 'hose': (0.45, 0.36, 0.26)},
    # contadina (carriole e ceste): solo aspetto, un abitante su tre nelle civiltà del Regno di Sicilia; gonnella lunga
    # di tela, benda di lino sul capo (gg_human: velo), stessa zappa; resa solo con GG_CARRIOLE=1
    'contadina': {'tunic': (0.42, 0.32, 0.20), 'team': 'sash', 'helm': 'velo', 'weapon': 'zappa', 'hose': (0.45, 0.36, 0.26),
                  'habit': True, 'barba': False, 'corpo': {'gender': 'female', 'muscle': 0.5, 'weight': 0.5}},
    'milite': {'tunic': 'team', 'armor': 'maglia', 'helm': 'cappello_ferro', 'weapon': 'spada', 'shield': 'mandorla'},
    'picchiere': {'tunic': 'team', 'armor': 'imbottito', 'helm': 'cervelliera', 'weapon': 'picca'},
    'pavesaro': {'tunic': 'team', 'armor': 'maglia', 'helm': 'cappello_ferro', 'weapon': 'lancia', 'shield': 'pavese'},
    'arciere': {'tunic': 'team', 'helm': 'cappuccio', 'weapon': 'arco', 'quiver': True},
    'balestriere': {'tunic': 'team', 'armor': 'imbottito', 'helm': 'cappello_ferro', 'weapon': 'balestra', 'quiver': True},
    'frate': {'tunic': (0.30, 0.22, 0.15), 'habit': True, 'helm': 'tonsura', 'weapon': 'croce', 'hose': (0.25, 0.18, 0.12), 'team': 'cordone'},
    'masnadiere': {'tunic': 'team', 'armor': 'imbottito', 'helm': 'cervelliera', 'weapon': 'ascia', 'shield': 'tondo'},
    'balestriere_pisano': {'tunic': 'team', 'armor': 'maglia', 'helm': 'bacinetto', 'weapon': 'balestra', 'quiver': True, 'pavback': True},
    'saraceno': {'tunic': (0.85, 0.80, 0.68), 'team': 'sash', 'helm': 'turbante', 'weapon': 'arco', 'quiver': True, 'skin': (0.55, 0.36, 0.24), 'hose': (0.5, 0.2, 0.15)},
    'compagnia_morte': {'tunic': (0.07, 0.07, 0.07), 'team': 'trim', 'armor': 'piastre', 'helm': 'elmo_secchio', 'weapon': 'spadone'},
    'pavesaro_bolognese': {'tunic': 'team', 'armor': 'maglia', 'helm': 'bacinetto', 'weapon': 'lancia', 'shield': 'pavese_grande'},
    # cavalleria
    'cavalleggero': {'horse': (0.42, 0.27, 0.14), 'bard': 'sella', 'rider': {'tunic': 'team', 'helm': 'cervelliera', 'weapon': 'lancia', 'shield': 'tondo'}},
    'cavaliere': {'horse': (0.22, 0.14, 0.09), 'bard': 'gualdrappa', 'rider': {'tunic': 'team', 'armor': 'maglia', 'helm': 'elmo_secchio', 'weapon': 'lancia_cav', 'shield': 'mandorla'}},
    'feditore': {'horse': (0.78, 0.74, 0.68), 'bard': 'gualdrappa', 'rider': {'tunic': 'team', 'armor': 'maglia', 'helm': 'elmo_secchio', 'crest': True, 'weapon': 'lancia_cav', 'shield': 'mandorla'}},
    'gualdana': {'horse': (0.36, 0.22, 0.12), 'bard': 'sella', 'rider': {'tunic': 'team', 'helm': 'cappuccio', 'weapon': 'giavellotto', 'shield': 'tondo'}},
    'cavaliere_vescovile': {'horse': (0.14, 0.10, 0.08), 'bard': 'gualdrappa', 'rider': {'tunic': 'team', 'armor': 'maglia', 'helm': 'elmo_secchio', 'mitre': True, 'weapon': 'mazza', 'shield': 'mandorla'}},
    'cavaliere_francese': {'horse': (0.40, 0.30, 0.22), 'bard': 'gualdrappa', 'rider': {'tunic': 'team', 'armor': 'maglia', 'helm': 'elmo_secchio', 'weapon': 'lancia_cav', 'shield': 'mandorla'}},
    # animali
    'cervo': {'animal': 'cervo'}, 'pecora': {'animal': 'pecora'},
    'mucca': {'animal': 'mucca'}, 'gallina': {'animal': 'gallina'},
    # fauna HD (gg_fauna: modelli Quaternius CC0 scheletrati)
    'capriolo': {'animal': 'capriolo'}, 'daino': {'animal': 'daino'}, 'capra': {'animal': 'capra'}, 'lupo': {'animal': 'lupo'},
    'lepre': {'animal': 'lepre'}, 'cinghiale': {'animal': 'cinghiale'}, 'maiale': {'animal': 'maiale'},
    # navi del Duecento (gg_navi, lotto D)
    'barca': {'ship': True}, 'saettia': {'ship': True}, 'galea': {'ship': True}, 'taride': {'ship': True}, 'nave_tonda': {'ship': True},
    'ariete': {'machine': True}, 'mangano': {'machine': True}, 'trabucco': {'machine': True}, 'mercante': {'machine': True}, 'carroccio': {'machine': True},
    # maestro comacino (capomastro): gonnella da artigiano, grembiule di cuoio, berretto, squadra in mano
    'maestro': {'tunic': (0.48, 0.36, 0.22), 'team': 'sash', 'helm': 'berretto', 'weapon': 'squadra', 'grembiule': True, 'hose': (0.35, 0.28, 0.2)},
    # lotto C (24/11): le cinque unita' che non avevano ancora l'HD
    # almogavero catalano e aragonese (Desclot, Muntaner): gonnella corta, berretto di cuoio, gambali di cuoio, lancia corta,
    # due giavellotti (dardi) e coltellaccio; nessuna armatura di metallo
    'almogavero': {'tunic': (0.40, 0.28, 0.16), 'team': 'sash', 'helm': 'cuoio', 'weapon': 'lancia_corta', 'giavellotti': True,
                   'hose': (0.34, 0.22, 0.12), 'corpo': {'muscle': 0.75, 'weight': 0.35}, 'barba': True, 'capelli': (0.08, 0.05, 0.03)},
    # sapiente dello Studium: veste lunga scura, berretto tondo da maestro (pileo), stola nel colore della squadra, libro
    'sapiente': {'tunic': (0.13, 0.12, 0.20), 'habit': True, 'helm': 'pileo', 'weapon': 'libro', 'stola': True,
                 'hose': (0.16, 0.13, 0.11), 'corpo': {'age': 'old', 'muscle': 0.4}, 'barba': True, 'capelli': (0.42, 0.40, 0.37)},
    # falconiere a cavallo: berretto di cuoio, guanto e falco incappucciato sul pugno sinistro (De arte venandi cum avibus)
    'falconiere': {'horse': (0.52, 0.36, 0.20), 'bard': 'sella', 'rider': {'tunic': 'team', 'helm': 'cuoio', 'weapon': 'falco', 'team': 'sash'}},
    # balestriere genovese: tiratore di mestiere, cotta di maglia sotto la sopravveste, cervelliera, balestra a staffa e turcasso
    'balestriere_genovese': {'tunic': 'team', 'armor': 'maglia', 'helm': 'cervelliera', 'weapon': 'balestra', 'quiver': True},
    # ciurma veneziana: rematori liberi e armati, senza armatura; berretto di lana, spada corta e scudo tondo (rotella)
    'ciurma_veneziana': {'tunic': 'team', 'helm': 'berretto_lana', 'weapon': 'spada', 'shield': 'tondo', 'hose': (0.55, 0.48, 0.38),
                         'corpo': {'muscle': 0.8, 'weight': 0.45}},
}
MEN = [k for k, v in UNITS.items() if 'tunic' in v]
RIDERS = [k for k, v in UNITS.items() if 'horse' in v]
ANIMALS = ['cervo', 'pecora', 'mucca', 'gallina', 'capriolo', 'daino', 'capra', 'lupo', 'lepre', 'cinghiale', 'maiale']


def jobs():
    out = []
    carriole = _os_.environ.get('GG_CARRIOLE') == '1'
    for t in list(UNITS.keys()):
        if t == 'contadina' and not carriole:
            continue
        anims = ['idle', 'walk', 'attack', 'die']
        if t in ('contadino', 'frate'):
            anims.append('work')
        if t in ('contadino', 'contadina'):
            if t == 'contadina':
                anims.append('work')
            anims.append('build')      # costruire e riparare: in ginocchio, martello da carpentiere (solo in questa azione)
            if carriole:
                anims += ['carriola_legna', 'carriola_pietra', 'carriola_oro', 'cesta_testa' if t == 'contadina' else 'cesta']
        if t in ANIMALS:
            anims = ['idle', 'walk', 'die']
            try:
                import gg_fauna as _GF
                if t in _GF.ANIMS:
                    anims = list(_GF.ANIMS[t])
            except Exception:
                pass
        if t == 'maestro':
            anims = ['idle', 'walk', 'work']
        if t == 'sapiente':
            anims = ['idle', 'walk', 'die']          # non combatte (atk 0)
        if t == 'gallina':
            anims = ['idle', 'walk', 'run', 'eat', 'die']
        if UNITS[t].get('machine'):
            anims = ['idle', 'walk', 'die'] + (['attack'] if t in ('ariete', 'mangano', 'trabucco') else [])
        if UNITS[t].get('ship'):
            import gg_navi as _GN
            anims = [j for j in _GN.jobs() if j['type'] == t][0]['anims']
        out.append({'id': 'u_%s' % t, 'kind': 'unitset', 'type': t, 'anims': anims})
    return out


# ------------------------------------------------------------------ materiali
def flat_mat(name, c, rough=0.8, metal=0.0, team=0.0):
    if name in C._MATS:
        return C._MATS[name]
    b = C.MB(name)
    nz = b.noise(b.coord('Object'), 60.0, 2, 0.5)
    col = b.ramp(nz.outputs['Fac'], [(0.3, tuple(x * 0.9 for x in c)), (0.7, tuple(min(1, x * 1.06) for x in c))])
    b.bsdf.inputs['Metallic'].default_value = metal
    m = b.finish(col, rough, None, 0.35, ground_dirt=False, team=team)
    C._MATS[name] = m
    return m


def _set_input(node, name, value):
    for inp in node.inputs:
        if inp.name == name:
            inp.default_value = value
            return True
    return False


def M_skin(c=(0.62, 0.42, 0.30)):
    """pelle: dielettrico con dispersione sotto la superficie (rosso più profondo), ricetta blender-materials"""
    m = flat_mat('pelle_%.2f' % c[0], c, 0.45)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    _set_input(b, 'Metallic', 0.0)
    _set_input(b, 'Subsurface Weight', 0.6)
    _set_input(b, 'Subsurface Radius', (1.0, 0.2, 0.1))
    _set_input(b, 'Subsurface Scale', 0.01)
    _set_input(b, 'Subsurface IOR', 1.4)
    return m


def M_team():
    return get_mat('squadra')


def M_mail():
    if 'maglia' in C._MATS:
        return C._MATS['maglia']
    b = C.MB('maglia')
    b.bsdf.inputs['Metallic'].default_value = 1.0
    vo = b.voronoi(b.coord('Object'), 220.0)
    col = b.ramp(vo.outputs['Distance'], [(0.0, (0.66, 0.66, 0.68)), (0.6, (0.5, 0.5, 0.52))])
    m = b.finish(col, 0.45, b.bump(vo.outputs['Distance'], 0.4, 0.004), 0.3, ground_dirt=False)
    C._MATS['maglia'] = m
    return m


def M_steel():
    return flat_mat('acciaio', (0.62, 0.63, 0.64), 0.3, 1.0)


def M_iron():
    return flat_mat('ferro_scuro', (0.5, 0.49, 0.48), 0.55, 1.0)


def M_helm(kind):
    """elmi e cappelli di ferro in tre tonalità (colori-fazioni.md § 4): brunito, lucido, ruggine leggera (Metallic 1)"""
    if kind == 'lucido':
        return flat_mat('ferro_lucido', (0.66, 0.66, 0.65), 0.25, 1.0)
    if kind == 'brunito':
        return flat_mat('ferro_brunito', (0.42, 0.40, 0.38), 0.45, 1.0)
    nm = 'ferro_ruggine'
    if nm in C._MATS:
        return C._MATS[nm]
    b = C.MB(nm)
    b.bsdf.inputs['Metallic'].default_value = 1.0
    nz = b.noise(b.coord('Object'), 45.0, 4, 0.65)
    col = b.ramp(nz.outputs['Fac'], [(0.0, (0.56, 0.54, 0.52)), (0.62, (0.52, 0.50, 0.48)), (0.72, (0.55, 0.33, 0.18))])
    rg = b.ramp(nz.outputs['Fac'], [(0.62, (0.5, 0.5, 0.5)), (0.72, (0.8, 0.8, 0.8))])
    bw = b.n.new('ShaderNodeRGBToBW'); b.link(rg, bw.inputs[0])
    m = b.finish(col, bw.outputs[0], b.bump(nz.outputs['Fac'], 0.2, 0.002), 0.3, ground_dirt=False)
    C._MATS[nm] = m
    return m


HELM_TONO = {'milite': 'brunito', 'pavesaro': 'ruggine', 'balestriere': 'lucido', 'picchiere': 'ruggine', 'masnadiere': 'ruggine',
             'balestriere_pisano': 'lucido', 'pavesaro_bolognese': 'brunito', 'balestriere_genovese': 'lucido', 'cavalleggero': 'brunito',
             'cavaliere': 'lucido', 'feditore': 'lucido', 'cavaliere_vescovile': 'brunito', 'cavaliere_francese': 'lucido', 'compagnia_morte': 'brunito'}


def M_wood():
    return flat_mat('legno_arma', (0.36, 0.24, 0.13), 0.7)


def M_leather():
    return flat_mat('cuoio', (0.42, 0.26, 0.13), 0.7)


def M_cloth(c):
    m = flat_mat('stoffa_%.2f_%.2f_%.2f' % c, c, 0.85)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    _set_input(b, 'Sheen Weight', 0.35); _set_input(b, 'Sheen Roughness', 0.5)
    return m


# ------------------------------------------------------------------ primitive (in coordinate locali del giunto)
def mk(name, bm, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return ob


def frustum(r0, r1, z0, z1, seg=10, sx=1.0, sy=1.0, cap=True):
    bm = bmesh.new()
    a, b = [], []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        a.append(bm.verts.new((math.cos(t) * r0 * sx, math.sin(t) * r0 * sy, z0)))
        b.append(bm.verts.new((math.cos(t) * r1 * sx, math.sin(t) * r1 * sy, z1)))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(a[::-1])
        if r1 > 1e-5:
            bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def sphere(r, sx=1, sy=1, sz=1, off=(0, 0, 0), sub=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + off[0], v.co.y * sy + off[1], v.co.z * sz + off[2]))
    return bm


def cube(x0, y0, z0, x1, y1, z1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    return bm


def merge(*bms):
    out = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new('tmp')
        b.to_mesh(me); b.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out


# ------------------------------------------------------------------ figura umana
H_HIP, L_TORSO, L_UARM, L_FARM, L_THIGH, L_SHIN = 0.44, 0.27, 0.15, 0.14, 0.22, 0.22


class Part:
    def __init__(self, ob, joint, local=None):
        self.ob, self.joint = ob, joint
        self.local = local or Matrix.Identity(4)


class Figure:
    """scheletro con giunti: root, pelvis, torso, head, sh_r/sh_l (spalle), el_r/el_l (gomiti), hand_r/hand_l, hip_r/hip_l, kn_r/kn_l"""
    def __init__(self, spec, team_mat, rider=False):
        self.spec = spec
        self.parts = []
        self.rider = rider
        self.build(spec, team_mat)

    def add(self, joint, bm, mat, local=None, smooth=True):
        ob = mk(joint, bm, mat, smooth)
        self.parts.append(Part(ob, joint, local))
        return ob

    def build(self, sp, TM):
        skin = M_skin(sp.get('skin', (0.62, 0.42, 0.30)))
        tun = TM if sp.get('tunic') == 'team' else M_cloth(sp['tunic'])
        hose = M_cloth(sp.get('hose', (0.42, 0.33, 0.24)))
        arm = sp.get('armor')
        under = M_mail() if arm == 'maglia' else (M_steel() if arm == 'piastre' else (M_cloth((0.70, 0.62, 0.46)) if arm == 'imbottito' else tun))
        # bacino e gonna della sopravveste
        skirt_len = 0.26 if sp.get('habit') else 0.17
        self.add('pelvis', frustum(0.085, 0.07, -skirt_len, 0.02, 12, 1.0, 0.8), tun)
        # busto: sopravveste senza maniche sopra la maglia/imbottito
        self.add('torso', frustum(0.072, 0.092, 0.0, L_TORSO - 0.03, 12, 1.0, 0.72), tun)
        self.add('torso', frustum(0.095, 0.05, L_TORSO - 0.035, L_TORSO + 0.0, 12, 1.0, 0.75), under)
        if sp.get('team') == 'sash':
            self.add('torso', frustum(0.078, 0.078, 0.02, 0.06, 12, 1.0, 0.75), TM)
        if sp.get('team') == 'cordone':
            self.add('torso', frustum(0.077, 0.077, 0.0, 0.025, 12, 1.0, 0.75), TM)
        if sp.get('team') == 'trim':
            self.add('torso', frustum(0.093, 0.093, L_TORSO - 0.05, L_TORSO - 0.03, 12, 1.0, 0.74), TM)
        if sp.get('quiver'):
            q = frustum(0.022, 0.026, -0.05, 0.16, 8)
            ob = self.add('torso', q, M_leather(), Matrix.Translation((0.05, -0.07, 0.08)) @ Euler((0.3, 0, 0)).to_matrix().to_4x4())
        if sp.get('grembiule'):
            self.add('pelvis', cube(-0.06, 0.06, -0.2, 0.06, 0.075, 0.02), M_leather(), smooth=False)
        if sp.get('pavback'):
            self.add('torso', cube(-0.09, -0.11, -0.12, 0.09, -0.095, 0.22), TM)
        # testa e copricapo
        self.add('head', sphere(0.062, 0.92, 1.0, 1.05, (0, 0.005, 0.07)), skin)
        self.helmet(sp, TM)
        # braccia
        for s in ('r', 'l'):
            self.add('sh_' + s, frustum(0.03, 0.026, -L_UARM, 0.0, 8), under if arm else tun)
            self.add('el_' + s, frustum(0.026, 0.022, -L_FARM, 0.0, 8), under if arm in ('maglia', 'piastre') else (tun if not arm else under))
            self.add('hand_' + s, sphere(0.024, 1, 1, 1.2, (0, 0, -0.01), 1), M_leather() if arm in ('maglia', 'piastre') else skin)
        # gambe
        for s in ('r', 'l'):
            self.add('hip_' + s, frustum(0.04, 0.032, -L_THIGH, 0.0, 8), M_mail() if arm == 'piastre' else hose)
            self.add('kn_' + s, frustum(0.03, 0.024, -L_SHIN, 0.0, 8), hose)
            self.add('kn_' + s, cube(-0.025, -0.02, -L_SHIN - 0.02, 0.025, 0.07, -L_SHIN + 0.015), M_leather(), smooth=False)
        self.weapon(sp, TM)
        self.shield(sp, TM)

    def helmet(self, sp, TM):
        h = sp.get('helm')
        tono = sp.get('ferro') or HELM_TONO.get(sp.get('_tipo'), 'brunito')
        steel, iron = M_helm(tono), M_iron()
        # contrassegno del giocatore: fascia di stoffa attorno all'elmo (colore G, colori-fazioni.md § 3)
        band = {'cappello_ferro': (0.069, 0.067, 0.122, 0.142), 'cervelliera': (0.071, 0.069, 0.084, 0.102),
                'bacinetto': (0.071, 0.07, 0.078, 0.096), 'elmo_secchio': (0.075, 0.074, 0.118, 0.138)}.get(h)
        if band:
            self.add('head', frustum(band[0], band[1], band[2], band[3], 16), C.team_mat('G'))
        if h == 'cappello_ferro':
            self.add('head', merge(frustum(0.12, 0.07, 0.11, 0.125, 16), sphere(0.068, 1, 1, 0.75, (0, 0, 0.12))), steel)
        elif h == 'cervelliera':
            self.add('head', sphere(0.068, 1, 1, 0.8, (0, 0, 0.09)), steel)
        elif h == 'bacinetto':
            self.add('head', merge(sphere(0.068, 1, 1, 1.1, (0, -0.005, 0.085)), frustum(0.03, 0.0, 0.15, 0.19, 8)), steel)
        elif h == 'elmo_secchio':
            self.add('head', frustum(0.072, 0.07, 0.0, 0.15, 14), steel)
            self.add('head', cube(-0.05, 0.065, 0.085, 0.05, 0.075, 0.095), M_cloth((0.02, 0.02, 0.02)), smooth=False)   # fessura
            if sp.get('crest'):
                self.add('head', cube(-0.008, -0.05, 0.15, 0.008, 0.05, 0.21), TM, smooth=False)
            if sp.get('mitre'):
                self.add('head', frustum(0.06, 0.02, 0.15, 0.24, 10, 1.0, 0.5), M_cloth((0.85, 0.82, 0.74)))
        elif h == 'cappuccio':
            self.add('head', merge(sphere(0.07, 1, 1.05, 1.0, (0, -0.006, 0.075)), frustum(0.09, 0.075, -0.02, 0.03, 12)), TM)
        elif h == 'paglia':
            self.add('head', merge(frustum(0.13, 0.06, 0.11, 0.125, 16), sphere(0.06, 1, 1, 0.8, (0, 0, 0.13))), get_mat('paglia'))
        elif h == 'turbante':
            self.add('head', sphere(0.075, 1, 1, 0.7, (0, -0.005, 0.12)), M_cloth((0.92, 0.9, 0.84)))
        elif h == 'berretto':
            self.add('head', merge(frustum(0.072, 0.06, 0.08, 0.14, 12), sphere(0.06, 1, 1, 0.5, (0, -0.01, 0.14))), M_cloth((0.45, 0.12, 0.08)))
        elif h == 'cuoio':        # berretto di cuoio aderente (almogavero, falconiere)
            self.add('head', merge(sphere(0.067, 1, 1.02, 0.78, (0, -0.002, 0.092)), frustum(0.071, 0.071, 0.052, 0.064, 14)), M_leather())
        elif h == 'pileo':        # berretto tondo da maestro dello Studium
            self.add('head', merge(frustum(0.071, 0.074, 0.075, 0.125, 16), sphere(0.074, 1, 1, 0.32, (0, 0, 0.125))), M_cloth((0.06, 0.05, 0.08)))
        elif h == 'berretto_lana':  # berretto morbido di lana con l'orlo rimboccato
            self.add('head', merge(sphere(0.07, 1, 1.05, 0.72, (0, -0.012, 0.1)), frustum(0.073, 0.073, 0.06, 0.078, 14)), M_cloth((0.36, 0.24, 0.14)))
        elif h == 'tonsura':
            self.add('head', merge(frustum(0.09, 0.07, -0.02, 0.04, 12)), M_cloth(self.spec['tunic']))   # cappuccio abbassato

    def weapon(self, sp, TM):
        w = sp.get('weapon')
        wood, steel, iron = M_wood(), M_steel(), M_iron()
        R = lambda x, y, z: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
        T = Matrix.Translation
        self.wkind = w
        if w == 'spada':
            self.add('hand_r', merge(cube(-0.006, -0.002, 0.0, 0.006, 0.002, 0.3), cube(-0.03, -0.006, -0.008, 0.03, 0.006, 0.0)), steel, R(100, 0, 0), smooth=False)
        elif w == 'spadone':
            self.add('hand_r', merge(cube(-0.008, -0.003, 0.0, 0.008, 0.003, 0.42), cube(-0.04, -0.008, -0.01, 0.04, 0.008, 0.0)), steel, R(100, 0, 0), smooth=False)
        elif w in ('lancia', 'giavellotto'):
            L = 0.7 if w == 'lancia' else 0.45
            self.add('hand_r', merge(frustum(0.008, 0.008, -0.2, L, 6), frustum(0.016, 0.0, L, L + 0.07, 6)), wood, R(100, 0, 0))
        elif w == 'lancia_corta':
            self.add('hand_r', merge(frustum(0.008, 0.008, -0.18, 0.5, 6), frustum(0.015, 0.0, 0.5, 0.57, 6)), wood, R(100, 0, 0))
        elif w == 'libro':
            pg = M_cloth((0.86, 0.80, 0.66))
            self.add('hand_l', cube(-0.045, -0.012, -0.03, 0.045, 0.012, 0.085), flat_mat("copertina_libro", (0.30, 0.08, 0.05), 0.6), R(70, 0, 0), smooth=False)
            self.add('hand_l', cube(-0.041, -0.0135, -0.026, 0.041, 0.0135, 0.081), pg, R(70, 0, 0) @ T((0.004, 0, 0)), smooth=False)
        elif w == 'falco':
            self.add('hand_l', frustum(0.026, 0.03, -0.02, 0.09, 8), M_leather(), R(0, 0, 0))          # guanto lungo di cuoio
            import gg_falco as GFal
            GFal.add_falcon(self, 'hand_l')
        elif w == 'lancia_cav':
            self.add('hand_r', merge(frustum(0.012, 0.007, -0.25, 1.05, 6), frustum(0.014, 0.0, 1.05, 1.13, 6)), wood, R(70, 0, 0))
        elif w == 'picca':
            self.add('hand_r', merge(frustum(0.009, 0.009, -0.45, 1.1, 6), frustum(0.016, 0.0, 1.1, 1.18, 6)), wood, R(100, 0, 0))
        elif w in ('ascia', 'mazza'):
            self.add('hand_r', frustum(0.009, 0.009, -0.02, 0.26, 6), wood, R(100, 0, 0))
            if w == 'ascia':
                self.add('hand_r', cube(-0.004, 0.0, 0.2, 0.004, 0.07, 0.27), steel, R(100, 0, 0), smooth=False)
            else:
                self.add('hand_r', sphere(0.03, 1, 1, 1, (0, 0, 0.26), 1), iron, R(100, 0, 0))
        elif w == 'zappa':
            self.add('hand_r', frustum(0.009, 0.009, -0.3, 0.25, 6), wood, R(100, 0, 0))
            self.add('hand_r', cube(-0.025, 0.0, 0.22, 0.025, 0.07, 0.235), iron, R(100, 0, 0), smooth=False)
        elif w == 'croce':
            self.add('hand_r', frustum(0.008, 0.008, -0.3, 0.32, 6), wood, R(15, 0, 0))
            self.add('hand_r', cube(-0.05, -0.006, 0.25, 0.05, 0.006, 0.265), get_mat('oro'), R(15, 0, 0), smooth=False)
        elif w == 'arco':
            # arco nella mano sinistra: arco di legno curvo con la corda
            segs = []
            for i in range(8):
                t0, t1 = -1 + 2 * i / 8, -1 + 2 * (i + 1) / 8
                p0 = Vector((0, 0.06 * (1 - t0 * t0), t0 * 0.36)); p1 = Vector((0, 0.06 * (1 - t1 * t1), t1 * 0.36))
                segs.append(_seg(p0, p1, 0.008))
            self.add('hand_l', merge(*segs), wood)
            self.add('hand_l', _seg(Vector((0, -0.0, -0.36)), Vector((0, 0.0, 0.36)), 0.0015), M_cloth((0.85, 0.82, 0.75)))
        elif w == 'squadra':
            self.add('hand_r', merge(cube(-0.006, -0.003, 0.0, 0.006, 0.003, 0.16), cube(-0.006, -0.003, 0.15, 0.1, 0.003, 0.162)), M_iron(), R(100, 0, 0), smooth=False)
            self.add('hand_l', merge(cube(-0.04, -0.01, -0.03, 0.04, 0.01, 0.06)), M_cloth((0.85, 0.8, 0.68)), R(60, 0, 0), smooth=False)
        elif w == 'balestra':
            self.add('hand_r', merge(cube(-0.012, -0.012, -0.05, 0.012, 0.012, 0.3), cube(-0.15, 0.24, -0.006, 0.15, 0.26, 0.006)), wood, R(90, 0, 0), smooth=False)
            self.add('hand_r', cube(-0.015, 0.29, -0.015, 0.015, 0.31, 0.015), iron, R(90, 0, 0), smooth=False)

    def shield(self, sp, TM):
        s = sp.get('shield')
        if not s:
            return
        R = lambda x, y, z: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
        T = Matrix.Translation
        prof = {
            'mandorla': [(-0.09, 0.12), (0.09, 0.12), (0.088, 0.03), (0.07, -0.05), (0.035, -0.12), (0.0, -0.165), (-0.035, -0.12), (-0.07, -0.05), (-0.088, 0.03)],
            'tondo': [(math.cos(2 * math.pi * i / 20) * 0.1, math.sin(2 * math.pi * i / 20) * 0.1) for i in range(20)],
            'pavese': [(-0.11, 0.2), (0.11, 0.2), (0.11, -0.22), (-0.11, -0.22)],
            'pavese_grande': [(-0.14, 0.25), (0.14, 0.25), (0.14, -0.27), (-0.14, -0.27)],
        }[s]
        local = T((-0.045, 0.035, -0.08)) @ R(0, 0, 20) if s in ('mandorla', 'tondo') else T((-0.06, 0.06, -0.05)) @ R(0, 0, 15)
        xs = [p[0] for p in prof]; zs = [p[1] for p in prof]
        x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        curv = 0.04 if s != 'tondo' else 0.03
        def bend(x, z):        # piastra curva (bombata in avanti)
            return -curv * ((x / max(x1, 1e-3)) ** 2) - (0.0 if s != 'tondo' else curv * (z / 0.1) ** 2)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new('UVMap')
        # griglia ritagliata dal profilo (poligono riempito, poi suddiviso)
        verts = [bm.verts.new((x, bend(x, z), z)) for x, z in prof]
        f = bm.faces.new(verts)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        for v in bm.verts:
            v.co.y = bend(v.co.x, v.co.z)
        for face in bm.faces:
            for lp in face.loops:
                lp[uv].uv = ((lp.vert.co.x - x0) / (x1 - x0), (lp.vert.co.z - z0) / (z1 - z0))
        ob = self.add('el_l', bm, C.shield_mat(), local, smooth=True)
        sd = ob.modifiers.new('sp', 'SOLIDIFY'); sd.thickness = 0.018; sd.use_rim = True
        bv = ob.modifiers.new('bv', 'BEVEL'); bv.width = 0.003; bv.segments = 2
        # bordo di ferro lungo il profilo e borchia centrale
        ring = []
        n = len(prof)
        for i in range(n):
            a_, b_ = prof[i], prof[(i + 1) % n]
            ring.append(_seg(Vector((a_[0], bend(*a_) + 0.006, a_[1])), Vector((b_[0], bend(*b_) + 0.006, b_[1])), 0.009))
        self.add('el_l', merge(*ring), C.team_mat('G'), local)      # orlo dipinto nel colore del giocatore
        self.add('el_l', sphere(0.022 if s != 'pavese_grande' else 0.03, 1, 0.6, 1, (0, 0.01, (z0 + z1) * 0.5 * (0 if s == 'tondo' else 0.2)), 1), M_iron(), local)
        if s.startswith('pavese'):
            self.add('el_l', cube(-0.02, 0.012, z0 * 0.9, 0.02, 0.02, z1 * 0.9), M_cloth((0.88, 0.84, 0.74)), local, smooth=False)

    # ---------------------------------------------------- posa e cinematica diretta
    def pose(self, root, P):
        """root: Matrix (piedi a terra); P: dizionario di angoli in gradi"""
        R = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
        T = Matrix.Translation
        J = {}
        hip = H_HIP if not self.rider else 0.0
        J['root'] = root
        J['pelvis'] = root @ T((0, 0, hip + P.get('bob', 0))) @ R(P.get('pel', 0), 0, P.get('pel_z', 0))
        J['torso'] = J['pelvis'] @ T((0, 0, 0.02)) @ R(P.get('lean', 0), 0, P.get('twist', 0))
        J['head'] = J['torso'] @ T((0, 0, L_TORSO + 0.015)) @ R(P.get('nod', 0))
        for s, sx in (('r', 1), ('l', -1)):
            J['sh_' + s] = J['torso'] @ T((sx * 0.11, 0, L_TORSO - 0.03)) @ R(P.get('sh_' + s, 0), P.get('shy_' + s, 0) * sx, P.get('shz_' + s, 0))
            J['el_' + s] = J['sh_' + s] @ T((0, 0, -L_UARM)) @ R(P.get('el_' + s, 0))
            J['hand_' + s] = J['el_' + s] @ T((0, 0, -L_FARM)) @ R(P.get('wr_' + s, 0))
            J['hip_' + s] = J['pelvis'] @ T((sx * 0.055, 0, 0)) @ R(P.get('hip_' + s, 0), P.get('hipy_' + s, 0) * sx)
            J['kn_' + s] = J['hip_' + s] @ T((0, 0, -L_THIGH)) @ R(P.get('kn_' + s, 0))
        for p in self.parts:
            p.ob.matrix_world = J[p.joint] @ p.local
        return J


def _seg(p0, p1, r):
    d = p1 - p0
    bm = frustum(r, r, 0, d.length, 6)
    q = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    for v in bm.verts:
        v.co = (q @ v.co.to_4d()).to_3d() + p0
    return bm


# ------------------------------------------------------------------ pose (fotogrammi chiave)
def man_pose(w, anim, f, riding=False):
    P = {'sh_r': 12, 'el_r': 20, 'sh_l': 8, 'el_l': 25, 'shy_r': 8, 'shy_l': 8}
    two = w in ('picca', 'balestra')
    if w == 'arco':
        P.update({'sh_l': 25, 'el_l': 30, 'shy_l': 10})
    if w == 'balestra':
        P.update({'sh_r': 40, 'el_r': 50, 'sh_l': 45, 'el_l': 55, 'shz_l': -15})
    if w == 'picca':
        P.update({'sh_r': 25, 'el_r': -10, 'wr_r': -60, 'sh_l': 50, 'el_l': 20})
    if w == 'lancia_cav':
        P.update({'sh_r': 20, 'el_r': 30})
    if w == 'libro':
        P.update({'sh_l': 25, 'el_l': 95, 'shz_l': 20})
    if w == 'falco':
        P.update({'sh_l': 35, 'el_l': 95, 'shz_l': 10})
    if anim == 'idle' and not riding:
        ph = f / FRAMES['idle'] * 2 * math.pi       # respiro e piccolo ondeggiare delle braccia
        P.update({'bob': math.sin(ph) * 0.0025, 'nod': math.sin(ph + 1.0) * 2.0, 'sh_r': P['sh_r'] + math.sin(ph) * 2.5,
                  'sh_l': P['sh_l'] - math.sin(ph) * 2.0, 'lean': math.sin(ph) * 1.0})
    if anim == 'walk':
        ph = f / FRAMES['walk'] * 2 * math.pi
        a = math.sin(ph) * 20
        P.update({'pel_z': math.sin(ph) * 6, 'hip_r': a, 'hip_l': -a, 'kn_r': -max(0, -math.sin(ph)) * 38 - 6, 'kn_l': -max(0, math.sin(ph)) * 38 - 6, 'bob': -abs(math.cos(ph)) * 0.012 + 0.006})
        if not two and w != 'arco':
            P['sh_l'] = P['sh_l'] + a * 0.7
            P['sh_r'] = P['sh_r'] - a * 0.5
    elif anim == 'attack':
        if w in ('spada', 'ascia', 'mazza', 'spadone'):
            P.update(KD([({'sh_r': 160, 'el_r': 30, 'twist': 20, 'lean': -5}), ({'sh_r': 80, 'el_r': 5, 'twist': -10, 'lean': 12}), ({'sh_r': 20, 'el_r': 10, 'twist': -25, 'lean': 15})], f, anim, P))
        elif w == 'falco':     # il falconiere lancia il falco: il pugno si alza e si spinge in avanti
            P.update(KD([({'sh_l': 60, 'el_l': 80}), ({'sh_l': 110, 'el_l': 15, 'twist': 10}), ({'sh_l': 70, 'el_l': 60})], f, anim, P))
        elif w in ('lancia', 'giavellotto', 'lancia_cav', 'lancia_corta'):
            P.update(KD([({'sh_r': 60, 'el_r': 70, 'wr_r': -80, 'twist': 20}), ({'sh_r': 80, 'el_r': 0, 'wr_r': -75, 'twist': -10, 'lean': 15}), ({'sh_r': 70, 'el_r': 20, 'wr_r': -75, 'lean': 8})], f, anim, P))
        elif w == 'picca':
            P.update(KD([({'sh_r': 30, 'el_r': -30, 'sh_l': 45, 'lean': -5}), ({'sh_r': 50, 'el_r': -5, 'sh_l': 70, 'lean': 15}), ({'sh_r': 40, 'el_r': -15, 'sh_l': 60, 'lean': 8})], f, anim, P))
        elif w == 'arco':
            P.update(KD([({'sh_l': 85, 'el_l': 0, 'sh_r': 80, 'el_r': 90, 'twist': 25}), ({'sh_l': 88, 'el_l': 0, 'sh_r': 85, 'el_r': 140, 'shz_r': -25, 'twist': 30}), ({'sh_l': 85, 'el_l': 0, 'sh_r': 60, 'el_r': 40, 'twist': 20})], f, anim, P))
        elif w == 'squadra':
            self.add('hand_r', merge(cube(-0.006, -0.003, 0.0, 0.006, 0.003, 0.16), cube(-0.006, -0.003, 0.15, 0.1, 0.003, 0.162)), M_iron(), R(100, 0, 0), smooth=False)
            self.add('hand_l', merge(cube(-0.04, -0.01, -0.03, 0.04, 0.01, 0.06)), M_cloth((0.85, 0.8, 0.68)), R(60, 0, 0), smooth=False)
        elif w == 'balestra':
            P.update(KD([({'sh_r': 70, 'el_r': 20, 'sh_l': 75, 'el_l': 20}), ({'sh_r': 75, 'el_r': 15, 'sh_l': 80, 'el_l': 15, 'lean': -4}), ({'sh_r': 40, 'el_r': 60, 'sh_l': 40, 'el_l': 60, 'lean': 10})], f, anim, P))
        elif w == 'zappa':
            # attacco: colpo di traverso con l'attrezzo impugnato come un'arma (diverso dal lavoro, che zappa dall'alto in basso)
            P.update(KD([({'sh_r': 100, 'el_r': 50, 'sh_l': 60, 'el_l': 60, 'twist': 35, 'lean': -4}), ({'sh_r': 85, 'el_r': 10, 'sh_l': 70, 'el_l': 20, 'twist': -30, 'lean': 12}), ({'sh_r': 55, 'el_r': 25, 'sh_l': 50, 'el_l': 40, 'twist': -15, 'lean': 6})], f, anim, P))
        elif w == 'croce':
            P.update(KD([({'sh_r': 90, 'el_r': 30}), ({'sh_r': 120, 'el_r': 10}), ({'sh_r': 90, 'el_r': 30})], f, anim, P))
    elif anim == 'work':
        if w == 'zappa':
            # zappare: l'attrezzo sale sopra la testa e scende a terra con la schiena piegata e le ginocchia flesse
            P.update(KD([({'sh_r': 160, 'el_r': 25, 'sh_l': 150, 'el_l': 25, 'lean': 0, 'kn_r': -8, 'kn_l': -8}), ({'sh_r': 80, 'el_r': 10, 'sh_l': 80, 'el_l': 10, 'lean': 30, 'kn_r': -18, 'kn_l': -18}), ({'sh_r': 35, 'el_r': 10, 'sh_l': 40, 'el_l': 10, 'lean': 45, 'nod': 10, 'kn_r': -25, 'kn_l': -25})], f, anim, P))
        elif w == 'squadra':   # il maestro misura e indica
            P.update(KD([({'sh_r': 95, 'el_r': 20, 'sh_l': 60, 'el_l': 60}), ({'sh_r': 110, 'el_r': 5, 'sh_l': 65, 'el_l': 70, 'nod': -8, 'twist': 15}), ({'sh_r': 80, 'el_r': 40, 'sh_l': 60, 'el_l': 60, 'nod': 8})], f, anim, P))
        else:  # frate: benedice e prega
            P.update(KD([({'sh_r': 100, 'el_r': 20, 'sh_l': 70, 'el_l': 60}), ({'sh_r': 140, 'el_r': 10, 'sh_l': 80, 'el_l': 70, 'nod': -10}), ({'sh_r': 100, 'el_r': 20, 'sh_l': 70, 'el_l': 60})], f, anim, P))
    elif anim in TRASPORTO:
        # passo del trasporto (6 fotogrammi): gambe come walk, braccia secondo il carico
        ph = f / FRAMES[anim] * 2 * math.pi
        a = math.sin(ph) * 18
        P.update({'pel_z': math.sin(ph) * 5, 'hip_r': a, 'hip_l': -a, 'kn_r': -max(0, -math.sin(ph)) * 36 - 6, 'kn_l': -max(0, math.sin(ph)) * 36 - 6,
                  'bob': -abs(math.cos(ph)) * 0.011 + 0.006})
        if anim.startswith('carriola'):
            # spinge la carriola: braccia quasi distese in avanti e in basso sulle stanghe, busto chino
            P.update({'sh_r': 22, 'el_r': 12, 'sh_l': 22, 'el_l': 12, 'shy_r': 6, 'shy_l': 6, 'wr_r': -10, 'wr_l': -10, 'lean': 12, 'nod': -6})
        elif anim == 'cesta':
            # gerla sulle spalle: busto un po' chino, le mani alle cinghie davanti al petto
            P.update({'sh_r': 28, 'el_r': 95, 'sh_l': 28, 'el_l': 95, 'shy_r': 4, 'shy_l': 4, 'lean': 9, 'nod': -4})
        else:
            # cesta sulla testa: busto dritto, la destra alzata tiene la cesta, la sinistra oscilla
            P.update({'sh_r': 172, 'el_r': 28, 'shy_r': 22, 'lean': 0, 'nod': 0, 'sh_l': 8 + a * 0.6, 'el_l': 22})
    elif anim == 'build':
        # costruire/riparare: un ginocchio a terra (il destro), piede sinistro avanti, colpi di martello davanti a sé, in basso.
        # ciclo di 6: alza (0), scende (1), colpisce (2), piccolo rimbalzo (3), si posa (4), rialza (5)
        P.update({'hip_r': 6, 'kn_r': -96, 'hip_l': 84, 'kn_l': -88, 'hipy_l': 8, 'hipy_r': 4,
                  'sh_l': 24, 'el_l': 30, 'shy_l': 6, 'shy_r': 6})
        P.update([
            {'sh_r': 150, 'el_r': 70, 'wr_r': -45, 'lean': 12, 'nod': 8},
            {'sh_r': 85, 'el_r': 45, 'wr_r': -20, 'lean': 18, 'nod': 12},
            {'sh_r': -8, 'el_r': 28, 'wr_r': -40, 'lean': 26, 'nod': 18, 'sh_l': 18},
            {'sh_r': 8, 'el_r': 38, 'wr_r': -30, 'lean': 24, 'nod': 17},
            {'sh_r': -2, 'el_r': 32, 'wr_r': -38, 'lean': 25, 'nod': 18},
            {'sh_r': 80, 'el_r': 60, 'wr_r': -30, 'lean': 18, 'nod': 10},
        ][f % 6])
    if riding:
        P.update({'hip_r': 75, 'hip_l': 75, 'hipy_r': 18, 'hipy_l': 18, 'kn_r': -85, 'kn_l': -85, 'bob': 0})
    return P


def die_root(base, f, riding=False):
    """caduta all'indietro attorno ai talloni"""
    ang = K([6, 40, 88], f, 'die')
    piv = Matrix.Translation((0, -0.06, 0))
    return base @ piv @ Euler((-math.radians(ang), 0, 0)).to_matrix().to_4x4() @ piv.inverted() @ Matrix.Translation((0, 0, K([0.0, 0.0, 0.04], f, 'die')))


# ------------------------------------------------------------------ cavallo
class Horse:
    def __init__(self, spec, TM):
        self.parts = []
        c = spec['horse']
        hm = flat_mat('manto_%.2f' % c[0], c, 0.6)
        dark = flat_mat('crine', (0.05, 0.04, 0.03), 0.7)
        def add(j, bm, m, local=None, smooth=True):
            ob = mk('cavallo_' + j, bm, m, smooth)
            self.parts.append(Part(ob, j, local))
        add('body', sphere(0.15, 0.85, 2.1, 0.95, (0, 0, 0), 2), hm)
        add('neck', frustum(0.08, 0.055, 0.0, 0.3, 10, 0.8, 1.0), hm)
        add('neck', cube(-0.012, -0.075, 0.02, 0.012, -0.02, 0.32), dark, smooth=False)
        add('head', merge(frustum(0.055, 0.04, 0.0, 0.24, 10, 0.75, 1.0)), hm)
        add('head', merge(frustum(0.012, 0.0, -0.02, 0.06, 5)), hm, Matrix.Translation((0.03, -0.03, 0.02)))
        add('head', merge(frustum(0.012, 0.0, -0.02, 0.06, 5)), hm, Matrix.Translation((-0.03, -0.03, 0.02)))
        add('tail', frustum(0.035, 0.01, -0.3, 0.0, 8), dark)
        for k in ('fr', 'fl', 'br', 'bl'):
            add('th_' + k, frustum(0.045, 0.03, -0.24, 0.0, 8), hm)
            add('sh_' + k, frustum(0.025, 0.022, -0.24, 0.0, 8), hm)
            add('sh_' + k, frustum(0.03, 0.028, -0.27, -0.23, 8), dark)
        bard = spec.get('bard')
        if bard == 'gualdrappa':
            # gualdrappa nel colore di squadra che scende ai lati fino a metà gamba
            add('body', frustum(0.19, 0.2, -0.13, 0.09, 16, 0.78, 1.6), TM)
            add('neck', frustum(0.09, 0.065, 0.0, 0.26, 10, 0.85, 1.05), TM)
        add('body', cube(-0.09, -0.12, 0.1, 0.09, 0.12, 0.16), M_leather(), smooth=False)   # sella
        if bard == 'sella':
            add('body', cube(-0.135, -0.13, -0.02, 0.135, 0.11, 0.11), TM, smooth=False)   # coperta sotto la sella

    def pose(self, root, anim, f):
        R = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
        T = Matrix.Translation
        bob, pitch, A = 0.0, 0.0, {}
        if anim == 'walk':
            ph = f / FRAMES['walk'] * 2 * math.pi
            s = math.sin(ph) * 28
            A = {'fr': s, 'bl': s, 'fl': -s, 'br': -s}
            bob = abs(math.sin(ph)) * 0.02
        elif anim == 'attack':
            pitch = K([8, 18, 4], f, anim)
            A = {'fr': K([30, 60, 10], f, anim), 'fl': K([20, 45, 0], f, anim), 'br': -10, 'bl': -10}
        J = {}
        J['root'] = root
        J['body'] = root @ T((0, 0, 0.6 + bob)) @ R(pitch)
        J['neck'] = J['body'] @ T((0, 0.24, 0.06)) @ R(-35)
        J['head'] = J['neck'] @ T((0, 0, 0.28)) @ R(-80)
        J['tail'] = J['body'] @ T((0, -0.3, 0.06)) @ R(-25)
        for k, (x, y) in (('fr', (0.07, 0.2)), ('fl', (-0.07, 0.2)), ('br', (0.07, -0.21)), ('bl', (-0.07, -0.21))):
            a = A.get(k, 0)
            J['th_' + k] = J['body'] @ T((x, y, -0.05)) @ R(-pitch + a)
            J['sh_' + k] = J['th_' + k] @ T((0, 0, -0.24)) @ R(-abs(a) * 0.6 if k[0] == 'f' else abs(a) * 0.5)
        for p in self.parts:
            p.ob.matrix_world = J[p.joint] @ p.local
        return J['body'] @ T((0, -0.02, 0.13))   # sella: dove siede il cavaliere


# ------------------------------------------------------------------ animali
class Animal:
    """quadrupedi (cervo, pecora, mucca chianina) e la gallina"""
    DEF = {
        'cervo': dict(c=(0.45, 0.28, 0.15), dark=(0.2, 0.13, 0.08), s=0.82, bsx=0.8, bsz=0.9, rough=0.7),
        'pecora': dict(c=(0.82, 0.78, 0.68), dark=(0.12, 0.1, 0.08), s=0.62, bsx=1.0, bsz=1.0, rough=0.95),
        'mucca': dict(c=(0.88, 0.86, 0.80), dark=(0.10, 0.09, 0.08), s=1.08, bsx=0.95, bsz=1.0, rough=0.75),
    }

    def __init__(self, kind):
        self.kind = kind
        self.parts = []

        def add(j, bm, m, local=None):
            ob = mk('animale_' + j, bm, m)
            self.parts.append(Part(ob, j, local))
        if kind == 'gallina':
            self.s = 1.0
            body = flat_mat('piume', (0.62, 0.36, 0.16), 0.9)
            red = flat_mat('cresta', (0.75, 0.08, 0.05), 0.6)
            yel = flat_mat('zampe', (0.85, 0.62, 0.15), 0.6)
            add('body', sphere(0.06, 0.9, 1.25, 0.95), body)
            add('body', merge(frustum(0.035, 0.0, 0.0, 0.08, 6, 0.4, 1.0)), flat_mat('coda', (0.15, 0.1, 0.06), 0.8),
                Matrix.Translation((0, -0.07, 0.02)) @ Euler((math.radians(-40), 0, 0)).to_matrix().to_4x4())
            add('neck', sphere(0.03, 1, 1, 1.2, (0, 0, 0.03)), body)
            add('head', sphere(0.026, 1, 1.2, 1, (0, 0.01, 0.0)), body)
            add('head', cube(-0.004, -0.01, 0.018, 0.004, 0.025, 0.04), red)
            add('head', merge(frustum(0.008, 0.0, 0.0, 0.025, 4)), yel,
                Matrix.Translation((0, 0.03, -0.004)) @ Euler((math.radians(-90), 0, 0)).to_matrix().to_4x4())
            for k in ('fr', 'fl'):
                add('th_' + k, frustum(0.006, 0.005, -0.06, 0, 4), yel)
                add('sh_' + k, frustum(0.005, 0.004, -0.05, 0, 4), yel)
            return
        d = self.DEF[kind]
        s = self.s = d['s']
        sheep = kind == 'pecora'
        cow = kind == 'mucca'
        body = flat_mat('manto_' + kind, d['c'], d['rough'])
        dark = flat_mat('scuro_' + kind, d['dark'], 0.7)
        add('body', sphere(0.15 * s, d['bsx'], 1.8, d['bsz'] * (1.15 if cow else 1.0)), body)
        add('neck', frustum(0.06 * s * (1.4 if cow else 1), 0.045 * s, 0, 0.26 * s * (0.7 if cow else 1), 8), body if not sheep else dark)
        add('head', frustum(0.05 * s, 0.035 * s, 0, 0.18 * s, 8), dark if sheep else body)
        if cow:
            add('head', frustum(0.034 * s, 0.03 * s, 0.17 * s, 0.2 * s, 8), dark)
            for sx in (1, -1):
                add('head', _seg(Vector((0, 0, 0)), Vector((sx * 0.07, 0.01, 0.03)), 0.008), flat_mat('corna', (0.85, 0.8, 0.65), 0.5),
                    Matrix.Translation((sx * 0.03, 0.0, 0.02)))
            add('tail', frustum(0.01, 0.008, -0.3 * s, 0, 5), body)
        if kind == 'cervo':
            for sx in (1, -1):
                add('head', merge(_seg(Vector((0, 0, 0)), Vector((sx * 0.08, -0.02, 0.14)), 0.006), _seg(Vector((sx * 0.05, -0.01, 0.08)), Vector((sx * 0.1, 0.03, 0.12)), 0.005)),
                    flat_mat('palco', (0.55, 0.45, 0.32), 0.6), Matrix.Translation((sx * 0.02, -0.03, 0.02)))
        th = 1.6 if cow else 1.0
        L = 0.17 * s if cow else 0.22 * s
        for k in ('fr', 'fl', 'br', 'bl'):
            add('th_' + k, frustum(0.025 * s / 0.8 * th, 0.018 * s / 0.8 * th, -L, 0, 6), body if not sheep else dark)
            add('sh_' + k, frustum(0.016 * s / 0.8 * th, 0.013 * s / 0.8 * th, -L, 0, 6), body if cow else dark)

    def pose(self, root, anim, f):
        s = self.s
        R = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
        T = Matrix.Translation
        A, nod = {}, -40
        if anim == 'walk':
            ph = f / FRAMES['walk'] * 2 * math.pi
            a = math.sin(ph) * 25
            A = {'fr': a, 'bl': a, 'fl': -a, 'br': -a}
            nod = -50
        elif anim == 'idle':
            nod = -100 if self.kind in ('pecora', 'mucca') else -45
        J = {'root': root}
        if self.kind == 'gallina':
            J['body'] = root @ T((0, 0, 0.11 + (0.008 if anim == 'walk' and f % 2 else 0)))
            J['neck'] = J['body'] @ T((0, 0.05, 0.03)) @ R(-20 if anim != 'idle' else -70)
            J['head'] = J['neck'] @ T((0, 0.01, 0.06))
            for k, x in (('fr', 0.025), ('fl', -0.025)):
                J['th_' + k] = J['body'] @ T((x, 0, -0.04)) @ R(A.get(k, 0) * 1.2)
                J['sh_' + k] = J['th_' + k] @ T((0, 0, -0.06))
            for p in self.parts:
                p.ob.matrix_world = J[p.joint] @ p.local
            return
        cow = self.kind == 'mucca'
        leg = 0.17 * s if cow else 0.22 * s
        J['body'] = root @ T((0, 0, (0.36 * s if cow else 0.44 * s) + (0.02 if self.kind == 'pecora' else 0)))
        if cow:
            J['neck'] = J['body'] @ T((0, 0.24 * s, 0.04 * s)) @ R(-72 + (nod + 40) * 0.25)
            J['head'] = J['neck'] @ T((0, 0, 0.16 * s)) @ R(-55 + (nod + 40) * 0.3)
        else:
            J['neck'] = J['body'] @ T((0, 0.22 * s, 0.05 * s)) @ R(-30 + (nod + 40) * 0.6)
            J['head'] = J['neck'] @ T((0, 0, 0.26 * s)) @ R(-75 + (nod + 40) * 0.3)
        J['tail'] = J['body'] @ T((0, -0.26 * s, 0.06 * s)) @ R(-10)
        for k, (x, y) in (('fr', (0.06, 0.18)), ('fl', (-0.06, 0.18)), ('br', (0.06, -0.18)), ('bl', (-0.06, -0.18))):
            a = A.get(k, 0)
            J['th_' + k] = J['body'] @ T((x * s, y * s, -0.04 * s)) @ R(a)
            J['sh_' + k] = J['th_' + k] @ T((0, 0, -leg)) @ R(-abs(a) * 0.5)
        for p in self.parts:
            p.ob.matrix_world = J[p.joint] @ p.local


# ------------------------------------------------------------------ direzioni e resa
def heading(d):
    """direzione schermo d (0..7) -> angolo di rotazione attorno a Z (radianti) per una figura che guarda +Y locale"""
    a = math.pi / 2 + d * math.pi / 4        # angolo sullo schermo (y verso il basso)
    sx, sy = math.cos(a), math.sin(a)
    # schermo -> piano di gioco (u, v) -> Blender (X = u, Y = -v)
    du = (sx / 32.0 + sy / 16.0) / 2.0
    dv = (sy / 16.0 - sx / 32.0) / 2.0
    X, Y = du, -dv
    return math.atan2(Y, X) - math.pi / 2


def make_man(spec, TM, rider, organic, O):
    """persone: dati CC0 di MakeHuman (gg_human) salvo GG_UMANI=skin (corpi Skin) o figure semplici"""
    import os as _os
    if not organic:
        return Figure(spec, TM, rider=rider)
    if _os.environ.get('GG_UMANI', 'mpfb') == 'mpfb':
        import gg_human as GH
        return GH.HFigure(spec, TM, rider=rider, **spec.get('corpo', {}))
    return O.OFigure(spec, TM, rider=rider)


def lowest_z():
    """quota del punto più basso delle mesh visibili (deformate dall'armatura)"""
    dg = bpy.context.evaluated_depsgraph_get()
    mz = 1e9
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.get('gg_ground') or o.hide_render:
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = o.matrix_world
        for v in me.vertices:
            z = (mw @ v.co).z
            if z < mz:
                mz = z
        ev.to_mesh_clear()
    return mz if mz < 1e8 else 0.0


def ground_clamp():
    """solleva tutta la figura in modo che il punto più basso stia a quota 0 (per le cadute)"""
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.get('gg_ground')]
    bpy.context.view_layer.update()
    mz = min((o.matrix_world @ Vector(c)).z for o in obs for c in o.bound_box)
    if abs(mz) > 1e-4:
        T = Matrix.Translation((0, 0, -mz + 0.005))
        for o in obs:
            o.matrix_world = T @ o.matrix_world


def add_martello(man):
    """martello da carpentiere medievale (manico di legno, testa di ferro con bocca quadra e penna a granchio) nella
    mano destra, nascosto fuori dall'azione 'build'.  Restituisce (oggetti dell'attrezzo di sempre, oggetti del martello)."""
    old = [p.ob for p in man.parts if p.joint == 'hand_r']
    n0 = len(man.parts)
    # sistema della mano: manico lungo +Y (in avanti a braccio disteso), bocca verso -Z; inclinato di -30 gradi sul polso
    L = Euler((math.radians(-30), 0, 0)).to_matrix().to_4x4() @ Matrix.Translation((0, 0, -0.005))
    wood, iron = M_wood(), M_iron()
    hb = frustum(0.0075, 0.0095, -0.03, 0.17, 6)          # manico (~20 cm in scala del gioco: leggibile negli sprite)
    for v in hb.verts:
        v.co = Vector((v.co.x, v.co.z, v.co.y))             # asse Z -> asse Y
    man.add('hand_r', hb, wood, L)
    man.add('hand_r', cube(-0.013, 0.150, -0.050, 0.013, 0.178, 0.0), iron, L, smooth=False)     # bocca (verso -Z)
    man.add('hand_r', cube(-0.017, 0.146, -0.062, 0.017, 0.182, -0.048), iron, L, smooth=False)  # faccia battente
    man.add('hand_r', cube(-0.010, 0.152, 0.0, 0.010, 0.176, 0.040), iron, L, smooth=False)      # penna a granchio
    man.add('hand_r', cube(-0.009, 0.150, 0.036, 0.009, 0.170, 0.052), iron, L @ Matrix.Translation((0, -0.004, 0)), smooth=False)
    new = [p.ob for p in man.parts[n0:]]
    for ob in new:
        ob.hide_render = ob.hide_viewport = True
    return old, new


def add_trasporto(man, anims):
    """carriola di legno a una ruota (con legna, pietra o minerale d'oro), gerla di vimini sulla schiena, cesta sulla testa
    su un cercine di stoffa.  Restituisce {azione: [oggetti]}; tutti nascosti finché non serve la loro azione."""
    R = lambda x, y=0, z=0: Euler((math.radians(x), math.radians(y), math.radians(z))).to_matrix().to_4x4()
    T = Matrix.Translation
    wood = flat_mat('legno_carriola', (0.40, 0.27, 0.15), 0.85)
    wood2 = flat_mat('legno_carriola_scuro', (0.28, 0.18, 0.10), 0.9)
    iron = M_iron()
    vimini = flat_mat('vimini', (0.62, 0.46, 0.25), 0.9)
    out = {}

    def piece(key, joint, bm, mat, local, smooth=False):
        n0 = len(man.parts)
        man.add(joint, bm, mat, local, smooth)
        out.setdefault(key, []).extend(p.ob for p in man.parts[n0:])

    cart = [a for a in anims if a.startswith('carriola')]
    if cart:
        # sistema della carriola: origine alle impugnature, asse +Y lungo le stanghe, inclinato di 'ang' verso il basso
        # in modo che la ruota tocchi terra (impugnature all'altezza delle mani della posa, ruota r = 0,10)
        gy, gz, Ls, h0, rw = 0.19, 0.40, 0.70, 0.045, 0.10
        ang = 0.0
        for _ in range(40):
            ang = math.asin(max(-1.0, min(1.0, (gz - rw - h0 * math.cos(ang)) / Ls)))
        Mc = T((0, gy, gz)) @ R(-math.degrees(ang))
        parts = []
        for sx in (1, -1):
            # stanghe: dalle impugnature fino al mozzo, un po' convergenti
            parts.append((_seg(Vector((sx * 0.105, 0.0, 0.0)), Vector((sx * 0.06, Ls + 0.02, 0.0)), 0.014), wood))
            # gamba di riposo
            parts.append((_seg(Vector((sx * 0.095, 0.24, -0.005)), Vector((sx * 0.10, 0.22, -0.20)), 0.009), wood2))
        # cassa di tavole sopra le stanghe
        parts.append((cube(-0.115, 0.30, 0.012, 0.115, 0.62, 0.024), wood))                 # fondo
        parts.append((cube(-0.12, 0.30, 0.012, -0.105, 0.62, 0.11), wood))                  # fianchi
        parts.append((cube(0.105, 0.30, 0.012, 0.12, 0.62, 0.11), wood))
        parts.append((cube(-0.12, 0.29, 0.012, 0.12, 0.305, 0.10), wood))                   # sponda dietro
        parts.append((cube(-0.12, 0.615, 0.012, 0.12, 0.63, 0.14), wood))                   # sponda davanti, più alta
        # ruota piena di tavole con il cerchione di ferro, sotto la punta delle stanghe
        wl = frustum(rw, rw, -0.016, 0.016, 16)
        for v in wl.verts:
            v.co = Vector((v.co.z, v.co.x, v.co.y))                                           # asse della ruota: X
        rim = frustum(rw + 0.006, rw + 0.006, -0.012, 0.012, 16)
        for v in rim.verts:
            v.co = Vector((v.co.z, v.co.x, v.co.y))
        hub = _seg(Vector((-0.07, 0, 0)), Vector((0.07, 0, 0)), 0.012)
        axle = T((0, Ls, -h0))
        for bm_, m_ in parts:
            for a in cart:
                b2 = bm_.copy()
                piece(a, 'root', b2, m_, Mc)
        for a in cart:
            piece(a, 'root', rim.copy(), iron, Mc @ axle)
            piece(a, 'root', hub.copy(), iron, Mc @ axle)
            piece(a, 'root', wl.copy(), wood2, Mc @ axle)
        # il carico
        rr = random.Random(7)
        for a in cart:
            res = a.split('_', 1)[1]
            if res == 'legna':
                bark = flat_mat('corteccia', (0.30, 0.21, 0.13), 0.95)
                for k, (x, z) in enumerate([(-0.07, 0.05), (0.0, 0.05), (0.07, 0.05), (-0.035, 0.105), (0.035, 0.105), (0.0, 0.155)]):
                    lg = _seg(Vector((x, 0.30, z)), Vector((x + rr.uniform(-0.01, 0.01), 0.63, z)), 0.03)
                    piece(a, 'root', lg, bark, Mc)
                    for yy in (0.29, 0.635):      # tagli chiari dei ciocchi
                        piece(a, 'root', _seg(Vector((x, yy, z)), Vector((x, yy + 0.006, z)), 0.026), flat_mat('legno_taglio', (0.72, 0.56, 0.36), 0.8), Mc)
            elif res == 'pietra':
                st = flat_mat('pietra_squadrata', (0.66, 0.63, 0.56), 0.85)
                for x, y, z in [(-0.06, 0.37, 0.025), (0.06, 0.37, 0.025), (-0.06, 0.47, 0.025), (0.06, 0.47, 0.025), (-0.06, 0.565, 0.025), (0.06, 0.565, 0.025),
                                (0.0, 0.42, 0.095), (0.0, 0.53, 0.095)]:
                    piece(a, 'root', cube(x - 0.05, y - 0.045, z, x + 0.05, y + 0.045, z + 0.065), st, Mc)
            else:
                ore = flat_mat('minerale', (0.30, 0.27, 0.24), 0.9)
                gold = flat_mat('pepite', (1.0, 0.70, 0.22), 0.3, metal=1.0)
                for k in range(11):
                    x, y = rr.uniform(-0.08, 0.08), rr.uniform(0.34, 0.59)
                    z = 0.03 + (0.06 if k > 6 else 0.0)
                    rk = rr.uniform(0.028, 0.042)
                    piece(a, 'root', sphere(rk, rr.uniform(0.8, 1.3), rr.uniform(0.8, 1.2), 0.75, (x, y, z + rk * 0.6), 1), ore, Mc)
                for k in range(9):
                    x, y = rr.uniform(-0.07, 0.07), rr.uniform(0.36, 0.57)
                    piece(a, 'root', sphere(0.021, 1, 1, 0.8, (x, y, 0.125 + rr.uniform(-0.01, 0.02)), 1), gold, Mc, smooth=True)
    if 'cesta' in anims:
        # gerla di vimini a tronco di cono sulla schiena, legata al busto, colma del raccolto
        g = frustum(0.055, 0.095, -0.16, 0.16, 14)
        Lg = T((0, -0.135, 0.0)) @ R(-8)
        piece('cesta', 'torso', g, vimini, Lg, smooth=True)
        for z in (-0.08, 0.0, 0.08):
            rz = 0.055 + (z + 0.16) / 0.32 * 0.04 + 0.003
            piece('cesta', 'torso', frustum(rz, rz, z - 0.006, z + 0.006, 14), flat_mat('vimini_scuro', (0.40, 0.28, 0.14), 0.9), Lg, smooth=True)
        for k, (x, y, c) in enumerate([(-0.04, 0.0, (0.80, 0.62, 0.20)), (0.035, 0.02, (0.33, 0.45, 0.16)), (0.0, -0.035, (0.42, 0.16, 0.30)),
                                       (0.03, -0.03, (0.80, 0.62, 0.20)), (-0.025, 0.035, (0.33, 0.45, 0.16))]):
            piece('cesta', 'torso', sphere(0.033, 1, 1, 0.8, (x, y, 0.165), 1), flat_mat('raccolto_%d' % k, c, 0.8), Lg, smooth=True)
        # cinghie sulle spalle (davanti e sopra)
        for sx in (1, -1):
            piece('cesta', 'torso', cube(sx * 0.05 - 0.012, -0.11, 0.10, sx * 0.05 + 0.012, 0.075, 0.115), flat_mat('cinghia', (0.25, 0.16, 0.09), 0.8), T((0, 0, 0.11)))
    if 'cesta_testa' in anims:
        # cesta tonda sulla testa, sopra il cercine (anello di stoffa arrotolata)
        top = getattr(man, 'head_top', 0.125) + 0.012
        piece('cesta_testa', 'head', frustum(0.05, 0.05, top, top + 0.016, 14), flat_mat('cercine', (0.82, 0.76, 0.62), 0.9), T((0, 0.0, 0.0)), smooth=True)
        piece('cesta_testa', 'head', frustum(0.07, 0.092, top + 0.014, top + 0.085, 16), vimini, Matrix.Identity(4), smooth=True)
        piece('cesta_testa', 'head', frustum(0.094, 0.094, top + 0.078, top + 0.09, 16), flat_mat('vimini_scuro', (0.40, 0.28, 0.14), 0.9), Matrix.Identity(4), smooth=True)
        for k, (x, y, c) in enumerate([(-0.04, 0.0, (0.80, 0.62, 0.20)), (0.04, 0.015, (0.33, 0.45, 0.16)), (0.0, -0.04, (0.42, 0.16, 0.30)),
                                       (0.0, 0.04, (0.80, 0.62, 0.20)), (0.0, 0.0, (0.33, 0.45, 0.16))]):
            piece('cesta_testa', 'head', sphere(0.032, 1, 1, 0.8, (x, y, top + 0.09), 1), flat_mat('raccolto_%d' % k, c, 0.8), Matrix.Identity(4), smooth=True)
    for obs in out.values():
        for ob in obs:
            ob.hide_render = ob.hide_viewport = True
    return out


def render_unitset(j, out_dir, done_fn, samples=24):
    """costruisce l'unità una volta e rende tutte le direzioni e i fotogrammi; salta quelli già fatti"""
    import os, time
    t = j['type']
    spec = UNITS[t]
    TM = get_mat('squadra')
    figs = []
    horse = None
    animal = None
    import os as _os
    organic = _os.environ.get('GG_UNITA_SEMPLICI') != '1'
    if organic:
        import gg_organic as O
    machine = None
    if spec.get('ship'):
        import gg_navi as GN_
        machine = GN_.Ship(t, TM)
        animal = machine
    elif spec.get('machine'):
        import gg_machines as GM_
        machine = GM_.Machine(t, TM)
        animal = machine
    elif 'animal' in spec:
        import gg_quat as GQ
        import gg_fauna as GF
        qk = {'mucca': 'bue', 'cervo': 'cervo', 'lupo': 'lupo', 'volpe': 'volpe'}.get(spec['animal'])
        if organic and GF.available(spec['animal']):
            animal = GF.FAnimal(spec['animal'])
        elif organic and qk and GQ.available(qk):
            animal = GQ.QAnimal(qk)
        else:
            animal = O.make_animal(spec['animal']) if organic else Animal(spec['animal'])
    elif 'horse' in spec:
        import gg_quat as GQ
        if organic and GQ.available('cavallo'):
            light = sum(spec['horse']) > 1.8
            horse = GQ.QAnimal('cavallo_bianco' if light else 'cavallo', None if light else spec['horse'], TM, spec.get('bard'))
        else:
            horse = O.OHorse(spec, TM) if organic else Horse(spec, TM)
        rider = make_man(dict(spec['rider'], _tipo=t), TM, True, organic, O if organic else None)
    else:
        man = make_man(dict(spec, _tipo=t), TM, False, organic, O if organic else None)
    results = []
    tools = add_martello(man) if ('build' in j['anims'] and not horse and animal is None) else None
    trasp = add_trasporto(man, j['anims']) if (any(a in TRASPORTO for a in j['anims']) and not horse and animal is None) else None
    lift_build = {}
    for anim in j['anims']:
        if tools:
            # il martello c'è solo mentre costruisce o ripara; nelle altre azioni l'attrezzo di sempre (zappa)
            for ob in tools[0]:
                ob.hide_render = ob.hide_viewport = (anim == 'build')
            for ob in tools[1]:
                ob.hide_render = ob.hide_viewport = (anim != 'build')
        if trasp:
            # carriole e ceste: l'oggetto della sua azione; la zappa resta posata (mani occupate)
            for k, obs in trasp.items():
                for ob in obs:
                    ob.hide_render = ob.hide_viewport = (anim != k)
            if anim in TRASPORTO and tools:
                for ob in tools[0]:
                    ob.hide_render = ob.hide_viewport = True
        for f in range(FRAMES[anim]):
            for d in range(NDIRS):
                sid = 'u_%s_%s_%d_d%d' % (t, anim, f, d)
                if done_fn(sid):
                    continue
                t0 = time.time()
                base = Matrix.Rotation(heading(d), 4, 'Z')

                def do_pose(lift):
                    L = Matrix.Translation((0, 0, lift))
                    root = die_root(base, f) if anim == 'die' and not horse and not animal else base
                    if machine:
                        machine.pose(L @ base, anim, f)
                    elif animal is not None and animal.__class__.__name__ in ('QAnimal', 'FAnimal'):
                        animal.pose(L @ base, anim, f)
                    elif animal:
                        if anim == 'die':
                            root = base @ Euler((0, math.radians(K([30, 65, 88], f, 'die')), 0)).to_matrix().to_4x4()
                        animal.pose(L @ root, 'idle' if anim == 'die' else anim, f)
                    elif horse:
                        hroot = base
                        if horse.__class__.__name__ == 'QAnimal':
                            saddle = horse.pose(L @ hroot, anim if anim != 'attack' else 'idle', f)
                        else:
                            if anim == 'die':
                                hroot = base @ Euler((0, math.radians(K([20, 55, 85], f, 'die')), 0)).to_matrix().to_4x4()
                            saddle = horse.pose(L @ hroot, 'idle' if anim == 'die' else anim, f)
                        w = spec['rider'].get('weapon')
                        P = man_pose(w, 'idle' if anim in ('walk', 'die') else anim, f, riding=True)
                        if anim == 'die':
                            # il cavaliere scivola di fianco dalla sella mentre il cavallo cade
                            fe = K([0.0, 1.0, 2.0], f, 'die')
                            saddle = saddle @ Matrix.Translation((0.06 * fe, 0, -0.03 * fe)) @ Euler((0, math.radians(K([0, 50, 88], f, 'die')), 0)).to_matrix().to_4x4()
                            P.update({'sh_r': 60 + 40 * fe, 'sh_l': 50 + 40 * fe, 'el_r': 30, 'el_l': 30, 'nod': -10})
                        rider.pose(saddle, P)
                    else:
                        w = spec.get('weapon')
                        P = man_pose(w, 'idle' if anim == 'die' else anim, f)
                        if anim == 'die':
                            fe = K([0.0, 1.0, 2.0], f, 'die')
                            a1 = min(fe, 1.0); a2 = max(0.0, fe - 1.0)
                            # prima cedono le ginocchia e il busto si accascia in avanti, poi il corpo va a terra all'indietro
                            P.update({'sh_r': 30 + 70 * a2, 'sh_l': 25 + 65 * a2, 'el_r': 40 - 10 * a2, 'el_l': 45 - 10 * a2,
                                      'hip_r': 85 * a1 - 55 * a2, 'hip_l': 75 * a1 - 45 * a2, 'kn_r': -115 * a1 + 75 * a2, 'kn_l': -105 * a1 + 65 * a2,
                                      'lean': 40 * a1 - 35 * a2, 'nod': -10 + 30 * a1 - 15 * a2, 'bob': -0.10 * a1 + 0.10 * a2})
                        man.pose(L @ root, P)
                do_pose(0.0)
                if anim == 'die' and not spec.get('ship'):
                    mz = lowest_z()
                    do_pose(-mz + 0.004)
                elif anim == 'build':
                    # in ginocchio: ginocchio e piede a terra; quota presa dalla prima posa e tenuta fissa (niente sobbalzi)
                    if 'lift' not in lift_build:
                        lift_build['lift'] = -lowest_z() + 0.004
                    do_pose(lift_build['lift'])
                png = os.path.join(out_dir, sid + '.png')
                meta = C.frame_and_render(png, out_dir, sid, pad=4, meta={'anchor_logical': (0.0, 0.0)})
                meta.update({'id': sid, 'kind': 'unit', 'type': t, 'anim': anim, 'frame': f, 'dir': d, 'render_s': round(time.time() - t0, 1), 'gen': GEN})
                C.write_meta(os.path.join(out_dir, sid + '.json'), meta)
                for ob in [o for o in bpy.context.scene.objects if o.type == 'CAMERA']:
                    bpy.data.objects.remove(ob)
                print('FATTO', sid, meta['w'], 'x', meta['h'], '%.1fs' % meta['render_s'], flush=True)
                results.append(sid)
    return results
