"""Tela 1 - Abertura: Planícia sob a sombra de Vorax. Do alto de um penhasco, Volumar observa o castelo do
reino numa colina distante, enquanto o dragão sobrevoa as nuvens de tempestade.

    blender -b -P tools/telas_carregamento/cena_abertura.py [-- rapido]
"""
import bpy, os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K
from mathutils import Vector

K.limpar()
sc = K.render_cfg(amostras=320)
K.mundo_hdri(os.path.join(K.TEX, 'src_polyhaven', 'kloofendal_48d_partly_cloudy_puresky_4k.jpg'), forca=0.35,
             rot=math.radians(110), tom=(0.62, 0.66, 0.70))
K.sol(elev=7, azim=34, forca=4.0, cor=(1.0, 0.62, 0.36), angulo=2.5)        # pôr do sol atrás do castelo
K.disco_sol(7, 34, forca=30, raio=30, cor=(1.0, 0.62, 0.36))

MK = os.path.join(K.SRC, 'megakit')
rr = random.Random(9)

# --- penhasco em primeiro plano (câmera em cima dele) e o vale lá embaixo
def penhasco(x, y):
    if y < 14:
        return 0.0
    t = min(1.0, (y - 14) / 10.0)
    return -55 * t * t * (3 - 2 * t)
grama = K.mat_textura('Grama', os.path.join(K.TEX, 'src_polyhaven', 'leafy_grass_diff_2k.jpg'), escala=0.25,
                      cor=(0.70, 0.66, 0.50), var=(0.05, (0.85, 0.70, 0.45)), bump=0.5)
perto = K.terreno(120, 240, 1.2, 0.05, grama, loc=(0, 20, 0), deform=penhasco, semente=3)
rmat = K.mat_rocha('Rocha', cor1=(0.12, 0.11, 0.10), cor2=(0.42, 0.40, 0.36), musgo=(0.18, 0.24, 0.10), escala=0.3)
for i, (x, y, r) in enumerate([(-6, 22, 7), (8, 24, 9), (-20, 26, 8), (22, 27, 10), (0, 30, 12)]):   # face do penhasco
    K.rocha((x, y + 4, -34), r, (1.2, 0.8, 1.6), rmat, semente=i)
for i, (x, y, r) in enumerate([(-9, 4, 1.6), (6.5, 9, 2.2), (-14, 12, 2.8), (3, -2, 0.9)]):
    K.rocha((x, y, K.altura_em(perto, x, y) - r * 0.35), r, (1.3, 1, 0.7), rmat, semente=20 + i)

longe_mat = K.mat_textura('Vale', os.path.join(K.TEX, 'src_polyhaven', 'leafy_grass_diff_2k.jpg'), escala=0.02,
                          cor=(0.40, 0.44, 0.30), var=(0.004, (0.9, 0.75, 0.5)), bump=0.0)
def vale(x, y):
    h = -58
    d = math.hypot((x - 120) / 115, (y - 420) / 95)                          # platô largo do castelo
    t = min(1.0, max(0.0, (d - 0.55) / 0.95))
    h += 42 * (1 - t * t * (3 - 2 * t))
    h += 40 * max(0.0, (y - 700) / 500)                                        # serras ao fundo
    return h
longe = K.terreno(2600, 300, 26, 0.004, longe_mat, loc=(0, 1300, 0), deform=vale, semente=6, plano=(120, 420, 62, -16))

# --- árvores: carvalhos de outono à esquerda (moldura escura) e floresta no vale
arv = [K.importar(os.path.join(MK, f'CommonTree_{i}.gltf'), nome=f'Arv{i}') for i in (1, 2, 3, 4, 5)]
pin = [K.importar(os.path.join(MK, f'Pine_{i}.gltf'), nome=f'Pin{i}') for i in (1, 2, 4)]
mortas = [K.importar(os.path.join(MK, f'DeadTree_{i}.gltf'), nome=f'Morta{i}') for i in (1, 3)]
for j, (x, y, s) in enumerate([(-11, 6, 2.0), (-15.5, 13, 2.4), (-8, 15, 1.7), (-19, 4, 2.2)]):
    K.duplicar(arv[j % 5], (x, y, K.altura_em(perto, x, y) - 0.3), rr.uniform(0, 360), s)
K.duplicar(mortas[0], (17, 11, K.altura_em(perto, 17, 11) - 0.2), 200, 1.1)
for _ in range(700):
    x, y = rr.uniform(-450, 450), rr.uniform(70, 650)
    if math.hypot(x - 120, y - 420) < 95:
        continue
    src = rr.choice(pin) if rr.random() < 0.5 else rr.choice(arv)
    K.duplicar(src, (x, y, K.altura_em(longe, x, y) - 0.5), rr.uniform(0, 360), rr.uniform(2.2, 3.6))
for o in arv + pin + mortas:
    o.hide_render = True
    for ch in o.children_recursive:
        ch.hide_render = True
K.tapete(perto, [os.path.join(MK, f) for f in ('Grass_Wispy_Tall.gltf', 'Grass_Common_Tall.gltf', 'Grass_Wispy_Short.gltf',
         'Grass_Common_Short.gltf', 'Fern_1.gltf')], 120000, escala=(0.12, 0.30), semente=2,
         peso=lambda x, y: 1.0 if (y < 15 and abs(x) < 30) else 0.0, nome='Grama3D')

# --- o castelo de Planícia no alto da colina
CS = os.path.join(K.SRC, 'cenario', 'castelo')
cx, cy = 120, 420
cz = K.altura_em(longe, cx, cy) - 4
ALT = {'tower-hexagon-base.glb': 1.31, 'tower-hexagon-mid.glb': 0.46, 'tower-hexagon-roof.glb': 0.83}
def torre(dx, dy, pecas, s):
    z = cz
    for f in pecas:
        K.importar(os.path.join(CS, f), loc=(cx + dx, cy + dy, z), escala=s)
        z += s * ALT.get(f, 1.0)
torre(0, 0, ['tower-square-base.glb', 'tower-square-mid-windows.glb', 'tower-square-mid.glb', 'tower-square-mid-windows.glb',
             'tower-square-top-roof-high.glb'], 13)
for dx, dy in [(-30, -8), (30, -8), (-20, 22), (22, 22)]:
    torre(dx, dy - 0, ['tower-hexagon-base.glb', 'tower-hexagon-base.glb', 'tower-hexagon-mid.glb', 'tower-hexagon-roof.glb'], 10)
for (dx, dy, rz) in [(-15, -8, 0), (15, -8, 0), (-25, 7, 90), (26, 7, 90), (0, 22, 0)]:
    for k in (-1, 0, 1):
        K.importar(os.path.join(CS, 'wall.glb'), loc=(cx + dx + (k * 9 if rz == 0 else 0), cy + dy + (k * 9 if rz else 0), cz),
                   rot=(0, 0, rz), escala=10)

# --- Vorax sobre as nuvens, e Volumar de costas no penhasco
vx = K.importar(os.path.join(K.SRC, 'vorax_dragon.glb'), loc=(40, 300, 80), rot=(10, -18, 140), escala=8, nome='Vorax')
escamas = K.mat_cor('Escamas', (0.05, 0.025, 0.03), rug=0.55)
for o in vx.children_recursive:
    if o.type == 'MESH':
        o.data.materials.clear(); o.data.materials.append(escamas)
vm = K.importar(os.path.join(K.SRC, 'volumar_wizard.glb'), loc=(5.0, 5.0, K.altura_em(perto, 5.0, 5.0) + 0.55), rot=(0, 0, 200),
                escala=0.62, nome='Volumar')

# --- névoa de vale + véu de chuva/neblina no ar
K.nevoa((0, 600, -40), (1800, 1400, 60), densidade=0.03, cor=(0.85, 0.82, 0.78), altura=12, z0=-60, anisotropia=0.5)
K.nevoa((0, 600, 60), (1800, 1400, 240), densidade=0.0016, cor=(0.90, 0.80, 0.70), anisotropia=0.7)

K.camera((-3.5, -9, 4.2), (30, 150, 22), lente=28)
K.renderizar('abertura')
