import os

import openai
from dotenv import load_dotenv

load_dotenv()  # read the key from .env

# Groq works like the OpenAI API, so we only change the address.
client = openai.OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

response = client.chat.completions.create(
    model=os.getenv("AI_MODEL", "openai/gpt-oss-120b"),
    max_tokens=2000,
    messages=[
        {"role": "system", "content": "You are a friendly Python teacher. Use simple words."},
        {"role": "user", "content": "What is a dictionary? Answer in 2 sentences."},
    ],
)

print(response.choices[0].message.content)

print("Tokens in:", response.usage.prompt_tokens)
print("Tokens out:", response.usage.completion_tokens)
