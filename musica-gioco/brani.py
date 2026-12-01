# -*- coding: utf-8 -*-
"""
Musiche di sottofondo del gioco «Duecento» (1/12/2026).

Sette brani calmi, composti nota per nota da regole modali (modi ecclesiastici, bordoni,
quarte parallele come nell'organum) e resi con campioni registrati di strumenti acustici
della Versilian Community Sample Library (licenza CC0): flauti dolci soprano, contralto,
tenore e basso, salterio ad arco e pizzicato, arpa popolare, strumstick (liuto),
organo rinascimentale (registro di 8 piedi, usato come organo portativo), campanelle a mano
e tamburo a cornice. Non si usano soundfont generici né suoni di sintesi.

Uso:
    python brani.py --vcsl CARTELLA_VCSL --brano 1 --out CARTELLA [--prova]

Con --prova lo script compone soltanto e stampa la partitura in sintesi (non servono campioni).
I file prodotti sono a -24 LUFS integrati con picco vero sotto -3 dBTP.
"""
import argparse
import json
import math
import os
import subprocess
import sys

import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
SR = 44100

# ------------------------------------------------------------------ modi
MODI = {
    'dorico': [0, 2, 3, 5, 7, 9, 10],
    'frigio': [0, 1, 3, 5, 7, 8, 10],
    'ionico': [0, 2, 4, 5, 7, 9, 11],
    'misolidio': [0, 2, 4, 5, 7, 9, 10],
    'eolio': [0, 2, 3, 5, 7, 8, 10],
}

RITMI = {
    3: [([3], 3), ([2, 1], 4), ([1, 1, 1], 2), ([1.5, .5, 1], 3), ([1, 2], 3), ([2, .5, .5], 2), ([1, .5, .5, 1], 1)],
    4: [([4], 2), ([2, 2], 4), ([2, 1, 1], 3), ([1, 1, 2], 3), ([3, 1], 3), ([1.5, .5, 2], 3), ([1, 1, 1, 1], 1),
        ([2, .5, .5, 1], 2), ([1.5, .5, 1, 1], 2)],
    6: [([3, 3], 4), ([2, 1, 3], 4), ([3, 2, 1], 3), ([2, 1, 2, 1], 3), ([6], 1), ([3, 1, 1, 1], 2), ([1, 1, 1, 3], 2)],
}
CADENZE = {3: [[1, 2], [3], [2, 1]], 4: [[1, 3], [2, 2], [4]], 6: [[3, 3], [2, 1, 3], [6]]}
# arpa: (movimento, indice della nota dell'accordo) - 0 radice grave, 1 quinta, 2 ottava, 3 decima, 4 quinta acuta
ARPE = {
    3: [[(0, 0), (1, 1), (2, 2)], [(0, 0), (1, 2), (2, 1)], [(0, 0), (1.5, 1)], [(0, 0), (0, 1)],
        [(0, 0), (1, 1), (1.5, 2), (2, 3)], [(0, 0), (1, 1), (2, 4)]],
    4: [[(0, 0), (1, 1), (2, 2), (3, 1)], [(0, 0), (2, 1)], [(0, 0), (1, 1), (2, 2), (3, 3)],
        [(0, 0), (.5, 1), (1, 2), (2, 1)], [(0, 0), (0, 1), (2, 2)], [(0, 0), (1.5, 1), (3, 2)]],
    6: [[(0, 0), (2, 1), (3, 2), (5, 1)], [(0, 0), (3, 1)], [(0, 0), (1, 1), (2, 2), (3, 4), (4, 2), (5, 1)],
        [(0, 0), (0, 1), (3, 2)]],
}
LIUTO = {
    3: [[(0, 0), (1, 1), (2, 2)], [(0, 0), (1, 1), (1.5, 2), (2, 1)], [(0, 0), (2, 1)]],
    4: [[(0, 0), (1, 1), (2, 2), (3, 1)], [(0, 0), (.5, 1), (1, 2), (2, 0), (2.5, 1), (3, 2)],
        [(0, 0), (1, 1), (1.5, 1), (2, 2), (3, 1)]],
    6: [[(0, 0), (1, 1), (2, 2), (3, 0), (4, 1), (5, 2)], [(0, 0), (2, 1), (3, 2), (5, 1)], [(0, 0), (3, 1), (4, 2)]],
}


class Brano:
    def __init__(self, num, nome, titolo, bpm, metro, tonica, modo, centri, durata, seme):
        self.num, self.nome, self.titolo = num, nome, titolo
        self.bpm, self.metro, self.tonica = bpm, metro, tonica
        self.sc = MODI[modo]
        self.modo = modo
        self.centri = centri            # gradi ammessi come centri di accordo (0 = finalis)
        self.durata = durata
        self.q = 60.0 / bpm
        self.rng = np.random.default_rng(seme)
        self.ev = []                     # [strumento, t (s), durata (s), midi, vel, attacco (s)]
        self.sezioni = []

    # --- scale
    def m(self, d):
        return self.tonica + 12 * (d // 7) + self.sc[d % 7]

    def pcs(self, c):
        r = self.m(c)
        return {r % 12, (r + 7) % 12, self.m(c + 2) % 12}

    def T(self, beat):
        return beat * self.q

    def nota(self, st, beat, dur, midi, v, att=0.0):
        self.ev.append([st, self.T(beat), dur * self.q, int(midi), float(v), att])

    # --- melodie (in gradi rispetto alla finalis)
    def scegli_ritmo(self, dens):
        pool = RITMI[self.metro]
        w = np.array([p[1] * (len(p[0]) ** dens) for p in pool], float)
        return list(pool[self.rng.choice(len(pool), p=w / w.sum())][0])

    def frase(self, centri, inizio, fine, dens=-0.3, lo=-3, hi=9):
        rng = self.rng
        cur, ult = inizio, 0
        battute = []
        for i, c in enumerate(centri):
            bt = []
            if i == len(centri) - 1:
                rit = list(CADENZE[self.metro][rng.integers(len(CADENZE[self.metro]))])
                k = len(rit) - 1
                lato = 1 if cur > fine else (-1 if cur < fine else (1 if rng.random() < .6 else -1))
                for j, d in enumerate(rit[:-1]):
                    bt.append((d, fine + lato * (k - j)))
                bt.append((rit[-1], fine))
                cur = fine
                battute.append(bt)
                continue
            rit = self.scegli_ritmo(dens)
            for j, d in enumerate(rit):
                if j == 0:
                    cand = [x for x in range(cur - 5, cur + 6) if lo <= x <= hi and self.m(x) % 12 in self.pcs(c)]
                    if not cand:
                        cand = [cur]
                    w = np.array([math.exp(-abs(x - cur) / 1.6) * (0.5 if x == cur else 1) for x in cand])
                    x = int(cand[rng.choice(len(cand), p=w / w.sum())])
                else:
                    if abs(ult) >= 2 and rng.random() < .7:
                        passo = -int(np.sign(ult))
                    else:
                        passo = int(rng.choice([-1, 1, -2, 2, 0], p=[.36, .36, .1, .1, .08]))
                    x = cur + passo
                    if x < lo or x > hi:
                        x = cur - passo
                ult = x - cur
                bt.append((d, x))
                cur = x
            battute.append(bt)
        return dict(centri=list(centri), battute=battute)

    def varia(self, fr, quanto=0.5):
        rng = self.rng
        out = []
        n = len(fr['battute'])
        for i, bt in enumerate(fr['battute']):
            bt = list(bt)
            if i < n - 1 and rng.random() < quanto:
                op = rng.integers(3)
                if op == 0:      # fioritura: una nota lunga diventa nota, volta e ritorno
                    lunghe = [k for k, (d, x) in enumerate(bt) if d >= 2]
                    if lunghe:
                        k = lunghe[rng.integers(len(lunghe))]
                        d, x = bt[k]
                        s = 1 if rng.random() < .5 else -1
                        bt[k:k + 1] = [(d - 1, x), (.5, x + s), (.5, x)]
                elif op == 1:    # nota di volta su un tempo debole
                    deboli = [k for k in range(1, len(bt))]
                    if deboli:
                        k = deboli[rng.integers(len(deboli))]
                        d, x = bt[k]
                        bt[k] = (d, x + (1 if rng.random() < .5 else -1))
                else:            # ritmo nuovo con le stesse note di appoggio
                    rit = self.scegli_ritmo(-0.2)
                    note = [x for d, x in bt]
                    bt = [(d, note[min(j, len(note) - 1)] if j < len(note) else note[-1] + (1 if j % 2 else -1))
                          for j, d in enumerate(rit)]
            out.append(bt)
        return dict(centri=fr['centri'], battute=out)

    # --- tessiture
    def adatta(self, fr, ambito):
        lo, hi = ambito
        note = [self.m(x) for bt in fr['battute'] for d, x in bt]
        meglio, ott = None, 0
        for o in range(-3, 4):
            fuori = sum(1 for y in note if y + 12 * o < lo or y + 12 * o > hi)
            dist = abs(np.mean(note) + 12 * o - (lo + hi) / 2)
            k = (fuori, dist)
            if meglio is None or k < meglio:
                meglio, ott = k, o
        return 12 * ott

    def suona(self, st, b0, fr, v, ambito, legato=.95, att=0.0, scarto=0, contro=None):
        """Suona una frase dalla battuta b0; contro = (strumento, vel, ambito) per la voce in quarte parallele."""
        tr = self.adatta(fr, ambito) + scarto
        pos = b0 * self.metro
        tutte = [(d, x) for bt in fr['battute'] for d, x in bt]
        for k, (d, x) in enumerate(tutte):
            acc = 1.06 if abs(pos % self.metro) < 1e-6 else 1.0
            ultima = k == len(tutte) - 1
            dd = d * (legato if not ultima else 0.85)
            self.nota(st, pos, dd, self.m(x) + tr, v * acc * (0.9 if ultima else 1), att)
            if contro:
                cst, cv, camb = contro
                y = x - 3
                if (self.m(x) - self.m(y)) % 12 == 6:
                    y = x - 4
                if k == 0 or ultima:
                    y = x - 7 if rng_bool(self.rng, .5) else x - 4
                yy = self.m(y) + tr
                while yy < camb[0]:
                    yy += 12
                while yy > camb[1]:
                    yy -= 12
                self.nota(cst, pos, dd, yy, cv * acc, att)
            pos += d

    # --- accompagnamenti
    def accordo(self, c, base):
        r = self.m(c)
        while r - 12 >= base:
            r -= 12
        while r < base:
            r += 12
        t = self.m(c + 2)
        while t < r + 12:
            t += 12
        return [r, r + 7, r + 12, t, r + 19]

    def arpa(self, st, b0, centri, v, base=40, schema=None, durata_nota=2.0):
        for i, c in enumerate(centri):
            sch = schema if schema is not None else ARPE[self.metro][self.rng.integers(len(ARPE[self.metro]))]
            acc = self.accordo(c, base)
            for mv, idx in sch:
                self.nota(st, (b0 + i) * self.metro + mv, durata_nota, acc[idx], v * (1.12 if mv == 0 else 1))

    def liuto(self, st, b0, centri, v, base=50, schema=None):
        sch = schema if schema is not None else LIUTO[self.metro][self.rng.integers(len(LIUTO[self.metro]))]
        for i, c in enumerate(centri):
            acc = self.accordo(c, base)
            for mv, idx in sch:
                self.nota(st, (b0 + i) * self.metro + mv, 1.5, acc[idx], v * (1.1 if mv == 0 else .9))

    def bordone(self, st, b0, nb, v, note, blocco=4, att=1.2):
        b = b0
        while b < b0 + nb:
            n = min(blocco, b0 + nb - b)
            for x in note:
                self.nota(st, b * self.metro, n * self.metro + 0.4, x, v, att)
            b += n

    def pad(self, st, b0, centri, v, base=58, ogni=2, att=0.5):
        for i in range(0, len(centri), ogni):
            c = centri[i]
            acc = self.accordo(c, base)
            x = acc[0] if (i // ogni) % 2 == 0 else acc[1]
            self.nota(st, (b0 + i) * self.metro, ogni * self.metro * 0.98, x, v, att)

    def tamburo(self, b0, nb, v, guerra=False):
        for b in range(b0, b0 + nb):
            p = b * self.metro
            if guerra:
                for mv, st, k in [(0, 'frL', 1), (1, 'frS', .55), (1.5, 'frM', .4), (2, 'frL', .8), (3, 'frS', .55),
                                  (3.5, 'frM', .45)]:
                    self.nota(st, p + mv, .1, 0, v * k)
            elif self.metro == 3:
                self.nota('frL', p, .1, 0, v)
                self.nota('frS', p + 2, .1, 0, v * .55)
            elif self.metro == 6:
                self.nota('frL', p, .1, 0, v)
                self.nota('frS', p + 3, .1, 0, v * .6)
                if b % 2:
                    self.nota('frM', p + 5, .1, 0, v * .4)
            else:
                self.nota('frL', p, .1, 0, v)
                self.nota('frS', p + 2, .1, 0, v * .55)
                if b % 2:
                    self.nota('frM', p + 3.5, .1, 0, v * .4)


def rng_bool(rng, p):
    return rng.random() < p


# ------------------------------------------------------------------ piani dei brani
def battute_per(br, sec):
    return int(round(sec / (br.metro * br.q)))


def struttura(br, piano, mat):
    """piano: lista di sezioni; mat: frasi generate. Restituisce la battuta finale."""
    b = 0
    for sez in piano:
        tipo = sez['tipo']
        if tipo in ('intro', 'inter', 'coda'):
            nb = sez['n']
            cen = [sez.get('centri', [0, 0, br.centri[1], 0])[i % len(sez.get('centri', [0, 0, br.centri[1], 0]))]
                   for i in range(nb)]
            for k, a in sez.get('acc', {}).items():
                acc_suona(br, k, a, b, cen)
            br.sezioni.append((tipo, b, nb))
            b += nb
            continue
        frasi = [br.varia(mat[f], sez.get('varia', .45)) if sez.get('varia', .45) > 0 else mat[f] for f in sez['frasi']]
        b_ini = b
        cen_tot = []
        for fr in frasi:
            br.suona(sez['mel'], b, fr, sez['v'], AMBITI[sez['mel']], legato=sez.get('legato', .95),
                     att=sez.get('att', 0.0), contro=sez.get('contro'))
            cen_tot += fr['centri']
            b += len(fr['battute'])
        for k, a in sez.get('acc', {}).items():
            acc_suona(br, k, a, b_ini, cen_tot)
        br.sezioni.append((tipo, b_ini, b - b_ini))
    return b


def acc_suona(br, k, a, b0, cen):
    v = a['v']
    if k.startswith('arpa'):
        br.arpa('harp', b0, cen, v, base=a.get('base', 40), schema=a.get('schema'))
    elif k.startswith('salterio'):
        br.arpa('psal', b0, cen, v, base=a.get('base', 58), schema=a.get('schema'), durata_nota=1.5)
    elif k.startswith('liuto'):
        br.liuto('lute', b0, cen, v, base=a.get('base', 50), schema=a.get('schema'))
    elif k.startswith('organo'):
        br.bordone('organ', b0, len(cen), v, a['note'], blocco=a.get('blocco', 4), att=a.get('att', 1.5))
    elif k.startswith('bordone'):
        br.bordone(a.get('st', 'bpsal'), b0, len(cen), v, a['note'], blocco=a.get('blocco', 2), att=a.get('att', .8))
    elif k.startswith('pad'):
        br.pad(a.get('st', 'bpsal'), b0, cen, v, base=a.get('base', 58), ogni=a.get('ogni', 2))
    elif k.startswith('tamburo'):
        br.tamburo(b0, len(cen), v, guerra=a.get('guerra', False))
    elif k.startswith('campane'):
        for i in range(0, len(cen), a.get('ogni', 8)):
            br.nota('chime', (b0 + i) * br.metro, 4, br.m(cen[i]) + a.get('ott', 12), v)


AMBITI = {   # tessiture sonore ammesse (midi)
    'rec_sop': (74, 91), 'rec_alto': (65, 84), 'rec_ten': (60, 77), 'rec_bass': (53, 70),
    'bpsal': (59, 77), 'psal': (60, 79), 'lute': (52, 72), 'harp': (55, 79),
}


def materiali(br, centri_ap, centri_ch, centri_b, inizio=0, quinta=4, dens=-0.3):
    a = br.frase(centri_ap, inizio, quinta, dens)
    a2 = dict(centri=centri_ch, battute=a['battute'][:2] + br.frase(centri_ch[2:], a['battute'][1][-1][1], 0, dens)['battute'])
    b = br.frase(centri_b, quinta, quinta, dens, lo=0, hi=10)
    b2 = br.frase(centri_b[:2] + centri_ch[2:], quinta + 2, 0, dens, lo=0, hi=10)
    c = br.frase(centri_ap, 2, 4, dens + .2)
    c2 = dict(centri=centri_ch, battute=c['battute'][:2] + br.frase(centri_ch[2:], c['battute'][1][-1][1], 0, dens)['battute'])
    return dict(a=a, a2=a2, b=b, b2=b2, c=c, c2=c2)


def brano(num):
    if num == 1:   # Mattutino: menu
        br = Brano(1, 'mattutino', 'Mattutino', 63, 3, 62, 'dorico', [0, -1, 3, 4, 2], 205, 1201)
        mat = materiali(br, [0, 3, -1, 4], [0, -1, 3, 0], [2, 3, -1, 4])
        D3, A3 = 50, 57
        org = {'note': [D3, A3], 'v': .45}
        piano = [
            dict(tipo='intro', n=4, centri=[0], acc={'organo': org, 'arpa': dict(v=.42, schema=[(0, 0), (1, 1), (2, 2)])}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_alto', v=.5, acc={'organo': org, 'arpa': dict(v=.38)}),
            dict(tipo='inter', n=4, centri=[0, -1], acc={'arpa': dict(v=.4), 'organo': org}),
            dict(tipo='B', frasi=['c', 'c2', 'b2', 'c2'], mel='bpsal', v=.5, att=.15, legato=1.0,
                 acc={'arpa': dict(v=.36), 'organo': dict(note=[D3], v=.4)}),
            dict(tipo='A', frasi=['a', 'a2'], mel='rec_ten', v=.5, contro=('rec_bass', .32, (53, 66)),
                 acc={'arpa': dict(v=.36), 'organo': org}),
            dict(tipo='coda', n=5, centri=[0], acc={'organo': org, 'arpa': dict(v=.34, schema=[(0, 0), (1.5, 1)])}),
        ]
    elif num == 2:   # Campi di Toscana: sol misolidio in 6/8
        br = Brano(2, 'campi', 'Campi di Toscana', 160, 6, 67, 'misolidio', [0, -1, 3, 4], 245, 1202)
        mat = materiali(br, [0, 0, -1, 4], [0, 3, -1, 0], [3, 0, -1, 4], dens=-0.15)
        G2, D3 = 43, 50
        piano = [
            dict(tipo='intro', n=4, centri=[0, 0, -1, 0], acc={'liuto': dict(v=.36), 'bordone': dict(st='organ', note=[G2 + 12, D3 + 12], v=.32, blocco=4)}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_alto', v=.5, acc={'liuto': dict(v=.33), 'arpa': dict(v=.3, schema=[(0, 0), (3, 1)])}),
            dict(tipo='A', frasi=['c', 'c2'], mel='psal', v=.55, legato=1.0, acc={'arpa': dict(v=.34), 'pad': dict(v=.3)}),
            dict(tipo='inter', n=4, centri=[0, -1], acc={'liuto': dict(v=.34), 'tamburo': dict(v=.22)}),
            dict(tipo='B', frasi=['b', 'b2', 'c', 'c2'], mel='bpsal', v=.5, att=.12, legato=1.0,
                 acc={'liuto': dict(v=.32), 'tamburo': dict(v=.2), 'organo': dict(note=[G2 + 12], v=.3)}),
            dict(tipo='inter', n=4, centri=[0, 3], acc={'arpa': dict(v=.36)}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_sop', v=.42, contro=('rec_alto', .3, (65, 80)),
                 acc={'liuto': dict(v=.33), 'arpa': dict(v=.3, schema=[(0, 0), (3, 1)])}),
            dict(tipo='A', frasi=['c', 'c2'], mel='rec_ten', v=.5, acc={'arpa': dict(v=.34), 'organo': dict(note=[G2 + 12, D3 + 12], v=.3)}),
            dict(tipo='coda', n=4, centri=[0], acc={'liuto': dict(v=.3, schema=[(0, 0), (3, 1)]), 'organo': dict(note=[G2 + 12, D3 + 12], v=.3)}),
        ]
    elif num == 3:   # Lauda: fa ionico, 4/4 lento
        br = Brano(3, 'lauda', 'Lauda', 58, 4, 65, 'ionico', [0, 3, 4, 5], 240, 1203)
        mat = materiali(br, [0, 3, 0, 4], [0, 5, 4, 0], [3, 5, 3, 4])
        F2, C3 = 41, 48
        org = {'note': [F2 + 12, C3 + 12], 'v': .42}
        piano = [
            dict(tipo='intro', n=3, centri=[0], acc={'organo': org, 'campane': dict(v=.3, ogni=8)}),
            dict(tipo='A', frasi=['a', 'a2'], mel='rec_ten', v=.5, acc={'organo': org, 'arpa': dict(v=.32, schema=[(0, 0), (2, 1)])}),
            dict(tipo='A', frasi=['a', 'a2'], mel='rec_ten', v=.5, contro=('rec_bass', .34, (53, 67)),
                 acc={'organo': org, 'arpa': dict(v=.32)}),
            dict(tipo='inter', n=2, centri=[0, 3], acc={'arpa': dict(v=.36)}),
            dict(tipo='B', frasi=['b', 'b2'], mel='rec_alto', v=.48, acc={'organo': dict(note=[F2 + 12], v=.38), 'arpa': dict(v=.32)}),
            dict(tipo='B', frasi=['c', 'c2'], mel='bpsal', v=.48, att=.15, legato=1.0, acc={'arpa': dict(v=.32), 'organo': org}),
            dict(tipo='inter', n=2, centri=[0], acc={'campane': dict(v=.26, ogni=2), 'organo': org}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_alto', v=.46, contro=('rec_ten', .32, (58, 72)),
                 acc={'organo': org, 'arpa': dict(v=.3)}),
            dict(tipo='coda', n=3, centri=[0], acc={'organo': org, 'arpa': dict(v=.3, schema=[(0, 0), (2, 1)])}),
        ]
    elif num == 4:   # Il chiostro: mi frigio, 3/4 lento
        br = Brano(4, 'chiostro', 'Il chiostro', 56, 3, 64, 'frigio', [0, -1, 3, 2, 5], 245, 1204)
        mat = materiali(br, [0, -1, 3, 0], [0, 3, -1, 0], [5, 3, 2, -1], quinta=3)
        E2, B2 = 40, 47
        org = {'note': [E2 + 12, B2 + 12], 'v': .4}
        piano = [
            dict(tipo='intro', n=4, centri=[0, 0, -1, 0], acc={'organo': org, 'arpa': dict(v=.36, schema=[(0, 0), (1, 1), (2, 2)])}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='bpsal', v=.5, att=.18, legato=1.0, acc={'organo': org, 'arpa': dict(v=.32)}),
            dict(tipo='inter', n=4, centri=[0, -1, 3, 0], acc={'arpa': dict(v=.36), 'salterio': dict(v=.25, schema=[(1, 2), (2, 1)])}),
            dict(tipo='B', frasi=['c', 'c2', 'b2', 'c2'], mel='rec_bass', v=.52, acc={'arpa': dict(v=.32), 'organo': dict(note=[E2 + 12], v=.36)}),
            dict(tipo='A', frasi=['a', 'a2'], mel='rec_alto', v=.46, contro=('bpsal', .3, (59, 72)), acc={'organo': org, 'arpa': dict(v=.3)}),
            dict(tipo='inter', n=4, centri=[0, 5, -1, 0], acc={'salterio': dict(v=.3)}),
            dict(tipo='A', frasi=['b', 'a2'], mel='bpsal', v=.48, att=.18, legato=1.0, acc={'organo': org, 'arpa': dict(v=.3)}),
            dict(tipo='coda', n=4, centri=[0], acc={'organo': org, 'arpa': dict(v=.3, schema=[(0, 0), (1.5, 1)])}),
        ]
    elif num == 5:   # La fontana: la eolio, 3/4 scorrevole
        br = Brano(5, 'fontana', 'La fontana', 72, 3, 69, 'eolio', [0, -1, 3, 2, 5], 235, 1205)
        mat = materiali(br, [0, 5, -1, 4], [0, 3, -1, 0], [2, 5, 3, 4], dens=-0.1)
        piano = [
            dict(tipo='intro', n=4, centri=[0, -1], acc={'arpa': dict(v=.4), 'salterio': dict(v=.25, schema=[(1, 2), (2, 1)])}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='psal', v=.55, legato=1.0, acc={'arpa': dict(v=.36)}),
            dict(tipo='A', frasi=['c', 'c2'], mel='rec_alto', v=.48, acc={'arpa': dict(v=.34), 'liuto': dict(v=.28, schema=[(0, 0), (2, 1)])}),
            dict(tipo='inter', n=4, centri=[0, 5, 3, 0], acc={'arpa': dict(v=.38)}),
            dict(tipo='B', frasi=['b', 'b2', 'c', 'c2'], mel='rec_ten', v=.5, acc={'salterio': dict(v=.3), 'pad': dict(v=.28, base=57)}),
            dict(tipo='inter', n=4, centri=[0, -1], acc={'liuto': dict(v=.32), 'arpa': dict(v=.3, schema=[(0, 0), (1.5, 1)])}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_alto', v=.46, contro=('rec_ten', .3, (60, 74)), acc={'arpa': dict(v=.34)}),
            dict(tipo='A', frasi=['c', 'c2'], mel='psal', v=.5, legato=1.0, acc={'arpa': dict(v=.32), 'pad': dict(v=.26, base=57)}),
            dict(tipo='coda', n=4, centri=[0], acc={'arpa': dict(v=.32, schema=[(0, 0), (1, 1), (2, 2)])}),
        ]
    elif num == 6:   # Sera sul borgo: sol dorico, 4/4
        br = Brano(6, 'sera', 'Sera sul borgo', 66, 4, 67, 'dorico', [0, -1, 3, 2, 4], 250, 1206)
        mat = materiali(br, [0, -1, 3, 4], [0, 2, -1, 0], [3, 2, -1, 4])
        G2, D3 = 43, 50
        org = {'note': [G2 + 12, D3 + 12], 'v': .36}
        piano = [
            dict(tipo='intro', n=4, centri=[0, 0, -1, 0], acc={'liuto': dict(v=.34), 'organo': org}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_ten', v=.5, acc={'liuto': dict(v=.3), 'organo': org}),
            dict(tipo='inter', n=4, centri=[0, 3], acc={'arpa': dict(v=.36), 'tamburo': dict(v=.18)}),
            dict(tipo='B', frasi=['c', 'c2', 'b2', 'c2'], mel='bpsal', v=.5, att=.15, legato=1.0,
                 acc={'liuto': dict(v=.3), 'tamburo': dict(v=.16), 'arpa': dict(v=.28, schema=[(0, 0), (2, 1)])}),
            dict(tipo='A', frasi=['a', 'a2'], mel='rec_alto', v=.46, contro=('rec_ten', .3, (60, 72)), acc={'liuto': dict(v=.3), 'organo': org}),
            dict(tipo='inter', n=4, centri=[0, -1, 2, 0], acc={'salterio': dict(v=.3), 'organo': org}),
            dict(tipo='A', frasi=['b', 'b2'], mel='rec_ten', v=.48, acc={'arpa': dict(v=.32), 'organo': org}),
            dict(tipo='coda', n=3, centri=[0], acc={'liuto': dict(v=.28, schema=[(0, 0), (2, 1)]), 'organo': org}),
        ]
    elif num == 7:   # Battaglia: re eolio, 4/4, più teso ma discreto
        br = Brano(7, 'battaglia', 'In campo', 92, 4, 62, 'eolio', [0, -1, 5, 3], 185, 1207)
        mat = materiali(br, [0, 0, -1, 0], [0, 5, -1, 0], [5, 3, -1, 0], dens=0.1)
        D2, A2 = 38, 45
        org = {'note': [D2 + 12, A2 + 12], 'v': .36, 'blocco': 2}
        lu = dict(v=.34, schema=[(0, 0), (.5, 0), (1, 1), (2, 0), (2.5, 0), (3, 1)])
        piano = [
            dict(tipo='intro', n=4, centri=[0], acc={'tamburo': dict(v=.3, guerra=True), 'organo': org}),
            dict(tipo='inter', n=4, centri=[0, 0, -1, 0], acc={'tamburo': dict(v=.3, guerra=True), 'liuto': lu, 'organo': org}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_ten', v=.52, contro=('rec_bass', .34, (53, 66)),
                 acc={'tamburo': dict(v=.3, guerra=True), 'liuto': lu, 'organo': org}),
            dict(tipo='inter', n=4, centri=[0, -1], acc={'tamburo': dict(v=.32, guerra=True), 'bordone': dict(st='bpsal', note=[62, 69], v=.34)}),
            dict(tipo='B', frasi=['c', 'c2', 'b2', 'c2'], mel='bpsal', v=.52, att=.08, legato=1.0,
                 acc={'tamburo': dict(v=.3, guerra=True), 'liuto': lu, 'organo': dict(note=[D2 + 12], v=.34, blocco=2)}),
            dict(tipo='A', frasi=['a', 'a2', 'b', 'a2'], mel='rec_alto', v=.5, contro=('rec_ten', .32, (60, 72)),
                 acc={'tamburo': dict(v=.3, guerra=True), 'liuto': lu, 'organo': org}),
            dict(tipo='inter', n=4, centri=[0], acc={'tamburo': dict(v=.28, guerra=True), 'organo': org}),
        ]
    else:
        raise SystemExit('brano sconosciuto')
    piano = allunga_piano(br, piano)
    fin = struttura(br, piano, mat)
    return br, fin


def durata_sezione(br, sez):
    nb = sez['n'] if 'n' in sez else 4 * len(sez['frasi'])
    return nb * br.metro * br.q


ALTERNE = {'rec_alto': 'rec_ten', 'rec_ten': 'rec_alto', 'bpsal': 'rec_alto', 'psal': 'bpsal', 'rec_sop': 'psal',
           'rec_bass': 'bpsal'}


def allunga_piano(br, piano):
    """Se il brano resta sotto la durata voluta, prima della coda si riprendono sezioni centrali con varianti
    più ampie e con la melodia affidata a un altro strumento, così che nessuna ripresa sia identica."""
    import copy
    tot = sum(durata_sezione(br, s) for s in piano)
    centrali = [s for s in piano[1:-1]]
    k = 0
    nuove = []
    while tot + 1e-6 < br.durata - 6 and centrali:
        s = copy.deepcopy(centrali[k % len(centrali)])
        if 'frasi' in s:
            s['varia'] = .65
            s['mel'] = ALTERNE.get(s['mel'], s['mel']) if (k // len(centrali)) % 2 == 0 else s['mel']
            if s.get('contro') and s['contro'][0] == s['mel']:
                s.pop('contro')
            if s['mel'] in ('bpsal', 'psal'):
                s['legato'], s['att'] = 1.0, (.15 if s['mel'] == 'bpsal' else 0.0)
            else:
                s['legato'], s['att'] = .95, 0.0
        nuove.append(s)
        tot += durata_sezione(br, s)
        k += 1
    return piano[:-1] + nuove + piano[-1:]


# ------------------------------------------------------------------ resa
STRUMENTI = {   # nome: (cartella, tipo, coda in s, panoramica, mandata di riverbero, livello RMS dBFS)
    'rec_sop': ('Aerophones/Edge-blown Aerophones/Baroque Soprano Recorder/Sustain', 'sus', .12, .25, .40, -24),
    'rec_alto': ('Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/SusVib', 'sus', .14, -.15, .40, -23),
    'rec_ten': ('Aerophones/Edge-blown Aerophones/Baroque Tenor Recorder/SusVib', 'sus', .16, .10, .40, -23),
    'rec_bass': ('Aerophones/Edge-blown Aerophones/Baroque Bass Recorder/SusVib', 'sus', .18, -.25, .38, -24),
    'bpsal': ('Chordophones/Zithers/Psaltery, Bowed and Plucked/LongBow', 'sus', .45, .20, .42, -25),
    'organ': ("Aerophones/Edge-blown Aerophones/Renaissance Organ/8'", 'sus', 1.0, 0.0, .45, -29),
    'psal': ('Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck', 'pizz', 1.8, .35, .36, -25),
    'harp': ('Chordophones/Composite Chordophones/Folk Harp', 'pizz', 2.6, -.40, .38, -24),
    'lute': ('Chordophones/Composite Chordophones/Strumstick/Finger', 'pizz', 1.4, .12, .32, -26),
    'chime': ('Idiophones/Struck Idiophones/Hand Chimes', 'campana', 5.0, .05, .5, -31),
}
PERC = {
    'frL': ('Membranophones/Struck Membranophones/Frame Drum', r'HDrumL_Hit_', -.1, .3),
    'frS': ('Membranophones/Struck Membranophones/Frame Drum', r'HDrumS_Hit_', .15, .28),
    'frM': ('Membranophones/Struck Membranophones/Frame Drum', r'HDrumL_HitMuted', -.05, .28),
}
LIV_TAMBURO = -31
# passa-basso per strumento (Hz): il salterio ad arco registrato ha molto fruscio d'arco sopra i 4 kHz
FILTRO = {'bpsal': 2600, 'psal': 4500, 'rec_sop': 5500, 'rec_alto': 7000, 'lute': 6000, 'chime': 5000}


def allunga(y, L, rng):
    """Allunga un campione sostenuto oltre la sua durata ripetendo tratti della parte stabile con dissolvenze
    incrociate a potenza costante, da punti scelti a caso (nessun ciclo regolare)."""
    if len(y) >= L:
        return y[:L].copy()
    a, b = int(len(y) * .30), int(len(y) * .78)
    xf = int(min(.35, (b - a) / SR / 3) * SR)
    out = y[:b].copy()
    w = np.linspace(0, 1, xf)[:, None]
    fi, fo = np.sqrt(w), np.sqrt(1 - w)
    while len(out) < L:
        lseg = int(rng.uniform(.55, 1.0) * (b - a))
        s = int(rng.uniform(a, b - lseg)) if b - lseg > a else a
        seg = y[s:s + lseg]
        coda = out[-xf:] * fo + seg[:xf] * fi
        out = np.vstack([out[:-xf], coda, seg[xf:]])
    return out[:L].copy()


def rendi_strumento(SG, radice, nome, ev, N, rng):
    cart, tipo, coda, pan, rev, liv = STRUMENTI[nome]
    banca = SG.Banca(radice, nome)
    out = np.zeros((N, 2), np.float32)
    for st, t, d, m, v, att in ev:
        mm, lv, p = banca.scegli(m, v)
        y = SG.intona(SG.carica(p), 2 ** ((m - mm) / 12.0))
        if tipo == 'sus':
            L = int((d + coda) * SR)
            y = allunga(y, L, rng)
            r = min(len(y), int(coda * SR))
            y[len(y) - r:] *= (np.linspace(1, 0, r) ** 1.5)[:, None]
        else:
            L = min(len(y), int((d + coda) * SR))
            y = y[:L].copy()
            r = min(L, int(0.3 * SR))
            y[L - r:] *= np.linspace(1, 0, r)[:, None]
        if att > 0:
            ka = min(len(y), int(att * SR))
            y[:ka] *= (np.linspace(0, 1, ka) ** 1.3)[:, None]
        else:
            ka = min(len(y), int(0.004 * SR))
            y[:ka] *= np.linspace(0, 1, ka)[:, None]
        y = y * (v ** 1.5)
        i0 = int(round(t * SR))
        i1 = min(N, i0 + len(y))
        if i1 > i0:
            out[i0:i1] += y[:i1 - i0]
    return out


def ir_sala(rt, durata, seme, pre=0.025):
    g = np.random.default_rng(seme)
    from scipy.signal import lfilter
    n = int(durata * SR)
    t = np.arange(n) / SR
    env = np.exp(-6.91 * t / rt)
    ir = np.zeros((n, 2), np.float32)
    for c in range(2):
        x = g.standard_normal(n) * env
        chiaro = lfilter([0.3], [1, -0.7], x)
        scuro = lfilter([0.07], [1, -0.93], x)
        w = np.clip(t / rt, 0, 1)
        ir[:, c] = chiaro * (1 - w) + scuro * w * 2.5
    p = int(pre * SR)
    ir = np.vstack([np.zeros((p, 2), np.float32), ir])
    return ir / np.sqrt((ir ** 2).sum(axis=0, keepdims=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vcsl')
    ap.add_argument('--brano', type=int, required=True)
    ap.add_argument('--out', default='out')
    ap.add_argument('--prova', action='store_true')
    a = ap.parse_args()
    br, fin = brano(a.brano)
    t_fin = fin * br.metro * br.q
    print('Brano %d «%s»: %d battute, %d note, durata musicale %.1f s (obiettivo %d s)'
          % (br.num, br.titolo, fin, len(br.ev), t_fin, br.durata), flush=True)
    for s in br.sezioni:
        print('  %-6s battuta %3d, %2d battute, da %.1f s' % (s[0], s[1], s[2], s[1] * br.metro * br.q))
    per = {}
    for e in br.ev:
        per.setdefault(e[0], []).append(e)
    for k, v in sorted(per.items()):
        ms = [e[3] for e in v if e[3]]
        print('  %-8s %4d note %s' % (k, len(v), ('%d-%d' % (min(ms), max(ms))) if ms else ''))
    if a.prova:
        return
    sys.path.insert(0, os.path.join(QUI, '..', 'sigla', 'nuova'))
    import componi as SG
    for k, (cart, tipo, coda, pan, rev, liv) in STRUMENTI.items():
        SG.CAMPIONI[k] = ([cart], tipo, coda, pan, rev)
    for k, v in PERC.items():
        SG.PERC[k] = v
    SG.RNG = np.random.default_rng(br.num * 77)
    import soundfile as sf
    from scipy.signal import fftconvolve, butter, sosfiltfilt
    rng = np.random.default_rng(br.num * 31)
    os.makedirs(a.out, exist_ok=True)
    N = int((t_fin + 7.0) * SR)
    secco = np.zeros((N, 2), np.float32)
    manda = np.zeros((N, 2), np.float32)
    for nome, ev in sorted(per.items()):
        evu = []
        for st, t, d, m, v, att in ev:   # umanizzazione leggera
            jt = 0.003 if st.startswith('fr') else 0.009
            evu.append((st, max(0.0, t + float(np.clip(rng.normal(0, jt), -2 * jt, 2 * jt))), d, m,
                        min(1.0, v * float(rng.uniform(.92, 1.05))), att))
        if nome in STRUMENTI:
            x = rendi_strumento(SG, a.vcsl, nome, evu, N, rng)
            pan, rev, liv = STRUMENTI[nome][3], STRUMENTI[nome][4], STRUMENTI[nome][5]
        else:
            x = SG.rendi_perc(a.vcsl, nome, [e[:5] for e in evu], N)
            pan, rev = PERC[nome][2], PERC[nome][3]
            liv = LIV_TAMBURO + (4 if br.nome == 'battaglia' else 0) + (-3 if nome == 'frM' else 0)
        if nome in FILTRO:
            sos = butter(2, FILTRO[nome], 'low', fs=SR, output='sos')
            x = np.stack([sosfiltfilt(sos, x[:, c]) for c in range(2)], axis=1).astype(np.float32)
        g = 10 ** (liv / 20) / SG.rms_attivo(x)
        x = SG.pan_stereo(x * g, pan)
        print('  resa %-8s fatta' % nome, flush=True)
        secco += x
        manda += x * rev
    sala = ir_sala(2.8, 4.5, br.num)
    hp = butter(2, 160, 'high', fs=SR, output='sos')
    hp_mix = butter(4, 35, 'high', fs=SR, output='sos')
    lp_mix = butter(2, 11000, 'low', fs=SR, output='sos')
    mix = secco.copy()
    for c in range(2):
        mix[:, c] += 0.6 * sosfiltfilt(hp, fftconvolve(manda[:, c], sala[:, c])[:N])
        mix[:, c] = sosfiltfilt(lp_mix, sosfiltfilt(hp_mix, mix[:, c]))
    # dissolvenze: entrata morbida e uscita lunga, nessun taglio del riverbero
    fi = int(2.0 * SR)
    mix[:fi] *= (np.linspace(0, 1, fi) ** 2)[:, None]
    fo = int(6.5 * SR)
    mix[-fo:] *= (np.linspace(1, 0, fo) ** 1.6)[:, None]
    import pyloudnorm as pyln
    lufs = pyln.Meter(SR).integrated_loudness(mix.astype(np.float64))
    mix *= 10 ** ((-24.0 - lufs) / 20)
    grezzo = os.path.join(a.out, '_grezzo.wav')
    sf.write(grezzo, mix, SR, subtype='FLOAT')
    base = os.path.join(a.out, '%d-%s' % (br.num, br.nome))
    lim = 'alimiter=limit=0.6:attack=5:release=120:level=false'
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', grezzo, '-af', lim, '-c:a', 'flac', base + '.flac'], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', base + '.flac', '-c:a', 'libmp3lame', '-b:a', '96k',
                    base + '.mp3'], check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', base + '.flac', '-c:a', 'libopus', '-b:a', '32k',
                    '-vbr', 'on', '-application', 'audio', base + '.ogg'], check=True)
    os.remove(grezzo)
    json.dump(dict(num=br.num, nome=br.nome, titolo=br.titolo, bpm=br.bpm, metro=br.metro, modo=br.modo,
                   tonica=br.tonica, battute=fin, durata=round(N / SR, 2), note=len(br.ev),
                   lufs_prima=round(lufs, 2), sezioni=br.sezioni,
                   strumenti={k: len(v) for k, v in per.items()}),
              open(base + ' - partitura.json', 'w'), indent=1, ensure_ascii=False)
    print('Scritto', base, flush=True)


if __name__ == '__main__':
    main()
