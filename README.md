# ARP Handling in SDN Networks using POX and Mininet

Centralized ARP handling project for Software-Defined Networking, implemented with a POX controller and a Mininet test topology.

## One-Line Problem Statement

Design and implement an SDN-based ARP handling system in which the controller intercepts ARP packets, learns host IP-to-MAC mappings, generates proxy ARP replies for known hosts, and validates successful communication in a Mininet network.

## Abstract

In a traditional LAN, ARP resolution relies on broadcast requests, which increases unnecessary traffic and leaves address-resolution logic fully distributed across end hosts. This project shifts ARP handling into the SDN control plane. A POX controller intercepts ARP traffic from OpenFlow switches, maintains a dynamic host discovery table, replies directly to known ARP requests using proxy ARP, and installs reactive unicast forwarding rules for subsequent traffic. The result is a cleaner demonstration of centralized network intelligence, reduced broadcast dependence, and successful communication across both same-switch and inter-switch hosts.

## Objectives

- Intercept ARP requests and replies at the SDN controller
- Learn host IP, MAC, switch, and port information dynamically
- Generate proxy ARP replies when the destination host is already known
- Flood unknown ARP requests only when necessary
- Install reactive unicast flow rules for learned traffic
- Validate communication using `ping`, ARP tables, and flow-table inspection

## Features

- POX controller implementation using OpenFlow 1.0
- Two-switch, five-host Mininet topology
- Proxy ARP support for known destinations
- Dynamic host discovery table
- Reactive L2 forwarding and unicast flow installation
- Validation helper for live demo and report screenshots
- Ready-to-run documentation for Ubuntu or WSL

## Tech Stack

- Controller: POX
- Network Emulator: Mininet
- Virtual Switches: Open vSwitch
- Language: Python 3
- Protocol: OpenFlow 1.0
- Host Resolution Protocol: ARP

## Repository Structure

```text
CN-SDN/
|-- arp_controller.py   # POX controller logic
|-- topology.py         # Mininet topology and demo launcher
|-- validate.py         # Validation helper for tests and screenshots
|-- run.sh              # Convenience launcher script
`-- README.md           # Project documentation
```

## Topology

```text
                   [ POX Controller ]
                          |
                       OpenFlow
                          |
                    +-----s1-----+
                   /   /   |      \
                 h1   h2   h3      s2
                .1    .2   .3     /  \
                                 h4  h5
                                .4   .5
```

### Host Addressing

- `h1` -> `10.0.0.1`, `00:00:00:00:00:01`
- `h2` -> `10.0.0.2`, `00:00:00:00:00:02`
- `h3` -> `10.0.0.3`, `00:00:00:00:00:03`
- `h4` -> `10.0.0.4`, `00:00:00:00:00:04`
- `h5` -> `10.0.0.5`, `00:00:00:00:00:05`

## How It Works

1. An OpenFlow rule on each switch sends all ARP packets to the controller.
2. The controller reads the ARP packet and learns the sender's identity and location.
3. If the requested destination IP is already present in the controller host table, the controller creates and sends a proxy ARP reply.
4. If the destination IP is not known, the controller floods the ARP request.
5. For later Ethernet traffic, the controller behaves like a learning switch and installs unicast flow rules.
6. Communication is validated using host ARP tables, ping tests, and `ovs-ofctl dump-flows`.

## Setup Instructions

### Prerequisites

Install the required tools on Ubuntu or WSL Ubuntu:

```bash
sudo apt update
sudo apt install -y mininet openvswitch-switch git python3
```

Clone POX:

```bash
git clone https://github.com/noxrepo/pox.git ~/pox
```

If your project is stored on Windows at `D:\Amogh Projects\CN-SDN`, open it from WSL using:

```bash
cd "/mnt/d/Amogh Projects/CN-SDN"
```

## Execution

Open two terminals.

### Terminal 1: Start POX Controller

```bash
cd "/mnt/d/Amogh Projects/CN-SDN"
cp arp_controller.py ~/pox/ext/
cd ~/pox
python3 pox.py log.level --INFO arp_controller
```

Expected startup log:

```text
INFO:arp_sdn_controller:ARPController started (transparent=False)
INFO:arp_sdn_controller:ARP SDN controller loaded and waiting for switches
```

### Terminal 2: Start Mininet Topology

```bash
cd "/mnt/d/Amogh Projects/CN-SDN"
sudo python3 topology.py
```

This starts the topology, waits for the controller, runs the validation helper, and then opens the Mininet CLI.

## Manual Demo Commands

Inside the Mininet CLI, run:

```bash
nodes
net
h1 arp -n
h4 arp -n
h1 ping -c 2 10.0.0.2
h1 ping -c 2 10.0.0.4
pingall
sh ovs-ofctl dump-flows s1
sh ovs-ofctl dump-flows s2
h1 arp -n
h4 arp -n
py exec(open('validate.py').read()); run_all(net)
```

## Expected Outcomes

- ARP packets appear in controller logs
- Unknown ARP requests are flooded
- Known ARP requests receive proxy replies from the controller
- Host ARP tables show learned IP-to-MAC mappings
- Flow tables show ARP-to-controller and learned unicast forwarding rules
- `pingall` succeeds across both switches



