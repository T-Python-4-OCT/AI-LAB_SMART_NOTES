# AI for Django beginners: course code

| Folder | Used in |
| --- | --- |
| `lesson_02/` | Lesson 2: the next-word program |
| `lesson_06/notes_bugs/` | Lesson 6: a notes app with three bugs |
| `lesson_07/unsafe_view.py` | Lesson 7: unsafe code to review |
| `NotesApp/` | Lessons 4, 5 and 7 to 19: the Django app you build on |
| `solutions/notes_app_finished/` | The finished app, to compare with yours |

You need Python 3.10 or newer.

## Set up (once)

Open a terminal in this folder.

Windows:

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt

macOS or Linux:

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt

## Run the notes app

    cd NotesApp
    copy .env.example .env        (macOS or Linux: cp .env.example .env)
    python manage.py migrate
    python manage.py loaddata sample_notes
    python manage.py runserver

Open http://127.0.0.1:8000 in your browser. You should see three notes.

## The `.env` file

The app reads its AI settings from `NotesApp/.env`. Git never commits this file (`.gitignore` blocks it).
`NotesApp/.env.example` shows every key:

| Key | What it does |
| --- | --- |
| `AI_PRACTICE_MODE` | `on` means the AI buttons answer with a fixed practice text, so nothing is sent and nothing costs money. `off` means the app calls the real AI. |
| `ANTHROPIC_API_KEY` | Your key from the [Claude Console](https://platform.claude.com). Paste it with no spaces and no quotes. Never put it in code, HTML or chat. |
| `AI_MODEL` | Optional. The Claude model to use. The default is `claude-opus-5-6`, and `claude-haiku-5-5` is much cheaper. |

### Using an OpenRouter key instead

The app can also reach Claude through [OpenRouter](https://openrouter.ai). The SDK stays the same, and only the address and the key change.
Leave `ANTHROPIC_API_KEY` empty and add:

| Key | Value |
| --- | --- |
| `ANTHROPIC_BASE_URL` | `https://openrouter.ai/api` |
| `ANTHROPIC_AUTH_TOKEN` | Your OpenRouter key (`sk-or-...`) |
| `AI_MODEL` | `anthropic/claude-opus-5.6`, the same model as the course (`anthropic/claude-haiku-5.5` is cheaper) |

To use the real AI, put your key in `.env`, set `AI_PRACTICE_MODE=off`, and **restart the server**: Django reads `.env` only when it starts.
If your key ever leaks, delete it in the Console and create a new one.

## Features

The AI code is all in `NotesApp/notes/ai.py`, and the views are in `NotesApp/notes/views.py`.
The browser never sees the key: it talks to Django, and only Django talks to the AI.
Every button that changes data or calls the AI is a POST form with `{% csrf_token %}`.

| # | Feature | How to use it | Code |
| --- | --- | --- | --- |
| 1 | **Search** | Type a word in the box on the home page. It finds notes with that word in the title or the body. | `note_list` (`?q=`) |
| 2 | **Edit** | On a note, click **Edit**. You can change the title, the body and the tags. | `note_edit`, `/<id>/edit/` |
| 3 | **Delete** | On a note, click **Delete**. A confirm page asks first, and only the **Delete** button (POST) removes the note. | `note_delete`, `/<id>/delete/` |
| 4 | **Summarize** | Click **Summarize**. The AI writes a 2-sentence summary, saved in `Note.summary`. | `note_summarize`, `ask_ai()` |
| 5 | **Friendly AI errors** | When the AI fails, a red message explains why, and nothing in the note changes. | `AIError`, `friendly_error()` |
| 6 | **Ask about a note** | Type a question under "Ask about this note". The AI answers only from that note, or says "The note does not say." | `note_ask`, `/<id>/ask/` |
| 7 | **Suggest tags** | Click **Suggest tags**. The AI returns a list of tags (structured output with Pydantic), saved in `Note.tags`. You can fix the tags on the Edit page. | `note_tags`, `suggest_tags()` |
| 8 | **Ask my notes** | Click **Ask my notes** in the menu. The AI uses a `search_notes` tool to look through all notes, then answers from what it found (at most 5 AI calls). | `ask_notes`, `ask_all_notes()` |
| 9 | **Translate** (my own feature) | Under "Translate this note", pick a language and click **Translate**. | `note_translate`, `/<id>/translate/` |

### Friendly messages (feature 5)

| Problem | Message |
| --- | --- |
| No key in `.env` | No API key found. Add ANTHROPIC_API_KEY to your .env file. |
| Wrong key | The API key is not correct. Check your .env file. |
| Too many requests | Too many requests. Wait a minute and try again. |
| Wrong model name | The AI model was not found. Check AI_MODEL in your .env file. |
| Request refused (often low credit) | The AI service did not accept the request. Check your API credit balance. |
| AI server problem | The AI service has a problem. Try again later. |
| No internet | Cannot reach the AI service. Check your internet. |
| Answer cut off, refused or empty | The AI did not finish its answer / could not answer / sent an empty answer. |

### My own AI feature: Translate (feature 9)

**The user picks a language and clicks Translate, then sees the note's title and body in that language.**

- The languages come from a fixed list (Arabic, English, French, Spanish, Turkish, Urdu).
  The view refuses any other value, so a user cannot slip extra instructions into the prompt.
- Notes longer than 5000 characters are refused with a message instead of being sent, which keeps the cost small.
- The note goes inside `<note>` tags, and the prompt asks for the translation only, in plain text.
- The translation is shown, not saved. It uses `dir="auto"`, so Arabic shows right to left.
- AI output is shown as plain escaped text (never `|safe`), because AI output is untrusted.

## Tests

    cd NotesApp
    python manage.py test

These tests never call the real AI. They use practice mode, or they replace the AI client with a mock, so they are free and work without a key.

    python manage.py check_ai

`check_ai` asks the **real** AI four questions about the sample notes and prints PASS or FAIL for each.
It needs `AI_PRACTICE_MODE=off` and a key. Run it when you change a prompt or the model, and remember that each run costs a little money.
