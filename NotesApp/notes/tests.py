from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .ai import MAX_QUIZ_LENGTH, AIError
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
        Note.objects.create(title="Meeting", body="Sara will design the home page.")
        by_title = self.client.get(reverse("note_list"), {"q": "python"})
        self.assertContains(by_title, "Python lists")
        self.assertNotContains(by_title, "Meeting")
        by_body = self.client.get(reverse("note_list"), {"q": "sara"})
        self.assertContains(by_body, "Meeting")
        self.assertNotContains(by_body, "Python lists")
        nothing = self.client.get(reverse("note_list"), {"q": "pizza"})
        self.assertContains(nothing, "No notes found.")

    def test_can_edit_a_note(self):
        url = reverse("note_edit", args=[self.note.pk])
        self.assertContains(self.client.get(url), "Edit note")
        response = self.client.post(url, {"title": "New title", "body": "New body"})
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "New title")

    def test_delete_page_asks_first(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Do you want to delete")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_can_delete_a_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())


@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ai_error_shows_a_message_and_keeps_the_old_summary(self):
        self.note.summary = "Old summary"
        self.note.save()
        with patch("notes.views.ask_ai", side_effect=AIError("Try again later.")):
            response = self.client.post(
                reverse("note_summarize", args=[self.note.pk]), follow=True
            )
        self.assertContains(response, "Try again later.")
        self.assertContains(response, "Old summary")

    def test_ask_about_a_note_shows_the_answer(self):
        response = self.client.post(
            reverse("note_ask", args=[self.note.pk]), {"question": "What is a list?"}
        )
        self.assertContains(response, "What is a list?")
        self.assertContains(response, "Practice mode")

    def test_suggest_tags_saves_the_tags(self):
        self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_quiz_shows_the_answer(self):
        response = self.client.post(reverse("note_quiz", args=[self.note.pk]))
        self.assertContains(response, "Practice mode")

    def test_quiz_refuses_a_very_long_note(self):
        self.note.body = "a" * (MAX_QUIZ_LENGTH + 1)
        self.note.save()
        response = self.client.post(reverse("note_quiz", args=[self.note.pk]))
        self.assertContains(response, "too long for a quiz")
