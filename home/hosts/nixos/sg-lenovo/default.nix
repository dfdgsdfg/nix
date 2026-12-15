{ inputs, ... }:

{
  imports = [
    ../../../packages
    ../../../profiles/nixos/desktop.nix
    ../../../profiles/personal.nix
    inputs.rex.homeManagerModules.default
  ];

  # Avoid high idle iowait with io_uring (ghostty-org/ghostty#3224).
  programs.ghostty.settings.async-backend = "epoll";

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
