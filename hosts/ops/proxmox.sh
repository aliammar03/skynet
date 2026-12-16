#!/bin/sh
# Creates the ops VM on server-proxmox-core. Run as root on the node; the ISO must be in local:iso.
# Ballooning: 3 GB guaranteed (2.8 GiB in use on average, 3.5 at the peak, over two weeks;
# 2026-12-03): zram (base.nix) takes a peak's spill. The rest, mostly page cache, goes back to the
# node when it passes 80%. On the running VM: qm set 9091 --memory 6144 --balloon 3072, then
# qm reboot 9091.
set -eu
qm create 9091 --name ops --machine q35 --bios ovmf --ostype l26 --cpu host --cores 4 \
  --memory 6144 --balloon 3072 --efidisk0 local-lvm:1,efitype=4m,pre-enrolled-keys=0 \
  --scsihw virtio-scsi-single --scsi0 local-lvm:64,ssd=1,discard=on,iothread=1 \
  --net0 virtio,bridge=vmbr0,tag=90 --serial0 socket --agent enabled=1 --onboot 1 \
  --ide2 local:iso/latest-nixos-minimal-x86_64-linux.iso,media=cdrom --boot 'order=scsi0;ide2'
qm start 9091
