# -*- coding: utf-8 -*-
"""
Sigla nuova del video «Duecento» (30/11/2026): composizione per battute e resa con
campioni di strumenti acustici (Versilian Community Sample Library, CC0) e, per gli
strumenti che la libreria non contiene (viella, ciaramella, bombarda, cornamusa,
bordone della ghironda), con il soundfont libero FluidR3_GM suonato da fluidsynth.

Uso:
    python componi.py --vcsl CARTELLA_VCSL --sf2 FluidR3_GM.sf2 --proposta A --out CARTELLA

La griglia è quella del montaggio: 108,1 BPM in 4/4, una battuta = 240/108,1 s.
Gli inizi delle scene si ricavano da scene.csv (stessa cartella), sicché, se cambiano
le durate in battute, basta aggiornare scene.csv e rilanciare lo script.
"""
import argparse
import csv
import math
import os
import re
import subprocess
import sys
from math import gcd

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, resample_poly, lfilter

QUI = os.path.dirname(os.path.abspath(__file__))
SR = 44100
BPM = 108.1
B = 240.0 / BPM          # battuta
Q = B / 4.0              # movimento
RNG = np.random.default_rng(1250)

# ------------------------------------------------------------------ tempi delle scene
def leggi_scene():
    righe = list(csv.DictReader(open(os.path.join(QUI, 'scene.csv'), encoding='utf-8'), delimiter=';'))
    bar = 1.0
    sc = {}
    for r in righe:
        n = float(r['battute'])
        sc[r['id']] = dict(da=bar, n=n, sinc=r.get('sincronia', ''))
        bar += n
    return sc, bar      # bar = battuta del colpo finale (fine dell'ultima scena)


def T(bar, beat=1.0):
    return (bar - 1.0) * B + (beat - 1.0) * Q


# ------------------------------------------------------------------ scale modali
DOR = [2, 4, 5, 7, 9, 11, 0]     # re dorico
MIX = [2, 4, 6, 7, 9, 11, 0]     # re misolidio (Palermo, luminoso)
EOL = [2, 4, 5, 7, 9, 10, 0]     # re eolio (Lucca, tensione)


def dia(m, passi, scala=DOR):
    note = [n for n in range(0, 128) if n % 12 in scala]
    i = min(range(len(note)), key=lambda k: abs(note[k] - m))
    return note[max(0, min(len(note) - 1, i + passi))]


# ------------------------------------------------------------------ partitura
class Partitura:
    def __init__(self):
        self.ev = []        # (strumento, t, durata, midi, vel, esatto)
        self.cc = {}        # strumento -> [(t, valore CC11)]

    def nota(self, st, t, d, m, v, esatto=False):
        self.ev.append([st, t, d, m, float(v), esatto])

    def mel(self, st, bar, battute, v=0.7, tr=0, legato=0.96, beat=1.0, esatto_primo=False):
        """battute: lista di battute, ciascuna lista di (movimenti, midi); midi 0 = pausa."""
        pos = (bar - 1) * 4 + (beat - 1)
        primo = True
        for bt in battute:
            for d, m in bt:
                if m:
                    acc = 1.07 if abs(pos % 4) < 1e-6 else (1.0 if abs(pos % 1) < 1e-6 else 0.93)
                    self.nota(st, pos * Q, d * Q * legato, m + tr, v * acc, esatto=(primo and esatto_primo))
                primo = False
                pos += d

    def bordone(self, st, bar_da, bar_a, note, v, esatto=True):
        for m in note:
            self.nota(st, T(bar_da), T(bar_a) - T(bar_da) - 0.02, m, v, esatto)

    def flusso(self, st, bar, note, v, battute, legato=0.96):
        """Note in successione libera (anche a cavallo delle battute), troncate dopo «battute»."""
        pos, fine = (bar - 1) * 4, (bar - 1 + battute) * 4
        for d, m in note:
            if pos >= fine - 1e-9:
                break
            d2 = min(d, fine - pos)
            if m:
                self.nota(st, pos * Q, d2 * Q * legato, m, v * (1.07 if abs(pos % 4) < 1e-6 else 1.0))
            pos += d

    def espr(self, st, t, val):
        self.cc.setdefault(st, []).append((t, int(max(0, min(127, val)))))

    def rampa(self, st, t0, t1, v0, v1, passi=24):
        for k in range(passi + 1):
            self.espr(st, t0 + (t1 - t0) * k / passi, v0 + (v1 - v0) * k / passi)


def ciclo(battute, n):
    return [battute[i % len(battute)] for i in range(int(n))]


TEMA_A = [[(1, 69), (1, 74), (.5, 72), (.5, 74), (1, 76)],
          [(1.5, 77), (.5, 76), (1, 74), (1, 72)],
          [(.5, 74), (.5, 72), (1, 69), (.5, 67), (.5, 69), (1, 72)],
          [(2.5, 69), (.5, 67), (.5, 69), (.5, 72)]]
TEMA_B = [[(1, 74), (1, 77), (1, 76), (1, 74)],
          [(1.5, 72), (.5, 74), (1, 69), (1, 72)],
          [(.5, 74), (.5, 72), (.5, 69), (.5, 67), (1, 69), (1, 72)],
          [(3, 74), (1, 0)]]
VOLO = [[(2, 74), (1, 76), (1, 77)],
        [(2, 76), (1, 74), (1, 72)],
        [(3, 74), (1, 69)],
        [(1.5, 72), (.5, 71), (2, 69)]]
PAL = [[(.5, 74), (.5, 76), (.5, 78), (.5, 79), (1, 81), (1, 78)],
       [(.5, 79), (.5, 78), (.5, 76), (.5, 74), (1, 76), (1, 72)],
       [(.5, 74), (.5, 76), (.5, 78), (.5, 76), (.5, 74), (.5, 72), (1, 69)],
       [(1, 71), (1, 72), (2, 74)]]
PAL_FINE = [(1, 78), (1, 76), (2, 74)]
LUC = [[(4, 69)], [(2, 70), (2, 69)], [(2, 67), (2, 65)], [(2, 64), (2, 69)]]
LAV = [[(1, 69), (.5, 72), (.5, 74), (1, 72), (1, 69)],
       [(.5, 67), (.5, 69), (1, 72), (2, 69)],
       [(1, 72), (.5, 74), (.5, 76), (1, 74), (1, 72)],
       [(.5, 74), (.5, 72), (1, 69), (2, 74)]]


def componi(P, sc, bar_fin):
    S = Partitura()
    colpi = []                                   # (bar, livello)
    tump = sc['1']['da'] + float(sc['1']['sinc'].split('@')[1])
    lav0 = sc['7a']['da']
    tit0, sch0, ch0 = sc['8a']['da'], sc['9a']['da'], sc['10']['da']
    mel_forte = ['fl_ciaramella', 'rec_sop'] if P == 'B' else ['rec_sop', 'fl_viella']
    drone_soft = 'fl_ghironda'
    drone_forte = 'fl_cornamusa' if P == 'B' else 'fl_ghironda'

    def colpo(bar, liv):
        colpi.append((bar, liv))

    def tabor_ritmo(bar, n, v, galoppo=False, nacc=False):
        for b in range(int(n)):
            x = bar + b
            if galoppo:
                for bt in range(4):
                    S.nota('frL', T(x, 1 + bt), .1, 0, v)
                    S.nota('darb', T(x, 1 + bt + .5), .1, 0, v * .75)
                    S.nota('darb', T(x, 1 + bt + .75), .1, 0, v * .65)
                S.nota('bd', T(x, 1), .1, 0, v * .8)
                S.nota('bd', T(x, 3), .1, 0, v * .7)
            else:
                for bt, st, k in [(1, 'frL', 1), (2.5, 'frS', .7), (3, 'frL', .85), (4, 'frS', .7), (4.5, 'frS', .6)]:
                    S.nota(st, T(x, bt), .1, 0, v * k)
                if nacc:
                    for bt in (1.5, 2, 3.5, 4.5):
                        S.nota('darb', T(x, bt), .1, 0, v * .55)

    def rullo(bar_da, bar_a, v0, v1, st='tabor', passo=0.125):
        t0, t1 = T(bar_da), T(bar_a)
        n = int(round((t1 - t0) / (Q * passo)))
        for k in range(n):
            S.nota(st, t0 + k * Q * passo, .05, 0, v0 + (v1 - v0) * k / max(1, n - 1))

    def arpa(bar, radici, v=.5, scala=DOR, schema=(0, 4, 7, 9), passo=1.0, st='harp'):
        for i, r in enumerate(radici):
            gradi = [r - 12, dia(r - 12, 4, scala), r, dia(r, 2, scala)]
            for k in range(int(4 / passo)):
                S.nota(st, T(bar + i, 1 + k * passo), passo * Q * 2, gradi[k % len(gradi)], v * (1.1 if k == 0 else 1))

    # --- 1. TUMP: colpo, il bordone entra dal nulla, l'arpa posa la tonica
    colpo(tump, 3)
    v2 = sc['2']['da']
    S.bordone(drone_soft, tump, v2, [50, 57], .6)
    S.rampa(drone_soft, T(tump), T(v2), 25, 85)
    S.nota('harp', T(tump), 2 * B, 38, .7, True)
    S.nota('harp', T(tump), 2 * B, 45, .6, True)
    S.nota('rec_alto', T(tump, 4), Q * .95, 69, .5)

    # --- 2. Volo toscano: flauto dolce planato sul bordone della ghironda (intensità 2)
    n = sc['2']['n']
    colpo(v2, 1)
    S.bordone(drone_soft, v2, v2 + n, [50, 57], .55)
    S.espr(drone_soft, T(v2), 85)
    S.mel('rec_alto', v2, ciclo(VOLO, n), .62)
    for i, r in enumerate(ciclo([62, 62, 62, 57], n)):
        S.nota('harp', T(v2 + i), B, r - 24, .45)
        S.nota('harp', T(v2 + i, 3), B * .5, r - 12 - 5 if r == 62 else r - 12, .4)

    # --- 3. Palermo: luminoso, misolidio; flauto, salterio, liuto, viella, tamburo a cornice
    p0, n = sc['3']['da'], sc['3']['n']
    colpo(p0, 1)
    corpo = int(n) - 1
    mel = ciclo(PAL, corpo)
    if corpo >= 8:
        mel[7] = PAL_FINE
    lead = 'fl_viella' if P == 'B' else 'rec_sop'
    S.mel(lead, p0, mel, .68)
    S.mel('psal', p0, mel, .55)
    radici = ciclo([62, 60, 62, 67], corpo)
    for i, r in enumerate(radici):
        x = p0 + i
        for k, m in enumerate([r - 12, r - 5, r, r - 5] * 2):
            S.nota('lute', T(x, 1 + k * .5), Q * .9, m, .55 if k % 4 == 0 else .42)
    S.mel('fl_viella' if P == 'A' else 'rec_alto', p0, ciclo([[(4, 69)], [(4, 67)], [(4, 69)], [(2, 71), (2, 69)]], corpo), .42)
    S.bordone(drone_soft, p0, p0 + n, [50, 57], .45)
    S.espr(drone_soft, T(p0), 70)
    tabor_ritmo(p0, corpo, .55, nacc=(P == 'B'))
    for i in range(corpo):
        S.nota('tamb', T(p0 + i, 2), .1, 0, .4)
        S.nota('tamb', T(p0 + i, 4), .1, 0, .45)
    x = p0 + corpo                              # battuta di passaggio verso Lucca
    S.nota(lead, T(x), B * .95, 69, .55)
    S.nota('psal', T(x), B, 69, .45)
    S.nota('lute', T(x), B, 50, .5)
    rullo(x + .5, x + 1, .15, .45)

    # --- 4. Lucca: campane all'ingresso, tensione crescente (3 -> 4)
    l0, n = sc['4']['da'], sc['4']['n']
    colpo(l0, 2)
    for bar, beat, m, v in [(0, 1, 62, .9), (0, 3, 57, .75), (1, 1, 62, .8), (1, 3, 57, .65)]:
        S.nota('bells', T(l0 + bar, beat), 3.0, m, v, beat == 1 and bar == 0)
    S.bordone('fl_organo', l0, l0 + n, [38, 50], .6)
    S.rampa('fl_organo', T(l0), T(l0 + n), 60, 110)
    for i in range(int(n)):
        v = .45 + .35 * i / max(1, n - 1)
        for k, m in enumerate([50, 57, 58, 57] * 2):
            S.nota('lute', T(l0 + i, 1 + k * .5), Q * .9, m, v)
            if P == 'B':
                S.nota('fl_bombarda', T(l0 + i, 1 + k * .5), Q * .8, m, v * .9)
        S.nota('tabor_ns', T(l0 + i, 1), .1, 0, v)
        S.nota('tabor_ns', T(l0 + i, 3), .1, 0, v * .8)
        S.nota('frL', T(l0 + i, 1), .1, 0, v * .9)
        S.nota('frL', T(l0 + i, 3), .1, 0, v * .7)
    S.mel('fl_viella', l0, ciclo(LUC[:-1], n - 1) + [LUC[-1]], .55)
    S.rampa('fl_viella', T(l0), T(l0 + n), 70, 115)
    rullo(l0 + n - 1, l0 + n, .2, .85)
    S.nota('timp_roll', T(l0 + n - 1), B, 0, .7)

    # --- 5. Battaglia: massimo; ciaramelle e bombarde, tamburi al galoppo, urto
    b0, n = sc['5']['da'], sc['5']['n']
    urto = b0 + 3
    colpo(b0, 3)
    colpo(urto, 4)
    pre = int(urto - b0) - 1
    melb = ciclo(TEMA_A, pre) + [[(1, 76), (1, 77), (2, 79)]]
    dopo = int(b0 + n - urto)
    melb += ciclo(TEMA_B, dopo - 1) + [[(1, 72), (1, 69), (2, 74)]]
    S.mel('fl_ciaramella', b0, melb, .9)
    contro = [[(d, dia(m, -4) if m else 0) for d, m in bt] for bt in melb]
    S.mel('fl_bombarda', b0, contro, .85)
    S.mel('rec_sop', b0, melb, .7)
    if P == 'A':
        S.mel('fl_viella', b0, melb, .8)
    S.bordone('fl_cornamusa', b0, b0 + n, [50, 57], .8)
    S.espr('fl_cornamusa', T(b0), 105)
    S.bordone('fl_organo', b0, b0 + n, [38, 50], .7)
    S.espr('fl_organo', T(b0), 110)
    tabor_ritmo(b0, pre, .85, galoppo=True)
    rullo(urto - 1, urto, .35, 1.0)
    S.nota('timp_roll', T(urto - 1), B, 0, .95)
    S.nota('bd_roll', T(urto - 1), B, 0, .8)
    tabor_ritmo(urto, dopo - 1, .9, galoppo=True)
    S.nota('bells', T(urto), 4.0, 50, 1.0, True)
    S.nota('bells', T(urto), 4.0, 62, .8, True)
    x = b0 + n - 1                              # ultima battuta: si scioglie verso la calma
    S.nota('frL', T(x), .1, 0, .7)
    S.nota('bd', T(x), .1, 0, .6)
    S.rampa('fl_cornamusa', T(x), T(x + 1), 105, 30)
    S.rampa('fl_organo', T(x), T(x + 1), 110, 40)

    # --- 6. Termini: calma, flauto morbido e arpa, bordone sommesso (2)
    t0, n = sc['6']['da'], sc['6']['n']
    colpo(t0, 1)
    fl = 'rec_ten' if P == 'A' else 'rec_alto'
    S.flusso(fl, t0, [(d * 2, m) for bt in TEMA_A for d, m in bt], .55, n - 2)
    S.mel(fl, t0 + n - 2, [VOLO[2], VOLO[3]], .55)
    arpa(t0, ciclo([62, 62, 65, 60, 62, 62, 60, 57, 62, 62], n), .42)
    S.bordone(drone_soft, t0, t0 + n, [50, 57], .4)
    S.espr(drone_soft, T(t0), 55)
    for i in range(0, int(n), 2):
        S.nota('frM', T(t0 + i), .1, 0, .3)

    # --- 7. Lavoro: liuto e flauto, tranquillo, crescendo nelle ultime due battute (2 -> 3)
    n = tit0 - lav0
    colpo(lav0, 1)
    tagli = [sc[k]['da'] for k in ('7b', '7c', '7d', '7e')]
    for tg in tagli:
        S.nota('frS', T(tg), .1, 0, .5, True)
        S.nota('tamb', T(tg), .1, 0, .45, True)
    corpo = int(math.floor(n)) - 2
    S.mel('rec_sop', lav0, ciclo(LAV, corpo) + [[(1, 69), (1, 72), (1, 74), (1, 76)], [(2, 77), (2, 76)]], .6)
    S.mel('psal', lav0, ciclo(LAV, corpo), .4)
    for i, r in enumerate(ciclo([62, 60, 62, 67, 62, 60, 57], int(math.ceil(n)))):
        v = .45 if i < corpo else .5 + .15 * (i - corpo)
        for k, m in enumerate([r - 12, r - 5, r, r - 5] * 2):
            S.nota('lute', T(lav0 + i, 1 + k * .5), Q * .9, m, v if k % 4 == 0 else v * .8)
        S.nota('frL', T(lav0 + i, 1), .1, 0, v * .8)
        S.nota('frM', T(lav0 + i, 3), .1, 0, v * .6)
    S.bordone(drone_soft, lav0, tit0, [50, 57], .4)
    S.rampa(drone_soft, T(tit0 - 2), T(tit0), 55, 100)
    rullo(tit0 - 1.5, tit0, .15, .9)
    S.nota('bd_roll', T(tit0 - 1), B, 0, .6)

    # --- 8. Titolo e riprese del gioco: acme, tema principale a pieno ensemble (5)
    n = sch0 - tit0
    colpo(tit0, 4)
    for k in ('8b', '8c'):
        colpo(sc[k]['da'], 2)
    melt = ciclo(TEMA_A, n)
    for st, v in zip(mel_forte, (.9, .75)):
        S.mel(st, tit0, melt, v, esatto_primo=True)
    S.mel('psal', tit0, melt, .6)
    contro = [[(d, dia(m, -4) if m else 0) for d, m in bt] for bt in melt]
    S.mel('fl_bombarda' if P == 'B' else 'rec_ten', tit0, contro, .75)
    S.mel('fl_viella' if P == 'B' else 'fl_ciaramella', tit0, contro if P == 'B' else melt, .6)
    S.bordone(drone_forte, tit0, sch0, [50, 57], .8)
    S.espr(drone_forte, T(tit0), 105)
    S.bordone('fl_organo', tit0, sch0, [38, 50], .6)
    S.espr('fl_organo', T(tit0), 95)
    arpa(tit0, ciclo([62, 62, 60, 62], n), .55, passo=.5)
    tabor_ritmo(tit0, n, .85, nacc=True)
    for i in range(int(n)):
        S.nota('tabor', T(tit0 + i, 2), .1, 0, .6)
        S.nota('tabor', T(tit0 + i, 4), .1, 0, .6)
    S.nota('bells', T(tit0), 4.0, 62, 1.0, True)
    S.nota('bells', T(tit0, 3), 3.0, 57, .8)
    S.nota('bells', T(tit0 + 2), 3.0, 62, .75)

    # --- 9. Schede: tema più leggero (4 -> 3)
    n = ch0 - sch0
    colpo(sch0, 2)
    colpo(sc['9b']['da'], 1)
    mels = ciclo(TEMA_B, n - 2) + [VOLO[0], VOLO[1]]
    S.mel('rec_alto', sch0, mels, .62, esatto_primo=True)
    S.mel('psal', sch0, mels, .5)
    S.mel('fl_viella', sch0, [[(d, dia(m, -2) if m else 0) for d, m in bt] for bt in mels], .4)
    S.espr('fl_viella', T(sch0), 80)
    arpa(sch0, ciclo([62, 60, 62, 62, 62, 60], n), .45)
    S.bordone(drone_soft, sch0, ch0, [50, 57], .45)
    S.espr(drone_soft, T(sch0), 65)
    for i in range(int(n)):
        v = .5 - .15 * i / max(1, n - 1)
        S.nota('frL', T(sch0 + i, 1), .1, 0, v)
        S.nota('frS', T(sch0 + i, 3), .1, 0, v * .8)

    # --- 10. Chiusura: cadenza a doppia sensibile e colpo finale; poi solo riverbero
    n = int(bar_fin - ch0)
    colpo(ch0, 2)
    colpo(bar_fin, 4)
    melc = ciclo(TEMA_B, n - 1) + [[(2, 76), (2, 73)]]
    inf = [[(d, dia(m, -4) if m else 0) for d, m in bt] for bt in melc[:-1]] + [[(2, 67), (2, 64)]]
    for st, v in zip(mel_forte, (.8, .7)):
        S.mel(st, ch0, melc, v, esatto_primo=True)
    S.mel('psal', ch0, melc, .55)
    S.mel('fl_bombarda' if P == 'B' else 'rec_ten', ch0, inf, .7)
    S.bordone(drone_forte, ch0, bar_fin, [50, 57], .7)
    S.rampa(drone_forte, T(ch0), T(bar_fin), 80, 115)
    arpa(ch0, ciclo([62, 60, 57], n), .5)
    tabor_ritmo(ch0, n - 1, .7)
    rullo(bar_fin - 1, bar_fin, .25, 1.0)
    S.nota('timp_roll', T(bar_fin - 1), B, 0, .9)
    # accordo finale secco sul colpo (re-la-re), poi silenzio: resta il riverbero
    for st, notes, v in [('rec_sop', [74], .9), ('rec_alto', [69], .8), ('psal', [62, 69, 74], .8),
                         ('harp', [38, 50, 57, 62], .9), ('lute', [50, 57], .8), ('bells', [50, 62], 1.0)]:
        for m in notes:
            S.nota(st, T(bar_fin), .45, m, v, True)
    return S, colpi, dict(tump=tump, urto=urto, titolo=tit0, finale=bar_fin)


# ------------------------------------------------------------------ strumenti
V = 'Aerophones/Edge-blown Aerophones/'
CAMPIONI = {   # nome: (cartelle, tipo, coda in s, panoramica, mandata di riverbero)
    'rec_sop': ([V + 'Baroque Soprano Recorder/Sustain'], 'sus', .08, .30, .30),
    'rec_alto': ([V + 'Baroque Alto Recorder/SusVib'], 'sus', .10, -.20, .32),
    'rec_ten': ([V + 'Baroque Tenor Recorder/SusVib'], 'sus', .12, -.35, .34),
    'psal': (['Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck'], 'pizz', 1.6, .45, .30),
    'harp': (['Chordophones/Composite Chordophones/Folk Harp'], 'pizz', 2.4, -.45, .32),
    'lute': (['Chordophones/Composite Chordophones/Strumstick/Finger'], 'pizz', 1.4, .15, .26),
    'bells': (['Idiophones/Struck Idiophones/Tubular Bells 1'], 'campana', 6.0, 0.0, .50),
}
M = 'Membranophones/Struck Membranophones/'
PERC = {   # nome: (cartella, filtro sul nome del file, panoramica, mandata)
    'frL': (M + 'Frame Drum', r'HDrumL_Hit_', -.1, .25),
    'frS': (M + 'Frame Drum', r'HDrumS_Hit_', .15, .22),
    'frM': (M + 'Frame Drum', r'HDrumL_HitMuted', -.1, .25),
    'tabor': (M + 'Snare Drum, Rope Tension/Low', r'_sn_', .05, .22),
    'tabor_ns': (M + 'Snare Drum, Rope Tension/Low', r'_ns_', .05, .22),
    'darb': (M + 'Darbuka', r'hit', .3, .2),
    'bd': (M + 'Bass Drum 2', r'bassdrum_hit', 0, .3),
    'bd_roll': (M + 'Bass Drum 2', r'bassdrum_cresc_short', 0, .3),
    'timp': (M + 'Timpani 1/Hit', r'Timpani1_', 0, .35),
    'timp_roll': (M + 'Timpani 1/Roll', r'Timpani1_Roll_v5', 0, .35),
    'tamb': ('Idiophones/Struck Idiophones/Tambourine 1', r'Tamb1_Hit', .35, .25),
}
FLUID = {   # nome: (programma GM, panoramica, mandata, trasposizione)
    'fl_viella': (110, .25, .28, 0),      # viella (fiddle)
    'fl_ghironda': (110, -.05, .30, 0),   # bordone della ghironda
    'fl_organo': (20, 0.0, .35, 0),       # organetto (reed organ) a sostegno del bordone
    'fl_cornamusa': (109, -.15, .25, 0),
    'fl_ciaramella': (111, .10, .25, 0),  # shanai, il parente più vicino della ciaramella
    'fl_bombarda': (111, -.25, .25, 0),
}
LIVELLI = {   # livello RMS (dBFS) del tratto attivo di ogni traccia prima del missaggio
    'rec_sop': -21, 'rec_alto': -21, 'rec_ten': -22, 'psal': -25, 'harp': -24, 'lute': -25, 'bells': -24,
    'frL': -25, 'frS': -28, 'frM': -29, 'tabor': -28, 'tabor_ns': -29, 'darb': -29, 'bd': -25, 'bd_roll': -27,
    'timp': -24, 'timp_roll': -27, 'tamb': -31,
    'fl_viella': -23, 'fl_ghironda': -29, 'fl_organo': -30, 'fl_cornamusa': -27, 'fl_ciaramella': -21,
    'fl_bombarda': -24, 'colpi': -14,
}
NOTE = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def midi_dal_nome(nome):
    m = re.search(r'(?<![A-Za-z])([A-G])(#?)(-?\d)(?!\d)', nome)
    if not m:
        return None
    return 12 * (int(m.group(3)) + 1) + NOTE[m.group(1)] + (1 if m.group(2) else 0)


def livello_dal_nome(nome):
    m = re.search(r'_(?:v|vl)(\d)', nome, re.I)
    if m:
        return int(m.group(1))
    m = re.search(r'_(fff|ff|f|mf|mp|p|pp)(?=[\d_.])', nome)
    if m:
        return {'pp': 1, 'p': 2, 'mp': 3, 'mf': 4, 'f': 5, 'ff': 6, 'fff': 7}[m.group(1)]
    return 1


_cache = {}


def carica(percorso, perc=False):
    if percorso in _cache:
        return _cache[percorso]
    y, sr = sf.read(percorso, always_2d=True, dtype='float32')
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    y = y[:, :2]
    if sr != SR:
        g = gcd(SR, sr)
        y = resample_poly(y, SR // g, sr // g, axis=0).astype(np.float32)
    a = np.abs(y).max(axis=1)
    picco = a.max() + 1e-9
    i0 = int(np.argmax(a > picco * (0.08 if perc else 0.03)))
    i0 = max(0, i0 - int(0.002 * SR))
    y = y[i0:] / picco
    _cache[percorso] = y
    return y


def intonazione(y):
    import librosa
    x = y[:int(1.2 * SR), 0].astype(np.float32)
    x = librosa.resample(x, orig_sr=SR, target_sr=22050)
    f0, vf, _ = librosa.pyin(x, fmin=30, fmax=2500, sr=22050, frame_length=4096)
    f0 = f0[vf] if vf.any() else f0[~np.isnan(f0)]
    if len(f0) < 3:
        return None
    return float(librosa.hz_to_midi(np.median(f0)))


class Banca:
    def __init__(self, radice, nome):
        cartelle, self.tipo, self.coda, self.pan, self.rev = CAMPIONI[nome]
        self.voci = []      # (midi, livello, percorso)
        for c in cartelle:
            d = os.path.join(radice, c)
            for f in sorted(os.listdir(d)):
                if not f.lower().endswith('.wav'):
                    continue
                fn = midi_dal_nome(f)
                if fn is None:
                    continue
                p = os.path.join(d, f)
                m = fn
                if self.tipo != 'campana':
                    det = intonazione(carica(p))
                    if det is not None:
                        k = round((det - fn) / 12.0)
                        base = fn + 12 * k
                        if abs(det - base) < 0.6:
                            m = det
                self.voci.append((m, livello_dal_nome(f), p))
        livelli = sorted(set(v[1] for v in self.voci))
        self.livelli = livelli
        print('  %s: %d campioni, estensione %.1f-%.1f' % (nome, len(self.voci), min(v[0] for v in self.voci),
                                                            max(v[0] for v in self.voci)), flush=True)

    def scegli(self, m, vel):
        liv = self.livelli[min(len(self.livelli) - 1, int(vel * len(self.livelli)))]
        cand = [v for v in self.voci if v[1] == liv] or self.voci
        dist = min(abs(v[0] - m) for v in cand)
        vicini = [v for v in cand if abs(v[0] - m) <= dist + 0.01]
        return vicini[RNG.integers(len(vicini))]


def intona(y, rapporto):
    if abs(rapporto - 1) < 1e-4:
        return y
    n = int(len(y) / rapporto)
    idx = np.arange(n) * rapporto
    out = np.empty((n, 2), dtype=np.float32)
    for c in range(2):
        out[:, c] = np.interp(idx, np.arange(len(y)), y[:, c])
    return out


def pan_stereo(x, p):
    a = (p + 1) * math.pi / 4
    return x * np.array([math.cos(a), math.sin(a)], dtype=np.float32) * math.sqrt(2)


def rms_attivo(x):
    w = int(0.05 * SR)
    n = len(x) // w
    if n == 0:
        return 1e-9
    e = (x[:n * w] ** 2).mean(axis=1).reshape(n, w).mean(axis=1)
    if e.max() <= 0:
        return 1e-9
    att = e[e > e.max() * 10 ** (-30 / 10)]
    return math.sqrt(att.mean())


# ------------------------------------------------------------------ resa
def umanizza(ev):
    st, t, d, m, v, esatto = ev
    if not esatto:
        t += float(np.clip(RNG.normal(0, 0.006), -0.012, 0.012)) if not st.startswith(('fr', 'tab', 'darb', 'bd', 'timp', 'tamb')) \
            else float(np.clip(RNG.normal(0, 0.003), -0.006, 0.006))
        v *= float(RNG.uniform(0.93, 1.05))
    return st, max(0.0, t), d, m, min(1.0, v)


def rendi_campioni(nome, eventi, banca, N, t_fin):
    out = np.zeros((N, 2), dtype=np.float32)
    for st, t, d, m, v in eventi:
        mm, liv, p = banca.scegli(m, v)
        y = intona(carica(p), 2 ** ((m - mm) / 12.0))
        if banca.tipo == 'sus':
            L = min(len(y), int((d + banca.coda) * SR))
            y = y[:L].copy()
            r = min(L, int(banca.coda * SR))
            y[L - r:] *= np.linspace(1, 0, r)[:, None] ** 1.5
        else:
            L = min(len(y), int((d + banca.coda) * SR))
            y = y[:L].copy()
            r = min(L, int(0.25 * SR))
            y[L - r:] *= np.linspace(1, 0, r)[:, None]
        y = y * (v ** 1.6)
        i0 = int(round(t * SR))
        if t < t_fin - 1e-3 and t + len(y) / SR > t_fin and nome != 'colpi' and not (abs(t - t_fin) < 1e-3):
            k = int((t_fin - t) * SR)
            f = min(k, int(0.012 * SR))
            y = y[:k].copy()
            y[k - f:] *= np.linspace(1, 0, f)[:, None]
        i1 = min(N, i0 + len(y))
        if i1 > i0:
            out[i0:i1] += y[:i1 - i0]
    return out


def rendi_perc(radice, nome, eventi, N):
    cart, filtro, pan, rev = PERC[nome]
    d = os.path.join(radice, cart)
    files = [os.path.join(d, f) for f in sorted(os.listdir(d)) if re.search(filtro, f) and f.endswith('.wav')]
    liv = sorted(set(livello_dal_nome(os.path.basename(f)) for f in files))
    out = np.zeros((N, 2), dtype=np.float32)
    for st, t, dd, m, v in eventi:
        l = liv[min(len(liv) - 1, int(v * len(liv)))]
        cand = [f for f in files if livello_dal_nome(os.path.basename(f)) == l] or files
        y = carica(cand[RNG.integers(len(cand))], perc=True) * (v ** 1.4)
        if 'roll' in nome:               # rullo: crescendo che termina esattamente sul colpo seguente
            L = min(len(y), int(dd * SR))
            y = y[:L].copy()
            y *= (np.linspace(0.15, 1, L) ** 2)[:, None]
            f = min(L, int(0.03 * SR))
            y[L - f:] *= np.linspace(1, 0, f)[:, None]
            t = t + dd - L / SR
        i0 = int(round(t * SR))
        i1 = min(N, i0 + len(y))
        out[i0:i1] += y[:i1 - i0]
    return out


def rendi_fluid(nome, eventi, cc, sf2, N, t_fin, cartella):
    import mido
    prog = FLUID[nome][0]
    tpb = 960
    tempo = int(round(60e6 / BPM))
    sec_tick = tempo / 1e6 / tpb
    msgs = []
    for st, t, d, m, v in eventi:
        msgs.append((int(round(t / sec_tick)), 1, mido.Message('note_on', note=int(round(m)), velocity=max(1, int(v * 127)))))
        msgs.append((int(round((t + d) / sec_tick)), 0, mido.Message('note_off', note=int(round(m)), velocity=0)))
    for t, val in cc:
        msgs.append((int(round(t / sec_tick)), 0, mido.Message('control_change', control=11, value=val)))
    msgs.sort(key=lambda x: (x[0], x[1]))
    mf = mido.MidiFile(ticks_per_beat=tpb)
    tr = mido.MidiTrack()
    mf.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo', tempo=tempo, time=0))
    tr.append(mido.Message('program_change', program=prog, time=0))
    tr.append(mido.Message('control_change', control=7, value=110, time=0))
    tr.append(mido.Message('control_change', control=11, value=100, time=0))
    ora = 0
    for tick, _, msg in msgs:
        tr.append(msg.copy(time=max(0, tick - ora)))
        ora = max(ora, tick)
    pm = os.path.join(cartella, nome + '.mid')
    pw = os.path.join(cartella, nome + '.wav')
    mf.save(pm)
    subprocess.run(['fluidsynth', '-ni', '-q', '-R', '0', '-C', '0', '-g', '0.5', '-r', str(SR),
                    '-o', 'audio.file.format=float', '-F', pw, sf2, pm], check=True)
    y, sr = sf.read(pw, always_2d=True, dtype='float32')
    out = np.zeros((N, 2), dtype=np.float32)
    n = min(N, len(y))
    out[:n] = y[:n, :2]
    k = int(t_fin * SR)
    f = int(0.012 * SR)
    out[k - f:k] *= np.linspace(1, 0, f)[:, None]
    out[k:] = 0
    return out


def colpi_traccia(radice, colpi, N, t_fin):
    """Colpi pesanti di tabor sui cambi di scena: grancassa, timpano, tamburo a cornice e un
    rimbombo grave, dosati per livello (1 leggero, 2 medio, 3 forte, 4 massimo)."""
    ev = {'bd': [], 'timp': [], 'frL': [], 'tabor': []}
    for bar, liv in colpi:
        t = T(bar)
        ev['bd'].append(('bd', t, .1, 0, [.45, .62, .82, 1.0][liv - 1]))
        ev['frL'].append(('frL', t, .1, 0, [.6, .75, .9, 1.0][liv - 1]))
        if liv >= 2:
            ev['timp'].append(('timp', t, .1, 0, [0, .6, .8, 1.0][liv - 1]))
        if liv >= 3:
            ev['tabor'].append(('tabor', t, .1, 0, .9))
    out = np.zeros((N, 2), dtype=np.float32)
    for k, e in ev.items():
        if e:
            out += rendi_perc(radice, k, e, N) * {'bd': 1.0, 'timp': .8, 'frL': .6, 'tabor': .35}[k]
    for bar, liv in colpi:           # rimbombo grave (bassi potenziati)
        t = T(bar)
        d = [0.5, 0.8, 1.2, 1.8][liv - 1]
        n = int(d * SR)
        tt = np.arange(n) / SR
        f = 52 * np.exp(-tt * 1.2)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 4.0 / d) * [0.25, 0.45, 0.7, 1.0][liv - 1]
        s[:int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
        i0 = int(round(t * SR))
        i1 = min(N, i0 + n)
        out[i0:i1] += (s[:i1 - i0, None] * 0.9).astype(np.float32)
    return out


def ir_riverbero(rt, durata, seme, pre=0.02):
    g = np.random.default_rng(seme)
    n = int(durata * SR)
    t = np.arange(n) / SR
    env = np.exp(-6.91 * t / rt)
    ir = np.zeros((n, 2), dtype=np.float32)
    for c in range(2):
        x = g.standard_normal(n) * env
        chiaro = lfilter([0.35], [1, -0.65], x)            # passa-basso morbido
        scuro = lfilter([0.08], [1, -0.92], x)
        w = np.clip(t / rt, 0, 1)
        y = chiaro * (1 - w) + scuro * w * 2.5
        for k, (ritardo, a) in enumerate([(0.011, .5), (0.019, .4), (0.027, .35), (0.041, .3), (0.053, .25)]):
            i = int((ritardo + 0.003 * c) * SR)
            y[i] += a * (1 if (k + c) % 2 else -1)
        ir[:, c] = y
    p = int(pre * SR)
    ir = np.vstack([np.zeros((p, 2), np.float32), ir])
    return ir / np.sqrt((ir ** 2).sum(axis=0, keepdims=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vcsl', required=True)
    ap.add_argument('--sf2', required=True)
    ap.add_argument('--proposta', default='A')
    ap.add_argument('--out', default='out')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tmp = os.path.join(a.out, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    sc, bar_fin = leggi_scene()
    S, colpi, rif = componi(a.proposta, sc, bar_fin)
    t_fin = T(bar_fin)
    dur = t_fin + 5.84
    N = int(round(dur * SR))
    print('Proposta %s: %d note, colpo finale a %.3f s, durata %.2f s' % (a.proposta, len(S.ev), t_fin, dur), flush=True)

    per = {}
    for e in S.ev:
        per.setdefault(e[0], []).append(umanizza(e))
    tracce = {}
    for nome, ev in sorted(per.items()):
        print('Resa di', nome, len(ev), 'note', flush=True)
        if nome in CAMPIONI:
            x = rendi_campioni(nome, ev, Banca(a.vcsl, nome), N, t_fin)
            pan, rev = CAMPIONI[nome][3], CAMPIONI[nome][4]
        elif nome in PERC:
            x = rendi_perc(a.vcsl, nome, ev, N)
            k = int(t_fin * SR)
            x[k:] = 0
            pan, rev = PERC[nome][2], PERC[nome][3]
        else:
            x = rendi_fluid(nome, ev, S.cc.get(nome, []), a.sf2, N, t_fin, tmp)
            pan, rev = FLUID[nome][1], FLUID[nome][2]
        g = 10 ** (LIVELLI[nome] / 20) / rms_attivo(x)
        tracce[nome] = (pan_stereo(x * g, pan), rev)
    x = colpi_traccia(a.vcsl, colpi, N, t_fin)
    x *= 10 ** (LIVELLI['colpi'] / 20) / rms_attivo(x)
    tracce['colpi'] = (x, .45)

    secco = np.zeros((N, 2), np.float32)
    manda = np.zeros((N, 2), np.float32)
    manda_grande = np.zeros((N, 2), np.float32)
    for nome, (x, rev) in tracce.items():
        secco += x
        if nome in ('colpi', 'bells'):
            manda_grande += x * rev
        else:
            manda += x * rev
    print('Riverbero...', flush=True)
    sala = ir_riverbero(2.1, 3.5, 1)
    grande = ir_riverbero(3.6, 5.5, 2, pre=0.03)
    from scipy.signal import butter, sosfiltfilt as sosfilt   # filtri a fase zero: nessun ritardo sui colpi
    hp_rev = butter(2, 140, 'high', fs=SR, output='sos')      # niente rimbombo nel riverbero
    hp_mix = butter(4, 32, 'high', fs=SR, output='sos')       # niente infrasuoni
    mix = secco.copy()
    for c in range(2):
        mix[:, c] += 0.55 * sosfilt(hp_rev, fftconvolve(manda[:, c], sala[:, c])[:N])
        mix[:, c] += 0.60 * sosfilt(hp_rev, fftconvolve(manda_grande[:, c], grande[:, c])[:N])
        mix[:, c] = sosfilt(hp_mix, mix[:, c])
    # dissolvenza dolcissima degli ultimi 0,4 s della coda per non troncare il riverbero
    f = int(0.4 * SR)
    mix[-f:] *= np.linspace(1, 0, f)[:, None]
    try:
        import pyloudnorm as pyln
        lufs = pyln.Meter(SR).integrated_loudness(mix.astype(np.float64))
        mix *= 10 ** ((-15.0 - lufs) / 20)
        print('Volume integrato portato da %.1f a -15 LUFS (prima del limitatore)' % lufs)
    except Exception as e:
        print('pyloudnorm non disponibile:', e)
    grezzo = os.path.join(tmp, 'grezzo.wav')
    sf.write(grezzo, mix, SR, subtype='FLOAT')
    nome = 'Duecento - sigla nuova %s' % ('A (Cantiga)' if a.proposta == 'A' else 'B (Estampida)')
    wav = os.path.join(a.out, nome + '.wav')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', grezzo, '-af',
                    'alimiter=limit=0.891:attack=3:release=80:level=false', '-c:a', 'pcm_s16le', wav], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', wav, '-c:a', 'libmp3lame', '-b:a', '256k',
                    os.path.join(a.out, nome + '.mp3')], check=True)
    import json
    json.dump(dict(proposta=a.proposta, bpm=BPM, battuta=B, colpi=[(b, l, round(T(b), 4)) for b, l in colpi],
                   riferimenti={k: round(T(v), 4) for k, v in rif.items()}, durata=dur),
              open(os.path.join(a.out, nome + ' - colpi.json'), 'w'), indent=1)
    print('Scritto', wav)


if __name__ == '__main__':
    main()
