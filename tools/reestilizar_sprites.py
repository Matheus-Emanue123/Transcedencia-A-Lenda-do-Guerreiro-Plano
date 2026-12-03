"""Reestiliza os tiles da Kenney (Tiny Dungeon / Tiny Town, 16x16) no estilo do Vorax 2D.

    python tools/reestilizar_sprites.py [--preview PASTA]

O Vorax (assets/sprites/vorax_parado.png) quase não tem contorno: a silhueta fecha com um escuro do próprio
material (vermelho-sangue, não preto), e cada material tem muitos tons - degradê de claro (em cima, à
esquerda) a escuro (embaixo), manchas de escamas e um vermelho que varia de pixel a pixel. Os tiles da
Kenney são chapados, com um contorno marrom-arroxeado grosso. Este script leva um ao outro, tile por
tile, só com regras (nada redesenhado à mão):

  1. amplia o tile por F (1, 2 ou 3) com Scale2x / Scale3x: as diagonais ficam arredondadas e os
     pixels continuam da paleta original (é pixel art, sem antialias);
  2. cada área de cor vira um degradê numa rampa de 7 tons (sombra puxada para o roxo, luz para o
     amarelo): o tom sai da posição do pixel na área (topo claro, base escura, direita mais escura),
     de um ruído em manchas (as escamas), de um ruído fino e de um pontilhado ordenado (Bayer 4x4)
     que mistura os degraus da rampa;
  3. o contorno: ampliado, perde a camada de fora (fica com 1 px); o que sobra deixa de ser preto e
     vira o tom mais fundo do material vizinho, só um pouco puxado para o escuro - uma borda, não um traço;
  4. saturação e contraste sobem um pouco, para conversar com o vermelho do Vorax.

Na borda do tile a área é tratada como contínua (o vizinho é outro tile) e o ruído repete com o
tamanho do tile, então pisos e paredes continuam emendando sem costura quando repetidos.

Saída: assets/sprites/estilo/{dungeon,town}_x{1,2,3}.png  (tiles de 16*F px, mesma grade do original)
"""
import colorsys
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pygame

SRC = os.path.join(ROOT, 'assets', 'sprites')
OUT = os.path.join(SRC, 'estilo')
PACKS = ('dungeon', 'town')
FACTORS = (1, 2, 3)
T = 16
KENNEY_INK = {(63, 38, 49), (61, 33, 45)}      # contorno da Kenney
INK = np.array((9, 9, 12), float)               # o escuro mais fundo do Vorax
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47


# ------------------------------------------------------------------ cor
def _hsv_shift(c, dh_to, dh, ks, kv, add):
    r, g, b = (v / 255 for v in c)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s > 0.08:                                   # cinzas não giram de matiz
        d = ((dh_to - h + 0.5) % 1.0) - 0.5
        h = (h + max(-dh, min(dh, d))) % 1.0
    s = min(1.0, s * ks)
    v = min(1.0, max(0.0, v * kv + add))
    return tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, s, v))


def grade(c):
    """Correção geral: um pouco mais de saturação e de contraste."""
    r, g, b = (v / 255 for v in c)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    s = min(1.0, s * 1.12)
    v = min(1.0, max(0.0, 0.5 + (v - 0.5) * 1.1 - 0.02))
    return tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, s, v))


_RAMP = {}
STEPS = range(-3, 4)
KV = {-3: 0.42, -2: 0.58, -1: 0.76, 0: 0.9, 1: 1.0, 2: 1.1, 3: 1.2}


def ramp(c):
    """Rampa de 7 tons de uma cor (índices -3..3): a sombra gira para o roxo e satura, a luz gira
    para o amarelo e dessatura, como as escamas do Vorax (de (63, 6, 18) a (214, 62, 46))."""
    if c not in _RAMP:
        base = grade(c)
        r = {}
        for k in STEPS:
            if k <= 0:
                r[k] = _hsv_shift(base, 0.72, 0.016 * (1 - k), 1 + 0.05 * (1 - k), KV[k], 0.0)
            else:
                r[k] = _hsv_shift(base, 0.15, 0.014 * k, 1 - 0.05 * k, KV[k], 0.025 * k)
        _RAMP[c] = r
    return _RAMP[c]

# ------------------------------------------------------------------ ampliação (pixel art)
def scale2x(a):
    """EPX/Scale2x num mapa de índices (com volta nas bordas)."""
    B = np.roll(a, 1, 0); H = np.roll(a, -1, 0); D = np.roll(a, 1, 1); F = np.roll(a, -1, 1)
    e0 = np.where((D == B) & (B != F) & (D != H), D, a)
    e1 = np.where((B == F) & (B != D) & (F != H), F, a)
    e2 = np.where((D == H) & (D != B) & (H != F), D, a)
    e3 = np.where((H == F) & (D != H) & (B != F), F, a)
    out = np.empty((a.shape[0] * 2, a.shape[1] * 2), a.dtype)
    out[0::2, 0::2], out[0::2, 1::2], out[1::2, 0::2], out[1::2, 1::2] = e0, e1, e2, e3
    return out


def scale3x(a):
    """AdvMAME3x/Scale3x num mapa de índices (com volta nas bordas)."""
    r = lambda dy, dx: np.roll(np.roll(a, dy, 0), dx, 1)
    A, B, C = r(1, 1), r(1, 0), r(1, -1)
    D, E, F = r(0, 1), a, r(0, -1)
    G, H, I = r(-1, 1), r(-1, 0), r(-1, -1)
    c = (B != H) & (D != F)
    o = [[None] * 3 for _ in range(3)]
    o[0][0] = np.where(c & (D == B), D, E)
    o[0][1] = np.where(c & (((D == B) & (E != C)) | ((B == F) & (E != A))), B, E)
    o[0][2] = np.where(c & (B == F), F, E)
    o[1][0] = np.where(c & (((D == B) & (E != G)) | ((D == H) & (E != A))), D, E)
    o[1][1] = E
    o[1][2] = np.where(c & (((B == F) & (E != I)) | ((H == F) & (E != C))), F, E)
    o[2][0] = np.where(c & (D == H), D, E)
    o[2][1] = np.where(c & (((D == H) & (E != I)) | ((H == F) & (E != G))), H, E)
    o[2][2] = np.where(c & (H == F), F, E)
    out = np.empty((a.shape[0] * 3, a.shape[1] * 3), a.dtype)
    for y in range(3):
        for x in range(3):
            out[y::3, x::3] = o[y][x]
    return out


def upscale(a, f):
    return a if f == 1 else scale2x(a) if f == 2 else scale3x(a)


# ------------------------------------------------------------------ um tile
def _hash(x, y, seed):
    h = (int(x) * 73856093) ^ (int(y) * 19349663) ^ (int(seed) * 83492791)
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def value_noise(n, cell, seed):
    """Ruído em manchas (interpolado entre células), periódico no tamanho do tile: valores em -1..1."""
    m = max(1, n // cell)
    g = np.array([[_hash(i, j, seed) for i in range(m)] for j in range(m)]) * 2 - 1
    out = np.zeros((n, n))
    for y in range(n):
        for x in range(n):
            fx, fy = x / cell, y / cell
            i0, j0 = int(fx) % m, int(fy) % m
            i1, j1 = (i0 + 1) % m, (j0 + 1) % m
            tx, ty = fx - int(fx), fy - int(fy)
            tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
            a = g[j0, i0] * (1 - tx) + g[j0, i1] * tx
            b = g[j1, i0] * (1 - tx) + g[j1, i1] * tx
            out[y, x] = a * (1 - ty) + b * ty
    return out


def restyle_tile(idx_map, palette, f, seed):
    """idx_map: 16x16 de índices na paleta (-1 = transparente). Devolve RGBA (16f x 16f)."""
    u = upscale(idx_map, f)
    n = u.shape[0]
    ink_ids = [i for i, c in enumerate(palette) if c in KENNEY_INK]
    opaque = u >= 0
    is_ink = np.isin(u, ink_ids) if ink_ids else np.zeros_like(opaque)
    fill = opaque & ~is_ink
    out = np.zeros((n, n, 4), np.uint8)
    R = 8 * f
    blot = value_noise(n, 2 * f, seed)              # manchas (escamas)
    blot2 = value_noise(n, max(1, f), seed + 999)   # grão fino

    def run(dy, dx, y, x):
        """Quantos pixels da mesma cor seguem na direção (dy, dx), até R. Na borda do tile a área
        continua (o vizinho é outro tile, que pode ser a continuação dela)."""
        k = 0
        v = u[y, x]
        while k < R:
            yy, xx = y + (k + 1) * dy, x + (k + 1) * dx
            if not (0 <= yy < n and 0 <= xx < n):
                return R
            if u[yy, xx] != v:
                break
            k += 1
        return k

    for y in range(n):
        for x in range(n):
            if not fill[y, x]:
                continue
            up, down = run(-1, 0, y, x), run(1, 0, y, x)
            left, right = run(0, -1, y, x), run(0, 1, y, x)
            tall, wide = up + down + 1, left + right + 1
            light = 0.0
            if tall >= 2 * f:
                light += 1.7 * (0.5 - (up + 0.5) / tall)
                if up == 0:
                    light += 0.45                  # o fio de luz na borda de cima
                elif down == 0:
                    light -= 0.55                  # a base fecha mais escura
            if wide >= 2 * f:
                light += 0.55 * (0.5 - (left + 0.5) / wide)
                if right == 0:
                    light -= 0.3
            small = tall < 2 * f and wide < 2 * f
            k = 0.6 if small else 0.65 if (up == R and down == R) else 1.0   # piso liso: manchas mais leves
            tone = (1.9 * light + k * (0.75 * blot[y, x] + 0.35 * blot2[y, x])
                    + (0.0 if small else 0.75 * BAYER[y % 4, x % 4])
                    + 0.3 * (_hash(x, y, seed + 7) - 0.5))
            tone = int(max(-3, min(3, round(tone + 0.6))))   # +0.6: o tom do meio fica no "base"
            out[y, x, :3] = ramp(palette[u[y, x]])[tone]
            out[y, x, 3] = 255

    # contorno: ampliado, perde a camada de fora (fica com 1 px)
    ink = is_ink.copy()
    if f > 1:
        for y in range(n):
            for x in range(n):
                if not is_ink[y, x]:
                    continue
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    yy, xx, by, bx = y + dy, x + dx, y - dy, x - dx
                    if (0 <= yy < n and 0 <= xx < n and not opaque[yy, xx]
                            and 0 <= by < n and 0 <= bx < n and is_ink[by, bx]):
                        ink[y, x] = False
                        break
    # o que sobra vira o tom mais fundo do material vizinho (uma borda, não um traço preto)
    for y in range(n):
        for x in range(n):
            if not ink[y, x]:
                continue
            nb, edge = [], False
            for r in (1, 2, 3):
                for dy, dx in ((-r, 0), (r, 0), (0, -r), (0, r)):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < n and 0 <= xx < n:
                        if fill[yy, xx]:
                            nb.append(u[yy, xx])
                        elif r == 1 and not opaque[yy, xx]:
                            edge = True
                if nb:
                    break
            if nb:
                mat = max(set(nb), key=nb.count)
                deep = np.array(ramp(palette[mat])[-3], float)
                col = deep * (0.72 if edge else 0.85) + INK * (0.28 if edge else 0.15)
                if _hash(x, y, seed + 3) > 0.7:     # varia um pouco também, como o rebordo do Vorax
                    col = col * 1.15
            else:
                col = np.array((40, 22, 30), float)
            out[y, x, :3] = np.clip(col, 0, 255)
            out[y, x, 3] = 255
    return out


def restyle_sheet(surf, f):
    w, h = surf.get_size()
    rgb = np.transpose(pygame.surfarray.pixels3d(surf), (1, 0, 2)).copy()
    alpha = np.transpose(pygame.surfarray.pixels_alpha(surf), (1, 0)).copy()
    palette, lut = [], {}
    idx = np.full((h, w), -1, np.int32)
    for y in range(h):
        for x in range(w):
            if alpha[y, x] > 127:
                c = tuple(int(v) for v in rgb[y, x])
                if c not in lut:
                    lut[c] = len(palette)
                    palette.append(c)
                idx[y, x] = lut[c]
    out = np.zeros((h * f, w * f, 4), np.uint8)
    cols = w // T
    for ty in range(h // T):
        for tx in range(cols):
            tile = idx[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T]
            if (tile < 0).all():
                continue
            out[ty * T * f:(ty + 1) * T * f, tx * T * f:(tx + 1) * T * f] = \
                restyle_tile(tile, palette, f, ty * cols + tx)
    res = pygame.Surface((w * f, h * f), pygame.SRCALPHA)
    pygame.surfarray.pixels3d(res)[:] = np.transpose(out[:, :, :3], (1, 0, 2))
    pygame.surfarray.pixels_alpha(res)[:] = np.transpose(out[:, :, 3], (1, 0))
    return res


def main():
    pygame.init()
    pygame.display.set_mode((1, 1))
    os.makedirs(OUT, exist_ok=True)
    for pack in PACKS:
        src = pygame.image.load(os.path.join(SRC, pack + '.png')).convert_alpha()   # respeita o colorkey
        for f in FACTORS:
            res = restyle_sheet(src, f)
            pygame.image.save(res, os.path.join(OUT, '%s_x%d.png' % (pack, f)))
            print('%s_x%d.png' % (pack, f), res.get_size())
    if '--preview' in sys.argv:
        d = sys.argv[sys.argv.index('--preview') + 1]
        for pack in PACKS:
            a = pygame.image.load(os.path.join(SRC, pack + '.png')).convert_alpha()
            b = pygame.image.load(os.path.join(OUT, pack + '_x2.png'))
            big = pygame.Surface((a.get_width() * 4 * 2 + 16, a.get_height() * 4))
            big.fill((70, 70, 96))
            big.blit(pygame.transform.scale(a, (a.get_width() * 4, a.get_height() * 4)), (0, 0))
            big.blit(pygame.transform.scale(b, (a.get_width() * 4, a.get_height() * 4)), (a.get_width() * 4 + 16, 0))
            pygame.image.save(big, os.path.join(d, pack + '_cmp.png'))


if __name__ == '__main__':
    main()
