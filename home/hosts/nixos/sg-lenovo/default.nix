{ inputs, pkgs, ... }:

{
  imports = [
    ../../../packages
    ../../../profiles/nixos/desktop.nix
    ../../../profiles/personal.nix
    inputs.rex.homeManagerModules.default
  ];

  # Avoid high idle iowait with io_uring (ghostty-org/ghostty#3224).
  programs.ghostty.settings.async-backend = "epoll";

  # Start on the real desktop display, not at boot via user lingering.
  systemd.user.services.orca-serve = {
    Unit = {
      Description = "Orca IDE background server";
      After = [ "gnome-session-initialized.target" ];
      PartOf = [ "graphical-session.target" ];
      StartLimitIntervalSec = 900;
      StartLimitBurst = 5;
    };

    Service = {
      # Retry until GNOME exports DISPLAY; otherwise Orca locks the profile on Xvfb.
      ExecStartPre = "${pkgs.coreutils}/bin/test -n \"\${DISPLAY}\"";
      Environment = "ORCA_SERVE_RUNTIME=electron";
      ExecStart = "%h/.local/bin/orca-ide serve --supervise --no-pairing --bind 127.0.0.1 --refuse-public";
      # MAINPID is bwrap. Let its supervisor stop Electron gracefully before
      # systemd tears down the wrapper; Electron moves to its own GNOME scope.
      ExecStop = pkgs.writeShellScript "orca-serve-stop" ''
        [[ -n "''${MAINPID:-}" ]] || exit 0
        ${pkgs.procps}/bin/pkill -TERM -P "$MAINPID" -x orca-ide || exit 0
        while kill -0 "$MAINPID" 2>/dev/null; do
          ${pkgs.coreutils}/bin/sleep 0.2
        done
      '';
      Restart = "on-failure";
      RestartSec = 10;
      TimeoutStopSec = 90;
      KillMode = "process";
      TasksMax = "infinity";
    };

    Install.WantedBy = [ "graphical-session.target" ];
  };

  services.rex.enable = true;

  modules.packages = {
    core.enable = true;
    dev.enable = true;
    network.enable = true;
    ops.enable = true;
  };

  modules.desktop.connections.targets.us-mbpro2311-sg = {
    protocol = "vnc";
    host = "100.100.101.101";
  };
}
