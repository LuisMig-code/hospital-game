"""Gravação da tela: vídeo MP4 da janela do jogo e um log .jsonl.

`ScreenRecorder.start(seed)` cria em REC_DIR (gravacoes/) um par de arquivos
com o mesmo nome, `AAAA-MM-DD_HH-MM-SS_seed<N>.mp4` e `.jsonl`:

- o vídeo recebe um quadro a cada 1/REC_FPS s de jogo (`capture`). A cópia
  dos pixels é rápida; converter e gravar fica numa thread, para não
  travar o jogo. Grava com o OpenCV (`cv2.VideoWriter`, codec mp4v); sem
  OpenCV o vídeo fica desligado e só o log é gravado;
- o log recebe um objeto JSON por linha (`log`): os eventos do bot e do
  jogo, com o tempo da gravação em `t` e o número do quadro em `quadro`.
"""
import json
import queue
import threading
from datetime import datetime
from pathlib import Path

import numpy as np
import pygame

import settings as S

try:
    import cv2
except ImportError:
    cv2 = None


class ScreenRecorder:
    def __init__(self, folder=None, fps=None):
        self.folder = Path(folder or S.REC_DIR)
        self.fps = fps or S.REC_FPS
        self.active = False
        self.video_path = self.log_path = None
        self._writer = self._log = self._thread = None
        self._queue = None
        self._acc = 0.0
        self.frames = 0
        self.t = 0.0

    # -------------------------------------------------------------- liga/desliga
    def start(self, seed):
        """Começa uma gravação nova (fecha a anterior)."""
        self.stop()
        self.folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(seed))
        base = self.folder / f"{datetime.now():%Y-%m-%d_%H-%M-%S}_seed{safe}"
        self.video_path, self.log_path = base.with_suffix(".mp4"), base.with_suffix(".jsonl")
        self._log = open(self.log_path, "w", encoding="utf-8")
        self.frames, self.t, self._acc = 0, 0.0, 1.0   # o primeiro quadro já entra
        self._writer = None
        if cv2 is None:
            print("Sem OpenCV: gravando só o log, sem vídeo.")
        else:
            self._queue = queue.Queue(maxsize=S.REC_QUEUE)
            self._thread = threading.Thread(target=self._work, daemon=True)
            self._thread.start()
        self.active = True
        self.log({"evento": "gravacao", "seed": str(seed), "video": self.video_path.name if cv2 else None})
        return True

    def stop(self):
        """Termina: grava o que falta na fila e fecha os arquivos."""
        if not self.active:
            return
        self.active = False
        if self._queue is not None:
            self._queue.put(None)
            self._thread.join()
            self._queue = self._thread = None
        if self._log is not None:
            self._log.close()
            self._log = None

    # -------------------------------------------------------------- gravação
    def capture(self, surface, dt):
        """Chamado a cada quadro desenhado: guarda um quadro a cada 1/fps s."""
        if not self.active:
            return
        self.t += dt
        self._acc += dt
        if self._queue is None or self._acc < 1 / self.fps:
            return
        self._acc = min(self._acc - 1 / self.fps, 1 / self.fps)   # atrasado: não acumula quadros
        size = surface.get_size()
        try:
            self._queue.put_nowait((pygame.image.tobytes(surface, "RGB"), size))
            self.frames += 1
        except queue.Full:                    # disco lento: perde o quadro, não trava o jogo
            pass

    def log(self, event):
        if self._log is None:
            return
        line = {"t": round(self.t, 3), "quadro": self.frames, **event}
        self._log.write(json.dumps(line, ensure_ascii=False) + "\n")
        self._log.flush()

    def _work(self):
        while True:
            item = self._queue.get()
            if item is None:
                break
            data, (w, h) = item
            if self._writer is None:
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                self._writer = cv2.VideoWriter(str(self.video_path), fourcc, self.fps, (w, h))
            rgb = np.frombuffer(data, np.uint8).reshape(h, w, 3)
            self._writer.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        if self._writer is not None:
            self._writer.release()
            self._writer = None
