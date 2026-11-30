"""Gera o som ambiente do buraco negro do Limbo (assets/sfx/amb_blackhole.wav) - SÍNTESE, sem arquivo baixado.

    python tools/bake_buraco_negro.py

Um buraco negro não "soa" (no vácuo não há som); este é um zumbido grave e cósmico feito com numpy:
  - drone: senoides em 38 e 57 Hz (quinta) com harmônicos até 228 Hz (para aparecer em alto-falantes
    pequenos, que quase não reproduzem graves) e batimentos lentos (38/38,25 Hz -> pulsa a cada 4 s);
  - ronco: ruído branco filtrado de 20 a 160 Hz;
  - "vento" do disco de acreção: ruído de 250 a 1400 Hz cujo volume sobe e desce a cada 4 s (o gás passando);
  - brilho: ruído agudo bem fraco (3 a 6 kHz).
LOOP PERFEITO: as frequências são múltiplas de 1/16 Hz (cabem inteiras em 16 s) e o ruído é filtrado pela
FFT circular (o resultado é periódico) - o fim emenda no começo sem estalo."""
import os
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'sfx', 'amb_blackhole.wav')
SR = 44100
DUR = 16.0


def band_noise(n, lo, hi, rng):
    """Ruído branco filtrado na faixa [lo, hi] Hz pela FFT (periódico em n amostras)."""
    X = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    x = np.fft.irfft(X, n)
    return x / (np.abs(x).max() + 1e-9)


def main():
    n = int(SR * DUR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    s = lambda hz, ph=0.0: np.sin(2 * np.pi * hz * t + ph)
    drone = (0.5 * s(38.0) + 0.45 * s(38.25, 1.0) + 0.3 * s(57.0) + 0.3 * s(76.0) + 0.25 * s(114.0, 0.5)
             + 0.2 * s(152.0, 1.3) + 0.16 * s(228.0, 2.1) + 0.1 * s(228.25, 0.2))
    rumble = band_noise(n, 20, 160, rng)
    swirl = (0.5 + 0.5 * np.sin(2 * np.pi * t / 4.0)) ** 2                  # o gás passa a cada 4 s
    wind = band_noise(n, 250, 1400, rng) * (0.25 + 0.75 * swirl)
    shimmer = band_noise(n, 3000, 6000, rng) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 8.0 + 1.0))
    x = 0.55 * drone / np.abs(drone).max() + 0.4 * rumble + 0.7 * wind + 0.08 * shimmer
    x -= x.mean()
    x *= 0.13 / np.sqrt((x ** 2).mean())                                      # RMS normalizado
    x = np.clip(x, -1, 1)
    w = wave.open(OUT, 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes())
    w.close()
    print(f'{OUT}: {DUR:.0f} s, pico {np.abs(x).max():.2f}')


if __name__ == '__main__':
    main()
