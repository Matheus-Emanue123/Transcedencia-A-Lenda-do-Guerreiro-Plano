"""
criadores.py - as estátuas dos três criadores (Adrian, João Francisco, Matheus), com o rosto de cada um
medido nas fotos (marcos_rosto.py + cabeca_base.py + ajuste_rosto.py).

    blender -b --factory-startup -P tools/guardioes_blender/criadores.py -- [rostos] [so=Adrian]

'rostos': só as cabeças em argila (frente e 3/4), para conferir a semelhança.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import ajuste_rosto as AJ   # noqa: E402
import cabeca_base as CB    # noqa: E402
import cabelo as CA         # noqa: E402

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SO = next((a.split('=', 1)[1] for a in ARGS if a.startswith('so=')), None)
OUT = os.path.join(AQUI, 'previas')
os.makedirs(OUT, exist_ok=True)

# fotos usadas por pessoa (índices em marcos/<pessoa>.npz) e ajustes que a rede não mede
PESSOAS = {
    # Adrian: rosto longo e magro, nariz comprido de ponte alta, maçãs marcadas, lábios finos, pescoço fino
    'Adrian': dict(usar=None, traco=dict(ponte=0.0035, nariz_larg=0.88, ponta=0.0015, labios=1.0, bochecha=-0.0025,
                                         mandibula=0.95, queixo=0.002, sobrancelha=0.0005, pescoco=0.9, orelhas=0.004)),
    # João: rosto redondo, bochechas cheias, mandíbula macia e larga, nariz reto médio
    'Joao': dict(usar=None, traco=dict(ponte=0.0025, nariz_larg=0.9, labios=0.8, bochecha=0.0055, mandibula=1.08,
                                       queixo=0.0, sobrancelha=0.001, pescoco=1.0)),
    # Matheus: rosto largo, mandíbula e pescoço grossos, nariz de ponta carnuda, lábio de cima fino
    'Matheus': dict(usar=None, traco=dict(ponte=0.0025, nariz_larg=0.97, ponta=0.002, labios=0.9, bochecha=0.005,
                                          mandibula=1.10, sobrancelha=0.002, pescoco=1.14)),
}
ORDEM = ['Adrian', 'Joao', 'Matheus']


def vco(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def setv(o, P):
    o.data.vertices.foreach_set('co', np.asarray(P, np.float64).ravel())
    o.data.update()


def pares_espelho(P0):
    """índice do vértice simétrico (x -> -x) de cada vértice, pela malha-base (simétrica)."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(P0))
    for i, p in enumerate(P0):
        kd.insert(p, i)
    kd.balance()
    return np.array([kd.find((-p[0], p[1], p[2]))[1] for p in P0]), kd


def olhos_simetricos(P0, P, olhos):
    """o olho do lado +x (esquerdo da pessoa, à direita na imagem) saía caído: a região dele vira o espelho
    exato do outro olho (pálpebras, dobra, canto), com transição suave para o resto do rosto."""
    par, _ = pares_espelho(P0)
    cs = sorted([vco(e).mean(0) for e in olhos], key=lambda c: c[0])
    cb = cs[1]                      # centro do olho +x (na base já deslocada só pelo globo; serve de âncora)
    d = np.linalg.norm((P0 - P0[np.argmin(np.linalg.norm(P0 - cb, axis=1))]) * np.array([1, 1, 1.25]), axis=1)
    w = AJ.ss(0.032, 0.018, d) * (P0[:, 0] > 0.004)
    M = P[par] * np.array([-1, 1, 1])
    P = P + w[:, None] * (M - P)
    # globo +x = espelho do globo -x
    e_neg, e_pos = sorted(olhos, key=lambda e: vco(e).mean(0)[0])
    Qn, Qp = vco(e_neg), vco(e_pos)
    from mathutils.kdtree import KDTree
    kd = KDTree(len(Qn))
    for i, q in enumerate(Qn - Qn.mean(0)):
        kd.insert(q, i)
    kd.balance()
    cn_ = Qn.mean(0)
    rel = Qp - Qp.mean(0)
    idx = [kd.find((-r[0], r[1], r[2]))[1] for r in rel]
    setv(e_pos, (Qn[idx] - cn_) * np.array([-1, 1, 1]) + cn_ * np.array([-1, 1, 1]))
    return P


def rosto(nome, Hmp, H):
    o, olhos = CB.corpo_base(nome)
    D, cor, bs = AJ.forma_pessoa(nome, Hmp, PESSOAS[nome]['usar'])
    T = H + D
    f, s, t = AJ.deformar(vco(o), H, T)
    P0 = vco(o)
    P = P0.copy()
    cab = P[:, 2] > 1.36
    P[cab] = f(P[cab])
    L = np.where(np.isnan(H), Hmp, H) + D
    P[cab] = AJ.esculpir(P[cab], L, PESSOAS[nome]['traco'])
    L = AJ.esculpir(L, L, PESSOAS[nome]['traco'])
    # normais coerentes (parte das faces da malha-base vem com a ordem invertida)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()
    for e in olhos:
        # o globo anda junto com as pálpebras: média do deslocamento da pele em volta dele
        Q = vco(e)
        c = Q.mean(0)
        perto = (np.linalg.norm(P0 - c, axis=1) < 0.022) & (P0[:, 1] < c[1] - 0.004)
        setv(e, Q + (P[perto] - P0[perto]).mean(0))
    P = olhos_simetricos(P0, P, olhos)
    setv(o, P)
    print(nome, 'escala', s.round(3), 'sorriso', bs.round(2), '|D| med', np.nanmean(np.linalg.norm(D, axis=1)).round(4))
    return o, olhos, L


def camera(sc, loc, alvo, lente=85):
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = lente
    cam.location = loc
    d = Vector(alvo) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return cam


def luzes(sc):
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.05, 0.05, 0.06, 1)
    for loc, en, tam in (((0.9, -1.4, 2.3), 90, 1.2), ((-1.2, -0.8, 1.7), 25, 1.5), ((0.0, 1.2, 2.2), 50, 0.6)):
        l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'AREA'))
        l.data.energy = en; l.data.size = tam; l.location = loc; sc.collection.objects.link(l)
        l.rotation_euler = (Vector((0, -0.05, 1.57)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def render_rostos():
    CB.cena_limpa()
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 900, 1100
    tmp, tmp_olhos = CB.corpo_base('tmp_base')
    Hmp, H = AJ.base_marcos([tmp] + tmp_olhos)
    for o in [tmp] + tmp_olhos:
        bpy.data.objects.remove(o)
    luzes(sc)
    for nome in ORDEM:
        if SO and nome != SO:
            continue
        o, olhos, L = rosto(nome, Hmp, H)
        CB.argila([o])
        CB.argila(olhos, (0.85, 0.85, 0.85, 1))
        for vista, loc in (('frente', (0, -0.95, 1.575)), ('34', (0.55, -0.78, 1.60)), ('perfil', (0.95, -0.05, 1.575))):
            cam = camera(sc, loc, (0, -0.06 if vista != 'perfil' else -0.05, 1.565))
            sc.render.filepath = os.path.join(OUT, f'rosto_{nome}_{vista}.png')
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(cam)
        for x in [o] + olhos:
            bpy.data.objects.remove(x)


# ------------------------------------------------------------------ cabelo, barba, pintura, acessórios
def nos_linha(ref, L, frente, tempora, costeleta, orelha, nuca_alta, nuca):
    zf = L[10][2]
    return [(0.0, zf + frente), (0.55, zf + frente + 0.003), (0.9, zf + tempora), (1.2, ref.orelha_topo + costeleta),
            (1.45, ref.orelha_topo + orelha), (1.95, ref.orelha_topo + orelha - 0.004), (2.4, nuca_alta), (np.pi, nuca)]


def extras(nome, o, olhos, L, mats, rng):
    """tudo que vai em volta do rosto de cada um. Devolve a lista de objetos."""
    sup = CA.Superficie(o)
    ref = CA.Ref(sup, L)
    c = ref.c
    objs = []
    fr = lambda X: CA.ss(c[1] + 0.03, c[1] - 0.05, X[:, 1])                     # 1 na frente
    topo = lambda X, a=0.0: CA.ss(ref.orelha_topo + a, ref.topo - 0.01, X[:, 2])  # 1 no alto
    if nome == 'Adrian':
        # cachos soltos e altos em cima, laterais e nuca em degradê (pele aparecendo embaixo)
        linha_cachos = nos_linha(ref, L, 0.008, 0.008, 0.044, 0.050, ref.orelha_topo + 0.030, ref.orelha_topo + 0.010)
        linha_baixa = nos_linha(ref, L, 0.010, 0.002, -0.012, 0.008, ref.orelha_base + 0.004, 1.505)
        # cabelo: cachos SOLTOS e largos (mechas que serpenteiam), volume médio; a frente CAI sobre a testa em
        # cachos separados; laterais e nuca curtas, sumindo no degradê
        Wa = np.array([0.0, c[1] + 0.030, ref.topo - 0.002])
        z_sobr = max(L[105][2], L[334][2]) + 0.006
        alto = lambda X: CA.ss(ref.orelha_topo + 0.018, ref.topo - 0.045, X[:, 2]) * CA.ss(0.074, 0.050, np.abs(X[:, 0]))

        def fluxo_a(q, n, s_, raiz):
            d = q - Wa; d = d - n * np.dot(d, n)
            d = d / max(np.linalg.norm(d), 1e-9)
            f = float(CA.ss(c[1] + 0.02, c[1] - 0.04, raiz[1]))
            cai = np.array([0, -0.2, -1.0]) * float(CA.ss(ref.topo - 0.02, ref.orelha_topo + 0.01, q[2]))
            # da frente para baixo: os cachos caem para a testa, um pouco para a direita dele (-x)
            return d + np.array([-0.25, -0.9, -0.5]) * f * 0.9 + cai * (1 - 0.5 * f)

        comp_a = lambda X: 0.012 + 0.085 * alto(X) * (0.85 + 0.35 * fr(X))
        vol_a = lambda X: 0.0018 + alto(X) * (0.026 + 0.008 * fr(X))

        def corte_a(C):
            # os cachos da testa acabam entre a linha do cabelo e as sobrancelhas
            # (borda irregular: cada cacho para numa altura)
            borda = z_sobr + 0.024 + 0.010 * np.sin(C[:, 0] * 95.0) + 0.006 * np.sin(C[:, 0] * 233.0 + 1.0)
            return ~((C[:, 1] < c[1] - 0.045) & (C[:, 2] < borda) & (np.abs(C[:, 0]) < 0.065))
        cfg = dict(linha=linha_cachos, dmin=0.0052, fluxo=fluxo_a, comp=comp_a, volume=vol_a, largura=0.0105, achata=0.62,
                   passos=24, ruido=0.30, onda=(0.0090, 0.040), cor=(0.10, 0.066, 0.046), ponta=lambda q: 0.004,
                   corte=corte_a)
        objs.append(CA.calota(nome + '_calota', o, lambda X: CA.ss(ref.linha(X, linha_cachos), ref.linha(X, linha_cachos) + 0.006, X[:, 2]),
                              lambda X: vol_a(X) * 0.45 + 0.0015, (0.06, 0.04, 0.03), mats['cabelo']))
        objs.append(CA.mechas_lisas(nome + '_cabelo', sup, ref, rng, cfg, mats['cabelo']))
        pint = dict(pele=(0.74, 0.47, 0.33), rosado=(0.76, 0.43, 0.33), labio=(0.66, 0.36, 0.32), sobr_cor=(0.05, 0.035, 0.025),
                    sobr_borda=0.0042, sobr_forca=1.55, barba_cor=(0.22, 0.14, 0.10),
                    barba_pintada={'queixo': 0.6, 'bigode': 0.55, 'cantos': 0.3, 'rosto': 0.22},
                    linha=linha_cachos, degrade=(linha_baixa, linha_cachos, 0.8), cabelo_cor=(0.09, 0.06, 0.045))
        CA.pintar(o, ref, L, pint)
        objs.append(CA.fios_barba(nome + '_barba', sup, ref, L, rng,
                                  [(lambda X: CA.regiao_barba(X, L, ref, 'queixo') * 0.7, 0.0032,
                                    lambda X, N: np.tile([0, -0.3, -1.0], (len(X), 1)), 0.0005),
                                   # bigode fino, ralo
                                   (lambda X: CA.regiao_barba(X, L, ref, 'bigode') * 0.45, 0.0030,
                                    lambda X, N: CA.nrm(np.stack([X[:, 0] * 6, np.full(len(X), -0.35), np.full(len(X), -1.0)], 1)), 0.00045)],
                                  (0.10, 0.07, 0.05), mats['cabelo'], dmin=0.0022))
        objs.append(CA.argolas(nome + '_argolas', sup, ref, mats['prata']))
        CA.pintar_olhos(olhos, (0.18, 0.10, 0.05))
    elif nome == 'Joao':
        # liso e volumoso: a frente SOBE da testa (testa livre) e vira num arco para a direita dele (-x), caindo
        # como uma asa sobre a orelha direita; no topo sai do redemoinho e desce pelos lados, cobrindo o alto das
        # orelhas com as pontas abrindo para fora; nuca média
        linha = nos_linha(ref, L, 0.012, 0.006, -0.018, 0.002, ref.orelha_base + 0.004, 1.495)
        W = np.array([0.020, c[1] + 0.050, ref.topo - 0.002])

        def fluxo(q, n, s, raiz):
            d = q - W; d = d - n * np.dot(d, n)
            d = d / max(np.linalg.norm(d), 1e-9)
            # raízes da frente: franja lateral. Saem para a frente/para cima (o volume levanta) e atravessam a testa
            # em diagonal para a direita dele (-x), descendo aos poucos até a têmpora
            f = float(CA.ss(c[1] + 0.010, c[1] - 0.050, raiz[1])) * float(CA.ss(ref.orelha_topo + 0.01, ref.orelha_topo + 0.04, raiz[2]))
            varre = np.array([-1.0, -0.30 + 0.25 * s, 0.20 - 0.85 * s]) * f * 2.0
            cai = np.array([0, 0.15, -1.0]) * float(CA.ss(ref.topo - 0.025, ref.orelha_topo, q[2])) * 0.9 * (1 - f)
            return d * (1 - 0.8 * f) + varre + cai

        comp = lambda X: 0.044 + 0.016 * CA.ss(ref.orelha_base, ref.orelha_topo + 0.02, X[:, 2]) +             0.070 * fr(X) * topo(X, 0.0) * (0.8 + 0.4 * CA.ss(-0.04, 0.04, X[:, 0]))
        vol = lambda X: 0.009 + 0.030 * topo(X, 0.02) + 0.016 * fr(X) * topo(X, 0.02)
        ponta = lambda q: 0.020 * float(CA.ss(0.050, 0.078, abs(q[0]))) * float(q[2] > ref.orelha_base) * (1.25 if q[0] < 0 else 0.85)
        z_sobr = max(L[105][2], L[334][2]) + 0.006

        def corte(C):
            # nada cai sobre os olhos: na testa, as pontas acabam bem acima das sobrancelhas
            # a borda da frente é diagonal: alta do lado esquerdo dele (+x), descendo até a têmpora direita (-x)
            borda = z_sobr + 0.030 - 0.020 * CA.ss(0.03, -0.055, C[:, 0])
            na_testa = (C[:, 1] < c[1] - 0.040) & (C[:, 2] < borda) & (np.abs(C[:, 0]) < 0.066)
            # do lado direito (-x) a asa cobre o alto da orelha; do esquerdo, fica acima dela
            z_orelha = np.where(C[:, 0] < 0, ref.orelha_topo - 0.016, ref.orelha_topo + 0.004)
            na_orelha = (np.abs(C[:, 0]) > 0.052) & (C[:, 2] < z_orelha) & (C[:, 1] < c[1] + 0.02) &                         (C[:, 1] > c[1] - 0.050)
            return ~(na_testa | na_orelha)
        cfg = dict(linha=linha, dmin=0.0054, fluxo=fluxo, comp=comp, volume=vol, ponta=ponta, largura=0.0125,
                   achata=0.45, passos=18, ruido=0.07, onda=(0.0022, 0.09), cor=(0.12, 0.075, 0.05), corte=corte)
        objs.append(CA.calota(nome + '_calota', o, lambda X: CA.ss(ref.linha(X, linha), ref.linha(X, linha) + 0.006, X[:, 2]),
                              lambda X: 0.006 + 0.008 * topo(X), (0.07, 0.045, 0.032), mats['cabelo']))
        objs.append(CA.mechas_lisas(nome + '_cabelo', sup, ref, rng, cfg, mats['cabelo']))
        pint = dict(pele=(0.84, 0.60, 0.47), rosado=(0.85, 0.53, 0.44), labio=(0.76, 0.46, 0.43), sobr_cor=(0.06, 0.04, 0.03),
                    sobr_borda=0.0045, sobr_forca=1.45, barba_cor=(0.38, 0.27, 0.22), barba_pintada={'rosto': 0.18, 'bigode': 0.14, 'queixo': 0.18},
                    linha=linha, cabelo_cor=(0.11, 0.07, 0.048))
        CA.pintar(o, ref, L, pint)
        CA.pintar_olhos(olhos, (0.20, 0.11, 0.06))
    else:
        # Matheus: ondulado, grosso; em cima comprido e LEVANTADO a partir da testa (topete bagunçado, testa livre),
        # laterais e nuca curtas e rentes; bigode + cavanhaque; óculos
        linha = nos_linha(ref, L, 0.012, 0.006, -0.018, 0.004, ref.orelha_base + 0.012, 1.500)
        Wm = np.array([0.006, c[1] + 0.045, ref.topo - 0.004])

        def fluxo_m(q, n, s_, raiz):
            d = q - Wm; d = d - n * np.dot(d, n)
            d = d / max(np.linalg.norm(d), 1e-9)
            f = float(CA.ss(c[1] + 0.0, c[1] - 0.06, raiz[1])) * float(CA.ss(ref.orelha_topo + 0.01, ref.orelha_topo + 0.04, raiz[2]))
            cai = np.array([0, 0.3, -1.0]) * float(CA.ss(ref.topo - 0.03, ref.orelha_topo, q[2]))
            # raízes da frente andam para trás (o volume as levanta): topete
            return d * (1 - f) + np.array([0.15 * np.sign(raiz[0] + 1e-6), 1.0, 0.3]) * f + cai

        # 'alto' só no meio do topo: nas têmporas e laterais o cabelo é rente
        alto = lambda X: CA.ss(ref.orelha_topo + 0.03, ref.topo - 0.03, X[:, 2]) * CA.ss(0.066, 0.042, np.abs(X[:, 0]))
        comp_m = lambda X: 0.010 + 0.048 * alto(X)
        vol_m = lambda X: 0.0015 + alto(X) * (0.015 + 0.020 * fr(X))
        cfg = dict(linha=linha, dmin=0.0055, fluxo=fluxo_m, comp=comp_m, volume=vol_m, largura=0.0105, achata=0.42,
                   passos=18, ruido=0.15, onda=(0.0042, 0.055), cor=(0.05, 0.038, 0.032), ponta=lambda q: 0.002)
        objs.append(CA.calota(nome + '_calota', o, lambda X: CA.ss(ref.linha(X, linha), ref.linha(X, linha) + 0.006, X[:, 2]),
                              lambda X: vol_m(X) * 0.4 + 0.0015, (0.04, 0.03, 0.025), mats['cabelo']))
        objs.append(CA.mechas_lisas(nome + '_cabelo', sup, ref, rng, cfg, mats['cabelo']))
        pint = dict(pele=(0.80, 0.56, 0.44), rosado=(0.82, 0.50, 0.42), labio=(0.68, 0.40, 0.37), sobr_cor=(0.05, 0.04, 0.03),
                    sobr_borda=0.0034, barba_cor=(0.12, 0.09, 0.075),
                    barba_pintada={'bigode': 0.85, 'cavanhaque': 0.85, 'cantos': 0.45, 'rosto': 0.24},
                    linha=linha, cabelo_cor=(0.05, 0.038, 0.032))
        CA.pintar(o, ref, L, pint)
        baixo = lambda X, N: np.tile([0, -0.25, -1.0], (len(X), 1))
        bigode = lambda X, N: CA.nrm(np.stack([X[:, 0] * 6, np.full(len(X), -0.35), np.full(len(X), -1.0)], 1))
        objs.append(CA.fios_barba(nome + '_barba', sup, ref, L, rng,
                                  [(lambda X: CA.regiao_barba(X, L, ref, 'bigode'), 0.0058, bigode, 0.0008),
                                   (lambda X: CA.regiao_barba(X, L, ref, 'cavanhaque'), 0.0062,
                                    lambda X, N: CA.nrm(np.tile([0, -0.6, -1.0], (len(X), 1)) - N * 0.4), 0.0008)],
                                  (0.05, 0.038, 0.032), mats['cabelo'], dmin=0.0015))
        objs.append(CA.oculos(nome + '_oculos', olhos, ref, L, mats['metal']))
        CA.pintar_olhos(olhos, (0.17, 0.10, 0.06))
    return objs


def materiais():
    pele = CA.mat_cor('pele', rug=0.5)
    b = pele.node_tree.nodes['Principled BSDF']
    b.inputs['Subsurface Weight'].default_value = 0.2
    b.inputs['Subsurface Radius'].default_value = (0.01, 0.004, 0.002)
    b.inputs['Subsurface Scale'].default_value = 0.25
    return dict(pele=pele, cabelo=CA.mat_cor('cabelo', rug=0.62, brilho=0.0),
                olho=CA.mat_cor('olho', rug=0.15, brilho=1.0),
                metal=CA.mat_liso('metal', (0.33, 0.33, 0.35), rug=0.25), prata=CA.mat_liso('prata', (0.8, 0.8, 0.82), rug=0.2))


def render_bustos():
    CB.cena_limpa()
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 900, 1100
    sc.view_settings.view_transform = 'AgX'
    tmp, tmp_olhos = CB.corpo_base('tmp_base')
    Hmp, H = AJ.base_marcos([tmp] + tmp_olhos)
    for o in [tmp] + tmp_olhos:
        bpy.data.objects.remove(o)
    luzes(sc)
    mats = materiais()
    for nome in ORDEM:
        if SO and nome != SO:
            continue
        rng = np.random.default_rng(11)
        o, olhos, L = rosto(nome, Hmp, H)
        o.data.materials.clear(); o.data.materials.append(mats['pele'])
        for e in olhos:
            e.data.materials.clear(); e.data.materials.append(mats['olho'])
        ex = extras(nome, o, olhos, L, mats, rng)
        vistas = [('frente', (0, -1.15, 1.60)), ('34', (0.68, -0.92, 1.63)), ('perfil', (1.15, -0.04, 1.60))]
        if 'topo' in ARGS:
            vistas.append(('cima', (0.0, -0.35, 2.55)))
        for vista, loc in vistas:
            cam = camera(sc, loc, (0, -0.045 if vista != 'perfil' else -0.04, 1.595))
            sc.render.filepath = os.path.join(OUT, f'busto_{nome}_{vista}.png')
            bpy.ops.render.render(write_still=True)
            bpy.data.objects.remove(cam)
        if 'salvar' in ARGS:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, f'busto_{nome}.blend'), copy=True)
        for x in [o] + olhos + ex:
            bpy.data.objects.remove(x)


# ------------------------------------------------------------------ estátuas de corpo inteiro
def cores_ponto(o):
    at = o.data.color_attributes.get('cor')
    C = np.empty(len(o.data.vertices) * 4); at.data.foreach_get('color_srgb', C)
    return C.reshape(-1, 4)


def por_cores_ponto(o, C):
    at = o.data.color_attributes.new('cor', 'BYTE_COLOR', 'POINT')
    at.data.foreach_set('color_srgb', np.asarray(C, float).ravel())


def mats_estatua(mats):
    L_ = CA.mat_liso
    m = dict(mats)
    m.update(negro=L_('E_Negro', (0.030, 0.030, 0.034), 0.55, 0), grafite=L_('E_Grafite', (0.06, 0.06, 0.065), 0.5, 0),
             cinza=L_('E_Cinza', (0.62, 0.62, 0.60), 0.6, 0), verde=L_('E_Verde', (0.07, 0.24, 0.12), 0.45, 0),
             branco=L_('E_Branco', (0.86, 0.86, 0.84), 0.6, 0), azul=L_('E_Azul', (0.36, 0.50, 0.66), 0.75, 0),
             couro=L_('E_Couro', (0.035, 0.032, 0.032), 0.28, 0), marrom=L_('E_Marrom', (0.28, 0.12, 0.05), 0.35, 0),
             ouro=L_('E_Ouro', (0.85, 0.62, 0.25), 0.25, 1), base=L_('E_Base', (0.80, 0.77, 0.71), 0.5, 0))
    return m


def aplicar_com_cabeca(G, o, rg, Pfit, olhos_fit, extras_=()):
    """G.aplicar, mas com a cabeça medida trocada logo depois do multires (antes da pose)."""
    G.ativo(o)
    for m in list(o.modifiers):
        if m.type == 'MULTIRES':
            m.levels = m.render_levels = G.NIVEL
            bpy.ops.object.modifier_apply(modifier=m.name)
    P = vco(o)
    w = AJ.ss(1.395, 1.445, P[:, 2])[:, None]
    setv(o, P + w * (Pfit - P))
    for e in G.corpo.OLHOS[o.name]:
        Q = vco(e)
        alvo = min(olhos_fit, key=lambda q: abs(q.mean(0)[0] - Q.mean(0)[0]))
        setv(e, alvo)
    # cabelo/barba/óculos presos na pele (Surface Deform ligado com a pose desligada): acompanham pescoço e cabeça
    arm = [m for m in o.modifiers if m.type == 'ARMATURE']
    for m in arm:
        m.show_viewport = False
    bpy.context.view_layer.update()
    for ob in extras_:
        G.ativo(ob)
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        sd = ob.modifiers.new('pele', 'SURFACE_DEFORM'); sd.target = o; sd.falloff = 4.0
        bpy.ops.object.surfacedeform_bind(modifier=sd.name)
    for m in arm:
        m.show_viewport = True
    bpy.context.view_layer.update()
    # resto igual ao G.aplicar (multires já aplicado: nível 0 lá não faz nada)
    A = G.aplicar(o, rg)
    bpy.context.view_layer.update()
    for ob in extras_:
        G.ativo(ob)
        bpy.ops.object.modifier_apply(modifier='pele')
    return A


def estatua(nome, Hmp, H, mats, x0):
    import guardioes as G
    rng = np.random.default_rng(11)
    of, olf, L = rosto(nome, Hmp, H)
    of.data.materials.clear(); of.data.materials.append(mats['pele'])
    ex = extras(nome, of, olf, L, mats, rng)
    Pfit, Cfit = vco(of), cores_ponto(of)
    olhos_fit = [vco(e) for e in olf]
    cores_olhos = [(vco(e).mean(0)[0], cores_ponto(e)) for e in olf]
    for x in [of] + olf:
        bpy.data.objects.remove(x)
    f = dict(G.PESSOAS[nome])
    fb = {k: f[k] for k in ('tronco_x', 'tronco_y', 'barriga', 'pernas') if k in f}
    o = G.corpo.carregar('male', 'G_' + nome)
    setv(o, G.esculpir(vco(o), fb))
    rg, M = G.R.criar(o)
    exG = G.posar(nome, rg, M['k'])
    A = aplicar_com_cabeca(G, o, rg, Pfit, olhos_fit, ex)
    lab, Rr, Mcab = A['lab'], A['rest'], A['Mcab']
    pecas, mk = G.vestir(nome, o, f, lab, Rr, M)
    if f.get('copo'):
        pc, ax = exG['copo']
        cp, aro = G.copo(nome, Vector(pc), Vector((0, 0, 1)))
        pecas.setdefault('negro', []).append(cp); pecas.setdefault('ouro', []).append(aro)
    # pele pintada (cabeça medida + corpo no tom da pessoa). ANTES de tirar as mãos: depois disso a malha não tem
    # mais os mesmos vértices da cabeça medida e a pintura do rosto (sobrancelhas, lábios, barba) se perderia
    olhos = G.corpo.OLHOS[o.name]
    if len(o.data.vertices) == len(Cfit):
        por_cores_ponto(o, Cfit)
    else:
        print('AVISO', nome, 'vértices', len(o.data.vertices), '!=', len(Cfit), ': pele sem pintura do rosto')
        por_cores_ponto(o, np.tile(Cfit[0], (len(o.data.vertices), 1)))
    if f['roupa'] == 'jaqueta':
        G.sem_maos(o, mk['maos'])
    o.data.materials.clear(); o.data.materials.append(mats['pele']); G.MG.suave(o)
    for e in olhos:
        c = min(cores_olhos, key=lambda t: abs(t[0] - vco(e).mean(0)[0]))[1]
        por_cores_ponto(e, c)
        e.data.materials.clear(); e.data.materials.append(mats['olho']); G.MG.suave(e)
    objs = [o] + olhos + ex
    for m, lst in pecas.items():
        lst = [G.MG.converter(x) for x in lst]
        objs.append(G.MG.juntar(lst, f'{nome}_{m}', mats[m]))
    objs = [G.MG.converter(x) for x in objs]
    zmin = min((j.matrix_world @ v.co).z for j in objs for v in j.data.vertices)
    for j in objs:
        j.location.z -= zmin
        j.location.x += x0
    return objs


def plinto(G, x, mats, texto):
    objs = []
    for (sx, sy, sz, z) in ((0.95, 0.95, 0.10, 0.05), (0.80, 0.80, 0.50, 0.35), (0.92, 0.92, 0.08, 0.64)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, z))
        b_ = bpy.context.object; b_.scale = (sx, sy, sz)
        bv = b_.modifiers.new('b', 'BEVEL'); bv.width = 0.012; bv.segments = 3
        objs.append(b_)
    pl = G.MG.juntar(objs, f'Plinto_{texto}', mats['base'])
    out = [pl]
    for corpo_txt, tam, z in ((texto, 0.075 if len(texto) < 10 else 0.058, 0.40), ('NOVO GUARDIÃO DE PLANÍCIA', 0.026, 0.30)):
        tc = bpy.data.curves.new('t', 'FONT'); tc.body = corpo_txt; tc.align_x = 'CENTER'; tc.align_y = 'CENTER'
        tc.size = tam; tc.extrude = 0.004 if tam > 0.03 else 0.002
        to = bpy.data.objects.new('Nome_' + corpo_txt[:8], tc); bpy.context.scene.collection.objects.link(to)
        to.rotation_euler = (np.pi / 2, 0, 0); to.location = (x, -0.402, z)
        to.data.materials.append(mats['ouro'])
        out.append(G.MG.converter(to))
    return out


ALT = 0.68


def montar_estatuas():
    import guardioes as G
    CB.cena_limpa()
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'AgX'
    tmp, tmp_olhos = CB.corpo_base('tmp_base')
    Hmp, H = AJ.base_marcos([tmp] + tmp_olhos)
    for o in [tmp] + tmp_olhos:
        bpy.data.objects.remove(o)
    mats = mats_estatua(materiais())
    nomes = [SO] if SO else ORDEM
    PLACA = {'Adrian': 'ADRIAN', 'Joao': 'JOÃO FRANCISCO', 'Matheus': 'MATHEUS'}
    for i, nome in enumerate(nomes):
        x0 = (i - (len(nomes) - 1) / 2) * 1.6
        col = bpy.data.collections.new('Guardiao_' + nome); sc.collection.children.link(col)
        objs = estatua(nome, Hmp, H, mats, x0)
        for j in objs:
            j.location.z += ALT
        for j in objs + plinto(G, x0, mats, PLACA[nome]):
            for c in list(j.users_collection):
                c.objects.unlink(j)
            col.objects.link(j)
        print('ESTATUA', nome)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, 'criadores_estatuas.blend'))
    # prévias: chão, luzes, câmeras
    bpy.ops.mesh.primitive_plane_add(size=30); chao = bpy.context.object
    chao.data.materials.append(CA.mat_liso('chao', (0.25, 0.24, 0.23), 0.8, 0))
    luzes(sc)
    sun = bpy.data.objects.new('sol', bpy.data.lights.new('sol', 'SUN')); sc.collection.objects.link(sun)
    sun.data.energy = 2.5; sun.rotation_euler = (0.9, 0.2, 0.5)
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    cam = camera(sc, (0, -6.2, 2.3), (0, 0, 1.45), lente=50)
    sc.render.filepath = os.path.join(OUT, 'estatuas_grupo.png'); bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    sc.render.resolution_x, sc.render.resolution_y = 800, 1100
    for i, nome in enumerate(nomes):
        x0 = (i - (len(nomes) - 1) / 2) * 1.6
        cam = camera(sc, (x0 + 1.0, -3.0, 1.7), (x0, 0, 1.45), lente=50)
        sc.render.filepath = os.path.join(OUT, f'estatua_{nome}_corpo.png'); bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam)
        cam = camera(sc, (x0 + 0.25, -1.05, 2.33), (x0, -0.04, 2.25), lente=85)
        sc.render.filepath = os.path.join(OUT, f'estatua_{nome}_rosto.png'); bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam)


if __name__ == '__main__':
    if 'estatuas' in ARGS:
        montar_estatuas()
    if 'rostos' in ARGS:
        render_rostos()
    if 'bustos' in ARGS:
        render_bustos()
    print('FIM')
