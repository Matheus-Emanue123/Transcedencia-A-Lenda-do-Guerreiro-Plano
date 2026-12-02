"""bake_ceu_chao.py - céu e texturas de detalhe do chão da Planícia transcendida (Fase IX, depois do Limbo).

Fontes (Poly Haven, CC0) em assets/textures/src_polyhaven:
  * kloofendal_48d_partly_cloudy_puresky - panorama equirretangular do céu (versão "tonemapped" em JPG);
  * leafy_grass_diff_2k (chão) e dirt_floor_diff_2k (caminho) - texturas fotográficas de chão.

Saídas em assets/textures:
  * ceu_planicia.jpg      - o panorama reduzido a 4096 x 2048;
  * chao_detalhe.png      - TEXTURA DE DETALHE do gramado: só a luminância da foto, normalizada em torno de 0,5 e
                            levemente suavizada (o jogo multiplica pelo verde dele: o relevo vem da foto, a cor não);
  * caminho_detalhe.png   - idem para a terra do caminho;
  * ceu_planicia.json     - direção do Sol no panorama (u) e a cor média do horizonte (para a névoa combinar).

python tools/bake_ceu_chao.py
"""
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'assets/textures/src_polyhaven')
DST = os.path.join(ROOT, 'assets/textures')


def detail(pygame, src, dst, size=1024, blur=1):
    s = pygame.transform.smoothscale(pygame.image.load(src), (size, size))
    a = pygame.surfarray.array3d(s).astype(np.float32)
    lum = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    for _ in range(blur):                     # suaviza um pouco (menos "foto", mais pincel); a borda continua contínua
        lum = (lum + np.roll(lum, 1, 0) + np.roll(lum, -1, 0) + np.roll(lum, 1, 1) + np.roll(lum, -1, 1)) / 5
    lum = (lum - lum.mean()) / (lum.std() + 1e-6)
    v = np.clip(0.5 + 0.18 * lum, 0, 1) * 255
    out = pygame.surfarray.make_surface(np.dstack([v, v, v]).astype(np.uint8))
    pygame.image.save(out, dst)


def main():
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    import pygame
    pygame.init()
    pygame.display.set_mode((1, 1))
    sky_src = os.path.join(SRC, 'kloofendal_48d_partly_cloudy_puresky_4k.jpg')
    sky = pygame.image.load(sky_src)
    sky = pygame.transform.smoothscale(sky, (4096, 2048))
    pygame.image.save(sky, os.path.join(DST, 'ceu_planicia.jpg'))
    a = pygame.surfarray.array3d(sky).astype(np.float32)          # (x, y, 3)
    lum = a.mean(axis=2)
    upper = lum[:, :1024]
    sx, sy = np.unravel_index(np.argmax(upper), upper.shape)       # o ponto mais claro do céu é o Sol
    horizon = a[:, 1000:1030].reshape(-1, 3).mean(axis=0)
    info = {'sun_u': float(sx / 4096), 'sun_v': float(sy / 2048), 'horizon': [int(c) for c in horizon]}
    with open(os.path.join(DST, 'ceu_planicia.json'), 'w') as f:
        json.dump(info, f)
    print('céu:', info)
    detail(pygame, os.path.join(SRC, 'leafy_grass_diff_2k.jpg'), os.path.join(DST, 'chao_detalhe.png'))
    detail(pygame, os.path.join(SRC, 'dirt_floor_diff_2k.jpg'), os.path.join(DST, 'caminho_detalhe.png'))
    print('ok')


if __name__ == '__main__':
    main()
