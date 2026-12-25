"""Affiches (HTTP) et liste des titres (websocket) pour la carte."""

from __future__ import annotations

import hmac
import logging
import os
import tempfile
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from homeassistant.helpers.event import async_call_later

from .const import DOMAIN, PLEX_RESCAN, POSTER_URL, SIGNAL_UPDATED, VERSION
from .plex import async_download_poster, async_refresh_libraries, plex_server

_LOGGER = logging.getLogger(__name__)
THUMB_SIZE = (400, 600)


def _coordinators(hass: HomeAssistant) -> list[Any]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]


def _payload(hass: HomeAssistant) -> dict[str, Any]:
    return {"version": VERSION, "libraries": [c.as_dict() for c in _coordinators(hass)]}


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_details)
    websocket_api.async_register_command(hass, ws_refresh)


@websocket_api.websocket_command({vol.Required("type"): "bibliotheque/subscribe"})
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
        vol.Required("type"): "bibliotheque/details",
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


@websocket_api.websocket_command({vol.Required("type"): "bibliotheque/refresh"})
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
    name = "api:bibliotheque:poster"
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
