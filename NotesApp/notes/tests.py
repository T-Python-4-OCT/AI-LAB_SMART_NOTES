from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .ai import AIError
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

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        self.client.post(url, {"title": "Lists", "body": "New text"})
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Lists")

    def test_delete_page_asks_first(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Python lists")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_can_delete_a_note(self):
        self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())


# These tests never call the real AI, so they are free and fast.
@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_summarize_needs_post(self):
        response = self.client.get(reverse("note_summarize", args=[self.note.pk]))
        self.assertEqual(response.status_code, 405)

    def test_ask_shows_the_answer(self):
        response = self.client.post(reverse("note_ask", args=[self.note.pk]), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_tags_are_saved(self):
        self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")

    @patch("notes.views.ask_ai", side_effect=AIError("The AI service has a problem."))
    def test_an_ai_error_shows_a_message(self, fake_ask_ai):
        response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        self.assertContains(response, "The AI service has a problem.")

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_translate_saves_the_translation(self):
        self.client.post(reverse("note_translate", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.translation)

    def test_translate_needs_post(self):
        response = self.client.get(reverse("note_translate", args=[self.note.pk]))
        self.assertEqual(response.status_code, 405)

    @patch("notes.views.ask_ai", side_effect=AIError("Cannot reach the AI service."))
    def test_translate_error_shows_a_message(self, fake_ask_ai):
        response = self.client.post(reverse("note_translate", args=[self.note.pk]), follow=True)
        self.assertContains(response, "Cannot reach the AI service.")
        self.note.refresh_from_db()
        self.assertEqual(self.note.translation, "")
