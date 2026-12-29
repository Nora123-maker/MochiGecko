# Mochi Gecko 🦎

**A little gecko that lives on your Mac.** It explores your windows, follows your cursor, taps a tiny keyboard as you type, and finds somewhere cozy to sleep.

Created by **Nora** · v0.21.6 · macOS developer preview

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
- Apple Silicon (M-series): `MochiGecko-v0.21.6-macos-arm64.zip`
- Intel: `MochiGecko-v0.21.6-macos-x86_64.zip`

Unzip it, move `MochiGecko.app` into Applications, and open it. The application bundle includes Python and its dependencies; recipients do not need Python, pip, or Terminal. Look for **🦎 Mochi** in the menu bar.

**Preview status:** the target is macOS 13 or later; supported versions and both architectures still need broader real-device validation. Default builds are ad-hoc signed, not Apple-notarized. macOS may block downloaded previews. Only install software you trust; do not disable macOS security protections. The current app interface is in Simplified Chinese; the key menu labels are explained in the [Chinese guide](README.zh-CN.md).

If no Release has been published, build from source on macOS:

```bash
bash build_app.command
```

The developer needs Python 3.9–3.13 (3.12 recommended) and internet access for build dependencies. A successful build creates a native application and a shareable ZIP inside `dist/`. You can also launch the development version with `bash run.command`. See [PACKAGING.md](PACKAGING.md).

## First launch on macOS

**Security warning:** This developer preview is not Apple-notarized. macOS may say that Apple could not verify MochiGecko is free of malware. This does not by itself mean malware was detected. Only proceed if you trust the release and have verified the downloaded archive. For this specific warning, see [Apple's official instructions](https://support.apple.com/en-au/102445) for opening a trusted app. Never disable system-wide security protection. If macOS reports that the app will damage your computer, do not open it.

**Input Monitoring:** Optional, but required for real-time physical keyboard feedback. Open System Settings > Privacy & Security > Input Monitoring and enable the current MochiGecko.app. If feedback does not work after an update, quit Mochi, remove the outdated permission entry, add the exact newly installed app, enable it, then reopen it from Finder. Do not authorize Terminal for the packaged app.

## Enable real keyboard and mouse feedback (optional)

Mochi can run normally without permission. To make its paws react to the keys and mouse buttons you actually press, macOS requires **Input Monitoring**.

### First-time setup

1. Unzip the downloaded app and move **MochiGecko.app** into **Applications**. Open it through Finder.
2. In the first-run welcome dialog, choose **授予输入监控** (Grant Input Monitoring). Choose **暂时不用** (Not now) if you prefer to skip it. If you skipped the dialog, open the **🦎 Mochi** menu and select **向系统申请本应用输入监控（可选）** (Request optional Input Monitoring).
3. Open the Apple menu  → **System Settings** → **Privacy & Security** → **Input Monitoring**.
4. Enable the toggle next to **MochiGecko**. If it is not listed, click **+**, choose the exact copy of **MochiGecko.app** you intend to run (normally in Applications), then click **Open**. Authenticate in System Settings if macOS asks.
5. Quit Mochi using **🦎 Mochi → 退出 Mochi** (Quit Mochi), then reopen the same app from Finder.
6. Make sure **实时键帽／鼠标按键** (Real-time keycaps / mouse buttons) is enabled in the Mochi menu. Type a few keys outside a password field; the matching physical keys should light up on the gecko's miniature keyboard.

### Mouse feedback self-test

Choose **鼠标自检（5 秒内移动、左右击）** (Mouse self-test: move and left/right click within five seconds) from the Mochi menu. Move your pointer and click both buttons away from the pet, wait five seconds, then reopen the menu. Check marks indicate which physical actions were detected; the text after the slash explains whether the current mode or pose allows the miniature mouse to be displayed. Auto or Focus mode at the rest point is best for testing mouse-only feedback. The test retains only temporary detection state; it does not record input history, and its coordinate/counter samples are discarded when the test ends.

### If it still says “输入监控未授权” (Input Monitoring not granted)

- In the Mochi menu, select **键盘授权状态／当前应用路径** (Permission status / current app path). Make sure the authorized app is the exact app shown there. If you rebuilt or installed a new ad-hoc-signed copy, macOS may still remember the older one.
- In **System Settings → Privacy & Security → Input Monitoring**, remove the obsolete Mochi entry if present, add the current app, enable it, quit and reopen.
- Select **键盘自检（5 秒内长按 A 键）** (Keyboard self-test: hold A within 5 seconds), then hold A for about one second in an ordinary text field. The diagnostic reports whether the fixed physical A key was detected; it does not read typed text or capture a key sequence.
- Password fields and other protected input can pause keyboard feedback. Leave the protected field and release all keys before testing again.

Only authorize the specific **MochiGecko.app**, not Terminal or a system-wide Python interpreter. Input Monitoring is sensitive: the app uses current physical key/button states locally, does not record typed text or key history, and does not transmit input. To revoke it, turn off MochiGecko in the same macOS settings panel. Turn off real keycap feedback in Mochi before screen sharing. See [Privacy](PRIVACY.md) and [Apple's Input Monitoring guide](https://support.apple.com/en-au/guide/mac-help/mchl4cedafb6/mac).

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
