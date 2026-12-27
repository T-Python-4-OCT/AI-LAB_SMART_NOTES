import time

import openai
from dotenv import load_dotenv

load_dotenv()
client = openai.OpenAI()

PROMPT = "Explain what a Django model is, in 2 short sentences."

MODELS = {
    "openai/gpt-oss-120b": (0, 0),
    "openai/gpt-oss-20b": (0, 0),
}

for model, (price_in, price_out) in MODELS.items():
    start = time.perf_counter()
    response = client.responses.create(model=model, max_output_tokens=2000, input=PROMPT)
    seconds = time.perf_counter() - start

    usage = response.usage
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000

    print("==", model)
    print(response.output_text)
    print(f"{seconds:.1f} seconds, ${cost:.5f} for one call, ${cost * 1000:.2f} for 1,000 calls")
    print()
