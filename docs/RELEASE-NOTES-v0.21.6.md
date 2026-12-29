# Mochi Gecko v0.21.6 — Developer preview

Refined in response to Nora’s review of the rendered visual prototypes.

- Original whole shoulder and paw artwork for natural mouse grasp, with the torso preserved.
- Dynamic upper arms and shoulders during keyboard feedback.
- Short curved lower-lip tongue with a natural rounded tip.

- Mouse prop raised closer to the forepaw; the whole reaching arm and natural palm alignment have been redesigned.
- Crested, gargoyle and giant geckos now extend a centered tongue to touch fruit puree at both licks.

Earlier improvements retained:

- The original crested gecko tail tip stays continuous even during large inward swings.
- Independent head and tail layers preserve the original tail texture during head turns.
- Tail grooming depicts the distal tail in front with visible paw contact.
- More reliable mouse-only feedback and a local mouse diagnostic.
- Tail-root continuity improved across resting, side and dorsal crawling poses.
- Moving or clicking the physical mouse while the gecko is resting in Auto or Focus mode activates its own prop and paw feedback, without typing on the keyboard first. Direct clicks on the animal still trigger normal pet interactions.
- Mouse teasing requires a sustained gesture before the gecko becomes angry; brief teasing still elicits hunting.
- Moss, the giant gecko, keeps its markings stable during stationary gestures.
- Crawling front limbs retain a consistent girth instead of swelling during changing joint angles.

All five species, physical keyboard and mouse feedback, held dizziness, and local optional Input Monitoring remain available.

Choose the macOS archive for your own architecture (arm64 for Apple Silicon, x86_64 for Intel) once a verified build is available. Unzip, move MochiGecko.app into Applications and open it. Default binaries are ad-hoc signed, not Apple-notarized; macOS may refuse downloaded previews. Do not disable macOS security protections. Test the native app on the target architecture before publishing.

Author: Nora · MIT license

## First launch on macOS

**Security warning:** This developer preview is not Apple-notarized. macOS may say that Apple could not verify MochiGecko is free of malware. This does not by itself mean malware was detected. Only proceed if you trust the release and have verified the downloaded archive. For this specific warning, see [Apple's official instructions](https://support.apple.com/en-au/102445) for opening a trusted app. Never disable system-wide security protection. If macOS reports that the app will damage your computer, do not open it.

**Input Monitoring:** Optional, but required for real-time physical keyboard feedback. Open System Settings > Privacy & Security > Input Monitoring and enable the current MochiGecko.app. If feedback does not work after an update, quit Mochi, remove the outdated permission entry, add the exact newly installed app, enable it, then reopen it from Finder. Do not authorize Terminal for the packaged app.
