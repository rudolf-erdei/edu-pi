"""Robot faces for the LCD, drawn with a single visual language.

Every mood is a combination of four parts — brows, eyes, cheeks, mouth — on a
rounded head outline. The two variants of a mood are pose changes (blink,
wider grin, shout) rather than colour changes, so the 5 s / 2 s alternation
reads as the robot being alive instead of a slide show.

Everything is geometry on a 320x240 landscape panel: no fonts, no external
images, high contrast for a screen seen across a classroom.
"""

from __future__ import annotations

from typing import Iterable, Optional, Tuple

from PIL import Image, ImageDraw

INK = (242, 247, 241)  # warm white
ACCENT = (126, 176, 132)  # brand leaf, for blush and catchlights
BLACK = (0, 0, 0)

Point = Tuple[float, float]


def _capsule(draw, cx, cy, width, height, fill=INK, radius=None):
    radius = height // 2 if radius is None else radius
    draw.rounded_rectangle(
        [cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2],
        radius=radius,
        fill=fill,
    )


def _stroke(draw, points: Iterable[Point], width: int, fill=INK):
    """A thick rounded stroke through points, with circular caps."""
    pts = list(points)
    draw.line(pts, fill=fill, width=width, joint="curve")
    r = width // 2
    for x, y in (pts[0], pts[-1]):
        draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _curve(cx: float, cy: float, width: float, depth: float, points: int = 24):
    """Quadratic arc: positive depth curves down, negative curves up."""
    half = width / 2
    return [
        (
            cx - half + width * (i / (points - 1)),
            cy + depth * (1 - ((i / (points - 1) - 0.5) * 2) ** 2),
        )
        for i in range(points)
    ]


def _eye_open(draw, cx, cy, width=62, height=78, look=(0, 0), lid=0):
    _capsule(draw, cx, cy, width, height)
    pupil_x = cx + look[0]
    pupil_y = cy + look[1] + 8
    r = 17
    draw.ellipse(
        [pupil_x - r, pupil_y - r, pupil_x + r, pupil_y + r], fill=BLACK
    )
    # Catchlight: the detail that makes the eye look lit rather than punched.
    draw.ellipse(
        [pupil_x - r + 3, pupil_y - r + 3, pupil_x - r + 8, pupil_y - r + 8],
        fill=ACCENT,
    )
    if lid > 0:
        draw.rectangle(
            [cx - width // 2 - 2, cy - height // 2 - 2,
             cx + width // 2 + 2, cy - height // 2 + lid],
            fill=BLACK,
        )


def _eye_arc(draw, cx, cy, width=62, height=34, down=False, stroke=9):
    bbox = [cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2]
    if down:
        draw.arc(bbox, start=10, end=170, fill=INK, width=stroke)
    else:
        draw.arc(bbox, start=190, end=350, fill=INK, width=stroke)


def _eye_line(draw, cx, cy, width=62, stroke=9):
    _stroke(draw, [(cx - width // 2, cy), (cx + width // 2, cy)], stroke)


def _brow(draw, cx, cy, width=70, inner_lift=0, outer_lift=0, stroke=8):
    """inner_lift is the end nearest the nose; negative raises it (worried)."""
    if cx < 160:  # viewer's left eye: inner end is the right one
        left, right = (cx - width // 2, cy + outer_lift), (cx + width // 2, cy + inner_lift)
    else:
        left, right = (cx - width // 2, cy + inner_lift), (cx + width // 2, cy + outer_lift)
    _stroke(draw, [left, right], stroke)


def _cheeks(draw, left_x, right_x, y):
    for x in (left_x, right_x):
        draw.ellipse([x - 20, y - 9, x + 20, y + 9], fill=(64, 96, 70))


def _smile(draw, cx, cy, width=190, depth=48, stroke=13):
    # Screen y grows downwards: a smile is lower in the middle than at the
    # corners.
    _stroke(draw, _curve(cx, cy, width, depth), stroke)


def _frown(draw, cx, cy, width=150, depth=44, stroke=13):
    _stroke(draw, _curve(cx, cy, width, -depth), stroke)


def _flat(draw, cx, cy, width=110, stroke=11):
    _stroke(draw, [(cx - width // 2, cy), (cx + width // 2, cy)], stroke)


def _shout_mouth(draw, cx, cy, width=80, height=92):
    draw.ellipse(
        [cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2],
        fill=INK,
    )
    draw.ellipse(
        [cx - width // 2 + 8, cy - height // 2 + 9,
         cx + width // 2 - 8, cy + height // 2 - 7],
        fill=BLACK,
    )


def _open_mouth(draw, cx, cy, width=176, height=88, tongue=True):
    bbox = [cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2]
    draw.chord(bbox, start=0, end=180, fill=INK)
    if tongue:
        draw.chord(
            [cx - width // 3, cy + 2, cx + width // 3, cy + height // 2],
            start=0,
            end=180,
            fill=ACCENT,
        )


def _small_o(draw, cx, cy, width=52, height=68, stroke=10):
    draw.ellipse(
        [cx - width // 2, cy - height // 2, cx + width // 2, cy + height // 2],
        outline=INK,
        width=stroke,
    )


def draw_face(draw, width, height, mood: str, variant: int = 0) -> None:
    """Draw one face. Width/height are the panel dimensions in pixels."""
    cx = width // 2
    eye_y = 104
    left_x, right_x = cx - 92, cx + 92
    brow_y = 44
    mouth_y = 178

    if mood == "happy":
        if variant == 0:
            for x in (left_x, right_x):
                _brow(draw, x, brow_y, inner_lift=-4, outer_lift=-2)
                _eye_open(draw, x, eye_y)
            _cheeks(draw, left_x - 22, right_x + 22, 158)
            _smile(draw, cx, mouth_y, width=190, depth=48)
        else:
            # A wink, not a second laugh: the animation alternates a smile
            # with one eye open and one closed, and laughing keeps both shut.
            for x in (left_x, right_x):
                _brow(draw, x, brow_y - 4, inner_lift=-6, outer_lift=-8)
            _eye_open(draw, left_x, eye_y)
            _eye_arc(draw, right_x, eye_y, down=False)
            _cheeks(draw, left_x - 22, right_x + 22, 158)
            _smile(draw, cx, mouth_y, width=200, depth=50, stroke=14)

    elif mood == "neutral":
        for x in (left_x, right_x):
            _brow(draw, x, brow_y, inner_lift=0, outer_lift=0)
        if variant == 0:
            for x in (left_x, right_x):
                _eye_open(draw, x, eye_y)
        else:
            for x in (left_x, right_x):
                _eye_arc(draw, x, eye_y + 2, width=36, height=16, down=True, stroke=6)
        _flat(draw, cx, mouth_y - 10, width=110)

    elif mood == "sad":
        for x in (left_x, right_x):
            _brow(draw, x, brow_y + 2, inner_lift=-10, outer_lift=4)
        if variant == 0:
            for x in (left_x, right_x):
                _eye_open(draw, x, eye_y + 2, look=(0, 8), lid=14)
            _frown(draw, cx, mouth_y - 8, width=150, depth=40)
        else:
            for x in (left_x, right_x):
                _eye_arc(draw, x, eye_y + 2, down=True)
            # A single tear on the robot's left cheek.
            draw.rounded_rectangle(
                [left_x + 30, eye_y + 26, left_x + 42, eye_y + 54],
                radius=5,
                fill=ACCENT,
            )
            _frown(draw, cx, mouth_y, width=160, depth=50)

    elif mood == "angry":
        for x in (left_x, right_x):
            if x < cx:
                _stroke(draw, [(x - 24, brow_y - 2), (x + 24, brow_y + 12)], 7)
            else:
                _stroke(draw, [(x - 24, brow_y + 12), (x + 24, brow_y - 2)], 7)
        if variant == 0:
            for x in (left_x, right_x):
                _eye_open(draw, x, eye_y + 2, height=44, lid=10)
            _frown(draw, cx, mouth_y, width=128, depth=34)
        else:
            for x in (left_x, right_x):
                _eye_line(draw, x, eye_y + 4, width=46)
            _shout_mouth(draw, cx, mouth_y - 2)

    elif mood == "laughing":
        for x in (left_x, right_x):
            _brow(draw, x, brow_y - 6, inner_lift=-6, outer_lift=-10)
        if variant == 0:
            for x in (left_x, right_x):
                _eye_open(draw, x, eye_y)
            _open_mouth(draw, cx, mouth_y - 8, width=186, height=94)
        else:
            for x in (left_x, right_x):
                _eye_arc(draw, x, eye_y, down=False)
            _open_mouth(draw, cx, mouth_y - 6, width=204, height=106)
        _cheeks(draw, left_x - 22, right_x + 22, 158)

    elif mood == "concentrated":
        if variant == 0:
            for x in (left_x, right_x):
                _brow(draw, x, brow_y + 2, inner_lift=2, outer_lift=0)
                _eye_open(draw, x, eye_y + 2, look=(0, -2), lid=18)
            _flat(draw, cx, mouth_y - 8, width=74, stroke=9)
        else:
            for x in (left_x, right_x):
                _brow(draw, x, brow_y, inner_lift=-2, outer_lift=0)
                _eye_open(draw, x, eye_y, look=(0, -9))
            _small_o(draw, cx, mouth_y - 4)


def render_face(
    mood: str,
    variant: int = 0,
    size: Optional[Tuple[int, int]] = None,
) -> Image.Image:
    """Render a face off-screen, optionally scaled for a thumbnail."""
    image = Image.new("RGB", (320, 240), "black")
    draw_face(ImageDraw.Draw(image), 320, 240, mood, variant)
    if size:
        image = image.resize(size, Image.LANCZOS)
    return image
