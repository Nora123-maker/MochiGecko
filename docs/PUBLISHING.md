# 发布到 GitHub（维护者）

## 1. 准备账号和隐私

登录 GitHub，打开 [Settings → Emails](https://github.com/settings/emails)，勾选 Keep my email addresses private（如适用）。复制 GitHub 页面显示的 noreply 邮箱地址，之后为此仓库设置 Git 提交邮箱。GitHub 个人简介、头像和昵称是独立的公开信息，请自行检查；仓库署名仅为 Nora。

先确认 [MIT 许可证](../LICENSE)：允许别人使用、修改、转发甚至商用项目，只要保留版权与许可证。这里的 MIT 拟覆盖代码和原创美术；如希望为美术保留更多权利，请先调整许可证，**再公开**。

## 2. 创建仓库

打开 [github.com/new](https://github.com/new)。

- Repository name: `MochiGecko`
- Description: `A tiny interactive gecko companion for macOS.`
- 先选 Private 测试，准备好后再改 Public（或者确定要公开就直接选 Public）。
- 不勾选 Add a README，不添加 .gitignore 或许可证。干净发布包已经包含这些文件。
- Create repository；复制创建后显示的 HTTPS 地址。

## 3. 先提交，再上传

解压本次 GitHub 发布 ZIP，打开终端，输入 `cd ` 后把解压出来的 MochiGecko-GitHub **文件夹**拖入终端并回车（不要进入旧版本项目）。依次执行：

```bash
git init -b main
git config user.name "Nora"
git config user.email "YOUR_GITHUB_NOREPLY_EMAIL"
git add .
git status --short
git commit -m "Initial release of Mochi Gecko v0.21.0"
git remote add origin YOUR_REPOSITORY_HTTPS_URL
git push -u origin main
```

替换两个大写占位符，提交之前检查 `git status` 仅包含源码、公开文档、测试与素材，没有私人文件或构建目录。不要把 GitHub 密码、令牌、私钥复制到命令里。如果命令行登录不方便，可以在 [GitHub Desktop](https://desktop.github.com/) 登录账号，选择 File → Add Local Repository 添加刚刚 git init 的文件夹，然后 Commit / Publish repository，确保可见性符合预期。

刷新仓库首页，检查 README、图片和 .github/workflows 是否都在。网页直接拖上传也可以，但文件数量较多且隐藏文件容易漏掉，推荐 Git 或 GitHub Desktop。

## 4. 打包真正给其他人双击的 App

两种方式：

**GitHub Actions：** 仓库 → Actions → **Build standalone macOS archives** → Run workflow。等待两个架构的作业完成（如果账户的运行额度或 runner 不可用，可在对应 Mac 本机打包）。在成功的 run 底部 Artifacts 下载 arm64、x86_64 各自的外层归档，解压后取得内部 `MochiGecko-v0.21.6-macos-架构.zip` 和对应 .sha256。不要上传 smoke.json，它可能含构建机器路径。无论是否成功，Actions 不会自动创建公开 Release。

**本地 Mac：** 双击或运行 `bash build_app.command`。它会在 dist/ 生成当前机器架构的独立 App ZIP。若只有 Apple Silicon Mac，不要把此包用 Intel 的标签发布。测试打包、从 ZIP 解压运行、权限和当前功能；尽量也在另一台未安装 Python 的 Mac 检查。签名和公证另见 [PACKAGING.md](../PACKAGING.md)。

## 5. 创建下载安装入口

仓库首页右侧 Releases → Create a new release（或 Draft a new release）。

- Choose a tag → 输入 `v0.21.6` 并创建新 tag，Target 选 main。
- 标题：Mochi Gecko v0.21.6 — Developer preview。
- 正文：复制 [发布说明](RELEASE-NOTES-v0.21.6.md)。
- 将通过测试的 App ZIP 和 SHA-256 文件拖入 Attach binaries，不要将整个 .app、dist 或本次源码 ZIP 当作安装包。
- 勾选 pre-release。先 Save draft，复核文档与附件；确定后由维护者自己 Publish release。

GitHub 会自动提供源代码 ZIP 和 tar.gz；你上传到 Release Assets 的安装 ZIP 才是真正给使用者下载的成品。未公证 App 可能被 macOS 拦截，请明确标为开发预览，不要求别人关闭系统安全保护。

官方参考：[上传现有项目](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github) · [提交邮箱隐私](https://docs.github.com/en/account-and-profile/concepts/email-addresses) · [下载 Actions 构建产物](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts) · [发布 Release](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository?tool=webui)。
