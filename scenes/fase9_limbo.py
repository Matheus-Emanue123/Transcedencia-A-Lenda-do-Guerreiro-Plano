"""
fase9_limbo.py - O Limbo dos deuses antigos (fim da Fase IX).

Vorax foi selado, mas um deus antigo não pode morrer: cada um é a personificação da sua Arte, e matá-lo
apagaria a Arte do mundo. Vorax sabia disso: selou os outros quatro e tomou as Artes deles. Agora, com ele
também selado, as cinco Artes ficaram sem dono e Planícia entra em caos. Antes de cair, Origo escondeu as
armas dos deuses no Limbo. Lineu atravessa um portal até lá.

O Limbo é uma plataforma espectral sobre um buraco negro, num céu estrelado. No chão, o PENTAGRAMA do prólogo; em cada ponta, o altar de
um deus com a sua arma (na mesma ordem do prólogo: Ponto no topo e, em sentido horário, Reta, Cor, Curva e
Luz). No centro, um sexto altar, quebrado, com o livro "A Arte dos Geômetras". Cada altar abre um ritual
(fase9_rituais.py) como uma VISÃO do mundo real: a câmera atravessa o altar e o efeito acontece em Planícia.

Computação gráfica aqui:
  * a ilha é uma superfície de revolução (perfil girado em torno do eixo y);
  * o pentagrama é uma textura gerada em código (anel, estrela de 5 pontas = vértices do pentágono ligados
    de 2 em 2, e os cinco símbolos) aplicada no chão como decal aditivo;
  * as estrelas são partículas fixas numa esfera em volta do observador (não mudam com a translação da
    câmera: parecem infinitamente distantes);
  * as armas flutuam com a matriz T(altar) · T(0, h + a·sen(ωt), 0) · Ry(giro) · S, e as rochas orbitam a ilha;
  * em volta, as ruínas de um TEMPLO antigo: colunata com pilares inteiros, quebrados ao meio (vértices acima
    do corte achatados num topo irregular) e caídos, vigas, lajes flutuando e estátuas;
  * o chão é uma plataforma ESPECTRAL (disco de luz aditivo, translúcido) e, por ela, vê-se o buraco negro
    logo abaixo: esfera preta, disco de acreção em textura gerada em código e anel de fótons em billboard; o gás
    espirala com ω ∝ r^-1,5. Só os altares ficam em rochas flutuantes (lentes de revolução).
"""
import math
import random
import numpy as np
import pygame

from engine import cg, audio
from engine import model as MDL

LIMBO = np.array([0.0, 0.0, -3000.0])       # longe do mundo: nada de Planícia aparece aqui
R_ALTAR = 20.0                              # raio do pentagrama (onde ficam os altares)
PLAT_R = 34.0                               # raio da ilha
SPAWN_OFF = np.array([0.0, 0.0, -30.5])     # chegada: na borda sul, fora do anel, olhando para o centro (+z)
DAIS_S = 0.5                                # o círculo de invocação dos santuários, em escala menor
ALTAR_COLLIDE = 3.4
TEMPLE_R = 28.0                             # raio da colunata do templo em ruínas
BOOK_POS = np.array([0.0, 0.0, 0.0])

# na ordem do pentagrama do prólogo (Ponto no topo, sentido horário)
GODS = [
    {'key': 'agua', 'god': 'Origo', 'arte': 'Ponto', 'arma': 'Cajado da Centelha', 'col': (255, 236, 170),
     'topic': 'partículas', 'glyph': 'ponto'},
    {'key': 'lineia', 'god': 'Lineia', 'arte': 'Reta', 'arma': 'Arco do Horizonte', 'col': (120, 220, 255),
     'topic': 'raios e reflexão', 'glyph': 'reta'},
    {'key': 'croma', 'god': 'Croma', 'arte': 'Cor', 'arma': 'Pincel e Prisma', 'col': (255, 120, 190),
     'topic': 'modelos de cor', 'glyph': 'cor'},
    {'key': 'forma', 'god': 'Bézia', 'arte': 'Curva', 'arma': 'Adaga Dupla Curva', 'col': (190, 120, 255),
     'topic': 'modificadores', 'glyph': 'curva'},
    {'key': 'luz', 'god': 'Lúmen', 'arte': 'Luz', 'arma': 'Espada Solar', 'col': (255, 200, 80),
     'topic': 'iluminação e sombra', 'glyph': 'luz'},
]
BY_KEY = {g['key']: g for g in GODS}


def altar_pos(k):
    a = 2 * math.pi * k / 5
    return LIMBO + np.array([R_ALTAR * math.sin(a), 0.0, R_ALTAR * math.cos(a)])


def pentagram_texture(n=1024, col=(255, 214, 120)):
    """Textura RGBA do pentagrama (como no prólogo): anel duplo, estrela {5/2} e os cinco símbolos.
    Desenhada com pygame numa superfície em tons de cinza (intensidade) e convertida em cor + alfa."""
    s = pygame.Surface((n, n))
    s.fill((0, 0, 0))
    c = n / 2
    R = n * 0.36                                          # vértices do pentágono (onde ficam os altares)
    w = max(3, n // 160)
    pts = [(c + R * math.sin(2 * math.pi * k / 5), c - R * math.cos(2 * math.pi * k / 5)) for k in range(5)]
    for rad, ww in ((n * 0.425, w * 2), (n * 0.405, w), (R * 0.36, w)):
        pygame.draw.circle(s, (255, 255, 255), (int(c), int(c)), int(rad), ww)
    for k in range(5):                                    # estrela: liga cada vértice ao segundo seguinte
        a, b = pts[k], pts[(k + 2) % 5]
        pygame.draw.line(s, (255, 255, 255), a, b, w * 2)
    g = n * 0.05                                          # símbolos das Artes, um pouco para dentro
    for k, god in enumerate(GODS):
        a = 2 * math.pi * k / 5
        x, y = c + R * 0.66 * math.sin(a), c - R * 0.66 * math.cos(a)
        kind = god['glyph']
        if kind == 'ponto':
            pygame.draw.circle(s, (255, 255, 255), (int(x), int(y)), int(g * 0.3))
        elif kind == 'reta':
            pygame.draw.line(s, (255, 255, 255), (x - g, y + g * 0.55), (x + g, y - g * 0.55), w * 2)
        elif kind == 'cor':
            for dx, dy in ((0, -0.3), (-0.32, 0.22), (0.32, 0.22)):
                pygame.draw.circle(s, (255, 255, 255), (int(x + dx * g), int(y + dy * g)), int(g * 0.55), w)
        elif kind == 'curva':
            P = [(x - g, y + g * 0.5), (x - g * 0.5, y - g * 1.4), (x + g * 0.5, y + g * 1.4), (x + g, y - g * 0.5)]
            curve = []
            for i in range(25):
                t = i / 24
                m = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3     # Bézier cúbica (Bernstein)
                curve.append((sum(m[j] * P[j][0] for j in range(4)), sum(m[j] * P[j][1] for j in range(4))))
            pygame.draw.lines(s, (255, 255, 255), False, curve, w * 2)
        else:
            pygame.draw.circle(s, (255, 255, 255), (int(x), int(y)), int(g * 0.35), w)
            for j in range(10):
                aa = j * math.pi / 5
                pygame.draw.line(s, (255, 255, 255), (x + g * 0.5 * math.cos(aa), y + g * 0.5 * math.sin(aa)),
                                 (x + g * 0.85 * math.cos(aa), y + g * 0.85 * math.sin(aa)), w)
    s = pygame.transform.smoothscale(pygame.transform.smoothscale(s, (n // 2, n // 2)), (n, n))   # bordas suaves
    a = pygame.surfarray.array3d(s)[:, :, 0].astype(np.float32) / 255.0
    rgb = np.array(col, np.float32) * (1 - np.clip(a - 0.6, 0, 1)[:, :, None]) + 255.0 * np.clip(a - 0.6, 0, 1)[:, :, None]
    return np.dstack([rgb, a * 255.0]).astype(np.uint8)


def _temperature(x):
    """Cor do gás pela temperatura x (0 = frio, 1 = quente): vinho -> laranja -> amarelo -> branco."""
    stops = [(0.0, (110, 20, 60)), (0.35, (235, 90, 30)), (0.65, (255, 190, 90)), (1.0, (255, 250, 238))]
    x = np.clip(x, 0, 1)
    out = np.zeros(x.shape + (3,), np.float32)
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        m = (x >= a) & (x <= b)
        k = ((x - a) / (b - a))[m][:, None]
        out[m] = np.array(ca) * (1 - k) + np.array(cb) * k
    return out


def accretion_texture(n=512, rin=0.22, edge=0.03, gain=1.25):
    """Disco de acreção (RGBA, alfa = intensidade do brilho aditivo): anel de r = 0,22 a 1 (em raios da
    textura), borda interna nítida e quente, externa esmaecendo, com estrias em ESPIRAL (ruído no ângulo
    deslocado pelo log do raio: θ + 3·ln r) e grumos."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx - n / 2) / (n / 2), (yy - n / 2) / (n / 2)
    rr = np.hypot(u, v) + 1e-6
    th = np.arctan2(v, u)
    inner = np.clip((rr - rin) / edge, 0, 1)
    outer = np.clip((1.0 - rr) / 0.45, 0, 1) ** 1.6
    sp = th + 3.0 * np.log(rr)
    streak = (0.55 + 0.25 * np.sin(sp * 7) + 0.12 * np.sin(sp * 19 + 1.3) + 0.08 * np.sin(sp * 41 + 0.4))
    rng = np.random.default_rng(3)
    lumps = sum(np.sin(th * k + rng.uniform(0, 6) + rr * rng.uniform(4, 12)) * w
                for k, w in ((3, 0.08), (5, 0.06), (11, 0.05)))
    inten = np.clip(inner * outer * (streak + lumps) * gain, 0, 1)
    temp = np.clip(1.0 - (rr - rin) / (1 - rin), 0, 1) ** 1.3
    rgb = _temperature(temp)
    return np.dstack([rgb, inten * 255]).astype(np.uint8)


def photon_ring_texture(n=512):
    """Billboard do buraco negro: anel de fótons fino e muito brilhante logo fora da sombra (r = 0,26) e a
    imagem do disco curvada pela lente gravitacional: uma faixa larga mais forte em cima e embaixo da sombra
    (|sen θ|) - o disco de trás aparece "dobrado" por cima do buraco."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx - n / 2) / (n / 2), (yy - n / 2) / (n / 2)
    rr = np.hypot(u, v) + 1e-6
    th = np.arctan2(v, u)
    rs = 0.245                                         # raio da sombra (= raio do horizonte na escala do quadro)
    ring = np.exp(-((rr - rs * 1.06) / 0.012) ** 2) * 1.0 + np.exp(-((rr - rs * 1.06) / 0.05) ** 2) * 0.35
    band = np.clip((rr - rs * 1.1) / 0.03, 0, 1) * np.clip((0.62 - rr) / 0.3, 0, 1) ** 1.4
    lens = band * np.abs(np.sin(th)) ** 1.8 * (0.75 + 0.25 * np.sin(th * 9 + rr * 30))
    inten = np.clip(ring + lens * 1.5, 0, 1) * (rr > rs)
    temp = np.clip(ring * 1.2 + (1 - (rr - rs) / 0.4) * 0.6, 0, 1)
    rgb = _temperature(temp)
    # o decalque lê a textura como (largura, altura, 4): transposta, para "cima" ficar no eixo v
    return np.dstack([rgb, inten * 255]).astype(np.uint8).transpose(1, 0, 2).copy()


def spectral_platform_texture(n=1024, col=(170, 150, 255)):
    """Chão espectral (RGBA, alfa = brilho aditivo): véu bem fraco no disco todo (deixa ver o que há embaixo),
    anéis concêntricos, raios a cada 15°, uma trama hexagonal fina e a borda brilhante."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx - n / 2) / (n / 2), (yy - n / 2) / (n / 2)
    rr = np.hypot(u, v)
    th = np.arctan2(v, u)
    inside = (rr < 1.0).astype(np.float32)
    veil = 0.07 * inside
    rings = sum(np.exp(-((rr - q) / 0.004) ** 2) for q in (0.3, 0.55, 0.78, 0.9)) * 0.45
    frac = np.abs((th / (np.pi / 12) + 0.5) % 1 - 0.5)               # distância angular ao raio mais próximo
    spokes = np.exp(-(frac * (np.pi / 12) * rr / 0.003) ** 2) * 0.18 * np.clip((rr - 0.12) / 0.1, 0, 1)
    hexg = np.zeros_like(rr)                                          # trama: três famílias de linhas a 60°
    for ang in (0.0, np.pi / 3, 2 * np.pi / 3):
        d = (u * np.cos(ang) + v * np.sin(ang)) * 14
        hexg += np.exp(-((np.abs(d - np.round(d))) / 0.03) ** 2)
    hexg = np.clip(hexg, 0, 1) * 0.10
    rim = np.exp(-((rr - 0.985) / 0.01) ** 2) + np.exp(-((rr - 0.985) / 0.04) ** 2) * 0.35
    inten = np.clip((veil + rings + spokes + hexg) * inside + rim, 0, 1)
    c = np.array(col, np.float32)
    w = (np.clip(inten - 0.5, 0, 1) * 1.6)[:, :, None]               # traços fortes clareiam até o branco
    rgb = np.clip(c * (1 - w) + 255.0 * w, 0, 255)
    return np.dstack([rgb, inten * 255]).astype(np.uint8)


def floating_rock(sc, R, rnd):
    """Rocha flutuante sob um altar: lente de revolução (topo plano, fundo pontudo e irregular). Duas malhas:
    o topo iluminado e o lado de baixo SEM iluminação, tingido pelo brilho alaranjado do disco de acreção."""
    prof = [(0.0, 0.0), (R, 0.0), (R * 1.06, -0.5), (R * 0.85, -1.6), (R * 0.55, -3.0), (R * 0.25, -4.6), (0.0, -6.0)]
    v, f = sc.revolve(prof, 14)
    v = v.copy()
    for i in range(len(v)):                                   # bordas irregulares (o topo continua plano)
        if v[i, 1] < -0.2:
            k = rnd.uniform(0.82, 1.15)
            v[i, 0] *= k
            v[i, 2] *= k
            v[i, 1] *= rnd.uniform(0.9, 1.12)
    faces = [tuple(reversed(face)) for face in f]            # o perfil começa no topo: desvira as faces
    glow = np.array((255, 130, 60), float)
    top, under, ct, cu = [], [], [], []
    for face in faces:
        y = v[list(face), 1].mean()
        c = np.array((62, 56, 80), float) * rnd.uniform(0.9, 1.1)
        if y > -0.25:
            top.append(face)
            ct.append(tuple(int(x) for x in c))
        else:
            k = min(0.6, 0.08 + 0.55 * (-y / 6.0) ** 1.5)       # o brilho cresce para a ponta, que olha o disco
            under.append(face)
            cu.append(tuple(int(x) for x in c * 0.8 * (1 - k) + glow * 0.6 * k))
    # cópia dos vértices: na GPU cada array de vértices é uma malha
    return (v, top, ct), (v.copy(), under, cu)


class Portal:
    """Portal mágico: anel de pedras girando num plano vertical, dois anéis de luz e um redemoinho de
    partículas puxadas para o centro. yaw = direção da frente."""
    def __init__(self, pos, yaw=0.0, col=(190, 130, 255)):
        self.p = np.array(pos, float)
        self.yaw = yaw
        self.col = col
        self.t = 0.0
        self.k = 0.0                                      # abertura (0..1)

    def center(self):
        return self.p + np.array([0, 3.2, 0])

    def axes(self):
        y = math.radians(self.yaw)
        right = np.array([math.cos(y), 0.0, -math.sin(y)])
        return right, np.array([0, 1.0, 0])

    def update(self, dt, em):
        self.t += dt
        self.k = min(1.0, self.k + dt * 0.8)
        right, up = self.axes()
        c = self.center()
        R = 2.6 * self.k
        for _ in range(3):                                # partículas nascem no anel e correm para o centro
            a = random.uniform(0, 2 * math.pi)
            q = c + (right * math.cos(a) + up * math.sin(a)) * R
            em.burst(1, q, direction=c - q + (right * -math.sin(a) + up * math.cos(a)) * 1.5, speed=(1.5, 3.5))

    def near(self, pos, radius=2.2):
        return self.k > 0.6 and math.hypot(pos[0] - self.p[0], pos[2] - self.p[2]) < radius

    def draw(self, r, rocks):
        right, up = self.axes()
        c = self.center()
        R = 2.6 * self.k
        for rr, colk, w in ((R, 1.0, 6), (R * 0.82, 0.8, 3)):
            pts = [c + (right * math.cos(a) + up * math.sin(a)) * rr for a in np.linspace(0, 2 * math.pi, 33)]
            col = tuple(int(v * colk) for v in self.col)
            for a, b in zip(pts, pts[1:]):
                r.line(a, b, col, w)
        r.sphere(c, 0.3 + 0.6 * self.k + 0.08 * math.sin(self.t * 6), (210, 170, 255), layer=1.02)
        if rocks is not None:
            for j in range(9):                            # pedras orbitando o anel
                a = self.t * 0.9 + j * 2 * math.pi / 9
                q = c + (right * math.cos(a) + up * math.sin(a)) * (R + 0.7)
                M = cg.T3(*q) @ cg.Ry(self.t * 60 + j * 40) @ cg.S3(0.5, 0.5, 0.5)
                r.mesh(rocks.verts, rocks.faces, M, (110, 100, 130), colors=rocks.cols)


class Limbo:
    def __init__(self, sc):
        self.sc = sc
        self.t = 0.0
        self.book = False                         # Lineu já leu o livro?
        self.tried = False                        # já tentou pegar uma arma (e foi repelido)?
        self.portal_back = None
        rnd = random.Random(77)
        # A ilha deixou de ser uma laje de pedra: o chão é uma PLATAFORMA ESPECTRAL (luz translúcida, desenhada
        # como brilho aditivo) e, através dela, vê-se o buraco negro logo abaixo. Só os altares (e o altar
        # quebrado do centro) ficam em pedaços de rocha flutuando sobre ele.
        self.platform_tex = spectral_platform_texture()
        self.rock_parts = floating_rock(sc, 4.4, rnd)          # rochas sob os cinco altares
        self.rock_center = floating_rock(sc, 5.2, rnd)         # sob o altar quebrado do livro
        self.build_base()
        self.penta_tex = pentagram_texture()
        self.circle_tex = {g['key']: sc.make_circle_tex(g['col']) for g in GODS}
        self.models = {n: MDL.load(n) for n in ('arma_origo', 'arma_lineia', 'arma_croma', 'arma_prisma', 'arma_bezia',
                                                'arma_lumen', 'livro_geometras')}
        self.rocks = MDL.load('rocks')
        self.mountain = MDL.load('mountain')
        # estrelas: direções na esfera (fixas em relação ao observador)
        d = np.random.default_rng(5).normal(0, 1, (700, 3))
        self.star_dir = d / np.linalg.norm(d, axis=1, keepdims=True)
        tint = np.random.default_rng(6).uniform(0, 1, 700)
        self.star_col = np.stack([200 + 55 * tint, 190 + 40 * tint, 255 - 20 * tint], axis=1).astype(float)
        self.star_size = np.random.default_rng(7).uniform(0.7, 1.8, 700)
        # rochas e ilhas flutuando em volta
        self.floaters = []
        for i in range(22):
            a, rad = rnd.uniform(0, 2 * math.pi), rnd.uniform(46, 120)
            self.floaters.append({'p': LIMBO + np.array([rad * math.sin(a), rnd.uniform(-26, 22), rad * math.cos(a)]),
                                  's': rnd.uniform(2.0, 7.0), 'ry': rnd.uniform(0, 360), 'w': rnd.uniform(-12, 12),
                                  'ph': rnd.uniform(0, 6.3), 'm': self.rocks if i % 4 else self.mountain})
        # escombros do sexto altar
        self.rubble = [(BOOK_POS + np.array([math.cos(a) * rr, 0, math.sin(a) * rr]), rnd.uniform(0.5, 1.1),
                        rnd.uniform(0, 360)) for a, rr in [(rnd.uniform(0, 6.3), rnd.uniform(2.4, 4.0)) for _ in range(7)]]
        self.solids = []                          # colisão do templo: (x, z, raio) no mundo
        self.build_temple(random.Random(19))

    # ------------------------------------------------------------ o templo em ruínas
    def build_temple(self, rnd):
        """TEMPLO ANTIGO em ruínas em volta dos altares: um anel de colunatas (raio TEMPLE_R) com pilares
        inteiros ligados por vigas de pedra, pilares quebrados pela metade, pilares caídos e partidos, vigas
        tombadas, lajes do piso antigo flutuando sobre o buraco negro e estátuas de Anúbis na entrada.
        Peças baixadas (Kenney, Graveyard/Castle Kit; Anúbis de Zach Miller) e caixas; QUEBRAR um pilar é
        achatar os vértices acima da altura do corte num topo irregular (y' = min(y, h + ruído)).
        Tudo é transformado para o mundo uma vez e fundido numa malha estática só (uma chamada de desenho)."""
        sc = self.sc
        stone = lambda c, k=1.0: tuple(int(min(255, v * k)) for v in
                                       (0.5 * c[0] + 96, 0.48 * c[1] + 86, 0.45 * c[2] + 74))
        pil = sc.recolor(sc.sp['pilar'], stone)
        statue = sc.recolor(sc.sp['estatua'], lambda c: stone(c, 0.92))
        PW, PH = 1.5, 7.5                                       # largura e altura do pilar inteiro (m)
        ext = pil.verts.max(axis=0) - pil.verts.min(axis=0)
        Sp = cg.S3(PW / ext[0], PH / ext[1], PW / ext[2])
        parts = []                                              # (verts, faces, cores, M)

        def broken(h, top=False):
            """Pilar partido na altura relativa h. top=False: o toco de baixo; top=True: o pedaço de cima."""
            v = pil.verts.copy()
            g = np.random.default_rng(int(h * 1000) + top)
            jag = g.uniform(-0.05, 0.05, len(v))
            if top:
                v[:, 1] = np.maximum(v[:, 1], h + jag) - h
            else:
                v[:, 1] = np.minimum(v[:, 1], h + jag)
            return v

        def add(v, f, cols, M):
            parts.append((v, f, cols, M))

        def box(sx, sy, sz, M, col):
            v, f = cg.box(sx, sy, sz)
            add(v, f, [col] * len(f), M)

        def stone_col(k=1.0):
            g = rnd.uniform(0.88, 1.08) * k
            return (int(158 * g), int(146 * g), int(130 * g))

        # estado de cada uma das 24 posições da colunata (escolhido à mão, para a ruína ficar variada e espaçada):
        # I inteiro, Q quebrado ao meio, C caído, '-' vazio. A posição 12 (sul) é a entrada, ladeada pelos dois
        # pilares do portal (11 e 13). Restam 14 pilares.
        n = 24
        kinds = [{'I': 'inteiro', 'Q': 'quebrado', 'C': 'caido', 'T': 'toco', '-': None}[ch]
                 for ch in 'I--C-II-C-QI-I-QC-II-Q-C']
        tops = {}
        for k, kind in enumerate(kinds):
            if kind is None:
                continue
            a = math.radians(360.0 * k / n)
            x, z = TEMPLE_R * math.sin(a), TEMPLE_R * math.cos(a)
            c = LIMBO + np.array([x, 0.0, z])
            face = 360.0 * k / n
            # plinto de pedra (todo pilar, inteiro ou não, tem a base)
            box(PW * 1.45, 0.5, PW * 1.45, cg.T3(c[0], 0.25, c[2]) @ cg.Ry(face), stone_col(0.9))
            base = cg.T3(c[0], 0.5, c[2]) @ cg.Ry(face + rnd.uniform(-4, 4))
            if kind == 'inteiro':
                add(pil.verts, pil.faces, pil.cols, base @ Sp)
                tops[k] = c + np.array([0, 0.5 + PH, 0])
            elif kind in ('quebrado', 'toco'):
                h = rnd.uniform(0.38, 0.62) if kind == 'quebrado' else rnd.uniform(0.12, 0.22)
                add(broken(h), pil.faces, pil.cols, base @ Sp)
                for _ in range(rnd.randint(1, 3)):              # lascas no chão, em volta
                    q = c + np.array([rnd.uniform(-2.2, 2.2), 0.0, rnd.uniform(-2.2, 2.2)])
                    sz = rnd.uniform(0.25, 0.5)
                    add(self.rocks.verts, self.rocks.faces, [stone_col(0.85)] * len(self.rocks.faces),
                        cg.T3(q[0], 0.0, q[2]) @ cg.Ry(rnd.uniform(0, 360)) @ cg.S3(sz, sz, sz))
            if kind == 'caido':
                # toco em pé + o resto do fuste deitado, partido em dois, caído para fora ou para dentro
                h = rnd.uniform(0.18, 0.3)
                add(broken(h), pil.faces, pil.cols, base @ Sp)
                side = rnd.choice((-1, 1))
                # cai na diagonal, para fora do anel: os pedaços ficam deitados perto da borda da plataforma
                tang = np.array([math.cos(a), 0.0, -math.sin(a)]) * side * 0.55 +                     np.array([math.sin(a), 0.0, math.cos(a)]) * 0.83
                yaw = math.degrees(math.atan2(tang[0], tang[2]))
                # o fuste partiu em dois: o meio (de h até 0,62) e o topo com o capitel (de 0,62 até 1)
                g = np.random.default_rng(k)
                mid = pil.verts.copy()
                mid[:, 1] = np.clip(mid[:, 1], h, 0.62 + g.uniform(-0.04, 0.04, len(mid))) - h
                pieces = ((mid, (0.62 - h) * PH, 0.0), (broken(0.62, True), 0.38 * PH, 7.0))
                off = 1.2
                for piece, L, tilt in pieces:
                    q = c + tang * (off + L / 2)
                    off += L + 0.5
                    # deitado: Rx(90) leva o eixo do pilar (y) para z, e Ry(yaw) aponta z na direção da queda
                    M = (cg.T3(q[0], PW * 0.5, q[2]) @ cg.Ry(yaw + tilt) @ cg.Rx(90) @ cg.Ry(g.uniform(0, 30))
                         @ cg.T3(0, -L / 2, 0) @ Sp)
                    add(piece, pil.faces, pil.cols, M)
                    self.solids.append((q[0], q[2], 1.1))
            self.solids.append((c[0], c[2], 1.25))
        # vigas sobre pilares inteiros vizinhos; uma ou outra tombada no chão
        for k in range(n):
            k2 = (k + 1) % n
            if k in tops and k2 in tops:
                p0, p1 = tops[k], tops[k2]
                mid, d = (p0 + p1) / 2, p1 - p0
                L = float(np.linalg.norm(d)) + PW
                yaw = math.degrees(math.atan2(d[0], d[2]))
                box(1.3, 0.9, L, cg.T3(mid[0], mid[1] + 0.45, mid[2]) @ cg.Ry(yaw), stone_col(1.05))
            elif k in tops and kinds[k2] in ('quebrado', 'caido', 'toco') and rnd.random() < 0.6:
                # a viga caiu: uma ponta ainda apoiada no pilar inteiro, a outra no chão
                p0 = tops[k]
                a2 = math.radians(360.0 * k2 / n)
                p1 = LIMBO + np.array([TEMPLE_R * math.sin(a2), 0.4, TEMPLE_R * math.cos(a2)])
                mid, d = (p0 + p1) / 2, p1 - p0
                L = float(np.linalg.norm(d))
                yaw = math.degrees(math.atan2(d[0], d[2]))
                pitch = math.degrees(math.atan2(-d[1], math.hypot(d[0], d[2])))
                box(1.3, 0.9, L, cg.T3(*mid) @ cg.Ry(yaw) @ cg.Rx(pitch), stone_col(0.95))
        # lajes do piso antigo flutuando sob a plataforma espectral (vistas através dela, sobre o buraco negro)
        for _ in range(26):
            a = rnd.uniform(0, 2 * math.pi)
            rr = rnd.uniform(9.0, PLAT_R + 6)
            q = LIMBO + np.array([rr * math.sin(a), rnd.uniform(-3.5, -0.4), rr * math.cos(a)])
            w = rnd.uniform(1.6, 3.2)
            box(w, 0.35, w * rnd.uniform(0.6, 1.0), cg.T3(*q) @ cg.Ry(rnd.uniform(0, 90)) @ cg.Rx(rnd.uniform(-8, 8))
                @ cg.Rz(rnd.uniform(-8, 8)), stone_col(0.8))
        # estátuas de Anúbis guardando a entrada; uma terceira tombada perto de um pilar caído
        se = statue.verts.max(axis=0) - statue.verts.min(axis=0)
        Ss = cg.S3(2.4 / se[0], 4.2 / se[1], 2.4 / se[0])
        for side in (-1, 1):
            a = math.radians(180 + side * 24)
            q = LIMBO + np.array([(TEMPLE_R + 0.5) * math.sin(a), 0.0, (TEMPLE_R + 0.5) * math.cos(a)])
            box(2.6, 0.6, 2.6, cg.T3(q[0], 0.3, q[2]), stone_col(0.9))
            add(statue.verts, statue.faces, statue.cols, cg.T3(q[0], 0.6, q[2]) @ cg.Ry(180 + side * 24 + 180) @ Ss)
            self.solids.append((q[0], q[2], 1.6))
        fallen = [k for k, kd in enumerate(kinds) if kd == 'caido'] or [3]
        a = math.radians(360.0 * fallen[0] / n + 6)
        q = LIMBO + np.array([(TEMPLE_R - 3.0) * math.sin(a), 0.0, (TEMPLE_R - 3.0) * math.cos(a)])
        add(statue.verts, statue.faces, statue.cols, cg.T3(q[0], 1.0, q[2]) @ cg.Ry(70) @ cg.Rz(84) @ Ss)
        self.solids.append((q[0], q[2], 1.8))
        # funde tudo numa malha (SRU)
        vs, fs, cs, off = [], [], [], 0
        for v, f, cols, M in parts:
            vs.append(v @ M[:3, :3].T + M[:3, 3])
            if np.linalg.det(M[:3, :3]) < 0:                     # espelhamento inverte o lado das faces
                f = [tuple(reversed(ff)) for ff in f]
            fs.extend(tuple(i + off for i in ff) for ff in f)
            cs.extend(cols)
            off += len(v)
        self.temple = (np.vstack(vs), fs, cs)

    # ------------------------------------------------------------ base: o buraco negro
    def build_base(self):
        """O buraco negro sob a plataforma: esfera preta (horizonte de eventos: nada sai, nem luz), DISCO DE
        ACREÇÃO (anel de gás quente girando, textura gerada em código: branco por dentro, laranja e vinho por
        fora, com estrias em espiral) e o ANEL DE FÓTONS + a imagem do disco "dobrada" por cima e por baixo da
        esfera (lente gravitacional: a luz de trás do buraco é curvada até nós). O anel é um decalque sempre de
        frente para a câmera (billboard). Partículas de gás espiralam até ele com ω ∝ r^-1,5 (Kepler)."""
        sc = self.sc
        self.bh_c = LIMBO + np.array([0.0, -17.0, 0.0])
        self.bh_r = 6.5
        sph = [(math.sin(math.pi * i / 16), math.cos(math.pi * i / 16)) for i in range(17)]
        self.bh_sphere = sc.revolve([(x * self.bh_r, y * self.bh_r) for x, y in sph], 32)
        self.disk_tex = accretion_texture()
        # disco EXTERNO, gigante e mais frio: chega até o horizonte
        self.disk_far_tex = accretion_texture(rin=0.2, edge=0.12, gain=0.8)
        self.ring_tex = photon_ring_texture()
        # partículas (posições calculadas por fórmula a cada quadro, não por um emissor)
        g = np.random.default_rng(12)
        n = 420
        self.pt_phase = g.uniform(0, 1, n)                  # fração do caminho já percorrida
        self.pt_ang = g.uniform(0, 2 * math.pi, n)
        self.pt_period = g.uniform(7.0, 13.0, n)            # segundos para cair de fora até o centro
        self.pt_h = g.normal(0, 1, n)
        self.pt_size = g.uniform(0.08, 0.26, n)

    def camera_axes(self, r):
        """Direita e cima da câmera no mundo (linhas da matriz de visualização V = lookAt)."""
        return np.asarray(r.V[0, :3], float), np.asarray(r.V[1, :3], float)

    def draw_black_hole(self, r, eye):
        t = self.t
        c = self.bh_c
        # horizonte de eventos: preto, sem luz e sem névoa (absorve tudo)
        r.mesh(self.bh_sphere[0], self.bh_sphere[1], cg.T3(*c), (0, 0, 0), light=False, fogk=0.0, cull=False)
        # disco de acreção: camadas girando em velocidades diferentes (o gás de dentro gira mais rápido)
        for rad, speed, light, tex in ((240.0, 2.0, 0.9, self.disk_far_tex), (46.0, 9.0, 0.8, self.disk_tex),
                                       (22.0, 26.0, 0.65, self.disk_tex)):
            a = math.radians(t * speed)
            U = np.array([math.cos(a), 0.0, math.sin(a)]) * rad * 2
            V = np.array([-math.sin(a), 0.0, math.cos(a)]) * rad * 2
            r.decal(c - (U + V) / 2, U, V, tex, layer=1.0, light=light, glow=True)
        # anel de fótons + disco dobrado pela lente: billboard no centro, de frente para a câmera
        right, up = self.camera_axes(r)
        if getattr(r, 'gpu', False):
            s = 2 * self.bh_r / 0.245            # o anel do quadro (r = 0,245) cai na borda da esfera
            pulse = 1.0 + 0.06 * math.sin(t * 2.3)
            r.decal(c - (right + up) * s / 2, right * s, up * s, self.ring_tex, layer=1.0, light=1.1 * pulse, glow=True)
        else:                                     # o software só desenha decalques deitados: anel em linhas
            pts = [c + (right * math.cos(q) + up * math.sin(q)) * self.bh_r * 1.08 for q in np.linspace(0, 2 * math.pi, 33)]
            for p0, p1 in zip(pts, pts[1:]):
                r.line(p0, p1, (255, 220, 160), 3)
        # gás espiralando: r(t) cai de 55 m até o horizonte, ω ∝ r^-1,5
        k = (self.pt_phase + t / self.pt_period) % 1.0
        rad = self.bh_r * 1.3 + (55.0 - self.bh_r * 1.3) * (1 - k) ** 1.6
        ang = self.pt_ang + 40.0 * (rad / 10.0) ** -1.5 * (t / 8.0 + k)
        P = np.stack([c[0] + rad * np.cos(ang), c[1] + self.pt_h * 0.35 * (rad / 20.0), c[2] + rad * np.sin(ang)], axis=1)
        heat = np.clip(1 - (rad - self.bh_r) / 40.0, 0, 1)[:, None]
        cols = np.array((255, 110, 50)) * (1 - heat) + np.array((255, 245, 225)) * heat
        r.particles(P, cols, self.pt_size, fogk=0.3, glow=True)

    def draw_platform(self, r):
        """Plataforma espectral: um disco de luz (decalque aditivo) que gira devagar - não cobre nada, então o
        buraco negro aparece através dele - e as rochas flutuantes sob os altares."""
        t = self.t
        n = 2 * (PLAT_R + 1.0)
        a = math.radians(t * 3.0)
        U = np.array([math.cos(a), 0.0, math.sin(a)]) * n
        V = np.array([-math.sin(a), 0.0, math.cos(a)]) * n
        r.decal(LIMBO + np.array([0, 0.02, 0]) - (U + V) / 2, U, V, self.platform_tex, layer=1.0,
                light=0.85 + 0.12 * math.sin(t * 1.1), glow=True, depth_bias=0.03)
        (vt, ft, ct), (vu, fu, cu) = self.rock_parts
        for k in range(5):
            M = cg.T3(*altar_pos(k)) @ cg.Ry(72 * k + 15)
            r.mesh(vt, ft, M, (60, 54, 76), colors=ct)
            r.mesh(vu, fu, M, (60, 54, 76), colors=cu, light=False)
        (vt, ft, ct), (vu, fu, cu) = self.rock_center
        M = cg.T3(*(LIMBO + BOOK_POS)) @ cg.Ry(40)
        r.mesh(vt, ft, M, (60, 54, 76), colors=ct)
        r.mesh(vu, fu, M, (60, 54, 76), colors=cu, light=False)

    # ------------------------------------------------------------ física simples
    def constrain(self, p):
        q = p - LIMBO
        d = math.hypot(q[0], q[2])
        lim = PLAT_R - 1.5
        if d > lim:
            q[0] *= lim / d
            q[2] *= lim / d
        return LIMBO + q

    def collide(self, p):
        for k in range(5):
            a = altar_pos(k)
            if math.hypot(p[0] - a[0], p[2] - a[2]) < ALTAR_COLLIDE:
                return True
        if any(math.hypot(p[0] - x, p[2] - z) < r for x, z, r in self.solids):      # pilares e estátuas
            return True
        return math.hypot(p[0] - LIMBO[0] - BOOK_POS[0], p[2] - LIMBO[2] - BOOK_POS[2]) < 2.0

    def near_altar(self, pos):
        for k, g in enumerate(GODS):
            a = altar_pos(k)
            if math.hypot(pos[0] - a[0], pos[2] - a[2]) < ALTAR_COLLIDE + 2.6:
                return g['key']
        return None

    def near_book(self, pos):
        b = LIMBO + BOOK_POS
        return math.hypot(pos[0] - b[0], pos[2] - b[2]) < 5.2

    def spawn(self):
        return LIMBO + SPAWN_OFF

    # ------------------------------------------------------------ desenho
    def draw_sky(self, surf, view):
        sc = self.sc
        r = sc.r
        top, bot = (8, 5, 20), (40, 22, 62)
        r.fog_color = bot
        horizon = view.y + view.h / 2 - math.tan(math.radians(sc.pitch)) * (view.h / 2) / math.tan(math.radians(r.fov / 2))
        if sc.gpu:
            r.set_sky(top, bot, horizon, view.y, view.h, None)
            return
        for i in range(0, view.h, 4):
            y = view.y + i
            tt = max(0.0, min(1.0, 1 - (horizon - y) / (view.h * 0.9)))
            c = tuple(int(top[k] + (bot[k] - top[k]) * tt ** 1.4) for k in range(3))
            pygame.draw.rect(surf, c, (0, y, surf.get_width(), 4))

    def draw(self, r, eye):
        sc = self.sc
        t = self.t
        # estrelas (partículas na esfera de raio 300 em volta do olho)
        tw = 0.75 + 0.25 * np.sin(t * 2 + self.star_dir[:, 0] * 40)
        r.particles(eye + self.star_dir * 300, self.star_col * tw[:, None], self.star_size, fogk=0.0, glow=True)
        # ilha e rochas
        self.draw_black_hole(r, eye)
        self.draw_platform(r)
        for f in self.floaters:
            p = f['p'] + np.array([0, 1.2 * math.sin(t * 0.5 + f['ph']), 0])
            M = cg.T3(*p) @ cg.Ry(f['ry'] + t * f['w']) @ cg.S3(f['s'], f['s'], f['s'])
            if f['m'] is self.mountain:
                M = M @ cg.Rx(180) @ cg.S3(0.5, 0.5, 0.5)
            r.mesh(f['m'].verts, f['m'].faces, M, (90, 80, 110), colors=f['m'].cols)
        # pentagrama no chão
        n = 2 * (R_ALTAR / 0.72)                          # a textura põe os vértices a 0,36 n do centro
        U, V = np.array([n, 0, 0]), np.array([0, 0, n])
        o = LIMBO + np.array([0, 0.04, 0]) - (U + V) / 2
        glow = 0.55 + 0.15 * math.sin(t * 1.3) + (0.45 if self.book else 0.0)
        r.decal(o, U, V, self.penta_tex, layer=1.0, light=glow, glow=True, depth_bias=0.05)
        self.draw_altars(r)
        self.draw_center(r)
        tv, tf, tc = self.temple
        r.mesh(tv, tf, None, (130, 122, 136), colors=tc, static=True)
        if self.portal_back is not None:
            self.portal_back.draw(r, self.rocks)

    def fit(self, name, w, h, d):
        m = self.sc.sp[name]
        ext = m.verts.max(axis=0) - m.verts.min(axis=0)
        return m, cg.S3(w / ext[0], h / ext[1], d / ext[2])

    def draw_altars(self, r):
        sc = self.sc
        t = self.t
        dais = sc.sp['circulo']
        alt, Sa = self.fit('altar', 1.7, 1.0, 1.1)
        top = 1.125 * DAIS_S + 1.0
        for k, g in enumerate(GODS):
            p = altar_pos(k)
            face = math.degrees(math.atan2(-(p - LIMBO)[0], -(p - LIMBO)[2]))      # a frente olha para o centro
            done = g['key'] in sc.restored
            M0 = cg.T3(*p) @ cg.Ry(face)
            r.mesh(dais.verts, dais.faces, M0 @ cg.S3(DAIS_S, DAIS_S, DAIS_S), (120, 110, 130), colors=dais.cols)
            r.mesh(alt.verts, alt.faces, M0 @ cg.T3(0, 1.125 * DAIS_S, 0) @ Sa, (110, 104, 120), colors=alt.cols)
            # círculo mágico: apagado antes do livro, aceso depois, calmo quando o ritual termina
            light = 0.18 if not self.book else (0.7 if done else 0.75 + 0.35 * math.sin(t * 3 + k))
            ang = math.radians(t * (6 if done else 20) + 72 * k)
            ca, sa = math.cos(ang), math.sin(ang)
            d = 2 * 4.6
            U, V = np.array([ca * d, 0, sa * d]), np.array([-sa * d, 0, ca * d])
            r.decal(p + np.array([0, 0.06, 0]) - (U + V) / 2, U, V, self.circle_tex[g['key']][3 if self.book else 0],
                    layer=1.0, light=light, glow=True, depth_bias=0.08)
            # a arma flutua sobre o altar
            y = top + 0.5 + 0.15 * math.sin(t * 1.6 + k)
            spin = t * (60 if done else 25) + k * 50
            base = cg.T3(p[0], p[1] + y, p[2]) @ cg.Ry(spin)
            self.draw_weapon(r, g['key'], base)
            if done:
                r.line(p + np.array([0, top + 0.5, 0]), p + np.array([0, 60.0, 0]), g['col'], 4)
                r.sphere(p + np.array([0, y + 1.0, 0]), 0.5 + 0.08 * math.sin(t * 5), g['col'], layer=1.02)
            elif self.book:
                r.sphere(p + np.array([0, y + 1.0, 0]), 0.22 + 0.05 * math.sin(t * 4 + k), g['col'], layer=1.02)

    def draw_weapon(self, r, key, base):
        m = self.models
        if key == 'agua':                                 # Cajado da Centelha: a centelha na ponta
            mm = m['arma_origo']
            M = base @ cg.S3(2.0, 2.0, 2.0)
            r.mesh(mm.verts, mm.faces, M, (120, 80, 50), colors=mm.cols)
            tip = (M @ np.array([0, 1.02, 0, 1.0]))[:3]
            r.sphere(tip, 0.18 + 0.05 * math.sin(self.t * 9), (255, 245, 200), layer=1.02)
        elif key == 'lineia':
            mm = m['arma_lineia']
            r.mesh(mm.verts, mm.faces, base @ cg.S3(2.0, 2.0, 2.0), (200, 150, 60), colors=mm.cols)
        elif key == 'croma':                              # pincel e prisma lado a lado
            mm, pr = m['arma_croma'], m['arma_prisma']
            r.mesh(mm.verts, mm.faces, base @ cg.T3(-0.35, 0, 0) @ cg.Rz(-12) @ cg.S3(1.6, 1.6, 1.6), (90, 200, 230),
                   colors=mm.cols)
            hue = (self.t * 0.15) % 1.0                   # o prisma troca de cor (todas as cores da luz)
            import colorsys
            c = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(hue, 0.55, 1.0))
            r.mesh(pr.verts, pr.faces, base @ cg.T3(0.45, 0.25, 0) @ cg.S3(0.9, 0.9, 0.9), c)
        elif key == 'forma':                              # duas adagas curvas cruzadas
            mm = m['arma_bezia']
            for s in (-1, 1):
                r.mesh(mm.verts, mm.faces, base @ cg.Rz(22 * s) @ cg.S3(1.5 * s, 1.5, 1.5), (120, 120, 140),
                       colors=mm.cols, cull=False)
        else:
            mm = m['arma_lumen']
            r.mesh(mm.verts, mm.faces, base @ cg.S3(2.0, 2.0, 2.0), (230, 230, 230), colors=mm.cols)

    def draw_center(self, r):
        """O sexto altar: quebrado, inclinado, cercado de escombros; o livro flutua sobre ele."""
        sc = self.sc
        t = self.t
        p = LIMBO + BOOK_POS
        alt, Sa = self.fit('altar', 1.9, 1.0, 1.2)
        r.mesh(alt.verts, alt.faces, cg.T3(p[0], -0.25, p[2]) @ cg.Ry(20) @ cg.Rz(9) @ Sa, (80, 74, 84),
               colors=[(int(c[0] * 0.6), int(c[1] * 0.6), int(c[2] * 0.62)) for c in alt.cols])
        pil, Sp = self.fit('pilar', 0.7, 2.6, 0.7)
        for j, (a, tilt) in enumerate(((40, 82), (160, 76), (280, 88))):      # colunas caídas
            q = p + np.array([3.2 * math.cos(math.radians(a)), 0.3, 3.2 * math.sin(math.radians(a))])
            r.mesh(pil.verts, pil.faces, cg.T3(*q) @ cg.Ry(a + 90) @ cg.Rz(tilt) @ Sp, (90, 86, 96), colors=pil.cols)
        for q, s, ry in self.rubble:
            r.mesh(self.rocks.verts, self.rocks.faces, cg.T3(*q) @ cg.Ry(ry) @ cg.S3(s, s, s), (80, 76, 90),
                   colors=self.rocks.cols)
        bk = self.models['livro_geometras']
        y = 1.25 + 0.08 * math.sin(t * 1.8)
        M = cg.T3(p[0], y, p[2]) @ cg.Ry(180) @ cg.S3(1.5, 1.5, 1.5)
        r.mesh(bk.verts, bk.faces, M, (40, 90, 100), colors=bk.cols)
        # o pentagrama brilha nas páginas abertas (decal sobre o livro)
        s = 1.05
        U, V = np.array([-s, 0, 0]), np.array([0, 0, -s])
        o = np.array([p[0], y + 0.18 * 1.5 + 0.02, p[2]]) - (U + V) / 2
        k = 0.5 + 0.5 * math.sin(t * 2.5)
        r.decal(o, U, V, self.penta_tex, layer=1.0, light=(1.2 if not self.book else 0.6) * (0.6 + 0.4 * k), glow=True,
                depth_bias=0.02)
        if not self.book:
            r.sphere(p + np.array([0, y + 0.6, 0]), 0.3 + 0.12 * k, (255, 230, 160), layer=1.02)

    def update(self, dt):
        self.t += dt
        if self.portal_back is not None:
            self.portal_back.update(dt, self.sc.pfx['arc_violet'])
        if random.random() < 0.5:                         # poeira mágica subindo do pentagrama
            a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, R_ALTAR + 4)
            self.sc.pfx['arc_violet' if random.random() < 0.6 else 'arc_gold'].burst(
                1, LIMBO + np.array([rr * math.sin(a), 0.2, rr * math.cos(a)]), direction=(0, 1, 0), speed=(0.4, 1.4))
