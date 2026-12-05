#
# This file is part of USB3-PIPE project.
#
# Copyright (c) 2019-2026 Florent Kermarrec <florent@enjoy-digital.fr>
# SPDX-License-Identifier: BSD-2-Clause

"""Host <-> Device Verilator simulations (sim.py): Gen 1x1 link training to U0 and Gen 1x2 (sim.py
--lanes 2): SuperSpeedPlus Polling (SCD1/SCD2, LBPM PHY Capability/Ready: Gen 1x2 negotiated), link
training to U0 on both lanes, 64-bit PRBS packets checked on both sides with lane-to-lane skew, per
lane polarity inversion and per lane SKP Ordered Sets differences."""

import re
import sys
import unittest
import subprocess

from pathlib import Path

import pytest

from test.common import get_output_dir

pytestmark = pytest.mark.sim

ROOT = Path(__file__).resolve().parents[1]

# Simulation output checks -------------------------------------------------------------------------

def _host_rx_words(out):
    """HOST_RX words of the simulation output, (data, ctrl, data in transmission byte order)."""
    words = []
    for m in re.finditer(r"HOST_RX ([0-9a-f]{8}) ([0-9a-f])", out):
        v = int(m.group(1), 16)
        words.append((v, int(m.group(2), 16), int.from_bytes(v.to_bytes(4, "big"), "little")))
    return words

def device_packets_crc_errors(out):
    """Device Header Packets (CRC-16/CRC-5) and Link Commands (CRC-5) received by the host model
    with errors: (packets checked, errors)."""
    from usb3_pipe.crc import crc16, crc5
    words, n, errors, i = _host_rx_words(out), 0, 0, 0
    while i < len(words):
        data, ctrl, _ = words[i]
        if (data, ctrl) == (0xfbfbfbf7, 0xf) and i + 4 < len(words):
            hdr = b"".join(w[2].to_bytes(4, "little") for w in words[i+1:i+4])
            crc, lcw = words[i+4][2] & 0xffff, words[i+4][2] >> 16
            n += 1
            errors += not ((crc16(list(hdr)) == crc) and (crc5(lcw & 0x7ff) == (lcw >> 11)))
            i += 5
        elif (data, ctrl) == (0xfefefef7, 0xf) and i + 1 < len(words):
            v = words[i+1][2]
            n += 1
            errors += not (((v & 0xffff) == (v >> 16)) and (crc5(v & 0x7ff) == ((v >> 11) & 0x1f)))
            i += 2
        else:
            i += 1
    return n, errors

def host_lgood_times(out):
    """Times (cycles) of the LGOOD_n received by the host model (HOST_LCRX logs)."""
    times, pending = [], None
    for line in out.splitlines():
        m = re.match(r"HOST_LCRX\s+(\d+)", line)
        if m:
            pending = int(m.group(1))
        m = re.match(r"HOST_RX ([0-9a-f]{8}) 0$", line)
        if m and pending is not None:
            v = int.from_bytes(int(m.group(1), 16).to_bytes(4, "big"), "little") & 0x7ff
            if (v & 0x7f0) == 0:
                times.append(pending)
            pending = None
    return times

def host_lgood_latencies(out):
    """Host Header Packet -> device LGOOD_n latencies (cycles) from the host model timing logs
    (after the last host U0 entry, the first LGOOD_n being the Advertisement)."""
    hp, lgood, pending, adv = [], [], None, True
    for line in out.splitlines():
        if "HOST entering U0" in line:
            hp, lgood, pending, adv = [], [], None, True
        m = re.match(r"HOST_HPTX\s+(\d+)", line)
        if m:
            hp.append(int(m.group(1)))
        m = re.match(r"HOST_LCRX\s+(\d+)", line)
        if m:
            pending = int(m.group(1))
        m = re.match(r"HOST_RX ([0-9a-f]{8}) 0$", line)
        if m and pending is not None:
            v = int.from_bytes(int(m.group(1), 16).to_bytes(4, "big"), "little") & 0x7ff
            if (v & 0x7f0) == 0:
                if adv:
                    adv = False
                else:
                    lgood.append(pending)
            pending = None
    return [l - h for h, l in zip(hp, lgood)]

class TestPHY(unittest.TestCase):
    def test_phy_reaches_idle(self):
        # Repo root = ../
        root = Path(__file__).resolve().parents[1]

        # Sim scrpt.
        sim_script = root / "sim.py"
        self.assertTrue(sim_script.exists(), f"Missing simulation script: {sim_script}")

        cmd = [sys.executable, str(sim_script), "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(
                cmd,
                cwd     = str(root),
                stdout  = subprocess.PIPE,
                stderr  = subprocess.STDOUT,
                text    = True,
                timeout = 100,   # seconds
                check   = False,
            )
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") if isinstance(e.stdout, str) else ""
            self.fail("Simulation timeout (100s) before reaching Idle.\n\n" + out[-4000:])

        out = p.stdout or ""

        # If the sim failed, show the tail to help debug quickly.
        if p.returncode != 0:
            self.fail(f"Simulation exited with code {p.returncode}.\n\n" + out[-4000:])

        # Look for both host/dev reaching Polling.Idle.
        host_idle = re.search(r"HOST entering U0 state",  out)
        dev_idle  = re.search(r"DEV\s+entering U0 state", out)

        if not (host_idle and dev_idle):
            self.fail(
                "Did not observe both Host and Dev entering U0.\n\n"
                "---- tail ----\n" + out[-4000:]
            )

    def test_phy_hot_resets(self):
        # Host directed to 4 back to back Hot Resets after the script (sim.py --host-hot-reset 4),
        # each one at the U0 entry after the previous one: the HotReset.Active entries are skewed by
        # the Recovery, each side leaves HotReset.Active only after a full TS2 burst with Reset=0
        # sent (7.5.12.2), all back to U0 (no tHotResetActiveTimeout/tHotResetExitTimeout to
        # eSS.Inactive).
        root = Path(__file__).resolve().parents[1]
        cmd  = [sys.executable, str(root / "sim.py"), "--host-hot-reset", "4",
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=1200, check=False)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        self.assertIn("HOST script done", out, tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertEqual(len(re.findall(side + r"\s*entering HotReset.Exit state", out)), 4, tail)
            self.assertNotRegex(out, side + r"\s*entering eSS.Inactive", tail)

    def test_phy_gen2_capable(self):
        # Gen 2x1 capable Host/Device (sim.py --gen2-capable): SuperSpeedPlus Polling with Gen 2
        # negotiated on both sides (training then continues at Gen 1 speed: no Gen 2 speed switch).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--gen2-capable",
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=600)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertRegex(out, side + r"\s*SSP entering DONE state \(x2: 0, gen2: 1\)", tail)
            self.assertRegex(out, side + r"\s*entering U0 state", tail)
        self.assertIn("HOST script done", out, tail)

    def test_phy_gen2_capable_ss_device(self):
        # Gen 2x1 capable Host with a SuperSpeed Device (sim.py --gen2-capable --dev-ss): SuperSpeed
        # fallback of the Host (16 Polling.LFPS bursts without SCD, 7.5.4.3.1), the Device counted
        # the SCD1 bursts as Polling.LFPS and is already in Polling.RxEQ: the Host sends its 4
        # Polling.LFPS bursts and follows, U0 at Gen 1 and enumeration (no training loop).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--gen2-capable", "--dev-ss",
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=600)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        self.assertRegex(out, r"HOST\s*SSP entering SS-FALLBACK state", tail)
        self.assertNotRegex(out, r"DEV\s*SSP entering", tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertEqual(len(re.findall(side + r"\s*entering Polling\.RxEQ state", out)), 1, tail)
            self.assertRegex(out, side + r"\s*entering U0 state", tail)
        self.assertIn("HOST script done", out, tail)
        self.assertNotIn("Simulation timeout", out, tail)

    def test_phy_gen2(self):
        # Gen 2x1 Host/Device (sim.py --gen2): Gen 2 negotiated in the SuperSpeedPlus Polling, then
        # Gen 2 training (TSEQ/TS1/TS2 128b/132b blocks, SDS/Logical Idle) to U0 on raw words, then
        # the enumeration with the Gen 2 packet framing in the Data Blocks.
        cmd = [sys.executable, str(ROOT / "sim.py"), "--gen2",
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=900)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertRegex(out, side + r"\s*SSP entering DONE state \(x2: 0, gen2: 1\)", tail)
            for state in ["Polling.RxEQ", "Polling.Active", "Polling.Configuration",
                "Polling.Idle", "U0"]:
                self.assertRegex(out, side + r"\s*entering " + state.replace(".", r"\.") + " state",
                    tail)
        self.assertIn("HOST script done", out, tail)

    def run_link_words2(self, args, recovery=False):
        # Device core on PHY words pairs (64-bit Link Layer/Bulk endpoints, sim.py --link-words 2):
        # enumeration and Bulk loopback with the host script, no Recovery (unless recovery).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--link-words", "2", *args,
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=900)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        self.assertIn("HOST script done", out, tail)
        if not recovery:
            self.assertNotRegex(out, r"entering Recovery\.Active state", tail)
        return out, tail

    def test_phy_link_words2(self):
        # Gen 1: words pairs <-> Gen 1 PIPE words adapters.
        self.run_link_words2([])

    def test_phy_gen2_link_words2(self):
        # Gen 2: words pairs to/from the Gen 2 framing (DPP data 8 bytes per cycle).
        self.run_link_words2(["--gen2"])

    def test_phy_dev_pipe_cd(self):
        # Gen 1: Device LTSSM/Link Layer/Core at half the PIPE frequency (USB3PHY pipe_cd, words
        # pairs: Logical Idle filtering, RX words packing, TX packets store-and-forward).
        self.run_link_words2(["--dev-pipe-cd"])

    def test_phy_gen2_dev_pipe_cd(self):
        # Gen 2 with the Device LTSSM/Link Layer/Core at half the PIPE frequency (USB3PHY pipe_cd):
        # SuperSpeedPlus Polling/Gen 2 training through the LTSSM <-> PIPEs resynchronization, Gen 2
        # words pairs and LGOOD_n/LCRD_x fast path through the AsyncFIFOs, RX credits throttling.
        self.run_link_words2(["--gen2", "--dev-pipe-cd"])

    def test_phy_gen2_80_dev_pipe_cd(self):
        # Gen 2 on 80-bit raw words (ex: GW5A GTR12 1:4 gear at 125MHz) with the Device Link Layer
        # at half the PIPE frequency: framing/packing at 32 bytes per cycle at the Link Layer
        # frequency (blocks pairs/blocks buffers between the PIPE and the Link Layer clock domains).
        self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80"])

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_ssc_itp(self):
        # Same with the Host SSC and ITPs (SKP Ordered Sets between the packets, long SKP OS).
        self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80", "--ssc",
            "--host-itp"])

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_recovery(self):
        # Same with the Host directed to Recovery from U0 after the script: Recovery at Gen 2 on
        # 80-bit raw words (Data Blocks -> TS1/TS2 -> SDS/Logical Idle), back to U0 on both sides.
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--host-recovery"], recovery=True)
        for side in ["HOST", r"DEV\s"]:
            self.assertRegex(out, side + r"\s*entering Recovery\.Idle state", tail)
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_burst_out(self, extra=[]):
        # Gen 2 80-bit with Bulk OUT bursts of max size DPs back to back (as a host with queued
        # transfers) and a reactive host model (LGOOD_n/LCRD_x for each device Header Packet as soon
        # as received): no Recovery, device Header Packets/Link Commands CRCs, LGOOD_n latency of
        # the Link Layer slower than the line rate bounded (DPPs buffered before the next DPH).
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--host-burst-out", "4", "--host-burst-len", "1024", *extra])
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)
        n, errors = device_packets_crc_errors(out)
        self.assertGreater(n, 50)
        self.assertEqual(errors, 0)
        latencies = host_lgood_latencies(out)
        self.assertGreaterEqual(len(latencies), 16)
        self.assertLess(max(latencies), 1333) # 10us at the 133MHz host model clock.

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_lbad(self, extra=[]):
        # Gen 2 80-bit Bulk OUT burst with a DPH CRC error: device LBAD, Header Packets (and their
        # DPPs) ignored until the host LRTY, retransmission accepted: no Recovery, CRCs, and the
        # retransmitted DPHs acknowledged without waiting for the ignored DPPs (skipped at the DPP
        # data rate).
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--host-lbad-test", "--host-burst-len", "1024", "--dev-loopback-depth", "4096", *extra])
        self.assertIn("HOST_LBAD_RX", out, tail)
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)
        n, errors = device_packets_crc_errors(out)
        self.assertEqual(errors, 0)
        # LGOOD_n latency of the retransmitted DPH (first LGOOD_n after the last host LRTY ones).
        section = out[out.index("HOST_LBAD_RX"):]
        hptx   = [int(t) for t in re.findall(r"HOST_HPTX\s+(\d+)", section)]
        self.assertGreaterEqual(len(hptx), 3)
        retx   = hptx[-3] # First retransmitted DPH.
        lgoods = [t for t in host_lgood_times(section) if t > retx]
        self.assertTrue(len(lgoods) > 0)
        self.assertLess(lgoods[0] - retx, 800) # ~450 cycles for a normal DPH (6us at 133MHz).

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_quads(self):
        # Gen 2 80-bit with 128-bit Link Layer words (USB3PHY link_words=4: RX words quads from the
        # 32 bytes framing, DPP data received 16 bytes per cycle, 128-bit Bulk endpoints).
        self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--link-words", "4"])

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_quads_burst_out(self):
        # Bulk OUT bursts (see test_phy_gen2_80_dev_pipe_cd_burst_out) on 128-bit Link Layer words.
        self.test_phy_gen2_80_dev_pipe_cd_burst_out(["--link-words", "4"])

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_quads_lbad(self):
        # DPH CRC error/LBAD/LRTY (see test_phy_gen2_80_dev_pipe_cd_lbad) on 128-bit Link Layer
        # words.
        self.test_phy_gen2_80_dev_pipe_cd_lbad(["--link-words", "4"])

    @pytest.mark.slow
    def test_phy_gen1_duplex(self):
        # Gen 1 (32-bit Link Layer words) full duplex: Bulk OUT DPs streamed (Rx Header Buffer
        # credits) while the device sends Bulk IN DPs: no Recovery, CRCs.
        cmd = [sys.executable, str(ROOT / "sim.py"), "--host-burst-duplex", "4", "--host-burst-len",
            "1024", "--dev-loopback-depth", "4096", "--output-dir", str(get_output_dir(self))]
        p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=900)
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        self.assertIn("HOST script done", out, tail)
        self.assertNotRegex(out, r"entering Recovery\.Active state", tail)
        section = out[out.index("HOST_MARK          9"):]
        n, errors = device_packets_crc_errors(section)
        self.assertGreater(n, 80)
        self.assertEqual(errors, 0)

    @pytest.mark.slow
    def test_phy_gen1_duplex_skp(self):
        # Gen 1 full duplex at full rate: ACK TP behind each OUT DP, SKP Ordered Sets at the packets
        # boundaries: the framing shifted by 2 symbols right behind a packet or a Link Command (the
        # framing aligner lost the end of the word before the shift: Recovery storm on hardware).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--host-burst-duplex", "64",
            "--host-burst-duplex-skp", "--host-burst-len", "1024", "--dev-loopback-depth", "4096",
            "--output-dir", str(get_output_dir(self))]
        p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=900)
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        self.assertIn("HOST script done", out, tail)
        self.assertNotRegex(out, r"entering Recovery\.Active state", tail)

    def test_phy_gen2_80_dev_pipe_cd_quads_duplex(self):
        # Full duplex on 128-bit Link Layer words: Bulk OUT DPs streamed while the device sends Bulk
        # IN DPs (looped back data): no Recovery, CRCs, host Header Packets acknowledged (LGOOD_n)
        # within the host PENDING_HP_TIMER while the device transmits DPPs.
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--link-words", "4", "--host-burst-duplex", "4", "--host-burst-len", "1024",
            "--dev-loopback-depth", "4096"])
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)
        section = out[out.index("HOST_MARK          9"):]
        n, errors = device_packets_crc_errors(section)
        self.assertGreater(n, 80)
        self.assertEqual(errors, 0)
        latencies = host_lgood_latencies(section)
        self.assertGreaterEqual(len(latencies), 20)
        self.assertLess(max(latencies), 1333) # 10us at the 133MHz host model clock.

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_quads_recovery_mid(self):
        # Host directed Recovery between Bulk OUT DPs on 128-bit Link Layer words, Advertisements on
        # the U0 re-entry (host model: as soon as its LTSSM is in U0), then Bulk OUT/IN: no device
        # Recovery request (ex: PENDING_HP_TIMER without the host Advertisement), CRCs.
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--link-words", "4", "--host-recovery-mid", "--host-burst-len", "1024",
            "--dev-loopback-depth", "4096"], recovery=True)
        self.assertIn("HOST_ADVERTISEMENT", out, tail)
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)

    @pytest.mark.slow
    def test_phy_gen2_80_dev_pipe_cd_quads_recovery_cut(self):
        # Host directed Recovery cutting a Bulk OUT DP (DPH acknowledged, DPP incomplete): the DPP
        # completed as missing at the U0 exit (its DPH processed, Rx Header Buffer freed), the DP
        # requested again (ACK TP retry) and sent again by the host, then Bulk OUT/IN: no device
        # Recovery request, CRCs.
        out, tail = self.run_link_words2(["--gen2", "--dev-pipe-cd", "--gen2-data-width", "80",
            "--link-words", "4", "--host-recovery-mid", "--host-recovery-cut", "--host-burst-len",
            "1024", "--dev-loopback-depth", "4096"], recovery=True)
        self.assertIn("HOST_ADVERTISEMENT", out, tail)
        self.assertNotRegex(out, r"Link Layer Recovery request", tail)
        n, errors = device_packets_crc_errors(out)
        self.assertEqual(errors, 0)

    def test_phy_dev_pipe_cd_no_u1u2(self):
        # Device without U1/U2 (USB3PHY with_u1u2=False) and LTSSM/Link Layer/Core at half the PIPE
        # frequency (FPGAs with slower fabrics): Host LGO_U1/LGO_U2 rejected (LXU), script done.
        self.run_link_words2(["--dev-pipe-cd", "--dev-no-u1u2", "--host-pm"])

    def test_phy_gen2_lpm(self):
        # Gen 2 U1/U2 (sim.py --gen2 --host-lpm): Host model LGO_U1/LGO_U2 after the enumeration,
        # U1/U2 exits (LFPS) and Recovery at Gen 2 back to U0, script done.
        cmd = [sys.executable, str(ROOT / "sim.py"), "--gen2", "--host-lpm", "--link-words", "2",
            "--output-dir", str(get_output_dir(self))]
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=900)
        except subprocess.TimeoutExpired:
            self.fail("Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, "Simulation failed." + tail)
        for state in ["U1", "U2", r"Recovery\.Active"]:
            self.assertRegex(out, r"DEV\s*entering " + state + " state", tail)
        self.assertIn("HOST script done", out, tail)

# Gen 1x2 (sim.py --lanes 2) -----------------------------------------------------------------------

CONFIGS_SLOW = {
    "lane0_late"     : ["--lane0-delay", "1", "--lane1-delay", "0", "--lane1-word-shift", "0"],
    "lane1_late"     : ["--lane1-delay", "1", "--lane1-word-shift", "0"],
    "no_skew"        : ["--lane1-delay", "0", "--lane1-word-shift", "0"],
    "ppm_m300"       : ["--ppm", "-300"],
    "ppm_p300"       : ["--ppm", "300"],
    "long_gaps"      : ["--prbs-gap-bits", "6"],
    # Lane 0 late by a word, Lane 1 word shift (lanes latencies: COM words 2 words apart, half the
    # TS period).
    "lane0_late_shift": ["--lane0-delay", "1", "--lane1-delay", "0", "--lane1-word-shift", "2"],
}

class TestPHYX2Core(unittest.TestCase):
    """Gen 1x2 PHYs with the Host script/Device Core on USB3PHYX2Link (sim.py --lanes 2 --lanes-core):
    SuperSpeedPlus at Gen 1x2, or Gen 1x1 on Lane 0, enumeration and Bulk loopback."""
    def run_sim(self, name, args):
        cmd = [sys.executable, str(ROOT / "sim.py"), "--lanes", "2", "--lanes-core",
            "--output-dir", str(get_output_dir(self, name))] + args
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=1200)
        except subprocess.TimeoutExpired:
            self.fail(f"{name}: Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, f"{name}: Simulation failed." + tail)
        self.assertIn("HOST script done", out, tail)
        self.assertNotIn("Simulation timeout", out, tail)
        self.assertRegex(out, r"HOST\s*entering U0 state", tail)
        self.assertRegex(out, r"DEV\s*entering U0 state", tail)
        return out

    def test_core_x2(self):
        # Gen 1x2: SuperSpeedPlus Link Layer (4-bit HSEQ, Type 1/Type 2 credits) on the striped lanes,
        # 64-bit Device endpoints.
        out = self.run_sim("core_x2", ["--dev-mode", "x2"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 1, gen2: 0\)")
        self.assertRegex(out, r"DEV\s*lanes deskewed")

    def test_core_x2_dev_pipe_cd(self):
        # Gen 1x2 Device with its USB3PHYX2Link lanes side (TX packer/packets buffers, RX packet
        # aligner) in the PIPE domain and its LTSSM/Link Layer/Core at half the frequency (words pairs
        # through AsyncFIFOs, RX throttling: Tang Mega 138K Pro split Device Core build), crossed
        # lanes.
        out = self.run_sim("core_x2_dev_pipe_cd", ["--dev-mode", "x2", "--dev-pipe-cd", "--lanes-crossed"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 1, gen2: 0\)")

    def test_core_x2_dev_pipe_cd_x1(self):
        # The same, Gen 1x1 negotiated (Device not x2 capable): Lane 0 words through the CDC (TX
        # packets stored and forwarded, no Logical Idle inside a packet).
        self.run_sim("core_x2_dev_pipe_cd_x1", ["--dev-mode", "x1", "--dev-pipe-cd"])

    def test_core_x2_dev_pipe_cd_x2_disable_host_script(self):
        # Gen 1x1 negotiated by an x2 capable split Device (x2 disabled at runtime) with the hardware
        # scripted host: after the run's Hot Reset the Host enters U0 ~30 cycles before the Device
        # and sends its Advertisement at once. The Gen 1x1 RX words are kept from the Host's first
        # Logical Idle word (rx_keep, as at Gen 1x2): no Device Link Layer Recovery (without it:
        # LCRD_C first, out of order, a Recovery after each Hot Reset: the Gen 1x1 Recovery storm of
        # the Tang Mega 138K Pro Device Core on hardware).
        out = self.run_sim("core_x2_dev_pipe_cd_x2_disable_host_script", ["--dev-pipe-cd",
            "--dev-x2-disable", "--host-script", "2000"])
        self.assertRegex(out, r"HOST\s*entering HotReset.Active state")
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_host_pipe_cd(self):
        # Hardware scripted host with its LTSSM/script at half the lanes frequency (USB3PHYX2Link
        # lanes side in the PIPE domain: Tang Mega 138K Pro split Host build) and a split Device (two
        # Tang Mega 138K Pro), Gen 1x2.
        out = self.run_sim("core_x2_host_pipe_cd", ["--host-pipe-cd", "--dev-pipe-cd", "--dev-mode",
            "x2", "--lanes-crossed", "--host-script", "2000"])
        self.assertRegex(out, r"HOST\s*SSP entering DONE state \(x2: 1, gen2: 0\)")
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_host_pipe_cd_x1(self):
        # Split scripted host, Gen 1x1 (Device x2 disabled at runtime): the script words go one per
        # entry to the Gen 1x1 TX packets buffer (DPH + 1024-byte DPP: 259 entries, more than the 256
        # of the Device Core link: the DPP never sent, script timeout without the 512 entries buffer).
        out = self.run_sim("core_x2_host_pipe_cd_x1", ["--host-pipe-cd", "--dev-x2-disable",
            "--host-script", "2000"])
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_dev_pipe_cd_recovery(self):
        # Gen 1x2 with pipe_cd, Host directed to Recovery from U0 after the script: the lanes TS1
        # seen by the Device LTSSM (sys) after its U0 exit (level resynchronized, not only the rising
        # edge already taken in U0), both sides back to U0.
        out = self.run_sim("core_x2_dev_pipe_cd_recovery", ["--dev-mode", "x2", "--dev-pipe-cd",
            "--lanes-crossed", "--host-recovery"])
        tail = "\n---- tail ----\n" + out[-4000:]
        for side in ["HOST", r"DEV\s"]:
            self.assertRegex(out, side + r"\s*entering Recovery\.Idle state", tail)
            self.assertGreaterEqual(len(re.findall(side + r"\s*entering U0 state", out)), 2, tail)
        after = out.split("HOST directed to Recovery", 1)[-1]
        self.assertNotRegex(after, r"entering (eSS\.Inactive|Polling\.LFPS) state", tail)
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_crossed(self):
        # Gen 1x2 with a flipped USB Type-C plug (lanes swap).
        out = self.run_sim("core_x2_crossed", ["--dev-mode", "x2", "--lanes-crossed"])
        self.assertRegex(out, r"DEV\s*lanes swap: 1")
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 1, gen2: 0\)")

    def test_core_x2_hot_resets(self):
        # Gen 1x2 Acorn Mini lanes (crossed, TX inverted), Host directed to 4 back to back Hot
        # Resets after the script, each one at the U0 entry after the previous one (as the hardware
        # scripted host between its runs): HotReset.Active entries skewed by the Recovery, each
        # side leaving HotReset.Active only after a full Reset=0 TS2 burst sent (7.5.12.2), all
        # back to U0 (no tHotResetActiveTimeout/tHotResetExitTimeout to eSS.Inactive).
        out = self.run_sim("core_x2_hot_resets", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--host-hot-reset", "4"])
        tail = "\n---- tail ----\n" + out[-4000:]
        for side in ["HOST", r"DEV\s"]:
            self.assertEqual(len(re.findall(side + r"\s*entering HotReset.Exit state", out)), 4, tail)
            self.assertNotRegex(out, side + r"\s*entering eSS.Inactive", tail)

    def test_core_x2_deskew_lost(self):
        # Gen 1x2 Acorn Mini lanes, Host deskew lost at the end of a directed Recovery (Recovery.Idle,
        # as at the end of the TS2 on two Acorn Minis): U0 entered without deskew, Recovery once the
        # deskew search is armed (Logical Idle gap), deskew re-acquired on its TS1, both back to U0.
        # (In simulation the Device is in U0 a few cycles after the Host either way: the case of a
        # Device still in Recovery.Idle receiving TS1 is not reproduced here.)
        out = self.run_sim("core_x2_deskew_lost", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--host-recovery", "--host-deskew-clear"])
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertIn("HOST deskew cleared in Recovery.Idle", out, tail)
        after = out[out.index("HOST deskew cleared"):]
        self.assertRegex(after, r"HOST\s*lanes deskewed", tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertRegex(after, side + r"\s*entering U0 state", tail)
            self.assertNotRegex(out, side + r"\s*entering eSS.Inactive", tail)

    def check_compliance_exit(self, name, args):
        # Device started alone (Host PHY held in reset longer than tPollingLFPSTimeout, as a Device
        # board loaded before the Host board): Device in Compliance (without the Host Polling.LFPS
        # its Configuration Lane is not known), Host port reset policy: Warm Reset when U0 is not
        # reached, detected by the Device on the physical lane of the Host Configuration Lane
        # (crossed lanes: lanes swap in Compliance), both back to U0, script done.
        out = self.run_sim(name, ["--lanes-crossed", "--lanes-tx-inverted", "--timer-scale", "100",
            "--host-start-delay", "600000", "--host-port-reset", "--max-cycles", "6000000"] + args)
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertRegex(out, r"DEV\s*entering Compliance state", tail)
        self.assertIn("HOST port reset", out, tail)
        self.assertRegex(out, r"DEV\s*entering WarmReset state", tail)
        self.assertRegex(out, r"DEV\s*lanes swap: 1", tail)
        return out

    def test_core_x2_compliance_exit(self):
        self.check_compliance_exit("core_x2_compliance", ["--dev-mode", "x2"])

    def test_core_x1_compliance_exit(self):
        # Device not x2 capable (Gen 1x1 negotiated after the Warm Reset).
        out = self.check_compliance_exit("core_x1_compliance", ["--dev-mode", "x1"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 0, gen2: 0\)")

    def test_core_x2_host_script_idle(self):
        # Hardware scripted host (bench/usb3_soc.py USB3HostScript) idle before its run, as on the
        # boards (two Acorn Minis lanes): idle link initialization at the U0 entry after the training
        # (no Hot Reset: Header Sequence Numbers reset by Polling; link init, reactive acknowledges),
        # no Device Recovery request while the host is idle (without it: one every
        # PENDING_HP_TIMER), then the run (Hot Reset) done.
        out = self.run_sim("core_x2_host_script_idle", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000"])
        self.assertIn("HOST script enabled", out)
        self.assertNotIn("DEV  Link Layer Recovery request", out)
        self.assertEqual(len(re.findall(r"HOST\s*entering HotReset.Active state", out)), 1) # The run.

    def test_core_x2_host_script_idle_recovery(self):
        # Recovery out of the test runs (one SKP Symbol error on a lane while the scripted host is
        # idle): the idle run is kept through the Recovery, its Advertisement sent on the U0
        # re-entry. Without it, no Advertisement until the next idle link initialization and a
        # Device PENDING_HP_TIMER Recovery every ~12us (two Acorn Minis: Recovery storms).
        out = self.run_sim("core_x2_host_script_idle_recovery", ["--dev-mode", "x2",
            "--lanes-crossed", "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-skp-error", "50000,h2d,1"])
        self.assertIn("LANE SKP SYMBOL ERROR", out)
        self.assertIn("HOST_ADVERTISEMENT", out)
        self.assertNotIn("DEV  Link Layer Recovery request", out)
        self.assertEqual(len(re.findall(r"HOST\s*entering HotReset.Active state", out)), 1) # The run.

    def test_core_x2_lane_slip(self):
        # Host Lane 1 losing 2 COM Symbols (one 16-bit transceiver word) at the start of its last
        # TS2 before the run's U0 (two Acorn Minis, looping loads): the partial COM word clears the
        # deskew (Recovery at once instead of every destriped word corrupted until the Device
        # PENDING_HP_TIMER), the TX words held out of U0 are dropped (no stale LCSTART before the
        # next Advertisement) and the run is done without a Device Link Layer Recovery request.
        out = self.run_sim("core_x2_lane_slip", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-slip", "900648,1"])
        self.assertRegex(out, r"HOST LANE\s+1 RX SLIP")
        self.assertRegex(out, r"HOST\s*lanes partial COM word")
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_lane_slip_recovery_idle(self):
        # Host Lane 1 losing a 16-bit word after the last COM of the Device's Recovery TS2s, Host in
        # Recovery.Idle with the Device already in U0 (t55, Tang Lane 1 RX_VLD_OUT gap): the lane
        # descrambler out of step never sees the Idle Symbols; the Device Recovery TS1 bring the
        # Host back to Recovery.Active (was: Recovery.Idle until tRecoveryIdleTimeout, eSS.Inactive
        # on both sides and a retrain through Polling).
        out = self.run_sim("core_x2_lane_slip_recovery_idle", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-slip", "900648,1,900941,1"])
        self.assertRegex(out, r"\[00900941\] HOST LANE\s+1 RX SLIP")
        self.assertNotRegex(out, r"(HOST|DEV)\s*entering eSS.Inactive state")

    def test_core_x2_lanes_reinit(self):
        # Device transceivers re-initialized in U0 (USB3LanesDebug xcvr_reinit: both SerDes TX in
        # electrical idle and RX words lost for 10us, as the GTP TX/RX and Quad PLL reset sequences):
        # Recovery, back to U0 at Gen 1x2, then the scripted host run done (no lanes RX errors
        # re-initialization in U0 since t60: the Recovery comes later, the deskew kept).
        out = self.run_sim("core_x2_lanes_reinit", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lanes-reinit", "700000,dev"])
        self.assertIn("DEV  TRANSCEIVERS RE-INITIALIZED", out)
        after = lambda pattern: [int(t) for t in re.findall(r"\[(\d+)\] " + pattern, out)
            if 700000 < int(t) < 900000]
        self.assertNotEqual(after(r"DEV\s*entering Recovery.Active"), [])
        self.assertNotEqual(after(r"DEV\s*entering U0"), [])
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_lane_com_error(self):
        # The first 2 COM Symbols of the last Host Lane 1 TS2 before the run's U0 received as decode
        # errors (K28.4, t6 on two Acorn Minis: the first COM Symbols of a TS1/TS2, often on both
        # lanes): the word aligner keeps its alignment (it moved 2 Symbols later on the first intact
        # COM: Lane 1 2 Symbols off in U0, partial COM words, Recoveries), no lane shifted.
        self.check_lane_com_error("core_x2_lane_com_error", "900649,1")

    def test_core_x2_lane_com_error_data(self):
        # Same, the first 2 COM Symbols received as valid data Symbols (a bit error giving another
        # valid code in the running disparity: no substitution): the alignment kept as well (the
        # COM run ends where a 4 COM run on the current alignment ends).
        self.check_lane_com_error("core_x2_lane_com_error_data", "900649,1,data")

    def check_lane_com_error(self, name, error):
        out = self.run_sim(name, ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-com-error", error])
        self.assertRegex(out, r"HOST LANE\s+1 RX COM ERRORS")
        self.assertNotRegex(out, r"lanes partial COM word")
        late = [int(t) for t in re.findall(r"\[(\d+)\] \w+\s*entering Recovery.Active", out)
            if int(t) > 900649]
        self.assertEqual(late, [])
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_skp_error_d2h(self):
        # SKP Symbol error on a Device -> Host lane: the Host Recovery, then the run restarted with
        # a Hot Reset, the Host in U0 ~24 cycles before the Device: the Host Advertisement received
        # in the Device HotReset.Exit is kept until its U0 (rx_keep), no Device PENDING_HP_TIMER
        # Recovery for a missing Advertisement.
        out = self.run_sim("core_x2_skp_error_d2h", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-skp-error", "303000,d2h,0"])
        self.assertRegex(out, r"HOST\s*lanes odd SKP run")
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_skp_error(self):
        # One SKP Symbol with an 8b/10b error on a single lane during the scripted host run: the
        # lane SKP removal keeps it (lane shifted by one Symbol from the other lane, no COM word in
        # U0 to detect it). Without the SKP runs parity check, every destriped word was corrupted
        # until the Device PENDING_HP_TIMER Recovery (as on two Acorn Minis); now a Recovery at once
        # (odd SKP run), then the run restarted (Hot Reset) and done.
        out = self.run_sim("core_x2_skp_error", ["--dev-mode", "x2", "--lanes-crossed",
            "--lanes-tx-inverted", "--no-host-skp", "--host-script", "900000",
            "--lane-skp-error", "303000,h2d,1"])
        self.assertIn("LANE SKP SYMBOL ERROR", out)
        self.assertRegex(out, r"DEV\s*lanes odd SKP run")
        self.assertNotIn("DEV  Link Layer Recovery request", out)

    def test_core_x2_tx_shift(self):
        # Gen 1x2 with the Host/Device TX packets delayed by 3 symbols: packets starting on Lane 1,
        # at any symbol position of the 64-bit words (LaneRXAligner).
        out = self.run_sim("core_x2_tx_shift", ["--dev-mode", "x2", "--lanes-tx-shift", "3"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 1, gen2: 0\)")

    @pytest.mark.slow
    def test_core_x2_tx_shift_6(self):
        # Gen 1x2 with the TX packets delayed by 6 symbols (packets starting on Lane 0, second half
        # of the 64-bit words).
        out = self.run_sim("core_x2_tx_shift_6", ["--dev-mode", "x2", "--lanes-tx-shift", "6"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 1, gen2: 0\)")

    @pytest.mark.slow
    def test_core_x2_lpm(self):
        # Gen 1x2: U1/U2 entries/exits (x2 PM timers) and Recovery to U0.
        out = self.run_sim("core_x2_lpm", ["--dev-mode", "x2", "--host-lpm"])
        self.assertRegex(out, r"DEV\s*entering U2 state")

    def test_core_x1(self):
        # Device USB3PHY(lanes=2) not x2 capable: Gen 1x1 negotiated, Device Core on Lane 0.
        out = self.run_sim("core_x1", ["--dev-mode", "x1"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 0, gen2: 0\)")

    def test_core_x1_crossed(self):
        # Flipped USB Type-C plug: Configuration Lane on the Device SerDes 1 (lanes swap).
        out = self.run_sim("core_x1_crossed", ["--dev-mode", "x1", "--lanes-crossed"])
        self.assertRegex(out, r"DEV\s*lanes swap: 1")

    def test_core_x1_runtime(self):
        # Device built Gen 1x2 capable (USB3PHYX2Link), Gen 1x2 disabled at runtime (x2_enable,
        # bench/usb3_lanes.py x2-disable): Gen 1x1 negotiated, SuperSpeed operation, script done.
        out = self.run_sim("core_x1_runtime", ["--dev-mode", "x2", "--dev-x2-disable",
            "--no-host-skp", "--lanes-crossed", "--lanes-tx-inverted"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 0, gen2: 0\)")

    def test_core_x1_data(self):
        # Gen 1x1 negotiated on the Acorn Mini lanes (crossed, TX inverted), script without SKP
        # Ordered Sets requests and with the Bulk IN data checked (as the hardware scripted host
        # at Gen 1x1, bench/acorn.py --role host --no-x2 --lanes-core).
        out = self.run_sim("core_x1_data", ["--dev-mode", "x1", "--no-host-skp", "--lanes-crossed",
            "--lanes-tx-inverted"])
        self.assertRegex(out, r"DEV\s*SSP entering DONE state \(x2: 0, gen2: 0\)")

    def test_core_ss(self):
        # Gen 1x2 Host PHY with a Gen 1x1 SuperSpeed Device (SuperSpeed fallback of the Host).
        out = self.run_sim("core_ss", ["--dev-mode", "ss"])
        self.assertRegex(out, r"HOST\s*SSP entering SS-FALLBACK state")

    @pytest.mark.slow
    def test_core_x1_lpm(self):
        # U1/U2 entries/exits (LFPS on the Configuration Lane) and Recovery to U0.
        out = self.run_sim("core_x1_lpm", ["--dev-mode", "x1", "--host-lpm"])
        self.assertRegex(out, r"DEV\s*entering U2 state")

class TestPHYX2(unittest.TestCase):
    def run_sim(self, name, args, mode="x2", swap=False):
        # mode: x2 (Gen 1x2 negotiated), x1 (Gen 1x1 negotiated by two Gen 1x2 PHYs, Device not x2
        # capable) or ss (Gen 1x1 SuperSpeed Device, SuperSpeed fallback of the Host).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--lanes", "2",
            "--output-dir", str(get_output_dir(self, name))] + args
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, timeout=1200)
        except subprocess.TimeoutExpired:
            self.fail(f"{name}: Simulation timeout.")
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, f"{name}: Simulation failed." + tail)
        self.assertNotIn("Simulation timeout", out, f"{name}: No PRBS completion." + tail)
        x2 = int(mode == "x2")
        # Lanes swap detected by the Device only with crossed lanes (the Host keeps its lanes).
        self.assertEqual(len(re.findall(r"DEV\s*lanes swap: 1", out)), int(swap), tail)
        self.assertNotRegex(out, r"HOST\s*lanes swap", tail)
        for side in ["HOST", r"DEV\s"]:
            # SuperSpeedPlus Polling done with Gen 1x2/Gen 1x1 negotiated (SuperSpeed fallback of
            # the Host with a SuperSpeed Device).
            if mode == "ss":
                if side == "HOST":
                    self.assertRegex(out, side + r"\s*SSP entering SS-FALLBACK state", tail)
            else:
                self.assertRegex(out, side + r"\s*SSP entering DONE state \(x2: %d, gen2: 0\)" % x2, tail)
            # Single link training to U0, lanes deskewed (Gen 1x2).
            u0 = re.findall(side + r"\s*entering U0 state", out)
            self.assertEqual(len(u0), 1, f"{name}: {side} entered U0 {len(u0)} times." + tail)
            self.assertNotRegex(out, side + r"\s*entering (Recovery|eSS|Polling.ExitTo|Compliance)",
                tail)
            if x2:
                self.assertRegex(out, side + r"\s*lanes deskewed", tail)
        for side in ["HOST", "DEV"]:
            m = re.search(side + r" PRBS:\s+(\d+) words,\s+(\d+) packets,\s+(\d+) errors, x2:\s*(\d)",
                out)
            self.assertIsNotNone(m, f"{name}: No {side} PRBS report." + tail)
            self.assertGreater(int(m.group(2)), 0)
            self.assertEqual(int(m.group(3)), 0, f"{name}: {side} PRBS errors." + tail)
            self.assertEqual(int(m.group(4)), x2)

    def test_phy_x2(self):
        # Device RX Lane 1 late by 2 Symbols (1 word delay, 2 Symbols word shift), Host Lane 1 TX
        # inverted, extra SKP Ordered Sets alternately on Lane 1/Lane 0.
        self.run_sim("nominal", [])

    def run_skp_error(self, name, direction, lane):
        # One SKP Symbol received with an error on a single lane in U0 (8b/10b error, kept by the
        # SKP removal): the lane is shifted by one Symbol from the other lane, without any COM word
        # in U0 to detect it. The odd SKP run triggers a Recovery, the lanes are deskewed again on
        # the TS1 and the receiver's PRBS completes without error (without the check: no Recovery,
        # every destriped word corrupted). The partner's PRBS stream is cut by the Recovery.
        cmd = [sys.executable, str(ROOT / "sim.py"), "--lanes", "2",
            "--lane-skp-error", f"3000,{direction},{lane}",
            "--output-dir", str(get_output_dir(self, name))]
        p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=1200)
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, tail)
        self.assertNotIn("Simulation timeout", out, tail)
        rx = {"h2d": "DEV", "d2h": "HOST"}[direction]
        self.assertRegex(out, r"LANE SKP SYMBOL ERROR", tail)
        self.assertRegex(out, rx + r"\s*lanes odd SKP run", tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertEqual(len(re.findall(side + r"\s*entering Recovery.Active state", out)), 1, tail)
            self.assertEqual(len(re.findall(side + r"\s*entering U0 state", out)), 2, tail)
        self.assertEqual(len(re.findall(r"lanes deskewed", out)), 3, tail)
        m = re.search(rx + r" PRBS:\s+(\d+) words,\s+(\d+) packets,\s+(\d+) errors, x2:\s*1", out)
        self.assertIsNotNone(m, tail)
        self.assertEqual(int(m.group(3)), 0, tail)

    def test_phy_x2_skp_error(self):
        self.run_skp_error("phy_x2_skp_error", "h2d", 1)

    def test_phy_x2_skp_error_d2h(self):
        self.run_skp_error("phy_x2_skp_error_d2h", "d2h", 0)

    def test_phy_x2_fallback_x1(self):
        # Device not Gen 1x2 capable: Gen 1x1 negotiated (LBPM), single lane on Lane 0 (Lane 1 in
        # electrical idle), extra SKP Ordered Sets on the Host Lane 0 (framing re-alignment).
        self.run_sim("fallback_x1", ["--dev-mode", "x1"], mode="x1")

    def test_phy_x2_crossed(self):
        # Flipped USB Type-C plug: Host Lane 0/1 on the Device SerDes 1/0, the Device detects the
        # Configuration Lane (lanes swap) from the Host Polling.LFPS.
        self.run_sim("crossed", ["--lanes-crossed"], swap=True)

    def test_phy_x2_crossed_fallback_x1(self):
        # Flipped plug, Gen 1x1 negotiated: single lane on the Device SerDes 1.
        self.run_sim("crossed_x1", ["--lanes-crossed", "--dev-mode", "x1"], mode="x1", swap=True)

    def test_phy_x2_tx_inverted(self):
        # All the lanes TX inverted on both PHYs (as the LiteX Acorn Baseboard Mini SFP lanes): the
        # four RX polarities flipped in Polling.Active (Lane 1 polarity from its TS1, 6.13.7).
        self.run_sim("tx_inverted", ["--lanes-tx-inverted"])

    def test_phy_x2_x1_runtime(self):
        # Device built Gen 1x2 capable, Gen 1x2 disabled at runtime (x2_enable = 0): Gen 1x1
        # negotiated, single lane on Lane 0, flipped plug and inverted lanes.
        self.run_sim("x1_runtime", ["--dev-x2-disable", "--lanes-crossed", "--lanes-tx-inverted"],
            mode="x1", swap=True)

    def test_phy_x2_dev_pipe_cd(self):
        # Device Gen 1x2 lanes logic (PIPEs, lanes datapath) and PRBS stand-ins at the SerDes
        # frequency, its LTSSM/SuperSpeedPlus Polling at half of it (USB3PHY lanes=2 pipe_cd: Tang
        # Mega 138K Pro Gen 1x2), crossed and inverted lanes.
        self.run_sim("dev_pipe_cd", ["--dev-pipe-cd", "--lanes-crossed", "--lanes-tx-inverted"],
            swap=True)

    def test_phy_x2_dev_pipe_cd_x1(self):
        # The same, Gen 1x1 negotiated (single lane on the swapped Lane 0).
        self.run_sim("dev_pipe_cd_x1", ["--dev-pipe-cd", "--dev-x2-disable", "--lanes-crossed"],
            mode="x1", swap=True)

    @pytest.mark.slow
    def test_phy_x2_host_retrain_warm_reset(self):
        # Gen 1x1 negotiated with crossed lanes (Device Lane 0 on its SerDes 1), then the Host PHY
        # held in reset alone (bench: usb3_debug.py retrain on the Host board, t16r): the Device stays
        # in U0 (no Link Layer timeout with the PRBS stand-ins) until the Host port reset Warm Reset,
        # detected on its swapped Lane 0 after tResetDelay (~25ms): both sides train again to U0, PRBS
        # completed (~15M cycles).
        cmd = [sys.executable, str(ROOT / "sim.py"), "--lanes", "2", "--lanes-crossed",
            "--dev-x2-disable", "--prbs-words", "400000", "--host-phy-reset", "620000,12500",
            "--host-port-reset", "--host-port-reset-timeout", "6e-3",
            "--output-dir", str(get_output_dir(self, "host_retrain"))]
        p = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=1800)
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, tail)
        self.assertNotIn("Simulation timeout", out, tail)
        after = out[out.index("HOST PHY RESET RELEASED"):]
        self.assertRegex(after, r"HOST port reset \(Warm Reset requested\)", tail)
        self.assertRegex(after, r"DEV\s*entering WarmReset state", tail)
        self.assertEqual(len(re.findall(r"DEV\s*entering U0 state", out)), 2, tail)
        self.assertRegex(out, r"HOST PRBS:\s*\d+ words,\s*\d+ packets,\s*0 errors", tail)

    def test_phy_x2_x1_warm_reset_u0(self):
        # Gen 1x1 negotiated (Device x2 disabled), then a Host Warm Reset in U0 with SerDes models
        # decoding no errors for a while after each RX reset (as the Artix7 GTP receiving the Warm
        # Reset LFPS, two Acorn Minis: Host x2-enable). The Device lanes RX errors monitor does not
        # re-initialize its lane in U0: the Warm Reset is detected after tResetDelay, both sides
        # train again to U0 and the PRBS run completes. Before: the lane re-initialized again and
        # again, the Device stayed in U0 (no Warm Reset detected), simulation timeout.
        name = "x1_warm_reset_u0"
        cmd  = [sys.executable, str(ROOT / "sim.py"), "--lanes", "2", "--dev-x2-disable",
            "--prbs-words", "1000000", "--host-warm-reset", "700000", "--rx-reset-quiet", "20000",
            "--output-dir", str(get_output_dir(self, name))]
        p    = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=1800)
        out  = p.stdout or ""
        tail = "\n---- tail ----\n" + out[-4000:]
        self.assertEqual(p.returncode, 0, tail)
        self.assertNotIn("Simulation timeout", out, tail)
        self.assertIn("HOST WARM RESET REQUEST", out, tail)
        self.assertRegex(out, r"DEV\s*entering WarmReset state", tail)
        for side in ["HOST", r"DEV\s"]:
            self.assertEqual(len(re.findall(side + r"\s*entering U0 state", out)), 2, tail)

    def test_phy_x2_fallback_ss(self):
        # Gen 1x1 SuperSpeed Device (no SCD): SuperSpeed fallback of the Host, Lane 0 only.
        self.run_sim("fallback_ss", ["--dev-mode", "ss"], mode="ss")

    @pytest.mark.slow
    def test_phy_x2_configs(self):
        for name, args in CONFIGS_SLOW.items():
            with self.subTest(config=name):
                self.run_sim(name, args)
