
from django.urls import reverse
from django.test import TestCase, override_settings
from .models import Note
from unittest.mock import patch
from .ai import AIError




class NoteTests(TestCase):
    
    
    def test_search_finds_words_in_the_title_and_body(self):
        Note.objects.create(
            title="Shopping",
            body="Milk and bread"
        )

        response = self.client.get(
            reverse("note_list"),
            {"q": "milk"}
        )

        self.assertContains(response, "Shopping")
        self.assertNotContains(response, "Python lists")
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
        response = self.client.get(edit_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Python lists")

        response = self.client.post(
            edit_url,
            {"title": "Updated note", "body": "Updated body"},
        )
        self.assertRedirects(response, reverse("note_detail", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.title, "Updated note")
        self.assertEqual(self.note.body, "Updated body")

    def test_delete_confirmation_does_not_delete_note(self):
        response = self.client.get(reverse("note_delete", args=[self.note.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.note.title)
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())

    
    def test_post_deletes_note_and_redirects_to_list(self):
        response = self.client.post(reverse("note_delete", args=[self.note.pk]))

        self.assertRedirects(response, reverse("note_list"))
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())
        
    
    @override_settings(AI_PRACTICE_MODE=True)
    def test_can_summarize_note(self):
        url = reverse("note_summarize", args=[self.note.pk])

        response = self.client.post(url)

        self.note.refresh_from_db()

        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )
        self.assertEqual(
            self.note.summary,
            "Practice mode: the AI answer will appear here."
        )
        
        
    @patch("notes.views.ask_ai")
    def test_ai_error_keeps_old_summary(self, mock_ai):
        self.note.summary = "Old summary"
        self.note.save()

        mock_ai.side_effect = AIError("AI service unavailable.")

        response = self.client.post(
            reverse("note_summarize", args=[self.note.pk]),
            follow=True
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.summary, "Old summary")
        self.assertContains(response, "AI service unavailable.")   
    
    @patch("notes.views.ask_ai")
    def test_can_ask_about_note(self, mock_ai):
        mock_ai.return_value = "A list keeps items in order."

        response = self.client.post(
            reverse("note_ask", args=[self.note.pk]),
            {"question": "What does a list do?"}
        )

        self.assertContains(response, "A list keeps items in order.")
        mock_ai.assert_called_once() 
        
    
    @patch("notes.views.suggest_tags")
    def test_can_suggest_tags(self, mock_ai):
        mock_ai.return_value = ["python", "django", "web"]

        response = self.client.post(
            reverse("note_tags", args=[self.note.pk])
        )

        self.note.refresh_from_db()

        self.assertEqual(self.note.tags, "python, django, web")
        self.assertRedirects(
            response,
            reverse("note_detail", args=[self.note.pk])
        )
        mock_ai.assert_called_once_with(self.note.body)
        
    @patch("notes.views.ask_all_notes")
    def test_can_ask_all_notes(self, mock_ai):
        mock_ai.return_value = "Sara will design the home page."

        response = self.client.post(
            reverse("ask_notes"),
            {"question": "Who will design the home page?"}
        )

        self.assertContains(response, "Sara will design the home page.")
        mock_ai.assert_called_once_with("Who will design the home page?")
    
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
        
    def test_quiz_can_generate_and_grade(self):
        url = reverse("note_quiz", args=[self.note.pk])

        response = self.client.post(url)
        self.assertContains(response, "Practice question 1")

        with patch("notes.views.generate_quiz") as mock_ai:
            response = self.client.post(url, {
                "action": "grade",
                "q0": "0",
                "q1": "1",
                "q2": "1"
            })

            mock_ai.assert_not_called()

        self.assertContains(response, "Your score: 1 / 3")


    @patch("notes.views.generate_quiz")
    def test_quiz_rejects_long_note(self, mock_ai):
        self.note.body = "a" * 12001
        self.note.save()

        response = self.client.post(
            reverse("note_quiz", args=[self.note.pk]),
            follow=True
        )

        self.assertContains(response, "The note is too long.")
        mock_ai.assert_not_called()


    @patch("notes.views.generate_quiz")
    def test_quiz_handles_ai_error(self, mock_ai):
        mock_ai.side_effect = AIError("AI service unavailable.")

        response = self.client.post(
            reverse("note_quiz", args=[self.note.pk]),
            follow=True
        )

        self.assertContains(response, "AI service unavailable.")
