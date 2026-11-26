# NixOS release verification

Release an x86_64 Nix flake for the same tag and reviewed Linux bundle as the Arch release. Follow the suite release order starting with Core. The flake uses a locked nixpkgs input and fetches each Linux bundle by its exact SHA-256. Dependent flakes include the same version and hash of Core and expose `nixosModules.default` with the app and Core as its only Remya dependency. The merged `shell.nix` files remain development environments. When importing multiple app modules, choose assets with the same Core archive and nixpkgs pins so their packages and user units compose.

## Stage and build

After Arch candidate preparation, use `scripts/nix_release.py` from the same skill revision. Pass the app’s `build/release/<version>` directory and the matching Core release directory. For Core, pass its directory twice.

```sh
python "$scripts/nix_release.py" stage "$candidate" "$core_candidate" "$work/flake"
```

In a disposable x86_64 NixOS guest, copy the staged flake and the app and Core Linux archives using their original basenames. Seed the store with the reviewed archives while the release URLs are unpublished.

```sh
nix-store --add-fixed sha256 "$core_archive"
nix-store --add-fixed sha256 "$app_archive"
nix flake check --no-write-lock-file "path:$work/flake"
nix build --no-write-lock-file "path:$work/flake#$project" -o "$work/result"
```

The archive is addressed by its content and basename. A missing seed attempts to fetch the final GitHub release URL. Keep the staged flake lock unchanged throughout candidate review. Update its nixpkgs pin and lock together when the new candidate needs a newer dependency. Use the pinned JVM only where the Launcher’s Dart JNI library needs it. Core’s package separates the appended Dart AOT snapshot before ELF patching and runs the patched runtime with the original snapshot.

## Verify the NixOS installation

Import the staged flake’s `nixosModules.default` into a disposable NixOS configuration and activate it with `nixos-rebuild test`. Prefer a guest snapshot or a separate test generation and restore the previous generation afterward. Keep configuration and clipboard data disposable. For users, releases expose the same module via the asset URL.

- Verify Core’s CLI, D-Bus activation file and running user unit point to the Nix store package. Run `remya get about` and check the full version and API v1. Confirm the Arch pacman updater and its polkit rule are absent.
- Verify the app’s desktop entry, executable, icon and version metadata. Core must discover the applicable app registration through the configured XDG data paths. Verify user units, including Launcher sidecars, when the app ships them.
- Exercise the affected GUI paths in a NixOS Hyprland session. Confirm the full About version where the app exposes one. Exercise Bar’s window and settings, Launcher search, Screen Capture selection and color picking, and Settings’ read-only connection to Core. Report graphics, hardware and host integrations separately when the guest cannot verify them. System updates are managed by NixOS. Settings operations that require the Arch privileged helper remain unavailable. Google and AI credentials use a configured Secret Service provider, such as GNOME Keyring.

Record the NixOS version, the selected nixpkgs revision, archive hashes, packaged version, and observed behavior. Repeat artifact checks against restaged archives if the README refresh changes a checksum. Re-run affected runtime checks if executable or package inputs change.

## Pack and publish

```sh
python "$scripts/nix_release.py" pack "$work/flake" "$candidate"
```

Set the plan’s `nix_asset` to the resulting `<project>-<version>-nix-x86_64.tar.gz` and put the NixOS module import instructions in the reviewed notes. The single-app publisher takes the same path via `--nix-asset`. The publisher checks the asset against the final app and Core archives, includes it with the Linux archive and verifies its downloaded checksum. Before publishing a dependent Nix asset, it also verifies the published Core archive against the pinned checksum. Use the existing candidate and publication approvals.

After publication, verify the asset URL can be used as a flake input with a clean cache and that building the app can fetch both archives from GitHub. Import `nixosModules.default` on NixOS. For CLI-only use, build the package directly and connect to a compatible Core session if required.

```nix
inputs.remya.url = "tarball+https://github.com/remyhuang03/<project>/releases/download/v<version>/<project>-<version>-nix-x86_64.tar.gz";
# Add remya.nixosModules.default to the NixOS modules and rebuild.
```
