"""LLDP walks preserve raw values and never publish an incomplete snapshot."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lldp = load("lldp_status_under_test", "discovery/lldp.py")
matcher = load("lldp_status_matcher", "topology/lldp_matcher.py")
ROUTER = "02:F2:08:91:DA:BD"


class Octets:
    """Model the ASN.1 OCTET STRING API, including lossy text conversion."""

    def __init__(self, value):
        self.value = value

    def asOctets(self):
        return self.value

    def __str__(self):
        return self.value.decode("latin-1")


class NoSuchObject:
    pass


class EndOfMibView:
    pass


def remote_column(column):
    return f"{lldp.REMOTE_BASE}.{column}"


def table(count=1, chassis=None, *, port=16, time_mark=1):
    """Complete LLDP rows (six requested columns, not six neighbors)."""
    result = {lldp.LOCAL_PORT_ID: [(f"{lldp.LOCAL_PORT_ID}.{i}", f"gigabitEthernet 1/0/{i}")
                                  for i in sorted({1, port})]}
    for col in lldp.REMOTE_FIELDS:
        result[remote_column(col)] = []
    for i in range(1, count + 1):
        values = {4: "4", 5: chassis if chassis is not None else f"02:00:00:00:00:{i:02X}",
                  6: "5", 7: "eth0", 8: "LAN", 9: f"neighbor-{i}"}
        for col, value in values.items():
            base = remote_column(col)
            result[base].append((f"{base}.{time_mark}.{port}.{i}", value))
    return result


class LldpStatusTests(unittest.IsolatedAsyncioTestCase):
    async def read(self, rows, *, errors=None, sleep_on=None, use_bulk=True,
                   timeout=1.0, end_of_mib=False):
        module = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        module.ContextData = lambda: None
        module.ObjectIdentity = lambda value: value
        module.ObjectType = lambda value: value
        calls = []
        closed = []
        errors = errors or {}

        async def walk(kind, obj, kwargs):
            self.assertFalse(kwargs["lookupMib"])
            self.assertFalse(kwargs["lexicographicMode"])
            calls.append((kind, obj))
            try:
                if sleep_on == (kind, obj):
                    await asyncio.sleep(2)
                data = rows.get(obj, [])
                if errors.get((kind, obj)) == "empty":
                    data = []
                if errors.get((kind, obj)) == "partial":
                    yield (None, None, None, data[:1])
                    yield ("error", None, None, [])
                    return
                if errors.get((kind, obj)) == "error":
                    yield ("error", None, None, [])
                    return
                if errors.get((kind, obj)) == "unsupported":
                    yield (None, None, None, [(obj + ".1", NoSuchObject())])
                    return
                for offset in range(0, len(data), 12 if kind == "bulk" else 1):
                    yield (None, None, None, data[offset:offset + (12 if kind == "bulk" else 1)])
                if end_of_mib:
                    yield (None, None, None, [(obj, EndOfMibView())])
                else:
                    yield (None, None, None, [("9.0.0", "outside-column")])
            finally:
                closed.append((kind, obj))

        async def walk_cmd(engine, user, target, context, obj, **kwargs):
            stream = walk("next", obj, kwargs)
            try:
                async for result in stream:
                    yield result
            finally:
                await stream.aclose()

        async def bulk_walk_cmd(engine, user, target, context, non_repeaters, repetitions,
                                obj, **kwargs):
            self.assertEqual(non_repeaters, 0)
            self.assertEqual(repetitions, 12)
            stream = walk("bulk", obj, kwargs)
            try:
                async for result in stream:
                    yield result
            finally:
                await stream.aclose()

        module.walk_cmd = walk_cmd
        if use_bulk:
            module.bulk_walk_cmd = bulk_walk_cmd
        diagnostics = {}
        modules = {"pysnmp": types.ModuleType("pysnmp"),
                   "pysnmp.hlapi": types.ModuleType("pysnmp.hlapi"),
                   "pysnmp.hlapi.v3arch": types.ModuleType("pysnmp.hlapi.v3arch"),
                   "pysnmp.hlapi.v3arch.asyncio": module}
        with patch.dict(sys.modules, modules), patch.object(lldp, "WALK_TIMEOUT", timeout):
            neighbors = await lldp.async_read_lldp(None, None, None, diagnostics)
        self.assertCountEqual(calls, closed)
        return neighbors, diagnostics, calls

    async def test_successful_empty_table(self):
        for end_of_mib in (False, True):
            with self.subTest(end_of_mib=end_of_mib):
                neighbors, diagnostics, _ = await self.read(table(0), end_of_mib=end_of_mib)
                self.assertEqual(neighbors, [])
                self.assertEqual(diagnostics["status"], "empty")

    async def test_port_16_is_preserved(self):
        neighbors, diagnostics, _ = await self.read(table())
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(neighbors[0]["local_port_number"], "16")
        self.assertEqual(neighbors[0]["local_port_id"], "gigabitEthernet 1/0/16")

    async def test_raw_chassis_formats_match_reported_router(self):
        raw = bytes.fromhex(ROUTER.replace(":", ""))
        for chassis in (Octets(raw), raw, Octets(ROUTER.encode("ascii")),
                        "0x02F20891DABD", "02-f2-08-91-da-bd",
                        "02f2.0891.dabd", "02F20891DABD", ROUTER):
            with self.subTest(chassis=repr(chassis)):
                neighbors, diagnostics, _ = await self.read(table(chassis=chassis, port=1))
                self.assertEqual(diagnostics["status"], "ok")
                self.assertEqual(neighbors[0]["chassis_id"], ROUTER)
                matched = matcher.match_lldp_neighbors(neighbors, {ROUTER: {"mac": ROUTER}})
                self.assertEqual(matched[0]["matched_mac"], ROUTER)
                self.assertEqual(matched[0]["local_port_number"], "1")

    async def test_binary_router_uplink_reaches_network_center(self):
        # Synthetic topology fixture reproduces the reported port distribution.
        # Neither the contributor's identifiers nor an inferred LLDP link are used.
        import test_snmp_mesh_attachment as attachment
        from importlib import import_module

        fixture = attachment.SnmpMeshAttachmentTests()
        fixture.setUp()
        model = import_module(attachment.PKG + ".topology.model")
        for uplink, repeater_port in ((16, 1), (1, 15)):
            with self.subTest(uplink=uplink, repeater_port=repeater_port):
                fixture.setUp()
                if uplink == 1:
                    # Move the old uplink to port 1, the repeater to port 15,
                    # and the former access device on port 15 to port 17.
                    changes = {16: 1, 1: 15, 15: 17}
                    for row in fixture.fdb[attachment.S]:
                        old_port = int(row["bridge_port"]) - 49000
                        new_port = changes.get(old_port, old_port)
                        row["bridge_port"] = str(49000 + new_port)
                        row["interface_name"] = attachment.interface(new_port)
                rows = table(chassis=Octets(bytes.fromhex(attachment.R.replace(":", ""))),
                             port=uplink)
                rows[lldp.LOCAL_PORT_ID] = [(f"{lldp.LOCAL_PORT_ID}.{i}", attachment.interface(i))
                                           for i in sorted({uplink, repeater_port})]
                port_id = remote_column(7)
                rows[port_id] = [(rows[port_id][0][0], "LAN:3")]
                # Only the router has an actual LLDP advertisement. AVM
                # remains the authoritative source for the repeater's WLAN.
                neighbors, diagnostics, _ = await self.read(rows)
                self.assertEqual(diagnostics["status"], "ok")
                matched = matcher.match_lldp_neighbors(neighbors, fixture.hosts)
                fixture.lldp[attachment.S] = model.build_lldp_links(attachment.S, matched)
                self.assertEqual(len(fixture.lldp[attachment.S]), 1)
                self.assertEqual(fixture.lldp[attachment.S][0]["source_port_number"], str(uplink))
                snapshot = fixture.snapshot()
                result = attachment.center.build_network_center(
                    fixture.hosts, snapshot, {}, fixture.mesh)
                groups = {group["component_id"]: group["device_ids"] for group in result["groups"]}
                self.assertEqual(set(groups[attachment.S]), set(attachment.WIRED))
                self.assertTrue(any(
                    {edge["source"], edge["target"]} == {attachment.R, attachment.S}
                    and edge["physical_link_confirmed"] for edge in result["component_edges"]))
                for client in attachment.WLAN:
                    self.assertEqual(fixture.resolve(client)["connection_type"], "wlan")

    async def test_non_mac_subtype_remains_unmatched(self):
        rows = table(chassis=ROUTER)
        base = remote_column(4)
        rows[base] = [(rows[base][0][0], "7")]
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        matched = matcher.match_lldp_neighbors(neighbors, {ROUTER: {"mac": ROUTER}})
        self.assertEqual(matched[0]["match_status"], "unmatched")

    async def test_malformed_mac_never_publishes_a_snapshot(self):
        for value in (Octets(bytes.fromhex("02F20891DA")), "0x02F20891DABD99",
                      "02:F2:0891:DA:BD", "name", ""):
            with self.subTest(value=repr(value)):
                neighbors, diagnostics, _ = await self.read(table(chassis=value))
                self.assertEqual(neighbors, [])
                self.assertEqual(diagnostics["status"], "incomplete")

    async def test_binary_port_mac_is_canonicalized_for_mac_subtype(self):
        rows = table()
        subtype, port_id = remote_column(6), remote_column(7)
        rows[subtype] = [(rows[subtype][0][0], "3")]
        rows[port_id] = [(rows[port_id][0][0], Octets(bytes.fromhex("020000000012")))]
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(neighbors[0]["port_id"], "02:00:00:00:00:12")

    async def test_large_complete_table_reads_only_needed_columns(self):
        rows = table(lldp.MAX_NEIGHBORS)
        self.assertGreater(sum(len(v) for v in rows.values()), 64)
        neighbors, diagnostics, calls = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(diagnostics["remote_rows_count"], lldp.MAX_NEIGHBORS)
        self.assertEqual(len(neighbors), lldp.MAX_NEIGHBORS)
        self.assertEqual(calls, [("bulk", lldp.LOCAL_PORT_ID)] +
                         [("bulk", remote_column(col)) for col in lldp.REMOTE_FIELDS])

    async def test_eight_distinct_neighbors_with_24_local_ports(self):
        rows = table(8)
        rows[lldp.LOCAL_PORT_ID] = [(f"{lldp.LOCAL_PORT_ID}.{i}", f"gigabitEthernet 1/0/{i}")
                                   for i in range(1, 25)]
        for col in lldp.REMOTE_FIELDS:
            base = remote_column(col)
            rows[base] = [(f"{base}.1.{i}.{i}", value)
                          for i, (_, value) in enumerate(rows[base], 1)]
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(diagnostics["local_ports_count"], 24)
        self.assertEqual(len(neighbors), 8)
        self.assertEqual({n["local_port_number"] for n in neighbors}, {str(i) for i in range(1, 9)})

    async def test_exact_local_row_limit_is_valid(self):
        rows = table()
        rows[lldp.LOCAL_PORT_ID] = [(f"{lldp.LOCAL_PORT_ID}.{i}", str(i))
                                   for i in range(1, lldp.MAX_ROWS + 1)]
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(diagnostics["local_ports_count"], lldp.MAX_ROWS)
        self.assertEqual(neighbors[0]["local_port_id"], "16")

    async def test_excess_neighbors_or_local_rows_are_incomplete(self):
        rows = table(lldp.MAX_NEIGHBORS + 1)
        neighbors, diagnostics, calls = await self.read(rows)
        self.assertEqual(neighbors, [])
        self.assertEqual(diagnostics["status"], "incomplete")
        self.assertEqual(diagnostics["failed_phase"], "remote")
        self.assertNotIn(("next", remote_column(4)), calls)
        rows = table()
        rows[lldp.LOCAL_PORT_ID] = [(f"{lldp.LOCAL_PORT_ID}.{i}", str(i))
                                   for i in range(1, lldp.MAX_ROWS + 2)]
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(neighbors, [])
        self.assertEqual(diagnostics["failed_phase"], "local_ports")
        self.assertEqual(diagnostics["status"], "incomplete")

    async def test_sparse_optional_columns_are_allowed(self):
        rows = table()
        rows[remote_column(8)] = []
        rows[remote_column(9)] = []
        neighbors, diagnostics, _ = await self.read(rows)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(len(neighbors), 1)
        self.assertNotIn("system_name", neighbors[0])

    async def test_missing_chassis_or_inconsistent_index_is_incomplete(self):
        for case in ("missing", "changed-time-mark", "duplicate-oid", "duplicate-advertisement",
                     "malformed-index", "orphan-optional-row"):
            with self.subTest(case=case):
                rows = table()
                base = remote_column(5)
                if case == "missing":
                    rows[base] = []
                elif case == "changed-time-mark":
                    rows[base] = [(f"{base}.2.16.1", ROUTER)]
                elif case == "duplicate-oid":
                    rows[base] *= 2
                elif case == "duplicate-advertisement":
                    for col in lldp.REMOTE_FIELDS:
                        b = remote_column(col)
                        rows[b].append((f"{b}.2.16.1", rows[b][0][1]))
                elif case == "malformed-index":
                    rows[base] = [(f"{base}.1.16", ROUTER)]
                else:
                    name = remote_column(9)
                    rows[name].append((f"{name}.2.16.1", "another observation"))
                neighbors, diagnostics, _ = await self.read(rows)
                self.assertEqual(neighbors, [])
                self.assertEqual(diagnostics["status"], "incomplete")
                self.assertEqual(diagnostics["failed_phase"], "remote")

    async def test_legacy_fallback_discards_partial_bulk_and_stays_sequential(self):
        base = remote_column(5)
        rows = table(2)
        neighbors, diagnostics, calls = await self.read(
            rows, errors={("bulk", base): "partial"})
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(len(neighbors), 2)
        self.assertEqual(calls, [("bulk", lldp.LOCAL_PORT_ID), ("bulk", remote_column(4)),
                                ("bulk", base), ("next", base)] +
                         [("next", remote_column(col)) for col in (6, 7, 8, 9)])

    async def test_empty_bulk_response_does_not_erase_real_neighbor(self):
        base = remote_column(4)
        neighbors, diagnostics, calls = await self.read(
            table(), errors={("bulk", base): "empty"})
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(len(neighbors), 1)
        self.assertIn(("next", base), calls)
        self.assertNotIn(("bulk", remote_column(5)), calls)

    async def test_unconfirmed_empty_bulk_is_not_success(self):
        base = remote_column(4)
        neighbors, diagnostics, _ = await self.read(
            table(), errors={("bulk", base): "empty", ("next", base): "error"})
        self.assertEqual(neighbors, [])
        self.assertEqual(diagnostics["status"], "snmp_error")
        self.assertEqual(diagnostics["failed_phase"], "remote")

    async def test_without_getbulk_support(self):
        neighbors, diagnostics, calls = await self.read(table(), use_bulk=False)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(len(neighbors), 1)
        self.assertTrue(all(kind == "next" for kind, _ in calls))

    async def test_failed_walks_never_look_like_empty_success(self):
        for base, phase in ((lldp.LOCAL_PORT_ID, "local_ports"), (remote_column(5), "remote")):
            for failure in ("error", "partial", "unsupported"):
                with self.subTest(phase=phase, failure=failure):
                    neighbors, diagnostics, _ = await self.read(table(),
                        errors={(kind, base): failure for kind in ("bulk", "next")})
                    self.assertEqual(neighbors, [])
                    self.assertEqual(diagnostics["status"], "snmp_error")
                    self.assertEqual(diagnostics["failed_phase"], phase)

    async def test_timeout_remains_bounded_across_bulk_and_fallback(self):
        base = remote_column(5)
        for errors, sleep_on in (({}, ("next", base)),
                                 ({("bulk", base): "error"}, ("next", base))):
            with self.subTest(errors=errors):
                neighbors, diagnostics, _ = await self.read(
                    table(), errors=errors, sleep_on=sleep_on,
                    use_bulk=bool(errors), timeout=.05)
                self.assertEqual(neighbors, [])
                self.assertEqual(diagnostics["status"], "timeout")
                self.assertEqual(diagnostics["failed_phase"], "remote")
                self.assertLess(diagnostics["duration_ms"], 500)

    async def test_bulk_timeout_falls_back_within_same_deadline(self):
        base = remote_column(4)
        neighbors, diagnostics, calls = await self.read(
            table(), sleep_on=("bulk", base), timeout=.2)
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(len(neighbors), 1)
        self.assertIn(("next", base), calls)
        self.assertLess(diagnostics["duration_ms"], 250)


if __name__ == "__main__":
    unittest.main()
