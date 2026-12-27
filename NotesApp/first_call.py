import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

response = client.models.generate_content(
    model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    contents="What is a dictionary in Python? Answer in 2 sentences."
)

print(response.text)
print("Tokens in:", response.usage_metadata.prompt_token_count)
print("Tokens out:", response.usage_metadata.candidates_token_count)