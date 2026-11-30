{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
  wrapGAppsHook3,
  makeWrapper,
  python3,
  zstd,
  gtk3,
  gtk-layer-shell,
  glib,
  gdk-pixbuf,
  sqlite,
  systemd,
  libpulseaudio,
  libsecret,
  pipewire,
  libxkbcommon,
  libepoxy,
  wayland,
  fontconfig,
  libcanberra,
  ddcutil,
  libglvnd,
  zlib,
  gst_all_1,
  mpv-unwrapped,
  jdk_headless,
  ffmpeg,
  gpu-screen-recorder,
  grim,
  ripgrep,
  wl-clipboard,
  xdg-utils,
  metaRelease,
  remyaCore ? null,
}:

let
  inherit (metaRelease) project appId version archive sha256;
  isCore = project == "remya-core";
  isLauncher = project == "remya-launcher";
  isCapture = project == "remya-screen-capture";
  command = if isCore then "remya" else appId;
  desktopId = "top.${lib.replaceStrings [ "remya_" ] [ "remya." ] appId}";
  runtimePath = lib.makeBinPath (
    lib.optionals (!isCore) [ remyaCore xdg-utils ] ++
    lib.optionals isLauncher [ ripgrep wl-clipboard ] ++
    lib.optionals isCapture [ ffmpeg gpu-screen-recorder grim wl-clipboard ]
  );
in
stdenv.mkDerivation {
  pname = project;
  inherit version;
  src = fetchurl {
    name = archive;
    url = "https://github.com/remyhuang03/${project}/releases/download/v${version}/${archive}";
    inherit sha256;
  };

  nativeBuildInputs = [ autoPatchelfHook makeWrapper python3 zstd ]
    ++ lib.optional (!isCore) wrapGAppsHook3;
  buildInputs = [ stdenv.cc.cc.lib glib gdk-pixbuf sqlite libxkbcommon zlib ]
    ++ lib.optionals isCore [ systemd libpulseaudio pipewire ]
    ++ lib.optionals (!isCore) [
      gtk3 gtk-layer-shell libepoxy wayland fontconfig libcanberra
      libglvnd pipewire gst_all_1.gstreamer gst_all_1.gst-plugins-base
    ]
    ++ lib.optional isLauncher jdk_headless
    ++ lib.optional isCapture mpv-unwrapped;
  dontBuild = true;
  dontWrapGApps = true;
  dontStrip = true;

  unpackPhase = ''
    runHook preUnpack
    tar --zstd -xf "$src" --strip-components=1
    runHook postUnpack
  '';

  installPhase = ''
    runHook preInstall
    mkdir -p "$out/bin" "$out/share/licenses/${project}"
    install -m644 LICENSE "$out/share/licenses/${project}/LICENSE"
    if [ -f assets/licenses/rust-dependencies.txt ]; then
      install -m644 assets/licenses/rust-dependencies.txt "$out/share/licenses/${project}/"
    fi
  '' + (if isCore then ''
    install -Dm755 target/release/remyad "$out/libexec/remya/remyad"
    python3 "${./dart_runtime.py}" target/release/remya "$out/libexec/remya"
    install -Dm644 packaging/top.remya.Core1.service \
      "$out/share/dbus-1/services/top.remya.Core1.service"
    substituteInPlace "$out/share/dbus-1/services/top.remya.Core1.service" \
      --replace-fail @REMYAD@ "$out/bin/remyad"
  '' else ''
    bundle="$out/lib/${appId}"
    mkdir -p "$bundle"
    cp -r build/linux/x64/release/bundle/. "$bundle"
    chmod -R u+w "$bundle"
    install -Dm644 assets/icons/app_icon.svg \
      "$out/share/icons/hicolor/scalable/apps/${desktopId}.svg"
    for desktop in linux/packaging/*.desktop; do
      target="$out/share/applications/$(basename "$desktop")"
      install -Dm644 "$desktop" "$target"
      substituteInPlace "$target" --replace-quiet 'Exec=${appId}' "Exec=$out/bin/${appId}"
      substituteInPlace "$target" --replace-quiet 'Exec=remya ' "Exec=${remyaCore}/bin/remya "
    done
    if [ -f linux/packaging/${project}.json ]; then
      install -Dm644 linux/packaging/${project}.json "$out/share/remya/apps/${project}.json"
    fi
  '') + ''
    python3 "${./units.py}" "${project}" "${appId}" "$out"
    runHook postInstall
  '';

  preFixup = lib.optionalString (!isCore) ''
    addAutoPatchelfSearchPath "$out/lib/${appId}/lib"
  '' + lib.optionalString isLauncher ''
    addAutoPatchelfSearchPath "${jdk_headless}/lib/openjdk/lib"
  '';

  postFixup = if isCore then ''
    makeWrapper "$out/libexec/remya/remyad" "$out/bin/remyad" \
      --prefix PATH : "${lib.makeBinPath [ ddcutil fontconfig glib libsecret xdg-utils ]}"
    makeWrapper "$out/libexec/remya/dartaotruntime" "$out/bin/remya" \
      --add-flags "$out/libexec/remya/remya.aot"
  '' else ''
    makeWrapper "$out/lib/${appId}/${appId}" "$out/bin/${appId}" \
      "''${gappsWrapperArgs[@]}" --prefix PATH : "${runtimePath}" \
      --prefix XDG_DATA_DIRS : "$out/share:${remyaCore}/share" \
      --prefix LD_LIBRARY_PATH : "${lib.makeLibraryPath [ libglvnd ]}"
  '';

  doInstallCheck = isCore;
  installCheckPhase = ''
    runHook preInstallCheck
    "$out/bin/remya" --help | grep -F 'Usage: remya'
    runHook postInstallCheck
  '';

  meta = {
    mainProgram = command;
    platforms = [ "x86_64-linux" ];
  };
}
