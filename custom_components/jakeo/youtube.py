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
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

YOUTUBE = "youtube"
FEED_URL = "https://www.youtube.com/feeds/videos.xml"
FEED_TTL = 900  # un flux n'est relu qu'au bout d'un quart d'heure
FEED_MIN = 60  # même sur demande, pas plus d'une lecture par minute
FEED_TIMEOUT = 15
FEED_PARALLEL = 6
SEEN_AFTER = 180  # secondes de lecture au-delà desquelles une vidéo quittée est « vue »
SEEN_KEEP = 120 * 86400  # les vidéos vues sont oubliées au bout de quatre mois
LAUNCH_GRACE = 60  # secondes laissées à l'appareil pour ouvrir la vidéo envoyée
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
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
    seen = await _seen(hass)
    return {
        "accounts": found,
        "videos": ordered,
        "failed": failed,
        "seen": [video["id"] for video in ordered if video["id"] in seen],
    }


async def _seen(hass: HomeAssistant) -> dict[str, float]:
    """Vidéos vues (identifiant → date), gardées d'un redémarrage à l'autre."""
    state = hass.data.setdefault(f"{DOMAIN}_youtube_seen", {})
    if "seen" not in state:
        state["store"] = Store(hass, 1, f"{DOMAIN}.youtube")
        saved = await state["store"].async_load() or {}
        limit = time.time() - SEEN_KEEP
        # Un autre appel a pu charger la liste pendant la lecture du fichier.
        state.setdefault("seen", {k: v for k, v in saved.get("seen", {}).items() if v > limit})
    return state["seen"]


async def async_set_seen(hass: HomeAssistant, video_id: str, seen: bool) -> bool:
    """Marque une vidéo vue ou non vue ; dit si quelque chose a changé."""
    known = await _seen(hass)
    if seen == (video_id in known):
        return False
    if seen:
        known[video_id] = time.time()
    else:
        del known[video_id]
    state = hass.data[f"{DOMAIN}_youtube_seen"]
    state["changes"] = state.get("changes", 0) + 1  # les cartes relisent alors le fil
    state["store"].async_delay_save(lambda: {"seen": dict(known)}, 5)
    return True


def is_smarttube(app: str) -> bool:
    return "smarttube" in app


def is_youtube(app: str) -> bool:
    """L'appli joue des vidéos YouTube : l'officielle, ou SmartTube sous l'un de ses noms."""
    return any(part in app for part in ("youtube", "smarttube", "com.teamsmart.videomanager"))


async def async_thumbnail(hass: HomeAssistant, title: str, artist: str | None) -> str | None:
    """Image de la vidéo qui porte ce titre : sa vignette, sinon l'image de sa chaîne."""
    video_id = _find(hass, title, artist) or await _search(hass, title, artist)
    if video_id:
        return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
    if artist:
        for account in accounts(hass):
            for channel in account["channels"]:
                if channel["title"] == artist and channel.get("picture"):
                    return channel["picture"]
    return None


async def _search(hass: HomeAssistant, title: str, artist: str | None) -> str | None:
    """Cherche une vidéo hors du fil avec le compte de l'intégration YouTube.

    Une recherche par vidéo, retenue ensuite : le quota de l'API en permet une centaine par jour.
    """
    found: dict[tuple[str, str | None], str | None] = hass.data.setdefault(f"{DOMAIN}_youtube_search", {})
    key = (title, artist)
    if key in found:
        return found[key]
    video_id = None
    session = async_get_clientsession(hass)
    for entry in hass.config_entries.async_entries("youtube"):
        token = (entry.data.get("token") or {}).get("access_token")
        if entry.disabled_by is not None or not token:
            continue
        try:
            async with asyncio.timeout(FEED_TIMEOUT):
                response = await session.get(
                    SEARCH_URL,
                    params={"part": "snippet", "type": "video", "maxResults": "5", "q": f"{title} {artist or ''}".strip()},
                    headers={"Authorization": f"Bearer {token}"},
                )
                if response.status != 200:
                    continue
                items = (await response.json()).get("items", [])
        except (TimeoutError, OSError, ValueError) as err:
            _LOGGER.debug("Recherche YouTube impossible : %s", err)
            continue
        ids = [
            (item.get("id") or {}).get("videoId")
            for item in items
            if not artist or (item.get("snippet") or {}).get("channelTitle") == artist
        ]
        ids = [value for value in ids if isinstance(value, str) and VIDEO_ID.fullmatch(value)]
        video_id = ids[0] if ids else None
        break  # une réponse suffit, même vide
    else:
        return None  # aucun compte n'a répondu : on réessaiera
    if len(found) > 500:
        found.clear()
    found[key] = video_id
    return video_id


@callback
def set_launched(hass: HomeAssistant, entity_id: str, app: str, video_id: str) -> None:
    """Retient la vidéo envoyée à un appareil.

    Ouverte par un lien, SmartTube la joue sans annoncer son titre : on le donne à sa place.
    """
    for data in hass.data.get(f"{DOMAIN}_youtube", {}).values():
        for video in data.get("videos", []):
            if video["id"] == video_id:
                hass.data.setdefault(f"{DOMAIN}_youtube_launched", {})[entity_id] = {
                    "app": app, "title": video["title"], "artist": data.get("name"), "at": time.monotonic(),
                }
                return


@callback
def launched(hass: HomeAssistant, entity_id: str) -> dict[str, Any] | None:
    return hass.data.get(f"{DOMAIN}_youtube_launched", {}).get(entity_id)


@callback
def check_launched(hass: HomeAssistant, entity_id: str, now: dict[str, Any] | None) -> None:
    """Oublie la vidéo envoyée dès que l'appareil annonce qu'il joue autre chose."""
    video = launched(hass, entity_id)
    if video is None or now is None or time.monotonic() - video["at"] < LAUNCH_GRACE:
        return
    if (now["app"], now["title"]) != (video["app"], video["title"]):
        del hass.data[f"{DOMAIN}_youtube_launched"][entity_id]


def _find(hass: HomeAssistant, title: str, artist: str | None) -> str | None:
    """Identifiant de la vidéo qui porte ce titre, de préférence sur cette chaîne."""
    match = None
    for data in hass.data.get(f"{DOMAIN}_youtube", {}).values():
        for video in data.get("videos", []):
            if video["title"] == title:
                if artist and data.get("name") == artist:
                    return video["id"]
                match = match or video["id"]
    return match


async def async_played(hass: HomeAssistant, entity_id: str, now: dict[str, Any] | None) -> None:
    """Suit ce que joue un appareil : une vidéo quittée après un moment devient « vue »."""
    track = hass.data.setdefault(f"{DOMAIN}_youtube_track", {})
    video_id = None
    if now and is_youtube(now["app"]):
        video_id = _find(hass, now["title"], now["artist"])
    before = track.get(entity_id)
    if before and before["id"] != video_id and before["position"] >= SEEN_AFTER:
        await async_set_seen(hass, before["id"], True)
    if video_id is None:
        track.pop(entity_id, None)
    elif before and before["id"] == video_id:
        before["position"] = max(before["position"], now["position"])
    else:
        track[entity_id] = {"id": video_id, "position": now["position"]}
