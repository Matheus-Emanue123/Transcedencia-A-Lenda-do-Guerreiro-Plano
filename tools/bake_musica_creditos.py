"""Trilha dos créditos: "Ending Scene" (versão orquestral) - nene, OpenGameArt, CC0.

    python tools/bake_musica_creditos.py <ending_scene_orchestral.wav>

A faixa original tem 2:26 e os créditos, 2:33: ela acabaria antes do painel final e recomeçaria (a música
toca em laço). Aqui ela é ALONGADA repetindo uma frase inteira. A música anda em frases de 19,2 s (8
compassos de 2,4 s, 100 bpm): o período saiu da comparação do croma (energia das 12 notas) em janelas de
6 s e foi conferido amostra a amostra; a fase (1º tempo forte em 0,41 s) saiu dos ataques dobrados
módulo a batida, o compasso e a frase. A 5ª frase (77,21 a 96,41 s, na parte forte) toca duas vezes,
com a emenda (40 ms, potência constante) terminando no tempo forte que abre a frase. Depois: o silêncio
do fim é aparado (2 s de cauda) e o volume é ajustado ao das outras trilhas do jogo.
Saída: assets/music/creditos.ogg
"""
import os
import sys
import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FASE, FRASE = 0.41, 19.2    # 1º tempo forte e duração da frase (8 compassos de 2,4 s, 100 bpm)
T1, T2 = FASE + 4 * FRASE, FASE + 5 * FRASE      # a 5ª frase (77,21 a 96,41 s) toca duas vezes
XF = 0.04
RMS_ALVO = 0.15              # parte forte (a trilha antiga dos créditos tinha ~0,13 de média)


def main(src):
    a, sr = sf.read(src, always_2d=True)
    i1, i2 = int(T1 * sr), int(T2 * sr)
    # a emenda termina exatamente no tempo forte que abre a frase: o ataque dela fica intacto (vem do trecho
    # repetido, idêntico) e o cruzamento curto fica escondido no fim da frase anterior
    n = int(XF * sr)
    th = np.linspace(0, np.pi / 2, n)[:, None]
    junta = a[i2 - n:i2] * np.cos(th) + a[i1 - n:i1] * np.sin(th)
    out = np.concatenate([a[:i2 - n], junta, a[i1:]])
    m = np.abs(out).mean(1)
    fim = len(m) - int(np.argmax(m[::-1] > 0.005))
    out = out[:min(len(out), fim + 2 * sr)]
    k = int(1.5 * sr)
    out[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
    forte = out[int(100 * sr):int(140 * sr)]
    out *= RMS_ALVO / np.sqrt((forte ** 2).mean())
    out *= min(1.0, 0.97 / np.abs(out).max())
    dst = os.path.join(ROOT, 'assets', 'music', 'creditos.ogg')
    with sf.SoundFile(dst, 'w', sr, out.shape[1], format='OGG', subtype='VORBIS') as f:
        for j in range(0, len(out), sr):           # em blocos: o libsndfile estoura a pilha num write único
            f.write(out[j:j + sr])
    print(f'{dst}: {len(out) / sr:.1f} s, pico {np.abs(out).max():.2f}')


if __name__ == '__main__':
    main(sys.argv[1])
