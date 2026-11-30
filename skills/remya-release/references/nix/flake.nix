{
  description = "Remya Linux x86_64 release packages";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      release = builtins.fromJSON (builtins.readFile ./release.json);
      core = pkgs.callPackage ./package.nix { metaRelease = release.core; };
      app =
        if release.app.project == release.core.project then core
        else pkgs.callPackage ./package.nix {
          metaRelease = release.app;
          remyaCore = core;
        };
    in {
      packages.${system} = {
        default = app;
        remya-core = core;
      } // { ${release.app.project} = app; };

      nixosModules.default = {
        environment.systemPackages = [ core app ];
        environment.pathsToLink = [ "/share/remya/apps" ];
        services.dbus.packages = [ core ];
        systemd.packages = [ core app ];
        fonts.packages = nixpkgs.lib.mkDefault (nixpkgs.lib.optional (release.app.project != "remya-core") pkgs.inter);
        systemd.user.services = nixpkgs.lib.genAttrs (
          [ "top.remya.core" ] ++ ({
            remya-bar = [ "top.remya.bar" ];
            remya-launcher = [
              "top.remya.launcher.clipboard"
              "top.remya.launcher.apps"
              "top.remya.launcher.gui"
            ];
            remya-screen-capture = [ "top.remya.screen_capture.gui" ];
          }.${release.app.project} or [ ])
        ) (_: { wantedBy = [ "graphical-session.target" ]; });
      };
    };
}
