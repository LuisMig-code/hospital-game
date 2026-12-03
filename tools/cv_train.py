"""Treina o classificador de tiles da visão computacional (cv_detector.py).

1. Lê dataset/cv_tiles.npz (tools/cv_dataset.py, seeds 0..N-1).
2. Treina um SVM linear (hinge ao quadrado + L2, Adam em minilotes) sobre os
   atributos padronizados; positivos pesam mais (são poucos).
3. Hard negatives: roda o modelo em quadros inteiros de outras seeds
   (MINE_SEEDS) e junta ao treino os tiles sem zumbi que ele marcou.
   Treina de novo.
4. Escolhe o limiar que maximiza o F1 em quadros inteiros das VAL_SEEDS.
5. Mede em quadros inteiros das TEST_SEEDS (nunca vistas): precisão,
   revocação e F1 por tile, e o tempo da detecção por quadro.
6. Grava models/zumbi_tiles.npz com os pesos (padronização embutida), o
   limiar e as métricas.

Nada de seed se repete entre treino, validação e teste.

Uso: python tools/cv_train.py
"""
import json
import random
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

import cv_dataset as data  # noqa: E402
import cv_detector as cv  # noqa: E402
import settings as S  # noqa: E402

MINE_SEEDS = range(1000, 1030)
VAL_SEEDS = range(2000, 2012)
TEST_SEEDS = range(3000, 3020)
L2 = 1e-4
EPOCHS = 12
BATCH = 512
LR = 2e-3
POS_WEIGHT = 3.0


class Linear:
    def __init__(self, mean, std):
        self.mean, self.std = mean, std
        self.w = np.zeros(cv.N_FEATURES, np.float32)
        self.b = np.float32(0)

    def scores(self, X):
        return ((X.astype(np.float32) - self.mean) / self.std) @ self.w + self.b

    def folded(self):
        """Pesos para os atributos crus: (x - m) / s @ w + b = x @ w' + b'."""
        w = (self.w / self.std).astype(np.float32)
        return w, float(self.b - self.mean @ w)


def fit(model, X, y, epochs=EPOCHS, seed=0):
    """Hinge ao quadrado com peso nos positivos, Adam em minilotes."""
    rng = np.random.default_rng(seed)
    t = np.where(y > 0, 1.0, -1.0).astype(np.float32)
    cw = np.where(y > 0, POS_WEIGHT, 1.0).astype(np.float32)
    params = [model.w, np.array([model.b], np.float32)]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    step = 0
    for ep in range(epochs):
        order = rng.permutation(len(y))
        lr = LR * (0.5 ** (ep / 4))
        for i in range(0, len(order), BATCH):
            idx = order[i:i + BATCH]
            xb = (X[idx].astype(np.float32) - model.mean) / model.std
            margin = 1 - t[idx] * (xb @ params[0] + params[1][0])
            active = np.maximum(margin, 0) * cw[idx]
            g = -2 * active * t[idx] / len(idx)
            grads = [xb.T @ g + 2 * L2 * params[0], np.array([g.sum()], np.float32)]
            step += 1
            for k, (p, gr) in enumerate(zip(params, grads)):
                m[k] = 0.9 * m[k] + 0.1 * gr
                v[k] = 0.999 * v[k] + 0.001 * gr * gr
                p -= lr * (m[k] / (1 - 0.9 ** step)) / (np.sqrt(v[k] / (1 - 0.999 ** step)) + 1e-8)
    model.w, model.b = params[0], np.float32(params[1][0])
    return model


def full_frames(model, seeds, game, keep_top=0):
    """Notas de todos os tiles (menos os ignorados) em quadros inteiros.
    Devolve (notas, rótulos, ms por quadro, mineração); com keep_top, a
    mineração traz (notas, rótulos, atributos) dos keep_top negativos de nota
    mais alta de cada quadro e de todos os positivos."""
    S_, Y, ms, mined = [], [], [], ([], [], [])
    for _, rgb, cam, pos, ignore in data.scenes(seeds, game):
        t0 = time.perf_counter()
        tiles, X = cv.features(rgb, cam)
        s = model.scores(X)
        ms.append((time.perf_counter() - t0) * 1000)
        keep = np.array([i for i, t in enumerate(tiles) if t not in ignore])
        lab = np.array([tiles[i] in pos for i in keep], np.int8)
        S_.append(s[keep])
        Y.append(lab)
        if keep_top:
            neg = np.where(lab == 0)[0]
            rows = np.concatenate([np.where(lab == 1)[0], neg[np.argsort(-s[keep][neg])[:keep_top]]])
            mined[0].append(s[keep][rows]), mined[1].append(lab[rows]), mined[2].append(X[keep][rows])
    mined = tuple(np.concatenate(m) for m in mined) if keep_top else None
    return np.concatenate(S_), np.concatenate(Y), float(np.mean(ms)), mined


def metrics(s, y, thr):
    pred = s > thr
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    p = tp / max(tp + fp, 1)
    r = tp / max(tp + fn, 1)
    return {"precisao": round(p, 4), "revocacao": round(r, 4), "f1": round(2 * p * r / max(p + r, 1e-9), 4),
            "tp": tp, "fp": fp, "fn": fn}


def best_threshold(s, y):
    cands = np.quantile(s[y == 1], np.linspace(0.0, 0.5, 101))
    return float(max(cands, key=lambda t: metrics(s, y, t)["f1"]))


def main():
    random.seed(0)
    d = np.load(data.OUT)
    X, y = d["X"], d["y"].astype(np.int8)
    print(f"Dataset: {len(y)} tiles, {int(y.sum())} com zumbi, {len(set(d['seed'].tolist()))} seeds")
    sub = X[np.random.default_rng(0).choice(len(y), min(len(y), 30000), replace=False)].astype(np.float32)
    mean, std = sub.mean(0), sub.std(0) + 1e-3
    game = data._new_game()

    t0 = time.time()
    model = fit(Linear(mean, std), X, y)
    print(f"Treino 1: {time.time() - t0:.0f} s")

    s, yy, _, (sm, ym, Xm) = full_frames(model, MINE_SEEDS, game, keep_top=12)
    thr = best_threshold(s, yy)
    print("Mineração (antes):", metrics(s, yy, thr))
    hard = (ym == 0) & (sm > thr - 1.0)
    miss = (ym == 1) & (sm <= thr)
    X2 = np.concatenate([X, Xm[hard].astype(np.float16), Xm[miss].astype(np.float16)])
    y2 = np.concatenate([y, np.zeros(int(hard.sum()), np.int8), np.ones(int(miss.sum()), np.int8)])
    print(f"Hard negatives: +{int(hard.sum())} negativos, +{int(miss.sum())} positivos perdidos")
    model = fit(model, X2, y2, epochs=EPOCHS // 2, seed=1)

    s, yy, _, _ = full_frames(model, VAL_SEEDS, game)
    thr = best_threshold(s, yy)
    val = metrics(s, yy, thr)
    print(f"Validação (limiar {thr:.3f}):", val)

    s, yy, ms, _ = full_frames(model, TEST_SEEDS, game)
    test = metrics(s, yy, thr)
    print(f"Teste (seeds nunca vistas): {test}  ·  {ms:.1f} ms por quadro (atributos + nota)")

    w, b = model.folded()
    info = {"data": date.today().isoformat(), "tiles_treino": int(len(y2)), "positivos_treino": int(y2.sum()),
            "validacao": val, "teste": test, "ms_por_quadro": round(ms, 1),
            "seeds": {"treino": f"0..{int(d['seed'].max())}", "mineracao": [MINE_SEEDS.start, MINE_SEEDS.stop - 1],
                      "validacao": [VAL_SEEDS.start, VAL_SEEDS.stop - 1], "teste": [TEST_SEEDS.start, TEST_SEEDS.stop - 1]}}
    S.CV_MODEL.parent.mkdir(exist_ok=True)
    np.savez(S.CV_MODEL, weights=w, bias=np.float32(b), threshold=np.float32(thr), info=json.dumps(info))
    print(f"Modelo salvo em {S.CV_MODEL}")


if __name__ == "__main__":
    main()
