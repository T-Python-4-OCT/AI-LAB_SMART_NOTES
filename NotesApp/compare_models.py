import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()
client = openai.OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

PROMPT = "Explain what a Django model is, in 2 short sentences."

# A big model and a small model. See https://console.groq.com/docs/models
MODELS = ["openai/gpt-oss-120b", "llama-3.1-8b-instant"]

for model in MODELS:
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        max_tokens=2000,
        messages=[{"role": "user", "content": PROMPT}],
    )
    seconds = time.perf_counter() - start

    print("==", model)
    print(response.choices[0].message.content)
    usage = response.usage
    print(f"{seconds:.1f} seconds, {usage.prompt_tokens} tokens in, {usage.completion_tokens} tokens out")
    print()
