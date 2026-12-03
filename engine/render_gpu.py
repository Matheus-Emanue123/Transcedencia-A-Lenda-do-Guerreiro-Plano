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

Planícia "transcendida" (depois do Limbo), ligada por fx_shadows / fx_reflect e pelas malhas texturizadas:
  * SHADOW MAPPING: antes do quadro, a cena é desenhada do ponto de vista do Sol (projeção ortográfica
    P_L · V_L numa caixa em volta do que a câmera vê) só com profundidade, num mapa de 2048 x 2048. No
    quadro, cada pixel é levado ao espaço da luz pela mesma matriz e comparado com o mapa: se há algo mais
    perto do Sol, está na sombra. A comparação é feita em 3 x 3 vizinhos (PCF) para a borda ficar suave, e
    o ponto é deslocado um pouco ao longo da normal para evitar a "acne" de sombra;
  * REFLEXÃO PLANAR na água: a cena é desenhada de novo, em meia resolução, com a câmera espelhada no plano
    dos lagos (V · R_y=h, onde R reflete y -> 2h - y) e com um plano de recorte que descarta o que está
    abaixo da água. A água lê essa imagem na própria posição de tela, deslocada pela normal das ondas, e a
    usa no lugar do céu no termo de reflexão de Fresnel;
  * MALHAS TEXTURIZADAS (árvores e arbustos da Quaternius): posição, normal por vértice e coordenadas de
    textura; a folhagem é recortada pelo alfa da textura (discard), iluminada dos dois lados com um pouco de
    luz atravessando as folhas, balança ao vento no vertex shader (deslocamento proporcional ao quadrado da
    altura: o tronco fica parado) e é desenhada por INSTANCIAMENTO (uma chamada por modelo, com a matriz de
    cada árvore num buffer de instâncias).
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

SHADOW_GLSL = """
uniform sampler2D u_sky;      // panorama equirretangular do céu (Planícia transcendida)
uniform float u_sky_off;      // giro do panorama: o Sol da foto alinhado com a luz do jogo
vec2 equirect(vec3 d) {       // direção -> (u, v) no panorama: longitude e colatitude
    return vec2(fract(atan(d.z, d.x) / 6.2831853 + u_sky_off), acos(clamp(d.y, -1.0, 1.0)) / 3.1415927);
}
float g_hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float g_noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 w = f * f * (3.0 - 2.0 * f);
    return mix(mix(g_hash(i), g_hash(i + vec2(1, 0)), w.x), mix(g_hash(i + vec2(0, 1)), g_hash(i + vec2(1, 1)), w.x), w.y);
}
uniform int u_look;           // 1: Planícia transcendida (luz de céu hemisférica + Sol quente, sem limite em 255)
uniform vec3 u_sun_col;       // cor/intensidade do Sol (multiplica o difuso)
uniform vec3 u_sky_amb;       // luz ambiente vinda do céu (normais para cima)
uniform vec3 u_gnd_amb;       // luz rebatida do chão (normais para baixo)
vec3 hemi(vec3 n, float diff, float sh, float ao) {
    // ILUMINAÇÃO HEMISFÉRICA: o ambiente é a mistura céu/chão pela inclinação da normal; o Sol entra pelo
    // termo de Lambert, atenuado pela sombra (shadow map)
    vec3 amb = mix(u_gnd_amb, u_sky_amb, n.y * 0.5 + 0.5) * ao;
    return amb + u_sun_col * diff * sh;
}
uniform int u_shadow_on;
uniform mat4 u_shadow_vp;     // P_L · V_L (Sol)
uniform sampler2DShadow u_shadow_map;
uniform float u_shadow_texel;
uniform int u_clip_on;        // reflexão planar: descarta o que está abaixo do plano da água
uniform float u_clip_y;
float shadow_at(vec3 wp, vec3 n) {
    if (u_shadow_on == 0) return 1.0;
    vec4 q = u_shadow_vp * vec4(wp + n * 0.08, 1.0);
    vec3 s = q.xyz / q.w * 0.5 + 0.5;
    if (s.x <= 0.0 || s.x >= 1.0 || s.y <= 0.0 || s.y >= 1.0 || s.z >= 1.0) return 1.0;
    float sum = 0.0;
    for (int i = -1; i <= 1; i++)
        for (int j = -1; j <= 1; j++)
            sum += texture(u_shadow_map, vec3(s.xy + vec2(i, j) * u_shadow_texel, s.z - 0.0012));
    float edge = smoothstep(0.0, 0.08, min(min(s.x, 1.0 - s.x), min(s.y, 1.0 - s.y)));
    return mix(1.0, sum / 9.0, edge);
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

MESH_FS = "#version 330\n" + COMMON + SHADOW_GLSL + """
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
uniform int u_ground;         // 1: gramado, 2: caminho de terra (Planícia transcendida: textura de detalhe)
uniform sampler2D u_detail_g;
uniform sampler2D u_detail_p;
in vec3 v_world;
in float v_depth;
flat in mat3 v_nmat;
out vec4 f_color;
ivec2 at(int i) { return ivec2(i % """ + str(TW) + """, i / """ + str(TW) + """); }
void main() {
    if (u_clip_on == 1 && v_world.y < u_clip_y) discard;
    int t = gl_PrimitiveID;
    vec3 base = u_params.w > 0.5 ? texelFetch(u_tri_col, at(u_col_base + t), 0).rgb : u_color.rgb;
    if (u_color.a > 0.5) { f_color = vec4(u_color.rgb / 255.0, 1.0); return; }
    if (u_ground > 0 && u_look == 1) {
        // TEXTURA DE DETALHE + RUÍDO: o relevo vem de uma foto (só a luminância, em duas escalas, para a repetição
        // não aparecer) e a cor é a do jogo, variando entre um verde vivo e um verde-amarelado por ruído de valor -
        // some com os "quadradões" de cor por face da malha do terreno
        vec2 w = v_world.xz;
        if (u_ground == 1) {
            float grassy = smoothstep(4.0, 22.0, base.g - max(base.r, base.b));     // o fundo dos lagos (areia) fica
            float d = texture(u_detail_g, w / 3.2).r * 0.6 + texture(u_detail_g, w / 13.0).r * 0.4;
            float n = g_noise(w * 0.032) * 0.65 + g_noise(w * 0.13) * 0.35;
            vec3 g = mix(vec3(70.0, 138.0, 52.0), vec3(122.0, 158.0, 64.0), smoothstep(0.32, 0.78, n));
            g = mix(g, vec3(58.0, 120.0, 50.0), smoothstep(0.62, 0.9, g_noise(w * 0.07 + 9.0)) * 0.5);
            base = mix(base * (0.75 + 0.5 * d), g * (0.62 + 0.76 * d), grassy);
        } else {
            float d = texture(u_detail_p, w / 2.4).r * 0.7 + texture(u_detail_p, w / 9.0).r * 0.3;
            base = base * (0.66 + 0.68 * d) * vec3(1.04, 0.98, 0.9);
        }
    }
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
        float sh = ndl > 0.0 ? shadow_at(v_world, n) : 1.0;            // shadow mapping (Planícia transcendida)
        float kl = (u_hq == 1) ? u_ambient * (0.78 + 0.3 * n.y) + (1.0 - u_ambient) * clamp(ndl, 0.0, 1.0) * sh
                               : u_ambient + (1.0 - u_ambient) * clamp(ndl, 0.0, 1.0) * sh;
        lit = min(vec3(255.0), base * kl);
        if (u_look == 1) lit = base * hemi(n, clamp(ndl, 0.0, 1.0), sh, 1.0);
        if (u_spec.x >= 0.0) {                                          // Phong: Ks·max(0, R·V)^n
            vec3 vd = normalize(u_eye - p0);
            vec3 r = 2.0 * ndl * n - u_light;
            vec3 sp = 255.0 * u_spec.x * sh * pow(max(dot(r, vd), 0.0), u_spec.y) * (u_look == 1 ? u_sun_col : vec3(1.0));
            lit = u_look == 1 ? lit + sp : min(vec3(255.0), lit + sp);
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
uniform sampler2D u_refl;     // cena espelhada no plano da água (reflexão planar)
uniform int u_sky_on;
uniform sampler2D u_skyw;     // panorama do céu (para o reflexo do céu)
uniform float u_sky_offw;
uniform int u_refl_on;
uniform vec2 u_screen;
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
    if (u_sky_on == 1 && !below) {
        vec3 rd = normalize(vec3(r.x, max(r.y, 0.02), r.z));
        sky = texture(u_skyw, vec2(fract(atan(rd.z, rd.x) / 6.2831853 + u_sky_offw), acos(rd.y) / 3.1415927)).rgb * 255.0;
    }
    if (u_refl_on == 1 && !below) {                  // o mundo refletido (castelo, árvores) no lugar do céu
        vec2 suv = gl_FragCoord.xy / u_screen + n.xz * 0.035;
        vec4 rc = texture(u_refl, clamp(suv, vec2(0.002), vec2(0.998)));
        sky = mix(sky, rc.rgb * 255.0, rc.a);
    }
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


TEX_VS = "#version 330\n" + COMMON + """
uniform float u_time;
uniform float u_fade;         // > 0: a instância encolhe até sumir perto deste raio (vegetação rasteira)
uniform vec3 u_eye;
in vec3 in_pos;
in vec3 in_nrm;
in vec2 in_uv;
in float in_ao;
out float v_ao;
in vec4 i_m0;
in vec4 i_m1;
in vec4 i_m2;
in vec4 i_m3;
in vec2 i_wind;               // força do vento, fase
out vec3 v_world;
out vec3 v_nrm;
out vec2 v_uv;
out float v_depth;
void main() {
    mat4 M = mat4(i_m0, i_m1, i_m2, i_m3);
    vec3 p = in_pos;
    if (u_fade > 0.0) p *= 1.0 - smoothstep(u_fade * 0.6, u_fade, distance(i_m3.xz, u_eye.xz));
    float k = p.y * p.y * i_wind.x;           // altura² (modelo de altura 1): o tronco não balança
    p.x += k * (0.030 * sin(u_time * 1.3 + i_wind.y) + 0.010 * sin(u_time * 3.3 + i_wind.y * 2.0 + p.y * 9.0));
    p.z += k * (0.022 * sin(u_time * 1.05 + i_wind.y * 1.7) + 0.008 * sin(u_time * 2.9 + p.x * 11.0));
    vec4 w = M * vec4(p, 1.0);
    v_world = w.xyz;
    v_nrm = mat3(M) * in_nrm;
    v_uv = in_uv;
    v_ao = in_ao;
    v_depth = -(u_view * w).z;
    gl_Position = u_vp * w;
}
"""

TEX_FS = "#version 330\n" + COMMON + SHADOW_GLSL + """
uniform sampler2D u_tex;
uniform int u_use_tex;
uniform vec3 u_base;          // cor do material (0..1)
uniform int u_alpha;          // folhagem recortada pelo alfa
uniform vec3 u_eye;
uniform vec3 u_light;
uniform float u_ambient;
in vec3 v_world;
in vec3 v_nrm;
in vec2 v_uv;
in float v_ao;
in float v_depth;
out vec4 f_color;
void main() {
    if (u_clip_on == 1 && v_world.y < u_clip_y) discard;
    vec4 c = u_use_tex == 1 ? texture(u_tex, v_uv) : vec4(1.0);
    if (u_alpha == 1 && c.a < 0.42) discard;
    vec3 base = c.rgb * u_base * 255.0;
    vec3 n = normalize(v_nrm);
    if (dot(u_eye - v_world, n) < 0.0) n = -n;          // folhas: os dois lados
    float ndl = dot(n, u_light);
    // folhagem: luz "embrulhada" (parte atravessa as folhas) - sem o lado de trás totalmente escuro
    float diff = u_alpha == 1 ? clamp(ndl * 0.55 + 0.45, 0.0, 1.0) : clamp(ndl, 0.0, 1.0);
    float sh = shadow_at(v_world, n);
    float ao = mix(u_alpha == 1 ? 0.66 : 0.45, 1.0, v_ao);   // COLOR_0 do MegaKit: base do tronco e da grama mais escura
    float kl = u_ambient * (0.78 + 0.3 * n.y) * ao + (1.0 - u_ambient) * diff * sh;
    vec3 lit = min(vec3(255.0), base * kl);
    if (u_look == 1) lit = base * hemi(n, diff, sh, ao) * mix(0.8, 1.0, ao);
    if (u_dim > 0.0) lit = dimmed(lit);
    float fog = clamp((v_depth - u_fog.x) / (u_fog.y - u_fog.x), 0.0, u_fog.z);
    f_color = vec4(mix(lit, u_fog_color, fog) / 255.0, 1.0);
}
"""

SHD_VS = """
#version 330
uniform mat4 u_lvp;
uniform mat4 u_model;
in vec3 in_pos;
void main() { gl_Position = u_lvp * u_model * vec4(in_pos, 1.0); }
"""

SHDT_VS = """
#version 330
uniform mat4 u_lvp;
uniform float u_time;
in vec3 in_pos;
in vec2 in_uv;
in vec4 i_m0;
in vec4 i_m1;
in vec4 i_m2;
in vec4 i_m3;
in vec2 i_wind;
out vec2 v_uv;
void main() {
    mat4 M = mat4(i_m0, i_m1, i_m2, i_m3);
    vec3 p = in_pos;
    float k = p.y * p.y * i_wind.x;
    p.x += k * (0.030 * sin(u_time * 1.3 + i_wind.y) + 0.010 * sin(u_time * 3.3 + i_wind.y * 2.0 + p.y * 9.0));
    p.z += k * (0.022 * sin(u_time * 1.05 + i_wind.y * 1.7) + 0.008 * sin(u_time * 2.9 + p.x * 11.0));
    v_uv = in_uv;
    gl_Position = u_lvp * M * vec4(p, 1.0);
}
"""

SHD_FS = """
#version 330
void main() { }
"""

SHDT_FS = """
#version 330
uniform sampler2D u_tex;
uniform int u_alpha;
in vec2 v_uv;
void main() { if (u_alpha == 1 && texture(u_tex, v_uv).a < 0.42) discard; }
"""

SKYBOX_VS = """
#version 330
in vec2 in_pos;
out vec2 v_ndc;
void main() { v_ndc = in_pos; gl_Position = vec4(in_pos, 0.9999, 1.0); }
"""

SKYBOX_FS = """
#version 330
uniform mat4 u_inv_vp;        // inversa de (flip · P · V): do pixel à direção do raio
uniform vec3 u_eye;
uniform sampler2D u_sky;
uniform float u_sky_off;
uniform float u_gain;
uniform vec3 u_fog_color;
in vec2 v_ndc;
out vec4 f_color;
void main() {
    vec4 p = u_inv_vp * vec4(v_ndc, 1.0, 1.0);
    vec3 d = normalize(p.xyz / p.w - u_eye);
    vec2 uv = vec2(fract(atan(d.z, d.x) / 6.2831853 + u_sky_off), acos(clamp(d.y, -1.0, 1.0)) / 3.1415927);
    vec3 c = textureLod(u_sky, uv, 0.0).rgb * u_gain;
    // perto do horizonte o céu some na mesma névoa do mundo (as montanhas ao longe não "descolam")
    c = mix(c, u_fog_color / 255.0, (1.0 - smoothstep(0.0, 0.16, d.y)) * 0.85);
    f_color = vec4(c, 1.0);
}
"""

POST_VS = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() { v_uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

# OCLUSÃO DE AMBIENTE EM TELA (SSAO só com a profundidade): para cada pixel, amostras numa espiral em volta;
# vizinhos bem mais perto da câmera (mas não longe demais, para não escurecer o fundo atrás de um objeto)
# contam como algo que bloqueia a luz ambiente
AO_FS = """
#version 330
uniform sampler2D u_depth;
uniform vec2 u_px;
uniform float u_near;
uniform float u_far;
uniform float u_focal;
in vec2 v_uv;
out vec4 f_color;
float lin(float d) { float z = d * 2.0 - 1.0; return 2.0 * u_near * u_far / (u_far + u_near - z * (u_far - u_near)); }
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void main() {
    float d = texture(u_depth, v_uv).r;
    if (d >= 0.99999) { f_color = vec4(1.0); return; }
    float z = lin(d);
    float r = clamp(1.3 * u_focal / z, 2.0, 46.0);
    float occ = 0.0;
    // rotação da espiral num padrão 4 x 4 (o borrão da composição apaga o padrão; ruído puro virava chuvisco)
    ivec2 ip = ivec2(gl_FragCoord.xy) % 4;
    float rot = float(ip.x * 4 + ip.y) * 0.3927;
    for (int i = 0; i < 12; i++) {
        float a = float(i) * 2.39996 + rot;
        float rr = r * (float(i) + 0.5) / 12.0;
        vec2 o = vec2(cos(a), sin(a)) * rr * u_px;
        float dz = z - lin(texture(u_depth, v_uv + o).r);
        occ += smoothstep(0.06, 0.4, dz) * (1.0 - smoothstep(1.5, 3.5, dz));
    }
    float ao = 1.0 - occ / 12.0 * 0.9;
    ao = mix(ao, 1.0, smoothstep(35.0, 70.0, z));                 // longe (montanhas, nuvens) não há oclusão
    f_color = vec4(vec3(ao), 1.0);
}
"""

BRIGHT_FS = """
#version 330
uniform sampler2D u_col;
uniform float u_threshold;
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec3 c = texture(u_col, v_uv).rgb;
    float l = dot(c, vec3(0.299, 0.587, 0.114));
    f_color = vec4(c * smoothstep(u_threshold, u_threshold + 0.45, l), 1.0);
}
"""

BLUR_FS = """
#version 330
uniform sampler2D u_src;
uniform vec2 u_dir;           // passo de 1 texel na direção do borrão (separável: horizontal, depois vertical)
in vec2 v_uv;
out vec4 f_color;
void main() {
    vec3 c = texture(u_src, v_uv).rgb * 0.227027;
    c += (texture(u_src, v_uv + u_dir * 1.384615).rgb + texture(u_src, v_uv - u_dir * 1.384615).rgb) * 0.316216;
    c += (texture(u_src, v_uv + u_dir * 3.230769).rgb + texture(u_src, v_uv - u_dir * 3.230769).rgb) * 0.070270;
    f_color = vec4(c, 1.0);
}
"""

# composição final: suavização de bordas (FXAA simplificado), oclusão, brilho (bloom), exposição, curva de
# tons filmica (ACES ajustada), saturação, correção de cor quente e vinheta
COMPOSITE_FS = """
#version 330
uniform sampler2D u_col;
uniform sampler2D u_ao;
uniform sampler2D u_bloom;
uniform vec2 u_px;
uniform float u_exposure;
uniform float u_bloom_k;
uniform float u_ao_k;
in vec2 v_uv;
out vec4 f_color;
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 aces(vec3 x) { return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
void main() {
    vec3 c = texture(u_col, v_uv).rgb;
    vec3 n = texture(u_col, v_uv + vec2(0.0, u_px.y)).rgb, s = texture(u_col, v_uv - vec2(0.0, u_px.y)).rgb;
    vec3 e = texture(u_col, v_uv + vec2(u_px.x, 0.0)).rgb, w = texture(u_col, v_uv - vec2(u_px.x, 0.0)).rgb;
    float lc = luma(c), ln = luma(n), ls = luma(s), le = luma(e), lw = luma(w);
    float lmax = max(lc, max(max(ln, ls), max(le, lw))), lmin = min(lc, min(min(ln, ls), min(le, lw)));
    float edge = clamp(((lmax - lmin) / max(lmax, 0.06) - 0.25) * 1.6, 0.0, 1.0);
    c = mix(c, (n + s + e + w + c) * 0.2, edge * 0.6);
    // oclusão (borrada 4 amostras), brilho e exposição
    float ao = 0.0;
    for (int i = -2; i <= 2; i++)
        for (int j = -2; j <= 2; j++)
            ao += texture(u_ao, v_uv + u_px * vec2(float(i), float(j)) * 1.6).r;
    ao /= 25.0;
    c *= mix(1.0, ao, u_ao_k);
    c += texture(u_bloom, v_uv).rgb * u_bloom_k;
    c = aces(c * u_exposure);
    float l = luma(c);
    c = mix(vec3(l), c, 1.26);                                     // um pouco mais de saturação
    c *= vec3(1.035, 1.0, 0.955);                                  // luz quente
    c += vec3(-0.01, 0.0, 0.025) * (1.0 - smoothstep(0.0, 0.5, l));   // sombras levemente azuladas
    vec2 q = v_uv - 0.5;
    c *= 1.0 - 0.22 * pow(clamp(length(q) * 1.35, 0.0, 1.0), 2.4);  // vinheta
    f_color = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""

SHADOW_SIZE = 2048
SHADOW_R = 55.0               # meia largura da caixa de sombra (m)
TINST_MAX = 16384             # instâncias por modelo texturizado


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
        # Planícia transcendida: malhas texturizadas, mapa de sombra do Sol e reflexão planar
        self.p_tex = ctx.program(vertex_shader=TEX_VS, fragment_shader=TEX_FS)
        self.p_shd = ctx.program(vertex_shader=SHD_VS, fragment_shader=SHD_FS)
        self.p_shdt = ctx.program(vertex_shader=SHDT_VS, fragment_shader=SHDT_FS)
        for prog in (self.p_mesh, self.p_tex):
            _set(prog, 'u_shadow_map', 3)
            _set(prog, 'u_shadow_on', 0)
            _set(prog, 'u_clip_on', 0)
        _set(self.p_tex, 'u_tex', 0)
        _set(self.p_shdt, 'u_tex', 0)
        _set(self.p_water, 'u_refl', 4)
        _set(self.p_water, 'u_refl_on', 0)
        self.shadow_tex = ctx.depth_texture((SHADOW_SIZE, SHADOW_SIZE))
        self.shadow_tex.compare_func = '<='
        self.shadow_tex.repeat_x = self.shadow_tex.repeat_y = False
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)
        self.tinst = ctx.buffer(reserve=TINST_MAX * 18 * 4, dynamic=True)
        self.tmodels = {}             # modelos texturizados (árvores/arbustos): chave -> partes na GPU
        self.ttex = {}                # nome do arquivo -> textura
        self.refl_fbo = None
        self.fx_shadows = False       # ligados pela Fase IX depois do Limbo
        self.fx_reflect = False
        self.refl_y = 0.03
        # luz e pós-processamento da Planícia transcendida
        self.look = False
        self.sun_col = (1.12, 1.01, 0.84)
        self.sky_amb = (0.36, 0.43, 0.57)
        self.gnd_amb = (0.27, 0.27, 0.19)
        self.exposure = 1.0
        self.bloom_k = 0.55
        self.ao_k = 0.85
        self.p_ao = ctx.program(vertex_shader=POST_VS, fragment_shader=AO_FS)
        self.p_bright = ctx.program(vertex_shader=POST_VS, fragment_shader=BRIGHT_FS)
        self.p_blur = ctx.program(vertex_shader=POST_VS, fragment_shader=BLUR_FS)
        self.p_comp = ctx.program(vertex_shader=POST_VS, fragment_shader=COMPOSITE_FS)
        tri2 = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], dtype='f4').tobytes())
        self.vao_post = {k: ctx.vertex_array(pp, [(tri2, '2f', 'in_pos')])
                         for k, pp in (('ao', self.p_ao), ('bright', self.p_bright), ('blur', self.p_blur),
                                       ('comp', self.p_comp))}
        _set(self.p_comp, 'u_col', 0)
        _set(self.p_comp, 'u_ao', 1)
        _set(self.p_comp, 'u_bloom', 2)
        self.post = None              # texturas e framebuffers do pós-processamento (por tamanho de tela)
        for prog in (self.p_mesh, self.p_tex):
            _set(prog, 'u_look', 0)
        # céu em panorama e texturas de detalhe do chão
        self.p_skybox = ctx.program(vertex_shader=SKYBOX_VS, fragment_shader=SKYBOX_FS)
        self.vao_skybox = ctx.vertex_array(self.p_skybox, [(tri2, '2f', 'in_pos')])
        _set(self.p_skybox, 'u_sky', 6)
        _set(self.p_mesh, 'u_detail_g', 5)
        _set(self.p_mesh, 'u_detail_p', 7)
        _set(self.p_mesh, 'u_ground', 0)
        _set(self.p_water, 'u_skyw', 6)
        _set(self.p_water, 'u_sky_on', 0)
        self.sky_tex = None
        self.sky_off = 0.0
        self.sky_gain = 1.0
        self.detail = None            # (gramado, caminho)
        self.ground_kind = {}         # id(vértices) -> 1 gramado / 2 caminho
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
        for k in ('vao_sh', 'vao', 'vbo'):
            if k in e:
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

    def grass_release(self):
        """Libera a grama do shader (a Planícia transcendida usa a vegetação rasteira texturizada)."""
        g, self.grass = self.grass, None
        if g is not None:
            for k in ('vao', 'vbo', 'ibo', 'tex'):
                try:
                    g[k].release()
                except Exception:
                    pass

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
        self.tcmds = {}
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
            e = {'verts': verts, 'vbo': vbo, 'ibo': ibo, 'y': float(np.mean(np.asarray(verts)[:, 1])),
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

    # ------------------------------------------------- malhas texturizadas (instanciadas)
    def tex_model(self, key, parts, radius=0.5, casts=True, fade=0.0):
        """Sobe um modelo texturizado para a GPU (uma vez). parts: [{'pos','nrm','uv','idx','tex'(Surface ou
        None),'texname','col','alpha'}]. O modelo tem altura 1, com a base em y = 0."""
        m = self.tmodels.get(key)
        if m is not None:
            return m
        import pygame
        ctx = self.ctx
        out = []
        for p in parts:
            ao = np.asarray(p.get('ao', np.ones(len(p['pos']))), dtype='f4').reshape(-1, 1)
            data = np.hstack([p['pos'], p['nrm'], p['uv'], ao]).astype('f4')
            vbo = ctx.buffer(data.tobytes())
            ibo = ctx.buffer(np.asarray(p['idx'], dtype='u4').tobytes())
            inst = (self.tinst, '4f 4f 4f 4f 2f/i', 'i_m0', 'i_m1', 'i_m2', 'i_m3', 'i_wind')
            vao = ctx.vertex_array(self.p_tex, [(vbo, '3f 3f 2f 1f', 'in_pos', 'in_nrm', 'in_uv', 'in_ao'), inst], ibo)
            vao_s = ctx.vertex_array(self.p_shdt, [(vbo, '3f 3x4 2f 1x4', 'in_pos', 'in_uv'), inst], ibo)
            tex = None
            if p.get('tex') is not None:
                name = p.get('texname') or str(id(p['tex']))
                tex = self.ttex.get(name)
                if tex is None:
                    surf = p['tex']
                    tex = ctx.texture(surf.get_size(), 4, pygame.image.tostring(surf, 'RGBA'))
                    tex.build_mipmaps()
                    tex.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR)
                    tex.anisotropy = 4.0
                    self.ttex[name] = tex
            out.append({'vao': vao, 'vao_s': vao_s, 'vbo': vbo, 'ibo': ibo, 'tex': tex,
                        'col': tuple(float(c) for c in p['col']), 'alpha': 1 if p.get('alpha') else 0,
                        'n': len(p['idx'])})
        m = {'parts': out, 'radius': float(radius), 'casts': bool(casts), 'fade': float(fade)}
        self.tmodels[key] = m
        return m

    def tmesh(self, key, M, wind=1.0, phase=0.0):
        """Uma instância do modelo texturizado `key` com a matriz de modelo M (descartada fora da visão)."""
        m = self.tmodels.get(key)
        if m is None:
            return False
        M = np.asarray(M, dtype=float)
        s = float(np.linalg.norm(M[:3, 0]))
        c = M[:3, :3] @ np.array([0.0, 0.5, 0.0]) + M[:3, 3]
        if not self.visible(c, s * max(0.55, m['radius']) * 1.15):
            return False
        lst = self.tcmds.setdefault(key, [])
        if len(lst) < TINST_MAX:
            lst.append(np.concatenate([M.T.ravel(), (wind, phase)]))
            self.stats['drawn'] += sum(p['n'] for p in m['parts'])
        return True

    def tmesh_many(self, key, inst):
        """Várias instâncias de uma vez: inst é um array (N x 18) já pronto (16 da matriz por colunas + vento,
        fase). Usado pela vegetação rasteira, montada por blocos (o descarte é feito por bloco, fora daqui)."""
        if key not in self.tmodels or not len(inst):
            return
        self.tcmds.setdefault(key, []).append(np.asarray(inst, dtype='f4'))

    def _draw_tex(self, prog, shadow=False):
        """Desenha as instâncias de todos os modelos texturizados com o programa dado."""
        mgl = self.mgl
        for key, lst in self.tcmds.items():
            m = self.tmodels.get(key)
            if m is None or not lst or (shadow and not m['casts']):
                continue
            arr = np.vstack([np.atleast_2d(np.asarray(x, dtype='f4')) for x in lst])[:TINST_MAX]
            self.tinst.write(arr.tobytes())
            n = len(arr)
            if not shadow:
                _set(prog, 'u_fade', m['fade'])
            for p in m['parts']:
                if p['tex'] is not None:
                    p['tex'].use(0)
                _set(prog, 'u_alpha', p['alpha'])
                if not shadow:
                    _set(prog, 'u_use_tex', 1 if p['tex'] is not None else 0)
                    _set(prog, 'u_base', p['col'])
                (p['vao_s'] if shadow else p['vao']).render(mgl.TRIANGLES, instances=n)

    def _shadow_matrix(self):
        """P_L · V_L: o Sol olha (ortográfico) para uma caixa no chão um pouco à frente da câmera. O centro
        anda em passos de texel do mapa, para a borda das sombras não 'tremer' quando a câmera se move."""
        L = np.asarray(self.light, dtype=float)
        L = L / max(1e-9, np.linalg.norm(L))
        fwd = -np.asarray(self.V[2, :3], dtype=float)
        fwd = np.array([fwd[0], 0.0, fwd[2]])
        nf = np.linalg.norm(fwd)
        fwd = fwd / nf if nf > 1e-6 else np.array([0.0, 0.0, 1.0])
        focus = np.asarray(self.eye, dtype=float) + fwd * SHADOW_R * 0.55
        focus[1] = 0.0
        up = (0.0, 1.0, 0.0) if abs(L[1]) < 0.95 else (0.0, 0.0, 1.0)
        from . import cg
        Vl = cg.look_at(focus + L * 160.0, focus, up)
        texel = 2 * SHADOW_R / SHADOW_SIZE
        s_ax, u_ax = Vl[0, :3], Vl[1, :3]
        focus = focus - s_ax * ((s_ax @ focus) % texel) - u_ax * ((u_ax @ focus) % texel)
        Vl = cg.look_at(focus + L * 160.0, focus, up)
        Pl = cg.ortho(-SHADOW_R, SHADOW_R, -SHADOW_R, SHADOW_R, 1.0, 340.0)
        return Pl @ Vl

    def _pass_shadow(self, LVP):
        ctx, mgl = self.ctx, self.mgl
        self.shadow_fbo.use()
        ctx.viewport = (0, 0, SHADOW_SIZE, SHADOW_SIZE)
        self.shadow_fbo.clear(depth=1.0)
        ctx.enable(mgl.DEPTH_TEST)
        ctx.disable(mgl.CULL_FACE | mgl.BLEND)
        ctx.depth_func = '<='
        ctx.polygon_offset = (1.6, 3.0)
        lvp = LVP.astype('f4').T.tobytes()
        ps = self.p_shd
        _set(ps, 'u_lvp', lvp)
        for layer, kind, data in self.cmds:
            if kind != 'mesh' or layer < 0.9:
                continue
            e, M, params = data[0], data[1], data[2]
            if params[0] < 0.5:
                continue
            v = e.get('vao_sh')
            if v is None:
                v = e['vao_sh'] = ctx.vertex_array(ps, [(e['vbo'], '3f', 'in_pos')], e['tp']['ibo'])
            ps['u_model'].write(M.astype('f4').T.tobytes())
            v.render(mgl.TRIANGLES)
        if self.tcmds:
            pt = self.p_shdt
            _set(pt, 'u_lvp', lvp)
            _set(pt, 'u_time', float(self.time))
            self._draw_tex(pt, shadow=True)
        ctx.polygon_offset = (0.0, 0.0)

    def _tex_from_surface(self, surf, mip=True):
        import pygame
        t = self.ctx.texture(surf.get_size(), 4, pygame.image.tostring(surf, 'RGBA'))
        if mip:
            t.build_mipmaps()
            t.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR)
            t.anisotropy = 8.0
        else:
            t.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
        return t

    def set_skybox(self, surf, sun_u):
        """Panorama equirretangular do céu. O giro faz o Sol da foto ficar na mesma direção (azimute) da luz."""
        if self.sky_tex is None:
            self.sky_tex = self._tex_from_surface(surf, mip=False)
        L = np.asarray(self.light, dtype=float)
        az = math.atan2(L[2], L[0]) / (2 * math.pi)
        self.sky_off = float((sun_u - az) % 1.0)

    def set_ground_detail(self, grass, path):
        if self.detail is None:
            self.detail = (self._tex_from_surface(grass), self._tex_from_surface(path))

    def mark_ground(self, verts, kind):
        self.ground_kind[id(verts)] = (verts, int(kind))

    def _ground_of(self, e):
        v = e.get('verts')
        g = self.ground_kind.get(id(v)) if v is not None else None
        return g[1] if g is not None and g[0] is v else 0

    def _post_targets(self, w, h):
        """Quadro em ponto flutuante (16 bits) com profundidade em textura, oclusão em meia resolução e dois
        buffers de brilho em um quarto da resolução."""
        if self.post is not None and self.post['size'] == (w, h):
            return self.post
        ctx, mgl = self.ctx, self.mgl
        if self.post is not None:
            for k, v in self.post.items():
                if k != 'size':
                    v.release()
        col = ctx.texture((w, h), 4, dtype='f2')
        col.filter = (mgl.LINEAR, mgl.LINEAR)
        dep = ctx.depth_texture((w, h))
        dep.compare_func = ''
        dep.filter = (mgl.NEAREST, mgl.NEAREST)
        w2, h2, w4, h4 = max(2, w // 2), max(2, h // 2), max(2, w // 4), max(2, h // 4)
        ao = ctx.texture((w2, h2), 4)
        ao.filter = (mgl.LINEAR, mgl.LINEAR)
        b1, b2 = ctx.texture((w4, h4), 4, dtype='f2'), ctx.texture((w4, h4), 4, dtype='f2')
        for t in (b1, b2):
            t.filter = (mgl.LINEAR, mgl.LINEAR)
            t.repeat_x = t.repeat_y = False
        self.post = {'size': (w, h), 'col': col, 'dep': dep, 'fbo': ctx.framebuffer([col], dep),
                     'ao': ao, 'fbo_ao': ctx.framebuffer([ao]), 'b1': b1, 'b2': b2,
                     'fbo_b1': ctx.framebuffer([b1]), 'fbo_b2': ctx.framebuffer([b2])}
        return self.post

    def _pass_post(self, w, h):
        ctx, mgl = self.ctx, self.mgl
        P = self.post
        ctx.disable(mgl.DEPTH_TEST | mgl.BLEND | mgl.CULL_FACE)
        # 1. oclusão de ambiente (meia resolução)
        P['fbo_ao'].use()
        ctx.viewport = (0, 0, max(2, w // 2), max(2, h // 2))
        P['dep'].use(0)
        pa = self.p_ao
        _set(pa, 'u_depth', 0)
        _set(pa, 'u_px', (1.0 / w, 1.0 / h))
        _set(pa, 'u_near', float(self.near))
        _set(pa, 'u_far', float(self.far))
        _set(pa, 'u_focal', (h / 2) / math.tan(math.radians(self.fov) / 2))
        self.vao_post['ao'].render(mgl.TRIANGLES)
        # 2. brilho: partes claras (1/4 da resolução) borradas na horizontal e na vertical, duas vezes
        w4, h4 = max(2, w // 4), max(2, h // 4)
        ctx.viewport = (0, 0, w4, h4)
        P['fbo_b1'].use()
        P['col'].use(0)
        _set(self.p_bright, 'u_col', 0)
        _set(self.p_bright, 'u_threshold', 0.92)
        self.vao_post['bright'].render(mgl.TRIANGLES)
        pb = self.p_blur
        _set(pb, 'u_src', 0)
        for _ in range(2):
            P['fbo_b2'].use()
            P['b1'].use(0)
            _set(pb, 'u_dir', (1.0 / w4, 0.0))
            self.vao_post['blur'].render(mgl.TRIANGLES)
            P['fbo_b1'].use()
            P['b2'].use(0)
            _set(pb, 'u_dir', (0.0, 1.0 / h4))
            self.vao_post['blur'].render(mgl.TRIANGLES)
        # 3. composição no quadro que vai para a tela
        self.fbo.use()
        ctx.viewport = (0, 0, w, h)
        P['col'].use(0)
        P['ao'].use(1)
        P['b1'].use(2)
        pc = self.p_comp
        _set(pc, 'u_px', (1.0 / w, 1.0 / h))
        _set(pc, 'u_exposure', float(self.exposure))
        _set(pc, 'u_bloom_k', float(self.bloom_k))
        _set(pc, 'u_ao_k', float(self.ao_k))
        self.vao_post['comp'].render(mgl.TRIANGLES)

    def _pass_reflect(self, w, h):
        """Cena espelhada no plano dos lagos (y = refl_y), em meia resolução, recortada abaixo da água."""
        ctx, mgl = self.ctx, self.mgl
        w2, h2 = max(2, w // 2), max(2, h // 2)
        if self.refl_fbo is None or self.refl_fbo.size != (w2, h2):
            if self.refl_fbo is not None:
                for a in list(self.refl_fbo.color_attachments) + [self.refl_fbo.depth_attachment]:
                    a.release()
                self.refl_fbo.release()
            self.refl_col = ctx.texture((w2, h2), 4)
            self.refl_col.filter = (mgl.LINEAR, mgl.LINEAR)
            self.refl_fbo = ctx.framebuffer(color_attachments=[self.refl_col],
                                            depth_attachment=ctx.depth_renderbuffer((w2, h2)))
        y = float(self.refl_y)
        Rm = np.array([[1, 0, 0, 0], [0, -1, 0, 2 * y], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=float)
        V = self.V @ Rm
        eye = np.asarray(self.eye, dtype=float).copy()
        eye[1] = 2 * y - eye[1]
        self.refl_fbo.use()
        ctx.viewport = (0, 0, w2, h2)
        self.refl_fbo.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
        ctx.enable(mgl.DEPTH_TEST)
        ctx.disable(mgl.CULL_FACE | mgl.BLEND)
        ctx.front_face = 'ccw'                    # o espelho inverte o sentido das faces
        pm = self.p_mesh
        self._globals(pm, V)
        self._look_uniforms(pm)
        _set(pm, 'u_eye', tuple(float(x) for x in eye))
        _set(pm, 'u_clip_on', 1)
        _set(pm, 'u_clip_y', y)
        self.col_atlas.tex.use(0)
        self.geo_atlas.tex.use(1)
        for layer, kind, data in self.cmds:
            if kind != 'mesh' or layer < 0.6 and layer >= 0:
                continue
            e, M, params, color, cull, dn = data
            ctx.polygon_offset = (0.0, 0.0)
            _set(pm, 'u_ground', self._ground_of(e) if self.look else 0)
            pm['u_model'].write(M.astype('f4').T.tobytes())
            pm['u_params'].value = params
            pm['u_color'].value = color
            pm['u_col_base'].value = e['col']
            pm['u_geo_base'].value = e['geo']
            pm['u_dnormal'].value = dn
            e['vao'].render(mgl.TRIANGLES)
        _set(pm, 'u_clip_on', 0)
        _set(pm, 'u_ground', 0)
        if self.tcmds:
            ptx = self.p_tex
            self._globals(ptx, V)
            self._look_uniforms(ptx)
            _set(ptx, 'u_light', tuple(float(x) for x in self.light))
            _set(ptx, 'u_ambient', float(self.ambient))
            _set(ptx, 'u_eye', tuple(float(x) for x in eye))
            _set(ptx, 'u_clip_on', 1)
            _set(ptx, 'u_clip_y', y)
            self._draw_tex(ptx)
            _set(ptx, 'u_clip_on', 0)
            self.col_atlas.tex.use(0)
        ctx.front_face = 'cw'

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
    def _look_uniforms(self, prog):
        _set(prog, 'u_look', 1 if self.look else 0)
        if self.look and self.detail is not None:
            self.detail[0].use(5)
            self.detail[1].use(7)
        if self.look:
            _set(prog, 'u_sun_col', tuple(float(c) for c in self.sun_col))
            _set(prog, 'u_sky_amb', tuple(float(c) for c in self.sky_amb))
            _set(prog, 'u_gnd_amb', tuple(float(c) for c in self.gnd_amb))

    def _globals(self, prog, V=None):
        V = self.V if V is None else V
        flip = np.diag([1.0, -1.0, 1.0, 1.0])
        _set(prog, 'u_vp', (flip @ self.P @ V).astype('f4').T.tobytes())
        _set(prog, 'u_view', np.asarray(V, dtype='f4').T.tobytes())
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
        w, h = self.rect.size
        shadow_on = bool(self.fx_shadows and (self.cmds or self.tcmds))
        if shadow_on:
            LVP = self._shadow_matrix()
            self._pass_shadow(LVP)
        refl_on = bool(self.fx_reflect and any(abs(e['y'] - self.refl_y) < 0.2 for _, e, *_ in self.waters))
        if refl_on:
            self._pass_reflect(w, h)
        look = bool(self.look)
        if look:                                  # quadro em ponto flutuante, pós-processado no fim
            target = self._post_targets(w, h)['fbo']
        else:
            target = self.fbo_ms or self.fbo
        target.use()
        w, h = self.rect.size
        ctx.viewport = (0, 0, w, h)
        ctx.clear(*[c / 255 for c in self.fog_color], 1.0, depth=1.0)
        ctx.front_face = 'cw'                    # o Y invertido na projeção troca o sentido das faces
        ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE | mgl.BLEND)
        target.depth_mask = True
        # 1. céu e nuvens de fundo (camada < 0): sem profundidade
        if look and self.sky_tex is not None:
            ps = self.p_skybox
            flip = np.diag([1.0, -1.0, 1.0, 1.0])
            _set(ps, 'u_inv_vp', np.linalg.inv(flip @ self.P @ self.V).astype('f4').T.tobytes())
            _set(ps, 'u_eye', tuple(float(x) for x in self.eye))
            _set(ps, 'u_sky_off', float(self.sky_off))
            _set(ps, 'u_gain', float(self.sky_gain))
            _set(ps, 'u_fog_color', tuple(float(c) for c in self.fog_color))
            self.sky_tex.use(6)
            self.vao_skybox.render(mgl.TRIANGLES)
        elif self.sky is not None:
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
        for prog in (pm, self.p_tex):
            self._look_uniforms(prog)
            _set(prog, 'u_shadow_on', 1 if shadow_on else 0)
            if shadow_on:
                _set(prog, 'u_shadow_vp', LVP.astype('f4').T.tobytes())
                _set(prog, 'u_shadow_texel', 1.0 / SHADOW_SIZE)
        if shadow_on:
            self.shadow_tex.use(3)
        pd = self.p_decal
        self._globals(pd)
        _set(pd, 'u_glow', 0)
        self.cmds.sort(key=lambda c: c[0])
        cull_on = None
        ground_on = 0
        _set(pm, 'u_ground', 0)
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
                gk = self._ground_of(e) if look else 0
                if gk != ground_on:
                    _set(pm, 'u_ground', gk)
                    ground_on = gk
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
        _set(pm, 'u_ground', 0)
        ctx.disable(mgl.CULL_FACE)
        ctx.polygon_offset = (0.0, 0.0)              # a grama é camada 1 no software: sem deslocamento
        if self.tcmds:                               # árvores e arbustos texturizados (instanciados)
            ptx = self.p_tex
            self._globals(ptx)
            _set(ptx, 'u_eye', tuple(float(x) for x in self.eye))
            _set(ptx, 'u_light', tuple(float(x) for x in self.light))
            _set(ptx, 'u_ambient', float(self.ambient))
            _set(ptx, 'u_time', float(self.time))
            self._draw_tex(ptx)
            self.col_atlas.tex.use(0)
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
            _set(pw, 'u_screen', (float(w), float(h)))
            sky_on = look and self.sky_tex is not None
            _set(pw, 'u_sky_on', 1 if sky_on else 0)
            if sky_on:
                self.sky_tex.use(6)
                _set(pw, 'u_sky_offw', float(self.sky_off))
            if refl_on:
                self.refl_col.use(4)
            for layer, e, t, sky, deep, shallow, depth in self.waters:
                off = max(0.0, 1.0 - layer) * 4.0
                ctx.polygon_offset = (off, off)
                _set(pw, 'u_refl_on', 1 if refl_on and abs(e['y'] - self.refl_y) < 0.2 else 0)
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
        if look:
            self._pass_post(w, h)
        elif self.fbo_ms is not None:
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
