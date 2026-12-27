import anthropic


# Ollama serves a local Anthropic-compatible API on this address.
client = anthropic.Anthropic(
    base_url="http://localhost:11434",
    api_key="ollama",
)

response = client.messages.create(
    model="gemma4:e2b",
    max_tokens=300,
    system="You are a friendly Python teacher. Use simple words.",
    messages=[
        {"role": "user", "content": "What is a dictionary? Answer in 2 sentences."}
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)
