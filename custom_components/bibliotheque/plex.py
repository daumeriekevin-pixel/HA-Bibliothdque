"""Affiches depuis un serveur Plex local.

Réutilise la connexion de l'intégration Plex de Home Assistant : rien à saisir.
"""

from __future__ import annotations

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

from .scanner import MediaItem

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
    """Affiches de Plex, retrouvables par fichier, dossier ou titre."""

    by_file: dict[str, str] = field(default_factory=dict)
    by_dir: dict[str, str] = field(default_factory=dict)
    by_title: dict[tuple[str, int | None], str] = field(default_factory=dict)

    def find(self, item: MediaItem, series: bool) -> str | None:
        name = os.path.basename(item.path).lower()
        title = normalize(item.title)
        if series or item.episodes:
            if thumb := self.by_dir.get(name):
                return thumb
        if thumb := self.by_file.get(name):
            return thumb
        return self.by_title.get((title, item.year)) or self.by_title.get((title, None))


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


async def async_build_index(hass: HomeAssistant, server: PlexServer) -> PlexIndex:
    """Lit toutes les bibliothèques films et séries du serveur."""
    index = PlexIndex()
    sections = (await _get_json(hass, server, "/library/sections")).get("Directory") or []
    for section in sections:
        key, kind = section.get("key"), section.get("type")
        if kind == "movie":
            container = await _get_json(hass, server, f"/library/sections/{key}/all?type=1")
            for meta in container.get("Metadata") or []:
                if not (thumb := meta.get("thumb")):
                    continue
                for file in _files(meta):
                    index.by_file.setdefault(os.path.basename(file).lower(), thumb)
                title = normalize(meta.get("title") or "")
                index.by_title.setdefault((title, meta.get("year")), thumb)
                index.by_title.setdefault((title, None), thumb)
        elif kind == "show":
            container = await _get_json(hass, server, f"/library/sections/{key}/all?type=4")
            for meta in container.get("Metadata") or []:
                thumb = meta.get("grandparentThumb") or meta.get("parentThumb")
                if not thumb:
                    continue
                for file in _files(meta):
                    # Tous les dossiers parents : le dossier de la série en fait partie.
                    for part in file.replace("\\", "/").split("/")[1:-1]:
                        index.by_dir.setdefault(part.lower(), thumb)
                title = normalize(meta.get("grandparentTitle") or "")
                index.by_title.setdefault((title, None), thumb)
    return index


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
