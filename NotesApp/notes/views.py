import re

from django.contrib.staticfiles import finders
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q
from django.views.decorators.http import require_http_methods
from .studio import ACTIONS, study
from .search import ask_all_notes
from .forms import NoteForm
from .models import Note, AIUsage
from django.db.models import Avg, Count, Sum
from django.db.models.functions import Lower, TruncDate
from .ai import summarize_note, ask_note, suggest_tags, AIError
from django.views.decorators.http import require_POST
from django.contrib import messages


def note_list(request):
    stats = Note.objects.aggregate(
        count=Count("id"), summarized=Count("id", filter=~Q(summary="")),
        tagged=Count("id", filter=~Q(tags="")))
    search_query = request.GET.get("q", "").strip()[:200]
    orders = {"newest": ("-created_at", "-pk"), "oldest": ("created_at", "pk"),
              "title": (Lower("title"), "pk")}
    sort = request.GET.get("sort")
    if sort not in orders:
        sort = "newest"
    notes = Note.objects.order_by(*orders[sort])

    if search_query:
        notes = notes.filter(
            Q(title__icontains=search_query)
            | Q(body__icontains=search_query)
        )

    return render(
        request,
        "notes/note_list.html",
        {"notes": notes, "sort": sort, "search_query": search_query, **stats, "activity": AIUsage.objects.count(),
         "photo": bool(finders.find("notes/images/mediterranean-bg.jpeg"))},
    )


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)
    return render(request, "notes/note_detail.html", {"note": note})


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)
        if form.is_valid():
            note = form.save()
            messages.success(request, "Note saved.")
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
            messages.success(request, "Changes saved.")
            return redirect("note_detail", pk=note.pk)
    else:
        form = NoteForm(instance=note)
    return render(request, "notes/note_form.html", {"form": form})


@require_http_methods(["GET", "POST"])
def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)
    if request.method == "POST":
        note.delete()
        messages.success(request, "Note deleted.")
        return redirect("note_list")
    return render(request, "notes/note_confirm_delete.html", {"note": note})

@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)

    try:
        note.summary = summarize_note(note.body)

    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)

    note.save(update_fields=["summary"])

    messages.success(request, "Summary generated successfully.")

    return redirect("note_detail", pk=note.pk)

@require_POST
def note_ask(request, pk):
    note = get_object_or_404(Note, pk=pk)

    question = request.POST.get("question", "").strip()

    if not question:
        messages.error(request, "Please enter a question.")
        return redirect("note_detail", pk=note.pk)

    try:
        answer = ask_note(note.body, question)

    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)

    return render(
        request,
        "notes/note_detail.html",
        {
            "note": note,
            "question": question,
            "answer": answer,
        }
    )

@require_POST
def note_tags(request, pk):
    note = get_object_or_404(Note, pk=pk)

    try:
        tags = suggest_tags(note.body)

        if not 3 <= len(tags) <= 5:
            raise AIError("The AI returned an invalid number of tags.")

        if any(not tag.strip() for tag in tags):
            raise AIError("The AI returned empty tags.")

        tags_text = ", ".join(tag.strip() for tag in tags)

        if len(tags_text) > 200:
            raise AIError("The generated tags are too long.")

    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)

    note.tags = tags_text
    note.save(update_fields=["tags"])

    messages.success(request, "Tags generated successfully.")

    return redirect("note_detail", pk=note.pk)


@require_http_methods(["GET", "POST"])
def ai_search(request):
    question = request.POST.get("question", "").strip()
    if request.POST.get("example"):
        question = request.POST["example"].strip()
    result = None
    if request.method == "POST":
        try:
            result = ask_all_notes(question)
        except AIError as error:
            messages.error(request, str(error))
    return render(request, "notes/search.html", {
        "question": question, "result": result, "has_notes": Note.objects.exists(),
        "examples": ["Who will design the home page?", "What is Python?"],
    })


@require_http_methods(["GET"])
def insights(request):
    practice = request.GET.get("mode") == "practice"
    rows = AIUsage.objects.filter(practice=practice)
    stats = rows.aggregate(total=Count("id"), success=Count("id", filter=Q(success=True)),
                           average=Avg("duration_ms"), tokens=Sum("total_tokens"),
                           cost=Sum("estimated_usd"), priced=Count("estimated_usd"),
                           metered=Count("total_tokens"))
    stats["failed"] = stats["total"] - stats["success"]
    days = list(rows.annotate(day=TruncDate("created_at")).values("day")
                .annotate(ms=Avg("duration_ms")).order_by("-day")[:7])
    return render(request, "notes/insights.html", {
        **stats, "practice": practice, "recent": rows.order_by("-pk")[:15],
        "features": rows.values("feature").annotate(n=Count("id")).order_by("-n"),
        "days": reversed(days) if len(days) > 1 else [],
        "peak": max((day["ms"] for day in days), default=0),
    })


@require_POST
def note_study(request, pk, action):
    note = get_object_or_404(Note, pk=pk)
    try:
        items = study(note.body, action)
    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=pk)
    blocks = []
    for item in items:
        parts = re.split(r"```[^\n`]*\n(.*?)```", item, flags=re.S) if action == "example" else [item]
        blocks.extend(("code" if i % 2 else "text", part.strip("\n"))
                      for i, part in enumerate(parts) if part.strip())
    return render(request, "notes/note_detail.html", {
        "note": note, "items": items, "blocks": blocks, "study_title": ACTIONS[action][0], "action": action,
    })
