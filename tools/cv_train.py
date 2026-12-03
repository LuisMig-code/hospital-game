"""Treina os classificadores de tiles da visão computacional (cv_detector.py):
um SVM linear por classe (zumbi, porta, elevador, kit).

1. Lê dataset/cv_tiles.npz (tools/cv_dataset.py, seeds 0..N-1).
2. Treina os SVMs (hinge ao quadrado + L2, Adam em minilotes) sobre os
   atributos padronizados; positivos pesam mais (são poucos); rótulo -1
   (ignorado) não entra na conta daquela classe.
3. Hard negatives: roda o modelo em quadros inteiros de outras seeds
   (MINE_SEEDS) e junta ao treino os tiles que ele errou ou quase errou.
   Treina de novo.
4. Escolhe o limiar de cada classe pelo F1 em quadros inteiros das VAL_SEEDS.
5. Mede em quadros inteiros das TEST_SEEDS (nunca vistas): precisão,
   revocação e F1 por tile e por classe (portas, elevadores e kits também
   separados entre à vista e escurecidos pela névoa), e o tempo por quadro.
6. Grava models/zumbi_tiles.npz com os pesos (padronização embutida), os
   limiares e as métricas.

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
K = len(cv.CLASSES)
POS_WEIGHT = np.array([3.0, 3.0, 3.0, 6.0], np.float32)   # zumbi, porta, elevador, kit (o kit é pequeno e raro)


class Linear:
    """Um SVM linear por classe (colunas de w), sobre os atributos padronizados."""

    def __init__(self, mean, std):
        self.mean, self.std = mean, std
        self.w = np.zeros((cv.N_FEATURES, K), np.float32)
        self.b = np.zeros(K, np.float32)

    def scores(self, X):
        return ((X.astype(np.float32) - self.mean) / self.std) @ self.w + self.b

    def folded(self):
        """Pesos para os atributos crus: (x - m) / s @ w + b = x @ w' + b'."""
        w = (self.w / self.std[:, None]).astype(np.float32)
        return w, (self.b - self.mean @ w).astype(np.float32)


def fit(model, X, y, epochs=EPOCHS, seed=0):
    """Hinge ao quadrado com peso nos positivos, Adam em minilotes; as
    quatro classes de uma vez (rótulo -1 = ignorado naquela classe)."""
    rng = np.random.default_rng(seed)
    t = np.where(y > 0, 1.0, -1.0).astype(np.float32)
    cw = np.where(y > 0, POS_WEIGHT, np.where(y == 0, np.float32(1), np.float32(0))).astype(np.float32)
    params = [model.w, model.b]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    step = 0
    for ep in range(epochs):
        order = rng.permutation(len(y))
        lr = LR * (0.5 ** (ep / 4))
        for i in range(0, len(order), BATCH):
            idx = order[i:i + BATCH]
            xb = (X[idx].astype(np.float32) - model.mean) / model.std
            margin = 1 - t[idx] * (xb @ params[0] + params[1])
            g = -2 * np.maximum(margin, 0) * cw[idx] * t[idx] / len(idx)      # (lote, classes)
            grads = [xb.T @ g + 2 * L2 * params[0], g.sum(axis=0)]
            step += 1
            for k, (p, gr) in enumerate(zip(params, grads)):
                m[k] = 0.9 * m[k] + 0.1 * gr
                v[k] = 0.999 * v[k] + 0.001 * gr * gr
                p -= lr * (m[k] / (1 - 0.9 ** step)) / (np.sqrt(v[k] / (1 - 0.999 ** step)) + 1e-8)
    model.w, model.b = params
    return model


def full_frames(model, seeds, game, keep_top=0):
    """Notas de todos os tiles de quadros inteiros. Devolve (notas, rótulos,
    escurecidos, ms por quadro, mineração): notas e rótulos são (tiles x
    classes), rótulo -1 = ignorado; escurecido = com névoa, fora da visão.
    Com keep_top, a mineração traz (notas, rótulos, atributos) dos tiles
    positivos em alguma classe e dos keep_top negativos de nota mais alta
    de cada classe em cada quadro."""
    S_, Y, D, ms, mined = [], [], [], [], ([], [], [])
    for _, rgb, cam, lab, visible in data.scenes(seeds, game):
        t0 = time.perf_counter()
        tiles, X = cv.features(rgb, cam)
        s = model.scores(X)
        ms.append((time.perf_counter() - t0) * 1000)
        y = data.label_matrix(tiles, lab)
        S_.append(s), Y.append(y)
        D.append(np.array([visible is not None and t not in visible for t in tiles]))
        if keep_top:
            rows = set(np.flatnonzero((y == 1).any(axis=1)).tolist())
            for k in range(K):
                neg = np.flatnonzero(y[:, k] == 0)
                rows |= set(neg[np.argsort(-s[neg, k])[:keep_top]].tolist())
            rows = sorted(rows)
            mined[0].append(s[rows]), mined[1].append(y[rows]), mined[2].append(X[rows].astype(np.float16))
    mined = tuple(np.concatenate(m) for m in mined) if keep_top else None
    return np.concatenate(S_), np.concatenate(Y), np.concatenate(D), float(np.mean(ms)), mined


def metrics(s, y, thr):
    """Precisão/revocação/F1 de uma classe (y: 1, 0 ou -1 = fora da conta)."""
    pred = s > thr
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    p = tp / max(tp + fp, 1)
    r = tp / max(tp + fn, 1)
    return {"precisao": round(p, 4), "revocacao": round(r, 4), "f1": round(2 * p * r / max(p + r, 1e-9), 4),
            "tp": tp, "fp": fp, "fn": fn}


def best_threshold(s, y):
    cands = np.quantile(s[y == 1], np.linspace(0.0, 0.6, 121))
    return float(max(cands, key=lambda t: metrics(s, y, t)["f1"]))


def report(name, s, y, dim, thr):
    out = {}
    for k, c in enumerate(cv.CLASSES):
        m = metrics(s[:, k], y[:, k], thr[k])
        if c != "zumbi":                       # objetos do mapa: à vista x escurecidos pela névoa
            m["a_vista"] = metrics(s[~dim, k], y[~dim, k], thr[k])
            m["escurecido"] = metrics(s[dim, k], y[dim, k], thr[k])
        out[c] = m
        extra = (f"  (à vista P {m['a_vista']['precisao']:.3f} R {m['a_vista']['revocacao']:.3f}; "
                 f"escurecido P {m['escurecido']['precisao']:.3f} R {m['escurecido']['revocacao']:.3f})"
                 if c != "zumbi" else "")
        print(f"  {name} {c:9s} P {m['precisao']:.3f}  R {m['revocacao']:.3f}  F1 {m['f1']:.3f}  "
              f"[{m['tp']} acertos, {m['fp']} falsos, {m['fn']} perdidos]{extra}")
    return out


def main():
    random.seed(0)
    d = np.load(data.OUT)
    X, y = d["X"], d["y"].astype(np.int8)
    npos = dict(zip(cv.CLASSES, (y == 1).sum(axis=0).tolist()))
    print(f"Dataset: {len(y)} tiles, positivos {npos}, {len(set(d['seed'].tolist()))} seeds")
    sub = X[np.random.default_rng(0).choice(len(y), min(len(y), 30000), replace=False)].astype(np.float32)
    mean, std = sub.mean(0), sub.std(0) + 1e-3
    game = data._new_game()

    t0 = time.time()
    model = fit(Linear(mean, std), X, y)
    print(f"Treino 1: {time.time() - t0:.0f} s")

    s, yy, dim, _, (sm, ym, Xm) = full_frames(model, MINE_SEEDS, game, keep_top=8)
    thr = [best_threshold(s[:, k], yy[:, k]) for k in range(K)]
    report("mineração", s, yy, dim, thr)
    take = np.zeros(len(ym), bool)
    for k in range(K):
        take |= ((ym[:, k] == 0) & (sm[:, k] > thr[k] - 1.0)) | ((ym[:, k] == 1) & (sm[:, k] <= thr[k]))
    X2 = np.concatenate([X, Xm[take]])
    y2 = np.concatenate([y, ym[take]])
    print(f"Hard negatives: +{int(take.sum())} tiles de quadros inteiros (erros ou quase-erros)")
    model = fit(model, X2, y2, epochs=EPOCHS // 2, seed=1)

    s, yy, dim, _, _ = full_frames(model, VAL_SEEDS, game)
    thr = [best_threshold(s[:, k], yy[:, k]) for k in range(K)]
    val = report("validação", s, yy, dim, thr)

    s, yy, dim, ms, _ = full_frames(model, TEST_SEEDS, game)
    print("Teste (seeds nunca vistas):")
    test = report("teste", s, yy, dim, thr)
    print(f"  {ms:.1f} ms por quadro (atributos + notas)")

    w, b = model.folded()
    info = {"data": date.today().isoformat(), "classes": list(cv.CLASSES), "tiles_treino": int(len(y2)),
            "positivos_treino": dict(zip(cv.CLASSES, (y2 == 1).sum(axis=0).tolist())),
            "limiares": [round(t, 4) for t in thr], "validacao": val, "teste": test, "ms_por_quadro": round(ms, 1),
            "seeds": {"treino": f"0..{int(d['seed'].max())}", "mineracao": [MINE_SEEDS.start, MINE_SEEDS.stop - 1],
                      "validacao": [VAL_SEEDS.start, VAL_SEEDS.stop - 1], "teste": [TEST_SEEDS.start, TEST_SEEDS.stop - 1]}}
    S.CV_MODEL.parent.mkdir(exist_ok=True)
    np.savez(S.CV_MODEL, weights=w.T, bias=b, thresholds=np.array(thr, np.float32),
             classes=np.array(cv.CLASSES), info=json.dumps(info, ensure_ascii=False))
    print(f"Modelo salvo em {S.CV_MODEL}")


if __name__ == "__main__":
    main()
