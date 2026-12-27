import os

from dotenv import load_dotenv
from google import genai

load_dotenv()


def ask_ai(prompt):
    if os.getenv("AI_PRACTICE_MODE", "off").strip().lower() == "on":
        return "Practice mode is on. No Gemini API call was made."

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=prompt,
    )
    if not response.text:
        raise RuntimeError("Gemini returned no text response.")
    return response.text
