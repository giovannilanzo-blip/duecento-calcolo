# -*- coding: utf-8 -*-
"""
Guelfi e Ghibellini — pacchetto grafico HD
Libreria comune per Blender (bpy): scena, camera isometrica, luce, materiali
procedurali, primitive geometriche in coordinate di gioco, rendering di uno sprite.

CONVENZIONI (vedi LEGGIMI.md)
- 1 unità Blender (BU) = 1 casella del gioco.
- Coordinate di gioco (u, v, z): u = x del motore, v = y del motore, z verso l'alto (BU).
  In Blender: X = u, Y = -v, Z = z.  (il piano del gioco è "sinistrorso": serve la riflessione)
- Proiezione del gioco (a 1x): screenX = (u - v) * 32, screenY = (u + v) * 16 - z * ZPX
  con ZPX = 64/sqrt(2) * cos(30°) = 39.19 px per BU verticale.
- Camera ortografica: elevazione 30° (sin 30° = 0.5 -> rombo 2:1), azimut 45°.
- Sprite resi a scala S = 2 (una casella = 128 x 64 pixel di texture), come la
  "resolution 2" degli atlanti di art.js.
"""
import bpy, bmesh, math, random, os, json
from mathutils import Vector

S = int(os.environ.get('GG_SCALA', '2'))  # scala di resa (pixel di texture per pixel logico): 2 = pack, 4/5 = pack-ultra
PX1 = 64.0 / math.sqrt(2.0)             # px logici per BU in orizzontale (45.2548)
ZPX = PX1 * math.cos(math.radians(30))  # px logici per BU in verticale (39.1918)

# luce del pomeriggio: verso il sole (direzione sul piano + elevazione)
# ombre verso destra dello schermo e appena in basso (come art.js)
SUN_EL = math.radians(42.0)
APRON_LIGHT = 2.6                       # illuminazione del terreno in pieno sole (taratura a occhio)
_h = Vector((-1.0, -0.8, 0.0)).normalized()          # in coordinate Blender
SUN_DIR = Vector((_h.x * math.cos(SUN_EL), _h.y * math.cos(SUN_EL), math.sin(SUN_EL))).normalized()


def seed_of(*a):
    import zlib
    return zlib.crc32('|'.join(str(x) for x in a).encode('utf-8')) & 0xffffff


def P(u, v, z=0.0):
    """coordinate di gioco -> vettore Blender"""
    return Vector((u, -v, z))


def scr(co):
    """vettore Blender -> pixel logici dello schermo (1x)"""
    return ((co.x + co.y) * 32.0, (co.x - co.y) * 16.0 - co.z * ZPX)


def px2bu(px):
    return px / ZPX


# ---------------------------------------------------------------- scena
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for c in (bpy.data.meshes, bpy.data.materials, bpy.data.objects, bpy.data.cameras, bpy.data.lights,
              bpy.data.node_groups, bpy.data.images, bpy.data.curves):
        for b in list(c):
            try:
                c.remove(b)
            except Exception:
                pass
    _MATS.clear()
    _GROUPS.clear()
    return sc


def setup_render(samples=48, threads=4):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 1
    sc.cycles.transmission_bounces = 2
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.filter_width = 1.2
    r.film_transparent = True
    r.threads_mode = 'FIXED'
    r.threads = threads
    r.resolution_percentage = 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 60
    r.use_persistent_data = False
    vs = sc.view_settings
    try:
        vs.view_transform = os.environ.get('GG_VIEW', 'AgX')
        vs.look = os.environ.get('GG_LOOK', 'AgX - Punchy')
    except Exception:
        try:
            vs.view_transform = 'Filmic'
        except Exception:
            pass
    vs.exposure = float(os.environ.get('GG_EXPO', '0.1'))
    vs.gamma = 1.0
    sc.display_settings.display_device = 'sRGB'
    # AOV per la maschera del colore squadra
    vl = sc.view_layers[0]
    for nm, ty in (('team', 'VALUE'), ('herald', 'VALUE'), ('obj', 'VALUE'), ('apron', 'VALUE'), ('apcol', 'COLOR'), ('stemma', 'VALUE'), ('stemma_uv', 'COLOR')):
        if nm not in [a.name for a in vl.aovs]:
            a = vl.aovs.add()
            a.name = nm
            a.type = ty
    vl.cycles.use_pass_shadow_catcher = True
    return sc


def setup_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new('cielo')
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get('Background')
    # cielo azzurro tenue: riempie le ombre di un freddo leggero (contrasto caldo/freddo pittorico)
    bg.inputs['Color'].default_value = (0.42, 0.52, 0.70, 1.0)
    bg.inputs['Strength'].default_value = float(os.environ.get('GG_SKY', '0.42'))
    # sole caldo del pomeriggio
    ld = bpy.data.lights.new('sole', 'SUN')
    ld.energy = float(os.environ.get('GG_SUN', '5.0'))
    ld.color = (1.0, 0.84, 0.64)
    ld.angle = math.radians(2.5)       # ombre appena morbide
    so = bpy.data.objects.new('sole', ld)
    sc.collection.objects.link(so)
    so.rotation_euler = SUN_DIR.to_track_quat('Z', 'Y').to_euler()
    # piano che raccoglie le ombre (diventano alfa nell'immagine)
    me = bpy.data.meshes.new('suolo')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new('suolo', me)
    sc.collection.objects.link(g)
    g.is_shadow_catcher = True
    gm = bpy.data.materials.new('prato_riflesso')
    gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.11, 0.14, 0.055, 1)
    gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
    me.materials.append(gm)
    g.location.z = 0.0
    g['gg_ground'] = True
    return so


def setup_compositor(out_dir, name):
    """Composite = immagine (oggetto + ombra nell'alfa); File Output = passi ausiliari in PNG grigi lineari:
    <name>_team (maschera squadra), <name>_obj (copertura dell'oggetto), <name>_shadow (passo Shadow Catcher)"""
    sc = bpy.context.scene
    sc.use_nodes = True
    nt = sc.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    rl = nt.nodes.new('CompositorNodeRLayers')
    comp = nt.nodes.new('CompositorNodeComposite')
    nt.links.new(rl.outputs['Image'], comp.inputs['Image'])
    fo = nt.nodes.new('CompositorNodeOutputFile')
    fo.base_path = out_dir
    fo.format.file_format = 'PNG'
    fo.format.color_mode = 'BW'
    fo.format.color_depth = '8'
    try:
        fo.format.color_management = 'OVERRIDE'
        fo.format.view_settings.view_transform = 'Raw'
        fo.format.view_settings.look = 'None'
        fo.format.view_settings.exposure = 0.0
    except Exception as e:
        try:
            fo.format.view_settings.view_transform = 'Standard'
        except Exception:
            print('avviso maschera:', e)
    fo.file_slots.clear()
    for slot, sock in (('team', 'team'), ('herald', 'herald'), ('obj', 'obj'), ('shadow', 'Shadow Catcher'), ('apron', 'apron'), ('stemma', 'stemma')):
        fo.file_slots.new(name + '_' + slot + '_')
        o = rl.outputs.get(sock)
        if o is not None:
            nt.links.new(o, fo.inputs[-1])
    # colore del piazzale (RGB, con la gestione colore della scena come l'immagine)
    fc = nt.nodes.new('CompositorNodeOutputFile')
    fc.base_path = out_dir
    fc.format.file_format = 'PNG'
    fc.format.color_mode = 'RGB'
    fc.format.color_depth = '8'
    fc.file_slots.clear()
    fc.file_slots.new(name + '_apcol_')
    # coordinate UV dello stemma sullo scudo (lineari, senza gestione colore)
    fu = nt.nodes.new('CompositorNodeOutputFile')
    fu.base_path = out_dir
    fu.format.file_format = 'PNG'; fu.format.color_mode = 'RGB'; fu.format.color_depth = '16'
    try:
        fu.format.color_management = 'OVERRIDE'; fu.format.view_settings.view_transform = 'Raw'; fu.format.view_settings.look = 'None'
    except Exception:
        pass
    fu.file_slots.clear(); fu.file_slots.new(name + '_stemmauv_')
    ou = rl.outputs.get('stemma_uv')
    if ou is not None:
        nt.links.new(ou, fu.inputs[0])
    o = rl.outputs.get('apcol')
    if o is not None:
        # luce piena del sole sul terreno piano: fattore costante (vedi LEGGIMI)
        mul = nt.nodes.new('CompositorNodeMixRGB'); mul.blend_type = 'MULTIPLY'
        mul.inputs[0].default_value = 1.0
        mul.inputs[2].default_value = (APRON_LIGHT, APRON_LIGHT * 0.93, APRON_LIGHT * 0.82, 1)
        nt.links.new(o, mul.inputs[1])
        nt.links.new(mul.outputs[0], fc.inputs[0])
    return fo


# ---------------------------------------------------------------- camera e inquadratura
def frame_and_render(out_png, aux_dir, aux_name, pad=6, extra_pts=None, meta=None):
    """Calcola il riquadro sullo schermo di tutti i vertici (e delle loro ombre a terra),
    imposta camera e risoluzione con l'ancora (origine di gioco 0,0,0 = angolo sud se il
    modello è costruito così) su un pixel intero, e rende.  Restituisce il dizionario meta."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for ob in sc.objects:
        if ob.type != 'MESH' or ob.get('gg_ground'):
            continue
        if ob.hide_render:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ob.matrix_world
        for vtx in me.vertices:
            co = mw @ vtx.co
            x, y = scr(co)
            xs.append(x); ys.append(y)
            if co.z > 0.002 and not ob.get('gg_noshadow'):
                t = co.z / SUN_DIR.z
                g = co - SUN_DIR * t
                x, y = scr(g)
                xs.append(x); ys.append(y)
        ev.to_mesh_clear()
    if extra_pts:
        for co in extra_pts:
            x, y = scr(co); xs.append(x); ys.append(y)
    ax_l, ay_l = (meta or {}).get('anchor_logical', (0.0, 0.0))
    xs.append(ax_l); ys.append(ay_l)
    x0 = math.floor(min(xs) * S) - pad
    x1 = math.ceil(max(xs) * S) + pad
    y0 = math.floor(min(ys) * S) - pad
    y1 = math.ceil(max(ys) * S) + pad
    W, H = int(x1 - x0), int(y1 - y0)
    if W % 2: W += 1
    if H % 2: H += 1
    x1, y1 = x0 + W, y0 + H
    # camera
    cd = bpy.data.cameras.new('cam')
    cd.type = 'ORTHO'
    cd.sensor_fit = 'HORIZONTAL'
    cd.ortho_scale = W / (PX1 * S)
    cd.clip_start = 0.1
    cd.clip_end = 400
    cam = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(cam)
    cx = (x0 + x1) / 2.0 / S
    cy = (y0 + y1) / 2.0 / S
    gx = (cx / 32.0 + cy / 16.0) / 2.0
    gy = (cx / 32.0 - cy / 16.0) / 2.0
    back = Vector((math.cos(math.radians(30)) * math.sqrt(0.5), -math.cos(math.radians(30)) * math.sqrt(0.5), 0.5))
    cam.location = Vector((gx, gy, 0.0)) + back * 80.0
    cam.rotation_euler = (math.radians(60), 0.0, math.radians(45))
    sc.camera = cam
    sc.render.resolution_x = W
    sc.render.resolution_y = H
    setup_compositor(aux_dir, aux_name)
    sc.frame_current = 1
    tmp_png = out_png[:-4] + '.tmp.png'
    sc.render.filepath = tmp_png
    bpy.ops.render.render(write_still=True)
    os.replace(tmp_png, out_png)          # scrittura atomica: un calo di tensione non lascia file troncati
    # rinomina i passi ausiliari (il nodo File Output aggiunge il numero del fotogramma)
    for slot in ('team', 'herald', 'obj', 'shadow', 'apron', 'apcol', 'stemma', 'stemmauv'):
        mp = os.path.join(aux_dir, aux_name + '_' + slot + '_0001.png')
        mfinal = os.path.join(aux_dir, aux_name + '_' + slot + '.png')
        if os.path.exists(mp):
            if os.path.exists(mfinal):
                os.remove(mfinal)
            os.rename(mp, mfinal)
    m = dict(meta or {})
    m.update({'w': W, 'h': H, 'ax': int(round(ax_l * S - x0)), 'ay': int(round(ay_l * S - y0)), 'scale': S})
    return m


# ---------------------------------------------------------------- materiali procedurali
_MATS = {}
_GROUPS = {}


def _ng_faceuv():
    """gruppo di nodi: coordinate di parete (orizzontale lungo la parete, z) dalle coordinate oggetto"""
    if 'faceuv' in _GROUPS:
        return _GROUPS['faceuv']
    g = bpy.data.node_groups.new('GG_FaceUV', 'ShaderNodeTree')
    g.interface.new_socket('Vector', in_out='OUTPUT', socket_type='NodeSocketVector')
    n = g.nodes
    l = g.links
    out = n.new('NodeGroupOutput')
    tc = n.new('ShaderNodeTexCoord')
    geo = n.new('ShaderNodeNewGeometry')
    sp = n.new('ShaderNodeSeparateXYZ')
    sn = n.new('ShaderNodeSeparateXYZ')
    l.new(tc.outputs['Object'], sp.inputs[0])
    l.new(geo.outputs['Normal'], sn.inputs[0])
    ax_ = n.new('ShaderNodeMath'); ax_.operation = 'ABSOLUTE'
    ay_ = n.new('ShaderNodeMath'); ay_.operation = 'ABSOLUTE'
    az_ = n.new('ShaderNodeMath'); az_.operation = 'ABSOLUTE'
    l.new(sn.outputs[0], ax_.inputs[0]); l.new(sn.outputs[1], ay_.inputs[0]); l.new(sn.outputs[2], az_.inputs[0])
    gt = n.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'
    l.new(ax_.outputs[0], gt.inputs[0]); l.new(ay_.outputs[0], gt.inputs[1])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'FLOAT'
    l.new(gt.outputs[0], mx.inputs['Factor'])
    l.new(sp.outputs[0], mx.inputs[2]); l.new(sp.outputs[1], mx.inputs[3])
    # per le facce orizzontali (tetti piani, sommità) si usa x,y
    top = n.new('ShaderNodeMath'); top.operation = 'GREATER_THAN'; top.inputs[1].default_value = 0.75
    l.new(az_.outputs[0], top.inputs[0])
    mz = n.new('ShaderNodeMix'); mz.data_type = 'FLOAT'
    l.new(top.outputs[0], mz.inputs['Factor'])
    l.new(sp.outputs[2], mz.inputs[2]); l.new(sp.outputs[1], mz.inputs[3])
    cb = n.new('ShaderNodeCombineXYZ')
    l.new(mx.outputs[0], cb.inputs[0]); l.new(mz.outputs[0], cb.inputs[1])
    l.new(cb.outputs[0], out.inputs[0])
    _GROUPS['faceuv'] = g
    return g


class MB:
    """piccolo costruttore di alberi di nodi"""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        for x in list(self.n):
            self.n.remove(x)
        self.out = self.n.new('ShaderNodeOutputMaterial')
        self.bsdf = self.n.new('ShaderNodeBsdfPrincipled')
        self.l.new(self.bsdf.outputs[0], self.out.inputs['Surface'])
        self.bsdf.inputs['Roughness'].default_value = 0.85
        try:
            self.bsdf.inputs['Specular IOR Level'].default_value = 0.25
        except Exception:
            pass

    def node(self, t, **kw):
        x = self.n.new(t)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def link(self, a, b):
        self.l.new(a, b)

    def val(self, v):
        x = self.n.new('ShaderNodeValue'); x.outputs[0].default_value = v; return x.outputs[0]

    def rgb(self, c):
        x = self.n.new('ShaderNodeRGB'); x.outputs[0].default_value = (c[0], c[1], c[2], 1); return x.outputs[0]

    def math(self, op, a, b=None, clamp=False):
        x = self.n.new('ShaderNodeMath'); x.operation = op; x.use_clamp = clamp
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                x.inputs[i].default_value = s
            else:
                self.l.new(s, x.inputs[i])
        return x.outputs[0]

    def mixc(self, fac, a, b, blend='MIX'):
        x = self.n.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend
        for s, i in ((fac, 'Factor'), (a, 6), (b, 7)):
            if isinstance(s, (int, float)):
                x.inputs[i].default_value = s
            elif isinstance(s, tuple):
                x.inputs[i].default_value = (s[0], s[1], s[2], 1)
            else:
                self.l.new(s, x.inputs[i])
        return x.outputs[2]

    def ramp(self, fac, stops):
        x = self.n.new('ShaderNodeValToRGB')
        cr = x.color_ramp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*stops[0][1], 1)
        for p, c in stops[1:]:
            e = cr.elements.new(p); e.color = (*c, 1)
        self.l.new(fac, x.inputs[0])
        return x.outputs[0]

    def coord(self, kind='Object'):
        x = self.n.new('ShaderNodeTexCoord'); return x.outputs[kind]

    def faceuv(self):
        x = self.n.new('ShaderNodeGroup'); x.node_tree = _ng_faceuv(); return x.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dim='3D'):
        x = self.n.new('ShaderNodeTexNoise'); x.noise_dimensions = dim
        x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = detail
        x.inputs['Roughness'].default_value = rough
        if vec is not None:
            self.l.new(vec, x.inputs['Vector'])
        return x

    def voronoi(self, vec, scale, feature='F1'):
        x = self.n.new('ShaderNodeTexVoronoi'); x.feature = feature
        x.inputs['Scale'].default_value = scale
        if vec is not None:
            self.l.new(vec, x.inputs['Vector'])
        return x

    def brick(self, vec, scale, bw, bh, mortar, c1, c2, cm, offset=0.5, bias=0.0, smooth=0.1):
        x = self.n.new('ShaderNodeTexBrick')
        x.offset = offset
        x.inputs['Scale'].default_value = scale
        x.inputs['Brick Width'].default_value = bw
        x.inputs['Row Height'].default_value = bh
        x.inputs['Mortar Size'].default_value = mortar
        x.inputs['Mortar Smooth'].default_value = smooth
        x.inputs['Bias'].default_value = bias
        x.inputs['Color1'].default_value = (*c1, 1)
        x.inputs['Color2'].default_value = (*c2, 1)
        x.inputs['Mortar'].default_value = (*cm, 1)
        if vec is not None:
            self.l.new(vec, x.inputs['Vector'])
        return x

    def bump(self, height, strength=0.3, dist=0.02, normal=None):
        x = self.n.new('ShaderNodeBump')
        x.inputs['Strength'].default_value = strength
        x.inputs['Distance'].default_value = dist
        self.l.new(height, x.inputs['Height'])
        if normal is not None:
            self.l.new(normal, x.inputs['Normal'])
        return x.outputs[0]

    def ao(self, dist=0.25, samples=8):
        x = self.n.new('ShaderNodeAmbientOcclusion'); x.samples = samples
        x.inputs['Distance'].default_value = dist
        return x.outputs['AO']

    def bevel_normal(self, r=0.012):
        x = self.n.new('ShaderNodeBevel'); x.samples = 4
        x.inputs['Radius'].default_value = r
        return x.outputs[0]

    def aov(self, value, name='team'):
        x = self.n.new('ShaderNodeOutputAOV')
        try:
            x.aov_name = name
        except Exception:
            x.name = name
        if isinstance(value, (int, float)):
            x.inputs['Value'].default_value = value
        else:
            self.l.new(value, x.inputs['Value'])
        return x

    def finish(self, color, rough=0.85, normal=None, grime=0.5, team=0.0, ao=True, ground_dirt=True, soot=0.0, herald=1.0):
        """Aggiunge sporco: occlusione nelle fessure, terra alla base dei muri, fuliggine se danneggiato"""
        c = color
        if ao and grime > 0:
            a = self.ao(0.18, 8)
            g = self.ramp(a, [(0.0, (0.35, 0.3, 0.27)), (0.85, (1, 1, 1))])
            c = self.mixc(grime, c, g, 'MULTIPLY')
        if ground_dirt:
            sz = self.n.new('ShaderNodeSeparateXYZ'); self.l.new(self.coord('Object'), sz.inputs[0])
            nz = self.noise(self.coord('Object'), 9.0, 3, 0.6)
            h = self.math('ADD', sz.outputs[2], self.math('MULTIPLY', nz.outputs['Fac'], 0.08))
            f = self.math('MAP_RANGE' if False else 'SUBTRACT', 0.16, h)
            f = self.math('MULTIPLY', f, 5.0, clamp=True)
            c = self.mixc(self.math('MULTIPLY', f, 0.55), c, (0.24, 0.19, 0.13))
        if soot > 0:
            ns = self.noise(self.coord('Object'), 2.2, 5, 0.65)
            sf = self.ramp(ns.outputs['Fac'], [(0.42, (0, 0, 0)), (0.62, (1, 1, 1))])
            bw = self.n.new('ShaderNodeRGBToBW'); self.l.new(sf, bw.inputs[0])
            c = self.mixc(self.math('MULTIPLY', bw.outputs[0], soot), c, (0.05, 0.04, 0.035))
        self.link(c, self.bsdf.inputs['Base Color'])
        if isinstance(rough, (int, float)):
            self.bsdf.inputs['Roughness'].default_value = rough
        else:
            self.link(rough, self.bsdf.inputs['Roughness'])
        if normal is not None:
            self.link(normal, self.bsdf.inputs['Normal'])
        self.aov(team)
        # selettore araldico x copertura (research/colori-fazioni.md): 0 = P, 0,5 = S, 1 = colore del giocatore
        if isinstance(team, (int, float)) and isinstance(herald, (int, float)):
            self.aov(team * herald, 'herald')
        else:
            self.aov(self.math('MULTIPLY', team, herald), 'herald')
        self.aov(1.0, 'obj')
        return self.m


def get_mat(name, soot=0.0):
    key = name + ('_dmg' if soot > 0 else '')
    if key in _MATS:
        return _MATS[key]
    # texture CC0 degli edifici: attive (taratura del lotto D); GG_TEX=0 torna ai materiali procedurali
    tm = TEXMAP.get(name) if os.environ.get('GG_TEX', '1') == '1' else None
    m = None
    if tm:
        aid, alb, sc_ = tm[0], tm[1], tm[2]
        opt = tm[3] if len(tm) > 3 else {}
        m = tex_mat(key + '_tex', aid, _albedo_tint(aid, alb), sc_, 0.88, soot=soot, res='1k', dirt=opt.get('dirt', True),
                    grime=opt.get('grime', 0.3), normal=opt.get('normal', 0.4), soften=opt.get('soften', 0.35), albedo=alb,
                    bands=opt.get('bands'))
    if m is None:
        fn = MATDEF.get(name) or MATDEF['pietra']
        m = fn(key, soot)
    _MATS[key] = m
    return m


def _stone_like(name, soot, c1, c2, cm, scale_bw=(0.30, 0.11), dark=0.7, grime=0.55, rough=0.88):
    b = MB(name)
    uv = b.faceuv()
    nz = b.noise(b.coord('Object'), 6.0, 5, 0.6)
    br = b.brick(uv, 1.0, scale_bw[0], scale_bw[1], 0.008, c1, c2, cm, 0.5, 0.0, 0.2)
    b.link(nz.outputs['Fac'], br.inputs['Scale']) if False else None
    col = br.outputs['Color']
    # variazione su larga scala e macchie
    big = b.noise(b.coord('Object'), 1.6, 3, 0.5)
    tint = b.ramp(big.outputs['Fac'], [(0.3, (0.86, 0.84, 0.82)), (0.7, (1.08, 1.04, 0.98))])
    col = b.mixc(1.0, col, tint, 'MULTIPLY')
    fine = b.noise(b.coord('Object'), 40.0, 3, 0.7)
    col = b.mixc(0.18, col, fine.outputs['Color'], 'OVERLAY')
    h = b.math('ADD', b.math('MULTIPLY', br.outputs['Fac'], -1.0), b.math('MULTIPLY', fine.outputs['Fac'], 0.4))
    nrm = b.bump(h, 0.35, 0.01, b.bevel_normal(0.01))
    return b.finish(col, rough, nrm, grime, soot=soot)


def m_pietra(name, soot):     # pietraforte: arenaria calda ocra-bruna (Firenze)
    return _stone_like(name, soot, (0.52, 0.42, 0.30), (0.60, 0.50, 0.36), (0.42, 0.37, 0.30))


def m_pietra_chiara(name, soot):   # calcare/travertino chiaro
    return _stone_like(name, soot, (0.70, 0.64, 0.52), (0.78, 0.72, 0.60), (0.55, 0.50, 0.42), (0.34, 0.12))


def m_serena(name, soot):     # pietra serena: grigio azzurro (cornici, colonne)
    return _stone_like(name, soot, (0.40, 0.42, 0.42), (0.46, 0.48, 0.47), (0.33, 0.33, 0.32), (0.4, 0.14), grime=0.4)


def m_mattone(name, soot):    # laterizio senese
    b = MB(name)
    uv = b.faceuv()
    br = b.brick(uv, 1.0, 0.085, 0.034, 0.004, (0.56, 0.25, 0.15), (0.64, 0.33, 0.20), (0.62, 0.55, 0.45), 0.5, 0.0, 0.1)
    big = b.noise(b.coord('Object'), 1.8, 3, 0.5)
    tint = b.ramp(big.outputs['Fac'], [(0.3, (0.82, 0.80, 0.80)), (0.7, (1.08, 1.0, 0.95))])
    col = b.mixc(1.0, br.outputs['Color'], tint, 'MULTIPLY')
    fine = b.noise(b.coord('Object'), 50.0, 2, 0.6)
    col = b.mixc(0.15, col, fine.outputs['Color'], 'OVERLAY')
    nrm = b.bump(b.math('MULTIPLY', br.outputs['Fac'], -1.0), 0.25, 0.006, b.bevel_normal(0.008))
    return b.finish(col, 0.9, nrm, 0.55, soot=soot)


def m_intonaco(name, soot):   # intonaco a calce con lacune che mostrano la pietra
    b = MB(name)
    uv = b.faceuv()
    nz = b.noise(b.coord('Object'), 3.0, 6, 0.6)
    base = b.ramp(nz.outputs['Fac'], [(0.3, (0.66, 0.54, 0.38)), (0.7, (0.78, 0.67, 0.50))])
    # lacune
    patch = b.noise(b.coord('Object'), 4.5, 4, 0.7)
    pm = b.math('GREATER_THAN', patch.outputs['Fac'], 0.66)
    br = b.brick(uv, 1.0, 0.24, 0.1, 0.01, (0.50, 0.42, 0.31), (0.58, 0.48, 0.36), (0.40, 0.35, 0.28))
    col = b.mixc(pm, base, br.outputs['Color'])
    # colature verticali di sporco
    st = b.n.new('ShaderNodeMapping'); st.inputs['Scale'].default_value = (14.0, 14.0, 1.2)
    b.link(b.coord('Object'), st.inputs['Vector'])
    sn = b.noise(st.outputs[0], 1.0, 2, 0.5)
    streak = b.ramp(sn.outputs['Fac'], [(0.55, (1, 1, 1)), (0.75, (0.82, 0.78, 0.72))])
    col = b.mixc(1.0, col, streak, 'MULTIPLY')
    h = b.math('ADD', b.math('MULTIPLY', pm, -1.0), b.math('MULTIPLY', nz.outputs['Fac'], 0.3))
    nrm = b.bump(h, 0.25, 0.01, b.bevel_normal(0.012))
    return b.finish(col, 0.92, nrm, 0.5, soot=soot)


def m_coppi(name, soot):      # tetto in coppi di cotto
    b = MB(name)
    uv = b.faceuv()       # (lungo la gronda, quota)
    sep = b.n.new('ShaderNodeSeparateXYZ'); b.link(uv, sep.inputs[0])
    # file di coppi: onda lungo la gronda
    wv = b.n.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.wave_profile = 'SIN'
    wv.inputs['Scale'].default_value = 1.0
    cmb = b.n.new('ShaderNodeCombineXYZ')
    b.link(b.math('MULTIPLY', sep.outputs[0], 11.0), cmb.inputs[0])
    b.link(wv.inputs['Vector'], None) if False else None
    b.link(cmb.outputs[0], wv.inputs['Vector'])
    wv.inputs['Distortion'].default_value = 0.6
    br = b.brick(uv, 1.0, 0.09, 0.05, 0.003, (0.46, 0.17, 0.08), (0.60, 0.27, 0.13), (0.26, 0.11, 0.06), 0.5, 0.0, 0.3)
    col = br.outputs['Color']
    big = b.noise(b.coord('Object'), 2.0, 4, 0.6)
    tint = b.ramp(big.outputs['Fac'], [(0.25, (0.72, 0.70, 0.62)), (0.55, (1.0, 1.0, 1.0)), (0.8, (1.1, 1.0, 0.9))])
    col = b.mixc(1.0, col, tint, 'MULTIPLY')
    # licheni e muschio sparsi
    li = b.noise(b.coord('Object'), 7.0, 5, 0.7)
    lm = b.math('MULTIPLY', b.math('SUBTRACT', li.outputs['Fac'], 0.62), 4.0, clamp=True)
    col = b.mixc(lm, col, (0.45, 0.42, 0.30))
    h = b.math('ADD', wv.outputs['Fac'], b.math('MULTIPLY', br.outputs['Fac'], -0.6))
    nrm = b.bump(h, 0.45, 0.02)
    return b.finish(col, 0.8, nrm, 0.45, ground_dirt=False, soot=soot)


def m_legno(name, soot):
    b = MB(name)
    co = b.n.new('ShaderNodeMapping'); co.inputs['Scale'].default_value = (1.0, 1.0, 9.0)
    b.link(b.coord('Object'), co.inputs['Vector'])
    nz = b.noise(co.outputs[0], 6.0, 6, 0.65)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.22, 0.14, 0.08)), (0.5, (0.34, 0.22, 0.12)), (0.75, (0.42, 0.29, 0.17))])
    nrm = b.bump(nz.outputs['Fac'], 0.3, 0.01, b.bevel_normal(0.008))
    return b.finish(col, 0.8, nrm, 0.4, soot=soot)


def m_legno_chiaro(name, soot):
    b = MB(name)
    co = b.n.new('ShaderNodeMapping'); co.inputs['Scale'].default_value = (1.0, 1.0, 9.0)
    b.link(b.coord('Object'), co.inputs['Vector'])
    nz = b.noise(co.outputs[0], 6.0, 6, 0.65)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.42, 0.30, 0.18)), (0.6, (0.58, 0.44, 0.28)), (0.8, (0.66, 0.52, 0.34))])
    return b.finish(col, 0.8, b.bump(nz.outputs['Fac'], 0.2, 0.01), 0.35, soot=soot)


def m_scuro(name, soot):     # vani di porte e finestre
    b = MB(name)
    return b.finish(b.rgb((0.035, 0.028, 0.024)), 0.95, None, 0.0, ao=False, ground_dirt=False)


def m_ferro(name, soot):
    b = MB(name)
    b.bsdf.inputs['Metallic'].default_value = 0.7
    nz = b.noise(b.coord('Object'), 20, 3, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.12, 0.12, 0.13)), (0.7, (0.25, 0.22, 0.2))])
    return b.finish(col, 0.55, None, 0.2, ground_dirt=False)


def m_oro(name, soot):
    b = MB(name)
    b.bsdf.inputs['Metallic'].default_value = 1.0
    return b.finish(b.rgb((0.95, 0.68, 0.22)), 0.3, None, 0.0, ao=False, ground_dirt=False)


def m_squadra(name, soot):   # stoffa neutra chiara: il gioco la moltiplica per il colore squadra
    b = MB(name)
    nz = b.noise(b.coord('Object'), 30.0, 2, 0.5)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.78, 0.78, 0.78)), (0.7, (0.86, 0.86, 0.86))])
    try:
        b.bsdf.inputs['Sheen Weight'].default_value = 0.3
    except Exception:
        pass
    return b.finish(col, 0.9, None, 0.25, team=1.0, ground_dirt=False)


def m_stoffa(name, soot):   # telo grezzo (tende del mercato, sacchi)
    b = MB(name)
    nz = b.noise(b.coord('Object'), 25.0, 3, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.70, 0.62, 0.48)), (0.7, (0.80, 0.72, 0.56))])
    return b.finish(col, 0.95, None, 0.3, ground_dirt=False, soot=soot)


def m_marmo(name, soot):
    b = MB(name)
    nz = b.noise(b.coord('Object'), 5.0, 6, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.80, 0.78, 0.72)), (0.7, (0.90, 0.88, 0.82))])
    vn = b.noise(b.coord('Object'), 2.0, 8, 0.7)
    v = b.math('MULTIPLY', b.math('SUBTRACT', 1.0, b.math('ABSOLUTE', b.math('SUBTRACT', vn.outputs['Fac'], 0.5))), 1.0)
    col = b.mixc(b.math('POWER', v, 30.0), col, (0.55, 0.55, 0.55))
    return b.finish(col, 0.45, b.bevel_normal(0.012), 0.45, soot=soot)


def _marmo_bande(name, soot, dark, mode):
    """mode 'righe': fasce orizzontali alternate (Siena, Pisa); 'riquadri': marmo bianco con cornici scure (Firenze)"""
    b = MB(name)
    uv = b.faceuv()
    sep = b.n.new('ShaderNodeSeparateXYZ'); b.link(uv, sep.inputs[0])
    nz = b.noise(b.coord('Object'), 5.0, 6, 0.6)
    white = b.ramp(nz.outputs['Fac'], [(0.3, (0.80, 0.78, 0.72)), (0.7, (0.90, 0.88, 0.82))])
    if mode == 'righe':
        f = b.math('FRACT', b.math('MULTIPLY', sep.outputs[1], 9.0))
        m = b.math('GREATER_THAN', f, 0.5)
    else:
        fz = b.math('FRACT', b.math('MULTIPLY', sep.outputs[1], 2.6))
        fh = b.math('FRACT', b.math('MULTIPLY', sep.outputs[0], 2.2))
        mz = b.math('LESS_THAN', fz, 0.09)
        mh = b.math('LESS_THAN', fh, 0.07)
        m = b.math('MAXIMUM', mz, mh)
    col = b.mixc(m, white, dark)
    return b.finish(col, 0.45, b.bevel_normal(0.012), 0.45, soot=soot)


def m_marmo_nero(name, soot):
    return _marmo_bande(name, soot, (0.06, 0.06, 0.065), 'righe')


def m_marmo_verde(name, soot):
    return _marmo_bande(name, soot, (0.09, 0.19, 0.14), 'riquadri')


def m_terra(name, soot):
    """piazzale di terra battuta: invisibile nell'immagine dell'edificio (BSDF trasparente);
    scrive il suo colore nell'AOV 'apcol' e la sua copertura nell'AOV 'apron'.  Il pacchetto lo
    ricompone come decalcomania a terra insieme all'ombra (vedi pack.py)."""
    b = MB(name)
    co = b.coord('Object')
    nz = b.noise(co, 7.0, 5, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.26, 0.19, 0.11)), (0.6, (0.34, 0.26, 0.16)), (0.8, (0.40, 0.32, 0.21))])
    gr = b.voronoi(co, 60.0)
    col = b.mixc(b.math('MULTIPLY', b.math('LESS_THAN', gr.outputs['Distance'], 0.12), 0.5), col, (0.55, 0.49, 0.40))
    attr = b.n.new('ShaderNodeVertexColor'); attr.layer_name = 'a'
    bwn = b.n.new('ShaderNodeRGBToBW'); b.link(attr.outputs['Color'], bwn.inputs[0])
    edge = b.noise(co, 5.0, 4, 0.6)
    a = b.math('ADD', bwn.outputs[0], b.math('MULTIPLY', b.math('SUBTRACT', edge.outputs['Fac'], 0.5), 0.6))
    a = b.math('MULTIPLY', b.math('SUBTRACT', a, 0.25), 2.2, clamp=True)
    tr = b.n.new('ShaderNodeBsdfTransparent')
    b.link(tr.outputs[0], b.out.inputs['Surface'])
    b.aov(a, 'apron')
    x = b.n.new('ShaderNodeOutputAOV'); x.aov_name = 'apcol'
    b.link(col, x.inputs['Color'])
    return b.m


def m_paglia(name, soot):
    b = MB(name)
    co = b.n.new('ShaderNodeMapping'); co.inputs['Scale'].default_value = (30.0, 30.0, 3.0)
    b.link(b.coord('Object'), co.inputs['Vector'])
    nz = b.noise(co.outputs[0], 3.0, 5, 0.7)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.55, 0.43, 0.20)), (0.7, (0.78, 0.64, 0.34))])
    return b.finish(col, 0.95, b.bump(nz.outputs['Fac'], 0.4, 0.01), 0.4, ground_dirt=False, soot=soot)


def m_carbone(name, soot):   # travi bruciate
    b = MB(name)
    nz = b.noise(b.coord('Object'), 30, 4, 0.7)
    col = b.ramp(nz.outputs['Fac'], [(0.4, (0.03, 0.025, 0.02)), (0.8, (0.12, 0.08, 0.06))])
    return b.finish(col, 0.9, b.bump(nz.outputs['Fac'], 0.5, 0.01), 0.2, ground_dirt=False)


def m_tarsia(name, soot):
    """tarsia di pietra lavica e calcare a rombi (cornici della Zisa, absidi di Monreale e della cattedrale di Palermo)"""
    b = MB(name)
    uv = b.faceuv()
    sep = b.n.new('ShaderNodeSeparateXYZ'); b.link(uv, sep.inputs[0])
    k = 28.0
    fx = b.math('ABSOLUTE', b.math('SUBTRACT', b.math('FRACT', b.math('MULTIPLY', sep.outputs[0], k)), 0.5))
    fz = b.math('ABSOLUTE', b.math('SUBTRACT', b.math('FRACT', b.math('MULTIPLY', sep.outputs[1], k)), 0.5))
    m = b.math('LESS_THAN', b.math('ADD', fx, fz), 0.42)
    nz = b.noise(b.coord('Object'), 30.0, 3, 0.6)
    light = b.ramp(nz.outputs['Fac'], [(0.3, (0.62, 0.48, 0.30)), (0.7, (0.70, 0.55, 0.35))])
    col = b.mixc(m, light, (0.05, 0.045, 0.042))
    return b.finish(col, 0.75, b.bump(m, 0.15, 0.003), 0.3, soot=soot, ground_dirt=False)


def m_corda(name, soot):
    b = MB(name)
    return b.finish(b.rgb((0.55, 0.45, 0.30)), 0.9, None, 0.0, ao=False, ground_dirt=False)


MATDEF = {
    'pietra': m_pietra, 'pietra_chiara': m_pietra_chiara, 'serena': m_serena, 'mattone': m_mattone,
    'intonaco': m_intonaco, 'coppi': m_coppi, 'legno': m_legno, 'legno_chiaro': m_legno_chiaro,
    'scuro': m_scuro, 'ferro': m_ferro, 'oro': m_oro, 'squadra': m_squadra, 'stoffa': m_stoffa,
    'marmo': m_marmo, 'marmo_nero': m_marmo_nero, 'marmo_verde': m_marmo_verde, 'terra': m_terra,
    'paglia': m_paglia, 'carbone': m_carbone, 'corda': m_corda, 'tarsia': m_tarsia,
}


# ---------------------------------------------------------------- geometria
def new_obj(name, verts, faces, mat=None, smooth=False, bevel=0.0, noshadow=False, colattr=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if bevel > 0:
        md = ob.modifiers.new('bev', 'BEVEL')
        md.width = bevel
        md.segments = 1
        md.limit_method = 'ANGLE'
    if noshadow:
        ob['gg_noshadow'] = True
    if colattr is not None:
        a = me.color_attributes.new('a', 'FLOAT_COLOR', 'POINT')
        for i, val in enumerate(colattr):
            a.data[i].color = (val, val, val, 1.0)
    return ob


def bm_to_obj(bm, name, mat=None, smooth=False, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if bevel > 0:
        md = ob.modifiers.new('bev', 'BEVEL'); md.width = bevel; md.segments = 1; md.limit_method = 'ANGLE'
    return ob


def box(u0, v0, u1, v1, z0, z1, mat, name='box', bevel=0.006):
    """parallelepipedo allineato alle caselle, in coordinate di gioco"""
    if u1 < u0: u0, u1 = u1, u0
    if v1 < v0: v0, v1 = v1, v0
    vs = [P(u0, v0, z0), P(u1, v0, z0), P(u1, v1, z0), P(u0, v1, z0),
          P(u0, v0, z1), P(u1, v0, z1), P(u1, v1, z1), P(u0, v1, z1)]
    # in Blender (Y = -v) l'ordine antiorario dal basso è 0,3,2,1
    fs = [(0, 1, 2, 3)[::-1], (4, 5, 6, 7), (0, 4, 5, 1)[::-1], (1, 5, 6, 2)[::-1], (2, 6, 7, 3)[::-1], (3, 7, 4, 0)[::-1]]
    ob = new_obj(name, vs, fs, mat, bevel=bevel)
    _fix_normals(ob)
    return ob


def _fix_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def prism(poly_uv, z0, z1, mat, name='prism', tops=None, bevel=0.0):
    """prisma verticale da un poligono (u,v); tops: quote per vertice della faccia superiore"""
    n = len(poly_uv)
    vs = [P(u, v, z0) for u, v in poly_uv] + [P(u, v, (tops[i] if tops else z1)) for i, (u, v) in enumerate(poly_uv)]
    fs = [tuple(range(n)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((i, j, n + j, n + i))
    ob = new_obj(name, vs, fs, mat, bevel=bevel)
    if tops:
        bm = bmesh.new(); bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(ob.data); bm.free()
    else:
        _fix_normals(ob)
    return ob


def profile_extrude(pts2d, axis, a0, t0, t1, mat, name='prof', bevel=0.0):
    """profilo 2D (s, z) estruso: axis 'u' -> s lungo u, spessore lungo v da t0 a t1; axis 'v' viceversa"""
    n = len(pts2d)
    vs = []
    for t in (t0, t1):
        for s, z in pts2d:
            vs.append(P(a0 + s, t, z) if axis == 'u' else P(t, a0 + s, z))
    fs = [tuple(range(n)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        fs.append((i, j, n + j, n + i))
    ob = new_obj(name, vs, fs, mat, bevel=bevel)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4 and not _convex(f)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    return ob


def _convex(f):
    return False


def cylinder(cu, cv, r, z0, z1, mat, name='cyl', seg=16, r_top=None, cap=True, smooth=True):
    bm = bmesh.new()
    rt = r if r_top is None else r_top
    bot, top = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        bot.append(bm.verts.new(P(cu + math.cos(a) * r, cv + math.sin(a) * r, z0)))
        top.append(bm.verts.new(P(cu + math.cos(a) * rt, cv + math.sin(a) * rt, z1)))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    if cap:
        bm.faces.new(bot[::-1])
        if rt > 1e-4:
            bm.faces.new(top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bm_to_obj(bm, name, mat)
    if smooth:
        for p in ob.data.polygons:
            if abs(p.normal.z) < 0.9:
                p.use_smooth = True
    return ob


def beam(a, b, w, mat, name='beam'):
    """trave a sezione quadrata da a a b (coordinate di gioco (u,v,z))"""
    A, B = P(*a), P(*b)
    d = B - A
    L = d.length
    if L < 1e-6:
        return None
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w; v.co.y *= w; v.co.z = (v.co.z + 0.5) * L
    q = d.normalized().to_track_quat('Z', 'Y')
    for v in bm.verts:
        v.co = q @ v.co + A
    return bm_to_obj(bm, name, mat)


def pole(a, b, r, mat, name='pole', seg=6):
    A, B = P(*a), P(*b)
    d = B - A
    L = d.length
    bm = bmesh.new()
    ring0, ring1 = [], []
    for i in range(seg):
        t = 2 * math.pi * i / seg
        ring0.append(bm.verts.new((math.cos(t) * r, math.sin(t) * r, 0)))
        ring1.append(bm.verts.new((math.cos(t) * r, math.sin(t) * r, L)))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
    bm.faces.new(ring1)
    q = d.normalized().to_track_quat('Z', 'Y')
    for v in bm.verts:
        v.co = q @ v.co + A
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bm_to_obj(bm, name, mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def roof_hip(u0, v0, u1, v1, z, h, mat, name='tetto', ridge_axis=None, thick=0.03):
    """tetto a padiglione con gronda spessa; ridge_axis 'u'/'v' o None (automatico)"""
    du, dv = u1 - u0, v1 - v0
    if ridge_axis is None:
        ridge_axis = 'u' if du >= dv else 'v'
    if ridge_axis == 'u':
        inset = dv / 2.0
        r0, r1 = P(u0 + inset, v0 + dv / 2, z + h), P(u1 - inset, v0 + dv / 2, z + h)
        if inset * 2 > du:
            r0 = r1 = P(u0 + du / 2, v0 + dv / 2, z + h)
    else:
        inset = du / 2.0
        r0, r1 = P(u0 + du / 2, v0 + inset, z + h), P(u0 + du / 2, v1 - inset, z + h)
        if inset * 2 > dv:
            r0 = r1 = P(u0 + du / 2, v0 + dv / 2, z + h)
    bm = bmesh.new()
    c = [bm.verts.new(P(u0, v0, z)), bm.verts.new(P(u1, v0, z)), bm.verts.new(P(u1, v1, z)), bm.verts.new(P(u0, v1, z))]
    cb = [bm.verts.new(P(u0, v0, z - thick)), bm.verts.new(P(u1, v0, z - thick)), bm.verts.new(P(u1, v1, z - thick)), bm.verts.new(P(u0, v1, z - thick))]
    if (r0 - r1).length < 1e-6:
        rr = bm.verts.new(r0)
        for i in range(4):
            bm.faces.new((c[i], c[(i + 1) % 4], rr))
    else:
        a = bm.verts.new(r0); b = bm.verts.new(r1)
        if ridge_axis == 'u':
            bm.faces.new((c[0], c[1], b, a))      # lato v0
            bm.faces.new((c[1], c[2], b))         # lato u1
            bm.faces.new((c[2], c[3], a, b))      # lato v1
            bm.faces.new((c[3], c[0], a))         # lato u0
        else:
            bm.faces.new((c[0], c[1], a))
            bm.faces.new((c[1], c[2], b, a))
            bm.faces.new((c[2], c[3], b))
            bm.faces.new((c[3], c[0], a, b))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((c[i], cb[i], cb[j], c[j]))
    bm.faces.new(cb)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm_to_obj(bm, name, mat)


def roof_gable(u0, v0, u1, v1, z, h, mat, axis='u', name='tetto', gable_mat=None, thick=0.03, overhang=0.0):
    """tetto a capanna: colmo lungo 'axis'.  Le testate triangolari (timpani) con gable_mat."""
    bm = bmesh.new()
    if axis == 'u':
        vm = (v0 + v1) / 2
        A = [P(u0, v0, z), P(u1, v0, z), P(u1, vm, z + h), P(u0, vm, z + h), P(u1, v1, z), P(u0, v1, z)]
    else:
        um = (u0 + u1) / 2
        A = [P(u0, v0, z), P(u0, v1, z), P(um, v1, z + h), P(um, v0, z + h), P(u1, v1, z), P(u1, v0, z)]
    vv = [bm.verts.new(a) for a in A]
    vb = [bm.verts.new(a - Vector((0, 0, thick))) for a in (A[0], A[1], A[4], A[5])]
    bm.faces.new((vv[0], vv[1], vv[2], vv[3]))
    bm.faces.new((vv[3], vv[2], vv[4], vv[5]))
    # spessore della gronda
    bm.faces.new((vv[0], vb[0], vb[1], vv[1]))
    bm.faces.new((vv[4], vb[2], vb[3], vv[5]))
    bm.faces.new((vb[0], vb[3], vb[2], vb[1]))
    bm.faces.new((vv[1], vb[1], vb[2], vv[4], vv[2]))
    bm.faces.new((vv[5], vb[3], vb[0], vv[0], vv[3]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bm_to_obj(bm, name, mat)
    return ob


def gable_wall(u0, v0, u1, v1, z, h, mat, axis='u', name='timpano'):
    """i due triangoli di muro sotto un tetto a capanna (rientrati appena)"""
    obs = []
    if axis == 'u':
        vm = (v0 + v1) / 2
        for uu in (u0, u1):
            obs.append(profile_extrude([(v0 - vm, 0), (v1 - vm, 0), (0, h)], 'v', vm, uu - 0.01, uu + 0.01, mat, name) if False else
                       new_obj(name, [P(uu, v0, z), P(uu, v1, z), P(uu, vm, z + h)], [(0, 1, 2)], mat))
    else:
        um = (u0 + u1) / 2
        for vv in (v0, v1):
            obs.append(new_obj(name, [P(u0, vv, z), P(u1, vv, z), P(um, vv, z + h)], [(0, 1, 2)], mat))
    return obs


def cone(cu, cv, r, z, h, mat, seg=20, name='cono'):
    return cylinder(cu, cv, r, z, z + h, mat, name, seg, r_top=0.0, cap=True, smooth=True)


def join(obs, name='unito'):
    obs = [o for o in obs if o is not None]
    if not obs:
        return None
    ctx = bpy.context
    for o in ctx.scene.objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    ctx.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    obs[0].name = name
    return obs[0]


def apron(nu, nv, ext=0.22, seed=1, z=0.004):
    """piazzale di terra battuta attorno all'impronta: alfa nel colore vertice 'a'"""
    rnd = random.Random(seed)
    cu, cv = nu / 2.0, nv / 2.0
    n = 40
    verts = [P(cu, cv, z)]
    alph = [1.0]
    rings = [(0.80, 1.0), (1.0, 0.75), (1.16, 0.0)]
    jit = [1 + (rnd.random() - 0.5) * 0.12 for _ in range(n)]
    for k, (rs, al) in enumerate(rings):
        for i in range(n):
            a = 2 * math.pi * i / n
            ca, sa = math.cos(a), math.sin(a)
            kq = 1.0 / max(abs(ca), abs(sa))
            rr = (0.80 + 0.20 * kq) * jit[i] * rs
            verts.append(P(cu + ca * (cu + ext) * rr * 0.92, cv + sa * (cv + ext) * rr * 0.92, z))
            alph.append(al)
    faces = []
    for i in range(n):
        faces.append((0, 1 + i, 1 + (i + 1) % n))
    for k in range(len(rings) - 1):
        o0, o1 = 1 + k * n, 1 + (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((o0 + i, o1 + i, o1 + j, o0 + j))
    ob = new_obj('piazzale', verts, faces, get_mat('terra'), colattr=alph, noshadow=True)
    _fix_normals(ob)
    ob.visible_shadow = False
    return ob


def write_meta(path, meta):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def sprite_ok(base):
    """vero se lo sprite grezzo è completo: json leggibile e png non vuoto con la firma PNG e il blocco finale IEND"""
    try:
        with open(base + '.json', encoding='utf-8') as f:
            m = json.load(f)
        if not m.get('w'):
            return False
        sz = os.path.getsize(base + '.png')
        if sz < 64:
            return False
        with open(base + '.png', 'rb') as f:
            if f.read(8) != bytes([137, 80, 78, 71, 13, 10, 26, 10]):
                return False
            f.seek(-12, 2)
            return b'IEND' in f.read(12)
    except Exception:
        return False


# ---------------------------------------------------------------- materiali con texture CC0 (Poly Haven, ambientCG)
ASSET_ROOT = os.path.join(os.path.expanduser('~'), 'Documents', 'Asset CC0 Medioevo')


def _tex_path(src, aid, kind, res='1k'):
    d = os.path.join(ASSET_ROOT, src, aid)
    if not os.path.isdir(d):
        return None
    for fn in os.listdir(d):
        if fn.endswith('.tmp'):
            continue
        if ('_' + kind + '_') in fn and res in fn:
            return os.path.join(d, fn)
    return None


def tex_mat(name, aid, tint=None, scale=8.0, rough=0.85, team=0.0, src='texture-polyhaven', lum_only=False, normal=0.6, metal=0.0, grime=0.35, soot=0.0, res='1k', dirt=False, soften=0.0, albedo=None, bands=None, herald=1.0):
    """materiale PBR da texture CC0 con proiezione a cubo sulle coordinate oggetto; tint moltiplica il colore.
    lum_only: usa solo la luminanza della texture (per la stoffa di squadra, che deve restare neutra)."""
    if name in _MATS:
        return _MATS[name]
    diff = _tex_path(src, aid, 'diff', res) or _tex_path(src, aid, 'diff', '2k' if res == '1k' else '1k')
    if diff is None:
        return None
    if res not in diff:
        res = '2k' if '2k' in diff else '1k'
    b = MB(name)
    mp = b.n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale, scale, scale)
    b.link(b.coord('Object'), mp.inputs['Vector'])
    def img(path, noncolor=False):
        t = b.n.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(path, check_existing=True)
        t.projection = 'BOX'; t.projection_blend = 0.3
        if noncolor:
            t.image.colorspace_settings.name = 'Non-Color'
        b.link(mp.outputs[0], t.inputs['Vector'])
        return t
    td = img(diff)
    col = td.outputs['Color']
    if lum_only:
        bw = b.n.new('ShaderNodeRGBToBW'); b.link(col, bw.inputs[0])
        lum = b.math('ADD', b.math('MULTIPLY', bw.outputs[0], 0.7), 0.55)
        col = b.mixc(1.0, (0.8, 0.8, 0.8), b.ramp(lum, [(0.0, (0, 0, 0)), (1.0, (1, 1, 1))]), 'MULTIPLY')
    if tint is not None:
        col = b.mixc(1.0, col, tuple(tint), 'MULTIPLY')
    if soften > 0 and albedo is not None:
        # contrasto attenuato verso l'albedo medio: i giunti scuri della foto non incupiscono la parete vista da lontano
        col = b.mixc(soften, col, tuple(albedo))
    if bands:
        # fasce orizzontali alterne (Genova: marmo bianco e pietra nera) sulla quota dell'oggetto; bands = (passo BU, colore scuro, quota di scuro)
        sz = b.n.new('ShaderNodeSeparateXYZ'); b.link(b.coord('Object'), sz.inputs[0])
        fr = b.math('FRACT', b.math('MULTIPLY', sz.outputs[2], 1.0 / bands[0]))
        dk = b.math('LESS_THAN', fr, bands[2])
        bw_ = b.n.new('ShaderNodeRGBToBW'); b.link(col, bw_.inputs[0])
        darkc = b.mixc(1.0, b.mixc(0.0, bw_.outputs[0], bw_.outputs[0]), tuple(x / max(1e-3, sum(albedo) / 3.0) for x in bands[1]), 'MULTIPLY')
        col = b.mixc(dk, col, darkc)
    nrm = None
    np_ = _tex_path(src, aid, 'nor_gl', res)
    if np_:
        tn = img(np_, True)
        nm = b.n.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = normal
        b.link(tn.outputs['Color'], nm.inputs['Color'])
        nrm = nm.outputs[0]
    rp = _tex_path(src, aid, 'rough', res)
    rgh = rough
    if rp:
        tr = img(rp, True)
        rgh = tr.outputs['Color']
    b.bsdf.inputs['Metallic'].default_value = 1.0 if metal >= 0.5 else 0.0      # metallo: interruttore 0/1
    if metal < 0.5 and src == 'texture-polyhaven' and aid in ('rough_linen', 'hessian_230'):
        for inp in b.bsdf.inputs:                                               # stoffa: lucentezza radente (Sheen)
            if inp.name == 'Sheen Weight':
                inp.default_value = 0.35
            elif inp.name == 'Sheen Roughness':
                inp.default_value = 0.5
    m = b.finish(col, rgh, nrm, grime, team=team, ground_dirt=dirt, soot=soot, herald=herald)
    _MATS[name] = m
    return m


# materiali degli edifici con texture CC0 (si possono disattivare con GG_TEX=0)
# materiale -> (texture CC0, ALBEDO MEDIO di arrivo in lineare, scala).  La tinta si calcola dalla media della texture, così
# il colore medio è quello voluto (pietraforte bruno-grigia, travertino chiaro, laterizio senese...) e restano le variazioni
TEXMAP = {
    # (texture, albedo medio lineare voluto, ripetizioni per BU, opzioni).  Scala dei conci: gli edifici del gioco sono «in
    # miniatura» (muro della casa alto 0,66 BU, meno di un uomo): un corso di conci vale ~0,10-0,12 BU come nei procedurali.
    'pietra': ('white_sandstone_bricks', (0.50, 0.40, 0.27), 0.80),                     # pietraforte a bozze, ocra bruna
    'pietra_chiara': ('sandstone_blocks_08', (0.66, 0.60, 0.48), 1.60, {'soften': 0.1, 'normal': 0.7}),                 # travertino / calcare squadrato
    'serena': ('white_sandstone_bricks', (0.40, 0.42, 0.42), 0.95),                     # pietra serena grigio azzurra
    'mattone': ('castle_brick_02_red', (0.56, 0.27, 0.16), 1.10),                       # laterizio senese
    'legno': ('weathered_brown_planks', (0.30, 0.19, 0.11), 1.0, {'normal': 0.3}),
    'legno_chiaro': ('weathered_brown_planks', (0.48, 0.35, 0.21), 1.0, {'normal': 0.3}),
    # stili delle città di mare e della Sicilia (lotto D)
    'calcarenite': ('sandstone_blocks_08', (0.66, 0.50, 0.30), 1.60, {'soften': 0.1, 'normal': 0.7}),                   # Palermo: conci squadrati dorati
    'lavica': ('white_sandstone_bricks', (0.075, 0.068, 0.062), 1.3, {'soften': 0.5, 'grime': 0.1}),   # pietra lavica dell'Etna
    'marmo_bianco': ('marble_01', (0.78, 0.76, 0.70), 1.4, {'soften': 0.45}),
    'fasce_gn': ('white_sandstone_bricks', (0.74, 0.72, 0.66), 1.1, {'soften': 0.4, 'bands': (0.12, (0.10, 0.10, 0.105), 0.38)}),  # Genova: fasce bianche e nere
    'pietra_gn': ('white_sandstone_bricks', (0.47, 0.45, 0.41), 0.85),                 # pietra di promontorio grigia (Genova)
    'ardesia': ('roof_slates_02', (0.20, 0.22, 0.25), 1.3, {'dirt': False, 'normal': 0.5}),     # lastre d'ardesia di Lavagna
    'intonaco_rosso': ('red_plaster_weathered', (0.50, 0.17, 0.11), 0.8, {'normal': 0.25}),      # rosso veneziano
    'intonaco_chiaro': ('plastered_stone_wall', (0.74, 0.67, 0.52), 0.7, {'soften': 0.55, 'normal': 0.25}),  # intonaco a calce chiaro (Sicilia)
    'istria': ('sandstone_blocks_08', (0.80, 0.79, 0.74), 1.6, {'soften': 0.2, 'normal': 0.6}),                # pietra d'Istria bianca
    'cupola_rossa': ('red_plaster_weathered', (0.46, 0.13, 0.08), 1.2, {'normal': 0.2, 'dirt': False}),  # cupole di S. Giovanni degli Eremiti
    'piombo': ('roof_slates_02', (0.30, 0.31, 0.32), 2.0, {'soften': 0.6, 'normal': 0.15, 'dirt': False}),   # lastre di piombo delle cupole veneziane
    'scafo': ('weathered_brown_planks', (0.26, 0.16, 0.09), 2.4, {'normal': 0.35, 'dirt': False, 'soften': 0.25}),  # fasciame delle navi
    'ponte_nave': ('weathered_brown_planks', (0.46, 0.34, 0.21), 2.4, {'normal': 0.3, 'dirt': False}),
}


def _tex_mean(aid, res='2k'):
    """colore medio (lineare) della diffusa di una texture CC0"""
    p = _tex_path('texture-polyhaven', aid, 'diff', '1k') or _tex_path('texture-polyhaven', aid, 'diff', res)
    if p is None:
        return None
    import numpy as _np
    img = bpy.data.images.load(p, check_existing=True)
    n = img.size[0] * img.size[1] * 4
    a = _np.empty(n, _np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(-1, 4)[::7, :3]
    if not img.is_float and img.colorspace_settings.name == 'sRGB':
        # Image.pixels di un JPG/PNG a 8 bit restituisce i valori CODIFICATI sRGB (non lineari): si linearizzano prima della
        # media, altrimenti la tinta che porta la texture all'albedo voluto risulta 3-4 volte troppo bassa (edifici «troppo scuri»)
        a = _np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return a.mean(axis=0)


def _albedo_tint(aid, albedo):
    m = _tex_mean(aid)
    if m is None:
        return albedo
    return tuple(float(min(6.0, albedo[k] / max(1e-3, m[k]))) for k in range(3))


def with_stemma(mat, name=None):
    """copia del materiale con lo strato STEMMA: AOV 'stemma' = 1 e 'stemma_uv' = coordinate UV della mesh (u, v lineari);
    il gioco vi campiona lo stemma della civiltà (vedi LEGGIMI, strato stemma)"""
    name = name or (mat.name + '_stemma')
    if name in _MATS:
        return _MATS[name]
    m = mat.copy(); m.name = name
    nt = m.node_tree
    a = nt.nodes.new('ShaderNodeOutputAOV'); a.aov_name = 'stemma'; a.inputs['Value'].default_value = 1.0
    x = nt.nodes.new('ShaderNodeOutputAOV'); x.aov_name = 'stemma_uv'
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'], sep.inputs[0])
    cmb = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new(sep.outputs[0], cmb.inputs[0]); nt.links.new(sep.outputs[1], cmb.inputs[1])
    nt.links.new(cmb.outputs[0], x.inputs['Color'])
    _MATS[name] = m
    return m


HERALD = {'P': 0.0, 'S': 0.5, 'G': 1.0}


def team_mat(sel='G', aid='rough_linen', scale=10.0):
    """stoffa neutra chiara (luminanza 0,8, trama CC0) moltiplicata nel gioco per P, S (colori araldici della civiltà) o G
    (colore del giocatore): vedi g2/research/colori-fazioni.md, § 3"""
    v = HERALD.get(sel, sel)
    nm = 'squadra_%s_%s' % (aid, sel)
    m = tex_mat(nm, aid, None, scale, 0.9, team=1.0, lum_only=True, herald=v)
    if m is not None:
        return m
    if nm in _MATS:
        return _MATS[nm]
    b = MB(nm)
    nz = b.noise(b.coord('Object'), 80.0, 3, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.74, 0.74, 0.74)), (0.7, (0.84, 0.84, 0.84))])
    m = b.finish(col, 0.9, None, 0.3, team=1.0, ground_dirt=False, herald=v)
    _MATS[nm] = m
    return m


def shield_mat(TM_name='scudo_squadra'):
    """faccia dello scudo: stoffa/legno dipinto di squadra (neutro, maschera team) + strato stemma (AOV stemma e stemma_uv)"""
    if TM_name in _MATS:
        return _MATS[TM_name]
    b = MB(TM_name)
    tc = b.n.new('ShaderNodeTexCoord')
    nz = b.noise(b.coord('Object'), 60.0, 3, 0.6)
    col = b.ramp(nz.outputs['Fac'], [(0.3, (0.74, 0.74, 0.74)), (0.7, (0.84, 0.84, 0.84))])
    # campo P con la figura S al centro (ellisse alta: giglio, croce, aquila, leone... in forma generica); il bordo G è nel cerchio di ferro
    sep0 = b.n.new('ShaderNodeSeparateXYZ'); b.link(tc.outputs['UV'], sep0.inputs[0])
    du = b.math('MULTIPLY', b.math('SUBTRACT', sep0.outputs[0], 0.5), 1.0 / 0.2)
    dv = b.math('MULTIPLY', b.math('SUBTRACT', sep0.outputs[1], 0.56), 1.0 / 0.27)
    r2 = b.math('ADD', b.math('MULTIPLY', du, du), b.math('MULTIPLY', dv, dv))
    her = b.math('MULTIPLY', b.math('LESS_THAN', r2, 1.0), 0.5)
    m = b.finish(col, 0.6, b.bump(nz.outputs['Fac'], 0.15, 0.003, b.bevel_normal(0.006)), 0.35, team=1.0, ground_dirt=False, herald=her)
    b.aov(1.0, 'stemma')
    x = b.n.new('ShaderNodeOutputAOV'); x.aov_name = 'stemma_uv'
    sep = b.n.new('ShaderNodeSeparateXYZ'); b.link(tc.outputs['UV'], sep.inputs[0])
    cmb = b.n.new('ShaderNodeCombineXYZ'); b.link(sep.outputs[0], cmb.inputs[0]); b.link(sep.outputs[1], cmb.inputs[1])
    b.link(cmb.outputs[0], x.inputs['Color'])
    _MATS[TM_name] = m
    return m
