"""
Os Novos Guardiões de Planícia: estátuas dos três criadores do jogo (Adrian, João Francisco e Matheus),
feitas a partir das fotos de referência (pastas na área de trabalho).

    blender --background --python tools/guardioes_blender/guardioes.py [-- rapido] [-- so=Adrian]

Corpo: Human Base Meshes (CC0, realista) com o esqueleto e as ferramentas de pose de tools/estatuas_blender.
Antes da pose o corpo e o rosto são esculpidos por pessoa (largura do tronco, barriga, rosto mais estreito ou
mais redondo, nariz, sorriso). Depois da pose as roupas saem como cascas da própria pele (deslocadas pelas
normais, alisadas para perder a anatomia, empurradas para fora do corpo e engrossadas): paletó, camisa, gravata,
calça, sapatos, jaqueta, camiseta. Cabelo: calota do couro cabeludo com espessura por região (degradê nas
laterais) e cachos em metaballs, ou mechas lisas em tubos; barba e bigode do mesmo jeito. Óculos, brincos e o
copo em ouro. Pedra em cores (mármore branco, negro, cinza, verde, azul) para lembrar as roupas das fotos.

Saídas: design/blender/guardioes_planicia.blend e design/blender/guardioes_*.png
"""
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'estatuas_blender'))
import corpo, rig as R, materiais as MT, montagem as MG, cena as CN   # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
RAPIDO = 'rapido' in ARGS
SO = next((a.split('=', 1)[1] for a in ARGS if a.startswith('so=')), None)
OUT = os.path.join(ROOT, 'design', 'blender')
NIVEL = 2
Z0 = 1.5025            # fenda da boca (repouso)
rng = np.random.default_rng(7)


# ------------------------------------------------------------------ utilidades
def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gauss(P, c, r):
    return np.exp(-np.sum((P - np.asarray(c, float)) ** 2, axis=1) / (2 * r * r))


def setv(me, P):
    me.vertices.foreach_set('co', np.asarray(P, np.float64).ravel())
    me.update()


def normais(me):
    n = len(me.vertices)
    a = np.empty(n * 3)
    me.vertex_normals.foreach_get('vector', a)
    return a.reshape(n, 3)


def ativo(o):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


# ------------------------------------------------------------------ escultura (pose A, malha-base)
def esculpir(P, f):
    """Deforma pontos do corpo na pose A (k = 1). f: dicionário de traços da pessoa."""
    P = P.copy()
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    # tronco: largura e profundidade (os braços vão junto, as mãos ficam de fora)
    w = ss(0.90, 1.02, z) * (1 - ss(1.42, 1.48, z))
    P[:, 0] *= 1 + f.get('tronco_x', 0) * w
    P[:, 1] *= 1 + f.get('tronco_y', 0) * w * (np.abs(x) < 0.22)
    # barriga
    if f.get('barriga'):
        g = gauss(P * [1, 1, 0.8], (0, -0.10, 1.04 * 0.8), 0.11)
        P[:, 1] -= f['barriga'] * g
    # virilha: menos volume (a calça cai reta na frente)
    g = gauss(P, (0, -0.085, 0.865), 0.035)
    P[:, 1] += 0.034 * g
    # pernas mais grossas
    if f.get('pernas'):
        wl = 1 - ss(0.86, 0.96, z)
        cx = np.sign(x) * 0.09
        P[:, 0] = cx + (P[:, 0] - cx) * (1 + f['pernas'] * wl)
        P[:, 1] *= 1 + f['pernas'] * wl
    # cabeça: rosto (abaixo dos olhos) mais estreito / mais largo; crânio um pouco
    cab = (z > 1.445) & (np.abs(x) < 0.12)
    wf = ss(1.445, 1.47, z) * (1 - ss(1.56, 1.62, z))
    P[:, 0] = np.where(cab, P[:, 0] * (1 + f.get('rosto_x', 0) * wf + f.get('cranio_x', 0) * ss(1.55, 1.62, z)), P[:, 0])
    # queixo: mais fino (puxa para dentro dos lados da mandíbula) ou mais largo
    if f.get('queixo'):
        g = gauss(P, (0, -0.12, 1.47), 0.035) * cab
        P[:, 0] *= 1 + f['queixo'] * g
    # nariz proeminente
    if f.get('nariz'):
        g = gauss(P, (0, -0.158, 1.548), 0.013) * cab
        P[:, 1] -= f['nariz'] * g
        P[:, 2] -= f['nariz'] * 0.35 * g
    # sorriso: cantos da boca sobem e abrem, bochechas sobem e vêm para a frente
    if f.get('sorriso'):
        s = f['sorriso']
        for sx in (1, -1):
            g = gauss(P, (sx * 0.024, -0.138, Z0), 0.010) * cab
            P[:, 2] += s * 0.0045 * g
            P[:, 0] += sx * s * 0.0040 * g
            P[:, 1] += s * 0.0015 * g
            g = gauss(P, (sx * 0.036, -0.124, Z0 + 0.024), 0.016) * cab
            P[:, 1] -= s * 0.0035 * g
            P[:, 2] += s * 0.0030 * g
        if f.get('dentes'):
            g = np.exp(-(P[:, 0] / 0.021) ** 4) * np.exp(-((P[:, 2] - Z0) / 0.0065) ** 2) * (P[:, 1] < -0.125) * cab
            P[:, 2] += np.where(P[:, 2] > Z0, 0.0030, -0.0042) * g
            P[:, 1] += 0.0012 * g
        # lábios esticados (boca larga)
        g = gauss(P * [0.5, 1, 1], (0, -0.150, Z0), 0.008) * cab
        P[:, 1] += s * 0.0015 * g
    return P


# ------------------------------------------------------------------ pose e aplicação
def aplicar(o, rg, nivel=NIVEL):
    """Multires no nível dado, região (osso dominante) por vértice, coordenadas de repouso, depois a pose."""
    ativo(o)
    for m in list(o.modifiers):
        if m.type == 'MULTIRES':
            m.levels = m.render_levels = nivel
            bpy.ops.object.modifier_apply(modifier=m.name)
    me = o.data
    n = len(me.vertices)
    nomes = [g.name for g in o.vertex_groups]
    reg = np.full(n, -1, int); best = np.zeros(n)
    for v in me.vertices:
        for ge in v.groups:
            if ge.weight > best[v.index]:
                best[v.index] = ge.weight; reg[v.index] = ge.group
    base = []
    for nm in nomes:
        b = nm.split('.')[0].rstrip('123')
        base.append('mao' if b in R.DEDOS else b)
    lab = np.array([base[i] if i >= 0 else '' for i in reg])
    lado = np.array([(nomes[i].split('.')[-1] if '.' in nomes[i] else 'C') if i >= 0 else 'C' for i in reg])
    rest = corpo.vco(o)
    # matriz da cabeça (repouso -> pose) para os acessórios
    R._upd()
    pb = rg.pose.bones['cabeca']
    Mcab = rg.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()
    for m in list(o.modifiers):
        if m.type == 'ARMATURE':
            bpy.ops.object.modifier_apply(modifier=m.name)
    for e in corpo.OLHOS.get(o.name, []):
        ativo(e)
        for m in list(e.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        e.vertex_groups.clear()
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
    bpy.data.objects.remove(rg, do_unlink=True)
    o.vertex_groups.clear()
    return dict(lab=lab, lado=lado, rest=rest, Mcab=Mcab)


# ------------------------------------------------------------------ cascas (roupa, cabelo, barba)
def casca(o, mask, d, nome, alisar=6, esp=0.006, sub=0, empurra=None, fator=1.0, saia=None, borda_lisa=25):
    """Faces do corpo cujos vértices estão todos na máscara, deslocadas pela normal (d: número ou por vértice),
    alisadas (perdem músculos), empurradas para fora do corpo e engrossadas."""
    me = o.data
    N = normais(me)
    P = corpo.vco(o)
    d = np.broadcast_to(np.asarray(d, float), (len(P),))
    bm = bmesh.new(); bm.from_mesh(me)
    idx = bm.verts.layers.int.new('orig')
    for v in bm.verts:
        v[idx] = v.index
    fora = [v for v in bm.verts if not mask[v.index]]
    bmesh.ops.delete(bm, geom=fora, context='VERTS')
    # tira pontas soltas
    soltas = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=soltas, context='VERTS')
    for v in bm.verts:
        i = v[idx]
        v.co = Vector(P[i] + N[i] * d[i])
    orig_idx = [v[idx] for v in bm.verts]
    m2 = bpy.data.meshes.new(nome); bm.to_mesh(m2); bm.free()
    c = bpy.data.objects.new(nome, m2); bpy.context.scene.collection.objects.link(c)
    off = float(empurra if empurra is not None else min(0.004, d.max() * 0.5))
    arv = _arvore(o)
    Q = corpo.vco(c)
    E = np.empty(len(m2.edges) * 2, np.int64); m2.edges.foreach_get('vertices', E); E = E.reshape(-1, 2)
    bm2 = bmesh.new(); bm2.from_mesh(m2)
    livre = np.array([not v.is_boundary for v in bm2.verts], float); bm2.free()
    if alisar >= 20:
        # pano solto: alisa muito (vira uma forma lisa, encolhida), mede quanto cada ponto precisa subir para
        # ficar fora da pele com folga, espalha essa elevação num envelope liso (nunca abaixo do necessário) e
        # levanta a forma lisa pelas próprias normais. Músculos e vales somem; o pano passa por cima.
        S = laplace(Q, E, livre, alisar, fator * 0.5)
        setv(m2, S); Ns = normais(m2)
        h = np.array([_altura(arv, S[i]) for i in range(len(S))])
        dd = np.array([d[v] for v in orig_idx])
        need = np.maximum(0.0, dd - h)
        L = need.copy()
        for _ in range(25):
            L = np.maximum(need, laplace(L[:, None], E, np.ones(len(L)), 6, 0.5)[:, 0])
        Q = S + Ns * L[:, None]
        Q = empurrar(Q, arv, off)
    else:
        Q = laplace(Q, E, livre, alisar, fator * 0.5) if alisar else Q
        Q = empurrar(Q, arv, off)
    # bordas sem serrilhado: alisa cada borda ao longo dela mesma
    if borda_lisa:
        bm2 = bmesh.new(); bm2.from_mesh(m2)
        Eb = np.array([[e.verts[0].index, e.verts[1].index] for e in bm2.edges if e.is_boundary], np.int64)
        bm2.free()
        if len(Eb):
            nb = np.zeros(len(Q)); nb[Eb.ravel()] = 1
            Q = laplace(Q, Eb, nb, borda_lisa, 0.5)
            Q = empurrar(Q, arv, off)
    setv(m2, Q)
    if saia:
        Q = _saia(m2, Q, arv, off, *saia)
    if esp:
        so = c.modifiers.new('Espessura', 'SOLIDIFY'); so.thickness = esp; so.offset = 1.0
        so.use_even_offset = False; so.use_quality_normals = False
    if sub:
        sb = c.modifiers.new('Sub', 'SUBSURF'); sb.levels = sb.render_levels = sub
    for p in m2.polygons:
        p.use_smooth = True
    MG.converter(c)
    Q = corpo.vco(c)
    if len(Q):
        ext = Q.max(0) - Q.min(0)
        print('casca', nome, len(Q), np.round(ext, 3))
    return c


_ARV = {}
EXCLUIR = {}          # nome do corpo -> máscara de vértices que não contam para empurrar a roupa (mãos nos bolsos)


def _arvore(o):
    if o.name not in _ARV:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
        if o.name in EXCLUIR:
            bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(EXCLUIR[o.name])[0]], context='VERTS')
        bm.normal_update()
        _ARV[o.name] = BVHTree.FromBMesh(bm); bm.free()
    return _ARV[o.name]


def empurrar(Q, arv, off):
    Q = Q.copy()
    for i in range(len(Q)):
        q, nn, _, _ = arv.find_nearest(Vector(Q[i]))
        if q is not None:
            h = (Vector(Q[i]) - q).dot(nn)
            if h < off:
                Q[i] = np.array(q + nn * off)
    return Q


def _saia(m2, Q, arv, off, z_corte, comprimento, abre, passos=5):
    """Estende para baixo a borda de baixo (abaixo de z_corte), abrindo um pouco: barra do paletó."""
    bm = bmesh.new(); bm.from_mesh(m2)
    bm.verts.ensure_lookup_table()
    baixo = [e for e in bm.edges if e.is_boundary and max(v.co.z for v in e.verts) < z_corte]
    if not baixo:
        bm.free(); return Q
    vs = {v for e in baixo for v in e.verts}
    cx = np.mean([v.co.x for v in vs]); cy = np.mean([v.co.y for v in vs])
    borda = baixo
    for k in range(passos):
        r = bmesh.ops.extrude_edge_only(bm, edges=borda)
        novos = [g for g in r['geom'] if isinstance(g, bmesh.types.BMVert)]
        for v in novos:
            dx, dy = v.co.x - cx, v.co.y - cy
            n = math.hypot(dx, dy) or 1.0
            v.co.x += dx / n * abre / passos
            v.co.y += dy / n * abre / passos
            v.co.z -= comprimento / passos
        borda = [g for g in r['geom'] if isinstance(g, bmesh.types.BMEdge) and all(v in novos for v in g.verts)]
    bm.to_mesh(m2); bm.free(); m2.update()
    Q = corpo.vco_me(m2) if hasattr(corpo, 'vco_me') else _vco_me(m2)
    Q = empurrar(Q, arv, off)
    setv(m2, Q)
    return Q


def _vco_me(me):
    n = len(me.vertices); a = np.empty(n * 3); me.vertices.foreach_get('co', a)
    return a.reshape(n, 3)


def _altura(arv, p):
    q, nn, _, _ = arv.find_nearest(Vector(p))
    if q is None:
        return 1.0
    return (Vector(p) - q).dot(nn)


def laplace(Q, E, livre, iters, fator):
    n = len(Q)
    grau = np.bincount(E.ravel(), minlength=n).astype(float)
    grau[grau == 0] = 1
    w = (livre * fator)[:, None]
    for it in range(iters):
        soma = np.zeros_like(Q)
        np.add.at(soma, E[:, 0], Q[E[:, 1]]); np.add.at(soma, E[:, 1], Q[E[:, 0]])
        Q = Q + w * (soma / grau[:, None] - Q)
    return Q


def taubin(Q, E, livre, iters, fator=1.0, lam=0.5, mu=-0.53):
    n = len(Q)
    grau = np.bincount(E.ravel(), minlength=n).astype(float)
    grau[grau == 0] = 1
    w = (livre * fator)[:, None]
    for it in range(iters * 2):
        soma = np.zeros_like(Q)
        np.add.at(soma, E[:, 0], Q[E[:, 1]]); np.add.at(soma, E[:, 1], Q[E[:, 0]])
        L = soma / grau[:, None] - Q
        Q = Q + (lam if it % 2 == 0 else mu) * w * L
    return Q


def deslocar(o, forca, escala, tipo='VORONOI', vg=None, coords=None):
    """Relevo por textura (cachos, fios, barba por fazer)."""
    tx = bpy.data.textures.new(o.name + '_tx', tipo)
    if tipo == 'VORONOI':
        tx.distance_metric = 'DISTANCE'; tx.noise_scale = escala; tx.weight_1 = 1.0
        tx.intensity = 1.0
    else:
        tx.noise_scale = escala
        if hasattr(tx, 'noise_depth'):
            tx.noise_depth = 2
    m = o.modifiers.new('Relevo', 'DISPLACE'); m.texture = tx; m.strength = forca; m.mid_level = 0.5
    if coords is not None:
        m.texture_coords = 'OBJECT'; m.texture_coords_object = coords
    if vg:
        m.vertex_group = vg
    return m


# ------------------------------------------------------------------ cabelo
def linha_cabelo(R_, c, frente=0.635, tempora=0.615, orelha=0.598, atras=0.555, nuca=0.505):
    """Altura (z) da linha do cabelo em cada vértice de repouso, pelo ângulo em volta do eixo da cabeça."""
    phi = np.abs(np.arctan2(R_[:, 0] - c[0], -(R_[:, 1] - c[1])))       # 0 = frente, pi = nuca
    xs = [0.0, 0.45, 0.95, 1.55, 2.1, 2.6, math.pi]
    zs = [frente, frente, tempora, orelha, atras, nuca, nuca]
    return 1.0 + np.interp(phi, xs, zs), phi


def bolas(nome, pts, raios, res=0.0028):
    mb = bpy.data.metaballs.new(nome); mb.resolution = res; mb.render_resolution = res; mb.threshold = 0.6
    ob = bpy.data.objects.new(nome, mb); bpy.context.scene.collection.objects.link(ob)
    for p, r in zip(pts, raios):
        e = mb.elements.new(); e.co = Vector(p); e.radius = r; e.stiffness = 2.0
    bpy.context.view_layer.update()
    ativo(ob)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.view_layer.objects.active
    o.name = nome
    return MG.suave(o)


def espalhar(P, n_alvo, dmin):
    """Amostra pontos bem espalhados (disco de Poisson grosseiro)."""
    ordem = rng.permutation(len(P))
    kd = KDTree(n_alvo + 10)
    out = []
    for i in ordem:
        p = P[i]
        if out:
            kd.balance()
            _, _, dist = kd.find(Vector(p))
            if dist is not None and dist < dmin:
                continue
        kd.insert(Vector(p), len(out)); out.append(i)
        if len(out) >= n_alvo:
            break
        if len(out) % 25 == 0:
            kd2 = KDTree(n_alvo + 10)
            for j, q in enumerate(out):
                kd2.insert(Vector(P[q]), j)
            kd = kd2
    return np.array(out)


# ------------------------------------------------------------------ pessoas
def pedra(nome, tom, veio='#8a8580', forca=0.25, rug=0.38, esc=0.8):
    """Pedra polida colorida: tom firme, veios do marble_01 misturados de leve, AO nas cavidades."""
    m = bpy.data.materials.new(nome); m.use_nodes = True
    n = MT.N(m)
    out = n('ShaderNodeOutputMaterial'); bs = n('ShaderNodeBsdfPrincipled'); co = n('ShaderNodeTexCoord')
    dif = MT._tex(n, co.outputs['Object'], 'marble_01_diff_2k.jpg', esc)
    bw = n('ShaderNodeRGBToBW'); n.l(dif.outputs['Color'], bw.inputs[0])
    ramp = n('ShaderNodeValToRGB'); n.l(bw.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.35, MT._hex(veio)
    e[1].position, e[1].color = 0.75, MT._hex(tom)
    mx = n('ShaderNodeMix', data_type='RGBA', blend_type='MIX'); mx.inputs['Factor'].default_value = forca
    mx.inputs[6].default_value = MT._hex(tom); n.l(ramp.outputs['Color'], mx.inputs[7])
    ao = n('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.05
    mu = n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    inv = n('ShaderNodeMath', operation='SUBTRACT'); inv.inputs[0].default_value = 1.0
    n.l(ao.outputs['AO'], inv.inputs[1])
    k = n('ShaderNodeMath', operation='MULTIPLY'); k.inputs[1].default_value = 0.6
    n.l(inv.outputs[0], k.inputs[0]); n.l(k.outputs[0], mu.inputs['Factor'])
    n.l(mx.outputs[2], mu.inputs[6]); mu.inputs[7].default_value = MT._hex('#2a2420')
    n.l(mu.outputs[2], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rug
    n.l(bs.outputs[0], out.inputs['Surface'])
    return m


def mat_set():
    return dict(
        pele=MT.marmore('G_Pele', tom='#f3ede3', veio=0.85),
        negro=pedra('G_Negro', '#141313', veio='#5a5550', forca=0.35, rug=0.25),
        grafite=pedra('G_Grafite', '#2c2a2a', veio='#6a6560', forca=0.3, rug=0.3),
        cinza=pedra('G_Cinza', '#5f5c59', veio='#c9c5bf', forca=0.35),
        verde=pedra('G_Verde', '#1f5a37', veio='#7fae8a', forca=0.35, rug=0.25),
        azul=pedra('G_Azul', '#3c5674', veio='#8ea2b8', forca=0.3, rug=0.5),
        branco=MT.marmore('G_Branco', tom='#faf7f1', veio=0.95),
        cabelo=pedra('G_Cabelo', '#1d1916', veio='#4a423b', forca=0.3, rug=0.45),
        couro=pedra('G_Couro', '#121111', veio='#3a3633', forca=0.25, rug=0.3),
        ouro=MT.bronze('G_Ouro', tom='#e0b24a'),
        base=MT.marmore('G_Base', tom='#d9d2c4', veio=0.9),
    )


PESSOAS = {
    'Matheus': dict(
        tronco_x=0.11, tronco_y=0.10, barriga=0.055, pernas=0.08, rosto_x=0.05, cranio_x=0.03, queixo=0.04,
        sorriso=0.35, roupa='terno', cor_terno='cinza', cor_gravata='verde', cor_camisa='branco', cor_sapato='marrom',
        cabelo=dict(frente=0.642, tempora=0.616, top=0.026, lado=0.016, nuca=0.013, mechas='matheus'),
        barba=dict(cavanhaque=0.0045, bigode=0.0060), oculos=True,
        plaqueta='MATHEUS'),
    'Joao': dict(
        tronco_x=-0.03, tronco_y=-0.02, rosto_x=0.035, cranio_x=0.01, sorriso=1.0, dentes=True, roupa='jaqueta',
        cabelo=dict(frente=0.645, tempora=0.622, top=0.024, lado=0.014, nuca=0.012, mechas='joao'),
        barba=dict(), plaqueta='JOÃO FRANCISCO'),
    'Adrian': dict(
        tronco_x=-0.05, tronco_y=-0.03, rosto_x=-0.055, cranio_x=-0.02, queixo=-0.06, nariz=0.007, sorriso=1.1, dentes=True,
        roupa='terno', cor_terno='negro', cor_gravata='negro', cor_camisa='grafite',
        cabelo=dict(frente=0.640, tempora=0.630, top=0.014, lado=0.0025, nuca=0.003, cacho=0.0115, n=210,
                    degrade=True),
        barba=dict(cavanhaque=0.0032, bigode=0.0025), brincos=True, copo=True,
        plaqueta='ADRIAN'),
}
ORDEM = ['Adrian', 'Joao', 'Matheus']


def posar(nome, rg, k):
    ex = {}
    for lado, sx in (('L', 1), ('R', -1)):
        R.mirar(rg, f'coxa.{lado}', (sx * 0.07, 0.0, -1.0))
        R.mirar(rg, f'canela.{lado}', (sx * 0.05, 0.03, -1.0))
    if nome == 'Matheus':
        # mãos cruzadas na frente do corpo (direita sobre a esquerda)
        R.ik2(rg, 'L', (0.045, -0.215, 0.99), (1, 0.4, 0))
        R.ik2(rg, 'R', (-0.035, -0.235, 1.005), (-1, 0.4, 0))
        R.mirar(rg, 'mao.L', (-0.75, -0.35, -0.55))
        R.mirar(rg, 'mao.R', (0.80, -0.30, -0.50))
        R.rolar(rg, 'mao.L', lambda: R.palma(rg, 'L'), (0, 1, 0.2))
        R.rolar(rg, 'mao.R', lambda: R.palma(rg, 'R'), (0, 1, 0.2))
        R.fechar_mao(rg, 'L', 22, polegar=10, polegar_eixo=270)
        R.fechar_mao(rg, 'R', 38, polegar=20, polegar_eixo=270)
        R.girar(rg, 'cabeca', (1, 0, 0), -3)
    elif nome == 'Joao':
        # mãos nos bolsos da calça
        for lado, sx in (('L', 1), ('R', -1)):
            R.ik2(rg, lado, (sx * 0.150, -0.045, 0.905), (sx * 1, 0.6, 0))
            R.mirar(rg, f'mao.{lado}', (sx * -0.25, -0.35, -0.90))
        R.girar(rg, 'cabeca', (0, 1, 0), 4)
        R.girar(rg, 'pescoco', (0, 0, 1), -4)
    elif nome == 'Adrian':
        # esquerda segura o copo baixo, na frente do quadril; cabeça virada para a direita dele, sorrindo
        R.mirar(rg, 'braco.L', (0.14, -0.10, -0.985))
        R.mirar(rg, 'antebraco.L', (-0.30, -0.88, -0.22))
        R.mirar(rg, 'mao.L', (-0.22, -0.96, 0.05))
        R.rolar(rg, 'mao.L', lambda: R.nos(rg, 'L'), (0, 0, 1))
        R.fechar_mao(rg, 'L', 52, polegar=28, polegar_eixo=270)
        pc, ax = R.punho(rg, 'L', k)
        ex['copo'] = (pc, ax)
        R.mirar(rg, 'braco.R', (-0.15, 0.03, -0.99))
        R.mirar(rg, 'antebraco.R', (-0.08, -0.10, -0.99))
        R.fechar_mao(rg, 'R', 18, polegar=6, polegar_eixo=270)
        R.girar(rg, 'pescoco', (0, 0, 1), -16)
        R.girar(rg, 'cabeca', (0, 0, 1), -17)
        R.girar(rg, 'cabeca', (1, 0, 0), -4)
    return ex


# ------------------------------------------------------------------ construção
def vestir(nome, o, f, lab, Rr, M):
    """roupa por cascas da pele (terno ou jaqueta), calça e sapatos. Devolve (pecas, mascaras)."""
    me = o.data
    P = corpo.vco(o)
    zr, xr, yr = Rr[:, 2], Rr[:, 0], Rr[:, 1]
    em = lambda *ns: np.isin(lab, ns)
    pecas = {}            # material -> lista de objetos
    if f['roupa'] == 'jaqueta':
        EXCLUIR[o.name] = np.isin(lab, ['mao'])

    def por(m, ob):
        pecas.setdefault(m, []).append(ob)

    cabeca = em('cabeca')
    pesc = em('pescoco')
    maos = em('mao')
    braco = em('braco', 'antebraco')
    tronco = em('peito', 'coluna', 'clav', 'pelve')
    pernas = em('coxa', 'canela')
    pe = em('pe')
    # ---------------- roupa
    if f['roupa'] == 'terno':
        hem = 0.80
        # decote em V do paletó (camisa e gravata aparecem); fecha num botão em z = 1.06
        wv = np.interp(zr, [1.06, 1.20, 1.36, 1.47], [0.0, 0.040, 0.068, 0.090])
        vdec = (yr < -0.02) & (zr > 1.06) & (np.abs(xr) < wv)
        jaq = (tronco | braco | em('clav')) & (zr > 0.975) & ~vdec
        # punho do paletó um pouco antes do pulso
        jaq &= ~(em('antebraco') & (_dist_pulso(Rr, M) < 0.035))
        por(f['cor_terno'], casca(o, jaq, 0.016, nome + '_Paleto', alisar=288, esp=0.007, saia=(1.05, 0.20, 0.035)))
        # lapelas: faixa ao longo do V, mais saltada
        lap = (yr < -0.02) & (zr > 1.08) & (zr < 1.44) & (np.abs(xr) >= wv) & (np.abs(xr) < wv + 0.050) & tronco
        por(f['cor_terno'], casca(o, lap, 0.023, nome + '_Lapela', alisar=200, esp=0.004))
        # gola do paletó atrás do pescoço
        gola = (pesc | tronco) & (zr > 1.41) & (zr < 1.475) & (yr > -0.03)
        por(f['cor_terno'], casca(o, gola, 0.024, nome + '_GolaPaleto', alisar=40, esp=0.005))
        # camisa: aparece no V e na gola; punhos
        cam = tronco & (zr > 0.98) & (zr < 1.445)
        por(f['cor_camisa'], casca(o, cam, 0.005, nome + '_Camisa', alisar=216, esp=0.003))
        colar = (pesc | tronco) & (zr > 1.425) & (zr < 1.458) & ~((yr < -0.04) & (np.abs(xr) < 0.012))
        por(f['cor_camisa'], casca(o, colar, 0.009, nome + '_Colarinho', alisar=3, esp=0.004))
        punho = em('antebraco') & (_dist_pulso(Rr, M) < 0.045) & (_dist_pulso(Rr, M) > 0.012)
        por(f['cor_camisa'], casca(o, punho, 0.008, nome + '_Punhos', alisar=3, esp=0.003))
        # gravata: faixa estreita no meio do peito, larga embaixo; nó no colarinho
        wg = np.interp(zr, [0.98, 1.08, 1.40, 1.45], [0.040, 0.040, 0.019, 0.016])
        grav = (yr < -0.03) & (np.abs(xr) < wg) & (zr > 1.0) & (zr < 1.455) & (tronco | pesc)
        por(f['cor_gravata'], casca(o, grav, 0.011, nome + '_Gravata', alisar=40, esp=0.004))
        no = (yr < -0.05) & (np.abs(xr) < 0.016) & (zr > 1.425) & (zr < 1.462) & (pesc | tronco)
        por(f['cor_gravata'], casca(o, no, 0.015, nome + '_No', alisar=2, esp=0.004))
        # botão do paletó
        pal = pecas[f['cor_terno']][0]
        hb = MG.ponto_na([MG.bvh(pal)], (float(P[:, 0].mean()), -1.0, 1.035), (0, 1, 0))
        if hb:
            por('ouro', MG.esfera(nome + '_Botao', hb[0] + hb[1] * 0.002, 0.0075, escala=(1, 1, 0.6)))
        calca_top = 1.00
        cor_calca = f['cor_terno']
    else:
        # jaqueta de couro aberta sobre camiseta branca, gola e capuz caído nas costas
        hem = 0.86
        aberta = (yr < -0.02) & (np.abs(xr) < np.interp(zr, [0.86, 1.30, 1.47], [0.065, 0.060, 0.085]))
        jaq = (tronco | braco) & (zr > hem) & ~aberta
        jaq &= ~(em('antebraco') & (_dist_pulso(Rr, M) < 0.02))
        por('couro', casca(o, jaq, 0.013, nome + '_Jaqueta', alisar=252, esp=0.008))
        lap = (yr < -0.02) & (zr > 1.20) & (zr < 1.45) & tronco & ~aberta & \
              (np.abs(xr) < np.interp(zr, [1.20, 1.47], [0.11, 0.13]))
        por('couro', casca(o, lap, 0.020, nome + '_GolaJaqueta', alisar=4, esp=0.005))
        # capuz caído: rolo nas costas abaixo da nuca
        capuz = (tronco | pesc) & (yr > 0.0) & (zr > 1.30) & (zr < 1.47) & (np.abs(xr) < 0.13)
        por('couro', casca(o, capuz, 0.030, nome + '_Capuz', alisar=288, esp=0.010))
        tee = (tronco & (zr > 0.86)) | (pesc & (zr < 1.445))
        por('branco', casca(o, tee, 0.009, nome + '_Camiseta', alisar=200, esp=0.003))
        gola = pesc & (zr > 1.425) & (zr < 1.448)
        por('branco', casca(o, gola, 0.008, nome + '_GolaCamiseta', alisar=2, esp=0.003))
        calca_top = 0.93
        cor_calca = 'azul'
    # calça (do quadril ao tornozelo) e sapatos
    calca = (pernas | (em('pelve', 'coluna') & (zr < calca_top))) & (zr > 0.075)
    por(cor_calca, casca(o, calca, 0.024, nome + '_Calca', alisar=700, esp=0.006))
    if f['roupa'] == 'jaqueta':
        # cinto
        cin = (em('pelve', 'coluna') | pernas) & (zr > 0.925) & (zr < 0.955)
        por('couro', casca(o, cin, 0.015, nome + '_Cinto', alisar=3, esp=0.004))
    sap = (pe | (pernas & (zr < 0.095)))
    por(f.get('cor_sapato') or ('negro' if f['roupa'] == 'terno' and f['cor_terno'] == 'negro' else 'grafite'),
        casca(o, sap, 0.020, nome + '_Sapatos', alisar=900, esp=0.008, fator=0.9))
    return pecas, dict(cabeca=cabeca, pesc=pesc, maos=maos, P=P, me=me, em=em, por=por)


def construir(nome, x0, mt, log=print):
    t0 = time.time()
    f = PESSOAS[nome]
    o = corpo.carregar('male', 'G_' + nome)
    # escultura na malha-base e nos olhos
    P0 = corpo.vco(o)
    setv(o.data, esculpir(P0, f))
    for e in corpo.OLHOS[o.name]:
        Pe = corpo.vco(e)
        setv(e.data, esculpir(Pe, f))
    rg, M = R.criar(o)
    k = M['k']
    ex = posar(nome, rg, k)
    A = aplicar(o, rg)
    lab, lado, Rr, Mcab = A['lab'], A['lado'], A['rest'], A['Mcab']
    log(nome, 'pose', round(time.time() - t0, 1))
    pecas, _m = vestir(nome, o, f, lab, Rr, M)
    cabeca, pesc, maos, P, me, em, por = (_m[k] for k in ('cabeca', 'pesc', 'maos', 'P', 'me', 'em', 'por'))
    zr, xr, yr = Rr[:, 2], Rr[:, 0], Rr[:, 1]
    log(nome, 'roupa', round(time.time() - t0, 1))
    # ---------------- cabelo
    hc = f['cabelo']
    c0 = np.array([0.0, -0.025, 1.575])
    zl, phi = linha_cabelo(Rr, c0, frente=hc['frente'], tempora=hc['tempora'])
    orelha = (np.abs(xr) > 0.074) & (zr < 1.60) & (zr > 1.515) & (yr > -0.07) & (yr < 0.02)
    couro = (cabeca | pesc) & (zr > zl) & ~orelha
    top = ss(1.615, 1.665, zr) * ss(2.6, 1.6, phi) + ss(1.64, 1.67, zr) * 0.6
    top = np.clip(top, 0, 1)
    lado_ = hc['lado'] + (hc['nuca'] - hc['lado']) * ss(1.8, 2.6, phi)
    esp_c = lado_ + (hc['top'] - lado_) * top
    if hc.get('degrade'):
        # degradê: quase pele nas laterais e na nuca até ~3 cm abaixo do volume do topo
        esp_c = np.where(top < 0.15, hc['lado'], esp_c)
    # borda: espessura cai a zero na linha do cabelo (sem degrau)
    esp_c = esp_c * (0.02 + 0.98 * ss(0.0, 0.03, zr - zl))
    cab = casca(o, couro, esp_c, nome + '_Cabelo', alisar=4, esp=0.0, sub=1, empurra=0.0012, fator=0.5)
    MG.converter(cab)
    cabp = [cab]
    if hc.get('cacho'):
        # cachos: bolas espalhadas na calota, densas no topo
        Pc = corpo.vco(cab)
        Nc = normais(cab.data)
        # região de cachos: topo (e um pouco da frente)
        zz = np.array([(Mcab.inverted() @ Vector(p)).z for p in Pc])
        reg = zz > (1.615 if hc.get('degrade') else 1.585)
        idx = np.where(reg)[0]
        r = hc['cacho']
        sel = idx[espalhar(Pc[idx], hc['n'], r * 1.25)]
        pts = Pc[sel] + Nc[sel] * (r * (0.2 + 0.9 * rng.random(len(sel))))[:, None]
        rad = r * (0.85 + 0.35 * rng.random(len(sel))) * 1.30
        cabp.append(bolas(nome + '_Cachos', pts, rad))
    if hc.get('mechas'):
        cabp += mechas(nome, cab, Mcab, mechas_joao() if hc['mechas'] == 'joao' else mechas_matheus())
    if not hc.get('mechas'):
        deslocar(cab, 0.003, 0.010)
    for c in cabp:
        por('cabelo', c)
    log(nome, 'cabelo', round(time.time() - t0, 1))
    # ---------------- barba
    bb = f['barba']
    face = (cabeca | pesc) & (yr < -0.035) & (zr > 1.44)
    labios = (np.abs(xr) < 0.026) & (zr > 1.497) & (zr < 1.533) & (yr < -0.132)
    if bb.get('rala'):
        mand = face & (zr < 1.535) & (zr > 1.445) & ~labios & (np.abs(xr) < 0.074)
        mand &= (zr < 1.505) | (np.abs(xr) > 0.040) | ((zr > 1.528) & (np.abs(xr) < 0.028))
        rala = casca(o, mand, bb['rala'], nome + '_BarbaRala', alisar=1, esp=0.0, sub=0, empurra=0.0006)
        deslocar(rala, 0.0012, 0.0016, tipo='CLOUDS')
        por('cabelo', rala)
    if bb.get('cavanhaque') or bb.get('bigode'):
        # cavanhaque fechado: queixo + bigode, ligados nos cantos da boca; espessura cai a zero nas bordas
        x_, z_ = xr, zr
        e1 = (x_ / 0.030) ** 2 + ((z_ - 1.457) / 0.032) ** 2
        zm = 1.5165 - 16.0 * x_ ** 2
        e2 = ((z_ - zm) / 0.0075) ** 2 + (x_ / 0.033) ** 4
        e3 = ((np.abs(x_) - 0.0285) / 0.0060) ** 2 + ((z_ - 1.494) / 0.016) ** 2
        w1 = np.clip(1 - e1, 0, 1) * (bb.get('cavanhaque', 0) > 0)
        w2 = np.clip(1 - e2, 0, 1) * (bb.get('bigode', 0) > 0)
        w3 = np.clip(1 - e3, 0, 1) * (bb.get('cavanhaque', 0) > 0) * (bb.get('bigode', 0) > 0)
        boca = (np.abs(x_) < 0.0235) & (z_ > 1.487) & (z_ < 1.5085) & (yr < -0.125)
        w = np.maximum(np.maximum(w1 * bb.get('cavanhaque', 0), w2 * bb.get('bigode', 0)),
                       w3 * min(bb.get('cavanhaque', 0), bb.get('bigode', 0)))
        bmask = face & (w > 0) & ~boca
        c = casca(o, bmask, np.sqrt(w / max(w.max(), 1e-9)) * w.max() + 0.0004, nome + '_Barba', alisar=3, esp=0.0,
                  sub=1, empurra=0.0005, borda_lisa=10)
        deslocar(c, 0.0016, 0.0028, tipo='CLOUDS')
        por('cabelo', c)
    # ---------------- acessórios (definidos no repouso da cabeça e levados pela matriz da cabeça)
    olhos = [_olho_centro(e) for e in corpo.OLHOS[o.name]]
    if f.get('oculos'):
        por('ouro', oculos(nome, Rr, me, olhos, Mcab))
    if f.get('brincos'):
        for sx in (1, -1):
            lob = Rr[_perto(Rr, (sx * 0.084, -0.036, 1.527), cond=cabeca)]
            cc = Vector(lob) + Vector((sx * 0.003, 0.0, -0.007))
            a = MG.anel(nome + '_Brinco', cc, (1, 0, 0), (0, 0, 1), 0.0075, 0.0011, n=48)
            a.matrix_world = Mcab @ a.matrix_world
            por('ouro', a)
    if f.get('copo'):
        pc, ax = ex['copo']
        cp, aro = copo(nome, Vector(pc), Vector((0, 0, 1)))
        por('negro', cp); por('ouro', aro)
    # olhos: globos de pedra com pupila entalhada (íris rasa)
    for e in corpo.OLHOS[o.name]:
        MG.suave(e)
        por('pele', e)
    if f['roupa'] == 'jaqueta':
        sem_maos(o, maos)
    if f.get('dentes'):
        abrir_boca(o, Rr, cabeca)
        sel = cabeca & (np.abs(xr) < 0.045) & (zr > 1.475) & (zr < 1.535) & (yr < -0.09)
        por('branco', dentes(nome, kabsch(Rr[sel], P[sel])))
    por('pele', o)
    MG.suave(o)
    # ---------------- juntar por material, pés em z = 0, posição
    objs = []
    for m, lst in pecas.items():
        lst = [MG.converter(x) for x in lst]
        j = MG.juntar(lst, f'{nome}_{m}', mt[m])
        objs.append(j)
    zmin = min((j.matrix_world @ v.co).z for j in objs for v in j.data.vertices)
    for j in objs:
        j.location.z -= zmin
        j.location.x += x0
        j.location.z += CN.PLINTO[2] if False else 0.0
    log(nome, 'pronto', round(time.time() - t0, 1))
    return objs


def kabsch(A, B):
    """Melhor transformação rígida que leva os pontos A nos pontos B (4x4)."""
    ca, cb = A.mean(0), B.mean(0)
    H = (A - ca).T @ (B - cb)
    U, _, Vt = np.linalg.svd(H)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    Rm = Vt.T @ D @ U.T
    M = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            M[i][j] = Rm[i, j]
        M[i][3] = cb[i] - (Rm @ ca)[i]
    return M


def sem_maos(o, maos):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(maos)[0]], context='VERTS')
    bm.to_mesh(o.data); bm.free(); o.data.update()


def abrir_boca(o, Rr, cabeca):
    """Abre a fenda entre os lábios (apaga as faces dela): o sorriso mostra os dentes."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    apagar = []
    for fc in bm.faces:
        ids = [v.index for v in fc.verts]
        c = Rr[ids].mean(axis=0)
        if abs(c[0]) < 0.0205 and abs(c[2] - (Z0 + 8.0 * c[0] ** 2)) < 0.0034 and c[1] < -0.128 and cabeca[ids].all():
            apagar.append(fc)
    print('  boca: faces abertas', len(apagar))
    bmesh.ops.delete(bm, geom=apagar, context='FACES_ONLY')
    bm.to_mesh(o.data); bm.free(); o.data.update()


def dentes(nome, Mcab):
    """Arcada de cima e de baixo atrás dos lábios (repouso da cabeça, levada pela matriz da cabeça)."""
    out = []
    for dz, r in ((0.0026, 0.0034), (-0.0028, 0.0031)):
        xs = np.linspace(-0.019, 0.019, 30)
        pts = [(x, -0.1472 + 34.0 * x * x, Z0 + dz + 6.0 * x * x) for x in xs]
        t = MG.tubo(nome + '_Dentes', pts, [r] * len(pts), ns=12, achatar=0.45, lateral=(0, 0, 1))
        t.matrix_world = Mcab @ t.matrix_world
        out.append(t)
    return MG.juntar(out, nome + '_Dentes')


def _dist_pulso(Rr, M):
    """Distância (repouso) até o pulso mais próximo, para cortar mangas."""
    pl = np.asarray(M['pul'], float)
    d1 = np.linalg.norm(Rr - pl, axis=1)
    d2 = np.linalg.norm(Rr - pl * [-1, 1, 1], axis=1)
    return np.minimum(d1, d2)


def _perto(Rr, p, cond=None):
    d = np.linalg.norm(Rr - np.asarray(p, float), axis=1)
    if cond is not None:
        d = np.where(cond, d, 1e9)
    return int(np.argmin(d))


def _olho_centro(e):
    P = corpo.vco(e)
    return P.mean(axis=0)


def mechas(nome, cab, Mcab, lista):
    """Mechas grossas de mármore (à maneira clássica) assentadas na calota do cabelo. Cada mecha:
    (az0, el0, az1, el1, raio, onda, achatar, subida): azimute 0 = frente, +90 = esquerda dele; elevação 90 = topo
    (passa de 90 para seguir pela nuca). O caminho é projetado na calota pela direção a partir do centro."""
    alvo = MG.bvh(cab)
    cp = Mcab @ Vector((0.0, -0.028, 1.575))
    R3 = Mcab.to_3x3()
    out = []
    for (az0, el0, az1, el1, r, onda, ach, sobe) in lista:
        pts = []
        for t in np.linspace(0, 1, 26):
            az = math.radians(az0 + (az1 - az0) * t + onda * math.sin(t * math.pi * 2.2))
            el = math.radians(el0 + (el1 - el0) * t)
            d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            dp = (R3 @ d).normalized()
            h = MG.ponto_na([alvo], cp + dp * 0.4, -dp)
            if h is None:
                continue
            if sobe >= 0:
                lift = sobe * math.sin(math.pi * t)
            else:
                lift = -sobe * (t / 0.22 if t < 0.22 else 1.0 - 0.85 * (t - 0.22) / 0.78)
            pts.append(np.array(h[0] + h[1] * (r * 0.35 + abs(lift))))
        if len(pts) < 6:
            continue
        P_ = np.array(pts)
        for _ in range(2):
            P_[1:-1] = (P_[:-2] + 2 * P_[1:-1] + P_[2:]) / 4
        nrm = P_ - np.array(cp); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        if sobe >= 0:
            rf = lambda t: r * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 1.6 + 0.08))) * (1 - 0.65 * t ** 3)
        else:
            rf = lambda t: r * (0.35 + 0.65 * min(1.0, t / 0.22)) * (1 - 0.7 * t ** 2.5)
        tub = MG.tubo(nome + '_Mecha', P_, rf, ns=12, achatar=ach, lateral=tuple(np.cross(nrm.mean(0),
                      P_[-1] - P_[0]) / (np.linalg.norm(np.cross(nrm.mean(0), P_[-1] - P_[0])) + 1e-9)))
        out.append(tub)
    return out


def mechas_joao():
    L = []
    # da risca (lado direito dele, az -38) por cima até a esquerda dele
    for i, el in enumerate(np.linspace(52, 128, 9)):
        L.append((-38, el, 70 + 25 * (el > 100), el - 38 + 10 * (el > 100), 0.0125, 4, 0.42, 0.006))
    # franja: da risca, cruzando a testa e caindo para a esquerda dele
    for i, a in enumerate(np.linspace(0, 1, 9)):
        L.append((-42 + 30 * a, 50 - 4 * a, 2 + 55 * a, 21 + 6 * a, 0.0130, 3, 0.40, 0.008))
    # lado direito: da risca descendo para trás da orelha direita
    for el in np.linspace(48, 120, 6):
        L.append((-38, el, -95 - 30 * (el > 90), el - 32, 0.011, 3, 0.42, 0.004))
    # nuca
    for az in np.linspace(140, 220, 6):
        L.append((az * 0.2 + 0, 95, az, 8, 0.011, 4, 0.45, 0.004))
    return L


def mechas_matheus():
    L = []
    # penteado para trás: raiz levantada logo atrás da linha do cabelo, afinando para a nuca, em ondas
    for i, az in enumerate(np.linspace(-68, 68, 15)):
        L.append((az, 44, az * 1.5 + 8 * ((i % 2) * 2 - 1), 150, 0.0150, 8, 0.36, -0.012))
    for i, az in enumerate(np.linspace(-52, 52, 8)):
        L.append((az + 7, 56, az * 1.4, 140, 0.0140, 7, 0.36, -0.016))
    # laterais: da têmpora para trás, por cima da orelha
    for sx in (1, -1):
        for el in (16, 28, 40):
            L.append((sx * 84, el, sx * 150, el + 6, 0.0120, 6, 0.40, -0.006))
    # nuca
    for az in np.linspace(130, 230, 7):
        L.append((az, 70, az, 5, 0.0115, 5, 0.45, 0.004))
    return L


def franja(nome, cab, Mcab, hc):
    """Cabelo liso volumoso: mechas da risca (lado direito dele) penteadas por cima e caindo na testa para a
    esquerda dele. Pontos definidos no repouso, projetados na calota posada."""
    alvo = MG.bvh(cab)
    c_r = Vector((0.0, -0.03, 1.57))
    out = []
    Mi = Mcab
    R3 = Mcab.to_3x3()

    def na(dr, extra):
        d = Vector(dr).normalized()
        dp = (R3 @ d).normalized()
        cp = Mi @ c_r
        h = MG.ponto_na([alvo], cp + dp * 0.4, -dp)
        if h is None:
            return None
        return np.array(h[0] + h[1] * extra)

    for i in range(16):
        u = i / 15
        # raiz na risca (x = -0.035 no repouso) de trás para a frente
        pts = []
        y0 = 0.04 - 0.14 * u
        for t in np.linspace(0, 1, 18):
            # vai da risca para a esquerda dele (+x) e desce na testa nas mechas da frente
            ang_x = -0.30 + 1.15 * t                                   # -x (risca) -> +x
            desce = (u ** 1.6) * (t ** 1.3) * 0.75
            dr = (math.sin(ang_x) * 0.9, y0 - 0.10 * u * t - desce * 0.55, 0.95 - desce)
            p = na(dr, 0.004 + 0.006 * math.sin(math.pi * t) * (1 - 0.5 * u))
            if p is not None:
                pts.append(p)
        if len(pts) > 5:
            P_ = np.array(pts)
            for _ in range(3):
                P_[1:-1] = (P_[:-2] + 2 * P_[1:-1] + P_[2:]) / 4
            out.append(MG.tubo(nome + '_Mecha', P_, lambda t: 0.0075 * (1 - 0.6 * t ** 2) + 0.002, ns=10,
                               achatar=0.45))
    # mechas da franja que caem sobre a testa (lado esquerdo dele)
    for i in range(7):
        a = i / 6
        p0 = (-0.02 + 0.03 * a, -0.85, 0.62)
        p1 = (0.20 + 0.10 * a, -0.95, 0.30)
        p2 = (0.45 + 0.08 * a, -0.85, 0.18 - 0.05 * a)
        pts = []
        for t in np.linspace(0, 1, 16):
            q = (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t * t * np.array(p2)
            pp = na(q, 0.003 + 0.004 * (1 - t))
            if pp is not None:
                pts.append(pp)
        if len(pts) > 5:
            P_ = np.array(pts)
            out.append(MG.tubo(nome + '_Franja', P_, lambda t: 0.0065 * (1 - 0.7 * t) + 0.0015, ns=10, achatar=0.5))
    return out


def oculos(nome, Rr, me, olhos, Mcab):
    """Óculos retangulares de metal fino: aros em volta de cada olho, ponte sobre o nariz, hastes até as orelhas."""
    partes = []
    zc = float(np.mean([e[2] for e in olhos]))
    yf = min(e[1] for e in olhos) - 0.026
    for e in olhos:
        sx = 1 if e[0] > 0 else -1
        cx = e[0] + sx * 0.002
        w, h, r = 0.0255, 0.0185, 0.005
        pts = []
        for i in range(64):
            a = 2 * math.pi * i / 64
            # retângulo arredondado (superelipse)
            cs, sn = math.cos(a), math.sin(a)
            px = w * np.sign(cs) * abs(cs) ** 0.22
            pz = h * np.sign(sn) * abs(sn) ** 0.22
            curva = 0.004 * (px / w) ** 2 * sx * 0 + 0.006 * ((px * sx + w) / (2 * w)) ** 2
            pts.append((cx + px, yf + curva, zc + pz - 0.002))
        partes.append(MG.tubo(nome + '_Aro', pts, [0.0016] * 64, ns=8, ciclico=True))
        # haste: do canto externo até a orelha, rente à cabeça
        x_ext = cx + sx * w
        q0 = (x_ext, yf + 0.006, zc + 0.006)
        q1 = (sx * 0.083, -0.07, zc + 0.008)
        q2 = (sx * 0.088, -0.02, zc + 0.004)
        q3 = (sx * 0.084, 0.005, zc - 0.022)
        partes.append(MG.tubo(nome + '_Haste', MG.bezier(q0, q1, q2, q3, 30), [0.0015] * 30, ns=8))
    xi = min(abs(e[0]) for e in olhos) - 0.025 + 0.002
    ponte = MG.bezier((-xi + 0.002, yf + 0.003, zc + 0.006), (-0.005, yf - 0.004, zc + 0.012),
                      (0.005, yf - 0.004, zc + 0.012), (xi - 0.002, yf + 0.003, zc + 0.006), 20)
    partes.append(MG.tubo(nome + '_Ponte', ponte, [0.0016] * 20, ns=8))
    for p in partes:
        p.matrix_world = Mcab @ p.matrix_world
    return MG.juntar(partes, nome + '_Oculos')


def copo(nome, pc, eixo):
    """Copo baixo (tumbler) dentro da mão fechada; o aro de ouro vai à parte."""
    perfil = [(0.0, -0.042), (0.030, -0.042), (0.033, -0.038), (0.035, 0.040), (0.033, 0.042), (0.031, 0.040),
              (0.030, 0.012), (0.0, 0.012)]
    V, F = [], []
    n = 40
    for r, h in perfil:
        for i in range(n):
            a = 2 * math.pi * i / n
            V.append((r * math.cos(a), r * math.sin(a), h))
    for j in range(len(perfil) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            F.append((a, b, b + n, a + n))
    o = MG.obj(nome + '_Copo', V, F)
    MG.mods(o, sub=1)
    o.location = pc + Vector((0, 0, 0.004))
    aro = MG.anel(nome + '_AroCopo', pc + Vector((0, 0, 0.004 + 0.0395)), (0, 0, 1), (1, 0, 0), 0.0345, 0.0022, n=64)
    return o, aro


# ------------------------------------------------------------------ cena e prévias
def plinto(x, mt, texto):
    objs = []
    for (sx, sy, sz, z) in ((0.95, 0.95, 0.10, 0.05), (0.80, 0.80, 0.50, 0.35), (0.92, 0.92, 0.08, 0.64)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z))
        b = bpy.context.object; b.scale = (sx, sy, sz)
        bv = b.modifiers.new('b', 'BEVEL'); bv.width = 0.012; bv.segments = 3
        objs.append(b)
    pl = MG.juntar(objs, f'Plinto_{texto}', mt['base'])
    tc = bpy.data.curves.new('t_' + texto, 'FONT'); tc.body = texto; tc.align_x = 'CENTER'; tc.align_y = 'CENTER'
    tc.size = 0.075 if len(texto) < 10 else 0.058; tc.extrude = 0.004
    to = bpy.data.objects.new('Nome_' + texto, tc); bpy.context.scene.collection.objects.link(to)
    to.rotation_euler = (math.radians(90), 0, 0); to.location = (x, -0.402, 0.40)
    MT.atribuir(to, mt['ouro'])
    tl = bpy.data.curves.new('g_' + texto, 'FONT'); tl.body = 'NOVO GUARDIÃO DE PLANÍCIA'
    tl.align_x = 'CENTER'; tl.size = 0.026; tl.extrude = 0.002
    lo = bpy.data.objects.new('Titulo_' + texto, tl); bpy.context.scene.collection.objects.link(lo)
    lo.rotation_euler = (math.radians(90), 0, 0); lo.location = (x, -0.402, 0.30)
    MT.atribuir(lo, mt['ouro'])
    return [pl, to, lo]


def principal():
    t0 = time.time()
    CN.nova()
    sc = bpy.context.scene
    sc.view_settings.exposure = -1.2
    if RAPIDO:
        sc.cycles.samples = 48
    mt = mat_set()
    est = bpy.data.collections.new('Estudio'); sc.collection.children.link(est)
    CN.estudio(est)
    nomes = [SO] if SO else ORDEM
    ALT = 0.68
    todos = {}
    for i, nome in enumerate(nomes):
        x0 = (i - (len(nomes) - 1) / 2) * 1.6
        col = bpy.data.collections.new('Guardiao_' + nome); sc.collection.children.link(col)
        objs = construir(nome, x0, mt)
        for j in objs:
            j.location.z += ALT
            CN.mover(j, col)
        for p in plinto(x0, mt, PESSOAS[nome]['plaqueta']):
            CN.mover(p, col)
        todos[nome] = x0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'guardioes_planicia.blend' if not SO else
                                                      f'guardioes_{SO}.blend'))
    print('montado', round(time.time() - t0, 1))
    # prévias
    sc.render.resolution_x, sc.render.resolution_y = (1600, 1000) if not RAPIDO else (1200, 750)
    largura = 1.6 * len(nomes)
    cam = CN.camera(est, 'CamGrupo', (0, 0, 1.45), 4.2 + 1.4 * len(nomes), alt=1.75, lente=50)
    sc.camera = cam
    sc.render.filepath = os.path.join(OUT, 'guardioes_grupo.png' if not SO else f'guardioes_{SO}_corpo.png')
    bpy.ops.render.render(write_still=True)
    sc.render.resolution_x, sc.render.resolution_y = (900, 1100) if not RAPIDO else (600, 740)
    for nome, x0 in todos.items():
        cc = CN.camera(est, 'Cam_' + nome, (x0, 0, 2.27), 1.05, alt=2.30, az=12, lente=85)
        sc.camera = cc
        sc.render.filepath = os.path.join(OUT, f'guardioes_{nome.lower()}_rosto.png')
        bpy.ops.render.render(write_still=True)
        cc = CN.camera(est, 'CamC_' + nome, (x0, 0, 1.55), 3.4, alt=1.7, az=-18, lente=50)
        sc.camera = cc
        sc.render.filepath = os.path.join(OUT, f'guardioes_{nome.lower()}_corpo.png')
        bpy.ops.render.render(write_still=True)
    print('fim', round(time.time() - t0, 1))


if __name__ == '__main__' and 'criadores' not in sys.modules:
    principal()
