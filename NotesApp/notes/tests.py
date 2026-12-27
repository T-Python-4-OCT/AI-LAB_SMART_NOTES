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

    def test_search_looks_in_title_and_body(self):
        Note.objects.create(title="Django", body="A web framework.")
        for word in ["django", "FRAMEWORK"]:
            response = self.client.get(reverse("note_list"), {"q": word})
            self.assertContains(response, "Django")
            self.assertNotContains(response, "Python lists")

    def test_edit_changes_the_note(self):
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "Tuples", "body": "New"})
        self.note.refresh_from_db()
        self.assertEqual((self.note.title, self.note.body), ("Tuples", "New"))

    def test_delete_asks_first(self):
        url = reverse("note_delete", args=[self.note.pk])
        self.assertContains(self.client.get(url), "Delete this note?")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        self.client.post(url)
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
