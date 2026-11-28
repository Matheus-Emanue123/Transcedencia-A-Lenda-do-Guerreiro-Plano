"""Prepara os sons da batalha contra Vorax (magias de Volumar e vozes/golpes de Vorax).

    python tools/bake_sons_batalha.py <pasta_dos_pacotes>

A pasta deve conter os pacotes baixados do OpenGameArt, descompactados (todos CC0):
  - "150 Combat Sound Effects" (untamedpixels): https://opengameart.org/content/150-combat-sound-effects
    reúne sons CC0 de Kenney (Impact Sounds, Sci-fi Sounds), lentikula (Basic / Druid / Healing Spell Impacts,
    Sci-Fi Weapon Shots), Kronbits (200 Free SFX) e CoMiGo (Bleeps and Bloops)
  - "80 CC0 creature SFX #2" (rubberduck): https://opengameart.org/content/80-cc0-creture-sfx-2
  - "CC0 Deep Monster Roar" (trazzz123): https://opengameart.org/content/cc0-deep-monster-roar

Cada som vira WAV mono, 44,1 kHz, 16 bits: silêncio do começo/fim aparado, um fade-out curto e o volume
normalizado pelo RMS. As vozes de criatura ficam mais GRAVES (reamostragem: tocar mais devagar abaixa o tom),
para soarem como um dragão. Normalizado pelo RMS (com limite de pico). Variações do mesmo som recebem _1, _2... e o jogo sorteia entre elas
(engine/audio.py agrupa pelo prefixo)."""
import os
import sys
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'sfx')
SR = 44100

# nome no jogo -> (arquivos de origem, RMS alvo[, opções: 'pitch' < 1 deixa mais grave, 'max' corta em segundos])
MAPA = {
    # ---- magias de Volumar
    'sp_cast':      (['Wind Spell Impact 1_s07', 'Wind Spell Impact 2_s07', 'Wind Spell Impact 3_s07'], 0.10),
    'sp_hit':       (['Ice Spell Impact 1_s06', 'Ice Spell Impact 2_s06', 'Ice Spell Impact 3_s06',
                      'Ice Spell Impact 4_s06'], 0.11),
    'sp_missile':   (['Water Spell Impact 1_s06', 'Water Spell Impact 2_s06', 'Water Spell Impact 3_s06'], 0.08),
    'sp_charge':    (['Retro Charge Magic 11_s05', 'Retro Charge StereoUP 01_s05', 'Retro Charge StereoUP 12_s05'], 0.09),
    'sp_pillar':    (['Lightning Spell Impact 1_s06', 'Lightning Spell Impact 2_s06', 'Lightning Spell Impact 3_s06'],
                     0.14),
    'sp_beam':      (['Laser Beam 1_s09', 'Laser Beam 2_s09', 'Laser Beam 3_s09'], 0.12, {'max': 1.3}),
    'sp_star':      (['Healing Spell Impact 1_s08', 'Healing Spell Impact 2_s08', 'Healing Spell Impact 3_s08',
                      'Healing Spell Impact 4_s08', 'Healing Spell Impact 5_s08'], 0.07),
    'sp_prison':    (['Earth Spell Impact 1_s07', 'Earth Spell Impact 2_s07', 'Earth Spell Impact 3_s07'], 0.13),
    'sp_heal':      (['Healing Spell Impact 10_s08', 'Healing Spell Impact 12_s08'], 0.10),
    'sp_shield':    (['EMP_01_s01', 'EMP_02_s01'], 0.09),
    'sp_break':     (['BreakGlass_01_s01', 'BreakGlass_02_s01', 'BreakGlass_03_s01'], 0.14),
    # ---- Vorax
    'vx_roar_big':  (['monster_roar'], 0.16, {'max': 3.2, 'pitch': 0.9}),
    'vx_roar':      (['roar_04', 'roar_05', 'roar_06'], 0.16, {'pitch': 0.6}),
    'vx_attack':    (['attack_02', 'attack_03', 'attack_04'], 0.14, {'pitch': 0.65}),
    'vx_growl':     (['monster_08', 'monster_10', 'monster_12', 'monster_14', 'monster_16', 'monster_18'], 0.12,
                     {'pitch': 0.6}),
    'vx_grunt':     (['grunt_06', 'grunt_07', 'grunt_08', 'grunt_09'], 0.13, {'pitch': 0.6}),
    'vx_inhale':    (['breath_02'], 0.12, {'pitch': 0.55}),
    'vx_stomp':     (['stomp_01', 'impact_punch_heavy_000_48kHz_16bit_0.65s_8fb58ba7_s02',
                      'impact_punch_heavy_002_48kHz_16bit_0.46s_565485a1_s02'], 0.15),
    'vx_slash':     (['knife_slice_48kHz_16bit_0.51s_9438a1db_s03', 'knife_slice2_48kHz_16bit_0.56s_d1b73212_s03'], 0.12),
    'vx_hit':       (['impact_punch_heavy_001_48kHz_16bit_0.54s_fb104b0a_s02',
                      'impact_punch_heavy_003_48kHz_16bit_0.47s_2546df80_s02'], 0.15),
    'vx_fire_hit':  (['Fire Spell Impact 1_s06', 'Fire Spell Impact 2_s06', 'Fire Spell Impact 3_s06',
                      'Fire Spell Impact 4_s06'], 0.12),
    'vx_meteor':    (['BlastImpact_01_s01', 'BlastImpact_02_s01', 'BlastImpact_03_s01'], 0.14),
    'vx_boom':      (['low_frequency_explosion_000_48kHz_16bit_2s_84586419_s04',
                      'explosion_crunch_004_48kHz_16bit_1.98s_b6838d5c_s04'], 0.17),
    'vx_die':       (['die_01', 'die_03'], 0.15, {'pitch': 0.6}),
}


def read(path):
    if path.lower().endswith('.ogg'):                # ogg: decodificado pelo pygame
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init(SR, -16, 2)
        a = pygame.sndarray.array(pygame.mixer.Sound(path)).astype(np.float64) / 32768.0
        sr = pygame.mixer.get_init()[0]
    else:
        w = wave.open(path)
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
        a = np.frombuffer(w.readframes(n), dtype=dt).astype(np.float64)
        a = (a - 128) / 128 if sw == 1 else a / float(2 ** (8 * sw - 1))
        a = a.reshape(-1, ch)
    if a.ndim == 2:
        a = a.mean(axis=1)
    if sr != SR:                                     # reamostragem linear
        t = np.arange(int(len(a) * SR / sr)) * sr / SR
        a = np.interp(t, np.arange(len(a)), a)
    return a


def prepare(a, rms, pitch=1.0, max_s=None):
    if pitch != 1.0:                                 # mais grave: tocar mais devagar (reamostrar por 1/pitch)
        t = np.arange(int(len(a) / pitch)) * pitch
        a = np.interp(t, np.arange(len(a)), a)
    thr = 0.02 * np.abs(a).max()
    idx = np.nonzero(np.abs(a) > thr)[0]
    a = a[max(0, idx[0] - 200): idx[-1] + 1] if len(idx) else a
    if max_s and len(a) > max_s * SR:
        a = a[:int(max_s * SR)].copy()
    f = min(len(a) // 4, int((0.25 if max_s else 0.06) * SR))
    if f > 0:
        a[-f:] *= np.linspace(1, 0, f)
    a = a - a.mean()
    a *= rms / (np.sqrt((a ** 2).mean()) + 1e-9)
    peak = np.abs(a).max()
    if peak > 0.97:
        a *= 0.97 / peak
    return a


def save(name, a):
    w = wave.open(os.path.join(OUT, name + '.wav'), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((a * 32767).astype(np.int16).tobytes())
    w.close()


if __name__ == '__main__':
    src = sys.argv[1]
    files = {}
    for dp, _, fs in os.walk(src):
        for f in fs:
            files[os.path.splitext(f)[0]] = os.path.join(dp, f)
    for name, (lst, rms, *opt) in MAPA.items():
        o = opt[0] if opt else {}
        for i, s in enumerate(lst):
            a = prepare(read(files[s]), rms, o.get('pitch', 1.0), o.get('max'))
            out = f'{name}_{i + 1}' if len(lst) > 1 else name
            save(out, a)
            print(f'{out:<14} {len(a) / SR:5.2f} s  <- {s}')
