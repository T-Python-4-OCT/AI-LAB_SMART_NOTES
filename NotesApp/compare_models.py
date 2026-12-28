"""Compare two configured Anthropic models on one fixed prompt."""

import time

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
PROMPT = "Explain what a Django model is in two short sentences."
MODELS = {
    "claude-opus-5-6": (4.00, 20.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

for model, (price_in, price_out) in MODELS.items():
    started = time.perf_counter()
    response = client.messages.create(
        model=model,
        max_tokens=300,
        messages=[{"role": "user", "content": PROMPT}],
    )
    seconds = time.perf_counter() - started
    usage = response.usage
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000
    print(f"== {model}")
    for block in response.content:
        if block.type == "text":
            print(block.text)
    print("{:.1f} seconds; {:.5f} USD per call; {:.2f} USD per 1,000 calls".format(seconds, cost, cost * 1000))
