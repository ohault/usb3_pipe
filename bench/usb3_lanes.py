#!/usr/bin/env python3

#
# This file is part of USB3-PIPE project.
#
# Copyright (c) 2026 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause

"""USB3 Gen 1x2 link test client (bench/acorn.py --lanes 2: USB3PHYDebug, USB3LanesDebug and
PRBSLinkTester CSRs, through litex_server), one board per litex_server.

Two Acorn Baseboard Minis, SFP-0 <-> SFP-0 and SFP-1 <-> SFP-1 (SFP DAC cables), one board in each
role:
  ./bench/acorn.py --lanes 2 --role host   --with-jtagbone --output-dir build/acorn_x2_host   --build --load
  ./bench/acorn.py --lanes 2 --role device --with-jtagbone --output-dir build/acorn_x2_device --build --load

Load the Host board first: a Device started alone keeps polling (Polling.LFPS timeouts and Rx.Detect)
and trains when the Host comes up; a Device found in Compliance only leaves it on a Warm Reset
(retrain the Host board then).

Examples (litex_server --jtag on ports 1234/1235, one per board):
  ./bench/usb3_lanes.py --port 1234 --csr-csv build/acorn_x2_host/csr.csv status
  ./bench/usb3_lanes.py --port 1235 --csr-csv build/acorn_x2_device/csr.csv retrain --wait 2
  ./bench/usb3_lanes.py --port 1235 --csr-csv build/acorn_x2_device/csr.csv prbs --duration 60
  ./bench/usb3_lanes.py --port 1235 --csr-csv build/acorn_x2_device/csr.csv watch

Gen 1x2 Device Core between the two boards (Host: scripted USB host, Device: loopback example):
  ./bench/acorn.py --lanes 2 --role host   --lanes-core --with-jtagbone --output-dir build/acorn_x2_host_script --build --load
  ./bench/acorn.py --lanes 2 --role device --lanes-core --example loopback --with-jtagbone --output-dir build/acorn_x2_device_core --build --load
  ./bench/usb3_lanes.py --port 1234 --csr-csv build/acorn_x2_host_script/csr.csv script --runs 100
"""

import json
import time
import argparse

from common import add_remote_args, open_remote # First: repository root on the path.

from usb3_debug import USB3DebugClient

LANES_COUNTERS = ["deskew"] + [f"lane{lane}_{name}" for lane in range(2)
    for name in ["ts1", "ts1_inv", "ts2", "rx_errors_cycles"]]

PRBS_COUNTERS = ["tx_words", "rx_words", "rx_packets", "rx_errors", "rx_resyncs",
    "rx_half_markers", "rx_lane1_late", "rx_lane1_early"] # Last three: --with-lanes-counters builds.

PRBS_WORD_BYTES = {1: 8, 0: 4} # 64-bit link words (x2), 32-bit (Gen 1x1 negotiated, Lane 0).

# USB3 Lanes Client --------------------------------------------------------------------------------

class USB3LanesClient:
    def __init__(self, bus):
        self.bus = bus
        self.dbg = USB3DebugClient(bus)

    def reg(self, name):
        return getattr(self.bus.regs, name)

    def has_prbs(self):
        # PRBS Link-Layer stand-ins (not in the --lanes-core builds: USB3 Device Core instead).
        return hasattr(self.bus.regs, "usb3_prbs_control")

    def prbs(self):
        return {name: self.reg(f"usb3_prbs_{name}").read() for name in PRBS_COUNTERS
            if hasattr(self.bus.regs, f"usb3_prbs_{name}")} # rx_resyncs: not in the older builds.

    def status(self):
        dbg    = self.dbg.status()
        status = self.reg("usb3_lanes_debug_status").read()
        r = {
            "time_us"        : dbg["time_us"],
            "ltssm_state"    : dbg["ltssm_state"],
            "x2"             : (status >> 0) & 0x1,
            "gen2"           : (status >> 1) & 0x1,
            "deskew_aligned" : (status >> 2) & 0x1,
            "lane_swap"      : (status >> 3) & 0x1,
            "ready"          : [(status >> (4 + lane)) & 0x1 for lane in range(2)],
            "rx_idle"        : [(status >> (6 + lane)) & 0x1 for lane in range(2)],
            "rx_polarity"    : [(status >> (8 + lane)) & 0x1 for lane in range(2)],
            "rx_overflow"    : (status >> 10) & 0x1, # Link RX buffer (USB3PHYX2Link builds).
            "u0_count"       : dbg["u0"],
            "recovery_count" : dbg["recovery"],
        }
        r.update({name: self.reg(f"usb3_lanes_debug_{name}_count").read() for name in LANES_COUNTERS
            if hasattr(self.bus.regs, f"usb3_lanes_debug_{name}_count")}) # Not in the lean builds.
        # U0 exits requested by the lanes (Recovery causes) and lanes RX idle cycles in U0.
        for name in ["deskew_lost_u0", "lane_idle_u0", "realign_u0", "skp_odd_u0", "com_slip", "lane0_rx_idle_u0_cycles", "lane1_rx_idle_u0_cycles"] + [
            f"lane{lane}_{name}" for lane in range(2) for name in ["rx_buferror", "rx_realign", "rx_skp_odd", "rx_com_partial", "rx_errors_reinit",
            "rx_decode_errors", "rx_disparity_errors", "rx_com_decode_errors", "rx_com_disparity_errors",
            "rx_idle_raw_u0_cycles"]]:
            if hasattr(self.bus.regs, f"usb3_lanes_debug_{name}_count"):
                r[name] = self.reg(f"usb3_lanes_debug_{name}_count").read()
        # Last deskew pairing loss (builds since t41).
        if hasattr(self.bus.regs, "usb3_lanes_debug_deskew_loss"):
            loss = self.reg("usb3_lanes_debug_deskew_loss").read()
            r["deskew_loss"] = [name for i, name in enumerate(["clear", "overflow", "mismatch",
                "plain", "lane_idle", "realign", "debug_clear", "com_slip"]) if (loss >> i) & 1]
        # Deskew inputs seen since the last deskew_seen_clear (builds since t43).
        if hasattr(self.bus.regs, "usb3_lanes_debug_deskew_seen"):
            seen = self.reg("usb3_lanes_debug_deskew_seen").read()
            r["deskew_seen"] = [name for i, name in enumerate(["marker0", "marker1", "error0",
                "error1", "partial0", "partial1", "gap0", "gap1", "armed", "overflow", "aligned"])
                if (seen >> i) & 1]
        # U0 exit triggers (USB3PHYDebug, builds since t40): last exit and counts per trigger.
        if hasattr(self.bus.regs, "usb3_debug_u0_exit_cause"):
            from usb3_pipe.ltssm import U0_EXIT_CAUSES
            cause = self.reg("usb3_debug_u0_exit_cause").read()
            r["u0_exit_cause"] = [name for i, name in enumerate(U0_EXIT_CAUSES) if (cause >> i) & 1]
            r["u0_exits"] = {name: self.reg(f"usb3_debug_u0_exit_{name}_count").read()
                for name in U0_EXIT_CAUSES}
        if hasattr(self.bus.regs, "usb3_lanes_debug_control"):
            control = self.reg("usb3_lanes_debug_control").read()
            r["idle_recovery"]    = (control >> 0) & 0x1
            r["rx_errors_reinit"] = (control >> 1) & 0x1
            r["realign_recovery"] = (control >> 2) & 0x1
            r["x2_enable"]        = (control >> 3) & 0x1
            r["skp_recovery"]     = (control >> 4) & 0x1
            r["com_recovery"]     = (control >> 5) & 0x1
        # Per SerDes transceiver status/events (A7USB3SerDes builds since 93ea941+1).
        if hasattr(self.bus.regs, "usb3_lanes_debug_lane0_xcvr_status"):
            r["xcvr"] = [self.xcvr_status(lane) for lane in range(2)]
        for lane in range(2):
            for name in ["qpll_lock_lost", "tx_buferror"]:
                reg = f"usb3_lanes_debug_lane{lane}_{name}_count"
                if hasattr(self.bus.regs, reg):
                    r[f"lane{lane}_{name}"] = self.reg(reg).read()
        if hasattr(self.bus.regs, "usb3_lanes_debug_rx_drop_count"):
            r["rx_drop"] = self.reg("usb3_lanes_debug_rx_drop_count").read()
        if hasattr(self.bus.regs, "usb3_lanes_debug_lane0_tx_postcursor"):
            r["tx_postcursor"] = [self.reg(f"usb3_lanes_debug_lane{lane}_tx_postcursor").read()
                for lane in range(2)]
        if self.has_monitor():
            r["monitor"] = self.monitor()
        if self.has_prbs():
            r.update({f"prbs_{k}": v for k, v in self.prbs().items()})
        return r

    def clear(self):
        # PHY/lanes counters (the PRBS counters are free running, see PRBSLinkTester).
        self.dbg.clear()
        self.reg("usb3_lanes_debug_clear").write(1)

    def deskew_seen_clear(self):
        # Deskew inputs seen (sticky flags, builds since t43): restart the observation.
        if hasattr(self.bus.regs, "usb3_lanes_debug_deskew_seen_clear"):
            self.reg("usb3_lanes_debug_deskew_seen_clear").write(1)

    # Deskew search events recorder (LanesDeskewTrace, --with-deskew-trace builds).
    def has_deskew_trace(self):
        return hasattr(self.bus.regs, "usb3_lanes_debug_deskew_trace_status")

    def deskew_trace_arm(self, trigger="lost"):
        # Clear and restart the recording, frozen after the trigger (lost: deskew_lost rising, u0:
        # U0 entry).
        self.reg("usb3_lanes_debug_deskew_trace_control").write((int(trigger == "u0") << 1) | 1)

    def deskew_trace_status(self):
        v = self.reg("usb3_lanes_debug_deskew_trace_status").read()
        return {"frozen": v & 1, "ptr": (v >> 8) & 0xff, "count": (v >> 16) & 0xffff}

    def deskew_trace_read(self):
        # Entries oldest first: (timestamp in lanes clock cycles, flags names, lane words).
        from usb3_pipe.debug import DESKEW_TRACE_FLAGS
        st    = self.deskew_trace_status()
        depth = 64
        n     = min(st["count"], depth)
        start = st["ptr"] if st["count"] >= depth else 0
        out = []
        for k in range(n):
            self.reg("usb3_lanes_debug_deskew_trace_index").write((start + k) % depth)
            time.sleep(0.001)
            e = 0
            for i in range(4):
                e |= self.reg(f"usb3_lanes_debug_deskew_trace_entry{i}").read() << (32*i)
            ts    = (e & 0xffff) | ((e >> 104) << 16)
            flags = [name for j, name in enumerate(DESKEW_TRACE_FLAGS) if (e >> (16 + j)) & 1]
            words = [((e >> (32 + 36*lane)) & 0xffffffff, (e >> (64 + 36*lane)) & 0xf) for lane in range(2)]
            out.append((ts, flags, words))
        return out

    def idle_recovery(self, enable=True):
        # Recovery on a lane in electrical idle in U0 at Gen 1x2 (debug: 0 disables).
        control = self.reg("usb3_lanes_debug_control").read()
        self.reg("usb3_lanes_debug_control").write((control & ~0x1) | int(enable))

    def rx_errors_reinit(self, enable=True):
        # RX re-initialization of a lane with continuous decode errors (debug: 0 disables).
        control = self.reg("usb3_lanes_debug_control").read()
        self.reg("usb3_lanes_debug_control").write((control & ~0x2) | (int(enable) << 1))

    def skp_recovery(self, enable=True):
        # Recovery on a lane SKP run of odd length in U0 at Gen 1x2 (debug: 0 disables, still counted).
        control = self.reg("usb3_lanes_debug_control").read()
        self.reg("usb3_lanes_debug_control").write((control & ~0x10) | (int(enable) << 4))

    def com_recovery(self, enable=True):
        # Deskew cleared (Recovery in U0) on a partial COM word with the lanes deskewed (debug: 0
        # disables, still counted).
        control = self.reg("usb3_lanes_debug_control").read()
        self.reg("usb3_lanes_debug_control").write((control & ~0x20) | (int(enable) << 5))

    def tx_postcursor(self, values):
        # TX post-cursor pre-emphasis per SerDes (SerDes n on SFP-n, GTP TXPOSTCURSOR 0-31; runtime
        # control of the Acorn Gen 1x2 builds), applied at once (retrain to train with it).
        for lane, value in enumerate(values):
            assert 0 <= value < 32
            self.reg(f"usb3_lanes_debug_lane{lane}_tx_postcursor").write(value)

    def tx_diffctrl(self, values):
        # TX differential swing per SerDes (GTP TXDIFFCTRL 0-15, Acorn Gen 1x2 builds), at once.
        for lane, value in enumerate(values):
            assert 0 <= value < 16
            self.reg(f"usb3_lanes_debug_lane{lane}_tx_diffctrl").write(value)

    def tx_idle_force(self, values):
        # Forced TX electrical idle per SerDes (debug, Acorn Gen 1x2 builds).
        for lane, value in enumerate(values):
            self.reg(f"usb3_lanes_debug_lane{lane}_tx_idle_force").write(int(bool(value)))

    def xcvr_reinit(self):
        # Transceivers re-initialization (both SerDes TX/RX reset sequences and the Lane 0 Quad PLL,
        # held 10us): the link retrains (Recovery, or Rx.Detect and a full training).
        self.reg("usb3_lanes_debug_xcvr_reinit").write(1)

    def watchdog(self, timeout_ms=None):
        # Training watchdog (transceivers re-initialization after timeout_ms of training without U0,
        # 0: disabled): set the timeout (when given), return the timeout and re-initializations count
        # (None: no watchdog in the build).
        if not hasattr(self.bus.regs, "usb3_lanes_debug_watchdog_timeout"):
            return None
        if timeout_ms is not None:
            self.reg("usb3_lanes_debug_watchdog_timeout").write(timeout_ms)
        return {"timeout_ms": self.reg("usb3_lanes_debug_watchdog_timeout").read(),
                "count": self.reg("usb3_lanes_debug_watchdog_count").read()}

    def xcvr_status(self, lane):
        # SerDes transceiver status (USB3LanesDebug lane{n}_xcvr_status fields).
        v = self.reg(f"usb3_lanes_debug_lane{lane}_xcvr_status").read()
        r, offset = {}, 0
        for name, size in XCVR_STATUS_FIELDS:
            r[name] = (v >> offset) & (2**size - 1)
            offset += size
        return r

    def drp_read(self, lane, addr, timeout=1.0):
        # Transceiver DRP read (lane{n}_drp, selected on the DRP mux during the access: only with the
        # transceiver initialized, the GTP RX initialization uses the DRP).
        prefix = f"usb3_lanes_debug_lane{lane}_drp"
        self.reg(f"{prefix}_sel").write(1)
        try:
            self.reg(f"{prefix}_addr").write(addr)
            self.reg(f"{prefix}_we").write(0)
            self.reg(f"{prefix}_start").write(1)
            start = time.time()
            while not self.reg(f"{prefix}_done").read():
                if time.time() - start > timeout:
                    raise TimeoutError(f"DRP read lane {lane} addr 0x{addr:03x}")
            return self.reg(f"{prefix}_do").read()
        finally:
            self.reg(f"{prefix}_sel").write(0)

    def drp_dump(self, lane, addrs):
        return {f"0x{a:03x}": self.drp_read(lane, a) for a in addrs}

    def has_monitor(self):
        # Lanes noise monitor (LanesNoiseMonitor, Acorn Gen 1x2 builds since t13).
        return hasattr(self.bus.regs, "usb3_lanes_debug_monitor_control")

    def monitor(self):
        # Lanes noise monitor configuration, last window and counters.
        r = {}
        for reg, fields in MONITOR_FIELDS.items():
            if not hasattr(self.bus.regs, f"usb3_lanes_debug_monitor_{reg}"):
                continue
            v, offset = self.reg(f"usb3_lanes_debug_monitor_{reg}").read(), 0
            for name, size in fields:
                r[name] = (v >> offset) & (2**size - 1)
                offset += size
        for name in ["windows", "noisy", "reinits"]:
            r[f"{name}_count"] = self.reg(f"usb3_lanes_debug_monitor_{name}_count").read()
        return r

    def monitor_config(self, **kwargs):
        # Lanes noise monitor configuration (control/thresholds fields by name, others unchanged).
        for reg in ["control", "thresholds", "ratio"]:
            if not hasattr(self.bus.regs, f"usb3_lanes_debug_monitor_{reg}"):
                assert all(kwargs.get(name) is None for name, _ in MONITOR_FIELDS[reg]), f"no monitor {reg} in this build"
                continue
            v, offset = self.reg(f"usb3_lanes_debug_monitor_{reg}").read(), 0
            for name, size in MONITOR_FIELDS[reg]:
                if kwargs.get(name) is not None:
                    value = int(kwargs[name])
                    assert 0 <= value < 2**size, f"monitor {name}: {value}"
                    v = (v & ~((2**size - 1) << offset)) | (value << offset)
                offset += size
            self.reg(f"usb3_lanes_debug_monitor_{reg}").write(v)

    def x2_enable(self, enable=True):
        # Gen 1x2 advertised in the SuperSpeedPlus Polling (0: Gen 1x1 only), from the next training.
        control = self.reg("usb3_lanes_debug_control").read()
        self.reg("usb3_lanes_debug_control").write((control & ~0x8) | (int(enable) << 3))

    def prbs_enable(self, enable=True):
        self.reg("usb3_prbs_control").write(int(enable))

# USB3LanesDebug lane{n}_xcvr_status fields (A7USB3SerDes xcvr_status order): name, size.
XCVR_STATUS_FIELDS = [("tx_ready", 1), ("rx_ready", 1), ("qpll_lock", 1), ("qpll_refclk_lost", 1),
    ("tx_bufstatus", 2), ("rx_bufstatus", 3), ("rx_cdrlock", 1)]

# USB3LanesDebug lanes noise monitor (LanesNoiseMonitor) CSR fields: name, size.
MONITOR_FIELDS = {
    "control"       : [("enable", 1), ("windows", 4), ("holdoff", 4), ("window_ms", 12), ("max_reinits", 8)],
    "thresholds"    : [("disparity_threshold", 16), ("recoveries_threshold", 16)],
    "window"        : [("disparity0", 16), ("disparity1", 16)],
    "window_status" : [("recoveries", 16), ("streak", 4), ("holdoff_left", 4), ("budget", 1)],
    # Disparity errors per training criterion (builds since t14).
    "ratio"             : [("disparity_per_training", 8), ("min_trainings", 8), ("with_hot_reset", 1)],
    "window_hot_resets" : [("hot_resets", 16)],
}

def counters_delta(new, old):
    """32-bit wrapping counters differences."""
    return {k: (new[k] - old[k]) % 2**32 for k in new}

# Main ---------------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="USB3 Gen 1x2 link test client.")
    add_remote_args(parser)
    parser.add_argument("--wait",     default=1.0,  type=float, help="Wait time (s) after retrain.")
    parser.add_argument("--period",   default=1.0,  type=float, help="watch/prbs polling period (s).")
    parser.add_argument("--duration", default=10.0, type=float, help="prbs: test duration (s).")
    parser.add_argument("--runs",     default=1,    type=int,   help="script: runs of the scripted host.")
    parser.add_argument("--timeout",  default=2.0,  type=float, help="script: run timeout (s).")
    parser.add_argument("--lane",     default=None,             help="drp-dump: SerDes (0/1, default both).")
    parser.add_argument("--addrs",    default="0x000-0x0ff",    help="drp-dump: DRP addresses (START-END and/or A,B,...).")
    parser.add_argument("--value",    default=None,             help="tx-postcursor: TXPOSTCURSOR (0-31), one value or one per SerDes (ex: 6,10 for SFP-0/SFP-1).")
    parser.add_argument("--enable",               default=None, type=int, help="monitor: re-initialization on a sustained noise rate (1) or windows measured only (0).")
    parser.add_argument("--windows",              default=None, type=int, help="monitor: consecutive noisy windows triggering a re-initialization.")
    parser.add_argument("--holdoff",              default=None, type=int, help="monitor: windows not evaluated after a re-initialization.")
    parser.add_argument("--window-ms",            default=None, type=int, help="monitor: window length (ms).")
    parser.add_argument("--max-reinits",          default=None, type=int, help="monitor: re-initializations budget since the last clear (0: unlimited).")
    parser.add_argument("--disparity-threshold",  default=None, type=int, help="monitor: noisy window when a lane's RX disparity errors exceed it (0: disabled).")
    parser.add_argument("--recoveries-threshold", default=None, type=int, help="monitor: noisy window when the Recovery entries exceed it (0: disabled).")
    parser.add_argument("--disparity-per-training", default=None, type=int, help="monitor: noisy window when a lane's RX disparity errors exceed this many per training (0: disabled).")
    parser.add_argument("--min-trainings",          default=None, type=int, help="monitor: trainings in a window required by --disparity-per-training.")
    parser.add_argument("--with-hot-reset",         default=None, type=int, help="monitor: trainings = Recovery + Hot Reset entries (1) or Recovery entries only (0).")
    parser.add_argument("command",    choices=["status", "clear", "retrain", "watch", "prbs",
        "prbs-enable", "prbs-disable", "script",
        "idle-recovery-enable", "idle-recovery-disable", "rx-reinit-enable", "rx-reinit-disable",
        "x2-enable", "x2-disable", "skp-recovery-enable", "skp-recovery-disable",
        "com-recovery-enable", "com-recovery-disable", "tx-postcursor", "xcvr-reinit", "drp-dump", "monitor", "watchdog", "tx-diffctrl", "tx-idle-force",
        "deskew-trace"])
    parser.add_argument("--trace-trigger", default=None, choices=["lost", "u0"], help="deskew-trace: (re)arm the recording, frozen after the trigger (lost: deskew_lost rising, u0: U0 entry); without it: dump the recording.")
    args = parser.parse_args()

    bus   = open_remote(args)
    lanes = USB3LanesClient(bus)

    if args.command == "status":
        print(json.dumps(lanes.status()))
    elif args.command == "clear":
        lanes.clear()
    elif args.command in ["idle-recovery-enable", "idle-recovery-disable"]:
        lanes.idle_recovery(args.command == "idle-recovery-enable")
    elif args.command in ["rx-reinit-enable", "rx-reinit-disable"]:
        lanes.rx_errors_reinit(args.command == "rx-reinit-enable")
    elif args.command in ["com-recovery-enable", "com-recovery-disable"]:
        lanes.com_recovery(args.command == "com-recovery-enable")
    elif args.command == "tx-postcursor":
        # TX post-cursor pre-emphasis (no --value: print the current values).
        if args.value is not None:
            values = [int(v, 0) for v in args.value.split(",")]
            lanes.tx_postcursor(values*2 if len(values) == 1 else values)
        print(json.dumps({"tx_postcursor": lanes.status().get("tx_postcursor")}))
    elif args.command in ["skp-recovery-enable", "skp-recovery-disable"]:
        lanes.skp_recovery(args.command == "skp-recovery-enable")
    elif args.command in ["x2-enable", "x2-disable"]:
        # Gen 1x2 capability advertised (x2-disable: Gen 1x1 negotiated), then retrain.
        lanes.x2_enable(args.command == "x2-enable")
        lanes.dbg.retrain()
        lanes.reg("usb3_lanes_debug_clear").write(1)
        time.sleep(args.wait)
        print(json.dumps(lanes.status()))
    elif args.command in ["tx-diffctrl", "tx-idle-force"]:
        # TX swing (--value A[,B], 0-15) / forced TX electrical idle (--value A[,B], 0/1) per SerDes.
        values = [int(v, 0) for v in args.value.split(",")]
        values = values*2 if len(values) == 1 else values
        (lanes.tx_diffctrl if args.command == "tx-diffctrl" else lanes.tx_idle_force)(values)
        print(json.dumps({args.command: values}))
    elif args.command == "watchdog":
        # Training watchdog: timeout (--value, ms, 0: disabled) set when given, state (JSON).
        print(json.dumps({"watchdog": lanes.watchdog(None if args.value is None else int(args.value, 0))}))
    elif args.command == "xcvr-reinit":
        # Transceivers (both SerDes and the Quad PLL) re-initialized, counters cleared, status after
        # --wait.
        lanes.xcvr_reinit()
        lanes.reg("usb3_lanes_debug_clear").write(1)
        time.sleep(args.wait)
        print(json.dumps(lanes.status()))
    elif args.command == "monitor":
        # Lanes noise monitor: configuration (options given), then its state (JSON).
        lanes.monitor_config(enable=args.enable, windows=args.windows, holdoff=args.holdoff,
            window_ms=args.window_ms, max_reinits=args.max_reinits,
            disparity_threshold=args.disparity_threshold, recoveries_threshold=args.recoveries_threshold,
            disparity_per_training=args.disparity_per_training, min_trainings=args.min_trainings,
            with_hot_reset=args.with_hot_reset)
        print(json.dumps(lanes.monitor()))
    elif args.command == "drp-dump":
        # Transceiver DRP registers (JSON: {lane: {addr: value}}), to compare start-up draws.
        addrs = []
        for part in args.addrs.split(","):
            if "-" in part:
                a, b = (int(v, 0) for v in part.split("-"))
                addrs += list(range(a, b + 1))
            else:
                addrs.append(int(part, 0))
        lanes_list = [int(args.lane)] if args.lane is not None else [0, 1]
        print(json.dumps({lane: lanes.drp_dump(lane, addrs) for lane in lanes_list}))
    elif args.command == "retrain":
        lanes.dbg.retrain()
        lanes.reg("usb3_lanes_debug_clear").write(1)
        time.sleep(args.wait)
        print(json.dumps(lanes.status()))
        count, entries = lanes.dbg.history()
        print(json.dumps({"transitions": count, "history": entries}))
    elif args.command == "watch":
        last = None
        try:
            while True:
                s   = lanes.status()
                key = {k: v for k, v in s.items() if (k != "time_us") and not k.startswith("prbs_")}
                if key != last:
                    print(json.dumps(s), flush=True)
                    last = key
                time.sleep(args.period)
        except KeyboardInterrupt:
            pass
    elif args.command.startswith("prbs") and not lanes.has_prbs():
        raise SystemExit("No PRBS Link-Layer stand-ins in this build (--lanes-core: USB3 Device Core).")
    elif args.command == "prbs":
        # PRBS packets rate/errors from the counters differences (polled faster than the 32-bit
        # counters wrap: ~34s for the words at 125M words/s).
        assert args.period <= 10.0
        start    = time.time()
        last     = lanes.prbs()
        total    = {k: 0 for k in last}
        recovery = lanes.dbg.status()["recovery"]
        x2       = lanes.status()["x2"]
        word_bytes = PRBS_WORD_BYTES[x2] # Counters of the negotiated mode.
        tx_bytes = rx_bytes = 0
        while time.time() - start < args.duration:
            time.sleep(args.period)
            t     = time.time()
            prbs  = lanes.prbs()
            delta = counters_delta(prbs, last)
            word_bytes = PRBS_WORD_BYTES[lanes.status()["x2"]] # Mode may change (x2-disable/retrain).
            total = {k: total[k] + delta[k] for k in total}
            tx_bytes += delta["tx_words"]*word_bytes
            rx_bytes += delta["rx_words"]*word_bytes
            last  = prbs
            print(json.dumps({
                "time_s"       : round(t - start, 1),
                "tx_MBps"      : round(delta["tx_words"]*word_bytes/args.period/1e6, 1),
                "rx_MBps"      : round(delta["rx_words"]*word_bytes/args.period/1e6, 1),
                "rx_errors"    : delta["rx_errors"],
                "rx_resyncs"   : delta.get("rx_resyncs"),
                **{k: delta[k] for k in ["rx_half_markers", "rx_lane1_late", "rx_lane1_early"] if k in delta},
                "ltssm_state"  : lanes.dbg.status()["ltssm_state"],
            }), flush=True)
        elapsed = time.time() - start
        status  = lanes.status()
        print(json.dumps({
            "duration_s"   : round(elapsed, 1),
            "tx_bytes"     : tx_bytes,
            "rx_bytes"     : rx_bytes,
            "rx_packets"   : total["rx_packets"],
            "rx_errors"    : total["rx_errors"],
            "rx_resyncs"   : total.get("rx_resyncs"),
            **{k: total[k] for k in ["rx_half_markers", "rx_lane1_late", "rx_lane1_early"] if k in total},
            "rx_MBps"      : round(rx_bytes/elapsed/1e6, 1),
            "recoveries"   : status["recovery_count"] - recovery,
            "x2"           : status["x2"],
        }))
    elif args.command == "script":
        # Scripted USB host (bench/acorn.py --lanes 2 --role host --lanes-core): runs of the
        # enumeration + Bulk loopback script (Bulk IN data checked), failing step and script section.
        from usb3_soc import usb3_host_script
        from usb3_core.host_model import OP_MARK
        assert hasattr(bus.regs, "usb3_script_control"), "No scripted host in this build (--role host --lanes-core)."
        # Both scripts in the scripted host ROM (SuperSpeedPlus, then SuperSpeed from ss_start), or a
        # single one in older builds (usb3_script_ssp: its kind).
        if hasattr(bus.regs, "usb3_script_ss_start"):
            ss_start = lanes.reg("usb3_script_ss_start").read()
        else:
            ss = hasattr(bus.regs, "usb3_script_ssp") and not lanes.reg("usb3_script_ssp").read()
            ss_start = 0 if ss else 2**32
        scripts = {True: usb3_host_script(ssp=True), False: usb3_host_script(ssp=False)}
        def section(step):
            ssp    = step < ss_start
            script = scripts[ssp]
            name   = "start"
            for i, s in enumerate(script.steps[:(step if ssp else step - ss_start) + 1]):
                if s[0] == OP_MARK:
                    name = script.marks[s[1]]
            return name if ssp else f"ss:{name}"
        results = {"done": 0, "error": 0, "timeout": 0}
        for run in range(args.runs):
            # Run restart (enable 0 -> 1), the other control bits kept (idle_init).
            control = lanes.reg("usb3_script_control").read()
            lanes.reg("usb3_script_control").write(control & ~1)
            lanes.reg("usb3_script_control").write(control | 1)
            start = time.time()
            last  = 0 # Last step seen (the step is reset with the model when the link leaves U0).
            while True:
                step   = lanes.reg("usb3_script_step").read()
                status = lanes.reg("usb3_script_status").read()
                last   = step if step else last
                if status & 0b011:
                    result = "done" if (status & 0b001) else "error"
                    step   = lanes.reg("usb3_script_step").read() or last
                    break
                if time.time() - start > args.timeout:
                    result = "timeout" # Script not done (ex: link not in U0).
                    break
            results[result] += 1
            info = {}
            if result == "error" and hasattr(bus.regs, "usb3_script_error_step"):
                # Failing step latched at the error (the step counter restarts after it).
                e = lanes.reg("usb3_script_error_step").read()
                step = e & 0xffff
                info = {"error_ltssm": lanes.dbg.state_name((e >> 16) & 0xff),
                    "error_u0": (e >> 24) & 0x1, "error_x2": (e >> 25) & 0x1,
                    "error_u0_reentries": (e >> 26) & 0x3f}
                if hasattr(bus.regs, "usb3_script_error_info"):
                    # Words received at the error (and the one before), mismatch or timeout.
                    i = lanes.reg("usb3_script_error_info").read()
                    info.update({
                        "error_kind": "mismatch" if (i >> 8) & 0x1 else "timeout",
                        "error_word": f"{lanes.reg('usb3_script_error_data').read():08x}/{i & 0xf:x}",
                        "error_prev": f"{lanes.reg('usb3_script_error_prev').read():08x}/{(i >> 4) & 0xf:x}"})
            print(json.dumps({"run": run, "result": result, "step": step, "section": section(step),
                **info, "time_ms": round(1e3*(time.time() - start), 1)}), flush=True)
        lanes.reg("usb3_script_control").write(lanes.reg("usb3_script_control").read() & ~1)
        status = lanes.status()
        resets = {"resets_csr": lanes.reg("usb3_script_resets").read()} if hasattr(bus.regs, "usb3_script_resets") else {}
        if hasattr(bus.regs, "usb3_script_ss_start"):
            resets["ssp"] = lanes.reg("usb3_script_ssp").read() # Script of the last run.
        print(json.dumps({**results, "passes_csr": lanes.reg("usb3_script_passes").read(),
            "fails_csr": lanes.reg("usb3_script_fails").read(), **resets, "x2": status["x2"],
            "lane_swap": status["lane_swap"], "recovery_count": status["recovery_count"],
            "rx_overflow": status["rx_overflow"]}))
    elif args.command == "deskew-trace":
        if not lanes.has_deskew_trace():
            print("No deskew trace in this build (--with-deskew-trace).")
        elif args.trace_trigger is not None:
            lanes.deskew_trace_arm(args.trace_trigger)
            print("armed:", args.trace_trigger)
        else:
            print(lanes.deskew_trace_status())
            t0 = None
            for ts, flags, words in lanes.deskew_trace_read():
                t0 = ts if t0 is None else t0
                w = " ".join(f"{d:08x}/{c:x}" for d, c in words)
                print(f"{ts - t0:10d} {w}  {','.join(flags)}")
    elif args.command == "prbs-enable":
        lanes.prbs_enable(True)
    elif args.command == "prbs-disable":
        lanes.prbs_enable(False)

    bus.close()

if __name__ == "__main__":
    main()
