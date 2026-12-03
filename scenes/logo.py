"""Vinheta de abertura: a logo do jogo (o elmo do Cavaleiro Plano, metade pixel art, metade 3D) surge no
centro da tela escura, respira um instante e some; depois vem a tela de carregamento.

Qualquer tecla ou clique pula. A logo é assets/sprites/logo.png (fundo removido por tools/recortar_logo.py).
"""
import math
import os

import numpy as np
import pygame

from engine.core import Scene, W, H
from engine.assets import ASSETS

ENTRA, FICA, SAI = 0.9, 1.7, 0.7          # segundos: surgir, ficar, sumir
ALTURA = 380                               # altura da logo na tela (px, na resolução lógica 1280x720)
FUNDO = (8, 9, 16)


def carregar_logo():
    try:
        return pygame.image.load(os.path.join(ASSETS, 'sprites', 'logo.png')).convert_alpha()
    except Exception:
        return None


class Logo(Scene):
    def __init__(self, game, depois):
        super().__init__(game)
        self.depois = depois               # factory(game) da próxima cena (a tela de carregamento)
        self.t = 0.0
        self.saindo = False
        img = carregar_logo()
        self.img = None
        self.brilho = None
        self.centro = (0.0, 0.0)
        if img is not None:
            k = ALTURA / img.get_height()
            self.img = pygame.transform.smoothscale(img, (round(img.get_width() * k), ALTURA))
            # halo suave atrás do elmo: degradê radial azul-noite (queda gaussiana), centrado no centro de massa
            # da silhueta (o elmo não é simétrico dentro do quadrado da imagem)
            alfa = pygame.surfarray.array_alpha(self.img).astype(np.float32)
            xs, ys = np.arange(alfa.shape[0]), np.arange(alfa.shape[1])
            m = alfa.sum() + 1e-6
            self.centro = (float((alfa.sum(1) * xs).sum() / m) - alfa.shape[0] / 2,
                           float((alfa.sum(0) * ys).sum() / m) - alfa.shape[1] / 2)
            R = int(ALTURA * 0.95)
            g = np.arange(-R, R) / R
            d2 = g[:, None] ** 2 + g[None, :] ** 2
            a = (np.exp(-d2 * 3.2) * (d2 < 1) * 255).astype(np.uint8)
            halo = pygame.Surface((2 * R, 2 * R), pygame.SRCALPHA)
            halo.fill((60, 78, 160, 0))
            pygame.surfarray.pixels_alpha(halo)[:] = a
            self.brilho = halo

    def handle(self, e):
        if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) and self.t > 0.25:
            self.sair()

    def sair(self):
        if not self.saindo:
            self.saindo = True
            self.game.goto(self.depois)

    def update(self, dt):
        self.t += dt
        if self.t >= ENTRA + FICA + SAI:
            self.sair()

    def draw(self, surf):
        surf.fill(FUNDO)
        if self.img is None:
            return
        t = self.t
        if t < ENTRA:
            a = (t / ENTRA) ** 2 * (3 - 2 * t / ENTRA)
        elif t < ENTRA + FICA:
            a = 1.0
        else:
            u = min(1.0, (t - ENTRA - FICA) / SAI)
            a = 1.0 - u * u
        esc = 0.94 + 0.06 * min(1.0, t / (ENTRA + FICA)) ** 0.5     # aproxima devagar enquanto surge
        img = self.img
        if abs(esc - 1.0) > 1e-3:
            img = pygame.transform.smoothscale(self.img, (round(self.img.get_width() * esc), round(self.img.get_height() * esc)))
        cx, cy = W // 2, H // 2
        if self.brilho is not None:
            pulso = 0.75 + 0.25 * math.sin(t * 2.2)
            b = self.brilho.copy()
            b.set_alpha(int(255 * a * 0.6 * pulso))
            surf.blit(b, b.get_rect(center=(cx + self.centro[0] * esc, cy + self.centro[1] * esc)))
        img = img.copy()
        img.set_alpha(int(255 * a))
        surf.blit(img, img.get_rect(center=(cx, cy)))
