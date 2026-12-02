# -*- coding: utf-8 -*-
"""
Arricchimento del volo su Palermo, piano 10 (2/12/2026), con le regole approvate da Giovanni il 1/12 sera e senza IA.
Si esegue sul PC dopo la costruzione (scena4.py --build con PA_PIANO=10) e salva una copia impacchettata per la resa:
  blender -b palermo4.blend -P arricchisci10.py -- <uscita.blend> [--salta figure,fori,...]
Fasi:
  suolo   alberi, case istanziate e oggetti appoggiati al suolo vero: raggi verticali sulla mesh del terreno (la quota
          analitica usata nella costruzione non coincide con i triangoli della griglia di 45 m, da cui gli alberi sospesi);
          misura finale dello scarto fra la base di ogni albero e il suolo sotto di esso;
  fori    porte e finestre come fori veri nelle case di dettaglio, nelle chiese, nelle torri e nella Cattedrale: ogni vano
          dipinto diventa un taglio booleano profondo con mazzetta di pietra e fondo scuro (interno appena visibile);
  pietre  conci di arenaria, calce chiara, coppi, lastricato e terra con trame fotografiche Poly Haven (CC0);
  figure  popolani sul Cassaro e sullo spiazzo della Cattedrale e davanti al Palazzo, con passo corretto (ciclo esatto
          della camminata, anello 0) e piedi d'appoggio fermi;
  aria    volume d'aria leggero attorno alla Cattedrale (raggi di sole), profondità di campo moderata con messa a fuoco al
          centro del quadro.
"""
import sys, os, math, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0]
SALTA = set(argv[argv.index('--salta') + 1].split(',')) if '--salta' in argv else set()
HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.environ.get('PA_PH', r'D:\Duecento\02 Video\scene2\palermo\ph')
sc = bpy.context.scene
T0 = time.time()


def log(*a):
    print('ARR %5.0fs' % (time.time() - T0), *a, flush=True)


# ====================================================================== suolo
SUOLO_NOMI = ('terreno', 'suolo_citta', 'cassaro', 'spalto', 'appezzamenti', 'argini', 'oreto', 'spiazzo', 'piazza_', 'cornice_')
# il Palazzo e la bifora restano dove sono: lo zoom finale a 220 mm mira a quella finestra
FISSI = ('palazzo', 'bifora', 'stanza', 'imposta', 'luce')
ESCLUSI = ('mare', 'acqua', 'nave', 'camera', 'cam_', 'sole', 'banchina', 'saie', 'aria', 'pendici', 'pt_', 'ist_', 'sp_')


def suoli():
    return [o for o in sc.objects if o.type == 'MESH' and o.name.startswith(SUOLO_NOMI) and not o.hide_render]


_BVH = []


def prepara_bvh():
    dg = bpy.context.evaluated_depsgraph_get()
    _BVH.clear()
    for o in suoli():
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        M = o.matrix_world
        vs = [M @ v.co for v in me.vertices]
        fs = [tuple(p.vertices) for p in me.polygons]
        if fs:
            _BVH.append((o.name, BVHTree.FromPolygons(vs, fs)))
        oe.to_mesh_clear()
    log('suolo: %d superfici di appoggio (%s)' % (len(_BVH), ', '.join(n for n, _ in _BVH)))


def zsuolo(x, y, z0=900.0):
    """quota della superficie di appoggio più alta sotto (x, y): raggio verticale dall'alto"""
    best = None
    for n, t in _BVH:
        hit = t.ray_cast(Vector((x, y, z0)), Vector((0, 0, -1)), 2000.0)
        if hit[0] is not None and (best is None or hit[0].z > best):
            best = hit[0].z
    return best


def gruppo_istanze(o):
    md = next((m for m in o.modifiers if m.type == 'NODES'), None)
    if md is None or md.node_group is None:
        return None
    for n in md.node_group.nodes:
        if n.bl_idname == 'GeometryNodeCollectionInfo':
            c = n.inputs['Collection'].default_value
            return c.name if c else None
    return None


ALBERI = ('g_palma', 'g_palma_far', 'g_agrume', 'g_agrume_far', 'g_olivo')


def olivi_in_punti():
    """gli olivi delle pendici nascevano da una dispersione sulla superficie «pendici_olivi» (griglia di 90 m, diversa dai
    triangoli del terreno): si trasformano in punti espliciti, poi appoggiati al suolo come gli altri alberi"""
    o = bpy.data.objects.get('pendici_olivi')
    if o is None:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    per = {}
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original == o:
            ob = inst.instance_object.original
            M = inst.matrix_world
            loc, rot, scl = M.decompose()
            per.setdefault(ob.name, []).append((loc.x, loc.y, loc.z, scl.z, rot.to_euler().z, scl.x / max(scl.z, 1e-6)))
    import paesaggio as PA
    pc = bpy.data.collections.get('prototipi') or sc.collection
    n = 0
    for nome, pts in per.items():
        cn = 'g1_' + nome
        c = bpy.data.collections.get(cn)
        if c is None:
            c = bpy.data.collections.new(cn)
            try:
                pc.children.link(c)
            except Exception:
                pass
            c.objects.link(bpy.data.objects[nome])
        PA.instances_at('olivi_' + nome, cn, pts)
        n += len(pts)
    for md in list(o.modifiers):
        o.modifiers.remove(md)
    o.hide_render = True; o.hide_viewport = True
    log('olivi delle pendici: %d alberi in punti espliciti, superficie di dispersione nascosta' % n)


def salda():
    prepara_bvh()
    olivi_in_punti()
    stat = {}
    for o in list(sc.objects):
        if o.type != 'MESH' or not o.name.startswith('ist_'):
            continue
        g = gruppo_istanze(o)
        if g is None:
            continue
        me = o.data
        if 'sc' not in me.attributes:
            continue
        nv = len(me.vertices)
        co = np.zeros(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        scl = np.zeros(nv, np.float32); me.attributes['sc'].data.foreach_get('value', scl)
        M = o.matrix_world
        albero = g.startswith(ALBERI) or g.startswith('g1_')
        sp = []
        for i in range(nv):
            w = M @ Vector(co[i])
            if albero:
                zs = zsuolo(w.x, w.y)
                if zs is None:
                    continue
                zn = zs - 0.12 * float(scl[i])          # il tronco entra di qualche centimetro nel suolo
            else:
                # casa o torre: la base scende alla quota più bassa del suolo sotto la pianta (fondazione interrata a monte)
                r = 5.0 * float(scl[i])
                zz = [zsuolo(w.x + dx, w.y + dy) for dx, dy in ((0, 0), (r, r), (-r, r), (r, -r), (-r, -r))]
                zz = [z for z in zz if z is not None]
                if not zz:
                    continue
                zn = min(zz) - 0.15
            sp.append(abs(w.z - zn))
            co[i][2] = zn - M.translation.z
        me.vertices.foreach_set('co', co.ravel()); me.update()
        if sp:
            stat[o.name] = (len(sp), max(sp), float(np.mean(sp)))
    for k, (n, mx, md) in sorted(stat.items()):
        log('suolo: %-28s %6d punti, spostamento massimo %.2f m, medio %.2f m' % (k, n, mx, md))
    # oggetti singoli (mura, torri, porte, case a corte, monumenti, giardini, mulini): nessun tratto della base sospeso
    nfix = 0; nok = 0
    for o in list(sc.objects):
        if o.type != 'MESH' or o.hide_render or o.name.startswith(SUOLO_NOMI) or o.name.startswith(ESCLUSI):
            continue
        if any(c.name.startswith(('prototipi', 'g_', 'g1_')) for c in o.users_collection):
            continue
        if o.parent is not None or len(o.data.vertices) < 4:
            continue
        if o.name.startswith(FISSI):
            continue
        M = np.array(o.matrix_world)
        nv = len(o.data.vertices)
        co = np.zeros(nv * 3, np.float32); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        W = co @ M[:3, :3].T + M[:3, 3]
        zmin = W[:, 2].min()
        base = W[W[:, 2] < zmin + 0.35]
        if len(base) > 160:
            base = base[::max(1, len(base) // 160)]
        gaps = []
        for v in base:
            zs = zsuolo(float(v[0]), float(v[1]))
            if zs is not None:
                gaps.append(float(v[2]) - zs)
        if not gaps:
            continue
        g = max(gaps)
        if g > 0.04:
            if g < 6.0:
                o.location.z -= g + 0.06
                nfix += 1
                log('suolo: %-30s base sospesa di %.2f m, abbassato' % (o.name, g))
            else:
                log('suolo: %-30s base sospesa di %.2f m, NON corretto (dislivello troppo forte)' % (o.name, g))
        else:
            nok += 1
    log('suolo: %d oggetti abbassati, %d già appoggiati' % (nfix, nok))


def misura_alberi(track=None, raggio=700.0):
    """scarto fra la base di ogni albero vicino alla traiettoria e il suolo sotto di esso (raggio verticale)"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    prepara_bvh()
    sc_ = []
    nomi = set()
    for c in bpy.data.collections:
        if c.name.startswith(ALBERI) or c.name.startswith('g1_'):
            nomi |= {o.name for o in c.objects}
    for inst in dg.object_instances:
        if not inst.is_instance or inst.instance_object.original.name not in nomi:
            continue
        p = inst.matrix_world.translation
        if track is not None and np.min(np.hypot(track[:, 0] - p.x, track[:, 1] - p.y)) > raggio:
            continue
        zs = zsuolo(p.x, p.y)
        if zs is not None:
            sc_.append(p.z - zs)
    a = np.array(sc_)
    if len(a):
        log('MISURA alberi entro %.0f m dalla traiettoria: %d alberi, base-suolo min %.3f m, max %.3f m, sospesi oltre 2 cm: %d' %
            (raggio, len(a), a.min(), a.max(), int((a > 0.02).sum())))
    return a


# ====================================================================== fori veri
def fori(nomi_coll=('g_casa_det', 'g_chiesa', 'g_torre'), extra=('cattedrale', 'torre_campanaria')):
    obs = []
    for cn in nomi_coll:
        c = bpy.data.collections.get(cn)
        if c:
            obs += [o for o in c.objects if o.type == 'MESH']
    obs += [o for o in sc.objects if o.type == 'MESH' and o.name.startswith('casa_corte') and o.data.users >= 1]
    for n in extra:
        if n in bpy.data.objects:
            obs.append(bpy.data.objects[n])
    fatti = set()
    m_int = bpy.data.materials.new('vano_interno'); m_int.use_nodes = True
    b = m_int.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.035, 0.028, 0.022, 1); b.inputs['Roughness'].default_value = 1.0
    m_maz = bpy.data.materials.get('tufo_l') or bpy.data.materials.get('tufo')
    tot = 0
    for o in obs:
        if o.data.name in fatti:
            continue
        fatti.add(o.data.name)
        me = o.data
        iv = [i for i, m in enumerate(me.materials) if m and m.name.startswith('vano')]
        if not iv:
            continue
        bm = bmesh.new(); bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        isol = [f for f in bm.faces if f.material_index in iv and all(len(e.link_faces) == 1 for e in f.edges) and f.calc_area() > 0.05]
        if not isol:
            bm.free(); continue
        altre = [f for f in bm.faces if f not in set(isol)]
        tv = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in altre]) if altre else None
        cut = bmesh.new()
        n_ok = 0
        for f in isol:
            n = f.normal.copy()
            c = f.calc_center_median()
            if tv is None:
                continue
            # il vano dipinto sta 1-2 cm davanti al muro: il muro si trova dalla parte interna, a pochi centimetri
            hin = tv.ray_cast(c, -n, 0.05)[0] is not None
            hout = tv.ray_cast(c, n, 0.05)[0] is not None
            if hout and not hin:
                n = -n
            elif hin == hout:
                continue                                    # vano non appoggiato a un muro (grata, telo): resta dipinto
            zmin = min(v.co.z for v in f.verts)
            prof = 1.4 if zmin < 0.6 else 0.7               # porte e botteghe più profonde delle finestre
            pts = [v.co.copy() for v in f.verts]
            A = [cut.verts.new(p + n * 0.06) for p in pts]
            B = [cut.verts.new(p - n * prof) for p in pts]
            k = len(pts)
            try:
                fa = cut.faces.new(A); fb = cut.faces.new(B[::-1])
                fa.material_index = 0; fb.material_index = 1
                for i in range(k):
                    j = (i + 1) % k
                    s = cut.faces.new((A[i], B[i], B[j], A[j])); s.material_index = 0
            except ValueError:
                continue
            n_ok += 1
        bmesh.ops.recalc_face_normals(cut, faces=cut.faces)
        # i vani dipinti si tolgono: al loro posto resta il foro
        bmesh.ops.delete(bm, geom=isol, context='FACES')
        bm.to_mesh(me); bm.free()
        cm = bpy.data.meshes.new('taglio_' + o.name); cut.to_mesh(cm); cut.free()
        cm.materials.append(m_maz); cm.materials.append(m_int)
        co = bpy.data.objects.new('taglio_' + o.name, cm); sc.collection.objects.link(co)
        co.matrix_world = o.matrix_world.copy()
        md = o.modifiers.new('fori', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = co
        md.solver = 'EXACT'; md.material_mode = 'TRANSFER'
        try:
            md.use_hole_tolerant = True; md.use_self = False
        except Exception:
            pass
        dg = bpy.context.evaluated_depsgraph_get()
        oe = o.evaluated_get(dg)
        nm = bpy.data.meshes.new_from_object(oe)
        nf0 = len(me.polygons)
        o.modifiers.remove(md)
        if len(nm.polygons) < nf0 * 0.5:
            log('fori: %s, booleano sospetto (%d facce invece di %d), lascio i vani dipinti' % (o.name, len(nm.polygons), nf0))
            bpy.data.meshes.remove(nm)
        else:
            me_old = o.data
            for oo in [x for x in bpy.data.objects if x.data == me_old]:
                oo.data = nm
            tot += n_ok
        bpy.data.objects.remove(co); bpy.data.meshes.remove(cm)
        log('fori: %-24s %3d aperture forate' % (o.name, n_ok))
    log('fori: %d aperture vere in %d prototipi ed edifici' % (tot, len(fatti)))


# ====================================================================== pietre e calce
def pietre():
    sys.path.insert(0, r'D:\Duecento\prova-foto\repo\volo\scripts')
    import fotoreal_comune as FC
    FC.PH = PH
    regole = [
        # (prefissi dei materiali, trama, metri, forza, rilievo, extra)
        (('tufo_s', 'tufo'), 'large_sandstone_blocks', 2.4, 0.75, 0.8, dict(var_v=0.10, var_h=0.012, sporco=0.3, colature=0.25)),
        (('tufo_l',), 'white_sandstone_bricks', 1.6, 0.55, 0.6, dict(var_v=0.06, sporco=0.15)),
        (('int_pa',), 'plastered_stone_wall', 3.0, 0.45, 0.4, dict(var_v=0.10, var_h=0.01, var_s=0.10, sporco=0.35, colature=0.3, chiaro=0.10)),
        (('coppi',), 'clay_roof_tiles_02', 2.0, 0.6, 0.8, dict(var_v=0.10, chiazze=(0.3, 0.3, (0.62, 0.58, 0.5, 1)))),
        (('selciato',), 'cobblestone_01', 2.5, 0.65, 0.7, dict(sporco=0.0)),
        (('terra_batt',), 'dirt_aerial_02', 8.0, 0.5, 0.3, dict()),
    ]
    n = 0
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.get('ritoccato'):
            continue
        for pref, tex, metri, forza, ril, ex in regole:
            if m.name.startswith(pref) and not (pref == ('tufo_s', 'tufo') and m.name.startswith('tufo_l')):
                try:
                    if FC.ritocca(m, tex, metri, forza, ril, **ex):
                        m['ritoccato'] = 1; n += 1
                except Exception as e:
                    log('pietre: %s non ritoccato (%s)' % (m.name, e))
                break
    log('pietre: %d materiali con trame fotografiche (arenaria, calce, coppi, lastricato, terra)' % n)


# ====================================================================== figure
def ciclo_camminata(C, nome):
    c = C.clip(nome)

    def dist(i, j):
        return sum(1 - abs(L[i].to_quaternion().dot(L[j].to_quaternion())) for L in c.M.values())
    n = c.n
    best = min(range(int(n * 0.6), n), key=lambda j: dist(0, j))
    log('clip %s: %d fotogrammi, miglior chiusura del ciclo al fotogramma %d (scarto %.4f, fine %.4f)' % (nome, n, best, dist(0, best), dist(0, n - 1)))
    return (0.0, best / c.fps)


def figure():
    for p in (r'D:\Duecento\02 Video\vestiario\scripts', r'D:\Duecento\02 Video\apertura\scripts', r'D:\Duecento\02 Video\scene_brevi\scripts'):
        if p not in sys.path:
            sys.path.append(p)
    os.environ['SFILATA_LIB'] = '1'
    import comune as C
    import scena4 as S4
    tr = S4.traccia()
    nf = tr['nf']
    rr = random.Random(1282)
    tr_walk = ciclo_camminata(C, '07_walking_a')
    # posti: lungo il Cassaro davanti alla Cattedrale (a da 300 a 450 m, lato -5..+5 m), sullo spiazzo e davanti al Palazzo
    S = S4.S
    ang_cass = math.degrees(math.atan2(S4.U_S[1], S4.U_S[0]))
    posti = []
    for k in range(14):
        a = rr.uniform(300, 460); l = rr.choice([-4.5, -2.5, 2.5, 4.5]) + rr.uniform(-0.6, 0.6)
        posti.append(('cammina', S(a, l)[0], ang_cass + rr.choice([0, 180]) + rr.uniform(-4, 4)))
    sp = [(322, 16), (432, 28), (427, 60), (316, 48)]
    for k in range(10):
        u, v = rr.random(), rr.random()
        a = (1 - v) * ((1 - u) * sp[0][0] + u * sp[1][0]) + v * ((1 - u) * sp[3][0] + u * sp[2][0])
        l = (1 - v) * ((1 - u) * sp[0][1] + u * sp[1][1]) + v * ((1 - u) * sp[3][1] + u * sp[2][1])
        cam_ = k % 3 == 0
        posti.append(('cammina' if cam_ else 'ferma', S(a, l)[0], (ang_cass + rr.choice([0, 180])) if cam_ else rr.uniform(0, 360)))
    ang_pal = S4.POS['palazzo'][1]
    for k in range(8):
        cam_ = k in (1, 5)
        p = S4.L2W('palazzo', (rr.uniform(20, 70) if cam_ else rr.uniform(4, 90), rr.uniform(-45, -25) if cam_ else rr.uniform(-60, -8)))
        posti.append(('cammina' if cam_ else 'ferma', p, (ang_pal + rr.choice([0, 180])) if cam_ else rr.uniform(0, 360)))
    ruoli = ['popolano', 'popolana', 'mercante', 'popolano', 'contadino', 'popolana', 'facchino', 'contadina']
    attori = []
    prepara_bvh()
    for k, (tipo, p, dgr) in enumerate(posti):
        x, y = float(p[0]), float(p[1])
        z = zsuolo(x, y)
        if z is None:
            continue
        fig = C.civile(ruoli[k % len(ruoli)], 3100 + 17 * k, 'sicilia')
        if fig.coll.name not in [c.name for c in sc.collection.children_recursive]:
            try:
                sc.collection.children.link(fig.coll)
            except Exception:
                pass
        if tipo == 'cammina':
            A = C.AttorePasso(fig, '07_walking_a', x, y, z, dir=dgr, cammina=True, fase=rr.uniform(0, 2), anello=0.0, tratto=tr_walk)
            # la figura parte indietro di metà del tragitto, così passa per il posto scelto a metà del volo
            d = Vector((math.cos(math.radians(dgr)), math.sin(math.radians(dgr)), 0))
            fig.root.location = Vector((x, y, z)) - d * A.v * (nf / 2 / C.FPS) * fig.root.scale.x
        else:
            A = C.Attore(fig, rr.choice(['10_idle_breathing', '61_signore_parla', '60_signore_in_piedi']), x, y, z, dir=dgr, fase=rr.uniform(0, 2))
        attori.append(A)
    C.cuoci_tutti(attori, list(range(0, nf + 1)))
    # ogni figura ferma resta alla quota del suolo; quelle che camminano seguono il pendio del Cassaro fotogramma per fotogramma
    for A in attori:
        if A.v == 0.0:
            continue
        r = A.fig.root
        p0 = r.location.copy()
        for fr in range(0, nf + 1, 6):
            sc.frame_set(fr)
            pel = A.fig.arm.matrix_world @ A.fig.arm.pose.bones['pelvis'].head
            zs = zsuolo(pel.x, pel.y)
            if zs is not None:
                r.location.z = p0.z + (zs - p0.z)
                r.keyframe_insert('location', index=2, frame=fr)
    log('figure: %d (%d camminano con il ciclo esatto, anello 0)' % (len(attori), sum(1 for A in attori if A.v > 0)))
    misura_passo(attori, nf)


def misura_passo(attori, nf):
    """scivolamento del piede d'appoggio: spostamento orizzontale in mm per fotogramma mentre il piede è fermo a terra"""
    peggio = []
    for A in attori[:6]:
        if A.v == 0.0:
            continue
        arm = A.fig.arm
        prev = {}
        sl = []
        for fr in range(int(nf * 0.3), int(nf * 0.3) + 90):
            sc.frame_set(fr)
            for sd in 'lr':
                p = arm.matrix_world @ arm.pose.bones['foot_' + sd].head
                if sd in A.appoggio.get(fr, set()) and sd in prev and prev[sd][1] == fr - 1:
                    d = p - prev[sd][0]; d.z = 0
                    sl.append(d.length * 1000)
                prev[sd] = (p, fr)
        if sl:
            peggio.append((A.fig.coll.name, float(np.median(sl)), float(np.max(sl))))
    for n, md, mx in peggio:
        log('MISURA passo %-22s piede d\'appoggio: mediana %.1f mm/fotogramma, massimo %.1f mm' % (n, md, mx))


# ====================================================================== aria e messa a fuoco
def aria():
    import scena4 as S4
    c = S4.S(372.0, 84.0)[0]
    zc = S4.ZC(c[0], c[1])
    x0, x1, y0, y1 = c[0] - 420, c[0] + 420, c[1] - 420, c[1] + 420
    zt = 70.0
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1.0)
    bmesh.ops.transform(b, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, zc - 10 + zt / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, zt, 1.0)), verts=b.verts)
    me = bpy.data.meshes.new('aria_cattedrale'); b.to_mesh(me); b.free()
    m = bpy.data.materials.new('aria_leggera'); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    for n_ in list(N):
        N.remove(n_)
    out = N.new('ShaderNodeOutputMaterial'); pv = N.new('ShaderNodeVolumePrincipled')
    pv.inputs['Anisotropy'].default_value = 0.5
    pv.inputs['Color'].default_value = (0.84, 0.90, 1.0, 1)
    ge = N.new('ShaderNodeNewGeometry'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(ge.outputs['Position'], sp.inputs[0])
    gz = N.new('ShaderNodeMapRange'); L.new(sp.outputs['Z'], gz.inputs['Value'])
    gz.inputs['From Min'].default_value = zc + 5; gz.inputs['From Max'].default_value = zc + 55
    gz.inputs['To Min'].default_value = float(os.environ.get('PA_ARIA', '0.0018')); gz.inputs['To Max'].default_value = 0.0004
    L.new(gz.outputs['Result'], pv.inputs['Density'])
    L.new(pv.outputs[0], out.inputs['Volume'])
    me.materials.append(m)
    ob = bpy.data.objects.new('aria_cattedrale', me); sc.collection.objects.link(ob)
    ee = sc.eevee
    for k, v in (('use_volumetric_shadows', True), ('volumetric_shadow_samples', 12), ('volumetric_tile_size', '8'),
                 ('volumetric_samples', 40), ('volumetric_start', 1.0), ('volumetric_end', 1200.0), ('volumetric_light_clamp', 0.0)):
        try:
            setattr(ee, k, v)
        except Exception as ex:
            log('eevee volumi: niente', k, ex)
    log('aria: volume leggero di %.0f x %.0f m attorno alla Cattedrale' % (x1 - x0, y1 - y0))


def fuoco():
    """profondità di campo moderata: si mette a fuoco ciò che sta al centro del quadro (raggio lungo l'asse della camera),
    con la distanza levigata nel tempo; diaframma f/5,6 (a 35 mm tutto nitido oltre una ventina di metri, sfocato leggero
    dietro la bifora con il 220 mm)"""
    cam = sc.camera; cd = cam.data
    dg = bpy.context.evaluated_depsgraph_get()
    nf = sc.frame_end + 1
    ds = []
    for f in range(nf):
        sc.frame_set(f)
        M = cam.matrix_world
        o = M.translation; d = (M.to_3x3() @ Vector((0, 0, -1))).normalized()
        hit, loc, *_ = sc.ray_cast(dg, o + d * 2.0, d, distance=20000.0)
        ds.append((loc - o).length if hit else 3000.0)
    ds = np.array(ds)
    k = np.exp(-0.5 * (np.arange(-30, 31) / 12.0) ** 2); k /= k.sum()
    lg = np.convolve(np.pad(np.log(ds), 30, mode='edge'), k, mode='valid')
    cd.dof.use_dof = True; cd.dof.aperture_fstop = float(os.environ.get('PA_FSTOP', '5.6'))
    for f in range(nf):
        cd.dof.focus_distance = float(np.exp(lg[f])); cd.dof.keyframe_insert('focus_distance', frame=f)
    log('fuoco: distanza di messa a fuoco da %.0f a %.0f m, f/%.1f' % (np.exp(lg).min(), np.exp(lg).max(), cd.dof.aperture_fstop))


# ====================================================================== esecuzione
if __name__ == '__main__':
    sys.path.insert(0, HERE)
    os.environ.setdefault('PA_PIANO', '10')
    import scena4 as S4
    trk = np.array(S4.traccia()['pos'])
    import collections
    cnt = collections.Counter(o.name.rstrip('0123456789._') for o in sc.objects)
    log('OGGETTI', ', '.join('%s %d' % kv for kv in sorted(cnt.items())))
    if 'suolo' not in SALTA:
        salda()
    if 'fori' not in SALTA:
        fori()
    if 'pietre' not in SALTA:
        pietre()
    if 'figure' not in SALTA:
        figure()
    if 'aria' not in SALTA:
        aria()
    if 'fuoco' not in SALTA:
        fuoco()
    misura_alberi(trk, 700.0)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True, copy=True)
    log('SALVATO', OUT, os.path.getsize(OUT) // 1048576, 'MB')
