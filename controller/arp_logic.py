"""Pure-Python helpers for ARP controller decisions."""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class HostRecord:
    ip: str
    mac: str
    port: int


@dataclass(frozen=True)
class ArpReplySpec:
    requester_ip: str
    requester_mac: str
    target_ip: str
    target_mac: str
    out_port: int


def learn_host(table: Dict[str, HostRecord], ip: str, mac: str, port: int) -> HostRecord:
    """Store the freshest observation for a host."""
    record = HostRecord(ip=ip, mac=mac, port=port)
    table[ip] = record
    return record


def build_arp_reply(table: Dict[str, HostRecord], requester_ip: str, requester_mac: str,
                    target_ip: str, in_port: int) -> Optional[ArpReplySpec]:
    """Return the ARP reply parameters when the target is known."""
    target = table.get(target_ip)
    if target is None:
        return None

    return ArpReplySpec(
        requester_ip=requester_ip,
        requester_mac=requester_mac,
        target_ip=target.ip,
        target_mac=target.mac,
        out_port=in_port,
    )


def resolve_ipv4_output(table: Dict[str, HostRecord], destination_ip: str) -> Optional[int]:
    """Return the switch output port for a learned IPv4 destination."""
    destination = table.get(destination_ip)
    if destination is None:
        return None
    return destination.port
