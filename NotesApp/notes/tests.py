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

        response = self.client.get(reverse("note_list"), {"q": "PYTHON"})
        self.assertContains(response, "Python lists")
        self.assertNotContains(response, "Shopping")

    def test_empty_search_shows_all_notes(self):
        response = self.client.get(reverse("note_list"), {"q": "  "})
        self.assertContains(response, "Python lists")

    def test_search_without_results_shows_a_message(self):
        response = self.client.get(reverse("note_list"), {"q": "zzz"})
        self.assertContains(response, "No notes found.")

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        response = self.client.post(url, {"title": "Lists", "body": "New text"})
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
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

    def test_pinned_note_comes_first(self):
        Note.objects.create(title="Newer note", body="Text")
        url = reverse("note_pin", args=[self.note.pk])

        self.client.post(url)
        notes = self.client.get(reverse("note_list")).context["notes"]
        self.assertEqual(notes[0], self.note)

        self.client.post(url)
        self.note.refresh_from_db()
        self.assertFalse(self.note.is_pinned)


@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ask_about_one_note_shows_the_answer(self):
        url = reverse("note_ask", args=[self.note.pk])
        response = self.client.post(url, {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_tags_are_saved(self):
        self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_quiz_shows_questions_and_answers(self):
        response = self.client.post(reverse("note_quiz", args=[self.note.pk]))
        self.assertContains(response, "Practice question?")
        self.assertContains(response, "Practice answer.")

    def test_quiz_shows_a_friendly_message_when_the_ai_fails(self):
        with patch("notes.views.make_quiz", side_effect=AIError("Could not make a quiz. Try again.")):
            response = self.client.post(reverse("note_quiz", args=[self.note.pk]))
        self.assertContains(response, "Could not make a quiz. Try again.")

    def test_ai_buttons_do_not_work_with_get(self):
        for name in ["note_summarize", "note_ask", "note_tags", "note_quiz"]:
            response = self.client.get(reverse(name, args=[self.note.pk]))
            self.assertEqual(response.status_code, 405)
