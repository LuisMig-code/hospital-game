"""Gera os dados de treino da visão computacional (cv_detector.py).

Roda o jogo sem janela, andar por andar (uma seed cada): põe o personagem em
salas sorteadas (de propósito nas com elevador ou kit em parte das vezes),
abre/fecha portas, sorteia a animação dos elevadores, deixa os zumbis
surgirem, vagarem e perseguirem, ataca de vez em quando e captura o quadro
como ele aparece na tela (com e sem névoa, com e sem grid, em zooms
diferentes). Os rótulos de cada classe (cv_detector.CLASSES) vêm do estado
do jogo — só aqui; o detector nunca vê o estado:

    zumbi     tile onde um zumbi vivo e fora do chão está desenhado; ignora
              o zumbi ainda enterrado/afundando (só o buraco) ou morrendo e
              vizinhos quando o zumbi está no meio de um passo
    porta     os 2 tiles de cada porta (aberta ou fechada)
    elevador  os 2 tiles de parede de cada elevador (chegada e saída)
    kit       tile de cada kit médico no chão
    Com a névoa, porta, elevador e kit só contam em tiles já descobertos.

Cada tile vira os atributos de cv_detector.features. Guarda em
dataset/cv_tiles.npz: X (float16), y (tiles x classes: 1, 0 ou -1 =
ignorado), seed (índice da seed). Os tiles positivos em alguma classe
entram todos; dos outros, uma amostra dos perto de um objeto ou do
personagem (os difíceis) e uma do resto.

Uso: python tools/cv_dataset.py [n_seeds]      (padrão 80; as seeds 0..n-1)
"""
import os
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

import cv_detector as cv  # noqa: E402
import settings as S  # noqa: E402
from elevators import FRAMES as ELEVATOR_FRAMES  # noqa: E402
from player import tile_center  # noqa: E402
from tileset import draw_door  # noqa: E402
from sprites import zombie_low_frame  # noqa: E402
from zombies import DYING, SOLID_STATES  # noqa: E402

OUT = ROOT / "dataset" / "cv_tiles.npz"
SCENES_PER_SEED = 12            # salas visitadas por andar
SHOTS_PER_SCENE = 3             # quadros capturados em cada uma
RANDOM_NEGATIVES = 20           # negativos sorteados por quadro
HARD_NEGATIVES = 20             # negativos perto de um objeto ou do personagem, por quadro
NEAR = 26                       # px: zumbi a menos disso do centro de um vizinho = vizinho ignorado
DT = 1 / 30


class Keys(dict):
    def __getitem__(self, k):
        return dict.get(self, k, False)


MOVE_KEYS = [pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d]


def zombie_labels(game):
    """(positivos, ignorados) da classe zumbi."""
    pos, ignore = set(), set()
    for z in game.horde.active():
        tile = z.pixel_tile()
        if game.show_fog and tile not in game.vision.visible:
            continue                                   # não foi desenhado
        sunk = z.state != DYING and zombie_low_frame(z.kind, z.anim, z.frame)
        if z.state in SOLID_STATES and not sunk:
            pos.add(tile)
        else:
            ignore.add(tile)
            ignore.add((tile[0], tile[1] - 1))
        ox, oy = z.attack_offset()
        x, y = z.x + ox, z.y + oy
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (tile[0] + dx, tile[1] + dy)
                cx, cy = tile_center(n)
                if n != tile and abs(x - cx) < NEAR and abs(y - cy) < NEAR:
                    ignore.add(n)
    return pos, ignore - pos


def labels(game):
    """{classe: (positivos, ignorados)} do quadro atual, pelo estado do jogo.
    Porta, elevador e kit ficam no mapa: com a névoa, contam nos tiles já
    descobertos (os fora da visão aparecem escurecidos) e não nos pretos."""
    d = game.dungeon
    seen = game.vision.explored if game.show_fog else None

    def drawn(tiles):
        return {t for t in tiles if seen is None or t in seen}

    return {
        "zumbi": zombie_labels(game),
        "porta": (drawn(t for door in d.doors for t in door.tiles), set()),
        "elevador": (drawn([*d.elevator_in.wall, *d.elevator_out.wall]), set()),
        "kit": (drawn(k.tile for k in game.medkits), set()),
    }


def vary_map(game, rng):
    """Portas abertas/fechadas e animações dos elevadores sorteadas."""
    busy = game.horde.blocked_tiles() | {game.player.tile, game.player.target}
    changed = False
    for door in game.dungeon.doors:
        if rng.random() < 0.3 and not busy & set(door.tiles):
            door.open = not door.open
            door.opened = door.opened or door.open
            draw_door(game.map_surf, door, game.tiles)
            changed = True
    if changed:
        game.update_vision(force=True)


def vary_elevators(game, rng):
    for actor in (game.el_in, game.el_out):
        if rng.random() < 0.5:
            actor.play(rng.choice(list(ELEVATOR_FRAMES)))
            actor.update(rng.uniform(0, 1.0), S.ELEVATOR_FPS)


def setup(game, rng):
    """Liga/desliga névoa e grid e sorteia o zoom (muda o tamanho da imagem)."""
    game.show_fog = rng.random() < 0.7
    game.show_grid = rng.random() < 0.7
    game.zoom = game.zoom_target = rng.choice([1.0, 1.0, 1.3, 1.6, 2.0])


def place_player(game, rng):
    """Personagem num tile de chão livre de uma sala sorteada."""
    d = game.dungeon
    r = rng.random()
    kit_rooms = [d.room_at(k.tile) for k in game.medkits if d.room_at(k.tile)]
    if r < 0.25:                         # elevadores e kits são raros: visita de propósito
        room = rng.choice([d.elevator_in.room, d.elevator_out.room])
    elif r < 0.55 and kit_rooms:
        room = rng.choice(kit_rooms)
    else:
        room = rng.choice(d.rooms)
    blocked = game.horde.blocked_tiles() | {k.tile for k in game.medkits}
    cands = [(x, y) for y in range(room.y, room.y + room.h) for x in range(room.x, room.x + room.w)
             if d.is_walkable(x, y) and (x, y) not in blocked]
    if not cands:
        return False
    p = game.player
    p.tile, p.target = rng.choice(cands), None
    p.x, p.y = tile_center(p.tile)
    game.update_vision(force=True)
    return True


def play(game, rng, seconds):
    """Avança o jogo: anda às vezes, ataca às vezes; o personagem não morre."""
    keys = Keys()
    for _ in range(round(seconds / DT)):
        if rng.random() < 0.08:
            keys = Keys({rng.choice(MOVE_KEYS): True}) if rng.random() < 0.5 else Keys()
        if rng.random() < 0.03:
            game.action()
        game.player.hp = S.PLAYER_HP
        game.player.dead = False
        game.step(DT, keys)


def scenes(seeds, game=None, shots=SHOTS_PER_SCENE, per_seed=SCENES_PER_SEED):
    """Gera (índice da seed, rgb, cam, rótulos, visíveis) para cada quadro:
    rótulos = labels(game); visíveis = tiles à vista (None sem névoa)."""
    game = game or _new_game()
    for si, seed in enumerate(seeds):
        rng = random.Random(f"cv-{seed}")
        game.new_level(seed)
        game.phase, game.player_visible = "play", True       # pula a chegada do elevador
        for _ in range(per_seed):
            if not place_player(game, rng):
                continue
            setup(game, rng)
            vary_map(game, rng)
            play(game, rng, rng.uniform(0.3, 1.5))
            for _ in range(shots):
                play(game, rng, rng.uniform(0.2, 0.9))
                if game.phase != "play":                     # entrou no elevador: volta
                    game.phase, game.player_visible = "play", True
                vary_elevators(game, rng)
                view, cam = game.render_view()
                visible = set(game.vision.visible) if game.show_fog else None
                yield si, cv.surface_rgb(view), cam, labels(game), visible


def _new_game():
    import main
    return main.Game(0)


def label_matrix(tiles, lab):
    """Rótulos (tiles x classes): 1 = tem, 0 = não tem, -1 = ignorado."""
    y = np.zeros((len(tiles), len(cv.CLASSES)), np.int8)
    index = {t: i for i, t in enumerate(tiles)}
    for k, c in enumerate(cv.CLASSES):
        pos, ignore = lab[c]
        for t in ignore:
            if t in index:
                y[index[t], k] = -1
        for t in pos:
            if t in index:
                y[index[t], k] = 1
    return y


def sample(tiles, y, player_tile, rng):
    """Linhas escolhidas: todo tile positivo em alguma classe, até
    HARD_NEGATIVES negativos difíceis (até 2 tiles de um objeto ou do
    personagem) e RANDOM_NEGATIVES sorteados do resto. Tile só ignorado
    não entra."""
    near = {player_tile}
    for i in np.flatnonzero((y == 1).any(axis=1)):
        x0, y0 = tiles[i]
        near |= {(x0 + dx, y0 + dy) for dx in range(-2, 3) for dy in range(-2, 3)}
    positives, hard, others = [], [], []
    for i, t in enumerate(tiles):
        if (y[i] == 1).any():
            positives.append(i)
        elif (y[i] == -1).any():
            continue
        else:
            (hard if t in near else others).append(i)
    return (positives + rng.sample(hard, min(HARD_NEGATIVES, len(hard)))
            + rng.sample(others, min(RANDOM_NEGATIVES, len(others))))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    rng = random.Random(1)
    game = _new_game()
    Xs, ys, ss = [], [], []
    t0 = time.time()
    frames = 0
    for si, rgb, cam, lab, _ in scenes(range(n), game):
        tiles, X = cv.features(rgb, cam)
        y = label_matrix(tiles, lab)
        keep = sample(tiles, y, game.player.pixel_tile(), rng)
        Xs.append(X[keep].astype(np.float16))
        ys.append(y[keep])
        ss.append(np.full(len(keep), si, np.int16))
        frames += 1
        if frames % 100 == 0:
            npos = (np.concatenate(ys) == 1).sum(axis=0)
            print(f"  {frames} quadros, seed {si + 1}/{n}, positivos {dict(zip(cv.CLASSES, npos.tolist()))}, "
                  f"{time.time() - t0:.0f} s")
    X, y, s = np.concatenate(Xs), np.concatenate(ys), np.concatenate(ss)
    OUT.parent.mkdir(exist_ok=True)
    np.savez_compressed(OUT, X=X, y=y, seed=s)
    npos = (y == 1).sum(axis=0)
    print(f"{frames} quadros -> {len(y)} tiles em {OUT}; positivos: {dict(zip(cv.CLASSES, npos.tolist()))}")


if __name__ == "__main__":
    main()
