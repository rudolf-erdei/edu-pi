"""LCD service for LCD Display plugin.

Manages SPI communication with ILI9341 TFT LCD display using Adafruit libraries.
and handles drawing operations including mood-based face animations.
"""

import logging
import threading
import time
from typing import Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

from . import faces as face_art
from .mood import Mood, MoodManager

logger = logging.getLogger(__name__)

TEXT_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
)


def _text_font(size: int):
    """A scalable bold font, or Pillow's scalable default when none exists."""
    for path in TEXT_FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow cannot scale its default font
        return ImageFont.load_default()

# Try to import Adafruit libraries for LCD control
try:
    import digitalio
    import board
    import adafruit_rgb_display.ili9341 as ili9341
    from gpiozero import PWMLED

    LCD_AVAILABLE = True
    logger.info("Adafruit LCD libraries loaded successfully")
except ImportError as e:
    logger.warning(f"LCD libraries not available: {e}")
    LCD_AVAILABLE = False

    # Mock classes for development
    class MockDigitalInOut:
        """Mock digital input/output for development."""

        def __init__(self, pin):
            self.pin = pin
            self.value = False
            logger.info(f"Mock DigitalInOut initialized on pin {pin}")

    class MockSPI:
        """Mock SPI bus for development."""

        def __init__(self):
            logger.info("Mock SPI bus initialized")

    class MockBoard:
        """Mock board pins."""

        D22 = 22
        D23 = 23
        D24 = 24
        SPI = MockSPI()

    class MockILI9341:
        """Mock ILI9341 device for development."""

        def __init__(self, spi, rotation, cs, dc, rst, baudrate):
            self.spi = spi
            self.rotation = rotation
            self.cs = cs
            self.dc = dc
            self.rst = rst
            self.baudrate = baudrate
            self.width = 240
            self.height = 320
            logger.info(
                f"Mock ILI9341 display initialized ({self.width}x{self.height})"
            )

        def image(self, img):
            logger.debug("Mock display updated")

        def cleanup(self):
            logger.info("Mock ILI9341 display cleaned up")

    class MockPWMLED:
        """Mock PWM LED for backlight control."""

        def __init__(self, pin):
            self.pin = pin
            self._value = 1.0
            logger.info(f"Mock backlight initialized on pin {pin}")

        @property
        def value(self):
            return self._value

        @value.setter
        def value(self, val):
            self._value = max(0.0, min(1.0, val))
            logger.debug(f"Mock backlight set to {self._value}")

        def close(self):
            logger.info(f"Mock backlight on pin {self.pin} closed")

    digitalio = None
    board = MockBoard()
    ili9341 = MockILI9341
    PWMLED = MockPWMLED


class LCDService:
    """
    Service for managing SPI TFT LCD display.

    Handles initialization, drawing operations, and cleanup for
    ILI9341-based displays. Shows a smiling face on startup.
    """

    _instance = None
    _lock = threading.Lock()

    # Display dimensions (240x320 portrait by default for ILI9341)
    DEFAULT_WIDTH = 240
    DEFAULT_HEIGHT = 320

    # Pin assignments (using your working configuration)
    DEFAULT_PINS = {
        "cs": 22,  # GPIO 22 - Pin 15 (was Pin 24/GPIO 8)
        "dc": 24,  # GPIO 24 - Pin 18
        "rst": 23,  # GPIO 23 - Pin 16
        "bl": 18,  # GPIO 18 - Pin 12 - Backlight (PWM capable)
    }

    def __new__(cls):
        """Singleton pattern for LCD service."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the LCD service."""
        if self._initialized:
            return

        self._initialized = True
        self._device = None
        self._cs_pin = None
        self._dc_pin = None
        self._rst_pin = None
        self._spi = None
        self._backlight = None
        self._width = self.DEFAULT_WIDTH
        self._height = self.DEFAULT_HEIGHT
        self._rotation = 90  # Default to landscape mode
        self._is_initialized = False
        self._pins = self.DEFAULT_PINS.copy()

        # Animation loop attributes
        self._animation_thread = None
        self._animation_running = False
        self._animation_paused = False
        self._animation_lock = threading.Lock()

        # Mood management
        self._mood_manager = MoodManager()
        self._face_durations = (5.0, 2.0)  # 5s for main face, 2s for variation

        logger.info("LCDService initialized")

    def initialize(
        self,
        rotation: int = 90,
        backlight: int = 100,
        contrast: float = 1.0,
        pins: Optional[dict] = None,
    ) -> bool:
        """
        Initialize the LCD display.

        Args:
            rotation: Display rotation (0, 90, 180, 270)
            backlight: Backlight brightness (0-100)
            contrast: Display contrast (0.5-2.0)
            pins: Dictionary of pin assignments (cs, dc, rst, bl)

        Returns:
            True if initialization was successful
        """
        logger.debug(
            f"LCD initialize called - rotation={rotation}, backlight={backlight}"
        )
        logger.debug(
            f"LCD_AVAILABLE={LCD_AVAILABLE}, _is_initialized={self._is_initialized}"
        )

        if self._is_initialized:
            logger.warning("LCD already initialized")
            return True

        if not LCD_AVAILABLE:
            logger.warning("LCD libraries not available, using mock mode")
            try:
                self._setup_mock_device(rotation, backlight)
                return True
            except Exception as e:
                logger.exception("Failed to setup mock device")
                return False

        # Update pin assignments if provided
        if pins:
            self._pins.update(pins)

        try:
            logger.info(f"Initializing LCD with pins: {self._pins}")

            # Setup GPIO pins using digitalio
            logger.debug("Setting up GPIO pins...")
            self._cs_pin = digitalio.DigitalInOut(
                getattr(board, f"D{self._pins['cs']}")
            )
            self._dc_pin = digitalio.DigitalInOut(
                getattr(board, f"D{self._pins['dc']}")
            )
            self._rst_pin = digitalio.DigitalInOut(
                getattr(board, f"D{self._pins['rst']}")
            )
            logger.debug("GPIO pins setup complete")

            # Initialize SPI bus
            logger.debug("Initializing SPI bus...")
            self._spi = board.SPI()
            logger.debug("SPI bus initialized")

            # Initialize ILI9341 device
            logger.debug("Creating ILI9341 device...")
            self._device = ili9341.ILI9341(
                self._spi,
                rotation=rotation,
                cs=self._cs_pin,
                dc=self._dc_pin,
                rst=self._rst_pin,
                baudrate=16000000,  # 16MHz baudrate
            )
            logger.debug("ILI9341 device created successfully")

            # Update dimensions based on rotation
            if rotation in [0, 180]:
                self._width = 240
                self._height = 320
            else:
                self._width = 320
                self._height = 240

            # Initialize backlight with PWM
            logger.debug(f"Initializing backlight on GPIO {self._pins['bl']}...")
            self._backlight = PWMLED(self._pins["bl"])
            self.set_backlight(backlight)
            logger.debug("Backlight initialized successfully")

            self._rotation = rotation
            self._is_initialized = True

            logger.info(f"LCD initialized: {self._width}x{self._height} @ {rotation}°")

            # Clear screen first to ensure display is ready
            logger.debug("Clearing screen...")
            self.clear_screen()
            time.sleep(0.2)

            # Show splash text (replaces white flash during boot)
            logger.debug("Showing splash screen...")
            self.show_splash("Tinko")

            return True

        except Exception as e:
            logger.exception(f"Failed to initialize LCD: {e}")
            return False

    def _setup_mock_device(self, rotation: int, backlight: int):
        """Setup mock device for development."""
        self._cs_pin = digitalio.DigitalInOut(board.D22)
        self._dc_pin = digitalio.DigitalInOut(board.D24)
        self._rst_pin = digitalio.DigitalInOut(board.D23)
        self._spi = board.SPI()
        self._device = ili9341.ILI9341(
            self._spi,
            rotation=rotation,
            cs=self._cs_pin,
            dc=self._dc_pin,
            rst=self._rst_pin,
            baudrate=16000000,
        )
        self._backlight = PWMLED(self._pins["bl"])
        self.set_backlight(backlight)
        self._rotation = rotation
        self._is_initialized = True

        logger.info("Mock LCD device setup complete")
        self.show_smiley_face()

    def set_backlight(self, brightness: int) -> None:
        """
        Set the display backlight brightness.

        Args:
            brightness: Brightness level (0-100)
        """
        logger.debug(
            f"set_backlight called with brightness={brightness}, _backlight={self._backlight}"
        )
        if self._backlight:
            value = max(0, min(100, brightness)) / 100.0
            self._backlight.value = value
            logger.debug(f"Backlight set to {brightness}%")
        else:
            logger.warning("Cannot set backlight - _backlight is None")

    def show_smiley_face(self) -> None:
        """Display a simple smiling face on the LCD."""
        logger.debug(
            f"show_smiley_face called - _device={self._device}, _is_initialized={self._is_initialized}"
        )
        if not self._device:
            logger.warning("LCD not initialized, cannot show smiley face")
            return

        try:
            logger.debug("Creating image for smiley face...")
            # Create image with black background
            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)
            logger.debug(f"Image created: {self._width}x{self._height}")

            # Draw the smiley face
            logger.debug("Drawing smiley face...")
            face_art.draw_face(draw, self._width, self._height, "happy", 0)
            logger.debug("Smiley face drawn")

            # Display the image
            logger.debug("Displaying image on LCD...")
            self._device.image(img)
            logger.info("Smiley face displayed on LCD")

        except Exception as e:
            logger.exception(f"Failed to display smiley face: {e}")

    def show_face(self, big_grin: bool = False) -> None:
        """Display a face (:) or :D) on the LCD."""
        logger.debug(f"show_face called - big_grin={big_grin}, _device={self._device}")
        if not self._device:
            logger.warning("LCD not initialized, cannot show face")
            return

        try:
            # Create image with black background
            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)

            face_art.draw_face(
                draw, self._width, self._height, "happy", 1 if big_grin else 0
            )

            # Display the image
            self._device.image(img)
            face_type = "big_grin (:D)" if big_grin else "smile (:))"
            logger.info(f"Face displayed: {face_type}")

        except Exception as e:
            logger.exception(f"Failed to display face: {e}")

    def show_face_for_mood(self, mood: Mood, face_variant: int = 0) -> None:
        """Display a face based on mood and variant.

        Args:
            mood: The current mood
            face_variant: 0 for main face, 1 for variation
        """
        logger.debug(
            f"show_face_for_mood called - mood={mood.value}, variant={face_variant}"
        )
        if not self._device:
            logger.warning("LCD not initialized, cannot show face")
            return

        try:
            # Create image with black background
            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)

            # Draw face based on mood
            self._draw_mood_face(draw, self._width, self._height, mood, face_variant)

            # Display the image
            self._device.image(img)
            face_names = mood.get_face_names()
            face_name = face_names[face_variant]
            logger.info(f"Face displayed: {mood.value} - {face_name}")

        except Exception as e:
            logger.exception(f"Failed to display face: {e}")

    def _draw_mood_face(
        self, draw, width, height, mood: Mood, variant: int = 0
    ):
        """Draw a mood through the shared face renderer."""
        face_art.draw_face(draw, width, height, mood.value, variant)

    def _animation_loop(self):
        """Animation loop that alternates between mood faces (5s main / 2s variation)."""
        logger.info(
            f"Mood animation loop started - current mood: {self._mood_manager.current_mood.value}"
        )

        while self._animation_running:
            with self._animation_lock:
                if self._animation_paused:
                    time.sleep(0.1)
                    continue

                if not self._is_initialized:
                    logger.warning("LCD not initialized, stopping animation")
                    break

                current_mood = self._mood_manager.current_mood

                # Show main face (5 seconds)
                self._mood_manager._current_face_index = 0
                self.show_face_for_mood(current_mood, face_variant=0)

            # Wait 5 seconds
            for _ in range(50):  # 5 seconds in 0.1s increments
                if not self._animation_running:
                    break
                time.sleep(0.1)

            with self._animation_lock:
                if self._animation_paused or not self._animation_running:
                    continue

                # Show variation face (2 seconds)
                self._mood_manager._current_face_index = 1
                self.show_face_for_mood(current_mood, face_variant=1)

            # Wait 2 seconds
            for _ in range(20):  # 2 seconds in 0.1s increments
                if not self._animation_running:
                    break
                time.sleep(0.1)

        logger.info("Face animation loop stopped")

    def start_face_animation(self) -> None:
        """Start the face animation loop."""
        if self._animation_running:
            logger.warning("Animation already running")
            return

        if not self._is_initialized:
            logger.warning("LCD not initialized, cannot start animation")
            return

        self._animation_running = True
        self._animation_thread = threading.Thread(
            target=self._animation_loop, daemon=True
        )
        self._animation_thread.start()
        logger.info("Face animation started (5s :) / 2s :D)")

    def stop_face_animation(self) -> None:
        """Stop the face animation loop."""
        if not self._animation_running:
            return

        self._animation_running = False
        if self._animation_thread:
            self._animation_thread.join(timeout=2.0)
        logger.info("Face animation stopped")

    def pause_face_animation(self) -> None:
        """Pause the face animation (for when displaying other content)."""
        with self._animation_lock:
            self._animation_paused = True
        logger.info("Face animation paused")

    def resume_face_animation(self) -> None:
        """Resume the face animation."""
        with self._animation_lock:
            self._animation_paused = False
        logger.info("Face animation resumed")

    def is_animation_running(self) -> bool:
        """Check if animation is running."""
        return self._animation_running

    def set_mood(self, mood: Mood) -> bool:
        """Set the current mood for the robot face.

        Args:
            mood: The new mood to set

        Returns:
            True if mood was set successfully
        """
        if not self._is_initialized:
            logger.warning("LCD not initialized, cannot set mood")
            return False

        old_mood = self._mood_manager.current_mood
        self._mood_manager.current_mood = mood

        # Immediately display the new mood face
        self.show_face_for_mood(mood, face_variant=0)

        # Displaying text pauses the loop and leaves it paused. Choosing a mood
        # is the teacher asking for the face back, so resume the alternation.
        if self.is_animation_running() and self._animation_paused:
            self.resume_face_animation()

        logger.info(f"Mood changed from {old_mood.value} to {mood.value}")
        return True

    def set_mood_by_name(self, mood_name: str) -> bool:
        """Set mood by name string.

        Args:
            mood_name: Name of the mood (happy, neutral, sad, angry, laughing, concentrated)

        Returns:
            True if mood was set successfully
        """
        try:
            mood = Mood(mood_name)
            return self.set_mood(mood)
        except ValueError:
            logger.error(f"Invalid mood name: {mood_name}")
            return False

    def get_current_mood(self) -> Mood:
        """Get the current mood."""
        return self._mood_manager.current_mood

    def get_mood_description(self) -> str:
        """Get human-readable description of current mood."""
        return self._mood_manager.current_mood.get_description()

    def is_misbehaving(self) -> bool:
        """Check if current mood indicates classroom misbehavior."""
        return self._mood_manager.is_misbehaving_mood()

    def get_available_moods(self) -> list:
        """Get list of all available mood names."""
        return Mood.get_all_moods()

    def show_shutdown_screen(self) -> None:
        """A farewell screen: large BYE, one-line "Safe to unplug" beneath.

        The panel keeps this frame after the board halts, so it is the last
        instruction the teacher sees before pulling the cable.
        """
        if not self._device:
            logger.warning("LCD not initialized")
            return

        try:
            if self._animation_running and not self._animation_paused:
                self.pause_face_animation()

            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)
            margin = 10
            max_width = self._width - margin * 2

            big_font, _ = self._fit_text_lines(
                draw, ["BYE"], max_width, int(self._height * 0.52)
            )
            big_box = draw.textbbox((0, 0), "BYE", font=big_font)

            sub_font, _ = self._fit_text_lines(
                draw, ["Safe to unplug"], max_width, int(self._height * 0.28)
            )
            sub_box = draw.textbbox((0, 0), "Safe to unplug", font=sub_font)

            big_h = big_box[3] - big_box[1]
            sub_h = sub_box[3] - sub_box[1]
            gap = 14
            y = (self._height - (big_h + gap + sub_h)) // 2

            draw.text(
                ((self._width - (big_box[2] - big_box[0])) // 2 - big_box[0], y - big_box[1]),
                "BYE",
                font=big_font,
                fill="white",
            )
            y += big_h + gap
            draw.text(
                ((self._width - (sub_box[2] - sub_box[0])) // 2 - sub_box[0], y - sub_box[1]),
                "Safe to unplug",
                font=sub_font,
                fill="white",
            )

            self._device.image(img)
            logger.info("Shutdown screen displayed: BYE / Safe to unplug")

        except Exception as e:
            logger.error(f"Failed to display shutdown screen: {e}")

    def show_text(
        self,
        text: str,
        position: Optional[Tuple[int, int]] = None,
        font_size: Optional[int] = None,
    ) -> None:
        """Display text as large as the panel allows.

        A teacher uses this to hold up a letter or a word to the class, so the
        text is not a status line: the largest font that keeps the whole string
        inside the screen is chosen, then centred. ``font_size`` overrides the
        automatic fit when an exact size is wanted.
        """
        if not self._device:
            logger.warning("LCD not initialized")
            return

        try:
            was_running = self._animation_running and not self._animation_paused
            if was_running:
                self.pause_face_animation()

            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)

            margin = 8
            max_width = self._width - margin * 2
            max_height = self._height - margin * 2

            if font_size:
                lines = [text]
                font = _text_font(max(1, int(font_size)))
                boxes = [draw.textbbox((0, 0), text, font=font)]
            else:
                lines = [text]
                font, boxes = self._fit_text_lines(
                    draw, lines, max_width, max_height
                )
                # A short phrase reads much larger on two lines; single words
                # and letters are unaffected because they do not split.
                wrapped = self._balanced_lines(text)
                if len(wrapped) > 1:
                    wide_font, wide_boxes = self._fit_text_lines(
                        draw, wrapped, max_width, max_height
                    )
                    if wide_font.size > font.size:
                        lines, font, boxes = wrapped, wide_font, wide_boxes

            gap = 8
            heights = [box[3] - box[1] for box in boxes]
            block_height = sum(heights) + gap * (len(lines) - 1)

            if position is None:
                y = (self._height - block_height) // 2
                for line, box, height in zip(lines, boxes, heights):
                    width = box[2] - box[0]
                    x = (self._width - width) // 2 - box[0]
                    draw.text((x, y - box[1]), line, font=font, fill="white")
                    y += height + gap
            else:
                x, y = position
                for line, box, height in zip(lines, boxes, heights):
                    draw.text((x - box[0], y - box[1]), line, font=font, fill="white")
                    y += height + gap

            self._device.image(img)
            logger.info(
                f"Text displayed at {getattr(font, 'size', '?')}px: {text!r}"
            )

        except Exception as e:
            logger.error(f"Failed to display text: {e}")

    @staticmethod
    def _balanced_lines(text: str):
        """Split a phrase into two lines of similar length at word boundaries."""
        words = text.split()
        if len(words) < 2:
            return [text]

        best = None
        for index in range(1, len(words)):
            first = " ".join(words[:index])
            second = " ".join(words[index:])
            score = abs(len(first) - len(second))
            if best is None or score < best[0]:
                best = (score, [first, second])
        return best[1]

    @staticmethod
    def _fit_text_lines(draw, lines, max_width: int, max_height: int):
        """Largest font whose line block fits; returns (font, line bboxes)."""
        gap = 8
        low, high = 6, max(24, max_height * 2)
        best = None

        while low <= high:
            middle = (low + high) // 2
            font = _text_font(middle)
            boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
            width = max(box[2] - box[0] for box in boxes)
            height = sum(box[3] - box[1] for box in boxes) + gap * (len(lines) - 1)
            if width <= max_width and height <= max_height:
                best = (font, boxes)
                low = middle + 1
            else:
                high = middle - 1

        if best is None:
            font = _text_font(6)
            best = (
                font,
                [draw.textbbox((0, 0), line, font=font) for line in lines],
            )
        return best

    def clear_screen(self) -> None:
        """Clear the LCD screen (fill with black)."""
        if not self._device:
            logger.warning("LCD not initialized")
            return

        try:
            img = Image.new("RGB", (self._width, self._height), "black")
            self._device.image(img)
            logger.info("LCD screen cleared")
        except Exception as e:
            logger.error(f"Failed to clear screen: {e}")

    def show_splash(self, text: str = "Tinko") -> None:
        """Display large centered text as splash screen on boot."""
        if not self._device:
            logger.warning("LCD not initialized, cannot show splash")
            return

        try:
            img = Image.new("RGB", (self._width, self._height), "black")
            draw = ImageDraw.Draw(img)

            # Try system fonts, falling back to default
            font = None
            font_paths = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ]
            for fp in font_paths:
                try:
                    font = ImageFont.truetype(fp, 72)
                    break
                except (OSError, IOError):
                    continue

            if font is None:
                try:
                    font = ImageFont.load_default(size=72)
                except TypeError:
                    font = ImageFont.load_default()

            # Center text
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            x = (self._width - text_width) // 2
            y = (self._height - text_height) // 2

            draw.text((x, y), text, fill="white", font=font)
            self._device.image(img)
            logger.info(f"Splash screen displayed: '{text}'")

        except Exception as e:
            logger.error(f"Failed to display splash: {e}")

    def display_image(self, image_path: str) -> bool:
        """
        Display an image file on the LCD.

        Args:
            image_path: Path to the image file

        Returns:
            True if successful
        """
        if not self._device:
            logger.warning("LCD not initialized")
            return False

        try:
            img = Image.open(image_path)
            # Resize to fit display
            img = img.resize((self._width, self._height), Image.Resampling.LANCZOS)
            self._device.image(img)
            logger.info(f"Image displayed: {image_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to display image: {e}")
            return False

    def is_initialized(self) -> bool:
        """Check if the LCD is initialized."""
        return self._is_initialized

    def get_resolution(self) -> Tuple[int, int]:
        """Get the display resolution."""
        return (self._width, self._height)

    def cleanup(self) -> None:
        """Cleanup LCD resources."""
        if self._backlight:
            try:
                self._backlight.close()
                logger.debug("Backlight cleaned up")
            except Exception as e:
                logger.error(f"Error cleaning up backlight: {e}")

        if self._device:
            try:
                # Cleanup digitalio pins
                if self._cs_pin:
                    self._cs_pin.deinit()
                if self._dc_pin:
                    self._dc_pin.deinit()
                if self._rst_pin:
                    self._rst_pin.deinit()
                logger.debug("LCD device cleaned up")
            except Exception as e:
                logger.error(f"Error cleaning up LCD device: {e}")

        self._device = None
        self._cs_pin = None
        self._dc_pin = None
        self._rst_pin = None
        self._spi = None
        self._backlight = None
        self._is_initialized = False

        logger.info("LCD service cleaned up")


# Global LCD service instance
lcd_service = LCDService()
