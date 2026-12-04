"""
Prévias do Sir Lineu (rodar depois de modelo.py):
    blender --background design/blender/sir_lineu.blend --python tools/lineu_blender/previa.py

Renderiza com o EEVEE: frente, perfil e alguns quadros de cada animação -> design/blender/sir_lineu_*.png
"""
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'design', 'blender')
scn = bpy.context.scene
rig = bpy.data.objects['Lineu_rig']

scn.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in
                                                          bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] \
    else 'BLENDER_WORKBENCH'
scn.render.resolution_x, scn.render.resolution_y = 480, 640
scn.render.film_transparent = False
world = bpy.data.worlds.new('fundo')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.42, 0.52, 0.66, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.8
scn.world = world

sol = bpy.data.objects.new('Sol', bpy.data.lights.new('Sol', 'SUN'))
sol.data.energy = 3.5
sol.rotation_euler = (math.radians(50), 0, math.radians(-35))
scn.collection.objects.link(sol)
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
cam.data.lens = 60
scn.collection.objects.link(cam)
scn.camera = cam


def olhar(pos, alvo=(0, 0, 0.95)):
    cam.location = pos
    d = Vector(alvo) - Vector(pos)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def usar(acao, quadro):
    tr = rig.animation_data.nla_tracks
    for t in tr:
        t.mute = t.name != acao
    scn.frame_set(quadro)


def foto(nome):
    scn.render.filepath = os.path.join(OUT, f'sir_lineu_{nome}.png')
    bpy.ops.render.render(write_still=True)


usar('Idle', 1)
olhar((1.4, -4.2, 1.35))
foto('frente')
olhar((4.4, 0.0, 1.2))
foto('perfil')
olhar((-1.6, 3.8, 1.5))
foto('costas')
for q in (1, 8, 16):
    usar('Walk', q)
    olhar((4.4, -0.8, 1.2))
    foto(f'walk{q}')
usar('Run', 6)
olhar((4.4, -0.8, 1.2))
foto('run')
for nome, q in (('Crouch', 1), ('CrouchWalk', 8), ('Jump', 1)):
    usar(nome, q)
    olhar((4.4, -0.8, 1.0))
    foto(nome.lower())
usar('Cast', 8)
olhar((2.8, -3.2, 1.4))
foto('cast')
