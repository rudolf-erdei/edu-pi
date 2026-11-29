"""Django models for the Lessons & Games plugin."""

import uuid

from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _


def lesson_upload_path(instance, filename: str) -> str:
    """Store every upload under a random name.

    The teacher's filename is metadata, not a path: two teachers may both
    upload "game.html", and a name from a phone may carry characters that do
    not belong on an SD card. The extension is fixed because only HTML is
    accepted.
    """
    return f"lessons/{uuid.uuid4().hex}.html"


class Year(models.Model):
    """A year of study, e.g. "1st year"."""

    name = models.CharField(max_length=100, unique=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_lesson_library"
        verbose_name = _("Year")
        verbose_name_plural = _("Years")
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class ClassGroup(models.Model):
    """A subject area inside one year, e.g. "Math" under "1st year"."""

    year = models.ForeignKey(
        Year,
        on_delete=models.CASCADE,
        related_name="classes",
        help_text=_("The year this class belongs to"),
    )
    name = models.CharField(max_length=100)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_lesson_library"
        verbose_name = _("Class")
        verbose_name_plural = _("Classes")
        ordering = ["sort_order", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["year", "name"], name="unique_class_per_year"
            )
        ]

    def __str__(self) -> str:
        return f"{self.year} / {self.name}"


class LessonType(models.Model):
    """What an item is: a game, a lesson, an exercise, ..."""

    # The names seeded on first registration. They are stored once, in
    # whatever language the process ran in (English), and shown through
    # display_name so the shelf can follow the interface language later.
    # Any other name is the teacher's own and is shown exactly as typed.
    SEEDED_NAMES = ("Game", "Lesson", "Exercise")

    name = models.CharField(max_length=100, unique=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_lesson_library"
        verbose_name = _("Type")
        verbose_name_plural = _("Types")
        ordering = ["sort_order", "name"]

    @property
    def display_name(self) -> str:
        from django.utils.translation import gettext

        if self.name in self.SEEDED_NAMES:
            return gettext(self.name)
        return self.name

    def __str__(self) -> str:
        return self.display_name


class Lesson(models.Model):
    """One uploaded HTML file and the labels that lead to it."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    class_group = models.ForeignKey(
        ClassGroup,
        on_delete=models.CASCADE,
        related_name="lessons",
        help_text=_("Where this item is filed"),
    )
    lesson_type = models.ForeignKey(
        LessonType,
        on_delete=models.PROTECT,
        related_name="lessons",
        help_text=_("What kind of item this is"),
    )
    file = models.FileField(upload_to=lesson_upload_path)
    original_filename = models.CharField(max_length=255)
    size_bytes = models.PositiveBigIntegerField(default=0)
    external_refs = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_lesson_library"
        verbose_name = _("Item")
        verbose_name_plural = _("Items")
        # `-id` breaks the tie when two uploads land in the same timestamp:
        # without it SQLite is free to return the older row first.
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.title


@receiver(post_delete, sender=Lesson)
def _delete_lesson_file(sender, instance: Lesson, **kwargs) -> None:
    """Remove the uploaded file whenever the row goes away.

    A queryset delete (Django admin's bulk action, or a cascade) never calls
    ``Model.delete()``, so the cleanup has to hang off the signal or files are
    left behind on the SD card with nothing pointing at them.
    """
    if instance.file:
        instance.file.delete(save=False)
