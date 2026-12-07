"""Bounded direct SNMP GETs for previously verified resource instances."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from .resource_monitoring_model import read_oids, evaluate
from .snmp_columns import EXCEPTION_VALUES

DIRECT_TIMEOUT = 12
BATCH_SIZE = 16


async def collect_direct(plan, read):
    observations = {}
    oids = read_oids(plan)
    for offset in range(0, len(oids), BATCH_SIZE):
        requested = oids[offset:offset + BATCH_SIZE]
        rows = await read(requested)
        seen = set()
        duplicates = set()
        for oid, raw in rows:
            oid = str(oid).lstrip(".")
            if oid not in requested:
                continue
            if oid in seen:
                duplicates.add(oid)
                continue
            seen.add(oid)
            if type(raw).__name__ not in EXCEPTION_VALUES:
                observations[oid] = str(raw)
        for oid in duplicates:
            observations.pop(oid, None)
    values = evaluate(plan, observations)
    return {
        "result": ("ok" if len(values) == len(plan) and values else
                   "partial" if values else "no_readable_values"),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "values": values,
    }


async def async_direct_resource_session(engine, user, target, plan):
    from pysnmp.hlapi.v3arch.asyncio import ContextData, ObjectIdentity, ObjectType, get_cmd

    async def read(oids):
        try:
            error, status, _, bindings = await asyncio.wait_for(
                get_cmd(engine, user, target, ContextData(),
                        *(ObjectType(ObjectIdentity(oid)) for oid in oids),
                        lookupMib=False), 2)
            if error or status:
                return []
            return list(bindings)
        except TimeoutError:
            return []
        except Exception:
            return []

    return await collect_direct(plan, read)
