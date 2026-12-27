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

    def test_can_edit_a_note(self):
        detail_url = reverse("note_detail", args=[self.note.pk])
        edit_url = reverse("note_edit", args=[self.note.pk])
        detail_response = self.client.get(detail_url)
        self.assertContains(detail_response, f'href="{edit_url}">Edit</a>')

        edit_response = self.client.get(edit_url)
        self.assertContains(edit_response, 'value="Python lists"')
        self.assertContains(edit_response, "A list keeps items in order.")

        response = self.client.post(
            edit_url,
            {"title": "Updated title", "body": "Updated body."},
        )
        self.note.refresh_from_db()
        self.assertRedirects(response, detail_url)
        self.assertEqual(self.note.title, "Updated title")
        self.assertEqual(self.note.body, "Updated body.")

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")
        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

        response = self.client.get(reverse("note_list"), {"q": "python"})
        self.assertContains(response, "Python lists")
        self.assertNotContains(response, "Shopping")

    def test_get_delete_page_does_not_delete_the_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Are you sure you want to delete")
        self.assertContains(response, f'href="{reverse("note_detail", args=[self.note.pk])}">Cancel</a>')
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_post_deletes_the_note_and_redirects_to_list(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))

        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    @override_settings(AI_PRACTICE_MODE=True)
    def test_can_summarize_a_note(self):
        url = reverse("note_summarize", args=[self.note.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)

        response = self.client.post(url)
        self.note.refresh_from_db()

        self.assertEqual(
            self.note.summary,
            "Practice mode: the AI answer will appear here."
        )
        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

    @patch("notes.views.ask_ai")
    def test_ai_error_keeps_old_summary(self, mock_ask_ai):
        self.note.summary = "Old summary"
        self.note.save()

        mock_ask_ai.side_effect = AIError(
            "Cannot reach Ollama. Make sure it is running."
        )

        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]),
            follow=True,
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.summary, "Old summary")

        self.assertContains(
            response,
            "Cannot reach Ollama. Make sure it is running."
        )

    @override_settings(AI_PRACTICE_MODE=True)
    def test_can_ask_about_a_note(self):
        url = reverse("note_ask", args=[self.note.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)

        response = self.client.post(
            url,
            {"question": "What is a list?"},
        )

        self.assertContains(response, "What is a list?")
        self.assertContains(
            response,
            "Practice mode: the AI answer will appear here."
        )

    @override_settings(AI_PRACTICE_MODE=True)
    def test_can_suggest_tags(self):
        url = reverse("note_tags", args=[self.note.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)

        response = self.client.post(url)
        self.note.refresh_from_db()

        self.assertEqual(self.note.tags, "practice, mode")

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

    @override_settings(AI_PRACTICE_MODE=True)
    def test_can_ask_all_notes(self):
        url = reverse("ask_notes")

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            url,
            {"question": "What is a list?"},
        )

        self.assertContains(response, "What is a list?")
        self.assertContains(
            response,
            "Practice mode: the AI answer will appear here."
        )