"""
audio.py - Trilha sonora, efeitos sonoros e ambientes.

Músicas: arquivos CC0 do OpenGameArt em assets/music (a trilha evolui junto
com o mundo: chiptune 8-bit -> medieval acústico -> orquestra/coral no 3D).
Efeitos: ~100 sons CC0 (Kenney e OpenGameArt) em assets/sfx, recortados e
normalizados. Variações (nome_1, nome_2, ...) são sorteadas para não soar
repetitivo.
Ambientes: até 2 camadas em loop por cena (pássaros, rio, vento, fogo...).
Alguns bipes 8-bit (pixels da Fase I, fanfarra final) são sintetizados com
numpy: onda quadrada/triangular/ruído + envelope exponencial.
"""
import math
import os
import random
import re
import time

import numpy as np
import pygame

from .assets import ASSETS

SR = 44100
MUSIC_DIR = os.path.join(ASSETS, 'music')
SFX_DIR = os.path.join(ASSETS, 'sfx')
MUSIC_VOL = 0.40
SFX_VOL = 0.70
AMB_VOL = 0.55

# volume relativo por som (os demais usam 1.0)
VOL = {
    'ui_hover': 0.35, 'ui_type': 0.30, 'ui_scroll': 0.45, 'page': 0.55, 'pixel': 0.6, 'pixel2': 0.6,
    'step_grass': 0.45, 'step_stone': 0.40, 'gong': 0.55, 'wings': 0.9, 'hum_rotate': 0.5,
    # montagem das estátuas do Limbo: precisam aparecer por cima da música
    'estatua_moer': 1.4, 'estatua_encaixe': 1.5, 'estatua_erguer': 1.5, 'estatua_ressoa': 1.3, 'pedra_assenta': 1.5,
    'estatua_encaixe_longe': 1.5, 'pedra_assenta_longe': 1.6,
}
# intervalo mínimo entre repetições do mesmo som (evita "metralhadora" de cliques)
THROTTLE = {'ui_scroll': 0.045, 'ui_type': 0.035, 'ui_hover': 0.05, 'pixel': 0.02, 'pixel2': 0.04,
            'ui_error': 0.15, 'step_grass': 0.12, 'step_stone': 0.12,
            # batalha contra Vorax: magias e impactos que podem disparar em rajada
            'sp_star': 0.09, 'sp_missile': 0.06, 'sp_hit': 0.05, 'vx_fire_hit': 0.07, 'vx_meteor': 0.05,
            'vx_stomp': 0.1, 'vx_grunt': 0.25, 'vx_growl': 0.3, 'sp_shield': 0.15,
            'estatua_encaixe': 0.06, 'pedra_assenta': 0.07, 'estatua_encaixe_longe': 0.06, 'pedra_assenta_longe': 0.07}   # pedaços das estátuas do Limbo chegando em rajada


# --------------------------------------------------------------------------
# Síntese 8-bit
# --------------------------------------------------------------------------
def _wave(kind, freq, t):
    ph = 2 * np.pi * np.cumsum(freq) / SR
    if kind == 'square':
        return np.sign(np.sin(ph)) * 0.6
    if kind == 'tri':
        return 2 / np.pi * np.arcsin(np.sin(ph))
    if kind == 'saw':
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    if kind == 'noise':
        return np.random.default_rng(1).uniform(-1, 1, len(t))
    return np.sin(ph)


def tone(freq, dur, kind='square', vol=0.5, decay=6.0, sweep=1.0, attack=0.005):
    """Uma nota: frequência inicial com varredura multiplicativa até freq*sweep."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = freq * np.power(sweep, t / max(dur, 1e-6))
    x = _wave(kind, f, t)
    env = np.exp(-decay * t) * np.clip(t / attack, 0, 1)
    env[-min(200, n):] *= np.linspace(1, 0, min(200, n))
    return x * env * vol


def seq(*parts):
    return np.concatenate(parts)


def note(n):
    """Número MIDI -> frequência (A4 = 69 = 440 Hz)."""
    return 440.0 * 2 ** ((n - 69) / 12)


TICKS = 12            # tiques dos controles deslizantes: um tom por faixa de valor


def build_synth():
    d = {
        'pixel': tone(660, 0.03, 'square', 0.12, 60),
        'pixel2': tone(990, 0.03, 'square', 0.12, 60),
        'victory': seq(*[tone(note(n), 0.14, 'square', 0.3, 6) for n in (67, 72, 76, 79, 76, 79)],
                       tone(note(84), 0.8, 'square', 0.3, 3)),
    }
    # tique de controle deslizante: senoide curta (25 ms) e suave, com um pouco da oitava acima para soar
    # como um clique de madeira; o tom sobe com o valor (de 660 Hz a ~1320 Hz)
    for i in range(TICKS):
        f = 660.0 * 2 ** (i / (TICKS - 1))
        d[f'tick{i}'] = tone(f, 0.025, 'sine', 0.22, 140, attack=0.002) + tone(2 * f, 0.025, 'sine', 0.05, 200, attack=0.002)
    return d


# --------------------------------------------------------------------------
class Audio:
    MUSIC = {
        'menu': 'menu.mp3', 'fase1': 'fase1.mp3', 'fase2': 'fase2.mp3', 'fase3': 'fase3.mp3',
        'fase4': 'fase4.mp3', 'fase6': 'fase6.mp3', 'fase7': 'fase7.ogg', 'fase9': 'fase9.mp3',
        'boss': 'boss.wav', 'ending': 'ending.mp3', 'limbo': 'limbo.mp3',
        'abertura': 'abertura.ogg',      # Trevor Lentz - 'Of Stone (Strings Loop)' (CC-BY 4.0)
    }

    def __init__(self):
        self.ok = False
        self.muted = False
        self.current = None
        self.style = 'medieval'          # estilo dos jingles: '8bit' (Fases I-II) ou 'medieval'
        self.groups = {}
        self.last = {}
        self.last_pick = {}
        self.amb_names = []
        self.loop_name = None
        # volumes ajustáveis pelo jogador (0..1), multiplicam os volumes-base acima
        self.vol = {'master': 1.0, 'music': 1.0, 'sfx': 1.0, 'amb': 1.0}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(32)
            pygame.mixer.set_reserved(8)          # 0, 1 = ambiente   2 = loop contínuo   3-7 = fontes no mundo
            self.ok = True
        except Exception:
            return
        self.amb_ch = [pygame.mixer.Channel(0), pygame.mixer.Channel(1)]
        self.loop_ch = pygame.mixer.Channel(2)
        self.pos_free = [pygame.mixer.Channel(i) for i in (3, 4, 5, 6, 7)]
        self.pos_ch, self.pos_on = {}, {}
        self._load_files()
        self._load_synth()

    def _add(self, name, snd):
        base = re.sub(r'_\d+$', '', name)
        self.groups.setdefault(base, []).append(snd)
        if base != name:
            self.groups.setdefault(name, []).append(snd)

    def _load_files(self):
        if not os.path.isdir(SFX_DIR):
            return
        for f in sorted(os.listdir(SFX_DIR)):
            name, ext = os.path.splitext(f)
            if ext.lower() in ('.wav', '.ogg', '.mp3'):
                try:
                    self._add(name, pygame.mixer.Sound(os.path.join(SFX_DIR, f)))
                except Exception:
                    pass

    def _load_synth(self):
        _, _, ch = pygame.mixer.get_init()
        for name, x in build_synth().items():
            a = (np.clip(x, -1, 1) * 32767).astype(np.int16)
            if ch == 2:
                a = np.ascontiguousarray(np.column_stack([a, a]))
            try:
                self._add(name, pygame.sndarray.make_sound(a))
            except Exception:
                pass

    # ----------------------------------------------------------------- volumes
    def music_vol(self):
        return 0.0 if self.muted else MUSIC_VOL * self.vol['master'] * self.vol['music']

    def sfx_vol(self):
        return 0.0 if self.muted else SFX_VOL * self.vol['master'] * self.vol['sfx']

    def amb_vol(self):
        return 0.0 if self.muted else AMB_VOL * self.vol['master'] * self.vol['amb']

    def set_volumes(self, **kw):
        """Atualiza os volumes (master, music, sfx, amb; 0..1) e aplica na hora no que está tocando."""
        for k, v in kw.items():
            if k in self.vol:
                self.vol[k] = max(0.0, min(1.0, float(v)))
        self._apply()

    def _apply(self):
        if not self.ok:
            return
        pygame.mixer.music.set_volume(self.music_vol() * getattr(self, 'duck_k', 1.0))
        for ch in self.amb_ch:
            ch.set_volume(self.amb_vol())
        if self.loop_name:
            self.loop_ch.set_volume(self.sfx_vol() * VOL.get(self.loop_name, 1.0) * getattr(self, 'loop_k', 1.0))

    # --------------------------------------------------------------- segurar
    def segurar(self):
        """Tela de carregamento: a cena seguinte é montada por trás e, ao ser montada, já pede a música, o
        ambiente e alguns efeitos (o gongo de entrada). Enquanto segura, nada disso toca: os pedidos ficam
        guardados e soltar() os toca quando a cena aparece. A música que vinha tocando sai em fade."""
        self.preso = True
        self.pend_musica = None
        self.pend_amb = None
        self.pend_sfx = []
        if self.ok:
            pygame.mixer.music.fadeout(600)
            for ch in self.amb_ch:
                ch.fadeout(600)
        self.current = None
        self.amb_names = []

    def soltar(self, tocar=True):
        """Fim do carregamento: toca o que a cena pediu enquanto estava segurado (tocar=False descarta)."""
        if not getattr(self, 'preso', False):
            return
        self.preso = False
        musica, amb, sfx = self.pend_musica, self.pend_amb, self.pend_sfx
        self.pend_musica, self.pend_amb, self.pend_sfx = None, None, []
        if not tocar:
            return
        if musica:
            self.music(musica)
        if amb is not None:
            self.ambience(amb)
        for name, vol in sfx[-4:]:
            self.play(name, vol)

    # ------------------------------------------------------------------ música
    def music(self, name):
        if getattr(self, 'preso', False):
            self.pend_musica = name
            return
        if not self.ok or name == self.current:
            return
        self.current = name
        self.duck_k = 1.0                       # música nova começa sem abaixamento
        try:
            pygame.mixer.music.fadeout(400)
            pygame.mixer.music.load(os.path.join(MUSIC_DIR, self.MUSIC.get(name, '')))
            pygame.mixer.music.set_volume(self.music_vol())
            pygame.mixer.music.play(-1, fade_ms=1200)
        except Exception:
            pass

    def duck(self, k):
        """Abaixa a música para k (0..1) do volume normal - usado para os sussurros dos altares
        aparecerem por cima da trilha. Só mexe no mixer quando o valor muda de verdade."""
        k = max(0.0, min(1.0, k))
        if not self.ok or abs(k - getattr(self, 'duck_k', 1.0)) < 0.01:
            return
        self.duck_k = k
        pygame.mixer.music.set_volume(self.music_vol() * k)

    # ----------------------------------------------------------------- efeitos
    def play(self, name, vol=1.0):
        if getattr(self, 'preso', False):
            self.pend_sfx.append((name, vol))
            return None
        if not self.ok or self.muted or self.sfx_vol() <= 0:
            return None
        grp = self.groups.get(name)
        if not grp:
            return None
        now = time.perf_counter()
        if now - self.last.get(name, -9.0) < THROTTLE.get(name, 0.0):
            return None
        self.last[name] = now
        idx = random.randrange(len(grp))
        if len(grp) > 1 and idx == self.last_pick.get(name):
            idx = (idx + 1) % len(grp)
        self.last_pick[name] = idx
        snd = grp[idx]
        base = re.sub(r'_\d+$', '', name)
        snd.set_volume(max(0.0, min(1.0, self.sfx_vol() * VOL.get(base, 1.0) * vol)))
        return snd.play()

    def play_pan(self, name, vol=1.0, pan=0.0):
        """Toca com panorama estéreo (pan -1 = esquerda .. 1 = direita), lei de potência constante com o centro
        no volume cheio: o som sai do lado de onde a coisa está."""
        ch = self.play(name, vol)
        if ch is not None:
            a = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4
            ch.set_volume(min(1.0, math.cos(a) * math.sqrt(2)), min(1.0, math.sin(a) * math.sqrt(2)))
        return ch

    def ok_jingle(self):
        self.play('jingle_ok8' if self.style == '8bit' else 'jingle_ok')

    def fail_jingle(self):
        self.play('jingle_fail8' if self.style == '8bit' else 'jingle_fail')

    def win_jingle(self):
        self.play('jingle_win8' if self.style == '8bit' else 'jingle_win')

    # ---------------------------------------------------------------- ambiente
    def ambience(self, names):
        """Define até 2 camadas de som ambiente em loop (com fade)."""
        names = list(names or [])[:2]
        if getattr(self, 'preso', False):
            self.pend_amb = names
            return
        if not self.ok or names == self.amb_names:
            return
        self.amb_names = names
        for ch in self.amb_ch:
            ch.fadeout(800)
        for i, n in enumerate(names):
            grp = self.groups.get(n)
            if grp:
                self.amb_ch[i].set_volume(self.amb_vol())
                self.amb_ch[i].play(grp[0], loops=-1, fade_ms=1500)

    def loop(self, name, on, vol=1.0):
        """Som contínuo enquanto 'on' for verdadeiro (ex.: zumbido ao girar o cristal)."""
        if not self.ok or getattr(self, 'preso', False):
            return
        if on and not self.muted and name in self.groups:
            if self.loop_name != name:
                self.loop_ch.play(self.groups[name][0], loops=-1, fade_ms=150)
                self.loop_name = name
            self.loop_k = vol
            self.loop_ch.set_volume(self.sfx_vol() * VOL.get(name, 1.0) * vol)
        elif self.loop_name:
            self.loop_ch.fadeout(250)
            self.loop_name = None

    def positional(self, name, vol, pan=0.0):
        """Som de uma fonte no mundo 3D, em loop (chafarizes, braseiros): vol (0..1) já vem atenuado pela
        distância e pan (-1 esquerda .. 1 direita) pela direção da fonte em relação à câmera. O panorama é
        feito com volumes diferentes por canal (L, R). Segue o volume de 'Ambiente' das Configurações."""
        if not self.ok or name not in self.groups or getattr(self, 'preso', False):
            return
        v = self.amb_vol() * max(0.0, min(1.0, vol))
        ch = self.pos_ch.get(name)
        if v < 0.003:
            if ch is not None and self.pos_on.get(name):
                ch.fadeout(400)
                self.pos_on[name] = False
            return
        if ch is None:
            if not self.pos_free:
                return
            ch = self.pos_ch[name] = self.pos_free.pop(0)
        if not self.pos_on.get(name):
            ch.play(self.groups[name][0], loops=-1, fade_ms=500)
            self.pos_on[name] = True
        pan = max(-1.0, min(1.0, pan))
        ch.set_volume(v * min(1.0, 1.0 - pan), v * min(1.0, 1.0 + pan))

    def stop_positional(self):
        if self.ok:
            for name, ch in self.pos_ch.items():
                ch.fadeout(300)
                self.pos_on[name] = False

    def stop_loop(self):
        if self.ok:
            self.loop_ch.stop()
            self.loop_name = None

    def toggle_mute(self):
        self.muted = not self.muted
        if self.ok:
            self._apply()
            if self.muted:
                self.stop_loop()
        return self.muted


_instance = None


def get():
    global _instance
    if _instance is None:
        _instance = Audio()
    return _instance


def sfx(name, vol=1.0):
    return get().play(name, vol)


_tick_t = [0.0]


def tick(t=0.5):
    """Tique curto de ajuste (sliders, raio, distância): t em 0..1 escolhe o tom. No máximo um a cada
    40 ms - arrastando rápido, os tiques não se amontoam num zumbido."""
    now = time.perf_counter()
    if now - _tick_t[0] < 0.04:
        return None
    _tick_t[0] = now
    i = int(round(max(0.0, min(1.0, t)) * (TICKS - 1)))
    return get().play(f'tick{i}', 0.8)


def music(name):
    get().music(name)


def ambience(names):
    get().ambience(names)
