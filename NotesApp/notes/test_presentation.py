from unittest.mock import patch

from django.test import TestCase, override_settings

from .models import Note


@override_settings(AI_PRACTICE_MODE=True)
class PresentationTests(TestCase):
    def setUp(self):
        self.first = Note.objects.create(title="Zebra", body="shared")
        self.second = Note.objects.create(title="apple", body="shared")
        Note.objects.create(title="Apricot", body="other")

    def test_sort_preserves_search(self):
        for sort, expected in [
            ("newest", [self.second, self.first]),
            ("oldest", [self.first, self.second]),
            ("title", [self.second, self.first]),
            ("unknown", [self.second, self.first]),
        ]:
            with self.subTest(sort=sort):
                page = self.client.get("/", {"q": "SHARED", "sort": sort})
                self.assertEqual(list(page.context["notes"]), expected)
                self.assertContains(page, "2 results")

    def test_shortcuts(self):
        page = self.client.get("/")
        for href in ["/new/", "/search/", "#library", "/insights/?mode=practice"]:
            self.assertContains(page, f'href="{href}"')
        self.assertContains(page, "Practice")
        self.assertContains(page, f'href="/{self.first.pk}/#studio"')

    def test_mode_and_source(self):
        response = self.client.post("/search/", {"question": "Zebra"})
        self.assertContains(response, "Practice preview")
        self.assertContains(response, f'href="/{self.first.pk}/"')
        insights = self.client.get("/insights/?mode=practice")
        self.assertContains(insights, "AI Search")
        self.assertContains(insights, "<title>AI Insights · Smart Notes</title>")

    @override_settings(AI_PRACTICE_MODE=False)
    @patch("notes.views.study", return_value=["Try this:\n```python\n<script>bad()</script>\n```"])
    def test_escaped_code(self, study):
        response = self.client.post(f"/{self.first.pk}/study/example/")
        self.assertContains(response, "<pre")
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>bad()")
        self.assertContains(response, "Gemini live")

    def test_editor_feedback(self):
        page = self.client.post(f"/{self.first.pk}/edit/", {"title": "Draft", "body": "Revised"}, follow=True)
        self.assertContains(page, "Changes saved.")
        self.assertContains(page, "Revised")
