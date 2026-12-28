from django.conf import settings
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404, redirect, render

from .ai import AIError, ask_about_note, ask_all_notes, explain_note, suggest_tags, summarize_note
from .forms import NoteForm
from .models import Note


def note_list(request):
    query = request.GET.get("q", "").strip()[:100]
    notes = Note.objects.order_by("-created_at")
    if query:
        notes = notes.filter(title__icontains=query) | notes.filter(body__icontains=query)
    example_text = request.GET.get("example", "")[:200]
    rule_match = bool(example_text and "free money" in example_text.lower())
    return render(
        request,
        "notes/note_list.html",
        {
            "notes": notes,
            "query": query,
            "example_text": example_text,
            "rule_match": rule_match,
        },
    )


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note, "practice_mode": settings.AI_PRACTICE_MODE})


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
    return render(request, "notes/note_form.html", {"form": form, "note": note})


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.summary = summarize_note(note)
        note.save(update_fields=["summary"])
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


@require_POST
def note_explain(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        answer = explain_note(note)
        return render(request, "notes/note_detail.html", {"note": note, "answer": answer, "answer_kind": "explain", "practice_mode": settings.AI_PRACTICE_MODE})
    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    question = request.POST.get("question", "").strip()[:300]
    if not question:
        messages.error(request, "اكتب سؤالًا أولًا.")
        return redirect("note_detail", pk=note.pk)
    try:
        answer = ask_about_note(note, question)
        return render(request, "notes/note_detail.html", {"note": note, "answer": answer, "question": question, "answer_kind": "ask", "practice_mode": settings.AI_PRACTICE_MODE})
    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)


@require_POST
def note_tag(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.tags = suggest_tags(f"{note.title}\n{note.body}")
        note.save(update_fields=["tags"])
    except AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=note.pk)


def ask_notes_view(request):
    question = ""
    answer = ""
    if request.method == "POST":
        question = request.POST.get("question", "").strip()[:300]
        if not question:
            messages.error(request, "اكتب سؤالًا أولًا.")
        else:
            try:
                answer = ask_all_notes(question)
            except AIError as error:
                messages.error(request, str(error))
    return render(request, "notes/ask_notes.html", {"question": question, "answer": answer, "practice_mode": settings.AI_PRACTICE_MODE})


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        messages.success(request, "حُذفت الملاحظة.")
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})
