"""Lesson 11: the first API call. It needs a real key in .env."""

import anthropic
from dotenv import load_dotenv

load_dotenv()                      # read the key from .env
client = anthropic.Anthropic()     # the client finds the key by itself

response = client.messages.create(
    model="claude-opus-5-6",
    max_tokens=2000,
    output_config={"effort": "low"},
    system="You are a friendly Python teacher. Use simple words.",
    messages=[
        {"role": "user", "content": "What is a dictionary? Answer in 2 sentences."}
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)

print("Tokens in:", response.usage.input_tokens)
print("Tokens out:", response.usage.output_tokens)
