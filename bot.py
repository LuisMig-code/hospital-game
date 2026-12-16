"""Bot que joga sozinho: explora o andar sala por sala e entra no elevador.

O andar é um **grafo**: cada nó é uma região de chão separada das outras por
portas (uma sala, um corredor, ou os dois juntos quando há uma abertura sem
porta) e cada porta é uma aresta. O bot faz uma **busca em profundidade**:
- lê o nó onde está: anda até que todo tile dele tenha estado visível durante
  uma análise da visão computacional (tecla C);
- pega os kits médicos que a visão achou nele;
- abre a porta mais perto que ainda não tentou e atravessa (empilha a porta);
- sem porta nova, volta pela porta do topo da pilha (backtracking).
Se a visão computacional acha o **elevador de saída**, ir até ele e entrar
passa na frente de tudo (menos de lutar com zumbi colado). Antes de tudo,
ataca os zumbis que a visão vê a até BOT_ENGAGE_RADIUS tiles; com a vida
baixa e um kit guardado, usa o kit (H).

De onde vem a informação (como um jogador olhando a tela):
- zumbis, portas, elevadores e kits: **só** da visão computacional
  (`game.cv_found`, os tiles que o detector marcou nos pixels do quadro).
  Uma porta da visão só vira aresta se o tile visto é mesmo porta no mapa;
- paredes, piso, móveis e portas (para achar o caminho): do mapa, mas só
  nos tiles já descobertos (`game.vision.explored`), que são os que
  aparecem na tela;
- o próprio personagem: tile, direção, vida, kits guardados e se está ocupado.
O bot nunca lê a horda (`game.horde`) nem os kits (`game.medkits`).

Ele "aperta teclas": `RoomBot.update` devolve um `BotInput` com as teclas
de movimento seguradas neste quadro e se o Espaço/H foram apertados; o
`Game` usa isso no lugar do teclado.

As funções do começo do arquivo não usam pygame (só as constantes das
teclas) e são testadas sem janela. O algoritmo completo está em docs/bot.md.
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
DIR_NAME = {v: k for k, v in DIRS.items()}        # (dx, dy) -> "right"...

ESPERANDO, COMBATE, CURANDO = "esperando", "combate", "curando"
ELEVADOR, EXPLORANDO, COLETANDO = "elevador", "explorando", "coletando"
PORTA, VOLTANDO, ANDAR_EXPLORADO = "porta", "voltando", "andar_explorado"
SALA_LIDA = "sala_lida"                           # evento do log (o estado segue para a DFS)

LABELS = {ESPERANDO: "esperando", COMBATE: "combate", CURANDO: "usando kit",
          ELEVADOR: "indo ao elevador", COLETANDO: "pegando kit", PORTA: "abrindo porta",
          VOLTANDO: "voltando", ANDAR_EXPLORADO: "andar explorado"}

NOPATH = object()                                 # _go: não há caminho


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


def closed_door(dungeon, tile):
    """O tile é de uma porta que está fechada?"""
    door = dungeon.door_at.get(tile)
    return door is not None and not door.open


def find_path(dungeon, explored, start, is_goal, blocked=frozenset(), limit=4000, doors=False):
    """Caminho mais curto (8 direções, sem cortar quina) de `start` até o
    primeiro tile em que `is_goal(tile)` é verdade, só por tiles descobertos
    e andáveis fora de `blocked`. Devolve a lista de tiles (sem `start`;
    vazia se `start` já é objetivo) ou None se não há caminho. Com `doors`,
    também passa (só reto) por portas fechadas: quem anda precisa abri-las."""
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
            if doors and (closed_door(dungeon, n) or closed_door(dungeon, cur)):
                if (move[0] and move[1]) or not (closed_door(dungeon, n) or dungeon.is_walkable(*n)):
                    continue
            elif not can_step(dungeon, cur, move):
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


def tile_groups(tiles):
    """Grupos de tiles vizinhos (8 direções), cada um um frozenset: portas e
    elevadores ocupam 2 tiles cada. Ordem estável (pelo menor tile)."""
    left, groups = set(tiles), []
    while left:
        first = min(left)
        left.remove(first)
        group, todo = {first}, [first]
        while todo:
            x, y = todo.pop()
            for dx, dy in N8:
                t = (x + dx, y + dy)
                if t in left:
                    left.remove(t)
                    group.add(t)
                    todo.append(t)
        groups.append(frozenset(group))
    return groups


def door_crossings(dungeon, region, door_tile):
    """Como atravessar a porta em `door_tile` saindo de `region`: lista de
    (A, direção), com A o tile da região colado na porta (4 direções) e a
    direção de A para a porta. Vazia se o tile não é porta no mapa."""
    if door_tile not in dungeon.door_at:
        return []
    out = []
    for dx, dy in N4:
        a = (door_tile[0] - dx, door_tile[1] - dy)
        if a in region:
            out.append((a, (dx, dy)))
    return out


def beyond_door(dungeon, a, step):
    """Primeiro tile depois da(s) porta(s) andando de `a` na direção `step`
    (duas portas podem ficar coladas)."""
    x, y = a[0] + step[0], a[1] + step[1]
    while (x, y) in dungeon.door_at:
        x, y = x + step[0], y + step[1]
    return (x, y)


def elevator_groups(tiles, arrival_wall):
    """Separa os elevadores que a visão achou: (chegada, saídas). Chegada é o
    grupo que encosta na parede acima de onde o personagem nasceu."""
    arrival, exits = [], []
    for g in tile_groups(tiles):
        if any(chebyshev(t, w) <= 1 for t in g for w in arrival_wall):
            arrival.append(g)
        else:
            exits.append(g)
    return arrival, exits


def elevator_fronts(group, dungeon, explored):
    """Onde ficar para entrar: o chão descoberto e andável logo abaixo de
    cada tile do elevador."""
    fronts = set()
    for x, y in group:
        f = (x, y + 1)
        if f in explored and dungeon.is_walkable(*f):
            fronts.add(f)
    return fronts


# ------------------------------------------------------------------ o bot
class RoomBot:
    """Joga o andar: combate, cura, elevador de saída, ler o nó, pegar kits
    e a busca em profundidade pelas portas, nessa ordem de prioridade."""

    def __init__(self, log=None):
        self.log = log or (lambda event: None)
        self.time = 0.0
        self.dungeon = None
        self.reset("início")

    # -------------------------------------------------------------- estado
    def reset(self, reason):
        self.state = ESPERANDO
        self.start = None               # tile onde o personagem nasceu no andar
        self.arrival_wall = ()          # parede do elevador de chegada (acima do start)
        self.covered = set()            # tiles visíveis numa análise da visão computacional
        self.cv_count = None            # última análise já contada
        self.zombies = set()            # zumbis da última análise
        self.zombies_before = set()     # ... e da anterior (confirma antes de atacar junto de uma porta)
        self.found = {"porta": set(), "elevador": set(), "kit": set()}   # acumulado (não se mexem)
        self.region, self.targets = set(), set()
        self.path, self.goal = [], None
        self._go_key = None             # para onde o caminho atual leva
        self._planned_from = None       # tile de onde o caminho foi calculado
        self.unreachable = set()
        self.stuck = {}                 # tile -> até quando evitar
        self.base, self.base_since = None, 0.0
        self.attacks = {}               # tile do zumbi -> golpes seguidos sem ele chegar
        self.door_hit = None            # (porta, aberta?, zumbi) antes de um golpe junto de uma porta
        self.presses = {}               # porta fechada no caminho -> Espaços seguidos
        self.ignore = {}                # tile do zumbi -> até quando ignorar
        self.done_regions = set()       # salas já anunciadas como lidas
        self.last_goal_logged = None
        # busca em profundidade
        self.read_tiles = set()         # união dos nós já lidos (nó visitado)
        self.rooms_read = 0
        self.stack = []                 # portas atravessadas: dict(A, dir, key, parent)
        self.tried = set()              # portas resolvidas (menor tile da porta)
        self.door_cool = {}             # porta -> até quando deixar de lado
        self.crossing = None            # travessia em curso
        self.back = None                # volta em curso (porta tirada da pilha)
        self.back_wait = 0.0            # volta sem caminho: até quando esperar para tentar de novo
        self.rounds = 0                 # rodadas de nova tentativa já feitas (andar sem saída achada)
        self.map_doors = False          # reserva: portas da tela que a visão não marcou
        self.finished_logged = False
        # kits, cura, elevador
        self.kits_done = set()
        self.kit_seen = {}              # tile -> [análises que viram o kit, análises que viram o tile sem kit]
        self.kit_tries = {}
        self.kit_try = None             # (tile, kits guardados antes do Espaço)
        self.exit_seen = set()
        self.exit_bad = set()           # frentes de elevador que não funcionaram
        self.exit_tries = {}
        self.exit_try = None
        self.exit_target = None         # indo ao elevador (zumbi a 2 não interrompe)
        self.log({"evento": "reset", "motivo": reason})

    def _see(self, game):
        """Junta a análise nova da visão computacional (se houver)."""
        if game.cv_count == self.cv_count:
            return False
        self.cv_count = game.cv_count
        self.covered |= game.cv_seen
        # a visão às vezes marca o próprio personagem como zumbi: tira os tiles em que
        # ele estava quando o quadro foi capturado (o resultado chega alguns quadros depois)
        self.zombies_before = self.zombies
        self.zombies = set(game.cv_found.get("zumbi", ())) - game.cv_me
        for c in self.found:
            self.found[c] |= set(game.cv_found.get(c, ()))
        self.found["elevador"] -= set(game.dungeon.door_at)   # porta confundida com elevador
        now = set(game.cv_found.get("kit", ()))
        for k in self.found["kit"]:                      # kit de verdade aparece em várias análises
            if k in now:
                self.kit_seen.setdefault(k, [0, 0])[0] += 1
            elif k in game.cv_seen and k != game.player.tile:
                self.kit_seen.setdefault(k, [0, 0])[1] += 1
        return True

    def kits_confirmed(self):
        """Kits vistos em BOT_KIT_CONFIRM análises e mais vezes vistos que
        não vistos com o tile à vista (filtra os falsos positivos da visão)."""
        return {k for k, (hit, miss) in self.kit_seen.items()
                if hit >= S.BOT_KIT_CONFIRM and hit > miss}

    def label(self):
        """Texto do HUD."""
        if self.state == EXPLORANDO:
            done, total = self.progress()
            return f"explorando {done}/{total} · salas {self.rooms_read}"
        if self.state == VOLTANDO:
            return f"voltando ({len(self.stack) + 1})"
        return LABELS.get(self.state, self.state)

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
        if self.start is None:                           # saiu do elevador de chegada
            self.start = p.tile
            self.arrival_wall = ((p.tile[0], p.tile[1] - 1), (p.tile[0] + 1, p.tile[1] - 1))
        new = self._see(game)
        if new:
            self.log({"evento": "analise", "n": self.cv_count, "tile": list(p.tile), "vida": p.hp,
                      "zumbis": sorted(map(list, self.zombies)),
                      **{c: len(v) for c, v in self.found.items()},
                      "lidos": len(self.covered)})
        if p.busy:                                       # atacando, levando dano, pegando kit: espera
            self.base = None
            return BotInput()
        self._check_tries(game)
        here = p.target or p.tile
        if here != self.base:
            self.base, self.base_since = here, self.time
        self.stuck = {t: until for t, until in self.stuck.items() if until > self.time}
        self.ignore = {t: until for t, until in self.ignore.items() if until > self.time}

        # 1. combate: zumbi visto perto (indo ao elevador, só o colado)
        radius = S.BOT_ELEVATOR_ENGAGE if self.exit_target else S.BOT_ENGAGE_RADIUS
        threats = [z for z in self.zombies if chebyshev(z, here) <= radius and z not in self.ignore]
        if threats:
            self.state = COMBATE
            self.path, self.goal = [], None
            self._go_key, self.base = None, None         # depois replaneja do zero
            if p.target is not None:                     # termina o passo e para
                return BotInput()
            return self._fight(game, min(threats, key=lambda z: (chebyshev(z, p.tile), z)))
        self.attacks.clear()

        # 2. vida baixa, com kit e sem zumbi por perto: usa o kit
        if (p.hp <= S.BOT_HEAL_HP and getattr(p, "medkits", 0) > 0 and p.hp < S.PLAYER_HP
                and not getattr(p, "heal_queued", False)
                and not any(chebyshev(z, here) <= S.ZOMBIE_CHASE_RADIUS for z in self.zombies)):
            self.state = CURANDO
            self.log({"evento": "cura", "tile": list(p.tile), "vida": p.hp, "kits": p.medkits})
            return BotInput(heal=True)

        # 3. elevador de saída à vista: prioridade máxima
        out = self._elevator(game, here, new)
        if out is not None:
            return out

        # travessia: chegou do outro lado da porta?
        d = game.dungeon
        c = self.crossing
        if c and c["started"] and here not in d.door_at and here not in c["parent"]:
            if here in room_region(d, game.vision.explored, beyond_door(d, c["A"], c["dir"])):
                self._crossed(here)
            else:                                        # saiu do nó por outro lado (foi a um elevador):
                self.crossing = None                     # a porta continua por resolver
                self.log({"evento": "porta", "resultado": "interrompida", "porta": list(c["key"])})
        if here not in d.door_at:
            # 4. ler o nó onde está
            out = self._explore(game, here, new)
            if out is not None:
                return out
            # 5. pegar os kits do nó
            out = self._collect(game, here, new)
            if out is not None:
                return out
        # 6. busca em profundidade pelas portas
        return self._dfs(game, here, new)

    # -------------------------------------------------------------- andar
    def _go(self, game, here, goal, key, new, doors=False):
        """Anda até um tile em que `goal(tile)`. Devolve o BotInput do passo,
        None se já está num objetivo ou NOPATH se não há caminho. O caminho é
        refeito a cada tile, a cada análise e quando o destino muda. Com
        `doors`, sem outro caminho, passa por portas fechadas e as abre."""
        if key != self._go_key or new or self._planned_from != here or not self.path:
            d, explored = game.dungeon, game.vision.explored
            path = find_path(d, explored, here, goal, set(self.zombies) | set(self.stuck))
            if path is None:                             # tenta sem os zumbis no caminho
                path = find_path(d, explored, here, goal, set(self.stuck))
            if path is None and doors:                   # uma porta se fechou no caminho: reabre
                path = find_path(d, explored, here, goal, set(self.stuck), doors=True)
            self.path, self._go_key, self._planned_from = path, key, here
            self.goal = path[-1] if path else None
            if self.goal != self.last_goal_logged:
                self.last_goal_logged = self.goal
                self.log({"evento": "decisao", "tile": list(here), "estado": self.state,
                          "alvo": list(self.goal) if self.goal else None,
                          "faltam": len(self.targets), "sala": len(self.region)})
        if self.path is None:
            return NOPATH
        if not self.path:
            return None
        # travado no mesmo tile (zumbi que a visão não viu, por exemplo)?
        if self.base == here and self.time - self.base_since > S.BOT_STUCK_TIME:
            self.stuck[self.path[0]] = self.time + S.BOT_STUCK_FORGET
            self.log({"evento": "travado", "tile": list(here), "evita": list(self.path[0])})
            self.base_since = self.time
            self._go_key = None
        step = (self.path[0][0] - here[0], self.path[0][1] - here[1])
        if closed_door(game.dungeon, self.path[0]):
            return self._reopen(game, here, self.path[0], step)
        self.presses.clear()
        return BotInput(keys=step_keys(step))

    def _press_door(self, game, step):
        """Porta fechada à frente: para, vira para ela e só então aperta Espaço."""
        p, name = game.player, DIR_NAME[step]
        if p.target is not None:                         # no meio do passo: para antes
            return BotInput()
        if p.facing != name:                             # parado: só vira
            return BotInput(keys=Keys({FACING_KEY[name]: True}))
        return BotInput(space=True)

    def _reopen(self, game, here, tile, step):
        """Abre uma porta fechada que está no caminho."""
        out = self._press_door(game, step)
        if out.space:
            key = min(game.dungeon.door_at[tile].tiles)
            n = self.presses[key] = self.presses.get(key, 0) + 1
            if n > S.BOT_DOOR_TRIES:                     # não abre: evita por um tempo
                self.presses[key] = 0
                self.stuck[tile] = self.time + S.BOT_STUCK_FORGET
                self._go_key = None
                return BotInput()
            self.log({"evento": "porta", "resultado": "reabrindo", "porta": list(key), "tile": list(here)})
        return out

    def _check_tries(self, game):
        """Confere o resultado do último Espaço num kit ou no elevador."""
        p = game.player
        if self.door_hit is not None:
            door, was_open, zombie = self.door_hit
            self.door_hit = None
            if door.open != was_open:                    # mexeu na porta em vez de atacar: não havia zumbi colado
                self.ignore[zombie] = self.time + S.BOT_IGNORE_TIME
                self.log({"evento": "zumbi_falso", "zumbi": list(zombie), "porta": list(min(door.tiles)),
                          "aberta": door.open})
        if self.kit_try is not None:
            tile, before = self.kit_try
            self.kit_try = None
            if getattr(p, "medkits", 0) > before:
                self.kits_done.add(tile)
                self.log({"evento": "kit", "resultado": "pego", "tile": list(tile)})
            else:
                n = self.kit_tries[tile] = self.kit_tries.get(tile, 0) + 1
                if n >= S.BOT_PICKUP_TRIES:
                    self.kits_done.add(tile)
                    self.log({"evento": "kit", "resultado": "desistiu", "tile": list(tile)})
        if self.exit_try is not None:                    # ainda no jogo: não entrou
            tile, self.exit_try = self.exit_try, None
            n = self.exit_tries[tile] = self.exit_tries.get(tile, 0) + 1
            if n >= S.BOT_EXIT_TRIES:
                self.exit_bad.add(tile)
                self.log({"evento": "elevador", "resultado": "frente_ruim", "tile": list(tile)})

    # -------------------------------------------------------------- combate
    def _fight(self, game, zombie):
        p = game.player
        d, dmg = attack_direction(p.tile, zombie, p.facing)
        if dmg <= 0:
            return BotInput()
        if p.facing != d:                                # parado: apertar outra direção só vira
            return BotInput(keys=Keys({FACING_KEY[d]: True}))
        # sem zumbi colado de verdade, o Espaço abre/fecha a porta da frente (ou de baixo)
        dx, dy = DIRS[p.facing]
        door_at = game.dungeon.door_at
        door = door_at.get((p.tile[0] + dx, p.tile[1] + dy)) or door_at.get(p.tile)
        if chebyshev(zombie, p.tile) > 1:
            # longe: o Espaço abriria a porta ou entraria no elevador em vez de atacar
            lift = (p.tile[0], p.tile[1] - 1) in self.found["elevador"]
            if door or lift:
                return BotInput()                        # espera o zumbi chegar
            n = self.attacks.get(zombie, 0) + 1
            self.attacks[zombie] = n
            if n > S.BOT_MAX_FAR_ATTACKS:                # não chega (preso atrás de algo): deixa
                self.ignore[zombie] = self.time + S.BOT_IGNORE_TIME
                self.log({"evento": "ignora_zumbi", "zumbi": list(zombie)})
        elif door:
            if not any(chebyshev(z, zombie) <= 1 for z in self.zombies_before):
                return BotInput()                        # visto uma vez só: espera a próxima análise confirmar
            self.door_hit = (door, door.open, zombie)
        self.log({"evento": "ataque", "tile": list(p.tile), "direcao": d, "zumbi": list(zombie),
                  "dano_esperado": dmg, "vida": p.hp})
        return BotInput(space=True)

    # -------------------------------------------------------------- elevador
    def _elevator(self, game, here, new):
        """Elevador de saída visto: anda até a frente dele e aperta Espaço."""
        d, explored = game.dungeon, game.vision.explored
        _, exits = elevator_groups(self.found["elevador"], self.arrival_wall)
        fronts = set()
        for g in exits:
            if min(g) not in self.exit_seen:
                self.exit_seen.add(min(g))
                self.log({"evento": "elevador", "resultado": "visto", "tiles": sorted(map(list, g))})
            fronts |= elevator_fronts(g, d, explored) - self.exit_bad
        if not fronts:
            self.exit_target = None
            return None
        out = self._go(game, here, lambda t: t in fronts, "elevador", new, doors=True)
        if out is NOPATH:                                # à vista, mas sem caminho conhecido ainda
            self.exit_target = None
            return None
        self.state, self.exit_target = ELEVADOR, True
        if out is not None:
            return out
        if game.player.target is not None:
            return BotInput()
        if game.player.facing != "up":                   # de frente para ele: o Espaço não pega uma porta ao lado
            return BotInput(keys=Keys({FACING_KEY["up"]: True}))
        self.exit_try = here
        self.log({"evento": "elevador", "resultado": "tentativa", "tile": list(here)})
        return BotInput(space=True)

    # -------------------------------------------------------------- ler o nó
    def _explore(self, game, here, new):
        """Anda até a visão computacional ter lido o nó. None quando está lido."""
        d, explored = game.dungeon, game.vision.explored
        self.region = room_region(d, explored, here)
        self.targets = ((self.region - self.covered) | frontier(self.region, explored)) - self.unreachable
        if not self.targets:
            self._room_read(game)
            return None
        self.state = EXPLORANDO
        # no objetivo, parado, e o alvo não foi lido (visão não alcança): desiste dele
        if (self._go_key == "ler" and self.path == [] and self.base == here
                and self.time - self.base_since > S.BOT_STUCK_TIME):
            lost = {u for u in self.targets if chebyshev(u, here) <= S.BOT_GOAL_REACH + 1} or set(self.targets)
            self.unreachable |= lost
            self.log({"evento": "inalcancavel", "tiles": sorted(map(list, lost))})
            self.base_since = self.time
            self.targets -= lost
            self._go_key = None
            if not self.targets:
                self._room_read(game)
                return None
        out = self._go(game, here, view_goal(d, self.targets, S.BOT_GOAL_REACH), "ler", new)
        if out is NOPATH:
            self.unreachable |= self.targets
            self.log({"evento": "inalcancavel", "tiles": sorted(map(list, self.targets))})
            self._go_key = None
            return BotInput()
        return out or BotInput()                         # no objetivo: espera a próxima análise

    def _room_read(self, game):
        self.read_tiles |= self.region
        key = min(self.region)
        if key in self.done_regions:
            return
        self.done_regions.add(key)
        self.rooms_read += 1
        s = self.summary()
        game.show_message(f"Sala lida — {s['portas']} portas · {s['elevadores']} elevador · "
                          f"{s['kits']} kits · {s['zumbis']} zumbis à vista", 3.0)
        self.log({"evento": "sala_lida", "tiles": len(self.region),
                  "inalcancaveis": len(self.unreachable), "salas_lidas": self.rooms_read, **s})

    # -------------------------------------------------------------- kits
    def _collect(self, game, here, new):
        """Nó lido: anda até cada kit que a visão achou nele e aperta Espaço
        em cima. None quando não sobrou kit."""
        kits = {k for k in self.kits_confirmed() if k in self.region and k not in self.kits_done}
        if not kits:
            return None
        out = self._go(game, here, lambda t: t in kits, "kit", new)
        if out is NOPATH:
            self.kits_done |= kits
            self.log({"evento": "kit", "resultado": "sem_caminho", "tiles": sorted(map(list, kits))})
            return None
        self.state = COLETANDO
        if out is not None:
            return out
        if game.player.target is not None:
            return BotInput()
        self.kit_try = (here, getattr(game.player, "medkits", 0))
        return BotInput(space=True)

    # -------------------------------------------------------------- DFS
    def _dfs(self, game, here, new):
        d = game.dungeon
        if self.crossing:
            return self._cross(game, here, new)
        if self.back:
            return self._go_back(game, here, new)
        if here in d.door_at:                            # parado numa porta sem motivo: sai dela
            out = self._go(game, here, lambda t: t not in d.door_at, "sair_porta", new)
            return BotInput() if out in (None, NOPATH) else out
        if self._choose_door(game, here, self.region):  # porta nova colada no nó
            return self._cross(game, here, new)
        if self.stack and self.time >= self.back_wait:   # nó sem porta nova: volta
            self.back = self.stack.pop()
            self.state = VOLTANDO
            self.log({"evento": "voltando", "tile": list(here), "porta": list(self.back["key"]),
                      "pilha": len(self.stack)})
            return self._go_back(game, here, new)
        # pilha vazia (ou volta em espera): alguma porta pendente em qualquer nó já lido
        if self._choose_door(game, here, self.read_tiles):
            return self._cross(game, here, new)
        if self.stack:
            self.state = VOLTANDO
            return BotInput()
        if not self.map_doors:                           # reserva: portas que a visão não marcou
            self.map_doors = True
            self.log({"evento": "reserva", "tile": list(here)})
            return BotInput()
        if self.rounds < S.BOT_RETRY_ROUNDS:             # a saída existe: algo foi dado como perdido cedo demais
            self.rounds += 1
            for lost in (self.tried, self.door_cool, self.unreachable, self.stuck, self.exit_bad, self.exit_tries):
                lost.clear()
            self._go_key = None
            self.log({"evento": "nova_rodada", "n": self.rounds, "tile": list(here)})
            return BotInput()
        self.state = ANDAR_EXPLORADO
        self.path, self.goal = [], None
        if not self.finished_logged:
            self.finished_logged = True
            self.log({"evento": "andar_explorado", "salas_lidas": self.rooms_read,
                      "portas": len(self.tried)})
            game.show_message(f"Andar explorado — {self.rooms_read} salas, saída não achada", 4.0)
        return BotInput()

    def _door_tiles(self, game):
        tiles = set(self.found["porta"])
        if self.map_doors:
            explored = game.vision.explored
            tiles |= {t for t in game.dungeon.door_at if t in explored}
        return tiles

    def _choose_door(self, game, here, region):
        """Escolhe a porta não resolvida mais perto (pelo caminho) com um lado
        em `region` e começa a travessia. False se não há."""
        d = game.dungeon
        cands = {}
        for t in self._door_tiles(game):
            door = d.door_at.get(t)
            if door is None:
                continue
            key = min(door.tiles)
            if key in self.tried or self.door_cool.get(key, 0) > self.time:
                continue
            for a, step in door_crossings(d, region, t):
                b = beyond_door(d, a, step)
                if b in self.read_tiles:                 # aresta para um nó já visitado
                    self.tried.add(key)
                    self.log({"evento": "porta", "resultado": "ja_visitada", "porta": list(key)})
                    break
                cands[a] = (step, key)
        cands = {a: v for a, v in cands.items() if v[1] not in self.tried}
        if not cands:
            return False
        path = find_path(d, game.vision.explored, here, lambda t: t in cands, set(self.stuck))
        if path is None:                                 # só passando por uma porta que se fechou
            path = find_path(d, game.vision.explored, here, lambda t: t in cands, set(self.stuck), doors=True)
        if path is None:
            for _, key in cands.values():
                self.door_cool[key] = self.time + S.BOT_DOOR_COOLDOWN
            self.log({"evento": "porta", "resultado": "sem_caminho",
                      "portas": sorted(list(k) for k in {k for _, k in cands.values()})})
            return False
        a = path[-1] if path else here
        step, key = cands[a]
        self.crossing = {"A": a, "dir": step, "key": key, "presses": 0, "started": False,
                         "parent": frozenset(room_region(d, game.vision.explored, a))}
        self.log({"evento": "porta", "resultado": "escolhida", "porta": list(key), "lado": list(a),
                  "direcao": DIR_NAME[step]})
        return True

    def _cross(self, game, here, new):
        """Atravessa a porta: vai até A, vira, abre (Espaço) e passa reto."""
        c, d = self.crossing, game.dungeon
        self.state = PORTA
        a, (dx, dy) = c["A"], c["dir"]
        k = max(abs(here[0] - a[0]), abs(here[1] - a[1]))
        on_line = here == a or (here in d.door_at and here == (a[0] + dx * k, a[1] + dy * k))
        if not on_line:
            out = self._go(game, here, lambda t: t == a, ("porta", c["key"]), new, doors=True)
            if out is NOPATH:
                self._drop_crossing("sem_caminho")
                return BotInput()
            if out is not None:
                return out
        c["started"] = True
        nxt = (here[0] + dx, here[1] + dy)
        door = d.door_at.get(nxt)
        if door is not None and not door.open:
            out = self._press_door(game, (dx, dy))
            if not out.space:
                return out
            c["presses"] += 1
            if c["presses"] > S.BOT_DOOR_TRIES:
                self._drop_crossing("nao_abriu")
                return BotInput()
            self.log({"evento": "porta", "resultado": "abrindo", "porta": list(c["key"]), "tile": list(here)})
            return out
        if here == a and beyond_door(d, a, (dx, dy)) in self.read_tiles:
            self.tried.add(c["key"])
            self.log({"evento": "porta", "resultado": "ja_visitada", "porta": list(c["key"])})
            self.crossing = None
            return BotInput()
        if self.base == here and self.time - self.base_since > 2 * S.BOT_STUCK_TIME:
            self._drop_crossing("travado")
            return BotInput()
        return BotInput(keys=step_keys((dx, dy)))

    def _crossed(self, here):
        c = self.crossing
        self.crossing = None
        self.tried.add(c["key"])
        self.stack.append(c)
        self._go_key = None
        self.log({"evento": "atravessou", "porta": list(c["key"]), "tile": list(here), "pilha": len(self.stack)})

    def _drop_crossing(self, reason):
        c = self.crossing
        self.crossing = None
        self.door_cool[c["key"]] = self.time + S.BOT_DOOR_COOLDOWN
        self.log({"evento": "porta", "resultado": reason, "porta": list(c["key"])})

    def _go_back(self, game, here, new):
        """Volta pela porta do topo da pilha até o nó de onde veio."""
        b = self.back
        self.state = VOLTANDO
        if here in b["parent"] and here not in game.dungeon.door_at:
            self.back = None
            self.log({"evento": "voltou", "tile": list(here), "pilha": len(self.stack)})
            return BotInput()
        out = self._go(game, here, lambda t: t == b["A"], ("volta", b["key"]), new, doors=True)
        if out is NOPATH:                                # fica na pilha: tenta de novo quando `stuck` vencer
            self.back = None
            b["fails"] = b.get("fails", 0) + 1
            if b["fails"] < S.BOT_BACK_TRIES:
                self.stack.append(b)
                self.back_wait = self.time + S.BOT_STUCK_FORGET
            self.log({"evento": "voltando", "resultado": "sem_caminho", "porta": list(b["key"]), "vez": b["fails"]})
            return BotInput()
        return out or BotInput()

    # -------------------------------------------------------------- resumo
    def summary(self):
        """O que a visão computacional achou na sala (e nas paredes em volta)."""
        around = ring(self.region, 2)
        doors = {t for t in self.found["porta"] if t in around}
        lifts = {t for t in self.found["elevador"] if t in around}
        return {
            "portas": len(tile_groups(doors)),
            "elevadores": len(tile_groups(lifts)),
            "kits": len({t for t in self.kits_confirmed() if t in self.region}),
            "zumbis": len({t for t in self.zombies if t in self.region}),
        }

    def progress(self):
        """(lidos, total) da sala atual, para o HUD."""
        return len(self.region & self.covered), len(self.region | self.targets)
