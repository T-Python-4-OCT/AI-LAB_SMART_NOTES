"""Compare two models using the same prompt and a small keyword rubric."""

import argparse
import math
import time

from django.conf import settings

from first_call import configure

# Lesson 12 examples, in USD per million tokens. Verify rates before use.
EXAMPLES = {"claude-opus-5-6": (4, 20), "claude-haiku-5-5": (0.10, 0.50)}


def quality(answer, terms):
    return sum(term.casefold() in answer.casefold() for term in terms)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--models", nargs=2, default=list(EXAMPLES))
    parser.add_argument("--rates", nargs=4, type=float, metavar=("IN1", "OUT1", "IN2", "OUT2"))
    parser.add_argument("--prompt", default="Explain a Django model in two short sentences.")
    parser.add_argument("--terms", nargs="+", default=["database", "class", "field"])
    args = parser.parse_args()
    configure()
    from notes import ai

    if settings.AI_PRACTICE_MODE or not args.live:
        print("No comparison sent. Use --live with AI_PRACTICE_MODE=off to run two requests.")
        return
    if args.rates:
        if not all(math.isfinite(rate) and rate >= 0 for rate in args.rates):
            parser.error("Use four nonnegative, finite rates.")
        prices = [args.rates[:2], args.rates[2:]]
    elif all(model in EXAMPLES for model in args.models):
        print("Using course example prices. Check current provider pricing.")
        prices = [EXAMPLES[model] for model in args.models]
    else:
        parser.error("Provide --rates IN1 OUT1 IN2 OUT2 for custom models.")

    for model, rates in zip(args.models, prices):
        print(model)
        start = time.perf_counter()
        try:
            response = ai.request_message([{"role": "user", "content": args.prompt}],
                                          system="Teach a Django beginner.", model=model)
            elapsed = time.perf_counter() - start
            answer = ai.get_text(response)
        except ai.AIError as error:
            print(error)
            continue
        usage = response.usage
        cost = ai.estimate_cost(usage.input_tokens, usage.output_tokens, *rates)
        print(answer)
        print(f"Keyword coverage {quality(answer, args.terms)}/{len(args.terms)}. Review accuracy by hand.")
        print(f"{elapsed:.2f} s, estimated ${cost:.8f} per request, ${1000 * cost:.4f} per 1,000.")


if __name__ == "__main__":
    main()
