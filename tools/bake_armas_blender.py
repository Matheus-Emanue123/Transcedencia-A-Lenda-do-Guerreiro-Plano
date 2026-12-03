"""
bake_armas_blender.py - Armas dos deuses e peças do templo do Limbo, modeladas no Blender -> modelos do jogo.

Uso (a partir da raiz do projeto):
    python tools/bake_armas_blender.py

As cinco armas foram modeladas no Blender (cena design/blender/armas_dos_deuses.blend) seguindo a ficha
design/deuses_design.html. De lá cada arma foi exportada para assets/models/src/limbo/blender/<nome>.npz:
vértices já com y para cima, triângulos e uma cor sRGB por face (a cor dos degradês dos materiais no centro
de cada face). Este script:

1. SOLDA os vértices repetidos (o Blender exporta cada peça separada; vértices na mesma posição viram um só);
2. SIMPLIFICA a malha por colapso de arestas com erro quádrico (engine/model.simplify_qem) em dois níveis de
   detalhe, como as outras peças do jogo;
3. NORMALIZA (centro no plano XZ, base em y = 0, altura 1) e grava no formato de engine/model.save_npz.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import model as MDL  # noqa: E402

SRC = os.path.join(ROOT, 'assets/models/src/limbo/blender')
# nome, faces hi, faces lo
ARMAS = [
    ('arma_origo', 900, 260),      # Cetro da Centelha (Origo)
    ('arma_lineia', 700, 220),     # Arco do Horizonte (Lineia)
    ('arma_croma', 500, 160),      # Pincel (Croma)
    ('arma_prisma', 4, 4),         # Prisma (Croma): o tetraedro
    ('arma_bezia', 700, 220),      # Adaga Dupla Curva (Bézia)
    ('arma_lumen', 900, 260),      # Espada Solar (Lúmen)
]
# peças do templo do Limbo (cena design/blender/limbo_templo.blend), em METROS: não são normalizadas
PECAS = [
    ('limbo_coluna_base', 160, 60),        # plinto + toro + aro dourado
    ('limbo_coluna_tambor', 200, 90),      # tambor estriado (16 caneluras), 1,6 m
    ('limbo_coluna_quebrado', 200, 90),    # tambor com o topo partido
    ('limbo_coluna_capitel', 260, 100),    # capitel com aro e ábaco
    ('limbo_viga', 48, 48),                # viga de comprimento 1 (esticada no jogo) com faixa dourada
    ('limbo_altar', 500, 180),             # altar de mármore; as gemas (magenta) ganham a cor do deus no jogo
]


def soldar(v, f):
    """Vértices na mesma posição (arredondada) viram um só; faces degeneradas saem."""
    _, first, inv = np.unique(np.round(v, 5), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    faces = [tuple(int(inv[i]) for i in t) for t in f]
    keep = [k for k, t in enumerate(faces) if len(set(t)) == 3]
    return v[first], faces, keep


def bake(nome, hi, lo, normalizar=True):
    d = np.load(os.path.join(SRC, nome + '.npz'))
    v, faces, keep = soldar(d['v'], d['f'])
    cols = [tuple(int(x) for x in d['c'][k]) for k in keep]
    faces = [faces[k] for k in keep]
    if normalizar:
        v = MDL.normalize(v, height=1.0)
    vh, fh, ch = MDL.simplify_qem(v, faces, cols, hi)
    vl, fl, cl = MDL.simplify_qem(v, faces, cols, lo)
    MDL.save_npz(os.path.join(ROOT, 'assets/models', nome + '.npz'), vh, fh, ch, vl, fl, cl)
    print(f'{nome}: {len(faces)} faces -> hi {len(fh)}, lo {len(fl)}')


if __name__ == '__main__':
    so = sys.argv[1:]
    for nome, hi, lo in ARMAS:
        if not so or nome in so:
            bake(nome, hi, lo)
    for nome, hi, lo in PECAS:
        if not so or nome in so:
            bake(nome, hi, lo, normalizar=False)
