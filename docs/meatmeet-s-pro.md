# Meatmeet S Pro · Home Assistant functional specification

[All receivers](protocol.md) · [Installation](../README.md#install) · [Ninja WP100](ninja-wp100.md)

**Target** — Meat Thermometer v0.1.0, Home Assistant Core 2026.12+, base advertising as `ME_BOX02`. This document specifies the implementation in the experimental preview. The combined integration awaits live hardware validation.

The integration connects to the **base** and exposes five internal temperature zones, ambient temperature and two independent battery readings. The base handles communication with its probe. A fresh notification proves that the base is responding. It cannot establish when the probe last sampled the food.

## Protocol credits

This implementation builds on [makerwolf’s Meatmeet S Pro ESPHome integration](https://github.com/makerwolf/Meatmeet-S-Pro-ESPhome). Its [Bluetooth protocol documentation](https://github.com/makerwolf/Meatmeet-S-Pro-ESPhome#technical-details) identified the notification and write characteristics, the 54-byte measurement frame and the offsets for all six temperature readings. We used those findings to implement the Home Assistant decoder.

We verified probe charge at byte 15 and identified the [separate station battery exchange](#86-station-battery) by comparing Bluetooth captures with readings in the Meatmeet app.

## 1. Setup and identity

| Item | Behaviour |
| --- | --- |
| Radio | Home Assistant Bluetooth must provide a connectable adapter or proxy with a free connection slot. The phone app can occupy the base connection. |
| Discovery | Match the exact local name `ME_BOX02` with `connectable: true`. Resolve the model from the reported name or advertisement local name. Show the model and address for confirmation before creating the entry. |
| Manual setup | Trim whitespace, replace hyphens with colons and uppercase the address. Require six pairs of hex digits. Look up the last advertisement and check the name and availability of a connectable BLE device. |
| Failure handling | Manual errors are `invalid_address`, `not_found`, `wrong_device` or `not_connectable`. Unsupported discovery aborts with `unsupported`. Duplicate addresses abort with `already_configured`. |
| Configuration | Entry version 1 stores `address` and `model` = `ME_BOX02`. The uppercase address is the entry unique ID. The title is `Meatmeet S Pro (EE:FF)` for an address ending in `EE:FF`. |
| Device registry | Identifier pair `(meat_thermometer, address)`. Manufacturer `Meatmeet`, model `ME_BOX02`, device name `Meatmeet`. |

Each entry owns one background task and one connection at a time. Each address has independent retry state. The integration registers only sensors. It exposes no settings for alarms, target temperatures, pairing, calibration or firmware updates.

## 2. Sensor contract

All eight sensors start unavailable. The unique ID is `<uppercase address>_<index>`. Home Assistant assigns the user-facing entity ID. All have state class `measurement` and use push updates. A changed value or availability transition triggers a state write for an attached entity. Repeated equal readings still keep the stream alive.

| Index | Sensor | Source | Native value and suggested display |
| --- | --- | --- | --- |
| 0 | Zone 1 | A6 bytes 11–12 | Temperature, °C, 2 decimals |
| 1 | Zone 2 | A6 bytes 16–17 | Temperature, °C, 2 decimals |
| 2 | Zone 3 | A6 bytes 18–19 | Temperature, °C, 2 decimals |
| 3 | Zone 4 | A6 bytes 20–21 | Temperature, °C, 2 decimals |
| 4 | Zone 5 | A6 bytes 22–23 | Temperature, °C, 2 decimals |
| 5 | Ambient | A6 byte 13 | Temperature, °C, 0 decimals |
| 6 | Station battery | 86 byte 4 | Battery, integer % |
| 7 | Probe battery | A6 byte 15 | Battery, integer % |

The zone numbers follow packet order. Physical locations along the probe have not been established. Display precision describes formatting, not sensor accuracy.

## 3. Connection and GATT sequence

All hex strings below are characteristic values. Offsets are zero-based from the first byte of the value. One notification must contain one complete frame. The decoder does not reassemble fragments.

| Alias | Characteristic UUID | Operations used |
| --- | --- | --- |
| F5A1 | `0000f5a1-0000-1000-8000-00805f9b34fb` | Subscribe to notifications and write with response |
| 0404 | `a6ed0404-d344-460a-8075-b9e8ec90d71b` | Write without response |

```mermaid
sequenceDiagram
    participant HA as Home Assistant
    participant B as ME_BOX02
    HA->>B: Connect and subscribe to F5A1
    HA->>B: F5A1 write 4D 45 06 00
    B-->>HA: GATT write acknowledgement
    HA->>B: 0404 write 01 06 02
    par Station notification
        B-->>HA: F5A1 4D 45 86 01 pp
    and Measurement stream
        B-->>HA: F5A1 4D 45 A6 32 ... (54 bytes)
    end
```

The two notification types can arrive in either order, including during a write. The GATT acknowledgement contains no battery reading. The receiver processes station replies directly, even if a measurement is already queued.

1. Resolve a connectable device by address. Pass a 15-second timeout to `BleakClient` and allow 10 seconds to subscribe to F5A1.
2. At the start of each loop, check station expiry, issue a due station query, then issue a due temperature request. Both requests are due on entry. Each write has a 5-second timeout.
3. Send `01 06 02` on 0404 when at least 3 seconds have elapsed since the previous request's loop timestamp. The cadence follows the measurement loop. The base can send several notifications between requests.
4. Wait up to 12 seconds for a measurement in a one-slot queue. Keep the first pending frame and drop subsequent measurements while the slot is occupied. A station reply never consumes that slot.
5. Dequeue the measurement, reset retry state, publish indices 0–5 and 7, and repeat. A measurement never overwrites index 6.

## 4. Notification decoding

### A6 measurement

Require **exactly 54 bytes** beginning `4D 45 A6 32`. Reject other lengths and headers without refreshing the measurement wait. No checksum, counter, identifier or status-bit validation is performed.

| Bytes | Interpretation |
| --- | --- |
| 0–3 | Required header |
| 4–10 | Ignored. In particular, byte 8 has no battery role in this decoder. |
| 11–12, 16–17, 18–19, 20–21, 22–23 | Unsigned 16-bit little-endian words. Accept 0 through 11000 inclusive and divide by 100 for °C. |
| 13 | Unsigned whole °C. Accept 1 through 249 inclusive. |
| 14 | Ignored. High-temperature encoding remains unverified. |
| 15 | Unsigned probe percentage. Accept 0 through 100 inclusive. |
| 24–53 | Ignored, including the final byte. |

Out-of-range fields make only their corresponding entities unavailable. A structurally valid frame with all fields out of range still advances the measurement loop. A docked or out-of-range probe cannot be reliably identified from the fields currently decoded.

**Synthetic 54-byte example** with five different zones, 30 °C ambient and 95% probe charge. The ignored byte at offset 8 deliberately contains `57` (87 decimal).

```text
4D 45 A6 32 01 00 00 00 57 00 00 C4 09 1E 00 5F
28 0A 8C 0A F0 0A 54 0B 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00
```

`C4 09` is `0x09C4` or 2500, so Zone 1 is 25.00 °C. Zones 2–5 are 26.00, 27.00, 28.00 and 29.00 °C. The station keeps its previous state.

### 86 station battery

Write `4D 45 06 00` to F5A1 with response. Accept a notification of **exactly five bytes** matching `4D 45 86 01 pp`, where `pp` is a single unsigned byte from 0 to 100. For example, `4D 45 86 01 4F` publishes **79%**. Ignore malformed replies and retain the previous value until expiry or session loss.

Two observed app requests returned this 79% reply. Byte 8 in the measurement was 87 and was part of a sequence also seen in an A7 device-list reply. The probe percentage independently matched 75%, 85% and 95%. These observations explain why the integration handles the two batteries separately.

## 5. Timing, loss and recovery

All scheduling uses monotonic time. The three station deadlines below are evaluated on loop iterations while the connection is open. They are independent of Home Assistant state changes.

| Event | Required action |
| --- | --- |
| Station query sent | Set retry due in 30 seconds before writing. A failed write is logged at debug level and measurement handling continues. |
| Valid station reply, including an unchanged value | Publish the percentage, schedule the next query in 300 seconds and move expiry to 660 seconds after this reply. |
| Station deadline expires | Clear only station battery. Continue requesting charge until a valid reply arrives. |
| Connectable device absent | Check again after 5 seconds. Leave the failure counter unchanged. |
| Connection, subscription or 0404 write fails, or the queue wait times out | End the session and clear all eight readings. Retry after 5, 10 and then at most 15 seconds on consecutive failures. |
| First dequeued A6 after recovery | Reset the next failure delay to 5 seconds. Restore valid fields immediately. Station charge requires its own valid reply in this session. |
| Entry unload | Cancel the entry task, close the BLE session, stop accepting callbacks and unload sensors. Do not schedule another connection. |

The 12 seconds apply to the queue wait after writes. The 15-second retry cap applies to sleep between sessions. Neither bounds total outage time. A busy adapter or connected phone can prolong an outage.

## 6. Acceptance checks

| Exercise | Expected result |
| --- | --- |
| Confirm discovery, then manually add the same address with lowercase letters and hyphens | One device, eight entities and a duplicate-entry abort |
| Deliver the example A6 and 86 frames in both orders | Same five zones, ambient 30 °C, station 79%, probe 95% |
| Send station replies ending `00`, `64`, `65` | Publish 0%, then 100%. Ignore 101% without extending expiry. |
| Replace Zone 1 with `F9 2A` (11001), ambient with `00` and probe with `FF` | Those three fields become unavailable. Other zones and station retain valid readings. |
| Continue measurements but drop battery replies | Station retry becomes due every 30 seconds. First loop at or after 660 seconds since the last valid reply clears station only. |
| Send only battery replies with no queued measurement | The 12-second measurement wait expires and triggers session recovery. |
| Fail four sessions, recover with an A6, then fail again | Sleep sequence 5, 10, 15, 15, then 5 seconds. Other receivers continue independently. |

[Setup flow](../custom_components/meat_thermometer/config_flow.py) · [Receiver](../custom_components/meat_thermometer/meatmeet.py) · [Decoder](../custom_components/meat_thermometer/meatmeet_packet.py) · [Retry policy](../custom_components/meat_thermometer/retry.py) · [Tests](../tests/test_receiver.py) · [Hardware checklist](../CONTRIBUTING.md#hardware-checklist-for-the-preview)
