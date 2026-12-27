from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .ai import AIError, ask_ai, ask_all_notes, suggest_tags
from .forms import NoteForm
from .models import Note


def note_list(request):
    search_query = request.GET.get("q", "").strip()
    notes = Note.objects.order_by("-created_at")
    if search_query:
        notes = notes.filter(
            Q(title__icontains=search_query) | Q(body__icontains=search_query)
        )
    return render(
        request,
        "notes/note_list.html",
        {"notes": notes, "search_query": search_query},
    )


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    show_summary = request.GET.get("summary") == "1"
    return render(
        request,
        "notes/note_detail.html",
        {"note": note, "show_summary": show_summary},
    )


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
    return render(request, "notes/note_confirm_delete.html", {"note": note})


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    prompt = f"Summarize this note in 2 sentences.\n\nTitle: {note.title}\n\n{note.body}"
    try:
        note.summary = ask_ai(prompt)
    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)
    note.save()
    return redirect(reverse("note_detail", args=[note.pk], query={"summary": 1}))


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        tags = suggest_tags(f"{note.title}\n\n{note.body}")
    except AIError as error:
        messages.error(request, str(error))
    else:
        note.tags = ", ".join(tags)[:200]
        note.save()
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    question = request.POST.get("question", "").strip()[:300]
    answer = ""
    if question:
        prompt = (
            "Answer the question using only the note below.\n"
            'If the answer is not in the note, say "The note does not say."\n'
            "Use plain text.\n\n"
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
        {"note": note, "question": question, "answer": answer},
    )


def ask_notes(request):
    question = ""
    answer = ""
    if request.method == "POST":
        question = request.POST.get("question", "").strip()[:300]
        if question:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                messages.error(request, str(error))
    return render(
        request,
        "notes/ask_notes.html",
        {"question": question, "answer": answer},
    )
