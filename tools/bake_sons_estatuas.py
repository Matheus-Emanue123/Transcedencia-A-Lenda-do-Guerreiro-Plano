"""Sons da montagem das estátuas dos deuses e do templo no Limbo.

    python tools/bake_sons_estatuas.py

  estatua_moer.wav       pedra raspando em pedra enquanto as lascas se juntam (~3,4 s)
  estatua_encaixe_1..6   lasca de mármore batendo na estátua: estalo seco de pedra (+ _longe_1..6)
  pedra_assenta_1..6     peça do templo (tambor, capitel, viga) pousando no lugar: baque pesado (+ _longe_1..6)
  estatua_erguer.wav     a estátua subindo do plinto: pedra triturando cada vez mais forte, e o assentamento
  estatua_ressoa.wav     o mármore "canta" quando a estátua termina (síntese: parciais de sino de pedra)

Tudo é montado a partir de GRAVAÇÕES reais de pedra (CC0, assets/sfx_fontes/pedra; créditos em
assets/licencas/Sons_Pedra_CC0.txt): pedras pequenas e pedregulhos caindo, blocos arrastados, raspagens.
Recortes aparados no ataque (o som começa no contato), com o tom trocado por reamostragem (pedra maior =
mais grave), somados com atrasos e uma reverberação de espaço aberto; versões "_longe" abafadas e com mais
reverberação para quando a peça cai longe da câmera. O "ressoa" é síntese (sino de pedra).
"""
import os
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'sfx')
SR = 44100
rng = np.random.default_rng(42)


def banda(x, lo, hi):
    """Passa-faixa ideal por FFT, com bordas suaves (evita o 'toque' de um corte seco)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.clip((f - lo * 0.7) / (lo * 0.3 + 1e-9), 0, 1) * np.clip((hi * 1.3 - f) / (hi * 0.3), 0, 1)
    return np.fft.irfft(X * g, len(x))


def env(n, a, d):
    """Ataque linear de a segundos e queda exponencial de constante d."""
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-t / d)


def norm(x, pico=0.85):
    x = x - x.mean()
    return x * pico / (np.abs(x).max() + 1e-9)


def save(name, a):
    n0, n = int(0.001 * SR), int(0.01 * SR)          # entrada de 1 ms: não come o ataque (a sincronia)
    a = a.copy()
    a[:n0] *= np.linspace(0, 1, n0)
    a[-n:] *= np.linspace(1, 0, n)
    w = wave.open(os.path.join(OUT, name + '.wav'), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()
    print(f'{name}: {len(a) / SR:.2f} s')


def lenta(n, hz, prof):
    """Modulação aleatória lenta (ruído suavizado), 1 +- prof."""
    k = max(2, int(n / SR * hz))
    pts = rng.uniform(-1, 1, k + 2)
    m = np.interp(np.linspace(0, k + 1, n), np.arange(k + 2), pts)
    return 1 + prof * m


def tom(a, k):
    """Troca o tom (e a duração) por reamostragem: k > 1 = mais agudo e mais curto (pedra menor)."""
    return np.interp(np.arange(0, len(a) - 1, k), np.arange(len(a)), a)


def decai(a, d):
    return a * np.exp(-np.arange(len(a)) / SR / d)


def mix(n, *camadas):
    """Soma (sinal, atraso em s, ganho) num buffer de n amostras."""
    out = np.zeros(n)
    for a, t0, g in camadas:
        i0 = int(t0 * SR)
        k = min(len(a), n - i0)
        if k > 0:
            out[i0:i0 + k] += a[:k] * g
    return out


def reverb(x, dur=0.8, mix=0.3, predelay=0.015):
    """Reverberação de espaço aberto por convolução (FFT) com uma resposta ao impulso sintética: ruído com
    queda exponencial, os agudos morrendo mais rápido que os graves (absorção do ar). Devolve o sinal seco
    + o molhado, com a cauda acrescentada no fim (o começo do som não se move: a sincronia continua)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(7)
    ir = banda(r.normal(0, 1, n), 60, 1800) * np.exp(-t / (dur / 6)) +         banda(r.normal(0, 1, n), 1800, 11000) * np.exp(-t / (dur / 14)) * 0.6
    ir[:int(predelay * SR)] = 0.0
    ir /= np.sqrt((ir ** 2).sum()) + 1e-9
    m = len(x) + n
    L = 1 << (m - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[:m]
    seco = np.concatenate([x, np.zeros(n)])
    wet *= np.abs(x).max() / (np.abs(wet).max() + 1e-9)
    return seco + mix * wet


def longe(x):
    """A mesma pedra ouvida de longe: o ar come os agudos (passa-baixa ~2,2 kHz), o ataque amacia e a
    reverberação pesa mais que o som direto."""
    abafado = banda(x, 30, 2200)
    return norm(reverb(abafado, 1.1, 0.75, 0.03), 0.9)


FONTES = os.path.join(ROOT, 'assets', 'sfx_fontes', 'pedra')
FONTE = {}


def fonte(nome):
    """Gravação CC0 de assets/sfx_fontes/pedra (ogg/flac, 44,1-96 kHz) em mono 44,1 kHz, pico 1, aparada
    para o ATAQUE cair na amostra 0 (o som começa no instante exato do contato: sem 'adiantar' nem atrasar)."""
    if nome not in FONTE:
        import soundfile
        from scipy.signal import resample_poly
        arq = next(f for f in os.listdir(FONTES) if os.path.splitext(f)[0] == nome)
        a, sr = soundfile.read(os.path.join(FONTES, arq), always_2d=True)
        a = a.mean(axis=1)
        if sr != SR:
            from math import gcd
            g = gcd(SR, sr)
            a = resample_poly(a, SR // g, sr // g)
        a = a / (np.abs(a).max() + 1e-9)
        i = max(0, int(np.argmax(np.abs(a) > 0.08)) - int(0.0015 * SR))
        a = a[i:].copy()
        k = int(0.001 * SR)
        a[:k] *= np.linspace(0, 1, k)
        FONTE[nome] = a
    return FONTE[nome]


PEQUENAS = ['bfh1_rock_falling_04', 'bfh1_rock_falling_05', 'bfh1_rock_falling_06', 'bfh1_rock_falling_07',
            'bfh1_rock_falling_08', 'bfh1_rock_hit_01', 'bfh1_hit_05', 'bfh1_hit_11', 'qubodupImpactStone']
ENTULHO = ['bfh1_rock_falling_01', 'bfh1_rock_falling_02', 'bfh1_rock_breaking_01', 'bfh1_rock_falling_08']


def satura(x, k=2.2):
    """Saturação suave (tanh): o pico do estalo fica onde está e o corpo sobe - a pedra soa mais cheia e se
    ouve por cima da música sem precisar de mais volume."""
    x = x / (np.abs(x).max() + 1e-9)
    return np.tanh(k * x) / np.tanh(k)


def encaixe(semente):
    """Lasca de mármore batendo na estátua: uma pedra pequena de verdade batendo em pedra (gravação), o tom
    um pouco acima (lasca menor que a pedra gravada); às vezes um quique curtinho logo depois."""
    r = np.random.default_rng(semente)
    n = int(0.5 * SR)
    a = PEQUENAS[(semente - 1) % len(PEQUENAS)]
    b = PEQUENAS[(semente + 3) % len(PEQUENAS)]
    golpe = decai(tom(fonte(a), r.uniform(1.0, 1.2)), 0.06)
    corpo = decai(tom(fonte('qubodupImpactStone'), r.uniform(1.1, 1.35)), 0.06)
    quique = decai(tom(fonte(b), r.uniform(1.3, 1.6)), 0.03)
    seco = mix(n, (golpe, 0.0, 1.0), (corpo, 0.0, 0.75), (quique, r.uniform(0.045, 0.085), r.uniform(0.15, 0.3)))
    return norm(reverb(satura(seco), 0.6, 0.2), 0.95)


def assenta(semente):
    """Tambor de mármore pousando no lugar: um pedregulho de verdade caindo (boulder_drop) com o tom um pouco
    abaixo (peça maior), o baque surdo de um bloco por baixo, o entulho chocalhando em volta e a pedra ainda se
    acomodando numa batidinha depois."""
    r = np.random.default_rng(semente)
    n = int(1.0 * SR)
    k = r.uniform(0.8, 0.95)
    golpe = tom(fonte('boulder_drop_0'), k)
    baque = decai(tom(fonte('bfh1_hit_02'), k * r.uniform(0.9, 1.05)), 0.25)
    bloco = decai(tom(fonte('bfh1_hit_06'), r.uniform(0.75, 0.9)), 0.15)
    entulho = tom(fonte(ENTULHO[semente % len(ENTULHO)]), r.uniform(0.85, 1.0))
    t1 = r.uniform(0.11, 0.17)
    acomoda = decai(tom(fonte(PEQUENAS[semente % len(PEQUENAS)]), r.uniform(0.7, 0.85)), 0.06)
    estalo = decai(tom(fonte('qubodupImpactStone'), r.uniform(0.65, 0.8)), 0.08)     # o contato, nítido em t=0
    seco = mix(n, (golpe, 0.0, 0.75), (baque, 0.0, 0.6), (bloco, 0.0, 0.9), (estalo, 0.0, 0.8),
               (entulho, r.uniform(0.02, 0.05), 0.35), (acomoda, t1, 0.3))
    return norm(reverb(satura(seco, 1.8), 0.9, 0.28), 0.95)


def arrasto(n, fontes, k_tom, seg=(0.25, 0.6), xf=0.08):
    """Pedra arrastada contínua: trechos de gravações de raspagem com o tom abaixado (pedra grande), colados
    com cruzamento suave e cada um começando num ponto sorteado (sem repetição audível)."""
    out = np.zeros(n)
    j = 0
    kx = int(xf * SR)
    while j < n:
        src = tom(fonte(fontes[rng.integers(0, len(fontes))]), rng.uniform(*k_tom))
        L = min(len(src) - 1, int(rng.uniform(*seg) * SR) + kx)
        i0 = rng.integers(0, max(1, len(src) - L))
        p = src[i0:i0 + L].copy()
        rampa = np.ones(len(p))
        rampa[:kx] = np.sin(np.linspace(0, np.pi / 2, kx)) ** 2
        rampa[-kx:] = np.cos(np.linspace(0, np.pi / 2, kx)) ** 2
        k = min(len(p), n - j)
        out[j:j + k] += (p * rampa)[:k] * rng.uniform(0.7, 1.0)
        j += len(p) - kx
    return out


def moer(dur=3.4):
    """As lascas se juntando: pedra raspando em pedra (gravações de raspagem, uma oitava abaixo) com o arrasto
    grave de um pedregulho por baixo e lascas estalando de vez em quando."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    raspa = arrasto(n, ['scrape-1', 'scrape-2', 'scrape-5', 'scrape-8'], (0.55, 0.75))
    pedregulho = arrasto(n, ['move_boulder_0'], (0.75, 0.95), seg=(0.3, 0.55))
    estalos = np.zeros(n)
    for _ in range(16):
        p = decai(tom(fonte(PEQUENAS[rng.integers(0, len(PEQUENAS))]), rng.uniform(1.3, 1.9)), 0.04)
        estalos += mix(n, (p, rng.uniform(0.2, dur - 0.4), rng.uniform(0.15, 0.4)))
    s = norm(raspa) * 0.7 + norm(pedregulho) * 0.6 + norm(estalos) * 0.35
    forma = np.clip(t / 0.3, 0, 1) * np.clip((dur - t) / 0.6, 0, 1) * lenta(n, 3, 0.25)
    return norm(s * forma, 0.9)


def erguer(dur=1.9):
    """A estátua subindo do plinto: o pedregulho arrastado (move_boulder) e a raspagem cada vez mais fortes,
    lascas estalando pelo caminho e, em dur - 0,36 s (o fim da subida no jogo), o assentamento: o pedregulho
    caindo com o baque e o entulho."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    fim = dur - 0.36
    sobe = norm(arrasto(n, ['move_boulder_0'], (0.7, 0.85), seg=(0.25, 0.45))) * 0.8 + \
        norm(arrasto(n, ['scrape-2', 'scrape-1', 'scrape-8'], (0.5, 0.65))) * 0.55
    sobe *= np.clip(t / 0.15, 0, 1) * (0.35 + 0.65 * np.clip(t / fim, 0, 1) ** 1.2) * np.clip((fim + 0.06 - t) / 0.08, 0, 1)
    for _ in range(8):
        p = decai(tom(fonte(PEQUENAS[rng.integers(0, len(PEQUENAS))]), rng.uniform(1.2, 1.7)), 0.05)
        sobe += mix(n, (p, rng.uniform(0.2, fim - 0.1), rng.uniform(0.15, 0.35)))
    golpe = mix(n, (tom(fonte('boulder_drop_0'), 0.78), fim, 0.75), (decai(tom(fonte('bfh1_hit_02'), 0.8), 0.3), fim, 0.6),
                (decai(tom(fonte('bfh1_hit_06'), 0.75), 0.15), fim, 0.9),
                (decai(tom(fonte('qubodupImpactStone'), 0.6), 0.1), fim, 0.8),
                (tom(fonte('bfh1_rock_falling_01'), 0.85), fim + 0.03, 0.35),
                (decai(tom(fonte('bfh1_rock_falling_07'), 0.8), 0.06), fim + 0.14, 0.25))
    return norm(reverb(norm(sobe) * 0.7 + satura(golpe, 1.8), 1.0, 0.3), 0.95)


def ressoa(dur=3.0):
    """O mármore cantando: sino de pedra em 392 Hz, parciais inarmônicos, e um brilho agudo por cima."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    base = 392.0
    s = np.zeros(n)
    for k, (razao, amp, dec) in enumerate(((1.0, 1.0, 1.4), (2.76, 0.7, 1.0), (5.40, 0.5, 0.6), (8.93, 0.3, 0.35),
                                           (1.5, 0.35, 1.1), (13.3, 0.15, 0.22))):
        s += amp * np.sin(2 * np.pi * base * razao * t * (1 + 0.0015 * k) + k) * np.exp(-t / dec)
    brilho = banda(rng.normal(0, 1, n), 3500, 10000) * env(n, 0.15, 0.7)
    return norm(norm(s) + norm(brilho) * 0.15, 0.85)


if __name__ == '__main__':
    save('estatua_moer', norm(reverb(moer(), 0.9, 0.25), 0.9))
    for nome in os.listdir(OUT):                     # versões antigas (o número de variações mudou)
        if nome.startswith(('estatua_encaixe_', 'pedra_assenta_')):
            os.remove(os.path.join(OUT, nome))
    for i in range(1, 7):                            # 6 variações de perto e as mesmas de longe
        e, a = encaixe(i), assenta(10 + i)
        save(f'estatua_encaixe_{i}', e)
        save(f'pedra_assenta_{i}', a)
        save(f'estatua_encaixe_longe_{i}', longe(e))
        save(f'pedra_assenta_longe_{i}', longe(a))
    save('estatua_erguer', erguer())
    save('estatua_ressoa', ressoa())
