"""Logo de abertura flutuando sobre a área de trabalho (só o elmo, sem janela nem fundo), antes do jogo abrir.

Windows: uma janela "em camadas" (WS_EX_LAYERED) sem borda, sempre por cima e fora da barra de tarefas. O
conteúdo é passado com UpdateLayeredWindow a partir de um bitmap BGRA com alfa PRÉ-MULTIPLICADO: cada pixel
da logo tem a sua transparência, então a borda suave do elmo se mistura com o que estiver atrás (a área de
trabalho, outras janelas). O fade é o alfa constante do mesmo UpdateLayeredWindow (SourceConstantAlpha).

A janela vive numa thread própria (com o seu laço de mensagens) enquanto a principal importa e prepara o
jogo; a janela do jogo só é criada depois que a logo some (esperar()). A thread é "DPI aware": a logo sai
nítida em monitores com escala de 125%/150% sem mudar nada no resto do jogo. Fora do Windows, ou se algo
falhar, simplesmente não há logo.
"""
import os
import sys
import threading
import time

ENTRA, FICA, SAI = 0.55, 1.7, 0.55       # segundos
ALTURA = 0.40                            # altura da logo: fração da altura da tela


def _rodar(caminho, pronto):
    import ctypes
    from ctypes import wintypes as wt
    import numpy as np
    import pygame

    user32, gdi32, kernel32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
    try:                                  # só esta thread fica DPI aware (Windows 10 1607+)
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    img = pygame.image.load(caminho)
    h = max(64, int(sh * ALTURA))
    w = round(img.get_width() * h / img.get_height())
    img = pygame.transform.smoothscale(img, (w, h))          # o PNG já vem com alfa por pixel (32 bits)
    para_bytes = getattr(pygame.image, 'tobytes', None) or pygame.image.tostring
    rgba = np.frombuffer(para_bytes(img, 'RGBA'), np.uint8).reshape(h, w, 4).astype(np.uint16)
    a = rgba[..., 3:4]
    bgra = np.empty((h, w, 4), np.uint8)
    bgra[..., :3] = (rgba[..., [2, 1, 0]] * a // 255).astype(np.uint8)     # pré-multiplicado
    bgra[..., 3] = rgba[..., 3]
    buf = bgra.tobytes()

    WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    proc = WNDPROC(lambda hw, msg, wp, lp: user32.DefWindowProcW(hw, msg, wp, lp))

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [('cbSize', wt.UINT), ('style', wt.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int),
                    ('cbWndExtra', ctypes.c_int), ('hInstance', wt.HINSTANCE), ('hIcon', wt.HICON),
                    ('hCursor', wt.HANDLE), ('hbrBackground', wt.HBRUSH), ('lpszMenuName', wt.LPCWSTR),
                    ('lpszClassName', wt.LPCWSTR), ('hIconSm', wt.HICON)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG), ('biPlanes', wt.WORD),
                    ('biBitCount', wt.WORD), ('biCompression', wt.DWORD), ('biSizeImage', wt.DWORD),
                    ('biXPelsPerMeter', wt.LONG), ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD),
                    ('biClrImportant', wt.DWORD)]

    class BLENDFUNCTION(ctypes.Structure):
        _fields_ = [('BlendOp', ctypes.c_ubyte), ('BlendFlags', ctypes.c_ubyte),
                    ('SourceConstantAlpha', ctypes.c_ubyte), ('AlphaFormat', ctypes.c_ubyte)]

    hinst = kernel32.GetModuleHandleW(None)
    nome = 'TranscendenciaLogo'
    wc = WNDCLASSEXW(ctypes.sizeof(WNDCLASSEXW), 0, proc, 0, 0, hinst, None,
                     user32.LoadCursorW(None, ctypes.c_void_p(32512)), None, None, nome, None)
    user32.RegisterClassExW(ctypes.byref(wc))
    WS_EX = 0x00080000 | 0x00000008 | 0x00000080 | 0x08000000     # LAYERED | TOPMOST | TOOLWINDOW | NOACTIVATE
    x, y = (sw - w) // 2, (sh - h) // 2
    user32.CreateWindowExW.restype = wt.HWND
    hwnd = user32.CreateWindowExW(WS_EX, nome, 'Transcendência', 0x80000000, x, y, w, h, None, None, hinst, None)
    if not hwnd:
        return

    tela = user32.GetDC(None)
    mem = gdi32.CreateCompatibleDC(tela)
    bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    gdi32.CreateDIBSection.restype = wt.HBITMAP
    hbmp = gdi32.CreateDIBSection(tela, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    ctypes.memmove(bits, buf, len(buf))
    velho = gdi32.SelectObject(mem, hbmp)

    pos, tam, orig = wt.POINT(x, y), wt.SIZE(w, h), wt.POINT(0, 0)

    def mostrar(alfa):
        bl = BLENDFUNCTION(0, 0, max(0, min(255, int(alfa * 255))), 1)
        user32.UpdateLayeredWindow(hwnd, tela, ctypes.byref(pos), ctypes.byref(tam), mem, ctypes.byref(orig), 0,
                                   ctypes.byref(bl), 2)

    mostrar(0.0)
    user32.ShowWindow(hwnd, 4)                       # SW_SHOWNOACTIVATE
    msg = wt.MSG()
    t0 = time.perf_counter()
    total = ENTRA + FICA + SAI
    try:
        while True:
            t = time.perf_counter() - t0
            if t >= total:
                break
            if t < ENTRA:
                u = t / ENTRA
                a = u * u * (3 - 2 * u)
            elif t < ENTRA + FICA:
                a = 1.0
            else:
                u = (t - ENTRA - FICA) / SAI
                a = 1.0 - u * u * (3 - 2 * u)
            mostrar(a)
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            time.sleep(1 / 120)
    finally:
        user32.DestroyWindow(hwnd)
        gdi32.SelectObject(mem, velho)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, tela)
        user32.UnregisterClassW(nome, hinst)
        pronto.set()


class Splash:
    def __init__(self):
        self.pronto = threading.Event()
        self.thread = None

    def esperar(self, limite=6.0):
        """Bloqueia até a logo sumir (a janela do jogo só deve abrir depois)."""
        if self.thread is not None:
            self.pronto.wait(limite)


def iniciar():
    """Mostra a logo (sem bloquear) e devolve um Splash; chame .esperar() antes de abrir a janela do jogo."""
    s = Splash()
    if sys.platform != 'win32':
        return s
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    caminho = os.path.join(raiz, 'assets', 'sprites', 'logo.png')
    if not os.path.exists(caminho):
        return s

    def alvo():
        try:
            _rodar(caminho, s.pronto)
        except Exception as e:
            print('[Logo] sem a logo de abertura:', e)
        finally:
            s.pronto.set()
    s.thread = threading.Thread(target=alvo, name='logo', daemon=True)
    s.thread.start()
    return s
