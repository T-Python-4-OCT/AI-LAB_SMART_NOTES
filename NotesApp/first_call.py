import os
import json
from urllib.request import Request, urlopen
from dotenv import load_dotenv

load_dotenv()

data = {
    "model": os.getenv("AI_MODEL"),
    "max_tokens": 2000,
    "system": "You are a friendly Python teacher. Use simple words.",
    "messages": [
        {
            "role": "user",
            "content": "What is a dictionary? Answer in 2 sentences."
        }
    ]
}

request = Request(
    "http://localhost:11434/v1/messages",
    data=json.dumps(data).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01"
    },
    method="POST"
)

with urlopen(request, timeout=300) as response:
    result = json.load(response)

for block in result["content"]:
    if block["type"] == "text":
        print(block["text"])

print("Tokens in:", result["usage"]["input_tokens"])
print("Tokens out:", result["usage"]["output_tokens"])