# -*- coding: utf-8 -*-
"""
SFILATA: tavola di prova del vestiario (Firenze guelfa, 1250-1300), dieci figure viste di fronte e di profilo.
  blender -b -t 4 -P sfilata.py -- --out <cartella ASSOLUTA> [--solo contadino,frate] [--pct 100] [--campioni 32]
Ogni figura: CorpoNudo (MakeHuman CC0) + capi della libreria capi.py, costruiti nella posa di vestizione e skinnati.
Uscite: <out>/<ruolo>_fronte.png, <ruolo>_profilo.png (sfondo trasparente) e <out>/capi.txt (capi usati, tempi).
"""
import sys, os, math, time, random, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix, Euler
import capi as K
from capi import stoffa, cuoio, maglia, ferro, trapunta, lin

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(k, d=None):
    return argv[argv.index(k) + 1] if k in argv else d


CAPI = {}        # ruolo -> elenco dei capi (per la consegna)
# COLORE DEL GIOCATORE (decisione di Giovanni): la casacca intera (unico modello per comune) è nel colore del
# giocatore; le calze in un colore che spezza. Prova per Firenze: casacca rosso robbia, calze verde scuro.
GIOCO = {'casacca': arg('--casacca', '#a8322a'), 'calze': arg('--calze', '#2f4a2c')}
SUFF = arg('--suffisso', '')


def casacca(trama='lana'):
    return stoffa(GIOCO['casacca'], trama)


def nuova(nome, sesso='male', eta='young', muscoli=0.55, peso=0.5, pelle='chiara', capelli='castano_scuro',
          iride='castano_scuro', barba=False, calze='GIOCO', calze_trama='lana', seme=1, gambe_mat=None, piedi_calze=False,
          senza_capelli=False):
    rr = random.Random(seme)
    if calze == 'GIOCO':
        calze = GIOCO['calze']
    base = K.lin(K.PELLE[pelle])
    k = 1.0 + rr.uniform(-0.05, 0.05)
    tone = tuple(min(1.0, c * k) for c in base)
    spec = {'skin': tone, 'capelli': K.lin(K.CAPELLI[capelli]), 'iride': K.lin(K.IRIDI[iride]), 'barba': barba,
            'calze_mat': stoffa(calze, calze_trama) if calze else None, 'gambe_mat': gambe_mat, 'piedi_calze': piedi_calze,
            'tunic': (0.5, 0.5, 0.5), 'seme': seme, '_tipo': nome, 'senza_capelli': senza_capelli}
    before = set(bpy.data.objects.keys())
    fig = K.CorpoNudo(spec, None, gender=sesso, age=eta, muscle=muscoli, weight=peso)
    coll = bpy.data.collections.new(nome)
    bpy.context.scene.collection.children.link(coll)
    for o in bpy.data.objects:
        if o.name not in before:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
    fig.coll = coll
    fig.nome = nome
    K.prepara(fig)
    CAPI[nome] = ['corpo MakeHuman (%s, %s), pelle %s, capelli %s, iridi %s%s' % (
        'donna' if sesso == 'female' else 'uomo', 'maturo' if eta == 'old' else 'giovane', pelle, capelli.replace('_', ' '),
        iride.replace('_', ' '), ', barba corta' if barba else '')]
    return fig


def nota(fig, s):
    CAPI[fig.nome].append(s)


def partito(c):
    """sopravveste partita: metà destra di chi indossa (+X: la figura guarda +Y) rossa S, metà sinistra bianca P
    (colori-fazioni § 2, § 4)"""
    return 1 if c.x > 0 else 0


# ============================================================================ le dieci figure
def contadino():
    fig = nuova('contadino', pelle='abbronzata', capelli='castano_scuro', iride='castano', barba=True, 
                seme=11, muscoli=0.62, peso=0.45)
    K.posa_vestizione(fig, presa=('r',))
    tun = casacca('lana_grossa')
    lino = stoffa('lino', 'lino')
    m = fig.m
    b = K.guscio(fig, ['pelvis', 'thigh_l', 'thigh_r'], 0.006, [((0, 0, m['vita_z'] + 0.005), (0, 0, 1)), ((0, 0, m['ginocchio_z'] - 0.005), (0, 0, -1))])
    K.oggetto(fig, 'brache', b, [lino], 'vicini', solido=0.003)
    K.collo_camicia(fig, lino)
    K.busto(fig, 'gonnella_busto', tun, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'gonnella', tun, 'ginocchio', margine=0.014, svasatura=0.04, pieghe=10, ampiezza=0.016, rimbocco=0.075)
    K.rimbocco_cintura(fig, 'gonnella_sacco', tun, sopra=0.011)
    K.cintura(fig, 'cintura', cuoio('cuoio'), 0.020, alto=0.008)
    K.cappello_paglia(fig)
    K.calzari(fig, cuoio('cuoio_bruno'))
    K.zappa(fig, 'r')
    for s in ('camicia di lino (V01, al collo), brache di lino al ginocchio (V03), calze di lana bruna (V04)',
              'gonnella di bigello bruno al ginocchio, RIMBOCCATA davanti nella cintura (V06), sacco sopra la cintura',
              'cintura di cuoio stretta, cappello di paglia a tesa larga (V19), scarpe basse di cuoio con suola cucita',
              'zappa (attrezzo)'):
        nota(fig, s)
    return fig


def contadina():
    fig = nuova('contadina', sesso='female', pelle='abbronzata', capelli='castano', iride='castano_scuro', 
                seme=12, muscoli=0.5, peso=0.5)
    K.posa_vestizione(fig)
    tun = casacca('lana_grossa')
    lino = stoffa('lino', 'lino')
    m = fig.m
    K.collo_camicia(fig, lino)
    K.busto(fig, 'gonnella_busto', tun, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'gonnella', tun, m['caviglia_z'] + 0.05, margine=0.017, svasatura=0.06, pieghe=10, ampiezza=0.014)
    K.rimbocco_cintura(fig, 'gonnella_sacco', tun, sopra=0.012)
    K.grembiule(fig, 'grembiule', stoffa('#d8cdb2', 'lino'), lungo='polpaccio', largo=0.62, margine=0.030)
    K.cintura(fig, 'cintura', stoffa('robbia_sbiadito', 'lana'), 0.024, alto=0.010)
    K.togli_capelli(fig)
    K.benda_soggolo(fig, stoffa('#ddd3bd', 'lino'))
    K.calzari(fig, cuoio('cuoio'))
    for s in ('camicia di lino (al collo), calze di lana',
              'gonnella lunga sopra la caviglia (V09, versione corta che segue le gambe), sacco in vita',
              'grembiule di lino legato in vita (V27), cintura di stoffa (striscia di lana robbia sbiadita)',
              'benda di lino attorno al capo con soggolo e velo corto sulla nuca (V23/V24)', 'scarpe basse di cuoio'):
        nota(fig, s)
    return fig


def maestro():
    fig = nuova('maestro', eta='old', pelle='abbronzata', capelli='brizzolato', iride='nocciola', barba=True, 
                seme=13, muscoli=0.6, peso=0.55)
    K.posa_vestizione(fig, presa=('r',))
    tun = casacca('lana')
    lino = stoffa('lino', 'lino')
    m = fig.m
    K.collo_camicia(fig, lino)
    K.busto(fig, 'gonnella_busto', tun, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'gonnella', tun, 'ginocchio', margine=0.014, svasatura=0.04, pieghe=10, ampiezza=0.016)
    K.rimbocco_cintura(fig, 'gonnella_sacco', tun, sopra=0.011)
    K.cintura(fig, 'cintura', cuoio('cuoio_bruno'), 0.020, alto=0.009)
    K.grembiule(fig, 'grembiule_cuoio', cuoio('cuoio'), dal_petto=True, lungo=m['ginocchio_z'] + 0.005, largo=0.66, margine=0.030,
                solido=0.004)
    K.togli_capelli(fig)
    K.cuffia_lino(fig, stoffa('bianco', 'lino'), laccio=False)
    K.calzari(fig, cuoio('cuoio_scuro'), alti=True)
    K.squadra(fig, 'r')
    for s in ('camicia di lino, calze di lana verde', 'gonnella di lana color reseda al ginocchio (V06), sacco sopra la cintura',
              'grembiule di cuoio dal petto al ginocchio (V27), cintura di cuoio', 'cuffia di lino legata sotto il mento (V18)',
              'scarpe alte di cuoio', 'squadra di ferro'):
        nota(fig, s)
    return fig


def mercante():
    fig = nuova('mercante', pelle='chiara', capelli='nero', iride='grigio_verde', seme=14, muscoli=0.5, peso=0.6)
    K.posa_vestizione(fig)
    gon = casacca('lana')
    m = fig.m
    K.collo_camicia(fig, stoffa('bianco', 'lino'))
    K.busto(fig, 'gonnella_busto', gon, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'gonnella', gon, (m['ginocchio_z'] + m['caviglia_z']) / 2, margine=0.013, svasatura=0.06, pieghe=10, ampiezza=0.014)
    K.cintura(fig, 'cintura', cuoio('cuoio_scuro'), 0.020, alto=0.008)
    K.togli_capelli(fig)
    K.cappuccio(fig, stoffa('guado', 'lana'), becchetto=0.21)
    K.calzari(fig, cuoio('cuoio_scuro'))
    for s in ('camicia di lino fine, calze di lana robbia',
              'gonnella di lana robbia a metà polpaccio, maniche strette (V08)',
              'cappuccio di guado con mantellina e becchetto lungo (V16)', 'cintura di cuoio, scarpe di cuoio scuro'):
        nota(fig, s)
    return fig


def signore():
    fig = nuova('signore', eta='old', pelle='chiara', capelli='castano', iride='azzurro_grigio', seme=15,
                muscoli=0.5, peso=0.62)
    K.posa_vestizione(fig)
    sca = casacca('lana')
    m = fig.m
    K.collo_camicia(fig, stoffa('bianco', 'lino'))
    K.busto(fig, 'gonnella_busto', sca, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'gonnella', sca, 'caviglia', margine=0.013, svasatura=0.11, pieghe=10, ampiezza=0.011)
    K.rimbocco_cintura(fig, 'gonnella_sacco', sca, sopra=0.012)
    K.cintura(fig, 'cintura', K.oro(), 0.021, alto=0.008)
    # mantello di morello a terra, aperto davanti, foderato di vaio (si vede all'apertura e all'orlo)
    zt = m['collo_z'] + 0.006
    ossa = K.TORSO + K.BRACCIA + ['hand_l', 'hand_r', 'neck_01'] + K.GAMBE
    neck = fig.VP[K.maschera(fig, ['neck_01'])]
    cen = (0.0, float(neck[:, 1].mean()) - 0.012)
    gap0, gap1 = math.radians(28), math.radians(62)
    bm, grid, th = K.drappo(fig, zt, 0.022, ossa, 0.016, 0.10, 11, 0.012, a0=math.pi / 2 + gap0, a1=math.pi / 2 - gap0 + K.TAU,
                            nseg=80, nring=24, centro=cen, dz=0.012, curva=1.25)
    n = len(grid) - 1
    mid = math.pi / 2 + math.pi
    for k, ring in enumerate(grid):
        t = k / n
        g = gap0 + (gap1 - gap0) * t ** 0.8
        span0 = math.pi - gap0
        span = math.pi - g
        for v in ring:
            a = math.atan2(v.co.y - cen[1], v.co.x - cen[0])
            rel = ((a - mid + math.pi) % K.TAU) - math.pi
            a2 = mid + rel * span / span0
            r = math.hypot(v.co.x - cen[0], v.co.y - cen[1])
            v.co.x = cen[0] + r * math.cos(a2); v.co.y = cen[1] + r * math.sin(a2)
    K.oggetto(fig, 'mantello', bm, [stoffa('morello', 'lana'), K.vaio()], 'vicini',
              ossa=K.TORSO + K.BRACCIA + ['neck_01', 'thigh_l', 'thigh_r'], solido=0.005, fodera=True)
    # fermaglio sul petto
    K.oggetto(fig, 'fermaglio', K.U.sphere(0.009, 1, 0.5, 1, (0.0, float(neck[:, 1].max()) + 0.022, zt - 0.03), 2), [K.oro()], 'spine_03')
    K.calzari(fig, cuoio('cuoio_rosso'))
    for s in ('camicia di lino fine, calze di scarlatto', 'gonnella di grosso scarlatto alla caviglia (V09), sacco sopra la cintura',
              'cintura di placche dorate', 'mantello di morello a terra, aperto davanti, foderato di vaio (V14), fermaglio d\'oro',
              'capo scoperto (zazzera), scarpe di cuoio rossiccio'):
        nota(fig, s)
    return fig


def frate():
    fig = nuova('frate', pelle='chiara', capelli='castano_scuro', iride='castano_scuro', calze=None, seme=16, muscoli=0.45, peso=0.4)
    K.posa_vestizione(fig)
    tun = stoffa('saio', 'lana_grossa')
    m = fig.m
    K.busto(fig, 'tonaca_busto', tun, 0.0045, 'polso', liscia=1)
    for s_ in ('l', 'r'):
        K.manica_larga(fig, s_, tun, r_spalla=0.034, r_bocca=0.050, fino='polso', cade=0.03)
    K.gonna(fig, 'tonaca', tun, m['caviglia_z'] + 0.020, margine=0.013, svasatura=0.09, pieghe=7, ampiezza=0.010)
    K.rimbocco_cintura(fig, 'tonaca_sacco', tun, sopra=0.012, gonfio=0.005)
    K.corda(fig, casacca('lana_grossa'), 0.024, capo=0.24)
    # cappuccio abbassato: mantellina alle spalle + punta del cappuccio stesa sul dorso
    K.mantellina(fig, 'cappuccio_mantellina', tun, z_basso=m['spalla_z'] - 0.075, margine=0.012)
    neck = fig.VP[K.maschera(fig, ['neck_01'])]
    cen = (0.0, float(neck[:, 1].mean()))
    zt = m['collo_z'] + 0.02
    zlo = m['spalla_z'] - 0.07
    def zb(a):
        rel = abs(math.degrees(a) - 270) / 60.0
        return zlo - 0.10 * max(0.0, 1 - rel) ** 1.3
    bm, grid, th = K.drappo(fig, zt, zb, ['neck_01', 'spine_03', 'spine_02', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r'],
                            0.022, 0.1, 0, 0.0, a0=math.radians(215), a1=math.radians(325), nseg=22, nring=10, centro=cen, dz=0.008)
    K.oggetto(fig, 'cappuccio_abbassato', bm, [tun], 'vicini', ossa=['neck_01', 'spine_03', 'spine_02', 'clavicle_l', 'clavicle_r'], solido=0.004)
    K.tonsura(fig)
    K.calzari(fig, cuoio('cuoio'), sandalo=True, suola=True)
    for s in ('tonaca di lana grossa non tinta grigio-bruna alla caviglia, maniche larghe (V29)',
              'cappuccio unito abbassato con mantellina (V17), sacco in vita',
              'corda di canapa con il capo pendente e tre nodi (V31)', 'tonsura; sandali di cuoio (semplificati)'):
        nota(fig, s)
    return fig


def vescovo():
    fig = nuova('vescovo', eta='old', pelle='chiara', capelli='brizzolato', iride='castano', calze_trama='seta',
                seme=17, muscoli=0.45, peso=0.6)
    K.posa_vestizione(fig, presa=('l',))
    m = fig.m
    lino = stoffa('#ebe5d6', 'lino')
    K.busto(fig, 'camice_busto', lino, 0.0045, 'polso', liscia=1)
    K.gonna(fig, 'camice', lino, m['caviglia_z'] + 0.006, margine=0.012, svasatura=0.08, pieghe=9, ampiezza=0.008)
    K.cintura(fig, 'cingolo', lino, 0.019, alto=0.006)
    # amitto: colletto di lino attorno al collo
    b = K.guscio(fig, ['neck_01', 'spine_03', 'clavicle_l', 'clavicle_r'], 0.010,
                 [((0, 0, m['collo_z'] + 0.02), (0, 0, 1)), ((0, 0, m['collo_z'] - 0.035), (0, 0, -1))])
    K.oggetto(fig, 'amitto', b, [lino], 'vicini', solido=0.004)
    # pianeta (casula) ampia a campana: al polso sui lati, a metà stinco davanti e dietro, gallone d'oro a Y
    rosso = stoffa('verde', 'seta')
    zf = (m['ginocchio_z'] + m['caviglia_z']) / 2 + 0.02
    zs = max(m['polso_l'][2], m['polso_r'][2]) + 0.012
    def zbot(a):
        return zs + (zf - zs) * abs(math.sin(a)) ** 1.6
    neck = fig.VP[K.maschera(fig, ['neck_01'])]
    cen = (0.0, float(neck[:, 1].mean()) - 0.004)
    ossa = K.TORSO + K.BRACCIA + ['neck_01'] + K.GAMBE_ALTE
    bm, grid, th = K.drappo(fig, m['collo_z'] + 0.004, zbot, ossa, 0.022, 0.08, 10, 0.009, nseg=200, nring=48, centro=cen, dz=0.012,
                            curva=1.2)
    zsh = m['spalla_z'] - 0.02
    zch = m['spine3_z'] - 0.07
    def orphrey(c):
        w = 0.016
        if c.z < zch:
            return 1 if abs(c.x) < w else 0
        if c.y > cen[1]:        # davanti: Y dalle spalle al petto
            for sx in (1, -1):
                a = Vector((sx * 0.085, 0, zsh)); b_ = Vector((0, 0, zch))
                p = Vector((c.x, 0, c.z))
                t = max(0.0, min(1.0, (p - a).dot(b_ - a) / (b_ - a).length_squared))
                if (a + (b_ - a) * t - p).length < w:
                    return 1
            return 0
        return 1 if abs(c.x) < w else 0
    K.oggetto(fig, 'pianeta', bm, [rosso, casacca('seta')], 'vicini', ossa=K.TORSO + K.BRACCIA + ['neck_01'], solido=0.004, facce=orphrey)
    K.mitra(fig)
    K.tonsura(fig)
    K.pastorale(fig, 'l')
    K.calzari(fig, stoffa('scarlatto', 'seta'))
    for s in ('camice di lino bianco alla caviglia (V32), cingolo, amitto attorno al collo',
              'pianeta (casula) rossa di seta ampia a campana, con gallone d\'oro a Y (V33); dalmatica e tunicella OMESSE',
              'mitra bassa con cuspidi davanti e dietro, titulus e circulus d\'oro, due infule (V35)',
              'pastorale con riccio dorato e nodo (mano sinistra); calze e calzari di seta rossa; tonsura'):
        nota(fig, s)
    return fig


def fante():
    fig = nuova('fante', pelle='chiara', capelli='castano_scuro', iride='castano_scuro', seme=18, muscoli=0.65, peso=0.5,
                senza_capelli=True)
    K.posa_vestizione(fig, presa=('r',))
    m = fig.m
    gam = trapunta('#cbbd98')
    K.busto(fig, 'gambeson_busto', gam, 0.006, 'polso')
    K.gonna(fig, 'gambeson_gonna', gam, m['ginocchio_z'] - 0.018, margine=0.012, svasatura=0.07, pieghe=0)
    K.busto(fig, 'panziera_busto', maglia(), 0.011, 'polso')
    K.gonna(fig, 'panziera_gonna', maglia(), (m['vita_z'] + m['ginocchio_z']) / 2 - 0.02, margine=0.020, svasatura=0.09, pieghe=0)
    P = S = casacca('lana')
    K.busto(fig, 'sopravveste_busto', P, 0.016, 'nessuna', mats_extra=[S], facce=partito, scollo=0.004)
    K.gonna(fig, 'sopravveste_gonna', P, m['ginocchio_z'] + 0.006, margine=0.030, svasatura=0.10, pieghe=7, ampiezza=0.008,
            spacco=(m['vita_z'] + m['ginocchio_z']) / 2 + 0.01, mats_extra=[S], facce=partito)
    K.cintura(fig, 'cintura', cuoio('cuoio_bruno'), 0.036, alto=0.010)
    K.cuffia_maglia(fig)
    K.cappello_ferro(fig, ferro('brunito'), sopra=0.022, tesa=0.040)
    K.scudo(fig, 'l')
    K.lancia(fig, 'r', 1.28)
    K.calzari(fig, cuoio('cuoio_bruno'), alti=True)
    for s in ('gambeson trapuntato di lino al ginocchio (V36)', 'panziera di maglia a metà coscia, maniche al polso (V37)',
              'cuffia di maglia con collare sulle spalle (V39)',
              'sopravveste PARTITA bianco/rosso al ginocchio, senza maniche, spaccata davanti e dietro (V43)',
              'cintura di cuoio, calze di lana robbia, scarpe alte', 'cappello di ferro brunito a tesa larga (V46)',
              'scudo triangolare col giglio rosso in campo bianco, orlo di cuoio (V52); lancia 2,6 m a ferro di foglia'):
        nota(fig, s)
    return fig


def balestriere():
    fig = nuova('balestriere', pelle='chiara', capelli='rosso', iride='castano',  seme=19, muscoli=0.6, peso=0.45)
    K.posa_vestizione(fig, presa=('r',))
    m = fig.m
    gam = trapunta('#c7b48c')
    K.busto(fig, 'gambeson_busto', gam, 0.007, 'polso')
    K.gonna(fig, 'gambeson_gonna', gam, (m['vita_z'] + m['ginocchio_z']) / 2 - 0.035, margine=0.013, svasatura=0.07, pieghe=0)
    P = S = casacca('lana')
    K.busto(fig, 'sopravveste_busto', P, 0.013, 'nessuna', mats_extra=[S], facce=partito, scollo=0.004)
    K.gonna(fig, 'sopravveste_gonna', P, (m['vita_z'] + m['ginocchio_z']) / 2 - 0.012, margine=0.024, svasatura=0.10, pieghe=7,
            ampiezza=0.007, spacco=m['vita_z'] - 0.05, mats_extra=[S], facce=partito)
    K.cintura(fig, 'cintura', cuoio('cuoio'), 0.030, alto=0.010)
    # gancio da cintura (crocco) sul davanti
    pv = fig.VP[K.maschera(fig, ['pelvis'])]
    S_ = K._Supporti(fig, ['pelvis', 'spine_01'], (0.0, float(pv[:, 1].mean())))
    yf = S_.c[1] + S_.h(m['vita_z'], K.np.array([math.pi / 2]))[0] + 0.034
    hook = [(0.0, yf, m['vita_z']), (0.0, yf + 0.006, m['vita_z'] - 0.02), (0.0, yf + 0.014, m['vita_z'] - 0.028), (0.0, yf + 0.018, m['vita_z'] - 0.018)]
    K.oggetto(fig, 'gancio', K.tubo(K.bmesh.new(), hook, 0.0028, 6), [ferro('brunito')], 'pelvis')
    K.turcasso(fig, 'r', margine=0.034)
    K.cervelliera(fig, ferro('lucido'), sopra=0.017)
    K.balestra(fig, 'r')
    K.calzari(fig, cuoio('cuoio_rosso'), alti=True)
    for s in ('gambeson trapuntato di fustagno a metà coscia (V36)',
              'sopravveste corta PARTITA bianco/rosso, senza maniche, spaccata (V43)',
              'cintura di cuoio con gancio da balestra (V58), turcasso di cuoio con verrettoni alla destra',
              'cervelliera di ferro lucido (V47)', 'balestra a staffa', 'calze di lana verde, scarpe alte di cuoio rossiccio'):
        nota(fig, s)
    return fig


def feditore():
    mail = maglia()
    fig = nuova('feditore', pelle='chiara', capelli='biondo_scuro', iride='nocciola', calze=None, seme=20, muscoli=0.7, peso=0.55,
                gambe_mat=mail, piedi_calze=True, senza_capelli=True)
    fig.body.data.materials[1] = mail       # calze di maglia (materiale sul corpo, V40), piede compreso
    K.posa_vestizione(fig, presa=())
    m = fig.m
    # usbergo al ginocchio con maniche lunghe e manopole (sopra un gambeson: spessore)
    K.busto(fig, 'usbergo_busto', mail, 0.013, 'polso')
    me = fig.body.data
    me.materials.append(mail)
    mi = len(me.materials) - 1
    hb = ('hand_', 'index', 'middle', 'ring', 'pinky', 'thumb')
    for pl in me.polygons:
        if all((fig.dominant[v] or '').startswith(hb) for v in pl.vertices):
            pl.material_index = mi
    K.gonna(fig, 'usbergo_gonna', mail, m['ginocchio_z'] - 0.012, margine=0.018, svasatura=0.07, pieghe=0,
            spacco=m['vita_z'] - 0.10)
    P = casacca('lana')
    K.busto(fig, 'sopravveste_busto', P, 0.020, 'nessuna', scollo=0.004)
    K.gonna(fig, 'sopravveste_gonna', P, (m['ginocchio_z'] + m['caviglia_z']) / 2 + 0.01, margine=0.030, svasatura=0.09, pieghe=8,
            ampiezza=0.009, spacco=m['vita_z'] - 0.07)
    K.cintura(fig, 'cinturone', cuoio('cuoio_scuro'), 0.038, alto=0.011, z=m['vita_z'] - 0.035)
    K.spada_fodero(fig, margine=0.040)
    K.cuffia_maglia(fig)
    K.elmo_secchio(fig, ferro('lucido'), sopra=0.024)
    K.scudo(fig, 'l', alto=0.38, largo=0.30)
    K.calzari(fig, cuoio('cuoio_scuro'))
    for s in ('usbergo di maglia al ginocchio, maniche lunghe con manopole, spaccato davanti e dietro (V38)',
              'calze di maglia, piede compreso (V40, materiale sul corpo); gambeson sotto la maglia (solo come spessore)',
              'cuffia di maglia (V39) sotto l\'elmo', 'sopravveste bianca a metà polpaccio, senza maniche, spaccata, giglio rosso sul petto (V44)',
              'cinturone basso con spada d\'arme nel fodero (V57)', 'elmo a secchio a cima piatta con fessure, costola e fori (V49)',
              'scudo triangolare col giglio (V52)'):
        nota(fig, s)
    return fig


RUOLI = [('contadino', 'Contadino', contadino), ('contadina', 'Contadina', contadina), ('maestro', 'Maestro muratore (comacino)', maestro),
         ('mercante', 'Mercante', mercante), ('signore', 'Signore, podestà', signore), ('frate', 'Frate minore', frate),
         ('vescovo', 'Vescovo', vescovo), ('fante', 'Fante comunale', fante), ('balestriere', 'Balestriere', balestriere),
         ('feditore', 'Feditore (cavaliere a piedi)', feditore)]


# ============================================================================ resa
def scena(campioni, pct):
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            sc.render.engine = eng
            break
        except Exception:
            pass
    ee = sc.eevee
    for k, v in (('taa_render_samples', campioni), ('use_shadows', True), ('use_raytracing', True), ('shadow_ray_count', 2),
                 ('shadow_step_count', 8), ('use_gtao', True)):
        try:
            setattr(ee, k, v)
        except Exception:
            pass
    try:
        ee.ray_tracing_options.resolution_scale = '2'
    except Exception:
        pass
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 600, 1140
    sc.render.resolution_percentage = pct
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = float(arg('--esposizione', '0.0'))
    w = bpy.data.worlds.new('mondo'); sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (1.0, 1.0, 1.0, 1)
    bg.inputs['Strength'].default_value = float(arg('--cielo', '0.50'))
    rig = bpy.data.objects.new('giostra', None); sc.collection.objects.link(rig)
    cd = bpy.data.cameras.new('cam'); cd.type = 'ORTHO'; cd.ortho_scale = 1.14
    cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = (0.0, 6.0, 0.505); cam.rotation_euler = (math.radians(90), 0, math.radians(180))
    cam.parent = rig
    def area(nome, loc, energy, size, col=(1, 1, 1)):
        ld = bpy.data.lights.new(nome, 'AREA'); ld.energy = energy; ld.size = size; ld.color = col
        ob = bpy.data.objects.new(nome, ld); sc.collection.objects.link(ob)
        ob.location = loc
        d = Vector((0, 0, 0.5)) - Vector(loc)
        ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        ob.parent = rig
        return ob
    kl = float(arg('--luce', '0.7'))
    area('chiave', (-1.6, 2.4, 2.2), 150 * kl, 2.2, (1.0, 0.98, 0.95))
    area('riempimento', (2.2, 1.8, 0.9), 40 * kl, 2.5, (0.97, 0.98, 1.0))
    area('controluce', (0.6, -2.4, 1.9), 70 * kl, 1.6)
    return rig


def carta_colori():
    """piastrelle di controllo dei colori (stoffe di riferimento) accanto alla figura, solo per tarare la luce"""
    for i, (c, t) in enumerate((('P', 'lana'), ('S', 'lana'), ('bruno', 'lana_grossa'), ('verde', 'lana'), ('saio', 'lana_grossa'))):
        bm = K.bmesh.new()
        K.bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.025)
        me = bpy.data.meshes.new('carta'); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new('carta_%d' % i, me); bpy.context.scene.collection.objects.link(ob)
        ob.location = (-0.24, 0.3, 0.9 - i * 0.06); ob.rotation_euler = (math.radians(90), 0, 0)
        me.materials.append(stoffa(c, t))


def render_figura(fig, out, ruolo):
    sc = bpy.context.scene
    for c in sc.collection.children:
        c.hide_render = (c != fig.coll)
    t0 = time.time()
    for o in fig.coll.objects:
        if o.type == 'MESH':
            for md in o.modifiers:
                md.show_viewport = True
    rig = bpy.data.objects['giostra']
    rig.rotation_euler = (0, 0, 0)
    sc.render.filepath = os.path.join(out, '%s%s_fronte.png' % (ruolo, SUFF))
    bpy.ops.render.render(write_still=True)
    rig.rotation_euler = (0, 0, math.radians(-90))    # camera sul fianco destro di chi indossa (+X)
    sc.render.filepath = os.path.join(out, '%s%s_profilo.png' % (ruolo, SUFF))
    bpy.ops.render.render(write_still=True)
    rig.rotation_euler = (0, 0, 0)
    return time.time() - t0


def progresso(p, fase):
    try:
        with open(os.environ.get('GG_PROGRESSO', os.devnull), 'w', encoding='utf-8') as f:
            f.write('Tavola vestiario|%d|%s\n' % (p, fase))
    except Exception:
        pass


def main():
    out = arg('--out')
    assert out and os.path.isabs(out), '--out deve essere un percorso assoluto'
    os.makedirs(out, exist_ok=True)
    solo = arg('--solo')
    sel = [r for r in RUOLI if not solo or r[0] in solo.split(',')]
    K.C.reset_scene()
    scena(int(arg('--campioni', '32')), int(arg('--pct', '100')))
    if '--carta' in argv:
        carta_colori()
    p0, p1 = int(arg('--p0', '30')), int(arg('--p1', '80'))
    tempi = {}
    for i, (ruolo, nome, fn) in enumerate(sel):
        t0 = time.time()
        fig = fn()
        tb = time.time() - t0
        tr = render_figura(fig, out, ruolo)
        tempi[ruolo] = (tb, tr)
        print('FIGURA %s: costruzione %.1f s, resa %.1f s, vesti %d' % (ruolo, tb, tr, len(fig.vesti)), flush=True)
        # libera la memoria: via gli oggetti della figura
        for o in list(fig.coll.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(fig.coll)
        progresso(p0 + (p1 - p0) * (i + 1) // len(sel), 'resa figure %d/%d (%s)' % (i + 1, len(sel), ruolo))
    if SUFF:
        return
    with open(os.path.join(out, 'capi.json'), 'w', encoding='utf-8') as f:
        json.dump({'capi': CAPI, 'tempi': tempi, 'nomi': {r[0]: r[1] for r in RUOLI}}, f, ensure_ascii=False, indent=1)


if __name__ == '__main__' or True:
    if '--out' in argv and not os.environ.get('SFILATA_LIB'):
        main()
