"""ME_BOX02 layout based on makerwolf/Meatmeet-S-Pro-ESPhome."""

from struct import unpack_from


def decode(data):
    if len(data) != 54 or data[:4] != b"ME\xa6\x32":
        return None
    zones = [unpack_from("<H", data, i)[0] for i in (11, 16, 18, 20, 22)]
    values = [v / 100 if v <= 11000 else None for v in zones]
    values.append(data[13] if 0 < data[13] < 250 else None)
    # The six bytes preceding Zone 1 also occur in the device list (A7).
    # Station charge comes separately. Preserve the existing sensor order.
    values.extend((None, data[15] if data[15] <= 100 else None))
    return values


def station_percent(data):
    """Decode only a complete ME 86 response to the app's ME 06 query."""
    if len(data) == 5 and data[:4] == b"ME\x86\x01" and data[4] <= 100:
        return data[4]
    return None
