"""Corpo base (Human Base Meshes, CC0) com esqueleto gerado e posado por script."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix

HB = r"C:\Users\hecla\Desktop\UFCIMG\8° Período\CG\trabalho_final_transcendencia\assets\models\src\estatuas\baixados\human-base-meshes-bundle-v1.4.1\human_base_meshes_bundle.blend"


def carregar(sexo, nome):
    src = f'GEO-body_{sexo}_realistic'
    olhos_n = [src + '.eye.L', src + '.eye.R']
    with bpy.data.libraries.load(HB) as (a, b):
        b.objects = [src] + olhos_n
    o = b.objects[0]
    o.name = nome
    o.data = o.data.copy()
    olhos = []
    for e in b.objects[1:]:
        loc = e.matrix_parent_inverse @ e.matrix_basis   # olho no espaço do corpo (matrix_world ainda não avaliada)
        e.parent = None
        e.name = nome + '_olho' + e.name[-2:]
        bpy.context.scene.collection.objects.link(e)
        e.data = e.data.copy()
        e.data.transform(loc); e.matrix_world = Matrix.Identity(4)
        # o vértice mais à frente (córnea) marca para onde o olho olha depois da pose
        ys = [v.co.y for v in e.data.vertices]
        CORNEA[e.name] = int(np.argmin(ys))
        olhos.append(e)
    o.matrix_world = Matrix.Identity(4)          # no pacote o corpo fica deslocado; os marcos usam coords locais
    bpy.context.scene.collection.objects.link(o)
    for c in list(o.children):
        bpy.data.objects.remove(c, do_unlink=True)
    OLHOS[o.name] = olhos
    return o


OLHOS = {}
CORNEA = {}


def vco(o):
    n = len(o.data.vertices)
    a = np.empty(n * 3)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(n, 3)


def centroide(P, a, b, t, raio):
    """Centro da fatia do membro perpendicular ao eixo a->b no parâmetro t."""
    d = b - a; L = np.linalg.norm(d); u = d / L
    q = P - a
    s = q @ u
    perp = np.linalg.norm(q - np.outer(s, u), axis=1)
    m = (np.abs(s - t * L) < 0.012) & (perp < raio)
    return P[m].mean(axis=0) if m.sum() > 3 else a + u * t * L


def marcos(o):
    """Juntas estimadas na pose A da malha-base (lado +x; o -x é espelhado)."""
    P = vco(o)
    H = P[:, 2].max()
    k = H / 1.684
    # mão: ponto mais baixo do braço (|x| grande)
    braco = P[(P[:, 0] > 0.22 * k) & (P[:, 2] > 0.55 * k) & (P[:, 2] < 1.32 * k)]
    ponta = braco[np.argmin(braco[:, 2])]
    ombro = np.array([0.17 * k, 0.0, 1.385 * k])
    sl = P[(np.abs(P[:, 2] - ombro[2]) < 0.02) & (P[:, 0] > 0.1 * k)]
    ombro[1] = sl[:, 1].mean()
    cot = centroide(P, ombro, ponta, 0.40, 0.09 * k)
    pul = centroide(P, ombro, ponta, 0.715, 0.07 * k)
    # pernas
    quad = np.array([0.095 * k, 0.0, 0.90 * k])
    pe = P[(P[:, 2] < 0.03 * k) & (P[:, 0] > 0.0)]
    calc = pe[np.argmax(pe[:, 1])]                     # calcanhar (y+ = atrás)
    dedo = pe[np.argmin(pe[:, 1])]
    tor = np.array([calc[0], calc[1] - 0.03 * k, 0.085 * k])
    joe = centroide(P, quad, tor, 0.50, 0.10 * k)
    tor = centroide(P, quad, tor, 0.985, 0.08 * k); tor[2] = 0.085 * k
    return dict(H=H, k=k, ombro=ombro, cot=cot, pul=pul, ponta=ponta, quad=quad, joe=joe, tor=tor,
                dedo=dedo, pesc=np.array([0, 0.0, 1.45 * k]), cab=np.array([0, 0.01 * k, 1.53 * k]),
                topo=np.array([0, 0.01 * k, H]), pelve=np.array([0, 0.0, 0.95 * k]),
                peito=np.array([0, 0.0, 1.20 * k]))


def _pca(X):
    c = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - c, full_matrices=False)
    return c, vt[0]


def _componentes(o, mask):
    """Componentes conexas (pelas arestas da malha) entre os vértices marcados."""
    n = len(o.data.vertices)
    e = np.empty(len(o.data.edges) * 2, dtype=np.int64)
    o.data.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    e = e[mask[e[:, 0]] & mask[e[:, 1]]]
    par = np.arange(n)
    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for a, b in e:
        ra, rb = find(a), find(b)
        if ra != rb: par[ra] = rb
    idx = np.where(mask)[0]
    roots = np.array([find(i) for i in idx])
    comps = [idx[roots == r] for r in np.unique(roots)]
    return sorted(comps, key=len, reverse=True)


def dedos(o, M):
    """Dedos da mão +x: [(base, ponta)] dos quatro dedos (do indicador ao mínimo) e do polegar."""
    P = vco(o)
    w, t = M['pul'], M['ponta']
    u = (t - w) / np.linalg.norm(t - w)
    L = np.linalg.norm(t - w)
    q = P - w
    s = q @ u
    perp = np.linalg.norm(q - np.outer(s, u), axis=1)
    mao = (s > -0.005) & (s < L + 0.03) & (perp < 0.11 * M['k']) & (P[:, 0] > 0.2 * M['k'])
    res = []
    for thr in (0.62, 0.58, 0.66, 0.54, 0.70):
        comps = [c for c in _componentes(o, mao & (s > thr * L)) if len(c) > 15]
        if len(comps) >= 4:
            break
    for c in comps[:5]:
        g = P[c]
        cc, d = _pca(g)
        pr = (g - cc) @ d
        lo, hi = g[np.argmin(pr)], g[np.argmax(pr)]
        if np.linalg.norm(lo - w) > np.linalg.norm(hi - w):
            d = -d; pr = -pr
        tip = cc + d * pr.max()
        base = cc + d * (pr.min() - 0.45 * (pr.max() - pr.min()))
        res.append((base, tip, g[:, 1].mean()))
    # polegar: componente da metade de cima com vértices mais à frente (-y)
    zona = mao & (s > 0.15 * L) & (s < 0.62 * L)
    fy = -P[:, 1]
    lim = np.quantile(fy[zona], 0.85)
    th = [c for c in _componentes(o, zona & (fy > lim)) if len(c) > 10][0]
    g = P[th]
    cc, d = _pca(g)
    pr = (g - cc) @ d
    if np.linalg.norm(cc + d * pr.min() - w) > np.linalg.norm(cc + d * pr.max() - w):
        d = -d; pr = -pr
    pol = (cc + d * (pr.min() - 0.15 * (pr.max() - pr.min())), cc + d * pr.max())
    quatro = sorted([r for r in res], key=lambda r: r[2])[:4]   # mais à frente = indicador
    quatro = sorted(res, key=lambda r: -r[2])                     # y maior (atrás) primeiro
    quatro = [(b, t) for b, t, _ in sorted(res, key=lambda r: r[2])][:4]
    return quatro + [pol], u
