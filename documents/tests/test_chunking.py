from django.test import SimpleTestCase

from documents.services.chunking import MIN_CHUNK_WORDS, chunk_page, split_long_sentence, split_sentences


def sentence(number, words=10):
    """Aniq so'z sonli gap: 'sNwK' so'zlaridan iborat."""
    return " ".join(f"s{number}w{i}" for i in range(words)) + "."


class SplitSentencesTest(SimpleTestCase):
    def test_splits_by_sentence_end(self):
        self.assertEqual(split_sentences("Birinchi gap. Ikkinchi gap? Uchinchi!"),
                         ["Birinchi gap.", "Ikkinchi gap?", "Uchinchi!"])

    def test_empty_text_gives_no_sentences(self):
        self.assertEqual(split_sentences("   "), [])


class SplitLongSentenceTest(SimpleTestCase):
    def test_short_sentence_is_unchanged(self):
        self.assertEqual(split_long_sentence("bir ikki uch", 5), ["bir ikki uch"])

    def test_long_sentence_is_cut_into_windows(self):
        parts = split_long_sentence(" ".join(["so'z"] * 25), 10)
        self.assertEqual([len(part.split()) for part in parts], [10, 10, 5])


class ChunkPageTest(SimpleTestCase):
    def test_short_page_is_one_chunk(self):
        text = " ".join(sentence(n) for n in range(3))
        self.assertEqual(len(chunk_page(text, max_words=120)), 1)

    def test_empty_page_gives_no_chunks(self):
        self.assertEqual(chunk_page("", max_words=120), [])

    def test_chunks_are_not_much_longer_than_limit(self):
        text = " ".join(sentence(n) for n in range(30))  # 300 so'z
        # qisqa oxirgi bo'lak qo'shilgani uchun chegaradan MIN_CHUNK_WORDS gacha oshishi mumkin
        for chunk in chunk_page(text, max_words=50):
            self.assertLessEqual(len(chunk.split()), 50 + MIN_CHUNK_WORDS)

    def test_neighbour_chunks_share_one_sentence(self):
        text = " ".join(sentence(n) for n in range(12))
        chunks = chunk_page(text, max_words=50)
        self.assertGreater(len(chunks), 1)
        last_sentence_of_first = split_sentences(chunks[0])[-1]
        self.assertIn(last_sentence_of_first, chunks[1])

    def test_all_sentences_are_kept(self):
        text = " ".join(sentence(n) for n in range(20))
        joined = " ".join(chunk_page(text, max_words=50))
        for n in range(20):
            self.assertIn(f"s{n}w0 ", joined)

    def test_short_tail_is_merged_into_previous_chunk(self):
        # 5 gap x 10 so'z, limit 40: oxirgi bo'lakda yangi matn faqat 10 so'z (15 dan kam)
        text = " ".join(sentence(n) for n in range(5))
        chunks = chunk_page(text, max_words=40)
        self.assertEqual(len(chunks), 1)
        self.assertIn("s4w9.", chunks[0])
