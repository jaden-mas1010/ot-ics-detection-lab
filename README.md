# OT/ICS Detection Lab — Modbus Attack Simulation & Custom Detection Engineering

A defensive-security project simulating and detecting real attacks against a Modbus-based
industrial control system. Built to demonstrate detection engineering, not offensive
proof-of-concept work: root-cause investigation of why a default IDS ruleset missed two
attacks, custom rule development mapped to MITRE ATT&CK for ICS, and validation against a
230,000-transaction baseline to rule out false positives.

![GRFICSv3 lab dashboard](screenshots/01-grficsv3-dashboard.png)

## What this demonstrates

- Reading and reasoning about a default security tool's blind spots, not just running it
- Writing detection logic against real protocol semantics (Modbus function codes, access
  types), not string matching
- Establishing a statistical baseline before calling anything anomalous
- Correlating two independent detection engines (Zeek, Suricata) against the same ground
  truth to characterize coverage rather than trusting either one alone
- Honest reporting of an unintended finding (a service crash) instead of only reporting
  the clean result

## Environment

[GRFICSv3](https://github.com/Fortiphyd/GRFICSv3) (Fortiphyd Labs), a Dockerized
simulated chemical plant: a real PLC (OpenPLC over Modbus TCP), HMI (ScadaLTS), an
engineering workstation, an attacker box, and MITRE Caldera for adversary emulation,
running on segmented `ics-net`/`dmz-net` macvlan networks bridged by a router.

![Simulated chemical plant](screenshots/02-plant-simulation-view.png)

**Tools:** Zeek (protocol-level logging), Suricata (signature-based IDS), tcpdump,
pymodbus, nmap.

| Component | Version |
|---|---|
| GRFICSv3 | v1.3.2 |
| Zeek | 8.2.1 |
| Suricata | 8.0.6 |
| pymodbus | 3.13.0 |
| Docker / WSL2 | Ubuntu 26.04 (`resolute`) |

### Contents
- [Network Architecture](#network-architecture)
- [MITRE ATT&CK for ICS Mapping](#mitre-attck-for-ics-mapping)
- [Baseline: Establishing "Normal"](#baseline-establishing-normal)
- [Attack 1 — Blind Device Identification Scan](#attack-1--blind-device-identification-scan-recon)
- [Attack 2 — Unauthorized Setpoint Manipulation](#attack-2--unauthorized-setpoint-manipulation-write)
- [Unintended Finding: PLC Service Fragility](#unintended-finding-plc-service-fragility)
- [Results Summary](#results-summary)
- [Lessons Learned](#lessons-learned) / [Limitations](#limitations)
- [Repository Structure](#repository-structure)
- [Reproducing This Lab](#reproducing-this-lab)
- [Future Work](#future-work)

### Repository Structure

```
.
├── README.md              this file
├── ics-custom.rules       the three custom Suricata detection rules
├── recon.py               pymodbus script: targeted device-ID read against unit 247
├── attack2_write.py       pymodbus script: unauthorized register write attack
└── screenshots/           evidence for every step below, numbered in narrative order
```

---

## Network Architecture

![Environment startup — docker compose up, 7/7 containers, network list](screenshots/03-docker-compose-up-networks.png)

| Network | Subnet | Hosts |
|---|---|---|
| `ics-net` (OT segment) | `192.168.95.0/24` | `plc` (.2), `EWS` (.5), `simulation` (.45), `router` (.200) |
| `dmz-net` (IT/attacker segment) | `192.168.90.0/24` | `kali` (.6), `HMI` (.107), `caldera` (.250), `router` (.200) |

![docker network inspect confirming ics-net topology](screenshots/04-network-inspect-ics-net.png)

`router` is dual-homed and bridges the two segments, the natural monitoring point for
any traffic crossing from the attacker/DMZ side into the OT network.

A key early lesson: traffic **within** the same subnet (e.g. `plc` polling its remote I/O
devices) is switched directly at L2 and never reaches `router`. Only **cross-segment**
traffic (attacker to PLC) is visible from that vantage point. This distinction shaped
where each capture was taken throughout the project.

![ScadaLTS HMI graphic view — operator dashboard of the simulated reactor](screenshots/05-scada-lts-hmi-graphic-view.png)

---

## MITRE ATT&CK for ICS Mapping

| Technique | Tactic | Demonstrated As |
|---|---|---|
| T0846 — Remote System Discovery | Discovery | Blind Modbus unit-ID enumeration scan |
| T0888 — Remote System Information Discovery | Discovery | Device identification (Report Slave ID / Encapsulated Interface Transport) |
| T0836 — Modify Parameter | Impair Process Control | Unauthorized write to PLC holding registers from a non-HMI source |

---

## Baseline: Establishing "Normal"

Before simulating any attack, a 47.9-minute baseline capture was taken of the PLC's
legitimate Modbus traffic (its polling cycle against 5 remote I/O endpoints, plus the
HMI's periodic status reads).

![tcpdump baseline capture starting on the plc container](screenshots/06-baseline-capture-start.png)

**Method:** `tcpdump` inside the `plc` container, filtered to port 502, analyzed offline
with `zeek -C -r <pcap>` (checksum validation disabled, WSL2's virtual NIC performs
checksum offloading, which causes Zeek/Suricata to misidentify legitimate packets as
corrupted by default).

**Results:**

| Metric | Value |
|---|---|
| Total Modbus transactions | 230,010 |
| Read / Write split | 50.2% / 49.8% |
| Aggregate rate | ~80 transactions/sec |
| Per-device polling rate | ~13.15 tx/sec (789/min), evenly distributed across 6 endpoints |
| Modbus exceptions (`ILLEGAL_FUNCTION`, etc.) | **0** |

![Zeek modbus.log baseline stats — 230,010 transactions, read/write split, per-device rate](screenshots/07-baseline-modbus-stats-230010.png)

Zero exceptions in 230K legitimate transactions became the key baseline fact used to
evaluate every subsequent attack.

---

## Attack 1 — Blind Device Identification Scan (Recon)

**Technique:** `nmap --script modbus-discover --script-args="modbus-discover.aggressive=true"`
against the PLC, sweeping all possible Modbus unit IDs (1 to 246). Nmap's scan range did
not reach the PLC's actual unit ID (247), so a targeted follow-up was performed using a
custom `pymodbus` script directly against unit 247 to confirm device reachability and
pull live register values, mirroring a realistic recon-then-verify workflow.

**Result:**
- Blind scan: 246 unit IDs probed, all returned `ILLEGAL FUNCTION`, target not found by
  brute force alone.
- Targeted follow-up (unit 247): succeeded, read live holding/input register values.

![Router capturing attack1_recon.pcap — 16,682 packets](screenshots/08-router-capture-attack1-recon.png)

- **Zeek** logged 494 `ILLEGAL_FUNCTION` exceptions during the scan (247 each on function
  codes 43 and 17), compare to zero exceptions across the entire baseline.
- **Suricata (default ruleset, 52,290 signatures including native Modbus/SCADA support)**
  generated **zero alerts**.

![Suricata run against the recon capture, default ruleset](screenshots/09-suricata-run-attack1-recon.png)

**Root cause investigation:** Suricata's Modbus application-layer parser was disabled by
default (`app-layer.protocols.modbus.enabled: no`), meaning the engine wasn't even
parsing Modbus traffic. A config gap, not a signature gap.

**Fix:** Enabled Modbus app-layer parsing, then wrote two custom threshold rules
targeting the specific function codes (43, Encapsulated Interface Transport; 17, Report
Slave ID) that nmap's device-identification probes use, alerting on bursts from a single
source:

```
alert modbus any any -> any any (msg:"ICS-CUSTOM Possible Modbus device identification scan (Encapsulated Interface Transport burst)"; flow:to_server; modbus: function 43; threshold: type threshold, track by_src, count 15, seconds 60; classtype:attempted-recon; sid:9000001; rev:1;)

alert modbus any any -> any any (msg:"ICS-CUSTOM Possible Modbus device identification scan (Report Slave ID burst)"; flow:to_server; modbus: function 17; threshold: type threshold, track by_src, count 15, seconds 60; classtype:attempted-recon; sid:9000002; rev:1;)
```

**Validated result:** 32 alerts fired against the recon capture (16 per rule), correctly
attributed to the scanning source, zero false positives against the baseline or the
unrelated write-attack pcap.

![Recon alert count verification — 32 total, 16/16 split by rule](screenshots/10-recon-alerts-count-verification.png)

---

## Attack 2 — Unauthorized Setpoint Manipulation (Write)

**Technique:** Custom `pymodbus` script from `kali` (an unauthorized source, baseline
traffic showed only the PLC itself and the legitimate HMI ever communicating with the
device) writing directly to the PLC's holding registers, bypassing the HMI/EWS entirely.

**Verified impact:**

| Stage | Register values (address 0-9) |
|---|---|
| Before | `[0, 0, 0, 0, 0, 0, 0, 0, 0, 0]` |
| After single write | `[9999, 0, 0, 0, 0, 0, 0, 0, 0, 0]` |
| After multi-register write | `[1111, 2222, 3333, 0, 0, 0, 0, 0, 0, 0]` |

**Result:**
- **Zeek** correctly logged both `WRITE_SINGLE_REGISTER` and `WRITE_MULTIPLE_REGISTERS`
  transactions, with the unauthorized source IP clearly attributed.
- **Suricata (default + the two recon rules above)** generated **zero alerts** against
  the write capture (854 packets), writes are legitimate Modbus protocol behavior; the
  anomaly is *who* is issuing them, not the function itself, which no default signature
  accounts for.

![Zeek modbus.log analysis of the write-attack capture](screenshots/12-zeek-modbus-log-write-pcap.png)
![Suricata run against the write capture — zero alerts before the fix](screenshots/11-suricata-default-zero-alerts-write.png)

**Fix:** Wrote a source-allowlist rule, any Modbus write to the PLC from an IP other
than the known-legitimate HMI is flagged:

```
alert modbus !192.168.90.107 any -> 192.168.95.2 502 (msg:"ICS-CUSTOM Unauthorized Modbus write to PLC from non-HMI source"; flow:to_server; modbus: access write; classtype:attempted-admin; sid:9000003; rev:1;)
```

**Validated result:** 2/2 alerts fired, precisely matching the two write operations,
correctly attributed to the unauthorized source, zero cross-firing on the unrelated
recon pcap.

![Unauthorized write alerts firing — 2/2 detected](screenshots/13-unauthorized-write-alerts-fired.png)
![Alert detail — both write operations attributed to the unauthorized source](screenshots/14-write-alert-detail.png)

---

## Unintended Finding: PLC Service Fragility

Mid-testing, OpenPLC's Modbus TCP service crashed (`Bad file descriptor`) following the
combination of the recon scan and write attempts, while the web UI remained responsive.
This mirrors a well-documented real-world ICS problem: PLCs and Modbus stacks are
frequently fragile under malformed or high-volume traffic, producing availability
impact distinct from the confidentiality/integrity issues typically discussed. Recovered
via container restart; noted here as an honest observation rather than a claimed
capability.

---

## Results Summary

![Cross-contamination check — no rule fired outside its intended capture](screenshots/15-cross-contamination-check.png)
![Final validated alert counts — 32 recon, 2 write, no cross-contamination](screenshots/16-final-validated-counts.png)

| Attack | Zeek detection | Suricata (default) | Suricata (custom rules) |
|---|---|---|---|
| Baseline (230,010 legitimate transactions) | 0 exceptions logged | 0 alerts | 0 alerts (no false positives) |
| Device ID scan (recon) | 494 exceptions logged | 0/32 | **32/32** |
| Unauthorized write | 2 write transactions logged | 0/2 | **2/2** |

---

## Lessons Learned

- Default IDS rulesets, even ones advertising native ICS/SCADA protocol support, can
  have detection entirely disabled by default configuration, not just missing
  signatures. Verifying the actual active configuration matters as much as the ruleset
  itself.
- Behavioral logging (Zeek) and signature detection (Suricata) are complementary, not
  redundant. Zeek caught every attack at the protocol level regardless of rule
  coverage, while Suricata required purpose-built rules to translate that visibility
  into actionable alerts.
- A well-characterized baseline (zero exceptions, known source/destination pairs, known
  polling rate) is what makes "anomalous" a precise, defensible claim rather than a
  guess.
- ICS protocols and devices are often more fragile than IT equivalents; testing can have
  availability side effects worth documenting honestly.

## Limitations

- Environment is a simulated plant (GRFICSv3), not physical hardware, results
  demonstrate methodology and detection logic, not production-hardware behavior.
- Custom rules are tuned to this lab's specific IPs/thresholds and would need
  generalization (e.g. templated HOME_NET-based allowlisting) for reuse elsewhere.
- Testing focused on two ATT&CK for ICS techniques; broader coverage (e.g. false data
  injection, replay attacks) is a natural next step.

---

## Reproducing This Lab

```bash
# 1. Stand up the environment (requires Docker + git-lfs)
git clone https://github.com/Fortiphyd/GRFICSv3.git
cd GRFICSv3 && ./build.sh
docker compose up -d

# 2. Confirm topology
docker compose ps
docker network inspect <project>_b-ics-net

# 3. Capture a baseline (from the plc container, since same-subnet traffic
#    never reaches the router, see "Network Architecture" above)
docker exec -it plc tcpdump -i any port 502 -w /root/baseline.pcap

# 4. Install and run Zeek/Suricata against the pcap
zeek -C -r baseline.pcap          # -C: WSL2 NIC checksum offloading needs this
sudo suricata -r baseline.pcap -c /etc/suricata/suricata.yaml -l out/

# 5. Run the attacks (capture from the router this time, cross-segment traffic)
docker cp recon.py kali:/tmp/recon.py
docker exec -it kali python3 /tmp/recon.py

docker cp attack2_write.py kali:/tmp/attack2_write.py
docker exec -it kali python3 /tmp/attack2_write.py

# 6. Add the custom rules and re-run Suricata
sudo cp ics-custom.rules /var/lib/suricata/rules/
# then add "- ics-custom.rules" under rule-files: in suricata.yaml
sudo suricata -r attack1_recon.pcap -c /etc/suricata/suricata.yaml -l attack1/
cat attack1/fast.log
```

Two config changes are required before Suricata will parse or alert on Modbus at all,
both are covered in [Attack 1](#attack-1--blind-device-identification-scan-recon) above:
enabling `app-layer.protocols.modbus.enabled`, and setting `checksum-checks: no` under
the `pcap-file:` section (WSL2-specific, not needed on bare-metal Linux with a real NIC).

---

## Future Work

- **Wazuh SIEM integration** — GRFICSv3 ships with a Wazuh instance that this project
  didn't use, relying on raw Zeek/Suricata output instead. Piping these detections into
  Wazuh would add a proper alerting/dashboard layer on top of the detection logic here.
- **Additional ATT&CK for ICS techniques** — false data injection (spoofed sensor
  readings back to the HMI) and replay attacks are natural next additions.
- **Rule generalization** — replace the hardcoded IPs in `ics-custom.rules` with
  `$HOME_NET`/variable-based logic so the ruleset ports cleanly to other environments.
