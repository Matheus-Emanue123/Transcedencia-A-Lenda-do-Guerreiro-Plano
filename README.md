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
| IX | Transcendência | **Câmera virtual** (lookAt), **pipeline 3D**, **modelos OBJ**, **mapeamento de textura** | Explora em primeira pessoa um mundo 3D (castelo, moinho, lagos, florestas, montanhas) e os sete reinos que o Feitiço Dimensional de Vorax achatou, onde os planicianos ainda andam desenhados no chão; absorve os 3 Cristais Dimensionais que selam o feitiço, descobre que o quarto cristal é o próprio Vorax e o derrota em 3D. Depois, na **Restauração de Planícia**, desfaz as três marcas do último sopro de Vorax com três rituais: **Modificadores** (aula 24), **Sistemas de Partículas** (aula 25) e **Iluminação e Sombra** (aula 26) |

Em todas as fases, **H** abre o "Pergaminho do Conhecimento", com a teoria e as fórmulas do conceito.

### Restauração de Planícia (fim da Fase IX)

Derrotado, Vorax lança um último sopro que deixa três marcas: os reinos continuam esmagados, o fogo dele queima a
Fazenda Plana e o Sol perde o brilho (o mundo fica cinza, só com luz ambiente). Cada ritual tem um altar num
**santuário antigo** afastado da praça (noroeste, leste e sudoeste): uma plataforma de pedra com escadaria, muros
com runas entalhadas, pilares com chamas-fátuas e estátuas de deuses antigos cujos olhos brilham enquanto o feitiço
dura. O altar abre um painel com os controles e as fórmulas da aula, e a câmera voa até o alvo.

Cada altar fica no centro de um **círculo mágico** de runas desenhado no chão: ele gira devagar, pulsa e brilha
mais (com faíscas subindo das runas) à medida que Sir Lineu se aproxima, enquanto **sussurros** ficam mais altos e a
música abaixa. Concluído o ritual, o círculo se acalma, as estátuas fecham os olhos e os sussurros daquele altar se calam.

| Ritual | Conceito | O que o jogador faz |
|---|---|---|
| **Forma** (altar roxo) | **Modificadores** (aula 24): Squeeze/Stretch, Skew, Taper, Bend | O feitiço é uma pilha Taper → Skew → Squeeze aplicada ao Castelo de Planícia. O jogador monta a pilha de inversos **na ordem contrária** (Stretch, Skew, Taper); na ordem errada a forma não volta. Um perfil lateral (projeção ortográfica) compara com a forma original. Quando o castelo volta, todos os reinos se erguem |
| **Água** (altar azul) | **Sistemas de partículas** (aula 25): emissor, tempo de vida, p(t) = p₀ + v₀t + ½gt², Euler semi-implícito | Configura um jato d'água (elevação, velocidade inicial, tempo de vida e taxa de emissão) para a parábola alcançar cada um dos três focos de fogo; com tempo de vida menor que o tempo de voo, as gotas morrem no ar |
| **Luz** (altar dourado) | **Iluminação de Phong** e **sombra planar** (aula 26) | Ajusta Ka, Kd, Ks e o brilho n até a esfera (iluminada pixel a pixel) igualar o Cristal Solar; depois move o Sol (luz direcional) até a sombra do obelisco, Pₛ = P − (P_y/L_y)·L, tocar a marca dourada. A partir daí o mundo ganha cor, brilho especular e sombras |

Quando o Ritual da Forma ergue os reinos, os planicianos 2D ganham corpo: **aldeões 3D animados** (andar, parado
e aceno, com animação esquelética pré-calculada pela `tools/bake_gltf.py`) passeiam pelos reinos restaurados,
param e acenam quando Sir Lineu se aproxima e conversam com **E**.

Depois dos três rituais não há cena final passiva: Sir Lineu fica **livre para passear** pelo mundo 3D restaurado,
com fogos de artifício (partículas) sobre o castelo. Quando o jogador quiser encerrar, fala com Volumar na Praça do
Castelo e o "FIM" aparece sobre o próprio mundo 3D.

## Como executar

```bash
pip install pygame numpy
python main.py
```

Opcional, para a **renderização acelerada da Fase IX** (ver abaixo): `pip install -r requirements-gpu.txt`.

Para ir direto a uma fase (útil na apresentação): `python main.py 7`.

**Abertura "A Lenda"**: ao iniciar, um pergaminho em sépia conta o que aconteceu antes do jogo: os cinco deuses
antigos e suas Artes (Origo/Ponto, Lineia/Reta, Croma/Cor, Bézia/Curva e Lúmen/Luz), a revolta de Lúmen, o castigo
que o transformou no dragão Vorax, a vingança contra os outros quatro, o achatamento de Planícia e a profecia do Cavaleiro
Plano. A narração pode ser gravada em `assets/voz/` (veja `ROTEIRO_ABERTURA.md`). Tudo é
desenhado na hora: pinceladas são curvas de Bézier com espessura variável, o reino é o pipeline 3D com névoa
branca e contorno de tinta, e um pós-processamento multiplica a luminância por uma rampa de tinta sobre um papel
procedural. O Vorax é pintado a pincel a partir da própria ilustração do jogo (`engine/ink.py`: contorno por
marching squares, simplificação de Douglas-Peucker e suavização de Chaikin) e, no achatamento, o modelo 3D da
Fase IX atravessa o reino. ESPAÇO, ESC ou clique pulam; `python main.py --sem-abertura` vai direto ao menu.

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
- **Fase IX**: o MOUSE gira a câmera (fica capturado durante o jogo; M solta/prende), W/A/S/D andam (SHIFT corre), clique ou ESPAÇO lançam raios, RODA altera o FOV; na Restauração, **E** abre o ritual do altar próximo e **ESC** fecha o ritual; **E** também conversa com os aldeões e, no passeio final, com Volumar (encerra a jornada)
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
  O modelo original só traz o voo; o ataque, o dano e a morte são **animações sintéticas** criadas no script:
  sobre o voo, somam-se rotações a ossos específicos (q' = q · q(eixo, θ(t)), com envelopes suaves no tempo).
  No ataque Vorax recua o pescoço, abre a mandíbula e dá o bote, e a bola de fogo sai da ponta do focinho na pose
  daquele instante. No dano ele recua a cabeça e, na morte, fecha as asas e tomba o pescoço.

Para refazer os modelos animados depois de trocar o `.glb`: `python tools/bake_gltf.py`.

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
- **santuários**: montados com modelos baixados; a base segue o círculo de invocação em FBX (lido por um conversor
  próprio, `tools/bake_fbx.py`, que extrai o perfil dos degraus e a posição dos círculos menores), mas a malha é
  gerada no jogo como **superfície de revolução** (`dais_mesh`): cada degrau é um espelho vertical e um piso em
  anel, e os círculos menores são crescentes fechados - a malha convertida tinha frestas entre os degraus. A altura
  do chão em que o jogador pisa sai da mesma tabela de degraus; muros, pilares, altar, velas e estátuas são normalizados para
  altura 1 por `tools/bake_gltf.py` e encaixados por escala não uniforme; o conjunto é posicionado por M = T·Ry
  (a frente aponta para a praça); o chão tem altura (o perfil dos degraus do próprio modelo), calculada levando o
  ponto às coordenadas locais do santuário (a transformação inversa); sobe-se um degrau por vez; as runas das paredes
  são letras do Futhark antigo, ordenadas no algoritmo do pintor junto com a face onde estão gravadas;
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
  fase1_raster.py ... fase9_camera.py
  fase9_rituais.py      os três rituais da Restauração de Planícia
tools/
  bake_gltf.py          leitor de glTF/GLB + skinning: pré-calcula as animações e simplifica a vegetação
assets/                 sprites, fontes, modelos (fontes .glb em assets/models/src) e licenças
```

## Créditos dos assets (todos de licença livre)

- **Kenney** (www.kenney.nl), *Tiny Dungeon*, *Tiny Town* e *Pixel Platformer*, licença CC0: cavaleiro, mago,
  vilarejo, castelo e masmorra
- **Cethiel**, *Dragon - Fully Animated* (OpenGameArt.org), licença CC0: o dragão Vorax
- **Vorax 3D**: MattBas, *Simple 3D Dragon Model* (OpenGameArt.org), licença **CC-BY-SA 4.0**: modelo glTF com
  esqueleto e voo. Recolorido em vermelho-sangue e com as animações de ataque, dano e morte criadas por
  `tools/bake_gltf.py` (adaptação distribuída sob a mesma licença; ver `assets/licencas/MattBas_CC-BY-SA.txt`)
- **Demais modelos 3D** (CC0), lidos de OBJ/MTL e simplificados por `engine/model.py`:
  - Volumar: Quaternius, *RPG Characters* (Wizard), com o manto tingido de roxo e um chapéu modelado no jogo
  - Castelo, moinho, torre, casas, poço, rochas e montanhas: Kay Lousberg, *KayKit Medieval Builder Pack*
  - Aldeões 3D animados: Kenney, *Mini Characters* (personagens glTF com esqueleto e animações; usamos andar,
    parado e aceno), processados por `tools/bake_gltf.py`
  - Base dos santuários: City Building Game Art, *Magic Summoning Circle* (OpenGameArt, CC0), convertido do FBX
    por `tools/bake_fbx.py` (a textura das runas não vem no pacote; as runas brilhantes são o círculo mágico abaixo)
  - Santuários dos altares: Kenney, *Castle Kit* (muros, recoloridos para pedra cinza) e
    *Graveyard Kit* (pilares, altar de pedra e velas), CC0; estátuas: Zach Miller, *Anubis Statue* (Poly Pizza),
    licença **CC-BY 3.0**; processados por `tools/bake_gltf.py` (originais em `assets/models/src/santuario`)
  - Árvores e arbustos: Quaternius (*Tree*, *Autumn Tree*, *Dead Tree* e *Bush*, via Poly Pizza), recoloridos e
    simplificados por `tools/bake_gltf.py` (as árvores amaldiçoadas usam o *Tree* com a copa roxa). Os pinheiros
    são gerados no jogo; *Pine Tree Autumn* e *Tree Spiral* continuam em `assets/models/src`, mas não são mais usados
- **Músicas** (CC0, OpenGameArt.org). A trilha acompanha a evolução do mundo: chiptune 8-bit, depois medieval acústico, depois orquestra e coral no 3D.
  - RandomMind: *Kings Feast* (menu), *The Bard's Tale* (Fase I), *The Old Tower Inn* (II), *Medieval Exploration* (III), *Market Day* (IV–V), *Rejoicing* (final)
  - cesisco: *Fantasy Choir 1 e 2* (VI e IX)
  - legoluft: *Atmospheric Puzzles* (VII–VIII)
  - cynicmusic: *Dramatic Boss Encounter* (batalha contra Vorax)
  - Trevor Lentz: *Of Stone (Strings Loop)* (abertura "A Lenda") - CC-BY 4.0
- **Narração da abertura**: voz *Eliel*, gerada com ElevenLabs (texto em `ROTEIRO_ABERTURA.md`)
- **Efeitos sonoros** (CC0, mais de 100 arquivos em `assets/sfx`, recortados e normalizados para o jogo):
  - Kenney: *RPG Audio*, *Impact Sounds*, *Interface Sounds*, *UI Audio*, *Music Jingles*, *Digital Audio* e *Sci-fi Sounds*
  - OpenGameArt: rubberduck (*80 CC0 RPG SFX*, *100 CC0 SFX*), Julien Matthey (bola de fogo), AntumDeluge (fogo crepitando, bater de asas), Almitory (feitiço), Ogrebane (teletransporte), IgnasD (portal), themightyglider (martelo na bigorna), VishwaJai (asas do dragão), StarNinjas (rosnados), Darsycho (rugidos), Thimras (ambientes de pássaros, rio e vento), isaiah658 (pássaros), JaggedStone (ambiente de masmorra), SketchMan3 (vento), pyranostudios (whoosh); círculo mágico: gfroad, *teleport circle - sprite sheet* (OpenGameArt, CC0); sussurros dos altares montados a partir de eugeneloza (*Voices of Madness*) e Nocturnal_Vanguard (*Ghostly Humming*), com eco e emenda de loop feitos em código
  - Bipes 8-bit dos pixels e fanfarra final sintetizados com numpy (`engine/audio.py`)
- Fontes **MedievalSharp** e **Press Start 2P**, SIL Open Font License (Google Fonts)
