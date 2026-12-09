#
# This file is part of USB3-PIPE project.
#
# Copyright (c) 2026 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause

"""USB3 Device Core Bulk throughput on PHY words pairs (64-bit Link Layer, USB3PHYX2Link at Gen 1x2:
8 bytes per cycle, 1GB/s at 125MHz) in SuperSpeedPlus operation, with a host sending and receiving
two words per cycle (the host models of test/model/host.py and sim.py send one word per cycle: half
the Gen 1x2 rate). Bulk IN from a counter source, Bulk OUT to an always ready sink (USB3Bench),
the host acknowledging at once (Header Packets, LGOOD_n + LCRD1_x/LCRD2_x) and streaming its Bulk
OUT DPs as the device Type 2 credits allow. Reports the bytes per cycle of the DPP payloads."""

import unittest

from collections import deque

from migen import *

from litex.gen import *

from litex.soc.interconnect import stream

from usb3_core.common      import *
from usb3_core.host_model  import *
from usb3_core.descriptors import bulk_descriptors
from usb3_core.device      import USB3DeviceCore
from usb3_core.bulk        import USB3BulkIN, USB3BulkOUT
from usb3_core.bench       import USB3Bench

from test.model.host import FRAMING, tp_fields

# DUT ----------------------------------------------------------------------------------------------

class ThroughputDUT(LiteXModule):
    """Device Core on 64-bit PHY words pairs (SuperSpeedPlus, Gen 1x2 Link interface), EP1 Bulk IN
    from the USB3Bench counter, EP2 Bulk OUT to the USB3Bench checker."""
    def __init__(self, max_burst=8):
        self.phy = phy = PHYStandIn()
        phy.ssp_capable    = True
        phy.gen2_active    = Signal(reset=1)
        phy.ssp_lane_speed = 5
        phy.link_words     = 2
        phy.sink   = stream.Endpoint(link_pairs_layout(2))
        phy.source = stream.Endpoint(link_pairs_layout(2))
        self.core = core = USB3DeviceCore(phy,
            sys_clk_freq = 125e6,
            descriptors  = bulk_descriptors(max_burst=max_burst),
            endpoints    = [
                USB3BulkIN(ept=1,  max_burst=max_burst, data_width=64),
                USB3BulkOUT(ept=2, max_burst=max_burst, data_width=64)])
        self.bench = bench = USB3Bench(with_csr=False, data_width=64)
        self.comb += [
            bench.source.connect(core.endpoints[0].sink),
            core.endpoints[1].source.connect(bench.sink),
        ]

# Pairs Host ---------------------------------------------------------------------------------------

class PairsHost:
    """Host Link Layer in SuperSpeedPlus operation on words pairs (two words per cycle, packets back
    to back at any word position): acknowledges the device Header Packets at once (LGOOD_n, LCRD2_x
    for the Type 2 DPHs, LCRD1_x otherwise), sends its Type 2 DPHs within the device LCRD2_x
    credits."""
    def __init__(self, phy):
        self.phy     = phy
        self.queue   = deque() # (type2, words(seq)): packets (a DPH and its DPP: one entry).
        self.urgent  = deque() # Link Commands (sent first, between packets).
        self.tx_seq  = 0
        self.rx_seq  = 0
        self.lcrd1   = 0
        self.lcrd2   = 0
        self.credits = 0       # Device Type 2 credits (LCRD2_x received - Type 2 DPHs sent).
        self.cycle   = 0
        self.hps     = []      # (cycle, dw0, dw1, dw2, seq, crc_ok).
        self.dpps    = []      # (cycle, payload length, crc_ok).
        self.lcs     = []      # (cycle, Link Command information).

    def send_hp(self, builder, *args, type2=False, dpp=None, **kwargs):
        # Header Sequence Number given when sent (packets reordered: Transaction Packets first).
        def words(seq):
            w = builder(*args, seq=seq, **kwargs)
            return w if dpp is None else w + data_packet_payload(dpp)
        self.queue.append((type2, words))

    def driver(self):
        yield "passive"
        phy = self.phy
        yield phy.polling_idle.eq(1)
        yield
        yield phy.polling_idle.eq(0)
        yield phy.u0.eq(1)
        yield phy.source.valid.eq(1)
        yield phy.source.words.eq(2)
        current = deque()
        while True:
            pair = []
            for _ in range(2):
                if not current:
                    if self.urgent:
                        current = deque(self.urgent.popleft())
                    else:
                        # Transaction Packets first (IN requests between the OUT DPs), then the
                        # Type 2 DPHs within the device credits.
                        ks = [k for k, (type2, _) in enumerate(self.queue) if not type2]
                        if not ks and self.queue and (self.credits > 0):
                            ks = [0]
                        if ks:
                            type2, words = self.queue[ks[0]]
                            del self.queue[ks[0]]
                            self.credits -= int(type2)
                            current = deque(words(self.tx_seq))
                            self.tx_seq = (self.tx_seq + 1) % 16
                pair.append(current.popleft() if current else (0, 0))
            yield phy.source.data.eq(pair[0][0] | (pair[1][0] << 32))
            yield phy.source.ctrl.eq(pair[0][1] | (pair[1][1] << 4))
            yield
            while not (yield phy.source.ready):
                yield

    def clock(self):
        # Simulation cycles (packets timestamps).
        yield "passive"
        while True:
            yield
            self.cycle += 1

    def receive(self, words):
        # Packets of the received words (packets back to back).
        state, packet = None, []
        for w in words:
            if state is None:
                if w[1] == 0b1111 and w[0] in FRAMING:
                    state, packet = FRAMING[w[0]], [w]
                continue
            packet.append(w)
            if state == "LC" and len(packet) == 2:
                info = decode_packets(packet)[0][1]
                self.lcs.append((self.cycle, info))
                if (info & 0x7fc) == LCRD2(0):
                    self.credits += 1
                state = None
            elif state == "HP" and len(packet) == 5:
                hp = decode_packets(packet)[0]
                self.hps.append((self.cycle,) + tuple(hp[1:]))
                type2 = ((hp[1] & 0x1f) == 0x08) and (((hp[2] >> 12) & 0x7) == TT_BULK)
                self.urgent.append(link_command(LGOOD(self.rx_seq)))
                if type2:
                    self.urgent.append(link_command(LCRD2(self.lcrd2)))
                    self.lcrd2 = (self.lcrd2 + 1) % 4
                else:
                    self.urgent.append(link_command(LCRD(self.lcrd1)))
                    self.lcrd1 = (self.lcrd1 + 1) % 4
                self.rx_seq = (self.rx_seq + 1) % 16
                state = None
            elif state == "DPP" and w[1] and (len(packet) > 1) and \
                (framing(END) == symbols_from_words(packet[-2:])[-4:] or
                 framing(END) == symbols_from_words(packet[-2:])[-8:-4]):
                dpp = decode_packets(packet + [(0, 0)])
                if dpp and dpp[0][0] == "DPP":
                    self.dpps.append((self.cycle, len(dpp[0][1]), dpp[0][2]))
                state = None
        return state, packet

    def monitor(self):
        yield "passive"
        phy = self.phy
        yield phy.sink.ready.eq(1)
        words = []
        while True:
            yield
            if (yield phy.sink.valid):
                n    = (yield phy.sink.words)
                data = (yield phy.sink.data)
                ctrl = (yield phy.sink.ctrl)
                for i in range(n):
                    words.append(((data >> 32*i) & 0xffffffff, (ctrl >> 4*i) & 0xf))
            # Complete packets processed, the current one kept.
            state, packet = self.receive(words)
            words = packet if state is not None else []

    def wait(self, cond, timeout=400000):
        for _ in range(timeout):
            if cond():
                return
            yield
        raise TimeoutError("PairsHost wait timeout")

def link_init(host):
    host.urgent.append(link_command(LGOOD(15)))
    for x in range(4):
        host.urgent.append(link_command(LCRD(x)))
        host.urgent.append(link_command(LCRD2(x)))
    host.send_hp(lmp_port_capability)
    host.send_hp(lmp_port_configuration)
    yield from host.wait(lambda: len(host.hps) >= 2)

def acks(host, n0=0, ept=None):
    return [tp_fields(hp[1:]) for hp in host.hps[n0:] if ((hp[1] & 0x1f) == 0x04) and
        (tp_fields(hp[1:])["subtype"] == TP_SUB_ACK) and (ept is None or
        tp_fields(hp[1:])["ept"] == ept)]

def rate(dpps):
    """Payload bytes per cycle from the first to the last DPP (the first one excluded)."""
    (c0, _, _), (c1, _, _) = dpps[0], dpps[-1]
    return sum(n for _, n, _ in dpps[1:])/(c1 - c0)

# Tests --------------------------------------------------------------------------------------------

N = 64 # 1024-byte DPs (64KB).

class TestCoreThroughput(unittest.TestCase):
    def bulk_out(self, dut, host, n):
        # Bulk OUT DPs streamed (Type 2 credits), sequence numbers from 0, 32-bit counter words
        # (USB3Bench sink check).
        for i in range(n):
            payload = [b for w in range(256*i, 256*(i + 1)) for b in le_bytes(w, 4)]
            host.send_hp(dph, length=1024, ept=2, dp_seq=i % 32, tt=TT_BULK, type2=True,
                dpp=payload)

    def run_host(self, dut, host, scenario):
        run_simulation(dut, [host.clock(), host.driver(), host.monitor(), scenario], vcd_name=None)

    def test_bulk_out(self):
        dut  = ThroughputDUT()
        host = PairsHost(dut.phy)
        res  = {}
        def scenario():
            yield from link_init(host)
            n0 = len(host.hps)
            c0 = host.cycle
            self.bulk_out(dut, host, N)
            yield from host.wait(lambda: len(acks(host, n0, ept=2)) >= N)
            res["cycles"] = host.cycle - c0
            for _ in range(512):
                yield
            res["words"]  = (yield dut.bench.sink_words)
            res["errors"] = (yield dut.bench.sink_errors)
        self.run_host(dut, host, scenario())
        self.assertEqual(res["words"], N*1024//4)
        self.assertEqual(res["errors"], 0)
        bpc = N*1024/res["cycles"]
        print(f"Gen 1x2 Bulk OUT: {bpc:.2f} bytes/cycle ({bpc*125:.0f}MB/s at 125MHz)")
        self.assertGreater(bpc, 6.5)

    def bulk_in(self, host, n, max_burst):
        # IN requests kept ahead: an ACK TP (next sequence number, NumP = max_burst) per DP, the
        # request repeated after an ERDY (NRDY: endpoint buffer not filled yet).
        erdys = lambda: sum(1 for hp in host.hps if ((hp[1] & 0x1f) == 0x04) and
            (tp_fields(hp[1:])["subtype"] == TP_SUB_ERDY))
        request = lambda seq, nump: host.send_hp(tp, TP_SUB_ACK, ept=1, direction=1, nump=nump,
            tp_seq=seq % 32, pp=1, tt=TT_BULK)
        d0 = len(host.dpps)
        request(0, max_burst)
        seq = 0
        while seq < n:
            k = len(host.dpps)
            e = erdys()
            yield from host.wait(lambda: (len(host.dpps) > k) or (erdys() > e))
            if len(host.dpps) > k:
                seq += len(host.dpps) - k
                request(seq, max_burst if seq < n else 0)
            else:
                request(seq, max_burst)
        for _ in range(512):
            yield

    def check_in(self, host, n):
        dpps = host.dpps[:n]
        self.assertEqual(len(dpps), n)
        self.assertTrue(all(ok and length == 1024 for _, length, ok in dpps))
        # Counter words (USB3Bench source).
        return rate(dpps)

    def test_bulk_in(self, max_burst=8):
        dut  = ThroughputDUT(max_burst=max_burst)
        host = PairsHost(dut.phy)
        def scenario():
            yield from link_init(host)
            yield from self.bulk_in(host, N, max_burst)
        self.run_host(dut, host, scenario())
        bpc = self.check_in(host, N)
        print(f"Gen 1x2 Bulk IN (MaxBurst {max_burst}): {bpc:.2f} bytes/cycle "
            f"({bpc*125:.0f}MB/s at 125MHz)")
        self.assertGreater(bpc, 6.5)

    def test_bulk_duplex(self, max_burst=8):
        # Bulk OUT DPs streamed during the Bulk IN DPs: both directions at once.
        dut  = ThroughputDUT(max_burst=max_burst)
        host = PairsHost(dut.phy)
        res  = {}
        def scenario():
            yield from link_init(host)
            n0 = len(host.hps)
            c0 = host.cycle
            self.bulk_out(dut, host, N)
            yield from self.bulk_in(host, N, max_burst)
            yield from host.wait(lambda: len(acks(host, n0, ept=2)) >= N)
            out = [hp[0] for hp in host.hps[n0:] if ((hp[1] & 0x1f) == 0x04) and
                (tp_fields(hp[1:])["subtype"] == TP_SUB_ACK) and (tp_fields(hp[1:])["ept"] == 2)]
            res["out_cycles"] = out[N - 1] - c0
            res["c0"]         = c0
            for _ in range(512):
                yield
            res["words"]  = (yield dut.bench.sink_words)
            res["errors"] = (yield dut.bench.sink_errors)
        self.run_host(dut, host, scenario())
        self.assertEqual(res["words"], N*1024//4)
        self.assertEqual(res["errors"], 0)
        bpc_in  = self.check_in(host, N)
        bpc_out = N*1024/res["out_cycles"]
        # Both directions at once (IN DPs received during the OUT DPs).
        self.assertLess(host.dpps[N//2][0] - res["c0"], res["out_cycles"])
        print(f"Gen 1x2 Bulk duplex: IN {bpc_in:.2f} + OUT {bpc_out:.2f} bytes/cycle "
            f"({bpc_in*125:.0f} + {bpc_out*125:.0f}MB/s at 125MHz)")
        self.assertGreater(bpc_in,  5.0)
        self.assertGreater(bpc_out, 5.0)

    def test_bulk_in_max_burst_16(self):
        self.test_bulk_in(max_burst=16)

if __name__ == "__main__":
    unittest.main()
