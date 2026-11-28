# -*- coding: utf-8 -*-
"""
Edifici arabo-normanni di Palermo (aspetto del 1282-1296), parametrici e in metri, per la scena del video «Duecento».
Usa il kit di edifici.py (copia da video/volo): Kit (bmesh), Fac (facciata: a lungo il muro, b in quota, d verso l'esterno).
Convenzione: facciata principale sul piano y = 0 rivolta verso -Y; rotazione in scena con place().
Scelte (vedi ../fonti.md): conci di calcarenite dorata, archi ogivali a ghiera rientrante, ghiere bicrome con pietra lavica,
cupole emisferiche INTONACATE A CALCE CHIARA (non rosse: il rosso è del restauro Patricolo 1882-86), terrazze piane,
fasce cufiche, bandiere a pali d'oro e di rosso (Aragona, 1282-1296).
"""
import math, random
import bpy, bmesh
from mathutils import Vector, Matrix
import edifici as E
from edifici import srgb, Kit, Fac, NB, faces_of

Z = Vector((0, 0, 1))


# ================================================================== materiali siciliani
def m_calce(name, c=(236, 224, 206), pink=(232, 204, 192)):
    """intonaco a calce delle cupole: bianco caldo con velature rosate, patina grigio-bruna che cola, cavillature"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    nz = B.noise(obj, 0.7, 5, 0.6)
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.9), srgb(c), srgb(pink))
    # patina: strisce verticali (rumore stirato in Z) più scure verso il basso
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2.5, 2.5, 0.25); B.L.new(obj, mp.inputs['Vector'])
    st = B.n('ShaderNodeTexNoise'); st.inputs['Scale'].default_value = 3.0; st.inputs['Detail'].default_value = 6
    B.L.new(mp.outputs['Vector'], st.inputs['Vector'])
    pat = B.math('MULTIPLY', B.math('MAXIMUM', B.math('SUBTRACT', st.outputs['Fac'], 0.48), 0.0), 1.6)
    col = B.mix(pat, col, srgb((150, 138, 120)))
    fine = B.noise(obj, 14.0, 4, 0.6)
    col = B.mix(0.3, col, B.ramp(fine.outputs['Fac'], [(0.3, (0.9, 0.9, 0.9)), (0.7, (1.05, 1.05, 1.05))]), 'MULTIPLY')
    B.bump(B.math('ADD', fine.outputs['Fac'], B.math('MULTIPLY', nz.outputs['Fac'], 0.5)), 0.18, 0.02)
    B.b.inputs['Roughness'].default_value = 0.9
    return B.done(col, srgb(c))


def m_cufica(name, base=(196, 160, 104)):
    """fascia con iscrizione cufica: aste verticali alte e basse, linea di base, intrecci in alto; incise (scure) e in rilievo"""
    B = NB(name)
    v, obj, sp = B.wallvec()
    sx = B.n('ShaderNodeSeparateXYZ'); B.L.new(v, sx.inputs[0])
    u = sx.outputs['X']; z = sx.outputs['Y']
    zz = B.math('FRACT', B.math('MULTIPLY', z, 1 / 0.9))                       # quota relativa nella fascia (alta 0.9 m)
    cell = B.math('FLOOR', B.math('MULTIPLY', u, 1 / 0.16))
    cb = B.n('ShaderNodeCombineXYZ'); B.L.new(cell, cb.inputs[0])
    wn = B.n('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '3D'; B.L.new(cb.outputs[0], wn.inputs['Vector'])
    fu = B.math('FRACT', B.math('MULTIPLY', u, 1 / 0.16))
    stem = B.math('LESS_THAN', B.math('ABSOLUTE', B.math('SUBTRACT', fu, 0.5)), 0.14)
    top = B.math('ADD', 0.35, B.math('MULTIPLY', wn.outputs['Value'], 0.5))       # altezza dell'asta
    inband = B.math('MULTIPLY', B.math('GREATER_THAN', zz, 0.18), B.math('LESS_THAN', zz, top))
    strokes = B.math('MULTIPLY', B.math('MULTIPLY', stem, inband), B.math('GREATER_THAN', wn.outputs['Value'], 0.15))
    base_l = B.math('MULTIPLY', B.math('GREATER_THAN', zz, 0.17), B.math('LESS_THAN', zz, 0.27))
    wave = B.n('ShaderNodeTexWave'); wave.inputs['Scale'].default_value = 1.2; wave.inputs['Distortion'].default_value = 3.0
    B.L.new(v, wave.inputs['Vector'])
    knots = B.math('MULTIPLY', B.math('GREATER_THAN', zz, 0.72), B.math('GREATER_THAN', wave.outputs['Fac'], 0.72))
    glyph = B.math('MINIMUM', B.math('ADD', B.math('ADD', strokes, base_l), knots), 1.0)
    edge = B.math('MULTIPLY', B.math('LESS_THAN', zz, 0.08), 1.0)
    nz = B.noise(obj, 2.0, 5, 0.6)
    bc = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.4), srgb(base), srgb((168, 132, 84)))
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', 1.0, glyph), 0.55), bc, srgb((92, 70, 46)))    # fondo inciso scuro, lettere chiare
    col = B.mix(edge, col, srgb((120, 96, 66)))
    B.bump(B.math('ADD', glyph, B.math('MULTIPLY', nz.outputs['Fac'], 0.2)), 0.9, 0.03)
    return B.done(col, srgb(base))


def m_mosaico(name):
    """tessere d'oro con figure appena accennate (accento sulle torri del Palazzo Reale)"""
    B = NB(name)
    v, obj, sp = B.wallvec()
    br = B.n('ShaderNodeTexBrick'); br.inputs['Scale'].default_value = 1.0
    br.inputs['Brick Width'].default_value = 0.025; br.inputs['Row Height'].default_value = 0.025; br.inputs['Mortar Size'].default_value = 0.003
    br.inputs['Color1'].default_value = (1, 1, 1, 1); br.inputs['Color2'].default_value = (0.8, 0.8, 0.8, 1); br.inputs['Mortar'].default_value = (0.3, 0.3, 0.3, 1)
    B.L.new(v, br.inputs['Vector'])
    fig = B.noise(obj, 0.6, 3, 0.5)
    m = B.math('GREATER_THAN', fig.outputs['Fac'], 0.58)
    col = B.mix(m, srgb((214, 168, 70)), srgb((40, 70, 64)))
    col = B.mix(1.0, col, br.outputs['Color'], 'MULTIPLY')
    B.b.inputs['Metallic'].default_value = 0.65; B.b.inputs['Roughness'].default_value = 0.35
    return B.done(col, srgb((214, 168, 70)))


def m_pali(name):
    """bandiera d'Aragona: pali d'oro e di rosso (4 pali rossi su 9 fasce verticali), coordinate UV"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(tc.outputs['UV'], sp.inputs[0])
    f = B.math('GREATER_THAN', B.math('FRACT', B.math('MULTIPLY', sp.outputs['X'], 4.5)), 0.5)
    nz = B.noise(tc.outputs['Object'], 6.0, 4, 0.6)
    col = B.mix(f, srgb((207, 158, 50)), srgb((179, 38, 42)))
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.25), col, (0.3, 0.25, 0.2), 'MULTIPLY')
    B.b.inputs['Roughness'].default_value = 0.95
    try:
        B.b.inputs['Sheen Weight'].default_value = 0.4
    except Exception:
        pass
    return B.done(col, srgb((207, 158, 50)))


def m_mare(name):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    mp = B.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 2.2, 1.0); B.L.new(tc.outputs['Object'], mp.inputs['Vector'])
    w1 = B.noise(mp.outputs['Vector'], 0.9, 6, 0.6)
    w2 = B.noise(tc.outputs['Object'], 0.012, 3, 0.5)
    col = B.mix(w2.outputs['Fac'], srgb((18, 62, 84)), srgb((40, 96, 108)))
    B.bump(w1.outputs['Fac'], 0.25, 0.05)
    B.b.inputs['Roughness'].default_value = 0.08
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.6
    except Exception:
        pass
    return B.done(col, srgb((24, 70, 90)))


def m_vasca(name):
    """acqua ferma delle peschiere: verde-azzurra, riflettente"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord')
    w1 = B.noise(tc.outputs['Object'], 1.5, 4, 0.5)
    col = B.mix(w1.outputs['Fac'], srgb((30, 66, 64)), srgb((44, 86, 80)))
    B.bump(w1.outputs['Fac'], 0.06, 0.02)
    B.b.inputs['Roughness'].default_value = 0.04
    try:
        B.b.inputs['Specular IOR Level'].default_value = 0.7
    except Exception:
        pass
    return B.done(col, srgb((36, 76, 72)))


def m_tronco_palma(name):
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    sp = B.n('ShaderNodeSeparateXYZ'); B.L.new(obj, sp.inputs[0])
    ring = B.math('ABSOLUTE', B.math('SINE', B.math('MULTIPLY', sp.outputs['Z'], 2 * math.pi / 0.22)))
    nz = B.noise(obj, 5.0, 5, 0.6)
    col = B.mix(ring, srgb((84, 66, 46)), srgb((132, 112, 84)))
    col = B.mix(B.math('MULTIPLY', nz.outputs['Fac'], 0.4), col, (0.3, 0.27, 0.22), 'MULTIPLY')
    B.bump(B.math('ADD', ring, B.math('MULTIPLY', nz.outputs['Fac'], 0.4)), 0.8, 0.04)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb((110, 90, 66)))


def m_rand(name, c, var=0.25, rough=0.7):
    import paesaggio as PA
    return PA.m_rand(name, c, var, rough)


def m_suolo(name, c1, c2, c3=None, scale=0.08):
    """suolo a chiazze (orti, terra battuta, prato secco)"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    n1 = B.noise(obj, scale, 6, 0.6); n2 = B.noise(obj, scale * 12, 5, 0.6)
    col = B.mix(n1.outputs['Fac'], srgb(c1), srgb(c2))
    if c3:
        col = B.mix(B.math('GREATER_THAN', n2.outputs['Fac'], 0.58), col, srgb(c3))
    col = B.mix(0.4, col, B.ramp(n2.outputs['Fac'], [(0.3, (0.85, 0.85, 0.85)), (0.7, (1.1, 1.1, 1.1))]), 'MULTIPLY')
    B.bump(n2.outputs['Fac'], 0.3, 0.03)
    B.b.inputs['Roughness'].default_value = 0.95
    return B.done(col, srgb(c1))


def m_pavimento(name, c1, c2, cm, bw, rh, mortar, var, bumps):
    """conci posati in piano: stesso disegno di m_conci ma sul piano XY"""
    m = E.m_conci(name, c1, c2, cm, bw, rh, mortar, var, bumps)
    nt = m.node_tree
    cb = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeCombineXYZ'][0]
    sp = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeSeparateXYZ'][0]
    for i in (0, 1):
        for l in list(cb.inputs[i].links):
            nt.links.remove(l)
    nt.links.new(sp.outputs['X'], cb.inputs[0]); nt.links.new(sp.outputs['Y'], cb.inputs[1])
    return m


def m_fogliame(name, c1, c2, c3):
    """fogliame denso e mosso: macchie di colore a due scale, rilievo forte a ciuffi di foglie (coordinate oggetto)"""
    B = NB(name)
    tc = B.n('ShaderNodeTexCoord'); obj = tc.outputs['Object']
    oi = B.n('ShaderNodeObjectInfo')
    n1 = B.noise(obj, 2.2, 5, 0.6); n2 = B.noise(obj, 11.0, 4, 0.7)
    vo = B.n('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 7.0; B.L.new(obj, vo.inputs['Vector'])
    col = B.mix(n1.outputs['Fac'], srgb(c1), srgb(c2))
    col = B.mix(B.math('MULTIPLY', B.math('SUBTRACT', 1.0, vo.outputs['Distance']), 0.6), col, srgb(c3))
    col = B.mix(B.math('MULTIPLY', oi.outputs['Random'], 0.35), col, srgb((60, 80, 30)))
    col = B.mix(B.math('MULTIPLY', B.math('LESS_THAN', vo.outputs['Distance'], 0.12), 0.8), col, srgb((10, 22, 8)))
    B.bump(B.math('ADD', vo.outputs['Distance'], B.math('MULTIPLY', n2.outputs['Fac'], 0.7)), 1.0, 0.12)
    B.b.inputs['Roughness'].default_value = 0.45
    return B.done(col, srgb(c1))


MY_EXTRA = {
    'carne': lambda: E.m_flat('carne', srgb((128, 38, 32)), 0.55),
    'grasso': lambda: E.m_flat('grasso', srgb((226, 206, 184)), 0.6),
    'pesce': lambda: E.m_flat('pesce', srgb((168, 176, 184)), 0.25, 0.4),
    'tonno': lambda: E.m_flat('tonno', srgb((60, 66, 84)), 0.3, 0.3),
    'verdura': lambda: m_rand('verdura', srgb((78, 120, 44)), 0.3, 0.6),
    'pelle': lambda: E.m_flat('pelle', srgb((176, 128, 96)), 0.6),
    'v_verde': lambda: m_rand('v_verde', srgb((69, 107, 60)), 0.15, 0.9),
    'v_azzurro': lambda: m_rand('v_azzurro', srgb((48, 80, 140)), 0.15, 0.9),
    'v_bruno': lambda: m_rand('v_bruno', srgb((107, 74, 48)), 0.15, 0.9),
    'v_bigio': lambda: m_rand('v_bigio', srgb((138, 129, 114)), 0.15, 0.9),
    'v_rosso': lambda: m_rand('v_rosso', srgb((150, 50, 40)), 0.15, 0.9),
    'v_bianco': lambda: m_rand('v_bianco', srgb((220, 210, 190)), 0.1, 0.9),
}


MY = {
    'tufo': lambda: E.m_conci('tufo', srgb((214, 178, 116)), srgb((192, 152, 94)), srgb((206, 186, 146)), 0.56, 0.30, 0.009, 0.45, 0.4),
    'tufo_s': lambda: E.m_conci('tufo_s', srgb((216, 182, 122)), srgb((196, 158, 100)), srgb((206, 186, 146)), 0.34, 0.21, 0.01, 0.4, 0.35),
    'tufo_l': lambda: E.m_conci('tufo_l', srgb((226, 200, 148)), srgb((210, 182, 130)), srgb((214, 196, 160)), 0.5, 0.28, 0.006, 0.25, 0.25),
    'lava': lambda: E.m_conci('lava', srgb((58, 54, 52)), srgb((44, 41, 40)), srgb((90, 84, 78)), 0.4, 0.25, 0.008, 0.3, 0.5),
    'calce': lambda: m_calce('calce'),
    'calce_b': lambda: m_calce('calce_b', (240, 234, 222), (236, 226, 212)),
    'cufica': lambda: m_cufica('cufica'),
    'mosaico': lambda: m_mosaico('mosaico'),
    'pali': lambda: m_pali('pali'),
    'mare': lambda: m_mare('mare'),
    'vasca': lambda: m_vasca('vasca'),
    'int_pa': lambda: E.m_intonaco('int_pa', srgb((220, 200, 166)), srgb((200, 166, 110))),
    'int_pa2': lambda: E.m_intonaco('int_pa2', srgb((214, 190, 150)), srgb((200, 166, 110))),
    'int_pa3': lambda: E.m_intonaco('int_pa3', srgb((224, 210, 184)), srgb((200, 166, 110))),
    'int_pa4': lambda: E.m_intonaco('int_pa4', srgb((206, 170, 132)), srgb((190, 150, 100))),
    'int_pa5': lambda: E.m_intonaco('int_pa5', srgb((216, 180, 116)), srgb((196, 160, 104))),
    'int_pa6': lambda: E.m_intonaco('int_pa6', srgb((214, 172, 150)), srgb((196, 160, 104))),
    'int_pa7': lambda: E.m_intonaco('int_pa7', srgb((200, 196, 176)), srgb((180, 160, 120))),
    'int_pa8': lambda: E.m_intonaco('int_pa8', srgb((190, 150, 104)), srgb((170, 130, 90))),
    'scafo': lambda: E.m_legno('scafo', (0.13, 0.08, 0.05)),
    'pietra_mura': lambda: E.m_conci('pietra_mura', srgb((164, 134, 92)), srgb((136, 108, 74)), srgb((150, 132, 104)), 0.6, 0.32, 0.01, 0.45, 0.45),
    'selciato_chiaro': lambda: m_pavimento('selciato_chiaro', srgb((232, 222, 198)), srgb((214, 202, 176)), srgb((180, 168, 144)), 0.7, 0.45, 0.02, 0.3, 0.4),
    'vela': lambda: E.m_tela('vela', srgb((240, 232, 210)), srgb((226, 214, 188)), 'X', 1.2),
    'tronco_palma': lambda: m_tronco_palma('tronco_palma'),
    'foglia_palma': lambda: m_rand('foglia_palma', srgb((78, 102, 44)), 0.28, 0.6),
    'fronda_secca': lambda: m_rand('fronda_secca', srgb((146, 118, 74)), 0.25, 0.9),
    'datteri': lambda: E.m_flat('datteri', srgb((84, 44, 18)), 0.45),
    'foglia_agrume': lambda: m_fogliame('foglia_agrume', (30, 58, 22), (52, 86, 34), (78, 110, 44)),
    'arancia': lambda: E.m_flat('arancia', srgb((236, 128, 22)), 0.4),
    'limone': lambda: E.m_flat('limone', srgb((230, 200, 50)), 0.4),
    'corteccia_a': lambda: E.m_flat('corteccia_a', srgb((78, 66, 52)), 0.9),
    'terra_orto': lambda: m_suolo('terra_orto', (104, 78, 50), (78, 60, 40), (82, 98, 44), 0.12),
    'terra_batt': lambda: m_suolo('terra_batt', (156, 134, 102), (132, 112, 86), (112, 104, 70), 0.1),
    'giardino': lambda: m_suolo('giardino', (74, 92, 40), (96, 102, 50), (120, 110, 64), 0.1),
    'selciato': lambda: m_pavimento('selciato', srgb((214, 198, 166)), srgb((192, 176, 146)), srgb((160, 146, 120)), 0.6, 0.4, 0.025, 0.35, 0.5),
    'mattone_pa': lambda: E.m_conci('mattone_pa', srgb((170, 96, 62)), srgb((146, 80, 52)), srgb((200, 180, 150)), 0.28, 0.07, 0.014, 0.3, 0.5),
    'tenda': lambda: E.m_tela('tenda_pa', srgb((200, 160, 90)), srgb((226, 214, 180))),
    'tenda_r': lambda: E.m_tela('tenda_pa_r', srgb((170, 50, 40)), srgb((226, 214, 180))),
}
MY.update(MY_EXTRA)
_orig_MAT = E.MAT


def MAT(k):
    if k in MY:
        if k in E._M and E._M[k].name in bpy.data.materials:
            return E._M[k]
        E._M[k] = MY[k]()
        return E._M[k]
    return _orig_MAT(k)


E.MAT = MAT


# ================================================================== geometria di base
def ogive(a0, a1, bs, k=0.75, seg=6, off=0.0):
    """arco acuto (due centri) di luce a0..a1, imposta bs; k = raggio/luce (0.5 tondo, 1 equilatero); off = arco parallelo"""
    w = a1 - a0
    R = max(k * w, w / 2 + 1e-4)
    cL = a0 + R; cR = a1 - R; mid = (a0 + a1) / 2
    Ro = R + off
    th = math.acos(max(-1.0, min(1.0, (mid - cL) / Ro)))
    left = [(cL + Ro * math.cos(math.pi + (th - math.pi) * i / seg), bs + Ro * math.sin(math.pi + (th - math.pi) * i / seg)) for i in range(seg + 1)]
    right = [(cR + Ro * math.cos((math.pi - th) * (1 - i / seg)), bs + Ro * math.sin((math.pi - th) * (1 - i / seg))) for i in range(1, seg + 1)]
    return left + right


def ogive_h(w, k=0.75):
    R = max(k * w, w / 2 + 1e-4)
    th = math.acos(max(-1.0, min(1.0, (w / 2 - R) / R)))
    return R * math.sin(th)


def ring(F, a0, a1, bs, t, d0, d1, m, m2=None, k=0.75, seg=6):
    """ghiera di conci attorno all'arco acuto (bicroma se m2)"""
    I = ogive(a0, a1, bs, k, seg, 0.0)
    O = ogive(a0, a1, bs, k, seg, t)
    for i in range(len(I) - 1):
        mm = m2 if (m2 and i % 2) else m
        F.poly([I[i], O[i], O[i + 1], I[i + 1]], d0, d1, mm)


def blind_arch(F, a0, a1, b0, bs, top, D=0.3, t=0.26, k=0.75, m='tufo', mr=None, mr2=None, win=None, el=0.0, er=0.0, seg=6):
    """arco cieco a ghiera rientrante: pennacchi a filo D, ghiera interna a 0.55 D, fondo a 0; win = feritoia/finestra/bifora"""
    w = a1 - a0
    R = max(k * w, w / 2 + 1e-4)
    O = ogive(a0, a1, bs, k, seg)
    F.poly([(a0 - el, bs)] + O + [(a1 + er, bs), (a1 + er, top), (a0 - el, top)], 0, D, m)
    mr = mr or m
    if w > 2 * t + 0.2:
        ki = (R - t) / (w - 2 * t)
        ring(F, a0 + t, a1 - t, bs, t, 0, D * 0.55, mr, mr2, ki, seg)
        F.rect(a0, b0, a0 + t, bs, 0, D * 0.55, mr); F.rect(a1 - t, b0, a1, bs, 0, D * 0.55, mr)
        ai0, ai1 = a0 + t, a1 - t
    else:
        ai0, ai1 = a0, a1
    am = (a0 + a1) / 2
    if win == 'feritoia':
        ww = min(0.36, (ai1 - ai0) * 0.3)
        hb = bs - 0.2 - (bs - b0) * 0.35
        F.dark([(am - ww / 2, hb)] + ogive(am - ww / 2, am + ww / 2, bs - 0.15, 0.75, 4)[0:] + [(am + ww / 2, hb)])
    elif win == 'finestra':
        ww = (ai1 - ai0) * 0.5
        hb = b0 + (bs - b0) * 0.45
        F.dark([(am - ww / 2, hb)] + ogive(am - ww / 2, am + ww / 2, bs, 0.75, 5) + [(am + ww / 2, hb)])
        F.rect(am - ww / 2 - 0.1, hb - 0.12, am + ww / 2 + 0.1, hb, 0, 0.1, mr)
    elif win == 'bifora':
        bifora(F, am, b0 + (bs - b0) * 0.4, (ai1 - ai0) * 0.72, (bs - b0) * 0.6 + ogive_h(ai1 - ai0, k) * 0.6, mr, mr2 or 'lava', d=0.0)


def arcade(F, a0, a1, b0, top, n, pier=0.7, D=0.3, t=0.26, k=0.75, m='tufo', mr=None, mr2=None, wins=None, drop=0.35, seg=6):
    """serie di archi ciechi su lesene (ritmo delle facciate normanne)"""
    w = (a1 - a0 - (n + 1) * pier) / n
    bs = top - drop - ogive_h(w, k)
    for i in range(n):
        x0 = a0 + pier + i * (w + pier); x1 = x0 + w
        F.rect(x0 - pier, b0, x0, bs, 0, D, m)
        if i == n - 1:
            F.rect(x1, b0, x1 + pier, bs, 0, D, m)
        win = wins[i % len(wins)] if wins else None
        blind_arch(F, x0, x1, b0, bs, top, D, t, k, m, mr, mr2, win, pier / 2 + (pier / 2 if i == 0 else 0), pier / 2 + (pier / 2 if i == n - 1 else 0), seg)
    return bs


def win_ogiva(F, a, b, w, h, m='tufo', m2=None, t=0.2):
    bs = b + h - ogive_h(w)
    F.dark([(a - w / 2, b)] + ogive(a - w / 2, a + w / 2, bs) + [(a + w / 2, b)])
    ring(F, a - w / 2, a + w / 2, bs, t, 0, 0.1, m, m2)
    F.rect(a - w / 2 - t, b, a - w / 2, bs, 0, 0.1, m); F.rect(a + w / 2, b, a + w / 2 + t, bs, 0, 0.1, m)
    F.rect(a - w / 2 - t, b - 0.12, a + w / 2 + t, b, 0, 0.14, m)


def feritoia(F, a, b, w=0.28, h=1.3):
    bs = b + h - ogive_h(w)
    F.dark([(a - w / 2, b)] + ogive(a - w / 2, a + w / 2, bs, 0.75, 4) + [(a + w / 2, b)])


def bifora(F, a, b, w, h, m='tufo', m2='lava', d=0.0):
    """bifora ogivale: arco di scarico bicromo, due luci acute, colonnina di marmo con capitello"""
    a0, a1 = a - w / 2, a + w / 2
    bs = b + h - ogive_h(w)
    col = 0.18
    lw = (w - col) / 2
    bl = bs - 0.1
    F.poly([(a0, bl)] + ogive(a0, a1, bs) + [(a1, bl)], d - 0.02, d + 0.01, 'tufo_l')
    for l0 in (a0, a0 + lw + col):
        l1 = l0 + lw
        blh = bl - ogive_h(lw) * 0.0
        F.dark([(l0, b)] + ogive(l0, l1, blh - ogive_h(lw) + ogive_h(lw), 0.75, 4)[0:] + [(l1, b)], d + 0.015)
    cx = a0 + lw + col / 2
    p = F.P(cx, 0, d + 0.1)
    F.K.cyl((p.x, p.y), 0.06, 0.055, p.z + b + 0.12, p.z + bl - 0.15, 'marmo_b', 8)
    F.rect(cx - 0.13, bl - 0.17, cx + 0.13, bl + 0.02, d, d + 0.2, 'marmo_b')
    F.rect(cx - 0.1, b, cx + 0.1, b + 0.12, d, d + 0.18, 'marmo_b')
    ring(F, a0, a1, bs, 0.24, d, d + 0.1, m, m2)
    F.rect(a0 - 0.24, b, a0, bs, d, d + 0.1, m); F.rect(a1, b, a1 + 0.24, bs, d, d + 0.1, m)
    F.rect(a0 - 0.3, b - 0.14, a1 + 0.3, b, d, d + 0.16, m)


def cufica(F, a0, a1, b, h=0.9, d=0.12):
    F.rect(a0, b - 0.12, a1, b, 0, d + 0.06, 'tufo_l')
    F.rect(a0, b, a1, b + h, 0, d, 'cufica')
    F.rect(a0, b + h, a1, b + h + 0.14, 0, d + 0.08, 'tufo_l')


def merli_gradoni(F, a0, a1, b, mw=0.7, gap=0.35, h=0.75, d0=-0.4, d1=0.0, m='tufo'):
    """merli a gradoni di gusto islamico"""
    n = max(1, int(round((a1 - a0 + gap) / (mw + gap))))
    mw2 = (a1 - a0 + gap) / n - gap
    s = mw2 * 0.22
    for i in range(n):
        x0 = a0 + i * (mw2 + gap); x1 = x0 + mw2
        pts = [(x0, b), (x1, b), (x1, b + h * 0.45), (x1 - s, b + h * 0.45), (x1 - s, b + h), (x0 + s, b + h), (x0 + s, b + h * 0.45), (x0, b + h * 0.45)]
        F.poly(pts, d0, d1, m)


def traforo(F, a0, a1, b, h=0.85, d0=-0.35, d1=0.0, m='tufo', step=0.42):
    """parapetto traforato: fascia continua con fori ogivali passanti (resi scuri) — merlatura di San Cataldo"""
    F.rect(a0, b, a1, b + h, d0, d1, m)
    a = a0 + step / 2
    while a < a1 - step / 3:
        w = step * 0.45
        F.dark([(a - w / 2, b + 0.15)] + ogive(a - w / 2, a + w / 2, b + h - 0.18 - ogive_h(w), 0.75, 3) + [(a + w / 2, b + 0.15)], d1 + 0.006)
        a += step


def revolve(K, cx, cy, prof, m, seg=24, smooth=True):
    """solido di rivoluzione: prof = [(r, z), ...] dal basso; r=0 all'ultimo punto = vertice"""
    bm = K.bm; mi = K.mi(m)
    rings = []
    for r, z in prof:
        if r < 1e-4:
            rings.append([bm.verts.new((cx, cy, z))])
        else:
            rings.append([bm.verts.new((cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for A, B in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(B) == 1:
                f = bm.faces.new((A[i], A[j], B[0]))
            elif len(A) == 1:
                f = bm.faces.new((A[0], B[j], B[i]))
            else:
                f = bm.faces.new((A[i], A[j], B[j], B[i]))
            f.material_index = mi; f.smooth = smooth


def cupola(K, cx, cy, z, r, m='calce', drum=0.0, drum_m='tufo', nwin=0, stilt=0.12, seg=28, base_sq=None, cornice=True):
    """cupola emisferica rialzata su tamburo (eventualmente con base cubica a gradoni e finestrelle)"""
    z0 = z
    if base_sq:
        s = base_sq / 2
        K.box(cx - s, cy - s, z0, cx + s, cy + s, z0 + 0.9, drum_m)
        K.box(cx - s * 0.9, cy - s * 0.9, z0 + 0.9, cx + s * 0.9, cy + s * 0.9, z0 + 1.25, drum_m)
        z0 += 1.25
    if drum > 0:
        K.cyl((cx, cy), r * 1.06, r * 1.06, z0, z0 + drum, drum_m, seg)
        for i in range(nwin):
            t = 2 * math.pi * (i + 0.5) / nwin
            u = (-math.sin(t), math.cos(t), 0)
            F = Fac(K, (cx + (r * 1.06 + 0.005) * math.cos(t), cy + (r * 1.06 + 0.005) * math.sin(t), 0), u, 1, 1, drum_m)
            ww = min(0.5, r * 0.22)
            feritoia(F, 0.0, z0 + drum * 0.18, ww, drum * 0.68)
        z0 += drum
    if cornice:
        K.cyl((cx, cy), r * 1.12, r * 1.12, z0 - 0.12, z0 + 0.06, 'tufo_l', seg)
    prof = [(r, z0), (r, z0 + stilt * r)]
    for i in range(1, 11):
        ph = math.pi / 2 * i / 10
        prof.append((r * math.cos(ph) if i < 10 else 0.0, z0 + stilt * r + r * math.sin(ph)))
    revolve(K, cx, cy, prof, m, seg)
    return z0 + stilt * r + r


def bandiera(K, base, h=6.0, w=2.6, fh=1.7, ang=0.0, wave=0.25):
    """asta con bandiera a pali d'Aragona (ondeggiata)"""
    x, y, z = base
    K.cyl((x, y), 0.06, 0.045, z, z + h, 'legno', 6)
    K.cyl((x, y), 0.09, 0.09, z + h, z + h + 0.12, 'oro', 6)
    bm = K.bm; mi = K.mi('pali')
    nu, nv = 10, 3
    ca, sa = math.cos(ang), math.sin(ang)
    vs = []
    for j in range(nv + 1):
        row = []
        for i in range(nu + 1):
            u = i / nu; v = j / nv
            px = u * w; py = wave * math.sin(u * 5.0 + 0.6) * u
            pz = z + h - 0.05 - fh * (1 - v) - 0.18 * u * u
            row.append(bm.verts.new((x + px * ca - py * sa, y + px * sa + py * ca, pz)))
        vs.append(row)
    uvl = K.uv
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            f.material_index = mi; f.smooth = True
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (ii / nu, jj / nv)


def terrazza(K, x0, y0, x1, y1, z, m='tufo', ph=0.7, t=0.3, mfloor='int_pa3'):
    """terrazza piana con parapetto pieno"""
    K.box(x0, y0, z - 0.25, x1, y1, z, mfloor)
    for (a0, b0, a1, b1) in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        K.box(a0, b0, z, a1, b1, z + ph, m)


# ================================================================== San Giovanni degli Eremiti
def san_giovanni(coll=None):
    r = random.Random(41)
    K = Kit('san_giovanni_eremiti')
    H = 9.0
    # navata a due campate cupolate + presbiterio + corpo destro + campanile
    K.box(0, 0, 0, 20, 8.6, H, 'tufo')
    for F in faces_of(K, 0, 0, 20, 8.6, H, 'tufo', r):
        if F.w > 15:
            arcade(F, 0.2, F.w - 0.2, 0.4, H - 0.6, 4, 0.9, 0.32, 0.26, 0.7, wins=['feritoia', 'finestra', 'feritoia', 'finestra'])
        else:
            arcade(F, 0.3, F.w - 0.3, 0.4, H - 0.6, 2, 0.9, 0.32, 0.26, 0.7, wins=['feritoia'])
        F.rect(-0.1, H - 0.45, F.w + 0.1, H - 0.2, 0, 0.18, 'tufo_l')
    K.box(-0.05, -0.05, 0, 20.05, 8.65, 0.4, 'tufo_l')
    for cx in (5.0, 15.0):
        cupola(K, cx, 4.3, H, 3.35, 'calce', 0.7, 'tufo', 4, 0.1, base_sq=8.0)
    # presbiterio
    K.box(20, 0, 0, 26, 8.6, H + 0.8, 'tufo')
    for F in faces_of(K, 20, 0, 26, 8.6, H + 0.8, 'tufo', r)[0:3:2]:
        arcade(F, 0.3, F.w - 0.3, 0.4, H, 1, 0.8, 0.3, 0.26, 0.7, wins=['finestra'])
    cupola(K, 23.0, 4.3, H + 0.8, 2.55, 'calce', 0.6, 'tufo', 4, 0.1, base_sq=6.0)
    # abside semicircolare
    for i in range(10):
        t0 = -math.pi / 2 + math.pi * i / 10; t1 = -math.pi / 2 + math.pi * (i + 1) / 10
        pts = [(26 + 2.4 * math.cos(t0), 4.3 + 2.4 * math.sin(t0)), (26 + 2.4 * math.cos(t1), 4.3 + 2.4 * math.sin(t1)), (26, 4.3)]
        K.prism(pts, lambda p, q, e: Vector((p, q, e)), 0, 6.5, 'tufo')
    revolve(K, 26, 4.3, [(2.55, 6.5), (2.55, 6.75), (0.0, 6.9)], 'calce', 20)
    # corpo destro (sud) con cupoletta
    K.box(20, -5.2, 0, 26, 0, 8.0, 'tufo')
    F = Fac(K, (20, -5.2, 0), (1, 0, 0), 6, 8, 'tufo', r)
    arcade(F, 0.3, 5.7, 0.4, 7.4, 1, 0.8, 0.3, 0.26, 0.7, wins=['feritoia'])
    cupola(K, 23, -2.6, 8.0, 2.0, 'calce', 0.4, 'tufo', 0, 0.1, base_sq=4.8)
    # campanile (corpo sinistro, nord) a più ordini con cupolina
    cx0, cy0, cw = 20.3, 8.6, 5.2
    HT = 17.0
    K.box(cx0, cy0, 0, cx0 + cw, cy0 + cw, HT, 'tufo')
    for F in faces_of(K, cx0, cy0, cx0 + cw, cy0 + cw, HT, 'tufo', r):
        for lev, (b0, b1, kind) in enumerate(((0.4, 7.5, 'feritoia'), (8.0, 12.2, 'finestra'), (12.6, 16.6, 'bifora'))):
            arcade(F, 0.15, F.w - 0.15, b0, b1, 1, 0.55, 0.28, 0.24, 0.72, mr2='lava' if lev == 2 else None, wins=[kind])
            F.rect(-0.08, b1 + 0.0, F.w + 0.08, b1 + 0.22, 0, 0.16, 'tufo_l')
    cupola(K, cx0 + cw / 2, cy0 + cw / 2, HT, 1.85, 'calce', 0.5, 'tufo', 4, 0.12, base_sq=4.6)
    # chiostro a sud-ovest: archi acuti a doppia ghiera su colonnine binate, portico coperto, giardino
    chiostro(K, -1.0, -24.0, 17.0, 17.0, r)
    return K.to_object(coll)


def chiostro(K, x0, y0, sx, sy, r):
    top = 3.7
    sides = [((x0, y0, 0), (1, 0, 0), sx), ((x0 + sx, y0, 0), (0, 1, 0), sy), ((x0 + sx, y0 + sy, 0), (-1, 0, 0), sx), ((x0, y0 + sy, 0), (0, -1, 0), sy)]
    for O, u, L in sides:
        # la facciata del portico guarda il giardino (interno): si costruisce dall'interno con la normale verso il centro
        F = Fac(K, O, u, L, top, 'tufo', r)
        F.n = -F.n
        n = int(L / 2.0)
        sp = L / n
        cw = 0.36
        bs = 2.35
        for i in range(n + 1):
            c = i * sp
            for dd in (0.18, 0.5):
                p = F.P(c, 0, dd)
                K.cyl((p.x, p.y), 0.085, 0.075, 0.45, bs - 0.28, 'marmo_b', 8)
            F.rect(c - cw / 2, bs - 0.3, c + cw / 2, bs, 0.02, 0.66, 'marmo_b')           # capitello comune ai due fusti
            F.rect(c - cw / 2, 0.0, c + cw / 2, 0.45, 0.0, 0.68, 'tufo_l')                # basamento continuo
        F.rect(0, 0, L, 0.45, 0.06, 0.62, 'tufo_l')
        for i in range(n):
            a0 = i * sp + cw / 2; a1 = (i + 1) * sp - cw / 2
            O2 = ogive(a0, a1, bs, 0.8, 6)
            F.poly([(a0 - cw / 2, bs)] + O2 + [(a1 + cw / 2, bs), (a1 + cw / 2, top), (a0 - cw / 2, top)], 0.0, 0.68, 'tufo')
            ring(F, a0, a1, bs, 0.14, 0.68, 0.76, 'tufo_l', None, 0.8)             # doppia ghiera
            ring(F, a0 + 0.1, a1 - 0.1, bs, 0.1, 0.62, 0.70, 'tufo_l', None, (0.8 * (a1 - a0) - 0.1) / (a1 - a0 - 0.2))
        F.rect(-0.3, top - 0.05, L + 0.3, top + 0.2, -0.1, 0.85, 'tufo_l')
        # tettoia del portico (coppi) verso il muro di cinta
        F.side([(-2.8, top + 1.3), (0.95, top + 0.2), (0.95, top + 0.08), (-2.8, top + 1.18)], -2.8, L + 2.8, 'coppi' if abs(u[0]) > 0.5 else 'coppi_y')
        F.rect(-2.8, 0, L + 2.8, top + 1.3, -3.2, -2.8, 'tufo')
        F.rect(0.5, 0, L - 0.5, 0.08, -2.8, 0.0, 'selciato')
    # giardino: aiuole, pozzo-cisterna
    K.box(x0 + 0.7, y0 + 0.7, -0.05, x0 + sx - 0.7, y0 + sy - 0.7, 0.12, 'terra_orto')
    cx, cy = x0 + sx / 2, y0 + sy / 2
    K.cyl((cx, cy), 0.75, 0.75, 0.0, 0.85, 'tufo_l', 16)
    K.cyl((cx, cy), 0.55, 0.55, 0.6, 0.86, 'vano', 16, cap=True)
    for xx in (-0.45, 0.45):
        K.box(cx + xx - 0.06, cy - 0.06, 0.85, cx + xx + 0.06, cy + 0.06, 2.0, 'legno')
    K.box(cx - 0.55, cy - 0.05, 1.95, cx + 0.55, cy + 0.05, 2.05, 'legno')
    for (a0, b0, a1, b1) in ((x0 + 0.7, cy - 0.4, x0 + sx - 0.7, cy + 0.4), (cx - 0.4, y0 + 0.7, cx + 0.4, y0 + sy - 0.7)):
        K.box(a0, b0, 0.0, a1, b1, 0.14, 'selciato')


# ================================================================== Palazzo dei Normanni (Palazzo Reale)
def palazzo_reale(coll=None, foro=None):
    """foro = (x0, x1, z0, z1, profondità): vano aperto nella fronte (y = 0) con una stanza dietro, per la bifora del finale (28/11)"""
    r = random.Random(42)
    K = Kit('palazzo_reale')
    W, D, H = 92.0, 52.0, 16.0
    if foro:
        x0, x1, z0, z1, pf = foro
        K.box(0, 0, 0, x0, D, H, 'tufo'); K.box(x1, 0, 0, W, D, H, 'tufo')
        K.box(x0, pf, 0, x1, D, H, 'tufo'); K.box(x0, 0, 0, x1, pf, z0, 'tufo'); K.box(x0, 0, z1, x1, pf, H, 'tufo')
    else:
        K.box(0, 0, 0, W, D, H, 'tufo')
    K.box(-0.3, -0.3, 0, W + 0.3, D + 0.3, 2.2, 'tufo_s')                                   # zoccolo a scarpa (semplificato)
    for fi, F in enumerate(faces_of(K, 0, 0, W, D, H, 'tufo', r)):
        n = max(3, int(F.w / 7.5))
        wins = ['feritoia', 'finestra', 'feritoia', 'bifora']
        if foro and fi == 0:
            wins = [None if abs(0.4 + 1.2 + i * 7.5 + 3.15 - (foro[0] + foro[1]) / 2) < 3.0 else wins[i % 4] for i in range(n)]
        arcade(F, 0.4, F.w - 0.4, 2.2, H - 1.0, n, 1.2, 0.34, 0.3, 0.72, wins=wins)
        F.rect(-0.1, H - 0.9, F.w + 0.1, H - 0.6, 0, 0.2, 'tufo_l')
        F.merli(-0.1, F.w + 0.1, H - 0.6, 'tufo', -0.6, 0.0, 0.9, 0.7, 1.1, 0.8)
    K.box(0.6, 0.6, H - 0.7, W - 0.6, D - 0.6, H - 0.5, 'int_pa3')
    # Torre Pisana (nord): massiccia, quasi spoglia, accenno di mosaico, merli; senza l'osservatorio del 1791
    tx0, ty0, tx1, ty1, TH = 72.0, -7.0, 90.0, 12.0, 27.0
    K.box(tx0, ty0, 0, tx1, ty1, TH, 'tufo')
    K.box(tx0 - 0.4, ty0 - 0.4, 0, tx1 + 0.4, ty1 + 0.4, 2.6, 'tufo_s')
    for i, F in enumerate(faces_of(K, tx0, ty0, tx1, ty1, TH, 'tufo', r)):
        arcade(F, 0.5, F.w - 0.5, 2.6, 14.5, 3, 1.3, 0.36, 0.3, 0.72, wins=['feritoia'])
        arcade(F, 0.5, F.w - 0.5, 14.5, TH - 2.6, 3, 1.3, 0.36, 0.3, 0.72, mr2='lava', wins=['finestra', 'bifora', 'finestra'])
        F.rect(1.6, 14.0, F.w - 1.6, 14.45, 0, 0.12, 'mosaico')
        F.rect(-0.1, TH - 2.5, F.w + 0.1, TH - 2.2, 0, 0.22, 'tufo_l')
        F.rect(1.2, TH - 2.2, F.w - 1.2, TH - 1.25, 0.0, 0.1, 'mosaico')               # fascia a mosaico d'oro (accenno)
        F.merli(-0.1, F.w + 0.1, TH - 1.2, 'tufo', -0.7, 0.0, 1.0, 0.75, 1.2, 0.2)
    K.box(tx0 + 0.7, ty0 + 0.7, TH - 1.3, tx1 - 0.7, ty1 - 0.7, TH - 1.1, 'int_pa3')
    bandiera(K, ((tx0 + tx1) / 2, (ty0 + ty1) / 2, TH - 1.1), 7.0, 3.0, 2.0, math.radians(200))
    # Torre Gioaria (al centro della fronte): la più ornata, due ordini di bifore bicrome
    gx0, gy0, gx1, gy1, GH = 36.0, -5.0, 50.0, 9.0, 23.0
    K.box(gx0, gy0, 0, gx1, gy1, GH, 'tufo')
    for F in faces_of(K, gx0, gy0, gx1, gy1, GH, 'tufo', r):
        arcade(F, 0.4, F.w - 0.4, 2.2, 11.5, 2, 1.1, 0.34, 0.3, 0.72, mr2='lava', wins=['finestra'])
        arcade(F, 0.4, F.w - 0.4, 11.5, GH - 1.9, 2, 1.1, 0.34, 0.3, 0.72, mr2='lava', wins=['bifora'])
        cufica(F, 0.2, F.w - 0.2, GH - 1.85, 0.7)
        F.merli(-0.1, F.w + 0.1, GH - 1.0, 'tufo', -0.6, 0.0, 0.9, 0.7, 1.0, 0.0)
    K.box(gx0 + 0.6, gy0 + 0.6, GH - 1.1, gx1 - 0.6, gy1 - 0.6, GH - 0.95, 'int_pa3')
    # Torre Greca (sud, in mattoni: esisteva fino al 1550)
    kx0, ky0, kx1, ky1, KH = 2.0, -5.0, 13.0, 7.0, 20.0
    K.box(kx0, ky0, 0, kx1, ky1, KH, 'mattone_pa')
    for F in faces_of(K, kx0, ky0, kx1, ky1, KH, 'mattone_pa', r):
        for b in (5.0, 11.0):
            feritoia(F, F.w / 2, b, 0.32, 1.5)
        win_ogiva(F, F.w / 2, 15.0, 1.1, 2.4, 'tufo', 'mattone_pa')
        F.merli(-0.1, F.w + 0.1, KH, 'mattone_pa', -0.6, 0.0, 0.85, 0.65, 1.0, 0.8)
    # Cappella Palatina: tetto della navata e cupola sul presbiterio che emergono sopra il corpo del palazzo
    E.tetto_capanna(K, 46, 22, 70, 32, H + 1.8, 2.6, 0.5, 0.16, 'coppi', False, True, 'tufo')
    K.box(46, 22, H - 0.5, 70, 32, H + 1.8, 'tufo')
    for F in faces_of(K, 46, 22, 70, 32, H + 1.8, 'tufo', r)[0:3:2]:
        for k in range(6):
            win_ogiva(F, 2.0 + k * 4.0, H - 0.2, 0.8, 1.7, 'tufo_l')
    K.box(70, 21, H - 0.5, 77, 33, H + 3.5, 'tufo')
    for F in faces_of(K, 70, 21, 77, 33, H + 3.5, 'tufo', r):
        F.rect(0.3, H + 1.2, F.w - 0.3, H + 1.9, 0, 0.08, 'mosaico')
    cupola(K, 73.5, 27.0, H + 3.5, 3.0, 'calce', 1.4, 'tufo', 8, 0.1)
    return K.to_object(coll)


# ================================================================== la Zisa
def zisa(coll=None):
    r = random.Random(43)
    K = Kit('zisa')
    W, D, H = 36.4, 19.6, 25.0
    K.box(4.0, 0, 0, W - 4.0, D, H, 'tufo')
    for (x0, x1) in ((0, 4.0), (W - 4.0, W)):                     # avancorpi-torri sui lati corti
        K.box(x0, -1.3, 0, x1, D + 1.3, H, 'tufo')
    F = Fac(K, (4.0, 0, 0), (1, 0, 0), W - 8.0, H, 'tufo', r)
    Wm = W - 8.0
    # piano terra: tre fornici (il centrale alto), muro chiuso
    for a, w, h in ((Wm / 2, 6.0, 8.2), (Wm / 2 - 8.2, 3.4, 6.2), (Wm / 2 + 8.2, 3.4, 6.2)):
        bs = h - ogive_h(w, 0.72)
        blind_arch(F, a - w / 2 - 0.55, a + w / 2 + 0.55, 0.0, bs, bs + ogive_h(w + 1.1, 0.72) + 0.45, 0.45, 0.55, 0.72, 'tufo', 'tufo_l', 'lava', None, 0.0, 0.0, 8)
        F.dark([(a - w / 2, 0.0)] + ogive(a - w / 2, a + w / 2, bs, 0.72, 8) + [(a + w / 2, 0.0)], 0.01)
    # muro pieno attorno ai fornici (filo 0.45, come i pennacchi)
    F.rect(0, 0, Wm / 2 - 10.45, 9.4, 0, 0.45, 'tufo'); F.rect(Wm / 2 + 10.45, 0, Wm, 9.4, 0, 0.45, 'tufo')
    for (aL, aR) in ((Wm / 2 - 5.95, Wm / 2 - 3.55), (Wm / 2 + 3.55, Wm / 2 + 5.95)):
        F.rect(aL, 0, aR, 9.4, 0, 0.45, 'tufo')
    for a in (Wm / 2 - 8.2, Wm / 2 + 8.2):
        hh = 6.2 - ogive_h(3.4, 0.72) + ogive_h(4.5, 0.72) + 0.45
        F.rect(a - 2.25, hh, a + 2.25, 9.4, 0, 0.45, 'tufo')
    F.marcapiano(9.4, 'tufo_l', 0.3, 0.5)
    # secondo ordine: finestre ogivali a coppie e arcate cieche basse
    arcade(F, 0.3, Wm - 0.3, 9.8, 16.6, 7, 0.9, 0.32, 0.26, 0.72, wins=['finestra', 'feritoia', 'finestra', 'bifora', 'finestra', 'feritoia', 'finestra'])
    F.marcapiano(16.6, 'tufo_l', 0.22, 0.4)
    # terzo ordine: arcate cieche continue
    arcade(F, 0.2, Wm - 0.2, 16.9, 23.0, 11, 0.6, 0.3, 0.22, 0.72, wins=['feritoia', None])
    cufica(F, -4.0, Wm + 4.0, 23.15, 0.95, 0.16)
    F.rect(-4.0, 24.25, Wm + 4.0, H, -0.6, 0.12, 'tufo')                                # muretto d'attico continuo (senza merli nel Duecento)
    # avancorpi: due ordini di arcate cieche e feritoie su tutti i lati visibili
    for x0, x1 in ((0, 4.0), (W - 4.0, W)):
        for G in faces_of(K, x0, -1.3, x1, D + 1.3, H, 'tufo', r):
            if G.w < 5:
                arcade(G, 0.2, G.w - 0.2, 0.2, 9.2, 1, 0.5, 0.3, 0.24, 0.72, wins=['feritoia'])
                arcade(G, 0.2, G.w - 0.2, 9.8, 16.6, 1, 0.5, 0.3, 0.24, 0.72, wins=['finestra'])
                arcade(G, 0.2, G.w - 0.2, 16.9, 23.0, 1, 0.5, 0.3, 0.24, 0.72, wins=['feritoia'])
                cufica(G, 0.0, G.w, 23.15, 0.95, 0.16)
            else:
                arcade(G, 0.3, G.w - 0.3, 0.2, 23.0, 5, 0.8, 0.32, 0.26, 0.72, wins=['feritoia', 'finestra', 'feritoia', 'finestra', 'feritoia'])
                cufica(G, 0.0, G.w, 23.15, 0.95, 0.16)
            G.rect(0, 24.25, G.w, H, -0.5, 0.12, 'tufo')
    Fb = Fac(K, (W - 4.0, D, 0), (-1, 0, 0), W - 8.0, H, 'tufo', r)
    arcade(Fb, 0.3, Wm - 0.3, 0.3, 23.0, 9, 0.9, 0.32, 0.26, 0.72, wins=['feritoia', 'finestra'])
    cufica(Fb, 0, Wm, 23.15, 0.95, 0.16)
    K.box(0.5, -0.8, H - 0.6, W - 0.5, D + 0.8, H - 0.4, 'int_pa3')
    # peschiera davanti al fornice centrale, con canaletta e bordo di conci; padiglione sull'isolotto
    px0, px1, py0, py1 = 3.0, W - 3.0, -34.0, -7.0
    for (a0, b0, a1, b1) in ((px0 - 0.9, py0 - 0.9, px1 + 0.9, py0), (px0 - 0.9, py1, px1 + 0.9, py1 + 0.9),
                             (px0 - 0.9, py0, px0, py1), (px1, py0, px1 + 0.9, py1)):
        K.box(a0, b0, -0.3, a1, b1, 0.45, 'tufo_l')
    K.box(px0, py0, -0.9, px1, py1, -0.25, 'vasca')
    K.box(W / 2 - 0.35, py1 + 0.9, -0.1, W / 2 + 0.35, -0.1, 0.05, 'vasca')
    K.box(W / 2 - 0.6, py1 + 0.9, -0.3, W / 2 - 0.35, -0.1, 0.12, 'marmo_b'); K.box(W / 2 + 0.35, py1 + 0.9, -0.3, W / 2 + 0.6, -0.1, 0.12, 'marmo_b')
    cx, cy = W / 2, (py0 + py1) / 2
    K.box(cx - 3.5, cy - 3.5, -0.9, cx + 3.5, cy + 3.5, 0.3, 'tufo_l')
    K.box(cx - 2.8, cy - 2.8, 0.3, cx + 2.8, cy + 2.8, 4.6, 'tufo')
    for G in faces_of(K, cx - 2.8, cy - 2.8, cx + 2.8, cy + 2.8, 4.6, 'tufo', r):
        G.rect(1.4, 0, 4.2, 3.3, -0.3, 0.02, 'vano')
        blind_arch(G, 1.3, 4.3, 0.0, 3.3 - ogive_h(3.0), 4.3, 0.25, 0.22, 0.75, 'tufo', 'tufo_l', 'lava', None, 1.3, 1.3)
    cupola(K, cx, cy, 4.6, 2.2, 'calce', 0.4, 'tufo', 0, 0.12)
    return K.to_object(coll)


# ================================================================== la Cuba
def cuba(coll=None):
    r = random.Random(44)
    K = Kit('cuba')
    W, D, H = 31.15, 16.8, 16.5
    K.box(0, 0, 0, W, D, H, 'tufo')
    K.box(W / 2 - 3.5, -1.4, 0, W / 2 + 3.5, D + 1.4, H, 'tufo')          # avancorpi sui lati lunghi
    K.box(-2.6, D / 2 - 2.6, 0, W + 2.6, D / 2 + 2.6, H, 'tufo')          # avancorpi sui lati corti
    def dress(F, n, wins):
        arcade(F, 0.2, F.w - 0.2, 0.6, H - 2.0, n, 0.85, 0.36, 0.3, 0.75, wins=wins)
        cufica(F, 0.0, F.w, H - 1.85, 0.9, 0.14)
        F.rect(0.0, H - 0.8, F.w, H, -0.5, 0.1, 'tufo')
    for F in faces_of(K, 0, 0, W, D, H, 'tufo', r):
        if F.w > 20:
            for (a0, a1) in ((0, W / 2 - 3.5), (W / 2 + 3.5, W)):
                G = Fac(K, F.P(a0, 0, 0), F.u, a1 - a0, H, 'tufo', r)
                dress(G, 2, ['finestra', 'feritoia'])
        else:
            for (a0, a1) in ((0, D / 2 - 2.6), (D / 2 + 2.6, D)):
                G = Fac(K, F.P(a0, 0, 0), F.u, a1 - a0, H, 'tufo', r)
                dress(G, 1, ['feritoia'])
    for F in faces_of(K, W / 2 - 3.5, -1.4, W / 2 + 3.5, D + 1.4, H, 'tufo', r)[0:3:2]:
        dress(F, 1, ['finestra'])
    for i, F in enumerate(faces_of(K, -2.6, D / 2 - 2.6, W + 2.6, D / 2 + 2.6, H, 'tufo', r)[1:4:2]):
        if i == 1:     # avancorpo d'ingresso (lato corto ovest): grande arco aperto
            F.rect(0.9, 0.0, F.w - 0.9, 8.0, -2.0, 0.0, 'vano')
            blind_arch(F, 0.5, F.w - 0.5, 0.0, 8.0, H - 2.0, 0.4, 0.4, 0.75, 'tufo', 'tufo_l', 'lava')
            F.dark([(0.9, 0.0)] + ogive(0.9, F.w - 0.9, 8.0, 0.75) + [(F.w - 0.9, 0.0)], 0.01)
            cufica(F, 0.0, F.w, H - 1.85, 0.9, 0.14)
            F.rect(0.0, H - 0.8, F.w, H, -0.5, 0.1, 'tufo')
        else:
            dress(F, 1, ['finestra'])
    K.box(0.4, 0.4, H - 0.85, W - 0.4, D - 0.4, H - 0.7, 'int_pa3')
    # bacino artificiale profondo circa 2.5 m e passerella verso l'ingresso
    bx0, bx1, by0, by1 = -38.0, W + 22.0, -22.0, D + 22.0
    K.box(bx0, by0, -2.5, bx1, by1, -1.2, 'vasca')
    for (a0, b0, a1, b1) in ((bx0 - 1.2, by0 - 1.2, bx1 + 1.2, by0), (bx0 - 1.2, by1, bx1 + 1.2, by1 + 1.2),
                             (bx0 - 1.2, by0, bx0, by1), (bx1, by0, bx1 + 1.2, by1)):
        K.box(a0, b0, -2.6, a1, b1, 0.35, 'tufo_l')
    K.box(-0.4, -0.4, -2.6, W + 0.4, D + 0.4, 0.0, 'tufo_s')
    K.box(bx0, D / 2 - 1.6, -2.6, -2.6, D / 2 + 1.6, 0.0, 'tufo_s')
    for x in range(int(bx0) + 3, -4, 6):
        K.box(x - 0.6, D / 2 - 1.62, -2.6, x + 0.6, D / 2 + 1.62, -0.6, 'tufo')
    return K.to_object(coll)


# ================================================================== San Cataldo
def san_cataldo(coll=None):
    r = random.Random(45)
    K = Kit('san_cataldo')
    W, D, H = 13.4, 10.2, 9.6
    K.box(0, 0, 0, W, D, H, 'tufo')
    for i, F in enumerate(faces_of(K, 0, 0, W, D, H, 'tufo', r)):
        n = 3 if F.w > 12 else 3
        arcade(F, 0.2, F.w - 0.2, 0.4, H - 0.5, n, 0.6, 0.3, 0.24, 0.72, wins=['finestra'] if i % 2 == 0 else ['finestra', 'feritoia', 'finestra'])
        F.rect(-0.05, H - 0.45, F.w + 0.05, H - 0.2, 0, 0.16, 'tufo_l')
        traforo(F, -0.05, F.w + 0.05, H - 0.2, 0.8, -0.35, 0.05, 'tufo')
        merli_gradoni(F, 0.0, F.w, H + 0.6, 0.5, 0.25, 0.5, -0.32, 0.03, 'tufo')
    # portale (sud) con architrave e lunetta
    F = Fac(K, (0, 0, 0), (1, 0, 0), W, H, 'tufo', r)
    F.rect(W / 2 - 0.9, 0, W / 2 + 0.9, 2.8, 0.0, 0.33, 'vano')
    F.rect(W / 2 - 1.2, 2.8, W / 2 + 1.2, 3.1, 0.0, 0.4, 'tufo_l')
    F.rect(W / 2 - 1.2, 0, W / 2 - 0.9, 2.8, 0.0, 0.4, 'tufo_l'); F.rect(W / 2 + 0.9, 0, W / 2 + 1.2, 2.8, 0.0, 0.4, 'tufo_l')
    # abside (est)
    for i in range(8):
        t0 = -math.pi / 2 + math.pi * i / 8; t1 = -math.pi / 2 + math.pi * (i + 1) / 8
        K.prism([(W + 1.6 * math.cos(t0), D / 2 + 1.6 * math.sin(t0)), (W + 1.6 * math.cos(t1), D / 2 + 1.6 * math.sin(t1)), (W, D / 2)],
                lambda p, q, e: Vector((p, q, e)), 0, 6.0, 'tufo')
    revolve(K, W, D / 2, [(1.7, 6.0), (1.7, 6.2), (0.0, 6.4)], 'tufo_l', 16)
    # tre cupole in asse su tamburi con finestrelle
    K.box(0.3, 0.3, H - 0.25, W - 0.3, D - 0.3, H - 0.1, 'int_pa3')
    for cx in (2.9, 6.7, 10.5):
        cupola(K, cx, D / 2, H - 0.1, 1.55, 'calce', 1.15, 'tufo', 4, 0.1, seg=24)
    return K.to_object(coll)


# ================================================================== La Martorana (Santa Maria dell'Ammiraglio) con il campanile
def martorana(coll=None):
    r = random.Random(46)
    K = Kit('martorana')
    # chiesa: x larghezza, y lunghezza; campanile davanti (y < 0)
    W, L, H = 17.0, 22.0, 11.0
    K.box(0, 4.0, 0, W, L, H, 'tufo')
    for F in faces_of(K, 0, 4.0, W, L, H, 'tufo', r):
        n = max(2, int(F.w / 4.2))
        arcade(F, 0.2, F.w - 0.2, 0.4, H - 0.6, n, 0.7, 0.3, 0.26, 0.72, wins=['finestra', 'feritoia'])
        F.rect(-0.05, H - 0.55, F.w + 0.05, H - 0.3, 0, 0.18, 'tufo_l')
        merli_gradoni(F, 0, F.w, H - 0.3, 0.55, 0.3, 0.55, -0.35, 0.0, 'tufo')
    K.box(0.4, 4.4, H - 0.4, W - 0.4, L - 0.4, H - 0.25, 'int_pa3')
    # tre absidi a est (y = L)
    for cx, rr, hh in ((W / 2, 2.6, 8.5), (3.2, 1.5, 6.5), (W - 3.2, 1.5, 6.5)):
        for i in range(10):
            t0 = math.pi * i / 10; t1 = math.pi * (i + 1) / 10
            K.prism([(cx + rr * math.cos(t0), L + rr * math.sin(t0)), (cx + rr * math.cos(t1), L + rr * math.sin(t1)), (cx, L)],
                    lambda p, q, e: Vector((p, q, e)), 0, hh, 'tufo')
        revolve(K, cx, L, [(rr + 0.1, hh), (rr + 0.1, hh + 0.2), (0.0, hh + rr * 0.35)], 'calce', 16)
    # cupola centrale su tamburo ottagono (base cubica)
    cupola(K, W / 2, 4.0 + (L - 4.0) / 2, H - 0.25, 2.9, 'calce', 1.3, 'tufo', 8, 0.1, base_sq=7.4)
    # nartece/atrio basso tra campanile e chiesa
    K.box(0.0, 0.0, 0, W, 4.0, 6.5, 'tufo')
    F = Fac(K, (0, 0, 0), (1, 0, 0), W, 6.5, 'tufo', r)
    arcade(F, 0.2, W - 0.2, 0.3, 6.0, 3, 0.8, 0.3, 0.26, 0.72, wins=['feritoia', None, 'feritoia'])
    terrazza(K, 0, 0, W, 4.0, 6.5, 'tufo', 0.6)
    # campanile: base aperta su colonne angolari, tre ordini di bifore, cupoletta in cima
    c0x, c0y, cw = W / 2 - 3.3, -6.6, 6.6
    levels = [(0.0, 7.2, 'aperto'), (7.2, 12.4, 'bifora'), (12.4, 17.4, 'bifora'), (17.4, 21.6, 'bifora')]
    for li, (b0, b1, kind) in enumerate(levels):
        inset = 0.25 * li
        x0, y0, x1, y1 = c0x + inset, c0y + inset, c0x + cw - inset, c0y + cw - inset
        if kind == 'aperto':
            for (px, py) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                K.box(px - 0.75 if px == x0 else px - 0.75, py - 0.75 if py == y0 else py - 0.75, 0, px + 0.75 if px == x1 else px + 0.75, py + 0.75, b1 - 3.0, 'tufo') if False else None
            # pilastri d'angolo con colonne incassate e archi acuti aperti su ogni lato
            for (px, py) in ((x0, y0), (x1 - 1.3, y0), (x1 - 1.3, y1 - 1.3), (x0, y1 - 1.3)):
                K.box(px, py, 0, px + 1.3, py + 1.3, b1, 'tufo')
            for (px, py) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                K.cyl((px, py), 0.2, 0.18, 0.3, b1 - 0.5, 'marmo_b', 10)
            for F in faces_of(K, x0, y0, x1, y1, b1, 'tufo', r):
                a0, a1 = 1.3, F.w - 1.3
                bs = b1 - 1.0 - ogive_h(a1 - a0)
                F.poly([(a0 - 1.3, bs)] + ogive(a0, a1, bs) + [(a1 + 1.3, bs), (a1 + 1.3, b1), (a0 - 1.3, b1)], -1.3, 0.0, 'tufo')
                ring(F, a0, a1, bs, 0.32, 0.0, 0.1, 'tufo_l', 'lava')
            K.box(x0 + 1.3, y0 + 1.3, b1 - 0.6, x1 - 1.3, y1 - 1.3, b1, 'tufo')
        else:
            K.box(x0, y0, b0, x1, y1, b1, 'tufo')
            for F in faces_of(K, x0, y0, x1, y1, b1, 'tufo', r):
                bifora(F, F.w / 2, b0 + 0.9, F.w - 2.0, b1 - b0 - 1.4, 'tufo_l', 'lava')
                for a in (0.0, F.w):
                    p = F.P(a, 0, 0.0)
                    K.cyl((p.x, p.y), 0.16, 0.15, b0 + 0.1, b1 - 0.3, 'marmo_b', 8)
        K.box(x0 - 0.2, y0 - 0.2, b1 - 0.05, x1 + 0.2, y1 + 0.2, b1 + 0.25, 'tufo_l')
    top = levels[-1][1] + 0.25
    cupola(K, c0x + cw / 2, c0y + cw / 2, top, 1.9, 'calce', 0.7, 'tufo', 4, 0.12, base_sq=5.4)
    return K.to_object(coll)


# ================================================================== Cattedrale (impianto del 1185, senza la cupola di Fuga)
def cattedrale(coll=None):
    r = random.Random(47)
    K = Kit('cattedrale')
    W, L = 30.0, 80.0          # x larghezza, y lunghezza (facciata a y = 0, absidi a y = L)
    HA, HN = 11.0, 20.0
    a0, a1 = 9.0, 21.0         # navata centrale
    K.box(0, 4.0, 0, W, L - 14.0, HA, 'tufo')
    K.box(a0, 4.0, HA - 0.5, a1, L - 14.0, HN, 'tufo')
    # navate laterali: arcate cieche con finestre; cleristorio con finestre ogivali
    for F in faces_of(K, 0, 4.0, W, L - 14.0, HA, 'tufo', r)[1:4:2]:
        arcade(F, 0.3, F.w - 0.3, 0.6, HA - 0.8, 10, 0.9, 0.32, 0.26, 0.72, wins=['finestra'])
        F.rect(-0.05, HA - 0.75, F.w + 0.05, HA - 0.45, 0, 0.18, 'tufo_l')
        F.merli(0.0, F.w, HA - 0.45, 'tufo', -0.5, 0.0, 0.7, 0.55, 0.9, 0.5)
    for F in faces_of(K, a0, 4.0, a1, L - 14.0, HN, 'tufo', r)[1:4:2]:
        arcade(F, 0.3, F.w - 0.3, HA + 0.6, HN - 0.8, 10, 1.1, 0.3, 0.24, 0.72, wins=['finestra'])
    E.tetto_capanna(K, 4.0, a0 - 0.2, L - 14.0, a1 + 0.2, HN, 3.0, 0.5, 0.16, 'coppi', True, True, None, False) if False else None
    # tetto della navata: due falde lungo Y
    ym = (a0 + a1) / 2
    K.prism([(a0 - 0.5, HN - 0.15), (ym, HN + 3.2), (a1 + 0.5, HN - 0.15), (a1 + 0.5, HN - 0.33), (ym, HN + 3.0), (a0 - 0.5, HN - 0.33)],
            lambda p, q, e: Vector((p, e, q)), 3.5, L - 13.5, 'coppi_y')
    # terrazze delle navate laterali dietro i merli
    K.box(0.4, 4.4, HA - 0.5, a0, L - 14.4, HA - 0.35, 'int_pa3'); K.box(a1, 4.4, HA - 0.5, W - 0.4, L - 14.4, HA - 0.35, 'int_pa3')
    # presbiterio (corpo trasversale) e tre absidi con tarsie laviche
    K.box(-2.0, L - 14.0, 0, W + 2.0, L, HN - 1.0, 'tufo')
    for F in faces_of(K, -2.0, L - 14.0, W + 2.0, L, HN - 1.0, 'tufo', r):
        arcade(F, 0.3, F.w - 0.3, 0.6, HN - 1.8, max(3, int(F.w / 4.5)), 0.9, 0.32, 0.26, 0.72, mr2='lava', wins=['feritoia', 'finestra'])
        F.rect(0.0, HN - 1.75, F.w, HN - 1.0, 0, 0.1, 'lava')
        F.merli(0.0, F.w, HN - 1.0, 'tufo', -0.5, 0.0, 0.8, 0.6, 1.0, 0.5)
    K.box(-1.6, L - 13.6, HN - 1.5, W + 1.6, L - 0.4, HN - 1.35, 'int_pa3')
    for cx, rr, hh in ((W / 2, 6.0, 15.5), (5.0, 3.4, 11.0), (W - 5.0, 3.4, 11.0)):
        nseg = 9 if rr > 4 else 7
        for i in range(nseg):
            t0 = math.pi * i / nseg; t1 = math.pi * (i + 1) / nseg
            p0 = Vector((cx + rr * math.cos(t0), L + rr * math.sin(t0), 0)); p1 = Vector((cx + rr * math.cos(t1), L + rr * math.sin(t1), 0))
            K.prism([(p0.x, p0.y), (p1.x, p1.y), (cx, L)], lambda p, q, e: Vector((p, q, e)), 0, hh, 'tufo')
            u = (p1 - p0).normalized()
            F = Fac(K, p0, u, (p0 - p1).length, hh, 'tufo', r)
            # archi intrecciati resi come due ordini di archi ciechi bicromi lavici + rotelle, fascia a zig-zag
            wd = F.w
            blind_arch(F, 0.12, wd - 0.12, 0.6, hh * 0.55 - ogive_h(wd - 0.24), hh * 0.55 + 0.1, 0.22, 0.2, 0.75, 'tufo', 'lava', 'tufo_l', 'feritoia' if i % 2 == 0 else None)
            blind_arch(F, 0.12, wd - 0.12, hh * 0.58, hh - 0.9 - ogive_h(wd - 0.24), hh - 0.7, 0.22, 0.2, 0.75, 'tufo', 'lava', 'tufo_l', None)
            F.rect(0.0, hh - 0.7, wd, hh - 0.35, 0, 0.12, 'lava')
            for k in range(2):
                pc = F.P(wd * (0.25 + 0.5 * k), 0, 0.24)
                revolve(K, pc.x, pc.y, [(0.0, hh * 0.565), (0.0, hh * 0.565)], 'lava', 6) if False else None
        revolve(K, cx, L, [(rr + 0.15, hh), (rr + 0.15, hh + 0.25), (0.0, hh + rr * 0.3)], 'coppi', 20, False)
    # quattro torri angolari (due in facciata, due sul presbiterio)
    for (tx, ty, th, tw) in ((-3.0, 0.0, 31.0, 7.0), (W - 4.0, 0.0, 31.0, 7.0), (-4.0, L - 7.0, 26.0, 6.0), (W - 2.0, L - 7.0, 26.0, 6.0)):
        K.box(tx, ty, 0, tx + tw, ty + tw, th, 'tufo')
        for F in faces_of(K, tx, ty, tx + tw, ty + tw, th, 'tufo', r):
            arcade(F, 0.15, F.w - 0.15, 0.5, th * 0.45, 1, 0.65, 0.3, 0.26, 0.72, wins=['feritoia'])
            arcade(F, 0.15, F.w - 0.15, th * 0.45, th * 0.72, 1, 0.65, 0.3, 0.26, 0.72, mr2='lava', wins=['finestra'])
            arcade(F, 0.15, F.w - 0.15, th * 0.72, th - 1.6, 1, 0.65, 0.3, 0.26, 0.72, mr2='lava', wins=['bifora'])
            F.rect(-0.1, th - 1.6, F.w + 0.1, th - 1.25, 0, 0.2, 'tufo_l')
            F.merli(-0.1, F.w + 0.1, th - 1.25, 'tufo', -0.55, 0.0, 0.8, 0.6, 1.05, 0.3)
        K.box(tx + 0.6, ty + 0.6, th - 1.35, tx + tw - 0.6, ty + tw - 0.6, th - 1.2, 'int_pa3')
    bandiera(K, (W - 0.5, 3.5, 31.0 - 1.2), 6.5, 2.8, 1.8, math.radians(170))
    # facciata ovest: portale normanno a ghiere rientranti, bifora, coronamento merlato
    K.box(4.0, 0.0, 0, W - 4.0, 4.0, HN + 1.0, 'tufo')
    F = Fac(K, (4.0, 0, 0), (1, 0, 0), W - 8.0, HN + 1.0, 'tufo', r)
    Wf = W - 8.0
    F.rect(Wf / 2 - 1.8, 0, Wf / 2 + 1.8, 6.0, -1.2, 0.0, 'vano')
    F.dark([(Wf / 2 - 1.8, 0.0)] + ogive(Wf / 2 - 1.8, Wf / 2 + 1.8, 6.0) + [(Wf / 2 + 1.8, 0.0)], 0.01)
    ring(F, Wf / 2 - 1.8, Wf / 2 + 1.8, 6.0, 0.35, 0.0, 0.25, 'tufo_l', 'lava')
    ring(F, Wf / 2 - 2.15, Wf / 2 + 2.15, 6.0, 0.35, 0.0, 0.45, 'lava', 'tufo_l', (0.75 * 3.6 + 0.35) / 4.3)
    ring(F, Wf / 2 - 2.5, Wf / 2 + 2.5, 6.0, 0.4, 0.0, 0.65, 'tufo_l', 'lava', (0.75 * 3.6 + 0.7) / 5.0)
    F.rect(Wf / 2 - 2.9, 0, Wf / 2 - 1.8, 6.0, 0, 0.45, 'tufo_l'); F.rect(Wf / 2 + 1.8, 0, Wf / 2 + 2.9, 6.0, 0, 0.45, 'tufo_l')
    F.rect(Wf / 2 - 2.9, 0, Wf / 2 - 2.5, 6.0, 0.45, 0.65, 'tufo_l'); F.rect(Wf / 2 + 2.5, 0, Wf / 2 + 2.9, 6.0, 0.45, 0.65, 'tufo_l')
    bifora(F, Wf / 2, 11.5, 3.6, 5.2, 'tufo_l', 'lava')
    for a in (3.0, Wf - 3.0):
        win_ogiva(F, a, 12.0, 0.9, 2.6, 'tufo_l', 'lava')
        F.rect(a - 1.4, 0, a + 1.4, 4.4, 0, 0.0, 'tufo') if False else None
        win_ogiva(F, a, 1.0, 1.6, 3.6, 'tufo_l', 'lava')
        F.dark([(a - 0.8, 0.0)] + ogive(a - 0.8, a + 0.8, 1.0 + 3.6 - ogive_h(1.6)) + [(a + 0.8, 0.0)], 0.012)
    F.rect(-0.1, 8.8, Wf + 0.1, 9.2, 0, 0.18, 'tufo_l')
    F.rect(0, HN + 0.3, Wf, HN + 0.6, 0, 0.2, 'lava')
    F.merli(0.0, Wf, HN + 0.6, 'tufo', -0.6, 0.0, 0.8, 0.6, 1.05, 0.4)
    return K.to_object(coll)


# ================================================================== Ponte dell'Ammiraglio
def ponte_ammiraglio(coll=None):
    r = random.Random(48)
    K = Kit('ponte_ammiraglio')
    Wd = 6.2
    spans = [4.0, 5.6, 7.4, 9.6, 7.4, 5.6, 4.0]
    piers = 3.2
    Ltot = sum(spans) + piers * (len(spans) + 1)
    def top(x):                                           # schiena d'asino
        t = (x - Ltot / 2) / (Ltot / 2)
        return 11.0 - 6.0 * t * t
    base = -2.0
    F = Fac(K, (0, 0, 0), (1, 0, 0), Ltot, 12, 'tufo', r)
    x = 0.0
    xs = []
    for i, s in enumerate(spans):
        p0 = x; p1 = x + piers
        xs.append((p0, p1))
        x = p1 + s
    xs.append((x, x + piers))
    # pile con sproni (rostri) a monte e a valle
    for i, (p0, p1) in enumerate(xs):
        hp = min(top(p0), top(p1)) - 0.5
        F.rect(p0, base, p1, 1.4 + 0.8 * (1 - abs(i - 3.5) / 3.5), -0.0, Wd, 'tufo') if False else None
        F.rect(p0, base, p1, top((p0 + p1) / 2) - 0.6, 0.0, Wd, 'tufo')
        if 0 < i < len(xs) - 1:
            for side, d0 in ((-1, 0.0), (1, Wd)):
                c = (p0 + p1) / 2
                pts = [(p0, d0), (p1, d0), (c, d0 + side * 2.0)]
                K.prism([(F.P(a, 0, d)[0], F.P(a, 0, d)[1]) for a, d in pts], lambda p, q, e: Vector((p, q, e)), base, 3.2, 'tufo')
                K.prism([(F.P(a, 0, d)[0], F.P(a, 0, d)[1]) for a, d in pts[:2]] + [(F.P(c, 0, d0 + side * 0.4)[0], F.P(c, 0, d0 + side * 0.4)[1])],
                        lambda p, q, e: Vector((p, q, e)), 3.2, 3.6, 'tufo_l')
    # archi maggiori acuti (ghiera di conci) e pennacchi fino al piano stradale
    x = piers
    for i, s in enumerate(spans):
        a0, a1 = x, x + s
        bs = 1.0 + 0.6 * (s / 9.6)
        tt = [top(a0 - piers / 2 + k * (s + piers) / 6) for k in range(7)]
        O = ogive(a0, a1, bs, 0.85, 8)
        F.poly([(a0 - piers / 2, bs)] + O + [(a1 + piers / 2, bs)] + [(a1 + piers / 2 - k * (s + piers) / 6, tt[6 - k]) for k in range(7)], 0.02, Wd - 0.02, 'tufo')
        for d0, d1 in ((-0.12, 0.02), (Wd - 0.02, Wd + 0.12)):
            ring(F, a0, a1, bs, 0.55, d0, d1, 'tufo_l', None, 0.85, 8)
        F.dark([(a0, base)] + O + [(a1, base)], -0.13) if False else None
        x = a1 + piers
    # aperture di alleggerimento sulle pile centrali (archetti acuti passanti, resi scuri sui due fronti)
    for i, (p0, p1) in enumerate(xs[1:-1]):
        if i in (0, len(xs) - 3):
            continue
        c = (p0 + p1) / 2
        w = 1.3; b0 = top(c) - 4.2 - (0.0 if i != 2 else 0.0)
        for d, (r0, r1) in ((-0.012, (-0.07, 0.0)), (Wd + 0.012, (Wd, Wd + 0.07))):
            F.dark([(c - w / 2, b0)] + ogive(c - w / 2, c + w / 2, b0 + 1.6, 0.8, 5) + [(c + w / 2, b0)], d)
            ring(F, c - w / 2, c + w / 2, b0 + 1.6, 0.25, r0, r1, 'tufo_l', None, 0.8, 5)
    # piano stradale e parapetti
    n = 24
    for k in range(n):
        xa = Ltot * k / n; xb = Ltot * (k + 1) / n
        F.poly([(xa, top(xa) - 0.6), (xb, top(xb) - 0.6), (xb, top(xb)), (xa, top(xa))], 0.0, Wd, 'tufo')
        F.poly([(xa, top(xa)), (xb, top(xb)), (xb, top(xb) + 0.06), (xa, top(xa) + 0.06)], 0.5, Wd - 0.5, 'terra_batt')
        for d0, d1 in ((-0.05, 0.5), (Wd - 0.5, Wd + 0.05)):
            F.poly([(xa, top(xa)), (xb, top(xb)), (xb, top(xb) + 1.0), (xa, top(xa) + 1.0)], d0, d1, 'tufo_s')
    # rampe d'accesso
    for (xa, xb, sgn) in ((-14.0, 0.0, 1), (Ltot, Ltot + 14.0, -1)):
        za = top(0.0) if sgn > 0 else top(Ltot)
        if sgn > 0:
            F.poly([(xa, 0.0), (xb, za), (xb, base), (xa, base)], 0.0, Wd, 'tufo_s')
            F.poly([(xa, 0.0), (xb, za), (xb, za + 0.06), (xa, 0.06)], 0.5, Wd - 0.5, 'terra_batt')
        else:
            F.poly([(xa, za), (xb, 0.0), (xb, base), (xa, base)], 0.0, Wd, 'tufo_s')
            F.poly([(xa, za), (xb, 0.0), (xb, 0.06), (xa, za + 0.06)], 0.5, Wd - 0.5, 'terra_batt')
    ob = K.to_object(coll)
    ob['lunghezza'] = Ltot
    return ob


# ================================================================== case di Palermo
def casa_pa(seed, w=8.0, d=9.0, h=7.0, detail=True, coll=None, name=None):
    """casa a cubo intonacata con terrazza piana: porta ogivale o architravata, finestrelle, a volte loggetta,
    scala esterna, gafio ligneo (balcone chiuso a grata), tenda, doccioni"""
    r = random.Random(seed)
    K = Kit(name or 'casa_pa_%d' % seed)
    m = r.choice(['int_pa', 'int_pa2', 'int_pa3', 'int_pa4', 'int_pa5', 'int_pa6', 'int_pa7', 'int_pa8', 'tufo_s', 'tufo'])
    K.box(0, 0, 0, w, d, h, m)
    K.box(-0.05, -0.05, 0, w + 0.05, d + 0.05, 0.45, 'tufo_s')
    tetto = r.random() < 0.3
    if tetto:
        E.tetto_capanna(K, 0, 0, w, d, h, min(2.6, d * 0.24), 0.45, 0.14, 'coppi', False, True, m)
    else:
        terrazza(K, 0, 0, w, d, h, m, 0.75, 0.28, r.choice(['int_pa3', 'int_pa7', 'terra_batt', 'int_pa5', 'int_pa3']))
    fl = max(1, int(h / 3.4))
    deco_band = r.random() < 0.5; deco_quoin = r.random() < 0.4 and m.startswith('int'); zoc = r.choice([None, None, 'int_pa8', 'int_pa6', 'tufo_s'])
    scuri = r.random() < 0.5
    for i, F in enumerate(faces_of(K, 0, 0, w, d, h, m, r)):
        if detail and deco_band:
            for f in range(1, fl):
                F.rect(-0.02, f * 3.4 - 0.1, F.w + 0.02, f * 3.4 + 0.08, 0, 0.07, 'tufo_l')
        if detail and deco_quoin:
            z = 0.45
            k = 0
            while z < h - 0.4:
                ww = 0.55 if k % 2 else 0.35
                F.rect(-0.02, z, ww, z + 0.3, 0, 0.04, 'tufo_s'); F.rect(F.w - ww, z, F.w + 0.02, z + 0.3, 0, 0.04, 'tufo_s')
                z += 0.32; k += 1
        if detail and zoc and i == 0:
            F.rect(0.0, 0.45, F.w, 1.3, 0, 0.02, zoc)
        if i == 0:
            # porta
            pa = r.uniform(1.4, F.w - 1.4)
            if r.random() < 0.6:
                F.dark([(pa - 0.65, 0.0)] + ogive(pa - 0.65, pa + 0.65, 2.1, 0.75, 5) + [(pa + 0.65, 0.0)])
                ring(F, pa - 0.65, pa + 0.65, 2.1, 0.22, 0, 0.08, 'tufo_l', 'lava' if r.random() < 0.3 else None)
                F.rect(pa - 0.62, 0.0, pa - 0.02, 2.0, 0.0, 0.05, 'legno')
            else:
                F.dark([(pa - 0.6, 0.0), (pa + 0.6, 0.0), (pa + 0.6, 2.3), (pa - 0.6, 2.3)])
                F.rect(pa - 0.8, 2.3, pa + 0.8, 2.6, 0, 0.1, 'tufo_l')
                F.rect(pa - 0.58, 0.0, pa - 0.02, 2.25, 0.0, 0.05, 'legno')
            if detail and r.random() < 0.5:                        # bottega con banco e tenda
                ba = (pa + F.w) / 2 if pa < F.w / 2 else pa / 2
                if abs(ba - pa) > 2.0:
                    F.dark([(ba - 0.9, 0.0), (ba + 0.9, 0.0), (ba + 0.9, 2.2), (ba - 0.9, 2.2)])
                    F.rect(ba - 1.05, 2.2, ba + 1.05, 2.45, 0, 0.1, 'tufo_l')
                    F.rect(ba - 0.9, 0.0, ba + 0.9, 0.8, 0.0, 0.45, 'tufo_s')
                    F.side([(0.0, 2.75), (1.4, 2.25), (1.4, 2.2), (0.0, 2.7)], ba - 1.2, ba + 1.2, r.choice(['tenda', 'tenda_r']))
                    for k in range(3):
                        F.rect(ba - 0.7 + k * 0.5, 0.8, ba - 0.4 + k * 0.5, 1.0 + r.random() * 0.2, 0.05, 0.4, r.choice(['botte', 'tela_n', 'legno']))
            for f in range(1, fl):
                for k in range(r.choice([1, 2, 2, 3])):
                    a = F.w * (k + 1) / 4 + r.uniform(-0.3, 0.3)
                    if r.random() < 0.25 and F.w > 6:
                        bifora(F, F.w / 2, f * 3.4 + 0.7, 1.6, 2.0, 'tufo_l', 'lava')
                        break
                    win_ogiva(F, a, f * 3.4 + 0.9, 0.6, 1.2, 'tufo_l') if detail else feritoia(F, a, f * 3.4 + 0.9, 0.5, 1.1)
                    if detail and scuri:
                        F.rect(a - 0.62, f * 3.4 + 0.9, a - 0.36, f * 3.4 + 2.0, 0.02, 0.08, 'legno_v'); F.rect(a + 0.36, f * 3.4 + 0.9, a + 0.62, f * 3.4 + 2.0, 0.02, 0.08, 'legno_v')
            if detail and r.random() < 0.35 and fl >= 2:            # gafio: balconcino chiuso a grata di legno
                ga = r.uniform(2.0, F.w - 2.0)
                b0 = 3.6
                F.rect(ga - 0.9, b0, ga + 0.9, b0 + 1.8, 0.0, 0.7, 'legno_v')
                F.rect(ga - 1.0, b0 - 0.15, ga + 1.0, b0, 0.0, 0.8, 'legno')
                F.rect(ga - 1.0, b0 + 1.8, ga + 1.0, b0 + 1.95, 0.0, 0.85, 'legno')
                for k in range(7):
                    F.dark([(ga - 0.75 + k * 0.25, b0 + 0.3), (ga - 0.68 + k * 0.25, b0 + 0.3), (ga - 0.68 + k * 0.25, b0 + 1.5), (ga - 0.75 + k * 0.25, b0 + 1.5)], 0.71)
            # doccioni
            for a in (0.6, F.w - 0.6):
                p = F.P(a, 0, 0.0)
                F.rect(a - 0.07, h - 0.25, a + 0.07, h - 0.12, 0.0, 0.5, 'tufo_l')
        else:
            for f in range(1, fl):
                if r.random() < 0.7:
                    feritoia(F, r.uniform(1.0, F.w - 1.0), f * 3.4 + 0.9, 0.45, 1.1)
    # scala esterna su un fianco verso la terrazza o il primo piano
    if detail and r.random() < 0.45:
        G = Fac(K, (w, 0, 0), (0, 1, 0), d, h, m, r)
        steps = int(3.4 / 0.25)
        for s in range(steps):
            G.rect(0.6 + s * 0.3, 0, 0.9 + s * 0.3, (s + 1) * 0.25, 0.0, 1.0, 'tufo_s')
        G.rect(0.6, 0, 0.6 + steps * 0.3, 0.0, 0, 0, m) if False else None
    # loggetta sulla terrazza (casa ricca)
    if tetto:
        pass
    elif r.random() < 0.3:
        lx0, ly0 = w * 0.45, d * 0.4
        K.box(lx0, ly0, h, w - 0.3, d - 0.3, h + 3.0, m)
        G = Fac(K, (lx0, ly0, 0), (1, 0, 0), w - 0.3 - lx0, h + 3, m, r)
        n = max(1, int((w - 0.3 - lx0) / 1.6))
        for k in range(n):
            a = (k + 0.5) * (w - 0.3 - lx0) / n
            G.dark([(a - 0.5, h + 0.2)] + ogive(a - 0.5, a + 0.5, h + 2.0, 0.75, 4) + [(a + 0.5, h + 0.2)])
        K.box(lx0 - 0.1, ly0 - 0.1, h + 3.0, w - 0.2, d - 0.2, h + 3.2, 'tufo_l')
    elif r.random() < 0.4:            # pergola con tenda sulla terrazza
        for (px, py) in ((w * 0.3, d * 0.3), (w * 0.8, d * 0.3), (w * 0.3, d * 0.8), (w * 0.8, d * 0.8)):
            K.box(px - 0.06, py - 0.06, h, px + 0.06, py + 0.06, h + 2.3, 'legno')
        K.box(w * 0.28, d * 0.28, h + 2.3, w * 0.82, d * 0.82, h + 2.36, r.choice(['tenda', 'tela_n', 'tenda_r']))
    return K.to_object(coll)


def casatorre_pa(seed, w=7.5, h=18.0, coll=None, name=None):
    """casa-torre di famiglia latina: calcarenite, bifore bicrome, merli rettangolari (cfr. casatorre_sicilia del gioco)"""
    r = random.Random(seed)
    K = Kit(name or 'casatorre_pa_%d' % seed)
    K.box(0, 0, 0, w, w, h, 'tufo')
    K.box(-0.25, -0.25, 0, w + 0.25, w + 0.25, 1.8, 'tufo_s')
    for i, F in enumerate(faces_of(K, 0, 0, w, w, h, 'tufo', r)):
        if i == 0:
            F.dark([(w / 2 - 0.7, 0.0)] + ogive(w / 2 - 0.7, w / 2 + 0.7, 2.4) + [(w / 2 + 0.7, 0.0)])
            ring(F, w / 2 - 0.7, w / 2 + 0.7, 2.4, 0.3, 0, 0.12, 'tufo_l', 'lava')
        feritoia(F, w / 2, 5.0, 0.3, 1.4)
        bifora(F, w / 2, h * 0.45, 2.6, 3.0, 'tufo_l', 'lava')
        bifora(F, w / 2, h * 0.7, 2.6, 3.0, 'tufo_l', 'lava')
        F.rect(0.0, h - 1.4, w, h - 1.0, 0, 0.1, 'lava')
        F.rect(-0.1, h - 1.0, w + 0.1, h - 0.7, 0, 0.2, 'tufo_l')
        F.merli(-0.1, w + 0.1, h - 0.7, 'tufo', -0.5, 0.0, 0.85, 0.6, 1.0, 0.5)
    K.box(0.5, 0.5, h - 0.8, w - 0.5, w - 0.5, h - 0.65, 'int_pa3')
    return K.to_object(coll)


# ================================================================== mura e porte
def mura_pa(L=60.0, H=10.0, t=2.4, coll=None, name='mura_pa', seed=0):
    r = random.Random(seed)
    K = Kit(name)
    K.box(0, 0, 0, L, t, H, 'pietra_mura')
    K.prism([(0, -0.9), (0, 0)], lambda p, q, e: Vector((p, q, e)), 0, 1, 'tufo') if False else None
    # scarpa
    F = Fac(K, (0, 0, 0), (1, 0, 0), L, H, 'pietra_mura', r)
    F.side([(0, 0), (1.4, 0), (0.0, 4.0)], 0, L, 'pietra_mura')
    F.rect(0, H - 0.3, L, H, 0, 0.15, 'tufo_l')
    F.merli(0, L, H, 'pietra_mura', -0.6, 0.05, 0.9, 0.7, 1.15, 0.9)
    G = Fac(K, (L, t, 0), (-1, 0, 0), L, H, 'pietra_mura', r)
    G.rect(0, H, L, H + 1.0, 0, 0.4, 'pietra_mura')
    K.box(0, 0.6, H - 0.05, L, t - 0.4, H + 0.02, 'terra_batt')
    return K.to_object(coll)


def torre_mura_pa(w=8.0, H=15.0, coll=None, name='torre_mura_pa', seed=0):
    r = random.Random(seed)
    K = Kit(name)
    K.box(0, 0, 0, w, w, H, 'pietra_mura')
    for F in faces_of(K, 0, 0, w, w, H, 'pietra_mura', r):
        F.side([(0, 0), (1.4, 0), (0.0, 4.0)], 0, F.w, 'pietra_mura')
        feritoia(F, F.w / 2, 5.0, 0.3, 1.5)
        feritoia(F, F.w / 2, 9.5, 0.3, 1.5)
        feritoia(F, F.w / 2, 14.0, 0.3, 1.5)
        F.rect(-0.1, H - 0.3, F.w + 0.1, H, 0, 0.18, 'tufo_l')
        F.merli(-0.1, F.w + 0.1, H, 'pietra_mura', -0.6, 0.0, 0.9, 0.7, 1.15, 0.9)
    K.box(0.5, 0.5, H - 0.05, w - 0.5, w - 0.5, H + 0.05, 'terra_batt')
    return K.to_object(coll)


def porta_pa(coll=None, name='porta_pa', seed=0, flag=True):
    """porta urbana: fornice ogivale a ghiera bicroma tra due torri, iscrizione, bandiera d'Aragona"""
    r = random.Random(seed)
    K = Kit(name)
    Wt, D, H = 16.0, 9.0, 15.0
    K.box(0, 0, 0, Wt, D, H, 'tufo')
    for x0 in (-6.0, Wt):
        K.box(x0, -1.5, 0, x0 + 6.0, D + 1.0, H + 4.0, 'tufo')
        for F in faces_of(K, x0, -1.5, x0 + 6.0, D + 1.0, H + 4.0, 'tufo', r):
            F.side([(0, 0), (0.9, 0), (0.0, 3.0)], 0, F.w, 'tufo_s')
            feritoia(F, F.w / 2, 6.0, 0.3, 1.5); feritoia(F, F.w / 2, 11.5, 0.3, 1.5)
            F.rect(-0.1, H + 3.7, F.w + 0.1, H + 4.0, 0, 0.18, 'tufo_l')
            F.merli(-0.1, F.w + 0.1, H + 4.0, 'tufo', -0.6, 0.0, 0.9, 0.65, 1.15, 0.9)
        K.box(x0 + 0.5, -1.0, H + 3.9, x0 + 5.5, D + 0.5, H + 4.05, 'terra_batt')
    for side in (0, 1):
        F = Fac(K, (0, 0, 0), (1, 0, 0), Wt, H, 'tufo', r) if side == 0 else Fac(K, (Wt, D, 0), (-1, 0, 0), Wt, H, 'tufo', r)
        a = Wt / 2; w = 5.0; bs = 6.0
        F.dark([(a - w / 2, 0.0)] + ogive(a - w / 2, a + w / 2, bs, 0.75, 8) + [(a + w / 2, 0.0)])
        ring(F, a - w / 2, a + w / 2, bs, 0.6, 0, 0.2, 'tufo_l', 'lava', 0.75, 8)
        F.rect(a - w / 2 - 0.6, 0, a - w / 2, bs, 0, 0.2, 'tufo_l'); F.rect(a + w / 2, 0, a + w / 2 + 0.6, bs, 0, 0.2, 'tufo_l')
        if side == 0:
            cufica(F, 2.0, Wt - 2.0, bs + ogive_h(w) + 1.4, 0.8, 0.12)
        F.rect(-0.1, H - 0.3, F.w + 0.1, H, 0, 0.18, 'tufo_l')
        F.merli(-0.1, F.w + 0.1, H, 'tufo', -0.6, 0.0, 0.9, 0.65, 1.15, 0.9)
    K.box(0, 0, 0, Wt, D, 0.02, 'terra_batt')
    # passaggio interno scuro (vano attraverso la porta)
    K.box(Wt / 2 - 2.5, -0.02, 0.0, Wt / 2 + 2.5, D + 0.02, 0.01, 'terra_batt')
    if flag:
        bandiera(K, (Wt + 3.0, D / 2, H + 4.0), 6.0, 2.8, 1.8, math.radians(160))
    return K.to_object(coll)


# ================================================================== vegetazione (prototipi a misura reale)
def palma(name, seed, h=10.0, nfr=32, nleaf=22, far=False, coll=None):
    """palma da dattero: stipite ad anelli leggermente curvo, corona di foglie pennate arcuate (foglioline a V),
    gonna di foglie secche, caschi di datteri"""
    r = random.Random(seed)
    K = Kit(name)
    lean = Vector((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), 0))
    pts = [Vector((0, 0, 0)) + lean * ((k / 6) ** 2) + Vector((0, 0, h * k / 6)) for k in range(7)]
    bm = K.bm; mi = K.mi('tronco_palma')
    seg = 7 if not far else 5
    rings = []
    for k, p in enumerate(pts):
        rad = 0.30 - 0.08 * k / 6 + (0.08 if k == 0 else 0)
        rings.append([bm.verts.new(p + Vector((rad * math.cos(2 * math.pi * i / seg), rad * math.sin(2 * math.pi * i / seg), 0))) for i in range(seg)])
    for A, B in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            f = bm.faces.new((A[i], A[(i + 1) % seg], B[(i + 1) % seg], B[i])); f.material_index = mi; f.smooth = True
    top = pts[-1]
    mf = K.mi('foglia_palma'); md = K.mi('fronda_secca')
    def frond(a, el, Lf, mat, droop=0.22, nl=nleaf):
        d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        side = Vector((-math.sin(a), math.cos(a), 0))
        p = top.copy(); ps = [p.copy()]
        for j in range(8):
            p = p + d * (Lf / 8); d = (d + Vector((0, 0, -droop))).normalized(); ps.append(p.copy())
        # rachide
        for j in range(8):
            q0, q1 = ps[j], ps[j + 1]
            vs = [bm.verts.new(q0 + side * 0.03), bm.verts.new(q1 + side * 0.015), bm.verts.new(q1 - side * 0.015), bm.verts.new(q0 - side * 0.03)]
            f = bm.faces.new(vs); f.material_index = mat
        if far:
            for sg in (-1, 1):
                for j in range(1, 8):
                    q0, q1 = ps[j], ps[j + 1] if j < 8 else ps[j]
                    wl = 0.55 * (1 - j / 9.5)
                    o0 = side * sg * wl + Vector((0, 0, -0.12)); o1 = side * sg * wl * 0.8 + Vector((0, 0, -0.12))
                    f = bm.faces.new((bm.verts.new(q0), bm.verts.new(q1), bm.verts.new(q1 + o1), bm.verts.new(q0 + o0))); f.material_index = mat
            return
        for j in range(nl):
            t = 0.12 + 0.86 * j / nl
            fi = t * 8; jj = min(7, int(fi)); fr = fi - jj
            q = ps[jj].lerp(ps[jj + 1], fr)
            tang = (ps[jj + 1] - ps[jj]).normalized()
            ll = 0.85 * math.sin(math.pi * (0.25 + 0.75 * t)) + 0.2
            for sg in (-1, 1):
                for up in (0.32, -0.05):
                    dirl = (side * sg * 0.85 + tang * 0.42 + Vector((0, 0, up))).normalized()
                    dirl = (dirl + Vector((r.uniform(-0.1, 0.1), r.uniform(-0.1, 0.1), r.uniform(-0.12, 0.05)))).normalized()
                    tip = q + dirl * ll
                    wv = tang * 0.05
                    mid = q.lerp(tip, 0.5) + Vector((0, 0, -0.04))
                    f = bm.faces.new((bm.verts.new(q - wv), bm.verts.new(q + wv), bm.verts.new(mid + wv * 0.8), bm.verts.new(tip + Vector((0, 0, -0.12))), bm.verts.new(mid - wv * 0.8)))
                    f.material_index = mat
    for k in range(nfr):
        a = k * 2.39996 + r.uniform(-0.15, 0.15)
        el = -0.35 + 1.35 * (k / max(1, nfr - 1)) ** 0.8 + r.uniform(-0.1, 0.1)
        frond(a, el, r.uniform(3.0, 3.8), mf)
    if not far:
        for k in range(8):
            a = k * 0.785 + r.uniform(-0.2, 0.2)
            frond(a, -1.2, 2.0, md, 0.05, 8)
        mdt = K.mi('datteri')
        for k in range(4):
            a = k * 1.57 + r.random() * 0.6
            c = top + Vector((math.cos(a) * 0.4, math.sin(a) * 0.4, -0.45))
            for i in range(22):
                off = Vector((r.uniform(-0.14, 0.14), r.uniform(-0.14, 0.14), -r.uniform(0.0, 0.55))) + Vector((math.cos(a), math.sin(a), 0)) * 0.12 * (1 + i / 22)
                res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.035)
                for v in res['verts']:
                    v.co = c + off + Vector((v.co.x, v.co.y, v.co.z * 1.4))
                    for f in v.link_faces:
                        f.material_index = mdt
    return K.to_object(coll)


def agrume(name, seed, far=False, fruit='arancia', coll=None):
    """arancio amaro / limone: tronco corto, chioma densa a globi, frutti"""
    r = random.Random(seed)
    K = Kit(name)
    bm = K.bm
    K.cyl((0, 0), 0.12, 0.08, 0, 1.1, 'corteccia_a', 6)
    ml = K.mi('foglia_agrume')
    cs = []
    nl = 6 if far else 16
    for k in range(nl):
        a = r.uniform(0, 6.28); dd = r.uniform(0.3, 1.1) if k else 0.0
        c = Vector((math.cos(a) * dd, math.sin(a) * dd, r.uniform(2.0, 2.9) if k else 2.4))
        rad = r.uniform(0.85, 1.05) if k == 0 else r.uniform(0.45, 0.75)
        cs.append((c, rad))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1 if far else 2, radius=rad)
        for v in res['verts']:
            n = v.co.normalized()
            jit = 1.0 + 0.16 * math.sin(9 * n.x + seed) * math.sin(7 * n.y + k) + r.uniform(-0.16, 0.16)
            v.co = c + v.co * jit
            if v.co.z < 1.3:
                v.co.z = 1.3 + (v.co.z - 1.3) * 0.3
        for f in res['faces'] if 'faces' in res else []:
            pass
        for v in res['verts']:
            for f in v.link_faces:
                f.material_index = ml; f.smooth = True
    if not far:
        mf = K.mi(fruit)
        for i in range(36):
            c, rad = cs[r.randrange(len(cs))]
            d = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.7, 0.7))).normalized()
            p = c + d * rad * 1.03
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.065)
            for v in res['verts']:
                v.co = p + v.co
                for f in v.link_faces:
                    f.material_index = mf
    return K.to_object(coll)


def canna_zucchero(name, seed, coll=None):
    """cespo di canna da zucchero: culmi spessi, foglie lunghe arcuate"""
    r = random.Random(seed)
    K = Kit(name)
    bm = K.bm
    ms = K.mi('canna'); ml = K.mi('foglia_palma')
    for k in range(9):
        a = r.uniform(0, 6.28); dd = r.uniform(0, 0.35)
        b = Vector((math.cos(a) * dd, math.sin(a) * dd, 0))
        h = r.uniform(2.4, 3.3)
        tip = b + Vector((r.uniform(-0.2, 0.2), r.uniform(-0.2, 0.2), h))
        res = bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=0.025, radius2=0.018, depth=h)
        q = (tip - b).to_track_quat('Z', 'Y')
        for v in res['verts']:
            v.co = (b + tip) / 2 + q @ v.co
            for f in v.link_faces:
                f.material_index = ms
        for j in range(5):
            p = b.lerp(tip, 0.55 + 0.09 * j)
            ang = r.uniform(0, 6.28)
            dirl = Vector((math.cos(ang), math.sin(ang), 0.6)).normalized()
            p1 = p + dirl * 0.6; p2 = p1 + Vector((dirl.x * 0.6, dirl.y * 0.6, -0.4))
            side = Vector((-math.sin(ang), math.cos(ang), 0)) * 0.04
            vs = [bm.verts.new(p - side), bm.verts.new(p + side), bm.verts.new(p1 + side), bm.verts.new(p1 - side)]
            f = bm.faces.new(vs); f.material_index = ml
            f = bm.faces.new((vs[3], vs[2], bm.verts.new(p2))); f.material_index = ml
    return K.to_object(coll)


# ================================================================== navi, chiesette, castello a mare (aggiunte per il volo)
def nave(seed, kind='tarida', coll=None, name=None):
    """nave mediterranea del Duecento: tarida/bucio (scafo panciuto, due alberi a vela latina) o galea (lunga, remi, un albero)"""
    r = random.Random(seed)
    K = Kit(name or 'nave_%s_%d' % (kind, seed))
    bm = K.bm; mi = K.mi('scafo')
    if kind == 'galea':
        L, B, Hh = 36.0, 4.8, 2.2
    else:
        L, B, Hh = 24.0, 7.5, 4.2
    ns = 12
    secs = []
    for i in range(ns + 1):
        t = i / ns
        x = (t - 0.5) * L
        bw = B / 2 * (math.sin(math.pi * t) ** (0.55 if kind == 'tarida' else 0.35))
        sheer = Hh + (1.2 if kind == 'tarida' else 0.6) * (2 * t - 1) ** 2
        keel = -1.2 + 0.9 * (2 * t - 1) ** 6
        ring = [Vector((x, -bw, sheer)), Vector((x, -bw * 0.95, sheer * 0.5)), Vector((x, -bw * 0.55, keel * 0.7)), Vector((x, 0, keel)),
                Vector((x, bw * 0.55, keel * 0.7)), Vector((x, bw * 0.95, sheer * 0.5)), Vector((x, bw, sheer))]
        secs.append([bm.verts.new(v) for v in ring])
    for a, b in zip(secs[:-1], secs[1:]):
        for j in range(6):
            f = bm.faces.new((a[j], a[j + 1], b[j + 1], b[j])); f.material_index = mi; f.smooth = True
    md = K.mi('legno')
    for a, b in zip(secs[:-1], secs[1:]):
        f = bm.faces.new((a[0], b[0], b[6], a[6])); f.material_index = md
    if kind == 'tarida':
        K.box(-L / 2 + 0.5, -B * 0.32, Hh + 0.8, -L / 2 + 5.5, B * 0.32, Hh + 2.6, 'legno')        # castello di poppa
        K.box(L / 2 - 4.5, -B * 0.25, Hh + 0.8, L / 2 - 0.8, B * 0.25, Hh + 2.2, 'legno')          # castello di prua
        masts = [(L * 0.12, 18.0), (-L * 0.14, 14.0)]
    else:
        K.box(-L / 2 + 0.8, -B * 0.3, Hh + 0.3, -L / 2 + 5.0, B * 0.3, Hh + 1.8, 'legno')
        masts = [(L * 0.1, 15.0)]
        for i in range(18):
            x = -L * 0.36 + i * L * 0.04
            for sg in (-1, 1):
                p0 = Vector((x, sg * B * 0.5, Hh + 0.3)); p1 = Vector((x - 1.0, sg * (B * 0.5 + 5.0), -0.2))
                d = (p1 - p0); sd = Vector((d.y, -d.x, 0)).normalized() * 0.05
                f = bm.faces.new((bm.verts.new(p0 - sd), bm.verts.new(p0 + sd), bm.verts.new(p1 + sd), bm.verts.new(p1 - sd))); f.material_index = md
    mv = K.mi('vela')
    for x, hm in masts:
        K.cyl((x, 0), 0.22, 0.14, Hh, Hh + hm, 'legno', 8)
        # antenna inclinata e vela latina triangolare (ammainata a metà su qualche nave)
        furl = r.random() < 0.12
        a0 = Vector((x + hm * 0.55, 0.2, Hh + hm * 0.35)); a1 = Vector((x - hm * 0.55, 0.2, Hh + hm * 1.05))
        res = bmesh.ops.create_cone(bm, cap_ends=False, segments=5, radius1=0.12, radius2=0.08, depth=(a1 - a0).length)
        q = (a1 - a0).to_track_quat('Z', 'Y')
        for v in res['verts']:
            v.co = (a0 + a1) / 2 + q @ v.co
            for f in v.link_faces:
                f.material_index = md
        if not furl:
            low = Vector((x + hm * 0.05, 0.8, Hh + 1.0))
            mid = (a0 + a1) / 2 + Vector((0, 2.4, -hm * 0.2))
            vs = [bm.verts.new(a0 + Vector((0, 0.3, 0))), bm.verts.new(mid), bm.verts.new(a1 + Vector((0, 0.3, 0))), bm.verts.new(low)]
            f = bm.faces.new((vs[0], vs[1], vs[3])); f.material_index = mv; f.smooth = True
            f = bm.faces.new((vs[1], vs[2], vs[3])); f.material_index = mv; f.smooth = True
    bandiera(K, (-L / 2 + 1.5, 0, Hh + 2.6), 4.0, 2.0, 1.3, math.radians(180))
    return K.to_object(coll)


def chiesetta(seed, coll=None, name=None):
    """chiesa minore di quartiere: aula di conci, cupoletta a calce o campaniletto a vela"""
    r = random.Random(seed)
    K = Kit(name or 'chiesetta_%d' % seed)
    w, d, h = r.uniform(9, 12), r.uniform(14, 20), r.uniform(8, 10)
    K.box(0, 0, 0, w, d, h, 'tufo')
    for F in faces_of(K, 0, 0, w, d, h, 'tufo', r):
        n = max(1, int(F.w / 4.5))
        arcade(F, 0.2, F.w - 0.2, 0.4, h - 0.5, n, 0.6, 0.25, 0.22, 0.72, wins=['feritoia'])
        F.rect(-0.05, h - 0.45, F.w + 0.05, h - 0.2, 0, 0.14, 'tufo_l')
    K.box(0.3, 0.3, h - 0.25, w - 0.3, d - 0.3, h - 0.1, 'int_pa3')
    if r.random() < 0.5:
        cupola(K, w / 2, d * 0.65, h - 0.1, min(w, 9) * 0.32, 'calce', 0.8, 'tufo', 4, 0.1, base_sq=min(w, 9) * 0.8, seg=20)
    if r.random() < 0.6:
        # campanile a più ordini con bifore bicrome e cupolina
        cx0, cy0, cw, ch = w - 0.2, -0.5, 4.6, h + 9.0
        K.box(cx0, cy0, 0, cx0 + cw, cy0 + cw, ch, 'tufo')
        for G in faces_of(K, cx0, cy0, cx0 + cw, cy0 + cw, ch, 'tufo', r):
            feritoia(G, cw / 2, 3.0, 0.28, 1.3)
            bifora(G, cw / 2, ch - 6.6, 2.4, 2.8, 'tufo_l', 'lava')
            bifora(G, cw / 2, ch - 3.4, 2.4, 2.6, 'tufo_l', 'lava')
            G.rect(-0.08, ch - 0.3, cw + 0.08, ch, 0, 0.15, 'tufo_l')
        cupola(K, cx0 + cw / 2, cy0 + cw / 2, ch, 1.6, 'calce', 0.4, 'tufo', 0, 0.12, seg=16)
    else:
        K.box(w / 2 - 1.6, -0.1, h, w / 2 + 1.6, 0.9, h + 3.4, 'tufo')
        F = Fac(K, (w / 2 - 1.6, -0.1, 0), (1, 0, 0), 3.2, h + 3.4, 'tufo', r)
        F.dark([(0.8, h + 0.6)] + ogive(0.8, 2.4, h + 2.2, 0.75, 4) + [(2.4, h + 0.6)])
    return K.to_object(coll)


def castello_mare(coll=None):
    """Castello a Mare all'imboccatura della Cala: mastio quadrato e cinta bassa merlata (aspetto C)"""
    r = random.Random(49)
    K = Kit('castello_mare')
    K.box(0, 0, 0, 40, 34, 9.0, 'tufo')
    for F in faces_of(K, 0, 0, 40, 34, 9.0, 'tufo', r):
        F.side([(0, 0), (1.0, 0), (0.0, 3.0)], 0, F.w, 'tufo_s')
        F.merli(-0.1, F.w + 0.1, 9.0, 'tufo', -0.6, 0.0, 0.9, 0.7, 1.1, 0.9)
    K.box(0.6, 0.6, 8.9, 39.4, 33.4, 9.05, 'terra_batt')
    K.box(12, 9, 0, 28, 25, 24.0, 'tufo')
    for F in faces_of(K, 12, 9, 28, 25, 24.0, 'tufo', r):
        feritoia(F, F.w / 2, 11.0, 0.32, 1.6); bifora(F, F.w / 2, 17.0, 2.4, 3.0, 'tufo_l', 'lava')
        F.rect(-0.1, 23.6, F.w + 0.1, 24.0, 0, 0.2, 'tufo_l')
        F.merli(-0.1, F.w + 0.1, 24.0, 'tufo', -0.6, 0.0, 0.9, 0.65, 1.15, 0.9)
    K.box(12.5, 9.5, 23.9, 27.5, 24.5, 24.05, 'terra_batt')
    bandiera(K, (20, 17, 24.0), 7.0, 3.0, 2.0, math.radians(200))
    return K.to_object(coll)


def fondaco(seed, coll=None, name=None):
    """fondaco/magazzino del porto: corte porticata ad archi acuti, magazzini a volta, tetti a falde di coppi, portale sul molo"""
    r = random.Random(seed)
    K = Kit(name or 'fondaco_%d' % seed)
    W, D, H = r.uniform(30, 40), r.uniform(24, 30), 8.5
    t = 7.0
    for (x0, y0, x1, y1) in ((0, 0, W, t), (0, D - t, W, D), (0, t, t, D - t), (W - t, t, W, D - t)):
        K.box(x0, y0, 0, x1, y1, H, 'tufo')
    for F in faces_of(K, 0, 0, W, D, H, 'tufo', r):
        n = max(2, int(F.w / 4.2))
        for k in range(n):
            a = (k + 0.5) * F.w / n
            if k == n // 2 and F.w > 25:
                F.dark([(a - 1.6, 0.0)] + ogive(a - 1.6, a + 1.6, 3.0) + [(a + 1.6, 0.0)])
                ring(F, a - 1.6, a + 1.6, 3.0, 0.4, 0, 0.16, 'tufo_l', 'lava')
            else:
                F.dark([(a - 1.2, 0.0)] + ogive(a - 1.2, a + 1.2, 1.9, 0.6, 5) + [(a + 1.2, 0.0)])
                ring(F, a - 1.2, a + 1.2, 1.9, 0.25, 0, 0.1, 'tufo_l', None, 0.6, 5)
            feritoia(F, a, 5.2, 0.32, 1.3)
        F.rect(-0.05, H - 0.35, F.w + 0.05, H - 0.15, 0, 0.12, 'tufo_l')
    # portico interno
    for O, u, L in (((t, t, 0), (1, 0, 0), W - 2 * t), ((W - t, D - t, 0), (-1, 0, 0), W - 2 * t)):
        F = Fac(K, O, u, L, H, 'tufo', r); F.n = -F.n
        n = max(2, int(L / 3.6))
        arcade(F, 0.0, L, 0.0, 4.4, n, 0.55, 0.3, 0.22, 0.72, 'tufo', 'tufo_l', None, [None])
    for (x0, y0, x1, y1, ax) in ((0, 0, W, t, 'X'), (0, D - t, W, D, 'X')):
        E.tetto_capanna(K, x0, y0, x1, y1, H, 2.2, 0.45, 0.14, 'coppi', True, True, 'tufo')
    for (x0, y0, x1, y1) in ((0, t, t, D - t), (W - t, t, W, D - t)):
        terrazza(K, x0, y0, x1, y1, H, 'tufo', 0.6)
    K.box(t, t, -0.02, W - t, D - t, 0.06, 'selciato')
    for k in range(r.randint(4, 9)):
        x = r.uniform(t + 1, W - t - 1); y = r.uniform(t + 1, D - t - 1)
        K.cyl((x, y), 0.4, 0.4, 0.06, 1.1, 'botte', 10)
    return K.to_object(coll)


def giardino_recintato(seed, coll=None, name=None, size=None):
    """giardino regio recintato (genoardo): muro con merli a gradoni, portale, padiglione cupolato su vasca, canalette a croce"""
    r = random.Random(seed)
    K = Kit(name or 'giardino_rec_%d' % seed)
    S = size or r.uniform(70, 100)
    H = 4.2; t = 0.9
    for (x0, y0, x1, y1) in ((0, 0, S, t), (0, S - t, S, S), (0, t, t, S - t), (S - t, t, S, S - t)):
        K.box(x0, y0, 0, x1, y1, H, 'tufo')
    for F in faces_of(K, 0, 0, S, S, H, 'tufo', r):
        merli_gradoni(F, 0.0, F.w, H, 0.7, 0.45, 0.6, -0.9, 0.0, 'tufo')
        F.rect(-0.02, H - 0.25, F.w + 0.02, H - 0.05, 0, 0.08, 'tufo_l')
    F = Fac(K, (0, 0, 0), (1, 0, 0), S, H, 'tufo', r)
    K.box(S / 2 - 3.5, -1.0, 0, S / 2 + 3.5, 1.6, 6.5, 'tufo')
    G = Fac(K, (S / 2 - 3.5, -1.0, 0), (1, 0, 0), 7.0, 6.5, 'tufo', r)
    G.dark([(1.9, 0.0)] + ogive(1.9, 5.1, 3.0) + [(5.1, 0.0)])
    ring(G, 1.9, 5.1, 3.0, 0.4, 0, 0.14, 'tufo_l', 'lava')
    cufica(G, 0.3, 6.7, 5.2, 0.7, 0.1)
    # canalette a croce e vasca centrale con padiglione
    c = S / 2
    for (x0, y0, x1, y1) in ((t, c - 0.6, S - t, c + 0.6), (c - 0.6, t, c + 0.6, S - t)):
        K.box(x0, y0, -0.05, x1, y1, 0.22, 'tufo_l')
        K.box(x0 + (0.3 if x1 - x0 < 2 else 0), y0 + (0.3 if y1 - y0 < 2 else 0), 0.0, x1 - (0.3 if x1 - x0 < 2 else 0), y1 - (0.3 if y1 - y0 < 2 else 0), 0.24, 'vasca')
    K.box(c - 9, c - 9, -0.2, c + 9, c + 9, 0.35, 'tufo_l')
    K.box(c - 8.3, c - 8.3, -0.2, c + 8.3, c + 8.3, 0.38, 'vasca')
    K.box(c - 3.6, c - 3.6, 0.0, c + 3.6, c + 3.6, 0.6, 'tufo_l')
    K.box(c - 3.0, c - 3.0, 0.6, c + 3.0, c + 3.0, 5.4, 'tufo')
    for G in faces_of(K, c - 3.0, c - 3.0, c + 3.0, c + 3.0, 5.4, 'tufo', r):
        G.rect(1.4, 0.6, 4.6, 3.8, -0.3, 0.02, 'vano')
        blind_arch(G, 1.3, 4.7, 0.6, 3.9 - ogive_h(3.4), 5.0, 0.25, 0.22, 0.75, 'tufo', 'tufo_l', 'lava', None, 1.3, 1.3)
        cufica(G, 0.0, 6.0, 5.0, 0.4, 0.08)
    cupola(K, c, c, 5.4, 2.3, 'calce', 0.5, 'tufo', 4, 0.12, seg=24)
    K.box(t, t, -0.05, S - t, S - t, 0.08, 'giardino')
    ob = K.to_object(coll)
    ob['lato'] = S
    return ob


def casa_corte(seed, detail=True, coll=None, name=None):
    """casa a corte: quattro corpi a terrazza attorno a un cortile (le palme e gli agrumi del cortile sono istanze a parte),
    scala esterna nel cortile, loggetta, porta ogivale sulla via"""
    r = random.Random(seed)
    K = Kit(name or 'casa_corte_%d' % seed)
    S = r.uniform(18, 24); t = r.uniform(5.5, 7.0)
    m = r.choice(['int_pa', 'int_pa2', 'int_pa5', 'int_pa6', 'int_pa7', 'tufo', 'tufo_s'])
    hs = [r.choice([6.8, 10.2]) for _ in range(4)]
    wings = ((0, 0, S, t), (S - t, t, S, S - t), (0, S - t, S, S), (0, t, t, S - t))
    for (x0, y0, x1, y1), h in zip(wings, hs):
        K.box(x0, y0, 0, x1, y1, h, m)
        terrazza(K, x0, y0, x1, y1, h, m, 0.7, 0.25)
        for i, F in enumerate(faces_of(K, x0, y0, x1, y1, h, m, r)):
            if F.w < 3:
                continue
            for f in range(1, int(h / 3.4)):
                for k in range(max(1, int(F.w / 4.5))):
                    a = (k + 0.5) * F.w / max(1, int(F.w / 4.5))
                    if detail:
                        win_ogiva(F, a, f * 3.4 + 0.9, 0.6, 1.2, 'tufo_l')
                    else:
                        feritoia(F, a, f * 3.4 + 0.9, 0.5, 1.1)
    F = Fac(K, (0, 0, 0), (1, 0, 0), S, hs[0], m, r)
    F.dark([(S / 2 - 1.1, 0.0)] + ogive(S / 2 - 1.1, S / 2 + 1.1, 2.4) + [(S / 2 + 1.1, 0.0)], 0.03)
    ring(F, S / 2 - 1.1, S / 2 + 1.1, 2.4, 0.32, 0, 0.12, 'tufo_l', 'lava' if r.random() < 0.5 else None)
    K.box(S / 2 - 1.1, -0.02, 0.0, S / 2 + 1.1, t + 0.02, 0.02, 'selciato')
    K.box(t, t, -0.02, S - t, S - t, 0.07, 'selciato' if r.random() < 0.5 else 'terra_orto')
    if detail:
        # scala esterna nel cortile e loggetta ad archi sul lato nord
        G = Fac(K, (t, S - t, 0), (1, 0, 0), S - 2 * t, hs[2], m, r); G.n = -G.n
        for sidx in range(12):
            G.rect(0.6 + sidx * 0.3, 0, 0.9 + sidx * 0.3, (sidx + 1) * 0.28, 0.0, 1.0, 'tufo_s')
        n = max(2, int((S - 2 * t) / 2.4))
        for k in range(n):
            a = (k + 0.5) * (S - 2 * t) / n
            G.dark([(a - 0.8, 3.6)] + ogive(a - 0.8, a + 0.8, 5.6) + [(a + 0.8, 3.6)], 0.03)
            ring(G, a - 0.8, a + 0.8, 5.6, 0.18, 0, 0.08, 'tufo_l')
        # gafio sulla via
        ga = S * r.uniform(0.25, 0.75)
        F.rect(ga - 0.9, 3.6, ga + 0.9, 5.4, 0.0, 0.7, 'legno_v')
        F.rect(ga - 1.0, 3.45, ga + 1.0, 3.6, 0.0, 0.8, 'legno')
    ob = K.to_object(coll)
    ob['corte'] = (S / 2, S / 2)
    return ob


# ================================================================== mercato della Bucceria (Vucciria)
def banco_mercato(seed, kind, coll=None, name=None):
    """banco di mercato: tavolato su cavalletti, pali, tenda a righe inclinata, merce (carne appesa, pesce, verdura, agrumi, ceste)"""
    r = random.Random(seed)
    K = Kit(name or 'banco_%s_%d' % (kind, seed))
    W, D = r.uniform(2.6, 3.4), r.uniform(1.2, 1.6)
    for x in (0.15, W - 0.15):
        for y in (0.15, D - 0.15):
            K.box(x - 0.05, y - 0.05, 0, x + 0.05, y + 0.05, 0.85, 'legno')
    K.box(0, 0, 0.85, W, D, 0.92, 'legno_v')
    for (x, y) in ((0.05, -0.5), (W - 0.05, -0.5), (0.05, D + 0.3), (W - 0.05, D + 0.3)):
        K.box(x - 0.05, y - 0.05, 0, x + 0.05, y + 0.05, 2.6 if y < 0 else 2.2, 'legno')
    tm = r.choice(['tenda', 'tenda_r', 'tela_n', 'tenda'])
    K.prism([(-0.6, 2.62), (D + 0.45, 2.22), (D + 0.45, 2.17), (-0.6, 2.57)], lambda p, q, e: Vector((e, p, q)), -0.15, W + 0.15, tm)
    if kind == 'carne':
        K.box(0.0, -0.45, 2.1, W, -0.4, 2.15, 'ferro')
        for i in range(int(W / 0.45)):
            x = 0.25 + i * 0.45
            h = r.uniform(0.5, 0.9)
            K.box(x - 0.13, -0.5, 2.1 - h, x + 0.13, -0.32, 2.08, 'carne')
            K.box(x - 0.1, -0.52, 2.1 - h * 0.45, x + 0.1, -0.3, 2.1 - h * 0.25, 'grasso')
        for i in range(5):
            x = r.uniform(0.3, W - 0.3)
            K.box(x - 0.2, 0.3, 0.92, x + 0.2, 0.9, 1.05, r.choice(['carne', 'carne', 'grasso']))
    elif kind == 'pesce':
        for i in range(26):
            x = r.uniform(0.2, W - 0.2); y = r.uniform(0.2, D - 0.2); a = r.uniform(0, 3.14)
            L = r.uniform(0.25, 0.45)
            K.prism([(-L / 2, 0), (0, 0.06), (L / 2, 0), (0, -0.06)], lambda p, q, e, x=x, y=y, a=a: Vector((x + p * math.cos(a) - q * math.sin(a), y + p * math.sin(a) + q * math.cos(a), e)), 0.92, 0.97, 'pesce')
        x = W * 0.5
        K.prism([(-0.75, 0), (0, 0.22), (0.75, 0), (0, -0.22)], lambda p, q, e: Vector((x + p, D * 0.5 + q, e)), 0.92, 1.18, 'tonno')
    else:
        for i in range(int(W / 0.55)):
            x = 0.3 + i * 0.55
            K.cyl((x, D * 0.5), 0.24, 0.27, 0.92, 1.18, 'botte', 10)
            col = r.choice(['arancia', 'limone', 'verdura', 'verdura'])
            K.cyl((x, D * 0.5), 0.22, 0.17, 1.12, 1.26, col, 10)
    for i in range(r.randint(2, 4)):
        x = r.uniform(-0.6, W + 0.4)
        K.cyl((x, D + 0.6), 0.25, 0.28, 0.0, 0.45, 'botte', 10)
    return K.to_object(coll)


def loggia_mercanti(seed, coll=None, name=None):
    """loggia dei mercanti forestieri (genovesi, pisani, catalani) sul mercato: portico a tre archi acuti, piano superiore, coppi"""
    r = random.Random(seed)
    K = Kit(name or 'loggia_%d' % seed)
    W, D, H = 16.0, 7.0, 10.5
    K.box(0, 3.5, 0, W, D, H, 'tufo')
    K.box(0, 0, 5.2, W, 3.5, H, 'tufo')
    F = Fac(K, (0, 0, 0), (1, 0, 0), W, H, 'tufo', r)
    for k in range(4):
        x = k * W / 3
        x0 = max(0.0, x - 0.45); x1 = min(W, x + 0.45)
        K.box(x0, 0.0, 0, x1, 0.9, 5.2, 'tufo_l')
    for k in range(3):
        a0 = k * W / 3 + 0.45; a1 = (k + 1) * W / 3 - 0.45
        bs = 5.2 - 0.3 - ogive_h(a1 - a0)
        F.poly([(a0, bs)] + ogive(a0, a1, bs) + [(a1, bs), (a1, 5.2), (a0, 5.2)], 0.0, 0.9, 'tufo')
        ring(F, a0, a1, bs, 0.3, -0.06, 0.04, 'tufo_l', 'lava')
        bifora(F, (a0 + a1) / 2, 6.6, 2.4, 2.9, 'tufo_l', 'lava')
    F.rect(-0.05, 5.2, W + 0.05, 5.45, -0.1, 0.12, 'tufo_l')
    cufica(F, 0.3, W - 0.3, 9.2, 0.6, 0.1)
    E.tetto_capanna(K, 0, 0, W, D, H, 2.3, 0.5, 0.15, 'coppi', True, True, 'tufo')
    K.box(0, 0, -0.02, W, 3.5, 0.06, 'selciato')
    F.stemma(W / 2, 4.3, 0.7, 'croce', 'tufo_l') if False else None
    return K.to_object(coll)


def figura(seed, coll=None, name=None):
    """figura del mercato (1,62-1,80 m). Uomo: tunica al ginocchio cinturata, calze scure, scarpe, cappuccio o cuffia.
    Donna: gonnella lunga, sopravveste o grembiule, velo bianco. Colori di colori-fazioni.md (gente comune: verde, guado,
    bruno, bigio, robbia, lino non tinto). Alcuni portano una cesta o una brocca."""
    r = random.Random(seed)
    K = Kit(name or 'figura_%d' % seed)
    bm = K.bm
    donna = r.random() < 0.4
    H = r.uniform(1.58, 1.70) if donna else r.uniform(1.66, 1.80)
    k = H / 1.72
    veste = r.choice(['v_verde', 'v_azzurro', 'v_bruno', 'v_bigio', 'v_rosso', 'v_bruno', 'v_bigio', 'v_bianco'])
    calze = r.choice(['v_bruno', 'v_bigio', 'v_rosso', 'v_verde'])
    z = lambda v: v * k
    if donna:
        revolve(K, 0, 0, [(0.30, z(0.0)), (0.28, z(0.35)), (0.22, z(0.85)), (0.16, z(1.02)), (0.19, z(1.25)), (0.21, z(1.38)), (0.10, z(1.47)), (0.0, z(1.48))], veste, 12, True)
        if r.random() < 0.6:
            revolve(K, 0, 0.02, [(0.235, z(0.55)), (0.22, z(0.9)), (0.0, z(0.92))], r.choice(['v_bianco', 'v_bigio']), 10, True)
    else:
        revolve(K, 0, 0, [(0.25, z(0.50)), (0.22, z(0.75)), (0.17, z(1.0)), (0.20, z(1.25)), (0.22, z(1.38)), (0.10, z(1.47)), (0.0, z(1.48))], veste, 12, True)
        K.cyl((0, 0), 0.175, 0.175, z(0.98), z(1.03), 'cuoio' if False else 'legno', 12)        # cintura
        for sx in (-0.085, 0.085):
            K.cyl((sx, 0), 0.055, 0.065, z(0.06), z(0.55), calze, 8)
            K.box(sx - 0.05, -0.12, 0, sx + 0.05, 0.05, z(0.07), 'legno')                   # scarpe
    for sx in (-1, 1):                                                                       # braccia con maniche
        p0 = Vector((sx * 0.22, 0, z(1.36))); p1 = Vector((sx * 0.25, -0.06, z(1.05))); p2 = Vector((sx * 0.2, -0.16, z(0.88)))
        for (pa, pb, ra) in ((p0, p1, 0.06), (p1, p2, 0.05)):
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=ra, radius2=ra * 0.85, depth=(pb - pa).length)
            q = (pb - pa).to_track_quat('Z', 'Y'); mi = K.mi(veste)
            for v in res['verts']:
                v.co = (pa + pb) / 2 + q @ v.co
                for f in v.link_faces:
                    f.material_index = mi; f.smooth = True
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.045); mp = K.mi('pelle')
        for v in res['verts']:
            v.co = p2 + Vector((0, -0.02, -0.05)) + v.co
            for f in v.link_faces:
                f.material_index = mp
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.105)
    mp = K.mi('pelle')
    hz = z(1.60)
    for v in res['verts']:
        v.co = Vector((v.co.x * 0.92, v.co.y, v.co.z * 1.18 + hz))
        for f in v.link_faces:
            f.material_index = mp; f.smooth = True
    K.cyl((0, 0), 0.05, 0.05, z(1.46), z(1.52), 'pelle', 8)
    if donna:
        revolve(K, 0, 0.01, [(0.2, z(1.40)), (0.15, z(1.52)), (0.125, z(1.66)), (0.07, z(1.74)), (0.0, z(1.755))], r.choice(['v_bianco', 'v_bianco', 'v_bigio']), 12, True)
    else:
        c = r.random()
        if c < 0.45:          # cappuccio con mantellina
            revolve(K, 0, 0.01, [(0.26, z(1.34)), (0.2, z(1.46)), (0.13, z(1.58)), (0.12, z(1.68)), (0.06, z(1.75)), (0.0, z(1.76))], r.choice([veste, 'v_bruno', 'v_rosso', 'v_verde']), 12, True)
        elif c < 0.75:        # cuffia di lino
            revolve(K, 0, 0.0, [(0.118, z(1.6)), (0.112, z(1.68)), (0.0, z(1.725))], 'v_bianco', 10, True)
    t = r.random()
    if t < 0.18:
        K.cyl((0.0, -0.02), 0.2, 0.24, z(1.74), z(1.86), 'botte', 10)            # cesta sul capo
    elif t < 0.36:
        K.cyl((0.3, -0.1), 0.17, 0.2, z(0.72), z(0.98), 'botte', 10)              # cesta al braccio
    elif t < 0.45:
        K.cyl((-0.28, -0.12), 0.07, 0.11, z(0.8), z(1.05), 'mattone_pa', 8)       # brocca
    return K.to_object(coll)
