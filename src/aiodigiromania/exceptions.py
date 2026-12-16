"""Exceptions raised by the Digi client. Everything derives from :class:`DigiError`."""

from __future__ import annotations


class DigiError(Exception):
    """Base Digi exception."""


class DigiConnectionError(DigiError):
    """Digi could not be reached or did not give a usable answer."""


class DigiAuthError(DigiError):
    """Credentials invalid."""


class DigiTwoFactorRequired(DigiError):
    """2FA step required but could not be parsed."""


class DigiTwoFactorError(DigiError):
    """2FA validation failed."""


class DigiAccountSelectionRequired(DigiError):
    """Account / address selection is needed."""


class DigiReauthRequired(DigiError):
    """Saved session expired — re-authentication is required."""
