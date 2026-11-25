"""Corta um áudio com a narração COMPLETA da abertura em uma fala por arquivo
(assets/voz/abertura_01.mp3 ... abertura_25.mp3).

Uso:  python tools/picotar_voz.py audio_completo.mp3
      python tools/picotar_voz.py parte1.mp3 parte2.mp3      (se gerou em partes, na ordem)

Como funciona:
  1. Decodifica o áudio (ffmpeg do imageio-ffmpeg) e mede a energia (RMS) em janelas de 10 ms.
  2. Encontra os trechos de silêncio (candidatos a corte).
  3. Estima onde cada fala deveria terminar pela proporção de letras do roteiro e escolhe,
     por programação dinâmica, os 24 silêncios que melhor batem com essas posições
     (preferindo pausas longas). Pausas no meio de uma frase ("...") são ignoradas.
  4. Recorta, apara o silêncio das pontas e grava cada fala em MP3.
"""
import os
import re
import subprocess
import sys

import numpy as np

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJ)
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

SR = 22050
HOP = 0.01                      # janela de análise: 10 ms


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode(path):
    raw = subprocess.run([ffmpeg(), '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def falas():
    from scenes.abertura import ROTEIRO
    return [txt for _, _, lines in ROTEIRO for _, txt in lines]


def silences(x, min_len=0.16):
    n = int(SR * HOP)
    m = len(x) // n
    rms = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    speech = db[db > np.percentile(db, 30)]
    floor = np.percentile(db, 8)
    thr = max(floor + 10, (np.median(speech) if len(speech) else -20) - 28)
    quiet = db < thr
    runs, i = [], 0
    while i < m:
        if quiet[i]:
            j = i
            while j < m and quiet[j]:
                j += 1
            runs.append((i * HOP, j * HOP))
            i = j
        else:
            i += 1
    total = m * HOP
    lead = runs[0][1] if runs and runs[0][0] == 0 else 0.0
    tail = runs[-1][0] if runs and runs[-1][1] >= total - HOP else total
    cands = [(a, b) for a, b in runs if b - a >= min_len and a > lead and b < tail]
    return cands, lead, tail, db, thr


def choose(cands, lead, tail, lens, k):
    """Escolhe k silêncios (em ordem) minimizando a distância às posições esperadas."""
    cum = np.cumsum(lens)[:-1] / sum(lens)
    exp = lead + cum * (tail - lead)                     # onde cada fala "deveria" acabar
    span = tail - lead
    C = len(cands)
    if C < k:
        raise SystemExit(f'Só encontrei {C} pausas para {k} cortes. Gere o áudio com pausas mais longas entre as falas.')
    mids = np.array([(a + b) / 2 for a, b in cands])
    lens_s = np.array([b - a for a, b in cands])
    cost = lambda j, c: ((mids[c] - exp[j]) / span * 12) ** 2 - 0.9 * np.log(lens_s[c] / 0.16)
    INF = 1e18
    D = np.full((k, C), INF)
    P = np.zeros((k, C), int)
    for c in range(C):
        D[0, c] = cost(0, c)
    for j in range(1, k):
        best, arg = INF, -1
        for c in range(C):
            if c - 1 >= 0 and D[j - 1, c - 1] < best:
                best, arg = D[j - 1, c - 1], c - 1
            if arg >= 0:
                D[j, c] = best + cost(j, c)
                P[j, c] = arg
    c = int(np.argmin(D[k - 1]))
    out = [c]
    for j in range(k - 1, 0, -1):
        c = P[j, c]
        out.append(c)
    return [cands[c] for c in out[::-1]], exp


def trim(seg, db0, thr):
    n = int(SR * HOP)
    m = len(seg) // n
    if m == 0:
        return seg
    rms = np.sqrt((seg[:m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms) > thr)[0]
    if len(loud) == 0:
        return seg
    a = max(0, (loud[0] - 4) * n)
    b = min(len(seg), (loud[-1] + 8) * n)
    return seg[a:b]


def save(seg, path):
    pcm = (np.clip(seg, -1, 1) * 32767).astype(np.int16).tobytes()
    subprocess.run([ffmpeg(), '-v', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', '-',
                    '-c:a', 'libmp3lame', '-b:a', '128k', path], input=pcm, check=True)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    args = [a for a in sys.argv[1:] if not a.startswith('--saida=')]
    gap = np.zeros(int(SR * 1.0), np.float32)            # partes emendadas com 1 s de silêncio
    x = np.concatenate([np.concatenate([decode(a), gap]) for a in args])
    textos = falas()
    lens = [len(re.sub(r'\[[^\]]*\]', '', t).strip()) + 6 for t in textos]   # +6: respiro de cada fala
    cands, lead, tail, db, thr = silences(x)
    cuts, exp = choose(cands, lead, tail, lens, len(textos) - 1)
    out = [a[8:] for a in sys.argv[1:] if a.startswith('--saida=')]
    out_dir = out[0] if out else os.path.join(PROJ, 'assets', 'voz')
    os.makedirs(out_dir, exist_ok=True)
    bounds = [lead] + [(a + b) / 2 for a, b in cuts] + [tail]
    print(f'Áudio: {len(x) / SR:.1f} s   pausas encontradas: {len(cands)}\n')
    for i, txt in enumerate(textos):
        a, b = int(bounds[i] * SR), int(bounds[i + 1] * SR)
        seg = trim(x[a:b], db, thr)
        path = os.path.join(out_dir, f'abertura_{i + 1:02d}.mp3')
        save(seg, path)
        rate = len(seg) / SR / max(1, lens[i])
        flag = '  <- conferir' if rate < 0.035 or rate > 0.16 else ''
        print(f'{i + 1:02d}  {len(seg) / SR:5.1f} s  {txt[:70]}{flag}')
    print(f'\nGravado em {out_dir}')


if __name__ == '__main__':
    main()
