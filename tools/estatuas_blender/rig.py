"""Esqueleto gerado a partir dos marcos do corpo, pesos automáticos e pose por direções no mundo."""
import bpy, math, numpy as np
from mathutils import Vector, Matrix, Quaternion
import corpo

DEDOS = ['indicador', 'medio', 'anelar', 'minimo', 'polegar']


def V(a):
    return Vector((float(a[0]), float(a[1]), float(a[2])))


def criar(o):
    """Cria a armadura do corpo o (malha-base na pose A) e liga com pesos automáticos."""
    M = corpo.marcos(o)
    F, _ = corpo.dedos(o, M)
    k = M['k']
    arm = bpy.data.armatures.new(o.name + '_rig')
    rig = bpy.data.objects.new(o.name + '_rig', arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def osso(nome, h, t, pai=None, conn=False):
        b = eb.new(nome)
        b.head, b.tail = V(h), V(t)
        if pai:
            b.parent = eb[pai]
            b.use_connect = conn
        return b

    osso('pelve', M['pelve'] - np.array([0, 0, 0.08 * k]), M['pelve'])
    osso('coluna', M['pelve'], M['peito'], 'pelve', True)
    osso('peito', M['peito'], M['pesc'], 'coluna', True)
    osso('pescoco', M['pesc'], M['cab'], 'peito', True)
    osso('cabeca', M['cab'], M['topo'], 'pescoco', True)
    for lado, sx in (('L', 1), ('R', -1)):
        S = np.array([sx, 1, 1])
        g = lambda p: np.asarray(p) * S
        osso(f'clav.{lado}', g([0.03 * k, M['ombro'][1], 1.41 * k]), g(M['ombro']), 'peito')
        osso(f'braco.{lado}', g(M['ombro']), g(M['cot']), f'clav.{lado}', True)
        osso(f'antebraco.{lado}', g(M['cot']), g(M['pul']), f'braco.{lado}', True)
        knuck = np.mean([b for b, t in F[:4]], axis=0)
        osso(f'mao.{lado}', g(M['pul']), g(knuck), f'antebraco.{lado}', True)
        for nome, (b, t) in zip(DEDOS, F):
            b, t = np.asarray(b), np.asarray(t)
            fr = [0, 0.45, 0.75, 1.0] if nome != 'polegar' else [0, 0.4, 0.72, 1.0]
            pts = [b + (t - b) * f for f in fr]
            pai = f'mao.{lado}'
            for j in range(3):
                n = f'{nome}{j+1}.{lado}'
                osso(n, g(pts[j]), g(pts[j + 1]), pai, j > 0)
                pai = n
        osso(f'coxa.{lado}', g(M['quad']), g(M['joe']), 'pelve')
        osso(f'canela.{lado}', g(M['joe']), g(M['tor']), f'coxa.{lado}', True)
        osso(f'pe.{lado}', g(M['tor']), g([M['tor'][0], M['dedo'][1] * 0.6, 0.03 * k]), f'canela.{lado}', True)
    # rolos coerentes: eixo Z local de cada osso aponta para a frente (-y) do corpo
    for b in eb:
        b.align_roll(Vector((0, -1, 0)))
    bpy.ops.object.mode_set(mode='OBJECT')
    # pesos automáticos na malha de base (o multires fica antes da armadura)
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # olhos: herdam os pesos da pele em volta e deformam junto com o rosto
    for e in corpo.OLHOS.get(o.name, []):
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = e; e.select_set(True)
        m = e.modifiers.new('pesos', 'DATA_TRANSFER')
        m.object = o; m.use_vert_data = True; m.data_types_verts = {'VGROUP_WEIGHTS'}
        m.vert_mapping = 'NEAREST'
        m.layers_vgroup_select_src = 'ALL'; m.layers_vgroup_select_dst = 'NAME'
        bpy.ops.object.datalayout_transfer(modifier=m.name)
        bpy.ops.object.modifier_apply(modifier=m.name)
        a = e.modifiers.new('arm', 'ARMATURE'); a.object = rig
    return rig, M


def _upd():
    bpy.context.view_layer.update()


def mirar(rig, nome, direcao, giro=0.0):
    """Gira o osso para que aponte na direção dada (mundo = espaço da armadura), com giro em volta do eixo."""
    pb = rig.pose.bones[nome]
    _upd()
    m = pb.matrix.copy()
    atual = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
    alvo = Vector(direcao).normalized()
    q = atual.rotation_difference(alvo)
    if giro:
        q = Quaternion(alvo, math.radians(giro)) @ q
    r = q.to_matrix() @ m.to_3x3()
    nm = r.to_4x4()
    nm.translation = m.translation
    pb.matrix = nm
    _upd()


def girar(rig, nome, eixo, graus):
    """Gira o osso em volta de um eixo do mundo, sobre a cabeça do osso."""
    pb = rig.pose.bones[nome]
    _upd()
    m = pb.matrix.copy()
    r = Quaternion(Vector(eixo).normalized(), math.radians(graus)).to_matrix() @ m.to_3x3()
    nm = r.to_4x4(); nm.translation = m.translation
    pb.matrix = nm
    _upd()


def fechar_mao(rig, lado, curva, polegar=None, polegar_eixo=0.0):
    """Dobra os dedos para a palma: curva = graus por junta (número ou lista de 4); polegar = graus por junta.

    O eixo de flexão é o eixo lateral da mão (Z local, que na pose A aponta para a frente); como a palma da
    mão esquerda e a da direita olham para lados opostos, o sinal do giro troca com o lado."""
    _upd()
    sg = -1.0 if lado == 'L' else 1.0
    if not isinstance(curva, (list, tuple)):
        curva = [curva] * 4
    for i, nome in enumerate(DEDOS[:4]):
        for j in range(3):
            pb = rig.pose.bones[f'{nome}{j+1}.{lado}']
            m = pb.matrix
            d = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            z = (m.to_3x3() @ Vector((0, 0, 1)))
            eixo = (z - d * z.dot(d)).normalized()
            girar(rig, pb.name, eixo, sg * curva[i] * (1.0 if j == 0 else 1.1))
    if polegar is not None:
        for j in range(3):
            pb = rig.pose.bones[f'polegar{j+1}.{lado}']
            m = pb.matrix
            d = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
            x = (m.to_3x3() @ Vector((1, 0, 0)))
            z = (m.to_3x3() @ Vector((0, 0, 1)))
            e = x * math.cos(math.radians(polegar_eixo)) + z * math.sin(math.radians(polegar_eixo))
            eixo = (e - d * e.dot(d)).normalized()
            girar(rig, pb.name, eixo, sg * polegar * (0.6 if j == 0 else 1.0))


def posicoes(rig):
    """Cabeça e cauda (mundo) de cada osso na pose atual."""
    _upd()
    mw = rig.matrix_world
    return {pb.name: (np.array(mw @ pb.head), np.array(mw @ pb.tail)) for pb in rig.pose.bones}


def aplicar(o, rig, nivel=2):
    """Aplica multires (no nível dado) e a pose na malha; remove a armadura.
    Devolve a máscara dos vértices dos braços (para a túnica não contar os braços na silhueta)."""
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    for m in list(o.modifiers):
        if m.type == 'MULTIRES':
            m.levels = nivel; m.render_levels = nivel
            bpy.ops.object.modifier_apply(modifier=m.name)
    for m in list(o.modifiers):
        if m.type == 'ARMATURE':
            bpy.ops.object.modifier_apply(modifier=m.name)
    # olhos: aplica a mesma deformação da pele
    for e in corpo.OLHOS.get(o.name, []):
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = e; e.select_set(True)
        for m in list(e.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        e.vertex_groups.clear()
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    n = len(o.data.vertices)
    braco = np.zeros(n)
    ids = {g.index for g in o.vertex_groups if g.name.split('.')[0].rstrip('123') in
           ('braco', 'antebraco', 'mao', 'indicador', 'medio', 'anelar', 'minimo', 'polegar')}
    for v in o.data.vertices:
        for ge in v.groups:
            if ge.group in ids:
                braco[v.index] += ge.weight
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
    bpy.data.objects.remove(rig, do_unlink=True)
    o.vertex_groups.clear()
    return braco > 0.5


def _eixos(rig, nome):
    pb = rig.pose.bones[nome]
    _upd()
    m3 = pb.matrix.to_3x3()
    return (m3 @ Vector((1, 0, 0))), (m3 @ Vector((0, 1, 0))).normalized(), (m3 @ Vector((0, 0, 1)))


def palma(rig, lado):
    """Normal da palma (para onde os dedos se dobram), no mundo."""
    x, d, z = _eixos(rig, f'mao.{lado}')
    sg = -1.0 if lado == 'L' else 1.0
    zp = (z - d * z.dot(d)).normalized()
    return (zp * sg).cross(d).normalized()


def nos(rig, lado):
    """Vetor do nó do mínimo ao nó do indicador (a linha dos nós dos dedos)."""
    _upd()
    pb = rig.pose.bones
    return (pb[f'indicador1.{lado}'].head - pb[f'minimo1.{lado}'].head).normalized()


def rolar(rig, nome, medir, alvo):
    """Gira o osso em volta do próprio eixo até o vetor medir() apontar o mais perto possível de alvo."""
    _, d, _ = _eixos(rig, nome)
    v = Vector(medir()); v = v - d * v.dot(d)
    a = Vector(alvo); a = a - d * a.dot(d)
    if v.length < 1e-6 or a.length < 1e-6:
        return
    ang = v.angle(a)
    if v.cross(a).dot(d) < 0:
        ang = -ang
    girar(rig, nome, d, math.degrees(ang))


def punho(rig, lado, k):
    """Centro do punho fechado e o eixo do cabo (do mínimo para o indicador)."""
    _upd()
    pb = rig.pose.bones
    p = palma(rig, lado)
    mcp = sum((pb[f'{d}1.{lado}'].head for d in DEDOS[:4]), Vector()) / 4
    pip = sum((pb[f'{d}2.{lado}'].head for d in DEDOS[:4]), Vector()) / 4
    c = mcp * 0.45 + pip * 0.55 + p * 0.004 * k
    return np.array(c), np.array(nos(rig, lado))


def centro_mao(rig, lado):
    _upd()
    pb = rig.pose.bones
    return np.array((pb[f'mao.{lado}'].head + pb[f'medio1.{lado}'].tail) / 2)


def ik2(rig, lado, alvo, polo):
    """Braço em dois ossos: o pulso vai até o alvo, o cotovelo aponta para o lado do polo (mundo)."""
    _upd()
    pb = rig.pose.bones
    S = pb[f'braco.{lado}'].head.copy()
    l1 = pb[f'braco.{lado}'].length; l2 = pb[f'antebraco.{lado}'].length
    A = Vector(alvo)
    d = A - S; L = min(d.length, (l1 + l2) * 0.999); d.normalize()
    a = (l1 * l1 + L * L - l2 * l2) / (2 * L)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    p = Vector(polo); p = (p - d * p.dot(d)).normalized()
    E = S + d * a + p * h
    mirar(rig, f'braco.{lado}', E - S)
    mirar(rig, f'antebraco.{lado}', S + d * L - E)
    return E
