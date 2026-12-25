"""Synthetic protocol fixtures. No device-specific captures are required."""

import unittest
from custom_components.meat_thermometer.meatmeet_packet import decode, station_percent
from custom_components.meat_thermometer.retry import Retry


def sample():
    data = bytearray(54)
    data[:4] = bytes.fromhex("4d45a632")
    data[8] = 87
    data[11:24] = bytes.fromhex("c40919005fc409c409c409c409")
    return data


class Protocol(unittest.TestCase):
    def test_measurement(self):
        data = sample()
        self.assertEqual(decode(data), [25] * 6 + [None, 95])
        data[8] = 12
        self.assertIsNone(decode(data)[6])
        self.assertIsNone(station_percent(data))
        data[11:24] = bytes([255]) * 13
        self.assertEqual(decode(data), [None] * 8)
        self.assertIsNone(decode(data[:-1]))
        self.assertIsNone(decode(bytes(54)))

    def test_station(self):
        for n in (0, 1, 79, 100, 101, 255):
            f = bytes.fromhex("4d458601") + bytes([n])
            self.assertEqual(station_percent(f), n if n <= 100 else None)
            for broken in (f[:-1], f + b"0", b"ME\x87\x01" + bytes([n])):
                self.assertIsNone(station_percent(broken))
            self.assertIsNone(decode(f))

    def test_retry(self):
        retry = Retry()
        for _ in range(5):
            self.assertEqual(
                [retry.failed() for _ in range(6)], [5, 10, 15, 15, 15, 15]
            )
            retry.online()
