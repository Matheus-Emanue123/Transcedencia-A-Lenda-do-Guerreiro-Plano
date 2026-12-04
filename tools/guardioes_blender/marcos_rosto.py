"""
marcos_rosto.py - mede o rosto de cada criador nas fotos de referência (MediaPipe Face Landmarker, 478 pontos 3D).

Roda FORA do Blender, num Python com mediapipe e opencv:
    python tools/guardioes_blender/marcos_rosto.py <modelo face_landmarker.task> [pasta_saida] [base]

Para cada foto das pastas da área de trabalho (Adrian/, João Francisco/, Matheus/):
  * acha o rosto e os 478 marcos (x, y em pixels, z na mesma escala de x);
  * guarda a matriz de pose da cabeça e os blendshapes (sorriso, olhos);
  * guarda a cor da foto em cada marco (tom de pele, sobrancelha, barba, lábios);
  * desenha a malha por cima da foto (para conferir).
Saída: tools/guardioes_blender/marcos/<pessoa>.npz  (+ <pessoa>_<i>.jpg de conferência)
"""
import glob
import os
import sys

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, FaceLandmarksConnections

AQUI = os.path.dirname(os.path.abspath(__file__))
DESK = os.path.join(os.path.expanduser('~'), 'Desktop')
PESSOAS = {'Adrian': 'Adrian', 'Joao': 'João Francisco', 'Matheus': 'Matheus'}
if 'base' in sys.argv:          # a cabeça-base renderizada por cabeca_base.py
    PESSOAS = {'base': None}
# recortes: telas de celular com a foto dentro (João, foto 0) -> só a área da foto
RECORTE = {('Joao', 'WhatsApp Image 2026-12-03 at 5.55.56 PM.jpeg'): (430, 1170, 0, 739)}


def ler(p):
    return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)


def main():
    args = [a for a in sys.argv[1:] if a != 'base']
    modelo = args[0]
    out = args[1] if len(args) > 1 else os.path.join(AQUI, 'marcos')
    os.makedirs(out, exist_ok=True)
    op = FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=modelo), num_faces=3,
                               output_face_blendshapes=True, output_facial_transformation_matrixes=True)
    tess = np.array([(c.start, c.end) for c in FaceLandmarksConnections.FACE_LANDMARKS_TESSELATION], np.int32)
    with FaceLandmarker.create_from_options(op) as det:
        for chave, pasta in PESSOAS.items():
            if chave == 'base':
                fotos = [os.path.join(out, 'base.png')]
            else:
                fotos = sorted(f for f in glob.glob(os.path.join(DESK, pasta, '*')) if f.lower().endswith(('.png', '.jpg', '.jpeg')))
            L, C, M, B, nomes = [], [], [], [], []
            for i, f in enumerate(fotos):
                img = ler(f)
                r = RECORTE.get((chave, os.path.basename(f)))
                if r:
                    img = img[r[0]:r[1], r[2]:r[3]]
                h, w = img.shape[:2]
                res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
                if not res.face_landmarks:
                    # rosto pequeno (foto de corpo inteiro): recorta o terço de cima e amplia
                    img = cv2.resize(img[:h // 3, w // 6: w - w // 6], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
                    h, w = img.shape[:2]
                    res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
                if not res.face_landmarks:
                    print(chave, os.path.basename(f), 'SEM ROSTO'); continue
                # o maior rosto da foto (fundo tem gente)
                k = int(np.argmax([np.ptp([p.x for p in fl]) for fl in res.face_landmarks]))
                P = np.array([(p.x * w, p.y * h, p.z * w) for p in res.face_landmarks[k]], np.float64)
                ij = np.clip(np.round(P[:, :2]).astype(int), 0, [w - 1, h - 1])
                cor = img[ij[:, 1], ij[:, 0], ::-1]
                bs = {c.category_name: c.score for c in res.face_blendshapes[k]}
                L.append(P); C.append(cor); M.append(np.array(res.facial_transformation_matrixes[k]))
                B.append([bs.get(n, 0) for n in ('mouthSmileLeft', 'mouthSmileRight', 'jawOpen', 'eyeBlinkLeft', 'eyeBlinkRight')])
                nomes.append(os.path.basename(f))
                vis = img.copy()
                for a, b_ in tess:
                    cv2.line(vis, tuple(map(int, P[a, :2])), tuple(map(int, P[b_, :2])), (0, 255, 120), 1, cv2.LINE_AA)
                cv2.imencode('.jpg', vis)[1].tofile(os.path.join(out, f'{chave}_{i}.jpg'))
                print(chave, i, os.path.basename(f), 'rosto px', round(np.ptp(P[:, 0])), 'sorriso', np.round(B[-1], 2))
            np.savez(os.path.join(out, f'{chave}.npz'), L=np.array(L), C=np.array(C), M=np.array(M), B=np.array(B),
                     nomes=np.array(nomes), tess=tess)


if __name__ == '__main__':
    main()
