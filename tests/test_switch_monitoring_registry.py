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

    def test_ha_default_computed_alias_is_not_customization(self):
        computed = object()
        old = [entity(metric, aliases=[computed]) for metric in sorted(OPTIONAL)]
        retained, removed = m.optional_registry_plan(old, "entry", DOMAIN, OPTIONAL,
                                                    computed_alias=computed)
        self.assertEqual(retained, set())
        self.assertEqual(set(removed), {e.entity_id for e in old})

    def test_computed_alias_with_custom_alias_is_preserved(self):
        computed = object()
        entry = entity(aliases=[computed, "My port counter"])
        self.assertEqual(m.optional_registry_plan([entry], "entry", DOMAIN, OPTIONAL,
                                                 computed_alias=computed),
                         ({(MAC, 49153, "rx_bytes")}, []))
        self.assertEqual(self.plan(entity(aliases=["0"])),
                         ({(MAC, 49153, "rx_bytes")}, []))

    def test_ha_private_unit_suggestion_is_not_customization(self):
        entry = entity(options={"sensor.private": {"suggested_unit_of_measurement": "GB"}})
        self.assertEqual(self.plan(entry), (set(), [entry.entity_id]))

    def test_user_sensor_options_and_unknown_private_metadata_preserved(self):
        for options in ({"sensor.private": {"suggested_unit_of_measurement": "GB"},
                         "sensor": {"unit_of_measurement": "MB"}},
                        {"sensor.private": {"suggested_unit_of_measurement": "GB", "other": 1}},
                        {"sensor.private": {"suggested_unit_of_measurement": None}}):
            self.assertEqual(self.plan(entity(options=options)),
                             ({(MAC, 49153, "rx_bytes")}, []))

    def test_observed_default_voice_options_allow_cleanup(self):
        computed = object()
        options = {
            "conversation": {"should_expose": False},
            "cloud.alexa": {"should_expose": False},
            "cloud.google_assistant": {"should_expose": False},
        }
        # Reproduce the registry shape supplied by the SG3428 practice test,
        # with the deserialized computed-name sentinel used by HA.
        duplex = entity("duplex", aliases=[computed], options=options,
                        name=None, icon=None, area_id=None, labels=set(),
                        categories={}, hidden_by=None, device_class=None,
                        original_device_class="enum", capabilities={
                            "options": ["unknown", "half", "full"]})
        byte_counter = entity("rx_bytes", aliases=[computed], options={
            **options, "sensor.private": {"suggested_unit_of_measurement": "GB"}})
        self.assertEqual(m.optional_registry_plan([duplex, byte_counter], "entry",
                         DOMAIN, OPTIONAL, computed_alias=computed),
                         (set(), [duplex.entity_id, byte_counter.entity_id]))

    def test_exposed_entities_and_nondefault_voice_options_preserved(self):
        for key in ("conversation", "cloud.alexa", "cloud.google_assistant"):
            for value in ({"should_expose": True},
                          {"should_expose": False, "other": 1},
                          {"should_expose": 0}, {"should_expose": None},
                          {"should_expose": "false"}):
                with self.subTest(key=key, value=value):
                    self.assertEqual(self.plan(entity("duplex", options={key: value})),
                                     ({(MAC, 49153, "duplex")}, []))

    def test_default_voice_options_do_not_override_user_protection(self):
        options = {"conversation": {"should_expose": False}}
        for changes in ({"disabled_by": None}, {"disabled_by": "user"},
                        {"name": "Custom duplex"}, {"aliases": ["my alias"]}):
            with self.subTest(changes=changes):
                self.assertEqual(self.plan(entity("duplex", options=options, **changes)),
                                 ({(MAC, 49153, "duplex")}, []))
        for custom in ({"new.integration": {"should_expose": False}},
                       {"sensor": {"display_precision": 2}},
                       {"sensor.private": {"suggested_unit_of_measurement": "GB"}},
                       {"conversation": None}):
            self.assertEqual(self.plan(entity("duplex", options={**options, **custom})),
                             ({(MAC, 49153, "duplex")}, []))

    def test_full_port_registry_keeps_active_metrics(self):
        computed = object()
        options = {"conversation": {"should_expose": False},
                   "cloud.alexa": {"should_expose": False},
                   "cloud.google_assistant": {"should_expose": False}}
        # Synthetic 28-port + VLAN scenario matching 230 optional entities:
        # 8 metrics per physical port, 6 for the VLAN without EtherLike metrics.
        old = [entity(metric, index, aliases=[computed], options=options)
               for index in range(49153, 49181) for metric in sorted(OPTIONAL)]
        old.extend(entity(metric, 1, aliases=[computed], options=options)
                   for metric in sorted(OPTIONAL - {"duplex", "fcs_errors"}))
        active = [entity("status", 49153, disabled_by=None),
                  entity("rx_rate", 49153, disabled_by=None)]
        retained, removed = m.optional_registry_plan(old + active, "entry", DOMAIN,
                                                     OPTIONAL, computed_alias=computed)
        self.assertEqual(retained, set())
        self.assertEqual(len(removed), 230)
        self.assertEqual(set(removed), {entry.entity_id for entry in old})

    def test_compact_migration_retires_only_default_active_rate_metrics(self):
        computed = object()
        options = {"conversation": {"should_expose": False},
                   "cloud.alexa": {"should_expose": False},
                   "cloud.google_assistant": {"should_expose": False}}
        active_rates = [entity(metric, index, disabled_by=None, aliases=[computed],
                               options={**options, "sensor": {"suggested_display_precision": 2},
                                        **({"sensor.private": {
                                   "suggested_unit_of_measurement": "Mbit/s"}}
                                   if metric.endswith("_rate") else {})})
                        for index in (1, 49153, 49154, 49155, 49156, 49159, 49160,
                                      49162, 49165, 49168)
                        for metric in sorted(m.REDUNDANT_RATE_METRICS)]
        status = [entity("status", index, disabled_by=None)
                  for index in (1, *range(49153, 49181))]
        retained, removed = m.optional_registry_plan(active_rates + status, "entry",
            DOMAIN, OPTIONAL, computed_alias=computed,
            default_active_metrics=m.REDUNDANT_RATE_METRICS)
        self.assertEqual(retained, set())
        self.assertEqual(len(removed), 40)
        self.assertEqual(set(removed), {entry.entity_id for entry in active_rates})

    def test_compact_migration_preserves_user_choices_and_scope(self):
        for metric in m.REDUNDANT_RATE_METRICS:
            for changes in ({"disabled_by": "user"}, {"name": "custom"},
                            {"entity_id": "sensor.custom"}, {"aliases": ["custom"]},
                            {"options": {"conversation": {"should_expose": True}}},
                            {"options": {"sensor": {"display_precision": 1}}}):
                with self.subTest(metric=metric, changes=changes):
                    candidate = entity(metric, **{"disabled_by": None, **changes})
                    self.assertEqual(m.optional_registry_plan([candidate], "entry",
                        DOMAIN, OPTIONAL, default_active_metrics=m.REDUNDANT_RATE_METRICS),
                        ({(MAC, 49153, metric)}, []))
        candidates = [entity("rx_bytes", disabled_by=None), entity("status", disabled_by=None),
                      entity("rx_rate", disabled_by=None, config_entry_id="other"),
                      entity("tx_rate", disabled_by=None, platform="other")]
        self.assertEqual(m.optional_registry_plan(candidates, "entry", DOMAIN, OPTIONAL,
                         default_active_metrics=m.REDUNDANT_RATE_METRICS),
                         ({(MAC, 49153, "rx_bytes")}, []))

    def test_observed_precision_metadata_is_not_customization(self):
        computed = object()
        options = {"sensor": {"suggested_display_precision": 2},
                   "conversation": {"should_expose": False},
                   "cloud.alexa": {"should_expose": False},
                   "cloud.google_assistant": {"should_expose": False}}
        candidates = [entity(metric, disabled_by=None, aliases=[computed],
                             options=options, device_class=None, name=None,
                             original_device_class=None,
                             capabilities={"state_class": "measurement"})
                      for metric in sorted(m.REDUNDANT_RATE_METRICS)]
        self.assertEqual(m.optional_registry_plan(candidates, "entry", DOMAIN,
                         OPTIONAL, computed_alias=computed,
                         default_active_metrics=m.REDUNDANT_RATE_METRICS),
                         (set(), [candidate.entity_id for candidate in candidates]))

    def test_custom_precision_and_unrecognized_options_remain_protected(self):
        for metric in m.REDUNDANT_RATE_METRICS:
            for sensor_options in (
                {"suggested_display_precision": 2, "display_precision": 2},
                {"suggested_display_precision": 3},
                {"suggested_display_precision": 2.0},
                {"suggested_display_precision": "2"},
                {"suggested_display_precision": 2, "unit_of_measurement": "kbit/s"},
                {"suggested_display_precision": 2, "unknown": False},
            ):
                candidate = entity(metric, disabled_by=None,
                                   options={"sensor": sensor_options})
                self.assertEqual(m.optional_registry_plan([candidate], "entry",
                    DOMAIN, OPTIONAL, default_active_metrics=m.REDUNDANT_RATE_METRICS),
                    ({(MAC, 49153, metric)}, []))
        # The exception must not apply to the older optional raw counters.
        candidate = entity("rx_bytes", options={"sensor": {"suggested_display_precision": 2}})
        self.assertEqual(self.plan(candidate), ({(MAC, 49153, "rx_bytes")}, []))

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
