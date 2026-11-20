"""
particles.py - Sistema de partículas (Reeves, 1983), vetorizado com numpy.

"Um sistema de partículas é uma coleção de muitas minúsculas partículas que,
juntas, representam um objeto difuso. Ao longo do tempo, as partículas são
geradas num sistema, se movimentam e interagem dentro dele, e morrem."

Estrutura (aula 25):
  * EMISSOR: origem (ponto ou caixa), taxa de emissão, velocidade e direção
    iniciais, variação aleatória e tempo de vida;
  * PARTÍCULA: Pᵢ = (xᵢ, vᵢ, aᵢ, tᵢ, cᵢ, αᵢ) - posição, velocidade, aceleração,
    idade, cor e "alfa" (aqui, o tamanho/cor que se apaga com a idade);
  * TEMPO DE VIDA: a partícula está ativa enquanto 0 <= tᵢ < Lᵢ;
  * MOVIMENTO: Euler semi-implícito, com Δt real entre quadros:
        v(t+Δt) = v(t) + a·Δt
        p(t+Δt) = p(t) + v(t+Δt)·Δt
  * CICLO: atualizar (idade, forças, velocidade, posição, expiração) e depois
    desenhar (cada partícula ativa com cor e tamanho conforme a idade).

Partículas mortas têm o espaço reaproveitado pelas novas (pool fixo).
"""
import numpy as np


class Emitter:
    def __init__(self, pos, rate=40.0, max_n=200, life=(0.8, 1.6), speed=(2.0, 4.0), direction=(0, 1, 0),
                 spread=0.3, gravity=(0, -9.8, 0), drag=0.0, jitter=0.0, box=(0, 0, 0),
                 colors=((0.0, (255, 255, 255)), (1.0, (80, 80, 80))), size=(0.2, 0.05), ground=None,
                 active=True, seed=None, layer=1.0):
        self.pos = np.asarray(pos, dtype=float)
        self.rate = rate
        self.life = life
        self.speed = speed
        self.direction = np.asarray(direction, dtype=float)
        self.spread = spread
        self.gravity = np.asarray(gravity, dtype=float)
        self.drag = drag
        self.jitter = jitter
        self.box = np.asarray(box, dtype=float)
        self.size = size
        self.ground = ground
        self.active = active
        self.layer = layer
        self.set_colors(colors)
        self.rng = np.random.default_rng(seed)
        self.p = np.zeros((max_n, 3))
        self.v = np.zeros((max_n, 3))
        self.age = np.zeros(max_n)
        self.L = np.ones(max_n)
        self.alive = np.zeros(max_n, dtype=bool)
        self._acc = 0.0
        self.landed = np.zeros((0, 3))          # onde caíram, neste quadro, as que tocaram o chão

    def set_colors(self, colors):
        """Gradiente de cor pela idade relativa t/L: lista de (t, (r, g, b))."""
        self.ct = np.array([c[0] for c in colors], dtype=float)
        self.cc = np.array([c[1] for c in colors], dtype=float)

    # ----------------------------------------------------------------- emissão
    def _spawn(self, n, pos=None, direction=None, speed=None, spread=None):
        free = np.nonzero(~self.alive)[0][:n]
        n = len(free)
        if n == 0:
            return
        rng = self.rng
        pos = self.pos if pos is None else np.asarray(pos, dtype=float)
        d = self.direction if direction is None else np.asarray(direction, dtype=float)
        spread = self.spread if spread is None else spread
        lo, hi = self.speed if speed is None else speed
        if d is not None and np.linalg.norm(d) > 0:
            dirs = d / np.linalg.norm(d) + rng.normal(0, spread, (n, 3))
        else:                                   # sem direção: explosão radial
            dirs = rng.normal(0, 1, (n, 3))
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True) + 1e-9
        self.p[free] = pos + (rng.random((n, 3)) - 0.5) * self.box
        self.v[free] = dirs * rng.uniform(lo, hi, (n, 1))
        self.age[free] = 0.0
        self.L[free] = rng.uniform(self.life[0], self.life[1], n)
        self.alive[free] = True

    def burst(self, n, pos=None, direction=None, speed=None, spread=None):
        """Emissão instantânea (explosão, respingo, poeira)."""
        self._spawn(int(n), pos, direction, speed, spread)

    # --------------------------------------------------------------- atualizar
    def update(self, dt):
        if self.active and self.rate > 0:
            self._acc += self.rate * dt
            k = int(self._acc)
            if k:
                self._acc -= k
                self._spawn(k)
        a = self.alive
        if not a.any():
            self.landed = np.zeros((0, 3))
            return
        acc = self.gravity
        if self.jitter:
            acc = acc + self.rng.normal(0, self.jitter, (int(a.sum()), 3))
        v = self.v[a] + acc * dt                    # Euler semi-implícito: primeiro a velocidade...
        if self.drag:
            v *= max(0.0, 1.0 - self.drag * dt)
        self.v[a] = v
        self.p[a] += v * dt                         # ...depois a posição, com a velocidade nova
        self.age[a] += dt
        dead = self.age >= self.L                   # tempo de vida esgotado: 0 <= t < L
        if self.ground is not None:
            hit = a & (self.p[:, 1] <= self.ground)
            self.landed = self.p[hit].copy()
            dead |= hit
        else:
            self.landed = np.zeros((0, 3))
        self.alive &= ~dead

    # ----------------------------------------------------------------- desenhar
    def count(self):
        return int(self.alive.sum())

    def draw(self, r, fogk=1.0):
        a = self.alive
        if not a.any():
            return
        t = np.clip(self.age[a] / self.L[a], 0.0, 1.0)
        cols = np.stack([np.interp(t, self.ct, self.cc[:, k]) for k in range(3)], axis=1)
        s0, s1 = self.size
        sizes = s0 + (s1 - s0) * t
        r.particles(self.p[a], cols, sizes, layer=self.layer, fogk=fogk, glow=getattr(self, 'glow', False))


# ---------------------------------------------------------------- receitas prontas
FIRE = ((0.0, (255, 250, 200)), (0.2, (255, 214, 90)), (0.5, (250, 120, 30)), (0.8, (170, 46, 20)),
        (1.0, (70, 56, 50)))
SMOKE = ((0.0, (120, 112, 104)), (1.0, (196, 196, 200)))
WATER = ((0.0, (235, 248, 255)), (0.5, (150, 205, 250)), (1.0, (90, 150, 220)))
SPARK = ((0.0, (255, 255, 255)), (0.4, (160, 230, 255)), (1.0, (60, 120, 220)))
DUST = ((0.0, (170, 150, 120)), (1.0, (120, 110, 96)))
MAGIC = ((0.0, (255, 240, 255)), (0.5, (210, 150, 255)), (1.0, (120, 70, 200)))


def fire(pos, scale=1.0, seed=None, max_n=90):
    """Chama: partículas que SOBEM (empuxo no lugar da gravidade), oscilam e esfriam de cor."""
    return Emitter(pos, rate=55 * scale, max_n=max_n, life=(0.45, 0.95), speed=(0.6, 1.6), direction=(0, 1, 0),
                   spread=0.35, gravity=(0, 2.6, 0), jitter=2.2, box=(0.6 * scale, 0.1, 0.6 * scale), colors=FIRE,
                   size=(0.26 * scale, 0.06 * scale), seed=seed)


def smoke(pos, scale=1.0, seed=None, max_n=50):
    """Fumaça: sobe devagar, se expande e clareia."""
    return Emitter(pos, rate=9 * scale, max_n=max_n, life=(2.0, 3.2), speed=(0.5, 1.0), direction=(0, 1, 0),
                   spread=0.25, gravity=(0, 0.35, 0), jitter=0.4, drag=0.3, box=(0.4, 0.1, 0.4), colors=SMOKE,
                   size=(0.25 * scale, 0.75 * scale), seed=seed)


def fountain(pos, seed=None, max_n=170, basin=0.0):
    """Jato d'água: lançado para cima, a gravidade traz de volta (p = p0 + v0·t + ½·g·t²)."""
    return Emitter(pos, rate=95, max_n=max_n, life=(1.2, 1.7), speed=(4.2, 5.4), direction=(0, 1, 0), spread=0.2,
                   gravity=(0, -9.8, 0), colors=WATER, size=(0.09, 0.06), ground=basin, seed=seed)
