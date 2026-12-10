@AGENTS.md

# Project Memory (ohault/usb3_pipe fork)

Context for Claude sessions working on this fork. The general rules are in [AGENTS.md](AGENTS.md) and
[CONTRIBUTING.md](CONTRIBUTING.md) (tests, coding style, commits, hardware safety), which follow LiteX's
[LiteX for AI Agents](https://github.com/enjoy-digital/litex/blob/master/doc/wiki/LiteX-for-AI-Agents.md):
read that page first for LiteX itself (repository map, `--build --no-compile`, `litex_sim`,
`litex_server`/`RemoteClient`, LiteScope, the `litex_mcp` server, the agent skills in LiteX
`doc/agent/skills/`).

## LiteX Projects We Work On

- **USB3-PIPE** (this repository, fork of [enjoy-digital/usb3_pipe](https://github.com/enjoy-digital/usb3_pipe)):
  USB 3.2 Gen 1x2 (2x5Gbps, two lanes) on the LiteX Acorn Baseboard Mini + SQRL Acorn CLE-215+
  (Artix7 GTP), following [issue #140](https://github.com/enjoy-digital/usb3_pipe/issues/140).
- **LiteX Acorn Baseboard Mini** ([enjoy-digital/litex-acorn-baseboard](https://github.com/enjoy-digital/litex-acorn-baseboard)):
  two SFP cages (SFP-0 = J3, closest to the M.2; SFP-1 = J8, closest to the SATA), FTDI on USB-C J7
  (FT2232H on the user's boards, FT4232H on other revisions: JTAG channel A, UART channel B;
  `bench/acorn_ftdi.py`), J10 Pico-EZmate to the Acorn JTAG, power on USB-C J9.
- LiteX, Migen, LiteICLink, LiteX-Boards: dependencies (LiteX `master`); fixes needed there go
  upstream (see AGENTS.md "Contribute back").

## Branches

- `master`: tracks `enjoy-digital/usb3_pipe` master.
- `usb3.2-gen1-x2`: Gen 1x2 work (was `claude/usb3-pipe-proposal-vn9kxn`, upstream PR #152, closed
  by the maintainer: "explore 2 x 5 Gbps in a fork for now, discuss later if it works and is
  useful"). Develop here, merge `upstream/master` regularly (merge commits, no rebase). One
  exception (2026-11-09, user request): the history was rewritten once so that a single commit
  changes `README.md` since upstream master (force pushed).
- `fix/hot-reset-exit-rx-idle-spikes` (worktree `../usb3_pipe_upstream`): the general fixes from the
  Gen 1x2 work rebased on upstream master (HotReset.Active exit, RX idle filter spikes), upstream
  PR [enjoy-digital/usb3_pipe#173](https://github.com/enjoy-digital/usb3_pipe/pull/173).
- `fix/ssp-fallback` (worktree `../usb3_pipe_pr1`, from upstream master 52ee78d): upstream PR
  [enjoy-digital/usb3_pipe#190](https://github.com/enjoy-digital/usb3_pipe/pull/190) (2026-11-11,
  opened by the user: this session cannot reach enjoy-digital/usb3_pipe through the GitHub API):
  LTSSM SuperSpeed fallback of a SuperSpeedPlus port (training loop with a SuperSpeed partner,
  `sim.py --gen2-capable --dev-ss`) and x2/gen2 updated on the SuperSpeed fallback. PR 1 of the
  Gen 1x2 upstreaming split: merged by the maintainer (2026-11-11, 883736a), merged back into
  `usb3.2-gen1-x2`.
- `gen1x2-phy` (worktree `../usb3_pipe_pr2`, from upstream master 883736a): PR 2 of the split, the
  Gen 1x2 PHY (serdes tx_clk, ltssm lanes=2, phy/lanes, prbs/sim PRBS options, USB3LanesDebug, doc),
  6 topical commits; standard targets Verilog identical to master. Upstream PR
  [enjoy-digital/usb3_pipe#192](https://github.com/enjoy-digital/usb3_pipe/pull/192) (2026-11-12,
  opened by the user): merged by the maintainer (d1c6ccf), merged back into `usb3.2-gen1-x2` (the
  fork keeps its extras on top: Link adapters, packet aligner, debug A/B controls, bench, scripted
  host).
- `gen1x2-deskew` (worktree `../usb3_pipe_pr3`, from upstream master 5913e56): small PR 3 of the series (2026-11-19,
  user: keep Florent informed, small PRs): `LaneDeskew` hardware robustness (corrupted COM markers, error words
  disarm with the trailing/isolated exceptions, overflow/plain word clears, registered inputs), USB3PHY passes SUB,
  test_lanes deskew tests, PHY chapter: upstream PR
  [enjoy-digital/usb3_pipe#199](https://github.com/enjoy-digital/usb3_pipe/pull/199) (opened by the user). Merged by the maintainer (2026-11-19, 48e904d), merged back into `usb3.2-gen1-x2`. Fork-only debug outputs (lost, markers_in, words_in...) left out. Next small
  PRs planned: RXWordAligner shortened COM runs + shift escape; U0 Recovery triggers (lane slip, odd SKP run, TX
  flush/RX keep); TS2 two identical; pipe_cd split clocking (LTSSM outputs resynchronized as one group).
- `rx-word-aligner-com-runs` (worktree `../usb3_pipe_pr4`, from upstream master 48e904d): small PR 4 of the series,
  `RXWordAligner` alignment kept on shortened TS COM runs + shifted alignment escape (also the Gen 1 single lane RX
  path), test_datapath tests, datapath chapter; full upstream suite passing (7 known target example failures): upstream PR
  [enjoy-digital/usb3_pipe#200](https://github.com/enjoy-digital/usb3_pipe/pull/200) (opened by the user). Merged by the maintainer (1dabbd5), merged back into `usb3.2-gen1-x2` (2026-11-25).
- `ts2-identical` (worktree `../usb3_pipe_pr5`, from upstream master 1dabbd5): small PR 5 of the series (2026-11-25),
  `TSChecker` TS2 link configuration from two identical TS2, detection on 8 identical TS2 (7.5.4.9.2), test_training
  tests, link training chapter; full upstream suite passing (7 known target example failures): upstream PR
  [enjoy-digital/usb3_pipe#201](https://github.com/enjoy-digital/usb3_pipe/pull/201) (opened by the user).
- `pipe-cd-ltssm-levels` (worktree `../usb3_pipe_pr6`, from upstream master 1dabbd5): small PR 6 (2026-11-25), LTSSM
  controls resynchronized to pipe_cd as one group (`add_levels_stable`, the Gen 1x1 pipe_cd path: ECPIX-5/Tang Gen 1
  designs; the t32 TX scrambler reset in U0), TestLevelsStable (test_phy_pipe_cd), PHY architecture chapter; full
  upstream suite passing (7 known); fork aligned (add_lanes_levels_stable wraps it): upstream PR
  [enjoy-digital/usb3_pipe#202](https://github.com/enjoy-digital/usb3_pipe/pull/202) (opened by the user).
  The `rx_keep` PR waits for the Gen 1x2 Link interface upstream (no Link Layer on lanes=2 there).
  PR 7 attempt (2026-11-25, `com_slip` deskew clear + COM-at-head Recovery, `--lane-slip` ported): not opened, the
  upstream PRBS simulation recovers from the same slip without them (Recovery 10 cycles after U0, identical results
  with/without, also `--lane-skp 0`): their value shows only with Link Layer traffic (TestPHYX2Core, fork). To bundle
  with the Gen 1x2 Link interface PR (with rx_keep, Recovery.Idle TS1).
- `lanes-skp-parity` (worktree `../usb3_pipe_pr7`, from upstream master 1dabbd5): small PR 7 (2026-11-25), Recovery on an
  odd SKP run in U0 (`RXSKPParityCheck`, `add_rx_skp_check`, `lanes_skp_odd`), `sim.py --lane-skp-error` ported (upstream
  PRBS sim without it: ~16M errors, never recovers), test_skp/TestPHYX2 skp_error tests (fail without), manual; full
  upstream suite passing (7 known), Acorn Verilog identical: upstream PR
  [enjoy-digital/usb3_pipe#203](https://github.com/enjoy-digital/usb3_pipe/pull/203) (opened by the user).
- `pipe-cd-gen2-levels` (worktree `../usb3_pipe_pr8`, stacked on `pipe-cd-ltssm-levels`/#202): PR 8 (2026-11-25), the Gen 2
  capable pipe_cd path (`add_gen2_ltssm_cdc`) controls as one group, `ltssm_to_pipe` removed; full upstream suite passing
  (7 known), ECPIX-5 Verilog identical to #202, Tang --gen2-capable changes: upstream PR
  [enjoy-digital/usb3_pipe#204](https://github.com/enjoy-digital/usb3_pipe/pull/204) (opened by the user, stacked on
  #202: rebase on master after #202 merges). Fork: to port after the merge.
- `lanes-packet-aligner` (worktree `../usb3_pipe_pr9`, from upstream master 1dabbd5): PR 9 (2026-11-26, user: assume the
  SFP2USB hardware test OK, proceed with the PRs), `LanesTXPacker` + `LanesPacketAligner` (no user yet), test_lanes, PHY
  chapter: upstream PR [enjoy-digital/usb3_pipe#205](https://github.com/enjoy-digital/usb3_pipe/pull/205) (opened by the
  user). Series plan: PR 10 Gen 1x2 Link interface (USB3PHYX1Link/X2Link, ssp_lane_speed, sim --lanes-core,
  TestPHYX2Core, Link traffic robustness: rx_keep, TX drop out of U0, Recovery.Idle TS1, com_slip/COM-at-head), PR 11
  lanes=2 pipe_cd (+ X2Link cd), PR 12 Acorn/Tang Gen 1x2 bench (minimal).
- `gen1x2-link` (worktree `../usb3_pipe_pr10`, stacked on `lanes-packet-aligner`/#205): PR 10 (2026-11-26), the Gen 1x2
  Link interface (USB3PHYX2Link/USB3PHYX1Link without cd, LanesTXSymbolShift, TX words dropped outside U0,
  ssp_lane_speed + enable_ssp(lane_speed), sim --lanes-core/--lanes-tx-shift, TestPHYX2Core 12 tests,
  test_descriptors, manual); passes on the upstream PHY without the fork's robustness fixes, which go to PR 11
  (rx_keep, Recovery.Idle TS1, com_slip/COM-at-head); full suite passing (7 known): upstream PR
  [enjoy-digital/usb3_pipe#206](https://github.com/enjoy-digital/usb3_pipe/pull/206) (opened by the user).
- `gen1x2-link-robustness` (worktree `../usb3_pipe_pr11`, stacked on `gen1x2-link`/#206): PR 11 (2026-11-26), shown with
  the host model (no scripted host): `sim.py --lane-slip` ported (several slips), `lanes_com_slip` deskew clear
  (`--lane-slip 598360,1`: upstream Recovery loop, script never done), Recovery.Idle new TS1 -> Recovery.Active
  (`598360,1,598655,1`: without it eSS.Inactive + retrain), sim SerDes model word aligner always enabled (needed for
  the second case: lane 1 never realigned in Recovery.Idle otherwise), com_slip debug counter. Not included (no host
  model demonstration): COM-at-head Recovery, rx_keep. Slips in U0 loop on the fork too: host model restarts its script
  (HSEQ from 0) on any Recovery, a model artifact. Full suite 7 known: upstream PR
  [enjoy-digital/usb3_pipe#207](https://github.com/enjoy-digital/usb3_pipe/pull/207) (opened by the user).
- 2026-11-26: #202-#205 merged by the maintainer (#205 with renames: LaneTXPacker, LaneRXAligner, gen2_link_layout from
  framing.py; #203 RXSKPChecker): upstream master merged into `gen1x2-link` (79c13b3, LaneTXSymbolShift, LaneRXAligner
  reset out of U0 in USB3PHYX2Link) and `gen1x2-link-robustness` (a8d0617), full suite 7 known, slip A/B still failing
  without the fixes; pushed. Fork merged (fd2e8a5): upstream RXSKPChecker/LaneRXAligner/LaneTXPacker/ltssm_to_pipe
  (Gen 1x1 path) taken, fork LaneTXSymbolShift/debug controls/add_levels_stable (lanes)/sim lane options kept, fork
  X2Link RX aligner not reset out of U0 (rx_keep words before U0); full suite 7 known after the odd SKP display text
  fix.
- `gen1x2-pipe-cd` (worktree `../usb3_pipe_pr12`, stacked on `gen1x2-link-robustness`/#207): PR 12a (2026-11-26),
  USB3PHY lanes=2 pipe_cd (Gen 1): lanes logic in a `lanes_logic` submodule renamed to pipe_cd, LTSSM view
  (`add_lanes_ltssm_view` with upstream's `ltssm_to_pipe` group), `sim.py --lanes 2 --dev-pipe-cd` (PRBS), TestPHYX2
  dev_pipe_cd tests, USB3LanesDebug asserts no pipe_cd; no-pipe_cd Verilog structurally identical (names only). PR 12b
  (same branch, c2ed5bd): USB3PHYX2Link on a pipe_cd lanes PHY (`add_pipe_cd`: AsyncFIFOs, RX throttle, lanes view
  x2/tx_ready/rx_ready, aligner reset out of U0), `sim.py --lanes 2 --lanes-core --dev-pipe-cd`, TestPHYX2Core
  dev_pipe_cd tests (Gen 1x2/Gen 1x1, no Link Recovery request). Full suite 7 known: upstream PR
  [enjoy-digital/usb3_pipe#208](https://github.com/enjoy-digital/usb3_pipe/pull/208) (opened by the user).
- `gen1x2-acorn-bench` (worktree `../usb3_pipe_pr13`, stacked on `gen1x2-pipe-cd`/#208): PR 13 (2026-11-26), minimal
  Acorn Mini Gen 1x2 bench: `acorn.py --lanes 2 --role --no-x2 --lanes-core` (Device only), validated GTP defaults
  (post-cursor 6, TXDIFFCTRL 15, lpm-hold rxeq, 40ns idle spikes), SFP-1 IOs only with --lanes 2 (Gen 1x1 build
  unchanged), `add_usb3_lanes_link`, small `usb3_lanes.py` (status/prbs/retrain/x2-enable/watch), test_targets x2
  elaboration; fast suite 7 known. Upstream PR
  [enjoy-digital/usb3_pipe#209](https://github.com/enjoy-digital/usb3_pipe/pull/209) (opened by the user). Tang Gen 1x2
  bench: a later PR.
- `gw5-rx-stall-errors` (worktree `../usb3_pipe_pr14`, from upstream master 4550911, independent of the stack): PR 14
  (2026-11-26), GTR12 RX stalls (RX_VLD_OUT low 64+ rx cycles) counted as RX errors (`RXErrorMonitor` `extra`,
  `add_lfps(rx_errors_extra)`): Tang Warm Reset detection (t16v/t16w), test_lfps_reset test, transceivers chapter;
  fast suite 7 known, Tang target elaborates. Upstream PR
  [enjoy-digital/usb3_pipe#210](https://github.com/enjoy-digital/usb3_pipe/pull/210) (opened by the user). Not included: `decode_errors` (fork lanes RX
  re-init input, with the Tang Gen 1x2 bench PR). Tang Gen 1x2 bench PR next (GW5UPARArbiter,
  gw5_gtr12_share_quad, gw5_csr_merge_lanes, Tang --lanes 2), stacked on #209.
- `gen1x2-tang-bench` (worktree `../usb3_pipe_pr15`, stacked on `gen1x2-acorn-bench`/#209 with
  `gw5-rx-stall-errors`/#210 merged): PR 15 (2026-11-26), three commits: lanes RX errors re-init on
  `rx_decode_errors` + `rx_errors_hold` (registered monitor inputs); GW5 two lanes of a quad (`quad_owner`,
  `tx_clk`, `GW5UPARArbiter`, `gw5_gtr12_share_quad`, `gw5_usb3_csr_config_x2` merged lanes, Gen 1x1 Verilog
  names only); Tang `--lanes 2 --role --no-x2 --lanes-core` (USB3X2SoC split clocking, place option 3 for PRBS),
  `add_usb3_lanes_link` phy_cd, `PRBSLinkTester` cd, `USB3LanesDebug` pipe_cd (status only). Left out: CDR toggle,
  rx_valid_gate, RX gaps/invalid counters, clock meters, deskew trace, place-auto, PRBS resync/lane check, scripted
  host. Full suite 7 known. Upstream PR
  [enjoy-digital/usb3_pipe#211](https://github.com/enjoy-digital/usb3_pipe/pull/211) (opened by the user). Disk: delete worktree `build/` dirs after full suites (~11G each).
- 2026-12-04: #206-#211 merged by the maintainer, then upstream #212/#213 (RX 8b/10b checker block ROMs,
  `rx_rom_style="block"`), #214 (`sink_lc`: LGOOD/LCRD/LBAD Link Commands TX path with pipe_cd, Gen 1 only PHYs)
  and #215 (Gen 1x2 review fixes: lanes TS events also as levels with pipe_cd, `GW5_X2_ORED_QUAD_REGISTERS`,
  `ssp_lane_speed` default 10). Fork merge (9d2f748, 2026-12-05): `-s ours` + the diff fe5b059..upstream/master
  applied 3-way (the PR content came from the fork), #215 TS levels ported to the fork `add_lanes_ltssm_view`;
  then the PR tests/manual sections the fork lacked restored (test_descriptors, RXErrorMonitor extra test,
  test_prbs lanes_cd, 06 GTR12 two lanes, 03 lanes pipe_cd/RX re-init). Full suite 7 known. The fork still
  carries its own variants of merged code (USB3PHYX2Link `cd=` vs upstream `add_pipe_cd`, lanes pipe_cd path,
  manual text): see "Next" below. Fork `master` not updated (push to it needs the user's permission).
- Merged PR branches (#199-#211) deleted on the fork (2026-12-05, by the user: the session git/API proxies refuse
  deletions) and locally (worktrees pr3-pr15 removed). Superseded, never opened, still on the fork (the user may
  delete them): gen1x2-hw-fixes, gen1x2-warm-reset-u0, usb3-lanes-prbs-wrap (replaced by #216), fix/csr-snapshot-drp-addr
  (fixed upstream by #193). Kept: gen1x2-warm-reset (#216 open, worktree ../usb3_pipe_pr16).
- `dual-sfp2usbc-breakout`: `hardware/sfp2usbc/` dual SFP to USB-C breakout (KiCad 7, generated by
  Python scripts, DRC clean), kept separate from the gateware.

## Gen 1x2 Status

- Done in simulation (`sim.py --lanes 2`, `test/test_phy.py` `TestPHYX2`): Gen 1x2 to U0 with PRBS
  Link-Layer stand-ins, TX lanes lockstep (Logical Idle striped), single lane fallback (Gen 1x1 on
  Lane 0, `sink_x1`/`source_x1`), SuperSpeed partner fallback, lanes swap (Configuration Lane
  detection, `--lanes-crossed`), deskew on the first COM words after a gap, SuperSpeedPlus Link
  Layer/Device Core at Gen 1x2 (`USB3PHYX2Link`, `sim.py --lanes 2 --lanes-core`, `TestPHYX2Core`;
  `bench/acorn.py --lanes 2 --lanes-core`), Gen 1x1 fallback on the Configuration Lane; scripted USB
  host in gateware for the two boards Device Core test (`--role host --lanes-core`,
  `usb3_lanes.py script`).
- Hardware available (user): two Acorn Minis + CLE-215+ and two SFP DAC cables (no SFP2USB adapter,
  no breakout, no Gen 1x2 host yet): tests 1-10 of doc/gen1x2-hardware-validation.md.
- Hardware (2026-11-08, user's NUC with Vivado 2023.2 at ~/tools/Xilinx/Vivado/2023.2, boards on
  FTDI locations 1-3 = Host, 1-5 = Device): Gen 1x2 PHY validated (PRBS, lanes swap, fallback,
  unplug, 20/20 bitstream loads good after the Recovery on a lane realignment in U0); Device Core
  with the scripted host: 400/400 runs on 20 loads (2026-11-08 evening) after the fixes found on
  hardware: Hot Reset before each run, HotReset.Active exit after a Reset=0 TS2 burst, deskew single
  mismatch tolerated, U0 deskew lost Recovery after the Logical Idle gap, `LanesPacketAligner`
  positions pipelined (timing); then (2026-11-09) the Device out of Compliance (lanes swap in
  Compliance, Host port reset), the RX idle filter spikes rejection, one Host/one Device bitstream
  (runtime Gen 1x2 control, both scripts) and the GTP LPM adaptation held outside Polling.RxEQ
  (default with `--lanes 2`: the load to load receive quality changes): Gen 1x2 and Gen 1x1
  400/400 runs on 20 loads each:
  [results](doc/gen1x2-hardware-validation.md#results-two-boards-2026-11-08). Test ~20 loads per
  change (`bench/acorn_ftdi.py` load/server per board): a single good load proves nothing, and
  compare two builds of the same source before crediting a change (A/B in its own git worktree,
  check `build_info.json`/`csr.csv` of a kept bitstream: an earlier build may hold uncommitted code).
- Upstream discussion (2026-11-09): results summary (`GEN1X2_SUMMARY_DRAFT.md`) posted on
  [issue #140](https://github.com/enjoy-digital/usb3_pipe/issues/140#issuecomment-6747749373),
  with an SFP2USB test request for Florent. The Gen 1x2 PR, when agreed: a new branch from upstream
  master, a few topical commits (PHY lanes, LTSSM/Link, Device Core link, bench/tests, doc), without
  the fork only files (CLAUDE.md notes, GEN1X2_SUMMARY_DRAFT.md).
- Upstreaming split (2026-11-11, proposal): PR 1 general fixes (#190, merged); PR 2 (#192, merged) Gen 1x2 PHY replacing
  upstream's simulation-only lanes code (lanes.py, phy lanes datapath, core x2_lane, ltssm
  lanes_deskew_lost and x2 PM timers gated by lanes=2 rather than ssp: Gen 2x1 Verilog unchanged,
  prbs.py, USB3LanesDebug, TestPHYX2, manual PHY section; without the idle-recovery/rx-reinit debug
  controls); PR 3 Gen 1x2 Link interface (USB3PHYX1Link/X2Link, LanesTXPacker/LanesPacketAligner,
  enable_ssp lane_speed, ssp_lane_speed in USB3PHY_LINK_INTERFACE, TestPHYX2Core) after a real host
  result; PR 4 minimal Acorn bench (--lanes/--role/--no-x2/--lanes-core, usb3_lanes.py,
  acorn_ftdi.py). Kept in the fork: the scripted host (USB3HostScript/USB3HostPortReset),
  acorn_x2_loads.py, the dated validation doc (condensed into doc/notes for upstream), CLAUDE.md,
  GEN1X2_SUMMARY_DRAFT.md, the README Gen 1x2 column. Verilog check (upstream vs branch, Acorn/
  KC705/XCKU3P Gen 1): only inputs tied to 0; XCKU3P --gen2-capable: the PR 1 changes + x2 timers.
- Hardware session 2026-11-12 (user's NUC, run by the PC's Claude Code session, see Environment Notes):
  the Device Link Layer Recovery requests of the soak are PENDING_HP_TIMER (`pending_hp`) following
  the lanes events, not a Link Layer bug; the weak path is the SFP-1 transmitter channel of the Acorn
  Mini, on both boards (cables exchanged, crossed/straight); GTP TX post-cursor pre-emphasis 6 on both
  cages is now the `--lanes 2` default (`bench/acorn.py --tx-postcursor`, per cage possible: 6,10
  tried, not adopted): 400/400 on 20 loads crossed; the Host Lane 0 (fed by the Device SFP-1) still
  ~70-110k comma realignments per load (receive side open). Device Recovery cause counters 16-bit
  (8-bit saturated). The scripted host idle link initialization is on by default (the idle host did
  not acknowledge the Device: a Recovery every ~15us, reproduced with `sim.py --host-script N`,
  `TestPHYX2Core.test_core_x2_host_script_idle`). Timing: register stages on the scripted host paths
  (`5eefc1e`), `LanesPacketAligner` parser without the 8-step chain (t3 builds at `1192007`: aligner worst path
  +1.008/+0.959ns, 8-9 levels, was +0.307/+0.231ns, 12-13; sys WNS +0.602/+0.679ns, design WNS +0.315/+0.236ns
  in the GTP domains: PRBS checker reset/count, Device RX stride converter -> skip remover); t3 hardware
  run (2026-11-14, crossed, 20x20): 398/400 (both timeouts on one bad load, rx_errors_cycles ~10x the others),
  quieter than t2 (resets median 23.5 vs ~46, Host Lane 0 realign 23.7k vs 73k, Host Recoveries median 60
  vs 109.5), Device in-run Recovery requests unchanged (median 3.5, `pending_hp`). Cause found in
  simulation (2026-11-14): a SKP Symbol with an 8b/10b error is kept by the per lane SKP removal (lane one
  Symbol off, no COM in U0 to see it) until the Device PENDING_HP_TIMER (`sim.py --lane-skp-error`); fix:
  odd SKP run in U0 -> Recovery (`RXSKPParityCheck`, `skp_odd_u0`/`lane*_rx_skp_odd`, control bit 4,
  `TestPHYX2Core.test_core_x2_skp_error`); t4 hardware run (047511e, 20x20 crossed): 386/400 (load 1 stuck in
  a deskew_lost_u0 Recovery loop, loads 2-20 380/380), odd SKP runs in U0 rare (Device 0 on 19 loads) and the
  A/B shows no pending_hp change: not the pending_hp cause (check kept). Device Link trace (204 Recoveries):
  all scripted host reactions to the noisy loads' Recoveries, no Device fault: B = Device LMP missed by
  `link_init` (received before its OP_WAIT), C = no Host Advertisement on U0 re-entries out of the test runs
  (idle run left on a U0 exit, next idle init 10ms later: a Recovery every 12.18us); scripted host fixed
  (`OP_WAITHP` in `link_init`, idle run kept through Recoveries; `test_link_init_device_lmp_early`,
  `test_core_x2_host_script_idle_recovery`); t5 (99ba623, 20x20 crossed): 387/400, C confirmed (Device
  Recoveries before the runs max 16, idle 0), looping loads remain ~1 in 20 (t5 load 14: 12 link_init
  timeouts): the Host receives nothing usable after the U0 entry (Host lane 0 realign/deskew_lost), Device LMP
  never acknowledged. Host LiteScope (realign group) on a looping load: Host Lane 1 loses 2 COM Symbols
  (one 16-bit word) at the start of its last TS2 before the Logical Idle, the deskew tolerates the single
  end-of-burst mismatch, Lane 1 stays 2 Symbols off in U0 undetected (doc/gen1x2-hardware-validation.md
  "Looping loads"); open: Host RX vs Device TX. Reproduced (`sim.py --lane-slip 900648,1`); t6 fixes: partial
  COM word with the lanes deskewed -> deskew cleared (`com_slip`, control bit 5), COM at a lane head in U0 with
  the deskew lost -> Recovery, Gen 1x2 TX words dropped out of U0 (stale LCSTART before the Advertisement),
  RX words kept in HotReset.Exit/Polling.Idle from the partner's Logical Idle (`rx_keep`: lost Host
  Advertisement); realign group + words before the word aligner, rx_buferror. t6 (30aab10, 20x20 crossed):
  314/400, a storm on every load from the `com_slip` deskew clear (A/B com-recovery-disable: 20/20, 20
  resets); captures: the first 1-2 COM Symbols of a TS arrive as K28.4 (often both lanes, same Ordered
  Set), the word aligner moved to the first intact COM (= the t5 looping cause on the last TS2); Device
  TX lane words correct (COM errors after them: Device TX SerDes/channel/Host GTP, open). t7 fixes:
  `RXWordAligner` keeps the alignment on K28.4 before a COM run, `com_slip` only when the deskewed lanes
  disagree, sim SerDes model word aligner always enabled (as the hardware), `sim.py --lane-com-error`
  (`test_core_x2_lane_com_error`); t7 (ec85995, screen 1 load): 20/20 but 258 resets (stopped before the
  20x20), A/B com-recovery-disable 29 resets; Host com_slip 343000 with it disabled = the TSEQ words (1 COM)
  on a stale deskew; corrupted COMs mostly not decoder invalid (likely disparity: a bit error on the first COM
  after the TS body, can also decode as a valid data Symbol). t8 fixes: `RXWordAligner` keeps the alignment
  on any 2+ COM run ending where a 4 COM run on the current alignment ends (any corruption; single COM runs
  as before), com_slip/rx_com_partial only on words starting with 2-3 COMs, `--lane-com-error ...,data`
  (`test_core_x2_lane_com_error_data`); t8 (2601dc1, 20x20 crossed): 397/400, no looping load (3 single-run
  failures ending U0/U0), com_slip median 1/22.5, A/B neutral; still noisier than t4/t5 on ~half the loads
  (resets median 61 vs 27, Host Recoveries 157.5 vs 60, Device in-run pending_hp median 8, max 156), those
  loads with high rx_realign/errcyc. t5 vs t8 A/B (20 rounds alternating, fizzy-flurry NUC session): A 399/400,
  B 400/400, no difference (resets median 23/24.5, p 0.65; pending_hp 1.5/3, p 0.47; clean loads 11/10 of 20):
  the noise baseline is load variance (Host Lane 0 receive, Device SFP-1 TX), not the changes since t5.
  Per lane RX error type counters added (`lane*_rx_decode_errors`, `rx_disparity_errors`, `rx_com_decode_errors`,
  `rx_com_disparity_errors`: errors on the Symbol before a COM; `RXErrorTypesCount`); t9 (473b81f, 20x20): 360/400
  (2 loads stuck in Polling.LFPS, 18 loads 360/360), counters unusable (RX domain reset with the transceiver RX:
  wrapped readings), 60s idle U0: 0 errors (errors only around resets/training/Recovery), Host Lane 0 RX WNS
  +0.095ns; fixed: reset-less RX Gray counters accumulated in sys, counted only in symbol states with RX not
  idle; t10 (2ec7f82, 20x20): 394/400, Host Lane 0 RX WNS back to +0.456ns, counters hold through resets/retrains;
  decode errors = training/Recovery activity (rho 0.92 with Host Recoveries), disparity errors = line quality
  (~80/Host lane clean vs 860-1280 noisy); COM-preceding errors 0.009%, disparity > decode on the Host; Device RX
  Lane 1 the worst receiver (46% of errors, most disparity), then Host RX Lane 0 (22%); t10 noisier than t9 but
  a 10-round t9/t10 A/B: no difference (bench drift). TX post-cursor now a runtime register per SerDes on the
  Acorn Gen 1x2 builds (`lane{n}_tx_postcursor`, `usb3_lanes.py tx-postcursor --value A[,B]`, reset = --tx-postcursor)
  for the pre-emphasis sweep; t11 (a1a1784, 10 loads x 14 settings, paired): no value beats 6 (p >= 0.08), the load
  explains the variance (p 1e-9..1e-20), the setting none; a load's noise is fixed at configuration (survives
  retrains, RX resets, pre-emphasis). Device t11 design WNS +0.079ns (sys reset fan-out to the error counters
  accumulators). Runtime transceivers re-initialization added (`xcvr_reinit`: both GTP channels + the shared Quad
  PLL, `usb3_lanes.py xcvr-reinit`, `sim.py --lanes-reinit`, `test_core_x2_lanes_reinit`); t12 (93ea941, 20 loads
  x 14 rounds): 2800/2800 runs, the re-init re-draws the noise (load share of the variance 0.95 with retrains vs
  ~0 with re-inits; 29/100 class changes, both ways): drawn at the transceivers start-up, not the configuration;
  the Device RX SerDes 1 errors follow the Host SerDes 0 TX start-up. Host t12 design WNS +0.066ns. Transceivers
  status/DRP readouts and `acorn_x2_loads.py --reinit-until-clean` added; t13 (35be39a, Host WNS +0.149ns, Device
  +0.135ns): two noise levels (worst lane disparity/reset <= 11.9 or >= 33.9), no status bit/counter/DRP 0x000-0x0ff
  value separates them; a draw sets the rate of noise episodes (no settling time); until-clean (20+20 loads, 800/800
  runs): reset-noisy loads 1/20 vs 7/20 (p 0.044), disparity/Host Recoveries/pending_hp unchanged: a screen, not a
  fix. Lanes noise monitor added (`LanesNoiseMonitor` in USB3LanesDebug: per 1s window lane disparity errors/
  Recovery entries, re-init after 2 noisy windows, holdoff 2, budget 8, not in U3, disabled at reset; `usb3_lanes.py
  monitor`, `acorn_x2_loads.py --monitor/--monitor-ab`; `TestLanesNoiseMonitor`); t14 (fc9cc51, Host WNS +0.214ns, Device +0.081ns): errors of a run burst within
  ~0.5s (2s windows needed), idle U0 silent; A/B 30 loads: noisy bursts 0.35 vs 0.64 per load (p 0.008), last 10
  bursts 0.21 vs 0.61, no failed run from re-inits; only Host re-inits help (Host-only 43/200 vs Device-only 99/200
  noisy bursts, p 6.5e-9): reset values now 2s/disparity 200/30 Recoveries, use `--monitor host`. Disparity per
  training criterion added (`ratio` CSR: worst lane errors > N x (Recovery + Hot Reset entries), min trainings,
  disabled at reset; `--disparity-per-training`, `--monitor-per-training`): t15 (calibration at two run densities +
  Host-only A/B): t15 (b61d37c): ratio traffic independent with Hot Resets
  counted, Host noisy 2.2 vs clean 0.8 per training (coarse), Device 8.1 vs 1.1; Host ratio blind to the Device RX
  noise; quiet bench, A/B 37 vs 38/300 noisy bursts (no effect measurable). Mixed pair next (t16, user offer: one Acorn replaced by a Tang Mega 138K Pro Dock):
  Acorn Host SFP-0 <-> Tang Device (Gen 1x1, `sipeed_tang_mega_138k_pro.py --with-rx-errors`:
  `USB3RXErrorTypesDebug`), Acorn Host re-inits x Tang reloads: blocked (2026-11-15), the user's dock MS5351 refclks unprogrammed (set,
  not saved), then the Tang GTR12 TX fabric clock at 32.0MHz instead of 125MHz with the `.csr` config read back
  intact (`--with-clk-meters`); upstream master the same (t16c), `--device C` the same (t16d): the Gowin IDE
  (V1.9.12.02 SP2) or the dock; Sipeed's 1.25G CPLL demo nominal, Sipeed's 10.3125G QPLL demo also slow (~40-55MHz
  for 128.9MHz, t16g): the QPLL path on this dock/silicon/IDE, not our `.csr`. t16h: CPLL/QPLL0 5G tasks
  from `csr_task_gen` do not lock, the TX fabric clock stays ~32MHz whatever the PLL/reference (RX follows the reference). Likely cause (litex_wr_nic bench, PR #109):
  the debugger `pll` command programs MS5351 PLL A but MS0 (SerDes reference) is sourced from the unprogrammed PLL B:
  program PLL B (`tang_ms5351.py --restore --pll B`) and retry t16. t16i confirmed (PLL A = PLL B, not
  saved): Tang TX/RX 125.0MHz, Acorn Host Gen 1x1 <-> Tang U0, 20/20 runs; a Recovery burst after the script (open). 2026-11-15
  (user: continue towards Gen 1x2 Host/Device validation with Acorn/Tang combinations, no SFP2USB): `bench/acorn.py
  --sfp 1` (Gen 1x1 cage; --lanes 2: Lane 0 on SFP-1), Tang `--lanes 2 [--role host] [--no-x2] [--lanes-core]`
  (both Q1 lanes in one GTR12 instance, `GW5UPARArbiter`, `gw5_gtr12_share_quad`, sys on the Lane 0 TX clock at
  125MHz, `usb3_5g_x2.toml`; its `.csr` to generate on the NUC). Wiring: acorn1 (1-3) SFP-0 <-> Tang SFP0, acorn1
  SFP-1 <-> acorn2 (1-5) SFP-1 (Gen 1x2 Acorn/Tang needs acorn SFP-1 <-> Tang SFP1). NUC session for this bench:
  reactive-turtle. Results: t16j (Gen 1x1 Acorn Host <-> Tang Device, 426/500):
  the noise follows the Acorn re-inits in both directions, not the Tang loads; t16k Acorn <-> Acorn over SFP-1
  200/200; t16l/t16m Tang Host <-> Acorn Device Gen 1x1 20/20..100/100; TS2 checker now needs 2 identical TS2s
  for the config and 8 identical for a detection (spec, kept; the Loopback seen was a state table misdecode:
  Tang Gen 1x1 has no U1/U2 states); Gen 1x2 Acorn <-> Tang (t16m B): U0 at Gen 1x2, Tang TX clean (0 errors at
  the Acorn), Tang RX lanes data corrupt after decode: the Tang --lanes 2 builds reach only 72-80MHz for the
  125MHz sys (LTSSM state -> next state the worst PHY path, t16n); the Tang Gen 1x2 RX
  corruption was `LaneDeskew` pairing the lanes a TS Ordered Set apart when Lane 1 aligns late (t16o, fixed: FIFO
  overflow while armed/aligned clears and flushes). Tang Gen 1x2 PRBS builds now split (USB3PHY lanes=2 pipe_cd:
  lanes logic/PRBS at 125MHz on the Lane 0 TX clock, LTSSM/SoC at 62.5MHz; `sim.py --lanes 2 --dev-pipe-cd`,
  `test_phy_x2_dev_pipe_cd*`); `--lanes-core` builds still single 125MHz domain. Lane 1 CDR re-acquisition on RX
  resets (`GW5CDRToggle`, t16r). t16s (387554e): split builds sys met, lanes clock 99.9MHz/125 (PRBS checker compare, deskew); CDR toggle harmful
  (9/9 no U0, now `--cdr-toggle`, off); without it Gen 1x2 Acorn <-> Tang U0 11/11, Tang -> Acorn clean 10/11, Acorn ->
  Tang 3/11 (deskew mis-pairing without overflow; clean runs 610MB/s 0 errors); two lanes Tang build blind to the
  Warm Reset. Fixes: reset-less `RXErrorMonitor` (lanes RX re-inits cleared it), deskew `error_symbol` (decode
  error words break the gap/disarm). t16t (ed8749f): the reset-less monitor broke the Acorn training (RX errors re-init loop, reverted:
  `rx_errors_hold` during the re-init instead), Tang Warm Reset still missed, lanes clock 95.4MHz. t16u (66dce0f): Acorn fixed, the Tang loops (deskew disarm on
  K28.4 first COMs, fixed 45d16b3: gap only), Warm Reset 0/8 also with re-init off (sim detects it: GTR12 side,
  `warm` LiteScope group), lanes clock 108.6MHz. t16v (65e470a): Tang Warm Reset miss = lane 1 `rx_errors` 0 during the
  LFPS (fix: `rx_stall`, RX_VLD_OUT low 64 cycles = errors), the no-disarm deskew mis-paired on a one lane K28.4
  first marker (fix: K28.4+COM words are markers), 66dce0f Acorn + new Tang 4/10 U0 all clean. t16w (f95b23c): Tang Warm Reset detected 6/6
  (RX_VLD_OUT low during the LFPS confirmed), 66dce0f Acorn + f95b23c Tang Gen 1x2 PRBS 10/10 clean, the f95b23c
  Acorn 0/10 (needs the disarm: restored for non-marker error words). t16x-t16z (6e30bcc..1dbb0ef): the Gen 1x2
  result is set by the Acorn load (transceivers start-up draw, ~15% good; t16v/t16w verdicts confounded with it): bad
  loads fail both ways at x2 only (Tang CDRs unlocked, Acorn decode errors), Gen 1x1 fine; good loads 0 PRBS errors at
  610MB/s; an Acorn transceivers re-init + retrain recovers 3/4 bad loads (Acorn post-cursor, Tang re-init: no). Fix:
  Host training watchdog (`LanesTrainingWatchdog`, 2s training without U0 -> xcvr re-init). Tang lanes clock 108.7MHz
  at 1dbb0ef, more stages in f9cdafa. t17/t18: watchdog 7/20 loads, no runtime action recovers a bad load (0/90). t19: cause = Acorn TX swing: TXDIFFCTRL 15 trains every bad load (17/17, 12: 0/22), DRP identical good/bad; fix `--tx-diffctrl` default 15 (`--lanes 2`). t20 (0766db0): 30/30 Acorn loads good at x2, Tang lanes clock 125.35MHz (met), Warm Reset x2 15/15, Gen 1x1 2/2; open: Tang -> Acorn PRBS checker garbage in U0 7/47 (descrambler out of step): PRBS checker lost -> directed Recovery (`rx_resyncs`). t21 (partial, NUC offline in the A/B): 55/55 clean, Tang lanes clock placement dependent (default 113MHz, `--place-option 1` 125.1MHz). t21b: resync off 16/100 garbage, on 0/100 (kept); Tang checker stuck without start markers 9 cases (fix: no start marker in a window = lost); Tang `--place-option 3` default for --lanes 2 PRBS (126.1MHz); litex_mcp works read-only on the Acorn SoC, LiteX Gowin timing parser misses `project.tr.html` (upstream). t22 (d512796): resync on both: 0/110 garbage/stuck, 20/20 Acorn loads clean, Tang p3 met (125.2MHz); open: Tang RX lane word misalignment ~5% of trainings with resync off (markers rarely whole, deskew aligned). t23: Tang lanes counters opt-in (`--with-lanes-counters`, 125.49MHz with registered inputs); resync off 14/110 bad, no lanes counter moves (no COM in U0): markers not whole, lanes paired a lane word apart? PRBS lane check added (`rx_half_markers`, `rx_lane1_late/early`). t24: Tang Host <-> Acorn Device Gen 1x2 10/10 loads, 0 errors, Warm Reset 15/15, Gen 1x1 2/2; Acorn resyncs /10 with db8a95e; watchdog skips Polling.LFPS (partner reloading). t25: the Tang bad trainings = Lane 1 paired one TS Ordered Set early (lane check), hidden by the tolerated end of stream mismatch: fix `LaneDeskew` marker vs plain data word clears the pairing. t26: deskew fix confirmed (Tang resync off 0/110 bad), Tang Host/Device builds met at p3 (the --with-lanes-counters diagnosis builds miss by <=0.18ns), no Acorn regression (A/B). LiteX Gowin parser patch validated on hardware builds (doc/notes/litex-gowin-tr-html.patch, for the user to submit upstream). t27: final PRBS regression 20/20 loads, 0 errors (Tang p3 missed on that build, p2 met: check placement per build). Device Core on the Tang split design (USB3PHYX2Link cd, 297761a): t28-t30 timing (aligner redesign, registered paths); t31 (a842823): Tang Device Core met (p4 125.04MHz), Acorn scripted host <-> Tang Device Core Gen 1x2 97/100 runs on 10 loads, Gen 1x1 20/20, PRBS regression clean; the 3 errors at `bulk_in_0` first DPP data word: error word CSRs + `script` LiteScope group added (t32). t32: the errors are Tang TX scramblers reset in U0 (both lanes: tx_ready/idle_handshake resynchronized separately to the lanes clock, a one cycle gap at the U0 entry; also the old Tang -> Acorn PRBS "descrambler out of step"): resynchronized together (`add_lanes_levels_stable`, all the LTSSM outputs as one group); t33: Tang -> Acorn PRBS garbage gone (0/120 resync off), Tang Device Core timing missed (group compare, now registered), some slower Warm Reset returns (not reproduced in the t34 A/B); t34: Device Core best p2 -0.33ns; t35 (p2, gate waived): Gen 1x2 Device Core 300/300 runs (incl. 20s in U0), Gen 1x1 20/20, 0 errors: fix confirmed; t36 (9371917): 170/170 runs but placement worse (best 101MHz), some loads with many host Hot Resets (open); t37: worst path com_slip -> deskew clear (registered); **t38 (c260fd2): Tang Device Core met (p2 r1 125.09MHz), Gen 1x2 110/110, Gen 1x1 10/10, 0 errors, no Hot Reset bursts**; **t39 soak: 530/530 runs, 0 errors (Gen 1x2 400/400 on 20 loads, Gen 1x1 80/80, 60s U0 50/50)**; t40 (U0 exit triggers, 63847af): the loops (6/20 loads) are started by the Tang `lanes_deskew_lost` right after `HotReset.Exit -> U0` (Acorn follows on ts1, scripted host restarts the run with a Hot Reset), end only on a retrain; Gen 1x1 Tang Link `pending_hp`/`lcrd` Recoveries ~1000-1750 per run (open); t41 (530ced3): 395/400 (Tang stuck in Polling.Idle after noisy retrains), loop loads = noisy loads, `deskew_loss` CSR read 0 (status driven by its fields: fixed); t42 (3f453ee): 400/400, a loop = one Tang deskew clear in U0 (lane realign or com_slip) then the Tang deskew never re-acquired until a retrain (not reproduced in sim); t43 (`deskew_seen`): in a loop Tang lane 1 stays 1-2 Symbols off (partial COM words), TS first COMs as K28.4 keep the shifted alignment (RXWordAligner shortened-run rule): fixed (output K28.4/COM pattern moves the alignment back); t44 (8ef1a79): no Tang build met (worst path the new aligner features, p3 r1 107.5MHz), long loops on loads 1/3/4 with the missed build: aligner output word registered before the features; **t45 (06f2d8f, Tang p2 r1 met): Gen 1x2 400/400, loop loads 2/20 (t43 13/20), median resets 20 (floor), 2 long loops left (Tang errors both lanes, armed never aligned, not only the lane 1 shift: open)**, Gen 1x1 40/40, PRBS clean. t46 (eef441f, trailing error word before a marker word no longer disarms): no change (3/20, 2 long loops); t47: the `deskew` LiteScope group missed the Tang timing by 3-5ns (not run); t48 (`--with-deskew-trace`, LanesDeskewTrace block RAM events recorder): in a loop the search re-arms on the Logical Idle gap, then isolated K28.4 error words ~50 words before each TS burst disarm it before the markers (no gap again): fixed, up to 3 isolated error words after a reached gap tolerated (`max_isolated`); **t49 (5f11aa8, Tang p2 r1 met): Gen 1x2 400/400, 0 errors, no loop (0/20 loads > 100 resets, median 20, 0 runs > 100ms)**, Gen 1x1 40/40 (one 7.34s x2-disable return, open), PRBS clean. Open: the pairing loss mid TS burst (7/400 runs, now 1-5 Hot Resets). Gen 1x1 Tang Link Recovery storm reproduced in sim (`--dev-pipe-cd --dev-x2-disable --host-script`): Host Advertisement dropped by the Gen 1x1 path before the Device U0 entry (no `rx_keep` on `source_x1`): fixed; t50: the storm confirmed on hardware as the Tang Device's own Link Layer Recoveries (Gen 1x1 4926-38921 per load, `pending_hp` with ~1 `lcrd` per reset, 0 at Gen 1x2), but the 32b2eae Tang Device build missed timing (109.6MHz: the idle compare/`rx_pass_x1` gate), registered; Tang scripted Host role builds miss by 3-4ns (single 125MHz domain: needs the split clocking); **t51 (c2dadeb, Tang p2 r1 met 125.01MHz): storm fixed, A/B 4+4 loads at Gen 1x1: A 13482-44807 Tang Recoveries per load, B 40 (the floor), 0 Link causes, x2-disable return 0.67s (the 7.34s case was the storm); Gen 1x2 40/40, 20 resets per load**. Tang scripted Host split as the Device role (`sim.py --host-pipe-cd`, Gen 1x1 TX packets buffer 512 for the script words one per entry; `test_core_x2_host_pipe_cd*`); t52: Tang Host lanes clock 120.9MHz best (p3 r1, -0.27ns, was 81-89MHz), sys met; **t52b: Tang Host <-> Acorn Device Core 420/420, 0 errors** (lean Tang Host builds without deskew trace/clk meters met: p3 r1 125.58MHz, p3 r0 125.08MHz; Gen 1x2 300/300 on 15 loads, Gen 1x1 80/80, gate-waived build 140/140; noise follows the Acorn load; Tang Host deskew losses = the mid TS burst pairing loss, re-paired, Acorn `pending_hp` 1-2 per loss): all four pairings validated.
  t53 (dumps analysis): the mid TS burst losses are the Tang Lane 1 late, a whole TS head word missed; t54 (A/B
  `--rx-valid-gate`, 400/400 runs): each loss follows a ~200 rx cycle GTR12 Lane 1 RX_VLD_OUT gap (rx_invalid 0 in all
  361 loss-free runs), the gate only changes the symptom (plain -> overflow loss): kept off; gap placement CSRs added
  (`usb3_gtr12_lane{n}_rx_gaps`/`rx_gap_time`/`rx_gap_len`, t55).
  t55: 200/200; the Lane 1 gap at received pattern changes (Recovery.Active entry, TS1 -> TS2); most gap windows = a
  Tang retrain after a 2ms Recovery.Idle (lane descrambler out of step, partner TS1 ignored): fix Gen 1x2 new TS1 in
  Recovery.Idle -> Recovery.Active (`--lane-slip` several slips, `test_core_x2_lane_slip_recovery_idle`); t56: 400/400,
  the new transition seen once on hardware (back in 12us, no retrain), retrains A 4 / B 0 (p 0.17, B loads all quiet),
  B build -0.13ns (no placement met): kept.
  t57: Lane 1 gaps vs the quad RX clock root (the x2 `.csr` = lane 0/1 configurations merged, 0x908870
  `q1.preload_fpcs_clock_root` ORed to lane 1's 0x10000, the TOML intends LN0; per lane settings identical): A/B
  0x10000 vs 0x0, 100/100 each, Lane 1 gaps unchanged (median 1387/1379 per training, p 1.0): not the cause, kept.
  The Host Advertisement lost when the Host enters U0 ~24 cycles before the Device after a Hot Reset
  (`--lane-skp-error 303000,d2h,0`) is fixed by `rx_keep` (30aab10, `test_core_x2_skp_error_d2h` passes, checked
  2026-11-26).
  Results table: doc/gen1x2-hardware-validation.md (rows after "Upstream merge").
  t58 (2026-12-05, sent to NUC session `ohault-nuc7i7dnhe-sequential-turing`, two Acorn Minis cabled STRAIGHT
  SFP-0<->SFP-0/SFP-1<->SFP-1): first hardware check of upstream master 29877a2 Gen 1x2 (PRBS, 20 loads Host first
  then Device, retrains, x2-disable/enable, Device loaded first, 120s idle + 60s PRBS soak) with the fork 08b3e59 as
  the reference (10 loads); report ~/usb3_pipe/build/hw_runs/upstream_x2/t58/report_t58.md on the NUC.
  t58 results: all builds met (A host/device +0.259/+0.258ns, B +0.240/+0.183ns); A 20/20 loads U0 x2, 0 PRBS
  errors, 604 MB/s (B 10/10, 597 MB/s), Device lane_swap 0 (straight cables), 120s idle U0 stable; Host retrains
  25/25; x2-disable 5/5 Gen 1x1 clean 303 MB/s, but **x2-enable 0/5**: the Host Warm Reset LFPS is not detected by
  the Device in U0 at Gen 1x1 (lfps_reset 0, lfps_wakeup_u3 one per Warm Reset, ~1.9M short bursts), no other U0
  exit with the PRBS stand-ins (link_activity 1, no deskew trigger at x1); the fork B misses it too, hidden by its
  PRBS resync (directed Recovery). Device loaded first: no Compliance (Polling.LFPS/ExitToRxDetect loop with the
  Host PHY held in reset), trains when the Host comes. Upstream `usb3_lanes.py prbs` wrapped at 60s (fix branch
  `usb3-lanes-prbs-wrap`, worktree ../usb3_pipe_pr16, 643ecaa, for the user to open). FTDI: Host now 1-2, Device 1-5.
  t59 (sent): fork B bitstreams, PRBS resync off, Warm Reset at Gen 1x1 in U0 with the Device lanes RX errors re-init
  on vs off (`rx-reinit-disable`): H1 re-init in U0 resets the GTP RX/RXErrorMonitor (gap restarts tResetDelay), H2 the
  40ns RX idle spike rejection splits the LFPS.
  t59 results: H1 confirmed 3/3 loads: re-init ON, Device stuck U0 x1 (lane 0 re-initialized ~1200/s, lfps_reset 0;
  lane 1 idle never); OFF, Warm Reset detected, both back to U0 x2 in ~0.7s. H2 (burst splitting) present in both
  arms, not deciding. After each GTP RX reset the lane decodes no errors for several hundred us: rx_errors_hold
  cannot cover it. Fix: lanes RX errors re-init not in U0 (training states only), branch `gen1x2-hw-fixes`
  (worktree ../usb3_pipe_pr16, 5152ff3 on 643ecaa prbs wrap fix, from upstream 29877a2): TestPHYX2 sims pass, for
  the user to open after t60. Fork: same change to apply after t60. t60 (sent): C = gen1x2-hw-fixes builds, 10 loads
  + x2-disable/x2-enable on each, retrains, 120s PRBS readout, Device loaded alone.
  t60 results (C, U0 excluded): builds +0.245/+0.241ns; 10/10 loads U0 x2 0 errors 606 MB/s; x2-enable 10/10 (Device
  lfps_reset 1, re-init 0/0, back to x2 in 0.67-2.45s: the Host's Polling.LFPS cycles); retrains 15/15; prbs 120s
  610 MB/s (wrap handled); Device alone: no Compliance (Polling.LFPS loop). But without the re-init in U0 the fork
  `test_core_x2_lanes_reinit` (forced transceiver re-init in U0) recovered ~1ms later (timeout) instead of at once:
  final fix = re-init in U0 once per U0 entry. Upstream sim model never drove `rx_decode_errors` (since #211: the lanes
  re-init dead in upstream sims), fixed with `--rx-reset-quiet`/`--host-warm-reset` and
  `test_phy_x2_x1_warm_reset_u0` (reproduces the t58 failure: sim timeout with 29877a2, passes with the fix). Branch
  `gen1x2-warm-reset-u0` (worktree ../usb3_pipe_pr16, b91cd53 = prbs wrap 49f97d1 + Device-alone doc 86d494a + fix;
  supersedes `gen1x2-hw-fixes`/`usb3-lanes-prbs-wrap`, not to be opened): 26 X2 sims pass. Fork: same once-per-U0
  change. t61 (D = b91cd53, once per U0 entry): Warm Reset fixed (10/10, re-init 1/0) but **D Device Recovery loops**
  (deskew lost ~2ms after U0, eSS.Inactive, retrain) at loads/x2-enable/retrains, pinned to the D Device by crossed
  bitstreams (C Host+D Device 2/2 loops, D Host+C Device 0/2; D 6/7 loads vs C/A 0/7), x2-disable slow/failed 4/7;
  likely the single U0 RX reset ending bad (not retried). Final = C logic (U0 excluded, t60 validated): upstream
  branch **`gen1x2-warm-reset`** (worktree ../usb3_pipe_pr16, 8458c2a = prbs wrap + x2-change skip 76d99ba,
  Device-alone doc 0bf797b, fix + sim model rx_decode_errors/--rx-reset-quiet/--host-warm-reset +
  test_phy_x2_x1_warm_reset_u0), Acorn Verilog identical to C (5152ff3), 26 X2 sims pass: upstream PR
  [enjoy-digital/usb3_pipe#216](https://github.com/enjoy-digital/usb3_pipe/pull/216) (opened by the user)
  (supersedes gen1x2-hw-fixes, usb3-lanes-prbs-wrap, gen1x2-warm-reset-u0: not to be opened). Fork back to the C
  logic (test_core_x2_lanes_reinit without the immediate re-deskew check), 38 X2 sims pass.
  Fork convergence (2026-12-05): `phy.py` rebuilt from #216's (upstream + Warm Reset fix) with the fork extras
  (rx_keep, COM-at-head Recovery, debug enables/outputs, lanes activity register; X2Link `cd=` alias, aligner kept
  while rx_keep), fork add_levels_stable/lanes view/X2Link cd variants dropped (ebd08e6: 143 changed lines vs
  upstream, was 560); `lanes.py` = upstream + LaneDeskew debug outputs (0c62cf2: +27 lines, was 174). Full suite 7
  known, 38 X2 sims. Remaining variants: sim.py (116 upstream lines replaced), debug.py, serdes.py, host_model.py,
  prbs.py. t62 (fork A 08b3e59 vs B 0c62cf2, scripted host + Device Core, 10+10 loads x 20 runs): builds met; A
  164/200 (2 bad loads: 4/20, 0/20), B 200/200, 0 errors both; Gen 1x1 20/20 good loads, x2-enable 5/5 (0.1-0.15s,
  via TS1/Link Layer, not Warm Reset); but **B Device pending_hp Recovery storms** (Device Link Layer Recovery
  requests up to 65535 saturated, Device Recoveries 34k-102k, Host Recoveries at floor) on 3/13 loads with a B Device
  vs 0/13 during runs with an A Device (crossed: A Host + B Device 1/3), runs still pass; B loads noisier
  (deskew_lost_u0/realign_u0) but B Host + A Device as noisy. t63 (sent): Device C2 = 734033e (re-init not in U0,
  WITHOUT the refactor) vs B, Host A, 12+12 loads, storm start timing + LTSSM history.
  t63 results: storms C2 0/12 vs B 3/12 (31917/31813/796 pending_hp): the REFACTOR, not the re-init change (#216
  cleared); dead loads (no U0, Host port-reset loop) C2 2/12 vs B 0/12 (t62: A 2/10, B 0/13): the refactor fixes
  them; runs C2 200/240, B 239/240. Storms start in the first 0.3-0.8s of the runs around a scripted Hot Reset (0 in
  idle U0), the big ones last until a Host port reset (~32k total); Device-only fast loops (Recovery 1-2 ticks, Hot
  Reset 2-3 ticks, Host stays U0/Recovery.Idle), Device lane 1 realign 138k-235k (non-storm 0-80), com_slip 800-3400.
  On the Acorn path the only functional refactor change is the USB3PHYX2Link RX aligner reset (~rx_ready & ~rx_keep;
  A/C2 never reset it). t64 (sent): B0 = B without the aligner reset (local patch) vs B, 12+12 loads, frozen storm /
  dead load LTSSM histories.
  t64 results: B0 0/12 storms, 240/240 runs, 0/12 dead; B 2/12 storms, 2/12 dead, 199/240 (B storms t62-t64: 7/37
  loads): the X2Link aligner reset is the storm lever; fork drops it (both paths, 9d7082f). Frozen storm:
  Device U0 12-13us -> Recovery (1-2us) -> U0 cycles, U0 exit `directed` (pending_hp) saturated + deskew_lost 22k,
  lane 1 realign 184k; the Host DOES loop too (Recovery.Active/Configuration/Idle, 1.1M history transitions; its
  Recovery-entry counter barely moves: earlier "Host doesn't follow" was a misreading); ends on a 12ms Recovery
  timeout -> eSS.Inactive -> Host port reset. Dead loads (A/C2/B ~2/12, independent of the aligner): Host loops
  Polling.LFPS->RxEQ->Active (12ms timeout, no TS1, RX idle both lanes), port reset every ~600ms; Device Polling.LFPS
  -> 360ms timeout -> Compliance -> Warm Reset -> Polling.LFPS, it receives the Host TS1s but counts ~5M short
  "polling" bursts (the Host LFPS chopped at the Device RX: Polling LFPS handshake never done): open (Device RX idle
  detection on noisy loads; candidates: 40ns spike rejection, GTP OOB). qpll_refclk_lost reads 1 on every load (not a
  marker).
  t65 (upstream Device Core, Host fork A, 12+12 loads x 20 runs): U = upstream 8458c2a (#216, X2Link aligner reset on
  ~rx_ready, no rx_keep) **240/240, 0 errors, 0 storms, 0 dead loads** (Device WNS +0.205ns): the upstream Gen 1x2
  Device Core validated on hardware; U0r (U without the reset, local edit) 220/240 (1 dead load), 0 storms; Gen 1x1
  3/3 loads 20/20 each, x2-enable 6/6 (0.095-0.156s). Noisy U loads (Device lane 1 realign up to 42k) did not storm:
  upstream's reset does not storm, the fork storms come from the reset combined with the rx_keep exception
  (hypothesis, 12 clean loads at B's ~19% rate: p ~0.08): no upstream change needed. Dead loads (Device Polling.LFPS
  chopped LFPS, ~5-15% of loads with most Device variants) stay open, independent of the aligner.
  t66 (fork 5318d4f, Host H + Device DL `lfps`/DW `warm` LiteScope groups, met): **0 dead loads in 80** (p ~0.017 at
  5%; B0 gateware Device now 0/92 with Host A or H vs A/C2/B/U0r Devices 7/46): no dead capture. Good-load reference:
  Host Polling LFPS at the Device lane 0 clean (one ~1.0us raw run per burst, period ~7.5us, no gap > 80ns; lane 1
  idle by design; no rx_reset in Polling.LFPS; raw idle chopped only after the RxEQ entry, also on good loads;
  lfps_rx_polling on 2/8 bursts). New: Device start-up U0<->Recovery 12us cycling on ~3/4 loads (median 503/686 U0
  entries in 5s, max 7262) until the scripted host's first Hot Reset (~3s), all loads in U0 at 5s; t64/t65 used Host
  A (08b3e59). Fork head sims `host_script_idle*` pass. t67 (sent): Host A vs H alternating, Device DL, counters at
  1/3/5s before any script, histories of the cycle, dead-load captures.
  t67 results (40 loads, Device DL): cycling follows the Host build: Host's own >100 U0 entries at 5s A 3/20 vs H
  16/20 (p 8.8e-5; the Device counts are confounded by the load order: Device trains first against the previous Host);
  both boards leave U0 together every 12-13us (Device `directed`/`pending_hp`, Host on ts1) until the scripted host's
  idle-init Hot Reset at 10.002/20.008ms (idle_delay, longer on 6 H loads: 73-104ms); H reaches U0 in 3-6ms and
  completes its Recoveries, A late (35-126ms); cycling also between runs on 9/20 H loads (test run done left on a
  Recovery); runs 100/100 both; dead loads 0/40 (B0 gateware Device 0/132). Fix f0da663 (scripted host only): idle
  run at the first U0 entry after a Polling.Idle (no Hot Reset/idle_delay), test run done kept through Recoveries;
  `test_idle_init_after_training`, `test_core_x2_host_script_idle*` (run Hot Reset only), 38 X2 sims, fast suite 7
  known. t68 (H2 = f0da663 vs H, 20+20 loads, Device DL, H2 WNS +0.277ns): **fix confirmed**: Host >100 U0 entries at
  5s 8/20 vs 0/20 (p 0.0033), no Hot Reset before the first run on H2 (U0 at 4.7ms then quiet), cycling during runs
  3/20 vs 0/20 (pooled with t67 12/40 vs 0/20, p 0.005); runs 100/100 vs 159/160 (one H2 `link_init` timeout at step
  24, last words 00b400b4/fefefef7, p ~0.35: watch, capture with the `script` group if it recurs); 3 H2 loads 60/60
  more runs, x2-disable/enable 0.10-0.17s; dead loads 0/40 (DL Device 0/160 over t66-t68).
  t69 (Host H2, Device C2L 734033e + lfps analyzer met +0.334ns, then the t63 C2 bitstream): **dead loads 0/40 + 0/20**
  (t63 C2 bitstream had 2/12: ~3% chance): 0 dead in 300+ loads over t66-t69, hunt closed on this bench; good-load
  Polling LFPS as t66. H2 soak 1198/1200; the 2 failures + t68's one = `link_init` step 24 (`OP_WAITHP 1`, Device
  Port Capability LMP) timeouts in U0 x2 (Link Commands only received, 0 with A/H in 400 runs, p 1.0); C2 load 47
  pending_hp +718 around/after its runs (12us cycle ended by a Recovery timeout + retrain). Fix c549859: a disabled
  done test run kept as the idle run (`test_done_run_kept_after_disable`), `error_step.u0_entries` (U0 re-entries
  in a failed run: hypothesis = a Recovery after the Device LMP resets the since-U0 HP count). t70 (sent): H3 soak 30
  loads x 20 + post-disable check, H3S (`script` analyzer) step-24 capture hunt.
  t70 results (H3 c549859 +0.259ns, H3S +0.060ns, Device C2L): post-disable growth 0/30 loads (fixed); soak 599/600;
  start-up cycling back 4/36 (vs H2 0/80, p 0.008, ~10ms = idle_delay) and the Device cycling under the previous H3
  between loads; the step-24 error (load 28, storm load, error_u0_reentries 0): Host HotReset.Exit -> U0 at once,
  Device stuck in HotReset.Exit -> eSS.Inactive at 2ms, Host model wait timeout 2**16 = 524us fired first; capture
  hunt 600/600 runs no failure. Reading: crossed retrain (one side Polling = Link Layer reset, the other Recovery ->
  U0 on the partner's Polling TS) leaves the Header Sequence Numbers out of step: H3 kept idle run loops forever, an
  interrupted idle run waits idle_delay. Fix 43a3ab0: idle run left before done or idle Recovery loop (4 U0
  re-entries in 1ms) -> Hot Reset at the next U0 (`idle_now`), model wait timeout 4ms (`test_idle_run_left_before_done`,
  `test_idle_run_recovery_loop`), 38 X2 sims, fast suite 7 known. t71 (H4 = 43a3ab0 +0.366ns vs H3, 20+20 loads,
  Device C2L): **fix confirmed**: start-up cycling H3 7/20 vs H4 0/20 (p 0.0083; pooled with t70 11/50 vs 0/20),
  Device cycling under the previous Host 4/20 vs 0/20 (pooled 8/49 vs 0/20, p 0.094), runs 400/400 each (median
  44.4ms, no restart/error), post-disable growth 0 both; H3 histories = the cycle from the first U0 (~4.7ms) to the
  idle_delay Hot Reset at 14.7ms; H4 load 12: U0 at 4729us, 1-2 Recoveries, Hot Reset at 4733us (idle_now), the
  other H4 loads one U0 and no Hot Reset. Not exercised: the 4ms wait timeout/run restart (no storm load).
  Fork convergence continued (4463dfb): sim.py got #216's sim changes 3-way (SerDes model `rx_decode_errors` driven +
  `rx_errors_hold`: the fork sim never drove it either, the lanes RX re-init was dead in fork sims; --rx-reset-quiet,
  --host-warm-reset; `test_phy_x2_x1_warm_reset_u0` added), serdes.py `rx_decode_errors` on the base class as upstream;
  39 X2 sims, fast suite 7 known. Upstream lines still replaced vs 8458c2a: sim.py 115 (fork lane fault injection
  restructured in `add_lanes_rx_debug`, a superset; model re-init; option docs: kept), debug.py 29, phy.py 20,
  host_model.py 20, serdes.py 18, prbs.py 17 (prbs/debug/host_model differences are fork additions). t72 (sent): H4
  long soak (60 loads x 30 runs, storm loads to exercise the 4ms timeout/run restart). t72 results: **1800/1800 runs, 0
  errors, 0 restarts**, all 60 loads quiet (Device in-run U0 growth <= 79), start-up cycling 0/60, previous-Host
  cycling 0/60, post-disable 0/60, run median 45.0ms max 76.4ms; H4 baseline with t71: 2200/2200; the 4ms
  timeout/restart still unexercised (t70 load 28 the only storm load t66-t72). t73 (sent): provoked bad links (Device/Host
  tx-diffctrl screen, then H3 vs H4 A/B at the noisy setting; Host lane tx-idle-force pulses during runs).
  t73 results: no failure/restart provoked: Device swing 15..0 no effect, Host swing 0 storm-like on 2/5 tries only
  (Device Recoveries 5-7k, runs still normal); A/B at Host swing 0 H3 90/90, H4 90/90 (no storm-like load); Host lane
  idle pulses (1.9ms every 100ms) 120/120 runs (up to 2010 Host Recoveries, 1390 pending_hp); the restart path needs a
  disturbance on the Hot Reset itself. Found: a done test run held while ENABLED (NUC driver left the script on) +
  Device reload = Device loop 38k-52k (crossed retrain, not covered by the idle loop detection). Fix 74469a0:
  held result as a `consumed` flag (HELD state removed: idle runs/Hot Reset on a Recovery loop while a result is
  held, no new test run until re-enabled), loop detection also in a held done test run
  (`test_done_run_held_enabled_recovery_loop`).
  t74 (sent): H4 vs H5 (74469a0) with the script left enabled + Device-only reload; restart path via Host tx-idle-force
  pulses aligned with the run start (H3 vs H5). t74 results (H5 +0.060ns): **fix confirmed**: Device reload under a Host
  left enabled after its runs: H4 10/10 loads endless cycling (Device U0 668k-807k in 10s, pending_hp 65535, lock-step
  12-13us, Host on ts1) vs H5 0/10 (1 U0 entry, p 1.1e-5); runs 100/100 each. Run-start Host idle pulses (both lanes,
  0.5/1/3ms): H3 120/120, H5 120/120, no restart; the pulse lands ~0.7-0.8ms after the run's U0 (the run already
  done): H3 then cycles on pending_hp until the next run (46k-73k Device Recoveries per 20 runs), H5 Recovery ->
  timeout -> retrain or idle-loop Hot Reset (59-76). Still unexercised: a fault inside link_init (Device stuck in
  HotReset.Exit) for the 4ms timeout/run restart: needs a gateware-timed fault (TX idle for N us at the scripted host's
  Hot Reset exit).
  Scripted host work stopped there (user agreed); hardware results comment posted on #216 by the user (2026-12-05).
  rx_keep/COM-at-head upstreaming: not demonstrable with upstream's sim host model (no link init after a Hot Reset):
  needs the scripted host upstream first; question for Florent drafted for the user (scripted host PR, then rx_keep).
  #216 merge rehearsal (merge-tree HEAD 8458c2a): conflicts in usb3_lanes.py, sim.py, test_phy.py, manual 03/09/B, all
  content the fork already carries in its own form: at the merge keep the fork side (fork prbs accumulation per period
  instead of the x2-change skip; sim/test already ported). #216 docs ported now (Host loaded first: usb3_lanes.py
  docstring, 09; appendix B --host-warm-reset/--rx-reset-quiet). Scripted host upstream PR not prepared until Florent
  answers (~800+ lines: USB3HostScript/port reset/host_model ops/Host role add_usb3_lanes_link/usb3_lanes script/sim
  --host-script/tests/manual).
  2026-12-06: NUC session now `ohault-nuc7i7dnhe-eager-hamming` (session_012xb5QV2N7VZBdKooXJFxGb; another NUC session
  works on an unrelated qemu project). t75 (sent): final regression of the fork head 4135597 (Host + Device builds),
  20 loads x 20 runs, Gen 1x1/x2-enable on 3, script left enabled + Device reload on 3.
  t75 results (Host +0.098ns, Device +0.295ns; gateware = 74469a0): **400/400 runs, 0 errors**, median 46.2ms max 77.0ms,
  dead 0/20, start-up cycling 0/20, post-disable 0/20; Gen 1x1 60/60 (switch 0.27-0.35s, back to x2 0.22-0.34s); script
  left enabled + Device reload 3/3 no cycling. Open: Device ~34k directed/pending_hp cycles under the PREVIOUS Host on
  loads 1/12 (both previous Hosts had just done the Gen 1x1 step: x2-enable, check runs, script disabled), stopped by
  the next readout; 8 diagnostic reloads 0 repro (2/8 after a Gen 1x1 step, 0/16 otherwise). The NUC session's
  send_message back is refused (as before): read its log. t76 (sent): targeted repro (Gen 1x1 step then Device-only
  reload, histories frozen, control without the step).
  t76 results: reproduced 2/8 after the Gen 1x1 step vs 0/8 control (with t75: 4/16 vs 0/28, p 0.013), runs 100/100;
  the loop is the HOST: Recovery.Idle -> Active -> Configuration -> Idle every ~14.7us, never U0 (Device U0 then
  pending_hp after 12us, 964 lanes_deskew_lost exits), no Hot Reset request (script disabled, registers unchanged);
  iteration 5 ~1s until a Host Warm Reset (port reset policy, 0.5s without U0: likely, not read), iteration 7 back in
  ~10ms. Suspect: after the x2 toggle the Host misses its Recovery.Idle -> U0 condition (lanes/deskew state). Next:
  Host deskew/realign counters at 1s or Host LiteScope on Recovery.Idle after Gen 1x1 step + Device reload.
  Reports ~/usb3_pipe/build/hw_runs/fork_x2/t75/, t76/ on the NUC.
  NUC disk cleanup requested by the user (2026-12-06), sent to hamming after t76: old ~/usb3_pipe_t* worktrees (keep
  t75), old build outputs (keep build/hw_runs reports and the t75 bitstreams), t58-t70 VCDs, Vivado temp files.
  Done: 18G -> 70G free (16 scratch worktrees 3.1G, 371 build dirs + build/test 52.5G, t62-t70 VCDs, Vivado temp,
  __pycache__). Left for the user: ~/usb3_pipe_upstream (1.8G, #173 worktree), ~/usb3_pipe_upstream_tang (215M,
  detached 8ece28c, clean), build/hw_runs/mixed_t16 Sipeed Gowin demo outputs (~430M).
  t77 (sent): Host HL = t75 Host + `--with-analyzer --analyzer-group realign`, Device t75 bitstream; Gen 1x1 step,
  Host analyzer armed on Recovery.Idle:Recovery.Active (--no-retrain) before the Device reload, Host status every 0.2s
  during the loop; 4 iterations without the step as control.
  t77 results (HL +0.129ns): no repro 0/16 with the step, 0/4 without (pooled 4/16 vs 0/16, p 0.05), runs 188/188;
  Host loaded ONCE (brief) vs fresh Host load before each step in t75/t76: likely why. The one trigger = two normal
  Recoveries (Device pending_hp 12us after U0, then Hot Reset): good-reference Recovery.Idle = deskew aligned, Logical
  Idle zero words on both lanes, x2 1, no lane flag. t78 (sent): fresh Host load per iteration, 6-pair loop-only
  trigger, light 0.2s polling.
  t78 results: 1 loop in 20 (pooled 5/52 with the step vs 0/32), captured: Host Lane 0 at the end of the last TS2
  `.. .. K28.4 K28.4 | COM COM K28.4 K28.4` on the right alignment, identical every cycle; the RXWordAligner t43
  shifted-lane correction (trail k K28.4 + lead 4-k COM) moved it 2 Symbols earlier, Lane 0 Logical Idle never
  descrambled (Lane 1 fine, deskew aligned, no lane flag). Fix (datapath.py, also upstream code): correction only with
  data Symbols around (~ctrl before the K28.4, after the COM run), `test_rx_word_aligner_keeps_alignment_on_com_run_end_errors`;
  39 X2 sims, fast suite 7 known. Upstream PR candidate (same rule in 29877a2). t79 (sent): H6 (realign analyzer)
  + D6 at 692203f, A = t78 procedure x40 (loop count), B = t75 regression 20x20, optional old Device + H6.
  t79 results (H6 +0.133ns, D6 +0.128ns): fix INEFFECTIVE: loops 2/40 after the Device reload + 3/40 during the Gen 1x1
  step itself (2 long: 3 check run timeouts, 437/440); B regression 400/400 (median 46.6ms), Gen 1x1 60/60; C (old
  Device + H6) 110/110 no loop. 3 captures: last TS2 Lane 0 COM run = COM COM K28.4 K28.4 after a plain body, word
  alignment NEVER moved (t78 misread): the DESCRAMBLER (LFSR init after each COM, advanced on the K28.4) 2 Symbols off,
  no COM in U0. 692203f reverted (269ba24). Fix: Descrambler `com_errors` (Scrambler option): K28.4 continuing a COM
  run (up to 4) taken as COM (`test_descrambler_com_run_errors`, fails without); scrambling.py identical upstream
  (Gen 1x1 too): upstream PR candidate after hardware. 39 X2 + 13 other phy sims, fast suite 7 known. t80 (sent):
  H7/D7 at 157f77a, A = 40 iterations both loop kinds, B = regression 20x20, C = Gen 1x1 4 loads x 20.
  t80 results (H7 +0.187ns, D7 +0.090ns): **fix confirmed**: loops 0/40 during the step + 0/40 after the reload (t78/t79
  same procedure 6/60 iterations, p 0.04), Part A runs 440/440; B regression 400/400 (median 46.9ms), Gen 1x1 60/60;
  C Gen 1x1 path 80/80. Open: x2-disable/enable returns slower right after fresh loads with D6/D7 (median 0.81-0.82s,
  11/40 > 1s) than with the t75 Device (0.34-0.47s, 1/10-1/20); B/C (after runs + idle) 0.23-0.39s: t81 (sent) A/B
  t75 Device vs D7 alternating, 40 iterations, slow return histories. Upstream PR branch `descrambler-com-run-errors`
  (worktree ../usb3_pipe_pr17, from upstream 29877a2, 39607c3 pushed): scrambling.py + test + 05 datapath, run ids
  removed; fast suite 7 known, 38 phy sims: upstream PR
  [enjoy-digital/usb3_pipe#217](https://github.com/enjoy-digital/usb3_pipe/pull/217) (opened by the user).
  t81 results (A/B t75 Device vs D7 alternating, Host H7, 20+20): loops 0/20 + 0/20 each (fixed Host all: 0/80 + 0/80 vs
  6/60 iterations before, p 0.005); runs 220/220 each; x2 returns identical (p 0.80-0.86): the slow returns = NUC
  driver artifact (debug client per poll -> `get_ltssm_states()` elaborates the LTSSM, slower with every call: 21ms ->
  148ms by the 400th; return time vs iteration rho 0.74-0.94), LTSSM histories: U0 within 5-24ms every retrain. Fix:
  `get_ltssm_states()` cached (lru_cache, a copy returned).
  2026-12-06: bench changed by the user: one Acorn replaced by the Tang Mega 138K Pro Dock (Tang on another USB port,
  Acorn SFP-0 <-> Tang SFP0, SFP-1 <-> SFP1; which Acorn not said: NUC identifies it). t82 (sent): TD/TH Tang Device
  Core/lean scripted Host builds at fork head (descrambler fix), A = Acorn Host <-> Tang Device 20x20 + Gen 1x1/Warm
  Reset/reload, B = Tang Host <-> Acorn Device 10x20, C = PRBS 5 loads; reports ~/usb3_pipe/build/hw_runs/mixed_t82/.
  t82 results (d962b5d): cabled Acorn = FTDI 1-2; dock MS5351 both chips programmed (t16i commands, not saved); TD p3
  lanes 125.010MHz, TH p2 125.001MHz, Tang PRBS p3, all met. **A Acorn Host <-> Tang Device Core 400/400** (median
  46.8ms), 0 Tang pending_hp, 0 deskew losses (t49-t52: mid TS burst losses), Gen 1x1 60/60, Warm Reset returns
  0.51-0.68s, Tang reload under enabled Host 3/3 clean; **B Tang Host <-> Acorn Device 200/200** (20 resets/20 runs,
  0 pending_hp; 86ms runs = Tang JTAG polling), Gen 1x1 40/40; **C PRBS 5 loads x 30s 0 errors** (606/592 MB/s).
  2026-12-07: #140 update posted by the user (t58-t82 results, #216/#217, all four pairings, SFP2USB request, scripted
  host PR question for Florent: replaces the separately drafted question). Waiting on: #216/#217 merges, Florent's
  answer, SFP2USB adapter/breakout.
  2026-12-09: #216 and #217 merged by the maintainer (upstream e3a2aa0). Fork merge: scrambling.py/test_scrambling.py
  taken from upstream (comments only differed), the #216 conflicts (usb3_lanes.py, sim.py, test_phy.py, manual 03/09/B)
  kept on the fork side as rehearsed (content already ported); fast suite 7 known, 52 phy sims, manual check 0 errors.
  Worktrees pr16/pr17 removed; remote branches gen1x2-warm-reset/descrambler-com-run-errors for the user to delete.
  Fork README/roadmap/validation doc status updated (fb7a062). Upstream docs PR branch `readme-gen1x2-status`
  (worktree ../usb3_pipe_pr18, from upstream e3a2aa0, caa2500 pushed): upstream README Gen 1x2 lines + roadmap Gen 1x2
  status/"Gen 1x2 on hardware" (was: no Link Layer on two lanes): upstream PR [enjoy-digital/usb3_pipe#218](https://github.com/enjoy-digital/usb3_pipe/pull/218)
  (opened by the user), merged by the maintainer (2026-12-10, 37b8a89), merged into the fork (eca9eb1: README/roadmap
  conflicts: upstream README feature lines, fork status table + Device Core simulation throughput; roadmap fork status
  + upstream "Gen 1x2 on hardware" section). Worktree pr18 removed; branch readme-gen1x2-status for the user to delete.
- Gen 1x2 throughput (2026-12-09, simulation only): the sim.py/test host models move one 32-bit word per
  cycle (sim.py --lanes 2 --lanes-core --host-burst-stream: 3.81 bytes/cycle = the Gen 1x1 3.79, host
  bound; HOST_MARK now prints the model cycle, burst_stream_done/burst_duplex_done marks).
  `test/test_core_throughput.py` (PairsHost: two words per cycle, SSP credits, TPs before Type 2 DPHs,
  Header Sequence Numbers given at send time) vs Device Core 64-bit + USB3Bench: Bulk IN 7.12 B/cycle
  (889MB/s at 125MHz), OUT 7.30 (913MB/s), duplex 814 + 846MB/s (framing ceiling ~970MB/s; IN loses
  ~7 cycles per DP to single-word TX entries + 3 idle: possible Link TX packing optimization, not done).
  Manual D_performance "Gen 1x2" section. Tang split (Link 62.5MHz): <= 500MB/s.
- Next: the Device Core build
  with a USB 3 host through the SFP2USB adapter/the breakout, then a Gen 1x2 host
  ([doc/notes/gen2-x2-roadmap.md](doc/notes/gen2-x2-roadmap.md): throughput; any host packet placement done in
  simulation, `LanesPacketAligner`, `sim.py --lanes-tx-shift`).

## User Preferences

- Text the user will copy/paste to github.com (issue/PR comments, PR descriptions, reviews):
  give it as raw Markdown in a fenced code block (four backticks when it contains code spans or
  blocks), ready to paste, not rendered prose.

## Environment Notes (Claude Code cloud sessions)

- No Vivado: elaborate (`test/test_targets.py` `elaborate()`), never claim a timing result.
- `pip` installs from git and `litex_setup.py` may be refused: the preinstalled PyPI migen (0.9.2)
  cannot simulate `SyncFIFO` memories (about 78 tests fail identically on `master`: compare the
  failure lists with an upstream worktree before blaming a change).
- The SyncFIFO simulation failures come from a Migen lowering bug (a memory write-only port has no
  `dat_r`: `migen/fhdl/simplify.py` reads it): a local, uncommitted guard in the Migen copy used by the
  session (`if port.dat_r is None: pass` before the read statement) lets those tests run.
- `sim.py` needs `pythondata_misc_tapcfg` (only for the LiteX sim Ethernet modules): a local stub
  package on `PYTHONPATH` (header + functions returning -1) is enough.
- Remote branch deletions are refused by the session git proxy: the user deletes/renames branches.
- Hardware from a cloud session: the user's NUC runs a Claude Code session through Remote Control
  (`claude remote-control`, listed by list_sessions, title `ohault-nuc7i7dnhe-*`, tag
  remote-control-cli). This session sends it tasks with send_message (allowed once by the user on a
  trusted device) and reads its results with list_events (kinds result): its own send_message back is
  refused. No computer folder is offered to cloud sessions on this account (list_computer_folders
  empty). Self check-ins (send_later) fail with ACCESS_DENIED: the user asks "check again". The NUC
  session can be archived between runs: list_sessions for another connected `ohault-nuc7i7dnhe-*`
  session and send it a self-contained brief (bench, rules, paths of earlier run outputs).
- Upstream docs are in the manual (`doc/manual/`, checks: `python3 doc/manual/build.py --check`,
  needs `pip install cairosvg`; `doc/manual/tools/csr_doc.py dump --check`/`generate --check`); the
  Gen 1x2 material is in its PHY/core/boards/examples/simulation/debugging chapters and options
  appendix, the procedure/results stay in `doc/gen1x2-hardware-validation.md` (path cited on issue
  #140), the roadmap in `doc/notes/gen2-x2-roadmap.md`. Upstream remote: add
  `https://github.com/enjoy-digital/usb3_pipe` as `upstream` (anonymous read).
