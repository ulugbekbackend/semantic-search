import shutil
from unittest import skipUnless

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

    @skipUnless(shutil.which("tesseract"), "Tesseract o'rnatilmagan")
    def test_scanned_page_is_read_with_ocr(self):
        pages = extract_pages(make_scanned_pdf("Mehnat shartnomasi yozma tuziladi"))
        self.assertTrue(pages[0].ocr)
        self.assertIn("Mehnat", pages[0].text)
