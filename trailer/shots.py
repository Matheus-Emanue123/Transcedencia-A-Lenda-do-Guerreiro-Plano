"""Roteiro do trailer: planos, textos, overlays e áudio (tempos em segundos do trailer)."""
FULL = 'rec/full.mp4'
INTRO = 'rec/intro.mp4'
TOTAL = 128.0
GOLD = (240, 200, 110)
PARCH = (236, 226, 200)
GLOW = (255, 170, 60)

G2D = {'sat': 1.1, 'con': 0.12}
G3D = {'sat': 1.12, 'con': 0.2, 'tint': (1.02, 1.0, 0.98)}
GGREY = {'sat': 0.9, 'con': 0.22, 'tint': (1.06, 1.0, 0.96)}

SHOTS = []
T = [0.0]


def shot(src, t_in, dur, kb=(1.0, 1.06, 0.5, 0.5), speed=1.0, grade=None, xf=0.0, fin=0.0, fout=0.0, at=None):
    t0 = T[0] if at is None else at
    SHOTS.append({'src': src, 'in': t_in, 't0': t0, 't1': t0 + dur, 'kb': kb, 'speed': speed,
                  'grade': grade or (G2D if src in (FULL, INTRO) else G3D), 'xf': xf, 'fin': fin, 'fout': fout})
    T[0] = t0 + dur


def cine(name):
    return f'rec/cine_{name}.mp4'


# ---------------------------------------------------------------- ATO 1: Planícia (2D)
T[0] = 3.0
shot(INTRO, 8.0, 4.6, kb=(1.85, 2.0, 0.42, 0.515, 0.12, 0.0), fin=1.2)          # o vilarejo verde
shot(INTRO, 86.0, 4.0, kb=(1.9, 2.05, 0.35, 0.52, 0.06, 0.0), xf=0.5)            # Lineu andando
shot(INTRO, 116.5, 4.4, kb=(2.2, 2.6, 0.77, 0.45), xf=0.4)                       # a voz de outra dimensão
shot(INTRO, 151.0, 3.1, kb=(2.0, 2.3, 0.77, 0.45), fout=0.5)                     # Volumar
# ---------------------------------------------------------------- ATO 2: as fases (montagem)
T[0] = 19.6
shot(FULL, 188.0, 2.6, kb=(1.6, 1.75, 0.3, 0.6))                                 # Fase I: Bresenham
shot(FULL, 223.5, 2.4, kb=(1.8, 2.0, 0.78, 0.38))                                # Fase I: o portal
shot(FULL, 283.0, 3.0, kb=(1.35, 1.45, 0.5, 0.37))                               # Fase II: cores
shot(FULL, 317.5, 2.9, kb=(1.45, 1.55, 0.5, 0.35))                               # Fase III: chroma key
shot(FULL, 419.0, 2.6, kb=(1.5, 1.6, 0.33, 0.42), speed=1.3)                     # Fase IV: matrizes
shot(FULL, 487.0, 2.4, kb=(1.5, 1.6, 0.31, 0.4))                                 # Fase V: viewport
shot(FULL, 573.5, 2.7, kb=(1.2, 1.3, 0.42, 0.55))                                # Fase VI: Bézier
shot(FULL, 638.0, 2.6, kb=(1.45, 1.55, 0.5, 0.36), speed=1.2)                    # Fase VII: projeção
shot(FULL, 722.0, 3.0, kb=(1.9, 2.1, 0.72, 0.38), speed=1.6, fout=0.25)          # Fase VIII: revolução
# ---------------------------------------------------------------- ATO 3: a terceira dimensão
T[0] = 43.5
shot(cine('abertura'), 0.0, 6.6, kb=(1.0, 1.04, 0.5, 0.5))
shot(cine('reino'), 0.3, 3.6, kb=(1.04, 1.1, 0.5, 0.5))
shot(cine('cristal'), 0.5, 2.9, kb=(1.0, 1.05, 0.5, 0.45), fout=0.35)
# 56.6 .. 60.0: tela preta - o rugido, depois VORAX
# ---------------------------------------------------------------- ATO 4: a batalha e a restauração
T[0] = 60.0
shot(cine('vorax_ataque'), 2.2, 2.8, kb=(1.0, 1.07, 0.5, 0.45))                 # a bola de fogo vem na câmera
shot(cine('vorax_sopro'), 0.0, 2.8, kb=(1.0, 1.06, 0.5, 0.5))                   # o sopro de fogo, de lado
shot(cine('vorax_ombro'), 1.0, 2.4, kb=(1.0, 1.05, 0.5, 0.5))                   # o contra-ataque
shot(cine('vorax_queda'), 1.2, 3.0, kb=(1.0, 1.08, 0.5, 0.5), fout=0.3)
shot(cine('cinza'), 0.5, 2.8, kb=(1.0, 1.05, 0.5, 0.5), grade=GGREY, fin=0.3)
shot(cine('santuario_forma'), 0.5, 3.0, kb=(1.0, 1.06, 0.5, 0.5), grade=GGREY)
shot(cine('castelo_ergue'), 1.5, 2.6, kb=(1.6, 1.75, 0.46, 0.45), grade=GGREY)
shot(cine('santuario_agua'), 0.5, 2.2, kb=(1.35, 1.45, 0.5, 0.45), grade=GGREY)
shot(cine('agua_jato'), 1.0, 2.2, kb=(1.5, 1.6, 0.44, 0.6), grade=GGREY)
shot(cine('santuario_luz'), 0.6, 3.0, kb=(1.0, 1.06, 0.5, 0.5), grade=GGREY)
shot(cine('luz_volta'), 3.0, 2.8, kb=(1.0, 1.05, 0.5, 0.5))
shot(cine('epi_praca'), 0.5, 2.8, kb=(1.0, 1.05, 0.5, 0.5))
shot(cine('epi_aldeao'), 0.5, 2.2, kb=(1.15, 1.22, 0.56, 0.5))
shot(cine('epi_fogos'), 0.5, 3.4, kb=(1.0, 1.05, 0.5, 0.5))
shot(cine('epi_final'), 0.0, 8.0, kb=(1.0, 1.08, 0.5, 0.5), grade={'sat': 1.1, 'con': 0.2, 'exp': 0.55}, fout=1.5)
# ---------------------------------------------------------------- EPÍLOGO: criadores e o cristal roxo
# 106 .. 115: preto (criadores)
shot(cine('cristal_roxo'), 3.5, 11.5, kb=(1.0, 1.12, 0.5, 0.42), speed=0.8, fin=2.2, at=115.0,
     grade={'sat': 1.25, 'con': 0.32, 'exp': 0.85, 'tint': (1.16, 0.86, 1.06)})
END = T[0]

# ---------------------------------------------------------------- textos
TEXTS = [
    {'msg': 'No Reino de Planícia...', 't0': 0.6, 't1': 3.2, 'size': 44, 'col': PARCH},
    {'msg': 'tudo tinha apenas largura e altura.', 't0': 3.6, 't1': 7.4, 'size': 40, 'col': PARCH, 'pos': (0.5, 0.78)},
    {'msg': 'Até que um cavaleiro feito de linhas', 't0': 8.6, 't1': 11.4, 'size': 38, 'col': PARCH, 'pos': (0.5, 0.78)},
    {'msg': 'ouviu uma voz de outra dimensão.', 't0': 12.4, 't1': 16.4, 'size': 38, 'col': PARCH, 'pos': (0.5, 0.78)},
    {'msg': 'Domine a Computação Gráfica', 't0': 16.9, 't1': 19.4, 'size': 46, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.78)},
    {'msg': 'Rasterize', 't0': 19.8, 't1': 24.5, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Pinte', 't0': 24.8, 't1': 27.4, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Recorte', 't0': 27.7, 't1': 30.3, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Transforme', 't0': 30.6, 't1': 32.9, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Mapeie', 't0': 33.2, 't1': 35.3, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Curve', 't0': 35.6, 't1': 37.9, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Projete', 't0': 38.2, 't1': 40.5, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'Revolucione', 't0': 40.8, 't1': 43.3, 'size': 52, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'até ver o mundo em três dimensões.', 't0': 44.6, 't1': 49.4, 'size': 42, 'col': PARCH, 'pos': (0.5, 0.8)},
    {'msg': 'Sete reinos foram achatados', 't0': 50.4, 't1': 53.6, 'size': 40, 'col': PARCH, 'pos': (0.5, 0.8)},
    {'msg': 'por um dragão.', 't0': 53.9, 't1': 56.5, 'size': 40, 'col': PARCH, 'pos': (0.5, 0.8)},
    {'msg': 'VORAX', 't0': 58.4, 't1': 59.95, 'size': 96, 'col': (255, 110, 70), 'glow': (255, 60, 20), 'zoom': 0.12,
     'fade': 0.25, 'fade_out': 0.1},
    {'msg': 'Restaure as cores', 't0': 71.2, 't1': 73.7, 'size': 44, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'a forma', 't0': 77.0, 't1': 79.3, 'size': 44, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'e a luz de Planícia.', 't0': 84.0, 't1': 86.7, 'size': 44, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.8)},
    {'msg': 'TRANSCENDÊNCIA', 't0': 98.0, 't1': 106.0, 'size': 104, 'col': GOLD, 'glow': GLOW, 'pos': (0.5, 0.44),
     'fade': 0.15, 'fade_out': 1.4, 'zoom': 0.05},
    {'msg': 'A Lenda do Cavaleiro Plano', 't0': 98.9, 't1': 106.0, 'size': 40, 'col': PARCH, 'pos': (0.5, 0.58),
     'fade': 0.8, 'fade_out': 1.4, 'zoom': 0.02},
    {'msg': 'Trabalho final de Computação Gráfica', 't0': 100.6, 't1': 106.0, 'size': 30, 'col': (200, 190, 170),
     'pos': (0.5, 0.76), 'fade': 0.8, 'fade_out': 1.4, 'zoom': 0.0},
    # criadores
    {'msg': 'Criado por', 't0': 107.0, 't1': 113.2, 'size': 30, 'col': GOLD, 'pos': (0.5, 0.33), 'fade': 0.9,
     'fade_out': 1.0, 'zoom': 0.0, 'back': 0.0},
    {'msg': 'Adrian Henrique de Abreu Paiva', 't0': 107.6, 't1': 113.2, 'size': 42, 'col': PARCH, 'pos': (0.5, 0.45),
     'fade': 0.9, 'fade_out': 1.0, 'zoom': 0.015, 'back': 0.0},
    {'msg': 'João Francisco Teles da Silva', 't0': 108.2, 't1': 113.2, 'size': 42, 'col': PARCH, 'pos': (0.5, 0.55),
     'fade': 0.9, 'fade_out': 1.0, 'zoom': 0.015, 'back': 0.0},
    {'msg': 'Matheus Emanuel da Silva', 't0': 108.8, 't1': 113.2, 'size': 42, 'col': PARCH, 'pos': (0.5, 0.65),
     'fade': 0.9, 'fade_out': 1.0, 'zoom': 0.015, 'back': 0.0},
]

# clarões (cortes de impacto); cores em BGR
FLASHES = [
    {'t': 43.5, 'dur': 0.9, 'k': 1.0},
    {'t': 60.0, 'dur': 0.4, 'k': 0.7, 'col': (1.0, 0.75, 0.5)},
    {'t': 62.2, 'dur': 0.45, 'k': 0.85, 'col': (0.35, 0.6, 1.0)},          # a bola de fogo explode na câmera
    {'t': 65.6, 'dur': 0.25, 'k': 0.5},
    {'t': 86.8, 'dur': 0.8, 'k': 0.9, 'col': (1.0, 0.92, 0.7)},
    {'t': 98.0, 'dur': 0.6, 'k': 0.8, 'col': (1.0, 0.85, 0.6)},
]
for t in (19.6, 22.2, 24.6, 27.6, 30.5, 33.1, 35.5, 38.2, 40.8):
    FLASHES.append({'t': t, 'dur': 0.18, 'k': 0.35})

# overlays de luz (modo screen)
FX = 'dl_fx/'
LEAKS = [
    {'src': FX + '46316.mp4', 't0': 0.0, 't1': 3.4, 'k': 0.35, 'fade': 0.8},              # partículas douradas no preto
    {'src': FX + '48011.mp4', 't0': 15.0, 't1': 19.6, 'k': 0.55, 'fade': 0.6},             # luz quente: a voz
    {'src': FX + '47282.mp4', 't0': 43.3, 't1': 47.5, 'k': 0.45, 'fade': 0.5, 'in': 3.0},  # clarão da revelação
    {'src': FX + '48494.mp4', 't0': 52.5, 't1': 56.6, 'k': 0.35, 'fade': 0.7},             # lens flare no cristal
    {'src': FX + '46236.mp4', 't0': 86.5, 't1': 90.6, 'k': 0.5, 'fade': 0.6, 'in': 4.0},    # a luz volta
    {'src': FX + '47285.mp4', 't0': 92.0, 't1': 106.0, 'k': 0.4, 'fade': 1.0},             # poeira no título
    {'src': FX + '46316.mp4', 't0': 97.6, 't1': 106.0, 'k': 0.35, 'fade': 1.0, 'in': 4.0},
    {'src': FX + '47285.mp4', 't0': 115.5, 't1': 126.5, 'k': 0.25, 'fade': 2.0, 'in': 2.0},  # poeira no cristal
]

# ---------------------------------------------------------------- áudio
M = 'dl_music/generic_trailer.mp3'
MUSIC = [
    {'file': M, 'in': 0.0, 'out': 43.5, 'at': 0.0, 'fo': 2.0},
    {'file': M, 'in': 63.5, 'out': 78.3, 'at': 41.5, 'fi': 2.0, 'fo': 0.5},       # corta para o rugido
    {'file': M, 'in': 80.6, 'out': 104.0, 'at': 58.6, 'fi': 0.6, 'fo': 1.0},      # a pancada de 1:22 cai em 60 s
    {'file': M, 'in': 116.0, 'out': 147.5, 'at': 81.0, 'fi': 1.0, 'fo': 5.0},     # final suave sob os créditos
]
S = 'dl_sfx/'
G = '../assets/sfx/'
ROAR = 'asetrate=44100*0.7,aresample=44100,aecho=0.8:0.75:140|320|600:0.5|0.35|0.2'
SFX = [
    {'file': S + '678.wav', 'at': 0.0, 'gain': 0.45, 'fo': 2.0},
    {'file': S + '2919.wav', 'at': 19.6, 'peak': 3.1, 'gain': 0.45},
    {'file': S + '2918.wav', 'at': 43.5, 'peak': 3.0, 'gain': 0.8},
    # tela preta: o rugido de Vorax (o rugido do jogo, mais grave e com eco)
    {'file': G + 'roar_2.wav', 'at': 56.9, 'gain': 1.0, 'af': ROAR},
    {'file': G + 'wings.wav', 'at': 58.2, 'gain': 0.7},
    {'file': S + '790.wav', 'at': 60.0, 'peak': 2.5, 'gain': 0.6},
    {'file': S + '2908.wav', 'at': 60.0, 'peak': 0.9, 'gain': 0.9},
    # o ataque: cuspe, bola de fogo e explosão na câmera
    {'file': G + 'roar_1.wav', 'at': 60.3, 'gain': 0.8},
    {'file': G + 'fireball.wav', 'at': 61.3, 'gain': 0.9},
    {'file': G + 'explosion.wav', 'at': 62.2, 'gain': 1.0},
    {'file': G + 'fireball.wav', 'at': 63.0, 'gain': 0.8},
    {'file': G + 'bolt_hit.wav', 'at': 66.2, 'gain': 0.7},
    {'file': G + 'dragon_die.wav', 'at': 68.4, 'gain': 0.8},
    {'file': S + '2919.wav', 'at': 86.8, 'peak': 3.1, 'gain': 0.5},
    {'file': S + '2908.wav', 'at': 98.0, 'peak': 0.9, 'gain': 0.9},
    {'file': S + '553.wav', 'at': 98.0, 'peak': 0.3, 'gain': 0.7},
    # o cristal roxo: sussurros (os mesmos dos santuários do jogo) e um baque grave no corte final
    {'file': G + 'whisper_loop.wav', 'at': 114.2, 'gain': 1.3, 'len': 12.3, 'fi': 3.0},
    {'file': S + '678.wav', 'at': 115.0, 'gain': 0.25, 'fo': 3.0},
    {'file': S + '553.wav', 'at': 126.5, 'peak': 0.3, 'gain': 0.55},
]
