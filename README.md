# TRANSCENDÊNCIA — A Lenda do Cavaleiro Plano

Trabalho final de **Computação Gráfica** — CEFET-MG (Prof. Dr. Raulivan Rodrigo).
Jogo em **Python + pygame**. Para passar de cada fase, o jogador precisa aplicar um conceito da disciplina.

## Enredo

No Reino de **Planícia**, tudo é plano: um mundo de pixels sem cor. Sir **Lineu**, um cavaleiro 2D, recebe uma
mensagem de **Volumar, o Arquimago Volumétrico**, um ser da Terceira Dimensão. Volumar conta que **Vorax, o Dragão
Achatador**, esmagou Planícia até restarem só pixels e agora quer achatar também o mundo 3D. Para enfrentá-lo, Lineu
precisa dominar as "Artes dos Geômetras" e **transcender para o 3D**.

O **prólogo é jogável**: Lineu anda pelo vilarejo monocromático com as setas (o cenário rola com uma câmera 2D),
conversa com os aldeões, recebe do Capitão Ortogonal a missão de patrulhar os arredores e, ao começar a questionar o
próprio mundo, recebe a visita de Volumar.

O mundo vai ficando mais robusto a cada fase: começa numa grade monocromática de fósforo verde, ganha cores,
texturas, formas, curvas, profundidade e termina num mundo 3D renderizado em tempo real.

## Fases e conceitos

| Fase | Cenário | Conceito aplicado | O que o jogador faz |
|---|---|---|---|
| I | O Mundo de Pixels | **Rasterização**: Bresenham e Ponto Médio | Constrói pontes com retas de Bresenham, com no máximo 45° e desviando de pixels corrompidos; abre um portal escolhendo o raio da circunferência |
| II | O Vale das Cores | **RGB** (aditivo), **CMYK** (subtrativo), **Alpha** | Mistura luz RGB, reproduz um estandarte com tintas CMYK e acerta a opacidade de uma ponte espectral (C = αF + (1-α)B) |
| III | O Véu Esmeralda | **Chroma key** | Escolhe a cor-chave com um conta-gotas e ajusta a tolerância para remover o véu sem apagar a floresta verde |
| IV | A Fortaleza das Matrizes | **Transformações 2D** em **coordenadas homogêneas** | Compõe matrizes 3x3 (translação, escala, rotação, reflexão, cisalhamento, escala e rotação em torno de um ponto) para encaixar a chave em 5 fechaduras |
| V | O Mapa do Cartógrafo | **SRU → SRN → SRD** (window/viewport) | Mira uma catapulta convertendo km em pixels; na rodada noturna, digita xd e yd calculados |
| VI | A Torre das Curvas | **Curvas de Bézier** / De Casteljau | Arrasta pontos de controle para guiar uma bola de fogo pelos anéis, desviando dos pilares (quadrática e cúbicas) |
| VII | O Limiar da Profundidade | **Projeções** ortográfica e perspectiva | Gira objetos 3D até a projeção coincidir com a fechadura (quadrado, hexágono do cubo, triângulo, túnel em perspectiva) |
| VIII | A Forja da Revolução | **Superfícies de revolução** e **malhas** | Modela o perfil (Bézier) de um elmo e de um cálice; a forja gira o perfil e gera a malha 3D |
| IX | Transcendência | **Câmera virtual** (lookAt), **pipeline 3D**, **modelos OBJ**, **mapeamento de textura** | Explora em primeira pessoa um mundo 3D (castelo, moinho, lagos, florestas, montanhas) e os sete reinos que o Feitiço Dimensional de Vorax achatou, onde os planicianos ainda andam desenhados no chão; absorve os 3 Cristais Dimensionais que selam o feitiço, descobre que o quarto cristal é o próprio Vorax e o derrota em 3D. Sela Vorax num cristal e, no **Limbo dos deuses**, desperta as cinco armas divinas com cinco rituais: **Sistemas de Partículas** (aula 25), **Raios e reflexão**, **Modelos de cor RGB/HSV**, **Modificadores** (aula 24) e **Iluminação e Sombra** (aula 26) |

Em todas as fases, **H** abre o "Pergaminho do Conhecimento", com a teoria e as fórmulas do conceito.

### O Limbo dos deuses (fim da Fase IX)

Selado Vorax, o espírito de Volumar percebe a verdade: **um deus antigo não pode morrer**. Cada um é a própria Arte em
pessoa, e matá-lo apagaria a Arte do mundo (e o mundo com ela). Vorax sabia disso: ele **selou** os outros quatro
deuses e tomou as Artes deles para si. Agora, com ele também selado, as cinco Artes ficaram sem dono e Planícia entra
em caos: os reinos continuam esmagados, o fogo de Vorax queima a Fazenda Plana, o Sol se apaga, as cores desbotam e
as estradas somem. Antes de cair, **Origo** escondeu as armas dos deuses no **Limbo**. Um portal se abre ao lado do
cristal de Vorax e Sir Lineu atravessa sozinho: Volumar, sem corpo, se perderia entre os mundos.

O Limbo é uma ilha flutuante num céu estrelado, cercada de rochas que orbitam. No chão brilha o **pentagrama do
prólogo**; em cada ponta, o altar de um deus com sua arma flutuando (na mesma ordem do prólogo). Lineu tenta pegar uma
arma e é repelido: só o sangue divino as empunha. No centro, um **sexto altar quebrado** guarda o livro **"A Arte dos
Geômetras"**, com o pentagrama nas páginas. Ao tocá-lo, Lineu reconhece as cinco Artes: ele as aprendeu na jornada.
É o Geômetra da profecia, e as armas passam a responder a ele.

Cada altar abre o ritual da sua Arte como uma **visão do mundo real**: a câmera atravessa o altar até Planícia (com as
bordas da tela em roxo) e o efeito acontece lá. A cada ritual, a arma desperta e lança um feixe de luz para o céu do
Limbo. Com as cinco despertas, um portal leva Lineu de volta.

| Deus e arma | Conceito | O que o jogador faz |
|---|---|---|
| **Origo** (Ponto) - Cajado da Centelha | **Sistemas de partículas** (aula 25): emissor, tempo de vida, p(t) = p₀ + v₀t + ½gt², Euler semi-implícito | Configura um jato d'água (elevação, velocidade inicial, tempo de vida e taxa de emissão) para a parábola alcançar cada um dos três focos de fogo; com tempo de vida menor que o tempo de voo, as gotas morrem no ar |
| **Lineia** (Reta) - Arco do Horizonte | **Raios**: P(t) = O + t·d, interseção raio-segmento (regra de Cramer) e raio-círculo, **reflexão** r = d − 2(d·n)n | Gira a mira do arco e os espelhos até o raio chegar ao cristal-alvo contornando as paredes (duas fases, com um e dois espelhos); a flecha percorre o caminho. As estradas de Planícia voltam |
| **Croma** (Cor) - Pincel e Prisma | **Modelos de cor**: RGB aditivo e **HSV**, com a conversão HSV → RGB | Os três pigmentos perdidos estão em HSV; o jogador mistura a luz no prisma (R, G, B) até cada um igualar o alvo. A cada pigmento o mundo recupera um terço da cor |
| **Bézia** (Curva) - Adaga Dupla Curva | **Modificadores** (aula 24): Squeeze/Stretch, Skew, Taper, Bend | O feitiço é uma pilha Taper → Skew → Squeeze aplicada ao Castelo de Planícia. O jogador monta a pilha de inversos **na ordem contrária**; na ordem errada a forma não volta. Quando o castelo volta, todos os reinos se erguem |
| **Lúmen** (Luz) - Espada Solar | **Iluminação de Phong** e **sombra planar** (aula 26) | Ajusta Ka, Kd, Ks e o brilho n até a esfera igualar o Cristal Solar; depois move o Sol até a sombra do obelisco, Pₛ = P − (P_y/L_y)·L, tocar a marca dourada. O mundo ganha brilho especular e sombras |

O mundo cinza é a soma de duas faltas: metade é a falta de Sol (desfeita por Lúmen) e metade a falta de cor (desfeita
por Croma, um terço por pigmento).

Quando o ritual de Bézia ergue os reinos, os planicianos 2D ganham corpo: **aldeões 3D animados** (andar, parado
e aceno, com animação esquelética pré-calculada pela `tools/bake_gltf.py`) passeiam pelos reinos restaurados,
param e acenam quando Sir Lineu se aproxima e conversam com **E**.

Na Fase IX o jogador tem **corpo**: Sir Lineu 3D, modelado no Blender por script (`tools/lineu_blender/modelo.py`:
armadura de placas, tabardo azul com o losango dourado de Planícia, cinto e espada, como no sprite do prólogo), com
esqueleto de 17 ossos e animações (parado, andando, correndo, lançando o raio e nadando) pré-calculadas por
`tools/bake_lineu.py`. Em primeira pessoa, as manoplas aparecem no canto da tela balançando com a passada e se
estendem ao lançar o raio (que sai da mão); olhando para baixo aparecem o cinto, a espada e as pernas. A câmera
**balança com os passos** (desce quando o pé toca o chão, oscila de lado e rola um pouco), e o som do passo sai no
mesmo instante. **ESPAÇO** pula (uma parábola com gravidade; a câmera afunda na aterrissagem), **CTRL** agacha (no fundo dos lagos o
CTRL continua mergulhando) e o raio sai com o clique esquerdo. **V** troca a câmera: terceira pessoa pelas costas, terceira pessoa de frente (vendo o rosto de Lineu) e de volta à primeira pessoa.

Atrás de Lineu, onde ele chega ao 3D, fica o **Portal do Limiar**: o portal amarelo da tela de carregamento, agora no mundo.
São colunas do templo do Limbo sobre degraus gastos com musgo, com a luz do vão girando num redemoinho e pedras que boiam
e giram em volta. Quando as cinco Artes voltam do Limbo, ele aparece **transcendido**: mármore claro com frisos de ouro,
frontão com o pentagrama, runas acesas nas cores dos deuses, luz branco-dourada e cristais orbitando. Modelado em
`tools/portal_blender/portal.py` e levado ao jogo por `tools/bake_portal_blender.py`.

Na Planícia transcendida, a grade levadiça do castelo de Volumar **sobe** (`castle_big_aberto`) e o jogador entra
pelo portão até o pátio, onde ficam as **estátuas dos três criadores**: Adrian, João Francisco e Matheus, de corpo
inteiro sobre plintos com os nomes. Cada rosto foi medido das fotos de referência (marcos faciais do MediaPipe,
ajustados sobre uma cabeça base por RBF) e esculpido no Blender por script, com cabelo, barba, óculos e roupas
próprios (`tools/guardioes_blender/`). No pátio, a colisão passa a ser parede por parede.

De volta a Planícia não há cena final passiva: Sir Lineu fica **livre para passear** pelo mundo 3D restaurado,
com fogos de artifício (partículas) sobre o castelo. Quando o jogador quiser encerrar, fala com o espírito de Volumar
na Praça do Castelo e o "FIM" aparece sobre o próprio mundo 3D.

## Como executar

**Executável (Windows)**: baixe `Transcendencia-v1.0-Windows.zip` na página de Releases do repositório, extraia e
abra `Transcendencia.exe` (o ícone é a logo do jogo). Não precisa instalar Python. Se algo der errado, o erro fica
em `erro.log`, ao lado do executável.

A partir do código:

```bash
pip install pygame numpy
python main.py
```

Opcional, para a **renderização acelerada da Fase IX** (ver abaixo): `pip install -r requirements-gpu.txt`.

O jogo abre em **tela cheia** (a imagem de 1280x720 é ampliada para o monitor): **F11** ou **Alt+Enter** alternam
para janela, e `python main.py --janela` já abre em janela. Ao iniciar, antes da janela do jogo, a logo (o elmo do
Cavaleiro Plano) surge sozinha flutuando sobre a área de trabalho, sem janela nem fundo, e some
(`engine/splash.py`: janela em camadas do Windows com alfa por pixel); depois vem a tela de carregamento.

Para ir direto a uma fase (útil na apresentação): `python main.py 7`.

Para gerar o executável: `pip install "pyinstaller>=6" moderngl PyOpenGL` e `python -m PyInstaller
transcendencia.spec --noconfirm` (sai em `dist/Transcendencia/`). A logo sem fundo é gerada por
`tools/recortar_logo.py` a partir de `assets/sprites/src/logo.jpeg`.

**Abertura "A Lenda"**: ao iniciar, um pergaminho em sépia conta o que aconteceu antes do jogo: os cinco deuses
antigos e suas Artes (Origo/Ponto, Lineia/Reta, Croma/Cor, Bézia/Curva e Lúmen/Luz), a revolta de Lúmen, o castigo
que o transformou no dragão Vorax, a vingança contra os outros quatro, o achatamento de Planícia e a profecia do Cavaleiro
Plano. A narração pode ser gravada em `assets/voz/` (veja `ROTEIRO_ABERTURA.md`). Tudo é
desenhado na hora: pinceladas são curvas de Bézier com espessura variável, o reino é o pipeline 3D com névoa
branca e contorno de tinta, e um pós-processamento multiplica a luminância por uma rampa de tinta sobre um papel
procedural. O Vorax é pintado a pincel a partir da própria ilustração do jogo (`engine/ink.py`: contorno por
marching squares, simplificação de Douglas-Peucker e suavização de Chaikin) e, no achatamento, o modelo 3D da
Fase IX atravessa o reino. ESPAÇO, ESC ou clique pulam; `python main.py --sem-abertura` vai direto ao menu.

**Créditos finais "Os Cinco Tecelões"**: depois da última conversa com Volumar, os créditos rolam no mesmo
pergaminho da abertura. Em cada painel um dos deuses antigos nasce em traço de tinta sépia, recebe a aguada e
depois a cor, e faz o gesto com que criou o mundo: Origo solta centelhas que viram estrelas, Lineia dispara o
Arco do Horizonte, Croma abre o espectro com o Prisma e pinta o chão, Bézia gira a Adaga Dupla Curva deixando
curvas de Bézier, e Lúmen acende o sol da Espada Solar e dá volume ao mundo (a sombra dele tem asas de dragão).
Os deuses e as armas seguem a ideia e os esboços originais de Matheus Emanuel (ficha em `design/deuses_design.html`)
e são caminhos de Bézier cúbicas animados por matrizes homogêneas (`scenes/creditos.py`). A música dos créditos
é lida de `assets/music/creditos.ogg` (ou `.mp3`/`.wav`); sem o arquivo, toca a trilha da abertura.

**Planícia transcendida**: quando Lineu volta do Limbo, com as cinco Artes de volta ao mundo, a Fase IX ganha uma camada
a mais de realidade (só na renderização pela GPU): árvores, arbustos e um tapete de grama, flores e samambaias do
Stylized Nature MegaKit, com folhagem texturizada recortada por alfa, balançando ao vento no vertex shader e desenhados
por instanciamento; sombras por **shadow mapping** (mapa de profundidade visto do Sol, com PCF); **reflexão planar** do
mundo nos lagos; **céu em panorama** equirretangular (a direção de cada pixel vem da inversa de P·V); **chão com
textura de detalhe** (relevo de uma foto em duas escalas + ruído de valor na cor); **iluminação hemisférica** (luz do céu e do chão + Sol quente); **oclusão de ambiente** em tela (SSAO,
mais a oclusão por vértice dos modelos) e **pós-processamento** num quadro em ponto flutuante (brilho/bloom com borrão
gaussiano separável, curva de tons ACES, saturação, correção de cor quente, vinheta e suavização de bordas). Em *Configurações → Renderização* ela
pode ser Automática (só em placa de vídeo dedicada), Ligada ou Desligada. O fundo do menu depois do fim também usa.

**Áudio**: em *Menu → Configurações → Áudio* há volumes separados (geral, música, efeitos, ambiente) e o botão de
mudo (F2 em qualquer tela); tudo fica salvo em `save.json`.

**Qualidade gráfica**: em *Menu → Configurações* o jogador escolhe gráficos **Simplificados** (malhas reduzidas,
mais FPS) ou **Bonitos** (malhas completas, detalhe alto até longe, luz hemisférica e bordas suavizadas). O painel
mostra o Vorax animado nas duas qualidades lado a lado. A escolha fica gravada em `save.json` e vale para as cenas
3D (Fases VIII e IX e o final).

**Renderização da Fase IX**: em *Menu → Configurações → Renderização* o jogador escolhe **Software (CPU)** ou
**Acelerada (GPU)**, e a suavização de bordas (desligada, MSAA 2x ou 4x). A acelerada usa o ModernGL e o PyOpenGL
(`requirements-gpu.txt`); se eles não estiverem instalados, ou se o computador não tiver OpenGL 3.3, a fase usa o
renderizador por software sozinha e avisa na tela. Se a GPU falhar no meio do jogo, a fase também troca para o
software sem perder o estado. As demais cenas usam sempre o renderizador por software.

**Modo demonstração** (o jogo se joga sozinho, do menu ao final, com cursor e legendas explicando cada passo):

```bash
python main.py --demo
```

ESC encerra a demonstração.

### Controles gerais
- **Prólogo**: SETAS andam, ESPAÇO pula, E conversa com os aldeões
- **Fase IX**: depois de derrotar Vorax, **E** o sela no último cristal; o MOUSE gira a câmera (fica capturado durante o jogo; M solta/prende), W/A/S/D andam (SHIFT corre), **ESPAÇO** pula, **CTRL** agacha, o clique lança raios, **V** troca a câmera (1ª pessoa, 3ª pelas costas, 3ª de frente), RODA altera o FOV; nos lagos dá para nadar e **CTRL** mergulha; entre no portal para o Limbo; lá, **E** toca as armas, lê o livro e abre o ritual do altar próximo, e **ESC** fecha o ritual; **E** também conversa com os aldeões e, no passeio final, com Volumar (encerra a jornada)
- **ESPAÇO / ENTER / clique**: avança os diálogos (TAB pula o diálogo)
- **H**: pergaminho com o conceito da fase
- **F5**: reinicia a fase
- **ESC**: pausa o jogo (continuar, reiniciar a fase ou voltar ao menu); com o pergaminho ou um ritual aberto, ESC só fecha
- **F2**: liga/desliga o som
- **F3**: mostra o FPS
- **F9**: pula a fase atual (atalho para a apresentação)

Os controles específicos de cada fase aparecem na parte inferior da tela.

## Implementação (tudo feito do zero)

Os algoritmos estão em `engine/cg.py`. O pygame é usado apenas para abrir a janela, ler a entrada e pintar
pixels/polígonos.

- `bresenham`, `midpoint_circle`: rasterização apenas com inteiros
- `cmyk_to_rgb`, `rgb_to_cmyk`, `alpha_blend`, `chroma_key` (vetorizado com numpy)
- `T2, S2, R2, Ref2, Sh2, apply2`: matrizes homogêneas 3x3
- `sru_to_srn`, `srn_to_srd`, `srd_to_sru`: window/viewport com inversão do eixo Y
- `de_casteljau`, `bezier`, `bernstein_cubic`
- `T3, S3, Rx, Ry, Rz, look_at, perspective, ortho`: matrizes 4x4, câmera e projeções
- `revolution`, `box`, `cylinder`, `cone`, `octahedron`: modelagem por malhas

`engine/render3d.py` é um **pipeline 3D em software**:
vértice (SRO) → Model → SRU → View (lookAt) → recorte no plano *near* (Sutherland–Hodgman) → Projeção →
divisão por *w* (SRN) → Viewport (SRD). A visibilidade usa *back-face culling* e o algoritmo do pintor, e a
iluminação usa Lambert com sombreamento constante e névoa. Na qualidade **Bonitos** a luz ambiente é
**hemisférica** (faces voltadas para o céu recebem mais luz que as voltadas para o chão) e as bordas dos polígonos
são suavizadas com linhas antisserrilhadas.

O pintor ordena as faces pela profundidade do **centro**, e isso falha em dois casos, tratados assim:
- **peças sobrepostas no mesmo objeto** (óculos e cabelo sobre a cabeça dos aldeões, chapéu do Volumar): esses
  objetos, de perto, são desenhados com **z-buffer** (`zbuffer_begin` /
  `zbuffer_end`). A rasterização é por varredura de linhas, vetorizada com numpy, com 1/z interpolado linearmente
  na tela (perspectiva correta) e teste de profundidade por pixel; o resultado vira uma imagem que entra na lista
  do pintor como um item só (pintor entre objetos, z-buffer dentro). Se o objeto ocupa muita tela, o z-buffer é
  calculado em resolução menor e ampliado, para não derrubar o FPS;
- **faces muito grandes** (o muro dos santuários, visto de lado, tinha o centro mais perto que as estátuas
  encostadas nele): as faces são **subdivididas** pela aresta mais longa (`model.subdivide`) até ficarem pequenas,
  e o centro de cada pedaço passa a representar bem a sua profundidade.

### Renderização híbrida da Fase IX (CPU + GPU)

Com o algoritmo do pintor, a Fase IX caía para ~13 FPS olhando para o centro do mapa, e objetos encostados em faces
grandes (velas no altar, estátuas no muro) apareciam cortados. A renderização acelerada (`engine/render_gpu.py`,
classe `GPURenderer3D`) **herda do `Renderer3D`** e mantém em Python toda a matemática da disciplina: a câmera
(`cg.look_at`), a projeção (`cg.perspective`), as matrizes de modelo, o descarte por esfera envolvente, o recorte de
linhas no plano *near* e as poses animadas. Só a etapa final muda: em vez de ordenar polígonos e pintá-los um a um,
a GPU (OpenGL 3.3, via ModernGL, num contexto fora da tela) rasteriza com **Z-buffer** e a imagem é lida direto
para a memória da janela do pygame, onde o HUD é desenhado por cima.

- **profundidade**: teste e escrita de profundidade por pixel; as "camadas" do pintor abaixo de 1 (chão, água,
  caminho, decalques, sombras) viram **deslocamento de profundidade** (*polygon offset*), para superfícies no mesmo
  plano não piscarem;
- **ordem dos passes**: céu e nuvens (sem profundidade) → malhas opacas e pixel arts recortados → contornos,
  partículas e linhas → brilhos **aditivos** (círculos mágicos: testam profundidade, não escrevem) →
  semitransparentes (halos), de trás para frente;
- **mesma iluminação**: Lambert com ambiente hemisférico, Phong especular e névoa com as fórmulas do `Renderer3D`,
  **por face**: a cor, a normal e o primeiro vértice de cada face vão para um atlas lido pelo número do triângulo
  (`gl_PrimitiveID`);
- **dados na GPU**: a geometria parada fica em buffers persistentes; as poses (aldeões, Vorax) e o castelo do ritual
  são reenviados a cada quadro; a grama balança no *vertex shader*; o que fica ~10 s sem uso é liberado;
- **remendos do pintor** (subdivisão do muro, âncoras das runas, z-buffer por objeto) ficam só no caminho de
  software.

Na Fase IX o pipeline ganhou também:
- **modelos OBJ/MTL** (representação por faces) com cor por face amostrada da textura, correção de gama e
  **simplificação por agrupamento de vértices**;
- **limpeza das malhas simplificadas** (`model.remove_debris`): a malha é separada em **partes conexas**
  (union-find) e saem os "cacos" que o agrupamento de vértices deixou nas construções - tábuas e lascas soltas,
  partes achatadas e cercas que viraram fileiras de espetos;
- **agrupamento de geometria estática** em blocos espaciais (construções, pedras, árvores e arbustos), para reduzir
  o número de chamadas;
- **simplificação por colapso de arestas com erro quádrico** (Garland & Heckbert, `model.simplify_qem`), usada nas
  árvores: ao contrário do agrupamento de vértices, preserva troncos e galhos;
- **pinheiros procedurais** (`Fase9.pine_mesh`): um perfil em zigue-zague (tronco e quatro camadas) girado em torno
  do eixo Y - uma **superfície de revolução** fechada, com as bordas das camadas deslocadas ao acaso em três
  variantes. O pinheiro baixado era feito de camadas finas que a simplificação deixava soltas no ar; nos carvalhos,
  os galhos pesam 300 vezes mais no erro quádrico, para a copa continuar presa ao tronco;
- **chafariz e braseiros** como superfícies de revolução fechadas, desenhadas só pelo lado de fora: a água faz parte
  do perfil da bacia (antes era um disco à parte e o fundo da bacia às vezes era pintado por cima dela);
- **uma malha fixa por objeto, sem troca pela distância**: versões anteriores trocavam malha completa ↔ simplificada
  ↔ *impostor* (sprite) pela distância, e as árvores e casas mudavam de forma e de tamanho enquanto o jogador
  andava. Agora cada objeto tem sempre a mesma malha; o custo fica baixo com as árvores simplificadas por erro
  quádrico (30 a 90 faces), os blocos estáticos e a névoa;
- **descarte por visibilidade (frustum culling)**: antes de transformar os vértices de um objeto, sua esfera
  envolvente é testada contra o campo de visão (`Renderer3D.visible`);
- **modelos montados de peças modulares** (`tools/bake_cenario.py`): castelo, casas, moinho, torres e poço são
  listas de peças dos kits da Kenney, cada uma posta na cena por M = T·Ry·S, soldadas, normalizadas para as
  medidas do jogo e simplificadas por erro quádrico em duas malhas: a completa (até 4x mais faces), desenhada
  quando a Fase IX roda na GPU, e a simplificada, usada pelo renderizador por software;
- **água dos lagos** calculada a cada quadro: malha polar (anéis × setores), gradiente de profundidade, normais
  perturbadas por ondas senoidais, reflexo do céu pela aproximação de **Fresnel (Schlick)**, brilho do Sol por
  **Blinn-Phong** e uma faixa de espuma pulsando na margem. Na GPU, o mesmo cálculo é feito **por pixel** num
  shader próprio (`WATER_FS` em `engine/render_gpu.py`): a normal vem da derivada de uma soma de ondas senoidais
  direcionais, com cáusticas no raso e espuma recortada por ruído;
- **som posicional**: cada chafariz, braseiro e foco de fogo é uma fonte sonora no mundo. O volume cai com a
  distância (g = 1/(1 + (d/d½)²)) e o panorama esquerda/direita vem do produto escalar da direção da fonte com o
  vetor "direita" da câmera (s = f × up, o mesmo do lookAt); fontes do mesmo tipo somam num canal do mixer;
- **efeitos nos cristais**: faíscas (partículas com empuxo e arrasto, brilho aditivo) e fragmentos em órbita,
  cada um com a matriz T(centro)·Ry(ωt + φ)·T(r, h(t), 0)·Ry(giro próprio)·S; e pólen luminoso flutuando em volta
  do jogador;
- **grama e flores procedurais** (triângulos gerados por célula do mapa), com as pontas balançando ao vento por
  deformação de vértices, e **escala não uniforme animada** nos reinos achatados (tremem a cada cristal absorvido e
  recuperam a altura quando o feitiço se desfaz);
- **recorte de polígonos 2D (Sutherland–Hodgman)** contra a viewport;
- **mapeamento de textura com perspectiva correta** por lançamento de raios (um raio por pixel cruzando o plano do
  chão), usado nos reinos 2D achatados e nas pessoas 2D, com alongamento **anamórfico** para ficarem legíveis da
  altura dos olhos;
- **animação esquelética** do Vorax: o modelo glTF tem um esqueleto e cada vértice segue até 4 ossos com pesos
  (*linear blend skinning*, v' = Σ wᵢ·Gᵢ·Bᵢ⁻¹·v). O script `tools/bake_gltf.py` lê o `.glb` do zero (JSON + buffer
  binário), percorre o grafo de cena, interpola os quadros-chave (linear e SLERP nos quatérnios), calcula o
  skinning e grava as poses em `assets/models/vorax_anim.npz`, em duas versões (malha completa e simplificada). No
  jogo, a pose é interpolada entre dois quadros (v(t) = (1-α)·A + α·B).
  Do modelo original vêm o voo e as poses em terra (parado, andando e correndo); os golpes são **animações
  sintéticas** criadas no script: sobre uma animação base, somam-se rotações a ossos específicos
  (q' = q · q(eixo, θ(t)), com envelopes suaves no tempo - sino, rampa e platô). No ar: cuspida (recua o pescoço,
  abre a mandíbula e dá o bote), sopro rasante, dano e morte. Em terra: **garras** (empina, ergue as patas e desce
  o golpe), **sopro de fogo** (puxa o ar e solta o jato com a cabeça baixa), **rugido** (abre as asas),
  **chicotada de cauda**, dano e morte. O fogo sai sempre da ponta do focinho na pose daquele instante.
- **Volumar aliado e a cutscene**: na batalha Volumar (animação esquelética) acompanha o jogador, cura o jogador e
  alterna **seis magias**, cada uma com um círculo mágico (decal aditivo girando) e partículas próprias: Esfera
  Arcana (mira à frente do alvo), Mísseis Arcanos (teleguiados: a velocidade gira aos poucos para o alvo), Pilar de
  Luz (círculo dourado sob Vorax e feixe vertical), Canhão Arcano (círculos azuis aos pés de Volumar e raio do
  cajado, acerto por distância ponto-segmento), Chuva de Estrelas (círculo roxo no céu) e Prisão de Runas (runas em
  órbita ligadas a Vorax por correntes de luz, que o imobilizam por 2 s). Quando Vorax fica furioso, uma **cutscene** com
  câmera de cinema (seis tomadas, faixas pretas, falas que congelam a cena) mostra Vorax derrubado, o selo de
  Volumar se quebrando, a revelação de que Volumar descende de Lúmen - o deus da Luz que virou Vorax -, um duelo de
  feitiços (esferas mágicas contra bolas de fogo, que se chocam no ar e no escudo) e a SUPER RAJADA que mata Volumar. Derrotado,
  Vorax é **selado** (tecla E): três círculos mágicos (decais girando em alturas diferentes) o cercam, ele encolhe
  (escala) e sobe para dentro de um cristal vermelho. Volumar volta como espírito (sem iluminação, em tons claros).
- **IA de Vorax** (máquina de estados): no ar ele circula cuspindo fogo, paira cuspindo **leques** de bolas de fogo
  (giro do vetor de velocidade em torno de y), faz **voos rasantes** soprando fogo e deixando o chão em chamas e,
  furioso (metade da vida), lança uma **chuva de meteoros** com alvos marcados no chão. Depois de alguns ataques
  aéreos ele **pousa** perto do jogador (onda de choque) e luta em terra: anda/corre até o jogador, ataca com as
  garras quem estiver na frente (com um segundo golpe quando furioso), com a cauda quem estiver atrás e com o
  sopro de fogo de média distância, que varre devagar atrás do jogador; então levanta voo de novo. Os acertos
  usam geometria simples: distância ponto-segmento (jato de fogo, corpo comprido em terra), produto escalar e
  vetorial com a frente do dragão (alcance e lado da garra/cauda).

Para refazer os modelos animados depois de trocar o `.glb`: `python tools/bake_gltf.py`. Para refazer o Sir Lineu 3D:
`blender --background --python tools/lineu_blender/modelo.py` e depois `python tools/bake_lineu.py`.
Para refazer o Portal do Limiar: `blender --background --python tools/portal_blender/portal.py` e depois
`blender -b design/blender/portal_planicia.blend -P tools/bake_portal_blender.py`.
Para refazer as estátuas dos criadores: `blender -b -P tools/guardioes_blender/criadores.py -- estatuas` e depois
`blender -b tools/guardioes_blender/criadores_estatuas.blend -P tools/bake_criadores.py` (o castelo aberto:
`python tools/bake_cenario.py castle_big_aberto`).

Na Restauração de Planícia:
- **sistema de partículas** próprio (`engine/particles.py`), vetorizado com numpy: emissor (ponto ou caixa, taxa,
  velocidade e direção com variação aleatória, tempo de vida), integração de Euler semi-implícito com Δt real,
  gradiente de cor pela idade e reaproveitamento das partículas mortas. Usado nos **chafarizes** (o chafariz é uma
  superfície de revolução), **braseiros** (fogo que sobe e fumaça que se expande), no rastro das bolas de fogo, nas
  faíscas dos raios, na poeira da queda de Vorax e no jato d'água do Ritual da Água;
- **modificadores** em `cg.py` (`mod_squeeze`, `mod_skew`, `mod_taper`, `mod_bend`, `apply_modifiers`);
- **Phong por pixel** (`cg.phong_sphere`) no Ritual da Luz e **termo especular por face** no renderizador depois que o
  Sol volta;
- **sombras planares**: cada objeto é projetado no chão ao longo da luz e o contorno é o **fecho convexo**
  (cadeia monótona de Andrew, `cg.convex_hull`) dos pontos projetados;
- **mundo sem sol**: enquanto o feitiço vale, as cores são misturadas com a própria luminância e escurecidas.
- **altares do Limbo**: montados com modelos baixados; a base segue o círculo de invocação em FBX (lido por um
  conversor próprio, `tools/bake_fbx.py`, que extrai o perfil dos degraus e a posição dos círculos menores), mas a
  malha é gerada no jogo como **superfície de revolução** (`dais_mesh`): cada degrau é um espelho vertical e um piso
  em anel - a malha convertida tinha frestas entre os degraus. (Os três santuários que ficavam no mundo real foram
  removidos: os rituais agora acontecem no Limbo.)
- **círculos mágicos**: quadros de uma folha de sprites baixada, tingidos com a cor de cada altar (o alfa vira
  intensidade) e aplicados no chão como decal por lançamento de raios; quanto mais perto, mais "carregado" é o quadro
  usado; a rotação é aplicada aos eixos (u, v) da textura e o brilho é somado à tela (mistura aditiva);

O game loop usa **delta time**, então o movimento não depende do FPS.

## Estrutura

```
main.py                 ponto de entrada
engine/
  core.py               game loop, cenas, classe base das fases
  cg.py                 algoritmos de Computação Gráfica
  render3d.py           pipeline 3D em software
  render_gpu.py         renderização híbrida da Fase IX (mesma matemática, rasterização e Z-buffer na GPU)
  model.py              modelos OBJ, simplificação, limpeza de malhas e modelos animados
  particles.py          sistema de partículas (emissor, tempo de vida, Euler semi-implícito)
  ui.py                 botões, sliders, diálogos e painéis
  assets.py             sprites e fontes
  scenery.py            montagem dos cenários 2D
scenes/
  abertura.py, menu.py, intro.py, ending.py
  creditos.py           créditos finais: os cinco deuses criando o mundo no pergaminho
  fase1_raster.py ... fase9_camera.py
  fase9_rituais.py      os cinco rituais dos altares do Limbo
  fase9_limbo.py        o Limbo dos deuses: ilha flutuante, pentagrama, altares, armas, livro e portais
tools/
  bake_gltf.py          leitor de glTF/GLB + skinning: pré-calcula as animações e simplifica a vegetação
  bake_armas_blender.py armas dos deuses modeladas no Blender -> modelos do jogo
  lineu_blender/        Sir Lineu 3D modelado e animado no Blender por script (+ prévias renderizadas)
  bake_lineu.py         Sir Lineu (.glb) -> modelo animado do jogo, com as partes da primeira pessoa
  portal_blender/       Portal do Limiar (Fase IX), nas versões limiar e transcendida, modelado no Blender por script
  bake_portal_blender.py  Portal do Limiar -> modelos do jogo (estrutura + pedras que boiam)
  guardioes_blender/    estátuas dos criadores: rostos medidos das fotos (MediaPipe + RBF), cabelo, roupas, plintos
  bake_criadores.py     estátuas dos criadores -> modelos do jogo (rosto com mais detalhe que o resto)
assets/                 sprites, fontes, modelos (fontes .glb em assets/models/src) e licenças
```

## Ideia original e design

- **Matheus Emanuel**: ideia original, a lenda dos cinco deuses e o design dos Deuses e das armas (Cajado da
  Centelha, Pincel e Prisma, Adaga Dupla Curva, Espada Solar e o livro *A Arte dos Geômetras*), desenhados à mão no tablet

## Música dos créditos finais

- nene, *Ending Scene* (versão orquestral), OpenGameArt.org, licença CC0
  (https://opengameart.org/content/ending-scene): alongada para a duração dos créditos repetindo uma frase
  inteira (`tools/bake_musica_creditos.py`; detalhes em `assets/licencas/Musica_Creditos_CC0.txt`)

## Créditos dos assets (todos de licença livre)

- **Kenney** (www.kenney.nl), *Tiny Dungeon*, *Tiny Town* e *Pixel Platformer*, licença CC0: cavaleiro, mago,
  vilarejo, castelo e masmorra. No jogo eles aparecem reestilizados no traço do Vorax 2D (contorno quase preto,
  luz vinda de cima, sombras puxadas para o roxo, textura salpicada) por `tools/reestilizar_sprites.py`, que
  gera `assets/sprites/estilo/` em 1x, 2x e 3x (Scale2x/Scale3x); a silhueta da Fase I e as texturas 2D da
  Fase IX usam o original. O Vorax parado bate a asa por `tools/gerar_vorax_asas.py`
- **Cethiel**, *Dragon - Fully Animated* (OpenGameArt.org), licença CC0: referência das proporções do Vorax 2D,
  redesenhado em pixel art (cores do Vorax 3D) por `tools/gerar_vorax_pixel.py` - voando no menu
- **Vorax 3D**: MattBas, *Simple 3D Dragon Model* (OpenGameArt.org), licença **CC-BY-SA 4.0**: modelo glTF com
  esqueleto, voo e poses em terra (parado, andando, correndo). Recolorido em vermelho-sangue e com as animações de
  ataque, sopro, garras, rugido, cauda, dano e morte criadas por `tools/bake_gltf.py` (adaptação distribuída sob a mesma licença; ver `assets/licencas/MattBas_CC-BY-SA.txt`)
- **Demais modelos 3D** (CC0), lidos de OBJ/MTL e simplificados por `engine/model.py`:
  - Sir Lineu 3D (Fase IX): modelo original, gerado no Blender por `tools/lineu_blender/modelo.py` (cena
    `design/blender/sir_lineu.blend`)
  - Armas dos deuses: modeladas no Blender a partir dos desenhos de Matheus Emanuel (cena `design/blender/armas_dos_deuses.blend`, convertidas por `tools/bake_armas_blender.py`); livro do Limbo (Poly Pizza; `tools/bake_gltf.py armas`): Quaternius, *Open Book* (CC0) - ver `assets/licencas/Armas_Limbo.txt`
  - Estátuas dos cinco deuses no Limbo, em ruínas até o ritual de cada deus e íntegras depois (cena `design/blender/estatuas_deuses.blend`, gerada por `tools/estatuas_blender/cena_final.py`; levadas ao jogo por `tools/bake_estatuas_blender.py`, com a cor dos materiais assada por face): corpos de Blender Studio, *Human Base Meshes* (CC0); mármore e HDRI de estúdio de Poly Haven, *Marble 01*, *Marble Cliff 01* e *Studio Small 09* (CC0) - ver `assets/licencas/Estatuas_Deuses_CC0.txt`
  - Volumar: Quaternius, *RPG Characters* (Wizard), com o manto tingido de roxo; na Fase IX, a versão animada
    (*Animated Wizard*, Poly Pizza, licença **CC-BY**: parado, andando, correndo, magias, dano e morte), convertida
    por `tools/bake_gltf.py` para `assets/models/volumar_anim.npz`; chapéu: Poly by Google,
    *Wizard hat* (Poly Pizza), licença **CC-BY 3.0**, tingido de roxo
  - Cenário da Fase IX, montado peça por peça e simplificado por `tools/bake_cenario.py` (originais em
    `assets/models/src/cenario`; ver `assets/licencas/Cenario_Fase9.txt`):
    - fortaleza de Volumar (muralha com torres redondas, casa do portão com grade e ponte levadiça, pátio com
      duas alas e a torre de menagem), torres de vigia, moinho e poço: Kenney, *Castle Kit* e *Fantasy Town Kit* (CC0)
    - casas (térreo de pedra, andar de madeira, telhado e chaminé): Kenney, *Fantasy Town Kit* (CC0)
    - canteiros de flores, grupos de pedras e vitórias-régias: Kenney, *Nature Kit* (CC0)
    - montanhas (com neve recolorida pela altura) e nuvens: Quaternius, *Mountains* e *Cloud* (Poly Pizza, CC0);
      Cristais Dimensionais (prisma hexagonal): iPoly3D, *Crystal* (Poly Pizza, CC0); gnômon do relógio de
      sol: Kenney, *Column Thin* (CC0)
  - Aldeões 3D animados: Kenney, *Mini Characters* (personagens glTF com esqueleto e animações; usamos andar,
    parado e aceno), processados por `tools/bake_gltf.py`
  - Base dos santuários: City Building Game Art, *Magic Summoning Circle* (OpenGameArt, CC0), convertido do FBX
    por `tools/bake_fbx.py` (a textura das runas não vem no pacote; as runas brilhantes são o círculo mágico abaixo)
  - Peças dos altares do Limbo: Kenney, *Castle Kit* (muros, recoloridos para pedra cinza) e
    *Graveyard Kit* (pilares, altar de pedra e velas), CC0; estátuas: Zach Miller, *Anubis Statue* (Poly Pizza),
    licença **CC-BY 3.0**; processados por `tools/bake_gltf.py` (originais em `assets/models/src/santuario`)
  - Árvores e arbustos: Quaternius (*Tree*, *Autumn Tree*, *Dead Tree* e *Bush*, via Poly Pizza), recoloridos e
    simplificados por `tools/bake_gltf.py` (as árvores amaldiçoadas usam o *Tree* com a copa roxa). Os pinheiros
    são gerados no jogo; *Pine Tree Autumn* e *Tree Spiral* continuam em `assets/models/src`, mas não são mais usados
- **Planícia transcendida** (Fase IX, depois do Limbo): Quaternius, *Stylized Nature MegaKit* (versão gratuita, CC0):
  árvores, pinheiros, árvores retorcidas, arbustos, grama, flores, trevos, samambaias, cogumelos e pedras; e, do Poly Pizza
  (CC0), *Maple Trees*, *Autumn Tree*, *Bushes* e *Bush with Flowers*. Convertidos por `tools/bake_realista.py` - ver
  `assets/licencas/Stylized_Nature_MegaKit_CC0.txt` e `assets/licencas/Arvores_Planicia_Transcendida_CC0.txt`
- **Céu e chão da Planícia transcendida**: Poly Haven (CC0), *Kloofendal 48d Partly Cloudy (Pure Sky)* (panorama do céu),
  *Leafy Grass* e *Dirt Floor* (só o relevo, como textura de detalhe) - ver `assets/licencas/Ceu_Chao_PolyHaven_CC0.txt`
- **Músicas** (CC0, OpenGameArt.org). A trilha acompanha a evolução do mundo: chiptune 8-bit, depois medieval acústico, depois orquestra e coral no 3D.
  - RandomMind: *Kings Feast* (menu), *The Bard's Tale* (Fase I), *The Old Tower Inn* (II), *Medieval Exploration* (III), *Market Day* (IV–V), *Rejoicing* (final)
  - cesisco: *Fantasy Choir 1 e 2* (VI e IX)
  - legoluft: *Atmospheric Puzzles* (VII–VIII)
  - cynicmusic: *Dramatic Boss Encounter* (batalha contra Vorax)
  - Trevor Lentz: *Of Stone (Strings Loop)* (abertura "A Lenda") - CC-BY 4.0
  - cynicmusic (The Cynic Project / cynicmusic.com / pixelsphere.org): *Sirens in Darkness* (o Limbo dos deuses)
- **Narração da abertura**: voz *Eliel*, gerada com ElevenLabs (texto em `ROTEIRO_ABERTURA.md`)
- **Efeitos sonoros** (CC0, mais de 100 arquivos em `assets/sfx`, recortados e normalizados para o jogo):
  - Kenney: *RPG Audio*, *Impact Sounds*, *Interface Sounds*, *UI Audio*, *Music Jingles*, *Digital Audio* e *Sci-fi Sounds*
  - Batalha contra Vorax (magias de Volumar, vozes e golpes de Vorax; CC0, preparados por `tools/bake_sons_batalha.py`): untamedpixels, *150 Combat Sound Effects* (reúne lentikula - *Basic/Druid/Healing Spell Impacts* e *Sci-Fi Weapon Shots* -, Kenney - *Impact Sounds*, *RPG Audio*, *Sci-fi Sounds* -, Kronbits - *200 Free SFX* - e CoMiGo - *Bleeps and Bloops*); rubberduck, *80 CC0 creature SFX #2* (vozes de criatura deixadas mais graves); trazzz123, *CC0 Deep Monster Roar*
  - OpenGameArt: rubberduck (*80 CC0 RPG SFX*, *100 CC0 SFX*), Julien Matthey (bola de fogo), AntumDeluge (fogo crepitando, bater de asas), Almitory (feitiço), Ogrebane (teletransporte), IgnasD (portal), themightyglider (martelo na bigorna), VishwaJai (asas do dragão), StarNinjas (rosnados), Darsycho (rugidos), Thimras (ambientes de pássaros, rio e vento), isaiah658 (pássaros), JaggedStone (ambiente de masmorra), SketchMan3 (vento), pyranostudios (whoosh), PagDev (*Fireplace Sound loop*: fogo dos braseiros); água dos chafarizes: HippoDevelopment, *Running Water - background noise* (OpenGameArt, **CC-BY 3.0**); os dois viram loops sem emenda em `tools/bake_sons.py`; círculo mágico: gfroad, *teleport circle - sprite sheet* (OpenGameArt, CC0); sussurros das armas do Limbo montados a partir de eugeneloza (*Voices of Madness*) e Nocturnal_Vanguard (*Ghostly Humming*), com eco e emenda de loop feitos em código
  - Bipes 8-bit dos pixels e fanfarra final sintetizados com numpy (`engine/audio.py`)
  - Zumbido do buraco negro do Limbo sintetizado com numpy (drone grave + ruído filtrado pela FFT, loop perfeito de 16 s; `tools/bake_buraco_negro.py`)
- Fontes **MedievalSharp** e **Press Start 2P**, SIL Open Font License (Google Fonts)
