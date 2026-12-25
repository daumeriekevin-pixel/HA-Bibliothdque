"""Base commune des entités."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BibliothequeCoordinator


class BibliothequeEntity(CoordinatorEntity[BibliothequeCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: BibliothequeCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Bibliothèque",
            model=", ".join(coordinator.paths),
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        # « Indisponible » tant que le premier scan n'est pas terminé.
        return super().available and self.coordinator.last_scan is not None
