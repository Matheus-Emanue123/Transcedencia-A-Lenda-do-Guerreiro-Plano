"""
render_gpu.py - Renderizador HÍBRIDO (CPU + GPU) da Fase IX.

GPURenderer3D herda do Renderer3D (engine/render3d.py), que continua intacto e continua sendo o
renderizador por software do jogo. Da classe base vêm, sem mudança, a câmera e a matemática da
disciplina: set_camera (cg.look_at), a projeção (cg.perspective), set_fov, o descarte por esfera
envolvente (visible), a projeção de pontos para a tela (_to_screen) e o recorte de linhas no plano
near. O que muda é só a etapa final: em vez de ordenar polígonos (pintor) e pintá-los um a um com o
pygame, as primitivas viram comandos para a GPU, que rasteriza com Z-BUFFER.

    CPU (Python, cg.py)                       GPU (OpenGL 3.3 via ModernGL, contexto fora da tela)
    câmera V = lookAt, projeção P             transformação  P · V · M  por vértice
    matriz de modelo M (T, R, S)              teste/escrita de profundidade (Z-buffer)
    descarte por esfera (frustum)             iluminação de Lambert/Phong e névoa (as fórmulas do
    poses dos aldeões e do Vorax                Renderer3D, por face)
    partículas (Euler)                        decalques, partículas, linhas, esferas, céu
                                     <------  imagem final lida direto na memória da janela

Ordem de desenho (a ordem do pintor deixa de decidir quem cobre quem; quem decide é o Z-buffer):
  1. céu e nuvens (camada < 0), sem profundidade - ficam sempre atrás de tudo, como no software;
  2. malhas opacas e decalques recortados (pixel arts), com escrita de profundidade. As "camadas" do
     Renderer3D abaixo de 1 (chão 0, margem 0,3, água 0,4, caminho 0,45, decalques 0,5...) viram
     DESLOCAMENTO DE PROFUNDIDADE (polygon offset): superfícies no mesmo plano não piscam e o que está
     apoiado no chão sempre ganha dele;
  3. contornos (wireframe) dos cristais, partículas opacas e linhas (runas, feixes);
  4. brilhos ADITIVOS (círculos mágicos): testam profundidade mas não a escrevem, e somam luz só onde o
     círculo está visível - não passam por cima das velas, do altar ou das estátuas;
  5. semitransparentes (halo das esferas, nuvens em primeiro plano), de trás para frente, testando
     profundidade sem escrevê-la.

Malhas: cada malha vira (vértices, índices de triângulos) na GPU, e os dados POR FACE do Renderer3D
(cor, normal da face, primeiro vértice da face) vão numa textura lida no fragment shader pelo número
do triângulo (gl_PrimitiveID). Assim a iluminação é por face, igual à do software (sombreamento
constante), inclusive em quadriláteros. Um array de vértices que aparece em dois quadros seguidos é
"parado": fica num buffer persistente. Um array novo a cada quadro (poses animadas, castelo do ritual)
usa buffers reaproveitados por topologia. O que não é usado por ~10 s é liberado da GPU.

Se o ModernGL não estiver instalado ou o contexto OpenGL 3.3 não puder ser criado, o construtor lança
GLUnavailable e a Fase IX continua com o Renderer3D.
"""
import math
import time

import numpy as np

from .render3d import Renderer3D


class GLUnavailable(RuntimeError):
    """OpenGL 3.3 indisponível: a Fase IX usa o renderizador por software (Renderer3D)."""

TW = 2048                     # largura das texturas de dados por triângulo
I4 = np.eye(4)
EVICT_FRAMES = 600            # recursos sem uso por ~10 s (a 60 FPS) são liberados

COMMON = """
uniform mat4 u_vp;            // flip_Y · P · V  (P e V montados em Python pelo cg.py)
uniform mat4 u_view;          // V
uniform vec3 u_fog_color;     // 0..255
uniform vec3 u_fog;           // início, fim, máximo
uniform float u_dim;          // mundo sem sol (0..1)
vec3 dimmed(vec3 c) {         // Renderer3D._dimmed
    float g = 0.8 * u_dim;
    float lum = dot(c, vec3(0.299, 0.587, 0.114));
    return (c * (1.0 - g) + vec3(lum) * g) * (1.0 - 0.4 * u_dim);
}
"""

MESH_VS = "#version 330\n" + COMMON + """
uniform mat4 u_model;
in vec3 in_pos;
out vec3 v_world;
out float v_depth;
flat out mat3 v_nmat;
void main() {
    vec4 w = u_model * vec4(in_pos, 1.0);
    v_world = w.xyz;
    v_depth = -(u_view * w).z;
    mat3 M = mat3(u_model);
    v_nmat = determinant(M) * transpose(inverse(M));   // cofator: normal da face transformada
    gl_Position = u_vp * w;
}
"""

MESH_FS = "#version 330\n" + COMMON + """
uniform mat4 u_model;
uniform sampler2D u_tri_col;  // atlas: cor por triângulo (0..255)
uniform sampler2D u_tri_geo;  // atlas: 2 texels por triângulo (normal da face, primeiro vértice da face)
uniform int u_col_base;       // início da faixa desta malha em cada atlas
uniform int u_geo_base;
uniform vec4 u_params;        // iluminada, back-face culling, fogk, usa cor por triângulo
uniform vec4 u_color;         // cor única (rgb) e .a = 1 para contorno sem luz nem névoa
uniform vec3 u_eye;
uniform vec3 u_light;
uniform float u_ambient;
uniform int u_hq;
uniform vec2 u_spec;          // Ks, n do Phong especular (Ks < 0: desligado)
uniform int u_dnormal;        // 1: normal da face pelas derivadas da posição (malhas animadas de triângulos)
in vec3 v_world;
in float v_depth;
flat in mat3 v_nmat;
out vec4 f_color;
ivec2 at(int i) { return ivec2(i % """ + str(TW) + """, i / """ + str(TW) + """); }
void main() {
    int t = gl_PrimitiveID;
    vec3 base = u_params.w > 0.5 ? texelFetch(u_tri_col, at(u_col_base + t), 0).rgb : u_color.rgb;
    if (u_color.a > 0.5) { f_color = vec4(u_color.rgb / 255.0, 1.0); return; }
    vec3 lit = base;
    if (u_params.x > 0.5) {
        vec3 n, p0;
        if (u_dnormal == 1) {
            // Poses animadas (só triângulos): a normal da face é o produto vetorial de duas arestas, e as
            // derivadas da posição na tela dão exatamente essas arestas - nada a enviar por quadro.
            // Orientada para a câmera: no software as faces de frente já olham para ela e as de dois
            // lados são viradas para ela.
            n = normalize(cross(dFdx(v_world), dFdy(v_world)));
            p0 = v_world;
            if (dot(u_eye - p0, n) < 0.0) n = -n;
        } else {
            n = normalize(v_nmat * texelFetch(u_tri_geo, at(u_geo_base + 2 * t), 0).xyz);
            p0 = (u_model * vec4(texelFetch(u_tri_geo, at(u_geo_base + 2 * t + 1), 0).xyz, 1.0)).xyz;
            if (u_params.y < 0.5 && dot(u_eye - p0, n) < 0.0) n = -n;  // face de dois lados
        }
        float ndl = dot(n, u_light);
        float kl = (u_hq == 1) ? u_ambient * (0.78 + 0.3 * n.y) + (1.0 - u_ambient) * clamp(ndl, 0.0, 1.0)
                               : u_ambient + (1.0 - u_ambient) * clamp(ndl, 0.0, 1.0);
        lit = min(vec3(255.0), base * kl);
        if (u_spec.x >= 0.0) {                                          // Phong: Ks·max(0, R·V)^n
            vec3 vd = normalize(u_eye - p0);
            vec3 r = 2.0 * ndl * n - u_light;
            lit = min(vec3(255.0), lit + 255.0 * u_spec.x * pow(max(dot(r, vd), 0.0), u_spec.y));
        }
    }
    if (u_dim > 0.0) lit = dimmed(lit);
    // fogk < 0: névoa de ALTURA (Renderer3D.mesh): densa rente ao chão, rala no alto - a base das montanhas
    // some na mesma névoa do chão em volta (antes ela parecia flutuar sobre uma faixa clara)
    float fk = u_params.z < 0.0 ? mix(1.0, -u_params.z, smoothstep(2.0, 45.0, v_world.y)) : u_params.z;
    float fog = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, u_fog.z) * fk;
    f_color = vec4(mix(lit, u_fog_color, fog) / 255.0, 1.0);
}
"""

GRASS_VS = "#version 330\n" + COMMON + """
uniform vec3 u_eye;
uniform float u_time;
uniform float u_range;        // grama só nas células a menos disto do jogador (eixo a eixo), como no software
in vec3 in_pos;
in vec4 in_cell;              // centro da célula (x, z), fase do vento, ponta (1) ou base (0)
out float v_depth;
void main() {
    vec3 p = in_pos;
    float sway = sin(u_time * 2.2 + in_cell.z) * 0.07 * in_cell.w;   // pontas balançando ao vento
    p.x += sway;
    p.z += sway * 0.6;
    v_depth = -(u_view * vec4(p, 1.0)).z;
    gl_Position = u_vp * vec4(p, 1.0);
    if (abs(in_cell.x - u_eye.x) >= u_range || abs(in_cell.y - u_eye.z) >= u_range)
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);                       // célula fora do alcance
}
"""

GRASS_FS = "#version 330\n" + COMMON + """
uniform sampler2D u_tri_col;
in float v_depth;
out vec4 f_color;
ivec2 at(int i) { return ivec2(i % """ + str(TW) + """, i / """ + str(TW) + """); }
void main() {
    vec3 c = texelFetch(u_tri_col, at(gl_PrimitiveID), 0).rgb;
    if (u_dim > 0.0) c = dimmed(c);
    float fog = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, u_fog.z);
    f_color = vec4(mix(c, u_fog_color, fog) / 255.0, 1.0);
}
"""

DECAL_VS = "#version 330\n" + COMMON + """
uniform vec3 u_o;
uniform vec3 u_u;
uniform vec3 u_v;
in vec2 in_uv;
out vec2 v_uv;
out float v_depth;
void main() {
    vec3 p = u_o + in_uv.x * u_u + in_uv.y * u_v;
    v_uv = in_uv;
    v_depth = -(u_view * vec4(p, 1.0)).z;
    gl_Position = u_vp * vec4(p, 1.0);
}
"""

DECAL_FS = "#version 330\n" + COMMON + """
uniform sampler2D u_tex;      // linha 0 = topo da imagem (v = 1)
uniform float u_light;
uniform int u_glow;
in vec2 v_uv;
in float v_depth;
out vec4 f_color;
void main() {
    vec4 t = texture(u_tex, vec2(v_uv.x, 1.0 - v_uv.y));
    if (u_glow == 1) {                                  // brilho mágico: soma cor·alfa (mistura aditiva)
        float f = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, 0.9);
        f_color = vec4(min(vec3(1.0), t.rgb * t.a * (1.0 - f) * u_light), 1.0);
        return;
    }
    if (t.a * 255.0 <= 100.0) discard;                   // recorte do pixel art (alfa > 100), como no software
    vec3 c = min(vec3(255.0), t.rgb * 255.0 * u_light);
    if (u_dim > 0.0) c = dimmed(c);
    float f = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, 0.85);
    f_color = vec4(mix(c, u_fog_color, f) / 255.0, 1.0);
}
"""

# Discos com o raio na tela do Renderer3D (partículas e esferas): um quadrado por instância, desenhado
# em coordenadas de tela, com a profundidade do centro.
DISC_VS = "#version 330\n" + COMMON + """
uniform vec2 u_screen;        // largura, altura da área 3D
uniform float u_focal;        // f · altura/2 (pixels por unidade a 1 m)
uniform float u_scale;        // 1 (partícula) ou 3 (esfera com halo)
in vec2 in_corner;
in vec3 i_pos;
in vec3 i_col;
in float i_size;
in vec2 i_flags;              // fogk, brilho (1 = não escurece sem o Sol); esferas: (0, 1)
out vec2 v_c;
out vec3 v_col;
out float v_px;
void main() {
    float depth = -(u_view * vec4(i_pos, 1.0)).z;
    float px = i_size * u_focal / depth;
    v_px = px;
    vec3 c = i_col;                                      // Renderer3D.particles: escurece e mistura a névoa
    if (u_dim > 0.0 && i_flags.y < 0.5) c = dimmed(c);
    float fog = clamp((depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, u_fog.z) * i_flags.x;
    v_col = floor(mix(c, u_fog_color, fog));
    v_c = in_corner * u_scale;
    vec4 clip = u_vp * vec4(i_pos, 1.0);
    float r = max(1.0, px) * u_scale;
    clip.xy += in_corner * r * 2.0 / u_screen * clip.w;
    gl_Position = clip;
}
"""

PARTICLE_FS = """
#version 330
in vec2 v_c;
in vec3 v_col;
in float v_px;
out vec4 f_color;
void main() {
    if (v_px > 1.0 && length(v_c) > 1.0) discard;        // disco (abaixo de 1 px: quadradinho)
    f_color = vec4(v_col / 255.0, 1.0);
}
"""

SPHERE_FS = """
#version 330
uniform int u_glow;
in vec2 v_c;
in vec3 v_col;
in float v_px;
out vec4 f_color;
void main() {
    float d = length(v_c);                               // em unidades do raio da esfera na tela
    if (d <= 0.5) f_color = vec4(255.0, 255.0, 230.0, 255.0) / 255.0;
    else if (d <= 1.0) f_color = vec4(v_col / 255.0, 1.0);
    else if (u_glow == 1 && d <= 3.0) f_color = vec4(v_col / 255.0, 70.0 / 255.0);
    else discard;
}
"""

SPRITE_VS = """
#version 330
in vec2 in_corner;            // 0..1
uniform vec4 u_rect;          // x0, y0, x1, y1 em NDC
uniform float u_z;            // profundidade em NDC
out vec2 v_uv;
void main() {
    v_uv = in_corner;
    gl_Position = vec4(mix(u_rect.x, u_rect.z, in_corner.x), mix(u_rect.y, u_rect.w, in_corner.y), u_z, 1.0);
}
"""

SPRITE_FS = """
#version 330
uniform sampler2D u_tex;
in vec2 v_uv;
out vec4 f_color;
void main() { f_color = texture(u_tex, v_uv); }
"""

LINE_VS = """
#version 330
uniform mat4 u_proj;          // flip_Y · P (os pontos já vêm no espaço da câmera, recortados no near)
in vec3 in_pos;
in vec3 in_col;
in float in_width;
out vec3 g_col;
out float g_width;
void main() { g_col = in_col; g_width = in_width; gl_Position = u_proj * vec4(in_pos, 1.0); }
"""

LINE_GS = """
#version 330
layout(lines) in;
layout(triangle_strip, max_vertices = 4) out;
uniform vec2 u_screen;
in vec3 g_col[];
in float g_width[];
out vec3 v_col;
void main() {                 // linha com espessura em pixels: um retângulo na tela
    vec4 a = gl_in[0].gl_Position, b = gl_in[1].gl_Position;
    vec2 d = (b.xy / b.w - a.xy / a.w) * u_screen;
    vec2 n = (length(d) > 1e-6) ? normalize(vec2(-d.y, d.x)) : vec2(0.0, 1.0);
    vec2 off = n * g_width[0] / u_screen;
    v_col = g_col[0];
    gl_Position = vec4(a.xy + off * a.w, a.zw); EmitVertex();
    gl_Position = vec4(a.xy - off * a.w, a.zw); EmitVertex();
    gl_Position = vec4(b.xy + off * b.w, b.zw); EmitVertex();
    gl_Position = vec4(b.xy - off * b.w, b.zw); EmitVertex();
    EndPrimitive();
}
"""

LINE_FS = """
#version 330
in vec3 v_col;
out vec4 f_color;
void main() { f_color = vec4(v_col / 255.0, 1.0); }
"""

SKY_VS = """
#version 330
in vec2 in_pos;
void main() { gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

SKY_FS = """
#version 330
uniform vec3 u_top;
uniform vec3 u_bot;
uniform float u_horizon;
uniform float u_view_y;
uniform float u_view_h;
uniform vec3 u_sun;
out vec4 f_color;
void main() {                 // Fase9.draw_sky: faixas de 4 px a partir do horizonte e o sol em 3 discos
    float yl = floor((gl_FragCoord.y - 0.5) / 4.0) * 4.0;
    float y = u_view_y + yl;
    float tt = clamp(1.0 - (u_horizon - y) / (u_view_h * 0.9), 0.0, 1.0);
    vec3 c = floor(u_top + (u_bot - u_top) * pow(tt, 1.6));
    if (u_sun.z > 0.5) {
        float d = distance(vec2(gl_FragCoord.x, u_view_y + gl_FragCoord.y), u_sun.xy);
        vec3 s = vec3(255.0, 244.0, 200.0);
        if (d <= 90.0) c = mix(c, s, 30.0 / 255.0);
        if (d <= 55.0) c = mix(c, s, 60.0 / 255.0);
        if (d <= 32.0) c = s;
    }
    f_color = vec4(c / 255.0, 1.0);
}
"""


# Água dos lagos (Fase IX): sombreada POR PIXEL. A malha é plana; o que dá forma às ondas é a normal,
# calculada no fragment shader como a derivada de uma soma de ondas senoidais direcionais (a parte da
# normal das ondas de Gerstner) mais ondulações finas de ruído. Com ela: Fresnel (Schlick) entre a cor do
# fundo e o reflexo do céu, brilho do Sol (Blinn-Phong), cáusticas no raso e espuma animada na margem.
WATER_VS = "#version 330\n" + COMMON + """
in vec3 in_pos;
in float in_u;                // 0 = centro do lago (fundo) .. 1 = margem
out vec3 v_world;
out float v_u;
out float v_depth;
void main() {
    v_world = in_pos;
    v_u = in_u;
    v_depth = -(u_view * vec4(in_pos, 1.0)).z;
    gl_Position = u_vp * vec4(in_pos, 1.0);
}
"""

WATER_FS = "#version 330\n" + COMMON + """
uniform vec3 u_eye;
uniform vec3 u_light;
uniform float u_time;
uniform vec3 u_sky_top;       // 0..255
uniform vec3 u_deep;
uniform vec3 u_shallow;
uniform float u_lake_depth;   // profundidade máxima da bacia (m)
in vec3 v_world;
in float v_u;
in float v_depth;
out vec4 f_color;

float hash(vec2 p) {          // hash sem seno (D. Hoskins): sin() com argumento grande perde precisão
    vec3 q = fract(vec3(p.xyx) * 0.1031);   // em float32 e o ruído vira quadrados
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float vnoise(vec2 p) {        // ruído de valor com interpolação suave
    vec2 i = floor(p), f = fract(p);
    vec2 w = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), w.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), w.x), w.y);
}
// altura h(p) = A·sin(k·(d·p) - w·t)  ->  gradiente = A·k·cos(...)·d ; normal = (-dh/dx, 1, -dh/dz)
vec2 wave(vec2 p, vec2 d, float k, float a, float w) {
    vec2 dn = normalize(d);
    return dn * (a * k * cos(k * dot(dn, p) - w * u_time));
}
void main() {
    vec2 p = v_world.xz;
    // ondas longas + ondulações curtas; as curtas somem com a distância (senão viram chuvisco na tela)
    float fine = 1.0 - smoothstep(10.0, 45.0, v_depth);
    vec2 g = wave(p, vec2(1.0, 0.35), 0.45, 0.07, 0.9)
           + wave(p, vec2(-0.6, 1.0), 0.70, 0.05, 1.2)
           + wave(p, vec2(0.25, -1.0), 1.30, 0.025, 1.8)
           + wave(p, vec2(-1.0, -0.4), 2.10, 0.014, 2.4)
           + fine * (wave(p, vec2(0.8, 0.9), 3.40, 0.008, 3.3)
                   + wave(p, vec2(-0.3, 0.95), 4.90, 0.005, 4.1)
                   + wave(p, vec2(0.95, -0.2), 6.70, 0.0035, 5.0)
                   + wave(p, vec2(-0.7, -0.7), 8.90, 0.0025, 6.2));
    float calm = 1.0 - 0.55 * smoothstep(0.75, 1.0, v_u);       // a margem é mais calma
    vec3 n = normalize(vec3(-g.x * calm, 1.0, -g.y * calm));

    vec3 vd = normalize(u_eye - v_world);
    bool below = u_eye.y < v_world.y;               // câmera debaixo d'água (mergulho): vê a superfície por baixo
    if (below) n = -n;
    float ndv = clamp(dot(n, vd), 0.0, 1.0);

    // TRANSMITÂNCIA (lei de Beer-Lambert): a luz que vem do fundo atravessa um caminho de água
    // L = profundidade / cos(ângulo com a vertical) e chega multiplicada por T = exp(-k·L). No raso (e olhando
    // de cima) quase toda passa e vê-se o fundo; no fundo, ou rasante, a água fica com a cor dela.
    float s = clamp((v_u - 0.15) / 0.85, 0.0, 1.0);
    float depth = u_lake_depth * (1.0 - s * s * (3.0 - 2.0 * s));       // = lake_depth(u) do Python
    float path = (below ? v_world.y - u_eye.y : depth) / max(abs(vd.y), 0.08);
    float T = exp(-0.42 * path);
    float sh = smoothstep(0.35, 1.0, v_u + 0.10 * (vnoise(p * 0.35) - 0.5));
    vec3 body = mix(u_deep, u_shallow, sh);          // cor da luz espalhada dentro da água
    body *= 0.86 + 0.28 * clamp(dot(n, u_light), 0.0, 1.0);
    // cáusticas: o Sol focado pelas ondas, vistas no fundo raso através da água
    float ca = vnoise(p * 1.6 + vec2(u_time * 0.5, -u_time * 0.3)) * vnoise(p * 1.9 - vec2(u_time * 0.4, u_time * 0.45));
    vec3 caust = vec3(70.0, 82.0, 70.0) * smoothstep(0.30, 0.55, ca) * (1.0 - u_dim) * T;

    // reflexo do céu na direção refletida: horizonte (cor da névoa) -> topo do céu
    vec3 r = reflect(-vd, n);
    vec3 sky = mix(u_fog_color, u_sky_top, pow(clamp(r.y, 0.0, 1.0), 0.55));
    float fres = clamp((0.02 + 0.98 * pow(1.0 - ndv, 5.0)) * 1.15, 0.0, 0.92);   // Schlick (água: F0 = 0,02)
    if (below) {                                     // por baixo: reflexão interna total fora do cone de Snell
        sky = mix(u_shallow * 1.6, u_deep * 0.6, smoothstep(0.55, 0.75, 1.0 - ndv));
        fres = smoothstep(0.6, 0.72, 1.0 - ndv);
        T = 0.75;
    }
    // cor final = reflexo·F + (1-F)·[água·(1-T) + fundo·T]. O "fundo·T" é o que já está no quadro: vai pela
    // mistura alfa (src·a + dst·(1-a)) com a = 1 - (1-F)·T
    vec3 P = sky * fres + (1.0 - fres) * ((1.0 - T) * body + caust);
    float a = 1.0 - (1.0 - fres) * T;

    // Sol: cintilação forte e estreita + halo largo (Blinn-Phong)
    vec3 hv = normalize(vd + u_light);
    float nh = clamp(dot(n, hv), 0.0, 1.0);
    if (!below) P += vec3(255.0, 246.0, 220.0) * (pow(nh, 900.0) * 6.0 + pow(nh, 90.0) * 0.35) * (1.0 - u_dim);

    // espuma: faixa da margem recortada por ruído em movimento e uma linha fina junto à areia
    float fn = vnoise(p * 1.3 + vec2(0.0, u_time * 0.25)) * 0.6 + vnoise(p * 3.1 - u_time * 0.4) * 0.4;
    float band = smoothstep(0.86, 0.985, v_u + 0.06 * sin(u_time * 1.3 + fn * 6.0));
    float foam = clamp(band * smoothstep(0.5, 0.66, fn) * 0.45 + smoothstep(0.98, 1.0, v_u) * 0.5, 0.0, 0.7);
    if (below) foam = 0.0;
    P = mix(P, vec3(238.0, 246.0, 248.0), foam);
    a = mix(a, 1.0, foam);

    P = min(P, vec3(255.0));
    if (u_dim > 0.0) P = dimmed(P);
    float fog = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, u_fog.z);
    P = P * (1.0 - fog) + u_fog_color * fog * a;       // névoa sobre a parte que a água põe no quadro
    a = max(a, 0.001);
    f_color = vec4(P / a / 255.0, a);
}
"""


def _fan(faces):
    """Faces de 3 ou mais vértices -> triângulos em leque (0, j, j+1), agrupados por tamanho de face.
    Devolve (índices dos triângulos (T, 3), face de cada triângulo, grupos (k, faces do grupo, matriz F))."""
    groups = {}
    for fi, f in enumerate(faces):
        groups.setdefault(len(f), []).append(fi)
    tris, owner, gl = [], [], []
    for k, fis in groups.items():
        F = np.array([faces[i] for i in fis], dtype=np.int64)
        fis = np.array(fis)
        gl.append((k, fis, F))
        for j in range(1, k - 1):
            tris.append(F[:, [0, j, j + 1]])
            owner.append(fis)
    return np.vstack(tris).astype(np.uint32), np.concatenate(owner), gl


def _face_geo(V, groups, nfaces):
    """Normal (a mesma regra do Renderer3D._face_normals) e primeiro vértice de cada face."""
    n = np.zeros((nfaces, 3))
    p0 = np.zeros((nfaces, 3))
    for k, fis, F in groups:
        P0 = V[F[:, 0]]
        if k == 3:
            a, b = V[F[:, 1]] - P0, V[F[:, 2]] - P0
        else:
            a, b = V[F[:, 2]] - P0, V[F[:, 3]] - V[F[:, 1]]
        n[fis] = np.cross(a, b)
        p0[fis] = P0
    return n, p0


def _tex_rows(count):
    return max(1, (count + TW - 1) // TW)


class TriAtlas:
    """Textura RGBA32F compartilhada (largura TW) onde cada malha ocupa uma FAIXA de texels.

    Neste driver (Intel), cada textura pequena custava ~2 MB de memória do processo; com duas texturas
    por malha eram ~600 MB. Num atlas só, a malha guarda (início, tamanho) da sua faixa, o shader soma o
    início ao número do triângulo, e a memória fica proporcional aos dados. Alocação por primeiro encaixe
    numa lista de espaços livres; sem espaço, o atlas dobra de altura (o conteúdo vem da cópia na CPU)."""

    def __init__(self, ctx, rows=64):
        self.ctx = ctx
        self.rows = rows
        self.shadow = np.zeros((rows * TW, 4), dtype=np.float32)
        self.tex = ctx.texture((TW, rows), 4, dtype='f4')
        self.free = [(0, rows * TW)]

    def alloc(self, n):
        n = max(1, int(n))
        for i, (st, sz) in enumerate(self.free):
            if sz >= n:
                if sz == n:
                    self.free.pop(i)
                else:
                    self.free[i] = (st + n, sz - n)
                return st
        self._grow(n)
        return self.alloc(n)

    def release(self, start, n):
        self.free.append((start, max(1, int(n))))
        self.free.sort()
        merged = []
        for st, sz in self.free:                      # junta faixas vizinhas
            if merged and merged[-1][0] + merged[-1][1] == st:
                merged[-1] = (merged[-1][0], merged[-1][1] + sz)
            else:
                merged.append((st, sz))
        self.free = merged

    def _grow(self, need):
        old = self.rows * TW
        rows = self.rows * 2
        while rows * TW - old < need:
            rows *= 2
        shadow = np.zeros((rows * TW, 4), dtype=np.float32)
        shadow[:old] = self.shadow
        self.shadow = shadow
        self.tex.release()
        self.tex = self.ctx.texture((TW, rows), 4, shadow.tobytes(), dtype='f4')
        self.release(old, rows * TW - old)
        self.rows = rows

    def write(self, start, data):
        n = len(data)
        self.shadow[start:start + n] = data
        y0, y1 = start // TW, (start + n - 1) // TW
        if y0 == y1:
            self.tex.write(np.ascontiguousarray(self.shadow[start:start + n]).tobytes(),
                           viewport=(start % TW, y0, n, 1))
        else:
            self.tex.write(self.shadow[y0 * TW:(y1 + 1) * TW].tobytes(), viewport=(0, y0, TW, y1 - y0 + 1))

    def release_all(self):
        self.tex.release()


def _set(prog, name, value):
    """Escreve um uniform se ele existir (o compilador remove os que o shader não usa)."""
    u = prog.get(name, None)
    if u is None:
        return
    if isinstance(value, (bytes, bytearray)):
        u.write(value)
    else:
        u.value = value


class GPURenderer3D(Renderer3D):
    """Mesma interface do Renderer3D; desenha na GPU com Z-buffer."""

    gpu = True

    def __init__(self, rect, fov=60.0, near=0.1, far=300.0, samples=0, readback='sync'):
        super().__init__(rect, fov, near, far)
        self.readback_mode = readback          # 'sync' (imagem do próprio quadro) ou 'pbo' (do quadro anterior)
        self._pbo = None
        try:
            import moderngl
        except Exception as e:
            raise GLUnavailable(f'ModernGL não instalado ({e})')
        t = time.perf_counter()
        try:
            self.ctx = moderngl.create_standalone_context(require=330)
        except Exception as e:
            raise GLUnavailable(f'contexto OpenGL 3.3 indisponível ({e})')
        self.mgl = moderngl
        self.init_ms = (time.perf_counter() - t) * 1000
        info = self.ctx.info
        self.info = {k: info.get(k) for k in ('GL_VENDOR', 'GL_RENDERER', 'GL_VERSION')}
        self.samples = 0
        self.released = False
        try:
            self._setup(samples)
        except Exception as e:
            self.ctx.release()
            raise GLUnavailable(f'falha ao preparar a GPU ({e})')

    # ------------------------------------------------------------------ preparo
    def _setup(self, samples):
        ctx = self.ctx
        self.p_mesh = ctx.program(vertex_shader=MESH_VS, fragment_shader=MESH_FS)
        self.p_grass = ctx.program(vertex_shader=GRASS_VS, fragment_shader=GRASS_FS)
        self.p_decal = ctx.program(vertex_shader=DECAL_VS, fragment_shader=DECAL_FS)
        self.p_part = ctx.program(vertex_shader=DISC_VS, fragment_shader=PARTICLE_FS)
        self.p_sph = ctx.program(vertex_shader=DISC_VS, fragment_shader=SPHERE_FS)
        self.p_sprite = ctx.program(vertex_shader=SPRITE_VS, fragment_shader=SPRITE_FS)
        self.p_line = ctx.program(vertex_shader=LINE_VS, geometry_shader=LINE_GS, fragment_shader=LINE_FS)
        self.p_sky = ctx.program(vertex_shader=SKY_VS, fragment_shader=SKY_FS)
        self.p_water = ctx.program(vertex_shader=WATER_VS, fragment_shader=WATER_FS)
        self.water_meshes = {}        # id(verts) -> buffers da malha de um lago
        _set(self.p_mesh, 'u_tri_col', 0)
        _set(self.p_mesh, 'u_tri_geo', 1)
        _set(self.p_grass, 'u_tri_col', 0)
        quad = np.array([0, 0, 1, 0, 0, 1, 1, 1], dtype='f4')         # tira de 2 triângulos (0..1)
        self.quad01 = ctx.buffer(quad.tobytes())
        corners = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype='f4')
        self.quad11 = ctx.buffer(corners.tobytes())
        self.vao_decal = ctx.vertex_array(self.p_decal, [(self.quad01, '2f', 'in_uv')])
        self.vao_sprite = ctx.vertex_array(self.p_sprite, [(self.quad01, '2f', 'in_corner')])
        tri = np.array([-1, -1, 3, -1, -1, 3], dtype='f4')
        self.vao_sky = ctx.vertex_array(self.p_sky, [(ctx.buffer(tri.tobytes()), '2f', 'in_pos')])
        self.inst_cap = 0
        self.line_cap = 0
        self.sph_buf = ctx.buffer(reserve=256 * 9 * 4, dynamic=True)
        self.sph_cap = 256
        self.vao_sph2 = ctx.vertex_array(self.p_sph, [(self.quad11, '2f', 'in_corner'),
                                                      (self.sph_buf, '3f 3f 1f 2f/i', 'i_pos', 'i_col', 'i_size', 'i_flags')])
        self._ensure_inst(4096)
        self._ensure_lines(256)
        self.col_atlas = TriAtlas(ctx)     # cor de cada triângulo de todas as malhas
        self.geo_atlas = TriAtlas(ctx)     # normal e primeiro vértice da face de cada triângulo
        self.meshes = {}              # id(verts) -> malha parada (buffers persistentes)
        self.topos = {}               # id(faces) -> topologia (triângulos, faces de cada triângulo)
        self.pool = {}                # (id(faces), n) -> buffers reaproveitados por malhas dinâmicas
        self.textures = {}            # id(imagem) -> textura de decalque
        self.sprites = {}             # chave do billboard -> textura
        self.grass = None
        self._seen, self._seen_prev = {}, {}
        self.frame = 0
        self.sky = None
        self.time = 0.0
        self.set_samples(samples)
        self.begin()

    def set_samples(self, samples):
        """Antisserrilhamento por amostragem múltipla (MSAA): 0, 2 ou 4 amostras por pixel."""
        ctx = self.ctx
        w, h = self.rect.size
        maxs = int(ctx.info.get('GL_MAX_SAMPLES', 0) or 0)
        samples = int(samples) if samples in (2, 4) and samples <= maxs else 0
        for name in ('fbo', 'fbo_ms'):
            fb = getattr(self, name, None)
            if fb is not None:
                for a in list(fb.color_attachments) + [fb.depth_attachment]:
                    a.release()
                fb.release()
        self.fbo = ctx.framebuffer(color_attachments=[ctx.renderbuffer((w, h), 4)],
                                   depth_attachment=ctx.depth_renderbuffer((w, h)))
        self.fbo_ms = None
        if samples:
            self.fbo_ms = ctx.framebuffer(color_attachments=[ctx.renderbuffer((w, h), 4, samples=samples)],
                                          depth_attachment=ctx.depth_renderbuffer((w, h), samples=samples))
        self.samples = samples

    def _ensure_inst(self, n):
        if n <= self.inst_cap:
            return
        ctx = self.ctx
        self.inst_cap = max(n, self.inst_cap * 2)
        if getattr(self, 'inst_buf', None) is not None:
            self.inst_buf.release()
            self.vao_part.release()
            self.vao_sph.release()
        self.inst_buf = ctx.buffer(reserve=self.inst_cap * 9 * 4, dynamic=True)
        fmt = [(self.quad11, '2f', 'in_corner'), (self.inst_buf, '3f 3f 1f 2f/i', 'i_pos', 'i_col', 'i_size', 'i_flags')]
        self.vao_part = ctx.vertex_array(self.p_part, fmt)
        self.vao_sph = ctx.vertex_array(self.p_sph, fmt)

    def _ensure_lines(self, n):
        if n <= self.line_cap:
            return
        self.line_cap = max(n, self.line_cap * 2)
        if getattr(self, 'line_buf', None) is not None:
            self.line_buf.release()
            self.vao_line.release()
        self.line_buf = self.ctx.buffer(reserve=self.line_cap * 2 * 7 * 4, dynamic=True)
        self.vao_line = self.ctx.vertex_array(self.p_line, [(self.line_buf, '3f 3f 1f', 'in_pos', 'in_col', 'in_width')])

    # --------------------------------------------------------- recursos da GPU
    def _topo(self, faces):
        key = id(faces)
        tp = self.topos.get(key)
        if tp is None or tp['faces'] is not faces:
            tris, owner, groups = _fan(faces)
            tp = {'faces': faces, 'tris': tris, 'owner': owner, 'groups': groups, 'nf': len(faces),
                  'alltri': all(k == 3 for k, _, _ in groups),
                  'ibo': self.ctx.buffer(tris.tobytes()), 'used': self.frame}
            if key in self.topos:
                self._free_topo(self.topos[key])
            self.topos[key] = tp
        tp['used'] = self.frame
        return tp

    def _free_topo(self, tp):
        tp['ibo'].release()

    def _tri_tex(self, rows):
        return self.ctx.texture((TW, rows), 4, dtype='f4')

    def _write_cols(self, e, tp, colors, color):
        if colors is None:
            e['use_tricol'] = 0.0
            e['cols_ref'] = None
            return
        e['use_tricol'] = 1.0
        if e.get('cols_ref') is colors and not isinstance(colors, np.ndarray):
            return
        c = np.asarray(colors, dtype=np.float32)
        if c.ndim == 1:
            c = np.tile(c, (tp['nf'], 1))
        data = np.zeros((len(tp['tris']), 4), dtype=np.float32)
        data[:, :3] = c[tp['owner']]
        self.col_atlas.write(e['col'], data)
        e['cols_ref'] = colors

    def _write_geo(self, e, tp, verts):
        n, p0 = _face_geo(verts, tp['groups'], tp['nf'])
        nt = len(tp['tris'])
        data = np.zeros((2 * nt, 4), dtype=np.float32)
        data[0::2, :3] = n[tp['owner']]
        data[1::2, :3] = p0[tp['owner']]
        self.geo_atlas.write(e['geo'], data)

    def _new_entry(self, verts, tp, dynamic):
        ctx = self.ctx
        nt = len(tp['tris'])
        vbo = ctx.buffer(reserve=max(12, len(verts) * 12), dynamic=dynamic)
        e = {'vbo': vbo, 'n': len(verts), 'tp': tp,
             'vao': ctx.vertex_array(self.p_mesh, [(vbo, '3f', 'in_pos')], tp['ibo']),
             'col': self.col_atlas.alloc(nt), 'geo': self.geo_atlas.alloc(2 * nt), 'nt': nt,
             'used': self.frame, 'cols_ref': None, 'use_tricol': 0.0}
        return e

    def _upload(self, e, verts, colors, color):
        e['vbo'].write(np.ascontiguousarray(verts, dtype=np.float32).tobytes())
        if not e.get('dnormal'):
            self._write_geo(e, e['tp'], verts)
        self._write_cols(e, e['tp'], colors, color)

    def _free_entry(self, e):
        for k in ('vao', 'vbo'):
            e[k].release()
        self.col_atlas.release(e['col'], e['nt'])
        self.geo_atlas.release(e['geo'], 2 * e['nt'])

    def mesh_entry(self, verts, faces, colors, color, static=False):
        """Malha na GPU: persistente se o mesmo array de vértices já foi desenhado antes (ou se for
        marcada static), senão buffers reaproveitados por topologia (malhas que mudam a cada quadro)."""
        key = id(verts)
        e = self.meshes.get(key)
        if e is not None and e['verts'] is verts and e['tp']['faces'] is faces:
            e['used'] = self.frame
            self._write_cols(e, e['tp'], colors, color)
            return e
        tp = self._topo(faces)
        prev = self._seen_prev.get(key)
        if static or (prev is not None and prev is verts):
            if e is not None:
                self._free_entry(e)
            e = self._new_entry(verts, tp, dynamic=False)
            e['verts'] = verts
            self._upload(e, verts, colors, color)
            self.meshes[key] = e
            return e
        self._seen[key] = verts
        slot = self._pool_slot.get(id(faces), 0)
        self._pool_slot[id(faces)] = slot + 1
        pk = (id(faces), slot)
        e = self.pool.get(pk)
        if e is None or e['tp'] is not tp or e['n'] != len(verts):
            if e is not None:
                self._free_entry(e)
            e = self._new_entry(verts, tp, dynamic=True)
            e['dnormal'] = tp['alltri']
            self.pool[pk] = e
        e['used'] = self.frame
        self._upload(e, verts, colors, color)
        return e

    def texture(self, tex, linear=False):
        key = id(tex)
        t = self.textures.get(key)
        if t is None or t['ref'] is not tex:
            if t is not None:
                t['tex'].release()
            arr = np.ascontiguousarray(np.asarray(tex, dtype=np.uint8).transpose(1, 0, 2))
            g = self.ctx.texture((arr.shape[1], arr.shape[0]), 4, arr.tobytes())
            f = self.mgl.LINEAR if linear else self.mgl.NEAREST
            g.filter = (f, f)
            g.repeat_x = g.repeat_y = False
            t = {'tex': g, 'ref': tex}
            self.textures[key] = t
        t['used'] = self.frame
        return t['tex']

    def _sprite(self, image_fn, flip):
        """Textura de um billboard: a imagem é pedida uma vez num tamanho de referência (256 px)."""
        code = getattr(image_fn, '__code__', None)
        key = (id(code), getattr(image_fn, '__defaults__', None), bool(flip))
        s = self.sprites.get(key)
        if s is None:
            import pygame
            img = image_fn(256, flip)
            data = pygame.image.tostring(img.convert_alpha() if pygame.display.get_surface() else img, 'RGBA')
            g = self.ctx.texture(img.get_size(), 4, data)
            g.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
            g.repeat_x = g.repeat_y = False
            s = {'tex': g, 'rw': img.get_width() / 256.0, 'rh': img.get_height() / 256.0}
            self.sprites[key] = s
        s['used'] = self.frame
        return s

    def warm_static(self, verts, faces, colors):
        """Envia já no carregamento uma malha parada (os blocos do cenário), para não engasgar no 1º uso."""
        self.mesh_entry(verts, faces, colors, None, static=True)

    def set_grass(self, cells):
        """Toda a grama numa malha só: posição, centro da célula, fase do vento e ponta/base por vértice.
        O balanço (deformação de vértices) passa para o vertex shader."""
        P, C, I, cols, off = [], [], [], [], 0
        for g in cells:
            v = np.asarray(g['v'], dtype=np.float32)
            tip = np.zeros(len(v), dtype=np.float32)
            tip[g['tips']] = 1.0
            ph = np.zeros(len(v), dtype=np.float32)          # fase do vento de cada ponta (como no software:
            ph[g['tips']] = g['ph']                          # v[tips] += sin(2,2·t + ph) · 0,07)
            cell = np.column_stack([np.full(len(v), g['c'][0]), np.full(len(v), g['c'][1]),
                                    ph, tip]).astype(np.float32)
            tris, owner, _ = _fan(g['f'])
            P.append(v)
            C.append(cell)
            I.append(tris + off)
            cols.append(np.asarray(g['col'], dtype=np.float32)[owner])
            off += len(v)
        P, C, I, cols = np.vstack(P), np.vstack(C), np.vstack(I).astype(np.uint32), np.vstack(cols)
        ctx = self.ctx
        vbo = ctx.buffer(np.hstack([P, C]).astype('f4').tobytes())
        ibo = ctx.buffer(I.tobytes())
        tex = self._tri_tex(_tex_rows(len(I)))
        data = np.zeros((tex.height * TW, 4), dtype=np.float32)
        data[:len(I), :3] = cols
        tex.write(data.tobytes())
        self.grass = {'vao': ctx.vertex_array(self.p_grass, [(vbo, '3f 4f', 'in_pos', 'in_cell')], ibo),
                      'vbo': vbo, 'ibo': ibo, 'tex': tex, 'n': len(I)}

    # ------------------------------------------------------------- primitivas
    def begin(self):
        super().begin()
        self.cmds = []                # malhas e decalques opacos: (camada, tipo, dados)
        self.glows = []
        self.parts = []
        self.spheres = []
        self.sprites_bg = []
        self.sprites_fg = []
        self.lines = []
        self.outlines = []
        self.draw_grass = None
        self.waters = []
        self._pool_slot = {}
        self.frame += 1

    def zbuffer_begin(self):          # o Z-buffer já vale para tudo
        pass

    def zbuffer_end(self, layer=1):
        pass

    def set_sky(self, top, bot, horizon, view_y, view_h, sun):
        self.sky = (top, bot, horizon, view_y, view_h, sun)

    def grass_draw(self, t, rng):
        self.draw_grass = (t, rng)

    def water(self, verts, tris, u, t, sky_top, deep, shallow, layer=0.4, depth=2.5):
        """Superfície de água sombreada por pixel (WATER_FS). verts (N x 3), tris (M x 3) e u (N): 0 no centro
        do lago, 1 na margem. A malha sobe para a GPU uma vez; por quadro só mudam o tempo e as cores."""
        e = self.water_meshes.get(id(verts))
        if e is None or e['verts'] is not verts:
            data = np.column_stack([np.asarray(verts, dtype='f4'), np.asarray(u, dtype='f4')]).astype('f4')
            vbo = self.ctx.buffer(data.tobytes())
            ibo = self.ctx.buffer(np.asarray(tris, dtype='u4').tobytes())
            e = {'verts': verts, 'vbo': vbo, 'ibo': ibo,
                 'vao': self.ctx.vertex_array(self.p_water, [(vbo, '3f 1f', 'in_pos', 'in_u')], ibo)}
            self.water_meshes[id(verts)] = e
        self.waters.append((layer, e, float(t), tuple(float(c) for c in sky_top),
                            tuple(float(c) for c in deep), tuple(float(c) for c in shallow), float(depth)))

    def mesh(self, verts, faces, model, color, light=True, cull=True, outline=None, layer=1, colors=None,
             fogk=1.0, static=False):
        verts = np.asarray(verts, dtype=float)
        if not len(faces):
            return
        M = I4 if model is None else np.asarray(model, dtype=float)
        # descarte pela esfera envolvente (igual ao Renderer3D), antes de qualquer envio. Para malhas já na
        # GPU, a caixa do objeto vem guardada: só o centro passa pela matriz de modelo.
        e = self.meshes.get(id(verts))
        if e is not None and e['verts'] is verts and 'box' in e:
            cl, half = e['box']
        else:
            lo, hi = verts.min(axis=0), verts.max(axis=0)
            cl, half = (lo + hi) / 2, float(np.linalg.norm(hi - lo)) / 2
        if model is None:
            c, r = cl, half
        else:
            c = cl @ M[:3, :3].T + M[:3, 3]
            r = half * max(1e-9, float(np.abs(M[:3, :3]).sum(axis=0).max()))
        if not self.visible(c, r):
            return
        e = self.mesh_entry(verts, faces, colors, color, static=static)
        if 'verts' in e and e['verts'] is verts:
            e['box'] = (cl, half)
        nt = len(e['tp']['tris'])
        self.stats['faces'] += len(faces)
        self.stats['drawn'] += nt
        params = (1.0 if light else 0.0, 1.0 if cull else 0.0, float(fogk), e['use_tricol'])
        self.cmds.append((layer, 'mesh', (e, M, params, tuple(color) + (0.0,), cull, 1 if e.get('dnormal') else 0)))
        if outline is not None:
            self.outlines.append((e, M, tuple(outline) + (1.0,)))

    def decal(self, origin, u_axis, v_axis, tex, layer=0.5, light=0.95, glow=False, depth_bias=0.0):
        o = np.asarray(origin, dtype=float)
        U = np.asarray(u_axis, dtype=float)
        Vv = np.asarray(v_axis, dtype=float)
        c = o + (U + Vv) / 2
        if not self.visible(c, float(np.linalg.norm(U + Vv)) / 2 + 0.1):
            return
        item = (o, U, Vv, tex, float(light))
        if glow:
            self.glows.append(item)
        else:
            self.cmds.append((layer, 'decal', item))

    def billboard(self, pos, image_fn, height, layer=1, flip=False):
        p = np.append(np.asarray(pos, dtype=float), 1.0) @ self.V.T
        if p[2] > -self.near:
            return None
        depth = -p[2]
        s = self._to_screen(p[None, :3])[0]
        f = 1 / math.tan(math.radians(self.fov) / 2)
        px = height * f * (self.rect.h / 2) / depth
        if px < 2 or px > 3000:
            return None
        R = self.rect
        if s[0] + px * 0.6 < R.left or s[0] - px * 0.6 > R.right or s[1] - px * 0.5 > R.bottom or s[1] + px * 0.5 < R.top:
            return None
        item = (s, px, image_fn, flip, depth)
        (self.sprites_bg if layer < 0 else self.sprites_fg).append(item)
        return (s[0], s[1], px)

    def sphere(self, pos, radius, color, layer=1, glow=True):
        self.spheres.append((np.asarray(pos, dtype=float), float(radius), color, glow))

    def particles(self, P, cols, sizes, layer=1.0, fogk=1.0, glow=False):
        """Só guarda os dados: névoa e escurecimento (as fórmulas do Renderer3D.particles) são aplicados no
        vertex shader, e todas as partículas do quadro vão para a GPU num envio só."""
        if len(P) == 0:
            return
        self.parts.append((P, cols, sizes, float(fogk), 1.0 if glow else 0.0))
        self.stats['parts'] = self.stats.get('parts', 0) + len(P)

    def line(self, a, b, color, width=1, layer=1, depth=None):
        """Recorte no plano near como no Renderer3D; o parâmetro depth (âncora do pintor) é ignorado:
        aqui a profundidade de cada pixel da linha vem do Z-buffer."""
        R, tr = self.V[:3, :3], self.V[:3, 3]            # V = [R | t] (cg.look_at)
        A = R @ np.asarray(a, dtype=float) + tr
        B = R @ np.asarray(b, dtype=float) + tr
        pa, pb = A, B
        zc = -self.near
        if pa[2] > zc and pb[2] > zc:
            return
        if pa[2] > zc or pb[2] > zc:
            t = (zc - pa[2]) / (pb[2] - pa[2])
            m = A + (B - A) * t
            A, B = (m, B) if pa[2] > zc else (A, m)
        self.lines.append((A, B, color, width))

    # ------------------------------------------------------------------ quadro
    def _globals(self, prog):
        flip = np.diag([1.0, -1.0, 1.0, 1.0])
        _set(prog, 'u_vp', (flip @ self.P @ self.V).astype('f4').T.tobytes())
        _set(prog, 'u_view', np.asarray(self.V, dtype='f4').T.tobytes())
        _set(prog, 'u_fog_color', tuple(float(c) for c in self.fog_color))
        _set(prog, 'u_fog', (float(self.fog_start), float(self.fog_end), float(self.fog_max)))
        _set(prog, 'u_dim', float(self.dim))

    def render(self, surf):
        """Executa os comandos do quadro na GPU e escreve a imagem na área 3D de surf."""
        if self.released:
            return
        ctx, mgl = self.ctx, self.mgl
        self.timing = {}
        t0 = time.perf_counter()
        target = self.fbo_ms or self.fbo
        target.use()
        w, h = self.rect.size
        ctx.viewport = (0, 0, w, h)
        ctx.clear(*[c / 255 for c in self.fog_color], 1.0, depth=1.0)
        ctx.front_face = 'cw'                    # o Y invertido na projeção troca o sentido das faces
        ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE | mgl.BLEND)
        target.depth_mask = True
        # 1. céu e nuvens de fundo (camada < 0): sem profundidade
        if self.sky is not None:
            top, bot, horizon, vy, vh, sun = self.sky
            sp = self.p_sky
            sp['u_top'].value = tuple(float(c) for c in top)
            sp['u_bot'].value = tuple(float(c) for c in bot)
            sp['u_horizon'].value = float(horizon)
            sp['u_view_y'].value = float(vy)
            sp['u_view_h'].value = float(vh)
            sp['u_sun'].value = (float(sun[0]), float(sun[1]), 1.0) if sun is not None else (0.0, 0.0, 0.0)
            self.vao_sky.render(mgl.TRIANGLES)
        ctx.enable(mgl.BLEND)
        ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        self._draw_sprites(self.sprites_bg, depth=False)
        ctx.disable(mgl.BLEND)
        # 2. opacos, por camada (camada < 1 = deslocamento de profundidade)
        ctx.enable(mgl.DEPTH_TEST)
        ctx.depth_func = '<='
        pm = self.p_mesh
        self._globals(pm)
        _set(pm, 'u_eye', tuple(float(x) for x in self.eye))
        _set(pm, 'u_light', tuple(float(x) for x in self.light))
        _set(pm, 'u_ambient', float(self.ambient))
        _set(pm, 'u_hq', 1 if self.hq else 0)
        _set(pm, 'u_spec', (float(self.spec[0]), float(self.spec[1])) if self.spec is not None else (-1.0, 1.0))
        pd = self.p_decal
        self._globals(pd)
        _set(pd, 'u_glow', 0)
        self.cmds.sort(key=lambda c: c[0])
        cull_on = None
        self.col_atlas.tex.use(0)
        self.geo_atlas.tex.use(1)
        for layer, kind, data in self.cmds:
            off = max(0.0, 1.0 - layer) * 4.0
            ctx.polygon_offset = (off, off)
            if kind == 'mesh':
                e, M, params, color, cull, dn = data
                if cull != cull_on:
                    (ctx.enable if cull else ctx.disable)(mgl.CULL_FACE)
                    cull_on = cull
                pm['u_model'].write(M.astype('f4').T.tobytes())
                pm['u_params'].value = params
                pm['u_color'].value = color
                pm['u_col_base'].value = e['col']
                pm['u_geo_base'].value = e['geo']
                pm['u_dnormal'].value = dn
                e['vao'].render(mgl.TRIANGLES)
            else:
                o, U, Vv, tex, light = data
                if cull_on:
                    ctx.disable(mgl.CULL_FACE)
                    cull_on = False
                pd['u_o'].value, pd['u_u'].value, pd['u_v'].value = tuple(o), tuple(U), tuple(Vv)
                pd['u_light'].value = light
                self.texture(tex).use(0)
                self.vao_decal.render(mgl.TRIANGLE_STRIP)
                self.col_atlas.tex.use(0)
        ctx.disable(mgl.CULL_FACE)
        ctx.polygon_offset = (0.0, 0.0)              # a grama é camada 1 no software: sem deslocamento
        if self.draw_grass is not None and self.grass is not None:
            pg = self.p_grass
            self._globals(pg)
            _set(pg, 'u_eye', tuple(float(x) for x in self.eye))
            _set(pg, 'u_time', float(self.draw_grass[0]))
            _set(pg, 'u_range', float(self.draw_grass[1]))
            self.grass['tex'].use(0)
            self.grass['vao'].render(mgl.TRIANGLES)
            self.stats['drawn'] += self.grass['n']
            self.col_atlas.tex.use(0)
        if self.waters:
            # lagos TRANSLÚCIDOS, depois de todos os opacos (o fundo da bacia já está no quadro): mistura alfa,
            # testam a profundidade mas não a escrevem
            pw = self.p_water
            self._globals(pw)
            _set(pw, 'u_eye', tuple(float(x) for x in self.eye))
            _set(pw, 'u_light', tuple(float(x) for x in self.light))
            target.depth_mask = False
            ctx.enable(mgl.BLEND)
            ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
            for layer, e, t, sky, deep, shallow, depth in self.waters:
                off = max(0.0, 1.0 - layer) * 4.0
                ctx.polygon_offset = (off, off)
                _set(pw, 'u_time', t)
                _set(pw, 'u_sky_top', sky)
                _set(pw, 'u_deep', deep)
                _set(pw, 'u_shallow', shallow)
                _set(pw, 'u_lake_depth', depth)
                e['vao'].render(mgl.TRIANGLES)
            ctx.disable(mgl.BLEND)
            target.depth_mask = True
            ctx.polygon_offset = (0.0, 0.0)
        # 3. contornos, partículas e linhas
        if self.outlines:
            ctx.wireframe = True
            ctx.polygon_offset = (-1.0, -1.0)
            for e, M, color in self.outlines:
                pm['u_model'].write(M.astype('f4').T.tobytes())
                pm['u_color'].value = color
                pm['u_col_base'].value = e['col']
                pm['u_geo_base'].value = e['geo']
                e['vao'].render(mgl.TRIANGLES)
            ctx.wireframe = False
        ctx.polygon_offset = (0.0, 0.0)
        f = 1 / math.tan(math.radians(self.fov) / 2)
        if self.parts:
            n = sum(len(it[0]) for it in self.parts)
            data = np.empty((n, 9), dtype=np.float32)
            i = 0
            for P, cols, sizes, fk, gl in self.parts:
                j = i + len(P)
                data[i:j, 0:3] = P
                data[i:j, 3:6] = cols
                data[i:j, 6] = sizes
                data[i:j, 7] = fk
                data[i:j, 8] = gl
                i = j
            self._ensure_inst(len(data))
            self.inst_buf.write(data.tobytes())
            pp = self.p_part
            self._globals(pp)
            _set(pp, 'u_screen', (float(w), float(h)))
            _set(pp, 'u_focal', f * h / 2)
            _set(pp, 'u_scale', 1.0)
            self.vao_part.render(mgl.TRIANGLE_STRIP, instances=len(data))
        if self.lines:
            n = len(self.lines)
            self._ensure_lines(n)
            arr = np.zeros((n, 2, 7), dtype=np.float32)
            for i, (A, B, col, wd) in enumerate(self.lines):
                arr[i, 0, :3], arr[i, 1, :3] = A, B
                arr[i, :, 3:6] = col
                arr[i, :, 6] = wd
            self.line_buf.write(arr.tobytes())
            pl = self.p_line
            _set(pl, 'u_proj', (np.diag([1.0, -1.0, 1.0, 1.0]) @ self.P).astype('f4').T.tobytes())
            _set(pl, 'u_screen', (float(w), float(h)))
            self.vao_line.render(mgl.LINES, vertices=2 * n)
        # 4. brilhos aditivos: testam a profundidade, não a escrevem
        target.depth_mask = False
        ctx.enable(mgl.BLEND)
        if self.glows:
            ctx.blend_func = mgl.ONE, mgl.ONE
            _set(pd, 'u_glow', 1)
            for o, U, Vv, tex, light in self.glows:
                pd['u_o'].value, pd['u_u'].value, pd['u_v'].value = tuple(o), tuple(U), tuple(Vv)
                pd['u_light'].value = light
                self.texture(tex, linear=True).use(0)
                self.vao_decal.render(mgl.TRIANGLE_STRIP)
        # 5. semitransparentes, de trás para frente
        ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        if self.spheres:
            self._draw_spheres(f, w, h)
        self._draw_sprites(self.sprites_fg, depth=True)
        target.depth_mask = True
        ctx.disable(mgl.BLEND | mgl.DEPTH_TEST)
        if self.fbo_ms is not None:
            ctx.copy_framebuffer(self.fbo, self.fbo_ms)
        t1 = time.perf_counter()
        self.timing['gpu_cmds'] = (t1 - t0) * 1000
        self._readback(surf)
        self.timing['readback'] = (time.perf_counter() - t1) * 1000
        self._collect()

    def _draw_spheres(self, f, w, h):
        items = []
        for pos, radius, col, glow in self.spheres:
            p = np.append(pos, 1.0) @ self.V.T
            if p[2] > -self.near:
                continue
            px = radius * f * (h / 2) / -p[2]
            if px < 0.5 or px > 2000:
                continue
            items.append((-p[2], pos, radius, col, glow))
        if not items:
            return
        items.sort(key=lambda it: -it[0])                 # de trás para frente (halo semitransparente)
        ps = self.p_sph
        self._globals(ps)
        _set(ps, 'u_screen', (float(w), float(h)))
        _set(ps, 'u_focal', f * h / 2)
        _set(ps, 'u_scale', 3.0)
        if len(items) > self.sph_cap:
            self.sph_cap = len(items) * 2
            self.sph_buf.orphan(self.sph_cap * 9 * 4)
        for glow in (True, False):
            sel = [it for it in items if bool(it[4]) == glow]
            if not sel:
                continue
            data = np.array([[*pos, *col, radius, 0.0, 1.0] for d, pos, radius, col, g in sel], dtype=np.float32)
            self.sph_buf.write(data.tobytes())
            _set(ps, 'u_glow', 1 if glow else 0)
            self.vao_sph2.render(self.mgl.TRIANGLE_STRIP, instances=len(sel))

    def _draw_sprites(self, items, depth):
        if not items:
            return
        ctx, mgl = self.ctx, self.mgl
        (ctx.enable if depth else ctx.disable)(mgl.DEPTH_TEST)
        R = self.rect
        n_, f_ = self.near, self.far
        for s, px, fn, flip, d in sorted(items, key=lambda it: -it[4]):
            sp = self._sprite(fn, flip)
            iw, ih = sp['rw'] * px, sp['rh'] * px
            x0, x1 = s[0] - iw / 2, s[0] + iw / 2
            y1 = s[1] + px * 0.5
            y0 = y1 - ih
            # tela (y para baixo, origem no topo da área 3D) -> NDC com o Y invertido da leitura
            X = lambda x: (x - R.x) / R.w * 2 - 1
            Y = lambda y: (y - R.y) / R.h * 2 - 1
            zn = ((f_ + n_) / (f_ - n_) * d - 2 * f_ * n_ / (f_ - n_)) / d
            self.p_sprite['u_rect'].value = (X(x0), Y(y0), X(x1), Y(y1))
            self.p_sprite['u_z'].value = float(zn)
            sp['tex'].use(0)
            self.vao_sprite.render(mgl.TRIANGLE_STRIP)
        ctx.enable(mgl.DEPTH_TEST)

    def _readback_pbo(self, reg_ptr, nbytes):
        """Leitura ASSÍNCRONA com dois Pixel Buffer Objects criados como GL_STREAM_READ: o quadro atual é
        copiado para um PBO sem esperar a GPU, e o PBO do quadro anterior (já pronto) é mapeado e copiado
        para a janela. A imagem 3D mostrada tem um quadro de atraso."""
        import ctypes
        from OpenGL import GL
        R = self.rect
        if self._pbo is None:
            self._pbo = [int(b) for b in GL.glGenBuffers(2)]
            for b in self._pbo:
                GL.glBindBuffer(GL.GL_PIXEL_PACK_BUFFER, b)
                GL.glBufferData(GL.GL_PIXEL_PACK_BUFFER, nbytes, None, GL.GL_STREAM_READ)
            GL.glBindBuffer(GL.GL_PIXEL_PACK_BUFFER, 0)
            self._pbo_i, self._pbo_ready = 0, False
        cur, prev = self._pbo[self._pbo_i], self._pbo[1 - self._pbo_i]
        GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self.fbo.glo)
        GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
        GL.glBindBuffer(GL.GL_PIXEL_PACK_BUFFER, cur)
        GL.glReadPixels(0, 0, R.w, R.h, GL.GL_BGRA, GL.GL_UNSIGNED_BYTE, ctypes.c_void_p(0))
        if self._pbo_ready:
            GL.glBindBuffer(GL.GL_PIXEL_PACK_BUFFER, prev)
            ptr = GL.glMapBufferRange(GL.GL_PIXEL_PACK_BUFFER, 0, nbytes, GL.GL_MAP_READ_BIT)
            if ptr:
                ctypes.memmove(reg_ptr, ptr, nbytes)
            GL.glUnmapBuffer(GL.GL_PIXEL_PACK_BUFFER)
        GL.glBindBuffer(GL.GL_PIXEL_PACK_BUFFER, 0)
        self._pbo_i = 1 - self._pbo_i
        self._pbo_ready = True

    def _readback(self, surf):
        """A imagem vai direto para a memória da janela (formato XRGB: bytes B,G,R,X), sem cópia
        intermediária: glReadPixels com GL_BGRA (PyOpenGL). Sem PyOpenGL, ou numa superfície em outro
        formato, usa a leitura do ModernGL e um blit opaco."""
        import pygame
        R = self.rect
        ok = (surf.get_bytesize() == 4 and surf.get_pitch() == surf.get_width() * 4 and R.x == 0
              and R.w == surf.get_width() and surf.get_masks()[:3] == (0xff0000, 0xff00, 0xff))
        if ok and getattr(self, '_pyogl', None) is not False:
            try:
                import ctypes
                from OpenGL import GL
                arr = pygame.surfarray.pixels2d(surf)
                reg = arr.T[R.top:R.bottom]
                if self.readback_mode == 'pbo':
                    self._readback_pbo(reg.ctypes.data, reg.nbytes)
                    del reg, arr
                    self._pyogl = True
                    self.readback_path = 'PBO duplo GL_STREAM_READ (1 quadro de atraso)'
                    return
                GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self.fbo.glo)
                GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
                GL.glReadPixels(0, 0, R.w, R.h, GL.GL_BGRA, GL.GL_UNSIGNED_BYTE, ctypes.c_void_p(reg.ctypes.data))
                del reg, arr
                self._pyogl = True
                self.readback_path = 'glReadPixels GL_BGRA (PyOpenGL)'
                return
            except ImportError:
                self._pyogl = False
        data = self.fbo.read(components=4, alignment=1)
        img = pygame.image.frombuffer(data, R.size, 'RGBX')
        surf.blit(img, R.topleft)
        self.readback_path = 'ModernGL read + blit opaco'

    def _collect(self):
        """Libera da GPU o que não é usado há EVICT_FRAMES quadros (malhas, topologias, texturas)."""
        self._seen_prev, self._seen = self._seen, {}
        if self.frame % 120:
            return
        old = self.frame - EVICT_FRAMES
        for store, free in ((self.meshes, self._free_entry), (self.pool, self._free_entry)):
            for k in [k for k, e in store.items() if e['used'] < old]:
                free(store.pop(k))
        for k in [k for k, t in self.textures.items() if t.get('used', 0) < old]:
            self.textures.pop(k)['tex'].release()
        for k in [k for k, s in self.sprites.items() if s.get('used', 0) < old]:
            self.sprites.pop(k)['tex'].release()
        used_topos = {id(e['tp']) for e in list(self.meshes.values()) + list(self.pool.values())}
        for k in [k for k, tp in self.topos.items() if tp['used'] < old and id(tp) not in used_topos]:
            self._free_topo(self.topos.pop(k))

    def gpu_resources(self):
        """Contagem do que está alocado na GPU (para os testes de vazamento)."""
        def nbytes(e):
            return e['vbo'].size
        mb = sum(nbytes(e) for e in list(self.meshes.values()) + list(self.pool.values()))
        mb += sum(tp['ibo'].size for tp in self.topos.values())
        mb += sum(t['tex'].width * t['tex'].height * 4 for t in self.textures.values())
        mb += (self.col_atlas.rows + self.geo_atlas.rows) * TW * 16
        return {'malhas': len(self.meshes), 'dinamicas': len(self.pool), 'topologias': len(self.topos),
                'texturas': len(self.textures), 'sprites': len(self.sprites),
                'atlas_linhas': (self.col_atlas.rows, self.geo_atlas.rows), 'MB': mb / 1e6}

    def release(self):
        """Libera tudo da GPU (ao sair da fase ou trocar de renderizador)."""
        if self.released:
            return
        self.released = True
        try:
            self.ctx.release()
        except Exception:
            pass
        self.meshes, self.pool, self.topos, self.textures, self.sprites = {}, {}, {}, {}, {}
        self.water_meshes = {}
