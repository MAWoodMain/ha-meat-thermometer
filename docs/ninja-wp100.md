# Ninja WP100 · Home Assistant functional specification

[All receivers](protocol.md) · [Installation](../README.md#install) · [Meatmeet S Pro](meatmeet-s-pro.md)

**Target** — Meat Thermometer v0.1.0, Home Assistant Core 2026.12+, receiver advertising as `Ninja-WP100-R`. This document specifies the implementation in the experimental preview. The combined integration awaits live hardware validation.

The integration listens for Bluetooth Low Energy scan responses from the receiver. It exposes tip and ambient temperatures, a raw diagnostic byte and the time of a recent accepted packet. It never pairs, opens a GATT connection or writes a characteristic. The receiver controls communication with the probe.

## 1. Setup and identity

| Item | Behaviour |
| --- | --- |
| Radio | Home Assistant Bluetooth must be able to obtain active scan responses. Raw advertising data provides the most reliable freshness tracking. |
| Discovery | Match the exact local name `Ninja-WP100-R`. The manifest uses `connectable: false`, so a connection slot is unnecessary. Resolve the model from the reported name or advertisement local name. Prompt for confirmation with model and address. |
| Manual setup | Trim whitespace, replace hyphens with colons and uppercase the address. Require six pairs of hex digits. Look up the last advertisement and check the model. No connectability check is required. |
| Failure handling | Manual errors are `invalid_address`, `not_found` or `wrong_device`. Unsupported discovery aborts with `unsupported`. Duplicate addresses abort with `already_configured`. |
| Configuration | Entry version 1 stores `address` and `model` = `Ninja-WP100-R`. The uppercase address is the entry unique ID. The title is `Ninja WP100 (EE:FF)` for an address ending in `EE:FF`. |
| Device registry | Identifier pair `(meat_thermometer, address)`. Manufacturer `Ninja`, model `WP100-R`, device name `Ninja WP100`. |

Discovery by name is sufficient for setup. Temperatures remain unavailable until a valid payload arrives. A phone connection can interrupt broadcasts even after the phone app closes. The integration does not control phone connections or offer cooking controls.

## 2. Sensor contract

One receiver object serves four push sensors per entry. Each unique ID is `<uppercase address>_<index>`. Home Assistant assigns the user-facing entity ID. An entity joining an active entry receives the latest in-memory value. State writes occur when the published value changes.

| Index | Sensor | Native value | Before first accepted packet | After expiry |
| --- | --- | --- | --- | --- |
| 0 | Tip | Temperature, °C, state class `measurement`, 1 suggested decimal | Unavailable | Unavailable |
| 1 | Ambient | Temperature, °C, state class `measurement`, 1 suggested decimal | Unavailable | Unavailable |
| 2 | Raw byte 1 | Diagnostic, unsigned integer 0–255, no unit or state class | Unavailable | Unavailable |
| 3 | Last temperature packet | Diagnostic, timezone-aware UTC timestamp, no state class | Unknown | Retain last published timestamp |

**Battery status is unverified.** A raw value of `64` hex displays as 100. The integration assigns no percentage or battery device class. The timestamp indicates receipt by Home Assistant. The probe's own sampling time is unknown.

## 3. Scanner registration and packet selection

On entry setup, register two callbacks for the same address and a timer cleanup handler. Keep them active when sensors become unavailable.

| Registration | Purpose |
| --- | --- |
| `async_register_callback` | Request `ACTIVE` scanning with `scan_interval=60`, `scan_duration=30`, `connectable=False` and replay disabled. Handle changed manufacturer data only when `info.raw is None`. |
| `async_register_advertisement_callback` | Inspect each non-empty raw advertisement or scan response, including identical repeats, using the entry address as the filter. |

The requested window is 30 seconds per 60 seconds. Adapter scheduling, radio coverage and other Bluetooth activity can delay or skip a window. The request does not guarantee one temperature update per minute.

```mermaid
flowchart TD
    A[Address-matched event] --> B{Raw data supplied?}
    B -->|Yes| C{Current packet has matching AD element?}
    B -->|No| D{Manufacturer payload changed?}
    C -->|Yes| E{14 bytes and valid markers?}
    D -->|Yes| E
    C -->|No| F[Keep current deadline]
    D -->|No| F
    E -->|No| F
    E -->|Yes| G[Decode channels and refresh expiry]
```

### Raw path

The input is a sequence of Bluetooth advertising data (AD) elements. Start at offset zero. Each element begins with a length byte counting the bytes that follow in that element. Stop at a zero length or an element extending past the buffer. Skip unrelated complete elements.

Use the **first** element matching all three conditions below. Return its payload for validation and ignore later elements.

| Offset from element start | Bytes | Meaning |
| --- | --- | --- |
| 0 | `11` | 17 following bytes, 18 bytes including the length |
| 1 | `FF` | Manufacturer-specific data |
| 2–3 | `4F 0C` | Little-endian manufacturer identifier `0x0C4F` |
| 4–17 | 14 bytes | Payload specified below |

A name-only packet, an empty raw buffer or an unrelated manufacturer element cannot refresh the deadline. Ignore cached manufacturer data when raw data is supplied. An identical valid raw response counts as a fresh reception.

### Fallback when raw data is absent

If `info.raw is None`, look up `info.manufacturer_data[0x0C4F]` in the change callback. This value already excludes the identifier. Ignore a missing or empty value. Compare the entire byte string with the last non-empty fallback candidate, remember each changed candidate before decoding it, and submit only changed candidates.

The fallback comparison survives expiry for the lifetime of the receiver. An identical cached value cannot revive an expired entry on this path. A change in any payload byte can qualify, even if temperatures stay constant. A scanner that supplies only merged data may therefore show an outage during steady conditions. A scanner providing raw responses avoids this ambiguity.

## 4. Payload decoding

Offsets below start at the first payload byte, after the identifier. Require **exactly 14 bytes**. Reject an invalid length or marker before changing any published state or freshness deadline.

| Payload bytes | Interpretation |
| --- | --- |
| 0 | Must equal `06` |
| 1 | Publish unchanged as Raw byte 1 |
| 2–3 | Must equal `01 01` |
| 4–9 | Uninterpreted. No identifier, status or checksum validation. |
| 10–11 | Tip, unsigned 16-bit little-endian. Accept raw 1–2300 inclusive. |
| 12–13 | Ambient, unsigned 16-bit little-endian. Accept raw 1–7100 inclusive. |

The temperature encoding was inferred from independent warming tests. Each raw count represents one tenth of a degree Fahrenheit. Calculate `round((raw - 320) / 18, 2)` in °C before Home Assistant applies its display settings. Negative Celsius results are possible. The range guards are provisional decoder choices.

Evaluate the two channels independently. Zero or a value above the channel limit makes that channel unavailable. A structurally valid payload still refreshes the timer, timestamp when due and raw diagnostic even when both channels are out of range.

**Synthetic raw example** with a flags element followed by the manufacturer element.

```text
02 01 06 11 FF 4F 0C 06 64 01 01 00 00 00 00 00 00 02 03 A8 02
```

The first three bytes are skipped. The payload starts at the second `06`. Tip `02 03` gives `0x0302` = 770, or 25.00 °C. Ambient `A8 02` gives `0x02A8` = 680, or 20.00 °C. Raw byte 1 is 100. For the fallback test, supply only the final 14 bytes under manufacturer key 3151.

## 5. Freshness, expiry and recovery

Use monotonic time for deadlines and rate limiting. Use UTC wall time only for the visible timestamp. Each receiver owns its own deadline, timer, comparison state and listeners.

| Event | Behaviour |
| --- | --- |
| First accepted payload | Publish decoded fields and a UTC timestamp. Set the deadline to receipt time plus 150 seconds and schedule one timer. |
| Another accepted payload | Move the deadline to receipt time plus 150 seconds, even for unchanged raw values. Update the timestamp only if at least 15 seconds have elapsed since the last published timestamp. |
| Existing timer fires early | Compute the remaining interval against the latest deadline and schedule a replacement for that interval. Keep readings available. |
| Timer reaches the deadline | Clear tip, ambient and raw byte 1. Retain the timestamp and scanner registrations. Clear the timer handle. |
| First accepted payload after expiry | Immediately restore every valid field, refresh the timestamp and start a new timer. No retry delay, reconnection or entry reload is involved. |
| Unload or restart | Unregister both callbacks, cancel the timer and detach listeners. A new entry session starts without a restored timestamp or cached readings. |

**Timing example.** Receive a valid raw packet at second 0 and an identical one at second 10. The timestamp still shows the first reception, but the deadline moves to second 160. A name-only packet at second 100 changes nothing. At second 150 the original timer reschedules for the remaining 10 seconds. At second 160 the three live values expire. A valid raw response at second 161 restores them immediately.

## 6. Acceptance checks

| Exercise | Expected result |
| --- | --- |
| Add the same address through discovery and manual setup | One device, four entities, one pair of callback registrations and a duplicate-entry abort |
| Send the example raw packet twice, 60 seconds apart | Tip 25 °C, ambient 20 °C and raw 100. Timestamp advances and expiry moves to second 210. No redundant temperature writes. |
| Change marker `06` to `07`, truncate the element or substitute another company ID | No published change and no extension of the deadline |
| Set tip to `00 00` while retaining ambient `A8 02` | Tip unavailable, ambient 20 °C, diagnostics remain active |
| Supply only identical merged data beyond 150 seconds | Values expire. A changed valid fallback payload restores them. |
| Repeat loss and recovery five times | No growing delay or additional scanner registrations. Each valid raw payload restores reception. |
| Unload while a timer is pending | Timer cancelled, listeners detached, no further sensor updates. Other receivers remain independent. |

[Setup flow](../custom_components/meat_thermometer/config_flow.py) · [Receiver](../custom_components/meat_thermometer/ninja.py) · [Decoder](../custom_components/meat_thermometer/ninja_packet.py) · [Tests](../tests/test_receiver.py) · [Hardware checklist](../CONTRIBUTING.md#hardware-checklist-for-the-preview)
