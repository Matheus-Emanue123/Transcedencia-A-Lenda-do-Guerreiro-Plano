"""
bake_portal_blender.py - O Portal do Limiar (Fase IX), nas duas versões, do Blender para o jogo.

Uso (a partir da raiz do projeto; roda DENTRO do Blender, depois de tools/portal_blender/portal.py):
    blender -b design/blender/portal_planicia.blend -P tools/bake_portal_blender.py

Para cada coleção Portal_Limiar / Portal_Transcendido:
  * a ESTRUTURA (degraus, colunas do templo do Limbo, viga, frontão, runas) é juntada, simplificada (Decimate)
    em dois níveis ('hi' para a GPU, 'lo' para o software) e a cor de cada face é assada no Cycles (albedo, ou a
    cor da emissão nas runas) -> assets/models/portal_<versao>.npz (formato de engine/model.save_npz);
  * as PEDRAS E CRISTAIS que flutuam em volta viram peças pequenas separadas, cada uma com o seu centro ->
    assets/models/portal_<versao>_pedras.npz (o jogo faz cada uma boiar e girar sozinha);
  * o plano de luz dentro do vão fica de fora: o jogo desenha a luz animada (scenes/fase9_camera.py).
Sistema do jogo: y para cima, frente do portal em +z, origem no centro do degrau de baixo, em metros.
"""
import os

import bmesh
import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'models')
VERSOES = (('Limiar', 'limiar', -5.5), ('Transcendido', 'transcendido', 5.5))
FACES = {'hi': 30000, 'lo': 4000}
FACES_PEDRA = 90

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = 'GPU'
except Exception as e:
    print('GPU indisponível:', e)
sc.cycles.samples = 4
sc.cycles.bake_type = 'EMIT'


def albedo_emissao():
    """Base Color (ou a cor da emissão, nos materiais que brilham) numa emissão de força 1 ligada à saída."""
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        t = m.node_tree
        bs = next((n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        out = next((n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if bs is None or out is None:
            continue
        em = t.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.0
        brilha = bs.inputs['Emission Strength'].default_value > 0
        fonte = bs.inputs['Emission Color'] if brilha else bs.inputs['Base Color']
        if fonte.is_linked:
            t.links.new(fonte.links[0].from_socket, em.inputs['Color'])
        else:
            em.inputs['Color'].default_value = fonte.default_value
        t.links.new(em.outputs[0], out.inputs['Surface'])


def malha(o, nome):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=False, depsgraph=dg)
    me.transform(o.matrix_world)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    n = bpy.data.objects.new(nome, me); sc.collection.objects.link(n)
    return n


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def decimar(o, alvo):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    for _ in range(4):
        if tris(o) <= alvo * 1.15:
            break
        m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = alvo / tris(o); m.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=m.name)


def juntar(objs, nome):
    bpy.ops.object.select_all(action='DESELECT')
    for c in objs:
        c.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    j = bpy.context.object; j.name = nome
    return j


def copia(o):
    c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
    return c


def assar(o):
    me = o.data
    at = me.color_attributes.new('albedo', 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = at
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='EMIT', target='VERTEX_COLORS')
    cor = np.empty(len(me.loops) * 4, np.float32)
    at.data.foreach_get('color_srgb', cor)
    cor = cor.reshape(-1, 4)[:, :3]
    return [tuple(int(round(min(1.0, max(0.0, x)) * 255)) for x in cor[p.loop_start:p.loop_start + p.loop_total].mean(0))
            for p in me.polygons]


def para_jogo(o, cx):
    me = o.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3) - np.array([cx, 0.0, 0.0], np.float32)
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)       # z-cima/frente -y  ->  y-cima/frente +z
    return v, [tuple(p.vertices) for p in me.polygons]


def pack(fs):
    return np.array([len(f) for f in fs], np.int32), np.array([i for f in fs for i in f], np.int32)


def solta(o):
    """Pedra ou cristal flutuante (pelo material)."""
    return any(m is not None and m.name.split('.')[0].startswith(('Pedra_', 'Cristal_')) for m in o.data.materials)


def luz(o):
    return any(m is not None and m.name.split('.')[0].startswith('Luz_') for m in o.data.materials)


albedo_emissao()
for nome, suf, cx in VERSOES:
    col = bpy.data.collections[f'Portal_{nome}']
    fixas, pedras = [], []
    for o in col.all_objects:
        if o.type != 'MESH' or o.hide_render or luz(o):
            continue
        (pedras if solta(o) else fixas).append(malha(o, f'J_{suf}_{o.name}'))
    # estrutura em dois níveis
    total = sum(tris(o) for o in fixas)
    niveis = {}
    for nv, alvo in FACES.items():
        cs = [copia(o) for o in fixas]
        for c in cs:
            decimar(c, max(12, int(tris(c) * min(1.0, alvo / total))))
        j = juntar(cs, f'J_{suf}_{nv}')
        cols = assar(j)
        v, f = para_jogo(j, cx)
        niveis[nv] = (v, f, cols)
        print('  ', suf, nv, total, '->', len(f))
        bpy.data.objects.remove(j, do_unlink=True)
    (v, f, c), (v2, f2, c2) = niveis['hi'], niveis['lo']
    n, fl = pack(f); n2, fl2 = pack(f2)
    np.savez_compressed(os.path.join(OUT, f'portal_{suf}.npz'), v=v, n=n, f=fl, c=np.array(c, np.uint8),
                        v2=v2, n2=n2, f2=fl2, c2=np.array(c2, np.uint8))
    print('PORTAL', suf, len(f), len(f2), v.min(0).round(2), v.max(0).round(2))
    # pedras soltas: uma peça por pedra, vértices relativos ao centro dela
    V, F, C, centros, off = [], [], [], [], 0
    for i, o in enumerate(pedras):
        decimar(o, FACES_PEDRA)
        cols = assar(o)
        v, f = para_jogo(o, cx)
        ctr = v.mean(0)
        V.append(v - ctr); centros.append(ctr)
        F += [tuple(k + off for k in fc) for fc in f]
        C += cols
        off += len(v)
    peca = np.concatenate([np.full(len(v), i, np.int32) for i, v in enumerate(V)])
    n, fl = pack(F)
    np.savez_compressed(os.path.join(OUT, f'portal_{suf}_pedras.npz'), v=np.vstack(V).astype(np.float32), n=n, f=fl,
                        c=np.array(C, np.uint8), peca=peca, centros=np.array(centros, np.float32))
    print('PEDRAS', suf, len(pedras), len(F))
    for o in fixas + pedras:
        bpy.data.objects.remove(o, do_unlink=True)
print('FIM')
