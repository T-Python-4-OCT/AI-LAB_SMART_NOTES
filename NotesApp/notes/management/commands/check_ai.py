import time

from django.core.management.base import BaseCommand

from notes.ai import AIError, ask_all_notes

# Each line has a question and the words a good answer must contain.
CASES = [
    ("Who will design the home page?", "Sara"),
    ("When must the first version of the website be ready?", "20 March"),
    ("Which dictionary method returns None when a key is missing?", "get"),
    ("How much does the website cost?", "do not say"),
    ("Who will write the models?", "Omar"),
    ("Which list method adds an item at the end?", "append"),
]


class Command(BaseCommand):
    help = "Ask the AI some questions and check the answers."

    def handle(self, *args, **options):
        passed = 0
        for question, expected in CASES:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                answer = str(error)
            if expected.lower() in answer.lower():
                passed += 1
                self.stdout.write(f"PASS  {question}")
            else:
                self.stdout.write(f"FAIL  {question}")
                self.stdout.write(f"      Answer: {answer}")
            time.sleep(10)  # the free plan allows only a few calls per minute
        self.stdout.write(f"{passed} of {len(CASES)} passed")
