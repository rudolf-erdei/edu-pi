"""Views for the Lessons & Games plugin."""

import asyncio
import hashlib
import json
import logging
import os
import re
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseNotAllowed,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView, TemplateView

from .forms import (
    ClassGroupForm,
    LessonEditForm,
    LessonTypeForm,
    LessonUploadForm,
    YearForm,
)
from .models import ClassGroup, Lesson, LessonType, Year

logger = logging.getLogger(__name__)

#: Long enough for a classroom sentence, short enough that the endpoint cannot
#: be used to synthesize a book.
TTS_MAX_CHARS = 300
DEFAULT_TTS_VOICE = "ro-RO-AlinaNeural"


def _tts_cache_dir() -> Path:
    configured = getattr(settings, "LESSON_TTS_CACHE_DIR", None)
    return Path(configured) if configured else Path(settings.BASE_DIR) / "cache" / "tts"


def tts_speech(request):
    """Female Romanian speech for the games, cached on disk.

    Browsers on the Pi and on many laptops only expose the male Romanian voice,
    which is why the games ask this endpoint first and fall back to the
    browser's own voice when it fails (offline, or edge-tts unavailable).
    """
    text = (request.GET.get("text") or "").strip()
    if not text or len(text) > TTS_MAX_CHARS:
        return HttpResponseBadRequest("text must be 1..%d characters" % TTS_MAX_CHARS)

    voice = getattr(settings, "LESSON_TTS_VOICE", DEFAULT_TTS_VOICE)
    cache_dir = _tts_cache_dir()
    key = hashlib.sha256(("%s|%s" % (voice, text)).encode("utf-8")).hexdigest()
    path = cache_dir / ("%s.mp3" % key)

    if not path.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        temporary = cache_dir / (".%s.part" % key)

        def synthesize_edge() -> None:
            import edge_tts

            async def run() -> None:
                communicate = edge_tts.Communicate(text, voice)
                with temporary.open("wb") as handle:
                    async for chunk in communicate.stream():
                        if chunk.get("type") == "audio":
                            handle.write(chunk["data"])

            asyncio.run(run())

        def synthesize_gtts() -> None:
            from gtts import gTTS

            # gTTS picks its own extension from the path; .part would make it
            # write a WAV-named file, so save to a .mp3 sibling first.
            mp3 = temporary.with_suffix(".mp3")
            gTTS(text=text, lang="ro").save(str(mp3))
            os.replace(mp3, temporary)

        try:
            try:
                synthesize_edge()
            except Exception as error:
                # Microsoft's endpoint answers 403 from some networks/hosts;
                # Google's Romanian voice is female too and is the fallback.
                logger.warning("edge-tts failed (%s); trying gTTS", error)
                synthesize_gtts()
            os.replace(temporary, path)
        except Exception as error:
            logger.warning("TTS synthesis failed: %s", error)
            try:
                temporary.unlink()
            except OSError:
                pass
            return HttpResponse(status=503)

    response = FileResponse(path.open("rb"), content_type="audio/mpeg")
    response["Cache-Control"] = "public, max-age=86400"
    return response


class IndexView(TemplateView):
    """The shelf: every year with how much is filed under it."""

    template_name = "lesson_library/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["years"] = Year.objects.annotate(
            class_count=Count("classes", distinct=True),
            lesson_count=Count("classes__lessons", distinct=True),
        )
        # Until a year and a class exist, an upload has nowhere to go; the page
        # points at the config page instead of offering a form that cannot work.
        context["has_classes"] = ClassGroup.objects.exists()
        return context


class YearView(DetailView):
    """One year: its classes."""

    model = Year
    template_name = "lesson_library/year.html"
    context_object_name = "year"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["classes"] = self.object.classes.annotate(
            lesson_count=Count("lessons")
        )
        return context


class ClassGroupView(DetailView):
    """One class: its items, filterable by type."""

    model = ClassGroup
    template_name = "lesson_library/class_group.html"
    context_object_name = "class_group"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["types"] = LessonType.objects.annotate(
            count=Count(
                "lessons", filter=Q(lessons__class_group=self.object)
            )
        )
        selected = self.request.GET.get("type")
        selected_type = int(selected) if selected and selected.isdigit() else None
        lessons = self.object.lessons.select_related("lesson_type")
        if selected_type is not None:
            lessons = lessons.filter(lesson_type_id=selected_type)
        context["lessons"] = lessons
        context["selected_type"] = selected_type
        context["total_count"] = self.object.lessons.count()
        return context


class ItemView(DetailView):
    """One item: its breadcrumb and the uploaded document in an iframe."""

    model = Lesson
    template_name = "lesson_library/item.html"
    context_object_name = "lesson"


def item_play(request, pk):
    """Serve the uploaded file itself.

    `X-Frame-Options: SAMEORIGIN` is set here because Django's clickjacking
    middleware defaults to DENY, which would leave the item page's iframe
    blank. The file is teacher-authored and trusted (no sandbox by decision),
    but `nosniff` keeps a browser from reinterpreting it as another type.
    """
    lesson = get_object_or_404(Lesson, pk=pk)
    path = lesson.file.path if lesson.file else ""
    if not path or not os.path.exists(path):
        raise Http404("The uploaded file is missing")
    response = FileResponse(
        open(path, "rb"), content_type="text/html; charset=utf-8"
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["X-Frame-Options"] = "SAMEORIGIN"
    return response


class ItemEditView(View):
    """Change an item's labels or replace its file."""

    template_name = "lesson_library/item_edit.html"

    def get_lesson(self) -> Lesson:
        return get_object_or_404(Lesson, pk=self.kwargs["pk"])

    def get(self, request, pk):
        lesson = self.get_lesson()
        form = LessonEditForm(
            initial={
                "title": lesson.title,
                "description": lesson.description,
                "year": lesson.class_group.year_id,
                "class_group": lesson.class_group_id,
                "lesson_type": lesson.lesson_type_id,
            }
        )
        return render(request, self.template_name, {"lesson": lesson, "form": form})

    def post(self, request, pk):
        lesson = self.get_lesson()
        form = LessonEditForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(
                request, self.template_name, {"lesson": lesson, "form": form},
                status=400,
            )

        cleaned = form.cleaned_data
        replacement = cleaned.get("file")
        old_file = lesson.file if replacement else None

        with transaction.atomic():
            lesson.title = cleaned["title"]
            lesson.description = cleaned["description"]
            lesson.class_group = cleaned["class_group"]
            lesson.lesson_type = cleaned["lesson_type"]
            if replacement:
                lesson.file = replacement
                lesson.original_filename = replacement.name
                lesson.size_bytes = replacement.size
                lesson.external_refs = form.external_hosts
            lesson.save()

        if old_file:
            # Deleted only after the new file is safely stored, so a failed
            # save cannot leave the item pointing at nothing.
            old_file.delete(save=False)

        messages.success(request, _("Item saved."))
        return redirect("lesson_library:class_group", pk=lesson.class_group_id)


def item_delete(request, pk):
    """Delete one item; its file goes with it through the post_delete signal."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    lesson = get_object_or_404(Lesson, pk=pk)
    group_id = lesson.class_group_id
    lesson.delete()
    messages.success(request, _("Item deleted."))
    return redirect("lesson_library:class_group", pk=group_id)


#: Tail words that mark a revision rather than a new topic. "Game 2" is not
#: here on purpose: a sequel is a different game, a "v2" is the same one.
_VERSION_WORDS = {"final", "fixed", "copy", "rev", "revision", "version"}


def _item_key(title: str) -> str:
    """The title with version markers removed, for matching re-uploads.

    Teachers often save a fixed file as "game_v2.html" or "game final.html",
    and the title follows the file name. Without this the new upload became a
    second item. Only clear version markers are stripped; a trailing bare
    number stays, so "Game 2" remains a different game.
    """
    text = re.sub(r"\(\s*\d+\s*\)", " ", title.lower())
    tokens = re.sub(r"[^a-z0-9]+", " ", text).strip().split()
    while tokens:
        last = tokens[-1]
        if last in _VERSION_WORDS or re.fullmatch(r"v\d+", last):
            tokens.pop()
            continue
        if len(tokens) > 1 and tokens[-2] in {"v", "version", *_VERSION_WORDS}:
            if last.isdigit():
                tokens.pop()
                continue
        break
    return " ".join(tokens)


def _find_replacement(cleaned, title: str):
    """The item this upload updates, if any: newest exact title, else by key."""
    candidates = Lesson.objects.filter(
        class_group=cleaned["class_group"],
        lesson_type=cleaned["lesson_type"],
    ).order_by("-created_at")
    exact = candidates.filter(title__iexact=title).first()
    if exact:
        return exact
    key = _item_key(title)
    if not key:
        return None
    for candidate in candidates:
        if _item_key(candidate.title) == key:
            return candidate
    return None


class UploadView(View):
    """Upload one HTML file with the labels that lead back to it."""

    template_name = "lesson_library/upload.html"

    def dispatch(self, request, *args, **kwargs):
        # An upload cannot be filed until a year and a class exist, so the form
        # is not shown at all — its selects would both be empty.
        if not ClassGroup.objects.exists():
            messages.error(
                request,
                _("Add a year and a class in the settings before uploading."),
            )
            return redirect("lesson_library:config")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        initial = {}
        year = request.GET.get("year", "")
        group = request.GET.get("class_group") or request.GET.get("class", "")
        if year.isdigit():
            initial["year"] = int(year)
        if group.isdigit():
            initial["class_group"] = int(group)
        return render(request, self.template_name, {"form": LessonUploadForm(initial=initial)})

    def post(self, request):
        form = LessonUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(
                request, self.template_name, {"form": form}, status=400
            )

        cleaned = form.cleaned_data
        uploaded = cleaned["file"]

        # Re-uploading under the same title, class and type means "here is the
        # fixed version", not "file a second copy". The item is updated in
        # place so its link, bookmarks and history keep working; a different
        # title (or another class/type) is still a new item.
        existing = _find_replacement(cleaned, cleaned["title"])

        if existing:
            lesson = existing
            old_file = lesson.file if lesson.file else None
            with transaction.atomic():
                lesson.title = cleaned["title"]
                lesson.description = cleaned["description"]
                lesson.original_filename = uploaded.name
                lesson.size_bytes = uploaded.size
                lesson.external_refs = form.external_hosts
                lesson.file = uploaded
                lesson.save()
            if old_file:
                # After the new file is stored, as in the edit view.
                old_file.delete(save=False)
            messages.success(
                request, _("Item updated — the previous file was replaced.")
            )
        else:
            lesson = Lesson(
                title=cleaned["title"],
                description=cleaned["description"],
                class_group=cleaned["class_group"],
                lesson_type=cleaned["lesson_type"],
                original_filename=uploaded.name,
                size_bytes=uploaded.size,
                external_refs=form.external_hosts,
            )
            lesson.file = uploaded
            lesson.save()
            messages.success(request, _("Item uploaded."))
        if form.external_hosts:
            messages.warning(
                request,
                _(
                    "This item loads files from: %(hosts)s. "
                    "It needs internet access."
                )
                % {"hosts": ", ".join(form.external_hosts)},
            )
        return redirect("lesson_library:class_group", pk=lesson.class_group_id)


class ConfigView(TemplateView):
    """Manage years, the classes inside them, and the type list."""

    template_name = "lesson_library/config.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["years"] = Year.objects.prefetch_related("classes")
        context["types"] = LessonType.objects.all()
        context["year_form"] = YearForm()
        context["class_form"] = ClassGroupForm()
        context["type_form"] = LessonTypeForm()
        context["ai_prompt_lines"] = _ai_prompt_lines()
        return context


def _ai_prompt_lines() -> list:
    """The copy-paste prompt for an AI assistant, one line per message.

    Kept as translated lines rather than one block so every sentence has its
    own catalogue entry and the teacher's copy has real line breaks. The
    palette values are Tinko's; the bracketed fields are the teacher's to
    replace.
    """
    return [
        _(
            "You are helping a teacher build a classroom game for Tinko."
        ),
        _(
            "Output one complete HTML file and nothing else — no explanation, no markdown code fences."
        ),
        _(
            "Put all HTML, CSS and JavaScript in that single file: <style> for CSS, <script> for JavaScript. No separate files, no build step."
        ),
        _(
            "Tailwind CSS may be loaded from https://cdn.tailwindcss.com. If the game must work without internet, use plain CSS instead."
        ),
        _(
            "Match Tinko's palette: primary #1B5E43, accent #F2B233, paper #F7F6F1, ink #1F2937, success #2E7D5B, danger #C0392B. Define them as CSS variables and keep the design calm and readable."
        ),
        _(
            "Make it touch friendly: big tap targets and large type, designed for a classroom tablet or TV. No hover-only controls."
        ),
        _(
            "Keep all state in the page. Use localStorage for scores and progress; no fetch, no server, no API keys."
        ),
        _(
            "Include a title, one line of instructions, a Start/Restart button, and a score or progress display."
        ),
        _(
            "Do not load external images, fonts or sounds; use emoji or inline data URIs."
        ),
        _(
            "Write the visible text in Romanian unless I ask for another language."
        ),
        _(
            "Replace the bracketed fields: subject [SUBJECT], grade [GRADE], topic [TOPIC]."
        ),
        _(
            "The file must open and run with no console errors."
        ),
    ]


def _next_sort(queryset) -> int:
    """The order a new row gets: last place."""
    last = queryset.order_by("-sort_order").values_list("sort_order", flat=True).first()
    return 0 if last is None else last + 1


def _require_post(request):
    return None if request.method == "POST" else HttpResponseNotAllowed(["POST"])


def year_add(request):
    refused = _require_post(request)
    if refused:
        return refused
    form = YearForm(request.POST)
    if form.is_valid():
        year = form.save(commit=False)
        year.sort_order = _next_sort(Year.objects.all())
        year.save()
        messages.success(request, _("Year added."))
    else:
        messages.error(request, _("A year with that name already exists."))
    return redirect("lesson_library:config")


def year_rename(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    year = get_object_or_404(Year, pk=pk)
    form = YearForm(request.POST, instance=year)
    if form.is_valid():
        form.save()
        messages.success(request, _("Year saved."))
    else:
        messages.error(request, _("A year with that name already exists."))
    return redirect("lesson_library:config")


def year_delete(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    year = get_object_or_404(Year, pk=pk)
    count = year.classes.count()
    if count:
        messages.error(
            request,
            gettext("Cannot delete “%(name)s”: %(count)s classes still use it.")
            % {"name": year.name, "count": count},
        )
    else:
        year.delete()
        messages.success(request, _("Year deleted."))
    return redirect("lesson_library:config")


def class_add(request):
    refused = _require_post(request)
    if refused:
        return refused
    form = ClassGroupForm(request.POST)
    if form.is_valid():
        group = form.save(commit=False)
        group.sort_order = _next_sort(group.year.classes.all())
        group.save()
        messages.success(request, _("Class added."))
    else:
        messages.error(request, _("A class with that name already exists in this year."))
    return redirect("lesson_library:config")


def class_rename(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    group = get_object_or_404(ClassGroup, pk=pk)
    previous_year_id = group.year_id
    form = ClassGroupForm(request.POST, instance=group)
    if form.is_valid():
        group = form.save(commit=False)
        if group.year_id != previous_year_id:
            # Moved to another year: it joins the end of its new list.
            group.sort_order = _next_sort(group.year.classes.all())
        group.save()
        messages.success(request, _("Class saved."))
    else:
        messages.error(request, _("A class with that name already exists in this year."))
    return redirect("lesson_library:config")


def class_delete(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    group = get_object_or_404(ClassGroup, pk=pk)
    lesson_count = group.lessons.count()
    manual_count = group.manuals.count() if hasattr(group, "manuals") else 0
    count = lesson_count + manual_count
    if count:
        messages.error(
            request,
            gettext("Cannot delete “%(name)s”: %(count)s items still use it.")
            % {"name": group.name, "count": count},
        )
    else:
        group.delete()
        messages.success(request, _("Class deleted."))
    return redirect("lesson_library:config")


def type_add(request):
    refused = _require_post(request)
    if refused:
        return refused
    form = LessonTypeForm(request.POST)
    if form.is_valid():
        lesson_type = form.save(commit=False)
        lesson_type.sort_order = _next_sort(LessonType.objects.all())
        lesson_type.save()
        messages.success(request, _("Type added."))
    else:
        messages.error(request, _("A type with that name already exists."))
    return redirect("lesson_library:config")


def type_rename(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    lesson_type = get_object_or_404(LessonType, pk=pk)
    form = LessonTypeForm(request.POST, instance=lesson_type)
    if form.is_valid():
        form.save()
        messages.success(request, _("Type saved."))
    else:
        messages.error(request, _("A type with that name already exists."))
    return redirect("lesson_library:config")


def type_delete(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    lesson_type = get_object_or_404(LessonType, pk=pk)
    count = lesson_type.lessons.count()
    if count:
        messages.error(
            request,
            gettext("Cannot delete “%(name)s”: %(count)s items still use it.")
            % {"name": lesson_type.name, "count": count},
        )
    else:
        lesson_type.delete()
        messages.success(request, _("Type deleted."))
    return redirect("lesson_library:config")


def reorder(request):
    """Save a new order, and for classes the list they were dropped into."""
    refused = _require_post(request)
    if refused:
        return refused

    try:
        payload = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"ok": False}, status=400)

    kind = payload.get("kind")
    ids = payload.get("ids")
    if (
        kind not in {"year", "class", "type"}
        or not isinstance(ids, list)
        or not all(isinstance(value, int) for value in ids)
        or len(ids) != len(set(ids))
    ):
        return JsonResponse({"ok": False}, status=400)

    if kind == "class":
        year_id = payload.get("year")
        if not isinstance(year_id, int):
            return JsonResponse({"ok": False}, status=400)
        target = get_object_or_404(Year, pk=year_id)
        groups = list(ClassGroup.objects.filter(pk__in=ids))
        if len(groups) != len(ids):
            return JsonResponse({"ok": False}, status=400)

        # The same subject may live under several years, but not twice under
        # one. Dragging a class into a year that already has that name would
        # hit the unique constraint and 500; say so instead.
        names = {group.name for group in groups}
        clash = (
            ClassGroup.objects.filter(year=target, name__in=names)
            .exclude(pk__in=ids)
            .exists()
        )
        if clash:
            return JsonResponse(
                {
                    "ok": False,
                    "error": gettext(
                        "A class with that name already exists in this year."
                    ),
                },
                status=409,
            )

        order = {pk: index for index, pk in enumerate(ids)}
        for group in groups:
            group.year = target
            group.sort_order = order[group.pk]
        try:
            ClassGroup.objects.bulk_update(groups, ["year", "sort_order"])
        except IntegrityError:
            return JsonResponse(
                {
                    "ok": False,
                    "error": gettext(
                        "A class with that name already exists in this year."
                    ),
                },
                status=409,
            )
        return JsonResponse({"ok": True})

    model = Year if kind == "year" else LessonType
    expected = set(model.objects.values_list("pk", flat=True))
    if set(ids) != expected:
        return JsonResponse({"ok": False}, status=400)
    objects = list(model.objects.filter(pk__in=ids))
    order = {pk: index for index, pk in enumerate(ids)}
    for obj in objects:
        obj.sort_order = order[obj.pk]
    model.objects.bulk_update(objects, ["sort_order"])
    return JsonResponse({"ok": True})
