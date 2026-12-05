# omada-exporter

- **Purpose:** OmadaBridge reads the Omada controller (CT 525,
  Omada 6.2) as a viewer: the controller, each AP and switch (uptime, CPU, memory, radios'
  utilization and interference, ports), site alerts, and each client: its signal, SNR and link
  rates, its AP and Wi-Fi generation (`omada_client_*`). The per-client metrics are on for the Wi-Fi
  plan's tuning and its week's run (`docs/plans/wifi.md`). Its Home Assistant side (MQTT) and device
  control are off.
- **URL:** none (not routed). VictoriaMetrics scrapes `omada-exporter:9202` once a minute on
  `edge` (`stacks/admin/metrics/scrape.yaml`); Gatus checks `/healthz`.
- **Auth mode:** none.
- **The controller's user** (Ali, once): Global View → Account → Role: a viewer role (read only);
  Account → Add New User, e.g. `exporter`, with that role and the site, `Omada Network Skynet`.
  Log in once as it to confirm the password. `OMADA_SITE` names the site exactly, so renaming the
  site means changing it too.
- **TLS:** checked against the controller's self-signed cert, caddy-admin's pin (`omada.pem`, name
  `Omada`, mapped to 10.10.50.25:8043). docker-admin shares VLAN 50 with CT 525.
- **Data:** none. Backup class: none.
- **Secrets:** `secret.sops.env` (Ali): `OMADA_USER` and `OMADA_PASS`.
- **Alerts** (`stacks/admin/metrics/rules/network.yml`): `OmadaDeviceDown` when an AP or the switch
  isn't connected for 15 minutes (its `device_status`); `ExporterBlind` when it answers but reports
  no device for 10 minutes (it has no metric for a failed controller call: those are only in its
  log); `TargetDown` when it doesn't answer. These two are Omada's freshness alerts: its syslog
  carries only events, hours or days apart, so a silence there means nothing.
- **Upstream:** [OmadaBridge](https://github.com/RCooLeR/omada_exporter)

**Gotchas**
- Its start fails when the controller doesn't answer ("App failed to run"), and after their node
  (server-proxmox-network) boots, CT 525 answers up to 3 minutes after docker-admin is up. So its
  entrypoint waits until `/api/info` gives the controller's ID, logging wget's error for each try
  that can't connect. The healthcheck's 5-minute start period keeps the wait from being
  `unhealthy`, which doco-cd answers with a restart (and a post to `#alerts`). A longer wait is
  `TargetDown`.
- A start that fails anyway (a changed password, a re-pinned cert) is a restart loop: `CrashLoop`
  and `DeployFailing`, with the cause in its log. That's why it's a stack of its own: doco-cd
  redeploys a whole stack when one of its containers dies.
- Clients come only through the Open API, which the exporter reaches with its web login
  (`OMADA_OPENAPI_AUTH: web_session`). Its default, `auto`, needs an Open API app's ID and secret
  on a controller that isn't a Fusion one; without them it logs `openapi_disabled` once at start
  and exports no client.
- A re-pinned controller cert changes `omada.pem`; its fingerprint in the `skynet.pinned-cert` label
  must change with it.
- Omada's logs come by syslog (its global Remote Logging: 10.10.50.40, UDP 5516;
  `stacks/admin/logs`), not through this exporter.
