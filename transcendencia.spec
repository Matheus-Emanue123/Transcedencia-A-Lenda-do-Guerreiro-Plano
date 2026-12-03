# Executável do jogo (Windows), com PyInstaller 6:
#
#     python -m PyInstaller transcendencia.spec --noconfirm
#
# Saída: dist/Transcendencia/Transcendencia.exe (+ a pasta _internal com o Python, as bibliotecas e os assets).
# Os assets vão quase todos; ficam de fora só as FONTES de trabalho, que o jogo não lê (modelos .glb/.blend em
# assets/models/src, gravações cruas em assets/sfx_fontes, a logo original em assets/sprites/src).
import os
from PyInstaller.utils.hooks import collect_submodules

RAIZ = os.path.abspath(SPECPATH)
FORA = {os.path.join('assets', 'models', 'src'), os.path.join('assets', 'sfx_fontes'),
        os.path.join('assets', 'sprites', 'src')}

dados = []
for pasta, subs, arqs in os.walk(os.path.join(RAIZ, 'assets')):
    rel = os.path.relpath(pasta, RAIZ)
    if any(rel == f or rel.startswith(f + os.sep) for f in FORA):
        subs[:] = []
        continue
    for a in arqs:
        dados.append((os.path.join(pasta, a), rel))

ocultos = (collect_submodules('scenes') + collect_submodules('engine') + collect_submodules('glcontext') +
           collect_submodules('OpenGL.platform') + collect_submodules('OpenGL.arrays') + ['moderngl'])

a = Analysis(
    [os.path.join(RAIZ, 'main.py')],
    pathex=[RAIZ],
    datas=dados,
    hiddenimports=ocultos,
    excludes=['tkinter', 'scipy', 'cv2', 'PIL', 'matplotlib', 'pandas', 'IPython', 'soundfile', 'bpy', 'pytest'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='Transcendencia',
    icon=os.path.join(RAIZ, 'assets', 'sprites', 'logo.ico'),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name='Transcendencia', upx=False)
