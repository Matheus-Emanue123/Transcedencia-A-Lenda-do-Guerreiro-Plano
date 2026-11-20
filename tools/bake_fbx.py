"""
bake_fbx.py - Converte o "Magic Summoning Circle" (City Building Game Art, OpenGameArt, CC0) para o jogo.

Uso (a partir da raiz do projeto):
    python tools/bake_fbx.py

O modelo vem em FBX 6.1 ASCII: um arquivo de texto com blocos

    Model: "Model::Circle_022", "Mesh" {
        Vertices: x0,y0,z0, x1,y1,z1, ...
        PolygonVertexIndex: a,b,c,-d-1, ...      <- o último índice de cada polígono vem negado (-i-1)
    }

Passos:
1. Lê os três objetos: Circle_022 (plataforma de pedra), Cube (as esferas de luz) e Cube_001 (cerca, descartada).
2. Converte Z para cima -> Y para cima (rotação de -90° em X) e gira -90° em Y para a frente do santuário
   (o círculo pequeno da frente) ficar em +z.
3. Descobre o PERFIL dos degraus (altura máxima por faixa de raio) e os três círculos pequenos (satélites).
4. Troca o piso superior do degrau central e de cada satélite por UM polígono só (um disco). O decal do círculo
   mágico é ordenado no algoritmo do pintor logo depois desse piso, e isso só dá certo se o piso for uma face
   única centrada (com várias faces, as que ficassem mais perto da câmera cobririam parte do círculo).
5. Simplifica o resto por colapso de arestas com erro quádrico (engine/model.simplify_qem).
6. Salva assets/models/sant_circulo.npz (malha + perfil dos degraus + satélites + posições das esferas),
   já na escala do jogo: o degrau central tem raio R_MAIN metros.
"""
import os
import re
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SRC = os.path.join(ROOT, 'assets', 'models', 'src', 'santuario', 'circulo', 'SummoningCircle.fbx')
DST = os.path.join(ROOT, 'assets', 'models', 'sant_circulo.npz')
R_MAIN = 6.15          # raio do degrau central no jogo (metros)
STONE = (132, 134, 148)


def read_fbx_ascii(path):
    txt = open(path, encoding='latin1').read()
    meshes = {}
    for m in re.finditer(r'Model: "Model::([^"]+)", "Mesh" \{', txt):
        blk = txt[m.end():m.end() + 3_000_000]

        def arr(key):
            i = blk.index(key + ':') + len(key) + 1
            lines = []
            for line in blk[i:].split('\n'):
                if lines and not line.strip().startswith(','):
                    break
                lines.append(line)
            return np.array([float(x) for x in ''.join(lines).replace('\t', '').split(',') if x.strip()])
        try:
            v = arr('Vertices').reshape(-1, 3)
            idx = arr('PolygonVertexIndex').astype(int)
        except ValueError:
            continue
        faces, cur = [], []
        for k in idx:
            if k < 0:
                cur.append(-k - 1)
                faces.append(tuple(cur))
                cur = []
            else:
                cur.append(k)
        v = v[:, [0, 2, 1]] * np.array([1.0, 1.0, -1.0])          # Z para cima -> Y para cima
        v = np.stack([v[:, 2] * -1.0, v[:, 1], v[:, 0]], axis=1)    # Ry(-90°): +x vira +z (frente)
        meshes[m.group(1)] = (v, faces)
    return meshes


def disc(cx, cz, r, y, n):
    """Polígono regular (n lados) no plano y, em sentido anti-horário visto de cima (normal para cima)."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.stack([cx + r * np.sin(a), np.full(n, y), cz + r * np.cos(a)], axis=1)


def crescent(cx, cz, rad, y, R, n=24):
    """Piso do satélite SEM a parte que fica por baixo do disco central (raio R): um "crescente" -
    arco externo do satélite e, de volta, arco da borda do disco central. Polígono côncavo (o
    preenchimento por varredura do pygame lida com isso), anti-horário visto de cima."""
    a = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    p = np.stack([cx + rad * np.sin(a), cz + rad * np.cos(a)], axis=1)
    out = np.hypot(p[:, 0], p[:, 1]) >= R
    k0 = int(np.argmax(~out))                                     # gira a lista para começar num ponto de dentro
    p, out = np.roll(p, -k0, axis=0), np.roll(out, -k0)
    arc = p[out]
    arc = arc[np.linspace(0, len(arc) - 1, n).astype(int)]
    a0 = np.arctan2(arc[-1, 0], arc[-1, 1])
    a1 = np.arctan2(arc[0, 0], arc[0, 1])
    da = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
    back = [(R * np.sin(a0 + da * t), R * np.cos(a0 + da * t)) for t in np.linspace(0, 1, 8)[1:-1]]
    pts = np.vstack([arc, back])
    return np.stack([pts[:, 0], np.full(len(pts), y), pts[:, 1]], axis=1)


def main():
    from engine import model as MDL
    meshes = read_fbx_ascii(SRC)
    v, faces = meshes['Circle_022']
    r = np.hypot(v[:, 0], v[:, 2])
    main_r = 41.0
    # perfil dos degraus: altura máxima por faixa de raio (só o disco central)
    edges = np.arange(0, main_r + 1.0, 1.0)
    prof = []
    for r0 in edges[:-1]:
        s = v[(r >= r0) & (r < r0 + 1.0)]
        prof.append(float(s[:, 1].max()) if len(s) else 0.0)
    prof = np.array(prof)
    # faixas sem vértice (o meio de um piso plano só tem vértices nas bordas) herdam a altura da próxima
    # faixa para fora: a borda externa de cada degrau tem a altura do próprio degrau
    for i in range(len(prof) - 2, -1, -1):
        if prof[i] == 0.0:
            prof[i] = prof[i + 1]
    top_y = float(prof[:28].max())
    top_r = float(edges[np.nonzero(prof >= top_y - 0.05)[0].max() + 1])     # raio do piso superior
    # satélites: vértices fora do disco central, agrupados pelo ângulo
    sat_v = v[r > main_r + 1]
    ang = np.degrees(np.arctan2(sat_v[:, 0], sat_v[:, 2]))
    sats = []
    for a0 in (0.0, 90.0, -90.0):
        d = (ang - a0 + 180) % 360 - 180
        s = sat_v[np.abs(d) < 35]
        ra = np.radians(a0)
        radial = s[:, 0] * np.sin(ra) + s[:, 2] * np.cos(ra)            # distância ao longo da direção do satélite
        tang = s[:, 0] * np.cos(ra) - s[:, 2] * np.sin(ra)
        rad = float(tang.max() - tang.min()) / 2                        # o satélite continua por baixo do disco central:
        dist = float(radial.max()) - rad                                # o centro vem da borda externa menos o raio
        sats.append((dist * np.sin(ra), dist * np.cos(ra), rad, float(s[:, 1].max())))
    # tira o piso superior (e os sulcos dele) do disco central e de cada satélite
    F = [np.array(f) for f in faces]
    cen = np.array([v[f].mean(axis=0) for f in F])
    rc = np.hypot(cen[:, 0], cen[:, 2])
    drop = rc < top_r - 0.6
    for cx, cz, rad, sy in sats:                                        # só a parte do satélite fora do disco central
        drop |= (np.hypot(cen[:, 0] - cx, cen[:, 2] - cz) < rad - 0.6) & (cen[:, 1] > sy - 1.0) & (rc > main_r + 0.3)
    keep = [tuple(int(i) for i in f) for f, d in zip(F, drop) if not d]
    # triangula (QEM trabalha com triângulos) e simplifica
    tris = [(f[0], f[i], f[i + 1]) for f in keep for i in range(1, len(f) - 1)]
    cols = [STONE] * len(tris)
    used = sorted({i for t in tris for i in t})
    remap = {o: n for n, o in enumerate(used)}
    vv = v[used]
    tris = [tuple(remap[i] for i in t) for t in tris]
    vh, fh, ch = MDL.simplify_qem(vv, tris, cols, 1300)
    vl, fl, cl = MDL.simplify_qem(vv, tris, cols, 520)
    # pisos únicos: disco central (32 lados) e satélites (16 lados)
    caps = [disc(0.0, 0.0, top_r, top_y, 32)] + [crescent(cx, cz, rad, sy, main_r) for cx, cz, rad, sy in sats]

    def add_caps(vs, fs, cs):
        vs = [np.asarray(vs)]
        fs, cs = list(fs), list(cs)
        off = len(vs[0])
        for cap in caps:
            vs.append(cap)
            fs.append(tuple(range(off, off + len(cap))))
            cs.append(STONE)
            off += len(cap)
        return np.vstack(vs), fs, cs
    vh, fh, ch = add_caps(vh, fh, ch)
    vl, fl, cl = add_caps(vl, fl, cl)
    k = R_MAIN / main_r                                                  # escala para metros
    # esferas de luz: centros dos agrupamentos de cubinhos do objeto "Cube"
    cube = meshes['Cube'][0]
    used_c = np.zeros(len(cube), bool)
    orbs = []
    for i in range(len(cube)):
        if not used_c[i]:
            near = np.linalg.norm(cube - cube[i], axis=1) < 2.5
            used_c |= near
            orbs.append(cube[near].mean(axis=0))
    MDL.save_npz(DST, vh * k, fh, ch, vl * k, fl, cl)
    d = dict(np.load(DST))
    d['prof_r'] = edges[:-1] * k
    d['prof_h'] = prof * k
    d['sats'] = np.array([(cx * k, cz * k, rad * k, sy * k) for cx, cz, rad, sy in sats])
    d['orbs'] = np.array(orbs) * k
    d['top'] = np.array([top_r * k, top_y * k])
    np.savez_compressed(DST, **d)
    print(f'sant_circulo.npz: {len(faces)} faces -> hi {len(fh)}, lo {len(fl)}; piso r={top_r * k:.2f} m, '
          f'h={top_y * k:.2f} m; satélites {[(round(a * k, 2), round(b * k, 2), round(c * k, 2)) for a, b, c, _ in sats]}; '
          f'{len(orbs)} esferas')


if __name__ == '__main__':
    main()
