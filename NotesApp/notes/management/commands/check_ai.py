from django.core.management.base import BaseCommand, CommandError

from notes.ai import StudyError, study


class Command(BaseCommand):
    help = "Run four lesson 18 library questions. Prices are USD per million tokens."

    def add_arguments(self, parser):
        parser.add_argument("--input-price", type=float)
        parser.add_argument("--output-price", type=float)

    def handle(self, *args, **options):
        cases = [
            ("Who will design the home page?", "Sara"),
            ("When must the first version of the website be ready?", "20 March"),
            ("Which dictionary method returns None when a key is missing?", "get"),
            ("How much does the website cost?", "do not say"),
        ]
        sources = set()
        passed = inputs = outputs = 0
        for question, expected in cases:
            try:
                result = study("search", question=question)
            except StudyError as exc:
                raise CommandError(str(exc)) from exc
            sources.add(result.source)
            passed += expected.lower() in result.value.lower()
            inputs += result.input_tokens
            outputs += result.output_tokens
            self.stdout.write(f"{question} {result.value}")
        self.stdout.write(f"{', '.join(sorted(sources))}: {passed}/{len(cases)} | tokens in: {inputs}, out: {outputs}")
        a, b = options["input_price"], options["output_price"]
        if sources == {"Local"}:
            self.stdout.write("Local mode: $0")
        elif a is not None and b is not None:
            self.stdout.write(f"Estimated cost: ${(inputs*a + outputs*b)/1_000_000:.6f}")
        else:
            self.stdout.write("Supply --input-price and --output-price to estimate cost.")
        if passed != len(cases):
            raise CommandError("Review the failed answers.")
