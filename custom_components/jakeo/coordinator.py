"""Scan périodique d'une bibliothèque et détection des nouveautés."""

from __future__ import annotations

from datetime import timedelta
import hashlib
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
    CONF_EXCLUDE,
    CONF_PATHS,
    CONF_PLEX,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_NEW_MEDIA,
    KIND_FILMS,
    KIND_SERIES,
    PLEX_REFRESH,
    PLEX_RETRY,
    PLEX_SHARE,
    POSTER_CACHE_DIR,
    POSTER_URL,
    SIGNAL_UPDATED,
)
from .plex import async_get_index, plex_server
from .scanner import MediaItem, display, scan_library
from .summary import async_queue_summary
from .reprise import CONF_REPRISE, async_take

_LOGGER = logging.getLogger(__name__)

type JakeoConfigEntry = ConfigEntry[JakeoCoordinator]


def store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}"


class JakeoCoordinator(DataUpdateCoordinator[list[MediaItem]]):
    """Tient la liste des titres d'une bibliothèque."""

    config_entry: JakeoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: JakeoConfigEntry) -> None:
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(minutes=minutes),
        )
        self.paths: list[str] = list(entry.options[CONF_PATHS])
        self.exclude: list[str] = list(entry.options.get(CONF_EXCLUDE, []))
        self.kind: str = entry.data.get(CONF_KIND, KIND_FILMS)
        self.token: str = entry.data[CONF_TOKEN]
        self._store: Store[dict[str, Any]] = Store(hass, 1, store_key(entry.entry_id))
        # id -> {"n": épisodes (1 pour un film), "seen": date de détection, "root": dossier}
        self._known: dict[str, dict[str, Any]] | None = None
        self._roots: set[str] = set()
        self.use_plex: bool = entry.options.get(CONF_PLEX, True)
        # id -> fiche Plex ; conservée pour rester affichée si Plex est arrêté
        self._plex: dict[str, dict[str, Any]] = {}
        self._plex_next: float = 0  # prochaine lecture de Plex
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
            stored = await self._store.async_load()
            if stored is None and (old_id := self.config_entry.data.get(CONF_REPRISE)):
                stored = await async_take(self.hass, old_id, self.config_entry.entry_id)
            stored = stored or {}
            self._known = stored.get("known", {})
            self._roots = set(stored.get("roots", []))
            self._plex = {
                # Avant la 0.3.0 seule l'adresse de l'affiche était enregistrée.
                key: {"thumb": value} if isinstance(value, str) else value
                for key, value in stored.get("plex", {}).items()
            }
        try:
            items = await self.hass.async_add_executor_job(
                scan_library, self.paths, self.kind, self.exclude
            )
        except FileNotFoundError as err:
            raise UpdateFailed(f"Dossier introuvable : {err}") from err

        self.last_scan = now = time.time()
        known = self._known
        events: list[tuple[MediaItem, str, int]] = []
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
                    events.append((item, kind, count))
            elif count > previous["n"]:
                # (l'écart est lu avant la mise à jour, pour l'annonce)
                events.append((item, "episode", count - previous["n"]))
                known[item.id] = {"n": count, "seen": now, "root": item.root}
                dirty = True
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
        if events:
            # On interroge Plex tout de suite (l'affiche part dans l'annonce s'il
            # connaît déjà le fichier), puis de nouveau un peu plus tard.
            self._plex_next = 0
        if await self._async_update_plex(items, now, fresh=bool(events)) or dirty:
            await self._store.async_save(
                {"known": known, "roots": sorted(configured), "plex": self._plex}
            )

        for item, kind, count in events:
            data = self._event(item, kind)
            if kind == "episode":
                data["new_episodes"] = count
            _LOGGER.debug("Nouveau média détecté : %s", data)
            self.hass.bus.async_fire(EVENT_NEW_MEDIA, data)
            async_queue_summary(self.hass, data)
        return items

    async def _async_update_plex(
        self, items: list[MediaItem], now: float, fresh: bool = False
    ) -> bool:
        """Associe chaque titre à sa fiche Plex (affiche, résumé, statut « vu »)."""
        if not self.use_plex or (server := plex_server(self.hass)) is None:
            return False
        if not items or now < self._plex_next:
            return False
        self._plex_next = now + PLEX_RETRY
        try:
            index = await async_get_index(
                self.hass, server, now, 0 if fresh else PLEX_SHARE
            )
        except Exception as err:  # noqa: BLE001 - Plex ne doit jamais bloquer le scan
            _LOGGER.warning("Lecture de Plex impossible : %s", err)
            return False
        series = self.kind == KIND_SERIES
        found = {item.id: meta for item in items if (meta := index.find(item, series))}
        if not fresh or len(found) == len(items):
            self._plex_next = now + PLEX_REFRESH
        _LOGGER.debug("Plex : %d fiche(s) pour %d titre(s)", len(found), len(items))
        if found == self._plex:
            return False
        self._plex = found
        return True

    async def async_reread_plex(self) -> None:
        """Nouveau scan des dossiers, avec relecture immédiate de Plex."""
        self._plex_next = 0
        self.hass.data.get(f"{DOMAIN}_plex", {})["at"] = 0.0
        await self.async_refresh()

    def plex_meta(self, item: MediaItem) -> dict[str, Any] | None:
        return self._plex.get(item.id) if self.use_plex else None

    def plex_thumb(self, item: MediaItem) -> str | None:
        meta = None if item.poster else self.plex_meta(item)
        return meta.get("thumb") if meta else None

    def plex_cache_file(self, item: MediaItem, thumb: str) -> str:
        digest = hashlib.sha1(thumb.encode()).hexdigest()[:10]
        return self.hass.config.path(
            POSTER_CACHE_DIR, self.config_entry.entry_id, f"{item.id}-{digest}.jpg"
        )

    def _event(self, item: MediaItem, kind: str) -> dict[str, Any]:
        return {
            "entry_id": self.config_entry.entry_id,
            "library": self.config_entry.title,
            "type": kind,
            "title": item.title,
            "year": item.year,
            "path": display(item.path),
            "episodes": item.episodes,
            "poster": self.poster_url(item),
        }

    def poster_url(self, item: MediaItem) -> str | None:
        if item.poster:
            version = str(int(item.poster_mtime))
        elif thumb := self.plex_thumb(item):
            version = hashlib.sha1(thumb.encode()).hexdigest()[:10]
        else:
            return None
        url = POSTER_URL.format(
            entry_id=self.config_entry.entry_id, token=self.token, item_id=item.id
        )
        return f"{url}?v={version}"

    def as_dict(self) -> dict[str, Any]:
        """Représentation envoyée à la carte du tableau de bord."""
        return {
            "entry_id": self.config_entry.entry_id,
            "name": self.config_entry.title,
            "kind": self.kind,
            "available": self.last_update_success,
            "ready": self.last_scan is not None or not self.last_update_success,
            "plex": sum(1 for item in self.data or [] if self.plex_meta(item)),
            "items": self._card_items(),
        }

    def _card_items(self) -> list[dict[str, Any]]:
        """Titres pour la carte, du plus récent au plus ancien.

        Une série rangée en plusieurs dossiers (un par saison ou par épisode)
        n'apparaît qu'une fois : ses dossiers partagent la même fiche Plex.
        """
        result: list[dict[str, Any]] = []
        shows: dict[str, dict[str, Any]] = {}
        for item in self.sorted_items():
            meta = self.plex_meta(item)
            key = meta.get("key") if meta and self.kind == KIND_SERIES else None
            if key and key in shows:
                shows[key]["episodes"] = (shows[key]["episodes"] or 0) + (item.episodes or 0)
                continue
            entry = {
                "id": item.id,
                "title": item.title,
                "year": item.year,
                "released": self._released(item),
                "added": self.added(item),
                "episodes": item.episodes,
                "poster": self.poster_url(item),
                **self._flags(item),
            }
            if key:
                shows[key] = entry
                # Le nom de dossier d'un épisode isolé n'est pas un titre de série.
                entry["title"] = meta.get("title") or item.title
            result.append(entry)
        return result

    def _released(self, item: MediaItem) -> str | None:
        """Date de sortie (Plex), sinon l'année lue dans le nom du fichier."""
        meta = self.plex_meta(item) or {}
        year = item.year or meta.get("year")
        return meta.get("released") or (str(year) if year else None)

    def _flags(self, item: MediaItem) -> dict[str, Any]:
        meta = self.plex_meta(item)
        if not meta:
            return {}
        flags = {"watched": bool(meta.get("watched"))}
        for key in ("progress", "left", "viewed", "unseen", "resume"):
            if key in meta:
                flags[key] = meta[key]
        return flags

    def details(self, item: MediaItem) -> dict[str, Any]:
        """Fiche d'un titre, pour la carte."""
        meta = self.plex_meta(item) or {}
        index = self.hass.data.get(f"{DOMAIN}_plex", {}).get("index")
        episodes = index.episodes.get(meta.get("key"), []) if index and meta else []
        return {
            "progress": meta.get("progress"),
            "left": meta.get("left"),
            "offset": meta.get("offset"),
            "resume": meta.get("resume"),
            "next": meta.get("next"),
            "episode_list": episodes,
            "id": item.id,
            "library": self.config_entry.title,
            "title": item.title,
            "year": item.year or meta.get("year"),
            "released": meta.get("released"),
            "file": display(os.path.basename(item.path)),
            "added": self.added(item),
            "episodes": item.episodes,
            "poster": self.poster_url(item),
            "plex_title": meta.get("title"),
            "plex_key": meta.get("key"),
            "media_type": meta.get("type"),
            "summary": meta.get("summary"),
            "minutes": meta.get("minutes"),
            "rating": meta.get("rating"),
            "certificate": meta.get("certificate"),
            "genres": meta.get("genres", []),
            "watched": meta.get("watched") if meta else None,
        }

    def notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATED)
