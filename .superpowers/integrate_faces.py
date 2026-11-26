import pathlib

p = pathlib.Path("plugins/edupi/lcd_display/lcd_service.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    "from .mood import Mood, MoodManager\n",
    "from . import faces as face_art\nfrom .mood import Mood, MoodManager\n",
    1,
)

s = s.replace(
    "            self._draw_smiley_face(draw, self._width, self._height)",
    '            face_art.draw_face(draw, self._width, self._height, "happy", 0)',
    1,
)
s = s.replace(
    "            # Draw eyes\n"
    "            self._draw_eyes(draw, self._width, self._height, big_grin=big_grin)\n"
    "\n"
    "            # Draw mouth\n"
    "            self._draw_mouth(draw, self._width, self._height, big_grin=big_grin)\n",
    "            face_art.draw_face(\n"
    '                draw, self._width, self._height, "happy", 1 if big_grin else 0\n'
    "            )\n",
    1,
)

mood_start = s.index("    def _draw_mood_face(")
mood_end = s.index("    def _draw_happy_face(")
smiley_start = s.index("    def _draw_smiley_face(")
show_face_start = s.index("    def show_face(")
happy_start = mood_end
animation_start = s.index("    def _animation_loop(")

delegate = '''    def _draw_mood_face(
        self, draw, width, height, mood: Mood, variant: int = 0
    ):
        """Draw a mood through the shared face renderer."""
        face_art.draw_face(draw, width, height, mood.value, variant)

'''

# Replace ranges from the end so earlier indices stay valid.
s = s[:animation_start] + s[animation_start:]  # no-op marker
s = s[:mood_start] + delegate + s[mood_end:]
# recompute after the short replacement
smiley_start = s.index("    def _draw_smiley_face(")
show_face_start = s.index("    def show_face(")
s = s[:smiley_start] + s[show_face_start:]
happy_start = s.index("    def _draw_happy_face(")
animation_start = s.index("    def _animation_loop(")
s = s[:happy_start] + s[animation_start:]

p.write_bytes(s.encode("utf-8"))
print("service delegates to faces.py; legacy drawing removed")
