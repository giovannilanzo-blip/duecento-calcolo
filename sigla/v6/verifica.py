# -*- coding: utf-8 -*-
"""Verifica della sincronia della sigla: tempo stimato da librosa, scarto dei battiti
rispetto alla griglia di 108,1 BPM e scarto di ciascun colpo rispetto all'istante richiesto.

Uso: python verifica.py SIGLA.wav COLPI.json
"""
import json
import sys

import librosa
import numpy as np

wav, colpi_json = sys.argv[1], sys.argv[2]
info = json.load(open(colpi_json))
BPM, B = info['bpm'], info['battuta']
Q = B / 4
y, sr = librosa.load(wav, sr=44100, mono=True)
hop = 128
inizio = 6.66                     # la musica comincia sul TUMP
fine = info['riferimenti']['finale']
oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
tempo, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, hop_length=hop, start_bpm=108, units='time')
tempo = float(np.atleast_1d(tempo)[0])
beats = beats[(beats > inizio) & (beats < fine)]
fase = (beats / Q) - np.round(beats / Q)
scarti_battiti = fase * Q * 1000

# colpi: istante di massima salita dell'inviluppo dei bassi (sotto 250 Hz) entro ±80 ms
from scipy.signal import butter, sosfiltfilt
sos = butter(4, 250, 'low', fs=sr, output='sos')
basso = np.abs(sosfiltfilt(sos, y))
w = int(0.002 * sr)
inv = np.convolve(basso, np.ones(w) / w, mode='same')
ris = []
for bar, liv, t in info['colpi']:
    a, b = int((t - 0.08) * sr), int((t + 0.08) * sr)
    seg = inv[a:b]
    d = np.diff(seg)
    k = int(np.argmax(d))
    picco = a + k
    # inizio della salita: primo punto prima del massimo della derivata sotto il 10% del picco locale
    loc = seg[:k + 1]
    soglia = seg.max() * 0.1
    sotto = np.where(loc < soglia)[0]
    att = a + (sotto[-1] if len(sotto) else 0)
    ris.append(dict(battuta=bar, livello=liv, atteso=round(t, 3), attacco=round(att / sr, 4),
                    scarto_ms=round((att / sr - t) * 1000, 1), salita_max_ms=round((picco / sr - t) * 1000, 1)))
# onset di librosa più vicino a ciascun colpo, come seconda misura
on = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=hop, units='time', backtrack=True)
for r in ris:
    j = np.argmin(np.abs(on - r['atteso']))
    r['onset_librosa_ms'] = round((on[j] - r['atteso']) * 1000, 1)
picco_db = 20 * np.log10(np.abs(y).max() + 1e-12)
out = dict(file=wav, tempo_librosa=round(tempo, 2), battiti_rilevati=int(len(beats)),
           scarto_battiti_mediano_ms=round(float(np.median(np.abs(scarti_battiti))), 1),
           scarto_battiti_p90_ms=round(float(np.percentile(np.abs(scarti_battiti), 90)), 1),
           colpi=ris, colpi_entro_30ms=int(sum(abs(r['scarto_ms']) <= 30 for r in ris)), colpi_totali=len(ris),
           picco_dbfs=round(float(picco_db), 2),
           silenzio_prima_del_tump=bool(np.abs(y[:int(6.6 * sr)]).max() < 1e-3),
           durata=round(len(y) / sr, 3))
# sonorità per sezione (dB RMS), per controllare la curva d'intensità
sez = [('volo toscano', 8.88, 17.76), ('Palermo', 17.76, 37.74), ('Lucca', 37.74, 46.62), ('battaglia', 46.62, 57.72),
       ('Termini', 57.72, 79.93), ('lavoro', 79.93, 95.47), ('titolo', 95.47, 104.35), ('schede', 104.35, 117.67),
       ('chiusura', 117.67, 124.33), ('coda', 124.6, 130.0)]
out['rms_sezioni_db'] = {n: round(float(20 * np.log10(np.sqrt(np.mean(y[int(a * sr):int(b * sr)] ** 2)) + 1e-12)), 1)
                         for n, a, b in sez}
print(json.dumps(out, indent=1, ensure_ascii=False))
json.dump(out, open(wav[:-4] + ' - verifica.json', 'w'), indent=1, ensure_ascii=False)
