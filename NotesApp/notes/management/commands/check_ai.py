import re

from django.conf import settings
from django.core.management.base import BaseCommand

from notes.ai import AIError, ask_all_notes


CASES = [
    ("Who will design the home page?", "Sara"),
    ("When must the first version of the website be ready?", "20 March"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", "do not say"),
    ("Who will write the models for courses and students?", "Omar"),
    ("What status code does Django return if no URL matches?", "404"),
]


class Command(BaseCommand):
    help = "Evaluate real AI answers against the sample notes. This can incur API charges."

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            self.stdout.write("Practice Mode is enabled. Evaluation requires a configured real model.")
            return

        passed = 0
        for question, expected in CASES:
            try:
                answer = ask_all_notes(question)
            except AIError as exc:
                self.stdout.write(f"FAIL {question}\n  Error: {exc}")
                continue
            if re.search(rf"\b{re.escape(expected)}\b", answer, re.IGNORECASE):
                passed += 1
                self.stdout.write(f"PASS {question}")
            else:
                self.stdout.write(f"FAIL {question}\n  Answer: {answer}")
        self.stdout.write(f"Passed {passed}/{len(CASES)}")
