"""Conservative functional categories from direct registry evidence."""
from pathlib import Path
import importlib
import sys
import types
import unittest
from types import SimpleNamespace as NS

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_device_category_test"
package = types.ModuleType(PKG)
package.__path__ = [str(BASE)]
sys.modules[PKG] = package
model = importlib.import_module(PKG + ".device_category")
MAC = "AA:BB:CC:DD:EE:FF"


class DeviceCategoryTests(unittest.TestCase):
    def device(self, id_="d", owner="a", **kwargs):
        return NS(**dict(dict(id=id_, config_entry_id=owner, identifiers=set(),
                              connections={("mac", MAC)}, via_device_id=None), **kwargs))

    def entity(self, domain, cls=None, device="d", owner="a", platform="shelly", **kwargs):
        return NS(**dict(dict(entity_id=domain + ".arbitrary", device_id=device,
                              config_entry_id=owner, platform=platform,
                              original_device_class=cls, disabled_by=None), **kwargs))

    def resolve(self, devices, entities, domains=None):
        return model.build_device_categories(devices, entities, domains or {"a": "shelly"}, [MAC])

    def test_primary_functions_and_accessories(self):
        for functions, expected in [
            ({("vacuum", None), ("camera", None)}, "vacuum"),
            ({("camera", None), ("light", None), ("media_player", "speaker")}, "camera"),
            ({("switch", "outlet"), ("light", None)}, "outlet"),
            ({("media_player", "tv"), ("media_player", "speaker")}, "tv"),
            ({("media_player", "speaker")}, "speaker"),
            ({("light", None), ("sensor", "power")}, "light"),
            ({("switch", None), ("sensor", "energy")}, None),
            ({("light", None), ("siren", None)}, None),
            ({("camera", None), ("switch", "outlet")}, None),
        ]:
            with self.subTest(functions=functions):
                self.assertEqual(model.classify_functions(functions), expected)

    def test_direct_match_and_generic_own_record(self):
        devices = [self.device(), self.device("own", "b")]
        result = self.resolve(devices, [self.entity("switch", "outlet")],
                              {"a": "shelly", "b": "fritzbox_network_insight"})
        self.assertEqual(result, {MAC: "outlet"})

    def test_conflicting_independent_records(self):
        devices = [self.device(), self.device("other", "b")]
        entities = [self.entity("switch", "outlet"),
                    self.entity("camera", device="other", owner="b", platform="reolink")]
        self.assertEqual(self.resolve(devices, entities, {"a": "shelly", "b": "reolink"}), {})

    def test_child_disabled_foreign_and_untrusted_evidence(self):
        for device, entity, domains in [
            (self.device(via_device_id="hub"), self.entity("camera"), {"a": "shelly"}),
            (self.device(), self.entity("camera", disabled_by="user"), {"a": "shelly"}),
            (self.device(), self.entity("camera", owner="b"), {"a": "shelly"}),
            (self.device(), self.entity("camera", platform="template"), {"a": "shelly"}),
            (self.device(), self.entity("camera", platform="fritz"), {"a": "fritz"}),
            (self.device(), self.entity("camera", device="child"), {"a": "shelly"}),
            (self.device(identifiers={("fritzbox_network_insight", "own")}),
             self.entity("camera"), {"a": "shelly"}),
        ]:
            self.assertEqual(self.resolve([device], [entity], domains), {})

    def test_no_names_or_user_overrides_as_evidence(self):
        entity = self.entity("switch", device_class="outlet")
        self.assertEqual(self.resolve([self.device(name="Camera")], [entity]), {})
