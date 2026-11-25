"""runes.py - Título que começa escrito em runas e se "decifra" letra a letra.

As 24 runas do Futhark antigo são definidas como polilinhas num quadrado
unitário (x, y em 0..1, y para baixo) e desenhadas com pygame.draw.lines.
O brilho é um desfoque barato: desenha grosso numa superfície, reduz com
smoothscale e amplia de volta (filtro passa-baixa), somando por cima (BLEND_ADD).

Linha do tempo de cada letra:
  runas sorteadas trocando rápido -> flash -> letra latina (dourada)
Depois de formado, de vez em quando uma letra "falha" e volta a ser runa
por um instante.
"""
import math
import random

import numpy as np
import pygame

from .assets import font
from . import audio

FUTHARK = [
    [[(.2, 1), (.2, 0)], [(.2, .45), (.8, .1)], [(.2, .75), (.8, .4)]],                 # fehu
    [[(.2, 1), (.2, 0), (.8, .35), (.8, 1)]],                                            # uruz
    [[(.25, 0), (.25, 1)], [(.25, .25), (.75, .5), (.25, .75)]],                         # thurisaz
    [[(.25, 0), (.25, 1)], [(.25, 0), (.75, .3)], [(.25, .3), (.75, .6)]],               # ansuz
    [[(.25, 1), (.25, 0), (.75, .25), (.25, .5), (.75, 1)]],                             # raido
    [[(.75, .1), (.25, .5), (.75, .9)]],                                                 # kaunan
    [[(.15, 0), (.85, 1)], [(.85, 0), (.15, 1)]],                                        # gebo
    [[(.25, 1), (.25, 0), (.75, .25), (.25, .5)]],                                       # wunjo
    [[(.2, 0), (.2, 1)], [(.8, 0), (.8, 1)], [(.2, .35), (.8, .65)]],                    # hagalaz
    [[(.5, 0), (.5, 1)], [(.22, .32), (.78, .62)]],                                      # naudiz
    [[(.5, 0), (.5, 1)]],                                                                # isaz
    [[(.45, .05), (.15, .3), (.45, .55)], [(.55, .45), (.85, .7), (.55, .95)]],          # jera
    [[(.8, .25), (.5, 0), (.5, 1), (.2, .75)]],                                          # eihwaz
    [[(.8, .05), (.3, .3), (.3, .7), (.8, .95)], [(.3, .3), (.55, .5), (.3, .7)]],       # perthro
    [[(.5, 0), (.5, 1)], [(.15, 0), (.5, .4), (.85, 0)]],                                # algiz
    [[(.7, 0), (.3, .35), (.7, .65), (.3, 1)]],                                          # sowilo
    [[(.5, 0), (.5, 1)], [(.15, .35), (.5, 0), (.85, .35)]],                             # tiwaz
    [[(.25, 0), (.25, 1)], [(.25, 0), (.75, .25), (.25, .5), (.75, .75), (.25, 1)]],     # berkanan
    [[(.2, 1), (.2, 0), (.5, .35), (.8, 0), (.8, 1)]],                                   # ehwaz
    [[(.2, 1), (.2, 0), (.8, .5)], [(.8, 1), (.8, 0), (.2, .5)]],                        # mannaz
    [[(.3, 1), (.3, 0), (.75, .3)]],                                                     # laguz
    [[(.5, .15), (.8, .5), (.5, .85), (.2, .5), (.5, .15)]],                             # ingwaz
    [[(.15, 0), (.15, 1), (.85, 0), (.85, 1), (.15, 0)]],                                # dagaz
    [[(.2, 1), (.75, .45), (.5, .1), (.25, .45), (.8, 1)]],                              # othala
]

RUNE_COL = (150, 215, 255)
RUNE_GLOW = (60, 120, 255)
GLOW_GOLD = (255, 150, 40)


def _blur(surf, k=4):
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (max(1, w // k), max(1, h // k)))
    return pygame.transform.smoothscale(small, (w, h))


def _glow(base, color):
    """Versão borrada e colorida de uma silhueta (base = superfície com alfa).
    Usa só o alfa da base e grava a cor já pré-multiplicada (RGB = cor * alfa),
    assim o blend aditivo não "vaza" nas áreas transparentes."""
    a = pygame.surfarray.array_alpha(base).astype(np.float32) / 255.0
    g = pygame.Surface(base.get_size(), pygame.SRCALPHA)
    px = pygame.surfarray.pixels3d(g)
    px[...] = (a[..., None] * np.array(color, np.float32)).astype(np.uint8)
    del px
    pa = pygame.surfarray.pixels_alpha(g)
    pa[...] = (a * 255).astype(np.uint8)
    del pa
    return _blur(_blur(g, 3), 2)


def rune_sprite(idx, hgt, thick):
    """Runa idx com brilho, numa superfície quadrada com margem."""
    pad = hgt // 3
    w = int(hgt * 0.6) + 2 * pad
    h = hgt + 2 * pad
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    lines = pygame.Surface((w, h), pygame.SRCALPHA)
    thicklines = pygame.Surface((w, h), pygame.SRCALPHA)
    for poly in FUTHARK[idx]:
        pts = [(pad + x * hgt * 0.6, pad + y * hgt) for x, y in poly]
        pygame.draw.lines(thicklines, (255, 255, 255), False, pts, thick * 3)
        pygame.draw.lines(lines, RUNE_COL, False, pts, thick)
        for p in pts:                                    # juntas arredondadas
            pygame.draw.circle(lines, RUNE_COL, p, thick // 2)
    glow = _glow(thicklines, RUNE_GLOW)
    glow.fill((255, 255, 255, 150), special_flags=pygame.BLEND_RGBA_MULT)   # halo mais translúcido
    out.blit(glow, (0, 0))
    out.blit(lines, (0, 0))
    return out


class RuneTitle:
    def __init__(self, s, center, size=84, color=(246, 204, 92), start_delay=0.35):
        self.s = s
        self.center = center
        self.size = size
        self.color = color
        f = font(size)
        tw, th = f.size(s)
        x0 = center[0] - tw // 2
        self.rect = pygame.Rect(x0, center[1] - th // 2, tw, th)
        cap = int(size * 0.62)                       # altura das maiúsculas (aprox.)
        thick = max(3, size // 14)
        self.runes = [rune_sprite(i, cap, thick) for i in range(len(FUTHARK))]
        self.letters = []
        for i, ch in enumerate(s):
            x = x0 + f.size(s[:i])[0]
            w = f.size(ch)[0]
            if ch == ' ':
                self.letters.append(None)
                continue
            img = f.render(ch, True, color)
            sh = f.render(ch, True, (0, 0, 0))
            pad = size // 3
            base = pygame.Surface((img.get_width() + 2 * pad, img.get_height() + 2 * pad), pygame.SRCALPHA)
            base.blit(img, (pad, pad))
            glow = _glow(base, GLOW_GOLD)
            self.letters.append({'img': img, 'sh': sh, 'glow': glow, 'pad': pad,
                                 'pos': (x, self.rect.y), 'cx': x + w / 2})
        self.start_delay = start_delay
        self.restart()

    # ------------------------------------------------------------------ estado
    def restart(self):
        self.t = -self.start_delay
        n = len(self.s)
        self.reveal = [1.3 + i * 0.13 + random.uniform(-0.04, 0.06) for i in range(n)]
        self.cur = [random.randrange(len(FUTHARK)) for _ in range(n)]
        self.next_swap = [random.uniform(0.05, 0.12) for _ in range(n)]
        self.played = [False] * n
        self.done_t = max(self.reveal) + 0.3
        self.chimed = False
        self.glitch = {}                          # índice -> instante em que volta a ser letra
        self.next_glitch = self.done_t + random.uniform(3, 6)

    def finish(self):
        """Pula a animação: o título aparece já formado (sem tocar os sons)."""
        self.t = max(self.t, self.done_t + 1.0)
        self.played = [True] * len(self.s)
        self.chimed = True
        self.next_glitch = self.t + random.uniform(3, 6)

    @property
    def formed(self):
        """0..1: quanto o título já se formou (usado para revelar o subtítulo)."""
        return max(0.0, min(1.0, (self.t - self.done_t + 0.3) / 0.8))

    def update(self, dt):
        self.t += dt
        if self.t < 0:
            return
        for i in range(len(self.s)):
            if self.letters[i] is None:
                continue
            scrambling = self.t < self.reveal[i] or i in self.glitch
            if scrambling:
                self.next_swap[i] -= dt
                if self.next_swap[i] <= 0:
                    # troca mais devagar perto da revelação ("procurando" a letra certa)
                    left = self.reveal[i] - self.t
                    slow = 0.06 if left > 0.5 else 0.11
                    self.next_swap[i] = random.uniform(slow, slow * 1.6)
                    self.cur[i] = (self.cur[i] + random.randrange(1, len(FUTHARK))) % len(FUTHARK)
            if not self.played[i] and self.t >= self.reveal[i]:
                self.played[i] = True
                audio.sfx('ui_type', 0.8)
        if not self.chimed and self.t >= self.done_t - 0.2:
            self.chimed = True
            audio.sfx('magic_chime', 0.7)
        # falhas ocasionais depois de formado
        for i, end in list(self.glitch.items()):
            if self.t >= end:
                del self.glitch[i]
                self.reveal[i] = self.t
        if self.t >= self.next_glitch:
            cand = [i for i, L in enumerate(self.letters) if L is not None and i not in self.glitch]
            for i in random.sample(cand, k=min(len(cand), random.choice((1, 1, 2)))):
                self.glitch[i] = self.t + random.uniform(0.35, 0.6)
            self.next_glitch = self.t + random.uniform(4, 8)

    def hit(self, pos):
        return self.rect.inflate(20, 20).collidepoint(pos)

    # ----------------------------------------------------------------- desenho
    def draw(self, surf):
        if self.t < 0:
            return
        fade_in = min(1.0, self.t / 0.5)
        cy = self.rect.y + self.rect.h * 0.52
        for i, L in enumerate(self.letters):
            if L is None:
                continue
            if i in self.glitch:
                k = 0.0                                  # 0 = runa, 1 = letra
            else:
                k = max(0.0, min(1.0, (self.t - self.reveal[i]) / 0.22))
            # runa
            if k < 1:
                r = self.runes[self.cur[i]]
                a = int(255 * fade_in * (1 - k) * (0.85 + 0.15 * math.sin(self.t * 23 + i * 1.7)))
                r.set_alpha(a)
                jy = math.sin(self.t * 3 + i) * 3
                surf.blit(r, r.get_rect(center=(L['cx'], cy + jy)))
            # letra
            if k > 0:
                x, y = L['pos']
                img, sh = L['img'], L['sh']
                sh.set_alpha(int(255 * k))
                img.set_alpha(int(255 * k))
                surf.blit(sh, (x + 3, y + 3))
                surf.blit(img, (x, y))
                # flash dourado na hora em que a letra aparece, depois um brilho suave que pulsa
                flash = max(0.0, 1 - (self.t - self.reveal[i]) / 0.7) if i not in self.glitch else 0
                calm = 0.25 + 0.12 * math.sin(self.t * 1.6 - i * 0.45)
                # BLEND_ADD ignora o alfa da superfície: a intensidade vai multiplicando o RGB
                a = int(255 * min(1.0, k * (calm + 1.4 * flash)))
                g = L['glow'].copy()
                g.fill((a, a, a), special_flags=pygame.BLEND_RGB_MULT)
                p = L['pad']
                surf.blit(g, (x - p, y - p), special_flags=pygame.BLEND_ADD)
