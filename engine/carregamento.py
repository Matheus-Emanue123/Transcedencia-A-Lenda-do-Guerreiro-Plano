"""Telas de carregamento: uma pintura parada (assets/sprites/carregamento/<nome>.jpg), um trecho de lore no canto
inferior esquerdo e um fio de progresso no canto inferior direito. A pintura não se mexe: só o fio anda e, quando
chega a 100%, aparece "Pressione qualquer tecla para continuar".

O trabalho pesado (montar a Fase IX, o Limbo, a Planícia transcendida) é síncrono e precisa rodar na thread
principal (o contexto OpenGL do renderizador da GPU é dela). Por isso a tela não usa threads: o código que carrega
chama marco(fração) em pontos do caminho, e cada marco redesenha a tela na hora e drena os eventos da janela, para
o Windows não marcá-la como "não respondendo".

Dois jeitos de usar:
  - entre cenas:  game.goto(lambda g: CenaCarregamento(g, 'transicao', lambda g: Fase9(g)))
  - dentro de uma cena (portais da Fase IX): TelaCarregamento('limbo', trabalho, ao_fim), com handle/update/draw
    chamados pela cena no lugar dos dela enquanto a tela estiver aberta.
"""
import os
import time

import pygame

from . import audio
from .assets import ASSETS
from .core import Scene, W, H

PASTA = os.path.join(ASSETS, 'sprites', 'carregamento')

# título e texto de cada tela (os mesmos do protótipo em design/telas_carregamento)
TELAS = {
    'abertura': ('O Reino de Planícia',
                 'Do alto do penhasco, Volumar vê a sombra de Vorax cruzar as nuvens sobre o castelo. '
                 'Planícia ainda não sabe, mas já começou a ficar plana.'),
    'transicao': ('O Limiar',
                  'Além das colunas, o mundo ganha uma direção a mais. As pedras do caminho já sentem: '
                  'sobem antes de você.'),
    'limbo': ('O Limbo dos Deuses',
              'Antes de cair, Origo escondeu as cinco armas numa ilha entre os mundos. Só o sangue divino '
              'as empunha, ou quem aprendeu as cinco Artes.'),
    'retorno': ('Retorno a Planícia',
                'Ponto, Reta, Cor, Curva e Luz. Com as cinco Artes de volta ao mundo, os deuses voltam a '
                'olhar pelo reino.'),
}
AVISO = 'Pressione qualquer tecla para continuar'

MARFIM = (239, 230, 207)
TEXTO = (221, 212, 189)
OURO = (230, 214, 162)
OURO_ESC = (185, 164, 106)
APAGADO = (163, 155, 136)

ENCHE_MIN = 1.1          # segundos: mesmo um carregamento instantâneo mostra o fio enchendo
ESPERA_DEMO = 1.2        # no modo demonstração, a tela segue sozinha depois de cheia

_ativa = None            # tela que recebe os marco() do trabalho em andamento
_fontes = {}


def fonte(tam, italico=False):
    k = (tam, italico)
    if k not in _fontes:
        f = None
        try:
            f = pygame.font.SysFont('garamond,palatinolinotype,bookantiqua,georgia,timesnewroman,serif', tam,
                                    italic=italico)
        except Exception:
            pass
        _fontes[k] = f or pygame.font.Font(None, int(tam * 1.3))
    return _fontes[k]


def marco(fracao):
    """Chamado pelo código que carrega: avisa quanto já foi feito (0..1) e redesenha a tela aberta. Sem tela
    aberta, não faz nada (o mesmo código carrega normalmente, por exemplo em python main.py 9)."""
    if _ativa is not None:
        _ativa._marco(fracao)


def quebrar(f, s, largura):
    linhas, atual = [], ''
    for p in s.split():
        t = (atual + ' ' + p).strip()
        if f.size(t)[0] <= largura or not atual:
            atual = t
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def com_sombra(f, s, cor):
    """Texto com uma sombra escura macia por baixo (o text-shadow do protótipo)."""
    img = f.render(s, True, cor)
    sh = f.render(s, True, (0, 0, 0))
    out = pygame.Surface((img.get_width() + 4, img.get_height() + 4), pygame.SRCALPHA)
    sh.set_alpha(110)
    for dx, dy in ((1, 2), (2, 1), (2, 2), (2, 3)):
        out.blit(sh, (dx, dy))
    out.blit(img, (1, 1))
    return out


class TelaCarregamento:
    """trabalho: callable sem argumentos, rodado uma vez (síncrono) depois que a tela já apareceu; pode chamar
    marco(f) pelo caminho. ao_fim: callable chamado quando o jogador aperta uma tecla com o fio cheio."""

    def __init__(self, nome, trabalho=None, ao_fim=None, auto=False):
        self.nome = nome
        self.trabalho = trabalho
        self.ao_fim = ao_fim
        self.auto = auto                 # segue sozinha (modo demonstração)
        self.alvo = 0.0                  # quanto do trabalho já foi feito
        self.mostrado = 0.0              # quanto o fio mostra (corre atrás do alvo)
        self.desenhada = False
        self.iniciado = False
        self.pronto_t = None             # há quanto tempo o fio está cheio
        self.fim = False
        self._t = time.perf_counter()
        self._montar()

    # ----------------------------------------------------------------- arte
    def _montar(self):
        try:
            img = pygame.image.load(os.path.join(PASTA, self.nome + '.jpg')).convert()
            self.fundo = pygame.transform.smoothscale(img, (W, H))
        except Exception as e:
            print('[Carregamento] sem a arte de', self.nome, '-', e)
            self.fundo = pygame.Surface((W, H))
            self.fundo.fill((12, 11, 10))
        # véu: escurece a esquerda (lore) e a base (fio), como o gradiente do protótipo
        veu = pygame.Surface((W, H), pygame.SRCALPHA)
        for x in range(0, int(W * 0.46)):
            a = 140 * (1 - x / (W * 0.46))
            pygame.draw.line(veu, (0, 0, 0, int(a)), (x, 0), (x, H))
        base = pygame.Surface((W, H), pygame.SRCALPHA)
        for y in range(int(H * 0.66), H):
            a = 140 * (y - H * 0.66) / (H * 0.34)
            pygame.draw.line(base, (0, 0, 0, int(a)), (0, y), (W, y))
        veu.blit(base, (0, 0))
        self.fundo.blit(veu, (0, 0))
        # lore no canto inferior esquerdo (fica pronta na própria pintura: não muda)
        titulo, texto = TELAS.get(self.nome, ('', ''))
        ft, fp = fonte(31), fonte(20)
        larg = int(W * 0.40)
        linhas = quebrar(fp, texto, larg)
        alt_p = fp.get_linesize() + 3
        x = int(W * 0.06)
        y = H - int(H * 0.16) - len(linhas) * alt_p
        for i, ln in enumerate(linhas):
            self.fundo.blit(com_sombra(fp, ln, TEXTO), (x, y + i * alt_p))
        img = com_sombra(ft, titulo, MARFIM)
        self.fundo.blit(img, (x, y - img.get_height() - 6))
        # fio de progresso: canto inferior direito
        self.fio_w = int(W * 0.22)
        self.fio_x = W - int(W * 0.06) - self.fio_w
        self.fio_y = H - int(H * 0.085) - 6
        self.aviso = com_sombra(fonte(19, True), AVISO, MARFIM)
        self.f_pct = fonte(14)

    # ------------------------------------------------------------- progresso
    def _avancar(self, dt=None):
        """dt: tempo do quadro (no laço normal); sem ele, o tempo real desde o último passo (durante o trabalho
        síncrono, entre dois marcos, o laço do jogo está parado)."""
        agora = time.perf_counter()
        if dt is None:
            dt = min(agora - self._t, 0.25)
        self._t = agora
        if self.mostrado < self.alvo:      # velocidade máxima: o fio inteiro em ENCHE_MIN segundos
            self.mostrado = min(self.alvo, self.mostrado + dt / ENCHE_MIN)
        return dt

    def _marco(self, f):
        self.alvo = max(self.alvo, min(1.0, float(f)))
        self._avancar()
        pygame.event.pump()               # mantém a janela respondendo durante o trabalho
        tela = pygame.display.get_surface()
        if tela is not None:
            self.draw(tela)
            pygame.display.flip()

    def executar(self):
        global _ativa
        self.iniciado = True
        anterior, _ativa = _ativa, self
        try:
            if self.trabalho is not None:
                self.trabalho()
        finally:
            _ativa = anterior
        self.alvo = 1.0
        pygame.event.clear((pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN))   # teclas apertadas durante o trabalho
        self._t = time.perf_counter()

    @property
    def pronto(self):
        return self.mostrado >= 1.0

    # ------------------------------------------------------------- laço
    def handle(self, e):
        if self.pronto and not self.fim and e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_F2, pygame.K_F3):
                return
            self.terminar()

    def terminar(self):
        if self.fim:
            return
        self.fim = True
        if self.ao_fim is not None:
            self.ao_fim()

    def update(self, dt):
        if not self.iniciado:
            if self.desenhada:           # a tela já está à vista: agora sim carrega
                self.executar()
            return
        self._avancar(dt)
        if self.pronto:
            self.pronto_t = 0.0 if self.pronto_t is None else self.pronto_t + dt
            if self.auto and self.pronto_t > ESPERA_DEMO:
                self.terminar()

    def draw(self, surf):
        self.desenhada = True
        surf.blit(self.fundo, (0, 0))
        x, y, w = self.fio_x, self.fio_y, self.fio_w
        p = max(0.0, min(1.0, self.mostrado))
        fio = pygame.Surface((w + 16, 24), pygame.SRCALPHA)
        oy = 12
        pygame.draw.line(fio, (233, 225, 204, 72), (8, oy), (8 + w, oy))                  # trilho
        for xx in (8, 8 + w - 1):
            pygame.draw.line(fio, (233, 225, 204, 180), (xx, oy - 6), (xx, oy + 5))       # marcas das pontas
        fw = int(w * p)
        if fw > 0:
            pygame.draw.line(fio, (230, 214, 162, 60), (8, oy), (8 + fw, oy), 6)          # brilho
            for i in range(0, fw, 2):                                                     # ouro velho -> claro
                k = 1.0 if self.pronto else 0.5 + 0.5 * i / max(1, fw)
                c = tuple(int(OURO_ESC[j] + (OURO[j] - OURO_ESC[j]) * k) for j in range(3))
                pygame.draw.line(fio, c + (int(130 + 125 * k),), (8 + i, oy - 1), (8 + i, oy))
        if not self.pronto:                                                               # losango na ponta
            cx = 8 + fw
            pygame.draw.polygon(fio, (230, 214, 162, 90), [(cx, oy - 6), (cx + 6, oy), (cx, oy + 6), (cx - 6, oy)])
            pygame.draw.polygon(fio, (240, 226, 180), [(cx, oy - 4), (cx + 4, oy), (cx, oy + 4), (cx - 4, oy)])
        surf.blit(fio, (x - 8, y - oy))
        pct = self.f_pct.render(f'{int(p * 100)}%', True, APAGADO)
        surf.blit(pct, (x + w - pct.get_width(), y + 10))
        if self.pronto:                    # o aviso aparece devagar (0,45 s), sem mais nada se mexer
            a = min(1.0, (self.pronto_t or 0.0) / 0.45)
            self.aviso.set_alpha(int(255 * a))
            surf.blit(self.aviso, (x + w - self.aviso.get_width() + 2, y - 14 - self.aviso.get_height()))


class CenaCarregamento(Scene):
    """Tela de carregamento entre duas cenas: monta a próxima cena (factory) com a tela à vista e, quando o
    jogador aperta uma tecla, troca para ela com o fade normal do Game."""

    def __init__(self, game, nome, factory, preparar=None):
        super().__init__(game)
        self.factory = factory
        self.preparar = preparar          # trabalho extra antes da cena (pré-carregar algo)
        self.pronta = None
        pygame.event.set_grab(False)
        pygame.mouse.set_visible(True)
        self.tela = TelaCarregamento(nome, self._carregar, self._seguir, auto=game.driver is not None)

    def _carregar(self):
        # a cena seguinte pede a música, o ambiente e o gongo ao ser montada: o áudio SEGURA esses pedidos
        # (nada toca durante o carregamento) e só os solta quando ela aparece
        audio.get().segurar()
        try:
            if self.preparar is not None:
                self.preparar(self.game)
            marco(0.15)
            self.pronta = self.factory(self.game)
        except BaseException:
            audio.get().soltar(tocar=False)        # erro na montagem: o áudio não fica preso
            raise
        # a cena montada pode ter capturado o mouse: na tela de carregamento ele fica livre
        pygame.event.set_grab(False)
        pygame.mouse.set_visible(True)

    def _seguir(self):
        cena = self.pronta
        self.pronta = None

        def entrar(g):
            audio.get().soltar()
            return cena
        self.game.goto(entrar)

    def handle(self, e):
        self.tela.handle(e)

    def update(self, dt):
        self.tela.update(dt)
        if self.game.driver is not None:
            self.tela.auto = True

    def draw(self, surf):
        self.tela.draw(surf)

    def close(self):
        if self.pronta is not None:        # saiu antes de seguir (ex.: fechou o jogo): libera a cena montada
            audio.get().soltar(tocar=False)
            try:
                self.pronta.close()
            except Exception:
                pass
            self.pronta = None
