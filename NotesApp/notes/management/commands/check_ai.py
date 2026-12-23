from django.core.management.base import BaseCommand, CommandError

from notes.ai import StudyError, study


class Command(BaseCommand):
    help = "Run three practice questions. Prices are USD per million tokens."

    def add_arguments(self, parser):
        parser.add_argument("--input-price", type=float)
        parser.add_argument("--output-price", type=float)

    def handle(self, *args, **options):
        cases = [
            ("Sara designs the school website.", "Who designs the website?", "sara"),
            ("The deadline is 20 March.", "When is the deadline?", "march"),
            ("Django uses SQLite for this demo.", "Which database does Django use?", "sqlite"),
        ]
        passed = inputs = outputs = 0
        for text, question, expected in cases:
            try:
                result = study("ask", text, question)
            except StudyError as exc:
                raise CommandError(str(exc)) from exc
            passed += expected in result.value.lower()
            inputs += result.input_tokens
            outputs += result.output_tokens
            self.stdout.write(f"{question} {result.value}")
        self.stdout.write(f"{result.source}: {passed}/{len(cases)} | tokens in: {inputs}, out: {outputs}")
        a, b = options["input_price"], options["output_price"]
        if result.source == "Local":
            self.stdout.write("Local mode: $0")
        elif a is not None and b is not None:
            self.stdout.write(f"Estimated cost: ${(inputs*a + outputs*b)/1_000_000:.6f}")
        else:
            self.stdout.write("Supply --input-price and --output-price to estimate cost.")
        if passed != len(cases):
            raise CommandError("Review the failed answers.")
