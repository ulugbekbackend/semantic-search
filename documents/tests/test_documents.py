import os
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from documents.models import Document

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class DocumentViewsTest(TestCase):
    def upload(self, name="kitob.pdf", content=PDF_BYTES):
        file = SimpleUploadedFile(name, content, content_type="application/pdf")
        return self.client.post(reverse("documents:upload"), {"files": [file]})

    def test_upload_creates_pending_document(self):
        self.upload()
        doc = Document.objects.get()
        self.assertEqual(doc.title, "kitob.pdf")  # natijada fayl nomi aynan ko'rinadi
        self.assertEqual(doc.status, Document.PENDING)

    def test_upload_rejects_non_pdf_extension(self):
        response = self.upload(name="matn.txt")
        self.assertEqual(Document.objects.count(), 0)
        self.assertContains(response, "faqat PDF")

    def test_upload_rejects_fake_pdf(self):
        response = self.upload(content=b"bu pdf emas")
        self.assertEqual(Document.objects.count(), 0)
        self.assertContains(response, "haqiqiy PDF")

    def test_delete_removes_document_and_file(self):
        self.upload()
        doc = Document.objects.get()
        path = doc.file.path
        self.assertTrue(os.path.exists(path))
        self.client.post(reverse("documents:delete", args=[doc.id]))
        self.assertEqual(Document.objects.count(), 0)
        self.assertFalse(os.path.exists(path))

    def test_same_file_cannot_be_uploaded_twice(self):
        self.upload(name="birinchi.pdf")
        response = self.upload(name="boshqa-nom.pdf")  # nomi boshqa, mazmuni bir xil
        self.assertEqual(Document.objects.count(), 1)
        self.assertContains(response, "allaqachon yuklangan")

    def test_different_files_are_both_saved(self):
        self.upload(name="birinchi.pdf")
        self.upload(name="ikkinchi.pdf", content=PDF_BYTES + b"\n% boshqa mazmun")
        self.assertEqual(Document.objects.count(), 2)

    def test_upload_stores_sha256_hash(self):
        self.upload()
        self.assertEqual(len(Document.objects.get().file_hash), 64)

    def test_failed_document_can_be_reindexed(self):
        self.upload()
        doc = Document.objects.get()
        Document.objects.filter(pk=doc.pk).update(status=Document.FAILED, progress=50, error_message="xato")
        response = self.client.post(reverse("documents:reindex", args=[doc.id]))
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual((doc.status, doc.progress, doc.error_message), (Document.PENDING, 0, ""))

    def test_ready_document_is_not_changed_by_reindex(self):
        self.upload()
        doc = Document.objects.get()
        Document.objects.filter(pk=doc.pk).update(status=Document.READY)
        self.client.post(reverse("documents:reindex", args=[doc.id]))
        doc.refresh_from_db()
        self.assertEqual(doc.status, Document.READY)

    def test_reindex_unknown_document_gives_404(self):
        self.assertEqual(self.client.post(reverse("documents:reindex", args=[999])).status_code, 404)

    def test_reindex_requires_post(self):
        self.upload()
        doc = Document.objects.get()
        self.assertEqual(self.client.get(reverse("documents:reindex", args=[doc.id])).status_code, 405)

    def test_filter_is_shown_only_for_two_or_more_ready_documents(self):
        self.upload(name="birinchi.pdf")
        Document.objects.update(status=Document.READY)
        self.assertNotContains(self.client.get(reverse("documents:index")), 'id="doc-filter"')
        self.upload(name="ikkinchi.pdf", content=PDF_BYTES + b"\n% boshqa")
        Document.objects.update(status=Document.READY)
        self.assertContains(self.client.get(reverse("documents:index")), 'id="doc-filter"')

    def test_filter_lists_only_ready_documents(self):
        self.upload(name="tayyor.pdf")
        self.upload(name="navbatda.pdf", content=PDF_BYTES + b"\n% boshqa")
        self.upload(name="yana-tayyor.pdf", content=PDF_BYTES + b"\n% uchinchi")
        Document.objects.exclude(title="navbatda.pdf").update(status=Document.READY)
        html = self.client.get(reverse("documents:index")).content.decode()
        filter_html = html[html.index('id="doc-filter"'):html.index("</fieldset>")]
        self.assertIn("tayyor", filter_html)
        self.assertIn("yana-tayyor", filter_html)
        self.assertNotIn("navbatda", filter_html)

    def test_status_returns_json(self):
        self.upload()
        data = self.client.get(reverse("documents:status")).json()
        self.assertEqual(data["documents"][0]["text"], "Navbatda")

    def test_status_contains_error_of_failed_document(self):
        self.upload()
        Document.objects.update(status=Document.FAILED, error_message="Matn topilmadi")
        data = self.client.get(reverse("documents:status")).json()
        self.assertEqual(data["documents"][0]["error"], "Matn topilmadi")

    def test_file_is_served_as_pdf(self):
        self.upload()
        doc = Document.objects.get()
        response = self.client.get(reverse("documents:file", args=[doc.id]))
        self.assertEqual(response["Content-Type"], "application/pdf")
        response.close()

    def test_missing_file_on_disk_gives_404(self):
        self.upload()
        doc = Document.objects.get()
        os.remove(doc.file.path)
        response = self.client.get(reverse("documents:file", args=[doc.id]))
        self.assertEqual(response.status_code, 404)

    def test_index_page_lists_documents(self):
        self.upload()
        self.assertContains(self.client.get(reverse("documents:index")), "kitob")
