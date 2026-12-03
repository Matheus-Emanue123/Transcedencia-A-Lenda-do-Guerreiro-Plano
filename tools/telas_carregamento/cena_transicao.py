"""Tela 2 - Transição para o 3D: o Limiar. Uma trilha de pedras sobe até um portal monumental de colunas antigas;
de dentro dele sai uma luz que rasga a névoa, e as pedras do caminho flutuam em direção a ela, como se o mundo
estivesse ganhando profundidade. Não mostra nenhum lugar específico do jogo.

    blender -b -P tools/telas_carregamento/cena_transicao.py [-- rapido]
"""
import bpy, os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K
from mathutils import Vector

K.limpar()
sc = K.render_cfg(amostras=320)
K.mundo_hdri(os.path.join(K.TEX, 'src_polyhaven', 'kloofendal_48d_partly_cloudy_puresky_4k.jpg'), forca=0.22,
             rot=math.radians(20), tom=(0.42, 0.52, 0.68))
K.sol(elev=24, azim=-120, forca=0.9, cor=(0.62, 0.72, 1.0), angulo=3)          # luar frio de lado

DB = os.path.join(K.RAIZ, 'design', 'blender')
pecas = K.anexar(os.path.join(DB, 'limbo_templo.blend'),
                 {'limbo_coluna_base', 'limbo_coluna_tambor', 'limbo_coluna_quebrado', 'limbo_coluna_capitel', 'limbo_viga'})
MK = os.path.join(K.SRC, 'megakit')
rr = random.Random(21)

# --- chão: encosta pedregosa que sobe suavemente até o portal (y = 40)
GY = 40.0
def subida(x, y):
    return 3.0 * max(0.0, min(1.0, (y + 10) / (GY + 10))) + 0.012 * x * x
rmat = K.mat_rocha('Chao', cor1=(0.10, 0.10, 0.11), cor2=(0.36, 0.36, 0.38), musgo=(0.16, 0.22, 0.10), escala=0.5)
chao = K.terreno(220, 260, 1.4, 0.07, rmat, loc=(0, 50, 0), deform=subida, semente=4)
ZG = K.altura_em(chao, 0, GY)

# --- o portal: duas colunas altas e a viga, mármore antigo
S = 1.5
def coluna(x, n=5):
    z = ZG
    K.duplicar_visivel(pecas['limbo_coluna_base'], (x, GY, z), (0, 0, 0), S); z += 0.7 * S
    for k in range(n):
        K.duplicar_visivel(pecas['limbo_coluna_tambor'], (x, GY, z), (0, 0, k * 31), S); z += 1.6 * S
    K.duplicar_visivel(pecas['limbo_coluna_capitel'], (x, GY, z), (0, 0, 0), S)
    return z + 0.8 * S
topo = coluna(-5.2); coluna(5.2)
vg = K.duplicar_visivel(pecas['limbo_viga'], (0, GY, topo), (0, 0, 0), S); vg.scale = (12.5, S, S)
# a luz dentro do portal
luz = K.mat_cor('Portal', (1, 1, 1), emis=(1.0, 0.86, 0.62), forca_emis=7)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, GY + 0.2, ZG + (topo - ZG) / 2))
pl = bpy.context.object; pl.scale = (8.6, topo - ZG, 1); pl.rotation_euler = (math.pi / 2, 0, 0)
pl.data.materials.append(luz); pl.visible_shadow = False
ar = bpy.data.lights.new('LuzPortal', 'AREA'); ar.shape = 'RECTANGLE'; ar.size = 8; ar.size_y = topo - ZG
ar.energy = 9000; ar.color = (1.0, 0.82, 0.58)
ao = bpy.data.objects.new('LuzPortal', ar); bpy.context.collection.objects.link(ao)
ao.location = (0, GY - 0.3, ZG + (topo - ZG) / 2); ao.rotation_euler = (-math.pi / 2, 0, 0)    # aponta para -Y (câmera)
K.luz_ponto((0, GY + 6, ZG + 6), 2000, (1.0, 0.85, 0.6), raio=3)                                 # brilho atrás

# --- trilha de lajes até o portal
lajes = [K.importar(os.path.join(MK, f), nome='Laje') for f in ('RockPath_Square_Wide.gltf', 'RockPath_Square_Thin.gltf',
                                                                    'RockPath_Round_Wide.gltf', 'RockPath_Square_Small_2.gltf')]
y = -14.0
while y < GY - 2:
    for x in (-1.2, 1.2):
        xx = x + rr.uniform(-0.4, 0.4)
        K.duplicar(rr.choice(lajes), (xx, y, K.altura_em(chao, xx, y) - 0.05), rr.uniform(0, 360), rr.uniform(1.0, 1.4))
    y += rr.uniform(1.6, 2.2)

# --- pedras que se soltam do chão e sobem em direção à luz
pmat = K.mat_rocha('Pedra', cor1=(0.12, 0.12, 0.13), cor2=(0.45, 0.44, 0.44), escala=1.2)
for i in range(46):
    t = rr.random()
    y = -4 + t * (GY + 2)
    x = rr.uniform(-10, 10) * (1 - 0.5 * t)
    z = K.altura_em(chao, x, y) + 0.4 + t * t * rr.uniform(3, 14)
    K.rocha((x, y, z), rr.uniform(0.15, 0.7) * (1.2 - 0.5 * t), (1, 1, rr.uniform(0.6, 1)), pmat, semente=50 + i, sub=3)

# --- moldura: rochas grandes e árvores mortas nos lados
for i, (x, y, r) in enumerate([(-15, 8, 4), (-22, 22, 6), (16, 6, 3.5), (24, 24, 7), (-11, -6, 1.8), (12, -8, 2.4), (-30, 45, 9), (32, 48, 10)]):
    K.rocha((x, y, K.altura_em(chao, x, y) - r * 0.3), r, (1.1, 1, 0.9), rmat, semente=i)
mortas = [K.importar(os.path.join(MK, f'DeadTree_{i}.gltf'), nome=f'Morta{i}') for i in (1, 2, 4, 5)]
for j, (x, y, s) in enumerate([(-13, 2, 1.1), (-19, 16, 1.4), (14, 0, 1.0), (21, 15, 1.3), (-9, 28, 0.9), (10, 30, 0.9)]):
    K.duplicar(mortas[j % 4], (x, y, K.altura_em(chao, x, y) - 0.3), rr.uniform(0, 360), s)
for o in mortas + lajes:
    o.hide_render = True
    for ch in o.children_recursive:
        ch.hide_render = True
K.tapete(chao, [os.path.join(MK, f) for f in ('Grass_Wispy_Tall.gltf', 'Grass_Wispy_Short.gltf', 'Fern_1.gltf')], 40000,
         escala=(0.10, 0.26), semente=8, peso=lambda x, y: 1.0 if (abs(x) > 2.4 and abs(x) < 26 and -16 < y < GY) else 0.0, nome='Capim')

# --- névoa baixa (os raios do portal aparecem nela)
K.nevoa((0, 40, 10), (200, 200, 60), densidade=0.004, cor=(0.85, 0.88, 1.0), altura=6, z0=0, anisotropia=0.6)
K.nevoa((0, 100, 40), (600, 600, 160), densidade=0.0006, cor=(0.8, 0.85, 1.0), anisotropia=0.5)

K.camera((0.6, -21, 2.2), (0, GY, ZG + 8.5), lente=32)
K.renderizar('transicao')
