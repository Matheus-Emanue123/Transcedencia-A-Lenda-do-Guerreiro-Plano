"""
bake_lineu.py - Sir Lineu 3D (modelado no Blender) -> assets/models/lineu_anim.npz

Uso (a partir da raiz do projeto):
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/lineu_blender/modelo.py
    python tools/bake_lineu.py

Usa o mesmo pré-cálculo dos outros personagens (tools/bake_gltf.py: skinning feito aqui, quadro a quadro) e
grava a PARTE de cada face, para a primeira pessoa da Fase IX:
    0 = quadril e pernas: desenhados nos pés do jogador, aparecem ao olhar para baixo;
    1 = cabeça: nunca aparece em primeira pessoa (a câmera está dentro dela);
    2 = braços: desenhados presos à câmera (como nos jogos em primeira pessoa), sempre no canto da tela;
    3 = tronco (peitoral): só na terceira pessoa - colado na câmera ele taparia a visão das pernas.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, ROOT)
from bake_gltf import bake  # noqa: E402

PARTES = {'cabeca': 1, 'pescoco': 1, 'coluna': 3, 'peito': 3}
for lado in 'LR':
    PARTES.update({f'braco.{lado}': 2, f'antebraco.{lado}': 2, f'mao.{lado}': 2})

if __name__ == '__main__':
    bake(os.path.join(ROOT, 'assets/models/src/lineu/sir_lineu.glb'),
         os.path.join(ROOT, 'assets/models/lineu_anim.npz'),
         fps=30, cells=14, ref='Idle', height=1.0, parts=PARTES,
         keep=['Idle', 'Walk', 'Run', 'Cast', 'Swim', 'Crouch', 'CrouchWalk', 'Jump',
               'FP_Idle', 'FP_Walk', 'FP_Run', 'FP_Cast', 'FP_Jump'])
