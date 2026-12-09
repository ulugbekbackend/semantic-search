"""Qidiruv sifatini baholash: queries.json dagi so'rovlarni ishga tushirib, natijani markdown jadval qilib chiqaradi.

Ishga tushirish (loyiha papkasidan):  python scripts/eval_queries.py [--top 5]
Chiqish: har so'rov uchun top natijalar, Recall@10, MRR va kalibrlash (SEARCH_CALIB_LO/HI) uchun raqamlar.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from documents.models import Document  # noqa: E402
from documents.services.search import search, search_with_correction  # noqa: E402

TOP_K = 10  # ilova ko'rsatadigan natijalar soni (SEARCH_TOP_K bilan bir xil)


def find_document_ids(title_part):
    """Sarlavhasida berilgan matn bo'lgan hujjatlar id'lari (topilmasa None: hamma hujjatdan qidiriladi).

    Fayl nomidagi pastki chiziq bo'shliq deb hisoblanadi ("mehnat_kodeksi" = "mehnat kodeksi").
    """
    if not title_part:
        return None
    wanted = title_part.lower()
    ids = [
        document.id for document in Document.objects.all()
        if wanted in document.title.lower().replace("_", " ")
    ]
    return ids or None


def first_hit_rank(results, expected_pages):
    """Birinchi to'g'ri sahifaning o'rni (1 dan), topilmasa None."""
    for rank, result in enumerate(results, start=1):
        if result.page in expected_pages:
            return rank
    return None


def short_text(result, length=60):
    text = "".join(part for part, _ in result.snippet).replace("\n", " ")
    return text[:length].replace("|", "/")


def print_query_table(query, results, show, corrected=None):
    print(f"\n### {query['text']}\n")
    print(f"Turi: {query['type']} · to'g'ri sahifalar: {query['expected_pages'][0]}–{query['expected_pages'][-1]}")
    if corrected:
        print(f"\nImlo tuzatildi: «{corrected}» deb qidirildi.")
    print()
    print("| # | Fayl | Sahifa | Foiz | Ma'no | So'z | To'g'rimi | Parcha |")
    print("|---|------|--------|------|-------|------|-----------|--------|")
    for rank, result in enumerate(results[:show], start=1):
        hit = "✓" if result.page in query["expected_pages"] else ""
        print(
            f"| {rank} | {result.title} | {result.page} | {result.score_pct}% | "
            f"{result.dense:.3f} | {result.lexical:.2f} | {hit} | {short_text(result)} |"
        )


def evaluate_queries(queries, document_ids, show):
    ranks, relevant_top_dense = [], []
    for query in queries:
        results, corrected = search_with_correction(query["text"], top_k=TOP_K, document_ids=document_ids)
        print_query_table(query, results, show, corrected)
        ranks.append(first_hit_rank(results, set(query["expected_pages"])))
        relevant_top_dense.append(results[0].dense)
    return ranks, relevant_top_dense


def evaluate_noise(noise_queries, document_ids):
    """Mavzuga aloqasiz so'rovlar: eng yaqin natijaning xom kosinusi (kalibrlash quyi chegarasi uchun)."""
    print("\n## Mavzuga aloqasiz so'rovlar (shovqin)\n")
    print("| So'rov | Top-1 foiz | Top-1 ma'no (kosinus) |")
    print("|--------|------------|-----------------------|")
    dense_values = []
    for text in noise_queries:
        top = search(text, top_k=1, document_ids=document_ids)[0]
        dense_values.append(top.dense)
        print(f"| {text} | {top.score_pct}% | {top.dense:.3f} |")
    return dense_values


def print_typo_summary(ranks):
    found = [rank for rank in ranks if rank]
    first = sum(1 for rank in found if rank == 1)
    print(f"\n- Imlo xatosi bo'lgan so'rovlar: {len(ranks)}, top-{TOP_K} da topildi: {len(found)}, birinchi natija to'g'ri: {first}")


def print_summary(ranks, relevant_dense, noise_dense):
    found = [rank for rank in ranks if rank]
    recall = len(found) / len(ranks)
    mrr = sum(1 / rank for rank in found) / len(ranks)
    top1 = sum(1 for rank in found if rank == 1) / len(ranks)
    print("\n## Xulosa\n")
    print(f"- So'rovlar: {len(ranks)}, top-{TOP_K} da to'g'ri sahifa topildi: {len(found)} (Recall@{TOP_K} = {recall:.2f})")
    print(f"- Birinchi natija to'g'ri: {top1:.2f}, MRR = {mrr:.3f}")
    print(f"- To'g'ri so'rovlarda top-1 kosinus: o'rtacha {sum(relevant_dense) / len(relevant_dense):.3f}, "
          f"eng kichigi {min(relevant_dense):.3f}")
    print(f"- Shovqin so'rovlarda top-1 kosinus: o'rtacha {sum(noise_dense) / len(noise_dense):.3f}, "
          f"eng kattasi {max(noise_dense):.3f}")
    print("- Kalibrlash: SEARCH_CALIB_LO ≈ shovqin kosinusi, SEARCH_CALIB_HI ≈ aniq moslik kosinusi.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=5, help="Har so'rov uchun nechta natija ko'rsatilsin")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows terminalida o'zbekcha/kirill harflar uchun

    if not Document.objects.filter(status=Document.READY).exists():
        print("Qidiruvga tayyor hujjat yo'q. Avval PDF yuklang va indekslanishini kuting.")
        return 1

    data = json.loads((ROOT / "scripts" / "queries.json").read_text(encoding="utf-8"))
    document_ids = find_document_ids(data.get("document"))
    print("# Qidiruv sifatini baholash")
    ranks, relevant_dense = evaluate_queries(data["queries"], document_ids, args.top)
    noise_dense = evaluate_noise(data["noise"], document_ids)
    print_summary(ranks, relevant_dense, noise_dense)
    if data.get("typos"):
        print("\n## Imlo xatosi bo'lgan so'rovlar\n")
        typo_ranks, _ = evaluate_queries(data["typos"], document_ids, args.top)
        print_typo_summary(typo_ranks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
