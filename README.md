# ARP Handling in SDN Networks with Mininet and POX

This project implements the assignment topic "ARP Handling in SDN Networks" using a Mininet topology and a POX SDN controller. The controller intercepts ARP traffic, learns host identity from packet-in events, generates ARP replies for known hosts, floods unknown ARP lookups, and installs explicit OpenFlow rules for learned IPv4 traffic.

## Problem Statement

The objective is to demonstrate controller-switch interaction, explicit match-action flow rules, and observable network behavior for ARP handling inside an SDN environment. The controller must process `packet_in` events, learn hosts dynamically, respond to ARP requests when possible, and preserve communication between Mininet hosts.

## Project Structure

- `controller/arp_controller.py`: POX controller logic for ARP interception, reply synthesis, host learning, and IPv4 flow installation.
- `vendor/pox/ext/cn_arp_controller.py`: Thin POX entrypoint that loads the project controller as an `ext` component.
- `controller/arp_logic.py`: Pure-Python decision helpers used by the controller and unit tests.
- `topology/arp_topology.py`: One-switch, three-host Mininet topology with fixed IP/MAC addressing.
- `tests/test_arp_logic.py`: Regression checks for ARP reply generation and IPv4 forwarding decisions.
- `scripts/run_controller.sh`: Launches POX with the custom controller component.
- `scripts/run_demo.sh`: Launches Mininet against the controller.
- `scripts/validate_demo.py`: Runs both required scenarios non-interactively and writes validation artifacts.
- `artifacts/`: Execution logs and validation evidence.

## Setup

1. Ensure Open vSwitch and Mininet are installed.
2. Clone this repository.
3. Start the POX controller:

```bash
./scripts/run_controller.sh
```

4. In another terminal, launch Mininet:

```bash
./scripts/run_demo.sh
```

## Controller Behavior

- Installs explicit flow rules that send ARP and first-hop IPv4 packets to the controller.
- Learns host IP, MAC, and ingress port from ARP and IPv4 traffic.
- Generates ARP replies directly from the controller when the requested IP is already known.
- Floods unknown ARP requests to support discovery.
- Installs exact-match IPv4 forwarding rules after the destination host has been learned.

## Test Scenarios

### Scenario 1: Learned Host ARP Resolution

1. From the Mininet CLI, run `h1 ping -c 1 h2`.
2. The controller learns `h1` and `h2`.
3. ARP for a learned target is answered directly by the POX controller.
4. IPv4 forwarding flow entries are installed for the learned destination.

Expected result: `h1` receives an ARP reply, ping succeeds, and `ovs-ofctl dump-flows s1` shows controller-installed IPv4 rules.

### Scenario 2: Unknown Target Handling

1. From the Mininet CLI, clear ARP state with `h1 ip neigh flush all`.
2. Probe an unknown IP, for example `h1 arping -c 2 10.0.0.99`.
3. The controller does not synthesize an ARP reply because the target is not learned.
4. The ARP request is flooded instead.

Expected result: no ARP reply is received for `10.0.0.99`, and controller logs show flood behavior for an unknown target.

## Validation

Run the unit tests:

```bash
python3 -m unittest tests.test_arp_logic
```

Run the automated live validation:

```bash
sudo python3 scripts/validate_demo.py
```

For flow-table inspection during the live demo:

```bash
sudo ovs-ofctl dump-flows s1
```

## Proof of Execution

Execution logs and captured outputs should be stored under `artifacts/`. A validated run should include:

- Controller log showing ARP learning and ARP reply generation
- `ping` output for the learned-host scenario
- `iperf` output for a basic host-to-host throughput check
- `arping` output for the unknown-target scenario
- `ovs-ofctl dump-flows s1` output showing the installed flow entries

Because Mininet and Open vSwitch require root privileges, the live validation commands must be executed from a privileged shell on the target machine.

## License

This project is licensed under the GNU General Public License v3. See `LICENSE` for details.
