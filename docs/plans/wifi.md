# Fast Wi-Fi for Ali's phone, laptop and Steam Deck

Ali, 2026-12-05: his phone, laptop and Steam Deck fast on Wi-Fi, with the agent as Omada's admin
(ADR-0020). The agent tunes live on Ali's go in chat. Git records the configuration once it's stable
and known to work, and a week's run proves it.

## What the exporter shows (2026-11-28 to 12-05)

- **Two APs on the ES210GMP switch.**
  - Ali's AP: an EAP772 (Wi-Fi 7: 2.4, 5 and 6 GHz).
  - Mom's AP: an EAP683 UR (Wi-Fi 6: 2.4 and 5 GHz).
  - Both have 2.5G ports, but the switch is gigabit on every port, so each links at 1 Gbps. So do the
    trunks to OPNsense and both nodes.
- **Ali's AP's 6 GHz radio (160 MHz) carried nothing all week.** 6 GHz takes WPA3 only, and needs a
  Wi-Fi 6E or 7 client.
- **The other bands:**
  - 5 GHz is 80 MHz on both APs, with link rates up to 1,441 and 2,402 Mbps.
  - 2.4 GHz is 20 MHz, with modes down to 802.11b.
  - On Ali's AP, 2.4 GHz is busier than 5 GHz: 21% airtime against 0% at the 95th percentile.
- **Interference is low:** about 1% on average, 8% at most.
- **PTCL peaked at about 275 Mbps** (5-minute average). That's the ceiling for anything from the
  internet.
- **Updates waiting:** the controller runs 6.2.14 and has 6.3.0 waiting; the switch shows a firmware
  update.

## Steps

1. **Setup, one PR.**
   - Ali creates the agent's administrator account in Omada and types its password in
     (`hosts/ops/omada.sops.yaml`). ops renders the login for curl (`hosts/ops/README.md`).
   - The exporter's per-client metrics go on (`OMADA_TRACK_CLIENT_METRICS`): each client's signal,
     SNR, link rates, AP and Wi-Fi generation, through the tuning and the week's run.
2. **Where it starts, the same day.**
   - The settings as read: the networks and their security; each radio's channel, width and power;
     roaming; band steering; the country setting.
   - The three devices, found among the clients: model, Wi-Fi generation, the bands each can use,
     signal and link rates.
   - One RF scan: the neighbours, and how busy each channel is.
   - On each of the three, in the rooms where he uses it, Ali runs speed.aliammar.net and an
     internet speed test. LibreSpeed keeps each result with the client's IP, so the agent reads the
     numbers there.
3. **Tuning, no PR per change.**
   - The agent proposes a change, with its reason and what it interrupts. Ali says go, and the
     agent applies it and measures the three devices. A change that does worse goes back.
   - Likely changes, if the numbers bear them out:
     - a 6 GHz network (WPA3) on the EAP772 at 320 MHz, if a device can use it;
     - 160 MHz on the EAP772's 5 GHz, if the scan finds clean channels;
     - 2.4 GHz only for the devices that need it (band steering, or a network of their own), with
       802.11b's rates off;
     - roaming between the two APs (802.11k, v and r), and the signal at which a client moves on;
     - channels and power from Omada's own WLAN Optimization, before anything set by hand;
     - the controller to 6.3.0, and the switch's firmware.
4. **Record, one PR, once it's stable.** `hosts/omada/README.md` holds each setting with its reason,
   and `docs/lab.md`'s Omada row points to it.
5. **A week's run on the recorded settings.** The three devices' signal and link rates from the
   per-client metrics, and Ali's speed tests again. A fix found here is tuned the same way, then
   recorded.
6. **Hardware, if the numbers show the 1 Gbps links in the way.** That would be transfers to Unraid,
   or Steam's transfers over the LAN. The fix is a 2.5G PoE+ switch, Ali's to buy.
7. **Close.**
   - The per-client metrics are kept or turned off, depending on their measured series count.
   - The incident runbook's Omada case is updated.
   - This plan is deleted.

## Done when

- The three devices are measured at the start and after the week's run, on the LAN and the
  internet, in their rooms.
- `hosts/omada/README.md` holds the settings, each with its reason.
- What still limits them is named: PTCL, the 1 Gbps links, or a device's own radio.
