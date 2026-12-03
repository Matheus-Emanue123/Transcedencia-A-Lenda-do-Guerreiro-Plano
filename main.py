"""
TRANSCENDÊNCIA - A Lenda do Cavaleiro Plano
Trabalho final de Computação Gráfica - CEFET-MG

Execute:  python main.py            (tela cheia; F11 alterna, --janela abre em janela)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# a logo flutuando sobre a área de trabalho (engine/splash.py) aparece já, enquanto o resto do jogo é importado;
# só na abertura normal (não ao pular para uma fase, no modo demonstração ou sem a abertura)
INICIO_NORMAL = not ('--demo' in sys.argv or '--sem-abertura' in sys.argv or any(a.isdigit() for a in sys.argv[1:]))
if __name__ == '__main__' and INICIO_NORMAL:
    from engine import splash
    LOGO = splash.iniciar()
else:
    LOGO = None

from engine.core import Game          # noqa: E402
from engine.core import com_carregamento      # noqa: E402
from engine.carregamento import CenaCarregamento   # noqa: E402
from scenes import menu               # noqa: E402


def preparar_inicio(game):
    """Trabalho da tela de abertura: depois da Fase IX concluída, o menu tem a Planícia 3D de fundo, que é cara
    de montar; monta aqui, por trás da tela, em vez de travar a entrada no menu."""
    if 9 in game.progress.get('done', []):
        try:
            from scenes import planicia_viva
            planicia_viva.get(game)
        except Exception as e:
            print('[Carregamento] sem o fundo 3D do menu:', e)


def main():
    if LOGO is not None:
        LOGO.esperar()                    # a janela do jogo só abre depois que a logo some
    game = Game()
    if '--demo' in sys.argv:
        from engine.autoplay import Driver
        game.driver = Driver(game)
        nums = [a for a in sys.argv[1:] if a.isdigit()]
        if nums:                                   # python main.py --demo 9
            from scenes import PHASES
            i = max(1, min(len(PHASES), int(nums[0]))) - 1
            game.run(lambda g: PHASES[i](g))
        else:
            game.run(lambda g: menu.Menu(g))
        return
    # permite pular direto para uma fase:  python main.py 4
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        from scenes import PHASES
        i = max(1, min(len(PHASES), int(sys.argv[1]))) - 1
        game.run(lambda g: com_carregamento(g, PHASES[i]))
    elif '--sem-abertura' in sys.argv:
        game.run(lambda g: menu.Menu(g))
    else:
        # depois da logo: a tela de carregamento "O Reino de Planícia" (engine/carregamento.py) e "A Lenda"
        # (pergaminho em sépia) - ESPAÇO/ESC/clique pula para o menu
        from scenes import abertura
        game.run(lambda g: CenaCarregamento(g, 'abertura', lambda g: abertura.Abertura(g), preparar=preparar_inicio))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # no executável não há console: o erro vai para erro.log, ao lado do Transcendencia.exe
        import traceback
        base = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
        try:
            with open(os.path.join(base, 'erro.log'), 'w', encoding='utf8') as f:
                traceback.print_exc(file=f)
        except OSError:
            pass
        raise
