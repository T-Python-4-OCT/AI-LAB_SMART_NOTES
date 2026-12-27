from time import perf_counter

import anthropic
from dotenv import load_dotenv


QUESTION = "How do Django models, views, and templates work together to display a note?"
PRICES_PER_MILLION = {
    "claude-opus-5-6": {"input": 4.00, "output": 20.00},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
}


def main():
    load_dotenv()
    client = anthropic.Anthropic()
    print(QUESTION)

    for model, prices in PRICES_PER_MILLION.items():
        print(f"\n{model}")
        start = perf_counter()
        response = client.messages.create(
            model=model,
            max_tokens=2000,
            messages=[{"role": "user", "content": QUESTION}],
        )
        elapsed = perf_counter() - start

        usage = response.usage
        cost = (
            usage.input_tokens * prices["input"]
            + usage.output_tokens * prices["output"]
        ) / 1_000_000

        for block in response.content:
            if block.type == "text":
                print(block.text)
        print("Input tokens:", usage.input_tokens)
        print("Output tokens:", usage.output_tokens)
        print(f"Time: {elapsed:.2f} seconds")
        print(f"Estimated cost: ${cost:.8f}")


if __name__ == "__main__":
    main()
