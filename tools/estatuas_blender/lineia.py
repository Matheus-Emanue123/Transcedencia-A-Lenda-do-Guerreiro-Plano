"""Deus 02 - Lineia, deusa da Reta. 3,4 m com o arco, a mais esguia (8,5 cabeças).

Vertical, de três-quartos, no instante antes do disparo: o braço esquerdo estica o Arco do Horizonte para o
lado, a mão direita puxa a corda até o rosto; o peso numa perna só. Capuz facetado em planos retos com mozeta
de barra reta, fios de cabelo retos presos por anéis de ouro, sobreveste (apoptygma) azul-acinzentada de barra
reta, grega nas duas barras, cinto com fivela em losango e duas borlas, broche em losango, braçadeira, aljava
nas costas, auréola cortada pela linha do horizonte. Olhos de água-marinha."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Euler
import rig as R, roupa as RP, materiais as MT, montagem as MG, base as B

ESCALA = 1.80
ESGUIA = 0.94
GIRO = -32.0                     # graus em Z na cena: três-quartos com o arco para a câmera


def materiais(ruina=False):
    s = '_R' if ruina else ''
    return dict(marmore=MT.marmore('Lineia_Marmore' + s, tom='#f4f2ee', ruina=ruina),
                manto=MT.marmore('Lineia_Manto' + s, tom='#9fb4c4', veio=0.6, ruina=ruina),
                prata=MT.bronze('Lineia_Prata' + s, ruina=ruina, tom='#c0c6cc'),
                saque=MT.bronze('Lineia_Corda' + s, ruina=ruina, tom='#b08a46'),
                lapis=MT.gema('Lineia_Lapis' + s, '#2c58a8', forca=0.25),
                gemas=MT.gema('Lineia_AguaMarinha' + s, '#78dcff', forca=2.2 if not ruina else 0.5))


def posar(rg, k):
    # de lado para o alvo: o peito gira, o ombro da corda vai para trás; a cabeça olha por cima do arco
    R.girar(rg, 'coluna', (0, 0, 1), -15); R.girar(rg, 'peito', (0, 0, 1), -20)
    R.girar(rg, 'pescoco', (0, 0, 1), 36); R.girar(rg, 'cabeca', (0, 0, 1), 40)
    R.girar(rg, 'cabeca', (1, 0, 0), -3)
    # arco: braço esquerdo esticado para o lado, à altura do ombro
    for n in ('braco.L', 'antebraco.L'):
        R.mirar(rg, n, (0.99, -0.06, 0.10))
    R.mirar(rg, 'mao.L', (0.99, -0.10, 0.06))
    pa, aa = B.segurar(rg, k, 'L', (0, 0, 1))
    # corda ancorada na face: o pulso vai para junto do queixo, cotovelo alto para trás
    R._upd()
    pb = rg.pose.bones['cabeca']
    m3 = pb.matrix.to_3x3()
    fr = (m3 @ Vector((0, 0, 1))).normalized(); upc = (m3 @ Vector((0, 1, 0))).normalized()
    lat = upc.cross(fr)
    queixo = pb.head + upc * 0.02 * k + fr * 0.075 * k - lat * 0.035 * k
    pulso = queixo + Vector((-0.07, -0.02, -0.03)) * k
    R.ik2(rg, 'R', pulso, (-0.85, 0.50, 0.12))
    R.mirar(rg, 'mao.R', (queixo - pulso).normalized())
    pr, ar = B.segurar(rg, k, 'R', (0, 0, 1))
    # peso na perna direita; a esquerda solta, escondida nas pregas
    R.mirar(rg, 'coxa.R', (-0.03, 0.0, -1.0)); R.mirar(rg, 'canela.R', (-0.02, 0.02, -1.0))
    R.mirar(rg, 'coxa.L', (0.09, -0.04, -0.99)); R.mirar(rg, 'canela.L', (0.05, 0.06, -0.99))
    return dict(p_arco=pa, e_arco=aa, p_corda=pr, frente_cab=B.frente_osso(rg))


def grega(nome, alvos, z0, altura, folga, raio, n_dentes=40, k=1.0):
    """Grega (friso de retas) em volta da barra: onda quadrada assentada na roupa."""
    pts = []
    passos = n_dentes * 8
    for i in range(passos + 1):
        a = 2 * math.pi * i / passos
        fase = (i % 8)
        z = z0 + (altura if fase in (2, 3, 4, 5) else 0.0)
        d = Vector((math.cos(a), math.sin(a), 0))
        h = MG.ponto_na(alvos, Vector((0, 0, z)) + d * 1.5, -d)
        if h:
            pts.append(np.array(h[0]) + np.array(d) * folga)
    return MG.tubo(nome, pts, [raio] * len(pts), ns=8, ciclico=False)


def construir(nivel=2, quadros=50, log=print):
    mt = materiais()
    c = B.vestir('Lineia', 'female', posar, nivel, quadros, tun_kw=dict(flare=0.16, sai=0.022),
                 manga_r=(0.050, 0.058, 0.090), capuz_kw=dict(hem_r=0.27, facetado=True, dobras=7), log=log)
    o, k, J, tun, cz = c['o'], c['k'], c['J'], c['tun'], c['cz']
    ctr, up, fr, lat = c['ctr'], c['up'], c['fr'], c['lat']
    ex = c['extra']
    # ---- sobreveste: a parte de cima da túnica, por fora, terminando em linha reta no quadril
    sv = tun.copy(); sv.data = tun.data.copy(); bpy.context.scene.collection.objects.link(sv)
    sv.name = 'Lineia_Sobreveste'
    import bmesh
    bm = bmesh.new(); bm.from_mesh(sv.data)
    zc = 0.80 * k
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if min(v.co.z for v in f.verts) < zc or
                                 max(v.co.z for v in f.verts) > 1.30 * k], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    for v in bm.verts:                                   # para fora, a partir do eixo do corpo
        r = Vector((v.co.x, v.co.y, 0))
        if r.length > 1e-6:
            v.co += r.normalized() * 0.018 * k
    bm.to_mesh(sv.data); bm.free()
    B.acabar_roupa(c, 0.012)
    RP.acabamento(sv, 0.012 * k, nivel=1)
    bt, bs = MG.bvh(tun), MG.bvh(sv)
    # ---- grega nas duas barras e cinto com fivela em losango e borlas
    prata = [grega('Lineia_Grega', [bs], zc + 0.012 * k, 0.022 * k, 0.004 * k, 0.0045 * k, k=k),
             grega('Lineia_Grega', [bt], 0.035 * k, 0.026 * k, 0.004 * k, 0.005 * k, k=k)]
    cin = MG.cinto('Lineia_Cinto', [bs], (0, 0, 1.00 * k), (0, 0, 1), 0.030 * k, 0.003 * k, 0.010 * k)
    MG.mods(cin, sub=1); prata.append(cin)
    hf = MG.ponto_na([bs], (0, -1.0, 1.00 * k), (0, 1, 0))
    lapis = []
    if hf:
        fv = Vector(hf[0]) + Vector(hf[1]) * 0.018 * k
        bpy.ops.mesh.primitive_cube_add(size=0.045 * k, location=fv)
        lz = bpy.context.object; lz.name = 'Lineia_Fivela'
        lz.rotation_euler = (math.radians(90), math.radians(45), 0); lz.scale = (1, 1, 0.35)
        MG.mods(lz, bevel=0.002 * k); lapis.append(lz)
        for sx in (-1, 1):
            a = fv + Vector((sx * 0.012 * k, -0.004 * k, -0.01 * k))
            prata.append(MG.tubo('Lineia_Borla', [a, a + Vector((sx * 0.004 * k, -0.01 * k, -0.20 * k))],
                                 [0.006 * k, 0.004 * k], ns=8))
    # broche em losango no ombro esquerdo (sobre a mozeta)
    hb = MG.ponto_na([MG.bvh(cz)], (0.13 * k, -1.0, 1.36 * k), (0, 1, 0))
    if hb:
        bpy.ops.mesh.primitive_cube_add(size=0.05 * k, location=Vector(hb[0]) + Vector(hb[1]) * 0.012 * k)
        br = bpy.context.object; br.name = 'Lineia_Broche'
        br.rotation_euler = Vector(hb[1]).to_track_quat('Z', 'Y').to_euler(); br.scale = (1, 1, 0.3)
        br.rotation_euler.z += math.radians(45)
        lapis.append(br)
    # ---- cabelo: fios retos dos dois lados do rosto até o peito, presos por anéis de ouro
    cabelo = []
    for s in (1, -1):
        for j in range(4):
            a = ctr + k * (lat * s * (0.060 + 0.007 * j) + up * (-0.02 - 0.004 * j) + fr * (0.045 - 0.012 * j))
            b_ = a + k * np.array([0, 0, -0.34 + 0.03 * j]) + fr * 0.035 * k
            cabelo.append(MG.tubo('Lineia_Cabelo', [a, b_], [0.0085 * k, 0.0075 * k], ns=10))
            prata.append(MG.anel('Lineia_AnelCabelo', a + (b_ - a) * 0.62, Vector(b_ - a), Vector(fr), 0.010 * k,
                                 0.0035 * k, n=24))
    # ---- braçadeira no braço do arco
    cot, pul = J['antebraco.L'][0], J['mao.L'][0]
    prata.append(MG.tubo('Lineia_Bracadeira', [cot + (pul - cot) * 0.35, cot + (pul - cot) * 0.85],
                         [0.042 * k, 0.036 * k], ns=24))
    # ---- arco do horizonte na mão esquerda; corda e flecha refeitas puxadas até o punho direito
    arco = MG.arma('ArcoHorizonte', {'CaboArco': mt['manto']}, mt['prata'],
                   excluir=MG.EFEITOS + ('Corda', 'Haste', 'Pena', 'Ponta'))
    s_a = 0.42 * k
    ea = Vector(ex['e_arco']); ea = -ea if ea.z < 0 else ea
    Ma = MG.matriz((0, 0, 0), ea, (1, 0, 0), s_a)
    org = Vector(ex['p_arco']) - (Ma @ Vector((0.38, 0, 0.67)))
    Ma.translation = org
    MG.transformar(arco, Ma)
    topo, pe_ = Ma @ Vector((-0.30, 0, 2.295)), Ma @ Vector((-0.30, 0, -0.955))
    pcd = Vector(ex['p_corda'])
    saque = [MG.tubo('Lineia_Corda', [topo, pcd, pe_], [0.004 * k] * 3, ns=8)]
    grip = Ma @ Vector((0.38, 0, 0.67))
    d = (grip - pcd).normalized()
    ponta = grip + d * 0.16 * k
    saque.append(MG.tubo('Lineia_Flecha', [pcd - d * 0.03 * k, ponta], [0.0055 * k] * 2, ns=10))
    bpy.ops.mesh.primitive_cone_add(radius1=0.014 * k, depth=0.05 * k, location=ponta + d * 0.022 * k)
    cn = bpy.context.object; cn.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); saque.append(cn)
    for i in range(3):
        ang = 2 * math.pi * i / 3
        q = d.orthogonal().normalized()
        q = (Matrix.Rotation(ang, 3, d) @ q)
        a0 = pcd + d * 0.01 * k
        V = [a0, a0 + d * 0.07 * k, a0 + d * 0.06 * k + q * 0.022 * k, a0 + d * 0.005 * k + q * 0.02 * k]
        pena = MG.obj('Lineia_Pena', V, [(0, 1, 2, 3)])
        MG.mods(pena, espessura=0.002 * k); saque.append(pena)
    # ---- aljava nas costas com flechas retas
    a0 = np.array([-0.11 * k, 0.17 * k, 0.92 * k]); a1 = np.array([0.08 * k, 0.17 * k, 1.42 * k])
    for _ in range(2):                                       # encosta nas costas
        for pnt in (a0, a1):
            h = MG.ponto_na([bt, bs], (pnt[0], 1.0, pnt[2]), (0, -1, 0))
            if h:
                pnt[1] = h[0].y + 0.06 * k
    manto = [MG.tubo('Lineia_Aljava', [a0, a1], [0.050 * k, 0.056 * k], ns=24)]
    dq = (a1 - a0) / np.linalg.norm(a1 - a0)
    for j in range(5):
        off = np.array([(j - 2) * 0.016 * k, 0.01 * k * (j % 2), 0])
        b0 = a1 + off - dq * 0.04 * k
        manto.append(MG.tubo('Lineia_FlechaAljava', [b0, b0 + dq * (0.20 + 0.02 * (j % 3)) * k], [0.005 * k] * 2,
                             ns=8))
    prata.append(MG.anel('Lineia_BocaAljava', a1, Vector(dq), Vector((0, 0, 1)), 0.056 * k, 0.006 * k, n=32))
    # ---- auréola cortada pela linha do horizonte
    au_c = Vector(ctr + k * (up * 0.04 - fr * 0.20))
    circ = MG.circulo(au_c, Vector(-fr), Vector(up), 0.24 * k, 72)
    ordem = list(circ[54:]) + list(circ[:19])          # só o arco acima da linha do horizonte
    prata.append(MG.tubo('Lineia_Aureola', ordem, [0.010 * k] * len(ordem), ns=12))
    lv = Vector(lat)
    prata.append(MG.tubo('Lineia_Horizonte', [au_c - lv * 0.42 * k, au_c + lv * 0.42 * k], [0.007 * k] * 2, ns=10))
    prata.append(MG.tubo('Lineia_Haste', [ctr + k * (up * 0.04 - fr * 0.07), au_c], [0.010 * k] * 2, ns=10))
    olhos, irs = B.iris(c)
    arco_m = [x for x in arco if x.active_material == mt['manto']]
    arco_p = [x for x in arco if x.active_material == mt['prata']]
    grupos = dict(marmore=[o, tun, cz] + c['mangas'] + cabelo + olhos + ([c['borda_m']] if c['borda_m'] else []),
                  manto=[sv] + manto + arco_m, prata=prata + arco_p, saque=saque, lapis=lapis, gemas=irs)
    return B.fechar(c, grupos, mt, dict(p_corda=ex['p_corda'], p_grip=np.array(grip), p_topo=np.array(topo),
                                        e_arco=np.array(ea), s_arco=s_a))


def transformacao(pos):
    return (Matrix.Translation(pos + Vector((0, 0, 0.6))) @ Matrix.Rotation(math.radians(GIRO), 4, 'Z') @
            Matrix.Diagonal((ESCALA * ESGUIA, ESCALA * ESGUIA, ESCALA, 1)))


def ruinas(pecas, P, T, col, log=print):
    """1 braço superior do arco partido, a peça curva cai no chão; 2 antebraço da corda perdido do cotovelo à
    mão, levando uma lasca da bochecha; 3 corda e flecha saqueadas; 4 rachadura vertical no capuz facetado até a
    testa; 5 pedaço da barra da túnica arrancado; 6 rachaduras longas seguindo as pregas."""
    import ruina as RU, origo
    k = P['k']; S = ESCALA * k
    W = lambda p: T @ Vector(tuple(float(x) for x in p))
    R3w = T.to_3x3().normalized()
    dW = lambda v: (R3w @ Vector(v)).normalized()
    base = T @ Vector((0, 0, 0))
    mt = materiais(True)
    fra = RU.fratura_mat('Fratura_Lineia', '#f6f4f0')
    fra_b = RU.fratura_mat('Fratura_Prata', bronze=True)
    marm, man, pra, saq, lap, gem = (pecas.get(g, []) for g in ('marmore', 'manto', 'prata', 'saque', 'lapis', 'gemas'))
    R3 = lambda z, x: MG.matriz((0, 0, 0), z, x, 1.0).to_3x3()
    J = P['J']
    ctr, up, fr, lat = (np.asarray(P[n]) for n in ('ctr', 'up', 'frente', 'lat'))
    H = lambda l, u, f: W(ctr + k * (lat * l + up * u + fr * f))
    # 3 - corda e flecha saqueadas
    for o in list(saq):
        RU.apagar(o)
    saq.clear()
    # 1 - braço superior do arco partido
    ea = Vector(P['e_arco']); g = Vector(P['p_grip']); sa = P['s_arco']
    cut = RU.cortador('c_arco', W(g + ea * sa * 1.45), (0.9 * sa * ESCALA, 0.9 * sa * ESCALA, 0.75 * sa * ESCALA),
                      rot=R3w @ R3(ea, Vector((1, 0, 0))), rug=0.01 * S, freq=20 / S, semente=3, mat=fra_b)
    braco_arco = RU.separar_lista(pra + man, cut, 'Lineia_ArcoCaido'); RU.apagar(cut)
    RU.vivos(pra); RU.vivos(man)
    if braco_arco:
        RU.apoiar(braco_arco, (base.x + 1.30, base.y - 0.55), 0.0, Euler((math.radians(90), 0.1, 0.9)))
    # 2 - antebraço da corda perdido do cotovelo à mão, com uma lasca da bochecha
    cot, pc = Vector(J['antebraco.R'][0]), Vector(P['p_corda'])
    d = (pc - cot); L = d.length; d.normalize()
    cut = RU.cortador('c_antebraco', W(cot + d * L * 0.62), (0.07 * S, 0.07 * S, L * 0.60 * ESCALA),
                      rot=R3w @ R3(d, Vector((0, 0, 1))), rug=0.012 * S, freq=18 / S, semente=5, mat=fra,
                      forma='ELIPSE')
    ante = RU.separar_lista(marm, cut, 'Lineia_AntebracoCaido'); RU.apagar(cut)
    RU.vivos(marm)
    if ante:
        RU.apoiar(ante, (base.x - 0.55, base.y - 0.62), base.z, Euler((0.2, math.radians(95), 2.6)))
    # 4 - rachadura vertical no capuz facetado até a testa
    cam = [H(0.0, 0.17, 0.0), H(0.01, 0.15, 0.06), H(-0.005, 0.11, 0.10), H(0.006, 0.06, 0.115)]
    rc = RU.rachadura('c_capuz', marm, cam, profundidade=0.05 * S, largura=0.014 * S, semente=8, mat=fra, n=30,
                      direcao=dW(-fr))
    RU.remover_lista(marm, rc); RU.apagar(rc)
    # 5 - pedaço da barra da túnica arrancado
    cut = RU.cortador('c_barra', W((0.14 * k, -0.22 * k, 0.03 * k)), (0.09 * S, 0.08 * S, 0.06 * S), rug=0.025 * S,
                      freq=8 / S, semente=9, mat=fra)
    barra = RU.separar_lista(marm + pra, cut, 'Lineia_BarraCaida'); RU.apagar(cut)
    RU.vivos(marm); RU.vivos(pra)
    if barra:
        RU.apoiar(barra, (base.x + 0.65, base.y - 0.70), base.z, Euler((0.3, 0.2, 1.0)))
    # 6 - rachaduras longas seguindo as pregas
    for i, (x0, sem) in enumerate(((-0.06, 11), (0.05, 12), (0.14, 13))):
        cam = [W((x0 * k, -0.4, 0.78 * k)), W(((x0 + 0.01) * k, -0.4, 0.50 * k)), W(((x0 - 0.01) * k, -0.4, 0.12 * k))]
        rc = RU.rachadura(f'c_prega{i}', marm, cam, profundidade=0.045 * S, largura=0.012 * S, semente=sem, mat=fra,
                          n=40, direcao=dW((0, 1, 0)))
        RU.remover_lista(marm, rc); RU.apagar(rc)
    return origo.terminar('Lineia', pecas, mt, [braco_arco, ante, barra], col, base, k, S, fra, P, W)
