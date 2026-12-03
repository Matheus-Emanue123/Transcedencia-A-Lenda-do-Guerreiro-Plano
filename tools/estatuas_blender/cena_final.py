"""Cena final das estátuas dos cinco deuses: cada um com a versão Íntegra e a versão em Ruínas lado a lado.

    blender -b -P tools/estatuas_blender/cena_final.py -- [nivel] [amostras] [so_salvar]

Coleções Estatuas_Deuses / Deus_0X_Nome / {Nome_Integra, Nome_Ruinas}; estúdio com fundo infinito e um trio
de luzes de área por par; câmeras por par (par, íntegra, ruína, rosto) e duas gerais (ortográfica e
panorâmica). Renderiza em design/blender/estatuas/ e salva design/blender/estatuas_deuses.blend."""
import bpy, sys, os, math, time, importlib
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from mathutils import Vector, Matrix
import cena as C, montagem as MG, materiais as MT, ruina as RU

RAIZ = os.path.normpath(os.path.join(AQUI, '..', '..'))
OUT = os.path.join(RAIZ, 'design', 'blender', 'estatuas')
BLEND = os.path.join(RAIZ, 'design', 'blender', 'estatuas_deuses.blend')
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NIVEL = int(args[0]) if len(args) > 0 else 2
AMOSTRAS = int(args[1]) if len(args) > 1 else 128
SO_SALVAR = len(args) > 2 and args[2] == 'so_salvar'
os.makedirs(OUT, exist_ok=True)

t0 = time.time()
sc = C.nova()
cols, est = C.colecoes()
rig0 = C.estudio(est)
mat_pl = MT.marmore('Plinto', tom='#d9d2c6', veio=0.4)
mat_pr = MT.marmore('Plinto_R', tom='#cfc6b8', veio=0.4, ruina=True)
rigs, cams = {}, {}


def rig_do_par(nome, centro):
    """Cópia do trio de luzes do estúdio, centrada no par, numa coleção própria."""
    cl = bpy.data.collections.new(f'Luzes_{nome}'); est.children.link(cl)
    r = bpy.data.objects.new(f'Rig_Luzes_{nome}', None); cl.objects.link(r)
    for lo in rig0.children:
        n = lo.copy(); n.data = lo.data.copy(); n.name = f'{lo.name}_{nome}'
        cl.objects.link(n); n.parent = r
    r.location = centro
    return r, cl


for i, nome in enumerate(C.DEUSES):
    D = importlib.import_module(nome.lower())
    pi, pr = C.posicao(i, False), C.posicao(i, True)
    ci, cr = cols[nome]
    print(f'==== {nome}', round(time.time() - t0))
    pecas, P = D.construir(nivel=NIVEL, quadros=50)
    T, Tr = D.transformacao(pi), D.transformacao(pr)
    MG.transformar(MG.todos(pecas), T)
    for o in MG.todos(pecas):                          # a transformação vai para a malha (texturas na escala real)
        o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)
    C.plinto(ci, pi, mat_pl, f'{nome}_Plinto')
    rp = RU.copiar(pecas, pr - pi)
    for o in D.ruinas(rp, P, Tr, cr):
        C.mover(o, cr)
    C.plinto(cr, pr, mat_pr, f'{nome}_Plinto_Ruina',
             lascas=[pr + Vector((0.92, -0.92, 0.6)), pr + Vector((-0.95, -0.9, 0.3)), pr + Vector((0.9, 0.9, 0.58))],
             canto=(nome == 'Origo'))
    for g, lst in pecas.items():
        C.mover(MG.juntar(lst, f'{nome}_{g.capitalize()}'), ci)
    centro = (pi + pr) / 2
    rigs[nome] = rig_do_par(nome, centro)
    # câmeras do par
    cc = bpy.data.collections.new(f'Cameras_{nome}'); est.children.link(cc)
    cams[nome] = [
        ('par', C.camera(cc, f'Cam_{nome}_Par', centro + Vector((0, 0, 1.9)), 13.5, alt=2.8, lente=50), 1600, 1150),
        ('integra', C.camera(cc, f'Cam_{nome}_Integra', pi + Vector((0, 0, 2.0)), 9.0, alt=2.7, az=25, lente=50), 1000, 1300),
        ('ruina', C.camera(cc, f'Cam_{nome}_Ruina', pr + Vector((0, 0, 1.9)), 9.0, alt=2.7, az=-25, lente=50), 1000, 1300),
        ('rosto', C.camera(cc, f'Cam_{nome}_Rosto', pi + Vector((0, 0, 3.0)), 3.8, alt=3.2, az=10, lente=85), 1000, 1000),
    ]
    print(f'{nome} pronto', round(time.time() - t0))

# luz do estúdio original fica só como referência (desligada)
for lo in rig0.children:
    lo.hide_render = True; lo.hide_viewport = True
geral = C.camera(est, 'Cam_Visao_Geral', Vector((0, 0, 2.2)), 30.0, alt=10.5, orto=36.0)
pano = C.camera(est, 'Cam_Panorama', Vector((-1.0, 0, 1.8)), 34.0, alt=4.2, az=-18, lente=34)
sc.camera = geral
sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('SALVO', BLEND, round(time.time() - t0))
if SO_SALVAR:
    sys.exit(0)

sc.cycles.samples = AMOSTRAS


def so_luzes(nome=None):
    for n, (r, cl) in rigs.items():
        cl.hide_render = (nome is not None and n != nome)


def render(cam, rx, ry, arq):
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.filepath = os.path.join(OUT, arq)
    bpy.ops.render.render(write_still=True)
    print('RENDER', arq, round(time.time() - t0))


for i, nome in enumerate(C.DEUSES):
    so_luzes(nome)
    for nm, cam, rx, ry in cams[nome]:
        render(cam, rx, ry, f'{i + 1:02d}_{nome.lower()}_{nm}.png')
so_luzes(None)
render(geral, 2400, 900, '00_visao_geral.png')
render(pano, 2000, 1100, '00_panorama.png')
sc.camera = geral
sc.render.resolution_x, sc.render.resolution_y = 1600, 1200
bpy.ops.wm.save_as_mainfile(filepath=BLEND)
print('FIM', round(time.time() - t0))
