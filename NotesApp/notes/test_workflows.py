"""Exercise the note pages without sending any data to an AI provider."""

from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .ai import AIError
from .models import Note


class NoteWorkflowTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(
            title="Botany workshop",
            body="Bring a microscope.",
            summary="Bring equipment.",
            tags=["plants"],
        )
        self.other = Note.objects.create(title="Reading group", body="Discuss chapter seven.")
        self.edit_url = reverse("note_edit", args=[self.note.pk])
        self.delete_url = reverse("note_delete", args=[self.note.pk])

    def test_search_matches_title_or_body_without_case_sensitivity(self):
        for query in ["BOTANY", "micrOscope"]:
            with self.subTest(query=query):
                response = self.client.get(reverse("note_list"), {"q": query})
                self.assertContains(response, self.note.title)
                self.assertNotContains(response, self.other.title)

    def test_unmatched_search_and_clearing_search(self):
        url = reverse("note_list")
        empty = self.client.get(url, {"q": "astronomy"})
        self.assertNotContains(empty, self.note.title)
        self.assertNotContains(empty, self.other.title)
        cleared = self.client.get(url, {"q": "   "})
        self.assertContains(cleared, self.note.title)
        self.assertContains(cleared, self.other.title)

    def test_edit_prefills_form_and_updates_the_existing_note(self):
        form = self.client.get(self.edit_url)
        self.assertContains(form, self.note.title)
        self.assertContains(form, self.note.body)
        fields = {"title": "New workshop", "body": "Bring paper."}
        response = self.client.post(self.edit_url, fields, follow=True)
        self.assertContains(response, fields["title"])
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, fields["title"])
        self.assertEqual(self.note.body, fields["body"])
        self.assertEqual(Note.objects.count(), 2)

    def test_unchanged_edit_keeps_generated_data(self):
        original = {"title": self.note.title, "body": self.note.body}
        self.client.post(self.edit_url, original)
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Bring equipment.")
        self.assertEqual(self.note.tags, ["plants"])

    def test_new_title_clears_generated_data(self):
        self.client.post(self.edit_url, {"title": "Field trip", "body": self.note.body})
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "")
        self.assertEqual(self.note.tags, [])

    def test_new_body_clears_generated_data(self):
        self.client.post(self.edit_url, {"title": self.note.title, "body": "Bring gloves."})
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "")
        self.assertEqual(self.note.tags, [])

    def test_delete_needs_explicit_confirmation_by_post(self):
        confirmation = self.client.get(self.delete_url, {"confirm": "yes"})
        self.assertContains(confirmation, self.note.title)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        for data in [{}, {"confirm": "no"}]:
            self.client.post(self.delete_url, data, follow=True)
            self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        self.client.post(self.delete_url, {"confirm": "yes"}, follow=True)
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        self.assertTrue(Note.objects.filter(pk=self.other.pk).exists())


@override_settings(AI_PRACTICE_MODE=True)
class AIWorkflowTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(
            title="Class outing", body="Meet at the museum on Friday."
        )
        self.actions = {
            "summarize": self.url("note_summarize"),
            "suggest_tags": self.url("note_tags"),
            "quiz": self.url("note_quiz"),
            "ask_note": self.url("note_ask"),
            "ask_notes": reverse("ask_notes"),
        }

    def url(self, name):
        return reverse(name, args=[self.note.pk])

    def test_saved_summary_and_tags_appear_after_reload(self):
        summary = "Friday museum visit."
        tags = ["excursion", "classroom"]
        with patch("notes.ai.summarize", return_value=summary):
            self.client.post(self.url("note_summarize"), follow=True)
        with patch("notes.ai.suggest_tags", return_value=tags):
            self.client.post(self.url("note_tags"), follow=True)
        original = self.note.body
        self.note.refresh_from_db()
        self.assertEqual(self.note.body, original)
        self.assertEqual(self.note.summary, summary)
        self.assertEqual(self.note.tags, tags)
        page = self.client.get(self.url("note_detail"))
        for text in [summary, *tags]:
            self.assertContains(page, text)

    def test_slow_summary_does_not_overwrite_a_concurrent_edit(self):
        def delayed_summary(note):
            Note.objects.filter(pk=note.pk).update(body="Meet at the park.")
            return "Museum visit."

        with patch("notes.ai.summarize", side_effect=delayed_summary):
            self.client.post(self.url("note_summarize"), follow=True)
        self.note.refresh_from_db()
        self.assertEqual(self.note.body, "Meet at the park.")
        self.assertEqual(self.note.summary, "")

    @patch("notes.ai.ask_note")
    def test_question_uses_only_selected_note_and_escapes_answer(self, ask):
        question = "Where do we meet?"
        ask.return_value = "Meet at <b>the museum</b>."
        response = self.client.post(self.url("note_ask"), {"question": question}, follow=True)
        ask.assert_called_once_with(self.note, question)
        self.assertContains(response, "&lt;b&gt;the museum&lt;/b&gt;")
        self.assertNotContains(response, "<b>the museum</b>")

    @patch("notes.ai.ask_notes")
    def test_collection_question_shows_answer_and_source(self, ask):
        url = reverse("ask_notes")
        self.assertEqual(self.client.get(url).status_code, 200)
        ask.assert_not_called()
        question = "When is the outing?"
        ask.return_value = ("The outing is on Friday.", [self.note])
        response = self.client.post(url, {"question": question}, follow=True)
        self.assertEqual(ask.call_args.args, (question,))
        self.assertIn(self.note, ask.call_args.kwargs["notes"])
        self.assertContains(response, "The outing is on Friday.")
        self.assertContains(response, self.note.title)

    def test_missing_fact_is_reported_in_both_question_views(self):
        data = {"question": "How much will tickets cost?"}
        missing = "No ticket price is recorded."
        with patch("notes.ai.ask_note", return_value=missing):
            response = self.client.post(self.url("note_ask"), data, follow=True)
            self.assertContains(response, missing)
        with patch("notes.ai.ask_notes", return_value=(missing, [])):
            response = self.client.post(reverse("ask_notes"), data, follow=True)
            self.assertContains(response, missing)

    def test_invalid_questions_do_not_call_ai(self):
        for function in ["ask_note", "ask_notes"]:
            url = self.actions[function]
            with self.subTest(url=url), patch(f"notes.ai.{function}") as ask:
                for question in ["  ", "x" * 5000]:
                    self.client.post(url, {"question": question}, follow=True)
                ask.assert_not_called()

    @patch("notes.ai.quiz")
    def test_quiz_displays_all_three_questions_and_answers(self, quiz):
        quiz.return_value = [
            {"question": f"Question {i}?", "answer": f"Answer {i}"} for i in range(1, 4)
        ]
        response = self.client.post(self.url("note_quiz"), follow=True)
        quiz.assert_called_once_with(self.note)
        for item in quiz.return_value:
            self.assertContains(response, item["question"])
            self.assertContains(response, item["answer"])

    def test_ai_errors_show_a_message_and_keep_saved_results(self):
        self.note.summary = "Saved summary."
        self.note.tags = ["saved"]
        self.note.save()
        message = "The service is busy. Please try again."
        for function, url in self.actions.items():
            failure = patch(f"notes.ai.{function}", side_effect=AIError(message))
            with self.subTest(function=function), failure:
                response = self.client.post(url, {"question": "Where?"}, follow=True)
                self.assertContains(response, message)
                self.note.refresh_from_db()
                self.assertEqual(self.note.summary, "Saved summary.")
                self.assertEqual(self.note.tags, ["saved"])

    def test_note_ai_actions_require_post(self):
        for action in ["note_summarize", "note_tags", "note_ask", "note_quiz"]:
            with self.subTest(action=action):
                self.assertEqual(self.client.get(self.url(action)).status_code, 405)

    def test_post_actions_reject_missing_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        urls = [reverse("note_create"), self.url("note_edit"), self.url("note_delete")]
        urls.extend(self.actions.values())
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(client.post(url, {"confirm": "yes"}).status_code, 403)
