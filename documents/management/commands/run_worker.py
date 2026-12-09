"""Fon worker'i: navbatdagi hujjatlarni birma-bir indekslaydi."""
import time

from django.core.management.base import BaseCommand

from documents.models import Document
from documents.services.indexer import index_document

POLL_SECONDS = 2


def requeue_stuck_documents():
    """Worker to'xtab qolgan paytda "processing" da qolgan hujjatlarni qayta navbatga qo'yadi."""
    Document.objects.filter(status=Document.PROCESSING).update(status=Document.PENDING, progress=0)


def process_next_document():
    """Eng eski navbatdagi hujjatni indekslaydi. Hujjat bo'lmasa False qaytaradi."""
    document = Document.objects.filter(status=Document.PENDING).order_by("uploaded_at").first()
    if document is None:
        return False
    index_document(document)
    return True


def work_once(log):
    """Bitta qadam. Kutilmagan xato bo'lsa, worker to'xtab qolmasligi uchun xato logga yoziladi."""
    try:
        return process_next_document()
    except Exception as error:
        log(f"Worker xatosi: {error}")
        return False


class Command(BaseCommand):
    help = "Yuklangan hujjatlarni indekslaydigan fon worker'ini ishga tushiradi."

    def handle(self, *args, **options):
        requeue_stuck_documents()
        self.stdout.write("Worker ishga tushdi")
        while True:
            if not work_once(self.stderr.write):
                time.sleep(POLL_SECONDS)
