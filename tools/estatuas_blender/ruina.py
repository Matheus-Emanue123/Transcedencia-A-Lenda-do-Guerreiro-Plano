"""Ruínas: fraturas orgânicas (booleanas com cortadores de superfície irregular), rachaduras fundas em V,
erosão por deslocamento, lascas nas bordas, fragmentos caídos e entulho.

O cortador transfere o próprio material às faces novas, então a pedra recém-partida aparece mais clara e
áspera que a superfície velha, e o bronze partido mostra o metal vivo."""
import bpy, bmesh, math, numpy as np
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree
import materiais as MT
import montagem as MG


def _ruido(p, freq, oit=4, semente=0):
    s, a, f = 0.0, 1.0, freq
    off = Vector((semente * 13.1, semente * 7.7, semente * 3.3))
    for _ in range(oit):
        n = noise.noise(p * f + off)
        s += a * (0.65 * n + 0.35 * (1 - 2 * abs(n)))      # mistura liso + cristas (fratura concoidal)
        a *= 0.5; f *= 2.1
    return s


def fratura_mat(nome='Fratura', tom='#f4f1ea', bronze=False):
    """Superfície recém-partida: mais clara, sem veios marcados, áspera; no bronze, metal vivo."""
    if bronze:
        return MT.bronze(nome, ruina=False, tom='#e6b45a')
    m = MT.marmore(nome, tom=tom, veio=0.35, ruina=False, escala=1.4, sss=0.05)
    return m


def cortador(nome, centro, meia, rot=None, rug=0.04, freq=6.0, cortes=22, semente=1, mat=None, forma='CAIXA'):
    """Volume fechado de superfície irregular: caixa (meia = meias-medidas) ou elipsoide."""
    bm = bmesh.new()
    if forma == 'CAIXA':
        bmesh.ops.create_cube(bm, size=2.0)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cortes, use_grid_fill=True)
    else:
        bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for v in bm.verts:
        v.co = Vector((v.co.x * meia[0], v.co.y * meia[1], v.co.z * meia[2]))
    bm.normal_update()
    R = (rot.to_matrix() if isinstance(rot, Euler) else rot) if rot is not None else Matrix.Identity(3)
    for v in bm.verts:
        w = R @ v.co + Vector(centro)
        v.co = w + (R @ v.normal) * rug * _ruido(w, freq, semente=semente)
    me = bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(o)
    if mat is not None:
        MT.atribuir(o, mat)
    return o


LOG = []


def _bool(o, cut, op, auto=False):
    n0 = len(o.data.vertices)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    m = o.modifiers.new('Quebra', 'BOOLEAN')
    m.operation = op; m.object = cut; m.solver = 'EXACT'
    m.use_hole_tolerant = True
    m.use_self = auto
    try:
        m.material_mode = 'TRANSFER'
    except Exception:
        pass
    bpy.ops.object.modifier_apply(modifier=m.name)
    LOG.append((o.name, cut.name, op, n0, len(o.data.vertices)))
    return o


def separar(o, cut, nome_peca=None, auto=False):
    """Parte o objeto: o que fica dentro do cortador vira um fragmento (devolvido), o resto continua em o."""
    peca = o.copy(); peca.data = o.data.copy()
    for c in o.users_collection:
        c.objects.link(peca)
    peca.name = nome_peca or (o.name + '_frag')
    n0 = len(o.data.vertices)
    _bool(peca, cut, 'INTERSECT', auto=auto)
    if len(peca.data.vertices) < 8:
        bpy.data.objects.remove(peca, do_unlink=True)
        return None
    # a diferença não pode levar muito mais do que o pedaço separado (booleana falhou)
    lim = lambda: len(o.data.vertices) < 0.5 * n0 and len(peca.data.vertices) < 0.4 * n0
    copia = o.data.copy()
    _bool(o, cut, 'DIFFERENCE', auto=auto)
    if lim():
        ruim = o.data; o.data = copia.copy(); bpy.data.meshes.remove(ruim)
        _bool(o, cut, 'DIFFERENCE', auto=True)
        if lim():
            ruim = o.data; o.data = copia; bpy.data.meshes.remove(ruim)
            LOG.append((o.name, cut.name, 'DESFEITO', n0, len(o.data.vertices)))
            bpy.data.objects.remove(peca, do_unlink=True)
            return None
    if copia.users == 0:
        bpy.data.meshes.remove(copia)
    if len(peca.data.vertices) < 8:
        bpy.data.objects.remove(peca, do_unlink=True)
        return None
    return peca


def remover(o, cut, seguro=True):
    """Subtrai o cortador. seguro: se a booleana falhar e levar mais da metade da peça, desfaz."""
    copia = o.data.copy() if seguro else None
    n0 = len(o.data.vertices)
    _bool(o, cut, 'DIFFERENCE')
    if seguro:
        if len(o.data.vertices) < 0.5 * n0:
            ruim = o.data
            o.data = copia.copy()
            bpy.data.meshes.remove(ruim)
            _bool(o, cut, 'DIFFERENCE', auto=True)        # de novo, tratando auto-interseções
            if len(o.data.vertices) < 0.5 * n0:
                ruim = o.data
                o.data = copia
                bpy.data.meshes.remove(ruim)
                LOG.append((o.name, cut.name, 'DESFEITO', n0, len(o.data.vertices)))
                return o
        bpy.data.meshes.remove(copia)
    return o


def apagar(o):
    if o is not None:
        bpy.data.objects.remove(o, do_unlink=True)


def bvh_de(objs):
    return [MG.bvh(o) for o in objs]


def _perto(bvhs, p):
    melhor = None
    for t in bvhs:
        r = t.find_nearest(Vector(p))
        if r[0] is not None and (melhor is None or r[3] < melhor[3]):
            melhor = r
    return melhor


def rachadura(nome, alvos, caminho, profundidade, largura, semente=2, mat=None, zigue=0.35, n=60,
              direcao=(0, 1, 0)):
    """Cortador em V que segue um caminho; cada ponto é projetado na superfície por um raio que entra pela
    direção dada (de fora para dentro), para não pular para a face interna das cascas. A abertura varia ao
    longo do caminho e a linha ziguezagueia como pedra rachada. Devolve o objeto cortador."""
    bv = bvh_de(alvos)
    rnd = np.random.default_rng(semente)
    d = Vector(direcao).normalized()
    C = np.asarray(caminho, float)
    t = np.linspace(0, 1, len(C))
    ts = np.linspace(0, 1, n)
    P = np.stack([np.interp(ts, t, C[:, i]) for i in range(3)], 1)
    pts, nrm = [], []
    for p in P:
        o_ = Vector(p) - d * 2.0
        melhor = None
        for tr in bv:
            h = tr.ray_cast(o_, d, 4.0)
            if h[0] is not None and (melhor is None or h[3] < melhor[3]):
                melhor = h
        if melhor is None:
            continue
        nn = Vector(melhor[1]).normalized()
        if nn.dot(-d) < 0.2:
            nn = (nn + (-d) * 1.5).normalized()
        pts.append(np.array(melhor[0])); nrm.append(np.array(nn))
    pts = np.array(pts); nrm = np.array(nrm)
    for _ in range(2):
        pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
    ok = np.r_[True, np.linalg.norm(np.diff(pts, axis=0), axis=1) > 1e-3]
    pts, nrm = pts[ok], nrm[ok]
    n = len(pts); ts = np.linspace(0, 1, n)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    for _ in range(3):                                   # normais suaves
        nrm = (np.roll(nrm, 1, 0) + 2 * nrm + np.roll(nrm, -1, 0)) / 4
        nrm[0], nrm[-1] = nrm[1], nrm[-2]
        nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    T = np.gradient(pts, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    L = np.cross(T, nrm); L /= np.linalg.norm(L, axis=1)[:, None]
    zz = np.cumsum(rnd.normal(0, 1, n)); zz -= np.linspace(zz[0], zz[-1], n)
    zz = zz / (np.abs(zz).max() + 1e-9) * zigue * largura * 3
    V, F = [], []
    for i in range(n):
        w = largura * (0.35 + 0.65 * math.sin(math.pi * min(1, max(0, ts[i] * 1.05))) ** 0.6) * rnd.uniform(0.7, 1.2)
        c = pts[i] + L[i] * zz[i]
        V += [c + nrm[i] * largura * 2 + L[i] * w / 2, c + nrm[i] * largura * 2 - L[i] * w / 2,
              c - nrm[i] * profundidade * rnd.uniform(0.8, 1.1)]
    for i in range(n - 1):
        a, b = 3 * i, 3 * (i + 1)
        F += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1), (a + 2, a, b, b + 2)]
    F += [(0, 2, 1), (3 * (n - 1), 3 * (n - 1) + 1, 3 * (n - 1) + 2)]
    o = MG.obj(nome, V, F)
    if mat is not None:
        MT.atribuir(o, mat)
    return o


def erodir(o, centro, raio, forca, escala=0.08, semente=0):
    """Desgaste: deslocamento para dentro com ruído, só perto do centro (queda suave até o raio)."""
    g = o.vertex_groups.new(name='erosao')
    c = Vector(centro)
    mw = o.matrix_world
    for v in o.data.vertices:
        d = ((mw @ v.co) - c).length
        if d < raio:
            g.add([v.index], (1 - d / raio) ** 0.7, 'REPLACE')
    tex = bpy.data.textures.new('erosao%d' % semente, 'CLOUDS')
    tex.noise_scale = escala; tex.noise_depth = 4; tex.noise_basis = 'VORONOI_F1'
    m = o.modifiers.new('Erosao', 'DISPLACE')
    m.texture = tex; m.texture_coords = 'GLOBAL'; m.strength = -forca; m.mid_level = 0.0
    m.vertex_group = 'erosao'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)
    if 'erosao' in o.vertex_groups:
        o.vertex_groups.remove(o.vertex_groups['erosao'])
    return o


def desgaste_geral(o, forca, escala=0.25):
    """Pedra inteira corroída de leve (chuva e tempo)."""
    tex = bpy.data.textures.new('tempo', 'CLOUDS')
    tex.noise_scale = escala; tex.noise_depth = 5
    m = o.modifiers.new('Tempo', 'DISPLACE')
    m.texture = tex; m.texture_coords = 'GLOBAL'; m.strength = -forca; m.mid_level = 0.0
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def lascas(alvos, pontos, raio, semente=5, mat=None):
    """Lascas nas bordas: pedrinhas irregulares arrancadas em cada ponto (um cortador só para todos)."""
    rnd = np.random.default_rng(semente)
    cs = []
    for i, p in enumerate(pontos):
        r = raio * rnd.uniform(0.6, 1.3)
        cs.append(cortador('lasca', p, (r, r * rnd.uniform(0.6, 1.0), r * rnd.uniform(0.5, 0.9)),
                           rot=Euler(rnd.uniform(0, 6.28, 3)), rug=r * 0.35, freq=3.0 / r, semente=semente + i,
                           forma='ELIPSE', mat=mat))
    for cut in cs:
        for o in alvos:
            if toca(o, cut):
                remover(o, cut)
        apagar(cut)


def pedra(nome, tam, semente, mat):
    """Pedaço de entulho: icosfera achatada e quebrada por ruído."""
    rnd = np.random.default_rng(semente)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    s = Vector((rnd.uniform(0.7, 1.3), rnd.uniform(0.6, 1.1), rnd.uniform(0.35, 0.7))) * tam
    for v in bm.verts:
        q = Vector((v.co.x * s.x, v.co.y * s.y, v.co.z * s.z))
        q += v.co * tam * 0.35 * _ruido(v.co * 1.7, 1.0, semente=semente)
        # faces planas de fratura: achata contra alguns planos
        for k_ in range(3):
            nrm = Vector(rnd.normal(0, 1, 3)).normalized()
            lim = tam * rnd.uniform(0.35, 0.6)
            dd = q.dot(nrm)
            if dd > lim:
                q -= nrm * (dd - lim)
        v.co = q
    me = bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(o)
    MT.atribuir(o, mat)
    return MG.suave(o)


def apoiar(o, xy, z_chao, rot=None):
    """Gira o objeto em volta do próprio centro e o apoia no chão z_chao, com o centro em xy."""
    me = o.data
    mw = o.matrix_world.copy()
    me.transform(mw)
    o.matrix_world = Matrix.Identity(4)
    cs = [v.co for v in me.vertices]
    c = sum(cs, Vector()) / len(cs)
    me.transform(Matrix.Translation(-c))
    if rot is not None:
        me.transform((rot if isinstance(rot, Matrix) else rot.to_matrix()).to_4x4())
    zmin = min(v.co.z for v in me.vertices)
    me.transform(Matrix.Translation(Vector((xy[0], xy[1], z_chao - zmin))))
    me.update()
    return o


def entulho(col, zonas, mat, semente=11, nome='Entulho'):
    """zonas: lista de (centro_xy, raio, z_chao, quantidade, tamanho). Pedras apoiadas no chão de cada zona."""
    rnd = np.random.default_rng(semente)
    ps = []
    i = 0
    for (cx, cy), r, z, qt, tam in zonas:
        for _ in range(qt):
            a = rnd.uniform(0, 2 * math.pi); d = r * math.sqrt(rnd.uniform(0, 1))
            t = tam * rnd.uniform(0.35, 1.0) ** 1.6
            p = pedra(f'{nome}_{i}', t, semente + i, mat)
            apoiar(p, (cx + d * math.cos(a), cy + d * math.sin(a)), z - t * 0.12,
                   Euler((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 6.28))))
            ps.append(p); i += 1
    o = MG.juntar(ps, nome)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    return o


def copiar(pecas, desloc, sufixo='_Ruina'):
    """Cópia independente das peças (dicionário grupo -> lista) da estátua íntegra, deslocada e com a
    transformação aplicada na malha (cortadores e BVH trabalham no mundo)."""
    out = {}
    for g, lst in pecas.items():
        out[g] = []
        for p in lst:
            q = p.copy(); q.data = p.data.copy()
            q.name = p.name + sufixo
            bpy.context.scene.collection.objects.link(q)
            q.data.transform(Matrix.Translation(Vector(desloc)) @ p.matrix_world)
            q.matrix_world = Matrix.Identity(4)
            out[g].append(q)
    return out


def _caixa(o):
    n = len(o.data.vertices)
    a = np.empty(n * 3); o.data.vertices.foreach_get('co', a)
    a = a.reshape(n, 3)
    M = np.array(o.matrix_world)
    a = a @ M[:3, :3].T + M[:3, 3]
    return Vector(a.min(0)), Vector(a.max(0))


def toca(o, cut, margem=0.0):
    a0, a1 = _caixa(o); b0, b1 = _caixa(cut)
    return all(a0[i] - margem <= b1[i] and b0[i] - margem <= a1[i] for i in range(3))


def separar_lista(lst, cut, nome, auto=False):
    """Parte todas as peças da lista tocadas pelo cortador; os pedaços viram um só fragmento."""
    frags = []
    for o in list(lst):
        if not toca(o, cut):
            continue
        f = separar(o, cut, nome, auto=auto)
        if f is not None:
            frags.append(f)
        if len(o.data.vertices) < 8:
            lst.remove(o); apagar(o)
    if not frags:
        return None
    return MG.juntar(frags, nome)


def remover_lista(lst, cut, seguro=True):
    for o in list(lst):
        if toca(o, cut):
            remover(o, cut, seguro)
            if len(o.data.vertices) < 8:
                lst.remove(o); apagar(o)


def erodir_lista(lst, centro, raio, forca, escala=0.08, semente=0):
    c = Vector(centro)
    for o in lst:
        a0, a1 = _caixa(o)
        q = Vector([min(max(c[i], a0[i]), a1[i]) for i in range(3)])
        if (q - c).length < raio:
            erodir(o, centro, raio, forca, escala, semente)


def trocar_material(o, mapa):
    """Troca os materiais pelo equivalente envelhecido (mapa nome -> material)."""
    for i, s in enumerate(o.material_slots):
        if s.material and s.material.name in mapa:
            o.data.materials[i] = mapa[s.material.name]


def vivos(lst):
    """Remove da lista (no lugar) os objetos que já foram apagados."""
    ok = []
    for x in lst:
        try:
            if x.name in bpy.data.objects:
                ok.append(x)
        except ReferenceError:
            pass
    lst[:] = ok
    return lst
