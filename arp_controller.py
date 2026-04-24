"""
ARP Handling in SDN Networks using POX.

This controller demonstrates:
1. ARP interception at the controller
2. Proxy ARP replies for known hosts
3. Host discovery from ARP and data traffic
4. Reactive unicast flow installation
5. Validation-friendly logging for demos
"""

from pox.core import core
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import EthAddr, IPAddr
from pox.lib.packet import arp, ethernet, ipv4
from pox.lib.revent import EventMixin
from pox.lib.util import dpid_to_str


log = core.getLogger()

FLOW_IDLE_TIMEOUT = 45
FLOW_HARD_TIMEOUT = 180
ARP_FLOW_PRIORITY = 100
UNICAST_FLOW_PRIORITY = 20


def _as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


class SwitchState(EventMixin):
    """
    Per-switch state and packet handling.

    Each switch keeps its own MAC learning table because the correct output port
    depends on where a frame enters that specific switch.
    """

    def __init__(self, connection, controller, transparent=False):
        self.connection = connection
        self.controller = controller
        self.transparent = transparent
        self.mac_to_port = {}
        self.ip_to_port = {}
        self.listenTo(connection)

        log.info("Attached ARP handler to switch %s", dpid_to_str(connection.dpid))
        self._install_arp_rule()

    def _install_arp_rule(self):
        msg = of.ofp_flow_mod()
        msg.priority = ARP_FLOW_PRIORITY
        msg.match.dl_type = ethernet.ARP_TYPE
        msg.actions.append(of.ofp_action_output(port=of.OFPP_CONTROLLER))
        self.connection.send(msg)
        log.debug(
            "Switch %s: installed high-priority ARP-to-controller rule",
            dpid_to_str(self.connection.dpid),
        )

    def _install_unicast_flow(self, dst_mac, out_port):
        msg = of.ofp_flow_mod()
        msg.priority = UNICAST_FLOW_PRIORITY
        msg.idle_timeout = FLOW_IDLE_TIMEOUT
        msg.hard_timeout = FLOW_HARD_TIMEOUT
        msg.match.dl_dst = dst_mac
        msg.actions.append(of.ofp_action_output(port=out_port))
        self.connection.send(msg)
        log.info(
            "Switch %s: installed unicast flow for %s -> port %s",
            dpid_to_str(self.connection.dpid),
            dst_mac,
            out_port,
        )

    def _send_data(self, payload, out_port, in_port=of.OFPP_NONE):
        msg = of.ofp_packet_out()
        msg.data = payload
        msg.in_port = in_port
        msg.actions.append(of.ofp_action_output(port=out_port))
        self.connection.send(msg)

    def _flood(self, payload, in_port):
        msg = of.ofp_packet_out()
        msg.data = payload
        msg.in_port = in_port
        msg.actions.append(of.ofp_action_output(port=of.OFPP_FLOOD))
        self.connection.send(msg)

    def _learn_host(self, src_mac, src_ip, in_port):
        dpid = self.connection.dpid
        previous_port = self.mac_to_port.get(src_mac)
        is_new_mac = previous_port is None
        moved_mac = previous_port is not None and previous_port != in_port

        self.mac_to_port[src_mac] = in_port

        if is_new_mac:
            log.info(
                "Switch %s: discovered host MAC %s on port %s",
                dpid_to_str(dpid),
                src_mac,
                in_port,
            )
        elif moved_mac:
            log.warning(
                "Switch %s: MAC %s moved from port %s to port %s",
                dpid_to_str(dpid),
                src_mac,
                previous_port,
                in_port,
            )

        if is_new_mac or moved_mac:
            self._install_unicast_flow(src_mac, in_port)

        if src_ip is not None:
            old_host = self.controller.host_table.get(src_ip)
            self.ip_to_port[src_ip] = in_port
            self.controller.learn_host(dpid, src_ip, src_mac, in_port)

            if old_host is None:
                log.info(
                    "Switch %s: learned IP %s -> %s on port %s",
                    dpid_to_str(dpid),
                    src_ip,
                    src_mac,
                    in_port,
                )

    def _build_proxy_arp_reply(self, requester_mac, requester_ip, target_mac, target_ip):
        arp_reply = arp()
        arp_reply.hwtype = arp.HW_TYPE_ETHERNET
        arp_reply.prototype = arp.PROTO_TYPE_IP
        arp_reply.hwlen = 6
        arp_reply.protolen = 4
        arp_reply.opcode = arp.REPLY
        arp_reply.hwsrc = EthAddr(target_mac)
        arp_reply.protosrc = IPAddr(target_ip)
        arp_reply.hwdst = EthAddr(requester_mac)
        arp_reply.protodst = IPAddr(requester_ip)

        eth_reply = ethernet()
        eth_reply.type = ethernet.ARP_TYPE
        eth_reply.src = EthAddr(target_mac)
        eth_reply.dst = EthAddr(requester_mac)
        eth_reply.payload = arp_reply
        return eth_reply

    def _handle_arp_request(self, event, packet, arp_pkt):
        src_ip = arp_pkt.protosrc
        src_mac = packet.src
        dst_ip = arp_pkt.protodst
        in_port = event.port

        self._learn_host(src_mac, src_ip, in_port)
        log.info(
            "Switch %s: ARP request %s(%s) asks for %s",
            dpid_to_str(self.connection.dpid),
            src_ip,
            src_mac,
            dst_ip,
        )

        if self.controller.knows_ip(dst_ip):
            target_mac = self.controller.get_mac_for_ip(dst_ip)
            reply = self._build_proxy_arp_reply(src_mac, src_ip, target_mac, dst_ip)
            self._send_data(reply.pack(), in_port, of.OFPP_CONTROLLER)
            log.info(
                "Switch %s: proxy ARP reply sent for %s -> %s",
                dpid_to_str(self.connection.dpid),
                dst_ip,
                target_mac,
            )
        else:
            log.info(
                "Switch %s: target %s unknown, flooding ARP request",
                dpid_to_str(self.connection.dpid),
                dst_ip,
            )
            self._flood(event.ofp, in_port)

    def _handle_arp_reply(self, event, packet, arp_pkt):
        src_ip = arp_pkt.protosrc
        src_mac = packet.src
        dst_mac = packet.dst
        in_port = event.port

        self._learn_host(src_mac, src_ip, in_port)
        log.info(
            "Switch %s: ARP reply %s is-at %s",
            dpid_to_str(self.connection.dpid),
            src_ip,
            src_mac,
        )

        out_port = self.mac_to_port.get(dst_mac)
        if out_port is not None:
            self._send_data(event.ofp, out_port, in_port)
            log.info(
                "Switch %s: forwarded ARP reply for %s to port %s",
                dpid_to_str(self.connection.dpid),
                dst_mac,
                out_port,
            )
        else:
            log.info(
                "Switch %s: requester MAC %s unknown, flooding ARP reply",
                dpid_to_str(self.connection.dpid),
                dst_mac,
            )
            self._flood(event.ofp, in_port)

    def _handle_ipv4_packet(self, packet, in_port):
        ipv4_pkt = packet.find("ipv4")
        if ipv4_pkt is None:
            return

        log.info(
            "Switch %s: IPv4 packet %s -> %s on port %s",
            dpid_to_str(self.connection.dpid),
            ipv4_pkt.srcip,
            ipv4_pkt.dstip,
            in_port,
        )

    def _handle_non_arp(self, event, packet):
        in_port = event.port
        src_mac = packet.src
        dst_mac = packet.dst

        self._learn_host(src_mac, None, in_port)
        self._handle_ipv4_packet(packet, in_port)

        out_port = self.mac_to_port.get(dst_mac)
        if out_port is None:
            log.info(
                "Switch %s: destination MAC %s unknown, flooding frame",
                dpid_to_str(self.connection.dpid),
                dst_mac,
            )
            self._flood(event.ofp, in_port)
            return

        if out_port == in_port:
            log.debug(
                "Switch %s: dropping hairpin frame for %s on port %s",
                dpid_to_str(self.connection.dpid),
                dst_mac,
                in_port,
            )
            return

        self._send_data(event.ofp, out_port, in_port)
        log.info(
            "Switch %s: forwarded frame %s -> %s via port %s",
            dpid_to_str(self.connection.dpid),
            src_mac,
            dst_mac,
            out_port,
        )

    def _handle_PacketIn(self, event):
        packet = event.parsed
        if not packet.parsed:
            log.warning(
                "Switch %s: received unparseable packet on port %s",
                dpid_to_str(self.connection.dpid),
                event.port,
            )
            return

        if packet.type == ethernet.LLDP_TYPE and not self.transparent:
            return

        if packet.type == ethernet.ARP_TYPE:
            arp_pkt = packet.find("arp")
            if arp_pkt is None:
                return

            if arp_pkt.opcode == arp.REQUEST:
                self._handle_arp_request(event, packet, arp_pkt)
            elif arp_pkt.opcode == arp.REPLY:
                self._handle_arp_reply(event, packet, arp_pkt)
            return

        self._handle_non_arp(event, packet)


class ARPController(EventMixin):
    """
    Top-level POX component.

    Global state is used only for IP-to-MAC host discovery. Per-switch MAC
    learning still lives in SwitchState because forwarding decisions are local
    to each switch.
    """

    _core_name = "arp_sdn_controller"

    def __init__(self, transparent=False):
        self.transparent = transparent
        self.switches = {}
        self.host_table = {}
        self.listenTo(core.openflow)
        log.info("ARPController started (transparent=%s)", transparent)

    def learn_host(self, dpid, ip_addr, mac_addr, port):
        previous = self.host_table.get(ip_addr)
        self.host_table[ip_addr] = {
            "mac": EthAddr(mac_addr),
            "port": port,
            "switch": dpid,
        }

        if previous is None:
            log.info(
                "Controller host table: %s -> %s on %s/%s",
                ip_addr,
                mac_addr,
                dpid_to_str(dpid),
                port,
            )
        elif (
            previous["mac"] != mac_addr
            or previous["port"] != port
            or previous["switch"] != dpid
        ):
            log.warning(
                "Controller host table updated: %s now at %s on %s/%s",
                ip_addr,
                mac_addr,
                dpid_to_str(dpid),
                port,
            )

    def knows_ip(self, ip_addr):
        return ip_addr in self.host_table

    def get_mac_for_ip(self, ip_addr):
        entry = self.host_table.get(ip_addr)
        if entry is None:
            return None
        return entry["mac"]

    def get_host_table(self):
        result = {}
        for ip_addr, data in sorted(self.host_table.items(), key=lambda item: str(item[0])):
            result[str(ip_addr)] = {
                "mac": str(data["mac"]),
                "port": data["port"],
                "switch": dpid_to_str(data["switch"]),
            }
        return result

    def _handle_ConnectionUp(self, event):
        self.switches[event.dpid] = SwitchState(
            event.connection,
            self,
            self.transparent,
        )
        log.info("Switch %s connected", dpid_to_str(event.dpid))

    def _handle_ConnectionDown(self, event):
        if event.dpid in self.switches:
            del self.switches[event.dpid]
        log.info("Switch %s disconnected", dpid_to_str(event.dpid))


def launch(transparent=False):
    core.registerNew(ARPController, _as_bool(transparent))
    log.info("ARP SDN controller loaded and waiting for switches")
