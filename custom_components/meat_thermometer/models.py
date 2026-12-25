"""Identify supported receivers by the local name advertised over Bluetooth."""

MEATMEET = "ME_BOX02"
NINJA = "Ninja-WP100-R"
MODELS = {MEATMEET: "Meatmeet S Pro", NINJA: "Ninja WP100"}


def identify(info):
    for name in (
        info.name,
        getattr(getattr(info, "advertisement", None), "local_name", None),
    ):
        if name in MODELS:
            return name
    return None
