"""Abertura: "A Lenda" - o que aconteceu antes do jogo, contado como um pergaminho
que ganha vida (tons de sépia, pinceladas de tinta, câmera percorrendo o rolo).

A lenda: cinco deuses antigos criaram as cinco Artes (Ponto, Reta, Cor, Curva e Luz).
Lúmen, o deus da Luz, quis o volume só para si; como castigo os outros quatro o
transformaram num dragão - Vorax. Ele se vingou: matou os quatro e achatou os reinos.

Como é feito (tudo com as técnicas das fases):
  * Cada quadro é desenhado primeiro numa camada de "conteúdo" em tons de cinza sobre
    branco: pinceladas (curvas de Bézier com espessura variável), polígonos de aguada,
    sprites e até o reino em 3D (Renderer3D com névoa branca = perspectiva atmosférica
    de pintura chinesa e contorno de tinta nas faces).
  * Depois, um pós-processamento por pixel converte a luminância numa rampa de tinta
    sépia e MULTIPLICA pelo papel: onde o conteúdo é branco aparece o pergaminho, onde
    é escuro aparece a tinta.  (Fase II: modelos de cor / composição.)
  * A câmera percorre um rolo bem mais largo que a tela: é uma janela (SRU) que desliza
    sobre o pergaminho e é mapeada na viewport (Fase V: window/viewport).
  * A sombra do deus da Luz é o contorno dele projetado no chão por cisalhamento +
    escala (Fase IV: transformações 2D).
  * O Vorax a pincel é desenhado com o mesmo vocabulário dos deuses (VoraxLumen: Lúmen
    corrompido - a túnica vira corpo, as mangas viram asas, a auréola vira um sol negro);
    no achatamento voa o modelo 3D da Fase IX.

Narração em áudio (opcional): coloque assets/voz/abertura_01.mp3, abertura_02.mp3, ...
(uma fala por arquivo, na ordem do ROTEIRO - veja ROTEIRO_ABERTURA.md). Se existirem,
são tocadas no lugar certo e os painéis esperam a fala terminar.
"""
import math
import os
import random

import numpy as np
import pygame

from engine.core import Scene, W, H
from engine.assets import font, ASSETS
from engine import cg, audio, ink

INK = (46, 28, 14)            # tinta mais escura
PAPER = (226, 204, 158)       # cor média do pergaminho
TXT = (58, 34, 18)
PW = 1400                     # distância entre os centros dos painéis no rolo
TRANS = 1.7                   # duração do deslizar da câmera entre painéis
VOZ_DIR = os.path.join(ASSETS, 'voz')

# (painel, duração mínima, [(instante no painel, fala)])
ROTEIRO = [
    ('deuses', 13.0, [(1.2, 'No princípio, cinco deuses antigos teceram o mundo.'),
                      (7.4, 'Cada um deles guardava uma Arte.')]),
    ('ponto', 7.0, [(1.4, 'Origo, o deus do Ponto, acendeu a primeira centelha: o lugar onde tudo começa.')]),
    ('reta', 7.0, [(1.4, 'Lineia, a deusa da Reta, ligou um ponto a outro e abriu os caminhos do mundo.')]),
    ('cor', 7.0, [(1.4, 'Croma, a deusa da Cor, misturou a luz em mil tons e pintou os campos e os céus.')]),
    ('curva', 7.0, [(1.4, 'Bézia, a deusa da Curva, dobrou as retas em colinas, rios e ondas.')]),
    ('luz', 8.5, [(1.4, 'E Lúmen, o deus da Luz, deu às coisas sombra e volume.'),
                  (4.8, 'Com ele, o mundo ganhou profundidade.')]),
    ('reino', 9.0, [(0.8, 'Assim nasceu o Reino de Planícia, com largura, altura... e profundidade.'),
                    (5.0, 'Castelos erguiam-se para o céu e as montanhas se perdiam na distância.')]),
    ('revolta', 8.5, [(0.8, 'Mas Lúmen passou a acreditar que só ele merecia ter volume...'),
                      (4.6, '...e se voltou contra os outros deuses.')]),
    ('castigo', 8.5, [(0.8, 'Como castigo, os quatro lhe tiraram a forma divina'),
                      (4.4, 'e o transformaram em um dragão: Vorax.')]),
    ('vinganca', 8.5, [(0.8, 'Vorax jurou vingança.'),
                       (3.4, 'Um a um, os quatro deuses caíram.')]),
    ('achatar', 9.0, [(0.6, 'Então, com um bater de asas, esmagou os reinos contra o plano.'),
                      (4.8, 'As montanhas viraram linhas. As cores, cinza.')]),
    ('cristais', 8.5, [(0.8, 'A profundidade foi aprisionada em cristais e espalhada pelos reinos,'),
                       (4.4, 'longe do alcance de qualquer planiciano.')]),
    ('geracoes', 9.0, [(0.8, 'Gerações se passaram. "Frente" e "atrás" viraram palavras antigas,'),
                       (4.6, 'que ninguém mais sabia explicar.')]),
    ('profecia', 11.0, [(0.8, 'Mas os pergaminhos falavam de alguém nascido na grade de pixels,'),
                        (4.6, 'que aprenderia as artes perdidas...'),
                        (8.0, '...e transcenderia.')]),
]
FINAL = 3.2                   # escurecimento até o menu
DRAGON_YAW = -90                # gira o modelo 3D para voar no sentido -x
PENTA_T0, PENTA_DT = 1.0, 1.3  # pentagrama: quando surge o 1º símbolo e o intervalo entre eles

# as cinco Artes, na ordem dos painéis: (palavra, deus, painel)
# constelações que Lineia traça (signos dos criadores do jogo). Estrelas em coordenadas
# normalizadas (x para a direita, y para baixo), com o "tamanho" de cada uma, e as ligações.
CONSTELACOES = [
    ('Escorpião', (-590, 175, 410, 345), 1.0,
     [(.95, .05, 4), (.88, .15, 4.5), (.85, .28, 3.5), (.72, .25, 3.5), (.62, .34, 8), (.55, .43, 3.5),
      (.47, .55, 4.5), (.42, .67, 3.5), (.40, .78, 4), (.35, .88, 3.5), (.25, .95, 4.5), (.12, .90, 4),
      (.09, .79, 4), (.17, .73, 6), (.21, .70, 3.5)],
     [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 8), (8, 9), (9, 10), (10, 11), (11, 12),
      (12, 13), (13, 14)]),
    ('Touro', (150, 60, 300, 230), 2.3,
     [(.30, .65, 4), (.38, .52, 3.5), (.46, .40, 4), (.70, .05, 5.5), (.40, .62, 3.5), (.50, .58, 8),
      (.88, .34, 4.5), (.14, .80, 3.5),
      (.02, .22, 2.5), (.06, .18, 2.5), (.09, .24, 2.5), (.05, .28, 2), (.11, .19, 2), (.08, .30, 2)],
     [(0, 1), (1, 2), (2, 3), (0, 4), (4, 5), (5, 6), (0, 7)]),
    ('Gêmeos', (360, 250, 250, 275), 3.6,
     [(.28, .05, 6.5), (.27, .30, 3.5), (.10, .22, 3), (.25, .55, 4), (.33, .86, 3.5), (.17, .80, 3.5),
      (.10, .94, 4), (.66, .10, 7.5), (.80, .28, 3.5), (.58, .30, 3.5), (.56, .52, 4), (.68, .80, 3.5),
      (.47, .70, 3.5), (.52, .96, 5.5), (.42, .28, 3)],
     [(0, 1), (1, 2), (1, 3), (3, 4), (3, 5), (5, 6), (1, 14), (14, 9), (7, 9), (7, 8), (9, 10), (10, 12),
      (12, 13), (10, 11)]),
]

ARTES = [('Ponto.', 'Origo', 'ponto'), ('Reta.', 'Lineia', 'reta'), ('Cor.', 'Croma', 'cor'),
         ('Curva.', 'Bézia', 'curva'), ('Luz.', 'Lúmen', 'luz')]


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def clamp01(x):
    return max(0.0, min(1.0, x))


def gray(v, a=1.0):
    """Tom de cinza v (0 = tinta cheia) com opacidade a sobre o branco do conteúdo."""
    g = max(0, min(255, int(255 - (255 - min(255, v)) * clamp01(a))))
    return (g, g, g)


# ------------------------------------------------------------------ pincel
class Stroke:
    """Pincelada: polilinha (normalmente uma curva de Bézier) revelada aos poucos,
    com espessura afinando nas pontas como um pincel de caligrafia."""

    def __init__(self, pts, w, t0, dur, v=0, closed=False):
        p = np.asarray(pts, dtype=float)
        if closed:
            p = np.vstack([p, p[:1]])
        seg = np.hypot(*np.diff(p, axis=0).T)
        self.s = np.concatenate([[0], np.cumsum(seg)])
        self.L = float(self.s[-1]) or 1.0
        self.p = p
        self.w, self.t0, self.dur, self.v = w, t0, dur, v
        step = max(1.0, w * 0.3)
        self.ss = np.arange(0, self.L, step)
        self.xs = np.interp(self.ss, self.s, p[:, 0])
        self.ys = np.interp(self.ss, self.s, p[:, 1])
        u = self.ss / self.L
        # pincel: afina nas pontas, com leve tremor de mão
        self.ws = w * (0.30 + 0.70 * np.sin(np.pi * u) ** 0.6) * (1 + 0.12 * np.sin(self.ss * 0.11))

    def draw(self, surf, lt, ox, oy=0, a=1.0):
        k = clamp01((lt - self.t0) / self.dur)
        if k <= 0 or a <= 0:
            return
        n = int(len(self.ss) * ease(k) if k < 1 else len(self.ss))
        col = gray(self.v, a)
        circ = pygame.draw.circle
        xs, ys, ws = self.xs, self.ys, self.ws
        for i in range(n):
            circ(surf, col, (xs[i] + ox, ys[i] + oy), max(1.0, ws[i] * 0.5))


def bez(*ctrl, n=48):
    return cg.bezier_curve([np.array(c, dtype=float) for c in ctrl], n)


def circle_pts(cx, cy, r, n=64, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cy + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n + 1)]


def glyph(kind, x, y, s, t0):
    """Símbolo de cada Arte, em pinceladas, centrado em (x, y) com tamanho s."""
    if kind == 'ponto':
        return [Stroke(circle_pts(x, y, s * 0.12, 20), s * 0.24, t0, 0.4)]
    if kind == 'reta':
        return [Stroke([(x - s * 0.8, y + s * 0.45), (x + s * 0.8, y - s * 0.45)], s * 0.16, t0, 0.6)]
    if kind == 'cor':
        return [Stroke(circle_pts(x + dx * s, y + dy * s, s * 0.5, 48, a0=j), max(3, s * 0.07), t0 + j * 0.2, 0.6)
                for j, (dx, dy) in enumerate(((0, -0.26), (-0.28, 0.2), (0.28, 0.2)))]
    if kind == 'curva':
        return [Stroke(bez((x - s * 0.9, y + s * 0.45), (x - s * 0.45, y - s * 1.25), (x + s * 0.45, y + s * 1.25),
                           (x + s * 0.9, y - s * 0.45)), s * 0.12, t0, 0.8)]
    st = [Stroke(circle_pts(x, y, s * 0.3, 40), max(3, s * 0.09), t0, 0.5)]
    for k in range(10):
        a = k * math.pi / 5
        st.append(Stroke([(x + s * 0.44 * math.cos(a), y + s * 0.44 * math.sin(a)),
                          (x + s * 0.76 * math.cos(a), y + s * 0.76 * math.sin(a))], max(2, s * 0.06),
                         t0 + 0.4 + k * 0.04, 0.25))
    return st


class God:
    """Um deus antigo pintado a pincel: túnica com capuz (aguada + contorno), mangas
    erguidas segurando o símbolo da sua Arte, auréola de raios e um padrão na túnica
    que identifica cada um (pontos, retas, faixas de cor, ondas, raios de luz).
    Lúmen, o deus da Luz (futuro Vorax), tem chifres - um presságio do dragão."""

    def __init__(self, x, y, h, t0, kind, horns=False):
        self.x, self.y, self.h, self.t0, self.kind = x, y, h, t0, kind

        def P(dx, dy):
            return (x + dx * h, y + dy * h)
        left = bez(P(-.17, -.70), P(-.24, -.45), P(-.38, -.15), P(-.32, 0), n=24)
        right = bez(P(.17, -.70), P(.24, -.45), P(.38, -.15), P(.32, 0), n=24)
        hem = bez(P(-.32, 0), P(-.1, .04), P(.1, -.03), P(.32, 0), n=16)
        hood = bez(P(-.13, -.68), P(-.17, -1.0), P(.17, -1.0), P(.13, -.68), n=30)
        self.robe = [tuple(p) for p in left] + [tuple(p) for p in hem] + [tuple(p) for p in right[::-1]]
        self.hood = [tuple(p) for p in hood]
        self.head = (x, y - .80 * h)
        self.hr = .055 * h
        self.sleeves = []
        w = max(3, h * 0.016)
        self.strokes = [Stroke(left, w, t0, 0.8), Stroke(right, w, t0 + 0.1, 0.8), Stroke(hem, w * 0.8, t0 + 0.7, 0.4),
                        Stroke(hood, w * 0.9, t0 + 0.3, 0.6)]
        for s in (-1, 1):
            outer = bez(P(s * .17, -.68), P(s * .36, -.74), P(s * .32, -1.02), P(s * .12, -1.10), n=24)
            inner = bez(P(s * .10, -1.04), P(s * .22, -.97), P(s * .22, -.80), P(s * .12, -.70), n=24)
            self.sleeves.append([tuple(p) for p in outer] + [tuple(p) for p in inner])
            self.strokes += [Stroke(outer, w * 0.9, t0 + 0.5, 0.6), Stroke(inner, w * 0.6, t0 + 0.6, 0.5, v=60)]
        # auréola: anel fino + raios curtos
        hx, hy = self.head
        self.strokes.append(Stroke(circle_pts(hx, hy - .02 * h, .22 * h, 60), w * 0.45, t0 + 0.7, 0.8, v=90))
        for k in range(12):
            a = k * math.pi / 6 + math.pi / 12
            r0, r1 = .25 * h, (.30 if k % 2 else .28) * h
            self.strokes.append(Stroke([(hx + r0 * math.cos(a), hy - .02 * h + r0 * math.sin(a)),
                                        (hx + r1 * math.cos(a), hy - .02 * h + r1 * math.sin(a))], w * 0.4,
                                       t0 + 1.0 + k * 0.03, 0.2, v=100))
        if horns:
            for s in (-1, 1):
                self.strokes.append(Stroke(bez(P(s * .08, -.93), P(s * .16, -1.02), P(s * .20, -1.08), P(s * .14, -1.16),
                                               n=16), w * 1.3, t0 + 0.8, 0.4))
        self.glyph = glyph(kind, x, y - 1.24 * h, h * 0.13, t0 + 1.0) if kind else []
        self.pattern = self._pattern(P, kind)

    def _pattern(self, P, kind):
        """Padrão da túnica de cada deus (formas estáticas que aparecem com a aguada)."""
        h = self.h
        ops = []

        def hw(fy):                         # meia-largura da túnica na altura fy (0 = barra, .7 = ombro)
            return .30 - .13 * (fy / .70)
        if kind == 'ponto':
            for fy in np.arange(.08, .62, .09):
                xs = np.arange(-hw(fy) + .06, hw(fy) - .05, .075)
                off = .035 if int(fy * 100) % 2 else 0
                for dx in xs:
                    ops.append(('dot', P(dx + off, -fy), max(2, .011 * h)))
        elif kind == 'reta':
            for dx in (-.12, -.06, 0, .06, .12):
                f1 = .62 if abs(dx) < .1 else .5
                ops.append(('line', P(dx, -.05), P(dx * 1.1, -f1), max(1, int(.007 * h))))
        elif kind == 'cor':
            for (f0, f1), v in zip(((.06, .22), (.25, .41), (.44, .60)), (150, 185, 120)):
                ops.append(('poly', [P(-hw(f0) + .02, -f0), P(hw(f0) - .02, -f0), P(hw(f1) - .02, -f1),
                                     P(-hw(f1) + .02, -f1)], v))
        elif kind == 'curva':
            for fy in (.14, .30, .46):
                pts = [P(dx, -fy - .025 * math.sin(dx * 40)) for dx in np.linspace(-hw(fy) + .03, hw(fy) - .03, 24)]
                ops.append(('lines', pts, max(1, int(.007 * h))))
        elif kind == 'luz':
            for k in range(7):
                dx = -.24 + k * .08
                ops.append(('line', P(0, -.50), P(dx, -.04), max(1, int(.006 * h))))
        return ops

    def draw(self, L, lt, ox, oy=0, a=1.0):
        if a <= 0 or lt < self.t0:
            return
        fa = clamp01((lt - self.t0 - 0.4) / 0.8) * a

        def T(p):
            return (p[0] + ox, p[1] + oy)
        if fa > 0:
            pygame.draw.polygon(L, gray(210, fa), [T(p) for p in self.robe])
            for op in self.pattern:
                if op[0] == 'dot':
                    pygame.draw.circle(L, gray(80, fa), T(op[1]), op[2])
                elif op[0] == 'line':
                    pygame.draw.line(L, gray(110, fa), T(op[1]), T(op[2]), op[3])
                elif op[0] == 'poly':
                    pygame.draw.polygon(L, gray(op[2], fa), [T(p) for p in op[1]])
                else:
                    pygame.draw.lines(L, gray(100, fa), False, [T(p) for p in op[1]], op[2])
            for sl in self.sleeves:
                pygame.draw.polygon(L, gray(195, fa), [T(p) for p in sl])
            pygame.draw.polygon(L, gray(170, fa), [T(p) for p in self.hood])
            pygame.draw.circle(L, gray(95, fa), T(self.head), self.hr)
        for st in self.strokes:
            st.draw(L, lt, ox, oy, a)
        for st in self.glyph:
            st.draw(L, lt, ox, oy, a)


def _arc(path):
    p = np.asarray(path, float)
    return p, np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]


def _at(p, cs, s):
    return np.array([np.interp(s, cs, p[:, 0]), np.interp(s, cs, p[:, 1])])


def _normal(p, cs, s, ds=2.0):
    """Tangente e normal "à esquerda" do caminho no comprimento de arco s."""
    a, c = _at(p, cs, max(0, s - ds)), _at(p, cs, min(cs[-1], s + ds))
    d = c - a
    d /= np.linalg.norm(d) + 1e-9
    return d, np.array([d[1], -d[0]])


def _offset(path, width, side=1.0):
    p, cs = _arc(path)
    return [tuple(_at(p, cs, s) + side * _normal(p, cs, s)[1] * width(s / cs[-1])) for s in cs]


def _ribbon(center, width):
    """Faixa de largura variável ao redor de uma linha central (cauda, braços, pescoço)."""
    return _offset(center, lambda u: width(u) / 2, 1) + _offset(center, lambda u: width(u) / 2, -1)[::-1]


def _spikes(path, size, n, lean=0.4, sink=3):
    p, cs = _arc(path)
    L = cs[-1]
    out = []
    for i in range(n):
        u = (i + 0.5) / n
        s, sz = u * L, size(u)
        d, nn = _normal(p, cs, s)
        a = _at(p, cs, max(0, s - sz * 0.42)) - nn * sink
        c = _at(p, cs, min(L, s + sz * 0.42)) - nn * sink
        out.append([tuple(a), tuple(_at(p, cs, s) + nn * sz + d * sz * lean), tuple(c)])
    return out


def _scallop(a, b, toward, k=0.33):
    """Festão da membrana da asa: curva de a até b, puxada em direção ao punho."""
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return [tuple(q) for q in bez(a, (m[0] + (toward[0] - m[0]) * k, m[1] + (toward[1] - m[1]) * k), b, n=14)]


def _chain(*segs):
    out = []
    for s in segs:
        out += [tuple(q) for q in (s if not out else s[1:])]
    return out


class VoraxLumen:
    """O Vorax pintado a pincel no mesmo vocabulário dos deuses: Lúmen corrompido, de frente
    e simétrico. O corpo tem a silhueta da túnica de Lúmen (com os raios), as asas repetem as
    mangas erguidas, os chifres são os dele, a auréola virou um sol negro e as garras agarram
    o símbolo da Luz contra o peito. Aguadas chapadas + contorno Stroke, como os deuses.

    Desenhado em unidades de projeto (chão em y = 300, ~700 de altura) e mapeado no painel:
    (x, y) -> (cx + x * k, ground + (y - 300) * k). Pinta-se parte a parte entre t0 e t0 + dur
    (do sol ao fundo até o símbolo na frente); pronto, vira uma imagem em cache."""

    W0 = 4.2 / 0.47                     # contorno em unidades de projeto (4.2 px na escala 0.47)

    def __init__(self, cx, ground, k, t0=0.0, dur=2.4):
        self.cx, self.ground, self.k = cx, ground, k
        self.t0, self.dur = t0, dur
        self.groups = []                # [[('fill', pts, v) | ('line', pts, w, v, closed) | ('glyph', ...)]]
        self._build()
        n = len(self.groups)
        self.ops = []                   # (tempo, op) já em coordenadas do painel
        for i, grp in enumerate(self.groups):
            tg = t0 + 0.8 * dur * i / n
            for op in grp:
                if op[0] == 'fill':
                    self.ops.append(('fill', tg, self.T(op[1]), op[2]))
                elif op[0] == 'line':
                    _, pts, w, v, closed = op
                    self.ops.append(('stroke', tg, Stroke(self.T(pts), max(1.2, w * k), tg, 0.45, v=v, closed=closed)))
                else:
                    _, (gx, gy), size = op
                    (px, py), = self.T([(gx, gy)])
                    for st in glyph('luz', px, py, size * k, tg):
                        self.ops.append(('stroke', tg, st))
        self.end = max(t0 + dur, max(op[2].t0 + op[2].dur for op in self.ops if op[0] == 'stroke'))
        self.cache = None

    def T(self, pts):
        return [(self.cx + x * self.k, self.ground + (y - 300) * self.k) for x, y in pts]

    # primitivas (cada grupo = uma parte pintada de uma vez) ------------------------------
    def _g(self):
        self.groups.append([])
        return self.groups[-1]

    def part(self, pts, v, w=None, lv=0):
        self._g().extend([('fill', pts, v), ('line', pts, self.W0 if w is None else w, lv, True)])

    def line(self, pts, w, v=0, grp=None):
        (grp if grp is not None else self._g()).append(('line', pts, w, v, False))

    def _build(self):
        W0 = self.W0
        P = lambda w: w / 0.47          # espessura em px (na escala de referência) -> projeto
        # sol negro atrás (auréola escurecida e rachada)
        c = (0, -235)
        ring = circle_pts(*c, 140, 64)
        g = self._g()
        g += [('fill', ring, 150), ('line', ring, W0 * 0.6, 30, False)]
        for k in range(16):
            a = k * math.pi / 8 + 0.1
            r1 = 200 if k % 2 else 175
            self.line([(c[0] + 150 * math.cos(a), c[1] + 150 * math.sin(a)),
                       (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a))], W0 * 0.55, 40, grp=g)
        self.line([(c[0] + 40, c[1] - 140), (c[0] + 20, c[1] - 90), (c[0] + 46, c[1] - 60)], P(2.2), 40, grp=g)
        # cauda enrolada no chão (a barra da túnica)
        tail = _chain(bez((120, 270), (260, 300), (360, 290), (380, 230), n=22),
                      bez((380, 230), (392, 180), (340, 160), (320, 200), n=22))
        self.part(_ribbon(tail, lambda u: 56 * (1 - u) + 10), 196)
        tip = tail[-1]
        self.part([(tip[0] - 14, tip[1] - 6), (tip[0] - 34, tip[1] + 34), (tip[0] + 24, tip[1] + 14)], 150, W0 * 0.8)
        for sp in _spikes(_offset(tail, lambda u: (56 * (1 - u) + 10) / 2, 1)[2:-4], lambda u: 18 * (1 - u) + 6, 9):
            self.part(sp, 165, W0 * 0.6)
        # asas: espelho das mangas erguidas
        for s in (-1, 1):
            root_f, elbow, wrist = (s * 70, -70), (s * 230, -190), (s * 330, -300)
            f = [(s * 470, -250), (s * 470, -140), (s * 420, -40), (s * 300, 40)]
            wing = _chain(bez(root_f, (s * 150, -110), (s * 200, -170), elbow, n=22),
                          bez(elbow, (s * 260, -230), (s * 300, -280), wrist, n=22),
                          bez(wrist, (s * 380, -300), (s * 440, -290), f[0], n=22),
                          _scallop(f[0], f[1], wrist), _scallop(f[1], f[2], wrist), _scallop(f[2], f[3], wrist),
                          _scallop(f[3], (s * 110, 40), wrist))
            self.part(wing, 194)
            g = self.groups[-1]
            for q in f[1:]:
                self.line([tuple(p) for p in bez(wrist, ((wrist[0] + q[0]) / 2 - s * 10, (wrist[1] + q[1]) / 2), q, n=10)],
                          W0 * 0.6, 60, grp=g)
        # corpo = túnica de Lúmen (trapézio com ombros estreitos e barra larga), com os raios dela
        robe = _chain(bez((-70, -80), (-110, 0), (-170, 160), (-150, 260), n=22),
                      bez((-150, 260), (-50, 274), (50, 254), (150, 260), n=22),
                      bez((150, 260), (170, 160), (110, 0), (70, -80), n=22),
                      bez((70, -80), (30, -96), (-30, -96), (-70, -80), n=22))
        self.part(robe, 212)
        g = self.groups[-1]
        for k in range(7):
            self.line([(0, -40), (-120 + k * 40, 250)], P(2.0), 110, grp=g)
        for k in range(5):                      # placas do ventre por cima dos raios
            y, hw = 30 + k * 44, 60 + k * 16
            self.line([tuple(p) for p in bez((-hw, y), (-hw * 0.4, y + 14), (hw * 0.4, y + 14), (hw, y), n=14)],
                      P(2.0), 120, grp=g)
        # pernas: coxas largas na frente do tronco, saindo da "barra"
        for s in (-1, 1):
            leg = [tuple(q) for q in ink.chaikin(np.array([(s * 70, 120), (s * 190, 140), (s * 200, 230), (s * 170, 300),
                                                          (s * 90, 300), (s * 110, 240), (s * 70, 200)], float), 3)]
            self.part(leg, 200)
            g = self.groups[-1]
            for k in range(3):
                x0 = s * (98 + k * 26)
                self.line([(x0, 298), (x0 - s * 4, 318)], W0 * 0.9, 0, grp=g)
        # pescoço e cabeça (forma de escudo, como o capuz)
        self.part(_ribbon([tuple(p) for p in bez((0, -70), (0, -120), (0, -160), (0, -190), n=10)],
                          lambda u: 92 - 30 * u), 200)
        g = self.groups[-1]
        for k in range(4):
            y = -100 - k * 24
            self.line([(-40 + 4 * k, y), (40 - 4 * k, y)], P(1.8), 120, grp=g)
        head = [tuple(q) for q in ink.chaikin(np.array([(-60, -268), (60, -268), (72, -226), (40, -178), (24, -150),
                                                         (-24, -150), (-40, -178), (-72, -226)], float), 3)]
        g = self._g()
        for s in (-1, 1):                       # os chifres de Lúmen e as cristas das bochechas
            self.line([tuple(p) for p in bez((s * 46, -258), (s * 92, -300), (s * 112, -336), (s * 78, -378), n=16)],
                      W0 * 1.6, 0, grp=g)
            self.line([tuple(p) for p in bez((s * 60, -222), (s * 96, -228), (s * 112, -240), (s * 122, -262), n=12)],
                      W0 * 0.9, 20, grp=g)
        self.part(head, 170)
        g = self.groups[-1]
        for s in (-1, 1):
            g.append(('fill', [(s * 18, -222), (s * 44, -232), (s * 40, -214)], 20))
            g.append(('fill', circle_pts(s * 11, -160, 5.5, 10), 30))
        self.line([tuple(p) for p in bez((-24, -170), (-10, -164), (10, -164), (24, -170), n=8)], P(1.8), 60, grp=g)
        # garras (mangas) segurando o símbolo da Luz contra o peito
        self._g().append(('glyph', (0, 20), 72 / 0.47))
        for s in (-1, 1):
            arm = [tuple(p) for p in bez((s * 80, -40), (s * 120, 0), (s * 90, 40), (s * 52, 40), n=12)]
            self.part(_ribbon(arm, lambda u: 30 - 10 * u), 198, W0 * 0.85)
            g = self.groups[-1]
            for k in range(3):
                y = 26 + k * 10
                self.line([(s * 52, y), (s * 36, y + 4)], W0 * 0.7, 0, grp=g)

    def _paint(self, surf, lt, ox, oy, a):
        for op in self.ops:
            if op[0] == 'fill':
                fa = clamp01((lt - op[1]) / 0.5) * a
                if fa > 0:
                    pygame.draw.polygon(surf, gray(op[3], fa), [(x + ox, y + oy) for x, y in op[2]])
            else:
                op[2].draw(surf, lt, ox, oy, a)

    def draw(self, L, lt, ox, oy=0, a=1.0):
        if lt < self.t0 or a <= 0:
            return
        if lt < self.end:
            self._paint(L, lt, ox, oy, a)
            return
        if self.cache is None:
            xs = [x for op in self.ops if op[0] == 'fill' for x, _ in op[2]]
            ys = [y for op in self.ops if op[0] == 'fill' for _, y in op[2]]
            pad = 20
            self._c0 = (min(xs) - pad, min(ys) - pad)
            self.cache = pygame.Surface((int(max(xs) - min(xs)) + 2 * pad, int(max(ys) - min(ys)) + 2 * pad),
                                        pygame.SRCALPHA)
            self.cache.fill((255, 255, 255, 0))
            self._paint(self.cache, 99.0, -self._c0[0], -self._c0[1], 1.0)
        img = self.cache
        if a < 1:
            img = img.copy()
            img.set_alpha(int(255 * a))
        L.blit(img, (self._c0[0] + ox, self._c0[1] + oy))


# ------------------------------------------------------------------ papel
def _noise(rng, w, h, cell):
    sw, sh = max(2, w // cell + 2), max(2, h // cell + 2)
    a = (rng.random((sw, sh)) * 255).astype(np.uint8)
    s = pygame.surfarray.make_surface(np.dstack([a, a, a]))
    s = pygame.transform.smoothscale(s, (w, h))
    return pygame.surfarray.array3d(s)[:, :, 0].astype(np.float32) / 255.0


def make_parchment(w, h, seed=7):
    """Pergaminho procedural: ruído em várias oitavas + manchas + fibras."""
    rng = np.random.default_rng(seed)
    n = (_noise(rng, w, h, 420) * 0.30 + _noise(rng, w, h, 110) * 0.30 +
         _noise(rng, w, h, 24) * 0.22 + _noise(rng, w, h, 4) * 0.18)
    n = (n - n.mean()) / (n.std() + 1e-6)
    base = np.array(PAPER, np.float32)
    img = base[None, None, :] * (1 + 0.045 * n[..., None])
    # manchas de umidade (borda um pouco mais escura), calculadas só na caixa de cada mancha
    for _ in range(w // 900):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.uniform(50, 150)
        x0, x1 = int(max(0, cx - 1.3 * r)), int(min(w, cx + 1.3 * r))
        y0, y1 = int(max(0, cy - 1.3 * r)), int(min(h, cy + 1.3 * r))
        if x1 <= x0 or y1 <= y0:
            continue
        xx, yy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1), indexing='ij')
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
        ring = np.exp(-((d - 1) * 5) ** 2) * 0.05 + np.clip(1 - d, 0, 1) * 0.02
        img[x0:x1, y0:y1] *= (1 - ring)[..., None]
    surf = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8))
    # fibras do papel
    for _ in range(w * h // 9000):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        a = rng.uniform(0, math.pi)
        ln = rng.uniform(4, 16)
        c = int(rng.uniform(-14, 10))
        col = tuple(int(max(0, min(255, v + c))) for v in PAPER)
        pygame.draw.line(surf, col, (x, y), (x + ln * math.cos(a), y + ln * math.sin(a)), 1)
    return surf


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx.T - W / 2) / (W / 2)
    dy = (yy.T - H / 2) / (H / 2)
    d = np.sqrt(dx ** 2 * 0.8 + dy ** 2 * 1.1)
    v = np.clip(1.08 - 0.55 * np.clip(d - 0.45, 0, None) ** 1.6, 0.35, 1.0)
    a = (v * 255).astype(np.uint8)
    return pygame.surfarray.make_surface(np.dstack([a, a, a]))


def to_gray(src):
    """Cópia em tons de cinza (luminância) de uma superfície, preservando o alfa."""
    s = src.convert_alpha()
    rgb = pygame.surfarray.array3d(s).astype(np.float32)
    lum = (rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114).astype(np.uint8)
    out = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    pygame.surfarray.blit_array(out, np.dstack([lum, lum, lum]))
    pygame.surfarray.pixels_alpha(out)[...] = pygame.surfarray.array_alpha(s)
    return out


def load_voice(n):
    for ext in ('.mp3', '.ogg', '.wav'):
        p = os.path.join(VOZ_DIR, f'abertura_{n:02d}{ext}')
        if os.path.exists(p):
            try:
                return pygame.mixer.Sound(p)
            except Exception:
                return None
    return None


# ------------------------------------------------------------------ cena
class Abertura(Scene):
    def __init__(self, game):
        super().__init__(game)
        audio.music('abertura')               # cordas graves e suaves (o menu troca para a sua música)
        audio.ambience([])
        audio.get().stop_loop()
        self.t = 0.0
        self._schedule()
        # papel: uma faixa de 4000 px repetida em espelho (sem emenda visível)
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
        self._gcache = {}
        self.f_txt = font(30)
        self.f_big = font(58)
        self.f_name = font(30)
        self.f_const = font(24)
        self.f_hint = font(16)
        self.skip_hint = 0.0
        self.sfx_done = set()
        self.leaving = False
        self.voice_ch = None
        self._build()

    def _schedule(self):
        """Monta a linha do tempo. Com áudio de narração, cada fala começa depois da anterior
        terminar e o painel dura pelo menos até a última fala acabar."""
        self.panels = []                 # [(chave, início, duração, [(t no painel, texto, som)])]
        acc = 0.0
        n = 0
        self.has_voice = False
        self.warps = []
        for key, dur, lines in ROTEIRO:
            out = []
            prev_end = 0.0
            for t0, txt in lines:
                n += 1
                snd = load_voice(n) if audio.get().ok else None
                start = max(t0, prev_end + 0.35) if out else t0
                if snd:
                    self.has_voice = True
                    prev_end = start + snd.get_length()
                else:
                    prev_end = max(prev_end, start)
                out.append((start, txt, snd))
            dur0 = dur
            if self.has_voice:
                dur = max(dur, prev_end + 0.5 + TRANS * 0.6)
            self.panels.append((key, acc, dur, out))
            # distorção de tempo: o roteiro foi desenhado com as falas nos instantes t0; com a voz
            # gravada elas começam mais tarde. Interpolando linearmente entre esses pontos, cada
            # animação continua caindo junto da sua fala (o dragão surge quando a voz diz "dragão").
            d = [0.0] + [t0 for t0, _ in lines] + [dur0]
            a = [0.0] + [s for s, _, _ in out] + [dur]
            self.warps.append((np.array(a), np.array(d)))
            acc += dur
        self.total = acc
        self.S = {key: start for key, start, _, _ in self.panels}
        self.I = {key: i for i, (key, _, _, _) in enumerate(self.panels)}

    def warp(self, i, lt):
        """Tempo real no painel i -> tempo do roteiro (o usado pelas animações)."""
        a, d = self.warps[i]
        if lt <= 0:
            return lt
        if lt >= a[-1]:
            return d[-1] + (lt - a[-1])
        return float(np.interp(lt, a, d))

    def at(self, key, td):
        """Instante absoluto em que o painel `key` chega ao tempo de roteiro td (para os efeitos sonoros)."""
        i = self.I[key]
        a, d = self.warps[i]
        return self.S[key] + (td if td <= 0 else float(np.interp(td, d, a)))

    # --------------------------------------------------------------- roteiro
    def _build(self):
        rnd = random.Random(3)
        # painel "deuses": os cinco símbolos num pentágono, ligados por uma estrela
        self.penta = []
        R, cy = 165, 290
        pos = [(R * math.sin(2 * math.pi * k / 5), cy - R * math.cos(2 * math.pi * k / 5)) for k in range(5)]
        for k, (word, _, kind) in enumerate(ARTES):
            t0 = PENTA_T0 + k * PENTA_DT
            self.penta.append((t0, pos[k], glyph(kind, pos[k][0], pos[k][1], 46, t0)))
        star = [pos[(2 * k) % 5] for k in range(6)]
        self.penta_star = Stroke(star, 2, PENTA_T0 + 5 * PENTA_DT + 0.6, 2.4, v=120)
        self.penta_ring = Stroke(circle_pts(0, cy, R + 70, 120), 3, PENTA_T0 + 5 * PENTA_DT, 2.2, v=80)

        # os deuses de cada Arte (no centro do seu painel)
        self.gods = {kind: God(0, 545, 300, 0.2, kind, horns=(kind == 'luz')) for _, _, kind in ARTES}

        # Ponto: centelhas espalhadas, acendendo a partir do símbolo
        self.dots = []
        for k in range(46):
            x = rnd.uniform(-600, 600)
            y = rnd.uniform(60, 520)
            if abs(x) < 170:
                x += 340 if x > 0 else -340
            d = math.hypot(x, y - 194)
            self.dots.append((x, y, rnd.uniform(2.5, 6.5), 1.2 + d / 420))
        # Reta: Lineia liga as estrelas e desenha as constelações de Escorpião, Touro e Gêmeos
        self.consts = []
        for name, (cx0, cy0, cw, ch), t0, stars, links in CONSTELACOES:
            pts = [(cx0 + sx * cw, cy0 + sy * ch, sz) for sx, sy, sz in stars]
            sts = []
            for k, (i, j) in enumerate(links):
                a, b = pts[i][:2], pts[j][:2]
                sts.append(Stroke([a, b], 3.2, t0 + 0.5 + k * 0.11, 0.25, v=55))
            end = t0 + 0.5 + len(links) * 0.11 + 0.3
            # rótulo num espaço livre perto de cada figura (fora da linha do chão)
            rx, ry = {'Escorpião': (.78, .60), 'Touro': (.16, 1.0), 'Gêmeos': (.47, -.12)}[name]
            lx, ly = cx0 + rx * cw, cy0 + ry * ch
            self.consts.append((name, t0, pts, sts, end, (lx, ly)))
        self.path = Stroke([(-640, 548), (640, 548)], 5, 1.0, 1.6)
        # Cor: faixas de aguada (campos e céu) pintadas em tons diferentes
        self.bands = []
        for k in range(5):
            y = 120 + k * 95 + rnd.uniform(-15, 15)
            pts = bez((-650, y), (-250, y - 40 + rnd.uniform(-20, 20)), (250, y + 40), (650, y - 10), n=40)
            self.bands.append((pts, 200 + k * 9, 1.2 + k * 0.35))
        # Curva: colinas, rio e ondas + o polígono de controle de uma das curvas
        self.hill_ctrl = [(-640, 470), (-380, 250), (-120, 560), (120, 300)]
        self.curves = [Stroke(bez(*self.hill_ctrl), 6, 1.2, 1.4),
                       Stroke(bez((120, 300), (300, 120), (480, 460), (650, 330)), 6, 2.0, 1.4),
                       Stroke(bez((-650, 520), (-300, 470), (200, 600), (650, 500)), 4, 2.6, 1.4, v=60)]
        for k in range(6):
            x0 = -600 + k * 210
            self.curves.append(Stroke(bez((x0, 95), (x0 + 50, 55), (x0 + 110, 135), (x0 + 160, 95), n=20), 3,
                                      3.0 + k * 0.15, 0.6, v=80))
        # Luz: sol e a sombra do deus projetada no chão (cisalhamento + escala, Fase IV)
        self.sun = glyph('luz', 470, 130, 110, 1.0)
        g = self.gods['luz']
        y0 = g.y
        M = cg.T2(g.x, y0) @ cg.Sh2(2.4, 0) @ cg.S2(1, 0.28) @ cg.T2(-g.x, -y0)
        self.shadow = [tuple(p) for p in cg.apply2(M, g.robe + [g.head])]

        # revolta: Lúmen grande ao centro, os outros quatro pequenos aos lados
        self.revolt_vorax = God(0, 560, 360, 0.0, 'luz', horns=True)
        self.revolt_others = [God(x, 560, 190, 0.0, kind) for x, kind in
                              ((-520, 'ponto'), (-330, 'reta'), (330, 'cor'), (520, 'curva'))]
        self.revolt_rays = []
        for k in range(16):
            a = -math.pi / 2 + (k - 7.5) * 0.16
            self.revolt_rays.append(Stroke([(110 * math.cos(a), 300 + 110 * math.sin(a) * 0.8),
                                            (560 * math.cos(a), 300 + 400 * math.sin(a) * 0.8)], 4,
                                           1.4 + abs(k - 7.5) * 0.05, 0.5, v=40))
        # castigo: os quatro cercam Lúmen e o transformam no dragão Vorax
        self.punish_others = [God(x, 570, 210, 0.0, kind) for x, kind in
                              ((-520, 'ponto'), (-300, 'reta'), (300, 'cor'), (520, 'curva'))]
        self.punish_vorax = God(0, 520, 300, 0.0, 'luz', horns=True)
        self.punish_rays = []
        for k, g2 in enumerate(self.punish_others):
            gx, gy = g2.x, g2.y - 1.17 * g2.h
            self.punish_rays.append(Stroke(bez((gx, gy), (gx * 0.6, gy - 120), (gx * 0.2, 200), (0, 300)), 4,
                                           1.2 + k * 0.25, 1.2, v=30))
        self.punish_swirl = [Stroke([(r * math.cos(a0 + u * 5) , 300 + 0.7 * r * math.sin(a0 + u * 5))
                                     for u, r in ((i / 40, 60 + i * 5) for i in range(41))], 4, 3.9 + j * 0.15, 0.9, v=60)
                             for j, a0 in enumerate((0, 2.1, 4.2))]
        # vingança: o dragão no meio, os quatro deuses caindo
        self.splat = []
        for k in range(26):
            a = rnd.uniform(0, 2 * math.pi)
            d = rnd.uniform(200, 360)
            self.splat.append((math.cos(a) * d, 300 + math.sin(a) * d * 0.6, rnd.uniform(3, 11), rnd.uniform(1.0, 2.2)))
        self.swirls = [Stroke(bez((-560, 120 + 60 * k), (-200, 40 + 90 * k), (200, 200 + 40 * k), (560, 90 + 70 * k)), 4,
                              0.3 + 0.25 * k, 1.6, v=70) for k in range(4)]
        self.fallen = [God(x, 600, 170, -5.0, kind) for x, kind in
                       ((-540, 'ponto'), (-380, 'reta'), (380, 'cor'), (540, 'curva'))]
        # achatar: linhas de velocidade (o golpe de cima para baixo)
        self.speed = [Stroke([(x, 60 + rnd.uniform(0, 60)), (x + rnd.uniform(-10, 10), 250 + rnd.uniform(0, 80))], 3,
                             1.2 + rnd.uniform(0, 0.4), 0.35, v=60) for x in range(-520, 540, 70)]
        # o Vorax a pincel (Lúmen corrompido), um por tamanho/painel: (centro x, chão, escala)
        self.ink_castigo = VoraxLumen(0, 552, 0.47, t0=4.3, dur=2.4)
        self.ink_vinganca = VoraxLumen(0, 470, 0.49, t0=0.3, dur=2.4)
        self.ink_cristais = VoraxLumen(0, 371, 0.215, t0=0.0, dur=1.2)
        # o Vorax 3D do jogo (Fase IX), para sobrevoar o reino no achatamento
        from engine import model as MDL3
        self.vorax3d = MDL3.load_anim('vorax_anim')
        _, _, vc = self.vorax3d.pose('lo', 'Flying', 0)
        # mesmos tons do reino: luminância clareada (a pele vermelha-escura viraria um borrão preto)
        self.vorax3d_cols = [(int(min(235, 95 + 0.9 * (c[0] * .299 + c[1] * .587 + c[2] * .114))),) * 3 for c in vc]
        # reino: nuvens de pincel
        self.clouds = []
        for k in range(5):
            cx = rnd.uniform(-560, 560)
            cy = rnd.uniform(80, 180)
            r = rnd.uniform(30, 55)
            pts = bez((cx - 2.6 * r, cy + 10), (cx - 2 * r, cy - 1.6 * r), (cx - 0.2 * r, cy - 1.8 * r), (cx + 0.6 * r, cy - 0.4 * r))
            pts += bez((cx + 0.6 * r, cy - 0.4 * r), (cx + 1.6 * r, cy - 1.5 * r), (cx + 3 * r, cy - 0.6 * r), (cx + 2.4 * r, cy + 10))
            self.clouds.append(Stroke(pts, 5, 0.4 + k * 0.35, 1.4))
        # cristais e seus rastros
        self.cryst = []
        for k, (ex, ey) in enumerate(((-520, 120), (520, 140), (-470, 470), (500, 460))):
            pts = bez((0, 300), (ex * 0.3, 300 - 260 * (1 if ey < 300 else -0.3)), (ex * 0.8, ey + (60 if ey < 300 else -60)), (ex, ey))
            self.cryst.append((Stroke(pts, 3, 1.4 + k * 0.3, 1.5, v=110), np.asarray(pts), 1.4 + k * 0.3))
        # gerações: a grade de pixels
        self.grid_cells = []
        for gx in range(-9, 10):
            for gy in range(0, 4):
                self.grid_cells.append((gx * 56, 330 + gy * 56, rnd.uniform(0.4, 3.0)))
        # profecia: linhas de fuga atrás do cavaleiro (um vislumbre de profundidade)
        self.vanish = [Stroke([(560, 250), (560 - 1200, 250 + k * 70)], 2, 3.0 + abs(k) * 0.12, 1.4, v=100)
                       for k in range(-4, 5)]
        self.horizon = Stroke([(-620, 420), (620, 420)], 5, 0.5, 1.6)

        # reino 3D - modelos do jogo, com névoa branca e contorno de tinta
        from engine import model as MDL
        from engine.render3d import Renderer3D
        # viewport maior que a tela (nada é cortado nas bordas); o fov vertical cresce na mesma
        # proporção da altura, então o reino mantém o tamanho que tinha numa janela de 420 px
        fov = 2 * math.degrees(math.atan(math.tan(math.radians(21)) * 620 / 420))
        self.r3 = Renderer3D((0, 0, 1400, 620), fov=fov)
        self.r3.fog_color = (255, 255, 255)
        self.r3.fog_start, self.r3.fog_end, self.r3.fog_max = 8, 34, 0.92
        self.r3.light = cg.normalize((0.5, 0.8, 0.35))
        self.r3.ambient = 0.45
        self.r3.hq = False
        self.kingdom = []
        place = [('castle', 0, 0, 2.4, 0), ('house', -3.8, 2.4, 1.0, 20), ('house', 3.9, 2.6, 1.0, -30),
                 ('mill', -6.4, -0.5, 1.4, 0), ('watchtower', 6.2, -0.6, 1.4, 10),
                 ('mountain', -12, -24, 9.0, 0), ('mountain', 2, -32, 13.0, 40), ('mountain', 15, -22, 8.0, 20),
                 ('mountain', -26, -36, 11.0, 10)]
        for k in range(11):
            place.append(('pine', rnd.uniform(-11, 11), rnd.uniform(-7, 5), rnd.uniform(1.0, 1.7), rnd.uniform(0, 360)))
        for name, x, z, s, rot in place:
            if name == 'pine' and abs(x) < 2.2 and abs(z) < 2.2:
                continue
            m = MDL.load(name)
            if m.lod is not None:
                m = m.lod                         # versão simplificada: num traço de tinta não faz falta
            cols = [(int(c[0] * .299 + c[1] * .587 + c[2] * .114),) * 3 for c in m.cols]   # tons de cinza
            self.kingdom.append((m, cols, cg.T3(x, 0, z) @ cg.Ry(rot) @ cg.S3(s, s, s)))

    # ------------------------------------------------------------------ fluxo
    def panel_at(self, t):
        for i in range(len(self.panels) - 1, -1, -1):
            if t >= self.panels[i][1]:
                return i
        return 0

    def cam_x(self, t):
        """Centro do painel atual; desliza (ease) para o próximo nos últimos TRANS s."""
        i = self.panel_at(t)
        _, start, dur, _ = self.panels[i]
        k = ease((t - (start + dur - TRANS)) / TRANS) if i < len(self.panels) - 1 else 0.0
        drift = (t - start) * 6                   # leve deriva enquanto o painel está parado
        return (i + k) * PW + drift * (1 - k)

    def skip(self):
        if not self.leaving:
            self.leaving = True
            if self.voice_ch:
                self.voice_ch.fadeout(300)
            audio.get().duck(1.0)
            from scenes import menu
            self.game.goto(lambda g: menu.Menu(g))

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN):
            self.skip()
        elif e.type == pygame.MOUSEBUTTONDOWN:
            self.skip()
        elif e.type in (pygame.KEYDOWN, pygame.MOUSEMOTION):
            self.skip_hint = 2.5

    def update(self, dt):
        self.t += dt
        self.skip_hint = max(0.0, self.skip_hint - dt)
        S = self.S
        a = audio.get()
        # narração gravada
        for i, (key, start, dur, lines) in enumerate(self.panels):
            for j, (t0, _, snd) in enumerate(lines):
                if snd and ('voz', i, j) not in self.sfx_done and self.t >= start + t0 and not self.leaving:
                    self.sfx_done.add(('voz', i, j))
                    if a.ok and not a.muted:
                        snd.set_volume(min(1.0, a.vol['master'] * 1.0))
                        self.voice_ch = snd.play()
        if self.has_voice and not self.leaving:
            busy = self.voice_ch is not None and self.voice_ch.get_busy()
            a.duck(0.45 if busy else 1.0)
        # (sem efeitos sonoros: só a narração e a música)
        if self.t >= self.total + FINAL:
            self.skip()

    # ------------------------------------------------------------------ desenho
    def _paper(self, surf, x0):
        """Copia a janela [x0, x0+W) do papel repetido em espelho (período 2 * largura)."""
        pw = self.paper.get_width()
        x = 0
        u = int(x0) % (2 * pw)
        while x < W:
            src, off = (self.paper, u) if u < pw else (self.paper_m, u - pw)
            n = min(W - x, pw - off)
            surf.blit(src, (x, 0), (off, 0, n, H))
            x += n
            u = (u + n) % (2 * pw)

    def draw(self, surf):
        t = self.t
        cx = self.cam_x(min(t, self.total - 0.001))
        L = self.layer
        L.fill((255, 255, 255))
        # desenha o painel atual e os vizinhos que estejam visíveis
        for i, (key, start, dur, _) in enumerate(self.panels):
            ox = i * PW - cx + W / 2
            if -W < ox < 2 * W:
                lt = self.warp(i, t - start) + (TRANS * 0.5 if i > 0 else 0)   # começa a pintar enquanto chega
                getattr(self, f'_p_{key}')(L, lt, ox)
        # pós-processamento (operações de blend do SDL, por pixel):
        #   conteúdo em cinza c  ->  fator de tinta  f = INK + c * (255 - INK) / 255
        #   quadro = papel * f / 255       (branco = só papel, preto = tinta sépia cheia)
        # (blit de superfícies constantes: no SDL é ~30x mais rápido que fill com special_flags)
        L.blit(self._k_mul, (0, 0), special_flags=pygame.BLEND_MULT)
        L.blit(self._k_add, (0, 0), special_flags=pygame.BLEND_ADD)
        self._paper(surf, cx - W / 2 + 100)
        surf.blit(L, (0, 0), special_flags=pygame.BLEND_MULT)
        surf.blit(self.vign, (0, 0), special_flags=pygame.BLEND_MULT)
        self._narration(surf)
        # escurece no começo e no fim
        fade = max(clamp01(1 - t / 1.2), clamp01((t - self.total) / (FINAL * 0.8)))
        if fade > 0:
            self._shade.set_alpha(int(255 * fade))
            surf.blit(self._shade, (0, 0))
        if self.skip_hint > 0 or t < 4:
            a = int(160 * min(1.0, self.skip_hint if t >= 4 else clamp01((t - 1) / 1)))
            if a > 0:
                img = self.f_hint.render('ESPAÇO para pular', True, TXT)
                img.set_alpha(a)
                surf.blit(img, img.get_rect(bottomright=(W - 22, H - 16)))

    def _narration(self, surf):
        i = self.panel_at(self.t)
        _, start, dur, lines = self.panels[i]
        lt = self.t - start
        cur = None
        for k, (t0, txt, snd) in enumerate(lines):
            if lt >= t0:
                end = lines[k + 1][0] if k + 1 < len(lines) else dur - TRANS * 0.6
                cur = (t0, end, txt)
        if not cur:
            return
        t0, end, txt = cur
        a = min(clamp01((lt - t0) / 0.6), clamp01((end - lt) / 0.5))
        if a <= 0:
            return
        img = self.f_txt.render(txt, True, TXT)
        img.set_alpha(int(255 * a))
        surf.blit(img, img.get_rect(center=(W // 2, H - 92)))

    # ------------------------------------------------------------------ utilidades
    def _g(self, key, fn):
        if key not in self._gcache:
            self._gcache[key] = to_gray(fn())
        return self._gcache[key]

    def _sprite(self, L, name, scale, center, a=1.0, flip=False):
        img = self._g((name, scale, flip), lambda: self.assets.sprite(name, scale, flip))
        if a < 1:
            img = img.copy()
            img.set_alpha(int(255 * clamp01(a)))
        L.blit(img, img.get_rect(midbottom=center))

    def _word(self, L, lt, ox, k):
        """Nome da Arte (grande) e do seu deus, no alto do painel."""
        word, god, _ = ARTES[k]
        a = clamp01((lt - 0.3) / 0.7)
        if a <= 0:
            return
        img = self.f_big.render(word, True, (0, 0, 0))
        img.set_alpha(int(255 * a))
        L.blit(img, img.get_rect(midleft=(ox - 600, 78)))
        b = clamp01((lt - 1.0) / 0.7)
        if b > 0:
            img = self.f_name.render(god, True, (40, 40, 40))
            img.set_alpha(int(255 * b))
            L.blit(img, img.get_rect(midleft=(ox - 597, 126)))

    def _wash(self, L, pts, v, a, ox, width=60):
        """Faixa de aguada: uma pincelada larga e clara."""
        if a <= 0:
            return
        col = gray(v, a)
        for x, y in pts:
            pygame.draw.circle(L, col, (x + ox, y), width / 2)

    # ------------------------------------------------------------------ painéis
    def _p_deuses(self, L, lt, ox):
        self.penta_ring.draw(L, lt, ox)
        self.penta_star.draw(L, lt, ox)
        for k, (t0, (x, y), st) in enumerate(self.penta):
            for s in st:
                s.draw(L, lt, ox)
            a = clamp01((lt - t0 - 0.3) / 0.6)
            if a > 0:
                img = self.f_name.render(ARTES[k][0], True, (0, 0, 0))
                img.set_alpha(int(255 * a))
                dy = 62 if y > 200 else -62
                L.blit(img, img.get_rect(center=(ox + x, y + dy)))

    def _p_ponto(self, L, lt, ox):
        for x, y, r, t0 in self.dots:
            k = clamp01((lt - t0) / 0.3)
            if k > 0:
                pygame.draw.circle(L, gray(30, k), (ox + x, y), r * (0.6 + 0.4 * k))
        self.gods['ponto'].draw(L, lt, ox)
        self._word(L, lt, ox, 0)

    def _star(self, L, x, y, r, a, tw):
        """Estrela de tinta: ponto + brilho em cruz (as maiores ganham raios mais longos)."""
        col = gray(15, a)
        rr = r * 1.3 * (1 + 0.12 * tw)
        pygame.draw.circle(L, col, (x, y), max(2.0, rr * 0.5))
        if r >= 3.5:
            k = rr * 1.5
            pygame.draw.line(L, gray(50, a), (x - k, y), (x + k, y), 2 if r >= 6 else 1)
            pygame.draw.line(L, gray(50, a), (x, y - k), (x, y + k), 2 if r >= 6 else 1)

    def _p_reta(self, L, lt, ox):
        self.path.draw(L, lt, ox)
        for n, (name, t0, pts, sts, end, (lx, ly)) in enumerate(self.consts):
            # as estrelas acendem primeiro; depois as retas as ligam, uma a uma
            for i, (x, y, r) in enumerate(pts):
                a = clamp01((lt - t0 - i * 0.02) / 0.4)
                if a > 0:
                    self._star(L, ox + x, y, r, a, math.sin(lt * 3 + i * 1.7 + n))
            for st in sts:
                st.draw(L, lt, ox)
            a = clamp01((lt - end) / 0.6)
            if a > 0:
                img = self.f_const.render(name, True, (35, 35, 35))
                img.set_alpha(int(255 * a))
                L.blit(img, img.get_rect(center=(ox + lx, ly)))
        self.gods['reta'].draw(L, lt, ox)
        self._word(L, lt, ox, 1)

    def _p_cor(self, L, lt, ox):
        for pts, v, t0 in self.bands:
            k = clamp01((lt - t0) / 1.2)
            self._wash(L, pts[:max(1, int(len(pts) * ease(k)))], v, k * 0.8, ox, 70)
        self.gods['cor'].draw(L, lt, ox)
        # aguada nos três círculos do símbolo (a mistura das cores-luz)
        g = self.gods['cor']
        a = clamp01((lt - 2.0) / 0.8)
        if a > 0:
            s = pygame.Surface((180, 180), pygame.SRCALPHA)
            for (dx, dy), v in zip(((0, -10), (-11, 8), (11, 8)), (150, 110, 190)):
                pygame.draw.circle(s, gray(v) + (int(110 * a),), (90 + dx, 90 + dy), 20)
            L.blit(s, (ox + g.x - 90, g.y - 1.17 * g.h - 90))
        self._word(L, lt, ox, 2)

    def _p_curva(self, L, lt, ox):
        # polígono de controle (tracejado) da primeira colina: a curva de Bézier "nasce" dele
        a = clamp01((lt - 0.6) / 0.6) * (1 - clamp01((lt - 3.6) / 1.0))
        if a > 0:
            pts = [(ox + x, y) for x, y in self.hill_ctrl]
            for p, q in zip(pts, pts[1:]):
                n = int(math.hypot(q[0] - p[0], q[1] - p[1]) // 14)
                for i in range(0, n, 2):
                    u0, u1 = i / n, (i + 1) / n
                    pygame.draw.line(L, gray(120, a), (p[0] + (q[0] - p[0]) * u0, p[1] + (q[1] - p[1]) * u0),
                                     (p[0] + (q[0] - p[0]) * u1, p[1] + (q[1] - p[1]) * u1), 2)
            for p in pts:
                pygame.draw.rect(L, gray(60, a), (p[0] - 5, p[1] - 5, 10, 10), 2)
        for st in self.curves:
            st.draw(L, lt, ox)
        self.gods['curva'].draw(L, lt, ox)
        self._word(L, lt, ox, 3)

    def _sphere(self):
        if not hasattr(self, '_sph'):
            arr = cg.phong_sphere(130, (220, 220, 220), 0.25, 0.75, 0.6, 18)
            self._sph = pygame.Surface((130, 130), pygame.SRCALPHA)
            pygame.surfarray.blit_array(self._sph, arr[..., :3])
            pygame.surfarray.pixels_alpha(self._sph)[...] = arr[..., 3]
        return self._sph

    def _p_luz(self, L, lt, ox):
        for st in self.sun:
            st.draw(L, lt, ox)
        # a sombra do deus e da esfera aparecem com a luz
        a = clamp01((lt - 1.8) / 1.0)
        if a > 0:
            pygame.draw.polygon(L, gray(175, a), [(x + ox, y) for x, y in self.shadow])
            pygame.draw.ellipse(L, gray(170, a), (ox - 470, 520, 190, 34))
            s = self._sphere().copy()
            s.set_alpha(int(255 * a))
            L.blit(s, s.get_rect(midbottom=(ox - 330, 540)))
        self.gods['luz'].draw(L, lt, ox)
        self._word(L, lt, ox, 4)

    def _kingdom(self, L, lt, ox, squash=1.0, orbit=0.0, key=0, dragon=None):
        """Reino 3D renderizado numa superfície branca à parte, a ~30 Hz (a câmera anda devagar),
        e multiplicado sobre a camada: só escurece, como tinta sobre o papel."""
        r = self.r3
        if not hasattr(self, '_kc'):
            self._kc = {}
        surf, last = self._kc.get(key, (None, -1.0))
        if surf is None or abs(lt - last) >= 1 / 30:
            if surf is None:
                surf = pygame.Surface(r.rect.size)
            surf.fill((255, 255, 255))
            a = math.radians(-18 + orbit)
            r.set_camera((13 * math.sin(a), 4.2, 13 * math.cos(a)), (0, 2.2 * squash, -3))
            r.begin()
            flat = cg.S3(1, max(0.015, squash), 1)
            for m, cols, M in self.kingdom:
                r.mesh(m.verts, m.faces, flat @ M, (200, 200, 200), colors=cols, cull=True, outline=(60, 60, 60))
            if dragon is not None:
                # o Vorax 3D (animação de voo do jogo), voando de leste para oeste
                dx, dy, dz, at = dragon
                v, f, _ = self.vorax3d.pose('lo', 'Flying', at)
                M = cg.T3(dx, dy, dz) @ cg.Ry(DRAGON_YAW) @ cg.S3(4.2, 4.2, 4.2)
                r.mesh(v, f, M, (200, 200, 200), colors=self.vorax3d_cols, cull=True, outline=(50, 50, 50))
            r.render(surf)
            self._kc[key] = (surf, lt)
        L.blit(surf, (int(ox - r.rect.w / 2), 280 - r.rect.h // 2), special_flags=pygame.BLEND_MULT)

    def _p_reino(self, L, lt, ox):
        self._kingdom(L, lt, ox, 1.0, orbit=lt * 2.2, key='reino')
        for st in self.clouds:
            st.draw(L, lt, ox, a=0.8)
        a = clamp01(lt / 1.5)
        if a > 0:
            R = pygame.Rect(0, 0, 1110, 430)
            R.center = (ox, 285)
            pygame.draw.rect(L, gray(40, a), R, 3)

    def _p_revolta(self, L, lt, ox):
        for st in self.revolt_rays:
            st.draw(L, lt, ox)
        # os outros deuses recuam (deslizam para fora) enquanto Lúmen cresce
        back = ease((lt - 1.4) / 1.6)
        for g in self.revolt_others:
            g.draw(L, lt + 3, ox + (60 if g.x > 0 else -60) * back)
        self.revolt_vorax.draw(L, lt + 3, ox, oy=-10 * back)

    def _p_castigo(self, L, lt, ox):
        for g in self.punish_others:
            g.draw(L, lt + 3, ox)
        for st in self.punish_rays:
            st.draw(L, lt, ox)
        k = ease((lt - 4.3) / 1.4)             # 0 = deus, 1 = dragão (junto da fala "...em um dragão")
        self.punish_vorax.draw(L, lt + 3, ox, a=1 - k)
        for st in self.punish_swirl:
            st.draw(L, lt, ox, a=1 - clamp01((lt - 6.4) / 0.8))
        self.ink_castigo.draw(L, lt, ox)

    def _p_vinganca(self, L, lt, ox):
        for st in self.swirls:
            st.draw(L, lt, ox)
        self.ink_vinganca.draw(L, lt, ox, 6 * math.sin(lt * 2))
        for x, y, r, t0 in self.splat:
            k = clamp01((lt - t0) / 0.25)
            if k > 0:
                pygame.draw.circle(L, gray(20), (ox + x * (0.7 + 0.3 * k), y), r * k)
        # os quatro deuses caem, um a um, e se desfazem
        for k, g in enumerate(self.fallen):
            t0 = 4.2 + k * 0.7
            f = ease((lt - t0) / 1.0)
            g.draw(L, 9.0, ox, oy=f * 120, a=1 - f)
            if 0 < f < 1:
                for j in range(5):
                    pygame.draw.circle(L, gray(40, 1 - f), (ox + g.x - 40 + j * 20, g.y - 60 + f * 160 + j * 9), 4)

    def _p_achatar(self, L, lt, ox):
        k = ease((lt - 1.4) / 2.2)                # 0 = 3D cheio, 1 = achatado
        u = (lt - 0.2) / 3.6                       # 0..1: travessia do dragão pelo céu
        drag = None
        if 0 <= u <= 1:
            x = 15 - 30 * u
            y = 4.9 - 1.3 * math.sin(math.pi * min(1.0, u * 1.6))    # mergulha sobre o castelo
            y -= 2.2 * k                      # a câmera desce com o reino achatado: o dragão acompanha
            drag = (x, y, 3.0, lt)
        self._kingdom(L, lt, ox, 1.0 - k, orbit=12, key='achatar', dragon=drag)
        for st in self.speed:
            st.draw(L, lt, ox, a=1 - clamp01((lt - 2.6) / 0.8))
        # depois de achatado: o horizonte vira uma linha de pixels
        if k >= 1:
            b = clamp01((lt - 3.8) / 1.0)
            for x in range(-540, 540, 12):
                if random.Random(x).random() < b:
                    L.fill(gray(70), (ox + x, 382 + (x // 12 % 3) * 4, 10, 4))

    def _p_cristais(self, L, lt, ox):
        self.ink_cristais.draw(L, lt, ox)
        for st, pts, t0 in self.cryst:
            st.draw(L, lt, ox)
            k = ease((lt - t0) / 1.5)
            if k > 0:
                n = len(pts) - 1
                x, y = pts[min(n, int(k * n))]
                self._diamond(L, ox + x, y, 26, lt)

    def _diamond(self, L, x, y, s, lt):
        a = lt * 1.8
        top = (x, y - s * 1.3)
        bot = (x, y + s * 1.3)
        lf = (x - s * math.cos(a), y)
        rt = (x + s * math.cos(a), y)
        f = (x + s * 0.35 * math.sin(a), y)
        pygame.draw.polygon(L, gray(150), [top, lf, bot, rt])
        pygame.draw.polygon(L, gray(90), [top, f, bot, lf])
        pygame.draw.polygon(L, gray(20), [top, lf, bot, rt], 3)
        pygame.draw.line(L, gray(20), top, bot, 2)

    def _p_geracoes(self, L, lt, ox):
        for x, y, t0 in self.grid_cells:
            k = clamp01((lt - t0) / 0.3)
            if k > 0:
                pygame.draw.rect(L, gray(60, k), (ox + x - 26, y - 26, 52, 52), 2)
        pygame.draw.line(L, gray(30, clamp01(lt / 0.8)), (ox - 560, 302), (ox + 560, 302), 4)
        # planicianos caminhando só para a esquerda e para a direita
        people = [('scout', -400, 1), ('smith', -150, -1), ('princess', 120, 1), ('king', 380, -1)]
        for k, (name, x0, d) in enumerate(people):
            a = clamp01((lt - 1.0 - k * 0.3) / 0.6)
            x = x0 + d * 30 * math.sin(lt * 0.8 + k)
            going = d * math.cos(lt * 0.8 + k) < 0
            self._sprite(L, name, 6, (ox + x, 300 + (2 if int(lt * 6 + k) % 2 else 0)), a=a, flip=going)

    def _p_profecia(self, L, lt, ox):
        # "...e transcenderia": o céu escurece em aguada e um raio de luz (o papel limpo) desce sobre ele
        a = clamp01((lt - 7.6) / 1.2)
        kx = ox - 300
        if a > 0:
            L.fill(gray(150, a * 0.55), (ox - 700, 0, 1400, 422))
            for k in range(6):
                w = 360 - k * 50
                pygame.draw.polygon(L, gray(150, a * 0.55 * (1 - (k + 1) / 6)),
                                    [(kx - w * 0.15, 0), (kx + w * 0.15, 0), (kx + w / 2, 422), (kx - w / 2, 422)])
        self.horizon.draw(L, lt, ox)
        for st in self.vanish:
            st.draw(L, lt, ox, a=0.7 * (1 - a * 0.5))
        # o cavaleiro, sozinho na borda do mundo, olhando para o horizonte
        self._sprite(L, 'knight', 12, (kx, 422), a=(lt - 1.0) / 1.0)
        if a > 0:
            for k in range(14):
                ang = k * math.pi / 7 + lt * 0.3
                rr = 110 + 20 * math.sin(lt * 3 + k)
                p0 = (kx + 70 * math.cos(ang), 330 + 70 * math.sin(ang))
                p1 = (kx + rr * math.cos(ang), 330 + rr * math.sin(ang))
                pygame.draw.line(L, gray(60, a), p0, p1, 3)
