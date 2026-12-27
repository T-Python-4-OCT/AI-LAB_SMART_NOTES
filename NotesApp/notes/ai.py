import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import httpx2

load_dotenv()


class AIError(Exception):
    """A user-friendly error raised when an AI summary cannot be created."""


def ask_ai(prompt: str) -> str:
    if os.getenv("AI_PRACTICE_MODE", "off").strip().lower() == "on":
        return "Practice mode is on. No Gemini API call was made."

    try:
        api_key = os.environ["GEMINI_API_KEY"]
    except KeyError:
        raise AIError(
            "AI summaries are not configured. Please contact the administrator."
        ) from None

    if not api_key.strip():
        raise AIError(
            "AI summaries are not configured. Please contact the administrator."
        )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt,
        )
    except errors.APIError as error:
        if error.code == 429 or error.status == "RESOURCE_EXHAUSTED":
            raise AIError(
                "The AI service is busy. Please wait a moment and try again."
            ) from None
        if error.code in (400, 401, 403) or error.status in (
            "INVALID_ARGUMENT",
            "UNAUTHENTICATED",
            "PERMISSION_DENIED",
        ):
            raise AIError(
                "The AI service could not verify its configuration. "
                "Please contact the administrator."
            ) from None
        raise AIError(
            "The AI service is temporarily unavailable. Please try again later."
        ) from None
    except httpx2.RequestError:
        raise AIError(
            "Could not connect to the AI service. Please check your connection "
            "and try again."
        ) from None

    if not response.candidates:
        raise AIError("The AI could not provide a summary. Please try again.")

    finish_reason = response.candidates[0].finish_reason
    if finish_reason not in (
        None,
        types.FinishReason.FINISH_REASON_UNSPECIFIED,
        types.FinishReason.STOP,
    ):
        raise AIError("The AI could not finish the summary. Please try again.")

    summary = response.text
    if not summary or not summary.strip():
        raise AIError("The AI returned an empty summary. Please try again.")
    return summary.strip()
