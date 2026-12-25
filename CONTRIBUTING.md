# Contributing

Start with the [Meatmeet S Pro](docs/meatmeet-s-pro.md) or [Ninja WP100](docs/ninja-wp100.md) functional specification. Please describe the model and firmware, Home Assistant version, Bluetooth adapter or proxy, expected reading and observed result. A short redacted payload with a matching app reading is particularly useful. Keep addresses, account information, screenshots of other devices and full phone logs private.

## Reproduce the checks

Use Python 3.14 and a virtual environment. These commands run from the repository root.

```sh
python3.14 -m venv .venv
. .venv/bin/activate
python -m pip install homeassistant==2026.12.3 bleak==3.0.2 ruff
python -m unittest discover -s tests -v
ruff check custom_components tests
ruff format --check custom_components tests
```

The receiver tests use Home Assistant's sensor classes with simulated Bluetooth callbacks. The smaller protocol suite works without Home Assistant using `python -m unittest discover -s tests -p test_protocol.py`.

## Add a model

1. Confirm the advertised name, whether a connection is needed and which fields change when each sensor warms. Record several known values.
2. Write a small packet decoder and synthetic tests for valid, truncated and out-of-range samples. Include a test for legitimate zero battery levels.
3. Register the name in `models.py` and the Bluetooth matcher in `manifest.json`. Keep matches narrow to avoid prompting owners of unrelated devices.
4. Add a receiver module and register it in `sensor.RECEIVERS`. Keep timers and tasks local to each config entry. Test disconnect, reload, identical readings and duplicate discovery.
5. Add a standalone specification to the [receiver index](docs/protocol.md) and update the support table. Include a synthetic packet, expected entity values, timeout behaviour and acceptance checks. Mark unverified fields as diagnostics.

## Hardware checklist for the preview

- Install on a test instance with Bluetooth enabled. Check discovery and manual setup independently. Confirm the same receiver cannot be added twice.
- Run both receivers side by side. Confirm the Meatmeet base and probe charge against the app, disconnecting Home Assistant first if necessary. Verify another base query after five minutes.
- Warm each Ninja sensor separately and confirm the expected channel changes. Hold the temperature steady and check that the packet timestamp advances.
- Interrupt reception of one device. Verify the other still updates. Restore reception and verify automatic recovery.
- Reload each entry and restart the test instance. Check that entity IDs remain stable within this integration and no duplicate receivers are running.
