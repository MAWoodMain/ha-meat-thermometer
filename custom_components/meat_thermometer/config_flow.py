"""Discover receivers or add one from the Bluetooth advertisement monitor."""

import re
import probatio
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS, CONF_MODEL
from . import DOMAIN
from .models import MEATMEET, MODELS, identify


class ThermometerFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One config entry per physical base."""

    VERSION = 1

    async def async_step_bluetooth(self, discovery_info):
        model = identify(discovery_info)
        if not model:
            return self.async_abort(reason="unsupported")
        self.address = discovery_info.address.upper()
        self.model = model
        await self.async_set_unique_id(self.address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = self._labels()
        return await self.async_step_bluetooth_confirm()

    def _labels(self):
        return {"model": MODELS[self.model], "address": self.address}

    async def async_step_bluetooth_confirm(self, user_input=None):
        if user_input is not None:
            return self._create(self.address, self.model)
        return self.async_show_form(
            step_id="bluetooth_confirm", description_placeholders=self._labels()
        )

    def _create(self, address, model):
        return self.async_create_entry(
            title=f"{MODELS[model]} ({address[-5:]})",
            data={CONF_ADDRESS: address, CONF_MODEL: model},
        )

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().replace("-", ":").upper()
            if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                info = bluetooth.async_last_service_info(
                    self.hass, address, connectable=False
                )
                model = identify(info) if info else None
                if not info:
                    errors["base"] = "not_found"
                elif not model:
                    errors["base"] = "wrong_device"
                elif model == MEATMEET and not bluetooth.async_ble_device_from_address(
                    self.hass, address, connectable=True
                ):
                    errors["base"] = "not_connectable"
                else:
                    await self.async_set_unique_id(address, raise_on_progress=False)
                    self._abort_if_unique_id_configured()
                    return self._create(address, model)
        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema({probatio.Required(CONF_ADDRESS): str}),
            errors=errors,
        )
