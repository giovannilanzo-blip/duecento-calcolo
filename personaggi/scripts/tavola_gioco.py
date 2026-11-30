# -*- coding: utf-8 -*-
"""
TAVOLA DEI PERSONAGGI DEL GIOCO (lotto A, 30/11/2026): una figura della tavola 2 del vestiario (approvata il 25/11),
resa con la camera isometrica del gioco (elevazione 30 gradi, luce del pomeriggio, ombra raccolta dal suolo, Cycles come gli
sprite attuali) in cinque direzioni e nei colori di due comuni, piu' quattro fasi del cammino Mixamo.
  blender -b -P tavola_gioco.py -- --figura contadino --fazioni firenze,siena --out <cartella assoluta> [--scala 6]
Variabili d'ambiente: GG_HD_ORIG (cartella che contiene cc0/mpfb2/estratto/data), MOVIMENTI (cartella con gli FBX).
Uscite: <figura>_<fazione>_d<k>.png, <figura>_<fazione>_passo<k>.png, <figura>.json (misure dei piedi, tempi).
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


# Colori dei comuni (research/colori-fazioni.md e regola del 25/11: casacca intera nel colore del comune,
# calze in un colore che spezza e che differisce dagli altri comuni)
FAZIONI = {
    'firenze': {'nome': 'Firenze', 'casacca': '#b3262a', 'calze': '#2f4a2c'},   # rosso robbia, calze verde scuro
    'siena': {'nome': 'Siena', 'casacca': '#2a2522', 'calze': '#e6dfcc'},       # nero noce di galla, calze bianco lana
}
def _con_braccio_lungo_il_fianco(costruttore, gomito=16.0):
    """costruisce la figura con il braccio che regge l'attrezzo disteso lungo il fianco (gomito appena piegato)"""
    def f():
        orig = K.posa_vestizione
        def posa(fig, *a, **kw):
            kw['gomito_presa'] = gomito
            return orig(fig, *a, **kw)
        K.posa_vestizione = posa
        try:
            return costruttore()
        finally:
            K.posa_vestizione = orig
    return f


def _balestriere():
    """balestra portata abbassata lungo il fianco destro: teniere in giu' con la staffa verso terra, arco nel piano
    avanti-indietro, lontano dalle gambe e dal turcasso"""
    orig = K.balestra
    K.balestra = lambda fig, side='r', **kw: orig(fig, side, d=Vector((0.16, 0.06, -1.0)), asse=Vector((0.0, 1.0, 0.0)))
    try:
        return _con_braccio_lungo_il_fianco(S1.balestriere)()
    finally:
        K.balestra = orig


def _contadino():
    """zappa stretta nel pugno con il braccio lungo il fianco; il manico sporge 30 cm sotto la mano (non 40),
    cosi' la lama resta sopra il suolo anche nel cammino"""
    orig = K.asta
    def asta(fig, side, mat, lung, sotto, *a, **kw):
        if kw.get('nome') == 'zappa_manico':
            sotto = 0.30
        return orig(fig, side, mat, lung, sotto, *a, **kw)
    K.asta = asta
    try:
        return _con_braccio_lungo_il_fianco(S1.contadino)()
    finally:
        K.asta = orig


FIGURE = {'contadino': _contadino, 'contadina': S1.contadina, 'fante': S1.fante, 'balestriere': _balestriere}
# ossa del braccio che regge l'attrezzo: dopo ogni posa Mixamo tornano alla posa di costruzione, cosi' l'attrezzo
# conserva lo stesso orientamento rispetto al corpo in tutte le direzioni e non oscilla nel cammino
BRACCIO = ('clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r')


def salva_braccio(fig, lati=('r',)):
    """posa di costruzione del braccio (o dei bracci) che reggono gli attrezzi; per il fante anche il sinistro, che porta lo scudo"""
    nomi = {n[:-1] + s for n in BRACCIO for s in lati}
    dita = ('index_', 'middle_', 'ring_', 'pinky_', 'thumb_')
    return {b.name: b.matrix_basis.copy() for b in fig.arm.pose.bones
            if b.name in nomi or (b.name[-1] in lati and b.name[-2] == '_' and b.name.startswith(dita))}


def blocca_braccio(fig, salvate):
    pb = fig.arm.pose.bones
    for n, m in salvate.items():
        pb[n].matrix_basis = m
    bpy.context.view_layer.update()
CAMMINO = {'contadino': '07_walking_a.fbx', 'contadina': '07_walking_a.fbx', 'fante': '07_walking_a.fbx',
           'balestriere': '07_walking_a.fbx'}
RIPOSO = '10_idle_breathing.fbx'
C = K.C
S = int(arg('--scala', '6'))                       # pixel di resa per pixel logico (2 = scala del gioco)
LARGO, ALTO = 1.5, 1.875                            # riquadro in unita' del gioco (1 BU = 1 casella; uomo = 0,86 BU)
BACK = Vector((math.cos(math.radians(30)) * math.sqrt(0.5), -math.cos(math.radians(30)) * math.sqrt(0.5), 0.5))
AZ0 = math.atan2(BACK.y, BACK.x)                    # azimut della camera del gioco


def scena():
    C.reset_scene()
    sc = C.setup_render(samples=int(arg('--campioni', '32')), threads=os.cpu_count() or 4)
    sole = C.setup_world()
    sc.render.resolution_x = int(round(LARGO * C.PX1 * S))
    sc.render.resolution_y = int(round(ALTO * C.PX1 * S))
    cd = bpy.data.cameras.new('cam'); cd.type = 'ORTHO'; cd.sensor_fit = 'HORIZONTAL'; cd.ortho_scale = LARGO
    cd.clip_start = 0.1; cd.clip_end = 400
    cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    return sc, cam, sole, sole.rotation_euler.copy()


def inquadra(cam, sole, rot0, theta, centro):
    """camera del gioco ruotata attorno alla figura: theta = 0 la vede di fronte (la figura guarda +Y);
    il sole ruota insieme alla camera, quindi la luce resta quella degli sprite del gioco"""
    h = Vector((-math.sin(theta), math.cos(theta), 0.0))
    d = Vector((h.x * BACK.xy.length, h.y * BACK.xy.length, BACK.z))
    cam.location = centro + d * 80.0
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    yaw = math.atan2(h.y, h.x) - AZ0
    sole.rotation_euler = (Matrix.Rotation(yaw, 4, 'Z') @ rot0.to_matrix().to_4x4()).to_euler()


def piede_minimo(fig):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = fig.body.evaluated_get(dg)
    me = ev.to_mesh()
    z = min((fig.body.matrix_world @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return z


def nascondi_nuovi(prima):
    for o in bpy.data.objects:
        if o.name not in prima:
            o.hide_render = True


def rendi(sc, path):
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    out = arg('--out'); assert out and os.path.isabs(out)
    os.makedirs(out, exist_ok=True)
    nome = arg('--figura')
    fazioni = arg('--fazioni', 'firenze,siena').split(',')
    mov = os.environ.get('MOVIMENTI', '')
    sc, cam, sole, rot0 = scena()
    info = {'figura': nome, 'scala': S, 'fazioni': fazioni, 'viste': [], 'passi': [], 'tempi': {}}
    for fz in fazioni:
        t0 = time.time()
        S1.GIOCO['casacca'], S1.GIOCO['calze'] = FAZIONI[fz]['casacca'], FAZIONI[fz]['calze']
        # scudo con l'arme del comune: giglio rosso in campo bianco per Firenze, balzana (troncato d'argento e di nero) per Siena
        _scudo = K.scudo.__wrapped__ if hasattr(K.scudo, '__wrapped__') else K.scudo
        if fz == 'siena':
            def _scudo_siena(fig_, side='l', **kw):
                kw.setdefault('campo', K.immagine('balzana', 'balzana.png', 0.6))
                return _scudo(fig_, side, **kw)
            _scudo_siena.__wrapped__ = _scudo
            K.scudo = _scudo_siena
        else:
            K.scudo = _scudo
        fig = FIGURE[nome]()
        braccio = {} if nome == 'contadina' else salva_braccio(fig, ('r', 'l') if nome == 'fante' else ('r',))
        for c in sc.collection.children:
            c.hide_render = (c != fig.coll)
        # posa di riposo dal movimento Mixamo (respiro), se disponibile; altrimenti resta la posa di vestizione
        if mov and os.path.exists(os.path.join(mov, RIPOSO)):
            prima = set(bpy.data.objects.keys())
            clip = MC.Clip(os.path.join(mov, RIPOSO)); nascondi_nuovi(prima)
            rt = MC.Retarget(fig, clip)
            rt.apply(rt.solve(clip.duration * 0.5)); bpy.context.view_layer.update(); blocca_braccio(fig, braccio)
        zmin = piede_minimo(fig)
        for k, gradi in enumerate((0, 45, 90, 135, 180)):
            inquadra(cam, sole, rot0, math.radians(gradi), Vector((0.0, 0.0, 0.62)))
            p = os.path.join(out, '%s_%s_d%d.png' % (nome, fz, k))
            rendi(sc, p)
            info['viste'].append({'file': os.path.basename(p), 'fazione': fz, 'gradi': gradi, 'piede_z': round(zmin, 4)})
        # dettaglio a scala doppia, di fronte e di profilo, solo per la prima fazione
        if fz == fazioni[0]:
            rx, ry = sc.render.resolution_x, sc.render.resolution_y
            sc.render.resolution_x, sc.render.resolution_y = rx * 2, ry * 2
            for gradi in (0, 90):
                inquadra(cam, sole, rot0, math.radians(gradi), Vector((0.0, 0.0, 0.62)))
                rendi(sc, os.path.join(out, '%s_%s_dettaglio%d.png' % (nome, fz, gradi)))
            sc.render.resolution_x, sc.render.resolution_y = rx, ry
        # cammino: quattro fasi di un ciclo, viste di tre quarti; solo per la prima fazione
        if fz == fazioni[0] and mov and os.path.exists(os.path.join(mov, CAMMINO[nome])):
            prima = set(bpy.data.objects.keys())
            clip = MC.Clip(os.path.join(mov, CAMMINO[nome])); nascondi_nuovi(prima)
            rt = MC.Retarget(fig, clip)
            T = clip.duration
            for k in range(4):
                M = rt.solve(T * k / 4.0)
                rt.apply(M); bpy.context.view_layer.update(); blocca_braccio(fig, braccio)
                # piede d'appoggio sul suolo: il bacino scende (o sale) finche' il piede piu' basso torna alla quota del riposo
                dz = piede_minimo(fig) - zmin
                M = rt.solve(T * k / 4.0, root_off=Vector((0.0, 0.0, -dz)))
                rt.apply(M); bpy.context.view_layer.update(); blocca_braccio(fig, braccio)
                pv = M['pelvis'].translation
                inquadra(cam, sole, rot0, math.radians(60), Vector((pv.x, pv.y, 0.62)))
                p = os.path.join(out, '%s_%s_passo%d.png' % (nome, fz, k))
                rendi(sc, p)
                info['passi'].append({'file': os.path.basename(p), 'piede_z': round(piede_minimo(fig), 4)})
        info['tempi'][fz] = round(time.time() - t0, 1)
        info.setdefault('capi', {})[fz] = S1.CAPI.get(nome, [])
        for o in list(fig.coll.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(fig.coll)
        print('FIGURA %s %s: %.1f s' % (nome, fz, info['tempi'][fz]), flush=True)
    with open(os.path.join(out, nome + '.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print('FATTO', json.dumps(info, ensure_ascii=False), flush=True)


main()
