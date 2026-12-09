import tempfile
from unittest import mock

import numpy as np
import pytesseract
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings

from documents.management.commands.run_worker import process_next_document, requeue_stuck_documents, work_once
from documents.models import Chunk, Document
from documents.services import indexer
from documents.tests.helpers import make_pdf

PAGE_1 = "Ish haqi xodimning mehnati uchun to'lanadigan pul mukofotidir. Uni hisoblash tartibi shartnomada yoziladi."
PAGE_2 = "Ta'til muddati har yili kamida yigirma bir kalendar kunni tashkil etadi. Bu qoida hamma uchun bir xil."


class FakeEmbedder:
    """Haqiqiy modelsiz test uchun: har matnga nol vektor beradi."""

    def embed_passages(self, texts):
        return np.zeros((len(texts), 384), dtype=np.float32)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class IndexerTest(TestCase):
    def setUp(self):
        patcher = mock.patch("documents.services.indexer.get_embedder", return_value=FakeEmbedder())
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_document(self, content, title="kitob"):
        document = Document(title=title)
        document.file.save(f"{title}.pdf", ContentFile(content), save=True)
        return document

    def make_pdf_document(self, pages):
        return self.make_document(make_pdf(pages).read_bytes())

    def test_document_becomes_ready_with_chunks_on_correct_pages(self):
        document = self.make_pdf_document([PAGE_1, PAGE_2])
        process_next_document()
        document.refresh_from_db()
        self.assertEqual(document.status, Document.READY)
        self.assertEqual(document.progress, 100)
        self.assertEqual(document.page_count, 2)
        self.assertEqual(document.chunk_count, 2)
        pages = list(document.chunks.values_list("page", flat=True))
        self.assertEqual(pages, [1, 2])

    def test_progress_goes_through_embedding_stage(self):
        seen = []
        real_set_progress = indexer.set_progress

        def spy(document, percent):
            seen.append(percent)
            real_set_progress(document, percent)

        with mock.patch.object(indexer, "set_progress", spy):
            self.make_pdf_document([PAGE_1, PAGE_2])
            process_next_document()
        self.assertEqual(seen, sorted(seen))  # foiz hech qachon kamaymaydi
        self.assertIn(indexer.EXTRACT_SHARE, seen)  # matn olish bosqichi tugadi
        self.assertLess(max(seen), 100)  # 100 ni faqat "ready" qo'yadi

    def test_chunk_stores_normalized_text_and_float32_vector(self):
        document = self.make_pdf_document([PAGE_1])
        process_next_document()
        chunk = document.chunks.get()
        self.assertIn("ish haqi", chunk.text_norm)
        self.assertEqual(len(chunk.embedding), 384 * 4)

    def ocr_missing(self):
        return mock.patch(
            "documents.services.pdf_extract.pytesseract.image_to_string",
            side_effect=pytesseract.TesseractNotFoundError(),
        )

    def test_blank_page_without_ocr_keeps_document_ready_with_warning(self):
        document = self.make_pdf_document([PAGE_1, "", PAGE_2])
        with self.ocr_missing():
            process_next_document()
        document.refresh_from_db()
        self.assertEqual(document.status, Document.READY)
        self.assertEqual(document.page_count, 3)
        self.assertEqual(list(document.chunks.values_list("page", flat=True)), [1, 3])
        self.assertIn("1 ta sahifada", document.error_message)
        self.assertIn("Tesseract", document.error_message)

    def test_only_scanned_pages_without_ocr_fail_with_hint(self):
        document = self.make_pdf_document(["", ""])
        with self.ocr_missing():
            process_next_document()
        document.refresh_from_db()
        self.assertEqual(document.status, Document.FAILED)
        self.assertIn("matn topilmadi", document.error_message)
        self.assertIn("Tesseract", document.error_message)

    def test_successful_document_has_no_warning(self):
        document = self.make_pdf_document([PAGE_1])
        process_next_document()
        document.refresh_from_db()
        self.assertEqual(document.error_message, "")

    def test_invalid_pdf_marks_document_failed(self):
        document = self.make_document(b"bu pdf emas")
        process_next_document()
        document.refresh_from_db()
        self.assertEqual(document.status, Document.FAILED)
        self.assertTrue(document.error_message)

    def test_document_deleted_while_indexing_does_not_crash(self):
        document = self.make_pdf_document([PAGE_1])

        class DeletingEmbedder(FakeEmbedder):
            def embed_passages(self, texts):
                Document.objects.filter(pk=document.pk).delete()  # foydalanuvchi o'chirib yubordi
                return super().embed_passages(texts)

        with mock.patch("documents.services.indexer.get_embedder", return_value=DeletingEmbedder()):
            process_next_document()
        self.assertEqual(Document.objects.count(), 0)
        self.assertEqual(Chunk.objects.count(), 0)

    def test_reindexing_replaces_old_chunks(self):
        document = self.make_pdf_document([PAGE_1])
        process_next_document()
        Document.objects.filter(pk=document.pk).update(status=Document.PENDING)
        process_next_document()
        self.assertEqual(document.chunks.count(), 1)

    def test_worker_takes_oldest_pending_document_first(self):
        first = self.make_pdf_document([PAGE_1])
        second = self.make_document(make_pdf([PAGE_2]).read_bytes(), title="ikkinchi")
        process_next_document()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.status, Document.READY)
        self.assertEqual(second.status, Document.PENDING)

    def test_worker_survives_unexpected_error(self):
        messages = []
        with mock.patch(
            "documents.management.commands.run_worker.process_next_document",
            side_effect=RuntimeError("database is locked"),
        ):
            result = work_once(messages.append)
        self.assertFalse(result)
        self.assertIn("database is locked", messages[0])

    def test_no_pending_documents_returns_false(self):
        self.assertFalse(process_next_document())

    def test_stuck_processing_documents_go_back_to_pending(self):
        document = self.make_pdf_document([PAGE_1])
        Document.objects.filter(pk=document.pk).update(status=Document.PROCESSING, progress=40)
        requeue_stuck_documents()
        document.refresh_from_db()
        self.assertEqual((document.status, document.progress), (Document.PENDING, 0))
