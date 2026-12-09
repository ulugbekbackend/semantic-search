import threading
import time
from unittest import mock, skipUnless

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase

from documents.services import embedder as embedder_module
from documents.services.embedder import get_embedder, l2_normalize, mean_pooling, prepare_text

MODEL_EXISTS = (settings.SEARCH_MODEL_DIR / "model.onnx").exists()


class PrepareTextTest(SimpleTestCase):
    def test_cyrillic_and_apostrophe_are_normalized(self):
        self.assertEqual(prepare_text("Ўзбек oʻqituvchi"), "O'zbek o'qituvchi")


class PoolingTest(SimpleTestCase):
    def test_mean_pooling_ignores_padding(self):
        hidden = np.array([[[1.0, 1.0], [3.0, 3.0], [100.0, 100.0]]], dtype=np.float32)
        mask = np.array([[1, 1, 0]])
        self.assertEqual(mean_pooling(hidden, mask).tolist(), [[2.0, 2.0]])

    def test_l2_normalize_gives_unit_length(self):
        result = l2_normalize(np.array([[3.0, 4.0]], dtype=np.float32))
        self.assertAlmostEqual(float(np.linalg.norm(result)), 1.0, places=5)


class SingletonTest(SimpleTestCase):
    def test_model_is_loaded_once_even_with_parallel_requests(self):
        created = []

        def slow_model(model_dir):
            time.sleep(0.2)  # model yuklanishi sekin: shu vaqtda boshqa thread'lar ham so'raydi
            created.append(model_dir)
            return object()

        with mock.patch.object(embedder_module, "_embedder", None), \
                mock.patch.object(embedder_module, "E5Embedder", side_effect=slow_model):
            results = []
            threads = [threading.Thread(target=lambda: results.append(get_embedder())) for _ in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(len(created), 1)
        self.assertEqual(len({id(item) for item in results}), 1)


@skipUnless(MODEL_EXISTS, "Model fayllari yo'q (python manage.py download_model)")
class E5EmbedderTest(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.embedder = get_embedder()

    def test_passages_shape_dtype_and_norm(self):
        vectors = self.embedder.embed_passages(["birinchi matn", "ikkinchi matn"])
        self.assertEqual(vectors.shape, (2, 384))
        self.assertEqual(vectors.dtype, np.float32)
        self.assertAlmostEqual(float(np.linalg.norm(vectors[0])), 1.0, places=4)

    def test_query_is_one_vector(self):
        self.assertEqual(self.embedder.embed_query("ish haqi").shape, (384,))

    def test_related_text_is_closer_than_unrelated(self):
        query = self.embedder.embed_query("o'rtacha oylik maosh qanday hisoblanadi")
        related, unrelated = self.embedder.embed_passages([
            "O'rtacha oylik ish haqi oxirgi o'n ikki oylik ish haqi asosida hisoblanadi.",  # "maosh" yo'q
            "Futbol o'yini natijasi 2:1 hisobida tugadi.",
        ])
        self.assertGreater(float(related @ query), float(unrelated @ query))

    def test_cyrillic_text_matches_latin_query(self):
        query = self.embedder.embed_query("o'rtacha oylik maosh qanday hisoblanadi")
        cyrillic, unrelated = self.embedder.embed_passages([
            "Ўртача ойлик иш ҳақи охирги ўн икки ойлик иш ҳақи асосида ҳисобланади.",
            "Futbol o'yini natijasi 2:1 hisobida tugadi.",
        ])
        self.assertGreater(float(cyrillic @ query), float(unrelated @ query))
