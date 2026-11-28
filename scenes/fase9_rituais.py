"""
fase9_rituais.py - A Restauração de Planícia (fim da Fase IX).

Com Vorax selado, as cinco Artes dos deuses antigos ficaram sem dono e Planícia entrou em caos. No Limbo
(fase9_limbo.py), cada altar guarda a arma de um deus e um ritual que aplica um conceito da disciplina; o
ritual abre como uma VISÃO do mundo real e o efeito acontece em Planícia:

  * Origo, Ponto - Cajado da Centelha (Sistemas de Partículas, aula 25): configurar um emissor de água
    (direção, velocidade, tempo de vida, taxa) para apagar o fogo de Vorax na Fazenda Plana.
  * Lineia, Reta - Arco do Horizonte (Raios e reflexão): mirar a flecha e girar espelhos (P(t) = O + t·d,
    r = d - 2(d·n)n) até o cristal-alvo; os caminhos de Planícia voltam.
  * Croma, Cor - Pincel e Prisma (Modelos de cor RGB e HSV): converter os pigmentos de HSV para RGB e
    misturar a luz no prisma; as cores voltam.
  * Bézia, Curva - Adaga Dupla Curva (Modificadores, aula 24): desamassar o Castelo de Planícia desfazendo
    a pilha de modificadores - inversos na ORDEM CONTRÁRIA.
  * Lúmen, Luz - Espada Solar (Iluminação e Sombra, aula 26): reconstruir o modelo de Phong e posicionar o
    sol para a sombra do obelisco cair sobre a marca.

Cada ritual abre um painel à direita (como as outras fases) e leva a câmera até o alvo. ESC fecha o ritual;
H mostra o pergaminho do conceito.
"""
import math
import numpy as np
import pygame

from engine.core import W, H
from engine.assets import text, text_block
from engine.ui import C, Button, Slider, panel
from engine import cg, audio
from engine import particles as PX

PANEL = pygame.Rect(W - 478, 48, 466, 640)
NAMES = {'squeeze': 'Squeeze/Stretch', 'skew': 'Skew', 'taper': 'Taper', 'bend': 'Bend'}


def surf_from_rgba(arr):
    s = pygame.Surface(arr.shape[:2], pygame.SRCALPHA)
    pygame.surfarray.pixels3d(s)[:] = arr[..., :3]
    pygame.surfarray.pixels_alpha(s)[:] = arr[..., 3]
    return s


def fmt_op(name, p):
    if name == 'squeeze':
        return f'Squeeze(k={p:.2f})' if p < 1 else f'Stretch(k={p:.2f})'
    if name == 'bend':
        return f'Bend({p:+.0f}°)'
    return f'{NAMES[name]}({p:+.2f})'


class Ritual:
    key = ''
    name = ''
    concept_title = ''
    concept = ''
    intro = []
    color = (255, 255, 255)

    def __init__(self, sc):
        self.sc = sc
        self.done = False
        self.t = 0.0
        self.widgets = []

    def handle(self, e):
        for w in list(self.widgets):
            if w.handle(e):
                return True
        return False

    def update(self, dt):
        self.t += dt

    def draw_world(self, r):
        pass

    def camera(self):
        return np.array([0, 10, -10.0]), np.zeros(3)

    def frame(self, surf, title):
        panel(surf, PANEL, alpha=242)
        text(surf, title, (PANEL.x + 16, PANEL.y + 10), 22, C['gold'])
        text(surf, 'ESC: sair   H: pergaminho', (PANEL.right - 14, PANEL.bottom - 24), 14, C['dim'], right=True)

    def win(self, msg):
        if self.done:
            return
        self.done = True
        audio.sfx('magic_chime')
        audio.sfx('jingle_win2')
        self.sc.toast(msg, C['gold'], 3.5)
        self.sc.ritual_done(self)


# =============================================================================
class RitualForma(Ritual):
    key = 'forma'
    name = 'Ritual da Forma'
    color = (190, 120, 255)
    concept_title = 'Modificadores: deformações aplicadas em sequência'
    concept = (
        "Modificadores alteram a estrutura geométrica de um objeto vértice a vértice. Todo sistema de modelagem usa "
        "uma PILHA de modificadores: cada um age sobre o resultado do anterior, por isso a ORDEM importa - duas "
        "modificações aplicadas em ordem inversa geram resultados diferentes.\n\n"
        "  Squeeze/Stretch(k):  y' = k·y ;  x', z' = x, z / √k   (espreme-e-estica, conserva o volume)\n"
        "  Skew(s):             x' = x + s·y   (inclina proporcionalmente à altura)\n"
        "  Taper(t):            x', z' = x, z · e^(t·y/H)   (afina ou alarga em direção ao topo)\n"
        "  Bend(θ):             enrola a coluna num arco de raio R = H/θ\n\n"
        "Para DESFAZER uma sequência A -> B -> C, aplica-se o inverso de cada uma na ORDEM CONTRÁRIA: "
        "C^-1 -> B^-1 -> A^-1 (o mesmo vale para a composição de matrizes da Fase IV).  Inversos: Squeeze(k)^-1 = "
        "Stretch(1/k), Skew(s)^-1 = Skew(-s), Taper(t)^-1 = Taper(-t).\n\n"
        "Escolha o modificador, ajuste o parâmetro (a prévia aparece no castelo e no perfil lateral) e clique em Aplicar."
    )
    intro = [
        ('Eco de Bézia', 'ghost', 'Sou o eco de Bézia, deusa da Curva. Vorax dobrou o mundo com a minha Arte: afinou o '
                                  'Castelo de Planícia (Taper), depois o inclinou (Skew) e por fim o espremeu (Squeeze).'),
        ('Eco de Bézia', 'ghost', 'Uma PILHA DE MODIFICADORES se desfaz com os inversos na ORDEM CONTRÁRIA: o último a '
                                  'entrar é o primeiro a sair. Quando o castelo voltar à forma, todos os reinos voltam junto.'),
    ]
    VORAX = [('taper', -0.8), ('skew', 0.5), ('squeeze', 0.25)]
    TOL = 0.03

    def __init__(self, sc):
        super().__init__(sc)
        self.fp = sc.ritual_castle
        m = self.fp['m']
        mm = sc.full(m)                  # GPU: malha completa; software: a simplificada
        self.faces, self.cols = mm.faces, mm.cols
        self.v0 = mm.verts
        self.H = float(self.v0[:, 1].max())
        self.vorax_v = cg.apply_modifiers(self.v0, self.VORAX, self.H)
        self.stack = []
        self.op = 'squeeze'
        x = PANEL.x + 16
        self.op_buttons = {}
        for i, k in enumerate(['squeeze', 'skew', 'taper', 'bend']):
            b = Button((x + (i % 2) * 220, PANEL.y + 150 + (i // 2) * 42, 212, 36), NAMES[k], (lambda kk=k: self.select(kk)), 18)
            self.op_buttons[k] = b
        self.apply_b = Button((x, PANEL.y + 306, 140, 38), 'Aplicar', self.apply, 19, hotkey=pygame.K_RETURN,
                              color=(60, 90, 50))
        self.undo_b = Button((x + 148, PANEL.y + 306, 140, 38), 'Desfazer', self.undo, 19, hotkey=pygame.K_BACKSPACE)
        self.reset_b = Button((x + 296, PANEL.y + 306, 138, 38), 'Recomeçar', self.reset, 19)
        self.select('squeeze')

    def select(self, k):
        self.op = k
        for kk, b in self.op_buttons.items():
            b.selected = kk == k
        r = (PANEL.x + 24, PANEL.y + 262, 410, 14)
        if k == 'squeeze':
            self.param = Slider(r, 'expoente e  (k = 2^e)', -3, 3, 0, 0.25, '{:+.2f}')
        elif k == 'skew':
            self.param = Slider(r, 's', -1, 1, 0, 0.05, '{:+.2f}')
        elif k == 'taper':
            self.param = Slider(r, 't', -1.5, 1.5, 0, 0.1, '{:+.1f}')
        else:
            self.param = Slider(r, 'ângulo (graus)', -90, 90, 0, 15, '{:+.0f}°')
        self.widgets = list(self.op_buttons.values()) + [self.param, self.apply_b, self.undo_b, self.reset_b]

    def pending(self):
        v = self.param.value
        return (self.op, 2.0 ** v if self.op == 'squeeze' else v)

    def result(self, with_pending=True):
        st = self.stack + ([self.pending()] if with_pending else [])
        return cg.apply_modifiers(self.vorax_v, st, self.H)

    def error(self, v):
        return float(np.abs(v - self.v0).max()) / self.H

    def apply(self):
        if self.done:
            return
        self.stack.append(self.pending())
        audio.sfx('metal_apply')
        self.select(self.op)
        if self.error(self.result(False)) < self.TOL:
            self.win('O Castelo de Planícia recuperou a forma!')

    def undo(self):
        if self.stack and not self.done:
            self.stack.pop()
            audio.sfx('ui_back')

    def reset(self):
        if not self.done:
            self.stack = []
            audio.sfx('chain')

    def camera(self):
        fp = self.fp
        return np.array([fp['x'] - 8.0, 10.0, fp['z'] - 36.0]), np.array([fp['x'], 4.0, fp['z']])

    def draw_world(self, r):
        fp = self.fp
        v = self.result(not self.done)
        M = cg.T3(fp['x'], 0, fp['z']) @ cg.Ry(fp['ry']) @ cg.S3(fp['s'], fp['s'], fp['s'])
        r.mesh(v, self.faces, M, (200, 200, 200), colors=self.cols, cull=False)

    def draw_ui(self, surf):
        self.frame(surf, self.name + ' - Modificadores')
        x, y = PANEL.x + 16, PANEL.y + 44
        text(surf, 'Feitiço de Vorax (nesta ordem):', (x, y), 16, C['parch'])
        text(surf, '  ->  '.join(fmt_op(n, p) for n, p in self.VORAX), (x, y + 22), 15, C['red'], kind='mono')
        text(surf, 'Sua pilha de modificadores:', (x, y + 50), 16, C['parch'])
        st = '  ->  '.join(fmt_op(n, p) for n, p in self.stack) or '(vazia)'
        text(surf, st, (x, y + 72), 15, C['text'], kind='mono')
        n, p = self.pending()
        text(surf, f'Prévia: {fmt_op(n, p)}', (x + 8, PANEL.y + 280), 15, C['gold'], kind='mono')
        for w in self.widgets:
            w.draw(surf)
        err = self.error(self.result(not self.done))
        ok = max(0.0, 1 - err / 0.6)
        text(surf, f'Forma restaurada: {100 * ok:5.1f}%   (erro {err:.3f}, meta < {self.TOL})', (x, PANEL.y + 354), 15,
             C['green'] if err < self.TOL else C['text'], kind='mono')
        bar = pygame.Rect(x, PANEL.y + 376, 432, 12)
        pygame.draw.rect(surf, (20, 16, 20), bar, border_radius=4)
        pygame.draw.rect(surf, C['green'] if err < self.TOL else C['purple'], (bar.x, bar.y, int(bar.w * ok), bar.h), border_radius=4)
        # perfil lateral: projeção ortográfica (x, y) dos vértices - dourado = forma original
        box = pygame.Rect(x, PANEL.y + 398, 432, 186)
        pygame.draw.rect(surf, (16, 12, 22), box, border_radius=6)
        pygame.draw.rect(surf, C['border_dark'], box, 1, border_radius=6)
        text(surf, 'Perfil lateral (projeção ortográfica)', (box.x + 8, box.y + 4), 14, C['dim'])
        cur = self.result(not self.done)
        span = max(float(np.abs(self.v0[:, 0]).max()) * 4.0, self.H * 1.3)      # escala fixa pela forma original
        sc = (box.h - 34) / span
        clip = surf.get_clip()
        surf.set_clip(box.inflate(-4, -4))

        def pt(v):
            return (int(box.centerx + v[0] * sc), int(box.bottom - 10 - v[1] * sc))
        for v in self.v0[::2]:
            surf.fill((230, 190, 80), (*pt(v), 2, 2))
        for v in cur[::2]:
            surf.fill((140, 220, 255), (*pt(v), 2, 2))
        surf.set_clip(clip)
        text(surf, '● original', (box.right - 170, box.y + 4), 13, (230, 190, 80), kind='mono')
        text(surf, '● atual', (box.right - 76, box.y + 4), 13, (140, 220, 255), kind='mono')
        text_block(surf, 'Dica: o último modificador do feitiço é o primeiro a ser desfeito.',
                   (x, PANEL.y + 590, 430, 30), 15, C['dim'], kind='serif')


# =============================================================================
class RitualAgua(Ritual):
    key = 'agua'
    name = 'Ritual da Água'
    color = (110, 190, 255)
    concept_title = 'Sistemas de partículas: emissor, tempo de vida e movimento'
    concept = (
        "Um sistema de partículas (Reeves, 1983) representa fenômenos 'difusos' - fogo, fumaça, água, chuva - por uma "
        "coleção de partículas que nascem num EMISSOR, se movem e morrem. Cada partícula tem posição, velocidade, "
        "aceleração, idade, cor e transparência:  P_i = (x_i, v_i, a_i, t_i, c_i, alfa_i).\n\n"
        "O EMISSOR define origem, taxa de emissão, velocidade e direção iniciais, variação aleatória e TEMPO DE VIDA L. "
        "A partícula está ativa enquanto 0 <= t < L.\n\n"
        "Movimento com gravidade g = (0, -9,8, 0):   p(t) = p₀ + v₀·t + ½·g·t²     v(t) = v₀ + g·t\n"
        "A cada quadro (Euler semi-implícito):   v += g·Δt ;  p += v·Δt\n"
        "Lançada com velocidade v₀ e elevação θ, a água alcança  R = v₀²·sen(2θ)/g  e fica no ar  T = 2·v₀·sen θ/g.\n"
        "Se o tempo de vida L for menor que T, as gotas desaparecem antes de chegar!\n\n"
        "Escolha o foco, ajuste elevação, velocidade, tempo de vida e taxa, e ligue o jato."
    )
    intro = [
        ('Eco de Origo', 'ghost', 'Sou o eco de Origo, deus do Ponto. Toda chama é feita de pontos que nascem, voam e '
                                  'morrem: um SISTEMA DE PARTÍCULAS. O fogo de Vorax ainda queima a Fazenda Plana.'),
        ('Eco de Origo', 'ghost', 'Responda com pontos de água. Cada gota nasce no emissor, voa sob a gravidade e morre '
                                  'quando acaba o tempo de vida: ajuste elevação e velocidade para o alcance chegar ao '
                                  'foco - e dê às gotas vida suficiente.'),
    ]
    def __init__(self, sc):
        super().__init__(sc)
        from scenes.fase9_camera import NOZZLE              # na margem do lago, perto da Fazenda Plana
        self.NOZZLE = np.array([NOZZLE[0], 0.6, NOZZLE[1]])
        self.fires = sc.vfires
        self.sel = 0
        x = PANEL.x + 24
        self.fire_b = [Button((PANEL.x + 16 + i * 146, PANEL.y + 48, 138, 34), f'Foco {i + 1}',
                              (lambda k=i: self.pick(k)), 18) for i in range(3)]
        self.s_el = Slider((x, PANEL.y + 120, 410, 14), 'Elevação (graus)', 15, 75, 30, 5, '{:.0f}°')
        self.s_v = Slider((x, PANEL.y + 172, 410, 14), 'Velocidade inicial v0 (m/s)', 4, 22, 8, 0.5, '{:.1f}')
        self.s_L = Slider((x, PANEL.y + 224, 410, 14), 'Tempo de vida L (s)', 0.5, 4, 1.0, 0.25, '{:.2f}')
        self.s_rate = Slider((x, PANEL.y + 276, 410, 14), 'Taxa de emissão (gotas/s)', 20, 160, 60, 10, '{:.0f}')
        self.jet_b = Button((PANEL.x + 16, PANEL.y + 306, 432, 40), 'Ligar o jato (ESPAÇO)', self.toggle, 19,
                            hotkey=pygame.K_SPACE, color=(40, 70, 110))
        self.widgets = self.fire_b + [self.s_el, self.s_v, self.s_L, self.s_rate, self.jet_b]
        self.water = PX.Emitter(self.NOZZLE, rate=60, max_n=420, life=(0.9, 1.0), speed=(8, 8), direction=(0, 1, 0),
                                spread=0.025, gravity=(0, -9.8, 0), ground=0.05, colors=PX.WATER, size=(0.14, 0.11),
                                active=False, seed=7)
        self.pick(0)

    def pick(self, k):
        self.sel = k
        for i, b in enumerate(self.fire_b):
            b.selected = i == k
            b.label = f'Foco {i + 1}' + (' (ok)' if self.fires[i]['hp'] <= 0 else '')

    def toggle(self):
        if self.done:
            return
        self.water.active = not self.water.active
        self.jet_b.label = 'Desligar o jato (ESPAÇO)' if self.water.active else 'Ligar o jato (ESPAÇO)'
        audio.sfx('ui_switch')
        if self.water.active:
            audio.sfx('whoosh', 0.7)

    def azimuth(self):
        d = self.fires[self.sel]['p'] - self.NOZZLE
        return math.atan2(d[0], d[2])

    def direction(self):
        el, az = math.radians(self.s_el.value), self.azimuth()
        return np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])

    def update(self, dt):
        super().update(dt)
        w = self.water
        v0, L = self.s_v.value, self.s_L.value
        w.direction = self.direction()
        w.speed = (v0 * 0.985, v0 * 1.015)
        w.life = (L * 0.92, L)
        w.rate = self.s_rate.value
        w.update(dt)
        if len(w.landed):
            for i, f in enumerate(self.fires):
                if f['hp'] <= 0:
                    continue
                d = np.hypot(w.landed[:, 0] - f['p'][0], w.landed[:, 2] - f['p'][2])
                hits = int((d < 1.9).sum())
                if hits:
                    f['hp'] -= hits
                    if f['hp'] <= 0:
                        self.sc.extinguish(f)
                        audio.sfx('spell', 0.6)
                        self.pick(self.sel)
                        nxt = [k for k, ff in enumerate(self.fires) if ff['hp'] > 0]
                        if nxt:
                            self.pick(nxt[0])
                        else:
                            self.water.active = False
                            self.win('O fogo de Vorax foi apagado!')

    def camera(self):
        mid = sum(f['p'] for f in self.fires) / 3
        d = mid - self.NOZZLE
        d[1] = 0
        d /= np.linalg.norm(d)
        return self.NOZZLE - d * 9 + np.array([0, 6.5, 0]), mid + np.array([0, 1.5, 0])

    def draw_world(self, r):
        cyl = self.sc.nozzle_mesh
        r.mesh(cyl[0], cyl[1], cg.T3(*(self.NOZZLE - np.array([0, 0.6, 0]))), (120, 116, 110))
        self.water.draw(r)
        # marca no chão sobre o foco escolhido
        f = self.fires[self.sel]
        if f['hp'] > 0:
            ring = self.sc.ring_mesh
            r.mesh(ring[0], ring[1], cg.T3(f['p'][0], 0.07, f['p'][2]), (255, 230, 120), layer=0.6, light=False)

    def draw_ui(self, surf):
        self.frame(surf, self.name + ' - Partículas')
        for w in self.widgets:
            w.draw(surf)
        g = 9.8
        th = math.radians(self.s_el.value)
        v0, L = self.s_v.value, self.s_L.value
        f = self.fires[self.sel]
        d = float(np.hypot(*(f['p'] - self.NOZZLE)[[0, 2]]))
        R = v0 * v0 * math.sin(2 * th) / g
        T = 2 * v0 * math.sin(th) / g
        x, y = PANEL.x + 16, PANEL.y + 358
        text(surf, 'p(t) = p₀ + v₀·t + ½·g·t²      g = 9,8 m/s²', (x, y), 15, C['text'], kind='mono')
        text(surf, f'Distância até o foco  d = {d:5.1f} m', (x, y + 26), 16, C['gold'], kind='mono')
        text(surf, f'Alcance  R = v₀²·sen(2θ)/g = {R:5.1f} m', (x, y + 50), 16,
             C['green'] if abs(R - d) < 2.0 else C['text'], kind='mono')
        text(surf, f'Tempo de voo  T = 2·v₀·sen θ/g = {T:4.2f} s', (x, y + 74), 16, C['text'], kind='mono')
        if L < T * 0.97:
            text(surf, f'L = {L:.2f} s < T: as gotas morrem no ar!', (x, y + 98), 16, C['red'], kind='mono')
        else:
            text(surf, f'L = {L:.2f} s >= T: as gotas chegam ao chão', (x, y + 98), 16, C['green'], kind='mono')
        text(surf, f'Partículas vivas: {self.water.count():3d}', (x, y + 122), 15, C['dim'], kind='mono')
        for i, ff in enumerate(self.fires):
            k = max(0.0, ff['hp'] / ff['max'])
            bar = pygame.Rect(x + i * 146, y + 152, 132, 12)
            pygame.draw.rect(surf, (30, 16, 12), bar, border_radius=4)
            pygame.draw.rect(surf, (240, 120, 40), (bar.x, bar.y, int(bar.w * k), bar.h), border_radius=4)
            text(surf, f'fogo {i + 1}', (bar.x, bar.y + 16), 13, C['dim'])
        text_block(surf, 'Dica: para um alcance R, com θ = 45° basta v₀ = √(R·g).', (x, PANEL.y + 594, 430, 30), 15,
                   C['dim'], kind='serif')


# =============================================================================
class RitualLuz(Ritual):
    key = 'luz'
    name = 'Ritual da Luz'
    color = (255, 215, 110)
    concept_title = 'Iluminação de Phong, fontes de luz e sombras'
    concept = (
        "Sem iluminação, um objeto 3D parece plano. O MODELO DE PHONG (1970) soma três componentes:\n"
        "  Ambiente:  Ia = Ka·La            (luz indireta; não depende da orientação)\n"
        "  Difusa:    Id = Kd·Ld·max(0, N·L)    (N = normal, L = direção da luz; N·L = cos θ)\n"
        "  Especular: Is = Ks·Ls·max(0, R·V)ⁿ   (R = 2(N·L)N - L é a luz refletida, V vai para o observador)\n"
        "  I = Ia + Id + Is.   O expoente de brilho n controla a CONCENTRAÇÃO do reflexo: pequeno = brilho largo e "
        "fosco; grande = brilho pequeno e polido (metal).\n\n"
        "FONTES: direcional (o Sol - raios paralelos, sem atenuação), pontual (lâmpada - atenuação 1/(Kc + Kl·d + "
        "Kq·d²)) e spot (cone de luz).\n\n"
        "SOMBRA PLANAR: com luz direcional, cada ponto P do objeto projeta no chão (y = 0) ao longo de L:\n"
        "  Ps = P - (Py / Ly)·L.   O topo de um obelisco de altura h deixa a ponta da sombra a h / tan(elevação) "
        "do pé, do lado oposto ao Sol.\n\n"
        "Passo 1: ajuste Ka, Kd, Ks e n até a esfera igualar o Cristal Solar.  Passo 2: mova o Sol até a sombra do "
        "obelisco tocar a marca dourada."
    )
    intro = [
        ('Eco de Lúmen', 'ghost', 'Eu sou... o que restou de Lúmen antes de virar dragão. Com Vorax selado, a minha Arte '
                                  'também dorme: o Sol perdeu o brilho e o mundo ficou plano, só com luz ambiente.'),
        ('Eco de Lúmen', 'ghost', 'Ensine à esfera como o Cristal Solar reflete a luz - ambiente, difusa e especular. '
                                  'Depois devolva o Sol ao céu: a sombra do obelisco deve apontar para a marca dourada.'),
    ]
    TARGET = {'ka': 0.15, 'kd': 0.65, 'ks': 0.9, 'e': 5.0}            # n = 2^e = 32
    BASE = (240, 186, 76)
    SUN_T = (110.0, 40.0)                                             # azimute e elevação que acertam a marca

    def __init__(self, sc):
        super().__init__(sc)
        self.step = 1
        x = PANEL.x + 24
        self.s_ka = Slider((x, PANEL.y + 252, 410, 14), 'Ka (ambiente)', 0, 1, 0.5, 0.05, '{:.2f}')
        self.s_kd = Slider((x, PANEL.y + 302, 410, 14), 'Kd (difusa)', 0, 1, 0.3, 0.05, '{:.2f}')
        self.s_ks = Slider((x, PANEL.y + 352, 410, 14), 'Ks (especular)', 0, 1, 0.0, 0.05, '{:.2f}')
        self.s_n = Slider((x, PANEL.y + 402, 410, 14), 'brilho n = 2^e   (e)', 0, 7, 1, 0.5, '{:.1f}')
        self.s_az = Slider((x, PANEL.y + 252, 410, 14), 'Azimute do Sol (graus)', 0, 355, 200, 5, '{:.0f}°')
        self.s_el = Slider((x, PANEL.y + 302, 410, 14), 'Elevação do Sol (graus)', 10, 80, 64, 2, '{:.0f}°')
        self.check_b = Button((PANEL.x + 16, PANEL.y + 432, 432, 38), 'Comparar com o Cristal Solar', self.check, 19,
                              hotkey=pygame.K_RETURN, color=(90, 74, 30))
        self.widgets = [self.s_ka, self.s_kd, self.s_ks, self.s_n, self.check_b]
        t = self.TARGET
        self.target_img = cg.phong_sphere(140, self.BASE, t['ka'], t['kd'], t['ks'], 2 ** t['e'])
        self.target_surf = surf_from_rgba(self.target_img)
        self._key, self._img, self._surf = None, None, None

    def player_img(self):
        key = (self.s_ka.value, self.s_kd.value, self.s_ks.value, self.s_n.value)
        if key != self._key:
            self._key = key
            self._img = cg.phong_sphere(140, self.BASE, key[0], key[1], key[2], 2 ** key[3])
            self._surf = surf_from_rgba(self._img)
        return self._img, self._surf

    def diff(self):
        img, _ = self.player_img()
        m = self.target_img[..., 3] > 0
        return float(np.abs(img[..., :3][m].astype(int) - self.target_img[..., :3][m].astype(int)).mean())

    def check(self):
        if self.step != 1 or self.done:
            return
        d = self.diff()
        if d < 5.0:
            audio.sfx('magic_chime')
            self.sc.toast('O cristal aprendeu a refletir a luz! Agora, o Sol.', C['green'])
            self.step = 2
            self.widgets = [self.s_az, self.s_el]
        else:
            self.sc.toast(f'Ainda diferente (diferença média {d:.1f}). Compare o brilho e as sombras.', C['red'])

    def sun_dir(self, az=None, el=None):
        az = math.radians(self.s_az.value if az is None else az)
        el = math.radians(self.s_el.value if el is None else el)
        return np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])

    def tip(self, L=None):
        L = self.sun_dir() if L is None else L
        top = self.sc.obelisk_top
        return cg.planar_shadow(top[None, :], L)[0]

    def update(self, dt):
        super().update(dt)
        if self.step == 2 and not self.done:
            t = self.tip()
            m = self.sc.marker
            if math.hypot(t[0] - m[0], t[2] - m[2]) < 0.9:
                self.sc.restore_light(self.sun_dir())
                self.win('O Sol voltou a brilhar sobre Planícia!')

    def camera(self):
        o = self.sc.obelisk_pos
        if self.step == 1:
            return np.array([o[0] + 7, 5.0, o[2] - 9]), np.array([o[0], 3.5, o[2]])
        return np.array([o[0] + 5, 16.0, o[2] - 12]), np.array([o[0] - 4, 0.0, o[2] + 1])

    def draw_world(self, r):
        if self.step == 2 and not self.done:
            self.sc.draw_obelisk_shadow(r, self.sun_dir())

    def draw_ui(self, surf):
        self.frame(surf, self.name + ' - Iluminação e sombra')
        x = PANEL.x + 16
        if self.step == 1:
            text(surf, 'Passo 1: o modelo de Phong', (x, PANEL.y + 44), 18, C['parch'])
            text(surf, 'Cristal Solar (alvo)', (x + 30, PANEL.y + 70), 15, C['gold'])
            text(surf, 'Sua esfera', (x + 280, PANEL.y + 70), 15, C['text'])
            surf.blit(self.target_surf, (x + 30, PANEL.y + 90))
            surf.blit(self.player_img()[1], (x + 262, PANEL.y + 90))
            for w in self.widgets:
                w.draw(surf)
            d = self.diff()
            text(surf, f'diferença média: {d:5.1f}   (meta < 5)', (x, PANEL.y + 480), 15,
                 C['green'] if d < 5 else C['dim'], kind='mono')
            text(surf, 'I = Ka·La + Kd·Ld·max(0,N·L) + Ks·Ls·max(0,R·V)ⁿ', (x, PANEL.y + 508), 15, C['text'], kind='mono')
            text(surf, 'R = 2(N·L)N - L', (x, PANEL.y + 532), 15, C['dim'], kind='mono')
            text_block(surf, 'Dica: o reflexo pequeno e intenso indica Ks alto e n grande; o lado escuro mostra Ka.',
                       (x, PANEL.y + 566, 430, 50), 15, C['dim'], kind='serif')
        else:
            text(surf, 'Passo 2: o Sol (luz direcional) e a sombra', (x, PANEL.y + 44), 18, C['parch'])
            L = self.sun_dir()
            t = self.tip(L)
            m = self.sc.marker
            o = self.sc.obelisk_pos
            dist = math.hypot(t[0] - m[0], t[2] - m[2])
            text(surf, f'L = ({L[0]:+.2f}, {L[1]:+.2f}, {L[2]:+.2f})', (x, PANEL.y + 78), 16, C['text'], kind='mono')
            text(surf, 'Ps = P - (Py / Ly)·L', (x, PANEL.y + 104), 16, C['text'], kind='mono')
            text(surf, f'topo do obelisco P = ({o[0]:.1f}, {self.sc.obelisk_h:.1f}, {o[2]:.1f})', (x, PANEL.y + 130), 15,
                 C['dim'], kind='mono')
            text(surf, f'ponta da sombra Ps = ({t[0]:6.2f}, 0, {t[2]:6.2f})', (x, PANEL.y + 154), 15, C['gold'], kind='mono')
            text(surf, f'marca dourada     = ({m[0]:6.2f}, 0, {m[2]:6.2f})', (x, PANEL.y + 178), 15, C['gold'], kind='mono')
            text(surf, f'distância: {dist:5.2f}   (meta < 0.9)', (x, PANEL.y + 202), 15,
                 C['green'] if dist < 0.9 else C['text'], kind='mono')
            for w in self.widgets:
                w.draw(surf)
            # mapa visto de cima: obelisco, marca e sombra
            box = pygame.Rect(x, PANEL.y + 340, 432, 240)
            pygame.draw.rect(surf, (40, 60, 34), box, border_radius=6)
            pygame.draw.rect(surf, C['border_dark'], box, 1, border_radius=6)
            k = 12.0

            def mp(px, pz):                       # x invertido: visto de cima, como o minimapa
                return (int(box.centerx - (px - o[0] + 4) * k), int(box.centery - (pz - o[2] - 1) * k))
            pygame.draw.line(surf, (20, 30, 16), mp(o[0], o[2]), mp(t[0], t[2]), 6)
            pygame.draw.circle(surf, (250, 210, 90), mp(m[0], m[2]), 9, 2)
            pygame.draw.circle(surf, (200, 200, 190), mp(o[0], o[2]), 6)
            sx = mp(o[0] + L[0] * 6, o[2] + L[2] * 6)
            pygame.draw.circle(surf, (255, 240, 160), sx, 7)
            text(surf, 'vista de cima: obelisco (cinza), marca (anel), sol (amarelo)', (box.x + 8, box.y + 6), 13, C['parch'])
            text_block(surf, 'Dica: a sombra fica do lado OPOSTO ao Sol; Sol mais baixo = sombra mais comprida.',
                       (x, PANEL.y + 588, 430, 40), 15, C['dim'], kind='serif')


# =============================================================================
class RitualCroma(Ritual):
    key = 'croma'
    name = 'Ritual da Cor'
    color = (255, 120, 190)
    concept_title = 'Modelos de cor: RGB (aditivo) e HSV'
    concept = (
        "Um MODELO DE COR descreve cores com números. No RGB, cada cor é uma mistura ADITIVA de luz vermelha, verde e "
        "azul (0 a 255 cada): R+G = amarelo, G+B = ciano, R+B = magenta, R+G+B = branco. É assim que a tela acende cada "
        "pixel - e é o que o prisma mostra ao contrário: ele decompõe a luz branca nas suas componentes.\n\n"
        "O HSV descreve a cor como as pessoas falam dela: MATIZ H (0° a 360°: vermelho 0°, amarelo 60°, verde 120°, "
        "ciano 180°, azul 240°, magenta 300°), SATURAÇÃO S (0 = cinza, 1 = cor pura) e VALOR V (brilho).\n\n"
        "HSV -> RGB:  C = V·S ;  H' = H / 60° ;  X = C·(1 - |H' mod 2 - 1|) ;  m = V - C\n"
        "  (R1, G1, B1) = (C, X, 0) se 0 <= H' < 1 ; (X, C, 0) se 1 <= H' < 2 ; (0, C, X) se 2 <= H' < 3 ;\n"
        "                 (0, X, C) se 3 <= H' < 4 ; (X, 0, C) se 4 <= H' < 5 ; (C, 0, X) se 5 <= H' < 6\n"
        "  (R, G, B) = 255·(R1 + m, G1 + m, B1 + m)\n\n"
        "Os pigmentos perdidos de Planícia estão anotados em HSV. Misture a luz no prisma (R, G, B) até cada pigmento "
        "igualar o alvo e pinte o mundo de volta."
    )
    intro = [
        ('Eco de Croma', 'ghost', 'Sou o eco de Croma, deusa da Cor. Sem dona, minha Arte se desfaz: Planícia desbota '
                                  'até virar cinza.'),
        ('Eco de Croma', 'ghost', 'Meus três pigmentos estão anotados em HSV: matiz, saturação e valor. Mas o prisma só '
                                  'entende luz: vermelho, verde e azul. Converta cada um e misture a luz certa.'),
    ]
    PIGMENTS = [('Ouro do Sol', 45, 0.85, 1.0), ('Céu de Planícia', 205, 0.65, 0.92), ('Verde dos Campos', 110, 0.70, 0.72)]
    TOL = 16.0

    def __init__(self, sc):
        super().__init__(sc)
        x = PANEL.x + 24
        self.s_r = Slider((x, PANEL.y + 344, 410, 14), 'R (vermelho)', 0, 255, 128, 5, '{:.0f}')
        self.s_g = Slider((x, PANEL.y + 394, 410, 14), 'G (verde)', 0, 255, 128, 5, '{:.0f}')
        self.s_b = Slider((x, PANEL.y + 444, 410, 14), 'B (azul)', 0, 255, 128, 5, '{:.0f}')
        self.paint_b = Button((PANEL.x + 16, PANEL.y + 470, 432, 36), 'Pintar com esta luz (ENTER)', self.paint, 19,
                              hotkey=pygame.K_RETURN, color=(110, 50, 90))
        self.widgets = [self.s_r, self.s_g, self.s_b, self.paint_b]
        self.idx = 0

    @staticmethod
    def hsv_rgb(h, s, v):
        """A conversão do conceito, passo a passo (igual ao pergaminho)."""
        c = v * s
        hp = (h % 360) / 60.0
        x = c * (1 - abs(hp % 2 - 1))
        m = v - c
        r1, g1, b1 = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(hp) % 6]
        return tuple(255.0 * (q + m) for q in (r1, g1, b1))

    @staticmethod
    def rgb_hsv(r, g, b):
        r, g, b = r / 255.0, g / 255.0, b / 255.0
        mx, mn = max(r, g, b), min(r, g, b)
        d = mx - mn
        if d == 0:
            h = 0.0
        elif mx == r:
            h = 60 * (((g - b) / d) % 6)
        elif mx == g:
            h = 60 * ((b - r) / d + 2)
        else:
            h = 60 * ((r - g) / d + 4)
        return h, (0.0 if mx == 0 else d / mx), mx

    def rgb(self):
        return self.s_r.value, self.s_g.value, self.s_b.value

    def target(self):
        _, h, s, v = self.PIGMENTS[min(self.idx, 2)]
        return self.hsv_rgb(h, s, v)

    def dist(self):
        return math.dist(self.rgb(), self.target())

    def paint(self):
        if self.done:
            return
        d = self.dist()
        if d < self.TOL:
            self.idx += 1
            audio.sfx('sp_star', 1.0)
            audio.sfx('magic_chime', 0.7)
            self.sc.croma_paint(self.idx)
            if self.idx >= 3:
                self.win('As cores voltaram a Planícia!')
            else:
                self.sc.toast(f'{self.PIGMENTS[self.idx - 1][0]} devolvido ao mundo!', C['green'])
        else:
            audio.sfx('ui_error')
            self.sc.toast(f'A luz ainda não iguala o pigmento (distância {d:.0f}, meta < {self.TOL:.0f}).', C['red'])

    def camera(self):
        from scenes.fase9_camera import CASTLE
        return CASTLE + np.array([-34.0, 28.0, -60.0]), CASTLE + np.array([0, 2.0, -10.0])

    def draw_ui(self, surf):
        self.frame(surf, self.name + ' - Pincel e Prisma')
        x, y0 = PANEL.x + 16, PANEL.y + 44
        r, g, b = self.rgb()
        # o prisma: um feixe branco entra, três feixes (R, G, B) saem com a intensidade de cada canal
        box = pygame.Rect(x, y0, 432, 150)
        pygame.draw.rect(surf, (12, 10, 18), box, border_radius=6)
        cx, cy = box.x + 170, box.centery
        tri = [(cx, cy - 52), (cx - 46, cy + 40), (cx + 46, cy + 40)]
        pygame.draw.line(surf, (240, 240, 240), (box.x + 10, cy + 6), (cx - 22, cy - 4), 5)
        for k, (val, col) in enumerate(((r, (255, 60, 60)), (g, (60, 255, 90)), (b, (70, 110, 255)))):
            end = (box.right - 120, cy - 34 + k * 34)
            c2 = tuple(int(cc * val / 255) for cc in col)
            pygame.draw.line(surf, c2, (cx + 20, cy - 2 + k * 6), end, 3 + int(5 * val / 255))
            text(surf, f'{"RGB"[k]} {val:3.0f}', (end[0] + 6, end[1] - 9), 15, col, kind='mono')
        pygame.draw.polygon(surf, (60, 70, 100), [(cx, cy - 46), (cx - 39, cy + 35), (cx + 39, cy + 35)])
        pygame.draw.polygon(surf, (190, 220, 255), tri, 2)
        # pigmento alvo x luz misturada
        if self.idx < 3:
            nm, h, s, v = self.PIGMENTS[self.idx]
            tr = self.target()
            text(surf, f'Pigmento {self.idx + 1}/3: {nm}', (x, y0 + 160), 18, C['parch'])
            text(surf, f'alvo: H = {h}°   S = {s:.2f}   V = {v:.2f}', (x, y0 + 186), 16, C['gold'], kind='mono')
            pygame.draw.rect(surf, tuple(int(q) for q in tr), (x, y0 + 208, 200, 40), border_radius=6)
            pygame.draw.rect(surf, (int(r), int(g), int(b)), (x + 232, y0 + 208, 200, 40), border_radius=6)
            text(surf, 'alvo', (x + 6, y0 + 211), 13, (20, 20, 20))
            text(surf, 'sua luz', (x + 238, y0 + 211), 13, (20, 20, 20) if (r + g + b) > 300 else (230, 230, 230))
            hh, ss, vv = self.rgb_hsv(r, g, b)
            text(surf, f'sua luz em HSV: H = {hh:5.1f}°  S = {ss:.2f}  V = {vv:.2f}', (x, y0 + 254), 15, C['text'],
                 kind='mono')
        for w in self.widgets:
            w.draw(surf)
        if self.idx < 3:
            d = self.dist()
            text(surf, f'distância RGB = |sua luz - alvo| = {d:5.1f}   (meta < {self.TOL:.0f})', (x, PANEL.y + 514), 15,
                 C['green'] if d < self.TOL else C['dim'], kind='mono')
        text(surf, 'C = V·S   X = C·(1 - |H/60 mod 2 - 1|)   m = V - C', (x, PANEL.y + 538), 14, C['text'], kind='mono')
        for k in range(3):
            done = k < self.idx
            col = tuple(int(q) for q in self.hsv_rgb(*self.PIGMENTS[k][1:]))
            pygame.draw.circle(surf, col if done else (50, 46, 56), (x + 20 + k * 40, PANEL.y + 572), 14)
            pygame.draw.circle(surf, C['border'], (x + 20 + k * 40, PANEL.y + 572), 14, 2)
        text_block(surf, 'Dica: V é o maior canal; S diz quão longe o menor canal está dele.',
                   (x + 140, PANEL.y + 560, 290, 44), 14, C['dim'], kind='serif')


# =============================================================================
class RitualLineia(Ritual):
    key = 'lineia'
    name = 'Ritual da Reta'
    color = (120, 220, 255)
    concept_title = 'Raios: equação paramétrica, interseção e reflexão'
    concept = (
        "Um RAIO é uma semirreta: parte de uma origem O numa direção d (vetor unitário). Todo ponto dele é\n"
        "      P(t) = O + t·d ,   t >= 0.\n\n"
        "INTERSEÇÃO com um segmento AB (um espelho ou uma parede): resolve-se O + t·d = A + s·(B - A). São duas equações "
        "(x e y) e duas incógnitas; há acerto se t > 0 e 0 <= s <= 1. Entre vários obstáculos vale o de MENOR t (o "
        "primeiro que o raio encontra). Com um círculo (o alvo), substitui-se P(t) em |P - C|² = r² e resolve-se a "
        "equação do 2º grau em t.\n\n"
        "REFLEXÃO: num espelho de normal n (unitária), a direção refletida é\n"
        "      r = d - 2(d·n)·n\n"
        "- o ângulo de incidência é igual ao de reflexão. É a mesma conta do termo especular de Phong e é o coração do "
        "ray tracing, que segue raios de luz rebatendo pela cena.\n\n"
        "Gire o arco e os espelhos até o raio chegar ao cristal-alvo, contornando as paredes. Então dispare."
    )
    intro = [
        ('Eco de Lineia', 'ghost', 'Sou o eco de Lineia, deusa da Reta. Fui eu quem ligou um ponto a outro e abriu os '
                                   'caminhos de Planícia. Sem mim, as estradas se apagaram.'),
        ('Eco de Lineia', 'ghost', 'A flecha do Arco do Horizonte segue uma reta, P(t) = O + t·d, e rebate nos espelhos: '
                                   'r = d - 2(d·n)n. Faça-a chegar ao cristal-alvo e os caminhos voltam.'),
    ]
    STAGES = [
        {'O': (8, 52), 'T': (88, 50), 'walls': [((45, 28), (45, 64)), ((60, 0), (60, 8))], 'mirrors': [((30, 12), 7)],
         'bow': 0, 'angs': [90]},
        {'O': (8, 10), 'T': (90, 14), 'walls': [((30, 0), (30, 30)), ((65, 24), (65, 64))],
         'mirrors': [((18, 54), 7), ((48, 8), 7)], 'bow': 0, 'angs': [90, 90]},
    ]
    BOX = ((0, 0), (100, 0), (100, 64), (0, 64))
    TR = 4.5

    def __init__(self, sc):
        super().__init__(sc)
        self.stage = 0
        self.arrow = None                       # flecha em voo: [pontos, distância percorrida, acertou?]
        self.build()

    def build(self):
        st = self.STAGES[self.stage]
        x = PANEL.x + 24
        self.s_bow = Slider((x, PANEL.y + 404, 410, 14), 'Mira do arco (graus)', 0, 359, st['bow'], 1, '{:.0f}°')
        self.s_m = [Slider((x, PANEL.y + 452 + 48 * i, 410, 14), f'Espelho {i + 1} (graus)', 0, 179, a, 1, '{:.0f}°')
                    for i, a in enumerate(st['angs'])]
        self.shoot_b = Button((PANEL.x + 16, PANEL.y + 446 + 48 * len(self.s_m), 432, 36), 'Disparar a flecha (ENTER)',
                              self.shoot, 19, hotkey=pygame.K_RETURN, color=(40, 80, 110))
        self.widgets = [self.s_bow] + self.s_m + [self.shoot_b]

    @staticmethod
    def seg_hit(o, d, a, b):
        """O + t·d = A + s·(B - A): regra de Cramer no sistema 2x2."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        e = b - a
        den = d[0] * (-e[1]) - d[1] * (-e[0])
        if abs(den) < 1e-9:
            return None
        w = a - o
        t = (w[0] * (-e[1]) - w[1] * (-e[0])) / den
        s = (d[0] * w[1] - d[1] * w[0]) / den
        return t if (t > 1e-6 and 0 <= s <= 1) else None

    @staticmethod
    def mirror_seg(c, h, ang):
        a = math.radians(ang)
        u = np.array([math.cos(a), math.sin(a)]) * h
        return np.asarray(c, float) - u, np.asarray(c, float) + u

    def trace(self, bow=None, angs=None):
        st = self.STAGES[self.stage]
        bow = self.s_bow.value if bow is None else bow
        angs = [s.value for s in self.s_m] if angs is None else angs
        o = np.array(st['O'], float)
        a = math.radians(bow)
        d = np.array([math.cos(a), math.sin(a)])
        T = np.array(st['T'], float)
        mirs = [self.mirror_seg(c, h, g) for (c, h), g in zip(st['mirrors'], angs)]
        walls = st['walls'] + [(self.BOX[i], self.BOX[(i + 1) % 4]) for i in range(4)]
        pts, last = [o.copy()], None
        for _ in range(8):
            best, kind, idx = 1e9, None, None
            for i, (p, q) in enumerate(mirs):
                if last == i:
                    continue
                t = self.seg_hit(o, d, p, q)
                if t is not None and t < best:
                    best, kind, idx = t, 'm', i
            for p, q in walls:
                t = self.seg_hit(o, d, p, q)
                if t is not None and t < best:
                    best, kind = t, 'w'
            w = o - T                                    # |O + t·d - T|² = r²  ->  t² + 2(w·d)t + |w|² - r² = 0
            bq, cq = float(np.dot(w, d)), float(np.dot(w, w)) - self.TR ** 2
            disc = bq * bq - cq
            if disc >= 0:
                tt = -bq - math.sqrt(disc)
                if 1e-6 < tt < best:
                    pts.append(o + d * tt)
                    return pts, True
            o = o + d * best
            pts.append(o.copy())
            if kind != 'm':
                return pts, False
            p, q = mirs[idx]
            e = (q - p) / np.linalg.norm(q - p)
            n = np.array([-e[1], e[0]])
            d = d - 2 * np.dot(d, n) * n                 # r = d - 2(d·n)n
            last = idx
        return pts, False

    def solution(self):
        """Ângulos ideais (usados pelo modo demonstração): do arco ao centro de cada espelho e de lá ao alvo; a
        normal do espelho é a bissetriz entre a direção que chega e a que sai (n ∝ saída - chegada)."""
        st = self.STAGES[self.stage]
        pts = [np.array(st['O'], float)] + [np.array(c, float) for c, h in st['mirrors']] + [np.array(st['T'], float)]
        d0 = pts[1] - pts[0]
        bow = math.degrees(math.atan2(d0[1], d0[0])) % 360
        angs = []
        for i in range(1, len(pts) - 1):
            din = (pts[i] - pts[i - 1]) / np.linalg.norm(pts[i] - pts[i - 1])
            dout = (pts[i + 1] - pts[i]) / np.linalg.norm(pts[i + 1] - pts[i])
            n = dout - din
            angs.append((math.degrees(math.atan2(n[1], n[0])) - 90) % 180)
        return round(bow), [round(a) for a in angs]

    def shoot(self):
        if self.done or self.arrow is not None:
            return
        pts, ok = self.trace()
        self.arrow = [pts, 0.0, ok]
        audio.sfx('whoosh', 0.9)
        audio.sfx('sp_missile', 0.7)

    def update(self, dt):
        super().update(dt)
        if self.arrow is None:
            return
        pts, t, ok = self.arrow
        self.arrow[1] = t + dt * 120                     # unidades do tabuleiro por segundo
        total = sum(np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1))
        if self.arrow[1] >= total:
            self.arrow = None
            if ok:
                audio.sfx('sp_hit', 1.0)
                audio.sfx('magic_chime', 0.8)
                if self.stage + 1 < len(self.STAGES):
                    self.stage += 1
                    self.sc.toast('Acertou! Agora com dois espelhos.', C['green'])
                    self.build()
                else:
                    self.win('Os caminhos de Planícia voltaram!')
            else:
                audio.sfx('ui_error')
                self.sc.toast('A flecha bateu na parede. Ajuste a mira e os espelhos.', C['red'])

    def camera(self):
        from scenes.fase9_camera import PATH_Z
        mid = (PATH_Z[0] + PATH_Z[1]) / 2
        return np.array([22.0, 26.0, PATH_Z[0] - 14.0]), np.array([0.0, 0.0, mid])

    def draw_ui(self, surf):
        self.frame(surf, self.name + ' - Arco do Horizonte')
        st = self.STAGES[self.stage]
        x = PANEL.x + 16
        text(surf, f'Fase {self.stage + 1}/{len(self.STAGES)}', (x, PANEL.y + 44), 18, C['parch'])
        box = pygame.Rect(x, PANEL.y + 70, 432, 270)
        pygame.draw.rect(surf, (10, 14, 24), box, border_radius=6)
        pygame.draw.rect(surf, C['border_dark'], box, 1, border_radius=6)
        k = min((box.w - 16) / 100, (box.h - 16) / 64)

        def P(q):                                        # tabuleiro (y para cima) -> tela
            return (int(box.x + 8 + q[0] * k), int(box.bottom - 8 - q[1] * k))
        for a, b in st['walls']:
            pygame.draw.line(surf, (150, 130, 120), P(a), P(b), 6)
        for (c, h), s in zip(st['mirrors'], self.s_m):
            a, b = self.mirror_seg(c, h, s.value)
            pygame.draw.line(surf, (200, 240, 255), P(a), P(b), 4)
            pygame.draw.circle(surf, (120, 160, 190), P(c), 3)
        pygame.draw.circle(surf, (120, 220, 255), P(st['T']), int(self.TR * k), 2)
        pygame.draw.circle(surf, (200, 245, 255), P(st['T']), int(self.TR * k * 0.4))
        pygame.draw.circle(surf, (255, 210, 120), P(st['O']), 6)
        pts, ok = self.trace()
        col = (120, 255, 160) if ok else (255, 210, 120)
        for i in range(len(pts) - 1):                    # prévia tracejada do raio
            a, b = pts[i], pts[i + 1]
            L = float(np.linalg.norm(b - a))
            n = max(1, int(L / 2.5))
            for j in range(0, n, 2):
                pygame.draw.line(surf, col, P(a + (b - a) * j / n), P(a + (b - a) * min(1, (j + 1) / n)), 2)
        if self.arrow is not None:                       # a flecha voando pelo caminho
            apts, t, _ = self.arrow
            for i in range(len(apts) - 1):
                L = float(np.linalg.norm(apts[i + 1] - apts[i]))
                if t <= L:
                    q = apts[i] + (apts[i + 1] - apts[i]) * (t / max(L, 1e-6))
                    pygame.draw.circle(surf, (255, 255, 255), P(q), 5)
                    break
                t -= L
        a = math.radians(self.s_bow.value)
        text(surf, f'P(t) = ({st["O"][0]}, {st["O"][1]}) + t·({math.cos(a):+.2f}, {math.sin(a):+.2f})',
             (x, PANEL.y + 346), 15, C['text'], kind='mono')
        text(surf, 'reflexão: r = d - 2(d·n)n', (x + 230, PANEL.y + 44), 14, C['dim'], kind='mono')
        for w in self.widgets:
            w.draw(surf)
        text_block(surf, 'Dica: girar o espelho em θ desvia o raio em 2θ.', (x, PANEL.y + 598, 430, 24), 14, C['dim'],
                   kind='serif')
