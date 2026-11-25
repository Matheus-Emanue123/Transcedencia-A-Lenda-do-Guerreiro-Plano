"""
TRANSCENDÊNCIA - A Lenda do Cavaleiro Plano
Trabalho final de Computação Gráfica - CEFET-MG

Execute:  python main.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine.core import Game          # noqa: E402
from scenes import menu               # noqa: E402


def main():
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
        game.run(lambda g: PHASES[i](g))
    elif '--sem-abertura' in sys.argv:
        game.run(lambda g: menu.Menu(g))
    else:
        # abre com "A Lenda" (pergaminho em sépia); ESPAÇO/ESC/clique pula para o menu
        from scenes import abertura
        game.run(lambda g: abertura.Abertura(g))


if __name__ == '__main__':
    main()
