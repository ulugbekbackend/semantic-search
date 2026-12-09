"""multilingual-e5-small (ONNX) yordamida matnni vektorga aylantirish. PyTorch ishlatilmaydi."""
import threading

import numpy as np
import onnxruntime
from django.conf import settings
from tokenizers import Tokenizer

from .text_norm import cyr_to_lat, normalize_apostrophes

MAX_TOKENS = 512
BATCH_SIZE = 16
PASSAGE_PREFIX = "passage: "  # e5 shu prefikslar bilan o'qitilgan
QUERY_PREFIX = "query: "


def prepare_text(text):
    """Embedding uchun matn: apostrof bitta shaklda, kirill bo'lsa lotinga o'girilgan."""
    return cyr_to_lat(normalize_apostrophes(text))


def mean_pooling(hidden, mask):
    """Tokenlar vektorlarining o'rtachasi (faqat haqiqiy tokenlar, padding hisobga olinmaydi)."""
    mask = mask[:, :, None].astype(np.float32)
    return (hidden * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)


def l2_normalize(vectors):
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


class E5Embedder:
    def __init__(self, model_dir):
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        self.session = onnxruntime.InferenceSession(
            str(model_dir / "model.onnx"), providers=["CPUExecutionProvider"]
        )
        self.input_names = {item.name for item in self.session.get_inputs()}

    def _embed_batch(self, texts):
        encodings = self.tokenizer.encode_batch(texts)
        ids = np.array([e.ids for e in encodings], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.input_names:  # hamma model ham so'ramaydi
            feed["token_type_ids"] = np.zeros_like(ids)
        hidden = self.session.run(None, feed)[0]
        return l2_normalize(mean_pooling(hidden, mask)).astype(np.float32)

    def _embed(self, texts, prefix):
        prepared = [prefix + prepare_text(text) for text in texts]
        batches = [
            self._embed_batch(prepared[start:start + BATCH_SIZE])
            for start in range(0, len(prepared), BATCH_SIZE)
        ]
        return np.vstack(batches)

    def embed_passages(self, texts):
        """Hujjat parchalari uchun vektorlar: (soni, 384), float32."""
        return self._embed(texts, PASSAGE_PREFIX)

    def embed_query(self, text):
        """Qidiruv so'rovi uchun bitta vektor: (384,), float32."""
        return self._embed([text], QUERY_PREFIX)[0]


_embedder = None
_lock = threading.Lock()


def get_embedder():
    """Model bir marta yuklanadi va keyin qayta ishlatiladi.

    Lock kerak: gunicorn bir nechta thread'da ishlaydi; birinchi qidiruvlar bir vaqtda kelsa,
    lock'siz model (~1 GB xotira) bir necha marta yuklanib ketardi.
    """
    global _embedder
    with _lock:
        if _embedder is None:
            _embedder = E5Embedder(settings.SEARCH_MODEL_DIR)
    return _embedder
