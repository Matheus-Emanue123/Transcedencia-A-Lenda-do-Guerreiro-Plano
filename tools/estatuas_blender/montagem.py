"""Peças e utilidades comuns às estátuas: armas importadas, tubos (chifres, fitas, tranças), calotas (ombreiras),
placas assentadas na roupa, cintos, auréolas, juntar e transformar."""
import bpy, bmesh, math, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import materiais as MT

ARMAS = r"C:\Users\hecla\Desktop\UFCIMG\8° Período\CG\trabalho_final_transcendencia\design\blender\armas_dos_deuses.blend"
# filhos das armas que são efeitos 2D (não viram pedra/metal)
EFEITOS = ('Aura', 'LuzCentelha', 'Halo', 'Horizonte', 'Pinceladas', 'FeixeBranco', 'Cunha')


def obj(nome, V, F, col=None):
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(int(i) for i in f) for f in F])
    me.update()
    o = bpy.data.objects.new(nome, me)
    (col or bpy.context.scene.collection).objects.link(o)
    return o


def suave(o):
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def mods(o, sub=0, espessura=0.0, bevel=0.0):
    if bevel:
        b = o.modifiers.new('Chanfro', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
    if espessura:
        s = o.modifiers.new('Espessura', 'SOLIDIFY'); s.thickness = espessura; s.offset = 0.0
        s.use_even_offset = False; s.use_quality_normals = True
    if sub:
        s = o.modifiers.new('Sub', 'SUBSURF'); s.levels = sub; s.render_levels = sub
    return suave(o)


# ---------------------------------------------------------------- armas
def arma(raiz, mapa, padrao, excluir=EFEITOS):
    """Importa a arma (empty raiz e filhos) de armas_dos_deuses.blend, já em malha, com a raiz na origem.
    mapa: nome do material original -> material da estátua; padrao para os demais. Devolve um objeto por
    material, nas coordenadas locais da raiz."""
    with bpy.data.libraries.load(ARMAS, link=False) as (src, dst):
        dst.objects = list(src.objects)
    todos = [o for o in dst.objects if o is not None]
    r = next(o for o in todos if o.name.startswith(raiz))
    def desc(o):
        for c in o.children:
            yield c
            yield from desc(c)
    filhos = [c for c in desc(r) if not any(c.name.startswith(e) for e in excluir)]
    sc = bpy.context.scene
    for o in [r] + filhos:
        sc.collection.objects.link(o)
    r.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    grupos = {}
    for c in filhos:
        if c.type not in ('MESH', 'CURVE'):
            continue
        ev = c.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(c.matrix_world)
        mat_or = c.material_slots[0].material.name if c.material_slots and c.material_slots[0].material else ''
        alvo = next((m for chave, m in mapa.items() if mat_or.startswith(chave)), padrao)
        grupos.setdefault(alvo.name, (alvo, []))[1].append(me)
    for o in todos:
        bpy.data.objects.remove(o, do_unlink=True)
    saida = []
    for nome, (mat, malhas) in grupos.items():
        for i, me in enumerate(malhas):
            me.name = f'{raiz}_{nome}_{i}'
            o = bpy.data.objects.new(me.name, me)
            sc.collection.objects.link(o)
            MT.atribuir(o, mat)
            saida.append(o)
    return saida


def matriz(origem, eixo_z, eixo_x_aprox, escala):
    """Matriz que leva o eixo Z local para eixo_z, o X para perto de eixo_x_aprox, com escala e origem."""
    z = Vector(eixo_z).normalized()
    x = Vector(eixo_x_aprox); x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4() @ Matrix.Scale(escala, 4)
    m.translation = Vector(origem)
    return m


def transformar(objs, T):
    for o in objs:
        o.matrix_world = T @ o.matrix_world


# ---------------------------------------------------------------- geometria
def _quadros(P):
    """Quadros de transporte paralelo ao longo de um caminho."""
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N = [np.cross(T[0], ref)]; N[0] /= np.linalg.norm(N[0])
    for i in range(1, len(P)):
        n = N[-1] - T[i] * (N[-1] @ T[i])
        N.append(n / np.linalg.norm(n))
    N = np.array(N)
    B = np.cross(T, N)
    return T, N, B


def tubo(nome, P, raios, ns=16, achatar=1.0, tampa=True, lateral=None, ciclico=False):
    """Tubo ao longo do caminho P com raio por ponto (raios: lista ou função de s em [0,1]).
    lateral: direção do eixo largo da seção (achatar encolhe o outro eixo); ciclico: anel fechado."""
    P = np.asarray(P, float)
    n = len(P)
    if callable(raios):
        raios = [raios(i / (n - 1)) for i in range(n)]
    if ciclico:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        _, N, B = _quadros(P)
    else:
        T, N, B = _quadros(P)
    if lateral is not None or ciclico:
        lv = np.asarray(lateral if lateral is not None else [0, 0, 1.0], float)
        N = lv[None, :] - T * (T @ lv)[:, None]
        N /= np.linalg.norm(N, axis=1)[:, None]
        B = np.cross(T, N)
    V, F = [], []
    for i in range(n):
        for j in range(ns):
            a = 2 * math.pi * j / ns
            V.append(P[i] + raios[i] * (math.cos(a) * N[i] + achatar * math.sin(a) * B[i]))
    m = n if ciclico else n - 1
    for i in range(m):
        i2 = (i + 1) % n
        for j in range(ns):
            a, b = i * ns + j, i * ns + (j + 1) % ns
            F.append((a, b, i2 * ns + (j + 1) % ns, i2 * ns + j))
    if tampa and not ciclico:
        V.append(P[0]); V.append(P[-1])
        c0, c1 = len(V) - 2, len(V) - 1
        for j in range(ns):
            F.append((c0, (j + 1) % ns, j))
            F.append((c1, (n - 1) * ns + j, (n - 1) * ns + (j + 1) % ns))
    return suave(obj(nome, V, F))


def circulo(centro, normal, cima, r, n=96):
    nrm = Vector(normal).normalized(); up = Vector(cima); up = (up - nrm * up.dot(nrm)).normalized()
    lat = up.cross(nrm)
    return np.array([Vector(centro) + (math.cos(2 * math.pi * i / n) * up + math.sin(2 * math.pi * i / n) * lat) * r
                     for i in range(n)])


def anel(nome, centro, normal, cima, r, espessura, achatar=1.0, n=96):
    return tubo(nome, circulo(centro, normal, cima, r, n), [espessura] * n, ns=12, achatar=achatar, ciclico=True,
                lateral=normal)


def esfera(nome, centro, r, escala=(1, 1, 1), seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=tuple(centro), segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = nome; o.scale = escala
    return suave(o)


def bezier(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(lambda p: np.asarray(p, float), (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def calota(nome, centro, polo, raio, abertura=80.0, achatar=(1.0, 1.0, 1.0), ns=40, nr=14, frente=(0, -1, 0)):
    """Calota esférica (ombreira, elmo): polo = direção do topo; abertura em graus a partir do polo."""
    w = Vector(polo).normalized()
    u = Vector(frente); u = (u - w * u.dot(w)).normalized()
    v = w.cross(u)
    V, F = [], []
    for i in range(1, nr + 1):
        th = math.radians(abertura) * i / nr
        for j in range(ns):
            ph = 2 * math.pi * j / ns
            d = (math.sin(th) * math.cos(ph) * achatar[0]) * u + (math.sin(th) * math.sin(ph) * achatar[1]) * v \
                + math.cos(th) * achatar[2] * w
            V.append(Vector(centro) + d * raio)
    V.append(Vector(centro) + w * raio * achatar[2])
    P = len(V) - 1
    for j in range(ns):
        F.append((P, j, (j + 1) % ns))
    for i in range(nr - 1):
        for j in range(ns):
            a, b = i * ns + j, i * ns + (j + 1) % ns
            F.append((a, a + ns, b + ns, b))
    return suave(obj(nome, V, F))


def bvh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free(); ev.to_mesh_clear()
    return t


def anel_na_superficie(alvos, centro, eixo, raio_busca, n=96):
    """Pontos e normais na superfície de alvos (BVHs), em volta do eixo, raio a raio de fora para dentro."""
    e = Vector(eixo).normalized()
    a = Vector((1, 0, 0)); a = (a - e * a.dot(e)).normalized()
    b = e.cross(a)
    P, Nn = [], []
    for i in range(n):
        ang = 2 * math.pi * i / n
        d = math.cos(ang) * a + math.sin(ang) * b
        orig = Vector(centro) + d * raio_busca
        melhor = None
        for t in alvos:
            hit = t.ray_cast(orig, -d)
            if hit[0] is not None and (melhor is None or hit[3] < melhor[3]):
                melhor = hit
        if melhor is None:
            P.append(Vector(centro) + d * raio_busca * 0.3); Nn.append(d)
        else:
            P.append(melhor[0]); Nn.append(d)
    return P, Nn


def cinto(nome, alvos, centro, eixo, altura, folga, espessura, raio_busca=0.6, n=96):
    """Faixa fechada em volta da cintura, assentada sobre a roupa (alvos = BVHs)."""
    e = Vector(eixo).normalized()
    V, F = [], []
    perfil = [(-0.5, 0.0), (-0.5, 1.0), (0.5, 1.0), (0.5, 0.0)]
    P, D = anel_na_superficie(alvos, centro, e, raio_busca, n)
    # alisa o anel
    Pa = np.array(P)
    for _ in range(3):
        Pa = (np.roll(Pa, 1, 0) + 2 * Pa + np.roll(Pa, -1, 0)) / 4
    for i in range(n):
        p = Vector(Pa[i]); d = D[i]
        for hz, out in perfil:
            V.append(p + e * hz * altura + d * (folga + out * espessura))
    m = len(perfil)
    for i in range(n):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            c, dd = ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j
            F.append((a, b, c, dd))
    return suave(obj(nome, V, F))


def placa_grade(nome, larg, alt, perfil_larg, plano_c, frente, cima, alvos, folga, nu=26, nv=30):
    """Placa projetada na roupa: grade nu x nv; largura da linha v (0 topo .. 1 base) = larg * perfil_larg(v).
    frente = direção para onde a placa olha (para fora do corpo)."""
    f = Vector(frente).normalized(); up = Vector(cima); up = (up - f * up.dot(f)).normalized()
    lat = up.cross(f)
    V, F = [], []
    for j in range(nv):
        v = j / (nv - 1)
        w = larg * perfil_larg(v)
        for i in range(nu):
            u = (i / (nu - 1) - 0.5) * w
            p = Vector(plano_c) + lat * u + up * (alt * (0.5 - v))
            orig = p + f * 0.6
            melhor = None
            for t in alvos:
                hit = t.ray_cast(orig, -f)
                if hit[0] is not None and (melhor is None or hit[3] < melhor[3]):
                    melhor = hit
            q = (melhor[0] + melhor[1].normalized() * folga) if melhor else p
            V.append(q)
    for j in range(nv - 1):
        for i in range(nu - 1):
            a = j * nu + i
            F.append((a, a + 1, a + nu + 1, a + nu))
    return suave(obj(nome, V, F))


def ponto_na(alvos, orig, direcao):
    melhor = None
    for t in alvos:
        hit = t.ray_cast(Vector(orig), Vector(direcao).normalized())
        if hit[0] is not None and (melhor is None or hit[3] < melhor[3]):
            melhor = hit
    return melhor


def aureola_raios(nome, centro, normal, cima, r_in, r_out, n_raios, r_disco=None, esp=0.02, alterna=0.75):
    """Auréola: anel achatado com raios pontudos (alternando comprimento)."""
    nrm = Vector(normal).normalized(); up = Vector(cima); up = (up - nrm * up.dot(nrm)).normalized()
    lat = up.cross(nrm)
    V, F = [], []
    def add(p):
        V.append(p); return len(V) - 1
    c = Vector(centro)
    ns = n_raios * 8
    # anel (dois círculos, frente e trás)
    r0 = r_disco or r_in * 0.82
    anel = []
    for j in range(ns):
        a = 2 * math.pi * j / ns
        d = math.cos(a) * up + math.sin(a) * lat
        anel.append([add(c + d * r0 + nrm * s * esp / 2) for s in (1, -1)] +
                    [add(c + d * r_in + nrm * s * esp / 2) for s in (-1, 1)])
    for j in range(ns):
        q, r = anel[j], anel[(j + 1) % ns]
        for t in range(4):
            F.append((q[t], q[(t + 1) % 4], r[(t + 1) % 4], r[t]))
    for i in range(n_raios):
        a = 2 * math.pi * i / n_raios
        d = math.cos(a) * up + math.sin(a) * lat
        sd = -math.sin(a) * up + math.cos(a) * lat
        ro = r_out if i % 2 == 0 else r_in + (r_out - r_in) * alterna
        hw = (2 * math.pi * r_in / n_raios) * 0.28
        b0 = c + d * (r_in * 0.98) + sd * hw
        b1 = c + d * (r_in * 0.98) - sd * hw
        tp = c + d * ro
        ids = [add(b0 + nrm * esp / 2), add(b1 + nrm * esp / 2), add(tp + nrm * esp * 0.15),
               add(b0 - nrm * esp / 2), add(b1 - nrm * esp / 2), add(tp - nrm * esp * 0.15)]
        F += [(ids[0], ids[1], ids[2]), (ids[5], ids[4], ids[3]), (ids[0], ids[2], ids[5], ids[3]),
              (ids[1], ids[4], ids[5], ids[2])]
    o = obj(nome, V, F)
    return o


def converter(o):
    """Aplica os modificadores (malha final)."""
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    if o.type != 'MESH' or o.modifiers:
        bpy.ops.object.convert(target='MESH')
    return bpy.context.view_layer.objects.active


def juntar(objs, nome, mat=None):
    objs = [converter(o) for o in objs if o is not None]
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if mat is not None:
        for o in objs:
            MT.atribuir(o, mat)
    if len(objs) > 1:
        bpy.ops.object.join()
    r = bpy.context.view_layer.objects.active
    r.name = nome; r.data.name = nome
    return r


def grupo(objs, nome, mat):
    """Converte cada peça em malha final e aplica o material, sem juntar (booleanas pedem peças fechadas)."""
    out = []
    for i, o in enumerate(x for x in objs if x is not None):
        o = converter(o)
        o.name = f'{nome}.{i:03d}'
        MT.atribuir(o, mat)
        out.append(o)
    return out


def todos(pecas):
    return [o for lst in pecas.values() for o in lst]
