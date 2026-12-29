# Mochi Gecko 独立 Mac 应用（开发者打包与用户安装）

## 给使用者：无需 Python、pip 或终端

1. 在苹果菜单 →「关于本机」查看芯片。
   - Apple M 系列（M1/M2/M3/M4 等）选择 `macos-arm64.zip`。
   - Intel 处理器选择 `macos-x86_64.zip`。
2. 下载对应版本的 **MochiGecko-v版本-macos-架构.zip**。用 Finder 解压得到 `MochiGecko.app`，将它拖到「应用程序」文件夹。
3. 从原版 Mochi 菜单退出旧版本。双击新 App，从菜单栏 🦎 Mochi 管理桌宠。
4. 实时键位反馈为可选功能。只有你明确开启并在系统「隐私与安全性 → 输入监控」授权当前 App 后才使用；不需要授权也可以运行普通桌宠。

这些 ZIP 中的 App 含独立的 Python 解释器、Pillow、PyObjC 和全部运行素材；最终用户不安装任何 Python 版本，也不需要 Homebrew、源码或终端。

**签名区别：**默认本地与自动构建产物是临时签名（ad-hoc）的开发预览，不等于 Apple Developer ID 签名和公证。陌生 Mac 从网上下载后可能被 Gatekeeper 拒绝，不能保证直接打开。请勿禁用 Gatekeeper、删除安全隔离属性或运行来源不明的脚本。可发布源码；若提供未公证预览包，必须明确标注系统可能拒绝打开。正式广泛分发建议使用 Developer ID 签名、Apple 公证并验证。

目标系统为 macOS 13+；目前只有源码/渲染测试及预先的旧版真机运行记录。需要在 macOS 13 和较新版本分别验收 Intel 与 Apple Silicon 独立包，才能确认实际最低支持版本。

## 给维护者：在一台 Mac 上构建一次

只在构建者的 Mac 安装推荐 Python 3.12（支持 3.9–3.13 的兼容 wheel）。确认已退出旧版 Mochi。解压项目后双击 `build_app.command`，或运行：

```bash
bash build_app.command
```

构建脚本：
- 使用架构独立的 `.build-venv-arm64` / `.build-venv-x86_64`，不修改原来的源码运行环境。
- 安装预编译依赖，导入真实 macOS App 模块，执行自动化测试。
- 使用 PyInstaller 冻结实际 Python 运行时并包含项目运行素材和自有守宫图标，生成 Finder 可识别、有版本号、固定 Bundle ID 的菜单栏 App。
- 核验可执行文件架构、Info.plist 与应用签名。
- 使用 macOS `ditto` 压缩，保留 Framework/Resources 链接与应用包元数据，再解压一次，对实际分发包进行签名验证。
- 直接运行解压后的冻结可执行文件，只作无界面 smoke check：以系统 PATH、无 PYTHONHOME/PYTHONPATH，导入 macOS 框架、渲染五种皮肤的三种姿态。**这不是实际桌面/输入权限的 GUI 验收。**
- 验证成功后才替换 `dist/MochiGecko.app`，旧本地构建保存在 `build/previous`。

输出：
- `dist/MochiGecko.app`：在这台 Mac 自用/验收。
- `dist/MochiGecko-v版本-macos-架构.zip`：单架构独立包。
- `.zip.sha256`：供完整性校验用的 SHA-256。
- `dist/MochiGecko-v版本-架构-smoke.json`：本次冻结运行时的实际 Python 版本、架构和素材渲染检查。

可设置 `MOCHI_BUILD_PYTHON=/path/to/python3.12` 使用另一份本机 Python。选择目标架构只可使用同架构 Python 解释器；本项目不声称可以在 Linux 或一份任意解释器上交叉生成两套 Mac 二进制。

## 两种架构的一次性 CI 打包

项目包含 **手动触发**的 GitHub Actions 工作流 `.github/workflows/build-macos.yml`。上传到自己的 GitHub 仓库后，可在仓库中 Actions → Build standalone macOS archives → Run workflow。它在 GitHub 官方原生 arm64 与 Intel runner 分别构建并验证两个 ZIP，上传短期 Actions artifact（保留 14 天）；不创建 Release、不公开仓库、不自动发布，也不需要任何签名凭据。

下载对应 Actions artifact 后可能先解出外层 ZIP，里面的 `MochiGecko-v版本-macos-架构.zip` 才是用于分发的应用包。默认仍是未公证开发预览。若仓库为私有，下载需具有该仓库的授权。

## 正式对外分发（仅已有授权签名身份时）

只有维护者已经拥有合法的 **Developer ID Application** 身份并授权使用，才可显式传入其现有钥匙串签名名称。再提供已有的 notarytool 钥匙串 profile，可由 macOS 提交公证请求、等待 Accepted、staple 公证票并验证 Gatekeeper，再生成最终 ZIP：

```bash
MOCHI_CODESIGN_IDENTITY='Developer ID Application: Existing Name (TEAMID)' \
MOCHI_NOTARY_PROFILE='existing-notary-profile' \
bash build_app.command
```

上面两个均为示例占位符。脚本不创建或导入证书、不索取密码、不保存 Apple 凭据、不把它们加入 GitHub。指定 profile 的上述操作会将应用包提交 Apple 公证服务；只在维护者实际授权该操作后使用。没有授权就保留默认开发预览。

官方参考：[PyInstaller macOS app bundles](https://pyinstaller.org/en/stable/spec-files.html#spec-file-options-for-a-macos-bundle) · [Apple notarization workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow) · [GitHub hosted runner labels](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## 发布前需真实验收

在对应架构的真实 Mac 上从解压的 App 启动：菜单可用、五种皮肤可见、输入权限根据用户选择、点击拖动／键鼠／全屏／栖息地均正常；另一台 Mac 没有 Python 也可以启动。未经正式签名、公证和实际下载打开验收，只标为开发预览，不宣称已验证任意 Mac 可打开。
