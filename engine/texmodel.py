"""Modelos TEXTURIZADOS (árvores e arbustos da Planícia transcendida), gerados por tools/bake_realista.py.

Cada .npz em assets/models/realista tem, por parte (material): posições, normais por vértice, coordenadas
de textura, triângulos, cor do material, se é folhagem recortada por alfa e o nome do .png da textura.
Só a renderização na GPU (engine/render_gpu.py) desenha estes modelos.
"""
import os

import numpy as np
import pygame

from .assets import ASSETS

DIR = os.path.join(ASSETS, 'models', 'realista')
_cache, _images = {}, {}


def exists():
    return os.path.isdir(DIR)


def _image(name):
    if name not in _images:
        _images[name] = pygame.image.load(os.path.join(DIR, name)).convert_alpha() \
            if pygame.display.get_surface() else pygame.image.load(os.path.join(DIR, name))
    return _images[name]


def load(name):
    """-> (partes, raio no chão). O modelo tem altura 1 e a base em y = 0, centrada no tronco."""
    if name in _cache:
        return _cache[name]
    d = np.load(os.path.join(DIR, name + '.npz'))
    parts = []
    for i in range(int(d['nparts'])):
        tex = str(d[f'p{i}_tex'])
        ao = d[f'p{i}_ao'] if f'p{i}_ao' in d else np.ones(len(d[f'p{i}_pos']), np.float32)
        parts.append({'pos': d[f'p{i}_pos'], 'nrm': d[f'p{i}_nrm'], 'uv': d[f'p{i}_uv'], 'idx': d[f'p{i}_idx'], 'ao': ao,
                      'col': d[f'p{i}_col'], 'alpha': bool(int(d[f'p{i}_alpha'])),
                      'tex': _image(tex) if tex else None, 'texname': tex})
    _cache[name] = (parts, float(d['radius']))
    return _cache[name]
