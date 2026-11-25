"""ink.py - Transforma uma imagem (sprite) num desenho a pincel.

Pipeline (tudo implementado aqui, com numpy):
  1. Marching squares: segue a fronteira de uma máscara binária (a silhueta, ou as
     áreas escuras dentro dela) e gera polilinhas fechadas com precisão de meio pixel.
  2. Douglas-Peucker: simplifica cada polilinha, removendo pontos que se desviam
     menos que epsilon da reta entre os vizinhos.
  3. Chaikin: subdivide e "corta os cantos" (0.75P + 0.25Q, 0.25P + 0.75Q), o que
     converge para uma B-spline quadrática - o traço fica curvo como um pincel.
  4. Aguada: a luminância da imagem dentro da silhueta é quantizada em poucos tons
     e suavizada (reduz e amplia), como tinta diluída no papel.
"""
import numpy as np
import pygame

# segmentos de cada caso do marching squares; arestas: 0 = topo, 1 = direita, 2 = baixo, 3 = esquerda
_CASES = {1: [(3, 2)], 2: [(2, 1)], 3: [(3, 1)], 4: [(0, 1)], 5: [(0, 3), (2, 1)], 6: [(0, 2)], 7: [(0, 3)],
          8: [(0, 3)], 9: [(0, 2)], 10: [(0, 1), (3, 2)], 11: [(0, 1)], 12: [(3, 1)], 13: [(2, 1)], 14: [(3, 2)]}
# ponto médio de cada aresta, em coordenadas dobradas (inteiras) relativas ao canto da célula
_EDGE = {0: (1, 0), 1: (2, 1), 2: (1, 2), 3: (0, 1)}


def marching_squares(mask):
    """mask[x, y] booleana -> lista de polilinhas fechadas (arrays Nx2, em pixels)."""
    m = np.pad(mask.astype(np.uint8), 1)
    a = m[:-1, :-1]
    b = m[1:, :-1]
    c = m[1:, 1:]
    d = m[:-1, 1:]
    case = a * 8 + b * 4 + c * 2 + d
    adj = {}
    for k, segs in _CASES.items():
        xs, ys = np.nonzero(case == k)
        for e0, e1 in segs:
            p0 = zip(2 * xs + _EDGE[e0][0], 2 * ys + _EDGE[e0][1])
            p1 = zip(2 * xs + _EDGE[e1][0], 2 * ys + _EDGE[e1][1])
            for p, q in zip(p0, p1):
                adj.setdefault(p, []).append(q)
                adj.setdefault(q, []).append(p)
    loops = []
    seen = set()
    for start in adj:
        if start in seen:
            continue
        chain = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = None
            for q in adj[cur]:
                if q != prev and q not in seen:
                    nxt = q
                    break
            if nxt is None:
                break
            chain.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        if len(chain) > 2:
            # -1: desfaz o pad; /2: coordenadas dobradas -> pixels
            loops.append(np.array(chain, dtype=float) / 2.0 - 1.0)
    return loops


def douglas_peucker(pts, eps):
    """Simplificação de Douglas-Peucker (versão iterativa, com pilha)."""
    n = len(pts)
    if n < 3:
        return pts
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        L = np.hypot(*ab)
        seg = pts[i + 1:j]
        if L < 1e-9:
            d = np.hypot(*(seg - a).T)
        else:
            d = np.abs(ab[0] * (seg[:, 1] - a[1]) - ab[1] * (seg[:, 0] - a[0])) / L
        k = int(np.argmax(d))
        if d[k] > eps:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return pts[keep]


def simplify_closed(loop, eps):
    """Douglas-Peucker num laço fechado: corta no ponto mais distante do início."""
    far = int(np.argmax(np.hypot(*(loop - loop[0]).T)))
    a = douglas_peucker(loop[:far + 1], eps)
    b = douglas_peucker(np.vstack([loop[far:], loop[:1]]), eps)
    return np.vstack([a[:-1], b[:-1]])


def chaikin(pts, iters=2, closed=True):
    p = np.asarray(pts, float)
    for _ in range(iters):
        q = np.roll(p, -1, axis=0) if closed else p[1:]
        p0 = p if closed else p[:-1]
        new = np.empty((len(p0) * 2, 2))
        new[0::2] = 0.75 * p0 + 0.25 * q
        new[1::2] = 0.25 * p0 + 0.75 * q
        p = new
    return p


def perimeter(loop):
    return float(np.hypot(*np.diff(np.vstack([loop, loop[:1]]), axis=0).T).sum())


def trace(img, alpha_thr=100, detail_q=0.24, eps=1.3, min_outline=40, min_detail=26):
    """Imagem RGBA -> (contornos, detalhes, aguada).
    contornos/detalhes: listas de polilinhas fechadas já suavizadas; aguada: Surface RGBA em cinza."""
    s = img.convert_alpha()
    rgb = pygame.surfarray.array3d(s).astype(np.float32)
    al = pygame.surfarray.array_alpha(s)
    inside = al > alpha_thr
    lum = rgb[..., 0] * .299 + rgb[..., 1] * .587 + rgb[..., 2] * .114
    outlines = []
    for lp in marching_squares(inside):
        if perimeter(lp) >= min_outline:
            outlines.append(chaikin(simplify_closed(lp, eps), 2))
    vals = lum[inside]
    # aguada: a luz da imagem (levemente clareada) quantizada em 4 tons de tinta - camadas de
    # aguada sobrepostas, como numa pintura a nanquim - e depois suavizada
    base = np.clip(45 + 1.45 * lum, 0, 240)
    levels = np.array([62, 118, 170, 220], np.float32)
    tone = levels[np.argmin(np.abs(base[..., None] - levels), axis=-1)]
    # manchas de tinta: as regiões mais escuras (vincos, espinhos, escamas) em tinta quase cheia
    dark = inside & (lum < np.quantile(vals, detail_q) if len(vals) else inside)
    tone = np.where(dark, 38, tone).astype(np.uint8)
    details = []
    for lp in marching_squares(dark):
        pr = perimeter(lp)
        if pr >= min_detail * 3:              # só as manchas compridas viram traço (bordas dos espinhos)
            details.append(chaikin(simplify_closed(lp, eps * 1.5), 1))
    wash = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    pygame.surfarray.blit_array(wash, np.dstack([tone, tone, tone]))
    pygame.surfarray.pixels_alpha(wash)[...] = np.where(inside, 255, 0).astype(np.uint8)
    w, h = wash.get_size()
    wash = pygame.transform.smoothscale(pygame.transform.smoothscale(wash, (max(1, w // 2), max(1, h // 2))), (w, h))
    return outlines, details, wash
