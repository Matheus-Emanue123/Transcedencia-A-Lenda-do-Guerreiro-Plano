"""Monta o trailer de Transcendência a partir da gravação da demo + elementos baixados (template).

python edit.py <saida.mp4> [preview]
"""
import os, sys, subprocess, math, json
import numpy as np
import cv2
import imageio_ffmpeg

os.environ['SDL_VIDEODRIVER'] = 'dummy'
import pygame
pygame.init()

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = r'C:/Users/hecla/Desktop/UFCIMG/8° Período/CG/trabalho_final_transcendencia'
FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1280, 720, 30
BAR = 66                                   # faixas pretas (formato cinema ~2.35:1 dentro do 16:9)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'trailer.mp4')
PREVIEW = len(sys.argv) > 2 and sys.argv[2] == 'preview'
SR = 44100

from shots import SHOTS, TEXTS, FLASHES, LEAKS, SFX, MUSIC, TOTAL

FONT = os.path.join(PROJ, 'assets', 'fonts', 'MedievalSharp.ttf')
_fonts = {}


def font(sz):
    if sz not in _fonts:
        _fonts[sz] = pygame.font.Font(FONT, sz)
    return _fonts[sz]


# ------------------------------------------------------------------ fontes de vídeo
class Src:
    def __init__(self, path):
        self.cap = cv2.VideoCapture(path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.pos = -10
        self.last = None

    def frame(self, t):
        i = max(0, min(self.n - 1, int(round(t * self.fps))))
        if i == self.pos and self.last is not None:
            return self.last
        if i < self.pos or i > self.pos + 90:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            self.pos = i - 1
        while self.pos < i:
            ok, f = self.cap.read()
            if not ok:
                break
            self.pos += 1
            self.last = f
        if self.last is None:
            self.last = np.zeros((H, W, 3), np.uint8)
        if self.last.shape[1] != W:
            self.last = cv2.resize(self.last, (W, H), interpolation=cv2.INTER_AREA)
        return self.last


_srcs = {}


def src(name):
    if name not in _srcs:
        p = name if os.path.isabs(name) else os.path.join(HERE, name)
        _srcs[name] = Src(p)
    return _srcs[name]


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ------------------------------------------------------------------ efeitos
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = 1.0 - 0.42 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.3
VIG = np.clip(VIG, 0.35, 1.0)[..., None]


def kenburns(img, k, z0, z1, cx, cy, dx=0.0, dy=0.0):
    z = z0 + (z1 - z0) * k
    if abs(z - 1.0) < 1e-3 and dx == 0 and dy == 0:
        return img
    px, py = cx * W + dx * k * W, cy * H + dy * k * H
    M = np.float32([[z, 0, W / 2 - z * px], [0, z, H / 2 - z * py]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def grade(f, g):
    """f float32 0..1 BGR. Contraste em S, saturação, tom (sombras frias/realces quentes) e vinheta."""
    sat = g.get('sat', 1.08)
    lum = (f[..., :1] * 0.114 + f[..., 1:2] * 0.587 + f[..., 2:3] * 0.299)
    f = lum + (f - lum) * sat
    c = g.get('con', 0.18)
    f = np.clip(f, 0, 1)
    f = f * (1 - c) + c * (f * f * (3 - 2 * f))
    f = f * g.get('exp', 1.0)
    tint = g.get('tint', (1.0, 1.0, 1.0))
    f = f * np.float32(tint)
    f = f * VIG
    return f


def screen(a, b, k=1.0):
    return 1 - (1 - a) * (1 - b * k)


def text_surface(msg, sz, col, glow=None):
    f = font(sz)
    s = f.render(msg, True, col)
    w, h = s.get_size()
    pad = 56
    out = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
    if glow:
        g = f.render(msg, True, glow)
        small = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
        small.blit(g, (pad, pad))
        for sc in (0.12, 0.25):
            t = pygame.transform.smoothscale(small, (max(1, int(small.get_width() * sc)), max(1, int(small.get_height() * sc))))
            t = pygame.transform.smoothscale(t, small.get_size())
            out.blit(t, (0, 0))
    sh = f.render(msg, True, (0, 0, 0))
    sh.set_alpha(160)
    out.blit(sh, (pad + 3, pad + 3))
    out.blit(s, (pad, pad))
    return out


_tcache = {}


def text_rgba(msg, sz, col, glow):
    key = (msg, sz, col, glow)
    if key not in _tcache:
        s = text_surface(msg, sz, col, glow)
        rgb = pygame.surfarray.array3d(s).transpose(1, 0, 2)[..., ::-1].astype(np.float32) / 255
        a = pygame.surfarray.array_alpha(s).T.astype(np.float32)[..., None] / 255
        sh = cv2.GaussianBlur(cv2.dilate(a[..., 0], np.ones((9, 25), np.float32)), (0, 0), 16)
        sh = np.clip(sh * 1.6, 0, 1)[..., None]
        _tcache[key] = (rgb, a, sh)
    return _tcache[key]


def put_text(f, item, t):
    t0, t1 = item['t0'], item['t1']
    if not (t0 <= t < t1):
        return f
    fi, fo = item.get('fade', 0.45), item.get('fade_out', 0.45)
    a = min(ease((t - t0) / fi), ease((t1 - t) / fo))
    rgb, al, shd = text_rgba(item['msg'], item.get('size', 48), item.get('col', (235, 222, 190)), item.get('glow'))
    zs = item.get('zoom', 0.04)
    sc = 1.0 + zs * ((t - t0) / (t1 - t0) - 0.5)
    if abs(sc - 1) > 1e-3:
        h0, w0 = al.shape[:2]
        nw, nh = int(w0 * sc), int(h0 * sc)
        rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
        al = cv2.resize(al[..., 0], (nw, nh), interpolation=cv2.INTER_LINEAR)[..., None]
        shd = cv2.resize(shd[..., 0], (nw, nh), interpolation=cv2.INTER_LINEAR)[..., None]
    h0, w0 = al.shape[:2]
    cx, cy = item.get('pos', (0.5, 0.5))
    x0, y0 = int(cx * W - w0 / 2), int(cy * H - h0 / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w0), min(H, y0 + h0)
    if xa >= xb or ya >= yb:
        return f
    sub = f[ya:yb, xa:xb]
    A = al[ya - y0:yb - y0, xa - x0:xb - x0] * a
    sub *= 1 - shd[ya - y0:yb - y0, xa - x0:xb - x0] * a * item.get('back', 0.6)
    if item.get('add'):
        sub[:] = screen(sub, rgb[ya - y0:yb - y0, xa - x0:xb - x0] * A)
    else:
        sub[:] = sub * (1 - A) + rgb[ya - y0:yb - y0, xa - x0:xb - x0] * A
    return f


def shot_frame(sh, t):
    """Quadro de um plano no instante t (do trailer)."""
    k = (t - sh['t0']) / max(1e-6, sh['t1'] - sh['t0'])
    if sh.get('card'):
        f = np.zeros((H, W, 3), np.float32)
        return f
    s = src(sh['src'])
    tt = sh['in'] + (t - sh['t0']) * sh.get('speed', 1.0)
    img = s.frame(tt)
    kb = sh.get('kb', (1.0, 1.06, 0.5, 0.5))
    img = kenburns(img, k, *kb)
    f = img.astype(np.float32) / 255
    f = grade(f, sh.get('grade', {}))
    return f


# ------------------------------------------------------------------ áudio
def load_audio(path, af=None):
    p = path if os.path.isabs(path) else os.path.join(HERE, path)
    cmd = [FF, '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def build_audio(path):
    n = int(TOTAL * SR) + SR
    mix = np.zeros((n, 2), np.float32)
    for m in MUSIC:                          # trechos da música, com fade de entrada/saída
        a = load_audio(m['file'])
        seg = a[int(m['in'] * SR):int(m['out'] * SR)].copy()
        fi, fo = int(m.get('fi', 0.05) * SR), int(m.get('fo', 0.05) * SR)
        if fi:
            seg[:fi] *= np.linspace(0, 1, fi)[:, None]
        if fo:
            seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
        seg *= m.get('gain', 1.0)
        o = int(m['at'] * SR)
        seg = seg[:max(0, n - o)]
        mix[o:o + len(seg)] += seg
    for s in SFX:
        a = load_audio(s['file'], s.get('af')) * s.get('gain', 1.0)
        if s.get('len'):
            reps = int(s['len'] * SR / len(a)) + 1
            a = np.tile(a, (reps, 1))[:int(s['len'] * SR)]
        if s.get('fi'):
            k = min(len(a), int(s['fi'] * SR))
            a[:k] *= np.linspace(0, 1, k)[:, None]
        o = int((s['at'] - s.get('peak', 0.0)) * SR)
        if o < 0:
            a = a[-o:]; o = 0
        a = a[:max(0, n - o)]
        if s.get('fo'):
            k = int(s['fo'] * SR); k = min(k, len(a))
            a[-k:] *= np.linspace(1, 0, k)[:, None]
        mix[o:o + len(a)] += a
    mix = mix[:int(TOTAL * SR)]
    pk = np.abs(mix).max()
    mix = np.tanh(mix / max(pk, 1e-6) * 1.4) / np.tanh(1.4) * 0.92         # limitador suave
    end = int(1.5 * SR)
    mix[-end:] *= np.linspace(1, 0, end)[:, None]
    raw = (mix * 32767).astype(np.int16)
    import wave
    w = wave.open(path, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(raw.tobytes()); w.close()


# ------------------------------------------------------------------ render
def main():
    wav = os.path.join(HERE, 'trailer_audio.wav')
    build_audio(wav)
    nfr = int(TOTAL * FPS)
    step = 1
    sz = (W, H)
    p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast' if PREVIEW else 'slow',
                          '-crf', '24' if PREVIEW else '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k',
                          '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    leak_src = {}
    grain = np.random.default_rng(1).normal(0, 1, (8, H // 2, W // 2)).astype(np.float32)
    for fi in range(0, nfr, step):
        t = fi / FPS
        act = [s for s in SHOTS if s['t0'] - s.get('xf', 0) <= t < s['t1']]
        if not act:
            f = np.zeros((H, W, 3), np.float32)
        else:
            f = shot_frame(act[-1], t) if act[-1]['t0'] <= t or len(act) == 1 else None
            if len(act) > 1:                                   # fusão entre planos
                a, b = act[-2], act[-1]
                if t < b['t0']:
                    k = ease((t - (b['t0'] - b['xf'])) / b['xf'])
                    f = shot_frame(a, t) * (1 - k) + shot_frame(b, t) * k
            if f is None:
                f = shot_frame(act[-1], t)
            sh = act[-1]
            # fade de/para preto
            fin, fout = sh.get('fin', 0), sh.get('fout', 0)
            if fin and t < sh['t0'] + fin:
                f = f * ease((t - sh['t0']) / fin)
            if fout and t > sh['t1'] - fout:
                f = f * ease((sh['t1'] - t) / fout)
        for L in LEAKS:                                         # overlays de luz (modo screen)
            if L['t0'] <= t < L['t1']:
                s = leak_src.setdefault(L['src'], src(L['src']))
                img = s.frame(L.get('in', 0) + (t - L['t0']) * L.get('speed', 1.0)).astype(np.float32) / 255
                k = min(ease((t - L['t0']) / L.get('fade', 0.3)), ease((L['t1'] - t) / L.get('fade', 0.3))) * L.get('k', 0.8)
                f = screen(f, img, k)
        for fl in FLASHES:                                      # clarões brancos nos cortes
            d = t - fl['t']
            if 0 <= d < fl.get('dur', 0.35):
                f = screen(f, np.float32(fl.get('col', (1, 1, 1))), (1 - d / fl.get('dur', 0.35)) ** 2 * fl.get('k', 0.9))
        g = grain[fi % 8]
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_NEAREST)[..., None]
        f = f + g * 0.018
        f[:BAR] = 0
        f[H - BAR:] = 0
        for item in TEXTS:
            f = put_text(f, item, t)
        out = (np.clip(f, 0, 1) * 255).astype(np.uint8)
        p.stdin.write(out.tobytes())
        if fi % 300 == 0:
            print(f'{t:5.1f}s / {TOTAL:.0f}s', flush=True)
    p.stdin.close(); p.wait()
    print('OK', OUT)


if __name__ == '__main__':
    main()
