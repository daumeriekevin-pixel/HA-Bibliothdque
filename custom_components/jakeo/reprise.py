"""Reprise des bibliothèques créées quand l'intégration s'appelait « bibliotheque ».

Home Assistant ne sait pas changer le domaine d'une entrée. Chaque ancienne
bibliothèque est donc mise de côté (réglages, dates d'ajout, affiches), puis
recréée ici. La mise de côté est faite par la dernière version de l'ancienne
intégration quand on retire une bibliothèque, ou ici si elle est encore là.
"""

from __future__ import annotations

import os
import shutil
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

LEGACY_DOMAIN = "bibliotheque"
LEGACY_POSTER_DIR = ".bibliotheque_affiches"
NEW_DOMAIN = "jakeo"
NEW_POSTER_DIR = ".jakeo_affiches"
CONF_REPRISE = "reprise"  # identifiant de l'ancienne entrée, gardé dans la nouvelle


def _index(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{NEW_DOMAIN}.reprise")


def _waiting_store(hass: HomeAssistant, old_id: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{NEW_DOMAIN}.reprise.{old_id}")


def _waiting_posters(hass: HomeAssistant, old_id: str) -> str:
    return hass.config.path(NEW_POSTER_DIR, f"reprise-{old_id}")


async def async_set_aside(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Met de côté une ancienne bibliothèque avant sa suppression."""
    old_id = entry.entry_id
    stored = await Store(hass, 1, f"{LEGACY_DOMAIN}.{old_id}").async_load()
    if stored:
        await _waiting_store(hass, old_id).async_save(stored)
    source = hass.config.path(LEGACY_POSTER_DIR, old_id)
    target = _waiting_posters(hass, old_id)

    def _copy() -> None:
        if os.path.isdir(source) and not os.path.exists(target):
            shutil.copytree(source, target)

    await hass.async_add_executor_job(_copy)
    index = _index(hass)
    records = [r for r in (await index.async_load() or {}).get("entries", []) if r["old_id"] != old_id]
    records.append(
        {
            "old_id": old_id,
            "title": entry.title,
            "unique_id": entry.unique_id,
            "data": dict(entry.data),
            "options": dict(entry.options),
        }
    )
    await index.async_save({"entries": records})


async def async_pending(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Bibliothèques à reprendre ; la liste est vidée, elles ne sont proposées qu'une fois."""
    for entry in hass.config_entries.async_entries(LEGACY_DOMAIN):
        await async_set_aside(hass, entry)
        # L'ancienne entrée part avant la nouvelle : ses entités libèrent leurs identifiants.
        await hass.config_entries.async_remove(entry.entry_id)
    index = _index(hass)
    records = (await index.async_load() or {}).get("entries", [])
    if records:
        await index.async_remove()
    return records


async def async_take(hass: HomeAssistant, old_id: str, entry_id: str) -> dict[str, Any] | None:
    """Rend l'historique mis de côté à la nouvelle entrée, une seule fois."""
    waiting = _waiting_store(hass, old_id)
    stored = await waiting.async_load()
    source = _waiting_posters(hass, old_id)
    target = hass.config.path(NEW_POSTER_DIR, entry_id)

    def _move() -> None:
        if os.path.isdir(source) and not os.path.exists(target):
            shutil.move(source, target)

    await hass.async_add_executor_job(_move)
    if stored:
        await Store(hass, 1, f"{NEW_DOMAIN}.{entry_id}").async_save(stored)
        await waiting.async_remove()
    return stored
