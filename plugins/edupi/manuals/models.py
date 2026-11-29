"""Django models for the Manuals plugin."""

import uuid

from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _


def manual_upload_path(instance, filename: str) -> str:
    """Store every PDF under a random name.

    The teacher's filename is metadata, not a path: two publishers may both
    call a file "manual.pdf", and a name from a phone may carry characters that
    do not belong on an SD card. The extension is fixed because only PDFs are
    accepted.
    """
    return f"manuals/{uuid.uuid4().hex}.pdf"


class Manual(models.Model):
    """One PDF manual inside a year and a subject."""

    title = models.CharField(max_length=200)
    publisher = models.CharField(max_length=120, blank=True)
    description = models.TextField()
    subject = models.ForeignKey(
        "edupi_lesson_library.ClassGroup",
        on_delete=models.PROTECT,
        related_name="manuals",
        help_text=_("The year and subject this manual belongs to"),
    )
    file = models.FileField(upload_to=manual_upload_path)
    original_filename = models.CharField(max_length=255)
    size_bytes = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_manuals"
        verbose_name = _("Manual")
        verbose_name_plural = _("Manuals")
        ordering = ["title", "id"]

    def __str__(self) -> str:
        return self.title


@receiver(post_delete, sender=Manual)
def _delete_manual_file(sender, instance: Manual, **kwargs) -> None:
    """Remove the stored PDF whenever the row goes away.

    A queryset delete (or a cascade) never calls ``Model.delete()``, so the
    cleanup hangs off the signal or orphaned PDFs collect on the SD card with
    nothing pointing at them.
    """
    if instance.file:
        instance.file.delete(save=False)
