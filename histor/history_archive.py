"""Indexed reads of the frozen predecessor, without opening it as a running service."""

from __future__ import annotations

import json

from histor.config import Settings
from histor.db import PostgresBackend, is_postgres_url
from histor.store import Store


def open_archive(settings: Settings, current: Store) -> Store:
    """Only operator configuration can select the database. Never migrate, sign or schedule here."""
    if not is_postgres_url(settings.archive_database_url):
        raise ValueError("HISTOR_ARCHIVE_DATABASE_URL must be a PostgreSQL URL")
    origin = json.loads(current.get_meta("lineage_predecessor") or "{}").get("origin")
    if not origin or not settings.predecessor_base or not current.has_predecessor_servers():
        raise ValueError("Archive requires predecessor lineage, public base and imported server snapshot")
    backend = PostgresBackend(settings.archive_database_url, max_size=3, read_only=True)
    try:
        archived = Store(backend)
        successor = json.loads(archived.get_meta("lineage_successor") or "{}")
        if successor.get("origin") != settings.checkpoint_origin or origin == settings.checkpoint_origin:
            raise ValueError("Archive does not name this log as its successor")
        with backend.read() as tx:
            if tx.one("SHOW transaction_read_only")["transaction_read_only"] != "on":
                raise ValueError("Archive connection is writable")
            # v1 predates signed-in reads. A later predecessor may have the access column.
            archived.legacy_observations = not tx.one(
                "SELECT 1 FROM information_schema.columns WHERE table_schema=current_schema() "
                "AND table_name='observations' AND column_name='access'")
        return archived
    except Exception:
        backend.close()
        raise
