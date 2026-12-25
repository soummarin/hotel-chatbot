"""Tests for SQLite persistent session memory and hotel-scoped isolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.memory import SessionHotelMismatchError, SessionStore


def test_session_persists_across_store_restarts(tmp_path: Path) -> None:
    db_file = tmp_path / "sessions.db"
    store1 = SessionStore(db_file)
    sid = store1.ensure_session("renaissance-tlemcen", "sess-1234")
    store1.append_message("renaissance-tlemcen", sid, "user", "Quels services proposez-vous ?", "fr")
    store1.append_message("renaissance-tlemcen", sid, "assistant", "Un spa et une piscine.", "fr")

    # Reopen a fresh SessionStore instance against the same SQLite DB
    store2 = SessionStore(db_file)
    history = store2.get_history("renaissance-tlemcen", sid)
    assert len(history) == 2
    assert history[0].role == "user"
    assert history[1].content == "Un spa et une piscine."


def test_cross_hotel_session_access_is_blocked(session_store: SessionStore) -> None:
    sid = session_store.ensure_session("renaissance-tlemcen", "shared-attempt-1")
    session_store.append_message("renaissance-tlemcen", sid, "user", "Bonjour", "fr")

    with pytest.raises(SessionHotelMismatchError):
        session_store.ensure_session("azure-bay-demo", sid)

    with pytest.raises(SessionHotelMismatchError):
        session_store.get_history("azure-bay-demo", sid)

    with pytest.raises(SessionHotelMismatchError):
        session_store.clear_session("azure-bay-demo", sid)


def test_history_limit_returns_most_recent_in_chronological_order(
    session_store: SessionStore,
) -> None:
    sid = session_store.ensure_session("azure-bay-demo")
    for idx in range(6):
        session_store.append_message("azure-bay-demo", sid, "user", f"msg-{idx}", "en")

    recent = session_store.get_history("azure-bay-demo", sid, limit=3)
    assert [m.content for m in recent] == ["msg-3", "msg-4", "msg-5"]
