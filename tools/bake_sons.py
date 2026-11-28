"""Prepara os sons ambientes posicionais da Fase IX (chafarizes e braseiros) a partir dos arquivos baixados.

    python tools/bake_sons.py <fire.wav> <bg_water_running.wav>

Fontes (OpenGameArt):
  - fogo crepitando: PagDev, "Fireplace Sound loop" (CC0) - https://opengameart.org/content/fireplace-sound-loop
  - água corrente:   HippoDevelopment, "Running Water - background noise" (CC-BY 3.0)
                     https://opengameart.org/content/running-water-background-noise

Cada som vira um LOOP sem emenda audível: mono, 44,1 kHz, um trecho de N segundos cujo fim é misturado
com o começo (crossfade de potência constante, cos/sen), e volume normalizado pelo RMS."""
import os
import sys
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'sfx')
SR = 44100


def read(path):
    w = wave.open(path)
    n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
    raw = w.readframes(n)
    dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
    a = np.frombuffer(raw, dtype=dt).astype(np.float64)
    if sw == 1:
        a = (a - 128) / 128
    else:
        a /= float(2 ** (8 * sw - 1))
    a = a.reshape(-1, ch).mean(axis=1)
    if sr != SR:                                     # reamostragem linear
        t = np.arange(int(len(a) * SR / sr)) * sr / SR
        a = np.interp(t, np.arange(len(a)), a)
    return a


def make_loop(a, start, seconds, fade=1.5, rms=0.12):
    n, f = int(seconds * SR), int(fade * SR)
    seg = a[int(start * SR): int(start * SR) + n + f].copy()
    th = np.linspace(0, np.pi / 2, f)
    body = seg[:n].copy()
    body[:f] = seg[:f] * np.sin(th) + seg[n:n + f] * np.cos(th)     # o fim (n..n+f) entra no começo
    body -= body.mean()
    body *= rms / (np.sqrt((body ** 2).mean()) + 1e-9)
    return np.clip(body, -1, 1)


def save(name, a):
    w = wave.open(os.path.join(OUT, name + '.wav'), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((a * 32767).astype(np.int16).tobytes())
    w.close()
    print(f'{name}: {len(a) / SR:.1f} s')


if __name__ == '__main__':
    fire, water = sys.argv[1], sys.argv[2]
    save('amb_brazier', make_loop(read(fire), 4.0, 12.0, rms=0.055))
    save('amb_fountain', make_loop(read(water), 1.0, 13.0, rms=0.055))
