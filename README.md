# Smart Notes | Django AI lab

| Folder | Used in |
| --- | --- |
| `lesson_02/` | Lesson 2: the next-word program |
| `lesson_06/notes_bugs/` | Lesson 6: corrected URL name, body field and CSRF token |
| `lesson_07/unsafe_view.py` | Lesson 7: unsafe code to review |
| `NotesApp/` | Lessons 4, 5 and 7 to 19: the Django app you build on |

Use Python 3.10 or newer. Tested on Python 3.14 with Django 5.2.20.
SQLite and the HTTP client for both cloud providers come with Python.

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

From the repository root with the environment active, prepare a fresh database once.

    cd NotesApp
    python manage.py migrate
    python manage.py loaddata sample_notes

Load the fixture only once. Repeating it overwrites the three sample IDs.
From NotesApp, start the development server with

    python manage.py runserver

Open http://127.0.0.1:8000 to see three sample notes.
On Windows you can instead launch runserver.cmd from the repository root.
It opens a browser on port 58590 or another available port. Keep the window
open and restart after Python edits. This is a single-user classroom app.
Keep it on localhost.

## Gemini API (optional)

The default project runs locally without keys. To try the cloud integration on
Windows from the project root, stop the previous server and run

    .\venv\Scripts\python.exe NotesApp\gemini_session.py

Enter your own [Google AI Studio key](https://aistudio.google.com/apikey) at
the hidden prompt. The launcher keeps it in that process only. Choose a
free-tier project without billing enabled, watch quotas and use sample notes.
Free-tier content can be used to improve Google products. The AI service
receives the note or matching excerpts when you submit a study action.

For persistent configuration copy .env.example to .env in the repository root.
Set AI_PROVIDER=gemini, AI_PRACTICE_MODE=off and GEMINI_API_KEY. Restart Django.
The default model is gemini-3.1-flash-lite. Keep .env out of Git.
AI_PRACTICE_MODE=on forces the standard study tools and evaluation to use
local rules.

To verify a live connection, open the sample meeting note and check that
the study panel says Gemini. Ask "Who will design the home page?" and
check for Sara. Try Summarize and check for "Summary from Gemini".
A Local label means the answer came from local rules. If the key is invalid
or the free quota is exhausted, the app displays an error without replacing
saved results. The session launcher does not configure a second terminal.

## Study tools

### Local and Claude modes

Search titles and bodies, pin notes, edit them or confirm deletion via a CSRF-protected POST.
Edits clear saved summaries and tags. Flashcards are the custom feature for lesson 19.
The default mode uses local text rules. It extracts opening sentences, frequent
words and matching excerpts, and hides a word per flashcard. No model runs in this mode.

For Claude, select AI_PROVIDER=claude and AI_PRACTICE_MODE=off in your root .env file. Set both
`ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`, then restart Django. Keep the key private.
The app calls the Messages API via Python urllib. Cloud actions incur usage charges
and send note content to Anthropic. Ask library sends a question and up to five
matching excerpts. Use practice data only.

## Verify from NotesApp

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test
    python manage.py check_ai

To test the separate lesson 6 project, run python manage.py test from lesson_06/notes_bugs.

Tests mock cloud responses. Load the three sample notes on a fresh database for
check_ai. It runs the four lesson 18 library questions in the
configured mode and makes real requests if configured. Supply --input-price and
--output-price in USD per million tokens for an estimated cost.

## Lesson exercises

- Lesson 8 includes AGENTS.md and editing. Lesson 9 adds a confirmation page and deletion tests.
- Lesson 11 uses python first_call.py for a fixed question with the selected provider.
- Lesson 12 uses python compare_models.py MODEL_A MODEL_B with two different available IDs from the configured cloud provider. This makes two real calls. Verify free-tier eligibility for each model first.
- Lessons 13-18 use Django views, local practice, Gemini REST or Claude REST. Claude uses a search tool. Gemini receives selected excerpts from Django.
- Lesson 19 adds flashcards. Open a note, choose Make flashcards, then expand a card to see the answer.

## Lesson 7 review

The example is intentionally isolated from the running app. The classroom
delete view uses a typed ID, ORM lookup with 404 handling, a confirmation page,
CSRF protection, POST and a redirect. This app has no accounts. Add ownership
checks and authentication before any multi-user deployment.
