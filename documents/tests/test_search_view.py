from django.urls import reverse

from documents.models import Document
from documents.tests.test_search import EXACT, SearchTestCase, add_document


class SearchViewTest(SearchTestCase):
    def test_too_short_query_gives_400(self):
        response = self.client.get(reverse("documents:search"), {"q": "a"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_no_ready_documents_gives_message(self):
        data = self.client.get(reverse("documents:search"), {"q": "ish haqi"}).json()
        self.assertEqual(data["results"], [])
        self.assertIn("tayyor hujjat yo'q", data["message"])

    def test_returns_all_fields(self):
        add_document("kitob", [(7, "ish haqi hisoblash", EXACT)])
        data = self.client.get(reverse("documents:search"), {"q": "ish haqi"}).json()
        result = data["results"][0]
        self.assertEqual(
            set(result), {"document_id", "title", "page", "snippet", "score_pct", "dense", "lexical"}
        )
        self.assertEqual((result["title"], result["page"]), ("kitob", 7))
        self.assertIn("took_ms", data)

    def test_docs_parameter_limits_search(self):
        first = add_document("birinchi", [(1, "matn bir", EXACT)])
        add_document("ikkinchi", [(1, "matn ikki", EXACT)])
        data = self.client.get(reverse("documents:search"), {"q": "matn", "docs": str(first.id)}).json()
        self.assertEqual([r["title"] for r in data["results"]], ["birinchi"])

    def test_post_is_not_allowed(self):
        self.assertEqual(self.client.post(reverse("documents:search")).status_code, 405)

    def test_typo_is_corrected_and_reported(self):
        add_document("kitob", [(1, "ish haqi hisoblash tartibi", EXACT), (2, "ish haqi maosh tartibi", EXACT)])
        data = self.client.get(reverse("documents:search"), {"q": "ish xaqqi"}).json()
        self.assertEqual(data["corrected_query"], "ish haqi")
        self.assertTrue(data["results"])

    def test_no_correction_gives_null(self):
        add_document("kitob", [(1, "ish haqi hisoblash", EXACT)])
        data = self.client.get(reverse("documents:search"), {"q": "ish haqi"}).json()
        self.assertIsNone(data["corrected_query"])
