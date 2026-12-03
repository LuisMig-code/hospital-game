"""Testes da visão computacional: geometria das janelas, atributos, o
detector com o modelo treinado e a tecla C."""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

import cv_detector as cv  # noqa: E402
import settings as S  # noqa: E402

T = S.TILE
HAS_MODEL = S.CV_MODEL.exists() and cv.cv2 is not None


class GeometryTests(unittest.TestCase):
    def test_tiles_in_view(self):
        self.assertEqual(cv.tiles_in_view((0, 0), (64, 64)), (0, 0, 1, 1))
        self.assertEqual(cv.tiles_in_view((10, 40), (64, 32)), (0, 1, 2, 2))    # pedaços contam
        self.assertEqual(cv.tiles_in_view((-20, -5), (64, 32)), (-1, -1, 1, 0))  # mapa menor que a tela

    def test_window_rect(self):
        x, y, w, h = cv.window_rect((3, 5), (32, 64))
        self.assertEqual((w, h), (cv.WIN_W, cv.WIN_H))
        self.assertEqual((x, y), (3 * T - cv.PAD_X - 32, 5 * T - cv.PAD_UP - 64))
        # o tile fica embaixo, no meio da janela
        self.assertEqual(x + cv.PAD_X, 3 * T - 32)
        self.assertEqual(y + h, 6 * T - 64)


@unittest.skipIf(cv.cv2 is None, "sem OpenCV")
class FeatureTests(unittest.TestCase):
    def test_shape_and_tile_order(self):
        rgb = np.random.default_rng(0).integers(0, 255, (100, 130, 3), dtype=np.uint8)
        tiles, X = cv.features(rgb, (40, 70))
        tx0, ty0, tx1, ty1 = cv.tiles_in_view((40, 70), (130, 100))
        self.assertEqual(X.shape, ((tx1 - tx0 + 1) * (ty1 - ty0 + 1), cv.N_FEATURES))
        self.assertEqual(tiles[0], (tx0, ty0))
        self.assertEqual(tiles[-1], (tx1, ty1))
        self.assertTrue(np.isfinite(X).all())

    def test_features_follow_the_world_not_the_camera(self):
        """O mesmo pedaço do mundo dá os mesmos atributos com a câmera em
        outro lugar (as janelas são presas à grade do mundo)."""
        rng = np.random.default_rng(1)
        world = rng.integers(0, 255, (400, 400, 3), dtype=np.uint8)
        a_tiles, a = cv.features(world[40:340, 50:350], (50, 40))
        b_tiles, b = cv.features(world[13:383, 21:381], (21, 13))
        tile = (5, 6)                       # longe das bordas nas duas imagens
        np.testing.assert_allclose(a[a_tiles.index(tile)], b[b_tiles.index(tile)], atol=1e-5)

    def test_missing_model_disables_detector(self):
        d = cv.TileDetector(Path(__file__).parent / "nao_existe.npz")
        self.assertFalse(d.ready)
        self.assertEqual(d.detect(np.zeros((64, 64, 3), np.uint8), (0, 0)), set())


@unittest.skipUnless(HAS_MODEL, "modelo não treinado (tools/cv_train.py)")
class DetectorTests(unittest.TestCase):
    """Com o modelo do repositório, em quadros de seeds que não foram usadas
    no treino: acha os zumbis e marca pouca coisa errada."""

    @classmethod
    def setUpClass(cls):
        import cv_dataset as data
        cls.det = cv.TileDetector()
        cls.frames = list(data.scenes(range(5000, 5004)))

    def test_finds_zombies(self):
        tp = fn = fp = 0
        for _, rgb, cam, pos, ignore in self.frames:
            tiles, _ = cv.features(rgb, cam)
            pos = pos & set(tiles)                            # sem névoa há zumbis fora da tela
            found = self.det.detect(rgb, cam) - ignore
            tp += len(found & pos)
            fn += len(pos - found)
            fp += len(found - pos)
        self.assertGreater(tp + fn, 10)                       # os quadros têm zumbis
        self.assertGreaterEqual(tp / (tp + fn), 0.8)          # revocação
        self.assertGreaterEqual(tp / max(tp + fp, 1), 0.8)    # precisão

    def test_empty_floor_has_no_marks(self):
        """Quadro sem nenhum zumbi (só mapa, personagem e névoa): nada marcado."""
        import main
        g = main.Game(5100)
        g.horde.zombies = []
        g.phase, g.player_visible = "play", True
        g.update_vision(force=True)
        for fog in (True, False):
            g.show_fog = fog
            view, cam = g.render_view()
            found = self.det.detect(cv.surface_rgb(view), cam)
            self.assertLessEqual(len(found), 1, (fog, found))


class GameKeyTests(unittest.TestCase):
    def test_key_c_toggles_and_marks_are_drawn(self):
        import main
        g = main.Game(42)
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c))
        if not g.cv.ready:
            self.assertFalse(g.show_cv)                   # sem modelo: só avisa
            self.assertIn("não treinado", g.message)
            return
        self.assertTrue(g.show_cv)
        g.cv_found = {g.player.tile}
        g.cv_timer = 1.0                                  # sem nova análise neste quadro
        g.frame(S.CV_FADE, main._NO_KEYS)                 # marca chega ao máximo
        self.assertAlmostEqual(g.cv_marks[g.player.tile], 1.0)
        g.cv_found = set()
        g.frame(S.CV_FADE / 2, main._NO_KEYS)
        self.assertAlmostEqual(g.cv_marks[g.player.tile], 0.5)   # some aos poucos
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c))
        self.assertFalse(g.show_cv)
        g.frame(1 / 60, main._NO_KEYS)
        self.assertEqual(g.cv_marks, {})

    def test_analysis_runs_in_background_and_updates(self):
        import main
        g = main.Game(42)
        if not g.cv.ready:
            self.skipTest("modelo não treinado")
        g.show_cv = True
        g.frame(1 / 60, main._NO_KEYS)                    # dispara a análise
        self.assertIsNotNone(g.cv_job)
        g.cv_job.result(timeout=10)
        g.frame(1 / 60, main._NO_KEYS)                    # recolhe o resultado
        self.assertIsNone(g.cv_job)
        self.assertGreater(g.cv_ms, 0)


if __name__ == "__main__":
    unittest.main()
