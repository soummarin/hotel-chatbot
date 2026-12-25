"""Tests for HotelRegistry and configuration validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.hotels import HotelConfigurationError, HotelNotFoundError, HotelRegistry
from backend.models import HotelConfig


def test_registry_loads_two_independent_hotels(registry: HotelRegistry) -> None:
    hotels = registry.list_hotels()
    ids = {h.id for h in hotels}
    assert ids == {"renaissance-tlemcen", "azure-bay-demo"}

    renaissance = registry.get("renaissance-tlemcen")
    assert renaissance.is_demo is False
    assert renaissance.rooms.rates_published is False
    assert renaissance.contact.phone is None
    assert renaissance.contact.email is None

    azure = registry.get("azure-bay-demo")
    assert azure.is_demo is True
    assert azure.rooms.rates_published is True
    assert azure.branding.theme.primary != renaissance.branding.theme.primary


def test_registry_lookup_is_case_insensitive_and_rejects_unknown(
    registry: HotelRegistry,
) -> None:
    hotel = registry.get("  RENAISSANCE-TLEMCEN ")
    assert hotel.slug == "renaissance-tlemcen"

    with pytest.raises(HotelNotFoundError):
        registry.get("nonexistent-hotel")
    with pytest.raises(HotelNotFoundError):
        registry.get("")


def test_registry_rejects_invalid_theme_or_duplicate_slug(tmp_path: Path) -> None:
    bad_dir = tmp_path / "hotels" / "bad-hotel"
    bad_dir.mkdir(parents=True)
    raw = json.loads(
        (Path(__file__).resolve().parent.parent / "hotels" / "azure-bay-demo" / "hotel.json").read_text(
            encoding="utf-8"
        )
    )
    raw["id"] = "bad-hotel"
    raw["slug"] = "bad-hotel"
    raw["branding"]["theme"]["primary"] = "not-a-hex"
    (bad_dir / "hotel.json").write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(HotelConfigurationError):
        HotelRegistry(tmp_path / "hotels")


def test_registry_blocks_document_path_traversal(tmp_path: Path) -> None:
    hotels_dir = tmp_path / "hotels"
    hotel_dir = hotels_dir / "safe-hotel"
    (hotel_dir / "docs").mkdir(parents=True)
    raw = json.loads(
        (Path(__file__).resolve().parent.parent / "hotels" / "azure-bay-demo" / "hotel.json").read_text(
            encoding="utf-8"
        )
    )
    raw["id"] = "safe-hotel"
    raw["slug"] = "safe-hotel"
    raw["documents"] = ["../../etc/passwd"]
    HotelConfig.model_validate(raw)
    (hotel_dir / "hotel.json").write_text(json.dumps(raw), encoding="utf-8")

    reg = HotelRegistry(hotels_dir)
    with pytest.raises(HotelConfigurationError):
        reg.get_document_paths("safe-hotel")
