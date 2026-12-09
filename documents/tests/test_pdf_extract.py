import shutil
from unittest import mock, skipUnless

import pytesseract

from django.test import SimpleTestCase

from documents.services.pdf_extract import clean_page_text, extract_pages
from documents.tests.helpers import make_pdf, make_scanned_pdf

LONG_TEXT = "Ish haqi xodimning mehnati uchun to'lanadigan pul mukofotidir."


class CleanPageTextTest(SimpleTestCase):
    def test_joins_hyphenated_words(self):
        self.assertEqual(clean_page_text("ish haqini hisob-\nlash tartibi"), "ish haqini hisoblash tartibi")

    def test_removes_page_number_at_the_end(self):
        self.assertEqual(clean_page_text("Birinchi qator\nIkkinchi qator\n12"), "Birinchi qator Ikkinchi qator")

    def test_removes_page_number_at_the_start(self):
        self.assertEqual(clean_page_text("- 7 -\nBirinchi qator"), "Birinchi qator")

    def test_keeps_numbers_inside_text(self):
        self.assertEqual(clean_page_text("47-modda qoidalari\nmatn"), "47-modda qoidalari matn")

    def test_collapses_spaces(self):
        self.assertEqual(clean_page_text("a   b\n\n\nc"), "a b c")


class ExtractPagesTest(SimpleTestCase):
    def test_reads_text_page_by_page(self):
        pages = extract_pages(make_pdf([LONG_TEXT, LONG_TEXT + " Ikkinchi sahifa."]))
        self.assertEqual([page.page_no for page in pages], [1, 2])
        self.assertIn("Ish haqi", pages[0].text)
        self.assertFalse(pages[0].ocr)

    def test_progress_is_reported_after_each_page(self):
        calls = []
        extract_pages(make_pdf([LONG_TEXT, LONG_TEXT]), on_progress=lambda done, total: calls.append((done, total)))
        self.assertEqual(calls, [(1, 2), (2, 2)])

    def test_page_without_text_does_not_crash_when_ocr_is_missing(self):
        # Tesseract yo'q: bo'sh sahifa butun hujjatni yiqitmasligi, faqat belgilanishi kerak
        missing = mock.patch(
            "documents.services.pdf_extract.pytesseract.image_to_string",
            side_effect=pytesseract.TesseractNotFoundError(),
        )
        with missing:
            pages = extract_pages(make_pdf([LONG_TEXT, "", LONG_TEXT]))
        self.assertEqual([page.ocr_failed for page in pages], [False, True, False])
        self.assertEqual(pages[1].text, "")
        self.assertIn("Ish haqi", pages[2].text)

    def test_missing_ocr_language_is_handled_too(self):
        broken = mock.patch(
            "documents.services.pdf_extract.pytesseract.image_to_string",
            side_effect=pytesseract.TesseractError(1, "Failed loading language 'uzb'"),
        )
        with broken:
            pages = extract_pages(make_pdf([""]))
        self.assertTrue(pages[0].ocr_failed)
        self.assertFalse(pages[0].ocr)

    @skipUnless(shutil.which("tesseract"), "Tesseract o'rnatilmagan")
    def test_scanned_page_is_read_with_ocr(self):
        pages = extract_pages(make_scanned_pdf("Mehnat shartnomasi yozma tuziladi"))
        self.assertTrue(pages[0].ocr)
        self.assertIn("Mehnat", pages[0].text)
