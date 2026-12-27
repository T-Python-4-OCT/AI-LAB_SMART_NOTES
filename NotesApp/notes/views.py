from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .ai import AIError, ask_about_note, ask_all_notes, make_quiz, suggest_tags, summarize, translate
from .forms import NoteForm
from .models import Note
from .translations import text


def note_list(request):
    # The word the user typed in the search box (empty if they did not search).
    query = request.GET.get("q", "").strip()
    notes = Note.objects.order_by("-created_at")
    if query:
        # Keep a note if the word is in its title OR in its body.
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    return render(request, "notes/note_list.html", {"notes": notes, "query": query})


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note})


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
        # instance=note means: change this note, do not create a new one.
        form = NoteForm(request.POST, instance=note)
        if form.is_valid():
            if "body" in form.changed_data:
                note.summary = ""  # The old summary does not match the new text.
            form.save()
            messages.success(request, text("note_saved"))
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm(instance=note)
    return render(request, "notes/note_form.html", {"form": form, "note": note})


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    # Opening the page (GET) only asks. The button (POST) deletes.
    if request.method == "POST":
        note.delete()
        messages.success(request, text("note_deleted"))
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


# ---------- AI features ----------
# Each view calls one function from ai.py. If the AI fails, it raises AIError,
# and we show its friendly sentence instead of an error page.

@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.summary = summarize(note)
        note.save()
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.tags = ", ".join(suggest_tags(note))[:200]
        note.save()
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        try:
            answer = ask_about_note(note, question)
        except AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/note_detail.html", {"note": note, "question": question, "answer": answer})


@require_POST
def note_translate(request, pk):
    note = get_object_or_404(Note, pk=pk)
    translation = ""
    try:
        translation = translate(note)
    except AIError as error:
        messages.error(request, str(error))
    return render(request, "notes/note_detail.html", {"note": note, "translation": translation})


@require_POST
def note_quiz(request, pk):
    note = get_object_or_404(Note, pk=pk)
    quiz = []
    try:
        quiz = make_quiz(note)
    except AIError as error:
        messages.error(request, str(error))
    return render(request, "notes/note_detail.html", {"note": note, "quiz": quiz})


def ask_notes(request):
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        try:
            answer = ask_all_notes(question)
        except AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/ask_notes.html", {"question": question, "answer": answer})
