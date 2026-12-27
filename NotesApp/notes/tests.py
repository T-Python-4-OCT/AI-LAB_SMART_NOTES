from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .ai import AIError, search_notes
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

    def test_can_edit_a_note(self):
        detail_url = reverse("note_detail", args=[self.note.pk])
        edit_url = reverse("note_edit", args=[self.note.pk])
        self.assertContains(self.client.get(detail_url), edit_url)
        self.assertContains(self.client.get(edit_url), "Edit note")

        response = self.client.post(
            edit_url,
            {"title": "Updated title", "body": "Updated body."},
        )

        self.assertRedirects(response, detail_url)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated title")
        self.assertEqual(self.note.body, "Updated body.")
        self.assertEqual(Note.objects.count(), 1)

    def test_get_delete_page_does_not_delete_the_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Are you sure")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_post_deletes_the_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    @override_settings(AI_PRACTICE_MODE=True)
    def test_ask_about_a_note_shows_the_answer(self):
        response = self.client.post(
            reverse("note_ask", args=[self.note.pk]), {"question": "What is a list?"}
        )
        self.assertContains(response, "What is a list?")
        self.assertContains(response, "Practice mode")

    @override_settings(AI_PRACTICE_MODE=True)
    def test_suggest_tags_saves_the_tags(self):
        self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")


@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_translate_shows_the_translation(self):
        response = self.client.post(
            reverse("note_translate", args=[self.note.pk]), {"language": "Arabic"}
        )
        self.assertContains(response, "AI translation (Arabic)")
        self.assertContains(response, "Practice mode")

    def test_translate_refuses_an_unknown_language(self):
        response = self.client.post(
            reverse("note_translate", args=[self.note.pk]), {"language": "Klingon"}
        )
        self.assertContains(response, "Choose a language from the list.")
        self.assertNotContains(response, "AI translation")

    @patch("notes.views.ask_ai", side_effect=AIError("AI problem"))
    def test_ai_error_shows_a_message(self, fake_ask_ai):
        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]), follow=True
        )
        self.assertContains(response, "AI problem")

    def test_search_notes_finds_only_matching_notes(self):
        Note.objects.create(title="Shopping", body="Milk and bread.")
        result = search_notes("milk")
        self.assertIn("Shopping", result)
        self.assertNotIn("Python lists", result)
