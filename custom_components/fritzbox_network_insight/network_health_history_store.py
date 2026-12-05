"""Entry-scoped storage for bounded health episodes; no recorder entities."""
from copy import deepcopy
import logging

from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .network_health_history import HealthHistory

_LOGGER = logging.getLogger(__name__)
SAVE_DELAY = 10


class HealthHistoryStore:
    def __init__(self, hass, entry_id):
        self._store = Store(hass, 1, f"{DOMAIN}.health_history.{entry_id}")
        self.history = HealthHistory()
        self.persistent = True
        self._pending = False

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
                self._store.async_delay_save(self._data, SAVE_DELAY)
                self._pending = True
            self.history.dirty = False
        return {**self.history.snapshot(), "persistent": self.persistent}

    async def async_flush(self):
        if self.persistent and self._pending:
            try:
                # Store serializes writes and cancels its pending delayed save.
                await self._store.async_save(self._data())
                self._pending = False
            except Exception:
                _LOGGER.exception("Could not flush Network Health history")
