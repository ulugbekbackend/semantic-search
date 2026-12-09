import importlib.util
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import TestCase

SCRIPT = Path(settings.BASE_DIR) / "scripts" / "eval_queries.py"


def load_script():
    """scripts/eval_queries.py ni modul sifatida yuklaydi (u paket emas)."""
    spec = importlib.util.spec_from_file_location("eval_queries", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvalScriptTest(TestCase):
    def test_without_ready_documents_prints_message_instead_of_crashing(self):
        script = load_script()
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["eval_queries.py"]), redirect_stdout(output):
            code = script.main()
        self.assertEqual(code, 1)
        self.assertIn("tayyor hujjat yo'q", output.getvalue())
