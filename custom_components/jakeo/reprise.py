"""Reprise des bibliothèques créées quand l'intégration s'appelait « bibliotheque ».

Home Assistant ne sait pas changer le domaine d'une entrée : chaque ancienne
entrée est recréée ici, avec ses réglages, ses dates d'ajout et ses affiches.
"""

from __future__ import annotations

import os
import shutil
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN, POSTER_CACHE_DIR

LEGACY_DOMAIN = "bibliotheque"
LEGACY_POSTER_DIR = ".bibliotheque_affiches"
CONF_REPRISE = "reprise"  # identifiant de l'ancienne entrée, gardé dans la nouvelle


@callback
def legacy_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    return hass.config_entries.async_entries(LEGACY_DOMAIN)


def _waiting_store(hass: HomeAssistant, old_id: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.reprise.{old_id}")


def _waiting_posters(hass: HomeAssistant, old_id: str) -> str:
    return hass.config.path(POSTER_CACHE_DIR, f"reprise-{old_id}")


async def async_set_aside(hass: HomeAssistant, old_id: str) -> None:
    """Met de côté l'historique d'une ancienne entrée, avant sa suppression."""
    stored = await Store(hass, 1, f"{LEGACY_DOMAIN}.{old_id}").async_load()
    if stored:
        await _waiting_store(hass, old_id).async_save(stored)
    source = hass.config.path(LEGACY_POSTER_DIR, old_id)
    target = _waiting_posters(hass, old_id)

    def _copy() -> None:
        if os.path.isdir(source) and not os.path.exists(target):
            shutil.copytree(source, target)

    await hass.async_add_executor_job(_copy)


async def async_take(hass: HomeAssistant, old_id: str, entry_id: str) -> dict[str, Any] | None:
    """Rend l'historique mis de côté à la nouvelle entrée, une seule fois."""
    waiting = _waiting_store(hass, old_id)
    stored = await waiting.async_load()
    source = _waiting_posters(hass, old_id)
    target = hass.config.path(POSTER_CACHE_DIR, entry_id)

    def _move() -> None:
        if os.path.isdir(source) and not os.path.exists(target):
            shutil.move(source, target)

    await hass.async_add_executor_job(_move)
    if stored:
        await Store(hass, 1, f"{DOMAIN}.{entry_id}").async_save(stored)
        await waiting.async_remove()
    return stored
