"""
Sir Lineu em 3D - modelado no Blender por script.

Uso (a partir da raiz do projeto):
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/lineu_blender/modelo.py

O cavaleiro segue o sprite 2D do prólogo (Kenney Tiny Dungeon): elmo de aço com a viseira aberta (o rosto
aparece), armadura de placas, tabardo azul-marinho com o emblema dourado do quadrado de Planícia, cinto marrom
e espada na bainha. Estilo low-poly facetado, como os aldeões e o Volumar.

Cada peça é um sólido simples (cilindro, esfera, caixa) preso RIGIDAMENTE a um osso (peso 1): o skinning
fica exato e as placas de armadura não se deformam. O esqueleto tem 17 ossos; as animações são geradas por
fórmulas (ciclos de seno) e gravadas como quadros-chave:
    Idle  - respiração;            Walk - ciclo de passada;       Run  - corrida, tronco inclinado;
    Cast  - estende a mão direita (raio mágico);                  Swim - braçada de peito;
    Crouch, CrouchWalk - agachado (parado e andando);              Jump - no ar;
    FP_Idle, FP_Walk, FP_Run, FP_Cast, FP_Jump - os braços da primeira pessoa (erguidos, punhos à frente do peito).

Saídas:
    design/blender/sir_lineu.blend           cena para editar à mão
    design/blender/sir_lineu_*.png           prévias (frente, perfil, andando)
    assets/models/src/lineu/sir_lineu.glb    vai para tools/bake_lineu.py -> assets/models/lineu_anim.npz
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_BLEND = os.path.join(ROOT, 'design', 'blender', 'sir_lineu.blend')
OUT_GLB = os.path.join(ROOT, 'assets', 'models', 'src', 'lineu', 'sir_lineu.glb')
FPS = 30

# ------------------------------------------------------------------ cena limpa
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS

# ------------------------------------------------------------------ materiais
# cores sRGB (as do sprite, um pouco mais vivas); o Principled guarda cor linear
PALETA = {
    'Aco': (176, 188, 206),          # placas
    'AcoEscuro': (104, 116, 140),    # cota de malha, juntas
    'AcoBorda': (214, 222, 234),     # frisos claros
    'Tabardo': (52, 70, 128),        # azul-marinho
    'TabardoEscuro': (34, 42, 74),
    'Ouro': (226, 178, 70),
    'Couro': (122, 70, 46),
    'CouroEscuro': (70, 42, 34),
    'Pele': (240, 186, 132),
    'Olho': (30, 24, 30),
    'Pluma': (190, 48, 52),
}


def linear(c):
    return tuple((v / 255) ** 2.2 for v in c) + (1.0,)


MATS = {}
for nome, cor in PALETA.items():
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = linear(cor)
    bsdf.inputs['Roughness'].default_value = 0.45 if nome.startswith('Aco') or nome == 'Ouro' else 0.8
    bsdf.inputs['Metallic'].default_value = 0.6 if nome.startswith('Aco') or nome == 'Ouro' else 0.0
    m.diffuse_color = linear(cor)
    MATS[nome] = m

# ------------------------------------------------------------------ esqueleto
# Blender: Z para cima, o cavaleiro olha para -Y; a ESQUERDA dele é +X (o exportador glTF leva -Y para +Z,
# que é a frente dos modelos do jogo). Juntas em metros; altura total ~1,86 m.
J = {
    'pelve': (0, 0, 0.98), 'coluna': (0, 0, 1.08), 'peito': (0, 0, 1.26), 'pescoco': (0, 0, 1.46),
    'cabeca': (0, 0, 1.54), 'topo': (0, 0, 1.84),
}
for lado, sx in (('L', 1), ('R', -1)):
    J[f'ombro.{lado}'] = (sx * 0.215, 0.0, 1.42)
    J[f'cotovelo.{lado}'] = (sx * 0.245, 0.0, 1.14)
    J[f'pulso.{lado}'] = (sx * 0.26, 0.0, 0.90)
    J[f'dedos.{lado}'] = (sx * 0.265, -0.005, 0.78)
    J[f'quadril.{lado}'] = (sx * 0.105, 0.0, 0.94)
    J[f'joelho.{lado}'] = (sx * 0.11, -0.01, 0.52)
    J[f'tornozelo.{lado}'] = (sx * 0.11, 0.02, 0.10)
    J[f'ponta.{lado}'] = (sx * 0.11, -0.16, 0.03)

OSSOS = [   # nome, cabeça, cauda, pai
    ('pelve', 'pelve', 'coluna', None),
    ('coluna', 'coluna', 'peito', 'pelve'),
    ('peito', 'peito', 'pescoco', 'coluna'),
    ('pescoco', 'pescoco', 'cabeca', 'peito'),
    ('cabeca', 'cabeca', 'topo', 'pescoco'),
]
for lado in 'LR':
    OSSOS += [
        (f'braco.{lado}', f'ombro.{lado}', f'cotovelo.{lado}', 'peito'),
        (f'antebraco.{lado}', f'cotovelo.{lado}', f'pulso.{lado}', f'braco.{lado}'),
        (f'mao.{lado}', f'pulso.{lado}', f'dedos.{lado}', f'antebraco.{lado}'),
        (f'coxa.{lado}', f'quadril.{lado}', f'joelho.{lado}', 'pelve'),
        (f'canela.{lado}', f'joelho.{lado}', f'tornozelo.{lado}', f'coxa.{lado}'),
        (f'pe.{lado}', f'tornozelo.{lado}', f'ponta.{lado}', f'canela.{lado}'),
    ]

arm_data = bpy.data.armatures.new('Lineu_rig')
rig = bpy.data.objects.new('Lineu_rig', arm_data)
scn.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for nome, h, t, pai in OSSOS:
    b = arm_data.edit_bones.new(nome)
    b.head, b.tail = Vector(J[h]), Vector(J[t])
    # rolagem: o eixo X local de TODO osso aponta para +X do mundo. Assim girar em X positivo leva o
    # osso para trás (membros que apontam para baixo) ou inclina para a frente (coluna), dos dois lados.
    y = (b.tail - b.head).normalized()
    b.align_roll(Vector((1, 0, 0)).cross(y))
    if pai:
        b.parent = arm_data.edit_bones[pai]
        b.use_connect = (Vector(J[h]) - arm_data.edit_bones[pai].tail).length < 1e-4
bpy.ops.object.mode_set(mode='OBJECT')

# ------------------------------------------------------------------ peças
PECAS = []


def _fim(o, mat, osso, suave=False):
    o.data.materials.append(MATS[mat])
    vg = o.vertex_groups.new(name=osso)
    vg.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
    for p in o.data.polygons:
        p.use_smooth = suave
    PECAS.append(o)
    return o


def _aplicar(o):
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.select_set(False)


def caixa(nome, centro, tam, mat, osso, rot=(0, 0, 0), chanfro=0.0):
    """Caixa; chanfro > 0 corta as arestas (bevel de 1 segmento, em metros): as manoplas, vistas de perto na
    primeira pessoa, deixam de parecer blocos."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro, rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = nome
    o.scale = tam
    _aplicar(o)
    if chanfro > 0:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=chanfro, offset_type='OFFSET', segments=1,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
        bm.to_mesh(o.data)
        bm.free()
    return _fim(o, mat, osso)


def esfera(nome, centro, raio, mat, osso, seg=10, aneis=6, esc=(1, 1, 1), rot=(0, 0, 0), metade=False):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=aneis, radius=raio, location=centro,
                                         rotation=[math.radians(a) for a in rot])
    o = bpy.context.active_object
    o.name = nome
    if metade:                                  # só a calota de cima (ombreiras)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
        bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
        bm.to_mesh(o.data)
        bm.free()
    o.scale = esc
    _aplicar(o)
    return _fim(o, mat, osso)


def tronco(nome, a, b, r1, r2, mat, osso, seg=8, esc=(1, 1), giro=0.0, tampa=True):
    """Tronco de cone de a até b (raios r1 em a, r2 em b), seção elíptica esc=(x, y). tampa=False tira a face
    de cima (o cinto e o saiote: olhando para baixo em primeira pessoa, a tampa escondia as pernas)."""
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r1, radius2=r2, depth=L, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = nome
    if not tampa:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES_ONLY')
        bm.to_mesh(o.data)
        bm.free()
    o.scale = (esc[0], esc[1], 1)
    o.rotation_euler = (0, 0, math.radians(giro))
    _aplicar(o)
    eixo = (b - a).normalized()
    q = Vector((0, 0, 1)).rotation_difference(eixo)
    o.data.transform(Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4())
    return _fim(o, mat, osso)


# ---- pernas
for lado, sx in (('L', 1), ('R', -1)):
    x = sx * 0.11
    # pé (sabaton): placas sobrepostas em degraus, ponta arredondada
    caixa(f'sola.{lado}', (x, -0.05, 0.025), (0.12, 0.29, 0.05), 'CouroEscuro', f'pe.{lado}')
    caixa(f'pe_placa.{lado}', (x, -0.045, 0.075), (0.11, 0.2, 0.06), 'Aco', f'pe.{lado}', rot=(-8, 0, 0))
    esfera(f'biqueira.{lado}', (x, -0.17, 0.05), 0.058, 'Aco', f'pe.{lado}', seg=8, aneis=5, esc=(1, 1.25, 0.75))
    caixa(f'tornozeleira.{lado}', (x, 0.02, 0.12), (0.115, 0.13, 0.07), 'AcoEscuro', f'pe.{lado}')
    # canela (grevas) e joelheira
    tronco(f'greva.{lado}', (x, 0.02, 0.14), (x, -0.005, 0.48), 0.062, 0.078, 'Aco', f'canela.{lado}', seg=8)
    caixa(f'greva_friso.{lado}', (x, -0.06, 0.32), (0.025, 0.03, 0.3), 'AcoBorda', f'canela.{lado}', rot=(4, 0, 0))
    esfera(f'joelheira.{lado}', (x, -0.045, 0.52), 0.072, 'AcoBorda', f'canela.{lado}', seg=8, aneis=6,
           esc=(1.0, 0.8, 1.05))
    caixa(f'joelho_aba.{lado}', (x, -0.07, 0.585), (0.1, 0.04, 0.06), 'Aco', f'coxa.{lado}', rot=(15, 0, 0))
    # coxa: malha por baixo e coxote de placa por cima
    tronco(f'coxa_malha.{lado}', (x, -0.005, 0.54), (x, 0.0, 0.93), 0.07, 0.09, 'AcoEscuro', f'coxa.{lado}', seg=8)
    tronco(f'coxote.{lado}', (x, -0.02, 0.62), (x, -0.01, 0.9), 0.08, 0.098, 'Aco', f'coxa.{lado}', seg=8,
           esc=(1.0, 0.95))

# ---- quadril: saiote de lâminas, cinto e espada
for i, (z0, z1, r0, r1) in enumerate([(0.83, 0.9, 0.205, 0.19), (0.89, 0.96, 0.195, 0.185)]):
    tronco(f'saiote{i}', (0, 0, z0), (0, 0, z1), r0, r1, 'Aco' if i == 0 else 'AcoBorda', 'pelve', seg=10,
           esc=(1.0, 0.78), tampa=False)
tronco('cinto', (0, 0, 0.955), (0, 0, 1.015), 0.192, 0.19, 'Couro', 'pelve', seg=10, esc=(1.0, 0.98), tampa=False)
caixa('fivela', (0, -0.19, 0.985), (0.07, 0.025, 0.055), 'Ouro', 'pelve')
caixa('fivela_furo', (0, -0.203, 0.985), (0.035, 0.01, 0.025), 'CouroEscuro', 'pelve')
# bainha e cabo da espada no lado esquerdo (+X), inclinada para trás
bainha_a, bainha_b = Vector((0.205, 0.03, 0.96)), Vector((0.225, 0.15, 0.42))
tronco('bainha', bainha_a, bainha_b, 0.03, 0.022, 'Couro', 'pelve', seg=6, esc=(0.6, 1.0))
tronco('bainha_ponta', bainha_b, bainha_b + (bainha_b - bainha_a).normalized() * 0.05, 0.023, 0.012, 'Ouro',
       'pelve', seg=6)
guarda = bainha_a - (bainha_b - bainha_a).normalized() * 0.02
caixa('guarda', guarda, (0.03, 0.17, 0.025), 'Ouro', 'pelve', rot=(-12, 0, 0))
cabo_fim = guarda - (bainha_b - bainha_a).normalized() * 0.14
tronco('cabo', guarda, cabo_fim, 0.016, 0.016, 'CouroEscuro', 'pelve', seg=6)
esfera('pomo', cabo_fim, 0.026, 'Ouro', 'pelve', seg=6, aneis=4)

# ---- tronco: peitoral, costas, tabardo, gola
tronco('cintura', (0, 0, 1.0), (0, 0, 1.14), 0.17, 0.18, 'AcoEscuro', 'coluna', seg=10, esc=(1.0, 0.75))
tronco('peitoral', (0, -0.005, 1.12), (0, 0.0, 1.44), 0.185, 0.215, 'Aco', 'peito', seg=10, esc=(1.0, 0.7))
esfera('peito_curva', (0, -0.04, 1.31), 0.2, 'Aco', 'peito', seg=10, aneis=6, esc=(0.95, 0.62, 0.72))
tronco('peito_topo', (0, 0, 1.43), (0, 0, 1.47), 0.215, 0.12, 'AcoBorda', 'peito', seg=10, esc=(1.0, 0.7))
# tabardo (sobreveste): painel da frente e de trás, com o emblema
caixa('tabardo_frente', (0, -0.168, 1.08), (0.25, 0.012, 0.56), 'Tabardo', 'coluna', rot=(-4, 0, 0))
caixa('tabardo_aba', (0, -0.19, 0.72), (0.23, 0.012, 0.26), 'Tabardo', 'pelve', rot=(3, 0, 0))
caixa('tabardo_barra', (0, -0.197, 0.6), (0.232, 0.014, 0.025), 'Ouro', 'pelve', rot=(3, 0, 0))
caixa('tabardo_costas', (0, 0.15, 1.02), (0.27, 0.012, 0.74), 'TabardoEscuro', 'coluna', rot=(3, 0, 0))
caixa('tabardo_aba_tras', (0, 0.17, 0.72), (0.24, 0.012, 0.24), 'TabardoEscuro', 'pelve', rot=(-4, 0, 0))
# emblema: o quadrado de Planícia (losango dourado com o miolo azul)
caixa('emblema', (0, -0.181, 1.2), (0.11, 0.008, 0.11), 'Ouro', 'peito', rot=(-4, 45, 0))
caixa('emblema_miolo', (0, -0.187, 1.2), (0.055, 0.008, 0.055), 'TabardoEscuro', 'peito', rot=(-4, 45, 0))
tronco('gola', (0, 0, 1.44), (0, 0, 1.53), 0.105, 0.085, 'AcoEscuro', 'pescoco', seg=8)

# ---- braços: ombreira, braço de malha, cotoveleira, braçal e manopla
for lado, sx in (('L', 1), ('R', -1)):
    o, c, p, d = (Vector(J[f'{k}.{lado}']) for k in ('ombro', 'cotovelo', 'pulso', 'dedos'))
    esfera(f'ombreira.{lado}', o + Vector((sx * 0.025, 0, 0.015)), 0.115, 'Aco', f'braco.{lado}', seg=10,
           aneis=6, esc=(1.05, 1.0, 0.85), rot=(0, sx * 28, 0), metade=True)
    esfera(f'ombreira_b.{lado}', o + Vector((sx * 0.05, 0, -0.035)), 0.1, 'AcoBorda', f'braco.{lado}', seg=10,
           aneis=6, esc=(1.0, 0.95, 0.6), rot=(0, sx * 40, 0), metade=True)
    tronco(f'braco_malha.{lado}', o, c, 0.058, 0.05, 'AcoEscuro', f'braco.{lado}', seg=8)
    tronco(f'braco_placa.{lado}', o + (c - o) * 0.3, o + (c - o) * 0.88, 0.062, 0.056, 'Aco', f'braco.{lado}',
           seg=8)
    esfera(f'cotoveleira.{lado}', c + Vector((0, 0.02, 0)), 0.06, 'AcoBorda', f'antebraco.{lado}', seg=8, aneis=5)
    tronco(f'bracal.{lado}', c + (p - c) * 0.12, p, 0.054, 0.048, 'Aco', f'antebraco.{lado}', seg=8)
    tronco(f'bracal_borda.{lado}', p - (p - c).normalized() * 0.04, p + (p - c).normalized() * 0.005, 0.062,
           0.062, 'AcoBorda', f'antebraco.{lado}', seg=8)
    # manopla fechada (o punho): na pose de repouso a mão aponta para baixo com a palma virada para o corpo
    # (-sx em X) e a frente em -Y. Dorso de placa, friso dos nós, quatro dedos dobrados (duas falanges cada,
    # a segunda virada para a palma), palma de couro e polegar por cima dos dedos.
    eixo = (d - p).normalized()
    m = f'mao.{lado}'
    X = Vector((sx, 0, 0))
    caixa(f'dorso.{lado}', p + eixo * 0.055 + X * 0.01, (0.036, 0.09, 0.088), 'Aco', m, chanfro=0.008)
    caixa(f'palma.{lado}', p + eixo * 0.06 - X * 0.014, (0.026, 0.082, 0.078), 'CouroEscuro', m, chanfro=0.006)
    caixa(f'nos.{lado}', p + eixo * 0.1 + X * 0.012, (0.03, 0.096, 0.022), 'AcoBorda', m, chanfro=0.006)
    for j in range(4):
        y = Vector((0, -0.034 + j * 0.0227, 0))
        caixa(f'dedo{j}a.{lado}', p + eixo * 0.123 + X * 0.004 + y, (0.036, 0.019, 0.036), 'Aco', m, chanfro=0.005)
        caixa(f'dedo{j}b.{lado}', p + eixo * 0.13 - X * 0.03 + y, (0.034, 0.018, 0.028), 'AcoEscuro', m,
              chanfro=0.005)
    caixa(f'polegar.{lado}', p + eixo * 0.07 - X * 0.02 + Vector((0, -0.052, 0)), (0.03, 0.026, 0.05), 'Aco', m,
          chanfro=0.006)
    caixa(f'polegar_ponta.{lado}', p + eixo * 0.108 - X * 0.036 + Vector((0, -0.046, 0)), (0.026, 0.024, 0.03),
          'AcoEscuro', m, chanfro=0.005)

# ---- cabeça: elmo com a viseira aberta, rosto, crista e pluma
esfera('elmo', (0, 0.005, 1.665), 0.142, 'Aco', 'cabeca', seg=12, aneis=8, esc=(0.95, 1.02, 1.1))
caixa('rosto', (0, -0.11, 1.635), (0.13, 0.05, 0.12), 'Pele', 'cabeca')
caixa('olho.L', (0.033, -0.137, 1.66), (0.022, 0.01, 0.03), 'Olho', 'cabeca')
caixa('olho.R', (-0.033, -0.137, 1.66), (0.022, 0.01, 0.03), 'Olho', 'cabeca')
caixa('viseira', (0, -0.128, 1.722), (0.17, 0.04, 0.05), 'AcoBorda', 'cabeca', rot=(-12, 0, 0))
for i, x in enumerate((-0.03, 0.0, 0.03)):
    caixa(f'grade{i}', (x, -0.14, 1.73), (0.009, 0.02, 0.045), 'AcoEscuro', 'cabeca', rot=(-12, 0, 0))
caixa('queixeira', (0, -0.108, 1.565), (0.16, 0.06, 0.04), 'Aco', 'cabeca')
caixa('crista', (0, 0.0, 1.8), (0.025, 0.25, 0.05), 'AcoBorda', 'cabeca')
esfera('pluma', (0, 0.1, 1.82), 0.06, 'Pluma', 'cabeca', seg=8, aneis=5, esc=(0.55, 1.6, 0.8), rot=(-25, 0, 0))

# ------------------------------------------------------------------ juntar e ligar ao esqueleto
bpy.ops.object.select_all(action='DESELECT')
for o in PECAS:
    o.select_set(True)
bpy.context.view_layer.objects.active = PECAS[0]
bpy.ops.object.join()
corpo = bpy.context.active_object
corpo.name = 'Sir_Lineu'
corpo.data.name = 'Sir_Lineu'
corpo.parent = rig
mod = corpo.modifiers.new('Esqueleto', 'ARMATURE')
mod.object = rig
print('faces:', len(corpo.data.polygons), 'vértices:', len(corpo.data.vertices))

# ------------------------------------------------------------------ animações
pb = rig.pose.bones
for b in pb:
    b.rotation_mode = 'XYZ'
rig.animation_data_create()


def zerar():
    for b in pb:
        b.rotation_euler = (0, 0, 0)
        b.location = (0, 0, 0)


def chave(f):
    for b in pb:
        b.keyframe_insert('rotation_euler', frame=f)
        b.keyframe_insert('location', frame=f)


def rot(nome, x=0.0, y=0.0, z=0.0):
    pb[nome].rotation_euler = (math.radians(x), math.radians(y), math.radians(z))


def acao(nome, dur, pose, passos=None):
    """Grava a ação `nome` com `dur` segundos: pose(u) monta a pose na fração u = 0..1 do ciclo."""
    a = bpy.data.actions.new(nome)
    a.use_fake_user = True
    rig.animation_data.action = a
    n = passos or max(2, int(round(dur * FPS / 2)))        # uma chave a cada 2 quadros
    for i in range(n + 1):
        u = i / n
        zerar()
        pose(u)
        chave(u * dur * FPS)              # começa no quadro 0 = tempo 0 no glTF
    # interpolação linear (o jogo também interpola linearmente)
    for fc in _curvas(a):
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    tr = rig.animation_data.nla_tracks.new()
    tr.name = nome
    tr.strips.new(nome, 0, a)
    rig.animation_data.action = None
    return a


def _curvas(a):
    if hasattr(a, 'fcurves') and len(getattr(a, 'fcurves', [])):
        return list(a.fcurves)
    out = []                                   # ações em camadas (Blender 4.4+)
    for lay in getattr(a, 'layers', []):
        for st in lay.strips:
            for cb in st.channelbags:
                out.extend(cb.fcurves)
    return out


TAU = 2 * math.pi


def braco_base(lado, frente=0.0, cot=-40.0, abre=0.0):
    """Braço: frente > 0 leva o braço para a frente; cot < 0 dobra o cotovelo para a frente."""
    sx = 1 if lado == 'L' else -1
    rot(f'braco.{lado}', -frente, 0, sx * abre)
    rot(f'antebraco.{lado}', cot)


def idle(u):
    s = math.sin(TAU * u)
    rot('peito', -1.5 * s)
    rot('cabeca', 1.0 * s)
    pb['pelve'].location = (0, -0.004 * (1 - math.cos(TAU * u)), 0)
    for lado, k in (('L', 1), ('R', -1)):
        braco_base(lado, 6 + 1.5 * s, -32 - 2 * s, 6)
        rot(f'mao.{lado}', -8)


def passada(u, amp_coxa, amp_braco, cot, incl, bob, joelho):
    s, c = math.sin(TAU * u), math.cos(TAU * u)
    # pelve: desce no apoio (pernas abertas) e sobe na passagem; gira um pouco com o quadril
    pb['pelve'].location = (0, bob * math.cos(2 * TAU * u) - bob, 0)
    rot('pelve', incl * 0.4, 7 * s * amp_coxa / 30, 2.5 * s)
    rot('coluna', incl * 0.6, -5 * s * amp_coxa / 30)
    rot('peito', 0, -4 * s * amp_coxa / 30, -1.5 * s)
    rot('cabeca', -incl * 0.8, 2 * s)
    for lado, k in (('L', 1), ('R', -1)):
        fr = k * s                                    # +1 = esta perna na frente
        bal = k * c                                   # +1 = esta perna vindo para a frente (balanço)
        rot(f'coxa.{lado}', -amp_coxa * fr - incl * 0.3)
        rot(f'canela.{lado}', 6 + joelho * max(0.0, bal) ** 1.3 + 8 * max(0.0, -fr))
        rot(f'pe.{lado}', -6 * max(0.0, bal) + 12 * max(0.0, -fr) * max(0.0, -bal) - 8 * max(0.0, fr))
        # braço oposto à perna
        braco_base(lado, -amp_braco * fr + incl * 0.4, cot - 12 * max(0.0, -fr), 7)
        rot(f'mao.{lado}', -10)


def walk(u):
    passada(u, amp_coxa=30, amp_braco=24, cot=-48, incl=4, bob=0.03, joelho=48)


def run(u):
    passada(u, amp_coxa=46, amp_braco=40, cot=-88, incl=14, bob=0.055, joelho=88)


def cast(u):
    idle(0.0)
    # estende a mão direita para a frente: sobe rápido (0..0,25), segura e volta
    e = min(1.0, u / 0.22) if u < 0.55 else max(0.0, 1 - (u - 0.55) / 0.45)
    e = e * e * (3 - 2 * e)
    braco_base('R', 6 + 78 * e, -32 + 22 * e, 6 - 10 * e)
    rot('mao.R', -8 - 60 * e)              # palma para a frente (dobra o punho para cima)
    rot('peito', 0, 12 * e)                # o ombro direito avança
    braco_base('L', 6 + 10 * e, -32 - 20 * e, 6)


def swim(u):
    s, c = math.sin(TAU * u), math.cos(TAU * u)
    rot('pelve', -55)                      # corpo deitado na água
    rot('cabeca', 40)
    # braçada de peito: braços à frente, abrem e voltam ao peito
    a = 0.5 - 0.5 * c                      # 0 = estendidos à frente, 1 = recolhidos
    for lado, k in (('L', 1), ('R', -1)):
        rot(f'braco.{lado}', -150 + 60 * a, 0, k * (8 + 45 * math.sin(math.pi * min(1.0, u * 1.6))))
        rot(f'antebraco.{lado}', -15 - 85 * a)
        rot(f'coxa.{lado}', 10 * s * k)
        rot(f'canela.{lado}', 20 + 25 * max(0.0, -s * k))


# ---- braços da PRIMEIRA PESSOA: no jogo, os braços são desenhados presos à câmera. Pendurados ao lado do
# corpo eles nunca entrariam no quadro; aqui ficam erguidos, com os punhos à frente do peito (guarda de
# cavaleiro), e balançam com a mesma passada das pernas. Só os ossos dos braços importam nestas ações.
def fp_braco(lado, frente, cot, abre, mao=-12.0):
    braco_base(lado, frente, cot, abre)
    rot(f'mao.{lado}', mao, 0, (1 if lado == 'L' else -1) * -10)


def fp_idle(u):
    s = math.sin(TAU * u)
    for lado, k in (('L', 1), ('R', -1)):
        fp_braco(lado, 52 + 2 * s, -82 - 3 * s, 11)


def fp_passada(u, amp, base, cot, sobe):
    s, c = math.sin(TAU * u), math.cos(TAU * u)
    for lado, k in (('L', 1), ('R', -1)):
        fr = -k * s                                   # o braço vai à frente quando a perna oposta vai
        fp_braco(lado, base + amp * fr, cot - sobe * max(0.0, fr), 11 + 3 * k * c)


def fp_walk(u):
    fp_passada(u, amp=6, base=52, cot=-80, sobe=6)


def fp_run(u):
    fp_passada(u, amp=10, base=56, cot=-92, sobe=8)


def fp_cast(u):
    fp_idle(0.0)
    e = min(1.0, u / 0.22) if u < 0.55 else max(0.0, 1 - (u - 0.55) / 0.45)
    e = e * e * (3 - 2 * e)
    fp_braco('R', 52 + 36 * e, -82 + 76 * e, 11 - 13 * e, -12 - 55 * e)    # o braço direito se estende
    fp_braco('L', 52 - 8 * e, -82 - 8 * e, 11 + 4 * e)                     # o esquerdo recua um pouco


# ---- agachar e pular
AGACHA = 0.32          # quanto o quadril desce (m); no jogo o olho desce junto (CROUCH_DROP)


def pernas_agachado(lado, frente=0.0, sobe=0.0):
    """Perna dobrada com o quadril AGACHA mais baixo: coxa para a frente, joelho dobrado, pé no chão.
    frente gira a perna inteira (passada agachada); sobe dobra mais o joelho (perna no ar)."""
    rot(f'coxa.{lado}', -58 - frente - sobe)
    rot(f'canela.{lado}', 104 + 1.6 * sobe)
    rot(f'pe.{lado}', -46 + frente - 0.4 * sobe)       # coxa + canela + pé = 0: o pé fica plano


def crouch(u):
    s = math.sin(TAU * u)
    pb['pelve'].location = (0, -AGACHA - 0.005 * (1 - math.cos(TAU * u)), 0)
    rot('coluna', 22)                      # o tronco se inclina para a frente
    rot('peito', 4 - 1.5 * s)
    rot('cabeca', -24)                     # o olhar continua no horizonte
    for lado, k in (('L', 1), ('R', -1)):
        pernas_agachado(lado)
        rot(f'coxa.{lado}', -58, 0, k * 8)  # joelhos um pouco abertos
        braco_base(lado, 26 + 1.5 * s, -62, 10)
        rot(f'mao.{lado}', -8)


def crouch_walk(u):
    s, c = math.sin(TAU * u), math.cos(TAU * u)
    pb['pelve'].location = (0, -AGACHA + 0.015 * math.cos(2 * TAU * u) - 0.015, 0)
    rot('pelve', 0, 5 * s, 2 * s)
    rot('coluna', 24, -4 * s)
    rot('cabeca', -26, 2 * s)
    for lado, k in (('L', 1), ('R', -1)):
        fr, bal = k * s, k * c
        pernas_agachado(lado, frente=18 * fr, sobe=22 * max(0.0, bal))
        braco_base(lado, 26 - 14 * fr, -62, 10)
        rot(f'mao.{lado}', -8)


def jump(u):
    # no ar: uma perna recolhida à frente, a outra estendida para trás, braços abertos para o equilíbrio
    s = math.sin(TAU * u)
    rot('coluna', 6)
    rot('coxa.L', -62 - 3 * s)
    rot('canela.L', 78)
    rot('pe.L', 20)
    rot('coxa.R', 8)
    rot('canela.R', 42 + 3 * s)
    rot('pe.R', 25)
    for lado, k in (('L', 1), ('R', -1)):
        braco_base(lado, 22 + 3 * s, -48, 34)
        rot(f'mao.{lado}', -10)


def fp_jump(u):
    s = math.sin(TAU * u)
    for lado, k in (('L', 1), ('R', -1)):
        fp_braco(lado, 66 + 3 * s, -70, 24)      # os punhos sobem e se abrem no ar


acao('Idle', 2.4, idle)
acao('Crouch', 2.4, crouch)
acao('CrouchWalk', 1.0, crouch_walk)
acao('Jump', 1.2, jump)
acao('FP_Jump', 1.2, fp_jump)
acao('FP_Idle', 2.4, fp_idle)
acao('FP_Walk', 1.0, fp_walk)
acao('FP_Run', 0.7, fp_run)
acao('FP_Cast', 0.5, fp_cast, passos=15)
acao('Walk', 1.0, walk)
acao('Run', 0.7, run)
acao('Cast', 0.5, cast, passos=15)
acao('Swim', 1.4, swim)

# ------------------------------------------------------------------ salvar e exportar
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
bpy.ops.object.select_all(action='DESELECT')
corpo.select_set(True)
rig.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB', use_selection=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_apply=False, export_yup=True,
                          export_skins=True, export_materials='EXPORT', export_force_sampling=True)
print('GLB:', OUT_GLB)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
print('BLEND:', OUT_BLEND)
