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

    def test_appliance_icons_require_explicit_device_type(self):
        for kind in ("air_purifier", "humidifier", "air_fryer"):
            self.assertEqual(select("device", kind, {}), (kind, "device_type"))
        for model in ("Core300S", "LUH-D301S-WEU"):
            self.assertEqual(select("device", None, registry(model, "vesync")),
                             ("unknown", "unknown"))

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

    def test_meross_hub_requires_exact_trusted_model(self):
        for model in ("msh300hk-un", "MSH300HK-UN"):
            with self.subTest(model=model):
                host = registry(model, "meross_lan")
                self.assertEqual(select("device", None, host),
                                 ("smart_home_hub", "ha_registry"))
                self.assertEqual(select("device", "smart_home", host),
                                 ("smart_home_hub", "ha_registry"))
        for host in (
            {"name": "msh300hk-un", "dns_name": "msh300hk-un.example"},
            {"device_model": "msh300hk-un"},
            registry("msh300hk-un", "unknown"),
            registry("msh300hk-un clone", "meross_lan"),
            registry("msh300hk-un", "fritz"),
        ):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))
        self.assertEqual(select("device", None, registry("MSS310", "meross_lan")),
                         ("smart_plug", "ha_registry"))

    def test_meross_mss305_requires_exact_trusted_model(self):
        for model in ("mss305-un", "MSS305-UN"):
            with self.subTest(model=model):
                host = registry(model, "meross_lan")
                self.assertEqual(select("device", None, host),
                                 ("smart_plug", "ha_registry"))
                self.assertEqual(select("device", "smart_home", host),
                                 ("smart_plug", "ha_registry"))
                self.assertEqual(select("device", "camera", host),
                                 ("camera", "device_type"))
        for host in (
            {"name": "mss305-un", "dns_name": "mss305-un.example"},
            {"device_model": "mss305-un", "device_manufacturer": "Meross"},
            registry("mss305-un", "unknown"),
            registry("mss305-un", "fritz"),
            registry("mss305-un clone", "meross_lan"),
            registry("mss306-un", "meross_lan"),
            registry("mss305-xx", "meross_lan"),
        ):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))
        self.assertEqual(select("device", None, registry("msh300hk-un", "meross_lan")),
                         ("smart_home_hub", "ha_registry"))

    def test_xiaomi_air_fryer_requires_exact_trusted_model(self):
        for model in ("xiaomi.fryer.maf65", "XIAOMI.FRYER.MAF65"):
            with self.subTest(model=model):
                host = registry(model, "xiaomi_miot")
                self.assertEqual(select("device", None, host),
                                 ("air_fryer", "ha_registry"))
                self.assertEqual(select("device", "smart_home", host),
                                 ("air_fryer", "ha_registry"))
        for host in (
            {"name": "xiaomi.fryer.maf65", "dns_name": "xiaomi-air-fryer.example"},
            {"device_model": "xiaomi.fryer.maf65"},
            registry("xiaomi.fryer.maf65", "unknown"),
            registry("xiaomi.fryer.maf65", "xiaomi_miio"),
            registry("xiaomi.fryer.maf65 clone", "xiaomi_miot"),
            registry("xiaomi.fryer.maf66", "xiaomi_miot"),
            registry("xiaomi.fryerXmaf65", "xiaomi_miot"),
        ):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))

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

    def test_raspberry_pi_verified_ieee_vendor(self):
        for vendor in ("Raspberry Pi (Trading) Ltd", "Raspberry Pi Trading Ltd",
                       "Raspberry Pi Foundation", "  RASPBERRY PI (TRADING) LTD  "):
            with self.subTest(vendor=vendor):
                host = {"mac_vendor": vendor, "mac_vendor_source": "ieee_prefix",
                        "mac_vendor_status": "matched"}
                self.assertEqual(select("device", None, host), ("raspberry_pi", "ieee_prefix"))
                self.assertEqual(select("device", None, {**host, "device_manufacturer": "Raspberry Pi Ltd"}),
                                 ("raspberry_pi", "ieee_prefix"))

    def test_raspberry_pi_requires_exact_matched_vendor_evidence(self):
        host = {"mac_vendor": "Raspberry Pi (Trading) Ltd", "mac_vendor_source": "ieee_prefix",
                "mac_vendor_status": "matched"}
        for candidate in (
            {"name": "raspberry-pi", "dns_name": "raspberry-pi.example"},
            {"device_manufacturer": "Raspberry Pi", "device_model": "Raspberry Pi 5"},
            {"mac_vendor": "Raspberry Pi (Trading) Ltd"},
            {**host, "mac_vendor_source": "unverified"},
            {**host, "mac_vendor_status": "locally_administered"},
            {**host, "mac_vendor_status": "multicast"},
            {**host, "mac_vendor_status": "database_unavailable"},
            {**host, "mac_vendor": "Raspberry Pi (Trading) Ltd clone"},
            {**host, "mac_vendor": "Unknown vendor"},
            {**host, "device_manufacturer": "Another manufacturer"},
        ):
            with self.subTest(candidate=candidate):
                self.assertEqual(select("device", None, candidate), ("unknown", "unknown"))

    def test_raspberry_pi_vendor_does_not_override_stronger_evidence(self):
        host = {"mac_vendor": "Raspberry Pi (Trading) Ltd", "mac_vendor_source": "ieee_prefix",
                "mac_vendor_status": "matched"}
        for kind in ("router", "switch", "repeater", "access_point"):
            self.assertEqual(select(kind, None, host), (kind, "device_type"))
        for kind in ("camera", "computer", "smart_home"):
            self.assertEqual(select("device", kind, host), (kind, "device_type"))
        self.assertEqual(select("device", "other", host), ("unknown", "unknown"))
        self.assertEqual(select("device", None, {**host, **registry("Plug S", "shelly")}),
                         ("smart_plug", "ha_registry"))
        conflict = registry("Plug S", "shelly")
        conflict["registry_identity_sources"]["device_model"]["integrations"].append("reolink")
        self.assertEqual(select("device", None, {**host, **conflict}), ("unknown", "unknown"))
        conflict = registry("Plug S", "shelly")
        other = registry("Pro 3EM", "shelly", field="device_model_id")
        conflict["device_model_id"] = other["device_model_id"]
        conflict["registry_identity_sources"].update(other["registry_identity_sources"])
        self.assertEqual(select("device", None, {**host, **conflict}), ("unknown", "unknown"))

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


class EntityRoleIconTests(unittest.TestCase):
    @staticmethod
    def roles(*roles, source="ha_registry_entities"):
        return {"registry_entity_roles": {
            "source": source, "roles": {role: ["reolink"] for role in roles},
        }}

    def test_altas_pt_ultra_without_explicit_model_rule(self):
        host = registry("Reolink Altas PT Ultra", "reolink")
        self.assertEqual(select("device", None, host), ("unknown", "unknown"))
        host.update(self.roles("camera"))
        self.assertEqual(select("device", None, host), ("camera", "ha_registry_entities"))

    def test_supported_roles_and_conflict(self):
        for role in ("camera", "robot_vacuum", "humidifier", "television", "speaker",
                     "media_player", "smart_plug", "light"):
            with self.subTest(role=role):
                self.assertEqual(select("device", None, self.roles(role)),
                                 (role, "ha_registry_entities"))
        for host in (self.roles("camera", "robot_vacuum"),
                     self.roles("unknown"), self.roles("camera", source="unverified"),
                     {"ha_registry": {"entity_roles": ["camera"]}}):
            self.assertEqual(select("device", None, host), ("unknown", "unknown"))

    def test_existing_model_hub_and_explicit_types_have_precedence(self):
        hub = {**registry("Reolink Home Hub", "reolink"), **self.roles("camera")}
        self.assertEqual(select("device", None, hub), ("camera_hub", "ha_registry"))
        strip = {**registry("Shelly Power Strip 4 Gen4", "shelly"), **self.roles("smart_plug")}
        self.assertEqual(select("device", None, strip), ("power_strip", "ha_registry"))
        host = self.roles("camera")
        self.assertEqual(select("router", None, host), ("router", "device_type"))
        self.assertEqual(select("device", "printer", host), ("printer", "device_type"))
        self.assertEqual(select("device", "other", host), ("unknown", "unknown"))

    def test_entity_roles_must_not_override_conflicting_registry_models(self):
        host = registry("Shelly Plus Plug S", "shelly")
        host["registry_identity_sources"]["device_model"]["integrations"].append("reolink")
        host.update(self.roles("camera"))
        self.assertEqual(select("device", None, host), ("unknown", "unknown"))
