"""Tela 3 - Portal para O Limbo: a ilha flutuante dos deuses num céu violeta, com o templo em ruínas, os cinco
altares com as armas dos deuses e um mar de nuvens embaixo.

    blender -b -P tools/telas_carregamento/cena_limbo.py [-- rapido]
"""
import bpy, os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as K
from mathutils import Vector

K.limpar()
sc = K.render_cfg(amostras=320)
K.mundo_hdri(os.path.join(K.TEX, 'ceu_limbo.png'), forca=0.55, rot=(math.radians(46), 0, math.radians(188)))
K.sol(elev=17, azim=8, forca=6.0, cor=(1.0, 0.86, 0.78), angulo=1.5)
K.sol(elev=40, azim=-130, forca=0.8, cor=(0.7, 0.75, 1.0), angulo=3)       # luz fria vinda da galáxia

DB = os.path.join(K.RAIZ, 'design', 'blender')
pecas = K.anexar(os.path.join(DB, 'limbo_templo.blend'),
                 {'limbo_coluna_base', 'limbo_coluna_tambor', 'limbo_coluna_quebrado', 'limbo_coluna_capitel', 'limbo_viga', 'limbo_altar'})
armas = K.anexar(os.path.join(DB, 'armas_dos_deuses.blend'),
                 {'CajadoCentelha', 'ArcoHorizonte', 'PincelPrisma', 'AdagaDupla', 'EspadaSolar'})

# --- a ilha: tampo de terra/grama e a base de rocha pendurada
R_ILHA = 24.0
rmat = K.mat_rocha('RochaLimbo', cor1=(0.06, 0.05, 0.08), cor2=(0.34, 0.29, 0.33), musgo=(0.16, 0.26, 0.10), escala=0.18)
from mathutils import noise as NZ
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=1, location=(0, 0, 0))
base = bpy.context.object; base.name = 'BaseIlha'
for v in base.data.vertices:
    n = v.co.normalized()
    if n.z > -0.05:                                  # tampo achatado (fica sob a grama)
        v.co = Vector((n.x, n.y, 0)) * R_ILHA / math.hypot(n.x, n.y) * 0.98 if math.hypot(n.x, n.y) > 1e-3 else Vector((0, 0, 0))
        v.co.z = -0.4
        continue
    q = Vector((n.x, n.y, n.z * 1.9))                # base funda e afunilada
    k = 1 + 0.28 * NZ.fractal(n * 2.2 + Vector((3, 1, 2)), 0.55, 2.0, 6) + 0.10 * NZ.fractal(Vector((n.x * 9, n.y * 9, n.z * 1.5)), 0.5, 2.0, 3)
    v.co = q * R_ILHA * k
    v.co.z = min(v.co.z, -0.4)
base.data.materials.append(rmat); bpy.ops.object.shade_smooth()

grama = K.mat_textura('GramaLimbo', os.path.join(K.TEX, 'src_polyhaven', 'leafy_grass_diff_2k.jpg'), escala=0.22,
                      cor=(0.45, 0.70, 0.40), var=(0.06, (0.80, 0.75, 0.85)), bump=0.4)
def borda(x, y):
    d = math.hypot(x, y)
    return -max(0.0, d - (R_ILHA - 2)) * 0.4
topo = K.terreno(2 * R_ILHA + 4, 180, 0.5, 0.08, grama, loc=(0, 0, 0.2), plano=(0, 0, 11, 0.25), deform=borda, semente=7)
import bmesh
bm = bmesh.new(); bm.from_mesh(topo.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if math.hypot(v.co.x, v.co.y) > R_ILHA + 0.6], context='VERTS')
bm.to_mesh(topo.data); bm.free()

# --- piso de mármore do templo + pentagrama de luz
marm = K.mat_rocha('Piso', cor1=(0.55, 0.52, 0.56), cor2=(0.86, 0.84, 0.86), musgo=(0.30, 0.36, 0.22), escala=1.2)
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=11.5, depth=0.6, location=(0, 0, 0.12))
piso = bpy.context.object; piso.data.materials.append(marm)
luz_pent = K.mat_cor('Pentagrama', (1, 0.9, 1), emis=(1.0, 0.78, 1.0), forca_emis=14)
bpy.ops.mesh.primitive_torus_add(major_radius=9.3, minor_radius=0.07, location=(0, 0, 0.43), major_segments=160)
bpy.context.object.data.materials.append(luz_pent)
P5 = [Vector((9.3 * math.cos(math.radians(90 + 72 * i)), 9.3 * math.sin(math.radians(90 + 72 * i)), 0.43)) for i in range(5)]
for i in range(5):
    a, b = P5[i], P5[(i + 2) % 5]
    meio, d = (a + b) / 2, (b - a)
    bpy.ops.mesh.primitive_cube_add(size=1, location=meio)
    t = bpy.context.object; t.scale = (d.length, 0.12, 0.03)
    t.rotation_euler = (0, 0, math.atan2(d.y, d.x)); t.data.materials.append(luz_pent)

# --- colunata em anel (algumas inteiras com vigas, outras partidas)
def coluna(x, y, n_tambores=4, partida=False, rz=0):
    K.duplicar_visivel(pecas['limbo_coluna_base'], (x, y, 0.42), (0, 0, rz))
    z = 0.42 + 0.7
    for k in range(n_tambores):
        ult = partida and k == n_tambores - 1
        K.duplicar_visivel(pecas['limbo_coluna_quebrado' if ult else 'limbo_coluna_tambor'], (x, y, z), (0, 0, rz + k * 37))
        z += 1.6
    if not partida:
        K.duplicar_visivel(pecas['limbo_coluna_capitel'], (x, y, z), (0, 0, rz))
    return z + 0.8
N = 12
topos = []
for i in range(N):
    a = math.radians(i * 360 / N + 15)
    x, y = 13.5 * math.cos(a), 13.5 * math.sin(a)
    partida = i in (2, 3, 7, 10)
    topos.append((x, y, coluna(x, y, 2 if i in (3, 10) else (3 if partida else 4), partida, i * 20), partida, a))
for i in range(N):                                # vigas entre colunas vizinhas inteiras
    x0, y0, z0, p0, a0 = topos[i]; x1, y1, z1, p1, a1 = topos[(i + 1) % N]
    if p0 or p1:
        continue
    v = K.duplicar_visivel(pecas['limbo_viga'], ((x0 + x1) / 2, (y0 + y1) / 2, z0), (0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0))))
    v.scale = (math.hypot(x1 - x0, y1 - y0) + 0.8, 1, 1)
# tambores caídos pelo chão
rr = random.Random(3)
for i in range(6):
    a = rr.uniform(0, 6.28); d = rr.uniform(14.5, 19)
    K.duplicar_visivel(pecas['limbo_coluna_tambor'], (d * math.cos(a), d * math.sin(a), 0.75), (90, 0, rr.uniform(0, 360)))

def mat_feixe(cor):
    """Feixe de luz: emissão que some para cima (gradiente em Z do objeto) misturada com transparência."""
    m = bpy.data.materials.new('Feixe'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = K.no(nt, 'ShaderNodeOutputMaterial', 600)
    tc = K.no(nt, 'ShaderNodeTexCoord', -600); sep = K.no(nt, 'ShaderNodeSeparateXYZ', -400)
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    rp = K.no(nt, 'ShaderNodeValToRGB', -200); rp.color_ramp.elements[0].color = (1, 1, 1, 1); rp.color_ramp.elements[1].color = (0, 0, 0, 1)
    rp.color_ramp.elements[1].position = 0.75; nt.links.new(sep.outputs['Z'], rp.inputs['Fac'])
    em = K.no(nt, 'ShaderNodeEmission', 100, 100, Strength=2.5); em.inputs['Color'].default_value = (*cor, 1)
    tr = K.no(nt, 'ShaderNodeBsdfTransparent', 100, -100)
    mx = K.no(nt, 'ShaderNodeMixShader', 350); nt.links.new(rp.outputs['Color'], mx.inputs['Fac'])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
    return m


# --- os cinco altares com as armas flutuando, cada um com o feixe de luz na cor do deus
DEUSES = [('CajadoCentelha', (0.93, 0.74, 0.27), 0.9), ('ArcoHorizonte', (0.29, 0.66, 0.84), 0.9),
          ('AdagaDupla', (0.57, 0.34, 0.85), 1.1), ('PincelPrisma', (0.91, 0.28, 0.25), 0.8), ('EspadaSolar', (0.93, 0.60, 0.11), 1.2)]
for i, (arma, cor, esc) in enumerate(DEUSES):
    p = P5[i] * (7.0 / 9.3); p.z = 0.42
    K.duplicar_visivel(pecas['limbo_altar'], (p.x, p.y, p.z), (0, 0, 90 + 72 * i))
    K.duplicar_visivel(armas[arma], (p.x, p.y, 2.3), (0, 0, 90 + 72 * i - 90), esc)
    K.luz_ponto((p.x, p.y, 3.0), 260, cor, raio=0.4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.2, depth=90, location=(p.x, p.y, 2.3 + 45))
    fx = bpy.context.object; fx.data.materials.append(mat_feixe(cor)); fx.visible_shadow = False
# altar central partido
K.duplicar_visivel(pecas['limbo_altar'], (0, 0, 0.42), (8, 5, 30), 1.2)

# --- árvores retorcidas e grama na borda da ilha
MK = os.path.join(K.SRC, 'megakit')
tor = [K.importar(os.path.join(MK, f'CommonTree_{i}.gltf'), nome=f'Arv{i}') for i in (1, 3, 5)]
for j, (a, d, s_) in enumerate([(200, 19.5, 1.0), (235, 18, 0.8), (320, 20, 0.9), (20, 19, 0.75), (140, 20.5, 0.85), (95, 19.5, 0.7)]):
    x, y = d * math.cos(math.radians(a)), d * math.sin(math.radians(a))
    K.duplicar(tor[j % 3], (x, y, K.altura_em(topo, x, y) - 0.2), a, s_)
for o in tor:
    o.hide_render = True
    for ch in o.children_recursive:
        ch.hide_render = True
K.tapete(topo, [os.path.join(MK, f) for f in ('Grass_Wispy_Tall.gltf', 'Grass_Common_Short.gltf', 'Grass_Wispy_Short.gltf')],
         60000, escala=(0.10, 0.22), semente=5, peso=lambda x, y: 1.0 if math.hypot(x, y) > 12.2 else 0.0, nome='GramaLimbo')

# --- ilhotas e rochas flutuando em volta
i = 0
while i < 26:
    a = rr.uniform(0, 6.28); d = rr.uniform(34, 150); z = rr.uniform(-30, 40)
    x, y = d * math.cos(a), d * math.sin(a) + 30
    if y < 10 and abs(x) < 45:                     # nada entre a câmera e a ilha
        continue
    r = rr.uniform(0.8, 4.5) * (1 + d / 120)
    K.rocha((x, y, z), r, (1, 1, rr.uniform(0.5, 0.9)), rmat, semente=10 + i, sub=3)
    i += 1
for (x, y, z, r) in [(-46, 30, 6, 7), (52, 60, -4, 9), (-80, 120, 14, 12)]:      # três ilhotas maiores
    K.rocha((x, y, z), r, (1.2, 1, 0.55), rmat, semente=int(x), sub=4)

# --- mar de nuvens embaixo e um véu leve no ar (os feixes aparecem nele)
K.nevoa((0, 80, -70), (900, 900, 50), densidade=0.025, cor=(0.80, 0.70, 0.95), altura=10, z0=-75, anisotropia=0.4)
K.nevoa((0, 40, 20), (400, 400, 120), densidade=0.0005, cor=(0.90, 0.84, 1.0), anisotropia=0.6)

K.camera((-20, -92, 16), (3, 8, 7), lente=30)
K.renderizar('limbo')
