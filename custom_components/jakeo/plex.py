"""Affiches depuis un serveur Plex local.

Réutilise la connexion de l'intégration Plex de Home Assistant : rien à saisir.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import json
import logging
import os
import re
from typing import Any
import unicodedata

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN
from .scanner import MediaItem, display

_LOGGER = logging.getLogger(__name__)
_TIMEOUT = aiohttp.ClientTimeout(total=60)
POSTER_WIDTH = 400
POSTER_HEIGHT = 600


@dataclass(slots=True)
class PlexServer:
    url: str
    token: str
    verify_ssl: bool = True


@dataclass(slots=True)
class PlexIndex:
    """Fiches de Plex, retrouvables par fichier, dossier ou titre."""

    metas: dict[str, dict[str, Any]] = field(default_factory=dict)
    by_file: dict[str, str] = field(default_factory=dict)
    by_dir: dict[str, str] = field(default_factory=dict)
    by_title: dict[tuple[str, int | None], str] = field(default_factory=dict)
    # série -> épisodes dans l'ordre (non enregistrés : relus à chaque lecture de Plex)
    episodes: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    machine: str | None = None  # identifiant du serveur, pour les liens vers l'appli Plex

    def find(self, item: MediaItem, series: bool) -> dict[str, Any] | None:
        name = os.path.basename(item.path).lower()
        title = normalize(item.title)
        key = None
        if series or item.episodes:
            key = self.by_dir.get(name)
        key = (
            key
            or self.by_file.get(name)
            or self.by_title.get((title, item.year))
            or self.by_title.get((title, None))
        )
        return self.metas.get(key) if key else None


def normalize(title: str) -> str:
    """« Astérix & Obélix : Mission » -> « asterixobelixmission »."""
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def plex_server(hass: HomeAssistant) -> PlexServer | None:
    """Serveur de la première intégration Plex configurée dans Home Assistant."""
    for entry in hass.config_entries.async_entries("plex"):
        config = entry.data.get("server_config") or {}
        if config.get("url") and config.get("token"):
            return PlexServer(
                config["url"].rstrip("/"), config["token"], config.get("verify_ssl", True)
            )
    return None


async def _get_json(hass: HomeAssistant, server: PlexServer, path: str) -> dict[str, Any]:
    session = async_get_clientsession(hass, verify_ssl=server.verify_ssl)
    async with session.get(
        f"{server.url}{path}",
        headers={"Accept": "application/json", "X-Plex-Token": server.token},
        timeout=_TIMEOUT,
    ) as response:
        response.raise_for_status()
        body = await response.read()
    # Plex renvoie les noms de fichiers tels quels, même s'ils ne sont pas en
    # UTF-8 : on les lit comme Linux les lit, pour pouvoir les comparer.
    data = json.loads(body.decode("utf-8", "surrogateescape"))
    return data.get("MediaContainer") or {}


def _files(meta: dict[str, Any]) -> list[str]:
    return [
        part["file"]
        for media in meta.get("Media") or []
        for part in media.get("Part") or []
        if part.get("file")
    ]


def _text(value: Any) -> str | None:
    return display(value) if isinstance(value, str) and value else None


def _date(value: Any) -> str | None:
    """Date de sortie « AAAA-MM-JJ », si Plex la fournit sous cette forme."""
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value[:10]):
        return value[:10]
    return None


def _progress(raw: dict[str, Any]) -> dict[str, Any]:
    """Lecture commencée : part déjà vue, minutes restantes, date du visionnage."""
    offset, duration = raw.get("viewOffset"), raw.get("duration")
    if not isinstance(offset, (int, float)) or not isinstance(duration, (int, float)):
        return {}
    if offset <= 0 or duration <= 0 or offset >= duration:
        return {}
    return {
        "progress": round(offset / duration, 2),
        "left": max(1, round((duration - offset) / 60000)),
        "offset": int(offset // 1000),  # position de reprise, en secondes
        "viewed": raw.get("lastViewedAt") or 0,
    }


def _episode(raw: dict[str, Any]) -> dict[str, Any]:
    duration = raw.get("duration")
    season, number = raw.get("parentIndex"), raw.get("index")
    episode = {
        "key": str(raw.get("ratingKey")),
        "s": season if isinstance(season, int) else 0,
        "e": number if isinstance(number, int) else 0,
        "title": _text(raw.get("title")),
        "minutes": round(duration / 60000) if isinstance(duration, (int, float)) else None,
        "watched": bool(raw.get("viewCount")),
        **_progress(raw),
    }
    episode["label"] = f"S{episode['s']:02d}E{episode['e']:02d}"
    return episode


def _follow_up(meta: dict[str, Any], episodes: list[dict[str, Any]]) -> None:
    """Épisode à reprendre et épisode suivant d'une série."""
    episodes.sort(key=lambda ep: (ep["s"], ep["e"]))
    started = [ep for ep in episodes if "progress" in ep]
    if started:
        ep = max(started, key=lambda ep: ep["viewed"])
        meta["resume"] = {k: ep[k] for k in ("key", "label", "progress", "left", "offset", "viewed")}
    last = max(
        (i for i, ep in enumerate(episodes) if ep["watched"] or "progress" in ep), default=None
    )
    if last is not None:
        for ep in episodes[last + 1 :]:
            if not ep["watched"]:
                meta["next"] = {"key": ep["key"], "label": ep["label"]}
                break


def _meta(raw: dict[str, Any], kind: str) -> dict[str, Any]:
    """Ce que l'on garde d'une fiche Plex (stocké, donc compact et sûr)."""
    if kind == "show":
        total, seen = raw.get("leafCount"), raw.get("viewedLeafCount")
        watched = bool(total) and seen is not None and seen >= total
    else:
        watched = bool(raw.get("viewCount"))
    rating = raw.get("audienceRating") or raw.get("rating")
    duration = raw.get("duration")
    meta = {
        "key": str(raw.get("ratingKey")),
        "type": kind,
        "thumb": raw.get("thumb"),
        "title": _text(raw.get("title")),
        "year": raw.get("year"),
        "released": _date(raw.get("originallyAvailableAt")),
        "summary": _text(raw.get("summary")),
        "minutes": round(duration / 60000) if isinstance(duration, (int, float)) else None,
        "rating": round(float(rating), 1) if isinstance(rating, (int, float)) else None,
        "certificate": _text(raw.get("contentRating")),
        "genres": [
            display(g["tag"]) for g in raw.get("Genre") or [] if isinstance(g.get("tag"), str)
        ][:4],
        "watched": watched,
    }
    if kind == "show":
        if isinstance(total, int) and isinstance(seen, int) and 0 < seen < total:
            meta["unseen"] = total - seen  # série commencée : épisodes restants
    else:
        meta.update(_progress(raw))
    return {k: v for k, v in meta.items() if v not in (None, [], "")}


async def async_build_index(hass: HomeAssistant, server: PlexServer) -> PlexIndex:
    """Lit toutes les bibliothèques films et séries du serveur."""
    index = PlexIndex()
    try:
        machine = (await _get_json(hass, server, "/identity")).get("machineIdentifier")
        index.machine = machine if isinstance(machine, str) else None
    except Exception as err:  # noqa: BLE001 - seul le lancement sur la télé en dépend
        _LOGGER.debug("Identifiant du serveur Plex indisponible : %s", err)
    sections = (await _get_json(hass, server, "/library/sections")).get("Directory") or []
    for section in sections:
        key, kind = section.get("key"), section.get("type")
        if kind == "movie":
            container = await _get_json(hass, server, f"/library/sections/{key}/all?type=1")
            for raw in container.get("Metadata") or []:
                if raw.get("ratingKey") is None:
                    continue
                meta = _meta(raw, "movie")
                index.metas[meta["key"]] = meta
                for file in _files(raw):
                    index.by_file.setdefault(os.path.basename(file).lower(), meta["key"])
                title = normalize(raw.get("title") or "")
                index.by_title.setdefault((title, raw.get("year")), meta["key"])
                index.by_title.setdefault((title, None), meta["key"])
        elif kind == "show":
            container = await _get_json(hass, server, f"/library/sections/{key}/all?type=2")
            for raw in container.get("Metadata") or []:
                if raw.get("ratingKey") is None:
                    continue
                meta = _meta(raw, "show")
                index.metas[meta["key"]] = meta
                index.by_title.setdefault((normalize(raw.get("title") or ""), None), meta["key"])
            container = await _get_json(hass, server, f"/library/sections/{key}/all?type=4")
            for raw in container.get("Metadata") or []:
                show = str(raw.get("grandparentRatingKey"))
                if show not in index.metas:
                    continue
                if raw.get("ratingKey") is not None:
                    index.episodes.setdefault(show, []).append(_episode(raw))
                for file in _files(raw):
                    # Tous les dossiers parents : le dossier de la série en fait partie.
                    for part in file.replace("\\", "/").split("/")[1:-1]:
                        index.by_dir.setdefault(part.lower(), show)
            for show, episodes in index.episodes.items():
                _follow_up(index.metas[show], episodes)
    return index


async def async_get_index(
    hass: HomeAssistant, server: PlexServer, now: float, max_age: float
) -> PlexIndex:
    """Index partagé : les bibliothèques ne relisent pas Plex chacune de leur côté."""
    cache = hass.data.setdefault(f"{DOMAIN}_plex", {"lock": asyncio.Lock(), "at": 0.0})
    async with cache["lock"]:
        if "index" not in cache or now - cache["at"] > max_age:
            cache["index"] = await async_build_index(hass, server)
            cache["at"] = now
        return cache["index"]


async def async_view_offset(hass: HomeAssistant, server: PlexServer, key: str) -> int:
    """Position de reprise d'un titre, en secondes, telle que Plex la connaît à l'instant."""
    container = await _get_json(hass, server, f"/library/metadata/{key}")
    offset = ((container.get("Metadata") or [{}])[0]).get("viewOffset")
    return int(offset // 1000) if isinstance(offset, (int, float)) else 0


async def async_refresh_libraries(hass: HomeAssistant, server: PlexServer) -> None:
    """Demande à Plex d'analyser les dossiers de toutes ses bibliothèques."""
    session = async_get_clientsession(hass, verify_ssl=server.verify_ssl)
    async with session.get(
        f"{server.url}/library/sections/all/refresh",
        headers={"X-Plex-Token": server.token},
        timeout=_TIMEOUT,
    ) as response:
        response.raise_for_status()


async def async_download_poster(
    hass: HomeAssistant, server: PlexServer, thumb: str, target: str
) -> bool:
    """Télécharge une affiche réduite et l'enregistre dans le cache."""
    session = async_get_clientsession(hass, verify_ssl=server.verify_ssl)
    try:
        async with session.get(
            f"{server.url}/photo/:/transcode",
            params={
                "url": thumb,
                "width": str(POSTER_WIDTH),
                "height": str(POSTER_HEIGHT),
                "minSize": "1",
                "upscale": "1",
            },
            headers={"X-Plex-Token": server.token},
            timeout=_TIMEOUT,
        ) as response:
            response.raise_for_status()
            body = await response.read()
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.debug("Affiche Plex indisponible (%s) : %s", thumb, err)
        return False
    if not body:
        return False

    def _write() -> None:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp = f"{target}.{os.getpid()}.tmp"
        with open(tmp, "wb") as handle:
            handle.write(body)
        os.replace(tmp, target)

    await hass.async_add_executor_job(_write)
    return True
