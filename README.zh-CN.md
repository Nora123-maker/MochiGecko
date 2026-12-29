# Mochi Gecko · 守宫桌宠 🦎

由 **Nora** 创作 · v0.21.0 · macOS 开发预览版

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

## 源码运行与自主打包

开发者在 macOS 上安装 Python 3.9–3.13（推荐 3.12）后，执行 `bash run.command` 运行，或 `bash build_app.command` 打包成独立应用。如已发布 Release，可直接下载，无需上述开发步骤。[完整打包说明](PACKAGING.md)。

## 已知限制

- 当前为开发预览版，尚未进行 Apple Developer ID 公证。下载后可能遇到系统安全警告或拦截，不推荐关闭系统安全保护。
- 目标 macOS 13+；Intel、Apple Silicon、多显示器、Spaces、不同系统版本及全屏应用仍需扩大真机测试。
- 实时键盘显示为 ANSI 美式物理键位，不是输入法输出。保护性输入期间暂停反馈。源码运行不建议为整个终端授予监控。
- 当前界面以简体中文为主。独立安装包只有在维护者完成打包并上传 Release 后才可供下载。

项目代码与所含原创美术素材采用 [MIT 许可证](LICENSE)；第三方依赖保留各自许可证。作者：Nora。
