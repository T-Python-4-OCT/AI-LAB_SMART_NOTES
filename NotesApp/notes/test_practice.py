from django.test import TestCase

from . import practice
from .models import Note


class PracticeTests(TestCase):
    fixtures = ["sample_notes"]

    def test_summary_and_tags_come_from_the_note(self):
        note = Note.objects.get(pk=1)
        summary = practice.summarize(note)
        self.assertIn("A list keeps items in order", summary)
        self.assertIn("A dictionary stores pairs", summary)
        self.assertLess(len(summary), len(note.body))
        self.assertEqual(practice.suggest_tags(note), ["python", "lists", "dictionaries"])

    def test_quiz_has_three_questions_even_for_short_notes(self):
        for note in [Note.objects.get(pk=3), Note(title="Greeting", body="Hello!")]:
            with self.subTest(note=note):
                quiz = practice.quiz(note)
                self.assertEqual(len(quiz), 3)
                self.assertEqual(len({item["question"] for item in quiz}), 3)
                for item in quiz:
                    self.assertTrue(item["answer"])
                    self.assertLessEqual(len(item["question"]), 300)

    def test_ask_one_note_only(self):
        meeting = Note.objects.get(pk=3)
        question = "Who will design the home page?"
        self.assertIn("Sara", practice.ask_note(meeting, question))
        self.assertIn("couldn't find", practice.ask_note(Note.objects.get(pk=1), question))
        self.assertIn("couldn't find", practice.ask_note(meeting, "Who will write the About page?"))

    def test_find_matching_note_across_collection(self):
        for question, fact, pk in [
            ("Who will collect the event photos?", "Lina", 3),
            ("What happens if no URL matches?", "404", 2),
            ("What does get() return when a key is missing?", "None", 1),
        ]:
            with self.subTest(question=question):
                answer, sources = practice.ask_notes(question)
                self.assertIn(fact, answer)
                self.assertEqual(sources, [Note.objects.get(pk=pk)])

    def test_weak_matches_do_not_invent_an_answer_or_a_source(self):
        answer, sources = practice.ask_notes("How much does the website cost?")
        self.assertIn("couldn't find", answer)
        self.assertEqual(sources, [])

    def test_new_notes_are_searchable_immediately(self):
        note = Note.objects.create(title="Outing", body="Meet at the museum on Friday.")
        answer, sources = practice.ask_notes("Where do we meet?")
        self.assertEqual(answer, note.body)
        self.assertEqual(sources, [note])

    def test_short_note_without_keywords_has_a_fallback(self):
        note = Note(title="X", body="!")
        self.assertEqual(practice.suggest_tags(note), ["general"])
        self.assertEqual(len(practice.quiz(note)), 3)

    def test_expected_quiz_answers_across_samples(self):
        expected = {
            1: ["keeps", "position", "append"],
            2: ["browser", "matches", "function"],
            3: ["website", "design", "students"],
        }
        for pk, answers in expected.items():
            note = Note.objects.get(pk=pk)
            pairs = practice.quiz(note)
            self.assertEqual([pair["answer"] for pair in pairs], answers)
            for pair in pairs:
                sentence = pair["question"].split("\u201c")[1].split("\u201d")[0]
                self.assertIn(sentence.replace("____", pair["answer"]), note.body)
