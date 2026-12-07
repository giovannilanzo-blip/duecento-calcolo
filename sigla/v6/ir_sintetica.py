# -*- coding: utf-8 -*-
"""Risposte all'impulso sintetiche di una chiesa in pietra (6/12/2026), usate dalla sigla v5 al posto
delle registrazioni OpenAIR di Patrington, il cui sito non si raggiunge per un certificato scaduto.
Prime riflessioni sparse e coda di rumore decorrelato fra i canali, con decadimento più rapido negli
acuti (la pietra assorbe poco i bassi). Uso: python ir_sintetica.py CARTELLA"""
import os, sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 44100
rng = np.random.default_rng(1296)


def ir(rt60, predelay, n_rifl, uscita):
    n = int((rt60 * 1.3 + predelay) * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    out[0] = 1.0
    for c in range(2):
        for _ in range(n_rifl):                       # prime riflessioni entro 80 ms
            k = int((predelay + rng.uniform(0.004, 0.08)) * SR)
            out[k, c] += rng.uniform(.15, .45) * rng.choice([-1, 1])
        coda = np.zeros(n)
        bande = [(None, 500, rt60 * 1.15), (500, 2500, rt60), (2500, None, rt60 * .55)]
        for lo, hi, rt in bande:
            x = rng.standard_normal(n)
            if lo and hi:
                sos = butter(2, [lo, hi], 'band', fs=SR, output='sos')
            elif hi:
                sos = butter(2, hi, 'low', fs=SR, output='sos')
            else:
                sos = butter(2, lo, 'high', fs=SR, output='sos')
            coda += sosfilt(sos, x) * np.exp(-6.91 * t / rt)
        k0 = int(predelay * SR)
        ramp = np.clip((t - predelay) / 0.05, 0, 1)
        coda *= ramp * .12
        coda[:k0] = 0
        out[:, c] += coda
    out /= np.abs(out).max()
    sf.write(uscita, out.astype(np.float32), SR)
    print('scritta', uscita, '%.2f s' % (n / SR))


d = sys.argv[1]
os.makedirs(d, exist_ok=True)
ir(2.3, 0.018, 14, os.path.join(d, 'chiesa_vicina.wav'))
ir(3.0, 0.035, 10, os.path.join(d, 'chiesa_lontana.wav'))
