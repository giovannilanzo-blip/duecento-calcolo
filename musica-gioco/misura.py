# -*- coding: utf-8 -*-
"""Misure strumentali di un brano (nessun ascolto umano): loudness EBU R128, picco vero, gamma dinamica,
spettro, clic (salti improvvisi rispetto al livello locale), cicli brevi ripetuti (somiglianza del cromagramma
e della forma d'onda fra finestre lontane).
Uso: python misura.py FILE [FILE ...] > misure.json"""
import json
import re
import subprocess
import sys

import numpy as np


def ebur(f):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind('Summary:'):]
    g = lambda k: float(re.search(k + r':\s+(-?[\d.]+|-inf)', tail).group(1).replace('-inf', '-99'))
    return dict(lufs=g('I'), lra=g('LRA'), picco_vero=g('Peak'))


def analizza(f):
    import librosa
    y, sr = librosa.load(f, sr=22050, mono=True)
    out = dict(file=f, durata=round(len(y) / sr, 2))
    out.update(ebur(f))
    # livello a breve termine (finestre da 3 s): massimo salto fra finestre vicine
    w = 3 * sr
    rms = np.array([np.sqrt(np.mean(y[i:i + w] ** 2) + 1e-12) for i in range(0, len(y) - w, sr)])
    db = 20 * np.log10(rms)
    attivo = db[db > db.max() - 30]
    out['livello_3s_max_dB'] = round(float(db.max()), 1)
    out['livello_3s_p10_dB'] = round(float(np.percentile(attivo, 10)), 1)
    out['salto_max_dB_in_1s'] = round(float(np.max(np.abs(np.diff(db[8:-10])))), 1)   # esclusi entrata e uscita sfumate
    # spettro
    S = np.abs(librosa.stft(y, n_fft=4096, hop_length=2048)) ** 2
    fr = librosa.fft_frequencies(sr=sr, n_fft=4096)
    tot = S.sum() + 1e-12
    out['centroide_Hz'] = round(float((S.sum(axis=1) * fr).sum() / tot))
    out['energia_sotto_120Hz_pct'] = round(float(S[fr < 120].sum() / tot * 100), 1)
    out['energia_sopra_5kHz_pct'] = round(float(S[fr > 5000].sum() / tot * 100), 2)
    # clic: differenza seconda filtrata (alte frequenze) confrontata con il livello locale
    from scipy.signal import butter, sosfilt
    y44, sr44 = librosa.load(f, sr=44100, mono=True)
    hp = sosfilt(butter(4, 9000, 'high', fs=sr44, output='sos'), y44)
    a = np.abs(hp)
    blk = int(0.02 * sr44)
    n = len(a) // blk
    picchi = a[:n * blk].reshape(n, blk).max(axis=1)
    loc = np.convolve(a[:n * blk].reshape(n, blk).mean(axis=1), np.ones(25) / 25, mode='same') + 1e-7
    rapp = picchi / loc
    out['clic_sospetti'] = int(np.sum((rapp > 40) & (picchi > 0.01)))
    out['rapporto_hf_max'] = round(float(rapp.max()), 1)
    # cicli brevi ripetuti: finestre da 8 s, somiglianza del cromagramma e correlazione della forma d'onda
    C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=2048)
    fps = sr / 2048
    L = int(8 * fps)
    fin = [C[:, i:i + L].flatten() for i in range(0, C.shape[1] - L, int(2 * fps))]
    fin = np.array([(v - v.mean()) / (np.linalg.norm(v - v.mean()) + 1e-9) for v in fin])
    sim = fin @ fin.T
    k = len(fin)
    lontane = [(sim[i, j], i, j) for i in range(k) for j in range(i + 8, k)]   # almeno 16 s di distanza
    if lontane:
        vals = np.array([x[0] for x in lontane])
        out['cromagramma_sim_max'] = round(float(vals.max()), 3)
        out['cromagramma_sim_quota_sopra_0.9'] = round(float(np.mean(vals > 0.9)), 4)
    # forma d'onda identica (copia-incolla): correlazione dell'inviluppo a 100 Hz fra finestre da 4 s
    env = np.abs(y[: len(y) // 220 * 220]).reshape(-1, 220).mean(axis=1)
    W = 400
    segs = [env[i:i + W] for i in range(0, len(env) - W, 200)]
    segs = np.array([(s - s.mean()) / (np.linalg.norm(s - s.mean()) + 1e-9) for s in segs])
    ss = segs @ segs.T
    m = [ss[i, j] for i in range(len(segs)) for j in range(i + 4, len(segs))]
    out['inviluppo_corr_max'] = round(float(max(m)), 3) if m else None
    return out


if __name__ == '__main__':
    print(json.dumps([analizza(f) for f in sys.argv[1:]], indent=1))
