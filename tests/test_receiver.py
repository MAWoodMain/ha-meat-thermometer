"""Run the receiver against a simulated GATT client."""

import asyncio
import sys
import types
import unittest
from unittest.mock import MagicMock, patch
from homeassistant import core  # noqa: F401  # Initialise Home Assistant before importing platforms.
from homeassistant.components import sensor  # noqa: F401
from test_protocol import sample

# Avoid loading host-specific USB drivers in the unit test process.
with patch.dict(
    sys.modules, {"homeassistant.components.bluetooth": types.ModuleType("bluetooth")}
):
    from custom_components.meat_thermometer import (
        meatmeet as platform,
        ninja,
        sensor as integration,
    )
    from custom_components.meat_thermometer.config_flow import ThermometerFlow


class Client:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def start_notify(self, uuid, cb):
        self.cb = cb

    async def write_gatt_char(self, uuid, payload, response):
        if uuid == platform.NOTIFY:
            assert response and payload == bytes.fromhex("4d450600")
            self.cb(None, sample())
            self.cb(None, bytes.fromhex("4d4586014f"))
            self.ready.set()
        else:
            assert not response and payload == bytes.fromhex("010602")


class Receiver(unittest.IsolatedAsyncioTestCase):
    async def test_stream(self):
        client = Client()
        client.ready = asyncio.Event()
        entities = [
            platform.Reading("test", i, name) for i, name in enumerate(platform.NAMES)
        ]
        with (
            patch.object(
                platform.bluetooth,
                "async_ble_device_from_address",
                create=True,
                return_value=object(),
            ),
            patch.object(platform, "BleakClient", return_value=client),
        ):
            task = asyncio.create_task(platform.receive(None, "test", entities))
            try:
                await asyncio.wait_for(client.ready.wait(), 1)
                await asyncio.sleep(0.02)
                self.assertEqual(
                    [e.native_value for e in entities], [25] * 6 + [79, 95]
                )
                client.cb(None, bytes.fromhex("4d45860100"))
                self.assertEqual(entities[6].native_value, 0)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            client.cb(None, bytes.fromhex("4d4586014f"))
            self.assertFalse(any(e.available for e in entities))

    async def test_flow(self):
        flow = ThermometerFlow()
        flow.hass = MagicMock()
        flow.context = {}
        result = await flow.async_step_user({"address": "bad"})
        self.assertEqual(result["errors"], {"address": "invalid_address"})
        with patch.object(
            platform.bluetooth,
            "async_last_service_info",
            create=True,
            return_value=None,
        ):
            result = await flow.async_step_user({"address": "aa-bb-cc-dd-ee-ff"})
            self.assertEqual(result["errors"], {"base": "not_found"})

    async def test_discovery_and_manual(self):
        from unittest.mock import AsyncMock

        for manual in (True, False):
            flow = ThermometerFlow()
            flow.hass = MagicMock()
            flow.context = {}
            flow.async_set_unique_id = AsyncMock()
            flow._abort_if_unique_id_configured = MagicMock()
            info = types.SimpleNamespace(
                address="AA:BB:CC:DD:EE:FF", name="Ninja-WP100-R"
            )
            if manual:
                with patch.object(
                    platform.bluetooth,
                    "async_last_service_info",
                    create=True,
                    return_value=info,
                ):
                    result = await flow.async_step_user(
                        {"address": "aa-bb-cc-dd-ee-ff"}
                    )
            else:
                first = await flow.async_step_bluetooth(info)
                self.assertEqual(first["step_id"], "bluetooth_confirm")
                result = await flow.async_step_bluetooth_confirm({})
            self.assertEqual(result["data"]["address"], info.address)
            flow._abort_if_unique_id_configured.assert_called_once()

    async def test_ninja(self):
        bt = ninja.bluetooth
        loop = MagicMock()
        hass = types.SimpleNamespace(loop=loop)
        loop.time.return_value = 0
        bt.async_register_callback = MagicMock()
        bt.async_register_advertisement_callback = MagicMock()
        bt.BluetoothScanningMode = bt.BluetoothCallbackReplay = MagicMock()
        entry = MagicMock()
        entry.data = {"model": "Ninja-WP100-R", "address": "AA:BB:CC:DD:EE:FF"}
        sensors = []
        await integration.async_setup_entry(hass, entry, sensors.extend)
        r = sensors[0].receiver
        assert isinstance(r, ninja.Receiver)
        assert len(sensors) == 4
        for s in sensors:
            s.hass = hass
            s.async_write_ha_state = MagicMock()
            r.listeners.add(s)
        assert bt.async_register_callback.call_args.kwargs["scan_interval"] == 60
        assert bt.async_register_callback.call_args.kwargs["scan_duration"] == 30

        def send(raw):
            r.packet(types.SimpleNamespace(raw=b"\x02\x01\x06\x11\xff\x4f\x0c" + raw))

        raw = bytes.fromhex("06 64 01 01 00 00 00 00 00 00 02 03 a8 02")
        send(raw)
        assert [x.native_value for x in sensors[:3]] == [25, 20, 100]
        name = types.SimpleNamespace(
            raw=b"\x02\x01\x06\x0e\x09Ninja-WP100-R", manufacturer_data={3151: raw}
        )
        count = sensors[0].async_write_ha_state.call_count
        for t in (60, 120, 180, 240, 360, 480, 600):
            loop.time.return_value = t
            send(raw)
            r.expire()
            assert r.deadline == t + 150
            assert sensors[0].available
        assert sensors[0].async_write_ha_state.call_count == count
        loop.time.return_value = 749
        r.packet(name)
        r.changed(name, None)
        send(raw[:7])
        send(bytes(14))
        assert r.deadline == 750
        loop.time.return_value = 750
        r.expire()
        assert [s.available for s in sensors] == [False, False, False, True]
        for i in range(5):
            loop.time.return_value += 500
            send(raw)
            assert all(s.available for s in sensors)
            loop.time.return_value += 151
            r.expire()
        assert (
            bt.async_register_callback.call_count
            == bt.async_register_advertisement_callback.call_count
            == 1
        )
        send(raw)
        r.cancel()
        assert r.timer is None

    async def test_base_not_connectable(self):
        flow = ThermometerFlow()
        flow.hass = MagicMock()
        flow.context = {}
        info = types.SimpleNamespace(name="ME_BOX02")
        with (
            patch.object(
                platform.bluetooth,
                "async_last_service_info",
                create=True,
                return_value=info,
            ),
            patch.object(
                platform.bluetooth,
                "async_ble_device_from_address",
                create=True,
                return_value=None,
            ),
        ):
            result = await flow.async_step_user({"address": "aa:bb:cc:dd:ee:ff"})
            self.assertEqual(result["errors"], {"base": "not_connectable"})

    async def test_independent_receivers(self):
        entry = MagicMock()
        entry.data = {"model": "ME_BOX02", "address": "AA:BB:CC:DD:EE:FF"}
        entities = []
        await integration.async_setup_entry(MagicMock(), entry, entities.extend)
        routine = entry.async_create_background_task.call_args.args[1]
        routine.close()
        self.assertEqual(len(entities), 8)
        self.assertEqual(entities[6].unique_id, "AA:BB:CC:DD:EE:FF_6")
        self.assertEqual(set(integration.RECEIVERS), {"Ninja-WP100-R", "ME_BOX02"})

    async def test_battery_failure_keeps_temperature(self):
        class MissingBattery(Client):
            async def write_gatt_char(self, uuid, payload, response):
                if uuid == platform.NOTIFY:
                    raise TimeoutError
                self.cb(None, sample())

        station = MagicMock()
        stream = platform.stream(MissingBattery(), station)
        try:
            self.assertEqual((await asyncio.wait_for(anext(stream), 1))[7], 95)
            station.publish.assert_not_called()
        finally:
            await stream.aclose()
