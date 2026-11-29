"""File rules for uploaded manuals: what is accepted and whether it fits."""

from pathlib import Path

from django.conf import settings

from core.edupi_core.system.storage import free_space

MAX_PDF_BYTES = 100 * 1024 * 1024
FREE_SPACE_RESERVE_BYTES = 256 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf"}


def has_pdf_extension(filename: str) -> bool:
    """Whether *filename* ends in an accepted extension, ignoring case."""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def has_pdf_header(uploaded) -> bool:
    """Whether the upload starts with a PDF signature.

    Reads a little rather than the whole file, then rewinds: Django saves the
    same file object later and a consumed stream would store an empty manual.
    """
    head = uploaded.read(1024)
    uploaded.seek(0)
    return b"%PDF-" in head


def available_free_space() -> int | None:
    """Free bytes on the filesystem holding ``MEDIA_ROOT``, if it is readable."""
    return free_space(Path(str(settings.MEDIA_ROOT)))
