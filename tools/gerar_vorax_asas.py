"""Anima o Vorax parado (assets/sprites/vorax_parado.png) batendo a asa, a partir do próprio sprite.

    python tools/gerar_vorax_asas.py [--preview]

Saída: assets/sprites/vorax_asas.png  NFRAMES quadros lado a lado, da altura do sprite parado e PAD_R
colunas mais largos à direita (o canto de cima à esquerda coincide com o do parado, então o peito,
Assets.DRAGON_HIT, fica no mesmo pixel em todos).

Como funciona (é uma transformação 2D por pixel, como na Fase IV):
  1. separa a asa do corpo por uma fronteira por linha (WING_MIN_X); o resto é a "base";
  2. a cada quadro, cada pixel da asa vai para  p' = pivô + R(θ) · S(1, s) · (p - pivô),
     com o ombro como pivô: s vai de 1 (asa erguida, o sprite original) passando por ~0 (asa de perfil)
     até negativo (asa abaixada, espelhada para baixo e mais escura: é o lado de baixo da membrana);
  3. a força da transformação cresce com a distância ao ombro (a raiz da asa fica presa ao corpo);
  4. cada pixel é dividido em SUB x SUB amostras antes de ir para o destino (sem buracos), sem antialias;
  5. o corpo sobe um pouco quando a asa desce (o empuxo), e o contorno é refeito em volta da asa movida.
"""
import math
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pygame

SRC = os.path.join(ROOT, 'assets', 'sprites', 'vorax_parado.png')
OUT = os.path.join(ROOT, 'assets', 'sprites', 'vorax_asas.png')
NFRAMES = 8
SUB = 4
PIVOT = (30.5, 31.0)            # ombro (onde o osso da asa encontra as costas)
OUTLINE = (7, 11, 12)           # o contorno do próprio sprite
PAD_R = 8                       # colunas extras à direita: a ponta da asa sai do quadro original


def wing_min_x(y):
    """Primeira coluna da asa em cada linha (à esquerda ficam cabeça, chifres e espinhos)."""
    if y < 10:
        return 30
    if y <= 17:
        return 24                   # a garra do polegar da asa
    if y <= 28:
        return 28
    if y <= 32:
        return 29
    if y <= 37:
        return 27
    return 999


def split(arr):
    h, w = arr.shape[:2]
    wing = np.zeros((h, w), bool)
    for y in range(h):
        for x in range(wing_min_x(y), min(w, 44 if y >= 35 else w)):
            wing[y, x] = arr[y, x, 3] > 127
    return wing


def pose(phase):
    """Escala vertical s e giro θ da asa numa fase 0..1 do batimento (0 = erguida)."""
    c = math.cos(2 * math.pi * phase)
    s = 0.28 + 0.72 * c if c > 0 else 0.28 + 1.0 * c       # 1 -> -0.72
    theta = math.radians(-14 * math.sin(2 * math.pi * phase))   # a ponta faz um "8": vai à frente na descida
    return s, theta


def frame(arr, wing, phase):
    h, w = arr.shape[:2]
    s, theta = pose(phase)
    out = arr.copy()
    out[wing] = 0
    # raiz da asa que fica por cima do dorso: preenche com o vermelho escuro do corpo
    for y in range(29, 38):
        for x in range(24, 32):
            if wing[y, x] and math.hypot(x + .5 - PIVOT[0], y + .5 - PIVOT[1]) < 7:
                out[y, x] = (113, 9, 15, 255)
    dark = s < 0
    ct, st = math.cos(theta), math.sin(theta)
    layer = np.zeros_like(arr)
    ys, xs = np.nonzero(wing)
    off = (np.arange(SUB) + 0.5) / SUB
    for y, x in zip(ys, xs):
        col = arr[y, x].astype(float)
        if dark:
            col[:3] *= 0.78
        for oy in off:
            for ox in off:
                px, py = x + ox - PIVOT[0], y + oy - PIVOT[1]
                k = min(1.0, max(0.0, (math.hypot(px, py) - 2.0) / 6.0))     # raiz presa ao corpo
                k = k * k * (3 - 2 * k)
                sy = 1 + (s - 1) * k
                th = theta * k
                qx, qy = px, py * sy
                c2, s2 = math.cos(th), math.sin(th)
                dx, dy = c2 * qx - s2 * qy, s2 * qx + c2 * qy
                X, Y = int(math.floor(dx + PIVOT[0])), int(math.floor(dy + PIVOT[1]))
                if 0 <= X < w and 0 <= Y < h:
                    layer[Y, X] = col
    moved = layer[:, :, 3] > 0
    # contorno de 1 px em volta da asa onde ela passa sobre o vazio ou sobre o corpo
    ring = np.zeros_like(moved)
    ring[1:] |= moved[:-1]
    ring[:-1] |= moved[1:]
    ring[:, 1:] |= moved[:, :-1]
    ring[:, :-1] |= moved[:, 1:]
    ring &= ~moved
    if dark:                                            # asa abaixada passa na frente do corpo: contorna
        out[ring] = OUTLINE + (255,)
    else:
        out[ring & (out[:, :, 3] == 0)] = OUTLINE + (255,)
    out[moved] = layer[moved]
    # empuxo: o corpo inteiro sobe até 2 px quando a asa desce
    lift = int(round(2 * max(0.0, -math.cos(2 * math.pi * phase)) ** 0.7))
    if lift:
        out = np.concatenate([out[lift:], np.zeros_like(out[:lift])], 0)
    return out


def main():
    pygame.init()
    img = pygame.image.load(SRC)
    arr = np.transpose(pygame.surfarray.pixels3d(img), (1, 0, 2)).copy()
    alpha = np.transpose(pygame.surfarray.pixels_alpha(img), (1, 0)).copy()
    arr = np.dstack([arr, alpha]).astype(np.uint8)
    arr = np.concatenate([arr, np.zeros((arr.shape[0], PAD_R, 4), np.uint8)], 1)
    wing = split(arr)
    h, w = arr.shape[:2]
    sheet = pygame.Surface((w * NFRAMES, h), pygame.SRCALPHA)
    for i in range(NFRAMES):
        f = frame(arr, wing, i / NFRAMES)
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.surfarray.pixels3d(surf)[:] = np.transpose(f[:, :, :3], (1, 0, 2))
        pygame.surfarray.pixels_alpha(surf)[:] = np.transpose(f[:, :, 3], (1, 0))
        sheet.blit(surf, (i * w, 0))
    pygame.image.save(sheet, OUT)
    print('vorax_asas.png', sheet.get_size())
    if '--preview' in sys.argv:
        k = 6
        big = pygame.Surface((sheet.get_width() * k, h * k))
        big.fill((90, 90, 120))
        big.blit(pygame.transform.scale(sheet, big.get_size()), (0, 0))
        p = sys.argv[sys.argv.index('--preview') + 1]
        pygame.image.save(big, p)


if __name__ == '__main__':
    main()
