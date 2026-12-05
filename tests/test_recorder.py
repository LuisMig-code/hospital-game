"""Testes da gravação da tela (recorder.py)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame  # noqa: E402

import recorder  # noqa: E402


class RecorderTests(unittest.TestCase):
    def test_video_and_log(self):
        with tempfile.TemporaryDirectory() as folder:
            rec = recorder.ScreenRecorder(folder, fps=10)
            rec.start("teste 1")
            self.assertTrue(rec.active)
            surf = pygame.Surface((64, 48))
            for i in range(20):                       # 2 s a 10 quadros/s
                surf.fill((i * 10, 50, 200 - i * 5))
                rec.capture(surf, 0.1)
            rec.log({"evento": "x", "tile": [1, 2]})
            rec.stop()
            self.assertFalse(rec.active)
            lines = [json.loads(line) for line in rec.log_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(lines[0]["evento"], "gravacao")
            self.assertEqual(lines[-1]["evento"], "x")
            self.assertAlmostEqual(lines[-1]["t"], 2.0)
            self.assertIn("seedteste_1", rec.log_path.name)   # nome sem espaço
            if recorder.cv2 is None:
                self.skipTest("sem OpenCV: só o log")
            self.assertEqual(rec.frames, 20)
            self.assertGreater(rec.video_path.stat().st_size, 0)
            cap = recorder.cv2.VideoCapture(str(rec.video_path))
            ok, frame = cap.read()
            cap.release()
            self.assertTrue(ok)
            self.assertEqual(frame.shape[:2], (48, 64))

    def test_capture_does_nothing_when_stopped(self):
        rec = recorder.ScreenRecorder(tempfile.gettempdir())
        rec.capture(pygame.Surface((8, 8)), 1.0)
        rec.log({"evento": "x"})
        self.assertEqual(rec.frames, 0)

    def test_f9_toggles_recording(self):
        import main
        import settings as S
        with tempfile.TemporaryDirectory() as folder:
            g = main.Game(42)
            g.recorder = recorder.ScreenRecorder(folder)
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F9))
            self.assertTrue(g.recorder.active)
            g.frame(1 / 30, main._NO_KEYS)
            g.draw_hud()
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F9))
            self.assertFalse(g.recorder.active)
            self.assertTrue(g.recorder.log_path.exists())
            self.assertIn(S.REC_DIR.name, g.message)


if __name__ == "__main__":
    unittest.main()
