"""YouTube : les dernières vidéos des chaînes suivies, dans l'ordre de publication.

Les comptes et leurs chaînes viennent de l'intégration « YouTube » de Home
Assistant. Les vidéos sont lues dans le flux public de chaque chaîne : ni clé
ni quota, et quinze vidéos par chaîne au lieu d'une seule.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any
from xml.etree import ElementTree

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

YOUTUBE = "youtube"
FEED_URL = "https://www.youtube.com/feeds/videos.xml"
FEED_TTL = 900  # un flux n'est relu qu'au bout d'un quart d'heure
FEED_MIN = 60  # même sur demande, pas plus d'une lecture par minute
FEED_TIMEOUT = 15
FEED_PARALLEL = 6
CHANNEL_ID = re.compile(r"UC[0-9A-Za-z_-]{22}")
VIDEO_ID = re.compile(r"[0-9A-Za-z_-]{11}")
_NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


def _channels(hass: HomeAssistant, entry: ConfigEntry) -> list[dict[str, Any]]:
    """Chaînes suivies par un compte : une sous-entrée par chaîne."""
    found: dict[str, str] = {}
    for subentry in getattr(entry, "subentries", {}).values():
        if CHANNEL_ID.fullmatch(subentry.unique_id or ""):
            found[subentry.unique_id] = subentry.title
    # Anciennes versions de l'intégration : la liste est dans les options.
    for channel_id in entry.options.get("channels", []):
        if isinstance(channel_id, str) and CHANNEL_ID.fullmatch(channel_id):
            found.setdefault(channel_id, "")
    registry = er.async_get(hass)
    channels = []
    for channel_id, title in found.items():
        picture = None
        entity_id = registry.async_get_entity_id(
            "sensor", YOUTUBE, f"{entry.entry_id}_{channel_id}_subscribers"
        )
        if entity_id and (state := hass.states.get(entity_id)):
            picture = state.attributes.get("entity_picture")
        channels.append({"id": channel_id, "title": title, "picture": picture})
    return channels


def accounts(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Un compte par entrée de l'intégration « YouTube », sauf celles désactivées.

    Un compte que l'intégration n'a pas réussi à démarrer reste affiché : la liste
    de ses chaînes est enregistrée, seules leurs images manquent.
    """
    return [
        {"id": entry.entry_id, "title": entry.title, "channels": _channels(hass, entry)}
        for entry in hass.config_entries.async_entries(YOUTUBE)
        if entry.disabled_by is None
    ]


def parse_feed(text: str, channel_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Nom de la chaîne et vidéos d'un flux, les vidéos courtes écartées."""
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ValueError("flux inattendu")
    root = ElementTree.fromstring(text)
    name = root.findtext("a:author/a:name", "", _NS)
    videos = []
    for entry in root.findall("a:entry", _NS):
        video_id = entry.findtext("yt:videoId", "", _NS)
        published = entry.findtext("a:published", "", _NS)
        link = entry.find("a:link", _NS)
        if not VIDEO_ID.fullmatch(video_id) or not published:
            continue
        if link is not None and "/shorts/" in link.get("href", ""):
            continue
        stats = entry.find("media:group/media:community/media:statistics", _NS)
        views = stats.get("views", "") if stats is not None else ""
        videos.append(
            {
                "id": video_id,
                "title": entry.findtext("a:title", "", _NS),
                "channel": channel_id,
                "published": published,
                "views": int(views) if views.isdigit() else None,
            }
        )
    return name, videos


async def _fetch(hass: HomeAssistant, channel_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Flux « vidéos » de la chaîne, sans les vidéos courtes ; à défaut, le flux complet."""
    session = async_get_clientsession(hass)
    queries = ({"playlist_id": f"UULF{channel_id[2:]}"}, {"channel_id": channel_id})
    error: Exception | None = None
    for query in queries:
        try:
            async with asyncio.timeout(FEED_TIMEOUT):
                response = await session.get(FEED_URL, params=query)
                if response.status != 200:
                    raise ValueError(f"réponse {response.status}")
                return parse_feed(await response.text(), channel_id)
        except Exception as err:  # noqa: BLE001 - on essaie l'autre flux
            error = err
    raise error or ValueError("flux illisible")


async def async_feed(hass: HomeAssistant, refresh: bool = False) -> dict[str, Any]:
    """Comptes, chaînes et vidéos, de la plus récente à la plus ancienne."""
    cache: dict[str, dict[str, Any]] = hass.data.setdefault(f"{DOMAIN}_youtube", {})
    found = accounts(hass)
    wanted = {channel["id"] for account in found for channel in account["channels"]}
    now = time.monotonic()
    limit = asyncio.Semaphore(FEED_PARALLEL)

    async def _update(channel_id: str) -> None:
        async with limit:
            try:
                name, videos = await _fetch(hass, channel_id)
            except Exception as err:  # noqa: BLE001 - on garde la lecture précédente
                _LOGGER.debug("Flux YouTube illisible pour %s : %s", channel_id, err)
                previous = cache.get(channel_id, {})
                cache[channel_id] = {**previous, "at": now, "failed": True}
                return
            cache[channel_id] = {"at": now, "name": name, "videos": videos}

    stale = [
        channel_id
        for channel_id in wanted
        if channel_id not in cache
        or now - cache[channel_id]["at"] > (FEED_MIN if refresh else FEED_TTL)
    ]
    if stale:
        await asyncio.gather(*(_update(channel_id) for channel_id in stale))
    for channel_id in set(cache) - wanted:
        del cache[channel_id]

    videos: dict[str, dict[str, Any]] = {}
    failed = 0
    for account in found:
        for channel in account["channels"]:
            data = cache.get(channel["id"], {})
            failed += bool(data.get("failed"))
            channel["title"] = channel["title"] or data.get("name") or channel["id"]
            for video in data.get("videos", []):
                videos.setdefault(video["id"], video)
    ordered = sorted(videos.values(), key=lambda video: video["published"], reverse=True)
    return {"accounts": found, "videos": ordered, "failed": failed}
