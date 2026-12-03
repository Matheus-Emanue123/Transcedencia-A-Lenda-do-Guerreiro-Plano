"""Deus 05 - Lúmen, deus da Luz. 3,6 m com os chifres.

Frontal e imponente, pernas afastadas; a direita ergue a Espada Solar na vertical, a esquerda segura a esfera
à frente; o cubo de três tons fica aos pés. Capuz da túnica com mozeta, chifres estriados atravessando o tecido,
ombreiras e peitoral de bronze com um sol, cinturão, túnica longa, capa pesada em mármore mais escuro e
auréola de doze raios. Rosto de orgulho frio: queixo alto."""
import bpy, math, time, numpy as np
from mathutils import Vector
import corpo, rig as R, roupa as RP, materiais as MT, montagem as MG

ESCALA = 1.86


def materiais(ruina=False):
    s = '_R' if ruina else ''
    return dict(marmore=MT.marmore('Lumen_Marmore' + s, tom='#f5efe4', ruina=ruina),
                capa=MT.marmore('Lumen_Capa' + s, tom='#b9ae9f', veio=0.7, ruina=ruina),
                bronze=MT.bronze('Lumen_Bronze' + s, ruina=ruina, tom='#c8922f'),
                gema=MT.gema('Lumen_Ambar' + s, '#ffc850', forca=2.5 if not ruina else 0.6))


def construir(nivel=2, quadros=50, log=print):
    t0 = time.time()
    mt = materiais()
    o = corpo.carregar('male', 'Lumen_Corpo')
    rg, M = R.criar(o); k = M['k']
    # ---- pose: peito aberto, queixo alto
    R.girar(rg, 'peito', (1, 0, 0), -5)
    R.girar(rg, 'cabeca', (1, 0, 0), -9)
    # braço direito: punho à frente e ao lado, espada na vertical
    R.mirar(rg, 'braco.R', (-0.50, -0.25, -0.83))
    R.mirar(rg, 'antebraco.R', (-0.18, -0.82, 0.55))
    R.mirar(rg, 'mao.R', (-0.05, -0.97, 0.22))
    R.rolar(rg, 'mao.R', lambda: R.nos(rg, 'R'), (0, 0, 1))
    R.fechar_mao(rg, 'R', 82, polegar=45, polegar_eixo=270)
    # braço esquerdo: antebraço à frente, palma para cima com a esfera
    R.mirar(rg, 'braco.L', (0.30, -0.18, -0.94))
    R.mirar(rg, 'antebraco.L', (0.28, -0.96, 0.05))
    R.mirar(rg, 'mao.L', (0.18, -0.98, 0.02))
    R.rolar(rg, 'mao.L', lambda: R.palma(rg, 'L'), (0, 0, 1))
    R.fechar_mao(rg, 'L', 24, polegar=12, polegar_eixo=270)
    # pernas afastadas e firmes
    R.mirar(rg, 'coxa.L', (0.16, 0.0, -0.99)); R.mirar(rg, 'coxa.R', (-0.16, 0.0, -0.99))
    R.mirar(rg, 'canela.L', (0.11, 0.04, -0.99)); R.mirar(rg, 'canela.R', (-0.11, 0.04, -0.99))
    J = R.posicoes(rg)
    pc, eixo_cabo = R.punho(rg, 'R', k)
    palma_L = np.array(R.palma(rg, 'L'))
    mao_L = R.centro_mao(rg, 'L')
    braco = R.aplicar(o, rg, nivel=nivel)
    log('pose', round(time.time() - t0, 1))
    # ---- roupa simulada: túnica longa e mangas
    RP.colisor(o)
    tun = RP.tunica(o, k, z_topo=1.47 * k, z_ombro=1.36 * k,
                    ex=lambda P: braco[:len(P)] if len(P) == len(braco) else np.zeros(len(P), bool))
    tun.name = 'Lumen_Tunica'
    mangas = []
    for lado in 'LR':
        sh = J[f'braco.{lado}'][0]; el = J[f'antebraco.{lado}'][0]; wr = J[f'mao.{lado}'][0]
        ini = sh + (el - sh) * 0.12
        mangas.append(RP.manga([ini, el, wr], [0.058 * k, 0.068 * k, 0.110 * k], nome='Lumen_Manga_' + lado,
                               pin_frac=0.06))
    cab = J['cabeca']; ctr = cab[0] + (cab[1] - cab[0]) * 0.42
    up_cab = (cab[1] - cab[0]) / np.linalg.norm(cab[1] - cab[0])
    frente_cab = np.array([0, -1.0, 0]); frente_cab -= up_cab * (frente_cab @ up_cab); frente_cab /= np.linalg.norm(frente_cab)
    lat_cab = np.cross(up_cab, frente_cab)
    cz, borda = RP.capuz(ctr, frente_cab, up_cab, k, corpo=o, nome='Lumen_Capuz', hem_r=0.31, pico=0.2)
    for g in [tun] + mangas:
        RP.pano(g, quadros=quadros)
    RP.simular([tun] + mangas, quadros)
    log('tunica', round(time.time() - t0, 1))
    # ---- capa pesada: cai das costas sobre a túnica e o capuz
    RP.chao(tun, 0.012 * k)
    alvos = [MG.bvh(tun), MG.bvh(o)]
    capa = RP.capa_modelada(alvos, k, z_topo=1.40 * k, z_base=0.035 * k, larg_topo=0.36 * k, larg_base=0.78 * k,
                            nome='Lumen_Capa', folga=0.022 * k)
    log('capa', round(time.time() - t0, 1))
    for g in [tun] + mangas:
        RP.acabamento(g, 0.012 * k, nivel=1)
    RP.acabamento(cz, 0.012 * k, nivel=1)
    RP.acabamento(capa, 0.018 * k, nivel=1)
    # ---- chifres estriados: saem do alto da cabeça, abrem e voltam para dentro na ponta
    chifres = []
    for s in (1, -1):
        def P(l, u, f):
            return ctr + k * (lat_cab * s * l + up_cab * u + frente_cab * f)
        cam = MG.bezier(P(0.045, 0.07, 0.01), P(0.11, 0.17, 0.0), P(0.16, 0.30, -0.04), P(0.105, 0.44, -0.06), 48)
        rr = lambda t: k * 0.034 * (1 - t) ** 0.85 * (1 + 0.07 * math.sin(2 * math.pi * 11 * t) * (t < 0.85)) + 0.002 * k
        h = MG.tubo('Lumen_Chifre_' + ('L' if s > 0 else 'R'), cam, rr, ns=20)
        MG.mods(h, sub=1)
        chifres.append(h)
    # ---- ombreiras em três lâminas
    ombreiras = []
    for lado, s in (('L', 1), ('R', -1)):
        sh = J[f'braco.{lado}'][0]; el = J[f'antebraco.{lado}'][0]
        d = (el - sh) / np.linalg.norm(el - sh)
        polo = np.array([s * 0.55, 0.0, 1.0]); polo /= np.linalg.norm(polo)
        pecas = []
        for i in range(3):
            c = sh + d * (0.035 * k * i) + np.array([s * 0.012 * k, 0, 0.02 * k])
            pecas.append(MG.calota(f'Lumen_Ombreira_{lado}{i}', c, polo - d * 0.25 * i, (0.135 - 0.012 * i) * k,
                                   abertura=72 - 6 * i, achatar=(1.0, 1.05, 0.85)))
        for p in pecas:
            MG.mods(p, sub=1, espessura=0.010 * k)
        ombreiras += pecas
    # ---- peitoral com sol, sobre a túnica, por baixo da mozeta
    bt = MG.bvh(tun)
    larg = lambda v: 1.0 if v < 0.55 else max(0.08, 1.0 - (v - 0.55) / 0.45 * 0.92)
    pt = MG.placa_grade('Lumen_Peitoral', 0.34 * k, 0.40 * k, larg, (0, -0.1, 1.16 * k), (0, -1, 0), (0, 0, 1), [bt],
                        folga=0.004 * k)
    MG.mods(pt, sub=1, espessura=0.012 * k)
    hit = MG.ponto_na([MG.bvh(pt)], (0, -0.8, 1.22 * k), (0, 1, 0))
    sol_c = hit[0] + hit[1].normalized() * 0.008 * k if hit else Vector((0, -0.17, 1.22 * k))
    sol_n = hit[1].normalized() if hit else Vector((0, -1, 0))
    sol = MG.aureola_raios('Lumen_SolPeito', sol_c, sol_n, (0, 0, 1), 0.040 * k, 0.085 * k, 8, r_disco=0.001,
                           esp=0.008 * k)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.034 * k, location=sol_c, segments=24, ring_count=12)
    gsol = bpy.context.object; gsol.name = 'Lumen_SolGema'; gsol.scale = (1, 1, 1)
    gsol.rotation_euler = sol_n.to_track_quat('Z', 'Y').to_euler(); gsol.scale = (1, 1, 0.45)
    MG.suave(gsol)
    # ---- cinturão logo abaixo do peitoral
    cin = MG.cinto('Lumen_Cinto', [bt], (0, 0.0, 0.955 * k), (0, 0, 1), 0.05 * k, 0.003 * k, 0.012 * k)
    MG.mods(cin, sub=1)
    # ---- auréola de doze raios atrás da cabeça, presa por uma haste ao capuz
    au_c = ctr + k * (up_cab * 0.05 - frente_cab * 0.24)
    aur = MG.aureola_raios('Lumen_Aureola', au_c, -frente_cab, up_cab, 0.26 * k, 0.40 * k, 12, esp=0.018 * k)
    MG.mods(aur, bevel=0.003 * k)
    haste = MG.tubo('Lumen_Haste', [ctr + k * (up_cab * 0.05 - frente_cab * 0.10), au_c], [0.012 * k] * 2, ns=12)
    # ---- espada solar no punho direito, lâmina para o céu
    esp = MG.arma('EspadaSolar', {'Cristal': mt['gema'], 'Iris': mt['gema'], 'Gema': mt['gema']}, mt['bronze'])
    s_esp = 0.37 * k
    eixo = Vector(eixo_cabo)
    if eixo.z < 0:
        eixo = -eixo
    T = MG.matriz(Vector(pc) - eixo * (-0.35 * s_esp), eixo, (1, 0, 0), s_esp)
    MG.transformar(esp, T)
    # ---- esfera na palma esquerda e cubo aos pés
    r_esf = 0.085 * k
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r_esf, location=tuple(mao_L + palma_L * (r_esf + 0.010 * k)),
                                         segments=48, ring_count=24)
    esf = MG.suave(bpy.context.object); esf.name = 'Lumen_Esfera'
    bpy.ops.mesh.primitive_cube_add(size=0.20 * k, location=(0.36 * k, -0.30 * k, 0.10 * k))
    cubo = bpy.context.object; cubo.name = 'Lumen_Cubo'; cubo.rotation_euler = (0, 0, math.radians(35))
    MG.mods(cubo, bevel=0.006 * k)
    # ---- olhos: globo de mármore com íris de âmbar (o primeiro sinal do Vorax)
    olhos = corpo.OLHOS.get(o.name, [])
    iris = []
    for e in olhos:
        cc = sum((e.matrix_world @ Vector(v.co) for v in e.data.vertices), Vector()) / len(e.data.vertices)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0062 * k, location=cc + Vector(frente_cab) * 0.0125 * k,
                                             segments=24, ring_count=12)
        ir = bpy.context.object; ir.name = 'Lumen_Iris'
        ir.rotation_euler = Vector(frente_cab).to_track_quat('Z', 'Y').to_euler(); ir.scale = (1, 1, 0.35)
        iris.append(MG.suave(ir))
        MG.suave(e)
    # ---- borda do capuz em malha
    borda_m = MG.converter(borda) if borda else None
    # ---- grupos por material (peças separadas até depois das quebras) e pés em z = 0
    esp_b = [e for e in esp if e.active_material == mt['bronze']]
    esp_g = [e for e in esp if e.active_material == mt['gema']]
    pecas = dict(
        marmore=MG.grupo([o, tun, cz] + mangas + chifres + [esf, haste] + olhos + ([borda_m] if borda_m else []),
                         'Lumen_Marmore', mt['marmore']),
        capa=MG.grupo([capa], 'Lumen_Capa', mt['capa']),
        bronze=MG.grupo(ombreiras + [pt, sol, cin, aur] + esp_b, 'Lumen_Bronze', mt['bronze']),
        gemas=MG.grupo([gsol] + iris + esp_g, 'Lumen_Gemas', mt['gema']),
        cubo=MG.grupo([cubo], 'Lumen_Cubo', mt['marmore']))
    zmin = min((p.matrix_world @ Vector(v.co)).z for p in pecas['marmore'] for v in p.data.vertices)
    for lst in pecas.values():
        for p in lst:
            p.location.z -= zmin
    log('lumen pronto', round(time.time() - t0, 1))
    dz = np.array([0, 0, zmin])
    P = dict(k=k, J={n: (a - dz, b - dz) for n, (a, b) in J.items()}, ctr=ctr - dz, up=up_cab, frente=frente_cab,
             lat=lat_cab, eixo_esp=np.array(eixo), punho=pc - dz, s_esp=s_esp)
    return pecas, P


def transformacao(pos):
    from mathutils import Matrix
    return Matrix.Translation(pos + Vector((0, 0, 0.6))) @ Matrix.Scale(ESCALA, 4)


def ruinas(pecas, P, T, col, log=print):
    """Lúmen em ruínas, pelo mapa de quebras do conceito:
    1 chifre partido, caído ao lado do plinto; 2 lâmina partida a dois terços, ponta cravada no chão;
    3 barra da capa esfarelada; 4 ombreira esquerda arrancada, sobre o plinto; 5 metade do rosto corroída
    (a corrupção do Vorax); 6 rachadura funda do capuz ao ventre, passando pelo sol do peitoral.
    pecas: grupos (listas) da cópia; devolve os objetos finais (um por grupo, mais fragmentos e entulho)."""
    import ruina as RU
    from mathutils import Matrix, Euler
    t0 = time.time()
    marm, cap, bro, gem, cub = (pecas[g] for g in ('marmore', 'capa', 'bronze', 'gemas', 'cubo'))
    mt = materiais(ruina=True)
    k = P['k']; S = ESCALA * k
    W = lambda p: T @ Vector(tuple(float(x) for x in p))
    ctr, up, fr, lat = (np.asarray(P[n]) for n in ('ctr', 'up', 'frente', 'lat'))
    H = lambda l, u, f: W(ctr + k * (lat * l + up * u + fr * f))
    base = T @ Vector((0, 0, 0))                       # centro do topo do plinto
    fra = RU.fratura_mat('Fratura_Lumen', '#f6f2ea')
    fra_b = RU.fratura_mat('Fratura_Bronze', bronze=True)
    R3 = lambda z, x: MG.matriz((0, 0, 0), z, x, 1.0).to_3x3()
    # 1 - chifre esquerdo partido acima do capuz; cai ao lado do plinto
    cut = RU.cortador('c_chifre', H(0.13, 0.36, -0.04), (0.11 * S, 0.11 * S, 0.14 * S),
                      rot=R3(Vector(up), Vector(lat)), rug=0.012 * S, freq=14 / S, semente=3, mat=fra)
    chifre = RU.separar_lista(marm, cut, 'Lumen_ChifreCaido'); RU.apagar(cut)
    if chifre:
        RU.apoiar(chifre, (base.x + 1.22, base.y - 0.35), 0.0, Euler((math.radians(84), 0.3, 2.2)))
    log('chifre', round(time.time() - t0, 1))
    # 2 - lâmina partida a dois terços; a ponta crava no chão ao lado do plinto
    e = Vector(P['eixo_esp']).normalized()
    pc = Vector(P['punho']); se = P['s_esp']
    lam = lambda z: W(pc + e * se * (z + 0.35))
    cut = RU.cortador('c_lamina', lam(1.95), (0.35 * se * ESCALA, 0.35 * se * ESCALA, 0.50 * se * ESCALA),
                      rot=R3(e, Vector((1, 0, 0))), rug=0.006 * S, freq=40 / S, semente=7, mat=fra_b)
    ponta = RU.separar_lista(bro, cut, 'Lumen_PontaEspada'); RU.apagar(cut)
    if ponta:
        tip = lam(2.2)
        incl = Vector((0.0, -math.sin(math.radians(14)), -math.cos(math.radians(14))))
        rq = e.rotation_difference(incl).to_matrix().to_4x4()
        ponta.data.transform(Matrix.Translation(-tip)); ponta.data.transform(rq)
        ponta.data.transform(Matrix.Translation(Vector((base.x - 1.30, base.y - 0.75, -0.10))))
        ponta.data.update()
    log('espada', round(time.time() - t0, 1))
    # 3 - barra da capa esfarelada (vira pó; sobram pedrinhas no plinto)
    cut = RU.cortador('c_capa', W((0, 0.30 * k, 0.10 * k)), (0.60 * S, 0.30 * S, 0.20 * S), rug=0.07 * S,
                      freq=3.5 / S, semente=9, mat=fra)
    RU.apagar(RU.separar_lista(cap, cut, 'po')); RU.apagar(cut)
    # 4 - ombreira esquerda arrancada; fica sobre o plinto
    sh = np.asarray(P['J']['braco.L'][0])
    cut = RU.cortador('c_ombreira', W(sh + np.array([0.03, 0.0, 0.05]) * k), (0.19 * S, 0.19 * S, 0.17 * S),
                      rug=0.004 * S, freq=20 / S, semente=4, mat=fra_b, forma='ELIPSE')
    omb = RU.separar_lista(bro, cut, 'Lumen_OmbreiraCaida'); RU.apagar(cut)
    if omb:
        RU.apoiar(omb, (base.x + 0.58, base.y - 0.58), base.z, Euler((math.radians(160), 0.4, 0.8)))
    log('ombreira', round(time.time() - t0, 1))
    # 5 - metade esquerda do rosto corroída
    cut = RU.cortador('c_rosto', H(0.05, -0.005, 0.115), (0.052 * S, 0.042 * S, 0.085 * S),
                      rot=R3(Vector(up), Vector(lat)), rug=0.016 * S, freq=26 / S, semente=12, mat=fra,
                      forma='ELIPSE')
    RU.remover_lista(marm, cut, False); RU.remover_lista(gem, cut, False); RU.apagar(cut)
    RU.erodir_lista(marm, H(0.05, 0.0, 0.10), 0.12 * S, 0.012 * S, escala=0.05 * S, semente=1)
    # 6 - rachadura funda do capuz ao ventre, passando pelo sol do peitoral
    cam = [H(0.06, 0.13, 0.03), H(0.11, 0.03, 0.04), W((0.07 * k, -0.30 * k, 1.30 * k)),
           W((0.0, -0.30 * k, 1.22 * k)), W((-0.03 * k, -0.30 * k, 1.05 * k)), W((-0.02 * k, -0.30 * k, 0.86 * k))]
    rc = RU.rachadura('c_racha', marm + bro, cam, profundidade=0.06 * S, largura=0.018 * S, semente=6, mat=fra)
    RU.remover_lista(marm, rc); RU.remover_lista(bro, rc); RU.apagar(rc)
    log('rachaduras', round(time.time() - t0, 1))
    # tempo: pedra toda corroída, lascas nas bordas, materiais envelhecidos
    for o in marm:
        RU.desgaste_geral(o, 0.004 * S, escala=0.18 * S)
    for o in cap:
        RU.desgaste_geral(o, 0.006 * S, escala=0.15 * S)
    J = P['J']
    pts = [W(J['mao.L'][0]), W(J['mao.R'][0]), H(-0.10, 0.02, 0.06), H(0.0, 0.14, 0.05),
           W((0.25 * k, -0.25 * k, 0.05 * k)), W((-0.25 * k, -0.22 * k, 0.04 * k))]
    RU.lascas(marm + cub, pts, 0.03 * S, mat=fra)
    mapa = {'Lumen_Marmore': mt['marmore'], 'Lumen_Capa': mt['capa'], 'Lumen_Bronze': mt['bronze'],
            'Lumen_Ambar': mt['gema']}
    frag = [x for x in (chifre, ponta, omb) if x]
    out = []
    for g, lst in (('Marmore', marm), ('Capa', cap), ('Bronze', bro), ('Gemas', gem), ('Cubo', cub)):
        if lst:
            j = MG.juntar(lst, f'Lumen_{g}_Ruina')
            RU.trocar_material(j, mapa)
            out.append(j)
    for x in frag:
        RU.trocar_material(x, mapa)
    ent = RU.entulho(col, [((base.x, base.y), 0.85, base.z, 26, 0.07), ((base.x + 1.0, base.y - 0.6), 0.6, 0.0, 14, 0.09),
                           ((base.x - 1.1, base.y + 0.3), 0.7, 0.0, 10, 0.07)], mt['marmore'], semente=21,
                     nome='Lumen_Entulho')
    log('ruina pronta', round(time.time() - t0, 1))
    return out + [ent] + frag
