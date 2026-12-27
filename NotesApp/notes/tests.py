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
        response = self.client.post(
            reverse("note_edit", args=[self.note.pk]),
            {"title": "Updated title", "body": "Updated body."},
        )

        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated title")
        self.assertEqual(self.note.body, "Updated body.")
        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk]),
        )

    def test_delete_get_does_not_delete_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))

        self.assertTemplateUsed(response, "notes/note_confirm_delete.html")
        self.assertContains(response, self.note.title)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_post_deletes_note(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))

        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        self.assertRedirects(response, reverse("note_list"))

    def test_search_finds_title_or_body_and_excludes_unrelated(self):
        title_match = Note.objects.create(
            title="Python lists",
            body="Basic collection examples.",
        )
        body_match = Note.objects.create(
            title="Data structures",
            body="Dictionaries store key-value pairs.",
        )
        unrelated = Note.objects.create(
            title="Cooking",
            body="Vegetable recipes.",
        )

        for query, expected_note in (
            ("Python", title_match),
            ("Dictionaries", body_match),
        ):
            with self.subTest(query=query):
                response = self.client.get(
                    reverse("note_list"),
                    {"q": query},
                )
                found_notes = set(response.context["notes"])

                self.assertIn(expected_note, found_notes)
                self.assertNotIn(unrelated, found_notes)

@override_settings(AI_PRACTICE_MODE=True)
class AIFeatureTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(
            title="Python lists",
            body="A list keeps items in order."
        )

    def test_summarize_saves_the_answer(self):
        self.client.post(
            reverse("note_summarize", args=[self.note.pk])
        )
        self.note.refresh_from_db()
        self.assertIn("Practice mode", self.note.summary)

    def test_ask_all_notes_shows_the_answer(self):
        response = self.client.post(
            reverse("ask_notes"),
            {"question": "What is a list?"}
        )
        self.assertContains(response, "Practice mode")