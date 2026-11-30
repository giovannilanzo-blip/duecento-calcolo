# -*- coding: utf-8 -*-
"""
Volo su Termini 2 (27/11/2026): camera unica dal percorso di percorso2.py (schizzo 3), 1280x720, 30 fps, Eevee.
Uso (dentro conlucchetto.sh e guardia.sh), sul file costruito da termini.py:
  blender -b -t 4 termini.blend -P volo2.py -- --camera                       (aggiunge la camera, salva termini_volo2.blend)
  blender -b -t 4 termini_volo2.blend -P volo2.py -- --frames 90,450 --out <cartella ASSOLUTA> [--pct 50]
  blender -b -t 4 termini_volo2.blend -P volo2.py -- --render a b --out <cartella ASSOLUTA>         (riprendibile)
"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector, Matrix
import percorso2 as PC
import termini as TM

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
FPS = PC.FPS
WORK = os.path.dirname(HERE)
BLEND_V = os.path.join(WORK, 'termini_volo2.blend')


def traccia():
    P, tf, tratto, D, L, Sf = PC.percorso(PC.DURATA)
    n = len(P)
    tg = np.array([PC.guarda(s) for s in Sf])
    d = tg - P
    yaw = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); pitch = np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
    yaw = PC.gsmooth(yaw, 6.0); pitch = PC.gsmooth(pitch, 6.0)
    vh = np.linalg.norm(np.gradient(P[:, :2], axis=0), axis=1) * FPS
    om = PC.gsmooth(np.gradient(yaw) * FPS, 12.0)
    RMAX = math.radians(float(os.environ.get('TE_ROLL', '0')))     # 29/11 (Giovanni): inquadratura orizzontale, nessun rollio
    roll = PC.gsmooth(np.clip(0.5 * np.arctan(vh * om / 9.81), -RMAX, RMAX), 12.0)
    lens = np.array([PC.lente(s) for s in Sf])
    # 29/11 (Giovanni): dal secondo 20 zoom lento fino a inquadrare castello e San Calogero, mentre la scena sfuma sulla successiva
    if os.environ.get('TE_ZOOM_T0'):
        t0z = float(os.environ['TE_ZOOM_T0']); fz = float(os.environ.get('TE_ZOOM_F', '50'))
        # 30/11 (Giovanni): lo zoom avviene durante la curva, prima che la camera rallenti; TE_ZOOM_T1 = fine dello zoom
        t1z = float(os.environ.get('TE_ZOOM_T1', tf[-1]))
        w = np.clip((np.asarray(tf) - t0z) / max(t1z - t0z, 1e-6), 0, 1); w = w * w * w * (w * (w * 6 - 15) + 10)
        lens = lens * (1 - w) + fz * w
    out = []
    up = Vector((0, 0, 1))
    for f in range(n):
        fw = Vector((math.cos(pitch[f]) * math.cos(yaw[f]), math.cos(pitch[f]) * math.sin(yaw[f]), math.sin(pitch[f])))
        rt = fw.cross(up).normalized(); u = rt.cross(fw).normalized()
        u2 = u * math.cos(roll[f]) - rt * math.sin(roll[f]); r2 = fw.cross(u2).normalized()
        Mx = Matrix((r2, u2, -fw)).transposed().to_4x4(); Mx.translation = Vector(P[f])
        out.append((Vector(P[f]), Mx.to_quaternion(), lens[f], float(np.linalg.norm(d[f]))))
    sp = np.linalg.norm(np.diff(P, axis=0), axis=1) * FPS
    for f in list(range(0, n, 60)) + [n - 1]:
        print('CAM f%4d t=%.1f pos=(%.0f %.0f %.0f) v=%.1f yaw=%.0f pitch=%.0f roll=%.1f lente=%.0f' % (
            f, tf[f], *P[f], sp[min(f, n - 2)], math.degrees(yaw[f]), math.degrees(pitch[f]), math.degrees(roll[f]), lens[f]), flush=True)
    print('lunghezza %.0f m, durata %.0f s (%d fotogrammi), velocità massima %.1f m/s' % (L, D, n, sp.max()), flush=True)
    return out


def build_camera():
    for nm in ('grano_t6', 'grano_t8', 'vigna_t8', 'sp_grano', 'sp_grano6'):
        o = bpy.data.objects.get(nm) or bpy.data.objects.get('ist_' + nm)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    tr = traccia()
    cd = bpy.data.cameras.new('camera_volo2'); cd.sensor_width = 36.0; cd.clip_start = 0.5; cd.clip_end = 90000.0
    cd.dof.use_dof = False
    co = bpy.data.objects.new('camera_volo2', cd); bpy.context.scene.collection.objects.link(co)
    co.rotation_mode = 'QUATERNION'
    prev = None
    for f, (p, q, lens, dist) in enumerate(tr):
        if prev is not None and prev.dot(q) < 0:
            q = -q
        prev = q
        co.location = p; co.rotation_quaternion = q
        co.keyframe_insert('location', frame=f); co.keyframe_insert('rotation_quaternion', frame=f)
        cd.lens = float(lens); cd.keyframe_insert('lens', frame=f)
    for idb in (co, cd):
        ad = idb.animation_data
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
    sc = bpy.context.scene
    sc.camera = co; sc.frame_start = 0; sc.frame_end = len(tr) - 1; sc.render.fps = FPS
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_V, compress=False)
    print('SALVATO termini_volo2.blend', flush=True)


def setup(pct):
    TM.setup(100)
    sc = bpy.context.scene
    r = sc.render
    r.resolution_x = 1280; r.resolution_y = 720; r.resolution_percentage = pct
    r.use_overwrite = False; r.use_placeholder = True; r.image_settings.compression = 30
    sc.eevee.taa_render_samples = int(os.environ.get('TE_SAMPLES', '32'))
    try:
        bpy.context.preferences.system.memory_cache_limit = 512
    except Exception:
        pass
    sc.camera = bpy.data.objects['camera_volo2']
    TM.set_sun(*TM.SUN)


def render(out, a=0, b=None, frames=None, pct=100):
    setup(pct)
    sc = bpy.context.scene
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    if frames:
        sc.render.use_overwrite = True
        for f in frames:
            sc.frame_set(f); sc.render.filepath = os.path.join(out, 'f_%04d.png' % f)
            t1 = time.time()
            bpy.ops.render.render(write_still=True)
            print('RESO f%d in %.1fs' % (f, time.time() - t1), flush=True)
    else:
        sc.render.filepath = os.path.join(out, 'f_####')
        sc.frame_start = a; sc.frame_end = sc.frame_end if b is None else b
        bpy.ops.render.render(animation=True)
    print('RESI in %.1fs' % (time.time() - t0), flush=True)


pct = int(argv[argv.index('--pct') + 1]) if '--pct' in argv else 100
if '--camera' in argv:
    build_camera()
elif '--frames' in argv or '--render' in argv:
    out = argv[argv.index('--out') + 1]
    if '--frames' in argv:
        render(out, frames=[int(x) for x in argv[argv.index('--frames') + 1].split(',')], pct=pct)
    else:
        i = argv.index('--render')
        render(out, int(argv[i + 1]), int(argv[i + 2]), pct=pct)
