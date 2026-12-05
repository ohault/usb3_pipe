#
# This file is part of USB3-PIPE project.
#
# Copyright (c) 2026 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause

import unittest

from types import SimpleNamespace

from migen import *

from litex.soc.interconnect import stream

from usb3_pipe.prbs import PRBSLinkTester, PRBSPacketChecker

# Fake PHY (loopback) ------------------------------------------------------------------------------

class LoopbackPHY(Module):
    """PHY stand-in: link words sent on sink are received on source (2 register stages), errors
    injected with corrupt (data words XORed)."""
    def __init__(self, data_width):
        layout = [("data", data_width), ("ctrl", data_width//8)]
        self.u0      = Signal()
        self.corrupt = Signal()
        self.garbage = Signal() # All the data words corrupted (descrambler out of synchronization).
        self.drop    = Signal() # No words received.
        self.unstart = Signal() # Start markers corrupted (never seen whole).
        self.directed_recovery = Signal()
        pipes = [stream.PipeValid(layout) for _ in range(2)]
        self.submodules += pipes
        self.sink   = pipes[0].sink
        self.source = stream.Endpoint(layout)
        self.comb += [
            pipes[0].source.connect(pipes[1].sink),
            pipes[1].source.connect(self.source),
            If((self.corrupt | self.garbage) & (pipes[1].source.ctrl == 0),
                self.source.data.eq(pipes[1].source.data ^ 0x5a)
            ),
            If(self.unstart & (pipes[1].source.data[0:8] == 0xfb),
                self.source.data.eq(pipes[1].source.data ^ 1)
            ),
            If(self.drop,
                self.source.valid.eq(0)
            )
        ]

class LanesLoopbackPHY(Module):
    """Gen 1x2 PHY stand-in: 64-bit link words (x2) and the 32-bit Lane 0 interface (x1)."""
    def __init__(self):
        self.u0 = Signal()
        self.x2 = Signal()
        x2 = LoopbackPHY(64)
        x1 = LoopbackPHY(32)
        self.submodules += x2, x1
        self.sink,    self.source    = x2.sink, x2.source
        self.sink_x1, self.source_x1 = x1.sink, x1.source

class TestPRBSPacketChecker(unittest.TestCase):
    def test_lost_idle_partner(self):
        # A partner sending only Logical Idle (its packets disabled): not lost; no words at all: lost.
        dut = PRBSPacketChecker(32, lost_window=64)
        def generator():
            yield dut.enable.eq(1)
            yield dut.sink.valid.eq(1)
            yield dut.sink.data.eq(0)
            yield dut.sink.ctrl.eq(0)
            lost = 0
            for _ in range(300):
                lost += (yield dut.lost)
                yield
            self.assertEqual(lost, 0)
            yield dut.sink.valid.eq(0)
            for _ in range(300):
                lost += (yield dut.lost)
                yield
            self.assertGreaterEqual(lost, 3)
        run_simulation(dut, generator())

class LaneSkewLoopback(Module):
    """64-bit loopback with Lane 1 (odd Symbols) delayed by one lane word when skew is set."""
    def __init__(self):
        layout = [("data", 64), ("ctrl", 8)]
        self.u0   = Signal()
        self.skew = Signal()
        self.directed_recovery = Signal()
        self.sink   = stream.Endpoint(layout)
        self.source = stream.Endpoint(layout)
        self.comb += self.sink.ready.eq(1)
        d = stream.Endpoint(layout) # Previous word.
        self.sync += If(self.sink.valid, d.data.eq(self.sink.data), d.ctrl.eq(self.sink.ctrl))
        self.sync += [
            self.source.valid.eq(1),
            self.source.data.eq(self.sink.data),
            self.source.ctrl.eq(self.sink.ctrl),
            If(~self.sink.valid, # Logical Idle.
                self.source.data.eq(0),
                self.source.ctrl.eq(0),
            ),
        ]
        # Lane 1 from the previous cycle's word (skew): built on the registered output.
        out = Signal(64)
        ctl = Signal(8)
        prev_data = Signal(64)
        prev_ctrl = Signal(8)
        self.sync += [prev_data.eq(self.source.data), prev_ctrl.eq(self.source.ctrl)]
        self.out_data = out
        self.out_ctrl = ctl
        for i in range(8):
            src_d = prev_data if (i % 2) else self.source.data
            src_c = prev_ctrl if (i % 2) else self.source.ctrl
            self.comb += [
                out[8*i:8*(i+1)].eq(Mux(self.skew, src_d[8*i:8*(i+1)], self.source.data[8*i:8*(i+1)])),
                ctl[i].eq(Mux(self.skew, src_c[i], self.source.ctrl[i])),
            ]

class TestPRBSLaneCheck(unittest.TestCase):
    def test_lane1_late(self):
        phy  = LaneSkewLoopback()
        layout = [("data", 64), ("ctrl", 8)]
        tester_phy = Module()
        tester_phy.u0 = phy.u0
        tester_phy.directed_recovery = phy.directed_recovery
        tester_phy.sink   = phy.sink
        tester_phy.source = stream.Endpoint(layout)
        tester_phy.comb += [
            tester_phy.source.valid.eq(phy.source.valid),
            tester_phy.source.data.eq(phy.out_data),
            tester_phy.source.ctrl.eq(phy.out_ctrl),
        ]
        tester = PRBSLinkTester(tester_phy, data_width=64, gap_bits=2, lane_check=True)
        dut = Module()
        dut.submodules += phy, tester_phy, tester
        def generator():
            yield phy.u0.eq(1)
            for _ in range(500):
                yield
            self.assertEqual((yield tester._rx_errors.status), 0)
            self.assertEqual((yield tester._rx_half_markers.status), 0)
            yield phy.skew.eq(1)
            for _ in range(500):
                yield
            self.assertGreater((yield tester._rx_half_markers.status), 50)
            self.assertGreater((yield tester._rx_lane1_late.status), 25)
            self.assertEqual((yield tester._rx_lane1_early.status), 0)
        run_simulation(dut, generator())

class DUT(Module):
    def __init__(self, data_width):
        self.submodules.phy    = phy    = LoopbackPHY(data_width)
        self.submodules.tester = tester = PRBSLinkTester(phy, data_width=data_width, gap_bits=2)

# Test ---------------------------------------------------------------------------------------------

class TestPRBSLinkTester(unittest.TestCase):
    def run_tester(self, data_width):
        dut = DUT(data_width)
        t   = dut.tester
        def generator():
            # Not in U0: no packets.
            for _ in range(64):
                yield
            self.assertEqual((yield t._tx_words.status), 0)

            # U0: packets sent/checked without errors.
            yield dut.phy.u0.eq(1)
            for _ in range(2000):
                yield
            tx_words = (yield t._tx_words.status)
            rx_words = (yield t._rx_words.status)
            self.assertGreater(rx_words, 1000)
            self.assertLessEqual(tx_words - rx_words, 32) # In flight.
            self.assertGreater((yield t._rx_packets.status), 10)
            self.assertEqual((yield t._rx_errors.status), 0)

            # Corrupted data word: errors (bounded, self-synchronizing checker).
            yield dut.phy.corrupt.eq(1)
            yield
            yield dut.phy.corrupt.eq(0)
            for _ in range(200):
                yield
            errors = (yield t._rx_errors.status)
            self.assertGreaterEqual(errors, 1)
            self.assertLessEqual(errors, 2)
            self.assertEqual((yield t._rx_resyncs.status), 0)

            # Garbage (all data/idle words corrupted, markers intact): lost -> directed Recovery.
            yield dut.phy.garbage.eq(1)
            recoveries = 0
            for _ in range(3000):
                recoveries += (yield dut.phy.directed_recovery)
                yield
            yield dut.phy.garbage.eq(0)
            self.assertGreaterEqual(recoveries, 1)
            self.assertEqual((yield t._rx_resyncs.status), recoveries)
            for _ in range(2200):
                yield
            self.assertEqual((yield t._rx_resyncs.status), recoveries)

            # No words received / start markers never seen whole: lost -> directed Recovery.
            for fault in [dut.phy.drop, dut.phy.unstart]:
                yield fault.eq(1)
                count = 0
                for _ in range(3000):
                    count += (yield dut.phy.directed_recovery)
                    yield
                yield fault.eq(0)
                self.assertGreaterEqual(count, 1)
                for _ in range(2200):
                    yield
                recoveries += count
                self.assertEqual((yield t._rx_resyncs.status), recoveries)

            # Disabled: no new packets (CSR fields: the CSRs are not simulated).
            yield t._control.fields.enable.eq(0)
            for _ in range(64):
                yield
            tx_words = (yield t._tx_words.status)
            for _ in range(200):
                yield
            self.assertEqual((yield t._tx_words.status), tx_words)

        run_simulation(dut, generator())

    def test_lanes_x2_x1(self):
        # Gen 1x2 PHY: counters of the negotiated mode (64-bit link words with x2, Lane 0 32-bit
        # words with Gen 1x1), only the active interface used.
        phy    = LanesLoopbackPHY()
        tester = PRBSLinkTester(phy, data_width=64, gap_bits=2)
        dut    = Module()
        dut.submodules += phy, tester
        def generator():
            for x2 in [1, 0, 1]:
                # Mode negotiated outside U0 (packets in progress completed, loopback drained).
                yield phy.u0.eq(0)
                for _ in range(128):
                    yield
                yield phy.x2.eq(x2)
                yield phy.u0.eq(1)
                yield
                start = (yield tester._rx_words.status)
                for _ in range(1000):
                    self.assertFalse((yield phy.source_x1.valid) if x2 else (yield phy.source.valid))
                    yield
                self.assertGreater((yield tester._rx_words.status) - start, 400)
                self.assertEqual((yield tester._rx_errors.status), 0)
        run_simulation(dut, generator())

    def test_lanes_cd(self):
        # Link interface in its own clock domain (USB3PHY lanes=2 with pipe_cd): generators/checkers
        # in it, counters read in sys, Gen 1x2 then Gen 1x1.
        phy    = ClockDomainsRenamer("pipe")(LanesLoopbackPHY())
        tester = PRBSLinkTester(phy, data_width=64, gap_bits=2, cd="pipe")
        dut    = Module()
        dut.clock_domains.cd_pipe = ClockDomain()
        dut.submodules += phy, tester
        def generator():
            for x2 in [1, 0]:
                yield phy.u0.eq(0)
                for _ in range(128):
                    yield
                yield phy.x2.eq(x2)
                yield phy.u0.eq(1)
                for _ in range(16):
                    yield
                start = (yield tester._rx_words.status)
                for _ in range(1000):
                    yield
                self.assertGreater((yield tester._rx_words.status) - start, 300)
                self.assertGreater((yield tester._tx_words.status), 0)
                self.assertEqual((yield tester._rx_errors.status), 0)
        run_simulation(dut, generator(), clocks={"sys": 10, "pipe": 7})

    def test_32bit(self):
        self.run_tester(32)

    def test_64bit(self):
        self.run_tester(64)

if __name__ == "__main__":
    unittest.main()
