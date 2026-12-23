"""Custom errors. GUI and CLI show these messages directly to the user."""


class StegoError(Exception):
    """Base class for all expected errors."""


class InvalidInputError(StegoError):
    """Empty message, short password, bad output path, etc."""


class UnsupportedFormatError(StegoError):
    """File is not a supported image, or not lossless where it must be."""


class CapacityError(StegoError):
    """Message is too large for the chosen cover image."""


class NoHiddenDataError(StegoError):
    """File does not contain data hidden by this tool."""


class CorruptedDataError(StegoError):
    """Hidden-data header exists but is damaged or inconsistent."""


class AuthenticationError(StegoError):
    """AES-GCM check failed: wrong password OR the file was modified."""
