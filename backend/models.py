"""Pydantic data models for hotel configuration, API payloads, and RAG outputs."""

from __future__ import annotations

from typing import Literal
import re

from pydantic import BaseModel, Field, field_validator

SupportedLanguage = Literal["fr", "en", "ar"]
LanguageInput = Literal["fr", "en", "ar", "auto"]

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}[a-z0-9]$")
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class ThemeConfig(BaseModel):
    """Visual theme colors and styling tokens for a hotel UI."""

    mode: Literal["dark", "light"] = "dark"
    primary: str = "#D4AF37"
    primary_light: str = "#E8CA58"
    primary_dark: str = "#AA8529"
    background: str = "#050505"
    surface: str = "#0B0B0B"
    surface_elevated: str = "#161616"
    text: str = "#FFFFFF"
    muted: str = "#9CA3AF"
    user_bubble_text: str = "#050505"
    overlay_tint: str = "#050505"
    font_heading: str = "Playfair Display"
    font_body: str = "Inter"

    @field_validator(
        "primary",
        "primary_light",
        "primary_dark",
        "background",
        "surface",
        "surface_elevated",
        "text",
        "muted",
        "user_bubble_text",
        "overlay_tint",
    )
    @classmethod
    def _validate_hex(cls, value: str) -> str:
        if not _HEX_COLOR_RE.match(value):
            raise ValueError(f"Expected 6-digit hex color, got {value!r}")
        return value.upper()


class BrandingConfig(BaseModel):
    """Branding assets and theme configuration for a hotel."""

    logo_url: str
    background_url: str
    theme: ThemeConfig = Field(default_factory=ThemeConfig)


class LocationConfig(BaseModel):
    """Physical location and nearby landmarks of the hotel."""

    city: str
    country: str
    region: str | None = None
    address: str
    landmarks: list[str] = Field(default_factory=list)


class ContactConfig(BaseModel):
    """Verified hotel contact metadata (null when not published)."""

    phone: str | None = None
    email: str | None = None
    website: str | None = None
    reception_hours: str | None = None


class CheckInOutConfig(BaseModel):
    """Check-in and check-out schedule and verified notes."""

    check_in: str
    check_out: str
    notes: dict[SupportedLanguage, str] = Field(default_factory=dict)


class RestaurantInfo(BaseModel):
    """Restaurant or bar details."""

    name: str
    cuisine_or_type: dict[SupportedLanguage, str] = Field(default_factory=dict)
    hours: str | None = None
    notes: dict[SupportedLanguage, str] = Field(default_factory=dict)


class RoomCategoryInfo(BaseModel):
    """Room category and pricing when explicitly verified/available."""

    name: str
    description: dict[SupportedLanguage, str] = Field(default_factory=dict)
    nightly_rate: str | None = None
    is_demo_rate: bool = False


class RoomsInfo(BaseModel):
    """Hotel room overview and availability/pricing status."""

    summary: dict[SupportedLanguage, str] = Field(default_factory=dict)
    amenities: dict[SupportedLanguage, list[str]] = Field(default_factory=dict)
    rates_published: bool = False
    categories: list[RoomCategoryInfo] = Field(default_factory=list)


class SuggestedQuestion(BaseModel):
    """Quick-start suggested prompt displayed in the chat welcome screen."""

    icon: Literal["hotel", "clock", "waves", "map", "utensils", "car", "sparkles", "info"] = "hotel"
    title: str
    query: str


class FallbackContactConfig(BaseModel):
    """Fallback guidance and contact details when knowledge is unavailable."""

    message: dict[SupportedLanguage, str]
    phone: str | None = None
    email: str | None = None
    website: str | None = None


class HotelConfig(BaseModel):
    """Complete hotel definition loaded from hotels/<slug>/hotel.json."""

    id: str
    slug: str
    name: str
    subtitle: str
    is_demo: bool = False
    description: dict[SupportedLanguage, str]
    location: LocationConfig
    contact: ContactConfig = Field(default_factory=ContactConfig)
    branding: BrandingConfig
    supported_languages: list[SupportedLanguage] = Field(default_factory=lambda: ["fr", "en", "ar"])
    default_language: SupportedLanguage = "fr"
    welcome_greeting: dict[SupportedLanguage, str]
    welcome_message: dict[SupportedLanguage, str]
    suggested_questions: dict[SupportedLanguage, list[SuggestedQuestion]] = Field(default_factory=dict)
    check_in_out: CheckInOutConfig
    amenities: dict[SupportedLanguage, list[str]] = Field(default_factory=dict)
    services: dict[SupportedLanguage, list[str]] = Field(default_factory=dict)
    restaurants: list[RestaurantInfo] = Field(default_factory=list)
    rooms: RoomsInfo = Field(default_factory=RoomsInfo)
    policies: dict[SupportedLanguage, list[str]] = Field(default_factory=dict)
    documents: list[str] = Field(default_factory=list)
    fallback_contact: FallbackContactConfig

    @field_validator("id", "slug")
    @classmethod
    def _validate_identifier(cls, value: str) -> str:
        if not _SLUG_RE.match(value):
            raise ValueError(
                f"Hotel identifier {value!r} must be 3-64 lowercase alphanumeric/dash/underscore chars"
            )
        return value

    @field_validator("supported_languages")
    @classmethod
    def _validate_supported_languages(cls, value: list[SupportedLanguage]) -> list[SupportedLanguage]:
        if not value:
            raise ValueError("Hotel must support at least one language")
        return list(dict.fromkeys(value))


class HotelSummary(BaseModel):
    """Compact hotel descriptor returned by GET /api/hotels."""

    id: str
    slug: str
    name: str
    subtitle: str
    is_demo: bool
    city: str
    country: str
    logo_url: str
    supported_languages: list[SupportedLanguage]
    default_language: SupportedLanguage
    theme: ThemeConfig


class ChatRequest(BaseModel):
    """Incoming chat message payload scoped strictly to one hotel."""

    hotel_id: str = Field(..., min_length=2, max_length=64)
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, min_length=4, max_length=128)
    language: LanguageInput = Field(default="auto")

    @field_validator("hotel_id")
    @classmethod
    def _strip_hotel_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("hotel_id must not be blank")
        return cleaned

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank")
        return cleaned

    @field_validator("session_id")
    @classmethod
    def _validate_session_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not re.match(r"^[a-zA-Z0-9_-]{4,128}$", cleaned):
            raise ValueError("session_id contains invalid characters")
        return cleaned


class SourceChunk(BaseModel):
    """Metadata for a retrieved document chunk used in grounding."""

    id: str
    source: str
    page: int | None = None
    score: float


class ChatResponse(BaseModel):
    """Concierge response payload including session and grounding metadata."""

    hotel_id: str
    hotel_name: str
    session_id: str
    language: SupportedLanguage
    response: str
    sources: list[SourceChunk] = Field(default_factory=list)
    used_fallback: bool = False
    processing_time: float


class SessionMessage(BaseModel):
    """Single persisted message inside a hotel-scoped session."""

    role: Literal["user", "assistant"]
    content: str
    language: SupportedLanguage | None = None
    sources: list[SourceChunk] = Field(default_factory=list)
    created_at: str


class SessionHistoryResponse(BaseModel):
    """Conversation history returned for a session."""

    hotel_id: str
    session_id: str
    messages: list[SessionMessage]


class DocumentUpsertRequest(BaseModel):
    """Payload to add or update a text/markdown knowledge document for a hotel."""

    filename: str = Field(..., min_length=3, max_length=120)
    content: str = Field(..., min_length=1, max_length=200000)

    @field_validator("filename")
    @classmethod
    def _validate_filename(cls, value: str) -> str:
        cleaned = value.strip()
        if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise ValueError("filename must not contain path separators or traversal")
        if not re.match(r"^[a-zA-Z0-9._-]+\.(md|txt)$", cleaned):
            raise ValueError("filename must end with .md or .txt and use safe characters")
        return cleaned


class DocumentInfo(BaseModel):
    """Indexed document summary for a hotel."""

    source: str
    chunk_count: int


class DocumentsListResponse(BaseModel):
    """List of knowledge documents indexed for a hotel."""

    hotel_id: str
    collection_name: str
    embedding_model: str
    documents: list[DocumentInfo]


class HealthResponse(BaseModel):
    """Service readiness and dependency health report."""

    status: Literal["ok", "degraded"]
    hotels_loaded: int
    embedding_model: str
    llm_provider: str
    ollama_reachable: bool
    ollama_model: str
    ollama_model_available: bool
    vector_store_ready: bool
