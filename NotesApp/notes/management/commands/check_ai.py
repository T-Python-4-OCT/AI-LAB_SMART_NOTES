import re

from django.conf import settings
from django.core.management.base import BaseCommand

from notes import ai

CASES = [
    ("Who will design the home page?", r"\bsara\b"),
    ("When must the first version of the website be ready?", r"\b(20 march|march 20)\b"),
    ("Which dictionary method returns None for a missing key?", r"\bget\b"),
    ("How much does the website cost?", r"do not say|does not provide|not (specified|mentioned)"),
    ("What happens when no URL matches?", r"\b404\b"),
    ("Who will collect the photos?", r"\blina\b"),
    ("Who will write the models for courses and students?", r"\bomar\b"),
]


class Command(BaseCommand):
    help = "Check sample facts without printing note text or model answers."

    def add_arguments(self, parser):
        parser.add_argument("--live", action="store_true", help="Allow configured model requests.")

    def handle(self, *args, **options):
        if settings.AI_PRACTICE_MODE:
            self.stdout.write("Practice mode only. This checks keyword matching, not model quality.")
        elif not options["live"]:
            self.stdout.write(f"No requests sent. Use --live to allow up to {len(CASES) * 5} model calls.")
            return
        passed = 0
        for index, (question, expected) in enumerate(CASES, 1):
            try:
                answer = ai.ask_all_notes(question)
            except ai.AIError:
                self.stdout.write(f"FAIL case {index} (AI unavailable)")
                continue
            if re.search(expected, answer, re.IGNORECASE):
                passed += 1
                self.stdout.write(f"PASS case {index}")
            else:
                self.stdout.write(f"FAIL case {index}")
        self.stdout.write(f"Total {passed}/{len(CASES)}")
