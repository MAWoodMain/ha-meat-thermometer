# Bluetooth field notes

These observations apply to the two named receivers. Byte offsets start at zero. All examples omit device identifiers. Please check a new firmware version against its own app before assuming the same layout.

## Meatmeet S Pro · ME_BOX02

The base exposes a GATT characteristic `0000f5a1-0000-1000-8000-00805f9b34fb`. Subscribe to notifications before sending the battery query. The existing temperature request is `01 06 02` on `a6ed0404-d344-460a-8075-b9e8ec90d71b` without a response, at most every three seconds while streaming.

### Why the two battery readings differ

| Direction on F5A1 | Bytes | Interpretation |
| --- | --- | --- |
| Write with response | `4D 45 06 00` | Ask the base for its own charge |
| Notification | `4D 45 86 01 4F` | One byte follows. Hexadecimal 4F is decimal 79, so the base reports 79% |

Two app queries returned the same result. Offset 8 in the temperature frame stayed at 87 and also appeared inside a six-byte sequence in an A7 device list. It is unsuitable as a station percentage. The integration accepts only a five-byte battery reply with the expected header and a value from 0 to 100.

The receiver queries on connection and approximately every five minutes after a valid reply. It retries a missing reply after 30 seconds while measurements continue. If there is no valid reply for 11 minutes, the old station reading expires. A battery notification cannot reset the temperature watchdog.

### Temperature frame

A complete measurement is 54 bytes starting with `4D 45 A6 32`.

| Offset | Meaning | Conversion |
| --- | --- | --- |
| 11, 16, 18, 20, 22 | Zones 1 through 5 | Each is an unsigned little-endian 16-bit value in hundredths of a degree Celsius |
| 13 | Ambient | Whole degrees Celsius, conservatively limited to 1–249 |
| 15 | Probe charge | Whole percent, checked at 75, 85 and 95 |

The upper ambient range and possible use of byte 14 are unverified. The parser does not claim coverage of the full rated range. A base may continue reporting stored probe values, including when the probe is docked.

### Recovery

The receiver waits up to 12 seconds for a valid measurement when reading the queue. On session loss it clears the sensor values. Consecutive failed sessions have delays of 5, 10 and then 15 seconds. A valid measurement resets the delay. If Home Assistant cannot see a connectable device, it checks again in five seconds. Connection attempts and Bluetooth stack timeouts add to these delays.

## Ninja WP100 · Ninja-WP100-R

Home Assistant requests active scans to receive scan responses. The integration never opens a GATT connection to the Ninja. A name-only advertisement can arrive between measurements.

The manufacturer identifier is `0x0C4F`. The following 14-byte payload begins with `06` and contains `01 01` at offsets 2–3. Offsets exclude the manufacturer identifier.

| Offset | Meaning | Conversion |
| --- | --- | --- |
| 1 | Unidentified diagnostic | Raw byte. Battery interpretation remains unconfirmed |
| 10 | Tip | Unsigned little-endian 16-bit value in tenths of a degree Fahrenheit |
| 12 | Ambient | Same encoding as tip |

The conversion is `°C = (raw − 320) / 18`. For example, `02 03` gives 770, or 25 °C. Warming the two ends separately helped establish the channel order. The decoder uses tentative range guards.

Home Assistant receives a request for 30 seconds of active scanning every 60 seconds. The adapter scheduler may defer a window. Every valid raw packet refreshes a 150-second expiry timer, even if the values are unchanged. Temperature and raw diagnostic entities become unavailable after expiry. The last packet timestamp remains visible during the outage. The first valid packet restores availability without a reconnect delay.

Some scanners provide only merged advertisement data. With those scanners the integration accepts changed payloads only, so a steady temperature may expire. This avoids making old manufacturer data look fresh each time the name is seen.
