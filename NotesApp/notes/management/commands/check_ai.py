from django.conf import settings
from django.core.management.base import BaseCommand

from notes.ai import AIError, ask_all_notes

# Each case is a question about the sample notes and a word the answer must contain.
CASES = [
    ("Who will design the home page?", "Sara"),
    ("When must the first version of the website be ready?", "20 March"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", "do not say"),
]


class Command(BaseCommand):
    help = "Ask the AI some questions and check the answers."

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            self.stdout.write("Practice mode is on. Set AI_PRACTICE_MODE=off in .env to check the real AI.")
            return
        passed = 0
        for question, expected in CASES:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                answer = f"(error) {error}"
            if expected.lower() in answer.lower():
                passed += 1
                self.stdout.write(f"PASS  {question}")
            else:
                self.stdout.write(f"FAIL  {question}")
                self.stdout.write(f"      Answer: {answer}")
        self.stdout.write(f"{passed} of {len(CASES)} passed")
