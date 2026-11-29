"""Views for the Manuals plugin."""

import os

from django.http import (
    Http404,
    HttpResponse,
    HttpResponseNotAllowed,
    StreamingHttpResponse,
)
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import DetailView, TemplateView

from core.edupi_core.system.storage import free_space, human_size
from plugins.edupi.lesson_library.forms import ClassGroupForm, YearForm
from plugins.edupi.lesson_library.models import ClassGroup, Year

from .forms import ManualEditForm, ManualUploadForm
from .models import Manual

_CHUNK_BYTES = 64 * 1024


class IndexView(TemplateView):
    """The shelf: every year with its subjects and manuals."""

    template_name = "manuals/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["years"] = Year.objects.annotate(
            subject_count=Count("classes", distinct=True),
            manual_count=Count("classes__manuals", distinct=True),
        )
        context["has_subjects"] = ClassGroup.objects.exists()
        return context


class YearView(DetailView):
    """One year: its subjects."""

    model = Year
    template_name = "manuals/year.html"
    context_object_name = "year"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["subjects"] = self.object.classes.annotate(
            manual_count=Count("manuals")
        )
        return context


class SubjectView(DetailView):
    """One subject: its manuals."""

    model = ClassGroup
    template_name = "manuals/subject.html"
    context_object_name = "subject"

    def get_queryset(self):
        return ClassGroup.objects.select_related("year")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["manuals"] = self.object.manuals.select_related("subject__year")
        return context


class UploadView(View):
    """Upload one PDF with the labels that lead back to it."""

    template_name = "manuals/upload.html"

    def dispatch(self, request, *args, **kwargs):
        # An upload cannot be filed until a year and a subject exist, so the
        # form is not shown at all — both selects would be empty.
        if not ClassGroup.objects.exists():
            messages.error(
                request,
                _("Add a year and a subject in the settings before uploading."),
            )
            return redirect("manuals:index")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        initial = {}
        subject_value = request.GET.get("subject", "")
        year_value = request.GET.get("year", "")
        if subject_value.isdigit():
            subject = ClassGroup.objects.filter(pk=int(subject_value)).first()
            if subject is not None:
                initial["subject"] = subject.pk
                initial["year"] = subject.year_id
        elif year_value.isdigit():
            initial["year"] = int(year_value)
        return render(
            request, self.template_name, {"form": ManualUploadForm(initial=initial)}
        )

    def post(self, request):
        form = ManualUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(
                request, self.template_name, {"form": form}, status=400
            )

        cleaned = form.cleaned_data
        uploaded = cleaned["file"]
        manual = Manual(
            title=cleaned["title"],
            description=cleaned["description"],
            publisher=cleaned["publisher"],
            subject=cleaned["subject"],
            original_filename=uploaded.name,
            size_bytes=uploaded.size,
        )
        manual.file = uploaded
        manual.save()

        messages.success(request, _("Manual uploaded."))
        return redirect("manuals:subject", pk=manual.subject_id)


class ManualEditView(View):
    """Change a manual's labels or replace its PDF."""

    template_name = "manuals/edit.html"

    def get_manual(self) -> Manual:
        return get_object_or_404(Manual, pk=self.kwargs["pk"])

    def get(self, request, pk):
        manual = self.get_manual()
        form = ManualEditForm(
            initial={
                "title": manual.title,
                "description": manual.description,
                "publisher": manual.publisher,
                "year": manual.subject.year_id,
                "subject": manual.subject_id,
            }
        )
        return render(
            request, self.template_name, {"manual": manual, "form": form}
        )

    def post(self, request, pk):
        manual = self.get_manual()
        form = ManualEditForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(
                request,
                self.template_name,
                {"manual": manual, "form": form},
                status=400,
            )

        cleaned = form.cleaned_data
        replacement = cleaned.get("file")
        old_file = manual.file if replacement else None

        manual.title = cleaned["title"]
        manual.description = cleaned["description"]
        manual.publisher = cleaned["publisher"]
        manual.subject = cleaned["subject"]
        if replacement:
            manual.file = replacement
            manual.original_filename = replacement.name
            manual.size_bytes = replacement.size
        manual.save()

        if old_file:
            # Deleted only after the new file is safely stored, so a failed
            # save cannot leave the manual pointing at nothing.
            old_file.delete(save=False)

        messages.success(request, _("Manual saved."))
        return redirect("manuals:subject", pk=manual.subject_id)


def manual_delete(request, pk):
    """Delete one manual; its PDF goes with it through the post_delete signal."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    manual = get_object_or_404(Manual, pk=pk)
    subject_id = manual.subject_id
    manual.delete()
    messages.success(request, _("Manual deleted."))
    return redirect("manuals:subject", pk=subject_id)


class ConfigView(TemplateView):
    """Manage the shared years and subjects, and show the shelf's storage."""

    template_name = "manuals/config.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["years"] = Year.objects.prefetch_related("classes")
        context["year_form"] = YearForm()
        context["subject_form"] = ClassGroupForm()
        total = Manual.objects.aggregate(total=Sum("size_bytes"))["total"] or 0
        free = free_space(Path(str(settings.MEDIA_ROOT)))
        context["manual_total"] = human_size(total)
        context["manual_count"] = Manual.objects.count()
        context["free_space"] = human_size(free) if free is not None else "—"
        return context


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
    return redirect("manuals:config")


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
    return redirect("manuals:config")


def year_delete(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    year = get_object_or_404(Year, pk=pk)
    count = year.classes.count()
    if count:
        messages.error(
            request,
            gettext("Cannot delete “%(name)s”: %(count)s subjects still use it.")
            % {"name": year.name, "count": count},
        )
    else:
        year.delete()
        messages.success(request, _("Year deleted."))
    return redirect("manuals:config")


def subject_add(request):
    refused = _require_post(request)
    if refused:
        return refused
    form = ClassGroupForm(request.POST)
    if form.is_valid():
        subject = form.save(commit=False)
        subject.sort_order = _next_sort(subject.year.classes.all())
        subject.save()
        messages.success(request, _("Subject added."))
    else:
        messages.error(
            request, _("A subject with that name already exists in this year.")
        )
    return redirect("manuals:config")


def subject_rename(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    subject = get_object_or_404(ClassGroup, pk=pk)
    previous_year_id = subject.year_id
    form = ClassGroupForm(request.POST, instance=subject)
    if form.is_valid():
        subject = form.save(commit=False)
        if subject.year_id != previous_year_id:
            subject.sort_order = _next_sort(subject.year.classes.all())
        subject.save()
        messages.success(request, _("Subject saved."))
    else:
        messages.error(
            request, _("A subject with that name already exists in this year.")
        )
    return redirect("manuals:config")


def subject_delete(request, pk):
    refused = _require_post(request)
    if refused:
        return refused
    subject = get_object_or_404(ClassGroup, pk=pk)
    count = subject.lessons.count() + subject.manuals.count()
    if count:
        messages.error(
            request,
            gettext("Cannot delete “%(name)s”: %(count)s items still use it.")
            % {"name": subject.name, "count": count},
        )
    else:
        subject.delete()
        messages.success(request, _("Subject deleted."))
    return redirect("manuals:config")


class ViewerView(DetailView):
    """The book reader for one manual."""

    model = Manual
    template_name = "manuals/viewer.html"
    context_object_name = "manual"

    def get_queryset(self):
        return Manual.objects.select_related("subject__year")


def _parse_range(header: str, size: int) -> tuple[int, int] | None:
    """Parse one byte range.

    Returns ``(start, end)`` inclusive, or ``None`` when the header should be
    ignored and the whole file served. Raises ``ValueError`` when the range
    starts at or past the end, which becomes a ``416``.
    """
    if not header or not header.lower().startswith("bytes="):
        return None
    spec = header[6:].strip()
    if not spec or "," in spec:
        return None

    if spec.startswith("-"):
        suffix = spec[1:]
        if not suffix.isdigit():
            return None
        length = int(suffix)
        if length <= 0 or size <= 0:
            return None
        start = max(0, size - length)
        return start, size - 1

    start_text, _, end_text = spec.partition("-")
    if not start_text.isdigit():
        return None
    start = int(start_text)
    if start >= size:
        raise ValueError("range starts past the end")
    if end_text:
        if not end_text.isdigit():
            return None
        end = int(end_text)
        if end < start:
            return None
        return start, min(end, size - 1)
    return start, size - 1


def _file_chunks(path: str, start: int, length: int):
    """Yield *length* bytes from *path* beginning at *start*."""
    remaining = length
    with open(path, "rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(_CHUNK_BYTES, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _apply_file_headers(response: HttpResponse, size: int) -> None:
    response["Accept-Ranges"] = "bytes"
    response["Content-Disposition"] = "inline"
    response["X-Content-Type-Options"] = "nosniff"


def manual_file(request, pk):
    """Serve a manual's PDF, honouring a single byte range.

    pdf.js starts rendering before a large manual finishes downloading and
    does not have to hold a 100 MB file in the TV's memory, which is why
    ``FileResponse`` (no range support) is not enough here.
    """
    manual = get_object_or_404(Manual, pk=pk)
    path = manual.file.path if manual.file else ""
    if not path or not os.path.exists(path):
        raise Http404("The manual file is missing")

    size = os.path.getsize(path)
    start, end = 0, max(size - 1, 0)
    status = 200
    range_header = request.headers.get("Range")
    if range_header:
        try:
            parsed = _parse_range(range_header, size)
        except ValueError:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            _apply_file_headers(response, size)
            return response
        if parsed is not None:
            start, end = parsed
            status = 206

    length = max(end - start + 1, 0)
    response = (
        HttpResponse(status=status)
        if request.method == "HEAD"
        else StreamingHttpResponse(
            _file_chunks(path, start, length),
            status=status,
            content_type="application/pdf",
        )
    )
    if request.method == "HEAD":
        response["Content-Type"] = "application/pdf"
    response["Content-Length"] = str(length)
    if status == 206:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    _apply_file_headers(response, size)
    return response
