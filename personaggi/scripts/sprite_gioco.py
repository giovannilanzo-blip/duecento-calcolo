# -*- coding: utf-8 -*-
"""
SPRITE DEL GIOCO, LOTTO A (approvato il 30/11/2026 con la tavola 2): rende un'unita' nel formato di hd/raw
(u_<tipo>_<azione>_<fotogramma>_d<direzione>.png con le maschere _obj, _team, _herald, _shadow e il .json), con la camera,
la luce e l'inquadratura di gg_common.frame_and_render, cioe' le stesse degli sprite attuali.
  blender -b -P sprite_gioco.py -- --tipo contadino --out <cartella assoluta> [--azioni idle,walk] [--dirs 5]
Metodo della tavola 2: corpo MakeHuman e vesti approvate (sfilata.py); casacca nel colore del giocatore (maschera G),
calze nel primo colore della civilta' (maschera P), scudo con lo stemma dipinto dal gioco; movimenti Mixamo
(cartella MOVIMENTI); nel riposo e nel cammino il braccio che regge l'attrezzo resta nella posa di costruzione;
nelle azioni l'attrezzo e' orientato lungo l'avambraccio o fra le due mani; piedi d'appoggio alla quota del riposo.
"""
import sys, os, math, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ['SFILATA_LIB'] = '1'
import bpy
from mathutils import Vector, Matrix
import capi as K
import sfilata as S1
import mocap as MC

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(k, d=None):
    return argv[argv.index(k) + 1] if k in argv else d


C = K.C
U = K.U
FRAMES = {'idle': 4, 'walk': 8, 'attack': 6, 'work': 6, 'die': 6, 'build': 6}
MOV = os.environ.get('MOVIMENTI', '')

# --- colori del gioco: segnaposto che diventano materiali con maschera (gg_common.team_mat) ---
_stoffa = S1.stoffa


def stoffa_gioco(colore, trama='lana', scala=None):
    if colore == '__G__':
        return C.team_mat('G')
    if colore == '__S__':
        # calze nel primo colore araldico della civilta' (P): in Firenze e Siena il secondo colore coincide con quello
        # della casacca, mentre il primo (chiaro) spezza la figura come nella tavola 2
        return C.team_mat('P')
    return _stoffa(colore, trama, scala)


S1.stoffa = stoffa_gioco
S1.GIOCO['casacca'], S1.GIOCO['calze'] = '__G__', '__S__'
_scudo = K.scudo
K.scudo = lambda fig, side='l', **kw: _scudo(fig, side, **dict(kw, campo=C.shield_mat()))


# --- figure (prese della tavola 2) ---
def braccio_lungo(costruttore, gomito=16.0):
    def f():
        orig = K.posa_vestizione
        K.posa_vestizione = lambda fig, *a, **kw: orig(fig, *a, **dict(kw, gomito_presa=gomito))
        try:
            return costruttore()
        finally:
            K.posa_vestizione = orig
    return f


def contadino():
    orig = K.asta
    def asta(fig, side, mat, lung, sotto, *a, **kw):
        return orig(fig, side, mat, lung, 0.30 if kw.get('nome') == 'zappa_manico' else sotto, *a, **kw)
    K.asta = asta
    try:
        return braccio_lungo(S1.contadino)()
    finally:
        K.asta = orig


def balestriere():
    orig = K.balestra
    K.balestra = lambda fig, side='r', **kw: orig(fig, side, d=Vector((0.16, 0.06, -1.0)), asse=Vector((0.0, 1.0, 0.0)))
    try:
        return braccio_lungo(S1.balestriere)()
    finally:
        K.balestra = orig


def contadina():
    """la contadina della tavola non ha attrezzi: la zappa compare soltanto nel lavoro e nell'attacco"""
    orig = K.posa_vestizione
    K.posa_vestizione = lambda fig, *a, **kw: orig(fig, *a, **dict(kw, presa=('r',), gomito_presa=16.0))
    try:
        fig = S1.contadina()
    finally:
        K.posa_vestizione = orig
    n0 = set(bpy.data.objects.keys())
    oa = K.asta
    K.asta = lambda fig_, side, mat, lung, sotto, *a, **kw: oa(fig_, side, mat, lung, 0.30, *a, **kw)
    try:
        K.zappa(fig, 'r')
    finally:
        K.asta = oa
    fig.solo_lavoro = [bpy.data.objects[n] for n in bpy.data.objects.keys() if n not in n0]
    return fig


# tipo del gioco -> (costruttore, attrezzo, movimenti per azione)
TIPI = {
    'contadino': (contadino, 'zappa', {'attack': '47_fendente_due_mani.fbx', 'work': '17_zappa.fbx', 'build': '20_costruire_ginocchio.fbx', 'die': '26_morte_indietro.fbx'}),
    'contadina': (contadina, 'zappa', {'attack': '47_fendente_due_mani.fbx', 'work': '17_zappa.fbx', 'build': '20_costruire_ginocchio.fbx', 'die': '26_morte_indietro.fbx'}),
    'milite': (S1.fante, 'lancia', {'attack': '29_attacco_lancia.fbx', 'die': '32_morte_soldato.fbx'}),
    'balestriere': (balestriere, 'balestra', {'attack': '31_balestra.fbx', 'die': '32_morte_soldato.fbx'}),
}
AZIONI = {'contadino': ['idle', 'walk', 'attack', 'die', 'work', 'build'], 'contadina': ['idle', 'walk', 'attack', 'die', 'work', 'build'],
          'milite': ['idle', 'walk', 'attack', 'die'], 'balestriere': ['idle', 'walk', 'attack', 'die']}
MOV_BASE = {'idle': '10_idle_breathing.fbx', 'walk': '07_walking_a.fbx'}
# nome degli oggetti dell'attrezzo e direzione dell'asse rispetto alla quale si orienta
ATTREZZO = {'zappa': ('zappa', 'due_mani_alto'), 'lancia': ('lancia', 'avambraccio'), 'balestra': ('balestra', 'due_mani')}


def heading(d):
    a = math.pi / 2 + d * math.pi / 4
    sx, sy = math.cos(a), math.sin(a)
    du = (sx / 32.0 + sy / 16.0) / 2.0
    dv = (sy / 16.0 - sx / 32.0) / 2.0
    return math.atan2(-dv, du) - math.pi / 2


def assicura_aov(fig):
    """ogni materiale della figura (soltanto della figura: il suolo raccoglie le ombre e non deve coprire) scrive la
    copertura (AOV 'obj' = 1), come i materiali di gg_common"""
    mats = {s.material for o in fig.coll.objects if o.type == 'MESH' for s in o.material_slots if s.material}
    for m in mats:
        if not m.use_nodes or m.get('gg_aov_ok'):
            continue
        nt = m.node_tree
        if any(n.type == 'OUTPUT_AOV' and getattr(n, 'aov_name', '') == 'obj' for n in nt.nodes):
            m['gg_aov_ok'] = 1
            continue
        x = nt.nodes.new('ShaderNodeOutputAOV'); x.aov_name = 'obj'
        try:
            x.inputs['Value'].default_value = 1.0
        except Exception:
            pass
        m['gg_aov_ok'] = 1


def piede_minimo(fig, oggetti=None):
    dg = bpy.context.evaluated_depsgraph_get()
    obs = oggetti or [fig.body]
    z = 1e9
    for o in obs:
        if o.hide_render:
            continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        for v in me.vertices:
            z = min(z, (o.matrix_world @ v.co).z)
        ev.to_mesh_clear()
    return z


def visibili(fig):
    return [o for o in fig.coll.objects if o.type == 'MESH' and not o.hide_render]


def main():
    out = arg('--out'); assert out and os.path.isabs(out)
    os.makedirs(out, exist_ok=True)
    tipo = arg('--tipo')
    costr, attrezzo, mov_az = TIPI[tipo]
    azioni = arg('--azioni', ','.join(AZIONI[tipo])).split(',')
    ndirs = int(arg('--dirs', '5'))
    C.reset_scene()
    C.setup_render(samples=int(arg('--campioni', '24')), threads=os.cpu_count() or 4)
    C.setup_world()
    sc0 = bpy.context.scene
    sc0.render.use_motion_blur = False      # le pose cambiano a mano fra una resa e l'altra: niente scie
    fig = costr()
    sc = bpy.context.scene
    arm = fig.arm
    # perno comune: le direzioni si ottengono ruotando il perno, cosi' armatura e vesti non imparentate ruotano insieme
    # (ruotare la sola armatura deformerebbe in modo sbagliato le vesti che non ne sono figlie)
    perno = bpy.data.objects.new('perno', None); sc.collection.objects.link(perno)
    for o in list(fig.coll.objects):
        if o.parent is None:
            o.parent = perno
    pb = arm.pose.bones
    lati = ('r', 'l') if tipo == 'milite' else ('r',)
    dita = ('index_', 'middle_', 'ring_', 'pinky_', 'thumb_')
    braccio = {b.name: b.matrix_basis.copy() for b in pb
               if (b.name[-1] in lati and b.name[-2] == '_' and (b.name[:-2] in ('clavicle', 'upperarm', 'lowerarm', 'hand') or b.name.startswith(dita)))}
    pref, modo = ATTREZZO[attrezzo]
    tool = [o for o in fig.coll.objects if o.name.startswith(pref)]
    # asse dell'attrezzo nel sistema della mano (posa di costruzione): verso «alto» dell'asta o verso la staffa
    Mh0 = (arm.matrix_world @ pb['hand_r'].matrix).to_3x3()
    d0 = Vector((0.16, 0.06, -1.0)).normalized() if attrezzo == 'balestra' else Vector((0, 0, 1))
    asse_mano = Mh0.inverted() @ d0
    lat_mano = Mh0.inverted() @ Vector((0, 1, 0)) if attrezzo == 'balestra' else None
    solo_lavoro = getattr(fig, 'solo_lavoro', [])
    zmin_rif = piede_minimo(fig)
    clips = {}
    assicura_aov(fig)
    fatti = []
    for az in azioni:
        nome = mov_az.get(az) or MOV_BASE.get(az)
        if not nome or not os.path.exists(os.path.join(MOV, nome)):
            print('SALTO', az, nome, flush=True); continue
        if nome not in clips:
            prima = set(bpy.data.objects.keys())
            clips[nome] = MC.Clip(os.path.join(MOV, nome))
            for o in bpy.data.objects:
                if o.name not in prima:
                    o.hide_render = True
        clip = clips[nome]
        rt = MC.Retarget(fig, clip)
        for o in solo_lavoro:
            o.hide_render = az not in ('work', 'attack')
        T = clip.duration
        nf = FRAMES[az]
        for f in range(nf):
            # cicli (riposo, cammino, lavoro, costruzione): fotogrammi su un ciclo intero; azioni singole: dall'inizio alla fine
            t = T * f / nf if az in ('idle', 'walk', 'work', 'build') else T * (0.15 + 0.85 * f / (nf - 1))
            perno.rotation_euler = (0.0, 0.0, 0.0); bpy.context.view_layer.update()
            M = rt.solve(t, loop=az in ('idle', 'walk', 'work', 'build'))
            rt.apply(M); bpy.context.view_layer.update()
            if az in ('idle', 'walk'):
                for n, m in braccio.items():
                    pb[n].matrix_basis = m
                bpy.context.view_layer.update()
            elif tool and not tool[0].hide_render and az != 'die':
                # attrezzo orientato: lungo l'avambraccio (lancia) o fra le due mani (zappa, balestra)
                hr = pb['hand_r'].head.copy(); hl = pb['hand_l'].head.copy()
                if modo != 'avambraccio' and (hr - hl).length < 0.05:
                    modo_f = 'avambraccio'                 # mani vicine (impugnatura a due mani di una spada): lungo l'avambraccio
                else:
                    modo_f = modo
                if attrezzo == 'lancia':
                    want = Vector((0.0, 1.0, -0.12)).normalized()   # affondo: la punta in avanti, appena verso il basso
                elif modo_f == 'avambraccio':
                    want = (pb['hand_r'].head - pb['lowerarm_r'].head).normalized()
                elif modo_f == 'due_mani_alto':
                    want = (hr - hl).normalized()
                    if want.z < 0:
                        want = -want                       # il manico sale verso l'alto, la lama scende verso il suolo
                else:
                    want = (hl - hr).normalized()          # balestra: la staffa verso la mano sinistra, in avanti
                R = pb['hand_r'].matrix.to_3x3()
                cur = (R @ asse_mano).normalized()
                Q = cur.rotation_difference(want).to_matrix()
                if lat_mano is not None:
                    lat = (Q @ R @ lat_mano)
                    lat_w = want.cross(Vector((0, 0, 1)))
                    if lat_w.length > 1e-4:
                        lat_w.normalize(); lat = lat - want * lat.dot(want)
                        if lat.length > 1e-4:
                            Q = lat.normalized().rotation_difference(lat_w).to_matrix() @ Q
                h = pb['hand_r'].head.copy()
                pb['hand_r'].matrix = Matrix.Translation(h) @ (Q @ R).to_4x4()
                bpy.context.view_layer.update()
            # quota: piede d'appoggio al riposo; nella morte il punto piu' basso del corpo al suolo
            if az == 'die':
                dz = piede_minimo(fig, visibili(fig)) - 0.004
            else:
                dz = piede_minimo(fig) - zmin_rif
            if abs(dz) > 1e-4:
                pb['pelvis'].matrix = Matrix.Translation((0, 0, -dz)) @ pb['pelvis'].matrix
                bpy.context.view_layer.update()
            for d in range(ndirs):
                perno.rotation_euler = (0.0, 0.0, heading(d))
                bpy.context.view_layer.update()
                sid = 'u_%s_%s_%d_d%d' % (tipo, az, f, d)
                t0 = time.time()
                meta = C.frame_and_render(os.path.join(out, sid + '.png'), out, sid, pad=4, meta={'anchor_logical': (0.0, 0.0)})
                meta.update({'id': sid, 'kind': 'unit', 'type': tipo, 'anim': az, 'frame': f, 'dir': d,
                             'render_s': round(time.time() - t0, 1), 'gen': 'lottoA'})
                C.write_meta(os.path.join(out, sid + '.json'), meta)
                for ob in [o for o in sc.objects if o.type == 'CAMERA']:
                    bpy.data.objects.remove(ob)
                fatti.append(sid)
        print('AZIONE', tipo, az, nf, 'fotogrammi', flush=True)
    print('FATTO', tipo, len(fatti), 'sprite', flush=True)


main()
