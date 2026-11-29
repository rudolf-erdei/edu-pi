"""Forms for the Lessons & Games plugin."""

from pathlib import Path

from django import forms
from django.utils.translation import gettext_lazy as _

from .files import MAX_UPLOAD_BYTES, has_html_extension, scan_upload
from .models import ClassGroup, LessonType, Year

_FILE_ATTRS = {
    "class": "file-input file-input-bordered w-full",
    "accept": ".html,.htm,text/html",
}
_INPUT = {"class": "input input-bordered w-full"}
_SELECT = {"class": "select select-bordered w-full"}
_TEXTAREA = {"class": "textarea textarea-bordered w-full", "rows": 3}


class ClassSelect(forms.Select):
    """A class dropdown whose options carry the year they belong to.

    The upload page uses ``data-year`` to hide classes from other years, so a
    teacher who changes the year does not have to hunt for the matching class.
    """

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(
            name, value, label, selected, index, subindex=subindex, attrs=attrs
        )
        instance = getattr(value, "instance", None)
        if instance is not None:
            option["attrs"]["data-year"] = str(instance.year_id)
        return option


class _LessonFormBase(forms.Form):
    """The metadata every item carries, plus the optional replacement file."""

    title = forms.CharField(
        max_length=200,
        label=_("Title"),
        widget=forms.TextInput(attrs=_INPUT),
    )
    description = forms.CharField(
        required=False,
        label=_("Description"),
        widget=forms.Textarea(attrs=_TEXTAREA),
    )
    year = forms.ModelChoiceField(
        queryset=Year.objects.all(),
        label=_("Year"),
        widget=forms.Select(attrs=_SELECT),
    )
    class_group = forms.ModelChoiceField(
        queryset=ClassGroup.objects.all(),
        label=_("Class"),
        widget=ClassSelect(attrs=_SELECT),
    )
    lesson_type = forms.ModelChoiceField(
        queryset=LessonType.objects.all(),
        label=_("Type"),
        widget=forms.Select(attrs=_SELECT),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialised here because a form whose file fails validation never
        # reaches clean_file, and callers still read the attribute.
        self.external_hosts: list[str] = []

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if not uploaded:
            # An edit without a replacement file: the current one stays.
            return uploaded
        if not has_html_extension(uploaded.name):
            raise forms.ValidationError(_("Only .html or .htm files are accepted."))
        if uploaded.size == 0:
            raise forms.ValidationError(_("The file is empty."))
        if uploaded.size > MAX_UPLOAD_BYTES:
            raise forms.ValidationError(
                _("The file is larger than 10 MB.")
            )
        self.external_hosts = scan_upload(uploaded)
        return uploaded

    def clean(self):
        cleaned = super().clean()
        year = cleaned.get("year")
        group = cleaned.get("class_group")
        if year and group and group.year_id != year.pk:
            self.add_error("class_group", _("This class belongs to another year."))
        return cleaned


class LessonUploadForm(_LessonFormBase):
    """Upload a new item; an empty title falls back to the file's name."""

    file = forms.FileField(
        label=_("HTML file"),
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


class LessonEditForm(_LessonFormBase):
    """Change an item's labels, and optionally replace its file."""

    file = forms.FileField(
        required=False,
        label=_("Replace file (optional)"),
        widget=forms.ClearableFileInput(attrs=_FILE_ATTRS),
    )


class YearForm(forms.ModelForm):
    class Meta:
        model = Year
        fields = ["name"]
        widgets = {"name": forms.TextInput(attrs=_INPUT)}


class ClassGroupForm(forms.ModelForm):
    class Meta:
        model = ClassGroup
        fields = ["name", "year"]
        widgets = {"name": forms.TextInput(attrs=_INPUT), "year": forms.Select(attrs=_SELECT)}


class LessonTypeForm(forms.ModelForm):
    class Meta:
        model = LessonType
        fields = ["name"]
        widgets = {"name": forms.TextInput(attrs=_INPUT)}
