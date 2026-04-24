"""
Validation helper for the SDN ARP handling project.

Usage inside Mininet CLI:
    py exec(open('validate.py').read()); run_all(net)
"""


def _banner(title):
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


def _run(node, command):
    print("[%s]$ %s" % (node.name, command))
    output = node.cmd(command)
    text = output.strip()
    print(text if text else "(no output)")
    return output


def flush_arp_tables(net, host_names=("h1", "h2", "h3", "h4", "h5")):
    _banner("Flushing ARP tables")
    for name in host_names:
        _run(net.get(name), "ip neigh flush all")


def show_arp_tables(net, host_names=("h1", "h2", "h4", "h5")):
    _banner("Inspecting ARP tables")
    for name in host_names:
        _run(net.get(name), "arp -n")


def run_ping(net, src, dst_ip, count=2):
    _banner("Ping test: %s -> %s" % (src, dst_ip))
    _run(net.get(src), "ping -c %s %s" % (count, dst_ip))


def dump_flows(net, switch_names=("s1", "s2")):
    _banner("OpenFlow rules")
    for name in switch_names:
        _run(net.get(name), "ovs-ofctl dump-flows %s" % name)


def run_all(net):
    flush_arp_tables(net)
    show_arp_tables(net)
    run_ping(net, "h1", "10.0.0.2")
    run_ping(net, "h1", "10.0.0.4")

    _banner("Full connectivity check")
    loss = net.pingAll()
    print("pingAll loss = %s%%" % loss)

    show_arp_tables(net)
    dump_flows(net)

