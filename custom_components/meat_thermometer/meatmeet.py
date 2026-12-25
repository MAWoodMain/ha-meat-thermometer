"""Receive ME_BOX02 notifications through Home Assistant Bluetooth."""

import asyncio
import logging

from bleak import BleakClient
from homeassistant.components import bluetooth
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.helpers.device_registry import DeviceInfo

from . import DOMAIN
from .retry import Retry
from .meatmeet_packet import decode, station_percent

_LOGGER = logging.getLogger(__name__)
NOTIFY = "0000f5a1-0000-1000-8000-00805f9b34fb"
WRITE = "a6ed0404-d344-460a-8075-b9e8ec90d71b"
BATTERY_QUERY = bytes.fromhex("4d450600")
STATION = 6
NAMES = (
    "Zone 1",
    "Zone 2",
    "Zone 3",
    "Zone 4",
    "Zone 5",
    "Ambient",
    "Station battery",
    "Probe battery",
)


class Reading(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_available = False
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, address, index, name):
        self._attr_name = name
        self._attr_unique_id = f"{address}_{index}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            manufacturer="Meatmeet",
            model="ME_BOX02",
            name="Meatmeet",
        )
        if index < 6:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_suggested_display_precision = 2 if index < 5 else 0
        else:
            self._attr_device_class = SensorDeviceClass.BATTERY
            self._attr_native_unit_of_measurement = PERCENTAGE

    def publish(self, value):
        if self.native_value != value:
            self._attr_native_value = value
            self._attr_available = value is not None
            if self.hass and self.entity_id:
                self.async_write_ha_state()


async def stream(client, station):
    """Keep station responses independent of the temperature queue and watchdog."""
    queue = asyncio.Queue(maxsize=1)
    clock = asyncio.get_running_loop().time
    next_query = last_request = -float("inf")
    expires = float("inf")
    listening = True

    def update(_, data):
        nonlocal next_query, expires
        if not listening:
            return
        pct = station_percent(data)
        if pct is not None:
            station.publish(pct)
            next_query = clock() + 300
            expires = clock() + 660
            return
        values = decode(data)
        if values is not None and not queue.full():
            queue.put_nowait(values)

    try:
        async with asyncio.timeout(10):
            await client.start_notify(NOTIFY, update)
        while True:
            now = clock()
            if now >= expires:
                station.publish(None)
                expires = float("inf")
            if now >= next_query:
                next_query = now + 30
                try:
                    # The app writes to the same characteristic it subscribes to.
                    async with asyncio.timeout(5):
                        await client.write_gatt_char(
                            NOTIFY, BATTERY_QUERY, response=True
                        )
                except Exception as err:
                    _LOGGER.debug("Station battery request failed: %r", err)
            if now - last_request >= 3:
                async with asyncio.timeout(5):
                    await client.write_gatt_char(
                        WRITE, bytes.fromhex("010602"), response=False
                    )
                last_request = now
            yield await asyncio.wait_for(queue.get(), timeout=12)
    finally:
        listening = False


async def receive(hass, address, sensors):
    retry = Retry()
    while True:
        try:
            device = bluetooth.async_ble_device_from_address(
                hass, address, connectable=True
            )
            if device is None:
                await asyncio.sleep(5)
                continue
            async with BleakClient(device, timeout=15) as client:
                async for readings in stream(client, sensors[STATION]):
                    retry.online()
                    for index, value in enumerate(readings):
                        if index != STATION:
                            sensors[index].publish(value)
        except Exception as err:
            _LOGGER.debug("Meatmeet Bluetooth session ended: %r", err)
        finally:
            for sensor in sensors:
                sensor.publish(None)
        await asyncio.sleep(retry.failed())


async def async_setup_entry(hass, entry, async_add_entities):
    address = entry.data["address"]
    sensors = [Reading(address, i, name) for i, name in enumerate(NAMES)]
    async_add_entities(sensors)
    entry.async_create_background_task(
        hass, receive(hass, address, sensors), "meatmeet_ble"
    )
