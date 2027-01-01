"""Ce que joue un appareil Android TV / Fire TV : titre, auteur, état et position.

L'intégration « Android TV » ne donne que l'application ouverte. Le reste est lu
dans les sessions multimédia de l'appareil, par sa commande ADB, en lecture seule.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import timedelta
from typing import Any

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval

from .const import DOMAIN, SIGNAL_NOW
from .youtube import async_played, check_launched, is_youtube, launched

_LOGGER = logging.getLogger(__name__)

# Seules les lignes utiles reviennent, raccourcies : la réponse reste dans l'état de l'appareil.
COMMAND = (
    "dumpsys media_session | sed -e '/Sessions Stack/,$d'"
    " | grep -E 'package=|active=|state=PlaybackState|description='"
    " | sed -e 's/, actions=.*//' -e 's/^ *//';"
    " echo UPTIME; cat /proc/uptime"
)
POLL = timedelta(seconds=30)
FRESH = 8  # secondes pendant lesquelles une lecture n'est pas refaite
STATES = {2: "paused", 3: "playing", 6: "playing"}
AWAKE = ("playing", "paused", "idle")
_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2066-\u2069]")
_STATE = re.compile(r"state=(\d+), position=(-?\d+).*?speed=(-?[\d.]+), updated=(\d+)")


def parse_sessions(
    text: str, app_id: str | None = None, sent: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    """La session en cours parmi celles de l'appareil, ou rien.

    `sent` est la dernière vidéo envoyée par Jakeo : elle nomme une session sans titre.
    """
    body, _, tail = text.partition("UPTIME")
    try:
        uptime = float(tail.split()[0]) * 1000
    except (IndexError, ValueError):
        uptime = None
    sessions: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("package="):
            current = sessions.setdefault(line[8:], {"app": line[8:]})
        elif current is None:
            continue
        elif line.startswith("active="):
            current["active"] = line == "active=true"
        elif "state=PlaybackState" in line and (found := _STATE.search(line)):
            current["code"] = int(found[1])
            current["position"] = int(found[2])
            current["speed"] = float(found[3])
            current["updated"] = int(found[4])
        elif "description=" in line:
            # « titre, auteur, description » : le titre peut lui-même contenir des virgules.
            text = line.split("description=", 1)[1]
            if "•" in text and is_youtube(current["app"]):
                # SmartTube : « titre, chaîne • vues • date, description », parfois précédé
                # d'une étiquette (« 4K • chaîne • vues • date »). Seule la chaîne sert.
                pieces = [_INVISIBLE.sub("", piece).strip() for piece in text.split("•")]
                title, _, channel = pieces[0].rpartition(", ")
                text = f"{title}, {pieces[1] if len(pieces) > 3 else channel}, null"
            parts = text.rsplit(", ", 2)
            parts = [None if part == "null" else part for part in parts]
            if len(parts) == 3:
                current["title"], current["artist"] = parts[0], parts[1]
            else:
                current["title"], current["artist"] = parts[0], None
    if sent and (session := sessions.get(sent["app"])) and not session.get("title"):
        session["title"], session["artist"] = sent["title"], sent["artist"]
    playing = [
        session
        for session in sessions.values()
        if session.get("active") and session.get("code") in STATES and session.get("title")
    ]
    if not playing:
        return None
    playing.sort(key=lambda s: (s["app"] != app_id, STATES[s["code"]] != "playing"))
    best = playing[0]
    state = STATES[best["code"]]
    position = best["position"]
    if state == "playing" and uptime is not None:
        # La position date de la dernière action : on y ajoute le temps écoulé depuis.
        elapsed = (uptime - best["updated"]) * best["speed"]
        if 0 <= elapsed < 86_400_000:
            position += elapsed
    return {
        "app": best["app"],
        "title": best["title"],
        "artist": best["artist"],
        "state": state,
        "position": max(0, round(position / 1000)),
    }


class NowWatcher:
    """Relit les appareils tant qu'une carte les affiche, ou qu'une vidéo y est suivie."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.data: dict[str, dict[str, Any] | None] = {}
        self.cards: dict[str, int] = {}
        self.pictures: dict[str, str | None] = {}
        self.resolver: Any = None  # trouve l'image de ce qui joue
        self._read: dict[str, float] = {}
        self._busy: set[str] = set()
        self._unsub = None

    def supported(self, entity_id: str) -> bool:
        entry = er.async_get(self.hass).async_get(entity_id)
        return entry is not None and entry.platform == "androidtv"

    @callback
    def watch(self, entity_id: str) -> None:
        """Une carte de plus affiche cet appareil."""
        self.data.setdefault(entity_id, None)
        self.cards[entity_id] = self.cards.get(entity_id, 0) + 1
        if self._unsub is None:
            self._unsub = async_track_time_interval(self.hass, self._tick, POLL)
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self.stop)

    @callback
    def stop(self, _event: Any = None) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    @callback
    def unwatch(self, entity_id: str) -> None:
        self.cards[entity_id] = max(0, self.cards.get(entity_id, 0) - 1)

    async def _tick(self, _now: Any) -> None:
        tracked = self.hass.data.get(f"{DOMAIN}_youtube_track", {})
        for entity_id in list(self.data):
            # Sans carte ouverte, on ne relit que pour finir de suivre une vidéo commencée.
            if self.cards.get(entity_id) or entity_id in tracked:
                await self.async_read(entity_id)

    def payload(self, entity_id: str) -> dict[str, Any]:
        return {
            "entity_id": entity_id,
            "now": self.data.get(entity_id),
            "picture": self.pictures.get(entity_id),
            "seen_changes": self.hass.data.get(f"{DOMAIN}_youtube_seen", {}).get("changes", 0),
        }

    async def async_read(self, entity_id: str) -> None:
        """Relit un appareil ; prévient les cartes si ce qu'il joue a changé."""
        if entity_id in self._busy or time.monotonic() - self._read.get(entity_id, -FRESH) < FRESH:
            return
        self._busy.add(entity_id)
        try:
            found = await self._session(entity_id)
        finally:
            self._busy.discard(entity_id)
        self._read[entity_id] = time.monotonic()
        check_launched(self.hass, entity_id, found)
        previous = self.data.get(entity_id)
        picture = None
        if found and self.resolver:
            try:
                picture = await self.resolver(self.hass, found)
            except Exception:  # noqa: BLE001 - une image manquante ne doit rien casser
                _LOGGER.debug("Image introuvable pour %s", found.get("title"), exc_info=True)
        self.data[entity_id] = found
        self.pictures[entity_id] = picture
        await async_played(self.hass, entity_id, found)
        async_dispatcher_send(self.hass, SIGNAL_NOW, entity_id)
        if (previous or {}).get("title") != (found or {}).get("title"):
            _LOGGER.debug("%s joue maintenant : %s", entity_id, (found or {}).get("title"))

    async def _session(self, entity_id: str) -> dict[str, Any] | None:
        state = self.hass.states.get(entity_id)
        if state is None or state.state not in AWAKE:
            return None
        try:
            await self.hass.services.async_call(
                "androidtv",
                "adb_command",
                {"entity_id": entity_id, "command": COMMAND},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - l'appareil peut ne pas répondre
            _LOGGER.debug("Lecture en cours illisible sur %s : %s", entity_id, err)
            return None
        state = self.hass.states.get(entity_id)
        response = state.attributes.get("adb_response") if state else None
        if not isinstance(response, str):
            return None
        return parse_sessions(response, state.attributes.get("app_id"), launched(self.hass, entity_id))


@callback
def watcher(hass: HomeAssistant) -> NowWatcher:
    return hass.data.setdefault(f"{DOMAIN}_now", NowWatcher(hass))
