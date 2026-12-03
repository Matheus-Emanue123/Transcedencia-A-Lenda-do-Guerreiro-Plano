"""
bake_estatuas_blender.py - Estátuas dos cinco deuses (íntegras e em ruínas) do Blender para o jogo.

Uso (a partir da raiz do projeto; roda DENTRO do Blender):
    blender -b design/blender/estatuas_deuses.blend -P tools/bake_estatuas_blender.py [-- origo lineia ...]

A cena (gerada por tools/estatuas_blender/cena_final.py) tem, para cada deus, as coleções <Nome>_Integra e
<Nome>_Ruinas. Para cada uma, este script:

1. copia todos os objetos da coleção já com os modificadores aplicados e junta numa malha só (o plinto entra);
2. SIMPLIFICA por colapso de arestas (modificador Decimate) em dois níveis: 'hi' (GPU) e 'lo' (software);
3. faz o BAKE DA COR: em cada material, a entrada Base Color do Principled vai para um shader de emissão e o
   Cycles assa a emissão nos cantos das faces (atributo de cor no domínio CORNER, sem UV). Assim os veios do
   mármore, a policromia, o ouro, a pátina e as fraturas viram uma cor por face (média dos três cantos);
4. leva para o sistema do jogo: y para cima, frente do deus em +z, origem no centro do plinto, em metros,
   e grava assets/models/estatua_<deus>_<integra|ruina>.npz no formato de engine/model.save_npz.
"""
import bpy, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'models')
DEUSES = ['Origo', 'Lineia', 'Croma', 'Bezia', 'Lumen']
ESPACO, PAR = 7.0, 1.55                       # posições da cena final (tools/estatuas_blender/cena.py)
FACES = {'hi': 40000, 'lo': 5000}

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
so = [a.capitalize() for a in args]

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
    """Liga a Base Color de cada Principled numa emissão de força 1 ligada à saída (só para o bake)."""
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        t = m.node_tree
        bs = next((n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        out = next((n for n in t.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None) or \
            next((n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if bs is None or out is None:
            continue
        em = t.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.0
        bc = bs.inputs['Base Color']
        if bc.is_linked:
            t.links.new(bc.links[0].from_socket, em.inputs['Color'])
        else:
            em.inputs['Color'].default_value = bc.default_value
        t.links.new(em.outputs[0], out.inputs['Surface'])


def pecas_da_colecao(col, nome):
    """Uma malha por objeto da coleção, com os modificadores aplicados, no mundo e com os vértices soldados."""
    import bmesh
    dg = bpy.context.evaluated_depsgraph_get()
    objs = []
    for o in col.all_objects:
        if o.type not in ('MESH', 'CURVE') or o.hide_render:
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=False, depsgraph=dg)
        me.transform(o.matrix_world)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)      # as booleanas deixam vértices repetidos
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)  # e faces de área zero
        bmesh.ops.triangulate(bm, faces=bm.faces)
        ruins = [e for e in bm.edges if len(e.link_faces) > 2]          # não-variedade: o Decimate não colapsa
        if ruins:
            bmesh.ops.split_edges(bm, edges=ruins)
        bm.to_mesh(me); bm.free()
        n = bpy.data.objects.new(nome + '_' + o.name, me); sc.collection.objects.link(n)
        objs.append(n)
    return objs


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def simplificar(pecas, alvo, nome):
    """Decimate (colapso de arestas) em cada peça com a mesma proporção; depois junta tudo numa malha."""
    total = sum(tris(o) for o in pecas)
    ratio = min(1.0, alvo / total)
    copias = []
    for o in pecas:
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
        bpy.ops.object.select_all(action='DESELECT')
        c.select_set(True); bpy.context.view_layer.objects.active = c
        meta = max(4, int(ratio * tris(o)))
        for _ in range(4):                 # passes repetidos: malhas de booleana às vezes param no meio
            if ratio >= 1.0 or tris(c) <= max(60, meta * 1.15):
                break
            m = c.modifiers.new('dec', 'DECIMATE'); m.ratio = meta / tris(c); m.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=m.name)
        m = c.modifiers.new('tri', 'TRIANGULATE')
        bpy.ops.object.modifier_apply(modifier=m.name)
        if tris(o) > 2000 and tris(c) > 3 * ratio * tris(o):
            print('  decimate travou em', o.name, tris(o), '->', tris(c))
        copias.append(c)
    bpy.ops.object.select_all(action='DESELECT')
    for c in copias:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copias[0]
    bpy.ops.object.join()
    j = bpy.context.object; j.name = nome
    print('  ', nome, total, '->', tris(j))
    return j


def assar(o):
    """Cor de cada canto (emissão = albedo) -> uma cor sRGB por face."""
    me = o.data
    at = me.color_attributes.new('albedo', 'BYTE_COLOR', 'CORNER')
    me.color_attributes.active_color = at
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='EMIT', target='VERTEX_COLORS')
    cor = np.empty(len(me.loops) * 4, np.float32)
    at.data.foreach_get('color_srgb', cor)
    cor = cor.reshape(-1, 4)[:, :3]
    out = []
    for p in me.polygons:
        c = cor[p.loop_start:p.loop_start + p.loop_total].mean(axis=0)
        out.append(tuple(int(round(min(1.0, max(0.0, x)) * 255)) for x in c))
    return out


def para_jogo(o, centro):
    me = o.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3) - np.array([centro[0], centro[1], 0.0], np.float32)
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], axis=1)       # Blender z-cima/frente -y  ->  jogo y-cima/frente +z
    f = [tuple(p.vertices) for p in me.polygons]
    return v, f


def pack(fs):
    return (np.array([len(f) for f in fs], np.int32), np.array([i for f in fs for i in f], np.int32))


albedo_emissao()
for i, nome in enumerate(DEUSES):
    if so and nome not in so:
        continue
    for versao, sufixo, dx in (('Integra', 'integra', -PAR), ('Ruinas', 'ruina', PAR)):
        col = bpy.data.collections[f'{nome}_{versao}']
        centro = ((i - 2) * ESPACO + dx, 0.0)
        pecas = pecas_da_colecao(col, f'J_{nome}_{versao}')
        niveis = {}
        for nv, alvo in FACES.items():
            s = simplificar(pecas, alvo, f'J_{nome}_{versao}_{nv}')
            cols = assar(s)
            v, f = para_jogo(s, centro)
            niveis[nv] = (v, f, cols)
            bpy.data.objects.remove(s, do_unlink=True)
        for o in pecas:
            bpy.data.objects.remove(o, do_unlink=True)
        (v, f, c), (v2, f2, c2) = niveis['hi'], niveis['lo']
        n, flat = pack(f); n2, flat2 = pack(f2)
        caminho = os.path.join(OUT, f'estatua_{nome.lower()}_{sufixo}.npz')
        np.savez_compressed(caminho, v=v.astype(np.float32), n=n, f=flat, c=np.array(c, np.uint8),
                            v2=v2.astype(np.float32), n2=n2, f2=flat2, c2=np.array(c2, np.uint8))
        print('ESTATUA', caminho, len(f), len(f2), v.min(axis=0).round(2), v.max(axis=0).round(2))
print('FIM')
