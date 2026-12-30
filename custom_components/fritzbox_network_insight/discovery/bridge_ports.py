"""Resolve reported bridge ports without deriving them from ifIndex offsets."""
from collections import defaultdict
import re

# An explicit Ethernet/port label or a complete numeric slot/port path.
# Plain numeric interface names, VLANs, LAGs and arbitrary suffixes do not
# establish a physical port number. Accept the reported copper medium suffix
# only on an explicit port label, not a bare numeric path.
_PORT = re.compile(
    r"(?:(?:[a-z0-9][a-z0-9.-]*ethernet|ethernet|eth|ge|xe|te|tw|gi|fa|port)\s*"
    r"([0-9]+(?:/[0-9]+){0,3})(?:\s*:\s*copper)?|"
    r"([0-9]+(?:/[0-9]+){1,3}))",
    re.IGNORECASE | re.ASCII,
)


def _positive(value):
    text = str(value)
    if not re.fullmatch(r"[0-9]{1,10}", text):
        return None
    number = int(text)
    return number if 0 < number < 2**31 else None


def resolve_bridge_ports(bridge_rows, name_rows):
    """Return exact bridge mappings and narrowly corroborated port aliases.

    Some agents index dot1dBasePortIfIndex by ifIndex itself, but report a
    physical port number in the FDB. Only an observed self-indexed row and
    a unique explicit ifName can establish an additional mapping. Standard
    bridge mappings always take precedence; ambiguous rows never get aliases.
    All returned values are canonical decimal strings, independent of order.
    """
    raw = defaultdict(list)
    names = defaultdict(list)
    for port, index in bridge_rows:
        port, index = _positive(port), _positive(index)
        if port is not None:
            raw[port].append(index)
    for index, name in name_rows:
        index = _positive(index)
        if index is not None:
            names[index].append(str(name).strip())

    exact = {port: indices[0] for port, indices in raw.items()
             if len(indices) == 1 and indices[0] is not None}
    candidates = defaultdict(set)
    for index, reported_names in names.items():
        for name in reported_names:
            match = _PORT.fullmatch(name)
            if match:
                path = match.group(1) or match.group(2)
                port = _positive(path.rsplit("/", 1)[-1])
                if port is not None and port <= 65535:
                    candidates[port].add(index)

    aliases = {}
    for port, indices in candidates.items():
        if port in raw or len(indices) != 1:
            continue
        index = next(iter(indices))
        if (index <= 1000 or port >= index or exact.get(index) != index
                or len(names[index]) != 1
                or any(other != index and index in values
                       for other, values in raw.items())):
            continue
        aliases[port] = index

    return ({str(port): str(index) for port, index in exact.items()},
            {str(port): str(index) for port, index in aliases.items()})
