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
        self.assertEqual(doc.title, "kitob")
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
