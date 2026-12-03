"""Menu principal: título, seleção de fases, configurações e créditos."""
import math
import random
import numpy as np
import pygame

from engine.core import Scene, W, H
from engine.assets import text, text_block, font
from engine.ui import C, Button, Slider, panel
from engine import cg, audio
from engine.runes import RuneTitle

NOMES = [
    ('I', 'O Mundo de Pixels', 'Rasterização (Bresenham, Ponto Médio)'),
    ('II', 'O Vale das Cores', 'RGB, CMYK e composição alpha'),
    ('III', 'O Véu Esmeralda', 'Chroma key'),
    ('IV', 'A Fortaleza das Matrizes', 'Transformações 2D e coord. homogêneas'),
    ('V', 'O Mapa do Cartógrafo', 'SRU, SRN e SRD (window/viewport)'),
    ('VI', 'A Torre das Curvas', 'Curvas de Bézier'),
    ('VII', 'O Limiar da Profundidade', 'Projeções geométricas'),
    ('VIII', 'A Forja da Revolução', 'Superfícies e malhas'),
    ('IX', 'Transcendência', 'Câmera, 3D, modificadores, partículas, luz'),
]

CREDITOS = (
    "TRANSCENDÊNCIA - A Lenda do Cavaleiro Plano\n"
    "Trabalho final de Computação Gráfica - CEFET-MG (Prof. Dr. Raulivan Rodrigo)\n\n"
    "Ideia original e design dos Deuses e das armas: Matheus Emanuel (desenhos no tablet).\n\n"
    "Programação e algoritmos: implementados do zero em Python + pygame (rasterização, "
    "cores, chroma key, matrizes homogêneas, window/viewport, Bézier, projeções, câmera "
    "lookAt, superfícies de revolução e um pipeline 3D em software).\n\n"
    "Arte (todas de licença livre):\n"
    " • Personagens, masmorra e vilarejo: Kenney - 'Tiny Dungeon', 'Tiny Town' e "
    "'Pixel Platformer' (CC0) - www.kenney.nl\n"
    " • Dragão Vorax 2D: pixel art feita para o jogo, nas proporções de Cethiel - 'Dragon - Fully Animated' "
    "(CC0) - OpenGameArt.org\n"
    " • Músicas (CC0, OpenGameArt.org): RandomMind ('Kings Feast', 'The Bard's Tale', 'The Old Tower Inn', "
    "'Medieval Exploration', 'Market Day', 'Rejoicing'), cesisco ('Fantasy Choir'), legoluft ('Atmospheric Puzzles') "
    "e cynicmusic ('Dramatic Boss Encounter', 'Sirens in Darkness'); abertura: Trevor Lentz ('Of Stone', CC-BY 4.0); créditos finais: nene "
    "('Ending Scene', versão orquestral, CC0).\n"
    " • Efeitos sonoros (CC0): Kenney (RPG Audio, Impact, Interface, UI Audio, Music Jingles, Digital Audio, "
    "Sci-fi Sounds) e OpenGameArt: untamedpixels (150 Combat SFX: lentikula, Kenney, Kronbits, CoMiGo), trazzz123, rubberduck, Julien Matthey, AntumDeluge, Almitory, Ogrebane, IgnasD, "
    "themightyglider, VishwaJai, StarNinjas, Darsycho, Thimras, isaiah658, JaggedStone, SketchMan3, pyranostudios, PagDev (fogo dos braseiros), eugeneloza e Nocturnal_Vanguard (sussurros); "
    "água dos chafarizes - HippoDevelopment ('Running Water', CC-BY 3.0, OpenGameArt).\n"
    " • Vorax 3D: MattBas - 'Simple 3D Dragon Model' (CC-BY-SA 4.0, OpenGameArt.org), recolorido e com animações novas.\n"
    " • Modelos 3D (CC0): Volumar - Quaternius (RPG Characters; versão animada: 'Animated Wizard', CC-BY, Poly Pizza); "
    "castelo, torres, moinho, casas, poço, flores, pedras e vitórias-régias - Kenney (Castle Kit, Fantasy Town Kit, "
    "Nature Kit); montanhas e nuvens - Quaternius (Poly Pizza); cristais - iPoly3D ('Crystal', Poly Pizza); chapéu do Volumar - Poly by Google "
    "('Wizard hat', CC-BY 3.0, Poly Pizza); árvores e arbustos - "
    "Quaternius (via Poly Pizza); armas dos deuses - modeladas no Blender a partir dos desenhos do projeto; livro do Limbo - Quaternius (CC0, Poly Pizza); aldeões animados - Kenney (Mini Characters); santuários - City Building Game Art (Magic Summoning Circle) e Kenney (Castle Kit, Graveyard Kit).\n"
    " • Estátuas dos deuses no Limbo: modeladas no Blender por script, com corpos de Blender Studio ('Human Base Meshes', "
    "CC0) e mármore e HDRI de Poly Haven (CC0). Estátuas de Anúbis: Zach Miller - 'Anubis Statue' (CC-BY 3.0, Poly Pizza). Círculo mágico: gfroad - "
    "'teleport circle' (CC0, OpenGameArt.org). Narração da abertura: voz 'Eliel' (ElevenLabs).\n"
    " • Fontes: MedievalSharp (Wojciech Kalinowski) e Press Start 2P (CodeMan38) - SIL Open Font License\n"
)


class Menu(Scene):
    def __init__(self, game):
        super().__init__(game)
        audio.music('menu')
        audio.ambience([])
        audio.get().stop_loop()
        self.t = 0
        self.mode = 'main'
        bx = W // 2 - 160
        labels = [('Iniciar Jornada', self.novo), ('Continuar', self.continuar),
                  ('Selecionar Fase', lambda: self.set_mode('select')),
                  ('Configurações', lambda: self.set_mode('settings')),
                  ('Créditos', self.creditos), ('Sair', self.sair)]
        self.buttons = [Button((bx, 290 + i * 60, 320, 50), lab, cb) for i, (lab, cb) in enumerate(labels)]
        # painel de configurações: qualidade gráfica (dois cartões) e FPS
        self.gfx_cards = [
            ('simples', 'Simplificados', 'Malhas reduzidas, nível de detalhe baixo já de perto e bordas '
                                         'serrilhadas. Mais quadros por segundo.'),
            ('bonito', 'Bonitos', 'Malhas completas, detalhe alto até longe, luz hemisférica e bordas '
                                  'suavizadas. Exige mais do computador.'),
        ]
        self.gfx_buttons = []
        for i, (key, lab, _) in enumerate(self.gfx_cards):
            b = Button((W // 2 - 470 + i * 480, 240, 460, 230), '', (lambda k=key: self.set_gfx(k)))
            b.key = key
            self.gfx_buttons.append(b)
        self.fps_button = Button((W // 2 - 170, 505, 340, 50), '', self.toggle_fps)
        # aba de renderização: software (pintor, CPU) ou acelerada (Z-buffer na GPU) e suavização de bordas
        self.render_cards = [
            ('software', 'Software (CPU)', 'O pipeline 3D escrito do zero, inteiro em Python: transformações, '
                                           'recorte, projeção e algoritmo do pintor. Funciona em qualquer computador.'),
            ('gpu', 'Acelerada (GPU)', 'As mesmas matrizes do jogo, mas a rasterização e o Z-buffer ficam na '
                                       'placa de vídeo (OpenGL 3.3). Mais quadros por segundo e profundidade correta.'),
        ]
        self.render_buttons = []
        for i, (key, lab, _) in enumerate(self.render_cards):
            b = Button((W // 2 - 470 + i * 480, 240, 460, 200), '', (lambda k=key: self.set_render(k)))
            b.key = key
            self.render_buttons.append(b)
        self.msaa_buttons = []
        for i, (n, lab) in enumerate(((0, 'Desligada'), (2, 'MSAA 2x'), (4, 'MSAA 4x'))):
            b = Button((W // 2 - 320 + i * 220, 500, 200, 46), lab, (lambda k=n: self.set_msaa(k)), size=20)
            b.key = n
            self.msaa_buttons.append(b)
        # Planícia transcendida (Fase IX depois do Limbo): árvores texturizadas, shadow mapping e reflexo nos lagos
        self.real_buttons = []
        for i, (k, lab) in enumerate((('auto', 'Automática'), ('sim', 'Ligada'), ('nao', 'Desligada'))):
            b = Button((W // 2 - 320 + i * 220, 574, 200, 38), lab, (lambda k=k: self.set_realista(k)), size=18)
            b.key = k
            self.real_buttons.append(b)
        self._gpu_status = None
        # abas da tela de configurações
        self.tab = 'gfx'
        self.tab_buttons = []
        for i, (key, lab) in enumerate((('gfx', 'Gráficos'), ('render', 'Renderização'), ('audio', 'Áudio'))):
            b = Button((W // 2 - 320 + i * 220, 128, 200, 42), lab, (lambda k=key: self.set_tab(k)), size=22)
            b.key = key
            self.tab_buttons.append(b)
        # aba de áudio: um slider por categoria (valores em %, salvos em save.json)
        st = game.settings
        sx, sw = W // 2 - 260, 520
        self.vol_sliders = []
        for i, (key, lab) in enumerate((('vol_master', 'Volume geral'), ('vol_music', 'Música'),
                                        ('vol_sfx', 'Efeitos sonoros'), ('vol_amb', 'Sons ambientes'))):
            sl = Slider((sx, 256 + i * 70, sw, 16), lab, 0, 100, st.get(key, 100), step=5, fmt='{:.0f}%',
                        on_change=(lambda v, k=key: self.set_volume(k, v)))
            self.vol_sliders.append(sl)
        self.mute_button = Button((sx, 516, 250, 44), '', self.toggle_mute, size=20)
        self.test_button = Button((sx + sw - 250, 516, 250, 44), 'Testar efeito', self.test_sfx, size=20)
        self.phase_buttons = []
        done = set(game.progress.get('done', []))
        for i, (num, nome, conc) in enumerate(NOMES):
            col, row = i % 3, i // 3
            r = (110 + col * 360, 170 + row * 150, 340, 128)
            b = Button(r, '', (lambda k=i: self.game.goto_phase(k)))
            b.info = (num, nome, conc, i in done)
            self.phase_buttons.append(b)
        self.back = Button((W // 2 - 110, H - 80, 220, 48), 'Voltar', lambda: self.set_mode('main'), hotkey=pygame.K_ESCAPE)
        self.cube_v, self.cube_e = cg.cube_edges()
        self.stars = [((i * 7919) % W, (i * 104729) % H, (i % 3) + 1) for i in range(140)]
        # título que nasce em runas e vai se decifrando até o português
        self.title = RuneTitle('TRANSCENDÊNCIA', (W // 2, 110), 84, C['gold'])
        # entrada em sequência: título (runas) -> subtítulo -> personagens -> botões
        self.intro = 0.0                       # segundos desde que o título terminou de se formar
        sub = 'A Lenda do Cavaleiro Plano'
        self.sub_img = font(32).render(sub, True, C['parch'])
        self.sub_sh = font(32).render(sub, True, (0, 0, 0))
        # depois de transcender (Fase IX concluída), o fundo é a própria Planícia 3D restaurada, com os
        # aldeões brincando (scenes/planicia_viva.py); antes disso, o céu de pixels com o cubo
        self.viva = None
        if 9 in done:
            try:
                from scenes import planicia_viva
                self.viva = planicia_viva.get(game)
            except Exception as e:
                print('[Menu] sem o fundo 3D de Planícia:', e)
        if self.viva is not None:
            self.veil = pygame.Surface((W, H), pygame.SRCALPHA)
            for y in range(H):
                a = 150 * max(0.0, 1 - y / 300) ** 1.6 + 120 * max(0.0, (y - H + 170) / 170) ** 1.4
                pygame.draw.line(self.veil, (10, 8, 20, int(min(200, a))), (0, y), (W, y))

    @staticmethod
    def _ease(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3 - 2 * t)

    @staticmethod
    def _faded(img, k):
        if k >= 1:
            return img
        img = img.copy()
        img.set_alpha(int(255 * k))
        return img

    def _draw_faded_button(self, surf, b, k, dy=0):
        """Desenha o botão numa superfície à parte e compõe com opacidade k (alpha blending)."""
        r = b.rect
        tmp = pygame.Surface((r.w + 8, r.h + 12), pygame.SRCALPHA)
        b.rect = r.move(-r.x + 4, -r.y + 4)
        b.draw(tmp)
        b.rect = r
        tmp.set_alpha(int(255 * k))
        surf.blit(tmp, (r.x - 4, r.y - 4 + dy))

    def set_mode(self, m):
        audio.sfx('book_open' if m == 'credits' else ('ui_back' if m == 'main' else 'page'))
        if self.mode == 'settings' and m != 'settings':
            self.game.save()                    # volumes mudam a cada arrasto; grava só ao sair
            audio.ambience([])
        if m == 'settings':
            self.set_tab('gfx', quiet=True)
        self.mode = m

    def set_tab(self, key, quiet=False):
        if key != self.tab and not quiet:
            audio.sfx('page')
        self.tab = key
        # na aba de áudio toca um vento baixinho, para dar para ouvir o slider de ambiente
        audio.ambience(['amb_wind'] if key == 'audio' else [])

    def set_volume(self, key, v):
        self.game.settings[key] = int(v)
        self.game.apply_audio()

    def toggle_mute(self):
        self.game.settings['muted'] = self.game.audio.toggle_mute()

    def test_sfx(self):
        audio.sfx(random.choice(('magic_chime', 'spell', 'gem', 'bell', 'powerup')))

    def _preview(self, surf, rect, hq):
        """Vorax girando, desenhado pelo pipeline 3D na qualidade do cartão (comparação lado a lado)."""
        if not hasattr(self, '_vorax'):
            from engine import model as MDL
            from engine.render3d import Renderer3D
            self._vorax = MDL.load_anim('vorax_anim')
            self._prev_r = {}
            self._Renderer3D = Renderer3D
        key = (hq, tuple(rect))
        if key not in self._prev_r:
            r = self._Renderer3D(rect, fov=40)
            r.light = cg.normalize((0.55, 0.62, 0.55))
            r.ambient = 0.42
            r.hq = hq
            self._prev_r[key] = r
        r = self._prev_r[key]
        a = math.radians(self.t * 40)
        r.set_camera((3.3 * math.sin(a), 1.5, 3.3 * math.cos(a)), (0, 0.55, 0))
        r.begin()
        v, faces, cols = self._vorax.pose('hi' if hq else 'lo', 'Flying', self.t)
        r.mesh(v, faces, np.eye(4), (200, 200, 200), colors=cols, cull=True)
        pygame.draw.rect(surf, (150, 176, 214), rect, border_radius=6)
        r.render(surf)
        return len(faces)

    def draw_settings(self, surf):
        text(surf, 'Configurações', (W // 2, 80), 48, C['gold'], center=True)
        for b in self.tab_buttons:
            b.selected = b.key == self.tab
            b.draw(surf)
        if self.tab == 'audio':
            self.draw_audio(surf)
        elif self.tab == 'render':
            self.draw_render(surf)
        else:
            self.draw_gfx(surf)
        self.back.draw(surf)

    def gpu_status(self):
        """Testa uma vez se a GPU pode ser usada: ModernGL instalado e contexto OpenGL 3.3 criado."""
        if self._gpu_status is None:
            try:
                import moderngl
                ctx = moderngl.create_standalone_context(require=330)
                name = ctx.info.get('GL_RENDERER', 'GPU')
                ctx.release()
                self._gpu_status = (True, name)
            except ImportError:
                self._gpu_status = (False, 'ModernGL não instalado (pip install -r requirements-gpu.txt)')
            except Exception:
                self._gpu_status = (False, 'OpenGL 3.3 indisponível neste computador')
        return self._gpu_status

    def draw_render(self, surf):
        text(surf, 'Renderização da Fase IX', (W // 2, 205), 26, C['parch'], center=True)
        st = self.game.settings
        cur = st.get('render', 'gpu')
        ok, info = self.gpu_status()
        for b, (key, lab, desc) in zip(self.render_buttons, self.render_cards):
            sel = key == cur
            r = b.rect
            panel(surf, r, alpha=235, border=C['gold'] if (sel or b.hover) else None)
            text(surf, lab, (r.x + 20, r.y + 16), 28, C['gold'] if sel else C['text'])
            text_block(surf, desc, (r.x + 20, r.y + 58, r.w - 40, r.h - 100), 16, C['text'], kind='serif')
            if key == 'gpu':
                status = ('Disponível: ' + info) if ok else info
                text(surf, status, (r.x + 20, r.bottom - 60), 15, C['green'] if ok else C['red'], kind='mono')
            text(surf, 'Selecionado' if sel else 'Clique para escolher', (r.x + 20, r.bottom - 34), 18,
                 C['green'] if sel else C['dim'])
        text(surf, 'Suavização de bordas (só na renderização acelerada)', (W // 2, 476), 18, C['parch'], center=True)
        msaa = st.get('msaa', 0)
        for b in self.msaa_buttons:
            b.selected = b.key == msaa
            b.enabled = cur == 'gpu'
            b.draw(surf)
        text(surf, 'Planícia transcendida: árvores texturizadas, sombras e reflexos (Automática: só em placa dedicada)',
             (W // 2, 556), 16, C['parch'], center=True)
        real = st.get('realista', 'auto')
        for b in self.real_buttons:
            b.selected = b.key == real
            b.enabled = cur == 'gpu'
            b.draw(surf)
        note = ('Sem a GPU, a Fase IX usa o renderizador por software automaticamente.' if not ok else
                'Vale ao entrar na Fase IX. As demais cenas continuam no renderizador por software.')
        text(surf, note, (W // 2, 626), 15, C['dim'], center=True)

    def set_render(self, key):
        if self.game.settings.get('render', 'gpu') != key:
            self.game.set_setting('render', key)
            audio.sfx('powerup' if key == 'gpu' else 'page')

    def set_realista(self, k):
        if self.game.settings.get('realista', 'auto') != k:
            self.game.set_setting('realista', k)
            audio.sfx('page')
            v = getattr(self.game, '_planicia_viva', None)
            if v is not None:
                v.set_realista(True)          # o fundo do menu segue a escolha na hora

    def set_msaa(self, n):
        if self.game.settings.get('msaa', 0) != n:
            self.game.set_setting('msaa', n)

    def draw_audio(self, surf):
        r = pygame.Rect(W // 2 - 320, 196, 640, 418)
        panel(surf, r, alpha=235)
        for sl in self.vol_sliders:
            sl.draw(surf)
        muted = self.game.audio.muted
        self.mute_button.label = 'Som: ' + ('desligado' if muted else 'ligado')
        self.mute_button.color = (120, 42, 36) if muted else None
        self.mute_button.draw(surf)
        self.test_button.draw(surf)
        text(surf, 'F2 liga/desliga o som em qualquer tela. As escolhas ficam salvas.',
             (W // 2, 590), 16, C['dim'], center=True)

    def draw_gfx(self, surf):
        text(surf, 'Qualidade gráfica', (W // 2, 205), 26, C['parch'], center=True)
        cur = self.game.settings.get('gfx', 'bonito')
        for b, (key, lab, desc) in zip(self.gfx_buttons, self.gfx_cards):
            sel = key == cur
            r = b.rect
            panel(surf, r, alpha=235, border=C['gold'] if (sel or b.hover) else None)
            pr = pygame.Rect(r.x + 14, r.y + 14, 190, r.h - 28)
            nf = self._preview(surf, pr, key == 'bonito')
            text(surf, f'{nf} faces', (pr.centerx, pr.bottom - 18), 14, (30, 30, 50), center=True, kind='mono')
            tx = pr.right + 16
            text(surf, lab, (tx, r.y + 16), 28, C['gold'] if sel else C['text'])
            text_block(surf, desc, (tx, r.y + 58, r.right - tx - 14, r.h - 100), 16, C['text'], kind='serif')
            text(surf, 'Selecionado' if sel else 'Clique para escolher', (tx, r.bottom - 34), 18,
                 C['green'] if sel else C['dim'])
        self.fps_button.label = 'Mostrar FPS: ' + ('sim' if self.game.show_fps else 'não')
        self.fps_button.draw(surf)
        text(surf, 'A qualidade vale para as cenas 3D (Fases VIII e IX e o final). F3 mostra o FPS em qualquer tela.',
             (W // 2, 585), 16, C['dim'], center=True)

    def set_gfx(self, key):
        if self.game.settings.get('gfx') != key:
            self.game.set_setting('gfx', key)
            audio.sfx('powerup' if key == 'bonito' else 'page')

    def toggle_fps(self):
        self.game.show_fps = not self.game.show_fps

    def novo(self):
        from scenes import intro
        self.game.progress['done'] = []
        self.game.goto(lambda g: intro.Intro(g))

    def continuar(self):
        done = set(self.game.progress.get('done', []))
        for i in range(len(NOMES)):
            if i not in done:
                self.game.goto_phase(i)
                return
        self.game.goto_phase(len(NOMES) - 1)

    def sair(self):
        self.game.running = False

    def creditos(self):
        """Os créditos finais animados (os cinco deuses no pergaminho); terminam de volta no menu."""
        audio.sfx('book_open')
        from scenes import creditos
        self.game.goto(lambda g: creditos.Creditos(g))

    # tempos da entrada (contados a partir do título formado)
    CHAR_T, CHAR_D = 0.0, 0.8                  # personagens
    BTN_T, BTN_STEP, BTN_D = 0.7, 0.13, 0.45   # botões, um depois do outro

    @property
    def intro_done(self):
        return self.intro >= self.BTN_T + self.BTN_STEP * (len(self.buttons) - 1) + self.BTN_D

    def handle(self, e):
        if self.mode == 'main' and not self.intro_done:
            # qualquer tecla ou clique durante a entrada pula direto para o menu pronto
            if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                self.title.finish()
                self.intro = 99.0
            return
        if self.mode == 'main':
            for b in self.buttons:
                b.handle(e)
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.title.hit(e.pos):
                self.title.restart()            # clicar no título reencanta as runas
        elif self.mode == 'select':
            for b in self.phase_buttons:
                b.handle(e)
            self.back.handle(e)
        elif self.mode == 'settings':
            for b in self.tab_buttons:
                b.handle(e)
            if self.tab == 'audio':
                for sl in self.vol_sliders:
                    sl.handle(e)
                self.mute_button.handle(e)
                self.test_button.handle(e)
            elif self.tab == 'render':
                for b in self.render_buttons + self.msaa_buttons + self.real_buttons:
                    b.handle(e)
            else:
                for b in self.gfx_buttons:
                    b.handle(e)
                self.fps_button.handle(e)
            self.back.handle(e)
        else:
            self.back.handle(e)
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.mode = 'main'

    def update(self, dt):
        self.t += dt
        if self.viva is not None:
            self.viva.step(dt)
        self.title.update(dt)
        if self.title.formed >= 1:
            self.intro += dt

    # Vorax ao fundo: pixel 3x (corpo ~1.8x a altura dos personagens, que são 16 px * 6) e
    # escurecido, para ficar em segundo plano. Atravessa o céu, some e volta pelo outro lado.
    VORAX_SCALE = 3
    VORAX_TINT = (108, 98, 124)      # multiplica as cores: ~40% do brilho, puxado para o azul da noite
    VORAX_CROSS = 17.0               # segundos para atravessar a tela
    VORAX_GAP = 5.0                  # pausa fora da tela antes de voltar
    VORAX_FPS = 8                    # bater de asas (6 quadros: ~0.75 s por batida)

    def _vorax_flight(self, surf):
        t = self.t - 2.0
        if t < 0:
            return
        cyc = self.VORAX_CROSS + self.VORAX_GAP
        back = int(t // cyc) % 2 == 1                     # idas para a direita, voltas para a esquerda
        u = (t % cyc) / self.VORAX_CROSS
        if u >= 1:
            return
        frames = self.assets.dragon_flight(self.VORAX_SCALE, self.VORAX_TINT, flip=back)
        f = frames[int(self.t * self.VORAX_FPS) % len(frames)]
        w = f.get_width()
        x = -w + u * (W + w)
        if back:
            x = W - u * (W + w)
        y = 250 + 26 * math.sin(u * 2 * math.pi + (1.3 if back else 0)) - f.get_height() / 2
        surf.blit(f, (int(x), int(y)))

    def _bg(self, surf):
        if self.viva is not None:
            self.viva.render(surf)
            surf.blit(self.veil, (0, 0))
            return
        surf.fill((12, 10, 22))
        for x, y, s in self.stars:
            b = 120 + int(100 * math.sin(self.t * 2 + x))
            surf.fill((b, b, min(255, b + 30)), (x, y, s, s))
        self._vorax_flight(surf)
        # cubo: "morph" entre projeção ortográfica achatada (2D) e perspectiva (3D)
        k = 0.5 + 0.5 * math.sin(self.t * 0.6)
        M = cg.Ry(self.t * 30) @ cg.Rx(25 + 10 * math.sin(self.t * 0.7))
        v = cg.apply4(M, self.cube_v)
        pts = []
        for x, y, z in v:
            zz = z * k
            d = 5.0
            f = d / (d - zz)
            pts.append((W // 2 + x * 70 * f, 190 + y * 70 * f * (0.25 + 0.75 * k)))
        for a, b in self.cube_e:
            pygame.draw.line(surf, (90, 70, 160), pts[a], pts[b], 2)
        # chão de pixels
        for i in range(0, W, 16):
            hgt = 6 + int(4 * math.sin(i * 0.05 + self.t))
            pygame.draw.rect(surf, (40, 34, 60), (i, H - hgt * 4, 14, hgt * 4))

    def draw(self, surf):
        self._bg(surf)
        if self.mode == 'main':
            self.title.draw(surf)
            a = int(255 * self.title.formed)
            if a > 0:
                r = self.sub_img.get_rect(center=(W // 2, 182))
                self.sub_sh.set_alpha(a)
                self.sub_img.set_alpha(a)
                surf.blit(self.sub_sh, (r.x + 2, r.y + 2))
                surf.blit(self.sub_img, r)
            # personagens: deslizam das laterais aparecendo aos poucos (o Vorax voa ao fundo, em _bg)
            k = self._ease((self.intro - self.CHAR_T) / self.CHAR_D)
            if k > 0 and self.viva is None:            # transcendido: Planícia 3D no lugar dos sprites (Vorax selado)
                knight = self._faded(self.assets.sprite('knight', 6), k)
                wiz = self._faded(self.assets.sprite('wizard', 6, flip=True), k)
                surf.blit(knight, (W // 2 - 340 - 80 * (1 - k), 360 + 6 * math.sin(self.t * 3)))
                surf.blit(wiz, (W // 2 + 244 + 80 * (1 - k), 360 + 6 * math.sin(self.t * 3 + 1)))
            # botões: sobem e aparecem um de cada vez
            for i, b in enumerate(self.buttons):
                k = self._ease((self.intro - self.BTN_T - i * self.BTN_STEP) / self.BTN_D)
                if k >= 1:
                    b.draw(surf)
                elif k > 0:
                    self._draw_faded_button(surf, b, k, dy=24 * (1 - k))
            k = self._ease((self.intro - self.BTN_T - len(self.buttons) * self.BTN_STEP) / self.BTN_D)
            if k > 0:
                img = font(16).render('Trabalho Final de Computação Gráfica - UFCI  -MG', True, C['dim'])
                img.set_alpha(int(255 * k))
                surf.blit(img, img.get_rect(center=(W // 2, H - 26)))
        elif self.mode == 'select':
            text(surf, 'Selecionar Fase', (W // 2, 90), 48, C['gold'], center=True)
            for b in self.phase_buttons:
                num, nome, conc, done = b.info
                panel(surf, b.rect, alpha=230, border=C['gold'] if b.hover else (C['green'] if done else None))
                text(surf, f'Fase {num}', (b.rect.x + 18, b.rect.y + 14), 20, C['gold'])
                text(surf, nome, (b.rect.x + 18, b.rect.y + 44), 24, C['text'])
                text(surf, conc, (b.rect.x + 18, b.rect.y + 82), 16, C['dim'])
                if done:
                    text(surf, '✓', (b.rect.right - 34, b.rect.y + 12), 26, C['green'], kind='serif')
            self.back.draw(surf)
        elif self.mode == 'settings':
            self.draw_settings(surf)
        else:
            r = pygame.Rect(90, 30, W - 180, H - 110)
            panel(surf, r, alpha=245)
            text(surf, 'Créditos', (r.centerx, r.y + 34), 36, C['gold'], center=True)
            text_block(surf, CREDITOS, (r.x + 36, r.y + 66, r.w - 72, r.h - 80), 18, kind="serif", spacing=3)
            self.back.draw(surf)
