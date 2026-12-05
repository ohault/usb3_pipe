#
# This file is part of USB3-PIPE project.
#
# Copyright (c) 2026 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause

"""Scripted USB host of the hardware tests (bench/usb3_soc.py USB3HostScript): LUP keep-alive out of
the script runs, Hot Reset directed before each run, script started between two LUPs after the Hot
Reset, no LUP during a run, run restarted with a new Hot Reset on a U0 exit, run result held out of
U0 until disabled (one run per enable)."""

import os
import sys
import unittest
from unittest import mock

from migen import *

from litex.soc.interconnect import stream

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bench"))
import usb3_soc
from usb3_soc import USB3HostScript, usb3_host_script, usb3_host_idle_script

from usb3_pipe.framing    import gen2_link_layout as link_pairs_layout
from usb3_core.host_model import OP_SEND, link_command, LUP, HostScript

class FakeLink:
    def __init__(self):
        self.sink   = stream.Endpoint(link_pairs_layout())
        self.source = stream.Endpoint(link_pairs_layout())
        self.u0            = Signal()
        self.hot_reset_req = Signal()
        self.hot_reset     = Signal()
        self.polling_idle  = Signal()
        self.x2            = Signal(reset=1) # Gen 1x2 negotiated: SuperSpeedPlus script.
        # LTSSM state (USB3PHY ltssm_state/ltssm_states, a subset): U0 by default (a U0 exit then
        # reads as neither a Recovery nor a Hot Reset).
        self.ltssm_states  = {"U0": 0, "Recovery.Active": 1, "Recovery.Configuration": 2,
            "Recovery.Idle": 3, "HotReset.Active": 4, "Polling.Idle": 5}
        self.ltssm_state   = Signal(3)

class TestUSB3HostScript(unittest.TestCase):
    def test_lup_keep_alive_hot_reset_and_script(self):
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6) # LUP every 10us = 100 cycles.
        lup  = [w for w, c in link_command(LUP())]
        first_sends = [s[1] for s in usb3_host_script().steps if s[0] == OP_SEND][:6]
        tx      = [] # (cycle, word, first, last)
        resets  = [] # Cycles of the Hot Reset requests (rising edges).
        u0_back = [] # Cycles of the U0 returns after a Hot Reset.
        def generator():
            yield link.sink.ready.eq(1)
            yield dut._control.fields.idle_init.eq(0) # Test runs only.
            yield link.u0.eq(1)
            req_d     = 0
            hot_reset = None # Cycle of the Hot Reset request being served by the fake PHY.
            for cycle in range(900):
                if cycle == 250:
                    yield dut._control.fields.enable.eq(1) # (CSRs not simulated: fields driven.)
                if cycle == 500:
                    yield link.u0.eq(0) # U0 exit during the run (Recovery).
                if cycle == 510:
                    yield link.u0.eq(1)
                if cycle == 750:
                    yield dut._control.fields.enable.eq(0)
                # Fake PHY: Hot Reset (out of U0, hot_reset pulse, U0 again 20 cycles later).
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset = cycle
                    yield link.u0.eq(0)
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        yield link.u0.eq(1)
                        u0_back.append(cycle)
                        hot_reset = None
                req_d = req
                yield
                if (yield link.sink.valid):
                    tx.append((cycle, (yield link.sink.data) & 0xffffffff,
                        (yield link.sink.first), (yield link.sink.last)))
            self.resets_csr = (yield dut._resets.status)
        run_simulation(dut, generator())
        idle   = [t for t in tx if t[0] < 250]
        run0   = [t for t in tx if u0_back[0] <= t[0] < 500]
        run1   = [t for t in tx if u0_back[1] <= t[0] < 750]
        after  = [t for t in tx if t[0] >= 755]
        # Idle in U0: LUPs (2 words, first/last) every ~10us, no Hot Reset.
        self.assertGreaterEqual(len(idle), 4)
        self.assertEqual([t[1] for t in idle[:2]], lup)
        self.assertEqual((idle[0][2], idle[1][3]), (1, 1))
        self.assertLess(idle[2][0] - idle[0][0], 110)
        # Enabled: a Hot Reset first, nothing sent until U0 again, then the script (no LUP).
        self.assertEqual(len(resets), 2)
        self.assertTrue(250 <= resets[0] < 260)
        self.assertEqual([t for t in tx if resets[0] < t[0] < u0_back[0]], [])
        self.assertEqual([t[1] for t in run0[:6]], first_sends)
        self.assertNotIn(lup[1], [t[1] for t in run0])
        # U0 exit during the run: a new Hot Reset, then the script restarted from its beginning.
        self.assertTrue(510 <= resets[1] < 520)
        self.assertEqual([t[1] for t in run1[:6]], first_sends)
        self.assertNotIn(lup[1], [t[1] for t in run1])
        self.assertEqual(self.resets_csr, 2)
        # Script disabled: LUPs again.
        self.assertIn(lup[1], [t[1] for t in after])

    def test_result_held_until_disabled(self):
        # Short script (sends only: done without a Device), then a U0 exit after the run: no new
        # Hot Reset/run until disabled, done status held.
        def short_script(ssp=True):
            script = HostScript(ssp=ssp)
            script.send(link_command(LUP()))
            script.end()
            return script
        link = FakeLink()
        with mock.patch.object(usb3_soc, "usb3_host_script", short_script):
            dut = USB3HostScript(link, sys_clk_freq=10e6)
        resets = []
        done   = {}
        def generator():
            yield link.sink.ready.eq(1)
            yield dut._control.fields.idle_init.eq(0) # Test runs only.
            yield link.u0.eq(1)
            req_d     = 0
            hot_reset = None
            for cycle in range(600):
                if cycle == 50:
                    yield dut._control.fields.enable.eq(1)
                if cycle == 200:
                    yield link.u0.eq(0) # U0 exit after the run (Recovery).
                if cycle == 220:
                    yield link.u0.eq(1)
                if cycle == 400:
                    yield dut._control.fields.enable.eq(0)
                if cycle == 420:
                    yield dut._control.fields.enable.eq(1) # Next run.
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset = cycle
                    yield link.u0.eq(0)
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        yield link.u0.eq(1)
                        hot_reset = None
                req_d = req
                yield
                if cycle in [190, 300, 390, 590]:
                    done[cycle] = (yield dut._status.fields.done)
            self.passes = (yield dut._passes.status)
        run_simulation(dut, generator())
        self.assertEqual(done[190], 1)                 # Run done.
        self.assertEqual((done[300], done[390]), (1, 1)) # Held after the U0 exit, no new run.
        self.assertEqual(len(resets), 2)               # One Hot Reset per enable.
        self.assertTrue(50 <= resets[0] < 60 and 420 <= resets[1] < 430)
        self.assertEqual(done[590], 1)                 # Second run done.
        self.assertEqual(self.passes, 2)

    def test_done_run_kept_after_disable(self):
        # Test run done (script ending with the reactive acknowledges) then disabled: kept as the idle
        # run, a Recovery after it gets the Advertisement on the U0 re-entry without a new Hot Reset
        # (t69: else none until the idle link initialization, idle_delay later).
        def short_script(ssp=True):
            script = HostScript(ssp=ssp)
            script.send(link_command(LUP()))
            script.auto_ack()
            script.end()
            return script
        link = FakeLink()
        with mock.patch.object(usb3_soc, "usb3_host_script", short_script):
            dut = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=1e-3) # 10000 cycles.
        resets, tx = [], []
        def generator():
            yield dut._control.fields.idle_init.eq(1)
            yield link.sink.ready.eq(1)
            yield link.u0.eq(1)
            req_d, hot_reset = 0, None
            for cycle in range(700):
                if cycle == 50:
                    yield dut._control.fields.enable.eq(1)
                if cycle == 300:
                    yield dut._control.fields.enable.eq(0)
                if cycle == 400:
                    yield link.u0.eq(0)
                    yield link.ltssm_state.eq(link.ltssm_states["Recovery.Active"])
                if cycle == 420:
                    yield link.u0.eq(1)
                    yield link.ltssm_state.eq(link.ltssm_states["U0"])
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset = cycle
                    yield link.u0.eq(0)
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        yield link.u0.eq(1)
                        hot_reset = None
                req_d = req
                yield
                if cycle > 420 and (yield link.sink.valid):
                    tx.append((yield link.sink.data) & 0xffffffff)
            self.done = (yield dut._status.fields.done)
        run_simulation(dut, generator())
        self.assertEqual(len(resets), 1, resets) # The test run Hot Reset only.
        # Advertisement Link Commands (LGOOD_n/LCRD_x, not LUP keep-alives) after the U0 re-entry.
        lup = [w for w, c in link_command(LUP())]
        lcs = [tx[i + 1] for i in range(len(tx) - 1) if tx[i] == 0xfefefef7]
        self.assertTrue(any(w != lup[1] for w in lcs), [hex(w) for w in lcs])
        self.assertEqual(self.done, 0)           # Status cleared once disabled.

    def run_idle_recovery_case(self, done_first, exits):
        # Idle run after a training (done when done_first: Device LMPs received), then U0 exits
        # through Recovery at the given cycles (back to U0 10 cycles later): returns the Hot Reset
        # request cycles.
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=1e-3) # 10000 cycles.
        resets = []
        def generator():
            yield dut._control.fields.idle_init.eq(1)
            yield link.sink.ready.eq(1)
            S = link.ltssm_states
            req_d, hot_reset, u0 = 0, None, False
            for cycle in range(3000):
                if cycle == 10:
                    yield link.polling_idle.eq(1)
                    yield link.ltssm_state.eq(S["Polling.Idle"])
                if cycle == 14:
                    yield link.polling_idle.eq(0)
                if cycle == 20:
                    u0 = True
                for e in exits:
                    if cycle == e:
                        u0 = False
                        yield link.ltssm_state.eq(S["Recovery.Active"])
                    if cycle == e + 10:
                        u0 = True
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset, u0 = cycle, False
                    yield link.ltssm_state.eq(S["HotReset.Active"])
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        u0, hot_reset = True, None
                yield link.u0.eq(u0)
                if u0:
                    yield link.ltssm_state.eq(S["U0"])
                # Device LMPs (HPSTART words) after the first U0 entry: the idle run done.
                lmp = done_first and cycle in [40, 110]
                yield link.source.valid.eq(lmp)
                yield link.source.data.eq(0xfbfbfbf7 if lmp else 0)
                yield link.source.ctrl.eq(0xf if lmp else 0)
                yield link.source.words.eq(1)
                req_d = req
                yield
        run_simulation(dut, generator())
        return resets

    def test_idle_run_left_before_done(self):
        # Recovery during the idle link_init (no Device LMP): Hot Reset at the U0 re-entry, not
        # idle_delay later (t70: Device PENDING_HP_TIMER cycling for 10ms).
        resets = self.run_idle_recovery_case(done_first=False, exits=[300])
        self.assertTrue(resets and resets[0] < 400, resets)

    def test_idle_run_recovery_loop(self):
        # Idle run done, then a Recovery loop (the two Link Layers out of step): Hot Reset after 4 U0
        # re-entries within 1ms; a single Recovery keeps the idle run (no Hot Reset).
        resets = self.run_idle_recovery_case(done_first=True, exits=[600, 700, 800, 900, 1000])
        self.assertTrue(resets and 900 <= resets[0] < 1100, resets)
        self.assertEqual(self.run_idle_recovery_case(done_first=True, exits=[600]), [])

    def test_done_run_held_enabled_recovery_loop(self):
        # Test run done and left enabled (result held), then a Recovery loop (the Device retrained
        # through Polling, the Host through Recovery: t73, the Device looped 38k-52k times): idle
        # Hot Reset after 4 U0 re-entries within 1ms, the result still held, no new test run.
        def short_script(ssp=True):
            script = HostScript(ssp=ssp)
            script.send(link_command(LUP()))
            script.auto_ack()
            script.end()
            return script
        link = FakeLink()
        with mock.patch.object(usb3_soc, "usb3_host_script", short_script):
            dut = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=1e-3) # 10000 cycles.
        resets = []
        def generator():
            yield dut._control.fields.idle_init.eq(1)
            yield link.sink.ready.eq(1)
            S = link.ltssm_states
            req_d, hot_reset, u0 = 0, None, True
            for cycle in range(1500):
                if cycle == 50:
                    yield dut._control.fields.enable.eq(1)
                for e in [400, 450, 500, 550]:
                    if cycle == e:
                        u0 = False
                        yield link.ltssm_state.eq(S["Recovery.Active"])
                    if cycle == e + 10:
                        u0 = True
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset, u0 = cycle, False
                    yield link.ltssm_state.eq(S["HotReset.Active"])
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        u0, hot_reset = True, None
                yield link.u0.eq(u0)
                if u0:
                    yield link.ltssm_state.eq(S["U0"])
                req_d = req
                yield
            self.done   = (yield dut._status.fields.done)
            self.passes = (yield dut._passes.status)
            self.tests  = (yield dut._resets.status)
        run_simulation(dut, generator())
        self.assertEqual(len(resets), 2, resets)          # The test run's, then the idle one.
        self.assertTrue(50 <= resets[0] < 60 and 400 < resets[1] < 800, resets)
        self.assertEqual((self.done, self.passes, self.tests), (1, 1, 1)) # Result held, no new run.

    def test_script_of_the_negotiated_link(self):
        # Both scripts in the ROM: SuperSpeedPlus at Gen 1x2, SuperSpeed at Gen 1x1 (first sends of
        # the run, after the Hot Reset).
        for x2 in [1, 0]:
            with self.subTest(x2=x2):
                link = FakeLink()
                dut  = USB3HostScript(link, sys_clk_freq=10e6)
                expected = [s[1] for s in usb3_host_script(ssp=bool(x2)).steps if s[0] == OP_SEND][:6]
                tx = []
                def generator():
                    yield link.sink.ready.eq(1)
                    yield dut._control.fields.idle_init.eq(0) # Test runs only.
                    yield link.u0.eq(1)
                    yield link.x2.eq(x2)
                    hot_reset = None
                    for cycle in range(400):
                        if cycle == 20:
                            yield dut._control.fields.enable.eq(1)
                        if (yield link.hot_reset_req) and hot_reset is None:
                            hot_reset = cycle
                            yield link.u0.eq(0)
                        if hot_reset is not None:
                            yield link.hot_reset.eq(cycle == hot_reset + 5)
                            if cycle == hot_reset + 20:
                                yield link.u0.eq(1)
                        yield
                        if (yield link.sink.valid) and hot_reset is not None and cycle > hot_reset + 20:
                            tx.append((yield link.sink.data) & 0xffffffff)
                    self.ssp_csr = (yield dut._ssp.status)
                run_simulation(dut, generator())
                # The run first sends (LUP keep-alives only before/after the run).
                starts = [i for i in range(len(tx)) if tx[i:i + len(expected)] == expected]
                self.assertTrue(starts, f"x2={x2}: script first sends not found")
                self.assertEqual(self.ssp_csr, x2)

    def test_idle_init(self):
        # Out of the test runs (enable = 0), on the U0 entry: a Hot Reset then the idle link
        # initialization (first sends: Advertisements), not counted as a run; a test run enabled
        # later supersedes it (new Hot Reset, the test script, counted).
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=2e-6) # Idle init after 20 cycles.
        idle_first = [s[1] for s in usb3_host_idle_script(ssp=True).steps if s[0] == OP_SEND][:4]
        test_first = [s[1] for s in usb3_host_script(ssp=True).steps if s[0] == OP_SEND][:4]
        tx      = []
        resets  = []
        def generator():
            yield dut._control.fields.idle_init.eq(1) # (Off by default.)
            yield link.sink.ready.eq(1)
            yield link.u0.eq(1)
            req_d, hot_reset = 0, None
            for cycle in range(900):
                if cycle == 450:
                    yield dut._control.fields.enable.eq(1)
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset = cycle
                    yield link.u0.eq(0)
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        yield link.u0.eq(1)
                        hot_reset = None
                req_d = req
                yield
                if (yield link.sink.valid):
                    tx.append((cycle, (yield link.sink.data) & 0xffffffff))
            self.resets_csr = (yield dut._resets.status)
            self.passes     = (yield dut._passes.status)
            self.status     = (yield dut._status.status)
        run_simulation(dut, generator())
        def contains(words, seq):
            return any(words[i:i + len(seq)] == seq for i in range(len(words)))
        idle_tx = [w for c, w in tx if c < 450]
        test_tx = [w for c, w in tx if c > 450]
        self.assertTrue(resets and 20 <= resets[0] < 60)    # Idle: Hot Reset after idle_delay.
        self.assertTrue(contains(idle_tx, idle_first))      # Idle link initialization.
        self.assertTrue(any(c > 450 for c in resets))       # Test run: a new Hot Reset.
        self.assertTrue(contains(test_tx, test_first))      # Test script.
        self.assertEqual(self.resets_csr, 1)                # Only the test run Hot Reset counted.

    def test_idle_init_with_u0_exits(self):
        # Device leaving U0 every few cycles before the idle link initialization (unacknowledged
        # Header Packets: PENDING_HP_TIMER Recoveries): the idle delay counts the time without a
        # test run, not the U0 time, the idle Hot Reset is still requested.
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=5e-6) # 50 cycles.
        resets = []
        def generator():
            yield dut._control.fields.idle_init.eq(1) # (Off by default.)
            yield link.sink.ready.eq(1)
            req_d = 0
            for cycle in range(400):
                # U0 for 15 cycles, out of U0 for 5 (until the Hot Reset is requested).
                if not resets:
                    yield link.u0.eq((cycle % 20) < 15)
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                req_d = req
                yield
        run_simulation(dut, generator())
        self.assertTrue(resets and resets[0] < 120, resets)

    def test_idle_init_after_training(self):
        # U0 entered after a training (Polling.Idle: Header Sequence Numbers reset on both sides): the
        # idle link initialization starts at once (Advertisements), without a Hot Reset nor the
        # idle_delay wait (t67: else the Device requests a Recovery every PENDING_HP_TIMER for 10ms).
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=1e-3) # 10000 cycles.
        idle_first = [s[1] for s in usb3_host_idle_script(ssp=True).steps if s[0] == OP_SEND][:4]
        tx, resets = [], []
        def generator():
            yield dut._control.fields.idle_init.eq(1)
            yield link.sink.ready.eq(1)
            req_d = 0
            for cycle in range(300):
                yield link.polling_idle.eq(cycle in range(10, 14))
                yield link.ltssm_state.eq(link.ltssm_states["Polling.Idle" if cycle < 20 else "U0"])
                yield link.u0.eq(cycle >= 20)
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                req_d = req
                yield
                if (yield link.sink.valid):
                    tx.append((cycle, (yield link.sink.data) & 0xffffffff))
        run_simulation(dut, generator())
        words = [w for c, w in tx]
        starts = [i for i in range(len(words)) if words[i:i + len(idle_first)] == idle_first]
        self.assertEqual(resets, [])
        self.assertTrue(starts, "idle link initialization not started after the training")
        self.assertLess(tx[starts[0]][0], 60)

    def run_idle_u0_exit(self, exit_state):
        # Idle link initialization done (the Device LMPs received), then a U0 exit through
        # exit_state and back to U0: returns (Hot Reset request cycles, words sent after the U0
        # re-entry).
        link = FakeLink()
        dut  = USB3HostScript(link, sys_clk_freq=10e6, idle_delay=2e-6) # Idle init after 20 cycles.
        resets, tx = [], []
        def generator():
            yield dut._control.fields.idle_init.eq(1)
            yield link.sink.ready.eq(1)
            yield link.u0.eq(1)
            req_d, hot_reset, back = 0, None, None
            for cycle in range(1200):
                req = (yield link.hot_reset_req)
                if req and not req_d:
                    resets.append(cycle)
                if req and hot_reset is None:
                    hot_reset = cycle
                    yield link.u0.eq(0)
                    yield link.ltssm_state.eq(link.ltssm_states["HotReset.Active"])
                if hot_reset is not None:
                    yield link.hot_reset.eq(cycle == hot_reset + 5)
                    if cycle == hot_reset + 20:
                        yield link.u0.eq(1)
                        yield link.ltssm_state.eq(link.ltssm_states["U0"])
                        hot_reset = None
                        back = cycle
                # Device LMPs (HPSTART words) after the first idle U0 entry.
                lmp = (back is not None) and (cycle - back in [10, 80]) and len(resets) == 1
                yield link.source.valid.eq(lmp)
                yield link.source.data.eq(0xfbfbfbf7 if lmp else 0)
                yield link.source.ctrl.eq(0xf if lmp else 0)
                yield link.source.words.eq(1)
                # U0 exit through exit_state at cycle 500, back to U0 at 520.
                if cycle == 500:
                    yield link.u0.eq(0)
                    yield link.ltssm_state.eq(link.ltssm_states[exit_state])
                if cycle == 520:
                    yield link.u0.eq(1)
                    yield link.ltssm_state.eq(link.ltssm_states["U0"])
                req_d = req
                yield
                if cycle > 520 and (yield link.sink.valid):
                    tx.append((yield link.sink.data) & 0xffffffff)
            self.done = (yield dut.model.done)
        run_simulation(dut, generator())
        return resets, tx

    def test_idle_run_kept_through_recovery(self):
        # Recovery out of the test runs after the idle link initialization: no new Hot Reset, the
        # Advertisement (LGOOD_n) sent on the U0 re-entry (no Device PENDING_HP_TIMER Recovery).
        resets, tx = self.run_idle_u0_exit("Recovery.Active")
        self.assertEqual(len(resets), 1, resets)
        self.assertIn(0xfefefef7, tx) # Link Commands (Advertisement) sent after the U0 re-entry.
        # U0 exit to a state other than Recovery: the idle run is left, a new idle link
        # initialization (Hot Reset) after idle_delay, as before.
        resets, tx = self.run_idle_u0_exit("Polling.Idle")
        self.assertEqual(len(resets), 2, resets)

if __name__ == "__main__":
    unittest.main()
