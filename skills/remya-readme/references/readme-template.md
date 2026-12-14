<!--
Remya README template, modeled on the Remya Bar README.

- Replace every {{placeholder}}. Delete optional sections that do not apply,
  and keep the order, headings, emoji, and HTML layout of the rest.
- This file is the English README. Translations under docs/README.<lang>.md
  mirror it and are produced only during a release.
- Features images come from showcase/images/ (see SKILL.md). Delete these
  comments in the final README.
-->
<p align="center">
  <img src="assets/icons/app_icon-full.svg" width="128" alt="{{App Name}} icon">
</p>

<h1 align="center">{{App Name}}</h1>

<h3 align="center">{{One-line tagline}}</h3>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Linux%20%7C%20Hyprland-1793D1?style=flat-square&logo=linux&logoColor=white" alt="Platform: Linux | Hyprland">
  <img src="https://img.shields.io/badge/Flutter-{{flutter version}}-02569B?logo=flutter" alt="Flutter">
  <img src="https://img.shields.io/badge/Rust-2024-dea584?logo=rust" alt="Rust">
  <img src="https://img.shields.io/badge/License-PolyForm%20Noncommercial-blue" alt="License">
</p>

<p align="center">
  <strong>English</strong> ·
  <a href="docs/README.zh-CN.md">简体中文</a> ·
  <a href="docs/README.zh-TW.md">繁體中文</a> ·
  <a href="docs/README.ru.md">Русский</a> ·
  <a href="docs/README.de.md">Deutsch</a> ·
  <a href="docs/README.es.md">Español</a> ·
  <a href="docs/README.ja.md">日本語</a>
</p>

{{Two or three sentences: what the app is, for whom, and what it is built with (**Flutter**, **Material Design 3 Expressive**, **Rust**). Credit visual inspirations with a link.}}

<!-- Insert showcase hero video here (using Github assets, local video will not show in Github README). -->

> [!WARNING]
> This software is currently in **Beta** and may contain bugs or instability. Features, behavior, CLI options, and configuration interfaces are still being refined and are subject to change.

## 🚀 Installation

### 1a. Arch Linux via AUR

Install `{{aur-package}}` using your preferred AUR helper:

```bash
# paru
paru -S {{aur-package}}

# or yay
yay -S {{aur-package}}
```

### 1b. NixOS x86_64 via flake

Add the release flake to your NixOS flake inputs.

```nix
inputs.{{aur-package}}.url = "tarball+https://github.com/remya-apps/{{repository}}/releases/download/v{{version}}/{{aur-package}}-{{version}}-nix-x86_64.tar.gz";
```

Add `inputs.{{aur-package}}.nixosModules.default` to your system’s `modules` list and rebuild.

### 1c. Manual Arch Linux installation from the release archive (x86_64)

Install Remya Core first. Download the Linux x86_64 release archive and `SHA256SUMS` from [Releases](https://github.com/remya-apps/{{repository}}/releases). Verify the archive and run the bundled `tool/install.py`.

```bash
# Verify file checksum
sha256sum -c SHA256SUMS --ignore-missing

# Extract and install
tar --zstd -xf {{archive}}-{{version}}-linux-x86_64.tar.zst
cd {{archive}}-{{version}}-linux-x86_64
python tool/install.py
```

{{What the installer writes (XDG paths, desktop entry, systemd user unit) and how to undo autostart, if any.}}

### 2. Hyprland Configuration

<!-- Optional: keybindings, layer rules, or window rules the app needs. -->

{{Where the configuration goes and what it does.}}

```lua
{{Recommended configuration}}
```

## ✨ Features

<!--
Describe what the app supports, not how to use it: no commands, flags,
"click to…", or step-by-step instructions (those belong in Installation,
Configuration, or the app's help). Every image is a showcase SVG.
-->

<p align="center">
  <img src="showcase/images/{{overview}}.svg" alt="{{App Name}}" width="100%">
</p>

- **{{Capability}}**: {{what it supports, in one line}}.
- **{{Capability}}**: {{what it supports, in one line}}.

### {{Feature area with grouped elements}}

<!-- An image of one visual unit (a pill group, a toolbar) beside the list of what it contains. -->

<table>
  <tr>
    <td width="45%" align="center"><img src="showcase/images/{{group}}.svg" alt="{{Group contents}}" width="100%"></td>
    <td>
      <ul>
        <li><strong>{{Element}}</strong>: {{what it shows or supports}}</li>
        <li><strong>{{Element}}</strong>: {{what it shows or supports}}</li>
      </ul>
    </td>
  </tr>
</table>

### {{Feature area with cards or panels}}

<!-- Two-column grid: images in one row, captions in the next. Use colspan="2" for a wide image. -->

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="showcase/images/{{card}}.svg" alt="{{Card}}" width="100%">
    </td>
    <td width="50%" align="center" valign="top">
      <img src="showcase/images/{{card}}.svg" alt="{{Card}}" width="100%">
    </td>
  </tr>
  <tr>
    <td align="center"><sub><b>{{Card}}</b>: {{what it shows}}</sub></td>
    <td align="center"><sub><b>{{Card}}</b>: {{what it shows}}</sub></td>
  </tr>
</table>

### Settings

<p align="center">
  <img src="showcase/images/{{settings page}}.svg" alt="{{App Name}} settings" width="100%">
</p>

{{What the settings cover, and that changes apply immediately where true.}}

## ⚡ Performance

<!-- Only for apps with benchmark/run.py. The release's benchmark phase writes this sentence. -->

**v{{version}}**: {{benchmark summary}}

## ⌨️ Development

### Tech Stack & Architecture

- **Flutter**: Pinned to `{{flutter version}}` via FVM, paired with Material Design 3 Expressive (`material_ui`).
- **Rust**: `2024` edition, managed as a Cargo workspace using the root `rust-toolchain.toml`.
- **FFI**: {{Bridged crates}} via `flutter_rust_bridge`.
- **Wayland**: {{Native runner and window behavior}}.
- **Core Integration**: Connects to `remya-core` over session D-Bus (`top.remya.Core1`) via the `remya_client` and `remya_ui` packages. See [docs/backend.md](docs/backend.md) for contract details.

```
┌────────────────────────────────────────────────────────┐
│                   Flutter UI Layer                     │
│  - {{UI responsibilities}}                             │
└───────────────────────────▲────────────────────────────┘
                            │ flutter_rust_bridge
┌───────────────────────────▼────────────────────────────┐
│                    Rust Workspace                      │
│  - {{crate}}: {{responsibility}}                       │
└───────────────────────────▲────────────────────────────┘
                            │ D-Bus (top.remya.Core1)
┌───────────────────────────▼────────────────────────────┐
│                   Remya Core (remyad)                  │
│  - Shared theme tokens, system settings & preferences  │
└────────────────────────────────────────────────────────┘
```

- **Directory Structure**:
  - `lib/main.dart` and `lib/app.dart`: Application startup and root widget composition.
  - `lib/features/`: Feature-based Flutter UI, state, and controllers.
  - `lib/src/rust/`: {{Rust crates}}.
  - `linux/`: {{Native runner and packaging}}.
  - `showcase/`: README image generator; see [showcase/README.md](showcase/README.md).
  - `tool/install.py`: XDG installation helper script.

### Prerequisites & Setup

- FVM with the Flutter SDK pinned in [`.fvmrc`](.fvmrc)
- Rust toolchain (`2024` edition) managed via `rustup`
- A sibling `../remya-core` checkout during development to provide `packages/remya_client` and `packages/remya_ui` (compiled release bundles do not require a sibling source checkout)
- **Remya Core** installed and enabled at runtime
- Arch Linux runtime and native build dependencies:

| Dependency | Purpose |
|:---------- |:------- |
| `{{package}}` | {{why it is needed}} |
| `{{package}}` *(optional)* | {{what it enables}} |

```bash
fvm install
fvm flutter pub get
```

### Validation & Local Installation

```bash
# Dart formatting, static analysis, and tests
fvm dart format --output=none --set-exit-if-changed lib test
fvm flutter analyze
fvm flutter test

# Rust formatting, lints, and tests
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace

# Linux builds
fvm flutter build linux --debug
{{app-specific native or smoke tests}}

# Release build and install to local XDG directories
fvm flutter build linux --release
python tool/install.py
```

## 📜 License

This project is released under the [PolyForm Noncommercial License 1.0.0](LICENSE). Third-party notices are included in `assets/licenses/`.
