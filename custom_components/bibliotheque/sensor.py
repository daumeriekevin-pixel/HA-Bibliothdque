"""Capteurs : nombre de titres et dernier ajout."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import BibliothequeConfigEntry
from .entity import BibliothequeEntity
from .scanner import display

RECENT_COUNT = 10


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BibliothequeConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([CountSensor(coordinator, "titres"), LatestSensor(coordinator, "dernier_ajout")])


def _iso(timestamp: float | None) -> str | None:
    return datetime.fromtimestamp(timestamp, UTC).isoformat() if timestamp else None


class CountSensor(BibliothequeEntity, SensorEntity):
    _attr_icon = "mdi:filmstrip-box-multiple"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data or [])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        coordinator = self.coordinator
        return {
            "dossiers": coordinator.paths,
            "type": coordinator.kind,
            "dernier_scan": _iso(coordinator.last_scan),
        }


class LatestSensor(BibliothequeEntity, SensorEntity):
    _attr_icon = "mdi:new-box"
    _unrecorded_attributes = frozenset({"recents"})

    @property
    def native_value(self) -> str | None:
        items = self.coordinator.sorted_items()
        return items[0].title[:255] if items else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        coordinator = self.coordinator
        items = coordinator.sorted_items()
        if not items:
            return {}
        first = items[0]
        return {
            "annee": first.year,
            "ajoute_le": _iso(coordinator.added(first)),
            "fichier": display(first.path),
            "entity_picture": coordinator.poster_url(first),
            "recents": [
                {"titre": i.title, "annee": i.year, "ajoute_le": _iso(coordinator.added(i))}
                for i in items[:RECENT_COUNT]
            ],
        }
