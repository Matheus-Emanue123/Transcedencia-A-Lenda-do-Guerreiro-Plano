"""
Portal do Limiar (Fase IX) - o portal amarelo da tela de carregamento "do 2D para o 3D", agora como objeto do
mundo: fica atrás de Sir Lineu quando ele chega ao 3D. Duas versões, lado a lado:

    LIMIAR       - como na tela de carregamento: colunas antigas de mármore (as do templo do Limbo,
                   design/blender/limbo_templo.blend), viga, degraus gastos com musgo, a luz amarela e
                   pedrinhas escuras flutuando em volta.
    TRANSCENDIDO - depois do Limbo: o mesmo portal restaurado como o templo dos deuses: mármore claro, aros e
                   frisos dourados, frontão com o pentagrama das cinco Artes, runas acesas na viga, a luz
                   branco-dourada e, em volta, pedras com veios de ouro e cristais orbitando.

Uso (a partir da raiz do projeto):
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/portal_blender/portal.py [-- rapido]

Saídas: design/blender/portal_planicia.blend e as prévias design/blender/portal_*.png
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', 'telas_carregamento'))
import comum as K  # noqa: E402

DB = os.path.join(K.RAIZ, 'design', 'blender')
RAPIDO = 'rapido' in K.ARGS

# medidas do portal (metros): colunas = base 0,7 + TAMBORES x 1,6 + capitel 0,8 (peças do templo, escala S)
S = 1.0
TAMBORES = 3
VAO = 2.4                # meia largura do vão (centro de cada coluna em x = +-VAO)
DEGRAUS = [(7.4, 4.2, 0.18), (6.6, 3.4, 0.18), (5.8, 2.6, 0.18)]   # largura, profundidade, altura

K.limpar()
sc = K.render_cfg(amostras=96, w=1920, h=1080)
K.mundo_hdri(os.path.join(K.TEX, 'src_polyhaven', 'kloofendal_48d_partly_cloudy_puresky_4k.jpg'), forca=0.35,
             rot=math.radians(30), tom=(0.55, 0.62, 0.78))
K.sol(elev=28, azim=-130, forca=1.6, cor=(1.0, 0.9, 0.78), angulo=2)

pecas = K.anexar(os.path.join(DB, 'limbo_templo.blend'),
                 {'limbo_coluna_base', 'limbo_coluna_tambor', 'limbo_coluna_capitel', 'limbo_viga'})
rr = random.Random(7)

# chão: gramado escuro
chao_m = K.mat_rocha('Chao', cor1=(0.10, 0.14, 0.07), cor2=(0.22, 0.30, 0.12), escala=0.4)
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
bpy.context.object.data.materials.append(chao_m)


def recolorir(raiz, fn):
    """Troca os materiais da cópia (marmore -> outro mármore, ouro -> outro ouro) sem mexer no molde."""
    for o in [raiz] + list(raiz.children_recursive):
        if o.type != 'MESH':
            continue
        o.data = o.data.copy()
        for i, m in enumerate(o.data.materials):
            if m is not None:
                o.data.materials[i] = fn(m)


def portal(cx, transcendido):
    nome = 'Transcendido' if transcendido else 'Limiar'
    col = bpy.data.collections.new(f'Portal_{nome}')
    sc.collection.children.link(col)
    objs = []

    def meu(o):
        objs.append(o)
        return o

    if transcendido:
        marm = K.mat_cor(f'Marmore_{nome}', (0.93, 0.91, 0.87), rug=0.25)
        degr = K.mat_cor(f'Degrau_{nome}', (0.86, 0.84, 0.80), rug=0.35)
    else:
        marm = K.mat_rocha(f'Marmore_{nome}', cor1=(0.42, 0.40, 0.36), cor2=(0.70, 0.67, 0.60),
                           musgo=(0.18, 0.24, 0.10), escala=1.6)
        degr = K.mat_rocha(f'Degrau_{nome}', cor1=(0.25, 0.25, 0.24), cor2=(0.52, 0.50, 0.46),
                           musgo=(0.16, 0.22, 0.09), escala=1.2)
    ouro = K.mat_cor(f'Ouro_{nome}', (1.0, 0.72, 0.28), rug=0.22, metal=1.0)

    def troca(m):
        n = m.name.lower()
        if 'ouro' in n or 'gold' in n or 'dour' in n:
            return ouro if transcendido else K.mat_cor(f'Bronze_{nome}', (0.32, 0.26, 0.16), rug=0.7, metal=0.6)
        return marm

    # degraus
    z = 0.0
    for i, (lx, ly, h) in enumerate(DEGRAUS):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, 0, z + h / 2))
        d = meu(bpy.context.object)
        d.scale = (lx, ly, h)
        bm = d.modifiers.new('chanfro', 'BEVEL'); bm.width = 0.03; bm.segments = 2
        d.data.materials.append(degr)
        z += h
        if transcendido:                     # friso dourado na borda de cada degrau
            bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, -ly / 2 - 0.005, z - 0.03))
            f = meu(bpy.context.object)
            f.scale = (lx * 0.98, 0.02, 0.025)
            f.data.materials.append(ouro)
    ZG = z

    # colunas e viga (peças do templo do Limbo)
    def coluna(x):
        zz = ZG
        for nome_p, alt, giro in [('limbo_coluna_base', 0.7, 0)] + \
                [('limbo_coluna_tambor', 1.6, k * 31) for k in range(TAMBORES)] + [('limbo_coluna_capitel', 0.8, 0)]:
            c = K.duplicar_visivel(pecas[nome_p], (x, 0, zz), (0, 0, giro), S)
            recolorir(c, troca)
            meu(c)
            zz += alt * S
        return zz
    topo = coluna(cx - VAO)
    coluna(cx + VAO)
    vg = K.duplicar_visivel(pecas['limbo_viga'], (cx, 0, topo), (0, 0, 0), S)
    vg.scale = (2 * VAO + 1.6, S * 1.1, S * 1.1)
    recolorir(vg, troca)
    meu(vg)
    zv = topo + 0.55 * S

    # a luz dentro do portal
    alt = topo - ZG
    if transcendido:
        luz = K.mat_cor(f'Luz_{nome}', (1, 1, 1), emis=(1.0, 0.94, 0.80), forca_emis=9)
        # redemoinho suave na luz (ruído na emissão)
        nt = luz.node_tree
        bs = nt.nodes['Principled BSDF']
        nz = K.no(nt, 'ShaderNodeTexNoise', -600, 0, Scale=3.0, Detail=4.0)
        rp = K.no(nt, 'ShaderNodeValToRGB', -350, 0)
        rp.color_ramp.elements[0].color = (1.0, 0.80, 0.45, 1)
        rp.color_ramp.elements[1].color = (1.0, 1.0, 0.95, 1)
        nt.links.new(nz.outputs['Fac'], rp.inputs['Fac'])
        nt.links.new(rp.outputs['Color'], bs.inputs['Emission Color'])
    else:
        luz = K.mat_cor(f'Luz_{nome}', (1, 1, 1), emis=(1.0, 0.80, 0.42), forca_emis=7)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cx, 0.0, ZG + alt / 2))
    pl = meu(bpy.context.object)
    pl.scale = (2 * VAO - 0.7, alt, 1)
    pl.rotation_euler = (math.pi / 2, 0, 0)
    pl.data.materials.append(luz)
    pl.visible_shadow = False
    ar = bpy.data.lights.new(f'Luz_{nome}', 'AREA')
    ar.shape = 'RECTANGLE'
    ar.size, ar.size_y = 2 * VAO - 0.7, alt
    ar.energy = 2600 if transcendido else 1800
    ar.color = (1.0, 0.92, 0.78) if transcendido else (1.0, 0.78, 0.5)
    ao = bpy.data.objects.new(f'Luz_{nome}', ar)
    col.objects.link(ao)
    ao.location = (cx, -0.25, ZG + alt / 2)
    ao.rotation_euler = (-math.pi / 2, 0, 0)

    if transcendido:
        # frontão triangular sobre a viga, com borda dourada e o pentagrama das cinco Artes
        larg = 2 * VAO + 1.6
        h = 1.25
        me = bpy.data.meshes.new('Frontao')
        e = 0.35
        V = [(-larg / 2, -e, 0), (larg / 2, -e, 0), (0, -e, h), (-larg / 2, e, 0), (larg / 2, e, 0), (0, e, h)]
        F = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
        me.from_pydata(V, [], F)
        fr = meu(bpy.data.objects.new('Frontao', me))
        col.objects.link(fr)
        fr.location = (cx, 0, zv)
        fr.data.materials.append(marm)
        for a, b in ((V[0], V[2]), (V[2], V[1]), (V[0], V[1])):
            pa, pb_ = Vector(a), Vector(b)
            mid = (pa + pb_) / 2
            bpy.ops.mesh.primitive_cube_add(size=1, location=(cx + mid.x, -e - 0.02, zv + mid.z))
            br = meu(bpy.context.object)
            br.scale = ((pb_ - pa).length + 0.08, 0.05, 0.07)
            br.rotation_euler = (0, -math.atan2(pb_.z - pa.z, pb_.x - pa.x), 0)
            br.data.materials.append(ouro)
        # medalhão: anel + estrela de cinco pontas (cinco barras)
        mc = Vector((cx, -e - 0.05, zv + h * 0.4))
        R = 0.36
        bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.035, location=mc,
                                         rotation=(math.pi / 2, 0, 0))
        meu(bpy.context.object).data.materials.append(ouro)
        pts = [mc + Vector((R * 0.92 * math.sin(math.radians(90 * 0 + 72 * i * 2 + 0)), 0,
                            R * 0.92 * math.cos(math.radians(144 * i)))) for i in range(5)]
        pts = [mc + Vector((R * 0.92 * math.sin(math.radians(144 * i)), 0, R * 0.92 * math.cos(math.radians(144 * i))))
               for i in range(5)]
        for i in range(5):
            a, b = pts[i], pts[(i + 1) % 5]
            mid = (a + b) / 2
            bpy.ops.mesh.primitive_cube_add(size=1, location=mid)
            br = meu(bpy.context.object)
            br.scale = ((b - a).length, 0.03, 0.035)
            br.rotation_euler = (0, -math.atan2(b.z - a.z, b.x - a.x), 0)
            br.data.materials.append(ouro)
        # runas acesas na face da viga (as cores dos cinco deuses)
        cores = [(1.0, 0.85, 0.3), (0.3, 0.8, 1.0), (1.0, 0.35, 0.6), (0.5, 1.0, 0.5), (1.0, 0.95, 0.75)]
        for i in range(9):
            c = cores[i % 5]
            m = K.mat_cor(f'Runa{i}', c, emis=c, forca_emis=6)
            x = cx + (i - 4) * 0.62
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, -0.62 * S, topo + 0.28 * S))
            ru = meu(bpy.context.object)
            ru.scale = (0.16, 0.02, 0.16)
            ru.rotation_euler = (0, math.radians(45 if i % 2 else 0), 0)
            ru.data.materials.append(m)

    # pedrinhas (e cristais) flutuando em volta do portal
    if transcendido:
        pedra = K.mat_rocha(f'Pedra_{nome}', cor1=(0.55, 0.53, 0.50), cor2=(0.85, 0.83, 0.80), escala=1.4)
        cristal = K.mat_cor(f'Cristal_{nome}', (0.7, 0.9, 1.0), rug=0.05, emis=(0.55, 0.85, 1.0), forca_emis=4)
    else:
        pedra = K.mat_rocha(f'Pedra_{nome}', cor1=(0.10, 0.10, 0.11), cor2=(0.40, 0.39, 0.38), escala=1.2)
    n = 22 if transcendido else 16
    for i in range(n):
        a = i / n * 2 * math.pi + rr.uniform(-0.12, 0.12)
        rx, ry = VAO + 1.6 + rr.uniform(-0.3, 0.6), 1.6 + rr.uniform(-0.3, 0.5)
        zz = ZG + alt * (0.18 + 0.7 * (0.5 + 0.5 * math.sin(a * 2 + i))) + rr.uniform(-0.4, 0.4)
        p = (cx + rx * math.cos(a), ry * math.sin(a), zz)
        if transcendido and i % 3 == 0:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1, location=p)
            o = meu(bpy.context.object)
            o.scale = (0.14, 0.14, 0.30)
            o.rotation_euler = (rr.uniform(-0.4, 0.4), rr.uniform(-0.4, 0.4), rr.uniform(0, 3))
            o.data.materials.append(cristal)
        else:
            o = meu(K.rocha(p, rr.uniform(0.12, 0.32), (1, 1, rr.uniform(0.6, 1)), pedra, semente=30 + i, sub=2))
    for o in objs:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        for ch in o.children_recursive:
            for c in list(ch.users_collection):
                c.objects.unlink(ch)
            col.objects.link(ch)
    return topo


topo = portal(-5.5, False)
portal(5.5, True)
K.nevoa((0, 0, 4), (60, 60, 14), densidade=0.006, cor=(0.85, 0.88, 1.0), altura=3, z0=0, anisotropia=0.6)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(DB, 'portal_planicia.blend'))


def foto(nome, loc, alvo, lente=35):
    K.camera(loc, alvo, lente=lente)
    sc.render.filepath = os.path.join(DB, f'portal_{nome}.png')
    bpy.ops.render.render(write_still=True)


foto('lado_a_lado', (0, -21, 4.2), (0, 0, 3.6), 30)
foto('limiar', (-5.5, -11, 2.6), (-5.5, 0, 3.6), 32)
foto('transcendido', (5.5, -11, 2.6), (5.5, 0, 3.8), 32)
foto('transcendido_detalhe', (8.6, -6.0, 6.0), (5.5, 0, 6.6), 40)
