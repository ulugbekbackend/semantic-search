"""Testlar uchun umumiy yordamchilar: kichik PDF fayllar yaratish."""
import tempfile
from pathlib import Path

import pymupdf


def make_pdf(page_texts):
    """Vaqtinchalik papkada kichik PDF yaratadi va uning yo'lini qaytaradi."""
    document = pymupdf.open()
    for text in page_texts:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    path = Path(tempfile.mkdtemp()) / "test.pdf"
    document.save(path)
    document.close()
    return path


def make_scanned_pdf(text):
    """Skaner kabi PDF: sahifada faqat rasm bor, matn qatlami yo'q."""
    source = pymupdf.open()
    source.new_page().insert_text((72, 100), text, fontsize=20)
    png = source[0].get_pixmap(dpi=200).tobytes("png")
    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(page.rect, stream=png)
    path = Path(tempfile.mkdtemp()) / "scan.pdf"
    document.save(path)
    document.close()
    return path
