"""Résumé groupé des nouveautés : un seul événement par lot d'ajouts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN, EVENT_SUMMARY, SUMMARY_DELAY

_KEY = f"{DOMAIN}_summary"
_NAMES = 4  # titres cités par bibliothèque


def _label(data: dict[str, Any]) -> str:
    if data["type"] == "episode":
        count = data.get("new_episodes") or 1
        return f"{data['title']} ({count} nouvel épisode)" if count == 1 else (
            f"{data['title']} ({count} nouveaux épisodes)"
        )
    return f"{data['title']} ({data['year']})" if data.get("year") else data["title"]


def build_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Titre et texte d'une notification pour un lot de nouveautés."""
    groups: dict[str, list[str]] = {}
    items = sorted(items, key=lambda d: (d["library"], d["title"]))
    for data in items:
        groups.setdefault(data["library"], []).append(_label(data))
    if len(items) == 1:
        title, message = f"Nouveau dans {items[0]['library']}", _label(items[0])
    else:
        title = f"{len(items)} nouveautés sur le NAS"
        lines = []
        for library, labels in groups.items():
            text = ", ".join(labels[:_NAMES])
            if len(labels) > _NAMES:
                text += f" et {len(labels) - _NAMES} de plus"
            lines.append(f"{library} : {text}")
        message = "\n".join(lines)
    return {
        "count": len(items),
        "title": title,
        "message": message,
        "poster": next((d["poster"] for d in items if d.get("poster")), None),
        "libraries": list(groups),
        "items": [
            {k: d.get(k) for k in ("library", "type", "title", "year", "poster")} for d in items
        ],
    }


@callback
def async_queue_summary(hass: HomeAssistant, data: dict[str, Any]) -> None:
    """Ajoute une nouveauté au lot ; le résumé part après un moment de calme."""
    state = hass.data.setdefault(_KEY, {"items": [], "cancel": None})
    state["items"].append(data)
    if state["cancel"]:
        state["cancel"]()

    @callback
    def _fire(_now: datetime) -> None:
        items, state["items"], state["cancel"] = state["items"], [], None
        hass.bus.async_fire(EVENT_SUMMARY, build_summary(items))

    state["cancel"] = async_call_later(hass, SUMMARY_DELAY, _fire)


@callback
def async_cancel_summary(hass: HomeAssistant) -> None:
    state = hass.data.pop(_KEY, None)
    if state and state["cancel"]:
        state["cancel"]()
    if cancel := hass.data.pop(f"{DOMAIN}_refresh", {}).pop("cancel", None):
        cancel()
