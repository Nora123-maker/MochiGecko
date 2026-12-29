# Mochi Gecko · 守宫桌宠 🦎

由 **Nora** 创作 · v0.21.6 · macOS 开发预览版

[English](README.md) ｜ [隐私说明](PRIVACY.md) ｜ [变更日志](CHANGELOG.md)

![五种守宫](docs/media/geckos.png)

Mochi Gecko 是一款无需联网服务的原生 Mac 桌宠。它会沿窗口边缘爬行、探索桌面、跟随鼠标、真实响应键鼠、舔尾巴、觅食、休息和睡觉。五种独立角色：豹纹 Mochi、睫角 Caramel、非洲肥尾 Pudding、盖勾亚 Ember、巨人 Moss。

## 安装与使用

1. 打开仓库 Releases，选择与你的 Mac 芯片相符的独立 App ZIP（如果已上传）。
2. M 系列芯片选择 `macos-arm64.zip`；Intel 选择 `macos-x86_64.zip`。解压后将 `MochiGecko.app` 拖进「应用程序」并打开。最终用户不需要 Python、pip 或终端。
3. 在顶部菜单栏找到 🦎 Mochi。首次启动时可以选择是否授权输入监控。拒绝授权也可体验普通桌宠；允许后才显示实时物理键位。
4. 已经运行旧版时，请先通过菜单正常退出，再打开新版。重新构建临时签名的 App 后，系统可能要求重新授权当前应用。

**交互一览**

- 单击 / 双击：互动；右键：菜单；长按拖动：搬动休息点，摇晃会晕眩，松手后恢复。
- 皮肤：五种守宫，独立动作与花纹；喂食（蟋蟀 / 果泥）、栖息地预览。
- 自动：10/20/30 秒闲置开启窗沿探险，120 秒后自由探索桌面，270 秒后进入栖息地休息。
- 自由探索、跟随鼠标、专注及暂停：可从菜单随时切换；全屏时隐藏。
- 键盘效果演示：固定示例，不读取真实按键。关闭真实键位显示适合录屏、直播或屏幕共享。

## English menu guide

| 中文菜单 | English |
|---|---|
| 自动 · 闲置后探索 | Auto / explore after idle |
| 自由探索窗口 | Explore windows |
| 专注 · 留在休息点 | Focus / stay at home |
| 跟随鼠标 | Follow cursor |
| 暂停动作 · 可拖动 | Pause / drag |
| 立即探索全桌面（30 秒预览） | Preview desktop exploration |
| 休息栖息地（预览） | Preview habitat |
| 键盘效果演示（固定示例，不读取按键） | Simulated keyboard demo |
| 键盘授权状态／当前应用路径 | Input permission status |
| 向系统申请本应用输入监控（可选） | Request optional Input Monitoring |
| 喂蟋蟀 / 喂果泥 | Feed cricket / fruit purée |
| 恢复默认休息点 | Reset home |
| 退出 Mochi | Quit |

## 实时键鼠授权（可选）

1. 解压并从 Finder 启动当前的 `MochiGecko.app`，首次弹窗选择「授予输入监控」，也可从 🦎 Mochi 菜单选择「向系统申请本应用输入监控（可选）」。
2. 打开苹果菜单 → 系统设置（System Settings）→ 隐私与安全性（Privacy & Security）→ 输入监控（Input Monitoring）。
3. 打开 MochiGecko 的开关。列表里没有就点 **+**，选择当前真正运行的 `MochiGecko.app`（通常在应用程序文件夹）。
4. 退出 Mochi，从 Finder 重新打开同一份 App 并确认「实时键帽／鼠标按键」已开启。可以用菜单「键盘自检（5 秒内长按 A 键）」验证。
5. 更新或重新打包后如果仍显示未授权，检查「键盘授权状态／当前应用路径」，移除过时的 Mochi 条目并添加当前 App，再退出重开。

只授权 MochiGecko.app，不要为了桌宠授权整个 Terminal 或 Python。授权是可选的，系统设置中可以关闭。直播或共享屏幕时建议关掉实时键帽。完整英文步骤和故障排查见 [Input Monitoring guide](README.md#enable-real-keyboard-and-mouse-feedback-optional)。

**鼠标自检：** 菜单「鼠标自检（5 秒内移动、左右击）」启动后，在守宫外移动鼠标并左右点击，五秒后重新打开菜单即可查看移动、左键、右键是否检测到及当前显示限制。测试不会保存按键或鼠标坐标历史。

## 源码运行与自主打包

开发者在 macOS 上安装 Python 3.9–3.13（推荐 3.12）后，执行 `bash run.command` 运行，或 `bash build_app.command` 打包成独立应用。如已发布 Release，可直接下载，无需上述开发步骤。[完整打包说明](PACKAGING.md)。

## 已知限制

- 当前为开发预览版，尚未进行 Apple Developer ID 公证。下载后可能遇到系统安全警告或拦截，不推荐关闭系统安全保护。
- 目标 macOS 13+；Intel、Apple Silicon、多显示器、Spaces、不同系统版本及全屏应用仍需扩大真机测试。
- 实时键盘显示为 ANSI 美式物理键位，不是输入法输出。保护性输入期间暂停反馈。源码运行不建议为整个终端授予监控。
- 当前界面以简体中文为主。独立安装包只有在维护者完成打包并上传 Release 后才可供下载。

项目代码与所含原创美术素材采用 [MIT 许可证](LICENSE)；第三方依赖保留各自许可证。作者：Nora。
