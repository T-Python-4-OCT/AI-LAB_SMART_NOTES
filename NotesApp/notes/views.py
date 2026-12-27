import random

from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.http import JsonResponse

from .ai import (
    AIError,
    ask_ai,
    ask_all_notes,
    suggest_tags,
    generate_term_match,
)
from .forms import NoteForm
from .models import Note


def note_list(request):
    notes = Note.objects.order_by("-created_at")
    query = request.GET.get("q", "").strip()

    if query:
        notes = notes.filter(
            Q(title__icontains=query) | Q(body__icontains=query)
        )

    return render(
        request,
        "notes/note_list.html",
        {"notes": notes, "query": query},
    )


def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk)

    return render(
        request,
        "notes/note_detail.html",
        {"note": note},
    )


def note_create(request):
    if request.method == "POST":
        form = NoteForm(request.POST)

        if form.is_valid():
            note = form.save()
            return redirect("note_detail", pk=note.pk)

    else:
        form = NoteForm()

    return render(
        request,
        "notes/note_form.html",
        {"form": form},
    )


def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk)

    if request.method == "POST":
        form = NoteForm(request.POST, instance=note)

        if form.is_valid():
            form.save()
            return redirect("note_detail", pk=note.pk)

    else:
        form = NoteForm(instance=note)

    return render(
        request,
        "notes/note_form.html",
        {"form": form, "page_title": "Edit note"},
    )


def note_delete(request, pk):
    note = get_object_or_404(Note, pk=pk)

    if request.method == "POST":
        note.delete()
        return redirect("note_list")

    return render(
        request,
        "notes/note_confirm_delete.html",
        {"note": note},
    )


@require_POST
def note_summarize(request, pk):
    note = get_object_or_404(Note, pk=pk)

    prompt = (
        "Summarize this note in Arabic in 2 short sentences. "
        f"Use plain text.\n\n{note.body}"
    )

    try:
        note.summary = ask_ai(prompt)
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
        prompt = f"""Answer the question using only the note below.
If the answer is not in the note, say "The note does not say."
Use plain text.

<note>
{note.body}
</note>

Question: {question}"""

        try:
            answer = ask_ai(prompt)

        except AIError as error:
            messages.error(request, str(error))

    return render(
        request,
        "notes/note_detail.html",
        {
            "note": note,
            "question": question,
            "answer": answer,
        },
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


def ask_notes(request):
    question = request.POST.get("question", "").strip()[:300]
    answer = ""

    if question:
        try:
            answer = ask_all_notes(question)

        except AIError as error:
            messages.error(request, str(error))

    return render(
        request,
        "notes/ask_notes.html",
        {
            "question": question,
            "answer": answer,
        },
    )


# Term Match: Generate a new game

@require_POST
def note_term_match(request, pk):
    note = get_object_or_404(Note, pk=pk)

    try:
        count = int(request.POST.get("count", 5))
        pairs = generate_term_match(note.body, count)

    except ValueError:
        messages.error(request, "Please select a valid number of terms.")
        return redirect("note_detail", pk=note.pk)

    except AIError as error:
        messages.error(request, str(error))
        return redirect("note_detail", pk=note.pk)

    terms = [
        {"id": i, "text": pair["term"]}
        for i, pair in enumerate(pairs)
    ]

    definitions = [
        {"id": i, "text": pair["definition"]}
        for i, pair in enumerate(pairs)
    ]

    random.shuffle(terms)
    random.shuffle(definitions)

    request.session["term_match"] = {
        "note_id": note.pk,
        "total": len(pairs),
        "matched": [],
        "attempts": 0,
        "definition_order": [
            item["id"] for item in definitions
        ],
    }

    return render(
        request,
        "notes/term_match.html",
        {
            "note": note,
            "terms": terms,
            "definitions": [
                {"id": i, "text": item["text"]}
                for i, item in enumerate(definitions)
            ],
            "total": len(pairs),
        },
    )


# Term Match: Check the selected pair

@require_POST
def check_term_match(request, pk):
    game = request.session.get("term_match")

    if not game or game["note_id"] != pk:
        return JsonResponse(
            {"error": "Start a new game first."},
            status=400,
        )

    try:
        term_id = int(request.POST.get("term_id", ""))
        definition_id = int(
            request.POST.get("definition_id", "")
        )

    except ValueError:
        return JsonResponse(
            {"error": "Invalid selection."},
            status=400,
        )

    total = game["total"]

    if not (
        0 <= term_id < total
        and 0 <= definition_id < total
    ):
        return JsonResponse(
            {"error": "Invalid selection."},
            status=400,
        )

    matched = game["matched"]
    original_id = game["definition_order"][definition_id]

    if term_id in matched or original_id in matched:
        return JsonResponse(
            {"error": "Already matched."},
            status=400,
        )

    game["attempts"] += 1

    correct = term_id == original_id

    if correct:
        matched.append(term_id)

    request.session["term_match"] = game

    return JsonResponse({
        "correct": correct,
        "score": len(matched),
        "total": total,
        "attempts": game["attempts"],
        "completed": len(matched) == total,
    })