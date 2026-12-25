# Bluetooth receiver specifications

Choose the name you see in Home Assistant's Bluetooth advertisement monitor. Each specification describes the complete v0.1.0 integration behaviour for that model, including setup, sensor identity, wire format, examples, recovery and acceptance checks.

## Meatmeet S Pro · ME_BOX02

[Read the Meatmeet S Pro specification](meatmeet-s-pro.md)

The base requires a Bluetooth connection. It provides five temperature zones, ambient temperature and separate probe and station charge readings. See the [GATT sequence](meatmeet-s-pro.md#3-connection-and-gatt-sequence), [battery reply](meatmeet-s-pro.md#86-station-battery) and [recovery rules](meatmeet-s-pro.md#5-timing-loss-and-recovery).

## Ninja WP100 · Ninja-WP100-R

[Read the Ninja WP100 specification](ninja-wp100.md)

Active scanning obtains the tip and ambient temperatures. See [packet selection](ninja-wp100.md#3-scanner-registration-and-packet-selection), [payload decoding](ninja-wp100.md#4-payload-decoding) and [freshness rules](ninja-wp100.md#5-freshness-expiry-and-recovery). The raw diagnostic byte has no confirmed battery meaning.

## Using both together

Each Bluetooth address has a separate configuration entry. Both receivers share Home Assistant's Bluetooth resources. A Meatmeet connection attempt can coincide with a delayed Ninja scan. Neither receiver clears the other's state or controls its retry policy.

[Installation and troubleshooting](../README.md) · [Example dashboard](dashboard.md) · [Hardware checklist](../CONTRIBUTING.md#hardware-checklist-for-the-preview)
