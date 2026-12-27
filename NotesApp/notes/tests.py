from django.test import TestCase, override_settings
from django.urls import reverse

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
        edit_url = reverse("note_edit", args=[self.note.pk])
        detail_url = reverse("note_detail", args=[self.note.pk])
        detail_response = self.client.get(detail_url)
        self.assertContains(detail_response, f'href="{edit_url}"')

        response = self.client.get(edit_url)
        self.assertContains(response, "Edit note")

        response = self.client.post(
            edit_url,
            {"title": "Python lists updated", "body": "A list keeps values in order."},
        )
        self.assertRedirects(response, detail_url)

        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Python lists updated")

    def test_delete_page_does_not_delete_the_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))
        self.assertContains(response, "Python lists")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_can_delete_a_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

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

    def test_explain_shows_the_answer(self):
        response = self.client.post(reverse("note_explain", args=[self.note.pk]))
        self.assertContains(response, "Practice mode")

    def test_extract_tasks_saves_tasks_once(self):
        url = reverse("note_tasks", args=[self.note.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(self.note.tasks.count(), 1)
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "Practice task")
