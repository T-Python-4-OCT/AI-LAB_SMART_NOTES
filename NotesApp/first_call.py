import openai
from dotenv import load_dotenv

load_dotenv()                # read the key from .env
client = openai.OpenAI()     # the client finds the key by itself

response = client.responses.create(
    model="openai/gpt-oss-120b",
    max_output_tokens=2000,
    reasoning={"effort": "low"},
    instructions="You are a friendly Python teacher. Use simple words.",
    input="What is a dictionary? Answer in 2 sentences.",
)

print(response.output_text)

print("Tokens in:", response.usage.input_tokens)
print("Tokens out:", response.usage.output_tokens)
