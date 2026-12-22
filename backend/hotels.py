"""Hotel registry and configuration loader."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from pydantic import ValidationError

from backend.models import HotelConfig, HotelSummary

logger = logging.getLogger(__name__)


class HotelNotFoundError(LookupError):
    """Raised when a requested hotel ID or slug does not exist."""


class HotelConfigurationError(RuntimeError):
    """Raised when hotel configuration files are missing or invalid."""


class HotelRegistry:
    """Loads, validates, and indexes independent hotel configurations."""

    def __init__(self, hotels_dir: Path) -> None:
        self.hotels_dir = Path(hotels_dir)
        self._by_id: dict[str, HotelConfig] = {}
        self._by_slug: dict[str, HotelConfig] = {}
        self._hotel_dirs: dict[str, Path] = {}
        self.reload()

    def reload(self) -> None:
        """Load and validate all hotels/<slug>/hotel.json definitions."""
        if not self.hotels_dir.exists():
            raise HotelConfigurationError(
                f"Hotels directory does not exist: {self.hotels_dir}"
            )

        by_id: dict[str, HotelConfig] = {}
        by_slug: dict[str, HotelConfig] = {}
        hotel_dirs: dict[str, Path] = {}

        for entry in sorted(self.hotels_dir.iterdir()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            config_file = entry / "hotel.json"
            if not config_file.exists():
                continue

            try:
                raw = json.loads(config_file.read_text(encoding="utf-8"))
                hotel = HotelConfig.model_validate(raw)
            except (OSError, json.JSONDecodeError, ValidationError) as exc:
                raise HotelConfigurationError(
                    f"Invalid hotel configuration at {config_file}: {exc}"
                ) from exc

            if hotel.id in by_id:
                raise HotelConfigurationError(f"Duplicate hotel id: {hotel.id}")
            if hotel.slug in by_slug:
                raise HotelConfigurationError(f"Duplicate hotel slug: {hotel.slug}")

            by_id[hotel.id] = hotel
            by_slug[hotel.slug] = hotel
            hotel_dirs[hotel.id] = entry.resolve()

        self._by_id = by_id
        self._by_slug = by_slug
        self._hotel_dirs = hotel_dirs
        logger.info("Loaded %d hotel configurations from %s", len(self._by_id), self.hotels_dir)

    def list_hotels(self) -> list[HotelConfig]:
        """Return all registered hotels (non-demo properties first, then by slug)."""
        return sorted(self._by_id.values(), key=lambda h: (h.is_demo, h.slug))

    def list_summaries(self) -> list[HotelSummary]:
        """Return compact public summaries for all registered hotels."""
        return [
            HotelSummary(
                id=h.id,
                slug=h.slug,
                name=h.name,
                subtitle=h.subtitle,
                is_demo=h.is_demo,
                city=h.location.city,
                country=h.location.country,
                logo_url=h.branding.logo_url,
                supported_languages=h.supported_languages,
                default_language=h.default_language,
                theme=h.branding.theme,
            )
            for h in self.list_hotels()
        ]

    def get(self, identifier: str) -> HotelConfig:
        """Resolve a hotel strictly by ID or slug; raise HotelNotFoundError otherwise."""
        key = (identifier or "").strip().lower()
        if not key:
            raise HotelNotFoundError("Hotel identifier is required")
        hotel = self._by_id.get(key) or self._by_slug.get(key)
        if hotel is None:
            raise HotelNotFoundError(f"Unknown hotel identifier: {identifier!r}")
        return hotel

    def get_docs_dir(self, hotel_id: str) -> Path:
        """Return the resolved documents directory for a validated hotel."""
        hotel = self.get(hotel_id)
        docs_dir = self._hotel_dirs[hotel.id] / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        return docs_dir

    def get_document_paths(self, hotel_id: str) -> list[Path]:
        """Return configured or discovered document paths strictly inside hotel's docs dir."""
        hotel = self.get(hotel_id)
        docs_dir = self.get_docs_dir(hotel.id)

        if hotel.documents:
            resolved: list[Path] = []
            for rel_name in hotel.documents:
                candidate = (docs_dir / rel_name).resolve()
                if not candidate.is_relative_to(docs_dir):
                    raise HotelConfigurationError(
                        f"Invalid document path outside docs directory: {rel_name}"
                    )
                if not candidate.exists():
                    logger.warning(
                        "Configured document missing for hotel %s: %s", hotel.id, candidate
                    )
                    continue
                resolved.append(candidate)
            return resolved

        return sorted(
            p for p in docs_dir.iterdir() if p.is_file() and p.suffix.lower() in {".pdf", ".md", ".txt"}
        )
