import os
import re
import unittest

ADDON_XML = os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter", "addon.xml")


class OneIcon(unittest.TestCase):
    """Kodi shows one icon per entry point that provides something: 1.36.0 and again 2.1.0 showed Sortovia
    twice. The script opens it (no blank list first); the plugin entry is only for RunPlugin and provides
    nothing, so it isn't listed."""

    def test_only_the_script_is_listed(self):
        import xml.etree.ElementTree as ET
        root = ET.parse(ADDON_XML).getroot()
        listed = [e.get("point") for e in root.findall("extension") if e.find("provides") is not None]
        self.assertEqual(listed, ["xbmc.python.script"])
        self.assertIn("xbmc.python.pluginsource", [e.get("point") for e in root.findall("extension")])
