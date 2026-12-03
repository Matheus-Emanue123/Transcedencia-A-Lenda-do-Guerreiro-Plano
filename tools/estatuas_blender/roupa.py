"""Roupas das estátuas: túnica, mangas, capuz com mozeta e capa, simulados como tecido sobre o corpo posado.

Cada peça nasce como uma superfície simples (anéis em volta do corpo, um tubo em volta do braço, uma superfície de
revolução em volta da cabeça), maior que o corpo. Uma faixa de vértices fica presa (grupo 'pino') e o resto cai
com a gravidade e colide com o corpo: as dobras saem da simulação de tecido do Blender, não são desenhadas."""
import bpy, bmesh, math, numpy as np
from mathutils import Vector, Matrix


def _obj(nome, verts, faces, col=None):
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    me.update()
    o = bpy.data.objects.new(nome, me)
    (col or bpy.context.scene.collection).objects.link(o)
    return o


def _grupo(o, nome, idx, pesos=None):
    g = o.vertex_groups.new(name=nome)
    for j, i in enumerate(idx):
        g.add([int(i)], 1.0 if pesos is None else float(pesos[j]), 'REPLACE')
    return g


def _anel_faces(nr, ns, fechado=True):
    f = []
    for r in range(nr - 1):
        for s in range(ns if fechado else ns - 1):
            a, b = r * ns + s, r * ns + (s + 1) % ns
            f.append((a, b, b + ns, a + ns))
    return f


def tunica(corpo, k, z_topo, z_ombro, sai=0.025, flare=0.30, ns=72, nr=64, ex=None, z_cint=None):
    """Túnica longa: anéis do pescoço ao chão. O raio de cada anel em cada ângulo vem da silhueta do corpo
    (sem os braços) mais uma folga; da cintura para baixo abre em sino para o tecido ter o que cair."""
    P = np.array([v.co for v in corpo.data.vertices])
    if ex is not None:
        P = P[~ex(P)]
    zs = np.linspace(z_topo, 0.012, nr)
    z_cint = z_cint or 1.0 * k
    V, pin = [], []
    ang = np.linspace(0, 2 * np.pi, ns, endpoint=False)
    r_quad = None
    for ri, z in enumerate(zs):
        sl = P[np.abs(P[:, 2] - z) < 0.02 * k]
        sl = sl[np.hypot(sl[:, 0], sl[:, 1]) < 0.34 * k]
        if len(sl) < 10:
            cx = cy = 0.0; rad = np.full(ns, 0.08 * k)
        else:
            cx, cy = sl[:, 0].mean() * 0.3, sl[:, 1].mean()
            a = np.arctan2(sl[:, 1] - cy, sl[:, 0] - cx) % (2 * np.pi)
            d = np.hypot(sl[:, 0] - cx, sl[:, 1] - cy)
            rad = np.zeros(ns)
            for i, t in enumerate(ang):
                m = np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < 0.22
                rad[i] = d[m].max() if m.any() else d.mean()
            rad = np.maximum(rad, np.convolve(np.r_[rad[-3:], rad, rad[:3]], np.ones(7) / 7, 'valid'))
        rad = rad + sai * k
        if z < z_cint:
            if r_quad is None:
                r_quad = rad.copy()
            alvo = r_quad + (z_cint - z) * flare
            rad = np.maximum(rad, alvo)
        for i, t in enumerate(ang):
            V.append((cx + rad[i] * math.cos(t), cy + rad[i] * math.sin(t), z))
            if z > z_ombro:
                pin.append(ri * ns + i)
    o = _obj('tunica', V, _anel_faces(nr, ns))
    _grupo(o, 'pino', pin)
    return o


def manga(caminho, raios, nome='manga', ns=28, pin_frac=0.25):
    """Manga: tubo ao longo do braço (lista de pontos do ombro ao pulso), raio por ponto (sino no punho)."""
    pts = [np.asarray(p, float) for p in caminho]
    # reamostra o caminho
    seg = np.cumsum([0] + [np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)])
    L = seg[-1]
    n = 40
    tt = np.linspace(0, L, n)
    C = np.array([np.interp(tt, seg, [p[j] for p in pts]) for j in range(3)]).T
    R = np.interp(tt, seg, raios)
    V, pin = [], []
    up = np.array([0, 0, 1.0])
    prev = None
    for i in range(n):
        d = C[min(i + 1, n - 1)] - C[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        a = np.cross(d, up if abs(d @ up) < 0.9 else np.array([1.0, 0, 0]))
        a /= np.linalg.norm(a)
        if prev is not None and a @ prev < 0:
            a = -a
        prev = a
        b = np.cross(d, a)
        for s in range(ns):
            t = 2 * np.pi * s / ns
            V.append(C[i] + R[i] * (math.cos(t) * a + math.sin(t) * b))
            if tt[i] < pin_frac * L:
                pin.append(i * ns + s)
    o = _obj(nome, V, _anel_faces(n, ns))
    _grupo(o, 'pino', pin)
    return o


def capuz(centro, frente, cima, k, corpo=None, nome='capuz', ns=120, nr=46, abertura=62.0, hem_r=0.30,
          hem_h=-0.34, dobras=7, pico=0.5, facetado=False, semente=1):
    """Capuz da túnica com mozeta, modelado (não simulado).

    Superfície de revolução no referencial da cabeça (cima = eixo da cabeça, frente = para onde o rosto olha):
    casca justa na cabeça com um pico suave atrás, estreita no pescoço e abre na mozeta sobre os ombros.
    A abertura do rosto é um oval; a mozeta é assentada nos ombros com Shrinkwrap e ganha dobras radiais
    e a barra ondulada. A borda enrolada em volta do rosto é um tubo que segue o contorno da abertura."""
    up = np.asarray(cima, float); up /= np.linalg.norm(up)
    f = np.asarray(frente, float); f = f - up * (f @ up); f /= np.linalg.norm(f)
    lat = np.cross(up, f)
    c = np.asarray(centro, float)
    rnd = np.random.default_rng(semente)
    fase = rnd.uniform(0, 2 * np.pi, 4)
    hs = np.linspace(0.16, hem_h, nr)
    ts = 2 * np.pi * np.arange(ns) / ns
    def raio(h, t):
        cs = math.cos(t)
        if h > -0.12:
            e = max(0.0, 1.0 - ((h - 0.005) / 0.155) ** 2)
            r = 0.116 * math.sqrt(e)
            r *= 1.0 + 0.10 * max(0.0, -cs)          # mais fundo atrás (cabelo e nuca)
        elif h > -0.19:
            u = (h + 0.12) / -0.07
            r = 0.116 * math.sqrt(max(0.0, 1 - (0.125 / 0.155) ** 2)) * (1 - u) + 0.105 * u
        else:
            u = (h + 0.19) / (hem_h + 0.19)
            r = 0.105 + (hem_r - 0.105) * (u ** 0.8)
        if facetado:
            nf = 7
            seg = round(t / (2 * np.pi / nf)) * (2 * np.pi / nf)
            r = r * math.cos(math.pi / nf) / max(0.6, math.cos(t - seg))
        return r
    hs = hs[1:]                                   # o primeiro anel vira um polo
    nr = len(hs)
    V = np.zeros((nr, ns, 3))
    def ponto(h, t, r):
        d = math.cos(t) * f + math.sin(t) * lat
        p = c + k * (r * d + up * h)
        back = max(0.0, h - 0.05) / 0.11
        return p + k * (-f * 0.05 * back ** 2 * max(0.2, -math.cos(t)) * pico + up * 0.02 * back ** 3 * pico)
    for i, h in enumerate(hs):
        for j, t in enumerate(ts):
            V[i, j] = ponto(h, t, raio(h, t))
    polo = ponto(0.16, np.pi, 0.0) - f * k * 0.012 * pico
    faces, ab = [], math.radians(abertura)
    P0 = nr * ns
    for j in range(ns):
        faces.append((P0, (j + 1) % ns, j))
    for i in range(nr - 1):
        hm = 0.5 * (hs[i] + hs[i + 1])
        lim = ab * math.sqrt(max(0.0, 1 - ((hm + 0.01) / 0.115) ** 2))
        for j in range(ns):
            t = ts[j] + np.pi / ns
            dt = abs((t + np.pi) % (2 * np.pi) - np.pi)
            if dt < lim:
                continue
            a, b = i * ns + j, i * ns + (j + 1) % ns
            faces.append((a, b, b + ns, a + ns))
    V = np.vstack([V.reshape(-1, 3), polo[None, :]])
    o = _obj(nome, V, faces)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    # remove vértices soltos (os da abertura que ficaram sem face)
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data); bm.free()
    # mozeta assentada nos ombros
    if corpo is not None:
        g = o.vertex_groups.new(name='mozeta')
        for v in o.data.vertices:
            h = (Vector(v.co) - Vector(c)).dot(Vector(up)) / k
            w = min(1.0, max(0.0, (-0.17 - h) / 0.10)) ** 1.3
            if w > 0:
                g.add([v.index], w, 'REPLACE')
        sw = o.modifiers.new('Assenta', 'SHRINKWRAP')
        sw.target = corpo; sw.wrap_method = 'NEAREST_SURFACEPOINT'; sw.wrap_mode = 'OUTSIDE_SURFACE'
        sw.offset = 0.045 * k; sw.vertex_group = 'mozeta'
        bpy.ops.object.modifier_apply(modifier=sw.name)
    # dobras radiais na mozeta, dobras macias descendo do pico e barra ondulada
    me = o.data
    me.update()
    co = np.array([v.co for v in me.vertices])
    nrm = np.array([v.normal for v in me.vertices])
    rel = co - c
    h = rel @ up / k
    t = np.arctan2(rel @ lat, rel @ f)
    amp = np.clip((h + 0.19) / (hem_h + 0.19), 0, 1) ** 1.4 * 0.014
    desl = amp * np.sin(dobras * t + fase[0]) + amp * 0.22 * np.sin((dobras * 2 + 1) * t + fase[1])
    costas = np.clip(-np.cos(t), 0, 1)
    desl += 0.004 * np.clip((0.15 - np.abs(h - 0.02)) / 0.15, 0, 1) * costas * np.sin(3 * t + fase[2])
    co += nrm * (desl * k)[:, None]
    barra = np.clip((h - (hem_h + 0.03)) / -0.03, 0, 1)
    co += up[None, :] * (barra * 0.012 * k * np.sin(dobras * t + fase[0] + 1.2))[:, None]
    for v, p in zip(me.vertices, co):
        v.co = p
    me.update()
    # borda enrolada: tubo pelo laço de fronteira da abertura (o laço cuja altura média fica no rosto)
    bm = bmesh.new(); bm.from_mesh(me)
    viz = {}
    for e in bm.edges:
        if e.is_boundary:
            a_, b_ = e.verts[0].index, e.verts[1].index
            viz.setdefault(a_, []).append(b_); viz.setdefault(b_, []).append(a_)
    cos_ = {v.index: np.array(v.co) for v in bm.verts}
    bm.free()
    lacos, vistos = [], set()
    for v0 in viz:
        if v0 in vistos:
            continue
        laco, prev, cur = [v0], None, v0
        vistos.add(v0)
        while True:
            nx = [n for n in viz[cur] if n != prev]
            if not nx or nx[0] == v0 or nx[0] in vistos:
                break
            prev, cur = cur, nx[0]
            laco.append(cur); vistos.add(cur)
        lacos.append(laco)
    def hmed(l):
        return np.mean([(cos_[i] - c) @ up / k for i in l])
    rosto = [l for l in lacos if len(l) > 8 and hmed(l) > hem_h + 0.08]
    if rosto:
        P = np.array([cos_[i] for i in max(rosto, key=len)])
        for _ in range(6):                        # alisa o contorno em degraus
            P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
        cu = bpy.data.curves.new(nome + '_borda', 'CURVE')
        cu.dimensions = '3D'; cu.bevel_depth = 0.014 * k; cu.bevel_resolution = 4
        sp = cu.splines.new('NURBS'); sp.points.add(len(P) - 1)
        for p, q in zip(sp.points, P):
            p.co = (q[0], q[1], q[2], 1)
        sp.use_cyclic_u = True; sp.order_u = 4
        bo = bpy.data.objects.new(nome + '_borda', cu)
        bpy.context.scene.collection.objects.link(bo)
        return o, bo
    return o, None


def capa(ombros, k, comp, larg, nome='capa', nx=36, ny=60):
    """Capa: retângulo preso atrás dos ombros (ombros = (esq, dir) no alto das costas)."""
    e, d = np.asarray(ombros[0], float), np.asarray(ombros[1], float)
    V, pin = [], []
    for j in range(ny):
        for i in range(nx):
            u = i / (nx - 1)
            p = e + (d - e) * u
            w = (u - 0.5) * (larg - np.linalg.norm(d - e)) * (j / (ny - 1))
            lat = (d - e) / np.linalg.norm(d - e)
            q = p + lat * w + np.array([0, 0.06 * k * (j / (ny - 1)) + 0.02 * k, -comp * j / (ny - 1)])
            V.append(q)
            if j == 0:
                pin.append(j * nx + i)
    f = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    o = _obj(nome, V, f)
    _grupo(o, 'pino', pin)
    return o


def colisor(o, espessura=0.006):
    m = o.modifiers.new('Colisao', 'COLLISION')
    o.collision.thickness_outer = espessura
    o.collision.thickness_inner = espessura
    o.collision.cloth_friction = 8.0
    return o


def pano(o, massa=0.4, rigidez=12.0, dobra=0.6, quadros=70, autocolisao=False):
    """Configura a simulação de tecido presa no grupo 'pino'."""
    m = o.modifiers.new('Pano', 'CLOTH')
    s = m.settings
    s.quality = 8
    s.mass = massa
    s.tension_stiffness = s.compression_stiffness = rigidez
    s.shear_stiffness = rigidez * 0.5
    s.bending_stiffness = dobra
    s.air_damping = 2.0
    s.pin_stiffness = 1.0
    s.vertex_group_mass = 'pino'
    m.collision_settings.use_collision = True
    m.collision_settings.distance_min = 0.004
    m.collision_settings.collision_quality = 3
    m.collision_settings.use_self_collision = autocolisao
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = quadros
    return m


def simular(objs, quadros):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, quadros
    for f in range(1, quadros + 1):
        sc.frame_set(f)
    for o in objs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
        for m in list(o.modifiers):
            if m.type == 'CLOTH':
                bpy.ops.object.modifier_apply(modifier=m.name)
    sc.frame_set(1)


def acabamento(o, espessura, nivel=2, suave=True):
    """Espessura (pano de pedra é grosso), subdivisão e sombreamento suave."""
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    sm = o.modifiers.new('Suave', 'SMOOTH'); sm.factor = 0.5; sm.iterations = 2
    so = o.modifiers.new('Espessura', 'SOLIDIFY'); so.thickness = espessura; so.offset = 0.0
    so.use_rim = True; so.use_even_offset = False; so.use_quality_normals = True
    ss = o.modifiers.new('Sub', 'SUBSURF'); ss.levels = nivel; ss.render_levels = nivel
    if suave:
        for p in o.data.polygons:
            p.use_smooth = True
    return o


def _casco_superior(z, y):
    """Envoltória convexa superior (lado +y) do perfil y(z): o pano passa reto sobre as concavidades."""
    pts = sorted(zip(z, y))
    h = []
    for p in pts:
        while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) >= 0:
            h.pop()
        h.append(p)
    hz, hy = zip(*h)
    return np.interp(z, hz, hy)


def capa_modelada(alvos, k, z_topo, z_base, larg_topo, larg_base, nome='capa', folga=0.02, dobras=7, nx=48, nz=80,
                  semente=3, recuo=0.06):
    """Capa pesada modelada (não simulada): cai das costas pelo contorno de trás da roupa (raios de trás para a
    frente), passando reto sobre as concavidades, abre para baixo e ganha dobras verticais mais fundas na barra.
    alvos: BVHs da roupa e do corpo."""
    from mathutils import Vector
    rnd = np.random.default_rng(semente)
    fase = rnd.uniform(0, 2 * np.pi, 3)
    zs = np.linspace(z_topo, z_base, nz)
    Y = np.zeros((nz, nx)); X = np.zeros((nz, nx))
    for j, z in enumerate(zs):
        v = (z_topo - z) / (z_topo - z_base)
        w = larg_topo + (larg_base - larg_topo) * v ** 0.8
        for i in range(nx):
            u = i / (nx - 1) - 0.5
            x = u * w
            X[j, i] = x
            best = None
            for t in alvos:
                hit = t.ray_cast(Vector((x, 2.0, z)), Vector((0, -1, 0)))
                if hit[0] is not None and (best is None or hit[0].y > best):
                    best = hit[0].y
            Y[j, i] = (best if best is not None else 0.0) + folga
    # sem buracos laterais: nas bordas, o pano não entra no contorno (usa a média da linha)
    for i in range(nx):
        Y[:, i] = _casco_superior(zs, Y[:, i])
    for j in range(nz):
        Y[j] = np.maximum(Y[j], np.convolve(np.pad(Y[j], 6, mode='edge'), np.ones(13) / 13, mode='valid'))
    V = np.zeros((nz, nx, 3))
    for j, z in enumerate(zs):
        v = (z_topo - z) / (z_topo - z_base)
        u = np.linspace(-0.5, 0.5, nx)
        a = k * 0.034 * v ** 1.1
        dob = a * (np.sin(dobras * np.pi * (u + 0.5) + fase[0]) + 0.35 * np.sin(2.3 * dobras * np.pi * (u + 0.5) + fase[1]))
        borda = np.clip(np.abs(u) * 2 - 0.85, 0, 1) / 0.15        # as bordas laterais dobram para dentro
        V[j, :, 0] = X[j]
        V[j, :, 1] = Y[j] + dob + recuo * k * v ** 2 - borda * 0.03 * k * (0.3 + v)
        barra = 0.012 * k * np.sin(dobras * np.pi * (u + 0.5) + fase[0] + 1.0) * (v > 0.97)
        V[j, :, 2] = z + barra
    F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(nz - 1) for i in range(nx - 1)]
    return _obj(nome, V.reshape(-1, 3), F)


def chao(o, z0):
    """Barra que encostaria abaixo do chão fica assentada nele."""
    for v in o.data.vertices:
        if v.co.z < z0:
            v.co.z = z0
    o.data.update()
