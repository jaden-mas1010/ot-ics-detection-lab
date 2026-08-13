# What changed from your original draft

## Screenshots
11 of 18 screenshot filenames didn't match their actual content (likely a renumbering
mistake when they were exported or moved). All 18 were opened and checked individually.
Renamed to match content, in narrative order:

| New name | Was | Verified content |
|---|---|---|
| 01-grficsv3-dashboard.png | 04-suricata-default-zero-alerts-recon.png | Full GRFICSv3 dashboard, 0/9 vulnerabilities |
| 02-plant-simulation-view.png | 16-scada-lts-hmi-graphic-view.png | Chemical plant simulation view |
| 03-docker-compose-up-networks.png | 13-docker-compose-up-networks.png | Already correct |
| 04-network-inspect-ics-net.png | 14-network-inspect-ics-net.png | Already correct |
| 05-scada-lts-hmi-graphic-view.png | 18-kali-recon-toolcheck-pymodbus.png | Actual ScadaLTS HMI reactor view |
| 06-baseline-capture-start.png | 15-docker-compose-ps-healthy.png | tcpdump baseline capture starting |
| 07-baseline-modbus-stats-230010.png | 17-baseline-modbus-stats-230010.png | Already correct |
| 08-router-capture-attack1-recon.png | 07-grficsv3-dashboard.png | Router tcpdump, 16,682 packets |
| 09-suricata-run-attack1-recon.png | 08-plant-simulation-view.png | Suricata run against recon pcap |
| 10-recon-alerts-count-verification.png | 01-suricata-config-validated.png | grep breakdown, 16+16=32 |
| 11-suricata-default-zero-alerts-write.png | 06-custom-rule-32-alerts-recon.png | Suricata run against write pcap, 854 packets |
| 12-zeek-modbus-log-write-pcap.png | 05-custom-rule-added-to-suricata.png | Zeek modbus.log of write pcap |
| 13-unauthorized-write-alerts-fired.png | 09-zeek-modbus-log-unauthorized-write.png | Already correct content |
| 14-write-alert-detail.png | 11-custom-rule-2-alerts-write.png | Already correct content |
| 15-cross-contamination-check.png | 10-suricata-default-zero-alerts-write.png | grep cross-check, 64/4 |
| 16-final-validated-counts.png | 12-final-validated-counts-32-2.png | Already correct |

**Dropped, not carried into the new folder:**
- `02-nmap-blind-scan-illegal-function.png` — cropped duplicate of the dashboard, no
  unique information
- `03-router-capture-summary.png` — corrupted, 192x24px, unusable. If you want a true
  "router capture summary" shot, screenshot 08 already covers that ground (tcpdump on
  the router capturing the recon pcap). Not required to retake, but worth knowing this
  one is simply gone.

## One caption to double check yourself
`12-zeek-modbus-log-write-pcap.png` (was `05-custom-rule-added-to-suricata.png`): the
visible portion of this screenshot shows READ_COILS / READ_INPUT_REGISTERS /
READ_HOLDING_REGISTERS traffic, not the WRITE_SINGLE_REGISTER / WRITE_MULTIPLE_REGISTERS
lines the README text describes. This is very likely just because the terminal was
scrolled to an earlier part of the same log (the pcap does contain both, since it's the
same capture Suricata read successfully). Worth a 10-second check: open the image full
size, confirm the write lines are visible further down. If they're not in frame, rerun
`zeek -C -r attack2_write.pcap && grep -E "WRITE_(SINGLE|MULTIPLE)" modbus.log` and
retake the screenshot scrolled to that output. Everything else in this list I'm confident
about; this is the one I'd want your own eyes on before it goes live.

## README
Rewrote with the corrected image references above, plus:
- A "What this demonstrates" section right after the title, five bullets a recruiter can
  read in ten seconds without scrolling through the full technical narrative
- No content claims changed beyond what's needed to match the corrected screenshots.
  Your original analysis, numbers, and honest reporting of the OpenPLC crash were already
  strong and are carried through unchanged.
