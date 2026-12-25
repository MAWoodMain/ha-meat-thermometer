"""Load only the receiver chosen for this config entry."""

from . import meatmeet, ninja
from .models import MEATMEET, NINJA

RECEIVERS = {MEATMEET: meatmeet, NINJA: ninja}


async def async_setup_entry(hass, entry, async_add_entities):
    """Create sensors for one independently unloadable BLE receiver."""
    await RECEIVERS[entry.data["model"]].async_setup_entry(
        hass, entry, async_add_entities
    )
