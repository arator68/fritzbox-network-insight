"""Map icons must use existing explicit type or accepted registry identity."""
import importlib.util
from pathlib import Path
import unittest

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("map_icons", BASE / "map_icons.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
select = module.select_map_icon


def registry(model, domain, *, field="device_model"):
    return {field: model, "registry_identity_sources": {
        field: {"source": "ha_registry", "integrations": [domain]}
    }}


class MapIconTests(unittest.TestCase):
    def test_existing_roles_and_end_device_types(self):
        for kind in ("router", "switch", "repeater", "access_point"):
            self.assertEqual(select(kind, None, registry("Plug S", "shelly")), (kind, "device_type"))
        for kind in ("nas", "printer", "camera", "computer", "phone", "tablet", "smart_home"):
            self.assertEqual(select("device", kind, {}), (kind, "device_type"))

    def test_accepted_registry_identity(self):
        cases = [
            ("Shelly Plus Plug S", "shelly", "smart_plug"),
            ("Pro 3EM", "shelly", "energy_meter"),
            ("DS920+", "synology_dsm", "nas"),
            ("HL-3040CN series", "brother", "printer"),
            ("ADS-4700W", "brother", "scanner"),
            ("BSB002", "hue", "smart_home_hub"),
            ("RLC-811A", "reolink", "camera"),
            ("Reolink Home Hub", "reolink", "camera_hub"),
            ("L10s Plus", "dreame_vacuum", "robot_vacuum"),
            ("Q10 S5", "roborock", "robot_vacuum"),
            ("QE55S95", "samsungtv", "television"),
            ("P110", "tapo_control", "smart_plug"),
            ("C520WS", "tapo_control", "camera"),
            ("MSS310", "meross_lan", "smart_plug"),
            ("Fire TV", "androidtv_remote", "media_player"),
            ("One SL", "sonos", "speaker"),
        ]
        for model, domain, icon in cases:
            with self.subTest(model=model, domain=domain):
                self.assertEqual(select("device", None, registry(model, domain)), (icon, "ha_registry"))

    def test_shelly_power_strip_models_and_ids(self):
        for model in ("Shelly Power Strip 4 Gen4", "Shelly Power Strip 4 US Gen4",
                      "Power Strip 4 Gen4"):
            with self.subTest(model=model):
                self.assertEqual(select("device", None, registry(model, "shelly")),
                                 ("power_strip", "ha_registry"))
        for model_id in ("S4PL-00416EU", "S4PL-10416EU", "S4PL-00415US"):
            with self.subTest(model_id=model_id):
                host = registry(model_id, "shelly", field="device_model_id")
                self.assertEqual(select("device", None, host),
                                 ("power_strip", "ha_registry"))
                self.assertEqual(select("device", "smart_home", host),
                                 ("power_strip", "ha_registry"))
        both = registry("Shelly Power Strip 4 Gen4", "shelly")
        model_id = registry("S4PL-00416EU", "shelly", field="device_model_id")
        both["device_model_id"] = model_id["device_model_id"]
        both["registry_identity_sources"].update(model_id["registry_identity_sources"])
        self.assertEqual(select("device", None, both), ("power_strip", "ha_registry"))

    def test_power_strip_requires_exact_trusted_model(self):
        for host in (
            {"name": "Shelly Power Strip 4 Gen4", "dns_name": "ShellyPStripG4-123.local"},
            {"device_model_id": "S4PL-00416EU"},
            registry("Shelly Power Strip 4 Gen4", "unknown"),
            registry("Shelly Power Strip 4 Gen4 clone", "shelly"),
            registry("S4PL-99999EU", "shelly", field="device_model_id"),
            registry("S4PL-00116US", "shelly", field="device_model_id"),
        ):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))
        self.assertEqual(select("device", None, registry("Shelly Plus Plug S", "shelly")),
                         ("smart_plug", "ha_registry"))

    def test_vesync_runtime_fallback_is_conservative(self):
        evidence = {"icon": "air_purifier", "model": "Core300S"}
        self.assertEqual(select("device", None, {}, vesync_identity=evidence),
                         ("air_purifier", "vesync_runtime"))
        self.assertEqual(select("device", "smart_home", {}, vesync_identity=evidence),
                         ("air_purifier", "vesync_runtime"))
        self.assertEqual(select("router", None, {}, vesync_identity=evidence),
                         ("router", "device_type"))
        self.assertEqual(select("device", "camera", {}, vesync_identity=evidence),
                         ("camera", "device_type"))
        self.assertEqual(select("device", "other", {}, vesync_identity=evidence),
                         ("unknown", "unknown"))
        self.assertEqual(select("device", None, {"device_model": "different"}, vesync_identity=evidence),
                         ("unknown", "unknown"))
        self.assertEqual(select("device", None, {"device_model": "core300s"}, vesync_identity=evidence),
                         ("air_purifier", "vesync_runtime"))
        trusted = registry("Shelly Plus Plug S", "shelly")
        self.assertEqual(select("device", None, trusted, vesync_identity=evidence),
                         ("smart_plug", "ha_registry"))
        trusted["registry_identity_sources"]["device_model"]["integrations"].append("reolink")
        self.assertEqual(select("device", None, trusted, vesync_identity=evidence),
                         ("unknown", "unknown"))
        for bad in ({"icon": "router", "model": "Core300S"},
                    {"icon": "humidifier", "model": ""}, {"name": "Levoit"}):
            self.assertEqual(select("device", None, {}, vesync_identity=bad),
                             ("unknown", "unknown"))

    def test_model_id_only(self):
        self.assertEqual(select("device", None, registry("BSB002", "hue", field="device_model_id")),
                         ("smart_home_hub", "ha_registry"))

    def test_no_guessing_from_names_vendors_or_raw_registry(self):
        for host in (
            {"name": "PC", "dns_name": "PC.local", "mac_vendor": "Dell"},
            {"device_model": "Shelly Plus Plug S"},
            {"ha_registry": {"metadata": {"model": "Shelly Plus Plug S"}}},
            registry("Shelly Plus 1PM", "shelly"),
            registry("Unknown", "synology_dsm"),
            registry("Random device", "reolink"),
            registry("Shelly Plus Plug S", "fritz"),
        ):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))

    def test_never_overwrite_an_explicit_type(self):
        host = registry("Shelly Plus Plug S", "shelly")
        self.assertEqual(select("device", "camera", host), ("camera", "device_type"))
        self.assertEqual(select("device", "smart_home", host), ("smart_plug", "ha_registry"))
        self.assertEqual(select("device", "other", host), ("unknown", "unknown"))

    def test_conflicting_model_and_model_id(self):
        host = registry("Shelly Plus Plug S", "shelly")
        other = registry("Pro 3EM", "shelly", field="device_model_id")
        host["device_model_id"] = other["device_model_id"]
        host["registry_identity_sources"].update(other["registry_identity_sources"])
        self.assertEqual(select("device", None, host), ("unknown", "unknown"))

    def test_disagreeing_sources_and_missing_provenance(self):
        host = registry("Plug S", "shelly")
        host["registry_identity_sources"]["device_model"]["integrations"].append("reolink")
        self.assertEqual(select("device", None, host), ("unknown", "unknown"))
        host = registry("Plug S", "shelly")
        host["registry_identity_sources"]["device_model"]["source"] = "unverified"
        self.assertEqual(select("device", None, host), ("unknown", "unknown"))
