"""Peças comuns das cenas das telas de carregamento (roda DENTRO do Blender).

Cada cena (cena_*.py) monta um quadro estático em Cycles: céu, terreno, névoa volumétrica, modelos baixados
(assets/models/src) e as estátuas/peças modeladas em design/blender. O render sai cru em
assets/sprites/carregamento/cru/<nome>.png e o tratamento de cor é feito depois por pos.py.
"""
import bpy, os, sys, math, random
from mathutils import Vector, Matrix, Euler

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
SRC = os.path.join(RAIZ, 'assets', 'models', 'src')
TEX = os.path.join(RAIZ, 'assets', 'textures')
CRU = os.path.join(RAIZ, 'assets', 'sprites', 'carregamento', 'cru')
os.makedirs(CRU, exist_ok=True)

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RAPIDO = 'rapido' in ARGS          # prévia: metade da resolução e poucas amostras


def render_cfg(amostras=256, w=1920, h=1080):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'OPTIX'; pr.get_devices()
        for d in pr.devices:
            d.use = d.type != 'CPU'
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU indisponível:', e)
    sc.cycles.samples = 48 if RAPIDO else amostras
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPTIX'
    except Exception:
        pass
    sc.cycles.max_bounces = 6
    sc.cycles.volume_bounces = 1
    sc.cycles.volume_step_rate = 4.0 if RAPIDO else 2.0
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 50 if RAPIDO else 100
    sc.render.film_transparent = False
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_depth = '16'
    return sc


def limpar():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def no(nt, tipo, x=0, y=0, **kw):
    n = nt.nodes.new(tipo); n.location = (x, y)
    for k, v in kw.items():
        n.inputs[k].default_value = v
    return n


def mundo_hdri(arquivo, forca=1.0, rot=0.0, tom=None):
    w = bpy.data.worlds.new('Ceu'); bpy.context.scene.world = w
    w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    tc = no(nt, 'ShaderNodeTexCoord', -900); mp = no(nt, 'ShaderNodeMapping', -700)
    mp.inputs['Rotation'].default_value = rot if isinstance(rot, tuple) else (0, 0, rot)
    env = no(nt, 'ShaderNodeTexEnvironment', -500); env.image = bpy.data.images.load(arquivo)
    bg = no(nt, 'ShaderNodeBackground', 0, Strength=forca)
    out = no(nt, 'ShaderNodeOutputWorld', 300)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
    col = env.outputs['Color']
    if tom is not None:                      # multiplica o céu por uma cor (grading no próprio render)
        mx = no(nt, 'ShaderNodeMix', -200); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs['Factor'].default_value = 1.0; mx.inputs[7].default_value = (*tom, 1)
        nt.links.new(col, mx.inputs[6]); col = mx.outputs[2]
    nt.links.new(col, bg.inputs['Color']); nt.links.new(bg.outputs[0], out.inputs['Surface'])
    return w


def mundo_cor(cor, forca=1.0):
    w = bpy.data.worlds.new('Ceu'); bpy.context.scene.world = w
    w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    bg = no(nt, 'ShaderNodeBackground', 0, Strength=forca); bg.inputs['Color'].default_value = (*cor, 1)
    out = no(nt, 'ShaderNodeOutputWorld', 300); nt.links.new(bg.outputs[0], out.inputs['Surface'])
    return w


def sol(elev, azim, forca=4.0, cor=(1.0, 0.85, 0.65), angulo=1.5):
    """Sol vindo da direção (elevação, azimute) em graus; azimute 0 = luz vindo de +Y (de trás da cena)."""
    d = bpy.data.lights.new('Sol', 'SUN'); d.energy = forca; d.color = cor; d.angle = math.radians(angulo)
    o = bpy.data.objects.new('Sol', d); bpy.context.collection.objects.link(o)
    e, a = math.radians(elev), math.radians(azim)
    dirv = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))   # aponta PARA o sol
    o.rotation_euler = (-dirv).to_track_quat('-Z', 'Y').to_euler()
    return o


def disco_sol(elev, azim, dist=1800, raio=26, forca=40, cor=(1.0, 0.8, 0.55)):
    """Disco do sol visível (o Sol do Cycles não aparece na câmera): esfera emissiva longe, na direção dada."""
    e, a = math.radians(elev), math.radians(azim)
    d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=raio, location=d * dist)
    o = bpy.context.object; o.name = 'DiscoSol'
    o.data.materials.append(mat_cor('DiscoSol', cor, emis=cor, forca_emis=forca))
    o.visible_shadow = False
    return o


def luz_ponto(loc, forca, cor, raio=0.3):
    d = bpy.data.lights.new('Ponto', 'POINT'); d.energy = forca; d.color = cor; d.shadow_soft_size = raio
    o = bpy.data.objects.new('Ponto', d); bpy.context.collection.objects.link(o); o.location = loc
    return o


def camera(loc, alvo, lente=35, dof=None, fstop=4.0):
    c = bpy.data.cameras.new('Cam'); c.lens = lente; c.clip_end = 5000
    o = bpy.data.objects.new('Cam', c); bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(alvo) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if dof:
        c.dof.use_dof = True; c.dof.focus_distance = dof; c.dof.aperture_fstop = fstop
    bpy.context.scene.camera = o
    return o


def nevoa(centro, tamanho, densidade=0.02, cor=(0.85, 0.88, 0.95), altura=None, anisotropia=0.55, z0=0.0):
    """Cubo de volume (névoa). Com 'altura', a densidade cai com exp(-(z - z0)/altura): névoa de vale."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object; o.name = 'Nevoa'; o.scale = tamanho
    m = bpy.data.materials.new('Nevoa'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = no(nt, 'ShaderNodeOutputMaterial', 400)
    pv = no(nt, 'ShaderNodeVolumePrincipled', 100); pv.inputs['Color'].default_value = (*cor, 1)
    pv.inputs['Anisotropy'].default_value = anisotropia
    if altura:
        g = no(nt, 'ShaderNodeNewGeometry', -700)
        sep = no(nt, 'ShaderNodeSeparateXYZ', -500); nt.links.new(g.outputs['Position'], sep.inputs[0])
        m1 = no(nt, 'ShaderNodeMath', -320); m1.operation = 'SUBTRACT'; m1.inputs[1].default_value = z0
        nt.links.new(sep.outputs['Z'], m1.inputs[0])
        m2 = no(nt, 'ShaderNodeMath', -160); m2.operation = 'DIVIDE'; m2.inputs[1].default_value = -altura
        nt.links.new(m1.outputs[0], m2.inputs[0])
        m3 = no(nt, 'ShaderNodeMath', 0); m3.operation = 'EXPONENT'; nt.links.new(m2.outputs[0], m3.inputs[0])
        m4 = no(nt, 'ShaderNodeMath', 0, -200); m4.operation = 'MULTIPLY'; m4.inputs[1].default_value = densidade
        nt.links.new(m3.outputs[0], m4.inputs[0]); nt.links.new(m4.outputs[0], pv.inputs['Density'])
    else:
        pv.inputs['Density'].default_value = densidade
    nt.links.new(pv.outputs[0], out.inputs['Volume'])
    o.data.materials.append(m)
    o.visible_shadow = True
    return o


def mat_textura(nome, img, escala=1.0, cor=None, rugosidade=0.9, bump=0.3, var=None):
    """Material com textura de imagem em coordenadas de objeto (repetida), com variação de cor por ruído."""
    m = bpy.data.materials.new(nome); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes['Principled BSDF']; bs.inputs['Roughness'].default_value = rugosidade
    tc = no(nt, 'ShaderNodeTexCoord', -1100); mp = no(nt, 'ShaderNodeMapping', -900)
    mp.inputs['Scale'].default_value = (escala, escala, escala)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    t = no(nt, 'ShaderNodeTexImage', -650); t.image = bpy.data.images.load(img)
    t.projection = 'BOX'; t.projection_blend = 0.3
    nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
    col = t.outputs['Color']
    if var:                                   # manchas grandes de outra cor (variação do terreno)
        nz = no(nt, 'ShaderNodeTexNoise', -650, -300, Scale=var[0], Detail=4.0)
        nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
        rp = no(nt, 'ShaderNodeValToRGB', -450, -300)
        rp.color_ramp.elements[0].position = 0.45; rp.color_ramp.elements[1].position = 0.65
        nt.links.new(nz.outputs['Fac'], rp.inputs['Fac'])
        mx = no(nt, 'ShaderNodeMix', -250); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs[7].default_value = (*var[1], 1)
        nt.links.new(rp.outputs['Color'], mx.inputs['Factor']); nt.links.new(col, mx.inputs[6]); col = mx.outputs[2]
    if cor:
        mx = no(nt, 'ShaderNodeMix', -100); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs['Factor'].default_value = 1.0; mx.inputs[7].default_value = (*cor, 1)
        nt.links.new(col, mx.inputs[6]); col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    if bump:
        bp = no(nt, 'ShaderNodeBump', -100, -400, Strength=bump)
        nt.links.new(t.outputs['Color'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return m


def mat_cor(nome, cor, rug=0.8, metal=0.0, emis=None, forca_emis=0.0):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (*cor, 1); bs.inputs['Roughness'].default_value = rug
    bs.inputs['Metallic'].default_value = metal
    if emis:
        bs.inputs['Emission Color'].default_value = (*emis, 1); bs.inputs['Emission Strength'].default_value = forca_emis
    return m


def terreno(tamanho, sub, altura, escala_ruido, mat, loc=(0, 0, 0), plano=None, semente=0, deform=None):
    """Grade deslocada por ruído fractal. 'plano' = (cx, cy, raio, z): achata um platô circular.
    'deform(x, y) -> dz' soma uma forma livre (vales, encostas)."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=sub, y_subdivisions=sub, size=tamanho, location=loc)
    o = bpy.context.object; o.name = 'Terreno'
    from mathutils import noise
    off = Vector((semente * 13.1, semente * 7.7, 0))
    for v in o.data.vertices:
        p = o.matrix_world @ v.co
        h = noise.fractal(Vector((p.x, p.y, 0)) * escala_ruido + off, 0.55, 2.0, 6) * altura
        if deform:
            h += deform(p.x, p.y)
        if plano:
            cx, cy, r, z = plano
            d = math.hypot(p.x - cx, p.y - cy)
            k = min(1.0, max(0.0, (d - r) / (r * 1.2)))
            k = k * k * (3 - 2 * k)
            h = z * (1 - k) + h * k
        v.co.z += h
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def importar(caminho, loc=(0, 0, 0), rot=(0, 0, 0), escala=1.0, nome=None):
    """Importa .glb/.gltf/.fbx e devolve um vazio-pai com tudo dentro (posição, rotação Z em graus, escala)."""
    antes = set(bpy.data.objects)
    if caminho.lower().endswith('.fbx'):
        bpy.ops.import_scene.fbx(filepath=caminho)
    else:
        bpy.ops.import_scene.gltf(filepath=caminho)
    novos = [o for o in bpy.data.objects if o not in antes]
    pai = bpy.data.objects.new(nome or os.path.basename(caminho), None); bpy.context.collection.objects.link(pai)
    for o in novos:
        if o.parent is None:
            o.parent = pai
    pai.location = loc; pai.rotation_euler = tuple(math.radians(a) for a in rot)
    pai.scale = (escala, escala, escala)
    return pai


def duplicar(pai, loc, rot=0.0, escala=1.0):
    """Cópia ligada (mesmas malhas) de uma hierarquia importada."""
    novo = bpy.data.objects.new(pai.name + '_c', None); bpy.context.collection.objects.link(novo)
    def rec(src, dst_pai):
        for ch in src.children:
            c = ch.copy(); bpy.context.collection.objects.link(c); c.parent = dst_pai
            c.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
            rec(ch, c)
    rec(pai, novo)
    novo.location = loc; novo.rotation_euler = (0, 0, math.radians(rot)); novo.scale = (escala,) * 3
    return novo


def espalhar(pai, n, area, z_de, escala=(0.8, 1.3), semente=1, evitar=None):
    """Espalha n cópias em area=(x0, x1, y0, y1); z_de(x, y) dá a altura do chão; evitar(x, y) -> bool."""
    r = random.Random(semente); out = []
    while len(out) < n:
        x, y = r.uniform(area[0], area[1]), r.uniform(area[2], area[3])
        if evitar and evitar(x, y):
            continue
        out.append(duplicar(pai, (x, y, z_de(x, y)), r.uniform(0, 360), r.uniform(*escala)))
    pai.hide_render = True
    for ch in pai.children_recursive:
        ch.hide_render = True
    return out


def altura_em(obj, x, y):
    """Altura do terreno em (x, y) por raio vertical."""
    inv = obj.matrix_world.inverted()
    o = inv @ Vector((x, y, 2000)); d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    ok, loc, *_ = obj.ray_cast(o, d)
    return (obj.matrix_world @ loc).z if ok else 0.0


def mat_rocha(nome, cor1=(0.32, 0.30, 0.28), cor2=(0.55, 0.52, 0.47), musgo=None, escala=0.6):
    """Rocha procedural: Voronoi + ruído para cor e relevo; 'musgo' cobre as faces voltadas para cima."""
    m = bpy.data.materials.new(nome); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes['Principled BSDF']; bs.inputs['Roughness'].default_value = 0.92
    tc = no(nt, 'ShaderNodeTexCoord', -1200)
    vo = no(nt, 'ShaderNodeTexVoronoi', -950, 200, Scale=escala * 3); nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    nz = no(nt, 'ShaderNodeTexNoise', -950, -100, Scale=escala * 9, Detail=8.0, Roughness=0.65)
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mx = no(nt, 'ShaderNodeMath', -750); mx.operation = 'MULTIPLY_ADD'; mx.inputs[1].default_value = 0.6
    nt.links.new(vo.outputs['Distance'], mx.inputs[0]); nt.links.new(nz.outputs['Fac'], mx.inputs[2])
    rp = no(nt, 'ShaderNodeValToRGB', -550); rp.color_ramp.elements[0].color = (*cor1, 1); rp.color_ramp.elements[1].color = (*cor2, 1)
    rp.color_ramp.elements[0].position = 0.25; rp.color_ramp.elements[1].position = 0.9
    nt.links.new(mx.outputs[0], rp.inputs['Fac'])
    col = rp.outputs['Color']
    if musgo:
        g = no(nt, 'ShaderNodeNewGeometry', -750, -400); sep = no(nt, 'ShaderNodeSeparateXYZ', -550, -400)
        nt.links.new(g.outputs['Normal'], sep.inputs[0])
        nz2 = no(nt, 'ShaderNodeTexNoise', -750, -600, Scale=escala * 4, Detail=6.0)
        nt.links.new(tc.outputs['Object'], nz2.inputs['Vector'])
        ad = no(nt, 'ShaderNodeMath', -380, -450); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.5
        nt.links.new(nz2.outputs['Fac'], ad.inputs[0]); nt.links.new(sep.outputs['Z'], ad.inputs[2])
        r2 = no(nt, 'ShaderNodeValToRGB', -200, -450); r2.color_ramp.elements[0].position = 0.95; r2.color_ramp.elements[1].position = 1.1
        nt.links.new(ad.outputs[0], r2.inputs['Fac'])
        mm = no(nt, 'ShaderNodeMix', -100, 100); mm.data_type = 'RGBA'; mm.inputs[7].default_value = (*musgo, 1)
        nt.links.new(r2.outputs['Color'], mm.inputs['Factor']); nt.links.new(col, mm.inputs[6]); col = mm.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    bp = no(nt, 'ShaderNodeBump', -100, -700, Strength=0.6, Distance=0.3)
    nt.links.new(mx.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return m


def rocha(loc, raio, achatar=(1, 1, 1), mat=None, semente=0, sub=4, rugosidade=0.45):
    """Pedra/penhasco: icosfera deslocada por ruído (forma irregular), com o material de rocha."""
    from mathutils import noise
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1, location=loc)
    o = bpy.context.object; o.name = 'Rocha'
    off = Vector((semente * 3.7, semente * 1.9, semente * 5.3))
    for v in o.data.vertices:
        n = v.co.normalized()
        k = 1 + rugosidade * noise.fractal(n * 1.6 + off, 0.6, 2.1, 5)
        v.co = Vector((n.x * achatar[0], n.y * achatar[1], n.z * achatar[2])) * k
    o.scale = (raio, raio, raio)
    bpy.ops.object.shade_smooth()
    if mat:
        o.data.materials.append(mat)
    return o


def anexar(blend, raizes):
    """Traz de outro .blend as hierarquias cujas raízes estão em 'raizes'; devolve {nome: raiz} (fora do render,
    para servir de molde a duplicar())."""
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    col = bpy.data.collections.new('Moldes'); bpy.context.scene.collection.children.link(col)
    out = {}
    for o in dst.objects:
        if o is None:
            continue
        col.objects.link(o)
    for o in dst.objects:
        if o is not None and o.name in raizes and o.parent is None:
            out[o.name] = o
    for o in col.objects:
        o.hide_render = True
    return out


def duplicar_visivel(pai, loc, rot=(0, 0, 0), escala=1.0):
    """Como duplicar(), mas a cópia é sempre renderizada (o molde fica escondido) e aceita rotação XYZ em graus."""
    novo = duplicar(pai, loc, 0, escala)
    novo.rotation_euler = tuple(math.radians(a) for a in rot)
    for ch in novo.children_recursive:
        ch.hide_render = False
    novo.hide_render = False
    return novo


def deslocar(obj, amp, escala, semente=0, oitavas=5):
    """Desloca os vértices ao longo da normal por ruído fractal (relevo de penhasco)."""
    from mathutils import noise
    off = Vector((semente * 5.1, semente * 2.3, semente * 7.9))
    obj.data.update()
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co
        v.co += v.normal * noise.fractal(p * escala + off, 0.6, 2.1, oitavas) * amp


GIRO_TAPETE = 90


def tapete(alvo, modelos, contagem, escala=(0.3, 0.5), semente=0, peso=None, nome='Tapete'):
    """Espalha modelos (caminhos .gltf) sobre a malha 'alvo' com um sistema de partículas (cabelo + coleção).
    'peso(x, y) -> 0..1' controla a densidade (grupo de vértices)."""
    col = bpy.data.collections.new(nome); bpy.context.scene.collection.children.link(col)
    for cam in modelos:
        p = importar(cam, nome=nome + '_src')
        p.rotation_euler = (0, math.radians(GIRO_TAPETE), 0)   # o eixo X da instância segue a normal
        for o in [p] + list(p.children_recursive):
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
    col.hide_render = False
    lc = bpy.context.view_layer.layer_collection.children[col.name]; lc.exclude = True
    ps_mod = alvo.modifiers.new(nome, 'PARTICLE_SYSTEM'); ps = ps_mod.particle_system
    st = ps.settings; st.type = 'HAIR'; st.use_advanced_hair = True; st.count = contagem; st.hair_length = 1.0
    st.distribution = 'RAND'; st.render_type = 'COLLECTION'; st.instance_collection = col; st.use_collection_pick_random = True
    st.particle_size = (escala[0] + escala[1]) / 2; st.size_random = 1 - escala[0] / escala[1]
    st.use_rotations = True; st.rotation_mode = 'NOR'; st.phase_factor_random = 2.0
    st.use_rotation_instance = True
    ps.seed = semente
    if peso:
        vg = alvo.vertex_groups.new(name=nome)
        for v in alvo.data.vertices:
            p = alvo.matrix_world @ v.co
            w = peso(p.x, p.y)
            if w > 0:
                vg.add([v.index], w, 'REPLACE')
        ps.vertex_group_density = vg.name
    return ps


def renderizar(nome):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(CRU, nome + ('_previa' if RAPIDO else '') + '.png')
    bpy.ops.render.render(write_still=True)
    print('RENDER OK', sc.render.filepath)
