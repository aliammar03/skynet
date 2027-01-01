# The agent: user `skynet` (no sudo) running Claude Code, reachable via Discord and the Claude app.
{
  config,
  lib,
  pkgs,
  inputs,
  ...
}:
let
  unstable = import inputs.nixpkgs-unstable {
    inherit (pkgs.stdenv.hostPlatform) system;
    config.allowUnfree = true;
  };
  # Claude Code from nixpkgs master's manifest while nixpkgs-unstable lags it; once the unstable
  # lock catches up, unstable's own build wins and claude-code-manifest.json can go.
  claudeManifest = lib.importJSON ./claude-code-manifest.json;
  claude-code =
    if lib.versionOlder unstable.claude-code.version claudeManifest.version then
      unstable.claude-code.override { manifest = claudeManifest; }
    else
      unstable.claude-code;
  home = "/home/skynet";
  repo = "${home}/skynet";
  hasSecrets = builtins.pathExists (../hosts + "/${config.networking.hostName}/secret.sops.yaml");
  # The Proxmox nodes are standalone (no cluster), so each has its own `skynet@pve` tokens: `read`
  # (PVEAuditor on /) and `operate` (power only, on pool skynet: ADR-0022).
  pveHeader = token: node: {
    owner = "skynet";
    content = ''
      Authorization: PVEAPIToken=skynet@pve!${token}=${
        config.sops.placeholder."pve_${node}_${token}_token"
      }
    '';
  };
  # A Docker host's doco-cd API key (= its `doco_api_secret`); Claude Code's `headersHelper`
  # (.mcp.json) prints this file.
  docoHeaders = target: {
    owner = "skynet";
    content = builtins.toJSON { x-api-key = config.sops.placeholder."doco_${target}_api_key"; };
  };
  # One interactive session (`skynet-claude <name>`), run by tmux as skynet: its GitHub token, real
  # links through tmux, Remote Control on, in worktree <name>. A worktree that already holds a
  # conversation (after /exit or a reboot) continues it; a new name starts fresh.
  claudeSession = pkgs.writeShellScript "skynet-claude-session" ''
    name=$1
    f=/run/secrets/rendered/agent.env
    [ -r "$f" ] && { set -a; . "$f"; set +a; }
    export FORCE_HYPERLINK=1 # Claude Code prints OSC 8 links; tmux passes them on (terminal-features)
    flags="--name $name --remote-control $name --permission-mode auto"
    wt=${repo}/.claude/worktrees/$name
    if [ -d "$wt" ]; then
      cd "$wt" || exit 1
      # Claude saves a conversation in ~/.claude/projects/<its folder's path, with / and . as ->: this
      # worktree's while it runs, but /exit from a --worktree session (below) moves it to the repo's,
      # where its worktree-state lines name the worktree. Continue the newest that holds a reply.
      saved() { printf %s "${home}/.claude/projects/$(printf %s "$1" | tr /. --)"; }
      last=$(
        {
          ls "$(saved "$wt")"/*.jsonl
          grep -lE "^\{\"type\":\"worktree-state\",.*\"worktreePath\":\"$wt\"" "$(saved ${repo})"/*.jsonl
        } 2>/dev/null | xargs -r grep -l '"type":"assistant"' | xargs -r ls -t | head -n 1
      )
      [ -n "$last" ] && exec claude --resume "$(basename "$last" .jsonl)" $flags
      exec claude $flags
    fi
    cd ${repo} && ${pkgs.git}/bin/git fetch -q origin
    exec claude --worktree "$name" $flags
  '';
  # Google's Antigravity CLI. The Nix store is read-only, so its self-updater is off: a new version
  # comes with the nixpkgs-unstable lock.
  agy = pkgs.writeShellScriptBin "agy" ''
    export AGY_CLI_DISABLE_AUTO_UPDATE=true
    exec ${lib.getExe unstable.antigravity-cli} "$@"
  '';
  # What Claude Code may never do here (.claude/settings.json), as Antigravity's deny rules, which
  # hold in each of its modes: `Bash(x:*)` is `command(x)`, `Read(//x/**)` is `read_file(/x)`.
  agyDeny = pkgs.writeText "agy-deny.json" (
    builtins.toJSON (
      map (
        rule:
        let
          bash = builtins.match "Bash\\((.*):\\*\\)" rule;
          read = builtins.match "Read\\(/(/.*)/\\*\\*\\)" rule;
        in
        if bash != null then
          "command(${lib.head bash})"
        else if read != null then
          "read_file(${lib.head read})"
        else
          throw "agent.nix: no Antigravity rule for ${rule}"
      ) (lib.importJSON ../.claude/settings.json).permissions.deny
    )
  );
  # One interactive Antigravity session (`skynet-agy <name>`), as claudeSession: its GitHub token,
  # remote control, and worktree ~/agy/<name>, whose conversation it continues. It reads AGENTS.md
  # itself. The deny rules join its settings file, which it also writes to.
  agySession = pkgs.writeShellScript "skynet-agy-session" ''
    name=$1
    f=/run/secrets/rendered/agent.env
    [ -r "$f" ] && { set -a; . "$f"; set +a; }
    s=${home}/.gemini/antigravity-cli/settings.json
    mkdir -p "$(dirname "$s")"
    [ -s "$s" ] || echo '{}' > "$s"
    if ! ${pkgs.jq}/bin/jq --slurpfile deny ${agyDeny} \
      '.permissions.deny = ((.permissions.deny // []) + $deny[0] | unique)' "$s" > "$s.new"; then
      read -rp "skynet-agy: $s isn't valid JSON, so the deny rules can't be set. Enter closes. "
      exit 1
    fi
    mv "$s.new" "$s"
    wt=${home}/agy/$name
    if [ -d "$wt" ]; then
      cd "$wt" && exec ${lib.getExe agy} --remote-control --continue
    fi
    cd ${repo} && ${pkgs.git}/bin/git fetch -q origin
    ${pkgs.git}/bin/git worktree add -q --detach "$wt" origin/main && cd "$wt" || exit 1
    exec ${lib.getExe agy} --remote-control
  '';
  # `<cmd> <name>`: the interactive session <name>. Attaches if it runs, else starts it in tmux server
  # <server> (as skynet). The session is a script file: `sudo -i` hands its command to a login shell
  # with `$` unescaped, so variables written inline would expand there.
  launcher =
    cmd: server: script:
    pkgs.writeShellScriptBin cmd ''
      name=''${1:-}
      case "$name" in
        "")
          echo "usage: ${cmd} <name>   attach to session <name>, or start it (a-z, 0-9, -)"
          exec sudo -iu skynet tmux -L ${server} ls
          ;;
        *[!a-z0-9-]*)
          echo "${cmd}: a name is a-z, 0-9 and -" >&2
          exit 2
          ;;
      esac
      exec sudo -iu skynet tmux -L ${server} new-session -A -s "$name" ${script} "$name"
    '';
  # A Claude session in its own tmux server (one server per unit, so restarting one session never
  # kills another). As skynet: `tmux -L <name> attach` to see or drive it.
  session = name: cmd: {
    description = "Skynet agent session: ${name}";
    wantedBy = [ "multi-user.target" ];
    wants = [ "network-online.target" ];
    after = [
      "network-online.target"
      "skynet-clone.service"
      "skynet-discord-token.service"
    ];
    # The same PATH as a login shell: every package installed on the host is visible to the agent.
    environment.PATH = lib.mkForce "/run/wrappers/bin:/run/current-system/sw/bin";
    serviceConfig = {
      User = "skynet";
      WorkingDirectory = repo;
      Type = "forking";
      Restart = "always";
      RestartSec = 10;
      EnvironmentFile = "-${config.sops.templates."agent.env".path or "/dev/null"}";
      # Start on current main, so the session reads today's AGENTS.md, docs and .mcp.json (work
      # happens in worktrees). `-`: a dirty checkout or no network still starts the session.
      # Both sessions start together, so a lock keeps their git runs from colliding.
      ExecStartPre = "-${pkgs.writeShellScript "skynet-fresh-main" ''
        cd ${repo} || exit 1
        exec 9>.git/skynet-fresh-main.lock && ${pkgs.util-linux}/bin/flock 9 || exit 1
        ${pkgs.git}/bin/git fetch -q origin &&
          ${pkgs.git}/bin/git switch -q main && ${pkgs.git}/bin/git merge -q --ff-only origin/main
      ''}";
      ExecStart = "${pkgs.tmux}/bin/tmux -L ${name} new-session -d -s ${name} '${cmd}'";
      ExecStop = "${pkgs.tmux}/bin/tmux -L ${name} kill-server";
    };
  };
in
{
  users.users.skynet = {
    isNormalUser = true;
    inherit home;
    createHome = true;
  };
  # Host keys of the hosts the agent SSHes into (diagnose lane, base.nix), each checked against its
  # sops age recipient (`ssh-to-age`) when added.
  programs.ssh.knownHosts.docker-admin = {
    hostNames = [ "10.10.50.40" ];
    publicKeyFile = ../hosts/docker-admin/ssh_host.pub;
  };
  programs.ssh.knownHosts.technitium-network = {
    hostNames = [ "10.10.70.50" ];
    publicKeyFile = ../hosts/technitium-network/ssh_host.pub;
  };
  programs.ssh.knownHosts.technitium-core = {
    hostNames = [ "10.10.70.51" ];
    publicKeyFile = ../hosts/technitium-core/ssh_host.pub;
  };
  programs.ssh.knownHosts.docker-dmz = {
    hostNames = [ "10.10.100.10" ];
    publicKeyFile = ../hosts/docker-dmz/ssh_host.pub;
  };
  # PBS (VM 2040) isn't a NixOS host; its key from the install, checked through the guest agent.
  programs.ssh.knownHosts.pbs = {
    hostNames = [ "10.10.20.40" ];
    publicKeyFile = ../hosts/pbs/ssh_host.pub;
  };

  environment.systemPackages = with pkgs; [
    (writeShellScriptBin "skynet-attach" ''
      exec sudo -iu skynet tmux -L "''${1:-skynet}" attach
    '')
    (launcher "skynet-claude" "claude" claudeSession)
    (launcher "skynet-agy" "agy" agySession)
    claude-code
    agy
    unstable.mcp-nixos
    bun
    nodejs
    gh
    sops
    age
    ssh-to-age
    yq-go
    ripgrep
    fd
    python3
  ];

  sops = lib.mkIf hasSecrets {
    secrets.discord_bot_token = {
      owner = "skynet";
      restartUnits = [
        "skynet-discord-token.service"
        "skynet-agent.service"
      ];
    };
    secrets.github_token.owner = "skynet";
    templates."agent.env" = {
      owner = "skynet";
      content = ''
        GH_TOKEN=${config.sops.placeholder.github_token}
      '';
    };

    # Read-only lab APIs (diagnose lane). Rendered as files curl reads itself, so a value never
    # lands in an environment, a command line or the transcript. Usage: hosts/ops/README.md.
    secrets.pve_core_read_token = { };
    secrets.pve_network_read_token = { };
    secrets.opnsense_read_key = { };
    secrets.opnsense_read_secret = { };
    templates."pve-core.header" = pveHeader "read" "core";
    templates."pve-network.header" = pveHeader "read" "network";
    # Power only, on pool skynet (ADR-0022): the window's kernel reboots, and a guest that doesn't
    # come back started again. Minted by Ali.
    secrets.pve_core_operate_token = { };
    secrets.pve_network_operate_token = { };
    templates."pve-core-operate.header" = pveHeader "operate" "core";
    templates."pve-network-operate.header" = pveHeader "operate" "network";
    templates."opnsense.netrc" = {
      owner = "skynet";
      content = ''
        machine 10.10.50.1 login ${config.sops.placeholder.opnsense_read_key} password ${config.sops.placeholder.opnsense_read_secret}
      '';
    };
    secrets.doco_admin_api_key = { };
    secrets.doco_dmz_api_key = { };
    templates."doco-admin.headers.json" = docoHeaders "admin";
    templates."doco-dmz.headers.json" = docoHeaders "dmz";

    # The agent's admin account in Komga (ADR-0026), its password in its own file (agent-generated).
    secrets.komga_password.sopsFile = ../hosts/ops/komga.sops.yaml;
    templates."komga.netrc" = {
      owner = "skynet";
      content = ''
        machine komga.aliammar.net login skynet@aliammar.net password ${config.sops.placeholder.komga_password}
      '';
    };
    # Komga's claim (POST /api/v1/claim), which makes the first account its admin.
    templates."komga-claim.header" = {
      owner = "skynet";
      content = ''
        X-Komga-Email: skynet@aliammar.net
        X-Komga-Password: ${config.sops.placeholder.komga_password}
      '';
    };
    # The agent's administrator account in BookOrbit (ADR-0028), its password in its own file
    # (agent-generated). The body of its sign-in (POST /api/v1/auth/login).
    secrets.bookorbit_password.sopsFile = ../hosts/ops/bookorbit.sops.yaml;
    templates."bookorbit-login.json" = {
      owner = "skynet";
      content = builtins.toJSON {
        username = "skynet";
        password = config.sops.placeholder.bookorbit_password;
      };
    };
    # The smoke checks' account in both Authelias (agent-generated; its digest is in both users
    # files, and an access rule denies it everything): the body of POST /api/firstfactor.
    secrets.authelia_smoke_password.sopsFile = ../hosts/ops/authelia-smoke.sops.yaml;
    templates."authelia-smoke.json" = {
      owner = "skynet";
      content = builtins.toJSON {
        username = "skynet-smoke";
        password = config.sops.placeholder.authelia_smoke_password;
        keepMeLoggedIn = false;
      };
    };

    # The agent's administrator account in Omada (ADR-0020). Ali made the account, so the password
    # is his, typed into a file of its own.
    secrets.omada_password.sopsFile = ../hosts/ops/omada.sops.yaml;
    # The body of Omada's sign-in (POST /<omadacId>/api/v2/login).
    templates."omada-login.json" = {
      owner = "skynet";
      content = builtins.toJSON {
        username = "skynet";
        password = config.sops.placeholder.omada_password;
      };
    };

    # The agent's login in AIOStreams (ADR-0023), an admin: it reads the dashboard and edits the
    # configurations it holds the password of. Agent-generated; the same value is in AIOStreams'
    # AIOSTREAMS_AUTH (stacks/dmz/aiostreams/secret.sops.env). The body of its sign-in
    # (POST /api/v1/auth/login).
    secrets.aiostreams_password.sopsFile = ../hosts/ops/aiostreams.sops.yaml;
    templates."aiostreams-login.json" = {
      owner = "skynet";
      content = builtins.toJSON {
        username = "skynet";
        password = config.sops.placeholder.aiostreams_password;
      };
    };

    # The household's aiometadata configuration (ADR-0024): its UUID and password, which Ali types in,
    # and a copy of the instance's ADMIN_KEY, which passes the sign-in gate (x-admin-key).
    secrets.aiometadata_uuid.sopsFile = ../hosts/ops/aiometadata.sops.yaml;
    secrets.aiometadata_password.sopsFile = ../hosts/ops/aiometadata.sops.yaml;
    secrets.aiometadata_admin_key.sopsFile = ../hosts/ops/aiometadata.sops.yaml;
    templates."aiometadata-config.json" = {
      owner = "skynet";
      content = builtins.toJSON {
        uuid = config.sops.placeholder.aiometadata_uuid;
        password = config.sops.placeholder.aiometadata_password;
        adminKey = config.sops.placeholder.aiometadata_admin_key;
      };
    };
  };

  # The Discord channel plugin reads its token from ~/.claude/channels/discord/.env; Claude doesn't
  # pass the session's environment to plugin servers. A real file, not a symlink: the plugin refuses
  # to send files under that folder, and a symlink pointing outside it would slip past that check.
  systemd.services.skynet-discord-token = lib.mkIf hasSecrets {
    description = "Give the Discord channel plugin its bot token";
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      Type = "oneshot";
      RemainAfterExit = true;
      User = "skynet";
      UMask = "0077";
    };
    script = ''
      dir=${home}/.claude/channels/discord
      mkdir -p "$dir" && chmod 700 "$dir"
      printf 'DISCORD_BOT_TOKEN=%s\n' "$(cat ${
        config.sops.secrets.discord_bot_token.path or "/dev/null"
      })" > "$dir/.env.new"
      mv "$dir/.env.new" "$dir/.env"
    '';
  };

  # `skynet-attach [spawn]` joins a service session, `skynet-claude <name>` an interactive one
  # (detach: F12). For every tmux on ops.
  programs.tmux = {
    enable = true;
    # 256 colours and italics inside tmux; the default ("screen") tells apps they have 8.
    terminal = "tmux-256color";
    historyLimit = 50000; # enough scrollback to find and copy a long session's output
    escapeTime = 10; # Esc reaches Claude at once (it interrupts with Esc); the default holds it 500 ms
    extraConfig = ''
      bind -n F12 detach-client
      set -g mouse on
      set -g status-right "F12 detach "
      # Windows Terminal takes OSC 52 (clipboard), OSC 8 (links) and 24-bit colour; tmux passes all
      # three on, over SSH too, and tells the apps inside about the colour.
      set -g set-clipboard on
      set -as terminal-features ',*:clipboard:hyperlinks:RGB'
      setenv -g COLORTERM truecolor
      # A quiet status bar with the session's name, and a selection that stands out.
      set -g status-style 'bg=colour236,fg=colour250'
      set -g status-left '#[fg=colour39,bold] #S #[default]'
      set -g status-left-length 32
      set -g window-status-current-style 'fg=colour255,bold'
      set -g message-style 'bg=colour39,fg=colour16'
      set -g mode-style 'bg=colour31,fg=colour255'
      set -g pane-border-style 'fg=colour238'
      set -g pane-active-border-style 'fg=colour39'
      # Drag highlights and leaves the selection; right-click copies it to the workstation's
      # clipboard, as in Windows Terminal itself. Right-click elsewhere goes to the app if it wants
      # the mouse; Alt+right-click keeps tmux's menu.
      bind -T copy-mode MouseDragEnd1Pane send -X stop-selection
      bind -T copy-mode-vi MouseDragEnd1Pane send -X stop-selection
      bind -n MouseDown3Pane if -F '#{pane_in_mode}' { send -X copy-selection-and-cancel } { if -F '#{mouse_any_flag}' { send -M } }
    '';
  };

  # The agent's SSH key (hosts/ops/agent.pub): root on an installer ISO, for nixos-anywhere
  # (installer.nix); user `skynet` on the installed hosts (base.nix); root on PBS
  # (hosts/pbs/answer.toml). Generated once; a rebuilt ops gets a new key → update agent.pub.
  systemd.services.skynet-ssh-key = {
    description = "Generate the agent's SSH key";
    wantedBy = [ "multi-user.target" ];
    path = [ pkgs.openssh ];
    serviceConfig = {
      Type = "oneshot";
      RemainAfterExit = true;
      User = "skynet";
    };
    script = ''
      mkdir -p -m 700 ${home}/.ssh
      [ -e ${home}/.ssh/id_ed25519 ] || ssh-keygen -q -t ed25519 -N "" -C skynet@ops -f ${home}/.ssh/id_ed25519
    '';
  };

  # First boot: clone the repo and set the agent's git identity (pushes go to branches; main is ruleset-guarded).
  systemd.services.skynet-clone = {
    description = "Clone the Skynet repo for the agent";
    wantedBy = [ "multi-user.target" ];
    wants = [ "network-online.target" ];
    after = [ "network-online.target" ];
    path = [ pkgs.git ];
    serviceConfig = {
      Type = "oneshot";
      RemainAfterExit = true;
      User = "skynet";
    };
    script = ''
      if [ ! -d ${repo}/.git ]; then
        git clone https://github.com/aliammar03/skynet.git ${repo}
      fi
      git config --global user.name aliammar-skynet
      git config --global user.email 316666232+aliammar-skynet@users.noreply.github.com
      git config --global credential.helper '!gh auth git-credential'
    '';
  };

  # Persistent conversation (Discord + Claude app) and on-demand app sessions in their own worktrees.
  systemd.services.skynet-agent = session "skynet" "claude --remote-control Skynet --channels plugin:discord@claude-plugins-official --permission-mode auto";
  systemd.services.skynet-spawn = session "spawn" "claude remote-control --spawn worktree --permission-mode auto";
}
