"""
bake_cenario.py - Monta os modelos do cenário da Fase IX a partir de peças BAIXADAS (todas CC0, exceto o chapéu).

Uso (a partir da raiz do projeto):
    python tools/bake_cenario.py            # refaz todos
    python tools/bake_cenario.py castle     # só um

Fontes (em assets/models/src/cenario, com a licença de cada pacote):
  - castelo/  Kenney Castle Kit 2.0 (CC0)        torres, muralhas, portão e bandeiras
  - vila/     Kenney Fantasy Town Kit 2.0 (CC0)  paredes, telhados, chaminé, pás do moinho
  - natureza/ Kenney Nature Kit 2.1 (CC0)        flores, pedras, vitórias-régias
  - poly/     Poly Pizza: Mountains e Cloud (Quaternius, CC0), Crystal (iPoly3D, CC0, prisma), Column Thin (Kenney, CC0),
              Wizard hat (Poly by Google, CC-BY 3.0)

Os kits da Kenney são MODULARES (uma peça por célula de 1 x 1). Cada modelo do jogo é uma lista de
peças, e cada peça entra na cena por uma matriz de modelagem:
        M_peça = T(x, y, z) · Ry(θ) · S(sx, sy, sz)
Depois de juntar as peças, a malha é normalizada para as MESMAS medidas do modelo que substitui
(o jogo continua usando as escalas de antes) e simplificada por colapso de arestas com erro
quádrico em dois níveis de detalhe (engine/model.simplify_qem), como as árvores.
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import bake_gltf as B                      # noqa: E402  (leitura de .glb: static_mesh)
from engine import model as MDL            # noqa: E402

SRC = os.path.join(ROOT, 'assets', 'models', 'src', 'cenario')
OUT = os.path.join(ROOT, 'assets', 'models')
_cache = {}


def piece(name):
    """Malha (vértices, faces, cores) de uma peça, lida uma vez só."""
    if name not in _cache:
        v, f, c, _ = B.static_mesh(os.path.join(SRC, name + '.glb'))
        _cache[name] = (v, f, c)
    return _cache[name]


def M(x=0.0, y=0.0, z=0.0, ry=0.0, s=1.0):
    """T(x, y, z) · Ry(ry) · S(s), com s escalar ou (sx, sy, sz)."""
    sx, sy, sz = (s, s, s) if np.isscalar(s) else s
    a = np.radians(ry)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    A = np.eye(4)
    A[:3, :3] = R @ np.diag([sx, sy, sz])
    A[:3, 3] = (x, y, z)
    return A


def compose(parts, recolor=None):
    """parts = [(peça, matriz)] -> uma malha só, no espaço do modelo."""
    vs, fs, cs, off = [], [], [], 0
    for name, A in parts:
        v, f, c = piece(name)
        vs.append(v @ A[:3, :3].T + A[:3, 3])
        if np.linalg.det(A[:3, :3]) < 0:                    # espelhamento inverte a orientação das faces
            f = [t[::-1] for t in f]
        fs.extend(tuple(i + off for i in t) for t in f)
        cs.extend(recolor(name, col) if recolor else col for col in c)
        off += len(v)
    v = np.vstack(vs)
    # solda vértices coincidentes entre peças vizinhas (a simplificação precisa da malha conectada)
    _, first, inv = np.unique(np.round(v, 4), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    fs = [tuple(int(inv[i]) for i in t) for t in fs]
    keep = [k for k, t in enumerate(fs) if len(set(t)) == 3]
    return v[first], [fs[k] for k in keep], [cs[k] for k in keep]


def fit(v, width=None, height=None, center=True):
    """Apoia no chão e escala pela largura (maior lado em XZ) ou pela altura."""
    v = v.copy()
    mn, mx = v.min(axis=0), v.max(axis=0)
    if center:
        v[:, 0] -= (mn[0] + mx[0]) / 2
        v[:, 2] -= (mn[2] + mx[2]) / 2
    v[:, 1] -= mn[1]
    ext = mx - mn
    k = width / max(ext[0], ext[2]) if width else height / ext[1]
    return v * k


RICH = 4      # malha principal: até RICH x o orçamento base (Fase IX na GPU); a simplificada fica com o orçamento base


def save(dst, v, f, c, hi, lo):
    """Grava duas malhas: a completa (até RICH·hi faces, usada com a GPU) e a simplificada (hi faces, usada pelo
    renderizador por software e pela abertura). Montanhas e pedras, sempre longe ou pequenas, ficam no software
    com o orçamento lo."""
    hi, lo = hi * RICH, (lo if dst in ('mountain', 'rocks', 'castle_big', 'castle_big_aberto') else hi)
    vh, fh, ch = MDL.simplify_qem(v, f, c, hi) if len(f) > hi else (v, f, c)
    vl, fl, cl = MDL.simplify_qem(v, f, c, lo) if len(f) > lo else (v, f, c)
    MDL.save_npz(os.path.join(OUT, dst + '.npz'), vh, fh, ch, vl, fl, cl)
    e = v.max(axis=0) - v.min(axis=0)
    print(f'{dst:<12} {len(f):5d} faces -> hi {len(fh):4d}, lo {len(fl):4d}   medidas {e.round(2)}')


# --------------------------------------------------------------- cores
def lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def gray_stone(name, c):
    """Arenito do Castle Kit -> pedra cinza (como os muros dos santuários). Telhados azuis, madeira e
    bandeiras ficam com a cor original."""
    r, g, b = c
    if r > b + 25 and lum(c) > 120 and 'flag' not in name:         # tons de areia claros
        L = lum(c)
        return (int(L * 0.80 + 34), int(L * 0.78 + 32), int(L * 0.74 + 30))      # pedra clara, levemente quente
    return c


def town(name, c):
    """Fantasy Town Kit: paredes de pedra lilás -> pedra clara quente; telhados mais vivos."""
    r, g, b = c
    if b >= r and b >= g and abs(r - g) < 30 and lum(c) > 110:     # pedra lilás-acinzentada
        L = lum(c)
        return (int(L * 0.95), int(L * 0.90), int(L * 0.82))
    return c


# ------------------------------------------------------------ modelos
C = 'castelo/'
V = 'vila/'
N = 'natureza/'
P = 'poly/'


def castle():
    """Castelo de Volumar: torre de menagem 2x2 com janelas e telhado azul, quatro torres hexagonais
    nos cantos, muralha com ameias e o portão (duas meias-portadas espelhadas + grade de ferro).
    O portão é montado em -z e o castelo inteiro gira 180° no fim (o jogo gira de volta para a praça)."""
    p = []
    # torre de menagem (escala 2)
    p += [(C + 'tower-square-base', M(0, 0, 0, s=2.2)),
          (C + 'tower-square-mid-windows', M(0, 2.2, 0, s=2.2)),
          (C + 'tower-square-mid-windows', M(0, 4.4, 0, ry=90, s=2.2)),
          (C + 'tower-square-top-roof-high-windows', M(0, 6.6, 0, s=2.2))]
    # torres dos cantos
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = 2.5 * sx, 2.5 * sz
            p += [(C + 'tower-hexagon-base', M(x, 0, z, s=1.25)),
                  (C + 'tower-hexagon-base', M(x, 1.31 * 1.25, z, ry=30, s=1.25)),
                  (C + 'tower-hexagon-mid', M(x, 2.62 * 1.25, z, s=1.25)),
                  (C + 'tower-hexagon-roof', M(x, (2.62 + 0.46) * 1.25, z, s=1.25)),
                  (C + 'flag-pennant', M(x, (2.62 + 0.46 + 0.83) * 1.25 - 0.1, z, ry=90 * sx, s=1.1))]
    # muralhas: 4 lados, 4 módulos cada (entre as torres); na frente, o portão no meio
    for side, ry in (('n', 0), ('s', 180), ('e', 90), ('w', 270)):
        for k in (-1.5, -0.5, 0.5, 1.5):
            if side == 's' and abs(k) == 0.5:
                continue
            if side in ('n', 's'):
                x, z = k, 2.5 if side == 'n' else -2.5
            else:
                x, z = 2.5 if side == 'e' else -2.5, k
            p.append((C + 'wall', M(x, 0, z, ry=ry if side in ('e', 'w') else 0)))
    # portão (frente = -z): portal em duas metades espelhadas, grade e estandartes
    p += [(C + 'wall-doorway', M(0, 0, -2.5, s=(2, 1.3, 1))),
          (C + 'wall-doorway', M(0, 0, -2.5, s=(-2, 1.3, 1))),
          (C + 'metal-gate', M(0, 0, -2.5, ry=90, s=(1, 1.3, 1.5))),
          (C + 'flag-banner-long', M(-1.2, 0.6, -3.05, ry=90, s=0.9)),
          (C + 'flag-banner-long', M(1.2, 0.6, -3.05, ry=90, s=0.9))]
    v, f, c = compose(p, gray_stone)
    v[:, [0, 2]] *= -1                     # Ry(180): o portão vai para +z, como no castelo antigo
    save('castle', fit(v, height=2.53), f, c, 1500, 420)



def xf(parts, A):
    """Aplica a mesma matriz A (à esquerda) a um grupo de peças: parts -> [(peça, A·Mi)]."""
    return [(n, A @ Mi) for n, Mi in parts]


def fortress_color(name, c):
    """Castelo grande: arenito -> pedra cinza (gray_stone); telhados verdes/vermelhos da vila -> o azul
    dos telhados do Castle Kit, mantendo o claro/escuro."""
    if name.startswith(V) and 'roof' in name:
        r, g, b = c
        if max(c) - min(c) > 40 and not (r > g > b and r - b < 110 and lum(c) < 140):   # telha colorida
            k = lum(c) / 125.0
            return (int(min(255, 87 * k)), int(min(255, 111 * k)), int(min(255, 185 * k)))
    if name.startswith(V):
        c = town(name, c)
    return gray_stone(name, c)


def castle_hall(n, floors=1):
    """Ala do castelo: fileira de n células (ao longo de z) com paredes de pedra da vila, janelas,
    porta voltada para o pátio (+x) e telhado de duas águas, uma peça por célula."""
    cells = [(0.0, k - (n - 1) / 2) for k in range(n)]
    kinds = ['wall-window-stone', 'wall-window-stone', 'wall-door', 'wall-window-stone', 'wall-window-stone', 'wall']
    p = house_walls(cells, 0, kinds, 0.0)
    for fl in range(1, floors):
        p += house_walls(cells, fl, ['wall-window-stone'], float(fl))
    p += [(V + 'roof-gable', M(cx, float(floors), cz, ry=90, s=(1.0, 1.1, 1.0))) for cx, cz in cells]
    return p


def round_tower(x, z, s, levels=2, flag_ry=0.0):
    """Torre redonda: tambores (tower-base) empilhados, coroa de ameias e telhado cônico."""
    p = [(C + 'tower-base', M(x, 1.31 * s * k, z, s=s)) for k in range(levels)]
    y = 1.31 * s * levels
    p += [(C + 'tower-top', M(x, y, z, s=s)),
          (C + 'tower-hexagon-roof', M(x, y + 0.1 * s, z, s=s * 1.12)),
          (C + 'flag-pennant', M(x, y + 0.1 * s + 0.83 * s * 1.12 - 0.1, z, ry=flag_ry, s=1.1))]
    return p


def castle_big(aberto=False):
    """Castelo de Volumar, a fortaleza: o castelo pequeno (torre de menagem e quatro torres hexagonais) vira
    o núcleo, recuado, dentro de uma MURALHA externa com torres redondas nos cantos. Na frente, a casa do
    portão: passagem em arco, grade levadiça, ponte levadiça e torres redondas dos lados. Entre a muralha e o
    núcleo fica o pátio, com duas alas (salões com telhado) e escadas para o adarve.
    Montado com a frente em -z; no fim gira 180°, como o castelo pequeno.
    aberto=True grava castle_big_aberto: a grade levadiça erguida para dentro da casa do portão (a Planícia
    transcendida abre o castelo, e o pátio guarda as estátuas dos criadores)."""
    p = []
    DZ = 2.2                                                     # núcleo recuado: abre o pátio na frente
    core = [(C + 'tower-square-base', M(0, 0, 0, s=2.2)),
            (C + 'tower-square-mid-windows', M(0, 2.2, 0, s=2.2)),
            (C + 'tower-square-mid-windows', M(0, 4.4, 0, ry=90, s=2.2)),
            (C + 'tower-square-top-roof-high-windows', M(0, 6.6, 0, s=2.2))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = 2.5 * sx, 2.5 * sz
            core += [(C + 'tower-hexagon-base', M(x, 0, z, s=1.25)),
                     (C + 'tower-hexagon-base', M(x, 1.31 * 1.25, z, ry=30, s=1.25)),
                     (C + 'tower-hexagon-mid', M(x, 2.62 * 1.25, z, s=1.25)),
                     (C + 'tower-hexagon-roof', M(x, (2.62 + 0.46) * 1.25, z, s=1.25)),
                     (C + 'flag-pennant', M(x, (2.62 + 0.46 + 0.83) * 1.25 - 0.1, z, ry=90 * sx, s=1.1))]
    for side in 'nsew':
        for k in (-1.5, -0.5, 0.5, 1.5):
            if side == 's' and abs(k) == 0.5:
                continue
            if side in 'ns':
                core.append((C + 'wall', M(k, 0, 2.5 if side == 'n' else -2.5)))
            else:
                core.append((C + 'wall', M(2.5 if side == 'e' else -2.5, 0, k, ry=90)))
    core += [(C + 'wall-doorway', M(0, 0, -2.5, s=(2, 1.3, 1))),
             (C + 'wall-doorway', M(0, 0, -2.5, s=(-2, 1.3, 1))),
             (C + 'door', M(0, 0, -2.5, ry=90, s=(1, 1.9, 2.4))),
             (C + 'flag-banner-long', M(-1.2, 0.6, -3.05, ry=90, s=0.9)),
             (C + 'flag-banner-long', M(1.2, 0.6, -3.05, ry=90, s=0.9))]
    p += xf(core, M(0, 0, DZ))

    # muralha externa (meia largura R), mais alta que a do núcleo
    R, WH = 6.5, 1.25
    for t in np.arange(-5.5, 5.51, 1.0):
        p.append((C + 'wall', M(t, 0, R, s=(1, WH, 1))))                       # fundo
        p.append((C + 'wall', M(R, 0, t, ry=90, s=(1, WH, 1))))                # lados
        p.append((C + 'wall', M(-R, 0, t, ry=90, s=(1, WH, 1))))
        if abs(t) > 1.6:
            p.append((C + 'wall', M(t, 0, -R, s=(1, WH, 1))))                  # frente, menos o portão
    for t in (-3.5, 3.5):                                                      # pilares no meio dos lados
        p += [(C + 'wall-pillar', M(t, 0, R, s=(1, WH, 1))), (C + 'wall-pillar', M(R, 0, t, ry=90, s=(1, WH, 1))),
              (C + 'wall-pillar', M(-R, 0, t, ry=90, s=(1, WH, 1)))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            p += round_tower(R * sx, R * sz, 1.75, 2, flag_ry=90 * sx)
    # casa do portão
    G = 2.3
    p += [(C + 'tower-square-arch', M(0, 0, -R, s=G)),
          (C + 'tower-square-mid-windows', M(0, 1.01 * G, -R, s=G)),
          (C + 'tower-square-top-roof-high', M(0, 2.02 * G, -R, s=G)),
          (C + 'gate', M(0, 1.5 if aberto else 0.0, -R - 0.2, ry=90, s=2.25)),     # grade levadiça
          (C + 'bridge-draw', M(0, 0.02, -R - 1.08, ry=-90, s=(2.4, 1, 1.7))),       # ponte baixada
          (C + 'flag-banner-long', M(-0.75, 1.15 * G, -R - 1.12, ry=90, s=1.0)),
          (C + 'flag-banner-long', M(0.75, 1.15 * G, -R - 1.12, ry=90, s=1.0))]
    for sx in (-1, 1):
        p += round_tower(1.85 * sx, -R - 0.15, 1.3, 2, flag_ry=90 * sx)
    # pátio: duas alas (salões) junto às muralhas laterais, portas para o centro, e escadas para o adarve
    for sx in (-1, 1):
        hall = castle_hall(4, floors=2)
        A = M(4.75 * sx, 0, -2.6, ry=0 if sx < 0 else 180, s=1.25)
        p += xf(hall, A)
        p.append((C + 'stairs-stone', M(3.0 * sx, 0, -R + 0.62, ry=90, s=(2.2, 2.25, 2.2))))
    v, f, c = compose(p, fortress_color)
    v[:, [0, 2]] *= -1                     # Ry(180): o portão vai para +z
    save('castle_big_aberto' if aberto else 'castle_big', fit(v, height=2.53), f, c, 8000, 2600)    # na GPU, a malha inteira


def watchtower():
    """Torre de vigia: base, corpo com janelas, mirante de madeira aberto e telhado alto."""
    w = (1.45, 1.0, 1.45)                                  # mais larga que a peça do kit
    p = [(C + 'tower-square-base', M(0, 0, 0, s=w)),
         (C + 'tower-square-mid-windows', M(0, 1.0, 0, s=w)),
         (C + 'tower-square-mid-open', M(0, 2.0, 0, s=w)),
         (C + 'tower-square-top-roof-high', M(0, 3.0, 0, s=w)),
         (C + 'flag', M(0.0, 4.4, 0, s=0.8))]
    v, f, c = compose(p, gray_stone)
    save('watchtower', fit(v, height=1.98), f, c, 520, 150)


def house_walls(cells, floor, kinds, y):
    """Paredes de um andar em volta das células (x, z). A peça de parede da vila fica na face +x da
    célula; Ry gira para as outras faces: 90° -> -z, 180° -> -x, 270° -> +z."""
    p = []
    S = set(cells)
    dirs = [((1, 0), 0), ((0, -1), 90), ((-1, 0), 180), ((0, 1), 270)]
    k = 0
    for (cx, cz) in cells:
        for (dx, dz), ry in dirs:
            if (cx + dx, cz + dz) in S:
                continue
            p.append((V + kinds[k % len(kinds)], M(cx, y, cz, ry=ry)))
            k += 1
    return p


def house(name, upper, roof, door_side_first=True):
    """Casa 2x2: térreo de pedra (porta e janelas), andar de cima opcional em madeira, telhado de duas
    águas (uma peça ampliada para cobrir as quatro células) e chaminé."""
    cells = [(-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5)]
    ground = ['wall-door', 'wall-window-shutters', 'wall', 'wall-window-shutters']
    p = house_walls(cells, 0, ground, 0.0)
    p += [(V + 'wall-block', M(cx, 0, cz, s=(1, 0.04, 1))) for cx, cz in cells]          # piso
    top = 1.0
    if upper:
        p += house_walls(cells, 1, ['wall-wood-window-shutters', 'wall-wood', 'wall-wood-window-shutters'], 1.0)
        top = 2.0
    p += [(V + roof, M(0, top, 0, s=(1.9, 1.5, 1.9))),
          (V + 'chimney', M(0.15, top + 0.25, 0.45, s=(1, 1.1, 1)))]
    v, f, c = compose(p, town)
    save(name, fit(v, width=1.67), f, c, 700, 200)


def mill():
    """Moinho: torre redonda de pedra em dois andares com telhado cônico. As pás são outro modelo
    (mill_blades), que o jogo gira em torno do eixo z."""
    p = [(C + 'tower-base', M(0, 0, 0, s=(2.0, 1.0, 2.0))),
         (C + 'tower-base', M(0, 1.31, 0, ry=45, s=(1.85, 1.0, 1.85))),
         (C + 'tower-top', M(0, 2.62, 0, s=(1.9, 1.0, 1.9))),
         (C + 'tower-hexagon-roof', M(0, 2.70, 0, s=(2.3, 1.5, 2.65))),
         (V + 'wall-door', M(0, 0, -0.55, ry=90, s=(1, 0.9, 0.8)))]
    v, f, c = compose(p, gray_stone)
    v = fit(v, height=1.62)
    save('mill', v, f, c, 700, 200)
    # pás: o disco das pás do kit está no plano YZ; Ry(90) leva para o plano XY (o jogo gira em z)
    v, f, c = compose([(V + 'windmill', M(0, 0, 0, ry=90))])
    v = fit(v, width=1.38)
    save('mill_blades', v, f, c, 420, 140)


def well():
    """Poço: anel de pedra com ameias (Castle Kit) ampliado na altura, dois postes de madeira,
    travessa e telhadinho."""
    p = [(C + 'tower-top', M(0, 0, 0, s=(1.0, 3.2, 1.0))),
         (V + 'pillar-wood', M(-0.42, 0, 0, s=(1, 0.95, 1))),
         (V + 'pillar-wood', M(0.42, 0, 0, s=(1, 0.95, 1))),
         (V + 'roof-point', M(0, 0.9, 0, s=(1.05, 0.6, 0.8)))]
    v, f, c = compose(p, gray_stone)
    save('well', fit(v, width=1.0), f, c, 400, 110)


def rocks():
    """Grupo de pedras do Nature Kit."""
    p = [(N + 'rock_tallB', M(0, 0, 0, s=1.0)),
         (N + 'rock_largeA', M(0.55, 0, 0.15, ry=40)),
         (N + 'rock_largeC', M(-0.55, 0, -0.1, ry=-20, s=0.9)),
         (N + 'stone_smallB', M(0.25, 0, -0.55)),
         (N + 'rock_smallA', M(-0.3, 0, 0.45, ry=70))]
    # as pedras "rock" do kit são marrons com musgo turquesa: viram rocha cinza com musgo verde
    v, f, c = compose(p, lambda n, col: (int(lum(col) * 0.62), int(lum(col) * 0.78), int(lum(col) * 0.5))
                      if col[1] > col[0] + 15 else (int(lum(col) * 0.86), int(lum(col) * 0.86), int(lum(col) * 0.9)))
    save('rocks', fit(v, width=1.9), f, c, 220, 70)


def by_height(v, f, c, rule):
    """Recolore cada face pela altura relativa do seu centro (0 = base, 1 = topo)."""
    y = v[:, 1]
    lo_, hi_ = y.min(), y.max()
    return [rule((y[list(t)].mean() - lo_) / (hi_ - lo_), col) for t, col in zip(f, c)]


def mountain():
    """Montanhas de Quaternius com neve nos picos (faces acima de 72% da altura) e rocha fria."""
    v, f, c = compose([(P + 'mountains', M())])
    v = fit(v, width=1.8)

    def rule(h, col):
        L = lum(col)
        if h > 0.42:
            return (244, 247, 252)
        return (int(L * 0.95 + 18), int(L * 0.98 + 20), int(L * 1.05 + 26))
    save('mountain', v, f, by_height(v, f, c, rule), 700, 220)


def crystal():
    """Cristal Dimensional (altura 1): um prisma hexagonal com as duas pontas facetadas ("Crystal", iPoly3D,
    CC0). O azul original vira o ciano dos cristais, mantendo o claro/escuro de cada face (os altares retingem
    pela cor de cada um, a partir desse sombreado)."""
    v, f, c = compose([(P + 'crystal_prism', M())], lambda n, col: tuple(
        int(min(255, k * lum(col) / 70)) for k in (90, 200, 245)))
    save('crystal', fit(v, height=1.0), f, c, 220, 80)


def cloud():
    """Nuvem (Quaternius). O jogo a desenha sem iluminação (longe, contra o céu): o sombreado vem
    gravado nas cores - faces de cima quase brancas, as de baixo azuladas, pela normal de cada face."""
    v, f, c = compose([(P + 'cloud', M())])
    v = fit(v, width=1.0)
    vh, fh, ch = MDL.simplify_qem(v, f, c, 160 * RICH) if len(f) > 160 * RICH else (v, f, c)
    vl, fl, cl = MDL.simplify_qem(v, f, c, 160)

    def shade(V, F):
        out = []
        for t in F:
            a, b, d = V[t[0]], V[t[1]], V[t[2]]
            n = np.cross(b - a, d - a)
            ny = n[1] / (np.linalg.norm(n) + 1e-12)
            k = 0.5 + 0.5 * ny                                     # 1 = virada para cima
            out.append(tuple(int(x) for x in np.array((198, 212, 232)) * (1 - k) + np.array((255, 255, 255)) * k))
        return out
    MDL.save_npz(os.path.join(OUT, 'cloud.npz'), vh, fh, shade(vh, fh), vl, fl, shade(vl, fl))
    print(f'cloud        {len(f):5d} faces -> hi {len(fh):4d}, lo {len(fl):4d}')


def obelisk():
    """Gnômon do relógio de sol (Ritual da Luz): coluna fina da Kenney, altura 1 (o jogo usa 7 m)."""
    v, f, c = compose([(P + 'column_thin', M())])
    save('obelisk', fit(v, height=1.0), f, c, 200, 44)


def hat():
    """Chapéu de mago do Volumar (Poly by Google, CC-BY 3.0): altura 1, apoiado em y = 0."""
    v, f, c = compose([(P + 'wizard_hat', M())], lambda n, col: (
        (int(lum(col) * 0.9 + 70), int(lum(col) * 0.45 + 25), int(lum(col) * 1.0 + 110))))
    save('hat', fit(v, height=1.0), f, c, 260, 90)


def flowers():
    """Canteiros de flores do Nature Kit: 7 flores em roseta, três combinações de cor."""
    rnd = np.random.default_rng(5)
    for name, kinds in (('flowers_a', ['flower_redA', 'flower_yellowB', 'flower_redC', 'flower_yellowA']),
                        ('flowers_b', ['flower_purpleA', 'flower_purpleC', 'flower_yellowC', 'flower_purpleB']),
                        ('flowers_c', ['flower_redB', 'flower_purpleB', 'flower_yellowB', 'flower_redA'])):
        p = []
        for k in range(7):
            a = k * 2.4
            r = 0.0 if k == 0 else 0.22 + 0.06 * (k % 3)
            p.append((N + kinds[k % len(kinds)], M(r * np.cos(a), 0, r * np.sin(a), ry=float(rnd.uniform(0, 360)),
                                                   s=float(rnd.uniform(0.85, 1.2)))))
        # caules azul-esverdeados do kit -> verde de folha (as pétalas ficam com a cor original)
        v, f, c = compose(p, lambda n, col: (int(col[1] * 0.55), int(col[1] * 0.95), int(col[1] * 0.42))
                          if col[1] > col[0] + 12 and col[2] > col[0] else col)
        save(name, fit(v, width=1.0), f, c, 260, 70)


def lily():
    for name in ('lily_large', 'lily_small'):
        v, f, c = compose([(N + name, M())])
        v = fit(v, width=1.0)
        save(name, v, f, c, 80, 30)


JOBS = {'castle': castle, 'castle_big': castle_big, 'castle_big_aberto': lambda: castle_big(True), 'watchtower': watchtower, 'house': lambda: house('house', False, 'roof-gable'),
        'house_b': lambda: house('house_b', True, 'roof-high-gable'), 'mill': mill, 'well': well, 'rocks': rocks,
        'mountain': mountain, 'crystal': crystal, 'cloud': cloud, 'obelisk': obelisk, 'hat': hat,
        'flowers': flowers, 'lily': lily}

if __name__ == '__main__':
    for job in (sys.argv[1:] or JOBS):
        JOBS[job]()
