"""Affiches (HTTP) et liste des titres (websocket) pour la carte."""

from __future__ import annotations

import hmac
import shlex
import logging
import os
import re
import tempfile
from typing import Any
from urllib.parse import quote

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from homeassistant.helpers.event import async_call_later

from .const import DOMAIN, PLEX_RESCAN, POSTER_URL, SIGNAL_NOW, SIGNAL_UPDATED, VERSION
from .now import watcher
from .youtube import async_feed, async_set_seen, async_thumbnail, is_smarttube, is_youtube, set_launched
from .plex import async_download_poster, async_refresh_libraries, async_view_offset, plex_server

_LOGGER = logging.getLogger(__name__)
THUMB_SIZE = (400, 600)


def _coordinators(hass: HomeAssistant) -> list[Any]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]


def _payload(hass: HomeAssistant) -> dict[str, Any]:
    return {
        "version": VERSION,
        "plex_server": _machine(hass),
        "libraries": [c.as_dict() for c in _coordinators(hass)],
    }


def _machine(hass: HomeAssistant) -> str | None:
    index = hass.data.get(f"{DOMAIN}_plex", {}).get("index")
    return index.machine if index else None


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_details)
    websocket_api.async_register_command(hass, ws_refresh)
    websocket_api.async_register_command(hass, ws_play)
    websocket_api.async_register_command(hass, ws_youtube)
    websocket_api.async_register_command(hass, ws_youtube_play)
    websocket_api.async_register_command(hass, ws_youtube_seen)
    websocket_api.async_register_command(hass, ws_now)


@websocket_api.websocket_command({vol.Required("type"): "jakeo/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Envoie les bibliothèques, puis à nouveau à chaque changement."""

    @callback
    def _send() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], _payload(hass)))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATED, _send
    )
    connection.send_result(msg["id"])
    _send()


@websocket_api.websocket_command(
    {
        vol.Required("type"): "jakeo/details",
        vol.Required("entry_id"): str,
        vol.Required("item_id"): str,
    }
)
@callback
def ws_details(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Fiche d'un titre : résumé, durée, note, statut « vu »."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    item = None
    if entry and entry.domain == DOMAIN and entry.state is ConfigEntryState.LOADED:
        item = entry.runtime_data.get_item(msg["item_id"])
    if item is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Titre introuvable")
        return
    connection.send_result(msg["id"], entry.runtime_data.details(item))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "jakeo/play",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("key"): vol.Match(r"^[0-9]{1,12}$"),
        vol.Optional("action", default="play"): vol.In(["play", "details", "details_tv"]),
        # Position de reprise en secondes ; sans elle la lecture part du début.
        vol.Optional("offset"): vol.All(int, vol.Range(min=1, max=360000)),
    }
)
@websocket_api.async_response
async def ws_play(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ouvre un titre dans l'appli Plex d'un appareil Android TV / Fire TV.

    L'appli récente ne se laisse plus piloter par le serveur : on lui envoie le
    lien qu'elle utilise pour ses propres vignettes, par la commande ADB de
    l'intégration « Android TV ».
    """
    machine = _machine(hass)
    if not machine or not re.fullmatch(r"[0-9A-Za-z-]{8,64}", machine):
        connection.send_error(msg["id"], "no_server", "Serveur Plex inconnu : actualisez la bibliothèque.")
        return
    path = quote(f"/library/metadata/{msg['key']}", safe="")
    if msg["action"] == "play":
        source = f"server://{machine}/com.plexapp.plugins.library/library/metadata/{msg['key']}"
        uri = f"plex://watch/video?uri={quote(source, safe='')}"
        if "offset" in msg:
            # La carte ne connaît que la position de sa dernière lecture de Plex :
            # on redemande la position du moment, et on garde la sienne à défaut.
            offset = msg["offset"]
            if (server := plex_server(hass)) is not None:
                try:
                    offset = await async_view_offset(hass, server, msg["key"])
                except Exception as err:  # noqa: BLE001 - la position de la carte suffit
                    _LOGGER.debug("Position de reprise illisible dans Plex : %s", err)
            if offset > 0:
                uri += f"&offset={offset}"
    else:
        folder = "unmatched/tv" if msg["action"] == "details_tv" else "unmatched"
        uri = f"plex://libraries/{machine}/{folder}/{path}"
    try:
        await hass.services.async_call(
            "androidtv",
            "adb_command",
            {
                "entity_id": msg["entity_id"],
                "command": f"am start -a android.intent.action.VIEW -p com.plexapp.android -d '{uri}'",
            },
            blocking=True,
            context=connection.context(msg),
        )
    except Exception as err:  # noqa: BLE001 - le message va à la carte
        connection.send_error(msg["id"], "adb_failed", f"Commande refusée par l'appareil : {err}")
        return
    connection.send_result(msg["id"], {"uri": uri})


@websocket_api.websocket_command(
    {vol.Required("type"): "jakeo/youtube", vol.Optional("refresh", default=False): bool}
)
@websocket_api.async_response
async def ws_youtube(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Comptes YouTube, chaînes suivies et dernières vidéos, les plus récentes d'abord."""
    connection.send_result(
        msg["id"], {"version": VERSION, **await async_feed(hass, msg["refresh"])}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "jakeo/youtube_play",
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("video_id"): vol.Match(r"^[0-9A-Za-z_-]{11}$"),
        # L'appli YouTube de l'appareil : celle des Fire TV par défaut.
        vol.Optional("app", default="com.amazon.firetv.youtube"): vol.Match(
            r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+){1,8}$"
        ),
        # Le compte d'où vient la vidéo (entrée de l'intégration YouTube).
        vol.Optional("account"): cv.string,
    }
)
@websocket_api.async_response
async def ws_youtube_play(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ouvre une vidéo dans l'appli YouTube d'un appareil Android TV / Fire TV."""
    uri = f"https://www.youtube.com/watch?v={msg['video_id']}"
    command = f"am start -a android.intent.action.VIEW -p {msg['app']} -d '{uri}'"
    account = None
    if is_smarttube(msg["app"]) and msg.get("account"):
        # SmartTube passe sur le compte qui porte ce nom ; sans correspondance, il garde le sien.
        entry = hass.config_entries.async_get_entry(msg["account"])
        if entry is not None and entry.domain == "youtube":
            account = entry.title
            command += f" --es account_name {shlex.quote(account)}"
    try:
        await hass.services.async_call(
            "androidtv",
            "adb_command",
            {
                "entity_id": msg["entity_id"],
                "command": command,
            },
            blocking=True,
            context=connection.context(msg),
        )
    except Exception as err:  # noqa: BLE001 - le message va à la carte
        connection.send_error(msg["id"], "adb_failed", f"Commande refusée par l'appareil : {err}")
        return
    state = hass.states.get(msg["entity_id"])
    answer = state.attributes.get("adb_response") if state else None
    # Android répond « Error: … unable to resolve Intent » quand l'appli n'est pas là.
    if isinstance(answer, str) and "unable to resolve Intent" in answer and msg["app"] in answer:
        connection.send_error(msg["id"], "app_missing", f"L'application {msg['app']} n'est pas installée sur cet appareil.")
        return
    set_launched(hass, msg["entity_id"], msg["app"], msg["video_id"])
    connection.send_result(msg["id"], {"uri": uri, "account": account})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "jakeo/youtube_seen",
        vol.Required("video_id"): vol.Match(r"^[0-9A-Za-z_-]{11}$"),
        vol.Required("seen"): bool,
    }
)
@websocket_api.async_response
async def ws_youtube_seen(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Marque une vidéo comme vue, ou la remet dans le fil."""
    changed = await async_set_seen(hass, msg["video_id"], msg["seen"])
    connection.send_result(msg["id"], {"changed": changed})


async def _now_picture(hass: HomeAssistant, now: dict[str, Any] | None) -> str | None:
    """Image de ce qui joue : la vignette de la vidéo, sinon l'affiche du film ou de la série."""
    if not now:
        return None
    if is_youtube(now["app"]):
        return await async_thumbnail(hass, now["title"], now["artist"])
    wanted = {text.casefold() for text in (now["title"], now["artist"]) if text}
    for coordinator in _coordinators(hass):
        for item in coordinator.as_dict()["items"]:
            if item.get("poster") and str(item.get("title", "")).casefold() in wanted:
                return item["poster"]
    return None


@websocket_api.websocket_command(
    {vol.Required("type"): "jakeo/now", vol.Required("entity_id"): cv.entity_id}
)
@websocket_api.async_response
async def ws_now(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Ce que joue un appareil Android TV / Fire TV, puis à nouveau à chaque relecture."""
    watch = watcher(hass)
    watch.resolver = _now_picture
    entity_id = msg["entity_id"]
    if not watch.supported(entity_id):
        connection.send_error(msg["id"], "not_supported", "Cet appareil ne vient pas de l'intégration Android TV.")
        return

    @callback
    def _send(changed: str | None = None) -> None:
        if changed in (None, entity_id):
            connection.send_message(websocket_api.event_message(msg["id"], watch.payload(entity_id)))

    disconnect = async_dispatcher_connect(hass, SIGNAL_NOW, _send)

    @callback
    def _stop() -> None:
        disconnect()
        watch.unwatch(entity_id)

    connection.subscriptions[msg["id"]] = _stop
    connection.send_result(msg["id"])
    watch.watch(entity_id)
    _send()
    await watch.async_read(entity_id)


@websocket_api.websocket_command({vol.Required("type"): "jakeo/refresh"})
@websocket_api.async_response
async def ws_refresh(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Bouton « Actualiser » : Plex analyse ses dossiers, puis tout est relu."""
    plex = False
    if (server := plex_server(hass)) is not None:
        try:
            await async_refresh_libraries(hass, server)
            plex = True
        except Exception as err:  # noqa: BLE001 - nos dossiers sont relus quand même
            _LOGGER.warning("Actualisation de Plex impossible : %s", err)
    for coordinator in _coordinators(hass):
        await coordinator.async_refresh()

    async def _reread(_now: Any) -> None:
        state.pop("cancel", None)
        for coordinator in _coordinators(hass):
            await coordinator.async_reread_plex()

    # Plex met un moment à analyser : ses fiches sont relues un peu plus tard.
    state = hass.data.setdefault(f"{DOMAIN}_refresh", {})
    if plex:
        if cancel := state.pop("cancel", None):
            cancel()
        state["cancel"] = async_call_later(hass, PLEX_RESCAN, _reread)
    connection.send_result(msg["id"], {"plex": plex, "wait": PLEX_RESCAN if plex else 0})


def _thumbnail(source: str, mtime: float, key: str) -> str:
    """Réduit l'affiche (mise en cache) ; retourne l'original si Pillow échoue."""
    cache_dir = os.path.join(tempfile.gettempdir(), DOMAIN)
    target = os.path.join(cache_dir, f"{key}-{int(mtime)}.jpg")
    if os.path.isfile(target):
        return target
    try:
        from PIL import Image  # noqa: PLC0415

        os.makedirs(cache_dir, exist_ok=True)
        with Image.open(source) as image:
            image = image.convert("RGB")
            image.thumbnail(THUMB_SIZE)
            tmp = f"{target}.{os.getpid()}.tmp"
            image.save(tmp, "JPEG", quality=82)
        os.replace(tmp, target)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Miniature impossible pour %s : %s", source, err)
        return source
    return target


class PosterView(HomeAssistantView):
    """Sert les affiches. Protégé par le jeton de l'entrée (les <img> n'ont pas d'en-tête d'auth)."""

    url = POSTER_URL
    name = "api:jakeo:poster"
    requires_auth = False

    async def get(
        self, request: web.Request, entry_id: str, token: str, item_id: str
    ) -> web.StreamResponse:
        hass: HomeAssistant = request.app["hass"]
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
            or not hmac.compare_digest(token, entry.runtime_data.token)
        ):
            raise web.HTTPNotFound
        coordinator = entry.runtime_data
        item = coordinator.get_item(item_id)
        if item is None:
            raise web.HTTPNotFound
        if item.poster:
            path = await hass.async_add_executor_job(
                _thumbnail, item.poster, item.poster_mtime, f"{entry_id}-{item_id}"
            )
        elif thumb := coordinator.plex_thumb(item):
            # Téléchargée une seule fois depuis Plex, puis servie depuis le disque.
            path = coordinator.plex_cache_file(item, thumb)
            if not await hass.async_add_executor_job(os.path.isfile, path):
                server = plex_server(hass)
                if server is None or not await async_download_poster(
                    hass, server, thumb, path
                ):
                    raise web.HTTPNotFound
        else:
            raise web.HTTPNotFound
        if not await hass.async_add_executor_job(os.path.isfile, path):
            raise web.HTTPNotFound
        return web.FileResponse(
            path, headers={"Cache-Control": "private, max-age=2592000"}
        )
