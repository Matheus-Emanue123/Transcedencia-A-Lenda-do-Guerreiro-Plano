"""
fase9_limbo.py - O Limbo dos deuses antigos (fim da Fase IX).

Vorax foi selado, mas um deus antigo não pode morrer: cada um é a personificação da sua Arte, e matá-lo
apagaria a Arte do mundo. Vorax sabia disso: selou os outros quatro e tomou as Artes deles. Agora, com ele
também selado, as cinco Artes ficaram sem dono e Planícia entra em caos. Antes de cair, Origo escondeu as
armas dos deuses no Limbo. Lineu atravessa um portal até lá.

O Limbo é uma ilha flutuante num céu estrelado. No chão, o PENTAGRAMA do prólogo; em cada ponta, o altar de
um deus com a sua arma (na mesma ordem do prólogo: Ponto no topo e, em sentido horário, Reta, Cor, Curva e
Luz). No centro, um sexto altar, quebrado, com o livro "A Arte dos Geômetras". Cada altar abre um ritual
(fase9_rituais.py) como uma VISÃO do mundo real: a câmera atravessa o altar e o efeito acontece em Planícia.

Computação gráfica aqui:
  * a ilha é uma superfície de revolução (perfil girado em torno do eixo y);
  * o pentagrama é uma textura gerada em código (anel, estrela de 5 pontas = vértices do pentágono ligados
    de 2 em 2, e os cinco símbolos) aplicada no chão como decal aditivo;
  * as estrelas são partículas fixas numa esfera em volta do observador (não mudam com a translação da
    câmera: parecem infinitamente distantes);
  * as armas flutuam com a matriz T(altar) · T(0, h + a·sen(ωt), 0) · Ry(giro) · S, e as rochas orbitam a ilha.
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
        # ilha flutuante: superfície de revolução (perfil (raio, altura) girado em torno de y)
        prof = [(0.0, 0.0), (PLAT_R, 0.0), (PLAT_R + 0.6, -0.9), (PLAT_R * 0.92, -3.0), (PLAT_R * 0.7, -7.0),
                (PLAT_R * 0.45, -12.0), (PLAT_R * 0.2, -18.0), (0.0, -22.0)]
        self.island = sc.revolve(prof, 48)
        nf = len(self.island[1])
        self.island_cols = [(int(48 + rnd.uniform(-2, 2)), int(42 + rnd.uniform(-2, 2)), int(66 + rnd.uniform(-3, 3)))
                            for _ in range(nf)]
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
        r.mesh(self.island[0], self.island[1], cg.T3(*LIMBO), (50, 44, 70), colors=self.island_cols)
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
