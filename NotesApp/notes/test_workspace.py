from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Note


@override_settings(AI_PRACTICE_MODE=True)
class WorkspaceTests(TestCase):
    def test_navigation_and_empty_states(self):
        home = self.client.get("/")
        for page in ("note_list", "ai_search", "insights", "note_create"):
            url = reverse(page)
            self.assertContains(home, url)
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(home, "No notes found.")
        self.assertContains(self.client.get("/search/"), "library is empty")

    def test_library(self):
        note = Note.objects.create(title="A", body="Chalk", summary="B", tags="home, art")
        response = self.client.get("/", {"q": "chalk"})
        self.assertContains(response, "<span>home</span>")
        self.assertEqual(response.context["tagged"], 1)
        self.assertEqual(response.context["summarized"], 1)
        self.assertContains(response, reverse("note_detail", args=[note.pk]))
        self.assertContains(self.client.get("/", {"q": "else"}), "0 results")

    def test_search_without_js(self):
        Note.objects.create(title="Python", body="Study")
        self.assertContains(self.client.post("/search/", {"example": "What is Python?"}), "Study")
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/search/", {"question": "Python"}).status_code, 403)

    def test_invalid_editor(self):
        response = self.client.post("/new/", {"title": "", "body": "Keep this draft"})
        self.assertContains(response, "Keep this draft")
        self.assertFalse(Note.objects.exists())
