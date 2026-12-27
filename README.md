# Smart Notes · A Mediterranean knowledge garden

A local Django course project for writing, finding and studying notes. The three earlier exercise folders remain separate. The main app lives in NotesApp. See [Lessons 17–19](https://t-python-4-oct.github.io/AI-INTRODUCTION/#lesson-17).

## Run on Windows

Use Python 3.14 and PowerShell from the repository root. Skip virtual environment creation if you already have one.

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    cd NotesApp
    $env:AI_PRACTICE_MODE = "on"
    python manage.py migrate
    python manage.py runserver

Open http://127.0.0.1:8000/ and create a note. SQLite stores local notes in NotesApp/db.sqlite3. Migration 0004 adds a separate AIUsage table. Keep a private backup before moving your database.

The project uses Django, SQLite, google-genai, httpx2, Pydantic and python-dotenv. The local setup was tested with Django 6.1.4 and google-genai 3.12.0. No frontend build is needed.

### Configuration

Django loads NotesApp/.env. Shell variables take precedence. Keep secrets out of Git. Restart the server after changes.

| Variable | Meaning |
| --- | --- |
| AI_PRACTICE_MODE | Set exactly on for offline responses. Other values, including an unset variable, select live mode. |
| GEMINI_API_KEY | Required for live use only. |
| AI_MODEL | Keep your configured Gemini model. It must support function calling and JSON output. |
| AI_INPUT_USD_PER_MILLION | Optional decimal USD input rate for that model. |
| AI_OUTPUT_USD_PER_MILLION | Optional decimal USD output rate for that model. |

Practice mode never needs a key. It uses fixed summary, answer and tag samples, local search excerpts and simple study previews. Generating summaries or tags saves those results, even during practice. Use a fresh demo note to protect earlier results. Editing a note leaves existing generated fields intact, so refresh them if needed.

## How it works

- notes/models.py stores notes with comma-separated tags. Templates display individual chips. notes/forms.py validates create and edit forms. notes/views.py handles requests. GET shows deletion confirmation and only a CSRF-protected POST deletes.
- notes/ai.py centralizes Gemini requests, a 30-second request timeout and friendly AIError messages. A summary and tags are saved only after success. Single-note answers stay on the page. Use notes of 1–20,000 characters and questions up to 500 characters.
- **Lesson 17** uses retrieval-augmented generation (RAG). Keyword search matches title or body directly. AI Search lets Gemini choose terms. The only declared tool is search_notes in notes/search.py. Django validates the request and searches titles, tags and bodies using the ORM. Each matching term scores 5, 3 and 1 respectively. The app returns up to five 500-character excerpts per call. It preserves the model turn, sends function responses back and permits at most three tool calls over four model requests. Pydantic validates the final JSON. Source titles and links come from retrieved records. This verifies identity, while the user still checks meaning. Keyword matching can miss synonyms or return unrelated passages.
- **Lesson 18** uses notes/metrics.py to time each feature, including failures. A context variable keeps token counters separate across requests. AI Insights groups recorded events by mode, feature and day. One search produces one event, summing provider counts across turns. Prompt, candidate and total token fields can differ because providers may count other work. Estimated USD equals (input tokens × input rate + candidate tokens × output rate) / 1,000,000. This simple estimate omits caching, thinking fees, tiers and discounts. Missing counts or rates show N/A. Activity includes evaluations. No prompt, response, note text or key is stored in AIUsage.
- **Lesson 19** lives in notes/studio.py. From a note choose Explain Simply, Key Takeaways or Practical Example. The result appears separately, ready to copy. No study action saves changes to the note. Pydantic checks that takeaways contain one to five distinct nonblank strings of at most 300 characters each. Pydantic also validates structured tag JSON. Generated code is displayed as escaped text.
- The templates, CSS and vanilla JavaScript use linen, clay, marigold, coastal blue, olive and Aegean ink. The original hero is NotesApp/notes/static/notes/images/mediterranean-bg.jpeg. Local fonts, the SVG mark and reduced motion support keep reading pages light. AI forms work without JavaScript.

## Tests and evaluation

Run from NotesApp with the environment activated.

    python manage.py check
    python manage.py test
    python manage.py makemigrations --check --dry-run
    python manage.py findstatic notes/css/main.css notes/js/main.js notes/images/mediterranean-bg.jpeg
    python manage.py evaluate_ai

Tests use an isolated database and mocked or local AI. The default evaluation forces practice mode. It checks the fixed summary and answer stubs, tags, and the source of a search result. It reports time, available token counts and pass totals.

Only when you intend to spend Gemini quota, run `python manage.py evaluate_ai --live`. This overrides practice mode for the command. It uses a sample about Sara teaching Python on Monday and substitutes an isolated search tool with that sample. Look for Python in the summary and tags, Sara in both answers, the correct source and an admission that fees are unknown. Read every result. Keyword checks can miss paraphrases or accept incorrect claims.

### Study Studio review

| Sample note | Action | Expected live behavior |
| --- | --- | --- |
| A Python list keeps items in order. | Explain Simply | Describe ordering in everyday words. |
| Water evaporates. Vapor condenses. | Key Takeaways | Keep both facts without duplicates. |
| A loop repeats an action. | Practical Example | Show a hypothetical repeated action or short loop. |

## Limits

For local education only. Everyone with access shares one library. There are no user permissions, quotas or deployment hardening. Live requests send text to Google. Use non-sensitive content. Treat answers and examples as fallible. Do not run generated code without review. The small-library search scans matching records and relies on SQLite case matching. Large collections would need pagination and indexing.
