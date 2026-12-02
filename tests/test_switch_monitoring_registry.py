"""Limit redundant optional switch registry entries without losing user choices."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

PATH = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/switch_monitoring_model.py"
spec = importlib.util.spec_from_file_location("switch_monitoring_registry_model", PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

DOMAIN = "fritzbox_network_insight"
MAC = "D4:D6:DF:0E:1B:54"
COMPACT = "d4d6df0e1b54"
OPTIONAL = {"rx_bytes", "tx_bytes", "rx_errors", "tx_errors", "rx_discards",
            "tx_discards", "fcs_errors", "duplex"}


def entity(metric="rx_bytes", index=49153, **changes):
    suffix = f"{COMPACT}_switch_if_{index}_{metric}"
    values = dict(config_entry_id="entry", platform=DOMAIN, domain="sensor",
                  unique_id=f"host_{suffix}", entity_id=f"sensor.{DOMAIN}_{suffix}",
                  disabled_by="integration")
    values.update(changes)
    return SimpleNamespace(**values)


class RegistryPlanTests(unittest.TestCase):
    def plan(self, *entries):
        return m.optional_registry_plan(entries, "entry", DOMAIN, OPTIONAL)

    def test_only_default_optional_entries_removed(self):
        old = [entity(metric) for metric in sorted(OPTIONAL)]
        retained, removed = self.plan(*old, entity("status"), entity("rx_rate"),
                                      entity("rx_utilization"))
        self.assertEqual(retained, set())
        self.assertEqual(set(removed), {e.entity_id for e in old})

    def test_preserve_enabled_and_explicitly_disabled(self):
        retained, removed = self.plan(entity(disabled_by=None),
                                     entity("duplex", disabled_by="user"),
                                     entity("tx_errors", disabled_by="config_entry"),
                                     entity("fcs_errors", disabled_by="device"))
        self.assertEqual(retained, {(MAC, 49153, key) for key in
                                   ("rx_bytes", "duplex", "tx_errors", "fcs_errors")})
        self.assertEqual(removed, [])

    def test_preserve_customized_optional_entities(self):
        for changes in ({"name": "custom"}, {"entity_id": "sensor.custom"},
                        {"area_id": "office"}, {"labels": {"keep"}},
                        {"icon": "mdi:lan"}, {"aliases": ["alias"]},
                        {"options": {"sensor": {"display_precision": 2}}},
                        {"categories": {"automation": "category"}},
                        {"hidden_by": "user"}, {"device_class": "data_size"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.plan(entity(**changes)),
                                 ({(MAC, 49153, "rx_bytes")}, []))

    def test_scope_and_exact_identity(self):
        candidates = [
            entity(config_entry_id="other"), entity(platform="other"),
            entity(domain="button"), entity(unique_id="global_switch_if_49153_rx_bytes"),
            entity(unique_id=f"host_{COMPACT}_switch_if_49153_rx_bytes_extra"),
            entity(index=0), entity(index=2**31), entity("uptime"),
        ]
        self.assertEqual(self.plan(*candidates), (set(), []))

    def test_no_optional_registry_entries_for_new_switch(self):
        self.assertEqual(self.plan(), (set(), []))


if __name__ == "__main__":
    unittest.main()
