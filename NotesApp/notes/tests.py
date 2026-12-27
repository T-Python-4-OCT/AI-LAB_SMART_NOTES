import os
from types import SimpleNamespace
from unittest import mock

import anthropic
import httpx2
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Note

REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def api_error(error_class, status):
    """Build an SDK error like the one the AI service would send."""
    return error_class("error", response=httpx2.Response(status, request=REQUEST), body=None)


def fake_reply(text, stop_reason="end_turn"):
    """Build an object shaped like an AI response."""
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])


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

    def test_can_edit_a_note(self):
        self.client.post(
            reverse("note_edit", args=[self.note.pk]),
            {"title": "Lists", "body": "New text"},
        )
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Lists")
        self.assertEqual(self.note.body, "New text")

    def test_delete_page_asks_first(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Python lists")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_can_delete_a_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Buy milk and bread.")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

        response = self.client.get(reverse("note_list"), {"q": "python"})
        self.assertContains(response, "Python lists")

    def test_search_with_no_match_says_no_notes_found(self):
        response = self.client.get(reverse("note_list"), {"q": "zzz"})
        self.assertContains(response, "No notes found.")


# These tests never call the real AI: they replace the SDK client with a mock.
@override_settings(AI_PRACTICE_MODE=False)
@mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"})
class AIErrorTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")
        self.url = reverse("note_summarize", args=[self.note.pk])

    def summarize_with(self, **create):
        with mock.patch("notes.ai.anthropic.Anthropic") as client_class:
            client_class.return_value.messages.create = mock.Mock(**create)
            return self.client.post(self.url, follow=True)

    def assert_friendly(self, response, sentence):
        self.assertContains(response, sentence)
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "")

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            response = self.client.post(self.url, follow=True)
        self.assert_friendly(response, "No API key found.")

    def test_wrong_key(self):
        response = self.summarize_with(side_effect=api_error(anthropic.AuthenticationError, 401))
        self.assert_friendly(response, "The API key is not correct.")

    def test_rate_limit(self):
        response = self.summarize_with(side_effect=api_error(anthropic.RateLimitError, 429))
        self.assert_friendly(response, "Too many requests.")

    def test_server_problem(self):
        response = self.summarize_with(side_effect=api_error(anthropic.InternalServerError, 500))
        self.assert_friendly(response, "The AI service has a problem.")

    def test_no_internet(self):
        response = self.summarize_with(side_effect=anthropic.APIConnectionError(request=REQUEST))
        self.assert_friendly(response, "Cannot reach the AI service.")

    def test_unfinished_answer(self):
        response = self.summarize_with(return_value=fake_reply("Half an", stop_reason="max_tokens"))
        self.assert_friendly(response, "The AI did not finish its answer.")

    def test_empty_answer(self):
        response = self.summarize_with(return_value=fake_reply("   "))
        self.assert_friendly(response, "The AI sent an empty answer.")

    def test_good_answer_is_saved(self):
        response = self.summarize_with(return_value=fake_reply("Lists keep order."))
        self.assertContains(response, "Lists keep order.")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Lists keep order.")
