# -*- coding: utf-8 -*-
"""
Luce e materiali più realistici per le scene di Duecento (10/12/2026, dopo l'approvazione della versione 19).
Giovanni ha chiesto materiali e giochi di luce e ombra che aumentino la percezione realistica, in tutte le scene Blender,
lasciando invariati percorsi della camera, tempi, colori del cielo e montaggio. Niente intelligenza artificiale.

Il modulo si attiva con PR_LUCE=1, oppure con il file luce_attiva.txt accanto al modulo, e si chiama subito prima della resa: migliora(sc, log).
- luce rimbalzata (illuminazione globale a orizzonte e tracciamento in spazio schermo di Eevee): le ombre ricevono la luce
  riflessa dai muri e dal terreno e non sono più piatte;
- ombre del sole morbide e con penombra reale (angolo apparente del disco, ombre a più raggi), più campioni per pulirle;
- occlusione di contatto nei materiali: angoli, fughe, sottotetti e piedi a terra si scuriscono come nella realtà;
- rilievo e ruvidità variabili sulle superfici senza trama di rilievo: pietra, intonaco, legno e terra non sono più lisci.
Ogni impostazione si regola con variabili PR_LUCE_*; ciò che Blender non accetta viene saltato e scritto nel registro.
"""
import math, os
import bpy


def _env(k, d):
    return float(os.environ.get(k, d))


def _imposta(obj, k, v, log, fatti):
    try:
        setattr(obj, k, v); fatti.append(k)
    except Exception as e:
        log('luce: impostazione %s saltata (%s)' % (k, str(e)[:60]))


def motore(sc, log):
    ee = sc.eevee; fatti = []
    _imposta(ee, 'taa_render_samples', max(ee.taa_render_samples, int(_env('PR_LUCE_SAMPLES', '24'))), log, fatti)
    # luce rimbalzata e riflessi tracciati
    _imposta(ee, 'use_raytracing', os.environ.get('PR_LUCE_RT', '1') == '1', log, fatti)
    _imposta(ee, 'ray_tracing_method', 'SCREEN', log, fatti)
    rto = getattr(ee, 'ray_tracing_options', None)
    if rto is not None:
        _imposta(rto, 'resolution_scale', os.environ.get('PR_LUCE_RT_SCALA', '2'), log, fatti)
        _imposta(rto, 'trace_max_roughness', _env('PR_LUCE_RT_RUV', '0.6'), log, fatti)
        _imposta(rto, 'use_denoise', True, log, fatti)
        _imposta(rto, 'screen_trace_quality', _env('PR_LUCE_RT_QUAL', '0.5'), log, fatti)
        _imposta(rto, 'screen_trace_thickness', _env('PR_LUCE_RT_SPESS', '0.5'), log, fatti)
    _imposta(ee, 'use_fast_gi', True, log, fatti)
    _imposta(ee, 'fast_gi_method', 'GLOBAL_ILLUMINATION', log, fatti)
    _imposta(ee, 'fast_gi_resolution', os.environ.get('PR_LUCE_GI_SCALA', '2'), log, fatti)
    _imposta(ee, 'fast_gi_step_count', int(_env('PR_LUCE_GI_PASSI', '8')), log, fatti)
    _imposta(ee, 'fast_gi_ray_count', int(_env('PR_LUCE_GI_RAGGI', '2')), log, fatti)
    _imposta(ee, 'fast_gi_distance', _env('PR_LUCE_GI_DIST', '6.0'), log, fatti)
    _imposta(ee, 'fast_gi_thickness_near', _env('PR_LUCE_GI_SPN', '0.25'), log, fatti)
    _imposta(ee, 'fast_gi_thickness_far', _env('PR_LUCE_GI_SPF', '0.785'), log, fatti)
    # ombre più precise e penombre morbide
    _imposta(ee, 'use_shadows', True, log, fatti)
    _imposta(ee, 'shadow_ray_count', int(_env('PR_LUCE_OMBRE_RAGGI', '3')), log, fatti)
    _imposta(ee, 'shadow_step_count', int(_env('PR_LUCE_OMBRE_PASSI', '12')), log, fatti)
    _imposta(ee, 'shadow_resolution_scale', _env('PR_LUCE_OMBRE_RIS', '1.0'), log, fatti)
    esp = _env('PR_LUCE_ESP', '0')
    if esp:
        sc.view_settings.exposure = sc.view_settings.exposure + esp; fatti.append('esposizione %+.2f' % esp)
    log('luce: motore %s' % ', '.join(fatti))


def luci(sc, log):
    ang = math.radians(_env('PR_LUCE_SOLE_ANG', '1.5'))
    n = 0
    for ob in sc.objects:
        if ob.type != 'LIGHT' or ob.hide_render:
            continue
        L = ob.data; f = []
        if L.type == 'SUN':
            _imposta(L, 'angle', max(getattr(L, 'angle', 0.0), ang), log, f)
        elif L.type in ('POINT', 'SPOT'):
            _imposta(L, 'shadow_soft_size', max(getattr(L, 'shadow_soft_size', 0.0), _env('PR_LUCE_PUNTO_R', '0.25')), log, f)
        _imposta(L, 'use_shadow', True, log, f)
        _imposta(L, 'use_shadow_jitter', True, log, f)
        _imposta(L, 'shadow_jitter_overblur', _env('PR_LUCE_JITTER', '10'), log, f)
        _imposta(L, 'shadow_filter_radius', _env('PR_LUCE_FILTRO', '1.5'), log, f)
        n += 1
    w = sc.world; f = []
    if w is not None:
        # la parte più luminosa del cielo proietta ombre morbide anche dove il sole non arriva
        _imposta(w, 'use_sun_shadow', True, log, f)
        _imposta(w, 'use_sun_shadow_jitter', True, log, f)
    log('luce: %d luci con ombre morbide (sole %.1f gradi); mondo %s' % (n, math.degrees(ang), ', '.join(f) or '-'))


def _bsdf_principale(m):
    if not m.use_nodes or m.node_tree is None:
        return None
    out = next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) \
        or next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None or not out.inputs['Surface'].links:
        return None
    n = out.inputs['Surface'].links[0].from_node
    return n if n.type == 'BSDF_PRINCIPLED' else None


def _salta(m, p):
    nome = m.name.lower()
    if any(k in nome for k in ('cielo', 'sky', 'acqua', 'water', 'mare', 'vetro', 'glass', 'volume', 'aria', 'polvere',
                               'occhi', 'eye', 'pelle', 'skin', 'capelli', 'hair', 'nuvol', 'scuro', 'vano', 'fondo')):
        return True
    try:
        if p.inputs['Transmission Weight'].default_value > 0.3 or p.inputs['Alpha'].is_linked or p.inputs['Alpha'].default_value < 0.99:
            return True
        if p.inputs['Emission Strength'].default_value > 0.5 and any(c > 0.05 for c in p.inputs['Emission Color'].default_value[:3]):
            return True
    except Exception:
        pass
    return False


def materiali(log):
    ao_dist = _env('PR_LUCE_AO_DIST', '0.6'); ao_forza = _env('PR_LUCE_AO', '0.0')   # 10/12 sera: spenta, scuriva le immagini e rallentava molto la resa; l'occlusione resta quella dell'illuminazione globale
    bump = _env('PR_LUCE_RILIEVO', '0.12'); ruv = _env('PR_LUCE_RUV', '0.18'); scala = _env('PR_LUCE_SCALA', '6.0')
    fatti = saltati = 0
    for m in bpy.data.materials:
        if m.get('luce_fatta'):
            continue
        p = _bsdf_principale(m)
        if p is None or _salta(m, p):
            saltati += 1; continue
        N, L = m.node_tree.nodes, m.node_tree.links
        x, y = p.location.x - 500, p.location.y
        # occlusione di contatto moltiplicata sul colore: scurisce angoli, fughe e zone di contatto
        bc = p.inputs['Base Color']
        if ao_forza <= 0:
            bc = None
        if bc is not None:
          ao = N.new('ShaderNodeAmbientOcclusion'); ao.location = (x - 300, y + 200); ao.inputs['Distance'].default_value = ao_dist
          try:
              ao.samples = 8; ao.only_local = False
          except Exception:
              pass
          mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (x, y + 200)
          mx.inputs['Factor'].default_value = ao_forza
          if bc.is_linked:
              L.new(bc.links[0].from_socket, mx.inputs['A'])
          else:
              mx.inputs['A'].default_value = bc.default_value
          L.new(ao.outputs['AO'], mx.inputs['B'])
          L.new(mx.outputs['Result'], bc)
        # ruvidità variabile e rilievo fine, solo se il materiale non ha già una trama di rilievo
        tc = N.new('ShaderNodeTexCoord'); tc.location = (x - 900, y - 200)
        nz = N.new('ShaderNodeTexNoise'); nz.location = (x - 700, y - 200)
        nz.inputs['Scale'].default_value = scala; nz.inputs['Detail'].default_value = 4.0; nz.inputs['Roughness'].default_value = 0.6
        L.new(tc.outputs['Object'], nz.inputs['Vector'])
        r = p.inputs['Roughness']
        if not r.is_linked:
            mr = N.new('ShaderNodeMapRange'); mr.location = (x - 300, y - 150)
            base = r.default_value
            mr.inputs['To Min'].default_value = max(0.0, base - ruv); mr.inputs['To Max'].default_value = min(1.0, base + ruv * 0.5)
            L.new(nz.outputs['Fac'], mr.inputs['Value']); L.new(mr.outputs['Result'], r)
        nr = p.inputs['Normal']
        if not nr.is_linked and bump > 0:
            bp = N.new('ShaderNodeBump'); bp.location = (x - 300, y - 400)
            bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.02
            L.new(nz.outputs['Fac'], bp.inputs['Height']); L.new(bp.outputs['Normal'], nr)
        m['luce_fatta'] = 1
        fatti += 1
    log('luce: materiali migliorati %d, lasciati com erano %d (AO %.2f m forza %.2f, rilievo %.2f)' % (fatti, saltati, ao_dist, ao_forza, bump))


def migliora(sc, log):
    fa = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'luce_attiva.txt')
    if os.path.exists(fa):   # il file può contenere righe CHIAVE=VALORE, usate come variabili PR_LUCE_*
        for riga in open(fa, encoding='utf-8'):
            if '=' in riga and riga.strip().startswith('PR_'):
                k, v = riga.strip().split('=', 1); os.environ.setdefault(k, v)
    attiva = os.environ.get('PR_LUCE') == '1' or os.path.exists(fa)
    if not attiva:
        return False
    motore(sc, log)
    luci(sc, log)
    if os.environ.get('PR_LUCE_MAT', '1') == '1':
        materiali(log)
    return True
