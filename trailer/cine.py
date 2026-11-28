"""Tomadas de cinema da Fase IX para o trailer.

O piloto automático joga a fase normalmente; em momentos marcados, uma câmera de cinema
(independente do jogador) grava N segundos sem HUD. Cada tomada vira rec/cine_<nome>.mp4.
python cine.py <proj> <pasta_saida> [nomes...]
"""
import os, sys, math, subprocess, time
os.environ['SDL_VIDEODRIVER'] = 'dummy'; os.environ['SDL_AUDIODRIVER'] = 'dummy'
PROJ, OUTD = sys.argv[1], sys.argv[2]
ONLY = set(sys.argv[3:])
sys.path.insert(0, PROJ); os.chdir(PROJ)
import numpy as np
import imageio_ffmpeg
import pygame

SIM = [0.0]
pygame.time.get_ticks = lambda: int(SIM[0] * 1000)

from engine.core import Game, W, H
from engine.autoplay import Driver
from scenes import fase9_camera as F9

g = Game()
g.driver = Driver(g)
g.goto(lambda gg: F9.Fase9(gg), instant=True)
sc = g.scene
sc.lod_far, sc.grass_r, sc.veg_hi, sc.veg_lo = 90, 42, 40, 75     # qualidade máxima (tempo não importa)


def lerp(a, b, k):
    return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * k


def sm(k):
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def orbit(c, r, h, a0, a1, ty=0.0):
    def f(k, s):
        a = math.radians(a0 + (a1 - a0) * k)
        cc = np.asarray(c(s) if callable(c) else c, float)
        return cc + np.array([r * math.sin(a), h, r * math.cos(a)]), cc + np.array([0, ty, 0])
    return f


def dolly(e0, e1, t0, t1):
    def f(k, s):
        kk = sm(k) * 0.6 + k * 0.4
        return lerp(e0, e1, kk), lerp(t0, t1, kk)
    return f


def dragon_p(s):
    return s.dragon['p'] if s.dragon is not None else F9.CASTLE


def villager_track(k, s):
    vs = [v for v in s.villagers]
    if not vs:
        return np.array([0, 3, -10.0]), np.array([0, 2, 30.0])
    if not hasattr(villager_track, 'v'):
        villager_track.v = min(vs, key=lambda v: np.hypot(v['x'] - s.pos[0], v['z'] - s.pos[2]))
    v = villager_track.v
    p = np.array((v['x'], 0, v['z']), float)
    ang = math.radians(200 + 40 * k)
    return p + np.array([4.2 * math.sin(ang), 1.6, 4.2 * math.cos(ang)]), p + np.array([0, 1.0, 0])


def death_cam(k, s):
    """Câmera parada no chão, ao lado de onde Vorax está, seguindo-o enquanto cai."""
    d = np.array(dragon_p(s), float)
    if not hasattr(death_cam, 'e'):
        to = d - np.array(s.pos, float); to[1] = 0; to /= max(1e-6, np.linalg.norm(to))
        side = np.array([-to[2], 0, to[0]])
        death_cam.e = np.array([d[0], 0, d[2]]) - to * 22 + side * 16 + np.array([0, 2.2, 0])
    return death_cam.e, d + np.array([0, -1.5, 0])


def attack_fp(k, s):
    """Primeira pessoa (um pouco atrás do jogador): as bolas de fogo vêm na direção da câmera."""
    d = np.array(dragon_p(s), float)
    p = np.array(s.pos, float)
    to = d - p; to /= max(1e-6, np.linalg.norm(to))
    return p - to * 1.2 + np.array([0, 0.3, 0]), d + np.array([0, -1.0, 0])


def attack_side(k, s):
    """De lado: o bote de Vorax e o arco da bola de fogo até o jogador."""
    d = np.array(dragon_p(s), float)
    p = np.array(s.pos, float)
    if not hasattr(attack_side, 'e'):
        to = d - p; to[1] = 0; to /= max(1e-6, np.linalg.norm(to))
        side = np.array([-to[2], 0, to[0]])
        mid = (d + p) / 2
        attack_side.e = np.array([mid[0], 0, mid[2]]) + side * 20 - to * 4 + np.array([0, 2.0, 0])
    return attack_side.e, d * 0.62 + p * 0.38


def crystal_push(k, s):
    """Zoom lento no cristal roxo do santuário da Forma: começa vendo o pilar de luz subir ao céu e desce até o cristal."""
    c, f = shrine_dir('forma')
    top = c + np.array([0, SH + 1.95, 0])
    kk = sm(k) * 0.5 + k * 0.5
    e = c + f * (13.0 - 9.8 * kk) + np.array([0, SH + 0.5 + 1.2 * kk, 0])
    return e, top + np.array([0, 9.0 * (1 - kk) ** 1.6, 0])


def player_view(k, s):
    """Por cima do ombro do jogador, olhando para Vorax."""
    d = s.dragon['p'] if s.dragon is not None else s.pos + s.forward() * 10
    p = np.array(s.pos, float)
    to = d - p
    to[1] = 0
    to /= max(1e-6, np.linalg.norm(to))
    side = np.array([-to[2], 0, to[0]])
    return p - to * 3.5 + side * 1.4 + np.array([0, 0.9, 0]), d


SA = F9.ALTAR_POS
SH = F9.SHRINE_H


def shrine_dir(key):
    x, z = SA[key]
    fx, fz = F9.PLAZA[0] - x, F9.PLAZA[1] - z
    n = math.hypot(fx, fz)
    return np.array([x, 0, z]), np.array([fx / n, 0, fz / n])


def shrine_push(key, r0, r1, h0, h1, side=0.0):
    c, f = shrine_dir(key)
    s = np.array([-f[2], 0, f[0]])

    def fn(k, sc_):
        kk = sm(k)
        r = r0 + (r1 - r0) * kk
        e = c + f * r + s * side * (1 - kk) + np.array([0, h0 + (h1 - h0) * kk, 0])
        return e, c + np.array([0, SH + 1.6, 0])
    return fn


def shrine_orbit(key, r, h, a0, a1):
    c, f = shrine_dir(key)
    base = math.degrees(math.atan2(f[0], f[2]))
    return orbit(c, r, h, base + a0, base + a1, SH + 1.4)


# nome: (condição de disparo, duração, câmera(k, cena) -> (olho, alvo), câmera do jogo?)
def cap(s, txt):
    return txt in (g.driver.caption or '')


TAKES = [
    ('abertura', lambda s, t: t > 2.0, 7.0,
     dolly((1, 1.7, -27), (-1, 15, -35), (4, 2.2, -22), (0, 6, 30)), False),
    ('reino', lambda s, t: t > 12, 6.0,
     dolly((F9.KINGDOMS[0]['c'][0] - 6, 26, F9.KINGDOMS[0]['c'][1] - 26), (F9.KINGDOMS[0]['c'][0] + 2, 15, F9.KINGDOMS[0]['c'][1] - 15),
           (F9.KINGDOMS[0]['c'][0], 0, F9.KINGDOMS[0]['c'][1]), (F9.KINGDOMS[0]['c'][0], 0, F9.KINGDOMS[0]['c'][1] + 4)), False),
    ('cristal', lambda s, t: cap(s, 'cristal (0, 124)'), 6.0,
     orbit((0, 2.2, 124), 9.0, 1.2, 150, 210, 3.0), False),
    ('vorax_low', lambda s, t: s.state == 'battle' and s.dragon is not None and s.dragon.get('anim') == 'Flying', 6.0,
     lambda k, s: (dragon_p(s) + np.array([28 * math.sin(math.radians(30 + 40 * k)), 1.0 - dragon_p(s)[1] + 1.5,
                                            28 * math.cos(math.radians(30 + 40 * k))]), dragon_p(s)), False),
    ('vorax_ataque', lambda s, t: s.state == 'battle' and cap(s, 'Vorax: 14/14'), 6.0, attack_fp, 'hold'),
    ('vorax_sopro', lambda s, t: s.state == 'battle' and cap(s, 'Vorax: 14/14'), 6.0, attack_side, 'hold'),
    ('vorax_ombro', lambda s, t: s.state == 'battle' and cap(s, 'Vorax: 14/14'), 6.0, player_view, False),
    ('vorax_queda', lambda s, t: s.state == 'battle' and cap(s, 'Vorax: 7/14'), 8.0, death_cam, False),
    ('cinza', lambda s, t: s.state == 'restore' and cap(s, 'altar roxo'), 6.0,
     dolly((-6, 9, -2), (-12, 6, 10), (0, 4, 30), (-30, 2, 50)), False),
    ('santuario_forma', lambda s, t: s.state == 'restore' and cap(s, 'Erro proposital: desfazer'), 7.0,
     shrine_orbit('forma', 15, 5.5, -50, 10), False),
    ('castelo_ergue', lambda s, t: cap(s, 'Por fim o inverso do Taper'), 6.0, None, True),
    ('cristal_roxo', lambda s, t: cap(s, 'Ritual da Água: indo'), 13.0, crystal_push, False),
    ('santuario_agua', lambda s, t: cap(s, 'Ritual da Água: indo'), 6.0,
     shrine_push('agua', 26, 13, 1.4, 4.0, side=8), False),
    ('agua_jato', lambda s, t: cap(s, 'Foco 3'), 6.0, None, True),
    ('santuario_luz', lambda s, t: cap(s, 'Ritual da Luz: indo'), 7.0,
     shrine_push('luz', 8.5, 4.2, 1.2, SH + 1.9, side=-3), False),
    ('luz_volta', lambda s, t: cap(s, 'Sombra planar') and s.state == 'restore', 7.0, None, True),
    ('epi_praca', lambda s, t: s.state == 'epilogue' and cap(s, 'Planícia restaurada'), 7.0,
     dolly((-4, 2.0, -12), (6, 9, -18), (0, 5, 30), (0, 9, 30)), False),
    ('epi_aldeao', lambda s, t: s.state == 'epilogue' and len(s.villagers) > 0 and t > 362, 5.0, villager_track, False),
    ('epi_fogos', lambda s, t: s.state == 'epilogue' and cap(s, 'Admirando'), 8.0,
     dolly((-30, 3, -6), (-22, 14, -14), (0, 10, 30), (0, 14, 30)), False),
    ('epi_final', lambda s, t: s.state == 'epilogue' and cap(s, 'Voltando à praça'), 9.0,
     dolly((-58, 26, -46), (-42, 44, -40), (0, 0, 40), (0, 0, 46)), False),
]
if ONLY:
    TAKES = [t for t in TAKES if t[0] in ONLY]

FF = imageio_ffmpeg.get_ffmpeg_exe()
dt = 1 / 60
step = 0
pending = list(TAKES)
cur = None          # (nome, t0, dur, cam, gamecam, proc)
t0real = time.perf_counter()
tf9 = 0.0


def draw_take(cam, gamecam, k):
    gamecam = gamecam is True
    s = sc
    hud, lab = s.draw_hud, s.draw_labels
    s.draw_hud = lambda surf: None
    s.draw_labels = lambda surf: None
    rit = s.ritual
    saved = (s.pos.copy(), s.yaw, s.pitch)
    if gamecam:
        if rit is not None:
            dui = rit.draw_ui
            rit.draw_ui = lambda surf: None
    else:
        s.ritual = None
        e, c = cam(k, s)
        f = np.asarray(c, float) - np.asarray(e, float)
        f /= max(1e-6, np.linalg.norm(f))
        s.pos = np.asarray(e, float)
        s.yaw = math.degrees(math.atan2(f[0], f[2]))
        s.pitch = math.degrees(math.asin(max(-1, min(1, f[1]))))
    g.screen.fill((0, 0, 0))
    s.on_draw(g.screen)
    s.draw_hud, s.draw_labels = hud, lab
    if gamecam:
        if rit is not None:
            rit.draw_ui = dui
    else:
        s.ritual = rit
        s.pos, s.yaw, s.pitch = saved


while SIM[0] < 60 * 12:
    pygame.event.pump()
    if g._fade_dir == 0:
        if cur is not None and cur[4] == 'hold':
            g.driver.pressed.clear(); g.driver.buttons = (0, 0, 0)
        else:
            g.driver.update(dt)
        g.scene.update(dt)
    else:
        g._fade += g._fade_dir * dt * 3.0
        if g._fade_dir > 0 and g._fade >= 1:
            g._fade = 1; g.scene = g._next(g); g._next = None; g._fade_dir = -1
        elif g._fade_dir < 0 and g._fade <= 0:
            g._fade = 0; g._fade_dir = 0
    SIM[0] += dt
    tf9 += dt
    step += 1
    if g.scene is not sc:
        break
    if cur is None and pending:
        for i, tk in enumerate(pending):
            if tk[1](sc, tf9):
                name, _, dur, cam, gamecam = tk
                path = os.path.join(OUTD, f'cine_{name}.mp4')
                proc = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                                         '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14',
                                         '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
                cur = [name, tf9, dur, cam, gamecam, proc]
                print(f'[{tf9:6.1f}s] tomada {name} ({sc.state})', flush=True)
                pending.pop(i)
                break
    if cur is not None and step % 2 == 0:
        name, ts, dur, cam, gamecam, proc = cur
        k = (tf9 - ts) / dur
        draw_take(cam, gamecam, min(1.0, k))
        proc.stdin.write(pygame.image.tostring(g.screen, 'RGB'))
        if k >= 1.0:
            proc.stdin.close(); proc.wait()
            print(f'   ok {name}  ({time.perf_counter() - t0real:.0f}s reais)', flush=True)
            cur = None
    if not pending and cur is None:
        break
if cur is not None:
    cur[5].stdin.close(); cur[5].wait()
print('faltaram:', [t[0] for t in pending])
