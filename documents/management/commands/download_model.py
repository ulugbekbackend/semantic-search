"""ONNX embedding modelini SEARCH_MODEL_DIR ga yuklaydi (Docker build paytida ishlaydi)."""
import shutil

from django.conf import settings
from django.core.management.base import BaseCommand
from huggingface_hub import hf_hub_download

# (repo ichidagi yo'l, lokal saqlanadigan fayl nomi)
MODEL_FILES = [
    ("onnx/model.onnx", "model.onnx"),
    ("tokenizer.json", "tokenizer.json"),
]


class Command(BaseCommand):
    help = "e5 ONNX modeli va tokenizer'ni Hugging Face'dan yuklaydi."

    def handle(self, *args, **options):
        target = settings.SEARCH_MODEL_DIR
        target.mkdir(parents=True, exist_ok=True)
        for remote_name, local_name in MODEL_FILES:
            cached = hf_hub_download(settings.SEARCH_MODEL_REPO, remote_name)
            shutil.copyfile(cached, target / local_name)
            self.stdout.write(f"Saved {local_name}")
