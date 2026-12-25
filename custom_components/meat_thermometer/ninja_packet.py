"""Experimental decoder for the WP100-R scan response, company 0x0C4F."""

from struct import unpack_from


def decode(data):
    if len(data) != 14 or data[0] != 6 or data[2:4] != b"\x01\x01":
        return None
    # Inferred from the independent warming tests. Range limits are tentative.
    tip, ambient = unpack_from("<HH", data, 10)
    return tuple(
        round((v - 320) / 18, 2) if 0 < v <= limit else None
        for v, limit in ((tip, 2300), (ambient, 7100))
    )


def current_payload(packet):
    """Read only this packet. HA's manufacturer_data also retains older scan responses."""
    pos = 0
    while pos < len(packet):
        size = packet[pos]
        end = pos + size + 1
        if not size or end > len(packet):
            break
        if size == 17 and packet[pos + 1 : pos + 4] == b"\xff\x4f\x0c":
            return packet[pos + 4 : end]
        pos = end
    return None
