#!/bin/sh
# Creates the docker-admin VM on server-proxmox-network. Run as root on the node; the installer ISO
# (`nix build .#installer-docker-admin`) must be in local:iso. MACs must match net.nix.
# net0: VLAN 50 is vmbr0's untagged VLAN on this node, so no tag. net1: VLAN 60, macvlan parent.
# No ballooning: 4 GB, kept whole. ~1.6 GB is in use, and comin's evaluation of each new commit
# takes ~1 GB more for a minute. This node sits at its 80% target, where a balloon takes that memory
# back mid-evaluation and the host stalls. On the running VM: qm set 5040 --balloon 0, then
# qm reboot 5040.
# scsi0: the system (ext4). scsi1: the apps' data, btrfs (disk.nix), thin.
set -eu
qm create 5040 --name docker-admin --machine q35 --bios ovmf --ostype l26 --cpu host --cores 2 \
  --memory 4096 --balloon 0 --efidisk0 local-lvm:1,efitype=4m,pre-enrolled-keys=0 \
  --scsihw virtio-scsi-single --scsi0 local-lvm:32,ssd=1,discard=on,iothread=1 \
  --scsi1 local-lvm:32,ssd=1,discard=on,iothread=1 \
  --net0 virtio=BC:24:11:50:40:01,bridge=vmbr0 \
  --net1 virtio=BC:24:11:50:40:60,bridge=vmbr0,tag=60 \
  --serial0 socket --agent enabled=1 --onboot 1 \
  --ide2 local:iso/nixos-installer-docker-admin.iso,media=cdrom --boot 'order=scsi0;ide2'
qm start 5040
