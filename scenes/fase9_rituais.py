"""
fase9_rituais.py - A Restauração de Planícia (fim da Fase IX).

Vorax caiu, mas o último sopro dele deixou três marcas no mundo. Cada marca é
desfeita por um ritual que aplica um conceito da disciplina:

  * Ritual da Forma (Modificadores, aula 24): desamassar o Castelo de Planícia
    desfazendo a pilha de modificadores do feitiço - inversos na ORDEM CONTRÁRIA.
  * Ritual da Água (Sistemas de Partículas, aula 25): configurar um emissor de
    água (direção, velocidade, tempo de vida, taxa) para apagar o fogo de Vorax.
  * Ritual da Luz (Iluminação e Sombra, aula 26): reconstruir o modelo de Phong
    e posicionar o sol para a sombra do obelisco cair sobre a marca.

Cada ritual abre um painel à direita (como as outras fases) e leva a câmera até
o alvo. ESC fecha o ritual; H mostra o pergaminho do conceito.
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
        ('Volumar', 'wizard', 'O Ritual da Forma! O feitiço de Vorax é uma PILHA DE MODIFICADORES: ele afinou o Castelo '
                              'de Planícia (Taper), depois o inclinou (Skew) e por fim o espremeu (Squeeze).'),
        ('Volumar', 'wizard', 'Para desfazer, aplique os inversos na ORDEM CONTRÁRIA: o último modificador do feitiço é o '
                              'primeiro a ser desfeito. Quando o castelo voltar à forma, todos os reinos voltam junto.'),
    ]
    VORAX = [('taper', -0.8), ('skew', 0.5), ('squeeze', 0.25)]
    TOL = 0.03

    def __init__(self, sc):
        super().__init__(sc)
        self.fp = sc.ritual_castle
        m = self.fp['m']
        mm = m.lod or m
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
        ('Volumar', 'wizard', 'O Ritual da Água! O fogo de Vorax ainda queima a Fazenda Plana. Daqui do lago você pode '
                              'lançar um jato d\'água - um SISTEMA DE PARTÍCULAS.'),
        ('Volumar', 'wizard', 'Cada gota nasce no emissor, voa sob a gravidade e morre quando acaba o tempo de vida. '
                              'Ajuste elevação e velocidade para o alcance chegar ao foco - e dê às gotas vida suficiente.'),
    ]
    NOZZLE = np.array([22.0, 0.6, -4.8])

    def __init__(self, sc):
        super().__init__(sc)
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
        ('Volumar', 'wizard', 'O Ritual da Luz! O último sopro de Vorax apagou o brilho do Sol: o mundo ficou cinza e plano, '
                              'só com luz ambiente. Precisamos reconstruir a iluminação de Phong.'),
        ('Volumar', 'wizard', 'Primeiro, ensine à esfera como o Cristal Solar reflete a luz: ambiente, difusa e especular. '
                              'Depois, devolva o Sol ao céu - a sombra do obelisco deve apontar para a marca dourada.'),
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
