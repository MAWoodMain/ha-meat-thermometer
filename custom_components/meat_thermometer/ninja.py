"""Ninja WP100 scan response sensors for Home Assistant 2026.12."""

import logging

from homeassistant.components import bluetooth
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.util import dt as dt_util

from . import DOMAIN
from .ninja_packet import current_payload, decode

LOGGER = logging.getLogger(__name__)
INTERVAL = 60
DURATION = 30
EXPIRY = 150


class NinjaValue(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_available = False

    def __init__(self, receiver, index, name):
        self.receiver = receiver
        self.index = index
        self._attr_name = name
        self._attr_unique_id = f"{receiver.address}_{index}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, receiver.address)},
            manufacturer="Ninja",
            model="WP100-R",
            name="Ninja WP100",
        )
        if index < 2:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_state_class = SensorStateClass.MEASUREMENT
            self._attr_suggested_display_precision = 1
        else:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            if index == 3:
                self._attr_device_class = SensorDeviceClass.TIMESTAMP
                self._attr_available = True

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.receiver.listeners.add(self)
        self.async_on_remove(lambda: self.receiver.listeners.discard(self))
        self.publish(self.receiver.values[self.index])

    @callback
    def publish(self, value):
        if value != self.native_value:
            self._attr_native_value = value
            self._attr_available = value is not None
            self.async_write_ha_state()


class Receiver:
    """One shared scanner registration per station, independent of sensor availability."""

    def __init__(self, hass, address):
        self.hass = hass
        self.address = address
        self.listeners = set()
        self.values = (None,) * 4
        self.timer = None
        self.last_stamp = -float("inf")
        self.deadline = 0

    def start(self, entry):
        entry.async_on_unload(
            bluetooth.async_register_callback(
                self.hass,
                self.changed,
                {"address": self.address, "connectable": False},
                bluetooth.BluetoothScanningMode.ACTIVE,
                scan_interval=INTERVAL,
                scan_duration=DURATION,
                replay=bluetooth.BluetoothCallbackReplay.DISABLED,
            )
        )
        entry.async_on_unload(
            bluetooth.async_register_advertisement_callback(
                self.hass, self.packet, self.address
            )
        )
        entry.async_on_unload(self.cancel)

    @callback
    def changed(self, info, change):
        # Backends without raw packets can supply merged, stale data.
        # On these, accept only manufacturer payload transitions.
        if info.raw is None:
            raw = info.manufacturer_data.get(0x0C4F)
            if raw and raw != getattr(self, "_previous", None):
                self._previous = raw
                self.accept(raw)

    @callback
    def packet(self, info):
        if info.raw:
            raw = current_payload(info.raw)
            if raw:
                self.accept(raw)

    @callback
    def accept(self, raw):
        temps = decode(raw)
        if temps is None:
            return
        now = self.hass.loop.time()
        stamp = self.values[3]
        # Limit diagnostic history writes while still refreshing expiry on every sample.
        if now - self.last_stamp >= 15 or self.timer is None:
            stamp = dt_util.utcnow()
            self.last_stamp = now
        self.deadline = now + EXPIRY
        if self.timer is None:
            self.timer = self.hass.loop.call_later(EXPIRY, self.expire)
            LOGGER.debug("Receiving WP100 temperature packets")
        self.update((*temps, raw[1], stamp))

    @callback
    def cancel(self):
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None

    @callback
    def expire(self):
        remaining = self.deadline - self.hass.loop.time()
        if remaining > 0:
            self.timer = self.hass.loop.call_later(remaining, self.expire)
            return
        self.timer = None
        LOGGER.debug("No valid WP100 temperature packet for %s seconds", EXPIRY)
        self.update((None, None, None, self.values[3]))

    @callback
    def update(self, values):
        self.values = values
        for entity in self.listeners:
            entity.publish(values[entity.index])


async def async_setup_entry(hass, entry, async_add_entities):
    receiver = Receiver(hass, entry.data["address"])
    receiver.start(entry)
    names = ("Tip", "Ambient", "Raw byte 1", "Last temperature packet")
    async_add_entities([NinjaValue(receiver, i, name) for i, name in enumerate(names)])
