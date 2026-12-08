from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import TransitDataAuthError, TransitDataClient, TransitDataError
from .const import (
    CONF_MODE,
    CONF_NETWORK,
    CONF_SCAN_INTERVAL,
    CONF_STATION,
    CONF_STATION_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
)

CONF_QUERY = "query"


class TransitDataConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._countries: list[dict[str, Any]] = []
        self._stations: list[dict[str, Any]] = []

    def _client(self) -> TransitDataClient:
        return TransitDataClient(async_get_clientsession(self.hass), self._data[CONF_API_KEY])

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data[CONF_API_KEY] = user_input[CONF_API_KEY].strip()
            try:
                self._countries = await self._client().countries()
            except TransitDataError:
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_network()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )

    async def async_step_network(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data[CONF_NETWORK] = user_input[CONF_NETWORK]
            return await self.async_step_search()
        options = [c["code"] for c in self._countries if "search" in c.get("endpoints", [])]
        return self.async_show_form(
            step_id="network",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NETWORK): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_search(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        country = next(c for c in self._countries if c["code"] == self._data[CONF_NETWORK])
        modes = country.get("modes", ["train"])
        if user_input is not None:
            self._data[CONF_MODE] = user_input[CONF_MODE]
            try:
                self._stations = await self._client().search(
                    self._data[CONF_NETWORK], user_input[CONF_MODE], user_input[CONF_QUERY]
                )
            except TransitDataAuthError:
                errors["base"] = "invalid_auth"
            except TransitDataError:
                errors["base"] = "cannot_connect"
            else:
                if self._stations:
                    return await self.async_step_station()
                errors["base"] = "no_stations"
        return self.async_show_form(
            step_id="search",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MODE, default=modes[0]): SelectSelector(
                        SelectSelectorConfig(options=modes, mode=SelectSelectorMode.DROPDOWN)
                    ),
                    vol.Required(CONF_QUERY): str,
                }
            ),
            errors=errors,
        )

    async def async_step_station(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            station = next(s for s in self._stations if str(s["id"]) == user_input[CONF_STATION])
            self._data[CONF_STATION] = str(station["id"])
            self._data[CONF_STATION_NAME] = station.get("name") or str(station["id"])
            unique = f"{self._data[CONF_NETWORK]}_{self._data[CONF_MODE]}_{self._data[CONF_STATION]}"
            await self.async_set_unique_id(unique)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=self._data[CONF_STATION_NAME], data=self._data)

        options = [
            {"value": str(s["id"]), "label": f"{s.get('name', s['id'])} ({s['id']})"}
            for s in self._stations[:50]
        ]
        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
                    )
                }
            ),
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            client = TransitDataClient(async_get_clientsession(self.hass), user_input[CONF_API_KEY].strip())
            try:
                await client.departures(entry.data[CONF_NETWORK], entry.data[CONF_MODE], entry.data[CONF_STATION])
            except TransitDataAuthError:
                errors["base"] = "invalid_auth"
            except TransitDataError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY].strip()}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        return TransitDataOptionsFlow()


class TransitDataOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                        vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL)
                    )
                }
            ),
        )
