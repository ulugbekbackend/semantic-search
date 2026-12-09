"""Gibrid qidiruv: ma'no bo'yicha (embedding) va so'z bo'yicha moslik bitta foizga birlashtiriladi.

score = W_DENSE * calibrate(kosinus) + W_LEX * so'z_mosligi,  foiz = round(score * 100)
"""
import math
import re
import threading
from dataclasses import dataclass

import numpy as np
from django.conf import settings
from django.db.models import Max

from ..models import Chunk, Document
from .embedder import get_embedder
from .text_norm import normalize_for_index, stem, tokenize

# Matndagi so'zlar (apostrof ichida bo'lishi mumkin); asl matnda belgilash uchun ishlatiladi
WORD_RE = re.compile(r"[^\W_]+(?:['ʻʼ‘’`´][^\W_]+)*")
DUPLICATE_SIMILARITY = 0.8  # bir sahifadagi shundan o'xshash chunklar takror hisoblanadi


@dataclass
class SearchIndex:
    """Barcha tayyor chunklarning xotiradagi nusxasi (tez qidirish uchun)."""

    matrix: np.ndarray  # (chunklar soni, 384) embeddinglar
    chunk_ids: list
    document_ids: np.ndarray
    chunk_stems: list  # har chunk uchun so'z stem'lari to'plami
    idf: dict  # stem -> IDF og'irligi


@dataclass
class SearchResult:
    document_id: int
    title: str
    page: int
    snippet: list  # [(matn, belgilanganmi), ...]
    score_pct: int
    dense: float  # xom kosinus (ma'no)
    lexical: float  # 0..1 (so'z mosligi)


# ---------- Indeks (xotirada) ----------

_cache = {"key": None, "index": None}
_lock = threading.Lock()


def clear_index_cache():
    _cache["key"] = None
    _cache["index"] = None


def current_key():
    """Hujjatlar yoki chunklar o'zgarsa, kalit ham o'zgaradi va indeks qayta yuklanadi."""
    ready_documents = Document.objects.filter(status=Document.READY).count()
    last_chunk_id = Chunk.objects.aggregate(last=Max("id"))["last"]
    return ready_documents, last_chunk_id


def compute_idf(chunk_stems):
    """Kam uchraydigan so'zlar ko'proq og'irlikka ega (IDF)."""
    total = len(chunk_stems)
    frequency = {}
    for stems in chunk_stems:
        for item in stems:
            frequency[item] = frequency.get(item, 0) + 1
    return {item: math.log((total + 1) / (count + 1)) + 1 for item, count in frequency.items()}


def build_index():
    rows = list(
        Chunk.objects.filter(document__status=Document.READY)
        .order_by("id")
        .values_list("id", "document_id", "embedding", "text_norm")
    )
    vectors = [np.frombuffer(row[2], dtype=np.float32) for row in rows]
    chunk_stems = [{stem(token) for token in tokenize(row[3])} for row in rows]
    return SearchIndex(
        matrix=np.vstack(vectors) if vectors else np.zeros((0, 384), dtype=np.float32),
        chunk_ids=[row[0] for row in rows],
        document_ids=np.array([row[1] for row in rows]),
        chunk_stems=chunk_stems,
        idf=compute_idf(chunk_stems),
    )


def get_index():
    key = current_key()
    with _lock:
        if _cache["key"] != key:
            _cache["index"] = build_index()
            _cache["key"] = key
        return _cache["index"]


# ---------- Foiz hisoblash ----------

def calibrate(dense):
    """Kosinus tor oraliqda (≈0.72–0.90) yig'iladi; uni 0..1 ga cho'zamiz."""
    low, high = settings.SEARCH_CALIB_LO, settings.SEARCH_CALIB_HI
    return float(np.clip((dense - low) / (high - low), 0, 1))


def lexical_score(query_stems, chunk_stems, idf):
    """So'rov so'zlarining qancha qismi (IDF og'irligi bilan) chunkda uchraydi: 0..1."""
    if not query_stems:
        return 0.0
    unseen = max(idf.values(), default=1.0)  # korpusda yo'q so'z eng kam uchraydigan so'zdek hisoblanadi
    weights = {item: idf.get(item, unseen) for item in query_stems}
    matched = sum(weight for item, weight in weights.items() if item in chunk_stems)
    return matched / sum(weights.values())


def combine(dense, lexical):
    score = settings.SEARCH_W_DENSE * calibrate(dense) + settings.SEARCH_W_LEX * lexical
    return float(score)


# ---------- Takrorlarni olib tashlash ----------

def similarity(stems_a, stems_b):
    """Ikki chunk so'zlarining o'xshashligi (Jaccard): 0..1."""
    if not stems_a or not stems_b:
        return 0.0
    return len(stems_a & stems_b) / len(stems_a | stems_b)


def is_duplicate(candidate, kept):
    """Shu hujjatning shu sahifasidan deyarli bir xil chunk allaqachon tanlanganmi."""
    return any(
        item["document_id"] == candidate["document_id"]
        and item["page"] == candidate["page"]
        and similarity(item["stems"], candidate["stems"]) >= DUPLICATE_SIMILARITY
        for item in kept
    )


# ---------- Ko'rsatiladigan parcha ----------

def find_matches(text, query_stems):
    """Asl matnda so'rov so'zlariga mos so'zlarning [(boshi, oxiri, stem), ...] ro'yxati."""
    matches = []
    for match in WORD_RE.finditer(text):
        word_stem = stem(normalize_for_index(match.group()))
        if word_stem in query_stems:
            matches.append((match.start(), match.end(), word_stem))
    return matches


def best_window_start(matches, width):
    """Eng ko'p HAR XIL so'rov so'zi bor oynaning boshi (tenglikda oldingisi).

    Shunda "47-modda" so'rovida parcha har sahifada bor "modda" so'zidan emas,
    "47" va "modda" birga turgan joydan boshlanadi.
    """
    best_start, best_count = matches[0][0], 0
    for start, _, _ in matches:
        distinct = {word_stem for position, _, word_stem in matches if start <= position < start + width}
        if len(distinct) > best_count:
            best_start, best_count = start, len(distinct)
    return best_start


def cut_window(text, matches, max_chars):
    """Uzun matndan ~max_chars uzunlikdagi, eng ko'p mos so'z bor oynani tanlaydi."""
    if len(text) <= max_chars:
        return 0, len(text)
    lead = max_chars // 10  # mos so'zdan oldin ozgina kontekst
    first = best_window_start(matches, max_chars - lead) if matches else 0
    start = max(0, first - lead)
    if start > 0:
        start = text.rfind(" ", 0, start) + 1  # so'z boshidan boshlash
    end = min(len(text), start + max_chars)
    if end < len(text):
        space = text.rfind(" ", start, end)
        end = space if space > start else end  # so'z o'rtasida kesmaslik
    return start, end


def make_snippet(text, query_stems, max_chars):
    """Parchani [(matn, belgilanganmi), ...] bo'laklari ko'rinishida qaytaradi."""
    matches = find_matches(text, query_stems)
    start, end = cut_window(text, matches, max_chars)
    parts = []
    if start > 0:
        parts.append(("… ", False))
    position = start
    for match_start, match_end, _ in matches:
        if match_start < start or match_end > end:
            continue
        if match_start > position:
            parts.append((text[position:match_start], False))
        parts.append((text[match_start:match_end], True))
        position = match_end
    if position < end:
        parts.append((text[position:end], False))
    if end < len(text):
        parts.append((" …", False))
    return parts


# ---------- Asosiy qidiruv ----------

def rank_candidates(index, query_vector, query_stems, document_ids):
    """Eng yaqin nomzodlarni topib, ularni umumiy score bo'yicha saralaydi."""
    dense = index.matrix @ query_vector
    if document_ids:
        allowed = np.isin(index.document_ids, list(document_ids))
        dense = np.where(allowed, dense, -np.inf)
    # So'z mosligi faqat ma'no bo'yicha eng yaqin nomzodlar uchun hisoblanadi (tezlik uchun)
    top = np.argsort(-dense)[: settings.SEARCH_CANDIDATES]
    ranked = []
    for position in top:
        if not np.isfinite(dense[position]):
            continue  # tanlangan hujjatlardan tashqari
        lexical = lexical_score(query_stems, index.chunk_stems[position], index.idf)
        ranked.append((combine(float(dense[position]), lexical), float(dense[position]), lexical, int(position)))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return ranked


def search(query, top_k=None, document_ids=None):
    """So'rovga eng yaqin top_k ta parchani SearchResult ro'yxati ko'rinishida qaytaradi."""
    top_k = top_k or settings.SEARCH_TOP_K
    index = get_index()
    if not index.chunk_ids:
        return []
    query_vector = get_embedder().embed_query(query)
    query_stems = {stem(token) for token in tokenize(query)}
    ranked = rank_candidates(index, query_vector, query_stems, document_ids)

    chunks = Chunk.objects.select_related("document").in_bulk([index.chunk_ids[item[3]] for item in ranked])
    results, kept = [], []
    for score, dense, lexical, position in ranked:
        chunk = chunks[index.chunk_ids[position]]
        candidate = {
            "document_id": chunk.document_id,
            "page": chunk.page,
            "stems": index.chunk_stems[position],
        }
        if is_duplicate(candidate, kept):
            continue  # dedup top_k dan OLDIN: natija doim top_k ta bo'ladi
        kept.append(candidate)
        results.append(
            SearchResult(
                document_id=chunk.document_id,
                title=chunk.document.title,
                page=chunk.page,
                snippet=make_snippet(chunk.text, query_stems, settings.SEARCH_SNIPPET_CHARS),
                score_pct=round(score * 100),
                dense=round(dense, 3),
                lexical=round(lexical, 3),
            )
        )
        if len(results) == top_k:
            break
    return results
