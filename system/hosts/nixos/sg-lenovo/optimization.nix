{ pkgs, ... }:

{
  hardware.graphics.extraPackages = [ pkgs.intel-media-driver ];
  environment.systemPackages = with pkgs; [
    libva-utils
    intel-gpu-tools
  ];

  services.thermald.enable = true;
  services.power-profiles-daemon.enable = true;

  # Start balanced without holding the profile against GNOME or low-battery changes.
  systemd.services.lenovo-balanced-profile = {
    description = "Set the default Lenovo power profile to balanced";
    wantedBy = [ "power-profiles-daemon.service" ];
    after = [ "power-profiles-daemon.service" ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${pkgs.power-profiles-daemon}/bin/powerprofilesctl set balanced";
    };
  };

  # Apply the charge limit when the IdeaPad driver binds, including after reloads.
  services.udev.extraRules = ''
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
