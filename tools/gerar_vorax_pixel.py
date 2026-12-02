"""Gera os sprites em pixel art do Vorax (padrão Kenney Tiny Dungeon dos personagens: contorno
escuro de 1 px, 3 tons chapados por material, luz vinda de cima), com as cores do modelo 3D
(VORAX_PALETTE em tools/bake_gltf.py).

    python tools/gerar_vorax_pixel.py

Saída (em escala 1x; o jogo amplia por inteiros, sem suavizar):
  assets/sprites/vorax_voo.png     6 quadros lado a lado, voando para a DIREITA (asas batendo)
  assets/sprites/vorax_parado.png  só com --parado (o sprite atual do jogo é outra arte; não regrave)

Como funciona: o dragão é modelado como peças vetoriais (fita do corpo, asas, chifres, espinhos)
rasterizadas SEM antialias numa tela pequena; cada pixel guarda o id da peça. Depois, por regra:
  * tom claro na borda de cima da silhueta e escuro na de baixo (luz chapada de cima);
  * contorno de 1 px em volta da silhueta e entre camadas (asa da frente x corpo x asa de trás).
"""
import math
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np
import pygame

from engine import ink

OUT_DIR = os.path.join(ROOT, 'assets', 'sprites')
NFRAMES = 6
OUTLINE = (63, 38, 49)          # contorno dos sprites da Kenney

(FAR_WING, FAR_BONE, FAR_LEG, TAIL_TIP, SPIKE, BODY, BELLY, LEG, HORN, HEAD, EYE, NEAR_WING, NEAR_BONE,
 MOUTH, CLAW) = range(15)

# paleta oficial do Vorax (a mesma do modelo 3D da Fase IX), em escuro / base / claro
V = dict(scale=(176, 34, 30), membrane=(88, 18, 24), belly=(214, 168, 104), horn=(34, 30, 30), eye=(255, 214, 40))
RED = ((118, 20, 24), V['scale'], (214, 62, 46))
BELLY_T = ((168, 112, 70), V['belly'], (240, 204, 150))
MEMB = ((60, 12, 18), V['membrane'], (120, 26, 30))
BONE = ((120, 20, 24), (156, 30, 28), (196, 52, 40))          # dedos da asa: vermelho do corpo
HORN_T = ((22, 18, 20), V['horn'], (92, 80, 84))
EYE_T = (V['eye'], V['eye'], (255, 246, 170))


def _dim(t, k=0.72):
    return tuple(tuple(int(c * k) for c in col) for col in t)


COLORS = {BODY: RED, HEAD: RED, LEG: RED, BELLY: BELLY_T, NEAR_WING: MEMB, NEAR_BONE: BONE, FAR_WING: _dim(MEMB),
          FAR_BONE: _dim(BONE), FAR_LEG: _dim(RED), SPIKE: HORN_T, TAIL_TIP: HORN_T, HORN: HORN_T, CLAW: HORN_T,
          EYE: EYE_T, MOUTH: ((96, 12, 20),) * 3}
FLAT = (NEAR_WING, FAR_WING, NEAR_BONE, FAR_BONE, EYE, MOUTH)


# ------------------------------------------------------------------ geometria
def bez(p0, p1, p2, p3, n=24):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def bez2(p0, p1, p2, n=14):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.array, (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def ribbon(center, width):
    c = np.asarray(center, float)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    w = np.array([width(x) for x in np.linspace(0, 1, len(c))])[:, None] / 2
    return np.vstack([c + n * w, (c - n * w)[::-1]])


def chain(*segs):
    out = []
    for s in segs:
        s = [tuple(p) for p in s]
        out += s if not out else s[1:]
    return out


def arc(path):
    p = np.asarray(path, float)
    return p, np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]


def at(p, cs, s):
    return np.array([np.interp(s, cs, p[:, 0]), np.interp(s, cs, p[:, 1])])


def normal(p, cs, s, ds=2.0):
    a, c = at(p, cs, max(0, s - ds)), at(p, cs, min(cs[-1], s + ds))
    d = c - a
    d /= np.linalg.norm(d) + 1e-9
    return d, np.array([d[1], -d[0]])


def offset(path, width, side=1.0):
    p, cs = arc(path)
    return [tuple(at(p, cs, s) + side * normal(p, cs, s)[1] * width(s / cs[-1])) for s in cs]


def spikes(path, size, n, lean=0.45, sink=6):
    p, cs = arc(path)
    L = cs[-1]
    out = []
    for i in range(n):
        u = (i + 0.5) / n
        s, sz = u * L, size(u)
        d, nn = normal(p, cs, s)
        a = at(p, cs, max(0, s - sz * 0.42)) - nn * sink
        c = at(p, cs, min(L, s + sz * 0.42)) - nn * sink
        out.append([tuple(a), tuple(at(p, cs, s) + nn * sz + d * sz * lean), tuple(c)])
    return out


def scallop(a, b, toward, k=0.28):
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return [tuple(q) for q in bez2(a, (m[0] + (toward[0] - m[0]) * k, m[1] + (toward[1] - m[1]) * k), b)]


def shift(a, dx, dy, fill):
    """a deslocado de (dx, dy) sem dar a volta nas bordas (o que sai entra como `fill`)."""
    out = np.full_like(a, fill)
    W, H = a.shape
    out[max(0, dx):W + min(0, dx), max(0, dy):H + min(0, dy)] = a[max(0, -dx):W - max(0, dx), max(0, -dy):H - max(0, dy)]
    return out


# ------------------------------------------------------------------ rasterização em pixel art
def render(parts, size, xform, group, glow=None, colors=None, shade_depth=1):
    """parts: [(camada, polígono em unidades de projeto)] na ordem de pintura;
    xform(x, y) -> pixel; group[camada] = profundidade (0 = fundo) para o contorno interno."""
    Wc, Hc = size
    ids = np.full((Wc, Hc), -1, np.int16)
    tmp = pygame.Surface((Wc, Hc))
    for layer, poly in parts:
        tmp.fill((0, 0, 0))
        pygame.draw.polygon(tmp, (255, 255, 255), [xform(x, y) for x, y in poly])
        ids[pygame.surfarray.array_red(tmp) > 0] = layer
    out = np.zeros((Wc, Hc, 4), np.uint8)
    inside = ids >= 0
    gid = np.vectorize(lambda v: group.get(int(v), -1))(ids)
    up, dn = shift(ids, 0, 1, -1), shift(ids, 0, -1, -1)
    gup, gdn = shift(gid, 0, 1, -1), shift(gid, 0, -1, -1)
    pal = {**COLORS, **(colors or {})}
    for layer in np.unique(ids[inside]):
        dark, base, light = pal[int(layer)]
        m = ids == layer
        top = (up < 0) | (gup < gid) | ((layer == BODY) & (up == SPIKE))
        bot = (dn < 0) | (gdn < gid)
        for k in range(2, shade_depth + 1):                    # sombra mais funda (peças grandes)
            d2, g2 = shift(ids, 0, -k, -1), shift(gid, 0, -k, -1)
            bot |= (d2 < 0) | (g2 < gid) | (d2 == LEG)
        col = np.broadcast_to(np.array(base, np.uint8), out[..., :3].shape)
        if layer not in FLAT:
            col = np.where(top[..., None], light, col)
            col = np.where((bot & ~top)[..., None], dark, col)
        elif layer in (NEAR_WING, FAR_WING):
            col = np.where(bot[..., None], dark, col)
        out[m, :3] = col[m]
        out[m, 3] = 255
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):          # contorno entre camadas
        nb = shift(gid, dx, dy, -1)
        out[inside & (nb >= 0) & (nb < gid), :3] = OUTLINE
    ring = np.zeros_like(inside)                               # contorno externo (8 vizinhos)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            ring |= shift(inside, dx, dy, False)
    ring &= ~inside
    out[ring, :3] = OUTLINE
    out[ring, 3] = 255
    eye = ids == EYE
    if glow and eye.any():                                     # brilho de 1 px em volta do olho
        g = np.zeros_like(eye)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            g |= shift(eye, dx, dy, False)
        g &= ~eye & inside
        out[g, :3] = (out[g, :3] * 0.4 + np.array(glow) * 0.6).astype(np.uint8)
    surf = pygame.Surface((Wc, Hc), pygame.SRCALPHA)
    pygame.surfarray.blit_array(surf, out[..., :3])
    pygame.surfarray.pixels_alpha(surf)[...] = out[..., 3]
    return surf


# ------------------------------------------------------------------ voo (virado para a direita)
FLY_GROUP = {FAR_WING: 0, FAR_BONE: 0, FAR_LEG: 0, TAIL_TIP: 1, SPIKE: 1, BODY: 1, BELLY: 1, LEG: 1, HORN: 1,
             HEAD: 1, EYE: 1, MOUTH: 1, NEAR_WING: 2, NEAR_BONE: 2}
FLY = dict(spikes=0, spike=5.4, thick=1.08, horn=1.6, span=1.08)


def fly_parts(phase, cfg=FLY):
    th = math.radians(18 + 52 * math.cos(phase))          # ângulo da asa: +70 (alto) .. -34 (baixo)
    bob = -2.2 * math.sin(phase + 0.6)                     # o corpo sobe quando a asa desce
    P = []

    def add(layer, poly):
        P.append((layer, np.asarray(poly, float) + [0, bob]))
    spine = np.vstack([bez((82, 30), (74, 31), (67, 33), (58, 34), 10),          # pescoço
                       bez((58, 34), (48, 35), (38, 35), (30, 33), 10),          # tronco
                       bez((30, 33), (20, 31), (12, 26), (2, 22), 14)])          # cauda
    L = len(spine)
    wid = cfg['thick']

    def w(u):
        k = u * (L - 1)
        if k < 10:
            return (8.5 + 7 * (k / 10) ** 1.3) * wid
        if k < 20:
            return (15.5 - 4.5 * ((k - 10) / 10) ** 1.5) * wid
        return max(1.6, 11 * wid * (1 - (k - 20) / (L - 21)) ** 1.1)
    sh = np.array([55.0, 29.5]) + [0, bob]
    span = 50 * cfg['span']

    def wing(sx, sy, k, layer, bone):
        def pt(u, c):
            return np.array([sx - c - 13 * u * abs(math.sin(th)),
                             sy - span * k * u * math.sin(th) + span * k * u * math.cos(th) * 0.25])
        wrist = (0.52, -15)                                  # braço sobe e avança
        tips = [(1.0, -6), (0.88, 8), (0.68, 19), (0.42, 27), (0.02, 21)]
        outline = [pt(0, -4), pt(0.28, -11), pt(*wrist)]
        for (u0, c0), (u1, c1) in zip(tips, tips[1:]):
            outline.append(pt(u0, c0))
            um, cm = (u0 + u1) / 2, (c0 + c1) / 2
            outline.append(pt(um + (wrist[0] - um) * 0.3, cm + (wrist[1] - cm) * 0.3))   # festão
        outline.append(pt(*tips[-1]))
        P.append((layer, np.array(outline)))
        wr = pt(*wrist)
        for u, c in tips[:4]:                                # dedos
            q = pt(u, c)
            P.append((bone, np.array([wr + [-.5, -.5], q + [-.5, -.5], q + [.5, .5], wr + [.5, .5]])))
        P.append((bone, np.array([pt(0, -4) + [1.2, 0], pt(0.28, -11) + [1.2, 0], wr + [1.2, 0], wr + [-1, 1],
                                  pt(0.28, -11) + [-1, 1], pt(0, -4) + [-1, 0]])))     # braço
    wing(sh[0] + 9, sh[1] - 3, 0.84, FAR_WING, FAR_BONE)
    add(FAR_LEG, ribbon(bez((64, 40), (62, 45), (58, 47), (55, 48), 8), lambda u: 4.5 - 2 * u))
    add(FAR_LEG, ribbon(bez((38, 40), (36, 46), (31, 48), (27, 49), 8), lambda u: 5.5 - 2.5 * u))
    tip = spine[-1] + [0, bob]
    add(TAIL_TIP, [tip + [3, -1], tip + [-4, -5], tip + [-7, 1], tip + [-3, 4]])
    top = ribbon(spine, lambda u: w(u) - 1.2)[L:][::-1]
    n_sp = cfg['spikes']
    for i in range(n_sp):
        k = int(2 + (L - 6) * i / max(1, n_sp - 1))
        a, b, m = top[max(0, k - 1)], top[min(L - 1, k + 1)], top[k]
        d = b - a
        d /= np.linalg.norm(d) + 1e-9
        nn = np.array([-d[1], d[0]])
        if nn[1] > 0:
            nn = -nn
        sz = cfg['spike'] * (0.7 if k < 6 else 1.3 if k < 20 else max(0.5, 1.0 - (k - 20) / 30))
        bw = max(1.6, sz * 0.5)
        add(SPIKE, [m - d * bw - nn * 1.5, m + nn * sz + d * sz * 0.6, m + d * bw - nn * 1.5])
    add(BODY, ribbon(spine, w))
    under = ribbon(spine, w)[:L]
    inner = ribbon(spine, lambda u: w(u) * 0.2)[:L]
    add(BELLY, np.vstack([under[1:24], inner[1:24][::-1]]))
    add(LEG, ribbon(bez((58, 39), (57, 44), (54, 47), (50, 49), 8), lambda u: 5 - 2 * u))
    add(LEG, ribbon(bez((34, 38), (33, 45), (29, 48), (24, 50), 8), lambda u: 6.5 - 3 * u))
    hl = cfg['horn']
    add(HORN, ribbon(bez((84, 25), (79, 21), (75, 17), (73, 13 - 3 * hl), 8), lambda u: 3.0 * (1 - u) + 0.7))
    add(HORN, ribbon(bez((81, 26), (77, 24), (73, 23), (69, 21 - hl), 6), lambda u: 2.2 * (1 - u) + 0.6))
    add(HEAD, [(99, 31.5), (97.5, 28.5), (92, 27), (87, 24.5), (81, 24), (77.5, 27), (78, 33), (83, 35.5),
               (91, 35), (98, 33.5)])
    add(EYE, [(87, 27.4), (89.6, 27.4), (89.6, 29.4), (87, 29.4)])
    add(MOUTH, [(99, 32.6), (86, 32.6), (86, 33.6), (99, 33.6)])
    wing(sh[0], sh[1], 1.0, NEAR_WING, NEAR_BONE)
    return P


def fly_frames(width=58):
    s = width / 100
    size = (width + 2, int(round(80 * s)) + 2)
    return [render(fly_parts(2 * math.pi * k / NFRAMES), size, lambda x, y: (x * s + 1, y * s + 24 * s), FLY_GROUP,
                   glow=V['eye'])
            for k in range(NFRAMES)]


# ------------------------------------------------------------------ parado (virado para a esquerda)
# Mesmas proporções da ilustração original (pixel (u, v) da imagem de 458x291 -> projeto):
# pescoço grosso quase vertical, chifre longo para trás, asa curta erguida, espinhos grandes.
STAND_GROUP = {FAR_WING: 0, FAR_BONE: 0, NEAR_WING: 0, NEAR_BONE: 0, FAR_LEG: 0, TAIL_TIP: 1, SPIKE: 1, BODY: 1,
               BELLY: 1, LEG: 2, HORN: 1, HEAD: 1, EYE: 1, MOUTH: 1, CLAW: 2}
SPIKE_STAND = ((34, 30, 30), (64, 56, 60), (116, 104, 110))


def U(*uv):
    return [(2.1 * u - 481, 2.1 * v - 311) for u, v in uv]


def UB(*uv, n=22):
    return bez(*U(*uv), n=n)


def stand_parts():
    P = []
    head_top = chain(UB((6, 64), (14, 54), (26, 48), (38, 46)), UB((38, 46), (48, 40), (60, 38), (70, 47)))
    neck_back = UB((70, 47), (100, 60), (124, 90), (132, 126))
    back = UB((132, 126), (165, 140), (220, 160), (268, 182))
    tail_top = chain(UB((268, 182), (330, 200), (390, 204), (425, 190)), UB((425, 190), (442, 182), (452, 168), (458, 148)))
    tail_bot = chain(UB((458, 148), (458, 182), (440, 206), (405, 216)), UB((405, 216), (360, 228), (310, 228), (272, 232)))
    belly = UB((272, 232), (240, 250), (170, 252), (122, 240))
    chest = chain(UB((122, 240), (86, 228), (74, 190), (78, 145)), UB((78, 145), (82, 115), (72, 100), (56, 96)))
    jaw = chain(UB((56, 96), (40, 92), (22, 90), (9, 86)), UB((9, 86), (4, 80), (3, 70), (6, 64)))
    body = chain(head_top, neck_back, back, tail_top, tail_bot, belly, chest, jaw)
    head = chain(head_top, UB((70, 47), (78, 70), (72, 92), (56, 96)), jaw)
    # asa curta erguida (atrás do corpo), apontando para trás
    root_f, elbow, wrist = U((150, 150))[0], U((150, 100))[0], U((166, 62))[0]
    f = U((270, 96), (262, 132), (230, 150))
    root_b = U((196, 156))[0]
    wing = chain(bez(root_f, (root_f[0] - 14, root_f[1] - 50), (elbow[0] - 6, elbow[1] + 30), elbow),
                 bez(elbow, (elbow[0] + 2, elbow[1] - 30), (wrist[0] - 10, wrist[1] + 10), wrist),
                 bez(wrist, (wrist[0] + 90, wrist[1] - 10), (f[0][0] - 60, f[0][1] - 30), f[0]),
                 scallop(f[0], f[1], wrist), scallop(f[1], f[2], wrist), scallop(f[2], root_b, wrist))
    fingers = [bez2(wrist, ((wrist[0] + q[0]) / 2, (wrist[1] + q[1]) / 2 - 10), q, n=10) for q in f[1:]]
    sx, sy = U((185, 150))[0]
    far = lambda pts: [((x - sx) * 0.75 + sx + 40, (y - sy) * 0.78 + sy + 4) for x, y in pts]
    P.append((FAR_WING, far(wing)))
    for fl in fingers:
        P.append((FAR_BONE, far(ribbon(fl, lambda u: 14))))
    P.append((NEAR_WING, wing))
    for fl in fingers:
        P.append((NEAR_BONE, ribbon(fl, lambda u: 16)))
    legs_near = [[tuple(q) for q in ink.chaikin(np.array(U((92, 200), (150, 198), (162, 236), (148, 262), (154, 288),
                                                           (86, 288), (96, 276), (114, 266), (110, 238), (94, 222)),
                                                         float), 2)],
                 [tuple(q) for q in ink.chaikin(np.array(U((192, 196), (252, 186), (282, 218), (274, 250), (268, 270),
                                                           (280, 288), (194, 288), (208, 276), (232, 266), (226, 248),
                                                           (198, 232)), float), 2)]]
    for lg, dx in zip(legs_near, (34, 40)):
        P.append((FAR_LEG, [(x + dx, y - 10) for x, y in lg]))
    P.append((TAIL_TIP, U((452, 164), (448, 118), (466, 150))))
    size = lambda u: (20 + 70 * math.exp(-((u - 0.40) / 0.13) ** 2) + 46 * math.exp(-((u - 0.95) / 0.05) ** 2)
                      + 22 * math.exp(-((u - 0.78) / 0.08) ** 2))
    for sp in spikes(chain(neck_back, back, tail_top), size, 16):
        P.append((SPIKE, sp))
    P.append((SPIKE, [U((14, 88))[0], U((6, 108))[0], U((28, 92))[0]]))         # esporão do queixo
    P.append((BODY, body))
    # ventre: faixa clara do peito até a cauda
    under = chain(tail_bot, belly, chest)
    p, cs = arc(under)
    sub = [tuple(at(p, cs, s)) for s in np.linspace(0.10 * cs[-1], 0.93 * cs[-1], 70)]
    inner = offset(sub, lambda u: 46 * math.sin(math.pi * u) ** 0.7, -1)
    P.append((BELLY, sub + inner[::-1]))
    for lg in legs_near:
        P.append((LEG, lg))
    P.append((SPIKE, U((272, 246), (290, 240), (276, 258))))                    # esporão da pata
    for c in (UB((88, 288), (82, 288), (78, 286), (76, 283), n=6), UB((100, 288), (94, 288), (90, 286), (88, 283), n=6),
              UB((196, 288), (190, 288), (186, 286), (184, 283), n=6), UB((208, 288), (202, 288), (198, 286), (196, 283),
                                                                          n=6)):
        P.append((CLAW, ribbon(c, lambda u: 16 - 8 * u)))
    P.append((HEAD, head))
    for h, w0 in ((UB((48, 44), (62, 26), (80, 12), (102, 4)), 26), (UB((62, 46), (74, 34), (86, 30), (98, 30)), 16)):
        P.append((HORN, ribbon(h, lambda u, w0=w0: w0 * (1 - u) + 6)))
    ex, ey = U((38, 62))[0]
    P.append((EYE, [(ex - 10, ey - 7), (ex + 10, ey - 7), (ex + 10, ey + 7), (ex - 10, ey + 7)]))
    P.append((MOUTH, ribbon(UB((6, 76), (20, 78), (34, 80), (50, 84), n=10), lambda u: 12)))
    return P


STAND_W = 72


def stand_frame(width=STAND_W):
    s = width / 1000                    # projeto: x em [-481, 519]
    size = (width + 2, int(round(660 * s)) + 2)
    return render(stand_parts(), size, lambda x, y: ((x + 485) * s + 1, (y + 345) * s + 1), STAND_GROUP,
                  glow=V['eye'], colors={SPIKE: SPIKE_STAND, TAIL_TIP: SPIKE_STAND}, shade_depth=3)


def main():
    pygame.init()
    fr = fly_frames()
    fw, fh = fr[0].get_size()
    sheet = pygame.Surface((fw * NFRAMES, fh), pygame.SRCALPHA)
    sheet.fill((0, 0, 0, 0))
    for i, f in enumerate(fr):
        sheet.blit(f, (i * fw, 0))
    pygame.image.save(sheet, os.path.join(OUT_DIR, 'vorax_voo.png'))
    # o Vorax parado do jogo é outra arte; este script só regrava o antigo com --parado
    if '--parado' in sys.argv:
        st = stand_frame()
        pygame.image.save(st, os.path.join(OUT_DIR, 'vorax_parado.png'))
        print('vorax_parado.png', st.get_size())
    print('vorax_voo.png', sheet.get_size())


if __name__ == '__main__':
    main()
