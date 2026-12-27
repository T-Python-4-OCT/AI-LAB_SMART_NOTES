"""Lesson 12. Compare two models on the same fixed example.

python compare_models.py deepseek-flash deepseek-v4-pro
Optional --rates accepts input and output USD per million tokens for each model.
"""
import argparse
from time import perf_counter

from django.conf import settings
from django.test import override_settings

from first_call import ai, example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=2)
    parser.add_argument("--rates", nargs=4, type=float)
    args = parser.parse_args()
    if settings.AI_PRACTICE_MODE:
        parser.error("Model comparison requires live mode and makes two paid calls.")
    for index, model in enumerate(args.models):
        start = perf_counter()
        with override_settings(AI_MODEL=model):
            try:
                answer = example()
            except ai.AIError as error:
                raise SystemExit(str(error))
        print(model, f"{perf_counter()-start:.2f}s", answer,
              "PASS" if "noon" in answer.lower() or "12" in answer else "Review")
        if args.rates:
            incoming, outgoing = args.rates[2*index:2*index+2]
            usage = ai.last_usage.get()
            cost = (usage.input_tokens * incoming + usage.output_tokens * outgoing) / 1_000_000
            print(f"Estimated cost USD {cost:.8f} before cache discounts")


if __name__ == "__main__":
    main()
