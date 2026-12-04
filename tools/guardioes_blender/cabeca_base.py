"""
cabeca_base.py - etapa 1 do ajuste dos rostos: mede a cabeça-base com a MESMA rede que mediu as fotos.

    blender -b --factory-startup -P tools/guardioes_blender/cabeca_base.py

Carrega o corpo realista (Human Base Meshes, CC0) com a escultura do multires aplicada, renderiza o rosto de
frente numa câmera ortográfica (cinza, luz suave) e grava a câmera. Depois, marcos_rosto.py roda na imagem
(modo 'base') e cabeca_base.py lança os 478 marcos de volta sobre a malha (raycast) em ajuste_rosto.py.
Assim cada rosto é a cabeça-base MAIS a diferença medida entre a pessoa e a base pela mesma rede: o viés da
rede (profundidade, contorno) se cancela e sobra só o que é da pessoa.
Saída: tools/guardioes_blender/marcos/base.png e base_cam.npz
"""
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(AQUI))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'estatuas_blender'))
import corpo  # noqa: E402

NIVEL = 2
RES = 1024
ORTHO = 0.30          # largura do quadro em metros
CENTRO = (0.0, 1.565)  # x, z do centro do quadro


def cena_limpa():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def corpo_base(nome='Base', nivel=NIVEL):
    o = corpo.carregar('male', nome)
    bpy.context.view_layer.objects.active = o
    m = next(m for m in o.modifiers if m.type == 'MULTIRES')
    m.levels = m.sculpt_levels = m.render_levels = min(nivel, m.total_levels)
    bpy.ops.object.modifier_apply(modifier=m.name)
    return o, corpo.OLHOS[nome]


def argila(objs, cor=(0.62, 0.6, 0.58, 1)):
    mt = bpy.data.materials.new('argila'); mt.use_nodes = True
    b = mt.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = cor; b.inputs['Roughness'].default_value = 0.6
    for o in objs:
        o.data.materials.clear(); o.data.materials.append(mt)
    return mt


def principal():
    cena_limpa()
    o, olhos = corpo_base()
    argila([o])
    mo = bpy.data.materials.new('olho'); mo.use_nodes = True
    mo.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.9, 0.9, 0.9, 1)
    for e in olhos:
        e.data.materials.clear(); e.data.materials.append(mo)
    # pupila/íris escuras: os vértices mais à frente de cada olho
    for e in olhos:
        P = np.array([v.co[:] for v in e.data.vertices])
        mi = bpy.data.materials.new('iris'); mi.use_nodes = True
        mi.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.12, 0.08, 0.05, 1)
        e.data.materials.append(mi)
        frente = P[:, 1].min()
        for p in e.data.polygons:
            if np.mean([P[i, 1] for i in p.vertices]) < frente + 0.0035:
                p.material_index = 1
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.film_transparent = False
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.35, 0.33, 0.3, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = ORTHO
    cam.location = (CENTRO[0], -1.0, CENTRO[1]); cam.rotation_euler = (np.pi / 2, 0, 0)
    for loc, en in (((0.6, -1.2, 1.9), 600), ((-0.7, -1.0, 1.6), 300)):
        l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT'))
        l.data.energy = en; l.location = loc; sc.collection.objects.link(l)
    os.makedirs(os.path.join(AQUI, 'marcos'), exist_ok=True)
    sc.render.filepath = os.path.join(AQUI, 'marcos', 'base.png')
    bpy.ops.render.render(write_still=True)
    np.savez(os.path.join(AQUI, 'marcos', 'base_cam.npz'), res=RES, ortho=ORTHO, centro=np.array(CENTRO))
    print('BASE OK')


if __name__ == '__main__':
    principal()
