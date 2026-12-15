"""Mede o bot (bot.py) sem janela: roda o jogo com o bot em várias seeds e
mostra, por seed, se ele achou o elevador de saída e como foi.

A visão computacional roda na hora (`cv_sync`), uma análise a cada
CV_INTERVAL de jogo, como no jogo de verdade. O tempo é de **jogo**, não de
relógio (a simulação roda mais rápido ou mais devagar que o tempo real).

Uso:
    python tools/bot_eval.py [seeds...] [--tempo S] [--andares N] [--log]

    seeds       padrão: 0 1 2 3 4 5 42 hospital
    --tempo S   limite de tempo de jogo por seed (padrão 600 s)
    --andares N quantos elevadores de saída pegar por seed (padrão 1)
    --log       mostra os eventos do bot (porta, voltando, kit, elevador...)

Colunas: andar alcançado, tempo de jogo até o fim, salas do andar onde o
bot pisou / salas do andar, kits pegos, curas, golpes recebidos, mortes e o
estado final do bot.
"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

import main  # noqa: E402

SHOW = {"porta", "atravessou", "voltando", "voltou", "kit", "cura", "elevador", "sala_lida",
        "andar_explorado", "reserva", "travado", "inalcancavel"}


def run(seed, limit, floors, show_log):
    g = main.Game(seed)
    if not g.cv.ready:
        sys.exit("Modelo da visão computacional não treinado (tools/cv_train.py).")
    g.cv_sync = True
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
    stats = {"kits": 0, "curas": 0, "golpes": 0, "mortes": 0}

    def log(event):
        e = event.get("evento")
        if e == "kit" and event.get("resultado") == "pego":
            stats["kits"] += 1
        elif e == "cura":
            stats["curas"] += 1
        if show_log and e in SHOW:
            print(f"    {t:7.1f}s andar {g.floor} {event}")

    g.bot.log = log
    dt, t, hp, dead = 1 / 30, 0.0, g.player.hp, False
    rooms_total, visited = len(g.dungeon.rooms), set()
    start_floor = g.floor
    while t < limit:
        g.frame(dt, main._NO_KEYS)
        t += dt
        p = g.player
        if p.hp < hp:
            stats["golpes"] += 1
        hp = p.hp
        if p.dead and not dead:
            stats["mortes"] += 1
        dead = p.dead
        room = g.dungeon.room_at(p.tile)
        if room is not None:
            visited.add(id(room))
        if g.phase == "exit" and g.floor - start_floor + 1 >= floors:
            break
        if g.bot.state == "andar_explorado":
            break
        if g.floor != start_floor and g.phase == "arrive":
            rooms_total, visited = len(g.dungeon.rooms), set()
    reached = g.floor + (1 if g.phase in ("exit", "video", "fade") else 0)
    return reached, t, len(visited), rooms_total, stats, g.bot.state


def main_cli():
    args = sys.argv[1:]
    limit, floors, show_log, seeds = 600.0, 1, False, []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--tempo":
            limit, i = float(args[i + 1]), i + 2
        elif a == "--andares":
            floors, i = int(args[i + 1]), i + 2
        elif a == "--log":
            show_log, i = True, i + 1
        else:
            seeds.append(a)
            i += 1
    seeds = seeds or ["0", "1", "2", "3", "4", "5", "42", "hospital"]
    print(f"{'seed':>10} {'andar':>5} {'tempo':>7} {'salas':>7} {'kits':>4} {'curas':>5} "
          f"{'golpes':>6} {'mortes':>6}  estado")
    ok = 0
    for seed in seeds:
        t0 = time.perf_counter()
        reached, t, vis, total, st, state = run(seed, limit, floors, show_log)
        ok += reached > floors
        print(f"{seed:>10} {reached:>5} {t:>6.0f}s {vis:>3}/{total:<3} {st['kits']:>4} {st['curas']:>5} "
              f"{st['golpes']:>6} {st['mortes']:>6}  {state}  ({time.perf_counter() - t0:.0f}s de relógio)")
    print(f"\nPegaram o elevador: {ok}/{len(seeds)}")


if __name__ == "__main__":
    main_cli()
