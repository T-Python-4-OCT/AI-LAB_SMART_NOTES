from unittest.mock import patch

import httpx2
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from google import genai
from google.genai import types

from . import ai
from .models import Note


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

    def test_search_looks_in_title_and_body(self):
        Note.objects.create(title="Django", body="A web framework.")
        for word in ["django", "FRAMEWORK"]:
            response = self.client.get(reverse("note_list"), {"q": word})
            self.assertContains(response, "Django")
            self.assertNotContains(response, "Python lists")

    def test_edit_changes_the_note_and_removes_the_old_summary(self):
        self.note.summary = "Old summary"
        self.note.save()
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "Tuples", "body": "New"})
        self.note.refresh_from_db()
        self.assertEqual((self.note.title, self.note.body, self.note.summary), ("Tuples", "New", ""))

    def test_delete_asks_first(self):
        url = reverse("note_delete", args=[self.note.pk])
        self.assertContains(self.client.get(url), "Delete this note?")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        self.client.post(url)
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())


class AIPageTests(TestCase):
    """The pages, with a pretend answer in place of the real AI."""

    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="Lists keep order.")
        self.other = Note.objects.create(title="School website", body="Sara designs it.")

    def test_summary_is_saved(self):
        with patch("notes.ai._call_gemini", return_value="Short version"):
            response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        self.assertContains(response, "Short version")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Short version")

    def test_tags_are_cleaned_and_saved(self):
        reply = ai.TagsReply(tags=["#Python", "python", " ", "lists"])
        with patch("notes.ai._call_gemini", return_value=reply):
            self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, ["python", "lists"])

    def test_ask_one_note(self):
        with patch("notes.ai._call_gemini", return_value="Yes, they do."):
            response = self.client.post(reverse("note_ask", args=[self.note.pk]), {"question": "Order?"})
        self.assertContains(response, "Yes, they do.")

    def test_ask_all_notes_links_only_real_sources(self):
        reply = ai.NotesReply(answer="Sara", source_note_ids=[self.other.pk, 9999])
        with patch("notes.ai._call_gemini", return_value=reply) as call:
            response = self.client.post(reverse("ask_notes"), {"question": "Who designs it?"})
        self.assertIn("Lists keep order.", call.call_args.args[0])
        self.assertIn("Sara designs it.", call.call_args.args[0])
        self.assertEqual(response.context["sources"], [self.other])

    def test_idea_can_be_mixed_and_saved(self):
        reply = ai.IdeaReply(title="List the team", connection="C", idea="I", first_step="F")
        with patch("notes.ai._call_gemini", return_value=reply):
            response = self.client.post(
                reverse("idea_mixer"), {"first": self.note.pk, "second": self.other.pk}
            )
        self.assertContains(response, "List the team")
        saved = {"title": response.context["save_title"], "body": response.context["save_body"]}
        self.client.post(reverse("note_create"), saved)
        self.assertTrue(Note.objects.filter(title="List the team").exists())

    def test_idea_mixer_needs_two_different_notes(self):
        with patch("notes.ai._call_gemini") as call:
            response = self.client.post(
                reverse("idea_mixer"), {"first": self.note.pk, "second": self.note.pk}
            )
        self.assertContains(response, "Choose two different notes.")
        call.assert_not_called()

    def test_every_ai_page_shows_a_friendly_error(self):
        pages = [
            (reverse("note_summarize", args=[self.note.pk]), {}),
            (reverse("note_tags", args=[self.note.pk]), {}),
            (reverse("note_ask", args=[self.note.pk]), {"question": "Why?"}),
            (reverse("ask_notes"), {"question": "Why?"}),
            (reverse("idea_mixer"), {"first": self.note.pk, "second": self.other.pk}),
        ]
        for url, data in pages:
            with self.subTest(url=url), patch("notes.ai._call_gemini", side_effect=ai.AIError("AI is resting")):
                self.assertContains(self.client.post(url, data, follow=True), "AI is resting")


@override_settings(GEMINI_API_KEY="test")
class GeminiCallTests(SimpleTestCase):
    """The real SDK, talking to a pretend server."""

    def call(self, status=200, text="Hello", finish="STOP", reply_type=None, network_error=None,
             error_text="secret details", blocked=False):
        def server(request):
            if network_error:
                raise network_error("failed", request=request)
            if status != 200:
                return httpx2.Response(status, json={"error": {"code": status, "message": error_text}})
            if blocked:
                return httpx2.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}})
            return httpx2.Response(200, json={"candidates": [
                {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}
            ]})

        client = genai.Client(api_key="test", http_options=types.HttpOptions(
            httpx_client=httpx2.Client(transport=httpx2.MockTransport(server)),
        ))
        with patch("notes.ai.genai.Client", return_value=client):
            return ai._call_gemini("Hi", reply_type)

    def test_good_replies(self):
        self.assertEqual(self.call(), "Hello")
        self.assertEqual(self.call(text='{"tags": ["a"]}', reply_type=ai.TagsReply).tags, ["a"])

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key(self):
        with self.assertRaisesMessage(ai.AIError, "GEMINI_API_KEY"):
            ai._call_gemini("Hi")

    def test_problems_become_friendly_errors(self):
        problems = [
            ({"status": 403}, "key"),
            ({"status": 400, "error_text": "API key not valid."}, "key"),
            ({"status": 400}, "could not process"),
            ({"status": 429}, "free AI limit"),
            ({"status": 503}, "busy"),
            ({"network_error": httpx2.ConnectError}, "internet"),
            ({"network_error": httpx2.ReadTimeout}, "too long"),
            ({"blocked": True}, "declined"),
            ({"finish": "SAFETY"}, "declined"),
            ({"finish": "MAX_TOKENS"}, "did not finish"),
            ({"text": ""}, "empty"),
            ({"text": '{"tags": [', "reply_type": ai.TagsReply}, "could not read"),
        ]
        for problem, expected in problems:
            with self.subTest(problem=problem):
                with self.assertRaises(ai.AIError) as caught:
                    self.call(**problem)
                self.assertIn(expected, str(caught.exception))
                self.assertNotIn("secret details", str(caught.exception))
