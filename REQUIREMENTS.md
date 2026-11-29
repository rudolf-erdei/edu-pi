# Tinko - Educational Raspberry Pi Platform

## Project Overview

Tinko is an educational platform running on Raspberry Pi, designed for interactive classroom activities. The system combines physical GPIO-based interactions with a web-based dashboard for teachers and students.

## Core Features

### Feature 1: Classroom Noise Monitor

**Priority**: High

**User Story**: As a teacher, I want the students to visualize classroom noise levels so that they can self-regulate their volume.

**Acceptance Criteria**:

- [x] Continuously monitor ambient sound using a USB microphone
- [x] Select the microphone from the web interface, with the first USB capture
      device chosen automatically when the room has only one
- [x] Say plainly on the dashboard when the levels shown did not come from a
      microphone, instead of displaying invented numbers
- [x] Calculate TWO rolling averages:
  - **Instant Noise**: Average over 10 seconds (teacher can modify)
  - **Session Average**: Average over 5-10 minutes (teacher can modify)
- [x] Display noise levels on TWO separate RGB LEDs:
  - **LED 1 (Instant Noise)**: Shows real-time 10-second average
    - Green: Low noise (quiet work)
    - Yellow: Medium noise (discussion allowed)
    - Red: High noise (too loud)
  - **LED 2 (Session Average)**: Shows 5-10 minute average
    - Green: Session has been quiet overall
    - Yellow: Session has been moderately noisy
    - Red: Session has been noisy overall
- [x] Teacher can set noise thresholds via web interface
- [x] Support multiple profiles:
  - `Test`: Minimal noise (silent mode)
  - `Teaching`: Moderate noise (teacher voice normal)
  - `Group Work`: Higher tolerance
  - `Custom`: User-defined thresholds
- [x] Teacher can rename and delete profiles (one profile per type, addressed by id)
- [x] Robot face on the LCD mirrors the session LED (green/happy, yellow/neutral, red/sad), reset to happy on stop
- [x] Noise monitoring starts automatically when the Pi is switched on (`auto_start` on the configuration, on by default), skipped for batch management commands
- [x] Real-time updates via WebSocket
- [x] Web interface displays both noise metrics separately
- [x] LED brightness control (10-100%)
- [x] Session reset functionality
- [x] Historical readings tracking
- [x] History shown as a graph on the dashboard (session and instant lines over the threshold bands), drawn by the server as inline SVG — no CDN and no JavaScript, so it renders offline

**Status**: ✅ **COMPLETED** (WebSocket support added)

**Technical Notes**:

- Use microphone module or USB microphone
- Capture through `sounddevice` (declared in the `pi` extra alongside `numpy`),
  which needs the apt package `libportaudio2` — installed by
  `install-raspberry-pi.sh` and `update.sh`
- One stream is held open for the life of the session: opening this USB sound
  card costs ~15 ms, which at ten readings a second dominated the monitor loop
- The 0-100 level is RMS converted to dBFS and mapped over a 60 dB window
  (`-60 dBFS` → 0, `0 dBFS` → 100), not a linear RMS scale and not calibrated
  dB SPL — a quiet classroom reads ~15-25, normal talk lands in the yellow band
- The microphone choice is stored as a name alongside the index, because ALSA
  renumbers the cards when a USB microphone is replugged
- GPIO pins for TWO RGB LEDs (PWM support needed):
  - LED 1: Instant noise (10-second average)
  - LED 2: Session average (5-10 minute average)
- Independent color control for both LEDs
- Store profiles and time windows in database
- Real-time updates via WebSocket
- Web interface displays both noise metrics separately

### Feature 2: Touch Piano Circuit

**Priority**: High

**User Story**: As a student, I want to play musical notes by touching conductive materials so that I can learn about circuits and conductivity.

**Acceptance Criteria**:

- [x] Connect 6 GPIO input pins to conductive materials (bananas, foil, etc.)
- [x] Detect touch via capacitive sensing with pull-up resistors
- [x] Play corresponding piano note via pygame audio synthesis
- [x] Support conductive materials: bananas, aluminum foil, copper tape, etc.
- [x] Visual feedback on web interface showing which "key" is pressed
- [x] Real-time key press detection with web interface sync
- [x] Piano session tracking with key press history
- [x] Configurable piano configurations (volume, sensitivity, key mapping)
- [x] Web-based piano playing (click keys with mouse)
- [x] Keyboard shortcuts (A, S, D, F, G, H keys)
- [x] Instructions page with circuit diagram and learning objectives
- [x] Auto-cleanup of stuck notes (5-second timeout)
- [x] Translations support (English, Romanian)
- [x] **Starting a session claims the room**: the noise monitor (its LEDs go
      dark and the microphone is released), a running countdown and a routine
      being read aloud are all stopped; the LCD display is never stopped
- [x] **The robot face is set to happy for the session** — set after the others
      stop, since the noise monitor hands the face back as it shuts down
- [x] A missing or disabled display, or a service that will not stop, does not
      fail the session

**Technical Notes**:

- Capacitive touch sensing (can use resistors or dedicated sensors)
- Audio output in the browser on the laptop/TV; the Pi speaker is optional
- Synthesize piano notes with pygame/midi
- Pull-up resistors required on input pins

## Additional Feature Ideas

### Feature 3: GPIO Pin Explorer

**Priority**: Medium**

- Interactive web interface to test individual GPIO pins
- Toggle digital outputs, read digital inputs
- PWM control visualization
- Pin state dashboard

### Feature 4: Activity Timer

**Priority**: HIGH

**Status**: ✅ **COMPLETED** (Core features implemented)

- [x] Configurable countdown timer for classroom activities
- [x] Visual progress indicator on single RGB LED (LED strip support planned)
- [x] Optional buzzer for time-up notification
- [x] Web controls for start/pause/reset
- [x] **Configurable Preset Profiles** with custom display colors
- [x] **Minute of Silence preset** - Calming 60-second timer with:
  - [ ] Breathing circle animation (UI - planned)
  - [ ] Ambient sound support (nature, white noise, ocean, rain) - planned
  - [ ] TTS announcements ("Minute of silence begins now", "Time's up") - planned
  - [x] Calming blue LED colors
  - [x] Custom display color (indigo)
- [x] **Break Time preset** - Standard 10-minute break
- [x] **Activity preset** - General 30-minute activity timer
- [x] **Custom presets** with user-defined colors and durations
- [x] **Display colors** per preset for visual identification
- [x] Per-config ambient sound and breathing animation options (in database, not yet implemented)

**Note**: Breathing animation, ambient sounds, and TTS fields exist in models but actual playback/implementations are planned for future updates. The plugin uses HTTP polling for status updates; WebSocket support is planned for consistency with Noise Monitor plugin.

**Access**: http://localhost:8000/plugins/edupi/activity_timer/

### Feature 5: Sensor Data Logger

**Priority**: Low**

- Log GPIO activity and sensor readings
- Historical charts (last hour, day, week)
- Export data as CSV
- Temperature/humidity sensor support (optional)

### Feature 6: Lesson Mode

**Priority**: Low

- Step-by-step guided activities
- Progress tracking for students
- Achievement badges for completed circuits
- Teacher can create custom lessons

### Feature 11: Game Mode

**Priority**: Low

**User Story**: As a teacher, I want to run interactive games that multiple teams can play simultaneously on their computers, with the Raspberry Pi as the central host, so that students can engage in educational competitions.

**Acceptance Criteria**:

- [ ] Teacher dashboard to select and launch games
- [ ] Multiple game types available (HTML + plain JavaScript)
- [ ] Games run in browser on student computers (not on Pi directly)
- [ ] WebSocket connection for real-time communication between Pi and all clients
- [ ] Teacher can control game state (start, pause, stop) from Pi
- [ ] Teacher sets time limit per team/session
- [ ] Automatic rotation between teams when time expires
- [ ] Score tracking per team with real-time display
- [ ] Optional automatic winner announcement via TTS when game ends
- [ ] Game results saved to database for later review
- [ ] Support for 2-8 teams simultaneously

**Game Types** (examples):

- **Quiz Race**: Multiple choice questions, first team to answer correctly
- **Memory Match**: Card matching game with educational content
- **Speed Challenge**: Complete tasks as fast as possible (e.g., solve simple math)
- **Category Quiz**: Teams guess words from categories
- **Custom Games**: Teacher-created games using simple JavaScript API

**Technical Notes**:

- WebSocket server on Pi (Django Channels)
- HTML5 games with vanilla JavaScript (no external dependencies)
- Game state synchronization across all clients
- Teacher controls via dedicated Pi interface
- Client computers connect via local network (WiFi)
- Timer management on server side
- Score validation to prevent cheating
- Game assets (HTML/JS/CSS) stored in `/games/` directory
- Simple game development API for teachers

**Game Session Flow**:

1. Teacher selects game from library
2. Teacher configures teams and time per team
3. Students open browser and navigate to Pi's IP address
4. Teams join by entering team name on their device
5. Teacher starts the game from Pi
6. Current team's turn displayed on all screens
7. Game automatically rotates teams when timer expires
8. Final scores displayed, winner announced (optional TTS)
9. Results saved to database

**Sample Game Structure**:

```
games/
├── quiz_race/
│   ├── index.html
│   ├── game.js
│   ├── styles.css
│   └── config.json
├── memory_match/
│   ├── index.html
│   └── ...
└── template/
    ├── index.html
    └── game.js
```

### Feature 8: Minute of Silence (Integrated into Activity Timer)

**Priority**: Medium

**Status**: ✅ **COMPLETED** - Integrated as a preset in Activity Timer plugin

**User Story**: As a teacher, I want to enforce a minute of silence before starting any activity so that students can calm down and prepare mentally.

**Acceptance Criteria**:

- [x] Display a visible 60-second countdown timer on the screen
- [ ] Optional calming visual (e.g., breathing circle animation) during countdown - planned
- [ ] Gentle audible signal when minute starts and ends (TTS announcements) - planned
- [x] Teacher can adjust duration (30-120 seconds) via configuration
- [x] Pause/resume functionality
- [x] Skip option for emergency situations (Stop button)
- [ ] Optional background ambient sound (nature sounds, white noise) - planned
- [x] Built-in preset with custom display color (indigo)

**Access**: http://localhost:8000/plugins/edupi/activity_timer/

**Note**: Minute of Silence is now available as a preset profile within the Activity Timer plugin, along with Break Time and Activity presets. Breathing animation, ambient sounds, and TTS are planned for future updates.

- Full-screen countdown overlay
- Calming blue LED colors
- Store statistics (usage count, average actual silence duration)

### Feature 9: Routines (Text-to-Speech)

**Priority**: Medium

**Status**: ✅ **COMPLETED**

**User Story**: As a teacher, I want to define classroom routines (like hand-warming poems or songs) that the system reads aloud so that students can follow along.

**Acceptance Criteria**:

- [x] Teacher can create and edit routines in the web interface
- [x] Each routine has a title and text content (poems, songs, instructions), and also a sound file (mp3/wav) which can be uploaded by the teacher or generated by the system using any TTS library installed
- [x] Text-to-speech conversion with adjustable speed
- [x] Support for multiple voices/languages
- [x] Visual text display synchronized with speech
- [x] Pause, resume, and replay controls
- [x] Pre-built routines library (e.g., hand-warming exercise)
- [x] Teacher can categorize routines (warm-up, transition, cooldown)
- [x] **Multi-Engine TTS Support**:
  - [x] pyttsx3: System TTS (offline, works everywhere)
  - [x] edge-tts: High-quality online voices (requires internet)
  - [x] gTTS: Google TTS (requires internet)
  - [x] Teacher can select preferred engine per routine
  - [x] Configurable speed (0.5x - 2.0x)
  - [x] Language support (en, ro, and others)
- [x] **USB Presenter Support**:
  - [x] Compatible with standard USB wireless presenters (Logitech, Kensington, etc.)
  - [x] Configurable button mappings
  - [x] Next/Previous/Play/Pause/Stop buttons supported
  - [x] Auto-detects presenter when plugged in
  - [x] Graceful degradation on non-Linux systems
- [x] **Real-time Sync**:
  - [x] WebSocket support for real-time updates
  - [x] HTTP polling fallback
  - [x] Keyboard shortcuts (Space, Arrow keys, Escape)

**Pre-built Routine Example - Hand Warming**:
```
"Let's warm up our hands for writing!
Rub your palms together, rub, rub, rub.
Now your fingers, wiggle them up high.
Shake them out, shake, shake, shake.
Ready to write, nice and warm!"
```

**Technical Notes**:

- TTS engines: pyttsx3, edge-tts, gTTS (teacher selects preferred)
- Audio file upload overrides TTS
- Line-by-line playback with synchronized highlighting
- Repeat/single-play modes
- **Wireless Presenter Support**:
  - Support for USB wireless presenters (PowerPoint clickers)
  - Presenter buttons mapped to controls (configurable):
    - **Next button**: Advance to next line/section
    - **Previous button**: Go back to previous line
    - **Play/Pause button**: Pause/resume speech
    - **Black screen button**: Stop/end routine
  - Compatible with standard USB HID presenters (Logitech, Kensington, etc.)
  - Automatic detection of presenter when plugged in
  - Uses `evdev` library to read USB input events (Linux only)
  - No drivers needed - works with any standard presenter
  - Graceful fallback when evdev not available (Windows/Mac)

**Access**: http://localhost:8000/plugins/edupi/routines/

**WebSocket**: ws://localhost:8000/ws/routines/

### Feature 10: Diction Exercises (this is an example routine from Feature 9)

**Priority**: Medium

**User Story**: As a teacher, I want to conduct diction exercises where students practice pronouncing random words so that they can improve their speech clarity.

**Acceptance Criteria**:

- [ ] Database of words categorized by difficulty (easy, medium, hard)
  - [ ] The words will have both the textual representation and the sound attached to them (mp3/wav files) 
- [ ] Physical button connected to GPIO, triggers next word selection
- [ ] System pronounces a random word when button is pressed
- [ ] Word displayed on screen
- [ ] Children attempt pronunciation
- [ ] Teacher presses button again for next random word
- [ ] Optional: Teacher can mark pronunciation success/failure for tracking
- [ ] Session statistics (words attempted, success rate)
- [ ] Various languages to choose from (not linked to the platform's language), aiding mother and foreign languages teaching

**Word Categories**:

- **Easy**: Short, common words (cat, book, sun)
- **Medium**: Multi-syllable words (butterfly, computer, elephant)
- **Hard**: Tongue twisters, complex sounds (squirrel, thorough, rhythm)
- **Custom**: Teacher-defined word lists

**Technical Notes**:

- GPIO button with debouncing
- Word database with audio pronunciation files
- TTS fallback for missing audio files
- Session-based progress tracking
- Exportable reports for student progress
- **Wireless Presenter Support**:
  - Alternative control method using USB wireless presenter
  - Presenter buttons mapped to controls (configurable):
    - **Next button**: Trigger new random word and pronounce it
    - **Play/Pause button**: Re-play current word
    - **Black screen button**: End session
  - Same presenter can be used for both Feature 9 and Feature 10
  - Automatic detection of presenter when plugged in
  - Fallback to GPIO button if presenter not connected

### Feature 12: Settings area

**Priority**: High

**Status**: ✅ **COMPLETED**

**User Stories**: 

As a teacher, I want to see all settings in a Settings page. All the plugins should register settings 
to this page, so a system overview is possible without having to enter all plugins one by one (this is also 
OctoberCMS-style).

As a teacher, I want to set the name of the school I work in and also upload the school logo, if it exists, 
so that I can personalize the robot for my needs.

As a teacher, I want to be able to change the robot's name, so I can adapt it to my class needs.

**Acceptance Criteria**:

- [x] Each plugin can declare where its settings live with
      `PluginBase.register_settings_tab()`; the main Settings page shows a tab
      for each declared page
- [x] Each plugin's settings stay in that plugin's own model and are edited on
      its own page; the Settings tab links there instead of duplicating the form
- [x] Global settings use `tinko.global.setting_name`; plugin settings live in
      each plugin's own table
- [x] Global settings and each plugin's settings are separated in different tabs
- [x] School name and logo can be configured in Global Settings
- [x] The uploaded logo is served in production, not only with `DEBUG` on: it
      is written at runtime, so it cannot go through WhiteNoise (which serves
      `STATIC_ROOT` and indexes it at startup). `config/urls.py` serves
      `MEDIA_URL` from `MEDIA_ROOT` through the `media` route, built from the
      setting so the route and the template URLs cannot drift. Until this was
      fixed, an upload wrote the file and saved the setting but the `<img>` got
      a 404, so the logo appeared not to upload at all
- [x] Robot name can be customized in Global Settings
- [x] Settings support nested sections using arrow notation (e.g., "Audio > TTS")
- [x] Settings values are cached for performance with automatic cache invalidation
- [x] Image uploads are automatically resized (max 400x400px) with thumbnails (200x200px)
- [x] A **System** tab shows what the machine is doing: the space used and free
      on the card, and the size of what Tinko itself stores (the database with
      its `-wal`/`-shm` companions, `media/`, the logs). Measured while the page
      renders, never raising — an unreadable path is a missing row, not an error
- [x] Storage warnings with the figures in the sentence: under 10% free on a
      filesystem, or over 80% on `/var/log` or `/var/tmp`, where full means
      logging stops. `/var/log` and `/var/tmp` appear only when they are
      separate mounts, so the tab degrades on a machine without log2ram
- [x] A count of **connected clients** — browsers that requested a page in the
      last two minutes, with address, page and idle time. Held in process
      memory: no database row, no file, no SD-card write. The tab refreshes it
      every minute while it is open, and the values are written as text
- [x] **Download backup** returns one archive: a `VACUUM INTO` snapshot of the
      database (not a copy — the app runs in WAL mode), `media/`, and a manifest
      with the integrity check, per-table row counts and the site settings.
      Built in the temp directory, which is tmpfs on the Pi, so a backup writes
      nothing to the SD card; a database too large to build there is refused
      with a message rather than attempted
- [x] **Delete old history** removes only rows past their retention window
      (24 h for noise readings, 30 days for sessions and update records) and
      never a row in a live state — a running timer is held in memory and
      re-saved, and an in-progress update row is what blocks a second update.
      It reports the counts, or that nothing was old enough
- [x] **Compact the database** runs `VACUUM` behind a 30-second busy timeout,
      because the noise monitor commits every five seconds and the default
      timeout would fail those commits mid-rewrite. Reports the size before and
      after, and says when there was nothing to reclaim
- [x] Both destructive actions are **POST-only** (a `GET` answers `405`) and
      carry Django's CSRF token, with a confirmation dialog in front of them

**Technical Implementation**:

- **SiteSetting Model**: Stores global settings with namespace support (`tinko.global.*`)
- **Plugin settings**: each plugin owns its configuration model and page;
  `PluginBase.register_settings_tab()` declares that page, and the Settings
  page renders a card linking to it
- **Site settings accessor**: `SiteSettings.get('tinko.global.school_name')`
- **Settings Page**: `/settings/` with DaisyUI tabbed interface (Global, one
  card per plugin settings page, Updates, System)
- **Image Processing**: Pillow-based resize and crop for school logo
- **Auto-migration**: System automatically runs migrations on boot
- **System tab**: `core/edupi_core/system/` — `storage.py` (read-only
  measurements), `history.py` (retention targets, models resolved lazily through
  `apps.get_model` so `core/` never imports a plugin), `clients.py` (the
  in-memory registry and the middleware that fills it), `backup.py` (the
  snapshot, manifest and archive) and `views.py` (the four endpoints). Routes
  live under `/settings/system/`; the tab is one `{% include %}` in
  `templates/settings/settings_page.html`

**Access**: http://localhost:8000/settings/


### Feature 13: Lessons & Games ✅

**Priority**: High

**Status**: ✅ **COMPLETED** (2026-11-29)

**User Story**: As a teacher, I want to upload single-file HTML lessons and games
made with an AI assistant and find them again by year, class and type.

**Acceptance Criteria**:

- [x] Upload one `.html`/`.htm` file (drag-and-drop or phone tap-to-pick) with a
      title (defaulted from the filename), description, year, class and type
- [x] 10 MB cap; an upload that references external `http(s)` hosts is accepted
      with a warning naming them, because a classroom LAN may be offline
- [x] Browse Year → Class → Type → Item; the navbar stays and the item renders
      in an iframe filling the content area
- [x] Manage years, the classes inside each year, and the type list on the
      plugin's own settings page; rows reorder by drag (also across years for
      classes) or arrow buttons
- [x] Deleting a year/class/type is refused while something still uses it;
      deleting an item removes its file
- [x] Edit an item's labels, move it, or replace its file
- [x] Files live under `media/lessons/` (gitignored, included in the System
      backup download); no in-tree storage
- [x] Plugin pages are open on the LAN — teacher-authored content is trusted,
      and the iframe is deliberately not sandboxed so games may use
      `localStorage`
- [x] Every string has a Romanian catalogue entry

**Technical Implementation**:

- App `plugins.edupi.lesson_library` (label `edupi_lesson_library`), models
  `Year`, `ClassGroup`, `LessonType`, `Lesson`; `post_delete` removes files for
  queryset deletes and cascades as well
- `files.py` owns the extension/size rules and the external-host scan;
  `Lesson.file` is stored as `lessons/<uuid>.html`
- `item_play` serves the file as `text/html; charset=utf-8` with `nosniff` and
  `X-Frame-Options: SAMEORIGIN` (Django's default `DENY` would blank the iframe)
- `config/reorder/` accepts a JSON id list, validates it against the list it
  claims, and rewrites `sort_order` to `0..n-1`

**Access**: http://localhost:8000/plugins/edupi/lesson_library/


### Feature 14: Manuals ✅

**Priority**: High

**Status**: ✅ **COMPLETED**

**User Story**: As a teacher, I want to file the PDF school manuals I download
by year and subject and read them as a book on the classroom TV, without
internet access.

**Acceptance Criteria**:

- [x] Reuse the Lessons & Games `Year` / `ClassGroup` taxonomy; Manuals labels
      `ClassGroup` as **Subject** and shares the rows, forms and reorder
      endpoint instead of duplicating them
- [x] Upload one `.pdf` (case-insensitive) with a required title and
      description, optional publisher, year and subject; title prefills from
      the file name
- [x] Refuse a non-PDF header, an empty file, more than 100 MB, a subject from
      another year, or an upload that would leave less than 256 MB free; show
      an XHR upload percentage and let the teacher retry
- [x] Browse Year → Subject → Manual; cards show title, description, publisher,
      size and date
- [x] Read on a 16:9 TV as a book: cover alone, then two-page spreads, big side
      buttons, arrow/PageUp/PageDown/Home/End keys, swipe, fullscreen,
      spread/single toggle, page counter, last spread remembered
- [x] Render with a vendored pdf.js 3.11.174 legacy build (worker and standard
      fonts included), so no CDN or internet is needed; single-range serving
      lets rendering start before the PDF finishes downloading
- [x] Modern Chromium 2019+ viewer baseline with feature detection; a browser
      that cannot render gets a translated message and an **Open PDF** link
- [x] Manage years and subjects from Settings → Manuals, including drag/arrow
      ordering and a storage card (count, total size, free space)
- [x] Deleting a subject is refused while it holds lessons or manuals, from
      both settings pages; deleting a manual removes its PDF
- [x] Manual PDFs are **excluded from System → Backup** (the archive is built
      in RAM); the teacher documentation says to keep their own copy
- [x] Every string has a Romanian catalogue entry

**Technical Implementation**:

- App `plugins.edupi.manuals` (label `edupi_manuals`), mounted at
  `/plugins/edupi/manuals/`; `requires = ["plugins.edupi.lesson_library"]`
- `Manual(subject FK → edupi_lesson_library.ClassGroup, PROTECT)`; PDFs stored
  as `manuals/<uuid>.pdf`; `post_delete` removes files for queryset deletes too
- `files.py` owns the extension, `%PDF-` header, 100 MB and free-space rules;
  `forms.py` owns the year→subject validation and the required description
- `manual_file` serves `application/pdf` inline with `nosniff`,
  `Accept-Ranges: bytes`, single `bytes=` ranges (`206`, `Content-Range`) and
  `416` for an unsatisfiable range
- `viewer.html` renders with pdf.js, caps devicePixelRatio at 1.5, caches at
  most 6 pages / ~12 MP, and stores the last page in `localStorage`
- Years/subjects CRUD lives on the plugin's config page; ordering POSTs to
  `lesson_library:reorder` with `kind` `year`/`class`
- `core/edupi_core/system/backup.py` skips `media/manuals/` in both the zip and
  the manifest statistics

**Access**: http://localhost:8000/plugins/edupi/manuals/


### Feature 15: Browser audio and live-test fixes (2026-11-29) ✅

**Priority**: High

**Status**: ✅ **COMPLETED**

**User Story**: As a teacher with a board that has no speaker, I want the piano,
the routines and the timer's end signal to sound through the laptop or TV
showing the dashboard — and the pages I already use must stop showing the
half-baked edges found in a live run on the field Pi.

**Acceptance Criteria**:

- [x] Web piano keys play in the browser with the Web Audio API (a sine plus
      its octave, no files, works offline); the Pi speaker is optional
- [x] Routine playback reads each line with the browser's speech synthesis,
      advances the tracked line on the server as it speaks, and pauses,
      resumes and stops the voice with the buttons and keys
- [x] The activity timer's completion tone plays in the browser (three beeps)
      when the session was started with the buzzer enabled
- [x] Noise history chart renders valid SVG in Romanian: geometry is never
      localized (`150,8` made browsers drop every coordinate)
- [x] Touch Piano GPIO initializes on current gpiozero: the private `_name`
      assignment and the `when_pressed` pair both aborted the key mapping;
      `DigitalInputDevice.when_deactivated` is the touch (pull-up shorts to
      ground) and `when_activated` is the lift
- [x] Timer LED pins are initialized once; a second start no longer logs
      "GPIO17 is already in use"
- [x] Sessions left `running`/`paused` by a restart are cancelled at boot
- [x] Preset buttons on the timer config page create a configuration once and
      reuse it afterwards; the timer box shows the started config's name
- [x] Seeded records follow the interface language: lesson types, noise
      profiles, piano default config, routine categories, timer config names
- [x] Singular counts: 1 materie / 1 element / 1 manual
- [x] Form labels and help texts follow the language (LCD settings, PIN form),
      and the plugin admin page is translated
- [x] `/updates/` redirects to Settings → Updates instead of a 404
- [x] Header and tab strips wrap on a phone-width screen; the navbar brand no
      longer spills below the bar
- [x] Dead `TODO: SCREEN` hooks removed from routines; the LCD belongs to the
      mood service and the timer
- [x] Settings → Lessons & Games offers a copyable AI prompt: one HTML file,
      inline CSS/JS, Tailwind CDN or plain CSS, Tinko palette as CSS variables,
      touch-first layout, localStorage, Romanian text
- [x] A `%` inside a `{% trans %}` msgid translates (Django doubles the sign;
      the catalogue carries the doubled key)

**Technical Implementation**:

- Piano: `data-frequency` on each key; `playNote()` in the dashboard builds an
  oscillator + envelope; `simulate_key_press(play_audio=False)` keeps the Pi
  silent for web presses, while physical keys still use the local output
- Routines: `player.html` speaks `routineLines` via `SpeechSynthesisUtterance`
  (language map, `tts_speed` as rate), posts `play`, and drives `next` when an
  utterance ends; `RoutinePlayer.play_line()` now advances the session even
  with no cached WAV and `reset()` drops state without a DB write
- Timer: `beepTimerDone()` runs on the running→absent transition; `_pins`
  makes `initialize_gpio()` idempotent; `cancel_orphaned_sessions()` runs in
  plugin `boot()`
- `{% localize off %}` around the chart SVG; `gettext_lazy` in LCD forms and
  models and the PIN form; `display_name` / `display_description` properties on
  seeded models, mirroring `TimerPreset`

**Tests**: `tests/test_touch_piano.py`, `tests/test_routines_playback.py`,
`tests/test_activity_timer.py`, `plugins/edupi/noise_monitor/tests.py`,
`tests/test_lesson_library.py`, `tests/test_manuals.py`,
`tests/test_lcd_faces.py`, `tests/test_settings_auth.py`,
`tests/test_plugin_settings_tabs.py`, `tests/test_update_system.py` — full
suite 816 passed.

**Access**: all plugin pages and Settings


### Feature 7: Plugin System (OctoberCMS-style) ✅

**Priority**: High

**Status**: ✅ **COMPLETED**

**User Story**: As a developer, I want to extend the platform with custom plugins so that I can add new hardware integrations and features without modifying core code.

**Acceptance Criteria**:

- [x] Plugin registration system that auto-discovers plugins from `plugins/` directory
- [x] Each plugin has its own `plugin.py` with registration class
- [x] Plugins can define their own:
  - Django models and migrations
  - URL routes (auto-registered)
  - Admin interfaces
  - Settings/configuration forms
  - GPIO pin definitions and cleanup handlers
  - Frontend assets (JS/CSS)
  - WebSocket handlers
- [x] Plugin lifecycle hooks: `boot()`, `register()`, `uninstall()`
- [x] **One activity at a time**: a plugin can stop what the others are running
  - [x] `PluginBase.register_activity(name, stop)` — a plugin declares in `boot()` how to stop what it runs
  - [x] `PluginBase.stop_activities()` — each stop callable called on its own, so one failure cannot leave the rest running
  - [x] `PluginManager.stop_other_activities(except_plugins, reason)` — skips disabled plugins and plugins with nothing to stop
  - [x] Exemptions are the caller's decision: the LCD display is shared output, not a competing activity
  - [x] Noise Monitor, Activity Timer and Routines declare their activity; Touch Piano claims the room on session start
  - [x] The robot face is set **after** the others stop — the noise monitor hands it back to its own default as it shuts down
- [x] Dependency management (plugins can depend on other plugins)
- [x] Version compatibility checks with core platform
- [x] Enable/disable plugins via admin interface
- [x] Plugin configuration stored per-plugin in database
- [ ] Plugin marketplace structure (local plugins vs community plugins) ⏳ **PLANNED**
- [x] **Auto-Discovery**: Plugins automatically discovered without manual INSTALLED_APPS registration
  - [x] `discover_plugin_apps()` function scans plugins directory at startup
  - [x] Automatically adds plugins to Django's `INSTALLED_APPS`
  - [x] No manual configuration needed for new plugins

**Technical Implementation** (OctoberCMS-inspired):

```
edu-pi/
├── plugins/                    # All plugins live here
│   └── authorname/
│       └── pluginname/        # e.g., acme/weatherstation
│           ├── __init__.py      # Must import Plugin class
│           ├── plugin.py        # Plugin registration class
│           ├── models.py        # Plugin models
│           ├── views.py         # Plugin views
│           ├── urls.py          # Plugin URLs
│           ├── forms.py         # Plugin forms
│           ├── static/          # CSS/JS assets
│           ├── templates/       # HTML templates
│           ├── config.py        # Default settings
│           ├── consumers.py     # WebSocket consumers
│           ├── routing.py       # WebSocket routing
│           └── migrations/      # Database migrations
```

**Plugin Registration Example**:

```python
# plugins/acme/weatherstation/plugin.py
from core.plugin import PluginBase
from .models import WeatherReading

class Plugin(PluginBase):
    name = "WeatherStation"
    description = "Logs temperature and humidity data"
    author = "Acme Corp"
    version = "1.0.0"
    icon = "cloud"  # Font Awesome icon

    def boot(self):
        # Runs when plugin is enabled
        self.register_gpio_pins({
            'dht_pin': 4,
            'led_pin': 17
        })
        self.register_schedule(interval=300, callback=self.read_sensors)

    def register(self):
        # Register models, URLs, and (optionally) a navbar link
        self.register_model(WeatherReading)
        self.register_url_pattern('weather/', include('plugins.acme.weatherstation.urls'))
        self.register_nav_item('Weather', '/plugins/acme/weather/')

    def uninstall(self):
        # Cleanup when plugin is disabled/removed
        self.cleanup_gpio_pins()
```

**Core Plugin Features**:

- **GPIO Access**: Plugins request pins via API, system handles conflicts
- **Settings API**: Per-plugin configuration with automatic forms
- **Events**: Plugins can emit and listen to events
  - `noise.level_changed`
  - `gpio.pin_triggered`
  - `plugin.enabled`
  - `plugin.disabled`
- **Components**: Reusable UI components plugins can use
- **Assets**: Automatic asset compilation and serving
- **Permissions**: Role-based access control per plugin
- **Auto-Discovery**: Plugins automatically discovered and registered

**Built-in Plugins** (as examples):

- `noise_monitor`: The noise monitoring feature as a plugin (depends on lcd_display)
- `touch_piano`: The piano feature as a plugin (depends on lcd_display)
- `activity_timer`: Countdown for various activities (depends on lcd_display)
- `routines`: TTS classroom routines with USB presenter support (depends on lcd_display)
- `lcd_display`: SPI TFT LCD display with mood-based animated faces

**Plugin Dependencies:**

All plugins can declare dependencies on other plugins using the `requires` attribute:

```python
class Plugin(PluginBase):
    name = "My Plugin"
    requires = ["plugins.edupi.lcd_display"]
```

**Inter-Plugin Communication:**

Plugins can call other plugins' services directly:

```python
# In any plugin, call the LCD display service
from plugins.edupi.lcd_display.lcd_service import lcd_service
from plugins.edupi.lcd_display.mood import Mood

if lcd_service.is_initialized():
    lcd_service.set_mood(Mood.HAPPY)
    lcd_service.show_text("Hello from my plugin!")
```

**All built-in plugins automatically depend on lcd_display** and can use its services to:
- Display animated faces with different moods (happy, sad, angry, etc.)
- Show text messages
- Control the robot's visual feedback

## Non-Functional Requirements

### Performance

- Web interface loads in < 2 seconds
- GPIO response latency < 100ms
- Support for 5 concurrent WebSocket connections

### Reliability

- Graceful handling of missing hardware (mock mode)
- Auto-restart on crash
- Database backups — **download half shipped** (`GET /settings/system/backup/`,
  Settings → System): a `VACUUM INTO` snapshot of the live database, the
  uploaded files, and a manifest, built in tmpfs so the card is not written.
  **There is no restore**: putting an archive back needs a root helper and a
  decision about overwriting the live database, and the page says so where the
  button is rather than implying otherwise
- **Captive portal WiFi setup** — Pi creates "Tinko-Setup" hotspot when no internet is available, allowing headless WiFi configuration from any phone
- **Type=oneshot service ordering** — systemd waits for captive portal to finish before starting Django, preventing port 80 conflicts
- **Saved networks are remembered** — `wifi_worker.sh` matches profiles on the SSID they carry (not the profile name, which is `netplan-wlan0-<SSID>` on an Imager/netplan Pi and used to cause a duplicate profile per network), reuses the stored password before the one just typed, restores the old password if the new one fails, and never deletes a profile. A network configured once is rejoined at the next boot with no setup page.
- **Netplan profile persistence** — a `/run` profile is rebuilt from `/etc/netplan/*.yaml` at every boot, so an `nmcli` password change on it is lost at the next restart. When one is changed, the working credential is also copied into `Tinko-WiFi-<SSID>` in `/etc` with `autoconnect-priority 10`, which wins the next boot. Verified against NetworkManager 1.52 on Debian 13.
- **Hotspot autoconnect is off** — the hotspot profile is brought up by `startup_check.sh` and taken down by `wifi_worker.sh`; left to autoconnect it could claim the radio at boot before a saved school network associates
- **`TINKO_DRY=1`** — both `startup_check.sh` and `wifi_worker.sh` report the decision they would make and change nothing, so either can be run on a live Pi

### Security

- PIN-based authentication for teacher settings — **built**. `/settings/`, the
  four `/settings/system/` routes and the four `/updates/` routes require a
  4–8 digit PIN, stored only as a hash. Sessions idle out after 15 minutes and
  five failures lock an IP for five minutes. A Django superuser bypasses the
  gate and `manage.py reset_settings_pin` (over SSH) returns the device to
  first-run setup.
- No external network exposure by default
- Input validation on all GPIO operations
- Safe pin numbering validation

### Usability

- Mobile-responsive interface
- Works without internet (local network)
- Intuitive dashboard for non-technical users
- Clear error messages

## Hardware Requirements

### Required

- Raspberry Pi 4 (2GB+ RAM) or Raspberry Pi 3B+
- MicroSD card (32GB+ recommended)
- USB microphone or microphone module
- RGB LED (common cathode)
- Resistors (220Ω, 1kΩ, 10kΩ)
- Breadboard and jumper wires
- Speaker or headphones (3.5mm jack)

### Optional

- Capacitive touch sensors (TTP223 modules)
- LED strip (WS2812B) for timer
- Buzzer module
- **TFT LCD Display (2.8", ILI9341, SPI)** - Shows startup smiley face
- Temperature/humidity sensor (DHT22)
- Conductive materials (bananas, foil, copper tape)
- USB wireless presenter (for Routines plugin)

### GPIO Pin Assignments

```
# Power Pins
Pin 1 (3.3V):     Power for sensors, LCD VCC
Pin 2 (5V):       Power for LED strip
Pin 6 (GND):      Common ground
Pin 9 (GND):      Alternative ground
Pin 17 (3.3V):    Alternative 3.3V power

# Activity Timer - RGB LED
Pin 11 (GPIO 17): RGB LED - Red
Pin 13 (GPIO 27): RGB LED - Green
Pin 15 (GPIO 22): RGB LED - Blue
Pin 5  (GPIO 3):  Buzzer (optional)

# Noise Monitor - 2x RGB LEDs
Pin 29 (GPIO 5):  Instant LED - Red
Pin 31 (GPIO 6):  Instant LED - Green
Pin 33 (GPIO 13): Instant LED - Blue
Pin 35 (GPIO 19): Session LED - Red
Pin 37 (GPIO 26): Session LED - Green
Pin 36 (GPIO 16): Session LED - Blue

# Touch Piano - 6 capacitive keys
Pin 7  (GPIO 4):  Piano key 1 (C/Do)
Pin 26 (GPIO 7):  Piano key 2 (D/Re)
Pin 38 (GPIO 20): Piano key 3 (E/Mi)
Pin 40 (GPIO 21): Piano key 4 (F/Fa)
Pin 32 (GPIO 12): Piano key 5 (G/Sol)
Pin 3  (GPIO 2):  Piano key 6 (A/La)

# LCD Display (ILI9341 TFT LCD) - Hardware SPI
Pin 24 (GPIO 8):  SPI Chip Select (CE0)
Pin 16 (GPIO 23): Data/Command (DC)
Pin 22 (GPIO 25): Reset (RST)
Pin 12 (GPIO 18): Backlight (BL) - PWM
Pin 19 (GPIO 10): SPI MOSI (hardware)
Pin 21 (GPIO 9):  SPI MISO (hardware)
Pin 23 (GPIO 11): SPI SCLK (hardware)
```

### TFT LCD Display Wiring (ILITek ILI9341)

| TFT LCD Pin | RPi Physical Pin | RPi GPIO | Function |
|-------------|------------------|----------|----------|
| VCC | Pin 1 or 17 | - | 3.3V Power |
| GND | Pin 6 or 9 | - | Ground |
| CS | Pin 24 | GPIO 8 | SPI Chip Select (CE0) |
| RST | Pin 22 | GPIO 25 | Reset signal |
| DC | Pin 16 | GPIO 23 | Data/Command |
| MOSI | Pin 19 | GPIO 10 | SPI Data In |
| SCK | Pin 23 | GPIO 11 | SPI Clock |
| LED/BL | Pin 12 | GPIO 18 | Backlight (PWM capable) |
| MISO | Pin 21 | GPIO 9 | SPI Data Out (optional) |

**Note**: SPI pins (9, 10, 11) are hardware-defined and cannot be changed. When using LCD Display plugin, Touch Piano cannot run simultaneously as it also requires SPI pins.

### Pin Conflict Resolution

When using the LCD Display plugin, avoid running these plugins simultaneously:
- **Touch Piano**: Shares SPI pins (9, 10, 11) - disable Touch Piano when using LCD
- **Activity Timer**: Buzzer moved to GPIO 3 (Pin 5)
- **Noise Monitor**: No conflicts with LCD pins

Disable conflicting plugins in the admin panel when using specific hardware combinations.

### LCD Display Plugin Feature

**Priority**: High

**Status**: ✅ **COMPLETED**

**User Story**: As a teacher, I want a TFT LCD display that shows a friendly smiling face when the system starts, so that the robot feels welcoming and personable to students.

**Acceptance Criteria:**
- [x] SPI TFT LCD support (2.8", 320x240, ILI9341 driver)
- [x] Display smiling face (eyes and mouth) on startup
- [x] Full-screen display with black background and white graphics
- [x] Simple, friendly design suitable for children
- [x] Web-based controls to show/hide smiley, display text, clear screen
- [x] Backlight brightness control via web interface
- [x] Mock mode for development on non-Pi systems
- [x] Rotation saved from the LCD page applies to the panel immediately, without a restart
- [x] A display with no saved configuration and one with a saved configuration both come up at 90°, the upright angle for the sideways mounting
- [x] Opening the LCD page never writes configuration
- [x] Only the server process initializes the panel; `collectstatic` (the service's ExecStartPre) leaves it alone

**Technical Implementation:**
- Uses luma.lcd library for ILI9341 driver
- Hardware SPI for reliable communication (GPIO 9, 10, 11)
- PWM backlight control (GPIO 18)
- Software drawing using Pillow for smiley face
- Singleton LCD service pattern (consistent with other plugins)
- Web interface with DaisyUI for controls

**LCD Service Features:**
- Initialize display with configurable rotation (0°, 90°, 180°, 270°)
- Show smiley face with simple eye and mouth graphics
- **6 Animated Moods**: Happy, Neutral, Sad, Angry, Laughing, Concentrated (auto-animate with 2 faces per mood)
- Display custom text with auto-centering
- Display custom images (resized to fit screen)
- Adjustable backlight brightness (0-100%)
- Clear screen (fill with black)
- **Inter-Plugin API**: Other plugins can call LCD service to change moods and display text
- Automatic resource cleanup on shutdown

**Inter-Plugin Usage:**
```python
from plugins.edupi.lcd_display.lcd_service import lcd_service
from plugins.edupi.lcd_display.mood import Mood

if lcd_service.is_initialized():
    lcd_service.set_mood(Mood.HAPPY)
    lcd_service.show_text("Hello from plugin!")
```

**GPIO Pins Used:**
- GPIO 8 (Pin 24): SPI Chip Select (CE0) - configurable
- GPIO 10 (Pin 19): SPI MOSI (hardware) - fixed
- GPIO 9 (Pin 21): SPI MISO (hardware) - fixed
- GPIO 11 (Pin 23): SPI SCLK (hardware) - fixed
- GPIO 23 (Pin 16): Data/Command (DC) - configurable
- GPIO 25 (Pin 22): Reset (RST) - configurable
- GPIO 18 (Pin 12): Backlight (BL) - PWM capable

**Access URLs:**
- Dashboard: `/plugins/edupi/lcd_display/`
- API Endpoints:
  - `POST /plugins/edupi/lcd_display/api/show-smile/` - Display smiley face
  - `POST /plugins/edupi/lcd_display/api/show-text/` - Display text
  - `POST /plugins/edupi/lcd_display/api/clear/` - Clear screen
  - `POST /plugins/edupi/lcd_display/api/set-backlight/` - Set brightness

**Dependencies:**
- `luma.core>=2.4.0`
- `luma.lcd>=2.11.0`
- Install with: `uv sync --extra pi`

**Hardware Notes:**
- Display must be wired according to SPI wiring table above
- SPI interface must be enabled in Raspberry Pi config
- Backlight can be connected to GPIO 18 for PWM brightness control
- Alternative: Connect backlight to 3.3V for always-on

## User Stories

### Teacher Persona

1. "I want to set noise thresholds appropriate for my classroom acoustics"
2. "I want to switch between activity modes quickly"
3. "I want to monitor if students are using the interactive features"
4. "I want to play classroom routines with text-to-speech"
5. "I want to control routines with a wireless presenter"

### Student Persona

1. "I want to learn about circuits by building the piano project"
2. "I want to see if I'm being too loud during group work"
3. "I want to complete challenges and earn badges"
4. "I want to follow along with warm-up exercises"

## Architecture

### Technology Stack

- **Backend**: Django 4.2+ with Django Channels ✅
- **Frontend**: Django Templates + Tailwind CSS + DaisyUI ✅
- **Real-time**: WebSocket (Django Channels) ✅ **IMPLEMENTED**
- **GPIO**: gpiozero library ✅
- **Database**: SQLite (default) or PostgreSQL (production) ✅
- **Audio**: pygame for audio playback ✅
- **TTS**: pyttsx3, edge-tts, gTTS (multiple engines) ✅
- **Deployment**: UV for package management ✅
- **Internationalization**: Django i18n ✅
- **Translations**: English (primary), Romanian (secondary) ✅
- **Plugin Discovery**: Auto-discovery from plugins directory ✅

### Project Structure

```
edu-pi/
├── config/                 # Django project settings
│   └── settings.py        # With auto-discovery
├── plugins/                 # All plugins (auto-discovered)
│   └── edupi/
│       ├── activity_timer/
│       ├── noise_monitor/
│       ├── routines/
│       └── touch_piano/
├── core/                    # Core functionality
│   └── plugin_system/      # Plugin framework
├── static/                  # Frontend assets
├── templates/               # Django templates
├── locale/                  # Translation files
└── docs/                    # Documentation
```

### API Endpoints

- `GET /api/noise-level` - Current noise reading
- `POST /api/noise-profile` - Update noise thresholds
- `GET /api/gpio-status` - Current GPIO pin states
- `POST /api/gpio-control` - Control GPIO outputs
- `WS /ws/noise-monitor/` - WebSocket for real-time noise updates
- `WS /ws/routines/` - WebSocket for routine playback sync
- `POST /plugins/edupi/routines/api/control/` - Routine playback control
- `GET /plugins/edupi/routines/api/status/` - Routine status

## Implementation Phases

### Phase 1: MVP

- Basic noise monitor with RGB LED
- Web dashboard to view current status
- Simple threshold configuration

### Phase 2: Enhanced Features

- Touch piano implementation
- Noise profiles (Test, Teaching, Group Work)
- Mobile-responsive interface
- Activity Timer with presets

### Phase 3: Advanced

- Routines with TTS
- USB Presenter support
- GPIO pin explorer
- Lesson mode with progress tracking
- Historical data logging

### Phase 4: Future

- Game Mode with team support
- Plugin marketplace
- Multi-Pi support
- Diction exercises

## Development Notes

### GPIO Safety

- Always validate pin numbers before operations
- Use BCM pin numbering (gpiozero default)
- Implement cleanup on program exit
- Mock GPIO for development on non-Pi systems

### Testing Strategy

- Unit tests for GPIO logic (mocked)
- Integration tests for WebSocket connections
- Hardware-in-the-loop tests for actual Pi

### Completed Features

The following features have been implemented:

#### Core Platform ✅

**Django Project Setup:**
- ✅ Django 4.2+ project with SQLite database
- ✅ Plugin system with OctoberCMS-style architecture
- ✅ **Auto-discovery from `plugins/` directory** - No manual INSTALLED_APPS registration
- ✅ GPIO pin allocation and conflict management
- ✅ Plugin lifecycle: `boot()`, `register()`, `uninstall()`
- ✅ Admin dashboard with plugin management interface
- ✅ Auto-discovery function `discover_plugin_apps()` in config/settings.py

**Auto-Discovery Implementation:**
- ✅ `discover_plugin_apps()` scans `plugins/*/*/` directories
- ✅ Automatically registers plugins with Django's `INSTALLED_APPS`
- ✅ No manual configuration needed for new plugins
- ✅ Duplicate detection and removal
- ✅ Maintains plugin load order

**Frontend:**
- ✅ Tailwind CSS + DaisyUI for styling
- ✅ Responsive design (mobile-friendly)
- ✅ Teacher dashboard at `/` showing all installed apps
- ✅ Translatable interface (English + Romanian)
- ✅ Language selector in navbar
- ✅ Live clock in the navbar, beside the menu items — the Pi's own time
  (`templates/base.html` renders the baseline from its zone, `static/js/clock.js`
  ticks forward from it, so it agrees with the LCD and the activity timers;
  hidden below the `sm` breakpoint, where the navbar has no room)
- ✅ "App" terminology for teachers (backend still uses "Plugin")

**Plugin System Features:**
- ✅ `PluginBase` class with lifecycle hooks
- ✅ Plugin registration via `plugin.py`
- ✅ GPIO pin management with conflict detection
- ✅ Settings/configuration per plugin
- ✅ Event system for inter-plugin communication
- ✅ URL route registration
- ✅ Django models support
- ✅ Scheduled tasks support
- ✅ WebSocket support
- ✅ **Auto-discovery** - Plugins automatically discovered and registered

**Admin Interface:**
- ✅ Plugin status management (enable/disable)
- ✅ Plugin configuration storage
- ✅ GPIO pin allocation tracking
- ✅ Event logging for debugging
- ✅ Dependency management
- ✅ Custom plugin dashboard at `/admin/plugins/`

**Audio:**
- ✅ pygame for audio playback (Touch Piano plugin)
- ✅ Multi-engine TTS support (Routines plugin)

#### Settings → System Tab ✅

**User Story**: As a teacher, I want to see the state of the machine I was given
— how full it is, who else is looking at it — and to take a copy of the school's
data, without needing someone technical to log into it.

**Features Implemented:**
- ✅ Storage: free/used space per filesystem, with `/var/log` (log2ram) and
  `/var/tmp` shown when they are separate mounts; sizes for the database (plus
  its `-wal` and `-shm`), `media/` and the logs; warnings under 10% free, and
  over 80% on the two RAM mounts, each with the figures and the consequence
- ✅ Connected clients: browsers seen in the last two minutes, with address,
  page and idle time; kept in process memory, so it writes no database row and
  no SD card; refreshed every minute by `static/js/system.js`, which writes
  text and never markup
- ✅ Backup download: `db.sqlite3` (a `VACUUM INTO` snapshot), `media/` and
  `manifest.json`, built in tmpfs and cleaned up when the response closes, with
  a 15-minute sweep for a download that was cancelled
- ✅ Maintenance: delete history past its retention window (never a live row),
  and `VACUUM` behind a 30-second busy timeout, both reporting what they did
- ✅ Retention windows: 24 hours for noise readings (the plugin prunes the same
  window, and a test asserts the two agree), 30 days for timer, routine, piano,
  display and update records. The plugin event log is deliberately untouched

**Technical Implementation:**
- `core/edupi_core/system/` — `storage.py`, `history.py`, `clients.py`,
  `backup.py`, `views.py`
- `ClientRegistryMiddleware` after `AuthenticationMiddleware`; assets
  (`STATIC_URL`, `MEDIA_URL`, `/jsi18n/`, `/favicon.ico`) return before the
  session is touched, so an asset request cannot mint a cookie
- Three test files: `tests/test_system_tab.py`, `tests/test_system_backup.py`,
  `tests/test_client_registry.py`

**Access URL**: `/settings/?tab=system`

**Auth**: the endpoints require the Settings PIN session (or a superuser
session); see the PIN authentication entry under **Security**.

#### Noise Monitor Plugin ✅

**User Story**: As a teacher, I want the students to visualize classroom noise levels so that they can self-regulate their volume.

**Features Implemented:**
- ✅ Continuous microphone monitoring with dual rolling averages
  - **Instant Average**: 10-second rolling window (configurable 5-60 seconds)
  - **Session Average**: 5-minute rolling window (configurable 1-30 minutes)
- ✅ Dual RGB LED visual feedback
  - LED 1: Shows instant noise level with color-coded thresholds
  - LED 2: Shows session average for overall session quality
- ✅ Multiple noise profiles with preset thresholds:
  - `Test`: Silent mode (yellow: 30, red: 50)
  - `Teaching`: Moderate noise (yellow: 40, red: 70)
  - `Group Work`: Higher tolerance (yellow: 50, red: 80)
  - `Custom`: User-defined thresholds via web interface
- ✅ Real-time WebSocket updates (no polling required)
  - Updates sent every 0.1 seconds during monitoring
  - Auto-reconnect on connection loss
  - WebSocket endpoint: `ws://host/ws/noise-monitor/`
- ✅ Web dashboard with dual metrics display
  - Visual LED indicators on screen matching physical LEDs
  - Progress bars for both instant and session averages
  - Status banner showing monitoring state
  - History graph of the last 20 minutes (240 readings), drawn as inline SVG
  - The graph reads in **dB**: the axis is labelled in dB and the newest session
    and instant averages are printed at the end of their lines. The scale behind
    those numbers is the plugin's own 0-100 relative one (RMS → dBFS over a 60 dB
    window), not calibrated dB SPL — see `docs/teacher/plugins/noise-monitor.md`
  - The graph keeps up on its own: the page re-fetches the card every minute
    (`/plugins/edupi/noise_monitor/chart/`, `noise_monitor:history_chart`), so
    readings taken after the page was opened appear and the window slides. The
    server still draws the chart, so there is no charting library and no internet
    needed; a failed fetch leaves the graph already on screen untouched, and a
    hidden tab is not polled
- ✅ LED brightness control (10-100%)
- ✅ Session reset functionality
- ✅ Historical noise data tracking with database storage (one reading every 5 seconds)
- ✅ Starts on its own when the Pi is switched on; switchable off from the dashboard
- ✅ Skipped in processes that are not the server: management commands, and the test run

**Technical Implementation:**
- Django Channels for WebSocket support
- Async WebSocket consumer at `plugins/edupi/noise_monitor/consumers.py`
- Singleton noise monitoring service with threading
- GPIO PWM control for dual RGB LEDs
- Mock mode for development on non-Pi systems

**Access URLs:**
- Dashboard: `/plugins/edupi/noise_monitor/`
- Configuration: `/plugins/edupi/noise_monitor/config/`
- API: `/plugins/edupi/noise_monitor/api/level/`

#### Routines Plugin ✅

**User Story**: As a teacher, I want to define classroom routines that the system reads aloud so that students can follow along.

**Features Implemented:**
- ✅ Multi-engine TTS support:
  - pyttsx3 (offline)
  - edge-tts (online, high quality)
  - gTTS (Google TTS, online)
- ✅ Audio file upload (MP3/WAV) to override TTS
- ✅ Line-by-line playback with synchronized highlighting
- ✅ USB Presenter support:
  - Compatible with standard USB HID presenters
  - Configurable button mappings
  - Auto-detection when plugged in
  - Graceful degradation on non-Linux systems
- ✅ Real-time WebSocket sync
- ✅ Pre-built routines:
  - Hand Warming Exercise
  - Finger Stretch
  - Deep Breathing
- ✅ Category management (Warm-up, Transition, Cooldown)
- ✅ Keyboard shortcuts (Space, Arrows, Escape)
- ✅ TTS preview with live testing

**Technical Implementation:**
- TTS Manager with multi-engine support
- Audio Player using pygame
- Routine Player with line-by-line control
- Presenter Handler with evdev support (Linux)
- WebSocket Consumer for real-time sync
- WebSocket routing added to ASGI config

**Access URLs:**
- Dashboard: `/plugins/edupi/routines/`
- Player: `/plugins/edupi/routines/<id>/play/`
- API: `/plugins/edupi/routines/api/`
- WebSocket: `ws://localhost:8000/ws/routines/`

#### Translations ✅

**Languages Supported:**
- ✅ English (primary)
- ✅ Romanian (secondary)

**UI Elements Translated:**
- ✅ All user-facing text
- ✅ Navigation menu
- ✅ Dashboard elements
- ✅ Status messages
- ✅ Error messages
- ✅ Every plugin catalogue complete: `translation_audit.py` reports 0 untranslated
  strings across activity_timer, lcd_display, noise_monitor, routines and
  touch_piano (173 were missing)
- ✅ Each `.po` compiles to the `.mo` of its own name, so `djangojs.mo` can no
  longer replace the interface catalogue with the strings the browser needs
- ✅ A plugin catalogue with an entry missing, empty, or defined twice fails the
  test suite, as does a `.po` the compiler cannot turn into a usable catalogue,
  and a `.mo` already built in the working tree that no longer matches its source
- ✅ Compiled catalogues are **not tracked**: every deploy rewrites them, so a
  tracked `.mo` left the working tree dirty after any translation change and the
  next update stashed that and kept it. The suite fails if a `.mo` is ever
  committed again, and a fresh clone (no `.mo` at all) passes — verified by
  copying the tree without them and running the translation tests
- ✅ A catalogue that will not compile is reported with its reason during install
  and update, instead of being swallowed and reported as "no translations"
- ✅ Install and update compile with the repository's own compiler
  (`uv run python compile_translations.py`, polib) instead of
  `django-admin compilemessages`, which shells out to GNU `msgfmt` — a tool no
  script installs and a Pi does not have. Translations therefore compile on a
  device whose only network is its own hotspot, with no system package to add.
  `tests/test_translation_catalogues.py` proves the compiler runs with `PATH`
  emptied and checks all three deploy scripts for the old command
- ✅ No template tag spans a line break, so no template source is ever printed
  into a page. Django's lexer has no DOTALL flag, so a `{# ... #}` or
  `{{ ... }}` left open at the end of a line is not a tag at all and reaches the
  reader as literal text — a failure no test would otherwise catch. Two had
  shipped (`base.html` printed its own comment, `home.html` printed a
  `{% trans %}` in the "No Apps Installed" card); `tests/test_template_tags.py`
  now fails the suite on any recurrence

### Configuration

- Environment variables for sensitive settings
- JSON/YAML config files for profiles
- Database migrations for schema changes

## Deployment

### Production Deployment on Raspberry Pi

For deploying Edu-Pi as the primary application that starts automatically on boot:

Use the provided install script which handles all setup:

```bash
bash install-raspberry-pi.sh
```

Or update an existing installation:

```bash
bash update.sh
```

Both `update.sh` and the web update path (`update-web.sh`) re-execute
themselves once if the pull replaced the script mid-run. A running bash
process reads its script from the open file descriptor, and `git pull`
swaps the file by atomic rename, so without the re-exec the in-flight run
would keep executing the pre-pull code and any change the script makes to
its own logic would silently wait for the next run. The re-executed run is
marked with `TINKO_UPDATE_REEXEC=1` so it cannot loop.

The guard watches two files, not one: the running script **and**
`scripts/update_infra.sh`, which the scripts `source` before the pull. A
sourced file is parsed once, into functions, so a pull that changes a helper
in it leaves the run calling the old body — the same staleness one layer
deeper. It is the reason the dashboard power helper was silently not
installed on the field Pi on 2026-09-26 (the pull landed
`install_power_helper()` at 18:12:15, the run then called the *old*
`setup_update_infrastructure()` and rewrote `/etc/sudoers.d/tinko-update`
with the pre-fix contents at 18:12:31, and the update still reported
success: `update.sh` itself had not changed, so a one-file digest matched).
The log names whichever watched file moved, rather than assuming it was the
script.

#### The Live Database Is Never Touched by an Update

`db.sqlite3` is written by the running application, so it is always modified
when an update runs. Git must never stash, merge or check out that file —
doing so replaces the teacher's live data with whatever was last committed.
Both update scripts therefore move it out of the working tree before the
stash (`hide_live_db`), and move it back on **both** the success and failure
paths (`restore_live_db`). `recover_orphaned_db` puts back a database left
aside by an update that died mid-pull; it never deletes anything, and if a
live database is present too it keeps both, the leftover renamed to
`db.sqlite3.update-tmp-*.recovered`.

The database is consequently **not tracked in git**. The working tree only
needs it to exist; `migrate` creates it on a fresh install. Its untracked
state is enforced by `.gitignore`, which also ignores the `.update-tmp-*`
names the scripts use while the file is moved aside.

#### Uploaded Files Are Never Touched by an Update

`media/` holds what the running app writes for the teacher: the school logo
uploaded from Settings → Global, and the audio the routines plugin speaks. The
logo was tracked in git, so an update stashed the teacher's upload, the merge
checked the committed copy back out over it, and the logo the school had chosen
was replaced — the same class of bug as the database.

Both update scripts therefore move **every file git still tracks under
`media/`** out of the working tree for the duration of the pull
(`hide_media`) and back afterwards on both paths (`restore_media`), with
`recover_orphaned_media` putting back a file left aside by an update that died
mid-pull. Like the database guard it never deletes: if a live file is present
too, the leftover is kept as `*.update-tmp-*.recovered`.

Two properties worth keeping:

- The list of guarded files comes from `git ls-files`, not from a hard-coded
  path, so generated audio (never tracked) is not copied around on every update
  and a future upload location is covered automatically.
- The guard **retires itself**. It exists because of one commit — the one that
  untracks `media/` — whose merge deletes the tracked files from the working
  tree. After that commit there is nothing tracked, the guard does nothing on
  every later update, and there is no leftover mechanism to remove.

Untracking was a deliberate two-step order, as it was for the database: the
protection had to be **running on the Pi** before the untrack commit landed, or
that update's merge would have deleted the live logo before any code could save
it. Step one shipped the guard (verified running on the Pi); step two,
`git rm --cached media/site/logos/…` with `media/` in `.gitignore`, followed in
its own commit. That is the one update in which the guard does its work — its
log reads *"Moved 2 uploaded file(s) aside for the pull"* and then
*"Restored media/site/logos/logo.png"* — and every later update finds nothing
tracked there and leaves `media/` entirely alone.

`media/` is consequently not tracked in git. Nothing needs it to exist up
front: the logo upload and the TTS cache both create their directories, and a
fresh clone simply has no `media/` until the first upload.

#### An Interrupted Update Does Not Block the Next One

The dashboard tracks an update with an `UpdateStatus` row (it must survive a
reboot), while the run itself is tracked by the `trigger` and `status.json`
files under `/run/tinko-update`, which does **not** survive a reboot. Switching
the Pi off mid-update therefore left a row saying *in progress* with nothing
behind it, and **Update Now** answered *Update already in progress* to every
later attempt until the row was a day old — the only reconciliation rule was
that 24-hour backstop.

A run that is really in progress leaves both files behind, so
`views.update_is_running()` asks for both: no trigger file (the daemon removes
it only after the script is finished with it) or no `status.json` reading
`in_progress` means nothing is running, and `reconcile_update_records()` marks
such rows failed. The grace period before a row may be abandoned — two minutes
— covers the moment between creating the row and the daemon reading the trigger,
and a second teacher clicking at the same time. Failed rows do not count toward
the 5-minute rate limit, so an abandoned attempt does not also cost the teacher
five minutes. The 24-hour rule remains as a backstop for the case where the
files are present but the daemon is permanently stuck.

`tinko-update.service` sets `PYTHONUNBUFFERED=1`: Python block-buffers stdout
when it is not a terminal, so without it the daemon's streamed log never reached
the journal and an update that died mid-run left no trace to diagnose. For the
same reason `setup_update_infrastructure()` no longer restarts the daemon while
a trigger file is present — a CLI `update.sh` run on a Pi that is updating
itself from the dashboard would otherwise kill the running update and leave
exactly the abandoned record above.

#### The Trigger Directory Is Owned by Two Users

Web updates pass through `/run/tinko-update`: `tinko.service` (the web app, an
unprivileged user) writes `trigger`, and `tinko-update.service` (root) consumes
it and writes `status.json`/`stage.json`. `/run` is a tmpfs, so the directory is
gone after every boot and is recreated by the root daemon — and a directory
root creates under root's umask is `drwxr-xr-x`, which the web app cannot write
to. The install-time `chmod 777` is lost at the first reboot, which broke every
web update with `Permission denied: '/run/tinko-update/trigger'`.

Two things keep it working, because either alone leaves a case uncovered:

- `update_daemon.py` `ensure_directories()` sets the mode itself (0777) each
  time it starts, since it is the process that recreates the directory.
- `views.write_trigger_file()` repairs the directory with the passwordless
  `mkdir -p` / `chmod 777` the installer's sudoers file grants, and retries the
  write once, so a Pi running an older daemon still recovers from the web UI.

The failure is reported with the directory and the fix in the message rather
than as a bare errno, and only after the repair has been tried.

#### The Power Button Halts Through a Root-Owned Helper

The dashboard's **Shutdown** button POSTs `/power/shutdown/`, which runs
`sudo -n /usr/local/sbin/tinko-poweroff` — a root-owned script the app user
cannot rewrite. The halt chain (`shutdown now`, then bounded force-cut
fallbacks) lives in that helper, not in the view, so the sudoers grant is the
power-off rather than a shell.

- `install_power_helper()` in `scripts/update_infra.sh` installs the helper as
  `root:root` mode 0755 and writes `/etc/sudoers.d/tinko-poweroff` granting the
  service user exactly two invocations: the bare command (`""`, the sudoers
  idiom for "no arguments") and `--check`.
- The rule is validated with `visudo -cf` **before** it is installed. A
  malformed file in `sudoers.d` makes sudo refuse *every* command for that
  user, which would take the update system's own rules, the run-directory
  repair and the service restarts down with it.
- Every path installs it: the installer and `update.sh` through
  `setup_update_infrastructure()`, and `update-web.sh` directly — the web
  script never called that function, so a Pi updated only from the dashboard
  would otherwise never receive the helper.
- The endpoint runs the helper's `--check` **before** spawning the halt and
  reports the helper's own message when it fails. It used to spawn
  `sudo bash -c "<chain>"` and answer `ok` immediately with stderr discarded:
  that worked only because Raspberry Pi OS grants the app user
  `NOPASSWD: ALL`, so with Tinko's own rules alone the teacher would have seen
  *"Tinko is shutting down..."* forever while the Pi kept running, with nothing
  logged. `--check` is safe to run by hand and is the chain minus the halt.
- The two rules that Tinko used to install for the button (`systemctl poweroff`,
  `/usr/sbin/shutdown`) were removed: nothing in the code called either binary,
  and the second also allowed `sudo shutdown -r now` — a reboot the app has no
  business having.
- The OS's own `/etc/sudoers.d/010_pi-nopasswd` is deliberately left alone.
  Install and update call `sudo` non-interactively, so removing it would make
  them fail on a password prompt. Tinko's rules no longer depend on it. Note
  what follows from that: while the blanket rule exists, the sudoers files —
  not any sandbox knob — are what bound what the app may do as root.
- `tinko.service`'s `CapabilityBoundingSet` must keep `CAP_SETUID` and
  `CAP_SETGID` (plus `CAP_AUDIT_WRITE`, which only silences sudo's audit
  plugin), alongside `CAP_NET_BIND_SERVICE` for port 80. `sudo` is setuid root
  and the clamp limits the capabilities it gains, so a set without SETUID/SETGID
  leaves sudo unable to `setgid(0)`: **every** `sudo` from inside the app dies
  with *"unable to change to root gid: Operation not permitted"*. Found
  2026-09-26 on the first real press of the button, which had been broken on the
  field Pi for as long as the clamp existed — and the same clamp was silently
  killing the run-directory repair in `core/update_system/views.py`. The three
  unit heredocs (installer, `update.sh`, `update-web.sh`) are held in step by
  `tests/test_power_shutdown.py`. A shell over SSH is *not* subject to the
  service's sandbox, so `--check` prints `ok` while the button fails; the app's
  own reason is in `journalctl -u tinko`.
- A Pi cannot be woken remotely after a halt, so the button is only ever
  pressed by someone who can reach its power.

#### Systemd Services

The install script creates two systemd services that work together:

**1. WiFi Captive Portal** (`/etc/systemd/system/tinko-wifi.service`):
- Runs `startup_check.sh` on boot to detect internet connectivity
- If no internet: creates "Tinko-Setup" hotspot and starts Flask portal
- Uses `Type=oneshot` so systemd waits for it to finish before starting Django
- If internet available: exits immediately, Django starts
- The Pi's LCD shows the hotspot **name and password** while the portal is up, so
  a teacher who has just unboxed the Pi can see what to connect a phone to
  (`portal.py` `_show_wifi_on_lcd`). The portal switches itself to the project
  venv's interpreter for this, because the adafruit/PIL LCD stack is not in the
  system Python that `startup_check.sh` launches it with
- `wifi_worker.sh` (run by the portal with the typed SSID and password) tears the
  hotspot down, joins the network, kills the portal and stops dnsmasq. It matches
  existing profiles on the SSID they carry, tries the stored password before the
  typed one, restores the old password if the new one fails, and reports whether
  the internet is actually reachable afterwards (a network with its own sign-in
  page fails this probe and is logged as such)
- `sudo TINKO_DRY=1 bash wifi_worker.sh <SSID> <PASSWORD>` prints what it would do
  and touches nothing, as `startup_check.sh` already could

```ini
[Unit]
Description=Tinko Wi-Fi Captive Portal Check
After=NetworkManager.service
Before=tinko.service
StartLimitIntervalSec=120
StartLimitBurst=3

[Service]
Type=oneshot
RemainAfterExit=no
ExecStart=/bin/bash /home/tinko/startup_check.sh
User=root
Restart=on-failure
RestartSec=10
```

**2. Tinko Django App** (`/etc/systemd/system/tinko.service`):
- Starts after the captive portal check completes
- Runs Daphne ASGI server on port 80 for WebSocket support

```ini
[Unit]
Description=Tinko Educational Platform
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=tinko
WorkingDirectory=/home/tinko/edu-pi
Environment="PATH=/home/tinko/.local/bin"
Environment="PYTHONPATH=/home/tinko/edu-pi"
Environment="DJANGO_SETTINGS_MODULE=config.settings"
ExecStart=/home/tinko/.local/bin/uv run daphne -b 0.0.0.0 -p 80 config.asgi:application
Restart=always
RestartSec=3
```

#### Management commands:
```bash
sudo systemctl status tinko-wifi  # Captive portal status
sudo systemctl status tinko        # Django app status
sudo journalctl -u tinko-wifi -f   # Captive portal logs
sudo journalctl -u tinko -f        # Django app logs
cat /var/log/tinko_wifi.log        # WiFi connection log
```

---

_Last updated: 2026-04-13_

### Documentation

- **Full Documentation**: Available via `uv run mkdocs serve` (Material for MkDocs)
- **Update System**: `docs/reference/update-system.md` — the three update paths,
  what install and update write outside the repository, the files protected
  across a pull, the sourced-file re-exec guard, the persistent-journal setup,
  and the service capability settings (`AmbientCapabilities` vs
  `CapabilityBoundingSet` and the app's own `sudo` calls). Added 2026-09-26 with
  the power-button/capability work; the April design spec it supersedes now says
  so at the top.
- **Hosts the Pi answers to**: `ALLOWED_HOSTS` in `.env` was install-day truth
  and the Pi takes its address over DHCP — the field Pi was installed at
  `192.168.68.63`, came up on `.66`, and answered `400 Bad Request` there and for
  the bare hostname `tinko`. `config/settings.py` now merges the configured list
  with the machine's own names (hostname, `.local`, the address of the interface
  that reaches the network), so a teacher is never locked out by a moved address.
  Added 2026-09-27, after the post-power-cycle check on the field Pi.
- **Journal across reboots**: the images kept the journal on tmpfs, so a power
  cut erased the record of why a Pi halted — precisely what the dashboard Power
  button produces. `install_persistent_journal()` in `scripts/update_infra.sh`
  sets `Storage=persistent` with a `SystemMaxUse`/`RuntimeMaxUse` cap, runs on
  install and on both update paths, and reports where journald actually put the
  log. Three things are needed, and the first version had only the middle one:
  the drop-in must out-sort the vendor's `40-rpi-volatile-storage.conf`
  (`Storage=volatile`), journald only opens `/var/log/journal` after a flush
  (`journalctl --flush`, which is why the setting alone changed nothing on a
  running Pi), and log2ram only backs the journal up to disk when its `File path`
  is under `/var/log`. Verified on the field Pi without a reboot. Added
  2026-09-27.
- **Clock after a boot**: a Pi 4 has no RTC and the image has no `fake-hwclock`,
  so until NTP answers the clock is PID1's restored
  `/var/lib/systemd/timesync/clock` mtime — the moment the Pi last shut down.
  `install_timesync_config()` retries NTP every 5 s instead of the default 30 s
  (the field Pi's first sync landed 42 s after boot, the time wifi and DHCP
  take), and `ensure_clock_is_set()` settles the clock before every update pull,
  falling back to a web server's `Date:` header for networks that drop UDP 123.
  Both are non-fatal and honest about the outcome; the app's own start is
  deliberately not gated on `systemd-time-wait-sync`. Added 2026-09-27.
- **Displayed time is the local time**: `TIME_ZONE` was hardcoded `"UTC"` while
  `.env` — written by the installer from `timedatectl` — said
  `Europe/Bucharest` and was never read, so every time the app showed was three
  hours behind the wall clock (the noise chart's labels, admin timestamps,
  template `|date`; Django also exports this setting as the process's `TZ`, so
  even `datetime.now()` followed it). `settings.time_zone()` now derives it:
  the machine's own zone (`/etc/timezone`, else the `/etc/localtime` symlink
  into `/usr/share/zoneinfo`), then `.env`, then UTC — a value is only accepted
  if `zoneinfo` can resolve it, since Django raises on conversion with an
  unresolvable zone. The places that format a stored time for a person convert
  with `timezone.localtime()` first, because `strftime` on an aware datetime
  prints its own offset. `tzdata` added so the lookup works on Windows too.
  Added 2026-09-27.
- **Live clock in the navbar**: the header shows the Pi's current time next to
  the menu, ticking once a second, so a teacher can check the wall clock without
  leaving the page. It renders the server's time on first paint and updates it
  from the browser's own clock, so it stays right while the page is open.
  Added 2026-09-27.
- **The SD card is not the thing that fails**: the card is the Pi's only disk and
  the machine's power is cut at the wall, so the target is fewer, larger, less
  frequent writes. The app's own share is in code — `logs/django.log` and
  `logs/lcd_display.log` rotate at 1 MB keeping 2 backups, the LCD logger is off
  `DEBUG` (it was logging every panel refresh: 8.7 MB in weeks), SQLite runs
  `journal_mode=WAL` with `synchronous=NORMAL` and a 200-page autocheckpoint, and
  noise readings older than 24 h are deleted hourly (26,369 rows accumulated in a
  day and a half). `optimize_for_sd_card()` in `scripts/update_infra.sh` handles
  the operating system's share: `apt-daily`/`apt-daily-upgrade` timers off (so
  OS packages only move by hand), zram writeback off via the supported
  `/etc/rpi/swap.conf.d` drop-in (`disable` alone does not work — the unit is
  generated at every boot), `commit=600` on the root mount, kernel writeback
  intervals of 60 s, `/var/tmp` on tmpfs via a mount unit rather than an fstab
  line, Bluetooth off, and `log2ram` installed by the project rather than
  assumed. Every step is idempotent, non-fatal, and reversed by `uninstall.sh`;
  what each one costs is documented in `docs/reference/sd-card.md`. Added
  2026-09-27.

  Verified on the field Pi after the first update and reboot: timers, zram
  writeback, `/var/tmp`, the sysctls, log2ram and Bluetooth all applied — and
  `commit=600` had **not**. `sd_fstab_verify()` was reading `findmnt --verify`'s
  output wrong: on a table with nothing wrong with it findmnt prints
  "Success, no errors or warnings detected" and *no counts line at all*, so a
  parser that looks for the counts read the cleanest possible fstab as a
  rejection and refused to install. It now recognises all three output shapes
  (clean / counts / no summary — a parse error makes it exit 139), and "cannot
  tell" is a refusal, because refusing leaves the Pi as it was. Four tests cover
  the shapes. Fixed 2026-09-27.
- **The write-ahead log belongs to the database**: the update scripts moved
  `db.sqlite3` aside around the pull but left `db.sqlite3-wal` and
  `db.sqlite3-shm` in the tree, and a WAL whose database has gone describes a
  state that no longer exists — SQLite replays what it finds.
  `hide_live_db()`/`restore_live_db()` now carry all three, and
  `recover_orphaned_db()` recovers an interrupted run with its siblings intact
  rather than renaming a WAL over its database. Added 2026-09-27.
- **Switching off is the teacher's job, and the dashboard is how**: the SD-card
  settings defer writes (`commit=600`, a 60 s kernel writeback interval), which
  costs data only on an *unplanned* cut — an orderly halt stops the app, closes
  the database and flushes the filesystems before the power goes. The teacher
  docs therefore say it plainly, in `teacher/dashboard.md` and
  `teacher/first-steps.md`: press **Shutdown**, wait for the green activity light
  to stop, then unplug, and never switch it off at the wall while it is running.
  No `sync` was added to the power helper — the orderly halt already does it, and
  the guidance covers the case the helper could not (a plug pulled mid-halt, or
  the force-cut fallback, neither of which syncs). Added 2026-09-27.
- **Developer Guidelines**: `AGENTS.md`
- **Code Standards**: PEP 8 with 88-character line length
- **Admin User**: admin / admin123
- **Access URLs:**
  - Dashboard: `http://localhost:8000/`
  - Admin Panel: `http://localhost:8000/admin/`
  - Plugin Management: `http://localhost:8000/admin/plugins/`
  - Routines: `http://localhost:8000/plugins/edupi/routines/`
  - Noise Monitor: `http://localhost:8000/plugins/edupi/noise_monitor/`
  - Activity Timer: `http://localhost:8000/plugins/edupi/activity_timer/`
  - Touch Piano: `http://localhost:8000/plugins/edupi/touch_piano/`
