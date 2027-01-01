{ config, pkgs, ... }:

{
  hardware.graphics.extraPackages = [ pkgs.intel-media-driver ];
  environment.systemPackages = with pkgs; [
    libva-utils
    intel-gpu-tools
  ];

  services.thermald.enable = true;
  services.power-profiles-daemon.enable = true;

  services.upower.percentageLow = 20;

  # Conservation mode can leave BAT0 discharging even with the adapter online.
  systemd.services.lenovo-power-profile = {
    description = "Select the Lenovo power profile from AC and battery status";
    wantedBy = [ "power-profiles-daemon.service" ];
    after = [ "power-profiles-daemon.service" ];
    path = [ pkgs.power-profiles-daemon ];
    serviceConfig.Type = "oneshot";
    script = ''
      if [[ $(</sys/class/power_supply/ADP0/online) == 1 ]]; then
        profile=performance
      elif (( $(</sys/class/power_supply/BAT0/capacity) <= ${toString config.services.upower.percentageLow} )); then
        profile=power-saver
      else
        profile=balanced
      fi
      if [[ $(powerprofilesctl get) != "$profile" ]]; then
        powerprofilesctl set "$profile"
      fi
    '';
  };

  # Reconcile missed firmware events and changes made by the desktop.
  systemd.timers.lenovo-power-profile = {
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnBootSec = "30s";
      OnUnitActiveSec = "1min";
      AccuracySec = "5s";
    };
  };

  # Apply the charge limit when the IdeaPad driver binds, including after reloads.
  services.udev.extraRules = ''
    ACTION=="change", SUBSYSTEM=="power_supply", KERNEL=="ADP0|BAT0", RUN+="${pkgs.systemd}/bin/systemctl --no-block start lenovo-power-profile.service"
    ACTION=="bind", SUBSYSTEM=="platform", DRIVER=="ideapad_acpi", TEST=="conservation_mode", ATTR{conservation_mode}="1"
  '';

  # Prefer compressed memory over the existing NVMe swap partition.
  zramSwap = {
    enable = true;
    algorithm = "lz4";
    memoryPercent = 50;
    priority = 100;
  };

  nix = {
    # Leave CPU time for desktop and server workloads on this dual-core laptop.
    settings = {
      max-jobs = 1;
      cores = 2;
      min-free = 5 * 1024 * 1024 * 1024;
      max-free = 15 * 1024 * 1024 * 1024;
    };

    gc = {
      automatic = true;
      dates = "weekly";
      options = "--delete-older-than 30d";
      persistent = true;
    };

    optimise = {
      automatic = true;
      dates = [ "Mon *-*-* 04:00:00" ];
    };
  };
}
