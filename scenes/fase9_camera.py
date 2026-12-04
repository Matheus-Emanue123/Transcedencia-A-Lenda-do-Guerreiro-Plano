"""
FASE IX - Transcendência  (Câmera virtual e pipeline 3D completo)

Sir Lineu finalmente está no 3D, vendo o mundo pela câmera virtual
(lookAt + perspectiva). Vorax lançou um FEITIÇO DIMENSIONAL que achatou sete
reinos - vilarejos 2D deitados no chão, onde os planicianos (sprites 2D)
continuam andando - e selou a magia em três Cristais Dimensionais espalhados
pelos confins do mapa. Lineu atravessa florestas, lagos e campos para absorver
os cristais... e descobre que existe um quarto: o próprio Vorax.
Derrotado, Vorax é selado num cristal - um deus antigo não pode morrer. Sem dono, as cinco
Artes deixam Planícia em caos; Lineu atravessa um portal até o LIMBO dos deuses (fase9_limbo.py),
lê "A Arte dos Geômetras" e desperta as cinco armas divinas com cinco rituais (fase9_rituais.py):
Partículas, Raios e reflexão, Modelos de cor, Modificadores e Iluminação/Sombra.

Técnicas: modelos OBJ/glTF simplificados (uma malha fixa por objeto), back-face culling, algoritmo do
pintor, Lambert + névoa, mapeamento de textura com perspectiva correta (os
reinos 2D no chão), animação esquelética pré-calculada (Vorax - ver
tools/bake_gltf.py), vegetação procedural (grama e flores com balanço de
vento por deformação de vértices) e escala não uniforme animada (os reinos
achatados recuperando a altura).
"""
import json
import math
import os
import random
from collections import Counter
import numpy as np
import pygame

from engine.core import Phase, W, H
from engine.assets import text, text_block, ASSETS
from engine.ui import C, panel
from engine.render3d import Renderer3D
from engine import cg, audio, scenery
from engine.carregamento import marco, TelaCarregamento
from engine import model as MDL
from engine import particles as PX
from scenes import fase9_rituais as RT
from scenes import fase9_limbo as LB

VIEW = pygame.Rect(0, 40, W, H - 40)
# ESPAÇAMENTO do mapa: as posições do layout original são multiplicadas por K (o tamanho dos objetos
# não muda). Grupos que precisam ficar juntos (a fazenda com o lago e o jato d'água, os escombros de
# cada reino, a vila do norte) movem só a âncora: P = âncora·K + deslocamento.
K = 1.5


def at(x, z):
    """Posição do layout original -> posição no mapa espaçado."""
    return (x * K, z * K)


def rel(anchor, dx, dz):
    """Ponto preso a uma âncora já espaçada (o deslocamento local não é ampliado)."""
    return (anchor[0] + dx, anchor[1] + dz)


WORLD = (-92.0 * K, 92.0 * K, -48.0 * K, 136.0 * K)      # limites do mapa: x mín, x máx, z mín, z máx
CASTLE = np.array([0.0, 0.0, 30.0 * K])
# fortaleza (castle_big, escala 8): muralha em x -16,8..16,8 e z +-14,6/+19,6 do centro; a ponte levadiça
# desce até CASTLE z - 19,6. Medido do próprio modelo; serve de colisão (o pátio fica fechado pela grade).
CASTLE_BOX = (-17.0, 17.0, CASTLE[2] - 14.6, CASTLE[2] + 19.8)
SPAWN = (0.0, -30.0 * K)
# castelo aberto (Planícia transcendida): a grade levadiça sobe e o pátio vira caminho. A colisão deixa de ser a
# caixa inteira e passa a ser parede por parede (medido do castle_big visto de cima, relativo a CASTLE):
# (cx, cz, meia-largura x, meia-largura z)
CASTLE_PAREDES = [(-9.7, -12.15, 7.3, 1.65), (9.7, -12.15, 7.3, 1.65),      # muralha da frente e torres
                  (-2.05, -12.2, 0.55, 2.6), (2.05, -12.2, 0.55, 2.6),      # paredes da passagem do portão
                  (-14.7, 2.8, 1.5, 15.8), (14.7, 2.8, 1.5, 15.8),          # muralhas dos lados
                  (0.0, 17.6, 16.6, 1.6),                                   # muralha do fundo
                  (-11.4, -3.2, 1.7, 6.1), (11.4, -3.2, 1.7, 6.1),          # as duas alas do pátio
                  (-7.0, -10.6, 2.1, 0.75), (7.0, -10.6, 2.1, 0.75),        # escadas para o adarve
                  (0.0, 7.5, 7.0, 6.9)]                                     # núcleo (torre de menagem)
# as estátuas dos três criadores no pátio, olhando para o portão: (modelo, x, z relativos ao CASTLE, giro)
CRIADORES = [('criador_adrian', -5.6, -3.4, 160.0), ('criador_joao', 0.0, -4.8, 180.0),
             ('criador_matheus', 5.6, -3.4, 200.0)]
CRIADOR_ESCALA = 2.0                     # 2,45 m (plinto + estátua) -> quase 5 m: monumento
# Portal do Limiar: o portal amarelo da tela de carregamento, atrás de Lineu quando ele chega ao 3D
# (modelo: tools/portal_blender/portal.py -> tools/bake_portal_blender.py). Frente em +z, para quem chega.
PORTAL_POS = (SPAWN[0], SPAWN[1] - 4.2)
PORTAL_LUZ = (4.1, 0.54, 6.84)          # largura do vão de luz, base e topo (m)
# cores dos cinco deuses (as das runas da viga do portal transcendido)
PORTAL_DEUSES = np.array([(255, 214, 90), (90, 205, 255), (255, 100, 160), (130, 255, 140), (255, 244, 200)], float)
PORTAL_RUNAS = [((i - 4) * 0.62, 7.12, 0.66) for i in range(9)]     # runas na face da viga (jogo, rel. ao portal)
PORTAL_MEDALHAO = (0.0, 7.89, 0.44)                                  # pentagrama de ouro no frontão
EYE_H = 1.8
# Sir Lineu 3D (tools/lineu_blender/modelo.py -> tools/bake_lineu.py): altura do modelo e a primeira pessoa.
# Os olhos dele ficam a 89% da altura: com 2,0 m eles caem na altura da câmera (EYE_H).
LINEU_H = 2.0
LINEU_BACK = 0.04       # o corpo fica um pouco atrás da câmera: olhando para baixo vê-se o peito, não o interior
# braços em primeira pessoa (presos à câmera, animações FP_*): ombros abaixo do olho e um pouco à frente
ARM_DROP, ARM_BACK, ARM_LIFT = 0.13, 0.0, 0.0
PITCH_MIN = -78         # dá para olhar bem para baixo e ver o próprio corpo
# passada: ciclos (2 passos) por segundo andando, correndo e nadando. O pé toca o chão em 1/4 e 3/4 do ciclo.
STRIDE_RATE = {'Walk': 1.39, 'Run': 1.85, 'Swim': 0.75, 'CrouchWalk': 1.0}
# braços da primeira pessoa para cada animação do corpo (agachado usa os mesmos braços de parado/andando)
FP_ANIM = {'Idle': 'FP_Idle', 'Walk': 'FP_Walk', 'Run': 'FP_Run', 'Jump': 'FP_Jump', 'Crouch': 'FP_Idle',
           'CrouchWalk': 'FP_Walk'}
# pulo (ESPAÇO): velocidade inicial e gravidade -> sobe ~1,1 m e fica ~0,65 s no ar: y(t) = v0·t - g·t²/2
JUMP_V, GRAVITY = 6.8, 20.0
# agachar (CTRL): o olho desce CROUCH_DROP m e Lineu anda a CROUCH_SPEED da velocidade normal
CROUCH_DROP, CROUCH_SPEED = 0.62, 0.45
# balanço da câmera ao andar (amplitudes com bob_k = 1): altura (m), lado (m), rolagem e aceno (graus)
BOB_Y, BOB_X, BOB_ROLL, BOB_NOD = 0.055, 0.03, 0.9, 0.6
# santuários: aresta máxima das faces de cada peça (as maiores são subdivididas, ver shrine_mesh). O muro
# precisa de faces pequenas (as estátuas ficam encostadas nele).
SHRINE_MAX_EDGE = {'muro': 1.2}
ZBUF_DIST = {True: 24.0, False: 12.0}   # personagens mais perto que isso (gráficos bonitos / simplificados) usam z-buffer
VOLUMAR_POS = np.array([4.0, 0.0, SPAWN[1] + 8.0])
DRAGON_SCALE = 9.0
WIZ_SCALE = 2.76       # Volumar animado (altura 1 no .npz) com a mesma altura do modelo estático antigo
WIZ_HAT_Y = 0.133      # o chapéu fica um pouco abaixo do topo da cabeça (fração da altura)
DRAGON_LOOPS = ('Flying', 'Idle', 'Walk', 'Run')                     # animações contínuas (de fundo)
DRAGON_GROUND = ('Idle', 'Walk', 'Run', 'Claw', 'Breath', 'Roar', 'Tail', 'HitGround', 'DeathGround')
STRETCH = 2.8          # alongamento anamórfico: o desenho no chão fica legível da altura dos olhos

# reinos achatados: nome, centro (x, z), largura, tipo da imagem e habitantes 2D
KINGDOMS = [
    {'name': 'Vila de Planícia (achatada)', 'c': at(-27.0, -4.0), 'w': 22.0, 'kind': 'village',
     'folk': ['princess', 'smith', 'scout', 'knight2']},
    {'name': 'Castelo de Planícia (achatado)', 'c': at(12.0, 58.0), 'w': 24.0, 'kind': 'castle',
     'folk': ['king', 'knight2', 'princess']},
    {'name': 'Fazenda Plana (achatada)', 'c': at(30.0, -20.0), 'w': 15.0, 'kind': 'farm',
     'folk': ['scout', 'slime']},
    {'name': 'Burgo de Pixelburgo (achatado)', 'c': at(-64.0, 36.0), 'w': 26.0, 'kind': 'burgo',
     'folk': ['illusionist', 'princess', 'smith', 'knight2']},
    {'name': 'Bosque dos Cogumelos (achatado)', 'c': at(66.0, 44.0), 'w': 22.0, 'kind': 'bosque',
     'folk': ['slime', 'scout', 'slime']},
    {'name': 'Cripta de Retângula (achatada)', 'c': at(-56.0, 108.0), 'w': 24.0, 'kind': 'cripta',
     'folk': ['ghost', 'bat', 'demon']},
    {'name': 'Forja de Vetória (achatada)', 'c': at(56.0, 104.0), 'w': 20.0, 'kind': 'forja',
     'folk': ['smith', 'knight2', 'smith']},
]
FARM = KINGDOMS[2]['c']
HAMLET = at(16.0, 84.0)            # vila do norte: chafariz, braseiro e casa
# o lago do sul fica preso à Fazenda Plana: o jato d'água do Ritual da Água sai da margem dele
LAKES = [(*rel(FARM, -6.0, 24.0), 10.5, 7.5), (*at(38.0, 80.0), 13.5, 8.5)]   # centro x, z e semi-eixos
# Os lagos são BACIAS de verdade: o chão tem um buraco, o fundo desce até LAKE_DEPTH no meio e a água é uma
# superfície translúcida em WATER_Y. Dá para entrar: no raso Lineu anda (devagar), no fundo ele nada, e
# segurando CTRL mergulha.
WATER_Y = 0.03
LAKE_DEPTH = 2.6
SWIM_DEPTH = 1.15        # a partir desta profundidade Lineu perde o pé e nada
HOLE_PAD = 0.3           # o buraco no chão vai até 0,3 m além da margem (a faixa de areia cobre a borda)


def lake_edge(a):
    """Contorno irregular do lago: raio relativo no ângulo a."""
    return 1 + 0.08 * math.sin(3 * a) + 0.05 * math.cos(5 * a) + 0.025 * math.sin(9 * a + 1.0)


def lake_depth(u):
    """Profundidade (m) na posição relativa u = 0 (meio) .. 1 (margem): fundo quase plano no meio e
    rampa suave até a margem (smoothstep). A mesma fórmula está no shader da água (WATER_FS)."""
    s = min(1.0, max(0.0, (u - 0.15) / 0.85))
    return LAKE_DEPTH * (1 - s * s * (3 - 2 * s))


def lake_u(x, z, pad=0.0):
    """Posição relativa ao lago mais próximo: u < 1 dentro da água. pad (m) alarga o contorno."""
    best = 9.0
    for cx, cz, ax, az in LAKES:
        dx, dz = (x - cx) / ax, (z - cz) / az
        rho = math.hypot(dx, dz)
        if rho > 1.6:
            continue
        a = math.atan2(dz, dx)
        e = lake_edge(a)
        # contorno alargado de pad metros (aproximado pelo semi-eixo na direção a)
        rad = math.hypot(ax * math.cos(a), az * math.sin(a))
        best = min(best, rho / (e * (1 + pad / rad)))
    return best


def bed_y(x, z):
    """Altura do fundo do lago (0 fora dos lagos)."""
    u = lake_u(x, z)
    return -lake_depth(u) if u < 1 else 0.0
ALTARS = [at(-80.0, 14.0), at(80.0, 70.0), at(0.0, 124.0)]     # onde estão os Cristais Dimensionais
# três santuários antigos, longe da praça: noroeste (além do castelo), leste (depois do lago) e sudoeste
ALTAR_POS = {'forma': at(-30.0, 50.0), 'agua': at(48.0, 10.0), 'luz': at(-22.0, -34.0)}
SHRINE_H = 1.125        # altura do piso superior do círculo de invocação (o altar fica em cima, no centro)
SHRINE_EXT = 9.45       # raio total do círculo de invocação (com os três círculos menores)
PLAZA = at(0.0, 6.0)
ALTAR_COL = {'forma': (190, 120, 255), 'agua': (110, 190, 255), 'luz': (255, 215, 110)}
CIRCLE_R = 3.2                                                                   # raio do círculo mágico
SAT_R = 1.95                                                                     # raio dos círculos menores
OBELISK = (*at(-9.0, -2.0), 7.0)                                                 # x, z e altura
VFIRES = [rel(FARM, -6.0, 5.5), rel(FARM, 0.0, 1.0), rel(FARM, 4.5, -4.5)]   # fogo de Vorax na Fazenda Plana
NOZZLE = rel(FARM, -8.0, 15.2)                                                   # bocal do jato, na margem do lago
PATH_Z = (SPAWN[1], CASTLE[2] - 19.4)                                             # caminho: do início até o castelo
VILLAGER_KINDS = ['female_a', 'female_c', 'female_e', 'male_a', 'male_c', 'worker']
VILLAGER_NAMES = ['Lia', 'Bento', 'Rufus', 'Euclides', 'Marta', 'Tomé', 'Clara', 'Joaquim', 'Isadora', 'Pedro',
                  'Beatriz', 'Otávio', 'Helena', 'Caio', 'Rosa', 'Vicente', 'Aurora', 'Gaspar', 'Dália', 'Brás',
                  'Celeste', 'Fausto', 'Nina', 'Raul', 'Sofia', 'Teodoro']
VILLAGER_LINES = [
    'Eu tenho um LADO DE TRÁS! Passei a manhã inteira tentando ver as minhas próprias costas!',
    'Obrigada, Sir Lineu! Agora o Sol faz sombra na minha casa. Sombra! Que palavra bonita.',
    'Meu avô jurava que existia "espessura". Ele tinha razão, e eu vou contar para todo mundo!',
    'Você viu? Dá para andar EM VOLTA das árvores! Antes era só esquerda ou direita.',
    'As crianças não param de pular para "cima". Cima! Quem diria que existia um cima?',
    'Eu era um desenho no chão até hoje cedo. Agora sou... volumoso. No bom sentido!',
    'O ferreiro está forjando espadas com espessura de verdade. Fila na porta da forja!',
    'Dizem que o próprio Vorax ficou achatado. Bem feito para ele!',
    'Ainda estou me acostumando: quando eu me afasto, as coisas ficam menores. É a tal da perspectiva?',
    'Viva Sir Lineu, o cavaleiro que aprendeu Computação Gráfica!',
]
FLOWERS = [(250, 242, 230), (250, 212, 64), (232, 72, 84), (190, 112, 232), (255, 150, 190)]


# Degraus do círculo de invocação (raio externo, altura do piso), de fora para dentro. A malha da
# base e a altura do chão em que o jogador pisa (ground_y) saem desta mesma tabela.
DAIS_STEPS = [(6.15, 0.38), (5.55, 0.68), (4.65, 0.90), (3.30, 1.125)]
DAIS_BIN = 0.15          # largura das faixas de raio do perfil usado por ground_y


def dais_profile():
    """Perfil (raio, altura) em faixas de DAIS_BIN: altura do piso em cada faixa de raio."""
    pr = np.arange(0.0, DAIS_STEPS[0][0] - 1e-6, DAIS_BIN)
    ph = np.array([max(h for R, h in DAIS_STEPS if R > r + 1e-6) for r in pr])
    return pr, ph


def dais_mesh(sats, col, n=40, seed=3):
    """Base do santuário como SUPERFÍCIE DE REVOLUÇÃO: cada degrau é um espelho (parede vertical) e
    um piso em anel, gerados girando o perfil em n setores. Os círculos menores são crescentes (só a
    parte fora do disco principal, para não haver dois pisos no mesmo plano) com parede própria.
    Tudo fechado: sem frestas para a grama aparecer.

    A orientação de cada face é conferida pela normal (produto vetorial): se não aponta para fora
    (ou para cima), a ordem dos vértices é invertida - o back-face culling depende disso."""
    rnd = random.Random(seed)
    V, F, C = [], [], []

    def face(pts, want, k=1.0):
        p = [np.asarray(q, dtype=float) for q in pts]
        nrm = np.cross(p[1] - p[0], p[-1] - p[0]) if len(p) == 3 else np.cross(p[2] - p[0], p[3] - p[1])
        if np.dot(nrm, want) < 0:
            p = p[::-1]
        b = len(V)
        V.extend(tuple(q) for q in p)
        F.append(tuple(range(b, b + len(p))))
        v = rnd.randint(-6, 6)                     # cada laje com um tom levemente diferente
        C.append(tuple(int(max(0, min(255, c * k + v))) for c in col))

    def u(a):
        return math.cos(a), math.sin(a)

    def in_sat(x, z):
        return any(math.hypot(x - sx, z - sz) < sr - 0.05 for sx, sz, sr, _ in sats)

    ang = [2 * math.pi * i / n for i in range(n + 1)]
    up = (0.0, 1.0, 0.0)
    prev = 0.0
    for k, (R, h) in enumerate(DAIS_STEPS):
        Rin = DAIS_STEPS[k + 1][0] if k + 1 < len(DAIS_STEPS) else R * 0.5
        for i in range(n):
            (c0, s0), (c1, s1) = u(ang[i]), u(ang[i + 1])
            cm, sm = u((ang[i] + ang[i + 1]) / 2)
            if not (k == 0 and in_sat(R * cm, R * sm)):    # o degrau de baixo some sob os círculos menores
                face([(R * c0, prev, R * s0), (R * c1, prev, R * s1), (R * c1, h, R * s1), (R * c0, h, R * s0)],
                     (cm, 0.0, sm), 0.9)
            face([(R * c0, h, R * s0), (R * c1, h, R * s1), (Rin * c1, h, Rin * s1), (Rin * c0, h, Rin * s0)], up)
            if k == len(DAIS_STEPS) - 1:               # centro do piso de cima (leque)
                face([(0.0, h, 0.0), (Rin * c0, h, Rin * s0), (Rin * c1, h, Rin * s1)], up, 1.04)
        prev = h
    R0 = DAIS_STEPS[0][0]
    for sx, sz, sr, sh in sats:
        d = math.hypot(sx, sz)
        tc = math.atan2(sz, sx)
        cc = (R0 * R0 - d * d - sr * sr) / (2 * sr)      # C·u(φ) = cc na interseção com o disco principal
        al = math.acos(max(-1.0, min(1.0, cc / d)))
        K = 16
        P = []
        for j in range(K + 1):
            a = tc - al + 2 * al * j / K
            P.append((sx + sr * math.cos(a), sz + sr * math.sin(a)))
        # a borda interna entra um pouco no disco: o anel de n setores é feito de cordas, que ficam
        # dentro do círculo exato - sem isso sobraria uma fresta entre o crescente e o degrau
        Ri = R0 * math.cos(math.pi / n) - 0.04
        Q = [(x * Ri / math.hypot(x, z), z * Ri / math.hypot(x, z)) for x, z in P]
        for j in range(K):
            (x0, z0), (x1, z1) = P[j], P[j + 1]
            (q0x, q0z), (q1x, q1z) = Q[j], Q[j + 1]
            face([(q0x, sh, q0z), (q1x, sh, q1z), (x1, sh, z1), (x0, sh, z0)], up)
            mx, mz = (x0 + x1) / 2 - sx, (z0 + z1) / 2 - sz
            face([(x0, 0.0, z0), (x1, 0.0, z1), (x1, sh, z1), (x0, sh, z0)], (mx, 0.0, mz), 0.9)
    return MDL.Model(np.array(V), F, C)


def surf_to_rgba(s):
    rgb = pygame.surfarray.array3d(s)
    a = pygame.surfarray.array_alpha(s)
    return np.dstack([rgb, a]).astype(np.uint8)


class Fase9(Phase):
    index = 8
    tela_carregamento = 'transicao'          # do 2D para o 3D: engine/carregamento.py
    music = 'fase9'
    ambience = ['amb_field']
    title = 'Fase IX - Transcendência'
    subtitle = 'Câmera virtual'
    concept_title = 'Câmera virtual: posição, orientação e projeção'
    concept = (
        "A câmera virtual é o 'olho' do observador na cena 3D. Ela é definida por:\n"
        " • POSIÇÃO (eye): onde a câmera está;\n"
        " • PONTO FOCAL (center): para onde ela olha - o vetor eye->center é a DIREÇÃO DE PROJEÇÃO;\n"
        " • VETOR UP (view-up): qual lado é 'para cima' - define a orientação (rolagem);\n"
        " • PROJEÇÃO: aqui, perspectiva com campo de visão (FOV), razão de aspecto e planos de recorte near/far.\n\n"
        "lookAt(eye, center, up) monta a matriz de visualização V:  f = normalizar(center - eye),  s = f × up,  u = s × f.\n"
        "Pipeline deste mundo, escrito do zero: vértice (SRO) -> Model -> SRU -> View(lookAt) -> recorte near -> "
        "Projeção -> divisão por w (SRN) -> Viewport (SRD).\n"
        "Modelos OBJ/glTF (representação por faces) simplificados (agrupamento de vértices e colapso de arestas com "
        "erro quádrico), fundidos em blocos estáticos. Visibilidade: back-face culling + pintor (renderização por software) "
        "ou Z-buffer na GPU (renderização acelerada). "
        "Iluminação: Lambert + névoa. A grama balança por deformação de vértices.\n"
        "Os reinos achatados são TEXTURAS 2D mapeadas no chão com perspectiva correta (um raio por pixel). "
        "Vorax é animado por ESQUELETO: cada vértice segue até 4 ossos com pesos (v' = Σ wᵢ·Gᵢ·Bᵢ⁻¹·v). As poses são "
        "pré-calculadas em quadros-chave e o jogo interpola entre eles: v(t) = (1-α)·A + α·B. Os golpes (garras, sopro, "
        "cauda) somam rotações a ossos sobre as poses do modelo, e uma máquina de estados escolhe o próximo ataque.\n\n"
        "Controles: W/A/S/D andam (SHIFT corre), o MOUSE gira a câmera (M solta/prende o mouse; as SETAS também giram), RODA do mouse altera o FOV "
        "(zoom), o clique esquerdo lança raios mágicos, ESPAÇO pula, CTRL agacha, "
        "C mostra/oculta os parâmetros da câmera, "
        "V troca a câmera (primeira pessoa, terceira pelas costas, terceira de frente). Dá para entrar nos "
        "lagos: no fundo Lineu nada, e segurando CTRL mergulha."
    )
    intro = [
        ('Sir Lineu', 'knight', 'Eu... eu consigo ver PROFUNDIDADE! As coisas ficam menores ao longe... as torres '
                                'têm lados que eu nunca tinha visto!'),
        ('Volumar', 'wizard', 'Bem-vindo à Terceira Dimensão! Agora você vê o mundo por uma câmera virtual: uma posição, '
                              'um ponto para onde olhar e um vetor "para cima".'),
        ('Volumar', 'wizard', 'Olhe ao redor: aqueles desenhos no chão são reinos inteiros. Vorax os ACHATOU com um '
                              'Feitiço Dimensional e selou a magia em três Cristais Dimensionais, nos confins deste mundo.'),
        ('Volumar', 'wizard', 'Absorva os três cristais e o feitiço se desfaz. Siga os feixes de luz no horizonte ou o '
                              'mapa. W/A/S/D andam (SHIFT corre) e o mouse olha ao redor.'),
    ]
    outro = []
    first_person = True          # o jogador controla Lineu (a vitrine do menu desliga: corpo e balanço)

    def setup(self):
        self.hq = self.game.hq                 # qualidade gráfica escolhida nas Configurações
        self.r = self.make_renderer()          # GPU (Z-buffer) ou software (pintor), ver make_renderer
        self.r.fog_color = (182, 200, 228)
        self.r.fog_start, self.r.fog_end = 50, 160
        self.r.fog_max = 0.93                  # no fim da névoa os objetos quase somem: dá para não desenhá-los
        self.r.light = cg.normalize((-0.42, 0.68, -0.6))   # Sol a sudoeste: ilumina a fachada que se vê ao chegar
        self.r.ambient = 0.42
        self.r.hq = self.hq
        # Sem troca de malha pela distância (LOD) no cenário: cada objeto tem UMA malha, sempre a mesma.
        # As trocas (malha completa <-> simplificada <-> impostor) faziam árvores e casas mudarem de
        # forma e de tamanho enquanto o jogador andava. O custo fica baixo porque o cenário parado é
        # fundido em blocos (uma chamada por bloco) e a névoa corta o que está longe.
        self.grass_r = 30 if self.hq else 17   # até onde a grama é desenhada
        self.pos = np.array([SPAWN[0], EYE_H, SPAWN[1]])
        self.yaw = 0.0          # 0 = olhando para +z
        self.pitch = 4.0
        self.show_cam = True
        self.mouse_lock = True        # mouse capturado: mover o mouse gira a câmera (estilo FPS)
        self._grabbed = False
        self._skip_motion = 0
        self.carga = None                      # tela de carregamento aberta (portais do Limbo)
        marco(0.2)
        self.build_world()
        marco(0.6)
        self.crystals = [np.array([x, 2.2, z]) for x, z in ALTARS]
        self.build_fx()
        marco(0.68)
        self.warm_up()
        marco(0.78)
        self.arena = CASTLE.copy()                  # centro da batalha: o altar do último cristal absorvido
        self.pulse = 0.0                            # tremor dos reinos quando um cristal é absorvido
        self.got = [False, False, False]
        self.state = 'explore'
        self.dragon = None
        self.bolts = []
        self.fires = []
        self.hearts = 3
        self.hurt = 0
        self.iframes = 0.0                          # invencível por um instante depois de levar dano
        self.knock = np.zeros(3)                    # empurrão (garra, cauda): velocidade que some em knock_t
        self.knock_t = 0.0
        self.burns = []                             # chão em chamas (sopro, rasante, meteoros)
        self.warns = []                             # alvos da chuva de meteoros
        self.enraged = False
        self.cut = None                             # cutscene em andamento (fúria de Vorax)
        self.vbolts = []                            # projéteis das magias de Volumar
        self.vspells = []                           # magias de Volumar em andamento
        self.vol_mode = 'idle'                      # idle | ally | dead | spirit
        self.volumar_dead = False
        self.wz = {'anim': 'Idle', 'at': 0.0, 'speed': 1.0, 'base': 'Idle', 'yaw': 0.0,
                   'cast_t': 2.5, 'heal_cd': 6.0, 'orb': 0.0}
        self.limbo_sky = None                       # (textura, giro) do céu de nebulosa do Limbo (GPU)
        self.limbo = None                           # o Limbo dos deuses antigos (fase9_limbo.py)
        self.limbo_fala = None                      # fala depois de um ritual, guardada até a cutscene acabar
        self.portal = None                          # portal para o Limbo, no mundo
        self.croma_n = 0                            # pigmentos devolvidos no Ritual da Cor (0..3)
        self.path_k = 1.0                           # visibilidade do caminho (some no caos, volta com Lineia)
        self.flash = 0.0                            # clarão branco das travessias de portal
        self.vignette = None
        self.seal_t = None                          # selamento de Vorax (depois de derrotado)
        self.seal_c = None                          # onde ficou o cristal com Vorax selado
        self.cool = 0
        self.dragon_dead = 0
        self.seen_flat = False
        self.hud_hint = ''
        # Restauração de Planícia (depois de Vorax): três rituais
        self.restored = set()
        self.ritual = None
        self.rituals = {}
        self.rise_t = None
        self.dim = 0.0
        self.dim_target = 0.0
        self.vfires = []
        self.shadow_mesh = None
        self.realista = False                       # Planícia transcendida (depois do Limbo): set_realista
        self.cam_blend = 0.0
        self._dt = 1 / 60
        self.base_concept = (self.concept_title, self.concept)
        self.restore_t = 0.0
        # aldeões 3D (surgem quando os reinos se erguem) e o passeio livre depois da restauração
        self.villagers = []
        self.vill_models = {k: MDL.load_anim('aldeao_' + k) for k in VILLAGER_KINDS}
        marco(0.86)
        self.vill_h = {k: float(m.pose('hi', 'idle', 0)[0][:, 1].max()) for k, m in self.vill_models.items()}
        self.volumar_pos = VOLUMAR_POS.copy()
        self.end_t = None
        self.firework_t = 2.0
        # nado nos lagos
        self.dive = 0.0                             # 0 = boiando .. 1 = mergulhado (CTRL)
        self.eye_y = None                           # altura do olho, suavizada
        self.in_water = False
        self.underwater = False
        self.ripples = []                           # ondinhas na superfície: [x, z, idade]
        # Sir Lineu 3D: corpo, braços em primeira pessoa e balanço da câmera ao andar
        self.load_lineu()
        if self.gpu:
            self.prewarm_gpu()

    # ------------------------------------------------------------- renderizador
    @property
    def gpu(self):
        return getattr(self.r, 'gpu', False)

    def full(self, m):
        """Malha usada para desenhar: na GPU, a completa (até 4x mais faces); no software, a simplificada."""
        return m if self.gpu else (m.lod or m)

    def prewarm_gpu(self):
        """Desenha 2 quadros fora da tela ainda no carregamento: o driver compila os shaders e a geometria
        sobe para a GPU aqui, e não no primeiro quadro do jogo (que travava ~0,6 s na Iris Xe)."""
        scratch = self.game.screen.copy()
        grab, vis = pygame.event.get_grab(), pygame.mouse.get_visible()
        try:
            for _ in range(2):
                self.on_draw(scratch)
        except Exception as e:                       # sem GPU utilizável: segue no software desde já
            if self.gpu:
                self.fallback_software(e)
        pygame.event.set_grab(grab)
        pygame.mouse.set_visible(vis)
        self._grabbed = grab

    def make_renderer(self):
        """Configurações -> Renderização: 'gpu' (padrão) usa o GPURenderer3D (engine/render_gpu.py, Z-buffer na
        GPU); 'software' usa o Renderer3D (pintor, tudo na CPU). Se a GPU não puder ser usada (ModernGL ausente,
        sem OpenGL 3.3, falha do driver), a fase continua com o Renderer3D e avisa o jogador."""
        self.render_note = None
        st = self.game.settings
        if st.get('render', 'gpu') == 'gpu':
            try:
                from engine.render_gpu import GPURenderer3D
                return GPURenderer3D(VIEW, fov=65, near=0.15, far=400, samples=st.get('msaa', 0))
            except Exception as e:
                self.render_note = 'GPU indisponível: usando o renderizador por software'
                print('[Fase IX]', self.render_note, '-', e)
                self.toast(self.render_note, None, 4.0)
        return Renderer3D(VIEW, fov=65, near=0.15, far=400)

    def fallback_software(self, err):
        """Erro da GPU durante o jogo: troca para o Renderer3D sem perder o estado da câmera e da luz."""
        old = self.r
        r = Renderer3D(VIEW, fov=old.fov, near=old.near, far=old.far)
        for k in ('fog_color', 'fog_start', 'fog_end', 'fog_max', 'light', 'ambient', 'hq', 'spec', 'dim'):
            setattr(r, k, getattr(old, k))
        r.V, r.eye = old.V, old.eye
        try:
            old.release()
        except Exception:
            pass
        self.r = r
        self.render_note = 'Erro na GPU: a fase continua no renderizador por software'
        print('[Fase IX]', self.render_note, '-', err)
        self.toast(self.render_note, C['red'], 4.0)

    def close(self):
        """Ao sair da fase (Game troca de cena): libera os recursos da GPU e esvazia os caches de classe do
        Renderer3D, que guardavam referências às malhas desta fase depois que ela já tinha saído."""
        audio.get().stop_positional()
        audio.get().loop('amb_fire', False)
        if self.gpu:
            self.r.release()
        Renderer3D._group_cache.clear()
        Renderer3D._carr.clear()

    # ------------------------------------------------------------------ mundo
    def build_world(self):
        rnd = random.Random(11)
        def L(name):
            """Modelos do cenário. As construções vêm montadas de peças modulares (tools/bake_cenario.py) e
            não passam por remove_debris: estandartes, grades e janelas são peças pequenas de propósito."""
            if name == 'pine':                   # o pinheiro é procedural (ver pine_mesh)
                return self.veg_model('pine')
            return MDL.load(name)
        self.props = []          # (modelo, matriz, (x, z), cull)
        self.colliders = []      # (x, z, raio)
        self.boxes = []          # caixas orientadas (x, z, cos, sen, meia-largura, meia-profundidade): pedras e montanhas
        self.flat = []           # construções 3D esmagadas pelo feitiço (escala Y animada)
        self.veg = []            # árvores e arbustos (desenhados nos blocos estáticos, ver build_chunks)

        def add(name, x, z, s, ry=0.0, sy=None, col=0.0, cull=True, y=0.0, box=False):
            m = L(name)
            M = cg.T3(x, y, z) @ cg.Ry(ry) @ cg.S3(s, s if sy is None else sy, s)
            self.props.append((m, M, (x, z), cull))
            if col:
                self.colliders.append((x, z, col))
            if box:                                  # colisão pela caixa do próprio modelo, girada junto
                self.boxes.append(self.model_box(m, x, z, s, ry))
            return M

        def flat(name, x, z, s, ry=0.0, sy=0.07):
            m = L(name)
            # colide depois de erguida: construções pela caixa do modelo, árvores só pelo tronco
            box = (x, z, 1.0, 0.0, 0.5, 0.5) if name in ('oak', 'oak_autumn', 'pine') else \
                self.model_box(m, x, z, s, ry, shrink=0.8)
            self.flat.append({'m': m, 'x': x, 'z': z, 's': s, 'ry': ry, 'sy': sy, 'ph': rnd.uniform(0, 6), 'box': box})

        # chão próximo: lajotas com variação suave de verde + chão distante gigante
        s = 12.0 * K
        verts, faces, cols = [], [], []
        lake_box = [(cx - ax * 1.25 - 2, cx + ax * 1.25 + 2, cz - az * 1.25 - 2, cz + az * 1.25 + 2)
                    for cx, cz, ax, az in LAKES]

        def cell(xa, za, size, col):
            """Lajota do chão. Perto de um lago ela é SUBDIVIDIDA (quadtree) até 0,5 m, e as células que caem
            inteiras dentro do buraco do lago são descartadas: o chão ganha um furo com o contorno da margem."""
            near = any(xa < x1 and xa + size > x0 and za < z1 and za + size > z0 for x0, x1, z0, z1 in lake_box)
            if near:
                inside = [lake_u(xa + fx * size, za + fz * size, HOLE_PAD) < 1
                          for fx in (0, 0.5, 1) for fz in (0, 0.5, 1)]
                if size > 0.6 and (size > 4.6 or (any(inside) and not all(inside))):
                    h = size / 2
                    for dx, dz in ((0, 0), (h, 0), (0, h), (h, h)):
                        cell(xa + dx, za + dz, h, col)
                    return
                if all(inside):
                    return
            b = len(verts)
            verts.extend([(xa, 0, za), (xa, 0, za + size), (xa + size, 0, za + size), (xa + size, 0, za)])
            faces.append((b, b + 1, b + 2, b + 3))
            cols.append(col)

        for i in range(-9, 9):
            for j in range(-5, 13):
                xa, za = i * s, j * s
                g = int(9 * math.sin(xa / K * 0.045 + 1.3) + 8 * math.cos(za / K * 0.06) + rnd.randint(-5, 5))
                cell(xa, za, s, (86 + g, 160 + g, 72 + g // 2))
        self.ground = (np.array(verts, dtype=float), faces, cols)
        fv = np.array([(-500, -0.05, -500), (-500, -0.05, 500), (500, -0.05, 500), (500, -0.05, -500)], dtype=float)
        self.far_ground = (fv, [(0, 1, 2, 3)])
        pv, pf = cg.box(3.6, 0.04, PATH_Z[1] - PATH_Z[0])
        self.path = (pv, pf, cg.T3(0, 0.02, (PATH_Z[0] + PATH_Z[1]) / 2))
        # lagos: malha polar (anéis x setores) com margem de areia seca e molhada; a cor da água é
        # calculada a cada quadro (profundidade, reflexo do céu por Fresnel, brilho do sol e espuma)
        # na GPU a malha é bem mais fina (contorno liso); no software, a de sempre
        res = dict(rings=18, N=144) if self.gpu else {}
        self.lakes = [self.build_lake(cx, cz, ax, az, **res) for cx, cz, ax, az in LAKES]
        # o reino 3D de Volumar: castelo central, moinho, torres de vigia e aldeia
        # colisão: CASTLE_BOX (ver in_castle). Fica fora dos blocos estáticos: na Planícia transcendida é trocado
        # pelo castle_big_aberto (draw_castelo), com as estátuas dos criadores no pátio
        self.castle_M = add('castle_big', CASTLE[0], CASTLE[2], 8.0, ry=180)
        self.build_criadores()
        self.build_portal_limiar()
        self.mill_pos = at(-28.0, 34.0)
        add('mill', *self.mill_pos, 6.0, ry=30, col=3.0)
        add('watchtower', *at(36, 40), 5.0, ry=-40, col=2.0)
        add('watchtower', *at(72, -32), 5.0, ry=20, col=2.0)
        add('watchtower', *at(-74, 86), 5.0, ry=140, col=2.0)
        add('house', *at(-14, 14), 4.0, ry=20, col=3.2)
        add('house_b', *at(-21, 22), 4.0, ry=-15, col=3.2)
        add('house_b', *rel(HAMLET, 0, 8), 4.0, ry=200, col=3.2)
        add('well', *at(-16, 6), 2.6, col=1.4)
        # reinos achatados: imagens 2D no chão + construções esmagadas + escombros
        self.kingdoms = []
        for k in KINGDOMS:
            img = self.kingdom_image(k['kind'])
            tex = surf_to_rgba(img)
            w = k['w']
            h = w * img.get_height() / img.get_width() * STRETCH
            x, z = k['c']
            origin = (x - w / 2, 0.06, z - h / 2)
            self.kingdoms.append({'name': k['name'], 'tex': tex, 'o': origin, 'w': w, 'h': h, 'c': (x, z),
                                  'folk': k['folk']})
        # escombros de cada reino: deslocamentos a partir do centro do reino (ficam colados ao desenho)
        kc = [k['c'] for k in KINGDOMS]
        flat('house', *rel(kc[0], -13, -13), 4.0, ry=40)                 # Vila de Planícia
        flat('house_b', *rel(kc[0], 13, -14), 4.0, ry=-25, sy=0.06)
        flat('castle', *rel(kc[1], 16, 14), 6.5, ry=10, sy=0.08)         # Castelo de Planícia
        flat('watchtower', *rel(kc[1], -16, 14), 4.0, ry=80, sy=0.06)
        flat('house', *rel(kc[2], 12, 9), 4.0, ry=-60)                   # Fazenda Plana
        flat('mill', *rel(kc[2], -10, -13), 5.0, ry=15, sy=0.05)
        flat('house', *rel(kc[3], -16, 14), 4.0, ry=30)                  # Burgo de Pixelburgo
        flat('house_b', *rel(kc[3], 0, 16), 4.0, ry=-10, sy=0.06)
        flat('watchtower', *rel(kc[3], 17, -12), 4.5, ry=50, sy=0.05)
        flat('oak', *rel(kc[4], -12, 16), 8.0, ry=40, sy=0.04)           # Bosque dos Cogumelos: até as árvores
        flat('pine', *rel(kc[4], 4, 15), 9.0, ry=10, sy=0.04)
        flat('oak_autumn', *rel(kc[4], 16, 2), 8.0, ry=200, sy=0.04)
        flat('watchtower', *rel(kc[5], -16, 15), 4.5, ry=10, sy=0.05)    # Cripta de Retângula
        flat('house', *rel(kc[5], 16, 14), 4.0, ry=70)
        flat('house', *rel(kc[6], 14, 10), 4.0, ry=-30)                  # Forja de Vetória
        flat('house_b', *rel(kc[6], -14, 11), 4.0, ry=45, sy=0.06)
        for c, (dx, dz, sc, ry) in zip(kc, [(-9, -15, 2.5, 70), (10, -12, 2.8, 10), (9, -5, 2.0, 200), (12, 14, 2.4, 120),
                                            (-6, -12, 2.2, 300), (12, -12, 2.6, 30), (-8, -12, 2.4, 160)]):
            add('rocks', *rel(c, dx, dz), sc, ry=ry, box=True)
        # altares dos cristais: círculo de pedras, uma torre esmagada e árvores amaldiçoadas
        for ax, az in ALTARS:
            for k in range(6):
                a = 2 * math.pi * k / 6 + 0.3
                add('rocks', ax + 4.4 * math.cos(a), az + 4.4 * math.sin(a), 1.7, ry=rnd.uniform(0, 360), box=True)
            flat('watchtower', ax + (9 if ax < 50 else -9), az + 6, 4.5, ry=rnd.uniform(0, 360), sy=0.06)
        self.build_decor()
        self.build_vegetation(rnd, add)
        # montanhas no horizonte
        for i in range(10):
            a = 2 * math.pi * (i + 0.3) / 10
            # a borda de baixo do modelo baixado não é plana (vértices até ~0,05 da altura acima de y = 0): na escala
            # das montanhas isso vira metros de vão e elas pareciam flutuar. Afundadas 7% da altura no chão.
            ms = rnd.uniform(44, 60) * K
            add('mountain', 176 * K * math.cos(a), 44 * K + 176 * K * math.sin(a), ms,
                ry=rnd.uniform(0, 360), box=True, y=-0.07 * ms)
        self.build_chunks()
        self.build_grass(rnd)
        if self.gpu:
            self.r.set_grass(self.grass)            # grama numa malha só; o vento balança no shader
        self.ritual_castle = next(f for f in self.flat if f['m'] is L('castle'))
        # pessoas 2D andando nos reinos achatados
        self.people = []
        for ki, kg in enumerate(self.kingdoms):
            for spr in kg['folk']:
                img = self.assets.sprite(spr, 1)
                tex = surf_to_rgba(img)
                self.people.append({'k': ki, 'u': rnd.uniform(0.1, 0.9), 'dir': rnd.choice((-1, 1)),
                                    'speed': rnd.uniform(0.025, 0.05), 'tex': tex, 'tex_f': tex[::-1].copy(),
                                    'ph': rnd.uniform(0, 6), 'spr': spr, 'wait': 0.0})
        # nuvens
        self.clouds = []
        for i in range(9):
            a = 2 * math.pi * i / 9 + rnd.uniform(-0.2, 0.2)
            self.clouds.append((np.array([200 * K * math.cos(a), rnd.uniform(55, 85) * K, 12 + 200 * K * math.sin(a)]),
                                rnd.uniform(35, 60) * K, rnd.randint(0, 10 ** 6)))
        # personagens 3D
        self.wiz = self.recolor_wizard(L('volumar'))
        # Volumar ANIMADO (Quaternius, RPG Characters - Wizard): esqueleto convertido por tools/bake_gltf.py
        self.wiz_anim = MDL.load_anim('volumar_anim')
        self.wiz_lv = 'hi' if (self.hq and self.gpu) else 'lo'
        wrest = self.wiz_anim.pose('hi', 'Idle', 0)[0]
        self.wiz_head = int(np.argmax(wrest[:, 1]))                 # topo da cabeça: onde vai o chapéu
        self.wiz_spirit_cols = {lv: [(int(c[0] * 0.3 + 150), int(c[1] * 0.3 + 200), int(c[2] * 0.2 + 225))
                                     for c in self.wiz_anim.levels[lv][2]] for lv in ('hi', 'lo')}
        self.vorax = MDL.load_anim('vorax_anim')
        self.vorax_lv = 'hi' if self.hq else 'lo'
        rest = self.vorax.pose('hi', 'Flying', 0)[0]
        self.vorax_mid = float(rest[:, 1].max()) / 2          # centro vertical (o modelo é apoiado em y = 0)
        self.vorax_snout = int(np.argmax(rest[:, 2]))          # vértice mais à frente: ponta do focinho
        # peito: vértice mais baixo da linha central, logo atrás do pescoço (onde pulsa o último cristal)
        zmax = float(rest[:, 2].max())
        chest = np.nonzero((np.abs(rest[:, 0]) < 0.03) & (rest[:, 2] > 0.05 * zmax) & (rest[:, 2] < 0.4 * zmax))[0]
        self.vorax_heart = int(chest[np.argmin(rest[chest, 1])]) if len(chest) else self.vorax_snout
        # no ar o modelo é apoiado em y = 0 pela pose de voo; em terra (Idle) as patas descem abaixo disso.
        # Guardamos, por grupo, o centro e o ponto mais baixo da pose inicial: d['p'] é sempre o CENTRO do corpo
        idle = self.vorax.pose('hi', 'Idle', 0)[0]
        self.vorax_cy = {'air': self.vorax_mid, 'ground': float(idle[:, 1].max() + idle[:, 1].min()) / 2}
        self.vorax_low = {'air': 0.0, 'ground': float(idle[:, 1].min())}
        self.vorax_lift = DRAGON_SCALE * (self.vorax_cy['ground'] - self.vorax_low['ground'])   # centro acima do chão
        self.vorax_reach = DRAGON_SCALE * float(idle[:, 2].max())                              # do centro ao focinho
        n = 14                                                       # disco (chão queimado, alerta de meteoro)
        self.disc = (np.array([[0, 0, 0]] + [[math.cos(2 * math.pi * i / n), 0, math.sin(2 * math.pi * i / n)]
                                             for i in range(n)], float),
                     [(0, (i + 1) % n + 1, i + 1) for i in range(n)])
        self._flash_cols = {}
        self.hat = L('hat')                    # chapéu de mago (Poly by Google, CC-BY 3.0)
        self.blades = L('mill_blades')
        # eixo das pás: na altura de 0.95 (unidades do moinho), logo à frente do ponto mais avançado do
        # moinho (o beiral do telhado) - calculado do próprio modelo baixado
        mv = L('mill').verts
        self.mill_hub = (0.95 * 6.0, (float(mv[:, 2].min()) - 0.05) * 6.0)
        self.crystal_m = L('crystal')          # Crystal (iPoly3D, CC0): prismas, já tingidos de ciano
        cm = self.crystal_m
        shade = np.array([sum(c) / 3 for c in cm.cols], dtype=float)
        shade = shade / shade.max()
        # cristal flutuante sem iluminação (parece emitir luz): cada face recebe um tom pela sua normal em
        # relação a uma luz fixa NO MODELO - como ela gira junto com o cristal, as facetas cintilam ao girar
        P = cm.verts[np.array([f[:3] for f in cm.faces])]
        fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        kf = 0.55 + 0.6 * np.clip(fn @ cg.normalize((0.5, 0.45, 0.75)), 0, 1)
        self.crystal_glow = [tuple(int(min(255, v * k)) for v in (120, 228, 255)) for k in kf]
        self.crystal_cols = {k: [tuple(int(min(255, v * (0.45 + 0.75 * s_))) for v in col) for s_ in shade]
                             for k, col in ALTAR_COL.items()}
        self.cloud_m = L('cloud')              # Cloud (Quaternius, CC0)
        self.shadow_box = cg.box(8, 0.02, 5)
        self.fireworks = [PX.Emitter((0, 0, 0), rate=0, max_n=220, life=(1.0, 1.8), speed=(5.0, 9.0), direction=None,
                                     gravity=(0, -3.0, 0), drag=0.6, colors=c, size=(0.32, 0.08), seed=90 + i)
                          for i, c in enumerate([((0, (255, 255, 230)), (0.3, (255, 210, 80)), (1, (200, 70, 20))),
                                                 ((0, (255, 240, 255)), (0.3, (255, 110, 200)), (1, (130, 30, 120))),
                                                 ((0, (240, 255, 255)), (0.3, (110, 220, 255)), (1, (30, 80, 180)))])]
        # partículas da batalha (emissão por rajadas)
        self.pfx = {
            'flame': PX.Emitter((0, 0, 0), rate=0, max_n=420, life=(0.35, 0.8), speed=(0.5, 2.5), direction=None,
                                gravity=(0, 1.5, 0), jitter=1.5, colors=PX.FIRE, size=(0.45, 0.08), seed=1),
            'spark': PX.Emitter((0, 0, 0), rate=0, max_n=360, life=(0.25, 0.7), speed=(2.0, 9.0), direction=None,
                                gravity=(0, -6, 0), colors=PX.SPARK, size=(0.14, 0.03), seed=2),
            'dust': PX.Emitter((0, 0, 0), rate=0, max_n=320, life=(1.2, 2.6), speed=(1.5, 7.0), direction=(0, 1, 0),
                               spread=0.9, gravity=(0, -2.5, 0), drag=0.8, colors=PX.DUST, size=(0.5, 1.1), seed=3),
            'magic': PX.Emitter((0, 0, 0), rate=0, max_n=300, life=(0.8, 1.8), speed=(1.0, 5.0), direction=(0, 1, 0),
                                spread=0.8, gravity=(0, 1.2, 0), drag=0.6, colors=PX.MAGIC, size=(0.2, 0.04), seed=4),
            # sopro de fogo de Vorax: jato estreito e rápido, que perde velocidade pelo arrasto e sobe (gás quente)
            'breath': PX.Emitter((0, 0, 0), rate=0, max_n=1100, life=(0.45, 0.8), speed=(26.0, 34.0), direction=None,
                                 spread=0.07, gravity=(0, 3.0, 0), drag=0.9, colors=PX.FIRE, size=(0.55, 0.15), seed=5),
        }
        self.pfx['breath'].glow = True
        # respingos de água (entrar no lago, andar no raso, voltar à tona)
        self.pfx['splash'] = PX.Emitter((0, 0, 0), rate=0, max_n=260, life=(0.4, 0.9), speed=(1.2, 3.6),
                                        direction=(0, 1, 0), spread=0.7, gravity=(0, -9.0, 0), drag=0.3,
                                        colors=((0.0, (250, 254, 255)), (0.5, (190, 225, 240)), (1.0, (120, 170, 200))),
                                        size=(0.09, 0.04), seed=9)
        # magias de Volumar: três paletas (violeta, dourado e azul), brilho aditivo
        gold = ((0.0, (255, 255, 235)), (0.4, (255, 215, 110)), (1.0, (170, 110, 30)))
        blue = ((0.0, (245, 255, 255)), (0.4, (140, 215, 255)), (1.0, (40, 90, 200)))
        for name, cols, seed in (('arc_violet', PX.MAGIC, 6), ('arc_gold', gold, 7), ('arc_blue', blue, 8)):
            self.pfx[name] = PX.Emitter((0, 0, 0), rate=0, max_n=900, life=(0.4, 0.9), speed=(1.0, 5.0), direction=None,
                                        spread=0.3, gravity=(0, 0.5, 0), drag=0.6, colors=cols, size=(0.35, 0.06),
                                        seed=seed)
            self.pfx[name].glow = True

    # ================================================================ LAGOS
    lake_edge = staticmethod(lake_edge)

    def build_criadores(self):
        """As estátuas de Adrian, João Francisco e Matheus (tools/bake_criadores.py) e as caixas de colisão do
        castelo aberto. Só aparecem e só colidem com a Planícia transcendida."""
        self.criadores = []
        self.criador_boxes = []
        for nome, dx, dz, ry in CRIADORES:
            m = MDL.load(nome)
            x, z = CASTLE[0] + dx, CASTLE[2] + dz
            M = cg.T3(x, 0.0, z) @ cg.Ry(ry) @ cg.S3(CRIADOR_ESCALA, CRIADOR_ESCALA, CRIADOR_ESCALA)
            self.criadores.append((m, M, (x, z)))
            self.criador_boxes.append(self.model_box(m, x, z, CRIADOR_ESCALA, ry, shrink=1.0))
        self.castle_boxes = [(CASTLE[0] + cx, CASTLE[2] + cz, 1.0, 0.0, hx, hz) for cx, cz, hx, hz in CASTLE_PAREDES]

    def castelo_aberto(self):
        return len(self.restored) >= len(LB.GODS) and self.state != 'limbo'

    def draw_castelo(self, r, eye, cut):
        """O castelo de Volumar (fechado, ou aberto na Planícia transcendida) e, aberto, as estátuas no pátio."""
        aberto = self.castelo_aberto()
        m = self.full(MDL.load('castle_big_aberto' if aberto else 'castle_big'))
        if math.hypot(CASTLE[0] - eye[0], CASTLE[2] - eye[2]) - 26 < cut and r.visible((CASTLE[0], 10.0, CASTLE[2]), 28.0):
            r.mesh(m.verts, m.faces, self.castle_M, (200, 200, 200), colors=m.cols, cull=True, static=True)
        if not aberto:
            return
        for mm, M, (x, z) in self.criadores:
            dist = math.hypot(x - eye[0], z - eye[2])
            if dist > min(cut, 120.0) or not r.visible((x, 2.5, z), 3.2):
                continue
            # na GPU, a malha completa até ~45 m (o rosto aparece); longe, e sempre no software, a simplificada
            q = mm if (self.gpu and dist < 45.0) else (mm.lod or mm)
            r.mesh(q.verts, q.faces, M, (200, 200, 200), colors=q.cols, cull=True, static=True)

    def build_portal_limiar(self):
        """O Portal do Limiar nas duas versões (a transcendida aparece quando as cinco Artes voltam), as pedras
        que boiam em volta e a grade da luz do vão (cores animadas a cada quadro)."""
        self.plim = {}
        for v in ('limiar', 'transcendido'):
            d = np.load(os.path.join(MDL.MODEL_DIR, f'portal_{v}_pedras.npz'))
            self.plim[v] = {'m': MDL.load(f'portal_{v}'), 'pv': d['v'].astype(float), 'pf': MDL._unpack(d['n'], d['f']),
                            'pc': [tuple(int(x) for x in c) for c in d['c']], 'peca': d['peca'],
                            'ctr': d['centros'].astype(float)}
        px, pz = PORTAL_POS
        self.boxes.append((px, pz, 1.0, 0.0, 3.75, 2.15))      # degraus e colunas: não se atravessa o portal
        w, y0, y1 = PORTAL_LUZ
        nx, ny = (26, 40) if self.gpu else (14, 22)     # a grade mais fina deixa o redemoinho liso na GPU
        us, vs = np.linspace(-w / 2, w / 2, nx + 1), np.linspace(y0, y1, ny + 1)
        V = np.array([(u, y, 0.0) for y in vs for u in us], float)
        F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
        cu = np.array([(us[i] + us[i + 1]) / 2 for j in range(ny) for i in range(nx)]) / (w / 2)
        cv = (np.array([(vs[j] + vs[j + 1]) / 2 for j in range(ny) for i in range(nx)]) - (y0 + y1) / 2) / ((y1 - y0) / 2)
        self.plim_luz = (V, F, np.hypot(cu, cv), np.arctan2(cv, cu))
        self.plim_M = cg.T3(px, 0.0, pz)
        # brilho aditivo: halo em volta do vão (GPU) e a luz derramada nos degraus e no chão (os dois renderizadores)
        self.plim_halo = self.glow_texture(128, 128, lambda u, v: np.exp(-((u / 0.40) ** 2 + (v / 0.46) ** 2) * 2.6))
        ang = lambda u, v: np.arctan2(v, u)
        self.plim_raios = self.glow_texture(
            256, 256, lambda u, v: (0.55 + 0.45 * np.cos(ang(u, v) * 12) ** 8) * np.exp(-np.hypot(u, v) * 3.2)
            * np.clip(1.4 - np.hypot(u, v) * 1.6, 0, 1))
        self.plim_chao = self.glow_texture(128, 128, lambda u, v: np.exp(-(u / 0.48) ** 2 * 2.5) *
                                           np.exp(-((v + 1.0) / 1.15) ** 2 * 2.2))
        # partículas que saem do vão e sobem devagar (pó de ouro / pó de luz)
        y0, y1 = PORTAL_LUZ[1], PORTAL_LUZ[2]
        mk = lambda cols, seed: PX.Emitter((px, (y0 + y1) / 2, pz + 0.1), rate=0, max_n=420, life=(2.2, 4.0),
                                           speed=(0.25, 0.9), direction=(0, 0.3, 1), spread=0.55,
                                           gravity=(0, 0.28, 0), drag=0.35, box=(w * 0.9, (y1 - y0) * 0.9, 0.1),
                                           colors=cols, size=(0.11, 0.02), seed=seed)
        self.plim_fx = {
            'limiar': mk(((0.0, (255, 250, 220)), (0.35, (255, 205, 90)), (1.0, (150, 90, 20))), 41),
            'transcendido': mk(((0.0, (255, 255, 255)), (0.3, (255, 236, 170)), (0.7, (255, 200, 110)),
                                (1.0, (120, 90, 160))), 42)}
        for em in self.plim_fx.values():
            em.glow = True
        self.plim_acc = 0.0

    @staticmethod
    def glow_texture(w, h, fn, col=(255, 240, 210)):
        """Textura RGBA de brilho: fn(u, v) em [-1, 1]^2 -> intensidade 0..1 (cor pré-multiplicada)."""
        u, v = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h), indexing='ij')
        k = np.clip(fn(u, v), 0, 1)
        out = np.zeros((w, h, 4), np.uint8)
        for i in range(3):
            out[..., i] = (k * col[i]).astype(np.uint8)
        out[..., 3] = (k * 255).astype(np.uint8)
        return out

    def update_portal_limiar(self, dt):
        if not hasattr(self, 'plim_fx') or self.state == 'limbo':
            return
        if math.hypot(self.pos[0] - PORTAL_POS[0], self.pos[2] - PORTAL_POS[1]) > 90:
            return
        trans = len(self.restored) >= len(LB.GODS)
        em = self.plim_fx['transcendido' if trans else 'limiar']
        self.plim_acc += dt * (30.0 if trans else 14.0)
        n = int(self.plim_acc)
        if n:
            self.plim_acc -= n
            em.burst(n)
        for e in self.plim_fx.values():
            e.update(dt)

    def draw_portal_limiar(self, r, eye):
        px, pz = PORTAL_POS
        if math.hypot(eye[0] - px, eye[2] - pz) > 260:
            return
        trans = len(self.restored) >= len(LB.GODS)
        P = self.plim['transcendido' if trans else 'limiar']
        m = self.full(P['m'])
        r.mesh(m.verts, m.faces, self.plim_M, (200, 190, 170), colors=m.cols)
        # luz do vão
        V, F, rad, ang = self.plim_luz
        t = self.t
        gpu = getattr(r, 'gpu', False)
        if trans:
            cols = self.portal_iris(rad, ang, t)
        else:                                 # limiar: redemoinho lento de ouro, como na tela de carregamento
            k = 0.5 + 0.5 * np.sin(rad * 7.0 - t * 2.2 + ang * 2.0 + np.sin(t * 0.7) * 0.8)
            k = k * (1.0 - 0.35 * np.clip(rad - 0.6, 0, 1))
            a, b = np.array([246, 170, 60]), np.array([255, 236, 150])
            cols = a[None, :] * (1 - k[:, None]) + b[None, :] * k[:, None]
        cols = [tuple(int(x) for x in c) for c in np.clip(cols, 0, 255)]
        r.mesh(V, F, self.plim_M, (255, 220, 140), colors=cols, cull=False, light=False)
        w, y0, y1 = PORTAL_LUZ
        yc = (y0 + y1) / 2
        pulso = 0.5 + 0.5 * math.sin(t * 1.7)
        if gpu:
            # halo em volta do vão (passa por cima das colunas) e, no transcendido, raios girando devagar
            hw, hh = (8.5, 10.5) if trans else (7.0, 9.0)
            o = np.array([px - hw / 2, yc - hh / 2, pz + 0.95])     # à frente das colunas: a luz as banha
            r.decal(o, (hw, 0, 0), (0, hh, 0), self.plim_halo, layer=1.0,
                    light=(1.0 + 0.2 * pulso) if trans else (0.5 + 0.1 * pulso), glow=True)
            if trans:
                q = math.radians(t * 6.0)
                R2 = 11.0
                U = np.array([math.cos(q), math.sin(q), 0.0]) * R2
                Vv = np.array([-math.sin(q), math.cos(q), 0.0]) * R2
                c = np.array([px, yc, pz + 1.0])
                r.decal(c - (U + Vv) / 2, U, Vv, self.plim_raios, layer=1.0, light=0.5 + 0.12 * pulso, glow=True)
        # a luz derramada nos degraus (topo, y = 0,54) e no chão à frente
        lk = (0.85 + 0.15 * pulso) if trans else (0.5 + 0.1 * pulso)
        r.decal((px - 2.9, 0.555, pz - 0.05), (5.8, 0, 0), (0, 0, 1.4), self.plim_chao, layer=0.6, light=lk, glow=True)
        r.decal((px - 4.6, 0.04, pz + 2.1), (9.2, 0, 0), (0, 0, 6.5), self.plim_chao, layer=0.55, light=lk * 0.8,
                glow=True)
        # runas e pentagrama acesos (transcendido): pulsam um depois do outro
        if trans:
            for j, (rx, ry, rz) in enumerate(PORTAL_RUNAS):
                kk = 0.5 + 0.5 * math.sin(t * 2.4 - j * 0.7)
                col = tuple(int(x) for x in PORTAL_DEUSES[j % 5])
                r.sphere(np.array([px + rx, ry, pz + rz]), 0.045 + 0.04 * kk, col)
            mx, my, mz = PORTAL_MEDALHAO
            r.sphere(np.array([px + mx, my, pz + mz]), 0.14 + 0.04 * pulso, (255, 236, 170))
            r.sphere(np.array([px, yc, pz + 0.15]), 0.30 + 0.08 * pulso, (255, 252, 240))   # coração da luz
        self.plim_fx['transcendido' if trans else 'limiar'].draw(r)
        # pedras e cristais: cada um boia e gira sozinho
        n = len(P['ctr'])
        i = np.arange(n)
        boia = 0.16 * np.sin(t * 1.1 + i * 1.7)
        giro = np.radians(t * (18.0 + 9.0 * (i % 5)) + i * 40.0)
        g = giro[P['peca']]
        c, s_ = np.cos(g), np.sin(g)
        lv = P['pv']
        wv = np.stack([lv[:, 0] * c + lv[:, 2] * s_, lv[:, 1], -lv[:, 0] * s_ + lv[:, 2] * c], axis=1)
        ctr = P['ctr'].copy()
        ctr[:, 1] += boia
        # array novo a cada quadro: na GPU, o mesmo array seria tomado por malha estática
        r.mesh(wv + ctr[P['peca']], P['pf'], self.plim_M, (150, 150, 150), colors=P['pc'])

    @staticmethod
    def portal_iris(rad, ang, t):
        """Luz do portal transcendido, cor por face: núcleo branco que pulsa, cinco braços em espiral (as cores dos
        cinco deuses) girando em volta dele e ondas de luz que correm para o centro; borda em ouro."""
        rot = ang - t * 0.55 + rad * 2.6                                   # espiral girando
        braco = 0.5 + 0.5 * np.cos(rot * 5.0)                              # cinco braços
        braco = braco ** 2.2
        onda = 0.5 + 0.5 * np.sin(rad * 11.0 + t * 3.4)                    # ondas correndo para dentro
        # deus de cada braço: o setor da espiral (interpola entre vizinhos para a cor correr lisa)
        x = (rot / (2 * np.pi) * 5.0) % 5.0
        i0 = np.floor(x).astype(int) % 5
        f = (x - np.floor(x))[:, None]
        deus = PORTAL_DEUSES[i0] * (1 - f) + PORTAL_DEUSES[(i0 + 1) % 5] * f
        ouro = np.array([255, 200, 110], float)
        branco = np.array([255, 253, 246], float)
        nucleo = np.exp(-(rad / (0.30 + 0.05 * math.sin(t * 2.0))) ** 2)[:, None]
        # base: ouro claro; os braços puxam para a cor do deus (mais forte longe do centro), as ondas clareiam
        tinta = (braco * np.clip(rad * 1.4, 0, 1) * 0.85)[:, None]
        c = ouro[None, :] * (1 - tinta) + deus * tinta
        c = c * (0.78 + 0.22 * onda[:, None]) + 40.0 * (braco * onda)[:, None]
        c = c * (1 - nucleo) + branco[None, :] * nucleo
        borda = np.clip((rad - 0.82) / 0.3, 0, 1)[:, None]                 # cantos do vão: ouro mais fundo
        c = c * (1 - borda) + np.array([235, 150, 60], float)[None, :] * borda
        return c

    def build_lake(self, cx, cz, ax, az, rings=6, N=44):
        """Malha polar da água: anel j (0 = centro) e setor i. O centro é um leque de triângulos e os
        demais anéis são quadriláteros. Guarda, por face, o centro (para o Fresnel e o brilho) e a
        posição relativa u = 0 (fundo, no meio) .. 1 (margem). Em volta, duas faixas: areia molhada e seca.
        O FUNDO é a mesma malha polar com y = -profundidade(u), um anel a mais na altura do chão (por baixo da
        areia, fechando o buraco do chão) e cor de areia molhada que escurece e esverdeia com a profundidade."""
        ang = [2 * math.pi * i / N for i in range(N)]
        verts = [(cx, WATER_Y, cz)]
        for j in range(1, rings + 1):
            t = j / rings
            for a in ang:
                k = self.lake_edge(a) * t
                verts.append((cx + ax * k * math.cos(a), WATER_Y, cz + az * k * math.sin(a)))
        idx = lambda j, i: 1 + (j - 1) * N + i % N
        faces, us = [], []
        for i in range(N):
            faces.append((0, idx(1, i + 1), idx(1, i)))
            us.append(0.5 / rings)
        for j in range(1, rings):
            for i in range(N):
                faces.append((idx(j, i), idx(j, i + 1), idx(j + 1, i + 1), idx(j + 1, i)))
                us.append((j + 0.5) / rings)
        V = np.array(verts, dtype=float)
        cen = np.array([V[list(f)].mean(axis=0) for f in faces])
        ring = lambda extra, y: np.array([(cx + (ax + extra) * self.lake_edge(a) * math.cos(a), y,
                                          cz + (az + extra) * self.lake_edge(a) * math.sin(a)) for a in ang])
        # areia molhada: começa 0,7 m DENTRO da água (uma prainha rasa que cobre o recorte do chão) e vai
        # até 0,55 m fora; a seca vai até 1,7 m
        shore, wet, dry = ring(-0.7, 0.02), ring(0.55, 0.022), ring(1.7, 0.015)
        band = lambda inner, outer, y: (np.vstack([inner * (1, 0, 1) + (0, y, 0), outer]),
                                        [(i, (i + 1) % N, N + (i + 1) % N, N + i) for i in range(N)])
        # fundo: mesmos anéis (y = -profundidade) + anel na altura do chão, além do buraco
        bed = V.copy()
        ub = np.concatenate([[0.0], np.repeat(np.arange(1, rings + 1) / rings, N)])
        bed[:, 1] = [-lake_depth(u) for u in ub]
        bed = np.vstack([bed, ring(HOLE_PAD + 0.25, -0.005)])
        bfaces = list(faces) + \
                 [(idx(rings, i), idx(rings, i + 1), 1 + rings * N + (i + 1) % N, 1 + rings * N + i) for i in range(N)]
        rng = np.random.default_rng(int(cx * 7 + cz))
        bcols = []
        for f in bfaces:
            d = -bed[list(f), 1].mean() / LAKE_DEPTH                  # 0 na margem .. 1 no fundo
            c = np.array((168, 146, 106)) * (1 - d) + np.array((74, 92, 70)) * d
            bcols.append(tuple(int(v) for v in np.clip(c * rng.uniform(0.93, 1.06), 0, 255)))
        # para a GPU: triângulos e u por vértice (a água é sombreada por pixel, ver render_gpu.WATER_FS)
        tris = np.array([t for f in faces for t in ([f] if len(f) == 3 else [(f[0], f[1], f[2]), (f[0], f[2], f[3])])])
        return {'tris': tris, 'vu': ub, 'v': V, 'f': faces, 'cen': cen, 'u': np.array(us), 'ang': np.arctan2(cen[:, 2] - cz, cen[:, 0] - cx),
                'wet': band(shore, wet, 0.024), 'dry': band(wet, dry, 0.016), 'bed': (bed, bfaces, bcols),
                'c': (cx, cz), 'r': max(ax, az) + 2}

    def draw_lakes(self, r, eye):
        t = self.t
        dim = self.dim
        sky = np.array(getattr(self, 'sky_top', (62, 112, 196)), dtype=float)
        horizon = np.array(r.fog_color, dtype=float)
        deep = np.array((22, 70, 132), dtype=float)          # (o renderizador já acinzenta tudo sem sol)
        shallow = np.array((58, 168, 178), dtype=float)
        L = np.asarray(r.light, dtype=float)
        for lk in self.lakes:
            cx, cz = lk['c']
            if math.hypot(cx - eye[0], cz - eye[2]) - lk['r'] > r.fog_end + 10 or                     not r.visible((cx, 0.0, cz), lk['r']):
                continue
            bv, bf, bc = lk['bed']
            r.mesh(bv, bf, None, (120, 120, 90), layer=0.2, colors=bc, static=True)
            r.mesh(lk['dry'][0], lk['dry'][1], None, (214, 196, 148), layer=0.3, light=False, cull=False)
            r.mesh(lk['wet'][0], lk['wet'][1], None, (164, 142, 104), layer=0.32, light=False, cull=False)
            if getattr(r, 'gpu', False):
                # translúcida: a GPU mistura a água com o fundo já desenhado (transmitância pela profundidade)
                r.water(lk['v'], lk['tris'], lk['vu'], t, sky, (14, 58, 78), (40, 132, 140), depth=LAKE_DEPTH)
                continue
            P, u = lk['cen'], lk['u']
            # profundidade: fundo azul no meio, turquesa raso perto da margem
            base = deep + (shallow - deep) * (u ** 1.6)[:, None]
            # normal das ondas: soma de senoides em x e z (só a normal muda; a malha continua plana)
            x, z = P[:, 0], P[:, 2]
            nx = 0.07 * np.sin(0.9 * x + 1.7 * t) + 0.05 * np.sin(1.6 * z - 2.3 * t + 0.4 * x)
            nz = 0.07 * np.cos(0.8 * z + 1.3 * t) + 0.05 * np.sin(1.4 * x + 2.1 * t - 0.3 * z)
            n = np.stack([-nx, np.ones_like(nx), -nz], axis=1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            vd = eye[None, :] - P
            vd /= np.linalg.norm(vd, axis=1, keepdims=True)
            # Fresnel (Schlick): de pé olhando para baixo vê-se o fundo; rasante, o lago espelha o céu
            ndv = np.clip((n * vd).sum(axis=1), 0, 1)
            fres = (0.04 + 0.96 * (1 - ndv) ** 5)[:, None]
            refl = horizon + (sky - horizon) * np.clip(1 - ndv, 0, 1)[:, None] * 0.6
            col = base * (1 - fres) + refl * fres
            # brilho do Sol (Blinn-Phong): só faces cujas ondas refletem o Sol na direção do olho
            hv = vd + L[None, :]
            hv /= np.linalg.norm(hv, axis=1, keepdims=True)
            spec = np.clip((n * hv).sum(axis=1), 0, 1) ** 220 * 2.2 * (1 - dim)
            col += spec[:, None] * np.array((255, 248, 225))
            # espuma: a faixa da margem pulsa devagar
            foam = np.clip((u - 0.84) / 0.16, 0, 1) * (0.35 + 0.25 * np.sin(1.4 * t + 3 * lk['ang']))
            col = col * (1 - foam[:, None]) + np.array((236, 244, 246)) * foam[:, None]
            r.mesh(lk['v'], lk['f'], None, (60, 120, 190), layer=0.4, light=False, cull=False,
                   colors=np.clip(col, 0, 255).astype(np.int32))

    def build_decor(self):
        """Chafarizes e braseiros com partículas. O chafariz é uma SUPERFÍCIE DE REVOLUÇÃO (um perfil
        girado em torno do eixo Y, como na Fase VIII); o braseiro também."""
        # A água faz parte do PERFIL da bacia (antes era um disco à parte sobre o fundo da bacia, e o pintor às
        # vezes desenhava o fundo por cima dela). Assim a malha é uma superfície fechada, desenhada só pelo
        # lado de fora (back-face culling), sem faces escondidas que possam "furar" a água.
        WATER_Y = 0.62
        basin = [(0, 0), (2.5, 0), (2.7, 0.75), (2.35, 0.8), (2.25, WATER_Y), (1.3, WATER_Y), (0.405, WATER_Y),
                 (0.34, 1.55), (0.95, 1.7), (1.0, 1.85), (0.82, 1.9), (0.18, 1.8), (0.12, 2.05), (0, 2.1)]
        water = {4, 5}                                     # segmentos do perfil que são água
        seg = 16
        self.fountain_mesh = self.revolve(basin, seg)
        self.fountain_cols = [(90, 150, 215) if k % (len(basin) - 1) in water else (172, 168, 160)
                              for k in range(len(self.fountain_mesh[1]))]
        bowl = [(0, 0), (0.32, 0), (0.12, 0.85), (0.5, 1.05), (0.72, 1.42), (0.62, 1.45), (0.42, 1.18), (0, 1.15)]
        self.brazier_mesh = self.revolve(bowl, 10)
        self.decor = []
        for i, (x, z) in enumerate([at(0.0, 9.0), HAMLET]):
            em = [PX.fountain((x, 2.1, z), seed=10 + i, basin=0.62)]
            self.decor.append({'kind': 'fountain', 'x': x, 'z': z, 'em': em, 'splash': em[0]})
            self.colliders.append((x, z, 2.9))
        # peças dos altares (usadas no Limbo), obelisco do relógio de sol e a marca dourada
        self.load_altar_parts()
        self.load_circles()
        ox, oz, oh = OBELISK
        self.obelisk_pos = np.array([ox, 0.0, oz])
        self.obelisk_h = oh
        self.obelisk_top = np.array([ox, oh, oz])
        om = MDL.load('obelisk')               # gnômon: Column Thin (Kenney, CC0), com altura 1 -> oh metros
        self.obelisk_mesh = (om.verts * oh, om.faces)
        self.obelisk_cols = om.cols
        self.obelisk_top = np.array([ox, oh + 0.2, oz])
        self.colliders.append((ox, oz, 1.2))
        Ls = RT.RitualLuz.SUN_T
        el, az = math.radians(Ls[1]), math.radians(Ls[0])
        Lt = np.array([math.cos(el) * math.sin(az), math.sin(el), math.cos(el) * math.cos(az)])
        self.marker = cg.planar_shadow(self.obelisk_top[None, :], Lt)[0]
        self.keep_clear = ([(self.marker[0], self.marker[2], 3.0), (PLAZA[0], PLAZA[1], 10.0)] +
                           [(OBELISK[0], OBELISK[1], 3.5)] +
                           [(NOZZLE[0], NOZZLE[1], 2.5)])
        self.ring_mesh = cg.revolution([(0.9, 0), (1.2, 0), (1.2, 0.02), (0.9, 0.02)], 16)
        self.nozzle_mesh = cg.cylinder(0.35, 0.7, 8)
        braziers = [rel((CASTLE[0], CASTLE[2]), -5.6, -20.6), rel((CASTLE[0], CASTLE[2]), 5.6, -20.6),  # ponte
                    at(-17.5, 17.5), at(-3.4, -20.0), rel(HAMLET, 4.0, 3.0)]
        for i, (x, z) in enumerate(braziers):
            em = [PX.fire((x, 1.42, z), 1.0, seed=20 + i), PX.smoke((x, 2.2, z), 1.0, seed=40 + i)]
            self.decor.append({'kind': 'brazier', 'x': x, 'z': z, 'em': em})
            self.colliders.append((x, z, 0.8))

    @staticmethod
    def revolve(profile, seg):
        """Superfície de revolução com as normais para FORA. O perfil começa no eixo, no chão, e vai para
        fora: a primeira face tem de apontar para baixo; se não apontar, todas são invertidas (a ordem dos
        vértices define o lado da face, e o back-face culling depende disso)."""
        v, f = cg.revolution(profile, seg)
        P = v[list(f[0])]
        n = np.cross(P[2] - P[0], P[3] - P[1])
        if n[1] > 0:
            f = [tuple(reversed(face)) for face in f]
        return v, f

    # ================================================================ SANTUÁRIOS
    def load_altar_parts(self):
        """Peças dos altares, MODELOS BAIXADOS, usadas pelos cinco altares do Limbo (fase9_limbo.py):
        - base: segue o "Magic Summoning Circle" (City Building Game Art, OpenGameArt, CC0), convertido do FBX
          por tools/bake_fbx.py - plataforma redonda em degraus com três círculos menores. A malha é refeita
          aqui como superfície de revolução (dais_mesh), fechada, com os mesmos degraus;
        - muro do Castle Kit, pilares, altar de pedra e velas do Graveyard Kit (Kenney, CC0) e estátuas de
          Anúbis (Zach Miller, Poly Pizza, CC-BY 3.0)."""
        self.sp = {n: MDL.load('sant_' + n) for n in ('circulo', 'muro', 'pilar', 'altar', 'velas', 'estatua')}
        d = np.load(os.path.join(ASSETS, 'models', 'sant_circulo.npz'))
        self.dais_sats = [tuple(float(x) for x in row) for row in d['sats']]   # (x, z, raio, altura) locais
        # o FBX convertido tinha frestas entre os degraus (a grama aparecia por elas): a base é refeita
        # aqui como superfície de revolução, com o mesmo perfil e os mesmos círculos menores
        self.sp['circulo'] = dais_mesh(self.dais_sats, Counter(self.sp['circulo'].cols).most_common(1)[0][0])
        self.dais_main = DAIS_STEPS[0][0]
        # velas: o modelo chega com cor de barro (pareciam sacos); cera clara e chama no pavio
        self.sp['velas'] = self.recolor(self.sp['velas'], lambda c: (255, 176, 70) if c[0] - c[2] > 100 else
                                        (min(255, int(c[0] * 1.06)), c[0], int(c[0] * 0.86)))

    @staticmethod
    def recolor(m, fn):
        """Cópia do modelo com outras cores (mesma geometria): fn(cor) -> nova cor."""
        lod = None if m.lod is None else MDL.Model(m.lod.verts, m.lod.faces, [fn(c) for c in m.lod.cols])
        return MDL.Model(m.verts, m.faces, [fn(c) for c in m.cols], lod)

    @staticmethod
    def shrine_mesh(m, Mw, max_edge=None):
        """Peça do santuário pronta para desenhar: (vértices, faces, cores). A malha é a completa (sem
        troca pela distância), já no SRU (M aplicada uma vez só), com as faces de aresta maior que
        max_edge subdivididas."""
        mesh = (m.verts @ Mw[:3, :3].T + Mw[:3, 3], m.faces, m.cols)
        if max_edge:
            mesh = MDL.subdivide(*mesh, max_edge)
        return mesh

    def ground_y(self, x, z):
        """Altura do chão em (x, z): o campo de Planícia é plano."""
        return 0.0

    def blocked(self, p):
        """Colisão + degrau máximo: dá para descer de qualquer altura, mas só se sobe um degrau por vez."""
        if self.collide(self.pos, swim=True):      # já dentro de algo (ex.: uma casa se ergueu em volta): deixa sair
            return False
        return self.collide(p, swim=True) or self.ground_y(p[0], p[2]) - self.ground_y(self.pos[0], self.pos[2]) > 0.55

    def load_circles(self):
        """Círculo mágico: folha de sprites 'teleport circle' (gfroad, OpenGameArt, CC0) - 16 quadros de
        256x256 em que as runas vão se acendendo. Usamos 4 deles como níveis de carga. O alfa do quadro
        vira a intensidade e a cor é a do altar (clareando até o branco onde o traço é mais forte);
        o resultado é ampliado para 512x512 com suavização e aplicado no chão como decal aditivo."""
        sheet = pygame.image.load(os.path.join(ASSETS, 'textures', 'teleport_circle.png'))
        frames = [sheet.subsurface(pygame.Rect((n % 4) * 256, (n // 4) * 256, 256, 256)) for n in (0, 6, 11, 15)]
        alphas = [pygame.surfarray.array_alpha(pygame.transform.smoothscale(f.convert_alpha(), (512, 512)))
                  .astype(np.float32) / 255.0 for f in frames]
        self.circle_alphas = alphas
        self.circle_tex = {}
        for k, col in ALTAR_COL.items():
            c = np.array(col, dtype=np.float32)
            lv = []
            for a in alphas:
                a = np.clip(a * 1.6, 0.0, 1.0)
                w = np.clip((a - 0.55) * 1.8, 0.0, 1.0)[:, :, None]
                rgb = c * (1 - w) + 255.0 * w
                lv.append(np.dstack([rgb, a * 255.0]).astype(np.uint8))
            self.circle_tex[k] = lv
        # círculo do SELAMENTO de Vorax: dourado-alaranjado
        c = np.array((255, 170, 70), dtype=np.float32)
        lv = []
        for a in alphas:
            a = np.clip(a * 1.6, 0.0, 1.0)
            w = np.clip((a - 0.55) * 1.8, 0.0, 1.0)[:, :, None]
            lv.append(np.dstack([c * (1 - w) + 255.0 * w, a * 255.0]).astype(np.uint8))
        self.circle_tex['selo'] = lv
    def make_circle_tex(self, col):
        """Os 4 níveis de carga do círculo mágico numa cor qualquer (como os dos altares)."""
        c = np.array(col, dtype=np.float32)
        lv = []
        for a in self.circle_alphas:
            a = np.clip(a * 1.6, 0.0, 1.0)
            w = np.clip((a - 0.55) * 1.8, 0.0, 1.0)[:, :, None]
            lv.append(np.dstack([c * (1 - w) + 255.0 * w, a * 255.0]).astype(np.uint8))
        return lv

    def update_altars(self, dt):
        """Sussurros das armas do Limbo: cada altar ainda não despertado chama o Geômetra. O volume sobe
        com a proximidade (1 = encostado no altar, 0 = a 26 m ou mais) e a trilha abaixa (ducking)."""
        loudest = 0.0
        if self.state == 'limbo' and self.limbo is not None and self.end_t is None:
            for k, g in enumerate(LB.GODS):
                if g['key'] in self.restored:
                    continue
                a = LB.altar_pos(k)
                d = math.hypot(self.pos[0] - a[0], self.pos[2] - a[2])
                loudest = max(loudest, min(1.0, max(0.0, 1 - (d - 4.0) / 22.0)))
        vol = loudest ** 1.4
        if self.ritual is not None:
            vol *= 0.35                                     # durante o ritual, os sussurros ficam ao fundo
        cine = self.state == 'limbo' and self.limbo is not None and self.limbo.cine is not None
        if cine:                                            # cutscene da restauração: só as pedras se ouvem
            lb = self.limbo.letterbox()
            audio.get().loop('whisper_loop', False)
            audio.get().duck(1.0 - 0.65 * lb)
        else:
            audio.get().loop('whisper_loop', vol > 0.03, vol)
            audio.get().duck(1.0 - 0.75 * loudest ** 0.8)
        # zumbido grave do buraco negro (tools/bake_buraco_negro.py): sempre presente no Limbo e mais forte
        # olhando para cima, na direção dele; quase some nas visões dos rituais (que acontecem em Planícia)
        bh = 0.0
        if self.state == 'limbo' and self.limbo is not None and self.end_t is None:
            bh = 0.5 + 0.35 * min(1.0, max(0.0, (self.pitch - 5.0) / 40.0))
            if self.ritual is not None:
                bh *= 0.25
            if cine:
                bh *= 1.0 - 0.6 * self.limbo.letterbox()
        audio.get().positional('amb_blackhole', bh)

    def update_decor(self, dt):
        """Atualiza só os emissores perto do jogador (os distantes ficam congelados, sem custo)."""
        ex, ez = self.pos[0], self.pos[2]
        for d in self.decor:
            if abs(d['x'] - ex) < 75 and abs(d['z'] - ez) < 75:
                for em in d['em']:
                    em.update(dt)
        for em in self.pfx.values():
            em.update(dt)
        self.update_portal_limiar(dt)
        for i, em in enumerate(self.crystal_fx):
            if not self.got[i] and abs(self.crystals[i][0] - ex) < 80 and abs(self.crystals[i][2] - ez) < 80:
                em.update(dt)
        self.pollen.pos = self.pos + (0, 0.6, 0)
        self.pollen.rate = 3 if self.dim > 0.5 else 8                   # mundo cinza: quase sem pólen
        self.pollen.update(dt)

    def build_fx(self):
        """Efeitos em volta dos cristais e no ar:
        - faíscas: partículas que nascem numa caixa em volta do cristal, sobem devagar (gravidade
          negativa, arrasto) e esfriam de branco para ciano; somadas à tela (brilho aditivo);
        - fragmentos: prismas pequenos em ÓRBITA. Cada um tem raio, altura, velocidade angular e fase
          próprios, e a matriz é T(centro)·Ry(ω·t + φ)·T(r, h(t), 0)·Ry(giro próprio)·S - rotação em volta do
          cristal composta com a rotação do próprio fragmento;
        - pólen: pontinhos de luz flutuando em volta do jogador (o emissor acompanha a câmera, mas cada
          partícula fica onde nasceu e só deriva com o vento)."""
        cyan = ((0.0, (255, 255, 255)), (0.35, (160, 238, 255)), (1.0, (40, 100, 150)))
        self.crystal_fx = []
        for i, c in enumerate(self.crystals):
            em = PX.Emitter(c + (0, -0.6, 0), rate=16, max_n=90, life=(1.2, 2.4), speed=(0.2, 0.8), direction=(0, 1, 0),
                            spread=1.2, gravity=(0, 0.5, 0), drag=0.5, jitter=0.7, box=(1.4, 1.2, 1.4), colors=cyan,
                            size=(0.09, 0.02), seed=300 + i)
            em.glow = True
            self.crystal_fx.append(em)
        rnd = random.Random(31)
        self.shards = [[(rnd.uniform(1.5, 2.3), rnd.uniform(-0.9, 1.1), rnd.uniform(35, 70) * rnd.choice((-1, 1)),
                         rnd.uniform(0, 360), rnd.uniform(0.75, 1.1), rnd.uniform(0, 6.3)) for _ in range(6)]
                       for _ in self.crystals]
        self.pollen = PX.Emitter(self.pos, rate=7, max_n=110, life=(5.0, 9.0), speed=(0.05, 0.3), direction=(0, 1, 0),
                                 spread=1.4, gravity=(0, 0.02, 0), drag=0.2, jitter=0.35, box=(22, 2.0, 22),
                                 colors=((0.0, (255, 250, 210)), (0.5, (255, 240, 170)), (1.0, (120, 110, 60))),
                                 size=(0.035, 0.02), seed=330)
        self.pollen.glow = True

    def draw_shards(self, r, center, shards, col, colors, light):
        cm = self.full(self.crystal_m)
        for rad, h, w, ph, s, bob in shards:
            M = (cg.T3(*center) @ cg.Ry(self.t * w + ph) @ cg.T3(rad, h + 0.25 * math.sin(self.t * 1.7 + bob), 0)
                 @ cg.Ry(self.t * 140 + ph) @ cg.Rz(18) @ cg.S3(s, s, s) @ cg.T3(0, -0.5, 0))
            r.mesh(cm.verts, cm.faces, M, col, colors=colors, light=light)

    # alcance de cada tipo de fonte sonora: distância em que o volume cai à metade, e o corte
    # (antes 5/45 m e 2,8/30 m: um chafariz ainda era ouvido do outro lado da praça)
    SOUND = {'amb_fountain': (2.6, 20.0), 'amb_brazier': (1.6, 13.0)}

    def update_world_sound(self):
        """SOM POSICIONAL: cada chafariz e braseiro (e os focos de fogo de Vorax) é uma fonte no mundo.
        Volume de cada fonte: g = 1 / (1 + (d/d½)²), inverso do quadrado suavizado (d½ = distância em que
        cai à metade). As fontes do mesmo tipo somam num canal só; o panorama é a média do lado de cada uma,
        pesada por g: lado = (fonte - olho)·s / d, com s = f x up, o vetor "direita" da câmera (como no lookAt)."""
        a = math.radians(self.yaw)
        right = np.array([-math.cos(a), 0.0, math.sin(a)])
        srcs = {'amb_fountain': [], 'amb_brazier': []}
        for d in self.decor:
            srcs['amb_fountain' if d['kind'] == 'fountain' else 'amb_brazier'].append((d['x'], d['z'], 1.0))
        for vf in getattr(self, 'vfires', []):                           # fogo de Vorax: mais alto
            if vf['hp'] > 0:
                srcs['amb_brazier'].append((vf['p'][0], vf['p'][2], 3.0 * vf['hp'] / vf['max']))
        for name, items in srcs.items():
            half, cut = self.SOUND[name]
            tot = side = 0.0
            for x, z, w in items:
                dx, dz = x - self.pos[0], z - self.pos[2]
                dist = math.hypot(dx, dz)
                if dist > cut:
                    continue
                g = w / (1.0 + (dist / half) ** 2) * (1.0 - dist / cut)
                tot += g
                side += g * (dx * right[0] + dz * right[2]) / max(dist, 0.5)
            pan = 0.8 * side / tot if tot > 0 else 0.0
            audio.get().positional(name, min(1.0, tot), pan)

    def draw_decor(self, r, eye):
        I4 = np.eye(4)
        for d in self.decor:
            dist = math.hypot(d['x'] - eye[0], d['z'] - eye[2])
            if dist > 95 or not r.visible((d['x'], 1.5, d['z']), 4.0):
                continue
            M = cg.T3(d['x'], 0, d['z'])
            if d['kind'] == 'fountain':
                r.mesh(self.fountain_mesh[0], self.fountain_mesh[1], M, (172, 168, 160), colors=self.fountain_cols)
            else:
                r.mesh(self.brazier_mesh[0], self.brazier_mesh[1], M, (70, 62, 58))
            if dist < 70:
                for em in d['em']:
                    em.draw(r)
        for em in self.pfx.values():
            em.draw(r)

    def build_chunks(self):
        """Agrupamento de geometria estática: os objetos parados (construções, pedras, árvores e
        arbustos) são transformados para o SRU uma única vez e fundidos em blocos espaciais (grade de
        24 x 24). Menos chamadas = mais FPS. Cada objeto entra com UMA malha fixa: construções com a
        malha completa (as simplificadas por agrupamento de vértices perdiam pedaços de cerca e
        telhado), vegetação com a simplificada por erro quádrico (que preserva troncos e copas) e as
        montanhas (sempre distantes) e as pedras com a simplificada."""
        mountain = MDL.load('mountain')
        simple = (mountain, MDL.load('rocks'))       # sempre a malha simplificada (pedras: 37 faces bastam)
        groups = {}
        castelo = MDL.load('castle_big')
        for m, M, (x, z), cull in self.props:
            if m is castelo:                         # desenhado à parte (draw_castelo): fechado ou aberto
                continue
            key = 'far' if m is mountain else (math.floor(x / 24), math.floor(z / 24))
            pick = self.full(m) if self.gpu or m not in simple else (m.lod or m)
            groups.setdefault(key, []).append((pick, M, x, z))
        for tr in self.veg:
            # a vegetação fica em blocos próprios: na Planícia transcendida ela é trocada pelas árvores
            # texturizadas (set_realista) sem refazer os blocos das construções
            key = ('veg', math.floor(tr['x'] / 24), math.floor(tr['z'] / 24))
            groups.setdefault(key, []).append((self.full(tr['m']), tr['M'], tr['x'], tr['z']))

        def merge(items):
            vs, fs, cs, off = [], [], [], 0
            for mm, M, _, _ in items:
                vs.append(mm.verts @ M[:3, :3].T + M[:3, 3])
                fs.extend(tuple(i + off for i in f) for f in mm.faces)
                cs.extend(mm.cols)
                off += len(mm.verts)
            return np.vstack(vs), fs, cs
        self.chunks = []
        for key, items in groups.items():
            xs = [it[2] for it in items]
            zs = [it[3] for it in items]
            c = (sum(xs) / len(xs), sum(zs) / len(zs))
            rad = max(math.hypot(x - c[0], z - c[1]) for x, z in zip(xs, zs))
            mesh = merge(items)
            bc = (mesh[0].min(axis=0) + mesh[0].max(axis=0)) / 2      # esfera envolvente do bloco
            self.chunks.append({'c': c, 'r': rad, 'far': key == 'far', 'bc': tuple(bc),
                                'veg': isinstance(key, tuple) and key[0] == 'veg',
                                'br': float(np.linalg.norm(mesh[0] - bc, axis=1).max()) * 1.05, 'mesh': mesh})

    def open_ground(self, x, z, margin=0.0):
        """Chão livre de caminho, castelo, lagos e reinos achatados (onde pode nascer grama)."""
        if abs(x) < 2.4 + margin and PATH_Z[0] - 1 < z < PATH_Z[1] + 1:
            return False
        if self.in_castle(x, z, 1.0 + margin):
            return False
        for cx, cz, ax, az in LAKES:
            if ((x - cx) / (ax + 1.8 + margin)) ** 2 + ((z - cz) / (az + 1.8 + margin)) ** 2 < 1:
                return False
        for kg in self.kingdoms:
            ox, oz = kg['o'][0], kg['o'][2]
            if ox - 0.6 - margin < x < ox + kg['w'] + 0.6 + margin and oz - 0.6 - margin < z < oz + kg['h'] + 0.6 + margin:
                return False
        return True

    def free(self, x, z, margin=0.0):
        """O ponto (x, z) pode receber uma árvore, arbusto ou pedra?"""
        x0, x1, z0, z1 = WORLD
        if not (x0 + 2 < x < x1 - 2 and z0 + 2 < z < z1 - 2) or not self.open_ground(x, z, margin + 2.2):
            return False
        if math.hypot(x - SPAWN[0], z - SPAWN[1]) < 7 or math.hypot(x - PORTAL_POS[0], z - PORTAL_POS[1]) < 10.0 or math.hypot(x - VOLUMAR_POS[0], z - VOLUMAR_POS[2]) < 5:
            return False
        if any(math.hypot(x - ax, z - az) < 7.5 + margin for ax, az in ALTARS):
            return False
        if any(math.hypot(x - cx, z - cz) < r + margin for cx, cz, r in getattr(self, 'keep_clear', [])):
            return False
        if any(math.hypot(x - cx, z - cz) < r + 1.5 + margin for cx, cz, r in self.colliders):
            return False
        return not any(math.hypot(x - f['x'], z - f['z']) < f['s'] + margin for f in self.flat)

    def build_vegetation(self, rnd, add):
        """Florestas, árvores isoladas, arbustos e pedras, sorteados por rejeição (free)."""
        x0, x1, z0, z1 = WORLD
        # florestas: centro espaçado; o raio cresce menos que o mapa, para os bosques ficarem densos
        forests = [(*at(fx, fz), fr * 1.25) for fx, fz, fr in
                   [(-56, -26, 15), (58, -36, 13), (-84, 70, 15), (18, 102, 14), (84, 22, 13), (-22, 62, 12),
                    (44, 24, 9), (-50, 6, 9), (84, 118, 13), (-84, 124, 11), (-8, -42, 10), (-30, 100, 10)]]
        self.trees = []          # (x, z) - usado no minimapa e para manter a distância entre árvores

        def spot(margin, spread=None):
            for _ in range(60):
                if spread:
                    fx, fz, fr = spread
                    x, z = rnd.gauss(fx, fr * 0.55), rnd.gauss(fz, fr * 0.55)
                else:
                    x, z = rnd.uniform(x0, x1), rnd.uniform(z0, z1)
                if self.free(x, z, margin) and all(math.hypot(x - tx, z - tz) > 4.4 for tx, tz in self.trees):
                    return x, z
            return None

        def cursed(x, z):
            near_altar = any(math.hypot(x - ax, z - az) < 20 for ax, az in ALTARS)
            near_flat = any(math.hypot(x - f['x'], z - f['z']) < 11 for f in self.flat)
            return near_altar or (near_flat and rnd.random() < 0.6)

        for n in range(165):
            p = spot(0.6, rnd.choice(forests) if n < 120 else None)
            if p is None:
                continue
            x, z = p
            self.trees.append(p)
            if cursed(x, z):                              # a magia de Vorax adoece as árvores por perto
                kind, sc = (('cursed_tree', rnd.uniform(6.5, 8.5)) if rnd.random() < 0.65
                            else ('dead_tree', rnd.uniform(4.5, 6.5)))
            elif z > 66 * K or rnd.random() < 0.22:       # pinheiros dominam o norte
                kind, sc = 'pine', rnd.uniform(9.0, 13.0)
            elif rnd.random() < 0.2:
                kind, sc = 'oak_autumn', rnd.uniform(7.5, 10.0)
            else:
                kind, sc = 'oak', rnd.uniform(7.5, 10.5)
            self.plant(kind, x, z, sc, rnd.uniform(0, 360), col=0.7)
        for ax, az in ALTARS:                             # três árvores amaldiçoadas em volta de cada altar
            for k in range(3):
                a = 2 * math.pi * k / 3 + rnd.uniform(0, 1.5)
                x, z = ax + 10.5 * math.cos(a), az + 10.5 * math.sin(a)
                if x0 + 2 < x < x1 - 2 and z0 + 2 < z < z1 - 2 and \
                        all(math.hypot(x - f['x'], z - f['z']) > f['s'] for f in self.flat):
                    self.trees.append((x, z))
                    self.plant('cursed_tree', x, z, rnd.uniform(7, 9), rnd.uniform(0, 360), col=0.7)
        for n in range(110):
            p = spot(0.0, rnd.choice(forests) if n < 50 else None)
            if p:
                self.plant('bush', p[0], p[1], rnd.uniform(1.2, 2.1), rnd.uniform(0, 360))
        for n in range(40):
            p = spot(0.5)
            if p:
                add('rocks', p[0], p[1], rnd.uniform(1.5, 2.8), ry=rnd.uniform(0, 360), box=True)
        self.build_flowers(rnd, add)

    def build_flowers(self, rnd, add):
        """Canteiros de flores do Nature Kit (Kenney, CC0): ao longo do caminho, em volta das casas, da
        praça e dos lagos e espalhados pelo campo. Vitórias-régias boiam nos lagos."""
        beds = ['flowers_a', 'flowers_b', 'flowers_c']
        anchors = []
        for z in np.arange(PATH_Z[0] + 6, PATH_Z[1] - 4, 7.0):          # margens do caminho
            for side in (-1, 1):
                anchors.append((side * rnd.uniform(3.2, 5.0), z + rnd.uniform(-2, 2), 1.5))
        for x, z in [at(-14, 14), at(-21, 22), rel(HAMLET, 0, 8), at(-16, 6), PLAZA, HAMLET]:   # casas, poço, praças
            for _ in range(4):
                a = rnd.uniform(0, 2 * math.pi)
                anchors.append((x + 6.5 * math.cos(a), z + 6.5 * math.sin(a), 2.0))
        for cx, cz, ax, az in LAKES:                                      # margens dos lagos
            for i in range(9):
                a = 2 * math.pi * i / 9 + rnd.uniform(-0.2, 0.2)
                anchors.append((cx + (ax + 3.4) * math.cos(a), cz + (az + 3.4) * math.sin(a), 1.2))
        x0, x1, z0, z1 = WORLD
        for _ in range(45):                                               # campo aberto
            anchors.append((rnd.uniform(x0, x1), rnd.uniform(z0, z1), 0.0))
        for ax, az, jit in anchors:
            for _ in range(8):
                x, z = ax + rnd.uniform(-jit, jit), az + rnd.uniform(-jit, jit)
                if self.free(x, z, -1.6):
                    add(rnd.choice(beds), x, z, rnd.uniform(1.1, 1.5), ry=rnd.uniform(0, 360))
                    break
        for cx, cz, ax, az in LAKES:
            for i in range(6):
                a = rnd.uniform(0, 2 * math.pi)
                k = rnd.uniform(0.25, 0.75)
                s_ = rnd.uniform(1.0, 1.6)
                add(rnd.choice(('lily_large', 'lily_small')), cx + ax * k * math.cos(a), cz + az * k * math.sin(a),
                    s_, ry=rnd.uniform(0, 360), sy=s_ * 0.45, y=0.0)

    def warm_up(self):
        """Prepara, ainda no carregamento, o que seria montado no primeiro uso (índices de faces das
        malhas), para o jogo não engasgar na primeira vez que cada coisa aparece."""
        for ch in self.chunks:
            v, fs, cs = ch['mesh']
            self.r._groups(fs)
            self.r._color_array(cs)
            if self.gpu:                         # blocos parados: já enviados à GPU no carregamento
                self.r.warm_static(v, fs, cs)
        for g in self.grass:
            self.r._groups(g['f'])
            self.r._color_array(g['col'])
        for fp in self.flat:
            for mm in (fp['m'], fp['m'].lod or fp['m']):
                self.r._groups(mm.faces)
                self.r._color_array(mm.cols)

    def plant(self, kind, x, z, s, ry, col=0.0):
        m = self.veg_model(kind, int(abs(x * 7.3 + z * 13.1)) % 3)
        self.veg.append({'kind': kind, 'm': m, 'x': x, 'z': z, 's': s, 'ry': ry, 'rad': m.radius * s,
                         'M': cg.T3(x, 0, z) @ cg.Ry(ry) @ cg.S3(s, s, s)})
        if col:
            self.colliders.append((x, z, col))

    def veg_model(self, kind, variant=0):
        """Modelo de cada tipo de vegetação. A árvore amaldiçoada usa a geometria do carvalho com a
        copa roxa e o tronco escuro: o modelo espiral que ela usava era feito de fitas finas, que de
        lado pareciam papel."""
        cache = self.__dict__.setdefault('_veg_models', {})
        key = (kind, variant if kind == 'pine' else 0)
        if key not in cache:
            if kind == 'cursed_tree':
                cache[key] = self.recolor(MDL.load('oak'), lambda c: (int(c[1] * 0.8), int(c[1] * 0.28), int(c[1] * 0.95))
                                          if c[1] > c[0] else (int(c[0] * 0.46), int(c[1] * 0.56), c[2]))
            elif kind == 'pine':
                cache[key] = self.pine_mesh(variant)
            else:
                cache[key] = MDL.load(kind)
        return cache[key]

    PINE_PROFILE = [(0, 0), (0.05, 0), (0.045, 0.17),          # tronco
                    (0.36, 0.15), (0.13, 0.42),                 # 1ª camada: lado de baixo e encosta
                    (0.29, 0.39), (0.10, 0.62),                 # 2ª
                    (0.21, 0.60), (0.07, 0.80),                 # 3ª
                    (0.14, 0.78), (0, 1.0)]                     # 4ª e ponta
    PINE_COLS = [(112, 78, 60), (112, 78, 60), (40, 104, 72), (40, 104, 72), (66, 138, 86), (66, 138, 86),
                 (40, 104, 72), (40, 104, 72), (66, 138, 86), (66, 138, 86)]     # cor de cada segmento do perfil

    def pine_mesh(self, variant, seg=8):
        """Pinheiro PROCEDURAL como superfície de revolução: o perfil em zigue-zague (tronco e quatro
        camadas) girado em torno do eixo Y vira uma malha fechada, sem peças soltas nem superfícies se
        atravessando - o modelo baixado era feito de camadas finas que a simplificação deixava flutuando.
        As bordas das camadas são deslocadas ao acaso (raio e altura), para cada variante ter a sua forma."""
        rnd = random.Random(500 + variant)
        prof = self.PINE_PROFILE
        n = len(prof)
        v, f = self.revolve(prof, seg)
        v = v.copy()
        rim = {3, 5, 7, 9}                                  # pontas das camadas
        for j in range(seg):
            for i in range(n):
                if prof[i][0] == 0:
                    continue
                k = j * n + i
                s = rnd.uniform(0.82, 1.15) if i in rim else rnd.uniform(0.94, 1.06)
                v[k, 0] *= s
                v[k, 2] *= s
                if i in rim:
                    v[k, 1] += rnd.uniform(-0.025, 0.015)
        cols = [self.PINE_COLS[k % (n - 1)] for k in range(len(f))]
        return MDL.Model(v, f, cols)

    def build_grass(self, rnd):
        """Grama e flores PROCEDURAIS: cada lâmina é um triângulo (base no chão, ponta no alto) e
        cada flor, uma haste com um losango no topo. O mapa é dividido em células de 16 x 16 e só
        as próximas da câmera são desenhadas. As pontas ficam marcadas para o balanço do vento."""
        G = 16.0
        tufts = 26 if self.hq else 12
        x0, x1, z0, z1 = WORLD
        self.grass = []
        for ci in range(int(math.floor(x0 / G)), int(math.ceil(x1 / G))):
            for cj in range(int(math.floor(z0 / G)), int(math.ceil(z1 / G))):
                V, F, C, tips = [], [], [], []

                def blade(x, z, h, w, col):
                    a = rnd.uniform(0, math.pi)
                    dx, dz = math.cos(a) * w, math.sin(a) * w
                    b = len(V)
                    V.extend([(x - dx, 0.0, z - dz), (x + dx, 0.0, z + dz),
                              (x + rnd.uniform(-0.12, 0.12), h, z + rnd.uniform(-0.12, 0.12))])
                    F.append((b, b + 1, b + 2))
                    C.append(col)
                    tips.append(b + 2)
                    return V[b + 2]

                patch = None
                if rnd.random() < 0.4:                    # canteiro de flores de uma ou duas cores
                    patch = (ci * G + rnd.uniform(3, 13), cj * G + rnd.uniform(3, 13), rnd.sample(FLOWERS, 2))
                for _ in range(tufts):
                    x, z = ci * G + rnd.uniform(0, G), cj * G + rnd.uniform(0, G)
                    if not self.open_ground(x, z):
                        continue
                    for _ in range(rnd.randint(2, 3)):
                        k = rnd.random()
                        col = (int(58 + 62 * k), int(124 + 66 * k), int(52 + 30 * k))
                        blade(x + rnd.uniform(-0.2, 0.2), z + rnd.uniform(-0.2, 0.2), rnd.uniform(0.3, 0.7),
                              rnd.uniform(0.06, 0.11), col)
                if patch:
                    for _ in range(9 if self.hq else 5):
                        x, z = rnd.gauss(patch[0], 1.6), rnd.gauss(patch[1], 1.6)
                        if not self.open_ground(x, z):
                            continue
                        tx, ty, tz = blade(x, z, rnd.uniform(0.4, 0.65), 0.035, (60, 128, 56))
                        b, q = len(V), 0.13
                        V.extend([(tx - q, ty, tz), (tx, ty + 0.05, tz - q), (tx + q, ty, tz), (tx, ty + 0.05, tz + q)])
                        F.append((b, b + 1, b + 2, b + 3))
                        C.append(rnd.choice(patch[2]))
                        tips.extend(range(b, b + 4))
                if V:
                    v = np.array(V, dtype=float)
                    tips = np.array(tips)
                    self.grass.append({'c': (ci * G + G / 2, cj * G + G / 2), 'v': v, 'f': F, 'col': C, 'tips': tips,
                                       'ph': v[tips, 0] * 0.7 + v[tips, 2] * 0.45})

    def recolor_wizard(self, m):
        """Tinge o manto azul de roxo para combinar com o Volumar 2D."""
        def tint(c):
            r, g, b = c
            if b > r + 10 and b > g:
                return (int(b * 0.85 + 30), int(g * 0.45), int(b * 1.05 + 20) if b < 220 else 255)
            return c
        lod = MDL.Model(m.lod.verts, m.lod.faces, [tint(c) for c in m.lod.cols]) if m.lod else None
        return MDL.Model(m.verts, m.faces, [tint(c) for c in m.cols], lod)

    def kingdom_image(self, kind):
        """Monta (com os tiles 2D coloridos) a imagem do reino que foi achatado."""
        A = self.assets
        if kind == 'village':
            s = pygame.Surface((288, 96), pygame.SRCALPHA)
            for x in range(96, 208, 16):
                s.blit(A.sprite('path', 1), (x, 64))
            scenery.house(s, A, 16, 80, 'red', 3, 1)
            scenery.house(s, A, 112, 80, 'blue', 3, 1)
            scenery.house(s, A, 208, 80, 'red', 2, 1)
            for x, kname in [(8, 'tree'), (88, 'tree_pine'), (180, 'tree_autumn'), (260, 'tree'), (276, 'bush')]:
                scenery.tree(s, A, x, 80, kname, 1)
            s.blit(A.sprite('well', 1), (164, 64))
        elif kind == 'castle':
            s = pygame.Surface((320, 112), pygame.SRCALPHA)
            scenery.castle(s, A, 96, 96, w=8, h=4, scale=1)
            for x in (40, 72, 248, 280):
                scenery.tree(s, A, x, 96, 'tree_pine', 1)
            s.blit(A.sprite('shield_crest', 1), (152, 40))
        elif kind == 'burgo':                             # cidade de telhados azuis
            s = pygame.Surface((320, 96), pygame.SRCALPHA)
            for x in range(0, 320, 16):
                s.blit(A.sprite('cobble', 1), (x, 80))
            for x, w in [(8, 3), (72, 2), (128, 3), (200, 2), (256, 3)]:
                scenery.house(s, A, x, 80, 'blue', w, 1)
            s.blit(A.sprite('well', 1), (184, 64))
            s.blit(A.sprite('sign', 1), (112, 64))
            s.blit(A.sprite('sign', 1), (240, 64))
        elif kind == 'bosque':                            # bosque de cogumelos
            s = pygame.Surface((256, 80), pygame.SRCALPHA)
            for x in range(0, 256, 16):
                s.blit(A.sprite('grass_flower' if (x // 16) % 3 else 'grass', 1), (x, 64))
            for x, kname in [(14, 'tree_pine'), (44, 'tree'), (70, 'mushroom'), (96, 'tree_autumn'), (120, 'bush'),
                             (140, 'mushroom'), (166, 'tree_pine'), (196, 'tree'), (218, 'mushroom'), (242, 'tree_autumn')]:
                scenery.tree(s, A, x, 64, kname, 1)
            for x in (58, 108, 180, 230):
                scenery.tree(s, A, x, 48, 'tree' if x % 4 else 'tree_pine', 1)
        elif kind == 'cripta':                            # masmorra com túmulos
            s = pygame.Surface((288, 96), pygame.SRCALPHA)
            for x in range(48, 240, 16):
                s.blit(A.sprite('wall2', 1), (x, 16))
                s.blit(A.sprite('wall', 1), (x, 32))
                s.blit(A.sprite('wall', 1), (x, 48))
                s.blit(A.sprite('floor_dark', 1), (x, 64))
            for x in (48, 224):
                s.blit(A.sprite('pillar', 1), (x, 48))
            for x in (96, 176):
                s.blit(A.sprite('torch_wall', 1), (x, 32))
            s.blit(A.sprite('door', 1), (136, 48))
            for x in (8, 28, 248, 268, 80, 200):
                s.blit(A.sprite('tomb', 1), (x, 64))
        elif kind == 'forja':                             # oficinas de pedra, bigorna e barris
            s = pygame.Surface((256, 80), pygame.SRCALPHA)
            for x in range(0, 256, 16):
                s.blit(A.sprite('cobble', 1), (x, 64))
            for x, w in [(16, 3), (160, 4)]:
                for i in range(w):
                    s.blit(A.sprite('stone_door' if i == w // 2 else 'stone_house', 1), (x + i * 16, 48))
                    s.blit(A.sprite('roof_red', 1), (x + i * 16, 32))
                s.blit(A.sprite('roof_red_top', 1), (x + (w // 2) * 16, 16))
            s.blit(A.sprite('anvil', 1), (96, 48))
            for x in (72, 120, 136):
                s.blit(A.sprite('barrel', 1), (x, 48))
            for x in (224, 240):
                s.blit(A.sprite('fence', 1), (x, 48))
        else:
            s = pygame.Surface((192, 64), pygame.SRCALPHA)
            scenery.house(s, A, 24, 48, 'red', 2, 1)
            for x in range(80, 176, 16):
                s.blit(A.sprite('fence', 1), (x, 32))
            for x, kname in [(10, 'tree'), (96, 'mushroom'), (128, 'bush'), (180, 'tree_autumn')]:
                scenery.tree(s, A, x, 48, kname, 1)
        return s

    # --------------------------------------------------------------- câmera
    def forward(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        return np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])

    def on_event(self, e):
        if self.ritual is not None:
            self.ritual.handle(e)
            return
        if e.type == pygame.MOUSEWHEEL:
            self.r.set_fov(max(25, min(100, self.r.fov - e.y * 5)))
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_c:
            self.show_cam = not self.show_cam
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_v and self.first_person:
            # V: primeira pessoa -> terceira (costas) -> terceira (de frente) -> primeira
            self.third = (self.third + 1) % 3
            audio.sfx('ui_toggle')
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_m:
            self.mouse_lock = not self.mouse_lock
            audio.sfx('ui_toggle')
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and not self.mouse_lock and not self.game.driver:
            self.mouse_lock = True                     # clicar recaptura o mouse
        elif e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
            self.jump()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.shoot()
        elif e.type == pygame.MOUSEMOTION and (self._grabbed or e.buttons[2]):
            if self._skip_motion > 0:                  # ignora o "salto" logo após capturar
                self._skip_motion -= 1
                return
            k = 0.15 if self._grabbed else 0.25
            self.yaw -= e.rel[0] * k
            self.pitch = max(PITCH_MIN, min(70, self.pitch - e.rel[1] * k))

    def shoot(self):
        if self.cool > 0 or self.state == 'won' or self.cut is not None:
            return
        self.cool = 0.28
        audio.sfx('bolt')
        f = self.forward()
        # Lineu estende a mão direita (animação Cast) e o raio sai dela; se já estava lançando, o braço
        # continua estendido (sem voltar ao começo do gesto)
        pl = self.pl
        pl['cast'] = min(pl['cast'], 0.1) if pl['cast'] < self.lineu.dur['Cast'] else 0.0
        if self.third:
            p0 = self.pos + f * 0.8 + np.array([0, -0.3, 0])
        else:
            M = self.arm_matrix()
            p0 = (M @ np.append(self.lineu_hand_peak, 1.0))[:3] + f * 0.15
        self.bolts.append({'p': p0, 'v': f * 42, 't': 1.6})

    # ------------------------------------------------------------ Sir Lineu 3D
    # O jogador agora tem corpo: o cavaleiro modelado no Blender (tools/lineu_blender/modelo.py), com esqueleto
    # e animações pré-calculadas (tools/bake_lineu.py). Em primeira pessoa ele aparece em dois pedaços da MESMA
    # pose: o corpo (tronco e pernas) nos pés do jogador, visto ao olhar para baixo, e os braços presos à câmera
    # (como nos jogos em primeira pessoa), sempre no canto da tela, balançando com a passada. A cabeça não é
    # desenhada: a câmera está dentro dela. V alterna para a terceira pessoa (câmera atrás do ombro).
    def load_lineu(self):
        self.lineu = MDL.load_anim('lineu_anim')
        part = np.load(os.path.join(MDL.MODEL_DIR, 'lineu_anim.npz'))['part']
        _, faces, cols = self.lineu.levels['hi']
        self.lineu_part = {}
        for p in (0, 1, 2, 3):
            idx = np.nonzero(part == p)[0]
            self.lineu_part[p] = ([faces[i] for i in idx], [cols[i] for i in idx])
        self.lineu_all = (faces, cols)
        arm_v = sorted({i for f in self.lineu_part[2][0] for i in f})
        v0 = self.lineu.pose('hi', 'Idle', 0.0)[0]
        self.lineu_shoulder = float(max(v0[i, 1] for i in arm_v))
        # ponta dos dedos da mão direita (lado -x) no auge do gesto de lançar: de onde sai o raio
        vc = self.lineu.pose('hi', 'FP_Cast', 0.17)[0]
        self.lineu_hand = max((i for i in arm_v if vc[i, 0] < 0), key=lambda i: vc[i, 2])
        self.lineu_hand_peak = vc[self.lineu_hand].copy()
        self.pl = {'anim': 'Idle', 'at': 0.0, 'prev': None, 'pat': 0.0, 'fade': 1.0, 'cast': 9.0}
        self.step_ph = 0.0           # fase da passada (em ciclos; 1 ciclo = 2 passos)
        self.bob_k = 0.0             # amplitude do balanço: 0 parado, 1 andando, ~1,5 correndo
        self.third = 0               # câmera (V): 0 = primeira pessoa, 1 = atrás do ombro, 2 = de frente
        self.air, self.vy = 0.0, 0.0 # pulo: altura acima do chão e velocidade vertical
        self.crouch_k = 0.0          # agachado: 0 em pé .. 1 agachado (suavizado)
        self.land_t, self.land_a = 9.0, 0.0   # aterrissagem: tempo desde o toque e força (afunda a câmera)

    def jump(self):
        """ESPAÇO: pula, se estiver com os pés no chão (não dá para pular nadando nem agachado)."""
        if self.cut is not None or self.state == 'won' or self.air > 0 or self.vy > 0 or self.end_t is not None:
            return
        wdepth = 0.0 if self.state == 'limbo' else WATER_Y - bed_y(self.pos[0], self.pos[2])
        if wdepth > 0.6 or self.crouch_k > 0.5:
            return
        self.vy, self.air = JUMP_V, 1e-4
        audio.sfx('step_grass')

    def update_jump(self, dt, wdepth):
        """Queda livre (Euler semi-implícito): v -= g·dt; y += v·dt. Ao tocar o chão, a câmera afunda."""
        if self.air <= 0 and self.vy <= 0:
            return
        self.vy -= GRAVITY * dt
        self.air += self.vy * dt
        if self.air <= 0:
            self.land_a = min(1.0, -self.vy / JUMP_V)
            self.land_t = 0.0
            self.air, self.vy = 0.0, 0.0
            feet = np.array([self.pos[0], getattr(self, 'gy', 0.0) + 0.05, self.pos[2]])
            if wdepth > 0.05:
                self.pfx['splash'].burst(25, np.array([self.pos[0], WATER_Y + 0.05, self.pos[2]]))
                self.ripples.append([self.pos[0], self.pos[2], 0.0])
            else:
                self.pfx['dust'].burst(10, feet, speed=(0.5, 1.8))
                audio.sfx('step_grass')

    def update_lineu(self, dt, moving, running, swimming, crouching=False):
        """Escolhe a animação do corpo e avança a passada; devolve True quando um pé toca o chão."""
        pl = self.pl
        airborne = self.air > 0 or self.vy > 0
        if airborne:
            want = 'Jump'
        elif swimming:
            want = 'Swim'
        elif crouching:
            want = 'CrouchWalk' if moving else 'Crouch'
        else:
            want = ('Run' if running else 'Walk') if moving else 'Idle'
        step = False
        self.crouch_k += ((1.0 if crouching else 0.0) - self.crouch_k) * min(1.0, dt * 9)
        self.land_t += dt
        if moving and not airborne:
            old = self.step_ph
            self.step_ph += STRIDE_RATE[want] * dt
            step = math.floor(old * 2 - 0.5) != math.floor(self.step_ph * 2 - 0.5)
        if want != pl['anim']:                       # troca suave: a pose antiga some em 0,2 s
            pl['prev'], pl['pat'], pl['fade'] = pl['anim'], pl['at'], 0.0
            pl['anim'] = want
            if want in ('Idle', 'Crouch', 'Jump'):
                pl['at'] = 0.0
        pl['fade'] = min(1.0, pl['fade'] + dt / (0.12 if want == 'Jump' else 0.2))
        dur = self.lineu.dur[want]
        if want in ('Idle', 'Crouch', 'Jump'):
            pl['at'] += dt
        elif want == 'Swim' and not moving:
            pl['at'] += dt * 0.4                     # boiando: braçada lenta
        else:
            pl['at'] = (self.step_ph % 1.0) * dur    # a animação segue a passada (o pé não escorrega)
        pl['cast'] += dt
        target = 0.0 if not moving or swimming or airborne else (0.55 if crouching else 1.45 if running else 1.0)
        self.bob_k += (target - self.bob_k) * min(1.0, dt * 7)
        return step

    def lineu_pose(self):
        """(vértices do corpo, vértices dos braços) na pose atual: a animação de locomoção com a anterior
        sumindo (fade) e, nos braços, o gesto de lançar por cima."""
        pl, m = self.pl, self.lineu
        v = m.pose('hi', pl['anim'], pl['at'])[0]
        k = pl['fade'] * pl['fade'] * (3 - 2 * pl['fade'])
        if pl['prev'] is not None and pl['fade'] < 1.0:
            v = m.pose('hi', pl['prev'], pl['pat'])[0] * (1 - k) + v * k
        # braços: em primeira pessoa, as animações FP_* (erguidos, à frente do peito); na terceira, as do corpo
        fp = '' if self.third else 'FP_'
        arms = v
        if fp:
            fa = FP_ANIM.get(pl['anim'])
            fprev = FP_ANIM.get(pl['prev']) if pl['prev'] is not None and pl['fade'] < 1.0 else None
            if fa or fprev:
                arms = m.pose('hi', fa, pl['at'])[0] if fa else v
                if pl['prev'] is not None and pl['fade'] < 1.0:
                    prv = m.pose('hi', fprev, pl['pat'])[0] if fprev else v
                    arms = prv * (1 - k) + arms * k
        c, dur = pl['cast'], m.dur['Cast']
        if c < dur:
            w = max(0.0, min(1.0, c / 0.06, (dur - c) / 0.15))
            arms = arms * (1 - w) + m.pose('hi', fp + 'Cast', c, loop=False)[0] * w
        return v, arms

    def view_bob(self):
        """Balanço da câmera: (deslocamento do olho, rolagem, aceno). O olho desce a cada passo (cúspide quando
        o pé toca o chão), vai de um lado a outro com o peso do corpo e a cabeça rola e acena um pouco."""
        if not self.first_person:
            return np.zeros(3), 0.0, 0.0
        # aterrissagem do pulo: a câmera afunda e volta em 0,35 s (as pernas amortecem o peso)
        land = -0.16 * self.land_a * math.sin(math.pi * self.land_t / 0.35) if self.land_t < 0.35 else 0.0
        k = self.bob_k
        if k < 1e-3:
            return np.array([0.0, land, 0.0]), 0.0, land * 20
        u = 2 * math.pi * self.step_ph
        y = BOB_Y * k * (abs(math.cos(u)) - 0.6) + land
        yr = math.radians(self.yaw)
        right = np.array([-math.cos(yr), 0.0, math.sin(yr)])
        return (np.array([0.0, y, 0.0]) + right * BOB_X * k * math.sin(u),
                BOB_ROLL * k * math.sin(u), BOB_NOD * k * (abs(math.cos(u)) - 0.6))

    def player_camera(self):
        """(olho, alvo, up) do jogador: primeira pessoa com o balanço, ou a câmera atrás do ombro (V)."""
        off, roll, nod = self.view_bob()
        y, p = math.radians(self.yaw), math.radians(self.pitch + nod)
        f = np.array([math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)])
        if self.third == 2 and self.first_person:
            # de frente: a câmera fica diante de Lineu olhando para ele; o mouse (pitch) sobe e desce a câmera
            # num arco em volta do peito (olhar para baixo = câmera mais alta)
            target = self.pos - np.array([0.0, 0.5, 0.0])
            a = math.radians(max(-8.0, min(60.0, 12.0 - self.pitch * 0.7)))
            fwd = np.array([math.sin(y), 0.0, math.cos(y)])
            eye = target + (fwd * math.cos(a) + np.array([0.0, math.sin(a), 0.0])) * 3.6
            if self.state != 'limbo':
                eye[1] = max(eye[1], self.ground_y(eye[0], eye[2]) + 0.4)
            return eye, target, (0, 1, 0)
        if self.third and self.first_person:
            right = np.array([-math.cos(y), 0.0, math.sin(y)])
            eye = self.pos - f * 3.6 + right * 0.7 + np.array([0.0, 0.35, 0.0])
            if self.state != 'limbo':
                eye[1] = max(eye[1], self.ground_y(eye[0], eye[2]) + 0.4)
            return eye, self.pos + right * 0.7 + f * 4.0, (0, 1, 0)
        eye = self.pos + off
        r = math.radians(roll)
        side = np.cross(f, (0.0, 1.0, 0.0))
        side = side / max(1e-9, np.linalg.norm(side))
        up = np.array([0.0, 1.0, 0.0]) * math.cos(r) + side * math.sin(r)
        return eye, eye + f, tuple(up)

    def arm_matrix(self):
        """Braços presos à câmera (sem a rolagem: o mundo balança e os braços não, o que dá a sensação de
        passo), com os ombros abaixo do olho e o conjunto erguido ARM_LIFT graus para entrar no quadro."""
        off, _, nod = self.view_bob()
        e = self.pos + off
        s = LINEU_H
        return (cg.T3(*e) @ cg.Ry(self.yaw) @ cg.Rx(-(self.pitch + nod)) @ cg.T3(0, -ARM_DROP, -ARM_BACK)
                @ cg.Rx(ARM_LIFT) @ cg.S3(s, s, s) @ cg.T3(0, -self.lineu_shoulder, 0))

    def draw_lineu(self, r):
        """Desenha o cavaleiro do jogador (só fora das cutscenes e das visões dos rituais)."""
        if not self.first_person or self.cut is not None or self.ritual is not None or self.end_t is not None:
            return
        v, arms = self.lineu_pose()
        s = LINEU_H
        feet = (getattr(self, 'gy', self.pos[1] - EYE_H)) + self.air     # o chão (suavizado) + a altura do pulo
        swimming = self.pl['anim'] == 'Swim'
        if self.third:
            M = cg.T3(self.pos[0], feet if not swimming else WATER_Y - 1.1, self.pos[2]) @ cg.Ry(self.yaw) \
                @ cg.S3(s, s, s)
            faces, cols = self.lineu_part[0]
            r.mesh(v, faces, M, (200, 200, 200), colors=cols, cull=True)
            for p in (1, 2, 3):
                faces, cols = self.lineu_part[p]
                r.mesh(arms if p == 2 else v, faces, M, (200, 200, 200), colors=cols, cull=True)
            return
        if not swimming and self.pitch < -8:         # olhando para baixo: o cinto, o tabardo, as pernas e os pés
            # agachado, os joelhos sobem para perto do olho: o corpo recua para eles não taparem a visão
            back = LINEU_BACK + 0.32 * self.crouch_k
            M = cg.T3(self.pos[0], feet, self.pos[2]) @ cg.Ry(self.yaw) @ cg.T3(0, 0, -back) @ cg.S3(s, s, s)
            faces, cols = self.lineu_part[0]
            r.mesh(v, faces, M, (200, 200, 200), colors=cols, cull=True)
        Ma = self.arm_matrix()
        faces, cols = self.lineu_part[2]
        r.mesh(arms, faces, Ma, (200, 200, 200), colors=cols, cull=True, layer=5)
        c = self.pl['cast']
        if c < 0.32:                                 # brilho mágico na mão que lança o raio
            hand = (Ma @ np.append(arms[self.lineu_hand], 1.0))[:3]
            r.sphere(hand, 0.02 + 0.025 * math.sin(min(1.0, c / 0.32) * math.pi), (170, 230, 255), layer=5.1)

    # --------------------------------------------------------------- update
    def on_update(self, dt, paused):
        self._dt = dt
        t = self.t
        self.update_people(dt)
        self.update_decor(dt)
        self.update_world_sound()
        self.update_volumar(dt, paused)
        if self.cut is not None:
            if paused:
                self.cut_paused(dt)
            else:
                self.update_cut(dt)
            return
        if self.dragon is not None and self.state in ('battle', 'won'):
            self.update_dragon(dt, paused)
        if self.state in ('restore', 'epilogue', 'limbo'):
            self.update_restore(dt)
            self.update_altars(dt)
        self.flash = max(0.0, self.flash - dt * 1.2)
        if self.portal is not None and self.state == 'restore':
            self.portal.update(dt, self.pfx['arc_violet'])
            if not paused and self.portal.near(self.pos):
                self.enter_limbo()
        if self.state == 'limbo' and self.limbo is not None:
            self.limbo.update(dt)
            pb = self.limbo.portal_back
            if pb is not None and not paused and self.ritual is None and pb.near(self.pos):
                self.return_world()
        if self.villagers:
            self.update_villagers(dt)
        if self.state == 'epilogue':
            self.update_epilogue(dt)
        if paused or self.ritual is not None or self.end_t is not None:
            return
        if self.state == 'limbo' and self.limbo is not None and self.limbo.cine is not None:
            if not self.limbo.cine_done():          # cutscene da restauração: o jogador só assiste
                self.hud_hint = ''                   # (a música e os sussurros abaixam em update_altars)
                return
            self.end_limbo_cine()
        self.cool -= dt
        self.hurt = max(0, self.hurt - dt)
        self.iframes = max(0.0, self.iframes - dt)
        k = pygame.key.get_pressed()
        self.yaw += (k[pygame.K_LEFT] - k[pygame.K_RIGHT]) * 90 * dt
        self.pitch = max(PITCH_MIN, min(70, self.pitch + (k[pygame.K_UP] - k[pygame.K_DOWN]) * 60 * dt))
        y = math.radians(self.yaw)
        fw = np.array([math.sin(y), 0, math.cos(y)])
        rt = np.array([-math.cos(y), 0, math.sin(y)])     # f x up (direita da câmera)
        mv = fw * (k[pygame.K_w] - k[pygame.K_s]) + rt * (k[pygame.K_d] - k[pygame.K_a])
        # água: profundidade sob o jogador (0 fora dos lagos e no Limbo)
        wdepth = 0.0 if self.state == 'limbo' else WATER_Y - bed_y(self.pos[0], self.pos[2])
        # CTRL: agacha em terra e no raso; no fundo do lago o mesmo CTRL mergulha (mais abaixo)
        crouching = bool(k[pygame.K_LCTRL] or k[pygame.K_RCTRL]) and wdepth <= SWIM_DEPTH and self.air <= 0
        running = bool(k[pygame.K_LSHIFT] or k[pygame.K_RSHIFT]) and wdepth <= 0.05 and not crouching
        # passada do corpo 3D (animação, balanço da câmera): os passos soam quando o pé toca o chão
        stepped = self.update_lineu(dt, np.linalg.norm(mv) > 0, running, wdepth > SWIM_DEPTH, crouching)
        self.update_jump(dt, wdepth)
        if np.linalg.norm(mv) > 0:
            sp = 17 if running else 10.5                  # mapa espaçado: anda um pouco mais
            if crouching:                                 # agachado: passos curtos e lentos
                sp *= CROUCH_SPEED
            if wdepth > SWIM_DEPTH:                       # nadando: bem mais devagar
                sp *= 0.45
            elif wdepth > 0.05:                           # andando dentro d'água: a água freia as pernas
                sp *= 0.85 - 0.3 * wdepth / SWIM_DEPTH
            if stepped:
                if wdepth > 0.05:                         # na água: ondinhas em vez de passos
                    self.ripples.append([self.pos[0], self.pos[2], 0.0])
                    if wdepth < SWIM_DEPTH:
                        self.pfx['splash'].burst(10, np.array([self.pos[0], WATER_Y + 0.05, self.pos[2]]) + fw * 0.6)
                else:
                    audio.sfx('step_grass')
            new =self.pos + mv / np.linalg.norm(mv) * sp * dt
            if self.state == 'limbo':                     # no Limbo: a borda da ilha e os altares
                new = self.limbo.constrain(new)
                blocked = self.limbo.collide
            else:
                new[0] = max(WORLD[0], min(WORLD[1], new[0]))
                new[2] = max(WORLD[2], min(WORLD[3], new[2]))
                blocked = self.blocked
            if not blocked(new):
                self.pos = new
            else:
                for ax in (0, 2):
                    cand = self.pos.copy()
                    cand[ax] = new[ax]
                    if not blocked(cand):
                        self.pos = cand
                        break
        # olho = chão + altura dos olhos; o chão é suavizado (subir um degrau não dá trancos). Nos lagos o
        # "chão" é o fundo da bacia: no raso Lineu anda nele; no fundo ele BOIA (olhos logo acima da água) e,
        # segurando CTRL, mergulha até perto do fundo - soltando, volta à tona.
        gy = self.ground_y(self.pos[0], self.pos[2])
        if self.state != 'limbo':
            gy = min(gy, bed_y(self.pos[0], self.pos[2]))
        self.gy = getattr(self, 'gy', 0.0)
        self.gy += (gy - self.gy) * min(1.0, dt * 12)
        wdepth = 0.0 if self.state == 'limbo' else WATER_Y - bed_y(self.pos[0], self.pos[2])
        moving = np.linalg.norm(mv) > 0
        diving = wdepth > SWIM_DEPTH and (k[pygame.K_LCTRL] or k[pygame.K_RCTRL])
        self.dive = min(1.0, self.dive + dt * 0.9) if diving else max(0.0, self.dive - dt * 1.4)
        if wdepth > SWIM_DEPTH:
            float_y = WATER_Y + 0.42 + 0.05 * math.sin(t * 2.4)
            deep_y = self.gy + 0.6
            dk = self.dive * self.dive * (3 - 2 * self.dive)
            target = float_y + (deep_y - float_y) * dk
        else:
            # o balanço da passada fica na câmera (view_bob); agachado, o olho desce
            target = self.gy + EYE_H - CROUCH_DROP * self.crouch_k
        self.eye_y = target if self.eye_y is None else self.eye_y + (target - self.eye_y) * min(1.0, dt * 9)
        self.pos[1] = self.eye_y + self.air              # o pulo não é suavizado: é a própria parábola
        # entrou na água / saiu de baixo d'água: respingo
        wet = wdepth > 0.05
        if wet and not self.in_water:
            self.pfx['splash'].burst(30, np.array([self.pos[0], WATER_Y + 0.05, self.pos[2]]))
            self.ripples.append([self.pos[0], self.pos[2], 0.0])
        under = wet and self.pos[1] < WATER_Y - 0.05
        if self.underwater and not under:
            self.pfx['splash'].burst(40, np.array([self.pos[0], WATER_Y + 0.05, self.pos[2]]), speed=(2.0, 5.0))
            self.ripples.append([self.pos[0], self.pos[2], 0.0])
        self.in_water, self.underwater = wet, under
        if wet and wdepth > SWIM_DEPTH and moving and not under and random.random() < dt * 2.5:
            self.ripples.append([self.pos[0], self.pos[2], 0.0])
        for rp in self.ripples:
            rp[2] += dt
        self.ripples = [rp for rp in self.ripples if rp[2] < 1.6]
        audio.get().positional('amb_river', (0.35 if moving else 0.15) if wet and not under else 0.0)
        self.pulse = max(0.0, self.pulse - dt)
        # primeira visão de um reino achatado
        if not self.seen_flat and self.state == 'explore':
            for kg in self.kingdoms:
                if math.hypot(self.pos[0] - kg['c'][0], self.pos[2] - kg['c'][1]) < 16:
                    self.seen_flat = True
                    self.say([('Sir Lineu', 'knight', 'São... planicianos! Daqui de cima eles parecem desenhos no chão, '
                                                      'andando para lá e para cá sem saber que existe um "cima".'),
                              ('Volumar', 'wizard', 'É assim que eu via você, Lineu. O feitiço de Vorax esmagou sete reinos '
                                                    'como este. Enquanto os cristais existirem, eles ficam presos ao plano.')])
                    break
        # cristais: cada um guarda um terço do feitiço
        if self.state == 'explore':
            for i, c in enumerate(self.crystals):
                if not self.got[i] and np.linalg.norm((self.pos - c)[[0, 2]]) < 2.6:
                    self.absorb(i)
                    break
        # projéteis do jogador
        for b in self.bolts:
            b['p'] = b['p'] + b['v'] * dt
            b['t'] -= dt
            if self.dragon is not None and self.state == 'battle' and self.cut is None and self.dragon_hit(b['p']):
                b['t'] = 0
                self.pfx['spark'].burst(45, b['p'])
                audio.sfx('bolt_hit')
                self.damage_dragon()
        for b in self.bolts:                     # rastro de faíscas dos raios
            self.pfx['spark'].burst(1, b['p'], speed=(0.2, 1.0))
        self.bolts = [b for b in self.bolts if b['t'] > 0 and b['p'][1] > 0]
        # empurrão (garra e cauda): velocidade que acaba em knock_t segundos, com colisão
        if self.knock_t > 0:
            self.knock_t -= dt
            new = self.pos + self.knock * dt
            if self.state == 'limbo':
                new = self.limbo.constrain(new)
                if not self.limbo.collide(new):
                    self.pos = new
            else:
                new[0] = max(WORLD[0], min(WORLD[1], new[0]))
                new[2] = max(WORLD[2], min(WORLD[3], new[2]))
                if not self.collide(new, swim=True):
                    self.pos = new
        # bolas de fogo do dragão (as da chuva de meteoros explodem em área ao tocar o chão)
        for f in list(self.fires):
            f['p'] = f['p'] + f['v'] * dt
            f['t'] -= dt
            if f['t'] > 0 and np.linalg.norm(f['p'] - self.pos) < 1.3:
                f['t'] = 0
                self.pfx['flame'].burst(40, f['p'], speed=(1.0, 5.0))
                audio.sfx('vx_fire_hit', 0.8)
                if self.hurt_player():
                    return
        for f in self.fires:                     # rastro de fogo; explode ao tocar o chão
            self.pfx['flame'].burst(3, f['p'], speed=(0.2, 1.2))
            gy = self.ground_y(f['p'][0], f['p'][2])
            if f['p'][1] < gy + 0.3 and f['t'] > 0:
                f['t'] = 0
                self.pfx['flame'].burst(35 if not f.get('splash') else 70, f['p'], speed=(1.0, 5.0 + 2 * f.get('splash', 0)))
                self.pfx['dust'].burst(12, f['p'], speed=(1.0, 3.0))
                if not f.get('splash'):
                    k = max(0.15, min(0.6, 1.0 - math.hypot(*(f['p'] - self.pos)[[0, 2]]) / 50))
                    audio.sfx('vx_fire_hit', k)
                if f.get('splash'):
                    audio.sfx('vx_meteor', 0.8)
                    audio.sfx('vx_fire_hit', 0.5)
                    self.burns.append({'p': np.array([f['p'][0], gy, f['p'][2]]), 't': 1.8, 'max': 1.8, 'r': 1.7})
                    if math.hypot(f['p'][0] - self.pos[0], f['p'][2] - self.pos[2]) < f['splash'] and self.hurt_player():
                        return
        self.fires = [f for f in self.fires if f['t'] > 0 and f['p'][1] > -0.5]
        # chão em chamas: queima quem pisa
        for bn in self.burns:
            bn['t'] -= dt
            if random.random() < 0.6:
                self.pfx['flame'].burst(1, bn['p'] + np.array([random.uniform(-1, 1) * bn['r'] * 0.7, 0.2,
                                                                 random.uniform(-1, 1) * bn['r'] * 0.7]), speed=(0.5, 2.0))
            if bn['t'] > 0.3 and math.hypot(bn['p'][0] - self.pos[0], bn['p'][2] - self.pos[2]) < bn['r']:
                if self.hurt_player():
                    return
        self.burns = [bn for bn in self.burns if bn['t'] > 0]
        if self.dragon_dead and self.dragon is not None:
            if self.dragon_dead < 1.6 <= self.dragon_dead + dt:     # o corpo bate no chão: poeira
                self.pfx['dust'].burst(160, np.array([self.dragon['p'][0], 0.3, self.dragon['p'][2]]))
                audio.sfx('thud')
                audio.sfx('victory')
                self.toast('Vorax caiu! Aperte E para SELÁ-LO no último cristal.', C['gold'], 6)
            self.dragon_dead += dt
        if self.seal_t is not None:
            self.update_seal(dt)

    # ================================================================ RESTAURAÇÃO
    def start_restore(self):
        """Vorax caiu, mas o último sopro dele deixou três marcas: os reinos continuam esmagados,
        o fogo dele queima a Fazenda Plana e o Sol perdeu o brilho. Três rituais desfazem cada uma."""
        self.state = 'restore'
        self.restore_t = self.t
        self.dim_target = 1.0
        self.fires = []
        audio.music('fase7')
        audio.sfx('roar', 0.5)
        for i, (x, z) in enumerate(VFIRES):
            p = np.array([x, 0.1, z])
            self.vfires.append({'p': p, 'hp': 90, 'max': 90,
                                'em': [PX.fire(p, 1.7, seed=60 + i, max_n=110), PX.smoke(p + (0, 1.2, 0), 1.6, seed=70 + i)]})
        self.vol_mode = 'spirit'
        self.wz.update({'anim': 'Idle', 'at': 0.0, 'speed': 1.0, 'base': 'Idle'})     # de pé de novo, como espírito
        self.volumar_pos = self.pos + self.side_vec() * 3.5 + self.fwd_flat() * 2.0
        self.volumar_pos[1] = 0.0
        self.pfx['magic'].burst(200, self.volumar_pos + np.array([0, 1.2, 0]))
        audio.sfx('magic_chime')
        self.path_k = 0.0                       # sem Lineia, as estradas se apagam
        self.say([('Vorax', 'dragon', '(de dentro do cristal) Hehehe... vocês me SELARAM... mas não podem me matar. '
                                      'Ninguém pode.'),
                  ('Sir Lineu', 'knight', 'O que ele quer dizer? O céu ficou cinza, as cores estão sumindo... '
                                          'Volumar, se você estivesse aqui...'),
                  ('Volumar', 'wizard', 'E quem disse que eu não estou, Lineu?'),
                  ('Sir Lineu', 'knight', 'VOLUMAR?! Você está... transparente! Brilhando!'),
                  ('Volumar', 'wizard', 'Um ser volumétrico não morre: o sopro de Vorax destruiu meu corpo, mas não o meu '
                                        'VOLUME. E agora eu entendi o que ele quis dizer. Ouça bem.'),
                  ('Volumar', 'wizard', 'Os deuses antigos não podem morrer. Cada um é a própria Arte em pessoa: matar um '
                                        'deus apagaria a Arte dele do mundo... e o mundo desmoronaria.'),
                  ('Volumar', 'wizard', 'Vorax sabia disso. Ele nunca matou os outros quatro: SELOU cada um e tomou a Arte '
                                        'deles para si. Foi assim que conseguiu achatar Planícia.'),
                  ('Sir Lineu', 'knight', 'E agora que selamos o próprio Vorax...'),
                  ('Volumar', 'wizard', '...as cinco Artes ficaram sem dono. Veja: os reinos continuam esmagados, o fogo dele '
                                        'queima a Fazenda Plana, o Sol se apagou, as cores desbotam e as estradas sumiram. '
                                        'Planícia vai mergulhar no CAOS.'),
                  ('Volumar', 'wizard', 'Mas há esperança. Antes de cair, Origo, o deus do Ponto, escondeu as armas dos '
                                        'deuses num lugar fora do mundo: o LIMBO.')],
                 then=self.open_portal)

    def open_portal(self):
        """Um portal para o Limbo se abre perto do cristal onde Vorax está selado."""
        c = self.seal_c if self.seal_c is not None else self.arena
        u = self.pos - np.array([c[0], self.pos[1], c[2]])
        u = cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, -1.0])
        p = np.array([c[0], 0.0, c[2]]) + u * 7.0
        p[1] = self.ground_y(p[0], p[2])
        self.portal = LB.Portal(p, math.degrees(math.atan2(u[0], u[2])))
        audio.sfx('portal_open', 1.0)
        audio.sfx('sp_charge', 0.8)
        self.pfx['arc_violet'].burst(200, self.portal.center())
        self.say([('Volumar', 'wizard', 'Um portal! Ele leva ao Limbo. Mas eu não posso entrar: sem corpo, eu me perderia '
                                        'entre os mundos. Você terá de ir sozinho, Lineu.'),
                  ('Sir Lineu', 'knight', 'Sozinho... Tudo bem. Por Planícia!')])

    # ------------------------------------------------- telas de carregamento dos portais
    def abrir_carga(self, nome, trabalho, ao_fim):
        """Atravessar um portal: a tela de carregamento cobre a fase enquanto o outro mundo é montado (o trabalho
        roda com a tela já à vista) e some quando o jogador aperta uma tecla; aí ao_fim segue a história."""
        def fim():
            self.carga = None
            ao_fim()
        audio.get().stop_positional()
        audio.get().stop_loop()
        pygame.mixer.music.fadeout(700)
        self.carga = TelaCarregamento(nome, trabalho, fim, auto=self.game.driver is not None)
        self.sync_mouse()

    def update(self, dt):
        if self.carga is not None:
            self.carga.update(dt)
            return
        super().update(dt)

    def draw(self, surf):
        if self.carga is not None:
            self.carga.draw(surf)
            return
        super().draw(surf)

    def enter_limbo(self):
        if self.carga is None:
            self.abrir_carga('limbo', self.carregar_limbo, self.chegar_limbo)

    def carregar_limbo(self):
        if self.limbo is None:
            self.limbo = LB.Limbo(self)
        marco(0.7)
        self.state = 'limbo'
        self.pos = self.limbo.spawn() + np.array([0, EYE_H, 0])
        self.gy = 0.0
        self.yaw, self.pitch = 0.0, 4.0
        if self.gpu:
            self.prewarm_gpu()                     # texturas e malhas do Limbo sobem para a GPU ainda aqui

    def chegar_limbo(self):
        self.flash = 1.0
        audio.sfx('portal_whoosh', 1.0)
        audio.sfx('phase_jump', 0.7)
        audio.music('limbo')                       # trilha própria do Limbo (Sirens in Darkness, CC0)
        audio.ambience(['amb_dimension', 'amb_wind'])
        self.say([('Sir Lineu', 'knight', 'Que lugar é este? Não há chão além desta ilha... só estrelas, para todos os lados.'),
                  ('Sir Lineu', 'knight', 'Aquele desenho no chão... é o PENTAGRAMA da lenda! E em cada ponta, um altar com '
                                          'uma arma.'),
                  ('Eco de Origo', 'ghost', 'Bem-vindo ao Limbo, viajante. Aqui repousam as armas dos cinco. Que o digno as '
                                            'desperte.')])

    def try_weapon(self, key):
        """Antes do livro: a arma repele Lineu (ele não tem sangue divino)."""
        k = [g['key'] for g in LB.GODS].index(key)
        g = LB.GODS[k]
        a = LB.altar_pos(k)
        self.pfx['arc_gold'].burst(120, a + np.array([0, 2.6, 0]))
        self.pfx['spark'].burst(60, a + np.array([0, 2.6, 0]))
        audio.sfx('sp_break', 1.0)
        audio.sfx('forcefield', 0.8)
        self.hurt = 0.35
        v = self.pos - a
        v[1] = 0
        self.knock = cg.normalize(v) * 10.0
        self.knock_t = 0.25
        lines = [('Sir Lineu', 'knight', f'AI! O {g["arma"]} me repeliu como um raio!')]
        if not self.limbo.tried:
            lines += [('Eco de Origo', 'ghost', 'Só o sangue dos deuses empunha estas armas, mortal.'),
                      ('Sir Lineu', 'knight', 'Sangue divino... eu sou só um cavaleiro nascido na grade de pixels.'),
                      ('Sir Lineu', 'knight', 'Mas o que é aquilo no centro do pentagrama? Um sexto altar, quebrado... e um '
                                              'livro brilhando em cima dele.')]
        self.limbo.tried = True
        self.say(lines)

    def read_book(self):
        """'A Arte dos Geômetras': Lineu reconhece as cinco Artes que aprendeu na jornada."""
        self.limbo.book = True
        c = LB.LIMBO + LB.BOOK_POS + np.array([0, 1.6, 0])
        self.pfx['arc_gold'].burst(300, c)
        self.pfx['arc_violet'].burst(200, c)
        for k, g in enumerate(LB.GODS):                     # um raio de luz do livro até cada altar
            self.pfx['arc_gold'].burst(80, LB.altar_pos(k) + np.array([0, 1.5, 0]))
        audio.sfx('magic_chime', 1.0)
        audio.sfx('sp_charge', 1.0)
        audio.sfx('powerup', 0.8)
        self.flash = 0.6
        self.say([('A Arte dos Geômetras', '', '"Ponto. Reta. Cor. Curva. Luz. Os deuses as criaram, mas nenhuma Arte '
                                               'pertence a um sangue: ela pertence a quem a estuda."'),
                  ('Sir Lineu', 'knight', 'A capa tem o pentagrama da lenda... e quando eu toco o livro, eu... eu RECONHEÇO '
                                          'cada símbolo!'),
                  ('Sir Lineu', 'knight', 'O pixel que acende na grade, a reta de um ponto a outro, as cores que se '
                                          'misturam, as curvas de Bézier, a luz e a sombra... Eu aprendi tudo isso na jornada!'),
                  ('Eco de Origo', 'ghost', 'Então a profecia falava de você: alguém nascido na grade de pixels, que aprendeu '
                                            'as artes perdidas. Um GEÔMETRA.'),
                  ('Eco de Origo', 'ghost', 'As armas agora respondem a você. Cada altar guarda um desafio da sua Arte. '
                                            'Desperte as cinco e Planícia sairá do caos.')])

    def open_portal_back(self):
        self.limbo.portal_back = LB.Portal(self.limbo.spawn() + np.array([0, 0, -2.0]), 0.0)
        audio.sfx('portal_open', 1.0)
        self.toast('O portal de volta se abriu na borda da ilha.', C['gold'], 4)

    def return_world(self):
        if self.carga is None:
            self.abrir_carga('retorno', self.carregar_retorno, self.chegar_retorno)

    def carregar_retorno(self):
        self.state = 'restore'
        self.portal = None
        self.set_realista(True)                   # a Planícia transcendida é montada atrás da tela
        marco(0.6)
        self.free_limbo()
        marco(0.7)
        self.pos = np.array([0.0, EYE_H, -6.0 * K])           # a praça (go_to_plaza, sem o som)
        self.yaw, self.pitch = 0.0, 6.0
        self.volumar_pos = self.pos + np.array([3.0, -EYE_H, 4.0])
        if self.gpu:
            self.prewarm_gpu()

    def chegar_retorno(self):
        self.flash = 1.0
        audio.sfx('portal_whoosh', 1.0)
        self.start_epilogue(back=True)

    # modelos que só existem no Limbo: saem da memória quando Lineu volta (o Limbo não é mais visitado)
    LIMBO_MODELOS = ('estatua_', 'limbo_', 'arma_', 'livro_geometras')

    def free_limbo(self):
        """Descarrega o Limbo ao voltar para Planícia: o templo, as estátuas, as armas, as texturas do buraco
        negro e do céu de nebulosa e os rituais já feitos. Na GPU, as malhas que deixam de ser desenhadas já
        saem sozinhas (render_gpu._collect); aqui sai o lado da CPU, que segurava tudo até o fim da fase."""
        import gc
        self.limbo = None
        self.rituals = {}
        if self.limbo_sky is not None:
            try:
                self.limbo_sky[0].release()
            except Exception:
                pass
            self.limbo_sky = None
        for n in [n for n in MDL._cache if isinstance(n, str) and n.startswith(self.LIMBO_MODELOS)]:
            del MDL._cache[n]
        gc.collect()

    def free_planicia_simples(self):
        """Na Planícia transcendida, a vegetação low poly (blocos 'veg'), as nuvens 3D, a grama do shader e as
        sombras planares deixam de ser desenhadas (vêm as árvores texturizadas, o céu em panorama, a vegetação
        rasteira e o shadow mapping): saem da memória. As construções e as montanhas continuam."""
        import gc
        self.chunks = [ch for ch in self.chunks if not ch['veg']]
        self.clouds = []
        self.shadow_mesh = None
        if self.gpu and hasattr(self.r, 'grass_release'):
            self.r.grass_release()
        gc.collect()

    def go_to_plaza(self, quiet=False):
        self.pos = np.array([0.0, EYE_H, -6.0 * K])
        self.yaw, self.pitch = 0.0, 6.0
        self.volumar_pos = self.pos + np.array([3.0, -EYE_H, 4.0])
        audio.sfx('portal_whoosh')
        if quiet:
            return
        self.say([('Volumar', 'wizard', 'Os santuários foram erguidos por deuses antigos, muito antes de Planícia ser plana. '
                                        'O roxo, da Forma, fica a noroeste, além do castelo. O azul, da Água, a leste, '
                                        'depois do lago. O dourado, da Luz, a sudoeste.'),
                  ('Volumar', 'wizard', 'Siga os sussurros... ou o minimapa. Suba os degraus do círculo, aproxime-se do altar e aperte E.'),
                  ('Sir Lineu', 'knight', 'Sussurros. Claro. Nada assustador nisso.')])

    def near_altar(self):
        """Altar do Limbo ao alcance (cujo ritual ainda não foi feito)."""
        if self.state != 'limbo' or self.ritual or self.limbo is None:
            return None
        k = self.limbo.near_altar(self.pos)
        return k if k is not None and k not in self.restored else None

    def open_ritual(self, key):
        if key in self.restored or self.ritual:
            return
        cls = {'forma': RT.RitualForma, 'agua': RT.RitualAgua, 'luz': RT.RitualLuz, 'croma': RT.RitualCroma,
               'lineia': RT.RitualLineia}[key]
        rt = self.rituals.get(key) or cls(self)
        self.rituals[key] = rt
        self.ritual = rt
        self.cam_blend = 1.0 if self.state == 'limbo' else 0.0      # do Limbo, a visão abre direto no mundo
        self.concept_title, self.concept = rt.concept_title, rt.concept
        audio.sfx('book_open')
        if key == 'forma':
            self.ritual_castle['hide'] = True
        if not getattr(rt, 'seen', False):
            rt.seen = True
            self.say(rt.intro)

    def close_ritual(self):
        if self.ritual is None:
            return
        if self.ritual.key == 'forma':
            self.ritual_castle['hide'] = False
        if self.ritual.key == 'agua':
            self.ritual.water.active = False
        self.ritual = None
        self.concept_title, self.concept = self.base_concept
        audio.sfx('book_close')

    def ritual_done(self, rt):
        self.restored.add(rt.key)
        self.update_dim()
        rt.close_t = 1.8
        if rt.key == 'lineia':
            self.path_restore_t = self.t
        if rt.key == 'forma':
            self.rise_t = self.t
            self.spawn_villagers()
            audio.sfx('thud')
            self.pfx['magic'].burst(160, np.array([self.ritual_castle['x'], 3.0, self.ritual_castle['z']]))

    def extinguish(self, f):
        f['em'][0].active = False
        f['em'][1].rate = 30
        f['out_t'] = self.t
        f['em'][1].burst(25, f['p'] + (0, 0.6, 0))

    def restore_light(self, L):
        """O Sol volta: luz direcional nova, termo especular de Phong e sombras planares."""
        self.r.light = cg.normalize(L)
        self.r.spec = (0.32, 24.0)
        self.update_dim()
        self.build_shadows()

    def update_dim(self):
        """Mundo cinza: metade é a falta de Sol (Lúmen), metade a falta de cor (Croma, 1/3 por pigmento)."""
        self.dim_target = 0.5 * (0.0 if 'luz' in self.restored else 1.0) + 0.5 * (1.0 - self.croma_n / 3.0)

    def croma_paint(self, n):
        self.croma_n = n
        self.update_dim()

    # ================================================================ PLANÍCIA TRANSCENDIDA
    # vegetação antiga -> modelos texturizados: Stylized Nature MegaKit (mk_*) e pacotes do Poly Pizza (Quaternius, CC0)
    MK_TREES = ['mk_commontree_1', 'mk_commontree_2', 'mk_commontree_3', 'mk_commontree_4', 'mk_commontree_5']
    REAL_VEG = {
        'oak': MK_TREES,
        'oak_autumn': ['outono_1', 'bordo_2', 'bordo_4', 'bordo_5'],
        'pine': ['mk_pine_1', 'mk_pine_2', 'mk_pine_3', 'mk_pine_4', 'mk_pine_5'],
        'bush': ['mk_bush_common_flowers', 'arbusto_2', 'arbusto_flor_1'],
        'cursed_tree': ['mk_twistedtree_1', 'mk_twistedtree_2', 'mk_twistedtree_3', 'mk_twistedtree_4',
                        'mk_twistedtree_5'],                     # a maldição de Vorax se desfez
        'dead_tree': MK_TREES,
    }
    REAL_SCALE = {'bush': 1.25, 'cursed_tree': 0.95, 'pine': 0.95}
    # vegetação rasteira (MegaKit): (modelo, altura em m, vento, lança sombra)
    COVER = {
        'grama': [('mk_grass_common_short', 0.40, 1.6), ('mk_grass_common_tall', 0.56, 1.8),
                  ('mk_grass_wispy_short', 0.38, 1.6), ('mk_grass_wispy_tall', 0.52, 1.8)],
        'flor': [('mk_flower_3_group', 0.62, 1.2), ('mk_flower_4_group', 0.70, 1.2), ('mk_flower_3_single', 0.55, 1.3),
                 ('mk_flower_4_single', 0.62, 1.3), ('mk_clover_1', 0.30, 1.0), ('mk_clover_2', 0.32, 1.0)],
        'mato': [('mk_fern_1', 0.85, 0.9), ('mk_plant_1', 0.55, 1.0), ('mk_plant_1_big', 1.1, 0.8),
                 ('mk_mushroom_common', 0.28, 0.0), ('mk_mushroom_laetiporus', 0.32, 0.0)],
        'pedra': [('mk_pebble_round_1', 0.07, 0.0), ('mk_pebble_round_3', 0.07, 0.0), ('mk_pebble_square_2', 0.09, 0.0),
                  ('mk_pebble_square_5', 0.08, 0.0), ('mk_rock_medium_1', 1.0, 0.0), ('mk_rock_medium_3', 1.1, 0.0)],
    }
    COVER_R = {'grama': 26.0, 'flor': 42.0, 'mato': 46.0, 'pedra': 50.0, 'pedra_g': 80.0, 'pedra_c': 50.0,
               'bosque': 150.0, 'moita': 90.0, 'campo': 48.0}
    GRASS_TINT = (0.40, 0.66, 0.27)                       # a grama do MegaKit é branca: o shader dele a pinta

    def set_realista(self, on):
        """Depois do Limbo, com as cinco Artes de volta, Planícia ganha uma camada a mais de realidade: árvores
        texturizadas que balançam ao vento, sombras por shadow mapping e reflexo do mundo nos lagos. Só na
        renderização pela GPU (e se não foi desligado em Configurações)."""
        # 'auto' (padrão): só numa placa de vídeo dedicada - na integrada (Intel) o quadro fica pesado demais
        pref = self.game.settings.get('realista', 'auto')
        vendor = str(getattr(self.r, 'info', {}).get('GL_VENDOR', '')).lower() if self.gpu else ''
        allowed = pref is True or pref == 'sim' or (pref == 'auto' and 'intel' not in vendor)
        on = bool(on and self.gpu and allowed)
        if on:
            try:
                from engine import texmodel
                if not texmodel.exists():
                    on = False
                else:
                    names = sorted({n for lst in self.REAL_VEG.values() for n in lst})
                    for n in names:
                        parts, rad = texmodel.load(n)
                        self.r.tex_model(n, parts, rad)
                    self.build_cover(texmodel)
                    self.real_veg = []
                    for i, tr in enumerate(self.veg):
                        lst = self.REAL_VEG.get(tr['kind'])
                        if not lst:
                            continue
                        h = int(abs(tr['x'] * 7.3 + tr['z'] * 13.1 + i * 3.7))
                        name = lst[h % len(lst)]
                        k = tr['s'] * self.REAL_SCALE.get(tr['kind'], 1.0)
                        M = cg.T3(tr['x'], 0, tr['z']) @ cg.Ry(tr['ry']) @ cg.S3(k, k, k)
                        wind = 0.5 if tr['kind'] == 'bush' else 1.0
                        self.real_veg.append((name, M, tr['x'], tr['z'], wind, (h % 628) / 100.0, k))
            except Exception as e:
                print('[Fase IX] Planícia transcendida indisponível:', e)
                on = False
        self.realista = on
        if on:
            self.free_planicia_simples()
        if self.gpu:
            self.r.fx_shadows = on
            self.r.fx_reflect = on
            self.r.refl_y = WATER_Y
            self.r.look = on                      # luz de céu, oclusão de ambiente e pós-processamento
            if on:
                self.setup_sky_ground()
            if not hasattr(self, '_fog_base'):
                self._fog_base = self.r.fog_color
            self.r.fog_color = (196, 208, 226) if on else self._fog_base

    def setup_sky_ground(self):
        """Céu em panorama (Poly Haven, CC0) e texturas de detalhe no gramado e no caminho."""
        import json
        r = self.r
        tdir = os.path.join(ASSETS, 'textures')
        try:
            if r.sky_tex is None:
                with open(os.path.join(tdir, 'ceu_planicia.json')) as f:
                    info = json.load(f)
                r.set_skybox(pygame.image.load(os.path.join(tdir, 'ceu_planicia.jpg')), info['sun_u'])
            r.set_ground_detail(pygame.image.load(os.path.join(tdir, 'chao_detalhe.png')),
                                pygame.image.load(os.path.join(tdir, 'caminho_detalhe.png')))
        except Exception as e:
            print('[Fase IX] céu/chão da Planícia transcendida:', e)
        r.mark_ground(self.ground[0], 1)
        r.mark_ground(self.far_ground[0], 1)
        r.mark_ground(self.path[0], 2)

    def draw_real_veg(self, r, eye, cut):
        r.time = self.t
        for name, M, x, z, wind, ph, k in self.real_veg:
            if abs(x - eye[0]) > cut or abs(z - eye[2]) > cut:
                continue
            r.tmesh(name, M, wind, ph)
        # vegetação rasteira: blocos de 12 m perto da câmera (descarte por bloco)
        cs = self.cover_cell
        for kind, rad in self.COVER_R.items():
            cells = self.cover.get(kind) or {}
            i0, i1 = math.floor((eye[0] - rad) / cs), math.floor((eye[0] + rad) / cs)
            j0, j1 = math.floor((eye[2] - rad) / cs), math.floor((eye[2] + rad) / cs)
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    cell = cells.get((i, j))
                    if not cell:
                        continue
                    cx, cz = (i + 0.5) * cs, (j + 0.5) * cs
                    if math.hypot(cx - eye[0], cz - eye[2]) > rad + cs * 0.71:
                        continue
                    if not r.visible((cx, 0.5, cz), cs * 0.75 + 1.0):
                        continue
                    for name, inst in cell.items():
                        r.tmesh_many(name, inst)

    def build_cover(self, texmodel):
        """Espalha a vegetação rasteira do MegaKit pelo chão livre (um tapete de grama, flores, trevos, samambaias e
        cogumelos perto das árvores, pedrinhas), uma vez, guardada por blocos de 12 m como arrays de instâncias
        prontos para a GPU. Os testes de chão livre são vetorizados (numpy): ~100 mil pontos em menos de 1 s."""
        if getattr(self, 'cover', None):
            return
        rng = np.random.default_rng(77)
        for kind, lst in self.COVER.items():
            for name, h, wind in lst:
                parts, rad = texmodel.load(name)
                if kind == 'grama':
                    parts = [dict(p, col=self.GRASS_TINT) for p in parts]
                fade = self.COVER_R[kind] if kind in ('grama', 'flor', 'mato') else 0.0
                self.r.tex_model(name, parts, rad, casts=kind in ('mato', 'pedra'), fade=fade)
        x0, x1, z0, z1 = WORLD
        step = 0.78
        gx, gz = np.meshgrid(np.arange(x0 + 2, x1 - 2, step), np.arange(z0 + 2, z1 - 2, step), indexing='ij')
        X = (gx + rng.uniform(-0.38, 0.38, gx.shape)).ravel()
        Z = (gz + rng.uniform(-0.38, 0.38, gz.shape)).ravel()

        def free_mask(X, Z, m):
            ok = ~((np.abs(X) < 2.4 + m) & (Z > PATH_Z[0] - 1) & (Z < PATH_Z[1] + 1))
            bx0, bx1, bz0, bz1 = CASTLE_BOX
            ok &= ~((X > bx0 - 1 - m) & (X < bx1 + 1 + m) & (Z > bz0 - 1 - m) & (Z < bz1 + 1 + m))
            for cx, cz, ax, az in LAKES:
                ok &= ((X - cx) / (ax + 1.8 + m)) ** 2 + ((Z - cz) / (az + 1.8 + m)) ** 2 >= 1
            for cx, cz, rr in list(self.colliders) + [(f['x'], f['z'], f['s'] * 0.6) for f in self.flat]:
                ok &= (X - cx) ** 2 + (Z - cz) ** 2 >= (rr + 0.5) ** 2
            for d in self.decor:
                ok &= (X - d['x']) ** 2 + (Z - d['z']) ** 2 >= 2.5 ** 2
            return ok
        ok = free_mask(X, Z, 0.2)
        X, Z = X[ok], Z[ok]
        V = rng.random(len(X))
        # perto de árvores: samambaias, plantas e cogumelos
        TX = np.array([tr['x'] for tr in self.veg]) if self.veg else np.zeros(1)
        TZ = np.array([tr['z'] for tr in self.veg]) if self.veg else np.zeros(1)
        near = np.zeros(len(X), bool)
        for tx, tz in zip(TX, TZ):
            near |= (X - tx) ** 2 + (Z - tz) ** 2 < 36.0
        cs = self.cover_cell = 12.0
        self.cover = {k: {} for k in self.COVER}

        def put(kind, sel, hmul=(0.8, 1.25)):
            lst = self.COVER[kind]
            xs, zs = X[sel], Z[sel]
            n = len(xs)
            if not n:
                return
            pick = rng.integers(0, len(lst), n)
            ang = rng.uniform(0, 2 * np.pi, n)
            hs = np.array([lst[k][1] for k in pick]) * rng.uniform(*hmul, n)
            winds = np.array([lst[k][2] for k in pick])
            c, s_ = np.cos(ang), np.sin(ang)
            # matriz T(x,0,z)·Ry·S(h) por colunas (16 valores) + vento + fase
            rows = np.zeros((n, 18), np.float32)
            wide = hs * (1.45 if kind == 'grama' else 1.0)       # touceiras mais largas: se encostam num tapete
            rows[:, 0], rows[:, 2] = c * wide, -s_ * wide
            rows[:, 5] = hs * rng.uniform(0.85, 1.15, n)
            rows[:, 8], rows[:, 10] = s_ * wide, c * wide
            rows[:, 12], rows[:, 14], rows[:, 15] = xs, zs, 1.0
            rows[:, 16], rows[:, 17] = winds, rng.uniform(0, 6.28, n)
            ci, cj = np.floor(xs / cs).astype(np.int64), np.floor(zs / cs).astype(np.int64)
            code = ((ci + 1000) * 2000 + (cj + 1000)) * 64 + pick          # (bloco, modelo) num inteiro: agrupa por ordenação
            order = np.argsort(code, kind='stable')
            code, rows = code[order], rows[order]
            cuts = np.flatnonzero(np.diff(code)) + 1
            for seg, c0 in zip(np.split(rows, cuts), code[np.r_[0, cuts]]):
                k = int(c0 % 64)
                cell = int(c0 // 64)
                key = (cell // 2000 - 1000, cell % 2000 - 1000)
                self.cover[kind].setdefault(key, {})[lst[k][0]] = seg
        put('grama', V < 0.80)
        put('flor', (V >= 0.80) & (V < 0.855), (0.85, 1.2))
        put('mato', (V >= 0.855) & (V < 0.92) & near, (0.8, 1.3))
        put('pedra', (V >= 0.92) & (V < 0.925), (0.8, 1.6))
        # pedras maiores pelo campo e pedrinhas na beira do caminho
        bx = rng.uniform(x0 + 4, x1 - 4, 400)
        bz = rng.uniform(z0 + 4, z1 - 4, 400)
        okb = free_mask(bx, bz, 1.6)
        X, Z = bx[okb][:120], bz[okb][:120]
        lst_all = self.COVER['pedra']
        self.COVER['pedra_g'] = lst_all[4:]
        self.cover['pedra_g'] = {}
        put('pedra_g', np.ones(len(X), bool), (0.7, 1.4))
        zs = np.arange(PATH_Z[0] + 2, PATH_Z[1] - 2, 1.1)
        side = np.where(rng.random(len(zs)) < 0.5, -1, 1)
        X, Z = side * rng.uniform(2.5, 3.4, len(zs)), zs + rng.uniform(-0.4, 0.4, len(zs))
        self.COVER['pedra_c'] = lst_all[:4]
        self.cover['pedra_c'] = {}
        put('pedra_c', np.ones(len(X), bool), (0.9, 1.7))
        # MAIS VEGETAÇÃO nas áreas abertas (o campo ficava seco): bosquetes de árvores e arbustos em manchas
        # (ruído de baixa frequência decide onde há mata) e campos de flores, longe do caminho e das construções
        n = 9000
        cx_ = rng.uniform(x0 + 6, x1 - 6, n)
        cz_ = rng.uniform(z0 + 6, z1 - 6, n)
        okm = free_mask(cx_, cz_, 2.6) & (np.abs(cx_) > 9.0)
        far_t = np.ones(n, bool)
        for tx, tz in zip(TX, TZ):
            far_t &= (cx_ - tx) ** 2 + (cz_ - tz) ** 2 > 8.0 ** 2
        def field(x, z, f, seed):                 # ruído suave (soma de senos) para as manchas de mata e de flores
            return (np.sin(x * f + seed) * np.cos(z * f * 1.3 - seed * 0.7) + np.sin((x + z) * f * 0.7 + seed * 2.1)) / 2
        mata = field(cx_, cz_, 0.045, 1.7)
        Xa, Za = cx_[okm & far_t], cz_[okm & far_t]
        ma = mata[okm & far_t]
        # árvores: só onde a "mata" é alta; uma escolha gulosa garante pelo menos 5,5 m entre elas
        cand = np.flatnonzero(ma > 0.35)
        rng.shuffle(cand)
        keep = []
        for i in cand:
            if len(keep) >= 220:
                break
            if all((Xa[i] - Xa[j]) ** 2 + (Za[i] - Za[j]) ** 2 > 5.5 ** 2 for j in keep[-60:]):
                keep.append(i)
        self.COVER['bosque'] = [('mk_commontree_1', 8.5, 1.0), ('mk_commontree_2', 8.0, 1.0), ('mk_commontree_3', 9.5, 1.0),
                                ('mk_commontree_4', 9.0, 1.0), ('mk_commontree_5', 7.0, 1.0), ('mk_pine_1', 9.0, 0.8),
                                ('mk_pine_3', 9.5, 0.8), ('bordo_4', 8.0, 1.0)]
        self.cover['bosque'] = {}
        X, Z = Xa[keep], Za[keep]
        put('bosque', np.ones(len(X), bool), (0.85, 1.2))
        for x, z in zip(X, Z):
            self.colliders.append((float(x), float(z), 0.6))
        # arbustos: na borda das manchas de mata
        sel = np.flatnonzero((ma > 0.05) & (ma < 0.55))[:420]
        self.COVER['moita'] = [('mk_bush_common_flowers', 1.7, 0.5), ('arbusto_2', 1.5, 0.5), ('arbusto_flor_1', 1.4, 0.5),
                               ('mk_plant_1_big', 1.3, 0.8), ('mk_fern_1', 1.0, 0.9)]
        self.cover['moita'] = {}
        X, Z = Xa[sel], Za[sel]
        put('moita', np.ones(len(X), bool), (0.8, 1.3))
        # campos de flores: muitos tufos onde o outro ruído é alto
        n = 14000
        fx_ = rng.uniform(x0 + 4, x1 - 4, n)
        fz_ = rng.uniform(z0 + 4, z1 - 4, n)
        flor = field(fx_, fz_, 0.07, 4.3)
        okf = free_mask(fx_, fz_, 0.6) & (flor > 0.45)
        X, Z = fx_[okf], fz_[okf]
        self.COVER['campo'] = self.COVER['flor']
        self.cover['campo'] = {}
        put('campo', np.ones(len(X), bool), (0.85, 1.25))

    def build_shadows(self):
        """SOMBRAS PLANARES: cada objeto é projetado no chão ao longo da luz (Pₛ = P - (P_y/L_y)·L) e o
        contorno da sombra é o fecho convexo dos pontos projetados. A luz não se move mais, então as
        sombras são calculadas uma vez e desenhadas como uma única malha."""
        L = self.r.light
        polys = []

        def add(verts, M):
            w = verts @ M[:3, :3].T + M[:3, 3]
            if len(w) > 60:
                w = w[np.linspace(0, len(w) - 1, 60).astype(int)]
            sh = cg.planar_shadow(w, L, 0.0)
            hull = cg.convex_hull(sh[:, [0, 2]])
            if len(hull) >= 3:
                polys.append(hull)
        skip = {id(MDL.load(n)) for n in ('mountain', 'lily_large', 'lily_small')}   # sem sombra (longe / na água)
        for m, M, _, _ in self.props:
            if id(m) not in skip:
                add((m.lod or m).verts, M)
        for tr in self.veg:
            add((tr['m'].lod or tr['m']).verts, tr['M'])
        for fp in self.flat:
            M = cg.T3(fp['x'], 0, fp['z']) @ cg.Ry(fp['ry']) @ cg.S3(fp['s'], fp['s'], fp['s'])
            add((fp['m'].lod or fp['m']).verts, M)
        for d in self.decor:
            mesh = self.fountain_mesh if d['kind'] == 'fountain' else self.brazier_mesh
            add(mesh[0], cg.T3(d['x'], 0, d['z']))
        add(self.obelisk_mesh[0], cg.T3(*self.obelisk_pos))
        # cada contorno vira um octógono (8 vértices, repetindo o último se faltar): todas as sombras caem
        # num único grupo de faces e o renderizador as processa de uma vez, vetorizado
        V, F = [], []
        for hull in polys:
            if len(hull) > 8:
                hull = [hull[i] for i in np.linspace(0, len(hull) - 1, 8).astype(int)]
            hull = list(hull) + [hull[-1]] * (8 - len(hull))
            b = len(V)
            V.extend((x, 0.035, z) for x, z in hull)
            F.append(tuple(range(b, b + 8)))
        self.shadow_mesh = (np.array(V, dtype=float), F)

    def draw_obelisk_shadow(self, r, L):
        sh = cg.planar_shadow(self.obelisk_mesh[0] + self.obelisk_pos, L, 0.0)
        hull = cg.convex_hull(sh[:, [0, 2]])
        if len(hull) >= 3:
            v = np.array([(x, 0.04, z) for x, z in hull])
            r.mesh(v, [tuple(range(len(hull)))], None, (14, 20, 14), layer=0.62, light=False, cull=False)

    def update_restore(self, dt):
        self.dim += (self.dim_target - self.dim) * min(1.0, dt * 1.2)
        if abs(self.dim - self.dim_target) < 0.01:
            self.dim = self.dim_target
        self.r.dim = 0.0 if (self.state == 'limbo' and self.ritual is None) else self.dim
        if getattr(self, 'path_restore_t', None) is not None:
            self.path_k = min(1.0, (self.t - self.path_restore_t) / 2.0)
        for f in self.vfires:
            for em in f['em']:
                em.update(dt)
            if f.get('out_t') is not None and self.t - f['out_t'] > 3.0:
                f['em'][1].active = False
        rt = self.ritual
        if rt is not None:
            rt.update(dt)
            if rt.done:
                rt.close_t -= dt
                if rt.close_t <= 0:
                    self.close_ritual()
                    self.after_ritual(rt.key)

    def after_ritual(self, key):
        n = len(self.restored)
        lines = {
            'agua': ('Sir Lineu', 'knight', 'O Cajado da Centelha acendeu! E lá em Planícia não sobrou nenhuma chama de Vorax.'),
            'lineia': ('Sir Lineu', 'knight', 'O Arco do Horizonte brilha... e as estradas de Planícia voltaram a ligar os reinos!'),
            'croma': ('Sir Lineu', 'knight', 'O prisma se encheu de cores! Planícia não está mais desbotada.'),
            'forma': ('Sir Lineu', 'knight', 'As adagas de Bézia despertaram! Os reinos estão se ERGUENDO: os planicianos agora '
                                             'têm frente, lado... e verso!'),
            'luz': ('Sir Lineu', 'knight', 'A Espada Solar arde como o próprio Sol! E lá fora as sombras voltaram ao chão.'),
        }
        msg = [lines[key]]
        then = None
        if n < 5:
            msg.append(('Sir Lineu', 'knight', f'{n} de 5 armas despertas. Faltam {5 - n}.'))
        else:
            msg += [('Eco de Origo', 'ghost', 'As cinco Artes voltaram ao mundo - não pelas mãos dos deuses, mas pelas de um '
                                              'Geômetra. Planícia está salva do caos.'),
                    ('Eco de Origo', 'ghost', 'As armas ficam aqui, guardadas para sempre. O portal o levará de volta, Lineu.')]
            then = self.open_portal_back
        if self.state == 'limbo' and self.limbo is not None:
            self.limbo_fala = (msg, then)             # só depois da cutscene da restauração (end_limbo_cine)
        else:
            self.say(msg, then=then)

    # ================================================================ ALDEÕES 3D
    def spawn_villagers(self):
        """Os planicianos 2D ganham corpo: cada reino erguido recebe aldeões 3D com animação esquelética
        pré-calculada (andar, parado e aceno - modelos glTF processados por tools/bake_gltf.py)."""
        rnd = random.Random(31)
        names = list(VILLAGER_NAMES)
        rnd.shuffle(names)
        zones = []
        for kg in self.kingdoms:
            ox, oz = kg['o'][0], kg['o'][2]
            zones.append(((ox + 1, ox + kg['w'] - 1, oz + 1, oz + kg['h'] - 1), len(kg['folk'])))
        zones.append(((-12.0 * K, 12.0 * K, -14.0 * K, 4.0 * K), 4))   # praça do castelo
        for zone, n in zones:
            for _ in range(n):
                x, z = self.villager_spot(zone, rnd)
                kind = rnd.choice(VILLAGER_KINDS)
                self.villagers.append({'kind': kind, 'x': x, 'z': z, 'yaw': rnd.uniform(0, 360), 'zone': zone,
                                       'state': 'idle', 'timer': rnd.uniform(0.5, 3.0), 'at': rnd.uniform(0, 1),
                                       'anim': 'idle', 'target': None, 'name': names.pop() if names else 'Aldeão',
                                       'line': rnd.randrange(len(VILLAGER_LINES)), 'rnd': random.Random(rnd.random()),
                                       's': 1.55 / self.vill_h[kind]})

    def villager_spot(self, zone, rnd):
        x0, x1, z0, z1 = zone
        for _ in range(40):
            x, z = rnd.uniform(x0, x1), rnd.uniform(z0, z1)
            if any(math.hypot(x - cx, z - cz) < r + 0.6 for cx, cz, r in self.colliders) or self.in_castle(x, z, 1.0):
                continue
            if any(math.hypot(x - f['x'], z - f['z']) < f['s'] * 0.75 for f in self.flat):
                continue
            if any(((x - cx) / (ax + 1)) ** 2 + ((z - cz) / (az + 1)) ** 2 < 1 for cx, cz, ax, az in LAKES):
                continue
            return x, z
        return (x0 + x1) / 2, (z0 + z1) / 2

    def update_villagers(self, dt):
        px, pz = self.pos[0], self.pos[2]
        for v in self.villagers:
            dist = math.hypot(v['x'] - px, v['z'] - pz)
            if dist > 90:                                  # longe demais: nem anima
                continue
            if dist < 3.6 and self.state in ('restore', 'epilogue'):
                # o aldeão para, vira para o cavaleiro e acena
                if v['state'] != 'greet':
                    v['state'], v['anim'], v['at'] = 'greet', 'emote-yes', 0.0
                want = math.degrees(math.atan2(px - v['x'], pz - v['z']))
                v['yaw'] += nang(want - v['yaw']) * min(1.0, dt * 6)
                v['at'] += dt
                if v['anim'] == 'emote-yes' and v['at'] > 2 * self.vill_models[v['kind']].dur['emote-yes']:
                    v['anim'], v['at'] = 'idle', 0.0
                continue
            if v['state'] == 'greet':
                v['state'], v['timer'], v['anim'] = 'idle', 1.0, 'idle'
            v['at'] += dt
            if v['state'] == 'idle':
                v['timer'] -= dt
                if v['timer'] <= 0:
                    if v['rnd'].random() < 0.2:
                        v['state'], v['anim'], v['at'], v['timer'] = 'wave', 'emote-yes', 0.0, 1.4
                    else:
                        v['target'] = self.villager_spot(v['zone'], v['rnd'])
                        v['state'], v['anim'] = 'walk', 'walk'
            elif v['state'] == 'wave':
                v['timer'] -= dt
                if v['timer'] <= 0:
                    v['state'], v['anim'], v['timer'] = 'idle', 'idle', v['rnd'].uniform(1.5, 4.0)
            else:                                          # andando até o alvo
                tx, tz = v['target']
                dx, dz = tx - v['x'], tz - v['z']
                d = math.hypot(dx, dz)
                if d < 0.4:
                    v['state'], v['anim'], v['timer'] = 'idle', 'idle', v['rnd'].uniform(2.0, 5.0)
                    continue
                want = math.degrees(math.atan2(dx, dz))
                v['yaw'] += nang(want - v['yaw']) * min(1.0, dt * 4)
                sp = 1.25 * dt
                v['x'] += dx / d * sp
                v['z'] += dz / d * sp

    def draw_villagers(self, r, eye):
        for v in self.villagers:
            dist = math.hypot(v['x'] - eye[0], v['z'] - eye[2])
            if dist > 60 or not r.visible((v['x'], 0.8, v['z']), 1.2):
                continue
            m = self.vill_models[v['kind']]
            lv = 'hi' if dist < (20 if self.hq else 11) else 'lo'
            verts, faces, cols = m.pose(lv, v['anim'], v['at'])
            M = cg.T3(v['x'], 0, v['z']) @ cg.Ry(v['yaw']) @ cg.S3(v['s'], v['s'], v['s'])
            # de perto, z-buffer: óculos, cabelo e chapéu são peças sobrepostas à cabeça, e o pintor
            # (ordenação pelo centro de cada face) às vezes desenha a cabeça por cima delas
            zb = dist < ZBUF_DIST[self.hq]
            if zb:
                r.zbuffer_begin()
            r.mesh(verts, faces, M, (200, 200, 200), colors=cols, cull=True)
            if zb:
                r.zbuffer_end()

    def near_villager(self):
        best, who = 3.6, None
        for v in self.villagers:
            d = math.hypot(v['x'] - self.pos[0], v['z'] - self.pos[2])
            if d < best:
                best, who = d, v
        return who

    def talk_villager(self, v):
        line = VILLAGER_LINES[v['line'] % len(VILLAGER_LINES)]
        v['line'] += 1
        audio.sfx('ui_select')
        self.say([(v['name'], None, line)])

    # ================================================================ PASSEIO LIVRE
    def start_epilogue(self, back=False):
        """No lugar da cena final: Lineu fica livre para passear pelo mundo 3D restaurado."""
        self.state = 'epilogue'
        self.volumar_pos = np.array([4.0 * K, 0.0, -3.0 * K])
        self.game.mark_done(self.index)
        audio.music('ending')
        audio.ambience(['amb_village', 'amb_field'])
        self.toast('Planícia restaurada! Passeie à vontade.', C['gold'], 4)
        first = []
        if back:
            first = [('Volumar', 'wizard', 'Lineu! Você voltou! E olhe só para Planícia: as cores, a luz, as estradas, os '
                                           'reinos erguidos... está tudo de volta!'),
                     ('Sir Lineu', 'knight', 'O livro dizia que uma Arte pertence a quem a estuda. Os deuses continuam '
                                             'selados... mas as Artes voltaram ao mundo.'),
                     ('Volumar', 'wizard', 'Um Geômetra. Eu sempre soube que havia algo de especial naquele cavaleiro de '
                                           'pixels.')]
        self.say(first + [('Volumar', 'wizard', 'Vá, Lineu: este mundo agora é seu também. Passeie, converse com os planicianos, '
                                        'olhe tudo de todos os ângulos. Quando quiser encerrar a jornada, me procure aqui na praça.')])

    def near_volumar(self):
        return self.state == 'epilogue' and math.hypot(self.pos[0] - self.volumar_pos[0],
                                                       self.pos[2] - self.volumar_pos[2]) < 3.6

    def finish_journey(self):
        lines = [
            ('Volumar', 'wizard', 'Vorax achatava mundos porque acreditava que só ele merecia ter volume. Mas a geometria '
                                  'pertence a quem a estuda.'),
            ('Sir Lineu', 'knight', 'Pixels, cores, matrizes, coordenadas, curvas, projeções, superfícies, câmeras, '
                                    'modificadores, partículas, luz e sombra... Cada arte acrescentou algo ao meu mundo.'),
            ('Volumar', 'wizard', 'E esse é o segredo da Computação Gráfica: transformar modelos matemáticos em imagens. '
                                  'Você não apenas transcendeu, Sir Lineu - você aprendeu a CRIAR mundos.'),
            ('Sir Lineu', 'knight', 'Então que venha a quarta dimensão!'),
            ('Volumar', 'wizard', '...Essa fica para a próxima disciplina.'),
        ]
        self.say(lines, then=self.roll_credits)

    def roll_credits(self):
        """Fim da jornada: os créditos finais (scenes/creditos.py), no pergaminho da abertura."""
        self.end_t = self.t
        self.game.mark_done(self.index)
        self.game.mark_done(self.index + 1)
        self.completed = True
        from scenes import creditos
        self.game.goto(lambda g: creditos.Creditos(g))

    def show_end(self):
        self.end_t = self.t
        self.game.mark_done(self.index + 1)
        audio.sfx('gong')
        audio.sfx('jingle_win2')

    def complete(self):
        """F9 (atalho de apresentação) ou fim da jornada: mostra o FIM sobre o mundo 3D."""
        if self.end_t is None:
            self.game.mark_done(self.index)
            self.show_end()

    def update_epilogue(self, dt):
        # fogos de artifício sobre o castelo (rajadas de partículas)
        self.firework_t -= dt
        if self.firework_t <= 0:
            self.firework_t = random.uniform(0.7, 1.6)
            em = random.choice(self.fireworks)
            p = np.array([CASTLE[0] + random.uniform(-14, 14), random.uniform(24, 34), CASTLE[2] + random.uniform(-10, 10)])
            em.burst(70, p)
            if math.hypot(p[0] - self.pos[0], p[2] - self.pos[2]) < 90:
                audio.sfx('explosion', 0.18)
        for em in self.fireworks:
            em.update(dt)

    def handle(self, e):
        """ESC fecha o ritual aberto (em vez de voltar ao menu); E abre o ritual do altar próximo,
        conversa com um aldeão ou, no passeio, com Volumar."""
        if self.carga is not None:
            self.carga.handle(e)
            return
        if self.pause:
            super().handle(e)
            return
        if self.end_t is not None:
            if self.t - self.end_t > 2.0 and e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                self.completed = True
                self.game.goto_menu()
            return
        if not (self.dialog and self.dialog.active) and e.type == pygame.KEYDOWN:
            if e.key == pygame.K_e and self.seal_ready():
                self.start_seal()
                return
            if self.ritual and e.key == pygame.K_ESCAPE:
                self.close_ritual()
                return
            if e.key == pygame.K_e and self.ritual is None and self.state == 'limbo':
                k = self.limbo.near_altar(self.pos)
                if self.limbo.near_book(self.pos) and not self.limbo.book:
                    self.read_book()
                elif k is not None and not self.limbo.book:
                    self.try_weapon(k)
                elif self.near_altar():
                    self.open_ritual(self.near_altar())
                return
            if e.key == pygame.K_e and self.ritual is None:
                v = self.near_villager()
                dv = math.hypot(v['x'] - self.pos[0], v['z'] - self.pos[2]) if v else 1e9
                dw = math.hypot(self.volumar_pos[0] - self.pos[0], self.volumar_pos[2] - self.pos[2])
                if self.near_volumar() and dw <= dv:       # fala com quem estiver mais perto
                    self.finish_journey()
                    return
                if v is not None:
                    self.talk_villager(v)
                    return
        super().handle(e)

    def absorb(self, i):
        """Absorve o cristal i: os reinos tremem e tentam se erguer; o terceiro revela o último cristal."""
        self.got[i] = True
        self.pfx['magic'].burst(110, self.crystals[i])
        self.pulse = 2.0
        self.arena = np.array([self.crystals[i][0], 0.0, self.crystals[i][2]])
        audio.sfx('gem2')
        audio.sfx('powerup')
        audio.sfx('thud')
        n = sum(self.got)
        self.toast(f'Cristal Dimensional {n}/3 absorvido!', C['green'])
        if n == 1:
            self.say([('Sir Lineu', 'knight', 'O cristal se desfez na minha mão... e o chão TREMEU!'),
                      ('Volumar', 'wizard', 'Você absorveu um terço do feitiço! Viu as torres esmagadas? Elas tentaram se '
                                            'erguer. Faltam dois cristais.')])
        elif n == 2:
            self.say([('Volumar', 'wizard', 'Dois terços! O feitiço está por um fio... mas sinto algo estranho, Lineu. '
                                            'A magia não está só nas pedras.')])
        else:
            self.state = 'battle'
            self.spawn_dragon()
            self.volumar_join()
            audio.music('boss')
            audio.sfx('roar')
            audio.sfx('wings')
            self.say([('Sir Lineu', 'knight', 'O terceiro cristal! ...Mas os reinos continuam achatados. Por quê?!'),
                      ('Volumar', 'wizard', 'Porque existe um QUARTO cristal. Vorax não guardou o coração do feitiço numa '
                                            'pedra: ele o engoliu. O último cristal é o PRÓPRIO VORAX!'),
                      ('Vorax', 'dragon', 'Tolos! Enquanto eu viver, o mundo continuará PLANO. Esmaguei seu reino até '
                                          'virar pixels... e farei o mesmo com você!'),
                      ('Volumar', 'wizard', 'Mire com a câmera, Lineu! O centro da tela é a direção de projeção. '
                                            'O clique lança os raios (ESPAÇO pula). Desvie do fogo andando e, quando ele pousar, '
                                            'fique longe das garras e saia da frente do sopro!'),
                      ('Volumar', 'wizard', 'E desta vez você não luta sozinho: eu ataco com minhas magias e, se você se ferir, '
                                            'eu curo você!'),
                      ('Sir Lineu', 'knight', 'Por Planícia... e pela Terceira Dimensão!')])

    def flat_height(self):
        """(rise, shake): quanto os reinos achatados já se ergueram (0..1) e o tremor do cristal absorvido."""
        rise = 0.0
        if self.rise_t is not None:
            x = min(1.0, (self.t - self.rise_t) / 2.8)
            rise = x * x * (3 - 2 * x)
        shake = math.sin(math.pi * (1 - self.pulse / 2.0)) ** 2 if self.pulse > 0 else 0.0
        return rise, shake

    def update_people(self, dt):
        for p in self.people:
            if p['wait'] > 0:
                p['wait'] -= dt
                continue
            p['u'] += p['dir'] * p['speed'] * dt
            if p['u'] < 0.05 or p['u'] > 0.95:
                p['dir'] *= -1
                p['u'] = min(0.95, max(0.05, p['u']))
                p['wait'] = random.uniform(0.5, 2.0)
            elif random.random() < 0.003:
                p['wait'] = random.uniform(0.5, 1.5)

    @staticmethod
    def in_castle(x, z, margin=0.0):
        """Dentro da fortaleza (caixa da muralha, mais a margem)?"""
        x0, x1, z0, z1 = CASTLE_BOX
        return x0 - margin < x < x1 + margin and z0 - margin < z < z1 + margin

    @staticmethod
    def model_box(m, x, z, s, ry, shrink=0.88):
        """Caixa de colisão orientada a partir da caixa envolvente do modelo (escala s, giro ry em graus). Fica
        um pouco menor que o modelo (shrink): as pedras são arredondadas e a câmera não deve 'bater no ar'."""
        lo, hi = m.verts.min(axis=0), m.verts.max(axis=0)
        a = math.radians(ry)
        cx, cz = (lo[0] + hi[0]) / 2 * s, (lo[2] + hi[2]) / 2 * s        # centro da caixa no modelo, girado
        c, sn = math.cos(a), math.sin(a)
        return (x + c * cx + sn * cz, z - sn * cx + c * cz, c, sn,
                (hi[0] - lo[0]) / 2 * s * shrink, (hi[2] - lo[2]) / 2 * s * shrink)

    @staticmethod
    def in_box(p, b, pad=0.35):
        """Ponto dentro da caixa orientada? Leva p ao referencial da caixa: Ry(-ry)·(p - centro)."""
        x, z, c, sn, hx, hz = b
        dx, dz = p[0] - x, p[2] - z
        return abs(c * dx - sn * dz) < hx + pad and abs(sn * dx + c * dz) < hz + pad

    def collide(self, p, swim=False):
        """swim=True para o jogador: ele entra nos lagos e esbarra nas pedras, montanhas e construções erguidas.
        Volumar e os demais continuam contornando a água (e não ficam presos atrás de pedras)."""
        if swim and self.castelo_aberto():        # castelo aberto: o jogador entra pelo portão, até o pátio
            if any(self.in_box(p, b) for b in self.castle_boxes) or any(self.in_box(p, b) for b in self.criador_boxes):
                return True
        elif self.in_castle(p[0], p[2], 0.4):
            return True
        for x, z, r in self.colliders:
            if math.hypot(p[0] - x, p[2] - z) < r:
                return True
        if swim:
            if any(self.in_box(p, b) for b in self.boxes):
                return True
            if self.flat_height()[0] > 0.5 and any(self.in_box(p, f['box']) for f in self.flat if not f.get('hide')):
                return True
            return False
        return any(((p[0] - cx) / ax) ** 2 + ((p[2] - cz) / az) ** 2 < 1 for cx, cz, ax, az in LAKES)

    # ================================================================ VORAX (IA)
    # Vorax é uma MÁQUINA DE ESTADOS. Cada estado (d['m']) cuida do movimento e dos golpes por d['mt'] segundos:
    #   no ar:    'orbit' (circula cuspindo fogo), 'volley' (paira e cospe leques de bolas de fogo),
    #             'strafe' (voo rasante soprando fogo no chão), 'rain' (chuva de meteoros, só furioso),
    #             'land' (desce perto do jogador)
    #   em terra: 'roar', 'stalk' (anda/corre até o jogador), 'claw' (garras), 'breath' (sopro de fogo),
    #             'tail' (chicotada de cauda) e 'takeoff' (volta a voar)
    # As animações em terra (Idle, Walk, Run) vêm do glTF; garra, sopro, rugido e cauda são sintetizadas
    # sobre elas em tools/bake_gltf.py, somando rotações aos ossos.
    def spawn_dragon(self):
        self.dragon = {'p': self.arena + np.array([0, 12, -20.0]), 'hp': 14, 'max': 14, 'flash': 0, 'yaw': 0.0,
                       'bank': 0.0, 'anim': 'Flying', 'at': 0.0, 'speed': 1.0, 'base': 'Flying',
                       'vel': np.zeros(3), 'a': 0.0, 'fire_t': 3.0, 'air_n': 0}
        self.burns, self.warns, self.enraged = [], [], False
        self.set_mode('orbit')

    def play(self, anim, speed=1.0):
        """Troca a animação de Vorax. As de golpe tocam uma vez e voltam à base (voo, parado, andando...);
        as de morte ficam no último quadro."""
        d = self.dragon
        if d['anim'] in ('Death', 'DeathGround'):
            return
        d['anim'], d['at'], d['speed'] = anim, 0.0, speed

    def set_base(self, anim, speed=1.0):
        """Animação contínua de fundo (Flying, Idle, Walk, Run). Se nada estiver tocando por cima, troca já."""
        d = self.dragon
        d['base'], d['base_speed'] = anim, speed
        if d['anim'] in DRAGON_LOOPS:
            if d['anim'] != anim:
                d['anim'], d['at'] = anim, 0.0
            d['speed'] = speed

    def grounded(self):
        return self.dragon is not None and self.dragon['anim'] in DRAGON_GROUND

    def set_mode(self, m, **kw):
        d = self.dragon
        d['m'], d['mt'], d['done'] = m, 0.0, set()
        d.update(kw)
        k = 0.75 if self.enraged else 1.0
        if m == 'orbit':
            c = self.orbit_center()
            d['a'] = math.atan2(d['p'][0] - c[0], -(d['p'][2] - c[2]) / 0.8)
            d['dur'] = random.uniform(3.5, 5.5) * k
            self.set_base('Flying')
        elif m == 'strafe':
            u = self.pos - d['p']
            u[1] = 0
            u = cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, 1.0])
            a = math.radians(random.uniform(-20, 20))
            u = np.array([u[0] * math.cos(a) + u[2] * math.sin(a), 0, -u[0] * math.sin(a) + u[2] * math.cos(a)])
            c = np.array([self.pos[0], 0, self.pos[2]])
            d['u'], d['s0'], d['s'], d['phase'] = u, c - u * 34, 0.0, 'go'
            d['burn_s'] = 0.0
        elif m == 'land':
            u = d['p'] - self.pos
            u[1] = 0
            u = cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, 1.0])
            L = self.pos + u * 16
            L[0] = max(WORLD[0] + 12, min(WORLD[1] - 12, L[0]))
            L[2] = max(WORLD[2] + 12, min(WORLD[3] - 12, L[2]))
            d['L'], d['phase'] = np.array([L[0], 0, L[2]]), 'go'
        elif m == 'roar':
            self.play('Roar', 1.0)
            audio.sfx('vx_roar_big', 1.0)
        elif m == 'claw':
            self.play('Claw', 1.15 if self.enraged else 1.0)
            audio.sfx('vx_attack', 1.0)
        elif m == 'tail':
            self.play('Tail', 1.0)
            audio.sfx('vx_growl', 0.9)
        elif m == 'breath':
            self.play('Breath', 1.0)
            audio.sfx('vx_inhale', 1.0)
            audio.sfx('growl', 0.6)
            d['burn_t'] = 0.0
        elif m == 'takeoff':
            self.set_base('Flying', 1.6)
            self.play('Flying', 1.6)
            audio.sfx('wings', 1.0)
            audio.sfx('vx_roar', 0.8)
            self.pfx['dust'].burst(90, d['p'] - np.array([0, self.vorax_lift - 0.3, 0]))
            d['p'][1] += DRAGON_SCALE * self.vorax_cy['air'] - self.vorax_lift - 1.0     # centro da pose de voo
        elif m == 'volley':
            d['shots'] = [1.0, 1.9, 2.8] + ([3.7, 4.6] if self.enraged else [])
        elif m == 'rain':
            d['drops'] = [1.0 + 0.32 * i for i in range(10 if self.enraged else 7)]

    def orbit_center(self):
        """Circula entre o altar e o jogador: se o jogador fugir, o círculo vai atrás."""
        return (self.arena + np.array([self.pos[0], 0, self.pos[2]])) / 2

    def enrage(self):
        """Metade da vida: Vorax fica FURIOSO - ataques mais rápidos, combos de garra e a chuva de meteoros."""
        self.enraged = True
        if self.vol_mode == 'ally':               # Vorax descarrega a fúria em Volumar (cutscene)
            self.start_cut()
            return
        self.toast('Vorax está FURIOSO!', C['red'], 3)
        audio.sfx('vx_roar_big', 1.0)
        if self.dragon['m'] == 'stalk':
            self.set_mode('roar')

    def dragon_hit(self, p):
        """O raio acertou? No ar, uma esfera em volta do corpo; em terra, uma cápsula do quadril até o focinho
        (o corpo em pé é comprido): distância do ponto ao segmento."""
        d = self.dragon
        if not self.grounded():
            return np.linalg.norm(p - d['p']) < 4.6
        f = self.dragon_fwd()
        a, b = d['p'] - f * 4.5, d['p'] + f * (self.vorax_reach - 0.5)
        return seg_dist(p, a, b) < 3.2

    def dragon_fwd(self):
        y = math.radians(self.dragon['yaw'])
        return np.array([math.sin(y), 0.0, math.cos(y)])

    def to_player(self):
        """(distância horizontal, ângulo entre a frente de Vorax e o jogador em graus, yaw até o jogador)."""
        d = self.dragon
        v = self.pos - d['p']
        dist = math.hypot(v[0], v[2])
        yaw = math.degrees(math.atan2(v[0], v[2]))
        return dist, nang(yaw - d['yaw']), yaw

    def away_from_player(self):
        u = self.dragon['p'] - self.pos
        u[1] = 0
        return cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, 1.0])

    def turn_to(self, yaw, rate, dt):
        d = self.dragon
        turn = max(-rate * dt, min(rate * dt, nang(yaw - d['yaw'])))
        d['yaw'] += turn
        return turn

    def fly_to(self, target, vmax, dt, accel=2.2, face=None):
        """Voo com inércia: a velocidade desejada aponta para o alvo (limitada a vmax) e a velocidade real
        se aproxima dela; o corpo vira para onde voa (ou para `face`) e inclina (rola) nas curvas."""
        d = self.dragon
        delta = target - d['p']
        dist = float(np.linalg.norm(delta))
        want = delta / max(dist, 1e-6) * min(vmax, dist * 1.6)
        d['vel'] = d['vel'] + (want - d['vel']) * min(1.0, dt * accel)
        d['p'] = d['p'] + d['vel'] * dt
        if face is None and np.linalg.norm(d['vel'][[0, 2]]) > 1.0:
            face = math.degrees(math.atan2(d['vel'][0], d['vel'][2]))
        if face is not None:
            turn = self.turn_to(face, 160, dt)
            d['bank'] = max(-35, min(35, d['bank'] * 0.9 + turn / max(dt, 1e-3) * 0.015))
        else:
            d['bank'] *= 0.9
        return dist

    def walk(self, speed, dt):
        """Anda para a frente em terra (o corpo acompanha a altura do chão em stick_ground)."""
        d = self.dragon
        p = d['p'] + self.dragon_fwd() * speed * dt
        p[0] = max(WORLD[0] + 8, min(WORLD[1] - 8, p[0]))
        p[2] = max(WORLD[2] + 8, min(WORLD[3] - 8, p[2]))
        d['vel'] = (p - d['p']) / max(dt, 1e-6)
        d['p'] = p

    def stick_ground(self, dt):
        d = self.dragon
        gy = self.ground_y(d['p'][0], d['p'][2]) + self.vorax_lift
        d['p'][1] += (gy - d['p'][1]) * min(1.0, dt * 10)
        d['bank'] *= 0.8

    def spit(self, n=1, spread=14.0, speed=15.0):
        """Bolas de fogo da boca para o jogador; n > 1 abre um leque (giro do vetor em torno de y)."""
        d = self.dragon
        mouth = self.snout_world(d)
        v = cg.normalize(self.pos + np.array([0, -0.4, 0]) - mouth) * speed
        for i in range(n):
            a = math.radians((i - (n - 1) / 2) * spread)
            c, s = math.cos(a), math.sin(a)
            self.fires.append({'p': mouth.copy(), 'v': np.array([v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c]),
                               't': 5})
        audio.sfx('fireball', self.near_k())

    def near_k(self):
        dist = float(np.linalg.norm(self.dragon['p'] - self.pos))
        return max(0.2, min(1.0, 1.2 - dist / 45))

    def once(self, key, cond):
        """Verdadeiro uma única vez por estado, quando cond vira verdade (marcos de tempo dos golpes)."""
        d = self.dragon
        if cond and key not in d['done']:
            d['done'].add(key)
            return True
        return False

    def breathe(self, a, b, dt, rate=750):
        """Jato de fogo de a (boca) até b: partículas rápidas na direção a->b. Queima quem estiver perto do
        segmento (distância ponto-segmento)."""
        n = rate * dt
        n = int(n) + (random.random() < n - int(n))
        dvec = b - a
        dist = float(np.linalg.norm(dvec))
        self.pfx['breath'].burst(n, a, direction=dvec, speed=(dist * 1.6, dist * 2.1))
        if seg_dist(self.pos - np.array([0, EYE_H * 0.5, 0]), a, b) < 2.2:
            return self.hurt_player()
        return False

    def hurt_player(self, src=None, knock=0.0):
        """Tira um coração (se não estiver invencível) e, com src, empurra o jogador para longe de src.
        Devolve True se o jogador foi achatado (a batalha recomeça)."""
        if self.iframes > 0 or self.state != 'battle':
            return False
        self.hearts -= 1
        self.hurt = 0.5
        self.iframes = 1.4
        audio.sfx('hurt')
        if src is not None and knock:
            v = self.pos - src
            v[1] = 0
            n = float(np.linalg.norm(v))
            v = v / n if n > 1e-3 else -self.forward() * np.array([1, 0, 1])
            self.knock = v * knock / 0.25
            self.knock_t = 0.25
        if self.hearts > 0:
            return False
        self.toast('Você foi achatado! A batalha recomeça.', C['red'], 3)
        self.hearts = 3
        self.iframes = 2.0
        self.knock_t = 0.0
        self.pos = self.arena + np.array([0.0, EYE_H, 0.0])
        self.yaw, self.pitch = 0.0, 8.0
        self.fires = []
        audio.get().loop('amb_fire', False)
        self.spawn_dragon()
        if not self.volumar_dead:
            self.volumar_join()
        return True

    def update_dragon(self, dt, paused):
        d = self.dragon
        # relógio da animação: as de golpe voltam à base quando terminam. Nos diálogos a animação continua em
        # velocidade normal (o modelo parado no meio de um gesto dava a impressão de jogo travado)
        self.dragon_anim_tick(dt)
        if self.state == 'won':
            return
        d['flash'] = max(0, d['flash'] - dt)
        if paused:                               # diálogo aberto: só continua circulando, devagar
            audio.get().loop('amb_fire', False)
            if d['anim'] in ('Walk', 'Run'):     # parado no lugar: respira (Idle) em vez de andar sem sair do lugar
                d['anim'], d['at'] = 'Idle', 0.0
            if d['m'] == 'orbit':
                dt *= 0.3
                d['a'] += dt * 0.35
                c = self.orbit_center()
                self.fly_to(c + np.array([22 * math.sin(d['a']), 12, -22 * math.cos(d['a']) * 0.8]), 16, dt)
            return
        if d.get('stun', 0) > 0:                  # Prisão de Runas de Volumar: parado, só se debate
            d['stun'] -= dt
            d['vel'] = np.zeros(3)
            d['spit'] = 0
            if self.grounded():
                self.stick_ground(dt)
            audio.get().loop('amb_fire', False)
            if random.random() < 0.05:
                d['flash'] = 0.1
            return
        d['mt'] += dt
        m, t = d['m'], d['mt']
        k = 0.75 if self.enraged else 1.0
        near = self.near_k()
        fire_on = False
        # sons de fundo: bater de asas (no ar) e rugidos
        if not self.grounded():
            d['wing_t'] = d.get('wing_t', 1.0) - dt
            if d['wing_t'] <= 0:
                audio.sfx(random.choice(('wings', 'wings2')), near)
                d['wing_t'] = random.uniform(1.6, 2.4)
        d['roar_t'] = d.get('roar_t', 6.0) - dt
        if d['roar_t'] <= 0:                     # vozes de fundo: rugidos e rosnados variados
            audio.sfx(random.choice(('roar', 'vx_roar', 'vx_growl', 'vx_growl', 'growl')), near)
            d['roar_t'] = random.uniform(4, 8)

        # ---------------------------------------------------------------- no ar
        if m == 'orbit':
            d['a'] += dt * 0.35
            c = self.orbit_center()
            self.fly_to(c + np.array([22 * math.sin(d['a']), 12 + 2.5 * math.sin(d['a'] * 3),
                                      -22 * math.cos(d['a']) * 0.8]), 16, dt)
            d['fire_t'] -= dt
            if d['fire_t'] <= 0:
                d['fire_t'] = max(1.2, 2.6 - 0.12 * (d['max'] - d['hp']))
                self.play('Attack', 1.5)
                d['spit'] = 0.55 * self.vorax.dur['Attack'] / 1.5      # cospe no meio do bote, com a boca aberta
                d['spit_n'] = 1
                if random.random() < 0.5:
                    audio.sfx(random.choice(('growl', 'vx_growl')), near)
            if t > d['dur'] and d['anim'] != 'Attack':
                d['air_n'] += 1
                if d['air_n'] > random.choice((2, 3)):         # depois de uns ataques aéreos, desce para lutar
                    d['air_n'] = 0
                    self.set_mode('land')
                else:
                    opts = ['volley', 'strafe'] + (['rain'] if self.enraged else [])
                    opts = [o for o in opts if o != d.get('last_air')] or opts
                    d['last_air'] = random.choice(opts)
                    self.set_mode(d['last_air'])
        elif m == 'volley':
            dist, ang, yaw = self.to_player()
            self.fly_to(self.pos + self.away_from_player() * 20 + np.array([0, 10, 0]), 14, dt, face=yaw)
            for i, st in enumerate(d['shots']):
                if self.once(i, t >= st):
                    self.play('Attack', 1.7)
                    d['spit'] = 0.55 * self.vorax.dur['Attack'] / 1.7
                    d['spit_n'] = 5 if self.enraged else 3
                    audio.sfx('vx_attack', near)
            if t > d['shots'][-1] + 1.2:
                self.set_mode('orbit')
        elif m == 'strafe':
            u = d['u']
            yaw = math.degrees(math.atan2(u[0], u[2]))
            if d['phase'] == 'go':                   # vai até o começo da reta, do outro lado do jogador
                start = d['s0'] + np.array([0, 10, 0])
                close = np.linalg.norm(start - d['p']) < 12
                if self.fly_to(start, 26, dt, face=yaw if close else None) < 4 or t > 4.0:
                    d['phase'], d['mt'] = 'run', 0.0
                    self.play('FlyBreath', self.vorax.dur['FlyBreath'] / 3.2)
                    audio.sfx('vx_roar_big', near)
            else:                                    # passa por cima do jogador soprando fogo no chão
                d['s'] += 21 * dt
                s = d['s']
                gp = d['s0'] + u * s
                target = np.array([gp[0], self.ground_y(gp[0], gp[2]) + 10 - 4 * math.sin(math.pi * min(1, s / 68)),
                                   gp[2]])
                d['vel'] = (target - d['p']) / max(dt, 1e-6)
                d['p'] = target
                self.turn_to(yaw, 200, dt)
                d['bank'] *= 0.9
                if 10 < s < 58 and d['anim'] == 'FlyBreath':
                    fire_on = True
                    mouth = self.snout_world(d)
                    hit = d['p'] + u * 7
                    hit[1] = self.ground_y(hit[0], hit[2]) + 0.3
                    if s - d['burn_s'] > 5.0:          # focos com vãos entre eles: dá para cruzar a linha
                        d['burn_s'] = s
                        self.burns.append({'p': hit - np.array([0, 0.3, 0]), 't': 2.6, 'max': 2.6, 'r': 1.7})
                    if self.breathe(mouth, hit, dt):
                        return
                if s >= 68:
                    self.set_mode('orbit')
        elif m == 'rain':
            dist, ang, yaw = self.to_player()
            self.fly_to(self.pos + self.away_from_player() * 14 + np.array([0, 17, 0]), 16, dt, face=yaw)
            if self.once('roar', t > 0.6):
                self.play('Attack', 1.0)
                audio.sfx('vx_roar_big', 1.0)
            for i, st in enumerate(d['drops']):
                if self.once(i, t >= st):
                    tp = self.pos.copy()
                    if i > 0:                        # o primeiro cai em cima do jogador; os outros, em volta
                        tp += np.array([random.uniform(-8, 8), 0, random.uniform(-8, 8)])
                    gy = self.ground_y(tp[0], tp[2])
                    self.warns.append({'p': np.array([tp[0], gy, tp[2]]), 't': 1.3, 'max': 1.3})
                    audio.sfx('whoosh', 0.35)
                    self.fires.append({'p': np.array([tp[0], gy + 35.1, tp[2]]), 'v': np.array([0, -27.0, 0]),
                                       't': 3, 'splash': 2.8})
            if t > d['drops'][-1] + 1.6:
                self.set_mode('orbit')
        elif m == 'land':
            dist, ang, yaw = self.to_player()
            L = d['L']
            gy = self.ground_y(L[0], L[2])
            if d['phase'] == 'go':
                if self.fly_to(np.array([L[0], gy + 11, L[2]]), 22, dt) < 3 or t > 4.5:
                    d['phase'], d['mt'] = 'down', 0.0
                    self.set_base('Flying', 1.5)
                    audio.sfx('wings', 1.0)
            else:                                    # desce batendo as asas, de frente para o jogador
                self.turn_to(yaw, 120, dt)
                d['vel'] = np.array([0, -8.0, 0])
                d['p'][0] += (L[0] - d['p'][0]) * min(1, dt * 3)
                d['p'][2] += (L[2] - d['p'][2]) * min(1, dt * 3)
                d['p'][1] -= 8.0 * dt
                d['bank'] *= 0.9
                if d['p'][1] <= gy + DRAGON_SCALE * self.vorax_cy['air'] - 0.3:      # a asa toca o chão: pousa
                    self.set_base('Idle')
                    self.play('Idle')
                    d['p'][1] = gy + self.vorax_lift + 1.0
                    feet = np.array([d['p'][0], gy + 0.3, d['p'][2]])
                    self.pfx['dust'].burst(160, feet)
                    audio.sfx('thud', 1.0)
                    audio.sfx('vx_stomp', 1.0)
                    audio.sfx('vx_boom', 0.6)
                    audio.sfx('stones', 0.6)
                    d['ground_t'], d['ground_n'], d['acd'] = 0.0, 0, 1.0
                    self.set_mode('roar')
                    # onda de choque do pouso: quem estiver muito perto leva dano e é empurrado
                    if math.hypot(self.pos[0] - feet[0], self.pos[2] - feet[2]) < 8.5 and self.hurt_player(feet, 7.0):
                        return
        # ------------------------------------------------------------- em terra
        elif m == 'roar':
            self.stick_ground(dt)
            dist, ang, yaw = self.to_player()
            self.turn_to(yaw, 60, dt)
            if t > self.vorax.dur['Roar']:
                self.set_mode('stalk')
        elif m == 'stalk':
            self.stick_ground(dt)
            d['ground_t'] += dt
            d['acd'] -= dt
            dist, ang, yaw = self.to_player()
            if d['ground_t'] > 15 * k or d['ground_n'] >= (5 if self.enraged else 4):
                self.set_mode('takeoff')
            elif d['acd'] <= 0 and dist < 10.5 and abs(ang) < 45:
                self.set_mode('claw')
            elif d['acd'] <= 0 and dist < 11.5 and abs(ang) > 105:
                self.set_mode('tail')
            elif d['acd'] <= 0 and t > d.get('breath_ok', 0) and 12 < dist < 26 and abs(ang) < 25                     and random.random() < 1.5 * dt:
                self.set_mode('breath')
            else:
                self.turn_to(yaw, 110 if self.enraged else 90, dt)
                if dist > 8.5 and abs(ang) < 70:
                    run = dist > 13                  # corre atrás de quem foge (mais rápido que andar)
                    ref = 12.0 if run else 5.5
                    sp = ref * (1.15 if self.enraged else 1.0)
                    self.walk(sp, dt)
                    self.set_base('Run' if run else 'Walk', sp / ref)
                    d['step_t'] = d.get('step_t', 0.0) - dt
                    if d['step_t'] <= 0:
                        audio.sfx('vx_stomp', 0.4 * near)
                        d['step_t'] = 0.3 if run else 0.55
                else:
                    d['vel'] = np.zeros(3)
                    self.set_base('Idle')
        elif m in ('claw', 'tail', 'breath'):
            self.stick_ground(dt)
            dist, ang, yaw = self.to_player()
            anim = {'claw': 'Claw', 'tail': 'Tail', 'breath': 'Breath'}[m]
            u = t * (1.15 if m == 'claw' and self.enraged else 1.0) / self.vorax.dur[anim]   # fração do golpe
            if m == 'claw':
                self.turn_to(yaw, 70 if u < 0.4 else 0, dt)
                if 0.3 < u < 0.6 and dist > 6:                        # avança no bote
                    self.walk(7.0, dt)
                if self.once('swish', u > 0.48):
                    audio.sfx('whoosh', 1.0)
                    audio.sfx('vx_slash', 0.9)
                if self.once('hit', u > 0.58):
                    rel = self.pos - d['p']
                    f = self.dragon_fwd()
                    along = rel[0] * f[0] + rel[2] * f[2]
                    lat = abs(rel[0] * f[2] - rel[2] * f[0])
                    if 0 < along < self.vorax_reach + 4.5 and lat < 5.0:
                        audio.sfx('vx_hit', 1.0)
                        audio.sfx('crunch', 0.7)
                        if self.hurt_player(d['p'], 6.0):
                            return
            elif m == 'tail':
                if self.once('swish', u > 0.38):
                    audio.sfx('whoosh', 1.0)
                if self.once('hit', u > 0.5) and dist < 12.5 and abs(ang) > 75:
                    audio.sfx('vx_hit', 1.0)
                    audio.sfx('thud', 0.6)
                    if self.hurt_player(d['p'], 7.0):
                        return
            else:   # sopro: puxa o ar e solta um jato que varre devagar atrás do jogador
                self.turn_to(yaw, 70 if u < 0.3 else (42 if self.enraged else 32), dt)
                if self.once('fire', u > 0.3):
                    audio.sfx('fireball', 1.0)
                    audio.sfx('vx_roar', 0.9)
                if 0.3 < u < 0.9 and d['anim'] == 'Breath':
                    fire_on = True
                    mouth = self.snout_world(d)
                    hit = mouth + self.dragon_fwd() * 19
                    hit[1] = self.ground_y(hit[0], hit[2]) + 0.3
                    d['burn_t'] -= dt
                    if d['burn_t'] <= 0:
                        d['burn_t'] = 0.45
                        mid = mouth + (hit - mouth) * random.uniform(0.6, 1.0)
                        self.burns.append({'p': np.array([mid[0], self.ground_y(mid[0], mid[2]), mid[2]]),
                                           't': 2.6, 'max': 2.6, 'r': 1.7})
                    if self.breathe(mouth, hit, dt):
                        return
            if u >= 1.0:
                d['ground_n'] += 1
                d['acd'] = random.uniform(0.5, 1.1) * k
                if m == 'claw' and self.enraged and not d.get('combo') and dist < 11:   # furioso: segundo golpe
                    self.set_mode('claw', combo=True)
                else:
                    d['combo'] = False
                    self.set_mode('stalk', breath_ok=random.uniform(2.5, 4.0) if m == 'breath' else 0)
        elif m == 'takeoff':
            gy = self.ground_y(d['p'][0], d['p'][2])
            d['vel'] = np.array([0, 3.0 + 6.0 * min(1.0, t), 0])
            d['p'] = d['p'] + d['vel'] * dt
            if d['p'][1] >= gy + 12:
                self.set_mode('orbit')
        # cuspida agendada (no meio do bote do Attack, com a boca aberta)
        if d.get('spit', 0) > 0:
            d['spit'] -= dt
            if d['spit'] <= 0 and d['anim'] == 'Attack':
                self.spit(d.get('spit_n', 1))
        # alertas da chuva de meteoros
        for w in self.warns:
            w['t'] -= dt
        self.warns = [w for w in self.warns if w['t'] > 0]
        audio.get().loop('amb_fire', fire_on, 0.9)

    # ================================================================ VOLUMAR (aliado animado)
    # Volumar é o Wizard do pacote RPG Characters (Quaternius) com esqueleto e animações (Idle, Walk, Run,
    # Spell1, Spell2, Death...), convertido por tools/bake_gltf.py como Vorax. Na batalha ele acompanha o
    # jogador, lança magias em Vorax e cura o jogador; na fúria de Vorax ele é morto (cutscene) e, depois do
    # selamento, volta como espírito.
    def side_vec(self):
        y = math.radians(self.yaw)
        return np.array([-math.cos(y), 0.0, math.sin(y)])         # direita da câmera

    def fwd_flat(self):
        y = math.radians(self.yaw)
        return np.array([math.sin(y), 0.0, math.cos(y)])

    def volumar_join(self):
        """Volumar se teletransporta para o lado do jogador e entra na luta."""
        self.vol_mode = 'ally'
        self.volumar_pos = self.pos + self.side_vec() * 5.0
        self.volumar_pos[1] = 0.0
        self.wz.update({'anim': 'Idle', 'at': 0.0, 'speed': 1.0, 'base': 'Idle', 'cast_t': 3.0, 'heal_cd': 6.0,
                        'orb': 0.0, 'heal_at': 0.0})
        self.vbolts = []
        self.pfx['magic'].burst(160, self.volumar_pos + np.array([0, 1.2, 0]))
        audio.sfx('portal_whoosh')

    def wz_play(self, anim, speed=1.0):
        w = self.wz
        if w['anim'] == 'Death':
            return
        w['anim'], w['at'], w['speed'] = anim, 0.0, speed
        if anim == 'Death':
            w['base'] = 'Death'

    def wz_base(self, anim):
        w = self.wz
        w['base'] = anim
        if w['anim'] in ('Idle', 'Walk', 'Run') and w['anim'] != anim:
            w['anim'], w['at'], w['speed'] = anim, 0.0, 1.0

    def wz_face(self, target, dt, rate=360):
        v = target - self.volumar_pos
        if math.hypot(v[0], v[2]) > 1e-3:
            yaw = math.degrees(math.atan2(v[0], v[2]))
            w = self.wz
            w['yaw'] += max(-rate * dt, min(rate * dt, nang(yaw - w['yaw'])))

    def staff_tip(self):
        y = math.radians(self.wz['yaw'])
        return self.volumar_pos + np.array([math.sin(y) * 0.7, self.ground_y(*self.volumar_pos[[0, 2]]) + 1.9,
                                            math.cos(y) * 0.7])

    def update_volumar(self, dt, paused):
        w = self.wz
        w['at'] += dt * w['speed']                # nos diálogos também: Volumar respira, gesticula, não congela
        if w['anim'] not in ('Idle', 'Walk', 'Run', 'Death') and w['at'] >= self.wiz_anim.dur[w['anim']]:
            w['anim'], w['at'], w['speed'] = w['base'], 0.0, 1.0
        if paused:
            if w['anim'] in ('Walk', 'Run'):      # parado durante a fala: Idle (não anda sem sair do lugar)
                w['anim'], w['at'], w['speed'] = 'Idle', 0.0, 1.0
            return
        m = self.vol_mode
        if m == 'ally' and self.dragon is not None and self.state == 'battle' and self.cut is None:
            d = self.dragon
            target = self.pos + self.side_vec() * 5.0 - self.fwd_flat() * 1.5
            delta = target - self.volumar_pos
            delta[1] = 0
            dist = float(np.linalg.norm(delta))
            busy = w['anim'] in ('Spell1', 'Spell2', 'Staff_Attack')
            if dist > 1.2 and not busy:
                sp = 10.0 if dist > 5 else 4.5
                new = self.volumar_pos + delta / dist * min(sp * dt, dist)
                new[0] = max(WORLD[0], min(WORLD[1], new[0]))
                new[2] = max(WORLD[2], min(WORLD[3], new[2]))
                if not self.collide(new):
                    self.volumar_pos = new
                self.wz_base('Run' if sp > 5 else 'Walk')
                self.wz_face(target, dt)
            else:
                self.wz_base('Idle')
                self.wz_face(d['p'], dt)
            w['cast_t'] -= dt
            w['heal_cd'] -= dt
            if not busy and self.hearts < 3 and w['heal_cd'] <= 0:       # cura: ergue o cajado
                self.wz_play('Spell1')
                w['heal_at'], w['heal_cd'] = 0.6, 16.0
            elif not busy and w['cast_t'] <= 0:                           # ataque: uma das seis magias
                self.cast_spell()
                w['cast_t'] = random.uniform(3.0, 4.5)
            if w.get('heal_at', 0) > 0:
                w['heal_at'] -= dt
                if w['heal_at'] <= 0 and self.hearts < 3:
                    self.hearts += 1
                    self.pfx['magic'].burst(90, self.pos - np.array([0, 0.6, 0]))
                    audio.sfx('sp_heal', 1.0)
                    audio.sfx('powerup', 0.4)
                    self.toast('Volumar curou você! +1 coração', C['green'], 2.5)
        elif m == 'spirit':
            if self.state == 'restore' and self.ritual is None:               # o espírito acompanha o jogador
                target = self.pos + self.side_vec() * 3.5 + self.fwd_flat() * 2.0
                delta = target - self.volumar_pos
                delta[1] = 0
                if np.linalg.norm(delta) > 5.0:
                    self.volumar_pos = self.volumar_pos + delta * min(1.0, dt * 1.5)
            self.wz_face(self.pos, dt, 180)
            if random.random() < 0.3:
                self.pfx['magic'].burst(1, self.volumar_pos + np.array([random.uniform(-0.5, 0.5), 1.0,
                                                                        random.uniform(-0.5, 0.5)]), speed=(0.3, 1.0))
        elif m == 'idle':
            self.wz_face(self.pos, dt, 180)
        # magias e seus projéteis
        self.update_spells(dt)
        d = self.dragon
        for vb in self.vbolts:
            if vb.get('home') and d is not None:      # míssil: a velocidade gira aos poucos para o alvo
                want = cg.normalize(d['p'] - vb['p']) * 30.0
                vb['v'] = vb['v'] + (want - vb['v']) * min(1.0, dt * 3.5)
            vb['p'] = vb['p'] + vb['v'] * dt
            vb['t'] -= dt
            self.pfx['arc_violet'].burst(1, vb['p'], speed=(0.2, 0.8))
            if d is not None and self.state == 'battle' and self.dragon_hit(vb['p']):
                vb['t'] = 0
                self.pfx['arc_violet'].burst(30, vb['p'])
                audio.sfx('sp_hit', 0.4)
                if 'sp' in vb:
                    self.spell_hit(vb['sp'], vb['p'])
        self.vbolts = [vb for vb in self.vbolts if vb['t'] > 0 and vb['p'][1] > 0]

    # ---------------------------------------------------------------- magias de Volumar
    # Seis magias, cada uma com um círculo mágico (decal) e um efeito de partículas próprio:
    #   'orb'     Esfera Arcana     - uma esfera mirando à frente do alvo (Spell2)
    #   'homing'  Mísseis Arcanos   - quatro esferas que sobem e fazem curva até Vorax (Staff_Attack)
    #   'pillar'  Pilar de Luz      - círculo dourado sob Vorax; um feixe vertical sobe dele (Spell1)
    #   'cannon'  Canhão Arcano     - círculo azul aos pés de Volumar; um raio contínuo do cajado (Spell1)
    #   'rain'    Chuva de Estrelas - círculo roxo no céu, acima de Vorax, despejando estrelas (Spell1)
    #   'prison'  Prisão de Runas   - círculo laranja e correntes de luz: Vorax fica PRESO por 2 s (Spell2)
    # Cada magia tira no máximo 1 de vida (o primeiro acerto); a prisão não fere, só imobiliza.
    SPELLS = {'orb': ('Spell2', 1.0), 'homing': ('Staff_Attack', 0.8), 'pillar': ('Spell1', 1.0),
              'cannon': ('Spell1', 0.8), 'rain': ('Spell1', 1.0), 'prison': ('Spell2', 0.9)}
    SPELL_NAMES = {'orb': 'Esfera Arcana', 'homing': 'Mísseis Arcanos', 'pillar': 'Pilar de Luz',
                   'cannon': 'Canhão Arcano', 'rain': 'Chuva de Estrelas', 'prison': 'Prisão de Runas'}

    def cast_spell(self, kind=None, visual=False):
        """Volumar começa uma magia (kind=None sorteia uma diferente da anterior). visual=True: só o efeito
        (na cutscene), sem dano."""
        if kind is None:
            opts = [k for k in self.SPELLS if k != self.wz.get('last_spell')]
            kind = random.choice(opts)
        self.wz['last_spell'] = kind
        anim, sp = self.SPELLS[kind]
        self.wz_play(anim, sp * (1.6 if visual else 1.0))
        d = self.dragon
        tgt = d['p'].copy() if d is not None else self.volumar_pos + np.array([0, 3.0, 8.0])
        gy = self.ground_y(tgt[0], tgt[2])
        self.vspells.append({'k': kind, 't': 0.0, 'dealt': False, 'visual': visual, 'done': set(),
                             'c': np.array([tgt[0], gy, tgt[2]]), 'sky': tgt + np.array([0, 11.0, 0]), 'tgt': tgt})
        audio.sfx('sp_cast', 0.55 if visual else 0.8)
        if kind in ('pillar', 'rain', 'prison', 'cannon'):
            audio.sfx('sp_charge', 0.45 if visual else 0.7)
        if not visual and kind != 'orb':
            self.toast(f'Volumar: {self.SPELL_NAMES[kind]}!', (200, 150, 255), 1.6)

    def spell_hit(self, sp, pos):
        """Primeiro acerto de uma magia: tira 1 de vida de Vorax (se for valendo)."""
        if sp['dealt'] or sp['visual'] or self.cut is not None or self.dragon is None or self.state != 'battle':
            return
        sp['dealt'] = True
        self.pfx['arc_violet'].burst(80, pos)
        audio.sfx('sp_hit', 0.9)
        self.damage_dragon()

    def update_spells(self, dt):
        d = self.dragon
        live = d is not None and self.state == 'battle'
        for sp in self.vspells:
            sp['t'] += dt
            t, k = sp['t'], sp['k']
            if live:
                sp['tgt'] = d['p'].copy()
            tgt = sp['tgt']
            once = lambda key, cond: (cond and key not in sp['done'] and (sp['done'].add(key) or True))
            if k == 'orb':
                if once('fire', t >= 0.5):
                    tip = self.staff_tip()
                    dist = float(np.linalg.norm(tgt - tip))
                    aim = tgt + (d.get('vel', np.zeros(3)) if live else 0) * (dist / 30.0)   # mira na frente do alvo
                    self.vbolts.append({'p': tip, 'v': cg.normalize(aim - tip) * 30.0, 't': 2.5, 'sp': sp})
                sp['end'] = 0.6
            elif k == 'homing':
                for i, tt in enumerate((0.3, 0.42, 0.54, 0.66)):
                    if once(i, t >= tt):
                        y = math.radians(self.wz['yaw'] + (-70, 70, -35, 35)[i])
                        v = np.array([math.sin(y) * 9, 14.0, math.cos(y) * 9])
                        self.vbolts.append({'p': self.staff_tip(), 'v': v, 't': 3.0, 'sp': sp, 'home': True})
                        audio.sfx('sp_missile', 0.55)
                sp['end'] = 0.8
            elif k == 'pillar':
                if t < 0.7:                                   # o círculo persegue Vorax e então trava
                    gy = self.ground_y(tgt[0], tgt[2])
                    sp['c'] += (np.array([tgt[0], gy, tgt[2]]) - sp['c']) * min(1.0, dt * 6)
                if once('boom', t >= 0.9):
                    audio.sfx('sp_pillar', 1.0)
                    audio.sfx('magic_chime', 0.5)
                    if live and math.hypot(d['p'][0] - sp['c'][0], d['p'][2] - sp['c'][2]) < 5.5:
                        self.spell_hit(sp, d['p'])
                if 0.9 <= t < 1.7:
                    for _ in range(3):
                        a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, 2.2)
                        self.pfx['arc_gold'].burst(8, sp['c'] + np.array([rr * math.cos(a), 0.2, rr * math.sin(a)]),
                                                   direction=(0, 1, 0), speed=(25.0, 42.0), spread=0.05)
                sp['end'] = 1.9
            elif k == 'cannon':
                tip = self.staff_tip()
                sp['c'] = self.volumar_pos + np.array([0, self.ground_y(*self.volumar_pos[[0, 2]]), 0])
                if t < 0.85:
                    sp['aim'] = tgt.copy()                    # mira travada quando dispara
                    q = tip + cg.normalize(np.random.normal(0, 1, 3)) * random.uniform(1.0, 2.0)
                    self.pfx['arc_blue'].burst(2, q, direction=tip - q, speed=(2.0, 4.0))
                if once('fire', t >= 0.85):
                    audio.sfx('sp_beam', 1.0)
                if 0.85 <= t < 1.7:
                    end = sp['aim']
                    dist = float(np.linalg.norm(end - tip))
                    self.pfx['arc_blue'].burst(int(900 * dt) + 1, tip, direction=end - tip, speed=(dist * 2.0, dist * 2.6),
                                               spread=0.03)
                    if live and seg_dist(d['p'], tip, end) < 4.5:
                        self.spell_hit(sp, d['p'])
                sp['end'] = 1.9
            elif k == 'rain':
                sp['sky'] += (tgt + np.array([0, 11.0, 0]) - sp['sky']) * min(1.0, dt * 2.0)
                if 0.6 <= t < 2.4:
                    sp['acc'] = sp.get('acc', 0.0) + dt
                    while sp['acc'] > 0.08:
                        sp['acc'] -= 0.08
                        a, rr = random.uniform(0, 2 * math.pi), random.uniform(0, 5.0)
                        p0 = sp['sky'] + np.array([rr * math.cos(a), -0.3, rr * math.sin(a)])
                        self.vbolts.append({'p': p0, 'v': cg.normalize(tgt - p0 + np.array([0, -4, 0])) * 30.0,
                                            't': 1.2, 'sp': sp, 'star': True})
                        audio.sfx('sp_star', 0.4)
                sp['end'] = 2.8
            elif k == 'prison':
                if once('bind', t >= 0.6):
                    audio.sfx('sp_prison', 1.0)
                    audio.sfx('chain', 0.9)
                    audio.sfx('lock', 0.7)
                    if live and not sp['visual'] and self.cut is None:
                        d['stun'] = 2.2
                        audio.sfx('vx_grunt', 1.0)
                        self.pfx['arc_gold'].burst(60, d['p'])
                sp['end'] = 2.8
        self.vspells = [sp for sp in self.vspells if sp['t'] < sp.get('end', 3.0)]

    def spell_circle(self, r, center, rad, col, t, speed=40.0, light=1.2):
        """Círculo mágico deitado (decal aditivo) girando: eixos U e V girados por ângulo = speed·t."""
        if rad < 0.1:
            return
        ang = math.radians(t * speed)
        ca, sa = math.cos(ang), math.sin(ang)
        U = np.array([ca, 0.0, sa]) * 2 * rad
        Vv = np.array([-sa, 0.0, ca]) * 2 * rad
        r.decal(center - (U + Vv) / 2, U, Vv, self.circle_tex[col][3], layer=1.0, light=light, glow=True,
                depth_bias=0.08)

    def draw_spells(self, r):
        def grow(t, a=0.0, b=0.35):
            x = min(1.0, max(0.0, (t - a) / (b - a)))
            return x * x * (3 - 2 * x)
        for sp in self.vspells:
            t, k = sp['t'], sp['k']
            fade = 1.0 - grow(t, sp.get('end', 3.0) - 0.3, sp.get('end', 3.0))
            if k == 'pillar':
                c = sp['c'] + np.array([0, 0.12, 0])
                self.spell_circle(r, c, 4.5 * grow(t), 'luz', self.t, 70, 1.4 * fade)
                self.spell_circle(r, c + np.array([0, 0.05, 0]), 2.4 * grow(t, 0.2, 0.6), 'luz', self.t, -110, 1.2 * fade)
                if 0.9 <= t < 1.7:
                    top = c + np.array([0, 45.0, 0])
                    r.line(c, top, (255, 220, 120), 14)
                    r.line(c, top, (255, 255, 235), 5)
                    for h in range(0, 40, 6):
                        r.sphere(c + np.array([0, h + (self.t * 30) % 6, 0]), 1.0, (255, 230, 150))
            elif k == 'cannon':
                c = sp['c'] + np.array([0, 0.12, 0])
                self.spell_circle(r, c, 2.6 * grow(t), 'agua', self.t, 90, 1.4 * fade)
                self.spell_circle(r, c + np.array([0, 1.2, 0]), 1.6 * grow(t, 0.2, 0.6), 'agua', self.t, -120, 1.2 * fade)
                tip = self.staff_tip()
                if t < 0.85:
                    r.sphere(tip, 0.2 + 0.5 * grow(t, 0.0, 0.85), (170, 230, 255), layer=1.02)
                elif t < 1.7:
                    r.line(tip, sp['aim'], (120, 210, 255), 10)
                    r.line(tip, sp['aim'], (235, 250, 255), 4)
                    r.sphere(tip, 0.7, (200, 240, 255), layer=1.02)
            elif k == 'rain':
                self.spell_circle(r, sp['sky'], 6.0 * grow(t, 0.0, 0.5), 'forma', self.t, 50, 1.5 * fade)
                self.spell_circle(r, sp['sky'] + np.array([0, -0.1, 0]), 3.5 * grow(t, 0.2, 0.7), 'forma', self.t,
                                  -80, 1.3 * fade)
            elif k == 'prison':
                c = sp['tgt']
                gy = self.ground_y(c[0], c[2])
                base = np.array([c[0], max(gy + 0.12, c[1] - 3.0), c[2]])
                self.spell_circle(r, base, 7.0 * grow(t, 0.0, 0.6), 'selo', self.t, 60, 1.4 * fade)
                if t >= 0.4:                                  # runas em órbita, ligadas a Vorax por correntes de luz
                    rad = 7.0 - 2.5 * grow(t, 0.4, 0.7)
                    for i in range(6):
                        a = self.t * 2.4 + i * math.pi / 3
                        q = np.array([c[0] + rad * math.cos(a), c[1] + 1.5 * math.sin(a * 2), c[2] + rad * math.sin(a)])
                        r.sphere(q, 0.45, (255, 200, 90))
                        if t >= 0.6 and fade > 0.3:
                            r.line(q, c, (255, 190, 80), 3)
        for vb in self.vbolts:
            if vb.get('star'):
                r.sphere(vb['p'], 0.3, (240, 200, 255))
            elif vb.get('home'):
                r.sphere(vb['p'], 0.32, (190, 120, 255))
            else:
                r.sphere(vb['p'], 0.35, (210, 150, 255))

    def draw_volumar(self, r, eye):
        """Pose da animação esquelética de Volumar; o chapéu (modelo separado) acompanha o vértice do topo da
        cabeça: M_chapéu = M_mago · T(cabeça - h) · S · Rx. O espírito é desenhado sem iluminação, em tons claros,
        flutuando (parece emitir luz)."""
        w = self.wz
        spirit = self.vol_mode == 'spirit'
        x, z = self.volumar_pos[0], self.volumar_pos[2]
        gy = self.ground_y(x, z) + (0.45 + 0.2 * math.sin(self.t * 2) if spirit else 0.0)
        M = cg.T3(x, gy, z) @ cg.Ry(w['yaw']) @ cg.S3(WIZ_SCALE, WIZ_SCALE, WIZ_SCALE)
        loop = w['anim'] != 'Death'
        v, faces, cols = self.wiz_anim.pose(self.wiz_lv, w['anim'], w['at'], loop=loop)
        if spirit:
            cols = self.wiz_spirit_cols[self.wiz_lv]
        zb = float(np.linalg.norm(self.volumar_pos - eye)) < ZBUF_DIST[self.hq]
        if zb:
            r.zbuffer_begin()
        r.mesh(v, faces, M, (200, 200, 200), colors=cols, cull=True, light=not spirit)
        hv = self.wiz_anim.pose('hi', w['anim'], w['at'], loop=loop)[0][self.wiz_head]
        tilt = 0.0
        if w['anim'] == 'Death':                  # o chapéu tomba junto com a cabeça
            tilt = -80.0 * min(1.0, w['at'] / self.wiz_anim.dur['Death'])
        hm = self.full(self.hat)
        hcols = hm.cols
        if spirit:
            hcols = [(int(c[0] * 0.3 + 150), int(c[1] * 0.3 + 200), int(c[2] * 0.2 + 225)) for c in hm.cols]
        r.mesh(hm.verts, hm.faces, M @ cg.T3(hv[0], hv[1] - WIZ_HAT_Y, hv[2]) @ cg.S3(1 / 2.4, 1 / 2.4, 1 / 2.4)
               @ cg.Rx(-10 + tilt) @ cg.S3(0.9, 0.95, 0.9), (120, 60, 180), colors=hcols, light=not spirit)
        if zb:
            r.zbuffer_end()
        if self.vol_mode != 'dead':
            for k in range(3):
                a = self.t * 2 + k * 2.09
                sp = np.array([x, gy, z]) + np.array([1.1 * math.cos(a), 1.6 + 0.4 * math.sin(self.t * 3 + k),
                                                      1.1 * math.sin(a)])
                r.sphere(sp, 0.09, (200, 140, 255))

    def damage_dragon(self, n=1):
        """Um acerto em Vorax (raio do jogador ou magia de Volumar)."""
        d = self.dragon
        d['hp'] -= n
        audio.sfx('dragon_hurt', 0.8)
        if random.random() < 0.5:
            audio.sfx('vx_grunt', 0.7)
        d['flash'] = 0.25
        a = d['anim']                             # só reage quando não está no meio de um golpe
        if a in ('Flying', 'Attack'):
            self.play('Hit')
        elif a in ('Idle', 'Walk', 'Run'):
            self.play('HitGround')
        if d['hp'] <= 0:
            self.play('DeathGround' if self.grounded() else 'Death', 0.9)
            self.state = 'won'
            self.dragon_dead = 0.01
            self.burns, self.warns, self.vbolts = [], [], []
            audio.get().loop('amb_fire', False)
            audio.sfx('dragon_die')
            audio.sfx('vx_die', 1.0)
            audio.sfx('vx_boom', 0.8)
        elif d['hp'] <= d['max'] // 2 and not self.enraged:
            self.enrage()

    # ---------------------------------------------------------------- cutscene: a fúria de Vorax
    # Roteiro (segundos do relógio da cutscene; os diálogos congelam o relógio):
    #   0.0  Vorax é derrubado (cai no chão, atordoado)          2.6  fala: "Agora, Volumar!"
    #   2.8  Volumar tenta selá-lo: círculos roxos               6.0  o selo se quebra, Vorax se levanta e ruge
    #   8.4  fala: a revelação (Volumar descende de Lúmen)        8.6  Vorax levanta voo
    #   9.4  DUELO de feitiços: esferas x bolas de fogo, colisões no ar e no escudo
    #  16.6  fala: "Chega de truques!"                           16.8  carga da SUPER RAJADA
    #  18.4  rajada contra o escudo   19.2 fala: "não vou aguentar"   20.2  o escudo quebra: Volumar cai
    #  23.4  fim: a batalha continua, com Vorax furioso
    CUT_END = 23.4

    def start_cut(self):
        d = self.dragon
        V = np.array([self.volumar_pos[0], 0.0, self.volumar_pos[2]])
        u = d['p'] - V
        u[1] = 0
        u = cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, 1.0])
        G = V + u * 15                                    # onde Vorax cai
        G[0] = max(WORLD[0] + 12, min(WORLD[1] - 12, G[0]))
        G[2] = max(WORLD[2] + 12, min(WORLD[3] - 12, G[2]))
        self.cut = {'t': 0.0, 'done': set(), 'G': G, 'from': d['p'].copy(), 'proj': [], 'cast': 0.0, 'spit': 0.0,
                    'hold': V + u * 20 + np.array([0, self.ground_y(V[0], V[2]) + 9, 0]), 'side': 1.0}
        self.fires, self.burns, self.warns, self.vbolts = [], [], [], []
        d['spit'] = 0
        d['stun'] = 0
        self.vspells = []
        self.knock_t = 0.0
        audio.sfx('dragon_hurt', 1.0)
        audio.sfx('vx_grunt', 1.0)
        audio.sfx('roar', 0.9)
        d['flash'] = 0.4
        if not self.grounded():
            self.play('Hit')
        self.wz_base('Idle')
        self.wz_play('Idle')

    def cut_once(self, key, cond):
        if cond and key not in self.cut['done']:
            self.cut['done'].add(key)
            return True
        return False

    def cut_vc(self):
        """Centro de Volumar (altura do peito), onde fica o escudo."""
        return self.volumar_pos + np.array([0, self.ground_y(*self.volumar_pos[[0, 2]]) + 1.3, 0])

    def cut_set_anim(self, anim, at, speed):
        d = self.dragon
        d['anim'], d['at'], d['speed'] = anim, at, speed

    def dragon_anim_tick(self, dt):
        """Avança o relógio da animação de Vorax; as de golpe voltam à animação de fundo quando terminam."""
        d = self.dragon
        d['at'] += dt * d['speed']
        if d['anim'] not in DRAGON_LOOPS and d['anim'] not in ('Death', 'DeathGround') \
                and d['at'] >= self.vorax.dur[d['anim']]:
            d['anim'], d['at'], d['speed'] = d['base'], 0.0, d.get('base_speed', 1.0)

    def cut_paused(self, dt):
        """Durante as falas o roteiro da cutscene espera (o relógio dela não anda), mas os modelos continuam
        animados - Vorax respira e se mexe no lugar - e o fogo da rajada continua saindo (senão o jato some)."""
        c = self.cut
        d = self.dragon
        if d is not None and not 18.4 <= c['t'] < 20.6:   # na rajada a pose de sopro fica segurada
            self.dragon_anim_tick(dt)
            d['flash'] = max(0, d['flash'] - dt)
            if d['anim'] in ('Walk', 'Run'):
                d['anim'], d['at'] = 'Idle', 0.0
        if 18.4 <= c['t'] < 20.6:
            self.cut_beam(dt)
        audio.get().loop('amb_fire', 18.4 <= c['t'] < 20.6, 1.0)

    def cut_beam(self, dt):
        V = self.cut_vc()
        mouth = self.snout_world(self.dragon)
        dist = float(np.linalg.norm(V - mouth))
        self.pfx['breath'].burst(int(2600 * dt) + 1, mouth, direction=V - mouth, speed=(dist * 1.6, dist * 2.1),
                                 spread=0.05)
        self.pfx['flame'].burst(6, V, speed=(2.0, 6.0))
        self.pfx['magic'].burst(2, V, speed=(2.0, 5.0))

    def update_cut(self, dt):
        c = self.cut
        c['t'] += dt
        t = c['t']
        d = self.dragon
        # relógio da animação do dragão (as de golpe voltam à base)
        d['at'] += dt * d['speed']
        if d['anim'] not in DRAGON_LOOPS and d['anim'] not in ('DeathGround',) and d['at'] >= self.vorax.dur[d['anim']]:
            d['anim'], d['at'], d['speed'] = d['base'], 0.0, d.get('base_speed', 1.0)
        d['flash'] = max(0, d['flash'] - dt)
        V = self.cut_vc()
        dv = V - d['p']
        yaw = math.degrees(math.atan2(dv[0], dv[2]))
        G = c['G']
        gy = self.ground_y(G[0], G[2])
        mouth = self.snout_world(d)

        # ---- 1. Vorax é derrubado
        if t < 1.6 and not self.grounded():
            k = t / 1.6
            k = k * k
            land = np.array([G[0], gy + DRAGON_SCALE * self.vorax_cy['air'], G[2]])
            d['p'] = c['from'] + (land - c['from']) * k
            self.turn_to(yaw, 120, dt)
            d['bank'] = 25 * math.sin(t * 9)
        if self.cut_once('down', t >= 1.6 or (t >= 0.3 and self.grounded())):
            gy = self.ground_y(d['p'][0], d['p'][2])
            d['p'] = np.array([d['p'][0], gy + self.vorax_lift + 1.2, d['p'][2]])
            c['G'] = np.array([d['p'][0], 0.0, d['p'][2]])
            d['base'] = 'Idle'
            self.cut_set_anim('DeathGround', 0.0, 1.0)      # desaba, atordoado (sem chegar ao fim da morte)
            self.pfx['dust'].burst(180, np.array([d['p'][0], gy + 0.3, d['p'][2]]))
            audio.sfx('thud', 1.0)
            audio.sfx('vx_boom', 0.8)
            audio.sfx('stones', 0.8)
            d['bank'] = 0.0
        if 'down' in c['done'] and t < 6.0:
            self.stick_ground(dt)
            if d['anim'] == 'DeathGround' and d['at'] >= 0.95:
                d['speed'] = 0.0                              # fica caído
        if self.cut_once('say1', t >= 2.6):
            self.say([('Sir Lineu', 'knight', 'Ele caiu! AGORA, Volumar!'),
                      ('Volumar', 'wizard', 'Afaste-se, Lineu. Vou selá-lo de uma vez por todas!')])
            return

        # ---- 2. a tentativa de selamento
        if 2.8 <= t < 6.0:
            self.wz_face(d['p'], dt)
            if self.wz['anim'] != 'Spell1':
                self.wz_play('Spell1', 0.9)
            if random.random() < 0.5:
                a = random.uniform(0, 2 * math.pi)
                self.pfx['magic'].burst(1, np.array([d['p'][0] + 8 * math.cos(a), gy + 0.3, d['p'][2] + 8 * math.sin(a)]),
                                        direction=(0, 1, 0), speed=(1.0, 3.0))
        if self.cut_once('seal_snd', t >= 2.8):
            audio.sfx('sp_charge', 1.0)
            audio.sfx('sp_prison', 0.9)
            audio.sfx('spell2', 0.8)
        if self.cut_once('struggle', t >= 4.8):
            audio.sfx('vx_growl', 1.0)
            audio.sfx('growl', 0.8)
        if 4.8 <= t < 6.0 and random.random() < 0.06:
            audio.sfx(random.choice(('vx_grunt', 'vx_growl', 'sp_hit')), 0.7)
            d['flash'] = 0.3
        if 4.8 <= t < 6.0 and random.random() < 0.15:
            d['flash'] = 0.12
            self.pfx['spark'].burst(10, d['p'] + np.random.normal(0, 2, 3))
        if self.cut_once('break', t >= 6.0):                  # o selo não aguenta
            audio.sfx('shatter2', 1.0)
            audio.sfx('sp_break', 1.0)
            audio.sfx('glass_break', 0.8)
            self.pfx['magic'].burst(250, np.array([d['p'][0], gy + 2.5, d['p'][2]]))
            self.cut_set_anim('DeathGround', 0.95, -1.2)      # levanta (a queda tocada ao contrário)
        if 6.0 <= t < 8.6:
            self.stick_ground(dt)
            self.turn_to(yaw, 60, dt)
            if d['anim'] == 'DeathGround' and d['at'] <= 0.0:
                self.cut_set_anim('Roar', 0.0, 1.0)
                audio.sfx('vx_roar_big', 1.0)
        if self.cut_once('say2', t >= 8.4):
            self.say([('Vorax', 'dragon', 'Essa luz... esse VOLUME... Eu conheço esse cheiro. Você carrega o MEU sangue, velho!'),
                      ('Volumar', 'wizard', 'Sim, Vorax. Ou devo chamá-lo pelo seu verdadeiro nome... LÚMEN.'),
                      ('Volumar', 'wizard', 'Sou descendente do deus da Luz. Antes de você se perder, o seu poder correu nas veias '
                                            'da minha família. É por isso que só eu continuei enxergando a profundidade quando '
                                            'você achatou o mundo.'),
                      ('Sir Lineu', 'knight', 'Lúmen?! O deus da Luz da lenda?! Vorax ERA um dos deuses antigos?!'),
                      ('Vorax', 'dragon', 'Um herdeiro da minha luz... Enquanto você existir, o volume nunca será só MEU. '
                                          'Você é a última ameaça que me resta, Volumar... e vai QUEIMAR!'),
                      ('Volumar', 'wizard', 'Para trás, Lineu! Esta é uma briga de família!')])
            return

        # ---- 3. o duelo de feitiços
        if self.cut_once('fly', t >= 8.6):
            d['base'], d['base_speed'] = 'Flying', 1.3
            self.cut_set_anim('Flying', 0.0, 1.3)
            d['p'][1] += DRAGON_SCALE * self.vorax_cy['air'] - self.vorax_lift
            d['vel'] = np.array([0, 6.0, 0])
            audio.sfx('wings', 1.0)
            audio.sfx('vx_roar', 0.8)
            self.pfx['dust'].burst(120, np.array([d['p'][0], gy + 0.3, d['p'][2]]))
        if t >= 8.6:
            self.fly_to(c['hold'] + np.array([4 * math.sin(t * 0.9), 1.5 * math.sin(t * 1.7), 0]), 14, dt, face=yaw)
        if 9.4 <= t < 16.4:
            # Volumar dança de um lado para o outro enquanto lança feitiços
            u = d['p'] - V
            u[1] = 0
            u = cg.normalize(u)
            perp = np.array([u[2], 0, -u[0]])
            if int((t - 9.4) / 1.6) % 2 != (0 if c['side'] > 0 else 1):
                c['side'] = -c['side']
            new = self.volumar_pos + perp * c['side'] * 3.2 * dt
            if not self.collide(new):
                self.volumar_pos = new
            self.wz_face(d['p'], dt)
            c['cast'] -= dt
            if c['cast'] <= 0:
                c['cast'] = random.uniform(0.35, 0.55)
                self.wz_play(random.choice(('Spell2', 'Staff_Attack', 'Spell2')), 1.7)
                tip = self.staff_tip()
                aim = d['p'] + np.random.normal(0, 1.2, 3)
                c['proj'].append({'k': 'orb', 'p': tip, 'v': cg.normalize(aim - tip) * 34.0, 't': 2.0})
                audio.sfx(random.choice(('sp_missile', 'spell', 'bolt')), 0.5)
            c['big'] = c.get('big', 0.8) - dt
            if c['big'] <= 0:                                 # a cada 1.4 s, uma magia grande no meio da saraivada
                c['big'] = 1.4
                c['cast'] = 0.6
                self.cast_spell(random.choice(('pillar', 'cannon', 'rain', 'prison', 'homing')), visual=True)
            c['spit'] -= dt
            if c['spit'] <= 0:
                c['spit'] = random.uniform(0.7, 1.0)
                self.play('Attack', 2.0)
                c['spit_at'] = 0.45 * self.vorax.dur['Attack'] / 2.0
            if c.get('spit_at', 0) > 0:
                c['spit_at'] -= dt
                if c['spit_at'] <= 0:
                    vv = cg.normalize(V - mouth) * 24.0
                    for ang in (-12, 0, 12):
                        a = math.radians(ang)
                        ca, sa = math.cos(a), math.sin(a)
                        c['proj'].append({'k': 'fire', 'p': mouth.copy(), 't': 3.0,
                                          'v': np.array([vv[0] * ca + vv[2] * sa, vv[1], -vv[0] * sa + vv[2] * ca])})
                    audio.sfx('fireball', 0.8)
                    audio.sfx(random.choice(('vx_attack', 'vx_growl')), 0.7)
            if random.random() < 0.04:                        # relâmpagos de magia no ar
                audio.sfx(random.choice(('cast_fire', 'spell2', 'sp_charge')), 0.4)
        # projéteis do duelo: esferas acertam o dragão, bolas de fogo batem no escudo, e se chocam no ar
        for pr in c['proj']:
            pr['p'] = pr['p'] + pr['v'] * dt
            pr['t'] -= dt
            (self.pfx['magic'] if pr['k'] == 'orb' else self.pfx['flame']).burst(2, pr['p'], speed=(0.2, 1.0))
            if pr['k'] == 'orb' and np.linalg.norm(pr['p'] - d['p']) < 4.2:
                pr['t'] = 0
                self.pfx['spark'].burst(30, pr['p'])
                d['flash'] = 0.12
                audio.sfx('sp_hit', 0.5)
            elif pr['k'] == 'fire' and np.linalg.norm(pr['p'] - V) < 1.9:
                pr['t'] = 0
                self.pfx['flame'].burst(40, pr['p'], speed=(1.0, 5.0))
                audio.sfx('vx_fire_hit', 0.5)
                audio.sfx('sp_shield', 0.4)
                c['shield_hit'] = 0.2
        for a_ in c['proj']:
            if a_['k'] != 'orb' or a_['t'] <= 0:
                continue
            for b_ in c['proj']:
                if b_['k'] == 'fire' and b_['t'] > 0 and np.linalg.norm(a_['p'] - b_['p']) < 1.4:
                    a_['t'] = b_['t'] = 0
                    self.pfx['magic'].burst(40, a_['p'])
                    self.pfx['flame'].burst(40, a_['p'], speed=(1.0, 6.0))
                    audio.sfx('vx_meteor', 0.5)
        c['proj'] = [pr for pr in c['proj'] if pr['t'] > 0]
        c['shield_hit'] = max(0.0, c.get('shield_hit', 0.0) - dt)
        if self.cut_once('say3', t >= 16.6):
            self.say([('Vorax', 'dragon', 'CHEGA de truques! Vou mostrar o que é o poder de um DEUS!')])
            return

        # ---- 4. a SUPER RAJADA
        if self.cut_once('shield', t >= 16.8):
            self.wz_play('Spell1', 0.6)                       # Volumar ergue o cajado: escudo máximo
            audio.sfx('sp_shield', 1.0)
            audio.sfx('forcefield', 0.8)
            audio.sfx('vx_inhale', 1.0)
        if 16.8 <= t < 20.2:
            self.wz_face(d['p'], dt)
            if self.wz['anim'] != 'Spell1':
                self.wz_play('Spell1', 0.6)
        if self.cut_once('breath', t >= 18.0):
            self.play('FlyBreath', 0.7)
        if 16.8 <= t < 18.4:                                  # carga: o fogo é sugado para a boca
            for _ in range(10):
                q = mouth + cg.normalize(np.random.normal(0, 1, 3)) * random.uniform(2.5, 5.5)
                self.pfx['flame'].burst(1, q, direction=mouth - q, speed=(4.0, 7.0))
        if self.cut_once('blast', t >= 18.4):
            audio.sfx('fireball', 1.0)
            audio.sfx('vx_roar_big', 1.0)
            audio.sfx('vx_boom', 0.8)
        if 18.4 <= t < 20.6:
            self.cut_beam(dt)
        audio.get().loop('amb_fire', 18.4 <= t < 20.6, 1.0)
        if self.cut_once('say4', t >= 19.2):
            self.say([('Volumar', 'wizard', 'Ngh... é forte demais... Lineu... eu... não vou aguentar...!'),
                      ('Volumar', 'wizard', 'Lembre-se... o volume não pertence a ninguém... ele é de TODOS!')])
            return
        if self.cut_once('hit', t >= 20.2):                   # o escudo quebra: Volumar cai
            audio.sfx('shatter', 1.0)
            audio.sfx('sp_break', 1.0)
            audio.sfx('vx_boom', 1.0)
            audio.sfx('explosion', 0.8)
            self.pfx['flame'].burst(200, V, speed=(2.0, 9.0))
            self.pfx['magic'].burst(160, V)
            self.wz_play('Death', 0.8)
            self.vol_mode = 'dead'
            self.volumar_dead = True

        # ---- 5. fim
        if t >= self.CUT_END:
            self.cut = None
            audio.get().loop('amb_fire', False)
            self.iframes = 2.5
            self.toast('Vorax está FURIOSO!', C['red'], 3)
            self.set_mode('orbit')
            self.say([('Sir Lineu', 'knight', 'VOLUMAR!!! NÃÃÃO!'),
                      ('Vorax', 'dragon', 'HAHAHA! O último herdeiro de Lúmen virou cinzas! Agora o volume é só MEU... '
                                          'e você é o próximo, cavaleirinho!'),
                      ('Sir Lineu', 'knight', 'Você vai PAGAR por isso, Vorax! Por Volumar... e pelo volume de TODOS!')])

    def cut_camera(self):
        """Tomadas por fase: queda (aberta), selamento (sobre o ombro de Volumar), Vorax se erguendo (de baixo),
        duelo (câmera girando em volta dos dois), rajada (lateral) e close em Volumar."""
        t = self.cut['t']
        d = self.dragon
        V = self.volumar_pos + np.array([0, self.ground_y(*self.volumar_pos[[0, 2]]), 0])
        D = d['p']
        u = D - V
        u[1] = 0
        u = cg.normalize(u) if np.linalg.norm(u) > 1e-3 else np.array([0, 0, 1.0])
        perp = np.array([u[2], 0, -u[0]])
        mid = (V + D) / 2
        dist = float(np.linalg.norm((D - V)[[0, 2]]))
        if t < 2.8:
            e, c = V - u * 5.0 + perp * 7.0 + np.array([0, 4.5, 0]), D
        elif t < 6.0:
            e, c = V - u * 3.5 + perp * 1.8 + np.array([0, 2.3, 0]), D + np.array([0, -1.0, 0])
        elif t < 8.6:
            e, c = V + u * 5.0 - perp * 3.0 + np.array([0, 0.8, 0]), D + np.array([0, 2.0, 0])
        elif t < 16.6:
            a = math.radians((t - 8.6) * 14.0)
            r_ = dist * 0.7 + 9.0
            off = (perp * math.cos(a) - u * math.sin(a) * 0.6) * r_
            e, c = mid + off + np.array([0, 5.0, 0]), mid + np.array([0, 2.0, 0])
        elif t < 20.2:
            e, c = mid + perp * (dist * 0.75 + 6) + np.array([0, 4.0, 0]), mid
        else:
            e, c = V + perp * 4.5 + u * 2.5 + np.array([0, 1.6, 0]), V + np.array([0, 0.5, 0])
        e[1] = max(e[1], self.ground_y(e[0], e[2]) + 0.6)
        return e, c

    def draw_cut_fx(self, r):
        c = self.cut
        if c is None:
            return
        t = c['t']
        d = self.dragon
        if 2.8 <= t < 6.3:                                    # selo de Volumar (círculos roxos) - e ele se quebra
            kin = min(1.0, (t - 2.8) / 1.2)
            kin = kin * kin * (3 - 2 * kin)
            fade = 1.0 if t < 6.0 else max(0.0, 1 - (t - 6.0) / 0.3)       # quebra: apaga num instante
            flick = 1.0 if t < 4.8 else 0.5 + 0.5 * abs(math.sin(t * 23))
            gy = self.ground_y(d['p'][0], d['p'][2])
            for j, h in enumerate((0.15, 2.4)):
                rad = (8.5 - 1.5 * j) * kin
                ang = math.radians(t * (70 if j == 0 else -90))
                ca, sa = math.cos(ang), math.sin(ang)
                U = np.array([ca, 0.0, sa]) * 2 * rad
                Vv = np.array([-sa, 0.0, ca]) * 2 * rad
                o = np.array([d['p'][0], gy + h, d['p'][2]]) - (U + Vv) / 2
                r.decal(o, U, Vv, self.circle_tex['forma'][3], layer=1.0, light=1.3 * fade * flick, glow=True,
                        depth_bias=0.08)
        for pr in c['proj']:
            r.sphere(pr['p'], 0.4 if pr['k'] == 'orb' else 0.6, (210, 150, 255) if pr['k'] == 'orb' else (255, 120, 30))
        if 16.8 <= t < 20.6:                                  # bola de fogo crescendo na boca
            k = min(1.0, (t - 16.8) / 1.6)
            r.sphere(self.snout_world(d), 0.3 + 1.1 * k + 0.1 * math.sin(t * 30), (255, 160, 60), layer=1.02)
        if (9.4 <= t < 16.4 and c.get('shield_hit', 0) > 0) or 16.8 <= t < 20.2:     # escudo de Volumar
            flick = 1.7 + 0.08 * math.sin(t * 40) * (1 if t > 18.4 else 0.3)
            r.sphere(self.cut_vc(), flick, (190, 140, 255), layer=1.01)

    # ---------------------------------------------------------------- selamento
    def seal_ready(self):
        return (self.state == 'won' and self.dragon is not None and self.dragon_dead > 1.6 and self.seal_t is None
                and self.cut is None)

    def start_seal(self):
        d = self.dragon
        self.seal_t = 0.0
        self.seal_done = set()
        gy = self.ground_y(d['p'][0], d['p'][2])
        self.seal_c = np.array([d['p'][0], gy + 3.2, d['p'][2]])
        audio.sfx('spell2', 1.0)
        audio.sfx('portal_open', 0.9)

    def update_seal(self, dt):
        """Três círculos mágicos cercam Vorax (0-1.2 s), ele encolhe e sobe para dentro de um cristal (1.2-3.2 s),
        o cristal se forma num clarão e os círculos se apagam. Então começa a Restauração."""
        self.seal_t += dt
        t = self.seal_t
        c = self.seal_c
        if t < 3.4:
            for _ in range(3):
                a = random.uniform(0, 2 * math.pi)
                h = random.choice((0.2, 2.7, 5.2))
                self.pfx['magic'].burst(1, c + np.array([8 * math.cos(a), h - 3.2, 8 * math.sin(a)]),
                                        direction=(0, 1, 0), speed=(0.5, 2.0))
        if 'whoosh' not in self.seal_done and t >= 1.2:
            self.seal_done.add('whoosh')
            audio.sfx('portal_whoosh', 1.0)
        if 'gem' not in self.seal_done and t >= 3.2:
            self.seal_done.add('gem')
            audio.sfx('gem2', 1.0)
            audio.sfx('shatter2', 0.7)
            self.pfx['magic'].burst(220, c)
            self.pulse = 2.0
        if t >= 5.0:
            self.seal_t = None
            self.dragon = None
            self.dragon_dead = 0
            self.start_restore()

    def draw_seal(self, r):
        t = self.seal_t
        if t is not None and t < 4.6:
            kin = min(1.0, t / 1.0)
            kin = kin * kin * (3 - 2 * kin)
            fade = 1.0 - min(1.0, max(0.0, (t - 3.4) / 1.2))
            c = self.seal_c
            gy = c[1] - 3.2
            for j, h in enumerate((0.15, 2.7, 5.2)):
                rad = (9.0 - 1.5 * j) * kin
                if rad < 0.2:
                    continue
                ang = math.radians(t * (60 if j % 2 == 0 else -80) + 40 * j)
                ca, sa = math.cos(ang), math.sin(ang)
                U = np.array([ca, 0.0, sa]) * 2 * rad
                Vv = np.array([-sa, 0.0, ca]) * 2 * rad
                o = np.array([c[0], gy + h, c[2]]) - (U + Vv) / 2
                r.decal(o, U, Vv, self.circle_tex['selo'][3], layer=1.0, light=1.3 * fade, glow=True, depth_bias=0.08)
        if self.seal_c is not None and (t is None or t > 3.2):     # Vorax selado no cristal (fica lá para sempre)
            if not hasattr(self, 'seal_cols'):
                self.seal_cols = [(min(255, int(cc[2] * 0.9 + 60)), int(cc[1] * 0.2), int(cc[0] * 0.35 + 40))
                                  for cc in self.crystal_glow]
            c = self.seal_c + np.array([0, 0.3 * math.sin(self.t * 1.7), 0])
            k = 1.0 if t is None else min(1.0, (t - 3.2) / 0.4)
            M = cg.T3(*c) @ cg.Ry(self.t * 50) @ cg.S3(2.4 * k, 2.4 * k, 2.4 * k) @ cg.T3(0, -0.5, 0)
            cm = self.full(self.crystal_m)
            r.mesh(cm.verts, cm.faces, M, (220, 40, 60), colors=self.seal_cols, light=False)
            r.sphere(c, 0.35 * k, (255, 120, 120), layer=1.02)

    # --------------------------------------------------------------- desenho
    def draw_sky(self, surf):
        k = self.dim
        self.r.fog_color = tuple(int(a + (b - a) * k) for a, b in zip((182, 200, 228), (128, 130, 136)))
        top = tuple(int(a + (b - a) * k) for a, b in zip((62, 112, 196), (96, 98, 104)))
        self.sky_top = top
        bot = self.r.fog_color
        horizon = VIEW.y + VIEW.h / 2 - math.tan(math.radians(self.pitch)) * (VIEW.h / 2) / math.tan(math.radians(self.r.fov / 2))
        if self.gpu:                              # mesmo céu, desenhado pela GPU (imagem final opaca)
            sun = None
            p = np.append(self.pos + self.r.light * 300, 1) @ self.r.V.T
            if p[2] < 0 and k < 0.5:
                sp = self.r._to_screen(p[None, :3])[0]
                if VIEW.inflate(200, 200).collidepoint(sp):
                    sun = (float(sp[0]), float(sp[1]))
            self.r.set_sky(top, bot, horizon, VIEW.y, VIEW.h, sun)
            return
        for i in range(0, VIEW.h, 4):
            y = VIEW.y + i
            tt = max(0.0, min(1.0, 1 - (horizon - y) / (VIEW.h * 0.9)))
            c = tuple(int(top[k] + (bot[k] - top[k]) * tt ** 1.6) for k in range(3))
            pygame.draw.rect(surf, c, (0, y, W, 4))
        # sol na direção da luz
        sun = self.pos + self.r.light * 300
        p = np.append(sun, 1) @ self.r.V.T
        if p[2] < 0 and k < 0.5:
            sp = self.r._to_screen(p[None, :3])[0]
            if VIEW.inflate(200, 200).collidepoint(sp):
                for rad, a in ((90, 30), (55, 60), (32, 255)):
                    g = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
                    pygame.draw.circle(g, (255, 244, 200, a), (rad, rad), rad)
                    surf.blit(g, (sp[0] - rad, sp[1] - rad))

    def snout_world(self, d):
        """Ponta do focinho na pose atual, levada ao mundo pela matriz do dragão (de onde sai o fogo)."""
        v = self.vorax.pose('hi', d['anim'], d['at'])[0][self.vorax_snout]
        return (self.dragon_matrix(d) @ np.append(v, 1.0))[:3]

    def dragon_matrix(self, d):
        """M = T(p) · Ry(yaw) · Rz(rolagem) · S(escala) · T(0, -centro, 0): p é o centro do corpo; o centro da
        pose muda entre o voo e as poses em terra (patas no chão), por isso vem do grupo da animação."""
        p = d['p'].copy()
        sy = 1.0
        roll = d['bank']
        grp = 'ground' if d['anim'] in DRAGON_GROUND else 'air'
        off = self.vorax_cy[grp]
        if self.dragon_dead:
            k = min(1.0, self.dragon_dead / 1.6)
            if grp == 'ground':                   # tomba de lado e o corpo desaba sobre as patas
                roll = 24 * k * k * (3 - 2 * k)
                p[1] -= 0.9 * k
            else:
                p[1] = max(0.0, p[1] * (1 - k))
                roll = d['bank'] * (1 - k)        # a animação de morte cuida da queda do corpo
            if self.dragon_dead > 1.6 and grp == 'air':     # caído: apoiado no chão
                p[1] = self.ground_y(p[0], p[2]) + 0.05
                off = self.vorax_low[grp]
                roll = 0
        sc = DRAGON_SCALE
        if self.seal_t is not None:               # selamento: encolhe e sobe até o cristal
            k = min(1.0, max(0.0, (self.seal_t - 1.2) / 2.0))
            k = k * k * (3 - 2 * k)
            p = p + (self.seal_c - p) * k
            sc *= max(0.001, 1 - k)
            off = self.vorax_cy[grp]               # encolhe em volta do centro do corpo
        return (cg.T3(*p) @ cg.Ry(d['yaw']) @ cg.Rz(roll) @ cg.S3(sc, sc * sy, sc) @ cg.T3(0, -off, 0))

    def sync_mouse(self):
        """Captura o mouse durante o jogo e o libera em diálogos, no pergaminho e no fim."""
        want = (self.mouse_lock and not self.game.driver and not self.show_help and not self.completed
                and self.pause is None and getattr(self, 'carga', None) is None
                and self.ritual is None and self.end_t is None
                and not (self.dialog and self.dialog.active) and self.game._fade_dir == 0)
        if want != self._grabbed:
            self._grabbed = want
            pygame.event.set_grab(want)
            pygame.mouse.set_visible(not want)
            pygame.mouse.get_rel()
            self._skip_motion = 2 if want else 0

    def end_limbo_cine(self):
        """Fim da cutscene da restauração: a câmera já está no olho do jogador, olhando para as colunas que
        terminam de se erguer; a visão passa a ser dele (mesmo yaw/pitch, sem salto) e vem a fala do ritual."""
        c = self.limbo.cine
        self.yaw, self.pitch = c['yaw'], c['pitch']
        self.limbo.cine = None
        audio.get().duck(1.0)
        if self.limbo_fala is not None:
            msg, then = self.limbo_fala
            self.limbo_fala = None
            self.say(msg, then=then)

    def draw_limbo(self, surf):
        """O Limbo tem céu, luz e névoa próprios; os do mundo são guardados e devolvidos depois."""
        r = self.r
        saved = (r.light, r.ambient, r.fog_color, r.fog_start, r.fog_end, r.fog_max)
        r.light, r.ambient = cg.normalize((0.35, 0.85, 0.25)), 0.5
        r.fog_start, r.fog_end, r.fog_max = 70, 240, 0.9
        look_keys = ('look', 'sky_tex', 'sky_off', 'sky_gain', 'sun_col', 'sky_amb', 'gnd_amb', 'exposure', 'bloom_k',
                     'fx_shadows', 'fx_reflect')
        saved_look = {k: getattr(r, k) for k in look_keys} if self.gpu else None
        self.limbo.draw_sky(surf, VIEW)
        if self.gpu:
            # o Limbo nunca foi tocado pelo Vorax: o mesmo modo "look" da Planície transcendida (luz hemisférica,
            # oclusão de ambiente, bloom), com o céu de nebulosa (tools/bake_ceu_limbo.py) e a luz dourada
            if self.limbo_sky is None:
                img = pygame.image.load(os.path.join(ASSETS, 'textures', 'ceu_limbo.png')).convert()
                with open(os.path.join(ASSETS, 'textures', 'ceu_limbo.json')) as f:
                    sun_u = json.load(f)['sun_u']
                L = np.asarray(r.light, dtype=float)
                self.limbo_sky = (r._tex_from_surface(img, mip=False),
                                  float((sun_u - math.atan2(L[2], L[0]) / (2 * math.pi)) % 1.0))
            r.look, r.fx_shadows, r.fx_reflect = True, False, False
            r.sky_tex, r.sky_off = self.limbo_sky
            r.sky_gain, r.exposure, r.bloom_k = 1.0, 1.05, 0.85
            # o buraco negro agora está no alto: a luz de baixo é só o reflexo da grama da ilha (sem o laranja)
            r.sun_col, r.sky_amb, r.gnd_amb = (1.15, 0.98, 0.78), (0.42, 0.36, 0.62), (0.30, 0.30, 0.27)
        eye, look, up = self.player_camera()
        cam = self.limbo.cine_camera()            # cutscene da restauração: a câmera de cinema
        if cam is not None:
            (eye, look), up = cam, (0, 1, 0)
        r.set_camera(eye, look, up)
        r.begin()
        self.limbo.draw(r, eye)
        self.pollen.draw(r)
        for em in self.pfx.values():
            em.draw(r)
        if cam is None:
            self.draw_lineu(r)
        try:
            r.render(surf)
        except Exception as e:
            if not self.gpu:
                raise
            self.fallback_software(e)
        r = self.r
        r.light, r.ambient, r.fog_color, r.fog_start, r.fog_end, r.fog_max = saved
        if saved_look is not None and r is not None and hasattr(r, 'look'):
            for k, v in saved_look.items():
                setattr(r, k, v)
        if self.limbo is not None and self.limbo.cine is not None:      # faixas de cinema no lugar do HUD
            bar = int(VIEW.h * 0.11 * self.limbo.letterbox())
            if bar > 0:
                pygame.draw.rect(surf, (0, 0, 0), (0, VIEW.y, W, bar))
                pygame.draw.rect(surf, (0, 0, 0), (0, VIEW.bottom - bar, W, bar))
        else:
            self.draw_hud(surf)
        self.draw_flash(surf)

    def draw_flash(self, surf):
        if self.flash > 0:
            fl = pygame.Surface(VIEW.size, pygame.SRCALPHA)
            fl.fill((255, 255, 255, int(255 * min(1.0, self.flash))))
            surf.blit(fl, VIEW.topleft)

    def draw_vision(self, surf):
        """Visão através do altar do Limbo: bordas escurecidas em roxo (vinheta radial)."""
        if self.vignette is None:
            w, h = VIEW.size
            yy, xx = np.mgrid[0:h, 0:w]
            d = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
            a = (np.clip((d - 0.65) / 0.55, 0, 1) ** 1.5 * 220).astype(np.uint8).T
            v = pygame.Surface((w, h), pygame.SRCALPHA)
            v.fill((40, 10, 70, 255))
            pygame.surfarray.pixels_alpha(v)[:] = a
            self.vignette = v
        surf.blit(self.vignette, VIEW.topleft)

    def on_draw(self, surf):
        self.sync_mouse()
        if self.state == 'limbo' and self.ritual is None and self.limbo is not None:
            self.draw_limbo(surf)
            return
        self.draw_sky(surf)
        f = self.forward()
        r = self.r
        if self.first_person:                     # olho do jogador com o balanço da passada (ou a câmera do V)
            eye, cc, up = self.player_camera()
            r.set_camera(eye, cc, up)
        else:
            eye = self.pos
            r.set_camera(eye, eye + f, (0, 1, 0))
        if self.cut is not None:                  # cutscene: câmera de cinema
            eye, cc = self.cut_camera()
            r.set_camera(eye, cc, (0, 1, 0))
        if self.ritual is not None:               # a câmera voa até o alvo do ritual
            self.cam_blend = min(1.0, self.cam_blend + self._dt * 2.2)
            k = self.cam_blend * self.cam_blend * (3 - 2 * self.cam_blend)
            ce, cc = self.ritual.camera()
            e2 = eye + (ce - eye) * k
            c2 = (eye + f * 10) + (cc - (eye + f * 10)) * k
            r.set_camera(e2, c2, (0, 1, 0))
            eye = e2
        r.begin()
        cm = self.cloud_m
        cc = self.full(cm)
        for pos, size, seed in ([] if self.realista else self.clouds):
            # nuvens 3D (Quaternius): acompanham o jogador (ficam sempre "no céu", muito longe)
            p = pos + np.array([eye[0], 0, eye[2]])
            Mc = cg.T3(*p) @ cg.Ry(seed % 360) @ cg.S3(size, size * 0.8, size)
            r.mesh(cc.verts, cc.faces, Mc, (240, 244, 252), colors=cc.cols, layer=-1, fogk=0.25,
                   light=False)
        r.mesh(self.far_ground[0], self.far_ground[1], np.eye(4), (78, 140, 66), layer=-0.8, light=False)
        gv, gf, gc = self.ground
        r.mesh(gv, gf, np.eye(4), (80, 150, 70), layer=0, colors=gc)
        self.draw_lakes(r, eye)
        for x, z, age in self.ripples:            # ondinhas: círculos que crescem e somem na cor da água
            k = age / 1.6
            rad = 0.35 + 1.9 * age
            col = tuple(int(a + (b - a) * k) for a, b in zip((225, 242, 248), (70, 130, 150)))
            pts = [(x + rad * math.cos(a), WATER_Y + 0.012, z + rad * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]
            for a, b in zip(pts, pts[1:]):
                r.line(a, b, col, 2)
        uw = self.underwater and self.cut is None and self.ritual is None
        if uw:                                    # debaixo d'água: névoa curta e esverdeada
            fog_saved = (r.fog_color, r.fog_start, r.fog_end, r.fog_max)
            r.fog_color, r.fog_start, r.fog_end, r.fog_max = (28, 92, 104), 0.0, 20.0, 0.97
        if self.path_k > 0.02:                    # o caminho some no caos e volta com o Ritual da Reta
            pc = tuple(int(80 + (a - 80) * self.path_k) if i != 1 else int(150 + (a - 150) * self.path_k)
                       for i, a in enumerate((176, 160, 128)))
            r.mesh(self.path[0], self.path[1], self.path[2], pc, layer=0.45)
        rise, shake = self.flat_height()
        cut = r.fog_end + 10                      # além disso a névoa já esconde tudo
        # reinos achatados (textura no chão) e seus habitantes 2D; somem quando o feitiço se desfaz
        if rise < 0.5:
            for kg in self.kingdoms:
                if np.linalg.norm(np.array(kg['c']) - eye[[0, 2]]) < 125:
                    r.decal(kg['o'], (kg['w'], 0, 0), (0, 0, kg['h']), kg['tex'], layer=0.5)
            for p in self.people:
                kg = self.kingdoms[p['k']]
                cu = kg['w'] / (kg['tex'].shape[0] / 16)          # tamanho de um tile 16px no chão
                cv = kg['h'] / (kg['tex'].shape[1] / 16)
                hop = abs(math.sin(self.t * 6 + p['ph'])) * cv * 0.25 if p['wait'] <= 0 else 0
                ox = kg['o'][0] + p['u'] * kg['w'] - cu / 2
                oz = kg['o'][2] + cv + hop
                if math.hypot(ox - eye[0], oz - eye[2]) < 70:
                    tex = p['tex'] if p['dir'] > 0 else p['tex_f']
                    r.decal((ox, 0.08, oz), (cu, 0, 0), (0, 0, cv), tex, layer=0.55)
        # objetos 3D estáticos (construções, pedras e vegetação), fundidos em blocos
        I4 = np.eye(4)
        for ch in self.chunks:
            if ch['far']:                             # montanhas: névoa de altura (fogk < 0) - base no nevoeiro
                v, fs, cs = ch['mesh']                # do chão, picos nítidos no horizonte
                r.mesh(v, fs, None, (200, 200, 200), colors=cs, cull=True, fogk=-0.42, static=True)
                continue
            if ch['veg'] and self.realista:
                continue
            dist = math.hypot(ch['c'][0] - eye[0], ch['c'][1] - eye[2])
            if dist - ch['r'] > cut or not r.visible(ch['bc'], ch['br']):
                continue
            v, fs, cs = ch['mesh']
            r.mesh(v, fs, None, (200, 200, 200), colors=cs, cull=True, static=True)
        self.draw_castelo(r, eye, cut)
        if self.realista:
            self.draw_real_veg(r, eye, cut)
        # construções esmagadas pelo feitiço: escala Y não uniforme (tremem com cada cristal e
        # recuperam a altura quando o último se parte)
        for fp in self.flat:
            if fp.get('hide'):                    # o castelo do Ritual da Forma é desenhado pelo ritual
                continue
            dist = math.hypot(fp['x'] - eye[0], fp['z'] - eye[2])
            if dist > cut or not r.visible((fp['x'], 0.0, fp['z']), fp['m'].radius * fp['s']):
                continue
            sy = fp['sy'] + (1 - fp['sy']) * rise + shake * (0.14 + 0.1 * abs(math.sin(self.t * 23 + fp['ph'])))
            M = cg.T3(fp['x'], 0, fp['z']) @ cg.Ry(fp['ry']) @ cg.S3(fp['s'], fp['s'] * min(1.0, sy), fp['s'])
            # esmagada, a construção é quase uma laje: a malha simplificada basta até ela se erguer
            mm = self.full(fp['m']) if rise > 0 else (fp['m'].lod or fp['m'])
            r.mesh(mm.verts, mm.faces, M, (200, 200, 200), colors=mm.cols, cull=True)
        # grama e flores perto da câmera, com as pontas balançando ao vento
        gr = self.grass_r
        if self.gpu and not self.realista:
            r.grass_draw(self.t, gr)
        for g in ([] if self.gpu else self.grass):
            if abs(g['c'][0] - eye[0]) < gr and abs(g['c'][1] - eye[2]) < gr and \
                    r.visible((g['c'][0], 0.3, g['c'][1]), 12.5):
                v = g['v'].copy()
                sway = np.sin(self.t * 2.2 + g['ph']) * 0.07
                v[g['tips'], 0] += sway
                v[g['tips'], 2] += sway * 0.6
                r.mesh(v, g['f'], None, (90, 160, 70), colors=g['col'], cull=False, light=False)
        # pás do moinho girando
        mx, mz = self.mill_pos
        hy, hz = self.mill_hub
        Mb = (cg.T3(mx, 0, mz) @ cg.Ry(30) @ cg.T3(0, hy, hz) @ cg.Rz(self.t * 40) @ cg.S3(6, 6, 6)
              @ cg.T3(0, -0.69, 0))
        bl = self.full(self.blades)
        r.mesh(bl.verts, bl.faces, Mb, (200, 200, 200), colors=bl.cols, cull=False)
        # cristais girando, cada um com um feixe de luz visível de longe
        for i, c in enumerate(self.crystals):
            if not self.got[i]:
                r.line(c + np.array([0, 1.0, 0]), c + np.array([0, 80.0, 0]), (150, 235, 255), 3)
                M = cg.T3(c[0], c[1] + 0.4 * math.sin(self.t * 2 + i), c[2]) @ cg.Ry(self.t * 90)
                cm = self.full(self.crystal_m)
                r.mesh(cm.verts, cm.faces, M @ cg.S3(3.0, 3.0, 3.0) @ cg.T3(0, -0.5, 0), (120, 225, 255),
                       colors=self.crystal_glow, light=False)        # brilha por conta própria
                r.sphere(c + np.array([0, 0.4 * math.sin(self.t * 2 + i), 0]), 0.3, (200, 245, 255), layer=1.02)
                if math.hypot(c[0] - eye[0], c[2] - eye[2]) < 80:
                    self.draw_shards(r, c, self.shards[i], (120, 225, 255), self.crystal_glow, False)
                    self.crystal_fx[i].draw(r)
        self.pollen.draw(r)
        self.draw_volumar(r, eye)
        # Vorax 3D: pose da animação esquelética, interpolada entre dois quadros-chave
        if self.dragon is not None:
            d = self.dragon
            v, faces, cols = self.vorax.pose(self.vorax_lv, d['anim'], d['at'], loop=d['anim'] != 'Death')
            Md = self.dragon_matrix(d)
            if d['flash'] > 0:
                if self.vorax_lv not in self._flash_cols:
                    self._flash_cols[self.vorax_lv] = [(min(255, c[0] + 120), min(255, c[1] + 60), min(255, c[2] + 60))
                                                       for c in cols]
                cols = self._flash_cols[self.vorax_lv]
            if not (self.seal_t is not None and self.seal_t > 3.2):
                r.mesh(v, faces, Md, (90, 60, 50), colors=cols, cull=True)
            if self.state == 'battle':            # o último cristal pulsa no peito de Vorax
                hv = self.vorax.pose('hi', d['anim'], d['at'])[0][self.vorax_heart]
                heart = (Md @ np.append(hv, 1.0))[:3]
                r.sphere(heart, 0.5 + 0.14 * math.sin(self.t * 7), (130, 235, 255), layer=1.02)
            sh = self.shadow_box
            if self.seal_t is None:
                r.mesh(sh[0], sh[1], cg.T3(d['p'][0], 0.07, d['p'][2]) @ cg.Ry(d['yaw'] + 90), (52, 92, 46),
                       layer=0.6, light=False)
        self.draw_decor(r, eye)
        if self.state != 'limbo':
            self.draw_portal_limiar(r, eye)
        self.draw_restore(r, eye)
        if self.portal is not None and self.state == 'restore':
            self.portal.draw(r, MDL.load('rocks'))
        for b in self.bolts:
            r.sphere(b['p'], 0.22, (140, 220, 255))
        for fb in self.fires:
            r.sphere(fb['p'], 0.9 if fb.get('splash') else 0.6, (255, 120, 30))
        self.draw_spells(r)
        self.draw_cut_fx(r)
        self.draw_seal(r)
        self.draw_hazards(r)
        self.draw_lineu(r)
        try:
            r.render(surf)
        except Exception as e:                   # falha da GPU no meio do jogo: segue no software
            if not self.gpu:
                raise
            self.fallback_software(e)
        if uw:
            r = self.r
            r.fog_color, r.fog_start, r.fog_end, r.fog_max = fog_saved
            tint = pygame.Surface(VIEW.size, pygame.SRCALPHA)
            tint.fill((20, 90, 110, 85))
            surf.blit(tint, VIEW.topleft)
        self.draw_labels(surf)
        if self.state == 'limbo':
            self.draw_vision(surf)
        if self.ritual is not None:
            self.ritual.draw_ui(surf)
        if self.dragon is not None and self.dragon['flash'] > 0:
            fl = pygame.Surface(VIEW.size, pygame.SRCALPHA)
            fl.fill((255, 255, 255, 30))
            surf.blit(fl, VIEW.topleft)
        self.draw_hud(surf)
        self.draw_flash(surf)

    def draw_hazards(self, r):
        """Chão em chamas (disco brasa que pulsa e escurece no fim) e alvos dos meteoros: um anel fixo do
        tamanho da explosão e outro que fecha até ele - quando os dois se encontram, o meteoro cai."""
        dv, df = self.disc
        for bn in self.burns:
            k = min(1.0, bn['t'] / 0.6) * (0.85 + 0.15 * math.sin(self.t * 11 + bn['p'][0]))
            col = (int(70 + 170 * k), int(30 + 70 * k), int(12 + 8 * k))
            M = cg.T3(bn['p'][0], bn['p'][1] + 0.06, bn['p'][2]) @ cg.S3(bn['r'], 1, bn['r'])
            r.mesh(dv, df, M, col, light=False, cull=False, layer=0.62)
        for w in self.warns:
            u = 1 - w['t'] / w['max']
            c = w['p'] + np.array([0, 0.12, 0])
            for rad, col in ((2.8, (255, 60, 40)), (2.8 + 6.0 * (1 - u), (255, 190, 60))):
                pts = [c + np.array([rad * math.cos(a), 0, rad * math.sin(a)])
                       for a in np.linspace(0, 2 * math.pi, 25)]
                for a, b in zip(pts, pts[1:]):
                    r.line(a, b, col, 3)

    def draw_restore(self, r, eye):
        """Altares, obelisco, marca, fogo de Vorax, sombras planares e o que o ritual aberto desenhar."""
        if self.shadow_mesh is not None and not self.realista:
            v, fs = self.shadow_mesh
            r.mesh(v, fs, None, (34, 62, 30), layer=0.42, light=False, cull=False)
        r.mesh(self.obelisk_mesh[0], self.obelisk_mesh[1], cg.T3(*self.obelisk_pos), (196, 190, 176),
               colors=self.obelisk_cols)
        self.draw_villagers(r, eye)
        if self.state == 'epilogue':
            for em in self.fireworks:
                em.draw(r)
        if self.state not in ('restore', 'epilogue', 'limbo'):
            return
        if self.state == 'limbo':
            # visão de um ritual a partir do Limbo: o mundo real ainda tem o fogo de Vorax e o que o
            # ritual desenha (o castelo de Bézia, o jato de Origo...) - sem os círculos dos santuários antigos
            if self.ritual is not None and self.ritual.key == 'luz':
                r.mesh(self.ring_mesh[0], self.ring_mesh[1], cg.T3(self.marker[0], 0.05, self.marker[2]),
                       (250, 210, 90), layer=0.6, light=False)
        else:
            r.mesh(self.ring_mesh[0], self.ring_mesh[1], cg.T3(self.marker[0], 0.05, self.marker[2]),
                   (250, 210, 90), layer=0.6, light=False)
        for f in self.vfires:
            if math.hypot(f['p'][0] - eye[0], f['p'][2] - eye[2]) < 90:
                for em in f['em']:
                    em.draw(r)
        if self.ritual is not None:
            self.ritual.draw_world(r)

    def draw_labels(self, surf):
        """Nomes dos reinos achatados flutuando sobre eles (projeção de um ponto 3D)."""
        if self.cut is not None:
            return
        for kg in self.kingdoms:
            x, z = kg['c']
            dist = math.hypot(x - self.pos[0], z - self.pos[2])
            if dist > 34:
                continue
            p = np.append(np.array([x, 3.0, z]), 1) @ self.r.V.T
            if p[2] > -1:
                continue
            s = self.r._to_screen(p[None, :3])[0]
            if VIEW.collidepoint(s):
                name = kg['name'].replace('achatado)', 'restaurado)').replace('achatada)', 'restaurada)') \
                    if self.flat_height()[0] > 0.5 else kg['name']
                text(surf, name, (s[0], s[1]), 18, (255, 240, 200), center=True)

    def draw_hud(self, surf):
        if self.cut is not None:                  # cutscene: faixas pretas de cinema, sem HUD
            bar = int(VIEW.h * 0.11)
            pygame.draw.rect(surf, (0, 0, 0), (0, VIEW.y, W, bar))
            pygame.draw.rect(surf, (0, 0, 0), (0, VIEW.bottom - bar, W, bar))
            return
        if self.seal_ready():
            k = 0.6 + 0.4 * math.sin(self.t * 5)
            text(surf, 'E  -  SELAR VORAX NO ÚLTIMO CRISTAL', (W // 2, VIEW.bottom - 90), 24,
                 tuple(int(v * k + 255 * (1 - k)) for v in C['gold']), center=True)
        if self.third != 2:                       # na câmera de frente a mira cairia em cima do próprio Lineu
            cx, cy = VIEW.center
            pygame.draw.circle(surf, (255, 255, 255), (cx, cy), 10, 1)
            pygame.draw.line(surf, (255, 255, 255), (cx - 16, cy), (cx - 5, cy))
            pygame.draw.line(surf, (255, 255, 255), (cx + 5, cy), (cx + 16, cy))
            pygame.draw.line(surf, (255, 255, 255), (cx, cy - 16), (cx, cy - 5))
            pygame.draw.line(surf, (255, 255, 255), (cx, cy + 5), (cx, cy + 16))
        if self.hurt > 0:
            s = pygame.Surface(VIEW.size, pygame.SRCALPHA)
            s.fill((255, 40, 20, int(160 * self.hurt)))
            surf.blit(s, VIEW.topleft)
        gems = [(120, 220, 255) if g else (60, 60, 80) for g in self.got]
        if self.state != 'explore':               # o quarto cristal só aparece quando é revelado
            k = 0.5 + 0.5 * math.sin(self.t * 6)
            gems.append((120, 220, 255) if self.state in ('won', 'restore', 'epilogue') else (int(150 + 100 * k), 40, int(70 + 50 * k)))
        for i, col in enumerate(gems):
            x = 24 + i * 34
            pygame.draw.polygon(surf, col, [(x, 56), (x + 10, 70), (x, 84), (x - 10, 70)])
            pygame.draw.polygon(surf, (255, 255, 255), [(x, 56), (x + 10, 70), (x, 84), (x - 10, 70)], 1)
        for i in range(3):
            col = (230, 50, 60) if i < self.hearts else (60, 40, 40)
            x, y = 24 + i * 34, 100
            pygame.draw.circle(surf, col, (x - 5, y), 7)
            pygame.draw.circle(surf, col, (x + 5, y), 7)
            pygame.draw.polygon(surf, col, [(x - 12, y + 2), (x + 12, y + 2), (x, y + 16)])
        if self.dragon is not None and self.state == 'battle':
            d = self.dragon
            bw = 420
            r = pygame.Rect(W // 2 - bw // 2, 56, bw, 18)
            pygame.draw.rect(surf, (30, 10, 10), r, border_radius=4)
            pygame.draw.rect(surf, (200, 40, 40), (r.x, r.y, int(bw * d['hp'] / d['max']), r.h), border_radius=4)
            pygame.draw.rect(surf, C['gold'], r, 2, border_radius=4)
            text(surf, 'VORAX, O ÚLTIMO CRISTAL', (W // 2, 80), 18, C['gold'], center=True)
        elif self.state == 'epilogue' and self.end_t is None:
            text(surf, 'Planícia restaurada! Passeie e converse com os planicianos (E)', (W // 2 - 60, 56), 19,
                 C['parch'], center=True)
            text(surf, 'Para encerrar a jornada, fale com Volumar na praça', (W // 2 - 60, 80), 16, C['dim'], center=True)
            v = self.near_villager()
            dv = math.hypot(v['x'] - self.pos[0], v['z'] - self.pos[2]) if v else 1e9
            dw = math.hypot(self.volumar_pos[0] - self.pos[0], self.volumar_pos[2] - self.pos[2])
            if self.near_volumar() and dw <= dv and not (self.dialog and self.dialog.active):
                text(surf, '[E] Encerrar a jornada com Volumar', (W // 2, VIEW.centery + 60), 22, C['gold'], center=True)
            elif v is not None and not (self.dialog and self.dialog.active):
                text(surf, f'[E] Conversar com {self.near_villager()["name"]}', (W // 2, VIEW.centery + 60), 22,
                     C['gold'], center=True)
        elif self.state == 'restore' and self.ritual is None and self.portal is not None:
            text(surf, 'Entre no portal para o Limbo', (W // 2, 56), 20, C['parch'], center=True)
        elif self.state == 'limbo' and self.ritual is None:
            n = len(self.restored)
            st = '  '.join(f'{g["god"]} {"(desperta)" if g["key"] in self.restored else "(...)"}' for g in LB.GODS)
            text(surf, f'Limbo - armas despertas: {n}/5', (W // 2, 50), 20, C['parch'], center=True)
            text(surf, st, (W // 2, 74), 15, C['dim'], center=True)
            busy = self.dialog and self.dialog.active
            k = self.limbo.near_altar(self.pos)
            msg = None
            if self.limbo.near_book(self.pos) and not self.limbo.book:
                msg = '[E] Ler "A Arte dos Geômetras"'
            elif k is not None and not self.limbo.book:
                msg = f'[E] Tocar a arma de {LB.BY_KEY[k]["god"]}'
            elif k is not None and k not in self.restored:
                g = LB.BY_KEY[k]
                msg = f'[E] Altar de {g["god"]}: {g["arma"]} ({g["topic"]})'
            elif self.limbo.portal_back is not None:
                msg = 'O portal de volta está aberto na borda sul da ilha'
            if msg and not busy:
                text(surf, msg, (W // 2, VIEW.centery + 60), 22, C['gold'], center=True)
        elif self.state == 'explore':
            text(surf, f'Absorva os Cristais Dimensionais para desfazer o feitiço ({sum(self.got)}/3) - siga os feixes de luz',
                 (W // 2, 56), 20, C['parch'], center=True)
        if self.ritual is None and self.state != 'limbo':
            self.draw_minimap(surf)
        if not self.game.driver and self.ritual is None:
            tip = 'Mouse: olhar   W/A/S/D: andar   Clique: raio   ESPAÇO: pular   CTRL: agachar   V: câmera   M: soltar mouse' if self._grabbed else \
                'Mouse solto - clique na tela ou aperte M para controlar a câmera com o mouse'
            text(surf, tip, (W - 14, H - 26), 15, C['parch'], kind='mono', right=True)
        if self.end_t is not None:
            self.draw_end(surf)
            return
        if self.show_cam and self.ritual is None:
            r = pygame.Rect(14, H - 176, 420, 162)
            panel(surf, r, alpha=200)
            f = self.forward()
            c = self.pos + f
            text(surf, 'Câmera virtual - lookAt(eye, center, up)', (r.x + 14, r.y + 10), 17, C['gold'])
            text(surf, f'eye    = ({self.pos[0]:6.1f}, {self.pos[1]:5.2f}, {self.pos[2]:6.1f})', (r.x + 14, r.y + 38), 16, C['text'], kind='mono')
            text(surf, f'center = ({c[0]:6.1f}, {c[1]:5.2f}, {c[2]:6.1f})', (r.x + 14, r.y + 60), 16, C['text'], kind='mono')
            text(surf, 'up     = (   0.0,  1.00,    0.0)', (r.x + 14, r.y + 82), 16, C['text'], kind='mono')
            text(surf, f'FOV = {self.r.fov:.0f}°  near = {self.r.near}  far = {self.r.far:.0f}', (r.x + 14, r.y + 104), 16, C['parch'], kind='mono')
            text(surf, f'faces: {self.r.stats["faces"]}  desenhadas: {self.r.stats["drawn"]}', (r.x + 14, r.y + 126), 15, C['dim'], kind='mono')

    def draw_end(self, surf):
        k = min(1.0, (self.t - self.end_t) / 1.5)
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, int(150 * k)))
        surf.blit(s, (0, 0))
        text(surf, 'FIM', (W // 2, 170), 96, C['gold'], center=True)
        text(surf, 'Sir Lineu transcendeu para a Terceira Dimensão.', (W // 2, 265), 30, C['parch'], center=True)
        msg = ('Conceitos aplicados: rasterização, modelos de cor, chroma key, transformações homogêneas, sistemas de '
               'coordenadas, curvas de Bézier, projeções, superfícies de revolução, câmera virtual, modificadores, '
               'sistemas de partículas, iluminação de Phong e sombras.')
        text_block(surf, msg, (W // 2 - 430, 320, 860, 200), 20, C['text'], kind='serif')
        if self.t - self.end_t > 2.0:
            text(surf, 'Obrigado por jogar!  Pressione qualquer tecla para voltar ao menu', (W // 2, H - 70), 18,
                 C['dim'], center=True)

    def draw_minimap(self, surf):
        r = pygame.Rect(W - 194, 50, 180, 180)
        panel(surf, r, alpha=238, radius=6)
        win = (WORLD[1], WORLD[0], WORLD[2], WORLD[3])     # x invertido: visto de cima
        vp = (r.x + 8, r.y + 8, r.w - 16, r.h - 16)

        def m(x, z):
            p = cg.sru_to_srd(x, z, win, vp)
            return (int(p[0]), int(p[1]))
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(vp))
        for cx, cz, ax, az in LAKES:
            p0, p1 = m(cx + ax, cz + az), m(cx - ax, cz - az)
            pygame.draw.ellipse(surf, (70, 130, 200), pygame.Rect(min(p0[0], p1[0]), min(p0[1], p1[1]),
                                                                  abs(p1[0] - p0[0]), abs(p1[1] - p0[1])))
        for kg in self.kingdoms:
            a, b = m(kg['o'][0] + kg['w'], kg['o'][2] + kg['h']), m(kg['o'][0], kg['o'][2])
            pygame.draw.rect(surf, (200, 170, 110), pygame.Rect(a, (b[0] - a[0], b[1] - a[1])), 1)
        cr = pygame.Rect(0, 0, 14, 14)
        cr.center = m(CASTLE[0], CASTLE[2])
        pygame.draw.rect(surf, (150, 146, 140), cr)
        for x, z in self.trees:
            surf.set_at(m(x, z), (70, 150, 80))
        for i, c in enumerate(self.crystals):
            if not self.got[i]:
                pygame.draw.circle(surf, (120, 220, 255), m(c[0], c[2]), 4 + int(1.5 * math.sin(self.t * 5)))
                pygame.draw.circle(surf, (255, 255, 255), m(c[0], c[2]), 2)
        if self.dragon is not None and self.state == 'battle':
            pygame.draw.circle(surf, (220, 50, 40), m(self.dragon['p'][0], self.dragon['p'][2]), 6)
        if self.state == 'epilogue':
            pygame.draw.circle(surf, (200, 140, 255), m(self.volumar_pos[0], self.volumar_pos[2]), 4)
        if self.state == 'restore':
            if self.portal is not None:
                pygame.draw.circle(surf, (200, 140, 255), m(self.portal.p[0], self.portal.p[2]),
                                   5 + int(2 * (math.sin(self.t * 4) > 0)))
            for f in self.vfires:
                if f['hp'] > 0:
                    pygame.draw.circle(surf, (250, 120, 40), m(f['p'][0], f['p'][2]), 3)
        p = m(self.pos[0], self.pos[2])
        y = math.radians(self.yaw)
        tip = (p[0] - 10 * math.sin(y), p[1] - 10 * math.cos(y))
        pygame.draw.line(surf, C['gold'], p, tip, 2)
        pygame.draw.circle(surf, C['gold'], p, 4)
        surf.set_clip(clip)


def seg_dist(p, a, b):
    """Distância do ponto p ao segmento ab: projeta p na reta (t = (p-a)·(b-a)/|b-a|²) e limita t a [0, 1]."""
    ab = b - a
    t = max(0.0, min(1.0, float(np.dot(p - a, ab)) / max(float(np.dot(ab, ab)), 1e-9)))
    return float(np.linalg.norm(p - (a + ab * t)))


def nang(a):
    return (a + 180) % 360 - 180
