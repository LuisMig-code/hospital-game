"""Procura travamentos do bot (bot.py): roda o jogo sem janela em várias
seeds e, a cada 10 s de jogo, compara o tile do personagem com o da amostra
anterior. Tile igual = travado. Um andar por seed.

Dois tipos (`PositionWatch`):
    parado      não saiu do tile em nenhum quadro do intervalo
    em_circulo  andou e estava no mesmo tile na hora da amostra

Na primeira amostra igual, guarda o diagnóstico e continua: se o personagem
volta a andar, o resultado é "parou e seguiu"; com STUCK_SAMPLES amostras
iguais seguidas (30 s), é "TRAVOU" e a seed termina.

Como no jogo de verdade, a 60 quadros/s e com a análise da visão
computacional chegando alguns quadros **depois** da captura (`--atraso`). A
diferença é que aqui o atraso é fixo, então a mesma seed repete a mesma
partida.

Uso:
    python tools/bot_stuck.py --n 10          10 seeds sorteadas
    python tools/bot_stuck.py 945705 42       seeds escolhidas
    python tools/bot_stuck.py --salvas        as de tools/bot_seeds_travadas.json

    --atraso N    quadros entre a captura e o resultado (padrão 3 = 50 ms)
    --tempo S     limite de tempo de jogo por seed (padrão 600)
    --processos P seeds ao mesmo tempo (padrão 5)
    --log         mostra os eventos do bot
    --nao-salvar  não acrescenta as que travaram em bot_seeds_travadas.json

Cada parada grava em gravacoes/travamentos/ (fora do git) um .json com o
estado do bot, o estado real do jogo em volta e os eventos dos últimos 30 s,
e um .png da tela. O estado real (zumbis, portas) é só para o diagnóstico; o
bot nunca o vê.
"""
import argparse
import json
import os
import random
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

import settings as S  # noqa: E402

SAMPLE_TIME = 10.0          # segundos de jogo entre duas amostras da posição
STUCK_SAMPLES = 3           # amostras iguais seguidas para dar a seed como travada
EVENTS_TIME = 30.0          # segundos de eventos guardados no diagnóstico
OUT = S.REC_DIR / "travamentos"
SAVED = ROOT / "tools" / "bot_seeds_travadas.json"


class PositionWatch:
    """Compara a posição a cada `every` segundos."""

    def __init__(self, every=SAMPLE_TIME):
        self.every = every
        self.last = None            # tile da última amostra
        self.next = 0.0
        self.moved = False          # saiu do tile desde a última amostra
        self.count = 0              # amostras iguais seguidas

    def feed(self, t, tile):
        """Um quadro. Devolve None (não é hora de amostra, ou o personagem
        mudou de lugar), "parado" ou "em_circulo"."""
        if self.last is not None and tile != self.last:
            self.moved = True
        if t < self.next:
            return None
        same, moved = tile == self.last, self.moved
        self.last, self.next, self.moved = tile, t + self.every, False
        self.count = self.count + 1 if same else 0
        if not same:
            return None
        return "em_circulo" if moved else "parado"


class DelayedPool:
    """No lugar da thread da visão computacional: analisa na hora, mas o
    resultado só fica pronto `frames` quadros depois (repetível)."""

    class Job:
        def __init__(self, value, frames):
            self.value, self.left = value, frames

        def done(self):             # o jogo pergunta uma vez por quadro
            self.left -= 1
            return self.left <= 0

        def result(self):
            return self.value

    def __init__(self, frames):
        self.frames = frames

    def submit(self, fn, *args):
        return self.Job(fn(*args), self.frames)


def plain(v):
    """Estado do bot em tipos que o JSON aceita."""
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items() if k != "parent"}
    if isinstance(v, (set, frozenset)):
        return sorted((plain(x) for x in v), key=str)
    if isinstance(v, (list, tuple, deque)):
        return [plain(x) for x in v]
    return v if isinstance(v, (int, float, str, bool, type(None))) else str(v)


def snapshot(g, kind, t, seed, delay, events):
    bot, p = g.bot, g.player
    near = [d for d in g.dungeon.doors if max(abs(d.tiles[0][0] - p.tile[0]), abs(d.tiles[0][1] - p.tile[1])) <= 12]
    fields = ("state", "path", "goal", "_go_key", "crossing", "back", "stack", "tried", "door_cool", "stuck",
              "zombies", "ignore", "attacks", "unreachable", "targets", "kits_done", "exit_seen", "exit_bad",
              "exit_target", "rooms_read", "map_doors")
    return {"seed": str(seed), "atraso": delay, "t": round(t, 2), "tipo": kind, "tile": list(p.tile),
            "bot": {f: plain(getattr(bot, f, None)) for f in fields} | {"time": round(bot.time, 2)},
            "real": {"vida": p.hp, "direcao": p.facing, "ocupado": p.busy,
                     "zumbis_perto": [[list(z.tile), z.state] for z in g.horde.zombies
                                      if max(abs(z.tile[0] - p.tile[0]), abs(z.tile[1] - p.tile[1])) <= 8],
                     "portas_perto": [[plain(d.tiles), "aberta" if d.open else "fechada"] for d in near],
                     "portas_fechadas_de_novo": [plain(d.tiles) for d in g.dungeon.doors if d.opened and not d.open],
                     "saida": plain(g.dungeon.elevator_out.wall)},
            "eventos": [e for e in events if e["t"] >= t - EVENTS_TIME]}


def run(seed, delay=3, limit=600.0, show_log=False):
    """Um andar com o bot. Devolve o resultado e as paradas encontradas."""
    import main
    random.seed(str(seed))
    g = main.Game(seed)
    if not g.cv.ready:
        raise SystemExit("Modelo da visão computacional não treinado (tools/cv_train.py).")
    g.light.rng = random.Random(0)                        # a luz muda os pixels: igual em toda rodada
    g.cv_pool = DelayedPool(delay)
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b))
    dt, t, play = 1 / S.FPS, 0.0, 0.0
    events, stops, watch = [], [], PositionWatch()

    def log(e):
        e = {"t": round(t, 2), **e}
        events.append(e)
        if show_log and e["evento"] not in ("analise", "decisao"):
            print("   ", e, flush=True)

    g.bot.log = log
    toggle = g.toggle_door

    def toggle_door():                                    # diagnóstico: o que o Espaço fez com a porta
        result = toggle()
        if result is not None:
            log({"evento": "REAL_porta", "resultado": result, "tile": list(g.player.tile), "estado": g.bot.state})
        return result

    g.toggle_door = toggle_door
    end = "tempo esgotado"
    while t < limit:
        g.frame(dt, main._NO_KEYS)
        t += dt
        if g.player.dead:
            end = "morreu"
            break
        if g.phase == "exit":
            end = "elevador"
            break
        if g.phase != "play":
            continue
        play += dt
        kind = watch.feed(play, g.player.tile)
        if kind is None:
            continue
        snap = snapshot(g, kind, t, seed, delay, events)
        if watch.count == 1:                              # começo de uma parada: guarda o diagnóstico
            OUT.mkdir(parents=True, exist_ok=True)
            base = OUT / f"seed{seed}_{t:.0f}s"
            base.with_suffix(".json").write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
            pygame.image.save(g.screen, str(base.with_suffix(".png")))
            stops.append({"t": round(t, 1), "tile": list(g.player.tile), "tipo": kind, "estado": g.bot.state,
                          "arquivo": base.name})
        if watch.count >= STUCK_SAMPLES:
            end = "TRAVOU"
            break
    return {"seed": str(seed), "atraso": delay, "fim": end, "t": round(t, 1), "tile": list(g.player.tile),
            "estado": g.bot.state, "lidas": g.bot.rooms_read, "salas": len(g.dungeon.rooms),
            "vida": g.player.hp, "paradas": stops}


def save_stuck(results):
    """Acrescenta as seeds com parada em bot_seeds_travadas.json (uma vez cada)."""
    saved = json.loads(SAVED.read_text(encoding="utf-8")) if SAVED.exists() else []
    known = {(s["seed"], s["atraso"]) for s in saved}
    for r in results:
        if r["paradas"] and (r["seed"], r["atraso"]) not in known:
            first = r["paradas"][0]
            saved.append({"seed": r["seed"], "atraso": r["atraso"], "t": first["t"], "tile": first["tile"],
                          "tipo": first["tipo"], "estado": first["estado"], "fim": r["fim"], "causa": None})
    SAVED.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main_cli():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Procura travamentos do bot")
    ap.add_argument("seeds", nargs="*")
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--salvas", action="store_true")
    ap.add_argument("--atraso", type=int, default=3)
    ap.add_argument("--tempo", type=float, default=600.0)
    ap.add_argument("--processos", type=int, default=5)
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--nao-salvar", action="store_true")
    a = ap.parse_args()
    jobs = [(s, a.atraso) for s in a.seeds]
    jobs += [(str(random.randrange(1_000_000)), a.atraso) for _ in range(a.n)]
    if a.salvas:
        jobs += [(s["seed"], s["atraso"]) for s in json.loads(SAVED.read_text(encoding="utf-8"))]
    if not jobs:
        ap.error("diga as seeds, --n N ou --salvas")
    print("Seeds:", " ".join(s for s, _ in jobs), flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=max(1, min(a.processos, len(jobs)))) as pool:
        futures = [pool.submit(run, s, d, a.tempo, a.log) for s, d in jobs]
        for f in futures:
            r = f.result()
            results.append(r)
            stops = "; ".join(f"{p['tipo']} em {tuple(p['tile'])} aos {p['t']:.0f}s ({p['estado']})"
                              for p in r["paradas"]) or "-"
            print(f"RESULTADO {r['seed']:>9} atraso {r['atraso']} {r['fim']:<14} {r['t']:>6.1f}s "
                  f"nós lidos {r['lidas']:>2} vida {r['vida']:>2} | {stops}", flush=True)
    if not a.nao_salvar:
        save_stuck(results)
    stuck = sum(r["fim"] == "TRAVOU" for r in results)
    paused = sum(bool(r["paradas"]) and r["fim"] != "TRAVOU" for r in results)
    print(f"\nElevador: {sum(r['fim'] == 'elevador' for r in results)}/{len(results)} · "
          f"travaram: {stuck} · pararam e seguiram: {paused}")


if __name__ == "__main__":
    main_cli()
