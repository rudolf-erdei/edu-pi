"""A truncated static manifest must not brick the next boot.

`collectstatic` loads the existing `staticfiles.json` before it writes a new
one. The write is not atomic: a power cut or a killed service start leaves a
zero-byte manifest. The next boot then fails inside `collectstatic`, so the
service never starts, and no later boot can repair the file it cannot parse.
That is the failure the field Pi hit on 2026-11-26 (0-byte manifest, service
failed in `ExecStartPre`, every request answered by daphne's generic 500).

The unit therefore removes the manifest before rebuilding it. Every copy of
the unit — the installer, the CLI updater, the web updater, and both
documentation samples — must do this, because a Pi inherits whichever script
last wrote the unit.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
UNIT_SOURCES = ("install-raspberry-pi.sh", "update.sh", "update-web.sh")
DOC_SAMPLES = ("docs/reference/configuration.md", "docs/teacher/installation.md")


def _exec_start_pre(path: Path) -> str:
    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("ExecStartPre=")
    ]
    assert len(lines) == 1, f"{path}: expected one ExecStartPre, got {lines}"
    return lines[0]


def test_each_script_unit_clears_a_broken_manifest_before_collectstatic():
    for source in UNIT_SOURCES:
        line = _exec_start_pre(REPO_ROOT / source)
        assert "staticfiles.json" in line, source
        assert "--noinput" in line, source


def test_the_documentation_samples_match_the_scripts():
    for sample in DOC_SAMPLES:
        line = _exec_start_pre(REPO_ROOT / sample)
        assert "staticfiles.json" in line, sample
