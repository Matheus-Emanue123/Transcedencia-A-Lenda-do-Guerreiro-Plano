"""Gera ROTEIRO_ABERTURA.md a partir de scenes/abertura.py (ROTEIRO).

Uso:  python tools/gerar_roteiro.py      (rode depois de mudar o ROTEIRO em scenes/abertura.py)
"""
import os
import sys
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJ)
os.chdir(PROJ)
from scenes.abertura import ROTEIRO

NOMES = {'deuses': 'Os cinco deuses', 'ponto': 'Ponto - Origo', 'reta': 'Reta - Lineia', 'cor': 'Cor - Croma',
         'curva': 'Curva - Bézia', 'luz': 'Luz - Lúmen', 'reino': 'O Reino de Planícia', 'revolta': 'A revolta de Lúmen',
         'castigo': 'O castigo', 'vinganca': 'A vingança', 'achatar': 'O achatamento', 'cristais': 'Os cristais',
         'geracoes': 'As gerações', 'profecia': 'A profecia'}
out = ['# Roteiro da abertura - "A Lenda"', '',
       'Narração da abertura do jogo (pergaminho em sépia). Cada fala vira **um arquivo de áudio**, com o nome indicado,',
       'salvo em `assets/voz/` (mp3, ogg ou wav). O jogo encontra os arquivos sozinho, toca cada fala no momento certo,',
       'espera ela terminar antes de seguir e abaixa a música enquanto a voz fala. Sem os arquivos, a abertura continua',
       'funcionando só com as legendas.', '',
       '**Tom sugerido:** narrador de lenda antiga, voz grave e calma, ritmo lento, pausas nas reticências.', '',
       '**Pronúncia:** Origo (Ó-ri-go), Lineia (Li-néi-a), Croma (Crô-ma), Bézia (Bé-zia), Lúmen (Lú-men), '
       'Vorax (Vó-rax), Planícia.', '',
       '**Nomes:** Lúmen é o deus da Luz; depois do castigo ele vira o dragão Vorax (o nome aparece na fala 14).', '',
       '## Dicas para o ElevenLabs', '',
       '- **Voz:** na Voice Library, filtre por português e procure por "narrator" / "storyteller" (voz grave e madura).',
       '- **Modelo:** *Eleven v3* é o mais expressivo e aceita marcações de emoção entre colchetes, escritas em',
       '  inglês, como `[whispers]`, `[serious]` ou `[dramatic pause]` (elas não são lidas em voz alta);',
       '  *Multilingual v2* é mais estável.',
       '- **Ajustes:** Stability baixa/média (Creative ou Natural no v3, ~35-45% no v2) para fugir da monotonia;',
       '  Style ~25-40%; Speaker boost ligado.',
       '- **Uma fala por geração**, exportando em MP3 com o nome exato (`abertura_01.mp3`...). Gere 2-3 versões das',
       '  falas mais importantes (14, 16 e 25) e fique com a melhor.',
       '- **Sugestões de intenção:** 1-8 calmo e solene, como quem conta uma lenda antiga; 11-16 sombrio, crescendo;',
       '  17-18 pesado; 23-24 esperançoso e baixo; 25 quase sussurrado.',
       '- **Plano gratuito:** o ElevenLabs exige dar crédito a ele (coloque nos Créditos do menu).', '']
n = 0
full = []
for key, dur, lines in ROTEIRO:
    out.append(f'## {NOMES.get(key, key)}')
    out.append('')
    for _, txt in lines:
        n += 1
        out.append(f'- `abertura_{n:02d}` - {txt}')
        full.append(txt)
    out.append('')
out += ['## Texto corrido (para colar de uma vez)', '',
        'Se preferir gerar tudo num áudio só, use o texto abaixo. Depois é preciso cortar nos arquivos numerados acima',
        '(uma fala por arquivo), senão o jogo não consegue sincronizar com os painéis.', '',
        ' '.join(full), '']
open('ROTEIRO_ABERTURA.md', 'w', encoding='utf8').write('\n'.join(out))
print(n, 'falas')
