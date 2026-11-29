# Live test issues — 2026-11-29

Live test of the platform on the field Pi (tinko.local, commit `0ef067a`), driven
through both SSH and the real web UI in Romanian and English, on desktop and
phone widths. Every issue below was observed live. No destructive action was
taken on the Pi.

Status: all fixed in the working tree except the item marked **deferred**.
Full suite: **820 passed**; translation audit 0 missing; `mkdocs --strict`
clean. Deployed build (`c3fc124`) verified live on the Pi: chart, lesson types,
plurals, LCD labels, PIN help, piano default name, routines speech and line
tracking. The piano callback fix, the percent key and the AI prompt ship in the
next commit.

## Critical

### 1. Noise history chart broken in Romanian — FIXED
Django localized float geometry into the SVG (`y="150,8"`, `fill-opacity="0,14"`);
browsers drop invalid attributes, so grid, bands and axis labels collapsed.
Fix: `{% localize off %}` around the chart SVG.
Guard: `DashboardChartTest.test_romanian_locale_does_not_put_commas_into_svg_geometry`.

### 2. Touch Piano GPIO never initialized — FIXED
`device._name = ...` raises on current gpiozero (`DigitalInputDevice` has no
settable attribute), aborting the whole key mapping; logged on every web press.
Fix: the assignment is gone (nothing read it).
Guard: `tests/test_touch_piano.py::test_gpio_initialization_does_not_write_attributes_onto_devices` (slotted fake device).

### 3. Routines never audibly played — FIXED
The page sent only `start`, the server left the session `pending`, and the
service refused to advance without a cached WAV; the Pi TTS is offline. Fix:
the player speaks each line with the browser's speech synthesis, posts `play`,
and advances the server line on every utterance; `play_line()` now tracks the
line with or without audio. Dead `TODO: SCREEN` hooks removed.
Guards: `tests/test_routines_playback.py` (play starts, next advances, page uses
`speechSynthesis`, categories translated). Verified live locally: speaking,
line 0 → 2 in sync, stop returns `stopped`.

### 4. All sound came from the Pi — FIXED
Requested change: laptop/TV audio. Piano uses a Web Audio oscillator (sine +
octave, offline, no files); routines use browser speech; the timer plays a
three-beep tone on completion. Pi audio remains only for physical piano keys
and remains optional.
Guards: template assertions in `test_touch_piano.py`, `test_activity_timer.py`;
live local check: `AudioContext` running, frequencies correct.

## Found while verifying the deployed build

### 16. Piano GPIO still failed: wrong callback pair — FIXED
`DigitalInputDevice` has `when_activated` / `when_deactivated`; only `Button`
has `when_pressed` / `when_released`. The first fix removed `_name` and then
hit `'DigitalInputDevice' object has no attribute 'when_pressed'`. With the
pad behind a pull-up, a touch shorts the pin to ground, so the touch is the
*deactivated* edge — mapping it the intuitive way round would have played on
release. Fix: `when_deactivated` → press, `when_activated` → release.
Guards: slotted fake device in `test_touch_piano.py`, plus a test that fires
both callbacks and checks press-then-release.

### 17. A `%` in a `{% trans %}` msgid never translated — FIXED
Django doubles `%` before the lookup (`Warning %` becomes `Warning %%`), so the
catalogue key was never found. The config table header stayed English on the
Pi although the `.po` and `.mo` both held `Warning %`. Fix: a doubled
`msgid "Warning %%"` entry (the only template msgid with a percent that needs
translating; `100%` is identical in both languages).
Guard: `test_percent_in_a_translated_label_survives_the_trans_tag`.

## Important

### 5. Plural forms wrong — FIXED
`1 materii`, `1 elemente`, `1 manuale`. Lessons index/config/year and Manuals
config now branch on `== 1`; new msgids `class`/`item`. Tests in
`test_lesson_library.py` and `test_manuals.py`.

### 6. Seeded records stayed English — FIXED
Lesson types, noise profiles (`Teaching`/`Custom` + descriptions), piano default
config, routine categories, timer dashboard config box. Display-time translation
properties, matching the `TimerPreset` precedent; a teacher-renamed value is
shown as typed. Tests in each plugin suite.

### 7. Piano settings-tab description English — FIXED
`plugin.py` used eager `gettext` at registration; now `gettext_lazy` (log line
is an f-string). Guard in `test_touch_piano.py`.

### 8. Timer re-initialized GPIO on every start — FIXED
`initialize_gpio()` now reuses devices when the pin set is unchanged; cleanup
closes them and clears the set. Guard: `test_starting_the_timer_twice_does_not_rebuild_the_leds`.

### 9. Stale `running`/`paused` sessions after restart — FIXED
`cancel_orphaned_sessions()` runs in plugin `boot()`. Guards: two tests, one
calling the function, one through `Plugin.boot()`.

### 10. "Configurații Predefinite" duplicated rows — FIXED
The buttons also failed validation (required colour fields were never posted) —
they never worked at all. `reuse=1` fills defaults and returns the existing
config; the JS sends it. Guard: `test_preset_buttons_reuse_their_config_instead_of_making_new_rows`.

### 11. Timer box showed the wrong config after a preset start — FIXED
Start response carries `config_name` (translated); the page updates the box.
Guards: `test_starting_a_config_tells_the_page_its_name`,
`test_dashboard_names_the_default_config_in_the_interface_language`.

### 12. Narrow-screen overflow — FIXED
Settings tab strip wraps; routines/piano/timer headers wrap their buttons;
lesson breadcrumbs scroll; navbar brand truncates instead of spilling below the
bar. Verified in the browser at 375 px: no horizontal page scroll.

### 13. Untranslated framework strings — FIXED (one to confirm on next update)
- LCD settings labels/help/placeholder: `gettext_lazy` + explicit labels.
- PIN help `4–8 digits.`: `gettext_lazy` in the form module.
- Plugin admin page: all strings wrapped and translated.
- Timer `Warning %`: the catalogue entry exists; the field Pi still rendered
  English, which points at the compiled catalogue on the device. The next update
  recompiles; **confirm on the Pi**.
- `/updates/`: now redirects to `Settings → Updates` (tested).

## Minor

### 14. Piano guide told teachers to plug a speaker into the Pi — FIXED
Materials and step 3 now say sound comes from the browser on the laptop/TV; the
Pi speaker is optional. Docs updated (piano, routines, timer).

### 15. Duplicate connected-client rows — DEFERRED
The System tab showed 24 identical `home` rows from one IP during the sweep;
after signing in the registry held 2 entries and did not grow on further
requests. Not reproducible, and changing the registry blind risks breaking a
working counter. Watch it on the next update; the registry keys by a session
id, so the likely cause is session churn before login.

## Verified working

Home + reorder, all 7 plugin cards, Lessons browse tree, lesson item iframe
playback, upload/edit/config pages, Manuals tree + PDF viewer, Noise levels +
chart endpoint, Activity Timer quick start / pause / resume / stop / presets /
LCD countdown, Routines player UI and progress, LCD face moods + text +
settings persistence, Settings PIN gate, Updates tab (auto-check on open),
System tab storage/backup controls, Django admin login, Romanian throughout the
main surfaces, `/jsi18n/`, media serving.
