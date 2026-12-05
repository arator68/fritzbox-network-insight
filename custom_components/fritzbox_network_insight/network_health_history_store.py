"""Entry-scoped storage for bounded health episodes; no recorder entities."""
import asyncio
from copy import deepcopy
import logging

from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .network_health_history import HealthHistory, MAX_EPISODES, _stamp

_LOGGER = logging.getLogger(__name__)
SAVE_DELAY = 10


class HealthHistoryStore:
    def __init__(self, hass, entry_id):
        self._hass = hass
        self._key = f"{DOMAIN}.health_history.{entry_id}"
        self._store = Store(hass, 1, self._key, atomic_writes=True)
        self.history = HealthHistory()
        self.persistent = True
        self._pending = False
        self._write_lock = asyncio.Lock()
        self._saving = False

    async def async_load(self):
        try:
            data = await self._store.async_load()
            if data is not None and (not isinstance(data, dict) or not isinstance(data.get("records"), list)):
                raise ValueError("Invalid health history store")
            self.history = HealthHistory(data.get("records") if data else None)
        except Exception:
            # Do not overwrite an unreadable store with an empty runtime history.
            self.persistent = False
            _LOGGER.exception("Could not load Network Health history; using runtime history")

    def _data(self):
        return {"records": deepcopy(self.history.records)}

    def observe(self, observations, now):
        self.history.observe(observations, now)
        if self.history.dirty:
            if self.persistent:
                if not self._saving:
                    self._store.async_delay_save(self._data, SAVE_DELAY)
                self._pending = True
            self.history.dirty = False
        return {**self.history.snapshot(), "persistent": self.persistent}

    def snapshot(self):
        return {**self.history.snapshot(), "persistent": self.persistent}

    async def async_clear_resolved(self):
        """Remove completed episodes only, persist immediately; never erase open evidence."""
        async with self._write_lock:
            if not self.persistent:
                raise RuntimeError("Health history storage unavailable")
            removed = [row for row in self.history.records if row["state"] == "resolved"]
            self.history.records = [row for row in self.history.records
                                    if row["state"] != "resolved"]
            if removed or self._pending:
                self._pending = True
                try:
                    await self._async_save_pending(verify=True)
                except Exception:
                    # Restore completed episodes without undoing new observations
                    # that arrived during storage I/O. Respect the existing bound.
                    opened = [row for row in self.history.records if row["state"] != "resolved"]
                    resolved = sorted(
                        [row for row in self.history.records if row["state"] == "resolved"] + removed,
                        key=lambda row: _stamp(row["changed_at"]), reverse=True)
                    self.history.records = opened + resolved[:MAX_EPISODES - len(opened)]
                    self._pending = True
                    self._store.async_delay_save(self._data, SAVE_DELAY)
                    raise
            return len(removed)

    async def _async_save_pending(self, *, verify=False):
        data = self._data()
        # Observations can continue while storage is awaiting I/O; delay
        # scheduling their writes until this explicit write has finished.
        self._saving = True
        try:
            await self._store.async_save(data)
            if verify:
                # HA Store may log a write error without raising. A separate
                # reader has no pending write that could mask a disk failure.
                reader = Store(self._hass, 1, self._key, read_only=True)
                if await reader.async_load() != data:
                    raise OSError("Health history storage verification failed")
            self._pending = self._data() != data
        finally:
            self._saving = False
        if self._pending:
            self._store.async_delay_save(self._data, SAVE_DELAY)

    async def async_flush(self):
        async with self._write_lock:
            if self.persistent and self._pending:
                try:
                    await self._async_save_pending()
                except Exception:
                    _LOGGER.exception("Could not flush Network Health history")
