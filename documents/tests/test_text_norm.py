from django.test import SimpleTestCase

from documents.services.text_norm import (
    cyr_to_lat,
    normalize_apostrophes,
    normalize_for_index,
    stem,
    tokenize,
)


class ApostropheTest(SimpleTestCase):
    def test_all_variants_become_plain_apostrophe(self):
        for variant in ["ʻ", "ʼ", "‘", "’", "`", "´"]:
            self.assertEqual(normalize_apostrophes(f"o{variant}zbek"), "o'zbek")


class CyrillicToLatinTest(SimpleTestCase):
    def test_uzbek_letters(self):
        self.assertEqual(cyr_to_lat("ўзбек қалам ғалаба ҳаво"), "o'zbek qalam g'alaba havo")

    def test_digraphs(self):
        self.assertEqual(cyr_to_lat("шаҳар чой"), "shahar choy")

    def test_e_after_vowel_and_at_word_start(self):
        self.assertEqual(cyr_to_lat("ейиш"), "yeyish")
        self.assertEqual(cyr_to_lat("мактаб эшик"), "maktab eshik")

    def test_yo_yu_ya(self):
        self.assertEqual(cyr_to_lat("ёш юз ярим"), "yosh yuz yarim")

    def test_capital_letters_keep_capital(self):
        self.assertEqual(cyr_to_lat("Шамол Ўзбекистон"), "Shamol O'zbekiston")

    def test_hard_and_soft_signs(self):
        self.assertEqual(cyr_to_lat("маъно"), "ma'no")
        self.assertEqual(cyr_to_lat("рўйхат"), "ro'yxat")

    def test_text_without_cyrillic_is_unchanged(self):
        self.assertEqual(cyr_to_lat("Ish haqi 2024"), "Ish haqi 2024")


class NormalizeForIndexTest(SimpleTestCase):
    def test_lowercase_apostrophe_and_spaces(self):
        self.assertEqual(normalize_for_index("  O‘zbekiston   TA’LIM "), "o'zbekiston ta'lim")

    def test_cyrillic_and_latin_give_the_same_result(self):
        self.assertEqual(normalize_for_index("иш ҳақи"), normalize_for_index("Ish haqi"))


class TokenizeTest(SimpleTestCase):
    def test_removes_stop_words_and_punctuation(self):
        self.assertEqual(tokenize("Maosh qanday hisoblanadi?"), ["maosh", "hisoblanadi"])

    def test_keeps_apostrophe_inside_word(self):
        self.assertEqual(tokenize("O'qituvchi maosh oladi"), ["o'qituvchi", "maosh", "oladi"])

    def test_keeps_numbers(self):
        self.assertIn("47", tokenize("47-modda"))


class StemTest(SimpleTestCase):
    def test_long_words_are_cut_to_five_letters(self):
        self.assertEqual(stem("hisoblanadi"), "hisob")
        self.assertEqual(stem("hisobining"), "hisob")

    def test_short_words_stay(self):
        self.assertEqual(stem("ish"), "ish")
