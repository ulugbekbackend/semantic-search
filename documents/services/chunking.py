"""Sahifa matnini qidirish uchun kichik bo'laklarga (chunk) ajratish.

Har sahifa alohida bo'linadi, shuning uchun chunk hech qachon sahifa chegarasidan o'tmaydi
va natijada sahifa raqami aniq bo'ladi.
"""
import re

MIN_CHUNK_WORDS = 15  # bundan qisqa oxirgi bo'lak oldingisiga qo'shiladi

_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text):
    """Matnni gaplarga ajratadi (nuqta, savol va undov belgisi bo'yicha)."""
    return [sentence for sentence in _SENTENCE_END_RE.split(text.strip()) if sentence]


def split_long_sentence(sentence, max_words):
    """max_words dan uzun gapni so'z oynalariga bo'ladi (aks holda gapning o'zi qaytadi)."""
    words = sentence.split()
    if len(words) <= max_words:
        return [sentence]
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]


def word_count(sentences):
    return sum(len(sentence.split()) for sentence in sentences)


def chunk_page(text, max_words):
    """Sahifa matnini ~max_words so'zli bo'laklarga yig'adi. Qo'shni bo'laklar 1 ta gap bilan kesishadi."""
    sentences = []
    for sentence in split_sentences(text):
        sentences.extend(split_long_sentence(sentence, max_words))

    chunks = []  # har bir chunk - gaplar ro'yxati
    current = []
    for sentence in sentences:
        if current and word_count(current) + len(sentence.split()) > max_words:
            chunks.append(current)
            current = [current[-1]]  # overlap: oldingi chunkning oxirgi gapi
        current.append(sentence)
    if current:
        chunks.append(current)

    # Oxirgi bo'lakda yangi matn juda qisqa bo'lsa (overlap gapidan tashqari qismi), u oldingisiga qo'shiladi
    if len(chunks) > 1 and word_count(chunks[-1][1:]) < MIN_CHUNK_WORDS:
        chunks[-2].extend(chunks[-1][1:])
        chunks.pop()

    return [" ".join(chunk) for chunk in chunks]
