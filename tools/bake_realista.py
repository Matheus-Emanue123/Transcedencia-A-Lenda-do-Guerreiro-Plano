"""bake_realista.py - árvores e arbustos TEXTURIZADOS da Planícia "transcendida" (Fase IX, depois do Limbo).

Modelos baixados do Poly Pizza (Quaternius, CC0), originais em assets/models/src/realista/*.glb. Diferente dos
modelos do resto do jogo (cor por face), estes têm folhagem em texturas recortadas: cada folha é um polígono
com uma imagem de folhas com transparência (alfa), recortada no fragment shader (engine/render_gpu.py).

Para cada malha do arquivo (cada variante de árvore) gera assets/models/realista/<nome>_<i>.npz com, por parte
(primitiva/material): posições, normais por vértice, coordenadas de textura (u, v) e triângulos; e salva as
texturas de cor em assets/models/realista/<material>.png. A malha é girada e escalada como no arquivo (sem a
translação, que só as espalhava lado a lado), apoiada no chão (y = 0), centrada no tronco e com altura 1.

python tools/bake_realista.py
"""
import io
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from bake_gltf import GLB, quat_to_mat          # noqa: E402

SRC = os.path.join(ROOT, 'assets/models/src/realista')
DST = os.path.join(ROOT, 'assets/models/realista')

# arquivo -> prefixo das variantes
FILES = [('birch', 'betula'), ('maple', 'bordo'), ('trees', 'arvore'), ('autumn', 'outono'), ('pines', 'pinheiros'),
         ('bushes', 'arbusto'), ('bush_flowers', 'arbusto_flor')]


def node_matrix(n):
    M = np.eye(4)
    if 'matrix' in n:
        M = np.array(n['matrix'], dtype=float).reshape(4, 4).T
        M[:3, 3] = 0
        return M
    R = quat_to_mat(n['rotation'])[:3, :3] if 'rotation' in n else np.eye(3)
    S = np.diag(n.get('scale', [1, 1, 1]))
    M[:3, :3] = R @ S
    return M


class GLTF(GLB):
    """glTF em texto (.gltf + .bin + imagens ao lado), com a mesma interface do leitor de .glb."""

    def __init__(self, path):
        self.dir = os.path.dirname(os.path.abspath(path))
        with open(path, encoding='utf8') as f:
            self.json = json.load(f)
        with open(os.path.join(self.dir, self.json['buffers'][0]['uri']), 'rb') as f:
            self.bin = f.read()
        self.nodes = self.json['nodes']


MAXTEX = 512


def save_image(g, img, name):
    os.makedirs(DST, exist_ok=True)
    path = os.path.join(DST, name + '.png')
    if os.path.exists(path):
        return name + '.png'
    import pygame
    if 'uri' in img:
        surf = pygame.image.load(os.path.join(g.dir, img['uri']))
    else:
        bv = g.json['bufferViews'][img['bufferView']]
        data = g.bin[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        surf = pygame.image.load(io.BytesIO(data), img.get('name', 'x.png'))
    w, h = surf.get_size()
    if max(w, h) > MAXTEX:                    # limite de resolução das texturas (memória da GPU)
        k = MAXTEX / max(w, h)
        surf = pygame.transform.smoothscale(surf, (int(w * k), int(h * k)))
    pygame.image.save(surf, path)
    return name + '.png'


def bake_file(fname, prefix, src=SRC, single=False, texpre=''):
    path = os.path.join(src, fname)
    g = GLTF(path + '.gltf') if os.path.exists(path + '.gltf') else GLB(path + '.glb')
    J = g.json
    out = []
    for node in J['nodes']:
        if 'mesh' not in node:
            continue
        M = node_matrix(node)
        mesh = J['meshes'][node['mesh']]
        parts = []
        for pr in mesh['primitives']:
            at = pr['attributes']
            pos = g.accessor(at['POSITION']) @ M[:3, :3].T
            nrm = g.accessor(at['NORMAL']) @ np.linalg.inv(M[:3, :3]).T if 'NORMAL' in at else np.zeros_like(pos)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
            uv = g.accessor(at['TEXCOORD_0']) if 'TEXCOORD_0' in at else np.zeros((len(pos), 2))
            idx = g.accessor(pr['indices']).reshape(-1, 3) if 'indices' in pr else np.arange(len(pos)).reshape(-1, 3)
            mat = J['materials'][pr['material']] if 'material' in pr else {}
            pbr = mat.get('pbrMetallicRoughness', {})
            # baseColorFactor do glTF é LINEAR; o jogo trabalha em sRGB (as texturas já são sRGB)
            col = [c ** (1 / 2.2) for c in pbr.get('baseColorFactor', [1, 1, 1, 1])[:3]]
            tex = ''
            if 'baseColorTexture' in pbr:
                img = J['images'][J['textures'][pbr['baseColorTexture']['index']]['source']]
                tname = (img.get('uri', img.get('name', 'tex')).rsplit('.', 1)[0]) if texpre else mat.get('name', 'tex')
                tex = save_image(g, img, texpre + tname)
            alpha = mat.get('alphaMode', 'OPAQUE') != 'OPAQUE'
            # COLOR_0 (MegaKit): escurece a base dos troncos e da grama - uma oclusão de ambiente já pronta
            ao = g.accessor(at['COLOR_0'])[:, :3].mean(axis=1) if 'COLOR_0' in at else np.ones(len(pos))
            if g.json['accessors'][at['COLOR_0']].get('componentType', 5126) != 5126 if 'COLOR_0' in at else False:
                ao = ao / max(1.0, ao.max())
            parts.append({'pos': pos, 'nrm': nrm, 'uv': uv, 'idx': idx, 'tex': tex, 'col': col[:3],
                          'alpha': alpha, 'name': mat.get('name', ''), 'ao': ao})
        allp = np.vstack([p['pos'] for p in parts])
        y0, y1 = allp[:, 1].min(), allp[:, 1].max()
        low = allp[allp[:, 1] < y0 + 0.06 * (y1 - y0)]            # o tronco: base do modelo
        cx, cz = low[:, 0].mean(), low[:, 2].mean()
        s = 1.0 / (y1 - y0)
        d = {}
        for i, p in enumerate(parts):
            P = (p['pos'] - (cx, y0, cz)) * s
            d[f'p{i}_pos'] = P.astype(np.float32)
            d[f'p{i}_nrm'] = p['nrm'].astype(np.float32)
            d[f'p{i}_uv'] = p['uv'].astype(np.float32)
            d[f'p{i}_ao'] = np.asarray(p['ao'], dtype=np.float32)
            d[f'p{i}_idx'] = p['idx'].astype(np.uint32)
            d[f'p{i}_col'] = np.array(p['col'], dtype=np.float32)
            d[f'p{i}_alpha'] = np.array(1 if p['alpha'] else 0)
            d[f'p{i}_tex'] = np.array(p['tex'])
            d[f'p{i}_name'] = np.array(p['name'])
        d['nparts'] = np.array(len(parts))
        d['height'] = np.array(float(y1 - y0))           # altura original (unidades do arquivo)
        allp = (allp - (cx, y0, cz)) * s
        d['radius'] = np.array(float(np.linalg.norm(allp[:, [0, 2]], axis=1).max()))
        name = prefix if single else f'{prefix}_{len(out) + 1}'
        np.savez_compressed(os.path.join(DST, name + '.npz'), **d)
        tris = sum(len(p['idx']) for p in parts)
        out.append(name)
        print(f'{name}: {tris} triângulos, {len(parts)} partes, raio {float(d["radius"]):.2f}, '
              f'{[p["name"] for p in parts]}')
    return out


if __name__ == '__main__':
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    import pygame
    pygame.init()
    pygame.display.set_mode((1, 1))
    os.makedirs(DST, exist_ok=True)
    for f, p in FILES:
        bake_file(f, p)
    # Stylized Nature MegaKit (Quaternius, CC0), versão gratuita: assets/models/src/megakit/*.gltf -> mk_<nome>
    globals()['MAXTEX'] = 1024
    mk = os.path.join(ROOT, 'assets/models/src/megakit')
    if os.path.isdir(mk):
        for f in sorted(os.listdir(mk)):
            if f.endswith('.gltf'):
                bake_file(f[:-5], 'mk_' + f[:-5].lower(), src=mk, single=True, texpre='mk_')
