<img src="custom_components/meat_thermometer/brand/icon.png" align="right" width="88" alt="">

# Meat Thermometer for Home Assistant

Follow a cook from Home Assistant using a **Meatmeet S Pro** or **Ninja WP100**. Put the probe and ambient temperatures on the same history chart, or compare all five Meatmeet zones to see how evenly the food is warming. Everything runs locally over Bluetooth.

**Experimental preview · v0.1.0**

Tested offline with recorded packets and simulated Bluetooth sessions. The combined integration still needs a live installation test. Use a separate thermometer to check food temperatures. A receiver can repeat an old measurement.

[Install with HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=MAWoodMain&repository=ha-meat-thermometer&category=integration) · [Setup](#connect-a-thermometer) · [Dashboard example](docs/dashboard.md) · [Functional specifications](docs/protocol.md) · [Report a problem](https://github.com/MAWoodMain/ha-meat-thermometer/issues/new)

## Supported receivers

| Model | Bluetooth name | Readings | Bluetooth requirement |
| --- | --- | --- | --- |
| [Meatmeet S Pro](docs/meatmeet-s-pro.md) | `ME_BOX02` | Zones 1–5, ambient, station battery, probe battery | One active connection to the base |
| [Ninja WP100](docs/ninja-wp100.md) | `Ninja-WP100-R` | Tip, ambient, last temperature packet and raw byte 1 | Active scanning to receive scan responses |

Each receiver has its own entry. You can use both at once. Other models need a verified decoder. The Ninja raw value is **unconfirmed** and has no percentage unit.

## Install

Use **Home Assistant Core 2026.12.0 or newer** and configure [Bluetooth](https://www.home-assistant.io/integrations/bluetooth/). The preview targets the Bluetooth APIs in this release. A local adapter is the simplest starting point. Proxy support depends on the ability to connect or obtain full scan responses.

### HACS custom repository

1. In HACS, open the three-dot menu and select **Custom repositories**.
2. Paste `https://github.com/MAWoodMain/ha-meat-thermometer`, choose **Integration**, then **Add**.
3. Find **Meat Thermometer** in HACS, select **Download** and restart Home Assistant.
4. Continue with [Connect a thermometer](#connect-a-thermometer).

See the [HACS custom repository guide](https://www.hacs.xyz/docs/faq/custom_repositories/) if the menu differs. This project is distributed as a custom repository.

### Manual install

Download the [repository ZIP](https://github.com/MAWoodMain/ha-meat-thermometer/archive/refs/heads/main.zip), extract it and copy the entire `custom_components/meat_thermometer` folder into your Home Assistant configuration. Check that the resulting path is `/config/custom_components/meat_thermometer/manifest.json`. Restart Home Assistant.

> **Upgrading from standalone prototypes?** Back up first. Disable the old entry for the receiver before testing the combined integration. It uses a new domain and creates new entities. Check dashboards and automations before removing the old entry. To revert, disable the new entry and re-enable the old one.

## Connect a thermometer

1. Wake the receiver, remove the probe from its holder and keep both near the Bluetooth adapter during setup. Disconnect the manufacturer's app. If necessary, temporarily turn off Bluetooth in the phone's settings.
2. Open **Settings → Devices & services**. Confirm the discovered receiver by its name and Bluetooth address.
3. If it isn't listed, find its address in the Bluetooth advertisement monitor. Choose **Add integration → Meat Thermometer** and enter that address. Manual setup also requires a recent advertisement.
4. Open the device and check that temperatures respond to a small change. For the Ninja, allow two or three scan windows and check **Last temperature packet**.
5. Repeat for each additional base. No YAML or account is required.

## When readings stop

| Symptom | What to check |
| --- | --- |
| The phone app cannot connect | Temporarily disable the Meatmeet entry to free the base, then enable it again after using the app. |
| Ninja disappears after opening the app | Disconnect the phone completely. Some phones keep Bluetooth active after closing the app. |
| Ninja appears by name but temperatures are unavailable | The name alone contains no temperatures. Check active scanning, range and the packet timestamp. Try a local adapter if a proxy omits raw scan responses. |
| Meatmeet battery is unavailable while zones update | The station sends its charge separately. A missing reply is retried. Probe charge comes from the regular temperature packet. |
| A temperature stays fixed | Check probe power and the path between probe and receiver. A fresh base packet alone cannot verify a fresh probe measurement. |
| The entry is missing after installation | Check the folder path, restart Core and search the logs for `meat_thermometer`. |

## Help improve support

Read the [contributor guide](CONTRIBUTING.md) for test commands and guidance on adding a receiver. Please keep Bluetooth addresses, raw phone reports and household details out of public issues.

## Credits

Our Meatmeet S Pro support builds on [makerwolf](https://github.com/makerwolf)'s original [Meatmeet S Pro ESPHome integration](https://github.com/makerwolf/Meatmeet-S-Pro-ESPhome). Thank you, makerwolf, for reverse-engineering the Bluetooth protocol and documenting how to read all five probe zones and the ambient temperature.

We used that work as the starting point for the Home Assistant receiver. Our [Meatmeet specification](docs/meatmeet-s-pro.md#86-station-battery) explains how we later verified the separate station and probe battery readings.

This independent community project is unaffiliated with the manufacturers.

[MIT licence](LICENSE)
