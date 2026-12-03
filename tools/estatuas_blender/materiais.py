"""Materiais PBR das estátuas (Cycles): mármore com veios e sujeira nas cavidades, bronze dourado com pátina,
vidro, gemas e a versão envelhecida de cada um para as ruínas.

Texturas: Poly Haven (CC0) - marble_01 (mármore polido) e marble_cliff_01 (mármore gasto), projetadas em caixa
(triplanar) nas coordenadas do objeto, para não precisar de UV nas malhas geradas."""
import bpy, os

PH = r"C:\Users\hecla\Desktop\UFCIMG\8° Período\CG\trabalho_final_transcendencia\assets\models\src\estatuas\baixados\polyhaven"


def _img(nome, cor=True):
    p = os.path.join(PH, nome)
    im = bpy.data.images.get(nome) or bpy.data.images.load(p, check_existing=True)
    if not cor:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _hex(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


class N:
    """Ajudante para montar a árvore de nós."""
    def __init__(self, m):
        self.t = m.node_tree
        self.t.nodes.clear()
        self.x = 0

    def __call__(self, tipo, **kw):
        n = self.t.nodes.new(tipo)
        for k, v in kw.items():
            if k in n.inputs:
                n.inputs[k].default_value = v
            else:
                setattr(n, k, v)
        return n

    def l(self, a, b):
        self.t.links.new(a, b)


def _tex(n, coord, imagem, escala, cor=True):
    mp = n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (escala,) * 3
    n.l(coord, mp.inputs['Vector'])
    tx = n('ShaderNodeTexImage', image=_img(imagem, cor), projection='BOX', projection_blend=0.35)
    n.l(mp.outputs['Vector'], tx.inputs['Vector'])
    return tx


def marmore(nome, tom='#f2ede4', veio=0.9, ruina=False, escala=0.8, sss=0.08):
    """Mármore: textura de veios (marble_01) tingida, AO escurecendo as cavidades, bordas mais claras (Bevel),
    um pouco de subsuperfície. Na ruína mistura o marble_cliff_01 (gasto e manchado) e muito mais sujeira."""
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    n = N(m)
    out = n('ShaderNodeOutputMaterial')
    bs = n('ShaderNodeBsdfPrincipled')
    co = n('ShaderNodeTexCoord')
    dif = _tex(n, co.outputs['Object'], 'marble_01_diff_2k.jpg', escala)
    rou = _tex(n, co.outputs['Object'], 'marble_01_rough_2k.jpg', escala, False)
    # tinge: veios (escuros na textura) viram cinza-azulado suave sobre o tom do deus
    bw = n('ShaderNodeRGBToBW'); n.l(dif.outputs['Color'], bw.inputs[0])
    ramp = n('ShaderNodeValToRGB'); n.l(bw.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.30, _hex('#6f6a68')
    e[1].position, e[1].color = 0.80, _hex(tom)
    veios = n('ShaderNodeMix', data_type='RGBA', blend_type='MIX')
    veios.inputs['Factor'].default_value = veio
    veios.inputs[6].default_value = _hex(tom)
    n.l(ramp.outputs['Color'], veios.inputs[7])
    base = veios.outputs[2]
    if ruina:
        gas = _tex(n, co.outputs['Object'], 'marble_cliff_01_diff_2k.jpg', escala * 0.8)
        nz = n('ShaderNodeTexNoise', noise_dimensions='3D'); nz.inputs['Scale'].default_value = 1.6
        nz.inputs['Detail'].default_value = 6
        n.l(co.outputs['Object'], nz.inputs['Vector'])
        mk = n('ShaderNodeMapRange'); mk.inputs['From Min'].default_value = 0.42; mk.inputs['From Max'].default_value = 0.62
        n.l(nz.outputs['Fac'], mk.inputs['Value'])
        mix = n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
        n.l(mk.outputs['Result'], mix.inputs['Factor'])
        n.l(base, mix.inputs[6]); n.l(gas.outputs['Color'], mix.inputs[7])
        base = mix.outputs[2]
    # sujeira nas cavidades (AO) e bordas gastas mais claras (Bevel x normal)
    ao = n('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.10 if not ruina else 0.18
    aor = n('ShaderNodeMapRange'); aor.inputs['From Min'].default_value = 0.2; aor.inputs['From Max'].default_value = 1.0
    aor.inputs['To Min'].default_value = 0.0; aor.inputs['To Max'].default_value = 1.0
    n.l(ao.outputs['AO'], aor.inputs['Value'])
    inv = n('ShaderNodeMath', operation='SUBTRACT'); inv.inputs[0].default_value = 1.0
    n.l(aor.outputs['Result'], inv.inputs[1])
    suja = n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    sujk = n('ShaderNodeMath', operation='MULTIPLY'); sujk.inputs[1].default_value = 0.75 if not ruina else 0.95
    n.l(inv.outputs[0], sujk.inputs[0]); n.l(sujk.outputs[0], suja.inputs['Factor'])
    n.l(base, suja.inputs[6]); suja.inputs[7].default_value = _hex('#6d6050' if not ruina else '#4a3e32')
    bev = n('ShaderNodeBevel', samples=6); bev.inputs['Radius'].default_value = 0.012
    geo = n('ShaderNodeNewGeometry')
    dot = n('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    n.l(bev.outputs['Normal'], dot.inputs[0]); n.l(geo.outputs['Normal'], dot.inputs[1])
    ed = n('ShaderNodeMapRange'); ed.inputs['From Min'].default_value = 0.985; ed.inputs['From Max'].default_value = 0.85
    n.l(dot.outputs['Value'], ed.inputs['Value'])
    clara = n('ShaderNodeMix', data_type='RGBA', blend_type='SCREEN')
    edk = n('ShaderNodeMath', operation='MULTIPLY'); edk.inputs[1].default_value = 0.35
    n.l(ed.outputs['Result'], edk.inputs[0]); n.l(edk.outputs[0], clara.inputs['Factor'])
    n.l(suja.outputs[2], clara.inputs[6]); clara.inputs[7].default_value = _hex('#fffaf0')
    n.l(clara.outputs[2], bs.inputs['Base Color'])
    # rugosidade: polido nas partes protegidas, fosco nas expostas (e muito fosco na ruína)
    rr = n('ShaderNodeMapRange')
    rr.inputs['To Min'].default_value = 0.30 if not ruina else 0.6
    rr.inputs['To Max'].default_value = 0.55 if not ruina else 0.9
    n.l(rou.outputs['Color'], rr.inputs['Value'])
    n.l(rr.outputs['Result'], bs.inputs['Roughness'])
    bs.inputs['Subsurface Weight'].default_value = sss if not ruina else sss * 0.4
    bs.inputs['Subsurface Radius'].default_value = (0.02, 0.015, 0.01)
    bs.inputs['Subsurface Scale'].default_value = 0.05
    bs.inputs['Coat Weight'].default_value = 0.0
    # relevo: grão fino; na ruína, corrosão
    nz2 = n('ShaderNodeTexNoise', noise_dimensions='3D'); nz2.inputs['Scale'].default_value = 60 if not ruina else 28
    nz2.inputs['Detail'].default_value = 8
    n.l(co.outputs['Object'], nz2.inputs['Vector'])
    bump = n('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12 if not ruina else 0.45
    bump.inputs['Distance'].default_value = 0.004
    n.l(nz2.outputs['Fac'], bump.inputs['Height'])
    n.l(bev.outputs['Normal'], bump.inputs['Normal'])
    n.l(bump.outputs['Normal'], bs.inputs['Normal'])
    n.l(bs.outputs[0], out.inputs['Surface'])
    return m


def bronze(nome, ruina=False, tom='#d9a441'):
    """Bronze dourado; pátina verde nas cavidades (AO) e manchas (ruído). Na ruína a pátina toma conta."""
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    n = N(m)
    out = n('ShaderNodeOutputMaterial'); bs = n('ShaderNodeBsdfPrincipled')
    co = n('ShaderNodeTexCoord')
    ao = n('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.05
    nz = n('ShaderNodeTexNoise', noise_dimensions='3D'); nz.inputs['Scale'].default_value = 9
    nz.inputs['Detail'].default_value = 7
    n.l(co.outputs['Object'], nz.inputs['Vector'])
    inv = n('ShaderNodeMath', operation='SUBTRACT'); inv.inputs[0].default_value = 1.0
    n.l(ao.outputs['AO'], inv.inputs[1])
    soma = n('ShaderNodeMath', operation='ADD')
    n.l(inv.outputs[0], soma.inputs[0])
    nzk = n('ShaderNodeMapRange'); nzk.inputs['From Min'].default_value = 0.55 if not ruina else 0.46
    nzk.inputs['From Max'].default_value = 0.75 if not ruina else 0.68
    nzk.inputs['To Max'].default_value = 0.35 if not ruina else 0.8
    n.l(nz.outputs['Fac'], nzk.inputs['Value']); n.l(nzk.outputs['Result'], soma.inputs[1])
    cl = n('ShaderNodeClamp'); n.l(soma.outputs[0], cl.inputs['Value'])
    cor = n('ShaderNodeMix', data_type='RGBA'); n.l(cl.outputs[0], cor.inputs['Factor'])
    cor.inputs[6].default_value = _hex(tom); cor.inputs[7].default_value = _hex('#3f8f7a' if not ruina else '#56786b')
    n.l(cor.outputs[2], bs.inputs['Base Color'])
    met = n('ShaderNodeMapRange'); met.inputs['To Min'].default_value = 1.0; met.inputs['To Max'].default_value = 0.0
    n.l(cl.outputs[0], met.inputs['Value']); n.l(met.outputs['Result'], bs.inputs['Metallic'])
    ro = n('ShaderNodeMapRange'); ro.inputs['To Min'].default_value = 0.22; ro.inputs['To Max'].default_value = 0.75
    n.l(cl.outputs[0], ro.inputs['Value']); n.l(ro.outputs['Result'], bs.inputs['Roughness'])
    n.l(bs.outputs[0], out.inputs['Surface'])
    return m


def vidro(nome, tom='#e8f3ff', ruina=False):
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    n = N(m)
    out = n('ShaderNodeOutputMaterial'); bs = n('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = _hex(tom)
    bs.inputs['Transmission Weight'].default_value = 1.0 if not ruina else 0.6
    bs.inputs['Roughness'].default_value = 0.02 if not ruina else 0.35
    bs.inputs['IOR'].default_value = 1.54
    n.l(bs.outputs[0], out.inputs['Surface'])
    return m


def gema(nome, cor, forca=3.0):
    m = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    m.use_nodes = True
    n = N(m)
    out = n('ShaderNodeOutputMaterial'); bs = n('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = _hex(cor)
    bs.inputs['Roughness'].default_value = 0.05
    bs.inputs['Transmission Weight'].default_value = 0.4
    bs.inputs['Emission Color'].default_value = _hex(cor)
    bs.inputs['Emission Strength'].default_value = forca
    n.l(bs.outputs[0], out.inputs['Surface'])
    return m


def pigmento(nome, cor, ruina=False):
    """Restos de policromia sobre o mármore (Croma): a tinta fica fosca e, na ruína, quase some."""
    m = marmore(nome, tom=cor, veio=0.25, ruina=ruina)
    return m


def atribuir(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)


def _base_color_link(m):
    """Liga um misturador entre a cor final do mármore e o BSDF; devolve (árvore, nó Mix, coord, AO invertido)."""
    t = m.node_tree
    bs = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    lk = bs.inputs['Base Color'].links[0]
    src = lk.from_socket
    t.links.remove(lk)
    mix = t.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    t.links.new(src, mix.inputs[6]); t.links.new(mix.outputs[2], bs.inputs['Base Color'])
    co = next(n for n in t.nodes if n.type == 'TEX_COORD')
    ao = next(n for n in t.nodes if n.type == 'AMBIENT_OCCLUSION')
    inv = t.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    t.links.new(ao.outputs['AO'], inv.inputs[1])
    return t, mix, co, inv


def listrado(nome, cores, largura=0.10, ruina=False, tom='#f2eee6', forca=0.75):
    """Mármore com faixas horizontais de policromia (restos de tinta, como nas estátuas antigas pintadas).
    Na ruína a tinta sobrevive só nas cavidades e a túnica volta a ser quase branca."""
    m = marmore(nome, tom=tom, veio=0.6, ruina=ruina)
    t, mix, co, inv = _base_color_link(m)
    sep = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(co.outputs['Object'], sep.inputs[0])
    dv = t.nodes.new('ShaderNodeMath'); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = largura * len(cores)
    t.links.new(sep.outputs['Z'], dv.inputs[0])
    fr = t.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; t.links.new(dv.outputs[0], fr.inputs[0])
    rp = t.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.interpolation = 'CONSTANT'
    el = rp.color_ramp.elements
    while len(el) < len(cores):
        el.new(0.5)
    for i, c in enumerate(cores):
        el[i].position = i / len(cores); el[i].color = _hex(c)
    t.links.new(fr.outputs[0], rp.inputs[0])
    t.links.new(rp.outputs['Color'], mix.inputs[7])
    if ruina:
        k_ = t.nodes.new('ShaderNodeMath'); k_.operation = 'MULTIPLY'; k_.inputs[1].default_value = 0.9
        t.links.new(inv.outputs[0], k_.inputs[0]); t.links.new(k_.outputs[0], mix.inputs['Factor'])
    else:
        mix.inputs['Factor'].default_value = forca
    return m


def manchado(nome, cores, ruina=False, tom='#ebe4d6', escala=9.0):
    """Mármore do avental de ateliê: manchas de tinta (células de Voronoi coloridas, só algumas)."""
    m = marmore(nome, tom=tom, veio=0.4, ruina=ruina)
    t, mix, co, inv = _base_color_link(m)
    vo = t.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = escala
    t.links.new(co.outputs['Object'], vo.inputs['Vector'])
    nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = escala * 1.7
    t.links.new(co.outputs['Object'], nz.inputs['Vector'])
    rp = t.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.interpolation = 'CONSTANT'
    el = rp.color_ramp.elements
    while len(el) < len(cores):
        el.new(0.5)
    for i, c in enumerate(cores):
        el[i].position = i / len(cores); el[i].color = _hex(c)
    t.links.new(vo.outputs['Color'], rp.inputs[0])
    # só parte das células vira mancha
    th = t.nodes.new('ShaderNodeMapRange'); th.inputs['From Min'].default_value = 0.55
    th.inputs['From Max'].default_value = 0.60
    t.links.new(nz.outputs['Fac'], th.inputs['Value'])
    if ruina:
        k_ = t.nodes.new('ShaderNodeMath'); k_.operation = 'MULTIPLY'
        t.links.new(th.outputs['Result'], k_.inputs[0]); t.links.new(inv.outputs[0], k_.inputs[1])
        t.links.new(k_.outputs[0], mix.inputs['Factor'])
    else:
        t.links.new(th.outputs['Result'], mix.inputs['Factor'])
    t.links.new(rp.outputs['Color'], mix.inputs[7])
    return m


def vidro_cor(nome, cor, ruina=False):
    m = vidro(nome, tom=cor, ruina=ruina)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = _hex(cor)
    bs.inputs['Roughness'].default_value = 0.05 if not ruina else 0.3
    return m
