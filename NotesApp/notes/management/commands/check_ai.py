"""Lessons 18 and 19: check the real AI. Run it with: python manage.py check_ai"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notes.ai import AIError, ask_all_notes, make_quiz
from notes.models import Note

# question, words that a good answer must contain
CASES = [
    ("Who will design the home page?", "Sara"),
    ("When must the first version of the website be ready?", "20 March"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", "do not say"),
    # My own two questions
    ("Who will collect the photos from the last event?", "Lina"),
    ("Which page does Django return if no URL matches?", "404"),
]

# title of a sample note, a word that a good quiz about it must contain
QUIZ_CASES = [
    ("Python lists and dictionaries", "dictionary"),
    ("How a Django request works", "view"),
    ("Team meeting about the school website", "website"),
]


class Command(BaseCommand):
    help = "Ask the real AI some questions and check its answers."

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            raise CommandError("Practice mode is on. Set AI_PRACTICE_MODE=off in .env first.")

        passed = 0
        for question, expected in CASES:
            passed += self.run_case(question, expected, ask_all_notes, question)

        for title, expected in QUIZ_CASES:
            note = Note.objects.filter(title=title).first()
            if note is None:
                raise CommandError("Sample notes are missing. Run: python manage.py loaddata sample_notes")
            passed += self.run_case(f"Quiz: {title}", expected, make_quiz, note.body)

        self.stdout.write(f"{passed} of {len(CASES) + len(QUIZ_CASES)} passed")

    def run_case(self, name, expected, function, text):
        """Run one check. Return True if the answer contains the expected words."""
        try:
            answer = function(text)
        except AIError as error:
            raise CommandError(str(error)) from error
        if expected.lower() in answer.lower():
            self.stdout.write(f"PASS {name}")
            return True
        self.stdout.write(f"FAIL {name}")
        self.stdout.write(f"  Answer: {answer}")
        return False
