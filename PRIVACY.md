# Privacy / 隐私说明

Mochi Gecko is a local desktop companion. It has no account, remote service, analytics, telemetry, API key, updater, or advertising SDK.

## Data used on the device

- The app uses window geometry, display bounds, mouse position, aggregate input activity counters and time since input to position the gecko and choose animations. It does not capture window pixels or screenshots.
- Optional Input Monitoring samples current physical key states and mouse-button states to animate a miniature keyboard and mouse. It does not convert keystrokes into typed text, save key sequences, read clipboard contents, or transmit input. Secure Event Input or an unknown/unavailable permission state disables physical-key feedback. Short taps or unusual layouts may not be reflected exactly.
- Preferences (skin, mode, timing and position) are stored locally via macOS preferences. A temporary instance lock prevents duplicate processes.
- The explicit **Copy window diagnostics** menu writes geometry and behavior state to the clipboard for troubleshooting, only when selected. Review diagnostics before sharing: they can disclose display/window sizes, positions and state. No automatic upload occurs.

The optional, manually started five-second mouse self-test keeps only recent temporary samples to determine whether movement and left/right clicks are detected; it discards the pointer and counter samples after the test and displays only detection flags and the current display eligibility reason. No mouse coordinates or click sequence are persisted or uploaded.

## Permission and screen sharing

Input Monitoring is optional. Users may decline the first-run prompt or revoke permission in macOS System Settings. The normal pet works without it. Grant only the particular application you intend to use, not an unrelated terminal. Disable real keycap feedback or quit before recording or sharing your screen: the visual keyboard can otherwise disclose the keys you press.

Installing source dependencies or running the maintenance build may connect to package repositories. Optional notarization is performed only when a developer explicitly configures signing and notarization credentials. These are build activities, not runtime data collection.

---

本程序在本机运行，不登录、不联网提供服务、不采集遥测、不记录按键历史。用于动作的物理键位当前状态和鼠标按钮状态仅短暂处理；安全输入或权限状态不明时停止键位反馈。授权是可选的，可以在系统设置撤销。菜单中的窗口诊断会在用户主动选择时将坐标和状态写入剪贴板；分享前请检查。直播、录屏、共享屏幕前建议关闭实时键位显示。
