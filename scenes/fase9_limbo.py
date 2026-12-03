"""
fase9_limbo.py - O Limbo dos deuses antigos (fim da Fase IX).

Vorax foi selado, mas um deus antigo não pode morrer: cada um é a personificação da sua Arte, e matá-lo
apagaria a Arte do mundo. Vorax sabia disso: selou os outros quatro e tomou as Artes deles. Agora, com ele
também selado, as cinco Artes ficaram sem dono e Planícia entra em caos. Antes de cair, Origo escondeu as
armas dos deuses no Limbo. Lineu atravessa um portal até lá.

O Limbo é uma ilha de rocha flutuando num céu estrelado, com um buraco negro lá no alto. No chão, o PENTAGRAMA do prólogo; em cada ponta, o altar de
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
  * em volta, as ruínas de um TEMPLO antigo: colunata com pilares inteiros e partidos; os pedaços que se
    soltaram flutuam sobre a ilha, balançando devagar, até a restauração os pôr de volta no lugar;
  * a ilha é uma superfície de revolução (topo plano de grama, borda de terra e um cone de rocha irregular
    por baixo, deformado por ruído);
  * o buraco negro fica no alto do céu: esfera preta, disco de acreção (textura gerada em código) num plano
    inclinado e anel de fótons em billboard; o gás espirala com ω ∝ r^-1,5;
  * a restauração de cada setor é uma cutscene SEM CORTES: a mesma câmera percorre uma curva de Hermite
    pelos quadros-chave (jogador -> estátua -> panorâmica das colunas -> jogador), com velocidade nula só nas
    pontas.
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
# colunas do templo (peças modeladas no Blender: design/blender/limbo_templo.blend), em metros
BASE_H, DRUM_H, N_DRUM, CAP_H = 0.7, 1.6, 4, 0.76
BEAM_Y = BASE_H + DRUM_H * N_DRUM + CAP_H + 0.475           # centro da viga sobre os capitéis
N_COL = 24
# estado de cada posição da colunata na RUÍNA: I inteira, Q quebrada ao meio, C caída, T toco, '-' vazia.
# A posição 12 (sul) é a entrada. Restaurado, o anel fica completo: 24 colunas e 24 vigas.
KINDS = 'I--C-II-C-QI-I-QC-II-Q-C'
# tempos da restauração (s, desde o fim do ritual): a arma levita; os pedaços da estátua se juntam, ela vira a
# íntegra e sobe do plinto; depois as colunas do setor se refazem peça por peça
SEQ_LEV, PIECE_DUR = 1.4, 2.3
SEQ_STONES = 5.2                            # a primeira peça do templo sai do lugar
STONES_END = 12.8                           # a última assenta (a câmera já voltou para o jogador em CINE_END)
# estátuas dos deuses (modeladas no Blender: design/blender/estatuas_deuses.blend), atrás de cada altar
EST_R, EST_S = 25.0, 1.3                    # raio no pentagrama e escala (o modelo está em metros, 4,3 m)
# EST_RISE = instante do baque no fim de estatua_erguer.wav (1,55 s): a estátua encosta no plinto junto com o som
EST_GATHER, EST_SWAP, EST_RISE = 1.5, 3.4, 1.55  # lascas se juntando -> troca pela íntegra -> subida do plinto
EST_CHIPS, CHIP_FLY = 14, 0.8               # lascas que voam até a estátua e quanto dura o voo de cada uma
CINE_KEYS = (0.0, 1.9, 3.1, 4.9, 6.7, 8.9, 11.0)  # quadros-chave da câmera da cutscene de restauração
CINE_END = CINE_KEYS[-1]
VEL_SOM = 343.0                             # m/s: a pedra a 30 m soa ~90 ms depois de bater, como na vida real
ATRASO_TELA = 0.03                          # a imagem chega à tela ~2 quadros depois do update (flip + compositor)
LONGE = 20.0                                # a partir daqui, a versão abafada (o ar come os agudos)
ISLE_R = PLAT_R + 3.0                       # borda da ilha (o jogador anda até PLAT_R - 1,5)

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


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def slam(x):
    """Chegada com IMPACTO: 1 - cos(πx/2) sai parada e chega na velocidade máxima (o contrário do smoothstep,
    que freia até parar). Usada em tudo que bate no lugar: assim o instante do contato é o do som."""
    x = max(0.0, min(1.0, x))
    return 1.0 - math.cos(x * math.pi / 2)


def sector_of(ang):
    """Setor (deus) de um ângulo da colunata, em graus: o altar mais próximo (altares a cada 72°)."""
    return int(round((ang % 360.0) / 72.0)) % 5


def pose(p, yaw=0.0, rx=0.0, rz=0.0, s=(1.0, 1.0, 1.0)):
    """Matriz de uma peça: M = T(p) · Ry(yaw) · Rx(rx) · Rz(rz) · S(s)."""
    return cg.T3(*p) @ cg.Ry(yaw) @ cg.Rx(rx) @ cg.Rz(rz) @ cg.S3(*s)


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
        self.build_island(random.Random(5))                   # a ilha de rocha (grama em cima, cone de pedra embaixo)
        self.build_base()                                     # o buraco negro, lá no alto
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
        self.seq = {}                             # deus -> instante em que a restauração começou
        self.cine = None                          # cutscene da restauração: {'k', 't0', 'keys', 'yaw', 'pitch'}
        self.fila_som = []                        # sons no mundo esperando o tempo de chegar ao ouvido
        self.build_temple(random.Random(19))
        self.build_statues()
        # altar de mármore (Blender): as gemas magenta ganham a cor de cada deus, apagadas até o ritual
        alt = MDL.load('limbo_altar')
        self.altar = alt
        self.altar_cols = {}
        for g in GODS:
            for lit in (False, True):
                k = 1.0 if lit else 0.42
                self.altar_cols[g['key'], lit] = [tuple(int(v * k) for v in g['col']) if c == (255, 0, 255) else c
                                                  for c in alt.cols]
        self.altar_dark = [(150, 60, 150) if c == (255, 0, 255) else tuple(int(v * 0.62) for v in c) for c in alt.cols]

    # ------------------------------------------------------------ o templo (mármore e ouro) e a restauração
    def build_temple(self, rnd):
        """TEMPLO ANTIGO em volta dos altares: um anel de 24 colunas de mármore (base, quatro tambores estriados e
        o capitel com aro dourado) ligadas por vigas. Na RUÍNA, parte das colunas está inteira, parte partida (o
        tambor de cima com o topo quebrado), parte caída (os tambores deitados no chão, em fila) e parte perdida
        no abismo, sob a plataforma espectral. Cada posição pertence ao setor do altar mais próximo.

        Cada PEÇA guarda duas poses, a da ruína e a do templo restaurado, como parâmetros (posição, giros e
        escala). Quando o ritual de um deus termina, as peças daquele setor saem da pose da ruína, sobem,
        voam num arco (Bézier quadrática) e assentam na pose final; os giros e a escala são interpolados
        junto. Peças paradas ficam numa malha estática por setor (uma chamada de desenho); só as que estão
        voando são desenhadas uma a uma."""
        sc = self.sc
        M = {n: MDL.load(n) for n in ('limbo_coluna_base', 'limbo_coluna_tambor', 'limbo_coluna_quebrado',
                                      'limbo_coluna_capitel', 'limbo_viga')}
        self.tm = M
        marble = lambda c, k=1.0: tuple(int(min(255, v * k)) for v in (0.35 * c[0] + 160, 0.35 * c[1] + 152, 0.35 * c[2] + 140))
        self.statue = sc.recolor(sc.sp['estatua'], marble)
        lasca_cols = [(int(214 * g), int(206 * g), int(192 * g)) for g in
                      np.random.default_rng(3).uniform(0.85, 1.05, len(self.rocks.faces))]
        self.lasca = (self.rocks.verts, self.rocks.faces, lasca_cols)
        self.pieces = []

        def add(model, sector, p1, yaw1=0.0, s1=(1, 1, 1), start=None, model0=None, order=0, flt=False):
            """start = (p0, yaw0, rx0, rz0, s0) na ruína, ou None se a peça já está no lugar. flt: a peça solta
            FLUTUA sobre a ilha (sobe e desce, gira devagar e balança) até a restauração a buscar."""
            f = None
            if flt:
                f = {'amp': rnd.uniform(0.2, 0.55), 'w': rnd.uniform(-12, 12), 'ph': rnd.uniform(0, 2 * math.pi),
                     'sway': rnd.uniform(4, 12), 'hz': rnd.uniform(0.45, 0.8)}
            self.pieces.append({'m': model, 'm0': model0 or model, 'sec': sector, 'end': (np.asarray(p1, float), yaw1, 0.0, 0.0, s1),
                                'start': None if start is None else (np.asarray(start[0], float),) + tuple(start[1:]),
                                'order': order, 'flt': f})

        def aloft(c, k):
            """Pose de uma peça que se soltou da coluna: no ar, bem acima da ilha, perto da sua coluna."""
            q = c + np.array([rnd.uniform(-3, 3), rnd.uniform(5.5, 10.5), rnd.uniform(-3, 3)])
            return (q, rnd.uniform(0, 360), rnd.uniform(-60, 60), rnd.uniform(-60, 60), (1, 1, 1))

        tops = []
        for k, kind in enumerate(KINDS):
            ang = 360.0 * k / N_COL
            a = math.radians(ang)
            c = LIMBO + np.array([TEMPLE_R * math.sin(a), 0.0, TEMPLE_R * math.cos(a)])
            sec = sector_of(ang)
            face = ang + rnd.uniform(-3, 3)
            ys = [BASE_H + DRUM_H * i for i in range(N_DRUM)]
            ycap = BASE_H + DRUM_H * N_DRUM
            # quantas peças de baixo continuam de pé (base = 1, cada tambor +1, capitel +1)
            stand = {'I': 6, 'Q': 3, 'C': 2, 'T': 2, '-': 0}[kind]
            side = rnd.choice((-1, 1))
            out = np.array([math.sin(a), 0.0, math.cos(a)])
            tang = np.array([math.cos(a), 0.0, -math.sin(a)]) * side
            fall = out * 0.83 + tang * 0.55                     # as colunas caídas tombam para fora do anel
            fall_yaw = math.degrees(math.atan2(fall[0], fall[2]))
            slots = [('limbo_coluna_base', 0.0)] + [('limbo_coluna_tambor', y) for y in ys] + [('limbo_coluna_capitel', ycap)]
            off = 1.4
            for j, (name, y) in enumerate(slots):
                p1 = c + np.array([0.0, y, 0.0])
                if j < stand:
                    broken = (j == stand - 1 and kind in 'QCT' and name == 'limbo_coluna_tambor')
                    if broken:     # o tambor partido fica no lugar e "cicatriza" quando a coluna se refaz
                        add(name, sec, p1, face, start=(p1, face, 0.0, 0.0, (1, 1, 1)), model0='limbo_coluna_quebrado', order=j)
                    else:
                        add(name, sec, p1, face)
                    continue
                if kind == 'C' or (kind == 'Q' and rnd.random() < 0.8):
                    # deitado no ar, acima da cabeça do jogador: em fila na direção da queda (C) ou espalhado (Q)
                    if kind == 'C':
                        q = c + fall * (off + 0.8)
                        off += 1.75
                        yaw0 = fall_yaw + rnd.uniform(-8, 8)
                    else:
                        q = c + out * rnd.uniform(1.8, 3.8) + tang * rnd.uniform(-2.5, 2.5)
                        yaw0 = rnd.uniform(0, 360)
                    h = rnd.uniform(3.0, 4.8) + 0.35 * j
                    add(name, sec, p1, face, start=(q + np.array([0, h, 0]), yaw0, 90.0 + rnd.uniform(-15, 15),
                                                    rnd.uniform(0, 40), (1, 1, 1)), order=j, flt=True)
                else:
                    add(name, sec, p1, face, start=aloft(c, k), order=j, flt=True)
            # lascas no chão em volta das colunas arruinadas: voam para dentro da coluna e somem nela
            if kind != 'I':
                for _ in range(rnd.randint(2, 4)):
                    q = c + np.array([rnd.uniform(-2.4, 2.4), rnd.uniform(2.6, 4.2), rnd.uniform(-2.4, 2.4)])
                    sz = rnd.uniform(0.25, 0.5)
                    add('lasca', sec, c + np.array([0, BASE_H + DRUM_H * rnd.uniform(0.5, 3.5), 0]), 0.0, (0.01, 0.01, 0.01),
                        start=(q, rnd.uniform(0, 360), 0.0, 0.0, (sz, sz, sz)), order=7, flt=True)
            tops.append((c, kind == 'I', sec, ang))
            self.solids_col = getattr(self, 'solids_col', []) + [(c[0], c[2], 1.25)]
        # vigas: entre todas as colunas vizinhas no templo restaurado; na ruína, só entre duas colunas inteiras
        for k in range(N_COL):
            (c0, i0, s0, a0), (c1, i1, _, a1) = tops[k], tops[(k + 1) % N_COL]
            mid, d = (c0 + c1) / 2, c1 - c0
            L = float(np.linalg.norm(d)) + 1.8
            yaw = math.degrees(math.atan2(d[0], d[2]))
            sec = sector_of(360.0 * (k + 0.5) / N_COL)
            p1 = mid + np.array([0.0, BEAM_Y, 0.0])
            if i0 and i1:
                add('limbo_viga', sec, p1, yaw, (1, 1, L))
            elif (i0 or i1) and rnd.random() < 0.6:            # solta: flutua baixa, ao lado do vão
                q = mid + np.array([0.0, rnd.uniform(3.4, 5.0), 0.0]) + np.array([math.sin(math.radians(a0)), 0, math.cos(math.radians(a0))]) * 2.2
                add('limbo_viga', sec, p1, yaw, (1, 1, L), start=(q, yaw + rnd.uniform(-20, 20), rnd.uniform(-6, 6), 8.0, (1, 1, L)),
                    order=8, flt=True)
            else:                                             # e lá no alto, girando
                q = mid + np.array([rnd.uniform(-2, 2), rnd.uniform(8.0, 12.5), rnd.uniform(-2, 2)])
                add('limbo_viga', sec, p1, yaw, (1, 1, L), start=(q, rnd.uniform(0, 360), rnd.uniform(-40, 40), rnd.uniform(-40, 40), (1, 1, L)),
                    order=8, flt=True)
        # estátuas: duas guardam a entrada; uma terceira, tombada, se levanta quando o seu setor é restaurado
        se = self.statue.verts.max(axis=0) - self.statue.verts.min(axis=0)
        self.statue_s = (2.4 / se[0], 4.2 / se[1], 2.4 / se[0])
        self.statues = []
        for side in (-1, 1):
            a = math.radians(180 + side * 24)
            q = LIMBO + np.array([(TEMPLE_R + 0.5) * math.sin(a), 0.0, (TEMPLE_R + 0.5) * math.cos(a)])
            self.statues.append((q, 180 + side * 24 + 180))
        a = math.radians(360.0 * 3 / N_COL + 6)
        q = LIMBO + np.array([(TEMPLE_R - 3.0) * math.sin(a), 0.0, (TEMPLE_R - 3.0) * math.cos(a)])
        add('estatua', sector_of(math.degrees(a)), q + np.array([0, 0.6, 0]), math.degrees(a) + 180, self.statue_s,
            start=(q + np.array([0, 1.0, 0]), 70.0, 0.0, 84.0, self.statue_s), order=9)
        self.solids_fixed = [(q[0], q[2], 1.6) for q, _ in self.statues] + list(self.isle_solids)
        # pedestais das estátuas da entrada (parte fixa)
        vs, fs, cs, off = [], [], [], 0
        def box(sx, sy, sz, Mx, col):
            nonlocal off
            v, f = cg.box(sx, sy, sz)
            vs.append(v @ Mx[:3, :3].T + Mx[:3, 3]); fs.extend(tuple(i + off for i in ff) for ff in f)
            cs.extend([col] * len(f)); off += len(v)
        for q, yaw in self.statues:
            box(2.6, 0.6, 2.6, cg.T3(q[0], 0.3, q[2]), (214, 206, 192))
            v = self.statue.verts @ (cg.Ry(yaw) @ cg.S3(*self.statue_s))[:3, :3].T + np.array([q[0], 0.6, q[2]])
            vs.append(v); fs.extend(tuple(i + off for i in ff) for ff in self.statue.faces); cs.extend(self.statue.cols); off += len(v)
        self.temple_fixed = (np.vstack(vs), fs, cs)
        sp = LIMBO + SPAWN_OFF
        for pc in self.pieces:
            if pc['flt'] is None:
                continue
            p0 = pc['start'][0]
            if math.hypot(p0[0] - sp[0], p0[2] - sp[2]) < 9.0:
                rad = np.array([p0[0] - LIMBO[0], 0.0, p0[2] - LIMBO[2]])
                rad /= max(1e-6, np.linalg.norm(rad))
                q = LIMBO + rad * (ISLE_R + rnd.uniform(3, 8)) + np.array([rnd.uniform(-4, 4), p0[1] - LIMBO[1] + 2.0, 0.0])
                pc['start'] = (q,) + tuple(pc['start'][1:])
        # ordem de voo dentro de cada setor: coluna por coluna, de baixo para cima; depois vigas, lascas e estátua
        for sec in range(5):
            mov = [pc for pc in self.pieces if pc['sec'] == sec and pc['start'] is not None]
            mov.sort(key=lambda pc: (pc['order'] >= 7, pc['order'], float(np.arctan2(pc['end'][0][0] - LIMBO[0], pc['end'][0][2] - LIMBO[2]))))
            gap = (STONES_END - PIECE_DUR - SEQ_STONES) / max(1, len(mov) - 1)    # o setor todo cabe na cutscene
            for i, pc in enumerate(mov):
                pc['delay'] = SEQ_STONES + i * gap
        self.sec_state = ['ruina'] * 5            # 'ruina', 'voando', 'pronto'
        self.sec_t0 = [None] * 5
        self.sec_mesh = [None] * 5
        for sec in range(5):
            self.rebuild_sector(sec)
        self.update_solids()

    def build_statues(self):
        """As ESTÁTUAS DOS CINCO DEUSES, atrás dos altares, de frente para o centro. Cada uma tem duas malhas
        (tools/bake_estatuas_blender.py): a ruína (membros partidos, rachaduras, pedaços caídos em volta do
        plinto) e a íntegra. Enquanto o setor está em ruína aparece a primeira; quando o ritual daquele deus
        termina, no meio da restauração do templo, um clarão troca a ruína pela estátua inteira, que sobe do
        plinto: M = T(base) · Ry(frente) · T(0, -h·(1-s), 0) · S(EST_S)."""
        self.est = []
        for k, g in enumerate(GODS):
            nome = g['god'].lower().replace('é', 'e').replace('ú', 'u')
            a = 2 * math.pi * k / 5
            p = LIMBO + np.array([EST_R * math.sin(a), 0.0, EST_R * math.cos(a)])
            face = math.degrees(math.atan2(-(p - LIMBO)[0], -(p - LIMBO)[2]))
            integra = self.nivelar(MDL.load(f'estatua_{nome}_integra'))
            self.est.append({'p': p, 'face': face, 'ruina': self.nivelar(MDL.load(f'estatua_{nome}_ruina')),
                             'integra': integra, 'chips': self.statue_chips(integra, p, face, k)})
        self.solids_fixed = list(self.solids_fixed) + [(e['p'][0], e['p'][2], 1.35 * EST_S) for e in self.est]
        self.update_solids()

    def statue_chips(self, m, p, face, k):
        """Lascas de mármore que, na restauração, saem do chão em volta do plinto e voam em espiral até a
        estátua, de baixo para cima (cada uma pousa num ponto da superfície da íntegra, sorteado por altura)."""
        rnd = random.Random(100 + k)
        M = cg.T3(*p) @ cg.Ry(face) @ cg.S3(EST_S, EST_S, EST_S)
        v = np.asarray(m.verts, float)
        ymin, ymax = float(v[:, 1].min()), float(v[:, 1].max())
        chips = []
        for i in range(EST_CHIPS):
            h = ymin + (ymax - ymin) * (0.06 + 0.88 * i / (EST_CHIPS - 1))
            cand = np.where(np.abs(v[:, 1] - h) < (ymax - ymin) * 0.05)[0]
            q = v[rnd.choice(list(cand))] if len(cand) else np.array([0.0, h, 0.0])
            end = (M @ np.array([q[0], q[1], q[2], 1.0]))[:3]
            a = rnd.uniform(0, 2 * math.pi)
            rr = rnd.uniform(3.2, 5.5)
            start = p + np.array([rr * math.sin(a), rnd.uniform(0.2, 0.6), rr * math.cos(a)])
            chips.append({'a': start, 'b': end, 'd': 1.0 * i / (EST_CHIPS - 1) + rnd.uniform(0, 0.03),
                          's': rnd.uniform(0.22, 0.38), 'ry': rnd.uniform(0, 360), 'spin': rnd.choice((-1, 1)) * rnd.uniform(200, 420)})
        return chips

    def nivelar(self, m):
        """A cor assada é o albedo puro, escuro (veios e oclusão das dobras): os níveis sobem até o mármore
        dominante (percentil 70 da luminância) ficar no tom do templo; as proporções entre as cores ficam."""
        L = np.asarray(m.cols, float).mean(axis=1)
        k = 222.0 / max(40.0, float(np.percentile(L, 70)))
        f = lambda c: tuple(int(min(255, v * k)) for v in c)
        return self.sc.recolor(m, f)

    def statue_state(self, k):
        """('ruina' | 'integra', subida 0..1) da estátua do setor k."""
        st = self.sec_state[k]
        if st == 'ruina':
            return 'ruina', 1.0
        if st == 'pronto':
            return 'integra', 1.0
        u = self.t - self.sec_t0[k] - EST_SWAP
        return ('ruina', 1.0) if u < 0 else ('integra', slam(u / EST_RISE))

    def chip_pose(self, c, st):
        """Posição da lasca no instante st (desde o início da restauração), ou None se ainda está no chão
        esperando: voo em espiral (Bézier cúbica com os controles girados em volta do eixo da estátua)."""
        u = (st - EST_GATHER - c['d']) / CHIP_FLY
        if u <= 0.0:
            return c['a'], 0.0
        if u >= 1.0:
            return c['b'], 1.0
        a, b = c['a'], c['b']
        ax = np.array([b[0], 0.0, b[2]])
        r0 = a - ax
        side = np.array([r0[2], 0.0, -r0[0]])
        c1 = a + np.array([0.0, 1.8, 0.0]) + side * 0.6
        c2 = b + (a - b) * 0.35 + np.array([0.0, 1.2, 0.0]) - side * 0.5
        s = slam(u)                                  # acelera até bater na estátua (o estalo toca em u = 1)
        p = (1 - s) ** 3 * a + 3 * s * (1 - s) ** 2 * c1 + 3 * s * s * (1 - s) * c2 + s ** 3 * b
        return p, u

    def draw_statues(self, r):
        sc = self.sc
        lv, lf, lc = self.lasca
        for k, e in enumerate(self.est):
            qual, s = self.statue_state(k)
            m = sc.full(e[qual])
            shake = np.zeros(3)
            st = None if self.sec_t0[k] is None or self.sec_state[k] != 'voando' else self.t - self.sec_t0[k]
            if st is not None and EST_GATHER < st < EST_SWAP + EST_RISE:      # a pedra treme enquanto se refaz
                amp = 0.035 if st < EST_SWAP else 0.02 * (1 - s)
                shake = np.array([math.sin(self.t * 47.0), 0.0, math.cos(self.t * 39.0)]) * amp
            M = cg.T3(*(e['p'] + shake)) @ cg.Ry(e['face']) @ cg.T3(0.0, -0.9 * (1.0 - s), 0.0) @ cg.S3(EST_S, EST_S, EST_S)
            r.mesh(m.verts, m.faces, M, (220, 214, 204), colors=m.cols, static=True)
            if st is not None and EST_GATHER - 0.6 < st < EST_SWAP:          # as lascas voando até ela
                for c in e['chips']:
                    p, u = self.chip_pose(c, st)
                    if u <= 0.0:                                              # erguendo-se do chão, tremendo
                        p = p + np.array([0.0, 0.25 * smooth(EST_GATHER - 0.6, EST_GATHER, st), 0.0])
                    sz = c['s'] * (1.0 - 0.5 * smooth(0.7, 1.0, u))
                    Mc = cg.T3(*p) @ cg.Ry(c['ry'] + c['spin'] * st * min(1.0, u * 4)) @ cg.Rx(37) @ cg.S3(sz, sz, sz)
                    r.mesh(lv, lf, Mc, (214, 206, 192), colors=lc)

    def piece_model(self, name):
        if name == 'lasca':
            return self.lasca
        if name == 'estatua':
            return self.statue.verts, self.statue.faces, self.statue.cols
        m = self.tm[name]
        return m.verts, m.faces, m.cols

    def start_at(self, pc):
        """Pose da peça na ruína AGORA: as soltas flutuam (sobe e desce em seno, giram em y e balançam)."""
        f = pc['flt']
        if f is None:
            return pc['start']
        p0, y0, rx0, rz0, s0 = pc['start']
        t = self.t
        return (p0 + np.array([0.0, f['amp'] * math.sin(t * f['hz'] + f['ph']), 0.0]), y0 + f['w'] * t,
                rx0 + f['sway'] * math.sin(t * 0.5 + f['ph']), rz0 + f['sway'] * 0.6 * math.cos(t * 0.43 + f['ph']), s0)

    def piece_pose(self, pc, u):
        """Pose da peça no instante u (0 = ruína, 1 = restaurada): sobe, voa num arco de Bézier quadrática e
        assenta. p(s) = (1-s)²·q0 + 2(1-s)s·c + s²·p1, com q0 = ruína erguida e c acima do meio do caminho."""
        p0, y0, rx0, rz0, s0 = self.start_at(pc)
        p1, y1, rx1, rz1, s1 = pc['end']
        lift = smooth(0.0, 0.25, u)
        s = slam((u - 0.2) / 0.8)                    # sobe devagar e desce acelerando: bate no lugar com o som
        q0 = p0 + np.array([0.0, 1.4 * lift, 0.0])
        dist = float(np.linalg.norm(p1 - p0))
        ctrl = (q0 + p1) / 2 + np.array([0.0, 3.0 + 0.25 * dist, 0.0])
        p = (1 - s) ** 2 * q0 + 2 * (1 - s) * s * ctrl + s * s * p1
        dy = (y1 - y0 + 180.0) % 360.0 - 180.0                   # o giro mais curto
        wob = math.sin(u * math.pi) * 25.0                        # balanço enquanto voa
        sc = tuple(a + (b - a) * s for a, b in zip(s0, s1))
        return p, y0 + dy * s, rx0 + (rx1 - rx0) * s + wob * 0.4, rz0 + (rz1 - rz0) * s + wob * 0.3, sc

    def rebuild_sector(self, sec):
        """Malha estática do setor com as peças paradas: na ruína (pose de início) ou restauradas (pose final).
        Durante o voo, ficam nela só as peças que nunca saem do lugar."""
        st = self.sec_state[sec]
        vs, fs, cs, off = [], [], [], 0
        for pc in self.pieces:
            if pc['sec'] != sec:
                continue
            if pc['start'] is None:
                Mx, name = pose(*pc['end']), pc['m']
            elif st == 'ruina':
                if pc['flt'] is not None:                 # flutuando: desenhada a cada quadro (draw_temple)
                    continue
                Mx, name = pose(*pc['start']), pc['m0']
            elif st == 'pronto':
                if pc['m'] == 'lasca':
                    continue
                Mx, name = pose(*pc['end']), pc['m']
            else:
                continue
            v, f, c = self.piece_model(name)
            vs.append(np.asarray(v) @ Mx[:3, :3].T + Mx[:3, 3])
            fs.extend(tuple(i + off for i in ff) for ff in f)
            cs.extend(c)
            off += len(v)
        self.sec_mesh[sec] = (np.vstack(vs), fs, cs) if vs else None

    def update_solids(self):
        """Colisão: as colunas e estátuas sempre; peças deitadas no chão só enquanto o setor está em ruína."""
        sol = list(self.solids_col) + list(self.solids_fixed)
        for pc in self.pieces:
            if pc['start'] is not None and self.sec_state[pc['sec']] == 'ruina' and pc['m'] != 'lasca':
                p0 = pc['start'][0]
                if -0.5 < p0[1] < 2.0 and pc['start'][2] != 0.0:
                    sol.append((p0[0], p0[2], 1.0))
        self.solids = sol

    # ------------------------------------------------------------ a sequência de restauração
    def start_restore(self, key):
        """1) a arma levita e lança um feixe de luz ao céu; 2) as pedras do setor sobem e refazem a ruína."""
        k = [g['key'] for g in GODS].index(key)
        self.seq[key] = self.t
        self.sec_state[k] = 'voando'
        self.sec_t0[k] = self.t
        self.rebuild_sector(k)
        self.update_solids()
        self.start_cine(k)
        audio.sfx('sp_charge_1', 0.8)

    def seq_time(self, key):
        t0 = self.seq.get(key)
        return None if t0 is None else self.t - t0

    def levitation(self, key):
        """0 -> 1: quanto a arma já subiu (fica no alto depois do ritual)."""
        if key not in self.sc.restored:
            return 0.0
        st = self.seq_time(key)
        return 1.0 if st is None else smooth(0.0, SEQ_LEV, st)

    def update_restore(self, dt):
        sc = self.sc
        if sc.ritual is None:
            for g in GODS:
                if g['key'] in sc.restored and g['key'] not in self.seq:
                    self.start_restore(g['key'])
        for k in range(5):
            if self.sec_state[k] != 'voando':
                continue
            key = GODS[k]['key']
            st = self.t - self.sec_t0[k]
            prev = st - dt
            if prev < SEQ_LEV * 0.55 <= st:
                audio.sfx('sp_beam_1', 0.9)
            if prev < SEQ_STONES - 0.2 <= st:
                audio.sfx('stones', 0.7)
            e = self.est[k]
            if prev < EST_GATHER - 0.6 <= st:              # as lascas se soltam do chão em volta do plinto
                self.som('estatua_moer', 1.0, e['p'] + np.array([0.0, 1.0, 0.0]), longe=False)
                sc.pfx['arc_gold'].burst(12, e['p'] + np.array([0.0, 0.3, 0.0]), speed=(0.6, 1.8))
            for c in e['chips']:                           # cada lasca que chega estala na pedra
                if (prev - EST_GATHER - c['d']) / CHIP_FLY < 1.0 <= (st - EST_GATHER - c['d']) / CHIP_FLY:
                    sc.pfx['arc_gold'].burst(2, c['b'], speed=(0.4, 1.4))
                    self.som('estatua_encaixe', 1.0, c['b'])
            if prev < EST_SWAP <= st:                      # a estátua do deus se refaz num clarão
                for h in (0.8, 2.2, 3.6, 5.0):
                    q = e['p'] + np.array([0.0, h, 0.0])
                    sc.pfx['arc_gold'].burst(3, q, speed=(1.0, 3.5))
                    sc.pfx['arc_violet'].burst(2, q, speed=(0.8, 2.5))
                audio.sfx('magic_chime', 0.7)
                self.som('estatua_erguer', 1.0, e['p'] + np.array([0.0, 1.0, 0.0]), longe=False)   # baque em 1,55 s
            if prev < EST_SWAP + EST_RISE <= st:           # assentou no plinto: baque e o mármore ressoa
                sc.pfx['arc_gold'].burst(16, e['p'] + np.array([0.0, 3.0, 0.0]), speed=(0.8, 2.4))
                sc.pfx['arc_violet'].burst(12, e['p'] + np.array([0.0, 0.4, 0.0]), speed=(1.0, 2.6))
                self.som('estatua_ressoa', 1.0, e['p'] + np.array([0.0, 3.0, 0.0]), longe=False)
            last = 0.0
            for pc in self.pieces:
                if pc['sec'] != k or pc['start'] is None:
                    continue
                d0 = pc['delay']
                last = max(last, d0 + PIECE_DUR)
                u = (st - d0) / PIECE_DUR
                if 0.0 < u < 1.0 and random.random() < 0.35:     # rastro de poeira mágica
                    p, *_ = self.piece_pose(pc, u)
                    sc.pfx['arc_gold' if random.random() < 0.5 else 'arc_violet'].burst(1, p, speed=(0.2, 0.8))
                if (st - dt - d0) / PIECE_DUR < 1.0 <= u:          # assentou
                    p1 = pc['end'][0]
                    if pc['m'] == 'lasca':
                        sc.pfx['arc_gold'].burst(6, p1, speed=(0.5, 1.5))
                    else:
                        if p1[1] - LIMBO[1] < 1.0:                 # poeira só no chão; no alto, faíscas
                            sc.pfx['dust'].burst(6, p1, speed=(0.6, 1.6))
                        sc.pfx['arc_gold'].burst(14, p1, speed=(1.0, 3.0))
                        self.som('pedra_assenta', 1.0, p1)
                if pc['m0'] != pc['m'] and (st - dt - d0) / PIECE_DUR < 0.5 <= u:   # o tambor partido cicatriza
                    sc.pfx['magic'].burst(30, pc['end'][0] + np.array([0, 1.0, 0]))
            if st > last + 0.3:
                self.sec_state[k] = 'pronto'
                self.rebuild_sector(k)
                self.update_solids()
                audio.sfx('magic_chime', 0.9)

    # ------------------------------------------------------------ a cutscene da restauração (sem cortes)
    def start_cine(self, k):
        """Monta os quadros-chave (tempo, olho, alvo) da câmera: parte da visão do jogador, vai até a estátua do
        deus (de perto, enquanto as lascas se juntam e ela sobe), sobe para uma panorâmica que varre o trecho
        do templo cujas colunas se refazem e volta para o olho do jogador, agora olhando para essas colunas."""
        sc = self.sc
        E0 = np.array(sc.pos, float)
        L0 = E0 + sc.forward() * 10.0
        a = altar_pos(k) - LIMBO
        a[1] = 0.0
        u = a / np.linalg.norm(a)
        side = np.array([u[2], 0.0, -u[0]])
        e = self.est[k]['p']
        up = lambda h: np.array([0.0, h, 0.0])
        cols = LIMBO + u * TEMPLE_R
        d = cols + up(3.2) - E0
        yaw = math.degrees(math.atan2(d[0], d[2]))
        pitch = max(-30.0, min(40.0, math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))))
        yr, pr = math.radians(yaw), math.radians(pitch)
        Lf = E0 + np.array([math.sin(yr) * math.cos(pr), math.sin(pr), math.cos(yr) * math.cos(pr)]) * 10.0
        orb = lambda ang, rr, h: e + (-u * math.cos(math.radians(ang)) + side * math.sin(math.radians(ang))) * rr + up(h)
        near = orb(58, 6.4, 2.3)                             # de lado: o altar e a arma não ficam na frente
        T = CINE_KEYS
        keys = [(T[0], E0, L0),
                (T[1], E0 + (near - E0) * 0.55 + up(1.0), altar_pos(k) + up(3.4)),     # a arma subindo
                (T[2], near, e + up(2.7)),                                              # as lascas se juntam
                (T[3], orb(38, 9.5, 6.2), e + up(3.0)),                                 # sobe e se afasta: ela sobe
                (T[4], LIMBO + u * 9.0 + side * 12.0 + up(12.5), cols + side * 10.0 + up(3.0)),   # panorâmica
                (T[5], LIMBO + u * 9.0 - side * 12.0 + up(11.0), cols - side * 10.0 + up(3.0)),
                (T[6], E0, Lf)]                                                         # de volta ao jogador
        self.cine = {'k': k, 't0': self.t, 'keys': keys, 'yaw': yaw, 'pitch': pitch}

    def cine_time(self):
        return None if self.cine is None else self.t - self.cine['t0']

    def cine_done(self):
        return self.cine is not None and self.cine_time() >= CINE_END

    def cine_camera(self):
        """(olho, alvo) da cutscene agora: spline cúbica de Hermite pelos quadros-chave, com tangentes de
        Catmull-Rom escaladas pelo tempo (m_i = (p_i+1 - p_i-1) / (t_i+1 - t_i-1)) e nulas nas pontas: a
        câmera sai e chega parada, e no meio nunca para nem salta."""
        if self.cine is None:
            return None
        t = min(self.cine_time(), CINE_END)
        keys = self.cine['keys']
        T = [kk[0] for kk in keys]
        i = max(j for j in range(len(T) - 1) if T[j] <= t)
        h = T[i + 1] - T[i]
        s = (t - T[i]) / h
        h00, h10 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
        h01, h11 = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        out = []
        for comp in (1, 2):
            def tang(j):
                if j == 0 or j == len(T) - 1:
                    return np.zeros(3)
                return (keys[j + 1][comp] - keys[j - 1][comp]) / (T[j + 1] - T[j - 1])
            out.append(h00 * keys[i][comp] + h10 * h * tang(i) + h01 * keys[i + 1][comp] + h11 * h * tang(i + 1))
        return out[0], out[1]

    def letterbox(self):
        """0..1: faixas de cinema durante a cutscene (entram e saem suaves, sem corte)."""
        t = self.cine_time()
        if t is None:
            return 0.0
        return smooth(0.0, 0.7, t) * (1.0 - smooth(CINE_END - 0.8, CINE_END, t))

    def draw_temple(self, r):
        tv, tf, tc = self.temple_fixed
        r.mesh(tv, tf, None, (200, 194, 184), colors=tc, static=True)
        for sec in range(5):
            m = self.sec_mesh[sec]
            if m is not None:
                r.mesh(m[0], m[1], None, (214, 206, 192), colors=m[2], static=True)
            if self.sec_state[sec] == 'ruina':
                for pc in self.pieces:                    # os pedaços soltos flutuando sobre a ilha
                    if pc['sec'] == sec and pc['flt'] is not None:
                        v, f, c = self.piece_model(pc['m0'])
                        r.mesh(v, f, pose(*self.start_at(pc)), (214, 206, 192), colors=c)
                continue
            if self.sec_state[sec] != 'voando':
                continue
            st = self.t - self.sec_t0[sec]
            for pc in self.pieces:
                if pc['sec'] != sec or pc['start'] is None:
                    continue
                u = (st - pc['delay']) / PIECE_DUR
                if u >= 1.0:
                    if pc['m'] == 'lasca':
                        continue
                    Mx, name = pose(*pc['end']), pc['m']
                elif u <= 0.0:
                    Mx, name = pose(*self.start_at(pc)), pc['m0']
                else:
                    Mx = pose(*self.piece_pose(pc, u))
                    name = pc['m0'] if (pc['m0'] != pc['m'] and u < 0.5) else pc['m']
                v, f, c = self.piece_model(name)
                r.mesh(v, f, Mx, (214, 206, 192), colors=c)

    # ------------------------------------------------------------ base: o buraco negro
    def build_base(self):
        """O buraco negro sob a plataforma: esfera preta (horizonte de eventos: nada sai, nem luz), DISCO DE
        ACREÇÃO (anel de gás quente girando, textura gerada em código: branco por dentro, laranja e vinho por
        fora, com estrias em espiral) e o ANEL DE FÓTONS + a imagem do disco "dobrada" por cima e por baixo da
        esfera (lente gravitacional: a luz de trás do buraco é curvada até nós). O anel é um decalque sempre de
        frente para a câmera (billboard). Partículas de gás espiralam até ele com ω ∝ r^-1,5 (Kepler)."""
        sc = self.sc
        self.bh_c = LIMBO + np.array([0.0, 58.0, 78.0])     # lá no alto, à frente de quem chega pelo portal
        self.bh_r = 6.5
        # plano do disco: quase de frente para a ilha, inclinado um pouco de lado (base e1, e2 do plano; n normal)
        d = cg.normalize(self.bh_c - LIMBO)
        n = cg.normalize(d + np.array([0.45, 0.0, 0.0]))
        e1 = cg.normalize(np.cross(n, np.array([1.0, 0.0, 0.0])))
        self.bh_n, self.bh_e1, self.bh_e2 = n, e1, np.cross(n, e1)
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
        e1, e2 = self.bh_e1, self.bh_e2
        for rad, speed, light, tex in ((120.0, 2.0, 0.55, self.disk_far_tex), (46.0, 9.0, 0.8, self.disk_tex),
                                       (22.0, 26.0, 0.65, self.disk_tex)):
            a = math.radians(t * speed)
            U = (e1 * math.cos(a) + e2 * math.sin(a)) * rad * 2
            V = (-e1 * math.sin(a) + e2 * math.cos(a)) * rad * 2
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
        P = (c + np.outer(rad * np.cos(ang), e1) + np.outer(rad * np.sin(ang), e2)
             + np.outer(self.pt_h * 0.35 * (rad / 20.0), self.bh_n))
        heat = np.clip(1 - (rad - self.bh_r) / 40.0, 0, 1)[:, None]
        cols = np.array((255, 110, 50)) * (1 - heat) + np.array((255, 245, 225)) * heat
        r.particles(P, cols, self.pt_size, fogk=0.3, glow=True)

    def build_island(self, rnd):
        """A ILHA: superfície de revolução - topo plano de grama (anéis a cada 3 m, para a cor variar), borda
        de terra arredondada e um cone de rocha que afina até uma ponta lá embaixo. Os vértices de baixo são
        deformados por um ruído de senos (função só da posição: os vértices repetidos na emenda do giro andam
        igual e a malha não abre). Em volta da colunata, árvores escuras."""
        R = ISLE_R
        prof = [(0.0, 0.0)] + [(float(x), 0.0) for x in range(3, int(R), 3)] + [
            (R, 0.0), (R + 0.9, -0.6), (R + 0.5, -2.2), (R - 1.0, -4.8), (R - 4.0, -9.0), (R - 8.5, -14.0),
            (R - 13.5, -19.5), (R - 19.0, -25.0), (R - 24.5, -30.5), (R - 29.5, -36.0), (R - 33.5, -40.5), (0.0, -46.0)]
        v, f = self.sc.revolve(prof, 44)
        v = np.asarray(v, float).copy()
        f = [tuple(reversed(face)) for face in f]        # o perfil começa no topo: desvira as faces (como as rochas)

        def ruido(P, k):
            g = np.random.default_rng(k)
            out = np.zeros(len(P))
            for amp, fr in ((1.0, 0.07), (0.5, 0.16), (0.25, 0.37)):
                d = g.normal(0, 1, 3)
                d /= np.linalg.norm(d)
                out += amp * np.sin(P @ d * fr * 2 * math.pi + g.uniform(0, 6.3))
            return out / 1.75

        y = v[:, 1]
        under = np.clip((-y - 0.5) / 3.0, 0, 1)          # 0 no topo e na borda, 1 da borda para baixo
        kr = 1.0 + 0.17 * ruido(v, 1) * under
        v[:, 0] *= kr
        v[:, 2] *= kr
        v[:, 1] += 2.2 * ruido(v, 2) * under * np.clip(-y / 12.0, 0, 1)
        cols = []
        grama, seca, terra = np.array((74, 92, 50.0)), np.array((112, 108, 66.0)), np.array((92, 72, 54.0))
        rocha, musgo = np.array((96, 88, 100.0)), np.array((70, 88, 56.0))
        cen = np.array([v[list(face)].mean(axis=0) for face in f])
        n1, n2 = ruido(cen, 3), ruido(cen * 2.3, 4)
        for i, face in enumerate(f):
            yy = cen[i, 1]
            if yy > -0.05:                                # topo: grama com manchas secas
                c = grama + (seca - grama) * float(np.clip(0.45 + 0.55 * n1[i], 0, 1)) * 0.7
                c *= 0.9 + 0.12 * n2[i]
            elif yy > -2.6:                               # borda: terra, com a grama descendo um pouco
                c = terra * (0.95 + 0.1 * n2[i]) if n1[i] < 0.35 else grama * 0.8
            else:                                         # rocha em camadas, mais escura para a ponta
                c = rocha * (0.82 + 0.16 * math.sin(yy * 1.35 + 2.0 * n1[i]))
                c *= 1.0 - 0.45 * float(np.clip(-yy / 46.0, 0, 1))
                if yy > -9.0 and n2[i] > 0.3:
                    c = c * 0.5 + musgo * 0.5
            cols.append(tuple(int(x) for x in np.clip(c, 0, 255)))
        vs, fs, cs, off = [v + LIMBO], list(f), cols, len(v)
        # árvores escuras entre a colunata e a borda (fora da entrada, ao sul)
        self.isle_solids = []
        oak = MDL.load('oak')
        dark = [tuple(int(x * 0.62) for x in c) for c in oak.cols]
        for ang in (18, 52, 95, 128, 236, 268, 304, 338):
            a = math.radians(ang + rnd.uniform(-6, 6))
            rr = rnd.uniform(31.5, 35.0)
            q = LIMBO + np.array([rr * math.sin(a), -0.2, rr * math.cos(a)])
            sz = rnd.uniform(6.5, 9.0)
            Mt = cg.T3(*q) @ cg.Ry(rnd.uniform(0, 360)) @ cg.S3(sz * rnd.uniform(0.85, 1.1), sz, sz * rnd.uniform(0.85, 1.1))
            vs.append(oak.verts @ Mt[:3, :3].T + Mt[:3, 3])
            fs.extend(tuple(i + off for i in ff) for ff in oak.faces)
            cs.extend(dark)
            off += len(oak.verts)
            self.isle_solids.append((q[0], q[2], 0.9))
        self.island = (np.vstack(vs), fs, cs)

    def draw_island(self, r):
        v, f, c = self.island
        r.mesh(v, f, None, (80, 92, 56), colors=c, static=True)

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
        self.draw_island(r)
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
        self.draw_temple(r)
        self.draw_statues(r)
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
            r.mesh(self.altar.verts, self.altar.faces, M0 @ cg.T3(0, 1.125 * DAIS_S, 0) @ cg.S3(0.87, 0.87, 0.87),
                   (220, 214, 204), colors=self.altar_cols[g['key'], done])
            # círculo mágico: apagado antes do livro, aceso depois, calmo quando o ritual termina
            light = 0.18 if not self.book else (0.7 if done else 0.75 + 0.35 * math.sin(t * 3 + k))
            ang = math.radians(t * (6 if done else 20) + 72 * k)
            ca, sa = math.cos(ang), math.sin(ang)
            d = 2 * 4.6
            U, V = np.array([ca * d, 0, sa * d]), np.array([-sa * d, 0, ca * d])
            r.decal(p + np.array([0, 0.06, 0]) - (U + V) / 2, U, V, self.circle_tex[g['key']][3 if self.book else 0],
                    layer=1.0, light=light, glow=True, depth_bias=0.08)
            # a arma flutua sobre o altar; depois do ritual, levita mais alto e gira mais rápido
            lev = self.levitation(g['key'])
            y = top + 0.5 + 0.15 * math.sin(t * 1.6 + k) + 1.3 * lev
            spin = t * (25 + 35 * lev) + k * 50
            base = cg.T3(p[0], p[1] + y, p[2]) @ cg.Ry(spin)
            self.draw_weapon(r, g['key'], base)
            if done:
                st = self.seq_time(g['key'])
                grow = 1.0 if st is None else smooth(SEQ_LEV * 0.55, SEQ_LEV * 1.25, st)
                if grow > 0:                              # feixe de luz subindo da arma até o céu
                    y0 = y + 1.0
                    y1 = y0 + 70.0 * grow
                    r.line(p + np.array([0, y0, 0]), p + np.array([0, y1, 0]), g['col'], 9)
                    r.line(p + np.array([0, y0, 0]), p + np.array([0, y1, 0]), (255, 255, 245), 3)
                r.sphere(p + np.array([0, y + 1.0, 0]), (0.5 + 0.08 * math.sin(t * 5)) * max(lev, 0.3), g['col'], layer=1.02)
            elif self.book:
                r.sphere(p + np.array([0, y + 1.0, 0]), 0.22 + 0.05 * math.sin(t * 4 + k), g['col'], layer=1.02)

    def draw_weapon(self, r, key, base):
        m = self.models
        # modelos feitos no Blender (tools/bake_armas_blender.py), com altura 1 e base em y = 0
        if key == 'agua':                                 # Cetro da Centelha: o ponto entre as garras, com aura
            mm = m['arma_origo']
            M = base @ cg.S3(2.0, 2.0, 2.0)
            r.mesh(mm.verts, mm.faces, M, (185, 140, 90), colors=mm.cols)
            tip = (M @ np.array([0, 0.929, 0, 1.0]))[:3]  # altura do ponto da centelha no modelo
            r.sphere(tip, 0.13 + 0.03 * math.sin(self.t * 9), (255, 240, 190), layer=1.02)
        elif key == 'lineia':
            mm = m['arma_lineia']
            r.mesh(mm.verts, mm.faces, base @ cg.S3(2.0, 2.0, 2.0), (120, 170, 230), colors=mm.cols)
        elif key == 'croma':                              # pincel de pé e, acima dele, o prisma abrindo a luz
            mm, pr = m['arma_croma'], m['arma_prisma']
            H = 1.8                                       # altura do pincel
            r.mesh(mm.verts, mm.faces, base @ cg.S3(H, H, H), (160, 100, 60), colors=mm.cols)
            hue = (self.t * 0.15) % 1.0                   # o prisma cintila em todas as cores da luz
            import colorsys
            c = tuple(int(255 * v) for v in colorsys.hsv_to_rgb(hue, 0.22, 1.0))
            s = H * 0.415 / 2.85                          # mesma proporção prisma/pincel da cena no Blender
            r.mesh(pr.verts, pr.faces, base @ cg.T3(0.16, 1.99, 0) @ cg.S3(s, s, s), c)
            ctr = (base @ np.array([0.16, 2.12, 0, 1.0]))[:3]
            raio = (base @ np.array([0.86, 2.55, 0, 1.0]))[:3]
            r.line(raio, ctr, (255, 253, 245), 3)         # feixe branco entrando
            for i, cor in enumerate(((232, 71, 63), (243, 154, 43), (242, 211, 59), (95, 191, 90), (63, 143, 216),
                                     (138, 85, 201))):    # e o espectro saindo em leque
                a = math.radians(150 + 6 * i)
                fim = (base @ np.array([0.16 + 1.0 * math.cos(a), 2.12 + 1.0 * math.sin(a), 0, 1.0]))[:3]
                r.line(ctr, fim, cor, 3)
        elif key == 'forma':                              # Adaga Dupla Curva: as duas lâminas em S numa peça só
            mm = m['arma_bezia']
            r.mesh(mm.verts, mm.faces, base @ cg.S3(2.0, 2.0, 2.0), (170, 140, 230), colors=mm.cols, cull=False)
        else:
            mm = m['arma_lumen']
            r.mesh(mm.verts, mm.faces, base @ cg.S3(2.0, 2.0, 2.0), (230, 230, 230), colors=mm.cols)

    def draw_center(self, r):
        """O sexto altar: quebrado, inclinado, cercado de escombros; o livro flutua sobre ele."""
        sc = self.sc
        t = self.t
        p = LIMBO + BOOK_POS
        r.mesh(self.altar.verts, self.altar.faces, cg.T3(p[0], -0.25, p[2]) @ cg.Ry(20) @ cg.Rz(9) @ cg.S3(0.97, 0.97, 0.97),
               (150, 144, 136), colors=self.altar_dark)
        dr = self.tm['limbo_coluna_quebrado']
        for j, (a, tilt) in enumerate(((40, 82), (160, 76), (280, 88))):      # tambores caídos em volta
            q = p + np.array([3.2 * math.cos(math.radians(a)), 0.55, 3.2 * math.sin(math.radians(a))])
            r.mesh(dr.verts, dr.faces, cg.T3(*q) @ cg.Ry(a + 90) @ cg.Rz(tilt) @ cg.T3(0, -0.8, 0), (180, 172, 160),
                   colors=[tuple(int(v * 0.8) for v in c) for c in dr.cols])
        lv, lf, lc = self.lasca
        for q, s, ry in self.rubble:
            r.mesh(lv, lf, cg.T3(*q) @ cg.Ry(ry) @ cg.S3(s, s, s), (180, 172, 160), colors=lc)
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

    # ------------------------------------------------------------ som no espaço
    def ouvinte(self):
        """Olho e direção de quem está ouvindo: a câmera da cutscene ou o jogador."""
        cam = self.cine_camera()
        if cam is not None:
            eye, look = cam
            return eye, cg.normalize(look - eye)
        return np.array(self.sc.pos, float), np.asarray(self.sc.forward(), float)

    def som(self, nome, vol, pos, longe=True):
        """Som que nasce num ponto do mundo: toca depois de distância / velocidade do som (+ o atraso da tela),
        com volume pela distância, panorama pela posição em relação à câmera e, de longe, a versão abafada."""
        eye, _ = self.ouvinte()
        d = float(np.linalg.norm(np.asarray(pos, float) - eye))
        self.fila_som.append((self.t + ATRASO_TELA + d / VEL_SOM, nome, vol, np.asarray(pos, float), longe))

    def tocar_fila(self):
        if not self.fila_som:
            return
        eye, fwd = self.ouvinte()
        right = cg.normalize(np.cross(fwd, np.array([0.0, 1.0, 0.0])))
        resto = []
        for item in self.fila_som:
            t, nome, vol, pos, longe = item
            if self.t < t:
                resto.append(item)
                continue
            v = pos - eye
            d = float(np.linalg.norm(v)) + 1e-6
            v /= d
            ganho = max(0.2, min(1.0, 1.6 / (1.0 + d / 10.0)))          # cai com a distância
            if float(v @ fwd) < 0.0:
                ganho *= 0.7                                             # atrás da câmera: mais fraco
            if longe and d > LONGE:
                nome += '_longe'
            audio.get().play_pan(nome, vol * ganho, float(v @ right) * 0.85)
        self.fila_som = resto

    def update(self, dt):
        self.t += dt
        self.update_restore(dt)
        self.tocar_fila()
        if self.portal_back is not None:
            self.portal_back.update(dt, self.sc.pfx['arc_violet'])
        if random.random() < 0.5:                         # poeira mágica subindo do pentagrama
            a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, R_ALTAR + 4)
            self.sc.pfx['arc_violet' if random.random() < 0.6 else 'arc_gold'].burst(
                1, LIMBO + np.array([rr * math.sin(a), 0.2, rr * math.cos(a)]), direction=(0, 1, 0), speed=(0.4, 1.4))
