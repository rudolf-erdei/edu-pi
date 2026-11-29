"""Tests for the Manuals plugin."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from plugins.edupi.manuals.forms import ManualUploadForm
from plugins.edupi.manuals.models import Manual, manual_upload_path
from plugins.edupi.lesson_library.models import ClassGroup, Year

pytestmark = pytest.mark.django_db


def test_upload_path_is_random_and_pdf():
    class Fake:
        pass

    first = manual_upload_path(Fake(), "Manual 5.PDF")
    second = manual_upload_path(Fake(), "Manual 5.PDF")
    assert first.startswith("manuals/") and first.endswith(".pdf")
    assert first != second


def test_manuals_order_by_title_then_id():
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    later = Manual.objects.create(title="Zed", description="d", subject=subject)
    earlier = Manual.objects.create(title="Alpha", description="d", subject=subject)
    assert list(Manual.objects.all()) == [earlier, later]


def test_subject_reverse_manager_lists_its_manuals():
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    manual = Manual.objects.create(title="Book", description="d", subject=subject)
    assert list(subject.manuals.all()) == [manual]


def test_plugin_declares_its_dependency_and_url():
    from plugins.edupi.manuals.plugin import Plugin

    plugin = Plugin("plugins.edupi.manuals")
    assert plugin.requires == ["plugins.edupi.lesson_library"]
    assert plugin.get_namespace() == "edupi.manuals"


PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def _pdf(name="manual.pdf", content=PDF_BYTES):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


def _form(year_obj, subject_obj, **overrides):
    data = {
        "title": "",
        "description": "A maths manual",
        "publisher": "Editura",
        "year": year_obj.pk,
        "subject": subject_obj.pk,
        **overrides,
    }
    return ManualUploadForm(data=data, files={"file": _pdf()})


def test_upload_form_defaults_title_from_pdf_name():
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    form = _form(year, subject)
    assert form.is_valid(), form.errors
    assert form.cleaned_data["title"] == "manual"


def test_upload_form_rejects_missing_description():
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    form = _form(year, subject, description="")
    assert not form.is_valid() and "description" in form.errors


def test_upload_form_rejects_non_pdf_and_missing_header():
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    bad_ext = ManualUploadForm(
        data={"title": "T", "description": "D", "year": year.pk, "subject": subject.pk},
        files={
            "file": SimpleUploadedFile(
                "book.docx", b"%PDF-1.4", content_type="application/msword"
            )
        },
    )
    assert not bad_ext.is_valid() and "file" in bad_ext.errors

    bad_header = ManualUploadForm(
        data={"title": "T", "description": "D", "year": year.pk, "subject": subject.pk},
        files={
            "file": SimpleUploadedFile(
                "book.pdf", b"not a pdf", content_type="application/pdf"
            )
        },
    )
    assert not bad_header.is_valid() and "file" in bad_header.errors


def test_upload_form_rejects_oversized_pdf(monkeypatch):
    monkeypatch.setattr("plugins.edupi.manuals.forms.MAX_PDF_BYTES", 8)
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    form = ManualUploadForm(
        data={"title": "T", "description": "D", "year": year.pk, "subject": subject.pk},
        files={"file": _pdf(content=PDF_BYTES + b"x")},
    )
    assert not form.is_valid() and "file" in form.errors


def test_upload_form_rejects_a_subject_from_another_year():
    year = Year.objects.create(name="5th year")
    other = Year.objects.create(name="6th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    wrong = ClassGroup.objects.create(year=other, name="Math")
    form = _form(year, subject, subject=wrong.pk)
    assert not form.is_valid() and "subject" in form.errors


def test_upload_form_rejects_when_free_space_is_too_low(monkeypatch):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    monkeypatch.setattr("plugins.edupi.manuals.forms.available_free_space", lambda: 1024)
    form = _form(year, subject)
    assert not form.is_valid() and "file" in form.errors


def _body(response):
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


def _manual_with_file(tmp_path, settings, name="book.pdf", content=b"%PDF-1.4\n0123456789\n%%EOF"):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    return Manual.objects.create(
        title="Book",
        description="D",
        subject=subject,
        file=SimpleUploadedFile(name, content, content_type="application/pdf"),
        original_filename=name,
        size_bytes=len(content),
    )


def test_manual_file_serves_the_whole_pdf(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    resp = client.get(reverse("manuals:manual_file", args=[manual.pk]))
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/pdf"
    assert resp["Accept-Ranges"] == "bytes"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert "inline" in resp["Content-Disposition"]
    assert _body(resp) == b"%PDF-1.4\n0123456789\n%%EOF"


def test_manual_file_serves_a_single_range(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    resp = client.get(
        reverse("manuals:manual_file", args=[manual.pk]), HTTP_RANGE="bytes=0-3"
    )
    assert resp.status_code == 206
    assert resp["Content-Range"] == "bytes 0-3/25"
    assert _body(resp) == b"%PDF"


def test_manual_file_serves_suffix_and_rejects_unsatisfiable(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    url = reverse("manuals:manual_file", args=[manual.pk])
    suffix = client.get(url, HTTP_RANGE="bytes=-3")
    assert suffix.status_code == 206 and _body(suffix) == b"EOF"
    bad = client.get(url, HTTP_RANGE="bytes=999-")
    assert bad.status_code == 416
    assert bad["Content-Range"] == "bytes */25"


def test_manual_file_head_has_no_body_and_missing_file_is_404(
    client, tmp_path, settings
):
    manual = _manual_with_file(tmp_path, settings)
    url = reverse("manuals:manual_file", args=[manual.pk])
    head = client.head(url)
    assert head.status_code == 200 and head.content == b""
    (settings.MEDIA_ROOT / manual.file.name).unlink()
    assert client.get(url).status_code == 404


def test_pdfjs_assets_are_vendored():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "static/vendor/pdfjs"
    assert (root / "pdf.min.js").stat().st_size > 100_000
    assert (root / "pdf.worker.min.js").stat().st_size > 100_000
    assert (root / "standard_fonts/LiberationSans-Regular.ttf").exists()
    assert (root / "LICENSE").exists()


def test_viewer_page_has_the_book_controls(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    page = client.get(reverse("manuals:viewer", args=[manual.pk])).content.decode()
    for marker in (
        'id="manual-viewer"',
        'id="btn-back"',
        'id="page-left"',
        'id="page-right"',
        'id="btn-prev"',
        'id="btn-next"',
        'id="page-indicator"',
        'id="btn-spread"',
        'id="btn-fullscreen"',
        'id="btn-open-pdf"',
        'id="loading"',
        'id="viewer-error"',
        'id="feature-fallback"',
        "data-manual-id",
        "data-pdf-url",
        "data-worker-url",
        "data-fonts-url",
        "data-password-message",
        "data-render-error",
        "vendor/pdfjs/pdf.min.js",
    ):
        assert marker in page
    assert "Book" in page
    assert reverse("manuals:manual_file", args=[manual.pk]) in page
    assert "tinko.manual." in page

    (settings.MEDIA_ROOT / manual.file.name).unlink()
    assert client.get(reverse("manuals:viewer", args=[manual.pk])).status_code == 200


def test_index_lists_years_with_subject_and_manual_counts(client):
    year = Year.objects.create(name="5th year")
    Year.objects.create(name="6th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(title="Book", description="D", subject=subject)
    page = client.get(reverse("manuals:index")).content.decode()
    assert "5th year" in page and "6th year" in page
    assert "1 subject" in page
    assert "1 manual" in page


def test_year_lists_only_its_own_subjects(client):
    first = Year.objects.create(name="5th year")
    second = Year.objects.create(name="6th year")
    ClassGroup.objects.create(year=first, name="Math")
    ClassGroup.objects.create(year=second, name="Biology")
    page = client.get(reverse("manuals:year", args=[first.pk])).content.decode()
    assert "Math" in page and "Biology" not in page


def test_subject_lists_its_manuals_with_title_and_description(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(
        title="Matematica 5", description="Editura Didactică, 2024", subject=subject
    )
    page = client.get(reverse("manuals:subject", args=[subject.pk])).content.decode()
    assert "Matematica 5" in page
    assert "Editura Didactică, 2024" in page
    assert reverse("manuals:viewer", args=[Manual.objects.get().pk]) in page


def test_empty_year_and_subject_render_without_errors(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    assert client.get(reverse("manuals:year", args=[year.pk])).status_code == 200
    assert client.get(reverse("manuals:subject", args=[subject.pk])).status_code == 200


def test_upload_creates_a_manual_and_redirects_to_its_subject(
    client, tmp_path, settings
):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    resp = client.post(
        reverse("manuals:upload"),
        {
            "title": "",
            "description": "A maths manual",
            "publisher": "Editura",
            "year": year.pk,
            "subject": subject.pk,
            "file": _pdf(),
        },
    )
    manual = Manual.objects.get()
    assert resp.status_code == 302
    assert resp["Location"] == reverse("manuals:subject", args=[subject.pk])
    assert manual.title == "manual"
    assert manual.description == "A maths manual"
    assert manual.file.read() == PDF_BYTES


def test_upload_without_subjects_creates_nothing(client):
    resp = client.get(reverse("manuals:upload"))
    assert resp.status_code == 302
    assert resp["Location"] == reverse("manuals:index")
    assert Manual.objects.count() == 0


def test_upload_page_has_progress_and_drop_zone(client):
    year = Year.objects.create(name="5th year")
    ClassGroup.objects.create(year=year, name="Math")
    page = client.get(reverse("manuals:upload")).content.decode()
    assert 'id="drop-zone"' in page
    assert 'id="upload-progress"' in page
    assert "XMLHttpRequest" in page and "upload.onprogress" in page


def test_invalid_upload_creates_no_row(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    resp = client.post(
        reverse("manuals:upload"),
        {
            "title": "T",
            "description": "",
            "publisher": "",
            "year": year.pk,
            "subject": subject.pk,
            "file": _pdf(),
        },
    )
    assert resp.status_code == 400
    assert Manual.objects.count() == 0


def test_edit_without_a_file_keeps_the_current_pdf(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    old_name = manual.file.name
    resp = client.post(
        reverse("manuals:manual_edit", args=[manual.pk]),
        {
            "title": "New title",
            "description": "New description",
            "publisher": "",
            "year": manual.subject.year_id,
            "subject": manual.subject_id,
        },
    )
    manual.refresh_from_db()
    assert resp.status_code == 302
    assert manual.title == "New title"
    assert manual.file.name == old_name


def test_edit_with_a_new_file_deletes_the_old_one(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings, name="old.pdf")
    old_path = settings.MEDIA_ROOT / manual.file.name
    resp = client.post(
        reverse("manuals:manual_edit", args=[manual.pk]),
        {
            "title": "T",
            "description": "D",
            "publisher": "",
            "year": manual.subject.year_id,
            "subject": manual.subject_id,
            "file": _pdf("new.pdf"),
        },
    )
    manual.refresh_from_db()
    assert resp.status_code == 302
    assert not old_path.exists()
    assert manual.file.read() == PDF_BYTES


def test_delete_removes_row_and_file(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    path = settings.MEDIA_ROOT / manual.file.name
    assert (
        client.post(reverse("manuals:manual_delete", args=[manual.pk])).status_code
        == 302
    )
    assert not Manual.objects.filter(pk=manual.pk).exists()
    assert not path.exists()
    assert (
        client.get(reverse("manuals:manual_delete", args=[manual.pk])).status_code
        == 405
    )


def test_queryset_delete_also_removes_the_file(tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings)
    path = settings.MEDIA_ROOT / manual.file.name
    Manual.objects.filter(pk=manual.pk).delete()
    assert not path.exists()


def test_config_lists_shared_years_subjects_and_storage(client, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(
        title="Book",
        description="D",
        subject=subject,
        size_bytes=5 * 1024 * 1024,
    )
    page = client.get(reverse("manuals:config")).content.decode()
    assert "5th year" in page and "Math" in page
    assert "5.0 MB" in page
    assert reverse("lesson_library:reorder") in page
    assert 'data-kind="class"' in page


def test_subject_delete_is_refused_while_it_holds_manuals(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(title="Book", description="D", subject=subject)
    resp = client.post(
        reverse("manuals:subject_delete", args=[subject.pk]), follow=True
    )
    assert ClassGroup.objects.filter(pk=subject.pk).exists()
    assert "still use it" in resp.content.decode()


def test_lessons_class_delete_is_refused_when_only_manuals_exist(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(title="Book", description="D", subject=subject)
    resp = client.post(
        reverse("lesson_library:class_delete", args=[subject.pk]), follow=True
    )
    assert ClassGroup.objects.filter(pk=subject.pk).exists()
    assert "still use it" in resp.content.decode()


def test_config_mutations_require_post(client):
    year = Year.objects.create(name="5th year")
    assert client.get(reverse("manuals:year_add")).status_code == 405
    assert client.get(reverse("manuals:year_delete", args=[year.pk])).status_code == 405


def test_config_adds_renames_and_moves_rows(client):
    year = Year.objects.create(name="5th year")
    other = Year.objects.create(name="6th year")
    client.post(reverse("manuals:year_add"), {"name": "7th year"})
    assert Year.objects.filter(name="7th year").exists()

    client.post(reverse("manuals:subject_add"), {"name": "Biology", "year": year.pk})
    subject = ClassGroup.objects.get(name="Biology")
    assert subject.year_id == year.pk

    client.post(
        reverse("manuals:subject_rename", args=[subject.pk]),
        {"name": "Biology and health", "year": other.pk},
    )
    subject.refresh_from_db()
    assert subject.name == "Biology and health"
    assert subject.year_id == other.pk


def test_year_delete_is_refused_while_subjects_exist(client):
    year = Year.objects.create(name="5th year")
    ClassGroup.objects.create(year=year, name="Math")
    resp = client.post(reverse("manuals:year_delete", args=[year.pk]), follow=True)
    assert Year.objects.filter(pk=year.pk).exists()
    assert "still use it" in resp.content.decode()


def test_manuals_settings_tab_is_declared():
    from plugins.edupi.manuals.plugin import Plugin

    plugin = Plugin("plugins.edupi.manuals")
    plugin.register()
    assert "/plugins/edupi/manuals/config/" in [
        tab["url"] for tab in plugin.get_settings_tabs()
    ]


def test_edit_page_renders_the_current_file(client, tmp_path, settings):
    manual = _manual_with_file(tmp_path, settings, name="current.pdf")
    page = client.get(reverse("manuals:manual_edit", args=[manual.pk])).content.decode()
    assert "current.pdf" in page
    assert 'name="description"' in page


def test_viewer_checks_its_features_before_using_them():
    from pathlib import Path

    path = (
        Path(__file__).resolve().parent.parent
        / "plugins/edupi/manuals/templates/manuals/viewer.html"
    )
    text = path.read_text(encoding="utf-8")
    script = text.rsplit("<script>", 1)[1]
    assert script.index("if (!hasViewer())") < script.index(
        "new window.ResizeObserver"
    )
    assert "storageWorks" in script


def test_upload_page_reports_server_validation_errors():
    from pathlib import Path

    path = (
        Path(__file__).resolve().parent.parent
        / "plugins/edupi/manuals/templates/manuals/upload.html"
    )
    text = path.read_text(encoding="utf-8")
    assert "request.responseText" in text
    assert "DOMParser" in text
    assert ".errorlist" in text


def test_shelves_show_four_cards_per_row(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(title="Book", description="D", subject=subject)
    for url in (
        reverse("manuals:index"),
        reverse("manuals:year", args=[year.pk]),
        reverse("manuals:subject", args=[subject.pk]),
    ):
        page = client.get(url).content.decode()
        assert "lg:grid-cols-4" in page, url


def test_config_page_says_one_subject_and_one_manual(client):
    year = Year.objects.create(name="5th year")
    subject = ClassGroup.objects.create(year=year, name="Math")
    Manual.objects.create(title="Book", description="D", subject=subject)

    page = client.get(reverse("manuals:config"), HTTP_ACCEPT_LANGUAGE="ro").content.decode()

    assert "1 materie" in page
    assert "1 manual" in page
    assert "1 materii" not in page
    assert "1 manuale" not in page
