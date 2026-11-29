"""Forms for the Manuals plugin."""

from pathlib import Path

from django import forms
from django.utils.translation import gettext_lazy as _

from core.edupi_core.system.storage import human_size
from plugins.edupi.lesson_library.forms import ClassSelect
from plugins.edupi.lesson_library.models import ClassGroup, Year

from .files import (
    FREE_SPACE_RESERVE_BYTES,
    MAX_PDF_BYTES,
    available_free_space,
    has_pdf_extension,
    has_pdf_header,
)

_FILE_ATTRS = {
    "class": "file-input file-input-bordered w-full",
    "accept": ".pdf,application/pdf",
}
_INPUT = {"class": "input input-bordered w-full"}
_SELECT = {"class": "select select-bordered w-full"}
_TEXTAREA = {"class": "textarea textarea-bordered w-full", "rows": 3}


class ManualFormBase(forms.Form):
    """The metadata every manual carries, plus the optional replacement PDF."""

    title = forms.CharField(
        max_length=200,
        label=_("Title"),
        widget=forms.TextInput(attrs=_INPUT),
    )
    description = forms.CharField(
        label=_("Description"),
        widget=forms.Textarea(attrs=_TEXTAREA),
    )
    publisher = forms.CharField(
        max_length=120,
        required=False,
        label=_("Publisher"),
        widget=forms.TextInput(attrs=_INPUT),
    )
    year = forms.ModelChoiceField(
        queryset=Year.objects.all(),
        label=_("Year"),
        widget=forms.Select(attrs=_SELECT),
    )
    subject = forms.ModelChoiceField(
        queryset=ClassGroup.objects.all(),
        label=_("Subject"),
        widget=ClassSelect(attrs=_SELECT),
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not uploaded:
            # An edit without a replacement file: the current PDF stays.
            return uploaded
        if not has_pdf_extension(uploaded.name):
            raise forms.ValidationError(_("Only .pdf files are accepted."))
        if uploaded.size == 0:
            raise forms.ValidationError(_("The file is empty."))
        if uploaded.size > MAX_PDF_BYTES:
            raise forms.ValidationError(
                _("The file is larger than 100 MB.")
            )
        if not has_pdf_header(uploaded):
            raise forms.ValidationError(
                _("This file is not a PDF. Choose the manual as a .pdf file.")
            )
        free = available_free_space()
        needed = uploaded.size + FREE_SPACE_RESERVE_BYTES
        if free is not None and free < needed:
            raise forms.ValidationError(
                _(
                    "Not enough space on the SD card: %(needed)s needed, "
                    "%(free)s free."
                )
                % {"needed": human_size(needed), "free": human_size(free)}
            )
        return uploaded

    def clean(self):
        cleaned = super().clean()
        year = cleaned.get("year")
        subject = cleaned.get("subject")
        if year and subject and subject.year_id != year.pk:
            self.add_error("subject", _("This subject belongs to another year."))
        return cleaned


class ManualUploadForm(ManualFormBase):
    """Upload a new manual; an empty title falls back to the PDF's name."""

    file = forms.FileField(
        label=_("PDF file"),
        widget=forms.ClearableFileInput(attrs=_FILE_ATTRS),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].required = False

    def clean(self):
        cleaned = super().clean()
        uploaded = cleaned.get("file")
        if uploaded and not cleaned.get("title"):
            cleaned["title"] = Path(uploaded.name).stem[:200]
        return cleaned


class ManualEditForm(ManualFormBase):
    """Change a manual's labels, and optionally replace its PDF."""

    file = forms.FileField(
        required=False,
        label=_("Replace PDF (optional)"),
        widget=forms.ClearableFileInput(attrs=_FILE_ATTRS),
    )
