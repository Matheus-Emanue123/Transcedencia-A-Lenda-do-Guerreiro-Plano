"""Thumbnail do trailer para o YouTube (1280x720): metade 2D (pixel art) e metade 3D (Vorax).

python thumbnail.py   ->   thumbnail.png
"""
import os
import numpy as np
import cv2
os.environ['SDL_VIDEODRIVER'] = 'dummy'
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
W, H = 1280, 720
pygame.init()
pygame.display.set_mode((1, 1))
FONT_M = os.path.join(PROJ, 'assets', 'fonts', 'MedievalSharp.ttf')
FONT_P = os.path.join(PROJ, 'assets', 'fonts', 'PressStart2P.ttf')
GREEN, G_MID, G_DIM, G_BG = (90, 255, 120), (40, 150, 64), (16, 60, 26), (6, 18, 9)
GOLD = (248, 206, 104)


def frame(name, t):
    cap = cv2.VideoCapture(os.path.join(HERE, 'rec', f'cine_{name}.mp4'))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * 30))
    ok, f = cap.read()
    return f


def to_surf(bgr):
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    return pygame.image.frombuffer(rgb.tobytes(), (rgb.shape[1], rgb.shape[0]), 'RGB').convert()


# ------------------------------------------------------------------ fundo 3D: Vorax de boca aberta
f = frame('vorax_sopro', 2.0)
f = cv2.resize(f[40:], (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255     # tira a faixa da barra superior
z, cx, cy = 1.28, 0.66, 0.35                     # zoom no dragão
M = np.float32([[z, 0, W / 2 - z * cx * W + 170], [0, z, H / 2 - z * cy * H]])
f = cv2.warpAffine(f, M, (W, H), borderMode=cv2.BORDER_REFLECT)
f = np.clip(f * 1.08, 0, 1)
lum = f.mean(axis=2, keepdims=True)
f = np.clip(lum + (f - lum) * 1.35, 0, 1)                                       # saturação
f = f * 0.88 + 0.12 * f * f * (3 - 2 * f)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
f *= np.clip(1.15 - 0.55 * (((xx - W * 0.68) / W) ** 2 + ((yy - H * 0.42) / H) ** 2) * 2.2, 0.25, 1)[..., None]
f *= np.clip(1.0 - np.clip((yy - H * 0.62) / (H * 0.38), 0, 1) ** 1.4 * 0.75, 0, 1)[..., None]   # escurece embaixo (título)
bg3d = to_surf((f * 255).astype(np.uint8))

# ------------------------------------------------------------------ metade 2D: grade de pixels + Sir Lineu
CELL = 16
pix = pygame.Surface((W, H))
pix.fill(G_BG)
rnd = np.random.default_rng(7)
for gy in range(0, H, CELL):
    for gx in range(0, W, CELL):
        if rnd.random() < 0.05:
            pygame.draw.rect(pix, G_DIM, (gx + 1, gy + 1, CELL - 2, CELL - 2))
for gx in range(0, W, CELL):
    pygame.draw.line(pix, (12, 34, 16), (gx, 0), (gx, H))
for gy in range(0, H, CELL):
    pygame.draw.line(pix, (12, 34, 16), (0, gy), (W, gy))
# chão e casinhas do prólogo, em pixels
ground = 560
pygame.draw.rect(pix, G_MID, (0, ground, W, CELL))
for gx in range(0, W, CELL * 2):
    pygame.draw.rect(pix, G_DIM, (gx, ground + CELL, CELL, CELL))
sheet = pygame.image.load(os.path.join(PROJ, 'assets', 'sprites', 'dungeon.png')).convert_alpha()


def tile(idx):
    # Tiny Dungeon (Kenney): tiles 16x16 sem espaçamento (mesma conta de engine/assets.py)
    per = sheet.get_width() // 16
    x, y = (idx % per) * 16, (idx // per) * 16
    return sheet.subsurface((x, y, 16, 16)).copy()


def green(t):
    """Pinta o tile no verde monocromático de Planícia (luminância -> 3 tons)."""
    a = pygame.surfarray.pixels_alpha(t).copy()
    rgb = pygame.surfarray.array3d(t).astype(np.float32)
    L = rgb.mean(axis=2)
    out = np.zeros_like(rgb)
    pal = [np.array((8, 34, 14)), np.array(G_MID), np.array(GREEN), np.array((210, 255, 220))]
    q = np.clip((L / 255 * 4.2).astype(int), 0, 3)
    for i, c in enumerate(pal):
        out[q == i] = c
    s = pygame.Surface(t.get_size(), pygame.SRCALPHA)
    pygame.surfarray.blit_array(s, out.astype(np.uint8))
    pygame.surfarray.pixels_alpha(s)[:] = a
    return s


knight = green(tile(97))
K = 22                                              # 16 px * 22 = 352 px
big = pygame.transform.scale(knight, (16 * K, 16 * K))
kx, ky = 70, ground - 16 * K - 40
# brilho atrás do cavaleiro
glow = pygame.Surface((W, H), pygame.SRCALPHA)
for r in range(260, 0, -8):
    a = int(36 * (1 - r / 260) ** 1.5)
    pygame.draw.circle(glow, (90, 255, 120, a), (kx + 8 * K, ky + 8 * K), r)
pix.blit(glow, (0, 0))
# contorno claro de 1 "pixel" do sprite, para a silhueta destacar do fundo
sil = pygame.mask.from_surface(big).to_surface(setcolor=(120, 255, 150, 255), unsetcolor=(0, 0, 0, 0))
for dx, dy in ((-K, 0), (K, 0), (0, -K), (0, K)):
    pix.blit(sil, (kx + dx, ky + dy))
pix.blit(big, (kx, ky))

# ------------------------------------------------------------------ a "rasgadura": pixels se desfazendo do 2D para o 3D
out = bg3d.copy()
split = np.zeros((H // CELL + 1, W // CELL + 1), bool)
for j in range(split.shape[0]):
    y = j * CELL
    edge = 470 + 120 * (y / H) - 60 * (y / H) ** 2       # fronteira inclinada
    for i in range(split.shape[1]):
        x = i * CELL
        d = x - edge
        if d < 0 or (d < 150 and rnd.random() < (1 - d / 150) ** 2.2):
            split[j, i] = True
mask = pygame.Surface((W, H), pygame.SRCALPHA)
for j in range(split.shape[0]):
    for i in range(split.shape[1]):
        if split[j, i]:
            pygame.draw.rect(mask, (255, 255, 255, 255), (i * CELL, j * CELL, CELL, CELL))
pix_m = pix.copy().convert_alpha()
pix_m.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
# borda brilhante nos quadrados da fronteira
edge_s = pygame.Surface((W, H), pygame.SRCALPHA)
for j in range(split.shape[0]):
    for i in range(split.shape[1]):
        if split[j, i] and (i + 1 < split.shape[1] and not split[j, i + 1]):
            pygame.draw.rect(edge_s, (150, 255, 170, 230), (i * CELL, j * CELL, CELL, CELL), 2)
        elif not split[j, i] and i > 0 and split[j, i - 1] and rnd.random() < 0.5:
            pygame.draw.rect(edge_s, (150, 255, 170, 110), (i * CELL + 3, j * CELL + 3, CELL - 6, CELL - 6), 1)
out.blit(pix_m, (0, 0))
out.blit(edge_s, (0, 0))


# ------------------------------------------------------------------ textos
def outlined(msg, path, size, col, outline, ow, glow=None):
    fnt = pygame.font.Font(path, size)
    base = fnt.render(msg, True, col)
    w, h = base.get_size()
    pad = ow + 24
    s = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
    if glow:
        g = fnt.render(msg, True, glow)
        gs = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        gs.blit(g, (pad, pad))
        for sc in (0.08, 0.16):
            t = pygame.transform.smoothscale(gs, (max(1, int(gs.get_width() * sc)), max(1, int(gs.get_height() * sc))))
            s.blit(pygame.transform.smoothscale(t, gs.get_size()), (0, 0))
    o = fnt.render(msg, True, outline)
    for dx in range(-ow, ow + 1):
        for dy in range(-ow, ow + 1):
            if dx * dx + dy * dy <= ow * ow:
                s.blit(o, (pad + dx, pad + dy))
    s.blit(fnt.render(msg, True, outline), (pad + ow // 2 + 3, pad + ow // 2 + 5))
    s.blit(base, (pad, pad))
    return s


title = outlined('TRANSCENDÊNCIA', FONT_M, 132, GOLD, (34, 14, 4), 7, glow=(255, 150, 40))
out.blit(title, title.get_rect(center=(W // 2, 612)))
t2 = outlined('2D', FONT_P, 58, GREEN, (4, 20, 8), 5)
out.blit(t2, t2.get_rect(topleft=(18, 14)))
t3 = outlined('3D', FONT_M, 92, (255, 255, 255), (60, 20, 10), 6, glow=(255, 120, 40))
out.blit(t3, t3.get_rect(topright=(W - 22, -2)))
arrow = outlined('>>', FONT_P, 40, (200, 255, 210), (4, 20, 8), 4)
out.blit(arrow, arrow.get_rect(midleft=(150, 58)))
# selo TRAILER
badge = pygame.Surface((196, 52), pygame.SRCALPHA)
pygame.draw.rect(badge, (200, 30, 30), badge.get_rect(), border_radius=10)
pygame.draw.rect(badge, (255, 220, 200), badge.get_rect(), 3, border_radius=10)
bt = pygame.font.Font(FONT_P, 22).render('TRAILER', True, (255, 255, 255))
badge.blit(bt, bt.get_rect(center=(98, 27)))
out.blit(badge, badge.get_rect(topright=(W - 30, 112)))

pygame.image.save(out, os.path.join(HERE, 'thumbnail.png'))
print('ok')
