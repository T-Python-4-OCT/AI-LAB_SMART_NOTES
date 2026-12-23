# AI for Django beginners: course code

| Folder | Used in |
| --- | --- |
| `lesson_02/` | Lesson 2: the next-word program |
| `lesson_06/notes_bugs/` | Lesson 6: corrected URL name, body field and CSRF token |
| `lesson_07/unsafe_view.py` | Lesson 7: unsafe code to review |
| `NotesApp/` | Lessons 4, 5 and 7 to 19: the Django app you build on |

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

On Windows after setup, double-click `runserver.cmd` or run `.\runserver.cmd`
from the project root. It uses the project's virtual environment and applies
pending migrations. It opens the browser automatically and selects a free port
if 58590 is busy. Keep the terminal open and restart after Python edits.
For standard Django auto-reload on a fixed port, run `.\runserver.cmd 8001`.
For a new database, use the steps below once to load the sample notes.

    cd NotesApp
    python manage.py migrate
    python manage.py loaddata sample_notes
    python manage.py runserver

Open http://127.0.0.1:8000 in your browser. You should see three notes.

Load the fixture only once on a fresh database. Running it again overwrites the three sample IDs.
This is a single-user classroom app with a shared SQLite library. Keep it on localhost.

## Study tools

### ChatGPT with a personal account

Open a note and choose a ChatGPT action. Review the prompt, select **Copy prompt**,
open ChatGPT and send it there. Paste the answer back to save a summary or tags,
view a reply or study flashcards. **Ask library** previews matched excerpts.
The copy workflow requires no API key and does not send the text automatically.

For direct local use, install the standalone [Codex CLI](https://github.com/openai/codex#installation),
run `codex login`, choose **Sign in with ChatGPT**, and verify with `codex login status`.
Restart the terminal and launch the project again. **Run with Codex** appears on
the preview page when the native executable is on PATH, in ~/.local/bin, or in
the Windows installer directory under ~/AppData/Local/Programs/OpenAI/Codex/bin.
This uses your ChatGPT allowance. Keep this single-user app on localhost.
Summary and tag actions replace their corresponding saved fields.
Questions and cards are shown for the current request only.

### Local and Claude modes

Search titles and bodies, pin a note, or open a note to edit it and try the study tools.
Edits clear saved summaries and tags. Flashcards are the custom feature for lesson 19.
Without credentials the app uses local text rules. It extracts opening sentences, frequent
words and matching excerpts, and hides a word per flashcard. No model runs in this mode.

For Claude, copy `.env.example` to `.env` at the repository root, set both
`ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`, then restart Django. Keep the key private.
The app calls the Messages API via Python urllib. Cloud actions incur usage charges
and send note content to Anthropic. Ask library sends a question and up to five
matching excerpts. Use practice data only.

## Verify from NotesApp

    python manage.py test
    python manage.py check_ai

Tests mock cloud responses. The second command runs three example questions in the
configured mode and makes real requests if configured. Supply --input-price and
--output-price in USD per million tokens for an estimated cost.

## Lesson 7 review

Keep the unsafe example separate from the app. A real deletion view would require
POST with CSRF, an authenticated owner check, a typed ID, ORM lookup with 404
handling and a redirect. Keep secrets out of source code and avoid echoing raw input.
