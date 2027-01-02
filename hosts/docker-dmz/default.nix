# docker-dmz — apps Docker host. VMID 10010 · 10.10.100.10 · VLAN 100 · proxmox-core.
{ config, pkgs, ... }:
let
  net = import ./net.nix;
in
{
  imports = [
    ./hardware.nix
    ./disk.nix
    ../../modules/base.nix
    ../../modules/docker-host.nix
  ];

  networking.hostName = "docker-dmz";

  # One NIC, renamed by MAC: it carries the host IP and is the macvlan's parent.
  systemd.network.links."10-dmz" = {
    matchConfig.MACAddress = net.dmz.mac;
    linkConfig.Name = "dmz";
  };
  systemd.network.networks."10-dmz" = {
    matchConfig.Name = "dmz";
    address = [ net.dmz.address ];
    gateway = [ net.dmz.gateway ];
    inherit (net) dns;
  };

  # The doors' macvlan shares the host's NIC. The host and the macvlan's containers can't reach each
  # other directly, and nothing needs them to.
  skynet.docker.macvlan = {
    name = "dmz";
    parent = "dmz";
    subnet = "10.10.100.0/24";
    gateway = "10.10.100.1";
  };
  # calibre, CLU, mangarr, Suwayomi and Zilean have no login of their own: caddy-apps reaches each on
  # a network only the two share (and, on mangarr's, the comics agent's comics-tools: ADR-0026). Komga
  # has one, but reads Ali's files, so nothing else on `edge` reaches it either. SABnzbd has no login
  # either: caddy-apps reaches it on the macvlan, where OPNsense names it for usenet, and door-sabnzbd
  # is the one it shares with BookOrbit, which orders books through its API (ADR-0029). So with
  # qBittorrent: on the macvlan for its torrents, and BookOrbit's on door-qbittorrent (ADR-0031).
  skynet.docker.doorNetworks = [
    "door-calibre"
    "door-clu"
    "door-komga"
    "door-mangarr"
    "door-qbittorrent"
    "door-sabnzbd"
    "door-suwayomi"
    "door-zilean"
  ];
  skynet.docker.docoTarget = "dmz";
  # /opt/appdata is btrfs (disk.nix): btrbk snapshots it for the backup and local restores.
  skynet.docker.appdataSnapshots = true;

  # Redis (jikan, aiometadata, authelia) asks for it at every start: its background saves
  # fork.
  boot.kernel.sysctl."vm.overcommit_memory" = 1;

  # Unraid's share `Storage`, for every stack's storage and media (comics and manga under
  # Books/). Unraid writes everything from here as nobody:users (99:100, all_squash). Mounted on first
  # access, and never idles out: the containers' bind mounts hold it. hard: a lost server stalls a
  # write until it is back, rather than failing it halfway (a torn CBZ); a mount that can't start in
  # 30 s fails the container's start instead, and doco-cd retries it.
  fileSystems."/mnt/storage" = {
    device = "10.10.20.20:/mnt/user/Storage";
    fsType = "nfs";
    options = [
      "nfsvers=4.2"
      "hard"
      "noauto"
      "x-systemd.automount"
      "x-systemd.mount-timeout=30s"
    ];
  };
  # The share remembers no "no such file". While Unraid boots, its export briefly lacks folders, and
  # a remembered miss lasts until the folder above it changes: a stack's bind source stays
  # "missing" though a listing of its parent shows it. A remount can't change this, so it's in
  # nfsmount.conf rather than the options above, and it applies from the share's next mount.
  environment.etc."nfsmount.conf".text = ''
    [ MountPoint "/mnt/storage" ]
    lookupcache=positive
  '';

  # Unraid's dated copies of `Storage` (hosts/unraid/undo.sh): /mnt/undo/<date>/ is the share as it
  # was that night, to put back what was lost (runbooks/restore.md, case 8). Unraid exports it
  # read-only to this host, so not even root here can change a copy. soft: a read fails, rather than
  # hangs, if Unraid goes away mid-restore; unmounted after 10 idle minutes, and no container mounts
  # it.
  fileSystems."/mnt/undo" = {
    device = "10.10.20.20:/mnt/user/undo-Storage";
    fsType = "nfs";
    options = [
      "nfsvers=4.2"
      "ro"
      "soft"
      "noauto"
      "x-systemd.automount"
      "x-systemd.idle-timeout=10min"
      "x-systemd.mount-timeout=30s"
    ];
  };

  # A container's bind mount of a folder on the share goes stale ("Stale file handle", until the
  # container restarts) once nothing has read the folder for a while, whatever Unraid's
  # fuse_remember says (#129). So every 2 minutes each running container's share mounts are listed as
  # the container sees them, through /proc/<pid>/root: an image needn't have `ls` (mangarr's has not).
  # The unit logs only a mount it finds stale already, as a warning: that container needs a restart.
  systemd.services.storage-keepalive = {
    description = "Read every container's mounts of the share";
    requires = [ "docker.service" ];
    after = [ "docker.service" ];
    path = [ config.virtualisation.docker.package ];
    serviceConfig = {
      Type = "oneshot";
      LogLevelMax = "warning";
    };
    script = ''
      for c in $(docker ps --format '{{.Names}}'); do
        docker inspect -f '{{$pid := .State.Pid}}{{range .Mounts}}{{if eq .Type "bind"}}{{$pid}}|{{.Source}}|{{.Destination}}{{println}}{{end}}{{end}}' "$c" |
          grep '|/mnt/storage/' |
          while IFS='|' read -r pid _ dst; do
            if ls -A "/proc/$pid/root$dst" 2>&1 >/dev/null | grep -qi stale; then
              echo "<4>stale: $c $dst"
            fi
          done
      done
    '';
    startAt = "*:0/2";
  };

  systemd.tmpfiles.rules = [
    # Suwayomi runs as its image's user 1000 and doesn't take its folder over (stacks/README.md → Data).
    "d /opt/appdata/suwayomi/engine 0750 1000 1000 -"
    # The comics agent's home (Codex's login and sessions), the same: its image runs as user 1000.
    "d /opt/appdata/comics-agent/home 0750 1000 1000 -"
    # comics-tools beside it (99:100): what waits for Ali's answer, and his rulings, out of the agent's
    # reach; and the prompt that wakes the agent, which it only reads.
    "d /opt/appdata/comics-agent/tools 0750 99 100 -"
    "d /opt/appdata/comics-agent/wake 0755 99 100 -"
    # The arena's lanes (OpenAB's images, user 1000): Codex's login and sessions, and each lane's jobs.
    "d /opt/appdata/arena/codex 0750 1000 1000 -"
    "d /opt/appdata/arena/jobs/codex 0750 1000 1000 -"
    "d /opt/appdata/arena/jobs/claude 0750 1000 1000 -"
    # SABnzbd's downloads (stacks/dmz/clu), outside /opt/appdata; it runs as 99:100.
    "d /var/cache/sabnzbd 0755 99 100 -"
    # CLU's covers and downloads; 99:100 too: CLU's entrypoint runs CLU as root when it can't write one
    # of these as 99:100.
    "d /var/cache/clu/thumbnails 0755 99 100 -"
    "d /var/cache/clu/downloads 0755 99 100 -"
    "d /var/cache/clu/downloads/temp 0755 99 100 -"
    "d /var/cache/clu/downloads/processed 0755 99 100 -"
    # CLU's local ComicVine database: its refresh stages the new file in this folder, as 99:100.
    "d /var/cache/clu/comicvine 0755 99 100 -"
    # SABnzbd's `clu` category folder, mounted in SABnzbd and CLU at the same path.
    "d /var/cache/sabnzbd/clu 0755 99 100 -"
    # Its two categories for BookOrbit (stacks/dmz/bookorbit), which copies each book out and leaves the
    # download behind: what's older than two weeks goes.
    "d /var/cache/sabnzbd/books 0755 99 100 14d"
    "d /var/cache/sabnzbd/audiobooks 0755 99 100 14d"
    # What qBittorrent downloads for BookOrbit and seeds on, a folder for each category; it runs as
    # 99:100.
    "d /opt/appdata/qbittorrent/torrents 0755 99 100 -"
    "d /opt/appdata/qbittorrent/torrents/books 0755 99 100 -"
    "d /opt/appdata/qbittorrent/torrents/audiobooks 0755 99 100 -"
    # BookOrbit's own library: it runs as 1000:1000 and takes over only its /data.
    "d /opt/appdata/bookorbit/books 0755 1000 1000 -"
    "d /opt/appdata/bookorbit/books/ebooks 0755 1000 1000 -"
    "d /opt/appdata/bookorbit/books/audiobooks 0755 1000 1000 -"
    # mangarr's database (stacks/dmz/mangarr): it runs as 99:100 and can't make its own folder.
    "d /opt/appdata/mangarr/config 0750 99 100 -"
    # Zilean's working files (stacks/dmz/zilean): its image runs as 100:101 and doesn't take its
    # folder over.
    "d /opt/appdata/zilean/data 0750 100 101 -"
  ];

  # So copies can arrive over SSH (`--rsync-path='sudo rsync'`), as v1's data did; and Python, for
  # the agent's checks on the host, such as reading the arena's results.
  environment.systemPackages = [
    pkgs.rsync
    pkgs.python3
  ];
}
