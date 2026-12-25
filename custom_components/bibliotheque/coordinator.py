"""Scan périodique d'une bibliothèque et détection des nouveautés."""

from __future__ import annotations

from datetime import timedelta
import logging
import os
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_KIND,
    CONF_PATHS,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_MEDIA,
    KIND_FILMS,
    KIND_SERIES,
    POSTER_URL,
    SIGNAL_UPDATED,
)
from .scanner import MediaItem, scan_library

_LOGGER = logging.getLogger(__name__)

type BibliothequeConfigEntry = ConfigEntry[BibliothequeCoordinator]


def store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}"


class BibliothequeCoordinator(DataUpdateCoordinator[list[MediaItem]]):
    """Tient la liste des titres d'une bibliothèque."""

    config_entry: BibliothequeConfigEntry

    def __init__(self, hass: HomeAssistant, entry: BibliothequeConfigEntry) -> None:
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(minutes=minutes),
        )
        self.paths: list[str] = list(entry.options[CONF_PATHS])
        self.kind: str = entry.data.get(CONF_KIND, KIND_FILMS)
        self.token: str = entry.data[CONF_TOKEN]
        self._store: Store[dict[str, Any]] = Store(hass, 1, store_key(entry.entry_id))
        # id -> {"n": épisodes (1 pour un film), "seen": date de détection, "root": dossier}
        self._known: dict[str, dict[str, Any]] | None = None
        self._roots: set[str] = set()
        self.last_scan: float | None = None

    def added(self, item: MediaItem) -> float:
        """Date à laquelle le titre est apparu dans la bibliothèque."""
        known = (self._known or {}).get(item.id)
        return known["seen"] if known else item.mtime

    def sorted_items(self) -> list[MediaItem]:
        """Titres, du plus récemment ajouté au plus ancien."""
        return sorted(self.data or [], key=self.added, reverse=True)

    def get_item(self, item_id: str) -> MediaItem | None:
        return next((i for i in self.data or [] if i.id == item_id), None)

    async def _async_update_data(self) -> list[MediaItem]:
        if self._known is None:
            stored = await self._store.async_load() or {}
            self._known = stored.get("known", {})
            self._roots = set(stored.get("roots", []))
        try:
            items = await self.hass.async_add_executor_job(
                scan_library, self.paths, self.kind
            )
        except FileNotFoundError as err:
            raise UpdateFailed(f"Dossier introuvable : {err}") from err

        self.last_scan = now = time.time()
        known = self._known
        events: list[dict[str, Any]] = []
        configured = {os.path.normpath(p) for p in self.paths}
        # Un dossier scanné pour la première fois est enregistré sans rien annoncer.
        fresh = configured - self._roots
        dirty = bool(fresh)
        self._roots = configured
        for item in items:
            count = item.episodes or 1
            previous = known.get(item.id)
            if previous is None:
                first_run = item.root in fresh
                seen = item.mtime if first_run else now
                known[item.id] = {"n": count, "seen": seen, "root": item.root}
                dirty = True
                if not first_run:
                    kind = "serie" if self.kind == KIND_SERIES else "film"
                    events.append(self._event(item, kind))
            elif count > previous["n"]:
                known[item.id] = {"n": count, "seen": now, "root": item.root}
                dirty = True
                events.append(self._event(item, "episode"))
            elif count != previous["n"]:
                previous["n"] = count
                dirty = True

        # Un dossier vide vient presque toujours d'un partage démonté : on garde
        # alors sa mémoire, sinon tout serait annoncé comme nouveau à son retour.
        current = {item.id for item in items}
        filled = {item.root for item in items}
        for key, value in list(known.items()):
            root = value.get("root")
            if key not in current and (root in filled or root not in configured):
                del known[key]
                dirty = True
        if dirty:
            await self._store.async_save({"known": known, "roots": sorted(configured)})

        for data in events:
            _LOGGER.debug("Nouveau média détecté : %s", data)
            self.hass.bus.async_fire(EVENT_NEW_MEDIA, data)
        return items

    def _event(self, item: MediaItem, kind: str) -> dict[str, Any]:
        return {
            "entry_id": self.config_entry.entry_id,
            "library": self.config_entry.title,
            "type": kind,
            "title": item.title,
            "year": item.year,
            "path": item.path,
            "episodes": item.episodes,
            "poster": self.poster_url(item),
        }

    def poster_url(self, item: MediaItem) -> str | None:
        if not item.poster:
            return None
        url = POSTER_URL.format(
            entry_id=self.config_entry.entry_id, token=self.token, item_id=item.id
        )
        return f"{url}?v={int(item.poster_mtime)}"

    def as_dict(self) -> dict[str, Any]:
        """Représentation envoyée à la carte du tableau de bord."""
        return {
            "entry_id": self.config_entry.entry_id,
            "name": self.config_entry.title,
            "kind": self.kind,
            "available": self.last_update_success,
            "items": [
                {
                    "id": item.id,
                    "title": item.title,
                    "year": item.year,
                    "added": self.added(item),
                    "episodes": item.episodes,
                    "poster": self.poster_url(item),
                }
                for item in self.sorted_items()
            ],
        }

    def notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)
