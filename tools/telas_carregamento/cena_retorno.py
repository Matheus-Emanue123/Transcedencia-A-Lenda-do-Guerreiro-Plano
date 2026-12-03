"""Tela 4 - Retorno a Planícia: as estátuas íntegras dos cinco deuses num círculo de pedra no alto de uma
colina, ao nascer do sol, com o vale de Planícia coberto de névoa atrás.

    blender -b design/blender/estatuas_deuses.blend -P tools/telas_carregamento/cena_retorno.py [-- rapido]
"""
import bpy, os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K
from mathutils import Vector, Matrix

# --- só as estátuas íntegras (com plinto) ficam
manter = set()
for c in bpy.data.collections:
    if c.name.endswith('_Integra'):
        manter |= set(c.all_objects)
for o in list(bpy.data.objects):
    if o not in manter:
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if not c.name.endswith('_Integra') and not c.all_objects:
        bpy.data.collections.remove(c)

ESPACO, PAR = 7.0, 1.55
ORDEM = {'Lineia': -2, 'Croma': -1, 'Origo': 0, 'Bezia': 1, 'Lumen': 2}   # posição no arco
IDX = {'Origo': 0, 'Lineia': 1, 'Croma': 2, 'Bezia': 3, 'Lumen': 4}       # posição na cena original
CEN, R, PASSO = Vector((0, -7.0, 0)), 12.5, 17.0
for nome, k in ORDEM.items():
    col = bpy.data.collections[f'{nome}_Integra']
    c0 = Vector(((IDX[nome] - 2) * ESPACO - PAR, 0, 0))
    th = math.radians(k * PASSO)
    p = CEN + Vector((math.sin(th), math.cos(th), 0)) * R
    M = Matrix.Translation(p) @ Matrix.Rotation(-th, 4, 'Z') @ Matrix.Translation(-c0)
    for o in col.all_objects:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world

sc = K.render_cfg(amostras=320)

# --- céu, sol baixo atrás das estátuas (contraluz) e névoa de vale
K.mundo_hdri(os.path.join(K.TEX, 'src_polyhaven', 'kloofendal_48d_partly_cloudy_puresky_4k.jpg'), forca=0.8,
             rot=math.radians(200), tom=(1.0, 0.78, 0.6))
K.sol(elev=6, azim=30, forca=6.0, cor=(1.0, 0.68, 0.40), angulo=2.0)
K.disco_sol(6, 30, forca=60)

# --- chão: colina com platô onde ficam as estátuas; o terreno cai para o vale atrás (y > 12)
def encosta(x, y):
    d = 0.0
    if y > 9:
        t = min(1.0, (y - 9) / 70.0); d -= 34 * (t * t * (3 - 2 * t))
    if y < -16:
        t = min(1.0, (-16 - y) / 40.0); d -= 6 * t
    d -= 0.004 * x * x * (1 if y > 0 else 0.3)
    return d

grama = K.mat_textura('Grama', os.path.join(K.TEX, 'src_polyhaven', 'leafy_grass_diff_2k.jpg'), escala=0.25,
                      cor=(0.78, 0.82, 0.62), var=(0.05, (0.75, 0.62, 0.42)), bump=0.4)
perto = K.terreno(140, 280, 0.9, 0.06, grama, loc=(0, 10, 0), plano=(0, -1, 15, 0.0), deform=encosta, semente=2)
longe_mat = K.mat_textura('GramaLonge', os.path.join(K.TEX, 'src_polyhaven', 'leafy_grass_diff_2k.jpg'), escala=0.02,
                          cor=(0.42, 0.55, 0.30), var=(0.004, (0.8, 0.75, 0.55)), bump=0.0)
def colinas(x, y):
    return -34 + 26 * max(0.0, min(1.0, (y - 220) / 300.0)) + 40 * max(0.0, (y - 600) / 600.0)
longe = K.terreno(2400, 260, 30, 0.004, longe_mat, loc=(0, 1250, 0), deform=colinas, semente=5)

# --- rochas, árvores e grama
rmat = K.mat_rocha('Rocha', musgo=(0.22, 0.30, 0.12))
for i, (x, y, r, a) in enumerate([(-15, -2, 2.6, (1.2, 1, .7)), (-19, 6, 3.4, (1, 1.3, .9)), (17, -3, 2.2, (1.3, 1, .7)),
                                    (21, 8, 3.8, (1, 1.2, 1.0)), (-7.5, -16, 1.3, (1.4, 1, .6)), (9, -15.5, 0.9, (1, 1.3, .6))]):
    K.rocha((x, y, K.altura_em(perto, x, y) - r * 0.3), r, a, rmat, semente=i)

MK = os.path.join(K.SRC, 'megakit')
arv = [K.importar(os.path.join(MK, f'CommonTree_{i}.gltf'), nome=f'Arv{i}') for i in (1, 2, 3, 4, 5)]
pin = [K.importar(os.path.join(MK, f'Pine_{i}.gltf'), nome=f'Pin{i}') for i in (1, 2, 3)]
for j, (x, y, s, rz) in enumerate([(-18.5, 0.5, 1.5, 30), (-24, 11, 1.8, 200), (20.5, 2, 1.4, 120), (26, 13, 1.7, 300)]):
    K.duplicar(arv[j % 5], (x, y, K.altura_em(perto, x, y) - 0.2), rz, s)
import random
rr = random.Random(4)
for _ in range(650):                          # floresta no vale
    x, y = rr.uniform(-300, 300), rr.uniform(55, 460)
    if abs(x) < 50 and y < 150:
        continue
    src = rr.choice(pin) if rr.random() < 0.55 else rr.choice(arv)
    K.duplicar(src, (x, y, K.altura_em(longe, x, y) - 0.5), rr.uniform(0, 360), rr.uniform(2.2, 3.8))
for o in arv + pin:
    o.hide_render = True
    for ch in o.children_recursive:
        ch.hide_render = True

POS = [CEN + Vector((math.sin(math.radians(k * PASSO)), math.cos(math.radians(k * PASSO)), 0)) * R for k in range(-2, 3)]
def peso_grama(x, y):
    if any(math.hypot(x - p.x, y - p.y) < 1.7 for p in POS):
        return 0.0
    if abs(x) > 34 or y > 18 or y < -26:
        return 0.0
    return 1.0 if y < 0 else max(0.5, 1 - y / 30)
K.tapete(perto, [os.path.join(MK, f) for f in ('Grass_Common_Tall.gltf', 'Grass_Wispy_Tall.gltf', 'Grass_Common_Short.gltf',
         'Grass_Wispy_Short.gltf', 'Grass_Wispy_Tall.gltf', 'Grass_Common_Short.gltf', 'Grass_Wispy_Short.gltf',
         'Grass_Common_Tall.gltf')], 150000,
         escala=(0.08, 0.22), semente=3, peso=peso_grama, nome='Grama3D')

# --- castelo de Planícia ao longe, numa colina do vale (peças do kit de castelo)
CS = os.path.join(K.SRC, 'cenario', 'castelo')
cx, cy = 70, 330
cz = K.altura_em(longe, cx, cy)
def peca(f, dx, n, s):
    K.importar(os.path.join(CS, f), loc=(cx + dx, cy, cz + n * s * 1.0), escala=s)
for n, f in enumerate(['tower-square-base.glb', 'tower-square-mid-windows.glb', 'tower-square-mid.glb', 'tower-square-top-roof-high.glb']):
    peca(f, 0, n, 9)
for dx in (-16, 16):
    for n, f in enumerate(['tower-hexagon-base.glb', 'tower-hexagon-mid.glb', 'tower-hexagon-roof.glb']):
        peca(f, dx, n, 7)
for dx in (-8, 8):
    peca('wall.glb', dx, 0, 8)

# --- névoa: um véu leve no ar (raios de sol) + névoa densa no fundo do vale
K.nevoa((0, 600, 40), (1600, 1400, 200), densidade=0.0012, cor=(1.0, 0.86, 0.72), anisotropia=0.7)
K.nevoa((0, 600, -20), (1600, 1300, 60), densidade=0.03, cor=(1.0, 0.92, 0.85), altura=8, z0=-30, anisotropia=0.5)

ar = bpy.data.lights.new('Preench', 'AREA'); ar.energy = 1400; ar.size = 12; ar.color = (1.0, 0.86, 0.72)
ao = bpy.data.objects.new('Preench', ar); bpy.context.collection.objects.link(ao); ao.location = (-6, -20, 7)
ao.rotation_euler = (Vector((0, 3, 2)) - ao.location).to_track_quat('-Z', 'Y').to_euler()
K.camera((0.8, -13.5, 1.25), (0.6, 4, 3.3), lente=26)
K.renderizar('retorno')
