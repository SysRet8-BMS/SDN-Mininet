"""POX controller for ARP interception, reply synthesis, and host learning."""

from collections import defaultdict
from dataclasses import dataclass
import time

from pox.core import core
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import EthAddr, IPAddr
from pox.lib.packet.arp import arp
from pox.lib.packet.ethernet import ETHER_BROADCAST, ethernet
from pox.lib.packet.ipv4 import ipv4
from pox.lib.util import dpid_to_str

from controller.arp_logic import build_arp_reply, learn_host, resolve_ipv4_output

log = core.getLogger()


@dataclass
class LearnedHost:
    ip: IPAddr
    mac: EthAddr
    port: int
    updated_at: float


class ArpAwareSwitch(object):
    """Single-switch learning state with controller-driven ARP handling."""

    def __init__(self, connection):
        self.connection = connection
        self.dpid = connection.dpid
        self.hosts = {}
        self.mac_to_port = {}
        connection.addListeners(self)
        self._install_base_flows()
        log.info("Controller attached to %s", dpid_to_str(self.dpid))

    def _install_base_flows(self):
        """Send ARP and first-hop IPv4 traffic to the controller."""
        self.connection.send(of.ofp_flow_mod(command=of.OFPFC_DELETE))

        arp_flow = of.ofp_flow_mod()
        arp_flow.priority = 200
        arp_flow.match.dl_type = ethernet.ARP_TYPE
        arp_flow.actions.append(of.ofp_action_output(port=of.OFPP_CONTROLLER))
        self.connection.send(arp_flow)

        ipv4_flow = of.ofp_flow_mod()
        ipv4_flow.priority = 50
        ipv4_flow.match.dl_type = ethernet.IP_TYPE
        ipv4_flow.actions.append(of.ofp_action_output(port=of.OFPP_CONTROLLER))
        self.connection.send(ipv4_flow)

    def _learn(self, ip_addr, mac_addr, port):
        learn_host(self.hosts, str(ip_addr), str(mac_addr), port)
        self.mac_to_port[str(mac_addr)] = port
        log.info(
            "Learned host on %s: ip=%s mac=%s port=%s",
            dpid_to_str(self.dpid),
            ip_addr,
            mac_addr,
            port,
        )

    def _packet_out(self, data, port, in_port=None):
        msg = of.ofp_packet_out()
        msg.data = data
        if in_port is not None:
            msg.in_port = in_port
        msg.actions.append(of.ofp_action_output(port=port))
        self.connection.send(msg)

    def _flood(self, event, reason):
        log.info("%s flood: %s", dpid_to_str(self.dpid), reason)
        self._packet_out(event.ofp, of.OFPP_FLOOD, in_port=event.port)

    def _send_arp_reply(self, request_packet, request_payload, reply_spec):
        reply = arp()
        reply.hwtype = arp.HW_TYPE_ETHERNET
        reply.prototype = arp.PROTO_TYPE_IP
        reply.hwlen = 6
        reply.protolen = 4
        reply.opcode = arp.REPLY
        reply.hwsrc = EthAddr(reply_spec.target_mac)
        reply.hwdst = EthAddr(reply_spec.requester_mac)
        reply.protosrc = IPAddr(reply_spec.target_ip)
        reply.protodst = IPAddr(reply_spec.requester_ip)

        frame = ethernet()
        frame.type = ethernet.ARP_TYPE
        frame.src = EthAddr(reply_spec.target_mac)
        frame.dst = request_packet.src
        frame.payload = reply

        log.info(
            "%s answered ARP request: %s is-at %s",
            dpid_to_str(self.dpid),
            request_payload.protodst,
            reply.hwsrc,
        )
        self._packet_out(frame.pack(), of.OFPP_IN_PORT, in_port=reply_spec.out_port)

    def _install_ipv4_flow(self, event, packet, destination_port):
        msg = of.ofp_flow_mod()
        msg.priority = 300
        msg.idle_timeout = 60
        msg.hard_timeout = 180
        msg.match = of.ofp_match.from_packet(packet, event.port)
        msg.actions.append(of.ofp_action_output(port=destination_port))
        msg.data = event.ofp
        self.connection.send(msg)

    def _handle_arp(self, event, packet):
        arp_payload = packet.find("arp")
        if arp_payload is None:
            return

        if arp_payload.protosrc:
            self._learn(arp_payload.protosrc, arp_payload.hwsrc, event.port)

        if arp_payload.opcode == arp.REQUEST:
            reply_spec = build_arp_reply(
                self.hosts,
                str(arp_payload.protosrc),
                str(arp_payload.hwsrc),
                str(arp_payload.protodst),
                event.port,
            )
            if reply_spec is not None:
                self._send_arp_reply(packet, arp_payload, reply_spec)
                return
            self._flood(event, "unknown ARP target %s" % (arp_payload.protodst,))
            return

        if arp_payload.opcode == arp.REPLY:
            destination_port = self.mac_to_port.get(str(packet.dst))
            if destination_port is not None:
                log.info(
                    "%s forwarded ARP reply for %s via port %s",
                    dpid_to_str(self.dpid),
                    arp_payload.protodst,
                    destination_port,
                )
                self._packet_out(event.ofp, destination_port, in_port=event.port)
                return
            self._flood(event, "ARP reply destination not learned")

    def _handle_ipv4(self, event, packet):
        ipv4_payload = packet.find("ipv4")
        if ipv4_payload is None:
            return

        self._learn(ipv4_payload.srcip, packet.src, event.port)
        destination_port = resolve_ipv4_output(self.hosts, str(ipv4_payload.dstip))
        if destination_port is None:
            self._flood(event, "unknown IPv4 destination %s" % (ipv4_payload.dstip,))
            return
        if destination_port == event.port:
            log.warning(
                "%s dropping IPv4 packet with same ingress/egress port for %s",
                dpid_to_str(self.dpid),
                ipv4_payload.dstip,
            )
            return

        log.info(
            "%s installing IPv4 flow: %s -> %s out port %s",
            dpid_to_str(self.dpid),
            ipv4_payload.srcip,
            ipv4_payload.dstip,
            destination_port,
        )
        self._install_ipv4_flow(event, packet, destination_port)

    def _handle_PacketIn(self, event):
        packet = event.parsed
        if not packet.parsed:
            log.warning("%s ignored malformed packet", dpid_to_str(self.dpid))
            return
        if packet.type == ethernet.LLDP_TYPE:
            return

        if isinstance(packet.next, arp):
            self._handle_arp(event, packet)
            return
        if isinstance(packet.next, ipv4):
            self._handle_ipv4(event, packet)
            return

        self._flood(event, "unhandled ethertype 0x%04x" % (packet.type,))


class ArpController(object):
    """Registers switch handlers as they connect."""

    def __init__(self):
        core.openflow.addListeners(self)
        self.switches = {}

    def _handle_ConnectionUp(self, event):
        self.switches[event.dpid] = ArpAwareSwitch(event.connection)


def launch():
    core.registerNew(ArpController)
