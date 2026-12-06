# Lessons & Games

Lessons & Games is the shelf for the games and lessons you make with an AI
assistant. Ask ChatGPT, Gemini or Claude for a **single HTML file** (the page,
its styles and its script all in one file), upload it here, and open it later
from the dashboard on the classroom Pi.

The item opens inside Tinko: the navigation bar stays, and the lesson fills the
rest of the page.

## Uploading an item

Open **Lessons & Games** from the dashboard and press **Upload**.

1. **Choose the file.** Drag it onto the dashed area, or tap the area on a
   phone or tablet to pick it from storage. Only `.html` and `.htm` files are
   accepted, up to **10 MB**.
2. **Title.** Prefilled from the file name; change it to what you will search
   for later ("Fractions quiz", not "game_v3").
3. **Description.** Optional, but useful: a line about the topic or the
   instructions.
4. **Year, Class, Type.** Where the item belongs. The class list follows the
   year you pick.
5. Press **Upload**.

**Publishing a fixed version.** Upload the new file with the same title, class
and type and Tinko replaces that item's file in place: the link, bookmarks and
history stay the same, the old file is deleted, and a toast says the item was
updated. Titles ending in `v2`, `v3`, `final`, `fixed`, `copy`, `rev` or `(1)`
count as the same title, so `game.html` and `game_v2.html` update one item; a
trailing plain number does not (`Game 2` is a different game). A different
title — or the same title in another class or type — is a new item. The item's **Edit** page also has **Replace file (optional)** for
changing only the file.

If the file loads anything from the internet — a font, a style sheet, a script
from a CDN — Tinko stores the item but warns you and shows a **Needs internet**
badge on its card. A classroom Pi may have no internet at all, so a lesson that
depends on a CDN will look broken in class. Ask the assistant for a file with
**no external links** if the room is offline.

## Prompt for an AI assistant

Settings → **Lessons & Games** carries a ready-made prompt. Copy it into an AI
chat (ChatGPT, Claude, Gemini — any of them), replace `[SUBJECT]`, `[GRADE]` and
`[TOPIC]`, and upload the single file it returns.

The prompt asks the assistant for:

- one complete `.html` file, with CSS in `<style>` and JavaScript in `<script>`
- no build step and no separate files
- Tailwind through its CDN, or plain CSS if the game must work offline
- Tinko's palette — deep green `#1B5E43`, amber `#F2B233`, paper `#F7F6F1`,
  ink `#1F2937`, success `#2E7D5B`, danger `#C0392B` — as CSS variables
- large touch targets, a title, instructions, a Start/Restart button and a score
- `localStorage` for progress, and no network calls
- Romanian on-screen text unless the teacher asks otherwise

The result needs no server and no internet once uploaded; Tailwind from the CDN
is the only part that needs a connection, and the item card warns when a file
references an external host.

The games read their instructions and feedback aloud with a female Romanian
voice. The first time a phrase is spoken, Tinko generates it on the Pi (edge-tts
Alina, or Google's Romanian voice when Microsoft blocks the Pi) and caches it;
after that it plays instantly, even offline. If no voice service is reachable,
the game falls back to the browser's own voice.

## Finding an item

The plugin opens on the list of years:

```
1st year        2nd year        3rd year
3 classes       2 classes       1 class
12 items        5 items         2 items
```

- Click a **year** to see its classes.
- Click a **class** (a subject, such as Math or Languages) to see its items.
- Use the **type chips** at the top (All, Game, Lesson, Exercise, …) to narrow
  the list; each chip shows how many items it holds.
- Click an item's title to open it.

Each card shows the type, the upload date, the file size and the description.
**Edit** changes the title, description, place or file; **Delete** removes the
item and its file.

On the item page, **Open in a new tab** opens the lesson on its own, which is
handy for a projector or a second screen. **Edit** and **Delete** stay beside
the title.

## Managing years, classes and types

Open **Settings → Lessons & Games** (the same page is linked from the plugin's
error messages when nothing is set up yet).

- **Years** — the years of study you teach ("1st year", "2nd year", …).
- **Classes** — the subjects inside each year. The same subject name may exist
  under two years; they are separate lists, because the content differs.
- **Types** — what an item is: Game, Lesson, Exercise. Three types are created
  for you the first time; add your own ("Test", "Worksheet", "Song") freely.

Every row can be renamed and deleted. **Drag the handle (☰)** to reorder rows;
on a touch screen use the ↑ and ↓ buttons. A class can also be dragged into
another year's list, or moved with the year selector in its rename form.

A year, class or type that is still in use cannot be deleted: Tinko says how
many items still depend on it. Move or delete those items first.

## Where the files live

Uploaded files are stored on the Pi under `media/lessons/` with a random name;
the original filename is kept only for display. They are not part of a Tinko
update and are not overwritten by one. They **are** included in the download
from **Settings → System → Backup**.

## Good to know

- The plugin, like the other apps, is open to anyone on the classroom network.
  The content is expected to come from you.
- Replacing a file keeps the item's place and history; the old file is removed.
- A single item is one self-contained HTML file. If an assistant gives you a
  folder with separate `.css` or `.js` files, ask it to inline them into one
  file before uploading.
