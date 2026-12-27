import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(timeout=30000)
)

PROMPT = """
My Django template uses {% url 'detail' note.pk %},
but urls.py defines the URL name as note_detail.

I get a NoReverseMatch error.
Explain the cause and show the correct code.
"""

MODELS = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
}

for model, (price_in, price_out) in MODELS.items():

    start = time.perf_counter()

    response = client.models.generate_content(
        model=model,
        contents=PROMPT,
        config=types.GenerateContentConfig(
            max_output_tokens=2000
        )
    )

    seconds = time.perf_counter() - start

    usage = response.usage_metadata

    tokens_in = usage.prompt_token_count or 0
    tokens_out = usage.candidates_token_count or 0
    thinking_tokens = usage.thoughts_token_count or 0

    cost = (
        tokens_in * price_in
        + (tokens_out + thinking_tokens) * price_out
    ) / 1_000_000

    print("Model:", model)
    print(response.text)
    print("Tokens in:", tokens_in)
    print("Tokens out:", tokens_out)
    print("Thinking tokens:", thinking_tokens)
    print(f"Time: {seconds:.2f} seconds")
    print(f"Estimated cost: ${cost:.6f}")
    print(f"Cost for 1000 calls: ${cost * 1000:.2f}")
    print("-" * 40)