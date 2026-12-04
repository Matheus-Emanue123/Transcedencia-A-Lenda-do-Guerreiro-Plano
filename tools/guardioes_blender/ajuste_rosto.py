"""
ajuste_rosto.py - etapa 2: o rosto de cada criador a partir dos marcos medidos nas fotos.

Importado pelos scripts do Blender (criadores.py). Precisa de:
  marcos/base.npz, base_cam.npz   (cabeca_base.py + marcos_rosto.py base)
  marcos/<pessoa>.npz              (marcos_rosto.py nas fotos)

Método:
  1. cada foto da pessoa é alinhada (Procrustes com escala, só nos pontos estáveis da testa/olhos/nariz) aos
     marcos que a MESMA rede mediu na cabeça-base; a média robusta das fotos dá a forma da pessoa;
  2. D = pessoa - base (no espaço da rede, já em metros) é somado aos pontos da superfície da base que a rede
     marcou (raycast da imagem de frente): T = H + D;
  3. a cabeça inteira recebe primeiro uma escala por eixo (largura, profundidade, altura do rosto) e depois um
     RBF local (Wendland) que leva cada marco ao alvo; o lábio de cima e o de baixo usam RBFs separados para a
     boca poder abrir no sorriso.
"""
import os

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

AQUI = os.path.dirname(os.path.abspath(__file__))
MARCOS = os.path.join(AQUI, 'marcos')

ESTAVEIS = [9, 8, 168, 6, 197, 195, 5, 4, 1, 33, 133, 362, 263, 130, 359, 70, 63, 105, 66, 107, 336, 296,
            334, 293, 300, 234, 454, 127, 356, 93, 323, 117, 346, 50, 280, 31, 261, 228, 448]
LAB_SUP = [185, 40, 39, 37, 0, 267, 269, 270, 409, 191, 80, 81, 82, 13, 312, 311, 310, 415]
LAB_INF = [146, 91, 181, 84, 17, 314, 405, 321, 375, 95, 88, 178, 87, 14, 317, 402, 318, 324]
INT_SUP = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308]
# pares (lábio interno de cima, de baixo) e os marcos de cada lábio que andam junto com o par
PARES_BOCA = [(13, 14), (82, 87), (81, 178), (80, 88), (191, 95), (312, 317), (311, 402), (310, 318), (415, 324)]
_SUP_EXT = {13: [0, 11, 12], 82: [37, 72, 38], 81: [39, 73, 41], 80: [40, 74, 42], 191: [185, 184, 183],
            312: [267, 302, 268], 311: [269, 303, 271], 310: [270, 304, 272], 415: [409, 408, 407]}
_INF_EXT = {14: [17, 16, 15], 87: [84, 85, 86], 178: [181, 180, 179], 88: [91, 90, 89], 95: [146, 77, 96],
            317: [314, 315, 316], 402: [405, 404, 403], 318: [321, 320, 319], 324: [375, 307, 325]}
SUP_DE = {a: [a] + _SUP_EXT[a] for a, _ in PARES_BOCA}
INF_DE = {b: [b] + _INF_EXT[b] for _, b in PARES_BOCA}
# segundo anel das pálpebras (dobra) e o alto da testa (o cabelo tapa nas fotos; a estátua tem cabelo ali)
OLHO_ANEL2 = [247, 30, 29, 27, 28, 56, 190, 243, 112, 26, 22, 23, 24, 110, 25, 130, 226, 113, 225, 224, 223, 222, 221,
              189, 244, 233, 232, 231, 230, 229, 228, 31,
              467, 260, 259, 257, 258, 286, 414, 463, 341, 256, 252, 253, 254, 339, 255, 359, 446, 342, 445, 444, 443,
              442, 441, 413, 464, 453, 452, 451, 450, 449, 448, 261]
TESTA_ALTA = [10, 338, 297, 332, 284, 251, 109, 67, 103, 54, 21, 151, 108, 69, 104, 68, 71, 337, 299, 333, 298, 301]
OLHO_E = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
OLHO_D = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]


def ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def px_mundo(P):
    """pixels da rede (x direita, y baixo, z para a câmera negativo) -> eixos do Blender (x, y fundo, z cima)."""
    return np.stack([P[:, 0], P[:, 2], -P[:, 1]], axis=1)


def procrustes(A, B, idx=None):
    """s, R, t que levam A em B (mínimos quadrados) usando os índices idx."""
    a, b = (A, B) if idx is None else (A[idx], B[idx])
    ca, cb = a.mean(0), b.mean(0)
    a0, b0 = a - ca, b - cb
    U, S, Vt = np.linalg.svd(a0.T @ b0)
    d = np.sign(np.linalg.det(U @ Vt))
    Dm = np.diag([1, 1, d])
    R = U @ Dm @ Vt
    s = (S * np.diag(Dm)).sum() / (a0 ** 2).sum()
    return lambda X: s * (X - ca) @ R + cb


def base_marcos(objs):
    """Marcos da rede na cabeça-base: Hmp (espaço da rede em metros) e H (sobre a superfície, raycast)."""
    cam = np.load(os.path.join(MARCOS, 'base_cam.npz'))
    b = np.load(os.path.join(MARCOS, 'base.npz'))
    R, ort, (cx, cz) = int(cam['res']), float(cam['ortho']), cam['centro']
    P = b['L'][0]
    k = ort / R
    Hmp = np.stack([cx + (P[:, 0] - R / 2) * k, P[:, 2] * k, cz - (P[:, 1] - R / 2) * k], axis=1)
    # raycast de frente (-y -> +y) na base + olhos
    vs, fs = [], []
    for o in objs:
        V = [o.matrix_world @ v.co for v in o.data.vertices]
        off = sum(len(x) for x in vs)
        vs.append(V); fs += [tuple(i + off for i in p.vertices) for p in o.data.polygons]
    arv = BVHTree.FromPolygons([v for V in vs for v in V], fs)
    n_corpo = len(objs[0].data.polygons)
    H = np.zeros_like(Hmp)
    for i, (x, _, z) in enumerate(Hmp):
        hit = arv.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
        # marco que cai no globo ocular não serve (arrastaria a pálpebra): fica de fora do RBF
        H[i] = hit[0][:] if hit[0] is not None and hit[2] < n_corpo else (x, np.nan, z)
    ok = ~np.isnan(H[:, 1])
    # profundidade da rede referida à superfície (média), para os dois falarem a mesma língua
    Hmp[:, 1] += np.nanmean(H[ok, 1] - Hmp[ok, 1])
    # fora: raios que entram na narina/canto (superfície longe do que a rede viu) e o contorno das pálpebras
    # (pálpebra de cima e de baixo a milímetros uma da outra: o RBF as amassaria)
    longe = np.abs(H[:, 1] - Hmp[:, 1]) > 0.008
    H[longe] = np.nan
    H[OLHO_E + OLHO_D + OLHO_ANEL2 + TESTA_ALTA] = np.nan
    print('marcos usados', int((~np.isnan(H[:, 1])).sum()), 'de', len(H))
    return Hmp, H


def forma_pessoa(nome, Hmp, usar=None, peso_prof=0.85, exagero=1.3, abrir=0.0, simetria=0.9):
    """Média robusta das fotos da pessoa alinhadas a Hmp. Devolve D (478x3, metros) e info."""
    d = np.load(os.path.join(MARCOS, f'{nome}.npz'))
    Ls = [px_mundo(L) for L in d['L']]
    if usar is not None:
        Ls = [Ls[i] for i in usar]
    al = [procrustes(L, Hmp, ESTAVEIS)(L) for L in Ls]
    # segunda passada: alinha à média (pessoa) e não à base, para a média não puxar para a base
    m = np.median(al, axis=0)
    for _ in range(2):
        al = [procrustes(A, m, ESTAVEIS)(A) for A in al]
        m = np.median(al, axis=0) if len(al) > 2 else np.mean(al, axis=0)
    m = procrustes(m, Hmp, ESTAVEIS)(m)
    # boca: estátua sorri de lábios (quase) fechados -> o lábio de cima desce e o de baixo sobe metade da
    # abertura medida em cada par (abrir = fração da abertura que fica)
    for a, b in PARES_BOCA:
        o_ = (m[a] - m[b]) * (1 - abrir) / 2
        for grupo, sinal in ((SUP_DE[a], -1), (INF_DE[b], 1)):
            m[grupo] += sinal * o_
    D = m - Hmp
    # ruído por marco (cabelo tapando a testa, barba no contorno): alisa D sobre a malha da rede
    D = alisar_malha(D, d['tess'], iters=3)
    # rosto quase simétrico: a assimetria medida é mais pose/perspectiva da foto do que a pessoa
    esp = espelho(Hmp)
    Dm = D[esp] * np.array([-1, 1, 1])
    D = simetria * (D + Dm) / 2 + (1 - simetria) * D
    # a rede puxa todo rosto para a média: as diferenças medidas são ampliadas
    D *= exagero
    D[:, 1] *= peso_prof        # selfies de perto exageram nariz/profundidade
    cor = np.median(d['C'], axis=0) if len(d['C']) else None
    return D, cor, d['B'].mean(0)


def espelho(Hmp):
    """índice do marco simétrico de cada marco (pela base, que é simétrica)."""
    M = Hmp * np.array([-1, 1, 1])
    return np.argmin(np.linalg.norm(M[:, None] - Hmp[None], axis=2), axis=1)


def alisar_malha(D, tess, iters=3, lam=0.5):
    n = len(D)
    viz = [[] for _ in range(n)]
    for a, b in tess:
        viz[a].append(b); viz[b].append(a)
    for _ in range(iters):
        M = np.array([D[v].mean(0) if v else D[i] for i, v in enumerate(viz)])
        D = D + lam * (M - D)
    return D


def esculpir(P, L, f):
    """Traços que a rede não mede, vistos nas fotos. P: vértices da cabeça já ajustada; L: 478 marcos nela.
    f: dicionário de quantidades (metros ou fatores). Cada operação é um campo suave em torno dos marcos."""
    P = P.copy()

    def g(c, r, Q=None):
        Q = P if Q is None else Q
        return np.exp(-np.sum((Q - c) ** 2, axis=1) / (2 * r * r))
    frente = ss(L[234, 1] + 0.035, L[234, 1] + 0.005, P[:, 1])      # só a metade da frente da cabeça (suave)
    # ponte do nariz: projeta para a frente (-y) e afina
    if f.get('ponte'):
        for i, k in ((168, 0.6), (6, 1.0), (197, 1.0), (195, 0.9), (5, 0.6)):
            w = g(L[i], 0.009) * frente * k
            P[:, 1] -= f['ponte'] * w
    if f.get('nariz_larg'):
        c = (L[64] + L[294]) / 2
        w = g(c, 0.016) * frente
        P[:, 0] = c[0] + (P[:, 0] - c[0]) * (1 + (f['nariz_larg'] - 1) * w)
    if f.get('ponta'):        # ponta do nariz: + para a frente/baixo
        w = g(L[4], 0.008) * frente
        P[:, 1] -= f['ponta'] * w; P[:, 2] -= 0.4 * f['ponta'] * w
    # lábios: menos volume (para trás) e menos altura (para a fenda)
    if f.get('labios'):
        c = (L[13] + L[14]) / 2
        d = (P - c) / np.array([0.028, 0.02, 0.011])
        w = np.exp(-0.5 * np.sum(d * d, axis=1)) * frente
        P[:, 1] += f['labios'] * 0.004 * w
        P[:, 2] = P[:, 2] + (c[2] - P[:, 2]) * 0.35 * f['labios'] * w
    if f.get('bochecha'):     # + cheia, - magra (ao longo de x e y)
        for i in (50, 280, 205, 425):
            w = g(L[i], 0.022) * frente
            d = P - L[i] * np.array([0, 1, 1]); d[:, 0] = np.sign(L[i][0]) * 1.0; d[:, 1] = -0.7
            P += f['bochecha'] * w[:, None] * d / np.linalg.norm(d, axis=1, keepdims=True)
    if f.get('mandibula'):    # largura da parte de baixo do rosto
        zb = L[13][2]
        w = ss(zb + 0.01, zb - 0.02, P[:, 2]) * ss(L[152][2] - 0.045, L[152][2] - 0.005, P[:, 2]) *             ss(L[234, 1] + 0.06, L[234, 1] + 0.01, P[:, 1])
        P[:, 0] *= 1 + (f['mandibula'] - 1) * w
    if f.get('queixo'):
        w = g(L[152], 0.016)
        P[:, 1] -= f['queixo'] * w; P[:, 2] -= 0.3 * f['queixo'] * w
    if f.get('sobrancelha'):
        for i in (105, 334, 66, 296, 107, 336):
            w = g(L[i], 0.011) * frente
            P[:, 1] -= f['sobrancelha'] * w / 2
    if f.get('pescoco'):
        w = ss(1.36, 1.40, P[:, 2]) * (1 - ss(L[152][2] - 0.01, L[152][2] + 0.02, P[:, 2]))
        c = np.array([0, -0.01])
        P[:, 0] = c[0] + (P[:, 0] - c[0]) * (1 + (f['pescoco'] - 1) * w)
        P[:, 1] = c[1] + (P[:, 1] - c[1]) * (1 + (f['pescoco'] - 1) * w)
    if f.get('orelhas'):      # descolar as orelhas (gira para fora em torno da raiz)
        w = ss(0.064, 0.080, np.abs(P[:, 0])) * ss(1.50, 1.53, P[:, 2]) * (1 - ss(1.60, 1.63, P[:, 2]))
        P[:, 0] += np.sign(P[:, 0]) * f['orelhas'] * w * np.clip((P[:, 1] - L[234, 1]) / 0.03, 0, 1.5)
    return P


def wendland(r, h):
    q = np.clip(r / h, 0, 1)
    return (1 - q) ** 4 * (4 * q + 1)


class RBF:
    def __init__(self, C, D, h=0.035, reg=2e-3):
        self.C, self.h = C, h
        r = np.linalg.norm(C[:, None] - C[None], axis=2)
        A = wendland(r, h) + reg * np.eye(len(C))
        self.W = np.linalg.solve(A, D)

    def __call__(self, X, bloco=4000):
        out = np.zeros((len(X), 3))
        for i in range(0, len(X), bloco):
            r = np.linalg.norm(X[i:i + bloco, None] - self.C[None], axis=2)
            out[i:i + bloco] = wendland(r, self.h) @ self.W
        return out


def deformar(P, H, T, z_cabeca=(1.43, 1.49), h=0.035):
    """Leva a cabeça (pontos P) da base para a pessoa: escala por eixo + RBF local com boca aberta.
    Devolve P2 e uma função f(X) que aplica a mesma deformação a outros pontos (olhos, dentes)."""
    ok = ~np.isnan(H).any(1)
    Hk, Tk = H[ok], T[ok]
    idx_ok = np.nonzero(ok)[0]
    # 1) escala por eixo + translação, centrada no meio da cabeça
    c = np.array([0.0, -0.05, 1.575])
    A = Hk - c
    s = np.ones(3); t = np.zeros(3)
    for e in range(3):
        M = np.stack([A[:, e], np.ones(len(A))], 1)
        s[e], t[e] = np.linalg.lstsq(M, Tk[:, e] - c[e], rcond=None)[0]
    s = 1 + np.clip(s - 1, -0.18, 0.18)

    def glob(X):
        w = ss(z_cabeca[0], z_cabeca[1], X[:, 2])[:, None]
        G = c + (X - c) * s + t
        return X + w * (G - X)
    Hg = glob(Hk)
    rbf = RBF(Hg, Tk - Hg, h)

    def f(X):
        G = glob(X)
        return G + rbf(G)
    return f, s, t
