# AI for Django beginners: course project

Course lessons: https://t-python-4-oct.github.io/AI-INTRODUCTION/

| Folder | Practical work |
| --- | --- |
| lesson_01 | Fixed rules and AI basics |
| lesson_02 | Small next-word program |
| lesson_03 to lesson_05 | Prompts and AI tools |
| lesson_06/notes_bugs | Three repaired Django bugs |
| lesson_07 | Note search and unsafe code review |
| lesson_08 | Agent rules and edit page |
| lesson_09 | Safe note deletion |
| lesson_10 to lesson_19 | AI stack, API examples, note features, tool search and evaluation |
| NotesApp | Main Django app |

Python 3.10 or newer is required.

## Install

From the repository folder on Windows:

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt

## Run Smart Notes

From the NotesApp folder:

    python manage.py migrate
    python manage.py loaddata sample_notes
    python manage.py runserver

Open http://127.0.0.1:8000. Search, edit, confirm-delete, summarize, explain, tag and ask-about-note features are available. AI practice mode is enabled by default and never sends note text to a provider.

## Optional AI provider setup

Copy NotesApp/.env.example to NotesApp/.env and replace the placeholder with your own Gemini API key from Google AI Studio. The app loads that file when Django starts and automatically switches to API mode when it finds a real key. Keep the file private; the repository ignores .env. The Gemini free tier has limits and may use submitted content to improve Google products, so do not send private notes. You can set AI_PRACTICE_MODE=on to keep responses local. The default Gemini model is gemini-3.5-flash-lite.

AI use sends relevant note text to the configured provider and can incur charges. No API key or paid request was used while preparing this project.

## Verification

From NotesApp:

    python manage.py check
    python manage.py makemigrations --check --dry-run
    python manage.py test

For lesson 6, run python manage.py test from lesson_06/notes_bugs. For lesson 18's real-model answer check, use python manage.py check_ai after enabling a provider and loading sample notes.

The app is a learning project. It has no user login or daily AI usage limit, so add those before public deployment.
