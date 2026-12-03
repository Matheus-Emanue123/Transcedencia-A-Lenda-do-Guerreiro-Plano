"""Base comum dos deuses: corpo posado, túnica e mangas simuladas, capuz com mozeta, olhos com íris de gema e
o fechamento (grupos por material com os pés em z = 0 e os marcos para as ruínas)."""
import bpy, math, time, numpy as np
from mathutils import Vector
import corpo, rig as R, roupa as RP, montagem as MG


def vestir(nome, sexo, posar, nivel=2, quadros=50, tun_kw=None, manga_r=(0.058, 0.068, 0.110), manga_ate='mao',
           capuz_kw=None, log=print, sem_mangas=()):
    """posar(rg, k) gira os ossos e pode devolver medidas tiradas antes de aplicar a pose (punhos etc.)."""
    t0 = time.time()
    o = corpo.carregar(sexo, nome + '_Corpo')
    rg, M = R.criar(o); k = M['k']
    extra = posar(rg, k) or {}
    J = R.posicoes(rg)
    # posição do centro da cabeça em relação aos olhos, no repouso (para reencontrá-lo no rosto deformado)
    up0 = np.asarray(M['topo'], float) - np.asarray(M['cab'], float); up0 /= np.linalg.norm(up0)
    fr0 = np.array([0, -1.0, 0]); fr0 -= up0 * (fr0 @ up0); fr0 /= np.linalg.norm(fr0)
    ctr0 = np.asarray(M['cab'], float) + (np.asarray(M['topo'], float) - np.asarray(M['cab'], float)) * 0.42
    oc0 = centro_olhos(o)
    rel = None if oc0 is None else ctr0 - oc0
    braco = R.aplicar(o, rg, nivel=nivel)
    log(nome, 'pose', round(time.time() - t0, 1))
    RP.colisor(o)
    zo = float(M['ombro'][2])
    kw = dict(z_topo=zo + 0.085 * k, z_ombro=zo - 0.025 * k)
    kw.update(tun_kw or {})
    tun = RP.tunica(o, k, ex=lambda P: braco[:len(P)] if len(P) == len(braco) else np.zeros(len(P), bool), **kw)
    tun.name = nome + '_Tunica'
    mangas = []
    for lado in 'LR':
        if lado in sem_mangas:
            continue
        sh = J[f'braco.{lado}'][0]; el = J[f'antebraco.{lado}'][0]
        fim = J[f'mao.{lado}'][0] if manga_ate == 'mao' else el + (J[f'mao.{lado}'][0] - el) * 0.25
        ini = sh + (el - sh) * 0.12
        mangas.append(RP.manga([ini, el, fim], [r * k for r in manga_r], nome=f'{nome}_Manga_{lado}', pin_frac=0.06))
    cab = J['cabeca']; ctr = cab[0] + (cab[1] - cab[0]) * 0.42
    up = (cab[1] - cab[0]) / np.linalg.norm(cab[1] - cab[0])
    # a frente do rosto é a do rosto deformado: média do olhar dos dois olhos (córnea - centro)
    fr = olhar(o)
    if fr is None:
        fr = np.array(extra.get('frente_cab', (0, -1.0, 0)), float)
    fr = fr - up * (fr @ up); fr /= np.linalg.norm(fr)
    # o centro do capuz acompanha o rosto (entre os olhos, recuado)
    lat = np.cross(up, fr)
    oc = centro_olhos(o)
    if oc is not None and rel is not None:
        lat0 = np.cross(up0, fr0)
        ctr = oc + fr * (rel @ fr0) + up * (rel @ up0) + lat * (rel @ lat0)
    ck = dict(hem_r=0.30)
    ck.update(capuz_kw or {})
    cz, borda = RP.capuz(ctr, fr, up, k, corpo=o, nome=nome + '_Capuz', **ck)
    for g in [tun] + mangas:
        RP.pano(g, quadros=quadros)
    RP.simular([tun] + mangas, quadros)
    RP.chao(tun, 0.012 * k)
    log(nome, 'tecido', round(time.time() - t0, 1))
    return dict(nome=nome, o=o, k=k, M=M, J=J, braco=braco, tun=tun, mangas=mangas, cz=cz, borda=borda, ctr=ctr,
                up=up, fr=fr, lat=lat, extra=extra, t0=t0)


def acabar_roupa(c, esp=0.012):
    k = c['k']
    for g in [c['tun']] + c['mangas'] + [c['cz']]:
        RP.acabamento(g, esp * k, nivel=1)
    c['borda_m'] = MG.converter(c['borda']) if c['borda'] else None


def iris(c, raio=0.0062):
    """Íris de gema na frente de cada olho (o globo é de pedra)."""
    k = c['k']
    out = []
    olhos = corpo.OLHOS.get(c['o'].name, [])
    for e in olhos:
        cc, d = _olho(e)
        ir = MG.esfera(c['nome'] + '_Iris', cc + d * 0.0125 * k, raio * k)
        ir.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); ir.scale = (1, 1, 0.35)
        out.append(ir)
        MG.suave(e)
    return olhos, out


def fechar(c, grupos, mats, extra_P=None):
    """grupos: nome -> lista de objetos; mats: nome -> material. Converte, pés em z = 0, devolve (pecas, P)."""
    nome, k = c['nome'], c['k']
    pecas = {g: MG.grupo(lst, f'{nome}_{g.capitalize()}', mats[g]) for g, lst in grupos.items() if lst}
    zmin = min((p.matrix_world @ Vector(v.co)).z for p in pecas['marmore'] for v in p.data.vertices)
    for lst in pecas.values():
        for p in lst:
            p.location.z -= zmin
    dz = np.array([0, 0, zmin])
    P = dict(k=k, J={n: (a - dz, b - dz) for n, (a, b) in c['J'].items()}, ctr=c['ctr'] - dz, up=c['up'],
             frente=c['fr'], lat=c['lat'], dz=zmin)
    for kk, v in (extra_P or {}).items():
        P[kk] = (np.asarray(v) - dz) if kk.startswith('p_') else v
    print(nome, 'pronto', round(time.time() - c['t0'], 1))
    return pecas, P


def frente_osso(rg, nome='cabeca'):
    """Direção da frente do osso (Z local, alinhado para -y no repouso) no mundo."""
    R._upd()
    m3 = rg.pose.bones[nome].matrix.to_3x3()
    return tuple(m3 @ Vector((0, 0, 1)))


def segurar(rg, k, lado, eixo_alvo):
    """Rola a mão para a linha dos nós ficar no eixo dado e fecha o punho; devolve (centro, eixo do cabo)."""
    R.rolar(rg, f'mao.{lado}', lambda: R.nos(rg, lado), eixo_alvo)
    R.fechar_mao(rg, lado, 82, polegar=45, polegar_eixo=270)
    pc, ax = R.punho(rg, lado, k)
    return pc, ax


def _olho(e):
    cc = sum((v.co for v in e.data.vertices), Vector()) / len(e.data.vertices)
    ap = e.data.vertices[corpo.CORNEA[e.name]].co
    return cc, (ap - cc).normalized()


def olhar(o):
    olhos = corpo.OLHOS.get(o.name, [])
    if not olhos:
        return None
    d = sum((_olho(e)[1] for e in olhos), Vector())
    return np.array(d.normalized())


def centro_olhos(o):
    olhos = corpo.OLHOS.get(o.name, [])
    if not olhos:
        return None
    return np.array(sum((_olho(e)[0] for e in olhos), Vector()) / len(olhos))
