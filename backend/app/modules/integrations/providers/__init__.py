"""Provider registry. Services call `providers.build_provider(name)` (module attribute, so
tests can swap it for fakes)."""

from __future__ import annotations

from ....core.exceptions import ValidationException
from .base import RecordingProvider
from .google_meet import GoogleMeetProvider
from .zoom import ZoomProvider

PROVIDERS: dict[str, type[RecordingProvider]] = {
    GoogleMeetProvider.name: GoogleMeetProvider,
    ZoomProvider.name: ZoomProvider,
}


def build_provider(name: str) -> RecordingProvider:
    cls = PROVIDERS.get(name)
    if not cls:
        raise ValidationException(f"Unknown provider '{name}'")
    return cls()
