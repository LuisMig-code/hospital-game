"""Gera os dados de treino da visão computacional (cv_detector.py).

Roda o jogo sem janela, andar por andar (uma seed cada): põe o personagem em
salas sorteadas, deixa os zumbis surgirem, vagarem e perseguirem, ataca de
vez em quando e captura o quadro como ele aparece na tela (com e sem névoa,
com e sem grid, em zooms diferentes). Os rótulos vêm do estado do jogo —
só aqui; o detector nunca vê o estado:

    positivo  tile onde um zumbi vivo e fora do chão está desenhado
    ignorado  zumbi ainda enterrado/afundando (só o buraco) ou morrendo, e
              tiles vizinhos quando o zumbi está perto da divisa (no meio
              de um passo), onde a janela mostra meio zumbi
    negativo  todo o resto (piso, paredes, móveis, portas, kits, elevador,
              o personagem, a névoa...)

Cada tile vira os atributos de cv_detector.features. Guarda em
dataset/cv_tiles.npz: X (float16), y (1/0), seed (índice da seed).
Os positivos entram todos; dos negativos, uma amostra dos perto de um
zumbi ou do personagem (os difíceis) e uma do resto.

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
from player import tile_center  # noqa: E402
from sprites import zombie_low_frame  # noqa: E402
from zombies import DYING, SOLID_STATES  # noqa: E402

OUT = ROOT / "dataset" / "cv_tiles.npz"
SCENES_PER_SEED = 12            # salas visitadas por andar
SHOTS_PER_SCENE = 3             # quadros capturados em cada uma
RANDOM_NEGATIVES = 20           # negativos sorteados por quadro
HARD_NEGATIVES = 15             # negativos perto de um zumbi ou do personagem, por quadro
NEAR = 26                       # px: zumbi a menos disso do centro de um vizinho = vizinho ignorado
DT = 1 / 30


class Keys(dict):
    def __getitem__(self, k):
        return dict.get(self, k, False)


MOVE_KEYS = [pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d]


def labels(game):
    """(positivos, ignorados): tiles do quadro atual, pelo estado do jogo."""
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


def setup(game, rng):
    """Liga/desliga névoa e grid e sorteia o zoom (muda o tamanho da imagem)."""
    game.show_fog = rng.random() < 0.7
    game.show_grid = rng.random() < 0.7
    game.zoom = game.zoom_target = rng.choice([1.0, 1.0, 1.3, 1.6, 2.0])


def place_player(game, rng):
    """Personagem num tile de chão livre de uma sala sorteada."""
    d = game.dungeon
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
    """Gera (índice da seed, rgb, cam, positivos, ignorados) para cada quadro."""
    game = game or _new_game()
    for si, seed in enumerate(seeds):
        rng = random.Random(f"cv-{seed}")
        game.new_level(seed)
        game.phase, game.player_visible = "play", True       # pula a chegada do elevador
        for _ in range(per_seed):
            if not place_player(game, rng):
                continue
            setup(game, rng)
            play(game, rng, rng.uniform(0.3, 1.5))
            for _ in range(shots):
                play(game, rng, rng.uniform(0.2, 0.9))
                if game.phase != "play":                     # entrou no elevador: volta
                    game.phase, game.player_visible = "play", True
                view, cam = game.render_view()
                pos, ignore = labels(game)
                yield si, cv.surface_rgb(view), cam, pos, ignore


def _new_game():
    import main
    return main.Game(0)


def sample(tiles, X, pos, ignore, player_tile, rng):
    """Índices escolhidos e rótulos: todos os positivos, até HARD_NEGATIVES
    negativos difíceis (até 2 tiles de um zumbi ou do personagem) e
    RANDOM_NEGATIVES sorteados do resto."""
    near = set()
    for (x0, y0) in list(pos) + [player_tile]:
        near |= {(x0 + dx, y0 + dy) for dx in range(-2, 3) for dy in range(-2, 3)}
    positives, hard, others = [], [], []
    for i, t in enumerate(tiles):
        if t in ignore:
            continue
        (positives if t in pos else hard if t in near else others).append(i)
    neg = (rng.sample(hard, min(HARD_NEGATIVES, len(hard)))
           + rng.sample(others, min(RANDOM_NEGATIVES, len(others))))
    return positives + neg, [1] * len(positives) + [0] * len(neg)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    rng = random.Random(1)
    game = _new_game()
    Xs, ys, ss = [], [], []
    t0 = time.time()
    frames = 0
    for si, rgb, cam, pos, ignore in scenes(range(n), game):
        tiles, X = cv.features(rgb, cam)
        keep, y = sample(tiles, X, pos, ignore, game.player.pixel_tile(), rng)
        Xs.append(X[keep].astype(np.float16))
        ys.append(np.array(y, np.int8))
        ss.append(np.full(len(y), si, np.int16))
        frames += 1
        if frames % 50 == 0:
            npos = sum(int(a.sum()) for a in ys)
            print(f"  {frames} quadros, seed {si + 1}/{n}, {npos} positivos, {time.time() - t0:.0f} s")
    X, y, s = np.concatenate(Xs), np.concatenate(ys), np.concatenate(ss)
    OUT.parent.mkdir(exist_ok=True)
    np.savez_compressed(OUT, X=X, y=y, seed=s)
    print(f"{frames} quadros -> {len(y)} tiles ({int(y.sum())} com zumbi) em {OUT}")


if __name__ == "__main__":
    main()
