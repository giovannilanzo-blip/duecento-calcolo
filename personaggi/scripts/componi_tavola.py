# -*- coding: utf-8 -*-
"""Compone la tavola dei personaggi: per ogni figura, a sinistra gli sprite attuali del gioco, a destra le figure nuove
alla scala del gioco (ingrandite 3 volte senza sfumare, come sullo schermo con lo zoom massimo), le fasi del cammino e un
dettaglio alla scala di resa.  Tutto su un fondo color terra, come nel gioco.
  python componi_tavola.py <cartella delle parti> <cartella degli sprite attuali> <tavola.png>"""
import sys, os, glob, json
from PIL import Image, ImageDraw, ImageFont

parti, attuali, uscita = sys.argv[1], sys.argv[2], sys.argv[3]
FONDO = (122, 112, 78)
UNITA = {'contadino': 'contadino', 'contadina': 'contadina', 'fante': 'milite', 'balestriere': 'balestriere'}
NOMI = {'contadino': 'Contadino', 'contadina': 'Contadina', 'fante': 'Fante (milite)', 'balestriere': 'Balestriere'}
FAZ = {'firenze': 'Firenze', 'siena': 'Siena'}
Z = 3                      # ingrandimento a blocchi delle immagini alla scala del gioco


def font(n):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf'):
        if os.path.exists(p):
            return ImageFont.truetype(p, n)
    return ImageFont.load_default()


F1, F2 = font(30), font(20)


def su_fondo(im):
    b = Image.new('RGBA', im.size, FONDO + (255,))
    b.alpha_composite(im.convert('RGBA'))
    return b.convert('RGB')


def gioco(p, scala):
    """da scala di resa a scala del gioco (2), poi ingrandimento a blocchi"""
    im = Image.open(p).convert('RGBA')
    k = 2.0 / scala
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    im = su_fondo(im)
    return im.resize((im.width * Z, im.height * Z), Image.NEAREST)


def fila(imgs, gap=8):
    if not imgs:
        return Image.new('RGB', (10, 10), FONDO)
    w = sum(i.width for i in imgs) + gap * (len(imgs) - 1); h = max(i.height for i in imgs)
    r = Image.new('RGB', (w, h), FONDO); x = 0
    for i in imgs:
        r.paste(i, (x, h - i.height)); x += i.width + gap
    return r


blocchi = []
for fig in ('contadino', 'contadina', 'fante', 'balestriere'):
    js = glob.glob(os.path.join(parti, '**', fig + '.json'), recursive=True)
    if not js:
        continue
    info = json.load(open(js[0], encoding='utf-8')); cart = os.path.dirname(js[0]); sc = info['scala']
    righe = []
    u = UNITA[fig]
    att = [su_fondo(Image.open(p)).resize((Image.open(p).width * Z, Image.open(p).height * Z), Image.NEAREST)
           for p in sorted(glob.glob(os.path.join(attuali, 'u_%s_idle_0_d[0-4].png' % u)))]
    righe.append(('Oggi nel gioco: riposo, cinque direzioni', fila(att)))
    for fz in info['fazioni']:
        nv = [gioco(os.path.join(cart, v['file']), sc) for v in info['viste'] if v['fazione'] == fz]
        righe.append(('Nuovo, %s: riposo, cinque direzioni' % FAZ.get(fz, fz), fila(nv)))
    attw = [su_fondo(Image.open(p)).resize((Image.open(p).width * Z, Image.open(p).height * Z), Image.NEAREST)
            for p in sorted(glob.glob(os.path.join(attuali, 'u_%s_walk_[0246]_d1.png' % u)))]
    righe.append(('Oggi nel gioco: cammino, quattro fasi', fila(attw)))
    if info['passi']:
        pw = [gioco(os.path.join(cart, v['file']), sc) for v in info['passi']]
        zz = ', '.join('%+.0f mm' % (v['piede_z'] * 1750 / 0.86) for v in info['passi'])
        righe.append(('Nuovo: cammino Mixamo, quattro fasi (quota del piede piu\' basso: %s)' % zz, fila(pw)))
    det = [su_fondo(Image.open(os.path.join(cart, v['file']))) for v in info['viste'] if v['gradi'] in (0, 90)][:2]
    righe.append(('Dettaglio alla scala di resa (%d volte il gioco), di fronte e di profilo' % (sc // 2), fila(det)))
    w = max(i.width for _, i in righe) + 40
    h = 60 + sum(i.height + 44 for _, i in righe)
    b = Image.new('RGB', (w, h), (236, 230, 214)); d = ImageDraw.Draw(b)
    d.text((20, 14), NOMI[fig], fill=(40, 30, 20), font=F1)
    y = 60
    for t, i in righe:
        d.text((20, y), t, fill=(60, 50, 40), font=F2); y += 30
        b.paste(i, (20, y)); y += i.height + 14
    blocchi.append(b)

if not blocchi:
    sys.exit('nessuna figura resa: tavola non composta')
W = sum(b.width for b in blocchi) + 30 * (len(blocchi) + 1)
H = max(b.height for b in blocchi) + 110
T = Image.new('RGB', (W, H), (250, 247, 240)); d = ImageDraw.Draw(T)
d.text((30, 20), 'Duecento, lotto A: tavola di prova dei personaggi (vesti della tavola 2, colori di Firenze e Siena)', fill=(30, 20, 10), font=F1)
d.text((30, 60), 'Scala del gioco ingrandita %d volte; fondo color terra; i nuovi sprite hanno l\'ombra del sole del gioco.' % Z, fill=(80, 70, 60), font=F2)
x = 30
for b in blocchi:
    T.paste(b, (x, 100)); x += b.width + 30
T.save(uscita, optimize=True)
print('tavola', T.size)
