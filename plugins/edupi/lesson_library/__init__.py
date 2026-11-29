"""Lessons & Games plugin for Tinko.

Stores teacher-uploaded single-file HTML lessons and games in a
Year / Class / Type tree and shows them inside the dashboard.
"""

try:
    from .plugin import Plugin
except ImportError:
    pass

default_app_config = "plugins.edupi.lesson_library.apps.LessonLibraryConfig"
