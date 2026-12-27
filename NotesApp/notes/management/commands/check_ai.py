from django.conf import settings
from django.core.management.base import BaseCommand

from notes.ai import AIError, ask_all_notes

# Each case is a question and the answers we accept. One match is enough.
CASES = [
    ("Who will design the home page?", ["Sara"]),
    ("When must the first version of the website be ready?", ["20 March", "March 20"]),
    ("Which dictionary method returns None when a key is missing?", ["get"]),
    ("How much does the website cost?", ["do not say"]),
]


class Command(BaseCommand):
    help = "Ask the AI some questions about the notes and check its answers."

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            self.stdout.write("This check needs AI_PRACTICE_MODE=off in your .env file.")
            return

        passed = 0
        for question, accepted in CASES:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                self.stdout.write(f"FAIL: {question}\n  Error: {error}")
                continue
            if any(text.lower() in answer.lower() for text in accepted):
                passed += 1
                self.stdout.write(f"PASS: {question}")
            else:
                self.stdout.write(f"FAIL: {question}\n  Answer: {answer}")
        self.stdout.write(f"{passed} of {len(CASES)} passed")
