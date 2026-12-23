"""The single exception type this package raises, and its stable error codes."""

#: The source is not JSON, not a JSON object, or could not be read.
INVALID_JSON = "invalid-json"
#: The source is neither TexturePacker-style JSON nor a SpriteSheetGen ``export.json``.
UNKNOWN_FORMAT = "unknown-format"
#: A frame, animation or ``meta`` value in the source is missing or malformed.
INVALID_SHEET = "invalid-sheet"
#: An option passed to the library is malformed.
INVALID_OPTION = "invalid-option"
#: A file is not a readable PNG.
INVALID_PNG = "invalid-png"
#: The sheet does not name an image, or the image cannot be opened.
MISSING_IMAGE = "missing-image"
#: A frame or animation was requested under a name the sheet does not have.
NOT_FOUND = "not-found"
#: A frame lies outside the sheet image, or the image has another size than the JSON says.
OUTSIDE_IMAGE = "outside-image"


class SpriteSheetError(ValueError):
    """A sprite sheet, its image or an option could not be used.

    ``code`` is one of the constants in this module, so callers can branch on it;
    the message names the value that failed, for example
    ``frame "hero.frame.w": must be a number ≥ 1, got 0``.
    """

    #: Stable, machine-readable identifier of what went wrong.
    code: str

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
