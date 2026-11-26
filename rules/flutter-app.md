### Flutter Linux App Guidelines

- Always invoke Flutter and Dart via `fvm flutter ...` and `fvm dart ...`, never global SDK commands.
- Target Linux only.
- All UI must follow Material Design 3 Expressive (MD3E): import `package:material_ui/material_ui.dart` instead of `package:flutter/material.dart`; enable Material 3 and Expressive color schemes; follow the design system for spacing, shape, typography, and motion.
- Use dot shorthand wherever supported and the expected type is unambiguous. Split complex widgets by responsibility and keep small single-use widgets private.
- Run `fvm flutter pub get` after dependency changes. Run `fvm dart format --output=none --set-exit-if-changed lib test`, `fvm flutter analyze`, `fvm flutter test`, and `fvm flutter build linux --debug` as relevant. Keep debug and release builds sequential because Flutter shares ephemeral native engine files between modes.
- A successful build does not verify desktop behavior; verify affected window behavior and interactions on the real desktop and report untested boundaries.
