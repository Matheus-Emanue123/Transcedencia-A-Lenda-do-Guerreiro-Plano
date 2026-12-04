"""Créditos finais: "Os Cinco Tecelões" - depois da última conversa com Volumar.

Segue a linguagem da abertura (scenes/abertura.py): um rolo de pergaminho que a câmera percorre
painel a painel. Em cada painel um dos deuses antigos nasce como na lenda - primeiro o traço de
tinta sépia, depois a aguada, e por fim a COR - e então faz, uma única vez, a sua coreografia de
criação (e depois fica vivo, flutuando e olhando em volta), enquanto os créditos daquela parte sobem
ao lado, como num filme. Deuses e textos alternam de lado de um painel para o outro. Por fim o livro
"A Arte dos Geômetras" se abre e mostra as Artes aprendidas.

Desenho dos deuses e das armas: ideia e esboços originais de Matheus Emanuel (tablet), redesenhados
como curvas de Bézier cúbicas e polígonos (design/deuses_design.html).

Computação gráfica aqui:
  * cada forma é um caminho no formato do SVG (M, L, C, Z): as curvas cúbicas são amostradas pela
    forma de Bernstein e viram polígonos (aguada / cor) e polilinhas (traço de tinta);
  * as partes móveis (cabeça, braços, armas, véu, fitas) são grupos com matriz homogênea 3x3
    T(pivô) · R(θ) · T(-pivô), animados por quadros-chave suavizados; o corpo inteiro tem a sua
    matriz (flutuar, o giro de dança de Bézia é uma escala S(cos θ, 1)); a barra das túnicas balança
    com um deslocamento proporcional à altura e o corpo "respira" com uma escala em y a partir dos pés;
  * o conteúdo em tons de cinza vira tinta sépia multiplicada pelo papel (como na abertura) e a
    camada de cor, com alfa, é composta por cima: a cor "floresce" sobre o pergaminho;
  * os créditos rolam com precisão de subpixel (interpolação linear entre linhas de pixels, com alfa
    pré-multiplicado), para deslizar sem saltos mesmo bem devagar;
  * a capa do livro gira em torno da lombada: escala x' = cos θ com um leve aumento da borda livre
    (uma perspectiva simples), e o pentagrama da capa acompanha a mesma transformação;
  * a sombra de Lúmen é a projeção da silhueta por cisalhamento; a esfera ganha volume com um
    degradê radial deslocado na direção da luz; faíscas e respingos são partículas (os respingos de
    Croma seguem um lançamento oblíquo e viram flores onde tocam o chão).

Música: assets/music/creditos.ogg - "Ending Scene" (orquestral) de nene, CC0, alongada por
tools/bake_musica_creditos.py. Sem ela, toca a trilha da abertura. Se a música for mais longa que os créditos, os painéis se alongam um pouco.
"""
import math
import os
import re

import numpy as np
import pygame

from engine.core import Scene, W, H
from engine.assets import font, wrap, ASSETS
from engine import cg, audio
from scenes.abertura import make_parchment, make_vignette, ease, clamp01, gray, INK, TXT, Stroke, circle_pts

PW = 1400                 # distância entre os centros dos painéis no rolo
TRANS = 1.8               # deslizar da câmera entre painéis
SCALE = 1.22              # escala do quadro 400 x 560 de cada deus
T_INK = 2.6               # traço de tinta
T_WASH = (1.3, 1.4)       # aguada: início, duração
T_BLOOM = (3.0, 2.2)      # cor: início, duração
T_ACT = 4.8               # começo da coreografia
GOD_DUR = 19.0            # duração mínima de um painel de deus
BOOK_DUR = 21.0
STRETCH_MAX = 1.15        # quanto os painéis podem se alongar para acompanhar a música
SCROLL = 26.0             # velocidade dos créditos que rolam (px/s)
TXT_Y, TXT_W, TXT_H = 70, 640, 580
MUSIC_DIR = os.path.join(ASSETS, 'music')

EQUIPE = ['Matheus Emanuel da Silva', 'João Francisco Teles da Silva', 'Adrian Henrique de Abreu Paiva']


def hexc(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def mix(c1, c2, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


PAPER_C = (239, 224, 189)


def rot(cx, cy, ang):
    return cg.T2(cx, cy) @ cg.R2(ang) @ cg.T2(-cx, -cy)


def ap(M, p):
    p = np.asarray(p, dtype=float)
    return p @ M[:2, :2].T + M[:2, 2]


def kf(at, keys):
    """Quadros-chave [(t, valor), ...] interpolados com suavização (ease) entre eles."""
    if at <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if at <= t1:
            return v0 + (v1 - v0) * ease((at - t0) / (t1 - t0))
    return keys[-1][1]


def bump(at, t0, rise, hold, fall):
    """0 -> 1 -> 0: sobe em `rise`, fica `hold`, desce em `fall` (aparições únicas)."""
    if at < t0:
        return 0.0
    u = at - t0
    if u < rise:
        return ease(u / rise)
    if u < rise + hold:
        return 1.0
    return 1 - ease((u - rise - hold) / fall)


def _cubic(p0, p1, p2, p3, n):
    t = np.linspace(0, 1, n + 1)[1:, None]
    mt = 1 - t
    return mt ** 3 * p0 + 3 * mt * mt * t * p1 + 3 * mt * t * t * p2 + t ** 3 * p3


def parse(d, M=None, n=14):
    """Caminho no formato do SVG (M, L, C, Z absolutos) -> [[pontos, fechado], ...]."""
    toks = re.findall(r'[MLCZ]|-?\d*\.?\d+', d)
    subs, cur, i, cmd = [], [], 0, 'M'

    def flush(closed):
        if len(cur) > 1:
            subs.append([np.array(cur, dtype=float), closed])
        cur.clear()
    while i < len(toks):
        tk = toks[i]
        if tk in ('M', 'L', 'C', 'Z'):
            i += 1
            if tk == 'Z':
                flush(True)
            else:
                if tk == 'M':
                    flush(False)
                cmd = tk
            continue
        if cmd == 'M':
            cur.append((float(toks[i]), float(toks[i + 1])))
            i += 2
            cmd = 'L'
        elif cmd == 'L':
            cur.append((float(toks[i]), float(toks[i + 1])))
            i += 2
        else:
            v = [float(x) for x in toks[i:i + 6]]
            i += 6
            p0 = np.array(cur[-1])
            cur.extend(map(tuple, _cubic(p0, np.array(v[0:2]), np.array(v[2:4]), np.array(v[4:6]), n)))
    flush(False)
    if M is not None:
        for s in subs:
            s[0] = ap(M, s[0])
    return subs


def ellipse(cx, cy, rx, ry, M=None):
    n = int(min(48, max(10, (rx + ry) * 1.3)))
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    p = np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], axis=1)
    return [[ap(M, p) if M is not None else p, True]]


def hspan(poly, y):
    xs = []
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 <= y < y2) or (y2 <= y < y1):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def band(poly, y0, y1):
    """Faixa horizontal [y0, y1] recortada pelo polígono (listras da túnica de Croma)."""
    left, right = [], []
    for y in np.arange(y0, y1 + 0.1, 4):
        sp = hspan(poly, y)
        if sp:
            left.append((sp[0] + 1, y))
            right.append((sp[1] - 1, y))
    return np.array(left + right[::-1]) if len(left) >= 2 else None


def draw_lines(surf, col, p, closed, frac, w):
    n = len(p)
    if n < 2 or frac <= 0:
        return
    if frac >= 1:
        pts = np.vstack([p, p[:1]]) if closed else p
    else:
        pts = p[:max(2, int(n * frac))]
    pygame.draw.lines(surf, col, False, pts, w)


def dashed(surf, col, p, q, w, dash=6.0):
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.hypot(*(q - p))) or 1.0
    k = 0.0
    while k < L:
        a = p + (q - p) * (k / L)
        b = p + (q - p) * (min(L, k + dash) / L)
        pygame.draw.line(surf, col, a, b, w)
        k += dash * 2


_GLOW = {}


def glow(surf, pos, r, col, alpha=1.0):
    """Brilho radial (alfa decrescente) composto por cima - o 'radialGradient' do design."""
    if alpha <= 0.01:
        return
    r = int(max(2, round(r / 2) * 2))
    key = (r, col)
    g = _GLOW.get(key)
    if g is None:
        g = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
        g.fill(col + (0,))
        yy, xx = np.mgrid[0:2 * r, 0:2 * r]
        d = np.hypot(xx - r + 0.5, yy - r + 0.5) / r
        pygame.surfarray.pixels_alpha(g)[...] = (np.clip(1 - d, 0, 1) ** 1.7 * 255).astype(np.uint8).T
        _GLOW[key] = g
    g.set_alpha(int(255 * clamp01(alpha)))
    surf.blit(g, (pos[0] - r, pos[1] - r))


def scr(pl, p):
    s, x0, y0 = pl
    return np.asarray(p, float) * s + (x0, y0)


def pt(pl, x, y):
    s, x0, y0 = pl
    return (x0 + x * s, y0 + y * s)


class Shape:
    __slots__ = ('subs', 'fill', 'ink', 'stroke', 'sw', 'group', 'cloth', 'v', 'special')

    def __init__(self, subs, fill=None, ink=0.0, stroke=None, sw=0.0, group=None, cloth=False, special=None):
        self.subs, self.ink, self.group, self.cloth, self.special = subs, ink, group, cloth, special
        self.fill = hexc(fill) if isinstance(fill, str) else fill
        self.stroke = hexc(stroke) if isinstance(stroke, str) else stroke
        self.sw = sw
        c = self.fill or self.stroke
        lum = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) if c else 255
        self.v = int(70 + lum * 0.72)


# ======================================================================== deuses
class God:
    """Um deus desenhado no quadro 400 x 560 da ficha de design (pés em y = 500)."""
    phase = 0.0

    def __init__(self):
        self.shapes = []
        self.build()

    # -------------------------------------------------------------- construção
    def F(self, d, fill, ink=2.6, g=None, cloth=False, M=None, special=None):
        self.shapes.append(Shape(parse(d, M), fill, ink, group=g, cloth=cloth, special=special))

    def I(self, d, w=2.6, g=None, cloth=False, M=None):
        self.shapes.append(Shape(parse(d, M), None, w, group=g, cloth=cloth))

    def S(self, d, color, w, g=None):
        self.shapes.append(Shape(parse(d), None, 0, stroke=color, sw=w, group=g))

    def E(self, cx, cy, rx, ry, fill=None, ink=2.6, g=None, cloth=False, M=None, special=None):
        self.shapes.append(Shape(ellipse(cx, cy, rx, ry, M), fill, ink, group=g, cloth=cloth, special=special))

    def P(self, pts, fill, ink=0.0, g=None, cloth=False):
        self.shapes.append(Shape([[np.asarray(pts, float), True]], fill, ink, group=g, cloth=cloth))

    def build(self):
        pass

    # -------------------------------------------------------------- animação
    def pose(self, at, t):
        """-> (matrizes por grupo, balanço da túnica, respiração). '_body' vale para o corpo todo:
        os deuses flutuam devagar depois de prontos."""
        k = clamp01((at + 1.0) / 2.0)
        bob = -5.0 * k * math.sin(t * 0.85 + self.phase)
        return ({'_body': cg.T2(0, bob)}, 3.0 * math.sin(t * 1.25 + self.phase),
                0.006 * math.sin(t * 2.0 + self.phase))

    def X(self, m, g, pts):
        """Pontos do grupo g já com a matriz do grupo e a do corpo."""
        p = np.asarray(pts, dtype=float)
        G = m.get(g)
        if G is not None:
            p = ap(G, p)
        B = m.get('_body')
        if B is not None:
            p = ap(B, p)
        return p

    def world(self, L, CL, pl, at, t, m):
        pass

    def decor(self, L, CL, pl, lt, at, t, m):
        pass

    def fx(self, CL, pl, at, t, m):
        pass

    def eyes(self, CL, pl, m, a, b, col):
        s = pl[0]
        for q in self.X(m, 'head', [a, b]):
            p = pt(pl, *q)
            glow(CL, p, 7 * s, col, 0.8)
            pygame.draw.circle(CL, col, p, 2.6 * s)

    def _polys(self, sh, m, sway, breath, pl):
        out = []
        G = m.get(sh.group)
        B = m.get('_body')
        for p, closed in sh.subs:
            if G is not None:
                p = ap(G, p)
            if B is not None:
                p = ap(B, p)
            if sh.cloth and sway:
                p = p.copy()
                p[:, 0] += sway * np.clip((p[:, 1] - 230) / 270, 0, 1) ** 1.6
            if breath:
                p = p.copy()
                p[:, 1] = 500 + (p[:, 1] - 500) * (1 + breath)
            out.append((scr(pl, p), closed))
        return out

    def draw(self, L, CL, pl, lt, at, t, world=True):
        m, sway, breath = self.pose(at, t)
        s = pl[0]
        if world:
            self.world(L, CL, pl, at, t, m)
        n = len(self.shapes)
        aw = clamp01((lt - T_WASH[0]) / T_WASH[1])
        span = (T_INK - 0.7) / max(1, n)
        for i, sh in enumerate(self.shapes):
            rev = clamp01((lt - i * span) / 0.7)
            if rev <= 0 and aw <= 0:
                continue
            polys = self._polys(sh, m, sway, breath, pl)
            wi = max(1, int(round(sh.ink * s)))
            if aw > 0:
                if sh.fill is not None:
                    for p, _ in polys:
                        if len(p) >= 3:
                            pygame.draw.polygon(L, gray(sh.v, aw), p)
                if sh.stroke is not None:
                    for p, closed in polys:
                        draw_lines(L, gray(sh.v, aw), p, closed, 1, max(1, int(sh.sw * s)))
            if sh.ink and rev > 0:
                for p, closed in polys:
                    draw_lines(L, (0, 0, 0), p, closed, rev, wi)
            if CL is not None:
                if sh.fill is not None:
                    for p, _ in polys:
                        if len(p) >= 3:
                            if sh.special:
                                sh.special(CL, p)
                            else:
                                pygame.draw.polygon(CL, sh.fill, p)
                if sh.stroke is not None:
                    for p, closed in polys:
                        draw_lines(CL, sh.stroke, p, closed, 1, max(1, int(sh.sw * s)))
                if sh.ink:
                    for p, closed in polys:
                        draw_lines(CL, INK, p, closed, 1, wi)
        self.decor(L, CL, pl, lt, at, t, m)
        if CL is not None:
            self.fx(CL, pl, at, t, m)


# -------------------------------------------------------------------- Origo
ORIGO_STARS = [(60, 60, 3), (150, 38, 2), (250, 30, 2.5), (345, 38, 3.5), (372, 150, 2), (36, 150, 2.5),
               (62, 214, 2), (350, 250, 2.5), (30, 300, 2), (372, 330, 2), (52, 390, 3), (352, 420, 2.5),
               (200, 18, 2), (232, 70, 1.8), (168, 72, 1.6), (24, 460, 2), (380, 470, 2)]
BEARD = [(200, 198, 4), (191, 207, 3.5), (209, 207, 3.5), (200, 216, 3.4), (186, 219, 3), (214, 219, 3),
         (195, 228, 3), (205, 228, 3), (200, 240, 2.8), (190, 238, 2.4), (210, 238, 2.4), (200, 252, 2.4),
         (196, 263, 2), (204, 263, 2), (200, 274, 1.8), (200, 285, 1.5)]
O_EMIT, O_STEP, O_LIFE = 1.2, 0.2, 2.2      # centelhas: início, intervalo, voo
O_STRIKE = 6.1                               # o cajado bate no chão


class Origo(God):
    """Deus do Ponto. Coreografia: ergue a mão e lança as centelhas que viram estrelas; levanta o
    Cajado da Centelha e bate no chão (onda e explosão de faíscas); olha as estrelas que criou."""
    phase = 0.0

    def build(self):
        self.F('M152,214 C132,300 118,410 100,500 C150,512 250,512 300,500 C282,410 268,300 248,214 '
               'C230,204 170,204 152,214 Z', '#f6d88b', cloth=True)
        self.F('M188,232 L176,505 L224,505 L212,232 Z', '#e8b84a', ink=0, cloth=True)
        for x, y in ((200, 300), (196, 330), (204, 360), (194, 390), (206, 420), (194, 450), (204, 480)):
            self.E(x, y, 3, 3, '#6b4a2b', ink=0, cloth=True)
        for x, y in ((150, 360), (142, 410), (136, 460), (252, 360), (258, 410), (264, 460)):
            self.E(x, y, 2.2, 2.2, '#6b4a2b', ink=0, cloth=True)
        self.F('M166,232 L156,430 L174,422 L182,236 Z', '#c9952a', cloth=True)
        self.F('M234,232 L244,430 L226,422 L218,236 Z', '#c9952a', cloth=True)
        self.F('M156,222 C132,238 118,262 112,288 C122,298 136,296 142,288 C150,268 160,254 172,244 Z', '#f7dc8a')
        self.F('M244,222 C266,230 288,214 302,186 C306,176 298,168 290,172 C280,190 264,204 238,214 Z', '#f7dc8a', g='arm')
        self.F('M158,212 C146,160 160,112 200,104 C240,112 254,160 242,212 C226,202 174,202 158,212 Z', '#e9c25a', g='head')
        self.E(200, 164, 24, 30, '#2a1a0e', g='head')
        for x, y, r in BEARD:
            self.E(x, y, r, r, '#fffaf0', ink=0.8, g='head')
        self.F('M108,512 C102,490 100,470 102,450 C98,430 100,410 103,395 C99,370 100,340 102,320 C100,300 102,280 '
               '103,260 C101,230 102,200 103,170 C101,150 100,135 98,122 L118,122 C116,135 115,150 113,170 C114,200 '
               '115,230 113,260 C114,280 116,300 114,320 C116,340 117,370 113,395 C116,410 118,430 114,450 C116,470 '
               '114,490 108,512 Z', '#b98a4e', g='staff')
        self.F('M98,122 C86,112 80,96 84,76 C86,64 90,56 92,48 C94,62 94,74 96,86 C98,98 102,108 108,112 Z',
               '#b98a4e', g='staff')
        self.F('M118,122 C130,112 136,96 132,76 C130,64 126,56 124,48 C122,62 122,74 120,86 C118,98 114,108 108,112 Z',
               '#b98a4e', g='staff')
        self.E(108, 80, 10, 12, '#fff6d8', g='staff')
        self.E(113, 290, 9, 9, '#d9b27a', g='staff')
        self.E(297, 176, 9, 9, '#d9b27a', g='arm')
        self.E(200, 150, 66, 66, None, ink=1.4, g='head')
        self.I('M102,186 L114,176 M102,198 L114,188 M102,210 L114,200 M102,222 L114,212', 1.8, g='staff')
        self.I('M104,340 L106,372 M111,420 L110,446', 1.0, g='staff')
        self.E(108, 80, 6, 6, None, ink=1.6, g='staff')
        self.E(108, 92, 36, 7, None, ink=1.4, g='staff')
        self.I('M140,330 C150,380 146,440 136,500', 1.4, cloth=True)
        self.I('M262,330 C252,380 256,440 266,500', 1.4, cloth=True)

    def pose(self, at, t):
        m, sway, br = super().pose(at, t)
        idle = clamp01((at - 9.0) / 2.0)
        ang = kf(at, [(0, 40), (1.2, 0), (4.6, 0), (5.3, -16), (6.2, -16), (8.6, 26)]) + 4 * idle * math.sin(t * 0.6)
        m['arm'] = rot(244, 218, ang)
        lift = kf(at, [(0, 0), (4.6, 0), (5.6, -30), (5.95, -30), (O_STRIKE, 0)])
        m['staff'] = cg.T2(0, lift) @ rot(113, 290, 1.5 * math.sin(t * 0.9))
        head = kf(at, [(0, 0), (1.2, -5), (4.6, -5), (6.6, 9), (8.8, -8), (11.0, 0)]) + 3 * idle * math.sin(t * 0.45)
        m['head'] = rot(200, 206, head)
        return m, sway, br

    def world(self, L, CL, pl, at, t, m):
        if at <= 0:
            return
        s = pl[0]
        pygame.draw.line(L, gray(110, clamp01(at / 0.8)), pt(pl, 30, 500), pt(pl, 370, 500), 2)
        # onda no chão quando o cajado bate
        u = (at - O_STRIKE) / 1.4
        if 0 < u < 1:
            for k in range(2):
                uu = u - k * 0.18
                if 0 < uu < 1:
                    rx = 20 + 150 * ease(uu)
                    r = pygame.Rect(0, 0, 2 * rx * s, 2 * rx * 0.16 * s)
                    r.center = pt(pl, 108, 506)
                    pygame.draw.ellipse(L, gray(80, 1 - uu), r, 2)
                    if CL is not None:
                        pygame.draw.ellipse(CL, mix((240, 190, 70), PAPER_C, uu), r, max(1, int(2 * s)))
        if CL is None:
            return
        flash = bump(at, O_STRIKE, 0.15, 0.1, 1.0)
        for j, (x, y, r) in enumerate(ORIGO_STARS):
            if at > O_EMIT + j * O_STEP + O_LIFE:
                tw = 0.65 + 0.35 * math.sin(t * 2.0 + j * 1.7)
                q = pt(pl, x, y)
                glow(CL, q, r * (4 + 4 * flash) * s, (255, 220, 120), 0.5 * tw + 0.5 * flash)
                pygame.draw.circle(CL, (217, 165, 49), q, r * s * (0.8 + 0.3 * tw))

    def fx(self, CL, pl, at, t, m):
        s = pl[0]
        top = self.X(m, 'staff', [(108, 80)])[0]
        tq = pt(pl, *top)
        glow(CL, tq, (24 + 3 * math.sin(t * 3)) * s, (255, 220, 110), 0.9)
        pygame.draw.circle(CL, INK, tq, 2.6 * s)
        for k in range(3):
            th = t * 1.8 + k * 2.094
            o = self.X(m, 'staff', [(108 + 36 * math.cos(th), 92 + 7 * math.sin(th))])[0]
            pygame.draw.circle(CL, (242, 201, 76), pt(pl, *o), 3 * s)
            pygame.draw.circle(CL, INK, pt(pl, *o), 3 * s, 1)
        for q in self.X(m, 'head', [(200, 84), (148, 104), (252, 104), (136, 150), (264, 150), (148, 196), (252, 196)]):
            pygame.draw.circle(CL, (255, 243, 196), pt(pl, *q), 2.6 * s)
        self.eyes(CL, pl, m, (191, 160), (209, 160), (255, 233, 168))
        # centelhas: da mão erguida até o lugar de cada estrela (uma só vez)
        hand = self.X(m, 'arm', [(297, 176)])[0]
        for j, (tx, ty, _) in enumerate(ORIGO_STARS):
            u = (at - O_EMIT - j * O_STEP) / O_LIFE
            if not 0 < u < 1:
                continue
            e = ease(u)
            x = hand[0] + (tx - hand[0]) * e + 10 * math.sin(u * 7 + j)
            y = hand[1] + (ty - hand[1]) * e - 30 * math.sin(math.pi * u)
            glow(CL, pt(pl, x, y), 12 * s, (255, 226, 130), 0.85)
            pygame.draw.circle(CL, (255, 250, 225), pt(pl, x, y), 2.2 * s)
        # explosão de faíscas no alto do cajado quando ele bate
        u = (at - O_STRIKE) / 1.3
        if 0 < u < 1:
            for k in range(14):
                a = k * 2 * math.pi / 14 + 0.3
                d = 18 + 70 * ease(u)
                q = pt(pl, top[0] + d * math.cos(a), top[1] + d * math.sin(a) + 30 * u * u)
                glow(CL, q, 9 * s, (255, 226, 130), 1 - u)
                pygame.draw.circle(CL, (255, 250, 225), q, 2 * s * (1 - 0.5 * u))
        # vaga-lumes: depois da criação, três centelhas soltas passeiam devagar
        k = clamp01((at - 9.5) / 2.0)
        if k > 0:
            for j in range(3):
                ph = t * (0.23 + 0.05 * j) + j * 2.1
                x = 200 + 150 * math.sin(ph * 1.3 + j) + 25 * math.sin(ph * 3.1)
                y = 230 + 120 * math.sin(ph * 0.9 + 2 * j)
                q = pt(pl, x, y)
                a = k * (0.55 + 0.45 * math.sin(t * 2.3 + j * 1.9))
                glow(CL, q, 10 * s, (255, 226, 130), a)
                pygame.draw.circle(CL, (255, 248, 220), q, 1.8 * s)


# -------------------------------------------------------------------- Lineia
LINEIA_STARS = [(296, 56, 4), (348, 34, 3), (386, 84, 4.5), (336, 116, 3), (394, 150, 3.5)]
LINEIA_LINKS = [(0, 1), (1, 2), (2, 3), (3, 0), (2, 4)]
L_SHOT1, L_SHOT2, L_AIM = 1.4, 4.8, -28.0
L_SPEED = 640.0


class Lineia(God):
    """Deusa da Reta. Coreografia: dispara uma flecha reta (nasce o horizonte e as estradas); mira o céu
    e dispara outra (as estrelas se ligam em constelação); abaixa o arco e contempla o horizonte."""
    phase = 1.3

    def build(self):
        self.F('M162,214 L138,500 L262,500 L238,214 C222,206 178,206 162,214 Z', '#9fd5ee', cloth=True)
        self.F('M160,296 L240,296 L242,308 L158,308 Z', '#2f7fa8', cloth=True)
        self.F('M200,291 L209,302 L200,313 L191,302 Z', '#cdeefb', cloth=True)
        self.F('M236,222 L304,250 L304,266 L236,248 Z', '#a9def5', g='rig')
        self.F('M164,214 L158,152 L180,108 L220,108 L242,152 L236,214 C222,206 178,206 164,214 Z', '#7cc6e8', g='head')
        self.F('M184,140 L216,140 L222,168 L200,190 L178,168 Z', '#14222c', g='head')
        self.F('M164,222 C176,240 190,250 206,252 L206,266 C186,266 168,254 156,236 Z', '#a9def5', g='draw')
        self.E(210, 259, 8, 8, '#d9b27a', g='draw')
        self.E(310, 258, 8, 8, '#d9b27a', g='rig')
        self.E(200, 150, 60, 60, None, ink=1.4, g='head')
        self.I('M100,150 L300,150', 1.2, g='head')
        self.I('M168,170 L160,330 M174,176 L166,345 M232,170 L240,330 M226,176 L234,345', 1.2, g='head')
        self.I('M182,232 L172,500 M200,232 L200,500 M218,232 L228,500', 1.2, cloth=True)
        self.I('M318,104 C366,170 366,346 318,412', 6, g='rig')
        self.I('M318,96 L324,104 L318,112 L312,104 Z M318,404 L324,412 L318,420 L312,412 Z', 2, g='rig')

    def pull(self, at):
        return kf(at, [(0, .55), (L_SHOT1, 1.0), (L_SHOT1 + .03, .55), (3.6, .55), (L_SHOT2, 1.0),
                       (L_SHOT2 + .03, .55)])

    def aim(self, at):
        return kf(at, [(0, 0), (2.8, 0), (3.6, L_AIM), (5.6, L_AIM), (6.8, 0)])

    def pose(self, at, t):
        m, sway, br = super().pose(at, t)
        idle = clamp01((at - 8.0) / 2.0)
        m['rig'] = rot(236, 236, self.aim(at) + 2 * idle * math.sin(t * 0.5))
        m['draw'] = m['rig'] @ cg.T2(108 * (1 - self.pull(at)), 0)
        head = kf(at, [(0, 0), (3.4, 0), (4.2, -8), (5.8, -8), (7.2, 0), (9.6, 6), (12.0, 0)])
        m['head'] = rot(200, 206, head + 2.5 * idle * math.sin(t * 0.4 + 1))
        return m, sway, br

    def world(self, L, CL, pl, at, t, m):
        if at <= 0:
            return
        s = pl[0]
        pygame.draw.line(L, gray(120, clamp01(at / 0.8)), pt(pl, 0, 500), pt(pl, 400, 500), 2)
        fh = clamp01((at - L_SHOT1) / 0.9)
        if fh > 0:
            pygame.draw.line(L, gray(90), pt(pl, 0, 440), pt(pl, 400 * fh, 440), max(1, int(1.4 * s)))
        fr = clamp01((at - 2.2) / 0.8)
        if fr > 0:
            for x0, y0, x1, y1 in ((8, 500, 64, 440), (128, 500, 64, 440)):
                pygame.draw.line(L, gray(90), pt(pl, x0, y0), pt(pl, x0 + (x1 - x0) * fr, y0 + (y1 - y0) * fr), 2)
            for k, (xa, xb, y) in enumerate(((20, 108, 488), (36, 92, 470), (50, 78, 455))):
                if fr > 0.4 + k * 0.2:
                    pygame.draw.line(L, gray(130), pt(pl, xa, y), pt(pl, xb, y), 1)
        for k, (i, j) in enumerate(LINEIA_LINKS):
            f = clamp01((at - L_SHOT2 - 0.6 - k * 0.3) / 0.3)
            if f > 0:
                a0, b0 = LINEIA_STARS[i][:2], LINEIA_STARS[j][:2]
                b = (a0[0] + (b0[0] - a0[0]) * f, a0[1] + (b0[1] - a0[1]) * f)
                pygame.draw.line(L, gray(90), pt(pl, *a0), pt(pl, *b), max(1, int(1.4 * s)))
        if CL is not None:
            if fh > 0:
                pygame.draw.line(CL, (61, 111, 138), pt(pl, 0, 440), pt(pl, 400 * fh, 440), max(1, int(1.4 * s)))
            for k, (x, y, r) in enumerate(LINEIA_STARS):
                if at > L_SHOT2 + 0.3 + k * 0.12:
                    glow(CL, pt(pl, x, y), r * 4 * s, (190, 235, 255), 0.6 + 0.3 * math.sin(t * 2 + k))
                    pygame.draw.circle(CL, (47, 127, 168), pt(pl, x, y), r * s)

    def _arrow(self, surf, col, pl, M, x0, alpha_ok=True):
        s = pl[0]
        tip = x0 + 162
        P = [pt(pl, *q) for q in ap(M, [(x0, 259), (tip, 259), (tip, 251), (tip + 18, 259), (tip, 267)])]
        pygame.draw.line(surf, col, P[0], P[1], max(1, int(2.4 * s)))
        pygame.draw.polygon(surf, col, P[2:])
        for dx in (6, 14):
            a, b, c = (pt(pl, *q) for q in ap(M, [(x0 + dx, 259), (x0 + dx - 10, 250), (x0 + dx - 10, 268)]))
            pygame.draw.line(surf, col, a, b, max(1, int(1.6 * s)))
            pygame.draw.line(surf, col, a, c, max(1, int(1.6 * s)))

    def decor(self, L, CL, pl, lt, at, t, m):
        a = clamp01((lt - T_INK + 0.4) / 0.5)
        if a <= 0:
            return
        s = pl[0]
        R = m['rig'] @ np.eye(3)
        B = m['_body']
        RB = B @ R
        hx = 318 - 108 * self.pull(at)
        string = [pt(pl, *q) for q in ap(RB, [(318, 104), (hx, 259), (318, 412)])]
        pygame.draw.lines(L, gray(0, a), False, string, max(1, int(1.2 * s)))
        if CL is not None:
            pygame.draw.lines(CL, INK, False, string, max(1, int(1.2 * s)))
        # flecha encaixada (antes de cada disparo)
        nock = 1.0 if at < L_SHOT1 else (clamp01((at - 2.2) / 0.6) if at < L_SHOT2 else 0.0)
        if nock > 0:
            self._arrow(L, gray(0, a * nock), pl, RB, hx)
            if CL is not None:
                self._arrow(CL, mix(INK, PAPER_C, 1 - nock), pl, RB, hx)
        # flechas em voo e o rastro de luz
        for t0, ang in ((L_SHOT1, 0.0), (L_SHOT2, L_AIM)):
            if at < t0:
                continue
            d = (at - t0) * L_SPEED
            M = B @ rot(236, 236, ang)
            if d < 1000:
                self._arrow(L, gray(0, a), pl, M, 210 + d)
                if CL is not None:
                    self._arrow(CL, INK, pl, M, 210 + d)
            if CL is not None:
                fade = 1 - clamp01((at - t0 - 0.8) / 1.2)
                if fade > 0:
                    p0, p1 = (pt(pl, *q) for q in ap(M, [(210, 259), (372 + d, 259)]))
                    pygame.draw.line(CL, mix((191, 239, 255), PAPER_C, 1 - fade), p0, p1, max(2, int(5 * s)))
                    pygame.draw.line(CL, mix((240, 252, 255), PAPER_C, 1 - fade), p0, p1, max(1, int(2 * s)))

    def fx(self, CL, pl, at, t, m):
        self.eyes(CL, pl, m, (193, 158), (207, 158), (223, 246, 255))


# -------------------------------------------------------------------- Croma
CROMA_ROBE = ('M155,214 C140,300 128,410 112,500 C160,512 250,512 292,500 C278,410 262,300 245,214 '
              'C228,204 172,204 155,214 Z')
SPECTRUM = [((0, 8), (0, 40), '#e8473f'), ((0, 40), (0, 72), '#f39a2b'), ((0, 72), (0, 104), '#f2d33b'),
            ((0, 104), (0, 136), '#5fbf5a'), ((0, 136), (0, 168), '#3f8fd8'), ((0, 168), (0, 200), '#8a55c9')]
PAINT = [hexc(c) for c in ('#e8473f', '#f39a2b', '#f2d33b', '#5fbf5a', '#3f8fd8')]
WHEEL = [hexc(c) for c in ('#e8473f', '#f39a2b', '#f2d33b', '#5fbf5a', '#3f8fd8', '#8a55c9')]
C_SPLASH = 7.1


class Croma(God):
    """Deusa da Cor. Coreografia: abre o espectro com o Prisma; varre o chão com o Pincel (a faixa de
    cor se pinta); sacode o pincel e os respingos viram flores; gira o prisma no alto."""
    phase = 2.6

    def build(self):
        self.M0 = cg.T2(123, 348) @ cg.R2(27)
        M0 = self.M0
        self.F('M162,150 C124,166 96,206 74,258 C84,262 92,256 98,246 C100,262 108,270 116,262 C116,246 120,230 '
               '130,214 C140,200 150,192 162,188 Z', '#e0508f', g='veil')
        self.F(CROMA_ROBE, '#f8e3ec', cloth=True)
        robe = parse(CROMA_ROBE)[0][0]
        for (y0, y1), c in zip(((262, 312), (330, 380), (398, 448), (466, 516)), ('#e0508f', '#f39a2b', '#3fb0a5', '#8a55c9')):
            b = band(robe, y0, y1)
            if b is not None:
                self.P(b, mix(hexc(c), (248, 227, 236), 0.15), cloth=True)
        self.F('M156,222 C132,258 120,298 114,338 L130,344 C138,308 150,274 170,246 Z', '#f2a5c6')
        self.F('M244,222 C268,214 286,190 294,162 L308,166 C300,200 280,230 248,240 Z', '#f2a5c6')
        self.F('M158,212 C146,160 160,112 200,104 C240,112 254,160 242,212 C226,202 174,202 158,212 Z', '#e86aa3', g='head')
        self.E(200, 164, 24, 30, '#2a1420', g='head')
        self.F('M0,-86 C3,-78 5,-70 5,-60 L5,70 L-5,70 L-5,-60 C-5,-70 -3,-78 0,-86 Z', '#8a5a2b', g='brush', M=M0)
        self.F('M-7,70 L7,70 L9,96 L-9,96 Z', '#cfc6b8', g='brush', M=M0)
        self.F('M-9,96 L9,96 C11,106 10,116 8,126 L-8,126 C-10,116 -11,106 -9,96 Z', '#e0508f', g='brush', M=M0)
        self.I('M-8,78 L8,78 M-8.5,86 L8.5,86', 1.4, g='brush', M=M0)
        self.I('M-6,100 L-6,124 M-2,100 L-2,125 M2,100 L2,125 M6,100 L6,124', 1.0, g='brush', M=M0)
        self.E(123, 348, 8, 8, '#d9b27a')
        self.F('M302,100 L268,160 L302,140 Z', '#fbf6f8', g='prism')
        self.F('M302,100 L336,160 L302,140 Z', '#f6d8e6', g='prism')
        self.F('M268,160 L336,160 L302,140 Z', '#e9bcd2', g='prism')
        self.E(302, 162, 8, 8, '#d9b27a')
        self.E(200, 150, 64, 64, None, ink=1.2, g='head')
        self.I('M140,340 C146,390 140,450 130,500', 1.4, cloth=True)
        self.I('M262,340 C256,390 262,450 272,500', 1.4, cloth=True)
        self.tip0 = ap(M0, [(0, 126)])[0]
        self.paint = cg.bezier_curve([np.array(p, float) for p in ((24, 486), (110, 462), (220, 506), (376, 478))], 70)
        self.drops = None

    def brush_ang(self, at):
        return kf(at, [(0, 0), (1.8, -30), (6.0, 22), (6.6, 22), (C_SPLASH, -42), (7.5, -42), (8.6, -6)])

    def pose(self, at, t):
        m, sway, br = super().pose(at, t)
        idle = clamp01((at - 9.0) / 2.0)
        m['brush'] = rot(123, 348, self.brush_ang(at) + 4 * idle * math.sin(t * 0.7))
        spin = kf(at, [(0, 0), (8.6, 0), (10.8, 120)])
        m['prism'] = cg.T2(0, 2.5 * math.sin(t * 1.5)) @ rot(302, 140, spin)
        head = kf(at, [(0, 0), (2.0, 7), (6.0, -5), (C_SPLASH, -9), (9.0, 5), (12.0, 0)])
        m['head'] = rot(200, 206, head + 3 * idle * math.sin(t * 0.5 + 2))
        m['veil'] = m['head'] @ rot(162, 170, 2.5 * math.sin(t * 1.1 + 0.5))
        return m, sway, br

    def _drops(self):
        """Respingos: lançamento oblíquo a partir da ponta do pincel no instante do sacolejo."""
        if self.drops is None:
            m, _, _ = self.pose(C_SPLASH, 0.0)
            tip = ap(m['brush'], [self.tip0])[0]
            g = 520.0
            self.drops = []
            for k in range(16):
                vx = -150 + 300 * ((k * 37) % 16) / 15
                vy = -260 - 140 * ((k * 53) % 11) / 10
                y0 = tip[1]
                # tempo até tocar o chão (y = 497): y0 + vy*τ + g τ²/2 = 497
                tau = (-vy + math.sqrt(vy * vy + 2 * g * (497 - y0))) / g
                self.drops.append((tip, vx, vy, g, tau, PAINT[k % len(PAINT)]))
        return self.drops

    def world(self, L, CL, pl, at, t, m):
        if at <= 0:
            return
        s = pl[0]
        fb = clamp01(at / 0.6)
        p0, p1 = np.array((400, 66)), np.array((306, 128))
        pb = p0 + (p1 - p0) * fb
        fs = ease((at - 0.6) / 1.4) if at > 0.6 else 0.0
        P = np.array((284, 138))
        spinning = bump(at, 8.6, 0.6, 1.0, 0.6)
        if fs > 0:
            for i, (a0, b0, c) in enumerate(SPECTRUM):
                sh = 14 * spinning * math.sin(t * 5 + i)
                pa = P + (np.array(a0) + (0, sh) - P) * fs
                pb2 = P + (np.array(b0) + (0, sh) - P) * fs
                poly = [pt(pl, *P), pt(pl, *pa), pt(pl, *pb2)]
                pygame.draw.polygon(L, gray(225), poly)
                if CL is not None:
                    shim = 0.5 + 0.06 * math.sin(t * 2 + a0[1] * 0.05) - 0.15 * spinning
                    pygame.draw.polygon(CL, mix(hexc(c), PAPER_C, shim), poly)
        pygame.draw.line(L, gray(60), pt(pl, *p0), pt(pl, *pb), 1)
        if CL is not None:
            pygame.draw.line(CL, (255, 253, 245), pt(pl, *p0), pt(pl, *pb), max(2, int(6 * s)))
            pygame.draw.line(CL, (107, 74, 43), pt(pl, *p0), pt(pl, *pb), 1)
        pygame.draw.line(L, gray(110, clamp01(at / 0.8)), pt(pl, 30, 500), pt(pl, 370, 500), 2)
        fp = clamp01((at - 1.8) / 4.2)
        if fp > 0:
            n = max(2, int(len(self.paint) * fp))
            for i in range(n):
                q = pt(pl, *self.paint[i])
                pygame.draw.circle(L, gray(165), q, 9 * s)
                if CL is not None:
                    u = i / (len(self.paint) - 1) * (len(PAINT) - 1)
                    k = int(min(len(PAINT) - 2, u))
                    pygame.draw.circle(CL, mix(PAINT[k], PAINT[k + 1], u - k), q, 9 * s)
        # flores onde os respingos caíram
        if at > C_SPLASH:
            for k, (tip, vx, vy, g, tau, col) in enumerate(self._drops()):
                tl = at - C_SPLASH - tau
                if tl <= 0:
                    continue
                x = tip[0] + vx * tau
                grow = ease(tl / 0.5)
                q = pt(pl, x, 497)
                pygame.draw.line(L, gray(110), q, pt(pl, x, 497 - 12 * grow), 1)
                pygame.draw.circle(L, gray(150), pt(pl, x, 497 - 12 * grow), 4 * s * grow)
                if CL is not None:
                    pygame.draw.line(CL, (80, 140, 70), q, pt(pl, x, 497 - 12 * grow), max(1, int(1.5 * s)))
                    c = pt(pl, x, 497 - 12 * grow)
                    for j in range(5):
                        an = j * 2 * math.pi / 5 + k
                        pygame.draw.circle(CL, col, (c[0] + 3.2 * s * grow * math.cos(an), c[1] + 3.2 * s * grow * math.sin(an)),
                                           2.4 * s * grow)
                    pygame.draw.circle(CL, (255, 236, 150), c, 1.6 * s * grow)

    def fx(self, CL, pl, at, t, m):
        s = pl[0]
        c = pt(pl, *self.X(m, 'head', [(200, 150)])[0])
        r = 64 * s
        for k, col in enumerate(WHEEL):
            a0 = math.radians(k * 60 + t * 12)
            pts = [(c[0] + r * math.cos(a0 + math.radians(60) * j / 10), c[1] + r * math.sin(a0 + math.radians(60) * j / 10))
                   for j in range(11)]
            pygame.draw.lines(CL, col, False, pts, max(2, int(5 * s)))
        self.eyes(CL, pl, m, (191, 160), (209, 160), (255, 208, 228))
        # respingos em voo
        if C_SPLASH < at < C_SPLASH + 2.5:
            for tip, vx, vy, g, tau, col in self._drops():
                tau_now = at - C_SPLASH
                if tau_now >= tau:
                    continue
                x = tip[0] + vx * tau_now
                y = tip[1] + vy * tau_now + g * tau_now * tau_now / 2
                pygame.draw.circle(CL, col, pt(pl, x, y), 3.2 * s)
        # tinta pingando da ponta do pincel enquanto ele varre o chão
        if 1.8 < at < 6.6:
            tip = self.X(m, 'brush', [self.tip0])[0]
            for k in range(4):
                ph = (t * 1.3 + k * 0.37) % 1.0
                x = tip[0] - 10 + 20 * ((k * 37) % 10) / 10
                y = tip[1] + 8 + 16 * ph
                pygame.draw.circle(CL, PAINT[k % len(PAINT)], pt(pl, x, y), max(1.5, (3.2 - 2.4 * ph) * s))


# -------------------------------------------------------------------- Bézia
BEZIA_C1 = ((175, 41), (230, 6), (318, 30), (352, 118))
BEZIA_C2 = ((61, 251), (24, 300), (70, 360), (20, 420))
B_SLASH1, B_TWIRL, B_SLASH2 = 0.0, 4.0, 7.0


class Bezia(God):
    """Deusa da Curva. Coreografia: gira a Adaga Dupla Curva e a curva cai como colinas; dá uma volta
    inteira dançando (nascem as ondas); gira a adaga ao contrário e a outra curva cai como um rio."""
    phase = 3.9

    def build(self):
        M0 = cg.T2(118, 146) @ cg.R2(15)
        self.S('M174,196 C124,206 108,250 62,236', '#c49cf0', 7, g='rib')
        self.S('M178,206 C140,232 122,288 70,300', '#b07ee8', 5, g='rib')
        self.S('M298,296 C330,320 318,360 352,382', '#c49cf0', 4, g='rib2')
        self.F('M160,214 C140,280 150,360 112,420 C92,450 70,472 80,500 C140,490 170,514 230,500 C280,488 310,506 '
               '332,482 C302,440 272,380 254,300 C248,262 246,232 242,214 C224,204 178,204 160,214 Z', '#c9a6f0', cloth=True)
        self.F('M162,262 C190,272 220,270 248,258 L250,272 C222,284 190,286 160,276 Z', '#6c34b0', cloth=True)
        self.F('M162,222 C138,206 122,182 112,152 L126,144 C138,172 152,192 174,206 Z', '#c7a6f2')
        self.F('M242,224 C270,240 292,262 306,290 L292,298 C280,276 262,256 238,240 Z', '#c7a6f2')
        self.F('M160,212 C150,160 164,114 204,106 C242,116 254,162 242,212 C226,202 176,202 160,212 Z', '#b07ee8', g='head')
        self.E(202, 165, 23, 29, '#1e1230', g='head')
        self.F('M-8,-20 C-10,-40 0,-56 14,-72 C26,-86 30,-100 28,-116 C36,-100 38,-80 28,-62 C20,-48 10,-36 8,-20 Z',
               '#ece8f6', g='blade', M=M0)
        self.F('M8,20 C10,40 0,56 -14,72 C-26,86 -30,100 -28,116 C-36,100 -38,80 -28,62 C-20,48 -10,36 -8,20 Z',
               '#ece8f6', g='blade', M=M0)
        self.F('M-4,-17 L4,-17 L4,17 L-4,17 Z', '#6c34b0', g='blade', M=M0)
        self.E(0, -18, 12, 4, '#4b2183', g='blade', M=M0)
        self.E(0, 18, 12, 4, '#4b2183', g='blade', M=M0)
        self.E(10, 18, 5, 4.5, '#4b2183', g='blade', M=M0)
        self.I('M-4,-9 L4,-11 M-4,-1 L4,-3 M-4,7 L4,5', 1.2, g='blade', M=M0)
        self.I('M2,-28 C8,-48 22,-66 26,-92 M-2,28 C-8,48 -22,66 -26,92', 1.0, g='blade', M=M0)
        self.E(118, 146, 7, 7, '#d9b27a')
        self.E(298, 296, 8, 8, '#d9b27a')
        self.E(202, 150, 62, 62, None, ink=1.4, g='head')
        self.I('M160,300 C180,290 200,312 220,300 C232,293 240,300 250,296', 1.4, cloth=True)
        self.I('M146,360 C170,348 196,374 220,360 C240,350 256,362 268,356', 1.4, cloth=True)
        self.I('M120,424 C152,408 190,440 222,424 C250,410 272,430 300,422', 1.4, cloth=True)
        self.I('M196,214 C190,300 170,400 150,500', 1.2, cloth=True)
        self.curves = [cg.bezier_curve([np.array(p, float) for p in c], 60) for c in (BEZIA_C1, BEZIA_C2)]
        self.hills = [parse('M0,470 C60,418 120,436 170,468')[0][0], parse('M230,470 C290,430 350,440 400,462')[0][0]]
        w1 = ' '.join(f'C{x + 25},488 {x + 50},512 {x + 75},500' for x in range(0, 375, 75))
        w2 = ' '.join(f'C{x + 25},512 {x + 50},536 {x + 75},524' for x in range(0, 375, 75))
        self.waves = [parse('M0,500 ' + w1)[0][0], parse('M0,524 ' + w2)[0][0]]
        self.river = parse('M0,546 C90,532 170,556 260,542 C320,534 360,548 400,540')[0][0]

    def twirl(self, at):
        u = clamp01((at - B_TWIRL) / 1.6)
        return u, math.cos(2 * math.pi * ease(u))

    def pose(self, at, t):
        m, sway, br = super().pose(at, t)
        idle = clamp01((at - 10.5) / 2.0)
        u, sx = self.twirl(at)
        if abs(sx) < 0.06:
            sx = 0.06 if sx >= 0 else -0.06
        dance = 2.5 * idle * math.sin(t * 1.1)
        m['_body'] = m['_body'] @ cg.T2(200, 0) @ cg.S2(sx, 1) @ cg.T2(-200, 0) @ rot(200, 500, dance)
        spin = kf(at, [(0, 0), (1.0, 720), (B_SLASH2, 720), (B_SLASH2 + 1.0, 0)])
        m['blade'] = rot(118, 146, spin + 3 * math.sin(t * 1.3))
        fly = math.sin(math.pi * u)
        m['rib'] = rot(176, 200, 4 * math.sin(t * 1.4) - 28 * fly)
        m['rib2'] = rot(298, 296, 6 * math.sin(t * 1.6 + 1) + 30 * fly)
        head = kf(at, [(0, 0), (1.0, -8), (2.6, 6), (B_TWIRL, 6), (5.6, 0), (B_SLASH2 + 1, 8), (10.0, -4), (12.5, 0)])
        m['head'] = rot(202, 206, head + 3 * idle * math.sin(t * 0.6))
        return m, sway * 1.4, br

    def world(self, L, CL, pl, at, t, m):
        if at <= 0:
            return
        s = pl[0]
        ah = clamp01((at - 2.9) / 1.0)
        if ah > 0:
            for h in self.hills:
                poly = [pt(pl, *p) for p in h]
                if CL is not None:
                    pygame.draw.polygon(CL, mix((217, 198, 239), PAPER_C, 1 - ah), poly)
                pygame.draw.polygon(L, gray(228, ah), poly)
                pygame.draw.lines(L, gray(70, ah), False, poly, max(1, int(2 * s)))
                if CL is not None:
                    pygame.draw.lines(CL, (90, 58, 134), False, poly, max(1, int(2 * s)))
        aw = clamp01((at - B_TWIRL - 1.4) / 1.2)
        for k, wv in enumerate(self.waves):
            f = clamp01(aw * 1.4 - k * 0.4)
            if f > 0:
                pts = np.array([pt(pl, *p) for p in wv])
                draw_lines(L, gray(80), pts, False, f, max(1, int((2 - 0.6 * k) * s)))
                if CL is not None:
                    draw_lines(CL, (90, 58, 134), pts, False, f, max(1, int((2 - 0.6 * k) * s)))
        fr = clamp01((at - B_SLASH2 - 2.7) / 1.2)
        if fr > 0:
            pts = np.array([pt(pl, *p) for p in self.river])
            draw_lines(L, gray(120), pts, False, fr, max(2, int(6 * s)))
            if CL is not None:
                draw_lines(CL, (150, 120, 220), pts, False, fr, max(2, int(6 * s)))
                draw_lines(CL, (215, 200, 250), pts, False, fr, max(1, int(2 * s)))

    def _slash(self, CL, pl, t, curve, ctrl, f, fall):
        s = pl[0]
        a = 1 - fall
        if f <= 0 or a <= 0:
            return
        dy = 170 * fall
        n = max(2, int(len(curve) * f))
        pts = [pt(pl, x, y + dy) for x, y in curve[:n]]
        pygame.draw.lines(CL, mix((214, 184, 255), PAPER_C, 1 - a), False, pts, max(3, int(8 * s)))
        pygame.draw.lines(CL, mix((125, 63, 208), PAPER_C, 1 - a), False, pts, max(2, int(2.4 * s)))
        hcol = mix((90, 58, 134), PAPER_C, 1 - a)
        P = [pt(pl, x, y + dy) for x, y in ctrl]
        dashed(CL, hcol, P[0], P[1], 1, 4 * s)
        dashed(CL, hcol, P[3], P[2], 1, 4 * s)
        pul = 1 + 0.3 * math.sin(t * 4)
        for q in (P[1], P[2]):
            r = 4 * s * pul
            pygame.draw.rect(CL, mix((243, 233, 254), PAPER_C, 1 - a), (q[0] - r, q[1] - r, 2 * r, 2 * r))
            pygame.draw.rect(CL, hcol, (q[0] - r, q[1] - r, 2 * r, 2 * r), 1)
        for q in (P[0], P[3]):
            pygame.draw.circle(CL, hcol, q, 3.5 * s)

    def fx(self, CL, pl, at, t, m):
        s = pl[0]
        for q in self.X(m, 'head', [(198, 84), (261, 146), (198, 208), (136, 146)]):
            q = pt(pl, q[0] + 3.5, q[1] + 3.5)
            r = 3.5 * s
            pygame.draw.rect(CL, (243, 233, 254), (q[0] - r, q[1] - r, 2 * r, 2 * r))
            pygame.draw.rect(CL, (90, 58, 134), (q[0] - r, q[1] - r, 2 * r, 2 * r), 1)
        self.eyes(CL, pl, m, (194, 161), (210, 161), (234, 217, 255))
        if at <= 0:
            return
        for t0, curve, ctrl in ((B_SLASH1, self.curves[0], BEZIA_C1), (B_SLASH2, self.curves[1], BEZIA_C2)):
            c = at - t0
            if 0 < c < 3.5:
                f = clamp01((c - 0.15) / 0.9)
                fall = ease((c - 2.2) / 0.9) if c > 2.2 else 0.0
                self._slash(CL, pl, t, curve, ctrl, f, fall)
        # rastro de brilho durante o giro de dança
        u, sx = self.twirl(at)
        if 0 < u < 1:
            for k in range(10):
                a = 2 * math.pi * (k / 10 + ease(u))
                q = self.X(m, None, [(200 + 120 * math.cos(a), 330 + 26 * math.sin(a))])[0]
                glow(CL, pt(pl, *q), 9 * s, (214, 184, 255), 0.7 * math.sin(math.pi * u))


# -------------------------------------------------------------------- Lúmen
U_IGNITE, U_SWING, U_ORB = 1.3, 5.6, 8.2


class Lumen(God):
    """Deus da Luz (o futuro Vorax). Coreografia: ergue a Espada Solar e o sol do pomo acende (o mundo
    ganha luz, sombra e volume); um golpe em arco deixa um rastro de luz; ergue a esfera para a luz."""
    phase = 5.1

    def build(self):
        self.light = 0.0
        self.F('M150,218 C120,300 100,420 80,500 L104,500 C122,410 134,300 152,216 Z', '#b8641a', cloth=True)
        self.F('M248,216 C266,300 290,420 318,500 L296,500 C278,410 266,300 248,216 Z', '#b8641a', cloth=True)
        self.F('M152,216 C134,300 122,410 104,500 C150,512 250,512 296,500 C278,410 266,300 248,216 C230,206 170,206 '
               '152,216 Z', '#f4c46a', cloth=True)
        self.F('M246,222 C262,200 270,170 272,142 L288,144 C288,180 276,212 254,238 Z', '#f8cf72', g='sword')
        self.F('M154,222 C134,250 124,280 122,312 L138,314 C142,288 152,262 168,242 Z', '#f8cf72', g='orb')
        self.F('M146,222 C144,202 170,194 186,208 C172,222 158,228 146,222 Z', '#d48a1c')
        self.F('M254,222 C256,202 230,194 214,208 C228,222 242,228 254,222 Z', '#d48a1c')
        self.F('M160,212 C148,158 162,108 200,98 C238,108 252,158 240,212 C224,202 176,202 160,212 Z', '#f0b444', g='head')
        self.F('M174,118 C160,96 158,76 170,56 C170,80 178,98 190,108 Z', '#3a2414', g='head')
        self.F('M226,118 C240,96 242,76 230,56 C230,80 222,98 210,108 Z', '#3a2414', g='head')
        self.E(200, 160, 24, 30, '#2a1408', g='head')
        self.F('M273,120 L273,40 L280,22 L287,40 L287,120 Z', '#fff3cf', g='sword')
        self.F('M244,104 L251,100 L264,118 L296,118 L309,100 L316,104 L302,128 L258,128 Z', '#d48a1c', g='sword')
        self.F('M276,128 L284,128 L284,164 L280,170 L276,164 Z', '#6b3a10', g='sword')
        self.E(280, 140, 9, 9, '#d9b27a', g='sword')
        self.E(280, 178, 9, 9, '#ffe08a', g='sword')
        self.E(128, 292, 22, 22, '#f0a020', g='orb', special=self._sphere)
        self.E(130, 318, 9, 9, '#d9b27a', g='orb')
        self.I('M200,84 L200,74 M232,92 L238,84 M168,92 L162,84 M252,120 L262,116 M148,120 L138,116 M260,152 L272,152 '
               'M140,152 L128,152', 1.6, g='head')
        self.E(200, 262, 12, 12, None, ink=1.8, cloth=True)
        self.I('M200,244 L200,238 M214,250 L219,246 M218,262 L224,262 M186,250 L181,246 M182,262 L176,262', 1.4, cloth=True)
        self.I('M200,276 L200,500 M194,276 L160,500 M206,276 L240,500 M190,272 L128,500 M210,272 L272,500', 1.0, cloth=True)
        self.I('M280,30 L280,118', 1.2, g='sword')
        self.E(280, 178, 3, 3, None, ink=2, g='sword')
        self.wing = parse('M112,542 C82,516 46,512 8,520 L26,528 L10,536 L36,538 L22,548 L72,547 Z')[0][0]

    def _sphere(self, CL, p):
        """Esfera com volume: degradê radial deslocado na direção da luz (o pomo, acima à direita)."""
        c = p.mean(axis=0)
        r = (p[:, 0].max() - p[:, 0].min()) / 2
        k = self.light
        dark, mid, hi = (90, 48, 12), (240, 160, 32), (255, 251, 232)
        pygame.draw.circle(CL, mix(mid, dark, 0.75 * k), c, r)
        for i in range(1, 12):
            f = i / 11
            col = mix(mid, dark, 0.75 * k * (1 - f * 2)) if f < 0.5 else mix(mid, hi, k * (f - 0.5) * 2)
            off = np.array((0.7, -0.7)) * r * 0.42 * f * k
            pygame.draw.circle(CL, col, c + off, r * (1 - 0.88 * f))

    def sword_ang(self, at):
        return kf(at, [(0, 50), (U_IGNITE, 0), (U_SWING - 0.2, 0), (U_SWING + 0.3, -30), (U_SWING + 0.85, 42),
                       (U_SWING + 1.6, 0)])

    def pose(self, at, t):
        m, sway, br = super().pose(at, t)
        idle = clamp01((at - 11.0) / 2.0)
        m['sword'] = rot(250, 226, self.sword_ang(at) + 1.5 * math.sin(t * 1.1))
        m['orb'] = rot(154, 226, kf(at, [(0, 0), (U_ORB, 0), (U_ORB + 1.3, 80), (U_ORB + 3.8, 80), (U_ORB + 5.4, 0)]))
        head = kf(at, [(0, 0), (U_IGNITE, -6), (4.0, -6), (U_SWING + 0.8, 5), (U_ORB + 1.2, -9), (13.0, 0)])
        m['head'] = rot(200, 206, head + 2.5 * idle * math.sin(t * 0.5 + 3))
        self.light = ease((at - U_IGNITE) / 0.8) if at > U_IGNITE else 0.0
        return m, sway, br

    def world(self, L, CL, pl, at, t, m):
        s = pl[0]
        k = self.light
        mlen = 0.35 + 0.65 * k
        if at > 0:
            sh = [(104, 500), (296, 500), (296 - 106 * mlen, 500 + 48 * mlen), (104 - 82 * mlen, 500 + 48 * mlen)]
            pygame.draw.polygon(L, gray(160, clamp01(at / 0.6)), [pt(pl, *q) for q in sh])
            w = bump(at, 3.4, 0.7, 1.0, 0.9)
            if w > 0:
                pygame.draw.polygon(L, gray(120, w), [pt(pl, *q) for q in self.wing])
            pygame.draw.line(L, gray(110, clamp01(at / 0.8)), pt(pl, 30, 500), pt(pl, 370, 500), 2)
        a = ease((at - 1.8) / 0.8) if at > 1.8 else 0.0
        if a > 0:
            def C(x, y):
                return pt(pl, 342 + (x - 342) * a, 490 + (y - 490) * a)
            top = [C(322, 456), C(342, 446), C(362, 456), C(342, 466)]
            lf = [C(322, 456), C(342, 466), C(342, 490), C(322, 480)]
            rt = [C(342, 466), C(362, 456), C(362, 480), C(342, 490)]
            pygame.draw.polygon(L, gray(170), [C(342, 490), C(362, 480), C(390, 492), C(372, 502)])
            for poly, v, col in ((top, 245, (255, 241, 200)), (lf, 190, (230, 166, 64)), (rt, 120, (122, 74, 26))):
                pygame.draw.polygon(L, gray(v), poly)
                pygame.draw.lines(L, (0, 0, 0), True, poly, max(1, int(1.6 * s)))
                if CL is not None:
                    pygame.draw.polygon(CL, mix(mix(col, (200, 150, 70), 0.5), col, k), poly)
                    pygame.draw.lines(CL, INK, True, poly, max(1, int(1.6 * s)))

    def fx(self, CL, pl, at, t, m):
        s = pl[0]
        k = self.light
        flash = bump(at, U_SWING + 0.75, 0.1, 0.05, 0.5)
        pom = pt(pl, *self.X(m, 'sword', [(280, 178)])[0])
        # rastro de luz do golpe: a ponta da lâmina em instantes anteriores
        if U_SWING + 0.2 < at < U_SWING + 1.8:
            fade = 1 - clamp01((at - U_SWING - 0.9) / 0.9)
            ts = np.linspace(U_SWING + 0.3, min(at, U_SWING + 0.85), 14)
            B = m['_body']
            pts = [pt(pl, *ap(B @ rot(250, 226, self.sword_ang(tt)), [(280, 26)])[0]) for tt in ts]
            if len(pts) >= 2 and fade > 0:
                pygame.draw.lines(CL, mix((255, 226, 140), PAPER_C, 1 - fade), False, pts, max(3, int(9 * s)))
                pygame.draw.lines(CL, mix((255, 252, 235), PAPER_C, 1 - fade), False, pts, max(1, int(3 * s)))
        if k > 0:
            glow(CL, pom, (12 + 34 * k + 30 * flash + 3 * math.sin(t * 3)) * s, (255, 214, 110), 0.9)
            for j in range(8):
                a = t * 0.6 + j * math.pi / 4
                r0, r1 = 14 * s, (19 + 4 * k + 8 * flash) * s
                pygame.draw.line(CL, (232, 150, 28), (pom[0] + r0 * math.cos(a), pom[1] + r0 * math.sin(a)),
                                 (pom[0] + r1 * math.cos(a), pom[1] + r1 * math.sin(a)), max(1, int(2 * s)))
            base, tipp = self.X(m, 'sword', [(280, 118), (280, 26)])
            pygame.draw.line(CL, (255, 251, 230), pt(pl, *base), pt(pl, *tipp), max(1, int(2 * s)))
            orb = pt(pl, *self.X(m, 'orb', [(128, 292)])[0])
            glow(CL, orb, (34 + 10 * bump(at, U_ORB + 1.0, 0.6, 2.0, 1.0)) * s, (255, 214, 110), 0.35 * k)
        pygame.draw.circle(CL, INK, pom, 3 * s)
        for j, q in enumerate(self.X(m, 'sword', [(240, 92), (320, 92)])):
            q = pt(pl, *q)
            tw = 0.6 + 0.4 * math.sin(t * 2.5 + j * 2)
            r = 5 * s
            dia = [(q[0], q[1] - r), (q[0] + r * 0.7, q[1]), (q[0], q[1] + r), (q[0] - r * 0.7, q[1])]
            glow(CL, q, 10 * s, (255, 240, 200), 0.6 * tw)
            pygame.draw.polygon(CL, (255, 243, 207), dia)
            pygame.draw.polygon(CL, (107, 58, 16), dia, 1)
        self.eyes(CL, pl, m, (191, 156), (209, 156), (255, 179, 71))


# ======================================================================== livro
FASES = [('I', 'O Mundo de Pixels', 'rasterização'), ('II', 'O Vale das Cores', 'modelos de cor'),
         ('III', 'O Véu Esmeralda', 'chroma key'), ('IV', 'A Fortaleza das Matrizes', 'transformações 2D'),
         ('V', 'O Mapa do Cartógrafo', 'window / viewport'), ('VI', 'A Torre das Curvas', 'curvas de Bézier'),
         ('VII', 'O Limiar da Profundidade', 'projeções'), ('VIII', 'A Forja da Revolução', 'superfícies de revolução'),
         ('IX', 'Transcendência', 'câmera, 3D, partículas, modificadores, luz e sombra')]
SYM_COL = [(238, 189, 69), (74, 169, 214), (146, 87, 218), (232, 71, 63), (236, 154, 28)]
SYM_GLOW = [(255, 220, 120), (190, 235, 255), (214, 184, 255), (255, 190, 210), (255, 214, 110)]
K_SYMS, K_OPEN, K_LEFT, K_RIGHT = 0.3, 4.4, 6.6, 7.2


class Livro:
    """A Arte dos Geômetras: começa fechado, com o pentagrama na capa (os cinco símbolos acendem);
    a capa gira em torno da lombada e as páginas mostram as Artes aprendidas. Desenhado no mesmo traço dos
    deuses: aguada em tons chapados, contorno de tinta, cantos arredondados e páginas curvas cor de marfim."""
    BW, BH = 300, 430                 # uma página / a capa
    LEATHER, PANEL, BACK = hexc('#a8713f'), hexc('#94603a'), hexc('#7c4f2a')
    PAGE, GUTTER, EDGE = hexc('#ecdfc2'), hexc('#dccaa3'), hexc('#bba680')
    GOLD, RIBBON = hexc('#e6c46a'), hexc('#b8423a')

    def __init__(self):
        f_t, f_sub, f_e, f_s = font(34), font(20), font(18, 'serif'), font(15, 'serif')
        self.left, self.right = [], []
        for txt, f, col, y in (('A Arte dos', f_t, (0, 0, 0), 50), ('Geômetras', f_t, (0, 0, 0), 90),
                               ('As Artes aprendidas', f_sub, (80, 80, 80), 144)):
            self.left.append((f.render(txt, True, col), f.render(txt, True, INK if col == (0, 0, 0) else (110, 80, 50)), y))
        y = 22
        for n, nome, arte in FASES:
            a = f_e.render(f'{n} · {nome}', True, (0, 0, 0))
            rows = [(a, f_e.render(f'{n} · {nome}', True, INK), y)]
            for j, line in enumerate(wrap(arte, f_s, self.BW - 56)):
                rows.append((f_s.render(line, True, (90, 90, 90)), f_s.render(line, True, (120, 88, 55)), y + 20 + 15 * j))
            self.right.append(rows)
            y += 40 + 15 * (len(rows) - 2)

    @staticmethod
    def v_of(c):
        return int(70 + (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) * 0.72)

    # -------------------------------------------------------------- geometria
    def _state(self, at):
        o = ease((at - K_OPEN) / 1.9) if at > K_OPEN else 0.0
        return o, math.pi * o

    def cover_map(self, spine, cy, th, u, v):
        """(u, v) na capa (u: 0 na lombada .. 1 na borda livre; v: -1 topo .. 1 base) -> tela.
        A capa gira em torno da lombada: x = lombada + largura·u·cos θ, com a borda livre um pouco maior
        (perspectiva simples) enquanto está de lado."""
        x = spine + self.BW * u * math.cos(th)
        y = cy + v * (self.BH / 2 + 6) * (1 + 0.10 * math.sin(th) * u)
        return (x, y)

    @staticmethod
    def rrect(cmap, u0, u1, v0, v1, ru=0.035, rv=0.025, n=5):
        """Retângulo de cantos arredondados no espaço (u, v) da capa, já mapeado para a tela."""
        pts = []
        for cu, cv, a0 in ((u1 - ru, v0 + rv, -90), (u1 - ru, v1 - rv, 0), (u0 + ru, v1 - rv, 90), (u0 + ru, v0 + rv, 180)):
            for j in range(n + 1):
                a = math.radians(a0 + 90 * j / n)
                pts.append(cmap(cu + ru * math.cos(a), cv + rv * math.sin(a)))
        return pts

    @staticmethod
    def page(cmap, u0, u1, n=16):
        """Página curva: as bordas de cima e de baixo afundam perto da lombada (u = 0), como num livro aberto."""
        top = [cmap(u, -0.955 + 0.06 * (1 - u) ** 2) for u in np.linspace(u0, u1, n)]
        bot = [cmap(u, 0.955 - 0.04 * (1 - u) ** 2) for u in np.linspace(u1, u0, n)]
        return top + bot

    def _penta(self, cmap, cu, r_u, r_v):
        ring = [cmap(cu + r_u * math.cos(a), r_v * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 60)]
        verts = [(cu + r_u * math.cos(math.radians(a)), r_v * math.sin(math.radians(a))) for a in (-90, -18, 54, 126, 198)]
        star = [cmap(*verts[(2 * i) % 5]) for i in range(6)]
        return ring, star, verts

    def _shape(self, L, CL, pts, col, aw, rv, w=3):
        """Forma no estilo dos deuses: aguada (cinza em L, cor em CL) + contorno de tinta revelado aos poucos."""
        if len(pts) < 3:
            return
        if aw > 0:
            pygame.draw.polygon(L, gray(self.v_of(col), aw), pts)
        if rv > 0:
            draw_lines(L, (0, 0, 0), np.array(pts), True, rv, w)
        if CL is not None:
            pygame.draw.polygon(CL, col, pts)
            pygame.draw.lines(CL, INK, True, pts, w)

    # -------------------------------------------------------------- desenho
    def draw(self, L, CL, ox, lt, at, t):
        cy = 392
        o, th = self._state(at)
        spine = ox - self.BW / 2 * (1 - o)          # fechado: a capa centrada; aberto: a lombada no centro
        BW, BH = self.BW, self.BH
        rv = clamp01(lt / 2.4)
        aw = clamp01((lt - T_WASH[0]) / T_WASH[1])
        flat = lambda u, v: (spine + BW * u, cy + v * (BH / 2 + 6))
        # sombra do livro na mesa
        sw = BW * (1 + o) + 40
        pygame.draw.ellipse(L, gray(228, aw), pygame.Rect(spine - BW * o - 20, cy + BH / 2 - 2, sw, 26))
        # contracapa e o bloco de páginas (à direita da lombada, embaixo da capa)
        self._shape(L, CL, self.rrect(flat, 0, 1.02, -1.0, 1.0), self.BACK, aw, rv)
        pg = self.page(flat, 0.0, 0.975)
        self._shape(L, CL, pg, self.PAGE, aw, rv, 2)
        if CL is not None:
            pygame.draw.polygon(CL, self.GUTTER, self.page(flat, 0.0, 0.07)[:-1] + [flat(0.0, 0.9)])
            for k in range(3):
                u = 0.965 - k * 0.012
                pygame.draw.line(CL, self.EDGE, flat(u, -0.93), flat(u, 0.93), 1)
            pygame.draw.lines(CL, INK, True, pg, 2)
        # fita marcadora (aparece quando o livro abre)
        if o > 0.6:
            a = clamp01((o - 0.6) / 0.4)
            x0, y0 = spine + 6, cy + BH / 2 - 14
            sway = 3 * math.sin(t * 1.3)
            rib = [(x0, y0), (x0 + 12, y0), (x0 + 14 + sway, y0 + 52 * a), (x0 + 7 + sway, y0 + 44 * a),
                   (x0 + 1 + sway, y0 + 54 * a)]
            self._shape(L, CL, rib, self.RIBBON, aw, 1.0, 2)
        # página da direita (a lista das Artes), escrita linha a linha depois que o livro abre
        top = cy - BH / 2
        for i, rows in enumerate(self.right):
            a = clamp01((at - K_RIGHT - i * 0.42) / 0.6)
            if a <= 0:
                continue
            for img_l, img_c, y in rows:
                for surf, img in ((L, img_l), (CL, img_c)):
                    if surf is None:
                        continue
                    img.set_alpha(int(255 * a))
                    surf.blit(img, (spine + 30, top + y))
        cmap = lambda u, v: self.cover_map(spine, cy, th, u, v)
        if th <= math.pi / 2:
            # frente da capa: couro, painel gravado e o pentagrama com os cinco símbolos
            self._shape(L, CL, self.rrect(cmap, 0, 1, -1, 1), self.LEATHER, aw, rv)
            panel = self.rrect(cmap, 0.08, 0.92, -0.93, 0.93, 0.03, 0.02)
            if aw > 0:
                pygame.draw.polygon(L, gray(self.v_of(self.PANEL), aw), panel)
            if rv > 0:
                draw_lines(L, gray(30), np.array(panel), True, rv, 2)
            ring, star, verts = self._penta(cmap, 0.5, 100 / BW, 100 / (BH / 2 + 6))
            if rv > 0:
                draw_lines(L, gray(10), np.array(ring), False, clamp01(rv * 1.3 - 0.2), 3)
                draw_lines(L, gray(10), np.array(star), False, clamp01(rv * 1.5 - 0.5), 3)
            if CL is not None:
                pygame.draw.polygon(CL, self.PANEL, panel)
                pygame.draw.lines(CL, INK, True, panel, 2)
                for pts, closed in ((ring, False), (star, False)):
                    pygame.draw.lines(CL, INK, closed, pts, 4)
                    pygame.draw.lines(CL, self.GOLD, closed, pts, 2)
                self._symbols(CL, cmap, verts, at, t, math.cos(th))
        else:
            # verso da capa (agora à esquerda): couro com a guarda de papel, o título e o pentagrama
            self._shape(L, CL, self.rrect(cmap, 0, 1, -1, 1), self.LEATHER, aw, 1.0)
            guard = self.page(cmap, 0.0, 0.965)
            self._shape(L, CL, guard, self.PAGE, aw, 1.0, 2)
            if CL is not None:
                pygame.draw.polygon(CL, self.GUTTER, self.page(cmap, 0.0, 0.07)[:-1] + [cmap(0.0, 0.9)])
                pygame.draw.lines(CL, INK, True, guard, 2)
            if o >= 1:
                x0 = spine - BW
                for img_l, img_c, y in self.left:
                    a = clamp01((at - K_LEFT - y / 200) / 0.6)
                    if a <= 0:
                        continue
                    for surf, img in ((L, img_l), (CL, img_c)):
                        if surf is None:
                            continue
                        img.set_alpha(int(255 * a))
                        surf.blit(img, img.get_rect(midtop=(x0 + BW / 2 - 6, top + y)))
                a = clamp01((at - K_LEFT - 0.9) / 1.0)
                if a > 0:
                    cmap2 = lambda u, v: (x0 + BW * u - 6, cy + 64 + v * 70)
                    ring, star, verts = self._penta(cmap2, 0.5, 70 / BW, 1.0)
                    draw_lines(L, gray(40, a), np.array(ring), False, 1, 2)
                    draw_lines(L, gray(40, a), np.array(star), False, 1, 2)
                    if CL is not None:
                        pygame.draw.lines(CL, mix(INK, self.PAGE, 1 - a), False, ring, 2)
                        pygame.draw.lines(CL, mix(INK, self.PAGE, 1 - a), False, star, 2)
                        self._symbols(CL, cmap2, verts, 99, t, 0.75, a)

    def _symbols(self, CL, cmap, verts, at, t, sx, alpha=1.0):
        """Os cinco símbolos ao redor do pentagrama (Ponto no topo; Reta, Curva, Cor, Luz em sentido horário)."""
        cu = 0.5
        for k, (u, v) in enumerate(verts):
            a = clamp01((at - K_SYMS - k * 0.65) / 0.5) * alpha
            if a <= 0:
                continue
            du, dv = u - cu, v
            q = cmap(cu + du * 1.27, dv * 1.27)
            r = 6 * max(0.3, abs(sx))
            tw = 0.75 + 0.25 * math.sin(t * 2 + k)
            glow(CL, q, 20, SYM_GLOW[k], a * tw)
            col = SYM_COL[k]
            if k == 0:
                pygame.draw.circle(CL, col, q, max(2, r * 0.8))
                pygame.draw.circle(CL, INK, q, max(2, r * 0.8), 1)
            elif k == 1:
                pygame.draw.line(CL, INK, (q[0] - 9 * sx, q[1] + 11), (q[0] + 9 * sx, q[1] - 11), 6)
                pygame.draw.line(CL, col, (q[0] - 9 * sx, q[1] + 11), (q[0] + 9 * sx, q[1] - 11), 3)
            elif k == 2:
                pts = [(q[0] + (x - 12) * sx, q[1] + 6 * math.sin(x / 24 * 2 * math.pi)) for x in range(0, 25, 2)]
                pygame.draw.lines(CL, INK, False, pts, 5)
                pygame.draw.lines(CL, col, False, pts, 3)
            elif k == 3:
                for (dx, dy), c in zip(((-5, 4), (5, 4), (0, -4)), ((232, 71, 63), (63, 143, 216), (95, 191, 90))):
                    pygame.draw.circle(CL, c, (q[0] + dx * sx, q[1] + dy), max(2, r), 2)
            else:
                pygame.draw.circle(CL, (255, 224, 138), q, max(2, r))
                pygame.draw.circle(CL, INK, q, max(2, r), 1)
                for j in range(8):
                    an = j * math.pi / 4 + t * 0.4
                    pygame.draw.line(CL, col, (q[0] + 10 * sx * math.cos(an), q[1] + 10 * math.sin(an)),
                                     (q[0] + 15 * sx * math.cos(an), q[1] + 15 * math.sin(an)), 2)


# ======================================================================== textos
TEXTOS = {
    'ponto': [
        ('t', 'A Centelha'),
        ('h', 'Ideia original'), ('n', 'Matheus Emanuel'),
        ('p', 'O mundo de Planícia, a lenda dos cinco deuses antigos e a jornada de Sir Lineu.'), ('g', ''),
        ('h', 'Design dos Deuses e das armas'), ('n', 'Matheus Emanuel'),
        ('p', 'Origo, Lineia, Croma, Bézia e Lúmen; o Cajado da Centelha, o Pincel e o Prisma, a Adaga Dupla Curva, '
              'a Espada Solar e A Arte dos Geômetras, desenhados à mão no tablet.'), ('g', ''),
        ('h', 'Trabalho final de Computação Gráfica'), ('p', 'UFCI-MG  ·  Prof. Dr. Raulivan Rodrigo'),
    ],
    'reta': [
        ('t', 'Os Caminhos'),
        ('h', 'Desenvolvimento'),
    ] + [('n', nome) for nome in EQUIPE] + [
        ('g', ''),
        ('h', 'Programação e motor gráfico'),
        ('p', 'Escritos do zero em Python + pygame: rasterização (Bresenham e Ponto Médio), modelos de cor, chroma key, '
              'matrizes homogêneas, window / viewport, curvas de Bézier, projeções, superfícies de revolução, câmera '
              'lookAt e um pipeline 3D em software, com renderização em GPU opcional, partículas, modificadores, '
              'iluminação e sombra.'), ('g', ''),
        ('h', 'Esta abertura e estes créditos'),
        ('p', 'Pinceladas em curvas de Bézier, aguada em tons de cinza convertida em tinta sépia sobre o pergaminho '
              'e a cor composta por cima, com transparência.'),
    ],
    'cor': [
        ('t', 'As Cores do Mundo'),
        ('h', 'Personagens e cenários 2D'), ('p', 'Kenney - Tiny Dungeon, Tiny Town e Pixel Platformer (CC0)'),
        ('h', 'O dragão Vorax'),
        ('p', 'Ilustração: Cethiel - Dragon, Fully Animated (CC0, OpenGameArt). Modelo 3D: MattBas - Simple 3D Dragon '
              'Model (CC-BY-SA 4.0, OpenGameArt), recolorido e com animações novas.'),
        ('h', 'Volumar'),
        ('p', 'Quaternius - RPG Characters (CC0) e Animated Wizard (CC-BY, Poly Pizza). Chapéu: Poly by Google - '
              'Wizard hat (CC-BY 3.0, Poly Pizza).'),
        ('h', 'O mundo 3D'),
        ('p', 'Kenney - Castle Kit, Fantasy Town Kit, Nature Kit, Graveyard Kit e Mini Characters (CC0). Quaternius - '
              'montanhas, nuvens, árvores e arbustos (CC0, Poly Pizza). iPoly3D - Crystal (CC0). City Building Game '
              'Art - Magic Summoning Circle (CC0). Zach Miller - Anubis Statue (CC-BY 3.0). gfroad - teleport circle (CC0).'),
        ('h', 'A Planícia transcendida'),
        ('p', 'Quaternius - Stylized Nature MegaKit (CC0): árvores, pinheiros, grama, flores, samambaias, cogumelos e '
              'pedras depois do Limbo; e Maple Trees, Autumn Tree, Bushes e Bush with Flowers (CC0, Poly Pizza). '
              'Céu e texturas do chão: Poly Haven - Kloofendal 48d Partly Cloudy, Leafy Grass e Dirt Floor (CC0).'),
        ('h', 'As armas do Limbo'),
        ('p', 'As cinco armas dos deuses foram modeladas no Blender a partir dos desenhos de Matheus Emanuel. '
              'O livro: Quaternius - Open Book (CC0, Poly Pizza).'),
        ('h', 'As estátuas dos deuses'),
        ('p', 'Modeladas no Blender por script, íntegras e em ruínas. Corpos: Blender Studio - Human Base Meshes (CC0). '
              'Mármore e luz de estúdio: Poly Haven - Marble 01, Marble Cliff 01 e Studio Small 09 (CC0).'),
        ('h', 'Fontes'),
        ('p', 'MedievalSharp (Wojciech Kalinowski) e Press Start 2P (CodeMan38) - SIL Open Font License'),
    ],
    'curva': [
        ('t', 'As Ondas do Som'),
        ('h', 'Músicas (CC0, OpenGameArt)'),
        ('p', "RandomMind - Kings Feast, The Bard's Tale, The Old Tower Inn, Medieval Exploration, Market Day e "
              "Rejoicing. cesisco - Fantasy Choir. legoluft - Atmospheric Puzzles. cynicmusic (The Cynic Project) - "
              "Dramatic Boss Encounter e Sirens in Darkness."),
        ('h', 'Abertura'), ('p', 'Trevor Lentz - Of Stone (Strings Loop), CC-BY 4.0'),
        ('h', 'Créditos'),
        ('p', 'nene - Ending Scene (versão orquestral), CC0, OpenGameArt'),
        ('h', 'Narração da abertura'), ('p', "Voz 'Eliel' - ElevenLabs"),
        ('h', 'Efeitos sonoros (CC0)'),
        ('p', 'Kenney - RPG Audio, Impact, Interface, UI Audio, Music Jingles, Digital Audio e Sci-fi Sounds. '
              'OpenGameArt: untamedpixels (150 Combat SFX: lentikula, Kenney, Kronbits e CoMiGo), trazzz123, '
              'rubberduck, Julien Matthey, AntumDeluge, Almitory, Ogrebane, IgnasD, themightyglider, VishwaJai, '
              'StarNinjas, Darsycho, Thimras, isaiah658, JaggedStone, SketchMan3, pyranostudios, PagDev, eugeneloza '
              'e Nocturnal_Vanguard.'),
        ('h', 'Com atribuição'), ('p', 'HippoDevelopment - Running Water (CC-BY 3.0): a água dos chafarizes.'),
    ],
    'luz': [
        ('t', 'A Luz e a Sombra'),
        ('h', 'Licenças'),
        ('p', 'CC0: domínio público. CC-BY 3.0 e 4.0: uso livre com atribuição. CC-BY-SA 4.0: atribuição e '
              'compartilhamento pela mesma licença. SIL OFL: fontes livres. Os textos completos de cada licença '
              'estão na pasta assets/licencas do jogo.'), ('g', ''),
        ('h', 'Agradecimentos'),
        ('p', 'Ao Prof. Dr. Raulivan Rodrigo e à turma de Computação Gráfica.'),
        ('p', 'Aos artistas que liberam o seu trabalho para todos.'),
        ('p', 'E a você, que jogou até aqui.'),
    ],
}


def render_text(entries, width):
    f_t, f_h, f_n, f_p = font(44), font(24), font(32), font(21, 'serif')
    rows = []
    for kind, s in entries:
        if kind == 't':
            rows.append((f_t.render(s, True, (0, 0, 0)), 6, 22))
        elif kind == 'h':
            rows.append((f_h.render(s, True, (95, 95, 95)), 16, 4))
        elif kind == 'n':
            rows.append((f_n.render(s, True, (0, 0, 0)), 2, 2))
        elif kind == 'g':
            rows.append((None, 10, 0))
        else:
            for line in wrap(s, f_p, width):
                rows.append((f_p.render(line, True, (45, 45, 45)), 2, 2))
    h = sum((r[0].get_height() if r[0] else 0) + r[1] + r[2] for r in rows) + 20
    surf = pygame.Surface((width, h), pygame.SRCALPHA)
    y = 0
    for img, before, after in rows:
        y += before
        if img:
            surf.blit(img, (0, y))
            y += img.get_height()
        y += after
    return surf


class TextBlock:
    """Bloco de créditos que rola com precisão de subpixel: entre duas linhas de pixels, interpola
    linearmente o alfa e a cor pré-multiplicada (blit com deslocamento inteiro dá saltos de 1 px)."""
    EDGE = 48

    def __init__(self, surf):
        self.surf = surf
        self.w, self.h = surf.get_size()
        self.extra = max(0, self.h - TXT_H)
        self.out = pygame.Surface((self.w, min(self.h, TXT_H)), pygame.SRCALPHA)
        if self.extra:
            a = pygame.surfarray.array_alpha(surf).astype(np.float32)
            rgb = pygame.surfarray.array3d(surf).astype(np.float32)
            pad = 2
            self.a = np.concatenate([a, np.zeros((self.w, pad), np.float32)], axis=1)
            self.pm = np.concatenate([rgb * a[..., None], np.zeros((self.w, pad, 3), np.float32)], axis=1)
            y = np.arange(TXT_H, dtype=np.float32)
            self.r_top = np.clip(y / self.EDGE, 0, 1)
            self.r_bot = np.clip((TXT_H - 1 - y) / self.EDGE, 0, 1)

    def frame(self, off, alpha):
        if not self.extra:
            self.surf.set_alpha(int(255 * alpha))
            return self.surf
        off = max(0.0, min(float(self.extra), off))
        y0 = int(off)
        f = off - y0
        a = self.a[:, y0:y0 + TXT_H] * (1 - f) + self.a[:, y0 + 1:y0 + 1 + TXT_H] * f
        pm = self.pm[:, y0:y0 + TXT_H] * (1 - f) + self.pm[:, y0 + 1:y0 + 1 + TXT_H] * f
        rgb = pm / np.maximum(a, 1.0)[..., None]
        kt = 1 - (1 - self.r_top) * clamp01(off / 24)
        kb = 1 - (1 - self.r_bot) * clamp01((self.extra - off) / 24)
        a = a * (alpha * kt * kb)[None, :]
        pygame.surfarray.blit_array(self.out, rgb.astype(np.uint8))
        pa = pygame.surfarray.pixels_alpha(self.out)
        pa[...] = a.astype(np.uint8)
        del pa
        return self.out


# ======================================================================== cena
class Creditos(Scene):
    def __init__(self, game):
        super().__init__(game)
        audio.ambience([])
        audio.get().stop_loop()
        audio.get().duck(1.0)
        music_len = self._music()
        self.t = 0.0
        self.finished = False
        self.leaving = False
        self.skip_hint = 0.0
        self.paper = make_parchment(4000, H)
        self.paper_m = pygame.transform.flip(self.paper, True, False)
        self.vign = make_vignette()
        self.layer = pygame.Surface((W, H))
        self._k_mul = pygame.Surface((W, H))
        self._k_mul.fill(tuple(255 - c for c in INK))
        self._k_add = pygame.Surface((W, H))
        self._k_add.fill(INK)
        self._shade = pygame.Surface((W, H))
        self._shade.fill((12, 10, 22))
        self.pool = [pygame.Surface((W, H), pygame.SRCALPHA) for _ in range(3)]
        self.f_title = font(76)
        self.f_sub = font(30)
        self.f_hint = font(16)
        self.f_end = font(30)
        self.gods = {'ponto': Origo(), 'reta': Lineia(), 'cor': Croma(), 'curva': Bezia(), 'luz': Lumen()}
        self.book = Livro()
        # roteiro: (tipo, objeto, texto, lado do deus)
        plan = [('intro', None, None, None)]
        for key, side in (('ponto', 'L'), ('reta', 'R'), ('cor', 'L'), ('curva', 'R'), ('luz', 'L')):
            plan.append(('god', self.gods[key], TextBlock(render_text(TEXTOS[key], TXT_W)), side))
        plan += [('book', self.book, None, None), ('final', None, None, None)]
        durs = []
        for kind, obj, txt, _ in plan:
            if kind == 'intro':
                durs.append(7.5)
            elif kind == 'final':
                durs.append(15.0)
            elif kind == 'book':
                durs.append(BOOK_DUR)
            else:
                durs.append(max(GOD_DUR, 4.5 + txt.extra / SCROLL + 2.0 + TRANS))
        total = sum(durs)
        if music_len and music_len > total:
            f = min(STRETCH_MAX, music_len / total)
            durs = [d * f for d in durs]
        self.panels, acc = [], 0.0
        for (kind, obj, txt, side), d in zip(plan, durs):
            self.panels.append((kind, acc, d, obj, txt, side))
            acc += d
        self.total = acc
        R, cy = 192, 318
        ang = [-90, -18, 54, 126, 198]         # Ponto no topo e, em sentido horário, Reta, Curva, Cor, Luz
        order = ['ponto', 'reta', 'curva', 'cor', 'luz']
        self.final_pos = {k: (R * math.cos(math.radians(a)), cy + R * math.sin(math.radians(a))) for k, a in zip(order, ang)}
        verts = [self.final_pos[k] for k in order]
        self.final_star = Stroke([verts[(2 * i) % 5] for i in range(6)], 2.2, 3.4, 2.4, v=110)
        self.final_ring = Stroke(circle_pts(0, cy, R + 4, 120), 2.6, 2.6, 2.2, v=90)

    # ------------------------------------------------------------ música
    def _music(self):
        for ext in ('.ogg', '.mp3', '.wav'):
            name = 'creditos' + ext
            path = os.path.join(MUSIC_DIR, name)
            if os.path.exists(path):
                audio.Audio.MUSIC['creditos'] = name
                audio.music('creditos')
                try:
                    return pygame.mixer.Sound(path).get_length()
                except Exception:
                    return None
        audio.music('abertura')
        return None

    # ------------------------------------------------------------ tempo
    def panel_at(self, t):
        for i in range(len(self.panels) - 1, -1, -1):
            if t >= self.panels[i][1]:
                return i
        return 0

    def cam_x(self, t):
        i = self.panel_at(t)
        start, dur = self.panels[i][1], self.panels[i][2]
        k = ease((t - (start + dur - TRANS)) / TRANS) if i < len(self.panels) - 1 else 0.0
        # a câmera só 'respira' alguns pixels e volta (não arrasta o quadro para o lado)
        drift = -16 * math.sin(math.pi * clamp01((t - start) / dur))
        return (i + k) * PW + drift * (1 - k)

    def leave(self):
        if not self.leaving:
            self.leaving = True
            self.finished = True
            try:
                pygame.mixer.music.fadeout(1500)
            except Exception:
                pass
            audio.get().current = None
            from scenes import menu
            self.game.goto(lambda g: menu.Menu(g))

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN):
            self.leave()
        elif e.type == pygame.MOUSEBUTTONDOWN:
            self.leave()
        elif e.type in (pygame.KEYDOWN, pygame.MOUSEMOTION):
            self.skip_hint = 2.5

    def update(self, dt):
        self.t += dt
        self.skip_hint = max(0.0, self.skip_hint - dt)
        if self.t >= self.total + 2.6:
            self.leave()

    # ------------------------------------------------------------ desenho
    def _paper(self, surf, x0):
        pw = self.paper.get_width()
        x = 0
        u = int(x0) % (2 * pw)
        while x < W:
            src, off = (self.paper, u) if u < pw else (self.paper_m, u - pw)
            n = min(W - x, pw - off)
            surf.blit(src, (x, 0), (off, 0, n, H))
            x += n
            u = (u + n) % (2 * pw)

    def _cl(self, k):
        if self._pi >= len(self.pool):
            return None
        cl = self.pool[self._pi]
        self._pi += 1
        cl.fill((0, 0, 0, 0))
        self._cls.append((cl, k))
        return cl

    def draw(self, surf):
        t = self.t
        cx = self.cam_x(min(t, self.total - 0.001))
        L = self.layer
        L.fill((255, 255, 255))
        self._cls, self._pi = [], 0
        for i, (kind, start, dur, obj, txt, side) in enumerate(self.panels):
            ox = i * PW - cx + W / 2
            if -W < ox < 2 * W:
                lt = t - start + (TRANS * 0.5 if i > 0 else 0)
                if kind == 'intro':
                    self._p_intro(L, lt, ox)
                elif kind == 'final':
                    self._p_final(L, lt, ox)
                elif kind == 'book':
                    k = clamp01((lt - T_BLOOM[0]) / T_BLOOM[1])
                    obj.draw(L, self._cl(k) if k > 0 else None, ox, lt, lt - T_ACT, t)
                else:
                    self._p_god(L, lt, ox, obj, txt, dur, side)
        # conteúdo em cinza -> tinta sépia multiplicada pelo papel (igual à abertura)
        L.blit(self._k_mul, (0, 0), special_flags=pygame.BLEND_MULT)
        L.blit(self._k_add, (0, 0), special_flags=pygame.BLEND_ADD)
        self._paper(surf, cx - W / 2 + 100)
        surf.blit(L, (0, 0), special_flags=pygame.BLEND_MULT)
        # a cor floresce por cima do pergaminho
        for cl, k in self._cls:
            cl.set_alpha(int(240 * k))
            surf.blit(cl, (0, 0))
        surf.blit(self.vign, (0, 0), special_flags=pygame.BLEND_MULT)
        fade = max(clamp01(1 - t / 1.2), clamp01((t - self.total) / 2.0))
        if fade > 0:
            self._shade.set_alpha(int(255 * fade))
            surf.blit(self._shade, (0, 0))
        if self.skip_hint > 0:
            img = self.f_hint.render('ESPAÇO para voltar ao menu', True, TXT)
            img.set_alpha(int(160 * min(1.0, self.skip_hint)))
            surf.blit(img, img.get_rect(bottomright=(W - 22, H - 16)))

    # ------------------------------------------------------------ painéis
    def _p_intro(self, L, lt, ox):
        r = 16 * ease((lt - 0.4) / 0.5)
        if r > 0:
            pygame.draw.circle(L, (0, 0, 0), (ox, 330), r)
            for k in range(3):
                u = clamp01((lt - 0.8 - k * 0.35) / 1.6)
                if 0 < u < 1:
                    pygame.draw.circle(L, gray(60, 1 - u), (ox, 330), 16 + 160 * ease(u), 2)
        a = clamp01((lt - 1.4) / 1.2)
        if a > 0:
            img = self.f_title.render('Transcendência', True, (0, 0, 0))
            img.set_alpha(int(255 * a))
            L.blit(img, img.get_rect(center=(ox, 420)))
        b = clamp01((lt - 2.4) / 1.0)
        if b > 0:
            img = self.f_sub.render('A Lenda do Cavaleiro Plano', True, (60, 60, 60))
            img.set_alpha(int(255 * b))
            L.blit(img, img.get_rect(center=(ox, 478)))

    def _p_god(self, L, lt, ox, god, txt, dur, side):
        if side == 'L':
            pl, tx = (SCALE, ox - 570, 22), ox - 50
        else:
            pl, tx = (SCALE, ox + 82, 22), ox - 590
        k = clamp01((lt - T_BLOOM[0]) / T_BLOOM[1])
        CL = self._cl(k) if k > 0 else None
        god.draw(L, CL, pl, lt, lt - T_ACT, self.t)
        self._text(L, lt, tx, txt, dur)

    def _text(self, L, lt, x, txt, dur):
        a = clamp01((lt - 1.2) / 1.0)
        if a <= 0:
            return
        off = 0.0
        if txt.extra:
            span = max(1.0, dur - TRANS - 2.0 - 4.5)
            off = txt.extra * clamp01((lt - 4.5) / span)
            y = TXT_Y
        else:
            y = TXT_Y + (TXT_H - txt.h) * 0.4
        L.blit(txt.frame(off, a), (x, y))

    def _p_final(self, L, lt, ox):
        self.final_ring.draw(L, lt, ox)
        self.final_star.draw(L, lt, ox)
        k = clamp01((lt - 1.0) / 1.5)
        CL = self._cl(k) if k > 0 else None
        s = 0.32
        for i, key in enumerate(('ponto', 'reta', 'curva', 'cor', 'luz')):
            x, y = self.final_pos[key]
            pl = (s, ox + x - 200 * s, y - 300 * s)
            lg = (lt - i * 0.35) * 2.2
            self.gods[key].draw(L, CL, pl, lg, lg - T_ACT + 30.0, self.t, world=False)
        a = clamp01((lt - 5.2) / 1.4)
        if a > 0:
            img = self.f_title.render('Transcendência', True, (0, 0, 0))
            img = pygame.transform.smoothscale(img, (int(img.get_width() * 0.7), int(img.get_height() * 0.7)))
            img.set_alpha(int(255 * a))
            L.blit(img, img.get_rect(center=(ox, 628)))
        b = clamp01((lt - 6.6) / 1.2)
        if b > 0:
            img = self.f_end.render('Obrigado por jogar!', True, (40, 40, 40))
            img.set_alpha(int(255 * b))
            L.blit(img, img.get_rect(center=(ox, 680)))
