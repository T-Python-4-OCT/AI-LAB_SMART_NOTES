import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

PROMPT = "Explain what a Django model is, in 2 short sentences."

# Paid-tier prices per million tokens (December 2026).
MODELS = {
    "gemini-3.8-flash": (0.75, 3.75),
    "gemini-3.5-flash-lite": (0.30, 2.50),
}

for model, (price_in, price_out) in MODELS.items():
    start = time.perf_counter()

    response = client.models.generate_content(
        model=model,
        contents=PROMPT
    )

    seconds = time.perf_counter() - start

    usage = response.usage_metadata
    tokens_in = usage.prompt_token_count or 0
    tokens_out = usage.candidates_token_count or 0
    thinking = usage.thoughts_token_count or 0

    cost = (
        tokens_in * price_in
        + (tokens_out + thinking) * price_out
    ) / 1_000_000

    print("Model:", model)
    print(response.text)
    print("Tokens in:", tokens_in)
    print("Tokens out:", tokens_out)
    print("Thinking tokens:", thinking)
    print(f"Time: {seconds:.2f} seconds")
    print(f"Estimated paid cost: ${cost:.6f}")
    print(f"Paid cost for 1000 calls: ${cost * 1000:.2f}")
    print("-" * 40)