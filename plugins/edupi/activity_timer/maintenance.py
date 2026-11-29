"""One-off data clean-ups for the Activity Timer plugin."""

from .models import TimerConfig, TimerSession

#: Everything that makes two configs the same choice. `is_default` is left out
#: on purpose: two identical rows where one is the default should merge into
#: the default, not stay apart over a flag.
DUPLICATE_FIELDS = (
    "name",
    "description",
    "duration_minutes",
    "warning_threshold_percent",
    "enable_buzzer",
    "display_color",
    "led_color_start",
    "led_color_warning",
    "led_color_end",
    "enable_breathing",
    "enable_ambient_sound",
    "is_active",
    "preset_id",
)


def merge_duplicate_configs() -> int:
    """Collapse identical configs into the oldest, keeping their sessions.

    The removed Quick Presets buttons created a fresh TimerConfig on every
    press, so "Minute of Silence" ended up twice in the list. Only rows that
    are identical in every setting are merged; anything the teacher edited
    stays its own row.
    """
    groups = {}
    for config in TimerConfig.objects.all().order_by("id"):
        key = tuple(getattr(config, name) for name in DUPLICATE_FIELDS)
        groups.setdefault(key, []).append(config)

    removed = 0
    for configs in groups.values():
        if len(configs) < 2:
            continue
        keep = configs[0]
        if any(config.is_default for config in configs) and not keep.is_default:
            keep.is_default = True
            keep.save(update_fields=["is_default"])
        for duplicate in configs[1:]:
            TimerSession.objects.filter(config=duplicate).update(config=keep)
            duplicate.delete()
            removed += 1
    return removed


def cancel_orphaned_sessions() -> int:
    """Cancel sessions a previous process left running or paused.

    A countdown lives in a daemon thread. When the service stops, the thread
    dies but the row keeps saying "running"; the dashboard then lists a timer
    that no longer exists (one field Pi row had been "running" since March).
    Called at boot, when no timer can be legitimately active yet.
    """
    from django.utils import timezone

    orphans = TimerSession.objects.filter(
        status__in=[TimerSession.Status.RUNNING, TimerSession.Status.PAUSED]
    )
    return orphans.update(
        status=TimerSession.Status.CANCELLED,
        completed_at=timezone.now(),
    )
