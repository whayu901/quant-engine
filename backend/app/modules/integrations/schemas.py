"""Integrations — DTOs (ViewModel layer)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

Provider = Literal["google", "zoom"]


class IntegrationStatusOut(BaseModel):
    provider: Provider
    label: str
    configured: bool                 # client id + secret present in the environment
    connected: bool
    account: Optional[str] = None    # email (or name) of the connected account
    connected_at: Optional[datetime] = None


class ConnectOut(BaseModel):
    auth_url: str


class RecordingOut(BaseModel):
    id: str
    title: str
    start_time: Optional[datetime] = None
    duration_sec: Optional[int] = None
    has_recording: bool = False
    has_transcript: bool = False     # the platform's own transcript (Meet / Zoom)
    processing: bool = False         # a recording exists but is not ready yet
    size_bytes: Optional[int] = None


class ImportIn(BaseModel):
    provider: Provider
    recording_id: str = Field(min_length=1, max_length=512)
    source: Literal["recording", "transcript"] = "recording"
    title: Optional[str] = Field(default=None, max_length=255)
    language: Optional[str] = Field(default=None, max_length=16)
    method: str = "FGD"
