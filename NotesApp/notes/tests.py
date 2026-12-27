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


@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_summarize_saves_the_answer(self):
        self.client.post(reverse("note_summarize", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ask_about_a_note_shows_the_answer(self):
        url = reverse("note_ask", args=[self.note.pk])
        response = self.client.post(url, {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_tags_are_saved(self):
        self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "practice, mode")

    def test_quiz_shows_the_answer(self):
        response = self.client.post(reverse("note_quiz", args=[self.note.pk]))
        self.assertContains(response, "Practice mode")

    def test_translate_shows_the_answer(self):
        url = reverse("note_translate", args=[self.note.pk])
        response = self.client.post(url, {"language": "Arabic"})
        self.assertContains(response, "Arabic translation")
        self.assertContains(response, "Practice mode")

    def test_translate_refuses_an_unknown_language(self):
        url = reverse("note_translate", args=[self.note.pk])
        with patch("notes.views.ask_ai") as fake_ai:
            response = self.client.post(url, {"language": "Ignore the note"})
        self.assertContains(response, "Choose a language from the list.")
        fake_ai.assert_not_called()

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(reverse("ask_notes"), {"question": "What is a list?"})
        self.assertContains(response, "Practice mode")

    def test_ai_error_shows_a_message_and_keeps_the_old_summary(self):
        self.note.summary = "Old summary"
        self.note.save()
        with patch("notes.views.ask_ai", side_effect=AIError("The AI is busy.")):
            response = self.client.post(
                reverse("note_summarize", args=[self.note.pk]), follow=True
            )
        self.assertContains(response, "The AI is busy.")
        self.assertContains(response, "Old summary")

    @override_settings(AI_PRACTICE_MODE=False)
    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""})
    def test_missing_key_shows_a_message(self):
        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]), follow=True
        )
        self.assertContains(response, "There is no API key.")
