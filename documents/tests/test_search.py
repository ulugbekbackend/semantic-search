from unittest import mock, skipUnless

import numpy as np
from django.conf import settings
from django.test import SimpleTestCase, TestCase

from documents.models import Chunk, Document
from documents.services import search as search_module
from documents.services.embedder import get_embedder
from documents.services.search import (
    calibrate,
    correct_query,
    lexical_score,
    make_snippet,
    search,
    search_with_correction,
    spelling_key,
    within_one_edit,
)
from documents.services.text_norm import normalize_for_index, stem, tokenize

MODEL_EXISTS = (settings.SEARCH_MODEL_DIR / "model.onnx").exists()


def unit_vector(*weights):
    """384 o'lchamli birlik vektor: birinchi o'qlar bo'yicha berilgan og'irliklar (kosinus aniq bo'lishi uchun)."""
    vector = np.zeros(384, dtype=np.float32)
    vector[: len(weights)] = weights
    return vector / np.linalg.norm(vector)


QUERY_VECTOR = unit_vector(1)
EXACT = unit_vector(1)  # kosinus 1.0
CLOSE = unit_vector(0.8, 0.6)  # kosinus 0.8
FAR = unit_vector(0, 1)  # kosinus 0.0


class FakeEmbedder:
    def embed_query(self, text):
        return QUERY_VECTOR


def add_document(title, chunks, status=Document.READY):
    """chunks: [(sahifa, matn, vektor), ...]"""
    document = Document.objects.create(title=title, file=f"pdfs/{title}.pdf", status=status)
    for order, (page, text, vector) in enumerate(chunks):
        Chunk.objects.create(
            document=document, page=page, order=order, text=text,
            text_norm=normalize_for_index(text), embedding=vector.tobytes(),
        )
    return document


class SearchTestCase(TestCase):
    def setUp(self):
        search_module.clear_index_cache()
        patcher = mock.patch("documents.services.search.get_embedder", return_value=FakeEmbedder())
        patcher.start()
        self.addCleanup(patcher.stop)


class ScoreFunctionsTest(SimpleTestCase):
    def test_calibrate_is_zero_below_low_and_one_above_high(self):
        self.assertEqual(calibrate(settings.SEARCH_CALIB_LO - 0.1), 0.0)
        self.assertEqual(calibrate(settings.SEARCH_CALIB_HI + 0.1), 1.0)

    def test_calibrate_is_linear_between(self):
        middle = (settings.SEARCH_CALIB_LO + settings.SEARCH_CALIB_HI) / 2
        self.assertAlmostEqual(calibrate(middle), 0.5)

    def test_lexical_score_counts_matched_weight(self):
        idf = {"ish": 1.0, "haqi": 1.0}
        self.assertEqual(lexical_score({"ish", "haqi"}, {"ish", "haqi", "x"}, idf), 1.0)
        self.assertEqual(lexical_score({"ish", "haqi"}, {"ish"}, idf), 0.5)
        self.assertEqual(lexical_score({"ish"}, {"boshqa"}, idf), 0.0)

    def test_lexical_score_without_query_words_is_zero(self):
        self.assertEqual(lexical_score(set(), {"ish"}, {"ish": 1.0}), 0.0)

    def test_rare_words_weigh_more(self):
        idf = {"umumiy": 1.0, "noyob": 3.0}
        self.assertAlmostEqual(lexical_score({"umumiy", "noyob"}, {"noyob"}, idf), 0.75)


class SearchRankingTest(SearchTestCase):
    def test_results_are_sorted_by_score_descending(self):
        add_document("kitob", [(1, "birinchi matn", FAR), (2, "ikkinchi matn", EXACT), (3, "uchinchi matn", CLOSE)])
        results = search("so'rov matni")
        self.assertEqual([r.page for r in results], [2, 3, 1])
        scores = [r.score_pct for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_percent_follows_formula(self):
        add_document("kitob", [(1, "boshqa gap", EXACT)])
        result = search("zzz")[0]  # so'rov so'zi yo'q: faqat ma'no qismi
        self.assertEqual(result.score_pct, round(settings.SEARCH_W_DENSE * 100))

    def test_matching_words_raise_the_score(self):
        add_document("kitob", [(1, "maosh hisoblash tartibi", CLOSE), (2, "futbol o'yini natijasi", CLOSE)])
        results = search("maosh hisoblash")
        self.assertEqual(results[0].page, 1)
        self.assertGreater(results[0].score_pct, results[1].score_pct)
        self.assertEqual(results[1].lexical, 0.0)

    def test_returns_exactly_top_k(self):
        add_document("kitob", [(n, f"matn raqam{n}", EXACT) for n in range(1, 16)])
        self.assertEqual(len(search("so'rov")), settings.SEARCH_TOP_K)

    def test_no_ready_documents_gives_empty_list(self):
        add_document("kitob", [(1, "matn", EXACT)], status=Document.PENDING)
        self.assertEqual(search("so'rov"), [])

    def test_filter_by_documents(self):
        first = add_document("birinchi", [(1, "matn bir", EXACT)])
        add_document("ikkinchi", [(1, "matn ikki", EXACT)])
        results = search("so'rov", document_ids=[first.id])
        self.assertEqual([r.title for r in results], ["birinchi"])

    def test_new_document_is_found_after_cache_refresh(self):
        add_document("birinchi", [(1, "matn bir", CLOSE)])
        self.assertEqual(len(search("so'rov")), 1)
        add_document("ikkinchi", [(1, "matn ikki", EXACT)])
        self.assertEqual(search("so'rov")[0].title, "ikkinchi")

    def test_deleted_document_disappears(self):
        document = add_document("birinchi", [(1, "matn bir", EXACT)])
        add_document("ikkinchi", [(1, "matn ikki", CLOSE)])
        search("so'rov")
        document.delete()
        self.assertEqual([r.title for r in search("so'rov")], ["ikkinchi"])


class ConcurrentDeleteTest(SearchTestCase):
    def test_document_deleted_after_index_was_built_does_not_crash(self):
        # Indeks qurilgandan keyin (boshqa so'rovda) hujjat o'chirildi: xotiradagi indeks hali uni ko'radi
        deleted = add_document("ochiriladi", [(1, "matn bir", EXACT)])
        add_document("qoladi", [(1, "matn ikki", CLOSE)])
        stale_index = search_module.get_index()
        deleted.delete()
        with mock.patch.object(search_module, "get_index", return_value=stale_index):
            results = search("so'rov")
        self.assertEqual([r.title for r in results], ["qoladi"])


class DuplicateTest(SearchTestCase):
    def test_same_text_on_same_page_is_shown_once(self):
        same = "ish haqi maosh hisoblash tartibi shartnomada yoziladi"
        add_document("kitob", [(1, same, EXACT), (1, same, CLOSE)])
        self.assertEqual(len(search("ish haqi")), 1)

    def test_same_text_on_different_pages_is_kept(self):
        same = "ish haqi maosh hisoblash tartibi shartnomada yoziladi"
        add_document("kitob", [(1, same, EXACT), (2, same, CLOSE)])
        self.assertEqual(len(search("ish haqi")), 2)

    def test_duplicates_do_not_reduce_result_count_below_top_k(self):
        same = "ish haqi maosh hisoblash tartibi shartnomada yoziladi"
        chunks = [(1, same, EXACT), (1, same, EXACT), (1, same, EXACT)]
        chunks += [(n, f"alohida matn raqam{n} boshqacha so'zlar", CLOSE) for n in range(2, 14)]
        add_document("kitob", chunks)
        self.assertEqual(len(search("ish haqi")), settings.SEARCH_TOP_K)


class SnippetTest(SimpleTestCase):
    def stems(self, query):
        return {stem(token) for token in tokenize(query)}

    def test_matching_words_are_marked_even_with_other_suffix(self):
        parts = make_snippet("Ish haqi oyiga bir marta hisoblanadi.", self.stems("hisoblash"), 350)
        marked = [text for text, is_marked in parts if is_marked]
        self.assertEqual(marked, ["hisoblanadi"])

    def test_short_text_is_not_cut(self):
        parts = make_snippet("qisqa matn", self.stems("matn"), 350)
        self.assertEqual("".join(text for text, _ in parts), "qisqa matn")

    def test_long_text_is_cut_around_the_match(self):
        text = " ".join(["oddiy"] * 100) + " maosh " + " ".join(["boshqa"] * 100)
        parts = make_snippet(text, self.stems("maosh"), 100)
        joined = "".join(part for part, _ in parts)
        self.assertLessEqual(len(joined), 100 + 6)  # "… " va " …" qo'shiladi
        self.assertIn(("maosh", True), parts)
        self.assertTrue(joined.startswith("…") and joined.endswith("…"))

    def test_window_starts_where_most_query_words_are_together(self):
        # "modda" boshida ham bor, lekin "47" bilan birga faqat oxirida turibdi
        text = "46-modda " + " ".join(["oddiy"] * 80) + " 47-modda matni " + " ".join(["boshqa"] * 80)
        parts = make_snippet(text, self.stems("47-modda"), 120)
        self.assertIn(("47", True), parts)
        self.assertIn(("modda", True), parts)

    def test_cyrillic_text_is_marked_by_latin_query(self):
        parts = make_snippet("Ўртача ойлик иш ҳақи ҳисобланади", self.stems("hisoblanadi"), 350)
        self.assertIn(("ҳисобланади", True), parts)


@skipUnless(MODEL_EXISTS, "Model fayllari yo'q (python manage.py download_model)")
class RealModelSearchTest(TestCase):
    """Haqiqiy model bilan: sinonim ("ish haqi" va "maosh") bo'yicha topilishi kerak."""

    def test_synonym_query_finds_the_right_chunk(self):
        search_module.clear_index_cache()
        texts = [
            "O'rtacha oylik ish haqi oxirgi o'n ikki oylik ish haqi asosida hisoblanadi.",
            "Futbol o'yini natijasi 2:1 hisobida tugadi.",
            "Mehnat ta'tili xodimga har yili kamida yigirma bir kun beriladi.",
        ]
        vectors = get_embedder().embed_passages(texts)
        add_document("kitob", [(n + 1, text, vectors[n]) for n, text in enumerate(texts)])
        results = search("o'rtacha oylik maosh qanday hisoblanadi")
        self.assertEqual(results[0].page, 1)


class SpellingHelpersTest(SimpleTestCase):
    def test_spelling_key_ignores_apostrophe_x_h_and_double_letters(self):
        self.assertEqual(spelling_key("xaqqi"), spelling_key("haqi"))
        self.assertEqual(spelling_key("ta'til"), spelling_key("tatil"))
        self.assertEqual(spelling_key("o'qituvchi"), spelling_key("oqituvchi"))

    def test_within_one_edit(self):
        self.assertTrue(within_one_edit("bushatish", "boshatish"))  # almashgan harf
        self.assertTrue(within_one_edit("hisoblash", "hisoblsh"))  # tushib qolgan harf
        self.assertTrue(within_one_edit("hisoblash", "hisobllash"))  # ortiqcha harf
        self.assertTrue(within_one_edit("hisob", "hisobi"))  # oxirida qo'shilgan
        self.assertFalse(within_one_edit("hisoblash", "hisobot"))
        self.assertFalse(within_one_edit("abcdef", "abxyef"))  # ikki harf farq


class CorrectQueryTest(SearchTestCase):
    def setUp(self):
        super().setUp()
        text = "ish haqi hisoblash tartibi ta'til muddati bo'shatish ish haqi hisoblash ta'til bo'shatish"
        add_document("kitob", [(1, text, EXACT), (2, text, CLOSE)])
        self.index = search_module.get_index()

    def correct(self, query):
        return correct_query(query, self.index)

    def test_x_instead_of_h_and_double_q(self):
        self.assertEqual(self.correct("ish xaqqi"), "ish haqi")

    def test_missing_apostrophe(self):
        self.assertEqual(self.correct("yillik tatil"), "yillik ta'til")

    def test_one_letter_typo_in_long_word(self):
        self.assertEqual(self.correct("bushatish tartibi"), "bo'shatish tartibi")

    def test_words_in_documents_are_not_changed(self):
        self.assertEqual(self.correct("ish haqi hisoblash"), "ish haqi hisoblash")

    def test_word_with_other_suffix_is_not_changed(self):
        self.assertEqual(self.correct("hisoblanishi"), "hisoblanishi")  # stem "hisob" hujjatda bor

    def test_valid_word_missing_from_documents_is_not_changed(self):
        self.assertEqual(self.correct("futbol natijasi"), "futbol natijasi")

    def test_short_words_and_numbers_are_not_changed(self):
        self.assertEqual(self.correct("osh 47-modda"), "osh 47-modda")

    def test_no_wrong_one_letter_fix_in_short_word(self):
        # "qancha" hujjatda yo'q, lekin "barcha" ga o'xshab ketadi: tuzatilmasligi kerak
        self.assertEqual(self.correct("qancha"), "qancha")

    def test_word_with_apostrophe_is_not_changed(self):
        # "bo'shatish" hujjatda bor, lekin foydalanuvchi apostrofni ataylab yozgan so'zga tegilmaydi
        self.assertEqual(self.correct("tartib o'yini"), "tartib o'yini")

    def test_cyrillic_typo_is_corrected_to_latin_word(self):
        self.assertEqual(self.correct("ишҳақи"), "ишҳақи")  # bitta so'z bo'lib qolgan: hujjatda yo'q, yaqini ham yo'q
        self.assertEqual(self.correct("хаққи"), "haqi")

    def test_other_text_is_kept(self):
        self.assertEqual(self.correct("Ish, xaqqi?"), "Ish, haqi?")


class SearchWithCorrectionTest(SearchTestCase):
    def test_returns_corrected_query_and_finds_results(self):
        add_document("kitob", [(1, "ish haqi hisoblash tartibi shartnomada yoziladi", EXACT)] * 2 +
                     [(2, "ish haqi maosh ish haqi", CLOSE)])
        results, corrected = search_with_correction("ish xaqqi")
        self.assertEqual(corrected, "ish haqi")
        self.assertTrue(results)

    def test_correct_query_gives_none(self):
        add_document("kitob", [(1, "ish haqi hisoblash", EXACT), (2, "ish haqi maosh", CLOSE)])
        results, corrected = search_with_correction("ish haqi")
        self.assertIsNone(corrected)
        self.assertTrue(results)
