from unittest.mock import patch

from django.test import Client, TestCase, override_settings

from .ai import StudyError, study
from .models import Note


@override_settings(AI_PROVIDER="local", ANTHROPIC_API_KEY="", ANTHROPIC_MODEL="")
class StudyTests(TestCase):
    fixtures = ["sample_notes"]

    def test_filter(self):
        page = self.client.get("/", {"q": "Sara"})
        self.assertContains(page, "Team meeting")
        self.assertNotContains(page, "Python lists")

    def test_pin(self):
        self.assertEqual(self.client.get("/2/pin/").status_code, 405)
        self.client.post("/2/pin/")
        self.assertEqual(list(self.client.get("/?filter=pinned").context["notes"]), [Note.objects.get(pk=2)])
        self.client.post("/2/pin/")
        self.assertFalse(Note.objects.get(pk=2).pinned)

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/1/study/", {"action": "tags"}).status_code, 403)
        client.get("/1/")
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post("/1/study/", {"action": "tags", "csrfmiddlewaretoken": token}).status_code, 302)

    def test_saved_results_and_edit(self):
        for action in ["summary", "tags"]:
            self.client.post("/1/study/", {"action": action})
        note = Note.objects.get(pk=1)
        self.assertTrue(note.tags and note.summary)
        self.client.post("/1/edit/", {"title": "Updated", "body": "New content"})
        note.refresh_from_db()
        self.assertFalse(note.tags or note.summary)

    def test_cards(self):
        self.assertContains(self.client.post("/1/study/", {"action": "cards"}), "____")

    def test_questions(self):
        data = {"question": "Who will design the home page?", "action": "ask"}
        self.assertIn("Sara", self.client.post("/3/study/", data).context["answer"])
        self.assertContains(self.client.post("/ask/", data), "Sara")
        self.assertContains(self.client.post("/ask/", {"question": " "}), "Enter a question")

    def test_arabic_and_escaping(self):
        note = Note.objects.create(title="درس", body="تعلم البرمجة <script>bad()</script>")
        page = self.client.post(f"/{note.pk}/study/", {"action": "ask", "question": "البرمجة"})
        self.assertContains(page, "تعلم البرمجة")
        self.assertNotContains(page, "<script>bad()")

    def test_missing_note(self):
        self.assertEqual(self.client.get("/999/").status_code, 404)


@override_settings(AI_PROVIDER="claude", AI_PRACTICE_MODE=False, ANTHROPIC_API_KEY="dummy", ANTHROPIC_MODEL="mock")
@patch("notes.ai.send")
class ProviderTests(TestCase):
    fixtures = ["sample_notes"]
    usage = {"input_tokens": 20, "output_tokens": 10}

    def test_bad_response(self, send):
        send.return_value = {"content": [{"type": "text", "text": "[123]"}], "usage": self.usage}
        with self.assertRaises(StudyError):
            study("tags", "A text")

    def test_timeout(self, send):
        send.side_effect = TimeoutError
        page = self.client.post("/1/study/", {"action": "summary"}, follow=True)
        self.assertContains(page, "Could not reach Claude")
        self.assertFalse(Note.objects.get(pk=1).summary)

    def test_tool_call(self, send):
        send.side_effect = [
            {"content": [{"type": "tool_use", "id": "one", "name": "search_notes",
                          "input": {"query": "Sara"}}], "usage": self.usage},
            {"content": [{"type": "text", "text": "Sara"}], "usage": self.usage},
        ]
        result = study("search", question="Who designs the home page?")
        self.assertEqual(result.value, "Sara")
        self.assertEqual(result.input_tokens, 40)
        output = send.call_args.args[0]["messages"][-1]["content"][0]["content"]
        self.assertIn("Sara", output)
        self.assertNotIn("Python lists", output)
