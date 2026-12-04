"""Planícia viva: o fundo do menu depois que o jogador transcende (termina a Fase IX e vê os créditos).

Reaproveita o mundo 3D da Fase IX (scenes/fase9_camera.py) já no estado final da história: os reinos
erguidos, as cores e a luz do Sol de volta (com sombras), as estradas, os fogos sobre o castelo e Volumar na
praça. Uma câmera de cinema faz um arco lento diante do castelo (lookAt sobre uma trajetória), enquanto os
aldeões 3D brincam: correm (animação 'sprint'), pulam ('jump'), andam e acenam, numa máquina de estados
simples por aldeão. Nada aqui lê o teclado ou o mouse: o menu continua no comando.
"""
import math
import random

import numpy as np
import pygame

from engine.core import W, H, Scene
from engine.render3d import Renderer3D
from engine import cg
from scenes import fase9_camera as F9
from scenes import fase9_limbo as LB

FULL = pygame.Rect(0, 0, W, H)
PLAZA = (-12.0 * F9.K, 12.0 * F9.K, -16.0 * F9.K, 6.0 * F9.K)     # onde os aldeões brincam (diante do castelo)
CAM_C = np.array([0.0, 0.0, -2.0 * F9.K])                         # centro do arco da câmera


class Vitrine(F9.Fase9):
    """A Fase IX como cenário: sem HUD, sem diálogos, sem música própria e sem controle do jogador."""
    music = None
    ambience = []
    intro = []
    first_person = False         # câmera de cinema: sem o corpo do Lineu nem o balanço da passada

    def __init__(self, game):
        # não chama Phase.__init__ (que troca a música, toca o gongo e abre o diálogo de introdução)
        Scene.__init__(self, game)
        self.dialog = None
        self.show_help = False
        self.toast_msg, self.toast_t, self.toast_col = None, 0, (255, 255, 255)
        self.completed = False
        self.pause = None
        self.t = 0.0
        self.title_card = 0.0
        self.setup()
        self.transcend()

    # --- sem nada do jogo por cima do mundo ---------------------------------
    def make_renderer(self):
        self.render_note = None
        st = self.game.settings
        if st.get('render', 'gpu') == 'gpu':
            try:
                from engine.render_gpu import GPURenderer3D
                return GPURenderer3D(FULL, fov=55, near=0.15, far=400, samples=st.get('msaa', 0))
            except Exception as e:
                print('[Menu] GPU indisponível para o fundo 3D:', e)
        return Renderer3D(FULL, fov=55, near=0.15, far=400)

    def toast(self, msg, color=None, t=2.6):
        pass

    def say(self, lines, then=None):
        pass

    def sync_mouse(self):
        pass

    def draw_hud(self, surf):
        pass

    def draw_labels(self, surf):
        pass

    def draw_vision(self, surf):
        pass

    def update_world_sound(self):
        pass

    def update_epilogue(self, dt):
        """Fogos de artifício sobre o castelo, como no passeio final (aqui sem o estouro: o menu tem a sua música)."""
        self.firework_t -= dt
        if self.firework_t <= 0:
            self.firework_t = random.uniform(0.9, 2.0)
            em = random.choice(self.fireworks)
            p = np.array([F9.CASTLE[0] + random.uniform(-14, 14), random.uniform(24, 34), F9.CASTLE[2] + random.uniform(-10, 10)])
            em.burst(70, p)
        for em in self.fireworks:
            em.update(dt)

    # --- Planícia restaurada ---------------------------------------------------
    def transcend(self):
        self.state = 'epilogue'
        self.got = [True, True, True]
        self.restored = {g['key'] for g in LB.GODS}
        self.croma_n = 3
        self.path_k = 1.0
        self.rise_t = -60.0                       # os reinos já estão erguidos
        self.restore_light(self.r.light)          # Sol de volta: especular e sombras planares
        self.set_realista(True)                   # árvores texturizadas, shadow mapping e reflexo nos lagos
        self.dim = self.dim_target = 0.0
        self.r.dim = 0.0
        self.vol_mode = 'idle'
        self.volumar_pos = np.array([5.0, 0.0, -4.0 * F9.K])
        self.end_t = None
        self.spawn_villagers()
        rnd = random.Random(7)
        for _ in range(14):                       # mais gente brincando na praça, onde a câmera olha
            x, z = self.villager_spot(PLAZA, rnd)
            kind = rnd.choice(F9.VILLAGER_KINDS)
            self.villagers.append({'kind': kind, 'x': x, 'z': z, 'yaw': rnd.uniform(0, 360), 'zone': PLAZA,
                                   'state': 'idle', 'timer': rnd.uniform(0.2, 2.0), 'at': rnd.uniform(0, 1),
                                   'anim': 'idle', 'target': None, 'name': '', 'line': 0,
                                   'rnd': random.Random(rnd.random()), 's': 1.55 / self.vill_h[kind]})
        self.has = {k: set(m.dur) for k, m in self.vill_models.items()}
        self.cam_t = 0.0
        self.place_camera()

    def anim(self, v, name):
        return name if name in self.has[v['kind']] else 'walk'

    def update_villagers(self, dt):
        """Brincadeira: cada aldeão escolhe correr até um ponto, andar, pular de alegria ou acenar."""
        for v in self.villagers:
            v['at'] += dt
            st = v['state']
            if st in ('idle', 'jump', 'wave'):
                v['timer'] -= dt
                if v['timer'] > 0:
                    continue
                r = v['rnd'].random()
                if r < 0.18:
                    v['state'], v['anim'], v['at'] = 'jump', self.anim(v, 'jump'), 0.0
                    v['timer'] = 2 * self.vill_models[v['kind']].dur.get(v['anim'], 0.5)
                elif r < 0.28:
                    v['state'], v['anim'], v['at'], v['timer'] = 'wave', 'emote-yes', 0.0, 1.4
                elif r < 0.38:
                    v['state'], v['anim'], v['timer'] = 'idle', 'idle', v['rnd'].uniform(0.6, 1.8)
                else:
                    run = r < 0.80
                    v['target'] = self.villager_spot(v['zone'], v['rnd'])
                    v['state'] = 'run' if run else 'walk'
                    v['anim'] = self.anim(v, 'sprint') if run else 'walk'
                continue
            tx, tz = v['target']
            dx, dz = tx - v['x'], tz - v['z']
            d = math.hypot(dx, dz)
            if d < 0.5:
                v['state'], v['anim'], v['timer'] = 'idle', 'idle', v['rnd'].uniform(0.3, 1.5)
                continue
            want = math.degrees(math.atan2(dx, dz))
            v['yaw'] += F9.nang(want - v['yaw']) * min(1.0, dt * 6)
            sp = (4.2 if st == 'run' else 1.3) * dt
            v['x'] += dx / d * sp
            v['z'] += dz / d * sp

    def place_camera(self):
        """Arco lento diante do castelo: eye(t) numa trajetória suave, olhando para a praça (lookAt)."""
        a = math.radians(38 * math.sin(self.cam_t * 0.045))
        R, h = 26.0 + 3 * math.sin(self.cam_t * 0.07), 7.5 + 1.5 * math.sin(self.cam_t * 0.05)
        eye = CAM_C + np.array([R * math.sin(a), h, -R * math.cos(a)])
        look = CAM_C + np.array([0.0, 4.5, 14.0])
        f = look - eye
        f /= np.linalg.norm(f)
        self.pos = eye
        self.yaw = math.degrees(math.atan2(f[0], f[2]))
        self.pitch = math.degrees(math.asin(max(-1.0, min(1.0, f[1]))))

    def step(self, dt):
        self.t += dt
        self.cam_t += dt
        self._dt = dt
        self.update_people(dt)
        self.update_decor(dt)
        self.update_restore(dt)
        self.update_villagers(dt)
        self.update_epilogue(dt)
        self.place_camera()

    def render(self, surf):
        try:
            self.on_draw(surf)
        except Exception as e:                  # GPU com problema: segue no software
            if self.gpu:
                self.fallback_software(e)
                self.on_draw(surf)
            else:
                raise


def get(game):
    """A Planícia viva é cara de montar (o mundo inteiro da Fase IX): monta uma vez e guarda no jogo."""
    v = getattr(game, '_planicia_viva', None)
    if v is None:
        v = Vitrine(game)
        game._planicia_viva = v
    return v


def release(game):
    v = getattr(game, '_planicia_viva', None)
    if v is not None:
        try:
            v.close()
        except Exception:
            pass
        game._planicia_viva = None
