"""Configuration par l'interface : une bibliothèque = un ou plusieurs dossiers."""

from __future__ import annotations

import os
import secrets
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_IMPORT,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_KIND,
    CONF_EXCLUDE,
    CONF_PATHS,
    CONF_PLEX,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    KIND_FILMS,
    KINDS,
)
from .reprise import CONF_REPRISE, LEGACY_DOMAIN, async_set_aside, legacy_entries
from .scanner import list_folders

CONF_NAME = "name"

_INTERVAL = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=1, max=1440, step=1, unit_of_measurement="min",
        mode=selector.NumberSelectorMode.BOX,
    )
)


def _paths_selector(folders: list[str]) -> selector.SelectSelector:
    """Liste des dossiers trouvés, à cocher ; on peut aussi saisir un chemin."""
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=folders,
            multiple=True,
            custom_value=True,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


_EXCLUDE = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[], multiple=True, custom_value=True,
        mode=selector.SelectSelectorMode.DROPDOWN,
    )
)


def _names(values: list[str]) -> list[str]:
    return list(dict.fromkeys(v.strip() for v in values if v.strip()))


def _clean(paths: list[str]) -> list[str]:
    return list(dict.fromkeys(os.path.normpath(p.strip()) for p in paths if p.strip()))


async def _validate(hass: HomeAssistant, paths: list[str]) -> str | None:
    if not paths:
        return "no_path"
    for path in paths:
        if not await hass.async_add_executor_job(os.path.isdir, path):
            return "path_not_found"
    return None


class JakeoConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is None and (old := legacy_entries(self.hass)):
            # Les bibliothèques de l'ancienne intégration sont reprises d'abord.
            for entry in old:
                await self.hass.config_entries.flow.async_init(
                    DOMAIN, context={"source": SOURCE_IMPORT}, data={"entry_id": entry.entry_id}
                )
            return self.async_abort(
                reason="reprise_done",
                description_placeholders={"names": ", ".join(e.title for e in old)},
            )
        if user_input is not None:
            paths = _clean(user_input[CONF_PATHS])
            if error := await _validate(self.hass, paths):
                errors[CONF_PATHS] = error
            else:
                await self.async_set_unique_id("|".join(sorted(paths)))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip() or "Bibliothèque",
                    data={
                        CONF_KIND: user_input[CONF_KIND],
                        CONF_TOKEN: secrets.token_urlsafe(24),
                    },
                    options={
                        CONF_PATHS: paths,
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_PLEX: user_input[CONF_PLEX],
                        CONF_EXCLUDE: _names(user_input.get(CONF_EXCLUDE, [])),
                    },
                )
        folders = await self.hass.async_add_executor_job(list_folders)
        values = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=values.get(CONF_NAME, "Films")): str,
                vol.Required(
                    CONF_PATHS, default=values.get(CONF_PATHS, [])
                ): _paths_selector(folders),
                vol.Required(CONF_KIND, default=values.get(CONF_KIND, KIND_FILMS)): (
                    selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=KINDS, translation_key="kind"
                        )
                    )
                ),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=values.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _INTERVAL,
                vol.Required(CONF_PLEX, default=values.get(CONF_PLEX, True)): bool,
                vol.Optional(CONF_EXCLUDE, default=values.get(CONF_EXCLUDE, [])): _EXCLUDE,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_import(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Recrée une bibliothèque de l'ancienne intégration, puis retire l'ancienne."""
        old = self.hass.config_entries.async_get_entry(data["entry_id"])
        if old is None or old.domain != LEGACY_DOMAIN:
            return self.async_abort(reason="reprise_missing")
        await self.async_set_unique_id(old.unique_id)
        self._abort_if_unique_id_configured()
        title, kept, options = old.title, dict(old.data), dict(old.options)
        await async_set_aside(self.hass, old.entry_id)
        # L'ancienne entrée part d'abord : ses entités libèrent leurs identifiants.
        await self.hass.config_entries.async_remove(old.entry_id)
        return self.async_create_entry(
            title=title, data={**kept, CONF_REPRISE: old.entry_id}, options=options
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return JakeoOptionsFlow()


class JakeoOptionsFlow(OptionsFlow):
    """Ajouter ou retirer des dossiers, changer l'intervalle."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        options = self.config_entry.options
        if user_input is not None:
            paths = _clean(user_input[CONF_PATHS])
            if error := await _validate(self.hass, paths):
                errors[CONF_PATHS] = error
            else:
                return self.async_create_entry(
                    data={
                        CONF_PATHS: paths,
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_PLEX: user_input[CONF_PLEX],
                        CONF_EXCLUDE: _names(user_input.get(CONF_EXCLUDE, [])),
                    }
                )
        current = list(options.get(CONF_PATHS, []))
        folders = await self.hass.async_add_executor_job(list_folders)
        folders = list(dict.fromkeys(current + folders))
        values = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PATHS, default=values.get(CONF_PATHS, current)
                ): _paths_selector(folders),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=values.get(
                        CONF_SCAN_INTERVAL,
                        options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                    ),
                ): _INTERVAL,
                vol.Required(
                    CONF_PLEX, default=values.get(CONF_PLEX, options.get(CONF_PLEX, True))
                ): bool,
                vol.Optional(
                    CONF_EXCLUDE,
                    default=values.get(CONF_EXCLUDE, list(options.get(CONF_EXCLUDE, []))),
                ): _EXCLUDE,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
