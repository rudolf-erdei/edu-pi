"""File rules for uploaded lessons: what is accepted and what it depends on."""

import re
from pathlib import Path
from urllib.parse import urlsplit

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".html", ".htm"}

# Only absolute HTTP(S) references count: a relative path stays inside the
# uploaded file, and a data: URI carries its own bytes.
_EXTERNAL_URL = re.compile(r"https?://[^\s\"'<>()\\]+", re.IGNORECASE)


def has_html_extension(filename: str) -> bool:
    """Whether *filename* ends in an accepted extension, ignoring case."""
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def external_hosts(text: str, limit: int = 20) -> list[str]:
    """The distinct external hosts an HTML file loads from.

    Returned in first-seen order as ``scheme://host`` (no path), capped at
    *limit*, so the teacher can be told the lesson needs internet before a
    classroom discovers it.
    """
    found: list[str] = []
    seen = set()
    for match in _EXTERNAL_URL.finditer(text):
        parts = urlsplit(match.group(0).rstrip(".,;:"))
        scheme = parts.scheme.lower()
        if scheme not in ("http", "https") or not parts.netloc:
            continue
        host = f"{scheme}://{parts.netloc}"
        if host not in seen:
            seen.add(host)
            found.append(host)
            if len(found) >= limit:
                break
    return found


def scan_upload(uploaded) -> list[str]:
    """Read an uploaded file as text and return its external hosts.

    The upload is rewound afterwards, because Django saves the same file
    object later and a consumed stream would store an empty document.
    """
    data = uploaded.read()
    uploaded.seek(0)
    return external_hosts(data.decode("utf-8", errors="replace"))
