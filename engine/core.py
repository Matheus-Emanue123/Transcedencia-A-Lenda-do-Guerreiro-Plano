"""Núcleo do jogo: game loop com delta time, gerenciador de cenas e base das fases."""
import json
import sys
import os
import pygame

from .assets import Assets, ROOT, text, text_block, font
from .ui import C, Dialog, panel
from . import audio

W, H = 1280, 720
FPS = 60
SAVE = os.path.join(ROOT, 'save.json')


class Scene:
    def __init__(self, game):
        self.game = game
        self.assets = game.assets

    def handle(self, e):
        pass

    def update(self, dt):
        pass

    def draw(self, surf):
        pass

    def close(self):
        """Chamado quando a cena é trocada por outra: libera recursos externos (ex.: GPU da Fase IX)."""
        pass


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption('Transcendência - A Lenda do Cavaleiro Plano')
        try:
            pygame.display.set_icon(pygame.image.load(os.path.join(ROOT, 'assets', 'sprites', 'logo.png')))
        except Exception:
            pass
        self.progress = self._load()
        # configurações persistentes (gravadas junto do progresso em save.json)
        self.settings = self.progress.setdefault('settings', {})
        # tela cheia por padrão (F11 alterna; "python main.py --janela" abre em janela). SCALED: o jogo continua
        # desenhando em 1280x720 e o SDL amplia para o monitor, com o mouse convertido de volta sozinho
        if '--janela' in sys.argv:
            self.settings['tela_cheia'] = False
        self.settings.setdefault('tela_cheia', True)
        self.screen = self._abrir_tela(self.settings['tela_cheia'])
        self.clock = pygame.time.Clock()
        self.assets = Assets()
        self.audio = audio.get()
        self.scene = None
        self._next = None
        self._fade = 0.0
        self._fade_dir = 0
        self.running = True
        self.settings.setdefault('gfx', 'bonito')        # 'bonito' ou 'simples'
        for k, v in (('vol_master', 100), ('vol_music', 100), ('vol_sfx', 100), ('vol_amb', 100)):
            self.settings.setdefault(k, v)                 # volumes em % (0..100)
        self.settings.setdefault('muted', False)
        self.apply_audio()
        self.show_fps = False
        self.driver = None          # piloto automático (modo demonstração)

    def _abrir_tela(self, cheia):
        if cheia:
            try:
                return pygame.display.set_mode((W, H), pygame.FULLSCREEN | pygame.SCALED)
            except pygame.error:
                pass
        return pygame.display.set_mode((W, H))

    def alternar_tela_cheia(self):
        self.settings['tela_cheia'] = not self.settings.get('tela_cheia', True)
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            self.screen = self._abrir_tela(self.settings['tela_cheia'])
        self.save()

    # ------------------------------------------------------------- progresso
    def _load(self):
        try:
            with open(SAVE, 'r', encoding='utf8') as f:
                return json.load(f)
        except Exception:
            return {'done': []}

    def mark_done(self, idx):
        if idx not in self.progress['done']:
            self.progress['done'].append(idx)
        self.save()

    @property
    def hq(self):
        """Gráficos na qualidade alta (malhas completas, iluminação hemisférica, bordas suavizadas)."""
        return self.settings.get('gfx') != 'simples'

    def set_setting(self, key, value):
        self.settings[key] = value
        self.save()

    def apply_audio(self):
        """Passa os volumes salvos (0..100 %) para o mixer."""
        st = self.settings
        self.audio.set_volumes(master=st['vol_master'] / 100, music=st['vol_music'] / 100,
                               sfx=st['vol_sfx'] / 100, amb=st['vol_amb'] / 100)
        if self.audio.muted != bool(st.get('muted')):
            self.audio.toggle_mute()

    def save(self):
        try:
            with open(SAVE, 'w', encoding='utf8') as f:
                json.dump(self.progress, f)
        except Exception:
            pass

    # ------------------------------------------------------------------ cenas
    def goto(self, factory, instant=False):
        """factory: callable(game) -> Scene. Faz fade-out / fade-in."""
        if instant or self.scene is None:
            self._close_scene()
            self.scene = factory(self)
            self._fade, self._fade_dir = (1.0, -1) if self.scene else (0, 0)
            return
        self._next = factory
        self._fade_dir = 1

    def _close_scene(self):
        old = self.scene
        if old is not None:
            try:
                old.close()
            except Exception as e:
                print('[Game] erro ao liberar a cena:', e)

    def goto_phase(self, idx):
        from scenes import PHASES, ending, planicia_viva
        planicia_viva.release(self)        # o fundo 3D do menu sai da GPU antes de uma fase começar
        if idx >= len(PHASES):
            self.goto(lambda g: ending.Ending(g))
        else:
            self.goto(lambda g: com_carregamento(g, PHASES[idx]))

    def goto_menu(self):
        from scenes import menu
        self.goto(lambda g: menu.Menu(g))

    def run(self, first):
        self.goto(first, instant=True)
        while self.running:
            # Delta time: movimento independente do FPS (aula de dispositivos/FPS)
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F3:
                    self.show_fps = not self.show_fps
                elif e.type == pygame.KEYDOWN and (e.key == pygame.K_F11 or
                                                   (e.key == pygame.K_RETURN and e.mod & pygame.KMOD_ALT)):
                    self.alternar_tela_cheia()
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F2:
                    self.settings['muted'] = self.audio.toggle_mute()
                    self.save()
                elif self.driver and not self.driver.accept_real(e):
                    continue
                elif self._fade_dir == 0:
                    self.scene.handle(e)
            if self.driver and self._fade_dir == 0:
                self.driver.update(dt)
            if self._fade_dir == 0:
                self.scene.update(dt)
            else:
                self._fade += self._fade_dir * dt * 3.0
                if self._fade_dir > 0 and self._fade >= 1:
                    self._fade = 1
                    pygame.event.set_grab(False)
                    pygame.mouse.set_visible(True)
                    self._close_scene()
                    self.scene = self._next(self)
                    self._next = None
                    self._fade_dir = -1
                elif self._fade_dir < 0 and self._fade <= 0:
                    self._fade = 0
                    self._fade_dir = 0
            self.scene.draw(self.screen)
            if self._fade > 0:
                s = pygame.Surface((W, H))
                s.fill((0, 0, 0))
                s.set_alpha(int(255 * self._fade))
                self.screen.blit(s, (0, 0))
            if self.driver:
                self.driver.draw(self.screen)
            if self.show_fps:
                text(self.screen, f'{self.clock.get_fps():.0f} FPS', (W - 10, H - 26), 16, C['green'], kind='mono', right=True)
            pygame.display.flip()
        pygame.quit()


def com_carregamento(game, cls):
    """Monta a fase; se ela tem uma tela de carregamento (atributo tela_carregamento, ex.: a Fase IX, que é pesada
    e marca a passagem do 2D para o 3D), monta por trás dela (engine/carregamento.py)."""
    nome = getattr(cls, 'tela_carregamento', None)
    if not nome:
        return cls(game)
    from .carregamento import CenaCarregamento
    return CenaCarregamento(game, nome, cls)


class PauseMenu:
    """Menu de pausa (ESC durante o jogo): o jogo congela até o jogador escolher continuar, reiniciar
    a fase ou voltar ao menu principal. A música fica em pausa junto."""

    def __init__(self, game, on_resume, on_restart=None):
        from .ui import Button
        self.game = game
        self.on_resume = on_resume
        bw, bh, x = 300, 52, W // 2 - 150
        y = H // 2 - 70
        self.buttons = [Button((x, y, bw, bh), 'Continuar  (ESC)', self.resume, size=24)]
        if on_restart:
            y += 66
            self.buttons.append(Button((x, y, bw, bh), 'Reiniciar fase  (F5)', on_restart, size=22, hotkey=pygame.K_F5))
        y += 66
        self.buttons.append(Button((x, y, bw, bh), 'Menu principal', self.to_menu, size=22))
        pygame.mixer.music.pause()
        audio.get().stop_positional()          # chafarizes e braseiros se calam (voltam sozinhos ao continuar)
        audio.get().stop_loop()                # sons contínuos (sopro de Vorax...) também
        pygame.event.set_grab(False)
        pygame.mouse.set_visible(True)
        audio.sfx('book_open')

    def resume(self):
        pygame.mixer.music.unpause()
        audio.sfx('book_close')
        self.on_resume()

    def to_menu(self):
        pygame.mixer.music.unpause()
        self.game.goto_menu()

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.resume()
            return
        for b in self.buttons:
            if b.handle(e):
                return

    def draw(self, surf):
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, 150))
        surf.blit(s, (0, 0))
        r = pygame.Rect(0, 0, 400, 120 + 66 * len(self.buttons))
        r.center = (W // 2, H // 2 - 10)
        panel(surf, r, alpha=245)
        text(surf, 'Jogo pausado', (W // 2, r.y + 38), 34, C['gold'], center=True)
        for b in self.buttons:
            b.draw(surf)


class Phase(Scene):
    """Base de todas as fases: diálogo de introdução, jogo, painel de conceito
    (tecla H), mensagens rápidas e diálogo de conclusão."""
    index = 0
    title = 'Fase'
    subtitle = ''
    concept_title = ''
    concept = ''
    intro = []
    outro = []
    hud_hint = ''
    music = None
    ambience = []
    sound_style = 'medieval'

    def __init__(self, game):
        super().__init__(game)
        a = audio.get()
        a.style = self.sound_style
        a.stop_loop()
        if self.music:
            audio.music(self.music)
        audio.ambience(self.ambience)
        audio.sfx('gong')
        self.dialog = None
        self.show_help = False
        self.toast_msg = None
        self.toast_t = 0
        self.toast_col = C['text']
        self.completed = False
        self.pause = None               # PauseMenu aberto (ESC) ou None
        self.t = 0.0
        self.title_card = 2.2
        self.setup()
        if self.intro:
            self.say(self.intro)

    def setup(self):
        pass

    # ---------------------------------------------------------------- utils
    def say(self, lines, then=None):
        self.dialog = Dialog(self.assets, lines, then)

    def toast(self, msg, color=None, t=2.6):
        self.toast_msg = msg
        self.toast_t = t
        self.toast_col = color or C['text']
        if color in (C['green'], C['gold']):
            audio.get().ok_jingle()
        elif color == C['red']:
            audio.get().fail_jingle()
            audio.sfx('ui_error')

    def complete(self):
        if self.completed:
            return
        self.completed = True
        audio.get().stop_loop()
        audio.get().win_jingle()
        self.game.mark_done(self.index)
        nxt = self.index + 1
        if self.outro:
            self.say(self.outro, lambda: self.game.goto_phase(nxt))
        else:
            self.game.goto_phase(nxt)

    # ------------------------------------------------------------- eventos
    def open_pause(self):
        self.pause = PauseMenu(self.game, self.close_pause, lambda: self.game.goto_phase(self.index))

    def close_pause(self):
        self.pause = None

    def handle(self, e):
        if self.pause:
            self.pause.handle(e)
            return
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE and not self.show_help and not self.completed:
            self.open_pause()                # ESC pausa (antes voltava direto ao menu, mesmo no meio de um diálogo)
            return
        if self.dialog and self.dialog.active:
            self.dialog.handle(e)
            return
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_h or e.key == pygame.K_F1:
                self.show_help = not self.show_help
                audio.sfx('book_open' if self.show_help else 'book_close')
                return
            if e.key == pygame.K_ESCAPE:          # (com o pergaminho aberto, ESC só o fecha)
                self.show_help = False
                audio.sfx('book_close')
                return
            if e.key == pygame.K_F5:
                audio.sfx('ui_back')
                self.game.goto_phase(self.index)
                return
            if e.key == pygame.K_F9:          # atalho para apresentação
                self.complete()
                return
        if self.show_help:
            if e.type == pygame.MOUSEBUTTONDOWN:
                self.show_help = False
                audio.sfx('book_close')
            return
        if not self.completed:
            self.on_event(e)

    def update(self, dt):
        if self.pause:                         # pausado: nada anda
            return
        self.t += dt
        if self.toast_t > 0:
            self.toast_t -= dt
        if self.title_card > 0 and not (self.dialog and self.dialog.active):
            self.title_card -= dt
        if self.dialog and self.dialog.active:
            self.dialog.update(dt)
            self.on_update(dt, paused=True)
            return
        if not self.show_help:
            self.on_update(dt, paused=False)

    def draw(self, surf):
        self.on_draw(surf)
        # barra superior
        bar = pygame.Surface((W, 40), pygame.SRCALPHA)
        bar.fill((10, 8, 16, 210))
        surf.blit(bar, (0, 0))
        pygame.draw.line(surf, C['border_dark'], (0, 40), (W, 40), 2)
        text(surf, f'{self.title}', (14, 7), 22, C['gold'])
        text(surf, self.subtitle, (14 + font(22).size(self.title)[0] + 18, 10), 18, C['dim'])
        text(surf, 'H: conceito   F2: som' + (' (mudo)' if self.game.audio.muted else '') + '   F5: reiniciar   ESC: pausa', (W - 14, 11), 16, C['dim'], right=True)
        if self.hud_hint and not (self.dialog and self.dialog.active):
            f = font(17)
            hw = f.size(self.hud_hint)[0] + 32
            pill = pygame.Surface((hw, 28), pygame.SRCALPHA)
            pygame.draw.rect(pill, (10, 8, 16, 200), pill.get_rect(), border_radius=14)
            surf.blit(pill, (W // 2 - hw // 2, H - 36))
            text(surf, self.hud_hint, (W // 2, H - 22), 17, C['parch'], center=True)
        if self.toast_t > 0 and self.toast_msg:
            f = font(26)
            w = f.size(self.toast_msg)[0] + 50
            r = pygame.Rect(0, 0, w, 52)
            r.center = (W // 2, 90)
            panel(surf, r, alpha=235)
            text(surf, self.toast_msg, r.center, 26, self.toast_col, center=True)
        if self.title_card > 0 and not (self.dialog and self.dialog.active) and not self.completed:
            a = min(1, self.title_card)
            s = pygame.Surface((W, 120), pygame.SRCALPHA)
            s.fill((0, 0, 0, int(170 * a)))
            surf.blit(s, (0, H // 2 - 60))
            text(surf, self.title, (W // 2, H // 2 - 28), 44, C['gold'], center=True)
            text(surf, self.concept_title, (W // 2, H // 2 + 24), 24, C['parch'], center=True)
        if self.show_help:
            self.draw_help(surf)
        if self.dialog and self.dialog.active:
            self.dialog.draw(surf)
        if self.pause:
            self.pause.draw(surf)

    def draw_help(self, surf):
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, 160))
        surf.blit(s, (0, 0))
        r = pygame.Rect(140, 70, W - 280, H - 140)
        panel(surf, r, alpha=250)
        text(surf, 'Pergaminho do Conhecimento', (r.centerx, r.y + 30), 30, C['gold'], center=True)
        text(surf, self.concept_title, (r.centerx, r.y + 66), 22, C['parch'], center=True)
        text_block(surf, self.concept, (r.x + 40, r.y + 104, r.w - 80, r.h - 140), 19, C['text'], kind='serif')
        text(surf, 'H ou clique para fechar', (r.centerx, r.bottom - 26), 16, C['dim'], center=True)

    # ----------------------------------------------------- para sobrescrever
    def on_event(self, e):
        pass

    def on_update(self, dt, paused):
        pass

    def on_draw(self, surf):
        surf.fill(C['bg'])
