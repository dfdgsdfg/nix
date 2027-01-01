{ pkgs }:

# The pinned Discord package does not forward commandLineArgs on Linux.
# Pass the XWayland flag before the desktop entry's `--url --` arguments.
pkgs.symlinkJoin {
  name = "discord-ptb-xwayland-${pkgs.discord-ptb.version}";
  paths = [ pkgs.discord-ptb ];
  nativeBuildInputs = [ pkgs.makeWrapper ];
  postBuild = ''
    rm "$out/bin/DiscordPTB" "$out/bin/discordptb"
    makeWrapper ${pkgs.discord-ptb}/bin/DiscordPTB "$out/bin/DiscordPTB" \
      --unset NIXOS_OZONE_WL \
      --add-flags '--ozone-platform=x11'
    ln -s DiscordPTB "$out/bin/discordptb"
  '';
}
