from unittest.mock import patch

from django.test import Client, TestCase, override_settings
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



class NoteEditTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Original", body="Original text")
        self.edit_url = reverse("note_edit", args=[self.note.pk])
        self.detail_url = reverse("note_detail", args=[self.note.pk])
        self.changes = {"title": "Updated", "body": "Updated text"}

    def test_detail_links_to_edit(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, f'<a href="{self.edit_url}">Edit</a>', html=True)

    def test_edit_form_is_prefilled(self):
        response = self.client.get(self.edit_url)
        self.assertContains(response, "<h1>Edit note</h1>")
        form = response.context["form"]
        self.assertEqual(form["title"].value(), self.note.title)
        self.assertEqual(form["body"].value(), self.note.body)

    def test_edit_updates_existing_note_and_redirects(self):
        response = self.client.post(self.edit_url, self.changes)
        self.assertRedirects(response, self.detail_url)
        self.assertEqual(Note.objects.count(), 1)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, self.changes["title"])
        self.assertEqual(self.note.body, self.changes["body"])

    def test_invalid_edit_preserves_original_note(self):
        response = self.client.post(self.edit_url, {"title": "", "body": "Changed"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("title", response.context["form"].errors)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Original")
        self.assertEqual(self.note.body, "Original text")

    def test_missing_note_returns_404(self):
        self.note.delete()
        self.assertEqual(self.client.get(self.edit_url).status_code, 404)
        self.assertEqual(self.client.post(self.edit_url, self.changes).status_code, 404)

    def test_edit_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.edit_url)
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        response = client.post(self.edit_url, self.changes)
        self.assertEqual(response.status_code, 403)
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Original")


class NoteDeleteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Draft", body="Draft text")
        self.delete_url = reverse("note_delete", args=[self.note.pk])
        self.detail_url = reverse("note_detail", args=[self.note.pk])

    def test_detail_links_to_delete(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, f'<a href="{self.delete_url}">Delete</a>', html=True)

    def test_get_confirms_without_deleting(self):
        response = self.client.get(self.delete_url)
        self.assertTemplateUsed(response, "notes/note_confirm_delete.html")
        self.assertContains(response, self.note.title)
        self.assertContains(response, '<form method="post">')
        self.assertContains(response, f'<a href="{self.detail_url}">Cancel</a>', html=True)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_delete_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.delete_url)
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        response = client.post(self.delete_url)
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_valid_post_deletes_only_selected_note_and_redirects(self):
        other = Note.objects.create(title="Keep", body="Keep this text")
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.delete_url)
        response = client.post(
            self.delete_url, {"csrfmiddlewaretoken": page.context["csrf_token"]}
        )
        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        self.assertTrue(Note.objects.filter(pk=other.pk).exists())

    def test_missing_note_returns_404(self):
        self.note.delete()
        self.assertEqual(self.client.get(self.delete_url).status_code, 404)
        self.assertEqual(self.client.post(self.delete_url).status_code, 404)

    def test_unsupported_methods_do_not_delete(self):
        for method in ("PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
            with self.subTest(method=method):
                response = self.client.generic(method, self.delete_url)
                self.assertEqual(response.status_code, 405)
                self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())


@override_settings(AI_PRACTICE_MODE=True)
class NoteSummarizeTests(TestCase):

    @patch("notes.views.summarize_note")
    def test_summarize_error_keeps_old_summary(self, mock_summarize):
        self.note.summary = "Old summary."
        self.note.save()

        mock_summarize.side_effect = AIError("AI service unavailable.")

        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]),
            follow=True
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.summary, "Old summary.")
        self.assertContains(response, "AI service unavailable.")
        self.assertEqual(response.status_code, 200)

    def setUp(self):
        self.note = Note.objects.create(
            title="Python",
            body="Python is a programming language."
        )

    def test_summarize_saves_summary(self):
        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk])
        )

        self.note.refresh_from_db()

        self.assertEqual(
            self.note.summary,
            "This is a practice summary."
        )

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

    def test_summarize_rejects_get(self):
        response = self.client.get(
            reverse("note_summarize", args=[self.note.pk])
        )

        self.assertEqual(response.status_code, 405)

    def test_summary_appears_on_detail_page(self):
        self.note.summary = "Python summary."
        self.note.save()

        response = self.client.get(
            reverse("note_detail", args=[self.note.pk])
        )

        self.assertContains(response, "Python summary.")


@override_settings(AI_PRACTICE_MODE=True)
class NoteAskTests(TestCase):

    def setUp(self):
        self.note = Note.objects.create(
            title="Python",
            body="Python is a programming language."
        )

        self.ask_url = reverse(
            "note_ask", args=[self.note.pk]
        )

    def test_ask_returns_answer(self):
        response = self.client.post(
            self.ask_url,
            {"question": "What is Python?"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This is a practice answer.")
        self.assertContains(response, "What is Python?")

    def test_ask_rejects_get(self):
        response = self.client.get(self.ask_url)

        self.assertEqual(response.status_code, 405)

    @patch("notes.views.ask_note")
    def test_ask_rejects_empty_question(self, mock_ask):
        response = self.client.post(
            self.ask_url,
            {"question": "   "},
            follow=True
        )

        self.assertContains(response, "Please enter a question.")
        mock_ask.assert_not_called()

    @patch("notes.views.ask_note")
    def test_ask_handles_ai_error(self, mock_ask):
        mock_ask.side_effect = AIError("AI service unavailable.")

        response = self.client.post(
            self.ask_url,
            {"question": "What is Python?"},
            follow=True
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI service unavailable.")
@override_settings(AI_PRACTICE_MODE=True)
class NoteTagsTests(TestCase):

    def setUp(self):
        self.note = Note.objects.create(
            title="Python",
            body="Python is a programming language."
        )

        self.tags_url = reverse(
            "note_tags", args=[self.note.pk]
        )

    def test_tags_are_saved(self):
        response = self.client.post(self.tags_url)

        self.note.refresh_from_db()

        self.assertEqual(
            self.note.tags,
            "python, programming, practice"
        )

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

    def test_tags_rejects_get(self):
        response = self.client.get(self.tags_url)

        self.assertEqual(response.status_code, 405)

    def test_tags_appear_on_detail_page(self):
        self.note.tags = "python, programming"
        self.note.save()

        response = self.client.get(
            reverse("note_detail", args=[self.note.pk])
        )

        self.assertContains(response, "python, programming")

    @patch("notes.views.suggest_tags")
    def test_tags_handles_ai_error(self, mock_tags):
        self.note.tags = "old tags"
        self.note.save()

        mock_tags.side_effect = AIError("AI service unavailable.")

        response = self.client.post(
            self.tags_url,
            follow=True
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.tags, "old tags")
        self.assertContains(response, "AI service unavailable.")

    @patch("notes.views.suggest_tags")
    def test_tags_rejects_invalid_count(self, mock_tags):
        mock_tags.return_value = ["python"]

        response = self.client.post(
            self.tags_url,
            follow=True
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.tags, "")
        self.assertContains(
            response,
            "The AI returned an invalid number of tags."
        )