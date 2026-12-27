from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import ai
from .forms import IdeaMixForm, NoteForm, QuestionForm
from .models import Note


def note_list(request):
    query = request.GET.get("q", "").strip()
    notes = Note.objects.order_by("-created_at")
    if query:
        notes = notes.filter(Q(title__icontains=query) | Q(body__icontains=query))
    context = {"notes": notes, "query": query}
    return render(request, "notes/note_list.html", context)


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note, "form": QuestionForm()})


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm()
    return render(request, "notes/note_form.html", {"form": form, "heading": "New note"})


def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        form = NoteForm(request.POST, instance=note)
        if form.is_valid():
            if form.has_changed() and note.summary:
                note.summary = ""  # it described the old text
                messages.info(request, "The note changed, so its old summary was removed.")
            form.save()
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm(instance=note)
    return render(request, "notes/note_form.html", {"form": form, "heading": "Edit note", "note": note})


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        messages.success(request, f"Deleted “{note.title}”.")
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})


# AI features. Each one catches AIError and shows its friendly message.


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.summary = ai.summarize(note)
        note.save(update_fields=["summary"])
    except ai.AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=pk)


@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)
    try:
        note.tags = ai.suggest_tags(note)
        note.save(update_fields=["tags"])
    except ai.AIError as error:
        messages.error(request, str(error))
    return redirect("note_detail", pk=pk)


@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)
    form = QuestionForm(request.POST)
    answer = ""
    if form.is_valid():
        try:
            answer = ai.ask_note(note, form.cleaned_data["question"])
        except ai.AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/note_detail.html", {"note": note, "form": form, "answer": answer})


def ask_notes(request):
    form = QuestionForm(request.POST or None)
    answer, sources = "", []
    if form.is_valid():
        notes = Note.objects.order_by("-created_at")
        if notes:
            try:
                answer, sources = ai.ask_all_notes(notes, form.cleaned_data["question"])
            except ai.AIError as error:
                messages.error(request, str(error))
        else:
            messages.info(request, "Write a note first, then ask about it.")
    return render(request, "notes/ask_notes.html", {"form": form, "answer": answer, "sources": sources})


def idea_mixer(request):
    """Two notes go in, one new idea comes out."""
    context = {"enough_notes": Note.objects.count() >= 2}
    if request.method == "POST":
        form = IdeaMixForm(request.POST)
        if form.is_valid():
            first, second = form.cleaned_data["first"], form.cleaned_data["second"]
            try:
                idea = ai.mix_ideas(first, second)
            except ai.AIError as error:
                messages.error(request, str(error))
            else:
                context["idea"] = idea
                # The "Save as a note" button sends these to the normal New note page.
                context["save_title"] = idea.title[:200]
                context["save_body"] = (
                    f"{idea.connection}\n\n{idea.idea}\n\n→ {idea.first_step}\n\n"
                    f"💡 {first.title} + {second.title}"
                )
    else:
        # Start with a random pair, so opening the page is already a surprise.
        pair = list(Note.objects.order_by("?")[:2])
        form = IdeaMixForm(initial=dict(zip(["first", "second"], pair)))
    context["form"] = form
    return render(request, "notes/idea_mixer.html", context)
