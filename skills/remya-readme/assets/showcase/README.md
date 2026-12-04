# README Showcase

Every image in the README's Features section is rendered from this app's real widgets with sample data. When the UI changes, regenerate them instead of editing images by hand.

## Regenerate

Requirements: the pinned FVM toolchain and the Inter system font (`fc-match Inter`). No accounts, running services, or desktop session are needed.

```bash
fvm flutter test showcase
```

Render one group with a single `*_test.dart` file. These tests live outside `test/`, so the normal suite and CI never run them.

## Layout

| Path | Purpose |
|---|---|
| `support.dart` | Fonts, theme, capture, and the light/dark SVG writer |
| `samples.dart` | Sample data and fake backends shared by all scenes |
| `*_test.dart` | One file per image group |
| `images/` | Committed output, one `<name>.svg` per image |
| `out/` | Ignored scratch output (generated artwork, drafts) |

Each image is one SVG holding a light and a dark PNG at 2x, switched with `prefers-color-scheme`, so GitHub shows the reader's theme. Its `width` and `height` are logical pixels.

## Review before committing

- Open the changed SVGs in a browser in both light and dark mode.
- Look for clipped content, placeholder text (`—`, `N/A`, `Unavailable`), missing icons, and square boxes from unloaded fonts.
- Check that the README references only files that exist in `images/`, and every image is used.
