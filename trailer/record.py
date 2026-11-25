"""Grava a demo automática do jogo direto dos quadros do pygame (sem gravador de tela).

python record.py <proj> <saida.mp4> <log.json> [fase|menu] [max_min]
Simula com dt = 1/60 e grava um quadro a cada 2 passos (30 fps), sem a legenda da demo.
"""
import os, sys, json, subprocess, time
os.environ['SDL_VIDEODRIVER'] = 'dummy'; os.environ['SDL_AUDIODRIVER'] = 'dummy'
PROJ, OUT, LOG = sys.argv[1], sys.argv[2], sys.argv[3]
START = sys.argv[4] if len(sys.argv) > 4 else 'menu'
MAXMIN = float(sys.argv[5]) if len(sys.argv) > 5 else 40
sys.path.insert(0, PROJ); os.chdir(PROJ)
import imageio_ffmpeg
import pygame

SIM = [0.0]
pygame.time.get_ticks = lambda: int(SIM[0] * 1000)

from engine.core import Game, W, H
from engine.autoplay import Driver
from engine.ui import C
from scenes import menu, PHASES

g = Game()
g.driver = Driver(g)
if START == 'menu':
    g.goto(lambda gg: menu.Menu(gg), instant=True)
else:
    i = int(START) - 1
    g.goto(lambda gg: PHASES[i](gg), instant=True)

ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                       '-s', f'{W}x{H}', '-r', '30', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16',
                       '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)


def draw_cursor(surf, d):
    for x, y, t in d.ripples:
        pygame.draw.circle(surf, C['gold'], (x, y), int(8 + 50 * t), 2)
    x, y = d.cursor
    pts = [(x, y), (x, y + 22), (x + 6, y + 17), (x + 11, y + 27), (x + 15, y + 25), (x + 10, y + 15), (x + 17, y + 15)]
    pygame.draw.polygon(surf, (20, 14, 6), [(px + 2, py + 2) for px, py in pts])
    pygame.draw.polygon(surf, C['gold'], pts)
    pygame.draw.polygon(surf, (60, 40, 10), pts, 1)


dt = 1 / 60
step, frame = 0, 0
log, last, cap, st = [], None, None, None
t0 = time.perf_counter()
while SIM[0] < MAXMIN * 60:
    pygame.event.pump()
    if g._fade_dir == 0:
        g.driver.update(dt)
        g.scene.update(dt)
    else:
        g._fade += g._fade_dir * dt * 3.0
        if g._fade_dir > 0 and g._fade >= 1:
            g._fade = 1; g.scene = g._next(g); g._next = None; g._fade_dir = -1
        elif g._fade_dir < 0 and g._fade <= 0:
            g._fade = 0; g._fade_dir = 0
    SIM[0] += dt
    step += 1
    name = type(g.scene).__name__
    s_now = str(getattr(g.scene, 'state', ''))
    if name != last or g.driver.caption != cap or s_now != st:
        last, cap, st = name, g.driver.caption, s_now
        log.append({'t': round(frame / 30, 2), 'scene': name, 'state': s_now, 'caption': cap})
    if step % 2 == 0:
        g.scene.draw(g.screen)
        if g._fade > 0:
            s = pygame.Surface((W, H)); s.fill((0, 0, 0)); s.set_alpha(int(255 * g._fade)); g.screen.blit(s, (0, 0))
        if name not in ('Fase9', 'Intro', 'Menu'):
            draw_cursor(g.screen, g.driver)
        ff.stdin.write(pygame.image.tostring(g.screen, 'RGB'))
        frame += 1
        if frame % 1800 == 0:
            print(f'{frame / 30 / 60:.1f} min de vídeo, cena {name}, {time.perf_counter() - t0:.0f}s reais', flush=True)
    if g.driver.finished or (START != 'menu' and name in ('Menu', 'Ending') and SIM[0] > 5):
        break
    if START == 'menu' and name == 'Menu' and SIM[0] > 60 and any(e['scene'] == 'Fase9' for e in log):
        break
ff.stdin.close(); ff.wait()
json.dump(log, open(LOG, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
print('FIM', frame, 'quadros', f'{time.perf_counter() - t0:.0f}s reais')
