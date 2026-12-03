"""Monta design/telas_carregamento/index.html a partir de modelo.html, embutindo as imagens finais
(assets/sprites/carregamento/*.jpg) como data URIs: a página fica num arquivo só e abre em qualquer lugar."""
import base64, io, os
from PIL import Image
RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
LARGURA = 1280      # versão leve para a página; os .jpg em 1920 ficam para o jogo
D = os.path.join(RAIZ, 'design', 'telas_carregamento')
html = open(os.path.join(D, 'modelo.html'), encoding='utf-8').read()
for n in ('abertura', 'transicao', 'limbo', 'retorno'):
    im = Image.open(os.path.join(RAIZ, 'assets', 'sprites', 'carregamento', n + '.jpg')).convert('RGB')
    im = im.resize((LARGURA, LARGURA * 9 // 16), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=84, optimize=True, progressive=True); b = buf.getvalue()
    html = html.replace(f"'img/{n}.jpg'", "'data:image/jpeg;base64," + base64.b64encode(b).decode() + "'")
open(os.path.join(D, 'index.html'), 'w', encoding='utf-8').write(html)
print('ok', len(html) // 1024, 'KB')
