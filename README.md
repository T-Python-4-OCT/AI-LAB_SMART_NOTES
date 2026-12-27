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
    python manage.py migrate
    python manage.py loaddata sample_notes
    python manage.py runserver

Open http://127.0.0.1:8000 in your browser. You should see three notes.

## Turn on the AI features

Get a free Gemini API key from https://aistudio.google.com/apikey, then in the `NotesApp` folder copy
`.env.example` to `.env` and paste your key into it. Restart the server afterwards.

macOS or Linux: `cp .env.example .env`. Windows: `copy .env.example .env`.

Never commit `.env`. Git already ignores it.

## Features

| Feature | Where |
| --- | --- |
| Search, edit, delete with a confirmation page | Home page and each note |
| Summarize, suggest tags, ask about a note | Each note |
| Ask my notes: one question, answered from every note | `/ask/` |
| Idea mixer: two notes in, one new idea out | `/mix/` |
| AI news: a note for each new AI model, added while the home page is open | Home page, or `python manage.py check_news` |

All the AI code is in `NotesApp/notes/ai.py`. Run the tests, which need no API key, with
`python manage.py test`.
