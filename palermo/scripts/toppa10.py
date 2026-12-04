# -*- coding: utf-8 -*-
"""
Correzioni dopo il foglio di controllo del piano 10 (2/12/2026), sulla scena già arricchita palermo10.blend:
  - fianco nord e absidi della Cattedrale liberi: le case istanziate che entravano nel muro della navata nord si tolgono
    (fascia libera di circa 14 m, come una strada attorno alla chiesa);
  - alberi coperti da superfici di appoggio che la prima fase non conosceva: si riappoggiano sulla superficie visibile;
  - cielo: più nuvole bianche e azzurro più pieno verso l'orizzonte.
  blender -b palermo10.blend -P toppa10.py -- <uscita.blend>
"""
import sys, os, math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]
sc = bpy.context.scene
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arricchisci10 as A


def log(*a):
    print('TOPPA', *a, flush=True)


def gruppo(o):
    return A.gruppo_istanze(o)


def libera_cattedrale():
    c = bpy.data.objects['cattedrale']
    Mi = c.matrix_world.inverted()
    sx = c.scale.x; sy = c.scale.y
    x0, x1 = -20.0 / sx, 30.0 + 20.0 / sx
    y0, y1 = -30.0, 80.0 + 6.0 + 20.0 / sy
    tot = 0
    for o in list(sc.objects):
        if o.type != 'MESH' or not o.name.startswith('ist_citta_'):
            continue
        g = gruppo(o) or ''
        if not g.startswith(('g_casa', 'g_torre', 'g_chiesa')):
            continue
        me = o.data
        via = []
        for v in me.vertices:
            p = Mi @ (o.matrix_world @ v.co)
            if x0 < p.x < x1 and y0 < p.y < y1:
                via.append(v.index)
        if via:
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.verts[i] for i in via], context='VERTS')
            bm.to_mesh(me); bm.free(); me.update()
            tot += len(via)
            log('cattedrale: %s, %d case tolte attorno alla chiesa' % (o.name, len(via)))
    # case a corte e altri edifici non istanziati che toccano la fascia libera
    for o in list(sc.objects):
        if o.type != 'MESH' or not o.name.startswith(('casa_corte', 'fondaco', 'chiesetta', 'loggia')) or o.hide_render:
            continue
        if any(c.name.startswith(('prototipi', 'g_', 'g1_')) for c in o.users_collection):
            continue
        cs = [Mi @ (o.matrix_world @ Vector(v)) for v in o.bound_box]
        cx0 = min(p.x for p in cs); cx1 = max(p.x for p in cs); cy0 = min(p.y for p in cs); cy1 = max(p.y for p in cs)
        if cx1 > x0 and cx0 < x1 and cy1 > y0 and cy0 < y1:
            o.hide_render = True; o.hide_viewport = True; tot += 1
            log('cattedrale: %s nascosta (toccava la fascia libera)' % o.name)
    log('cattedrale: %d edifici istanziati tolti dalla fascia libera attorno ai fianchi e alle absidi' % tot)


def alberi_coperti():
    """per ogni albero: se una superficie di qualunque oggetto non istanziato (escluse case, chiese, monumenti) sta sopra la
    base dell'albero entro 3 m, l'albero sale su quella superficie"""
    fig = set()
    for c in bpy.data.collections:
        if any(o.type == 'ARMATURE' for o in c.objects):
            fig |= {o.name for o in c.objects}
    obs = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render and not o.name.startswith(('ist_', 'aria', 'taglio', 'mare', 'acqua', 'saie', 'nave', 'barca'))
           and o.name not in fig and not o.name.startswith(A.SUOLO_NOMI) and len(o.data.polygons) > 0
           and not any(c.name.startswith(('prototipi', 'g_', 'g1_')) for c in o.users_collection)]
    dg = bpy.context.evaluated_depsgraph_get()
    T = []
    for o in obs:
        oe = o.evaluated_get(dg); me = oe.to_mesh(); M = np.array(o.matrix_world)
        co_ = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co_); co_ = co_.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        T.append((o.name, BVHTree.FromPolygons([Vector(v) for v in co_], [tuple(p.vertices) for p in me.polygons])))
        oe.to_mesh_clear()
    per = {}
    n = 0
    for o in list(sc.objects):
        if o.type != 'MESH' or not o.name.startswith('ist_'):
            continue
        g = gruppo(o) or ''
        if not (g.startswith(A.ALBERI) or g.startswith('g1_')):
            continue
        me = o.data
        co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        for i in range(len(co)):
            p = Vector(co[i])
            best = None
            chi = None
            for nm_, t in T:
                h = t.ray_cast(Vector((p.x, p.y, p.z + 3.0)), Vector((0, 0, -1)), 3.0)
                if h[0] is not None and h[0].z > p.z + 0.05 and (best is None or h[0].z > best):
                    best = h[0].z; chi = nm_
            if best is not None:
                co[i][2] = best - 0.12; n += 1
                per[chi] = per.get(chi, 0) + 1
        me.vertices.foreach_set('co', co.ravel()); me.update()
    log('alberi: %d alberi riappoggiati su superfici che li coprivano: %s' % (n, ', '.join('%s %d' % kv for kv in sorted(per.items(), key=lambda x: -x[1])[:25])))


def nuvole():
    w = sc.world; nt = w.node_tree
    for nd in nt.nodes:
        if nd.bl_idname == 'ShaderNodeValToRGB':
            el = nd.color_ramp.elements
            if len(el) == 2 and abs(el[0].position - 0.62) < 1e-3:
                el[0].position = float(os.environ.get('PA_NUV0', '0.53')); el[1].position = float(os.environ.get('PA_NUV1', '0.70'))
                log('cielo: soglia delle nuvole da 0,62-0,78 a %.2f-%.2f' % (el[0].position, el[1].position))
        if nd.bl_idname == 'ShaderNodeMapRange' and abs(nd.inputs['From Max'].default_value - 0.10) < 1e-3:
            nd.inputs['From Max'].default_value = 0.05
            log('cielo: nuvole visibili già poco sopra l\'orizzonte')


def puntini_vicini():
    """il terreno dipinge gli agrumeti lontani come puntini scuri di circa 2 m; dove il terreno affiora in città e vicino
    alla camera i puntini sembravano buchi neri nel prato: ora svaniscono entro 350-800 m dalla camera"""
    m = bpy.data.materials.get('terreno_pa2')
    if m is None:
        log('terreno: materiale non trovato'); return
    N, L = m.node_tree.nodes, m.node_tree.links
    k = 0
    for nd in list(N):
        if nd.bl_idname == 'ShaderNodeMath' and nd.operation == 'MULTIPLY' and abs(nd.inputs[1].default_value - 0.85) < 1e-4 and not nd.inputs[1].is_linked:
            cd = N.new('ShaderNodeCameraData')
            mr = N.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
            mr.inputs['From Min'].default_value = 350.0; mr.inputs['From Max'].default_value = 800.0
            L.new(cd.outputs['View Distance'], mr.inputs['Value'])
            mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = 0.85
            L.new(mr.outputs['Result'], mm.inputs[0])
            L.new(mm.outputs[0], nd.inputs[1])
            k += 1
    log('terreno: puntini degli agrumeti lontani sfumati vicino alla camera (%d nodi)' % k)


def nuova_camera():
    """4/12/2026 sera (Giovanni): volo piu' veloce con il giro a 60 m/s. La camera e' salvata gia' animata nella scena con il
    percorso lento da 46,1 s; se P10_DUR e' indicato si ricostruisce con piano10 (P10_VG, P10_DUR) e si rifa' la messa a fuoco."""
    if not os.environ.get('P10_DUR'):
        return
    os.environ.setdefault('PA_PIANO', '10'); os.environ.setdefault('PA_FINE', 'cala8')
    import scena4 as S4
    old = bpy.data.objects.get('camera')
    if old is not None:
        cd = old.data; bpy.data.objects.remove(old, do_unlink=True)
        if cd is not None and cd.users == 0:
            bpy.data.cameras.remove(cd)
    co = S4.build_camera()
    nf = S4.traccia()['nf']
    sc.frame_start = 0; sc.frame_end = nf - 1
    A.fuoco()
    log('camera: percorso nuovo di %d fotogrammi (giro a %s m/s, %s s)' % (nf, os.environ.get('P10_VG'), os.environ.get('P10_DUR')))


def bifora_a_filo():
    """4/12/2026 (Giovanni): sfarfallio nella bifora del Palazzo dei Normanni. La muratura di chiusura dell'arcata cieca ha la
    faccia esterna esattamente sul piano della facciata (x locale = 0) e le due superfici si contendono gli stessi pixel; la
    faccia si porta 2 cm in fuori, una sporgenza invisibile che toglie l'ambiguita' di profondita'."""
    o = bpy.data.objects.get('bifora')
    if o is None:
        log('bifora: oggetto non trovato'); return
    n = 0
    for v in o.data.vertices:
        if abs(v.co.x) < 1e-4:
            v.co.x = 0.02; n += 1
    o.data.update()
    log('bifora: %d vertici della chiusura portati 2 cm fuori dal filo della facciata' % n)


if __name__ == '__main__':
    nuova_camera()
    puntini_vicini()
    libera_cattedrale()
    alberi_coperti()
    nuvole()
    bifora_a_filo()
    bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True, copy=True)
    log('SALVATO', OUT, os.path.getsize(OUT) // 1048576, 'MB')
