"""DNS names must never be copied between distinct MAC identities."""
import ast
import importlib.util
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch, AsyncMock
from copy import deepcopy
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("dns", SOURCE / "dns.py")
dns = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dns)

A = "AA:BB:CC:DD:EE:01"
B = "AA:BB:CC:DD:EE:02"
C = "AA:BB:CC:DD:EE:03"
IP = "192.0.2.23"
OTHER = "192.0.2.35"


def host(mac, ip=IP, active=True, name=None):
    return {"mac": mac, "ip_address": ip, "active": active,
            "name": name or mac, "dns_name": "old-value"}


class FakeHass:
    def __init__(self):
        self.calls = []
        self.answers = {}

    async def async_add_executor_job(self, func, ip):
        self.calls.append(ip)
        answer = self.answers.get(ip)
        if isinstance(answer, Exception):
            raise answer
        return answer


class DnsOwnershipTests(TestCase):
    def test_only_active_owner_and_explicitly_offline_competitors(self):
        for other in (False, True, None):
            hosts = {A: host(A), B: host(B, active=other)}
            self.assertEqual(dns.dns_address_owners(hosts),
                             {IP: A} if other is False else {})
        self.assertEqual(dns.dns_address_owners({A: host(A, active=False)}), {})
        self.assertEqual(dns.dns_address_owners({A: host(A, active=None)}), {})

    def test_invalid_and_equivalent_addresses(self):
        for ip in (None, "", "invalid", "0.0.0.0", "::", "127.0.0.1", "ff02::1"):
            self.assertEqual(dns.dns_address_owners({A: host(A, ip)}), {})
        hosts = {A: host(A, "fd00::1"), B: host(B, "fd00:0000:0000:0000:0000:0000:0000:0001")}
        self.assertEqual(dns.dns_address_owners(hosts), {})
        hosts[B]["active"] = False
        self.assertEqual(dns.dns_address_owners(hosts), {"fd00::1": A})

    def test_coordinator_uses_central_resolver(self):
        tree = ast.parse((SOURCE / "coordinator.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxDataUpdateCoordinator")
        update = next(node for node in cls.body if isinstance(node, ast.AsyncFunctionDef)
                      and node.name == "_async_collect_data")
        self.assertTrue(any(isinstance(node, ast.Await)
                            and ast.unparse(node.value) ==
                            "self._dns_resolver.async_enrich(self.hass, indexed)"
                            for node in ast.walk(update)))
        self.assertNotIn("_dns_cache", ast.unparse(cls))


class DnsResolverTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.resolver = dns.DnsIdentityResolver()
        self.hass = FakeHass()
        self.hass.answers[IP] = "plug.example.test"

    async def enrich(self, hosts):
        await self.resolver.async_enrich(self.hass, hosts)
        return hosts

    async def test_reported_ghost_tv_does_not_inherit_plug_name(self):
        tv = host(A, active=False, name="PhilipsTV")
        plug = host(B, name="Shelly")
        await self.enrich({A: tv, B: plug})
        self.assertIsNone(tv["dns_name"])
        self.assertEqual(tv["name"], "PhilipsTV")
        self.assertEqual(tv["ip_address"], IP)
        self.assertEqual(tv["mac"], A)
        self.assertEqual(plug["dns_name"], "plug.example.test")
        self.assertEqual(self.hass.calls, [IP])

    async def test_owner_change_bypasses_positive_cache(self):
        await self.enrich({A: host(A)})
        self.hass.answers[IP] = "new.example.test"
        new = await self.enrich({A: host(A, active=False), B: host(B)})
        self.assertIsNone(new[A]["dns_name"])
        self.assertEqual(new[B]["dns_name"], "new.example.test")
        self.assertEqual(self.hass.calls, [IP, IP])

    async def test_owner_change_bypasses_negative_cache(self):
        self.hass.answers[IP] = None
        await self.enrich({A: host(A)})
        self.hass.answers[IP] = "new.example.test"
        new = await self.enrich({B: host(B)})
        self.assertEqual(new[B]["dns_name"], "new.example.test")
        self.assertEqual(self.hass.calls, [IP, IP])

    async def test_known_stale_ptr_is_not_transferred_after_reuse(self):
        await self.enrich({A: host(A)})
        self.hass.answers[IP] = "PLUG.example.test."
        hosts = {A: host(A, active=False), B: host(B)}
        await self.enrich(hosts)
        self.assertIsNone(hosts[B]["dns_name"])
        self.hass.answers[IP] = "new.example.test"
        await self.enrich(hosts)
        self.assertEqual(hosts[B]["dns_name"], "new.example.test")
        self.assertEqual(self.hass.calls, [IP, IP, IP])

    async def test_conflict_invalidates_cached_binding_and_preserves_names(self):
        await self.enrich({A: host(A)})
        hosts = {A: host(A, name="first"), B: host(B, name="second")}
        await self.enrich(hosts)
        self.assertEqual([h["dns_name"] for h in hosts.values()], [None, None])
        self.assertEqual([h["name"] for h in hosts.values()], ["first", "second"])
        self.assertEqual(self.hass.calls, [IP])
        hosts[B]["active"] = False
        await self.enrich(hosts)
        self.assertEqual(hosts[A]["dns_name"], "plug.example.test")
        self.assertEqual(self.hass.calls, [IP, IP])

    async def test_unknown_competing_claim_blocks_dns(self):
        hosts = {A: host(A), B: host(B, active=None), C: host(C, active=False)}
        await self.enrich(hosts)
        self.assertTrue(all(h["dns_name"] is None for h in hosts.values()))
        self.assertEqual(self.hass.calls, [])

    async def test_offline_transition_and_disappearance_invalidate_cache(self):
        await self.enrich({A: host(A)})
        hosts = {A: host(A, active=False, name="original")}
        await self.enrich(hosts)
        self.assertIsNone(hosts[A]["dns_name"])
        self.assertEqual(hosts[A]["name"], "original")
        await self.enrich({A: host(A)})
        await self.enrich({})
        await self.enrich({A: host(A)})
        self.assertEqual(self.hass.calls, [IP, IP, IP])

    async def test_same_binding_cached_and_ip_change_resolved(self):
        self.hass.answers[OTHER] = "moved.example.test"
        await self.enrich({A: host(A)})
        await self.enrich({A: host(A)})
        self.assertEqual(self.hass.calls, [IP])
        hosts = await self.enrich({A: host(A, OTHER)})
        self.assertEqual(hosts[A]["dns_name"], "moved.example.test")
        self.assertEqual(self.hass.calls, [IP, OTHER])

    async def test_expired_cache_refreshes_same_owner(self):
        with patch.object(dns, "monotonic", return_value=100):
            await self.enrich({A: host(A)})
        self.hass.answers[IP] = "renamed.example.test"
        with patch.object(dns, "monotonic", return_value=100 + dns.CACHE_TTL):
            hosts = await self.enrich({A: host(A)})
        self.assertEqual(hosts[A]["dns_name"], "renamed.example.test")
        self.assertEqual(self.hass.calls, [IP, IP])

    async def test_failure_does_not_break_other_hosts(self):
        self.hass.answers[IP] = OSError("lookup failed")
        self.hass.answers[OTHER] = "other.example.test"
        hosts = await self.enrich({A: host(A), B: host(B, OTHER)})
        self.assertIsNone(hosts[A]["dns_name"])
        self.assertEqual(hosts[B]["dns_name"], "other.example.test")


class PersistentDnsTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.data = None
        async def load():
            return deepcopy(self.data)
        async def save(data):
            self.data = deepcopy(data)
        self.store = SimpleNamespace(async_load=AsyncMock(side_effect=load),
                                     async_save=AsyncMock(side_effect=save))
        self.hass = FakeHass()
        self.hass.answers[IP] = "notebook.example.test"
        self.resolver = dns.DnsIdentityResolver(self.store)

    async def test_offline_and_restart_keep_display_name_not_current_dns(self):
        online = {A: host(A, name="notebook-example-test")}
        await self.resolver.async_enrich(self.hass, online)
        self.assertEqual(online[A]["display_name"], "notebook.example.test")
        self.assertEqual(online[A]["display_name_source"], "dns_current")
        offline = {A: host(A, active=False, name="notebook-example-test")}
        await self.resolver.async_enrich(self.hass, offline)
        self.assertIsNone(offline[A]["dns_name"])
        self.assertEqual(offline[A]["last_verified_dns_name"], "notebook.example.test")
        self.assertEqual(offline[A]["display_name"], "notebook.example.test")
        self.assertEqual(offline[A]["display_name_source"], "dns_last_verified")
        self.assertEqual(offline[A]["name"], "notebook-example-test")
        restart = dns.DnsIdentityResolver(self.store)
        await restart.async_enrich(self.hass, offline)
        self.assertEqual(offline[A]["display_name"], "notebook.example.test")
        self.assertIsNone(offline[A]["dns_name"])
        self.assertEqual(self.hass.calls, [IP])
        self.store.async_save.assert_awaited_once()

    async def test_rename_and_new_ip_update_same_mac(self):
        await self.resolver.async_enrich(self.hass, {A: host(A)})
        self.hass.answers[OTHER] = "renamed.example.test"
        moved = {A: host(A, OTHER)}
        await self.resolver.async_enrich(self.hass, moved)
        self.assertEqual(moved[A]["display_name"], "renamed.example.test")
        self.assertEqual(self.data["by_mac"], {A: "renamed.example.test"})

    async def test_ip_reuse_after_restart_does_not_transfer_stale_ptr(self):
        await self.resolver.async_enrich(self.hass, {A: host(A)})
        restart = dns.DnsIdentityResolver(self.store)
        self.hass.answers[IP] = "NOTEBOOK.example.test."
        hosts = {A: host(A, active=False), B: host(B, name="new-device")}
        await restart.async_enrich(self.hass, hosts)
        self.assertIsNone(hosts[B]["dns_name"])
        self.assertIsNone(hosts[B]["last_verified_dns_name"])
        self.assertEqual(hosts[B]["display_name"], "new-device")
        self.assertEqual(hosts[A]["display_name"], "notebook.example.test")
        self.hass.answers[IP] = "new.example.test"
        await restart.async_enrich(self.hass, hosts)
        self.assertEqual(hosts[B]["display_name"], "new.example.test")
        self.assertEqual(hosts[A]["display_name"], "notebook.example.test")

    async def test_never_verified_offline_device_has_original_name(self):
        hosts = {A: host(A, active=False, name="unknown-example-test")}
        await self.resolver.async_enrich(self.hass, hosts)
        self.assertEqual(hosts[A]["display_name"], "unknown-example-test")
        self.assertIsNone(hosts[A]["last_verified_dns_name"])
        self.assertEqual(self.hass.calls, [])
        self.store.async_save.assert_not_awaited()

    async def test_removal_deletes_display_history_but_keeps_stale_ptr_guard(self):
        await self.resolver.async_enrich(self.hass, {A: host(A)})
        await self.resolver.async_forget({A})
        self.assertEqual(self.data["by_mac"], {})
        self.assertEqual(self.data["by_ip"][IP][0], A)
        restart = dns.DnsIdentityResolver(self.store)
        hosts = {A: host(A, active=False, name="old-label"), B: host(B, name="new-label")}
        await restart.async_enrich(self.hass, hosts)
        self.assertEqual(hosts[A]["display_name"], "old-label")
        self.assertEqual(hosts[B]["display_name"], "new-label")
        self.assertIsNone(hosts[B]["dns_name"])

    async def test_load_failure_does_not_overwrite_guard_or_query_dns(self):
        self.store.async_load.side_effect = OSError("disk unavailable")
        hosts = {A: host(A, name="original")}
        await self.resolver.async_enrich(self.hass, hosts)
        self.assertEqual(hosts[A]["display_name"], "original")
        self.assertIsNone(hosts[A]["dns_name"])
        self.assertEqual(self.hass.calls, [])
        self.store.async_save.assert_not_awaited()

    async def test_save_failure_retries_without_another_dns_lookup(self):
        self.store.async_save.side_effect = OSError("disk unavailable")
        await self.resolver.async_enrich(self.hass, {A: host(A)})
        self.store.async_save.side_effect = None
        hosts = {A: host(A, active=False)}
        await self.resolver.async_enrich(self.hass, hosts)
        self.assertEqual(hosts[A]["display_name"], "notebook.example.test")
        self.assertEqual(self.store.async_save.await_count, 2)
        self.assertEqual(self.hass.calls, [IP])

    def test_sanitize_invalid_history(self):
        names, guards = dns._restore_history({
            "by_mac": {A: "valid.example.test", B: 123, "invalid": "bad.test", C: "bad name"},
            "by_ip": {IP: [A, "VALID.example.test."], OTHER: ["bad-mac", "bad.test"], "invalid": [A, "valid.test"]},
        })
        self.assertEqual(names, {A: "valid.example.test"})
        self.assertEqual(guards, {IP: (A, "valid.example.test")})
