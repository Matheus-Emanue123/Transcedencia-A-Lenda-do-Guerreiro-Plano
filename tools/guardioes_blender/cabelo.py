"""
cabelo.py - cabelo, barba, pintura do rosto e acessórios dos criadores, cada um a partir das fotos.

  * a cabeça ajustada (criadores.py / ajuste_rosto.py) vira uma Superficie (BVH) com um referencial próprio
    (centro do crânio, azimute a partir da frente);
  * cabelo cacheado (Adrian, Matheus): cachos em mola que nascem do couro cabeludo e seguem o fluxo do cabelo,
    com uma calota escura por baixo para não aparecer pele entre eles;
  * cabelo liso (João): mechas achatadas que andam sobre a cabeça (raycast a cada passo) a partir do redemoinho,
    jogadas para o lado na franja, com as pontas abrindo nas têmporas;
  * barba em fios curtos (bigode, cavanhaque) + sombra de barba pintada; sobrancelhas, lábios e íris pintados
    nas regiões dos marcos medidos;
  * óculos (Matheus) e argolas (Adrian).
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def nrm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ------------------------------------------------------------------ superfície e referencial
class Superficie:
    def __init__(self, o, zmin=1.40):
        me = o.data
        P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
        F = [tuple(p.vertices) for p in me.polygons if P[list(p.vertices), 2].min() > zmin]
        self.P = P
        self.arv = BVHTree.FromPolygons([Vector(p) for p in P], F)
        tri = []
        for f in F:
            for k in range(1, len(f) - 1):
                tri.append((f[0], f[k], f[k + 1]))
        self.T = np.array(tri)
        A, B, C = P[self.T[:, 0]], P[self.T[:, 1]], P[self.T[:, 2]]
        cr = np.cross(B - A, C - A)
        self.area = np.linalg.norm(cr, axis=1) / 2
        self.nf = nrm(cr)
        self.cent = (A + B + C) / 3

    def perto(self, x):
        q, n, _, _ = self.arv.find_nearest(Vector(x))
        return np.array(q), np.array(n)

    def amostrar(self, mascara, dmin, rng, max_n=4000):
        """pontos ~ Poisson (dmin) nos triângulos cuja máscara > 0 (a máscara também é a probabilidade)."""
        w = mascara(self.cent) * self.area
        w = np.clip(w, 0, None)
        if w.sum() <= 0:
            return np.zeros((0, 3)), np.zeros((0, 3))
        n_try = int(min(max_n * 6, w.sum() / (dmin * dmin) * 3)) + 10
        ti = rng.choice(len(w), n_try, p=w / w.sum())
        u, v = rng.random(n_try), rng.random(n_try)
        fl = u + v > 1; u[fl], v[fl] = 1 - u[fl], 1 - v[fl]
        A, B, C = self.P[self.T[ti, 0]], self.P[self.T[ti, 1]], self.P[self.T[ti, 2]]
        X = A + (B - A) * u[:, None] + (C - A) * v[:, None]
        N = self.nf[ti]
        # dardos com grade
        cel = {}
        ok = []
        for i, x in enumerate(X):
            k = tuple((x // dmin).astype(int))
            viz = [cel.get((k[0] + a, k[1] + b, k[2] + c)) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
            if any(j is not None and np.sum((X[j] - x) ** 2) < dmin * dmin for j in viz):
                continue
            cel[k] = i; ok.append(i)
            if len(ok) >= max_n:
                break
        return X[ok], N[ok]


class Ref:
    """referencial da cabeça: centro do crânio, azimute phi (0 = frente, + = esquerda da pessoa, +x)."""
    def __init__(self, sup, L):
        P = sup.P
        cab = P[(P[:, 2] > L[168][2]) & (np.abs(P[:, 0]) < 0.12)]
        self.c = np.array([0.0, (cab[:, 1].min() + cab[:, 1].max()) / 2, L[168][2] + 0.005])
        self.topo = cab[:, 2].max()
        self.frente_y = cab[:, 1].min()
        zona = (P[:, 2] > 1.50) & (P[:, 2] < 1.66) & (P[:, 1] > self.c[1] - 0.03) & (P[:, 1] < self.c[1] + 0.05)
        xm = np.abs(P[zona, 0]).max()
        orelha = P[zona & (np.abs(P[:, 0]) > xm - 0.011)]      # só o que sai do crânio: as orelhas
        self.orelha_topo = orelha[:, 2].max() if len(orelha) else 1.60
        self.orelha_base = orelha[:, 2].min() if len(orelha) else 1.53
        self.L = L

    def phi(self, X):
        d = X - self.c
        return np.arctan2(d[:, 0], -d[:, 1])

    def linha(self, X, nos):
        """máscara do couro cabeludo: z acima da linha do cabelo (interpolada em |phi|)."""
        a = np.abs(self.phi(X))
        ks = np.array([k for k, _ in nos]); zs = np.array([z for _, z in nos])
        zl = np.interp(a, ks, zs)
        return zl


# ------------------------------------------------------------------ tubos
def tubos(caminhos, raios, normais=None, achata=1.0, lados=6):
    """caminhos: lista de (k,3); raios: lista de (k,); normais: lista de (k,3) (orienta o achatamento).
    Devolve V, F (quads) e o índice do caminho de cada face."""
    V, F, Fi = [], [], []
    off = 0
    ang = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    for ci, (C, R) in enumerate(zip(caminhos, raios)):
        k = len(C)
        if k < 2:
            continue
        Tg = np.gradient(C, axis=0); Tg = nrm(Tg)
        if normais is not None:
            Nr = normais[ci]
        else:
            ref = np.array([0, 0, 1.0]) if abs(Tg[0, 2]) < 0.9 else np.array([1.0, 0, 0])
            Nr = np.tile(ref, (k, 1))
        B = nrm(np.cross(Tg, Nr))
        N = np.cross(B, Tg)
        ring = (C[:, None, :] + R[:, None, None] * (np.cos(ang)[None, :, None] * B[:, None, :] +
                                                   achata * np.sin(ang)[None, :, None] * N[:, None, :]))
        V.append(ring.reshape(-1, 3))
        for i in range(k - 1):
            for j in range(lados):
                a, b = off + i * lados + j, off + i * lados + (j + 1) % lados
                F.append((a, b, b + lados, a + lados)); Fi.append(ci)
        # tampa na raiz (a ponta afina até ~0)
        F.append(tuple(off + j for j in range(lados))[::-1]); Fi.append(ci)
        off += k * lados
    return (np.vstack(V) if V else np.zeros((0, 3))), F, np.array(Fi)


def malha(nome, V, F, cores=None, mat=None):
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(v) for v in V], [], F)
    me.update()
    o = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(o)
    if cores is not None:
        at = me.color_attributes.new('cor', 'BYTE_COLOR', 'CORNER')
        cc = np.repeat(np.asarray(cores, float), [len(p.vertices) for p in me.polygons], axis=0)
        cc = np.hstack([cc, np.ones((len(cc), 1))])
        at.data.foreach_set('color_srgb', cc.ravel())
    if mat is not None:
        me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return o


def mat_cor(nome, rug=0.5, metal=0.0, brilho=0.0):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    at = t.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'cor'
    t.links.new(at.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rug
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = brilho
    return m


def mat_liso(nome, cor, rug=0.3, metal=1.0):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*cor, 1)
    b.inputs['Roughness'].default_value = rug; b.inputs['Metallic'].default_value = metal
    return m


# ------------------------------------------------------------------ andar sobre a cabeça
def caminho(sup, p0, direcao, comp, passos, altura, rng=None, ruido=0.0):
    """mecha que anda sobre a superfície: direcao(q, n, s) -> vetor; altura(s, q, n) -> afastamento."""
    pts, nor = [], []
    p = np.array(p0, float)
    passo = comp / (passos - 1)
    d_ant = None
    for k in range(passos):
        s = k / (passos - 1)
        q, n = sup.perto(p)
        pts.append(q + n * altura(s, q, n)); nor.append(n)
        d = direcao(q, n, s)
        if ruido and rng is not None:
            d = d + rng.normal(0, ruido, 3)
        d = d - n * np.dot(d, n)
        d = d / max(np.linalg.norm(d), 1e-9)
        if d_ant is not None:
            d = nrm(0.55 * d + 0.45 * d_ant)
        d_ant = d
        p = q + d * passo
    return np.array(pts), np.array(nor)


def mola(base, eixo, r, voltas, passo_volta, pts_volta=10, fase=0.0):
    """hélice em volta de um eixo (curva base, (k,3)) -> pontos."""
    k = max(int(voltas * pts_volta), 4)
    s = np.linspace(0, 1, k)
    idx = s * (len(base) - 1)
    i0 = np.floor(idx).astype(int); i1 = np.minimum(i0 + 1, len(base) - 1); fr = (idx - i0)[:, None]
    C = base[i0] * (1 - fr) + base[i1] * fr
    Tg = nrm(np.gradient(C, axis=0))
    ref = np.where(np.abs(Tg[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    U = nrm(np.cross(Tg, ref)); W = np.cross(Tg, U)
    a = fase + s * voltas * 2 * np.pi
    rr = r * (0.55 + 0.45 * np.sin(np.pi * np.clip(s * 1.3, 0, 1)))   # cacho abre do meio para a ponta
    return C + rr[:, None] * (np.cos(a)[:, None] * U + np.sin(a)[:, None] * W)


# ------------------------------------------------------------------ calota (base escura do cabelo)
def calota(nome, o, mascara, espessura, cor, mat, alisar=4):
    """cópia das faces do couro cabeludo afastada pela normal (espessura(X) em metros)."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    P = np.array([v.co[:] for v in bm.verts])
    m = mascara(P)
    fora = [f for f in bm.faces if min(m[v.index] for v in f.verts) <= 0.02]
    bmesh.ops.delete(bm, geom=fora, context='FACES')
    soltos = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=soltos, context='VERTS')
    bm.verts.ensure_lookup_table(); bm.normal_update()
    P = np.array([v.co[:] for v in bm.verts]); N = np.array([v.normal[:] for v in bm.verts])
    e = espessura(P) * ss(0.02, 0.35, mascara(P))
    Q = P + N * e[:, None]
    # alisa a casca (sem a anatomia do crânio por baixo)
    viz = [[e_.other_vert(v).index for e_ in v.link_edges] for v in bm.verts]
    for _ in range(alisar):
        Q = 0.5 * Q + 0.5 * np.array([Q[vz].mean(0) if vz else Q[i] for i, vz in enumerate(viz)])
    for v, q in zip(bm.verts, Q):
        v.co = q
    me = bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(nome, me); bpy.context.scene.collection.objects.link(ob)
    at = me.color_attributes.new('cor', 'BYTE_COLOR', 'CORNER')
    at.data.foreach_set('color_srgb', np.tile([*cor, 1.0], len(me.loops)))
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    sol = ob.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.002; sol.offset = -1
    return ob


# ------------------------------------------------------------------ pintura do rosto
def dentro_poligono(Q, poly):
    """Q (n,2), poly (m,2): dentro (bool) e distância à borda."""
    x, y = Q[:, 0], Q[:, 1]
    dentro = np.zeros(len(Q), bool)
    dist = np.full(len(Q), np.inf)
    m = len(poly)
    for i in range(m):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % m]
        cond = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1)
        dentro ^= cond
        e = np.array([x2 - x1, y2 - y1]); l2 = max(e @ e, 1e-12)
        t = np.clip(((x - x1) * e[0] + (y - y1) * e[1]) / l2, 0, 1)
        dist = np.minimum(dist, np.hypot(x - (x1 + t * e[0]), y - (y1 + t * e[1])))
    return dentro, dist


def mascara_poly(P, L, ids, borda, frente_y):
    poly = L[ids][:, [0, 2]]
    dentro, dist = dentro_poligono(P[:, [0, 2]], poly)
    sd = np.where(dentro, dist, -dist)
    return ss(-borda, borda, sd) * (P[:, 1] < frente_y)


SOBR_E = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
SOBR_D = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
LABIOS = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]


def ruido3(P, esc, semente=0):
    """ruído barato (soma de senos) para manchar barba e cabelo."""
    r = np.random.default_rng(semente)
    acc = np.zeros(len(P))
    for _ in range(6):
        k = r.normal(0, 1, 3) * esc * r.uniform(0.6, 1.6)
        acc += np.sin(P @ k + r.uniform(0, 6.3))
    return acc / 6 * 0.5 + 0.5


def pintar(o, ref, L, cfg):
    """cores por vértice da pele: base, lábios, sobrancelhas, sombra de barba, degradê do cabelo."""
    me = o.data
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    pele = np.array(cfg['pele'], float)
    C = np.tile(pele, (len(P), 1))
    # leve variação: bochechas/nariz mais rosados, pálpebras/mandíbula mais escuras
    ros = np.zeros(len(P))
    for i in (50, 280, 4):
        ros += np.exp(-np.sum((P - L[i]) ** 2, axis=1) / (2 * 0.016 ** 2))
    C = C + np.clip(ros, 0, 1)[:, None] * (np.array(cfg.get('rosado', pele)) - pele) * 0.6
    frente = L[234][1] + 0.01
    # barba (sombra) por regiões
    for regiao, alfa in cfg.get('barba_pintada', {}).items():
        m = regiao_barba(P, L, ref, regiao) * alfa
        m = m * (0.75 + 0.5 * ruido3(P, 900, 3))
        C = C + np.clip(m, 0, 1)[:, None] * (np.array(cfg['barba_cor']) - C)
    # lábios
    m = mascara_poly(P, L, LABIOS, 0.0018, frente)
    C = C + m[:, None] * (np.array(cfg['labio']) - C)
    # sobrancelhas (um pouco mais grossas que o polígono dos marcos: os pelos passam da linha)
    for ids in (SOBR_E, SOBR_D):
        m = mascara_poly(P, L, ids, cfg.get('sobr_borda', 0.0022), frente)
        m = m * (0.8 + 0.3 * ruido3(P, 1500, 5)) * cfg.get('sobr_forca', 1.0)   # sobrancelhas grossas: força > 1
        C = C + np.clip(m, 0, 1)[:, None] * (np.array(cfg['sobr_cor']) - C)
    # couro cabeludo: cor do cabelo onde há cabelo; degradê (Adrian) nas laterais
    if 'linha' in cfg:
        zl = ref.linha(P, cfg['linha'])
        m = ss(zl - 0.004, zl + 0.004, P[:, 2])
        if 'degrade' in cfg:
            a, b, forca = cfg['degrade']
            zf = ref.linha(P, a)
            zt = ref.linha(P, b)
            zt = np.maximum(zt, zf + 0.004)
            md = ss(zf, zt, P[:, 2]) * forca * (0.85 + 0.3 * ruido3(P, 2500, 9)) * (np.abs(ref.phi(P)) > 0.75)
            m = np.maximum(m, np.clip(md, 0, 1))
        C = C + m[:, None] * (np.array(cfg['cabelo_cor']) - C)
    C = np.clip(C, 0, 1)
    at = me.color_attributes.new('cor', 'BYTE_COLOR', 'POINT')
    at.data.foreach_set('color_srgb', np.hstack([C, np.ones((len(C), 1))]).ravel())
    return C


def regiao_barba(P, L, ref, regiao):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    frente = ss(L[234][1] + 0.03, L[234][1] + 0.005, y)
    boca_l = abs(L[61][0] - L[291][0]) / 2
    if regiao == 'bigode':
        zt = L[2][2] - 0.001
        zb = np.interp(x, np.sort(L[[61, 40, 37, 0, 267, 270, 291]][:, 0]),
                       L[[61, 40, 37, 0, 267, 270, 291]][np.argsort(L[[61, 40, 37, 0, 267, 270, 291]][:, 0]), 2])
        larg = boca_l + 0.0015
        return ss(zt + 0.003, zt - 0.003, z) * ss(zb - 0.004, zb + 0.0005, z) * ss(larg + 0.006, larg - 0.003, np.abs(x)) * frente
    if regiao == 'cantos':      # bigode descendo pelos cantos da boca até o cavanhaque
        c = boca_l + 0.004
        return ss(0.005, 0.002, np.abs(np.abs(x) - c)) * ss(L[61][2] + 0.004, L[61][2] - 0.002, z) * \
            ss(L[17][2] - 0.016, L[17][2] - 0.004, z) * frente
    if regiao == 'cavanhaque':
        zt = L[17][2] - 0.003
        larg = boca_l * 0.62
        w = larg * (1 - 0.25 * np.clip((zt - z) / 0.04, 0, 1))
        return ss(zt + 0.002, zt - 0.003, z) * ss(L[152][2] - 0.02, L[152][2] - 0.006, z) * ss(w + 0.004, w - 0.003, np.abs(x)) * frente
    if regiao == 'queixo':      # tufo pequeno logo abaixo do lábio + queixo
        zt = L[17][2] - 0.004
        return ss(zt + 0.002, zt - 0.003, z) * ss(L[152][2] - 0.008, L[152][2] + 0.002, z) * ss(0.016, 0.009, np.abs(x)) * frente
    if regiao == 'rosto':       # bochecha de baixo, mandíbula e pescoço (sombra)
        zt = np.interp(np.abs(x), [0, boca_l + 0.01, abs(L[234][0]) - 0.006], [L[2][2] - 0.004, L[205][2], L[234][2] - 0.012])
        return ss(zt + 0.004, zt - 0.006, z) * ss(L[152][2] - 0.045, L[152][2] - 0.02, z) * \
            ss(0.09, 0.075, np.abs(x)) * ss(ref.c[1] + 0.025, ref.c[1] + 0.0, y)
    return np.zeros(len(P))


def pintar_olhos(olhos, cor_iris, r_iris=0.0062):
    for e in olhos:
        me = e.data
        P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
        c = P.mean(0)
        f = P[np.argmin(P[:, 1])]
        eixo = nrm(f - c)
        d = P - c
        rad = np.linalg.norm(d - (d @ eixo)[:, None] * eixo, axis=1)
        frente = (d @ eixo) > 0
        C = np.tile([0.78, 0.75, 0.70], (len(P), 1))
        iris = ss(r_iris + 0.0006, r_iris - 0.0006, rad) * frente
        C = C + iris[:, None] * (np.array(cor_iris) - C)
        pup = ss(0.0026, 0.0020, rad) * frente
        C = C + pup[:, None] * (np.array([0.02, 0.015, 0.012]) - C)
        at = me.color_attributes.new('cor', 'BYTE_COLOR', 'POINT')
        at.data.foreach_set('color_srgb', np.hstack([C, np.ones((len(C), 1))]).ravel())


# ------------------------------------------------------------------ cabelos de cada um
def _cores_mechas(n, base, rng, var=0.25):
    b = np.array(base, float)
    return np.clip(b[None] * (1 + rng.normal(0, var, (n, 1))), 0, 1)


def cachos(nome, sup, ref, rng, cfg, mat):
    """cachos em mola. cfg: linha, altura(X)->m, dmin, r (raio do cacho), fio, voltas, fluxo(X,N)->dir, comp."""
    masc = lambda X: ss(ref.linha(X, cfg['linha']), ref.linha(X, cfg['linha']) + 0.006, X[:, 2])
    raizes, N = sup.amostrar(masc, cfg['dmin'], rng)
    cams, raios = [], []
    for p, n in zip(raizes, N):
        h = float(cfg['altura'](p[None])[0])
        if h < 0.004:
            continue
        comp = h * rng.uniform(0.95, 1.35) + cfg.get('comp_extra', 0.0)
        flux = cfg['fluxo'](p[None], n[None])[0] + rng.normal(0, cfg.get('bagunca', 0.0), 3)
        # eixo do cacho: sobe da raiz e cai na direção do fluxo (gravidade no fim)
        k = 8
        s = np.linspace(0, 1, k)[:, None]
        d0 = nrm(n * cfg.get('levanta', 0.8) + flux)
        g = np.array([0, 0, -1.0]) * cfg.get('gravidade', 0.3)
        base = p + n * 0.002 + comp * (s * d0 + (s ** 2) * g * 0.5)
        v_ = cfg.get('variacao', 0.25)
        r = cfg['r'] * rng.uniform(1 - v_, 1 + v_)
        voltas = comp / (cfg['passo'] * rng.uniform(1 - v_, 1 + v_ * 1.5))
        C = mola(base, None, r, voltas, cfg['passo'], pts_volta=9, fase=rng.uniform(0, 6.3))
        C[0] = p - n * 0.001
        kk = len(C)
        R = cfg['fio'] * np.clip(np.sin(np.pi * np.linspace(0.08, 1.0, kk)) * 1.25, 0.25, 1.0)
        R[-1] = cfg['fio'] * 0.15
        cams.append(C); raios.append(R)
    V, F, Fi = tubos(cams, raios, lados=5)
    cor = _cores_mechas(len(cams), cfg['cor'], rng, 0.18)[Fi]
    print(nome, 'cachos', len(cams), 'faces', len(F))
    return malha(nome, V, F, cor, mat)


def mechas_lisas(nome, sup, ref, rng, cfg, mat):
    """mechas achatadas que andam sobre a cabeça. cfg: linha, dmin, fluxo(q, n, s, raiz)->dir, comp(X), altura."""
    masc = lambda X: ss(ref.linha(X, cfg['linha']), ref.linha(X, cfg['linha']) + 0.006, X[:, 2])
    raizes, N = sup.amostrar(masc, cfg['dmin'], rng)
    cams, raios, nors = [], [], []
    for p, n in zip(raizes, N):
        comp = float(cfg['comp'](p[None])[0]) * rng.uniform(0.85, 1.15)
        hmax = float(cfg['volume'](p[None])[0]) * rng.uniform(0.7, 1.2)
        ponta = cfg.get('ponta', lambda q: 0.0)

        def direcao(q, nn, s, p=p):
            return cfg['fluxo'](q, nn, s, p)

        def altura(s, q, nn, hmax=hmax, p=p):
            sobe = hmax * np.sin(np.pi * min(s * 1.15, 1.0) * 0.5) ** 0.7
            return 0.0015 + sobe * (1 - 0.35 * s) + ponta(q) * s ** 3

        C, Nn = caminho(sup, p, direcao, comp, cfg.get('passos', 14), altura, rng, cfg.get('ruido', 0.15))
        if 'onda' in cfg:          # ondulado: a mecha serpenteia (e torce um pouco) ao longo do comprimento
            amp, lam = cfg['onda']
            Tg = nrm(np.gradient(C, axis=0)); Bn = nrm(np.cross(Tg, Nn))
            arco = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
            fase = rng.uniform(0, 6.3)
            a_ = amp * rng.uniform(0.7, 1.3) * np.clip(arco / 0.012, 0, 1)
            C = C + (a_ * np.sin(2 * np.pi * arco / lam + fase))[:, None] * Bn +                 (0.45 * a_ * np.cos(2 * np.pi * arco / lam + fase))[:, None] * Nn
        if 'corte' in cfg:         # tesoura: a mecha acaba no primeiro ponto proibido (franja na sobrancelha etc.)
            ok = cfg['corte'](C)
            ruim = np.nonzero(~ok[2:])[0]
            if len(ruim):
                C, Nn = C[:ruim[0] + 2], Nn[:ruim[0] + 2]
        kk = len(C)
        largura = cfg['largura'] * rng.uniform(0.7, 1.25)
        R = largura * np.clip(1 - np.linspace(0, 1, kk) ** 1.6, 0.04, 1)
        cams.append(C); raios.append(R); nors.append(Nn)
    V, F, Fi = tubos(cams, raios, nors, achata=cfg.get('achata', 0.3), lados=6)
    cor = _cores_mechas(len(cams), cfg['cor'], rng, 0.2)[Fi]
    print(nome, 'mechas', len(cams), 'faces', len(F))
    return malha(nome, V, F, cor, mat)


def fios_barba(nome, sup, ref, L, rng, regioes, cor, mat, dmin=0.0024):
    """barba em fios curtos: regioes = [(função máscara(P), comprimento, direção(P,N)->vetor, fio)]."""
    cams, raios = [], []
    for masc, comp, direcao, fio in regioes:
        raizes, N = sup.amostrar(lambda X: masc(X), dmin, rng)
        for p, n in zip(raizes, N):
            d = nrm(direcao(p[None], n[None])[0] + rng.normal(0, 0.18, 3))
            c = comp * rng.uniform(0.7, 1.2)
            k = 5
            s = np.linspace(0, 1, k)[:, None]
            # o fio sai quase deitado na pele e curva para baixo
            C = p - n * 0.0008 + c * (s * d + n * 0.35 * np.sin(np.pi * s * 0.6) * 0.6)
            R = fio * np.linspace(1, 0.2, k)
            cams.append(C); raios.append(R)
    V, F, Fi = tubos(cams, raios, lados=4)
    cores = _cores_mechas(len(cams), cor, rng, 0.2)[Fi]
    print(nome, 'fios', len(cams))
    return malha(nome, V, F, cores, mat)


# ------------------------------------------------------------------ acessórios
def oculos(nome, olhos, ref, L, mat, larg=0.057, alt=0.040, raio_canto=0.009, frente=0.018, fio=0.0013):
    cs = [np.mean([np.array(v.co) for v in e.data.vertices], axis=0) for e in olhos]
    cs.sort(key=lambda c: c[0])
    caminhos = []
    aros = []
    for c in cs:
        cx = c[0] + np.sign(c[0]) * 0.004
        cy = min(c[1], L[168][1] + 0.004) - frente
        cz = c[2] + 0.001
        # retângulo arredondado (um pouco mais estreito embaixo)
        t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        ex = 5.0
        xs = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / ex) * larg / 2
        zs = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / ex) * alt / 2
        xs *= 1 - 0.06 * (zs < 0)
        ys = cy + 0.08 * xs * np.sign(c[0]) * np.abs(xs) / (larg / 2) * 0.12 + 0.012 * (xs * np.sign(c[0]) / (larg / 2)) ** 2
        aro = np.stack([cx + xs, ys, cz + zs], 1)
        aros.append(aro)
        caminhos.append(np.vstack([aro, aro[:1]]))
    # ponte: dos topos internos, em arco
    a, b = aros[0], aros[1]
    ia = np.argmax(a[:, 0] + a[:, 2] * 0.6); ib = np.argmin(b[:, 0] - b[:, 2] * 0.6)
    pa, pb = a[ia], b[ib]
    s = np.linspace(0, 1, 12)[:, None]
    ponte = pa * (1 - s) + pb * s + np.array([0, -0.001, 0.003]) * np.sin(np.pi * s)
    caminhos.append(ponte)
    # hastes até a orelha
    for aro, sg in ((aros[0], -1), (aros[1], 1)):
        i = np.argmax(sg * aro[:, 0] + aro[:, 2] * 0.5)
        p0 = aro[i]
        ex_ = sg * (abs(L[234][0]) + 0.006)
        p1 = np.array([ex_, ref.c[1] + 0.012, ref.orelha_topo - 0.006])
        p2 = p1 + np.array([0, 0.012, -0.012])
        s = np.linspace(0, 1, 14)[:, None]
        haste = p0 * (1 - s) ** 2 + 2 * (1 - s) * s * np.array([ex_ * 1.02, p0[1] + 0.03, p0[2] + 0.002]) + s ** 2 * p1
        caminhos.append(np.vstack([haste, p2[None]]))
    raios = [np.full(len(c), fio) for c in caminhos]
    V, F, _ = tubos(caminhos, raios, lados=6)
    return malha(nome, V, F, None, mat)


def argolas(nome, sup, ref, mat, r=0.0055, fio=0.0008):
    P = sup.P
    cams = []
    for sg in (-1, 1):
        orelha = P[(sg * P[:, 0] > 0.062) & (P[:, 2] > ref.orelha_base - 0.005) & (P[:, 2] < ref.orelha_base + 0.012) &
                   (P[:, 1] > ref.c[1] - 0.02) & (P[:, 1] < ref.c[1] + 0.03)]
        if not len(orelha):
            continue
        lob = orelha[np.argmin(orelha[:, 2])] + np.array([0, -0.002, 0.004])
        t = np.linspace(0, 2 * np.pi, 28)
        ring = lob + np.stack([sg * 0.0015 * np.ones_like(t), r * np.cos(t), -r + r * np.sin(t) - 0.001], 1)
        cams.append(ring)
    V, F, _ = tubos(cams, [np.full(len(c), fio) for c in cams], lados=6)
    return malha(nome, V, F, None, mat)
