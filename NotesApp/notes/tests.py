from django.test import TestCase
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
