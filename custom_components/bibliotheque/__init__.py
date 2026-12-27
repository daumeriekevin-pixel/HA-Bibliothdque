"""Jakeo : vos dossiers vidéo dans Home Assistant, sans API."""

from __future__ import annotations

from pathlib import Path
import shutil

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api import PosterView, async_register_websocket
from .const import DOMAIN, FRONTEND_URL, POSTER_CACHE_DIR, VERSION
from .reprise import async_set_aside
from .coordinator import BibliothequeConfigEntry, BibliothequeCoordinator, store_key

PLATFORMS = [Platform.BUTTON, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Enregistre la carte, l'API des affiches et le websocket (une seule fois)."""
    card = Path(__file__).parent / "frontend" / "bibliotheque-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(card), cache_headers=False)]
    )
    frontend.add_extra_js_url(hass, f"{FRONTEND_URL}?v={VERSION}")
    hass.http.register_view(PosterView())
    async_register_websocket(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BibliothequeConfigEntry) -> bool:
    coordinator = BibliothequeCoordinator(hass, entry)
    entry.runtime_data = coordinator

    @callback
    def _updated() -> None:
        coordinator.notify()

    entry.async_on_unload(coordinator.async_add_listener(_updated))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.notify()
    # Le premier scan (NAS, puis Plex) peut durer : il ne retarde pas le démarrage.
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), f"{DOMAIN} premier scan {entry.title}"
    )
    return True


async def _async_reload(hass: HomeAssistant, entry: BibliothequeConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: BibliothequeConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        # Après le retour, l'entrée n'est plus « chargée » : la carte la retire.
        hass.loop.call_soon(entry.runtime_data.notify)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: BibliothequeConfigEntry) -> None:
    # Version de transition : la bibliothèque est mise de côté pour l'intégration « jakeo ».
    await async_set_aside(hass, entry)
    await Store(hass, 1, store_key(entry.entry_id)).async_remove()
    cache = hass.config.path(POSTER_CACHE_DIR, entry.entry_id)
    await hass.async_add_executor_job(lambda: shutil.rmtree(cache, ignore_errors=True))
