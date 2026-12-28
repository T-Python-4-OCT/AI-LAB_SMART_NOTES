from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notes.ai import ask_all_notes


CASES = [
    ("Who will design the home page?", "sara"),
    ("When must the first version of the website be ready?", "20 march"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", "do not say"),
]


class Command(BaseCommand):
    help = "Ask the configured AI about sample notes and check expected answer fragments."

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            raise CommandError("Turn AI_PRACTICE_MODE off and configure a local model or API key first.")
        passed = 0
        for question, expected in CASES:
            answer = ask_all_notes(question)
            if expected in answer.lower():
                passed += 1
                self.stdout.write(f"PASS  {question}")
            else:
                self.stdout.write(f"FAIL  {question}\n      Answer: {answer}")
        self.stdout.write(f"{passed} of {len(CASES)} passed")
