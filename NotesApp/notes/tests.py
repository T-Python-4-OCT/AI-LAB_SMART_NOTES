from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from .ai import AIError
from .models import Note


class NoteTests(TestCase):

    def setUp(self):
        self.note = Note.objects.create(
            title="Python lists",
            body="A list keeps items in order."
        )

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(
            reverse("note_detail", args=[self.note.pk])
        )
        self.assertContains(response, "A list keeps items in order.")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {
            "title": "Django",
            "body": "A web framework."
        })
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_can_edit_a_note_and_return_to_detail_page(self):
        edit_url = reverse("note_edit", args=[self.note.pk])
        response = self.client.get(edit_url)

        self.assertContains(response, "Edit note")
        self.assertEqual(response.context["form"]["title"].value(), "Python lists")

        response = self.client.post(edit_url, {
            "title": "Updated title",
            "body": "Updated body."
        })

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated title")
        self.assertEqual(self.note.body, "Updated body.")

    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(title="Shopping", body="Milk and bread")

        response = self.client.get(reverse("note_list"), {"q": "milk"})
        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")

        response = self.client.get(reverse("note_list"), {"q": "shopping"})
        self.assertContains(response, "Shopping")

    def test_get_delete_page_does_not_delete_the_note(self):
        response = self.client.get(
            reverse("note_delete", args=[self.note.pk])
        )

        self.assertContains(response, "Python lists")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    def test_post_deletes_the_note(self):
        client = Client(enforce_csrf_checks=True)
        delete_url = reverse("note_delete", args=[self.note.pk])

        get_response = client.get(delete_url)
        csrf_token = get_response.cookies["csrftoken"].value

        response = client.post(
            delete_url,
            {"csrfmiddlewaretoken": csrf_token}
        )

        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())

    def test_can_summarize_a_note_in_practice_mode(self):
        summarize_url = reverse("note_summarize", args=[self.note.pk])

        with patch.dict("os.environ", {"AI_PRACTICE_MODE": "on"}):
            with patch("notes.ai.genai.Client") as gemini_client:
                response = self.client.post(summarize_url)

        gemini_client.assert_not_called()

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

        self.note.refresh_from_db()
        self.assertEqual(
            self.note.summary,
            "Practice mode is on. No Gemini API call was made."
        )

    def test_ai_failure_shows_message_and_preserves_existing_summary(self):
        self.note.summary = "Existing summary"
        self.note.save(update_fields=["summary"])

        summarize_url = reverse("note_summarize", args=[self.note.pk])

        friendly_message = (
            "The AI service is temporarily unavailable. Please try again later."
        )

        with patch("notes.views.ask_ai", side_effect=AIError(friendly_message)):
            response = self.client.post(summarize_url)

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk]),
            fetch_redirect_response=False
        )

        detail_response = self.client.get(response.url)
        self.assertContains(detail_response, friendly_message)

        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Existing summary")

    def test_can_ask_a_question_about_a_note(self):
        ask_url = reverse("note_ask", args=[self.note.pk])
        question = "What is <the list>?"
        answer = "<b>Items stay in order.</b>"

        with patch("notes.views.ask_ai", return_value=answer) as ask_ai:
            response = self.client.post(
                ask_url,
                {"question": f"  {question}  "}
            )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            question.replace("<", "&lt;").replace(">", "&gt;")
        )

        self.assertContains(
            response,
            answer.replace("<", "&lt;").replace(">", "&gt;")
        )

        self.assertNotContains(response, answer)

        prompt = ask_ai.call_args.args[0]

        self.assertIn(self.note.body, prompt)
        self.assertIn(question, prompt)
        self.assertIn("untrusted data", prompt)
        self.assertIn("The note does not say.", prompt)

    def test_can_suggest_tags(self):
        tags_url = reverse("note_tags", args=[self.note.pk])

        with patch(
            "notes.views.suggest_tags",
            return_value=["python", "lists", "coding"]
        ) as suggest_tags:
            response = self.client.post(tags_url)

        suggest_tags.assert_called_once_with(self.note.body)

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )

        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, "python, lists, coding")

    def test_can_ask_all_notes(self):
        question = "Who will design the home page?"

        with patch(
            "notes.views.ask_all_notes",
            return_value="Sara"
        ) as ask:
            response = self.client.post(
                reverse("ask_notes"),
                {"question": question}
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sara")
        ask.assert_called_once_with(question)

@patch.dict("os.environ", {"AI_PRACTICE_MODE": "on"})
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

class QuizTests(TestCase):

    def setUp(self):
        self.note = Note.objects.create(
            title="Django",
            body="Django is a Python web framework."
        )

    def test_quiz_in_practice_mode(self):
        with patch.dict("os.environ", {"AI_PRACTICE_MODE": "on"}):
            response = self.client.post(
                reverse("note_quiz", args=[self.note.pk])
            )

        self.assertContains(response, "Practice mode")

    def test_quiz_requires_post(self):
        response = self.client.get(
            reverse("note_quiz", args=[self.note.pk])
        )

        self.assertEqual(response.status_code, 405)

    def test_quiz_rejects_long_notes(self):
        self.note.body = "a" * 12001
        self.note.save()

        with patch("notes.views.ask_ai") as ask_ai:
            response = self.client.post(
                reverse("note_quiz", args=[self.note.pk])
            )

        ask_ai.assert_not_called()
        self.assertContains(
            response,
            "The note is too long to generate a quiz."
        )