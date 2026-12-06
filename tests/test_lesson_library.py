"""Tests for the Lessons & Games plugin."""

import json
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import ProtectedError
from django.urls import reverse

from plugins.edupi.lesson_library.files import external_hosts, has_html_extension
from plugins.edupi.lesson_library.forms import LessonUploadForm
from plugins.edupi.lesson_library.models import (
    ClassGroup,
    Lesson,
    LessonType,
    Year,
    lesson_upload_path,
)

pytestmark = pytest.mark.django_db


def test_upload_path_is_random_and_html():
    class Fake:
        pass

    assert lesson_upload_path(Fake(), "My Game v2.HTML").startswith("lessons/")
    assert lesson_upload_path(Fake(), "a.html").endswith(".html")
    assert lesson_upload_path(Fake(), "a.html") != lesson_upload_path(Fake(), "a.html")


def test_class_names_are_unique_within_a_year_only():
    first = Year.objects.create(name="1st year")
    second = Year.objects.create(name="2nd year")
    ClassGroup.objects.create(year=first, name="Math")
    ClassGroup.objects.create(year=second, name="Math")
    with pytest.raises(Exception):
        ClassGroup.objects.create(year=first, name="Math")


def test_year_and_type_order_by_sort_order_then_name():
    late = Year.objects.create(name="B", sort_order=2)
    early = Year.objects.create(name="A", sort_order=1)
    assert list(Year.objects.all()) == [early, late]
    type_b = LessonType.objects.create(name="Zed", sort_order=1)
    type_a = LessonType.objects.create(name="Alpha", sort_order=1)
    assert list(LessonType.objects.all()) == [type_a, type_b]


def test_plugin_registers_its_models_and_settings_tab():
    from django.utils.translation import override

    from plugins.edupi.lesson_library.plugin import Plugin

    plugin = Plugin("plugins.edupi.lesson_library")
    # Seeded type names are stored in whatever language is active at first
    # registration (the Activity Timer precedent). Django's LocaleMiddleware
    # leaves the last request's language active in the process, and another
    # test file requests the dashboard in Romanian, so pin it here.
    with override("en"):
        plugin.register()

    assert LessonType.objects.filter(name="Game").exists(), list(
        LessonType.objects.values_list("name", flat=True)
    )
    assert plugin.get_settings_tabs()[0]["url"] == (
        "/plugins/edupi/lesson_library/config/"
    )


def test_seeding_does_not_overwrite_existing_types():
    from plugins.edupi.lesson_library.plugin import Plugin

    LessonType.objects.create(name="Worksheet")
    Plugin("plugins.edupi.lesson_library").register()
    assert LessonType.objects.count() == 1


def test_deleting_a_lesson_removes_its_file(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind = LessonType.objects.create(name="Game")
    lesson = Lesson.objects.create(
        title="T",
        class_group=group,
        lesson_type=kind,
        original_filename="g.html",
        size_bytes=3,
    )
    lesson.file.save("g.html", ContentFile(b"<p>"), save=True)
    path = lesson.file.path

    Lesson.objects.filter(pk=lesson.pk).delete()

    import os

    assert not os.path.exists(path)


def test_a_type_in_use_cannot_be_deleted():
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind = LessonType.objects.create(name="Game")
    Lesson.objects.create(
        title="T",
        class_group=group,
        lesson_type=kind,
        original_filename="g.html",
        size_bytes=1,
    )
    with pytest.raises(ProtectedError):
        kind.delete()


def test_external_hosts_keeps_distinct_hosts_in_order():
    text = (
        '<script src="https://cdn.tailwindcss.com/x.js"></script>'
        '<link href="https://cdn.tailwindcss.com/y.css">'
        '<img src="http://fonts.example.com/a">'
        '<a href="/local">x</a><img src="data:image/png;base64,AA">'
    )
    assert external_hosts(text) == [
        "https://cdn.tailwindcss.com",
        "http://fonts.example.com",
    ]


def test_external_hosts_is_capped():
    text = " ".join(f"https://h{i}.example/x" for i in range(30))
    assert len(external_hosts(text)) == 20


def test_extension_check_is_case_insensitive():
    assert has_html_extension("Game.HTML")
    assert has_html_extension("lesson.htm")
    assert not has_html_extension("game.txt")
    assert not has_html_extension("no-extension")


def _form(**overrides):
    year = Year.objects.create(name=f"Y{Year.objects.count()}")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Worksheet")
    data = {
        "title": "",
        "description": "",
        "year": year.pk,
        "class_group": group.pk,
        "lesson_type": kind.pk,
    }
    data.update(overrides.pop("data", {}))
    files = {
        "file": SimpleUploadedFile(
            overrides.pop("name", "My Game.html"),
            overrides.pop(
                "content",
                b"<html><script src='https://cdn.example/a.js'></script></html>",
            ),
        )
    }
    return LessonUploadForm(data, files), year, group


def test_upload_form_defaults_title_from_filename():
    form, _, _ = _form(name="Fractions Quiz.html")
    assert form.is_valid(), form.errors
    assert form.cleaned_data["title"] == "Fractions Quiz"
    assert form.external_hosts == ["https://cdn.example"]


def test_upload_form_rejects_non_html_and_oversized_files():
    form, _, _ = _form(name="game.txt")
    assert not form.is_valid() and "file" in form.errors

    form, _, _ = _form(name="game.html", content=b"x" * (10 * 1024 * 1024 + 1))
    assert not form.is_valid() and "file" in form.errors


def test_upload_form_rejects_a_class_from_another_year():
    form, year, _ = _form()
    other_year = Year.objects.create(name="Other")
    other_class = ClassGroup.objects.create(year=other_year, name="Math")
    form.data = {**form.data, "class_group": other_class.pk}
    assert not form.is_valid()
    assert "class_group" in form.errors


def test_upload_form_accepts_uppercase_extension_and_unicode_name():
    form, _, _ = _form(name="Lecția 1.HTML")
    assert form.is_valid(), form.errors
    assert form.cleaned_data["title"] == "Lecția 1"


def test_upload_form_rejects_a_file_with_no_extension():
    form, _, _ = _form(name="game")
    assert not form.is_valid() and "file" in form.errors


def test_index_lists_years_with_counts(client):
    year = Year.objects.create(name="1st year", sort_order=1)
    empty = Year.objects.create(name="9th year", sort_order=2)
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")
    Lesson.objects.create(
        title="Fractions",
        class_group=group,
        lesson_type=kind,
        original_filename="f.html",
        size_bytes=1,
    )
    page = client.get(reverse("lesson_library:index")).content.decode()
    assert "1st year" in page and "9th year" in page
    assert "Fractions" not in page
    assert empty.classes.count() == 0


def test_year_page_shows_only_that_years_classes(client):
    first = Year.objects.create(name="1st year")
    second = Year.objects.create(name="2nd year")
    ClassGroup.objects.create(year=first, name="Math")
    ClassGroup.objects.create(year=second, name="Languages")
    page = client.get(reverse("lesson_library:year", args=[first.pk])).content.decode()
    assert "Math" in page and "Languages" not in page


def test_class_page_lists_items_newest_first_and_filters_by_type(client):
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    game, _ = LessonType.objects.get_or_create(name="Game")
    lesson, _ = LessonType.objects.get_or_create(name="Lesson")
    older = Lesson.objects.create(
        title="Older",
        class_group=group,
        lesson_type=game,
        original_filename="a.html",
        size_bytes=1,
    )
    newer = Lesson.objects.create(
        title="Newer",
        class_group=group,
        lesson_type=lesson,
        original_filename="b.html",
        size_bytes=1,
    )
    page = client.get(
        reverse("lesson_library:class_group", args=[group.pk])
    ).content.decode()
    assert page.index("Newer") < page.index("Older")

    filtered = client.get(
        reverse("lesson_library:class_group", args=[group.pk]) + f"?type={game.pk}"
    ).content.decode()
    assert "Older" in filtered and "Newer" not in filtered


def test_empty_states_render(client):
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    assert (
        client.get(reverse("lesson_library:class_group", args=[group.pk])).status_code
        == 200
    )


def test_index_points_to_config_when_nothing_is_configured(client):
    page = client.get(reverse("lesson_library:index")).content.decode()
    assert reverse("lesson_library:config") in page


def _lesson_with_file(settings, tmp_path, content=b"<html>hello</html>"):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")
    lesson = Lesson.objects.create(
        title="Fractions",
        class_group=group,
        lesson_type=kind,
        original_filename="f.html",
        size_bytes=len(content),
    )
    lesson.file.save("f.html", ContentFile(content), save=True)
    return lesson


def test_item_page_embeds_the_file(client, settings, tmp_path):
    lesson = _lesson_with_file(settings, tmp_path)
    page = client.get(
        reverse("lesson_library:item", args=[lesson.pk])
    ).content.decode()
    assert reverse("lesson_library:item_play", args=[lesson.pk]) in page
    assert "<iframe" in page
    assert "Fractions" in page


def test_play_serves_html_with_frame_and_sniff_headers(client, settings, tmp_path):
    lesson = _lesson_with_file(settings, tmp_path)
    resp = client.get(reverse("lesson_library:item_play", args=[lesson.pk]))
    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("text/html")
    assert resp["X-Frame-Options"] == "SAMEORIGIN"
    assert resp["X-Content-Type-Options"] == "nosniff"
    assert b"hello" in b"".join(resp.streaming_content)


def test_play_is_404_when_the_file_is_gone(client, settings, tmp_path):
    lesson = _lesson_with_file(settings, tmp_path)
    import os

    os.remove(lesson.file.path)
    assert (
        client.get(reverse("lesson_library:item_play", args=[lesson.pk])).status_code
        == 404
    )


def test_item_page_still_renders_when_the_file_is_gone(client, settings, tmp_path):
    lesson = _lesson_with_file(settings, tmp_path)
    import os

    os.remove(lesson.file.path)
    assert (
        client.get(reverse("lesson_library:item", args=[lesson.pk])).status_code == 200
    )


def _upload_payload(group, kind, **overrides):
    year = group.year
    return {
        "file": SimpleUploadedFile(
            overrides.pop("name", "quiz.html"),
            overrides.pop("content", b"<html>ok</html>"),
            content_type="text/html",
        ),
        "title": overrides.pop("title", "Quiz"),
        "description": overrides.pop("description", ""),
        "year": year.pk,
        "class_group": group.pk,
        "lesson_type": kind.pk,
        **overrides,
    }


def test_upload_creates_the_item_and_stores_the_file(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")

    resp = client.post(reverse("lesson_library:upload"), _upload_payload(group, kind))

    lesson = Lesson.objects.get()
    assert resp.status_code == 302
    assert lesson.title == "Quiz"
    assert lesson.original_filename == "quiz.html"
    assert lesson.file.path.startswith(str(tmp_path))
    assert lesson.file.path.endswith(".html")


def test_upload_warns_about_external_refs(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")

    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(
            group,
            kind,
            content=b"<script src='https://cdn.example/x.js'></script>",
        ),
    )
    assert Lesson.objects.get().external_refs == ["https://cdn.example"]


def test_upload_prefills_year_and_class(client):
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    LessonType.objects.get_or_create(name="Game")
    page = client.get(
        reverse("lesson_library:upload") + f"?year={year.pk}&class={group.pk}"
    ).content.decode()
    assert f'value="{group.pk}" selected' in page


def test_upload_redirects_to_config_when_no_class_exists(client):
    resp = client.get(reverse("lesson_library:upload"))
    assert resp.status_code == 302
    assert resp["Location"].startswith(reverse("lesson_library:config"))


def test_the_file_input_is_reachable_by_tapping_it(client):
    year = Year.objects.create(name="1st year")
    ClassGroup.objects.create(year=year, name="Math")
    LessonType.objects.get_or_create(name="Game")
    page = client.get(reverse("lesson_library:upload")).content.decode()
    assert 'for="id_file"' in page and 'type="file"' in page


def test_reuploading_the_same_title_replaces_the_file_in_place(client, settings, tmp_path):
    """A teacher uploading a fixed version means "update", not "add another"."""
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")

    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(group, kind, content=b"<html>old</html>"),
    )
    lesson = Lesson.objects.get()
    old_path = lesson.file.path
    old_id = lesson.pk

    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(
            group,
            kind,
            content=b"<html>new</html>",
            description="fixed version",
        ),
    )

    page = client.get(
        reverse("lesson_library:class_group", args=[group.pk])
    ).content.decode()
    assert "Item updated" in page

    lesson = Lesson.objects.get()
    assert lesson.pk == old_id
    assert lesson.description == "fixed version"
    assert lesson.size_bytes == len(b"<html>new</html>")
    with open(lesson.file.path, "rb") as handle:
        assert handle.read() == b"<html>new</html>"
    assert not Path(old_path).exists()


def test_the_same_title_in_another_type_or_class_is_a_different_item(
    client, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    other_group = ClassGroup.objects.create(year=year, name="Science")
    game, _ = LessonType.objects.get_or_create(name="Game")
    lesson_type, _ = LessonType.objects.get_or_create(name="Lesson")

    client.post(reverse("lesson_library:upload"), _upload_payload(group, game))
    client.post(reverse("lesson_library:upload"), _upload_payload(group, lesson_type))
    client.post(reverse("lesson_library:upload"), _upload_payload(other_group, game))

    assert Lesson.objects.count() == 3


def test_edit_without_a_file_keeps_it(client, settings, tmp_path):
    lesson = _lesson_with_file(settings, tmp_path)
    old = lesson.file.path
    kind = lesson.lesson_type
    resp = client.post(
        reverse("lesson_library:item_edit", args=[lesson.pk]),
        {
            "title": "Renamed",
            "description": "d",
            "year": lesson.class_group.year_id,
            "class_group": lesson.class_group_id,
            "lesson_type": kind.pk,
        },
    )
    lesson.refresh_from_db()
    assert resp.status_code == 302
    assert lesson.title == "Renamed"
    assert lesson.file.path == old


def test_edit_with_a_new_file_replaces_and_deletes_the_old_one(
    client, settings, tmp_path
):
    lesson = _lesson_with_file(settings, tmp_path)
    old = lesson.file.path
    resp = client.post(
        reverse("lesson_library:item_edit", args=[lesson.pk]),
        {
            "title": "T",
            "description": "",
            "year": lesson.class_group.year_id,
            "class_group": lesson.class_group_id,
            "lesson_type": lesson.lesson_type_id,
            "file": SimpleUploadedFile(
                "new.html", b"<html>new</html>", content_type="text/html"
            ),
        },
    )
    lesson.refresh_from_db()
    import os

    assert resp.status_code == 302
    assert lesson.file.path != old and not os.path.exists(old)
    assert lesson.size_bytes == len(b"<html>new</html>")
    assert lesson.original_filename == "new.html"


def test_delete_removes_the_row_and_the_file_and_is_post_only(
    client, settings, tmp_path
):
    lesson = _lesson_with_file(settings, tmp_path)
    path = lesson.file.path
    assert (
        client.get(
            reverse("lesson_library:item_delete", args=[lesson.pk])
        ).status_code
        == 405
    )
    resp = client.post(reverse("lesson_library:item_delete", args=[lesson.pk]))
    assert resp.status_code == 302
    assert not Lesson.objects.filter(pk=lesson.pk).exists()
    import os

    assert not os.path.exists(path)


def test_config_shows_years_classes_and_types(client):
    year = Year.objects.create(name="1st year")
    ClassGroup.objects.create(year=year, name="Math")
    LessonType.objects.get_or_create(name="Game")
    page = client.get(reverse("lesson_library:config")).content.decode()
    assert "1st year" in page and "Math" in page and "Game" in page


def test_config_adds_and_renames_a_year(client):
    client.post(reverse("lesson_library:year_add"), {"name": "1st year"})
    year = Year.objects.get(name="1st year")
    client.post(
        reverse("lesson_library:year_rename", args=[year.pk]), {"name": "First year"}
    )
    year.refresh_from_db()
    assert year.name == "First year"


def test_a_year_with_classes_cannot_be_deleted(client):
    year = Year.objects.create(name="1st year")
    ClassGroup.objects.create(year=year, name="Math")
    client.post(reverse("lesson_library:year_delete", args=[year.pk]))
    assert Year.objects.filter(pk=year.pk).exists()


def test_a_class_can_be_moved_to_another_year(client):
    first = Year.objects.create(name="1st year")
    second = Year.objects.create(name="2nd year")
    group = ClassGroup.objects.create(year=first, name="Math")
    client.post(
        reverse("lesson_library:class_rename", args=[group.pk]),
        {"name": "Math", "year": second.pk},
    )
    group.refresh_from_db()
    assert group.year_id == second.pk


def test_reorder_rewrites_sort_order(client):
    Year.objects.create(name="A", sort_order=0)
    b = Year.objects.create(name="B", sort_order=1)
    a = Year.objects.get(name="A")
    resp = client.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "year", "ids": [b.pk, a.pk]}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    assert list(
        Year.objects.order_by("sort_order").values_list("name", flat=True)
    ) == ["B", "A"]


def test_reorder_refuses_foreign_ids_and_get(client):
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    other = Year.objects.create(name="2nd year")
    resp = client.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "year", "ids": [group.pk]}),
        content_type="application/json",
    )
    assert resp.status_code == 400
    assert client.get(reverse("lesson_library:reorder")).status_code == 405
    assert Year.objects.get(pk=other.pk).sort_order == 0


def test_reorder_moves_a_class_across_years(client):
    first = Year.objects.create(name="1st year")
    second = Year.objects.create(name="2nd year")
    group = ClassGroup.objects.create(year=first, name="Math")
    resp = client.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "class", "year": second.pk, "ids": [group.pk]}),
        content_type="application/json",
    )
    group.refresh_from_db()
    assert resp.status_code == 200
    assert group.year_id == second.pk
    assert group.sort_order == 0


def test_reorder_requires_csrf():
    from django.test import Client

    strict = Client(enforce_csrf_checks=True)
    resp = strict.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "year", "ids": []}),
        content_type="application/json",
    )
    assert resp.status_code == 403


def test_reorder_rewrites_class_order(client):
    year = Year.objects.create(name="1st year")
    ClassGroup.objects.create(year=year, name="A", sort_order=0)
    b = ClassGroup.objects.create(year=year, name="B", sort_order=1)
    a = ClassGroup.objects.get(name="A")
    resp = client.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "class", "year": year.pk, "ids": [b.pk, a.pk]}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    assert list(
        ClassGroup.objects.filter(year=year).values_list("name", flat=True)
    ) == ["B", "A"]


def test_reorder_refuses_a_class_name_that_already_exists_in_the_target_year(client):
    first = Year.objects.create(name="1st year")
    second = Year.objects.create(name="2nd year")
    group = ClassGroup.objects.create(year=first, name="Math")
    ClassGroup.objects.create(year=second, name="Math")

    resp = client.post(
        reverse("lesson_library:reorder"),
        data=json.dumps({"kind": "class", "year": second.pk, "ids": [group.pk]}),
        content_type="application/json",
    )

    group.refresh_from_db()
    assert resp.status_code == 409
    assert group.year_id == first.pk


def test_upload_form_rejects_an_empty_file():
    form, _, _ = _form(content=b"")
    assert not form.is_valid() and "file" in form.errors


def test_the_stored_file_is_whole_after_being_scanned(client, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")
    content = b"<html><script src='https://cdn.example/x.js'></script>ok</html>"

    client.post(reverse("lesson_library:upload"), _upload_payload(
        group, kind, content=content))

    assert Lesson.objects.get().file.read() == content


def test_the_home_card_description_is_in_the_catalogue():
    from pathlib import Path

    import polib

    po = polib.pofile(
        str(
            Path(__file__).resolve().parent.parent
            / "plugins/edupi/lesson_library/locale/ro/LC_MESSAGES/django.po"
        )
    )
    assert po.find(
        "Upload single-file HTML lessons and games and browse them by year, "
        "class and type"
    ) is not None


def test_the_platform_declares_a_default_storage_for_uploads():
    """`STORAGES` replaces Django's default map rather than extending it.

    The test settings declare a default storage themselves, which is exactly
    why the suite could not see the production failure: a FileField save on
    the Pi raised InvalidStorageError before this guard existed.
    """
    import config.settings as production

    assert "default" in production.STORAGES


def test_year_cards_say_one_subject_not_one_subjects(client):
    """Romanian: 1 materie, 2 materii; 1 element, 0 elemente.

    The card used the plural string for every count, so a single subject read
    "1 materii" — wrong in both languages.
    """
    year = Year.objects.create(name="I")
    ClassGroup.objects.create(year=year, name="Matematică")

    page = client.get(
        reverse("lesson_library:index"), HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "1 materie · 0 elemente" in page
    assert "1 materii" not in page


def test_config_page_uses_singular_for_one_subject_and_one_item(client):
    year = Year.objects.create(name="I")
    group = ClassGroup.objects.create(year=year, name="Matematică")
    lesson_type = LessonType.objects.create(name="Game", sort_order=0)
    lesson = Lesson.objects.create(
        title="Game",
        class_group=group,
        lesson_type=lesson_type,
        original_filename="g.html",
        size_bytes=13,
    )
    lesson.file.save("g.html", ContentFile(b"<html></html>"), save=True)

    page = client.get(
        reverse("lesson_library:config"), HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "1 materie" in page
    assert "1 element" in page
    assert "1 materii" not in page
    assert "1 elemente" not in page


def test_seeded_type_names_follow_the_interface_language(client):
    """Seed rows are stored once, in English; the UI must still say Joc."""
    year = Year.objects.create(name="I")
    group = ClassGroup.objects.create(year=year, name="Matematică")
    lesson_type = LessonType.objects.create(name="Game", sort_order=0)
    lesson = Lesson.objects.create(
        title="Balls",
        class_group=group,
        lesson_type=lesson_type,
        original_filename="g.html",
        size_bytes=13,
    )
    lesson.file.save("g.html", ContentFile(b"<html></html>"), save=True)

    class_page = client.get(
        reverse("lesson_library:class_group", args=[group.pk]),
        HTTP_ACCEPT_LANGUAGE="ro",
    ).content.decode()
    item_page = client.get(
        reverse("lesson_library:item", args=[lesson.pk]),
        HTTP_ACCEPT_LANGUAGE="ro",
    ).content.decode()

    assert "Joc" in class_page
    assert "Joc" in item_page
    assert "Game" not in class_page.split("Problema")[0]


def test_a_teacher_renamed_type_is_shown_exactly_as_typed(client):
    year = Year.objects.create(name="I")
    group = ClassGroup.objects.create(year=year, name="Matematică")
    LessonType.objects.create(name="Jocul meu", sort_order=0)

    page = client.get(
        reverse("lesson_library:class_group", args=[group.pk]),
        HTTP_ACCEPT_LANGUAGE="ro",
    ).content.decode()

    assert "Jocul meu" in page


def test_config_page_offers_an_ai_prompt_for_compatible_games(client):
    """Teachers need a ready prompt: one HTML file, Tailwind, Tinko palette."""
    page = client.get(reverse("lesson_library:config")).content.decode()

    assert 'id="ai-prompt"' in page
    assert "Output one complete HTML file" in page
    assert "cdn.tailwindcss.com" in page
    assert "#1B5E43" in page
    # The prompt is inside a <textarea>, so the literal tag text is safe.
    assert "&lt;style&gt; for CSS" in page


def test_the_ai_prompt_is_translated_too(client):
    page = client.get(
        reverse("lesson_library:config"), HTTP_ACCEPT_LANGUAGE="ro"
    ).content.decode()

    assert "Prompt AI pentru un joc compatibil" in page
    assert "un singur fișier HTML" in page
    assert "#1B5E43" in page


def test_a_versioned_filename_updates_the_same_item(client, settings, tmp_path):
    """A teacher's fixed file is often "game_v2.html"; the title follows it.

    Without this, the auto-filled title made "Balls v2" a second item even
    though the teacher meant to replace "Balls".
    """
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")

    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(group, kind, title="Balls", name="balls.html"),
    )
    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(group, kind, title="Balls v2", name="balls_v2.html"),
    )

    assert Lesson.objects.count() == 1
    assert Lesson.objects.get().title == "Balls v2"


def test_a_sequel_number_is_not_a_version(client, settings, tmp_path):
    """"Game 2" is a different game, not a revision of "Game"."""
    settings.MEDIA_ROOT = tmp_path
    year = Year.objects.create(name="1st year")
    group = ClassGroup.objects.create(year=year, name="Math")
    kind, _ = LessonType.objects.get_or_create(name="Game")

    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(group, kind, title="Game", name="game.html"),
    )
    client.post(
        reverse("lesson_library:upload"),
        _upload_payload(group, kind, title="Game 2", name="game2.html"),
    )

    assert Lesson.objects.count() == 2


def test_version_key_strips_only_real_revision_markers():
    from plugins.edupi.lesson_library.views import _item_key

    assert _item_key("Balls v2") == "balls"
    assert _item_key("Balls_v3") == "balls"
    assert _item_key("Balls final") == "balls"
    assert _item_key("Balls fixed") == "balls"
    assert _item_key("Balls (1)") == "balls"
    assert _item_key("Balls version 4") == "balls"
    # A sequel keeps its number, and ordinary words ending in -al are intact.
    assert _item_key("Game 2") == "game 2"
    assert _item_key("Finale") == "finale"


def _register_lesson_urls():
    from plugins.edupi.lesson_library.plugin import Plugin

    Plugin("plugins.edupi.lesson_library").register()


class _FakeCommunicate:
    calls = []

    def __init__(self, text, voice):
        type(self).calls.append((text, voice))

    async def stream(self):
        yield {"type": "audio", "data": b"ID3-fake-mp3"}


def test_tts_endpoint_speaks_with_the_female_voice_and_caches(client, settings, tmp_path, monkeypatch):
    """The classroom needs a female Romanian voice; browsers often ship a male one.

    The Pi has edge-tts and the ro-RO-AlinaNeural voice, so the game asks this
    endpoint first and falls back to the browser only when it is unreachable.
    """
    _register_lesson_urls()
    import edge_tts

    settings.LESSON_TTS_CACHE_DIR = tmp_path
    settings.LESSON_TTS_VOICE = "ro-RO-AlinaNeural"
    _FakeCommunicate.calls = []
    monkeypatch.setattr(edge_tts, "Communicate", _FakeCommunicate)

    first = client.get("/plugins/edupi/lesson_library/tts/", {"text": "Găsește litera M."})
    second = client.get("/plugins/edupi/lesson_library/tts/", {"text": "Găsește litera M."})

    assert first.status_code == 200
    assert first["Content-Type"] == "audio/mpeg"
    assert b"".join(first.streaming_content) == b"ID3-fake-mp3"
    assert second.status_code == 200
    assert _FakeCommunicate.calls == [("Găsește litera M.", "ro-RO-AlinaNeural")]


def test_tts_endpoint_rejects_empty_and_overlong_text(client, settings, tmp_path):
    _register_lesson_urls()
    settings.LESSON_TTS_CACHE_DIR = tmp_path

    assert client.get("/plugins/edupi/lesson_library/tts/").status_code == 400
    assert client.get("/plugins/edupi/lesson_library/tts/", {"text": "x" * 301}).status_code == 400


def test_tts_endpoint_reports_failure_so_the_page_can_fall_back(client, settings, tmp_path, monkeypatch):
    _register_lesson_urls()
    import edge_tts

    settings.LESSON_TTS_CACHE_DIR = tmp_path

    class Broken:
        def __init__(self, text, voice):
            pass

        async def stream(self):
            raise RuntimeError("no network")
            yield  # pragma: no cover

    import gtts

    class BrokenGoogle:
        def __init__(self, **kwargs):
            pass

        def save(self, path):
            raise RuntimeError("no network")

    monkeypatch.setattr(edge_tts, "Communicate", Broken)
    monkeypatch.setattr(gtts, "gTTS", BrokenGoogle)

    response = client.get("/plugins/edupi/lesson_library/tts/", {"text": "Bună"})

    assert response.status_code == 503


def test_tts_endpoint_falls_back_to_gtts_when_edge_is_blocked(client, settings, tmp_path, monkeypatch):
    """Microsoft's endpoint answers 403 from the field Pi; Google's voice is female too."""
    import edge_tts
    import gtts

    _register_lesson_urls()
    settings.LESSON_TTS_CACHE_DIR = tmp_path

    class Blocked:
        def __init__(self, text, voice):
            pass

        async def stream(self):
            raise RuntimeError("403 Invalid response status")
            yield  # pragma: no cover

    class FakeGoogle:
        calls = []

        def __init__(self, text, lang):
            type(self).calls.append((text, lang))

        def save(self, path):
            with open(path, "wb") as handle:
                handle.write(b"ID3-gtts-mp3")

    monkeypatch.setattr(edge_tts, "Communicate", Blocked)
    monkeypatch.setattr(gtts, "gTTS", FakeGoogle)

    response = client.get("/plugins/edupi/lesson_library/tts/", {"text": "Bună"})

    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"ID3-gtts-mp3"
    assert FakeGoogle.calls == [("Bună", "ro")]
