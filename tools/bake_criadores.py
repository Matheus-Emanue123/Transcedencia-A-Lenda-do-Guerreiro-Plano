"""
bake_criadores.py - as estátuas dos três criadores (Adrian, João Francisco, Matheus), do Blender para o jogo.

Uso (a partir da raiz do projeto; roda DENTRO do Blender, depois de tools/guardioes_blender/criadores.py -- estatuas):
    blender -b tools/guardioes_blender/criadores_estatuas.blend -P tools/bake_criadores.py

Para cada coleção Guardiao_<nome>: todas as peças (corpo, olhos, cabelo, barba, roupa, óculos, plinto e letreiro)
recebem a cor de cada canto (o atributo pintado 'cor' onde houver, senão a Base Color do material), são
simplificadas (Decimate) em dois níveis ('hi' para a GPU, 'lo' para o software) - a cabeça perde bem menos
triângulos que o resto, para o rosto continuar reconhecível - e juntadas numa malha só com uma cor por face
-> assets/models/criador_<nome>.npz (formato de engine/model.save_npz).
Sistema do jogo: y para cima, frente da estátua em +z, origem no centro da base do plinto, em metros.
"""
import os

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'models')
PESSOAS = (('Adrian', 'adrian', -1.6), ('Joao', 'joao', 0.0), ('Matheus', 'matheus', 1.6))
FACES = {'hi': 36000, 'lo': 5000}
Z_CABECA = 0.68 + 1.40          # acima disto (plinto + pescoço) é cabeça: guarda mais detalhe
PESO_CABECA = 0.10              # peso da cabeça no Decimate do corpo (o resto do corpo tem 1)
# fatia do orçamento de triângulos de cada grupo de peças (o plinto, uma caixa, fica como está)
FATIA = {'corpo': 0.42, 'cabelo': 0.22, 'roupa': 0.29, 'miudo': 0.07}
sc = bpy.context.scene


def lin_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def malha(o, nome):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(o.matrix_world)
    n = bpy.data.objects.new(nome, me); sc.collection.objects.link(n)
    return n


def pintar_cantos(o):
    """Atributo de canto 'alb' (sRGB 0..1): a cor que o material mostraria em cada canto."""
    me = o.data
    nl = len(me.loops)
    cor = np.zeros((nl, 3), np.float32)
    mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
    ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
    canto_mat = np.repeat(mi, lt)
    lv = np.empty(nl, np.int32); me.loops.foreach_get('vertex_index', lv)
    attr = me.color_attributes.get('cor')
    pint = None
    if attr is not None:
        a = np.empty(len(attr.data) * 4, np.float32); attr.data.foreach_get('color_srgb', a)
        a = a.reshape(-1, 4)[:, :3]
        pint = a[lv] if attr.domain == 'POINT' else a
    for k, m in enumerate(me.materials):
        sel = canto_mat == k
        if not sel.any() or m is None:
            continue
        bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.use_nodes else None
        bc = bs.inputs['Base Color'] if bs else None
        if bc is not None and bc.is_linked and pint is not None:
            cor[sel] = pint[sel]
        else:
            base = lin_srgb(bc.default_value[:3] if bc else m.diffuse_color[:3])
            if bs is not None and bs.inputs['Metallic'].default_value > 0.5:
                base = np.clip(base * 1.08, 0, 1)            # metal: sem reflexo no jogo, um tom mais vivo
            cor[sel] = base
    at = me.color_attributes.new('alb', 'FLOAT_COLOR', 'CORNER')
    at.data.foreach_set('color', np.hstack([cor, np.ones((nl, 1), np.float32)]).ravel())
    for a in [a for a in me.color_attributes if a.name != 'alb']:
        me.color_attributes.remove(a)


def limpar(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()


def tris(o):
    return len(o.data.polygons)


def grupo(o):
    n = o.name.split('_', 2)[-1]
    if n.startswith('Plinto'):
        return 'plinto'
    if n.startswith('G_') and 'olho' not in n:
        return 'corpo'
    if n.split('_')[-1].split('.')[0] in ('cabelo', 'calota', 'barba'):
        return 'cabelo'
    if 'olho' in n or n.startswith('Nome') or n.split('_')[-1] in ('oculos', 'argolas', 'ouro'):
        return 'miudo'
    return 'roupa'


def area(o):
    return sum(p.area for p in o.data.polygons)


def cores_faces(o):
    """Cor de cada face da peça original (média dos cantos) e a árvore para achar a face mais próxima."""
    me = o.data
    at = me.color_attributes['alb']
    a = np.empty(len(at.data) * 4, np.float32); at.data.foreach_get('color', a)
    a = a.reshape(-1, 4)[:, :3]
    ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
    soma = np.add.reduceat(a, ls)
    cf = soma / lt[:, None]
    arv = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    return cf, arv


def decimar(o, alvo, cabeca=False):
    """Decimate. No corpo, um grupo de vértices dá peso baixo à cabeça: o Decimate colapsa primeiro onde o peso
    é alto (peso 0 nunca colapsa), então o rosto fica com bem mais triângulos que o resto."""
    if tris(o) <= alvo * 1.1:
        return
    if cabeca:
        me = o.data
        z = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', z)
        z = z.reshape(-1, 3)[:, 2]
        w = 1.0 - (1.0 - PESO_CABECA) * np.clip((z - (Z_CABECA - 0.08)) / 0.08, 0, 1)
        vg = o.vertex_groups.new(name='proteger')
        for v in np.unique(np.round(w, 3)):
            vg.add(np.nonzero(np.round(w, 3) == v)[0].tolist(), float(v), 'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    for _ in range(6):
        if tris(o) <= alvo * 1.1:
            break
        m = o.modifiers.new('dec', 'DECIMATE')
        m.ratio = max(0.002, alvo / tris(o)); m.use_collapse_triangulate = True
        if cabeca:
            m.vertex_group = 'proteger'; m.vertex_group_factor = 1.0
        bpy.ops.object.modifier_apply(modifier=m.name)


def copia(o):
    c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
    return c


def colorir(c, cf, arv):
    """A peça simplificada (sem atributo de cor: com ele o Decimate quase não colapsa) pega a cor da face
    original mais próxima do centro de cada face nova."""
    out = []
    for p in c.data.polygons:
        _, _, i, _ = arv.find_nearest(p.center)
        col = cf[i] if i is not None else (0.5, 0.5, 0.5)
        out.append(tuple(int(round(min(1.0, max(0.0, x)) * 255)) for x in col))
    return out


def pack(fs):
    return np.array([len(f) for f in fs], np.int32), np.array([i for f in fs for i in f], np.int32)


for nome, suf, cx in PESSOAS:
    col = bpy.data.collections[f'Guardiao_{nome}']
    pecas = []
    for o in col.all_objects:
        if o.type != 'MESH' or o.hide_render:
            continue
        p = malha(o, f'J_{suf}_{o.name}')
        pintar_cantos(p)
        limpar(p)
        pecas.append(p)
    info = {p.name: cores_faces(p) for p in pecas}
    g = {p.name: grupo(p) for p in pecas}
    # dentro do grupo: corpo e roupa repartem pela área, cabelo e miúdos pelo número de triângulos
    medida = {p.name: (area(p) if g[p.name] in ('corpo', 'roupa') else tris(p)) for p in pecas}
    soma = {k: sum(medida[p.name] for p in pecas if g[p.name] == k) for k in FATIA}
    niveis = {}
    for nv, alvo in FACES.items():
        V, F, C, off = [], [], [], 0
        for p in pecas:
            c = copia(p)
            for a in list(c.data.color_attributes):      # cor e UV fazem costuras que o Decimate não colapsa
                c.data.color_attributes.remove(a)
            while c.data.uv_layers:
                c.data.uv_layers.remove(c.data.uv_layers[0])
            c.vertex_groups.clear()
            for a in [a.name for a in c.data.attributes if not a.is_internal and not a.is_required]:
                c.data.attributes.remove(c.data.attributes[a])
            k = g[p.name]
            if k != 'plinto':
                decimar(c, max(12, int(alvo * FATIA[k] * medida[p.name] / soma[k])), cabeca=(k == 'corpo'))
            cols = colorir(c, *info[p.name])
            me = c.data
            vv = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', vv)
            vv = vv.reshape(-1, 3) - np.array([cx, 0.0, 0.0], np.float32)
            V.append(np.stack([vv[:, 0], vv[:, 2], -vv[:, 1]], axis=1))   # z-cima/frente -y -> y-cima/frente +z
            F += [tuple(i + off for i in q.vertices) for q in me.polygons]
            C += cols
            off += len(vv)
            if k == 'corpo':
                zc = np.array([q.center.z for q in me.polygons])
                print('     ', nv, p.name, tris(p), '->', tris(c), 'cabeça', int((zc > Z_CABECA).sum()))
            bpy.data.objects.remove(c, do_unlink=True)
        niveis[nv] = (np.vstack(V), F, C)
        print('  ', suf, nv, sum(tris(p) for p in pecas), '->', len(F))
    (v, f, c), (v2, f2, c2) = niveis['hi'], niveis['lo']
    n, fl = pack(f); n2, fl2 = pack(f2)
    np.savez_compressed(os.path.join(OUT, f'criador_{suf}.npz'), v=v, n=n, f=fl, c=np.array(c, np.uint8),
                        v2=v2, n2=n2, f2=fl2, c2=np.array(c2, np.uint8))
    print('CRIADOR', suf, len(f), len(f2), v.min(0).round(2), v.max(0).round(2))
    for p in pecas:
        bpy.data.objects.remove(p, do_unlink=True)
print('FIM')
