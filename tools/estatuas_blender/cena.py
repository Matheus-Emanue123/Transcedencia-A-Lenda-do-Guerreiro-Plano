"""Cena de estúdio: Cycles, HDRI de estúdio (Poly Haven CC0), três luzes de área, fundo infinito, coleções,
plintos e câmeras para inspecionar as estátuas."""
import bpy, math, os
from mathutils import Vector
import materiais as MT

PH = MT.PH
DEUSES = ['Origo', 'Lineia', 'Croma', 'Bezia', 'Lumen']
ESPACO = 7.0              # metros entre um deus e o próximo (eixo X)
PAR = 1.55                # meia distância entre a íntegra (x - PAR) e a ruína (x + PAR)
PLINTO = (1.84, 1.84, 0.6)


def nova():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.render.engine = 'CYCLES'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU indisponível:', e)
    sc.cycles.samples = 160
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPTIX'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
    # mundo: HDRI de estúdio fraco (reflexos) + cor escura
    w = bpy.data.worlds.new('Estudio'); sc.world = w
    w.use_nodes = True
    t = w.node_tree; t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputWorld')
    bg = t.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 0.35
    env = t.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(os.path.join(PH, 'studio_small_09_2k.hdr'), check_existing=True)
    t.links.new(env.outputs['Color'], bg.inputs['Color'])
    # a câmera vê um fundo escuro liso; o HDRI só aparece em reflexos e na luz
    lp = t.nodes.new('ShaderNodeLightPath')
    esc = t.nodes.new('ShaderNodeBackground'); esc.inputs['Color'].default_value = (0.02, 0.019, 0.023, 1)
    mx = t.nodes.new('ShaderNodeMixShader')
    t.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
    t.links.new(bg.outputs[0], mx.inputs[1]); t.links.new(esc.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], out.inputs['Surface'])
    return sc


def colecoes():
    sc = bpy.context.scene
    raiz = bpy.data.collections.new('Estatuas_Deuses'); sc.collection.children.link(raiz)
    cols = {}
    for i, d in enumerate(DEUSES):
        c = bpy.data.collections.new(f'Deus_0{i+1}_{d}'); raiz.children.link(c)
        ci = bpy.data.collections.new(f'{d}_Integra'); c.children.link(ci)
        cr = bpy.data.collections.new(f'{d}_Ruinas'); c.children.link(cr)
        cols[d] = (ci, cr)
    est = bpy.data.collections.new('Estudio'); sc.collection.children.link(est)
    return cols, est


def mover(o, col):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)


def posicao(i, ruina):
    return Vector(((i - 2) * ESPACO + (PAR if ruina else -PAR), 0.0, 0.0))


def plinto(col, pos, mat, nome, lascas=None, canto=False):
    """Plinto clássico: base, corpo e cornija com molduras (0,6 m)."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(pos.x, pos.y, 0.05))
    a = bpy.context.object; a.scale = (PLINTO[0] + 0.08, PLINTO[1] + 0.08, 0.10)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(pos.x, pos.y, 0.30))
    b = bpy.context.object; b.scale = (PLINTO[0] - 0.08, PLINTO[1] - 0.08, 0.42)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(pos.x, pos.y, 0.555))
    c = bpy.context.object; c.scale = (PLINTO[0] + 0.06, PLINTO[1] + 0.06, 0.09)
    for o in (a, b, c):
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.015; bv.segments = 3
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
        bpy.ops.object.convert(target='MESH')
        MT.atribuir(o, mat)
    bloco = None
    if lascas:
        import ruina as RU
        RU.lascas([a, b, c], lascas, 0.12, mat=mat)
    if canto:
        import ruina as RU
        from mathutils import Euler
        cut = RU.cortador('c_canto', pos + Vector((0.85, -0.85, 0.45)), (0.42, 0.40, 0.30), rot=Euler((0.1, -0.15, 0.6)),
                          rug=0.05, freq=4.0, semente=17, mat=mat)
        bloco = RU.separar_lista([a, b, c], cut, nome + '_Canto'); RU.apagar(cut)
        if bloco:
            RU.apoiar(bloco, (pos.x + 1.45, pos.y - 1.05), 0.0, Euler((0.3, 1.2, 0.5)))
            mover(bloco, col)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (a, b, c):
        o.select_set(True)
    bpy.context.view_layer.objects.active = b
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    b.name = nome
    MT.atribuir(b, mat)
    mover(b, col)
    return b


def estudio(col):
    """Fundo infinito escuro e três luzes de área (principal quente, preenchimento frio, recorte)."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    chao = bpy.context.object; chao.name = 'FundoInfinito'
    chao.scale = (60, 1, 1)
    me = chao.data
    import bmesh
    bm = bmesh.new()
    # perfil em L com curva: chão e parede ao fundo
    verts = []
    for i in range(40):
        t = i / 39
        if t < 0.55:
            y, z = -45 + t / 0.55 * 59, 0.0
        else:
            u = (t - 0.55) / 0.45
            ang = u * math.pi / 2
            y, z = 14 + 5 * math.sin(ang), 5 - 5 * math.cos(ang) + u * 8
        verts.append((y, z))
    vs = []
    for x in (-70, 70):
        vs.append([bm.verts.new((x, y, z)) for y, z in verts])
    for i in range(len(verts) - 1):
        bm.faces.new((vs[0][i], vs[1][i], vs[1][i + 1], vs[0][i + 1]))
    bm.to_mesh(me); bm.free()
    chao.scale = (1, 1, 1)
    for p in me.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new('Fundo'); m.use_nodes = True
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.045, 0.042, 0.05, 1); bs.inputs['Roughness'].default_value = 0.8
    MT.atribuir(chao, m)
    mover(chao, col)
    luzes = []
    rig = bpy.data.objects.new('Rig_Luzes', None); col.objects.link(rig)
    for nome, loc, energia, cor, tam in (('Principal', (-7, -8, 8), 4200, (1.0, 0.92, 0.82), 4),
                                         ('Preenchimento', (9, -7, 4), 500, (0.80, 0.86, 1.0), 6),
                                         ('Recorte', (3, 7, 7), 2400, (1.0, 0.95, 0.9), 3)):
        ld = bpy.data.lights.new(nome, 'AREA'); ld.energy = energia; ld.color = cor; ld.size = tam
        lo = bpy.data.objects.new(nome, ld); col.objects.link(lo)
        lo.location = loc
        d = Vector((0, 0, 1.6)) - Vector(loc)
        lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        lo.parent = rig
        luzes.append(lo)
    return rig


def camera(col, nome, alvo, dist, alt=1.9, az=0.0, lente=50, orto=None):
    cd = bpy.data.cameras.new(nome)
    if orto:
        cd.type = 'ORTHO'; cd.ortho_scale = orto
    else:
        cd.lens = lente
    cd.clip_end = 300
    c = bpy.data.objects.new(nome, cd); col.objects.link(c)
    a = Vector(alvo)
    c.location = a + Vector((math.sin(math.radians(az)) * dist, -math.cos(math.radians(az)) * dist, alt - a.z))
    d = a - c.location
    c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return c
