# Trailer de Transcendência

`Transcendencia_Trailer.mp4`: 1280×720, 30 fps, 2min08s, som estéreo AAC.

## Como foi feito

As cenas não vêm de um gravador de tela: os quadros saem direto do pygame, com o jogo rodando sem janela
e em tempo simulado (dt fixo). O resultado é uma imagem limpa, sem quedas de FPS e sem travadas.

1. **`record.py`**: o piloto automático (`--demo`) joga o jogo inteiro e cada quadro vai para o ffmpeg.
   Fica gravado em `rec/full.mp4` (e o prólogo sem cursor em `rec/intro.mp4`), com um log das legendas da demo para
   achar cada momento.
2. **`cine.py`**: tomadas de cinema da Fase IX. O piloto joga a fase normalmente e, em momentos marcados
   (início, cristal, batalha, santuários, rituais, epílogo), uma câmera independente do jogador grava sem HUD,
   com a qualidade gráfica no máximo. As trajetórias são *dolly*, órbita e câmera fixa seguindo o Vorax, e o olho
   e o alvo viram yaw/pitch da câmera do jogo.
3. **`edit.py` + `shots.py`**: a edição. `shots.py` é o roteiro: planos, textos, clarões, overlays e áudio,
   tudo em segundos do trailer. `edit.py` monta quadro a quadro com numpy/OpenCV:
   - Ken Burns (zoom e deslocamento, que nas fases 2D também recortam a caixa de diálogo);
   - correção de cor (contraste em S, saturação, tom), vinheta e granulação de filme;
   - faixas de cinema;
   - fusões e fades;
   - overlays de luz somados em modo *screen*;
   - títulos na fonte do jogo (MedievalSharp) com brilho e sombra;
   - mixagem da música em três trechos, com efeitos sincronizados pelo pico de cada som e um limitador suave.

Para regerar, a partir desta pasta:

```
python record.py <projeto> <abs>/rec/full.mp4 <abs>/rec/full.json menu 70
python record.py <projeto> <abs>/rec/intro.mp4 <abs>/rec/intro.json menu 2.7
python cine.py   <projeto> <abs>/rec
python edit.py   <abs>/Transcendencia_Trailer.mp4
```

## Estrutura

| Tempo | Ato |
|---|---|
| 0:00–0:19 | Prólogo 2D: "No Reino de Planícia, tudo tinha apenas largura e altura..." |
| 0:19–0:43 | Montagem das fases I–VIII: Rasterize, Pinte, Recorte, Transforme, Mapeie, Curve, Projete, Revolucione |
| 0:43–0:56 | A revelação 3D (clarão), os reinos achatados, o cristal |
| 0:56–1:00 | Tela preta com o rugido de Vorax, depois o nome VORAX |
| 1:00–1:08 | Vorax ataca (bola de fogo na câmera, sopro de fogo), o contra-ataque e a queda do dragão |
| 1:08–1:38 | Mundo sem cor, santuários, rituais, a luz volta, Planícia restaurada |
| 1:38–1:46 | Título |
| 1:46–1:55 | Criadores: Adrian Henrique de Abreu Paiva, João Francisco Teles da Silva e Matheus Emanuel da Silva |
| 1:55–2:08 | Tela preta e depois o pilar de luz do cristal roxo, em zoom lento, com os sussurros dos santuários |

## Créditos dos elementos baixados ("template")

- Música: Emma_MA, *Generic trailer music* (OpenGameArt, **CC0**):
  https://opengameart.org/content/generic-trailer-music
- Efeitos sonoros (Mixkit, **Mixkit Sound Effects Free License**, uso livre sem atribuição):
  - *Movie trailer epic impact* (2908)
  - *Epic movie trailer whoosh impact* (2918)
  - *Movie trailer whoosh hit* (2919)
  - *Cinematic trailer riser* (790)
  - *Blockbuster trailer bass drum* (553)
  - *Trailer cinematic suspense swell* (678)
  - https://mixkit.co/free-sound-effects/trailer/
- Overlays de vídeo (Mixkit, **Mixkit Stock Video Free License**):
  - *light leaks* 48011, 46236, 47282 e 48494;
  - *Dust floating on black background* (47285);
  - *Golden particles background* (46316).
  - https://mixkit.co/free-stock-video/light-leak/
- Todas as imagens do jogo: o próprio Transcendência. O rugido, as asas, a bola de fogo, a explosão e os sussurros
  vêm dos sons do jogo (`assets/sfx`, créditos no README principal); o rugido da tela preta foi deixado mais grave e
  ganhou eco com filtros do ffmpeg.
