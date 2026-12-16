"""Testes do bot que lê a sala (bot.py)."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame  # noqa: E402

import bot as B  # noqa: E402
import settings as S  # noqa: E402
from combat import damage_map  # noqa: E402
from doors import Door  # noqa: E402
from dungeon import FLOOR, WALL, Dungeon  # noqa: E402
from player import DIRS  # noqa: E402


def make(rows):
    """'.' chão, '#' parede, 'D' porta (fechada), 'm' móvel."""
    grid = [[WALL if c == "#" else FLOOR for c in row] for row in rows]
    d = Dungeon(0, len(rows[0]), len(rows), grid)
    doors = [(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == "D"]
    if doors:
        door = Door(tiles=doors, side="right", room=None)
        d.doors.append(door)
        for t in doors:
            d.door_at[t] = door
    d.blocked = {(x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == "m"}
    return d


ROOM = make([
    "##########",
    "#....#...#",
    "#.m..D...#",
    "#....D...#",
    "#....#...#",
    "##########",
])
ALL = {(x, y) for y in range(ROOM.height) for x in range(ROOM.width)}


def chebyshev(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class RegionTests(unittest.TestCase):
    def test_region_stops_at_doors_and_keeps_furniture(self):
        region = B.room_region(ROOM, ALL, (1, 1))
        self.assertEqual(region, {(x, y) for x in range(1, 5) for y in range(1, 5)})
        self.assertIn((2, 2), region)                     # móvel é chão da sala
        self.assertNotIn((5, 2), region)                  # porta
        self.assertNotIn((6, 2), region)                  # o outro lado

    def test_region_only_uses_explored_tiles(self):
        explored = {(x, y) for x in range(0, 3) for y in range(0, 6)}
        region = B.room_region(ROOM, explored, (1, 1))
        self.assertTrue(all(x <= 2 for x, _ in region))
        self.assertIn((3, 1), B.frontier(region, explored))   # a sala continua para a direita

    def test_full_view_has_no_frontier(self):
        region = B.room_region(ROOM, ALL, (1, 1))
        self.assertEqual(B.frontier(region, ALL), set())


class PathTests(unittest.TestCase):
    def test_path_does_not_cut_corners(self):
        d = make([
            "#####",
            "#...#",
            "#.#.#",
            "#...#",
            "#####",
        ])
        path = B.find_path(d, ALL, (1, 1), lambda t: t == (3, 3))
        tiles = [(1, 1)] + path
        for a, b in zip(tiles, tiles[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            self.assertEqual(chebyshev(a, b), 1)
            if dx and dy:                                 # diagonal só sem quina no meio
                self.assertTrue(d.is_walkable(a[0] + dx, a[1]) and d.is_walkable(a[0], a[1] + dy))
        self.assertEqual(path[-1], (3, 3))

    def test_path_avoids_blocked_furniture_and_unexplored(self):
        path = B.find_path(ROOM, ALL, (1, 2), lambda t: t == (4, 2), blocked={(3, 2)})
        self.assertNotIn((2, 2), path)                    # móvel
        self.assertNotIn((3, 2), path)                    # zumbi
        self.assertEqual(path[-1], (4, 2))
        explored = {(x, y) for x in range(0, 3) for y in range(0, 6)}
        self.assertIsNone(B.find_path(ROOM, explored, (1, 2), lambda t: t == (4, 2)))

    def test_closed_door_blocks_path(self):
        self.assertIsNone(B.find_path(ROOM, ALL, (1, 1), lambda t: t == (7, 2)))

    def test_view_goal_needs_line_of_sight(self):
        d = make([
            "#######",
            "#.....#",
            "#.###.#",
            "#.....#",
            "#######",
        ])
        goal = B.view_goal(d, {(3, 3)}, 2)
        self.assertFalse(goal((3, 1)))                    # a parede do meio tapa
        self.assertTrue(goal((1, 3)))


class AttackTests(unittest.TestCase):
    def test_every_tile_within_two_is_hit(self):
        p = (10, 10)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                z = (10 + dx, 10 + dy)
                if z == p:
                    continue
                d, dmg = B.attack_direction(p, z)
                fx, fy = DIRS[d]
                self.assertGreater(dmg, 0, z)
                self.assertEqual(damage_map((10 + fx, 10 + fy), p)[z], dmg)

    def test_adjacent_straight_is_full_damage_and_keeps_facing_on_tie(self):
        self.assertEqual(B.attack_direction((5, 5), (6, 5)), ("right", S.ATTACK_DAMAGE[0]))
        d, _ = B.attack_direction((5, 5), (6, 6), facing="down")
        self.assertEqual(d, "down")                       # diagonal: já virado para um lado serve


def fake_game(dungeon, tile, zombies=(), facing="down", seen=None, explored=None):
    p = SimpleNamespace(tile=tile, target=None, facing=facing, busy=False, dead=False, hp=10,
                        medkits=0, heal_queued=False)
    every = {(x, y) for y in range(dungeon.height) for x in range(dungeon.width)}
    return SimpleNamespace(dungeon=dungeon, phase="play", player=p, cv_count=1, cv_me=frozenset(),
                           cv_seen=frozenset(every if seen is None else seen),
                           cv_found={"zumbi": set(zombies), "porta": set(), "elevador": set(), "kit": set()},
                           vision=SimpleNamespace(explored=every if explored is None else explored),
                           show_message=lambda *a: None)


def room():
    """ROOM novo (as portas mudam de estado nos testes)."""
    return make([
        "##########",
        "#....#...#",
        "#.m..D...#",
        "#....D...#",
        "#....#...#",
        "##########",
    ])


LEFT = {(x, y) for x in range(1, 5) for y in range(1, 5)}
RIGHT = {(x, y) for x in range(6, 9) for y in range(1, 5)}


def tick(bot, g, n=1):
    """n quadros, cada um com uma análise nova da visão computacional."""
    out = None
    for _ in range(n):
        g.cv_count += 1
        out = bot.update(g, 1 / 30)
    return out


class BotTests(unittest.TestCase):
    def test_turns_then_attacks_adjacent_zombie(self):
        g = fake_game(ROOM, (3, 3), zombies={(4, 3)}, facing="down")
        bot = B.RoomBot()
        out = bot.update(g, 1 / 30)
        self.assertEqual(bot.state, B.COMBATE)
        self.assertTrue(out.keys[pygame.K_d])             # só vira para a direita
        self.assertFalse(out.space)
        g.player.facing = "right"
        out = bot.update(g, 1 / 30)
        self.assertTrue(out.space)
        self.assertFalse(any(out.keys.values()))          # não anda enquanto luta

    def test_far_zombie_ignored_while_exploring(self):
        g = fake_game(ROOM, (1, 1), zombies={(4, 1)})    # zumbi a 3 tiles: ainda não luta
        g.cv_seen = frozenset(ALL - {(4, 4)})            # falta ler o canto de baixo
        bot = B.RoomBot()
        out = bot.update(g, 1 / 30)
        self.assertEqual(bot.state, B.EXPLORANDO)
        self.assertTrue(any(out.keys.values()))           # anda para o resto da sala

    def test_room_read_then_looks_for_doors(self):
        g = fake_game(ROOM, (1, 1))
        messages = []
        g.show_message = lambda text, *a: messages.append(text)
        bot = B.RoomBot()
        out = bot.update(g, 1 / 30)
        self.assertNotEqual(bot.state, B.EXPLORANDO)
        self.assertEqual(bot.rooms_read, 1)
        self.assertFalse(out.space or any(out.keys.values()))
        self.assertEqual(bot.progress(), (16, 16))
        self.assertTrue(messages and messages[0].startswith("Sala lida"))
        self.assertLessEqual(LEFT, bot.read_tiles)

    def test_waits_outside_play(self):
        g = fake_game(ROOM, (3, 3), zombies={(4, 3)})
        g.phase = "arrive"
        out = B.RoomBot().update(g, 1 / 30)
        self.assertFalse(out.space or any(out.keys.values()))


class GraphTests(unittest.TestCase):
    def test_door_crossings_from_each_side(self):
        self.assertEqual(B.door_crossings(ROOM, LEFT, (5, 2)), [((4, 2), (1, 0))])
        self.assertEqual(B.door_crossings(ROOM, RIGHT, (5, 3)), [((6, 3), (-1, 0))])
        self.assertEqual(B.door_crossings(ROOM, LEFT, (4, 2)), [])        # não é porta
        d = make([
            "#######",
            "#.....#",
            "###DD##",
            "#.....#",
            "#######",
        ])
        top = {(x, 1) for x in range(1, 6)}
        bottom = {(x, 3) for x in range(1, 6)}
        self.assertEqual(B.door_crossings(d, top, (3, 2)), [((3, 1), (0, 1))])
        self.assertEqual(B.door_crossings(d, bottom, (4, 2)), [((4, 3), (0, -1))])
        self.assertEqual(B.beyond_door(d, (3, 1), (0, 1)), (3, 3))

    def test_tile_groups(self):
        groups = B.tile_groups({(5, 2), (5, 3), (9, 9), (10, 9)})
        self.assertEqual(groups, [frozenset({(5, 2), (5, 3)}), frozenset({(9, 9), (10, 9)})])

    def test_elevator_groups_split_arrival_and_exit(self):
        arrival, exits = B.elevator_groups({(2, 0), (3, 0), (8, 0), (9, 0)}, ((2, 0), (3, 0)))
        self.assertEqual(arrival, [frozenset({(2, 0), (3, 0)})])
        self.assertEqual(exits, [frozenset({(8, 0), (9, 0)})])
        self.assertEqual(B.elevator_fronts(exits[0], ROOM, ALL), {(8, 1)})   # (9,1) é parede
        self.assertEqual(B.elevator_fronts(frozenset({(7, 0), (8, 0)}), ROOM, ALL), {(7, 1), (8, 1)})


class DfsTests(unittest.TestCase):
    def test_opens_closed_door_and_walks_through(self):
        d = room()
        g = fake_game(d, (4, 2), facing="down")
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        out = tick(bot, g)
        self.assertEqual(bot.state, B.PORTA)
        self.assertTrue(out.keys[pygame.K_d])             # parado: só vira para a porta
        self.assertFalse(out.space)
        g.player.facing = "right"
        out = tick(bot, g)
        self.assertTrue(out.space)                        # abre
        door = d.door_at[(5, 2)]
        door.open = True
        out = tick(bot, g)
        self.assertFalse(out.space)                       # aberta: nunca Espaço (fecharia)
        self.assertTrue(out.keys[pygame.K_d])             # passa reto
        g.player.tile = (6, 2)                            # do outro lado
        tick(bot, g)
        self.assertIn((5, 2), bot.tried)
        # a sala da direita não tem porta nova: a porta sai da pilha e ele volta por ela
        self.assertEqual(bot.stack, [])
        self.assertEqual(bot.back["key"], (5, 2))
        self.assertEqual(bot.state, B.VOLTANDO)

    def test_door_to_visited_node_is_not_crossed(self):
        d = room()
        d.door_at[(5, 2)].open = True
        g = fake_game(d, (4, 2), facing="right")
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        bot.dungeon = d                                   # sem o reset do andar novo
        bot.read_tiles |= RIGHT
        out = tick(bot, g)
        self.assertIn((5, 2), bot.tried)
        self.assertIsNone(bot.crossing)
        self.assertFalse(out.space)
        self.assertEqual(bot.stack, [])

    def test_backtracks_through_the_door_it_came_from(self):
        d = room()
        d.door_at[(5, 2)].open = True
        g = fake_game(d, (7, 2))
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        bot.dungeon = d
        bot.start, bot.read_tiles = (1, 1), set(LEFT)
        bot.tried.add((5, 2))
        bot.stack.append({"A": (4, 2), "dir": (1, 0), "key": (5, 2), "presses": 0, "started": True,
                          "parent": frozenset(LEFT)})
        out = tick(bot, g)
        self.assertEqual(bot.state, B.VOLTANDO)
        self.assertTrue(out.keys[pygame.K_a])             # anda para a esquerda, rumo à porta
        self.assertEqual(bot.stack, [])
        g.player.tile = (4, 2)                            # chegou ao nó de onde veio
        tick(bot, g)
        self.assertIsNone(bot.back)

    def test_whole_floor_explored_without_exit(self):
        d = room()
        d.door_at[(5, 2)].open = True
        g = fake_game(d, (1, 1))
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        bot.dungeon = d
        bot.read_tiles = set(LEFT | RIGHT)
        for _ in range(4 * (S.BOT_RETRY_ROUNDS + 1)):
            tick(bot, g)
        self.assertEqual(bot.rounds, S.BOT_RETRY_ROUNDS)  # tentou de novo antes de desistir
        self.assertEqual(bot.state, B.ANDAR_EXPLORADO)


def door_entry():
    return {"A": (4, 2), "dir": (1, 0), "key": (5, 2), "presses": 0, "started": True, "parent": frozenset(LEFT)}


class StuckTests(unittest.TestCase):
    """Causas dos travamentos achados com tools/bot_stuck.py (docs/bot.md)."""

    def crossed(self, **kw):
        """O personagem acabou de passar da sala da esquerda para a da direita."""
        d = room()
        d.door_at[(5, 2)].open = True
        g = fake_game(d, (6, 2), facing="left", **kw)
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        bot.dungeon = d
        bot.start, bot.read_tiles = (1, 1), set(LEFT)
        bot.tried.add((5, 2))
        bot.stack.append(door_entry())
        return d, g, bot

    def test_own_detection_is_not_a_zombie(self):
        _, g, bot = self.crossed(zombies={(5, 2)})
        g.cv_me = frozenset({(5, 2)})                     # ele estava na porta quando o quadro foi capturado
        for _ in range(3):
            self.assertFalse(tick(bot, g).space)
            self.assertNotEqual(bot.state, B.COMBATE)

    def test_attack_next_to_a_door_needs_two_analyses(self):
        _, g, bot = self.crossed(zombies={(5, 2)})
        self.assertFalse(tick(bot, g).space)              # visto uma vez: espera
        self.assertFalse(bot.update(g, 1 / 30).space)     # mesma análise: ainda espera
        self.assertTrue(tick(bot, g).space)               # confirmado

    def test_toggling_the_door_instead_of_hitting_ignores_the_zombie(self):
        d, g, bot = self.crossed(zombies={(5, 2)})
        tick(bot, g)
        self.assertTrue(tick(bot, g).space)
        d.door_at[(5, 2)].open = False                    # o Espaço fechou a porta: não havia zumbi
        tick(bot, g)
        self.assertIn((5, 2), bot.ignore)
        self.assertNotEqual(bot.state, B.COMBATE)

    def test_reopens_a_closed_door_on_the_way_back(self):
        d, g, bot = self.crossed()
        door = d.door_at[(5, 2)]
        door.open = False
        g.player.facing = "down"
        out = tick(bot, g)
        self.assertEqual(bot.state, B.VOLTANDO)
        self.assertEqual(bot.back["key"], (5, 2))         # a volta não é descartada
        self.assertTrue(out.keys[pygame.K_a])             # vira para a porta
        g.player.facing = "left"
        self.assertTrue(tick(bot, g).space)               # abre
        door.open = True
        out = tick(bot, g)
        self.assertFalse(out.space)
        self.assertTrue(out.keys[pygame.K_a])             # e passa

    def test_path_through_closed_doors_is_straight(self):
        self.assertIsNone(B.find_path(ROOM, ALL, (4, 1), lambda t: t == (7, 2)))
        path = B.find_path(ROOM, ALL, (4, 1), lambda t: t == (7, 2), doors=True)
        self.assertEqual(path, [(4, 2), (5, 2), (6, 2), (7, 2)])

    def test_blocked_way_back_stays_on_the_stack(self):
        _, g, bot = self.crossed()
        bot.read_tiles |= RIGHT
        bot.stuck = {(5, 2): 2.0, (5, 3): 2.0}            # caminho evitado por um tempo
        tick(bot, g)
        self.assertEqual([c["key"] for c in bot.stack], [(5, 2)])
        tick(bot, g)
        self.assertEqual(bot.state, B.VOLTANDO)           # espera, não dá o andar por explorado
        bot.time += S.BOT_STUCK_FORGET
        out = tick(bot, g)
        self.assertTrue(out.keys[pygame.K_a])             # tenta de novo e vai

    def test_retry_round_releases_doors_given_up(self):
        d = room()
        g = fake_game(d, (4, 2), facing="right")
        g.cv_found["porta"] = {(5, 2), (5, 3)}
        bot = B.RoomBot()
        bot.dungeon = d
        bot.tried.add((5, 2))                             # dada como resolvida, mas o outro lado nunca foi lido
        for _ in range(4):
            out = tick(bot, g)
            if out.space:
                break
        self.assertEqual(bot.rounds, 1)
        self.assertTrue(out.space)                        # abre a porta

    def test_interrupted_crossing_is_not_a_crossing(self):
        d = make([
            "############",
            "#..#....D..#",
            "#.......D..#",
            "#..#....D..#",
            "############",
        ])
        d.door_at[(8, 1)].open = True
        g = fake_game(d, (2, 1))
        bot = B.RoomBot()
        bot.dungeon, bot.start = d, (5, 1)
        bot.read_tiles = {(x, y) for x in range(1, 8) for y in range(1, 4)}
        # travessia começada em (7, 1); um elevador falso o levou para um nó que não é o de lá
        bot.crossing = {"A": (7, 1), "dir": (1, 0), "key": (8, 1), "presses": 1, "started": True,
                        "parent": frozenset({(7, 1), (7, 2), (7, 3)})}
        events = []
        bot.log = events.append
        tick(bot, g)
        self.assertEqual(bot.stack, [])
        self.assertNotIn((8, 1), bot.tried)
        self.assertIn("interrompida", [e.get("resultado") for e in events])

    def test_elevator_on_a_door_tile_is_ignored(self):
        g = fake_game(room(), (1, 1))
        g.cv_found["elevador"] = {(5, 2)}
        bot = B.RoomBot()
        tick(bot, g)
        self.assertEqual(bot.found["elevador"], set())
        self.assertEqual(bot.exit_seen, set())


class PositionWatchTests(unittest.TestCase):
    """A regra dos 10 s de tools/bot_stuck.py."""

    def samples(self, tile_at, seconds=25):
        from tools.bot_stuck import PositionWatch
        w = PositionWatch()
        out = [w.feed(i / 10, tile_at(i / 10)) for i in range(seconds * 10 + 1)]
        return [k for k in out if k], w.count

    def test_standing_still(self):
        self.assertEqual(self.samples(lambda t: (3, 3)), (["parado", "parado"], 2))

    def test_walking_in_circles(self):
        self.assertEqual(self.samples(lambda t: (3 + int(t) % 5, 3)), (["em_circulo", "em_circulo"], 2))

    def test_walking_away(self):
        self.assertEqual(self.samples(lambda t: (int(t), 3)), ([], 0))


class ItemTests(unittest.TestCase):
    def test_collects_confirmed_kit_after_reading_the_room(self):
        d = room()
        g = fake_game(d, (1, 1))
        g.cv_found["kit"] = {(3, 3)}
        bot = B.RoomBot()
        tick(bot, g)
        self.assertNotEqual(bot.state, B.COLETANDO)       # visto uma vez só: ainda não conta
        out = tick(bot, g)
        self.assertEqual(bot.state, B.COLETANDO)
        self.assertTrue(any(out.keys.values()))           # anda até ele (desviando do móvel)
        g.player.tile = (3, 3)
        out = tick(bot, g)
        self.assertTrue(out.space)
        g.player.medkits = 1                              # o Game guardou o kit
        tick(bot, g)
        self.assertIn((3, 3), bot.kits_done)

    def test_single_false_detection_is_ignored(self):
        g = fake_game(room(), (1, 1))
        bot = B.RoomBot()
        g.cv_found["kit"] = {(3, 3)}
        tick(bot, g)
        g.cv_found["kit"] = set()
        tick(bot, g, 3)
        self.assertEqual(bot.kits_confirmed(), set())

    def test_exit_elevator_has_priority_over_reading(self):
        d = room()
        g = fake_game(d, (1, 4), seen={(1, 4)})           # quase nada lido ainda
        bot = B.RoomBot()
        tick(bot, g)                                      # nasce em (1,4): chegada em (1,3)-(2,3)
        g.cv_found["elevador"] = {(1, 3), (2, 3), (3, 0), (4, 0)}
        out = tick(bot, g)
        self.assertEqual(bot.state, B.ELEVADOR)
        self.assertTrue(any(out.keys.values()))
        g.player.tile = (3, 1)
        out = tick(bot, g)
        self.assertTrue(out.keys[pygame.K_w])             # de frente para ele (não para uma porta ao lado)
        self.assertFalse(out.space)
        g.player.facing = "up"
        out = tick(bot, g)
        self.assertTrue(out.space)                        # entra
        self.assertEqual(bot.exit_try, (3, 1))

    def test_heals_when_low_and_safe(self):
        g = fake_game(room(), (1, 1))
        g.player.hp, g.player.medkits = 3, 1
        out = B.RoomBot().update(g, 1 / 30)
        self.assertTrue(out.heal)
        g = fake_game(room(), (1, 1), zombies={(4, 4)})   # zumbi a 3: não é hora
        g.player.hp, g.player.medkits = 3, 1
        out = B.RoomBot().update(g, 1 / 30)
        self.assertFalse(out.heal)


class GameBotTests(unittest.TestCase):
    def test_bot_reads_rooms_and_takes_the_exit(self):
        import main
        g = main.Game(42)
        if not g.cv.ready:
            self.skipTest("modelo não treinado")
        g.cv_sync = True
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
        self.assertIsNotNone(g.bot)
        self.assertTrue(g.show_cv)                        # o bot enxerga pela visão computacional
        events = []
        g.bot.log = events.append
        dt, room, first = 1 / 30, None, None
        for _ in range(int(120 / dt)):
            g.frame(dt, main._NO_KEYS)
            if room is None and g.phase == "play":
                room = g.dungeon.room_at(g.player.tile)
            if first is None and g.bot.rooms_read:
                first = set(g.bot.covered)
            if g.phase == "exit":
                break
        floor = {(x, y) for y in range(room.y, room.y + room.h) for x in range(room.x, room.x + room.w)
                 if g.dungeon.is_floor(x, y)}
        self.assertLessEqual(floor, first)                # a sala inicial foi lida inteira antes de sair
        kinds = {e["evento"] for e in events}
        self.assertIn("atravessou", kinds)                # foi para outras salas
        self.assertGreaterEqual(g.bot.rooms_read, 2)
        self.assertFalse(g.player.dead)
        self.assertEqual(g.phase, "exit")                 # entrou no elevador de saída
        g.draw_hud()
        g.bot.state, g.bot.path = B.EXPLORANDO, None      # sem caminho: o desenho não quebra
        g.draw_world()
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
        self.assertIsNone(g.bot)


if __name__ == "__main__":
    unittest.main()
