"""Hujjatni qidiruvga tayyorlash: matn olish -> chunklarga bo'lish -> embedding -> bazaga saqlash."""
from django.conf import settings
from django.db import transaction

from ..models import Chunk, Document
from .chunking import chunk_page
from .embedder import BATCH_SIZE, get_embedder
from .pdf_extract import extract_pages
from .text_norm import normalize_for_index

EXTRACT_SHARE = 40  # foizning dastlabki 40 tasi matn olishga, qolgani embedding'ga ketadi
OCR_HINT = "Skaner qilingan sahifalarni o'qish uchun Tesseract (uzb, uzb_cyrl) o'rnating."


def set_progress(document, percent):
    # update() ishlatiladi: hujjat jarayon vaqtida o'chirilgan bo'lsa ham xato bermaydi
    Document.objects.filter(pk=document.pk).update(progress=percent)


def collect_chunks(pages):
    """Barcha sahifalardan [(sahifa_raqami, matn), ...] ro'yxatini yig'adi."""
    chunks = []
    for page in pages:
        for text in chunk_page(page.text, settings.SEARCH_CHUNK_WORDS):
            chunks.append((page.page_no, text))
    return chunks


def embed_with_progress(document, texts):
    """Matnlarni kichik guruhlab embedding qiladi va jarayon foizini yangilab turadi."""
    embedder = get_embedder()
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        vectors.extend(embedder.embed_passages(texts[start:start + BATCH_SIZE]))
        done = len(vectors) / len(texts)
        set_progress(document, min(99, EXTRACT_SHARE + int(done * (100 - EXTRACT_SHARE))))
    return vectors


def save_chunks(document, chunks, vectors):
    """Eski chunklarni o'chirib, yangilarini bitta tranzaksiyada saqlaydi."""
    rows = [
        Chunk(
            document=document,
            page=page_no,
            order=order,
            text=text,
            text_norm=normalize_for_index(text),
            embedding=vector.tobytes(),
        )
        for order, ((page_no, text), vector) in enumerate(zip(chunks, vectors))
    ]
    with transaction.atomic():
        if not Document.objects.filter(pk=document.pk).exists():
            return  # hujjat indekslash vaqtida o'chirilgan: saqlaydigan narsa yo'q
        document.chunks.all().delete()
        Chunk.objects.bulk_create(rows)


def index_document(document):
    """Hujjatni to'liq indekslaydi. Xato bo'lsa, holat "failed" va xato matni yoziladi."""
    Document.objects.filter(pk=document.pk).update(
        status=Document.PROCESSING, progress=0, error_message=""
    )
    try:
        pages = extract_pages(
            document.file.path,
            on_progress=lambda done, total: set_progress(document, int(done / total * EXTRACT_SHARE)),
        )
        chunks = collect_chunks(pages)
        ocr_failed = sum(page.ocr_failed for page in pages)
        if not chunks:
            raise ValueError(("Hujjatda matn topilmadi. " + (OCR_HINT if ocr_failed else "")).strip())
        vectors = embed_with_progress(document, [text for _, text in chunks])
        save_chunks(document, chunks, vectors)
    except Exception as error:
        Document.objects.filter(pk=document.pk).update(
            status=Document.FAILED, error_message=str(error)
        )
        return
    # Hujjat tayyor, lekin OCR ishlamagan sahifalar haqida ogohlantirish qoladi (holat belgisi ustida ko'rinadi)
    warning = f"{ocr_failed} ta sahifada matn yo'q va OCR ishlamadi. {OCR_HINT}" if ocr_failed else ""
    Document.objects.filter(pk=document.pk).update(
        status=Document.READY,
        progress=100,
        page_count=len(pages),
        chunk_count=len(chunks),
        ocr_pages=sum(page.ocr for page in pages),
        error_message=warning,
    )
