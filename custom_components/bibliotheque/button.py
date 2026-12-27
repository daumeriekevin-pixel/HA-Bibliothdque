"""Bouton pour relancer le scan immédiatement."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import BibliothequeConfigEntry
from .entity import BibliothequeEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BibliothequeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([ScanButton(entry.runtime_data, "scanner")])


class ScanButton(BibliothequeEntity, ButtonEntity):
    _attr_icon = "mdi:folder-refresh"

    @property
    def available(self) -> bool:
        return True  # doit rester utilisable quand le NAS vient de revenir

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
