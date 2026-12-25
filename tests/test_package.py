import json
from pathlib import Path
import unittest
from custom_components.meat_thermometer.models import MODELS


class Packaging(unittest.TestCase):
    def test_metadata(self):
        directory = (
            Path(__file__).resolve().parents[1]
            / "custom_components"
            / "meat_thermometer"
        )
        manifest = json.loads((directory / "manifest.json").read_text())
        self.assertEqual(directory.name, manifest["domain"])
        self.assertEqual(
            {row["local_name"] for row in manifest["bluetooth"]}, set(MODELS)
        )
        self.assertEqual(
            json.loads((directory / "strings.json").read_text()),
            json.loads((directory / "translations/en.json").read_text()),
        )
        self.assertEqual(
            manifest["name"],
            json.loads((directory.parents[1] / "hacs.json").read_text())["name"],
        )
        self.assertTrue(
            (directory / "brand" / "icon.png").read_bytes().startswith(b"\x89PNG")
        )
