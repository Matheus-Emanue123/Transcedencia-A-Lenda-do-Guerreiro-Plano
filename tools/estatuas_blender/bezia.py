"""Deus 04 - Bézia, deusa da Curva. 3,1 m.

Giro de dança na ponta dos pés: o tronco torce para um lado e a cabeça para o outro; a mão direita gira a
Adaga Dupla acima da cabeça e a esquerda varre para trás, soltando uma fita em S que desce até o chão. Rosto
sério. Capuz da túnica com mozeta e liripipe (a cauda longa do capuz) voando, cachos em espiral, argolas,
broche em espiral, saia em dois níveis torcida pelo giro com frisos de onda em ouro, faixa de mármore violeta
na cintura com as pontas voando, pulseiras, auréola de ouro desenhada como uma curva de Bézier (o círculo e
os quatro pontos de controle ligados pelas alças). Olhos de ametista."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Euler
import rig as R, roupa as RP, materiais as MT, montagem as MG, base as B

ESCALA = 1.72


def materiais(ruina=False):
    s = '_R' if ruina else ''
    m = dict(marmore=MT.marmore('Bezia_Marmore' + s, tom='#f3efe8', ruina=ruina),
             saia2=MT.marmore('Bezia_Saia' + s, tom='#e2d9ee', veio=0.6, ruina=ruina),
             violeta=MT.marmore('Bezia_Violeta' + s, tom='#7a5fa0', veio=0.7, ruina=ruina),
             ouro=MT.bronze('Bezia_Ouro' + s, ruina=ruina, tom='#d4a53c'),
             lamina=MT.bronze('Bezia_Lamina' + s, ruina=ruina, tom='#c4c8d0'),
             prata=MT.bronze('Bezia_Prata' + s, ruina=ruina, tom='#c4c8d0'),
             gemas=MT.gema('Bezia_Ametista' + s, '#be78ff', forca=1.3 if not ruina else 0.4))
    for g in ('fita0', 'fita1', 'fita2', 'pontas'):
        m[g] = m['violeta']
    return m


def posar(rg, k):
    # tronco torce para a esquerda dela, a cabeça vira para a direita (para a adaga)
    R.girar(rg, 'pelve', (0, 0, 1), 8); R.girar(rg, 'coluna', (0, 0, 1), 12); R.girar(rg, 'peito', (0, 0, 1), 12)
    R.girar(rg, 'coluna', (0, 1, 0), -4)
    R.girar(rg, 'pescoco', (0, 0, 1), -20); R.girar(rg, 'cabeca', (0, 0, 1), -18)
    R.girar(rg, 'cabeca', (1, 0, 0), -6); R.girar(rg, 'cabeca', (0, 1, 0), 6)
    # direita: acima da cabeça, girando a adaga
    R.mirar(rg, 'braco.R', (-0.34, 0.04, 0.94))
    R.mirar(rg, 'antebraco.R', (0.30, 0.02, 0.95))
    R.mirar(rg, 'mao.R', (0.45, -0.04, 0.89))
    pr, ar = B.segurar(rg, k, 'R', (0.95, -0.22, 0.20))
    # esquerda: varre para trás e para baixo, mão aberta soltando a fita
    R.mirar(rg, 'braco.L', (0.62, 0.42, -0.66))
    R.mirar(rg, 'antebraco.L', (0.56, 0.58, -0.59))
    R.mirar(rg, 'mao.L', (0.52, 0.64, -0.56))
    R.fechar_mao(rg, 'L', 22, polegar=12, polegar_eixo=270)
    ml = R.centro_mao(rg, 'L')
    # na ponta dos pés: a direita sustenta, a esquerda adiante e dobrada
    R.mirar(rg, 'coxa.R', (-0.03, 0.0, -1.0)); R.mirar(rg, 'canela.R', (-0.02, 0.04, -1.0))
    R.mirar(rg, 'pe.R', (0.0, -0.32, -0.95))
    R.mirar(rg, 'coxa.L', (0.13, -0.16, -0.98)); R.mirar(rg, 'canela.L', (0.06, 0.10, -0.99))
    R.mirar(rg, 'pe.L', (0.02, -0.28, -0.96))
    return dict(p_adaga=pr, e_adaga=ar, p_maoL=ml, frente_cab=B.frente_osso(rg))


def catmull(P, n=24):
    """Spline de Catmull-Rom pelos pontos de controle (passa por todos)."""
    P = [np.asarray(p, float) for p in P]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.array(out)


def fita(nome, C, larg, esp, ref=(0, 0, 1), giro=0.0, fase=0.0, larg_fn=None):
    """Fita plana ao longo do caminho C; a largura gira em volta da tangente (giro voltas no total)."""
    C = np.asarray(C, float)
    n = len(C)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.asarray(ref, float)
    V, F = [], []
    for i in range(n):
        s = i / (n - 1)
        lado = np.cross(T[i], ref)
        if np.linalg.norm(lado) < 1e-6:
            lado = np.cross(T[i], [1.0, 0, 0])
        lado /= np.linalg.norm(lado)
        a = fase + 2 * math.pi * giro * s
        nn = np.cross(T[i], lado)
        lado = lado * math.cos(a) + nn * math.sin(a)
        w = larg * (larg_fn(s) if larg_fn else 1.0)
        V += [C[i] - lado * w / 2, C[i] + lado * w / 2]
    for i in range(n - 1):
        F.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    o = MG.obj(nome, V, F)
    MG.mods(o, sub=1, espessura=esp)
    return o


def onda(nome, alvos, centro, z0, amp, folga, raio, n_ondas=14, passos=420):
    """Friso de onda (senoide) em volta da saia, assentado na superfície por raios vindos de fora."""
    pts = []
    cx, cy = centro
    for i in range(passos + 1):
        a = 2 * math.pi * i / passos
        z = z0 + amp * math.sin(n_ondas * a)
        d = Vector((math.cos(a), math.sin(a), 0))
        h = MG.ponto_na(alvos, Vector((cx, cy, z)) + d * 1.6, -d)
        if h:
            pts.append(np.array(h[0]) + np.array(d) * folga)
    return MG.tubo(nome, pts, [raio] * len(pts), ns=8)


def torcer(o, centro, z_ini, ang, abre=0.10, ondula=0.0, k=1.0):
    """Gira a saia em volta do eixo do corpo, mais quanto mais baixo (o pano arrastado pelo giro)."""
    cx, cy = centro
    for v in o.data.vertices:
        z = v.co.z
        if z >= z_ini:
            continue
        t = (z_ini - z) / z_ini
        a = ang * t ** 1.3
        x, y = v.co.x - cx, v.co.y - cy
        c, s = math.cos(a), math.sin(a)
        f = 1.0 + abre * t * t
        x, y = (c * x - s * y) * f, (s * x + c * y) * f
        th = math.atan2(y, x)
        v.co.x, v.co.y = cx + x, cy + y
        v.co.z = z + ondula * k * math.sin(5 * th + 0.7) * t ** 4
    o.data.update()


def construir(nivel=2, quadros=50, log=print):
    mt = materiais()
    c = B.vestir('Bezia', 'female', posar, nivel, quadros, tun_kw=dict(flare=0.40, sai=0.028),
                 manga_r=(0.054, 0.066, 0.080), manga_ate='cotovelo', capuz_kw=dict(hem_r=0.28, dobras=8), log=log)
    o, k, J, tun, cz = c['o'], c['k'], c['J'], c['tun'], c['cz']
    ctr, up, fr, lat = c['ctr'], c['up'], c['fr'], c['lat']
    ex = c['extra']
    import bmesh
    eixo = (float(J['pelve'][1][0]), float(J['pelve'][1][1]))
    zf = min(v.co.z for v in o.data.vertices)               # pontas dos pés
    # ---- saia torcida pelo giro e segundo nível por cima, até o meio da coxa
    torcer(tun, eixo, 0.98 * k, 0.55, abre=0.12, ondula=0.022, k=k)
    RP.chao(tun, zf + 0.03 * k)
    s2 = tun.copy(); s2.data = tun.data.copy(); bpy.context.scene.collection.objects.link(s2)
    s2.name = 'Bezia_Saia2'
    zc2 = 0.60 * k
    bm = bmesh.new(); bm.from_mesh(s2.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if min(v.co.z for v in f.verts) < zc2 or
                                 max(v.co.z for v in f.verts) > 1.02 * k], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for v in bm.verts:
        r = Vector((v.co.x - eixo[0], v.co.y - eixo[1], 0))
        if r.length > 1e-6:
            t = max(0.0, (1.02 * k - v.co.z) / (1.02 * k - zc2))
            v.co += r.normalized() * (0.012 + 0.030 * t * t) * k
    bm.to_mesh(s2.data); bm.free()
    B.acabar_roupa(c, 0.012)
    RP.acabamento(s2, 0.012 * k, nivel=1)
    bt, bs, bc, bo = MG.bvh(tun), MG.bvh(s2), MG.bvh(cz), MG.bvh(o)
    ouro, marm, viol = [], [], []
    # ---- frisos de onda em ouro nas duas barras
    ouro.append(onda('Bezia_Onda', [bs], eixo, zc2 + 0.035 * k, 0.012 * k, 0.004 * k, 0.0045 * k))
    ouro.append(onda('Bezia_Onda', [bt], eixo, zf + 0.10 * k, 0.016 * k, 0.004 * k, 0.005 * k, n_ondas=18))
    # ---- faixa violeta na cintura, nó no quadril esquerdo e as duas pontas voando para trás
    fx = MG.cinto('Bezia_Faixa', [bs], (eixo[0], eixo[1], 0.99 * k), (0, 0, 1), 0.075 * k, 0.005 * k, 0.012 * k)
    MG.mods(fx, sub=1); viol.append(fx)
    hn = MG.ponto_na([bs], (1.0, eixo[1] - 0.02 * k, 0.98 * k), (-1, 0, 0))
    pontas, p_quebra = [], []
    if hn:
        no = Vector(hn[0]) + Vector((0.02 * k, 0, 0))
        viol.append(MG.esfera('Bezia_No', no, 0.040 * k, escala=(0.8, 1.0, 0.9)))
        for j, (dx, dy, dz, L) in enumerate(((0.20, 0.30, -0.22, 0.50), (0.30, 0.16, -0.10, 0.42))):
            a0 = np.array(no)
            cpts = [a0, a0 + np.array([dx * 0.4, dy * 0.3, -0.10]) * k,
                    a0 + np.array([dx * 0.8, dy * 0.7, dz * 0.8 - 0.12]) * k,
                    a0 + np.array([dx * 1.1, dy * 1.2, dz - 0.10 + 0.05 * j]) * k]
            C = catmull(cpts, 20)
            pontas.append(fita('Bezia_Ponta', C, 0.060 * k, 0.008 * k, ref=(0, 0, 1), giro=0.30 + 0.1 * j, fase=1.2,
                               larg_fn=lambda s: 0.85 + 0.35 * s))
            p_quebra.append(C[int(len(C) * 0.55)])
    # ---- fita em S solta pela mão esquerda até o chão, em três trechos que se encontram
    m0 = np.asarray(ex['p_maoL'], float)
    cpts = [m0, m0 + np.array([0.10, 0.20, -0.10]) * k, m0 + np.array([0.02, 0.42, -0.40]) * k,
            m0 + np.array([0.24, 0.52, -0.70]) * k, np.array([m0[0] + 0.30 * k, m0[1] + 0.40 * k, zf + 0.10 * k]),
            np.array([m0[0] + 0.18 * k, m0[1] + 0.22 * k, zf + 0.006 * k]),
            np.array([m0[0] + 0.02 * k, m0[1] + 0.16 * k, zf + 0.006 * k])]
    C = catmull(cpts, 22)
    Cs = [C[: int(len(C) * 0.36) + 1], C[int(len(C) * 0.36): int(len(C) * 0.66) + 1], C[int(len(C) * 0.66):]]
    fitas = []
    n_tot = len(C)
    ini = 0
    for j, Cj in enumerate(Cs):
        s0, s1 = ini / (n_tot - 1), (ini + len(Cj) - 1) / (n_tot - 1)
        ini += len(Cj) - 1
        fitas.append(fita(f'Bezia_Fita{j}', Cj, 0.075 * k, 0.007 * k, ref=(0, 0, 1),
                          giro=0.9 * (s1 - s0), fase=0.9 * 2 * math.pi * s0))
    # ---- liripipe: a cauda do capuz voando para o lado do giro
    fh = Vector((fr[0], fr[1], 0)).normalized(); zv = Vector((0, 0, 1)); lh = zv.cross(fh)
    hl = MG.ponto_na([bc], Vector(ctr) - fh * 0.6 + zv * 0.05 * k, fh)
    if hl:
        l0 = np.array(hl[0]) + np.array(fh) * 0.01 * k
        lp = MG.bezier(l0, l0 - np.array(fh) * 0.14 * k,
                       l0 + np.array(-fh * 0.22 + lh * 0.10 - zv * 0.30) * k,
                       l0 + np.array(-fh * 0.14 + lh * 0.30 - zv * 0.62) * k, 50)
        marm.append(MG.tubo('Bezia_Liripipe', lp, lambda t: k * (0.040 - 0.030 * t), ns=16))
        marm.append(MG.esfera('Bezia_Borla', lp[-1], 0.016 * k, escala=(1, 1, 1.4)))
    # ---- cachos em espiral saindo do capuz e argolas
    for sx in (1, -1):
        for j in range(2):
            a = ctr + k * (lat * sx * (0.062 + 0.010 * j) - up * (0.045 + 0.012 * j) + fr * (0.040 - 0.015 * j))
            ax = -up
            e1 = np.cross(ax, fr); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
            pts = []
            for i in range(90):
                t = i / 89
                ang = 2 * math.pi * 4.5 * t * sx
                rr = (0.011 + 0.005 * t) * k
                pts.append(a + ax * (0.26 - 0.04 * j) * k * t + (e1 * math.cos(ang) + e2 * math.sin(ang)) * rr)
            marm.append(MG.tubo('Bezia_Cacho', pts, lambda t: k * (0.0065 - 0.002 * t), ns=10))
        ar_c = ctr + k * (lat * sx * 0.068 - up * 0.090 + fr * 0.005)
        ouro.append(MG.anel('Bezia_Argola', ar_c, Vector(lat), Vector(up), 0.016 * k, 0.0025 * k, n=40))
    # ---- broche em espiral na frente da mozeta
    hb = MG.ponto_na([bc], Vector(ctr) + Vector(fr) * 0.8 - zv * 0.20 * k, -Vector(fr))
    if hb:
        cb, nb = Vector(hb[0]), Vector(hb[1])
        u1 = nb.cross(zv).normalized(); u2 = nb.cross(u1)
        pts = [cb + nb * 0.010 * k + (u1 * math.cos(a) + u2 * math.sin(a)) * (0.004 + 0.030 * a / (5 * math.pi)) * k
               for a in np.linspace(0, 5 * math.pi, 120)]
        ouro.append(MG.tubo('Bezia_Broche', pts, [0.0035 * k] * 120, ns=8))
    # ---- pulseiras nos dois pulsos
    for lado in 'LR':
        el, wr = (np.asarray(J[f'{n}.{lado}'][0]) for n in ('antebraco', 'mao'))
        d = (wr - el) / np.linalg.norm(wr - el)
        fim = el + (wr - el) * 0.25
        marm.append(MG.anel('Bezia_Rolo', fim, Vector(d), Vector(fr), 0.066 * k, 0.016 * k, n=40))
        for j, f_ in enumerate((0.80, 0.88, 0.95)):
            ouro.append(MG.anel('Bezia_Pulseira', el + (wr - el) * f_, Vector(d), Vector(fr),
                                0.033 * k - j * 0.002 * k, 0.0045 * k, n=32))
    # ---- adaga dupla na mão direita, girando acima da cabeça
    ad = MG.arma('AdagaDupla', {'LaminaBezia2': mt['prata'], 'LaminaBezia': mt['lamina'], 'Enfaixado': mt['violeta'],
                                'FaixaBezia': mt['violeta']}, mt['ouro'])
    s_a = 0.28 * k
    ea = Vector(ex['e_adaga'])
    MG.transformar(ad, MG.matriz(Vector(ex['p_adaga']), ea, (0, 0, 1), s_a))
    for x in ad:
        x.data.transform(x.matrix_world); x.matrix_world = Matrix.Identity(4)
    ad_l = [x for x in ad if x.active_material == mt['lamina']]
    ad_p = [x for x in ad if x.active_material == mt['prata']]
    ad_v = [x for x in ad if x.active_material == mt['violeta']]
    ad_o = [x for x in ad if x.active_material == mt['ouro']]
    # ---- auréola: o círculo de Bézier com os quatro pontos de controle e as alças
    fa = Vector((0, -1, 0))
    au_c = Vector(ctr) + zv * 0.06 * k - fa * 0.26 * k
    r_c = 0.24 * k
    ouro.append(MG.anel('Bezia_Aureola', au_c, -fa, zv, r_c, 0.009 * k))
    la = zv.cross(fa).normalized()
    cantos = []
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        cantos.append(au_c + (zv * math.cos(a) + la * math.sin(a)) * r_c * math.sqrt(2) - fa * 0.004 * k)
    for i in range(4):
        p, q = cantos[i], cantos[(i + 1) % 4]
        ouro.append(MG.tubo('Bezia_Alca', [p, q], [0.0045 * k] * 2, ns=8))
        bpy.ops.mesh.primitive_cube_add(size=0.040 * k, location=p)
        qd = bpy.context.object; qd.name = 'Bezia_Controle'
        qd.rotation_euler = (-fa).to_track_quat('Z', 'Y').to_euler(); qd.scale = (1, 1, 0.30)
        MG.mods(qd, bevel=0.003 * k); ouro.append(qd)
    hc = Vector(ctr) - fa * 0.08 * k
    ouro.append(MG.tubo('Bezia_Haste', [hc, au_c], [0.010 * k] * 2, ns=10))
    olhos, irs = B.iris(c)
    # pontos da barra para as lascas da ruína
    hem = []
    for a in np.linspace(0, 2 * math.pi, 9)[:-1]:
        d = Vector((math.cos(a), math.sin(a), 0))
        h = MG.ponto_na([bt], Vector((eixo[0], eixo[1], zf + 0.05 * k)) + d * 1.6, -d)
        if h:
            hem.append(np.array(h[0]))
    grupos = dict(marmore=[o, cz, tun] + c['mangas'] + marm + olhos + ([c['borda_m']] if c['borda_m'] else []),
                  saia2=[s2], violeta=viol + ad_v, ouro=ouro + ad_o, lamina=ad_l, prata=ad_p, gemas=irs,
                  fita0=[fitas[0]], fita1=[fitas[1]], fita2=[fitas[2]], pontas=pontas)
    pl = Vector(ex['p_adaga'])
    zl = [(Vector(v.co) - pl).dot(ea) for x in ad_l for v in x.data.vertices]
    extra = dict(p_adaga=np.array(pl), e_adaga=np.array(ea), lam=(min(zl), max(zl)), p_maoL=m0,
                 p_fita1=np.array(Cs[1][len(Cs[1]) // 2]), p_fita2=np.array(Cs[2][0]))
    for j, q in enumerate(p_quebra):
        extra[f'p_ponta{j}'] = np.array(q)
    if hem:
        extra['p_hem'] = np.array(hem)
    return B.fechar(c, grupos, mt, extra)


def transformacao(pos):
    return Matrix.Translation(pos + Vector((0, 0, 0.6))) @ Matrix.Rotation(math.radians(-10), 4, 'Z') @ Matrix.Scale(ESCALA, 4)


def ruinas(pecas, P, T, col, log=print):
    """1 braço esquerdo perdido no ombro, caído com o começo da fita; 2 fita em três pedaços, o toco preso ao
    plinto; 3 lâmina de cima da adaga quebrada, sobre o plinto; 4 pontas da faixa partidas; 5 rachadura no
    pescoço e na mozeta; 6 barra da saia lascada; 7 rachadura do quadril à barra."""
    import ruina as RU, origo
    k = P['k']; S = ESCALA * k
    W = lambda p: T @ Vector(tuple(float(x) for x in p))
    R3w = T.to_3x3().normalized()
    dW = lambda v: (R3w @ Vector(v)).normalized()
    base = T @ Vector((0, 0, 0))
    mt = materiais(True)
    fra = RU.fratura_mat('Fratura_Bezia', '#f5f2ec')
    fra_v = RU.fratura_mat('Fratura_Violeta', '#b8a6d0')
    fra_b = RU.fratura_mat('Fratura_Bronze', bronze=True)
    R3 = lambda z, x: MG.matriz((0, 0, 0), z, x, 1.0).to_3x3()
    J = P['J']
    todos = lambda *gs: [o for g in gs for o in pecas.get(g, [])]
    vivos = lambda: [RU.vivos(pecas[g]) for g in pecas]
    # 1 - braço esquerdo perdido no ombro
    sh = Vector(J['braco.L'][0]); mo = Vector(P['p_maoL']); k = float(k); S = float(S)
    mo2 = mo + Vector((0, 0, -0.12 * k))                  # a malha do braço pende abaixo dos ossos
    d = (mo2 - sh); L = d.length; d.normalize()
    cut = RU.cortador('c_braco', W(sh + d * (L * 0.5 + 0.03 * k)), (0.10 * S, 0.10 * S, (L * 0.5 + 0.06 * k) * ESCALA),
                      rot=R3w @ R3(d, Vector((0, 0, 1))), rug=0.010 * S, freq=16 / S, semente=4, mat=fra)
    braco = RU.separar_lista(todos('marmore', 'ouro'), cut, 'Bezia_BracoCaido', auto=True); RU.apagar(cut)
    vivos()
    # a mão (caída um pouco abaixo do osso) sai junto
    cut = RU.cortador('c_mao', W(mo + Vector((0, 0, -0.09 * k))), (0.11 * S, 0.11 * S, 0.13 * S), rug=0.01 * S,
                      freq=16 / S, semente=5, mat=fra, forma='ELIPSE')
    mao = RU.separar_lista(todos('marmore', 'ouro'), cut, 'Bezia_MaoCaida', auto=True); RU.apagar(cut)
    vivos()
    braco = MG.juntar([braco, mao], 'Bezia_BracoCaido') if (braco or mao) else None
    f0 = pecas.pop('fita0', [])
    if braco or f0:
        braco = MG.juntar([braco] + f0, 'Bezia_BracoCaido')
        RU.apoiar(braco, (base.x + 1.30, base.y + 0.55), 0.0, Euler((math.radians(88), 0.3, -0.6)))
    # 2 - fita: o trecho do meio no chão, o de baixo fica preso ao plinto com a ponta partida
    f1 = pecas.pop('fita1', [])
    if f1:
        f1 = MG.juntar(f1, 'Bezia_FitaCaida')
        RU.apoiar(f1, (base.x - 1.20, base.y - 0.75), 0.0, Euler((0, 0, 0.8)))
    p2 = Vector(P['p_fita2'])
    cut = RU.cortador('c_fita', W(p2), (0.06 * S, 0.06 * S, 0.06 * S), rug=0.015 * S, freq=20 / S, semente=8,
                      mat=fra_v, forma='ELIPSE')
    RU.remover_lista(pecas.get('fita2', []), cut); RU.apagar(cut)
    vivos()
    # 3 - lâmina de cima da adaga quebrada junto da guarda, caída sobre o plinto
    pa, ea = Vector(P['p_adaga']), Vector(P['e_adaga']).normalized()
    z0, z1 = (float(x) for x in P['lam'])
    c0 = pa + ea * (z0 + (z1 - z0) * 0.5 + 0.03 * k)
    cut = RU.cortador('c_lamina', W(c0), (0.10 * S, 0.10 * S, ((z1 - z0) * 0.5 + 0.06 * k) * ESCALA),
                      rot=R3w @ R3(ea, Vector((0, 0, 1))), rug=0.004 * S, freq=40 / S, semente=11, mat=fra_b)
    lam = RU.separar_lista(todos('lamina'), cut, 'Bezia_LaminaCaida'); RU.apagar(cut)
    vivos()
    if lam:
        RU.apoiar(lam, (base.x + 0.45, base.y - 0.55), base.z, Euler((math.radians(90), 0, 0.4)))
    # 4 - pontas da faixa partidas; os pedaços sobre o plinto
    pedacos = []
    for j in range(2):
        q = P.get(f'p_ponta{j}')
        if q is None:
            continue
        cut = RU.cortador(f'c_ponta{j}', W(np.asarray(q) + np.array([0.10, 0.12, -0.08]) * k),
                          (0.16 * S, 0.16 * S, 0.16 * S), rug=0.02 * S, freq=12 / S, semente=12 + j, mat=fra_v,
                          forma='ELIPSE')
        pd = RU.separar_lista(pecas.get('pontas', []), cut, f'Bezia_PontaCaida{j}'); RU.apagar(cut)
        vivos()
        if pd:
            RU.apoiar(pd, (base.x - 0.55 + 0.4 * j, base.y + 0.55), base.z, Euler((0, 0, 1.0 + j)))
            pedacos.append(pd)
    # 5 - rachadura no pescoço e na mozeta
    ctr, fr0, up0 = Vector(P['ctr']), Vector(P['frente']), Vector(P['up'])
    lt = up0.cross(fr0)
    cam = [W(ctr + k * (lt * 0.03 - up0 * 0.10)), W(ctr + k * (-lt * 0.01 - up0 * 0.16)),
           W(ctr + k * (lt * 0.03 - up0 * 0.22)), W(ctr + k * (-lt * 0.05 - up0 * 0.30))]
    rc = RU.rachadura('c_pescoco', todos('marmore'), cam, profundidade=0.035 * S, largura=0.012 * S, semente=13,
                      mat=fra, zigue=0.6, direcao=dW(-fr0))
    RU.remover_lista(pecas.get('marmore', []), rc); RU.apagar(rc)
    # 7 - rachadura do quadril à barra
    cam = [W((-0.10 * k, -0.6, 0.92 * k)), W((-0.06 * k, -0.6, 0.70 * k)), W((-0.12 * k, -0.6, 0.48 * k)),
           W((-0.07 * k, -0.6, 0.26 * k)), W((-0.13 * k, -0.6, 0.05 * k))]
    rc = RU.rachadura('c_quadril', todos('marmore', 'saia2', 'violeta'), cam, profundidade=0.06 * S,
                      largura=0.020 * S, semente=14, mat=fra, zigue=0.8, direcao=dW((0, 1, 0)))
    for g in ('marmore', 'saia2', 'violeta'):
        RU.remover_lista(pecas.get(g, []), rc)
    RU.apagar(rc)
    # 6 - barra da saia lascada
    if 'p_hem' in P:
        RU.lascas(pecas.get('marmore', []), [W(h) for h in P['p_hem']], 0.035 * S, semente=15, mat=fra)
    vivos()
    out = origo.terminar('Bezia', {g: l for g, l in pecas.items() if l}, mt, [braco, f1, lam] + pedacos, col, base,
                         k, S, fra, P, W)
    return out
