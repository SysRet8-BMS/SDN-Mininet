#!/usr/bin/env python3
"""Run the Mininet demo against the POX controller and store artifacts."""

from pathlib import Path
import subprocess
import sys
import time

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from mininet.log import setLogLevel
from mininet.net import Mininet
from mininet.node import OVSKernelSwitch, RemoteController

from topology.arp_topology import ArpHandlingTopo


ARTIFACTS_DIR = ROOT_DIR / "artifacts"


def write_artifact(name: str, content: str) -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS_DIR / name).write_text(content, encoding="utf-8")


def dump_flows() -> str:
    result = subprocess.run(
        ["ovs-ofctl", "dump-flows", "s1"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def main() -> None:
    setLogLevel("warning")

    net = Mininet(
        topo=ArpHandlingTopo(),
        controller=None,
        switch=OVSKernelSwitch,
        autoSetMacs=False,
        build=False,
    )
    controller = net.addController(
        "c0",
        controller=RemoteController,
        ip="127.0.0.1",
        port=6633,
    )

    scenario_outputs = []
    try:
        net.build()
        controller.start()
        net.start()
        time.sleep(3)

        h1 = net.get("h1")

        scenario_outputs.append("Scenario 1: h1 ping -c 1 10.0.0.2")
        scenario_outputs.append(h1.cmd("ping -c 1 10.0.0.2"))

        scenario_outputs.append("Scenario 2: h1 arping -c 2 -w 3 10.0.0.99")
        scenario_outputs.append(h1.cmd("ip neigh flush all"))
        scenario_outputs.append(h1.cmd("arping -c 2 -w 3 10.0.0.99 || true"))

        write_artifact("mininet_validation.log", "\n".join(scenario_outputs))
        write_artifact("flow_table_s1.txt", dump_flows())
    finally:
        net.stop()


if __name__ == "__main__":
    main()
