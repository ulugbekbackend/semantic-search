"""PDF'dan matnni sahifama-sahifa o'qiydi. Matn qatlami yo'q sahifalar OCR bilan o'qiladi."""
import re
from dataclasses import dataclass

import pymupdf
import pytesseract
from PIL import Image

MIN_TEXT_LENGTH = 30  # sahifada bundan kam belgi bo'lsa, u skaner qilingan rasm bo'lishi mumkin
OCR_DPI = 300
OCR_LANGUAGES = "uzb+uzb_cyrl"

_HYPHEN_BREAK_RE = re.compile(r"(\w)-\s*\n\s*(\w)")  # "hisob-\nlash" kabi
_PAGE_NUMBER_RE = re.compile(r"^[\s\-–—.]*\d{1,4}[\s\-–—.]*$")  # "12", "- 12 -"


@dataclass
class PageText:
    page_no: int  # 1 dan boshlanadi
    text: str
    ocr: bool  # matn OCR orqali olingan bo'lsa True
    ocr_failed: bool = False  # OCR kerak edi, lekin ishlamadi (masalan Tesseract o'rnatilmagan)


def remove_page_numbers(lines):
    """Birinchi yoki oxirgi qatordagi yakka sahifa raqamini olib tashlaydi."""
    lines = [line for line in lines if line.strip()]
    if lines and _PAGE_NUMBER_RE.match(lines[-1]):
        lines = lines[:-1]
    if lines and _PAGE_NUMBER_RE.match(lines[0]):
        lines = lines[1:]
    return lines


def clean_page_text(text):
    """Qator oxirida defis bilan bo'lingan so'zlarni birlashtiradi, sahifa raqamini olib tashlaydi, bo'shliqlarni tuzatadi."""
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)
    lines = remove_page_numbers(text.splitlines())
    return " ".join(" ".join(lines).split())


def ocr_page(page):
    """Sahifani rasmga aylantirib, Tesseract bilan o'qiydi. OCR ishlamasa None qaytaradi.

    Tesseract yoki uning o'zbek tili o'rnatilmagan bo'lsa, bitta sahifa (masalan bo'sh sahifa)
    butun hujjatni yiqitmasligi kerak: sahifa shunchaki matnsiz qoladi.
    """
    pixmap = page.get_pixmap(dpi=OCR_DPI)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    try:
        return pytesseract.image_to_string(image, lang=OCR_LANGUAGES)
    except (pytesseract.TesseractNotFoundError, pytesseract.TesseractError):
        return None


def extract_pages(path, on_progress=None):
    """PDF'ning har bir sahifasi uchun PageText qaytaradi.

    on_progress(tayyor_sahifalar, jami_sahifalar) har sahifadan keyin chaqiriladi (OCR sekin bo'lgani uchun).
    """
    pages = []
    with pymupdf.open(path) as document:
        for number, page in enumerate(document, start=1):
            text = clean_page_text(page.get_text())
            used_ocr = ocr_failed = False
            if len(text) < MIN_TEXT_LENGTH:
                ocr_text = ocr_page(page)
                if ocr_text is None:
                    ocr_failed = True  # PyMuPDF topgan qisqa matn (bo'lsa) qoladi
                else:
                    text = clean_page_text(ocr_text)
                    used_ocr = True
            pages.append(PageText(page_no=number, text=text, ocr=used_ocr, ocr_failed=ocr_failed))
            if on_progress:
                on_progress(number, len(document))
    return pages
