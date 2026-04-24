#!/usr/bin/env python3
"""
Mininet topology for the SDN ARP handling project.

Topology:
    h1 h2 h3 -- s1 == s2 -- h4 h5
"""

import argparse
import time

from mininet.cli import CLI
from mininet.link import TCLink
from mininet.log import info, setLogLevel
from mininet.net import Mininet
from mininet.node import OVSSwitch, RemoteController
from mininet.topo import Topo

try:
    from validate import run_all as run_validation_suite
except ImportError:
    run_validation_suite = None


class ArpProjectTopo(Topo):
    def build(self):
        s1 = self.addSwitch("s1", protocols="OpenFlow10")
        s2 = self.addSwitch("s2", protocols="OpenFlow10")

        hosts = [
            ("h1", "10.0.0.1/24", "00:00:00:00:00:01"),
            ("h2", "10.0.0.2/24", "00:00:00:00:00:02"),
            ("h3", "10.0.0.3/24", "00:00:00:00:00:03"),
            ("h4", "10.0.0.4/24", "00:00:00:00:00:04"),
            ("h5", "10.0.0.5/24", "00:00:00:00:00:05"),
        ]

        for name, ip_addr, mac_addr in hosts[:3]:
            host = self.addHost(name, ip=ip_addr, mac=mac_addr)
            self.addLink(host, s1, bw=100, delay="1ms")

        for name, ip_addr, mac_addr in hosts[3:]:
            host = self.addHost(name, ip=ip_addr, mac=mac_addr)
            self.addLink(host, s2, bw=100, delay="1ms")

        self.addLink(s1, s2, bw=1000, delay="2ms")


def build_network(controller_ip="127.0.0.1", controller_port=6633):
    topo = ArpProjectTopo()
    net = Mininet(
        topo=topo,
        controller=None,
        switch=OVSSwitch,
        link=TCLink,
        autoSetMacs=False,
        autoStaticArp=False,
    )

    net.addController(
        "c0",
        controller=RemoteController,
        ip=controller_ip,
        port=controller_port,
    )
    return net


def print_summary(net):
    info("\n*** Topology summary\n")
    for host in net.hosts:
        info("%s -> ip=%s mac=%s\n" % (host.name, host.IP(), host.MAC()))
    info("\n*** Switches: %s\n" % ", ".join(sw.name for sw in net.switches))


def run_quick_demo(net):
    if run_validation_suite is not None:
        run_validation_suite(net)
        return

    info("\n*** Validation helper not found, running basic connectivity checks\n")
    info(net.get("h1").cmd("ip neigh flush all"))
    info(net.get("h4").cmd("ip neigh flush all"))
    info(net.get("h1").cmd("ping -c 2 10.0.0.2"))
    info(net.get("h1").cmd("ping -c 2 10.0.0.4"))
    net.pingAll()


def parse_args():
    parser = argparse.ArgumentParser(description="Run the ARP handling Mininet topology")
    parser.add_argument("--controller-ip", default="127.0.0.1")
    parser.add_argument("--controller-port", default=6633, type=int)
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Start the network without running the validation demo",
    )
    parser.add_argument(
        "--no-cli",
        action="store_true",
        help="Exit after tests instead of dropping into the Mininet CLI",
    )
    parser.add_argument(
        "--startup-wait",
        default=3,
        type=int,
        help="Seconds to wait for the controller connection before tests",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    setLogLevel("info")

    info("*** Building SDN ARP project topology\n")
    net = build_network(args.controller_ip, args.controller_port)

    info("*** Starting network\n")
    net.start()
    print_summary(net)

    info("\n*** Waiting %s seconds for controller connection\n" % args.startup_wait)
    time.sleep(args.startup_wait)

    if not args.skip_tests:
        run_quick_demo(net)

    if not args.no_cli:
        info("\n*** Entering Mininet CLI. Type exit to stop the network.\n")
        CLI(net)

    info("*** Stopping network\n")
    net.stop()


if __name__ == "__main__":
    main()
