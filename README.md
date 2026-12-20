# pycode-extensions

The official extension registry for **PyCode**, the open-source multi-language IDE.

PyCode downloads `index.json` from this repo to see which extensions are available:

```
https://raw.githubusercontent.com/Wolfman-OG/pycode-extensions/main/index.json
```

## Layout

| Path | What it is |
|---|---|
| `index.json` | **Generated.** Every manifest plus the quick picks in one file. This is what PyCode reads. |
| `quick_picks.json` | The Quick pick groups on PyCode's "Choose Your Extensions" screen |
| `extensions/<id>/manifest.json` | One folder per extension. The folder name must match the manifest's `id` |
| `tools/build_index.py` | Rebuilds `index.json` from the manifests and checks them for mistakes |
| `tools/manifest.py` | The manifest rules (shared with PyCode) |

## Adding or changing an extension

**Easiest:** in PyCode, use **Extensions → Create Extension…**, fill in the form, then click **Add to Registry Folder…** and pick your local copy of this repo. It writes the manifest and rebuilds `index.json`. Then upload the changed files here.

**By hand:**
1. Create or edit `extensions/<id>/manifest.json`
2. Run `python tools/build_index.py` (fix any warnings it prints)
3. Commit both the manifest and `index.json`

When you change an extension, raise its `version` (e.g. 1.0.0 → 1.0.1). PyCode uses the version to offer updates.

## Categories

Languages · Runtimes · Frameworks · Tools · Themes

## License

MIT
