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


def fake_game(dungeon, tile, zombies=(), facing="down"):
    p = SimpleNamespace(tile=tile, target=None, facing=facing, busy=False, dead=False, hp=10)
    return SimpleNamespace(dungeon=dungeon, phase="play", player=p, cv_count=1,
                           cv_seen=frozenset(ALL), cv_found={"zumbi": set(zombies), "porta": set(),
                                                             "elevador": set(), "kit": set()},
                           vision=SimpleNamespace(explored=ALL), show_message=lambda *a: None)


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

    def test_room_read_when_everything_covered(self):
        g = fake_game(ROOM, (1, 1))
        messages = []
        g.show_message = lambda text, *a: messages.append(text)
        bot = B.RoomBot()
        out = bot.update(g, 1 / 30)
        self.assertEqual(bot.state, B.SALA_LIDA)
        self.assertFalse(any(out.keys.values()))
        self.assertEqual(bot.progress(), (16, 16))
        self.assertTrue(messages and messages[0].startswith("Sala lida"))

    def test_waits_outside_play(self):
        g = fake_game(ROOM, (3, 3), zombies={(4, 3)})
        g.phase = "arrive"
        out = B.RoomBot().update(g, 1 / 30)
        self.assertFalse(out.space or any(out.keys.values()))


class GameBotTests(unittest.TestCase):
    def test_bot_reads_the_spawn_room(self):
        import main
        g = main.Game(42)
        if not g.cv.ready:
            self.skipTest("modelo não treinado")
        g.cv_sync = True
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
        self.assertIsNotNone(g.bot)
        self.assertTrue(g.show_cv)                        # o bot enxerga pela visão computacional
        dt, room = 1 / 30, None
        for _ in range(int(60 / dt)):
            g.frame(dt, main._NO_KEYS)
            if room is None and g.phase == "play":
                room = g.dungeon.room_at(g.player.tile)
            if g.bot.state == B.SALA_LIDA:
                break
        self.assertEqual(g.bot.state, B.SALA_LIDA)
        self.assertFalse(g.player.dead)
        floor = {(x, y) for y in range(room.y, room.y + room.h) for x in range(room.x, room.x + room.w)
                 if g.dungeon.is_floor(x, y)}
        self.assertLessEqual(floor, g.bot.covered)        # a sala inteira foi analisada
        g.draw_hud()
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
        self.assertIsNone(g.bot)


if __name__ == "__main__":
    unittest.main()
