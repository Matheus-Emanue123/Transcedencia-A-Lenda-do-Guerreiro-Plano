"""Logo do jogo sem fundo: só o elmo do Cavaleiro Plano, sem o quadrado azul nem a moldura branca.

    python tools/recortar_logo.py [logo.jpeg] [saida.png]

1) o fundo azul = os pixels da cor do azul ligados ao azul (componente conexa); 2) o elmo = a maior região
que sobra sem tocar a borda da imagem (a moldura branca toca); 3) os buracos dele são preenchidos (as fendas
do visor são escuras como o fundo); 4) numa faixa de 2 px no contorno, o alfa vem da distância de cor ao azul
e a cor é "desmisturada" do azul (o JPEG mistura os dois ali). Saída quadrada, com o elmo centralizado.
"""
import os, sys
import numpy as np, cv2
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "assets", "sprites", "src", "logo.jpeg")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "assets", "sprites", "logo.png")
I = np.asarray(Image.open(src).convert('RGB')).astype(np.float32)
navy = np.median(I[150:260, 120:220].reshape(-1, 3), axis=0)
d = np.linalg.norm(I - navy, axis=2)
# 1) o fundo azul: tudo o que tem a cor do azul E se liga ao azul (flood a partir de um ponto do fundo)
perto = (d < 40).astype(np.uint8)
n, lab = cv2.connectedComponents(perto, connectivity=4)
azul = lab == lab[200, 150]
# 2) o resto se divide em pedaços: a moldura branca (toca a borda da imagem) e o capacete (o maior do meio)
n, lab, st, _ = cv2.connectedComponentsWithStats((~azul).astype(np.uint8), connectivity=4)
H, W = azul.shape
melhor, area = 0, 0
for k in range(1, n):
    x, y, w, h, a = st[k]
    if x > 0 and y > 0 and x + w < W and y + h < H and a > area:
        melhor, area = k, a
cap = (lab == melhor).astype(np.uint8)
# 3) fecha os buracos (as fendas do visor, escuras como o fundo, ficam dentro)
cont, _ = cv2.findContours(cap, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
cheio = np.zeros_like(cap); cv2.drawContours(cheio, cont, -1, 1, -1)
# 4) borda suave: numa faixa de 2 px em volta do contorno, o alfa vem da distância de cor ao azul (o JPEG
#    mistura o capacete com o fundo ali) e a cor é "desmisturada" do azul
dentro = cv2.erode(cheio, np.ones((5, 5), np.uint8))
fora = cv2.dilate(cheio, np.ones((5, 5), np.uint8))
faixa = (fora > 0) & (dentro == 0)
alfa = cheio.astype(np.float32)
alfa[faixa] = np.clip((d[faixa] - 38) / (85 - 38), 0, 1) ** 1.5
a3 = np.maximum(alfa, 1e-3)[..., None]
C = np.where(faixa[..., None], navy + (I - navy) / a3, I)
C = np.clip(C, 0, 255)
rgba = np.dstack([C, alfa * 255]).astype(np.uint8)
ys, xs = np.nonzero(alfa > 0.02)
pad = 8
y0, y1, x0, x1 = max(0, ys.min() - pad), min(H, ys.max() + pad + 1), max(0, xs.min() - pad), min(W, xs.max() + pad + 1)
out = rgba[y0:y1, x0:x1]
# quadrado (centralizado) para ícone e tela de abertura
s = max(out.shape[:2]); q = np.zeros((s, s, 4), np.uint8)
oy, ox = (s - out.shape[0]) // 2, (s - out.shape[1]) // 2
q[oy:oy + out.shape[0], ox:ox + out.shape[1]] = out
Image.fromarray(q).save(dst)
print('navy', navy, 'recorte', out.shape, 'quadrado', s, 'buracos preenchidos', int(cheio.sum() - cap.sum()))
