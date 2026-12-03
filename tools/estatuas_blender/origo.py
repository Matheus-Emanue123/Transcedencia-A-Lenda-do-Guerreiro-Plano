"""Deus 01 - Origo, deus do Ponto. 2,8 m, o mais largo e baixo (7 cabeças).

Ancião de pé, tronco curvado pela idade; a direita apoia o Cajado da Centelha no plinto, a esquerda sobe
aberta à altura do ombro e solta uma fileira de pontos de ouro que sobem e diminuem. Barba longa que se parte
em pontos com quatro gotas de ouro. Capuz da túnica com mozeta, estola de mármore mais escuro, fileira de
pontos de ouro na faixa central, auréola de bronze pontilhada presa por haste. Olhos de citrino."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Euler
import rig as R, roupa as RP, materiais as MT, montagem as MG, base as B

ESCALA = 1.66
LARGO = 1.07          # 7 cabeças: mais largo que alto


def materiais(ruina=False):
    s = '_R' if ruina else ''
    return dict(marmore=MT.marmore('Origo_Marmore' + s, tom='#efe3c8', ruina=ruina),
                estola=MT.marmore('Origo_Estola' + s, tom='#ad9670', veio=0.75, ruina=ruina),
                bronze=MT.bronze('Origo_Bronze' + s, ruina=ruina, tom='#c8922f'),
                escuro=MT.bronze('Origo_BronzeEscuro' + s, ruina=ruina, tom='#6b4e2a'),
                gemas=MT.gema('Origo_Citrino' + s, '#ffe08a', forca=2.2 if not ruina else 0.5))


def posar(rg, k):
    R.girar(rg, 'coluna', (1, 0, 0), 7); R.girar(rg, 'peito', (1, 0, 0), 7)
    R.girar(rg, 'pescoco', (1, 0, 0), -8); R.girar(rg, 'cabeca', (1, 0, 0), 5)
    for lado in 'LR':
        R.girar(rg, f'clav.{lado}', (0, 1, 0), -6 if lado == 'L' else 6)        # ombros caídos
    # direita: segura o cajado plantado no plinto, punho à altura da cintura
    R.mirar(rg, 'braco.R', (-0.30, -0.22, -0.93))
    R.mirar(rg, 'antebraco.R', (-0.12, -0.92, 0.36))
    R.mirar(rg, 'mao.R', (-0.05, -0.99, 0.10))
    pc, ax = B.segurar(rg, k, 'R', (0, 0, 1))
    # esquerda: aberta à altura do ombro, palma para cima e para a frente
    R.mirar(rg, 'braco.L', (0.55, -0.42, -0.72))
    R.mirar(rg, 'antebraco.L', (0.22, -0.80, 0.56))
    R.mirar(rg, 'mao.L', (0.12, -0.75, 0.65))
    R.rolar(rg, 'mao.L', lambda: R.palma(rg, 'L'), (0.0, -0.45, 0.89))
    R.fechar_mao(rg, 'L', 14, polegar=8, polegar_eixo=270)
    pl, cl = np.array(R.palma(rg, 'L')), R.centro_mao(rg, 'L')
    for lado, sx in (('L', 1), ('R', -1)):
        R.mirar(rg, f'coxa.{lado}', (sx * 0.10, 0.0, -0.99))
        R.mirar(rg, f'canela.{lado}', (sx * 0.07, 0.05, -0.99))
    return dict(punho=pc, eixo=ax, palma_L=pl, mao_L=cl, frente_cab=B.frente_osso(rg))


def construir(nivel=2, quadros=50, log=print):
    mt = materiais()
    c = B.vestir('Origo', 'male', posar, nivel, quadros, tun_kw=dict(flare=0.26, sai=0.03),
                 manga_r=(0.062, 0.074, 0.125), capuz_kw=dict(hem_r=0.33, dobras=9), log=log)
    o, k, J, tun, cz = c['o'], c['k'], c['J'], c['tun'], c['cz']
    ctr, up, fr, lat = c['ctr'], c['up'], c['fr'], c['lat']
    ex = c['extra']
    bt = MG.bvh(tun)
    # ---- estola: duas faixas pela frente, do ombro (sob a mozeta) até abaixo dos joelhos
    estola = []
    for sx in (1, -1):
        pts = []
        for z in np.linspace(1.33 * k, 0.40 * k, 40):
            x = sx * (0.085 * k + (1.33 * k - z) * 0.02)
            h = MG.ponto_na([bt], (x, -1.0, z), (0, 1, 0))
            if h:
                pts.append(np.array(h[0]) + np.array(h[1]) * 0.024 * k)
        if len(pts) > 4:
            P_ = np.array(pts)
            for _ in range(3):
                P_[1:-1] = (P_[:-2] + 2 * P_[1:-1] + P_[2:]) / 4
            e = MG.tubo('Origo_Estola', P_, [0.048 * k] * len(P_), ns=16, achatar=0.18, lateral=(1, 0, 0))
            MG.mods(e, sub=1)
            estola.append(e)
    # franjas de ouro na ponta da estola
    pontos = []
    for e in estola:
        zs = [(e.matrix_world @ v.co) for v in e.data.vertices]
        fim = min(zs, key=lambda q: q.z)
        pontos.append(MG.esfera('Origo_Ponto', fim + Vector((0, -0.006 * k, -0.01 * k)), 0.018 * k))
    # ---- fileira de pontos de ouro na faixa central da túnica
    for z in np.linspace(1.10 * k, 0.12 * k, 12):
        h = MG.ponto_na([bt], (0, -1.0, z), (0, 1, 0))
        if h:
            pontos.append(MG.esfera('Origo_Ponto', Vector(h[0]) + Vector(h[1]) * 0.006 * k, 0.016 * k,
                                    escala=(1, 1, 1)))
    # ---- barba longa que desce sobre a mozeta e se parte em quatro mechas com gotas de ouro
    bcz = MG.bvh(cz)
    S0 = ctr + k * (up * -0.050 + fr * 0.092)
    S1 = ctr + k * (up * -0.110 + fr * 0.140)
    cam = [S0, S1]
    for dz in (0.05, 0.11, 0.17, 0.23):
        z = S1[2] - dz * k
        h = MG.ponto_na([bcz, bt], (S1[0], S1[1] - 1.0, z), (0, 1, 0))
        if h:
            cam.append(np.array(h[0]) + np.array([0, -0.032 * k, 0]))
    cam = np.array(cam)
    sm = np.linspace(0, 1, 40)
    t_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cam, axis=0), axis=1))]; t_ /= t_[-1]
    cam = np.stack([np.interp(sm, t_, cam[:, i]) for i in range(3)], 1)
    for _ in range(4):
        cam[1:-1] = (cam[:-2] + 2 * cam[1:-1] + cam[2:]) / 4
    # mechas paralelas que se sobrepõem: lê como barba entalhada em cachos
    barba = []
    nT = len(cam)
    for i in range(-3, 4):
        fim = int(nT * (1 - 0.10 * abs(i)))
        tt = np.linspace(0, 1, nT)[:fim]
        Pm = cam[:fim] + np.outer(i * 0.019 * k * (1 - 0.40 * tt), lat) - np.outer(abs(i) * 0.006 * k * np.ones(fim), fr)
        Pm += np.outer(0.004 * k * np.sin(tt * 9 + i), lat)
        barba.append(MG.tubo('Origo_Barba', Pm, lambda t: k * 0.024 * (1 - 0.35 * t), ns=14))
    # contorno do queixo: barba de orelha a orelha
    Lq = ctr + k * (lat * 0.068 + up * -0.020 + fr * 0.035)
    Rq = ctr + k * (lat * -0.068 + up * -0.020 + fr * 0.035)
    barba.append(MG.tubo('Origo_Queixo', MG.bezier(Lq, Lq + k * (up * -0.085 + fr * 0.045),
                                                    Rq + k * (up * -0.085 + fr * 0.045), Rq, 30),
                         lambda t: k * (0.018 + 0.010 * math.sin(math.pi * t)), ns=14))
    base_m = cam[-1]
    desce = np.array([0, -0.15, -1.0]); desce /= np.linalg.norm(desce)
    for i, dx in enumerate((-0.030, -0.010, 0.010, 0.030)):
        a = base_m + lat * dx * k
        b_ = a + desce * (0.09 + 0.03 * (1.5 - abs(i - 1.5))) * k + lat * dx * 0.5 * k
        m_ = MG.tubo('Origo_Mecha', MG.bezier(a, a + desce * 0.04 * k, b_ - desce * 0.03 * k, b_, 16),
                     lambda t: k * 0.014 * (1 - 0.55 * t), ns=12)
        barba.append(m_)
        pontos.append(MG.esfera('Origo_Gota', b_ + desce * 0.012 * k, 0.012 * k, escala=(1, 1, 1.35)))
    # bigode
    for s in (1, -1):
        a = ctr + k * (up * -0.032 + fr * 0.102 + lat * s * 0.004)
        barba.append(MG.tubo('Origo_Bigode', MG.bezier(a, a + k * (lat * s * 0.02 - up * 0.004),
                                                         a + k * (lat * s * 0.034 - up * 0.02 - fr * 0.012),
                                                         a + k * (lat * s * 0.038 - up * 0.05 - fr * 0.016), 16),
                             lambda t: k * 0.008 * (1 - 0.5 * t), ns=10))
    for b_ in barba:
        MG.mods(b_, sub=1)
    # ---- cajado da centelha: plantado no plinto, passando pelo punho direito
    caj = MG.arma('CajadoCentelha', {'MadeiraCetro': mt['escuro'], 'PontoCentelha': mt['gemas']}, mt['bronze'])
    s_c = 0.56 * k
    eixo = Vector(ex['eixo']);  eixo = -eixo if eixo.z < 0 else eixo
    pc = Vector(ex['punho'])
    t_ = (0.95 * s_c * eixo.z - pc.z) / eixo.z
    org = pc + eixo * t_
    MG.transformar(caj, MG.matriz(org, eixo, (1, 0, 0), s_c))
    # ---- pontos de ouro subindo da mão esquerda, cada vez menores, num fio de bronze
    m0 = Vector(ex['mao_L']) + Vector(ex['palma_L']) * 0.03 * k
    sob = [m0 + Vector((0.035 * i - 0.002 * i * i, -0.03 * i, 0.07 * i)) * k for i in range(1, 7)]
    for i, p in enumerate(sob):
        pontos.append(MG.esfera('Origo_Sobe', p, (0.024 - 0.0032 * i) * k))
    fio = MG.tubo('Origo_Fio', [m0] + sob, [0.0035 * k] * (len(sob) + 1), ns=8)
    # ---- auréola: aro pontilhado preso por haste atrás da cabeça
    au_c = Vector(ctr + k * (up * 0.06 - fr * 0.22))
    aro = MG.anel('Origo_Aureola', au_c, Vector(-fr), Vector(up), 0.25 * k, 0.012 * k)
    dots = [MG.esfera('Origo_PontoAura', Vector(p), 0.020 * k) for p in
            MG.circulo(au_c, Vector(-fr), Vector(up), 0.25 * k, 16)]
    haste = MG.tubo('Origo_Haste', [ctr + k * (up * 0.05 - fr * 0.08), au_c], [0.011 * k] * 2, ns=12)
    olhos, irs = B.iris(c)
    B.acabar_roupa(c, 0.013)
    caj_e = [x for x in caj if x.active_material == mt['escuro']]
    caj_g = [x for x in caj if x.active_material == mt['gemas']]
    caj_b = [x for x in caj if x.active_material == mt['bronze']]
    grupos = dict(marmore=[o, tun, cz] + c['mangas'] + barba + olhos + ([c['borda_m']] if c['borda_m'] else []),
                  estola=estola, bronze=pontos + [fio, aro, haste] + dots + caj_b, escuro=caj_e, gemas=irs + caj_g)
    return B.fechar(c, grupos, mt, dict(p_punho=ex['punho'], eixo=ex['eixo'], s_caj=s_c, p_org=np.array(org),
                                        p_mao_L=ex['mao_L'], p_aureola=np.array(au_c), p_queixo=base_m))


def transformacao(pos):
    return Matrix.Translation(pos + Vector((0, 0, 0.6))) @ Matrix.Diagonal((ESCALA * LARGO, ESCALA * LARGO, ESCALA, 1))


def ruinas(pecas, P, T, col, log=print):
    """1 cajado partido à altura do ombro, a parte de cima cai em frente ao plinto; 2 mão erguida perdida no
    pulso com os pontos de ouro, a mão fica na base; 3 um terço da auréola some, um pedaço do aro no chão;
    4 ponta da barba lascada; 5 rachadura funda na diagonal, do ombro direito à barra; 6 (plinto, na cena)."""
    import ruina as RU
    k = P['k']; S = ESCALA * k
    W = lambda p: T @ Vector(tuple(float(x) for x in p))
    base = T @ Vector((0, 0, 0))
    mt = materiais(True)
    fra = RU.fratura_mat('Fratura_Origo', '#f3ead8')
    fra_b = RU.fratura_mat('Fratura_Bronze', bronze=True)
    marm, est, bro, esc, gem = (pecas.get(g, []) for g in ('marmore', 'estola', 'bronze', 'escuro', 'gemas'))
    R3 = lambda z, x: MG.matriz((0, 0, 0), z, x, 1.0).to_3x3()
    J = P['J']
    # 1 - cajado partido à altura do ombro
    e = Vector(P['eixo']); e = -e if e.z < 0 else e
    org = Vector(P['p_org']); s_c = P['s_caj']
    zq = J['braco.R'][0][2]
    tq = (zq - org.z) / e.z
    cut = RU.cortador('c_cajado', W(org + e * (tq + 0.5)), (0.40 * S, 0.40 * S, 0.5 * S), rot=R3(e, Vector((1, 0, 0))),
                      rug=0.012 * S, freq=20 / S, semente=2, mat=fra_b)
    topo = RU.separar_lista(esc + bro + gem, cut, 'Origo_CajadoCaido'); RU.apagar(cut)
    for lst in (esc, bro, gem):
        RU.vivos(lst)
    if topo:
        RU.apoiar(topo, (base.x - 0.25, base.y - 1.35), 0.0, Euler((math.radians(88), 0, math.radians(75))))
    # 2 - mão erguida perdida no pulso, com os pontos de ouro
    pul = Vector(J['mao.L'][0]); ml = Vector(P['p_mao_L'])
    d = (ml - pul).normalized()
    cut = RU.cortador('c_mao', W(pul + d * 0.20 * k + Vector((0.02, -0.03, 0.22)) * k), (0.17 * S, 0.17 * S, 0.40 * S),
                      rot=R3(Vector((0.1, -0.1, 1)), d), rug=0.01 * S, freq=18 / S, semente=5, mat=fra)
    mao = RU.separar_lista(marm + bro + gem, cut, 'Origo_MaoCaida'); RU.apagar(cut)
    for lst in (marm, bro, gem):
        RU.vivos(lst)
    if mao:
        RU.apoiar(mao, (base.x + 0.62, base.y - 0.55), base.z, Euler((math.radians(-70), 0.3, 1.2)))
    # 3 - um terço da auréola some; um pedaço do aro fica no chão
    au = Vector(P['p_aureola']); lat = Vector(P['lat']); up = Vector(P['up'])
    cut = RU.cortador('c_aura', W(au + (lat * 0.26 + up * 0.12) * k), (0.22 * S, 0.30 * S, 0.22 * S), rug=0.02 * S,
                      freq=12 / S, semente=8, mat=fra_b)
    aro = RU.separar_lista(bro, cut, 'Origo_AroCaido'); RU.apagar(cut)
    if aro:
        RU.apoiar(aro, (base.x + 1.25, base.y + 0.45), 0.0, Euler((math.radians(90), 0, 0.4)))
    # 4 - ponta da barba lascada (as gotas se perdem)
    cut = RU.cortador('c_barba', W(np.asarray(P['p_queixo']) + np.array([0, -0.02, -0.10]) * k),
                      (0.07 * S, 0.06 * S, 0.06 * S), rug=0.012 * S, freq=30 / S, semente=3, mat=fra, forma='ELIPSE')
    RU.apagar(RU.separar_lista(marm + bro, cut, 'po')); RU.apagar(cut)
    for lst in (marm, bro):
        RU.vivos(lst)
    # 5 - rachadura funda na diagonal, do ombro direito à barra
    cam = [W((-0.17 * k, -0.4, 1.36 * k)), W((-0.10 * k, -0.4, 1.05 * k)), W((0.0, -0.4, 0.70 * k)),
           W((0.10 * k, -0.4, 0.35 * k)), W((0.20 * k, -0.4, 0.04 * k))]
    rc = RU.rachadura('c_racha', marm + est, cam, profundidade=0.07 * S, largura=0.022 * S, semente=4, mat=fra)
    RU.remover_lista(marm, rc); RU.remover_lista(est, rc); RU.apagar(rc)
    return terminar('Origo', pecas, mt, [topo, mao, aro], col, base, k, S, fra, P, W)


def terminar(nome, pecas, mt, frags, col, base, k, S, fra, P, W, entulho=None):
    """Desgaste geral, lascas nas bordas, materiais envelhecidos, entulho; junta cada grupo."""
    import ruina as RU
    J = P['J']
    for g, lst in pecas.items():
        if g in ('marmore', 'estola', 'capa', 'veu', 'violeta', 'sobreveste'):
            for o in lst:
                RU.desgaste_geral(o, 0.004 * S, escala=0.18 * S)
    pts = [W(J['mao.L'][0]), W(J['mao.R'][0]), W(P['ctr'] + k * (P['up'] * 0.12 + P['frente'] * 0.06)),
           W((0.24 * k, -0.24 * k, 0.04 * k)), W((-0.25 * k, -0.20 * k, 0.04 * k)), W((0.0, 0.28 * k, 0.05 * k))]
    RU.lascas(pecas.get('marmore', []), pts, 0.028 * S, mat=fra)
    mapa = {}
    for chave, m in mt.items():
        mapa[m.name[:-2]] = m                          # 'Origo_Marmore' -> 'Origo_Marmore_R'
    out = []
    for g, lst in pecas.items():
        if lst:
            j = MG.juntar(lst, f'{nome}_{g.capitalize()}_Ruina')
            RU.trocar_material(j, mapa)
            out.append(j)
    frags = [f for f in frags if f]
    for f in frags:
        RU.trocar_material(f, mapa)
    zonas = entulho or [((base.x, base.y), 0.85, base.z, 24, 0.07), ((base.x + 1.0, base.y - 0.7), 0.6, 0.0, 12, 0.08),
                        ((base.x - 1.1, base.y + 0.2), 0.7, 0.0, 10, 0.07)]
    ent = RU.entulho(col, zonas, mt['marmore'], semente=len(nome) * 7, nome=f'{nome}_Entulho')
    return out + [ent] + frags
