---
name: remya-readme
description: Correct verified errors and outdated information in existing Remya READMEs, including release instructions and corresponding localized passages.
---

# Correct Remya READMEs

Start from the checkout's current README. Verify each suspected error or stale statement against the candidate manifest, packaging recipe, owning code, or feature documentation. Common release corrections include an obsolete archive filename, a changed AUR package name, a required Core version, or installation commands that no longer work. If the existing text is accurate, leave it as written.

Edit the smallest passage that makes the statement accurate. Preserve the rest of the author's wording, structure, headings, images, links, badges, and examples. Keep newly shipped features in the release notes unless they make an existing README statement inaccurate or the user asks to document them here.

Update the corresponding passages in existing localized READMEs. Verify links, commands, package names, and versions against the same evidence. Use [update_readme.py](scripts/update_readme.py) if assistance with translation is useful. The helper takes the English README diff as input and prints a patch for review.

```bash
python /path/to/remya-readme/scripts/update_readme.py > /tmp/remya-readme-translations.diff
```

Run the helper from the application checkout. It compares the English README with `HEAD` by default. Use `--base-ref` for already committed corrections and `--langs` for a subset of existing translations. The helper uses the configured `agy` model unless you pass `--model`. Inspect the proposed patch before applying it. A release with no README corrections needs no README edits.

The [Screen Capture README](https://github.com/remyhuang03/remya-screen-capture/blob/main/README.md) is an optional reference when the user asks for a new README or a layout example. Preserve the existing presentation during routine maintenance.
