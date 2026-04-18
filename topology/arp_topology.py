"""Mininet topology for demonstrating ARP handling with a POX controller."""

from mininet.topo import Topo


HOSTS = (
    ("h1", "10.0.0.1/24", "00:00:00:00:00:01"),
    ("h2", "10.0.0.2/24", "00:00:00:00:00:02"),
    ("h3", "10.0.0.3/24", "00:00:00:00:00:03"),
)


class ArpHandlingTopo(Topo):
    """One-switch topology with static host addresses for predictable ARP tests."""

    def build(self):
        switch = self.addSwitch("s1")
        for name, ip_addr, mac_addr in HOSTS:
            host = self.addHost(name, ip=ip_addr, mac=mac_addr)
            self.addLink(host, switch)


topos = {"arp-handling-topo": ArpHandlingTopo}
