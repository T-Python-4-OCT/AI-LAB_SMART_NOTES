import json
from io import StringIO
from unittest.mock import patch
from urllib.error import HTTPError

from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from .ai import StudyError, study
from .models import Note


class DeleteTests(TestCase):
    fixtures = ["sample_notes"]

    def test_get_only_confirms(self):
        self.assertContains(self.client.get("/1/delete/"), "Delete this note?")
        self.assertTrue(Note.objects.filter(pk=1).exists())
        self.assertEqual(self.client.delete("/1/delete/").status_code, 405)

    def test_post_deletes_only_selected_note_with_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/1/delete/").status_code, 403)
        client.get("/1/delete/")
        response = client.post("/1/delete/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
        self.assertRedirects(response, "/")
        self.assertFalse(Note.objects.filter(pk=1).exists())
        self.assertEqual(Note.objects.count(), 2)
        self.assertEqual(client.get("/1/delete/").status_code, 404)


@override_settings(AI_PROVIDER="gemini", GEMINI_API_KEY="dummy", AI_PRACTICE_MODE=False)
@patch("notes.ai.urlopen")
class GeminiTests(TestCase):
    fixtures = ["sample_notes"]

    def test_structured_tags(self, send):
        send.return_value.__enter__.return_value = StringIO(
            '{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"[\\"Django\\"]"}]}}],'
            '"usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":4}}'
        )
        result = study("tags", "Django models")
        self.assertEqual((result.source, result.value, result.input_tokens), ("Gemini", ["Django"], 20))
        self.assertNotIn("dummy", send.call_args.args[0].full_url)

    def test_wrong_key_and_rate_limit(self, send):
        for code in (400, 403, 429):
            send.side_effect = HTTPError("test", code, "error", {}, None)
            with self.assertRaises(StudyError):
                study("cards", "Python lists")

    def test_flashcards_limits(self, send):
        with self.assertRaises(StudyError):
            study("cards", "A" * 16001)
        send.assert_not_called()
        send.return_value.__enter__.return_value = StringIO('{"candidates":[]}')
        with self.assertRaises(StudyError):
            study("cards", "A")

    @override_settings(AI_PRACTICE_MODE=True)
    def test_course_questions_offline(self, send):
        output = StringIO()
        call_command("check_ai", stdout=output)
        self.assertIn("4/4", output.getvalue())
        self.assertNotIn("KeyError", output.getvalue().split("20 March.")[1].split("Which dictionary")[0])
        for note in Note.objects.all():
            self.assertTrue(study("cards", note.body).value)
        send.assert_not_called()

    def test_gemini_study_flow(self, send):
        def response(text):
            return StringIO(json.dumps({
                "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]
            }))

        send.return_value.__enter__.side_effect = [
            response("School website plans"),
            response('["School", "Django"]'),
            response("Sara"),
            response('[{"question":"Designer?","answer":"Sara"}]'),
            response("Sara from the meeting note"),
        ]
        for action in ("summary", "tags", "ask", "cards"):
            page = self.client.post("/3/study/", {"action": action, "question": "Who designs the site?"}, follow=True)
            self.assertEqual(page.status_code, 200)
            if action == "ask":
                self.assertEqual(page.context["answer"], "Sara")
            if action == "cards":
                self.assertEqual(page.context["cards"][0]["answer"], "Sara")
        note = Note.objects.get(pk=3)
        self.assertEqual((note.summary, note.summary_source), ("School website plans", "Gemini"))
        self.assertEqual(note.tags, ["School", "Django"])
        page = self.client.post("/ask/", {"question": "Who will design the home page?"})
        self.assertContains(page, "Sara from the meeting note")
        request = send.call_args.args[0]
        self.assertIn("Sara", request.data.decode())
        self.assertNotIn("Python lists", request.data.decode())
        self.assertEqual(request.get_header("X-goog-api-key"), "dummy")
        self.assertEqual(send.call_count, 5)

    def test_timeout_keeps_saved_summary(self, send):
        Note.objects.filter(pk=1).update(summary="Existing summary")
        send.side_effect = TimeoutError
        page = self.client.post("/1/study/", {"action": "summary"}, follow=True)
        self.assertContains(page, "Could not reach Gemini")
        self.assertEqual(Note.objects.get(pk=1).summary, "Existing summary")

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key(self, send):
        with self.assertRaises(StudyError):
            study("summary", "Short note")
        send.assert_not_called()

    def test_unknown_question_is_local(self, send):
        result = study("search", question="How much does the website cost?")
        self.assertEqual(result.source, "Local")
        self.assertIn("do not say", result.value)
        send.assert_not_called()
