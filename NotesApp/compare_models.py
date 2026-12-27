"""Lesson 12: ask two models the same question and compare them."""

import time

import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic()

PROMPT = "Explain what a Django model is, in 2 short sentences."

# name, price in, price out (dollars for 1 million tokens, December 2026)
MODELS = [
    ("claude-opus-5-6", 4.00, 20.00),
    ("claude-haiku-5-5", 0.10, 0.50),
]

for model, price_in, price_out in MODELS:
    start = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=2000,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": PROMPT}],
    )
    seconds = time.perf_counter() - start
    usage = response.usage
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000

    print("Model:", model)
    for block in response.content:
        if block.type == "text":
            print(block.text)
    print(f"Time: {seconds:.1f} seconds")
    print(f"Cost: ${cost:.6f} for 1 call, ${cost * 1000:.2f} for 1,000 calls")
    print()
