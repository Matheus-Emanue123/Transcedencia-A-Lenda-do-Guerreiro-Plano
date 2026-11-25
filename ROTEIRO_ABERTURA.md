# Roteiro da abertura - "A Lenda"

Narração da abertura do jogo (pergaminho em sépia). Cada fala vira **um arquivo de áudio**, com o nome indicado,
salvo em `assets/voz/` (mp3, ogg ou wav). O jogo encontra os arquivos sozinho, toca cada fala no momento certo,
espera ela terminar antes de seguir e abaixa a música enquanto a voz fala. Sem os arquivos, a abertura continua
funcionando só com as legendas.

**Tom sugerido:** narrador de lenda antiga, voz grave e calma, ritmo lento, pausas nas reticências.

**Pronúncia:** Origo (Ó-ri-go), Lineia (Li-néi-a), Croma (Crô-ma), Bézia (Bé-zia), Lúmen (Lú-men), Vorax (Vó-rax), Planícia.

**Nomes:** Lúmen é o deus da Luz; depois do castigo ele vira o dragão Vorax (o nome aparece na fala 14).

## Dicas para o ElevenLabs

- **Voz:** na Voice Library, filtre por português e procure por "narrator" / "storyteller" (voz grave e madura).
- **Modelo:** *Eleven v3* é o mais expressivo e aceita marcações de emoção entre colchetes, escritas em
  inglês, como `[whispers]`, `[serious]` ou `[dramatic pause]` (elas não são lidas em voz alta);
  *Multilingual v2* é mais estável.
- **Ajustes:** Stability baixa/média (Creative ou Natural no v3, ~35-45% no v2) para fugir da monotonia;
  Style ~25-40%; Speaker boost ligado.
- **Uma fala por geração**, exportando em MP3 com o nome exato (`abertura_01.mp3`...). Gere 2-3 versões das
  falas mais importantes (14, 16 e 25) e fique com a melhor.
- **Sugestões de intenção:** 1-8 calmo e solene, como quem conta uma lenda antiga; 11-16 sombrio, crescendo;
  17-18 pesado; 23-24 esperançoso e baixo; 25 quase sussurrado.
- **Plano gratuito:** o ElevenLabs exige dar crédito a ele (coloque nos Créditos do menu).

## Os cinco deuses

- `abertura_01` - No princípio, cinco deuses antigos teceram o mundo.
- `abertura_02` - Cada um deles guardava uma Arte.

## Ponto - Origo

- `abertura_03` - Origo, o deus do Ponto, acendeu a primeira centelha: o lugar onde tudo começa.

## Reta - Lineia

- `abertura_04` - Lineia, a deusa da Reta, ligou um ponto a outro e abriu os caminhos do mundo.

## Cor - Croma

- `abertura_05` - Croma, a deusa da Cor, misturou a luz em mil tons e pintou os campos e os céus.

## Curva - Bézia

- `abertura_06` - Bézia, a deusa da Curva, dobrou as retas em colinas, rios e ondas.

## Luz - Lúmen

- `abertura_07` - E Lúmen, o deus da Luz, deu às coisas sombra e volume.
- `abertura_08` - Com ele, o mundo ganhou profundidade.

## O Reino de Planícia

- `abertura_09` - Assim nasceu o Reino de Planícia, com largura, altura... e profundidade.
- `abertura_10` - Castelos erguiam-se para o céu e as montanhas se perdiam na distância.

## A revolta de Lúmen

- `abertura_11` - Mas Lúmen passou a acreditar que só ele merecia ter volume...
- `abertura_12` - ...e se voltou contra os outros deuses.

## O castigo

- `abertura_13` - Como castigo, os quatro lhe tiraram a forma divina
- `abertura_14` - e o transformaram em um dragão: Vorax.

## A vingança

- `abertura_15` - Vorax jurou vingança.
- `abertura_16` - Um a um, os quatro deuses caíram.

## O achatamento

- `abertura_17` - Então, com um bater de asas, esmagou os reinos contra o plano.
- `abertura_18` - As montanhas viraram linhas. As cores, cinza.

## Os cristais

- `abertura_19` - A profundidade foi aprisionada em cristais e espalhada pelos reinos,
- `abertura_20` - longe do alcance de qualquer planiciano.

## As gerações

- `abertura_21` - Gerações se passaram. "Frente" e "atrás" viraram palavras antigas,
- `abertura_22` - que ninguém mais sabia explicar.

## A profecia

- `abertura_23` - Mas os pergaminhos falavam de alguém nascido na grade de pixels,
- `abertura_24` - que aprenderia as artes perdidas...
- `abertura_25` - ...e transcenderia.

## Texto corrido (para colar de uma vez)

Se preferir gerar tudo num áudio só, use o texto abaixo. Depois é preciso cortar nos arquivos numerados acima
(uma fala por arquivo), senão o jogo não consegue sincronizar com os painéis.

No princípio, cinco deuses antigos teceram o mundo. Cada um deles guardava uma Arte. Origo, o deus do Ponto, acendeu a primeira centelha: o lugar onde tudo começa. Lineia, a deusa da Reta, ligou um ponto a outro e abriu os caminhos do mundo. Croma, a deusa da Cor, misturou a luz em mil tons e pintou os campos e os céus. Bézia, a deusa da Curva, dobrou as retas em colinas, rios e ondas. E Lúmen, o deus da Luz, deu às coisas sombra e volume. Com ele, o mundo ganhou profundidade. Assim nasceu o Reino de Planícia, com largura, altura... e profundidade. Castelos erguiam-se para o céu e as montanhas se perdiam na distância. Mas Lúmen passou a acreditar que só ele merecia ter volume... ...e se voltou contra os outros deuses. Como castigo, os quatro lhe tiraram a forma divina e o transformaram em um dragão: Vorax. Vorax jurou vingança. Um a um, os quatro deuses caíram. Então, com um bater de asas, esmagou os reinos contra o plano. As montanhas viraram linhas. As cores, cinza. A profundidade foi aprisionada em cristais e espalhada pelos reinos, longe do alcance de qualquer planiciano. Gerações se passaram. "Frente" e "atrás" viraram palavras antigas, que ninguém mais sabia explicar. Mas os pergaminhos falavam de alguém nascido na grade de pixels, que aprenderia as artes perdidas... ...e transcenderia.
