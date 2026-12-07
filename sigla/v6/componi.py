# -*- coding: utf-8 -*-
"""
Sigla nuova del video «Duecento» (30/11/2026): composizione per battute e resa con
campioni registrati di strumenti acustici. Dalla versione 3 (2/12/2026) non si usa più il
soundfont generico: i flauti dolci, il salterio, l'arpa, il liuto, le campane, l'organo
rinascimentale e le percussioni vengono dalla Versilian Community Sample Library (CC0); il
violino solista (viella e ghironda), le viole, l'oboe (ciaramella e bombarda) e il fagotto
vengono da VSCO 2 Community Edition (CC0). Il riverbero è una convoluzione con la risposta
all'impulso registrata nella chiesa di St Patrick a Patrington (OpenAIR, CC BY).

Uso:
    python componi.py --vcsl VCSL --vsco VSCO-2-CE --ir chiesa_vicina.wav --ir2 chiesa_lontana.wav                       --proposta A --nome "NOME" --out CARTELLA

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
# 2/12/2026, versione 9: Palermo dura 20 battute (giro di 270 gradi attorno alla Cattedrale e
# avvicinamento lento a una bifora). Il tema si sviluppa in cinque frasi: esposizione, ripresa con
# cadenza, ripresa ornata, frase di contrasto nel registro acuto e frase raccolta dell'avvicinamento.
PAL_ORN = [[(.5, 74), (.5, 76), (.25, 78), (.25, 79), (.25, 78), (.25, 79), (1, 81), (.5, 79), (.5, 78)],
           [(.5, 79), (.5, 78), (.25, 76), (.25, 78), (.5, 76), (.5, 74), (.5, 76), (1, 72)],
           [(.5, 74), (.5, 76), (.5, 78), (.25, 79), (.25, 78), (.5, 76), (.5, 74), (.5, 72), (.5, 71)],
           [(.5, 71), (.5, 72), (.5, 74), (.5, 76), (2, 78)]]
PAL_C = [[(1.5, 79), (.5, 81), (1, 83), (1, 81)],
         [(.5, 79), (.5, 78), (1, 76), (2, 79)],
         [(1, 81), (.5, 79), (.5, 78), (1, 76), (1, 74)],
         [(.5, 72), (.5, 74), (.5, 76), (.5, 78), (2, 74)]]
PAL_RACC = [[(2, 78), (2, 76)], [(2, 74), (1, 72), (1, 71)], [(4, 74)]]
LUC = [[(4, 69)], [(2, 70), (2, 69)], [(2, 67), (2, 65)], [(2, 64), (2, 69)]]
# 2/12/2026, versione 9: Lucca dura 13 battute; la viella sale per gradi lungo il volo veloce
LUC_LUNGO = LUC + [[(4, 72)], [(2, 74), (2, 72)], [(2, 70), (2, 69)], [(2, 67), (2, 69)],
                   [(2, 74), (2, 76)], [(2, 77), (2, 76)], [(1, 74), (1, 76), (1, 77), (1, 79)], [(2, 81), (2, 79)]]
LUC_FINE = [(1, 77), (1, 76), (1, 74), (1, 73)]
# 2/12/2026, versione 9: Termini dura 13 battute; il tema a valori larghi prosegue con l'inizio della
# seconda frase e il volo si chiude sulla tonica, sul monte San Calogero
TER_EST = [(2, 74), (2, 77), (2, 76), (2, 74), (4, 72)]
TER_FINE = [(1, 72), (1, 73), (2, 74)]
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
    lead = 'fl_viella' if P == 'B' else 'rec_sop'
    lunga = ['fl_viella' if P == 'A' else 'rec_alto']
    LUNGHE = [[(4, 69)], [(4, 67)], [(4, 69)], [(2, 71), (2, 69)]]
    if corpo >= 12:
        # versione 9: frasi diverse invece di un ciclo meccanico; le ultime tre battute sono raccolte
        frasi = [(PAL, [62, 60, 62, 67], 'L'), (PAL[:3] + [PAL_FINE], [62, 60, 62, 62], 'L'),
                 (PAL_ORN, [62, 60, 62, 67], 'L'), (PAL_C, [67, 60, 67, 62], 'T')]
        mel, radici, tipo = [], [], []
        k = 0
        while len(mel) < corpo - 3:
            fm, fr, ft = frasi[k % len(frasi)]
            for j in range(4):
                if len(mel) < corpo - 3:
                    mel.append(fm[j]); radici.append(fr[j]); tipo.append(ft)
            k += 1
        mel += PAL_RACC
        radici += [62, 67, 62]
        tipo += ['R'] * 3
    else:
        mel = ciclo(PAL, corpo)
        if corpo >= 8:
            mel[7] = PAL_FINE
        radici = ciclo([62, 60, 62, 67], corpo)
        tipo = ['L'] * corpo
    vivo = sum(1 for t in tipo if t != 'R')       # battute piene prima della frase raccolta
    S.mel(lead, p0, mel[:vivo], .68)
    S.mel('psal', p0, mel[:vivo], .55)
    if vivo < corpo:
        S.mel(lead, p0 + vivo, mel[vivo:], .5)
        S.mel('psal', p0 + vivo, mel[vivo:], .38)
    for i, r in enumerate(radici):
        x = p0 + i
        if tipo[i] == 'R':                          # avvicinamento alla bifora: liuto a semiminime, piano
            v = .42 - .06 * (i - vivo)
            for k, m in enumerate([r - 12, r - 5, r, r - 5]):
                S.nota('lute', T(x, 1 + k), Q * 1.6, m, v if k == 0 else v * .8)
        else:
            for k, m in enumerate([r - 12, r - 5, r, r - 5] * 2):
                S.nota('lute', T(x, 1 + k * .5), Q * .9, m, .55 if k % 4 == 0 else .42)
    for i, t in enumerate(tipo):
        x = p0 + i
        if t == 'L':
            S.mel(lunga[0], x, [LUNGHE[i % 4]], .42)
        elif t == 'T':                              # frase di contrasto: viella (o flauto) in terze
            S.mel(lunga[0], x, [[(d, dia(m, -2, MIX) if m else 0) for d, m in mel[i]]], .4)
        else:
            S.mel(lunga[0], x, [[(4, [69, 67, 66][min(2, i - vivo)])]], .3)
    S.bordone(drone_soft, p0, p0 + n, [50, 57], .45)
    S.espr(drone_soft, T(p0), 70)
    if vivo < corpo:
        S.rampa(drone_soft, T(p0 + vivo), T(p0 + corpo), 70, 48, 12)
    tabor_ritmo(p0, vivo, .55, nacc=(P == 'B'))
    for i in range(vivo):
        S.nota('tamb', T(p0 + i, 2), .1, 0, .4)
        S.nota('tamb', T(p0 + i, 4), .1, 0, .45)
    for i in range(vivo, corpo):                    # frase raccolta: solo il tamburo a cornice sul primo tempo
        S.nota('frM', T(p0 + i), .1, 0, .32)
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
        if n >= 8 and i >= n / 2:              # versione 9: il volo accelera, i tamburi si infittiscono
            for bt in (2, 4):
                S.nota('frS', T(l0 + i, bt), .1, 0, v * .6)
            if i >= n - 4:
                for bt in (1.5, 2.5, 3.5, 4.5):
                    S.nota('darb', T(l0 + i, bt), .1, 0, v * .5)
    if n >= 8:
        S.mel('fl_viella', l0, ciclo(LUC_LUNGO, n - 1) + [LUC_FINE], .55)
        rullo(l0 + n - 1.5, l0 + n, .15, .85)
        S.nota('bd_roll', T(l0 + n - 1), B, 0, .55)
    else:
        S.mel('fl_viella', l0, ciclo(LUC[:-1], n - 1) + [LUC[-1]], .55)
        rullo(l0 + n - 1, l0 + n, .2, .85)
    S.rampa('fl_viella', T(l0), T(l0 + n), 70, 115)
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
    S.flusso(fl, t0, [(d * 2, m) for bt in TEMA_A for d, m in bt] + TER_EST, .55, n - 2)
    if n >= 13:
        S.mel(fl, t0 + n - 2, [VOLO[2], TER_FINE], .55)
        arpa(t0, ciclo([62, 62, 65, 60, 62, 62, 60, 57, 62, 60, 65, 62, 62], n), .42)
    else:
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



# ------------------------------------------------------------------ versione 4 (5/12/2026)
# Giovanni ha giudicato «angosciante» la v3. La versione 4 conserva la griglia, le sezioni e tutti i
# colpi sincronizzati, ma cambia il carattere: re maggiore invece del re dorico ed eolio, nessun
# bordone grave insistente (ghironda, cornamusa e organo nel grave scompaiono), armonia che si muove
# per primo, quarto e quinto grado, registro più alto e strumenti chiari (flauti dolci, arpa, salterio,
# liuto, campane). La proposta «S» (serena) è cantabile, con l'arpa a crome; la proposta «F» (festosa)
# è una danza in ritmo di saltarello (ogni movimento diviso in lunga e breve, come un 12/8).
MAG = [2, 4, 6, 7, 9, 11, 1]     # re maggiore
L3, S3 = 2.0 / 3.0, 1.0 / 3.0

V4_VOLO = [[(2, 74), (1, 76), (1, 78)], [(2, 79), (1, 78), (1, 76)], [(3, 78), (1, 74)], [(2, 76), (1, 73), (1, 69)]]
V4_VOLO_R = [50, 55, 50, 57]
TS = [[(1, 69), (1, 74), (1, 76), (1, 78)], [(2, 79), (1, 78), (1, 76)], [(1, 74), (1, 76), (1, 78), (1, 74)],
      [(3, 76), (1, 69)], [(1, 69), (1, 74), (1, 76), (1, 78)], [(2, 81), (1, 79), (1, 78)],
      [(1, 76), (1, 74), (1, 73), (1, 76)], [(3, 74), (1, 0)]]
TS_R = [50, 55, 50, 57, 50, 50, 57, 50]
TS_C = [[(1.5, 78), (.5, 79), (1, 81), (1, 83)], [(2, 81), (1, 79), (1, 78)], [(1, 79), (1, 81), (1, 83), (1, 79)],
        [(2, 76), (1, 78), (1, 73)]]
TS_C_R = [55, 50, 55, 57]
TS_ORN = [[(.5, 69), (.5, 71), (.5, 73), (.5, 74), (1, 76), (.5, 78), (.5, 76)],
          [(1, 81), (.5, 79), (.5, 78), (1, 79), (1, 78)],
          [(.5, 76), (.5, 78), (.5, 76), (.5, 74), (1, 73), (.5, 71), (.5, 73)],
          [(2, 74), (1, 78), (1, 74)]]
TS_ORN_R = [50, 55, 57, 50]
RACC4 = [[(2, 78), (2, 76)], [(2, 74), (1, 73), (1, 71)], [(4, 69)]]
RACC4_R = [50, 55, 57]
FS = [[(L3, 74), (S3, 76), (L3, 78), (S3, 79), (L3, 81), (S3, 79), (L3, 78), (S3, 76)],
      [(L3, 74), (S3, 73), (L3, 71), (S3, 73), (1, 74), (L3, 69), (S3, 71)],
      [(L3, 79), (S3, 78), (L3, 76), (S3, 78), (L3, 79), (S3, 81), (1, 83)],
      [(L3, 81), (S3, 79), (L3, 78), (S3, 76), (L3, 74), (S3, 73), (1, 74)]]
FS_R = [50, 57, 55, 50]
FS_CLOS = [(L3, 76), (S3, 73), (L3, 69), (S3, 73), (2, 74)]
FB = [[(L3, 69), (S3, 71), (L3, 73), (S3, 74), (L3, 76), (S3, 74), (L3, 73), (S3, 71)],
      [(L3, 69), (S3, 67), (L3, 66), (S3, 64), (2, 69)],
      [(L3, 67), (S3, 69), (L3, 71), (S3, 69), (L3, 67), (S3, 66), (1, 64)],
      [(L3, 66), (S3, 64), (L3, 62), (S3, 64), (L3, 66), (S3, 67), (1, 69)]]
FB_R = [57, 50, 55, 57]
FB_CLOS = [(L3, 66), (S3, 64), (L3, 62), (S3, 61), (2, 62)]
LUC4 = [[(2, 74), (2, 78)], [(2, 79), (2, 74)], [(2, 78), (1, 76), (1, 74)], [(4, 76)], [(2, 78), (2, 83)],
        [(2, 81), (1, 79), (1, 78)], [(2, 76), (2, 81)], [(4, 81)], [(1, 78), (1, 79), (1, 81), (1, 83)],
        [(2, 86), (2, 83)], [(1, 76), (1, 78), (1, 79), (1, 81)], [(4, 81)]]
LUC4_R = [50, 55, 50, 57, 59, 55, 57, 57, 50, 55, 57, 57]
LUC4_FINE = [(1, 81), (1, 83), (1, 85), (1, 86)]
BAT4 = [[(1, 74), (.5, 74), (.5, 78), (1, 81), (1, 78)], [(1, 79), (.5, 79), (.5, 81), (1, 83), (1, 79)],
        [(1, 78), (1, 79), (2, 81)], [(2, 86), (1, 81), (1, 78)], [(1, 79), (1, 76), (2, 74)]]
BAT4_R = [50, 55, 57, 50, 50]
TER4 = [(2, 74), (2, 78), (2, 76), (2, 73), (4, 74)]
TER4_FINE = [[(3, 78), (1, 74)], [(1, 76), (1, 73), (2, 74)]]
TER4_R = [50, 50, 55, 55, 50, 59, 57, 57, 50, 57, 50, 50, 57]
LAV4 = [[(1, 74), (.5, 76), (.5, 78), (1, 76), (1, 74)], [(.5, 73), (.5, 74), (1, 76), (2, 69)],
        [(1, 71), (.5, 73), (.5, 74), (1, 76), (1, 78)], [(.5, 79), (.5, 78), (1, 76), (2, 74)]]
LAV4_R = [50, 57, 55, 57]
LAV4_CRESC = [[(1, 74), (1, 76), (1, 78), (1, 79)], [(2, 81), (1, 83), (1, 85)]]
CH4 = [[(1, 74), (1, 76), (1, 78), (1, 79)], [(2, 81), (2, 83)], [(2, 81), (2, 73)]]
CH4_F = [FS[0], FS[2], [(L3, 81), (S3, 79), (L3, 78), (S3, 76), (2, 73)]]
CH4_R = [50, 55, 57]


def ottava(battute, k=12):
    return [[(d, m + k if m else 0) for d, m in bt] for bt in battute]


def saltella(battute):
    """Anima le note lunghe in ritmo di saltarello: lunga e breve su ogni movimento, con la nota
    vicina superiore e inferiore alternate sulla breve."""
    out = []
    for bt in battute:
        nb = []
        for d, m in bt:
            if m and d >= 2 - 1e-9:
                for j in range(int(round(d))):
                    nb += [(L3, m), (S3, dia(m, 1 if j % 2 == 0 else -1, MAG))]
            else:
                nb.append((d, m))
        out.append(nb)
    return out


def componi_v4(P, sc, bar_fin):
    S = Partitura()
    colpi = []
    fest = (P == 'F')
    tump = sc['1']['da'] + float(sc['1']['sinc'].split('@')[1])
    lav0 = sc['7a']['da']
    tit0, sch0, ch0 = sc['8a']['da'], sc['9a']['da'], sc['10']['da']
    leg = .84 if fest else .96          # nella danza le note sono più staccate

    def colpo(bar, liv):
        colpi.append((bar, liv))

    def terza(battute):
        return [[(d, dia(m, -2, MAG) if m else 0) for d, m in bt] for bt in battute]

    def accomp(bar, radici, v, arpa_on=True, liuto_on=True):
        """Accompagnamento che si muove con l'armonia: nella serena arpa a crome e liuto a minime,
        nella festosa liuto in ritmo di saltarello e arpa sui tempi forti."""
        for i, r in enumerate(radici):
            x = bar + i
            t3, t5 = dia(r, 2, MAG), dia(r, 4, MAG)
            if fest:
                if liuto_on:
                    for bt in range(4):
                        S.nota('lute', T(x, 1 + bt), Q * L3 * .95, r if bt % 2 == 0 else t5, v * (1 if bt % 2 == 0 else .8))
                        S.nota('lute', T(x, 1 + bt + L3), Q * S3 * .95, t3 + 12, v * .6)
                if arpa_on:
                    S.nota('harp', T(x, 1), B * .9, r - 12, v * .85)
                    S.nota('harp', T(x, 3), B * .45, t5, v * .6)
            else:
                if arpa_on:
                    for k, m in enumerate([r - 12, t5 - 12, r, t3, t5, t3, r, t5 - 12]):
                        S.nota('harp', T(x, 1 + k * .5), Q, m, v * (1.1 if k == 0 else .85))
                if liuto_on:
                    for bt in (1, 3):
                        S.nota('lute', T(x, bt), Q * 1.8, r, v * .7)
                        S.nota('lute', T(x, bt), Q * 1.8, t5, v * .55)

    def danza(bar, n, v):
        """Percussioni del saltarello: tamburo a cornice sui movimenti, tamburello sulla breve."""
        for b in range(int(n)):
            x = bar + b
            for bt in range(4):
                S.nota('frL' if bt % 2 == 0 else 'frS', T(x, 1 + bt), .1, 0, v * (1 if bt == 0 else .75))
                S.nota('tamb', T(x, 1 + bt + L3), .1, 0, v * .45)

    def rullo(bar_da, bar_a, v0, v1, st='tabor', passo=0.125):
        t0, t1 = T(bar_da), T(bar_a)
        n = int(round((t1 - t0) / (Q * passo)))
        for k in range(n):
            S.nota(st, t0 + k * Q * passo, .05, 0, v0 + (v1 - v0) * k / max(1, n - 1))

    # --- 1. TUMP: colpo, accordo di re maggiore arpeggiato dall'arpa e campana sulla tonica
    colpo(tump, 3)
    v2 = sc['2']['da']
    for k, m in enumerate([50, 57, 62, 66, 69]):
        S.nota('harp', T(tump) + k * 0.035, 2 * B, m, .7 - .04 * k, True)
    S.nota('bells', T(tump), 3.0, 62, .7, True)
    S.nota('lute', T(tump, 3), Q * 1.8, 57, .4)
    S.nota('rec_alto' if not fest else 'rec_sop', T(tump, 4), Q * .9, 69 if not fest else 73, .5)

    # --- 2. Volo toscano: flauto dolce sopra l'arpa, senza bordone
    n = sc['2']['n']
    colpo(v2, 1)
    if fest:
        S.mel('rec_sop', v2, saltella(V4_VOLO), .6, legato=leg)
        accomp(v2, V4_VOLO_R, .45)
        for i in range(int(n)):
            S.nota('tamb', T(v2 + i, 2), .1, 0, .3)
            S.nota('tamb', T(v2 + i, 4), .1, 0, .3)
            S.nota('frS', T(v2 + i, 1), .1, 0, .35)
    else:
        S.mel('rec_alto', v2, V4_VOLO, .62)
        accomp(v2, V4_VOLO_R, .45)
        for i in range(0, int(n), 2):
            S.nota('frM', T(v2 + i), .1, 0, .28)

    # --- 3. Palermo: tema intero, contrasto nel registro acuto, ripresa ornata, frase raccolta
    p0, n = sc['3']['da'], sc['3']['n']
    colpo(p0, 1)
    corpo = int(n) - 1
    if fest:
        mel = FS + FS[:3] + [FS_CLOS] + ottava(FB) + ottava(FB[:3] + [FB_CLOS]) + RACC4
        rad = FS_R + FS_R[:3] + [50] + FB_R + FB_R[:3] + [50] + RACC4_R
    else:
        mel = TS + TS_C + TS_ORN + RACC4
        rad = TS_R + TS_C_R + TS_ORN_R + RACC4_R
    mel, rad = mel[:corpo], rad[:corpo]
    vivo = corpo - 3
    S.mel('rec_sop', p0, mel[:vivo], .66, legato=leg)
    S.mel('psal', p0, mel[:vivo], .5)
    if fest:
        S.mel('fl_viella', p0, terza(mel[:8]), .34, legato=leg)
        S.mel('fl_viella', p0 + 8, ottava(mel[8:vivo], -12), .4, legato=leg)
        S.espr('fl_viella', T(p0), 85)
    else:
        S.mel('fl_viella', p0 + 4, terza(mel[4:vivo]), .38)
        S.espr('fl_viella', T(p0), 80)
    S.mel('rec_sop', p0 + vivo, mel[vivo:], .5)
    S.mel('psal', p0 + vivo, mel[vivo:], .36)
    accomp(p0, rad[:vivo], .5)
    accomp(p0 + vivo, rad[vivo:], .36, liuto_on=False)
    if fest:
        danza(p0, vivo, .42)
    else:
        for i in range(vivo):
            S.nota('frL', T(p0 + i), .1, 0, .38)
            S.nota('tamb', T(p0 + i, 2), .1, 0, .3)
            S.nota('tamb', T(p0 + i, 4), .1, 0, .32)
    for i in range(vivo, corpo):
        S.nota('frM', T(p0 + i), .1, 0, .28)
    x = p0 + corpo                              # battuta di passaggio verso Lucca, sulla dominante
    S.nota('rec_sop', T(x), B * .95, 73, .5)
    S.nota('psal', T(x), B, 69, .45)
    S.nota('lute', T(x), B, 57, .5)
    S.nota('harp', T(x), B, 45, .5)
    rullo(x + .5, x + 1, .15, .4)

    # --- 4. Lucca: campane in re maggiore e salita per gradi, attesa luminosa invece della tensione
    l0, n = sc['4']['da'], sc['4']['n']
    colpo(l0, 2)
    for bar, beat, m, v in [(0, 1, 62, .85), (0, 3, 66, .65), (1, 1, 69, .7), (1, 3, 74, .6)]:
        S.nota('bells', T(l0 + bar, beat), 3.0, m, v, beat == 1 and bar == 0)
    corpo = int(n) - 1
    if fest:
        S.mel('fl_ciaramella', l0, saltella(LUC4[:corpo]) + [LUC4_FINE], .6, legato=leg)
        S.mel('rec_sop', l0 + corpo - 4, LUC4[corpo - 4:corpo] + [LUC4_FINE], .55)
    else:
        S.mel('fl_viella', l0, LUC4[:corpo] + [LUC4_FINE], .58)
        S.rampa('fl_viella', T(l0), T(l0 + n), 75, 112)
        S.mel('rec_sop', l0 + corpo - 4, LUC4[corpo - 4:corpo] + [LUC4_FINE], .5)
    S.mel('psal', l0, LUC4[:corpo] + [LUC4_FINE], .38)
    for i in range(int(n)):
        v = .4 + .25 * i / max(1, n - 1)
        accomp(l0 + i, [LUC4_R[min(i, len(LUC4_R) - 1)]], v)
        if fest:
            danza(l0 + i, 1, .3 + .22 * i / max(1, n - 1))
        else:
            S.nota('tabor_ns', T(l0 + i, 1), .1, 0, v * .8)
            S.nota('tabor_ns', T(l0 + i, 3), .1, 0, v * .65)
            if i >= n / 2:
                S.nota('frS', T(l0 + i, 2), .1, 0, v * .55)
                S.nota('frS', T(l0 + i, 4), .1, 0, v * .55)
    rullo(l0 + n - 1.5, l0 + n, .15, .8)
    S.nota('bd_roll', T(l0 + n - 1), B, 0, .5)
    S.nota('timp_roll', T(l0 + n - 1), B, 0, .6)

    # --- 5. Battaglia: fanfara in re maggiore, marcia del tamburo, urto netto sulla battuta 45
    b0, n = sc['5']['da'], sc['5']['n']
    urto = b0 + 3
    colpo(b0, 3)
    colpo(urto, 4)
    S.mel('fl_ciaramella', b0, BAT4, .8)
    S.mel('rec_sop', b0, BAT4, .72)
    S.mel('psal', b0, BAT4, .55)
    if fest:
        S.mel('fl_viella', b0, terza(BAT4), .65)
    else:
        S.mel('fl_viella', b0, BAT4, .72)
        S.mel('rec_ten', b0, terza(BAT4), .6)
    accomp(b0, BAT4_R, .65)
    pre = int(urto - b0) - 1
    for b in list(range(pre)) + [3]:
        x = b0 + b
        for bt in (1, 2, 3, 4):
            S.nota('tabor', T(x, bt), .1, 0, .62 if bt in (1, 3) else .5)
        S.nota('tabor', T(x, 4.5), .1, 0, .42)
        S.nota('frL', T(x, 1), .1, 0, .7)
        S.nota('frL', T(x, 3), .1, 0, .55)
        if fest:
            for bt in range(4):
                S.nota('tamb', T(x, 1 + bt + L3), .1, 0, .35)
    rullo(urto - 1, urto, .3, .95)
    S.nota('timp_roll', T(urto - 1), B, 0, .85)
    S.nota('bd_roll', T(urto - 1), B, 0, .7)
    for m, v in [(62, 1.0), (66, .75), (69, .7)]:
        S.nota('bells', T(urto), 4.0, m, v, True)
    S.bordone('fl_organo', urto, b0 + n, [50, 57, 62, 66], .6)
    S.espr('fl_organo', T(urto), 85)
    x = b0 + n - 1                              # ultima battuta: si scioglie verso la calma
    S.nota('frL', T(x), .1, 0, .6)
    S.rampa('fl_organo', T(x), T(x + 1), 85, 30)

    # --- 6. Termini: il tema per valori larghi, arpa che scorre, nessun bordone
    t0, n = sc['6']['da'], sc['6']['n']
    colpo(t0, 1)
    S.flusso('rec_alto', t0, [(d * 2, m) for bt in TS[:4] for d, m in bt] + TER4, .55, n - 2)
    S.mel('rec_alto', t0 + n - 2, TER4_FINE, .55)
    if fest:
        S.flusso('psal', t0 + 4, [(d * 2, m) for bt in TS[2:4] for d, m in bt] + TER4, .3, n - 6)
    accomp(t0, TER4_R[:int(n)], .4)
    for i in range(0, int(n), 2):
        S.nota('frM', T(t0 + i), .1, 0, .26)
        if fest:
            S.nota('tamb', T(t0 + i, 3), .1, 0, .22)

    # --- 7. Lavoro: danza del liuto e del flauto, crescendo nelle ultime due battute
    n = tit0 - lav0
    colpo(lav0, 1)
    tagli = [sc[k]['da'] for k in ('7b', '7c', '7d', '7e')]
    for tg in tagli:
        S.nota('frS', T(tg), .1, 0, .5, True)
        S.nota('tamb', T(tg), .1, 0, .45, True)
    corpo = int(math.floor(n)) - 2
    S.mel('rec_sop', lav0, ciclo(LAV4, corpo) + LAV4_CRESC, .6, legato=leg)
    S.mel('psal', lav0, ciclo(LAV4, corpo), .4)
    rad = ciclo(LAV4_R, corpo) + [50, 57]
    for i, r in enumerate(rad):
        accomp(lav0 + i, [r], .42 if i < corpo else .5 + .12 * (i - corpo))
        if fest:
            danza(lav0 + i, 1, .36)
        else:
            S.nota('frL', T(lav0 + i, 1), .1, 0, .35)
            S.nota('tamb', T(lav0 + i, 3), .1, 0, .28)
    S.bordone('fl_organo', tit0 - 2, tit0, [57, 61, 64], .5)
    S.rampa('fl_organo', T(tit0 - 2), T(tit0), 35, 95)
    rullo(tit0 - 1.5, tit0, .15, .85)
    S.nota('bd_roll', T(tit0 - 1), B, 0, .55)

    # --- 8. Titolo e riprese del gioco: acme luminosa, tema a pieno ensemble in re maggiore
    n = sch0 - tit0
    colpo(tit0, 4)
    for k in ('8b', '8c'):
        colpo(sc[k]['da'], 2)
    if fest:
        melt = FS[:3] + [FS_CLOS]
        radt = FS_R[:3] + [50]
    else:
        melt = TS[:4]
        radt = TS_R[:4]
    melt, radt = ciclo(melt, n), ciclo(radt, n)
    S.mel('rec_sop', tit0, melt, .9, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', tit0, melt, .6 if not fest else .72, legato=leg, esatto_primo=True)
    S.mel('psal', tit0, melt, .6)
    if fest:
        S.mel('fl_viella', tit0, terza(melt), .55, legato=leg)
    else:
        S.mel('fl_viella', tit0, melt, .68)
        S.mel('rec_ten', tit0, terza(melt), .6)
    S.bordone('fl_organo', tit0, sch0, [50, 57, 62, 66], .6)
    S.espr('fl_organo', T(tit0), 90)
    accomp(tit0, radt, .6)
    for i in range(int(n)):
        if fest:
            danza(tit0 + i, 1, .6)
        else:
            S.nota('frL', T(tit0 + i, 1), .1, 0, .6)
            S.nota('frL', T(tit0 + i, 3), .1, 0, .5)
            S.nota('tamb', T(tit0 + i, 2), .1, 0, .4)
            S.nota('tamb', T(tit0 + i, 4), .1, 0, .4)
        S.nota('tabor', T(tit0 + i, 2), .1, 0, .42)
        S.nota('tabor', T(tit0 + i, 4), .1, 0, .42)
    S.nota('bells', T(tit0), 4.0, 62, 1.0, True)
    S.nota('bells', T(tit0, 3), 3.0, 69, .75)
    S.nota('bells', T(tit0 + 2), 3.0, 66, .7)

    # --- 9. Schede: tema più leggero, dinamica che cala
    n = ch0 - sch0
    colpo(sch0, 2)
    colpo(sc['9b']['da'], 1)
    if fest:
        mels = FB[:3] + [FB_CLOS] + saltella(V4_VOLO[:2])
        rads = FB_R[:3] + [50] + V4_VOLO_R[:2]
    else:
        mels = TS[4:8] + V4_VOLO[:2]
        rads = TS_R[4:8] + V4_VOLO_R[:2]
    mels, rads = ciclo(mels, n), ciclo(rads, n)
    S.mel('rec_alto', sch0, mels, .62, legato=leg, esatto_primo=True)
    S.mel('psal', sch0, mels, .5)
    S.mel('fl_viella', sch0, terza(mels), .4, legato=leg)
    S.espr('fl_viella', T(sch0), 78)
    accomp(sch0, rads, .45)
    for i in range(int(n)):
        v = .45 - .15 * i / max(1, n - 1)
        if fest:
            danza(sch0 + i, 1, v * .9)
        else:
            S.nota('frL', T(sch0 + i, 1), .1, 0, v)
            S.nota('frS', T(sch0 + i, 3), .1, 0, v * .75)

    # --- 10. Chiusura: cadenza alla dominante, accordo finale di re maggiore sul colpo
    n = int(bar_fin - ch0)
    colpo(ch0, 2)
    colpo(bar_fin, 4)
    melc = CH4_F if fest else CH4
    S.mel('rec_sop', ch0, melc, .8, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', ch0, melc, .62, legato=leg, esatto_primo=True)
    S.mel('psal', ch0, melc, .55)
    S.mel('fl_viella' if fest else 'rec_ten', ch0, terza(melc), .6, legato=leg)
    S.bordone('fl_organo', ch0, bar_fin, [50, 57, 62, 66], .6)
    S.rampa('fl_organo', T(ch0), T(bar_fin), 70, 110)
    accomp(ch0, CH4_R, .55)
    for i in range(n - 1):
        if fest:
            danza(ch0 + i, 1, .55)
        else:
            S.nota('frL', T(ch0 + i, 1), .1, 0, .5)
            S.nota('frL', T(ch0 + i, 3), .1, 0, .45)
            S.nota('tamb', T(ch0 + i, 2), .1, 0, .38)
            S.nota('tamb', T(ch0 + i, 4), .1, 0, .38)
    rullo(bar_fin - 1, bar_fin, .25, .95)
    S.nota('timp_roll', T(bar_fin - 1), B, 0, .85)
    for st, notes, v in [('rec_sop', [74], .9), ('rec_alto', [66], .8), ('psal', [62, 66, 69, 74], .8),
                         ('harp', [38, 50, 57, 62, 66], .9), ('lute', [50, 57, 62], .8), ('bells', [62, 66], 1.0)]:
        for m in notes:
            S.nota(st, T(bar_fin), .45, m, v, True)
    return S, colpi, dict(tump=tump, urto=urto, titolo=tit0, finale=bar_fin)


# ------------------------------------------------------------------ versione 5 (6/12/2026)
# Giovanni ha giudicato «pessima» la v4 serena e ha chiesto una musica ALLEGRA e MEDIEVALE con il
# flauto e il tabor tra gli strumenti principali, sulla scaletta da 2 minuti (51 battute più la coda).
# La v5 è una danza alla maniera del «flauto e tamburo» dei giullari: il flauto dolce soprano canta
# sempre in primo piano, il tabor (tamburo a corda con la cordiera) batte il ritmo di saltarello su
# ogni movimento (lunga e breve), il salterio e il liuto raddoppiano e accompagnano, il tamburello
# accende i tempi deboli. Re maggiore, armonia su primo, quarto e quinto grado, nessun bordone grave.
G_A = [[(L3, 74), (S3, 76), (L3, 78), (S3, 79), (L3, 81), (S3, 79), (L3, 78), (S3, 76)],
       [(L3, 78), (S3, 76), (L3, 74), (S3, 76), (L3, 78), (S3, 79), (1, 81)],
       [(L3, 83), (S3, 81), (L3, 79), (S3, 78), (L3, 76), (S3, 78), (L3, 79), (S3, 76)],
       [(L3, 78), (S3, 76), (L3, 74), (S3, 73), (2, 74)],
       [(L3, 81), (S3, 83), (L3, 81), (S3, 79), (L3, 78), (S3, 79), (L3, 81), (S3, 78)],
       [(L3, 79), (S3, 78), (L3, 76), (S3, 74), (1, 76), (L3, 73), (S3, 69)],
       [(L3, 74), (S3, 76), (L3, 78), (S3, 79), (L3, 81), (S3, 78), (L3, 79), (S3, 76)],
       [(L3, 76), (S3, 74), (L3, 73), (S3, 76), (2, 74)]]
G_A_R = [50, 50, 55, 50, 57, 55, 50, 50]
G_B = [[(1, 78), (1, 79), (1, 81), (1, 78)], [(1, 79), (1, 76), (2, 74)],
       [(1, 76), (1, 78), (1, 79), (1, 76)], [(1, 78), (1, 76), (2, 74)]]
G_B_R = [50, 55, 52, 50]
G_FAN = [[(1, 74), (.5, 74), (.5, 78), (1, 81), (1, 78)], [(1, 79), (.5, 79), (.5, 81), (1, 83), (1, 79)],
         [(1, 78), (1, 79), (2, 81)], [(2, 86), (1, 81), (1, 78)]]
G_FAN_R = [50, 55, 57, 50]
G_CRESC = [[(L3, 74), (S3, 76), (L3, 78), (S3, 79), (L3, 81), (S3, 83), (L3, 85), (S3, 86)]]
G_CH = [[(L3, 81), (S3, 79), (L3, 78), (S3, 76), (L3, 74), (S3, 76), (L3, 78), (S3, 79)],
        [(L3, 81), (S3, 83), (L3, 81), (S3, 79), (L3, 78), (S3, 76), (1, 73)],
        [(L3, 74), (S3, 76), (L3, 78), (S3, 76), (1, 73), (1, 76)]]
G_CH_R = [50, 55, 57]


def componi_v5(P, sc, bar_fin):
    S = Partitura()
    colpi = []
    tump = sc['1']['da'] + float(sc['1']['sinc'].split('@')[1])
    tit0, sch0, ch0 = sc['8a']['da'], sc['9a']['da'], sc['10']['da']
    leg = .84                                    # note di danza, un poco staccate

    def colpo(bar, liv):
        colpi.append((bar, liv))

    def terza(battute):
        return [[(d, dia(m, -2, MAG) if m else 0) for d, m in bt] for bt in battute]

    def ciclo_mel(mel, rad, da, n):
        k = int(n)
        return [mel[(da + i) % len(mel)] for i in range(k)], [rad[(da + i) % len(rad)] for i in range(k)]

    def accomp(bar, radici, v, arpa_on=True):
        """Liuto in ritmo di saltarello e arpa sui tempi forti, che seguono l'armonia."""
        for i, r in enumerate(radici):
            x = bar + i
            t3, t5 = dia(r, 2, MAG), dia(r, 4, MAG)
            for bt in range(4):
                S.nota('lute', T(x, 1 + bt), Q * L3 * .95, r if bt % 2 == 0 else t5, v * (1 if bt % 2 == 0 else .8))
                S.nota('lute', T(x, 1 + bt + L3), Q * S3 * .95, t3 + 12, v * .6)
            if arpa_on:
                S.nota('harp', T(x, 1), B * .9, r - 12, v * .85)
                S.nota('harp', T(x, 3), B * .45, t5, v * .6)

    def tabor(bar, n, v, tamb=True, cornice=False):
        """Il tabor del giullare: lunga e breve su ogni movimento, accento sull'1 e sul 3."""
        for b in range(int(n)):
            x = bar + b
            for bt in range(4):
                acc = 1.0 if bt == 0 else (.85 if bt == 2 else .7)
                S.nota('tabor', T(x, 1 + bt), .1, 0, v * acc)
                S.nota('tabor_ns', T(x, 1 + bt + L3), .1, 0, v * .55)
                if tamb and bt % 2 == 1:
                    S.nota('tamb', T(x, 1 + bt), .1, 0, v * .5)
            if cornice:
                S.nota('frL', T(x, 1), .1, 0, v * .8)
                S.nota('frS', T(x, 3), .1, 0, v * .6)

    def rullo(bar_da, bar_a, v0, v1, st='tabor', passo=0.125):
        t0, t1 = T(bar_da), T(bar_a)
        n = int(round((t1 - t0) / (Q * passo)))
        for k in range(n):
            S.nota(st, t0 + k * Q * passo, .05, 0, v0 + (v1 - v0) * k / max(1, n - 1))

    def flauto(bar, mel, v, salterio=None, viella=None):
        S.mel('rec_sop', bar, mel, v, legato=leg)
        if salterio:
            S.mel('psal', bar, mel, salterio)
        if viella:
            S.mel('rec_alto', bar, terza(mel), viella, legato=leg)

    # --- TUMP: colpo, arpeggio di re maggiore e richiamo del tabor, il flauto attacca in levare
    colpo(tump, 3)
    for k, m in enumerate([50, 57, 62, 66, 69]):
        S.nota('harp', T(tump) + k * 0.035, 1.5 * B, m, .7 - .04 * k, True)
    S.nota('bells', T(tump), 3.0, 62, .65, True)
    for bt, v in [(3, .5), (3 + L3, .35), (4, .6), (4 + L3, .45)]:
        S.nota('tabor', T(tump, bt), .1, 0, v)
    S.mel('rec_sop', tump, [[(2, 0), (L3, 69), (S3, 71), (L3, 73), (S3, 71)]], .55, legato=leg)

    # --- 2. Volo toscano: il flauto entra con il tema e il tabor in ritmo di saltarello
    v2, n = sc['2']['da'], sc['2']['n']
    colpo(v2, 1)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    flauto(v2, mel, .66)
    accomp(v2, rad, .4, arpa_on=True)
    tabor(v2, n, .5, tamb=False)

    # --- 3. Palermo: tema intero con il salterio e il tamburello, festa di corte
    p0, n = sc['3']['da'], sc['3']['n']
    colpo(p0, 1)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    flauto(p0, mel, .72, salterio=.5, viella=.38)
    accomp(p0, rad, .5)
    tabor(p0, n, .58, cornice=True)

    # --- 3b e 3c. Schede di Federico II: frase cantabile più leggera, il tabor si alleggerisce
    s0 = sc['3b']['da']
    n = sc['3b']['n'] + sc['3c']['n']
    colpo(s0, 1)
    colpo(sc['3c']['da'], 1)
    mel, rad = ciclo_mel(G_B, G_B_R, 0, n)
    S.mel('rec_alto', s0, mel, .6)
    S.mel('psal', s0, mel, .42)
    accomp(s0, rad, .38)
    for b in range(int(n)):
        S.nota('tabor_ns', T(s0 + b, 1), .1, 0, .45)
        S.nota('tabor_ns', T(s0 + b, 3), .1, 0, .38)
        S.nota('tamb', T(s0 + b, 2), .1, 0, .25)
        S.nota('tamb', T(s0 + b, 4), .1, 0, .25)

    # --- 4. Lucca: il tema torna e cresce, il tabor sale fino al rullo che apre la battaglia
    l0, n = sc['4']['da'], sc['4']['n']
    colpo(l0, 2)
    S.nota('bells', T(l0), 3.0, 62, .7, True)
    S.nota('bells', T(l0, 3), 3.0, 69, .55)
    mel, rad = ciclo_mel(G_A, G_A_R, 4, n)
    flauto(l0, mel, .7, salterio=.45)
    for i in range(int(n)):
        v = .45 + .2 * i / max(1, n - 1)
        accomp(l0 + i, [rad[i]], v)
        tabor(l0 + i, 1, .5 + .2 * i / max(1, n - 1), cornice=i >= n / 2)
    rullo(l0 + n - .5, l0 + n, .3, .8)

    # --- 5. Battaglia: fanfara del flauto e della ciaramella, marcia del tabor, urto sulla 4ª battuta
    b0, n = sc['5']['da'], sc['5']['n']
    urto = b0 + 3
    colpo(b0, 3)
    colpo(urto, 4)
    S.mel('rec_sop', b0, G_FAN, .8)
    S.mel('fl_ciaramella', b0, G_FAN, .62)
    S.mel('psal', b0, G_FAN, .55)
    S.mel('rec_alto', b0, terza(G_FAN), .55)
    accomp(b0, G_FAN_R, .6)
    for b in range(int(urto - b0) - 1):
        x = b0 + b
        for bt in (1, 2, 3, 4):
            S.nota('tabor', T(x, bt), .1, 0, .75 if bt in (1, 3) else .6)
            S.nota('tabor', T(x, bt + .5), .1, 0, .45)
        S.nota('frL', T(x, 1), .1, 0, .7)
    rullo(urto - 1, urto, .3, .95)
    S.nota('timp_roll', T(urto - 1), B, 0, .8)
    for m, v in [(62, 1.0), (66, .75), (69, .7)]:
        S.nota('bells', T(urto), 4.0, m, v, True)
    S.bordone('fl_organo', urto, b0 + n, [50, 57, 62, 66], .55)
    S.espr('fl_organo', T(urto), 80)
    S.rampa('fl_organo', T(urto, 3), T(b0 + n), 80, 30)
    tabor(urto, 1, .7, cornice=True)

    # --- 6. Termini: la danza riparte sul mare, prima la frase cantabile, poi il tema
    t0, n = sc['6']['da'], sc['6']['n']
    colpo(t0, 1)
    meb, rab = ciclo_mel(G_B, G_B_R, 0, 2)
    S.mel('rec_sop', t0, meb, .6)
    S.mel('psal', t0, meb, .4)
    accomp(t0, rab, .4)
    tabor(t0, 2, .42, tamb=False)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n - 2)
    flauto(t0 + 2, mel, .66, salterio=.4)
    accomp(t0 + 2, rad, .45)
    tabor(t0 + 2, n - 2, .52)

    # --- 7. Lavoro: danza piena, uno stacco su ogni scena, crescendo verso il titolo
    lav0 = sc['7a']['da']
    n = tit0 - lav0
    colpo(lav0, 1)
    for k in ('7b', '7d', '7e'):
        if k in sc:
            S.nota('frS', T(sc[k]['da']), .1, 0, .55, True)
    mel, rad = ciclo_mel(G_A, G_A_R, 4, n - 1)
    flauto(lav0, mel + G_CRESC, .7, salterio=.45, viella=.4)
    accomp(lav0, rad + [57], .5)
    tabor(lav0, n, .6, cornice=True)
    S.bordone('fl_organo', tit0 - 1, tit0, [57, 61, 64], .45)
    S.rampa('fl_organo', T(tit0 - 1), T(tit0), 35, 95)
    rullo(tit0 - 1, tit0, .2, .85)

    # --- 8. Titolo e riprese del gioco: il tema a pieno ensemble, campane
    n = sch0 - tit0
    colpo(tit0, 4)
    for k in ('8b', '8c'):
        colpo(sc[k]['da'], 2)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    S.mel('rec_sop', tit0, mel, .9, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', tit0, mel, .55, legato=leg, esatto_primo=True)
    S.mel('psal', tit0, mel, .6)
    S.mel('rec_alto', tit0, terza(mel), .55, legato=leg)
    S.bordone('fl_organo', tit0, sch0, [50, 57, 62, 66], .5)
    S.espr('fl_organo', T(tit0), 85)
    accomp(tit0, rad, .6)
    tabor(tit0, n, .72, cornice=True)
    S.nota('bells', T(tit0), 4.0, 62, 1.0, True)
    S.nota('bells', T(tit0, 3), 3.0, 69, .75)
    S.nota('bells', T(tit0 + 2), 3.0, 66, .7)

    # --- 9. Schede della Modalità scuola: frase cantabile, il tabor cala
    n = ch0 - sch0
    colpo(sch0, 2)
    colpo(sc['9b']['da'], 1)
    mel, rad = ciclo_mel(G_B, G_B_R, 0, n)
    S.mel('rec_sop', sch0, mel, .62, esatto_primo=True)
    S.mel('psal', sch0, mel, .45)
    S.mel('rec_alto', sch0, terza(mel), .4)
    accomp(sch0, rad, .42)
    for i in range(int(n)):
        tabor(sch0 + i, 1, .48 - .1 * i / max(1, n - 1), tamb=i % 2 == 0)

    # --- 10. Chiusura: ultima corsa della danza e accordo finale di re maggiore sul colpo
    n = int(bar_fin - ch0)
    colpo(ch0, 2)
    colpo(bar_fin, 4)
    S.mel('rec_sop', ch0, G_CH, .82, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', ch0, G_CH, .55, legato=leg, esatto_primo=True)
    S.mel('psal', ch0, G_CH, .55)
    S.mel('rec_alto', ch0, terza(G_CH), .55, legato=leg)
    S.bordone('fl_organo', ch0, bar_fin, [50, 57, 62, 66], .5)
    S.rampa('fl_organo', T(ch0), T(bar_fin), 60, 105)
    accomp(ch0, G_CH_R, .55)
    tabor(ch0, n - 1, .65, cornice=True)
    rullo(bar_fin - 1, bar_fin, .25, .95)
    S.nota('timp_roll', T(bar_fin - 1), B, 0, .8)
    for st, notes, v in [('rec_sop', [74], .9), ('rec_alto', [66], .8), ('psal', [62, 66, 69, 74], .8),
                         ('harp', [38, 50, 57, 62, 66], .9), ('lute', [50, 57, 62], .8), ('bells', [62, 66], 1.0)]:
        for m in notes:
            S.nota(st, T(bar_fin), .45, m, v, True)
    return S, colpi, dict(tump=tump, urto=urto, titolo=tit0, finale=bar_fin)


def componi_v6(P, sc, bar_fin):
    S = Partitura()
    colpi = []
    tump = sc['1']['da'] + float(sc['1']['sinc'].split('@')[1])
    tit0, sch0, ch0 = sc['8a']['da'], sc['9a']['da'], sc['10']['da']
    leg = .84                                    # note di danza, un poco staccate

    def colpo(bar, liv):
        colpi.append((bar, liv))

    def terza(battute):
        return [[(d, dia(m, -2, MAG) if m else 0) for d, m in bt] for bt in battute]

    def ciclo_mel(mel, rad, da, n):
        k = int(n)
        return [mel[(da + i) % len(mel)] for i in range(k)], [rad[(da + i) % len(rad)] for i in range(k)]

    def accomp(bar, radici, v, arpa_on=True):
        """Flauto tenore staccato in ritmo di saltarello e flauto basso sui tempi forti (v6: niente corde)."""
        for i, r in enumerate(radici):
            x = bar + i
            base = r + 12
            q5 = dia(base, 4, MAG)
            q5 = q5 - 12 if q5 - 12 >= 60 else q5
            t3 = dia(base, 2, MAG)
            for bt in range(4):
                S.nota('ten_stac', T(x, 1 + bt), Q * L3 * .9, base if bt % 2 == 0 else q5, v * (1 if bt % 2 == 0 else .8))
                S.nota('ten_stac', T(x, 1 + bt + L3), Q * S3 * .9, t3, v * .55)
            if arpa_on:
                S.nota('bas_stac', T(x, 1), B * .4, r, v * .9)
                S.nota('bas_stac', T(x, 3), B * .3, dia(r, 4, MAG), v * .65)

    def tabor(bar, n, v, tamb=True, cornice=False):
        """Il tabor del giullare: lunga e breve su ogni movimento, accento sull'1 e sul 3."""
        for b in range(int(n)):
            x = bar + b
            for bt in range(4):
                acc = 1.0 if bt == 0 else (.85 if bt == 2 else .7)
                S.nota('tabor', T(x, 1 + bt), .1, 0, v * acc)
                S.nota('tabor_ns', T(x, 1 + bt + L3), .1, 0, v * .55)
                if tamb and bt % 2 == 1:
                    S.nota('tamb', T(x, 1 + bt), .1, 0, v * .5)
            if cornice:
                S.nota('frL', T(x, 1), .1, 0, v * .8)
                S.nota('frS', T(x, 3), .1, 0, v * .6)

    def rullo(bar_da, bar_a, v0, v1, st='tabor', passo=0.125):
        t0, t1 = T(bar_da), T(bar_a)
        n = int(round((t1 - t0) / (Q * passo)))
        for k in range(n):
            S.nota(st, t0 + k * Q * passo, .05, 0, v0 + (v1 - v0) * k / max(1, n - 1))

    def flauto(bar, mel, v, salterio=None, viella=None):
        S.mel('rec_sop', bar, mel, v, legato=leg)
        if salterio:
            S.mel('psal', bar, mel, salterio)
        if viella:
            S.mel('rec_alto', bar, terza(mel), viella, legato=leg)

    # --- TUMP: colpo, arpeggio di re maggiore e richiamo del tabor, il flauto attacca in levare
    colpo(tump, 3)
    for k, m in enumerate([50, 57, 62, 66, 69]):
        S.nota('harp', T(tump) + k * 0.035, 1.5 * B, m, .7 - .04 * k, True)
    S.nota('bells', T(tump), 3.0, 62, .65, True)
    for bt, v in [(3, .5), (3 + L3, .35), (4, .6), (4 + L3, .45)]:
        S.nota('tabor', T(tump, bt), .1, 0, v)
    S.mel('rec_sop', tump, [[(2, 0), (L3, 69), (S3, 71), (L3, 73), (S3, 71)]], .55, legato=leg)

    # --- 2. Volo toscano: il flauto entra con il tema e il tabor in ritmo di saltarello
    v2, n = sc['2']['da'], sc['2']['n']
    colpo(v2, 1)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    flauto(v2, mel, .66)
    accomp(v2, rad, .4, arpa_on=True)
    tabor(v2, n, .5, tamb=False)

    # --- 3. Palermo: tema intero con il salterio e il tamburello, festa di corte
    p0, n = sc['3']['da'], sc['3']['n']
    colpo(p0, 1)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    flauto(p0, mel, .72, salterio=.5, viella=.38)
    accomp(p0, rad, .5)
    tabor(p0, n, .58, cornice=True)

    # --- 3b e 3c. Schede di Federico II: frase cantabile più leggera, il tabor si alleggerisce
    s0 = sc['3b']['da']
    n = sc['3b']['n'] + sc['3c']['n']
    colpo(s0, 1)
    colpo(sc['3c']['da'], 1)
    mel, rad = ciclo_mel(G_B, G_B_R, 0, n)
    S.mel('rec_alto', s0, mel, .6)
    S.mel('psal', s0, mel, .42)
    accomp(s0, rad, .38)
    for b in range(int(n)):
        S.nota('tabor_ns', T(s0 + b, 1), .1, 0, .45)
        S.nota('tabor_ns', T(s0 + b, 3), .1, 0, .38)
        S.nota('tamb', T(s0 + b, 2), .1, 0, .25)
        S.nota('tamb', T(s0 + b, 4), .1, 0, .25)

    # --- 4. Lucca: il tema torna e cresce, il tabor sale fino al rullo che apre la battaglia
    l0, n = sc['4']['da'], sc['4']['n']
    colpo(l0, 2)
    S.nota('bells', T(l0), 3.0, 62, .7, True)
    S.nota('bells', T(l0, 3), 3.0, 69, .55)
    mel, rad = ciclo_mel(G_A, G_A_R, 4, n)
    flauto(l0, mel, .7, salterio=.45)
    for i in range(int(n)):
        v = .45 + .2 * i / max(1, n - 1)
        accomp(l0 + i, [rad[i]], v)
        tabor(l0 + i, 1, .5 + .2 * i / max(1, n - 1), cornice=i >= n / 2)
    rullo(l0 + n - .5, l0 + n, .3, .8)

    # --- 5. Battaglia: fanfara del flauto e della ciaramella, marcia del tabor, urto sulla 4ª battuta
    b0, n = sc['5']['da'], sc['5']['n']
    urto = b0 + 3
    colpo(b0, 3)
    colpo(urto, 4)
    S.mel('rec_sop', b0, G_FAN, .8)
    S.mel('fl_ciaramella', b0, G_FAN, .62)
    S.mel('psal', b0, G_FAN, .55)
    S.mel('rec_alto', b0, terza(G_FAN), .55)
    accomp(b0, G_FAN_R, .6)
    for b in range(int(urto - b0) - 1):
        x = b0 + b
        for bt in (1, 2, 3, 4):
            S.nota('tabor', T(x, bt), .1, 0, .75 if bt in (1, 3) else .6)
            S.nota('tabor', T(x, bt + .5), .1, 0, .45)
        S.nota('frL', T(x, 1), .1, 0, .7)
    rullo(urto - 1, urto, .3, .95)
    S.nota('timp_roll', T(urto - 1), B, 0, .8)
    for m, v in [(62, 1.0), (66, .75), (69, .7)]:
        S.nota('bells', T(urto), 4.0, m, v, True)
    S.bordone('fl_organo', urto, b0 + n, [50, 57, 62, 66], .55)
    S.espr('fl_organo', T(urto), 80)
    S.rampa('fl_organo', T(urto, 3), T(b0 + n), 80, 30)
    tabor(urto, 1, .7, cornice=True)

    # --- 6. Termini: la danza riparte sul mare, prima la frase cantabile, poi il tema
    t0, n = sc['6']['da'], sc['6']['n']
    colpo(t0, 1)
    meb, rab = ciclo_mel(G_B, G_B_R, 0, 2)
    S.mel('rec_sop', t0, meb, .6)
    S.mel('psal', t0, meb, .4)
    accomp(t0, rab, .4)
    tabor(t0, 2, .42, tamb=False)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n - 2)
    flauto(t0 + 2, mel, .66, salterio=.4)
    accomp(t0 + 2, rad, .45)
    tabor(t0 + 2, n - 2, .52)

    # --- 7. Lavoro: danza piena, uno stacco su ogni scena, crescendo verso il titolo
    lav0 = sc['7a']['da']
    n = tit0 - lav0
    colpo(lav0, 1)
    for k in ('7b', '7d', '7e'):
        if k in sc:
            S.nota('frS', T(sc[k]['da']), .1, 0, .55, True)
    mel, rad = ciclo_mel(G_A, G_A_R, 4, n - 1)
    flauto(lav0, mel + G_CRESC, .7, salterio=.45, viella=.4)
    accomp(lav0, rad + [57], .5)
    tabor(lav0, n, .6, cornice=True)
    S.bordone('fl_organo', tit0 - 1, tit0, [57, 61, 64], .45)
    S.rampa('fl_organo', T(tit0 - 1), T(tit0), 35, 95)
    rullo(tit0 - 1, tit0, .2, .85)

    # --- 8. Titolo e riprese del gioco: il tema a pieno ensemble, campane
    n = sch0 - tit0
    colpo(tit0, 4)
    for k in ('8b', '8c'):
        colpo(sc[k]['da'], 2)
    mel, rad = ciclo_mel(G_A, G_A_R, 0, n)
    S.mel('rec_sop', tit0, mel, .9, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', tit0, mel, .55, legato=leg, esatto_primo=True)
    S.mel('psal', tit0, mel, .6)
    S.mel('rec_alto', tit0, terza(mel), .55, legato=leg)
    S.bordone('fl_organo', tit0, sch0, [50, 57, 62, 66], .5)
    S.espr('fl_organo', T(tit0), 85)
    accomp(tit0, rad, .6)
    tabor(tit0, n, .72, cornice=True)
    S.nota('bells', T(tit0), 4.0, 62, 1.0, True)
    S.nota('bells', T(tit0, 3), 3.0, 69, .75)
    S.nota('bells', T(tit0 + 2), 3.0, 66, .7)

    # --- 9. Schede della Modalità scuola: frase cantabile, il tabor cala
    n = ch0 - sch0
    colpo(sch0, 2)
    colpo(sc['9b']['da'], 1)
    mel, rad = ciclo_mel(G_B, G_B_R, 0, n)
    S.mel('rec_sop', sch0, mel, .62, esatto_primo=True)
    S.mel('psal', sch0, mel, .45)
    S.mel('rec_alto', sch0, terza(mel), .4)
    accomp(sch0, rad, .42)
    for i in range(int(n)):
        tabor(sch0 + i, 1, .48 - .1 * i / max(1, n - 1), tamb=i % 2 == 0)

    # --- 10. Chiusura: ultima corsa della danza e accordo finale di re maggiore sul colpo
    n = int(bar_fin - ch0)
    colpo(ch0, 2)
    colpo(bar_fin, 4)
    S.mel('rec_sop', ch0, G_CH, .82, legato=leg, esatto_primo=True)
    S.mel('fl_ciaramella', ch0, G_CH, .55, legato=leg, esatto_primo=True)
    S.mel('psal', ch0, G_CH, .55)
    S.mel('rec_alto', ch0, terza(G_CH), .55, legato=leg)
    S.bordone('fl_organo', ch0, bar_fin, [50, 57, 62, 66], .5)
    S.rampa('fl_organo', T(ch0), T(bar_fin), 60, 105)
    accomp(ch0, G_CH_R, .55)
    tabor(ch0, n - 1, .65, cornice=True)
    rullo(bar_fin - 1, bar_fin, .25, .95)
    S.nota('timp_roll', T(bar_fin - 1), B, 0, .8)
    for st, notes, v in [('rec_sop', [74], .9), ('rec_alto', [66], .8), ('psal', [62, 66, 69, 74], .8),
                         ('harp', [38, 50, 57, 62, 66], .9), ('lute', [50, 57, 62], .8), ('bells', [62, 66], 1.0)]:
        for m in notes:
            S.nota(st, T(bar_fin), .45, m, v, True)
    senza_corde(S)
    return S, colpi, dict(tump=tump, urto=urto, titolo=tit0, finale=bar_fin)

def senza_corde(S):
    """Versione 6 (7/12/2026): Giovanni ha chiesto di togliere gli strumenti a corda e di non usare il
    pianoforte né i suoi antenati. Il salterio sparisce, l'arpa e il liuto passano ai flauti dolci
    staccati (basso sotto il do centrale, tenore sopra), il bordone dell'organo ai flauti dolci tenuti."""
    nuovi = []
    for e in S.ev:
        st, m = e[0], e[3]
        if st == 'psal':
            continue
        if st in ('harp', 'lute'):
            if m < 45:
                continue
            e = [('bas_stac' if m < 60 else 'ten_stac')] + e[1:]
        elif st == 'fl_organo':
            e = [('fl_basso' if m < 60 else 'fl_tenore')] + e[1:]
        nuovi.append(e)
    S.ev = nuovi
    cc = S.cc.pop('fl_organo', None)
    if cc:
        S.cc['fl_basso'] = list(cc)
        S.cc['fl_tenore'] = list(cc)
    S.cc.pop('psal', None)
    for st in ('harp', 'lute'):
        S.cc.pop(st, None)


# ------------------------------------------------------------------ strumenti
# Versione 3 (2/12/2026): tutti gli strumenti vengono da registrazioni vere. Il soundfont FluidR3_GM
# non si usa più: la viella è un violino solista, la ghironda unisce violino solista e viole, la
# ciaramella è un oboe, la bombarda un oboe nel registro grave raddoppiato dal fagotto, la cornamusa
# unisce fagotto e oboe sui bordoni, l'organetto è l'organo rinascimentale della VCSL.
# Le cartelle che cominciano con «VSCO:» appartengono a VSCO 2 Community Edition (CC0).
V = 'Aerophones/Edge-blown Aerophones/'
W = 'VSCO:Woodwinds/'
CAMPIONI = {   # nome: (cartelle, tipo, coda in s, panoramica, mandata di riverbero)
    'rec_sop': ([V + 'Baroque Soprano Recorder/Sustain'], 'sus', .10, .30, .30),
    'rec_alto': ([V + 'Baroque Alto Recorder/SusVib'], 'sus', .12, -.20, .32),
    'rec_ten': ([V + 'Baroque Tenor Recorder/SusVib'], 'sus', .14, -.35, .34),
    'psal': (['Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck'], 'pizz', 1.6, .45, .30),
    'harp': (['Chordophones/Composite Chordophones/Folk Harp'], 'pizz', 2.4, -.45, .32),
    'lute': (['Chordophones/Composite Chordophones/Strumstick/Finger'], 'pizz', 1.4, .15, .26),
    'bells': (['Idiophones/Struck Idiophones/Tubular Bells 1'], 'campana', 6.0, 0.0, .50),
    'fl_viella': (['VSCO:Strings/Solo Violin/Arco Vib'], 'legato', .22, .22, .30),
    'fl_ghironda': (['VSCO:Strings/Solo Violin/Arco Vib'], 'sus', .35, -.08, .32),
    'ghironda_viole': (['VSCO:Strings/Viola Section/susvib'], 'sus', .35, -.12, .34),
    'fl_ciaramella': ([W + 'Oboe/Sus'], 'sus', .10, .10, .28),
    'fl_bombarda': ([W + 'Oboe/Sus'], 'sus', .10, -.25, .28),
    'bombarda_fagotto': ([W + 'Bassoon/sus'], 'sus', .10, -.28, .30),
    'fl_cornamusa': ([W + 'Bassoon/sus', W + 'Oboe/Sus'], 'sus', .25, -.18, .30),
    'fl_organo': ([V + "Renaissance Organ/8'"], 'sus', .35, 0.0, .42),
    'ten_stac': ([V + 'Baroque Tenor Recorder/Staccato'], 'pizz', .15, .2, .28),
    'bas_stac': ([V + 'Baroque Bass Recorder/Staccato'], 'pizz', .2, -.25, .30),
    'fl_tenore': ([V + 'Baroque Tenor Recorder/Sustain'], 'sus', .14, .12, .38),
    'fl_basso': ([V + 'Baroque Bass Recorder/Sustain'], 'sus', .2, -.12, .40),
}
M = 'Membranophones/Struck Membranophones/'
PERC = {   # nome: (cartella, filtro sul nome del file, panoramica, mandata)
    'frL': (M + 'Frame Drum', r'HDrumL_Hit_', -.1, .30),
    'frS': (M + 'Frame Drum', r'HDrumS_Hit_', .15, .28),
    'frM': (M + 'Frame Drum', r'HDrumL_HitMuted', -.1, .30),
    'tabor': (M + 'Snare Drum, Rope Tension/Low', r'_sn_', .05, .28),
    'tabor_ns': (M + 'Snare Drum, Rope Tension/Low', r'_ns_', .05, .28),
    'darb': (M + 'Darbuka', r'hit', .3, .26),
    'bd': (M + 'Bass Drum 2', r'bassdrum_hit', 0, .34),
    'bd_roll': (M + 'Bass Drum 2', r'bassdrum_cresc_short', 0, .34),
    'timp': (M + 'Timpani 1/Hit', r'Timpani1_', 0, .38),
    'timp_roll': (M + 'Timpani 1/Roll', r'Timpani1_Roll_v5', 0, .38),
    'tamb': ('Idiophones/Struck Idiophones/Tambourine 1', r'Tamb1_Hit', .35, .30),
}
# raddoppi: ogni nota dello strumento a sinistra genera una nota dello strumento a destra
RADDOPPI = {
    'fl_bombarda': ('bombarda_fagotto', -12, .6),     # il fagotto all'ottava inferiore
}
LIVELLI = {   # livello RMS (dBFS) del tratto attivo di ogni traccia prima del missaggio
    'rec_sop': -21, 'rec_alto': -21, 'rec_ten': -22, 'psal': -25, 'harp': -24, 'lute': -25, 'bells': -24,
    'frL': -25, 'frS': -28, 'frM': -29, 'tabor': -28, 'tabor_ns': -29, 'darb': -29, 'bd': -25, 'bd_roll': -27,
    'timp': -24, 'timp_roll': -27, 'tamb': -31,
    'fl_viella': -23, 'fl_ghironda': -30, 'ghironda_viole': -34, 'fl_organo': -30, 'fl_cornamusa': -27,
    'fl_ciaramella': -22, 'fl_bombarda': -25, 'bombarda_fagotto': -30, 'colpi': -14,
    'ten_stac': -26, 'bas_stac': -25, 'fl_tenore': -29, 'fl_basso': -28,
}
# profondità sul palco (0 davanti, 1 in fondo): più profondo = più riverbero e meno acuti
PROFONDITA = {'fl_organo': .8, 'bells': .9, 'bd': .7, 'bd_roll': .7, 'timp': .7, 'timp_roll': .7,
              'frL': .5, 'frS': .5, 'frM': .5, 'tabor': .5, 'tabor_ns': .5, 'darb': .5, 'tamb': .5,
              'fl_ghironda': .3, 'ghironda_viole': .45, 'fl_cornamusa': .4, 'harp': .3, 'lute': .2,
              'psal': .25, 'bombarda_fagotto': .35, 'ten_stac': .2, 'bas_stac': .3, 'fl_tenore': .55,
              'fl_basso': .6}
NOTE = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
RADICI = {}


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


def cartella(c):
    if c.startswith('VSCO:'):
        return os.path.join(RADICI['vsco'], c[5:])
    return os.path.join(RADICI['vcsl'], c)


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


_into = {}


def intonazione_file(p):
    if p not in _into:
        _into[p] = intonazione(carica(p))
    return _into[p]


def intonazione(y):
    import librosa
    x = y[:int(1.5 * SR), 0].astype(np.float32)
    x = librosa.resample(x, orig_sr=SR, target_sr=22050)
    f0, vf, _ = librosa.pyin(x, fmin=30, fmax=2500, sr=22050, frame_length=4096)
    f0 = f0[vf] if vf.any() else f0[~np.isnan(f0)]
    if len(f0) < 3:
        return None
    return float(librosa.hz_to_midi(np.median(f0)))


class Banca:
    def __init__(self, nome):
        cartelle, self.tipo, self.coda, self.pan, self.rev = CAMPIONI[nome]
        self.voci = []      # (midi, livello, percorso)
        for c in cartelle:
            d = cartella(c)
            for f in sorted(os.listdir(d)):
                if not f.lower().endswith('.wav'):
                    continue
                fn = midi_dal_nome(f)
                if fn is None:
                    continue
                p = os.path.join(d, f)
                m = fn
                if self.tipo != 'campana':
                    det = intonazione_file(p)
                    if det is not None:
                        k = round((det - fn) / 12.0)
                        base = fn + 12 * k
                        if abs(det - base) < 0.6:
                            m = det
                self.voci.append((m, livello_dal_nome(f), p))
        print('  %s: %d campioni, estensione %.1f-%.1f' % (nome, len(self.voci), min(v[0] for v in self.voci),
                                                            max(v[0] for v in self.voci)), flush=True)

    def scegli(self, m, vel):
        """Prima l'altezza più vicina, poi, tra i campioni di quell'altezza, la dinamica."""
        dist = min(abs(v[0] - m) for v in self.voci)
        vicini = [v for v in self.voci if abs(v[0] - m) <= dist + 0.6]
        livelli = sorted(set(v[1] for v in vicini))
        liv = livelli[min(len(livelli) - 1, int(vel * len(livelli)))]
        cand = [v for v in vicini if v[1] == liv]
        return cand[RNG.integers(len(cand))]


def intona(y, rapporto):
    if abs(rapporto - 1) < 1e-4:
        return y
    n = int(len(y) / rapporto)
    idx = np.arange(n) * rapporto
    out = np.empty((n, 2), dtype=np.float32)
    for c in range(2):
        out[:, c] = np.interp(idx, np.arange(len(y)), y[:, c])
    return out


# Vibrato ridotto: la viella si suonava con un vibrato appena accennato e la ghironda, mossa da
# una ruota, non ne ha. Si misura l'altezza del campione istante per istante e si toglie una parte
# dell'oscillazione (0 = vibrato intatto, 1 = suono fermo), lasciando intatto il timbro registrato.
APPIANA = {'fl_viella': 0.55, 'fl_ghironda': 0.9, 'ghironda_viole': 0.9}
_appiani = {}


def appiana(p, m_nom, k):
    chiave = (p, k)
    if chiave in _appiani:
        return _appiani[chiave]
    import librosa
    y = carica(p)
    x = librosa.resample(y[:, 0].astype(np.float32), orig_sr=SR, target_sr=22050)
    hop = 256
    f0, vf, _ = librosa.pyin(x, fmin=librosa.midi_to_hz(m_nom - 7), fmax=librosa.midi_to_hz(m_nom + 7),
                             sr=22050, frame_length=2048, hop_length=hop)
    ok = vf & ~np.isnan(f0)
    if ok.sum() < 10:
        _appiani[chiave] = (y, m_nom)
        return _appiani[chiave]
    mid = float(librosa.hz_to_midi(np.median(f0[ok])))
    dev = np.zeros(len(f0))
    dev[ok] = librosa.hz_to_midi(f0[ok]) - mid
    tf = np.arange(len(f0)) * hop / 22050.0
    dev = np.interp(tf, tf[ok], dev[ok])
    dev = np.convolve(np.pad(dev, 3, mode='edge'), np.ones(7) / 7, mode='valid')
    dev = np.clip(dev, -1.0, 1.0)
    ds = np.interp(np.arange(len(y)) / SR, tf, dev)
    y2 = leggi(y, 0, -k * ds)
    _appiani[chiave] = (y2, mid)
    return _appiani[chiave]


def deriva(n, passo, sigma, rng):
    """Curva lenta e irregolare (interpolazione di valori casuali ogni «passo» secondi)."""
    k = max(2, int(n / (passo * SR)) + 2)
    v = rng.normal(0, sigma, k)
    v = np.convolve(np.pad(v, 1, mode='edge'), [.25, .5, .25], mode='valid')
    return np.interp(np.arange(n), np.linspace(0, n, k), v)


def sostenuto(y, durata, rng):
    """Allunga un suono tenuto oltre la durata del campione: si salta più volte all'interno
    della parte stabile, allineando la forma d'onda e incrociando 0,1 s, come un arco che cambia."""
    need = int(durata * SR) + int(0.3 * SR)
    if len(y) >= need:
        return y
    w = int(0.05 * SR)
    nf = len(y) // w
    env = np.sqrt((y[:nf * w] ** 2).mean(axis=1).reshape(nf, w).mean(axis=1))
    pieni = np.where(env > env.max() * 0.35)[0]
    s0 = int(min((pieni[0] * w) + 0.35 * SR, len(y) * 0.3))
    s1 = int(pieni[-1] * w - 0.25 * SR)
    F, P = int(0.1 * SR), 1200
    if s1 - s0 < int(1.0 * SR):
        reps = need // len(y) + 1
        return np.vstack([y] * reps)
    mono = y.mean(axis=1)
    k = int(rng.uniform(max(s0 + F, s1 - 1.2 * SR), s1 - F))
    parti = [y[:k]]
    tot = k
    while tot < need:
        coda = parti[-1][-F:].mean(axis=1) if len(parti[-1]) >= F else mono[k - F:k]
        j = int(rng.uniform(s0, max(s0 + 1, s1 - 1.0 * SR - F - P)))
        corr = np.correlate(mono[j:j + F + P], coda, 'valid')
        j += int(np.argmax(corr))
        w = np.linspace(0, 1, F)[:, None]
        parti[-1] = parti[-1].copy()
        parti[-1][-F:] = parti[-1][-F:] * (1 - w) + y[j:j + F] * w
        k2 = int(rng.uniform(min(j + F + 0.8 * SR, s1 - 1), s1))
        parti.append(y[j + F:k2])
        tot += k2 - j - F
    return np.vstack(parti)


def leggi(y, inizio, altezze_rel):
    """Legge il campione a velocità variabile: altezze_rel è lo scarto in semitoni, campione per campione."""
    rate = 2.0 ** (altezze_rel / 12.0)
    idx = inizio + np.concatenate([[0.0], np.cumsum(rate[:-1])])
    n = int(np.searchsorted(idx, len(y) - 2))
    idx = idx[:n]
    out = np.empty((n, 2), dtype=np.float32)
    base = np.arange(len(y))
    for c in range(2):
        out[:, c] = np.interp(idx, base, y[:, c])
    return out


def pan_stereo(x, p, prof=0.0):
    """Panoramica a potenza costante con un piccolo ritardo interaurale (fino a 0,45 ms)."""
    a = (p + 1) * math.pi / 4
    out = x * np.array([math.cos(a), math.sin(a)], dtype=np.float32) * math.sqrt(2)
    d = int(round(abs(p) * 0.00045 * SR))
    if d:
        c = 1 if p < 0 else 0                    # si ritarda il canale lontano
        out[:, c] = np.concatenate([np.zeros(d, np.float32), out[:-d, c]])
    if prof > 0:                                 # lontananza: acuti un po' smorzati
        from scipy.signal import butter, sosfiltfilt
        sos = butter(1, 9000 - 5000 * prof, 'low', fs=SR, output='sos')
        out = (out * (1 - .5 * prof) + sosfiltfilt(sos, out, axis=0) * .5 * prof).astype(np.float32)
    return out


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
PERC_NOMI = ('fr', 'tab', 'darb', 'bd', 'timp', 'tamb')
_scarto_lento = {}


def umanizza(ev):
    """Scarti di tempo e di dinamica nota per nota (mai sui colpi sincronizzati, che sono «esatti»).
    Per gli strumenti melodici lo scarto unisce una componente lenta, propria del musicista che
    anticipa o ritarda di qualche millesimo per un'intera frase, e una componente nota per nota."""
    st, t, d, m, v, esatto = ev
    if not esatto:
        if st.startswith(PERC_NOMI):
            t += float(np.clip(RNG.normal(0, 0.004), -0.008, 0.008))
            v *= float(RNG.uniform(0.92, 1.06))
        else:
            if st not in _scarto_lento:
                _scarto_lento[st] = (RNG.uniform(0, 6.28), RNG.uniform(0.04, 0.09))
            fase, fr = _scarto_lento[st]
            lento = 0.005 * math.sin(fase + fr * t * 2 * math.pi)
            t += float(np.clip(lento + RNG.normal(0, 0.006), -0.015, 0.015))
            v *= float(RNG.uniform(0.9, 1.07))
    return st, max(0.0, t), d, m, min(1.0, v)


def rendi_campioni(nome, eventi, banca, N, t_fin):
    out = np.zeros((N, 2), dtype=np.float32)
    eventi = sorted(eventi, key=lambda e: e[1])
    legato = banca.tipo == 'legato'
    archi = 'viella' in nome or 'ghironda' in nome
    for i, (st, t, d, m, v) in enumerate(eventi):
        mm, liv, p = banca.scegli(m, v)
        y = carica(p)
        if nome in APPIANA:
            y, mm = appiana(p, mm, APPIANA[nome])
        if banca.tipo in ('sus', 'legato'):
            # legatura: la nota successiva comincia subito dopo e ha altezza diversa
            prec = eventi[i - 1] if i > 0 else None
            succ = eventi[i + 1] if i + 1 < len(eventi) else None
            lega_in = legato and prec is not None and 0 <= t - (prec[1] + prec[2]) < 0.1 and \
                round(prec[3]) != round(m) and prec[1] < t - 0.05
            lega_out = legato and succ is not None and 0 <= succ[1] - (t + d) < 0.1 and round(succ[3]) != round(m)
            coda = 0.05 if lega_out else banca.coda
            fine = (succ[1] + 0.05) if lega_out else (t + d + coda)
            L = int((fine - t) * SR)
            inizio = int(0.07 * SR) if lega_in else 0           # nella legatura si salta l'attacco dell'arco
            y = sostenuto(y, (L + inizio) / SR * 1.1 + 0.2, RNG)
            # altezza istante per istante: scarto dal campione, deriva lenta, portamento leggero
            rel = np.full(L, m - mm, dtype=np.float64)
            rel += deriva(L, 0.3, 0.035 if archi else 0.02, RNG)
            if lega_in and abs(prec[3] - m) <= 5 and RNG.random() < 0.45:
                g = int(RNG.uniform(0.035, 0.07) * SR)
                g = min(g, L)
                u = np.linspace(0, 1, g)
                rel[:g] += (prec[3] - m) * (1 - u) ** 2
            z = leggi(y, inizio, rel)
            L = len(z)
            z = z.copy()
            if lega_in:
                f = min(L, int(0.04 * SR))
                z[:f] *= np.sin(np.linspace(0, math.pi / 2, f))[:, None]
            # arco che respira: piccolo gonfiarsi del suono nelle note lunghe e oscillazione irregolare
            tt = np.arange(L) / SR
            if d > 0.9:
                z *= (1 + 0.07 * np.sin(np.pi * np.clip(tt / max(d, 1e-3), 0, 1)))[:, None]
            if archi:
                z *= (1 + deriva(L, 0.15, 0.05, RNG))[:, None]
            r = min(L, int(coda * SR))
            if r > 0:
                z[L - r:] *= (np.linspace(1, 0, r) ** (1.0 if lega_out else 1.5))[:, None]
            y = z
        else:
            y = intona(y, 2 ** ((m - mm) / 12.0))
            L = min(len(y), int((d + banca.coda) * SR))
            y = y[:L].copy()
            r = min(L, int(0.25 * SR))
            y[L - r:] *= np.linspace(1, 0, r)[:, None]
        y = y * (v ** 1.6)
        i0 = int(round(t * SR))
        if t < t_fin - 1e-3 and t + len(y) / SR > t_fin and not (abs(t - t_fin) < 1e-3):
            k = int((t_fin - t) * SR)
            f = min(k, int(0.012 * SR))
            y = y[:k].copy()
            y[k - f:] *= np.linspace(1, 0, f)[:, None]
        i1 = min(N, i0 + len(y))
        if i1 > i0:
            out[i0:i1] += y[:i1 - i0]
    return out


def espressione(punti, N):
    """Curva di espressione (come il controllo 11): ogni valore vale fino al successivo, 100 prima del
    primo; guadagno (valore/127)^2, levigato su 30 ms."""
    if not punti:
        return None
    punti = sorted(punti)
    t = np.array([p[0] for p in punti])
    v = np.array([p[1] for p in punti], dtype=np.float64)
    k = np.searchsorted(t, np.arange(N) / SR, side='right') - 1
    g = np.where(k >= 0, v[np.clip(k, 0, None)], 100.0)
    from scipy.ndimage import uniform_filter1d
    g = uniform_filter1d(g, int(0.03 * SR))
    return ((g / 127.0) ** 2).astype(np.float32)[:, None]


def ronzio_ghironda(x, cc, N):
    """Ronzio del ponticello mobile (la «trompette»): il suono stesso del bordone fa vibrare il
    ponticello, che batte sul legno a ogni spinta della ruota. Il ronzio si ricava dal bordone
    registrato, reso ruvido e scandito sui movimenti con piccole irregolarità."""
    from scipy.signal import butter, sosfiltfilt
    hp = butter(2, 700, 'high', fs=SR, output='sos')
    b = sosfiltfilt(hp, x, axis=0)
    s = np.abs(b).max() + 1e-9
    r = np.tanh(8 * b / s) - np.tanh(2 * b / s) * .5
    r = sosfiltfilt(butter(2, [900, 5200], 'band', fs=SR, output='sos'), r, axis=0)
    inv = np.zeros(N, np.float32)
    passo = Q / 2
    k = 0
    while k * passo < N / SR:
        t0 = k * passo + RNG.normal(0, 0.008)
        forte = 1.0 if k % 8 == 0 else (.8 if k % 4 == 0 else (.55 if k % 2 == 0 else .3))
        a = forte * RNG.uniform(0.6, 1.0) * (RNG.random() > 0.12)
        i0 = int(max(0, t0) * SR)
        n = int(0.09 * SR)
        e = a * np.exp(-np.arange(n) / (0.035 * SR)) * np.minimum(1, np.arange(n) / (0.004 * SR))
        i1 = min(N, i0 + n)
        inv[i0:i1] = np.maximum(inv[i0:i1], e[:i1 - i0])
        k += 1
    att = np.abs(x).mean(axis=1)
    w = int(0.05 * SR)
    att = np.convolve(att, np.ones(w) / w, mode='same')
    att = att / (att.max() + 1e-9)
    if cc is not None:          # il ronzio cresce con la spinta della ruota
        att = att * np.clip((cc[:, 0] - 0.25) / 0.6, 0, 1.2)
    out = r * (inv * att)[:, None]
    return out.astype(np.float32) * (rms_attivo(x) / (rms_attivo(out) + 1e-9)) * 10 ** (-17 / 20)


# versione 4: i colpi restano gli stessi, con il rimbombo grave e la cordiera del tabor più morbidi
MORBIDO = {'rimbombo': 0.9, 'tabor': .35}
SCELTE_V2 = {}     # (strumento, istante) -> campione usato dalla v2 per lo stesso colpo


def rendi_perc(radice, nome, eventi, N, scelte=None):
    cart, filtro, pan, rev = PERC[nome]
    d = os.path.join(radice, cart)
    files = [os.path.join(d, f) for f in sorted(os.listdir(d)) if re.search(filtro, f) and f.endswith('.wav')]
    liv = sorted(set(livello_dal_nome(os.path.basename(f)) for f in files))
    out = np.zeros((N, 2), dtype=np.float32)
    for st, t, dd, m, v in eventi:
        l = liv[min(len(liv) - 1, int(v * len(liv)))]
        cand = [f for f in files if livello_dal_nome(os.path.basename(f)) == l] or files
        f = (scelte or {}).get((nome, round(t, 3)))
        f = os.path.join(radice, f) if f else cand[RNG.integers(len(cand))]
        y = carica(f, perc=True) * (v ** 1.4)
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
            out += rendi_perc(radice, k, e, N, SCELTE_V2) * {'bd': 1.0, 'timp': .8, 'frL': .6, 'tabor': MORBIDO['tabor']}[k]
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
        out[i0:i1] += (s[:i1 - i0, None] * MORBIDO['rimbombo']).astype(np.float32)
    return out


def ir_chiesa(percorso):
    """Risposta all'impulso registrata (OpenAIR): si toglie il suono diretto, che è già nella
    traccia asciutta, e si tengono le prime riflessioni e la coda della navata."""
    ir, sr = sf.read(percorso, always_2d=True, dtype='float64')
    ir = ir[:, :2] if ir.shape[1] >= 2 else np.repeat(ir, 2, axis=1)
    if sr != SR:
        g = gcd(SR, sr)
        ir = resample_poly(ir, SR // g, sr // g, axis=0)
    pk = int(np.argmax(np.abs(ir).max(axis=1)))
    ir = ir[pk:].copy()
    f = int(0.006 * SR)
    ir[:f] *= np.linspace(0, 1, f)[:, None] ** 2
    e = np.abs(ir).max(axis=1)
    fine = len(e) - int(np.argmax(e[::-1] > e.max() * 10 ** (-70 / 20)))
    ir = ir[:fine]
    k = int(0.15 * SR)
    ir[-k:] *= np.linspace(1, 0, k)[:, None]
    return (ir / np.sqrt((ir ** 2).sum() / 2)).astype(np.float32)


def picchi_veri(x):
    """Picco «vero» (true peak) con sovracampionamento 4x, campione per campione."""
    up = np.abs(resample_poly(x, 4, 1, axis=0)).max(axis=1)
    n = len(x)
    up = up[:n * 4].reshape(-1, 4).max(axis=1) if len(up) >= n * 4 else np.pad(up, (0, n * 4 - len(up))).reshape(-1, 4).max(axis=1)
    return up


def limitatore(x, tetto_db):
    """Limitatore a guadagno anticipato senza ritardo (lavoro fuori tempo reale): il guadagno
    scende qualche millesimo prima del picco e risale dolcemente, sicché i colpi restano al loro posto.
    Ogni filtro di minimo copre la finestra della media che lo segue, quindi il guadagno finale non
    supera mai quello richiesto dal picco."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    tetto = 10 ** (tetto_db / 20)
    g0 = np.minimum(1.0, tetto / (picchi_veri(x) + 1e-12))
    a = int(0.005 * SR)
    g = uniform_filter1d(minimum_filter1d(g0, 2 * a + 1), a)
    w = int(0.04 * SR)
    g = uniform_filter1d(minimum_filter1d(g, w), w // 2)
    return (x * g[:, None]).astype(np.float32)


def compressore(x, soglia_db=-20, rapporto=1.6, finestra=0.06, rilascio=0.3):
    """Compressione dolce del bus, con inviluppo RMS centrato (nessuno spostamento dei transitori)."""
    e = (x ** 2).mean(axis=1)
    w = int(finestra * SR)
    e = np.sqrt(np.convolve(e, np.ones(w) / w, mode='same') + 1e-12)
    db = 20 * np.log10(e)
    rid = np.maximum(0, db - soglia_db) * (1 - 1 / rapporto)
    al = math.exp(-1 / (rilascio * SR))
    rid = lfilter([1 - al], [1, -al], rid)
    rid = np.maximum(rid, lfilter([1 - al], [1, -al], rid[::-1])[::-1])
    return (x * (10 ** (-rid / 20))[:, None]).astype(np.float32)


def campana_eq(x, f0, guad_db, q):
    """Equalizzatore a campana (RBJ), applicato a fase zero."""
    from scipy.signal import sosfiltfilt
    A = 10 ** (guad_db / 2 / 40)
    w0 = 2 * math.pi * f0 / SR
    al = math.sin(w0) / (2 * q)
    b = [1 + al * A, -2 * math.cos(w0), 1 - al * A]
    a = [1 + al / A, -2 * math.cos(w0), 1 - al / A]
    sos = np.array([[b[0] / a[0], b[1] / a[0], b[2] / a[0], 1, a[1] / a[0], a[2] / a[0]]])
    # a fase zero il filtro agisce due volte: si dimezza il guadagno
    return sosfiltfilt(sos, x, axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vcsl', required=True)
    ap.add_argument('--vsco', default='')
    ap.add_argument('--ir', required=True, help='risposta all\'impulso della chiesa per l\'ensemble')
    ap.add_argument('--ir2', help='risposta all\'impulso più lontana per colpi e campane')
    ap.add_argument('--colpi-v2', help='campioni dei colpi usati dalla v2 (scelte_colpi_v2.json)')
    ap.add_argument('--proposta', default='A')
    ap.add_argument('--nome', default=None)
    ap.add_argument('--out', default='out')
    a = ap.parse_args()
    RADICI['vcsl'], RADICI['vsco'] = a.vcsl, a.vsco
    if a.colpi_v2:      # i colpi usano gli stessi campioni della v2, sicché cadono identici
        import json
        for nome_p, t, f, v in json.load(open(a.colpi_v2)):
            SCELTE_V2[(nome_p, round(t, 3))] = f
        print('Campioni dei colpi della v2:', len(SCELTE_V2), flush=True)
    os.makedirs(a.out, exist_ok=True)
    sc, bar_fin = leggi_scene()
    if a.proposta == 'G':              # versione 5, allegra (6/12/2026)
        MORBIDO.update(rimbombo=0.55, tabor=.3)
        LIVELLI.update({'rec_sop': -19, 'tabor': -24, 'tabor_ns': -27, 'tamb': -30})
        S, colpi, rif = componi_v5(a.proposta, sc, bar_fin)
    elif a.proposta == 'H':            # versione 6, solo fiati e percussioni (7/12/2026)
        MORBIDO.update(rimbombo=0.55, tabor=.3)
        LIVELLI.update({'rec_sop': -19, 'tabor': -24, 'tabor_ns': -27, 'tamb': -30})
        S, colpi, rif = componi_v6(a.proposta, sc, bar_fin)
    elif a.proposta in ('S', 'F'):     # versione 4, serena o festosa
        MORBIDO.update(rimbombo=0.55, tabor=.2)
        S, colpi, rif = componi_v4(a.proposta, sc, bar_fin)
    else:
        S, colpi, rif = componi(a.proposta, sc, bar_fin)
    t_fin = T(bar_fin)
    dur = t_fin + 5.84
    N = int(round(dur * SR))
    print('Proposta %s: %d note, colpo finale a %.3f s, durata %.2f s' % (a.proposta, len(S.ev), t_fin, dur), flush=True)
    per = {}
    for e in S.ev:
        e2 = umanizza(e)
        per.setdefault(e[0], []).append(e2)
        if e[0] in RADDOPPI:
            dst, tr, k = RADDOPPI[e[0]]
            st, t, d, m, v = e2
            per.setdefault(dst, []).append((dst, t + RNG.normal(0, 0.004), d, m + tr, v * k))
    tracce = {}
    for nome, ev in sorted(per.items()):
        print('Resa di', nome, len(ev), 'note', flush=True)
        if nome == 'fl_ghironda':          # corda acuta (la) al violino, corda grave (re) alle viole
            alte = [e for e in ev if e[3] >= 55]
            basse = [('ghironda_viole',) + tuple(e[1:]) for e in ev if e[3] < 55]
            x = rendi_campioni(nome, alte, Banca(nome), N, t_fin)
            xb = rendi_campioni('ghironda_viole', basse, Banca('ghironda_viole'), N, t_fin)
            x = x + xb * (rms_attivo(x) / rms_attivo(xb)) * 0.9
            pan, rev = CAMPIONI[nome][3], CAMPIONI[nome][4]
        elif nome in CAMPIONI:
            x = rendi_campioni(nome, ev, Banca(nome), N, t_fin)
            pan, rev = CAMPIONI[nome][3], CAMPIONI[nome][4]
        elif nome in PERC:
            x = rendi_perc(a.vcsl, nome, ev, N)
            k = int(t_fin * SR)
            x[k:] = 0
            pan, rev = PERC[nome][2], PERC[nome][3]
        else:
            raise SystemExit('strumento senza campioni: ' + nome)
        cc = espressione(S.cc.get(nome, []), N)
        if cc is not None:
            x = x * cc
        if nome == 'fl_ghironda':
            x = x * (1 + deriva(N, 0.4, 0.04, RNG))[:, None].astype(np.float32)   # ruota non perfettamente regolare
            x = x + ronzio_ghironda(x, cc, N)
        g = 10 ** (LIVELLI[nome] / 20) / rms_attivo(x)
        tracce[nome] = (pan_stereo(x * g, pan, PROFONDITA.get(nome, 0.0)), rev * (1 + .6 * PROFONDITA.get(nome, 0.0)))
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
    print('Riverbero a convoluzione (chiesa di pietra, OpenAIR)...', flush=True)
    sala = ir_chiesa(a.ir)
    grande = ir_chiesa(a.ir2 or a.ir)
    print('  coda della risposta: %.2f s e %.2f s' % (len(sala) / SR, len(grande) / SR), flush=True)
    from scipy.signal import butter, sosfiltfilt as sosfilt   # filtri a fase zero: nessun ritardo sui colpi
    hp_rev = butter(2, 110, 'high', fs=SR, output='sos')
    hp_mix = butter(4, 32, 'high', fs=SR, output='sos')
    mix = secco.astype(np.float64)
    for c in range(2):
        mix[:, c] += 0.60 * sosfilt(hp_rev, fftconvolve(manda[:, c], sala[:, c])[:N])
        mix[:, c] += 0.62 * sosfilt(hp_rev, fftconvolve(manda_grande[:, c], grande[:, c])[:N])
        mix[:, c] = sosfilt(hp_mix, mix[:, c])
    # equalizzazione leggera: meno durezza nella zona 2,5-4 kHz e un filo d'aria sopra i 10 kHz
    mix = campana_eq(mix, 3200, -1.5, 0.9)
    mix = campana_eq(mix, 250, -0.8, 0.8)
    # dissolvenza dolcissima degli ultimi 0,4 s della coda per non troncare il riverbero
    f = int(0.4 * SR)
    mix[-f:] *= np.linspace(1, 0, f)[:, None]
    mix = mix.astype(np.float32)
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(mix.astype(np.float64))
    mix *= 10 ** ((-20.0 - lufs) / 20)
    mix = compressore(mix, soglia_db=-24, rapporto=1.6)
    guad = 0.0
    for giro in range(4):                       # volume a -16 LUFS e picco vero sotto -1,5 dBTP
        lufs = meter.integrated_loudness(mix.astype(np.float64))
        y = limitatore(mix * 10 ** ((-16.0 - lufs + guad) / 20), -1.8)
        l2 = meter.integrated_loudness(y.astype(np.float64))
        guad += -16.0 - l2
        if abs(-16.0 - l2) < 0.05:
            break
    tp = 20 * np.log10(picchi_veri(y).max())
    print('Volume integrato %.2f LUFS, picco vero %.2f dBTP' % (l2, tp), flush=True)
    nome = a.nome or 'Duecento - sigla nuova %s v3' % ('A (Cantiga)' if a.proposta == 'A' else 'B (Estampida)')
    wav = os.path.join(a.out, nome + '.wav')
    sf.write(wav, y, SR, subtype='PCM_16')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', wav, '-c:a', 'libmp3lame', '-b:a', '256k',
                    os.path.join(a.out, nome + '.mp3')], check=True)
    import json
    json.dump(dict(proposta=a.proposta, bpm=BPM, battuta=B, colpi=[(b, l, round(T(b), 4)) for b, l in colpi],
                   riferimenti={k: round(T(v), 4) for k, v in rif.items()}, durata=dur,
                   lufs=round(l2, 2), picco_vero_dbtp=round(float(tp), 2)),
              open(os.path.join(a.out, nome + ' - colpi.json'), 'w'), indent=1)
    print('Scritto', wav)


if __name__ == '__main__':
    main()
