import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()                      # read the key from .env
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="What is a dictionary? Answer in 2 sentences.",
    config=types.GenerateContentConfig(
        max_output_tokens=4000,
        system_instruction="You are a friendly Python teacher. Use simple words.",
    ),
)

print(response.text)
print("Tokens in:", response.usage_metadata.prompt_token_count)
print("Tokens in total:", response.usage_metadata.total_token_count)
