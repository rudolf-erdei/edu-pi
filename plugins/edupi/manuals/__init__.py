"""Manuals plugin for Tinko.

Files teacher-supplied PDF manuals under the shared year/subject taxonomy and
reads them as a book on the classroom TV.
"""

try:
    from .plugin import Plugin
except ImportError:
    pass

default_app_config = "plugins.edupi.manuals.apps.ManualsConfig"
