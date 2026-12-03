"""
bake_ceu_limbo.py - Gera o céu do Limbo: um panorama EQUIRRETANGULAR de nebulosa, todo calculado em código.

Uso (a partir da raiz do projeto):
    python tools/bake_ceu_limbo.py          -> assets/textures/ceu_limbo.png e ceu_limbo.json

Como funciona:
1. Cada pixel (u, v) do panorama é uma DIREÇÃO na esfera: longitude φ = 2πu, colatitude θ = πv,
   d = (sen θ cos φ, cos θ, sen θ sen φ) - a mesma convenção do shader do céu (engine/render_gpu.py, SKYBOX_FS).
2. As nuvens são RUÍDO DE VALOR 3D em fBm (soma de oitavas, cada uma com o dobro da frequência e metade da
   amplitude), amostrado em d. Como o ruído é avaliado na esfera (e não no retângulo), não há costura na
   borda u = 0/1 nem distorção nos polos.
3. A faixa galáctica é uma faixa em volta de um grande círculo: brilho ~ exp(-(d·N / largura)²), recortada por
   faixas de poeira (o fBm em frequência alta escurece o centro).
4. Um núcleo dourado fica na direção da luz do Limbo (o Sol do panorama), e o json guarda a coluna u dele para o
   jogo girar o céu e casar o brilho com a direção da luz (set_skybox).
5. Estrelas: pontos aleatórios na esfera, carimbados no panorama (mais largos em x perto dos polos, onde um
   pixel cobre menos longitude), algumas com um brilho em cruz.
6. Mapeamento de tons 1 - e^(-k·c) para os brilhos não estourarem, e saída em sRGB de 8 bits.
"""
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 2048, 1024
LUZ = np.array([0.35, 0.85, 0.25])           # direção da luz no Limbo (scenes/fase9_camera.py, draw_limbo)
SUN_U = 0.25                                 # coluna do panorama onde fica o núcleo dourado


def value_noise3(p, seed):
    """Ruído de valor 3D: valores aleatórios nos vértices da grade inteira, interpolação trilinear suavizada."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    w = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        x, y, z = i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz
        n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (seed * 2654435761)
        n = (n ^ (n >> 13)) * 1274126177
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    c = {}
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                c[dx, dy, dz] = h(dx, dy, dz)
    x0 = c[0, 0, 0] * (1 - w[..., 0]) + c[1, 0, 0] * w[..., 0]
    x1 = c[0, 1, 0] * (1 - w[..., 0]) + c[1, 1, 0] * w[..., 0]
    x2 = c[0, 0, 1] * (1 - w[..., 0]) + c[1, 0, 1] * w[..., 0]
    x3 = c[0, 1, 1] * (1 - w[..., 0]) + c[1, 1, 1] * w[..., 0]
    y0 = x0 * (1 - w[..., 1]) + x1 * w[..., 1]
    y1 = x2 * (1 - w[..., 1]) + x3 * w[..., 1]
    return y0 * (1 - w[..., 2]) + y1 * w[..., 2]


def fbm(p, oct=6, seed=0):
    s, a, tot = 0.0, 0.5, 0.0
    for k in range(oct):
        s = s + a * value_noise3(p * (2 ** k), seed + k)
        tot += a
        a *= 0.5
    return s / tot


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    U, V = np.meshgrid(u, v)
    phi, th = 2 * np.pi * U, np.pi * V
    d = np.stack([np.sin(th) * np.cos(phi), np.cos(th), np.sin(th) * np.sin(phi)], axis=-1)
    y = d[..., 1]

    # fundo: índigo no zênite, violeta perto do horizonte
    zen, hor = np.array([0.003, 0.002, 0.012]), np.array([0.030, 0.012, 0.055])
    t = smooth(-0.05, 0.9, y)[..., None]
    c = hor * (1 - t) + zen * t

    print('nuvens...')
    n1 = fbm(d * 2.1 + 3.0, 6, 11)
    n2 = fbm(d * 3.3 - 5.0, 6, 23)
    n3 = fbm(d * 7.0 + 1.0, 5, 37)
    alto = smooth(-0.25, 0.35, y)[..., None]
    neb_mag = smooth(0.50, 0.82, n1)[..., None] ** 1.5 * np.array([0.62, 0.08, 0.55])
    neb_tea = smooth(0.54, 0.84, n2)[..., None] ** 1.5 * np.array([0.03, 0.30, 0.52])
    c = c + (neb_mag * 0.9 + neb_tea * 0.75) * (0.55 + 0.6 * n3[..., None]) * alto

    # faixa galáctica em volta de um grande círculo inclinado
    N = np.array([0.55, 0.45, -0.70]); N /= np.linalg.norm(N)
    b = np.exp(-((d @ N) / 0.13) ** 2)
    poeira = smooth(0.50, 0.72, fbm(d * 9.0 + 4.0, 5, 51))
    galax = b * (0.55 + 0.45 * n3) * (1 - 0.85 * poeira * b)
    c = c + galax[..., None] * np.array([0.42, 0.36, 0.34]) * alto

    # núcleo dourado na direção da luz (girado para a coluna SUN_U)
    L = LUZ / np.linalg.norm(LUZ)
    el = math.asin(L[1])
    a = 2 * np.pi * SUN_U
    S = np.array([math.cos(el) * math.cos(a), math.sin(el), math.cos(el) * math.sin(a)])
    ang = np.arccos(np.clip(d @ S, -1, 1))
    c = c + (np.exp(-(ang / 0.06) ** 2) * 2.2)[..., None] * np.array([1.0, 0.86, 0.6])
    c = c + (np.exp(-(ang / 0.35) ** 2) * 0.55)[..., None] * np.array([0.95, 0.62, 0.32])
    c = c + (np.exp(-(ang / 0.9) ** 2) * 0.12)[..., None] * np.array([0.7, 0.35, 0.5])

    # estrelas
    print('estrelas...')
    g = np.random.default_rng(9)
    n = 14000
    sd = g.normal(0, 1, (n, 3)); sd /= np.linalg.norm(sd, axis=1, keepdims=True)
    br = g.pareto(2.2, n) * 0.22 + 0.08
    tint = g.uniform(0, 1, n)
    scol = np.stack([0.85 + 0.15 * tint, 0.85 + 0.05 * tint, 1.0 - 0.25 * tint], 1)
    su = (np.arctan2(sd[:, 2], sd[:, 0]) / (2 * np.pi)) % 1.0
    sv = np.arccos(np.clip(sd[:, 1], -1, 1)) / np.pi
    px, py = (su * W).astype(int) % W, np.clip((sv * H).astype(int), 0, H - 1)
    wide = np.clip(1.0 / np.maximum(np.sin(sv * np.pi), 0.05), 1, 12).astype(int)
    for k in range(n):
        val = scol[k] * br[k]
        x0, y0 = px[k], py[k]
        for dx in range(-(wide[k] // 2), wide[k] // 2 + 1):
            c[y0, (x0 + dx) % W] += val
        if br[k] > 1.2:                      # estrelas fortes: brilho em cruz
            for r in range(1, 6):
                f = val * 0.35 / r
                if 0 <= y0 - r and y0 + r < H:
                    c[y0 - r, x0] += f; c[y0 + r, x0] += f
                for s in (-1, 1):
                    c[y0, (x0 + s * r * wide[k]) % W] += f

    # tons e sRGB
    c = 1 - np.exp(-c * 1.35)
    c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(np.clip(c, 0, 1), 1 / 2.4) - 0.055)
    img = (np.clip(c, 0, 1) * 255).astype(np.uint8)
    out = os.path.join(ROOT, 'assets/textures/ceu_limbo.png')
    import pygame
    pygame.image.save(pygame.surfarray.make_surface(img.transpose(1, 0, 2)), out)
    with open(os.path.join(ROOT, 'assets/textures/ceu_limbo.json'), 'w') as f:
        json.dump({'sun_u': SUN_U}, f)
    print('salvo', out)


if __name__ == '__main__':
    sys.exit(main())
