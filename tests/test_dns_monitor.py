"""DNS resolver configuration/probes are independent of device and graph state."""
import ast
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import socket
import struct
import subprocess
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/fritzbox_network_insight"


def load_module(file, name):
    spec = importlib.util.spec_from_file_location(name, COMP / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Existing tests load isolated modules without installing Home Assistant.
dns = load_module("dns.py", "dns_identity_test")
source = ast.parse((COMP / "dns_monitor.py").read_text())
source.body = [node for node in source.body if not (isinstance(node, ast.ImportFrom)
                                                    and node.level)]
scope = {"dns_address_owners": dns.dns_address_owners}
exec(compile(source, "<dns_monitor>", "exec"), scope)
monitor = SimpleNamespace(**scope)
history = load_module("network_health_history.py", "dns_health_history_test")


class DnsMonitorTests(unittest.TestCase):
    def test_only_configured_endpoints_not_router_or_internal_proxy(self):
        rows = monitor.configured_targets({"host": "172.30.32.3", "fallback": True,
                                           "locals": ["dns://192.168.178.2"], "servers": []})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["address"], "192.168.178.2")
        self.assertEqual(rows[0]["sources"], ["locals"])
        self.assertTrue(rows[0]["can_probe"])

    def test_ipv6_ports_dedup_and_unsupported_transport(self):
        rows = monitor.configured_targets({"locals": ["dns://192.0.2.2",
            "dns://2001:0db8::1", "dns://[fe80::1]", "dns://0.0.0.0",
            "dns://192.0.2.3:0", "dns://example.com", "dns://127.0.0.1"],
            "servers": ["dns://192.0.2.2:53", "dns://[2001:db8::1]:53",
                        "tls://192.0.2.4", "dns://192.0.2.2:5353"]})
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["sources"], ["locals", "servers"])
        self.assertEqual(rows[1]["address"], "2001:db8::1")
        self.assertFalse(rows[2]["can_probe"])
        self.assertFalse(rows[3]["can_probe"])
        self.assertEqual(rows[4]["port"], 5353)
        with self.assertRaises(ValueError):
            monitor.configured_targets({"locals": []})
        with self.assertRaises(ValueError):
            monitor.configured_targets({"locals": ["dns://192.0.2.2"], "servers": None})

    def test_runtime_resolvers_preserve_local_proxy_and_numeric_addresses(self):
        rows = monitor.resolv_conf_targets("""
# Docker's resolver
nameserver 127.0.0.11
nameserver 127.0.0.53 ; systemd-resolved
nameserver ::1
nameserver ::ffff:127.0.0.1
nameserver 192.0.2.2 # explicit DNS
nameserver 192.0.2.2
nameserver 2001:0db8::1
nameserver fe80::1
nameserver fe80::1%eth0
nameserver 0.0.0.0
nameserver ::
nameserver 224.0.0.1
nameserver ff02::1
nameserver ::ffff:0.0.0.0
nameserver ::ffff:224.0.0.1
nameserver example.com
nameserver 192.0.2.3 garbage
search example.local
options ndots:0
""")
        self.assertEqual([x["address"] for x in rows], [
            "127.0.0.11", "127.0.0.53", "::1", str(monitor.ipaddress.ip_address("::ffff:127.0.0.1")),
            "192.0.2.2", "2001:db8::1", "fe80::1", "fe80::1%eth0"])
        self.assertEqual([x["local_resolver"] for x in rows], [True]*4 + [False]*4)
        self.assertEqual([x["can_probe"] for x in rows], [True]*6 + [False, True])
        self.assertTrue(all(x["sources"] == ["resolv_conf"] for x in rows))
        self.assertEqual(rows[0]["id"], "dns://127.0.0.11:53")
        self.assertEqual(rows[2]["id"], "dns://[::1]:53")
        self.assertEqual(rows[0]["probe_name"], "11.0.0.127.in-addr.arpa")
        self.assertEqual(monitor.resolv_conf_targets("search example.local"), [])

    def test_local_resolver_is_not_identified_with_a_lan_host(self):
        now = datetime.now(timezone.utc)
        target = monitor.resolv_conf_targets("nameserver 127.0.0.11")[0]
        record = {**target, "status": "success", "result": "success",
                  "observed_at": now.isoformat(), "response_ms": 1}
        mac = "00:11:22:33:44:55"
        hosts = {mac: {"mac": mac, "ip_address": "127.0.0.11",
                       "active": True, "display_name": "Not the proxy"}}
        row = monitor.build_dns_view({"items": [record]}, hosts, now, True)["items"][0]
        self.assertTrue(row["local_resolver"])
        self.assertIsNone(row["mac"])
        self.assertEqual(row["name"], "127.0.0.11")

    def packet(self, flags=0x8080, answer=True, transaction=123, address="192.0.2.2"):
        ptr = b"\x06server\x04test\x00"
        return (struct.pack("!6H", transaction, flags, 1, int(answer), 0, 0)
                + monitor._question(monitor.probe_name(address))
                + (b"\xc0\x0c" + struct.pack("!HHIH", 12, 1, 60, len(ptr))
                   + ptr if answer else b""))

    def test_protocol_requires_matching_question_and_valid_answer(self):
        name = monitor.probe_name("192.0.2.2")
        self.assertEqual(name, "2.2.0.192.in-addr.arpa")
        self.assertEqual(monitor.probe_name("192.168.178.2"), "2.178.168.192.in-addr.arpa")
        self.assertEqual(monitor.probe_name("fe80::1%eth0"), monitor.ipaddress.ip_address("fe80::1").reverse_pointer)
        self.assertEqual(monitor._response_result(self.packet(), 123, name), ("success", 0))
        self.assertEqual(monitor._response_result(self.packet(answer=False),123,name), ("no_answer",0))
        self.assertEqual(monitor._response_result(self.packet(flags=0x8083,answer=False),123,name), ("nxdomain",3))
        self.assertEqual(monitor._response_result(self.packet(flags=0x8085,answer=False),123,name), ("refused",5))
        self.assertEqual(monitor._response_result(self.packet(flags=0x8082,answer=False),123,name), ("servfail",2))
        self.assertEqual(monitor._response_result(self.packet(flags=0x8280,answer=False),123,name), ("truncated",0))
        for bad in (self.packet(transaction=321), self.packet()[:-1],
                    self.packet(address="192.0.2.3"),
                    self.packet().replace(b"\xc0\x0c", b"\xc0\xff")):
            with self.assertRaises(ValueError):
                monitor._response_result(bad,123,name)

    def test_udp_target_and_tcp_fallback(self):
        udp, tcp = MagicMock(), MagicMock()
        udp.__enter__.return_value = udp
        tcp.__enter__.return_value = tcp
        udp.recv.return_value = self.packet(flags=0x8280,answer=False)
        answer = self.packet()
        tcp.recv.side_effect = [struct.pack("!H",len(answer)), answer]
        with patch.object(socket,"socket",side_effect=[udp,tcp]), \
            patch.object(socket,"getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_DGRAM,17,"",("192.0.2.2",53))]), \
            patch.object(monitor.secrets,"randbits",return_value=123):
            result = monitor.probe_dns({"address":"192.0.2.2","port":53})
        udp.connect.assert_called_once_with(("192.0.2.2",53))
        tcp.connect.assert_called_once_with(("192.0.2.2",53))
        query = udp.send.call_args.args[0]
        self.assertEqual(struct.unpack_from("!6H", query), (123,0,1,0,0,0))
        self.assertEqual(query[12:], monitor._question("2.2.0.192.in-addr.arpa"))
        self.assertEqual(result["status"],"success")
        self.assertGreaterEqual(result["response_ms"],0)

    def test_negative_answers_prove_reachability_without_external_domain(self):
        for flags, result, code in ((0x8080,"no_answer",0), (0x8083,"nxdomain",3),
                                    (0x8082,"servfail",2), (0x8085,"refused",5)):
            with self.subTest(result=result):
                udp = MagicMock()
                udp.__enter__.return_value = udp
                udp.recv.return_value = self.packet(flags=flags,answer=False,address="192.168.178.2")
                with patch.object(socket,"socket",return_value=udp), \
                    patch.object(socket,"getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_DGRAM,17,"",("192.168.178.2",53))]), \
                    patch.object(monitor.secrets,"randbits",return_value=123):
                    observation=monitor.probe_dns({"address":"192.168.178.2","port":53})
                self.assertEqual(observation["status"], "success")
                self.assertEqual(observation["result"],result)
                self.assertEqual(observation["rcode"],code)
                self.assertEqual(observation["probe_name"],"2.178.168.192.in-addr.arpa")
                self.assertGreaterEqual(observation["response_ms"],0)
                wire=udp.send.call_args.args[0]
                self.assertEqual(wire[2:4],b"\x00\x00")
                self.assertEqual(wire[12:],monitor._question(observation["probe_name"]))

    def test_failed_tcp_does_not_invalidate_truncated_udp_reply(self):
        udp=MagicMock()
        udp.__enter__.return_value=udp
        udp.recv.return_value=self.packet(flags=0x8280,answer=False)
        with patch.object(socket,"socket",side_effect=[udp,OSError()]), \
            patch.object(socket,"getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_DGRAM,17,"",("192.0.2.2",53))]), \
            patch.object(monitor.secrets,"randbits",return_value=123):
            result=monitor.probe_dns({"address":"192.0.2.2","port":53})
        self.assertEqual(result["status"],"success")
        self.assertEqual(result["result"],"truncated")
        self.assertGreaterEqual(result["response_ms"],0)

    def test_timeout_not_a_measurement(self):
        with patch.object(socket,"getaddrinfo",side_effect=TimeoutError):
            result = monitor.probe_dns({"address":"192.0.2.2","port":53})
        self.assertEqual(result["status"],"failed")
        self.assertEqual(result["result"],"no_response")
        self.assertIsNone(result["response_ms"])

    def test_projection_current_mac_only_and_stale_or_failed_scan(self):
        now=datetime.now(timezone.utc)
        addr="192.0.2.2"; mac="00:11:22:33:44:55"
        target=monitor.configured_targets({"locals":["dns://"+addr],"servers":[]})[0]
        record={**target,"status":"success","result":"success","observed_at":now.isoformat(),
                "response_ms":4.1}
        data={"configuration":"success","items":[record]}
        hosts={mac:{"mac":mac,"ip_address":addr,"active":True,"display_name":"Server"}}
        before=deepcopy(hosts)
        view=monitor.build_dns_view(data,hosts,now,True)
        self.assertEqual(view["items"][0]["mac"],mac)
        self.assertEqual(view["items"][0]["name"],"Server")
        self.assertEqual(view["successful"],1)
        self.assertEqual(hosts,before)
        self.assertIsNone(monitor.build_dns_view(data,hosts,now,False)["items"][0]["mac"])
        hosts["B"]={"mac":"B","ip_address":addr,"active":True}
        self.assertIsNone(monitor.build_dns_view(data,hosts,now,True)["items"][0]["mac"])
        stale=monitor.build_dns_view(data,hosts,now+timedelta(minutes=11),True)
        self.assertEqual(stale["unknown"],1)
        self.assertIsNone(stale["items"][0]["response_ms"])

    def test_coordinator_failure_does_not_publish_cached_success(self):
        current=monitor.configured_targets({"locals":["dns://192.0.2.2"],"servers":[]})[0]
        data={"items":[{**current,"status":"success","result":"success","response_ms":4,
                       "observed_at":datetime.now(timezone.utc).isoformat()}]}
        coordinator=SimpleNamespace(dns_monitoring=SimpleNamespace(data=data,last_update_success=False),
                                    data={},last_update_success=True)
        self.assertEqual(monitor.read_dns_view(coordinator)["items"][0]["status"],"unknown")

    def test_health_failure_unknown_and_actual_recovery(self):
        now=datetime.now(timezone.utc)
        service={"id":"dns://192.0.2.2:53","address":"192.0.2.2",
                 "name":"Server","status":"failed","result":"no_response"}
        book=history.HealthHistory()
        def record(service,offset):
            observations=history.collect_observations({"dns":{"items":[service] if service else []}}, {})
            book.observe(observations,now+timedelta(seconds=offset))
        record(service,0)
        self.assertEqual(book.snapshot()["active"],1)
        record(None,1)
        self.assertEqual(book.snapshot()["unconfirmed"],1)
        record({**service,"status":"success","result":"success"},2)
        self.assertEqual(book.snapshot()["resolved"],1)


class SupervisorDnsConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_supervisor_only_read_and_no_router_fallback(self):
        tree=ast.parse((COMP/"dns_monitor_coordinator.py").read_text())
        fn=next(node for node in tree.body if isinstance(node,ast.AsyncFunctionDef)
                and node.name=="async_supervisor_dns_info")
        ns={}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),"<supervisor dns>","exec"),ns)
        read=ns[fn.name]
        self.assertIsNone(await read(SimpleNamespace(config=SimpleNamespace(components=set()))))
        client=SimpleNamespace(send_command=AsyncMock(return_value={
            "result":"ok","data":{"locals":["dns://192.0.2.2"],"servers":[]}}))
        hassio=ModuleType("homeassistant.components.hassio")
        hassio.handler=SimpleNamespace(get_supervisor_passthrough_client=Mock(return_value=client))
        hass=SimpleNamespace(config=SimpleNamespace(components={"hassio"}))
        with patch.dict(sys.modules,{"homeassistant":ModuleType("homeassistant"),
                                    "homeassistant.components":ModuleType("homeassistant.components"),
                                    "homeassistant.components.hassio":hassio}):
            info=await read(hass)
        self.assertEqual(info["locals"],["dns://192.0.2.2"])
        client.send_command.assert_awaited_once_with("/dns/info",method="get",timeout=5)


class DnsMonitorCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tree=ast.parse((COMP/"dns_monitor_coordinator.py").read_text())
        cls=next(node for node in tree.body if isinstance(node,ast.ClassDef))
        self.info=AsyncMock(return_value={"locals":["dns://192.0.2.2"],"servers":["tls://192.0.2.3"]})
        self.read_resolv=Mock(return_value=monitor.resolv_conf_targets(
            "nameserver 127.0.0.11\nnameserver 192.0.2.2"))
        self.probe=Mock(return_value={"status":"success","result":"success","response_ms":1,
                                    "observed_at":datetime.now(timezone.utc).isoformat()})
        async def executor(fn,*args):
            return fn(*args)
        ns={"DataUpdateCoordinator":object,"asyncio":asyncio,"_LOGGER":Mock(),
            "async_supervisor_dns_info":self.info,"configured_targets":monitor.configured_targets,
            "probe_dns":self.probe,"unknown_observation":monitor.unknown_observation,
            "read_resolv_conf_targets":self.read_resolv}
        exec(compile(ast.Module(body=[cls],type_ignores=[]),"<dns coordinator>","exec"),ns)
        self.obj=ns[cls.name].__new__(ns[cls.name])
        self.obj.hass=SimpleNamespace(async_add_executor_job=executor)
        self.obj.data=None

    async def test_only_plain_configured_targets_queried_and_changes_remove_old(self):
        data=await self.obj._async_update_data()
        self.assertEqual(data["configuration"],"success")
        self.probe.assert_called_once()
        self.assertEqual([x["status"] for x in data["items"]],["success","unknown"])
        self.obj.data=data
        self.info.return_value={"locals":[],"servers":[]}
        self.assertEqual((await self.obj._async_update_data())["items"],[])
        self.probe.assert_called_once()

    async def test_without_supervisor_reads_runtime_resolvers(self):
        self.info.return_value = None
        current = await self.obj._async_update_data()
        self.assertEqual(current["configuration"], "success")
        self.read_resolv.assert_called_once_with()
        self.assertEqual(self.probe.call_count, 2)
        self.assertEqual([x["local_resolver"] for x in current["items"]], [True, False])
        self.assertTrue(all(x["status"] == "success" for x in current["items"]))

    async def test_unavailable_runtime_configuration_is_not_guessed(self):
        self.info.return_value = None
        self.read_resolv.return_value = []
        self.assertEqual(await self.obj._async_update_data(),
                         {"configuration": "unavailable", "items": []})
        self.probe.assert_not_called()
        self.read_resolv.side_effect = OSError()
        current = await self.obj._async_update_data()
        self.assertEqual(current, {"configuration": "unknown", "items": []})
        self.probe.assert_not_called()

    async def test_runtime_configuration_failure_invalidates_prior_success(self):
        self.info.return_value = None
        self.obj.data = await self.obj._async_update_data()
        self.read_resolv.side_effect = OSError()
        current = await self.obj._async_update_data()
        self.assertEqual(current["configuration"], "unknown")
        self.assertTrue(all(x["status"] == "unknown" and x["response_ms"] is None
                            for x in current["items"]))
        self.assertEqual(self.probe.call_count, 2)

    async def test_failure_retains_unknown_not_old_success(self):
        self.obj.data=await self.obj._async_update_data()
        self.info.side_effect=OSError()
        current=await self.obj._async_update_data()
        self.assertEqual(current["configuration"],"unknown")
        self.assertTrue(all(x["status"]=="unknown" and x["response_ms"] is None for x in current["items"]))
        self.probe.assert_called_once()
        self.read_resolv.assert_not_called()


class DnsMapTests(unittest.TestCase):
    def test_dns_service_is_separate_backend_rendered_symbol(self):
        www=COMP/"www"
        script=r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
let code=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenterDe|networkCenterEn) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(code,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card.setConfig({map_layout:"holographic"});
const data={network_center:{schema_version:1,nodes:[{id:"R",kind:"router",name:"Router",online:true}],
component_ids:["R"],groups:[{component_id:"R",device_ids:[],device_count:0}],offline_ids:[],unassigned_ids:[],
component_edges:[],layout_rows:[["R"]],stats:{total:1,components:1},dns:{items:[
{id:"dns://192.0.2.2:53",address:"192.0.2.2",name:"<server>",probe_name:"2.2.0.192.in-addr.arpa",status:"failed",result:"no_response",response_ms:null,sources:["locals"]}
]}}};
card._data=data;
const view=card._view(),graph=card._mapGraph(view),g=card._graphGeometry(graph,900,450,1);
assert.equal(graph.nodes.length,1);assert.equal(graph.edges.length,0);
assert.equal(graph.rows[0].length,1);assert(g.positions.has("dns-service:dns://192.0.2.2:53"));
assert(g.positions.get("dns-service:dns://192.0.2.2:53").x<g.positions.get("R").x);
// During startup an independently reported switch may share the upper row.
// DNS has its own slot left of the router, without changing physical rows.
const startup={...graph,rows:[["R","TL"]],nodes:[...graph.nodes,{id:"TL",kind:"switch"}]};
for(const width of [500,900,1920]){
  const layout=card._graphGeometry(startup,width,450,1);
  const dns=layout.positions.get("dns-service:dns://192.0.2.2:53");
  const router=layout.positions.get("R"),sw=layout.positions.get("TL");
  assert(router.x-dns.x>=layout.cardWidth-1e-6);
  assert(sw.x-router.x>=layout.cardWidth-1e-6);
}
assert.equal(startup.rows[0].join(","),"R,TL");
const html=card._mapHtml(view);
assert(html.includes('data-dns-state="offline"'));assert(html.includes('&lt;server&gt;'));
assert(!html.includes('data-edge-index'));assert(html.includes('data-dns-node='));
card._selectedDns=data.network_center.dns.items[0].id;
const details=card._mapHtml(view);
assert(details.includes("2.2.0.192.in-addr.arpa"));assert(details.includes("No response"));assert(details.includes("data-dns-back"));
card._selectedDns=null;
Object.assign(data.network_center.dns.items[0],{status:"success",result:"nxdomain",rcode:3,response_ms:2});
assert(card._mapHtml(card._view()).includes('data-dns-state="online"'));
card._selectedDns=data.network_center.dns.items[0].id;
const negative=card._mapHtml(card._view());
assert(negative.includes("DNS service reachable"));assert(negative.includes("NXDOMAIN"));
card._selectedDns=null;
Object.assign(data.network_center.dns.items[0],{id:"dns://127.0.0.11:53",address:"127.0.0.11",name:"127.0.0.11",local_resolver:true,sources:["resolv_conf"]});
assert(card._mapHtml(card._view()).includes("Local DNS resolver/proxy"));
card._selectedDns=data.network_center.dns.items[0].id;
const local=card._mapHtml(card._view());
assert(local.includes("Actual upstream DNS servers"));
assert(local.includes("HA runtime resolver configuration"));
card._selectedDns=null;
delete data.network_center.dns;
assert(!card._mapHtml(card._view()).includes("data-dns-node="));
"""
        subprocess.run(["node","-e",script,str(www/"fritz-network-insight-map-card.js")],check=True)
