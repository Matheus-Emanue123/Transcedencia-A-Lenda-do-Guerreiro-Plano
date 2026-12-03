"""Pós-processamento das telas de carregamento: render cru do Blender -> quadro pintado.

    python tools/telas_carregamento/pos.py [nome ...] [--previa]

Etapas (numpy + OpenCV, em ponto flutuante linear-ish):
1. pintura: filtro de Kuwahara (média do quadrante de menor variância), que achata as texturas em pinceladas
   e mantém as bordas, em duas escalas misturadas;
2. raios de luz: desfoque radial das áreas claras a partir da posição do sol (crepusculares);
3. gradação: curva em S, sombras puxadas para um tom e altas luzes para outro, saturação;
4. brilho (bloom), vinheta e grão de tela.
"""
import os, sys
import numpy as np
import cv2

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
DIR = os.path.join(RAIZ, 'assets', 'sprites', 'carregamento')
CRU = os.path.join(DIR, 'cru')

# parâmetros por tela
TELAS = {
    'abertura': dict(raio=(3, 6), sol=(0.70, 0.36), raios=0.35, sombra=(0.10, 0.12, 0.16), luz=(1.0, 0.86, 0.66),
                     sat=0.85, contraste=0.30, vinheta=0.55, bloom=0.30),
    'transicao': dict(raio=(3, 6), sol=(0.50, 0.40), raios=0.55, sombra=(0.08, 0.10, 0.16), luz=(1.0, 0.90, 0.72),
                      sat=0.85, contraste=0.30, vinheta=0.60, bloom=0.40),
    'limbo': dict(raio=(3, 6), sol=(0.50, 0.18), raios=0.30, sombra=(0.06, 0.02, 0.14), luz=(1.0, 0.90, 0.96),
                  sat=1.05, contraste=0.45, vinheta=0.70, bloom=0.40),
    'retorno': dict(raio=(3, 6), sol=(0.86, 0.45), raios=0.35, sombra=(0.12, 0.12, 0.10), luz=(1.0, 0.84, 0.62),
                    sat=0.88, contraste=0.28, vinheta=0.50, bloom=0.30),
}


def kuwahara(img, r, setores=8, q=8.0):
    """Kuwahara generalizado (Papari et al.): 8 setores circulares com peso gaussiano; cada setor contribui
    com peso 1/var^q, o que dá pinceladas suaves sem os blocos do Kuwahara de caixa."""
    k = 2 * r + 1
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    ang = np.arctan2(y, x); g = np.exp(-(x * x + y * y) / (2 * (r / 2.0) ** 2))
    g[(x * x + y * y) > r * r] = 0
    lum = img @ np.array([0.299, 0.587, 0.114], np.float32)
    num = np.zeros_like(img); den = np.zeros(lum.shape, np.float32)
    for i in range(setores):
        a0 = -np.pi + i * 2 * np.pi / setores
        d = np.angle(np.exp(1j * (ang - a0 - np.pi / setores)))
        w = g * np.clip(1 - np.abs(d) / (np.pi / setores * 1.15), 0, 1)
        w[r, r] = g[r, r]
        w /= w.sum()
        m = cv2.filter2D(img, -1, w, borderType=cv2.BORDER_REFLECT)
        ml = cv2.filter2D(lum, -1, w, borderType=cv2.BORDER_REFLECT)
        m2 = cv2.filter2D(lum * lum, -1, w, borderType=cv2.BORDER_REFLECT)
        var = np.maximum(m2 - ml * ml, 0) * 400 + 1e-4
        wt = 1.0 / (1.0 + var ** (q / 2))
        num += m * wt[..., None]; den += wt
    return num / den[..., None]


def raios(img, centro, forca, passos=48):
    """Raios crepusculares: desfoque radial (zoom) da máscara de altas luzes a partir do sol."""
    h, w = img.shape[:2]
    lum = img.max(axis=2)
    mask = np.clip((lum - 0.72) / 0.28, 0, 1)[..., None] * img
    cx, cy = centro[0] * w, centro[1] * h
    acc = np.zeros_like(img)
    peq = cv2.resize(mask, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    acc = np.zeros_like(peq)
    for i in range(passos):
        s = 1.0 - 0.5 * i / passos
        M = np.float32([[s, 0, (1 - s) * cx / 2], [0, s, (1 - s) * cy / 2]])
        acc += cv2.warpAffine(peq, M, (w // 2, h // 2), borderMode=cv2.BORDER_CONSTANT) * (1 - i / passos)
    acc = cv2.resize(acc / passos * 2.2, (w, h), interpolation=cv2.INTER_LINEAR)
    return img + acc * forca


def gradacao(img, P):
    lum = (img @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    img = lum + (img - lum) * P['sat']                                   # saturação
    c = P['contraste']                                                   # curva em S suave
    img = np.clip(img, 0, 1.5)
    s = img / (1 + img * 0.0)
    img = s + c * (s - 0.5) * (1 - np.abs(2 * np.clip(s, 0, 1) - 1)) * 0.9
    lum = np.clip((img @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None], 0, 1)
    sombra, luz = np.array(P['sombra'], np.float32), np.array(P['luz'], np.float32)
    img = img * (lum * luz + (1 - lum) * 1.0) + (1 - lum) ** 3 * sombra * 0.6   # tons divididos
    return img


def bloom(img, forca):
    h, w = img.shape[:2]
    alto = np.clip(img - 0.75, 0, None)
    b = cv2.GaussianBlur(cv2.resize(alto, (w // 4, h // 4)), (0, 0), 12)
    b = cv2.resize(b, (w, h))
    return img + b * forca * 2.0


def vinheta(img, forca):
    h, w = img.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 * 0.8 + ((y - h / 2) / (h / 2)) ** 2)
    v = 1 - forca * np.clip(d - 0.45, 0, None) ** 1.6
    return img * np.clip(v, 0, 1)[..., None]


def grao(img, semente=0):
    h, w = img.shape[:2]
    r = np.random.default_rng(semente)
    g = cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 0.7)
    tela = cv2.GaussianBlur(r.normal(0, 1, (h // 3, w // 3)).astype(np.float32), (0, 0), 1.2)
    tela = cv2.resize(tela, (w, h))
    return img * (1 + 0.035 * g[..., None] + 0.03 * tela[..., None])


def processar(nome, previa=False):
    P = TELAS[nome]
    src = os.path.join(CRU, nome + ('_previa' if previa else '') + '.png')
    raw = cv2.imdecode(np.fromfile(src, np.uint8), cv2.IMREAD_UNCHANGED) if os.path.exists(src) else None
    if raw is None:
        print('sem render:', src); return
    img = (raw[..., :3][..., ::-1].astype(np.float32) / (65535.0 if raw.dtype == np.uint16 else 255.0))
    esc = img.shape[1] / 1920
    r1, r2 = max(2, int(P['raio'][0] * esc)), max(3, int(P['raio'][1] * esc))
    pint = 0.55 * kuwahara(img, r1) + 0.45 * kuwahara(img, r2)
    img = pint * 0.85 + img * 0.15
    img = raios(img, P['sol'], P['raios'])
    img = gradacao(img, P)
    img = bloom(img, P['bloom'])
    img = vinheta(img, P['vinheta'])
    img = grao(img)
    out = np.clip(img, 0, 1)
    dst = os.path.join(DIR, nome + ('_previa' if previa else '') + '.jpg')
    cv2.imencode('.jpg', (out[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(dst)
    print('ok', dst)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    for n in (args or list(TELAS)):
        processar(n, '--previa' in sys.argv)
