from types import SimpleNamespace
from unittest.mock import patch

import anthropic
import httpx2 as httpx
from django.test import TestCase, override_settings
from django.urls import reverse

from .ai import AIError, ask_all_notes, ask_ai, search_notes, suggest_tags
from .models import Note


@override_settings(AI_PRACTICE_MODE=True)
class NoteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_search_matches_title_and_body(self):
        response = self.client.get(reverse("note_list"), {"q": "list"})
        self.assertContains(response, "Python lists")

    def test_edit_updates_existing_note(self):
        response = self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "Updated", "body": "Changed body"})
        self.assertEqual(response.status_code, 302)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated")

    def test_summarize_saves_practice_result(self):
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.assertEqual(response.status_code, 302)
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_tag_saves_practice_result(self):
        response = self.client.post(reverse("note_tag", args=[self.note.pk]))
        self.assertEqual(response.status_code, 302)
        self.note.refresh_from_db()
        self.assertTrue(self.note.tags)

    def test_explain_and_ask_return_answers(self):
        explain = self.client.post(reverse("note_explain", args=[self.note.pk]))
        ask = self.client.post(reverse("note_ask", args=[self.note.pk]), {"question": "What is this about?"})
        self.assertContains(explain, "Practice mode")
        self.assertContains(ask, "نتيجة البحث المحلي")

    def test_ask_all_notes_page(self):
        Note.objects.create(
            title="Team meeting",
            body="Sara will design the home page. The first version must be ready on 20 March.",
        )
        response = self.client.post(reverse("ask_notes"), {"question": "من سيصمم الصفحة الرئيسية لموقع المدرسة؟"})
        self.assertContains(response, "Sara")

    def test_practice_question_says_when_the_note_has_no_answer(self):
        response = self.client.post(
            reverse("ask_notes"),
            {"question": "كم تكلفة الموقع؟"},
        )
        self.assertContains(response, "الملاحظات لا تذكر تكلفة الموقع")

    def test_search_tool_returns_matching_notes(self):
        self.assertIn("Python lists", search_notes("order"))
        self.assertIn("No notes found", search_notes("zzz"))

    def test_structured_tag_provider_path(self):
        client = SimpleNamespace(
            messages=SimpleNamespace(
                parse=lambda **kwargs: SimpleNamespace(
                    stop_reason="end_turn",
                    parsed_output=SimpleNamespace(tags=["django", "study"]),
                )
            )
        )
        with override_settings(AI_PRACTICE_MODE=False), patch("notes.ai.anthropic.Anthropic", return_value=client):
            self.assertEqual(suggest_tags("Django study note"), ["django", "study"])

    def test_wrong_api_key_becomes_friendly_error(self):
        response = httpx.Response(401, request=httpx.Request("POST", "https://api.anthropic.com"))
        auth_error = anthropic.AuthenticationError("bad key", response=response, body={})
        with override_settings(AI_PRACTICE_MODE=False), patch("notes.ai.anthropic.Anthropic", side_effect=auth_error):
            with self.assertRaisesMessage(AIError, "مفتاح خدمة الذكاء الاصطناعي غير صحيح"):
                ask_ai("test")

    def test_provider_search_uses_limited_tool_runner(self):
        response = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Sara")])
        runner = SimpleNamespace(until_done=lambda: response)
        client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(tool_runner=lambda **kwargs: runner)))
        with override_settings(AI_PRACTICE_MODE=False), patch("notes.ai.anthropic.Anthropic", return_value=client):
            self.assertEqual(ask_all_notes("Who designs the home page?"), "Sara")

    def test_get_delete_page_does_not_delete_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_post_delete_removes_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_page_escapes_note_title(self):
        note = Note.objects.create(title="<b>Test</b>", body="Body")
        response = self.client.get(reverse("note_delete", args=[note.pk]))
        self.assertContains(response, "&lt;b&gt;Test&lt;/b&gt;")


@override_settings(AI_PRACTICE_MODE=True)
class CourseSampleSearchTests(TestCase):
    fixtures = ["sample_notes"]

    def test_course_search_examples(self):
        self.assertEqual(self.client.get(reverse("note_list"), {"q": "python"}).context["notes"].count(), 2)
        self.assertEqual(self.client.get(reverse("note_list"), {"q": "django"}).context["notes"].count(), 2)
        self.assertEqual(self.client.get(reverse("note_list"), {"q": "sara"}).context["notes"].count(), 1)
        self.assertEqual(self.client.get(reverse("note_list"), {"q": "zzz"}).context["notes"].count(), 0)
        self.assertEqual(self.client.get(reverse("note_list")).context["notes"].count(), 3)
