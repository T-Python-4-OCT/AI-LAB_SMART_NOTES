from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .ai import AIError, ask_ai, ask_all_notes, suggest_tags
from .forms import NoteForm
from .models import Note

# My own AI feature (lesson 19) is Translate: the AI translates a note into a language
# the user picks. Only these languages can be chosen, so the user cannot send other text in the prompt. languages can be chosen, so the user cannot send other text in the prompt.
LANGUAGES = ["Arabic", "English", "French", "Spanish", "Turkish", "Urdu"]
MAX_TRANSLATE_LENGTH = 5000


def note_list(request):
    query = request.GET.get("q", "").strip()
    notes = Note.objects.order_by("-created_at")
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    return render(request, "notes/note_list.html", {"notes": notes, "query": query})


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note, "languages": LANGUAGES})


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm()
    return render(request, "notes/note_form.html", {"form": form})


def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        form = NoteForm(request.POST, instance=note)
        if form.is_valid():
            form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm(instance=note)
    return render(request, "notes/note_form.html", {"form": form})


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        return redirect("note_list")
    # A GET request only shows the confirm page; it never deletes.
    return render(request, "notes/note_confirm_delete.html", {"note": note})


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    prompt = f"Summarize this note in 2 short sentences. Use plain text.\n\n{note.body}"
    try:
        note.summary = ask_ai(prompt)
        note.save()
    except AIError as error:
        # The note is not saved, so the old summary stays.
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        prompt = (
            "Answer the question using only the note below.\n"
            'If the note does not have the answer, say "The note does not say."\n'
            "Use plain text. Answer in the same language as the question.\n\n"
            f"<note>\n{note.body}\n</note>\n\n"
            f"Question: {question}"
        )
        try:
            answer = ask_ai(prompt)
        except AIError as error:
            messages.error(request, str(error))
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "languages": LANGUAGES, "question": question, "answer": answer},
    )


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        tags = suggest_tags(note.body)
        note.tags = ", ".join(tags)[:200]
        note.save()
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_translate(request, pk):
    note = get_object_or_404(Note, pk=pk)
    language = request.POST.get("language", "")
    translation = ""
    if language not in LANGUAGES:
        messages.error(request, "Choose a language from the list.")
    elif len(note.body) > MAX_TRANSLATE_LENGTH:
        messages.error(request, f"This note is too long to translate (max {MAX_TRANSLATE_LENGTH} characters).")
    else:
        prompt = (
            f"Translate the note below into {language}.\n"
            "Keep the meaning and the line breaks. Use plain text.\n"
            "Give only the translation, nothing else.\n\n"
            f"<note>\n{note.title}\n\n{note.body}\n</note>"
        )
        try:
            translation = ask_ai(prompt)
        except AIError as error:
            messages.error(request, str(error))
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "languages": LANGUAGES, "language": language, "translation": translation},
    )


def ask_notes(request):
    question = ""
    answer = ""
    # GET only shows the form; the AI runs on POST.
    if request.method == "POST":
        question = request.POST.get("question", "").strip()[:300]
        if question:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                messages.error(request, str(error))
    return render(request, "notes/ask_notes.html", {"question": question, "answer": answer})
