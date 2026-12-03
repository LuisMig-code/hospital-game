"""Visão computacional: acha zumbis, portas, elevadores e kits médicos
olhando só os pixels do quadro desenhado.

Cada tile visível vira uma "janela" da imagem (o tile dos pés e o que está
acima dele, onde fica o corpo do zumbi). Da janela saem atributos HOG
(histogramas da direção das bordas) e de cor, e um classificador linear
por classe (CLASSES) diz se ali há um zumbi, uma porta, um elevador ou um
kit médico. O treino (tools/cv_dataset.py e
tools/cv_train.py) usa quadros gerados pelo próprio jogo, rotulados pelas
posições dos objetos; aqui, na detecção, só a imagem entra — nada do estado
do jogo.

O OpenCV faz as operações por pixel (gradientes, cinza, HSV); o HOG e o
classificador linear são montados em numpy, porque o OpenCV 5 tirou o
`HOGDescriptor` e o `cv2.ml` do pacote principal. Sem OpenCV, o detector
fica desligado.

Geometria da janela (em pixels do mundo, zoom 1x):

        8 px | tile | 8 px
       +-----+------+-----+  48 px acima do tile (cabeça e tronco)
       |                  |
       |     +------+     |
       |     | tile |     |  o tile dos pés
       +-----+------+-----+
             48 x 80 px

As janelas começam sempre numa borda de célula de 8 px da grade do mundo,
então os HOG de todas saem de uma única passada na imagem inteira.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

try:
    import cv2
except ImportError:          # sem OpenCV: o detector fica desligado (o jogo avisa na tecla C)
    cv2 = None

import settings as S

T = S.TILE
PAD_X = 8                    # margem de cada lado do tile
PAD_UP = 48                  # quanto a janela sobe acima do tile (zumbi tem 54 px de altura)
WIN_W, WIN_H = T + 2 * PAD_X, T + PAD_UP      # 48 x 80
CELL = 8                     # célula do HOG (px)
BINS = 9                     # direções do HOG (0-180°)
WIN_CX, WIN_CY = WIN_W // CELL, WIN_H // CELL     # 6 x 10 células por janela
TILE_CELLS = T // CELL                            # 4: passo entre janelas vizinhas, em células
HUE_BINS = 8                 # cores (matiz) + 1 caixa para cinza/escuro
COLOR_SPLIT = 5              # células de cima (cabeça/tronco) x de baixo (pernas)
N_HOG = (WIN_CY - 1) * (WIN_CX - 1) * 4 * BINS     # 1620
N_COLOR = 2 * (HUE_BINS + 1)                       # 18
N_FEATURES = N_HOG + N_COLOR
CLASSES = ("zumbi", "porta", "elevador", "kit")    # o que o detector procura (uma nota por classe)


# ------------------------------------------------------------------ geometria
def tiles_in_view(cam, view_size):
    """Faixa de tiles (tx0, ty0, tx1, ty1), inclusiva, cujo tile aparece
    (mesmo que só em parte) numa imagem de `view_size` com a câmera em `cam`."""
    cx, cy = cam
    vw, vh = view_size
    return cx // T, cy // T, (cx + vw - 1) // T, (cy + vh - 1) // T


def window_rect(tile, cam):
    """Retângulo (x, y, w, h) da janela do tile, em pixels da imagem."""
    tx, ty = tile
    return tx * T - PAD_X - cam[0], ty * T - PAD_UP - cam[1], WIN_W, WIN_H


def _aligned_canvas(rgb, cam, tiles):
    """Copia a imagem para uma tela alinhada à grade do mundo: o canto de
    cada janela cai numa borda de célula. O que fica fora da imagem é preto."""
    tx0, ty0, tx1, ty1 = tiles
    x0, y0 = tx0 * T - PAD_X, ty0 * T - PAD_UP              # mundo -> (0, 0) da tela alinhada
    w, h = (tx1 - tx0) * T + WIN_W, (ty1 - ty0) * T + WIN_H
    canvas = np.zeros((h, w, 3), np.uint8)
    ox, oy = cam[0] - x0, cam[1] - y0                       # onde a imagem começa na tela
    ih, iw = rgb.shape[:2]
    canvas[oy:oy + ih, ox:ox + iw] = rgb[:h - oy, :w - ox]
    return canvas


# ------------------------------------------------------------------ atributos
@lru_cache(maxsize=8)
def _cell_index(h, w):
    """Número da célula de 8x8 de cada pixel (h, w), para somar com bincount."""
    cw = w // CELL
    return ((np.arange(h) // CELL)[:, None] * cw + (np.arange(w) // CELL)[None, :]).astype(np.int32)


_FOLD = np.arange(2 * BINS + 1, dtype=np.int32) % BINS    # direção com sinal (0..360°) -> sem sinal


def _cell_hog(gray):
    """Histograma de gradientes (BINS direções de 0 a 180°, peso =
    intensidade) de cada célula de 8x8: devolve (linhas, colunas, BINS)."""
    h, w = gray.shape
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=1)        # [-1, 0, 1]
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=1)
    mag, ang = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    b = _FOLD[(ang * np.float32(2 * BINS / 360)).astype(np.int32)]
    size = (h // CELL) * (w // CELL) * BINS
    hist = np.bincount((_cell_index(h, w) * BINS + b).ravel(), mag.ravel(), size)
    return hist.reshape(h // CELL, w // CELL, BINS).astype(np.float32)


def _blocks(cells):
    """Blocos de 2x2 células (passo de 1 célula) normalizados (L2-Hys)."""
    b = np.concatenate([cells[:-1, :-1], cells[:-1, 1:], cells[1:, :-1], cells[1:, 1:]], axis=2)
    b = b / np.sqrt((b * b).sum(axis=2, keepdims=True) + 1e-3)
    b = np.minimum(b, 0.2)
    return b / np.sqrt((b * b).sum(axis=2, keepdims=True) + 1e-3)


def _cell_colors(canvas):
    """Por célula, quantos pixels caem em cada matiz (HUE_BINS) e quantos são
    cinzas/escuros (última caixa), em fração da célula."""
    hsv = cv2.cvtColor(canvas, cv2.COLOR_RGB2HSV_FULL)     # matiz 0..255
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    colorful = (sat > 64) & (val > 40)
    bins = np.where(colorful, hue.astype(np.int32) * HUE_BINS // 256, HUE_BINS)
    h, w = bins.shape
    n = HUE_BINS + 1
    hist = np.bincount((_cell_index(h, w) * n + bins).ravel(), minlength=(h // CELL) * (w // CELL) * n)
    return hist.reshape(h // CELL, w // CELL, n).astype(np.float32) / (CELL * CELL)


def _windows(arr, rows, cols):
    """Janelas de `rows` x `cols` (em células/blocos) a cada TILE_CELLS:
    (tiles_y, tiles_x, rows, cols, ...)."""
    win = np.lib.stride_tricks.sliding_window_view(arr, (rows, cols), axis=(0, 1))
    win = win[::TILE_CELLS, ::TILE_CELLS]
    return np.moveaxis(win, (-2, -1), (2, 3))


def features(rgb, cam):
    """Atributos de todos os tiles que aparecem na imagem `rgb` (altura,
    largura, 3; pixels do mundo em zoom 1x, câmera em `cam`). Devolve
    (tiles, X): a lista de tiles (tx, ty) e a matriz (len(tiles), N_FEATURES)."""
    cam = (int(cam[0]), int(cam[1]))
    tiles = tiles_in_view(cam, (rgb.shape[1], rgb.shape[0]))
    tx0, ty0, tx1, ty1 = tiles
    canvas = _aligned_canvas(rgb, cam, tiles)
    gray = cv2.cvtColor(canvas, cv2.COLOR_RGB2GRAY).astype(np.float32)
    blocks = _blocks(_cell_hog(gray))
    hog = _windows(blocks, WIN_CY - 1, WIN_CX - 1)
    ny, nx = hog.shape[:2]
    hog = hog.reshape(ny * nx, -1)
    colors = _cell_colors(canvas)
    win = _windows(colors, WIN_CY, WIN_CX)            # (ny, nx, 10, 6, n)
    upper = win[:, :, :COLOR_SPLIT].mean(axis=(2, 3))
    lower = win[:, :, COLOR_SPLIT:].mean(axis=(2, 3))
    color = np.concatenate([upper, lower], axis=2).reshape(ny * nx, -1)
    X = np.concatenate([hog, color], axis=1).astype(np.float32)
    grid = [(tx, ty) for ty in range(ty0, ty0 + ny) for tx in range(tx0, tx0 + nx)]
    return grid, X


def surface_rgb(surface):
    """Pixels de uma pygame.Surface como numpy (altura, largura, 3)."""
    import pygame
    return pygame.surfarray.array3d(surface).transpose(1, 0, 2)


# ------------------------------------------------------------------ detector
class TileDetector:
    """Um classificador linear por classe (CLASSES) sobre os atributos de
    cada tile.

    O modelo (.npz) guarda os pesos (classes x N_FEATURES) já com a
    padronização dos atributos embutida, o viés e o limiar de cada classe
    (escolhidos no treino) e os nomes das classes. Modelo de outra versão
    dos atributos ou das classes é recusado."""

    def __init__(self, path=S.CV_MODEL):
        self.path = Path(path)
        self.ready = False
        self.info = {}
        if cv2 is None:
            return
        try:
            data = np.load(self.path)
            w = data["weights"].astype(np.float32)
            classes = tuple(str(c) for c in data["classes"])
        except (OSError, ValueError, KeyError):
            print(f"Modelo de visão em {self.path} ausente ou antigo; rode tools/cv_train.py.")
            return
        if w.shape != (len(CLASSES), N_FEATURES) or classes != CLASSES:
            print(f"Modelo de visão em {self.path} é de outra versão dos atributos; treine de novo.")
            return
        self.w = w.T.copy()                                      # (N_FEATURES, classes)
        self.b = data["bias"].astype(np.float32)
        self.thresholds = data["thresholds"].astype(np.float32)
        self.info = json.loads(str(data["info"])) if "info" in data else {}
        self.ready = True

    def scores(self, rgb, cam):
        """Notas de cada tile visível: (tiles, matriz tiles x classes).
        Maior = mais parecido com a classe."""
        tiles, X = features(rgb, cam)
        return tiles, X @ self.w + self.b

    def detect(self, rgb, cam):
        """{classe: tiles (tx, ty) onde a imagem mostra aquela classe}."""
        if not self.ready:
            return {c: set() for c in CLASSES}
        tiles, s = self.scores(rgb, cam)
        hit = s > self.thresholds
        return {c: {tiles[i] for i in np.flatnonzero(hit[:, k])} for k, c in enumerate(CLASSES)}
