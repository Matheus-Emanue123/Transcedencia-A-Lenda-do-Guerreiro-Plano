"""Carregamento de sprites, fontes e utilidades de texto."""
import os
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')

# Índices dos tiles 16x16 nos pacotes da Kenney (CC0)
SPRITES = {
    # personagens (Tiny Dungeon)
    'knight': ('dungeon', 97),
    'knight2': ('dungeon', 96),
    'wizard': ('dungeon', 84),        # Volumar, o Arquimago Volumétrico
    'illusionist': ('dungeon', 111),
    'scout': ('dungeon', 112),
    'princess': ('dungeon', 99),
    'king': ('dungeon', 100),
    'smith': ('dungeon', 87),
    'ghost': ('dungeon', 121),
    'bat': ('dungeon', 120),
    'demon': ('dungeon', 110),
    'slime': ('dungeon', 108),
    # objetos
    'chest': ('dungeon', 89),
    'potion_r': ('dungeon', 115), 'potion_g': ('dungeon', 114), 'potion_b': ('dungeon', 116),
    'sword': ('dungeon', 104), 'staff': ('dungeon', 130), 'staff2': ('dungeon', 129),
    'shield_crest': ('dungeon', 29), 'door': ('dungeon', 46), 'door_open': ('dungeon', 9),
    'wall': ('dungeon', 40), 'wall2': ('dungeon', 57), 'floor': ('dungeon', 48),
    'floor_dark': ('dungeon', 0), 'torch_wall': ('dungeon', 41), 'stone_wall': ('dungeon', 14),
    'gate': ('dungeon', 28), 'brick': ('dungeon', 59), 'pillar': ('dungeon', 18),
    'barrel': ('dungeon', 82), 'tomb': ('dungeon', 65), 'anvil': ('dungeon', 74),
    # vilarejo (Tiny Town)
    'grass': ('town', 0), 'grass2': ('town', 1), 'grass_flower': ('town', 2),
    'tree': ('town', 16), 'tree_top': ('town', 4),
    'tree_autumn': ('town', 15), 'tree_autumn_top': ('town', 3),
    'tree_pine': ('town', 28),
    'bush': ('town', 5), 'mushroom': ('town', 29), 'path': ('town', 25),
    # telhados ocupam 2 linhas: alta (52-54 / 48-50) e baixa (64-66 / 60-62), com ponta esquerda (_l), meio e direita (_r)
    'roof_red_l': ('town', 52), 'roof_red': ('town', 53), 'roof_red_r': ('town', 54),
    'roof_red_low_l': ('town', 64), 'roof_red_low': ('town', 65), 'roof_red_low_r': ('town', 66),
    'roof_blue_l': ('town', 48), 'roof_blue': ('town', 49), 'roof_blue_r': ('town', 50),
    'roof_blue_low_l': ('town', 60), 'roof_blue_low': ('town', 61), 'roof_blue_low_r': ('town', 62),
    'roof_red_top': ('town', 67), 'roof_blue_top': ('town', 63), 'house_wall': ('town', 73), 'house_door': ('town', 86),
    'house_win': ('town', 84), 'stone_house': ('town', 77), 'stone_door': ('town', 89),
    'castle_wall': ('town', 96), 'castle_top': ('town', 99), 'castle_gate': ('town', 111),
    'castle_gate2': ('town', 112), 'fence': ('town', 45), 'sign': ('town', 83),
    'well': ('town', 104), 'key': ('town', 117), 'bow': ('town', 118), 'target': ('town', 95),
    'cobble': ('town', 126), 'castle_floor': ('town', 109),
}


class Assets:
    def __init__(self):
        self.sheets = {}
        for name in ('dungeon', 'town', 'backgrounds'):
            path = os.path.join(ASSETS, 'sprites', name + '.png')
            try:
                self.sheets[name] = pygame.image.load(path).convert_alpha()
            except Exception:
                self.sheets[name] = None
        # Vorax em pixel art: parado, virado para a esquerda (alvo da Fase VI), o retrato das
        # falas (cabeça tirada do modelo 3D) e 6 quadros de voo para a direita, lado a lado
        # (menu; gerados por tools/gerar_vorax_pixel.py)
        try:
            self.dragon = pygame.image.load(os.path.join(ASSETS, 'sprites', 'vorax_parado.png')).convert_alpha()
        except Exception:
            self.dragon = self._placeholder((56, 60), (176, 34, 30))
        try:
            self.dragon_head = pygame.image.load(os.path.join(ASSETS, 'sprites', 'vorax_retrato.png')).convert_alpha()
        except Exception:
            self.dragon_head = self.dragon.subsurface((0, 0, 30, 30)).copy()
        # o parado batendo a asa (tools/gerar_vorax_asas.py): 8 quadros com o mesmo canto de cima à
        # esquerda do parado (alguns pixels mais largos à direita, onde a ponta da asa sai)
        try:
            sheet = pygame.image.load(os.path.join(ASSETS, 'sprites', 'vorax_asas.png')).convert_alpha()
            fw = sheet.get_width() // 8
            self.dragon_flap = [sheet.subsurface((i * fw, 0, fw, sheet.get_height())).copy() for i in range(8)]
        except Exception:
            self.dragon_flap = [self.dragon]
        try:
            sheet = pygame.image.load(os.path.join(ASSETS, 'sprites', 'vorax_voo.png')).convert_alpha()
            fw = sheet.get_width() // 6
            self.dragon_fly = [sheet.subsurface((i * fw, 0, fw, sheet.get_height())).copy() for i in range(6)]
        except Exception:
            self.dragon_fly = [self._placeholder((60, 48), (176, 34, 30))]
        self._cache = {}

    @staticmethod
    def _placeholder(size, color):
        s = pygame.Surface(size, pygame.SRCALPHA)
        s.fill(color + (255,))
        return s

    # tiles reestilizados no traço do Vorax (tools/reestilizar_sprites.py): cada pacote em 1x, 2x e 3x.
    # Em escala >= 2 o jogo usa a versão cuja ampliação deixa o pixel mais perto dos 3 px de tela do
    # Vorax (escala 3 -> 1x ampliado 3; escala 4 -> 2x ampliado 2; escala 6 -> 2x ampliado 3...).
    # Escala 1 (texturas do mundo 3D da Fase IX) e a silhueta da Fase I usam o original da Kenney.
    ESTILO_VORAX = True

    def _styled_sheet(self, pack, f):
        key = ('estilo', pack, f)
        if key not in self._cache:
            try:
                self._cache[key] = pygame.image.load(
                    os.path.join(ASSETS, 'sprites', 'estilo', '%s_x%d.png' % (pack, f))).convert_alpha()
            except Exception:
                self._cache[key] = None
        return self._cache[key]

    @staticmethod
    def _style_factor(scale):
        return min((1, 2, 3), key=lambda f: (scale % f != 0, abs(scale / f - 3), -f))

    def tile(self, pack, idx, scale=1, orig=False):
        key = (pack, idx, scale, orig)
        if key in self._cache:
            return self._cache[key]
        if self.ESTILO_VORAX and not orig and scale >= 2:
            f = self._style_factor(scale)
            sheet = self._styled_sheet(pack, f)
            if sheet is not None:
                n = 16 * f
                cols = sheet.get_width() // n
                surf = sheet.subsurface(((idx % cols) * n, (idx // cols) * n, n, n))
                surf = pygame.transform.scale(surf, (16 * scale, 16 * scale))
                self._cache[key] = surf
                return surf
        sheet = self.sheets.get(pack)
        if sheet is None:
            surf = self._placeholder((16, 16), (200, 0, 200))
        else:
            cols = sheet.get_width() // 16
            surf = sheet.subsurface(((idx % cols) * 16, (idx // cols) * 16, 16, 16)).copy()
        if scale != 1:
            surf = pygame.transform.scale(surf, (16 * scale, 16 * scale))
        self._cache[key] = surf
        return surf

    def sprite(self, name, scale=3, flip=False, orig=False):
        key = ('spr', name, scale, flip, orig)
        if key in self._cache:
            return self._cache[key]
        pack, idx = SPRITES[name]
        s = self.tile(pack, idx, scale, orig)
        if flip:
            s = pygame.transform.flip(s, True, False)
        self._cache[key] = s
        return s

    def mono(self, name, scale, color):
        """Versão monocromática (silhueta) de um sprite - usada no mundo 2D
        primitivo da Fase 1, onde as cores ainda não existem."""
        key = ('mono', name, scale, color)
        if key in self._cache:
            return self._cache[key]
        src = self.sprite(name, scale, orig=True)        # o mundo primitivo parte do original
        out = pygame.Surface(src.get_size(), pygame.SRCALPHA)
        w, h = src.get_size()
        # luminância quantizada em 4 tons do fósforo (como um monitor CRT monocromático)
        levels = (0.22, 0.45, 0.72, 1.0)
        for x in range(w):
            for y in range(h):
                r, g, b, a = src.get_at((x, y))
                if a > 100:
                    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
                    k = levels[min(3, int(lum * 4.2))]
                    out.set_at((x, y), (int(color[0] * k), int(color[1] * k), int(color[2] * k), 255))
        self._cache[key] = out
        return out

    def background(self, idx, scale=4):
        """Tiles de fundo do Pixel Platformer (céu/colinas) - 24x24."""
        key = ('bg', idx, scale)
        if key in self._cache:
            return self._cache[key]
        sheet = self.sheets.get('backgrounds')
        if sheet is None:
            s = self._placeholder((24 * scale, 24 * scale), (120, 180, 220))
        else:
            cols = sheet.get_width() // 24
            s = sheet.subsurface(((idx % cols) * 24, (idx // cols) * 24, 24, 24)).copy()
            s = pygame.transform.scale(s, (24 * scale, 24 * scale))
        self._cache[key] = s
        return s

    @staticmethod
    def _pixel_scale(surf, k):
        """Amplia por um fator inteiro, sem suavizar (pixel art continua nítida)."""
        return pygame.transform.scale(surf, (surf.get_width() * k, surf.get_height() * k))

    def dragon_img(self, height, flip=False):
        """Vorax parado (virado para a esquerda), na escala inteira mais próxima da altura pedida."""
        k = max(1, round(height / self.dragon.get_height()))
        key = ('dragon', k, flip)
        if key not in self._cache:
            s = self._pixel_scale(self.dragon, k)
            self._cache[key] = pygame.transform.flip(s, True, False) if flip else s
        return self._cache[key]

    def dragon_flap_img(self, height, t, fps=10.0):
        """Quadro do Vorax batendo a asa no instante t (mesma escala de dragon_img)."""
        k = max(1, round(height / self.dragon.get_height()))
        i = int(t * fps) % len(self.dragon_flap)
        key = ('dragon_flap', k, i)
        if key not in self._cache:
            self._cache[key] = self._pixel_scale(self.dragon_flap[i], k)
        return self._cache[key]

    # ponto do sprite parado (fração da largura, da altura) atingido pelos ataques: o peito
    DRAGON_HIT = (0.18, 0.63)

    def dragon_portrait(self, size):
        """Retrato das falas (cabeça do Vorax), na escala inteira que mais se aproxima de `size`
        sem passar dele."""
        key = ('dragon_portrait', size)
        if key not in self._cache:
            k = max(1, size // max(self.dragon_head.get_size()))
            if max(self.dragon_head.get_size()) * (k + 1) <= size + 12:
                k += 1                           # 56 px cabem 2x na moldura de 120
            self._cache[key] = self._pixel_scale(self.dragon_head, k)
        return self._cache[key]

    def dragon_flight(self, scale, tint=None, flip=False):
        """Quadros do voo (asas batendo), ampliados por `scale`; `tint` multiplica as cores
        (ex.: escurecer para o fundo do menu); flip=True voa para a esquerda."""
        key = ('dragon_fly', scale, tint, flip)
        if key not in self._cache:
            out = []
            for f in self.dragon_fly:
                s = self._pixel_scale(f, scale)
                if tint:
                    s.fill(tuple(tint) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
                out.append(pygame.transform.flip(s, True, False) if flip else s)
            self._cache[key] = out
        return self._cache[key]


# ----------------------------------------------------------------------------
# Fontes
# ----------------------------------------------------------------------------
_fonts = {}


def font(size, kind='medieval'):
    key = (size, kind)
    if key in _fonts:
        return _fonts[key]
    f = None
    try:
        if kind == 'medieval':
            f = pygame.font.Font(os.path.join(ASSETS, 'fonts', 'MedievalSharp.ttf'), size)
        elif kind == 'pixel':
            f = pygame.font.Font(os.path.join(ASSETS, 'fonts', 'PressStart2P.ttf'), size)
        elif kind == 'mono':
            f = pygame.font.SysFont('consolas,couriernew,monospace', size)
        else:
            f = pygame.font.SysFont('georgia,timesnewroman,serif', size)
    except Exception:
        f = None
    if f is None:
        f = pygame.font.Font(None, int(size * 1.3))
    _fonts[key] = f
    return f


def text(surf, s, pos, size=22, color=(235, 225, 200), kind='medieval', center=False,
         right=False, shadow=True):
    f = font(size, kind)
    img = f.render(str(s), True, color)
    r = img.get_rect()
    if center:
        r.center = pos
    elif right:
        r.topright = pos
    else:
        r.topleft = pos
    if shadow:
        sh = f.render(str(s), True, (0, 0, 0))
        surf.blit(sh, (r.x + 2, r.y + 2))
    surf.blit(img, r)
    return r


def wrap(s, f, width):
    lines = []
    for para in str(s).split('\n'):
        words = para.split(' ')
        cur = ''
        for w in words:
            test = (cur + ' ' + w).strip()
            if f.size(test)[0] <= width:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_block(surf, s, rect, size=20, color=(235, 225, 200), kind='medieval', spacing=4, shadow=False):
    f = font(size, kind)
    x, y, w, h = rect
    for line in wrap(s, f, w):
        if line:
            text(surf, line, (x, y), size, color, kind, shadow=shadow)
        y += f.get_linesize() + spacing
    return y
