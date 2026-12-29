# Mochi Gecko 🦎

**A little gecko that lives on your Mac.** It explores your windows, follows your cursor, taps a tiny keyboard as you type, and finds somewhere cozy to sleep.

Created by **Nora** · v0.21.0 · macOS developer preview

[简体中文](README.zh-CN.md) · [Privacy](PRIVACY.md) · [Changelog](CHANGELOG.md) · [Build from source](PACKAGING.md)

![Five Mochi gecko companions](docs/media/geckos.png)

## Meet the geckos

| Companion | Species |
|---|---|
| Mochi | Leopard gecko |
| Caramel | Crested gecko |
| Pudding | African fat-tailed gecko |
| Ember | Gargoyle gecko |
| Moss | New Caledonian giant gecko |

### What they do

- Climb the exposed edges of windows and explore the desktop after longer idle periods.
- Blink, groom their tails, look around, hunt crickets or lick fruit purée, and sleep in tiny species-inspired habitats.
- Follow the mouse, react to hovering and teasing, and return home via a little portal.
- Respond to real physical keyboard and mouse activity, with optional macOS Input Monitoring permission.
- Dangle when picked up, become dizzy when shaken, then recover after release.
- Hide during full-screen viewing. Pause, reposition, switch skins, or quit from the menu bar.

<details>
<summary>See the actual rendered lift and dizziness animation</summary>

![Lift and dizziness preview](docs/media/lift-preview.gif)

</details>

<details>
<summary>See keyboard and mouse interaction poses</summary>

![Keyboard preview](docs/media/keyboard-preview.jpg)

</details>

The previews are rendered by the included animation code, not recordings of a live macOS desktop.

## Installation

Open the repository's **Releases** section when a build is available. Choose the archive for your Mac:
- Apple Silicon (M-series): `MochiGecko-v0.21.0-macos-arm64.zip`
- Intel: `MochiGecko-v0.21.0-macos-x86_64.zip`

Unzip it, move `MochiGecko.app` into Applications, and open it. The application bundle includes Python and its dependencies; recipients do not need Python, pip, or Terminal. Look for **🦎 Mochi** in the menu bar.

**Preview status:** the target is macOS 13 or later; supported versions and both architectures still need broader real-device validation. Default builds are ad-hoc signed, not Apple-notarized. macOS may block downloaded previews. Only install software you trust; do not disable macOS security protections. The current app interface is in Simplified Chinese; the key menu labels are explained in the [Chinese guide](README.zh-CN.md).

If no Release has been published, build from source on macOS:

```bash
bash build_app.command
```

The developer needs Python 3.9–3.13 (3.12 recommended) and internet access for build dependencies. A successful build creates a native application and a shareable ZIP inside `dist/`. You can also launch the development version with `bash run.command`. See [PACKAGING.md](PACKAGING.md).

## Privacy

Mochi runs locally. No account, API key, network service, telemetry, typed-text logging or key history is required. Optional Input Monitoring lets the gecko react to the **current physical key state**; without permission it still works as a desktop pet. It does not read screenshots or clipboard contents. You can turn off visible key feedback at any time, including before screen sharing. See [PRIVACY.md](PRIVACY.md).

## Development

```bash
python3 -m pip install Pillow
python3 -m unittest discover -s tests -v
```

The portable engine and artwork tests run on Linux and macOS. AppKit integration and permission behavior require an actual Mac. The manual **Build standalone macOS archives** GitHub Actions workflow produces separately built Apple Silicon and Intel archives for maintainers; it does not publish a release.

- `mochi/` — native AppKit overlay, input handling, behavior engine, animation rigs and runtime artwork.
- `tests/` — behavior, input, animation, geometry and packaging tests.
- `tools/` — optional developer preview scripts.

See [release checklist](RELEASE-CHECKLIST.md) and [known limitations](README.zh-CN.md#已知限制).

## Credits and license

Project author: **Nora**.

Interaction ideas were inspired by [KuroCat](https://github.com/qianyiai/KuroCat) and [BongoCat](https://github.com/ayangweb/BongoCat). Mochi uses its own implementation and AI-assisted original gecko artwork; no source code or character images from those projects are included.

Project code and included original artwork are offered under the [MIT License](LICENSE). Third-party dependencies retain their respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The gecko behaviors and habitats are stylized, not animal-care instructions.
