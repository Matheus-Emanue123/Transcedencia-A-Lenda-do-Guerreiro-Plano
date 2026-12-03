"""Deus 03 - Croma, deusa da Cor. 3,0 m.

Contraposto, as duas mãos trabalhando: a direita ergue o prisma acima da cabeça, contra a luz; a esquerda
arrasta o pincel na diagonal até tocar o chão. Rosto sério e concentrado. Capuz da túnica com mozeta, véu longo
pelas costas terminando em gotas, trança sobre o ombro presa por fita, colar de contas nas seis cores, túnica
listrada com restos de policromia, avental de ateliê manchado, cinto de couro com bolsa de pincéis, mangas
arregaçadas com pulseiras de bronze, auréola de bronze com seis arcos de pedras e o leque de vidro (o espectro).
Olhos de turmalina rosa."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Euler
import rig as R, roupa as RP, materiais as MT, montagem as MG, base as B

ESCALA = 1.78
CORES = ['#d9534f', '#f0a830', '#f2d64b', '#5cb85c', '#3f7fc4', '#8e5fb5']


def materiais(ruina=False):
    s = '_R' if ruina else ''
    m = dict(marmore=MT.marmore('Croma_Marmore' + s, tom='#f2eee6', ruina=ruina),
             listras=MT.listrado('Croma_Listras' + s, CORES, largura=0.075, ruina=ruina, forca=0.38),
             avental=MT.manchado('Croma_Avental' + s, CORES, ruina=ruina),
             couro=MT.marmore('Croma_Couro' + s, tom='#a88a6a', veio=0.5, ruina=ruina),
             bronze=MT.bronze('Croma_Bronze' + s, ruina=ruina, tom='#c8922f'),
             vidro=MT.vidro('Croma_Cristal' + s, tom='#d6ecff', ruina=ruina),
             gemas=MT.gema('Croma_Turmalina' + s, '#ff78be', forca=1.3 if not ruina else 0.4))
    for i, c in enumerate(CORES):
        m[f'pedra{i}'] = MT.gema(f'Croma_Pedra{i}' + s, c, forca=0.6 if not ruina else 0.1)
        m[f'leque{i}'] = MT.vidro_cor(f'Croma_Leque{i}' + s, c, ruina)
    return m


def posar(rg, k):
    R.girar(rg, 'pelve', (0, 1, 0), 5)
    R.girar(rg, 'coluna', (0, 1, 0), -7); R.girar(rg, 'peito', (0, 0, 1), -10)
    # direita: ergue o prisma acima da cabeça
    R.mirar(rg, 'braco.R', (-0.32, -0.06, 0.94))
    R.mirar(rg, 'antebraco.R', (-0.04, -0.16, 0.99))
    R.mirar(rg, 'mao.R', (0.04, -0.22, 0.97))
    R.rolar(rg, 'mao.R', lambda: R.palma(rg, 'R'), (0.3, -0.9, 0.2))
    R.fechar_mao(rg, 'R', 34, polegar=28, polegar_eixo=270)
    mr, dr = R.centro_mao(rg, 'R'), None
    R._upd()
    pb = rg.pose.bones['mao.R']
    dr = np.array((pb.tail - pb.head).normalized())
    # cabeça erguida para o prisma
    R.girar(rg, 'cabeca', (1, 0, 0), -9); R.girar(rg, 'cabeca', (0, 0, 1), -14)
    # esquerda: arrasta o pincel até o chão, na diagonal
    R.mirar(rg, 'braco.L', (0.30, -0.18, -0.94))
    R.mirar(rg, 'antebraco.L', (0.32, -0.58, -0.75))
    R.mirar(rg, 'mao.L', (0.30, -0.62, -0.72))
    pl, al = B.segurar(rg, k, 'L', (0.28, -0.40, -0.87))
    # peso na perna de trás (direita); a esquerda à frente, solta
    R.mirar(rg, 'coxa.R', (-0.08, 0.07, -0.99)); R.mirar(rg, 'canela.R', (-0.05, 0.05, -0.99))
    R.mirar(rg, 'coxa.L', (0.12, -0.14, -0.98)); R.mirar(rg, 'canela.L', (0.07, 0.0, -1.0))
    return dict(p_maoR=mr, d_maoR=dr, p_pincel=pl, e_pincel=al, frente_cab=B.frente_osso(rg))


def construir(nivel=2, quadros=50, log=print):
    mt = materiais()
    c = B.vestir('Croma', 'female', posar, nivel, quadros, tun_kw=dict(flare=0.30, sai=0.028),
                 manga_r=(0.056, 0.070, 0.080), manga_ate='cotovelo', capuz_kw=dict(hem_r=0.29, dobras=8), log=log)
    o, k, J, tun, cz = c['o'], c['k'], c['J'], c['tun'], c['cz']
    ctr, up, fr, lat = c['ctr'], c['up'], c['fr'], c['lat']
    ex = c['extra']
    B.acabar_roupa(c, 0.012)
    bt, bc, bo = MG.bvh(tun), MG.bvh(cz), MG.bvh(o)
    marm, bronze, couro = [], [], []
    pedras = {i: [] for i in range(6)}
    # ---- mangas arregaçadas (rolo no fim) e pulseiras de bronze
    for lado in 'LR':
        sh, el, wr = (np.asarray(J[f'{n}.{lado}'][0]) for n in ('braco', 'antebraco', 'mao'))
        fim = el + (wr - el) * 0.25
        d = (wr - el) / np.linalg.norm(wr - el)
        marm.append(MG.anel('Croma_Rolo', fim, Vector(d), Vector(fr), 0.068 * k, 0.018 * k, n=40))
        for j, f_ in enumerate((0.78, 0.86)):
            p = el + (wr - el) * f_
            bronze.append(MG.anel('Croma_Pulseira', p, Vector(d), Vector(fr), 0.034 * k - j * 0.002 * k, 0.005 * k, n=32))
    # ---- véu longo pelas costas, terminando em gotas
    veu = RP.capa_modelada([bc, bt, bo], k, z_topo=1.62 * k, z_base=0.30 * k, larg_topo=0.22 * k, larg_base=0.46 * k,
                           nome='Croma_Veu', folga=0.012 * k, dobras=6, recuo=0.03)
    RP.acabamento(veu, 0.012 * k, nivel=1)
    gotas = []
    for u in np.linspace(-0.42, 0.42, 7):
        x = u * 0.46 * k
        h = MG.ponto_na([MG.bvh(veu)], (x, 2.0, 0.33 * k), (0, -1, 0))
        if h:
            g0 = Vector(h[0]) + Vector((0, 0, -0.04 * k))
            gotas.append(MG.esfera('Croma_Gota', g0, 0.022 * k, escala=(1, 1, 1.6)))
            gotas.append(MG.tubo('Croma_GotaFio', [g0 + Vector((0, 0, 0.05 * k)), g0], [0.009 * k, 0.014 * k], ns=10))
    # ---- trança sobre o ombro esquerdo, presa por uma fita
    t0 = ctr + k * (lat * 0.075 + up * -0.06 + fr * 0.02)
    t1 = np.array([0.11 * k, -0.15 * k, 1.36 * k]); t2 = np.array([0.10 * k, -0.17 * k, 1.12 * k])
    h1 = MG.ponto_na([bc, bt], (t1[0], -1.0, t1[2]), (0, 1, 0))
    if h1:
        t1 = np.array(h1[0]) + np.array([0, -0.025 * k, 0])
    h2 = MG.ponto_na([bt], (t2[0], -1.0, t2[2]), (0, 1, 0))
    if h2:
        t2 = np.array(h2[0]) + np.array([0, -0.022 * k, 0])
    eixo_t = MG.bezier(t0, t0 + fr * 0.06 * k, t1 + np.array([0, -0.01, 0.08]) * k, t2, 60)
    T_, N_, B_ = MG._quadros(eixo_t)
    for j in range(3):
        fase = 2 * math.pi * j / 3
        pts = [eixo_t[i] + 0.011 * k * (math.cos(i * 0.55 + fase) * N_[i] + 0.6 * math.sin(i * 0.55 + fase) * B_[i])
               for i in range(len(eixo_t))]
        marm.append(MG.tubo('Croma_Tranca', pts, lambda t: k * (0.012 - 0.004 * t), ns=10))
    fita = MG.anel('Croma_Fita', eixo_t[-6], Vector(T_[-6]), Vector(fr), 0.018 * k, 0.007 * k, n=24)
    pedras[0].append(fita)
    marm.append(MG.tubo('Croma_PontaTranca', [eixo_t[-4], eixo_t[-1] + T_[-1] * 0.05 * k], [0.013 * k, 0.004 * k], ns=10))
    # ---- colar de contas nas seis cores, sobre a mozeta
    centro_col = ctr + up * -0.20 * k
    for i, a in enumerate(np.linspace(-1.9, 1.9, 19)):
        d = Vector(fr) * math.cos(a) + Vector(lat) * math.sin(a)
        d = (d - Vector(up) * 0.55).normalized()
        h = MG.ponto_na([bc], Vector(centro_col) + d * 0.6, -d)
        if h:
            pedras[i % 6].append(MG.esfera('Croma_Conta', Vector(h[0]) + Vector(h[1]) * 0.012 * k, 0.014 * k, seg=16))
    # ---- avental manchado e cinto de couro com bolsa de pincéis
    larg = lambda v: 1.0 - 0.10 * v
    av = MG.placa_grade('Croma_Avental', 0.32 * k, 0.52 * k, larg, (0, -0.1, 0.74 * k), (0, -1, 0), (0, 0, 1), [bt],
                        folga=0.006 * k)
    MG.mods(av, sub=1, espessura=0.010 * k)
    cin = MG.cinto('Croma_Cinto', [bt], (0, 0, 1.00 * k), (0, 0, 1), 0.035 * k, 0.004 * k, 0.010 * k)
    MG.mods(cin, sub=1); couro.append(cin)
    hb = MG.ponto_na([bt], (-1.0, -0.02 * k, 0.94 * k), (1, 0, 0))
    if hb:
        bp = Vector(hb[0]) + Vector((-0.035 * k, 0, 0))
        bpy.ops.mesh.primitive_cube_add(size=1, location=bp)
        bolsa = bpy.context.object; bolsa.name = 'Croma_Bolsa'; bolsa.scale = (0.06 * k, 0.12 * k, 0.14 * k)
        MG.mods(bolsa, bevel=0.01 * k, sub=1); couro.append(bolsa)
        for j in range(3):
            q = bp + Vector((0, (j - 1) * 0.03 * k, 0.06 * k))
            bronze.append(MG.tubo('Croma_PincelBolsa', [q, q + Vector((-0.01 * k, 0.005 * k * j, 0.12 * k))],
                                  [0.007 * k, 0.005 * k], ns=8))
    # ---- tinta pingando da barra
    for i, a in enumerate(np.linspace(0, 2 * math.pi, 9)[:-1]):
        d = Vector((math.cos(a), math.sin(a), 0))
        h = MG.ponto_na([bt], d * 1.0 + Vector((0, 0, 0.10 * k)), -d)
        if h:
            p = Vector(h[0]) + d * 0.006 * k
            pedras[i % 6].append(MG.tubo('Croma_Pingo', [p, p - Vector((0, 0, 0.06 * k + 0.01 * k * (i % 3)))],
                                         [0.008 * k, 0.005 * k], ns=8))
    # ---- prisma na mão direita, acima da cabeça
    pin = MG.arma('PincelPrisma', {'PrismaVidro': mt['vidro'], 'CerdasMagenta': mt['marmore'],
                                   'FiosCerda': mt['marmore']}, mt['bronze'])
    prisma = [x for x in pin if x.active_material == mt['vidro']]
    pin = [x for x in pin if x not in prisma]
    pc_ = sum((v.co for x in prisma for v in x.data.vertices), Vector()) / sum(len(x.data.vertices) for x in prisma)
    alvo = Vector(ex['p_maoR']) + Vector(ex['d_maoR']) * 0.10 * k
    for x in prisma:
        x.data.transform(Matrix.Translation(-pc_))
        x.data.transform(Matrix.Rotation(math.radians(20), 4, 'Y') @ Matrix.Scale(0.42 * k, 4))
        x.data.transform(Matrix.Translation(alvo))
    # ---- pincel: do punho esquerdo até tocar o chão, na diagonal
    pl = Vector(ex['p_pincel'])
    chao = Vector((pl.x + 0.12 * k, pl.y - 0.14 * k, 0.0))
    e = (pl - chao).normalized()
    zs = [v.co.z for x in pin for v in x.data.vertices]
    z0, z1 = min(zs), max(zs)
    s_p = ((pl - chao).length + 0.07 * k) / (z1 - z0)        # cerdas no chão, ponta do cabo logo acima do punho
    MG.transformar(pin, MG.matriz(chao - e * z0 * s_p, e, (1, 0, 0), s_p))
    pin_b = [x for x in pin if x.active_material == mt['bronze']]
    pin_m = [x for x in pin if x.active_material == mt['marmore']]
    # ---- auréola de bronze com seis arcos de pedras coloridas
    fh = Vector((fr[0], fr[1], 0)).normalized(); zv = Vector((0, 0, 1))
    au_c = Vector(ctr) + zv * 0.06 * k - fh * 0.27 * k
    bronze.append(MG.anel('Croma_Aureola', au_c, -fh, zv, 0.25 * k, 0.010 * k))
    circ = MG.circulo(au_c, -fh, zv, 0.25 * k, 36)
    for i, p in enumerate(circ):
        if i % 6 == 5:
            continue                                          # um respiro entre os arcos
        pedras[(i // 6) % 6].append(MG.esfera('Croma_PedraAura', Vector(p) - fh * 0.006 * k, 0.017 * k, seg=16))
    bronze.append(MG.tubo('Croma_Haste', [Vector(ctr) - fh * 0.08 * k, au_c], [0.010 * k] * 2, ns=10))
    # ---- leque de vidro colorido atrás da auréola: o espectro
    leque = {i: [] for i in range(6)}
    base_l = Vector(ctr + k * (up * -0.12 - fr * 0.30))
    for i in range(6):
        ang = math.radians(-55 + 22 * i)
        d = Vector(up) * math.cos(ang) + Vector(lat) * math.sin(ang)
        w0, w1, L = 0.018 * k, 0.085 * k, 0.62 * k
        side = Vector(fr).cross(d).normalized()
        V = []
        for zz in (0.003 * k, -0.003 * k):
            off = -Vector(fr) * (zz + i * 0.008 * k)
            V += [base_l + side * w0 + off, base_l + d * L + side * w1 + off,
                  base_l + d * (L + 0.03 * k) + off, base_l + d * L - side * w1 + off, base_l - side * w0 + off]
        F = [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [(j, (j + 1) % 5, 5 + (j + 1) % 5, 5 + j) for j in range(5)]
        lam = MG.obj('Croma_Leque', V, F)
        leque[i].append(lam)
    olhos, irs = B.iris(c)
    grupos = dict(marmore=[o, cz] + c['mangas'] + marm + gotas + olhos + pin_m + ([c['borda_m']] if c['borda_m'] else []),
                  listras=[tun], veu=[veu], avental=[av], couro=couro, bronze=bronze + pin_b, vidro=prisma, gemas=irs)
    for i in range(6):
        grupos[f'pedra{i}'] = pedras[i]
        grupos[f'leque{i}'] = leque[i]
    mt['veu'] = mt['marmore']
    return B.fechar(c, grupos, mt, dict(p_prisma=np.array(alvo), p_pincel=np.array(pl), p_chao=np.array(chao),
                                        e_pincel=np.array(e)))


def transformacao(pos):
    return Matrix.Translation(pos + Vector((0, 0, 0.6))) @ Matrix.Rotation(math.radians(12), 4, 'Z') @ Matrix.Scale(ESCALA, 4)


def ruinas(pecas, P, T, col, log=print):
    """1 braço erguido perdido no ombro, no chão ainda segurando o prisma; 2 cabo do pincel partido abaixo da mão,
    cerdas e virola ao lado do plinto; 3 leque de vidro estilhaçado, cacos no chão; 4 gotas do véu perdidas;
    5 a cor some (só nas cavidades); 6 rachadura em zigue-zague do peito à coxa."""
    import ruina as RU, origo
    k = P['k']; S = ESCALA * k
    W = lambda p: T @ Vector(tuple(float(x) for x in p))
    R3w = T.to_3x3().normalized()
    dW = lambda v: (R3w @ Vector(v)).normalized()
    base = T @ Vector((0, 0, 0))
    mt = materiais(True)
    fra = RU.fratura_mat('Fratura_Croma', '#f5f2ec')
    fra_b = RU.fratura_mat('Fratura_Bronze', bronze=True)
    R3 = lambda z, x: MG.matriz((0, 0, 0), z, x, 1.0).to_3x3()
    J = P['J']
    todos = lambda *gs: [o for g in gs for o in pecas.get(g, [])]
    # 1 - braço erguido perdido no ombro (com prisma, pulseiras e pedras que estiverem nele)
    sh = Vector(J['braco.R'][0]); pp = Vector(P['p_prisma'])
    d = (pp - sh); L = d.length; d.normalize()
    cut = RU.cortador('c_braco', W(sh + d * (L * 0.55 + 0.12 * k)), (0.12 * S, 0.12 * S, (L * 0.55 + 0.24 * k) * ESCALA),
                      rot=R3w @ R3(d, Vector((1, 0, 0))), rug=0.012 * S, freq=16 / S, semente=4, mat=fra, forma='ELIPSE')
    braco = RU.separar_lista(todos('marmore', 'bronze', 'vidro', 'listras'), cut, 'Croma_BracoCaido'); RU.apagar(cut)
    for g in pecas:
        RU.vivos(pecas[g])
    if braco:
        RU.apoiar(braco, (base.x + 1.25, base.y - 0.75), 0.0, Euler((math.radians(92), 0.2, 2.4)))
    # 2 - cabo do pincel partido abaixo da mão; cerdas e virola caem ao lado do plinto
    e = Vector(P['e_pincel']); pl = Vector(P['p_pincel']); ch = Vector(P['p_chao'])
    Lp = (pl - ch).length
    cut = RU.cortador('c_pincel', W(ch + e * (Lp * 0.40)), (0.10 * S, 0.10 * S, Lp * 0.42 * ESCALA),
                      rot=R3w @ R3(e, Vector((1, 0, 0))), rug=0.006 * S, freq=30 / S, semente=6, mat=fra_b)
    cerdas = RU.separar_lista(todos('marmore', 'bronze'), cut, 'Croma_PincelCaido'); RU.apagar(cut)
    for g in pecas:
        RU.vivos(pecas[g])
    if cerdas:
        RU.apoiar(cerdas, (base.x - 1.25, base.y - 0.55), 0.0, Euler((math.radians(90), 0, 0.5)))
    # 3 - leque estilhaçado: as lâminas somem e sobram cacos no chão
    cacos = []
    rnd = np.random.default_rng(31)
    for i in range(6):
        for o in pecas.get(f'leque{i}', []):
            RU.apagar(o)
        pecas[f'leque{i}'] = []
        for j in range(5):
            a = rnd.uniform(0, 2 * math.pi); r_ = rnd.uniform(1.05, 1.5)
            c0 = Vector((base.x + r_ * math.cos(a), base.y + 0.3 + r_ * math.sin(a) * 0.7, 0.004))
            s_ = rnd.uniform(0.04, 0.10)
            V = [c0 + Vector((rnd.uniform(-1, 1) * s_, rnd.uniform(-1, 1) * s_, 0)) for _ in range(3)]
            caco = MG.obj('Croma_Caco', V, [(0, 1, 2)])
            MG.mods(caco, espessura=0.006)
            MT.atribuir(caco, mt[f'leque{i}'])
            cacos.append(MG.converter(caco))
    # 4 - gotas da ponta do véu perdidas na erosão
    cut = RU.cortador('c_veu', W((0, 0.30 * k, 0.26 * k)), (0.40 * S, 0.25 * S, 0.11 * S), rug=0.05 * S, freq=5 / S,
                      semente=7, mat=fra)
    RU.apagar(RU.separar_lista(todos('marmore', 'veu'), cut, 'po')); RU.apagar(cut)
    for g in pecas:
        RU.vivos(pecas[g])
    # 6 - rachadura em zigue-zague do peito à coxa
    cam = [W((0.06 * k, -0.4, 1.28 * k)), W((-0.03 * k, -0.4, 1.12 * k)), W((0.05 * k, -0.4, 0.95 * k)),
           W((-0.04 * k, -0.4, 0.78 * k)), W((0.04 * k, -0.4, 0.60 * k))]
    alvos = todos('listras', 'avental', 'marmore', 'couro')
    rc = RU.rachadura('c_racha', alvos, cam, profundidade=0.06 * S, largura=0.020 * S, semente=9, mat=fra, zigue=0.9,
                      direcao=dW((0, 1, 0)))
    for g in ('listras', 'avental', 'marmore', 'couro'):
        RU.remover_lista(pecas.get(g, []), rc)
    RU.apagar(rc)
    out = origo.terminar('Croma', {g: l for g, l in pecas.items() if l}, mt, [braco, cerdas], col, base, k, S, fra, P, W)
    if cacos:
        out.append(MG.juntar(cacos, 'Croma_Cacos'))
    return out
