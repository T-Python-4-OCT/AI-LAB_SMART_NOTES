import os

import openai
from dotenv import load_dotenv

load_dotenv()
client = openai.OpenAI()

response = client.responses.create(
    model=os.getenv("AI_MODEL", "gpt-6-luna"),
    max_output_tokens=2000,
    instructions="You are a friendly Python teacher. Use simple words.",
    input="What is a dictionary? Answer in 2 sentences.",
)

print(response.output_text)
print("Tokens in:", response.usage.input_tokens)
print("Tokens out:", response.usage.output_tokens)
