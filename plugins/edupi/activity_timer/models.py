"""Django models for Activity Timer plugin."""

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class TimerPreset(models.Model):
    """
    Predefined timer presets (e.g., Minute of Silence, Break Time, etc.)
    """

    class PresetType(models.TextChoices):
        MINUTE_OF_SILENCE = "minute_of_silence", _("Minute of Silence")
        BREAK_TIME = "break_time", _("Break Time")
        ACTIVITY = "activity", _("Activity")
        CUSTOM = "custom", _("Custom")

    # The seeded rows were written in whatever language was active when the
    # plugin first registered, so their stored `name` cannot follow the
    # language selector. The built-in types render from these instead; a
    # teacher-made preset (type "custom") keeps the name it was given.
    DEFAULT_NAMES = {
        PresetType.MINUTE_OF_SILENCE: _("Minute of Silence"),
        PresetType.BREAK_TIME: _("Break Time"),
        PresetType.ACTIVITY: _("Activity Timer"),
    }

    DEFAULT_DESCRIPTIONS = {
        PresetType.MINUTE_OF_SILENCE: _(
            "60 seconds of silence to calm down and prepare mentally"
        ),
        PresetType.BREAK_TIME: _("Standard break between activities"),
        PresetType.ACTIVITY: _("General classroom activity"),
    }

    # Configs auto-created by the old Quick Presets buttons stored the English
    # row name. These map such a stored name back to the built-in kind so the
    # list can follow the language selector.
    STORED_NAMES = {
        "Minute of Silence": PresetType.MINUTE_OF_SILENCE,
        "Break Time": PresetType.BREAK_TIME,
        "Activity Timer": PresetType.ACTIVITY,
    }

    preset_type = models.CharField(
        max_length=30,
        choices=PresetType.choices,
        default=PresetType.ACTIVITY,
        unique=True,
        help_text=_("Type of timer preset"),
    )

    name = models.CharField(
        max_length=100,
        help_text=_("Display name for this preset"),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of when to use this preset"),
    )

    duration_minutes = models.PositiveIntegerField(
        default=10,
        help_text=_("Default duration in minutes"),
    )

    # Color for the built-in display (hex color)
    display_color = models.CharField(
        max_length=7,
        default="#3B82F6",
        help_text=_("Hex color for the preset button/display"),
    )

    # LED colors for physical LED
    led_color_start = models.CharField(
        max_length=7,
        default="#00FF00",
        help_text=_("Hex color code for timer start"),
    )

    led_color_warning = models.CharField(
        max_length=7,
        default="#FFFF00",
        help_text=_("Hex color code for warning state"),
    )

    led_color_end = models.CharField(
        max_length=7,
        default="#FF0000",
        help_text=_("Hex color code for timer end"),
    )

    # Breathing animation for Minute of Silence
    enable_breathing = models.BooleanField(
        default=False,
        help_text=_("Enable breathing circle animation"),
    )

    # Calming audio options
    enable_ambient_sound = models.BooleanField(
        default=False,
        help_text=_("Play ambient background sound"),
    )

    ambient_sound_type = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ("nature", _("Nature Sounds")),
            ("white_noise", _("White Noise")),
            ("ocean", _("Ocean Waves")),
            ("rain", _("Rain")),
        ],
        help_text=_("Type of ambient sound"),
    )

    # TTS for start/end
    announce_start = models.BooleanField(
        default=False,
        help_text=_("Announce start with TTS"),
    )

    announce_end = models.BooleanField(
        default=False,
        help_text=_("Announce end with TTS"),
    )

    start_message = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text=_("Message to announce at start"),
    )

    end_message = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text=_("Message to announce at end"),
    )

    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether this preset is active"),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_activity_timer"
        verbose_name = _("Timer Preset")
        verbose_name_plural = _("Timer Presets")
        ordering = ["preset_type"]

    def __str__(self):
        return f"{self.display_name} ({self.get_preset_type_display()})"

    @property
    def display_name(self) -> str:
        """The preset's name in the language the interface is using now."""
        label = self.DEFAULT_NAMES.get(self.preset_type)
        return str(label) if label is not None else self.name

    @property
    def display_description(self) -> str:
        """Its description, translated for the built-in presets."""
        text = self.DEFAULT_DESCRIPTIONS.get(self.preset_type)
        return str(text) if text is not None else self.description


class TimerConfig(models.Model):
    """
    Timer configurations - can be based on presets or custom.
    """

    preset = models.ForeignKey(
        TimerPreset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="configs",
        help_text=_("Base preset for this configuration (optional)"),
    )

    name = models.CharField(
        max_length=100,
        help_text=_("Name of the timer configuration"),
    )

    description = models.TextField(
        blank=True,
        help_text=_("Description of when to use this timer"),
    )

    duration_minutes = models.PositiveIntegerField(
        default=10,
        help_text=_("Duration in minutes"),
    )

    warning_threshold_percent = models.PositiveIntegerField(
        default=20,
        help_text=_("Percentage remaining when warning color appears"),
    )

    enable_buzzer = models.BooleanField(
        default=True,
        help_text=_("Play buzzer sound when timer ends"),
    )

    # Color for the built-in display button
    display_color = models.CharField(
        max_length=7,
        default="#3B82F6",
        help_text=_("Hex color for display button"),
    )

    led_color_start = models.CharField(
        max_length=7,
        default="#00FF00",
        help_text=_("Hex color code for timer start (green)"),
    )

    led_color_warning = models.CharField(
        max_length=7,
        default="#FFFF00",
        help_text=_("Hex color code for warning state (yellow)"),
    )

    led_color_end = models.CharField(
        max_length=7,
        default="#FF0000",
        help_text=_("Hex color code for timer end (red)"),
    )

    # Minute of Silence specific features
    enable_breathing = models.BooleanField(
        default=False,
        help_text=_("Enable breathing circle animation"),
    )

    enable_ambient_sound = models.BooleanField(
        default=False,
        help_text=_("Play ambient background sound"),
    )

    is_default = models.BooleanField(
        default=False,
        help_text=_("Use this as the default configuration"),
    )

    is_active = models.BooleanField(
        default=True,
        help_text=_("Whether this configuration is active"),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_activity_timer"
        verbose_name = _("Timer Configuration")
        verbose_name_plural = _("Timer Configurations")
        ordering = ["name"]

    def __str__(self):
        return f"{self.display_name} ({self.duration_minutes} min)"

    @property
    def display_name(self) -> str:
        """The name to show, translated for configs copied from a preset."""
        if self.preset_id:
            return self.preset.display_name
        kind = TimerPreset.STORED_NAMES.get(self.name)
        if kind is not None:
            return str(TimerPreset.DEFAULT_NAMES[kind])
        if self.name == "Default Timer":
            return str(_("Default Timer"))
        return self.name

    @property
    def display_description(self) -> str:
        """The description to show, translated for built-in presets."""
        if self.preset_id:
            return self.preset.display_description
        kind = TimerPreset.STORED_NAMES.get(self.name)
        if kind is not None:
            return str(TimerPreset.DEFAULT_DESCRIPTIONS[kind])
        return self.description

    def save(self, *args, **kwargs):
        # Ensure only one default config exists
        if self.is_default:
            TimerConfig.objects.filter(is_default=True).update(is_default=False)
        super().save(*args, **kwargs)

    def get_duration_seconds(self):
        """Get duration in seconds."""
        return self.duration_minutes * 60


class TimerSession(models.Model):
    """
    Tracks individual timer sessions.
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        RUNNING = "running", _("Running")
        PAUSED = "paused", _("Paused")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    config = models.ForeignKey(
        TimerConfig,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sessions",
        help_text=_("Configuration used for this session"),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text=_("Current status of the timer"),
    )

    # Copied from the chosen config, or set directly by the Quick Start form.
    # A custom timer has no config row, so the session must carry what the end
    # of the lesson needs: whether to beep, and when the bar turns yellow.
    enable_buzzer = models.BooleanField(
        default=True,
        help_text=_("Play buzzer sound when this session ends"),
    )

    warning_threshold_percent = models.PositiveIntegerField(
        default=20,
        help_text=_("Percentage remaining when the warning colour appears"),
    )

    duration_seconds = models.PositiveIntegerField(
        help_text=_("Total duration in seconds"),
    )

    remaining_seconds = models.PositiveIntegerField(
        help_text=_("Remaining time in seconds"),
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("When the timer was started"),
    )

    paused_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("When the timer was last paused"),
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_("When the timer completed"),
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "edupi_activity_timer"
        verbose_name = _("Timer Session")
        verbose_name_plural = _("Timer Sessions")
        ordering = ["-created_at"]

    def __str__(self):
        return f"Timer {self.id} - {self.get_status_display()}"

    def start(self):
        """Start the timer."""
        self.status = self.Status.RUNNING
        self.started_at = timezone.now()
        self.save()

    def pause(self):
        """Pause the timer."""
        if self.status == self.Status.RUNNING:
            self.status = self.Status.PAUSED
            self.paused_at = timezone.now()
            self.save()

    def resume(self):
        """Resume the timer from pause."""
        if self.status == self.Status.PAUSED:
            self.status = self.Status.RUNNING
            self.paused_at = None
            self.save()

    def complete(self):
        """Mark timer as completed."""
        self.status = self.Status.COMPLETED
        self.remaining_seconds = 0
        self.completed_at = timezone.now()
        self.save()

    def cancel(self):
        """Cancel the timer."""
        self.status = self.Status.CANCELLED
        self.save()

    def get_progress_percent(self):
        """Get timer progress as percentage (0-100)."""
        if self.duration_seconds == 0:
            return 100
        elapsed = self.duration_seconds - self.remaining_seconds
        return int((elapsed / self.duration_seconds) * 100)

    def get_remaining_display(self):
        """Get remaining time as formatted string (MM:SS)."""
        minutes = self.remaining_seconds // 60
        seconds = self.remaining_seconds % 60
        return f"{minutes:02d}:{seconds:02d}"

    def is_running(self):
        """Check if timer is currently running."""
        return self.status == self.Status.RUNNING

    def is_paused(self):
        """Check if timer is paused."""
        return self.status == self.Status.PAUSED

    def get_current_color(self):
        """Get the current LED color based on progress."""
        start = self.config.led_color_start if self.config else "#00FF00"
        warning = self.config.led_color_warning if self.config else "#FFFF00"
        end = self.config.led_color_end if self.config else "#FF0000"

        progress = self.get_progress_percent()
        remaining_percent = 100 - progress

        if remaining_percent <= 0:
            return end
        elif remaining_percent <= self.warning_threshold_percent:
            return warning
        else:
            return start
