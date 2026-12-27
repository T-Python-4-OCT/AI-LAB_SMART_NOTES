import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

models = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash"
]

prompt = "Explain the difference between Python and Django in 3 sentences."

for model in models:
    start = time.perf_counter()

    response = client.models.generate_content(
        model=model,
        contents=prompt
    )

    elapsed = time.perf_counter() - start

    print(f"\nModel: {model}")
    print(f"Time: {elapsed:.2f} seconds")
    print(f"Answer: {response.text}")
    print("-" * 50)