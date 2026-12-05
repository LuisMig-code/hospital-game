"""Bot que joga sozinho. Primeira etapa: **ler a sala inteira**.

O bot anda pela sala onde está até que todo tile de chão dela tenha estado
visível durante uma análise da visão computacional (tecla C). Antes de
explorar, ataca qualquer zumbi que a visão computacional veja a até
BOT_ENGAGE_RADIUS tiles.

De onde vem a informação (como um jogador olhando a tela):
- zumbis, portas, elevadores e kits: **só** da visão computacional
  (`game.cv_found`, os tiles que o detector marcou nos pixels do quadro);
- paredes, piso, móveis e portas (para achar o caminho): do mapa, mas só
  nos tiles já descobertos (`game.vision.explored`), que são os que
  aparecem na tela;
- o próprio personagem: tile, direção, vida e se está ocupado.
O bot nunca lê a horda (`game.horde`) nem os kits (`game.medkits`).

Ele "aperta teclas": `RoomBot.update` devolve um `BotInput` com as teclas
de movimento seguradas neste quadro e se o Espaço/H foram apertados; o
`Game` usa isso no lugar do teclado.

As funções do começo do arquivo não usam pygame (só as constantes das
teclas) e são testadas sem janela.
"""
from collections import deque
from dataclasses import dataclass, field

import pygame

import settings as S
from combat import damage_map
from fov import _line, in_radius
from player import DIRS
from zombies import can_step, chebyshev

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = ((1, 0), (-1, 0), (0, -1), (0, 1), (1, -1), (1, 1), (-1, 1), (-1, -1))
STEP_KEYS = {1: pygame.K_d, -1: pygame.K_a}       # x
STEP_KEYS_Y = {1: pygame.K_s, -1: pygame.K_w}     # y
FACING_KEY = {"right": pygame.K_d, "left": pygame.K_a, "up": pygame.K_w, "down": pygame.K_s}

ESPERANDO, COMBATE, EXPLORANDO, SALA_LIDA = "esperando", "combate", "explorando", "sala_lida"


# ------------------------------------------------------------------ teclas
class Keys(dict):
    """Teclado virtual: keys[pygame.K_w] -> True/False (como get_pressed)."""

    def __getitem__(self, k):
        return dict.get(self, k, False)


def step_keys(step):
    """Teclas que andam um passo (dx, dy); diagonal = duas teclas."""
    dx, dy = step
    keys = Keys()
    if dx:
        keys[STEP_KEYS[dx]] = True
    if dy:
        keys[STEP_KEYS_Y[dy]] = True
    return keys


@dataclass
class BotInput:
    keys: Keys = field(default_factory=Keys)   # teclas seguradas neste quadro
    space: bool = False                        # Espaço apertado neste quadro
    heal: bool = False                         # H apertado neste quadro


# ------------------------------------------------------------------ mapa visto
def room_region(dungeon, explored, start):
    """A sala como o jogador a conhece: tiles de chão já descobertos ligados
    a `start` (4 direções), sem atravessar portas. Móveis entram (são chão)."""
    if start in dungeon.door_at or not dungeon.is_floor(*start):
        return {start}
    region, todo = {start}, deque([start])
    while todo:
        x, y = todo.popleft()
        for dx, dy in N4:
            n = (x + dx, y + dy)
            if (n not in region and n in explored and dungeon.is_floor(*n)
                    and n not in dungeon.door_at):
                region.add(n)
                todo.append(n)
    return region


def frontier(region, explored):
    """Vizinhos (4 direções) ainda não descobertos de tiles da região: se
    houver algum, a sala ainda não apareceu inteira."""
    out = set()
    for x, y in region:
        for dx, dy in N4:
            n = (x + dx, y + dy)
            if n not in explored:
                out.add(n)
    return out


def find_path(dungeon, explored, start, is_goal, blocked=frozenset(), limit=4000):
    """Caminho mais curto (8 direções, sem cortar quina) de `start` até o
    primeiro tile em que `is_goal(tile)` é verdade, só por tiles descobertos
    e andáveis fora de `blocked`. Devolve a lista de tiles (sem `start`;
    vazia se `start` já é objetivo) ou None se não há caminho."""
    if is_goal(start):
        return []
    came = {start: None}
    todo = deque([start])
    while todo and len(came) < limit:
        cur = todo.popleft()
        for move in N8:
            n = (cur[0] + move[0], cur[1] + move[1])
            if n in came or n in blocked or n not in explored:
                continue
            if not can_step(dungeon, cur, move):
                continue
            came[n] = cur
            if is_goal(n):
                path = [n]
                while came[path[-1]] != start:
                    path.append(came[path[-1]])
                return path[::-1]
            todo.append(n)
    return None


def attack_direction(player_tile, zombie_tile, facing=None):
    """(direção, dano) do golpe que mais machuca o zumbi em `zombie_tile`
    (combat.damage_map). Empate: fica na direção atual (não precisa virar).
    Dano 0 se nenhuma direção alcança."""
    best, best_dmg = facing or "down", -1
    order = ([facing] if facing in DIRS else []) + [d for d in DIRS if d != facing]
    for d in order:
        dx, dy = DIRS[d]
        impact = (player_tile[0] + dx, player_tile[1] + dy)
        dmg = damage_map(impact, player_tile).get(zombie_tile, 0)
        if dmg > best_dmg:
            best, best_dmg = d, dmg
    return best, max(0, best_dmg)


def sees(dungeon, a, b):
    """De `a` dá para ver `b`? Mesma regra do campo de visão (fov): todos os
    tiles entre os dois deixam ver através."""
    return all(dungeon.is_transparent(x, y) for x, y in list(_line(a, b))[1:-1])


def view_goal(dungeon, targets, reach):
    """Objetivo do caminho: um tile a até `reach` de algum alvo e que o
    enxerga (sem parede no meio). Sem a linha de visão, o bot pararia perto
    de um tile atrás de uma quina e nunca o leria."""
    near = {}
    for u in targets:
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                if in_radius(dx, dy, reach):
                    near.setdefault((u[0] + dx, u[1] + dy), []).append(u)

    def goal(t):
        return any(sees(dungeon, t, u) for u in near.get(t, ()))
    return goal


def ring(tiles, radius):
    """Os tiles e tudo a até `radius` (Chebyshev) deles."""
    out = set()
    for x, y in tiles:
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                out.add((x + dx, y + dy))
    return out


# ------------------------------------------------------------------ o bot
class RoomBot:
    """Lê a sala onde o personagem está: combate primeiro, depois anda até a
    visão computacional ter analisado todos os tiles dela."""

    def __init__(self, log=None):
        self.log = log or (lambda event: None)
        self.time = 0.0
        self.dungeon = None
        self.reset("início")

    # -------------------------------------------------------------- estado
    def reset(self, reason):
        self.state = ESPERANDO
        self.covered = set()            # tiles visíveis numa análise da visão computacional
        self.cv_count = None            # última análise já contada
        self.zombies = set()            # zumbis da última análise
        self.found = {"porta": set(), "elevador": set(), "kit": set()}   # acumulado (não se mexem)
        self.region, self.targets = set(), set()
        self.path, self.goal = [], None
        self._planned_from = None       # tile de onde o caminho foi calculado
        self.at_goal = False            # já está num objetivo (caminho vazio de propósito)
        self.unreachable = set()
        self.stuck = {}                 # tile -> até quando evitar
        self.base, self.base_since = None, 0.0
        self.attacks = {}               # tile do zumbi -> golpes seguidos sem ele chegar
        self.ignore = {}                # tile do zumbi -> até quando ignorar
        self.done_regions = set()       # salas já anunciadas como lidas
        self.last_goal_logged = None
        self.log({"evento": "reset", "motivo": reason})

    def _see(self, game):
        """Junta a análise nova da visão computacional (se houver)."""
        if game.cv_count == self.cv_count:
            return False
        self.cv_count = game.cv_count
        self.covered |= game.cv_seen
        self.zombies = set(game.cv_found.get("zumbi", ()))
        for c in self.found:
            self.found[c] |= set(game.cv_found.get(c, ()))
        return True

    # -------------------------------------------------------------- quadro
    def update(self, game, dt):
        """Decide as teclas deste quadro."""
        self.time += dt
        p = game.player
        if game.dungeon is not self.dungeon:            # andar novo (ou run nova)
            self.dungeon = game.dungeon
            self.reset("andar novo")
        if game.phase != "play" or p.dead:
            self.state = ESPERANDO
            return BotInput()
        new = self._see(game)
        if new:
            self.log({"evento": "analise", "n": self.cv_count, "tile": list(p.tile), "vida": p.hp,
                      "zumbis": sorted(map(list, self.zombies)),
                      **{c: len(v) for c, v in self.found.items()},
                      "lidos": len(self.covered)})
        if p.busy:                                       # atacando, levando dano: espera
            return BotInput()
        here = p.target or p.tile
        self.stuck = {t: until for t, until in self.stuck.items() if until > self.time}
        self.ignore = {t: until for t, until in self.ignore.items() if until > self.time}

        # 1. combate: zumbi visto a até BOT_ENGAGE_RADIUS
        threats = [z for z in self.zombies
                   if chebyshev(z, here) <= S.BOT_ENGAGE_RADIUS and z not in self.ignore]
        if threats:
            self.state = COMBATE
            self.path, self.goal = [], None
            self._planned_from, self.at_goal, self.base = None, False, None   # depois replaneja do zero
            if p.target is not None:                     # termina o passo e para
                return BotInput()
            return self._fight(game, min(threats, key=lambda z: (chebyshev(z, p.tile), z)))
        self.attacks.clear()

        # 2. explorar a sala até ela estar toda lida
        return self._explore(game, here, new)

    def _fight(self, game, zombie):
        p = game.player
        d, dmg = attack_direction(p.tile, zombie, p.facing)
        if dmg <= 0:
            return BotInput()
        if p.facing != d:                                # parado: apertar outra direção só vira
            return BotInput(keys=Keys({FACING_KEY[d]: True}))
        if chebyshev(zombie, p.tile) > 1:
            # longe: o Espaço abriria a porta ou entraria no elevador em vez de atacar
            dx, dy = DIRS[p.facing]
            front = (p.tile[0] + dx, p.tile[1] + dy)
            door = front in game.dungeon.door_at or p.tile in game.dungeon.door_at
            lift = (p.tile[0], p.tile[1] - 1) in self.found["elevador"]
            if door or lift:
                return BotInput()                        # espera o zumbi chegar
            n = self.attacks.get(zombie, 0) + 1
            self.attacks[zombie] = n
            if n > S.BOT_MAX_FAR_ATTACKS:                # não chega (preso atrás de algo): deixa
                self.ignore[zombie] = self.time + S.BOT_IGNORE_TIME
                self.log({"evento": "ignora_zumbi", "zumbi": list(zombie)})
        self.log({"evento": "ataque", "tile": list(p.tile), "direcao": d, "zumbi": list(zombie),
                  "dano_esperado": dmg, "vida": p.hp})
        return BotInput(space=True)

    def _explore(self, game, here, new):
        d, explored = game.dungeon, game.vision.explored
        self.region = room_region(d, explored, here)
        self.targets = ((self.region - self.covered) | frontier(self.region, explored)) - self.unreachable
        if not self.targets:
            return self._finish(game)
        self.state = EXPLORANDO

        # travado no mesmo tile (zumbi que a visão não viu, por exemplo)?
        if here != self.base:
            self.base, self.base_since = here, self.time
        elif self.path and self.time - self.base_since > S.BOT_STUCK_TIME:
            self.stuck[self.path[0]] = self.time + S.BOT_STUCK_FORGET
            self.log({"evento": "travado", "tile": list(here), "evita": list(self.path[0])})
            self.base_since = self.time

        # no objetivo, parado, e o alvo não foi lido (visão não alcança): desiste dele
        if (self.at_goal and self._planned_from == here and self.base == here
                and self.time - self.base_since > S.BOT_STUCK_TIME):
            lost = {u for u in self.targets if chebyshev(u, here) <= S.BOT_GOAL_REACH + 1} or set(self.targets)
            self.unreachable |= lost
            self.log({"evento": "inalcancavel", "tiles": sorted(map(list, lost))})
            self.base_since = self.time
            self.targets -= lost
            if not self.targets:
                return self._finish(game)
            self._planned_from, self.at_goal = None, False

        # refaz o caminho a cada tile e a cada análise nova (zumbis e alvos mudam)
        if new or not self.path or self._planned_from != here:
            self._plan(game, here)
        if not self.path:
            return BotInput()
        # andando (p.target): segura a direção do próximo trecho para emendar sem pausa
        step = (self.path[0][0] - here[0], self.path[0][1] - here[1])
        return BotInput(keys=step_keys(step))

    def _plan(self, game, here):
        """Caminho até perto (BOT_GOAL_REACH) do alvo mais próximo."""
        d, explored = game.dungeon, game.vision.explored
        targets = self.targets
        goal = view_goal(d, targets, S.BOT_GOAL_REACH)
        blocked = set(self.zombies) | set(self.stuck)
        path = find_path(d, explored, here, goal, blocked)
        if path is None:                                 # tenta sem os zumbis no caminho
            path = find_path(d, explored, here, goal, set(self.stuck))
        if path is None:
            self.unreachable |= targets
            self.log({"evento": "inalcancavel", "tiles": sorted(map(list, targets))})
            path = []
        self.at_goal = path == [] and not self.targets <= self.unreachable
        self.path = path
        self.goal = path[-1] if path else None
        self._planned_from = here
        if self.goal != self.last_goal_logged:
            self.last_goal_logged = self.goal
            self.log({"evento": "decisao", "tile": list(here), "alvo": list(self.goal) if self.goal else None,
                      "faltam": len(self.targets), "sala": len(self.region)})


    def _finish(self, game):
        self.state = SALA_LIDA
        self.path, self.goal = [], None
        key = min(self.region)
        if key not in self.done_regions:
            self.done_regions.add(key)
            s = self.summary()
            game.show_message(f"Sala lida — {s['portas']} portas · {s['elevadores']} elevador · "
                              f"{s['kits']} kits · {s['zumbis']} zumbis à vista", 4.0)
            self.log({"evento": "sala_lida", "tiles": len(self.region),
                      "inalcancaveis": len(self.unreachable), **s})
        return BotInput()

    def summary(self):
        """O que a visão computacional achou na sala (e nas paredes em volta)."""
        around = ring(self.region, 2)
        doors = {t for t in self.found["porta"] if t in around}
        lifts = {t for t in self.found["elevador"] if t in around}
        return {
            "portas": _groups(doors),
            "elevadores": _groups(lifts),
            "kits": len({t for t in self.found["kit"] if t in self.region}),
            "zumbis": len({t for t in self.zombies if t in self.region}),
        }

    def progress(self):
        """(lidos, total) da sala atual, para o HUD."""
        return len(self.region & self.covered), len(self.region | self.targets)


def _groups(tiles):
    """Quantos grupos de tiles vizinhos (8 direções): portas e elevadores
    ocupam 2 tiles cada."""
    left, n = set(tiles), 0
    while left:
        n += 1
        todo = [left.pop()]
        while todo:
            x, y = todo.pop()
            for dx, dy in N8:
                t = (x + dx, y + dy)
                if t in left:
                    left.remove(t)
                    todo.append(t)
    return n
